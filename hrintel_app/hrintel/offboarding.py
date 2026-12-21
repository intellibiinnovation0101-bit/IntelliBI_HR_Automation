"""Leaving: resignation, exit checklist, Full & Final settlement and the last step, the relieved employee."""
from __future__ import annotations

import json

from sqlalchemy import insert, select, update

from . import clock, documents, flow, letters, onboarding
from .access import Ctx, Forbidden, Refuse
from .rules import Rules
from .schema import app_user, document, employee, resignation, settlement
from .service import audit, balances, date, history, next_id, number, one, txt

FLOW = ["Employee", "Reporting Manager Review", "HR Review", "Management Approval", "Exit Formalities", "Full & Final", "Offboarding Completion"]
LIVE = ("Pending Approval", "Approved")
LINES = ["Pending Salary", "Approved Incentives", "Reimbursements", "Leave Encashment", "Notice Period Recovery", "Professional Tax", "Provident Fund", "Other Deductions"]
DEDUCT = set(LINES[4:])


# ── resignation ─────────────────────────────────────────────────────────────
def res_save(x: Ctx, d: dict):
    e = x.me
    if d.get("emp") and d["emp"] != x.id:                      # HR records a resignation received on paper
        x.need("hire")
        e = x.need_scope(d["emp"])
    if e["status"] not in ("Active", "Probation"):
        raise Refuse("A resignation is not possible in this employment status.")
    if x.c.execute(select(resignation.c.id).where(resignation.c.emp_id == e["id"], resignation.c.status.in_(LIVE))).first():
        raise Refuse("A resignation is already in progress.")
    np = int(Rules(x.c).value("noticeDays", clock.today(), e))
    plwd = date(d, "plwd", "the proposed last working date")
    if plwd < clock.today():
        raise Refuse("The date is in the past.", "plwd")
    waive = bool(d.get("waiver"))
    if plwd < clock.add_days(clock.today(), np) and not waive:
        raise Refuse(f"The notice period is {np} days. Choose {documents.nice(clock.add_days(clock.today(), np))} or later, or request a waiver.", "plwd")
    rid = next_id(x.c, resignation, "RES")
    x.c.execute(insert(resignation).values(id=rid, emp_id=e["id"], on=clock.today(), reason=txt(d, "reason", "the reason for resignation", 5, 500), np=np, plwd=plwd, waiver=int(waive),
                                           status="Pending Approval", exit="Not Started"))
    s = flow.start(x, "resignation", rid, f"{rid} · {e['name']} · last working date {plwd}", e["id"])
    audit(x, "Submitted resignation", rid, now=f"Proposed last working date {plwd}", emp=e["id"])
    return f"Resignation {rid} submitted to {x.name(s['approver'])}."


def res_withdraw(x: Ctx, d: dict):
    r = one(x.c, resignation, d.get("id"))
    if r["emp_id"] != x.id:
        raise Forbidden("Only the employee can withdraw a resignation.")
    if r["status"] != "Pending Approval":
        raise Refuse("An approved resignation can only be withdrawn by HR.")
    flow.close(x.c, "resignation", r["id"])
    x.c.execute(update(resignation).where(resignation.c.id == r["id"]).values(status="Withdrawn"))
    audit(x, "Withdrew resignation", r["id"], r["status"], txt(d, "reason", "a reason", 1, 500), x.id)
    return "Resignation withdrawn."


def res_cancel(x: Ctx, d: dict):
    """The employee stays: HR stops an approved exit before the last working date."""
    x.need("hire")
    r = one(x.c, resignation, d.get("id"))
    if r["status"] != "Approved" or r["exit"] == "Completed" or r["emp_id"] == x.id:
        raise Refuse("This exit cannot be stopped.")
    if x.c.execute(select(settlement.c.id).where(settlement.c.res == r["id"], settlement.c.status != "Cancelled")).first():
        raise Refuse("The Full & Final settlement has started.")
    e, why = x.people[r["emp_id"]], txt(d, "reason", "a reason", 5, 500)
    x.c.execute(update(resignation).where(resignation.c.id == r["id"]).values(status="Withdrawn", exit="Cancelled"))
    back = "Active" if e["confirm_on"] or e["type"] == "Intern" or onboarding.prob_ends(x.c, Rules(x.c), x.people)[e["id"]] < clock.today() else "Probation"
    x.c.execute(update(employee).where(employee.c.id == e["id"]).values(status=back, lwd=""))
    history(x, e["id"], clock.today(), "Exit Cancelled", "Resignation withdrawn; the employment continues")
    audit(x, "Cancelled exit", r["id"], "Approved", why, e["id"])
    return f"{e['name']} stays employed."


