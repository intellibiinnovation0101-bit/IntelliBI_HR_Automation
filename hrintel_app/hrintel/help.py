"""
The Help Centre: the user manual of HRIntel, the same design as in SalesIntel and OperationsIntel (each application
keeps its own copy of the engine).

The whole manual is one Markdown file, hrintel_app/help/user_manual.md, with its pictures in hrintel_app/help/img/. The
page asks /api/help for it when the Help Centre is first opened and searches it in the browser. How to write it is
described at the top of that file. Everything is HTML-escaped before the few inline patterns are applied, so the file
can never inject markup. It is read again when it changes; a broken file keeps the last good copy.
"""
from __future__ import annotations

import html
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

log = logging.getLogger("hrintel.help")
FOLDER = Path(__file__).resolve().parents[1] / "help"
IMG_DIR = "img"
IMG_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}
# who an article is for: a badge, never a permission. "all" is every employee.
ROLE_LABELS = {"all": "Everyone", "manager": "Reporting Manager", "hr": "HR", "finance": "Finance", "director": "Director", "admin": "Super Admin"}
ROLES = tuple(ROLE_LABELS)
ICONS = {"rocket", "home", "task", "bell", "faq", "help", "book", "chart", "calendar", "wallet", "perf", "people", "clock", "leaf", "hire", "door", "doc", "gear", "shield"}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_HEAD = re.compile(r"^(#{1,3})\s+(.+?)\s*(?:\{#([a-z0-9][a-z0-9-]*)\})?\s*$")
_META = re.compile(r"^<!--\s*(.*?)\s*-->\s*$")
_LIST = re.compile(r"^(\s*)(?:([-*])|(\d+)[.)])\s+(.*)$")
_IMG = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*$")
_IMG_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")

_cache: dict = {"key": None, "manual": None}


# ── inline formatting ───────────────────────────────────────────────────────
def _inline(text: str, ids: set, warn: List[str]) -> str:
    """Escape, then apply `code`, [links](#id / http), **bold**. \\* is a literal star."""
    codes: List[str] = []

    def keep_code(m):
        codes.append("<code>" + html.escape(m.group(1), quote=False) + "</code>")
        return f"\x00{len(codes) - 1}\x00"

    t = re.sub(r"`([^`]+)`", keep_code, text)
    t = t.replace("\\*", "\x01")
    t = html.escape(t, quote=False)

    def link(m):
        label, target = m.group(1), html.unescape(m.group(2)).strip()
        if target.startswith("#"):
            tid = target[1:]
            if tid not in ids:
                warn.append(f"link to unknown topic #{tid}")
                return label
            return f'<a href="#{tid}" data-hl="{tid}">{label}</a>'
        if re.match(r"^https?://", target):
            safe = html.escape(target, quote=True)
            return f'<a href="{safe}" target="_blank" rel="noopener noreferrer">{label}</a>'
        return label

    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = t.replace("\x01", "*")
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], t)


def _plain(text: str) -> str:
    """Search text of a Markdown line: no markup, links reduced to their label (a table's |---| line is dropped)."""
    if re.match(r"^\s*\|?[\s:|-]+\|?\s*$", text) and "-" in text:
        return ""
    t = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = t.replace("\\*", "*").replace("**", "").replace("`", "")
    t = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", t)
    t = t.replace("|", " ").lstrip("> ")
    return " ".join(t.split())


# ── block rendering ─────────────────────────────────────────────────────────
def _render_list(items: List[Tuple[int, bool, str]], ids, warn) -> str:
    """items = (indent, ordered, text) in order -> nested <ul>/<ol>."""
    out: List[str] = []
    stack: List[Tuple[int, str]] = []            # (indent, tag)
    for indent, ordered, text in items:
        tag = "ol" if ordered else "ul"
        while stack and indent < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and indent == stack[-1][0]:
            if stack[-1][1] != tag:
                out.append(f"</li></{stack.pop()[1]}>")
                out.append(f'<{tag} class="hc-{tag}">')
                stack.append((indent, tag))
            else:
                out.append("</li>")
        elif not stack or indent > stack[-1][0]:
            out.append(f'<{tag} class="hc-{tag}">')
            stack.append((indent, tag))
        out.append("<li>" + _inline(text, ids, warn))
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def _render_table(rows: List[str], ids, warn) -> str:
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    if len(cells) >= 2 and all(re.match(r"^:?-{2,}:?$", c or "--") for c in cells[1]):
        head, body = cells[0], cells[2:]
    else:
        head, body = None, cells
    h = ""
    if head:
        h = "<thead><tr>" + "".join(f"<th>{_inline(c, ids, warn)}</th>" for c in head) + "</tr></thead>"
    b = "".join("<tr>" + "".join(f"<td>{_inline(c, ids, warn)}</td>" for c in r) + "</tr>" for r in body)
    return f'<div class="hc-tw"><table class="hc-t">{h}<tbody>{b}</tbody></table></div>'


