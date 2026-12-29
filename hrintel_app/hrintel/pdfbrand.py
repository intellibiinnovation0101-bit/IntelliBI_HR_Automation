"""
The IntelliBI letterhead: one premium look for every document HRIntel produces (letters, offer letters, salary slips, statements).

Drawn in code with fpdf2 (no new dependency, no bitmap logo): header band with the vector logo and contact details, a brand
colour line, a faint watermark mark, a navy footer with the registered address, CIN and GST. Fira Sans and Poppins Bold are bundled
in hrintel_app/assets/fonts. render() raises when a font is missing; letters.pdf() then uses the plain layout, so a file that
cannot be drawn never stops a document from being downloaded.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FONTS = ASSETS / "fonts"
NAVY, DEEP, BLUE, SKY, CYAN, PURPLE, ORANGE = (7, 35, 74), (10, 58, 122), (3, 95, 255), (74, 145, 227), (4, 196, 209), (122, 116, 246), (244, 94, 30)
INK, MUTED, BAND, ZEBRA, LINE = (20, 30, 50), (91, 107, 134), (244, 246, 250), (246, 248, 252), (214, 221, 233)
L_BLUE, L_CYAN, L_PURPLE, L_NAVY, L_BI = (0, 96, 252), (4, 196, 209), (122, 116, 246), (6, 34, 73), (42, 143, 230)

DEFAULT = dict(name="IntelliBI Innovations Technologies Pvt. Ltd.", address="Sagar Communications, Dange Chowk, Wakad, Pune, Maharashtra, India",
               phone="7498756891", email="info@intellibiinnovations.com", website="intellibiinnovations.com", cin="U62099PN2023PTC223075", gst="27AAHCI2574D1ZM",
               signature_image="", signatory_title="Authorized Signatory")
_FILES = {"": "FiraSans-Regular.ttf", "B": "FiraSans-Bold.ttf", "I": "FiraSans-Italic.ttf"}
_EXTRA = {"med": "FiraSans-Medium.ttf", "semi": "FiraSans-SemiBold.ttf"}


def _fnt(pdf, weight: str, size: float) -> None:
    """Fira Sans in a weight: '' regular, 'I', 'B', 'med' medium, 'semi' semibold."""
    if weight in ("med", "semi"):
        pdf.set_font("Fira" + weight, "", size)
    else:
        pdf.set_font("Fira", weight, size)


def profile(cfg: dict | None) -> dict:
    """The active letterhead profile: the built-in details, changed by `letterhead:` in config."""
    p = dict(DEFAULT)
    for k, v in ((cfg or {}).get("letterhead") or {}).items():
        if k in p and v is not None:
            p[k] = str(v)
    return p


def assets_ok() -> bool:
    return all((FONTS / f).exists() for f in [*_FILES.values(), *_EXTRA.values(), "Poppins-Bold.ttf"])


# ── the logo: ring + leaf mark and the wordmark, in master coordinates of 466 x 86 ─────────────────────────────
LOGO_W, LOGO_H = 466.0, 86.0
CX, CY, R, r = 18.6, 44.4, 44.4, 23.4


def _bez(p0, p1, p2, p3, n=18):
    return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
             (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]) for t in [i / n for i in range(1, n + 1)]]


def _leaf_points():
    pts = [(0, 41)]
    pts += _bez((0, 41), (0, 37.5), (3, 35), (8, 35)) + [(16, 35)] + _bez((16, 35), (19, 35), (21.5, 36.5), (23.5, 38.5)) + [(26, 41)]
    pts += _bez((26, 41), (29.5, 44.5), (30.5, 47.5), (30.5, 52)) + [(30.5, 61.5), (8, 84)] + _bez((8, 84), (6.5, 85.5), (5, 86), (3.5, 86)) + [(0, 86)]
    return pts


def _halfplane(poly, keep):
    """Sutherland-Hodgman against one half plane; keep(p) -> signed value, >= 0 is kept."""
    out = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        fa, fb = keep(a), keep(b)
        if fa >= 0:
            out.append(a)
        if (fa >= 0) != (fb >= 0):
            t = fa / (fa - fb)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def _ring_parts():
    a0, ai, n = math.acos(-CX / R), math.acos(-CX / r), 60
    outer = lambda a: (CX + R * math.cos(a), CY - R * math.sin(a))
    inner = lambda a: (CX + r * math.cos(a), CY - r * math.sin(a))
    q, cap, yend = math.pi / 4, (R - r) / 2, 70.0
    xo = CX + R
    blue = [outer(a0 + (q - a0) * i / n) for i in range(n + 1)] + [inner(q + (ai - q) * i / n) for i in range(n + 1)]
    tail = [(xo - cap + cap * math.cos(math.pi * i / 36), yend - cap + cap * math.sin(math.pi * i / 36)) for i in range(37)]
    cyan = [outer(q * (1 - i / n)) for i in range(n + 1)] + [(xo, yend - cap)] + tail + [(CX + r, CY)] + [inner(q * i / n) for i in range(n + 1)]
    return blue, cyan


def draw_mark(pdf, x: float, y: float, width: float, mono=None) -> None:
    """The mark alone, `width` mm wide (the logo master is 466 px wide, so the mark is 87 px = width of the full logo * 87/466)."""
    s = width / LOGO_W
    P = lambda pts: [(x + a * s, y + b * s) for a, b in pts]
    blue, cyan = _ring_parts()
    leaf = _leaf_points()
    cy_leaf = _halfplane(leaf, lambda p: 63.5 - (p[0] + p[1]))
    pu_leaf = _halfplane(leaf, lambda p: (p[0] + p[1]) - 63.5)
    for pts, col in ((blue, L_BLUE), (cyan, L_CYAN), (cy_leaf, L_CYAN), (pu_leaf, L_PURPLE)):
        pdf.set_fill_color(*(mono or col))
        pdf.polygon(P(pts), style="F")


def draw_logo(pdf, x: float, y: float, width: float, bg=(255, 255, 255)) -> None:
    """Mark + wordmark, top-left at (x, y), `width` mm wide (height = width * 86 / 466)."""
    s = width / LOGO_W
    draw_mark(pdf, x, y, width)
    thin = 2.2 * s
    fs = (72.0 * s + 2 * thin) / 0.705 / 0.352778        # points: cap height 72 px of the master, plus what the thinning stroke removes
    pdf.set_font("Poppins", "B", fs)
    lsb, rsb = 62 / 1000 * fs * 0.352778 + thin, (295 - 233) / 1000 * fs * 0.352778 + thin
    w1, w2 = pdf.get_string_width("Intelli"), pdf.get_string_width("BI")
    adj = ((465.0 - 94.0) * s - (w1 + w2 - lsb - rsb)) / 8.0
    base, x0 = y + 85.0 * s + thin, x + 94.0 * s - lsb
    pdf.set_draw_color(*bg)
    pdf.set_line_width(2 * thin)
    with pdf.local_context(text_mode="FILL_STROKE"):
        pdf.set_char_spacing(adj * pdf.k)
        pdf.set_text_color(*L_NAVY)
        pdf.text(x0, base, "Intelli")
        pdf.set_text_color(*L_BI)
        pdf.text(x0 + w1 + 7 * adj, base, "BI")
        pdf.set_char_spacing(0)


# ── the page ────────────────────────────────────────────────────────────────────────────────────────────────────
def _strips(pdf, x, y, w, h, stops=(BLUE, CYAN, PURPLE), n=90):
    for i in range(n):
        t = i / (n - 1) * (len(stops) - 1)
        k = min(int(t), len(stops) - 2)
        f = t - k
        c = tuple(round(stops[k][j] + (stops[k + 1][j] - stops[k][j]) * f) for j in range(3))
        pdf.set_fill_color(*c)
        pdf.rect(x + w * i / n, y, w / n + 0.4, h, style="F")


def render(prof: dict, body: list, footer: str = "", title: str = "", statement: bool = False) -> bytes:
    from fpdf import FPDF
    if not assets_ok():
        raise FileNotFoundError("letterhead fonts are not installed")

    class Doc(FPDF):
        def header(self):
            self.set_fill_color(*BAND)
            self.rect(0, 0, 210, 30, style="F")
            self.set_fill_color(*NAVY)
            self.rect(0, 0, 6, 30, style="F")
            draw_logo(self, 16, 9.5, 56, bg=BAND)
            ys = 9.2
            for lab, val in (("PHONE", prof["phone"]), ("EMAIL", prof["email"]), ("WEB", prof["website"])):
                if val:
                    _fnt(self, "", 5.8)
                    self.set_text_color(*MUTED)
                    self.text(146, ys + 1.6, lab)
                    _fnt(self, "med", 8)
                    self.set_text_color(*NAVY)
                    self.text(158, ys + 1.9, val)
                    ys += 5.6
            _strips(self, 0, 30, 210, 0.9)
            with self.local_context(fill_opacity=0.045):
                draw_mark(self, 58, 103, 509)
            self.set_y(38)

        def footer(self):
            _strips(self, 0, 281.4, 210, 0.7)
            self.set_fill_color(*NAVY)
            self.rect(0, 282.1, 210, 14.9, style="F")
            self.set_text_color(255, 255, 255)
            _fnt(self, "", 7.2)
            self.set_xy(10, 284.2)
            self.cell(190, 3.6, prof["address"], align="C")
            ids = "   ·   ".join(filter(None, (f"CIN {prof['cin']}" if prof["cin"] else "", f"GST {prof['gst']}" if prof["gst"] else "")))
            if ids:
                _fnt(self, "", 6.6)
                self.set_text_color(176, 196, 226)
                self.set_xy(10, 288.4)
                self.cell(190, 3.4, ids, align="C")
            _fnt(self, "", 6.8)
            self.set_text_color(*MUTED)
            self.set_xy(20, 276.4)
            self.cell(120, 3.6, footer)
            self.set_xy(140, 276.4)
            self.cell(50, 3.6, f"Page {self.page_no()} of {{nb}}", align="R")

    d = Doc(format="A4")
    for sty, f in _FILES.items():
        d.add_font("Fira", sty, str(FONTS / f))
    for sty, f in _EXTRA.items():
        d.add_font("Fira" + sty, "", str(FONTS / f))
    d.add_font("Poppins", "B", str(FONTS / "Poppins-Bold.ttf"))
    d.set_margins(20, 38, 20)
    d.set_auto_page_break(True, 25)
    d.set_title(title or "IntelliBI document")
    d.set_author(prof["name"])
    d.alias_nb_pages()
    d.add_page()
    if "DRAFT" in footer:
        _draft(d)
    W = 170
    sig = False
    for i, b in enumerate(body):
        d.set_text_color(*INK)
        k = b["k"]
        if k == "h":
            t = b["t"]
            if statement and i == 0:
                _title(d, t, prof)
            elif t.startswith("Net Payable"):
                _net(d, t)
            else:
                d.ln(1.5)
                d.set_fill_color(*BLUE)
                d.rect(20, d.get_y() + 0.6, 1.1, 4.6, style="F")
                d.set_x(23.5)
                _fnt(d, "semi", 11)
                d.set_text_color(*NAVY)
                d.multi_cell(W - 3.5, 6, t, new_x="LMARGIN", new_y="NEXT")
                d.ln(0.8)
        elif k == "p":
            sig = _para(d, b["t"], prof, sig)
        else:
            _table(d, b)
    return bytes(d.output())


def _draft(d):
    with d.local_context(fill_opacity=0.07):
        _fnt(d, "B", 70)
        d.set_text_color(*ORANGE)
        with d.rotation(40, 105, 150):
            d.text(48, 160, "DRAFT")
    d.set_text_color(*INK)


def _title(d, text, prof):
    _fnt(d, "B", 17)
    d.set_text_color(*NAVY)
    d.multi_cell(170, 8.2, text, new_x="LMARGIN", new_y="NEXT")
    d.set_fill_color(*ORANGE)
    d.rect(20, d.get_y() + 0.8, 14, 0.9, style="F")
    d.ln(5)


def _net(d, text):
    if d.get_y() > 255:
        d.add_page()
    d.ln(2)
    y = d.get_y()
    d.set_fill_color(*NAVY)
    d.rect(20, y, 170, 12, style="F", round_corners=False)
    d.set_fill_color(*ORANGE)
    d.rect(20, y, 2.2, 12, style="F")
    lab, _, val = text.partition(":")
    d.set_text_color(190, 207, 235)
    _fnt(d, "med", 8.5)
    d.text(26, y + 7.4, lab.upper())
    d.set_text_color(255, 255, 255)
    _fnt(d, "B", 13)
    d.text(188 - d.get_string_width(val.strip()), y + 8, val.strip())
    d.set_y(y + 16)
    d.set_text_color(*INK)


_SUBJECT = re.compile(r"^Subject:\s*(.+)$", re.S)


def _para(d, text, prof, sig) -> bool:
    lines = text.split("\n")
    first = lines[0].strip()
    if sig:                                        # the lines under "For <company>,": name, role, signatory
        _signature(d, lines, prof)
        return False
    if first.startswith("Date:") and len(lines) == 1:
        _fnt(d, "", 9.5)
        d.set_text_color(*MUTED)
        d.cell(0, 5, first, align="R", new_x="LMARGIN", new_y="NEXT")
        d.ln(3)
        return False
    m = _SUBJECT.match(text.strip())
    if m:
        if d.get_y() > 250:
            d.add_page()
        _fnt(d, "semi", 10.5)
        h = d.multi_cell(170 - 8, 5.6, m.group(1).strip(), dry_run=True, output="HEIGHT") + 5
        y = d.get_y()
        d.set_fill_color(236, 243, 255)
        d.rect(20, y, 170, h, style="F")
        d.set_fill_color(*BLUE)
        d.rect(20, y, 1.6, h, style="F")
        d.set_xy(25, y + 2.5)
        d.set_text_color(*NAVY)
        d.multi_cell(160, 5.6, m.group(1).strip(), new_x="LMARGIN", new_y="NEXT")
        d.set_y(y + h + 4)
        return False
    if first in ("CONFIDENTIAL", "TO WHOM IT MAY CONCERN"):
        _fnt(d, "B", 10.5 if first[0] == "T" else 8.5)
        d.set_text_color(*(NAVY if first[0] == "T" else ORANGE))
        d.cell(0, 6, first, align="C" if first[0] == "T" else "L", new_x="LMARGIN", new_y="NEXT")
        d.ln(2)
        return False
    if first.startswith("For ") and first.endswith(",") and len(lines) == 1:
        if d.get_y() > 232:
            d.add_page()
        d.ln(3)
        _fnt(d, "", 10)
        d.cell(0, 5.4, first, new_x="LMARGIN", new_y="NEXT")
        return True
    _fnt(d, "", 10)
    d.multi_cell(0, 5.5, text, new_x="LMARGIN", new_y="NEXT", align="L")
    d.ln(2.6)
    return False


def _signature(d, lines, prof):
    y = d.get_y()
    img = prof.get("signature_image") or ""
    p = Path(img) if img else None
    if p and p.exists():
        try:
            d.image(str(p), x=20, y=y + 1, h=14)
        except Exception:                                               # an unreadable image leaves the space for a hand signature
            pass
    d.set_y(y + 17)
    d.set_draw_color(*LINE)
    d.set_line_width(0.3)
    d.line(20, d.get_y(), 78, d.get_y())
    d.ln(1.6)
    _fnt(d, "B", 10)
    d.set_text_color(*NAVY)
    d.cell(0, 5.2, lines[0], new_x="LMARGIN", new_y="NEXT")
    _fnt(d, "", 9)
    d.set_text_color(*MUTED)
    for ln in lines[1:]:
        d.cell(0, 4.6, ln, new_x="LMARGIN", new_y="NEXT")
    d.ln(4)
    d.set_text_color(*INK)


def _table(d, b):
    rows = ([b["head"]] if b.get("head") else []) + b["rows"]
    n = max(len(r) for r in rows)
    num, wts = set(b.get("num", [])), list(b.get("w") or [1] * n)
    wts += [1] * (n - len(wts))
    tot = sum(wts)
    ws = [170 * w / tot for w in wts]
    card = not b.get("head") and n in (2, 4)                                 # label / value pairs (employee details)
    if d.get_y() + 12 > 258:
        d.add_page()
    d.ln(1)
    for ri, r in enumerate(rows):
        cells = [str(c) for c in list(r) + [""] * (n - len(r))]
        head = bool(b.get("head")) and ri == 0
        tail = not head and not card and cells[0].split(" ")[0] in ("Total", "Gross", "Final", "Net")
        _fnt(d, "semi" if head or tail else "", 8.6)
        h = max(d.multi_cell(ws[c] - 3.2, 4.6, cells[c], dry_run=True, output="HEIGHT") for c in range(n)) + 3.2
        if d.get_y() + h > 262:
            d.add_page()
        y, x = d.get_y(), 20
        if head:
            d.set_fill_color(*NAVY)
            d.rect(20, y, 170, h, style="F")
        elif tail:
            d.set_fill_color(231, 240, 255)
            d.rect(20, y, 170, h, style="F")
        elif card:
            d.set_fill_color(*ZEBRA)
            d.rect(20, y, 170, h, style="F")
        elif ri % 2 == 0:
            d.set_fill_color(*ZEBRA)
            d.rect(20, y, 170, h, style="F")
        for c in range(n):
            if head:
                d.set_text_color(255, 255, 255)
                _fnt(d, "semi", 8.4)
            elif card:
                d.set_text_color(*(MUTED if c % 2 == 0 else NAVY))
                _fnt(d, "" if c % 2 == 0 else "med", 8.6)
            else:
                d.set_text_color(*(NAVY if tail else INK))
                _fnt(d, "semi" if tail else "", 8.6)
            d.set_xy(x + 1.6, y + 1.6)
            d.multi_cell(ws[c] - 3.2, 4.6, cells[c], align="R" if c in num else "L", new_x="RIGHT", new_y="TOP")
            x += ws[c]
        if not head:
            d.set_draw_color(*LINE)
            d.set_line_width(0.15)
            d.line(20, y + h, 190, y + h)
        d.set_y(y + h)
    d.set_text_color(*INK)
    d.ln(4)
