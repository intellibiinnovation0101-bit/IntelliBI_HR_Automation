"""
Help Centre (30-Dec-2026): the HRIntel user manual, served to the page by role.

The whole manual is ONE Markdown file, help_manual.md, next to this module. Nothing of it is written into the screens.
Every article names who may read it, in the words of access.py, and the SERVER leaves out the others: a person receives
only the articles their roles allow, so the page cannot show (or be made to show) a topic outside their access.

    # Category {#id}
    ## Article {#id}          <!-- for: DHF; can: pay|payPrep; not: D; route: pay-run; keywords: salary, lock -->
    ### Section

    for       screen letters as in the menu (D Director, H HR, F Finance, M manager, S Super Admin, E everyone); one is enough
    can       optional permissions of access.CAPS, separated by | ; one is enough
    not       optional letters; a person holding one of them does not get the article (the Director has no My Workspace)
    route     optional page the article describes; the page offers "Open This Page" when that page is in the person's menu
    keywords  optional extra words for the search

An article without `for`, or naming a permission that does not exist, is shown to nobody (and logged): a mistake in the
file can hide a topic, never open one. Supported text: paragraphs, **bold**, `code`, - and 1. lists, > notes,
[text](#article-id) links between topics. Everything is HTML-escaped first, so the file cannot inject markup.
The file is read again when it changes; a file that cannot be read keeps the last good copy. Read-only.
"""
from __future__ import annotations

import html
import logging
import re
import threading
from pathlib import Path

from .access import CAPS

log = logging.getLogger("hrintel.help")
FILE = Path(__file__).resolve().parent / "help_manual.md"
LETTERS = set("DHFMSE")
_lock = threading.Lock()
_kept: dict = {"stamp": None, "cats": []}
_TAG = re.compile(r"<!--(.*?)-->")
_ID = re.compile(r"\{#([a-z0-9-]+)\}")


def _inline(s: str) -> str:
    s = html.escape(s, quote=True)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return re.sub(r"\[([^\]]+)\]\(#([a-z0-9-]+)\)", r'<a href="#" data-act="hcOpen" data-arg="&quot;\2&quot;">\1</a>', s)


def _body(lines: list) -> str:
    out, para, kind = [], [], ""

    def close():
        nonlocal kind
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()
        if kind:
            out.append(f"</{kind}>")
            kind = ""

    for raw in lines:
        line = raw.strip()
        m = re.match(r"(-|\d+\.)\s+(.*)", line)
        if m:
            want = "ul" if m.group(1) == "-" else "ol"
            if para or kind != want:
                close()
                out.append(f"<{want}>")
                kind = want
            out.append("<li>" + _inline(m.group(2)) + "</li>")
        elif line.startswith("### "):
            close()
            out.append("<h4>" + _inline(line[4:]) + "</h4>")
        elif line.startswith("> "):
            close()
            out.append('<div class="hc-note">' + _inline(line[2:]) + "</div>")
        elif not line:
            close()
        else:
            if kind:
                close()
            para.append(line)
    close()
    return "".join(out)


def _head(line: str) -> tuple:
    """('Title', 'id', {tag: value}) of a heading line."""
    tags = {}
    for m in _TAG.finditer(line):
        for part in m.group(1).split(";"):
            k, _, v = part.partition(":")
            if k.strip():
                tags[k.strip().lower()] = v.strip()
    line = _TAG.sub("", line)
    i = _ID.search(line)
    return _ID.sub("", line).lstrip("#").strip(), (i.group(1) if i else ""), tags


def parse(text: str) -> list:
    cats, art, buf = [], None, []

    def flush():
        if art is not None:
            art["html"] = _body(buf)
        buf.clear()

    for line in text.splitlines():
        if line.startswith("# "):
            flush()
            art = None
            title, cid, _ = _head(line)
            cats.append({"id": cid or f"c{len(cats)}", "title": title, "articles": []})
        elif line.startswith("## ") and cats:
            flush()
            title, aid, tags = _head(line)
            caps = [c.strip() for c in tags.get("can", "").split("|") if c.strip()]
            letters = set(tags.get("for", "").upper()) & LETTERS
            ok = bool(letters) and all(c in CAPS for c in caps)
            if not ok:
                log.warning("Help article %r is shown to nobody: it needs a valid 'for' and known permissions.", title)
            art = {"id": aid or f"a{sum(len(c['articles']) for c in cats)}", "title": title, "html": "", "ok": ok,
                   "for": letters, "can": caps, "not": set(tags.get("not", "").upper()) & LETTERS,
                   "route": tags.get("route", ""), "kw": tags.get("keywords", "")}
            cats[-1]["articles"].append(art)
        elif art is not None:
            buf.append(line)
    flush()
    return cats


def manual() -> list:
    with _lock:
        try:
            stamp = FILE.stat().st_mtime_ns
            if stamp != _kept["stamp"]:
                _kept.update(stamp=stamp, cats=parse(FILE.read_text(encoding="utf-8")))
        except OSError as e:                                   # keep the last good copy
            log.warning("The Help Centre manual could not be read: %s", e)
        return _kept["cats"]


def allowed(a: dict, letters: str, can: dict) -> bool:
    """The article's own rule against one person's screen letters and permissions (access.Ctx)."""
    mine = set(letters) | {"E"}
    return bool(a["ok"] and a["for"] & mine and not (a["not"] & mine) and (not a["can"] or any(can.get(c) for c in a["can"])))


def for_ctx(x) -> dict:
    """The manual as this person may read it: categories that still hold at least one article."""
    cats = []
    for c in manual():
        arts = [{"id": a["id"], "title": a["title"], "html": a["html"], "route": a["route"], "kw": a["kw"]}
                for a in c["articles"] if allowed(a, x.letters, x.can)]
        if arts:
            cats.append({"id": c["id"], "title": c["title"], "articles": arts})
    return {"cats": cats}
