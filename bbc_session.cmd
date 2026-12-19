@echo off
cd /d "%~dp0app"
if exist "%~dp0.venv\Scripts\python.exe" ("%~dp0.venv\Scripts\python.exe" bbc_session.py) else (python bbc_session.py)
pause
