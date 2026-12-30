"""Help Centre (30-Dec-2026): the ? icon in the HRIntel header and the user manual behind it. The manual is one file
(hrintel/help_manual.md); the SERVER sends each person only the articles their roles and permissions allow, so the page
cannot show a topic outside their access. Offline, like test_hrintel.py; the browser part runs against the sample copy."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]

from hrintel import help as HC  # noqa: E402
from hrintel.access import CAPS  # noqa: E402
from test_hrintel import H, WEEK, World, _clock, srv, w  # noqa: E402,F401 — fixtures

UI = (ROOT / "hrintel_app" / "web" / "ui.js").read_text(encoding="utf-8")
NAV = {}                                                    # route -> the letters of every place the menu lists it
for r, _n, letters in re.findall(r"\['([a-z]+(?:-[a-z]+)?)','([^']+)','([A-Z]+)'", UI[UI.index("const NAV = ["):UI.index("const TEAM = [")]):
    NAV.setdefault(r, []).append(set(letters))


def _articles():
    return [a for c in HC.manual() for a in c["articles"]]


def test_the_manual_is_complete_and_every_article_names_who_may_read_it():
    arts = _articles()
    assert len(arts) >= 50 and all(a["ok"] and a["for"] and a["html"] for a in arts)
    ids = [a["id"] for a in arts]
    assert len(ids) == len(set(ids))
    for a in arts:
        assert all(c in CAPS for c in a["can"]), a["title"]
        for target in re.findall(r'data-arg="&quot;([a-z0-9-]+)&quot;"', a["html"]):
            assert target in ids, (a["title"], target)                       # links between topics lead somewhere
        if a["route"]:
            assert a["route"] in NAV, (a["title"], a["route"])                # the page exists in the menu
            if len(NAV[a["route"]]) == 1:
                assert a["for"] == NAV[a["route"]][0], (a["title"], a["for"], NAV[a["route"]][0])   # same roles as the page
    covered = {a["route"] for a in arts}
    assert {"ws-home", "ws-leave", "tasks", "tasks-appr", "emp-master", "att-reg", "lv-apps", "ta-cand", "onb-join", "off-res",
            "pay-run", "doc-gen", "pf-q", "rep", "cfg-rules", "adm-users", "adm-audit", "mi-dir"} <= covered


def test_a_mistake_in_the_file_hides_a_topic_and_never_opens_one():
    cats = HC.parse("# C {#c}\n## No tag {#a}\ntext\n## Bad permission {#b} <!-- for: E; can: nosuch -->\ntext\n"
                    "## Fine {#f} <!-- for: H; can: pay|hire; not: D -->\n<b>x</b> **y** [z](#f)\n")
    a, b, f = cats[0]["articles"]
    none = {k: False for k in CAPS}
    assert not HC.allowed(a, "DEFHMS", {k: True for k in CAPS}) and not HC.allowed(b, "E", none)
    assert HC.allowed(f, "EH", dict(none, hire=True)) and not HC.allowed(f, "EH", none)
    assert not HC.allowed(f, "E", dict(none, pay=True)) and not HC.allowed(f, "DEH", dict(none, pay=True))
    assert "&lt;b&gt;x&lt;/b&gt;" in f["html"] and "<b>y</b>" in f["html"] and 'data-act="hcOpen"' in f["html"]   # the file cannot inject markup


@pytest.mark.parametrize("who", ["dir", "hr", "fin", "mgr", "emp", "root"])
def test_each_person_receives_only_the_topics_of_their_roles(srv, who):
    c = srv(who)
    snap, got = c.get("/api/snap").json(), c.get("/api/help").json()
    ids = {a["id"] for cat in got["cats"] for a in cat["articles"]}
    want = {a["id"] for a in _articles() if HC.allowed(a, snap["letters"], snap["can"])}
    assert ids == want and ids and all(cat["articles"] for cat in got["cats"])
    for cat in got["cats"]:
        for a in cat["articles"]:
            assert set(a) == {"id", "title", "html", "route", "kw"}             # the access tags themselves are not sent
            if a["route"]:
                assert any(set(snap["letters"]) & l for l in NAV[a["route"]]), (who, a["id"])   # a page of this person's roles
    L = set(snap["letters"])
    assert "start-nav" in ids and ("ws-home" in ids) == ("D" not in L)
    assert ("pay-run" in ids) == bool(L & set("DHF") and (snap["can"]["pay"] or snap["can"]["payPrep"]))
    assert ("adm-users" in ids) == ("S" in L) and ("mi-dir" in ids) == ("D" in L) and ("emp-master" in ids) == bool(L & set("DHFM"))


def test_an_employee_gets_no_hr_payroll_or_admin_topic_and_nobody_gets_it_signed_out(srv):
    ids = {a["id"] for cat in srv("emp").get("/api/help").json()["cats"] for a in cat["articles"]}
    text = srv("emp").get("/api/help").text
    assert not ids & {"pay-run", "pay-inc", "off-fnf", "emp-master", "ta-cand", "adm-users", "adm-audit", "cfg-rules", "mi-dir", "team-approvals"}
    assert "Salary processing" not in text and "Audit" not in text and "Employee Master" not in text
    assert srv().get("/api/help").status_code == 401


pw = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_quick_links_browser import site  # noqa: E402,F401  (fixture)


def _open(p, site, role, width=1366):
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": width, "height": 850})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Content Security Policy" in m.text else None)
    pg.goto(site)
    pg.wait_for_selector("#roleSel", timeout=15000)
    assert pg.evaluate("r => fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, "
                       "body: JSON.stringify({role:r})}).then(x => x.ok)", role)
    pg.reload()
    pg.wait_for_selector("#nav .navi", timeout=15000)
    return b, pg, errs


@pytest.mark.parametrize("width", [1366, 420])
def test_help_icon_sits_with_the_bell_and_looks_the_same(site, width):
    with sync_playwright() as p:
        b, pg, errs = _open(p, site, "E", width)
        order = pg.evaluate("[...document.querySelectorAll('.topbar .in button')].map(x => x.id).filter(i => ['helpbtn','bell','who','out'].includes(i))")
        assert order[:2] == ["helpbtn", "bell"] and pg.get_attribute("#helpbtn", "title") == "Help Centre"
        look = pg.evaluate("['#helpbtn','#bell'].map(q => { const e = document.querySelector(q), s = getComputedStyle(e), r = e.getBoundingClientRect(), v = e.querySelector('svg').getBoundingClientRect();"
                           " return [Math.round(r.width), Math.round(r.height), s.color, s.borderRadius, Math.round(v.width), Math.round(r.top)]; })")
        assert look[0] == look[1], look
        pg.hover("#helpbtn"); hov = pg.evaluate("getComputedStyle(document.querySelector('#helpbtn')).backgroundColor")
        pg.hover("#bell"); assert hov == pg.evaluate("getComputedStyle(document.querySelector('#bell')).backgroundColor")
        pg.click("#helpbtn"); pg.wait_for_selector("#hcbody .hc-a")
        box = pg.evaluate("(() => { const r = document.querySelector('#hcpanel').getBoundingClientRect(); return [r.left >= 0, r.right <= innerWidth, r.bottom <= innerHeight]; })()")
        assert box == [True, True, True]
        assert not errs, errs
        b.close()


def test_search_open_a_topic_go_to_its_page_and_close(site):
    with sync_playwright() as p:
        b, pg, errs = _open(p, site, "E")
        pg.click("#helpbtn"); pg.wait_for_selector("#hcbody .hc-a")
        assert pg.get_attribute("#helpbtn", "aria-expanded") == "true"
        body = pg.inner_text("#hcbody")
        assert "My Dashboard" in body and "Payroll Run" not in body and "Audit Log" not in body and "Directory" not in body
        pg.fill("#hcq", "apply leave")
        pg.wait_for_function("document.querySelectorAll('#hcbody .hc-a').length >= 1 && document.querySelectorAll('#hcbody .hc-a').length < 6")
        pg.fill("#hcq", "zzzz"); assert "No topic matches" in pg.inner_text("#hcbody")
        pg.fill("#hcq", "earned leave"); pg.click("#hcbody .hc-a >> text=Leave")
        pg.wait_for_selector("#hcbody .hc-art h3")
        assert pg.inner_text("#hcbody .hc-art h3") == "Leave" and pg.is_hidden("#hcq") and pg.is_visible("#hcback")
        pg.click("[data-act=hcGo]"); pg.wait_for_function("S.route === 'ws-leave'")
        assert pg.is_hidden("#hcpanel") and pg.get_attribute("#helpbtn", "aria-expanded") == "false"
        pg.click("#helpbtn"); pg.wait_for_selector("#hcbody .hc-art")                  # reopens on the topic; its own page: no button
        assert pg.locator("[data-act=hcGo]").count() == 0
        pg.keyboard.press("Escape"); pg.wait_for_selector("#hcq")                        # Escape: back to the list, then closed
        assert pg.input_value("#hcq") == "earned leave" and pg.locator("#hcbody .hc-art").count() == 0
        pg.keyboard.press("Escape"); assert pg.is_hidden("#hcpanel")
        pg.click("#helpbtn"); pg.click("#main"); assert pg.is_hidden("#hcpanel")       # a click elsewhere closes it
        pg.click("#helpbtn"); pg.click("#who"); assert pg.is_hidden("#hcpanel") and pg.is_visible("#whomenu")
        assert not errs, errs
        b.close()


@pytest.mark.parametrize("role,has,lacks", [("F", "Payroll Run", "Users"), ("S", "Users", "Payroll Run"), ("D", "Executive Summary", "My Dashboard"),
                                            ("M", "Your team's pages", "Payroll Run"), ("H", "Candidates", "Users")])
def test_the_panel_follows_viewing_as(site, role, has, lacks):
    with sync_playwright() as p:
        b, pg, errs = _open(p, site, role)
        pg.click("#helpbtn"); pg.wait_for_selector("#hcbody .hc-a")
        titles = pg.evaluate("[...document.querySelectorAll('#hcbody .hc-a span')].map(x => x.textContent)")
        assert has in titles and lacks not in titles, titles
        assert not errs, errs
        b.close()