def _res_hook(x, rec, event, step, d):
    r = one(x.c, resignation, rec)
    e, lwd, waived = x.people[r["emp_id"]], date(d, "alwd", "the approved last working date", False), number(d, "waived", 0, 180)
    v: dict = {}
    if event != "rejected":                                  # every level may correct the date and the waiver
        if lwd:
            if not r["on"] <= lwd <= clock.add_days(r["on"], 365):
                raise Refuse("Enter a last working date after the resignation.", "alwd")
            v["alwd"] = lwd
        if waived is not None:
            v["waived"] = int(waived)
    if event == "rejected":
        v["status"] = "Rejected"
    if event == "approved":
        lwd = v.get("alwd") or r["alwd"] or r["plwd"]
        v.update(status="Approved", alwd=lwd, exit="Exit Formalities")
        x.c.execute(update(employee).where(employee.c.id == e["id"]).values(status="Notice Period", lwd=lwd))
        history(x, e["id"], r["on"], "Resignation", f"Resignation accepted; last working date {documents.nice(lwd)}")
        onboarding.make_list(x.c, "EXIT", rec, lwd)
    if v:
        x.c.execute(update(resignation).where(resignation.c.id == rec).values(**v))
    if event == "approved":
        return f"Resignation approved. Last working date: {documents.nice(lwd)}. The exit checklist has started."


# ── exit checklist ──────────────────────────────────────────────────────────
def exit_tick(x: Ctx, d: dict):
    from .schema import check_item
    i = one(x.c, check_item, d.get("id"))
    if i["kind"] != "EXIT":
        raise Refuse("This record no longer exists.")
    r, ok = one(x.c, resignation, i["rec"]), bool(d.get("ok"))
    e = x.people[r["emp_id"]]
    if r["status"] != "Approved" or r["exit"] == "Completed":
        raise Refuse("This exit is closed.")
    if not onboarding.may_tick(x, i["owner"], e["id"], e["dept"], e["mgr"]) or e["id"] == x.id and i["owner"] != "Employee":
        raise Forbidden("This activity belongs to another team.")
    onboarding.tick(x, i, [], ok, r["alwd"])
    if ok and i["rule"] == "access":
        x.c.execute(update(app_user).where(app_user.c.emp_id == e["id"]).values(active=False))
    audit(x, "Completed exit activity" if ok else "Reopened exit activity", r["id"], now=i["name"], emp=e["id"])
    return f"{i['name']}: {'completed' if ok else 'reopened'}." + (" The HRIntel login is disabled." if ok and i["rule"] == "access" else "")


def exit_letters(x: Ctx, d: dict):
    x.need("docMake")
    r = one(x.c, resignation, d.get("id"))
    e = x.people[r["emp_id"]]
    if not x.can["hire"] or r["status"] != "Approved" or clock.today() < r["alwd"]:
        raise Refuse("The letters can be generated by HR from the last working date.")
    done = {t for t, in x.c.execute(select(document.c.type).where(document.c.emp_id == e["id"], document.c.status != "Rejected"))}
    made = [n for n in ("Experience Letter", "Relieving Letter") if n not in done]
    for n in made:
        documents.create(x, dict(e, lwd=r["alwd"]), n, r["alwd"])
        onboarding.auto(x, "EXIT", r["id"], n + " Generation")
    return f"{' and '.join(made)} drafted and sent for approval." if made else "Both letters already exist."


def exit_close(x: Ctx, d: dict):
    x.need("hire")
    r = one(x.c, resignation, d.get("id"))
    if r["status"] != "Approved" or r["exit"] == "Completed":
        raise Refuse("This exit is closed.")
    left = [i["name"] for i in onboarding.items(x.c, "EXIT", r["id"]) if not i["done_at"]]
    if left:
        raise Refuse(f"{len(left)} activities are still open: {left[0]}{' and others' if len(left) > 1 else ''}.")
    e = x.people[r["emp_id"]]
    x.c.execute(update(resignation).where(resignation.c.id == r["id"]).values(exit="Completed", done_on=clock.today()))
    x.c.execute(update(employee).where(employee.c.id == e["id"]).values(status="Relieved", lwd=r["alwd"]))
    x.c.execute(update(app_user).where(app_user.c.emp_id == e["id"]).values(active=False))
    history(x, e["id"], r["alwd"], "Relieved", "Offboarding completed")
    audit(x, "Completed offboarding", r["id"], now=e["name"], emp=e["id"])
    return f"Offboarding of {e['name']} is complete."


