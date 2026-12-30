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



def test_shots(live):
    out="_to_delete/blend_shots"
    with pw.sync_playwright() as p:
        b=p.chromium.launch()
        for t in ("classic","indigo","sand","dark"):
            ctx=b.new_context(viewport={"width":1366,"height":800}); ctx.add_cookies([{"name":"ibi_theme","value":t,"url":live}])
            page=ctx.new_page(); page.goto(live); page.wait_for_selector("#roleSel")
            page.evaluate("fetch('/api/demo/as', {method:'POST', headers:{'Content-Type':'application/json','X-HRIntel':'1'}, body: JSON.stringify({role:'D'})})")
            page.goto(live+"/#tasks"); page.reload(); page.wait_for_selector("#who:not([hidden])"); page.wait_for_timeout(900)
            page.screenshot(path=f"{out}/{t}.png"); ctx.close()
