"""
================================================================================
  IntelliBI HR Automation - attendance load alerts  (common/load_alerts.py)
  ------------------------------------------------------------------------------
  Turns the result of one load run into at most one e-mail to the person who looks after it:
    * FAILED   - a table failed, or the run could not start (SQL Server, Google, a stuck earlier run)
    * WARNING  - loaded, but Drive holds fewer rows than SQL Server, or a source has stopped delivering
    * RECOVERED - the next run is clean again
  A problem that stays the same is repeated at most every `repeat_hours` (default 24), so a PC left
  broken over a weekend sends a reminder a day, not eight e-mails a day. State: cache/attendance_load_alerts.json.
  Pure logic: the sender is passed in, so it is tested without a mail server.
================================================================================
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import smtplib
from email.message import EmailMessage
from typing import Callable, Dict, List, Optional


def _signature(items: List[str]) -> str:
    return hashlib.sha1("\n".join(sorted(items)).encode("utf-8")).hexdigest()[:12]


class Alerter:
    def __init__(self, state_path: str, send: Callable[[str, str], None], now: Optional[Callable[[], _dt.datetime]] = None,
                 repeat_hours: float = 24, machine: str = ""):
        self.path, self.send, self.repeat, self.machine = state_path, send, repeat_hours, machine
        self.now = now or _dt.datetime.now
        self.state: Dict = {}
        if os.path.exists(state_path):
            try:
                with open(state_path, encoding="utf-8") as fh:
                    self.state = json.load(fh) or {}
            except Exception:  # noqa: BLE001 - a damaged state only means one extra e-mail
                self.state = {}

    def _save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh, indent=2, sort_keys=True)
        os.replace(tmp, self.path)

    def evaluate(self, run_id: str, failed: List[str], warnings: List[str]) -> str:
        """`failed` and `warnings` are short human lines. Returns what was done: sent-failed, sent-warning,
        sent-recovered, reminder-suppressed or clean."""
        now = self.now()
        level = "failed" if failed else "warning" if warnings else "clean"
        lines = failed + warnings
        sig = _signature(lines)
        prev = self.state.get("level", "clean")
        out = "clean"
        if level == "clean":
            if prev != "clean":
                self.send(f"HR attendance load: recovered ({self.machine or 'this PC'})",
                          f"The attendance load is clean again (run {run_id}).\n\nEarlier problem: "
                          + "; ".join(self.state.get("lines", [])[:6]))
                out = "sent-recovered"
            self.state = {"level": "clean"}
        else:
            last = self.state.get("sent_at", "")
            same = self.state.get("sig") == sig and prev == level
            due = not last or (now - _dt.datetime.fromisoformat(last)).total_seconds() >= self.repeat * 3600
            if not same or due:
                head = "FAILED" if level == "failed" else "needs a look"
                body = [f"The HR attendance load {head} (run {run_id}, {self.machine or 'this PC'}).", ""]
                if failed:
                    body += ["Failed:"] + [f"  - {x}" for x in failed] + [""]
                if warnings:
                    body += ["Warnings:"] + [f"  - {x}" for x in warnings] + [""]
                body += ["Details: logs\\pyAttendanceSqlLoad.log on this PC, and the Drive sheet 06 Logs > HR Attendance Load Log.",
                         "A problem that stays the same is reported again after "
                         f"{self.repeat:g} hours; a clean run sends one 'recovered' message."]
                self.send(f"HR attendance load {head} ({self.machine or 'this PC'})", "\n".join(body))
                out = "sent-" + level
                self.state = {"level": level, "sig": sig, "sent_at": now.isoformat(timespec="seconds"), "lines": lines[:20]}
            else:
                out = "reminder-suppressed"
                self.state.update(level=level, lines=lines[:20])
        self._save()
        return out


def smtp_sender(cfg: dict, creds_file: str, recipients: List[str]) -> Callable[[str, str], None]:
    """Sends through the HR mailbox of HRIntel (credentials/hr_mail.json). Without recipients the mailbox writes to itself."""
    def send(subject: str, body: str) -> None:
        with open(creds_file, encoding="utf-8") as fh:
            c = json.load(fh)
        user, pw = c["username"], c["password"]
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = user, ", ".join(recipients or [user]), subject
        msg.set_content(body)
        with smtplib.SMTP(str(cfg.get("smtp_host", "smtp.gmail.com")), int(cfg.get("smtp_port", 587)), timeout=30) as s:
            s.starttls()
            s.login(user, pw)
            s.send_message(msg)
    return send
