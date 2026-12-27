@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto missing
py -3.12 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
  goto install
)
py -3.11 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  py -3.11 -m venv .venv
  if errorlevel 1 goto fail
  goto install
)
:missing
echo Install 64-bit Python 3.12 or 3.11 from python.org, including the Python launcher.
pause
exit /b 1
:install
.venv\Scripts\python.exe setup_once.py
if errorlevel 1 goto fail
powershell -NoProfile -Command "$p=(Get-Location).Path; $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $p 'SubtitleSync.lnk')); $s.TargetPath=(Join-Path $p '.venv\Scripts\pythonw.exe'); $s.Arguments='main.py'; $s.WorkingDirectory=$p; $s.Description='SubtitleSync'; $s.IconLocation=(Join-Path $p 'assets\subtitlesync.ico'); $s.Save()"
if errorlevel 1 echo Shortcut could not be created. Use start.bat to launch instead.
echo Done. Use SubtitleSync.lnk for future launches without a console.
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit /b 0
:fail
echo Setup failed. Check your Python installation and internet connection.
pause
exit /b 1
