@echo off
setlocal
title IntelliBI HRIntel Server - remove automatic start-up
net session >nul 2>&1
if %errorlevel% equ 0 goto :run
echo.
echo  This step needs administrator permission. A Windows prompt will appear - click Yes.
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b
:run
cd /d "%~dp0"
echo.
echo  This will STOP HRIntel and remove its automatic start-up.
set /p SURE=  Type YES to continue: 
if /i not "%SURE%"=="YES" goto :end
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t='IntelliBI HRIntel Server'; Stop-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName $t -Confirm:$false -ErrorAction SilentlyContinue; Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'powershell.exe' -and $_.CommandLine -like '*hrintel_app*server_watchdog.ps1*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*hrintel_app*run.py*' -and $_.CommandLine -notlike '*--demo*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; netsh advfirewall firewall delete rule name='IntelliBI HRIntel 8620' | Out-Null; Write-Host 'Automatic start-up removed and HRIntel stopped. Power settings were left unchanged.'"
:end
echo.
pause
