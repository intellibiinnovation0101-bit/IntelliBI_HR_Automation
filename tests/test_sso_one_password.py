"""29-Dec-2026: one password per person (the Director's decisions of 29-Dec). While the IntelliBI sign-in is on, HRIntel hands out
no password of its own: "Create login" gives the IntelliBI setup link, the Users page shows where each person stands with the
IntelliBI sign-in, only the Director can send links, and the Director can remove HRIntel's old passwords.
Against the REAL identity service (fictional people, no network). Skipped when the identity project is not next to this one."""
import os

import pytest
from sqlalchemy import select, update

from test_sso_phase2 import ID_APP

pytestmark = pytest.mark.skipif(not os.path.isdir(ID_APP), reason="the identity project is not here")

if os.path.isdir(ID_APP):
    from test_sso_phase2 import Stack, W

    from hrintel.schema import app_user, audit_log           # noqa: E402
    from hrintel.security import code_hash, hash_password, new_setup_code   # noqa: E402
    from hrintel.sso_glue import WHY                         # noqa: E402

NEW_PW = "Fresh-start9"


def stack(tmp_path, **kw):
    s = Stack(tmp_path, **kw)
    with s.h.engine.begin() as c:                              # the Director as on the Office PC: Director and Super Admin
        c.execute(update(app_user).where(app_user.c.emp_id == "IBI-0001").values(roles="Director,Super Admin"))
    return s


def login_row(s, emp, roles="", password="", link=False):
    """An HRIntel login made before the IntelliBI sign-in: with its own password, or with a waiting HRIntel password link."""
    code, h = new_setup_code()
    email = {p[0]: p[2] for p in W.PEOPLE}[emp]
    with s.h.engine.begin() as c:
        c.execute(app_user.insert().values(emp_id=emp, email=email, roles=roles, active=True, valid_from=0, hash=hash_password(password) if password else "",
                                           setup_hash=h if link else "", setup_exp=4_000_000_000 if link else 0))
    return code


def no_intellibi_password(s, emp):
    s.svc.db.x("UPDATE person SET password_hash='', setup_hash='', setup_exp=0 WHERE emp_id=?", (emp,))


def do(b, action, **d):
    r = b.post("/api/do/" + action, json=d)
    return r, (r.json().get("data") if r.status_code == 200 else None)


def acts(s):
    with s.h.engine.connect() as c:
        return [(r["act"], r["emp_id"], r["now"]) for r in c.execute(select(audit_log).order_by(audit_log.c.id)).mappings()]


def test_off_everything_is_as_before(tmp_path):
    s = stack(tmp_path, enabled=False)
    b = s.browser()
    assert b.post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200
    r, d = do(b, "user.save", id="IBI-0007", email="vaishnavi@co.test", roles=[], active=True)
    assert r.status_code == 200 and d["code"] and "ssoOn" not in d and "link" not in d and "sso" not in d
    snap = r.json()["snap"]
    assert snap["cfg"]["sso"] == "off"
    u = {x["id"]: x for x in snap["users"]}
    assert u["IBI-0007"]["st"] == "Password Not Set" and u["IBI-0007"]["lp"] is False and u["IBI-0006"]["st"] == "No Login"
    assert b.get("/api/sso/people").json() == {"ok": False, "why": "off", "note": WHY["off"], "people": {}}
    assert do(b, "user.ssoLink", id="IBI-0007")[0].status_code == 400
    assert do(b, "user.clearPasswords")[0].status_code == 400          # HRIntel's own passwords are still needed
    # the HRIntel link still sets an HRIntel password
    assert s.browser().post("/api/set-password", json={"code": d["code"], "new": NEW_PW, "confirm": NEW_PW}).status_code == 200


