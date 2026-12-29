"""IntelliBI sign-in for an application (the relying-party side). One identical copy of this file lives in SalesIntel,
HRIntel, OperationsIntel and the identity service; each application mounts it behind its own switch (config/sso.json,
"enabled": false by default) and keeps its own roles, hierarchy and cookie.

Flow (proposal section 2):  /sso/login -> identity /authorize -> /sso/callback?code -> server-to-server exchange ->
a signed identity (Ed25519; this side only verifies) -> the application maps the employee ID to its own user and issues
its own cookie through `issue_local`.  The signed identity is also kept in the HttpOnly cookie `ibi_sso`, so the backend
of every request can check that THIS application is still on the person's list (manual URLs are refused) and that
the central session has not ended (back-channel logout, a one-minute heartbeat and a revocation list).

If the identity service is unreachable, existing sessions simply continue; only new sign-ins wait.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set

from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

try:
    from .sso_switcher import cards_script as cards_js, script as switcher_js
    from . import intellibi_theme as _theme
except ImportError:      # pragma: no cover
    from sso_switcher import cards_script as cards_js, script as switcher_js
    import intellibi_theme as _theme

COOKIE_ID = "ibi_sso"
COOKIE_STATE = "ibi_sso_state"
PREFIX = "ibi1."
HEARTBEAT_SECONDS = 60


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_token(public_pem: str, token: str, aud: str, typ: str, now: float) -> Optional[Dict[str, Any]]:
    try:
        if not token or not token.startswith(PREFIX):
            return None
        body_s, sig_s = token[len(PREFIX):].split(".", 1)
        body, sig = _unb64(body_s), _unb64(sig_s)
        # public_pem may hold more than one key (the new and the old one during a key rotation): any of them may have signed it
        blocks = [b + "-----END PUBLIC KEY-----\n" for b in public_pem.split("-----END PUBLIC KEY-----") if "BEGIN PUBLIC KEY" in b]
        ok = False
        for blk in blocks or [public_pem]:
            try:
                pub = serialization.load_pem_public_key(blk.strip().encode())
                assert isinstance(pub, Ed25519PublicKey)
                pub.verify(sig, body)
                ok = True
                break
            except Exception:
                continue
        if not ok:
            return None
        p = json.loads(body)
        if p.get("aud") != aud or p.get("typ") != typ or int(p.get("exp", 0)) < int(now):
            return None
        return p
    except Exception:
        return None


def safe_next(n: str) -> str:
    """Only a path on this same application (never another address)."""
    n = n or "/"
    if not n.startswith("/") or n.startswith("//") or "\\" in n or "\n" in n or "\r" in n or n.startswith("/sso/"):
        return "/"
    return n


@dataclass
class SSOConfig:
    enabled: bool = False
    app: str = ""                    # sales | hr | ops | placement
    identity_url: str = ""           # https://id.intellibi.internal  (what the browser is sent to)
    identity_internal_url: str = ""  # optional: address for server-to-server calls when it differs (tests, demos)
    public_key: str = ""             # PEM text of the identity service's public key
    secret: str = ""                 # this application's client secret (from credentials/, never from config/)
    secure_cookie: bool = True
    verify_tls: bool = True
    mode: str = "shadow"             # shadow: the application's own login keeps working beside IntelliBI sign-in; enforce: only IntelliBI sign-in
    break_glass: bool = False        # enforce mode only: the listed people may still use this application's own login (off by default)
    break_glass_ids: List[str] = field(default_factory=lambda: ["IBI-0001"])

    @classmethod
    def load(cls, cfg_path: str, secret_path: str = "") -> "SSOConfig":
        c = cls()
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return c
        for k in ("enabled", "app", "identity_url", "identity_internal_url", "secure_cookie", "verify_tls", "mode", "break_glass", "break_glass_ids"):
            if k in d:
                setattr(c, k, d[k])
        pk = d.get("public_key", "")
        if pk and not pk.startswith("-----") and os.path.exists(os.path.join(os.path.dirname(cfg_path), pk)):
            pk = open(os.path.join(os.path.dirname(cfg_path), pk), "r", encoding="utf-8").read()
        c.public_key = pk
        if secret_path and os.path.exists(secret_path):
            c.secret = open(secret_path, "r", encoding="utf-8").read().strip()
        c.enabled = bool(c.enabled and c.app and c.identity_url and c.public_key and c.secret)
        c.mode = "enforce" if str(c.mode).lower() == "enforce" else "shadow"
        return c

    @property
    def enforcing(self) -> bool:
        return bool(self.enabled and self.mode == "enforce")


class SSOClient:
    def __init__(self, cfg: SSOConfig, *, post: Optional[Callable[[str, Dict[str, Any]], Optional[Dict[str, Any]]]] = None,
                 now: Callable[[], float] = time.time, background: bool = True):
        self.cfg, self.now, self.background = cfg, now, background
        self._post = post or self._http_post
        self.dead_sids: Set[str] = set()
        self.dead_emps: Dict[str, int] = {}          # employee ID -> identities issued at or before this time are void
        self._beat: Dict[str, float] = {}
        self._day: Dict[str, Any] = {}        # sid -> (time read, answer): the header clock is read at most every 15 s per session
        self._theme: Dict[str, Any] = {}      # sid -> (time read, theme)
        self._rev_since, self._rev_at = 0, 0.0
        self._lock = threading.Lock()

    # ---- transport (server to server)
    def _http_post(self, path: str, body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            req = urllib.request.Request((self.cfg.identity_internal_url or self.cfg.identity_url).rstrip("/") + path, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            ctx = None
            if not self.cfg.verify_tls:
                import ssl
                ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=4, context=ctx) as r:
                return json.load(r)
        except Exception:
            return None

    # ---- steps
    def login_url(self, state: str) -> str:
        return f"{self.cfg.identity_url.rstrip('/')}/authorize?" + urllib.parse.urlencode({"app": self.cfg.app, "state": state})

    def exchange(self, code: str, state: str) -> Optional[Dict[str, Any]]:
        r = self._post("/api/token", {"app": self.cfg.app, "secret": self.cfg.secret, "code": code, "state": state})
        tok = (r or {}).get("identity")
        claims = verify_token(self.cfg.public_key, tok, self.cfg.app, "identity", self.now()) if tok else None
        if not claims or self.cfg.app not in [a["key"] for a in claims.get("apps", [])]:
            return None
        claims["_token"] = tok
        return claims

    def logout_notice(self, token: str) -> bool:
        p = verify_token(self.cfg.public_key, token, self.cfg.app, "logout", self.now())
        if not p:
            return False
        with self._lock:
            if p.get("sid"):
                self.dead_sids.add(p["sid"])
            elif p.get("sub"):
                self.dead_emps[p["sub"]] = int(self.now())
        return True

    def identity(self, request) -> Optional[Dict[str, Any]]:
        """The verified identity of this request, or None: no cookie, forged, expired, not for this application,
        central session ended, or this application no longer on the person's list. The backend calls this on every
        protected request (alongside its own cookie)."""
        if not self.cfg.enabled:
            return None
        tok = request.cookies.get(COOKIE_ID, "")
        p = verify_token(self.cfg.public_key, tok, self.cfg.app, "identity", self.now())
        if not p or self.cfg.app not in [a["key"] for a in p.get("apps", [])]:
            return None
        with self._lock:
            if p["sid"] in self.dead_sids or self.dead_emps.get(p["sub"], 0) >= p["iat"]:
                return None
        return self._heartbeat(p)

    def _heartbeat(self, p: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        t = self.now()
        sid = p["sid"]
        if t - self._beat.get(sid, 0) < HEARTBEAT_SECONDS:
            return p
        self._beat[sid] = t
        r = self._post("/api/session/check", {"app": self.cfg.app, "secret": self.cfg.secret, "sid": sid})
        if r is None:                         # identity unreachable: existing sessions continue
            return p
        if r.get("state") != "ok":
            with self._lock:
                self.dead_sids.add(sid)
            return None
        p = dict(p)
        p["apps"] = r.get("apps", p["apps"])  # the live list: access granted or revoked shows at the next beat
        return p

    def claim(self, sid: str, kind: str) -> Dict[str, Any]:
        """Ask for today's welcome / reminder card: the central service hands it to the first portal or tab that asks."""
        r = self._post("/api/day/claim", {"app": self.cfg.app, "secret": self.cfg.secret, "sid": sid, "kind": kind})
        self._day.pop(sid, None)
        return r if isinstance(r, dict) else {"card": None}

    def quiet(self, sid: str, on: bool) -> bool:
        """The person's own switch for festival cards."""
        r = self._post("/api/day/quiet", {"app": self.cfg.app, "secret": self.cfg.secret, "sid": sid, "on": bool(on)})
        return bool(isinstance(r, dict) and r.get("ok"))

    def day(self, sid: str) -> Dict[str, Any]:
        """The working-day record for the header clock ({"enabled": False} when switched off or unreachable). Cached for
        15 s per session, and an unreachable identity service just shows the last answer: the clock is never worth a delay."""
        t = self.now()
        hit = self._day.get(sid)
        if hit and t - hit[0] < 15:
            return hit[1]
        r = self._post("/api/day", {"app": self.cfg.app, "secret": self.cfg.secret, "sid": sid})
        if r is None:
            return hit[1] if hit else {"enabled": False}
        if len(self._day) > 500:
            self._day = {k: v for k, v in self._day.items() if t - v[0] < 60}
        self._day[sid] = (t, r)
        return r

    def theme(self, sid: str) -> str:
        """The person's saved appearance ('' = Classic Light). Cached 15 s per session; an unreachable identity service
        just keeps the last answer (the look is never worth a delay)."""
        t = self.now()
        hit = self._theme.get(sid)
        if hit and t - hit[0] < 15:
            return hit[1]
        r = self._post("/api/theme", {"app": self.cfg.app, "secret": self.cfg.secret, "sid": sid, "op": "get"})
        if not isinstance(r, dict) or "theme" not in r:
            return hit[1] if hit else ""
        if len(self._theme) > 500:
            self._theme = {k: v for k, v in self._theme.items() if t - v[0] < 60}
        self._theme[sid] = (t, str(r["theme"]))
        return str(r["theme"])

    def set_theme(self, sid: str, value: str) -> bool:
        """The person's own choice, saved centrally so every portal and device shows the same look."""
        r = self._post("/api/theme", {"app": self.cfg.app, "secret": self.cfg.secret, "sid": sid, "op": "set", "theme": value})
        ok = bool(isinstance(r, dict) and r.get("ok"))
        if ok:
            self._theme[sid] = (self.now(), value)
        return ok

    @property
    def enforcing(self) -> bool:
        return self.cfg.enforcing

    def logout_path(self, request) -> str:
        """Where the application's own Logout should go: the IntelliBI logout (ends every application) when this
        browser signed in through IntelliBI, else '' (the application's own logout is enough)."""
        return "/sso/logout" if self.cfg.enabled and request.cookies.get(COOKIE_ID) else ""

    # ---- the routes
    def router(self, *, issue_local: Callable[[Any, Dict[str, Any], Any], bool], clear_local: Callable[[Any], None]):
        """issue_local(request, identity, response) -> True once the application's own cookie is set for the person with
        that employee ID (False: no such user here). clear_local(response) deletes the application's own cookie."""
        r = APIRouter()
        sec = self.cfg.secure_cookie

        @r.get("/sso/login")
        def sso_login(request: Request, next: str = "/"):
            if not self.cfg.enabled:
                return Response(status_code=404)
            nonce = secrets.token_urlsafe(16)
            resp = RedirectResponse(self.login_url(nonce), status_code=302)
            resp.set_cookie(COOKIE_STATE, nonce + "." + base64.urlsafe_b64encode(safe_next(next).encode()).decode().rstrip("="),
                            max_age=600, httponly=True, samesite="lax", secure=sec, path="/")
            return resp

        @r.get("/sso/callback")
        def sso_callback(request: Request, code: str = "", state: str = ""):
            if not self.cfg.enabled:
                return Response(status_code=404)
            ck = request.cookies.get(COOKIE_STATE, "")
            nonce, _, nxt = ck.partition(".")
            if not code or not nonce or not secrets.compare_digest(nonce, state or "-"):
                return RedirectResponse("/sso/login", status_code=302)
            ident = self.exchange(code, state)
            if not ident:
                return HTMLResponse(_msg("Sign-in did not complete", "The sign-in code was not accepted. Please try again."), status_code=403)
            try:
                dest = safe_next(_unb64(nxt).decode()) if nxt else "/"
            except Exception:
                dest = "/"
            resp = RedirectResponse(dest, status_code=302)
            if not issue_local(request, ident, resp):
                return HTMLResponse(_msg("No account here", "You can sign in to IntelliBI, but you have no user in this application yet. Please contact the Director."), status_code=403)
            resp.set_cookie(COOKIE_ID, ident["_token"], max_age=max(60, int(ident["exp"] - self.now())), httponly=True,
                            samesite="lax", secure=sec, path="/")
            resp.delete_cookie(COOKIE_STATE, path="/")
            return resp

        @r.get("/sso/status")
        def sso_status():
            """Public, tells the sign-in page what to offer. Nothing about people or keys."""
            return JSONResponse({"enabled": bool(self.cfg.enabled), "mode": self.cfg.mode if self.cfg.enabled else "off",
                                 "break_glass": bool(self.cfg.enabled and self.cfg.break_glass)},
                                headers={"Cache-Control": "no-store"})

        @r.get("/sso/logout")
        def sso_logout(request: Request):
            resp = RedirectResponse(self.cfg.identity_url.rstrip("/") + "/logout", status_code=302) if self.cfg.enabled else RedirectResponse("/", status_code=302)
            clear_local(resp)
            resp.delete_cookie(COOKIE_ID, path="/")
            return resp

        @r.post("/sso/backchannel-logout")
        async def sso_back(request: Request):
            try:
                tok = (await request.json()).get("token", "")
            except Exception:
                tok = ""
            return JSONResponse({"ok": True}) if self.logout_notice(tok) else JSONResponse({"ok": False}, status_code=400)

        @r.get("/sso/apps")
        def sso_apps(request: Request):
            p = self.identity(request)
            if not p:
                return JSONResponse({"error": "not signed in"}, status_code=401)
            return JSONResponse({"apps": p["apps"], "active": self.cfg.app, "name": p["name"]}, headers={"Cache-Control": "no-store"})

        @r.get("/sso/day")
        def sso_day(request: Request):
            p = self.identity(request)
            body = self.day(p["sid"]) if p else {"enabled": False}
            return JSONResponse(body, headers={"Cache-Control": "no-store"})

        @r.post("/sso/day/claim")
        async def sso_day_claim(request: Request):
            p = self.identity(request)
            if not p or request.headers.get("x-ibi") != "1":      # a page on another site cannot send this header
                return JSONResponse({"card": None}, status_code=403 if p else 401, headers={"Cache-Control": "no-store"})
            try:
                kind = str((await request.json()).get("kind", ""))
            except Exception:
                kind = ""
            return JSONResponse(self.claim(p["sid"], kind), headers={"Cache-Control": "no-store"})

        @r.post("/sso/day/quiet")
        async def sso_day_quiet(request: Request):
            p = self.identity(request)
            if not p or request.headers.get("x-ibi") != "1":
                return JSONResponse({"ok": False}, status_code=403 if p else 401, headers={"Cache-Control": "no-store"})
            try:
                on = bool((await request.json()).get("on"))
            except Exception:
                return JSONResponse({"ok": False}, status_code=400, headers={"Cache-Control": "no-store"})
            ok = self.quiet(p["sid"], on)
            return JSONResponse({"ok": ok}, status_code=200 if ok else 502, headers={"Cache-Control": "no-store"})

        @r.get("/sso/theme")
        def sso_theme(request: Request):
            if not self.cfg.enabled:
                return JSONResponse({"enabled": False}, headers={"Cache-Control": "no-store"})
            p = self.identity(request)
            if not p:
                return JSONResponse({"enabled": True, "error": "not signed in"}, status_code=401, headers={"Cache-Control": "no-store"})
            return JSONResponse({"enabled": True, "theme": self.theme(p["sid"])}, headers={"Cache-Control": "no-store"})

        @r.post("/sso/theme")
        async def sso_theme_set(request: Request):
            if not self.cfg.enabled:
                return JSONResponse({"enabled": False, "ok": False}, headers={"Cache-Control": "no-store"})
            p = self.identity(request)
            if not p or request.headers.get("x-ibi") != "1":      # a page on another site cannot send this header
                return JSONResponse({"ok": False}, status_code=403 if p else 401, headers={"Cache-Control": "no-store"})
            try:
                v = str((await request.json()).get("theme", ""))
            except Exception:
                return JSONResponse({"ok": False}, status_code=400, headers={"Cache-Control": "no-store"})
            if v and v not in _theme.THEMES:
                return JSONResponse({"ok": False}, status_code=400, headers={"Cache-Control": "no-store"})
            ok = self.set_theme(p["sid"], v)
            return JSONResponse({"ok": ok}, status_code=200 if ok else 502, headers={"Cache-Control": "no-store"})

        @r.get("/sso/cards.js")
        def sso_cards_js(fx: int = 0):
            if not self.cfg.enabled:
                return Response("/* IntelliBI sign-in is off */", media_type="application/javascript", headers={"Cache-Control": "no-cache"})
            return Response(cards_js(bool(fx)), media_type="application/javascript", headers={"Cache-Control": "no-cache"})

        @r.get("/sso/switcher.js")
        def sso_js():
            if not self.cfg.enabled:                      # sign-in switched off: the page gets nothing to run
                return Response("/* IntelliBI sign-in is off */", media_type="application/javascript", headers={"Cache-Control": "no-cache"})
            return Response(switcher_js(), media_type="application/javascript", headers={"Cache-Control": "no-cache"})

        return r


def _msg(title: str, text: str) -> str:
    from html import escape
    return (f"<!doctype html><meta charset=utf-8><title>{escape(title)}</title><body style=\"font-family:system-ui,sans-serif;"
            f"background:#f3f6fb;color:#07234a;display:flex;justify-content:center;padding-top:80px\"><div style=\"max-width:440px;"
            f"background:#fff;border:1px solid #dfe5ee;border-radius:12px;padding:28px 32px\"><h1 style=\"font-size:20px;margin:0 0 8px\">"
            f"{escape(title)}</h1><p style=\"color:#52627a;line-height:1.5\">{escape(text)}</p><p><a href=\"/sso/login\" "
            f"style=\"color:#035fff;font-weight:600\">Try again</a></p></div>")
