"""Shift Allocation weekly hours adjustment and the employee's view of it, in a real browser against the sample (demo) copy. Offline."""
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


def _serve(root):
    app = create({"demo": True}, root, worker=False)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True); t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    return srv, f"http://127.0.0.1:{port}"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    srv, url = _serve(tmp_path_factory.mktemp("hr"))
    yield url
    srv.should_exit = True


@pytest.fixture
def fresh(tmp_path):
    srv, url = _serve(tmp_path)
    yield url
    srv.should_exit = True


def _page(p, site, role, route):
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(site)
    pg.wait_for_selector("#roleSel", timeout=15000)       # the page has finished its own sign-in as the sample Director
    pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:r})})", role)
    pg.goto(site + route); pg.reload()                    # the page opens as that role (29-Dec-2026: the Director has no My Workspace)
    return b, pg, errs


def test_form_list_edit_and_validation(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "H", "/#cfg-pol")
        pg.wait_for_selector("text=Shift Allocation", timeout=15000)
        pg.click("button:has-text('Allocate Shift')")
        pg.wait_for_selector("#f_wadj")
        assert pg.input_value("#f_wadj") == "" and not pg.is_visible("#f_wadj_max")              # Not set, limit hidden
        pg.select_option("#f_wadj", "on")
        assert pg.is_visible("#f_wadj_max")
        pg.select_option("#f_wadj", "off")
        assert not pg.is_visible("#f_wadj_max")
        pg.select_option("#f_wadj", "on"); pg.fill("#f_wadj_max", "0")
        pg.select_option("#f_level", "Department"); pg.select_option("#f_target", index=1)
        pg.click("#ov button:has-text('Allocate Shift')")
        pg.wait_for_selector("text=Maximum use per day must be a whole number", timeout=10000)
        pg.fill("#f_wadj_max", "120")
        pg.click("#ov button:has-text('Allocate Shift')")
        pg.wait_for_selector("text=On · up to 120 min a day", timeout=10000)                     # the Weekly Adjustment column
        assert "weekly adjustment" in pg.inner_text("body").lower()          # the column header (shown in capitals)
        pg.locator("tr:has-text('On · up to 120 min a day') button:has-text('Edit')").click()
        pg.wait_for_selector("#f_wadj")
        assert pg.input_value("#f_wadj") == "on" and pg.input_value("#f_wadj_max") == "120" and pg.is_visible("#f_wadj_max")
        assert "Weekly Hours Adjustment" in pg.inner_text("#ov") and not errs, errs
        b.close()


def test_employee_sees_tile_and_weekly_columns_when_it_applies(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "H", "/#cfg-pol")                                            # HR switches it on for everyone, from today
        pg.wait_for_selector("text=Shift Allocation", timeout=15000)
        today = pg.evaluate("TODAY")
        pg.click("button:has-text('Allocate Shift')")
        pg.wait_for_selector("#f_wadj")
        pg.select_option("#f_level", "Organization"); pg.select_option("#f_wadj", "on"); pg.fill("#f_eff", today)
        pg.click("#ov button:has-text('Allocate Shift')")
        pg.wait_for_selector("text=Shift allocated", timeout=10000)
        pg.goto(site + "/#ws-home")
        pg.reload()
        pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:r})})", "E")
        pg.goto(site + "/#ws-home"); pg.reload()
        pg.wait_for_selector("text=Weekly Adjustment", timeout=15000)
        assert "earned" in pg.inner_text("body").lower() and "this week" in pg.inner_text("body")
        pg.goto(site + "/#ws-att"); pg.reload()
        pg.wait_for_selector("text=Weekly Hours", timeout=15000)
        txt = pg.inner_text("body").lower()
        assert "available" in txt and "adjusted" in txt and "earned" in txt and not errs, errs
        b.close()


def test_without_the_setting_nothing_new_shows(fresh):
    with sync_playwright() as p:                                                                      # a fresh server: nothing is allocated
        b, pg, errs = _page(p, fresh, "E", "/#ws-home")
        pg.wait_for_selector("text=Hours This Week", timeout=15000)
        assert "Weekly Adjustment" not in pg.inner_text("body") and not errs, errs
        b.close()
