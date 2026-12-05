@echo off
rem  Persian Calendar Widget - launcher (no console window)
setlocal
cd /d "%~dp0"
where pythonw.exe >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw.exe "%~dp0main.py"
) else (
    start "" python.exe "%~dp0main.py"
)
endlocal
