# HRIntel on the Office PC: deploy the newest published release, check only, roll back, or repair.
# Started by HRIntel_Deploy_OfficePC.bat, which takes this file from the release itself, so the steps travel with every release.
# Same menu, steps and banners as SalesIntel_Deploy_OfficePC. data\ (the HRIntel database) is never changed.
param([string]$Root, [string]$Branch = "claude/project-thread-hnaerm", [ValidateSet("", "deploy", "check", "rollback", "repair")][string]$Mode = "",
      [switch]$Yes, [string]$BackupRoot = "C:\IntelliBI_Backups\HRIntel", [int]$Keep = 10)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "hrintel_common.ps1")
if (-not $Root) { $Root = Split-Path $PSScriptRoot -Parent }
$Root = (Resolve-Path $Root).Path
Set-Location $Root
$interactive = -not $Yes

if (-not $Mode) {
    if ($interactive) {
        Write-Host ""; Write-Host "  IntelliBI HRIntel - Office PC deployment" -ForegroundColor Cyan; Write-Host "  Folder: $Root"; Write-Host ""
        Write-Host "   [1] Deploy the latest published release   (Enter)"
        Write-Host "   [2] Check only - show the plan, change nothing"
        Write-Host "   [3] Roll back to the previous version"
        Write-Host "   [4] Repair - reinstall the published release"
        Write-Host "   [Q] Quit"
        $Mode = @{ "1" = "deploy"; "2" = "check"; "3" = "rollback"; "4" = "repair" }[(Ask "`n  Choose" "1").ToLower()]
        if (-not $Mode) { exit 0 }
    } else { $Mode = "deploy" }
}
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
Start-Ui "HRIntel deployment - Office PC ($Mode)" $(switch ($Mode) { "check" { 3 } "rollback" { 6 } default { 9 } }) (Join-Path $BackupRoot "logs\officepc_${stamp}_$Mode.log")

$py = Join-Path $Root ".venv\Scripts\python.exe"
$startBat = Join-Path $Root "Start HRIntel.bat"

