@echo off
REM HRIntel with fictional sample data, on this computer only. Nothing is kept after a restart.
setlocal
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
if not exist "%PY%" (
  echo Preparing HRIntel for the first time...
  python -m venv .venv || (echo Python 3.10 or later is needed: https://www.python.org & pause & exit /b 1)
)
"%PY%" -c "import fastapi, uvicorn, sqlalchemy, bcrypt, cryptography, openpyxl, fpdf" 2>nul || (
  echo Installing the Python packages. This is needed only once...
  "%PY%" -m pip install -q -r requirements.txt || (echo The packages could not be installed. Check the internet connection. & pause & exit /b 1)
)
"%PY%" hrintel_app\run.py --demo %*
if errorlevel 1 pause
