"""
HRIntel database tables (SQLAlchemy Core). Dates are ISO text (yyyy-mm-dd), times of day are minutes after midnight.

raw_punch is never edited; attendance_day is rebuilt from it. audit_log only ever grows. Values with a past (rules,
shifts, salaries) are dated rows, never overwritten.
"""
from __future__ import annotations

from sqlalchemy import (Boolean, Column, Float, Index, Integer, LargeBinary, MetaData, String, Table, Text,
                        UniqueConstraint, create_engine, event)

md = MetaData()
D, TS, ID = String(10), String(19), String(20)


def _c(name, type_=None, **kw):
    if type_ is None:
        type_ = String(200)
    if isinstance(type_, String) and not kw.get("primary_key") and "nullable" not in kw:
        kw.update(nullable=False, default="", server_default="")
    return Column(name, type_, **kw)


employee = Table(
    "employee", md, _c("id", ID, primary_key=True), _c("name"), _c("dept"), _c("desig"), _c("mgr", ID), _c("branch"),
    _c("doj", D), _c("type", String(40)), _c("status", String(40)), _c("bio", String(40), nullable=True),
    _c("email"), _c("personal_email"), _c("phone", String(40)), _c("dob", D), _c("lwd", D), _c("confirm_on", D),
    _c("emg_name"), _c("emg_rel", String(60)), _c("emg_phone", String(40)), _c("created_at", TS),
    UniqueConstraint("bio", name="uq_employee_bio"))
employee_sensitive = Table(
    "employee_sensitive", md, _c("emp_id", ID, primary_key=True),
    *[_c(n, Text, nullable=True) for n in ("pan", "uan", "pf_no", "esic", "bank_name", "bank_account", "ifsc")])
employee_history = Table(
    "employee_history", md, Column("id", Integer, primary_key=True), _c("emp_id", ID, index=True), _c("eff", D),
    _c("kind", String(60)), _c("detail", String(400)), _c("by_id", ID), _c("at", TS))
employee_salary = Table(
    "employee_salary", md, Column("id", Integer, primary_key=True), _c("emp_id", ID, index=True), _c("eff", D),
    Column("ctc", Integer, nullable=False), _c("reason"), _c("by_id", ID), _c("at", TS))
app_user = Table(
    "app_user", md, _c("emp_id", ID, primary_key=True), _c("email", unique=True), _c("hash"), _c("roles"),
    Column("active", Boolean, nullable=False, default=True), Column("valid_from", Integer, nullable=False, default=0),
    _c("setup_hash"), Column("setup_exp", Integer, nullable=False, default=0), _c("last_login", TS))

raw_punch = Table(
    "raw_punch", md, Column("id", Integer, primary_key=True), _c("user_id", String(40)), _c("at", TS),
    _c("device", String(40)), _c("source"), _c("source_id", String(60)), _c("loaded_at", TS),
    UniqueConstraint("user_id", "at", name="uq_raw_punch"), Index("ix_raw_at", "at"))
sync_run = Table(
    "sync_run", md, Column("id", Integer, primary_key=True), _c("started", TS), _c("finished", TS),
    _c("mode", String(40)), Column("rows_read", Integer, default=0), Column("inserted", Integer, default=0),
    _c("status", String(20)), _c("note", String(500)), _c("coverage", TS))
attendance_day = Table(
    "attendance_day", md, _c("emp_id", ID, primary_key=True), _c("d", D, primary_key=True), _c("st", String(30)),
    Column("in_m", Integer), Column("out_m", Integer), Column("orig_in", Integer), Column("orig_out", Integer),
    _c("orig_st", String(30)), Column("work", Integer, default=0), Column("eff", Integer, default=0),
    Column("credit", Integer, default=0), Column("short", Integer, default=0), Column("late", Integer, default=0),
    Column("early", Integer, default=0), Column("late_c", Integer, default=0), Column("early_c", Integer, default=0),
    # weekly hours adjustment (24-Dec-2026): hours earned above the day's requirement, balance used on this day, and the
    # real late / early minutes a fully covered day no longer shows
    Column("earn", Integer, default=0), Column("adj", Integer, default=0), Column("late_a", Integer, default=0), Column("early_a", Integer, default=0),
    _c("shift", String(20)), _c("src", String(60)), _c("reg_id", ID),
    _c("leave_id", ID), _c("raw", String(400)), Index("ix_day_d", "d"))
