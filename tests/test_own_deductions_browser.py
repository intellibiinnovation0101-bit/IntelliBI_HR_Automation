"""29-Dec-2026: the employee's own deductions on My Dashboard, My Attendance and My Salary And Payslips. The
Working-Hour Shortfalls card on the dashboard stays as it was; Estimated Deduction is a card of its own next to it.
In a real browser against the sample copy. Offline."""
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
        page.errs = []
        page.on("pageerror", lambda e: page.errs.append(str(e)))
        page.goto(f"http://127.0.0.1:{port}")
        page.wait_for_selector("#roleSel", timeout=15000)
        page.select_option("#roleSel", "E")
        page.wait_for_function("() => D && D.letters === 'E'")
        page.wait_for_timeout(400)
        yield page
        b.close()
    srv.should_exit = True


def _go(pg, r, p=None):
    pg.evaluate("([r, p]) => go(r, p || {})", [r, p])
    pg.wait_for_timeout(150)


def test_dashboard_keeps_the_shortfall_card_and_adds_estimated_deduction(pg):
    _go(pg, "ws-home")
    labels = pg.locator("#main .kg.six .k .l").all_inner_texts()
    assert labels[:4] == ["Hours This Week", "Working-Hour Shortfalls", "Estimated Deduction", "Available Leave Balance"], labels
    old = pg.locator("#main .kg.six .k", has_text="Working-Hour Shortfalls")
    assert old.locator(".v").inner_text() == str(pg.evaluate("assess(D.me, thisMonth()).count")) and "threshold: more than" in old.locator(".s").inner_text()
    assert old.get_attribute("data-go") == "ws-att" and old.get_attribute("data-p") == "{}"
    new = pg.locator("#main .kg.six .k", has_text="Estimated Deduction")
    total = pg.evaluate("DED[thisMonth()].total")
    assert new.locator(".v").inner_text() == "₹" + format(round(total), ",") and "provisional" in new.locator(".s").inner_text()
    a, b = old.bounding_box(), new.bounding_box()
    assert abs(a["width"] - b["width"]) < 1 and abs(a["y"] - b["y"]) < 1                        # the same size, on the same line
    same = "e => { const s = getComputedStyle(e), v = getComputedStyle(e.querySelector('.v')), l = getComputedStyle(e.querySelector('.l')); return [s.padding, s.borderRadius, s.backgroundColor, v.fontSize, v.fontWeight, l.fontSize, l.color]; }"
    assert old.evaluate(same) == new.evaluate(same)
    new.click()
    pg.wait_for_timeout(200)
    assert pg.evaluate("S.route") == "ws-att" and pg.locator("#dedt table").count() == 1          # opens the breakdown
    assert pg.errs == []


def test_attendance_cards_table_and_filters(pg):
    _go(pg, "ws-att", {"m": "2026-11"})
    pg.wait_for_selector("#dedt table")
    cards = pg.locator("#main .kg.six .k .l").all_inner_texts()
    assert cards == ["Required Working Hours", "Actual Working Hours", "Net Shortfall Hours", "Unpaid Days", "Fines", "Estimated Deduction"], cards
    d = pg.evaluate("DED['2026-11']")
    rows = pg.locator("#dedt tbody tr.rk")
    assert rows.count() == len(d["lines"]) and "Estimated total so far" in pg.inner_text("#dedt") and "Provisional." in pg.inner_text("#main")
    assert pg.locator("#dedt button:has-text('Request Regularization')").count() == sum(1 for r in d["lines"] if r["cat"].startswith("Missing") and not r["pend"])
    assert pg.locator("#dedt button:has-text('Apply For Leave')").count() == sum(1 for r in d["lines"] if r["cat"] == "Absent")
    pg.click("#main .kg.six .k:has-text('Unpaid Days')")
    assert pg.locator("#dedt tbody tr.rk").count() == sum(1 for r in d["lines"] if r.get("days") is not None) and "Estimated total" not in pg.inner_text("#dedt")
    pg.click("#dedt button:has-text('Show All')")
    assert pg.locator("#dedt tbody tr.rk").count() == len(d["lines"])
    pg.locator("#dedt tbody tr.rk td").first.click()                                                # a line opens the day
    pg.wait_for_function("() => document.querySelector('#ov').classList.contains('on')")
    assert "Attendance Details" in pg.inner_text("#ov")
    pg.evaluate("closeOv()")
    pg.click("#dedt button:has-text('Request Regularization') >> nth=0")
    pg.wait_for_function("() => document.querySelector('#ov').classList.contains('on')")
    assert "Regularization" in pg.inner_text("#ov")
    pg.evaluate("closeOv()")
    pg.click("#main .kg.six .k:has-text('Estimated Deduction')")
    pg.wait_for_timeout(200)
    assert pg.evaluate("[S.route, S.p.m]") == ["ws-pay", "2026-11"]
    assert pg.errs == []


def test_salary_page_statement_and_a_final_month(pg):
    _go(pg, "ws-pay")
    t = pg.inner_text("#main")
    d = pg.evaluate("DED[thisMonth()]")
    assert "Attendance Deductions" in t and "Provisional" in t and "Estimated attendance deductions" in t and "₹" + format(d["gross"], ",") in t
    assert "Salary Revision History" in t and "Payslips" in t                                      # the page keeps what it had
    pg.select_option("#mSel", "2026-10")
    pg.wait_for_function("() => DED['2026-10']")
    pg.wait_for_timeout(200)
    t = pg.inner_text("#main")
    assert "Final" in t and "locked" in t and "Estimated" not in t
    pg.click("#main a.lk:has-text('See The Dates')")
    pg.wait_for_selector("#dedt table")
    assert pg.evaluate("[S.route, S.p.m]") == ["ws-att", "2026-10"]
    t = pg.inner_text("#main")
    assert "Final." in t and "Total deducted" in t and pg.locator("#dedt button").count() == 0 and "Estimated" not in pg.inner_text("#dedt")
    assert pg.errs == []


def test_a_manager_sees_no_amounts_for_the_team(pg):
    pg.select_option("#roleSel", "M")
    pg.wait_for_function("() => D && D.letters.includes('M')")
    pg.wait_for_timeout(400)
    rep = pg.evaluate("scope().find(e => e.id !== D.me).id")
    _go(pg, "emp-profile", {"id": rep, "tab": "att"})
    t = pg.inner_text("#main")
    assert "Estimated Deduction" not in t and "Deductions" not in t and "₹" not in t and "Working-Hour Shortfalls" in t
    assert pg.evaluate("Object.keys(DED).every(m => !DED[m] || DED[m].gross === Math.round(me().ctc / 12))")
    assert pg.errs == []
