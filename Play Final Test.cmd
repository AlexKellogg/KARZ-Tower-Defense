@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m tools.polish_playtest
) else if exist "%USERPROFILE%\KARZ-Tower-Defense\.venv\Scripts\python.exe" (
    "%USERPROFILE%\KARZ-Tower-Defense\.venv\Scripts\python.exe" -m tools.polish_playtest
) else (
    python -m tools.polish_playtest
)
if errorlevel 1 pause
