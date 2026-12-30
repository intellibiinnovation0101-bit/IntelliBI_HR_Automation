"""29-Dec-2026: appearance (Classic / Sand / Ocean / Forest / Indigo / Rose / Graphite / Dark / System). Classic Light must stay exactly as it was, so these
tests check the parts that make that true: one shared file, every colour name falling back to today's colour, nothing
in the theme file applying unless a theme is chosen, and the routes that serve and save it (off without the IntelliBI sign-in)."""
from __future__ import annotations

import colorsys
import glob
import os
import re
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hrintel_app")]

from hrintel import intellibi_theme as T  # noqa: E402
from hrintel import sso_client  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))                      # the IntelliBI Automation folder
ID_COPY = os.path.join(ROOT, "IntelliBI_Identity_Automation", "identity_app", "identity", "intellibi_theme.py")
WEB = os.path.join(HERE, "..", "hrintel_app", "web")
OLD_FALLBACKS = {("line", "d8e0ec"), ("line", "dfe5ee")}                                   # written like this before the colour names (the name is always defined)
CLASSIC = {"card": "ffffff", "bg": "f2f5fa", "tint": "eef4ff", "errbg": "fff1f6", "okbg": "e9f7f0", "amberbg": "fff6e0", "warnbg": "fff5ef",
           "blue": "035fff", "ink": "07234a", "mut": "5b6b86", "line": "dfe6f1"}


def sources():
    out = []
    for pat in ["*.css", "*.js", "*.html"]:
        for f in glob.glob(os.path.join(WEB, pat)):
            if os.path.basename(f) not in ("_logo.py", "_favicon.py"):
                out.append((f, open(f, encoding="utf-8", newline="").read()))
    return out


def full(h):
    h = h.lower().lstrip("#")
    return h if len(h) == 6 else "".join(c * 2 for c in h)


def lightness(h):
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return colorsys.rgb_to_hls(r, g, b)[1]


def test_the_theme_file_is_identical_in_every_application_and_the_identity_service():
    mine = open(T.__file__, "rb").read().replace(b"\r\n", b"\n")
    for other in (ID_COPY,
                  os.path.join(ROOT, "IntelliBI_Sales_Automation", "counsellor_app", "app", "intellibi_theme.py"),
                  os.path.join(ROOT, "IntelliBI_Operations_Automation", "operations_app", "app", "intellibi_theme.py"),
                  os.path.join(ROOT, "IntelliBI_HR_Automation", "hrintel_app", "hrintel", "intellibi_theme.py")):
        if os.path.exists(other):
            assert open(other, "rb").read().replace(b"\r\n", b"\n") == mine, f"differs from {other}"


def test_classic_light_is_untouched_every_theme_rule_waits_for_a_chosen_theme():
    for sel in re.findall(r"(?m)^([^{]+)\{", T.css()):
        assert sel.startswith("html[data-theme=") or sel.startswith(".ibi-ap"), sel
    assert T.THEMES == ("classic", "sand", "ocean", "forest", "indigo", "rose", "graphite", "dark", "system")


def test_every_colour_name_falls_back_to_the_colour_it_replaced():
    n = 0
    for f, s in sources():
        for m in re.finditer(r"var\(--k([bfl])-([0-9a-f]{6}),\s*(#[0-9a-fA-F]{3,6})\)", s):
            assert full(m.group(3)) == m.group(2), (os.path.basename(f), m.group(0))
            n += 1
        for m in re.finditer(r"var\(--(card|bg|tint|errbg|okbg|amberbg|warnbg|blue|ink|mut|line),\s*(#[0-9a-fA-F]{3,6})\)", s):
            if (m.group(1), full(m.group(2))) not in OLD_FALLBACKS:
                assert full(m.group(2)) == CLASSIC[m.group(1)], (os.path.basename(f), m.group(0))
    assert n > 40


def test_every_pale_background_and_dark_text_colour_in_the_pages_has_a_dark_value():
    css = T.css()
    dark = css[css.index("html[data-theme=dark]{"):].split("}")[0]
    for f, s in sources():
        for m in re.finditer(r"var\(--k([bfl])-([0-9a-f]{6}),", s):
            kind, h = m.group(1), m.group(2)
            need = (kind == "b" and lightness(h) >= 0.55) or (kind == "f" and lightness(h) < 0.6) or (kind == "l" and lightness(h) >= 0.6)
            assert not need or f"--k{kind}-{h}:" in dark, f"--k{kind}-{h} ({os.path.basename(f)}) has no Premium Dark value: run the colour-name generator again"


def test_the_pages_never_define_the_theme_colour_names_themselves():
    for f, s in sources():
        assert not re.search(r"--k[bfl]-[0-9a-f]{6}\s*:", s), os.path.basename(f)


def client():
    cfg = sso_client.SSOConfig()
    app = FastAPI()
    app.include_router(T.assets_router())
    app.include_router(sso_client.SSOClient(cfg).router(issue_local=lambda *a: True, clear_local=lambda r: None))
    return TestClient(app)


def test_the_theme_css_and_script_are_served_with_an_etag_and_a_304():
    c = client()
    for path, media in (("/ibi/theme.css", "text/css"), ("/ibi/theme.js", "javascript")):
        r = c.get(path)
        assert r.status_code == 200 and media in r.headers["content-type"] and r.headers["etag"]
        assert c.get(path, headers={"If-None-Match": r.headers["etag"]}).status_code == 304
    assert c.get("/ibi/theme.css").text == T.css()


def test_without_the_intellibi_sign_in_the_choice_stays_in_the_browser():
    c = client()
    assert c.get("/sso/theme").json() == {"enabled": False}
    r = c.post("/sso/theme", json={"theme": "dark"}, headers={"X-IBI": "1"})
    assert r.json()["ok"] is False


def test_the_page_loads_the_theme_in_its_head():
    pages = [s for f, s in sources() if "/ibi/theme.css" in s and "/ibi/theme.js" in s]
    assert len(pages) == 1
    head = pages[0].split("</head>")[0]
    assert T.HEAD_TAGS in head


def test_theme_and_set_theme_ask_the_identity_service_and_remember_the_answer():
    calls = []

    def post(path, body):
        calls.append((path, dict(body)))
        return {"ok": True, "theme": "dark"} if body["op"] == "get" else {"ok": True, "theme": body["theme"]}
    cl = sso_client.SSOClient(sso_client.SSOConfig(), post=post)
    assert cl.theme("s1") == "dark" and cl.theme("s1") == "dark" and len(calls) == 1          # cached for 15 s
    assert cl.set_theme("s1", "sand") is True and cl.theme("s1") == "sand" and len(calls) == 2
    assert calls[1][0] == "/api/theme" and calls[1][1]["op"] == "set" and calls[1][1]["sid"] == "s1"
    down = sso_client.SSOClient(sso_client.SSOConfig(), post=lambda p, b: None)
    assert down.theme("s2") == "" and down.set_theme("s2", "dark") is False                  # unreachable: Classic, never an error
