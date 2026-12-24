"""Quick Links cards (SalesIntel look, one action per card) and Manage Links, in a real browser against the sample copy. Offline."""
import os
import socket
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
pytest.importorskip("playwright")
import uvicorn  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from hrintel.server import create  # noqa: E402

SHOTS = os.environ.get("HRINTEL_SHOTS")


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


def _page(p, site, role, width=1600):
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": width, "height": 900}, device_scale_factor=2 if SHOTS else 1)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(site)
    pg.wait_for_selector("#roleSel", timeout=15000)
    assert pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:r})}).then(x => x.ok)", role)
    pg.goto(site + "/#ql")
    pg.reload()
    pg.wait_for_selector(".qcard", timeout=15000)
    pg.evaluate("window.open = u => { window.OPENED = u; }")          # WhatsApp itself is never opened here
    return b, pg, errs


def _shot(pg, name):
    if SHOTS:
        pg.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


def _sent(pg):
    u = urlparse(pg.evaluate("window.OPENED"))
    return u.netloc + u.path, parse_qs(u.query)["text"][0]


@pytest.mark.parametrize("role", ["D", "H", "M", "S"])
def test_cards_have_one_action(site, role):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, role)
        cards = pg.locator(".qcard")
        assert cards.count() == 2 and cards.locator(".qc-wa").all_inner_texts() == ["Share via WhatsApp"] * 2
        assert pg.locator("#main .qcard button, #main .qcard a").count() == 0
        text = pg.inner_text("#main")
        for gone in ("Open Link", "Copy Link", "Move Up", "Remove", "https://"):
            assert gone not in text
        assert pg.locator("button:has-text('Manage Links')").count() == (1 if role in "DHS" else 0)
        _shot(pg, f"cards_{role}")
        b.close()
        assert not errs


def test_share_opens_whatsapp_with_the_right_form(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "H")
        pg.click(".qcard:has-text('Employee Onboarding Form')")
        pg.wait_for_selector("#waMsg")
        _shot(pg, "share")
        pg.fill("#f_waPhone", "9000000001")
        pg.click("#ov button:has-text('Open WhatsApp')")
        to, msg = _sent(pg)
        assert to == "wa.me/919000000001" and "https://forms.gle/iCgkeh5BNdpS4fx87" in msg and "Employee Onboarding Form" in msg
        pg.click(".qcard:has-text('Candidate Registration Form')")
        pg.wait_for_selector("#waMsg")
        pg.click("#ov button:has-text('Open WhatsApp')")
        to, msg = _sent(pg)
        assert to == "wa.me/" and "candidate registration" in msg and "https://forms.gle/HfSX7jPm1ARDZXXA8" in msg
        pg.goto(site + "/#ta-cand")                                      # the same message from the Candidates page
        pg.click("button:has-text('Share Registration Form')")
        assert "https://forms.gle/HfSX7jPm1ARDZXXA8" in pg.input_value("#waMsg")
        b.close()
        assert not errs


def test_manage_links(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "D")
        row = lambda t: pg.locator(f"#ov tr:has-text('{t}')")
        titles = pg.locator(".qcard .qc-t")
        pg.click("button:has-text('Manage Links')")
        _shot(pg, "manage")
        row("Employee Onboarding Form").locator("button:has-text('Move Up')").click()
        expect(titles).to_have_text(["Employee Onboarding Form", "Candidate Registration Form"])
        row("Employee Onboarding Form").locator("button:has-text('Disable')").click()
        row("Employee Onboarding Form").locator("button:has-text('Enable')").wait_for()
        expect(titles).to_have_text(["Candidate Registration Form"])
        row("Employee Onboarding Form").locator("button:has-text('Enable')").click()
        row("Employee Onboarding Form").locator("button:has-text('Disable')").wait_for()
        pg.click("#ov .mf button:has-text('Add Quick Link')")
        pg.fill("#f_title", "Staff Sheet"); pg.select_option("#f_kind", "Google Sheet"); pg.fill("#f_url", "https://docs.google.com/spreadsheets/d/x")
        pg.click("#ov button:has-text('Save Quick Link')")
        pg.wait_for_selector("a.qcard:has-text('Staff Sheet')")            # not a form: the card opens it
        assert "Share via WhatsApp" not in pg.inner_text("a.qcard")
        pg.click("button:has-text('Manage Links')")
        row("Staff Sheet").locator("button:has-text('Edit')").click()
        pg.fill("#f_title", "Staff List")
        pg.click("#ov button:has-text('Save Quick Link')")
        row("Staff List").locator("button:has-text('Remove')").click()
        pg.click("#ov button:has-text('Remove Quick Link')")
        expect(titles).to_have_count(2)
        row("Employee Onboarding Form").locator("button:has-text('Move Down')").click()
        expect(titles).to_have_text(["Candidate Registration Form", "Employee Onboarding Form"])
        b.close()
        assert not errs


def test_phone_width_does_not_overflow(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, "D", 390)
        assert pg.evaluate("document.querySelector('#main').scrollWidth <= document.querySelector('#main').clientWidth + 1")
        _shot(pg, "phone")
        b.close()
        assert not errs
