"""29-Dec-2026 navigation (hrintel_app/web/ui.js): the breadcrumb shows the parents only and is a link only on a record
page; Back returns to the screen you came from in one step (tabs are not steps) with the list as it was; a refresh
and the browser's Back keep the record and tab; unsaved changes in a window are asked about; the last screen is kept
for the session. In a real browser against the sample copy. Offline."""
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


def _page(p, site, route="emp-profiles", height=700):
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1500, "height": height})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(site)
    pg.wait_for_selector("#roleSel", timeout=15000)
    pg.evaluate("go(%r)" % route)
    pg.wait_for_selector("#main h2")
    return b, pg, errs


BC = "document.querySelector('#main .bc').textContent.trim()"
H2 = "document.querySelector('#main h2').textContent.trim()"
HASH = "location.hash"


def test_menu_page_shows_the_module_once_and_no_repeated_page_name(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site)
        assert pg.evaluate(BC) == "Employees" and pg.evaluate(H2) == "Employee Profiles"
        assert pg.locator("#main .bc a").count() == 0            # a label, not a second way to the same page
        assert pg.locator("#main .hd [data-act=back]").count() == 1
        assert errs == []
        b.close()


def test_profile_breadcrumb_back_tabs_search_and_scroll(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, height=420)
        cards = pg.locator("#pgrid [data-s]")
        n = cards.count()
        assert n >= 6
        last = cards.nth(n - 1)
        name = last.locator(".tt").inner_text()
        word = name.split()[0].lower()
        pg.fill("#pfq", word)
        shown = pg.evaluate("[...document.querySelectorAll('#pgrid [data-s]')].filter(b=>b.style.display!=='none').length")
        assert 1 <= shown < n
        pg.fill("#pfq", "")
        last.scroll_into_view_if_needed()
        pg.wait_for_timeout(400)                                 # the scroll position is noted
        y = pg.evaluate("document.querySelector('#main').scrollTop")
        assert y > 0
        last.evaluate("b => b.click()")                          # a click that does not scroll the list itself
        pg.wait_for_function(H2 + " === %r" % name)
        assert pg.evaluate(BC) == "Employees › Employee Profiles"   # parents only: the name is in the heading
        links = pg.locator("#main .bc a")
        assert links.count() == 2 and links.all_inner_texts() == ["Employees", "Employee Profiles"]
        assert pg.evaluate("document.querySelector('#nav .sn.active').textContent") == "Employee Profiles"
        emp = pg.evaluate("S.p.id")
        assert pg.evaluate(HASH) == "#emp-profile/" + emp
        depth = pg.evaluate("S.i")
        for t in ("Attendance", "Leave", "Salary"):              # tabs are not Back steps
            pg.locator("#main a, #main button", has_text=t).filter(has_text=t).first.click()
        tab = pg.evaluate("S.p.tab")
        assert tab and pg.evaluate("S.i") == depth and pg.evaluate(HASH) == "#emp-profile/%s/%s" % (emp, tab)
        # a refresh keeps the employee, the tab, the breadcrumb and Back
        pg.reload(); pg.wait_for_selector("#main h2")
        assert pg.evaluate(H2) == name and pg.evaluate("S.p.tab") == tab
        assert pg.evaluate(BC) == "Employees › Employee Profiles"
        # one Back: the list, where it was
        pg.click("#main .hd [data-act=back]")
        pg.wait_for_function(H2 + " === 'Employee Profiles'")
        assert abs(pg.evaluate("document.querySelector('#main').scrollTop") - y) <= 2
        # the browser's Forward and Back agree with the button
        pg.go_forward(); pg.wait_for_function(H2 + " === %r" % name)
        assert pg.evaluate("S.p.tab") == tab
        pg.go_back(); pg.wait_for_function(H2 + " === 'Employee Profiles'")
        # the search survives opening a profile
        pg.fill("#pfq", word)
        pg.locator("#pgrid [data-s]", has_text=name).click()
        pg.wait_for_function(H2 + " === %r" % name)
        pg.locator("#main .bc a", has_text="Employee Profiles").click()      # the breadcrumb returns to that list
        pg.wait_for_function(H2 + " === 'Employee Profiles'")
        assert pg.input_value("#pfq") == word
        assert pg.evaluate("[...document.querySelectorAll('#pgrid [data-s]')].filter(b=>b.style.display!=='none').length") == shown
        assert errs == []
        b.close()


def test_breadcrumb_names_the_list_you_came_from_and_a_direct_address_opens_the_record(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, route="emp-master")
        pg.locator("#main tbody tr.rk").first.click()
        pg.wait_for_function("S.route === 'emp-profile'")
        assert pg.evaluate(BC) == "Employees › Employee Master"
        assert pg.locator("#main .bc a").all_inner_texts() == ["Employee Master"]   # "Employees" would open the same page
        emp, name = pg.evaluate("S.p.id"), pg.evaluate(H2)
        b.close()
        b, pg, errs2 = _page(p, site)                              # a new tab: the saved address
        pg.goto(site + "/#emp-profile/%s/att" % emp); pg.reload(); pg.wait_for_selector("#main h2")
        assert pg.evaluate(H2) == name and pg.evaluate("S.p.tab") == "att"
        assert pg.evaluate(BC) == "Employees › Employee Profiles"
        pg.goto(site + "/#emp-profile/NOT-AN-ID"); pg.reload(); pg.wait_for_selector("#main h2")
        assert pg.locator("#main h2").count() == 1                 # an unknown id never breaks the page
        assert errs == [] and errs2 == []
        b.close()


def test_unsaved_changes_in_a_window_are_asked_about(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, route="emp-master")
        assert pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:r})}).then(x => x.ok)", "H")
        pg.reload(); pg.wait_for_selector("#main .hd button:has-text('Add Employee')")
        pg.locator("#main .hd button", has_text="Add Employee").click()
        pg.wait_for_selector("#ov.on [role=dialog]")
        pg.keyboard.press("Escape")                              # nothing typed: closes at once
        assert pg.locator("#ov.on").count() == 0
        pg.locator("#main .hd button", has_text="Add Employee").click()
        pg.fill("#ov .mb input >> nth=0", "Test Person")
        pg.keyboard.press("Escape")
        assert pg.locator("#ov.on #ovg").count() == 1 and pg.input_value("#ov .mb input >> nth=0") == "Test Person"
        pg.click("[data-act=ovStay]")
        assert pg.locator("#ovg").count() == 0 and pg.locator("#ov.on").count() == 1
        pg.go_back()                                             # the browser's Back: the window first, the page stays
        pg.wait_for_selector("#ovg")
        assert pg.evaluate("S.route") == "emp-master"
        pg.click("[data-act=ovDiscard]")
        assert pg.locator("#ov.on").count() == 0 and pg.evaluate("S.route") == "emp-master"
        assert errs == []
        b.close()


def test_last_screen_is_reopened_in_the_same_browser_tab(site):
    with sync_playwright() as p:
        b, pg, errs = _page(p, site, route="lv-bal")
        pg.goto("about:blank")                                   # away (another portal) ...
        pg.goto(site); pg.wait_for_selector("#main h2")          # ... and back to the start address
        assert pg.evaluate("S.route") == "lv-bal"
        assert errs == []
        b.close()
