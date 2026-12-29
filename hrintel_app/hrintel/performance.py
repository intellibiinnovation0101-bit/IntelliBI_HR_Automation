"""
Performance: review cycles with weighted criteria, feedback and improvement plans.

An evaluation moves employee > reporting manager > department head > HR > management. Each level's scores stay as they
were given. The attendance input comes from the attendance records. Nothing here ends an employment or starts a
disciplinary step: scores are information, every consequence is decided by people.
"""
from __future__ import annotations

import json

from sqlalchemy import insert, select, update

from . import clock, documents, flow
from .access import Ctx, Forbidden, Refuse
from .engine import assess
from .rules import RANK, Rules, applies
from .schema import criteria_set, evaluation, feedback, pip, pip_review, review_cycle
from .service import _target, audit, date, month_rows, next_id, number, one, txt

STAGES = ["Employee Self-Evaluation", "Reporting Manager Evaluation", "Department Head Review", "HR Review", "Management Approval", "Final Evaluation"]
TYPES = ["Positive Feedback", "Improvement Feedback", "Performance Concern", "Coaching Session", "Appreciation", "Formal Warning"]
QUIET = ("Performance Concern", "Formal Warning")
PIP_FLOW = ["Draft", "Pending Approval", "Active", "Under Review", "Outcome"]
OUTCOMES = ["Successfully Completed", "Extended", "Unsuccessful"]
CRITERIA = [["Target Achievement", 35], ["Quality of Work", 10], ["Attendance and Punctuality", 10], ["Process Adherence", 10], ["Communication", 10], ["Ownership", 10],
            ["Team Collaboration", 5], ["Customer or Student Feedback", 10]]


def leads(x: Ctx, emp: str) -> bool:
    """The person's manager, a manager above, or the head of the department."""
    return emp != x.id and (emp in x.team(x.id) or "Department Head" in x.roles and x.people.get(emp, {}).get("dept") == x.me["dept"])


# ── criteria ────────────────────────────────────────────────────────────────
def criteria(c, emp: dict) -> list:
    rows = [r for r in c.execute(select(criteria_set).where(criteria_set.c.status.in_(("Active", "Draft")))).mappings() if applies(r["scope"], r["target"], emp)]
    best = max(rows, key=lambda r: (r["status"] == "Active", RANK[r["scope"]], r["id"]))
    return json.loads(best["items"])


def crit_propose(x: Ctx, d: dict):
    x.need("perfEdit")
    items = [[str(n).strip()[:80], number({"items": w}, "items", 1, 100) or 0] for n, w in d.get("items") or [] if str(n).strip()]
    if len(items) < 2 or abs(sum(w for _, w in items) - 100) > 0.001 or len({n.lower() for n, _ in items}) != len(items):
        raise Refuse("Use at least two different criteria with weights that add up to 100.", "items")
    scope = d.get("scope") or "Organization"
    target, cid = _target(x, scope, str(d.get("target") or ""), "scope"), next_id(x.c, criteria_set, "CRT")
    x.c.execute(insert(criteria_set).values(id=cid, name=txt(d, "name", "the name", 2), scope=scope, target=target, items=json.dumps(items), status="Pending Approval", by_id=x.id,
                                            at=clock.stamp(), reason=txt(d, "reason", "the reason", 5, 500)))
    s = flow.start(x, "criteria", cid, f"{cid} · {d['name']}")
    audit(x, "Proposed evaluation criteria", cid, now=" · ".join(f"{n} {w:g}%" for n, w in items))
    return f"Criteria sent to {x.name(s['approver'])} for approval."


def _crit_hook(x, rec, event, step, d):
    if event == "step":
        return
    r = one(x.c, criteria_set, rec)
    if event == "approved":
        x.c.execute(update(criteria_set).where(criteria_set.c.status.in_(("Active", "Draft")), criteria_set.c.scope == r["scope"], criteria_set.c.target == r["target"]).values(status="Superseded"))
    x.c.execute(update(criteria_set).where(criteria_set.c.id == rec).values(status="Active" if event == "approved" else "Rejected", appr_id=x.id))


