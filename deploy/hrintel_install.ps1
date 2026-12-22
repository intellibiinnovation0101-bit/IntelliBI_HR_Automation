# HRIntel on the office PC: latest code, packages, settings for the office network, start at sign-in.
# Started by deploy\HRIntel_Deploy_OfficePC.bat. Run again for every update; data, settings and credentials are kept.
param([string]$Branch = "claude/project-thread-hnaerm")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$Root = Get-Location
function Step($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }

Step "1/6 Latest code ($Branch)"
if (-not (Test-Path .git)) { throw "This folder is not the HR Automation repository. Run Setup HR Automation.bat first." }
git fetch -q origin $Branch
if ($LASTEXITCODE) { throw "Could not reach GitHub. Check the internet and the GitHub login." }
git checkout -q -B $Branch "origin/$Branch"
if ($LASTEXITCODE) { throw "Local changes block the update. Ask Claude to look at 'git status'." }

Step "2/6 Python packages"
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { python -m venv .venv; if ($LASTEXITCODE) { throw "Python 3.10 or later is needed." } }
& $py -m pip install -q -r requirements.txt
if ($LASTEXITCODE) { throw "The packages could not be installed." }

Step "3/6 Settings for the office network (config\config.local.yaml)"
& $py -c @"
import sys; sys.path[:0] = ['common']
import config_loader as c
h = c.get('hrintel', {}) or {}
if h.get('host') in (None, '127.0.0.1'): c.save_local('hrintel.host', '0.0.0.0')
if h.get('attendance_source') in (None, 'none'): c.save_local('hrintel.attendance_source', 'drive')
c.save_local('hrintel.email_mode', h.get('email_mode') or 'log')
h = c.get('hrintel', {})
print('      host', h['host'], '| port', h.get('port', 8620), '| attendance', h['attendance_source'], '| e-mail', h['email_mode'])
"@
if (-not (Test-Path credentials\service_account.json)) { Write-Host "      !! credentials\service_account.json is missing: attendance cannot be read from Drive." -ForegroundColor Yellow }

Step "4/6 Automatic tests"
& $py -m pytest -q -p no:cacheprovider tests 2>&1 | Select-Object -Last 1

Step "5/6 Start HRIntel when this user signs in"
$bat = Join-Path $Root "Start HRIntel.bat"
try {
    $act = New-ScheduledTaskAction -Execute "cmd.exe" -Argument ('/c start "HRIntel" /min "' + $bat + '" --no-browser') -WorkingDirectory $Root
    $trg = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0
    Register-ScheduledTask -TaskName "IntelliBI HRIntel" -Action $act -Trigger $trg -Settings $set -Force | Out-Null
    Write-Host "      Task 'IntelliBI HRIntel' created."
} catch { Write-Host "      !! The sign-in task could not be created ($($_.Exception.Message)); start HRIntel with Start HRIntel.bat." -ForegroundColor Yellow }

Step "6/6 Other PCs in the office"
$port = (& $py -c "import sys; sys.path[:0]=['common']; import config_loader as c; print((c.get('hrintel',{}) or {}).get('port',8620))").Trim()
$ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1).IPAddress
Write-Host "      Other PCs open http://${ip}:$port . Allow the port once, in PowerShell started as administrator:"
Write-Host "      New-NetFirewallRule -DisplayName 'HRIntel' -Direction Inbound -Protocol TCP -LocalPort $port -Profile Private -Action Allow"
Write-Host ""
Write-Host "DEPLOYED. Start HRIntel.bat (in the HR Automation folder) opens it now. The first login is created on this PC." -ForegroundColor Green
