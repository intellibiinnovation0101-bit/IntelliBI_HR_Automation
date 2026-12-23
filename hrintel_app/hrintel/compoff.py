"""
Comp off for work on a holiday.

`scan` finds everyone with a punch-in and a punch-out on a published, mandatory holiday and raises one request per
person and holiday; the reporting manager approves it (Configuration > Approval Workflows can add levels). Approval
credits the days at once. They are used through Apply For Leave, the days that expire first first, and lapse after the
validity in the rules. The balance is always the sum of these records; Earned Leave is a separate ledger.
"""
from __future__ import annotations

from sqlalchemy import delete, insert, select, update

from . import clock, flow
from .access import Ctx, Refuse
from .attendance import Shifts, coverage, get_setting, holidays, put_setting
from .rules import Rules
from .schema import approval_step, attendance_day, comp_off, comp_use, leave_app, leave_type
from .service import audit, next_id, one

FROM = "2027-01-01"                     # HRIntel is in use for everyone from here on
SOURCE = "Approved proposal: attendance concessions and holiday comp off, 23 Dec 2026"
RULES = [("R-CMP-001", "Comp Off For A Worked Holiday", "compDays", 2, "{n} days"),
         ("R-CMP-002", "Hours For The Full Comp Off", "compFull", 8, "{n} hours, half of the days from the half-day limit"),
         ("R-CMP-003", "Comp Off Validity", "compValid", 60, "{n} days from approval")]
PENDING, APPROVED, REJECTED, NONE = "Pending Approval", "Approved", "Rejected", "Not Eligible"


def activate(c) -> None:
    """On every start: an existing database gets the active leave type and the first holiday that counts."""
    c.execute(update(leave_type).where(leave_type.c.code == "CO", leave_type.c.status == "Draft").values(
        status="Active", basis="Earned by approved work on a holiday (Rules R-CMP-001 to 003)"))
    if not get_setting(c, "compoff_from"):
        put_setting(c, "compoff_from", FROM)


def earned(mins: int, v: dict) -> float:
    if mins >= v["compFull"] * 60:
        return v["compDays"]
    return v["compDays"] / 2 if mins >= v["halfDayBelow"] else 0


def _title(r: dict, name: str) -> str:
    return f"{r['id']} · {name} · worked on {r['name']}, {r['d']} · {r['days']:g} day(s)"


def scan(c, cfg: dict) -> int:
    """Raises the requests of worked holidays and keeps the hours of earlier ones in step with approved corrections.
    A holiday is judged once punches of the day after it could have been read. Returns how many were raised."""
    H, cover, n = holidays(c), coverage(c), 0
    start = get_setting(c, "compoff_from") or FROM
    days = [d for d in H if start <= d < cover[:10] and d < clock.today()]
    if not days:
        return 0
    x = Ctx(c, dict(id="", name="HRIntel", dept=""), [], None, cfg)
    R, S = Rules(c), Shifts(c)
    have = {(r["emp_id"], r["d"]): dict(r) for r in c.execute(select(comp_off)).mappings()}
    for a in c.execute(select(attendance_day).where(attendance_day.c.d.in_(days)).order_by(attendance_day.c.d, attendance_day.c.emp_id)).mappings():
        e, old = x.people[a["emp_id"]], have.get((a["emp_id"], a["d"]))
        both = a["in_m"] is not None and a["out_m"] is not None
        mins = a["eff"] if both else 0
        if old and old["mins"] == mins:
            continue
        qty = earned(mins, R.values(a["d"], S.at(e, a["d"]))) if both else 0
        if old:
            _correct(x, old, mins, qty)
        elif qty and e["status"] != "Relieved":
            r = dict(id=next_id(c, comp_off, "CO"), emp_id=e["id"], d=a["d"], name=H[a["d"]], mins=mins, days=qty, status=PENDING, on=clock.today())
            n += _ask(x, r, e, True)
    return n


def _ask(x: Ctx, r: dict, e: dict, new: bool) -> int:
    try:
        flow.start(x, "compoff", r["id"], _title(r, e["name"]), emp=e["id"])
    except Refuse:                       # nobody else could approve it yet: tried again with the next refresh
        return 0
    if new:
        x.c.execute(insert(comp_off).values(**r))
    else:
        x.c.execute(update(comp_off).where(comp_off.c.id == r["id"]).values(status=PENDING, mins=r["mins"], days=r["days"], on=clock.today()))
    audit(x, "Raised comp off request", f"Comp Off {r['id']}", now=f"{r['days']:g} day(s) · {r['name']} · {r['d']}", emp=e["id"])
    return 1


def _correct(x: Ctx, r: dict, mins: int, qty: float) -> None:
    """The hours of the holiday changed through an approved attendance correction."""
    c, mine, e = x.c, comp_off.c.id == r["id"], x.people[r["emp_id"]]
    if r["status"] == NONE and qty:
        _ask(x, dict(r, mins=mins, days=qty), e, False)
        return
    vals: dict = dict(mins=mins)
    if r["status"] == PENDING:
        vals["days"] = qty
        if qty:
            c.execute(update(approval_step).where(approval_step.c.kind == "compoff", approval_step.c.rec == r["id"]).values(title=_title(dict(r, days=qty), e["name"])))
        else:
            vals["status"] = NONE
            flow.close(c, "compoff", r["id"])
    elif r["status"] == APPROVED:                      # never below what a leave already used
        used = sum(q for q, in c.execute(select(comp_use.c.days).where(comp_use.c.comp == r["id"])))
        vals["days"] = max(qty, used)
    if vals.get("days", r["days"]) != r["days"]:
        audit(x, "Corrected comp off", f"Comp Off {r['id']}", f"{r['days']:g} day(s)", f"{vals['days']:g} day(s) after an attendance correction", r["emp_id"])
    c.execute(update(comp_off).where(mine).values(**vals))


