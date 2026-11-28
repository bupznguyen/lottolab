@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo [ERROR] LottoLab virtual environment not found:
    echo %PYTHON%
    echo Run INSTALL_WINDOWS.bat first.
    pause
    exit /b 1
)

"%PYTHON%" "%~dp0main.py"
set "EXITCODE=%ERRORLEVEL%"

if not "%EXITCODE%"=="0" (
    echo.
    echo [ERROR] LottoLab exited with code %EXITCODE%
    pause
)

exit /b %EXITCODE%
