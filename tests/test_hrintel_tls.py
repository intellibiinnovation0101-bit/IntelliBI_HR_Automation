"""HTTPS for https://hr.intellibi.internal: certificate from the shared root CA, redirect of browser pages, health."""
import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
from fastapi.testclient import TestClient  # noqa: E402

from hrintel import tls  # noqa: E402
from hrintel.server import create  # noqa: E402


def make_ca(folder: Path):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test Root")])
    now = dt.datetime.now(dt.timezone.utc)
    ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
          .not_valid_before(now).not_valid_after(now + dt.timedelta(days=30))
          .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True).sign(key, hashes.SHA256()))
    (folder / tls.CA_CERT).write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    (folder / tls.CA_KEY).write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                                        serialization.NoEncryption()))


def test_certificate_needs_the_existing_root(tmp_path):
    with pytest.raises(RuntimeError, match="never makes a second root"):
        tls.make_cert(["hr.intellibi.internal"], [], str(tmp_path), str(tmp_path / "a.crt"), str(tmp_path / "a.key"))
    make_ca(tmp_path)
    r = tls.make_cert(["hr.intellibi.internal"], ["192.168.1.204"], str(tmp_path), str(tmp_path / "c" / "hrintel.crt"), str(tmp_path / "c" / "hrintel.key"))
    info = tls.cert_info(r["cert_file"])
    assert info["names"] == ["hr.intellibi.internal", "192.168.1.204"] and "Test Root" in info["issuer"] and info["days_left"] >= 729


def test_pages_move_to_https_but_not_on_this_pc(tmp_path):
    cfg = {"tls": {"enabled": True, "redirect_http": True, "public_host": "hr.intellibi.internal", "public_https_port": 443}}
    with TestClient(create(cfg, tmp_path, worker=False), base_url="http://hr.intellibi.internal") as c:
        r = c.get("/employees?x=1", follow_redirects=False)
        assert r.status_code == 308 and r.headers["location"] == "https://hr.intellibi.internal/employees?x=1"
        h = c.get("/healthz").json()
        assert h["tls"]["enabled"] and h["tls"]["public_url"] == "https://hr.intellibi.internal/" and h["tls"]["warning"]
        assert c.get("/api/boot", follow_redirects=False).status_code != 308
    with TestClient(create(cfg, tmp_path, worker=False), base_url="http://localhost:8620") as c:
        assert c.get("/", follow_redirects=False).status_code == 200
    with TestClient(create({}, tmp_path, worker=False), base_url="http://hr.intellibi.internal") as c:
        assert c.get("/", follow_redirects=False).status_code == 200 and c.get("/healthz").json()["tls"] == {"enabled": False}
