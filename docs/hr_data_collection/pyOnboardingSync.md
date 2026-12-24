# pyOnboardingSync: Employee Onboarding Form responses into HRIntel

One script keeps HRIntel's Employee Master in step with the onboarding response sheet, so nobody edits
`HRIntel Employee Import.xlsx` by hand.

## When it runs

- After every scheduled attendance load on the Office PC (`Run Attendance Load.bat` with `--mode auto`), so 10 times a day.
- By hand at any time:

```powershell
.venv\Scripts\python.exe hr_data_collection\pyOnboardingSync.py           # review only: rebuilds the import file and the report
.venv\Scripts\python.exe hr_data_collection\pyOnboardingSync.py --apply   # also writes into HRIntel
```

## What it does

1. Reads the sheet "IntelliBI - Onboarding Responses" (`onboarding.sheet_id`) with the same Google service account as the
   attendance load. It only reads; it never writes to the sheet.
2. Cleans every response: spaces trimmed, names as "Firstname Lastname" in initcap (middle names dropped), designations in
   title case (SEO, HR kept upper case), dates from M/D/YYYY, mobile numbers as 10 digits, e-mails in lower case,
   "Na", "-" and similar read as empty, "Internship" as Intern, IFSC checked.
3. Matches each person to an employee already known (the owner-confirmed prepared rows, then HRIntel itself) by e-mail,
   mobile number, Biometric ID or the same first and last name. A person who only shares one name is a **doubtful
   match**: listed, never merged.
4. For a known person it fills **only empty fields**. A value already there (Biometric ID, salary, PF, department,
   designation, joining date, anything HR edited) is kept, and the difference is listed in the report.
5. A person not known yet is **not added until confirmed**:

```powershell
.venv\Scripts\python.exe hr_data_collection\pyOnboardingSync.py --confirm "Full Name"
```

   and needs a Department in the sheet. People marked inactive are never added:

```powershell
.venv\Scripts\python.exe hr_data_collection\pyOnboardingSync.py --inactive "Full Name"
```

   (or "Is Active Employee (Y/N)" = N in the sheet). Both lists are kept in `config/config.local.yaml`, not in git.
6. Bank name, account number and IFSC go into HRIntel's protected (encrypted) fields only.

## Check what HRIntel has

```powershell
.venv\Scripts\python.exe hr_data_collection\pyOnboardingSync.py --check
```

Lists every active employee with how many fields are filled and which are missing (field names only, never values).
Every `--apply` run does the same; it is also the **Check** sheet of the report.

## Output (git-ignored)

- `output/real_data/HRIntel Employee Import.xlsx`: rebuilt on every run, with a **Review** sheet.
- `output/onboarding/Onboarding sync report.xlsx`: the same plus what was filled, created or skipped in HRIntel.
- `output/onboarding/prepared_base.xlsx`: the owner-confirmed rows, copied once from the prepared import file
  (`output/real_data`, or the newest `HRIntel Employee Import*.xlsx` in `Downloads`, also a complete one this script made); a newer prepared file replaces it.

## Left out on purpose

Addresses, gender, Aadhaar, PAN and other document links, education, experience and previous employers, the offered CTC
text, UPI ID and the sheet's own EMP0xx numbers. HRIntel has no protected place for them; the sheet keeps them.

## In HRIntel

- Quick Links has **Employee Onboarding Form** (https://forms.gle/iCgkeh5BNdpS4fx87).
- Onboarding > New Joiners > a joiner's checklist shows **Copy Form Link** and **Send via WhatsApp** once the offer is accepted.