# ── cycles ──────────────────────────────────────────────────────────────────
def cycle_open(x: Ctx, d: dict):
    x.need("perfEdit")
    kind, d1, d2 = d.get("kind"), date(d, "d1", "the first day"), date(d, "d2", "the last day")
    if kind not in ("Quarterly", "Annual"):
        raise Refuse("Select the type.", "kind")
    if not d1 < d2 <= clock.add_months(d1, 12):
        raise Refuse("The period must be at most one year.", "d2")
    due, name = date(d, "due", "the closing date"), txt(d, "name", "the name", 3, 60)
    if due < max(d2, clock.today()):
        raise Refuse("The closing date must be after the period and not in the past.", "due")
    if x.c.execute(select(review_cycle.c.id).where(review_cycle.c.name == name)).first():
        raise Refuse("A cycle with this name exists.", "name")
    cid, n = next_id(x.c, review_cycle, "CYC"), 0
    x.c.execute(insert(review_cycle).values(id=cid, name=name, kind=kind, d1=d1, d2=d2, due=due, status="Open", by_id=x.id))
    for e in x.people.values():
        if e["status"] in ("Active", "Probation") and e["type"] == "Full-Time" and e["mgr"] and e["doj"] <= d2:
            x.c.execute(insert(evaluation).values(id=next_id(x.c, evaluation, "REV"), cycle=cid, emp_id=e["id"], stage=0, owner=e["id"], items=json.dumps(criteria(x.c, e))))
            n += 1
    audit(x, "Opened review cycle", cid, now=f"{name} · {n} evaluation(s)")
    return f"{name} opened with {n} evaluation(s)."


def cycle_close(x: Ctx, d: dict):
    x.need("perfEdit")
    r = one(x.c, review_cycle, d.get("id"))
    if r["status"] != "Open":
        raise Refuse("This cycle is already closed.")
    x.c.execute(update(review_cycle).where(review_cycle.c.id == r["id"]).values(status="Closed"))
    left = len(x.c.execute(select(evaluation.c.id).where(evaluation.c.cycle == r["id"], evaluation.c.stage < 5)).all())
    audit(x, "Closed review cycle", r["id"], "Open", txt(d, "reason", "a reason", 0 if not left else 5, 300) or "Complete")
    return f"{r['name']} closed." + (f" {left} evaluation(s) stay unfinished." if left else "")


# ── evaluations ─────────────────────────────────────────────────────────────
def negative(c, emp: dict, d1: str, d2: str, R: Rules) -> list:
    """Months of the cycle with more shortfalls than the threshold."""
    out, m = [], d1[:7]
    while m <= min(d2, clock.today())[:7]:
        rows = month_rows(c, m, emp["id"]).get(emp["id"], [])
        if rows and assess(rows, m, lambda d: R.values(d, emp))["escalate"]:
            out.append(m)
        m = clock.add_months(m + "-01", 1)[:7]
    return out


def weighted(items: list, scores: list, off: float = 0) -> float:
    """`off` points come off the attendance criterion, never below 1."""
    tot = sum(w * (max(1, s - off) if off and "attendance" in n.lower() else s) for (n, w), s in zip(items, scores))
    return round(tot / sum(w for _, w in items), 2)


def _scores(d: dict, items: list) -> list:
    raw = d.get("scores") or []
    out = [number({"scores": s}, "scores", 1, 5) for s in raw]
    if len(out) != len(items) or None in out:
        raise Refuse("Give a score from 1 to 5 for every criterion.", "scores")
    return out


def _next(x: Ctx, e: dict, stage: int) -> tuple:
    """The next level that somebody else can do."""
    done = {e["id"]}
    if stage <= 2:
        done.add(e["mgr"])
    for st in range(stage, 5):
        ids = ([e["mgr"]] if st == 1 else [h for h in x.holders("Department Head") if x.people[h]["dept"] == e["dept"]] if st == 2 else x.holders("HR Head") if st == 3
               else x.holders("Director"))
        who = next((i for i in ids if i in x.people and x.people[i]["status"] != "Relieved" and (st == 1 and i != e["id"] or i not in done)), "")
        if who or st == 4:
            return st, who or next(iter(x.holders("Director")), "")
    return 4, ""


