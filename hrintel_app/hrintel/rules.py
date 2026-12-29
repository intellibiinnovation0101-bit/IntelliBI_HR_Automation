"""The rule master: which value applies to an employee on a date. Nothing here is a constant in a screen or engine."""
from __future__ import annotations

from bisect import bisect_left, bisect_right

from sqlalchemy import select

from . import memo
from .schema import employee, rule, rule_version

# the most specific scope wins; inside one scope the higher priority, then the newer version
RANK = {"Organization": 0, "Branch": 1, "Department": 2, "Designation": 3, "Employee": 4}
_FIELD = {"Branch": "branch", "Department": "dept", "Designation": "desig", "Employee": "id"}


def applies(level: str, target: str, emp: dict | None) -> bool:
    return level == "Organization" or bool(emp) and emp.get(_FIELD[level]) == target


def _load(c) -> tuple:
    """(versions by key, where the answers can change, the shared answers of this request)."""
    by_key: dict = {}
    q = select(rule.c.key, rule_version).join(rule_version, rule_version.c.rule_id == rule.c.id).where(
        rule.c.key != "", rule_version.c.status.in_(("Active", "Superseded", "Draft")))
    for r in c.execute(q).mappings():
        by_key.setdefault(r["key"], []).append(dict(r))
    rows = [x for vs in by_key.values() for x in vs]
    targets = tuple((f, frozenset(x["target"] for x in rows if x["scope"] == level)) for level, f in _FIELD.items())
    return by_key, (sorted({x["eff"] for x in rows}), sorted({x["till"] for x in rows if x["till"]}), targets), {}


class Rules:
    """Every version, loaded once per request."""

    def __init__(self, c, overrides: dict | None = None):
        self.over = overrides or {}
        # 29-Dec-2026 (speed): one read of the rule master per request, shared by every Rules(c) of that request
        self.by_key, self._cuts, shared = memo.get(c, "rules", lambda: _load(c))
        self._memo: dict = {} if self.over else shared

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
        # 29-Dec-2026 (speed): the answer depends on the date only through the dates at which a version starts or ends,
        # and on the employee only through the fields a version names. Two calls alike in both share one answer.
        effs, tills, targets = self._cuts
        k = (bisect_right(effs, d), bisect_left(tills, d),
             tuple(emp.get(f) if emp and emp.get(f) in t else None for f, t in targets))
        if k not in self._memo:
            self._memo[k] = {key: self.value(key, d, emp) for key in set(self.by_key) | set(self.over)}
        return self._memo[k]


def text_of(fmt: str, num, text: str) -> str:
    return fmt.replace("{n}", f"{num:g}") if fmt and num is not None else text


def emp_dict(c, emp_id: str) -> dict:
    r = c.execute(select(employee).where(employee.c.id == emp_id)).mappings().first()
    return dict(r) if r else {}
