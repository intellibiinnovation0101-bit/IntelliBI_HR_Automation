# HRIntel: an employee's own deductions (29-Dec-2026)

Every employee sees, from the first day of the month, what the month would deduct for attendance, with the dates.

## Where
- **My Dashboard:** a card "Estimated Deduction" next to Working-Hour Shortfalls (that card is unchanged). It opens the breakdown.
- **My Attendance:** six cards (Required Working Hours, Actual Working Hours, Net Shortfall Hours, Unpaid Days, Fines,
  Estimated Deduction) and the table "Deductions" (Date, Category, Reason, Calculation, Amount, Status). A card filters the
  table; a line opens the day. A missing punch offers Request Regularization, an absence Apply For Leave (the existing forms).
- **My Salary And Payslips:** "Attendance Deductions" for the chosen month, with See The Dates.

## How it is calculated
`payroll.own_month(x, ym)` returns the payroll calculation (`payroll.compute`) for the signed-in person only, or the stored
payroll line once the month has passed Payroll Lock. Nothing is calculated a second way. The date lines repeat the day rules
of `compute` only to name the date of each unpaid day; if they do not add up to the payroll figure (`ok` false, possible when
attendance changed after a lock) the page shows totals without dates. It rides with each month the person receives
(`/api/snap` data, `/api/att?month=`) as `ded`; the browser keeps it in `DED`.

Status of a line: **Estimated**; **Pending Approval** when a regularization or leave request for that date is waiting;
**Final** when the month is locked. Without a salary on record, days and hours are shown and no amount.

The first two cards add up the day records already on the page: completed days of the month that are not a weekly off, a
holiday, a leave or awaiting data, at the daily hours of the rule master.

## Access
Own record only: the function takes the login, never an employee ID. Managers, HR and Finance receive their own lines like
anyone else; team pages show hours without amounts, as before.

## Tests
`tests/test_own_deductions.py` (4: equals payroll for every sample login and four months, own record only, pending and
approval, no salary), `tests/test_own_deductions_browser.py` (4).