function Get-Cfg([string]$key, $default) {
    if (-not (Test-Path $py)) { return $default }
    $v = & $py -c "import sys; sys.path[:0]=['common']; import config_loader as c; v=(c.get('hrintel',{}) or {}).get('$key'); print('' if v is None else v)" 2>$null
    if ($LASTEXITCODE -or -not "$v") { return $default } else { return "$v".Trim() }
}
function Get-Health([int]$port) {
    try { return Invoke-RestMethod -Uri "http://127.0.0.1:$port/healthz" -TimeoutSec 3 } catch { return $null }
}
function Get-ReleaseOf([string]$rev) {
    $ErrorActionPreference = "Continue"
    $j = & git show "${rev}:deploy/release.json" 2>$null
    if ($LASTEXITCODE -or -not $j) { return "dev" }
    try { return "$((($j -join "`n") | ConvertFrom-Json).version)" } catch { return "dev" }
}
$TaskName = "IntelliBI HRIntel Server"          # automatic start-up, the same as SalesIntel and OperationsIntel
function Get-HRTask { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }
function Stop-HRIntel([int]$port) {
    foreach ($c in @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $($c.OwningProcess)" -ErrorAction SilentlyContinue
        if (-not $proc -or "$($proc.CommandLine)" -notmatch 'hrintel_app') { throw "Port $port is used by another program (process $($c.OwningProcess)), not HRIntel. Nothing was stopped." }
    }
    if (Get-HRTask) {
        # pause automatic start-up so its watchdog cannot bring HRIntel back during the update
        Disable-ScheduledTask -TaskName $TaskName | Out-Null
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" | Where-Object { "$($_.CommandLine)" -like '*hrintel_app*server_watchdog.ps1*' } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Ok "automatic start-up paused"
    }
    $procs = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { "$($_.CommandLine)" -like '*hrintel_app*run.py*' -and "$($_.CommandLine)" -notlike '*--demo*' })
    foreach ($pr in $procs) {
        $parent = Get-CimInstance Win32_Process -Filter "ProcessId = $($pr.ParentProcessId)" -ErrorAction SilentlyContinue
        Stop-Process -Id $pr.ProcessId -Force -ErrorAction SilentlyContinue
        if ($parent -and "$($parent.CommandLine)" -match 'Start HRIntel\.bat') { Stop-Process -Id $parent.ProcessId -Force -ErrorAction SilentlyContinue }
    }
    if ($procs.Count) { Ok "HRIntel stopped" } else { Info "HRIntel was not running" }
    for ($i = 0; $i -lt 20 -and (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue); $i++) { Start-Sleep -Milliseconds 500 }
}
function Start-HRIntel([int]$port) {
    if ((Get-HRTask) -and (Test-Path (Join-Path $Root "hrintel_app\packaging\server_watchdog.ps1"))) {
        Enable-ScheduledTask -TaskName $TaskName | Out-Null
        Start-ScheduledTask -TaskName $TaskName
        Ok "automatic start-up on again (task '$TaskName')"
    } elseif (-not (Get-Health $port)) {
        Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "`"`"$startBat`" --no-browser`"" -WorkingDirectory $Root -WindowStyle Minimized | Out-Null
    }
    for ($i = 0; $i -lt 60; $i++) { $h = Get-Health $port; if ($h) { return $h }; Start-Sleep -Seconds 2 }
    throw "HRIntel did not answer on port $port within 2 minutes (see logs\hrintel_watchdog.log and logs\hrintel.log)."
}
function Install-Packages {
    if (-not (Test-Path $py)) {
        $ErrorActionPreference = "Continue"; & python -m venv .venv 2>&1 | Out-Null; $ErrorActionPreference = "Stop"
        if (-not (Test-Path $py)) { throw "Python 3.10 or later is needed (python.org), then run this again." }
    }
    $ErrorActionPreference = "Continue"
    $o = & $py -m pip install -q --disable-pip-version-check -r requirements.txt 2>&1 | ForEach-Object { "$_" }
    $rc = $LASTEXITCODE; $ErrorActionPreference = "Stop"
    if ($o) { Add-Content $script:LogFile ($o | ForEach-Object { "           pip: $_" }) -Encoding UTF8 }
    if ($rc) { throw "The Python packages could not be installed (internet?)." }
    Ok "Python packages"
}
function Set-OfficeSettings {
    $o = & $py -c @"
import sys; sys.path[:0] = ['common']
import config_loader as c
h = c.get('hrintel', {}) or {}
if h.get('host') in (None, '127.0.0.1'): c.save_local('hrintel.host', '0.0.0.0')
if h.get('attendance_source') in (None, 'none'): c.save_local('hrintel.attendance_source', 'drive')
c.save_local('hrintel.email_mode', h.get('email_mode') or 'log')
h = c.get('hrintel', {})
print('host', h['host'], '| port', h.get('port', 8620), '| attendance', h['attendance_source'], '| e-mail', h['email_mode'])
"@
    if ($LASTEXITCODE) { throw "config\config.local.yaml could not be written." }
    Ok "$o"
    if (-not (Test-Path (Join-Path $Root "credentials\service_account.json"))) { Warn "credentials\service_account.json is missing: attendance cannot be read from Drive." }
    $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $admin) { Warn "not an administrator window: automatic start-up was not set up (run hrintel_app\packaging\Install Auto-Start.bat)"; return }
    $ErrorActionPreference = "Continue"
    $o = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root "hrintel_app\packaging\install_autostart.ps1") 2>&1 | ForEach-Object { "$_" }
    $rc = $LASTEXITCODE; $ErrorActionPreference = "Stop"
    Add-Content $script:LogFile ($o | ForEach-Object { "           autostart: $_" }) -Encoding UTF8
    if ($rc) { throw "Automatic start-up could not be set up: $(($o | Select-Object -Last 2) -join ' ')" }
    Ok "automatic start-up: task '$TaskName' (at boot without login, at logon, every 5 min; watchdog restarts HRIntel), firewall, power settings"
}
function Test-Deployed([int]$port, [string]$want, [string]$dbFile, [long]$dbSize) {
    $h = Get-Health $port
    if (-not $h -or $h.app -ne "HRIntel" -or $h.demo) { throw "HRIntel does not answer on http://localhost:$port" }
    Ok "HRIntel answers on http://localhost:$port"
    if ($want -and "$($h.version)" -ne $want) { throw "HRIntel reports version $($h.version), expected $want." }
    Ok "version $($h.version)"
    try { $null = Invoke-WebRequest -Uri "http://127.0.0.1:$port/" -UseBasicParsing -TimeoutSec 5; Ok "start page opens" } catch { throw "The start page does not open: $($_.Exception.Message)" }
    if ($dbFile -and $dbSize -gt 0) {
        if (-not (Test-Path $dbFile) -or (Get-Item $dbFile).Length -lt $dbSize) { throw "The HRIntel database is missing or smaller than before." }
        Ok "database kept ($([int]((Get-Item $dbFile).Length / 1KB)) KB)"
    }
}
function Write-History([string]$result, [string]$from, [string]$to, [string]$backup) {
    $csv = Join-Path $BackupRoot "deployments.csv"
    if (-not (Test-Path $csv)) { Add-Content $csv "when,mode,result,from,to,backup,user" -Encoding UTF8 }
    Add-Content $csv ("{0},{1},{2},{3},{4},{5},{6}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $Mode, $result, $from, $to, $backup, $env:USERNAME) -Encoding UTF8
}
function Restore-Previous($info, [int]$port) {
    Info "rolling back to $($info.old_version) ($($info.old_commit))"
    Stop-HRIntel $port
    if ($info.old_commit) { Invoke-Git checkout -q -f -B $Branch $info.old_commit | Out-Null; Ok "code back at $($info.old_commit)" }
    $cfgCopy = Join-Path $info.dir "config.local.yaml"
    if (Test-Path $cfgCopy) { Copy-Item $cfgCopy (Join-Path $Root "config\config.local.yaml") -Force; Ok "settings back" }
    Install-Packages
    $null = Start-HRIntel $port
    Test-Deployed $port "" "" 0
}

$port = [int](Get-Cfg "port" 8620)
$dbFile = if (Get-Cfg "database_url" "") { "" } else { Join-Path $Root "data\hrintel.db" }
$oldCommit = ""; $oldVersion = "none"; $backupDir = ""; $changed = $false; $stopped = $false
try {
    Step "Pre-checks"
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if ($Mode -ne "check" -and -not $isAdmin) { throw "Run this as administrator (HRIntel starts automatically as a Windows task, like SalesIntel)." }
    if ($isAdmin) { Ok "administrator" }
    if (Get-HRTask) { Ok "automatic start-up task '$TaskName' is installed" } else { Info "automatic start-up is not installed yet (this deployment sets it up)" }
    $ErrorActionPreference = "Continue"; $head = & git rev-parse -q --verify HEAD 2>$null; $ErrorActionPreference = "Stop"
    if ($head) { $oldCommit = "$head".Substring(0, 7); $oldVersion = Get-ReleaseOf "HEAD"; Ok "installed: HRIntel $oldVersion ($oldCommit)" } else { Info "first installation in $Root" }
    $h = Get-Health $port
    if ($h) { Ok "HRIntel is running on port $port (version $($h.version))" } else { Info "HRIntel is not running on port $port" }
    $edits = @()
    if ($head) { Invoke-Git update-index -q --refresh 2>$null | Out-Null; $edits = @((& git diff --name-only HEAD) | Where-Object { $_ }) }
    if ($edits.Count) { Warn "$($edits.Count) program file(s) were edited on this PC:"; $edits | ForEach-Object { Info "   $_" } } else { Ok "no hand-edited program files" }

    if ($Mode -eq "rollback") {
        $last = Get-ChildItem $BackupRoot -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName "info.json") } | Sort-Object Name | Select-Object -Last 1
        if (-not $last) { throw "There is no earlier deployment to roll back to." }
        $info = Get-Content (Join-Path $last.FullName "info.json") -Raw | ConvertFrom-Json
        $info | Add-Member dir $last.FullName -Force
        Step "Roll back to $($info.old_version) (backup $($last.Name))"
        if (-not $info.old_commit) { throw "That deployment was the first installation; there is no earlier version." }
        if ($interactive -and -not (Confirm-YN "      Roll back from $oldVersion to $($info.old_version)? HRIntel will be down for about a minute.")) { Banner warn "NOT ROLLED BACK (your choice)" @("Nothing was changed."); exit 0 }
        if ($edits.Count) {
            $keep = Join-Path $BackupRoot "${stamp}_before_rollback"; New-Item -ItemType Directory -Force $keep | Out-Null
            & git diff HEAD | Set-Content (Join-Path $keep "local_changes.diff") -Encoding UTF8; Ok "hand-edited files saved in $keep"
        }
        Step "Stop HRIntel"; Stop-HRIntel $port
        Step "Code and settings of $($info.old_version)"
        Invoke-Git checkout -q -f -B $Branch $info.old_commit | Out-Null; Ok "code at $($info.old_commit)"
        $cfgCopy = Join-Path $info.dir "config.local.yaml"
        if (Test-Path $cfgCopy) { Copy-Item $cfgCopy (Join-Path $Root "config\config.local.yaml") -Force; Ok "settings of that version" }
        Install-Packages
        Step "Start HRIntel"; $null = Start-HRIntel $port; Ok "started"
        Step "Checks"; Test-Deployed $port $info.old_version $dbFile ($(if ($dbFile -and (Test-Path $dbFile)) { (Get-Item $dbFile).Length } else { 0 }))
        Write-History "ROLLED BACK" $oldVersion $info.old_version $last.FullName
        Banner ok "ROLLED BACK  to HRIntel $($info.old_version)" @("backup $($last.FullName)", "data\ was not changed.")
        exit 0
    }

    Step "Fetch and verify the published release"
    Invoke-Git fetch -q origin $Branch | Out-Null
    $newCommit = "$(Invoke-Git rev-parse --short "origin/$Branch" | Select-Object -Last 1)"
    $newVersion = Get-ReleaseOf "origin/$Branch"
    Ok "published: HRIntel $newVersion ($newCommit)"
    if ($oldCommit -eq $newCommit -and $Mode -eq "deploy" -and -not $edits.Count -and $h) {
        Write-History "UP TO DATE" $oldVersion $newVersion ""
        Banner ok "ALREADY UP TO DATE  (HRIntel $oldVersion)" @("Nothing was changed. Use [4] Repair to reinstall."); exit 0
    }

    if ($Mode -eq "check") {
        Step "Plan (nothing changed)"
        Info "from HRIntel $oldVersion ($(if ($oldCommit) { $oldCommit } else { 'not installed' })) to $newVersion ($newCommit)"
        if ($oldCommit) { Invoke-Git log --oneline "$oldCommit..origin/$Branch" | Select-Object -First 15 | ForEach-Object { Info "   $_" } }
        if ($edits.Count) { Info "the $($edits.Count) hand-edited file(s) would be saved in the backup and replaced" }
        Info "backup to $BackupRoot; data\ is kept as it is"
        Banner ok "CHECK ONLY - READY TO DEPLOY" @("Run again and choose [1] to deploy."); exit 0
    }

    if ($edits.Count -and -not $interactive) { throw "$($edits.Count) hand-edited program file(s); an unattended run does not replace them. Run it by hand." }
    if ($edits.Count -and $interactive -and -not (Confirm-YN "  $($edits.Count) hand-edited HRIntel file(s) will be replaced (a copy is kept in the backup). Continue?")) { Banner warn "NOT DEPLOYED (your choice)" @("Nothing was changed. Ask Claude to take the hand edits into the code on the Dell first."); exit 0 }
    if ($interactive -and -not (Confirm-YN "`n  Deploy $newVersion now? HRIntel will be down for about a minute.")) { Banner warn "NOT DEPLOYED (your choice)" @("Nothing was changed."); exit 0 }

    Step "Stop HRIntel (downtime starts)"
    $stopped = $true
    Stop-HRIntel $port

    Step "Backup of the current version"
    $backupDir = Join-Path $BackupRoot $stamp; New-Item -ItemType Directory -Force $backupDir | Out-Null
    $dbSize = 0
    if (Test-Path (Join-Path $Root "data")) { Copy-Item (Join-Path $Root "data") (Join-Path $backupDir "data") -Recurse -Force; Ok "data\ copied" }
    if ($dbFile -and (Test-Path $dbFile)) { $dbSize = (Get-Item $dbFile).Length }
    $lc = Join-Path $Root "config\config.local.yaml"
    if (Test-Path $lc) { Copy-Item $lc (Join-Path $backupDir "config.local.yaml"); Ok "settings copied" }
    if ($edits.Count) {
        & git diff HEAD | Set-Content (Join-Path $backupDir "local_changes.diff") -Encoding UTF8
        foreach ($f in $edits) { if (Test-Path $f) { $t = Join-Path $backupDir "local_edits\$f"; New-Item -ItemType Directory -Force (Split-Path $t -Parent) | Out-Null; Copy-Item $f $t } }
        Ok "hand-edited files saved (local_changes.diff, local_edits\)"
    }
    [ordered]@{ old_commit = $oldCommit; old_version = $oldVersion; new_commit = $newCommit; new_version = $newVersion; at = (Get-Date -Format "yyyy-MM-dd HH:mm") } |
        ConvertTo-Json | Set-Content (Join-Path $backupDir "info.json") -Encoding UTF8
    Get-ChildItem $BackupRoot -Directory | Where-Object { $_.Name -match '^\d{8}_\d{6}$' } | Sort-Object Name | Select-Object -SkipLast $Keep | Remove-Item -Recurse -Force
    Ok "backup $backupDir (the last $Keep are kept)"

    $changed = $true
    Step "Update the code to HRIntel $newVersion"
    Invoke-Git checkout -q -f -B $Branch "origin/$Branch" | Out-Null
    Ok "code at $newCommit; data\, output\, credentials\ and settings untouched"

    Step "Python packages"; Install-Packages
    Step "Settings for the office network and automatic start-up"; Set-OfficeSettings
    Step "Start HRIntel"; $null = Start-HRIntel $port; Ok "started"
    Step "Post-deployment checks"; Test-Deployed $port $newVersion $dbFile $dbSize

    Write-History "DEPLOYED" $oldVersion $newVersion $backupDir
    $ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1).IPAddress
    Banner ok "DEPLOYED  HRIntel $newVersion" @("This PC: http://localhost:$port    Other PCs: http://${ip}:$port", "Backup: $backupDir")
    exit 0
} catch {
    $msg = "$($_.Exception.Message)"
    Fail $msg
    if ($changed -and $oldCommit) {
        try {
            Restore-Previous ([pscustomobject]@{ old_commit = $oldCommit; old_version = $oldVersion; dir = $backupDir }) $port
            Write-History "ROLLED BACK" $oldVersion $oldVersion $backupDir
            Banner fail "DEPLOYMENT FAILED - ROLLED BACK" @($msg.Substring(0, [Math]::Min(250, $msg.Length)), "HRIntel $oldVersion is running again. data\ was not changed.")
        } catch {
            Write-History "ROLLBACK INCOMPLETE" $oldVersion "" $backupDir
            Banner fail "DEPLOYMENT FAILED - ROLLBACK INCOMPLETE" @($msg, "Rollback: $($_.Exception.Message)", "Backup: $backupDir. Send a screenshot to Claude.")
        }
    } elseif ($changed) {
        Write-History "FAILED" $oldVersion "" $backupDir
        Banner fail "NOT DEPLOYED" @($msg.Substring(0, [Math]::Min(300, $msg.Length)), "Send a screenshot to Claude.")
    } else {
        if ($stopped -and $oldCommit) { try { $null = Start-HRIntel $port; Info "HRIntel $oldVersion started again" } catch { Warn "HRIntel could not be started again: start it with Start HRIntel.bat" } }
        Write-History "NOT DEPLOYED" $oldVersion "" ""
        Banner fail "NOT DEPLOYED - nothing was changed" @($msg.Substring(0, [Math]::Min(300, $msg.Length)))
    }
    exit 1
}
