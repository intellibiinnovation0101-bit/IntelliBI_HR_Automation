# ===========================================================================
#  IntelliBI HRIntel Server - AUTOMATIC START-UP INSTALLER
#  The same method as SalesIntel and OperationsIntel (task, triggers, watchdog,
#  firewall, power settings). Run via "Install Auto-Start.bat" (it asks for
#  administrator permission), or by the Office PC deployment.
#  Uses only built-in Windows features (Task Scheduler, PowerShell, netsh,
#  powercfg) - nothing to download.
#
#  After this runs ONCE, the server:
#    * starts by itself every time the PC boots - nobody has to log in,
#      double-click anything, or keep a window open,
#    * is restarted automatically if it crashes or hangs (see server_watchdog.ps1),
#    * is reachable through the firewall on its port,
#    * and the PC will not sleep / hibernate / "fast start-up" itself offline.
#  The URL, port, login and data behaviour of the server are unchanged.
# ===========================================================================
$ErrorActionPreference = 'Stop'
$Here     = $PSScriptRoot
$Root     = Split-Path (Split-Path $Here -Parent) -Parent       # the HR Automation folder
$Py       = Join-Path $Root '.venv\Scripts\python.exe'
$Watchdog = Join-Path $Here 'server_watchdog.ps1'
$TaskName = 'IntelliBI HRIntel Server'

function Get-Port {
    # hrintel.port from config\config.yaml / config\config.local.yaml (8620; SalesIntel 8600, OperationsIntel 8610)
    $port = 8620
    try {
        $v = & $Py -c "import sys; sys.path[:0]=[r'$Root\common']; import config_loader as c; print((c.get('hrintel',{}) or {}).get('port',8620))" 2>$null
        if ($LASTEXITCODE -eq 0 -and "$v".Trim() -match '^\d+$') { $port = [int]"$v".Trim() }
    } catch {}
    return $port
}

Write-Host ''
Write-Host '=== IntelliBI HRIntel Server - automatic start-up setup ==='
Write-Host "    Folder: $Root"
if (-not (Test-Path $Py))       { throw "$Py was not found. Install HRIntel first (deploy\hrintel_install.ps1)." }
if (-not (Test-Path $Watchdog)) { throw "server_watchdog.ps1 was not found in this folder." }
$Port     = Get-Port
$RuleName = "IntelliBI HRIntel $Port"

# --- 1) Firewall -------------------------------------------------------------
Write-Host "[1/6] Firewall: allow incoming TCP $Port (all network profiles) ..."
netsh advfirewall firewall delete rule name="$RuleName" | Out-Null
netsh advfirewall firewall add rule name="$RuleName" dir=in action=allow protocol=TCP localport=$Port profile=any | Out-Null

# --- 2) Power: the PC must stay awake while it is on -------------------------
Write-Host '[2/6] Power: never sleep or hibernate; Fast Start-up off; network adapter power-saving off ...'
powercfg /change standby-timeout-ac 0   | Out-Null
powercfg /change standby-timeout-dc 0   | Out-Null
powercfg /change hibernate-timeout-ac 0 | Out-Null
powercfg /change hibernate-timeout-dc 0 | Out-Null
powercfg /hibernate off                 | Out-Null
# Fast Start-up makes "Shut down" a hibernate; boot-time tasks may then not run. Off:
New-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' `
    -Name HiberbootEnabled -PropertyType DWord -Value 0 -Force | Out-Null
# Stop Windows switching the network card off to save power (best effort):
try {
    Get-NetAdapter -Physical -ErrorAction Stop | Where-Object Status -eq 'Up' | ForEach-Object {
        Disable-NetAdapterPowerManagement -Name $_.Name -NoRestart -ErrorAction SilentlyContinue
    }
} catch {}

# --- 3) Port conflict check ---------------------------------------------------
Write-Host "[3/6] Checking nothing else is using port $Port ..."
$conflict = $false
foreach ($c in (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)) {
    $pr = Get-CimInstance Win32_Process -Filter "ProcessId = $($c.OwningProcess)" -ErrorAction SilentlyContinue
    if ($pr -and "$($pr.CommandLine)" -notmatch 'hrintel_app') {
        $conflict = $true
        Write-Warning "Port $Port is already used by '$($pr.Name)' (PID $($pr.ProcessId)). HRIntel cannot start until that program is stopped, or change 'hrintel: port:' in config\config.local.yaml and re-run this installer."
    }
}
if (-not $conflict) { Write-Host "      OK - port $Port is available." }

