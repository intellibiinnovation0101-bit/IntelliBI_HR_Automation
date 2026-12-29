"""Letter templates with versions, generated and uploaded documents, stored files."""
from __future__ import annotations

import base64
import binascii
import datetime as dt
import hashlib
import json
import re

from sqlalchemy import insert, select, update

from . import clock, flow, letters
from .access import Ctx, Forbidden, Refuse
from .rules import Rules
from .schema import candidate, doc_template, doc_version, document, employee_salary, interview, offer, requisition, stored_file
from .service import audit, date, next_id, one, txt

# id, name, signatory, group, mode, restricted
TEMPLATES = [("TPL-01", "Offer Letter", "Director", "HR", "letter", False), ("TPL-02", "Appointment Letter", "Director", "HR", "letter", False),
             ("TPL-03", "Confirmation Letter", "Director", "HR", "letter", False), ("TPL-04", "Probation Extension Letter", "Director", "HR", "letter", False),
             ("TPL-05", "Hike Letter", "Director", "HR", "letter", False), ("TPL-06", "Promotion Letter", "Director", "HR", "letter", False),
             ("TPL-07", "Experience Letter", "Director", "HR", "letter", False), ("TPL-08", "Relieving Letter", "Director", "HR", "letter", False),
             ("TPL-09", "Warning Letter", "Director", "HR", "letter", True), ("TPL-10", "PIP Letter", "Director", "HR", "letter", True),
             ("TPL-11", "Salary Slip", "Finance Head", "FIN", "auto", False), ("TPL-12", "Incentive Statement", "Finance Head", "FIN", "auto", False),
             ("TPL-13", "Full & Final Statement", "Finance Head", "FIN", "auto", False), ("TPL-14", "Annual Salary Statement", "Finance Head", "FIN", "auto", False),
             ("TPL-15", "Reimbursement Statement", "Finance Head", "FIN", "auto", False), ("TPL-16", "Form 16", "Statutory system", "FIN", "upload", False),
             ("TPL-17", "Investment Declaration", "Employee", "FIN", "upload", False), ("TPL-18", "Other Document", "—", "HR", "upload", False)]
COMPANY = "IntelliBI Innovations Technologies Pvt. Ltd."   # 28-Dec-2026: the registered name on the letterhead; `letterhead: name:` in config changes it
STATEMENTS = ("Salary Slip", "Incentive Statement", "Full & Final Statement", "Annual Salary Statement", "Reimbursement Statement")
DAYS = ("", "one day", "two days", "three days", "four days", "five days", "six days", "seven days")


def nice(d: str) -> str:
    if not d:
        return "—"
    x = dt.date.fromisoformat(d)
    return f"{x.day} {x:%b %Y}"


def month_name(ym: str) -> str:
    return f"{dt.date.fromisoformat(ym + '-01'):%b %Y}"


def company(cfg: dict) -> str:
    return (cfg.get("letterhead") or {}).get("name") or cfg.get("company_name") or COMPANY


# ── files ───────────────────────────────────────────────────────────────────
def b64(f: dict) -> bytes:
    try:
        return base64.b64decode(str(f.get("data") or "").split(",")[-1], validate=True)
    except (binascii.Error, ValueError):
        raise Refuse("The file could not be read. Select it again.", "file") from None


def put_file(x: Ctx, d: dict, ref: str, pdf_only: bool = False) -> int:
    f = d.get("file") or {}
    name = re.sub(r"[^\w .()\-]", "_", str(f.get("name") or "").strip())[-120:]
    data = b64(f)
    mime = letters.check_file(name, data, pdf_only)
    return x.c.execute(insert(stored_file).values(ref=ref, name=name, mime=mime, size=len(data), data=x.keys.encrypt_bytes(data), by_id=x.id,
                                                  at=clock.stamp())).inserted_primary_key[0]


def get_file(x: Ctx, fid: int):
    f = one(x.c, stored_file, fid)
    kind, _, rec = f["ref"].partition(":")
    ok = False
    if kind == "doc":
        ok = may_open(x, one(x.c, document, rec))
    elif kind == "cand":
        hm = x.c.execute(select(requisition.c.hm).where(requisition.c.id == one(x.c, candidate, rec)["req"])).scalar()
        ok = x.can["hireAll"] or hm == x.id or bool(x.c.execute(select(interview.c.id).where(interview.c.cand == rec, interview.c.by_id == x.id)).first())
    elif kind == "ver":
        ok = x.can["verify"]
    elif kind == "offer":
        ok = x.can["pay"]
    if not ok:
        raise Forbidden("This file is not in your access.")
    return f["name"], f["mime"], x.keys.decrypt_bytes(f["data"])