def _render_blocks(lines: List[str], ids, warn, images: set) -> str:
    out: List[str] = []
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        m = _IMG.match(ln.strip())
        if m:
            cap, src = m.group(1), m.group(2)
            name = src[len(IMG_DIR) + 1:] if src.startswith(IMG_DIR + "/") else ""
            if name and name in images:
                c = html.escape(cap)
                out.append(f'<figure class="hc-fig"><img src="/help/img/{html.escape(name)}" alt="{c}" loading="lazy" '
                           f'decoding="async"><figcaption>{c}</figcaption></figure>')
            elif name:
                warn.append(f"screenshot img/{name} not found (left out)")
            i += 1
            continue
        if ln.lstrip().startswith("|"):
            rows = []
            while i < n and lines[i].lstrip().startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append(_render_table(rows, ids, warn))
            continue
        if ln.lstrip().startswith(">"):
            q = []
            while i < n and lines[i].lstrip().startswith(">"):
                q.append(lines[i].lstrip()[1:].strip())
                i += 1
            txt = " ".join(x for x in q if x)
            km = re.match(r"^\*\*(Tip|Note|Important|Warning):\*\*\s*", txt)
            kind = km.group(1).lower() if km else "note"
            out.append(f'<div class="hc-call hc-{kind}">{_inline(txt, ids, warn)}</div>')
            continue
        if _LIST.match(ln):
            items: List[Tuple[int, bool, str]] = []
            while i < n and lines[i].strip():
                lm = _LIST.match(lines[i])
                if lm:
                    items.append((len(lm.group(1).expandtabs(2)), bool(lm.group(3)), lm.group(4)))
                elif items and lines[i].startswith(" "):           # continuation of the item above
                    ind, o, t = items[-1]
                    items[-1] = (ind, o, t + " " + lines[i].strip())
                else:
                    break
                i += 1
            out.append(_render_list(items, ids, warn))
            continue
        para = []
        while i < n and lines[i].strip() and not _LIST.match(lines[i]) and not lines[i].lstrip().startswith(("|", ">")) \
                and not _IMG.match(lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + _inline(" ".join(para), ids, warn) + "</p>")
    return "".join(out)


def _meta(line: str) -> Dict[str, str]:
    out = {}
    for part in line.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "topic"


