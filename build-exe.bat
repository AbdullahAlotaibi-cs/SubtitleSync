@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating build environment with Python 3.12...
    py -3.12 -m venv .venv
    if errorlevel 1 goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto fail
.venv\Scripts\python.exe main.py --ui-smoke-test
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name SubtitleSync --icon "assets\subtitlesync.ico" --add-data "assets;assets" --version-file "assets\version_info.txt" --collect-all faster_whisper --collect-all ctranslate2 --collect-all av --collect-all onnxruntime --collect-all tokenizers --collect-all huggingface_hub --collect-data certifi main.py
if errorlevel 1 goto fail
start "" /wait "dist\SubtitleSync.exe" --self-test
if errorlevel 1 goto fail
echo.
echo Done! Your standalone app is dist\SubtitleSync.exe
pause
exit /b 0
:fail
echo.
echo Build failed. Install 64-bit Python 3.12 and check the error above.
pause
exit /b 1
