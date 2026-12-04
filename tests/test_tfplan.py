import json
import unittest

from pqc_aware.tfplan import collect


AWS = "registry.terraform.io/hashicorp/aws"


def resource(kind, name="web", **values):
    return {"address": f"{kind}.{name}", "mode": "managed", "type": kind,
            "provider_name": AWS, "values": values}


def plan(*resources, **metadata):
    return {"format_version": "1.2", "complete": True, "errored": False,
            "planned_values": {"root_module": {"resources": list(resources)}}, **metadata}


def uses_by_purpose(asset):
    return {use["purpose"]: use for use in asset["uses"]}


class TerraformPlanTests(unittest.TestCase):
    def test_distinct_listener_and_backend_hops_in_nested_modules(self):
        listener = resource("aws_lb_listener", protocol="HTTPS", port=443,
                            ssl_policy="ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09")
        backend = resource("aws_lb_target_group", protocol="HTTP", port=443)
        backend["address"] = 'module.api.module.inner[0].aws_lb_target_group.web["east"]'
        payload = plan(listener)
        payload["planned_values"]["root_module"]["child_modules"] = [{"address": "module.api",
            "child_modules": [{"address": "module.api.module.inner[0]", "resources": [backend]}]}]
        front, back = collect(payload)["assets"]
        self.assertEqual(front["id"], listener["address"])
        for purpose in ("transport", "key-establishment", "authentication-signature"):
            self.assertEqual(uses_by_purpose(front)[purpose]["scheme"], "unknown")
        self.assertEqual(back["surface"], "backend-target-group")
        self.assertEqual(uses_by_purpose(back)["transport"], {
            "scheme": "plaintext", "basis": "configured", "purpose": "transport",
            "evidence": f'{backend["address"]}.protocol',
        })

    def test_tcp_and_missing_protocol_are_not_plaintext(self):
        for kind in ("aws_lb_listener", "aws_alb_target_group"):
            for fields in ({"protocol": "TCP"}, {"protocol": "TLS"}, {"protocol": None},
                           {"port": 80}, {"protocol": "unrecognized"}):
                with self.subTest(kind=kind, fields=fields):
                    asset, = collect(plan(resource(kind, **fields)))["assets"]
                    self.assertEqual(uses_by_purpose(asset)["transport"]["scheme"], "unknown")

    def test_http_redirect_still_receives_plaintext(self):
        item = resource("aws_alb_listener", protocol="HTTP", default_action=[
            {"type": "redirect", "redirect": [{"protocol": "HTTPS"}]}])
        asset, = collect(plan(item))["assets"]
        self.assertEqual(uses_by_purpose(asset)["transport"]["scheme"], "plaintext")

    def test_ebs_reports_only_configured_bulk_strength(self):
        for fields, expected in [({"encrypted": True}, "AES-256"), ({"encrypted": False}, "plaintext"),
                                 ({"encrypted": None}, "unknown"), ({}, "unknown"),
                                 ({"encrypted": 0}, "unknown"), ({"encrypted": "true"}, "unknown"),
                                 ({"kms_key_id": "redacted-test-value"}, "unknown")]:
            with self.subTest(fields=fields):
                asset, = collect(plan(resource("aws_ebs_volume", **fields)))["assets"]
                uses = uses_by_purpose(asset)
                bulk = uses["bulk-encryption"]
                self.assertEqual(bulk["scheme"], expected)
                self.assertEqual(bulk["basis"], "unknown" if expected == "unknown" else "configured")
                if expected == "AES-256":
                    self.assertEqual(uses["key-wrap"]["scheme"], "unknown")

    def test_unknown_or_sensitive_marks_never_become_configured(self):
        for source in ("after_unknown", "after_sensitive", "sensitive_values", "proposed_unknown"):
            for marker in (True, {"encrypted": True}):
                with self.subTest(source=source, marker=marker):
                    volume = resource("aws_ebs_volume", encrypted=False)
                    payload = plan(volume)
                    if source == "sensitive_values":
                        volume[source] = marker
                    elif source == "proposed_unknown":
                        payload[source] = {"root_module": {"resources": [
                            {"address": volume["address"], "values": marker}]}}
                    else:
                        payload["resource_changes"] = [{"address": volume["address"],
                            "change": {"actions": ["update"], source: marker}}]
                    asset, = collect(payload)["assets"]
                    self.assertEqual(uses_by_purpose(asset)["bulk-encryption"]["scheme"], "unknown")

    def test_secrets_policy_names_and_old_state_not_emitted(self):
        marker = "do-not-print-this-marker"
        item = resource("aws_lb_listener", protocol=marker, ssl_policy=marker,
                        certificate_arn=marker, tags={"secret": marker})
        payload = plan(item, variables={"password": {"value": marker}},
                       prior_state={"values": marker}, resource_changes=[{
                           "address": item["address"], "change": {"actions": ["update"],
                           "before": {"protocol": "HTTP", "password": marker}}}])
        result = collect(payload)
        self.assertNotIn(marker, json.dumps(result))
        asset, = result["assets"]
        self.assertEqual(uses_by_purpose(asset)["transport"]["scheme"], "unknown")

    def test_unassessed_resources_never_masquerade_as_assessed(self):
        data = resource("aws_ebs_volume", encrypted=True)
        data.update(mode="data", address="data.aws_ebs_volume.web")
        custom = resource("aws_ebs_volume", encrypted=True)
        custom["provider_name"] = "registry.example.test/custom/aws"
        other = resource("aws_s3_bucket", encrypted=True)
        result = collect(plan(custom, data, other))
        self.assertEqual(result["assets"], [])
        self.assertEqual(result["coverage"]["skipped_addresses"],
                         sorted(x["address"] for x in (custom, data, other)))

    def test_rejects_partial_and_malformed_plans(self):
        incomplete = plan()
        del incomplete["complete"]
        for payload in (None, {"format_version": "1.0", "values": {}}, incomplete,
                        plan(complete=False), plan(complete=1), plan(errored=True),
                        plan(format_version="2.1"), plan(format_version="1.evil"),
                        plan(deferred_changes=[{}]), plan(deferred_action_invocations=[{}]),
                        plan(planned_values={}), plan(planned_values={"root_module": []}),
                        plan(planned_values={"root_module": {"child_modules": {}}}),
                        plan(resource("aws_ebs_volume"), resource("aws_ebs_volume")),
                        plan(resource_changes=[{"address": "aws_lb_listener.missing",
                                                "change": {"actions": ["create"]}}])):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                collect(payload)

    def test_noop_and_deleted_resources_do_not_imply_a_live_finding(self):
        payload = plan(applyable=False, resource_changes=[
            {"address": "aws_lb_listener.old", "change": {"actions": ["delete"],
                 "before": {"protocol": "HTTP"}}},
            {"address": "aws_lb_listener.forgotten", "change": {"actions": ["forget"]}},
            {"address": "aws_lb_listener.old", "deposed": "1234abcd", "change": {"actions": ["no-op"]}},
        ])
        self.assertEqual(collect(payload)["assets"], [])
