"""
Documents issued before HRIntel (offer letters, salary slips, Form 16 ...), brought in by the Director or HR Head.

Steps: files (PDF, or a ZIP of PDFs, optionally an index sheet) are read into a batch -> HRIntel proposes the employee, the document
type and the issue date from the file name and the PDF text -> a person reviews and corrects every line -> the documents are created.
An imported file is kept byte for byte (encrypted, like every stored file); its SHA-256 is recorded. A document with the same
employee, type and issue date is never created twice. Nothing is created before the review step is confirmed.
A PDF holding the papers of several employees (a payroll report) is split by page when the pages name different employees.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import re
import zipfile
from pathlib import PurePosixPath

from sqlalchemy import delete, func, insert, select, update

from . import clock, letters
from .access import Ctx, Forbidden, Refuse
from .documents import STATEMENTS, month_name
from .schema import document, employee, import_batch, import_item, stored_file
from .service import audit, date, next_id, one

TYPES = ("Offer Letter", "Appointment Letter", "Confirmation Letter", "Probation Extension Letter", "Hike Letter", "Promotion Letter", "Experience Letter", "Relieving Letter",
         "Warning Letter", "PIP Letter", "Salary Slip", "Incentive Statement", "Full & Final Statement", "Annual Salary Statement", "Reimbursement Statement", "Form 16", "Other Document")
RESTRICTED = ("Warning Letter", "PIP Letter")
PAY = ("Offer Letter", "Appointment Letter", "Hike Letter", "Form 16") + STATEMENTS
MONTHLY = ("Salary Slip", "Incentive Statement", "Reimbursement Statement")
# the words of a file name or a first page that tell the document type; the most specific first
KEYS = (("Full & Final Statement", r"full\s*(&|and)?\s*final|\bf\s*&\s*f\b|\bfnf\b|settlement"), ("Annual Salary Statement", r"annual\s+salary"), ("Incentive Statement", r"incentive"),
        ("Reimbursement Statement", r"reimburse"), ("Form 16", r"form[\s_-]*16"), ("Probation Extension Letter", r"probation\s+extension|extension\s+of\s+probation"),
        ("Offer Letter", r"offer"), ("Appointment Letter", r"appointment"), ("Confirmation Letter", r"confirmation"), ("Hike Letter", r"\bhike|increment|salary\s+revision|revision"),
        ("Promotion Letter", r"promotion"), ("Experience Letter", r"experience"), ("Relieving Letter", r"reliev"), ("Warning Letter", r"warning"),
        ("PIP Letter", r"\bpip\b|performance\s+improvement"), ("Salary Slip", r"pay\s*slip|salary\s*slip|salary\s+payslip|payslip|\bslip\b"))
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
MAX_ZIP, MAX_FILES = 60_000_000, 300


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


# ── reading what a file says ────────────────────────────────────────────────
def pdf_pages(data: bytes) -> list:
    """The text of each page; [] when it cannot be read (no pypdf installed, a scan, a damaged file)."""
    try:
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        return [(p.extract_text() or "") for p in r.pages]
    except Exception:                                    # noqa: BLE001
        return []


def split_pdf(data: bytes, pages: list) -> bytes:
    from pypdf import PdfReader, PdfWriter
    r, w, out = PdfReader(io.BytesIO(data)), PdfWriter(), io.BytesIO()
    for i in pages:
        w.add_page(r.pages[i])
    w.write(out)
    return out.getvalue()


def find_date(text: str):
    """(issue date, month) found in a text: 28 Dec 2026, 28-12-2026, 2026-12-28, or only a month like Nov 2026 / Nov-26."""
    t = text.lower()
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        if _ok(m[1], m[2], m[3]):
            return f"{m[1]}-{m[2]}-{m[3]}", f"{m[1]}-{m[2]}"
    for m in re.finditer(r"\b(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4})\b", t):
        if _ok(m[3], m[2], m[1]):
            return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}", f"{m[3]}-{int(m[2]):02d}"
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?[-/. ,]*([a-z]{3})[a-z]*[-/. ,]*(\d{4}|\d{2})\b", t):
        if m[2] in MONTHS:
            y = m[3] if len(m[3]) == 4 else "20" + m[3]
            if _ok(y, MONTHS[m[2]], m[1]):
                return f"{y}-{MONTHS[m[2]]:02d}-{int(m[1]):02d}", f"{y}-{MONTHS[m[2]]:02d}"
    for m in re.finditer(r"\b([a-z]{3})[a-z]*[-/. _,]+(\d{4}|\d{2})\b", t):
        if m[1] in MONTHS:
            y = m[2] if len(m[2]) == 4 else "20" + m[2]
            return "", f"{y}-{MONTHS[m[1]]:02d}"
    return "", ""


def _ok(y, m, d) -> bool:
    try:
        dt.date(int(y), int(m), int(d))
        return True
    except ValueError:
        return False


def find_type(text: str, earliest: bool = False) -> str:
    """The document type a file name or text names. In a text the word nearest the top wins (a letter body may mention "our offer")."""
    t, best = _norm(text), ("", 10 ** 9)
    for name, rx in KEYS:
        m = re.search(rx, t)
        if m and not earliest:
            return name
        if m and m.start() < best[1]:
            best = (name, m.start())
    return best[0]


class People:
    """Finds the employee a file is about: by employee id, biometric code, then by full name."""

    def __init__(self, c):
        self.rows = [dict(r) for r in c.execute(select(employee.c.id, employee.c.name, employee.c.bio, employee.c.status)).mappings()]

    def find(self, *texts: str) -> list:
        for t in texts:
            n = _norm(t)
            if not n:
                continue
            ids = {r["id"] for r in self.rows if self._id_in(r["id"], n)}               # "IBI-0042", "ibi 42", "IBI_0042"
            if len(ids) == 1:
                return list(ids)
            codes = {r["id"] for r in self.rows if r["bio"] and len(str(r["bio"])) >= 4 and re.search(r"\b" + re.escape(_norm(str(r["bio"]))) + r"\b", n)}
            if len(codes) == 1:
                return list(codes)
            hits = {r["id"] for r in self.rows if self._name_in(r["name"], n)}
            if hits:
                return sorted(hits)
        return []

    @staticmethod
    def _id_in(eid: str, n: str) -> bool:
        pre, _, num = eid.partition("-")
        return bool(num.isdigit() and re.search(r"\b" + re.escape(pre.lower()) + r"\s*0*" + str(int(num)) + r"\b", n))

    @staticmethod
    def _name_in(name: str, n: str) -> bool:
        toks = [t for t in _norm(name).split() if len(t) > 1]
        have = set(n.split())
        return len(toks) >= 2 and all(t in have for t in toks) or len(toks) == 1 and toks[0] in have and len(toks[0]) > 3


# ── a batch ─────────────────────────────────────────────────────────────────
def _batch(x: Ctx, d: dict) -> str:
    bid = str(d.get("batch") or "")
    if bid:
        b = one(x.c, import_batch, bid)
        if b["by_id"] != x.id or b["status"] != "Open":
            raise Refuse("This import is closed. Start a new one.")
        return bid
    bid = next_id(x.c, import_batch, "IMP")
    x.c.execute(insert(import_batch).values(id=bid, by_id=x.id, at=clock.stamp(), status="Open", publish=False, made=0))
    return bid


def _dup(c, emp: str, typ: str, on: str, period: str, sha: str, skip: int = 0) -> str:
    """Why this would be a second copy of a paper HRIntel already holds ("" when it is new)."""
    if not emp or not typ:
        return ""
    q = select(document.c.id, document.c.on, document.c.period, document.c.sha, document.c.issued_on).where(document.c.emp_id == emp, document.c.type == typ, document.c.status != "Replaced")
    for r in c.execute(q).mappings():
        if sha and r["sha"] == sha:
            return f"The same file is already stored as {r['id']}."
        if typ in MONTHLY and period and r["period"] == period:
            return f"{r['id']} already holds this month."
        if typ not in MONTHLY and on and (r["issued_on"] or r["on"]) == on:
            return f"{r['id']} already holds a {typ} of this date."
    if sha:
        for i, e, t, o in c.execute(select(import_item.c.id, import_item.c.emp_id, import_item.c.type, import_item.c.issued_on).where(import_item.c.sha == sha, import_item.c.state != "Skip", import_item.c.id != skip)):
            if e == emp and t == typ and (o == on or not on):
                return "This file appears twice in the batch."
    return ""


def _state(c, it: dict) -> tuple:
    """(state, reason) of one line from its fields."""
    if not it["emp_id"]:
        return "Choose", "Select the employee."
    if it["type"] not in TYPES:
        return "Choose", "Select the document type."
    if it["type"] in MONTHLY and not it["period"]:
        return "Choose", "Select the month."
    if not it["issued_on"]:
        return "Choose", "Enter the date the document was issued."
    why = _dup(c, it["emp_id"], it["type"], it["issued_on"], it["period"], it["sha"], it.get("id", 0))
    return ("Duplicate", why) if why else ("Matched", "")


def _add_item(x: Ctx, bid: str, name: str, data: bytes, people: People, hint: dict | None = None, text: str = "", page: str = "") -> int:
    sha = hashlib.sha256(data).hexdigest()
    it = dict(batch=bid, name=name[:200], size=len(data), sha=sha, emp_id="", type="", period="", issued_on="", cands="", page=page, doc_id="", state="Choose", reason="")
    hint = hint or {}
    found = people.find(hint.get("emp", ""), name, text[:900])
    it["cands"] = json.dumps(found[:8])
    if len(found) == 1:
        it["emp_id"] = found[0]
    typ = hint.get("type") if hint.get("type") in TYPES else (find_type(name) or find_type(text[:600], True))
    it["type"] = typ
    on, ym = find_date(hint.get("on") or "")
    if not (on or ym):
        on, ym = find_date(name)
    if not (on or ym):
        on, ym = find_date(text[:1200])
    if typ in MONTHLY:
        it["period"] = ym
        it["issued_on"] = on or (clock.month_end(ym) if ym else "")
    else:
        it["issued_on"] = on
    it["state"], it["reason"] = _state(x.c, it)
    if it["state"] == "Choose" and len(found) > 1:
        it["reason"] = "More than one employee matches. Select the right one."
    if not found and it["state"] == "Choose" and it["reason"] == "Select the employee.":
        it["reason"] = "No employee found in the file name or text. Select the employee."
    it["data"] = x.keys.encrypt_bytes(data)
    return x.c.execute(insert(import_item).values(**it)).inserted_primary_key[0]


def _index(data: bytes, name: str) -> dict:
    """An optional index sheet (CSV or XLSX): file, employee, type, date. {file name lower-case: hint}."""
    rows = []
    if name.lower().endswith(".csv"):
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig", "replace"))))
    else:
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        rows = [["" if v is None else (v.date().isoformat() if hasattr(v, "date") else str(v)) for v in r] for r in ws.iter_rows(values_only=True)]
    if not rows:
        return {}
    head = [_norm(h) for h in rows[0]]

    def col(*names):
        return next((i for i, h in enumerate(head) if any(n in h for n in names)), -1)
    f, e, t, o = col("file"), col("employee id", "emp id", "employee", "name", "payroll code"), col("type", "document"), col("date", "issued")
    if f < 0:
        raise Refuse("The index sheet needs a File column with the file names.", "index")
    out = {}
    for r in rows[1:]:
        if len(r) > f and str(r[f]).strip():
            g = lambda i: str(r[i]).strip() if 0 <= i < len(r) else ""   # noqa: E731
            out[PurePosixPath(g(f).replace("\\", "/")).name.lower()] = dict(emp=g(e), type=next((n for n in TYPES if _norm(n) == _norm(g(t))), ""), on=g(o))
    return out


def add(x: Ctx, d: dict):
    """One uploaded file: a PDF, a ZIP of PDFs or an index sheet."""
    x.need("docImport")
    from .documents import b64
    f = d.get("file") or {}
    name = re.sub(r"[^\w .()&\-]", "_", PurePosixPath(str(f.get("name") or "").replace("\\", "/")).name)[-150:]
    data = b64(f)
    if not data or len(data) > 5_000_000:
        raise Refuse("Select a file up to 5 MB.", "file")
    bid, low = _batch(x, d), name.lower()
    if low.endswith((".csv", ".xlsx")):
        x.c.execute(update(import_batch).where(import_batch.c.id == bid).values(publish=False))
        idx = _index(data, name)
        n = 0
        for it in x.c.execute(select(import_item).where(import_item.c.batch == bid, import_item.c.state != "Skip")).mappings().all():
            h = idx.get(it["name"].lower())
            if h:
                people, new = People(x.c), dict(it)
                found = people.find(h["emp"]) if h["emp"] else []
                if len(found) == 1:
                    new["emp_id"] = found[0]
                if h["type"]:
                    new["type"] = h["type"]
                on, ym = find_date(h["on"])
                if new["type"] in MONTHLY:
                    new["period"], new["issued_on"] = ym or new["period"], on or (clock.month_end(ym) if ym else new["issued_on"])
                elif on:
                    new["issued_on"] = on
                st, why = _state(x.c, new)
                x.c.execute(update(import_item).where(import_item.c.id == it["id"]).values(emp_id=new["emp_id"], type=new["type"], period=new["period"], issued_on=new["issued_on"], state=st, reason=why))
                n += 1
        return dict(message=f"The index sheet matched {n} file(s).", batch=bid)
    files = []
    if low.endswith(".zip"):
        files = _unzip(data)
    elif data.startswith(b"%PDF") and low.endswith(".pdf"):
        files = [(name, data)]
    else:
        raise Refuse("Select a PDF file, a ZIP of PDF files, or an index sheet (CSV or XLSX).", "file")
    people, made = People(x.c), 0
    for nm, raw in files:
        pages = pdf_pages(raw)
        for part_name, part, text, pg in _parts(nm, raw, pages, people):
            _add_item(x, bid, part_name, part, people, None, text, pg)
            made += 1
    audit(x, "Read documents for import", f"{bid} · {name}", now=f"{made} line(s)")
    return dict(message=f"{made} document(s) read from {name}. Review them below.", batch=bid)


def _unzip(data: bytes) -> list:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise Refuse("The ZIP file could not be opened.", "file") from None
    infos = [i for i in z.infolist() if not i.is_dir() and not PurePosixPath(i.filename).name.startswith(".") and "__MACOSX" not in i.filename]
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_ZIP:
        raise Refuse(f"The ZIP holds too much. Use at most {MAX_FILES} files and 60 MB.", "file")
    out = []
    for i in infos:
        nm = PurePosixPath(i.filename.replace("\\", "/")).name
        if nm.lower().endswith(".pdf") and i.file_size <= 5_000_000:
            raw = z.read(i)
            if raw.startswith(b"%PDF"):
                out.append((nm, raw))
    if not out:
        raise Refuse("The ZIP holds no PDF file (each up to 5 MB).", "file")
    return out


def _parts(name: str, raw: bytes, pages: list, people: People):
    """(name, bytes, text, page label): the file itself, or one part per employee when its pages name different employees."""
    first = pages[0] if pages else ""
    if len(pages) > 1:
        who = [tuple(h) if len(h := people.find(p[:900])) == 1 else () for p in pages]
        if len({w for w in who if w}) > 1:                                              # several employees in one file: split by page
            groups, cur = [], None
            for i, w in enumerate(who):
                if cur and (w == cur[0] or not w):
                    cur[1].append(i)
                else:
                    cur = [w, [i]]
                    groups.append(cur)
            for k, (w, idx) in enumerate(groups, 1):
                label = f"page {idx[0] + 1}" if len(idx) == 1 else f"pages {idx[0] + 1}-{idx[-1] + 1}"
                yield f"{PurePosixPath(name).stem} ({label}).pdf", split_pdf(raw, idx), "\n".join(pages[i] for i in idx), label
            return
    yield name, raw, "\n".join(pages[:2]) if pages else "", ""


def item(x: Ctx, d: dict):
    """The reviewer's choice for one line."""
    x.need("docImport")
    it = one(x.c, import_item, int(d.get("id") or 0))
    b = one(x.c, import_batch, it["batch"])
    if b["by_id"] != x.id or b["status"] != "Open":
        raise Forbidden("This import is not in your access.")
    new = dict(it)
    if d.get("skip") is not None:
        x.c.execute(update(import_item).where(import_item.c.id == it["id"]).values(state="Skip" if d["skip"] else _state(x.c, it)[0], reason=""))
        return "Line updated."
    if "emp" in d:
        if d["emp"] and d["emp"] not in x.people:
            raise Refuse("Select the employee.", "emp")
        new["emp_id"] = d["emp"] or ""
    if "type" in d:
        if d["type"] and d["type"] not in TYPES:
            raise Refuse("Select the document type.", "type")
        new["type"] = d["type"] or ""
    if "period" in d:
        new["period"] = re.fullmatch(r"\d{4}-\d{2}", str(d["period"] or "")) and str(d["period"]) or ""
    if "on" in d:
        new["issued_on"] = date(d, "on", "the issue date", need=False)
    if new["type"] in MONTHLY and new["period"] and not new["issued_on"]:
        new["issued_on"] = clock.month_end(new["period"])
    st, why = _state(x.c, new)
    x.c.execute(update(import_item).where(import_item.c.id == it["id"]).values(emp_id=new["emp_id"], type=new["type"], period=new["period"], issued_on=new["issued_on"], state=st, reason=why))
    return "Line updated."


