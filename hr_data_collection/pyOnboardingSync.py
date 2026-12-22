"""
================================================================================
 pyOnboardingSync - the Employee Onboarding Form responses -> HRIntel's Employee Master
================================================================================
 Source  : the Google Sheet "IntelliBI - Onboarding Responses" (filled by the Employee Onboarding Form), read-only,
           with this folder's Google service account (the attendance load's sign-in).   --csv FILE reads an export.
 Cleaning: spaces trimmed; names "First Last" in initcap (middle names dropped); designations in title case (SEO,
           HR, B2B kept); dates from the sheet's M/D/YYYY; mobile numbers as 10 digits; e-mails in lower case;
           "Na", "-", "unavailable" read as empty; Internship -> Intern.
 Output 1: output/real_data/HRIntel Employee Import.xlsx is rebuilt (nobody edits it by hand any more):
           the prepared rows (Biometric ID, CTC, PF, department, designation, joining date as confirmed by the owner)
           kept, empty values filled from the sheet, names from the sheet, plus new people once confirmed.
           Its "Review" sheet lists new people to confirm, doubtful matches, differences and what was left out.
 Output 2 (--apply, scheduled after each attendance load on the Office PC): the same rows into HRIntel's database.
           An employee already there gets ONLY empty fields filled (never an HR edit overwritten; differences are
           listed); a person not yet there is created; a doubtful match or an unconfirmed new person is never
           created. Inactive people (sheet "Is Active Employee" = N, or onboarding.inactive) are never created.
 Settings (config/config.yaml, names in config/config.local.yaml):
    onboarding.sheet_id; onboarding.inactive and onboarding.confirmed_new are set with --inactive "Name" / --confirm "Name"
 Left out on purpose: addresses, gender, Aadhaar / PAN / document links, education, experience, previous
           employers, offered CTC text, UPI ID (HRIntel has no protected place for them; the sheet keeps them).
 Usage   : python hr_data_collection\\pyOnboardingSync.py            (review: rebuilds the import file only)
           python hr_data_collection\\pyOnboardingSync.py --apply    (also writes into HRIntel)
           python hr_data_collection\\pyOnboardingSync.py --inactive "Full Name" --confirm "Full Name"
           python hr_data_collection\\pyOnboardingSync.py --check     (per employee: which fields HRIntel has, no values)
================================================================================
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import io
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "common"), str(ROOT / "hrintel_app")]
import _bootstrap  # noqa: E402,F401

import config_loader  # noqa: E402
from logging_utils import get_logger  # noqa: E402

SCRIPT = "pyOnboardingSync"
IMPORT_FILE = ROOT / "output" / "real_data" / "HRIntel Employee Import.xlsx"
BASE_FILE = ROOT / "output" / "onboarding" / "prepared_base.xlsx"      # the owner-confirmed rows, kept once
REPORT_FILE = ROOT / "output" / "onboarding" / "Onboarding sync report.xlsx"
EMPTY = {"", "na", "n/a", "-", "--", "nil", "none", "unavailable", "not applicable", "same", "."}
COMPANY_DOMAIN = "intellibiinnovationstechnologies.in"    # official e-mails; one on another domain is corrected to it
UPPER = {"seo", "hr", "b2b", "b2c", "it", "ceo", "cto", "coo", "cfo", "qa", "ui", "ux", "bd", "mis", "kt", "ai", "ml", "sem", "smm", "ppc"}

# sheet column -> HRIntel import column (only what HRIntel has a place for)
SHEET = {"Full Name (As per Government ID)": "Employee Name", "Date of Birth": "Date Of Birth", "Mobile Number": "Contact Number",
         "Personal Email ID": "Personal Email", "Official IntelliBI Email ID": "Official Email",
         "Emergency Contact Number": "Emergency Contact Number", "Emergency Contact Relationship": "Emergency Contact Relationship",
         "Joining Date": "Joining Date", "Designation": "Designation", "Department": "Department",
         "Reporting Manager Name": "Reporting Manager", "Employment Type": "Employment Type",
         "Bank Name": "Bank Name", "Account Number": "Account Number", "IFSC Code": "IFSC",
         "Last Working Day at IntelliBI": "Last Working Date"}
LEFT_OUT = ("addresses", "gender", "Aadhaar / PAN / document links", "education", "experience and previous employers",
            "offered CTC text", "UPI ID", "the sheet's own Employee ID (EMP0xx)")


# ── cleaning ──────────────────────────────────────────────────────────────────
def blank(v) -> str:
    s = re.sub(r"\s+", " ", str(v if v is not None else "")).strip()
    return "" if s.lower() in EMPTY else s


def word(w: str) -> str:
    return "-".join(p[:1].upper() + p[1:].lower() for p in w.split("-"))


def clean_name(v) -> str:
    """'  priya SURESH naik ' -> 'Priya Naik' (first and last name, initcap)."""
    parts = [p for p in re.split(r"[\s.]+", blank(v)) if p]
    if not parts:
        return ""
    parts = [parts[0], parts[-1]] if len(parts) > 1 else parts
    return " ".join(word(p) for p in parts)


def clean_title(v) -> str:
    s = blank(v)
    if not s:
        return ""
    return " ".join(w.upper() if w.lower().strip("()/,") in UPPER else word(w) for w in s.split(" "))


def clean_phone(v) -> str:
    d = re.sub(r"\D", "", blank(v))
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if len(d) == 10 else ""


def clean_email(v) -> str:
    s = blank(v).lower().replace(" ", "")
    return s if re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", s) else ""


def clean_date(v) -> str:
    s = blank(v)
    if not s:
        return ""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.strftime("%Y-%m-%d")
    s = s.split(" ")[0]
    for f in ("%m/%d/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            continue
    return ""


def clean_type(v) -> str:
    s = blank(v).lower()
    return "Intern" if s.startswith("intern") else "Contract" if s.startswith("contract") else "Full-Time" if s else ""


def clean_row(r: dict) -> dict:
    """One sheet response -> HRIntel import columns, cleaned. Values HRIntel has no place for are dropped here."""
    g = lambda k: r.get(k, "")  # noqa: E731
    out = {"Employee Name": clean_name(g("Full Name (As per Government ID)")), "Date Of Birth": clean_date(g("Date of Birth")),
           "Contact Number": clean_phone(g("Mobile Number")), "Personal Email": clean_email(g("Personal Email ID")),
           "Official Email": clean_email(g("Official IntelliBI Email ID")) or clean_email(g("Email Address")),
           "Emergency Contact Number": clean_phone(g("Emergency Contact Number")),
           "Emergency Contact Relationship": clean_title(g("Emergency Contact Relationship")),
           "Joining Date": clean_date(g("Joining Date")), "Designation": clean_title(g("Designation")),
           "Department": clean_title(g("Department")), "Reporting Manager": clean_name(g("Reporting Manager Name")),
           "Employment Type": clean_type(g("Employment Type")), "Bank Name": clean_title(g("Bank Name")),
           "Account Number": re.sub(r"\D", "", blank(g("Account Number"))), "IFSC": blank(g("IFSC Code")).upper().replace(" ", ""),
           "Last Working Date": clean_date(g("Last Working Day at IntelliBI"))}
    if out["IFSC"] and not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", out["IFSC"]):
        out["IFSC"] = ""
    out["_active"] = blank(g("Is Active Employee (Y/N)")).upper()[:1] != "N"
    out["_full"] = blank(g("Full Name (As per Government ID)"))
    return out


# ── reading ───────────────────────────────────────────────────────────────────
AGAIN = ("Download it again in Google Sheets (File > Download > Comma-separated values) and do not open it in Excel "
         "before running this script.")


def read_csv(path: str) -> list:
    """A CSV exactly as Google Sheets gives it. A file saved again by Excel is refused: Excel rewrites the encoding and can
    turn long numbers (account numbers, mobiles) into 1.23E+13 or round them."""
    path = str(path or "").strip().strip('"')
    if not path:
        raise SystemExit("No CSV file was given (--csv is empty). Check that the onboarding CSV is in Downloads. " + AGAIN)
    if not os.path.isfile(path):
        raise SystemExit(f"The CSV file was not found: {path}")
    data = open(path, "rb").read()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SystemExit("This CSV is not the file Google Sheets gives: it was saved again in another program (probably "
                         "Excel), which can damage account numbers, mobile numbers and dates. " + AGAIN) from None
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    if not rows or "Full Name (As per Government ID)" not in (rows[0].keys()):
        raise SystemExit("This CSV is not the onboarding response sheet (no column 'Full Name (As per Government ID)'). " + AGAIN)
    for col in ("Account Number", "Mobile Number", "Alternative Mobile Number", "Emergency Contact Number"):
        bad = [i + 2 for i, r in enumerate(rows) if re.fullmatch(r"\s*-?\d+(\.\d+)?[eE][+-]?\d+\s*", r.get(col) or "")]
        if bad:
            raise SystemExit(f"The column '{col}' has numbers written like 1.23E+13 (rows {', '.join(map(str, bad[:5]))}), so "
                             f"digits are lost. " + AGAIN)
    return rows


def read_sheet(sheet_id: str) -> list:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    sa = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "")
    if not sa or not os.path.exists(sa):
        raise SystemExit(f"No Google service-account key at {sa or 'credentials/service_account.json'}, so the sheet cannot be "
                         "read directly. Download the sheet as CSV and run with --csv <file>.")
    who = str(config_loader.get("google_drive.impersonate", "") or "")
    creds = service_account.Credentials.from_service_account_file(sa, scopes=["https://www.googleapis.com/auth/drive"])
    if who:
        creds = creds.with_subject(who)
    sheets = build("sheets", "v4", credentials=creds, cache_discovery=False)
    meta = sheets.spreadsheets().get(spreadsheetId=sheet_id, fields="sheets.properties.title").execute()
    for tab in [t["properties"]["title"] for t in meta["sheets"]]:     # the tab the form writes to
        grid = sheets.spreadsheets().values().get(spreadsheetId=sheet_id, range=f"'{tab}'").execute().get("values", [])
        if grid and "Full Name (As per Government ID)" in [h.strip() for h in grid[0]]:
            break
    else:
        raise SystemExit("No tab of the onboarding sheet has the column 'Full Name (As per Government ID)'.")
    head = [h.strip() for h in grid[0]]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in grid[1:]]


def read_book(path: Path) -> tuple:
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True, data_only=True).worksheets[0]
    grid = [list(r) for r in ws.iter_rows(values_only=True)]
    head = [str(h or "").strip() for h in grid[0]]
    rows = []
    for r in grid[1:]:
        if any(v not in (None, "") for v in r):
            rows.append({h: _cell(v) for h, v in zip(head, r) if h})
    return head, rows


def made_here(path: Path) -> bool:
    from openpyxl import load_workbook
    return "Review" in load_workbook(path, read_only=True).sheetnames


def _cell(v) -> str:
    if isinstance(v, (dt.date, dt.datetime)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return "" if v is None else str(v).strip()


# ── matching ──────────────────────────────────────────────────────────────────
def keys(r: dict) -> set:
    k = set()
    for f in ("Official Email", "Personal Email"):
        if r.get(f):
            k.add("e:" + r[f].lower())
    if r.get("Contact Number"):
        k.add("p:" + clean_phone(r["Contact Number"]))
    return k


def match(person: dict, pool: list) -> tuple:
    """(row, 'sure' | 'doubtful') or (None, ''). E-mail or mobile = sure; same first and last name = sure;
    a shared first or last name only = doubtful (listed, never merged)."""
    ks = keys(person)
    hits = [p for p in pool if ks & keys(p)]
    if len(hits) == 1:
        return hits[0], "sure"
    n = clean_name(person.get("_full") or person.get("Employee Name"))
    same = [p for p in pool if clean_name(p.get("Employee Name")) == n]
    if len(same) == 1:
        return same[0], "sure"
    mine = set(re.split(r"\s+", (person.get("_full") or person.get("Employee Name") or "").lower())) - {""}
    near = [p for p in pool if len(mine & (set(str(p.get("Employee Name", "")).lower().split()) - {""})) >= 1]
    return (near[0], "doubtful") if len(near) == 1 else (None, "")


def merge(base: list, sheet: list, inactive: set, confirmed: set) -> tuple:
    """-> (rows for HRIntel, review lines). Base (owner-confirmed) values win; the sheet fills empty ones."""
    rows = [dict(b) for b in base]
    review = []
    for s in sheet:
        if not s["Employee Name"]:
            continue
        name = s["Employee Name"]
        out = not s["_active"] or name.lower() in inactive or clean_name(s["_full"]).lower() in inactive
        row, how = match(s, rows)
        if how == "doubtful":
            review.append(("Doubtful match - not merged", name, f"looks like {row['Employee Name']}; give both the same e-mail or mobile to link them"))
            continue
        if row is not None:
            if out:
                review.append(("Inactive in the sheet", name, "already among the employees: set Relieved with the last working date in HRIntel if right"))
            for col, v in s.items():
                if col.startswith("_") or col == "Employee Name" or not v:
                    continue
                if not row.get(col):
                    row[col] = v
                elif str(row[col]).strip().lower() != v.lower() and col not in ("Account Number",):
                    review.append(("Kept the confirmed value", name, f"{col}: kept '{row[col]}', the sheet says '{v}'"))
            continue
        if out:
            review.append(("Inactive - not added", name, "Is Active Employee = N or listed as inactive"))
            continue
        if name.lower() not in confirmed:
            review.append(("New person - confirm first", name, "add the name to onboarding.confirmed_new to add them; missing: "
                           + ", ".join(c for c in ("Department", "Biometric ID", "Annual CTC", "Reporting Manager") if not s.get(c))))
            continue
        new = {k: v for k, v in s.items() if not k.startswith("_")}
        new.setdefault("Branch", base[0].get("Branch", "") if base else "")
        if not new.get("Department"):
            review.append(("New person - Department needed", name, "HRIntel needs a department: add it in the sheet"))
            continue
        rows.append(new)
        review.append(("New person added", name, "missing: " + (", ".join(c for c in ("Biometric ID", "Annual CTC", "Reporting Manager") if not new.get(c)) or "nothing")))
    for b in rows:                                                       # every name as First Last
        n = clean_name(b.get("Employee Name"))
        if n and n != b.get("Employee Name"):
            review.append(("Name changed to First Last", b.get("Employee Name", ""), n))
            b["Employee Name"] = n
    for b in rows:
        if not b.get("Official Email") and not b.get("Personal Email"):
            review.append(("No e-mail for the login", b.get("Employee Name", ""), "add the official e-mail in the sheet"))
    return rows, review


# ── writing ───────────────────────────────────────────────────────────────────
def write_import(path: Path, head: list, rows: list, review: list, filled: list = ()) -> None:
    from openpyxl import Workbook
    sys.path.insert(0, str(ROOT / "hrintel_app"))
    from hrintel.employee_import import COLUMNS
    cols = list(COLUMNS)
    wb = Workbook()
    ws = wb.active
    ws.title = "Employees"
    ws.append(cols)
    for r in rows:
        ws.append([r.get(c, "") for c in cols])
    for row in ws.iter_rows(min_row=1):
        for cell in row:
            cell.number_format = "@"
    rv = wb.create_sheet("Review")
    rv.append(["What", "Who", "Detail"])
    for line in review:
        rv.append(list(line))
    rv.append(["Left out on purpose", "", ", ".join(LEFT_OUT)])
    for w, c in zip((34, 28, 110), "ABC"):
        rv.column_dimensions[c].width = w
    if filled:
        ck = wb.create_sheet("Check")
        ck.append(["Employee", "Employee ID", "Filled", "Missing"])
        for line in filled:
            ck.append(list(line))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.xlsx")
    wb.save(tmp)
    os.replace(tmp, path)


def apply(rows: list, log) -> list:
    """Into HRIntel's database: empty fields of existing employees filled, the others created. Returns review lines."""
    from sqlalchemy import select, update
    from hrintel import employee_import
    from hrintel.access import Ctx
    from hrintel.schema import app_user, employee, employee_sensitive, open_engine
    from hrintel.security import Keys
    from hrintel.service import SENSITIVE, emp_save, sensitive_save
    cfg = config_loader.get("hrintel", {}) or {}
    (ROOT / "data").mkdir(exist_ok=True)
    engine = open_engine(cfg.get("database_url") or f"sqlite:///{(ROOT / 'data' / 'hrintel.db').as_posix()}")
    col = employee_import.COLUMNS                                      # import column -> field
    review, new_rows = [], []
    with engine.begin() as c:
        me = {"id": "SYNC", "name": "Onboarding Form sync"}
        x = Ctx(c, me, ["HR Head", "Super Admin"], Keys(ROOT / "credentials"), cfg)   # the server's own keys
        people = list(x.people.values())
        as_rows = [{"Employee Name": e["name"], "Official Email": e["email"], "Personal Email": e["personal_email"],
                    "Contact Number": e["phone"], "_id": e["id"], "_bio": e["bio"] or ""} for e in people]
        def boss_id(name: str) -> str:
            """'IntelliBI Director' = the Director's own HRIntel login (the first login), else an employee by name."""
            n = name.strip().lower()
            if not n:
                return ""
            if n in ("intellibi director", "director"):
                ids = [u for u, roles in c.execute(select(app_user.c.emp_id, app_user.c.roles)) if "Director" in str(roles).split(",")]
                return ids[0] if len(ids) == 1 else ("IBI-0001" if c.execute(select(employee.c.id).where(employee.c.id == "IBI-0001")).first() else "")
            ids = [i for i, nm in c.execute(select(employee.c.id, employee.c.name)) if nm.lower() == n or clean_name(nm).lower() == clean_name(name).lower()]
            return ids[0] if len(ids) == 1 else ""

        later = []                                                       # managers: after everybody exists
        for r in rows:
            hit = [p for p in as_rows if r.get("Biometric ID") and p["_bio"] == str(r["Biometric ID"])]
            p, how = (hit[0], "sure") if hit else match(r, as_rows)
            if how == "doubtful":
                review.append(("Doubtful match in HRIntel - skipped", r["Employee Name"], f"looks like {p['Employee Name']} ({p['_id']})"))
                continue
            if p is None:
                new_rows.append(r)
                continue
            e = x.people[p["_id"]]
            if r.get("Reporting Manager"):
                later.append((e["id"], r["Reporting Manager"]))
            fill = {}
            for k, v in r.items():
                f = col.get(k)
                if not f or f in SENSITIVE or f in ("ctc", "opening", "opening_on", "pf_on", "mgr", "status") or not str(v).strip():
                    continue
                if not (e.get(f) or ""):
                    fill[f] = str(v).strip()
                elif str(e.get(f)).strip().lower() != str(v).strip().lower() and f != "name":
                    review.append(("HRIntel value kept", e["name"], f"{k}: HRIntel has '{e.get(f)}', the sheet says '{v}'"))
            new_mail = str(r.get("Official Email") or "").strip().lower()
            if e.get("email") and new_mail.endswith("@" + COMPANY_DOMAIN) and not e["email"].endswith("@" + COMPANY_DOMAIN) \
                    and new_mail != e["email"]:                          # a wrong official address (.com, a Gmail) is corrected
                fill["email"] = new_mail
                if c.execute(select(app_user.c.emp_id).where(app_user.c.email == new_mail, app_user.c.emp_id != e["id"])).first():
                    fill.pop("email")
                    review.append(("Not filled", e["name"], "Official Email: the .in address is another person's login"))
                else:
                    c.execute(update(app_user).where(app_user.c.emp_id == e["id"]).values(email=new_mail))   # the login follows
                    review.append(("Official Email corrected", e["name"], f"{e['email']} -> {new_mail}"))
            if r.get("Employee Name") and e["name"] != r["Employee Name"] and clean_name(e["name"]) == r["Employee Name"]:
                fill["name"] = r["Employee Name"]                       # the same person, written First Last
            if fill:
                try:
                    emp_save(x, dict(fill, id=e["id"]))
                    review.append(("Filled in HRIntel", e["name"], ", ".join(k for k, v in employee_import.COLUMNS.items() if v in fill) or "name"))
                except Exception as ex:  # noqa: BLE001
                    review.append(("Not filled", e["name"], str(ex)))
            have = c.execute(select(employee_sensitive).where(employee_sensitive.c.emp_id == e["id"])).mappings().first() or {}
            sens = {f: str(r.get(k) or "").strip() for k, f in employee_import.COLUMNS.items() if f in SENSITIVE and str(r.get(k) or "").strip() and not have.get(f)}
            if sens:
                sensitive_save(x, dict(sens, id=e["id"]))
                review.append(("Bank details stored (protected)", e["name"], ", ".join(sens)))
        if new_rows:
            for r in new_rows:                                           # the Director by their login, others by name
                if str(r.get("Reporting Manager") or "").strip().lower() in ("intellibi director", "director"):
                    r["Reporting Manager"] = boss_id(r["Reporting Manager"])
            book = io.BytesIO()
            write_import_bytes(book, new_rows)
            sp = c.begin_nested()
            res = employee_import.run(x, {"data": base64.b64encode(book.getvalue()).decode(), "file": "sync.xlsx", "commit": True}, sp)
            for s in res["rows"] if res["saved"] else []:
                review.append(("Created in HRIntel", s["name"], s["id"] + (" - " + s["warn"] if s["warn"] else "")))
            for er in res["errors"]:
                review.append(("Not created", er["name"], er["error"]))
        if later:
            x = Ctx(c, me, ["HR Head", "Super Admin"], Keys(ROOT / "credentials"), cfg)   # sees the new people
            for eid, boss in later:
                e, b = x.people.get(eid), boss_id(boss)
                if not e:
                    continue
                if not b:
                    review.append(("Reporting Manager not found", e["name"], f"'{boss}': set it in HRIntel"))
                elif not e.get("mgr") and b != eid:
                    try:
                        emp_save(x, dict(mgr=b, id=eid))
                        review.append(("Filled in HRIntel", e["name"], f"Reporting Manager: {x.people[b]['name']}"))
                    except Exception as ex:  # noqa: BLE001
                        review.append(("Not filled", e["name"], f"Reporting Manager: {ex}"))
                elif e.get("mgr") and e["mgr"] != b:
                    review.append(("HRIntel value kept", e["name"], f"Reporting Manager: HRIntel has {x.people.get(e['mgr'], {}).get('name', e['mgr'])}, the file says {boss}"))
    log.info(f"HRIntel: {sum(1 for r in review if r[0] == 'Created in HRIntel')} created, "
             f"{sum(1 for r in review if r[0] == 'Filled in HRIntel')} filled, {sum(1 for r in review if r[0].startswith(('Not', 'Doubtful')))} need a look")
    return review


