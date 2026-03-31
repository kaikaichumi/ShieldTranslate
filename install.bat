@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo TranslateGemma Desktop Tool Installer
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+
    echo Download: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] Creating virtual environment...
if not exist "venv" (
    python -m venv venv
)

echo [2/4] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3/4] Upgrading pip...
python -m pip install --upgrade pip

echo [4/4] Installing dependencies...
REM Install pre-built llama-cpp-python wheel for Windows (CPU version)
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu

REM Install other dependencies
pip install PyQt6>=6.5.0 mss>=9.0.0 Pillow>=10.0.0 python-docx>=1.0.0 PyPDF2>=3.0.0 easyocr>=1.7.0 pymupdf>=1.24.0

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo To run the program:
echo   1. Double-click run.bat
echo   2. Or run: venv\Scripts\python main.py
echo.
echo First run will download the translation model (~2.6 GB)
echo.

pause
