"""29-Dec-2026 menu (hrintel_app/web/ui.js): short menu names; the Director has no My Workspace and opens on HR
Overview; a manager without an organisation-wide role gets My Team, with every page they had as a tab; an employee
finds Resignation, Salary & Payslips, Profile and Policies in My Workspace; a page the server answers with
"Restricted" is not in the menu. In a real browser against the sample copy. Offline."""
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
pytest.importorskip("playwright")
import uvicorn  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from hrintel.server import create  # noqa: E402

GROUPS = "menu().map(g => g[1])"
PAGES = "k => (menu().find(g => g[0]===k) || ['','','',[]])[3].map(c => c[1])"
H2 = "document.querySelector('#main h2').textContent.trim()"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    app = create({"demo": True}, tmp_path_factory.mktemp("hr"), worker=False)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True


@pytest.fixture(scope="module")
def pg(site):
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1500, "height": 900})
        page.errs = []
        page.on("pageerror", lambda e: page.errs.append(str(e)))
        page.goto(site)
        page.wait_for_selector("#roleSel", timeout=15000)
        yield page
        b.close()


def _as(pg, role):
    pg.select_option("#roleSel", role)
    pg.wait_for_function("r => D && INFO.personas.find(p => p[0]===r) && document.querySelector('#roleSel').value===r", arg=role)
    pg.wait_for_timeout(500)
    pg.evaluate("sessionStorage.clear(); S.route=''; go(firstRoute(), {}, {replace:true})")


def test_director_has_no_workspace_and_opens_on_hr_overview(pg, site):
    _as(pg, "D")
    assert pg.evaluate("S.route") == "dash-hr" and pg.evaluate(H2) == "HR Overview"
    groups = pg.evaluate(GROUPS)
    assert "My Workspace" not in groups and "My Team" not in groups and groups[:2] == ["Dashboards", "Tasks"] and len(groups) == 15
    assert pg.evaluate(PAGES, "dash") == ["HR Overview", "Attendance Overview", "Executive Summary", "HR Analytics"]
    assert pg.evaluate(PAGES, "adm") == ["Roles & Access", "Audit Log", "Notifications", "Integrations"]
    assert pg.locator("#nav [data-go^='ws-']").count() == 0
    pg.goto(site + "/#ws-home"); pg.reload(); pg.wait_for_selector("#roleSel")     # an old address of a workspace page
    pg.wait_for_function("S.route === 'dash-hr'")
    assert pg.evaluate("Object.keys(D.can).filter(k => D.can[k]).length") > 20        # the rights are as before


def test_employee_workspace(pg):
    _as(pg, "E")
    assert pg.evaluate("S.route") == "ws-home" and pg.evaluate(H2) == "My Dashboard"
    assert pg.evaluate(GROUPS) == ["My Workspace", "Tasks"]
    assert pg.evaluate(PAGES, "ws") == ["Home", "Profile", "Attendance", "Leave", "Salary & Payslips", "Documents", "Performance", "Requests", "Resignation", "Holidays", "Policies"]
    assert pg.evaluate(PAGES, "tasks") == ["To Do"]
    assert pg.locator("#main [data-act=resignForm]").count() == 0                     # no longer a button on the dashboard
    pg.click("#nav [data-go='ws-resign']")
    assert pg.evaluate(H2) == "My Resignation"
    pg.click("#main [data-act=resignForm]"); pg.wait_for_selector("#ov #f_reason")    # the existing form
    assert "Submit Resignation" in pg.inner_text("#ov")
    pg.evaluate("closeOv()")
    pg.click("#nav [data-go='ws-pay']")
    assert pg.evaluate(H2) == "My Salary And Payslips" and "Payslips" in pg.inner_text("#main") and "Restricted" not in pg.inner_text("#main")
    pg.click("#nav [data-go='ws-docs']")
    assert "Salary Slip" not in pg.inner_text("#main .chips")                         # slips are listed once
    pg.click("#nav [data-go='ws-profile']")
    assert pg.evaluate(H2) == "My Profile" and pg.evaluate("me().name") in pg.inner_text("#main")
    tabs = pg.locator("#main .tabs button").all_inner_texts()
    assert "Salary" not in tabs and "Overview" in tabs
    pg.click("#main .tabs button:has-text('Leave')")
    assert pg.evaluate("S.route") == "ws-profile" and pg.evaluate("S.p.tab") == "lv"
    pg.click("#nav [data-go='ws-pol']")
    assert "Attendance and Working Hours Policy" in pg.inner_text("#main")
    assert pg.errs == []