shift = Table(
    "shift", md, Column("id", Integer, primary_key=True), _c("code", String(20)), _c("name"),
    Column("start_m", Integer, nullable=False), Column("end_m", Integer, nullable=False),
    Column("brk", Integer, nullable=False, default=0), _c("off_days", String(20)), _c("eff", D), _c("till", D),
    _c("status", String(30)), _c("by_id", ID), _c("appr_id", ID), _c("note"))
shift_alloc = Table(
    "shift_alloc", md, Column("id", Integer, primary_key=True), _c("level", String(20)), _c("target"),
    _c("code", String(20)), _c("eff", D), _c("by_id", ID), _c("at", TS), _c("till", D),
    _c("timing", String(10)), _c("off_mode", String(10)), _c("off_days", String(20)),
    # attendance concessions (24-Dec-2026): minutes allowed and times per week, per type; empty = no concession
    Column("late_min", Integer), Column("late_n", Integer), Column("early_min", Integer), Column("early_n", Integer),
    # weekly hours adjustment (24-Dec-2026): 1 on, 0 off, empty = not set here; most minutes one day may use, empty = no limit
    Column("wadj", Integer), Column("wadj_max", Integer))
# A weekly roster: one version of the plan for some employees in one Monday-to-Sunday week. The newest approved
# version of a day wins; older versions stay as the schedule history.
roster_week = Table(
    "roster_week", md, Column("id", Integer, primary_key=True), _c("ws", D, index=True), _c("status", String(30)),
    _c("by_id", ID), _c("at", TS), _c("appr_id", ID), _c("decided_at", TS), _c("reason", String(500)))
roster_day = Table(
    "roster_day", md, Column("id", Integer, primary_key=True), Column("rw", Integer, nullable=False, index=True),
    _c("emp_id", ID, index=True), _c("d", D), _c("code", String(20)))
# Where an employee belonged from a date on, so a later move does not change how past days are judged
emp_place = Table(
    "emp_place", md, Column("id", Integer, primary_key=True), _c("emp_id", ID, index=True), _c("eff", D),
    _c("dept"), _c("desig"), _c("branch"))
regularization = Table(
    "regularization", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("d", D), _c("kind", String(60)),
    Column("req_in", Integer), Column("req_out", Integer), _c("reason", String(500)), _c("status", String(30)),
    _c("on", D), _c("approver", ID), _c("decided_by", ID), _c("decided_at", TS), _c("decision_note", String(500)))
# Compensatory Off earned by working on a holiday (24-Dec-2026): one claim per employee and holiday date
comp_off = Table(
    "comp_off", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("d", D), _c("hname"), Column("days", Float, nullable=False),
    _c("status", String(20)), _c("on", D), _c("approver", ID), _c("decided_by", ID), _c("decided_at", TS), _c("decision_note", String(500)),
    Column("in_m", Integer), Column("out_m", Integer), Column("work", Integer), _c("flag", String(120)),
    UniqueConstraint("emp_id", "d", name="uq_comp_off_emp_day"))

rule = Table("rule", md, _c("id", ID, primary_key=True), _c("name"), _c("cat", String(40)), _c("key", String(40)),
             _c("fmt"), _c("src", String(300)))
rule_version = Table(
    "rule_version", md, Column("id", Integer, primary_key=True), _c("rule_id", ID, index=True),
    Column("ver", Integer, nullable=False), _c("scope", String(20)), _c("target"), Column("num", Float),
    _c("text", String(300)), Column("prio", Integer, default=10), _c("eff", D), _c("till", D), _c("status", String(30)),
    _c("reason", String(500)), _c("by_id", ID), _c("appr_id", ID), _c("at", TS), _c("decided_at", TS))

leave_type = Table("leave_type", md, _c("code", String(10), primary_key=True), _c("name"), _c("basis"),
                   _c("status", String(20)), Column("paid", Boolean, default=True), Column("sort", Integer, default=0))