# --- 4) Start-up task (runs as SYSTEM: no login, no password, no window) ------
Write-Host "[4/6] Registering start-up task '$TaskName' ..."
$action    = New-ScheduledTaskAction -Execute 'powershell.exe' `
                -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Watchdog`"" `
                -WorkingDirectory $Here
# Same proven trigger set as the IntelliBI Lead Alert service on this PC:
#   * at boot (+30 s so the network stack is up)   -> starts before anyone logs in
#   * at any logon                                  -> belt-and-suspenders
#   * every 5 minutes, forever                      -> if the whole task ever dies,
#     the next tick restarts it (IgnoreNew below means it does NOTHING while the
#     server is already running, so there is never a second copy).
$tBoot  = New-ScheduledTaskTrigger -AtStartup
$tBoot.Delay = 'PT30S'
$tLogon = New-ScheduledTaskTrigger -AtLogOn
$tWatch = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(2)) `
            -RepetitionInterval (New-TimeSpan -Minutes 5) `
            -RepetitionDuration (New-TimeSpan -Days 3650)
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings  = New-ScheduledTaskSettingsSet `
                -ExecutionTimeLimit ([TimeSpan]::Zero) `
                -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
                -MultipleInstances IgnoreNew -StartWhenAvailable `
                -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                -Hidden -Priority 4
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
# the older per-user sign-in task of HRIntel is replaced by this one
Unregister-ScheduledTask -TaskName 'IntelliBI HRIntel' -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($tBoot, $tLogon, $tWatch) `
    -Principal $principal -Settings $settings `
    -Description 'Keeps the IntelliBI HRIntel web server running: starts at boot without login and restarts it if it crashes or hangs.' | Out-Null

# read back the settings that matter and confirm them
$t   = Get-ScheduledTask -TaskName $TaskName
$etl = $t.Settings.ExecutionTimeLimit
Write-Host "      registered. Runs as: $($t.Principal.UserId)   Triggers: at boot (+30 s), at logon, every 5 min   Time limit: $etl"
if ($etl -ne 'PT0S') {
    Write-Warning "Time limit is '$etl' (expected PT0S = none). Windows would stop the server after that. Fix: Task Scheduler > '$TaskName' > Settings > untick 'Stop the task if it runs longer than'."
} else {
    Write-Host '      OK - no time limit (Windows will never stop it on its own).'
}

# --- 5) Start it now (no reboot needed) ---------------------------------------
Write-Host '[5/6] Starting the server now ...'
Start-ScheduledTask -TaskName $TaskName
$up = $false; $body = ''
for ($i = 0; $i -lt 24; $i++) {                                    # up to 2 minutes
    Start-Sleep -Seconds 5
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/healthz" -UseBasicParsing -TimeoutSec 5
        if ($r.StatusCode -eq 200) { $up = $true; $body = $r.Content; break }
    } catch {}
}
if ($up) { Write-Host "      OK - server is UP:  $body" }
else     { Write-Warning 'Server not answering after 2 minutes. Look at logs\hrintel_watchdog.log and logs\hrintel.log in the HR Automation folder.' }

# --- 6) The address HR and employees use ----------------------------------
Write-Host '[6/6] HRIntel URL'
$hn  = $env:COMPUTERNAME
$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
       Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
       Select-Object -ExpandProperty IPAddress
Write-Host "      By PC name (recommended - keeps working if the IP changes):  http://$hn`:$Port/"
foreach ($ip in $ips) { Write-Host "      By IP address:                                               http://$ip`:$Port/" }
$lines = @(
    'IntelliBI HRIntel server address',
    '',
    "Recommended (stable):  http://$hn`:$Port/",
    ''
) + ($ips | ForEach-Object { "By IP address:         http://$_`:$Port/" }) + @(
    '',
    "Generated $(Get-Date).",
    'Give users the PC-name URL. If another PC cannot open it by name, use',
    'the IP URL and ask IT to give this PC a DHCP reservation / static IP so it never changes.'
)
$lines | Set-Content -Path (Join-Path $Root 'HRINTEL ADDRESS.txt')

Write-Host ''
Write-Host 'DONE.  The server now starts by itself every time this PC boots - no login, no window.'
Write-Host '       It is restarted automatically if it ever crashes or stops responding.'
Write-Host '       Saved the URLs to  HRINTEL ADDRESS.txt  in the HR Automation folder.'
Write-Host "       Check any time:  Get-ScheduledTask '$TaskName'  and  http://localhost:$Port/healthz"
