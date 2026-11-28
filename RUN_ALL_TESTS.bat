@echo off
setlocal
cd /d "%~dp0"
echo Running all tests...
"%~dp0.venv\Scripts\python.exe" -m unittest discover -s "%~dp0tests" -p "test_*.py" -v
if "%ERRORLEVEL%"=="0" (
    echo.
    echo ALL TESTS PASSED
    exit /b 0
) else (
    echo.
    echo [ERROR] SOME TESTS FAILED
    exit /b 1
)