# ── templates ───────────────────────────────────────────────────────────────
def template(c, name: str):
    """The approved text of a letter: (template, version row)."""
    t = c.execute(select(doc_template).where(doc_template.c.name == name)).mappings().one()
    v = c.execute(select(doc_version).where(doc_version.c.tpl == t["id"], doc_version.c.status == "Active").order_by(doc_version.c.ver.desc())).mappings().first()
    if not v:
        raise Refuse(f"The {name} template is not approved yet. See Configuration > Templates.")
    return t, v


def ready(c, name: str) -> bool:
    try:
        return bool(template(c, name))
    except Refuse:
        return False


def tpl_save(x: Ctx, d: dict):
    x.need("tplEdit")
    t, text = one(x.c, doc_template, d.get("id")), str(d.get("text") or "").strip()
    if t["mode"] != "letter":
        raise Refuse("This document has no letter text.")
    if not 40 <= len(text) <= 20000:
        raise Refuse("Enter the letter text.", "text")
    bad = letters.unknown(text)
    if bad:
        raise Refuse("Unknown field: " + ", ".join("{" + b + "}" for b in bad[:3]), "text")
    vs = x.c.execute(select(doc_version).where(doc_version.c.tpl == t["id"]).order_by(doc_version.c.ver.desc())).mappings().all()
    if any(v["status"] == "Pending Approval" for v in vs):
        raise Refuse("A version of this template is already waiting for approval.")
    ver = (vs[0]["ver"] if vs else 0) + 1
    vid = x.c.execute(insert(doc_version).values(tpl=t["id"], ver=ver, text=text, status="Pending Approval", by_id=x.id, at=clock.stamp(),
                                                 reason=txt(d, "reason", "the reason for the change", 5, 500))).inserted_primary_key[0]
    s = flow.start(x, "template", str(vid), f"{t['name']} · version {ver}")
    audit(x, "Proposed template", t["name"], now=f"Version {ver}")
    return f"Sent to {x.name(s['approver'])} for approval. The approved version stays in use until then."


def _tpl_hook(x, rec, event, step_, d):
    v = one(x.c, doc_version, int(rec))
    if event == "approved":
        x.c.execute(update(doc_version).where(doc_version.c.tpl == v["tpl"], doc_version.c.status.in_(("Active", "Draft"))).values(status="Superseded"))
    if event != "step":
        x.c.execute(update(doc_version).where(doc_version.c.id == v["id"]).values(status="Active" if event == "approved" else "Rejected", appr_id=x.id))


# ── generation ──────────────────────────────────────────────────────────────
def salary_table(c, emp: dict, ctc, on: str) -> dict:
    from .payroll import split, structure
    parts = structure(c, emp, on)["parts"]
    mon, yr = split(ctc / 12, parts), split(ctc, parts)
    return {"k": "t", "head": ["Particulars", "Monthly", "Annual"], "num": [1, 2], "w": [3, 1.4, 1.4],
            "rows": [[n, letters.rupees(a), letters.rupees(b)] for (n, a), (_, b) in zip(mon, yr)] + [["Gross Salary / Annual CTC", letters.rupees(ctc / 12), letters.rupees(ctc)]]}


def ctc_on(c, emp_id: str, day: str):
    t = employee_salary
    return c.execute(select(t.c.ctc).where(t.c.emp_id == emp_id, t.c.eff <= day).order_by(t.c.eff.desc(), t.c.id.desc())).scalar()


