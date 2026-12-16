# =============================================================================
#  IntelliBI HR Automation - one-time setup  (started by "Setup HR Automation.bat")
#  Safe to run again: every step checks first and skips what is already done.
# =============================================================================
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
New-Item -ItemType Directory -Force -Path "$Root\logs", "$Root\cache", "$Root\credentials" | Out-Null
Start-Transcript -Path "$Root\logs\setup_$(Get-Date -Format yyyyMMdd_HHmmss).log" | Out-Null

$DriveUrl = "https://drive.google.com/drive/folders/1gtCQH55bcfSO6PZT0Qshnte1X4np76rO"
function Step($n, $text) { Write-Host ""; Write-Host "[$n/7] $text" -ForegroundColor Cyan }
function Ok($text)   { Write-Host "      OK  $text" -ForegroundColor Green }
function Warn($text) { Write-Host "      !!  $text" -ForegroundColor Yellow }
function Fail($text) {
    Write-Host ""; Write-Host "SETUP STOPPED: $text" -ForegroundColor Red
    Write-Host "Send a screenshot of this window (or the newest file in logs\setup_*.log) to Claude."
    Stop-Transcript | Out-Null; Read-Host "Press Enter to close"; exit 1
}

# ---------------------------------------------------------------- 1. Python
Step 1 "Python"
$pyExe = $null; $pyArgs = @()
foreach ($c in @(@{exe = "py"; args = @("-3")}, @{exe = "python"; args = @()})) {
    try {
        $v = & $c.exe @($c.args + @("-c", "import sys;print('%d.%d'%sys.version_info[:2])")) 2>$null
        if ($LASTEXITCODE -eq 0 -and [version]("$v".Trim()) -ge [version]"3.10") { $pyExe = $c.exe; $pyArgs = $c.args; break }
    } catch {}
}
if (-not $pyExe) {
    Warn "Python 3.10+ not found - installing Python 3.12 with winget"
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
    $pyExe = "py"; $pyArgs = @("-3")
}
Ok "Python $(& $pyExe @($pyArgs + @('--version')))"

# ---------------------------------------------------------------- 2. venv + packages
Step 2 "Python packages (.venv)"
$vpy = "$Root\.venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) { & $pyExe @($pyArgs + @("-m", "venv", "$Root\.venv")); if ($LASTEXITCODE) { Fail "could not create .venv" } }
& $vpy -m pip install --upgrade pip --quiet --disable-pip-version-check
& $vpy -m pip install -r "$Root\requirements.txt" --quiet --disable-pip-version-check
if ($LASTEXITCODE) { Fail "pip install failed (internet connection?)" }
$drivers = & $vpy -c "import pyodbc;print(', '.join(d for d in pyodbc.drivers() if 'SQL' in d))"
if (-not $drivers) { Fail "no SQL Server ODBC driver on this PC" }
Ok "packages installed; SQL Server drivers: $drivers"

# ---------------------------------------------------------------- 3. SQL Server login
Step 3 "SQL Server login (sa)"
$cred = "$Root\credentials\sql_server.json"
if (Test-Path $cred) {
    & $vpy scripts\setup_helper.py sql-test
    if ($LASTEXITCODE) { Warn "the saved login no longer works - enter it again"; Remove-Item $cred }
}
$tries = 0
while (-not (Test-Path $cred)) {
    $tries++; if ($tries -gt 3) { Fail "could not log in to SQL Server with sa after 3 tries" }
    $sec = Read-Host "      Type the SQL Server 'sa' password (hidden) and press Enter" -AsSecureString
    $env:HR_SQL_USERNAME = "sa"
    $env:HR_SQL_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    & $vpy scripts\setup_helper.py sql-test
    if ($LASTEXITCODE -eq 0) { & $vpy scripts\setup_helper.py save-sql-login | Out-Null }
    else { Warn "login failed - try again" }
    Remove-Item Env:\HR_SQL_PASSWORD -ErrorAction SilentlyContinue
}
Ok "SQL Server login saved locally (credentials\sql_server.json, never uploaded)"

# ---------------------------------------------------------------- 4. which database
Step 4 "Attendance database"
$current = (& $vpy scripts\setup_helper.py current-db | Out-String).Trim()
if ($current) { Ok "already set: $current" }
else {
    $dbs = @(Get-Content "$Root\cache\sql_databases.json" -Raw | ConvertFrom-Json)
    if ($dbs.Count -eq 0) { Fail "SQL Server has no user databases" }
    if ($dbs.Count -eq 1) { $pick = $dbs[0] }
    else {
        for ($i = 0; $i -lt $dbs.Count; $i++) { Write-Host "      [$($i+1)] $($dbs[$i])" }
        do { $n = Read-Host "      Which number is the ATTENDANCE database" } until ($n -match '^\d+$' -and [int]$n -ge 1 -and [int]$n -le $dbs.Count)
        $pick = $dbs[[int]$n - 1]
    }
    & $vpy scripts\setup_helper.py choose-db "$pick"
    Ok "database: $pick"
}

# ---------------------------------------------------------------- 5. discovery
Step 5 "Reading the attendance database (tables, row counts, dates) - read only"
& $vpy hr_data_collection\pySqlDiscover.py
if ($LASTEXITCODE) { Fail "discovery failed" }
Ok "written to output\exports\ (Claude reads it from there)"

# ---------------------------------------------------------------- 6. Google key
Step 6 "Google service account key"
& $vpy scripts\setup_helper.py find-key
if ($LASTEXITCODE) {
    Warn "Copy service_account.json into: $Root\credentials\  then press Enter"
    Read-Host | Out-Null
    & $vpy scripts\setup_helper.py find-key; if ($LASTEXITCODE) { Fail "credentials\service_account.json is missing" }
}
Ok "key in credentials\service_account.json"

# ---------------------------------------------------------------- 7. Google Drive access
Step 7 "Google Drive folder access"
for ($round = 1; $round -le 3; $round++) {
    $out = & $vpy scripts\setup_helper.py google-check
    $out | ForEach-Object { Write-Host "      $_" }
    if ($LASTEXITCODE -eq 0) { break }
    if ($LASTEXITCODE -eq 2) { Fail "Google Drive: the folder is shared, but files cannot be created there (details above)" }
    $email = (Get-Content "$Root\cache\service_account_email.txt" -Raw).Trim()
    Set-Clipboard -Value $email
    Write-Host ""
    Write-Host "      ONE MANUAL STEP: share the HR Drive folder with the robot account." -ForegroundColor Yellow
    Write-Host "      The folder is opening in your browser and the address below is already copied:"
    Write-Host "          $email" -ForegroundColor White
    Write-Host "      In Drive: click the folder name at the top > Share > paste (Ctrl+V) > Editor > untick Notify > Send"
    Start-Process $DriveUrl
    Read-Host "      Press Enter when done" | Out-Null
    if ($round -eq 3) { Fail "Google Drive still refuses access" }
}
Ok "Google Drive ready"

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host " SETUP COMPLETE" -ForegroundColor Green
Write-Host " Tell Claude 'setup done'. Claude reads the discovery result, picks the"
Write-Host " attendance tables, and then you double-click 'Run Attendance Load.bat'."
Write-Host "==================================================================" -ForegroundColor Green
Stop-Transcript | Out-Null
Read-Host "Press Enter to close"