# ── Full & Final ────────────────────────────────────────────────────────────
def _amounts(x: Ctx, e: dict, r: dict) -> tuple:
    """Every line from the records. Finance may correct a line with a remark before submitting."""
    from . import payroll
    R, lwd = Rules(x.c), r["alwd"]
    lines = {k: 0 for k in LINES}
    note: dict = {}
    per_day = (documents.ctc_on(x.c, e["id"], lwd) or 0) / 12 / R.value("payDays", lwd, e)
    for row in payroll.compute(x, lwd[:7], only=e["id"], final=True):        # the months before are in the normal payroll
        lines["Pending Salary"] = row["earned"] - row["ded"] - row["fine"] + row["add"]
        lines["Professional Tax"], lines["Provident Fund"] = -row["pt"], -row["pf"]
        lines["Other Deductions"] = -row["esic"] - row["tds"] - row["less"]
        lines["Reimbursements"] = row["reimb"]
        note["Pending Salary"] = f"{documents.month_name(lwd[:7])}: {row['paid']:g} paid day(s), less shortfall deductions"
    inc = payroll.open_incentives(x.c, e["id"])
    lines["Approved Incentives"] = sum(i["adj"] if i["adj"] is not None else i["sys"] for i in inc)
    left = max(0, balances(x.c, [e["id"]])[e["id"]]["avail"])
    if R.value("elEncash", lwd, e):
        lines["Leave Encashment"] = round(left * per_day)
        note["Leave Encashment"] = f"{left:g} day(s) of Earned Leave"
    else:
        note["Leave Encashment"] = f"{left:g} day(s) not encashed: no approved rule"
    served = sum(1 for _ in clock.days(r["on"], lwd)) - 1
    short = max(0, r["np"] - served - r["waived"])
    lines["Notice Period Recovery"] = -round(short * per_day)
    note["Notice Period Recovery"] = f"{r['np']} days notice, {served} served, {r['waived']} waived"
    return [[k, round(lines[k]), note.get(k, "")] for k in LINES], [i["id"] for i in inc]


def fnf_calc(x: Ctx, d: dict):
    x.need("payPrep")
    r = one(x.c, resignation, d.get("res"))
    e = x.people[r["emp_id"]]
    if r["status"] != "Approved" or e["id"] == x.id:
        raise Refuse("The resignation is not approved." if e["id"] != x.id else "Another person must prepare your own settlement.")
    old = x.c.execute(select(settlement).where(settlement.c.res == r["id"])).mappings().first()
    if old and old["status"] not in ("Calculated", "Rejected"):
        raise Refuse("This settlement is already submitted.")
    lines, inc = _amounts(x, e, r)
    v = dict(lines=json.dumps(lines), total=sum(n[1] for n in lines), incentives=json.dumps(inc), status="Calculated", on=clock.today(), by_id=x.id)
    if old:
        sid = old["id"]
        x.c.execute(update(settlement).where(settlement.c.id == sid).values(**v))
    else:
        sid = next_id(x.c, settlement, "FNF")
        x.c.execute(insert(settlement).values(id=sid, emp_id=e["id"], res=r["id"], **v))
    audit(x, "Calculated settlement", sid, now=e["name"] + " (amount restricted)", emp=e["id"])
    return dict(message=f"Settlement {sid} calculated.", id=sid)


def fnf_line(x: Ctx, d: dict):
    x.need("payPrep")
    s, k, n = one(x.c, settlement, d.get("id")), d.get("line"), number(d, "amount", 0, 10**8)
    if s["status"] not in ("Calculated", "Rejected") or s["emp_id"] == x.id:
        raise Refuse("This settlement can no longer be changed.")
    if k not in LINES or n is None:
        raise Refuse("Enter the amount.", "amount")
    why, lines = txt(d, "reason", "the reason", 5, 200), json.loads(s["lines"])
    for ln in lines:
        if ln[0] == k:
            ln[1], ln[2] = round(-n if k in DEDUCT else n), f"{why} (calculated {letters.rupees(ln[1])})"
    x.c.execute(update(settlement).where(settlement.c.id == s["id"]).values(lines=json.dumps(lines), total=sum(z[1] for z in lines)))
    audit(x, "Changed settlement line", f"{s['id']} · {k}", now=why, emp=s["emp_id"])
    return f"{k} changed."


