"""HRIntel Help Centre: the manual is well formed, covers every page of the menu, names only what the screens show, and needs a login."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app"), str(ROOT / "tests")]

from hrintel import help as helpmod  # noqa: E402
from test_hrintel import _clock, srv, w  # noqa: E402,F401  (fixtures)

WEB = ROOT / "hrintel_app" / "web"
TEXT = (helpmod.FOLDER / "user_manual.md").read_text(encoding="utf-8")
BODY = re.sub(r"<!--.*?-->", "", TEXT, flags=re.S)


@pytest.fixture(scope="module")
def manual():
    images = {p.name for p in (helpmod.FOLDER / "img").glob("*")} if (helpmod.FOLDER / "img").is_dir() else set()
    data, warnings = helpmod.parse_manual(TEXT, images)
    assert warnings == []                                       # unknown role, broken link, double id, missing picture
    return data


def test_every_menu_page_is_explained(manual):
    ui = "\n".join(p.read_text(encoding="utf-8") for p in WEB.glob("*.js"))
    nav = ui[ui.index("const NAV"):]
    nav = nav[:nav.index("\n];") if "\n];" in nav else 9000]
    pages = re.findall(r"\['[\w-]+',\s*'([^']+)',\s*'[A-Z]+'", nav)
    assert len(pages) > 40
    assert [p for p in pages if p not in BODY] == []


def test_paths_name_real_screens(manual):
    """Each "Menu > Page" in bold uses titles that exist in the application."""
    ui = "\n".join(p.read_text(encoding="utf-8") for p in WEB.glob("*.js") if not p.name.startswith("help"))
    bold = re.findall(r"\*\*(.+?)\*\*", BODY.replace("\n", " "))
    parts = {p for b in bold if " › " in b for p in b.split(" › ")}
    assert parts and [p for p in sorted(parts) if p not in ui] == []


def test_every_role_finds_its_topics():
    roles = {r.strip() for m in re.findall(r"<!-- roles: ([^;|]+);", TEXT) for r in m.split(",")}
    assert roles == set(helpmod.ROLE_LABELS)


def test_nothing_unreleased_is_described():
    assert not re.search(r"\b(concession|compensatory|asset management|helpdesk)", BODY, re.I)


def test_help_needs_a_login(srv):  # noqa: F811
    out, emp = srv(), srv("emp")
    assert out.get("/api/help").status_code == 401
    assert out.get("/help").status_code == 200                  # the empty page; its content comes from /api/help
    d = emp.get("/api/help").json()
    assert d["categories"] and d["letters"] == "E"
    for name in ("../user_manual.md", "none.webp", "user_manual.md"):
        assert emp.get("/help/img/" + name).status_code in (404, 400)
    for p in (helpmod.FOLDER / "img").glob("*.webp"):
        assert out.get("/help/img/" + p.name).status_code == 401
        assert emp.get("/help/img/" + p.name).headers["content-type"] == "image/webp"