def values(x: Ctx, e: dict, on: str, sign: str, extra: dict | None = None) -> dict:
    from .attendance import Shifts
    S = Shifts(x.c)
    R, sh = Rules(x.c), S.of(e, on or clock.today())
    flex = S.flexible(e, on or clock.today())
    if flex:
        sh = S.usual(e, on or clock.today())
    holder = next(iter(x.holders(sign)), "")
    v = {"Employee Name": e["name"], "First Name": e["name"].split()[0], "Employee ID": e.get("id", ""), "Designation": e["desig"], "Department": e["dept"],
         "Joining Date": nice(e["doj"]), "Work Location": e.get("branch") or "Pune", "Reporting Manager": x.name(e["mgr"]) if e.get("mgr") else "—",
         "Employment Type": e.get("type") or "Full-Time", "Effective Date": nice(on), "Date": nice(clock.today()), "Company": company(x.cfg),
         "Authorized Signatory": f"{x.name(holder)}, {sign}" if holder else sign, "Probation Period": f"{R.value('probMonths', clock.today(), e):g} months",
         "Notice Period": f"{R.value('noticeDays', clock.today(), e):g} days", "Last Working Date": nice(e.get("lwd", "")), "Details": "",
         "Working Hours": (f"As per the weekly roster, {DAYS[7 - len(sh.off)]} a week." if flex else
                           f"{sh.start // 60:02d}:{sh.start % 60:02d} to {sh.end // 60:02d}:{sh.end % 60:02d}, {DAYS[7 - len(sh.off)]} a week."),
         "Incentive Eligibility": "As per the incentive rules"}
    v.update(extra or {})
    return v


def create(x: Ctx, e: dict, name: str, on: str, extra: dict | None = None, note: str = "") -> str:
    """A letter from the approved template, sent for approval."""
    t, v = template(x.c, name)
    pay, table, vals = letters.uses_pay(v["text"]), None, values(x, e, on, t["sign"], extra)
    if pay:
        ctc = ctc_on(x.c, e["id"], max(on, clock.today()))
        if not ctc:
            raise Refuse(f"No salary is recorded for {e['name']}.")
        table, vals["Annual CTC"] = salary_table(x.c, e, ctc, on), letters.rupees(ctc)
    did = next_id(x.c, document, "DOC")
    x.c.execute(insert(document).values(id=did, emp_id=e["id"], type=name, name=name, period="", status="Pending Approval", on=on, restricted=t["restricted"], pay=pay,
                                        body=json.dumps(letters.blocks(v["text"], vals, table), ensure_ascii=False), tpl_ver=v["ver"], by_id=x.id, note=note))
    flow.start(x, "document", did, f"{name} · {e['name']}", e["id"])
    audit(x, "Generated document", f"{did} · {name}", now=e["name"], emp=e["id"])
    return did


def finished(x: Ctx, emp_id: str, kind: str, name: str, period: str, body: list, status: str) -> str:
    """A statement calculated by HRIntel (salary slip, incentive, settlement). A newer one replaces the same period."""
    x.c.execute(update(document).where(document.c.emp_id == emp_id, document.c.type == kind, document.c.period == period).values(status="Replaced"))
    did = next_id(x.c, document, "DOC")
    x.c.execute(insert(document).values(id=did, emp_id=emp_id, type=kind, name=name, period=period, status=status, on=clock.today(), restricted=False, pay=True,
                                        body=json.dumps(body, ensure_ascii=False), by_id=x.id, pub_on=clock.today() if status == "Published" else ""))
    return did


def generate(x: Ctx, d: dict):
    x.need("docMake")
    name = d.get("type")
    t = x.c.execute(select(doc_template).where(doc_template.c.name == name, doc_template.c.mode == "letter")).mappings().first()
    if not t:
        raise Refuse("Select the document type.", "type")
    if name == "Offer Letter":
        raise Refuse("Offer letters are created with the offer.", "type")
    if not (x.can["empEdit"] or x.can["pay"]) or t["restricted"] and not x.can["restricted"]:
        raise Forbidden("Your role does not include this document.")
    e = x.need_scope(str(d.get("emp") or ""))
    if letters.uses_pay(template(x.c, name)[1]["text"]) and not x.can["pay"]:
        raise Forbidden("This letter contains the salary. Your role does not include it.")
    if name in ("Experience Letter", "Relieving Letter") and not e["lwd"]:
        raise Refuse("This employee has no last working date.", "emp")
    if name == "Promotion Letter":
        txt(d, "desig", "the new designation", 1)
    if t["restricted"]:
        txt(d, "details", "the details", 10, 4000)
    did = create(x, e, name, date(d, "on", "the effective date"), {"Details": txt(d, "details", most=4000), "New Designation": txt(d, "desig")}, txt(d, "note", most=500))
    return dict(message=f"{name} for {e['name']} drafted and sent for approval.", id=did)