def test_create_login_gives_the_intellibi_link_and_no_hrintel_password(tmp_path):
    s = stack(tmp_path)
    no_intellibi_password(s, "IBI-0007")
    b, r = s.sso_sign_in("director@co.test")
    assert r.status_code == 302
    r, d = do(b, "user.save", id="IBI-0007", email="vaishnavi@co.test", roles=["Interviewer"], active=True)
    assert r.status_code == 200 and d["message"] == "Login saved." and d["code"] == "" and d["ssoOn"] is True and "sso" not in d
    assert d["link"].startswith("https://id.intellibi.internal/setup?token=") and d["ssoEmail"] == "vaishnavi@co.test" and d["ssoNoApp"] is False
    assert d["linkUntil"] == int(s.clock.t) + 48 * 3600 and "ssoNote" not in d
    u = s.users()["IBI-0007"]
    assert u["hash"] == "" and u["setup_hash"] == "" and u["roles"] == "Interviewer" and u["active"]      # nothing of the link is kept in HRIntel
    snap = r.json()["snap"]
    row = {x["id"]: x for x in snap["users"]}["IBI-0007"]
    assert snap["cfg"]["sso"] == "shadow" and row["st"] == "Active" and row["lp"] is False and row["work"] == "vaishnavi@co.test"
    assert ("Created login", "IBI-0007", "Interviewer") in acts(s) and ("Sent IntelliBI setup link", "IBI-0007", "—") in acts(s)
    a = s.svc.audit_rows(1, changes_only=True)[0]
    assert (a["actor"], a["action"], a["emp_id"], a["detail"]) == ("IBI-0001", "password.setup_link", "IBI-0007", "from HRIntel")
    # the person: sets ONE password with the link, signs in at IntelliBI and lands in HRIntel with the roles given
    token = d["link"].split("token=")[1]
    me = W.identity_client(s.svc, s.svc.s)
    assert me.post("/api/setup", json={"token": token, "new": NEW_PW, "confirm": NEW_PW}, headers=W.H_IBI).status_code == 200
    assert me.post("/api/login", json={"email": "vaishnavi@co.test", "password": NEW_PW}, headers=W.H_IBI).status_code == 200
    hb = s.browser()
    assert W.browser_open(me, hb, "hr").status_code == 302
    mine = hb.get("/api/snap").json()
    assert mine["me"] == "IBI-0007" and "Interviewer" in mine["roles"]
    # HRIntel's own login cannot sign her in: there is no HRIntel password
    assert s.browser().post("/api/login", json={"email": "vaishnavi@co.test", "password": NEW_PW}).status_code == 400
    assert b.get("/api/sso/people").json()["people"]["IBI-0007"]["state"] == "set"


def test_a_person_who_already_has_an_intellibi_password_gets_no_link_and_a_reset_makes_one(tmp_path):
    s = stack(tmp_path)
    b, _ = s.sso_sign_in("director@co.test")
    r, d = do(b, "user.save", id="IBI-0006", email="anand@co.test", roles=[], active=True)
    assert r.status_code == 200 and "link" not in d and d["ssoState"] == "set" and "already has an IntelliBI password" in d["ssoNote"]
    assert s.svc.person("IBI-0006")["setup_hash"] == ""
    r, d = do(b, "user.save", id="IBI-0006", email="anand@co.test", roles=["Interviewer"], active=True)     # a change of roles asks for nothing
    assert r.status_code == 200 and d["ssoOn"] is True and "link" not in d and "ssoNote" not in d
    anand = W.identity_client(s.svc, s.svc.s)
    W.central_sign_in(anand, "anand@co.test")
    r, d = do(b, "user.ssoLink", id="IBI-0006", reset=True)
    assert r.status_code == 200 and d["link"].startswith("https://id.intellibi.internal/setup?token=")
    assert anand.get("/api/me").status_code == 401                      # signed out everywhere, as with Reset on the IntelliBI access page
    assert ("Reset IntelliBI password", "IBI-0006", "—") in acts(s)
    assert b.get("/api/sso/people").json()["people"]["IBI-0006"]["link_until"] > 0


def test_the_link_can_go_to_a_person_without_an_hrintel_login(tmp_path):
    s = stack(tmp_path)
    no_intellibi_password(s, "IBI-0010")
    b, _ = s.sso_sign_in("director@co.test")
    r, d = do(b, "user.ssoLink", id="IBI-0010")
    assert r.status_code == 200 and d["link"] and d["ssoEmail"] == "sneha@co.test" and "IBI-0010" not in s.users()
    me = W.identity_client(s.svc, s.svc.s)
    assert me.post("/api/setup", json={"token": d["link"].split("token=")[1], "new": NEW_PW, "confirm": NEW_PW}, headers=W.H_IBI).status_code == 200
    assert me.post("/api/login", json={"email": "sneha@co.test", "password": NEW_PW}, headers=W.H_IBI).status_code == 200
    assert W.browser_open(me, s.browser(), "hr").status_code == 302
    assert s.users()["IBI-0010"]["roles"] == "Employee" and s.users()["IBI-0010"]["hash"] == ""       # HRIntel made the login at the first sign-in


