# HRIntel web application (`hrintel_app/run.py`)

Phase 1 of the approved HRIntel proposal: Foundation and Attendance. Menus of later phases are hidden until they are built.

## Start

| File | What it opens |
|---|---|
| `Start HRIntel Demo.bat` | Fictional sample data on this computer only, <http://localhost:8621>. Switch roles with "Viewing As". Everything entered is lost at the next start. |
| `Start HRIntel.bat` | Your company data, <http://localhost:8620>. Keep the window open; close it to stop HRIntel. |

The first start of the real application asks, on the computer where it runs, for the first login (Super Admin, and Director or HR Head).

## First setup

1. Start `Start HRIntel.bat` and create the first login.
2. **Employees > Employee Master > Import From Excel**: download the template, fill it, select it. Nothing is saved until every row is correct.
   The **Biometric ID** is the user number on the attendance device; without it a person has no attendance and is never marked absent.
3. Connect the attendance (below). Unknown device users appear on the Attendance Overview and are linked there.
4. **Configuration > Rules**: check the Draft rules. They use sample values until a Director approves them.
5. **Leave Management > Annual Holiday Calendar**: enter the dates, submit, approve, publish.
6. **Administration > Users**: create logins. Each person sets a password with a one-time link (48 hours).

## Configuration (`config/config.yaml` > `hrintel`, machine overrides in `config/config.local.yaml`)

| Key | Meaning |
|---|---|
| `host` | `127.0.0.1` = this computer only; `0.0.0.0` = other office PCs can open it (allow the port in the Windows firewall) |
| `port` | 8620; the sample copy uses the next port |
| `database_url` | empty = `data/hrintel.db` (SQLite). Other SQLAlchemy URLs are accepted but not tested yet |
| `attendance_source` | `none`, `drive` (Google Sheets of `pyAttendanceSqlLoad.py`) or `csv` (its `--dry-run` folder) |
| `refresh_minutes` | how often new punches are read |
| `email_mode` | `log` records notices only, `test` sends all to `test_mailbox`, `live` sends to employees |
| `backup_keep` | nightly copies kept in `output/backups` |

HRIntel only reads the source. Today's attendance is as fresh as the last run of the attendance load, which is scheduled daily at 10 PM.
The connection uses plain HTTP: use it only inside the office network, or put it behind an HTTPS proxy.

## Calculation

- First punch = In-Time, last = Out-Time. Punches within 5 minutes count once. One punch only = Missing Punch, a half day until regularized.
- General shift 10:00 to 19:00, Sunday off, 10 minutes grace, 9 hours per day, 54 per week.
- A shortfall up to 15 minutes is waived once a week, then ₹100 per day. Above 15 minutes it is rounded up to full hours at the hourly rate.
  More than 5 shortfalls in a month are reported. The week runs Monday to Sunday, also across a month end.
- A Half Day is not deducted a second time by the hour. Amounts are indicative; payroll is a later phase.
- A day is judged only when the source has been read until 2 hours after the shift end. Until then it shows Awaiting Data.
- Rules, shifts and leave have effective dates: a change never rewrites earlier days. The person who proposes a change cannot approve it.
- Earned Leave: 1.5 days on the 1st of each month. Every balance is the sum of its ledger.

## Data protection

- The server filters every response by role; hidden fields never reach the browser.
- PAN, UAN, PF, ESIC, bank account and IFSC are encrypted, shown masked, and each reveal needs a reason and is logged.
- Raw punches and the audit log cannot be changed or deleted.
- **Back up two things together:** `output/backups` and `credentials/hrintel_data.key`. Without the key the encrypted fields cannot be read.

## Files

`hrintel/`: `engine.py` (calculation), `rules.py`, `attendance.py`, `importer.py`, `service.py` (actions), `access.py` (permissions),
`snapshot.py` (what each role receives), `server.py`, `security.py`, `notify.py`, `employee_import.py`, `demo.py`, `schema.py`, `seed.py`, `clock.py`.
`web/`: the approved screens, plain JavaScript without a build step. Tests: `tests/test_hrintel.py`. Log: `logs/hrintel.log`.
