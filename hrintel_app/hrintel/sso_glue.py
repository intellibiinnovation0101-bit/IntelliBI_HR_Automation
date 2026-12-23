"""23-Dec-2026: IntelliBI sign-in (Phase 2) for HRIntel.

Switched OFF unless config/sso.json says "enabled": true (and the identity public key and this application's client
secret are present). "shadow": HRIntel's own login keeps working exactly as before; the IntelliBI sign-in is offered
beside it and every request is only observed (counted, a mismatch is logged). "enforce": only an IntelliBI sign-in
opens HRIntel; the people in "break_glass_ids" may still use HRIntel's own login, but only while "break_glass" is
true (off by default, every use logged).

HRIntel keeps its own roles. IntelliBI only says WHO the person is (the employee ID of the Employee Master) and that
HRIntel is on their list. A person who has no HRIntel login yet gets one at the first sign-in, with the base Employee
role only and no password of their own (so only IntelliBI can sign them in). Nobody is ever given an admin role here.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from .sso_client import SSOClient, SSOConfig

log = logging.getLogger("hrintel")
LOGIN_STATUSES = ("Active", "Probation", "Notice Period")


class HrSSO:
    def __init__(self, cfg: SSOConfig):
        self.cfg = cfg
        self.client = SSOClient(cfg)
        self.stats: Dict[str, int] = {"identity_matches": 0, "local_only": 0, "mismatch": 0, "refused": 0, "break_glass": 0, "provisioned": 0}
        self._lock = threading.Lock()

    def break_glass_ok(self, emp_id: Optional[str]) -> bool:
        return bool(self.cfg.enabled and self.cfg.break_glass and emp_id and emp_id in self.cfg.break_glass_ids)

    def refusal(self, request, emp_id: str) -> bool:
        """True = refuse this request (enforce mode, no matching IntelliBI identity). Shadow mode only observes."""
        if not self.cfg.enabled:
            return False
        p = self.client.identity(request)
        if not self.cfg.enforcing:
            with self._lock:
                if p and p["sub"] == emp_id:
                    self.stats["identity_matches"] += 1
                elif p:
                    self.stats["mismatch"] += 1
                    log.warning("IntelliBI shadow check: the HRIntel session (%s) and the IntelliBI identity (%s) are different people", emp_id, p["sub"])
                else:
                    self.stats["local_only"] += 1
            return False
        if p and p["sub"] == emp_id:
            return False
        if self.break_glass_ok(emp_id):
            with self._lock:
                self.stats["break_glass"] += 1
            return False
        with self._lock:
            self.stats["refused"] += 1
        return True

    def local_login_allowed(self, emp_id: Optional[str]) -> bool:
        if not self.cfg.enforcing:
            return True
        ok = self.break_glass_ok(emp_id)
        if ok:
            log.warning("IntelliBI break-glass: local HRIntel login used by %s", emp_id)
        return ok


def load(root: Path, cfg: Optional[SSOConfig] = None) -> HrSSO:
    cfg = cfg or SSOConfig.load(str(Path(root) / "config" / "sso.json"), str(Path(root) / "credentials" / "sso_client.secret"))
    return HrSSO(cfg)
