"""What a new HRIntel database starts with: the rule master, leave types, the General shift and holiday drafts."""
from __future__ import annotations

from sqlalchemy import func, insert, select

from . import clock
from .schema import holiday, holiday_cal, leave_type, rule, rule_version, setting, shift

FROM = "2026-10-01"
BRIEF, LETTER, BIO = "Approved HRIntel proposal", "Existing offer letters", "Biometric shift \"General\""
SAMPLE = "Sample value. Awaiting your rule"
A, DR = "Active", "Draft"
# id, name, category, key, number, text or format, status, source
RULES = [
    ("R-SHF-001", "Shift Timing – General", "Shift", "", None, "10:00 to 19:00", A, f"{LETTER}; {BIO}"),
    ("R-SHF-002", "Weekly Off", "Shift", "", None, "Sunday", A, BRIEF),
    ("R-ATT-001", "Grace Period", "Attendance", "grace", 10, "{n} minutes", A, BIO),
    ("R-ATT-002", "Required Working Hours Per Day", "Attendance", "hoursPerDay", 9, "{n} hours", A, BRIEF),
    ("R-ATT-003", "Required Working Hours Per Week", "Attendance", "hoursPerWeek", 54, "{n} hours", A, BRIEF),
    ("R-ATT-004", "Half-Day Criteria", "Attendance", "halfDayBelow", 270, "Below {n} minutes worked", DR, SAMPLE),
    ("R-ATT-005", "Missing Punch Treatment", "Attendance", "", None, "Half day until regularized", A, BRIEF),
    ("R-PAY-001", "Daily Shortfall Tolerance", "Payroll", "tolMin", 15, "{n} minutes", A, BRIEF),
    ("R-PAY-002", "Tolerated Shortfalls Per Week", "Payroll", "tolPerWeek", 1, "{n} instance(s)", A, BRIEF),
    ("R-PAY-003", "Shortfall Fine (Second Instance Onwards)", "Payroll", "fine", 100, "₹{n} per day", A, BRIEF),
    ("R-PAY-004", "Hourly Deduction Rounding", "Payroll", "", None, "Round up to the next full hour", A, BRIEF),
    ("R-PAY-005", "Hourly Rate Basis", "Payroll", "", None, "Monthly gross ÷ (pay days × hours per day)", DR, "Assumed. Awaiting your rule"),
    ("R-PAY-006", "Monthly Shortfall Escalation Threshold", "Payroll", "esc", 5, "More than {n} instances", A, BRIEF),
    ("R-PAY-007", "Pay Days Basis", "Payroll", "payDays", 30, "{n} days", DR, "Practice in the November 2026 salary sheet. To be confirmed"),
    ("R-LVE-001", "Earned Leave Accrual", "Leave", "elPerMonth", 1.5, "{n} days per month", A, BRIEF),
    ("R-LVE-002", "Monthly Leave Credit Date", "Leave", "", None, "1st of each month", DR, SAMPLE),
    ("R-LVE-003", "Carry-Forward Limit", "Leave", "", None, "Not set", DR, "Awaiting your rule"),
    ("R-REG-001", "Maximum Regularization Requests Per Month", "Regularization", "regMax", 3, "{n} requests", DR, SAMPLE),
    ("R-REG-002", "Request Submission Deadline", "Regularization", "regDays", 3, "{n} working days", DR, SAMPLE),
    ("R-PRB-001", "Probation Duration", "Probation", "probMonths", 6, "{n} months", A, LETTER),
    ("R-OFB-001", "Notice Period", "Offboarding", "noticeDays", 60, "{n} days", A, LETTER),
    ("R-APR-001", "Leave Approval – Level 1", "Approvals", "", None, "Reporting Manager", A, BRIEF),
    ("R-NTF-001", "Late Arrival Alert Recipients", "Notifications", "", None, "Employee (To), Reporting Manager (Cc), HR (Cc)", DR, "To be confirmed"),
]
LEAVE = [("EL", "Earned Leave", "1.5 days per month (18 per year)", A, True), ("LWP", "Leave Without Pay", "Unpaid; deducted in payroll", A, False),
         ("CL", "Casual Leave", "Pending policy", DR, True), ("SL", "Sick Leave", "Pending policy", DR, True),
         ("CO", "Compensatory Off", "Earned by approved work on a holiday (Rules R-CMP-001 to 003)", A, True), ("ML", "Maternity Leave", "As per applicable law", DR, True),
         ("PTL", "Paternity Leave", "Pending policy", DR, True), ("BL", "Bereavement Leave", "Pending policy", DR, True),
         ("MRL", "Marriage Leave", "Pending policy", DR, True), ("OSL", "Other Special Leave", "Pending policy", DR, True)]


