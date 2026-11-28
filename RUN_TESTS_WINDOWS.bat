@echo off
setlocal
set "APP_DIR=."
set "PYTHON=D:\Python311\python.exe"
"%PYTHON%" "%APP_DIR%\tests\test_engine.py"
pause
endlocal