CHECK = (("Official Email", "email"), ("Personal Email", "personal_email"), ("Contact Number", "phone"), ("Date Of Birth", "dob"),
         ("Biometric ID", "bio"), ("Reporting Manager", "mgr"), ("Department", "dept"), ("Designation", "desig"),
         ("Emergency Contact Name", "emg_name"), ("Emergency Contact Relationship", "emg_rel"), ("Emergency Contact Number", "emg_phone"))
SENS_CHECK = (("Bank Name", "bank_name"), ("Account Number", "bank_account"), ("IFSC", "ifsc"), ("PAN", "pan"), ("UAN", "uan"),
              ("PF Number", "pf_no"), ("ESIC", "esic"))


def check(log) -> list:
    """Per active employee in HRIntel: which fields are filled and which are missing. Field names only, never values."""
    from sqlalchemy import select
    from hrintel.schema import employee, employee_salary, employee_sensitive, open_engine, pay_profile
    cfg = config_loader.get("hrintel", {}) or {}
    db = ROOT / "data" / "hrintel.db"
    if not cfg.get("database_url") and not db.exists():
        log.info("Check: HRIntel has no database here yet")
        return []
    out = []
    with open_engine(cfg.get("database_url") or f"sqlite:///{db.as_posix()}").connect() as c:
        sens = {r["emp_id"]: r for r in c.execute(select(employee_sensitive)).mappings()}
        ctc = {r for r, in c.execute(select(employee_salary.c.emp_id))}
        pf = {r for r, in c.execute(select(pay_profile.c.emp_id))}
        for e in c.execute(select(employee).where(employee.c.status != "Relieved").order_by(employee.c.id)).mappings():
            have, miss = [], []
            for label, f in CHECK:
                (have if e[f] else miss).append(label)
            for label, f in SENS_CHECK:
                (have if (sens.get(e["id"]) or {}).get(f) else miss).append(label)
            (have if e["id"] in ctc else miss).append("Annual CTC")
            (have if e["id"] in pf else miss).append("PF Deducted")
            out.append((e["name"], e["id"], len(have), ", ".join(miss) or "nothing"))
    log.info(f"Check: {len(out)} employee(s) in HRIntel (fields filled of {len(CHECK) + len(SENS_CHECK) + 2}; missing)")
    for n, i, k, m in out:
        log.info(f"  {n} ({i}): {k} filled; missing: {m}")
    return out


