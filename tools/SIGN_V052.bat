@echo off
cd /d "%~dp0\.."
echo ===============================================================================
echo                LottoLab v0.5.2 Interactive Release Signing
echo ===============================================================================
echo.
".venv\Scripts\python.exe" tools\sign_release.py release\v0.5.2\release-manifest-v3.json
echo.
pause