def test_the_emergency_login_and_an_unreachable_service_keep_the_login_and_say_why(tmp_path):
    s = stack(tmp_path)
    no_intellibi_password(s, "IBI-0007")
    b = s.browser()                                             # HRIntel's own login (shadow mode): no IntelliBI identity in this browser
    assert b.post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200
    r, d = do(b, "user.save", id="IBI-0007", email="vaishnavi@co.test", roles=[], active=True)
    assert r.status_code == 200 and "link" not in d and d["ssoNote"] == WHY["no-identity"] and "IBI-0007" in s.users()
    assert b.get("/api/sso/people").json() == {"ok": False, "why": "no-identity", "note": WHY["no-identity"], "people": {}}
    b2, _ = s.sso_sign_in("director@co.test")
    s.h.sso.client._post = lambda path, body: None             # the sign-in service does not answer
    r, d = do(b2, "user.save", id="IBI-0008", email="rajneesh@co.test", roles=[], active=True)
    assert r.status_code == 200 and "link" not in d and d["ssoNote"] == WHY["unreachable"] and "IBI-0008" in s.users()
    assert s.svc.person("IBI-0007")["setup_hash"] == "" and "Sent IntelliBI setup link" not in [a[0] for a in acts(s)]


def test_only_the_director_can_send_links_or_remove_passwords(tmp_path):
    s = stack(tmp_path)
    no_intellibi_password(s, "IBI-0007")
    login_row(s, "IBI-0002", roles="Super Admin,HR Head")         # a Super Admin who is not the Director
    b, r = s.sso_sign_in("neha@co.test")
    assert r.status_code == 302
    r, d = do(b, "user.save", id="IBI-0007", email="vaishnavi@co.test", roles=[], active=True)
    assert r.status_code == 200 and "link" not in d and d["ssoNote"] == WHY["not-director"]             # the login is saved, the link is not hers to send
    assert do(b, "user.ssoLink", id="IBI-0007")[0].status_code == 403
    assert do(b, "user.clearPasswords")[0].status_code == 403
    assert b.get("/api/sso/people").status_code == 403
    assert s.svc.person("IBI-0007")["setup_hash"] == ""
    # even with the Director role in HRIntel, the IntelliBI sign-in service decides: she is not on its list of people who manage access
    with s.h.engine.begin() as c:
        c.execute(update(app_user).where(app_user.c.emp_id == "IBI-0002").values(roles="Director,Super Admin"))
    r, d = do(b, "user.ssoLink", id="IBI-0007")
    assert r.status_code == 200 and "link" not in d and d["ssoNote"] == WHY["not-admin"] and s.svc.person("IBI-0007")["setup_hash"] == ""
    assert s.svc.audit_rows(1, changes_only=True)[0]["action"] == "password.setup_link.refused"
    assert b.get("/api/sso/people").json()["ok"] is False
    # and nobody can use HRIntel to take over the Director's own sign-in
    bd, _ = s.sso_sign_in("director@co.test")
    r, d = do(bd, "user.ssoLink", id="IBI-0001", reset=True)
    assert r.status_code == 200 and "link" not in d and d["ssoNote"] == WHY["admin"] and s.svc.person("IBI-0001")["setup_hash"] == ""


def test_the_users_page_sees_where_everyone_stands(tmp_path):
    s = stack(tmp_path)
    no_intellibi_password(s, "IBI-0007")
    no_intellibi_password(s, "IBI-0008")
    s.svc.issue_setup("IBI-0001", "IBI-0008")
    s.svc.set_suspended("IBI-0001", "IBI-0009", True)
    b, _ = s.sso_sign_in("director@co.test")
    j = b.get("/api/sso/people").json()
    assert j["ok"] and j["note"] == "" and len(j["people"]) == 10
    p = j["people"]
    assert [p[e]["state"] for e in ("IBI-0002", "IBI-0007", "IBI-0008", "IBI-0009")] == ["set", "none", "link", "suspended"]
    assert p["IBI-0002"]["email"] == "neha@co.test" and p["IBI-0003"]["apps"] == [] and p["IBI-0001"]["admin"] is True
    assert "token" not in b.get("/api/sso/people").text and "hash" not in b.get("/api/sso/people").text


