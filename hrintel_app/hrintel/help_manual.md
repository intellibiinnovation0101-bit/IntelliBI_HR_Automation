<!-- IntelliBI HRIntel user manual. FIRST DRAFT (30-Dec-2026), written from the screens: HR to review the wording before release.
     Format and access tags: see hrintel/help.py. Each article is sent only to the people its tags allow.
     Keep each `for` equal to the letters of its page in the menu (web/ui.js NAV); tests/test_help_centre.py checks it. -->

# Getting Started {#start}

## Finding your way around {#start-nav} <!-- for: E; keywords: menu, navigation, home, logo, back, portal, switch -->
The menu on the left lists the pages your role includes. Select a group to open it, then a page.

- **Collapse Menu** at the top of the menu shrinks it to icons; select it again to widen it.
- The **IntelliBI logo** at the top left always returns to your first page.
- The browser's Back button returns to the screen you came from.
- Tables have their own search, filters and sorting. **Export** on a table downloads what it currently shows as a file for Excel.

> You only see pages and information your role allows. If a page you expect is missing, ask HR which role you hold.

## Your account and password {#start-account} <!-- for: E; keywords: password, login, sign in, logout, profile, email -->
Select your name at the top right to open the account menu.

- **My Profile** opens your own record.
- **Change Password** lets you set a new password. It needs at least 8 characters, with a letter and a number.
- **Logout** at the top right signs you out.

Forgotten password or no login yet? Ask the HRIntel Super Admin for a one-time link. Nobody else can see your password.

## Tasks and approvals {#start-tasks} <!-- for: E; route: tasks; keywords: bell, pending, to do, notification, approve -->
The bell at the top right shows how many tasks are waiting for you and opens **Tasks › To Do**.

- **To Do** lists work items assigned to you. Open a task to go straight to the record.
- If you approve requests, **Tasks › Approvals** lists the requests waiting for your decision.

