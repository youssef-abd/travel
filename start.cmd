@echo off
rem Opens the Travel search (local only). First run installs its Python packages into Travel\.venv. Close this window to stop.
cd /d "%~dp0app"
if not exist "..\.venv\Scripts\python.exe" (
  py -3 -m venv ..\.venv || python -m venv ..\.venv
  ..\.venv\Scripts\python -m pip install -q -r requirements.txt
)
start "" "http://localhost:8790"
..\.venv\Scripts\python server.py