def hrintel_people() -> list:
    """HRIntel's employees as import rows (name, e-mails, mobile, Biometric ID), for matching."""
    from sqlalchemy import select
    from hrintel.schema import employee, open_engine
    cfg = config_loader.get("hrintel", {}) or {}
    db = ROOT / "data" / "hrintel.db"
    if not cfg.get("database_url") and not db.exists():
        return []
    with open_engine(cfg.get("database_url") or f"sqlite:///{db.as_posix()}").connect() as c:
        return [{"Employee Name": e["name"], "Official Email": e["email"], "Personal Email": e["personal_email"],
                 "Contact Number": e["phone"], "Biometric ID": e["bio"] or "", "Department": e["dept"], "Designation": e["desig"],
                 "Joining Date": e["doj"], "Branch": e["branch"], "Employment Type": e["type"]}
                for e in c.execute(select(employee)).mappings() if e["id"] != "SYNC"]


def write_import_bytes(out, rows: list) -> None:
    from openpyxl import Workbook
    from hrintel.employee_import import COLUMNS
    wb = Workbook()
    ws = wb.active
    ws.append(list(COLUMNS))
    for r in rows:
        ws.append([r.get(c, "") for c in COLUMNS])
    wb.save(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Employee Onboarding Form responses -> HRIntel Employee Master.")
    ap.add_argument("--csv", help="read an export of the response sheet instead of Google Sheets")
    ap.add_argument("--apply", action="store_true", help="also write into HRIntel's database")
    ap.add_argument("--inactive", action="append", default=[], metavar="NAME", help="remember a person as inactive (never added)")
    ap.add_argument("--check", action="store_true", help="show, per employee in HRIntel, which fields are filled (no values)")
    ap.add_argument("--confirm", action="append", default=[], metavar="NAME", help="remember a new person as confirmed (added on --apply)")
    a = ap.parse_args(argv)
    log = get_logger(SCRIPT)
    for key, names in (("inactive", a.inactive), ("confirmed_new", a.confirm)):
        if names:                                                        # kept in config.local.yaml (not in git)
            have = list(config_loader.get(f"onboarding.{key}", []) or [])
            now = have + [n for n in dict.fromkeys(x.strip() for x in names) if n and n not in have]
            config_loader.save_local(f"onboarding.{key}", now)
            log.info(f"onboarding.{key}: {', '.join(now)}")
    o = config_loader.get("onboarding", {}) or {}
    inactive = {str(n).strip().lower() for n in o.get("inactive") or []} | {clean_name(n).lower() for n in o.get("inactive") or []}
    confirmed = {clean_name(n).lower() for n in o.get("confirmed_new") or []}

    raw = read_csv(a.csv) if a.csv is not None else read_sheet(str(o.get("sheet_id") or ""))
    sheet = [clean_row(r) for r in raw]
    sheet = [s for s in sheet if s["Employee Name"]]
    log.info(f"{len(sheet)} response(s) read")

    # the owner-confirmed rows: the prepared import file (output\real_data, or the newest download), kept in
    # output\onboarding; a newer prepared file (for example a corrected one from Drive) replaces it
    found = [f for f in [IMPORT_FILE] if f.exists() and not made_here(f)]   # not the file this script rebuilds here
    found += list((Path.home() / "Downloads").glob("HRIntel Employee Import*.xlsx"))   # a download is always taken
    newest = max(found, key=lambda f: f.stat().st_mtime, default=None)
    if newest and (not BASE_FILE.exists() or newest.stat().st_mtime > BASE_FILE.stat().st_mtime):
        BASE_FILE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(newest, BASE_FILE)
        log.info(f"Prepared employees taken from {newest}")
    base = read_book(BASE_FILE)[1] if BASE_FILE.exists() else []
    for e in hrintel_people() if a.apply else []:                       # people already in HRIntel are known, not new
        if match(e, base)[1] != "sure":
            base.append(dict(e, _db=True))
    rows, review = merge(base, sheet, inactive, confirmed)
    write_import(IMPORT_FILE, [], [r for r in rows if not r.get("_db")], review)
    log.info(f"Import file rebuilt: {len(rows)} employee(s), {len(review)} review line(s)")
    if a.apply:
        review += apply(rows, log)
    filled = check(log) if (a.apply or a.check) else []
    write_import(REPORT_FILE, [], [r for r in rows if not r.get("_db")], review, filled)
    for w in sorted({r[0] for r in review}):
        log.info(f"  {w}: {sum(1 for r in review if r[0] == w)}")
    log.info(f"===== {SCRIPT} end: OK =====")
    return 0


if __name__ == "__main__":
    sys.exit(main())
