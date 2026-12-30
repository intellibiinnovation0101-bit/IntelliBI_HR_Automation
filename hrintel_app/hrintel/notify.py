"""
Notices: written to the notification table (queue and log in one), each event once.

hrintel.email_mode decides what happens next:
  log   nothing is sent; HR and the Director read the notices in HRIntel (the default)
  test  every notice goes to test_mailbox, never to the employee
  live  notices go to the employee, with the manager and HR in copy where the event says so
"""
from __future__ import annotations

import datetime as dt
import json
import smtplib
from email.message import EmailMessage

from sqlalchemy import insert, select, update

from . import clock, flow, onboarding
from .attendance import Shifts, coverage, get_setting, put_setting, settled
from .rules import Rules
from .schema import app_user, approval_step, comp_off, employee, leave_app, notification, notification_rule, regularization
from .service import hm, hourly_rate, month_rows
from .engine import assess

MAX_TRIES = 5


def nice(d: str) -> str:
    x = dt.date.fromisoformat(d)
    return f"{x.day} {x:%b %Y}"


def _queue(c, mode: str, key: str, event: str, emp: dict, copy: dict, subject: str, lines: list, day: bool = True) -> int:
    """`copy` holds the addresses of the manager and of HR; the notification rule of the event decides who is in copy."""
    r = c.execute(select(notification_rule).where(notification_rule.c.event == event)).mappings().first()
    if r and not r["active"] or c.execute(select(notification.c.id).where(notification.c.key == key)).first():
        return 0
    cc = [copy["mgr"]] * bool(r and r["cc_mgr"]) + copy["hr"] * bool(r and r["cc_hr"])
    body = f"Dear {emp['name']},\n\n" + "\n".join(lines)
    body += "\n\nIf this is not correct, open HRIntel > My Workspace > Attendance and request a regularization." if day else ""
    body += ("\n\nRegards,\nHuman Resources\nIntelliBI Innovations Technologies")
    c.execute(insert(notification).values(key=key, event=event, emp_id=emp["id"], to_addr=emp["email"], cc_addr=", ".join(a for a in cc if a and a != emp["email"]),
                                          subject=subject, body=body, status="Recorded" if mode == "log" else "Queued", at=clock.stamp()))
    return 1


