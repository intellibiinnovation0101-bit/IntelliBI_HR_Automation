# HRIntel web application (`hrintel_app/run.py`)

All modules of the approved HRIntel proposal. Each person sees only the menus and records of their role.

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
7. **Configuration > HR Policies > Salary Components**: propose the salary structure. Until the Director approves one, the sample structure (50% Basic, 20% HRA, 5% LTA, 25% Consolidated Allowance) is used and marked as sample.
8. **Configuration > Templates**: compare each letter with your existing letter, correct it and approve it. **Approval Workflows**: check the levels and the onboarding and exit checklists.
9. **Payroll & Finance > Incentives > Rules**: the three incentive rules are drafts with sample values. Propose your own scheme.

## Modules

| Module | How it works |
|---|---|
| Talent Acquisition | Requisition (approved) > candidate > interviews and feedback > offer (approved) > sent, signed, accepted. The registration form opens WhatsApp with the text; the user presses Send. |
| Onboarding | Starts when an offer is accepted: checklist by team, document verification, induction and KT sessions, probation review and confirmation. |
| Offboarding | Resignation > reporting manager > HR > management > exit checklist > Full & Final > experience and relieving letters. |
| Payroll & Finance | Attendance > leave > salary > incentives > Finance review > management approval > lock > slips > publication. A reopened month keeps its earlier version. |
| Employee Documents | Letters from approved templates, their approval, publication and PDF; uploaded documents; restricted letters only for their audience. |
| Performance Management | Quarterly and annual reviews (self, manager, department head, HR, management), feedback, improvement plans. |
| Management Intelligence, Reports | Director dashboard, HR analytics, report downloads (CSV). Every figure opens its records. |

### Payroll, side by side with the existing salary sheet

Run HRIntel beside the present sheet for at least two months. **Salary Processing > Compare With Salary Sheet** loads the net amounts of the sheet and shows each difference.
PF (24% of Basic, at most ₹6,000, as in your salary sheet), ESIC (0.75% up to ₹21,000 gross) and professional tax (₹200, ₹300 in February) are Draft rules (R-PAY-008 to 013) and are switched per employee (the "PF Deducted" column of the import, or Set Deductions); TDS is entered by Finance.
Let your accountant confirm these values before the first live month.

### What HRIntel never does by itself

It does not transfer money, file returns, sign an offer or send a WhatsApp message. "Sent", "signed", "paid" and "filed" are recorded by a person.
It does not end an employment or issue a warning without the approvals of the workflow. Nobody approves their own request.

## Office PC (production)

HRIntel runs on the office PC that holds the attendance database; the Dell is for development.
The files are in `deploy\` (see [deploy/README.md](../../deploy/README.md)): `HRIntel_Deploy_Dell.bat` sends the code from the Dell,
`HRIntel_Deploy_OfficePC.bat` gets it on the office PC and installs it (`deploy\hrintel_install.ps1`: packages, `host: 0.0.0.0`, attendance from Drive,
tests, start at every sign-in). Run it again for each update; data, settings, credentials and hand-edited files stay.

The first time, or when the batch file cannot run, type these in **Command Prompt** on the office PC.

If the HR Automation folder already exists (local changes are kept; git stops instead of overwriting them):

```
cd /d C:\Users\pc\PycharmProjects\IntelliBI_HR_Automation
git fetch origin claude/project-thread-hnaerm
git checkout -B claude/project-thread-hnaerm origin/claude/project-thread-hnaerm
```

If it does not exist yet:

```
cd /d C:\Users\pc\PycharmProjects
git clone -b claude/project-thread-hnaerm https://github.com/intellibiinnovation0101-bit/IntelliBI_HR_Automation.git
cd IntelliBI_HR_Automation
```

Then install and start:

```
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\hrintel_install.ps1
.venv\Scripts\python.exe hrintel_app\run.py
```

If PowerShell scripts are blocked too, install by hand instead of the `powershell` line:

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then, on the office PC itself: open <http://localhost:8620>, create the first login, and import the employee file under **Employees > Employee Master > Import From Excel**.
Employee files with salaries are copied by hand (USB or your own Drive), never through git. E-mail stays in `log` mode until `credentials/hr_mail.json` holds the sender's login.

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

HRIntel only reads the source. Today's attendance is as fresh as the last run of the attendance load, which is scheduled every day at 9:20, 10:20 and 11:20 AM, and 12:20, 6, 7, 8 and 10 PM.
The connection uses plain HTTP: use it only inside the office network, or put it behind an HTTPS proxy.

## Calculation

- First punch = In-Time, last = Out-Time. Punches within 5 minutes count once. One punch only = Missing Punch, a half day until regularized.
- General shift 10:00 to 19:00, Sunday off, 10 minutes grace, 9 hours per day, 54 per week.
- A shortfall up to 15 minutes is waived once a week, then ₹100 per day. Above 15 minutes it is rounded up to full hours at the hourly rate.
  More than 5 shortfalls in a month are reported. The week runs Monday to Sunday, also across a month end.
- A Half Day is not deducted a second time by the hour. Amounts are indicative until the payroll of the month is approved.
- A day is judged only when the source has been read until 2 hours after the shift end. Until then it shows Awaiting Data.
- Rules, shifts and leave have effective dates: a change never rewrites earlier days. The person who proposes a change cannot approve it.
- Earned Leave: 1.5 days on the 1st of each month. Every balance is the sum of its ledger.
- Attendance concessions belong to a shift allocation: Early Departure and Late Arrival, each with minutes and times per week. Once a day per kind, Monday to Sunday,
  counted in date order from the shift start or end. The required hours of that day fall by the minutes used. Over the minutes or the count, the standard rules apply.
  The most specific allocation applies as a whole, so an employee's own allocation without a concession means none. An approved correction recounts the week.
- Comp off: work on a published, mandatory holiday from 1 January 2027 raises one request to the reporting manager once the day is settled. 2 days from 8 hours, half of that
  from the half-day limit, valid for 60 days from approval (rules R-CMP-001 to 003). It has its own balance and is used through Apply For Leave, earliest expiry first.

## Data protection

- The server filters every response by role; hidden fields never reach the browser.
- Resumes and uploaded documents are stored encrypted in the database, at most 5 MB each.
- PAN, UAN, PF, ESIC, bank account and IFSC are encrypted, shown masked, and each reveal needs a reason and is logged.
- Raw punches and the audit log cannot be changed or deleted.
- **Back up two things together:** `output/backups` and `credentials/hrintel_data.key`. Without the key the encrypted fields cannot be read.

## Files

`hrintel/`: `engine.py` (calculation), `rules.py`, `attendance.py`, `importer.py`, `service.py` (actions), `access.py` (permissions),
`flow.py` (approvals), `modules.py` (list of modules), `hiring.py`, `onboarding.py`, `offboarding.py`, `payroll.py`, `documents.py`, `letters.py` (PDF), `performance.py`, `compoff.py` (comp off for worked holidays),
`snapshot.py` (what each role receives), `server.py`, `security.py`, `notify.py`, `employee_import.py`, `demo.py`, `demo_more.py`, `schema.py`, `seed.py`, `clock.py`.
`web/`: the approved screens, plain JavaScript without a build step. Tests: `tests/test_hrintel.py`, `tests/test_hrintel_modules.py`, `tests/test_hrintel_concessions.py`. Log: `logs/hrintel.log`.