def _hook(x: Ctx, rec: str, event: str, step: dict, d: dict):
    if event == "step":
        return None
    c, r = x.c, one(x.c, comp_off, rec)
    e = x.people[r["emp_id"]]
    vals = dict(status=APPROVED if event == "approved" else REJECTED, decided_by=x.id, decided_at=clock.stamp(), note=step["note"])
    if event == "approved":
        valid = int(Rules(c).value("compValid", r["d"], Shifts(c).at(e, r["d"])))
        vals["expires"] = clock.add_days(clock.today(), valid)
    c.execute(update(comp_off).where(comp_off.c.id == rec).values(**vals))
    if event != "approved":
        return "Comp off rejected. Nothing is credited."
    from .notify import _queue, nice
    _queue(c, x.cfg.get("email_mode", "log"), f"compoff:{rec}", "Comp Off Credited", e, dict(mgr=x.people.get(e["mgr"], {}).get("email", ""), hr=[]),
           f"{r['days']:g} day(s) of comp off credited", [f"Your work on {r['name']} ({nice(r['d'])}) was approved. {r['days']:g} day(s) of comp off are credited.",
                                                          f"Use them by {nice(vals['expires'])} through HRIntel > My Leaves > Apply For Leave."], False)
    return f"Approved. {r['days']:g} day(s) of comp off credited to {e['name']}, valid until {nice(vals['expires'])}."


# ── the balance and its use ─────────────────────────────────────────────────
def _credits(c, emp: str = "") -> list:
    used: dict = {}
    for u in c.execute(select(comp_use)).mappings():
        used.setdefault(u["comp"], []).append([u["leave_id"], u["days"]])
    q = select(comp_off).where(comp_off.c.emp_id == emp) if emp else select(comp_off)
    return [dict(r, uses=used.get(r["id"], []), used=sum(z[1] for z in used.get(r["id"], []))) for r in c.execute(q.order_by(comp_off.c.expires, comp_off.c.d)).mappings()]


def _open(c, emp: str, d1: str, d2: str) -> list:
    """Credits a leave on these dates may use: earned before it starts and still valid on its last day."""
    return [r for r in _credits(c, emp) if r["status"] == APPROVED and r["d"] < d1 and r["expires"] >= d2]


def check(c, emp: str, d1: str, d2: str, days: float, leave_id: str = "") -> None:
    """Refuses a leave the comp off balance does not cover. Applications still waiting count as used."""
    waiting = sum(q for i, q in c.execute(select(leave_app.c.id, leave_app.c.days).where(
        leave_app.c.emp_id == emp, leave_app.c.type == "CO", leave_app.c.status == "Pending")) if i != leave_id) if not leave_id else 0
    free = sum(r["days"] - r["used"] for r in _open(c, emp, d1, d2)) - waiting
    if days > free + 1e-9:
        raise Refuse(f"Only {max(free, 0):g} day(s) of comp off can be used on these dates.", "type")


def use(c, emp: str, d1: str, d2: str, days: float, leave_id: str) -> None:
    rows = _open(c, emp, d1, d2)
    for i, r in enumerate(rows):
        take = min(days, r["days"] - r["used"]) if i < len(rows) - 1 else days     # a roster change may need more than is left
        if take > 0:
            c.execute(insert(comp_use).values(comp=r["id"], leave_id=leave_id, days=take))
            days -= take


def release(c, leave_id: str) -> None:
    c.execute(delete(comp_use).where(comp_use.c.leave_id == leave_id))


def balances(c, ids) -> dict:
    today = clock.today()
    out = {i: dict(earned=0, used=0, expired=0, avail=0, pending=0) for i in ids}
    for r in _credits(c):
        b = out.get(r["emp_id"])
        if b is None or r["status"] != APPROVED:
            continue
        left = r["days"] - r["used"]
        b["earned"] += r["days"]
        b["used"] += r["used"]
        b["expired" if r["expires"] < today else "avail"] += left
    for e, q in c.execute(select(leave_app.c.emp_id, leave_app.c.days).where(leave_app.c.type == "CO", leave_app.c.status == "Pending")):
        if e in out:
            out[e]["pending"] += q
    return out


def snap(x: Ctx, steps) -> dict:
    rows = [dict(id=r["id"], e=r["emp_id"], d=r["d"], name=r["name"], mins=r["mins"], days=r["days"], used=r["used"], uses=r["uses"], status=r["status"], on=r["on"],
                 by=r["decided_by"], at=r["decided_at"], note=r["note"], expires=r["expires"], **st)
            for r in _credits(x.c) if r["status"] != NONE for st in [steps.of("compoff", r["id"])] if r["emp_id"] in x.scope or st["ap"]]
    return dict(comp=sorted(rows, key=lambda r: (r["d"], r["id"]), reverse=True), compBal=balances(x.c, x.scope))


flow.KINDS["compoff"] = ("Comp Off", [["Reporting Manager", 2]], "lv-bal", "HRIntel, from the attendance of a holiday", "Comp off balance")
flow.HOOK["compoff"] = _hook
ACTIONS: dict = {}