def commit(x: Ctx, d: dict):
    x.need("docImport")
    b = one(x.c, import_batch, str(d.get("batch") or ""))
    if b["by_id"] != x.id or b["status"] != "Open":
        raise Refuse("This import is closed.")
    publish = bool(d.get("publish"))
    items = x.c.execute(select(import_item).where(import_item.c.batch == b["id"]).order_by(import_item.c.id)).mappings().all()
    todo = [dict(i) for i in items if i["state"] != "Skip"]
    open_ = [i for i in todo if i["state"] != "Matched"]
    if open_:
        raise Refuse(f"{len(open_)} line(s) still need a choice, are duplicates or are invalid. Correct them or skip them.")
    if not todo:
        raise Refuse("There is nothing to import.")
    for i in todo:                                                                      # the last check, with the database as it is now
        why = _dup(x.c, i["emp_id"], i["type"], i["issued_on"], i["period"], i["sha"], i["id"])
        if why and "twice" not in why:
            raise Refuse(f"{i['name']}: {why}")
    made = 0
    for i in todo:
        data = x.keys.decrypt_bytes(i["data"])
        did = next_id(x.c, document, "DOC")
        name = i["type"] + (f" {month_name(i['period'])}" if i["type"] in MONTHLY and i["period"] else "")
        fid = x.c.execute(insert(stored_file).values(ref="doc:" + did, name=i["name"], mime="application/pdf", size=len(data), data=x.keys.encrypt_bytes(data), by_id=x.id,
                                                      at=clock.stamp())).inserted_primary_key[0]
        x.c.execute(insert(document).values(id=did, emp_id=i["emp_id"], type=i["type"], name=name, period=i["period"], status="Published" if publish else "Approved", on=i["issued_on"],
                                            restricted=i["type"] in RESTRICTED, pay=i["type"] in PAY, body="", file=fid, by_id=x.id, pub_on=clock.today() if publish else "",
                                            note="Issued before HRIntel", src="imported", issued_on=i["issued_on"], sha=i["sha"]))
        x.c.execute(update(import_item).where(import_item.c.id == i["id"]).values(doc_id=did, data=b"", state="Done"))
        audit(x, "Imported document", f"{did} · {name}", now=f"{x.name(i['emp_id'])} · issued {i['issued_on']} · SHA-256 {i['sha'][:16]}", emp=i["emp_id"])
        made += 1
    x.c.execute(update(import_item).where(import_item.c.batch == b["id"], import_item.c.state == "Skip").values(data=b""))
    x.c.execute(update(import_batch).where(import_batch.c.id == b["id"]).values(status="Done", publish=publish, made=made))
    audit(x, "Imported documents", b["id"], now=f"{made} document(s), {'published to the employees' if publish else 'waiting to be published'}")
    return f"{made} document(s) imported" + (" and published to the employees." if publish else ". Publish them from the Document Repository when ready.")


