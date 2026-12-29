"""
Approval levels for every workflow except leave and regularization, which have one fixed level.

A workflow is a list of [role, days to decide]. `start` creates one step per level; the first waits for a decision.
Nobody approves their own request: a level whose only holder raised it, or is the person it is about, is skipped,
and so is a level held by someone who already decided. Modules register what happens after a decision in HOOK.
"""
from __future__ import annotations

import json

from sqlalchemy import and_, insert, select, update

from . import clock, memo
from .access import Ctx, Forbidden, Refuse
from .schema import approval_step, workflow
from .service import audit, number, one, task_delegate, task_escalate, txt

# kind -> (name, default levels, screen, who raises it, what follows, fixed)
KINDS = {
    "requisition": ("Job Requisition", [["Department Head", 2], ["HR Head", 2], ["Director", 3]], "ta-req", "Hiring Manager", "Open For Hiring"),
    "offer": ("Offer Letter", [["HR Head", 1], ["Director", 2]], "ta-offer", "HR", "Sent For Signature, then onboarding"),
    "probation": ("Probation Review", [["HR Head", 3]], "onb-join", "Reporting Manager", "Confirmation or extension"),
    "resignation": ("Resignation", [["Reporting Manager", 3], ["HR Head", 3], ["Director", 3]], "off-res", "Employee", "Exit formalities"),
    "settlement": ("Full & Final Settlement", [["Finance Head", 2], ["Director", 2]], "off-fnf", "Finance", "Settlement"),
    "payroll": ("Monthly Payroll", [["Director", 1]], "pay-run", "Finance", "Payroll lock, salary slips"),
    "incentive": ("Incentive", [["Director", 2]], "pay-inc", "Finance", "Added to payroll"),
    "document": ("Employee Document", [["HR Head", 2]], "doc-repo", "HR or Finance", "Publication"),
    "feedback": ("Formal Warning", [["HR Head", 2]], "pf-fb", "Reporting Manager", "Shared with the employee"),
    "pip": ("Performance Improvement Plan", [["HR Head", 2]], "pf-pip", "Reporting Manager", "Plan starts"),
    "pip_outcome": ("PIP Outcome", [["HR Head", 2], ["Director", 2]], "pf-pip", "Reporting Manager", "Outcome recorded"),
    "template": ("Letter Template", [["Director", 3]], "cfg-tpl", "HR Head", "Template can be used"),
    "criteria": ("Evaluation Criteria", [["Director", 3]], "pf-q", "HR Head", "Used by new review cycles"),
    "structure": ("Salary Structure", [["Director", 3]], "cfg-pol", "HR or Finance Head", "Used by payroll and letters"),
    "incrule": ("Incentive Rule", [["Director", 3]], "pay-inc", "Finance Head", "Used for new incentives"),
    "workflow": ("Workflow Change", [["Director", 3]], "cfg-wf", "HR Head", "Used by new requests")}
FIXED = {"workflow"}                                          # who changes the approvals is not itself configurable
APPROVERS = ("Reporting Manager", "Department Head", "HR Head", "Finance Head", "Director")
HOOK: dict = {}


def levels(c, kind: str) -> list:
    def read() -> dict:                      # 29-Dec-2026 (speed): the active workflows once per request, not once per kind
        out: dict = {}
        for k, v in c.execute(select(workflow.c.kind, workflow.c.levels).where(workflow.c.status == "Active").order_by(workflow.c.ver.desc())):
            out.setdefault(k, v)
        return out
    r = memo.get(c, "workflows", read).get(kind)
    return json.loads(r) if r else KINDS[kind][1]


def _who(x: Ctx, role: str, emp: str, dept: str, out: set) -> str:
    live = [e["id"] for e in x.people.values() if e["status"] != "Relieved"]
    if role == "Reporting Manager":
        ids = [x.people.get(emp, {}).get("mgr", "")]
    elif role == "Department Head":
        ids = [h for h in x.holders(role) if x.people[h]["dept"] == dept]
    else:
        ids = x.holders(role)
    return next((i for i in ids if i in live and i not in out), "")