def _eval(x: Ctx, d: dict) -> tuple:
    r = one(x.c, evaluation, d.get("id"))
    if one(x.c, review_cycle, r["cycle"])["status"] != "Open":
        raise Refuse("This review cycle is closed.")
    return r, x.people[r["emp_id"]], json.loads(r["items"])


def _note(r: dict, x: Ctx, text: str) -> str:
    return json.dumps(json.loads(r["notes"] or "[]") + [[r["stage"], x.id, clock.stamp(), text]], ensure_ascii=False)


def _move(x: Ctx, r: dict, stage: int, owner: str, **v) -> None:
    x.c.execute(update(evaluation).where(evaluation.c.id == r["id"]).values(stage=stage, owner=owner, **v))


def ev_self(x: Ctx, d: dict):
    r, e, items = _eval(x, d)
    if r["emp_id"] != x.id or r["stage"] != 0:
        raise Refuse("This self-evaluation is not open.")
    s = _scores(d, items)
    st, who = _next(x, e, 1)
    _move(x, r, st, who, own=json.dumps(s), score_self=weighted(items, s), notes=_note(r, x, txt(d, "note", "your comments", 10, 3000)))
    audit(x, "Submitted self-evaluation", r["id"], emp=x.id)
    return f"Self-evaluation submitted to {x.name(who)}."


def ev_skip(x: Ctx, d: dict):
    """The employee did not evaluate themself in time."""
    x.need("perfEdit")
    r, e, _ = _eval(x, d)
    if r["stage"] != 0:
        raise Refuse("This evaluation is past the self-evaluation.")
    why = txt(d, "reason", "a reason", 5, 300)
    st, who = _next(x, e, 1)
    _move(x, r, st, who, notes=_note(r, x, "Continued without self-evaluation: " + why))
    audit(x, "Skipped self-evaluation", r["id"], now=why, emp=e["id"])
    return f"The evaluation is now with {x.name(who)}."


def ev_manager(x: Ctx, d: dict):
    r, e, items = _eval(x, d)
    if r["stage"] != 1 or r["owner"] != x.id:
        raise Forbidden("This evaluation is not assigned to you.")
    s, R, cy = _scores(d, items), Rules(x.c), one(x.c, review_cycle, r["cycle"])
    neg = negative(x.c, e, cy["d1"], cy["d2"], R)
    st, who = _next(x, e, 2)
    _move(x, r, st, who, mgr=json.dumps(s), score_mgr=weighted(items, s, R.value("attNeg", cy["d2"], e) if neg else 0), neg=json.dumps(neg),
          notes=_note(r, x, txt(d, "note", "your comments", 10, 3000)))
    audit(x, "Submitted manager evaluation", r["id"], emp=e["id"])
    return f"Evaluation submitted to {x.name(who)}."


def ev_review(x: Ctx, d: dict):
    """Department head, HR and management: agree, or return it to the manager. Management may change a final score."""
    r, e, items = _eval(x, d)
    st, role = r["stage"], {2: "Department Head", 3: "HR Head", 4: "Director"}.get(r["stage"])
    if not role or e["id"] == x.id or r["owner"] != x.id and not (st > 2 and role in x.roles):
        raise Forbidden("This evaluation is not assigned to you.")
    ok = bool(d.get("ok"))
    note = txt(d, "note", "a comment", 0 if ok else 10, 3000)
    if not ok:
        _move(x, r, 1, e["mgr"], notes=_note(r, x, "Returned: " + note))
        audit(x, "Returned evaluation", r["id"], STAGES[st], note, e["id"])
        return f"Returned to {x.name(e['mgr'])}."
    if st < 4:
        nxt, who = _next(x, e, st + 1)
        _move(x, r, nxt, who, notes=_note(r, x, note or "Agreed"))
        audit(x, "Reviewed evaluation", r["id"], STAGES[st], STAGES[nxt], e["id"])
        return f"Forwarded to {x.name(who)}."
    was = json.loads(r["mgr"])
    s = _scores(d, items) if d.get("scores") else was
    if s != was and len(note) < 10:
        raise Refuse("Enter the reason for the changed score, at least 10 characters.", "note")
    cy = one(x.c, review_cycle, r["cycle"])
    off = Rules(x.c).value("attNeg", cy["d2"], e) if json.loads(r["neg"] or "[]") else 0
    _move(x, r, 5, "", fin=json.dumps(s), score=weighted(items, s, off), done_on=clock.today(), notes=_note(r, x, note or "Approved"))
    audit(x, "Approved evaluation", r["id"], now="Final score changed by management" if s != was else "As evaluated by the manager", emp=e["id"])
    return "Evaluation completed. The employee can now see the final result."


