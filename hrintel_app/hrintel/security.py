"""Passwords, the signed session cookie and field encryption (the SalesIntel / OperationsIntel login pattern).

Passwords are kept only as bcrypt hashes. A person sets their own password through a one-time link; nobody else knows
it. Keys are created on first start in credentials/ (git-ignored) and never leave this computer.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bcrypt
from cryptography.fernet import Fernet

SESSION_HOURS = 12
SETUP_HOURS = 48
_DUMMY = bcrypt.hashpw(b"not-a-login", bcrypt.gensalt()).decode()


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """Takes the same time for an unknown login, so the answer does not tell which logins exist."""
    try:
        ok = bcrypt.checkpw((plain or "").encode("utf-8")[:72], (hashed or _DUMMY).encode("ascii"))
    except ValueError:
        return False
    return ok and bool(hashed)


def password_problem(new: str, confirm: str, email: str) -> Tuple[str, str]:
    """('', '') when acceptable, else (field, message)."""
    if not new or len(new) < 8:
        return "new", "The password must be at least 8 characters long."
    if new != new.strip():
        return "new", "The password cannot start or end with a space."
    if len(new.encode("utf-8")) > 72:
        return "new", "The password is too long (at most 72 characters)."
    if not re.search(r"[A-Za-z]", new) or not re.search(r"\d", new):
        return "new", "The password must contain at least one letter and one number."
    local = (email or "").lower().split("@")[0]
    if len(local) >= 4 and local in new.lower():
        return "new", "The password must not contain your login e-mail."
    if new != confirm:
        return "confirm", "The two passwords do not match."
    return "", ""


class Keys:
    def __init__(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        self.session = self._load(folder / "hrintel_session.key", lambda: secrets.token_urlsafe(48))
        self._fernet = Fernet(self._load(folder / "hrintel_data.key", lambda: Fernet.generate_key().decode()).encode())

    @staticmethod
    def _load(path: Path, make) -> str:
        if not path.exists():
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, "w") as fh:
                    fh.write(make())
            except FileExistsError:
                pass
        value = path.read_text().strip()
        if not value:
            raise RuntimeError(f"{path.name} is empty. Restore it from your backup: without it, encrypted fields cannot be read.")
        return value

    def encrypt(self, text: str) -> str:
        return self._fernet.encrypt(text.encode()).decode() if text else ""

    def decrypt(self, text: str) -> str:
        return self._fernet.decrypt(text.encode()).decode() if text else ""

    def encrypt_bytes(self, data: bytes) -> bytes:
        return self._fernet.encrypt(data)

    def decrypt_bytes(self, data: bytes) -> bytes:
        return self._fernet.decrypt(data)

    # ── session cookie: emp id, issue time and expiry, signed ───────────────
    def _sign(self, body: str) -> str:
        return base64.urlsafe_b64encode(hmac.new(self.session.encode(), body.encode(), hashlib.sha256).digest()).decode().rstrip("=")

    def token(self, emp_id: str) -> str:
        now = int(time.time())
        body = base64.urlsafe_b64encode(json.dumps([emp_id, now, now + SESSION_HOURS * 3600]).encode()).decode().rstrip("=")
        return f"{body}.{self._sign(body)}"

    def read_token(self, token: str) -> Optional[Tuple[str, int]]:
        body, _, sig = (token or "").partition(".")
        if not sig or not hmac.compare_digest(sig.encode(), self._sign(body).encode()):
            return None
        emp, issued, exp = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return (emp, issued) if exp > time.time() else None


def new_setup_code() -> Tuple[str, str]:
    """(code for the link, the hash that is stored)."""
    code = secrets.token_urlsafe(32)
    return code, hashlib.sha256(code.encode()).hexdigest()


def code_hash(code: str) -> str:
    return hashlib.sha256((code or "").encode()).hexdigest()


class Throttle:
    """At most `limit` failed logins per key inside `window` seconds (in memory)."""

    def __init__(self, limit: int = 8, window: int = 900):
        self.limit, self.window = limit, window
        self._f: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def wait(self, key: str) -> int:
        now = time.time()
        with self._lock:
            lst = self._f[key] = [t for t in self._f.get(key, []) if now - t < self.window]
            return int(self.window - (now - lst[0])) + 1 if len(lst) >= self.limit else 0

    def failed(self, key: str) -> None:
        with self._lock:
            self._f.setdefault(key, []).append(time.time())

    def reset(self, key: str) -> None:
        with self._lock:
            self._f.pop(key, None)