# The company's own list, confirmed on 22 Dec 2026. Festival dates from the Maharashtra calendars; Ramzan-Id depends on the moon.
COMPANY_YEARS = {2026: [("New Year", "01-01", "Company"), ("Republic Day", "01-26", "National"), ("Ramzan-Id (Id-ul-Fitr)", "03-21", "Festival"),
                        ("May Day / Maharashtra Day", "05-01", "National / State"), ("Independence Day", "08-15", "National"),
                        ("Ganesh Chaturthi", "09-14", "Festival"), ("Gandhi Jayanti", "10-02", "National"), ("Dussehra", "10-20", "Festival"),
                        ("Diwali (Lakshmi Puja)", "11-08", "Festival"), ("Christmas", "12-25", "Festival")],
                 2027: [("New Year", "01-01", "Company"), ("Republic Day", "01-26", "National"), ("Ramzan-Id (Id-ul-Fitr)", "03-10", "Festival"),
                        ("May Day / Maharashtra Day", "05-01", "National / State"), ("Independence Day", "08-15", "National"),
                        ("Ganesh Chaturthi", "09-04", "Festival"), ("Gandhi Jayanti", "10-02", "National"), ("Dussehra", "10-09", "Festival"),
                        ("Diwali (Lakshmi Puja)", "10-29", "Festival"), ("Christmas", "12-25", "Festival")]}


def placeholder_rows(year: int) -> set:
    """The rows add_year writes for a year without a company list: national days and 'to be decided' festivals."""
    return {(n, f"{year}-{md}") for n, md in (("Republic Day", "01-26"), ("Maharashtra Day", "05-01"), ("Independence Day", "08-15"),
                                               ("Gandhi Jayanti", "10-02"))} | {(f"Festival Holiday {i} (to be decided)", "") for i in range(1, 5)}


def fill_company_years(c) -> int:
    """A draft year that still holds only the placeholder rows gets the company's list. A row someone typed, or a
    calendar sent for review or published, is never changed."""
    n = 0
    for year, days in COMPANY_YEARS.items():
        cal = c.execute(select(holiday_cal).where(holiday_cal.c.year == year)).mappings().first()
        if not cal or cal["stage"]:
            continue
        have = {(r.name, r.d) for r in c.execute(select(holiday.c.name, holiday.c.d).where(holiday.c.year == year))}
        if have and have == placeholder_rows(year):
            c.execute(holiday.delete().where(holiday.c.year == year))
            c.execute(insert(holiday), [dict(year=year, name=nm, d=f"{year}-{md}", type=t, mand="Mandatory") for nm, md, t in days])
            n += 1
    return n


def add_year(c, year: int) -> None:
    if c.execute(select(holiday_cal.c.year).where(holiday_cal.c.year == year)).first():
        return
    c.execute(insert(holiday_cal).values(year=year, stage=0))
    if year in COMPANY_YEARS:
        c.execute(insert(holiday), [dict(year=year, name=n, d=f"{year}-{md}", type=t, mand="Mandatory") for n, md, t in COMPANY_YEARS[year]])
        return
    rows = [("Republic Day", "01-26", "National"), ("Maharashtra Day", "05-01", "National / State"),
            ("Independence Day", "08-15", "National"), ("Gandhi Jayanti", "10-02", "National")]
    c.execute(insert(holiday), [dict(year=year, name=n, d=f"{year}-{md}", type=t, mand="Mandatory") for n, md, t in rows] +
              [dict(year=year, name=f"Festival Holiday {i} (to be decided)", d="", type="Festival", mand="Mandatory")
               for i in range(1, 5)])


def run(c) -> None:
    """Idempotent: only an empty database is filled."""
    if c.execute(select(func.count()).select_from(rule)).scalar():
        return
    at = clock.stamp()
    for rid, name, cat, key, num, txt, st, src in RULES:
        c.execute(insert(rule).values(id=rid, name=name, cat=cat, key=key, fmt=txt if key else "", src=src))
        c.execute(insert(rule_version).values(rule_id=rid, ver=1 if st == A else 0, scope="Organization", target="", num=num,
                                              text="" if key else txt, prio=10, eff=FROM, till="", status=st, at=at,
                                              reason="Loaded with HRIntel from the approved proposal" if st == A else "Sample value until the rule is decided"))
    c.execute(insert(leave_type), [dict(code=a, name=b, basis=x, status=s, paid=p, sort=i) for i, (a, b, x, s, p) in enumerate(LEAVE)])
    c.execute(insert(shift).values(code="GEN", name="General", start_m=600, end_m=1140, brk=0, off_days="6", eff=FROM, till="",
                                   status="Active", note="Existing offer letters"))
    y = int(clock.today()[:4])
    add_year(c, y)
    add_year(c, y + 1)
    c.execute(insert(setting).values(k="schema", v="1"))