# ── feedback ────────────────────────────────────────────────────────────────
def fb_save(x: Ctx, d: dict):
    e, kind = x.people.get(str(d.get("emp") or "")), d.get("type")
    if kind == "Employee Response":
        e = x.me
    elif not e or not (leads(x, e["id"]) or x.can["perfAll"] and e["id"] != x.id):
        raise Forbidden("Select an employee of your team.")
    if kind not in TYPES + ["Employee Response"]:
        raise Refuse("Select the feedback type.", "type")
    warn, fid = kind == "Formal Warning", next_id(x.c, feedback, "FB")
    shared = kind not in QUIET or kind == QUIET[0] and bool(d.get("shared"))
    x.c.execute(insert(feedback).values(id=fid, emp_id=e["id"], on=clock.today(), type=kind, by_id=x.id, text=txt(d, "text", "feedback", 10, 3000),
                                        status="Pending Approval" if warn else "Recorded", shared=shared))
    audit(x, "Recorded feedback", fid, now=kind, emp=e["id"])
    if warn:
        s = flow.start(x, "feedback", fid, f"Formal Warning · {e['name']}", e["id"])
        return f"Formal Warning sent to {x.name(s['approver'])}. The employee sees it only after approval."
    return "Feedback recorded." + ("" if shared else " It is not shown to the employee.")


def _fb_hook(x, rec, event, step, d):
    if event != "step":
        x.c.execute(update(feedback).where(feedback.c.id == rec).values(status="Approved" if event == "approved" else "Rejected", shared=event == "approved"))
        return "Approved and shared with the employee. Generate the Warning Letter under Document Generation if one is needed." if event == "approved" else None


# ── improvement plans ───────────────────────────────────────────────────────
def pip_save(x: Ctx, d: dict):
    e = x.people.get(str(d.get("emp") or ""))
    if not e or not (leads(x, e["id"]) or x.can["perfEdit"] and e["id"] != x.id):
        raise Forbidden("Select an employee of your team.")
    old = one(x.c, pip, d["id"]) if d.get("id") else None
    if old and (old["status"] not in ("Draft", "Rejected") or old["emp_id"] != e["id"]):
        raise Refuse("Only a draft can be changed.")
    if not old and x.c.execute(select(pip.c.id).where(pip.c.emp_id == e["id"], pip.c.status.in_(PIP_FLOW[:4]))).first():
        raise Refuse("This employee already has an improvement plan.", "emp")
    tg = [[str(z).strip()[:200] for z in (list(t) + ["", "", ""])[:3]] for t in d.get("targets") or [] if str(t[0]).strip()]
    if not tg or any(not t[1] for t in tg):
        raise Refuse("Enter at least one measurable target with its expected value.", "targets")
    start = date(d, "start", "the start date")
    if start < clock.today():
        raise Refuse("The plan cannot start in the past.", "start")
    every = int(number(d, "every", 7, 31) or 7)
    v = dict(emp_id=e["id"], start=start, days=int(number(d, "days", 14, 180) or 60), mgr=e["mgr"] or x.id, every=every, reason=txt(d, "reason", "the reason", 20, 2000),
             areas=txt(d, "areas", "the improvement areas", 5, 2000), expected=txt(d, "expected", "the expected performance", 5, 2000), targets=json.dumps(tg, ensure_ascii=False),
             plan=txt(d, "plan", "the action plan", 10, 3000), status="Pending Approval", by_id=x.id)
    pid = old["id"] if old else next_id(x.c, pip, "PIP")
    x.c.execute(update(pip).where(pip.c.id == pid).values(**v) if old else insert(pip).values(id=pid, prog=0, **v))
    s = flow.start(x, "pip", pid, f"{pid} · {e['name']}", e["id"])
    audit(x, "Proposed improvement plan", pid, emp=e["id"])
    return dict(message=f"Plan {pid} sent to {x.name(s['approver'])} for approval.", id=pid)


