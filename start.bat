@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto setup
if not exist ".venv\.subtitlesync-setup.json" goto setup
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit /b 0
:setup
call setup.bat
exit /b %errorlevel%
