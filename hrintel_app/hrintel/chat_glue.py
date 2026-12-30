"""29-Dec-2026: IntelliBI Chat (Phase 1) for HRIntel.

Switched OFF unless config/chat.json says "enabled": true AND the IntelliBI sign-in (config/sso.json) is on. HRIntel keeps no chat data
and does no chat work: it serves the one shared chat window (/ibi/chat.js, byte-identical in every portal) and relays one thing, a
short-lived chat ticket that IntelliBI Identity issues for the person signed in here. The browser then talks to the separate chat
service directly (WebSocket). Nothing about chat can slow down or break HRIntel itself.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Request, Response

log = logging.getLogger("hrintel")
HERE = Path(__file__).resolve().parent
DEFAULT_WS = "wss://chat.intellibi.internal/ws"


@dataclass
class ChatCfg:
    enabled: bool = False
    ws_url: str = DEFAULT_WS

    @property
    def origin(self) -> str:
        """The address the browser may open a WebSocket to (for the page's Content-Security-Policy)."""
        u = urlparse(self.ws_url)
        return f"{u.scheme}://{u.netloc}" if u.scheme in ("ws", "wss") and u.netloc else ""


def load(root: Path) -> ChatCfg:
    try:
        d = json.loads((Path(root) / "config" / "chat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ChatCfg()
    ws = str(d.get("ws_url") or DEFAULT_WS)
    cfg = ChatCfg(enabled=d.get("enabled") is True, ws_url=ws)
    if cfg.enabled and not cfg.origin:
        log.warning("config/chat.json: ws_url is not a ws:// or wss:// address; chat stays off")
        cfg.enabled = False
    return cfg


def _widget() -> bytes:
    return (HERE / "ibi_chat.js").read_bytes()


def router(h) -> APIRouter:
    r = APIRouter()
    body = _widget()
    tag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'

    @r.get("/ibi/chat.js")
    def chat_js(request: Request):
        if request.headers.get("if-none-match") == tag:
            return Response(status_code=304, headers={"ETag": tag, "Cache-Control": "no-cache"})
        return Response(body, media_type="application/javascript", headers={"ETag": tag, "Cache-Control": "no-cache"})

    def _on() -> bool:
        return bool(h.chat.enabled and h.sso is not None and h.sso.cfg.enabled)

    @r.get("/api/chat/config")
    def chat_config(request: Request):
        with h.engine.connect() as c:
            h.caller(c, request)                     # signed in to HRIntel, else the usual sign-in answer
        return {"enabled": _on(), "ws": h.chat.ws_url if _on() else ""}

    @r.post("/api/chat/ticket")
    def chat_ticket(request: Request):
        with h.engine.connect() as c:
            x = h.caller(c, request)
        if not _on():
            return {"ok": False, "why": "off"}
        a = h.sso._ask(request, x.id, "/api/chat/ticket")      # Identity checks the session and the person; HRIntel only passes it on
        if a.get("ok") is True and a.get("ticket"):
            return Response(content=json.dumps({"ok": True, "ticket": a["ticket"]}), media_type="application/json", headers={"Cache-Control": "no-store"})
        why = str(a.get("why") or "unreachable")
        return {"ok": False, "why": {"no-identity": "signed-out"}.get(why, why)}

    return r
