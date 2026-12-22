"""
HTTPS for HRIntel (https://hr.intellibi.internal), like OperationsIntel's make-cert / enable-https / tls-status.

  On the Dell (where the IntelliBI Internal Root CA is kept):
    python hrintel_app/tls_tool.py make-cert --host hr.intellibi.internal --ip 192.168.1.204 --ca-dir C:\\Users\\...\\IntelliBI_PKI --out <folder>
      -> <folder>\\hrintel.crt, hrintel.key and intellibi_root_ca.crt (the PUBLIC root only, never its key)

  On the Office PC (after copying those three files into certs\\ of the HR Automation folder):
    python hrintel_app/tls_tool.py enable-https --host hr.intellibi.internal      [--off]
    python hrintel_app/tls_tool.py tls-status
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
import _bootstrap  # noqa: E402,F401
import config_loader  # noqa: E402
from hrintel import tls  # noqa: E402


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
    a = p.parse_args(argv)

    if a.cmd == "make-cert":
        out = Path(a.out)
        r = tls.make_cert(a.host, a.ip, a.ca_dir, str(out / "hrintel.crt"), str(out / "hrintel.key"), a.days)
        shutil.copyfile(r["ca_cert"], out / tls.CA_CERT)
        print(f"Certificate for {', '.join(r['names'])} ({a.days} days) in {out}:\n  hrintel.crt, hrintel.key, {tls.CA_CERT}\n"
              "Copy the three files to certs\\ of the HR Automation folder on the Office PC (USB). Never put them in git.")
        return 0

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