def scan(c, cfg: dict) -> int:
    """Creates the notices of completed days. Days before notices were first switched on are never announced."""
    today, mode = clock.today(), cfg.get("email_mode", "log")
    start = get_setting(c, "notices_from")
    if not start:
        start = today
        put_setting(c, "notices_from", start)
    start = max(start, clock.add_days(today, -7))
    R, n = Rules(c), 0
    people = {r["id"]: dict(r) for r in c.execute(select(employee)).mappings()}
    hr = [people[e]["email"] for e, roles in c.execute(select(app_user.c.emp_id, app_user.c.roles).where(app_user.c.active.is_(True))) if "HR Head" in roles.split(",")]
    S, cover = Shifts(c), coverage(c)
    for ym in sorted({d[:7] for d in clock.days(start, today)}):
        for eid, rows in month_rows(c, ym).items():
            e = people[eid]
            copy = dict(mgr=people.get(e["mgr"], {}).get("email", ""), hr=hr)
            a = assess(rows, ym, lambda d, e=e: R.values(d, e), hourly_rate(c, e, ym, R))
            for r in rows:
                d = r["d"]
                if d < start or not d.startswith(ym) or not settled(cover, d, S.of(e, d)):
                    continue
                if r["late"]:
                    n += _queue(c, mode, f"late:{eid}:{d}", "Late Arrival", e, copy, f"Late arrival on {nice(d)}",
                                [f"Your punch-in on {nice(d)} was at {hm(r['in_m'])}, {r['late']} minutes after the shift start."])
                if r["early"]:
                    n += _queue(c, mode, f"early:{eid}:{d}", "Early Departure", e, copy, f"Early departure on {nice(d)}",
                                [f"Your punch-out on {nice(d)} was at {hm(r['out_m'])}, {r['early']} minutes before the shift end."])
                if r["st"].startswith("Missing"):
                    n += _queue(c, mode, f"missing:{eid}:{d}", r["st"], e, copy, f"{r['st']} on {nice(d)}",
                                [f"The attendance device has no {'punch-in' if r['in_m'] is None else 'punch-out'} for you on {nice(d)}. "
                                 "The day counts as a half day until a regularization request is approved."])
            for s in a["rows"]:
                if s["d"] >= start:
                    n += _queue(c, mode, f"short:{eid}:{s['d']}", "Shortfall Fine" if s["kind"] == "Fine" else "Insufficient Working Hours", e, copy,
                                f"Working-hours shortfall on {nice(s['d'])}", [f"Your working hours on {nice(s['d'])} were {s['short']} minutes short.", s["why"]])
            if a["escalate"] and a["rows"][-1]["d"] >= start:
                n += _queue(c, mode, f"repeat:{eid}:{ym}", "Repeated Violations", e, copy, f"Repeated working-hours shortfalls in {ym}",
                            [f"{a['count']} working-hours shortfalls were recorded in {ym}, above the threshold."])
    to = lambda e: dict(mgr=people.get(e["mgr"], {}).get("email", ""), hr=hr)  # noqa: E731
    late = [(r["id"], r["approver"], what, r["emp_id"], r["on"], r["status"][:1]) for table, what in ((leave_app, "leave application"), (regularization, "attendance regularization request"))
            for r in c.execute(select(table).where(table.c.status.in_(("Pending", "Cancellation Requested")), table.c.on <= clock.add_days(today, -2))).mappings()]
    late += [(f"{r['kind']}-{r['rec']}-{r['level']}", r["approver"], flow.KINDS[r["kind"]][0] + " request", r["emp_id"] or r["raised_by"], r["on"], "P")
             for r in c.execute(select(approval_step).where(approval_step.c.status == "Pending", approval_step.c.due < today)).mappings()]
    for rec, who, what, emp, on, st in late:
        a = people.get(who)
        if a:
            n += _queue(c, mode, f"pending:{rec}:{who}:{st}", "Pending Approval", a, to(a), f"{what[0].upper() + what[1:]} is waiting for your decision",
                        [f"The {what} {rec if '-' not in rec[3:] else ''} of {people.get(emp, {}).get('name', 'a colleague')} has been waiting since {nice(on)}. Open HRIntel > My Tasks."], False)
    for r in c.execute(select(comp_off).where(comp_off.c.on >= clock.add_days(today, -14))).mappings():   # Compensatory Off (24-Dec-2026)
        e, a = people.get(r["emp_id"]), people.get(r["approver"])
        if r["status"] == "Pending" and a and e:
            n += _queue(c, mode, f"co:{r['id']}:pending", "Compensatory Off Awaiting Approval", a, to(a), f"Compensatory Off claim of {e['name']} awaits your decision",
                        [f"{e['name']} worked on {r['hname'] or 'a holiday'} ({nice(r['d'])}). Approving credits {r['days']:g} day(s) of Compensatory Off.",
                         "Open HRIntel > Tasks."], False)
        elif r["status"] == "Credited" and e:
            n += _queue(c, mode, f"co:{r['id']}:credited", "Compensatory Off Credited", e, to(e), f"{r['days']:g} day(s) of Compensatory Off credited",
                        [f"For working on {r['hname'] or 'a holiday'} ({nice(r['d'])}), {r['days']:g} day(s) of Compensatory Off were added to your balance.",
                         "You can use it from HRIntel > My Workspace > Leave > Apply For Leave."], False)
    if clock.weekday(today) >= 4:                    # Friday to Sunday: the coming week's roster is due
        from .roster import missing
        nxt = clock.add_days(today, 7 - clock.weekday(today))
        for m, ids in missing(c, S, people, nxt).items():
            a = people.get(m)
            if a:
                n += _queue(c, mode, f"roster-missing:{m}:{nxt}", "Roster Missing", a, to(a), f"Roster for the week of {nice(nxt)} is missing",
                            [f"No roster is prepared yet for the week of {nice(nxt)} for: {', '.join(people[i]['name'] for i in ids)}.",
                             "Without one, their usual shift and weekly off apply. Open HRIntel > Daily Attendance > Roster."], False)
    ends = onboarding.prob_ends(c, R, people)
    for e in people.values():
        if e["status"] == "Probation" and e["mgr"] in people:
            end = ends.get(e["id"], "")
            if today <= end <= clock.add_days(today, 30):
                m = people[e["mgr"]]
                n += _queue(c, mode, f"probation:{e['id']}:{end}", "Probation Completion", m, to(m), f"Probation of {e['name']} ends on {nice(end)}",
                            [f"The probation of {e['name']} ({e['desig']}) ends on {nice(end)}. Please complete the review."], False)
    return n


def send(engine, cfg: dict, lock, credentials) -> int:
    """Delivers the queue in test or live mode. Each message is marked before the next one is tried."""
    mode = cfg.get("email_mode", "log")
    if mode not in ("test", "live") or mode == "test" and not cfg.get("test_mailbox"):
        return 0
    with engine.connect() as c:
        rows = [dict(r) for r in c.execute(select(notification).where(notification.c.status == "Queued", notification.c.tries < MAX_TRIES).limit(50)).mappings()]
    if not rows:
        return 0
    login, sent = json.loads(credentials.read_text(encoding="utf-8")), 0
    with smtplib.SMTP(cfg.get("smtp_host", "smtp.gmail.com"), int(cfg.get("smtp_port", 587)), timeout=30) as s:
        s.starttls()
        s.login(login["username"], login["password"])
        for r in rows:
            m = EmailMessage()
            m["From"], m["Subject"] = login["username"], ("[TEST] " if mode == "test" else "") + r["subject"]
            m["To"] = cfg["test_mailbox"] if mode == "test" else r["to_addr"]
            if mode == "live" and r["cc_addr"]:
                m["Cc"] = r["cc_addr"]
            m.set_content(r["body"] if mode == "live" else f"Test mode. Would go to: {r['to_addr']}; Cc: {r['cc_addr'] or 'none'}\n\n{r['body']}")
            vals = dict(status="Sent To Test Mailbox" if mode == "test" else "Sent", sent_at=clock.stamp(), error="")
            try:
                if not m["To"]:
                    raise ValueError("No e-mail address on the employee record")
                s.send_message(m)
                sent += 1
            except (smtplib.SMTPException, ValueError) as e:
                tries = r["tries"] + 1
                vals = dict(status="Failed" if tries >= MAX_TRIES else "Queued", tries=tries, error=str(e)[:300])
            with lock, engine.begin() as c:
                c.execute(update(notification).where(notification.c.id == r["id"]).values(**vals))
    return sent
