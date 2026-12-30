# HRIntel Help Centre (30-Dec-2026)

The **?** icon in the header (left of Chat and the bell) opens the Help Centre: search, categories, articles, and
**Open This Page** on an article whose page is in the person's menu.

## Where things are
- `hrintel_app/hrintel/help_manual.md` — the whole manual, one Markdown file. **First draft written from the screens:
  HR to review the wording before release.**
- `hrintel_app/hrintel/help.py` — reads the file (again whenever it changes) and answers `GET /api/help`.
- `hrintel_app/web/help.js`, the `.hcw` button in `web/index.html`, the `.hc*` rules at the end of `web/app.css`.
- `tests/test_help_centre.py`.

## Access
Every article carries its own rule, in the words of `access.py`:

    ## Payroll Run {#pay-run} <!-- for: DHF; can: pay|payPrep; route: pay-run; keywords: salary, lock -->

- `for` — screen letters as in the menu (D, H, F, M, S; E = everyone). One is enough.
- `can` — optional permissions (`access.CAPS`), separated by `|`. One is enough.
- `not` — optional letters that do NOT get the article (the Director has no My Workspace).
- `route` — the page the article describes.

The server filters by the signed-in person's roles and sends only what is allowed; the tags themselves are not sent.
An article without `for`, or naming an unknown permission, is shown to nobody and logged. The test keeps each article's
`for` equal to the letters of its page in `web/ui.js` NAV, so a menu change that is not mirrored in the manual fails.

## Editing the manual
Edit `help_manual.md` and save; no restart. Supported: paragraphs, `**bold**`, `` `code` ``, `-` and `1.` lists,
`> note`, `### section`, `[text](#article-id)`. Everything else is shown as plain text.
