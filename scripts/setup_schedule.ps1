# =============================================================================
#  IntelliBI HR Automation - daily schedule (started by "Schedule Daily Attendance Load.bat")
#  Registers ONE Windows Task Scheduler task for the current Windows user:
#     "IntelliBI HR - Attendance Load"   every day at 22:00 (this PC's time)
#  -> "Run Attendance Load.bat --mode auto": incremental load into Google Sheets.
#  If the PC is off or asleep at 22:00, the task runs as soon as it is back on.
#  Run again any time to change the time:  ... setup_schedule.ps1 -At 21:30
# =============================================================================
param([string]$At = "22:00")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Name = "IntelliBI HR - Attendance Load"
$Bat = Join-Path $Root "Run Attendance Load.bat"
if (-not (Test-Path $Bat)) { throw "Not found: $Bat" }

$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"`"$Bat`" --mode auto`"" -WorkingDirectory $Root
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) `
    -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description "IntelliBI HR Automation: SQL Server attendance (eTimeTrackLite) -> Google Drive, incremental. Logs: $Root\logs" -Force | Out-Null

$t = Get-ScheduledTask -TaskName $Name
$i = $t | Get-ScheduledTaskInfo
Write-Host ""
Write-Host "Scheduled: '$Name'" -ForegroundColor Green
Write-Host "  Runs     : every day at $At (if the PC is off then, as soon as it is back on)"
Write-Host "  Next run : $($i.NextRunTime)"
Write-Host "  Does     : $Bat --mode auto"
Write-Host "  Log      : $Root\logs\pyAttendanceSqlLoad.log   and the Drive sheet 06 Logs > HR Attendance Load Log"
Write-Host ""
Write-Host "Note: the task runs while you are signed in to Windows on this PC (locked screen is fine)."