def test_manager_gets_my_team_and_keeps_every_page(pg):
    _as(pg, "M")
    assert pg.evaluate("S.route") == "ws-home"
    assert pg.evaluate(GROUPS) == ["My Workspace", "My Team", "Tasks"]
    team = pg.evaluate(PAGES, "team")
    assert team[:4] == ["Overview", "Attendance", "Leave", "Performance"] and set(team) <= {"Overview", "Attendance", "Leave", "Performance", "Exits", "Hiring", "Joiners"}
    had = ["dash-hr", "dash-att", "emp-master", "emp-profiles", "emp-org", "att-daily", "att-monthly", "att-cal", "att-reg", "lv-apps", "lv-bal", "lv-hist", "ta-req", "ta-cand", "ta-iv",
           "onb-join", "onb-kt", "pf-q", "pf-a", "pf-fb", "pf-pip", "rep", "ql"]
    assert pg.evaluate("a => a.filter(r => !inMenu(r))", had) == []                    # nothing a manager had is lost
    pg.click('#nav .navi[title="My Team"]')                              # a parent only opens or closes (29-Dec-2026)
    assert pg.evaluate("S.route") == "ws-home"
    pg.click("#nav [data-go='dash-hr']")
    assert pg.evaluate(H2) == "Team Overview" and pg.inner_text("#main .bc") == "My Team"
    assert pg.locator("#main .subnav.team a").all_inner_texts() == ["Overview", "Directory", "Profiles", "Org Chart", "Reports", "Quick Links"]
    assert pg.locator("#main .subnav.team").is_visible()
    pg.click("#main .subnav a:has-text('Profiles')")
    assert pg.evaluate("S.route") == "emp-profiles" and pg.evaluate("document.querySelector('#nav .sn.active').textContent") == "Overview"
    pg.click("#nav [data-go='att-daily']")
    assert pg.locator("#main .subnav a").all_inner_texts() == ["Daily", "Monthly", "Calendar", "Regularization", "Attendance Overview"]
    assert pg.errs == []


@pytest.mark.parametrize("role", ["D", "H", "F", "M", "E", "S"])
def test_every_menu_page_opens_and_none_is_restricted(pg, role):
    _as(pg, role)
    if role != "D":
        assert pg.evaluate(GROUPS)[0] == "My Workspace" and pg.evaluate("S.route") == "ws-home"
    for r in pg.evaluate("menu().flatMap(g => g[3].flatMap(c => c[2] ? c[2].map(t => t[0]) : [c[0]]))"):
        pg.evaluate("r => go(r)", r)
        t = pg.inner_text("#main")
        assert "Access Restricted" not in t and "Restricted Information" not in t and "could not be loaded" not in t, (role, r)
        assert pg.locator("#nav .sn.active").count() == 1, (role, r)
    assert pg.errs == []


def test_holidays_are_listed_once(pg):
    for role, where in [("E", "ws"), ("M", "ws"), ("S", "ws"), ("H", "lv"), ("F", "lv"), ("D", "lv")]:
        _as(pg, role)
        assert pg.locator("#nav [data-go='lv-hol']").count() == 1
        assert pg.evaluate("menuAt('lv-hol').g[0]") == where


def test_policy_task_opens_the_policies_page(pg):
    _as(pg, "D")                                                # the Director has no My Workspace, but still acknowledges the policy
    if pg.evaluate("taskList().some(t => t.id==='T-ACK')"):
        pg.evaluate("A.taskOpen('T-ACK')")
        assert pg.evaluate("S.route") == "ws-pol"
        row = pg.locator("#main .it", has_text="Attendance and Working Hours Policy")      # the page may list other policies too (30-Dec-2026)
        assert row.count() == 1 and row.locator("button:has-text('Read And Acknowledge')").count() == 1
    _as(pg, "S")
    assert pg.evaluate("taskList().filter(t => t.id==='T-ACK').every(t => t.go==='ws-pol')")
