@echo off
chcp 65001 >nul 2>&1

REM Check if venv exists
if not exist "venv\Scripts\python.exe" (
    echo Virtual environment not found. Please run install.bat first.
    pause
    exit /b 1
)

REM Activate venv and run
call venv\Scripts\activate.bat
python main.py
