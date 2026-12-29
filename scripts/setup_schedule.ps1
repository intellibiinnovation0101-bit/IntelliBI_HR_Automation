# =============================================================================
#  IntelliBI HR Automation - attendance load schedule (started by "Schedule Daily Attendance Load.bat")
#  Registers (or replaces) ONE Windows Task Scheduler task for the current Windows user:
#     "IntelliBI HR - Attendance Load"   every day at 09:20 10:20 11:20 12:20 14:20 16:20 18:20 19:20 20:20 22:20 (this PC's time)
#  -> "Run Attendance Load.bat --mode auto": incremental load into Google Sheets (rows are updated by their key, so
#     several loads a day add no duplicates; each run re-reads the last days, so later punches update the day).
#  One task with several times: loads never overlap (a run still busy makes the next time skip) and a PC that was
#  off catches up with ONE run when it is back on.
#  Runs in the BACKGROUND (30-Dec-2026): registered like the Sales / Operations tasks ("run whether the user is logged on or
#  not", S4U) so no cmd window opens and nothing needs the user to be signed in. No password is stored.
#  Run again any time to change the times:  ... setup_schedule.ps1 -At 09:20,22:00
# =============================================================================
param([string[]]$At = @("09:20","10:20","11:20","12:20","14:20","16:20","18:20","19:20","20:20","22:20"))
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Name = "IntelliBI HR - Attendance Load"
$Bat = Join-Path $Root "Run Attendance Load.bat"
if (-not (Test-Path $Bat)) { throw "Not found: $Bat" }

# cmd.exe /c runs the .bat; with the S4U principal below it has no window at all (nothing is shown on screen).
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"`"$Bat`" --mode auto`"" -WorkingDirectory $Root
$At = @($At | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$trigger = @($At | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ })
$old = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
if ($old) {
    Write-Host "Replacing the existing task '$Name':"
    Write-Host "  It ran   : $(($old.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments)" }) -join '; ')"
    Write-Host "  At       : $(($old.Triggers | ForEach-Object { ([datetime]$_.StartBoundary).ToString('HH:mm') }) -join ', ')"
}
$settings = New-ScheduledTaskSettingsSet -Hidden -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) `
    -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description "IntelliBI HR Automation: SQL Server attendance (eTimeTrackLite) -> Google Drive, incremental. Logs: $Root\logs" -Force | Out-Null

$t = Get-ScheduledTask -TaskName $Name
$i = $t | Get-ScheduledTaskInfo
Write-Host ""
Write-Host "Scheduled: '$Name'" -ForegroundColor Green
Write-Host "  Runs     : every day at $($At -join ', ') (if the PC was off, one catch-up run when it is back on)"
Write-Host "  Next run : $($i.NextRunTime)"
Write-Host "  Does     : $Bat --mode auto"
Write-Host "  Log      : $Root\logs\pyAttendanceSqlLoad.log   and the Drive sheet 06 Logs > HR Attendance Load Log"
Write-Host ""
Write-Host "Note: the task runs in the background (no window), whether or not you are signed in to Windows. The PC must be on."
Write-Host "  Logon    : $($t.Principal.LogonType)   Hidden: $($t.Settings.Hidden)"
