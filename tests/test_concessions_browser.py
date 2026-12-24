"""Shift Allocation concessions and Comp Off screens, in a real browser against the sample (demo) copy. Offline."""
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


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    root = tmp_path_factory.mktemp("hr")
    app = create({"demo": True}, root, worker=False)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True); t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True


def _page(p, site, role):
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(site)
    pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({role:r})})", role)
    pg.goto(site + "/#cfg-pol")
    pg.wait_for_selector("text=Shift Allocation", timeout=15000)
    return b, pg, errs


def test_allocate_shift_form_with_concessions(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "H")
        pg.click("button:has-text('Allocate Shift')")
        pg.wait_for_selector("#f_late_on")
        assert not pg.is_visible("#f_late_min") and not pg.is_visible("#f_early_min")         # hidden until ticked
        pg.check("#f_late_on")
        assert pg.is_visible("#f_late_min") and pg.is_visible("#f_late_n") and not pg.is_visible("#f_early_min")
        assert "Permitted Duration (Minutes)" in pg.inner_text("#ov") and "Maximum Frequency (Times per Week)" in pg.inner_text("#ov")
        pg.fill("#f_late_min", "30"); pg.fill("#f_late_n", "2")
        pg.select_option("#f_level", "Department")
        pg.select_option("#f_target", index=1)
        pg.click("#ov button:has-text('Allocate Shift')")
        pg.wait_for_selector("text=30 min", timeout=10000)                                    # the Concessions chip in the list
        assert "Late ≤ 30 min · 2/wk" in pg.inner_text("main, #app, body")
        pg.locator("tr:has-text('Late ≤ 30 min') button:has-text('Edit')").click()                                                   # editing a not-started allocation
        pg.wait_for_selector("#f_late_min")
        assert pg.input_value("#f_late_min") == "30" and pg.is_checked("#f_late_on") and not pg.is_checked("#f_early_on")
        assert not errs, errs
        b.close()


def test_bad_duration_shows_the_message_on_the_field(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "H")
        pg.click("button:has-text('Allocate Shift')")
        pg.check("#f_early_on"); pg.fill("#f_early_min", "0"); pg.fill("#f_early_n", "1")
        pg.select_option("#f_level", "Organization")
        pg.click("#ov button:has-text('Allocate Shift')")
        pg.wait_for_selector("text=must be a whole number from 1 to 240", timeout=10000)
        assert not errs, errs
        b.close()


def test_my_leaves_shows_the_compensatory_off_card(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "E")
        pg.goto(site + "/#ws-leave")
        pg.wait_for_selector("text=Compensatory Off", timeout=15000)
        txt = pg.inner_text("body")
        assert "Waiting For Approval" in txt and "Available" in txt and not errs, errs
        b.close()