def cancel(x: Ctx, d: dict):
    x.need("docImport")
    b = one(x.c, import_batch, str(d.get("batch") or ""))
    if b["by_id"] != x.id or b["status"] != "Open":
        raise Refuse("This import is closed.")
    x.c.execute(update(import_item).where(import_item.c.batch == b["id"]).values(data=b""))
    x.c.execute(update(import_batch).where(import_batch.c.id == b["id"]).values(status="Cancelled"))
    audit(x, "Cancelled document import", b["id"])
    return "Import cancelled. Nothing was created."


def snap(x: Ctx, steps) -> dict:
    if not x.can["docImport"]:
        return {}
    out = []
    for b in x.c.execute(select(import_batch).where(import_batch.c.by_id == x.id, import_batch.c.status == "Open").order_by(import_batch.c.id)).mappings():
        rows = x.c.execute(select(*[c for c in import_item.c if c.name != "data"]).where(import_item.c.batch == b["id"]).order_by(import_item.c.id)).mappings().all()
        out.append(dict(id=b["id"], items=[dict(id=r["id"], name=r["name"], size=r["size"], e=r["emp_id"], type=r["type"], period=r["period"], on=r["issued_on"], st=r["state"], why=r["reason"],
                                                 cands=json.loads(r["cands"] or "[]"), page=r["page"]) for r in rows]))
    return dict(imp=out, impTypes=list(TYPES))


ACTIONS = {"docimp.add": add, "docimp.item": item, "docimp.commit": commit, "docimp.cancel": cancel}
