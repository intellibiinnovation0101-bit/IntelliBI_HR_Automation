"""The rule master: which value applies to an employee on a date. Nothing here is a constant in a screen or engine."""
from __future__ import annotations

from sqlalchemy import select

from .schema import employee, rule, rule_version

# the most specific scope wins; inside one scope the higher priority, then the newer version
RANK = {"Organization": 0, "Branch": 1, "Department": 2, "Designation": 3, "Employee": 4}
_FIELD = {"Branch": "branch", "Department": "dept", "Designation": "desig", "Employee": "id"}


def applies(level: str, target: str, emp: dict | None) -> bool:
    return level == "Organization" or bool(emp) and emp.get(_FIELD[level]) == target


class Rules:
    """Every version, loaded once per request."""

    def __init__(self, c, overrides: dict | None = None):
        self.over = overrides or {}
        self.by_key: dict = {}
        q = select(rule.c.key, rule_version).join(rule_version, rule_version.c.rule_id == rule.c.id).where(
            rule.c.key != "", rule_version.c.status.in_(("Active", "Superseded", "Draft")))
        for r in c.execute(q).mappings():
            self.by_key.setdefault(r["key"], []).append(dict(r))
        self._memo: dict = {}

    def value(self, key: str, d: str, emp: dict | None = None) -> float:
        if key in self.over:
            return self.over[key]
        vs = [x for x in self.by_key.get(key, []) if applies(x["scope"], x["target"], emp)]
        if not vs:
            raise KeyError(f"No rule value for {key}")
        live = [x for x in vs if x["status"] != "Draft" and x["eff"] <= d and (not x["till"] or x["till"] >= d)]
        if live:
            return max(live, key=lambda x: (RANK[x["scope"]], x["prio"], x["eff"], x["ver"]))["num"]
        approved = [x for x in vs if x["status"] != "Draft" and x["scope"] == "Organization"]
        if approved:                                  # attendance older than the first version
            return min(approved, key=lambda x: (x["eff"], x["ver"]))["num"]
        return max(vs, key=lambda x: x["ver"])["num"]     # a sample value, shown as Draft until it is approved

    def approved(self, key: str, d: str, emp: dict | None = None):
        """The value, or None while the rule is only a sample: a limit nobody approved is shown but not enforced."""
        return self.value(key, d, emp) if any(x["status"] != "Draft" for x in self.by_key.get(key, [])) else None

    def values(self, d: str, emp: dict | None = None) -> dict:
        k = (d, emp["id"] if emp else "")
        if k not in self._memo:
            self._memo[k] = {key: self.value(key, d, emp) for key in set(self.by_key) | set(self.over)}
        return self._memo[k]


def text_of(fmt: str, num, text: str) -> str:
    return fmt.replace("{n}", f"{num:g}") if fmt and num is not None else text


def emp_dict(c, emp_id: str) -> dict:
    r = c.execute(select(employee).where(employee.c.id == emp_id)).mappings().first()
    return dict(r) if r else {}
