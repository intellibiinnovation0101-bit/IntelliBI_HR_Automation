"""29-Dec-2026: the IntelliBI logo at the top left opens Home — the first page of the signed-in person's menu (the page
HRIntel opens after sign-in) — by mouse and by keyboard, for every role. Real browser against the sample copy. Offline."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_quick_links_browser import site  # noqa: E402,F401  (fixture)

LOGO = "#brand img"


def _as(pg, site, role):
    pg.goto(site)
    pg.wait_for_selector("#roleSel", timeout=15000)
    assert pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, "
                       "body: JSON.stringify({role:r})}).then(x => x.ok)", role)
    pg.goto(site + "/#ql")
    pg.reload()
    pg.wait_for_selector(".qcard", timeout=15000)


@pytest.mark.parametrize("role", ["D", "H", "M", "S"])
def test_logo_opens_home(site, role):
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1366, "height": 850})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Content Security Policy" in m.text else None)
        _as(pg, site, role)
        assert (pg.get_attribute(LOGO, "alt"), pg.get_attribute(LOGO, "role"), pg.get_attribute(LOGO, "title"),
                pg.get_attribute(LOGO, "tabindex")) == ("IntelliBI", "link", "Home", "0")
        assert pg.evaluate(f"getComputedStyle(document.querySelector({LOGO!r})).cursor") == "pointer"
        home = pg.evaluate("firstRoute()")
        assert home and home != "ql" and pg.evaluate("S.route") == "ql"
        pg.click(LOGO)                                                  # mouse
        pg.wait_for_function("h => S.route === h", arg=home)
        assert pg.evaluate("location.hash") == "#" + home and pg.locator(".qcard").count() == 0
        assert pg.locator(f"#nav a.sn.active[data-go='{home}']").count() == 1
        pg.evaluate("go('ql')"); pg.wait_for_selector(".qcard")         # keyboard
        pg.focus(LOGO); pg.keyboard.press("Enter")
        pg.wait_for_function("h => S.route === h", arg=home)
        pg.click(LOGO)                                                  # already on Home: stays there
        assert pg.evaluate("S.route") == home and not errs, errs
        b.close()