See also [Deciding requests](#team-approvals) if you approve for a team.

## Chat with colleagues {#start-chat} <!-- for: E; keywords: chat, message, do not disturb, out of office, sound -->
The speech-bubble icon at the top right opens IntelliBI Chat, when chat is switched on for you.

- Select **+** to start a conversation, or search for a person.
- The gear icon opens chat **Settings**: sound, Do Not Disturb, pop-ups, your picture and out of office.
- Chat is for work. The Internal Communication Policy applies to all chat; you can read it under Company Policies.

## Help Centre {#start-help} <!-- for: E; keywords: help, manual, guide, search -->
The **?** icon at the top right opens this Help Centre on any page.

- Type in **Search help** to find a topic by any word.
- Topics are limited to what your role can open in HRIntel.
- **Open This Page** at the end of a topic takes you to the page it describes.

# My Workspace {#ws}

## My Dashboard {#ws-home} <!-- for: E; not: D; route: ws-home; keywords: home, hours this week, shortfall, balance, next holiday -->
Your first page. It shows your hours this week, working-hour shortfalls for the month, your available leave balance, open requests, pending tasks and the next holiday. Select any tile to open the page behind it.

**Apply For Leave** and **Request Regularization** are at the top of the page.

## My Profile {#ws-profile} <!-- for: E; not: D; route: ws-profile; keywords: personal details, contact, record -->
Your employee record as HR holds it. If a detail is wrong, tell HR; only HR can change the record.

## My Attendance {#ws-att} <!-- for: E; not: D; route: ws-att; keywords: punch, hours, shortfall, regularization, correction, device -->
Your attendance for the selected month, taken from the office attendance device. Use the month selector at the top to look at another month.

- A day with fewer hours than required is listed as a working-hour shortfall.
- If a day is wrong (for example a missed punch), raise a **Regularization** request for that day. The original device record is always kept; an approved request recalculates the day.

## Leave {#ws-leave} <!-- for: E; not: D; route: ws-leave; keywords: apply leave, earned leave, balance, cancel, approval -->
**Apply For Leave** opens the leave form. Your request goes to your approver, and its status appears on this page and under My Requests.

- Earned Leave is credited automatically on the 1st of every month.
- Your available balance is shown on this page and on My Dashboard.

## Holidays {#ws-holidays} <!-- for: E; route: lv-hol; keywords: holiday calendar, annual, festival -->
The Annual Holiday Calendar for the year. The next holiday is also shown on My Dashboard.

## Salary and payslips {#ws-pay} <!-- for: E; not: D; route: ws-pay; keywords: salary, payslip, deduction, slip, month -->
Your own salary information and payslips. A payslip appears after payroll for the month is locked and the slips are published.

Where deductions apply for a month, the page lists each deduction line so you can see how the amount was reached.

## My Documents {#ws-docs} <!-- for: E; not: D; route: ws-docs; keywords: letter, document, investment declaration, upload -->
Letters and documents issued to you. Select a document to view it.

**Upload Investment Declaration** lets you submit your declaration for tax purposes.

## My Performance {#ws-perf} <!-- for: E; not: D; route: ws-perf; keywords: review, quarterly, annual, improvement plan -->
Your reviews and, if one is open, your improvement plan. Select a row to open it.

## My Requests {#ws-req} <!-- for: E; not: D; route: ws-req; keywords: request status, pending, onboarding, resignation -->
The requests you have raised and where each one stands.

## Company Policies {#ws-pol} <!-- for: E; not: D; route: ws-pol; keywords: policy, acknowledge, attendance policy, communication policy -->
The policies that apply to you. Open a policy, read it, and select **Read And Acknowledge**. An acknowledged policy is marked Acknowledged.

## Resignation {#ws-resign} <!-- for: E; not: D; route: ws-resign; keywords: resign, notice period, exit -->
**Submit Resignation** starts your resignation. After you submit, the page shows its status. Talk to your manager or HR first if you can.

# Team And Approvals {#team}

## Deciding requests {#team-approvals} <!-- for: DHFMS; route: tasks-appr; keywords: approve, reject, pass, leave approval, regularization approval -->
**Tasks › Approvals** lists the requests waiting for your decision. Open a request to approve or reject it, or pass it to another approver.

> You cannot decide your own request. It goes to your reporting manager, or to HR when you have none.

## Your team's pages {#team-pages} <!-- for: M; keywords: my team, reportees, team attendance, team leave -->
As a manager you see your team under **My Team** in the menu: Overview, Attendance, Leave, Performance, Exits, Hiring and Joiners. Each entry opens its first page; the others are tabs at the top of the page.

You see the people who report to you, directly or through their managers. A Department Head also sees the department.

# Dashboards {#dash}

## HR Overview {#dash-hr} <!-- for: DHFM; route: dash-hr; keywords: headcount, overview, summary -->
A summary of the people in your access. Select a figure to open the records behind it.

## Attendance Overview {#dash-att} <!-- for: DHFM; route: dash-att; keywords: present, absent, late, refresh attendance -->
Today's and the month's attendance for the people in your access. If your role includes it, **Refresh Attendance** reads the latest records from the attendance device.

## Executive Summary {#mi-dir} <!-- for: D; route: mi-dir; keywords: director dashboard, organisation, alerts -->
The organization-level view for the Director. Every figure, bar and alert opens the records behind it.

## HR Analytics {#mi-hr} <!-- for: DH; route: mi-hr; keywords: analytics, trends, attrition -->
Trends across the organization for the Director and HR.

# Employees {#emp}

## Directory {#emp-master} <!-- for: DHFM; route: emp-master; keywords: employee master, add employee, import, excel -->
The Employee Master: one row per employee in your access. Select a row to open the profile.

With the right to edit employees, **Add Employee** creates a record and **Import From Excel** loads several at once.

## Profiles {#emp-profiles} <!-- for: DHFM; route: emp-profiles; keywords: profile, employee record -->
Employee profiles for the people in your access. Pay, personal and bank details are shown only to the roles that hold those permissions; bank and identity numbers are masked.

## Org Chart {#emp-org} <!-- for: DHFM; route: emp-org; keywords: organisation structure, reporting manager, hierarchy -->
The organization structure, built from the Reporting Manager field in the Employee Master. The same field decides who sees a team and who approves.

# Attendance {#att}

## Daily, Monthly and Calendar {#att-daily} <!-- for: DHFM; route: att-daily; keywords: daily attendance, monthly attendance, calendar, hours -->
Three views of the same attendance records for the people in your access: **Daily** for one date, **Monthly** for totals by person, and **Calendar** for a month at a glance. Use the month selector on Monthly and Calendar.

## Regularization {#att-reg} <!-- for: DHFM; route: att-reg; keywords: correction, missed punch, new request -->
Attendance correction requests. **New Request** raises one. The original device record is always kept; an approved request recalculates the day.

# Leave {#lv}

## Applications {#lv-apps} <!-- for: DHFM; route: lv-apps; keywords: leave application, pending leave, apply -->
Leave applications of the people in your access. Select one to open it. **Apply For Leave** raises a new application.

## Balances and History {#lv-bal} <!-- for: DHFM; route: lv-bal; keywords: leave balance, credit, opening balance, ledger -->
**Balances** shows each person's leave balance. Earned Leave is credited automatically on the 1st of every month. Select a row to see every credit and deduction.

With the right to edit employees, **Set Opening Balance** records a starting balance. **History** lists decided applications.

# Recruitment {#ta}

## Requisitions {#ta-req} <!-- for: DHM; route: ta-req; keywords: job requisition, raise, vacancy, hiring -->
Job requisitions. **Raise Requisition** asks for a new position; select a requisition to follow it.

## Candidates {#ta-cand} <!-- for: DHM; route: ta-cand; keywords: candidate, pipeline, stage, registration form, duplicate -->
Select a pipeline stage to list its candidates. Possible duplicates are found from the contact number and the e-mail address.

With hiring rights, **Add Candidate** records a candidate and **Share Registration Form** sends the candidate the form to fill in.

## Interviews {#ta-iv} <!-- for: DHM; route: ta-iv; keywords: interview, schedule, feedback, interviewer -->
Scheduled interviews and their feedback. Select an interview to open it.

## Offers {#ta-offer} <!-- for: DH; can: pay; route: ta-offer; keywords: offer letter, salary offer -->
Offers to selected candidates. An offer contains the salary, so this page opens only for roles that may see pay.

# Onboarding {#onb}

## New Joiners {#onb-join} <!-- for: DHFMS; route: onb-join; keywords: joiner, onboarding tasks, probation -->
People who are joining or have just joined, and their onboarding and probation records. Select a row to open it.

## Verification {#onb-docs} <!-- for: DH; route: onb-docs; keywords: background verification, document check, checklist -->
Background verification of each new joiner. The checks are configured under Settings › Workflows › Checklists.

## Induction {#onb-ind} <!-- for: DH; route: onb-ind; keywords: induction, orientation, training session -->
Company induction, HR policy orientation, department induction, and process, application and role-specific training. With hiring rights, **Schedule Session** adds one.

## Knowledge Transfer {#onb-kt} <!-- for: DHM; route: onb-kt; keywords: KT, handover, session -->
Knowledge transfer sessions for new joiners and for handovers before an exit. **Schedule KT** adds a session.

# Offboarding {#off}

## Resignations {#off-res} <!-- for: DHM; route: off-res; keywords: resignation, notice, last working day -->
Resignations of the people in your access. Select one to open it. With hiring rights, **Record Resignation** enters one on an employee's behalf.

## Exit Formalities {#off-exit} <!-- for: DHSFM; route: off-exit; keywords: exit, clearance, handover, assets -->
The exit steps for each leaving employee. Each role sees and completes its own part.

## Final Settlement {#off-fnf} <!-- for: DHF; can: pay|payPrep; route: off-fnf; keywords: full and final, settlement, FnF -->
Full and final settlement for leaving employees. Select a row to open the settlement.

# Payroll {#pay}

## Payroll Run {#pay-run} <!-- for: DHF; can: pay|payPrep; route: pay-run; keywords: salary processing, lock, month -->
Salary processing for a month. Select a month to open it. Payslips are created from the locked payroll.

## Incentives {#pay-inc} <!-- for: DHF; can: pay|payPrep; route: pay-inc; keywords: incentive, rule, adjust -->
HRIntel calculates each incentive from its rule. The Director may adjust an incentive with a reason; the calculated value is always kept.

## Payslips and Tax {#pay-slip} <!-- for: DHF; can: pay|payPrep; route: pay-slip; keywords: salary slip, publish, tax document -->
**Payslips**: slips are created from the locked payroll. Employees see their own slips after publication. **Tax** holds the tax documents.

# Documents {#doc}

## Generate {#doc-gen} <!-- for: DHF; route: doc-gen; keywords: letter, template, signatory, generate document -->
Letters are filled from the approved template with the employee details and the authorized signatory, then sent for approval.

## Repository {#doc-repo} <!-- for: DHF; route: doc-repo; keywords: issued documents, import, archive -->
Every document issued through HRIntel. Select one to view it. With the right to import, **Import Issued Documents** adds documents issued before HRIntel.

# Performance {#pf}

## Quarterly and Annual Reviews {#pf-q} <!-- for: DHM; route: pf-q; keywords: review cycle, quarterly, annual, rating -->
Review cycles and the reviews in them. Select a review to open it.

## Feedback {#pf-fb} <!-- for: DHM; route: pf-fb; keywords: feedback, record feedback -->
**Record Feedback** adds feedback about a person in your access. Select a row to open it.

## Improvement Plans {#pf-pip} <!-- for: DHM; route: pf-pip; keywords: PIP, performance improvement plan -->
Performance improvement plans. Managers and HR can use **Start Improvement Plan**.

# Reports And Links {#rep}

## Reports {#rep-reports} <!-- for: DHFM; route: rep; keywords: report, export, excel -->
Each report opens the live screen with the right filters. Use **Export** on the screen for an Excel file.

## Quick Links {#rep-ql} <!-- for: DHMS; route: ql; keywords: link, shortcut, whatsapp -->
Shortcuts your organization uses often. With the right to manage links, **Add Quick Link** and **Manage Links** maintain the list.

# Settings {#cfg}

## Policies {#cfg-pol} <!-- for: DHFS; route: cfg-pol; keywords: HR policy, policy master -->
The HR policies held in HRIntel. Select a policy to open it.

## Rules {#cfg-rules} <!-- for: DHFS; route: cfg-rules; keywords: rule master, attendance rule, leave rule, deduction rule, draft -->
One rule master for attendance, leave and deductions. Draft rules use sample values until the business rule is provided and approved.

## Templates {#cfg-tpl} <!-- for: DHS; route: cfg-tpl; keywords: letter template, version -->
The letter templates and their versions. Select a template to open it.

## Workflows {#cfg-wf} <!-- for: DHS; route: cfg-wf; keywords: approval workflow, checklist, approver -->
The approval workflows and checklists. Select a workflow to open its versions.

# Admin {#adm}

## Users {#adm-users} <!-- for: S; route: adm-users; keywords: login, one-time link, deactivate, user -->
A login belongs to one employee. The person sets their own password with a one-time link; nobody else can see it.

## Roles and Access {#adm-access} <!-- for: SD; route: adm-access; keywords: role, permission, access matrix -->
What each role may see and do. The server checks every one of these permissions on every request. Hiding a menu is never the control.

## Audit Log {#adm-audit} <!-- for: SDH; can: audit; route: adm-audit; keywords: audit, who did what, history -->
An append-only record of who did what and when. The database refuses to change or delete an entry. The latest 1,000 entries are shown.

## Notifications {#adm-notif} <!-- for: DH; can: notices; route: adm-notif; keywords: notice, reminder, alert -->
The notices HRIntel has created. Every notice is created once per employee, event and date.

## Integrations {#adm-integ} <!-- for: SD; route: adm-integ; keywords: integration status, attendance device, refresh -->
The status of the connections HRIntel depends on. If your role includes it, **Refresh Attendance** reads the latest device records.
