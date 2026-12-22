# ===========================================================================
#  IntelliBI HRIntel Server - WATCHDOG (supervisor)
#  The same supervisor as SalesIntel's and OperationsIntel's server_watchdog.ps1.
#  Started automatically at boot by the "IntelliBI HRIntel Server" scheduled
#  task (installed by Install Auto-Start.bat). Runs invisibly as SYSTEM.
#
#  What it does, forever:
#    * starts HRIntel (.venv\Scripts\python.exe hrintel_app\run.py --no-browser),
#      hidden, no window, no keyboard,
#    * if HRIntel EXITS for any reason (crash, no internet yet) -> restarts it in 10 s,
#    * if HRIntel is alive but stops ANSWERING (hang) for ~2 minutes -> stops it and restarts,
#    * never adopts a stray process that is not actually listening on the port,
#    * writes logs\hrintel_watchdog.log (events) and logs\hrintel_server.log (output),
#      rotating them at 5 MB so the disk never fills.
#  Nothing here changes the URL, port, logins or data of HRIntel.
# ===========================================================================
$ErrorActionPreference = 'Continue'
$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root    = Split-Path (Split-Path $Here -Parent) -Parent           # the HR Automation folder
Set-Location $Root
$Py      = Join-Path $Root '.venv\Scripts\python.exe'
$Run     = Join-Path $Root 'hrintel_app\run.py'
$LogDir  = Join-Path $Root 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$WLog    = Join-Path $LogDir 'hrintel_watchdog.log'
$Hist    = Join-Path $LogDir 'hrintel_server.log'
$Out     = Join-Path $LogDir 'hrintel_server.out.log'
$Err     = Join-Path $LogDir 'hrintel_server.err.log'
$EmptyIn = Join-Path $LogDir 'stdin.empty'
if (-not (Test-Path $EmptyIn)) { New-Item -ItemType File -Path $EmptyIn -Force | Out-Null }
$env:INTELLIBI_NO_PAUSE = '1'

function Log([string]$m) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $m" | Add-Content -Path $WLog
}
function Rotate([string]$p) {
    if ((Test-Path $p) -and ((Get-Item $p).Length -gt 5MB)) {
        Move-Item -Force $p ($p -replace '\.log$', '.prev.log')
    }
}
function Get-Port {
    $port = 8620
    try {
        $v = & $Py -c "import sys; sys.path[:0]=[r'$Root\common']; import config_loader as c; print((c.get('hrintel',{}) or {}).get('port',8620))" 2>$null
        if ($LASTEXITCODE -eq 0 -and "$v".Trim() -match '^\d+$') { $port = [int]"$v".Trim() }
    } catch {}
    return $port
}
# HRIntel server processes of this folder (not the sample-data copy, not other Python programs)
function Server-Procs {
    @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
      Where-Object { "$($_.CommandLine)" -like '*hrintel_app*run.py*' -and "$($_.CommandLine)" -notlike '*--demo*' })
}
function Port-Listening([int]$port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}
function Stop-ServerTree {
    foreach ($pr in (Server-Procs)) {
        try { Stop-Process -Id $pr.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
    }
    Start-Sleep -Seconds 2
}

$Port   = Get-Port
$Health = "http://127.0.0.1:$Port/healthz"
Log "watchdog started (pid $PID) folder=$Root port=$Port"

while ($true) {
    Rotate $WLog; Rotate $Hist
    foreach ($f in @($Out, $Err)) {
        if (Test-Path $f) {
            try { Get-Content $f | Add-Content -Path $Hist } catch {}
            Remove-Item $f -Force -ErrorAction SilentlyContinue
        }
    }

    $p = $null
    $existing = Server-Procs
    if ($existing.Count -gt 0 -and (Port-Listening $Port)) {
        # HRIntel is already up (e.g. started by hand) - supervise it, don't duplicate it.
        Log "found a running HRIntel listening on $Port (pid $($existing[0].ProcessId)); supervising it"
    } else {
        if ($existing.Count -gt 0) {
            Log "found $($existing.Count) stale HRIntel process(es) NOT listening on $Port - stopping them"
            Stop-ServerTree
        }
        if (-not (Test-Path $Py) -or -not (Test-Path $Run)) {
            Log "ERROR: $Py or $Run not found - retrying in 60 s"
            Start-Sleep -Seconds 60
            continue
        }
        Log "starting HRIntel"
        try {
            $p = Start-Process -FilePath $Py -ArgumentList "`"$Run`"", '--no-browser' -WorkingDirectory $Root `
                    -WindowStyle Hidden -PassThru `
                    -RedirectStandardInput $EmptyIn `
                    -RedirectStandardOutput $Out -RedirectStandardError $Err
            Log "HRIntel started (pid $($p.Id))"
        } catch {
            Log "ERROR: could not start HRIntel: $($_.Exception.Message) - retrying in 30 s"
            Start-Sleep -Seconds 30
            continue
        }
    }

    # ---- supervise: process alive? after a grace period, is /healthz answering?
    $started = Get-Date
    $fails   = 0
    $reason  = ''
    while ($true) {
        Start-Sleep -Seconds 15
        if ((Server-Procs).Count -eq 0) { $reason = 'process exited'; break }
        if (((Get-Date) - $started).TotalSeconds -lt 90) { continue }   # start-up grace
        try {
            $r = Invoke-WebRequest -Uri $Health -UseBasicParsing -TimeoutSec 10
            if ($r.StatusCode -eq 200) { $fails = 0 } else { $fails++ }
        } catch { $fails++ }
        if ($fails -ge 8) { $reason = 'unresponsive for ~2 min'; break }
    }

    $code = 'n/a'
    try { if ($p -and $p.HasExited) { $code = $p.ExitCode } } catch {}
    $ran = [int]((Get-Date) - $started).TotalSeconds
    Log "HRIntel stopped ($reason, exit code $code, ran ${ran}s) - restarting in 10 s"
    Stop-ServerTree
    Start-Sleep -Seconds 10
}
