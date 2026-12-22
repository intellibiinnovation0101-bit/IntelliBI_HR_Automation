"""
HTTPS for HRIntel (https://hr.intellibi.internal), like OperationsIntel's make-cert / enable-https / tls-status.

  On the Dell (where the IntelliBI Internal Root CA is kept):
    python hrintel_app/tls_tool.py make-cert --host hr.intellibi.internal --ip 192.168.1.204 --ca-dir C:\\Users\\...\\IntelliBI_PKI --out <folder>
      -> <folder>\\hrintel.crt, hrintel.key and intellibi_root_ca.crt (the PUBLIC root only, never its key)

  On the Office PC (after copying those three files into certs\\ of the HR Automation folder):
    python hrintel_app/tls_tool.py enable-https --host hr.intellibi.internal      [--off]
    python hrintel_app/tls_tool.py tls-status
  Getting the three files onto the Office PC without a USB stick, as SalesIntel / OperationsIntel get theirs (a
  private Google Drive release folder; HRIntel's releases are on GitHub, which must never hold a key):
    python hrintel_app/tls_tool.py fetch-cert --file-id <Drive file id> --sha256 <hash>
      -> downloads HRIntel_cert_<date>.zip with this folder's Google service account (as the attendance load does),
         or uses the newest HRIntel_cert_*.zip in Downloads (downloaded in the browser); checks the SHA-256 and
         writes ONLY hrintel.crt, hrintel.key and intellibi_root_ca.crt into certs\
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import shutil
import zipfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
import _bootstrap  # noqa: E402,F401
import config_loader  # noqa: E402
from hrintel import tls  # noqa: E402


CERT_FILES = ("hrintel.crt", "hrintel.key", tls.CA_CERT)


def _drive_bytes(file_id: str) -> bytes:
    """The zip from Google Drive with this folder's service account and impersonation (the attendance load's)."""
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload
    sa = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "")
    if not sa or not os.path.exists(sa):
        raise RuntimeError(f"no Google service-account key at {sa or 'credentials/service_account.json'}")
    who = str(config_loader.get("google_drive.impersonate", "") or "")
    creds = service_account.Credentials.from_service_account_file(sa, scopes=["https://www.googleapis.com/auth/drive"])
    if who:
        creds = creds.with_subject(who)
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    buf = io.BytesIO()
    dl = MediaIoBaseDownload(buf, drive.files().get_media(fileId=file_id, supportsAllDrives=True))
    done = False
    while not done:
        _, done = dl.next_chunk()
    return buf.getvalue()


def fetch_cert(a) -> int:
    data, src = None, ""
    if a.zip:
        data, src = Path(a.zip).read_bytes(), a.zip
    if data is None and a.file_id:
        try:
            data, src = _drive_bytes(a.file_id), "Google Drive (HRIntel Releases)"
        except Exception as e:  # noqa: BLE001
            print(f"Google Drive download did not work: {str(e)[:200]}")
    if data is None:
        dl = sorted((Path.home() / "Downloads").glob("HRIntel_cert_*.zip"), key=lambda q: q.stat().st_mtime, reverse=True)
        if dl:
            data, src = dl[0].read_bytes(), str(dl[0])
    if data is None:
        print("No certificate file found. Open the HRIntel Releases folder in Google Drive in the browser, download "
              "HRIntel_cert_*.zip (it lands in Downloads) and run this command again. Nothing was changed.")
        return 1
    got = hashlib.sha256(data).hexdigest()
    if got != a.sha256.strip().lower():
        print(f"The file from {src} is not the expected one (SHA-256 {got[:12]}...). Nothing was changed.")
        return 1
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sorted(z.namelist()) != sorted(CERT_FILES):
            print(f"Unexpected contents {z.namelist()}. Nothing was changed.")
            return 1
        out = ROOT / "certs"
        out.mkdir(exist_ok=True)
        for n in CERT_FILES:
            (out / n).write_bytes(z.read(n))
    print(f"OK  from {src} (SHA-256 checked) -> {out}:")
    for n in CERT_FILES:
        print(f"    {n}  {(out / n).stat().st_size} bytes")
    info = tls.cert_info(str(out / "hrintel.crt"))
    if info:
        print(f"    certificate: {info}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tls_tool")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make-cert")
    m.add_argument("--host", action="append", default=[])
    m.add_argument("--ip", action="append", default=[])
    m.add_argument("--ca-dir", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--days", type=int, default=730)
    e = sub.add_parser("enable-https")
    e.add_argument("--host", default="hr.intellibi.internal")
    e.add_argument("--off", action="store_true")
    sub.add_parser("tls-status")
    f = sub.add_parser("fetch-cert")
    f.add_argument("--file-id", default="")
    f.add_argument("--sha256", required=True)
    f.add_argument("--zip", default="", help="a downloaded HRIntel_cert_*.zip (default: the newest one in Downloads)")
    a = p.parse_args(argv)

    if a.cmd == "make-cert":
        out = Path(a.out)
        r = tls.make_cert(a.host, a.ip, a.ca_dir, str(out / "hrintel.crt"), str(out / "hrintel.key"), a.days)
        shutil.copyfile(r["ca_cert"], out / tls.CA_CERT)
        print(f"Certificate for {', '.join(r['names'])} ({a.days} days) in {out}:\n  hrintel.crt, hrintel.key, {tls.CA_CERT}\n"
              "Copy the three files to certs\\ of the HR Automation folder on the Office PC (USB). Never put them in git.")
        return 0

    if a.cmd == "fetch-cert":
        return fetch_cert(a)

    if a.cmd == "enable-https":
        if a.off:
            config_loader.save_local("hrintel.tls.enabled", False)
            config_loader.save_local("hrintel.tls.redirect_http", False)
            print("HTTPS off. Restart HRIntel to apply.")
            return 0
        t = dict((config_loader.get("hrintel", {}) or {}).get("tls") or {})
        t.update(enabled=True, https_port=int(t.get("https_port") or 8622), redirect_http=True, public_host=a.host, public_https_port=443)
        config_loader.save_local("hrintel.tls", t)
        c = tls.config(config_loader.get("hrintel", {}) or {}, ROOT)
        info = tls.cert_info(c["cert_file"])
        if not info:
            print(f"HTTPS is switched on, but {c['cert_file']} is MISSING: copy hrintel.crt, hrintel.key and {tls.CA_CERT} into certs\\ first.")
            return 1
        print(f"HTTPS ON: https://{a.host}/ (HRIntel port {c['https_port']}; browser pages on http move there; this PC's localhost does not).\n"
              f"Certificate for {', '.join(info['names'])} until {info['not_after']}. Restart HRIntel to apply.")
        return 0

    c = tls.config(config_loader.get("hrintel", {}) or {}, ROOT)
    info = tls.cert_info(c["cert_file"]) or {}
    print(f"HTTPS enabled: {c['enabled']}  port {c['https_port']}  redirect_http: {c['redirect_http']}  public host: {c['public_host'] or '-'}")
    print(f"Certificate: {c['cert_file']}  " + (f"until {info['not_after']} for {', '.join(info['names'])}" if info else "MISSING"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
