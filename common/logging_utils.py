"""Centralized logger factory: console + logs/<name>.log (level from HR_LOG_LEVEL, default INFO)."""
from __future__ import annotations

import logging
import os
import sys

import paths


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    level = getattr(logging, os.environ.get("HR_LOG_LEVEL", "INFO").upper(), logging.INFO)
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S")
    paths.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(paths.LOGS_DIR / f"{name}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    logger.propagate = False
    return logger
