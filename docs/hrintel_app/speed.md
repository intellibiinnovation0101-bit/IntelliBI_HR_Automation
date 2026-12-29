# HRIntel - speed (29-Dec-2026)

Nothing here changes what a screen shows, who may see or do what, any calculation or any saved data. The server works
out the same snapshot, faster, and does not work it out again when nothing changed.

## What was slow, and why

HRIntel sends one snapshot per person; every screen is drawn from it in the browser (a tab switch never asks the server).
So the snapshot is the whole waiting time: it is built when the page opens, after every Save, and every 3 minutes.

| Cause (measured) | Share of the Director's snapshot |
|---|---|
| The review screen read the whole month's attendance of everybody once per evaluation and month (38 times) | 70% |
| Rule values worked out again for every employee and day although only the dates and scopes of the versions matter | 5% |
| Salary, salary structure, workflow and shift tables read once per employee / kind | 9% |
| FastAPI's generic JSON encoder on a 630 KB answer, sent uncompressed | about 150 ms on top |
| The same snapshot built again every 3 minutes, and on every page open, although nothing had changed | all of it |
| Several people at once: the calculations ran side by side and slowed each other down (3 people: 2.5-10 s per click) | - |

## What changed

| Where | What |
|---|---|
| `hrintel/memo.py` (new) | `of(c)`: what one request already read, kept on its database connection; emptied by every statement that is not a SELECT, by every commit / rollback / savepoint and whenever the connection is handed out. `Version`: SQLite's own change counter (`PRAGMA data_version`), which moves whenever anyone changes the database file. |
| `service.py` month_rows, hourly_rate | A month's day records and the salary table are read once per request. Every caller gets its own copy. `month_rows(c, ym, only)` returns one employee's records. |
| `rules.py` | One read of the rule master per request. `values()` shares an answer between calls that are alike in everything the versions can tell apart (dates at which a version starts or ends; branch, department, designation, employee named by a version). |
| `payroll.py` structure, `flow.py` levels, `attendance.py` Shifts | Salary structures, active workflows and the shift tables are read once per request; an allocation is looked up once per person and date. |
| `server.py` snap_text | The snapshot is kept, as the text that is sent, per person. It is used again only while the database version, the day, the person's roles and the settings are the same; the version is read before anything else. Any change by anyone (also from outside the application) makes the next request build it anew. |
| `server.py` as_json, send_json | The JSON text is written directly (the same text as before) and sent compressed when the browser accepts it (630 KB becomes 58 KB). |
| `server.py` App.turn | One calculation at a time: snapshots, month data and actions take turns, so each runs at full speed. Kept snapshots and short answers do not wait. |

## Tests

`tests/test_speed.py` (9): a request sees its own change at once; a rollback and the next request start empty; callers get
their own copies; rule values equal working each one out (scoped, ended and draft versions, 70 dates, every person); the
snapshot is kept only while nothing changed (another person's save, a change from outside, the next day); each person gets
their own; compressed only when accepted; nothing is remembered for an engine that was not prepared; checked mode.

Checked mode: `set HRINTEL_VERIFY=1` before running the tests makes every remembered answer be worked out again and
compared (an out-of-date one fails the test). The whole suite passes in this mode.
