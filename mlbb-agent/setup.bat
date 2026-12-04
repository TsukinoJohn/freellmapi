@echo off
cd /d "%~dp0"
where python >nul 2>nul || (echo Python not found. Install Python 3.12 from python.org and tick "Add python.exe to PATH". & goto :err)
where ffmpeg >nul 2>nul || (echo FFmpeg not found. Run in PowerShell: winget install Gyan.FFmpeg , then open a NEW window. & goto :err)
python --version
ffmpeg -version | findstr /b "ffmpeg version"
python -m venv .venv || goto :err
.venv\Scripts\python -m pip install -r requirements.txt || goto :err
echo Setup complete.
pause
exit /b 0
:err
echo Setup failed. Send a screenshot of this window.
pause
exit /b 1