def fnf_submit(x: Ctx, d: dict):
    from . import payroll
    x.need("payPrep")
    s = one(x.c, settlement, d.get("id"))
    r = one(x.c, resignation, s["res"])
    if s["status"] not in ("Calculated", "Rejected") or s["emp_id"] == x.id:
        raise Refuse("This settlement is already submitted.")
    if clock.today() < r["alwd"]:
        raise Refuse(f"The settlement can be submitted from the last working date, {documents.nice(r['alwd'])}.")
    if s["on"] < r["alwd"]:
        raise Refuse("The figures were calculated before the last working date. Calculate the settlement again.")
    left = [i["name"] for i in onboarding.items(x.c, "EXIT", r["id"]) if not i["done_at"] and i["rule"] != "auto"]
    if left:
        raise Refuse(f"The exit clearance is not complete: {left[0]}{' and others' if len(left) > 1 else ''}.")
    before = clock.add_months(r["alwd"][:7] + "-01", -1)[:7]
    if x.people[s["emp_id"]]["doj"][:7] <= before and payroll.open_run(x.c, before):
        raise Refuse(f"Lock the payroll of {documents.month_name(before)} first, so that no month is missed or paid twice.")
    x.c.execute(update(settlement).where(settlement.c.id == s["id"]).values(status="Pending Approval"))
    t = flow.start(x, "settlement", s["id"], f"{s['id']} · {x.name(s['emp_id'])}", s["emp_id"])
    audit(x, "Submitted settlement", s["id"], emp=s["emp_id"])
    return f"Settlement sent to {x.name(t['approver'])} for approval."


def _fnf_hook(x, rec, event, step, d):
    if event != "step":
        x.c.execute(update(settlement).where(settlement.c.id == rec).values(status="Approved" if event == "approved" else "Rejected"))


def fnf_settle(x: Ctx, d: dict):
    """Records the payment that was made in the bank. HRIntel does not move money."""
    x.need("payRun")
    from . import payroll
    s = one(x.c, settlement, d.get("id"))
    if s["status"] != "Approved" or s["emp_id"] == x.id:
        raise Refuse("The settlement is not approved yet.")
    on, e = date(d, "on", "the payment date"), x.people[s["emp_id"]]
    if on > clock.today():
        raise Refuse("The payment date is in the future.", "on")
    ref = txt(d, "ref", "the payment reference", 3, 100)
    x.c.execute(update(settlement).where(settlement.c.id == s["id"]).values(status="Settled", paid_on=on, ref=ref))
    payroll.mark_paid(x.c, json.loads(s["incentives"] or "[]"), s["id"])
    onboarding.auto(x, "EXIT", s["res"], "Full & Final Settlement")
    body = [{"k": "h", "t": "Full & Final Settlement Statement"}, {"k": "t", "rows": [["Employee", f"{e['name']} ({e['id']})"], ["Designation", f"{e['desig']}, {e['dept']}"],
                                                                                    ["Joining Date", documents.nice(e["doj"])], ["Last Working Date", documents.nice(e["lwd"])],
                                                                                    ["Payment", f"{documents.nice(on)} · {ref}"]]},
            {"k": "t", "head": ["Particulars", "Amount"], "num": [1], "w": [3, 1], "rows": [[k, letters.rupees(n)] for k, n, _ in json.loads(s["lines"])] +
             [["Final Payable Amount", letters.rupees(s["total"])]]}]
    documents.finished(x, e["id"], "Full & Final Statement", "Full & Final Statement", s["id"], body, "Published")
    audit(x, "Settled", s["id"], "Approved", ref, e["id"])
    return "Settlement recorded and the statement published."