leave_app = Table(
    "leave_app", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("type", String(10)),
    _c("d1", D), _c("d2", D), Column("half", Boolean, default=False), Column("days", Float, nullable=False),
    _c("reason", String(500)), _c("status", String(30)), _c("on", D), _c("approver", ID), _c("decided_by", ID),
    _c("decided_at", TS), _c("decision_note", String(500)))
leave_ledger = Table(
    "leave_ledger", md, Column("id", Integer, primary_key=True), _c("emp_id", ID, index=True), _c("d", D),
    _c("kind", String(20)), Column("qty", Float, nullable=False), _c("note"), _c("key", String(80), unique=True))
holiday_cal = Table("holiday_cal", md, Column("year", Integer, primary_key=True, autoincrement=False),
                    Column("stage", Integer, nullable=False, default=0), _c("by_id", ID), _c("appr_id", ID))
holiday = Table("holiday", md, Column("id", Integer, primary_key=True), Column("year", Integer, nullable=False),
                _c("name"), _c("d", D), _c("type", String(60)), _c("mand", String(20)))

audit_log = Table("audit_log", md, Column("id", Integer, primary_key=True), _c("at", TS), _c("by_id", ID), _c("by_name"),
                  _c("act", String(80)), _c("rec", String(300)), _c("emp_id", ID, index=True), _c("was", String(500)), _c("now", String(500)))
notification = Table(
    "notification", md, Column("id", Integer, primary_key=True), _c("key", String(120), unique=True),
    _c("event", String(60)), _c("emp_id", ID), _c("to_addr", String(300)), _c("cc_addr", String(500)), _c("subject", String(300)),
    _c("body", Text, nullable=False), _c("status", String(30)), _c("at", TS), _c("sent_at", TS),
    Column("tries", Integer, default=0), _c("error", String(300)))
# 30-Dec-2026 (chat, out of office): who is on leave today without a punch-in (rebuilt every few minutes; chat gets only the ID and the last day, through Identity)
chat_away = Table("chat_away", md, _c("emp_id", ID, primary_key=True), _c("d", D), _c("until", D), _c("at", TS))
policy_ack = Table("policy_ack", md, _c("emp_id", ID, primary_key=True), _c("policy", String(40), primary_key=True), _c("at", TS))
setting = Table("setting", md, _c("k", String(60), primary_key=True), _c("v", String(500)))

# ── approvals shared by every later workflow (leave and regularization keep their own columns) ──
def _n(name, default=0, type_=Integer):
    return Column(name, type_, nullable=False, default=default)


def _j(name):                                        # JSON text
    return Column(name, Text, nullable=False, default="")


def _pk():
    return Column("id", Integer, primary_key=True)


workflow = Table("workflow", md, _pk(), _c("kind", String(30)), _n("ver", 1), _j("levels"), _c("status", String(30)), _c("by_id", ID),
                 _c("appr_id", ID), _c("reason", String(500)), _c("at", TS))
approval_step = Table(
    "approval_step", md, _pk(), _c("kind", String(30)), _c("rec", ID), _n("level", 1), _c("role", String(40)), _c("approver", ID), _c("emp_id", ID),
    _c("raised_by", ID), _c("title", String(300)), _c("status", String(20)), _c("on", D), _c("due", D), _n("days", 2), _c("by_id", ID), _c("at", TS),
    _c("note", String(500)), Index("ix_step", "kind", "rec"))
stored_file = Table("stored_file", md, _pk(), _c("ref", String(60)), _c("name"), _c("mime", String(100)), _n("size"), Column("data", LargeBinary, nullable=False),
                    _c("by_id", ID), _c("at", TS))

# ── recruitment and onboarding ──
requisition = Table(
    "requisition", md, _c("id", ID, primary_key=True), _c("dept"), _c("desig"), _n("n", 1), _c("exp", String(60)), _c("skills", String(500)), _j("jd"),
    _c("type", String(40)), Column("ctc", Integer), _c("hm", ID), _c("prio", String(20)), _c("tjd", D), _c("status", String(30)), _c("on", D), _c("by_id", ID),
    _c("opened_on", D), _c("closed_on", D))
