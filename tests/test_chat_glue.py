"""29-Dec-2026: IntelliBI Chat (Phase 1), HRIntel side - against the REAL identity service (fictional people, no network).
HRIntel only serves the shared window and relays a short-lived chat ticket; it is off unless config/chat.json says so."""
import hashlib
import json
import os

import pytest

from test_sso_phase2 import ID_APP, W, Stack, H, claims            # noqa: F401  (reuses the identity stack of the sign-in tests)

pytestmark = pytest.mark.skipif(not os.path.isdir(ID_APP), reason="the identity project is not here")


def _chat_stack(tmp_path, enabled=True, ws="wss://chat.test/ws"):
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "chat.json").write_text(json.dumps({"enabled": enabled, "ws_url": ws}))
    s = Stack(tmp_path)
    s.svc.s.chat_enabled = True
    return s


def test_off_by_default_changes_nothing(tmp_path):
    s = Stack(tmp_path)
    b, _r = s.sso_sign_in("director@co.test")
    assert b.get("/api/chat/config").json() == {"enabled": False, "ws": ""}
    assert b.post("/api/chat/ticket", json={}).json() == {"ok": False, "why": "off"}
    r = b.get("/api/snap")
    assert "connect-src" not in r.headers["content-security-policy"]


def test_window_file_is_served_with_a_cache_tag(tmp_path):
    s = Stack(tmp_path)
    b = s.browser()
    r = b.get("/ibi/chat.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"] and "IntelliBI Chat" in r.text
    assert b.get("/ibi/chat.js", headers={"If-None-Match": r.headers["etag"]}).status_code == 304
    assert 'src="/ibi/chat.js"' in b.get("/").text and 'data-csrf="x-hrintel"' in b.get("/").text


def test_on_relays_an_identity_ticket_and_opens_only_the_chat_address(tmp_path):
    s = _chat_stack(tmp_path)
    b, _r = s.sso_sign_in("director@co.test")
    assert b.get("/api/chat/config").json() == {"enabled": True, "ws": "wss://chat.test/ws"}
    csp = b.get("/api/snap").headers["content-security-policy"]
    assert "connect-src 'self' wss://chat.test" in csp and "wss://chat.test/ws" not in csp
    j = b.post("/api/chat/ticket", json={}).json()
    assert j["ok"] is True and set(j) == {"ok", "ticket"}
    c = claims(j["ticket"])
    assert c["aud"] == "chat" and c["typ"] == "chat-ticket" and c["sub"] == "IBI-0001" and c["exp"] - c["iat"] == 90
    from identity import crypto
    assert crypto.verify(s.svc.public_pem, j["ticket"], aud="chat")
    assert crypto.verify(s.svc.public_pem, j["ticket"], aud="hr") is None          # worthless as an HRIntel sign-in


def test_needs_an_intellibi_session_a_signed_in_person_and_the_header(tmp_path):
    s = _chat_stack(tmp_path)
    anon = s.browser()
    assert anon.get("/api/chat/config").status_code == 401
    assert anon.post("/api/chat/ticket", json={}).status_code == 401
    b, _r = s.sso_sign_in("director@co.test")
    b.headers.pop("X-HRIntel")                                                      # a page on another site cannot add it
    assert b.post("/api/chat/ticket", json={}).status_code == 403
    local = s.browser()                                                             # HRIntel's own (emergency) login: no IntelliBI session, so no chat
    assert local.post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200
    assert local.post("/api/chat/ticket", json={}).json() == {"ok": False, "why": "signed-out"}


def test_blocked_person_and_sign_out_get_no_ticket(tmp_path):
    s = _chat_stack(tmp_path)
    s.svc.s.chat_exclude = ["IBI-0001"]
    b, _r = s.sso_sign_in("director@co.test")
    assert b.post("/api/chat/ticket", json={}).json() == {"ok": False, "why": "not-eligible"}
    s.svc.s.chat_exclude = []
    assert b.post("/api/chat/ticket", json={}).json()["ok"] is True
    s.svc.s.chat_enabled = False                                                    # Identity switched chat off
    assert b.post("/api/chat/ticket", json={}).json() == {"ok": False, "why": "off"}


def test_bad_ws_address_keeps_chat_off(tmp_path):
    s = _chat_stack(tmp_path, ws="https://not-a-websocket")
    b, _r = s.sso_sign_in("director@co.test")
    assert b.get("/api/chat/config").json()["enabled"] is False


def test_window_file_is_the_same_byte_for_byte_as_the_chat_project_copy():
    here = os.path.dirname(os.path.abspath(__file__))
    other = os.path.join(here, "..", "..", "IntelliBI_Chat_Automation", "chat_app", "widget", "ibi_chat.js")
    if not os.path.exists(other):
        pytest.skip("the chat project is not next to this one")
    mine = os.path.join(here, "..", "hrintel_app", "hrintel", "ibi_chat.js")
    assert open(mine, "rb").read() == open(other, "rb").read()
