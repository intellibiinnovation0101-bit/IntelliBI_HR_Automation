"""
================================================================================
  IntelliBI HR Automation — runtime bootstrap  (common/_bootstrap.py)
  ------------------------------------------------------------------------------
  Imported as the very first project import by every entry script. It:
    1. puts common/ and the project root on sys.path,
    2. seeds environment defaults (only when unset) anchored to PROJECT_ROOT,
    3. applies config/config.yaml to the environment,
    4. creates the writable working folders,
    5. optionally forces IPv4 name resolution (network.force_ipv4).
  Import side-effect only:   `import _bootstrap`
================================================================================
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ORIGINAL_ENV_KEYS = set(os.environ)

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_PROJECT_ROOT / "common"), str(_PROJECT_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import paths  # noqa: E402

paths.ensure_dirs()


def _setdefault(key, value):
    if value is not None and not os.environ.get(key):
        os.environ[key] = str(value)


_setdefault("GOOGLE_SERVICE_ACCOUNT_FILE", paths.CREDENTIALS_DIR / "service_account.json")
_setdefault("TMPDIR", paths.TEMP_DIR)
_setdefault("TEMP", paths.TEMP_DIR)
_setdefault("TMP", paths.TEMP_DIR)

try:
    import config_loader
    config_loader.apply_to_environment(_ORIGINAL_ENV_KEYS)
except Exception as _e:  # never let optional config break a run
    sys.stderr.write(f"[bootstrap] config.yaml not applied: {_e}\n")


def _force_ipv4() -> None:
    """Same fix as Sales/Ops: httplib2 never falls back from a dead IPv6 route."""
    import socket
    if getattr(socket, "_intellibi_ipv4_only", False):
        return
    _orig = socket.getaddrinfo

    def _v4(host, port, family=0, type=0, proto=0, flags=0):
        res = _orig(host, port, family, type, proto, flags)
        v4 = [r for r in res if r[0] == socket.AF_INET]
        return v4 or res

    socket.getaddrinfo = _v4
    socket._intellibi_ipv4_only = True


if os.environ.get("INTELLIBI_FORCE_IPV4", "").strip().lower() in ("1", "true", "yes", "on"):
    _force_ipv4()

PROJECT_ROOT = str(_PROJECT_ROOT)
