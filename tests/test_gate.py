from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from importlib.resources import files
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pqc_aware.checker import check
from pqc_aware.cli import main, read_json


class EvidenceGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = read_json(files("pqc_aware.skill").joinpath("references").joinpath("policy.json"))

    def setUp(self):
        self.use = {"purpose": "key-establishment", "scheme": "X25519MLKEM768", "basis": "configured", "evidence": "listener:all-groups"}
        self.inventory = {"schema_version": 1, "assets": [{"id": "edge", "surface": "tls", "uses": [self.use]}]}
        self.scope = {"schema_version": 1, "assets": [{"id": "edge", "required": {"key-establishment": ["configured"]}}]}

    def run_check(self, profile="enterprise", day="2026-12-04"):
        return check(self.inventory, self.scope, self.catalog, profile, date.fromisoformat(day))

    def test_profiles_do_not_share_a_universal_hybrid_allowlist(self):
        self.assertEqual(self.run_check()["verdict"], "pass")
        self.assertEqual(self.run_check("nss")["verdict"], "fail")

    def test_new_scheme_cannot_silently_pass(self):
        self.use["scheme"] = "vendor-new-group"
        self.assertEqual(self.run_check()["verdict"], "unknown")

    def test_pass_requires_deployment_evidence_and_the_specified_basis(self):
        for basis, ref in [("supported", "product page"), ("observed", "one connection"), ("configured", None)]:
            with self.subTest(basis=basis):
                self.use.update(basis=basis, evidence=ref)
                self.assertEqual(self.run_check()["verdict"], "unknown")

    def test_absent_asset_and_no_evidence_do_not_vacuously_pass(self):
        self.inventory["assets"].clear()
        self.assertEqual(self.run_check()["verdict"], "unknown")
        self.scope["assets"].clear()
        with self.assertRaises(ValueError):
            self.run_check()

    def test_allowed_frontend_does_not_hide_plaintext_origin(self):
        self.inventory["assets"].append({"id": "origin", "surface": "backend", "uses": [
            {"purpose": "transport", "scheme": "plaintext", "basis": "configured", "evidence": "target:HTTP"}]})
        report = self.run_check()
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual([f["asset"] for f in report["findings"] if f["status"] == "fail"], ["origin"])

    def test_waiver_is_narrow_expires_and_never_supplies_missing_evidence(self):
        self.use.update(purpose="key-wrap", scheme="RSA-OAEP")
        self.scope["assets"][0]["required"] = {"key-wrap": ["configured"]}
        self.scope["exceptions"] = [{"asset": "edge", "purpose": "key-wrap", "scheme": "RSA-OAEP", "owner": "backup team",
                                   "reason": "restore compatibility", "control": "isolate archive", "until": "2026-12-04"}]
        self.assertEqual(self.run_check()["verdict"], "waived")
        self.assertEqual(self.run_check(day="2026-12-05")["verdict"], "fail")
        self.use["evidence"] = None
        self.assertEqual(self.run_check()["verdict"], "unknown")

    def test_standalone_cli_contract(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            root = Path(tmp)
            inventory, scope = root / "i.json", root / "s.json"
            scope.write_text(json.dumps(self.scope))
            args = ["check", str(inventory), "--scope", str(scope), "--format", "json"]
            inventory.write_text(json.dumps(self.inventory))
            self.assertEqual(main(args), 0)
            self.assertEqual(json.loads(out.getvalue())["verdict"], "pass")
            self.assertEqual(main(args + ["--profile", "nss"]), 1)
            self.use["scheme"] = "unknown"
            inventory.write_text(json.dumps(self.inventory))
            self.assertEqual(main(args), 3)
            inventory.write_text('{"schema_version":1,"assets":[],"assets":[]}')
            self.assertEqual(main(args), 2)
            self.assertEqual(main(["install-skill", str(root)]), 0)
            standalone = root / "pqc-aware"
            self.assertEqual(read_json(standalone / "references" / "policy.json"), self.catalog)
            self.assertIn("name: pqc-aware", (standalone / "SKILL.md").read_text())
            self.assertEqual(main(["install-skill", str(root)]), 2)
