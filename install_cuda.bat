@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo ShieldTranslate
echo CUDA Version Installer
echo ========================================
echo.
echo Requirements:
echo   - NVIDIA GPU
echo   - CUDA Toolkit 12.x
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found
    pause
    exit /b 1
)

echo [1/4] Creating virtual environment (venv_cuda)...
if not exist "venv_cuda" (
    python -m venv venv_cuda
)

echo [2/4] Activating virtual environment...
call venv_cuda\Scripts\activate.bat

echo [3/4] Upgrading pip...
python -m pip install --upgrade pip

echo [4/4] Installing dependencies with CUDA support...
REM Install pre-built llama-cpp-python wheel with CUDA 12.1 support
python -m pip install --only-binary=:all: llama-cpp-python==0.3.19 ^
  --index-url https://abetlen.github.io/llama-cpp-python/whl/cu121 ^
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
echo CUDA Version Installation Complete!
echo ========================================
echo.
echo To run the program: venv_cuda\Scripts\python main.py
echo Select "CUDA GPU" in Settings to enable GPU acceleration.
echo.

pause