candidate = Table(
    "candidate", md, _c("id", ID, primary_key=True), _c("name"), _c("phone", String(40)), _c("phone_n", String(20), index=True), _c("email"), _c("req", ID),
    _c("stage", String(40)), _c("src", String(60)), _c("company"), _c("cur_desig"), Column("texp", Float), Column("rexp", Float), Column("cctc", Integer),
    Column("ectc", Integer), _c("np", String(40)), _c("rec_id", ID), Column("resume", Integer), _c("on", D), _c("dup", ID), _c("emp_id", ID), _j("note"))
candidate_event = Table("candidate_event", md, _pk(), _c("cand", ID, index=True), _c("at", TS), _c("by_id", ID), _c("kind", String(20)), _c("was", String(60)),
                        _c("now", String(300)), _c("note", String(500)))
interview = Table(
    "interview", md, _c("id", ID, primary_key=True), _c("cand", ID, index=True), _c("round", String(40)), _c("on", D), _c("at", String(5)), _c("by_id", ID),
    _c("mode", String(40)), _c("status", String(30)), Column("rating", Float), _c("rec", String(60)), _j("fb"), _c("note", String(500)), _c("set_by", ID))
offer = Table(
    "offer", md, _c("id", ID, primary_key=True), _c("cand", ID), _c("desig"), _c("dept"), _c("doj", D), Column("ctc", Integer, nullable=False), _c("mgr", ID),
    _c("type", String(40)), _c("location"), _c("incentive"), _n("prob", 6), _n("notice", 60), _c("status", String(30)), _j("letter"), _n("tpl_ver", 0), _c("by_id", ID),
    _c("on", D), _c("sent_on", D), _c("done_on", D), Column("signed", Integer), _c("note", String(500)))
onb_case = Table("onb_case", md, _c("id", ID, primary_key=True), _c("cand", ID), _c("offer", ID), _c("emp_id", ID), _c("name"), _c("desig"), _c("dept"), _c("doj", D),
                 _c("mgr", ID), _c("status", String(30)), _c("on", D))
check_template = Table("check_template", md, _pk(), _c("kind", String(10)), _n("sort"), _c("name"), _c("owner", String(60)), _n("days"), _c("rule", String(20)),
                       _n("active", True, Boolean))
check_item = Table("check_item", md, _pk(), _c("kind", String(10)), _c("rec", ID, index=True), _n("sort"), _c("name"), _c("owner", String(60)), _c("due", D),
                   _c("rule", String(20)), _c("done_by", ID), _c("done_at", TS))
verification = Table("verification", md, _pk(), _c("case_id", ID, index=True), _n("sort"), _c("name"), _c("status", String(20)), _c("by_id", ID), _c("at", TS),
                     _c("note", String(300)), Column("file", Integer))
training = Table("training", md, _c("id", ID, primary_key=True), _c("type", String(60)), _c("who"), _c("emp_id", ID), _c("case_id", ID), _c("by_id", ID), _c("on", D),
                 _c("at", String(5)), _c("status", String(20)), _c("fb", String(500)))
probation_review = Table("probation_review", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("by_id", ID), _c("on", D), _c("outcome", String(30)),
                         _c("new_end", D), Column("rating", Float), _c("note", String(500)), _c("status", String(30)))

# ── offboarding ──
resignation = Table(
    "resignation", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("on", D), _c("reason", String(500)), _n("np", 60), _c("plwd", D), _c("alwd", D),
    _n("waiver"), _n("waived"), _c("status", String(40)), _c("exit", String(40)), _c("done_on", D))
settlement = Table(
    "settlement", md, _c("id", ID, primary_key=True), _c("emp_id", ID), _c("res", ID), _c("status", String(30)), _j("lines"), _n("total"), _c("on", D), _c("by_id", ID),
    _c("paid_on", D), _c("ref"), _j("incentives"))

# ── payroll ──
salary_structure = Table(
    "salary_structure", md, _c("id", ID, primary_key=True), _c("name"), _c("scope", String(20)), _c("target"), _c("eff", D), _c("till", D), _j("parts"),
    _c("status", String(30)), _c("by_id", ID), _c("appr_id", ID), _c("at", TS), _c("reason", String(500)))
pay_profile = Table("pay_profile", md, _c("emp_id", ID, primary_key=True), _n("pf", False, Boolean), _n("esic", False, Boolean), _n("pt", True, Boolean), _n("tds"),
                    _c("by_id", ID), _c("at", TS))
