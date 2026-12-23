"""23-Dec-2026: IntelliBI sign-in, Phase 2, HRIntel side — against the REAL identity service (fictional people, no network:
the identity service is a TestClient). Skipped when the identity project is not next to this one (HRIntel deploys alone)."""
import base64
import importlib.util
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ID_APP = os.path.join(ROOT, "IntelliBI_Identity_Automation", "identity_app")
pytestmark = pytest.mark.skipif(not os.path.isdir(ID_APP), reason="the identity project is not here")

if os.path.isdir(ID_APP):
    sys.path.insert(0, ID_APP)
    sys.path.insert(0, os.path.join(HERE, "..", "hrintel_app"))
    _spec = importlib.util.spec_from_file_location("ibi_world", os.path.join(ID_APP, "tests", "world.py"))
    W = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(W)

    from hrintel.schema import app_user, employee            # noqa: E402
    from hrintel.security import hash_password               # noqa: E402
    from hrintel.server import create                        # noqa: E402
    from hrintel.sso_client import SSOConfig                 # noqa: E402

H = {"X-HRIntel": "1"}


def claims(tok):
    b = tok[len("ibi1."):].split(".")[0]
    return json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))


class Stack:
    def __init__(self, tmp_path, mode="shadow", enabled=True, break_glass=False):
        self.svc, self.clock, s = W.build(tmp_path / "idp")
        self.idc = W.identity_client(self.svc, s)
        (tmp_path / "data").mkdir()
        self.cfg = SSOConfig(enabled=enabled, app="hr", identity_url="http://id.test", public_key=self.svc.public_pem, secret=W.SECRETS["hr"],
                             secure_cookie=False, mode=mode, break_glass=break_glass)
        self.app = create({"database_url": f"sqlite:///{(tmp_path / 't.db').as_posix()}", "attendance_source": "none"}, tmp_path, worker=False,
                          sso_config=self.cfg)
        self.h = self.app.state.h
        with self.h.engine.begin() as c:                       # the Employee Master (the same people the identity service knows) and one login
            for emp, name, email, status in W.PEOPLE:
                c.execute(employee.insert().values(id=emp, name=name, dept="Ops", desig="X", mgr="", doj="2025-01-01", type="Full-Time", status=status,
                                                   bio=emp[-1], email=email, phone=""))
            c.execute(app_user.insert().values(emp_id="IBI-0001", email="director@co.test", roles="Super Admin", active=True, valid_from=0,
                                               hash=hash_password("Passw0rd-dir")))
        self.h.sso.client._post = W.identity_poster(self.idc)
        self.h.sso.client.now = self.clock

    def browser(self):
        return TestClient(self.app, base_url="http://hr.test", headers=H, follow_redirects=False, raise_server_exceptions=False)

    def sso_sign_in(self, email, central=True):
        """A fresh browser, signed in centrally (unless already) and opened through the application's own sign-in route."""
        if central:
            W.central_sign_in(self.idc, email)
        b = self.browser()
        r = W.browser_open(self.idc, b, "hr")
        return b, r

    def users(self):
        with self.h.engine.connect() as c:
            return {r["emp_id"]: dict(r) for r in c.execute(select(app_user)).mappings()}


def test_off_by_default_nothing_changes(tmp_path):
    s = Stack(tmp_path, enabled=False)
    b = s.browser()
    assert b.get("/sso/status").json() == {"enabled": False, "mode": "off", "break_glass": False}
    assert "off" in b.get("/sso/switcher.js").text and "ibiSwitcher" not in b.get("/sso/switcher.js").text
    assert b.get("/sso/login").status_code == 404
    assert b.post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200
    assert b.get("/api/snap").status_code == 200
    assert b.post("/api/logout", json={}).json() == {"ok": True, "sso_logout": ""}


def test_shadow_keeps_the_own_login_and_offers_intellibi_sign_in(tmp_path):
    s = Stack(tmp_path)
    b = s.browser()
    assert b.get("/sso/status").json()["mode"] == "shadow"
    assert b.post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200
    assert b.get("/api/snap").status_code == 200
    assert s.h.sso.stats["local_only"] >= 1                     # observed: this session has no IntelliBI identity
    # through IntelliBI: the existing HRIntel user (the Director) is found by employee ID
    b2, r = s.sso_sign_in("director@co.test")
    assert r.status_code == 302 and r.headers["location"] == "/"
    assert b2.get("/api/snap").status_code == 200
    assert s.h.sso.stats["identity_matches"] >= 1
    assert b2.post("/api/logout", json={}).json()["sso_logout"] == "/sso/logout"      # one logout for every application


