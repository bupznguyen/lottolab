@echo off
setlocal
cd /d "%~dp0"

echo ===========================================
echo LottoLab Windows Installer
echo ===========================================
echo.

set "FOUND_PYTHON="

:: 1. Check py.exe launcher first
py.exe -3.12 --version >nul 2>&1
if "%ERRORLEVEL%"=="0" (
    set "FOUND_PYTHON=py.exe -3.12"
    goto :python_found
)
py.exe -3.11 --version >nul 2>&1
if "%ERRORLEVEL%"=="0" (
    set "FOUND_PYTHON=py.exe -3.11"
    goto :python_found
)
py.exe -3 --version >nul 2>&1
if "%ERRORLEVEL%"=="0" (
    set "FOUND_PYTHON=py.exe -3"
    goto :python_found
)

:: 2. Check common paths
for %%P in (
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python311\python.exe"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python312\python.exe"
    "D:\Python311\python.exe"
    "D:\Python312\python.exe"
    "C:\Python311\python.exe"
    "C:\Python312\python.exe"
) do (
    if exist "%%~P" (
        "%%~P" -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
        if not errorlevel 1 (
            set "FOUND_PYTHON=%%~P"
            goto :python_found
        )
    )
)

:python_found
if "%FOUND_PYTHON%"=="" (
    echo [ERROR] No suitable Python 3.11/3.12 64-bit found.
    echo Please install Python 3.11 64-bit from python.org to D:\Python311
    pause
    exit /b 1
)

echo [INFO] Using Python: %FOUND_PYTHON%

echo [INFO] Creating virtual environment...
if not exist ".venv" (
    %FOUND_PYTHON% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [INFO] Virtual environment already exists.
)

set "VENV_PYTHON=%~dp0.venv\Scripts\python.exe"

echo [INFO] Upgrading pip...
"%VENV_PYTHON%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 (
    echo [ERROR] Failed to upgrade pip.
    pause
    exit /b 1
)

echo [INFO] Installing requirements...
if exist "requirements.txt" (
    "%VENV_PYTHON%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install requirements.
        pause
        exit /b 1
    )
)

echo [INFO] Running compile test...
"%VENV_PYTHON%" -m compileall "%~dp0" >nul 2>&1

echo [INFO] Running unit tests...
"%VENV_PYTHON%" "%~dp0tests\test_engine.py"
if errorlevel 1 (
    echo [ERROR] Tests failed!
    pause
    exit /b 1
)

echo.
echo ===========================================
echo INSTALLATION COMPLETE
echo ===========================================
echo You can now run START_WINDOWS.bat to open LottoLab.
pause
exit /b 0