payroll_run = Table("payroll_run", md, _c("ym", String(7), primary_key=True), _n("stage", 0), _n("ver", 1), _c("calc_at", TS), _c("by_id", ID), _c("locked_at", TS),
                    _c("published_at", TS), _c("note", String(500)))
payroll_line = Table("payroll_line", md, _pk(), _c("ym", String(7), index=True), _c("emp_id", ID), _n("net"), _j("data"), _c("hold", String(300)),
                     UniqueConstraint("ym", "emp_id", name="uq_pay_line"))
payroll_archive = Table("payroll_archive", md, _pk(), _c("ym", String(7)), _n("ver", 1), _c("emp_id", ID), _n("net"), _j("data"), _c("hold", String(300)), _c("at", TS))
pay_adjust = Table("pay_adjust", md, _pk(), _c("ym", String(7), index=True), _c("emp_id", ID), _c("kind", String(30)), _n("amount"), _c("note", String(300)), _c("by_id", ID),
                   _c("at", TS))
pay_compare = Table("pay_compare", md, _pk(), _c("ym", String(7)), _c("emp_id", ID), _n("net"), _c("note", String(300)), _c("by_id", ID), _c("at", TS),
                    UniqueConstraint("ym", "emp_id", name="uq_pay_compare"))
compliance = Table("compliance", md, _c("k", String(30), primary_key=True), _c("by_id", ID), _c("at", TS), _c("note", String(300)))
incentive_rule = Table(
    "incentive_rule", md, _c("id", ID, primary_key=True), _c("name"), _c("scope", String(20)), _c("target"), _c("mode", String(20)), _c("unit", String(60)), _j("slabs"),
    Column("cap", Integer), _c("status", String(30)), _c("by_id", ID), _c("appr_id", ID), _c("at", TS), _c("reason", String(500)))
incentive = Table(
    "incentive", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("ym", String(7)), _c("rule", ID), Column("target", Float), Column("actual", Float),
    _c("basis", String(400)), _n("sys"), Column("adj", Integer), _c("adj_reason", String(500)), _c("adj_by", ID), _c("adj_on", D), _c("status", String(30)), _c("on", D),
    _c("by_id", ID), _c("paid", String(20)))

# ── documents ──
doc_template = Table("doc_template", md, _c("id", ID, primary_key=True), _c("name"), _c("sign", String(60)), _c("grp", String(10)), _c("mode", String(10)),
                     _n("restricted", False, Boolean), _n("sort"))
doc_version = Table("doc_version", md, _pk(), _c("tpl", ID, index=True), _n("ver", 1), _j("text"), _c("status", String(30)), _c("by_id", ID), _c("appr_id", ID), _c("at", TS),
                    _c("reason", String(500)))
document = Table(
    "document", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("type", String(60)), _c("name"), _c("period", String(20)), _c("status", String(30)),
    _c("on", D), _n("restricted", False, Boolean), _n("pay", False, Boolean), _j("body"), Column("file", Integer), _n("tpl_ver", 0), _c("by_id", ID), _c("pub_on", D),
    _c("note", String(500)),
    _c("src", String(12)), _c("issued_on", D), _c("sha", String(64)), Column("frozen", Integer))   # 28-Dec-2026: generated / uploaded / imported, the date an imported paper was first issued, SHA-256 of its file, the final PDF kept at publication
import_batch = Table("import_batch", md, _c("id", ID, primary_key=True), _c("by_id", ID), _c("at", TS), _c("status", String(12)), _n("publish", False, Boolean), _n("made", 0))
import_item = Table("import_item", md, _pk(), _c("batch", ID, index=True), _c("name"), _n("size"), Column("data", LargeBinary, nullable=False), _c("sha", String(64)), _c("emp_id", ID),
                    _c("type", String(60)), _c("period", String(20)), _c("issued_on", D), _c("state", String(12)), _c("reason", String(300)), _c("cands", String(300)), _c("page", String(20)),
                    _c("doc_id", ID))

# ── performance ──
review_cycle = Table("review_cycle", md, _c("id", ID, primary_key=True), _c("name"), _c("kind", String(20)), _c("d1", D), _c("d2", D), _c("due", D), _c("status", String(20)),
                     _c("by_id", ID))
