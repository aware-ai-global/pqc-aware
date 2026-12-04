import unittest

from pqc_aware.tls_capture import collect


BRIEF = """Connecting to 192.0.2.1
CONNECTION ESTABLISHED
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: CN=private-name.example
Signature type: RSA-PSS
Verification: OK
Negotiated TLS1.3 group: X25519MLKEM768
DONE
"""
GROUP = "Negotiated TLS1.3 group: X25519MLKEM768"


class TLSCaptureTests(unittest.TestCase):
    def test_negotiated_fields_without_identity_disclosure(self):
        inventory = collect(BRIEF, "branch/client-to-ingress")
        row, = inventory["assets"]
        self.assertEqual(row["id"], "branch/client-to-ingress")
        transport, group, signature = row["uses"]
        self.assertEqual((transport["scheme"], transport["basis"]), ("TLS 1.3", "observed"))
        self.assertEqual((group["scheme"], group["basis"]), ("X25519MLKEM768", "observed"))
        self.assertIn("Negotiated TLS1.3 group", group["evidence"])
        self.assertEqual(signature["basis"], "unknown")
        self.assertNotIn("private-name", str(inventory))

    def test_no_group_inference(self):
        for replacement in ("", "Supported groups: X25519MLKEM768:X25519",
                            "Server Temp Key: X25519, 253 bits",
                            "Negotiated TLS1.3 group: ML-KEM-768"):
            with self.subTest(replacement=replacement):
                group = collect(BRIEF.replace(GROUP, replacement), "hop")["assets"][0]["uses"][1]
                self.assertEqual((group["scheme"], group["basis"], group["evidence"]),
                                 ("unknown", "unknown", None))

    def test_rejects_failed_incomplete_and_ambiguous(self):
        for capture in (BRIEF + BRIEF, BRIEF.replace("Verification: OK", "Verification error: expired"),
                        BRIEF.replace("Verification: OK", ""), BRIEF.replace("CONNECTION ESTABLISHED", ""),
                        BRIEF.replace("TLSv1.3", "TLSv1.2"), BRIEF + "read:errno=54\n",
                        BRIEF.replace(GROUP, GROUP + ":X25519"), BRIEF.replace(GROUP, GROUP + "\n" + GROUP)):
            with self.subTest(capture=capture), self.assertRaises(ValueError):
                collect(capture, "hop")
