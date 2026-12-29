"""
Who may see and do what. Every request builds a Ctx from the login; services ask it before reading or writing. The
menu in the browser only reflects this.

Screen letters (the approved prototype): D Director, H HR, F Finance, M manager or department head, E employee,
S Super Admin. HR Executive and Finance Executive open the same screens as their heads without the approvals.
"""
from __future__ import annotations

from sqlalchemy import select

from .schema import employee

ROLES = [("Director", "Management Intelligence and authorized organization-wide data"),
         ("Super Admin", "Technical administration and authorized configuration"),
         ("HR Head", "HR operations, approvals and HR policies"), ("HR Executive", "Assigned HR operational activities"),
         ("Finance Head", "Payroll, incentives and finance approvals"),
         ("Finance Executive", "Assigned payroll processing activities"),
         ("Department Head", "Assigned department information and approvals"),
         ("Reporting Manager", "Assigned team information and approvals"),
         ("Interviewer", "Assigned interviews and feedback"), ("Employee", "Own profile, requests, attendance and documents")]
LETTER = {"Director": "D", "Super Admin": "S", "HR Head": "H", "HR Executive": "H", "Finance Head": "F",
          "Finance Executive": "F", "Department Head": "M", "Reporting Manager": "M"}
CAPS = {  # capability -> roles that hold it
    "pay": {"Director", "HR Head", "Finance Head"},                  # CTC and amounts derived from it
    "personal": {"Director", "HR Head", "HR Executive"},             # date of birth, personal contacts
    "sensitive": {"Director", "HR Head", "Finance Head"},            # bank, PAN, UAN, PF, ESIC (masked, logged)
    "sensEdit": {"HR Head"}, "empEdit": {"HR Head", "HR Executive"}, "salaryEdit": {"HR Head"},
    "decideAll": {"HR Head"}, "ruleHR": {"HR Head", "Director"}, "rulePay": {"Finance Head"}, "approveRules": {"Director"},
    "holEdit": {"HR Head", "Director"}, "holApprove": {"Director"}, "bioMap": {"HR Head", "HR Executive"},
    "refresh": {"Director", "HR Head", "HR Executive", "Super Admin"}, "users": {"Super Admin"},
    "audit": {"Director", "HR Head", "Super Admin"}, "integ": {"Director", "Super Admin"},
    "export": {"Director", "HR Head", "Finance Head"}, "notices": {"Director", "HR Head"},
    "hireAll": {"Director", "HR Head", "HR Executive"},              # every requisition, candidate and interview
    "hire": {"HR Head", "HR Executive"}, "offer": {"HR Head"},       # an offer contains the salary
    "verify": {"Director", "HR Head", "HR Executive"}, "exitAll": {"Director", "HR Head", "HR Executive"},
    "itTasks": {"Super Admin"}, "finTasks": {"Finance Head", "Finance Executive"},
    "payPrep": {"Finance Head", "Finance Executive"}, "payRun": {"Finance Head"}, "payReopen": {"Director"},
    "incAdjust": {"Director"}, "docMake": {"Director", "HR Head", "HR Executive", "Finance Head", "Finance Executive"},
    "restricted": {"Director", "HR Head"},                           # warning and PIP letters, performance concerns
    "docImport": {"Director", "HR Head"},                            # import of documents issued before HRIntel (28-Dec-2026), and the letterhead
    "tplView": {"Director", "HR Head", "HR Executive", "Super Admin"}, "tplEdit": {"HR Head"}, "workflow": {"HR Head"},
    "perfAll": {"Director", "HR Head"}, "perfEdit": {"HR Head"}, "mi": {"Director"},
    "analytics": {"Director", "HR Head", "HR Executive"}, "links": {"Director", "HR Head", "Super Admin"}}


class Refuse(Exception):
    """The request cannot be carried out; `field` points at the form field."""

    def __init__(self, message: str, field: str = ""):
        super().__init__(message)
        self.field = field


class Forbidden(Exception):
    pass


class Ctx:
    def __init__(self, c, me: dict, roles, keys=None, cfg=None):
        self.c, self.me, self.id, self.keys, self.cfg = c, me, me["id"], keys, cfg or {}
        self.people = {r["id"]: dict(r) for r in c.execute(select(employee)).mappings()}
        self.roles = {r for r in roles if r} | {"Employee"}
        self.reports: dict = {}
        for e in self.people.values():
            if e["status"] != "Relieved":
                self.reports.setdefault(e["mgr"], []).append(e["id"])
        if self.reports.get(self.id):
            self.roles.add("Reporting Manager")
        self.letters = "".join(sorted({LETTER[r] for r in self.roles if r in LETTER} | {"E"}))
        self.can = {k: bool(v & self.roles) for k, v in CAPS.items()}
        self.scope = self._scope()

    def team(self, root: str) -> set:
        """Everyone below `root`; a loop in the reporting lines cannot hang it."""
        seen, todo = set(), [root]
        while todo:
            for x in self.reports.get(todo.pop(), []):
                if x not in seen and x != root:
                    seen.add(x)
                    todo.append(x)
        return seen

    def _scope(self) -> set:
        if set(self.letters) & set("DHF"):
            return set(self.people)
        s = {self.id}
        if "M" in self.letters:
            s |= self.team(self.id)
        if "Department Head" in self.roles:
            s |= {e["id"] for e in self.people.values() if e["dept"] == self.me["dept"]}
        return s

    def need(self, cap: str) -> None:
        if not self.can[cap]:
            raise Forbidden("Your role does not include this action.")

    def need_scope(self, emp_id: str) -> dict:
        if emp_id not in self.scope or emp_id not in self.people:
            raise Forbidden("This employee is not in your access.")
        return self.people[emp_id]

    def sees_pay(self, emp_id: str) -> bool:
        return self.can["pay"] or emp_id == self.id

    def name(self, emp_id: str) -> str:
        return self.people[emp_id]["name"] if emp_id in self.people else emp_id or "—"

    # ── approvals ───────────────────────────────────────────────────────────
    def holders(self, role: str) -> list:
        from .schema import app_user
        rows = self.c.execute(select(app_user.c.emp_id, app_user.c.roles).where(app_user.c.active.is_(True))).all()
        return [e for e, r in rows if role in r.split(",")]

    def first_approver(self, emp_id: str) -> str:
        """The reporting manager; with none, the HR Head, then the Director. Never the person themself."""
        m = self.people[emp_id]["mgr"]
        if m and m != emp_id and self.people.get(m, {}).get("status", "Relieved") != "Relieved":
            return m
        for role in ("HR Head", "Director"):
            for h in self.holders(role):
                if h != emp_id:
                    return h
        return ""

    def may_decide(self, row: dict) -> bool:
        return row["emp_id"] != self.id and (row["approver"] == self.id or self.can["decideAll"])