criteria_set = Table("criteria_set", md, _c("id", ID, primary_key=True), _c("name"), _c("scope", String(20)), _c("target"), _j("items"), _c("status", String(30)), _c("by_id", ID),
                     _c("appr_id", ID), _c("at", TS), _c("reason", String(500)))
evaluation = Table(
    "evaluation", md, _c("id", ID, primary_key=True), _c("cycle", ID, index=True), _c("emp_id", ID, index=True), _n("stage"), _c("owner", ID), _j("items"), _j("own"), _j("mgr"),
    _j("fin"), _j("notes"), Column("score_self", Float), Column("score_mgr", Float), Column("score", Float), _j("neg"), _c("done_on", D),
    UniqueConstraint("cycle", "emp_id", name="uq_evaluation"))
feedback = Table("feedback", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("on", D), _c("type", String(40)), _c("by_id", ID), _j("text"), _c("status", String(30)),
                 _n("shared", False, Boolean))
pip = Table(
    "pip", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("start", D), _n("days", 60), _c("mgr", ID), _n("every", 7), _j("reason"), _j("areas"), _j("expected"),
    _j("targets"), _j("plan"), _c("status", String(30)), _n("prog"), _c("ack_on", D), _c("outcome", String(30)), _c("outcome_note", String(500)), _c("by_id", ID), _c("ended", D))
pip_review = Table("pip_review", md, _pk(), _c("pip", ID, index=True), _c("due", D), _c("done_on", D), _c("note", String(500)), Column("prog", Integer), _c("by_id", ID))

# ── configuration ──
notification_rule = Table("notification_rule", md, _c("event", String(60), primary_key=True), _n("sort"), _c("trig"), _c("to", String(60)), _c("freq", String(60)),
                          _n("active", True, Boolean), _n("cc_mgr", False, Boolean), _n("cc_hr", False, Boolean))
quick_link = Table("quick_link", md, _pk(), _c("title"), _c("url", String(500)), _c("kind", String(40)), _n("on", True, Boolean), _n("sort"))

_IMMUTABLE = ("audit_log", "raw_punch")


def upgrade(eng) -> list:
    """Adds the columns a newer release defines to the tables of an existing database (create_all adds only tables).
    Every added column has a default, so existing rows read as before."""
    from sqlalchemy import inspect
    added, insp = [], inspect(eng)
    with eng.begin() as c:
        for t in md.sorted_tables:
            have = {col["name"] for col in insp.get_columns(t.name)}
            for col in t.columns:
                if col.name not in have:
                    typ = col.type.compile(eng.dialect)
                    dflt = col.server_default.arg if col.server_default is not None else None
                    c.exec_driver_sql(f'ALTER TABLE {t.name} ADD COLUMN {col.name} {typ}' + (f" NOT NULL DEFAULT '{dflt}'" if dflt is not None else ""))
                    added.append(f"{t.name}.{col.name}")
    return added


def brand_names(eng) -> int:
    """28-Dec-2026: the company name is IntelliBI in every employee name (a record entered as Intellibi is corrected once)."""
    from .brand import brand_name
    n = 0
    with eng.begin() as c:
        for eid, name in c.exec_driver_sql("SELECT id, name FROM employee").fetchall():
            fixed = brand_name(name)
            if fixed != name:
                c.exec_driver_sql("UPDATE employee SET name=? WHERE id=?", (fixed, eid))
                n += 1
    return n


def open_engine(url: str):
    kw = {"connect_args": {"check_same_thread": False, "timeout": 30}} if url.startswith("sqlite") else {}
    eng = create_engine(url, future=True, **kw)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _pragmas(con, _rec):
            cur = con.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    md.create_all(eng)
    upgrade(eng)
    brand_names(eng)
    from . import memo                               # 29-Dec-2026 (speed): what a request already read is kept for that request
    memo.install(eng)
    if url.startswith("sqlite"):
        with eng.begin() as c:                       # the database itself refuses a change, not only the application
            for t in _IMMUTABLE:
                for op in ("UPDATE", "DELETE"):
                    c.exec_driver_sql(f"CREATE TRIGGER IF NOT EXISTS {t}_no_{op.lower()} BEFORE {op} ON {t} "
                                      f"BEGIN SELECT RAISE(ABORT, '{t} cannot be changed'); END")
    return eng
