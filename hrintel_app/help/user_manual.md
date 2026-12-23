---
title: IntelliBI HRIntel – User Manual
edition: 23-Dec-2026
---

<!--
  HOW THIS FILE WORKS (for whoever maintains the Help Centre)
  * This one file is the whole user manual. The Help Centre (the ? icon in the header) and the full manual page (/help)
    are built from it. Same format as in SalesIntel and OperationsIntel.
  * "# Title {#id}" starts a CATEGORY, "## Title {#id}" an ARTICLE, "### Title {#id}" a SECTION inside an article.
    Ids are lower-case words joined by "-", unique in the file; search results and links jump to them.
  * The comment line right under a category or article heading holds its settings:
      <!-- icon: rocket -->      (category; icons: rocket home task bell faq help book chart calendar wallet perf people
                                  clock leaf hire door doc gear shield)
      <!-- roles: all | manager | hr | finance | director | admin; keywords: word, word; new: 2026-12-23 -->   (article)
    roles marks who the feature is for (badges in the Help Centre); separate several with commas. It never grants or
    hides anything in the application. keywords are extra search words. new (optional) is the day the feature was added
    or changed: the article is listed under "What's new" and marked New for 45 days.
  * Formatting: paragraphs, **bold**, `code`, - bullets (indent two spaces to nest), 1. numbered steps, | tables |,
    > **Tip:** / > **Note:** / > **Important:** call-outs, ![caption](img/file.webp) pictures (files in help/img, taken
    from the sample data, never from the real application), [link text](#article-id) links to another topic.
  * Write button and screen names exactly as on the screen. Values such as the grace period come from
    Configuration > Rules: say "at present".
  * Edit and save, then reload the page: the server reads this file again when it changes.
-->

# Getting Started {#getting-started}
<!-- icon: rocket -->
What HRIntel is, how to sign in, who sees what, and how the screen is organised.

## Welcome to IntelliBI HRIntel {#welcome}
<!-- roles: all; keywords: about, introduction, overview, what is hrintel, new user, new employee, start, first day -->
**IntelliBI HRIntel** is where everything about your work at IntelliBI is kept: attendance, leave, requests, documents,
salary slips and performance reviews. Managers, HR, Finance and the Director use the same application for their part of
the work.

What every employee can do:

- See your **attendance** and working hours, and ask for a correction when a record is wrong.
- **Apply for leave** and follow your leave balance.
- See the **holiday calendar** and your work schedule.
- Open your **letters and salary slips** and download them.
- Take part in your **performance review** and read your feedback.

![My Dashboard with your hours, leave balance and open requests](img/my-dashboard.webp)

> **Tip:** New here? Read [Signing in](#sign-in), [The screen at a glance](#screen-layout),
> [Understanding your attendance](#my-attendance) and [Applying for leave](#apply-leave). That covers most days.

### What HRIntel does not do {#welcome-limits}
HRIntel calculates and records. It does not transfer money, file tax returns, sign a document or send a WhatsApp message
by itself. When a screen says Sent, Signed or Paid, a person recorded it there.

## What's new {#whats-new}
<!-- roles: all; keywords: what's new, new features, release notes, changes, updates, latest, december 2026; new: 2026-12-23 -->
The latest changes, newest first. Topics that changed recently also carry a **New** badge in this Help Centre.

| Date | What changed | Read more |
|---|---|---|
| 23-Dec-2026 | **Help Centre**: this manual, with search, topics and role badges | [Using the Help Centre](#using-help) |
| 23-Dec-2026 | **Weekly roster** for teams with flexible shifts or weekly offs | [Weekly roster](#roster) |
| 23-Dec-2026 | **Shift allocation** with fixed or flexible timing and weekly off | [Shifts and shift allocation](#shifts) |
| 23-Dec-2026 | The person who proposed a shift or a rule change can **withdraw** it while it waits | [Rules](#rules) |
| 23-Dec-2026 | The **2026 and 2027 holiday lists** of the company | [Annual Holiday Calendar](#holidays) |
| 22-Dec-2026 | HR can set or correct an **opening leave balance** later | [Leave balances](#leave-balances) |
| 22-Dec-2026 | **Organization Structure** shown as a chart | [Organization Structure](#org-structure) |

## Signing in {#sign-in}
<!-- roles: all; keywords: login, log in, password, forgot password, reset, one-time link, first login, sign out, logout, address, url -->
You sign in with your login e-mail and your own password. HR or the Super Admin tells you the address of HRIntel.

### Your first sign-in {#first-sign-in}
1. The Super Admin sends you a **one-time link**. It works once and for 48 hours.
2. Open the link. The page **Set Your Password** opens.
3. Type a password twice and press **Set Password**. Use at least 8 characters, with a letter and a number.

From then on, open HRIntel and sign in with your e-mail and that password. If the button **Sign in with IntelliBI** is
shown, you can also use your IntelliBI sign-in.

### Forgotten password {#forgot-password}
Ask your HRIntel Super Admin for a new one-time link. Nobody can see your password, so nobody can tell you the old one.

### Change your password {#change-password}
1. Select **your name** at the top right.
2. Select **Change Password**.
3. Enter the current password, then the new one twice, and press **Change Password**.

You are signed out on every other device.

### Sign out {#sign-out}
Press **Logout** at the top right. Always do this on a shared computer.

## Who sees what {#roles}
<!-- roles: all; keywords: roles, permissions, access, restricted, why can't I see, menu missing, privacy, department head, interviewer, executive -->
The menu shows only the pages of your role. The server checks every request again, so a hidden page cannot be opened by
its address either.

| Role | What it is for |
|---|---|
| **Employee** | Everyone. Your own profile, attendance, leave, requests, documents and reviews |
| **Reporting Manager** | Your team at every level below you: attendance, leave, rosters, hiring, reviews. You have this role automatically as soon as somebody reports to you |
| **Department Head** | The same for the whole department |
| **HR Head**, **HR Executive** | All employees, leave, hiring, joining, exits and letters. Approvals and salaries only with the HR Head |
| **Finance Head**, **Finance Executive** | Payroll, incentives, salary slips, settlements. Approvals and salaries of employees only with the Finance Head |
| **Director** | Organization-wide view and the final approvals |
| **Super Admin** | Logins, roles and integrations |
| **Interviewer** | The interviews assigned to them |

One person can hold several roles.

### What colleagues can see of you {#roles-privacy}
- **Everyone** sees your name, department, designation and reporting manager.
- **Your manager** also sees your attendance, leave and work contact details, but not your salary.
- **Salary** is visible to you, the Director, the HR Head and the Finance Head.
- **Bank, PAN, UAN, PF and ESIC numbers** are stored encrypted and shown masked. Opening one needs a reason and is recorded.

> **Note:** If a page says **Access Restricted**, your role does not include it. Ask HR if you think that is wrong.

## The screen at a glance {#screen-layout}
<!-- roles: all; keywords: menu, navigation, bell, header, back, search table, filter, export, excel, columns, phone, mobile, collapse -->
The same frame surrounds every page.

| Part | What it does |
|---|---|
| **Menu** on the left | All pages of your role. **Collapse Menu** makes it narrow |
| **?** at the top | Opens this Help Centre above the page you are on |
| **Bell** | Shows how many tasks wait for you and opens **My Tasks** |
| **Your name** | **My Profile** and **Change Password** |
| **Logout** | Signs you out |
| **Back** | Returns to the page you came from |

### Tables {#tables}
- Type in the **Search** box to narrow a table, or use the lists above it as filters.
- Select a column heading to sort.
- Select a row to open the record.
- **Export** saves the rows as a file for Excel. It is available to the Director, the HR Head and the Finance Head, and is recorded in the audit log.

### Numbers you can select {#cards}
Many figures on the dashboards are buttons. Select one to open the records behind it.

### On a phone {#phone}
HRIntel works in the browser of a phone too. Wide tables can be moved sideways with a finger.

# My Workspace {#my-workspace}
<!-- icon: home -->
Your own attendance, leave, requests, documents and reviews. For every employee.

## My Dashboard {#my-dashboard}
<!-- roles: all; keywords: home, my day, hours this week, today, notices, overview, workspace -->
**My Workspace › My Dashboard** shows your day and your month at one look.

- **Hours This Week**: the hours that count so far, and how many you need.
- **Working-Hour Shortfalls**: days of this month on which you worked less than required.
- **Available Leave Balance**, **Open Requests**, **My Pending Tasks** and **Next Holiday**.
- **Today**: your In-Time, Out-Time and status, and up to when the attendance data was read.
- **Working-Hour Notices**: each shortfall of the month and how it is treated.
- **Company Policies** and **My Latest Documents**.

The buttons at the top are the three things you will need most: **Apply For Leave**, **Request Regularization** and
**Submit Resignation**.

### Read and acknowledge the policy {#policy-ack}
Under **Company Policies**, press **Read And Acknowledge**, read the Attendance and Working Hours Policy, then press
**Acknowledge Policy**. It is recorded once. You can read the policy again under **My Documents**.

## Understanding your attendance {#my-attendance}
<!-- roles: all; keywords: punch, biometric, in-time, out-time, late, half day, absent, status, calendar, awaiting data, device, hours, grace, present -->
**My Workspace › My Attendance** shows your schedule, a calendar of the month, your weekly hours and your shortfalls.
Select a day in the calendar to see its details.

![My Attendance: schedule, calendar and weekly hours](img/my-attendance.webp)

### How a day is counted {#day-counting}
- The attendance device does not know whether you come or go. Your **first punch** of the day is the In-Time and your **last punch** is the Out-Time.
- Punches within 5 minutes of each other count once.
- Punches in between, for example at lunch, do not matter.

### What each status means {#attendance-status}

| Status | Meaning |
|---|---|
| **Present** | You worked and arrived in time |
| **Late Arrival** | You arrived after the shift start plus the grace period, at present 10 minutes |
| **Early Departure** | You left before the end of the shift |
| **Half Day** | You worked too little for a full day, or half of the day was approved leave |
| **Missing Punch-In**, **Missing Punch-Out** | The device has only one punch. The day counts as a half day until a correction is approved |
| **Absent** | A working day without punches and without approved leave |
| **On Leave**, **Holiday**, **Weekly Off** | No work was expected |
| **Awaiting Data** | The punches of the day are not complete yet |

### When new punches appear {#attendance-times}
Attendance is read from the device several times a day: at 9:20, 10:20 and 11:20 AM, 12:20 PM, and 6, 7, 8 and 10 PM.
A day is final about two hours after your shift ends. Until then nobody is marked absent.

> **Tip:** Your morning punch is not there yet? Look again after the next reading before you ask for a correction.

### No attendance at all {#no-biometric}
If the page says **No Biometric ID On Your Record**, your number on the device is not linked to you. Ask HR.

## Working hours and shortfalls {#shortfalls}
<!-- roles: all; keywords: fine, deduction, 9 hours, 54 hours, short hours, 100 rupees, tolerance, hourly deduction, late fine, salary cut, waived, less hours -->
At present a full day is **9 hours** and a full week **54 hours**, for the General shift from 10:00 AM to 7:00 PM. A
**shortfall** is a working day on which you completed less than the required hours.

| Shortfall on a day | What happens |
|---|---|
| Up to 15 minutes, first time in the week | Waived. Nothing is deducted |
| Up to 15 minutes, again in the same week | A fine of ₹100 for that day |
| More than 15 minutes | The time is rounded **up to the next full hour** and deducted at your hourly rate |

**Example.** You work 8 hours 50 minutes on Monday: waived. On Wednesday you work 8 hours 52 minutes: ₹100. On Friday you
work 8 hours 20 minutes: 40 minutes are missing, so 1 hour is deducted.

- A day that already counts as a **Half Day** is not deducted by the hour as well.
- More than 5 shortfalls in a month are reported to your manager and HR.
- The amounts you see during the month are **indicative**. They are final when the payroll is approved.

> **Note:** These values come from the approved company rules and can change with notice. The current ones are always in
> the Attendance and Working Hours Policy under **My Documents**.

## Correcting your attendance {#regularization}
<!-- roles: all; keywords: regularization, regularisation, forgot to punch, missing punch, wrong time, correction, client visit, device not working, biometric problem -->
When a punch is missing or wrong, ask for a **regularization**.

1. Open **My Workspace › My Dashboard** and press **Request Regularization**. Or select the day in **My Attendance** and press the same button there.
2. Choose the **Attendance Date** and the **Correction Type**, for example Missing Punch-Out.
3. Enter the **Requested In-Time**, the **Requested Out-Time**, or both. Leave the one that is correct empty.
4. Write the **Reason** in at least 10 characters. Say what happened, so your manager can decide at once.
5. Press **Submit Request**.

The request goes to your reporting manager. After approval the day is calculated again. The original device record is
always kept.

### When it is refused {#regularization-limits}
- A weekly off, a holiday or a day on leave cannot be corrected, and neither can a future date.
- Only one request for a date can wait at a time.
- The company may limit the requests per month and the days you have to send one. The message on the screen then tells you the limit.

> **Important:** Send the request soon. Corrections that are still pending when the payroll is prepared can change your salary.

## My schedule {#my-schedule}
<!-- roles: all; keywords: shift, roster, weekly off, timing, next week, early shift, late shift, when do I work; new: 2026-12-23 -->
**My Schedule** at the top of **My Workspace › My Attendance** shows your shift or weekly off for each day of this week
and next week.

- With a **fixed** schedule, your shift and weekly off are the same every week.
- With a **flexible** schedule, your manager plans every week in a [roster](#roster). Until a roster is approved, your usual shift and weekly off apply.

If you need another shift or day off, speak to your manager. Only the manager can change the roster.

## Applying for leave {#apply-leave}
<!-- roles: all; keywords: earned leave, EL, LWP, unpaid leave, half day leave, holiday, vacation, sick, casual, time off, request leave -->
1. Press **Apply For Leave** on **My Dashboard** or **My Leaves**.
2. Choose the **Leave Type**.
3. Choose the **From Date** and the **To Date**. For half a day, tick **Half Day** and choose one date.
4. Write the **Reason** and press **Submit Application**.

The application goes to your reporting manager. Weekly offs and holidays inside the period are not counted.

![The Apply For Leave form](img/apply-leave.webp)

### Which leave can I take? {#leave-types-employee}

| Leave type | How it works |
|---|---|
| **Earned Leave** | Paid. At present 1.5 days are credited on the 1st of every month |
| **Leave Without Pay** | Not paid. The days are deducted from the salary |

Other types appear in the list as soon as the company approves a policy for them.

### If you do not have enough balance {#leave-balance-short}
HRIntel tells you how many Earned Leave days are free. Days that already wait for approval are not free any more. Choose
fewer days, or **Leave Without Pay**.

## Changing or cancelling leave {#cancel-leave}
<!-- roles: all; keywords: withdraw leave, cancel leave, plans changed, delete leave, change dates -->
Open **My Workspace › My Leaves** and select the application.

- **Still pending**: press **Withdraw Application**. It is cancelled at once.
- **Approved, and not started yet**: press **Request Cancellation** and give a reason. Your approver confirms it, then the days return to your balance.
- **Already started**: it can no longer be cancelled in HRIntel. Speak to HR.

To change the dates, withdraw or cancel the application and apply again.

## Your leave balance {#leave-balance}
<!-- roles: all; keywords: how many leaves, opening balance, credit, availed, ledger, balance, carry forward -->
**My Workspace › My Leaves** shows:

- **Opening Leave Balance**: what you brought into this year or into HRIntel.
- **Earned Leave Credited** and **Leaves Availed** this year.
- **Available Leave Balance**: what you can still take.
- **Days Awaiting Approval** and **Leave Without Pay**.

Select one of the first four figures to see every credit and deduction with its date. Interns do not earn leave.

If the opening balance is wrong, tell HR. They can correct it.

## My Requests {#my-requests}
<!-- roles: all; keywords: status, pending, approver, who approves, onboarding checklist, track request -->
**My Workspace › My Requests** lists your leave applications, attendance corrections and resignation in one place, with
the approver and the status. Select a row to open it.

In your first weeks you also see **My Onboarding**. Press **Open Checklist** to see what is done and what you have to do yourself.

## My Documents and salary slips {#my-documents}
<!-- roles: all; keywords: payslip, salary slip, pay slip, offer letter, form 16, download, pdf, experience letter, investment declaration, tax, proof -->
**My Workspace › My Documents** holds your letters, salary slips and statements as soon as they are **published**. Select
a document to read it, then press **Download PDF**.

### Where is my salary slip? {#where-salary-slip}
Finance publishes the slips after the payroll of the month is approved and locked. Until then the month is not in your list.

### Investment declaration {#investment-declaration}
1. Press **Upload Investment Declaration**.
2. Choose the **Financial Year** and select the file (PDF, picture, Word or Excel).
3. Press **Upload**.

Finance checks it. If it comes back as Returned, the reason is written on it and you can upload it again.

## My Performance {#my-performance}
<!-- roles: all; keywords: appraisal, review, self evaluation, rating, score, feedback, PIP, improvement plan, respond -->
**My Workspace › My Performance** holds your evaluations, your feedback and, if there is one, your improvement plan.

### Self-evaluation {#self-evaluation}
1. When a review opens, you find it under **My Tasks**. Open it.
2. Give yourself a score from 1 to 5 for every criterion.
3. Write your comments with examples and press **Submit Self-Evaluation**.

Your manager evaluates next, then the department head, HR and management. You see their scores when the result is final.

### Feedback {#my-feedback}
Feedback that was shared with you is listed here. Press **Respond** to add your view. Your answer is stored beside it.

### Improvement plan {#my-pip}
Read the plan with its targets and review dates, then press **Acknowledge That I Have Read The Plan**. This confirms only
that you have read it, not that you agree.

## My Interviews And Sessions {#my-interviews}
<!-- roles: all; keywords: interviewer, interview feedback, trainer, session, KT, induction, resume -->
This page appears in **My Workspace** only when you were chosen as an interviewer or a trainer.

- **Interview**: open it to see the candidate and the resume. After the interview choose the **Rating** and the **Recommendation**, write your notes and press **Submit Feedback**.
- **Training session**: after it took place, open it, press **Mark Completed** and write a short feedback.

## Resigning {#my-resignation}
<!-- roles: all; keywords: resignation, notice period, last working day, leaving, quit, withdraw resignation, handover, exit -->
1. Press **Submit Resignation** on **My Dashboard**.
2. Enter the **Proposed Last Working Date**. The notice period is at present 60 days. For an earlier date, tick the request for a waiver.
3. Give the reason and submit.

It goes to your reporting manager, then HR, then management. They may change the last working date. The approved date is in **My Requests**.

- **Changed your mind?** While it is pending, open it in **My Requests** and press **Withdraw Resignation**. After approval, speak to HR.
- **After approval** the exit checklist starts. Your own points, such as the handover documents, appear in **My Tasks**.
- **At the end** you receive the Full & Final Statement and your letters. Download them while your login is active, because it is closed when your access is revoked.

## My Profile {#my-profile}
<!-- roles: all; keywords: personal details, phone number, address, bank account, emergency contact, change details, employee id, PAN, UAN -->
Select your name at the top right, then **My Profile**. You see your employment details, personal information, attendance,
leave, salary, documents and reviews.

- Only HR can change the details. Tell HR when your phone number, bank account or emergency contact changes.
- Bank and statutory numbers are masked. Press **Reveal** and give a reason to see one in full. Every view is recorded.

# My Tasks And Approvals {#tasks-cat}
<!-- icon: task -->
What waits for you, how to decide a request, and how to pass it on.

## My Tasks {#my-tasks}
<!-- roles: all; keywords: pending actions, to do, bell, due today, overdue, upcoming, notification -->
**My Tasks › Pending Actions** collects everything that waits for you: a self-evaluation, an exit activity, an interview, a
training session. The bell shows the number.

- The groups are **Pending**, **Due Today**, **Overdue**, **Upcoming** and **Completed**.
- Press **Open** to go straight to the record.

A task disappears by itself when the work behind it is done. You never have to tick it off here.

## Approving requests {#approvals}
<!-- roles: manager, hr, finance, director, admin; keywords: approve, reject, decide, pending approvals, leave approval, team request, reason for rejection -->
**My Tasks › Pending Approvals** lists the requests that wait for your decision. **Open** a request, check it, then
approve or reject it. A rejection needs a reason, and the person sees it.

![Pending Approvals of a manager](img/pending-approvals.webp)

- Decide within the days shown as due. Leave and attendance corrections are due after 2 days.
- When there are several levels, your approval moves the request to the next person.
- After you approve leave, the balance and the attendance are updated at once.

### Nobody approves their own request {#own-request}
A request you raised, or one that is about you, always goes to someone else. The one exception is the Director, who may
approve their own proposals for shifts, rules and the holiday calendar and can put a roster in force. The audit log marks this.

## Delegating and escalating {#delegate}
<!-- roles: manager, hr, finance, director, admin; keywords: delegate, escalate, on leave approver, away, substitute, pass on, not my decision -->
You cannot decide a request yourself?

- **Delegate** passes it to another approver whom you choose, for example while you are away.
- **Escalate** passes it one level up, to your own manager or, if there is none, to the HR Head or the Director. Give the reason.

Both are recorded. The HR Head can also decide any leave application or attendance correction when an approver is not available.

## Who approves what {#approval-levels}
<!-- roles: manager, hr, finance, director, admin; keywords: approval workflow, levels, chain, matrix, who approves -->
These are the standard levels. HR can change most of them under [Approval Workflows](#workflows), so the record itself
always shows the levels that apply.

| Request | Levels |
|---|---|
| Leave, attendance correction | Reporting Manager |
| Weekly roster | Reporting Manager of the person who prepared it |
| Job requisition | Department Head, HR Head, Director |
| Offer | HR Head, Director |
| Probation review | HR Head |
| Resignation | Reporting Manager, HR Head, Director |
| Employee letter | HR Head |
| Formal warning | HR Head |
| Improvement plan | HR Head |
| Improvement plan outcome | HR Head, Director |
| Full & Final settlement | Finance Head, Director |
| Incentive, monthly payroll | Director |
| Shift, rule, holiday calendar, template, salary structure, workflow change | Director |

A level is skipped when the only person holding it raised the request or already decided.

# Dashboards And Employees {#employees-cat}
<!-- icon: people -->
The overview pages, employee records and the organization chart.

## HR Overview and Attendance Overview {#overviews}
<!-- roles: manager, hr, finance, director; keywords: dashboard, headcount, attendance today, late arrivals, percentage, team overview, link device users -->
**Dashboard › HR Overview** shows employees, joiners, people on probation or notice, pending leave, open positions, the
headcount by department and what is coming up. **Dashboard › Attendance Overview** shows the day: who is present, late,
absent or on leave.

Managers see their own team, HR, Finance and the Director see everyone. Select a figure to open the people behind it.

### Refresh Attendance {#refresh-attendance}
Attendance is read automatically. HR, the Director and the Super Admin can press **Refresh Attendance** to read new punches now.

### Link Device Users {#link-device-users}
A person on the device who is not linked to an employee has no attendance in HRIntel.

1. HR presses **Link Device Users**.
2. Choose the employee for each device number.
3. Press **Link**. The past days of that person are calculated at once.

## Employee Master {#employee-master}
<!-- roles: hr, manager, finance, director; keywords: add employee, new employee, edit employee, import excel, former employees, biometric id, change manager, change department, relieved -->
**Employees › Employee Master** lists **Current Employees** and **Former Employees**. Managers see their own team. Only HR
can add or change a record.

### Add an employee {#add-employee}
1. Press **Add Employee**.
2. Fill in the name, department, designation, joining date and **Reporting Manager**. The manager decides who sees the person and who approves their requests.
3. Enter the **Biometric ID**, which is the number on the attendance device. Without it there is no attendance.
4. Enter the **Opening Leave Balance (Days)** and press **Save Employee**.

> **Tip:** For someone who accepted an offer in HRIntel, use **Create Employee Record** in the [onboarding checklist](#onboarding) instead. The details are filled in already.

### Import from Excel {#import-employees}
1. Press **Import From Excel**, then **Download Template**.
2. Fill one row for each employee and select the file.
3. HRIntel checks every row and lists the mistakes. Nothing is saved until all rows are correct.
4. Press **Import**.

### Change an employee {#edit-employee}
Open the person and press **Edit Employee**. Enter **Effective From** for a new department, designation or manager. The
change is added to the Employment History, and past days keep the old department and shift.

## Employee Profiles {#employee-profile}
<!-- roles: hr, manager, finance, director; keywords: employee details, salary record, revise salary, hike, bank details, history, audit, reveal -->
Open **Employees › Employee Profiles** and select a person. The tabs are Overview, Personal Information, Employment
History, Attendance, Leave, Salary, Documents, Performance, Feedback & PIP, Requests & Approvals and Audit History. You
see only the tabs and values your role allows.

### Record a salary {#record-salary}
Only the HR Head can do this. On the tab **Salary** press **Record Salary**, enter the **Annual CTC (₹)**, **Effective
From** and the reason, then press **Save Salary**. Earlier salaries stay in the Salary Revision History.

### Bank and statutory numbers {#sensitive-fields}
They are masked. **Reveal** asks for a reason and writes an entry in the audit log. The HR Head enters them with **Edit**.

## Organization Structure {#org-structure}
<!-- roles: hr, manager, finance, director; keywords: org chart, hierarchy, reporting line, who reports to whom, team -->
**Employees › Organization Structure** draws the reporting lines as a chart. It is built from the **Reporting Manager** of
each employee. If a line is wrong, HR corrects the manager in the Employee Master, and the approvals follow.

# Attendance And Shifts {#attendance-cat}
<!-- icon: clock -->
Daily and monthly attendance of the team, corrections and the weekly roster.

## Daily and monthly attendance {#team-attendance}
<!-- roles: manager, hr, finance, director; keywords: team attendance, register, who is absent, weekly hours, muster, calendar, late list -->
| Page | What it shows |
|---|---|
| **Daily Attendance** | One day of the team: punches, hours, status. The tab **Weekly** shows the hours of a week against the required hours |
| **Monthly Attendance** | A colour-coded register of the month with totals. Select a day to open it |
| **Attendance Calendar** | One employee: the calendar, weekly hours and shortfalls |
| **Regularization** | All correction requests with their decisions |

Use **Previous Day** and **Next Day**, or choose a date.

![Daily Attendance of a team](img/daily-attendance.webp)

> **Note:** How statuses and shortfalls are worked out is explained in [Understanding your attendance](#my-attendance) and
> [Working hours and shortfalls](#shortfalls). It is the same for everyone.

## Deciding attendance corrections {#decide-regularization}
<!-- roles: manager, hr, director; keywords: regularization approval, approve punch, missing punch team, correction request -->
1. Open the request from **My Tasks › Pending Approvals** or **Attendance › Regularization**.
2. Compare the device record with the requested times and read the reason.
3. Press **Approve** or **Reject**. A rejection needs a reason.

After approval the day is calculated again with the new times. The original record stays visible beside it.

## Weekly roster {#roster}
<!-- roles: manager, hr, director; keywords: flexible shift, weekly off, plan week, copy last week, shift change, sunday working, schedule team, rotate; new: 2026-12-23 -->
The roster is for people on a **flexible schedule**: their shift, their weekly off or both change from week to week. HR
sets who is flexible under [Allocate Shift](#shifts). Everyone else keeps the fixed shift and needs no roster.

Open **Attendance › Daily Attendance** and select the tab **Roster**. The tab appears only when somebody you see has a flexible schedule.

![The weekly roster of a team](img/roster.webp)

### Plan a week {#plan-roster}
1. Go to the week with **Next Week**.
2. Press **Plan This Week**, or **Copy Last Week** to start from the previous plan.
3. Choose a shift or **Weekly Off** for each person and day. Each person with a flexible weekly off needs exactly one in the week.
4. Check the line **People at work** at the bottom.
5. Press **Send For Approval**.

The roster goes to your own reporting manager. When the Director prepares it, the button is **Save Roster** and it is in
force at once. Employees get a notice and see the plan in [My schedule](#my-schedule).

### Change or withdraw {#change-roster}
- While it waits, open it under **Versions Of This Week** and press **Withdraw**.
- After approval, plan the same week again and send the new version. Earlier versions are kept.
- A past day can be changed with a reason, but not when the payroll of its month is locked.

### If no roster is approved {#no-roster}
The usual shift and weekly off of each person apply. On Friday the manager is reminded when next week has no roster.

> **Tip:** Select a name to open the **Schedule History** with all shifts and rosters of that person.

# Leave And Holidays {#leave-cat}
<!-- icon: leaf -->
Applications of the team, balances and the holiday calendar.

## Leave applications {#leave-applications}
<!-- roles: manager, hr, finance, director; keywords: team leave, approve leave, leave calendar, who is on leave, leave history, reject leave -->
**Leave Management › Leave Applications** lists the applications you may see.

1. Select an application. You see the dates, the reason and the balance.
2. Look at the **Team Leave Calendar** to check who else is away.
3. Press **Approve** or **Reject**. A rejection needs a reason.

An approval deducts the balance and marks the days as On Leave. When an employee asks to cancel approved leave, the same
page shows **Cancellation Requested**. If you agree, the balance and the attendance are restored.

**Leave History** keeps all decided applications.

## Leave balances {#leave-balances}
<!-- roles: manager, hr, finance, director; keywords: opening balance, set balance, credit, accrual, 1.5 days, ledger, correct leave balance; new: 2026-12-22 -->
**Leave Management › Leave Balances** shows the opening, credited, availed and available days of each employee. Select a
row for every credit and deduction. Earned Leave is credited automatically on the 1st of each month.

### Set an opening balance {#opening-balance}
For HR, when the starting balance is missing or wrong:

1. Press **Set Opening Balance** and choose the **Employee**.
2. Enter the days and the month of the balance. Use the balance at the **start** of that month, before its credit.
3. Press **Save Opening Balance**.

Monthly credits before that month are removed, because they are already inside the balance.

## Annual Holiday Calendar {#holidays}
<!-- roles: all; keywords: holidays, festival, diwali, public holiday, office closed, 2027, list of holidays, publish calendar; new: 2026-12-23 -->
**Leave Management › Annual Holiday Calendar** shows the holidays of the year. Only a **Published** calendar counts for
attendance and leave. Everyone can open it.

### Prepare a calendar {#prepare-holidays}
For the HR Head and the Director. The steps are Draft, Review, Approved, Published.

1. **Add Holiday** for each day, or **Edit** the ones that are there. Every holiday needs a date.
2. Press **Submit For Review**.
3. The Director checks it and presses **Approve Calendar**, or **Return To Draft**.
4. Press **Publish Calendar**. Attendance and leave follow it from then on.

> **Important:** Publish the calendar before the year starts. Holidays in a draft count as working days.

# Hiring {#hiring-cat}
<!-- icon: hire -->
From the open position to the signed offer.

## Job requisitions {#requisitions}
<!-- roles: manager, hr, director; keywords: open position, vacancy, raise requisition, hiring request, new position, job description -->
A **requisition** is the approved permission to hire.

1. Open **Talent Acquisition › Job Requisitions** and press **Raise Requisition**.
2. Fill in the department, designation, number of positions, priority, target joining date and job description.
3. Press **Submit For Approval**.

After the last approval the position is open and candidates can be added. When it is filled or no longer needed, open it
and press **Close Requisition**. Managers raise requisitions for their own department.

## Candidates {#candidates}
<!-- roles: hr, manager, director; keywords: applicant, resume, pipeline, registration form, whatsapp, stage, duplicate, sourcing -->
**Talent Acquisition › Candidates** shows the pipeline. Select a stage to list its candidates. Managers see the candidates
of their own positions.

### Add a candidate {#add-candidate}
1. Press **Add Candidate**.
2. Enter the name and contact number, choose the **Applied Position** and the **Candidate Source**, and attach the resume.
3. Press **Save Candidate**. HRIntel warns you when the number or e-mail is already known.

### Share the registration form {#share-form}
Press **Share Registration Form**. Check the message, then press **Copy Message** or **Open WhatsApp**. WhatsApp opens with
the text; you press Send there yourself.

### Move a candidate {#move-stage}
Open the candidate and press **Move Stage**. Choose the **New Stage** and press **Move Candidate**. Stages such as
interview and offer change by themselves when you work on them. **Add Note** keeps calls and messages in the history.

## Interviews {#interviews}
<!-- roles: hr, manager, director; keywords: schedule interview, round, interviewer, reschedule, cancel, feedback, google meet -->
1. HR opens the candidate and presses **Schedule Interview**.
2. Choose the **Interview Round**, the **Interviewer**, the **Mode**, the date and the time.
3. Press **Schedule Interview**. The interviewer finds it in **My Tasks**.

Open an interview to **Reschedule** or **Cancel Interview**. After it, the interviewer fills in the rating, the
recommendation and the notes and presses **Submit Feedback**. See [My Interviews And Sessions](#my-interviews).

## Offers {#offers}
<!-- roles: hr, director; keywords: offer letter, CTC, salary offer, signature, accept offer, joining date, decline -->
Offers contain the salary, so only the HR Head prepares them. The Director approves them and can see them.

1. Open a candidate at the stage Selected and press **Create Offer**. Enter the CTC, joining date, reporting manager and the other terms, then **Submit For Approval**.
2. After approval press **Offer Letter** to download the letter, and send it to the candidate yourself. Press **Send For Signature** to record that.
3. When the signed letter is back, press **Record Signed Letter**.
4. Press **Mark As Accepted**. The onboarding starts.

A rejected offer can be changed with **Correct And Resubmit**.

# Joining And Leaving {#lifecycle-cat}
<!-- icon: door -->
Onboarding, probation, exits and the final settlement.

## Onboarding a new joiner {#onboarding}
<!-- roles: hr, manager, finance, director, admin; keywords: new joiner, checklist, joining, create employee record, onboarding form, assets, email creation -->
The onboarding starts by itself when an offer is accepted. Open **Onboarding › New Joiners** and select the person for the
**Onboarding Checklist**.

![Onboarding checklist of a new joiner](img/onboarding.webp)

- Each activity belongs to a team: HR, Finance, IT / Administration, the manager or the employee. Yours also appear in **My Tasks**.
- Some activities close by themselves, for example Employee ID Creation.
- The last activity can be closed on or after the joining date, when all others are done.

### Create the employee record {#create-employee-record}
From seven days before the joining date HR presses **Create Employee Record** in the checklist. Name, department, manager
and salary come from the offer. Then add the Biometric ID and [create the login](#users).

## Document verification {#verification}
<!-- roles: hr, director; keywords: background check, verification, documents, education, address, discrepancy, reference -->
**Onboarding › Document Verification** lists the checks of each new joiner, such as identity, address, education and
previous employment. HR presses **Open Checks**, then **Update** for each one: choose the **Status**, add a note and attach a
file. When all are Verified or Not Required, the activity in the onboarding checklist closes by itself.

## Induction and KT sessions {#sessions}
<!-- roles: hr, manager, director; keywords: training, induction, knowledge transfer, KT, trainer, schedule session, orientation -->
- **Onboarding › Induction**: HR presses **Schedule Session** for the induction, policy orientation and trainings.
- **Onboarding › KT**: HR, managers and the Director press **Schedule KT** for a knowledge transfer, for a new joiner or before an exit.

Choose the **Session**, the **Employee**, the **Trainer**, the date and the time. The trainer sees it in **My Tasks** and
presses **Mark Completed** afterwards.

## Probation and confirmation {#probation}
<!-- roles: manager, hr, director; keywords: confirm employee, probation review, extend probation, six months, confirmation letter -->
The probation is at present 6 months. Thirty days before it ends, the reporting manager is reminded.

1. Open **Onboarding › New Joiners** and select the tab **Probation And Confirmation**.
2. Press **Start Review**.
3. Choose the **Overall Rating** and the **Recommendation**: Confirm, Extend Probation or Refer To Management.
4. Write your comments and press **Send For Approval**.

After approval by the HR Head, a confirmation takes effect when the probation ends. The matching letter is drafted when
its template is approved.

## Resignations and exits {#exits}
<!-- roles: hr, manager, finance, director, admin; keywords: resignation approval, exit checklist, clearance, last working day, relieving letter, experience letter, revoke access, asset return -->
### Decide a resignation {#decide-resignation}
Open it from **My Tasks** or **Offboarding › Resignations**. Each level can correct the last working date and the waived
notice days before approving. HR can enter a resignation received on paper with **Record Resignation**.

If the person stays after all, HR presses **Employee Stays** before the last working date.

### Exit checklist {#exit-checklist}
After the final approval, **Offboarding › Exit Formalities** shows the checklist: handover, asset return, clearances,
exit interview and more. Press **Mark Done** for your activities, or **Reopen** if something was closed by mistake.

- The access can be revoked only from the last working date. This also closes the HRIntel login.
- From the last working date HR can generate the Experience Letter and the Relieving Letter there. They go for approval.
- When everything is done, HR presses **Complete Offboarding**. The person moves to **Former Employees**.

## Full & Final Settlement {#settlement}
<!-- roles: finance, hr, director; keywords: FNF, F&F, final settlement, leave encashment, notice recovery, last salary, dues -->
**Offboarding › Full & Final Settlement** is prepared by Finance.

1. Press **Calculate**. HRIntel fills in the pending salary, incentives, reimbursements, leave encashment, notice recovery and statutory deductions.
2. Correct a line with **Change** and a remark if needed. The calculated amount stays visible in the remark.
3. Press **Submit For Approval**. This is possible from the last working date, when the exit clearance is complete and the payroll of the month before is locked.
4. After approval, pay the amount in your bank. The Finance Head then presses **Record Payment** and enters the date and the reference.

The statement is published to the employee. If you calculated before the last working date, press **Calculate Again** first.

# Payroll And Finance {#payroll-cat}
<!-- icon: wallet -->
The monthly payroll, incentives, salary slips and tax documents.

## Monthly payroll {#payroll}
<!-- roles: finance, director, hr; keywords: salary processing, run payroll, lock, publish slips, net payable, hold, compare sheet, reopen, PF, ESIC, professional tax, TDS -->
**Payroll & Finance › Salary Processing** takes a month through nine steps. HRIntel calculates and records; you pay the
salaries in your bank.

### Step by step {#payroll-steps}
A payroll can start when the month has ended.

| Step | Who | What to do |
|---|---|---|
| Start | Finance | **Start Payroll** and choose the month |
| 1 | Finance | Check pending corrections, then **Complete Attendance Finalization** |
| 2 | Finance | Check undecided leave, then **Complete Leave Reconciliation** |
| 3 | Finance | Check the salaries, add entries, then **Complete Salary Calculation** |
| 4 | Finance | Check the incentives, then **Complete Incentive Calculation** |
| 5 | Finance Head | **Submit For Management Approval** |
| 6 | Director | Approve, or return it with a reason |
| 7 | Finance Head | **Lock Payroll**, then pay the salaries in the bank |
| 8 | Finance | **Generate Salary Slips** |
| 9 | Finance Head | **Publish Salary Slips**. Employees can now see them |

**Open points** are shown in yellow, for example corrections that are still pending. You can continue with a reason, but it
is better to clear them first.

### Check one employee {#salary-breakup}
Select a row for the **Salary Breakup**: earnings, deductions, unpaid days and shortfalls. Before the submission you can:

- **Add Entry**: a reimbursement, arrears, another earning, a loan recovery or another deduction, with a reason.
- **Set Deductions**: whether PF, ESIC and Professional Tax apply, and the monthly TDS.

An employee **On Hold** is not paid in this payroll. The reason is shown, for example that no salary is recorded.

After a change elsewhere, such as an approved correction, press **Calculate Again**.

### Compare with your salary sheet {#payroll-compare}
While both run side by side, press **Compare With Salary Sheet**, download the template, fill in the net amounts and press
**Load Sheet**. HRIntel shows every difference.

### Reopen a locked month {#payroll-reopen}
Only the Director can press **Reopen Payroll**, with a reason. The month returns to Finance Review as a new version. The
locked version is kept.

> **Important:** The statutory values are company settings. Let your accountant confirm them before the first live payroll.

## Incentives {#incentives}
<!-- roles: finance, director, hr; keywords: bonus, commission, target, achievement, slab, adjust incentive, incentive rule, import -->
HRIntel calculates every incentive from a rule and the achieved figures.

1. Open **Payroll & Finance › Incentives** and press **Add Incentive**, or **Import From Excel** for many.
2. Choose the employee, the month and the **Incentive Rule**, and enter the target and the achieved value.
3. Press **Calculate Incentive**, then **Submit For Approval** or **Submit All For Approval**.
4. The Director approves. With **Adjust Incentive** the Director can change the amount with a reason. The calculated amount is always kept.

Approved incentives are paid with the next payroll.

**Incentive rules.** On the tab **Incentive Rules** the Finance Head presses **Propose Rule**. A rule pays a percentage, an
amount per unit or a fixed amount, by slabs of achievement. It is used after the Director approves it.

## Salary slips {#salary-slips}
<!-- roles: finance, hr, director; keywords: payslip, publish, incentive statement, slip register, download slip -->
**Payroll & Finance › Salary Slips** lists the slips and statements by month. They are created from the **locked** payroll
in step 8 and become visible to the employees in step 9. If a slip is wrong, the payroll of that month has to be reopened;
a new slip then replaces the old one.

## Tax documents and due dates {#tax}
<!-- roles: finance, hr, director; keywords: form 16, TDS, PF payment, ESIC, professional tax, challan, declaration, annual salary statement, statutory -->
**Payroll & Finance › Tax Documents** has three tabs.

- **Documents**: upload the Form 16 of each employee, and generate the Annual Salary Statements of a financial year. HRIntel never creates a Form 16.
- **Statutory Due Dates**: TDS, PF, ESIC and Professional Tax for each payroll month. Pay and file outside HRIntel, then press **Mark As Done** and enter the challan or reference number.
- **Investment Declarations**: open a declaration and press **Accept**, or **Return** with a reason.

## Salary structure {#salary-structure}
<!-- roles: hr, finance, director; keywords: basic, HRA, components, allowance, CTC split, salary components -->
The structure splits the gross salary into components such as Basic and House Rent Allowance.

1. Open **Configuration › HR Policies** and select the tab **Salary Components**.
2. Press **Propose Structure**. Start with Basic. The percentages must add up to 100.
3. Choose who it applies to and from when, then press **Send For Approval**.

The Director approves it. The most specific level applies: a structure for one employee comes before one for the organization.

# Documents And Performance {#documents-cat}
<!-- icon: doc -->
Letters, uploaded documents, reviews, feedback and improvement plans.

## Letters and documents {#documents}
<!-- roles: hr, finance, director; keywords: generate letter, appointment letter, hike letter, promotion, warning letter, relieving, upload document, publish, repository -->
### Generate a letter {#generate-letter}
1. Open **Employee Documents › Document Generation** and press **Generate** beside the letter.
2. Choose the **Employee** and the effective date, and add a paragraph if needed.
3. Press **Create Draft And Submit**. It goes for approval.
4. After approval open it in the **Document Repository** and press **Publish To Employee**.

The employee sees a letter only after the last step. Salary slips and settlement statements are created by the payroll, and
the offer letter by the offer.

If **Generate** is not possible, the [template](#templates) of that letter is not approved yet.

### Find a document {#find-document}
**Employee Documents › Document Repository** holds all documents, with filters for type and status. Warning and PIP letters
are marked **Restricted** and open only for the people who may see them.

## Performance reviews {#reviews}
<!-- roles: hr, manager, director; keywords: appraisal, quarterly review, annual review, review cycle, evaluate team, score, criteria, weights -->
A review moves through five people: the employee, the reporting manager, the department head, HR and management.

### Evaluate a team member {#evaluate}
1. Open the evaluation from **My Tasks** or from **Performance Management › Quarterly Reviews** or **Annual Reviews**.
2. Read the self-evaluation and the attendance information.
3. Give a score from 1 to 5 for every criterion and write your comments.
4. Press **Submit Manager Evaluation**.

A department head, HR or management can agree, or press **Return To The Manager** with a comment. Management may change a
final score with a reason. The employee sees the result when it is final.

### Open and close a cycle {#review-cycle}
For the HR Head. Press **Open Review Cycle**, enter the name, the period and the closing date, then press **Open Cycle**.
Every full-time employee with a manager receives an evaluation. If someone does not evaluate themself in time, use
**Continue Without Self-Evaluation**. At the end press **Close Cycle**.

### Criteria {#criteria}
On the tab **Evaluation Criteria**, **Propose Criteria** changes the criteria and weights. The weights must add up to 100.
They are used by new cycles after the Director approves them.

> **Note:** When a month has more shortfalls than the limit, a point is taken off the attendance score.

## Feedback {#feedback}
<!-- roles: hr, manager, director; keywords: appreciation, concern, coaching, formal warning, warning letter, praise -->
Open **Performance Management › Feedback** and press **Record Feedback**. Choose the **Employee** and the **Feedback
Type**, write it and press **Save Feedback**.

- Positive and improvement feedback, coaching and appreciation are shown to the employee.
- A **Performance Concern** is shown only if you choose to share it.
- A **Formal Warning** goes to the HR Head first. The employee sees it after approval.

## Improvement plans (PIP) {#pip}
<!-- roles: hr, manager, director; keywords: performance improvement plan, PIP, targets, review, outcome, extend, underperformance -->
1. Open **Performance Management › PIP** and press **Start Improvement Plan**.
2. Describe the reason, the improvement areas, the expected performance, at least one measurable target and the action plan. Choose the length and the **Review Frequency**.
3. Press **Send For Approval**. After approval the plan is active and the employee acknowledges it.
4. At each review date press **Record Review** and enter the progress.
5. At the end press **Propose Outcome**: Successfully Completed, Extended or Unsuccessful. The outcome counts after its approval.

HRIntel changes nothing else about the employment. Every consequence is decided by people.

# Management And Reports {#management-cat}
<!-- icon: chart -->
Dashboards for management, analytics, reports and quick links.

## Director Dashboard {#director-dashboard}
<!-- roles: director; keywords: management intelligence, KPI, attrition, payroll cost, alerts, organization view, overdue approvals -->
**Management Intelligence › Director Dashboard** shows the whole organization: employees, attendance, hiring, payroll cost,
performance and alerts. Every figure, bar and alert opens the records behind it.

![Director Dashboard](img/director-dashboard.webp)

**Overdue Approvals And Actions** lists what is late and with whom it waits.

## HR Analytics {#hr-analytics}
<!-- roles: hr, director; keywords: trend, headcount trend, hiring funnel, tenure, source, joiners exits, leave utilization -->
**Management Intelligence › HR Analytics** shows developments over time: headcount of the last 12 months, the hiring
funnel, tenure, leave use by department, where candidates come from, and joiners and exits of the last quarters.

## Reports {#reports}
<!-- roles: manager, hr, finance, director; keywords: export, excel, download, register, report list, csv -->
**Reports** lists the HR, attendance, payroll and performance reports of your role. Press **Open Report**. It opens the
live page with the right filter, so the figures are always current.

To save it, press **Export** above the table. Export is available to the Director, the HR Head and the Finance Head.

## Quick Links {#quick-links}
<!-- roles: manager, hr, director, admin; keywords: google form, registration form, onboarding form, link, share, whatsapp -->
**Quick Links** keeps the forms and sheets you need often, such as the Candidate Registration Form and the Employee
Onboarding Form. Press **Open Link** or **Copy Link**.

The Director, the HR Head and the Super Admin can press **Add Quick Link**, and **Edit**, disable, move or **Remove** a link.

# Configuration {#config-cat}
<!-- icon: gear -->
Shifts, leave types, rules, letter templates and approval levels.

## Shifts and shift allocation {#shifts}
<!-- roles: hr, director; keywords: shift master, add shift, allocate shift, flexible, fixed, weekly off, timing change, early late shift, end allocation, time format, 24 hour; new: 2026-12-23 -->
**Configuration › HR Policies › Shift Master** holds the shifts and who works them.

### Add or change a shift {#add-shift}
1. Press **Add Shift**, or **Change Shift** beside an existing one.
2. Enter the name, the start and end time, the weekly off and **Effective From**.
3. Press **Send For Approval**.

The Director approves it. While it waits, the person who proposed it can press **Withdraw**. A shift that nobody uses any
more can be taken out with **Remove**; past days keep it.

### Allocate a shift {#allocate-shift}
1. Press **Allocate Shift**.
2. Choose the level: the organization, a branch, a department, a designation or one employee. The most specific level applies.
3. Choose the **Shift**, **Effective From** and, if it ends, **Effective To**.
4. Choose the **Shift Timing**: Fixed, or Flexible when the shift changes from week to week.
5. Choose the **Weekly Off**: as set on the shift, a fixed day, or flexible.

With flexible timing or a flexible weekly off, the manager plans the days in the [weekly roster](#roster).

An allocation that has not started can be changed with **Edit** or removed with **Delete**. One that has started can be
changed from a date with **Change** or stopped with **End**. Past days never change.

### Time format {#time-format}
On the tab **Display Settings**, choose the 12-hour or the 24-hour clock for everyone.

## Leave types {#leave-types}
<!-- roles: hr, director, finance, admin; keywords: casual leave, sick leave, maternity, paternity, comp off, leave policy, leave type master -->
**Configuration › HR Policies › Leave Types** lists all leave types. Employees can apply only for **Active** ones, at
present Earned Leave and Leave Without Pay. The others are drafts until their policy is decided.

## Rules {#rules}
<!-- roles: hr, finance, director; keywords: grace period, fine amount, working hours rule, notice period, probation period, policy change, simulate, draft rule, effective date, approve rule -->
**Configuration › Rules** is the one place for the values HRIntel calculates with: grace period, working hours, shortfall
fine, leave credit, notice period, statutory rates and more. Each rule has a history with its dates.

### Change a rule {#change-rule}
1. Open the rule and press **Propose Change**.
2. Enter the **New Value**, who it applies to, **Effective From** and the reason.
3. Press **Send For Approval**. The Director decides. Until then the current value stays in force.

The HR Head and the Director can propose any rule, the Finance Head the payroll rules. While it waits, the person who
proposed it can press **Withdraw Change**.

### Try it first {#simulate-rule}
Enter a value and press **Run Simulation**. HRIntel calculates a past month again with that value and shows the
difference. Nothing is stored.

### Draft rules {#draft-rules}
A rule marked **Draft** uses a sample value that nobody has approved. The Director can approve it as it is with **Approve
This Value**, or the correct value can be proposed.

## Templates and notification rules {#templates}
<!-- roles: hr, director, admin; keywords: letter template, edit letter text, placeholders, e-mail notice, alerts, who gets copy -->
### Letter templates {#letter-templates}
Open **Configuration › Templates**, choose the letter and press **Edit Template**. Words in curly brackets, such as
`{Employee Name}`, are filled in automatically. Give the reason and press **Send For Approval**. A letter can be generated
only when its template is approved.

### Notification rules {#notification-rules}
The tab **Notification Rules** lists the events that create a notice, such as a late arrival, a missing punch or a pending
approval. Press **Change** to switch one on or off and to choose whether the manager and HR get a copy.

## Approval workflows and checklists {#workflows}
<!-- roles: hr, director, admin; keywords: approval levels, change approver, onboarding checklist, exit checklist, verification checks, days to decide -->
**Configuration › Approval Workflows** has two tabs.

- **Workflows**: the approval levels of each request and the days to decide. Press **Change**, set one to five levels and press **Send For Approval**. Requests that already run keep their old levels.
- **Checklists**: the activities for onboarding, exit and verification. Press **Add Activity** or change one: its team, and how many days before or after the joining or last working date it is due. New cases use the change.

Only the HR Head can change them.

# Administration {#admin-cat}
<!-- icon: shield -->
Logins, roles, the audit log, notices and integrations.

## Users and logins {#users}
<!-- roles: admin; keywords: create login, reset password, one-time link, assign role, disable user, new user, super admin, forgot password -->
### Create a login {#create-login}
1. The person must be in the Employee Master first.
2. Open **Administration › Users** and press **Create Login** beside the person.
3. Enter the **Login Email** and tick the roles. Everyone is an Employee; a person with a team becomes Reporting Manager by itself.
4. Press **Save Login**. A **one-time link** appears.
5. Press **Copy Link** and send it to that person only. It works once and for 48 hours.

The person sets their own password. You never see it.

### Forgotten password or lost link {#reset-login}
Open **Edit Login** for the person, tick the option for a new password link, save, and send the new link.

### Take a login away {#disable-login}
Open **Edit Login** and make it inactive. The login of a relieved employee is closed by itself. At least one active Super
Admin must always remain.

## Roles, audit log and notices {#admin-pages}
<!-- roles: admin, director, hr; keywords: permissions matrix, audit trail, who changed, log, e-mail mode, notifications sent, history -->
- **Roles And Access** shows which role may do what.
- **Audit Logs** record who did what and when. An entry can never be changed or deleted.
- **Notifications** lists every notice HRIntel created. The line at the top says whether notices are only recorded, sent to a test mailbox, or sent to the employees.

## Integration Status {#integration}
<!-- roles: admin, director; keywords: attendance source, device connection, last read, error, no attendance data, sync -->
**Administration › Integration Status** shows when attendance was last read, how many punches came in and whether something
went wrong. If today's punches are missing for everybody, look here first, then press **Refresh Attendance**.

# Frequently Asked Questions {#faq-cat}
<!-- icon: faq -->
Short answers to the questions people ask most.

## Frequently asked questions {#faq}
<!-- roles: all; keywords: faq, questions, help, problem, not working, why -->
### I forgot to punch. What do I do? {#faq-forgot-punch}
Press **Request Regularization** on **My Dashboard**, choose the date, enter the missing time and the reason, and submit.
Your manager decides. See [Correcting your attendance](#regularization).

### How do I apply for leave? {#faq-leave}
Press **Apply For Leave** on **My Dashboard**. See [Applying for leave](#apply-leave).

### How many leave days do I have left? {#faq-balance}
**My Dashboard** shows your **Available Leave Balance**. **My Leaves** shows how it is made up. See [Your leave balance](#leave-balance).

### Where is my salary slip? {#faq-slip}
In **My Workspace › My Documents**, as soon as Finance has published the month. See [My Documents](#my-documents).

### Why was money deducted for short hours? {#faq-deduction}
Open **My Attendance**. **Working-Hour Shortfalls** lists each day, the missing minutes and the reason. The rules are in
[Working hours and shortfalls](#shortfalls).

### Why does today show Awaiting Data? {#faq-awaiting}
The punches of today are not complete yet. The day is final about two hours after your shift ends.

### Who approves my requests? {#faq-approver}
Your reporting manager. **My Requests** shows the name beside each request. If the person is away, they or HR can pass it on.

### I forgot my password. {#faq-password}
Ask your HRIntel Super Admin for a new one-time link. See [Signing in](#sign-in).

### My name, phone number or bank account is wrong. {#faq-details}
Tell HR. Only HR can change employee details.

### Why can't I see a page a colleague has? {#faq-menu}
The menu follows your role. See [Who sees what](#roles).

### Can my manager see my salary? {#faq-salary-privacy}
Not as a manager. Only you, the Director, the HR Head and the Finance Head see it.

### My leave was rejected. Can I apply again? {#faq-rejected}
Yes. Open the application to read the reason, then send a new one.

### Does a holiday inside my leave cost a leave day? {#faq-holiday-in-leave}
No. Published holidays and your weekly offs are not counted.

### I worked on my weekly off or on a holiday. {#faq-worked-off}
The punches are recorded, but the day stays a weekly off or a holiday. Speak to your manager. For a flexible schedule, the
manager can move the weekly off in the roster.

# Help And Support {#help-cat}
<!-- icon: help -->
How to use this Help Centre and whom to ask.

## Using the Help Centre {#using-help}
<!-- roles: all; keywords: help center, help centre, manual, search help, print manual, pdf, question mark, support, contact; new: 2026-12-23 -->
Press **?** at the top of any page. The Help Centre opens above your work, and your page stays as it was.

- **Search**: type what you want to do in your own words, for example "missing punch" or "salary slip". Use the arrow keys and Enter to open a result.
- **Topics**: choose a category on the left. On a phone, press **Topics** first.
- **Badges** show who a feature is for. **Applies to you** means that your role has it. You may read about everything; that does not change what you can do.
- **Close** it with × or the Esc key. When you open it again, you are where you left off.
- **Open full manual** shows everything on one page in a new tab. Press **Print** there to print it or save it as a PDF.

### Still stuck? {#support}
- About your attendance, leave or details: ask your **reporting manager** or **HR**.
- About salary, slips or tax: ask **Finance**.
- About signing in: ask your **HRIntel Super Admin**.

Say which page you were on and what the message said. A picture of the screen helps.
