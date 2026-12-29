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
# 29-Dec-2026: one password per person. Why a setup link (or the list of who has a password) could not be had, in plain words.
WHY = {
    "off": "The IntelliBI sign-in is not switched on for HRIntel.",
    "not-director": "Only the Director can send IntelliBI setup links.",
    "no-identity": "You are in HRIntel with its own (emergency) login. Sign in with IntelliBI, then send the link from here; or use Send setup link on the IntelliBI access page.",
    "unreachable": "The IntelliBI sign-in service did not answer. Try again in a minute, or use Send setup link on the IntelliBI access page.",
    "ended": "Your IntelliBI sign-in has ended. Sign in again, then send the link.",
    "not-admin": "Only the Director can send IntelliBI setup links.",
    "unknown": "The IntelliBI sign-in does not know this employee yet. Check that the Employee Master has a work e-mail for them, then try again.",
    "admin": "The Director's own IntelliBI password is changed on the IntelliBI sign-in page (Account), not from HRIntel.",
    "suspended": "This person is suspended in IntelliBI access. Reinstate them on the IntelliBI access page first.",
    "status": "This employee's status does not allow a sign-in.",
}


def why_text(r: Dict[str, Any]) -> str:
    return "" if r.get("ok") else WHY.get(str(r.get("why") or ""), WHY["unreachable"])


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

    # ---- 29-Dec-2026: one password per person. HRIntel asks the IntelliBI sign-in service for the Director who is signed in here.
    # HRIntel proves itself with its client secret and names the Director's IntelliBI session; the sign-in service decides whether
    # that person may manage access. No password and no stored link ever passes through HRIntel.
    def _ask(self, request, me: str, path: str, **more) -> Dict[str, Any]:
        if not self.cfg.enabled:
            return {"ok": False, "why": "off"}
        p = self.client.identity(request)
        if not p or p.get("sub") != me:               # no IntelliBI identity, or it is another person's than this HRIntel session
            return {"ok": False, "why": "no-identity"}
        r = self.client._post(path, dict({"app": self.cfg.app, "secret": self.cfg.secret, "sid": p["sid"]}, **more))
        return r if isinstance(r, dict) and "ok" in r else {"ok": False, "why": "unreachable"}

    def people_status(self, request, me: str) -> Dict[str, Any]:
        """Where each person stands with the IntelliBI sign-in (password set, link waiting, none...), for the Users page."""
        return self._ask(request, me, "/api/app/people-status")

    def setup_link(self, request, me: str, emp_id: str, reset: bool = False) -> Dict[str, Any]:
        """The person's one-time IntelliBI setup link (a person who already has a password gets none unless `reset`)."""
        return self._ask(request, me, "/api/app/setup-link", emp_id=emp_id, reset=bool(reset))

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
