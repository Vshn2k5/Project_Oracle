@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found at .venv\Scripts\python.exe
    exit /b 1
)
".venv\Scripts\python.exe" "%~dp0launch_oracle.py" %*
endlocal