def _dates(x: Ctx, pid: str, a: str, b: str, every: int) -> None:
    d = clock.add_days(a, every)
    while d <= b:
        x.c.execute(insert(pip_review).values(pip=pid, due=d if clock.weekday(d) != 6 else clock.add_days(d, 1), done_on="", note="", by_id=""))
        d = clock.add_days(d, every)


def _pip_hook(x, rec, event, step, d):
    if event == "step":
        return None
    p = one(x.c, pip, rec)
    if event != "approved":
        x.c.execute(update(pip).where(pip.c.id == rec).values(status="Rejected"))
        return "Plan rejected. It can be corrected and sent again."
    start = max(p["start"], clock.today())
    x.c.execute(update(pip).where(pip.c.id == rec).values(status="Active", start=start))
    _dates(x, rec, start, clock.add_days(start, p["days"]), p["every"])
    if documents.ready(x.c, "PIP Letter"):
        text = f"{p['reason']}\n\nImprovement areas: {p['areas']}\nExpected performance: {p['expected']}\n\nTargets:\n" + "\n".join(f"- {t[0]}: {t[1]}" for t in json.loads(p["targets"])) \
            + f"\n\nAction plan: {p['plan']}\nThe plan runs until {documents.nice(clock.add_days(start, p['days']))} with a review every {p['every']} days."
        documents.create(x, x.people[p["emp_id"]], "PIP Letter", start, {"Details": text})
    return "Plan approved and active. The PIP Letter is drafted for its own approval."


def pip_ack(x: Ctx, d: dict):
    p = one(x.c, pip, d.get("id"))
    if p["emp_id"] != x.id or p["status"] != "Active" or p["ack_on"]:
        raise Refuse("There is nothing to acknowledge.")
    x.c.execute(update(pip).where(pip.c.id == p["id"]).values(ack_on=clock.today()))
    audit(x, "Acknowledged improvement plan", p["id"], emp=x.id)
    return "Acknowledgement recorded. It confirms that you have read the plan."


def pip_note(x: Ctx, d: dict):
    p = one(x.c, pip, d.get("id"))
    if p["emp_id"] == x.id or not (p["mgr"] == x.id or x.can["perfEdit"]):
        raise Forbidden("This plan is not assigned to you.")
    if p["status"] != "Active":
        raise Refuse("This plan is not active.")
    r = x.c.execute(select(pip_review).where(pip_review.c.pip == p["id"], pip_review.c.done_on == "").order_by(pip_review.c.due)).mappings().first()
    if not r:
        raise Refuse("All reviews are recorded. Propose the outcome.")
    note, prog, tg = txt(d, "note", "the review notes", 10, 500), number(d, "prog", 0, 100), json.loads(p["targets"])
    for t, now in zip(tg, d.get("now") or []):
        t[2] = str(now).strip()[:200] or t[2]
    x.c.execute(update(pip_review).where(pip_review.c.id == r["id"]).values(done_on=clock.today(), note=note, prog=int(prog or 0), by_id=x.id))
    x.c.execute(update(pip).where(pip.c.id == p["id"]).values(prog=int(prog or 0), targets=json.dumps(tg, ensure_ascii=False)))
    audit(x, "Recorded PIP review", p["id"], now=f"{prog or 0:g}%", emp=p["emp_id"])
    return "Review recorded."


def pip_outcome(x: Ctx, d: dict):
    p = one(x.c, pip, d.get("id"))
    if p["emp_id"] == x.id or not (p["mgr"] == x.id or x.can["perfAll"]):
        raise Forbidden("This plan is not assigned to you.")
    if p["status"] != "Active" or d.get("outcome") not in OUTCOMES:
        raise Refuse("Select the outcome of an active plan.", "outcome")
    more = int(number(d, "more", 7, 90) or 30)
    why = txt(d, "reason", "the basis for the outcome", 10, 480)
    x.c.execute(update(pip).where(pip.c.id == p["id"]).values(status="Under Review", outcome=d["outcome"], outcome_note=(f"[{more}] " if d["outcome"] == "Extended" else "") + why))
    s = flow.start(x, "pip_outcome", p["id"], f"{p['id']} · {x.name(p['emp_id'])} · {d['outcome']}", p["emp_id"])
    audit(x, "Proposed PIP outcome", p["id"], "Active", d["outcome"], p["emp_id"])
    return f"Outcome sent to {x.name(s['approver'])}. Nothing changes until it is approved."


