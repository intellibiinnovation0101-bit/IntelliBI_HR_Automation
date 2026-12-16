# credentials/  (git-ignored — never commit anything but this README and *.example files)

| File | Needed for | How to create |
|---|---|---|
| `service_account.json` | Google Drive / Sheets | The Google service-account key (the same one Operations uses is fine). Share the HR Drive folder with its `client_email` as Editor, or set `google_drive.impersonate`. |
| `sql_server.json` | SQL Server login (`sql_server.auth: sql`) | Copy `sql_server.example.json` and fill in the login. Prefer a dedicated **read-only** login over `sa` (see docs/hr_data_collection/pyAttendanceSqlLoad.md). Not needed with `auth: windows`. |

Instead of `sql_server.json` you can set the environment variables `HR_SQL_USERNAME` and `HR_SQL_PASSWORD`.
