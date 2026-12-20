"""
HRIntel database tables (SQLAlchemy Core). Dates are ISO text (yyyy-mm-dd), times of day are minutes after midnight.

raw_punch is never edited; attendance_day is rebuilt from it. audit_log only ever grows. Values with a past (rules,
shifts, salaries) are dated rows, never overwritten.
"""
from __future__ import annotations

from sqlalchemy import (Boolean, Column, Float, Index, Integer, MetaData, String, Table, Text, UniqueConstraint,
                        create_engine, event)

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
    Column("early", Integer, default=0), _c("shift", String(20)), _c("src", String(60)), _c("reg_id", ID),
    _c("leave_id", ID), _c("raw", String(400)), Index("ix_day_d", "d"))
shift = Table(
    "shift", md, Column("id", Integer, primary_key=True), _c("code", String(20)), _c("name"),
    Column("start_m", Integer, nullable=False), Column("end_m", Integer, nullable=False),
    Column("brk", Integer, nullable=False, default=0), _c("off_days", String(20)), _c("eff", D), _c("till", D),
    _c("status", String(30)), _c("by_id", ID), _c("appr_id", ID), _c("note"))
shift_alloc = Table(
    "shift_alloc", md, Column("id", Integer, primary_key=True), _c("level", String(20)), _c("target"),
    _c("code", String(20)), _c("eff", D), _c("by_id", ID), _c("at", TS))
regularization = Table(
    "regularization", md, _c("id", ID, primary_key=True), _c("emp_id", ID, index=True), _c("d", D), _c("kind", String(60)),
    Column("req_in", Integer), Column("req_out", Integer), _c("reason", String(500)), _c("status", String(30)),
    _c("on", D), _c("approver", ID), _c("decided_by", ID), _c("decided_at", TS), _c("decision_note", String(500)))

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
policy_ack = Table("policy_ack", md, _c("emp_id", ID, primary_key=True), _c("policy", String(40), primary_key=True), _c("at", TS))
setting = Table("setting", md, _c("k", String(60), primary_key=True), _c("v", String(500)))

_IMMUTABLE = ("audit_log", "raw_punch")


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
    if url.startswith("sqlite"):
        with eng.begin() as c:                       # the database itself refuses a change, not only the application
            for t in _IMMUTABLE:
                for op in ("UPDATE", "DELETE"):
                    c.exec_driver_sql(f"CREATE TRIGGER IF NOT EXISTS {t}_no_{op.lower()} BEFORE {op} ON {t} "
                                      f"BEGIN SELECT RAISE(ABORT, '{t} cannot be changed'); END")
    return eng
