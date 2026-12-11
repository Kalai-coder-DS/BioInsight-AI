@echo off
REM BioInsight AI - first-time setup on Windows. Double-click this file once.
REM Creates .venv with Python 3.12, installs the pinned packages and checks the environment.
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo The Python launcher "py" was not found. Install Python 3.12 from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
py -3.12 --version
if errorlevel 1 (
  echo Python 3.12 was not found. Install Python 3.12 64-bit from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating the virtual environment .venv ...
  py -3.12 -m venv .venv
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Package installation failed. Check your internet connection and run this file again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -e .
".venv\Scripts\python.exe" scripts\check_environment.py
echo.
echo Setup finished. Next time, just double-click run_app.bat
pause
