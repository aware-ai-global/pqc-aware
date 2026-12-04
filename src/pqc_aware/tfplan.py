"""Extract narrow configuration evidence from a local ``terraform show -json`` plan.

The input can contain unredacted secrets. Only Terraform instance addresses and
fixed field names are copied out; no variables, outputs, provider values, ARNs,
policy names, or before-state values are included in evidence or diagnostics.
"""

import re
from collections.abc import Iterator


_AWS = "registry.terraform.io/hashicorp/aws"
_GOOGLE = "registry.terraform.io/hashicorp/google"
_AZURERM = "registry.terraform.io/hashicorp/azurerm"

# (provider, managed resource type): (surface, relevant scalar attribute).
# None means the resource type itself identifies the frontend protocol.
_RESOURCES = {
    (_AWS, "aws_lb_listener"): ("load-balancer-listener", "protocol"),
    (_AWS, "aws_alb_listener"): ("load-balancer-listener", "protocol"),
    (_AWS, "aws_lb_target_group"): ("backend-target-group", "protocol"),
    (_AWS, "aws_alb_target_group"): ("backend-target-group", "protocol"),
    (_AWS, "aws_ebs_volume"): ("ebs-volume", "encrypted"),
    (_GOOGLE, "google_compute_target_http_proxy"): ("load-balancer-listener", None),
    (_GOOGLE, "google_compute_target_https_proxy"): ("load-balancer-listener", None),
    (_AZURERM, "azurerm_storage_account"): ("storage-rest-endpoint", "https_traffic_only_enabled"),
}


def _object(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"expected an object for {label}")
    return value


def _array(obj: dict, key: str) -> list:
    if key not in obj:
        return []
    if not isinstance(obj[key], list):
        raise ValueError(f"expected an array for {key}")
    return obj[key]


def _text(obj: dict, key: str) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"expected a nonempty string for {key}")
    return value


def _resources(values: dict) -> Iterator[dict]:
    modules = [values.get("root_module")]
    while modules:
        module = _object(modules.pop(), "plan module")
        for resource in _array(module, "resources"):
            yield _object(resource, "plan resource")
        modules.extend(_array(module, "child_modules"))


def _masked(mask, field: str | None) -> bool:
    # A true whole-object mask always blocks evidence. Attribute masks
    # describe values only, not the separately supplied managed resource type.
    if isinstance(mask, dict):
        mask = mask.get(field, False)
    if not isinstance(mask, bool):
        raise ValueError("invalid unknown or sensitive mask")
    return mask


def _change_masks(plan: dict) -> dict:
    masks = {}
    for entry in _array(plan, "resource_changes"):
        entry = _object(entry, "resource change")
        if "deposed" in entry:  # an old object at the same Terraform address
            continue
        address = _text(entry, "address")
        change = _object(entry.get("change"), "resource change details")
        if change.get("actions") in (["delete"], ["forget"]):
            continue
        if address in masks:
            raise ValueError("duplicate current resource change")
        masks[address] = (change.get("after_unknown", False), change.get("after_sensitive", False))
    return masks


def _use(purpose: str, scheme: str = "unknown", evidence: str | None = None) -> dict:
    return {
        "purpose": purpose,
        "scheme": scheme,
        "basis": "unknown" if scheme == "unknown" else "configured",
        "evidence": evidence,
    }


def _uses(field: str | None, value, evidence: str | None) -> list:
    if field == "encrypted":
        # https://docs.aws.amazon.com/ebs/latest/userguide/how-ebs-encryption-works.html
        # This is the configured bulk cipher, not a mode, wrapping algorithm,
        # or a claim about the deployed volume/account encryption defaults.
        scheme = "AES-256" if value is True else "plaintext" if value is False else "unknown"
        uses = [_use("bulk-encryption", scheme, evidence)]
        if value is not False:
            uses.append(_use("key-wrap"))
        return uses

    # HTTP on a frontend is plaintext even when the response redirects.
    # https://docs.cloud.google.com/load-balancing/docs/target-proxies
    if ((field == "protocol" and value == "HTTP") or
            (field is None and value == "google_compute_target_http_proxy")):
        return [_use("transport", "plaintext", evidence)]

    # Disabling secure transfer permits HTTP for REST; HTTPS may still be
    # used, so retain unknown key establishment and authentication. Neither
    # requiring HTTPS nor a minimum TLS version identifies a handshake.
    # https://learn.microsoft.com/en-us/azure/storage/common/storage-require-secure-transfer
    scheme = "plaintext" if field == "https_traffic_only_enabled" and value is False else "unknown"
    return [_use("transport", scheme, evidence), _use("key-establishment"),
            _use("authentication-signature")]


def collect(plan: dict) -> dict:
    """Return an inventory for supported managed resources in the planned state.

    Requires Terraform JSON format 1.x with the explicit complete-plan marker.
    No-op plans may be complete but not applyable. Unsupported resources are
    listed separately; an empty inventory is not a successful fleet check.
    """
    _object(plan, "Terraform plan")
    if not re.fullmatch(r"1\.[0-9]+", _text(plan, "format_version")):
        raise ValueError("unsupported Terraform plan format_version (expected 1.x)")
    if plan.get("complete") is not True:
        raise ValueError("Terraform must report complete=true; partial or legacy plan")
    if plan.get("errored", False) is not False:
        raise ValueError("cannot inventory an errored plan")
    if _array(plan, "deferred_changes") or _array(plan, "deferred_action_invocations"):
        raise ValueError("cannot inventory a plan with deferred changes")

    masks = _change_masks(plan)
    # Some plan producers also supply the documented proposed_unknown tree.
    proposed = {}
    if "proposed_unknown" in plan:
        for item in _resources(_object(plan["proposed_unknown"], "proposed_unknown")):
            address = _text(item, "address")
            if address in proposed:
                raise ValueError("duplicate resource in proposed_unknown")
            proposed[address] = item.get("values", True)

    assets, skipped = [], []
    seen = set()
    for item in _resources(_object(plan.get("planned_values"), "planned_values")):
        address = _text(item, "address")
        if address in seen:
            raise ValueError("duplicate resource address in planned values")
        seen.add(address)
        kind = _text(item, "type")
        mode = _text(item, "mode")
        provider = _text(item, "provider_name")
        spec = _RESOURCES.get((provider, kind))
        if mode != "managed" or spec is None:
            skipped.append(address)
            continue
        surface, field = spec
        values = _object(item.get("values", {}), "resource values")
        blocked = any(_masked(mask, field) for mask in (
            item.get("sensitive_values", False), proposed.get(address, False), *masks.get(address, ())
        ))
        if blocked:
            value, evidence = None, None
        elif field is None:
            value, evidence = kind, address
        else:
            value = values.get(field)
            evidence = f"{address}.{field}" if value is not None else None
        assets.append({"id": address, "surface": surface, "uses": _uses(field, value, evidence)})

    if not (masks.keys() <= seen and proposed.keys() <= seen):
        raise ValueError("planned_values is missing a resource from the proposed state")
    assets.sort(key=lambda asset: asset["id"])
    skipped.sort()
    return {"schema_version": 1, "assets": assets, "coverage": {"skipped_addresses": skipped}}
