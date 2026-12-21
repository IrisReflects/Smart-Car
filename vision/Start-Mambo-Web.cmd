@echo off
setlocal
pushd "%~dp0"
if not exist ".web-venv\Scripts\python.exe" (
    python -m venv .web-venv
    if errorlevel 1 goto failed
)
".web-venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements-web.txt
if errorlevel 1 goto failed
".web-venv\Scripts\python.exe" mambo_web.py
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo Could not start Mambo Workbench. Use Python 3.11 and check the error above.
pause
popd
exit /b 1