# ── parsing ─────────────────────────────────────────────────────────────────
def parse_manual(text: str, images: Optional[set] = None) -> Tuple[Dict, List[str]]:
    """The manual as {title, edition, categories:[{id,title,icon,summary,articles:[{id,title,roles,role_labels,
    keywords,html,text,sections:[{id,title,text}]}]}]} plus a list of warnings (unknown links, missing images,
    duplicate ids). Pure function (the tests call it directly)."""
    images = images or set()
    warn: List[str] = []
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    front: Dict[str, str] = {}
    if lines and lines[0].strip() == "---":
        j = 1
        while j < len(lines) and lines[j].strip() != "---":
            if ":" in lines[j]:
                k, v = lines[j].split(":", 1)
                front[k.strip().lower()] = v.strip()
            j += 1
        lines = lines[j + 1:]
    # drop multi-line / free comments (the one-line settings comment under a heading is kept)
    clean: List[str] = []
    in_c = False
    for ln in lines:
        s = ln.strip()
        if in_c:
            if "-->" in s:
                in_c = False
            continue
        if s.startswith("<!--") and "-->" not in s:
            in_c = True
            continue
        clean.append(ln)

    # pass 1: headings and ids (links may point forward)
    heads = []
    used: set = set()
    for idx, ln in enumerate(clean):
        m = _HEAD.match(ln)
        if not m:
            continue
        lvl, title, hid = len(m.group(1)), m.group(2).strip(), m.group(3)
        hid = hid or _slug(title)
        base, k = hid, 2
        while hid in used:
            warn.append(f"duplicate id #{base}")
            hid, k = f"{base}-{k}", k + 1
        used.add(hid)
        heads.append((idx, lvl, title, hid))

    cats: List[Dict] = []
    for h_i, (idx, lvl, title, hid) in enumerate(heads):
        end = heads[h_i + 1][0] if h_i + 1 < len(heads) else len(clean)
        body = clean[idx + 1:end]
        meta = {}
        if body and _META.match(body[0].strip() or "x"):
            meta = _meta(_META.match(body[0].strip()).group(1))
            body = body[1:]
        if lvl == 1:
            icon = meta.get("icon", "book")
            cats.append({"id": hid, "title": title, "icon": icon if icon in ICONS else "book",
                         "summary": " ".join(_plain(x) for x in body if x.strip()), "articles": []})
        elif lvl == 2:
            if not cats:
                cats.append({"id": "general", "title": "General", "icon": "book", "summary": "", "articles": []})
            roles = [r.strip().lower() for r in re.split(r"[|,]", meta.get("roles", "all")) if r.strip()]
            roles = [r for r in roles if r in ROLES] or ["all"]
            kws = [k.strip() for k in meta.get("keywords", "").split(",") if k.strip()]
            new = meta.get("new", "").strip()        # "What's new" (YYYY-MM-DD)
            if new and not _DATE.match(new):
                warn.append(f"article #{hid}: new date {new!r} is not YYYY-MM-DD (ignored)")
                new = ""
            cats[-1]["articles"].append({"id": hid, "title": title, "roles": roles,
                                         "role_labels": [ROLE_LABELS[r] for r in roles], "keywords": kws,
                                         "new": new, "_body": body, "_sections": []})
        else:
            if not cats or not cats[-1]["articles"]:
                warn.append(f"section #{hid} outside an article (ignored)")
                continue
            cats[-1]["articles"][-1]["_sections"].append({"id": hid, "title": title, "_body": body})

    for c in cats:
        for a in c["articles"]:
            parts = [_render_blocks(a["_body"], used, warn, images)]
            texts = [_plain(x) for x in a["_body"] if x.strip()]
            secs = []
            for s in a["_sections"]:
                parts.append(f'<h3 class="hc-h3" id="hc-{s["id"]}" data-sec="{s["id"]}">{_inline(s["title"], used, warn)}'
                             f'</h3>' + _render_blocks(s["_body"], used, warn, images))
                st = " ".join(_plain(x) for x in s["_body"] if x.strip())
                texts.append(s["title"] + " " + st)
                secs.append({"id": s["id"], "title": s["title"], "text": st})
            a["html"] = "".join(parts)
            a["text"] = " ".join(texts)
            a["intro"] = " ".join(_plain(x) for x in a["_body"] if x.strip())
            a["sections"] = secs
            del a["_body"], a["_sections"]
    manual = {"title": front.get("title", "IntelliBI HRIntel – User Manual"),
              "edition": front.get("edition", ""), "categories": cats,
              "articles": sum(len(c["articles"]) for c in cats)}
    return manual, warn


def image(name: str) -> Optional[Tuple[Path, str]]:
    """(path, media type) of a picture of the manual. Only a plain file name, so nothing outside the folder."""
    p = FOLDER / IMG_DIR / name
    kind = IMG_EXT.get(p.suffix.lower())
    return (p, kind) if kind and _IMG_NAME.match(name) and p.is_file() else None


def load() -> Optional[Dict]:
    """The parsed manual, read again only when the file or its pictures change."""
    path = FOLDER / "user_manual.md"
    try:
        imgs = {f.name for f in (FOLDER / IMG_DIR).glob("*") if f.suffix.lower() in IMG_EXT}
        st = path.stat()
        key = (st.st_mtime_ns, st.st_size, tuple(sorted(imgs)))
        if _cache["key"] != key:
            manual, warn = parse_manual(path.read_text(encoding="utf-8"), imgs)
            for w in warn:
                log.warning("Help manual: %s", w)
            _cache.update(key=key, manual=manual)
    except (OSError, ValueError):
        log.exception("The help manual could not be read; the last good copy stays")
    return _cache["manual"]
