@echo off
cd /d "%~dp0"
python -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-app.txt --index-url https://pypi.org/simple
if errorlevel 1 goto fail
echo Setup complete.
pause
exit /b
:fail
echo Setup failed. Please check Python and network settings.
pause