def _out_hook(x, rec, event, step, d):
    if event == "step":
        return None
    p = one(x.c, pip, rec)
    if event != "approved":
        x.c.execute(update(pip).where(pip.c.id == rec).values(status="Active", outcome="", outcome_note=""))
        return "Outcome rejected. The plan stays active."
    if p["outcome"] == "Extended":
        more, end = int(p["outcome_note"][1:].split("]")[0]), clock.add_days(p["start"], p["days"])
        x.c.execute(update(pip).where(pip.c.id == rec).values(status="Active", outcome="", outcome_note=f"Extended by {more} days: {p['outcome_note'].split('] ', 1)[1]}", days=p["days"] + more))
        _dates(x, rec, max(end, clock.today()), clock.add_days(end, more), p["every"])
        return f"Plan extended by {more} days."
    x.c.execute(update(pip).where(pip.c.id == rec).values(status=p["outcome"], ended=clock.today()))
    return f"Outcome recorded: {p['outcome']}. HRIntel changes nothing else about the employment."


# ── what one person sees ────────────────────────────────────────────────────
def snap(x: Ctx, steps) -> dict:
    c, every = x.c, x.can["perfAll"]
    lead = {e for e in x.people if leads(x, e)} if "M" in x.letters else set()
    see = lambda e: every or e in lead or e == x.id  # noqa: E731
    R, revs = Rules(c), []
    cyc = {r["id"]: dict(r) for r in c.execute(select(review_cycle).order_by(review_cycle.c.d2.desc(), review_cycle.c.id.desc())).mappings()}
    for r in c.execute(select(evaluation).order_by(evaluation.c.id)).mappings():
        e = r["emp_id"]
        if not see(e) and r["owner"] != x.id:
            continue
        own, done = e == x.id, r["stage"] == 5
        o = dict(id=r["id"], cyc=r["cycle"], e=e, stage=r["stage"], owner=r["owner"], items=json.loads(r["items"]), own=json.loads(r["own"] or "null"), self=r["score_self"], done=r["done_on"])
        if not own or done:                              # the employee sees the other levels when the result is final
            neg = json.loads(r["neg"]) if r["neg"] else negative(c, x.people[e], cyc[r["cycle"]]["d1"], cyc[r["cycle"]]["d2"], R) if cyc[r["cycle"]]["status"] == "Open" else []
            o.update(mgr=json.loads(r["mgr"] or "null"), fin=json.loads(r["fin"] or "null"), ms=r["score_mgr"], fs=r["score"], neg=neg, off=R.value("attNeg", cyc[r["cycle"]]["d2"], x.people[e]))
        o["notes"] = [[s, x.name(b), at, t] for s, b, at, t in json.loads(r["notes"] or "[]") if not own or done or b == x.id]
        role = {3: "HR Head", 4: "Director"}.get(r["stage"])
        o["act"] = cyc[r["cycle"]]["status"] == "Open" and (r["owner"] == x.id or role in x.roles and not own)
        revs.append(o)
    out = dict(cycles=list(cyc.values()), revs=revs, perfStages=STAGES, fbTypes=TYPES, pipFlow=PIP_FLOW, pipOutcomes=OUTCOMES,
               fb=[dict(id=r["id"], e=r["emp_id"], on=r["on"], type=r["type"], by=x.name(r["by_id"]), byId=r["by_id"], text=r["text"], status=r["status"], shared=bool(r["shared"]),
                        **steps.of("feedback", r["id"]))
                   for r in c.execute(select(feedback).order_by(feedback.c.on.desc(), feedback.c.id.desc())).mappings()
                   if r["emp_id"] == x.id and (r["shared"] or r["by_id"] == x.id) or r["emp_id"] != x.id and (see(r["emp_id"]) or r["by_id"] == x.id)], pip=[])
    rv: dict = {}
    for r in c.execute(select(pip_review).order_by(pip_review.c.due, pip_review.c.id)).mappings():
        rv.setdefault(r["pip"], []).append(dict(due=r["due"], done=r["done_on"], note=r["note"], prog=r["prog"], by=x.name(r["by_id"]) if r["by_id"] else ""))
    for p in c.execute(select(pip).order_by(pip.c.id.desc())).mappings():
        if p["emp_id"] == x.id and p["status"] in ("Pending Approval", "Rejected", "Draft") or not see(p["emp_id"]) and p["mgr"] != x.id:
            continue
        a = steps.of("pip_outcome" if p["status"] in ("Under Review", *OUTCOMES) else "pip", p["id"])
        o = dict({k: p[k] for k in ("id", "start", "days", "mgr", "every", "reason", "areas", "expected", "plan", "status", "prog", "ack_on", "outcome", "outcome_note", "ended")},
                 e=p["emp_id"], targets=json.loads(p["targets"]), reviews=rv.get(p["id"], []), lead=p["emp_id"] != x.id and (p["mgr"] == x.id or x.can["perfEdit"]), **a)
        if p["emp_id"] == x.id and p["status"] == "Under Review":
            o.update(outcome="", outcome_note="", flow=[])
        out["pip"].append(o)
    if every:
        out["crit"] = [dict(id=r["id"], name=r["name"], scope=r["scope"], target=x.name(r["target"]) if r["scope"] == "Employee" else r["target"], items=json.loads(r["items"]), status=r["status"],
                            reason=r["reason"], **steps.of("criteria", r["id"])) for r in c.execute(select(criteria_set).order_by(criteria_set.c.id)).mappings()]
    return out


