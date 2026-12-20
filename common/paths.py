"""
================================================================================
  IntelliBI HR Automation — central path resolver  (common/paths.py)
  ------------------------------------------------------------------------------
  EVERY path in this project is derived from PROJECT_ROOT, discovered at run
  time from this file's own location (common/paths.py -> parents[1]).
  Copy the whole folder to any machine and every path still resolves.
================================================================================
"""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]

# ── layer / source folders ───────────────────────────────────────────────────
LAYER1_DIR = PROJECT_ROOT / "hr_data_collection"     # Layer 1: data collection
COMMON_DIR = PROJECT_ROOT / "common"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

# ── configuration & secrets ──────────────────────────────────────────────────
CONFIG_DIR = PROJECT_ROOT / "config"
CREDENTIALS_DIR = PROJECT_ROOT / "credentials"

# ── working / output folders ─────────────────────────────────────────────────
CACHE_DIR = PROJECT_ROOT / "cache"
LOGS_DIR = PROJECT_ROOT / "logs"
TEMP_DIR = PROJECT_ROOT / "temp"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_REPORTS_DIR = OUTPUT_DIR / "reports"
OUTPUT_EXPORTS_DIR = OUTPUT_DIR / "exports"

_ENSURE = (CACHE_DIR, LOGS_DIR, TEMP_DIR, OUTPUT_DIR, OUTPUT_REPORTS_DIR, OUTPUT_EXPORTS_DIR)


def ensure_dirs() -> None:
    """Create the writable working folders if missing (idempotent)."""
    for d in _ENSURE:
        d.mkdir(parents=True, exist_ok=True)