# ── what one person sees ────────────────────────────────────────────────────
def snap(x: Ctx, steps) -> dict:
    c = x.c
    wide, tech = x.can["exitAll"], x.can["itTasks"] or x.can["finTasks"]
    out: dict = dict(res=[], resFlow=FLOW, fnf=[])
    fnf = {r["res"]: dict(r) for r in c.execute(select(settlement)).mappings()}
    from .schema import check_item
    todo: dict = {}
    for i in c.execute(select(check_item).where(check_item.c.kind == "EXIT").order_by(check_item.c.sort, check_item.c.id)).mappings():
        todo.setdefault(i["rec"], []).append(i)
    for r in c.execute(select(resignation).order_by(resignation.c.id.desc())).mappings():
        e, st = x.people[r["emp_id"]], steps.of("resignation", r["id"])
        full = wide or e["id"] == x.id or e["id"] in x.scope and "M" in x.letters or st["ap"]
        if not full and not (tech and r["status"] == "Approved"):
            continue
        f = fnf.get(r["id"])
        o = dict({k: r[k] for k in ("id", "on", "np", "plwd", "alwd", "waiver", "waived", "status", "exit", "done_on")}, e=e["id"], reason=r["reason"] if full else "",
                 fs=f["status"] if f else "", **st)
        n = sum(1 for z in st["flow"] if z["st"] == "Approved")
        o["stage"] = 1 + n if r["status"] == "Pending Approval" else 7 if r["exit"] == "Completed" else 4 if r["status"] == "Approved" and not f else 5 if r["status"] == "Approved" else 0
        if r["status"] == "Pending Approval":                # skipped levels do not hold the progress back
            now = next((z["role"] for z in st["flow"] if z["st"] == "Pending"), "")
            o["stage"] = {"HR Head": 2, "Director": 3}.get(now, 1)
        o["items"] = [dict(id=i["id"], name=i["name"], owner=i["owner"], due=i["due"], rule=i["rule"], by=x.name(i["done_by"]) if i["done_by"] else "", at=i["done_at"][:10],
                           can=r["exit"] != "Completed" and onboarding.may_tick(x, i["owner"], e["id"], e["dept"], e["mgr"]) and (e["id"] != x.id or i["owner"] == "Employee"),
                           own=onboarding.owns(x, i["owner"], e["id"], e["dept"], e["mgr"])) for i in todo.get(r["id"], [])]
        out["res"].append(o)
        if f and (x.can["pay"] or x.can["payPrep"] or e["id"] == x.id and f["status"] == "Settled"):
            out["fnf"].append(dict({k: f[k] for k in ("id", "res", "status", "total", "on", "paid_on", "ref")}, e=e["id"], lines=json.loads(f["lines"]), lwd=r["alwd"],
                                   **steps.of("settlement", f["id"])))
    return out


def tasks(x: Ctx, s: dict, add) -> None:
    today, soon = clock.today(), clock.add_days(clock.today(), 7)
    for r in s["res"]:
        if r["status"] != "Approved" or r["exit"] == "Completed":
            continue
        mine = [i for i in r["items"] if i["own"] and not i["at"] and i["due"] <= soon and i["rule"] != "auto" and (i["rule"] != "access" or r["alwd"] <= today)]
        if mine:
            i, own = min(mine, key=lambda z: z["due"]), r["e"] == x.id
            add("T-" + r["id"], "action", "Pending Exit Formalities", f"{r['id']} · {x.name(r['e'])} · {i['name']}" + (f" and {len(mine) - 1} more" if len(mine) > 1 else ""),
                clock.add_days(i["due"], -5), i["due"], *(("ws-req", {"open": r["id"]}) if own else ("off-exit", {"id": r["id"]})))
        if x.can["payPrep"] and r["alwd"] <= today and r["fs"] in ("", "Calculated", "Rejected") and r["e"] != x.id:
            add("T-F" + r["id"], "action", "Full & Final Settlement", f"{x.name(r['e'])} · {r['fs'] or 'to be calculated'}", r["alwd"], clock.add_days(r["alwd"], 30), "off-fnf", {})
    for f in s["fnf"]:
        if x.can["payRun"] and f["status"] == "Approved" and f["e"] != x.id:
            add("T-" + f["id"], "action", "Full & Final Payment", f"{f['id']} · {x.name(f['e'])}", f["on"], clock.add_days(f["on"], 7), "off-fnf", {"open": f["id"]})


flow.HOOK.update(resignation=_res_hook, settlement=_fnf_hook)
ACTIONS = {"res.save": res_save, "res.withdraw": res_withdraw, "res.cancel": res_cancel, "exit.tick": exit_tick, "exit.letters": exit_letters, "exit.close": exit_close,
           "fnf.calc": fnf_calc, "fnf.line": fnf_line, "fnf.submit": fnf_submit, "fnf.settle": fnf_settle}
