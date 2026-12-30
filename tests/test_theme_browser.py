"""29-Dec-2026: the Appearance row of the account menu in a real browser: one compact row, instant switching, preview on
hover, Restore default, the choice kept across a reload, and System Default following the device."""
import time

import pytest

pw = pytest.importorskip("playwright.sync_api")
import os
import socket
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
import uvicorn  # noqa: E402

from hrintel.server import create  # noqa: E402


@pytest.fixture(scope="module")
def live(tmp_path_factory):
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


def theme(page):
    return page.evaluate("[document.documentElement.dataset.theme, document.documentElement.dataset.pref]")


def cookie(ctx):
    return next((c["value"] for c in ctx.cookies() if c["name"] == "ibi_theme"), None)


def open_menu(page):
    page.click("#who"); page.wait_for_selector("#whomenu .ibi-ap .dot")


def test_appearance_row(live):
    with pw.sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1366, "height": 900}); page = ctx.new_page()
        errs = []; page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(live); page.wait_for_selector("#roleSel")
        page.evaluate("fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:'D'})})")
        page.goto(live + "/#dash-hr"); page.reload(); page.wait_for_selector("#who:not([hidden])")
        assert theme(page) == ["classic", "classic"] and cookie(ctx) is None                 # Classic Light is what everybody has until they choose
        open_menu(page)
        assert page.locator("#whomenu .ibi-ap .dot").count() == 9 and page.locator("#whomenu .ibi-ap .rst[aria-disabled=true]").count() == 1
        row = page.locator("#whomenu .ibi-ap").bounding_box(); assert row["height"] <= 48           # one compact row
        names = page.eval_on_selector_all("#whomenu .ibi-ap .dot", "e => e.map(x => x.title)")
        assert names == ["Classic Light", "Warm Sand", "Ocean Teal", "Forest Green", "Royal Indigo", "Rose Berry", "Graphite", "Premium Dark", "System Default"]
        page.hover("#whomenu .ibi-ap .dot[data-t=sand]"); assert theme(page)[0] == "sand"           # preview before choosing
        page.mouse.move(5, 300); time.sleep(.1); assert theme(page) == ["classic", "classic"]       # ...and back when the pointer leaves
        page.click("#whomenu .ibi-ap .dot[data-t=dark]")                                             # instant, the menu stays open
        assert theme(page) == ["dark", "dark"] and cookie(ctx) == "dark" and page.is_visible("#whomenu")
        assert page.locator("#whomenu .ibi-ap .dot[aria-checked=true]").get_attribute("data-t") == "dark"
        assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(11, 21, 38)"
        page.reload(); page.wait_for_selector("#who"); assert theme(page) == ["dark", "dark"]        # kept
        open_menu(page)                                                                              # the menu is rebuilt on each opening: the row is back
        assert page.locator("#whomenu .ibi-ap .dot[aria-checked=true]").get_attribute("data-t") == "dark"
        page.click("#whomenu .ibi-ap .dot[data-t=system]"); assert theme(page)[1] == "system"
        page.focus("#whomenu .ibi-ap .dot[data-t=system]"); page.keyboard.press("ArrowLeft")          # keyboard: arrows move and choose
        assert theme(page)[1] == "dark"
        page.click("#whomenu .ibi-ap .rst")                                                          # Restore default
        assert theme(page) == ["classic", "classic"] and cookie(ctx) == "classic"
        assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(242, 245, 250)"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        ctx2 = b.new_context(color_scheme="dark"); p2 = ctx2.new_page()                              # System Default follows the device
        ctx2.add_cookies([{"name": "ibi_theme", "value": "system", "url": live}]); p2.goto(live)
        assert theme(p2) == ["dark", "system"]
        ctx3 = b.new_context(color_scheme="light"); p3 = ctx3.new_page()
        ctx3.add_cookies([{"name": "ibi_theme", "value": "system", "url": live}]); p3.goto(live)
        assert theme(p3) == ["classic", "system"]
        assert not errs, errs[:3]
        b.close()
