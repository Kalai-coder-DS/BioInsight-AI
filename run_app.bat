@echo off
REM BioInsight AI - start the app. Double-click this file; your browser opens at http://localhost:8501
REM Close this window (or press Ctrl+C in it) to stop the app.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The app is not set up yet. Double-click setup_windows.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false
if errorlevel 1 pause
