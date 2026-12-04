from datetime import date
from importlib.resources import files
import json
import unittest

from pqc_aware.checker import check
from pqc_aware.cli import read_json
from pqc_aware.tfplan import collect


GOOGLE = "registry.terraform.io/hashicorp/google"
AZURE = "registry.terraform.io/hashicorp/azurerm"
HTTP = "google_compute_target_http_proxy"
HTTPS = "google_compute_target_https_proxy"
STORAGE = "azurerm_storage_account"
HTTPS_ONLY = "https_traffic_only_enabled"


def resource(provider, kind, name="example", **values):
    return {"mode": "managed", "provider_name": provider, "type": kind,
            "address": f"module.edge.{kind}.{name}", "values": values}


def module_tree(*items):
    return {"root_module": {"child_modules": [{"address": "module.edge", "resources": list(items)}]}}


def plan(*items):
    return {"format_version": "1.2", "complete": True, "planned_values": module_tree(*items)}


class MulticloudPlanTests(unittest.TestCase):
    def test_only_the_http_proxy_frontend_is_configured_plaintext(self):
        secret = "not-for-the-report"
        http = resource(GOOGLE, HTTP, url_map=secret)
        https = resource(GOOGLE, HTTPS, ssl_policy=secret, ssl_certificates=[secret])
        # The proxy type does not depend on determining its URL map or contents.
        payload = plan(http, https)
        payload["resource_changes"] = [{"address": http["address"], "change": {
            "actions": ["create"], "after_unknown": {"url_map": True}}}]
        inventory = collect(payload)
        assets = {a["id"]: a for a in inventory["assets"]}
        self.assertEqual(assets[http["address"]]["uses"], [{
            "purpose": "transport", "basis": "configured", "scheme": "plaintext",
            "evidence": http["address"],
        }])
        self.assertEqual({(u["purpose"], u["basis"], u["scheme"]) for u in assets[https["address"]]["uses"]}, {
            (p, "unknown", "unknown") for p in ("transport", "key-establishment", "authentication-signature")
        })
        self.assertNotIn(secret, json.dumps(inventory))

    def test_storage_https_only_is_a_boolean_policy_not_a_handshake(self):
        for fields, scheme, basis in [({HTTPS_ONLY: False}, "plaintext", "configured"),
                                      ({HTTPS_ONLY: True}, "unknown", "unknown"),
                                      ({HTTPS_ONLY: 0}, "unknown", "unknown"),
                                      ({HTTPS_ONLY: "HTTP"}, "unknown", "unknown"),
                                      ({"enable_https_traffic_only": False}, "unknown", "unknown"),
                                      ({}, "unknown", "unknown")]:
            with self.subTest(fields=fields):
                secret = "hidden-storage-credential"
                account = resource(AZURE, STORAGE, min_tls_version="TLS1_3", primary_access_key=secret, **fields)
                inventory = collect(plan(account))
                asset, = inventory["assets"]
                uses = {u["purpose"]: u for u in asset["uses"]}
                self.assertEqual(uses["transport"], {
                    "purpose": "transport", "scheme": scheme, "basis": basis,
                    "evidence": f'{account["address"]}.{HTTPS_ONLY}' if HTTPS_ONLY in fields else None,
                })
                for purpose in ("key-establishment", "authentication-signature"):
                    self.assertEqual(uses[purpose]["scheme"], "unknown")
                self.assertNotIn(secret, json.dumps(inventory))

    def test_masks_block_plaintext_evidence(self):
        for source in ("sensitive_values", "after_unknown", "after_sensitive", "proposed_unknown"):
            for provider, kind, fields, mask in ((GOOGLE, HTTP, {}, True),
                                                (AZURE, STORAGE, {HTTPS_ONLY: False}, {HTTPS_ONLY: True})):
                with self.subTest(source=source, provider=provider):
                    item = resource(provider, kind, **fields)
                    payload = plan(item)
                    if source == "sensitive_values":
                        item[source] = mask
                    elif source == "proposed_unknown":
                        payload[source] = module_tree({"address": item["address"], "values": mask})
                    else:
                        payload["resource_changes"] = [{"address": item["address"], "change": {
                            "actions": ["update"], source: mask}}]
                    asset, = collect(payload)["assets"]
                    for use in asset["uses"]:
                        self.assertEqual((use["basis"], use["scheme"], use["evidence"]), ("unknown", "unknown", None))

    def test_skips_wrong_provider_type_pair_data_and_unsupported_resources(self):
        data = resource(AZURE, STORAGE, "data", **{HTTPS_ONLY: False})
        data.update(mode="data", address="module.edge.data.azurerm_storage_account.example")
        skipped = [resource(AZURE, HTTP), resource(GOOGLE, STORAGE), resource(GOOGLE + "-beta", HTTP, "beta"),
                   resource("google", HTTP, "short"), resource("azurerm", STORAGE, "short"),
                   resource("aws", "aws_lb_listener", protocol="HTTP"), data,
                   resource(GOOGLE, "google_compute_region_target_http_proxy"),
                   resource(AZURE, "azurerm_storage_container")]
        inventory = collect(plan(*skipped))
        self.assertEqual(inventory["assets"], [])
        self.assertEqual(inventory["coverage"]["skipped_addresses"], sorted(r["address"] for r in skipped))

    def test_transport_gate_fails_on_plaintext_but_does_not_pass_on_https(self):
        catalog = read_json(files("pqc_aware.skill").joinpath("references").joinpath("policy.json"))
        for item, expected in [(resource(AZURE, STORAGE, **{HTTPS_ONLY: False}), "fail"),
                               (resource(AZURE, STORAGE, **{HTTPS_ONLY: True}), "unknown"),
                               (resource(GOOGLE, HTTP), "fail"), (resource(GOOGLE, HTTPS), "unknown")]:
            with self.subTest(item=item):
                scope = {"schema_version": 1, "assets": [{"id": item["address"], "required": {"transport": ["configured"]}}]}
                report = check(collect(plan(item)), scope, catalog, "enterprise", date(2026, 12, 4))
                self.assertEqual(report["verdict"], expected)
                self.assertEqual({f["status"] for f in report["findings"] if f["purpose"] == "transport"}, {expected})
