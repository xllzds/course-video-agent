@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" main.py
) else if exist "D:\anaconda\python.exe" (
  "D:\anaconda\python.exe" main.py
) else (
  python main.py
)
if errorlevel 1 pause