def start(x: Ctx, kind: str, rec: str, title: str, emp: str = "", dept: str = "") -> dict:
    """The first open step. Refuses when nobody else could approve."""
    dept, out, rows = dept or x.people.get(emp, {}).get("dept", ""), {x.id, emp}, []
    for role, days in levels(x.c, kind):
        who = _who(x, role, emp, dept, out)
        if who:
            rows.append((role, who, days))
            out.add(who)
    if not rows:
        who, role = next(((w, r) for r in ("Director", "HR Head", "Finance Head") for w in [_who(x, r, emp, dept, {x.id, emp})] if w), ("", ""))
        if not who:
            raise Refuse("Nobody else can approve this. Give a second person the Director or HR Head role under Administration > Users.")
        rows = [(role, who, 2)]
    x.c.execute(update(approval_step).where(approval_step.c.kind == kind, approval_step.c.rec == rec, approval_step.c.status.in_(("Pending", "Waiting"))).values(status="Closed"))
    today = clock.today()
    for i, (role, who, days) in enumerate(rows):
        x.c.execute(insert(approval_step).values(kind=kind, rec=rec, level=i + 1, role=role, approver=who, emp_id=emp, raised_by=x.id, title=title[:300], days=days,
                                                 status="Waiting" if i else "Pending", on="" if i else today, due="" if i else clock.add_days(today, days)))
    return dict(approver=rows[0][1], role=rows[0][0])


def close(c, kind: str, rec: str) -> None:
    c.execute(update(approval_step).where(approval_step.c.kind == kind, approval_step.c.rec == rec, approval_step.c.status.in_(("Pending", "Waiting"))).values(status="Closed"))


def current(c, kind: str, rec: str):
    r = c.execute(select(approval_step).where(approval_step.c.kind == kind, approval_step.c.rec == rec, approval_step.c.status == "Pending")).mappings().first()
    return dict(r) if r else None


def may(x: Ctx, s: dict) -> bool:
    if x.id in (s["raised_by"], s["emp_id"]):
        return False
    return s["approver"] == x.id or s["role"] in x.roles and s["role"] not in ("Reporting Manager", "Department Head")


def decide(x: Ctx, d: dict):
    s, ok = one(x.c, approval_step, d.get("id")), bool(d.get("ok"))
    if s["status"] != "Pending":
        raise Refuse("This request is already decided.")
    if not may(x, s):
        raise Forbidden("This request is not assigned to you.")
    note = txt(d, "reason", "a reason", 0 if ok else 1, 500)
    x.c.execute(update(approval_step).where(approval_step.c.id == s["id"]).values(status="Approved" if ok else "Rejected", by_id=x.id, at=clock.stamp(), note=note))
    nxt = x.c.execute(select(approval_step).where(approval_step.c.kind == s["kind"], approval_step.c.rec == s["rec"], approval_step.c.status == "Waiting")
                      .order_by(approval_step.c.level, approval_step.c.id)).mappings().first() if ok else None
    name = KINDS[s["kind"]][0]
    if nxt:
        x.c.execute(update(approval_step).where(approval_step.c.id == nxt["id"]).values(status="Pending", on=clock.today(), due=clock.add_days(clock.today(), nxt["days"])))
    elif not ok:
        close(x.c, s["kind"], s["rec"])
    audit(x, "Approved" if ok else "Rejected", f"{name} {s['rec']} · {s['role']}", "Pending", note or ("Next: " + x.name(nxt["approver"]) if nxt else "Final approval" if ok else "—"), s["emp_id"])
    msg = HOOK[s["kind"]](x, s["rec"], ("step" if nxt else "approved") if ok else "rejected", dict(s, note=note), d)
    return msg or (f"Approved. Next: {x.name(nxt['approver'])}." if nxt else "Approved." if ok else "Rejected.")


class Steps:
    """All steps once per snapshot, so every screen can show its approval history."""

    def __init__(self, x: Ctx):
        self.x, self.by = x, {}
        for r in x.c.execute(select(approval_step).order_by(approval_step.c.id)).mappings():
            self.by.setdefault((r["kind"], r["rec"]), []).append(dict(r))

    def of(self, kind: str, rec: str) -> dict:
        rows = [s for s in self.by.get((kind, rec), []) if s["status"] != "Closed"]
        now = next((s for s in rows if s["status"] == "Pending"), None)
        return dict(flow=[dict(role=s["role"], who=s["by_id"] or s["approver"], st=s["status"], at=s["at"], due=s["due"], note=s["note"]) for s in rows],
                    ap=now["id"] if now and may(self.x, now) else 0, waits=now["approver"] if now else "")

    def tasks(self) -> list:
        x, out, old = self.x, [], clock.add_days(clock.today(), -60)
        for (kind, rec), rows in self.by.items():
            for s in rows:
                live = s["status"] == "Pending" and may(x, s)
                if live or s["by_id"] == x.id and s["at"][:10] >= old:
                    out.append(dict(id=f"AP{s['id']}", kind="approval", type=KINDS[kind][0] + " Approval", title=s["title"], on=s["on"], due=s["due"], go=KINDS[kind][2],
                                    p={"tab": "roster", "open": rec} if kind == "roster" else {"open": rec} if kind not in ("structure", "template", "criteria", "incrule", "workflow") else {"tab": {"structure": "comp", "template": "doc", "criteria": "crit", "incrule": "rules"}.get(kind, ""), "open": rec},
                                    done=not live, move=live and s["approver"] == x.id))
        return out