def test_first_sign_in_creates_an_employee_only_login_without_a_password(tmp_path):
    s = Stack(tmp_path)
    assert "IBI-0006" not in s.users()
    b, r = s.sso_sign_in("anand@co.test")
    assert r.status_code == 302
    u = s.users()["IBI-0006"]
    assert u["roles"] == "Employee" and u["hash"] == "" and u["email"] == "anand@co.test" and u["active"]
    me = b.get("/api/snap")
    assert me.status_code == 200 and "Super Admin" not in json.dumps(me.json().get("roles", ""))
    # no password exists, so HRIntel's own login can never sign this person in
    assert s.browser().post("/api/login", json={"email": "anand@co.test", "password": ""}).status_code == 400
    assert s.browser().post("/api/login", json={"email": "anand@co.test", "password": "Passw0rd-test"}).status_code == 400
    audit = s.h.engine.connect().execute(__import__("sqlalchemy").text("select count(*) from audit_log where act='Created login' and now='IntelliBI sign-in'")).scalar()
    assert audit >= 1


def test_a_person_without_hrintel_on_the_list_never_reaches_it(tmp_path):
    s = Stack(tmp_path)
    b, r = s.sso_sign_in("rahul@co.test")                       # IBI-0003: no applications at all
    assert r.status_code in (302, 403) and "IBI-0003" not in s.users()
    assert b.get("/api/snap").status_code == 401


def test_enforce_needs_the_intellibi_identity_on_every_request(tmp_path):
    s = Stack(tmp_path, mode="enforce")
    assert s.browser().post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 403   # own login closed
    # an HRIntel cookie made some other way is not enough
    b = s.browser()
    b.cookies.set(s.h.cookie, s.h.keys.token("IBI-0001"), domain="hr.test")
    assert b.get("/api/snap").status_code == 401
    b2, r = s.sso_sign_in("director@co.test")
    assert b2.get("/api/snap").status_code == 200
    assert s.h.sso.stats["refused"] >= 1
    # the cookie of one person with the identity of another does not work
    b3, _ = s.sso_sign_in("harish@co.test")
    b3.cookies.set(s.h.cookie, s.h.keys.token("IBI-0001"), domain="hr.test")
    assert b3.get("/api/snap").status_code == 401


def test_break_glass_is_off_by_default_and_only_for_the_listed_people(tmp_path):
    s = Stack(tmp_path, mode="enforce", break_glass=True)
    assert s.browser().get("/sso/status").json()["break_glass"] is True
    b = s.browser()
    assert b.post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200      # IBI-0001 is listed
    assert b.get("/api/snap").status_code == 200 and s.h.sso.stats["break_glass"] >= 1
    s.sso_sign_in("harish@co.test")                                       # creates Harish's login, then his own login is refused
    with s.h.engine.begin() as c:
        c.execute(update(app_user).where(app_user.c.emp_id == "IBI-0004").values(hash=hash_password("Passw0rd-h")))
    assert s.browser().post("/api/login", json={"email": "harish@co.test", "password": "Passw0rd-h"}).status_code == 403


def test_central_logout_ends_hrintel_by_notice_and_by_heartbeat(tmp_path):
    s = Stack(tmp_path, mode="enforce")
    b, _ = s.sso_sign_in("director@co.test")
    ident = claims(b.cookies.get("ibi_sso"))
    assert b.get("/api/snap").status_code == 200
    # the notice comes from the identity service, not from a browser: no X-HRIntel header, still accepted (it is signed)
    plain = TestClient(s.app, base_url="http://hr.test", raise_server_exceptions=False)
    assert plain.post("/sso/backchannel-logout", json={"token": "forged"}).status_code == 400
    ok = plain.post("/sso/backchannel-logout", json={"token": W.logout_token(s.svc, "hr", ident["sub"], ident["sid"])})
    assert ok.status_code == 200
    assert b.get("/api/snap").status_code == 401
    # a second person: the one-minute heartbeat is the backstop when the notice is lost
    b2, _ = s.sso_sign_in("harish@co.test")
    assert b2.get("/api/snap").status_code == 200
    s.idc.get("/logout")                                                      # (harish's central session; the cookie jar holds his)
    s.clock.t += 61
    assert b2.get("/api/snap").status_code == 401


def test_the_switcher_list_follows_the_matrix(tmp_path):
    s = Stack(tmp_path)
    b, _ = s.sso_sign_in("harish@co.test")                               # Sales + HR
    d = b.get("/sso/apps").json()
    assert [a["key"] for a in d["apps"]] == ["sales", "hr"] and d["active"] == "hr" and d["name"] == "Harish Rathod"
    b2, _ = s.sso_sign_in("anand@co.test")                               # HR only
    assert [a["key"] for a in b2.get("/sso/apps").json()["apps"]] == ["hr"]


def test_the_page_loads_the_switcher_and_the_signin_offer():
    root = os.path.join(HERE, "..", "hrintel_app", "web")
    assert 'src="/sso/switcher.js"' in open(os.path.join(root, "index.html"), encoding="utf-8").read()
    js = open(os.path.join(root, "start.js"), encoding="utf-8").read()
    assert "/sso/status" in js and "Sign in with IntelliBI" in js and "sso_logout" in js