def upload(x: Ctx, d: dict):
    """Form 16 and other issued papers by Finance or HR; an investment declaration by the employee."""
    kind = d.get("type")
    if kind not in ("Form 16", "Investment Declaration", "Other Document"):
        raise Refuse("Select the document type.", "type")
    own, other = str(d.get("emp") or x.id) == x.id and kind == "Investment Declaration", kind == "Other Document"
    if not own and not (x.can["payPrep"] or other and x.can["empEdit"]):
        raise Forbidden("Your role does not include uploading this document.")
    e = x.me if own else x.need_scope(str(d.get("emp") or ""))
    period = txt(d, "period", "" if other else "the financial year, for example FY 2026-27", 0 if other else 4, 20)
    name = (txt(d, "name", "the document name", 2, 120) if other else kind) + (f" – {period}" if period else "")
    did = next_id(x.c, document, "DOC")
    fid = put_file(x, d, "doc:" + did, pdf_only=kind == "Form 16")
    x.c.execute(insert(document).values(id=did, emp_id=e["id"], type=kind, name=name, period=period, status="Submitted" if own else "Published", on=clock.today(),
                                        restricted=False, pay=not other, body="", file=fid, by_id=x.id, pub_on="" if own else clock.today()))
    audit(x, "Uploaded document", f"{did} · {name}", now=e["name"], emp=e["id"])
    return f"{name} uploaded."


def step(x: Ctx, d: dict):
    """Publish an approved document, or close a submitted declaration."""
    r, to = one(x.c, document, d.get("id")), d.get("to")
    if not may_open(x, r) or not x.can["docMake"]:
        raise Forbidden("This document is not in your access.")
    vals = dict(status=to)
    if to == "Published" and r["status"] in ("Approved", "Generated"):
        vals["pub_on"] = clock.today()
    elif to in ("Accepted", "Returned") and r["status"] == "Submitted" and x.can["payPrep"] and r["emp_id"] != x.id:
        vals["note"] = txt(d, "reason", "a reason", 0 if to == "Accepted" else 1, 500)
    else:
        raise Refuse("The document is not at this step.")
    x.c.execute(update(document).where(document.c.id == r["id"]).values(**vals))
    audit(x, f"Document {to.lower()}", f"{r['id']} · {r['name']}", r["status"], to, r["emp_id"])
    return f"{r['name']}: {to.lower()}."


def _doc_hook(x, rec, event, step_, d):
    if event != "step":
        x.c.execute(update(document).where(document.c.id == rec).values(status="Approved" if event == "approved" else "Rejected", note=step_["note"]))


def may_open(x: Ctx, r: dict) -> bool:
    """Own papers once published; restricted ones for the Director, HR Head and the reporting manager; pay papers by the pay permission."""
    if r["emp_id"] == x.id:
        return r["status"] in ("Published", "Signed", "Submitted", "Accepted", "Returned")
    if r["restricted"]:
        return x.can["restricted"] or x.people.get(r["emp_id"], {}).get("mgr") == x.id
    if r["pay"]:
        return x.can["pay"] or x.can["payPrep"]
    return x.can["docMake"] or x.can["pay"]


def render(x: Ctx, kind: str, rec: str):
    """(file name, PDF bytes) of a document or an offer letter."""
    foot = "Sample data" if x.cfg.get("demo") else ""
    if kind == "doc":
        r = one(x.c, document, rec)
        if not may_open(x, r):
            raise Forbidden("This document is not in your access.")
        if not r["body"]:
            raise Refuse("This document is an uploaded file.")
        if r["frozen"]:                                                    # the PDF kept when it was published: later template or letterhead changes never alter it
            f = one(x.c, stored_file, r["frozen"])
            return f"{r['name']} - {x.name(r['emp_id'])}.pdf", x.keys.decrypt_bytes(f["data"])
        who, name, raw, final = x.name(r["emp_id"]), r["name"], r["body"], r["status"] in ("Approved", "Published", "Generated", "Replaced")
    elif kind == "offer":
        r = one(x.c, offer, rec)
        x.need("pay")
        who, name, raw = x.c.execute(select(candidate.c.name).where(candidate.c.id == r["cand"])).scalar(), "Offer Letter", r["letter"] or "[]"
        final = r["status"] not in ("Draft", "Pending Approval", "Rejected")
    else:
        raise Refuse("Unknown document.")
    foot = " · ".join(filter(None, (r["id"], foot, "" if final else "DRAFT, NOT APPROVED")))
    from . import pdfbrand
    data = letters.pdf(company(x.cfg), json.loads(raw), foot, kind == "doc" and r["type"] in STATEMENTS, pdfbrand.profile(x.cfg))
    if kind == "doc" and r["status"] in ("Published", "Signed") and data.startswith(b"%PDF") and not foot_has_draft(foot):
        freeze(x, r, data)
    return f"{name} - {who}.pdf", data