def test_the_director_removes_hrintels_own_passwords(tmp_path):
    s = stack(tmp_path)
    login_row(s, "IBI-0002", roles="HR Head,Interviewer", password="Neha-own-pw1")      # set her HRIntel password before the IntelliBI sign-in
    old_link = login_row(s, "IBI-0008", roles="Interviewer", link=True)                   # an HRIntel password link that was never used
    login_row(s, "IBI-0006")                                                             # made at a first IntelliBI sign-in: nothing to remove
    neha = s.browser()
    assert neha.post("/api/login", json={"email": "neha@co.test", "password": "Neha-own-pw1"}).status_code == 200
    b, _ = s.sso_sign_in("director@co.test")
    rows = {x["id"]: x for x in b.get("/api/snap").json()["users"]}
    assert [rows[e]["lp"] for e in ("IBI-0001", "IBI-0002", "IBI-0006", "IBI-0008")] == [False, True, False, True]     # the Director's emergency password is not on the list
    assert rows["IBI-0008"]["st"] == "Active"                   # "Password Not Set" no longer applies
    # while it is still there, the old HRIntel link is already refused
    r = s.browser().post("/api/set-password", json={"code": old_link, "new": NEW_PW, "confirm": NEW_PW})
    assert r.status_code == 400 and "IntelliBI" in r.json()["error"]
    r, d = do(b, "user.clearPasswords")
    assert r.status_code == 200 and d["message"] == "HRIntel passwords removed for 2 login(s). They sign in with IntelliBI from now on."
    u = s.users()
    assert u["IBI-0002"]["hash"] == "" and u["IBI-0008"]["setup_hash"] == "" and u["IBI-0008"]["setup_exp"] == 0
    assert u["IBI-0001"]["hash"] != "" and u["IBI-0002"]["roles"] == "HR Head,Interviewer" and u["IBI-0002"]["active"]
    assert ("Removed HRIntel password", "IBI-0002", "IntelliBI sign-in only") in acts(s) and ("Removed HRIntel password", "IBI-0008", "IntelliBI sign-in only") in acts(s)
    assert all(x["lp"] is False for x in r.json()["snap"]["users"])
    assert neha.get("/api/snap").status_code == 401             # her HRIntel-password session has ended
    assert s.browser().post("/api/login", json={"email": "neha@co.test", "password": "Neha-own-pw1"}).status_code == 400
    assert s.browser().post("/api/set-password", json={"code": old_link, "new": NEW_PW, "confirm": NEW_PW}).status_code == 400
    assert s.browser().post("/api/login", json={"email": "director@co.test", "password": "Passw0rd-dir"}).status_code == 200      # the emergency login still works
    import time
    time.sleep(1.1)                                             # sessions up to the second of the removal are ended
    nb, r = s.sso_sign_in("neha@co.test")                       # and she comes back through IntelliBI with her roles
    assert r.status_code == 302 and "HR Head" in nb.get("/api/snap").json()["roles"]
    assert do(b, "user.clearPasswords")[1]["message"] == "No HRIntel passwords are left to remove."


def test_a_person_who_signs_in_with_intellibi_is_told_where_the_password_is_changed(tmp_path):
    s = stack(tmp_path)
    b, r = s.sso_sign_in("anand@co.test")
    assert r.status_code == 302
    r = b.post("/api/change-password", json={"old": "anything", "new": NEW_PW, "confirm": NEW_PW})
    assert r.status_code == 400 and "IntelliBI" in r.json()["error"] and r.json()["field"] == "old"
    assert s.users()["IBI-0006"]["hash"] == ""


def test_enforce_mode_works_the_same(tmp_path):
    s = stack(tmp_path, mode="enforce")
    no_intellibi_password(s, "IBI-0007")
    b, _ = s.sso_sign_in("director@co.test")
    r, d = do(b, "user.save", id="IBI-0007", email="vaishnavi@co.test", roles=[], active=True)
    assert r.status_code == 200 and d["link"] and r.json()["snap"]["cfg"]["sso"] == "enforce"
    assert s.users()["IBI-0007"]["hash"] == "" and s.users()["IBI-0007"]["setup_hash"] == ""