# ── delegate and escalate: the same buttons as for leave ────────────────────
def _step(x: Ctx, d: dict) -> dict:
    s = one(x.c, approval_step, int(str(d["id"])[2:]) if str(d["id"])[2:].isdigit() else 0)
    if s["status"] != "Pending" or not may(x, s):
        raise Forbidden("This request is not assigned to you.")
    return s


def delegate(x: Ctx, d: dict):
    if not str(d.get("id")).startswith("AP"):
        return task_delegate(x, d)
    s, to = _step(x, d), x.people.get(str(d.get("to")))
    if not to or to["status"] == "Relieved" or to["id"] in (s["emp_id"], s["raised_by"], s["approver"]):
        raise Refuse("Select another approver.", "to")
    if not (x.reports.get(to["id"]) or to["id"] in x.holders("HR Head") + x.holders("Director") + x.holders("Finance Head")):
        raise Refuse("This person is not an approver.", "to")
    x.c.execute(update(approval_step).where(approval_step.c.id == s["id"]).values(approver=to["id"]))
    audit(x, "Delegated task", f"{KINDS[s['kind']][0]} {s['rec']}", x.name(s["approver"]), to["name"], s["emp_id"])
    return f"Task delegated to {to['name']}."


def escalate(x: Ctx, d: dict):
    if not str(d.get("id")).startswith("AP"):
        return task_escalate(x, d)
    s, why = _step(x, d), txt(d, "reason", "a reason", 1, 500)
    up = [x.people.get(s["approver"], {}).get("mgr")] + x.holders("HR Head") + x.holders("Director")
    to = next((u for u in up if u and u in x.people and u not in (s["approver"], s["emp_id"], s["raised_by"])), "")
    if not to:
        raise Refuse("There is no higher approver to escalate to.")
    x.c.execute(update(approval_step).where(approval_step.c.id == s["id"]).values(approver=to))
    audit(x, "Escalated task", f"{KINDS[s['kind']][0]} {s['rec']}", x.name(s["approver"]), f"{x.name(to)} · {why}", s["emp_id"])
    return f"Task escalated to {x.name(to)}."


# ── configuration of the levels ─────────────────────────────────────────────
def propose(x: Ctx, d: dict):
    x.need("workflow")
    kind, rows = d.get("kind"), []
    if kind not in KINDS or kind in FIXED:
        raise Refuse("This workflow cannot be changed.")
    for r in d.get("levels") or []:
        days = number({"d": r[1]}, "d", 1, 30)
        if r[0] not in APPROVERS or days is None:
            raise Refuse("Select a role and the days for every level.")
        rows.append([r[0], int(days)])
    if not rows or len(rows) > 5 or len({r[0] for r in rows}) != len(rows):
        raise Refuse("Use one to five levels, each role once.")
    if rows == levels(x.c, kind):
        raise Refuse("Nothing was changed.")
    mine = and_(workflow.c.kind == kind)
    if x.c.execute(select(workflow.c.id).where(mine, workflow.c.status == "Pending Approval")).first():
        raise Refuse("A change of this workflow is already waiting for approval.")
    ver = max([v for v, in x.c.execute(select(workflow.c.ver).where(mine))], default=1) + 1
    wid = x.c.execute(insert(workflow).values(kind=kind, ver=ver, levels=json.dumps(rows), status="Pending Approval", by_id=x.id, at=clock.stamp(),
                                              reason=txt(d, "reason", "the reason for the change", 5, 500))).inserted_primary_key[0]
    s = start(x, "workflow", str(wid), f"{KINDS[kind][0]} · {' → '.join(r[0] for r in rows)}")
    audit(x, "Proposed workflow change", KINDS[kind][0], " → ".join(r[0] for r in levels(x.c, kind)), " → ".join(r[0] for r in rows))
    return f"Sent to {x.name(s['approver'])} for approval. Requests already running keep their levels."


def _workflow(x, rec, event, step, d):
    w = one(x.c, workflow, int(rec))
    if event == "approved":
        x.c.execute(update(workflow).where(workflow.c.kind == w["kind"], workflow.c.status == "Active").values(status="Superseded"))
    if event != "step":
        x.c.execute(update(workflow).where(workflow.c.id == w["id"]).values(status="Active" if event == "approved" else "Rejected", appr_id=x.id))


HOOK["workflow"] = _workflow
ACTIONS = {"ap.decide": decide, "task.delegate": delegate, "task.escalate": escalate, "wf.propose": propose}