def tasks(x: Ctx, s: dict, add) -> None:
    today, cyc = clock.today(), {c["id"]: c for c in s["cycles"]}
    for r in s["revs"]:
        c = cyc[r["cyc"]]
        if r["act"] and r["owner"] == x.id and r["stage"] < 5:
            own = r["stage"] == 0
            add("T-" + r["id"], "action" if r["stage"] < 2 else "approval", "Performance Evaluation", f"{x.name(r['e'])} · {c['name']} · {STAGES[r['stage']]}", max(c["d1"], clock.add_days(c["due"], -30)), c["due"],
                "ws-perf" if own else "pf-q" if c["kind"] == "Quarterly" else "pf-a", {"open": r["id"], "c": r["cyc"]})
    for p in s["pip"]:
        nxt = next((v for v in p["reviews"] if not v["done"]), None)
        if p["status"] == "Active" and p["mgr"] == x.id:
            if nxt and nxt["due"] <= clock.add_days(today, 3):
                add("T-" + p["id"], "action", "PIP Review", f"{p['id']} · {x.name(p['e'])} · review", clock.add_days(nxt["due"], -3), nxt["due"], "pf-pip", {"open": p["id"]})
            if not nxt:
                add("T-" + p["id"], "action", "PIP Outcome", f"{p['id']} · {x.name(p['e'])} · propose the outcome", today, clock.add_days(p["start"], p["days"]), "pf-pip", {"open": p["id"]})
        if p["e"] == x.id and p["status"] == "Active" and not p["ack_on"]:
            add("T-K" + p["id"], "action", "PIP Acknowledgement", p["id"], p["start"], clock.add_days(p["start"], 3), "ws-perf", {"open": p["id"]})


flow.HOOK.update(criteria=_crit_hook, feedback=_fb_hook, pip=_pip_hook, pip_outcome=_out_hook)
ACTIONS = {"crit.propose": crit_propose, "cycle.open": cycle_open, "cycle.close": cycle_close, "ev.self": ev_self, "ev.skip": ev_skip, "ev.manager": ev_manager, "ev.review": ev_review,
           "fb.save": fb_save, "pip.save": pip_save, "pip.ack": pip_ack, "pip.review": pip_note, "pip.outcome": pip_outcome}
