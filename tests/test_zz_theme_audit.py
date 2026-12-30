"""29-Dec-2026: appearance audit of the HRIntel screens. Opens every sidebar screen, the account menu and a popup in
the chosen theme(s) (env IBI_THEMES, default 'classic,sand,ocean,forest,indigo,rose,graphite,dark'; a few screens unless IBI_FULL=1), checks the contrast of every text on the screen
(4.5:1; 3:1 for large text) and compares with Classic Light: a text may not be harder to read in a theme than the same
kind of text is today.  Set IBI_SHOTS=<folder> to keep a screenshot of every screen."""
import json
import os
import re
import time

import pytest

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

pw = pytest.importorskip("playwright.sync_api")
AUD = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "theme_audit.js"), encoding="utf-8").read()
THEMES = os.environ.get("IBI_THEMES", "classic,sand,ocean,forest,indigo,rose,graphite,dark").split(",")
SHOTS = os.environ.get("IBI_SHOTS", "")
QUICK = ["dash-hr", "tasks", "emp-master", "ql", "popup"]                      # the everyday check; IBI_ONLY=<screens> picks others, IBI_FULL=1 opens every screen
ONLY = [] if os.environ.get("IBI_FULL") else [x for x in os.environ.get("IBI_ONLY", "").split(",") if x] or QUICK


def run_theme(live, theme, width=1440):
    res, errs = {}, []
    with pw.sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": width, "height": 900})
        ctx.add_cookies([{"name": "ibi_theme", "value": theme, "url": live}])
        page = ctx.new_page(); page.on("pageerror", lambda e: errs.append(str(e)[:160]))
        page.goto(live); page.wait_for_selector("#roleSel")
        res["login"] = page.evaluate(AUD)
        page.evaluate("fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:'D'})})")
        page.goto(live + "/#dash-hr"); page.reload(); page.wait_for_selector("#who:not([hidden])"); time.sleep(1)
        routes = page.evaluate("()=>[...new Set([...document.querySelectorAll('[data-go]')].map(e=>e.dataset.go))]")
        for k in routes:
            if ONLY and k not in ONLY: continue
            page.goto(live + "/#" + k); page.reload(); time.sleep(1.0)
            res[k] = page.evaluate(AUD)
            if SHOTS: page.screenshot(path=os.path.join(SHOTS, f"hr_{theme}_{k}.jpg"), type="jpeg", quality=75)
        if not ONLY or "popup" in ONLY:
            page.goto(live + "/#tasks-appr"); page.reload(); time.sleep(1)
            page.evaluate("fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:'H'})})")
            page.reload(); time.sleep(1)
            btn = page.locator("#main button", has_text="Open")
            if btn.count():
                btn.first.click(); time.sleep(1.0)
                res["popup_task"] = page.evaluate(AUD)
                if SHOTS: page.screenshot(path=os.path.join(SHOTS, f"hr_{theme}_popup.jpg"), type="jpeg", quality=75)
                page.keyboard.press("Escape")
            page.evaluate("fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:'D'})})")
            page.goto(live + "/#dash-hr"); page.reload(); page.wait_for_selector("#who:not([hidden])")
        page.click("#who"); time.sleep(.4)
        res["account_menu"] = page.evaluate(AUD)
        res["menu_has_row"] = page.locator("#whomenu .ibi-ap .dot").count()
        b.close()
    return res, errs


def groups(res):
    g = {}
    for scr, v in res.items():
        if not isinstance(v, dict) or "fails" not in v: continue
        for f in v["fails"]:
            g.setdefault((scr, f["txt"]), (f["cls"][:30], f["cr"], f["fg"], f["bg"]))
    return g


def test_audit(live):
    out = {}
    for t in THEMES:
        res, errs = run_theme(live, t)
        out[t] = (res, errs)
    base = groups(out["classic"][0]) if "classic" in out else {}
    report = {}
    for t, (res, errs) in out.items():
        g = groups(res)
        new = {k: v for k, v in g.items() if k not in base}
        report[t] = {"screens": len([1 for v in res.values() if isinstance(v, dict) and "fails" in v]),
                     "texts": sum(v["checked"] for v in res.values() if isinstance(v, dict) and "checked" in v),
                     "fail_groups": len(g), "new_vs_classic": new, "js_errors": errs[:3], "menu_row": res.get("menu_has_row")}
    d = os.environ.get("IBI_REPORT", "")
    if d: json.dump(report, open(d, "w"), indent=1)
    for t, r in report.items():
        print(t, {k: v for k, v in r.items() if k != "new_vs_classic"}, "NEW:", len(r["new_vs_classic"]))
        for k, v in list(r["new_vs_classic"].items())[:25]: print("   ", k, v)
    assert all(not r["js_errors"] for r in report.values())
    for t, r in report.items():
        assert t == "classic" or not r["new_vs_classic"], f"{t}: text that is harder to read than in Classic Light: {r['new_vs_classic']}"
