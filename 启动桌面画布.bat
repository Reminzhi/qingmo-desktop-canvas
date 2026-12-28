@echo off
cd /d "%~dp0"
for %%F in ("dist\*1.3.0.exe") do (
    start "" "%%~fF"
    exit /b 0
)
for %%F in ("dist\*.exe") do (
    start "" "%%~fF"
    exit /b 0
)
start "" pythonw "main.py"

