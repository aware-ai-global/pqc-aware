"""Evaluate declared evidence against a separately maintained coverage contract."""

from datetime import date
from typing import Any

BASIS = {"configured", "observed", "attested"}


def obj(value: Any, where: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{where}: expected an object")
    return value


def array(value: Any, where: str) -> list:
    if not isinstance(value, list):
        raise ValueError(f"{where}: expected a list")
    return value


def text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: expected nonempty text")
    return value


def records(document: dict, where: str) -> dict[str, dict]:
    obj(document, where)
    if type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        raise ValueError(f"{where}: expected schema_version 1")
    result = {}
    for row in array(document.get("assets"), f"{where}.assets"):
        ident = text(obj(row, where).get("id"), f"{where}.assets[].id")
        if ident in result:
            raise ValueError(f"{where}: duplicate asset id {ident!r}")
        result[ident] = row
    return result


def check(inventory: dict, scope: dict, catalog: dict, profile: str, as_of: date) -> dict:
    if profile not in catalog["profiles"]:
        raise ValueError(f"unknown policy profile: {profile!r}")
    rules = {r["purpose"]: r for r in catalog["rules"]}
    assets = records(inventory, "inventory")
    expected = records(scope, "scope")
    if not expected:
        raise ValueError("scope must require at least one asset")
    requirements = {}
    for ident, row in expected.items():
        purposes = obj(row.get("required"), f"{ident}.required")
        if not purposes:
            raise ValueError(f"{ident}: no required purposes")
        for purpose, bases in purposes.items():
            if purpose not in rules:
                raise ValueError(f"{ident}: unknown required purpose {purpose!r}")
            if not isinstance(bases, list) or not bases or not all(isinstance(b, str) and b in BASIS for b in bases):
                raise ValueError(f"{ident}.{purpose}: require configured, observed or attested evidence")
            requirements[ident, purpose] = set(bases)

    exceptions = {}
    for row in array(scope.get("exceptions", []), "scope.exceptions"):
        obj(row, "exception")
        for key in ("asset", "purpose", "scheme", "owner", "reason", "control", "until"):
            text(row.get(key), f"exception.{key}")
        key = (row["asset"], row["purpose"], row["scheme"])
        if key[:2] not in requirements or key in exceptions:
            raise ValueError(f"exception must uniquely identify an in-scope use: {key!r}")
        exceptions[key] = date.fromisoformat(row["until"]), row

    findings = []
    seen = set()
    for ident, asset in assets.items():
        text(asset.get("surface"), f"{ident}.surface")
        uses = array(asset.get("uses"), f"{ident}.uses")
        if not uses:
            findings.append(dict(asset=ident, status="unknown", reason="no uses assessed"))
        for use in uses:
            obj(use, f"{ident}.uses[]")
            purpose = text(use.get("purpose"), "use.purpose")
            scheme = text(use.get("scheme"), "use.scheme")
            basis = text(use.get("basis"), "use.basis")
            if basis not in BASIS and basis not in ("supported", "unknown"):
                raise ValueError(f"{ident}: invalid evidence basis {basis!r}")
            evidence = use.get("evidence")
            if evidence is not None and not isinstance(evidence, str):
                raise ValueError(f"{ident}: evidence must be a text reference or null")
            rule = rules.get(purpose)
            finding = dict(asset=ident, purpose=purpose, scheme=scheme, basis=basis, evidence=evidence)
            status = "unknown"
            if rule:
                finding["rule"] = rule["id"]
            if not rule:
                reason = "unmodeled purpose"
            elif basis not in BASIS or not (evidence and evidence.strip()):
                reason = "missing deployment evidence; product support alone is insufficient"
            else:
                seen.add((ident, purpose, basis))
                if scheme in rule["allow"][profile]:
                    status, reason = "pass", "scheme permitted for this use and evidence basis"
                elif scheme in rule["deny"] or any(scheme in schemes for schemes in rule["allow"].values()):
                    status, reason = "fail", "scheme disallowed by selected profile"
                    exception = exceptions.get((ident, purpose, scheme))
                    if exception:
                        until, row = exception
                        finding["exception"] = row
                        if as_of <= until:
                            status, reason = "waived", "explicit temporary exception, not a pass"
                        else:
                            reason = "temporary exception expired"
                else:
                    reason = "unknown scheme or not modeled by this rule"
            findings.append(dict(finding, status=status, reason=reason))
    for (ident, purpose), bases in requirements.items():
        for basis in sorted(bases):
            if (ident, purpose, basis) not in seen:
                findings.append(dict(asset=ident, purpose=purpose, rule=rules[purpose]["id"], basis=basis,
                                     status="unknown", reason="required evidence missing from inventory"))
    statuses = {f["status"] for f in findings}
    verdict = next(s for s in ("fail", "unknown", "waived", "pass") if s in statuses)
    return dict(profile=profile, policy_version=catalog["version"], as_of=as_of.isoformat(),
                verdict=verdict, findings=findings)
