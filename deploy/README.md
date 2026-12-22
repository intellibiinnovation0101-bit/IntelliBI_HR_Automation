# HRIntel deployment

Laid out like SalesIntel's `deploy\` folder: one file for the Dell, one for the Office PC.
HRIntel releases go through GitHub (branch `claude/project-thread-hnaerm`), not through a Drive release folder, and there is no automatic rollback yet.

## Every release

| PC | Do |
|---|---|
| Dell | Double-click `deploy\HRIntel_Deploy_Dell.bat`. Check the list of changes, press **Y** and type a short description. |
| Office PC | Double-click `deploy\HRIntel_Deploy_OfficePC.bat`. |

Both windows end with a banner:

- Dell: PUBLISHED / NOT PUBLISHED.
- Office PC: DEPLOYED, or a message saying why nothing was changed.

The Office PC run takes these steps, in order:

1. Get the latest code. It stops, and changes nothing, if a program file was edited on this PC.
2. Install the Python packages (`.venv`).
3. Settings for the office network in `config\config.local.yaml`: `host: 0.0.0.0`, attendance from Drive, e-mail in `log` mode.
4. Run the automatic tests.
5. Start HRIntel whenever this Windows user signs in (task "IntelliBI HRIntel").
6. Show the address for the other PCs and the firewall command.

## Never sent to GitHub

The Dell file refuses `output\`, `data\`, `credentials\`, `temp\`, `logs\`, `config\config.local.yaml` and any spreadsheet, CSV, PDF, database or key file.
Employee files with salaries go to the Office PC by USB.

## Kept on every deployment

`data\` (the HRIntel database), `output\` (backups, payslips, letters), `credentials\`, `config\config.local.yaml` and every hand-edited program file.

## Once, on the Office PC

If the batch file cannot run there, type the commands in [docs/hrintel_app/run.md](../docs/hrintel_app/run.md#office-pc-production) into Command Prompt.
Then open <http://localhost:8620> on the Office PC, create the first login and import the employees under **Employees > Employee Master > Import From Excel**.

## Files

- `HRIntel_Deploy_Dell.bat`: commit and push from the Dell.
- `HRIntel_Deploy_OfficePC.bat`: fetch and install on the Office PC. Works the first time from an empty folder too.
- `hrintel_install.ps1`: the install steps 2 to 6.
