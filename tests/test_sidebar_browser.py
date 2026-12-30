"""29-Dec-2026 sidebar (hrintel_app/web/ui.js): every parent menu opens on a click and closes on the next one, also
while one of its pages is selected; the arrow and aria-expanded follow; the page on screen, the address and the
server are left alone; a closed parent stays closed until the person opens it or navigates into it. In a real browser
against the sample copy. Offline."""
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

ST = """() => [...document.querySelectorAll('#nav .grp')].map(li => { const b = li.querySelector('.navi'), ch = b.querySelector('.chev');
  return { k:b.title, open:li.classList.contains('open'), shown:getComputedStyle(li.querySelector('.sub')).display !== 'none',
           rot:getComputedStyle(ch).transform !== 'none', aria:b.getAttribute('aria-expanded'), act:b.classList.contains('active') }; })"""


@pytest.fixture(scope="module")
def pg(tmp_path_factory):
    app = create({"demo": True}, tmp_path_factory.mktemp("hr"), worker=False)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1500, "height": 950})
        page.errs, page.calls = [], []
        page.on("pageerror", lambda e: page.errs.append(str(e)))
        page.on("request", lambda r: page.calls.append(r.url) if "/api/" in r.url else None)
        page.goto(f"http://127.0.0.1:{port}")
        page.wait_for_selector("#roleSel", timeout=15000)
        yield page
        b.close()
    srv.should_exit = True


def _as(pg, role):
    pg.select_option("#roleSel", role)
    pg.wait_for_function("r => D && document.querySelector('#roleSel').value === r", arg=role)
    pg.wait_for_timeout(600)
    pg.evaluate("sessionStorage.clear(); S.open = {}; S.route = ''; S.i = 0; go(firstRoute(), {}, {replace:true})")


def _g(pg, k):
    return next(g for g in pg.evaluate(ST) if g["k"] == k)


@pytest.mark.parametrize("role", ["D", "H", "M", "E", "S"])
def test_every_parent_opens_and_closes_and_leaves_the_page_alone(pg, role):
    _as(pg, role)
    for k in [g["k"] for g in pg.evaluate(ST)]:
        sel = f'#nav .navi[title="{k}"]'
        for own in (False, True):                                          # with another page on screen, then one of its own
            if own:
                pg.evaluate("k => go(menu().find(g => g[1] === k)[3][0][0])", k)
            before, route, size, calls, steps = _g(pg, k), pg.evaluate("S.route"), pg.evaluate("document.querySelector('#main').innerHTML.length"), len(pg.calls), pg.evaluate("history.length")
            pg.click(sel); one = _g(pg, k)
            pg.click(sel); two = _g(pg, k)
            assert one["open"] != before["open"] and two["open"] == before["open"], (role, k, own)
            for g in (before, one, two):                                   # the submenu, the arrow and aria-expanded say the same
                assert g["open"] == g["shown"] == g["rot"] and g["aria"] == str(g["open"]).lower(), (role, k, own, g)
            assert before["act"] == one["act"] == two["act"] == own or (not own and before["act"]), (role, k)
            assert [pg.evaluate("S.route"), pg.evaluate("document.querySelector('#main').innerHTML.length"), len(pg.calls), pg.evaluate("history.length")] == [route, size, calls, steps], (role, k, own)
    assert pg.errs == []


def test_a_closed_parent_stays_closed_until_asked(pg):
    _as(pg, "H")
    pg.evaluate("go('emp-master')")
    pg.click('#nav .navi[title="Employees"]')
    assert not _g(pg, "Employees")["open"] and _g(pg, "Employees")["act"]          # closed, still marked as the current module
    pg.evaluate("async () => { load(await api('snap')); render(); }")
    pg.wait_for_timeout(400)
    assert not _g(pg, "Employees")["open"]                                         # the 3-minute refresh
    pg.evaluate("go('emp-master', {tab:'former'})")
    assert not _g(pg, "Employees")["open"]                                         # a tab or filter of the same page
    pg.evaluate("go('lv-apps')")
    assert _g(pg, "Leave")["open"] and not _g(pg, "Employees")["open"]            # going somewhere opens that parent only
    pg.go_back(); pg.wait_for_timeout(250)
    assert pg.evaluate("S.route") == "emp-master" and _g(pg, "Employees")["open"]  # Back shows where you are
    pg.focus('#nav .navi[title="Employees"]'); pg.keyboard.press("Enter")
    assert not _g(pg, "Employees")["open"] and pg.evaluate("document.activeElement.title") == "Employees"
    assert pg.errs == []


def test_icon_rail_and_phone(pg):
    _as(pg, "D")
    pg.click("#nav [data-act=navToggle]")
    pg.click('#nav .navi[title="Payroll"]')
    assert not pg.evaluate("document.querySelector('#nav').classList.contains('collapsed')") and _g(pg, "Payroll")["open"] and pg.evaluate("S.route") == "dash-hr"
    pg.set_viewport_size({"width": 390, "height": 800})
    pg.click('#nav .navi[title="Employees"]')                                      # no submenu on a phone: the first page opens, as before
    pg.wait_for_timeout(150)
    assert pg.evaluate("S.route") == "emp-master"
    pg.set_viewport_size({"width": 1500, "height": 950})
    assert pg.errs == []
