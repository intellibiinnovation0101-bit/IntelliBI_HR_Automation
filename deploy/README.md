# HRIntel one-click deployment

The same steps, menu and banners as SalesIntel's `deploy\` tools. HRIntel starts by itself on the Office PC in the same way as SalesIntel and OperationsIntel.

## Every release

| PC | Do |
|---|---|
| Dell | Double-click `deploy\HRIntel_Deploy_Dell.bat`. Check the summary, press **Y** to publish. The release is named by its version, as in SalesIntel. |
| Office PC | Double-click `deploy\HRIntel_Deploy_OfficePC.bat` and click **Yes** for administrator. Press **Enter** (Deploy). |

Both windows show numbered steps and end with a banner:

- Dell: PUBLISHED / NOT PUBLISHED.
- Office PC: DEPLOYED / ROLLED BACK / ALREADY UP TO DATE / NOT DEPLOYED.

The Dell run: pre-checks (branch, up to date with GitHub, no private files), the blocking tests (the HRIntel suite and a syntax check), the version (`deploy\release.json`, for example 2026.12.22.1), a boot test on a throw-away database, your approval, then commit and push.

The Office PC run takes these steps, in order:

1. Pre-checks.
2. Fetch and verify the published release.
3. Stop HRIntel (its automatic start-up is paused).
4. Backup to `C:\IntelliBI_Backups\HRIntel\<date_time>`: `data\`, the settings, hand-edited program files.
5. Update the code to the release.
6. Python packages.
7. Settings for the office network and automatic start-up.
8. Start HRIntel.
9. Post-deployment checks: it answers, the right version, the start page, the database kept.

If anything fails after step 3, it rolls back by itself: the previous code and settings come back and HRIntel starts again. `data\` is not changed.

Logs: Dell `deploy\logs\`; Office PC `C:\IntelliBI_Backups\HRIntel\logs\`, history in `deployments.csv`, the last 10 backups beside it.

## Office PC menu

| Option | What it does |
|---|---|
| `[1] Deploy` | Installs the newest published release (the default). |
| `[2] Check only` | Shows the plan and changes nothing. |
| `[3] Roll back` | Returns to the version before the last deployment. |
| `[4] Repair` | Reinstalls the published release. |

Unattended use: `--yes`, `--check`, `--rollback`, `--repair`.

## Automatic start-up (as SalesIntel and OperationsIntel)

`hrintel_app\packaging\Install Auto-Start.bat` (run by every deployment) registers the task **IntelliBI HRIntel Server**:
runs as SYSTEM at boot (+30 s, nobody has to sign in), at logon and every 5 minutes; its watchdog (`server_watchdog.ps1`) restarts HRIntel if it stops or hangs.
It also opens the firewall for port 8620 and keeps the PC awake, like the other two. Ports: SalesIntel 8600, OperationsIntel 8610, HRIntel 8620.
`Uninstall Auto-Start.bat` removes it. Logs: `logs\hrintel_watchdog.log`, `logs\hrintel_server.log`.

## Kept on every deployment

`data\` (the HRIntel database), `output\`, `credentials\`, `config\config.local.yaml` and everything else git does not track.
Hand-edited program files are listed and saved in the backup (`local_changes.diff`, `local_edits\`), then replaced; an interactive run asks first, an unattended run refuses.

## Never sent to GitHub

`output\`, `data\`, `credentials\`, `temp\`, `logs\`, `config\config.local.yaml` and any spreadsheet, CSV, PDF, database or key file. Employee files with salaries go to the Office PC by USB.

## Differences from SalesIntel

- Releases go through GitHub, not a Drive release folder; HRIntel has no packaged server program to build.
- The tools are `.bat` + PowerShell, not built `.exe` files, so there is nothing to build on the Dell.

## Files

- `HRIntel_Deploy_Dell.bat` -> `hrintel_dell.ps1`: the Dell.
- `HRIntel_Deploy_OfficePC.bat` -> `hrintel_office.ps1` (taken from the release itself): the Office PC.
- `hrintel_common.ps1`: steps, banners, log, the private-file rule.
- `hrintel_install.ps1`: the first installation by hand (see `docs\hrintel_app\run.md`).

## https://hr.intellibi.internal (as OperationsIntel's https://ops.intellibi.internal)

HRIntel serves HTTPS itself with a certificate from the same IntelliBI Internal Root CA as SalesIntel and OperationsIntel,
and gets its own office address on the Office PC (default 192.168.1.204; SalesIntel is the PC's own address, OperationsIntel 192.168.1.203).

1. Dell: `python hrintel_app\tls_tool.py make-cert --host hr.intellibi.internal --ca-dir C:\Users\vaibh\Documents\IntelliBI_PKI --out output\office_pc\certs`
   (done 22-Dec-2026, valid 2 years). They go to the Office PC like SalesIntel's: as `HRIntel_cert_<date>.zip` in the private Google Drive folder **HRIntel Releases** (only the owner has access; never GitHub). On the Office PC: `.venv\Scripts\python.exe hrintel_app\tls_tool.py fetch-cert --file-id <id> --sha256 <hash>` downloads it with the HR Google service account (or takes the newest one from Downloads), checks it and writes only the three files into `certs\`.
2. Office PC: `hrintel_app\packaging\Setup Internal URL (Server).bat` (administrator). It switches HRIntel's HTTPS on, adds the address,
   forwards 443/80 of it, opens the firewall for the office network only, adds the hosts line and checks that SalesIntel and OperationsIntel still answer.
   Anything failing is undone automatically. Undo by hand: `setup_internal_url.ps1 -Remove`.
3. Every staff PC: `Setup HRIntel PC (Internal URL).bat` with `setup_hr_pc.ps1` and `intellibi_root_ca.crt` beside it (administrator):
   trusts the root (already trusted where SalesIntel/OperationsIntel HTTPS is set up), adds the hosts line, desktop shortcut "IntelliBI HRIntel".
4. Router: keep 192.168.1.204 out of the DHCP range, like .202 and .203.

On the Office PC itself `http://localhost:8620` keeps working. HRIntel's e-mails and letters contain no links, so nothing else changes.
