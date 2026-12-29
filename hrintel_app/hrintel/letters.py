"""
Letter text -> content blocks -> PDF.

Template text: "# Heading", blank line between paragraphs, {Field} placeholders, and {Salary Breakup} alone on a line
for the salary table. A document keeps its finished blocks, so a later template never changes an issued letter.
"""
from __future__ import annotations

import re
from pathlib import Path

from .access import Refuse

FIELDS = ("Employee Name", "First Name", "Employee ID", "Designation", "Department", "Joining Date", "Work Location", "Reporting Manager", "Employment Type", "Annual CTC",
          "Salary Breakup", "Effective Date", "Date", "Company", "Authorized Signatory", "Probation Period", "Notice Period", "Last Working Date", "Working Hours",
          "Incentive Eligibility", "New Designation", "Details")
PAY_FIELDS = {"Annual CTC", "Salary Breakup"}
_F = re.compile(r"\{([^{}\n]+)\}")

SIGN = "\n\nFor {Company},\n\n{Authorized Signatory}\nAuthorized Signatory"
HEAD = "Date: {Date}\n\n{Employee Name} ({Employee ID})\n{Designation}, {Department}\n\n"
STANDARD = {
    "Offer Letter": """Date: {Date}

To,
{Employee Name}

Subject: Offer Letter

Dear {Employee Name},

We are pleased to appoint you as {Designation} with {Company}, Pune on the following terms and conditions.

# 1. Offer Details
Date of Joining: {Joining Date}
Employment Type: {Employment Type}
Probation Period: {Probation Period} (extendable at the Company's discretion)
Place of Posting: {Work Location}
Reporting Manager: {Reporting Manager}

# 2. Roles And Responsibilities
You will carry out the duties of {Designation} and achieve the targets assigned to you. You will perform additional duties assigned by your Reporting Manager or the Management.

# 3. Working Hours
{Working Hours}
Working hours and days may be revised based on business requirements.

# 4. Termination
Either party may terminate the employment by giving written or e-mail notice of the notice period below, or salary in lieu of notice. The Company may terminate the employment immediately in cases of misconduct, policy violation, poor performance or breach of confidentiality. All Company assets must be returned and the exit formalities completed before your relieving.

# 5. Confidentiality And Company Policies
You will maintain strict confidentiality of all Company information, client data and business processes, and comply with the Code of Conduct and all Company policies, including IT, HR and workplace policies. Salary information is confidential and should not be shared with others in the workplace.

# 6. Notice Period
In the event of resignation you will serve a notice period of {Notice Period}, effective from the date the resignation is accepted, and ensure a proper handover of responsibilities, duties and Company assets before your last working day. An early release or notice period waiver may be considered at the sole discretion of the Company, subject to business requirements and management approval. The Company reserves the right to recover notice period pay where the notice period is not served.

# 7. General Conditions
This offer is subject to successful document verification and background checks. The Company reserves the right to amend policies and employment terms as required.

# 8. Compensation
Your Annual CTC will be {Annual CTC}. Variable pay: {Incentive Eligibility}.

{Salary Breakup}

We welcome you to {Company} and wish you a successful career with us.""" + SIGN + """

# Acknowledgement And Acceptance
I, {Employee Name}, have read, understood and agree to abide by the terms of this Offer Letter.

Signature:

Date:""",
    "Appointment Letter": HEAD + """Subject: Appointment as {Designation}

Dear {First Name},

Further to your acceptance of our offer, you are appointed as {Designation} in the {Department} department with effect from {Joining Date}. Your place of work is {Work Location} and you report to {Reporting Manager}.

Your probation period is {Probation Period}. The notice period is {Notice Period}. All other terms of your offer letter apply.

{Details}""" + SIGN,
    "Confirmation Letter": HEAD + """Subject: Confirmation of employment

Dear {First Name},

You have completed your probation. We are pleased to confirm your employment as {Designation} with effect from {Effective Date}. All other terms of your appointment stay the same.

{Details}""" + SIGN,
    "Probation Extension Letter": HEAD + """Subject: Extension of probation

Dear {First Name},

After reviewing your probation, we have decided to extend it until {Effective Date}. Your reporting manager will agree the points to improve with you.

{Details}""" + SIGN,
    "Hike Letter": HEAD + """Subject: Salary revision

Dear {First Name},

Thank you for your contribution. Your annual CTC is revised to {Annual CTC} with effect from {Effective Date}.

{Salary Breakup}

{Details}""" + SIGN,
    "Promotion Letter": HEAD + """Subject: Promotion

Dear {First Name},

We are pleased to promote you from {Designation} to {New Designation} with effect from {Effective Date}. We are confident that you will continue to do well in your new role.

{Details}""" + SIGN,
    "Experience Letter": """Date: {Date}

TO WHOM IT MAY CONCERN

This is to certify that {Employee Name} ({Employee ID}) worked with {Company} as {Designation} in the {Department} department from {Joining Date} to {Last Working Date}.

We wish {First Name} success in the future.""" + SIGN,
    "Relieving Letter": HEAD + """Subject: Relieving letter

Dear {First Name},

With reference to your resignation, you are relieved from your duties at the close of working hours on {Last Working Date}.

We thank you for your contribution and wish you success.""" + SIGN,
    "Warning Letter": "CONFIDENTIAL\n\n" + HEAD + """Subject: Warning letter

Dear {First Name},

This letter is a formal warning for the following reason:

{Details}

You are expected to correct this with immediate effect. You may give your explanation in writing to Human Resources.""" + SIGN,
    "PIP Letter": "CONFIDENTIAL\n\n" + HEAD + """Subject: Performance improvement plan

Dear {First Name},

A performance improvement plan starts for you on {Effective Date}. Its reason, targets and review dates are:

{Details}

Your reporting manager, {Reporting Manager}, will support you and review the progress with you.""" + SIGN}


