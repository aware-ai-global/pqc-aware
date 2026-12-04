"""Collect one certificate-verified OpenSSL s_client -brief diagnostic summary."""

import re


_VERSIONS = {"TLSv1.3": "TLS 1.3", "TLSv1.2": "TLS 1.2", "TLSv1.1": "TLS 1.1",
             "TLSv1": "TLS 1.0", "SSLv3": "SSL 3.0"}
# TLS NamedGroups, not generic KEM or signature names from the broader policy.
_GROUPS = {"X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024",
           "X25519Kyber768Draft00", "X25519", "secp256r1", "secp384r1"}
_FIELDS = {"Protocol version", "Ciphersuite", "Peer certificate", "Verification",
           "Negotiated TLS1.3 group", "Peer Temp Key", "Server Temp Key", "Hash used",
           "Signature type", "Verified peername", "Supported groups", "Requested Signature Algorithms",
           "Peer signing digest", "Peer signature type", "Supported Elliptic Curve Point Formats"}


def collect(text: str, asset: str) -> dict:
    """Read diagnostic text (not application output); do not contact the peer."""
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("expected a nonempty TLS asset ID")
    lines = [line for line in text.splitlines() if line]
    if lines and lines[0].startswith("Connecting to "):
        lines.pop(0)
    if not lines or lines.pop(0) != "CONNECTION ESTABLISHED":
        raise ValueError("expected one OpenSSL -brief connection summary")
    if lines and lines[-1] == "DONE":
        lines.pop()
    fields = {}
    for line in lines:
        label, sep, value = line.partition(": ")
        if not sep or label not in _FIELDS or label in fields or not value.strip():
            raise ValueError("unexpected or repeated OpenSSL diagnostic; expected one clean -brief summary")
        fields[label] = value
    cipher = fields.get("Ciphersuite", "")
    if (fields.get("Verification") != "OK" or not fields.get("Peer certificate")
            or not re.fullmatch(r"[A-Za-z0-9_-]+", cipher) or cipher in {"NONE", "0000"}
            or "Protocol version" not in fields):
        raise ValueError("expected a completed certificate-verified TLS handshake")
    version = _VERSIONS.get(fields["Protocol version"])
    group = fields.get("Negotiated TLS1.3 group")
    key_fields = {"Negotiated TLS1.3 group", "Peer Temp Key", "Server Temp Key"} & fields.keys()
    if len(key_fields) > 1 or (group is not None and version != "TLS 1.3"):
        raise ValueError("inconsistent OpenSSL key exchange diagnostics")
    if group is not None and not re.fullmatch(r"[A-Za-z0-9_-]+|\(null\)", group):
        raise ValueError("expected a single negotiated TLS group")

    def use(purpose, scheme=None, label=None):
        return {"purpose": purpose, "scheme": scheme or "unknown",
                "basis": "observed" if scheme else "unknown",
                "evidence": f"openssl:s_client-brief/{label}" if scheme else None}

    uses = [use("transport", version, "Protocol version"),
            use("key-establishment", group if group in _GROUPS else None, "Negotiated TLS1.3 group"),
            use("authentication-signature")]
    return {"schema_version": 1, "assets": [{"id": asset, "surface": "tls-connection", "uses": uses}]}
