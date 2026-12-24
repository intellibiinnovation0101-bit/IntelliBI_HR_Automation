@echo off
REM IntelliBI HR Automation - schedule the attendance load every day at 9:20, 10:20, 11:20 AM, 12:20, 2:20, 4:20, 6:20, 7:20, 8:20 and 10:20 PM. Double-click once.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_schedule.ps1"
pause