def foot_has_draft(foot: str) -> bool:
    return "DRAFT" in foot


def freeze(x: Ctx, r: dict, data: bytes) -> None:
    """Keeps the final PDF of a published document (the first time it is opened after publication)."""
    fid = x.c.execute(insert(stored_file).values(ref="doc:" + r["id"], name=f"{r['name']}.pdf", mime="application/pdf", size=len(data), data=x.keys.encrypt_bytes(data), by_id=x.id,
                                                  at=clock.stamp())).inserted_primary_key[0]
    x.c.execute(update(document).where(document.c.id == r["id"]).values(frozen=fid, sha=hashlib.sha256(data).hexdigest() if not r["sha"] else r["sha"]))


def view(x: Ctx, kind: str, rec: str) -> dict:
    r = one(x.c, offer if kind == "offer" else document, rec)
    if not (x.can["pay"] if kind == "offer" else may_open(x, r)):
        raise Forbidden("This document is not in your access.")
    raw = r["letter"] if kind == "offer" else r["body"]
    from . import pdfbrand
    return dict(blocks=json.loads(raw) if raw else [], company=company(x.cfg), lh=pdfbrand.profile(x.cfg))


def snap(x: Ctx, steps) -> dict:
    out = []
    for r in x.c.execute(select(*[c for c in document.c if c.name != "body"]).order_by(document.c.id.desc())).mappings():
        if r["status"] != "Replaced" and may_open(x, r):
            out.append(dict({k: r[k] for k in ("id", "type", "name", "period", "status", "on", "file", "note", "pub_on")}, e=r["emp_id"], res=bool(r["restricted"]),
                            src=r["src"] or ("uploaded" if r["file"] else "generated"), iss=r["issued_on"],
                            by=x.name(r["by_id"]), **steps.of("document", r["id"])))
    res = dict(docs=out)
    if x.can["docMake"] or x.can["tplView"]:
        vs: dict = {}
        for v in x.c.execute(select(doc_version).order_by(doc_version.c.id)).mappings():
            vs.setdefault(v["tpl"], []).append(dict(id=v["id"], ver=v["ver"], text=v["text"], st=v["status"], by=x.name(v["by_id"]) if v["by_id"] else "HRIntel", at=v["at"][:10],
                                                    appr=x.name(v["appr_id"]) if v["appr_id"] else "", reason=v["reason"], **steps.of("template", str(v["id"]))))
        res["tpl"] = [dict(id=t["id"], name=t["name"], sign=t["sign"], grp=t["grp"], mode=t["mode"], res=bool(t["restricted"]), versions=vs.get(t["id"], []))
                      for t in x.c.execute(select(doc_template).order_by(doc_template.c.sort)).mappings()]
        res["tplFields"] = list(letters.FIELDS)
    return res


def tasks(x: Ctx, s: dict, add) -> None:
    today = clock.today()
    for r in s["docs"]:
        if r["status"] == "Submitted" and x.can["payPrep"] and r["e"] != x.id:
            add("T-" + r["id"], "action", "Investment Declaration", f"{x.name(r['e'])} · {r['name']}", r["on"], clock.add_days(r["on"], 7), "pay-tax", {"tab": "decl"})
        if r["status"] == "Approved" and x.can["empEdit"]:
            add("T-" + r["id"], "action", "Publish Document", f"{r['id']} · {r['type']} · {x.name(r['e'])}", r["on"], max(today, r["on"]), "doc-repo", {"open": r["id"]})


flow.HOOK.update(template=_tpl_hook, document=_doc_hook)
ACTIONS = {"tpl.save": tpl_save, "doc.generate": generate, "doc.upload": upload, "doc.step": step}
