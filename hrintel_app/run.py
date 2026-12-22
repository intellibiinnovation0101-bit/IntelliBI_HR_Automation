"""
Starts HRIntel.   python hrintel_app/run.py [--demo] [--no-browser]
--demo opens a separate copy with fictional sample data on this computer only (port + 1).
"""
from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
import _bootstrap  # noqa: E402,F401
import config_loader  # noqa: E402


def running(port: int, demo: bool) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as r:
            d = json.load(r)
            return d.get("app") == "HRIntel" and d.get("demo") == demo
    except (OSError, ValueError, AttributeError):
        return False


def main() -> int:
    p = argparse.ArgumentParser(description="HRIntel web application")
    p.add_argument("--demo", action="store_true", help="fictional sample data, this computer only")
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()
    cfg = dict(config_loader.get("hrintel", {}) or {}, google_drive=config_loader.get("google_drive", {}) or {})
    port, host = int(cfg.get("port", 8620)), str(cfg.get("host") or "127.0.0.1")
    if a.demo:
        port, host = port + 1, "127.0.0.1"
        cfg.update(demo=True, email_mode="log", attendance_source="none", database_url="")
    url = f"http://localhost:{port}/"
    if running(port, a.demo):
        print(f"HRIntel is already running: {url}")
        if not a.no_browser:
            webbrowser.open(url)
        return 0

    handler = logging.handlers.RotatingFileHandler(ROOT / "logs" / ("hrintel_demo.log" if a.demo else "hrintel.log"), maxBytes=2_000_000, backupCount=5,
                                                   encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s", handlers=[handler, logging.StreamHandler()])
    import uvicorn
    from hrintel.server import create
    app = create(cfg, ROOT)
    print(f"\n  HRIntel{' (sample data)' if a.demo else ''}: {url}\n  Keep this window open. Close it, or press Ctrl+C, to stop HRIntel.\n", flush=True)
    if not a.no_browser:
        threading.Timer(1.5, webbrowser.open, [url]).start()
    from hrintel import tls
    tc = tls.config(cfg, ROOT)
    if tc["enabled"] and not tls.ready(tc):
        print(f"  HTTPS is switched on, but {tc['cert_file']} / {tc['key_file']} are missing. Serving HTTP only.", flush=True)
    if a.demo or not tls.ready(tc):
        uvicorn.run(app, host=host, port=port, log_config=None, access_log=False)
        return 0
    # HTTP and HTTPS on one app; the background work (lifespan) runs once, with HTTP
    import asyncio
    http = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_config=None, access_log=False))
    https = uvicorn.Server(uvicorn.Config(app, host=host, port=int(tc["https_port"]), log_config=None, access_log=False, lifespan="off",
                                          ssl_certfile=tc["cert_file"], ssl_keyfile=tc["key_file"]))
    print(f"  HTTPS: port {tc['https_port']}" + (f", {tls.health(tc)['public_url']}" if tc.get("public_host") else ""), flush=True)

    async def both():
        await asyncio.gather(http.serve(), https.serve())
    asyncio.run(both())
    return 0


if __name__ == "__main__":
    sys.exit(main())
