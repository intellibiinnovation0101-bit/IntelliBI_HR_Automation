"""
================================================================================
  IntelliBI HR Automation — configuration loader  (common/config_loader.py)
  ------------------------------------------------------------------------------
  Reads config/config.yaml. Precedence (highest first):
    1. a variable already set in the OS environment (ad-hoc run)
    2. config/config.yaml
    3. the project-root defaults from common/_bootstrap.py
  YAML is optional: a missing file or PyYAML never raises.
================================================================================
"""
from __future__ import annotations

import os
from pathlib import Path

import paths

CONFIG_YAML = paths.CONFIG_DIR / "config.yaml"

_KEY_TO_ENV = {
    "network.force_ipv4": "INTELLIBI_FORCE_IPV4",
    "google.service_account_file": "GOOGLE_SERVICE_ACCOUNT_FILE",
}
_PATH_VALUED_ENV = {"GOOGLE_SERVICE_ACCOUNT_FILE": paths.CREDENTIALS_DIR}

_cache = None


def load() -> dict:
    global _cache
    if _cache is not None:
        return _cache
    data = {}
    if CONFIG_YAML.exists():
        try:
            import yaml
            with open(CONFIG_YAML, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
        except Exception as e:  # noqa: BLE001
            import sys
            sys.stderr.write(f"[config_loader] could not read config.yaml: {e}\n")
            data = {}
    _cache = data if isinstance(data, dict) else {}
    return _cache


def get(dotted: str, default=None):
    node = load()
    for part in dotted.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return default
    return node


def _resolve_pathish(env_key: str, value: str) -> str:
    base = _PATH_VALUED_ENV.get(env_key)
    if base is None:
        return value
    p = Path(str(value)).expanduser()
    return str(p if p.is_absolute() else (base / str(value)))


def apply_to_environment(original_keys=None) -> None:
    original_keys = original_keys or set()
    for dotted, env_key in _KEY_TO_ENV.items():
        if env_key in original_keys:
            continue
        val = get(dotted, None)
        if val is None or val == "":
            continue
        os.environ[env_key] = str(_resolve_pathish(env_key, val))
