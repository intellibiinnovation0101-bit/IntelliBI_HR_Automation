# HRIntel menu (29-Dec-2026)

The sidebar is defined in `hrintel_app/web/ui.js` (`NAV`, `TEAM`, `menu()`). Routes, data, permissions and the server
are unchanged; the server still checks every request.

## Rules
- A group says whose or what it is, so a page under it does not repeat the word. The heading on the page keeps the full
  name (`V[route].t`, or `TITLE` where the page itself was renamed).
- **Director:** no My Workspace; opens on HR Overview. An old address of a workspace menu page opens HR Overview.
  The Director's own record stays under Employees > Profiles and under the name at the top right.
- **Everyone else** opens on Home (the page headed My Dashboard).
- **Manager without Director, HR or Finance rights** (`TEAMV`): My Workspace, My Team, Tasks. Each My Team entry opens
  its first page; the other pages the manager already had are tabs above the heading (`.subnav.team`).
  Exits shows only while a resignation in the team exists. Hiring and Joiners always show, because a manager can raise
  a requisition and schedule a knowledge-transfer session at any time.
- A page the server answers with "Restricted" is not in the menu: Payroll pages, Offers, Final Settlement, Audit Log
  and Notifications follow the same permission the page itself checks.
- Holidays is listed once: in My Workspace, or in Leave for Director, HR and Finance.

## New pages in My Workspace (existing data and actions only)
- Profile (`ws-profile`): the person's own employee profile, without the Salary tab.
- Salary & Payslips (`ws-pay`): own salary history and structure, and own salary slips (moved from Documents).
- Resignation (`ws-resign`): Submit Resignation (the existing form and workflow), status, Withdraw, earlier requests.
  The button is no longer on the dashboard.
- Policies (`ws-pol`): the Attendance and Working Hours Policy with Read And Acknowledge.

## Also fixed
`tblBody` in `ui.js`: a table cell made of a number stopped Daily Attendance, Job Requisitions and Salary Processing
from loading in the sample company (introduced by the 29-Dec no-wrap rule).

## Tests
`tests/test_menu_browser.py` (10). `test_navigation_browser.py` and `test_weekly_adjust_browser.py` updated for the
new names and for the Director having no workspace.

Backup of the files before this change: `_to_delete/menu_names_pre_20261229_194940/`.

## Parent menus open and close (29-Dec-2026, later the same day)
A click on a parent opens it, the next click closes it, also while one of its pages is selected; the arrow and
`aria-expanded` follow; the page, the address and the server are not touched. `S.open[key]` is true or false once the
person or a navigation has set it; an untouched parent is open when it holds the current page (`grpOpen`). A navigation
to another screen opens the parent it lands in; a tab, a filter and the 3-minute refresh leave the menu alone.
Icons only (collapsed menu): a parent icon opens the wide menu with that parent open. Phone width: the submenus are
not on screen, so a parent icon opens its first page as before. Tests: `tests/test_sidebar_browser.py` (7).
Cause of the old behaviour: the parent of the current page was always drawn open (`S.open[k] || act`), so a click on
it could not close it, and a click on any other parent also opened its first page.
