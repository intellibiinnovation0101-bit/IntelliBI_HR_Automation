"""
HTTPS for HRIntel, https://hr.intellibi.internal, the same way as OperationsIntel and SalesIntel: the app serves HTTPS
itself with a certificate from the one private "IntelliBI Internal Root CA"; the office PC forwards port 443 of
HRIntel's own office address to it (hrintel_app/packaging/setup_internal_url.ps1). Off until config says so:

    hrintel:
      tls:
        enabled: false            # true = also serve HTTPS on https_port (HTTP on `port` keeps working)
        https_port: 8622          # 8620 = HTTP, 8621 = the sample-data copy
        cert_file: certs/hrintel.crt
        key_file: certs/hrintel.key
        redirect_http: false      # true = browser page requests on HTTP get 308 -> HTTPS (localhost never redirected)
        public_host: ""           # host name used in that redirect, e.g. hr.intellibi.internal
        public_https_port: 0      # the port users see (443 behind the office forward); 0 = https_port

`python hrintel_app/tls_tool.py make-cert --host hr.intellibi.internal --ca-dir <folder> --out <folder>` (on the Dell)
signs certs/hrintel.crt + .key with the existing root CA in <folder>. It never makes a second root CA.
"""
from __future__ import annotations

import datetime as _dt
import ipaddress
import os
from pathlib import Path
from typing import Dict, List, Optional

CA_CERT, CA_KEY = "intellibi_root_ca.crt", "intellibi_root_ca.key"
DEFAULTS = {"enabled": False, "https_port": 8622, "cert_file": "certs/hrintel.crt", "key_file": "certs/hrintel.key",
            "redirect_http": False, "public_host": "", "public_https_port": 0}
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")


def config(cfg: dict, root: Path) -> Dict[str, object]:
    raw = (cfg or {}).get("tls") or {}
    c = dict(DEFAULTS, **{k: v for k, v in (raw.items() if isinstance(raw, dict) else []) if k in DEFAULTS})
    c["enabled"] = bool(c["enabled"])
    c["redirect_http"] = bool(c["redirect_http"]) and c["enabled"]
    c["https_port"] = int(c["https_port"] or 8622)
    c["public_https_port"] = int(c.get("public_https_port") or 0) or c["https_port"]
    for k in ("cert_file", "key_file"):
        p = Path(str(c[k]))
        c[k] = str(p if p.is_absolute() else Path(root) / p)
    return c


def ready(c: dict) -> bool:
    return bool(c["enabled"]) and os.path.exists(c["cert_file"]) and os.path.exists(c["key_file"])


def cert_info(path: str) -> Optional[dict]:
    """{'not_after', 'days_left', 'names', 'issuer'} of a PEM certificate, or None."""
    if not path or not os.path.exists(path):
        return None
    try:
        from cryptography import x509
        with open(path, "rb") as fh:
            cert = x509.load_pem_x509_certificate(fh.read())
        end = getattr(cert, "not_valid_after_utc", None) or cert.not_valid_after.replace(tzinfo=_dt.timezone.utc)
        try:
            san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            names = [str(n) for n in san.get_values_for_type(x509.DNSName)] + [str(n) for n in san.get_values_for_type(x509.IPAddress)]
        except x509.ExtensionNotFound:
            names = []
        return {"not_after": end.strftime("%d-%b-%Y"), "names": names, "days_left": (end - _dt.datetime.now(_dt.timezone.utc)).days,
                "issuer": cert.issuer.rfc4514_string()}
    except Exception:  # noqa: BLE001
        return None


def health(c: dict) -> dict:
    if not c["enabled"]:
        return {"enabled": False}
    info = cert_info(c["cert_file"]) or {}
    port = c.get("public_https_port") or c["https_port"]
    url = f"https://{c['public_host']}{'' if port == 443 else f':{port}'}/" if c.get("public_host") else ""
    return {"enabled": True, "https_port": c["https_port"], "redirect_http": c["redirect_http"], "public_url": url,
            "cert_expires": info.get("not_after", "certificate missing"), "cert_days_left": info.get("days_left"),
            "warning": (not info) or info.get("days_left", 0) < 30}


def redirect_url(c: dict, host_header: str, path: str, query: str) -> Optional[str]:
    """Where an HTTP page request should go, or None (TLS off, redirect off, or a request on this PC)."""
    if not (c.get("enabled") and c.get("redirect_http")):
        return None
    host = (host_header or "").rsplit(":", 1)[0] if not (host_header or "").startswith("[") else host_header
    if host.lower() in LOCAL_HOSTS or path in ("/healthz", "/favicon.ico"):
        return None
    target = str(c.get("public_host") or host)
    port = int(c.get("public_https_port") or 0) or c["https_port"]
    return f"https://{target}{'' if port == 443 else f':{port}'}{path}" + (f"?{query}" if query else "")


def _write(path: str, data: bytes):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def make_cert(hosts: List[str], ips: List[str], ca_dir: str, cert_file: str, key_file: str, days: int = 730) -> dict:
    """A server certificate signed by the existing IntelliBI Internal Root CA (the one SalesIntel and OperationsIntel use)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    if not hosts and not ips:
        raise ValueError("give at least one --host or --ip")
    cp, kp = os.path.join(ca_dir, CA_CERT), os.path.join(ca_dir, CA_KEY)
    if not (os.path.exists(cp) and os.path.exists(kp)):
        raise RuntimeError(f"The IntelliBI Internal Root CA is not in {ca_dir} ({CA_CERT} + {CA_KEY}). HRIntel never makes a second root.")
    with open(cp, "rb") as fh:
        ca = x509.load_pem_x509_certificate(fh.read())
    with open(kp, "rb") as fh:
        ca_key = serialization.load_pem_private_key(fh.read(), password=None)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    san = [x509.DNSName(h) for h in hosts] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, (hosts or ips)[0]),
                                     x509.NameAttribute(NameOID.ORGANIZATION_NAME, "IntelliBI HRIntel")]))
            .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - _dt.timedelta(minutes=5)).not_valid_after(now + _dt.timedelta(days=days))
            .add_extension(x509.SubjectAlternativeName(san), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.KeyUsage(digital_signature=True, key_encipherment=True, content_commitment=False, data_encipherment=False,
                                         key_agreement=False, key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False),
                           critical=True)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    _write(cert_file, cert.public_bytes(serialization.Encoding.PEM))
    _write(key_file, key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    return {"ca_cert": cp, "cert_file": cert_file, "key_file": key_file, "names": hosts + ips}
