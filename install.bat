@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo ShieldTranslate Installer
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

echo [1/4] Creating virtual environment (venv_cpu)...
if not exist "venv_cpu" (
    python -m venv venv_cpu
)

echo [2/4] Activating virtual environment...
call venv_cpu\Scripts\activate.bat

echo [3/4] Upgrading pip...
python -m pip install --upgrade pip

echo [4/4] Installing dependencies (CPU version)...
REM Install pre-built llama-cpp-python wheel for Windows (CPU version)
python -m pip install --only-binary=:all: llama-cpp-python==0.3.19 ^
  --index-url https://abetlen.github.io/llama-cpp-python/whl/cpu ^
  --extra-index-url https://pypi.org/simple

REM Install other dependencies
python -m pip install ^
  "PyQt6>=6.5.0" ^
  "mss>=9.0.0" ^
  "Pillow>=10.0.0" ^
  "python-docx>=1.0.0" ^
  "PyPDF2>=3.0.0" ^
  "easyocr>=1.7.0" ^
  "pymupdf>=1.24.0"

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo To run the program:
echo   1. Double-click run.bat
echo   2. Or run: venv_cpu\Scripts\python main.py
echo.
echo First run will download the translation model (~2.6 GB)
echo.

pause