def unknown(text: str) -> list:
    return sorted({f for f in _F.findall(text) if f not in FIELDS})


def uses_pay(text: str) -> bool:
    return bool(PAY_FIELDS & set(_F.findall(text)))


def blocks(text: str, vals: dict, table: dict | None = None) -> list:
    """Fills a template. A paragraph that was only an empty {Details} disappears."""
    out, para = [], []

    def put():
        if para:
            out.append({"k": "p", "t": "\n".join(para)})
            para.clear()
    for ln in text.replace("\r", "").split("\n"):
        s = ln.strip()
        if s == "{Salary Breakup}":
            put()
            if table:
                out.append(table)
            continue
        filled = _F.sub(lambda m: str(vals.get(m[1]) or ("" if m[1] == "Details" else "—")), ln).rstrip()
        if not filled.strip():
            put()
        elif s.startswith("# "):
            put()
            out.append({"k": "h", "t": filled.strip()[2:]})
        else:
            para.append(filled)
    put()
    return out


def rupees(n) -> str:
    """Indian digit grouping."""
    if n is None:
        return "—"
    n = round(n)
    s = str(abs(n))
    if len(s) > 3:
        head, groups = s[:-3], []
        while head:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(groups + [s[-3:]])
    return f"{'-' if n < 0 else ''}₹{s}"


def _fonts(pdf):
    for reg, bold in (("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
                      ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if Path(reg).exists() and Path(bold).exists():
            pdf.add_font("body", "", reg)
            pdf.add_font("body", "B", bold)
            return "body", lambda s: s
    return "Helvetica", lambda s: s.replace("₹", "Rs. ").replace("–", "-").replace("—", "-").encode("latin-1", "replace").decode("latin-1")


def pdf(company: str, body: list, footer: str = "", statement: bool = False, profile: dict | None = None) -> bytes:
    """The IntelliBI letterhead (pdfbrand). If its fonts cannot be loaded the plain layout is used, so a document can always be downloaded."""
    try:
        from . import pdfbrand
        return pdfbrand.render(profile or pdfbrand.profile({}), body, footer, "", statement)
    except Exception:                                                    # noqa: BLE001 - never block a download
        import logging
        logging.getLogger("hrintel").warning("letterhead layout failed, plain layout used", exc_info=True)
        return plain_pdf(company, body, footer)


def plain_pdf(company: str, body: list, footer: str = "") -> bytes:
    from fpdf import FPDF

    class Doc(FPDF):
        def header(self):
            self.set_font(fam, "B", 13)
            self.set_text_color(7, 35, 74)
            self.cell(0, 8, enc(company.upper()), align="C", new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(3, 95, 255)
            self.set_line_width(0.6)
            self.line(self.l_margin, self.get_y() + 1, self.w - self.r_margin, self.get_y() + 1)
            self.set_draw_color(200, 208, 222)
            self.set_line_width(0.2)
            self.ln(6)

        def footer(self):
            self.set_y(-14)
            self.set_font(fam, "", 7.5)
            self.set_text_color(91, 107, 134)
            self.cell(0, 5, enc(f"{footer}{' · ' if footer else ''}Page {self.page_no()} of {{nb}}"), align="C")
    d = Doc(format="A4")
    fam, enc = _fonts(d)
    d.set_margins(20, 14, 20)
    d.set_auto_page_break(True, 18)
    d.add_page()
    for b in body:
        d.set_text_color(20, 30, 50)
        if b["k"] == "h":
            d.ln(1)
            d.set_font(fam, "B", 10.5)
            d.multi_cell(0, 5.6, enc(b["t"]), new_x="LMARGIN", new_y="NEXT")
        elif b["k"] == "p":
            d.set_font(fam, "", 10)
            d.multi_cell(0, 5.4, enc(b["t"]), new_x="LMARGIN", new_y="NEXT", align="L")
            d.ln(2.4)
        else:
            d.set_font(fam, "", 9)
            num, rows = set(b.get("num", [])), ([b["head"]] if b.get("head") else []) + b["rows"]
            n = max(len(r) for r in rows)
            with d.table(width=170, first_row_as_headings=bool(b.get("head")), line_height=5.6, padding=(0.6, 1.6), borders_layout="HORIZONTAL_LINES",
                         text_align=tuple("RIGHT" if i in num else "LEFT" for i in range(n)), col_widths=tuple(b.get("w") or [1] * n)) as t:
                for r in rows:
                    row = t.row()
                    for c in list(r) + [""] * (n - len(r)):
                        row.cell(enc(str(c)))
            d.ln(3)
    return bytes(d.output())


MAGIC = {b"%PDF": ("application/pdf", (".pdf",)), b"\x89PNG": ("image/png", (".png",)), b"\xff\xd8\xff": ("image/jpeg", (".jpg", ".jpeg")),
         b"PK\x03\x04": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", (".docx",))}


def check_file(name: str, data: bytes, pdf_only: bool = False) -> str:
    """The media type, decided by the content; the name must agree with it."""
    if not data or len(data) > 5_000_000:
        raise Refuse("Select a file up to 5 MB.", "file")
    for sig, (mime, ext) in MAGIC.items():
        if data.startswith(sig) and name.lower().endswith(ext) and (not pdf_only or mime.endswith("pdf")):
            return mime
    raise Refuse("Select a PDF file." if pdf_only else "Select a PDF, PNG, JPG or DOCX file.", "file")
