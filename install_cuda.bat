@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo TranslateGemma Desktop Tool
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

echo [1/4] Creating virtual environment...
if not exist "venv" (
    python -m venv venv
)

echo [2/4] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3/4] Upgrading pip...
python -m pip install --upgrade pip

echo [4/4] Installing dependencies with CUDA support...
REM Install pre-built llama-cpp-python wheel with CUDA 12.1 support
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121

REM Install other dependencies
pip install PyQt6>=6.5.0 mss>=9.0.0 Pillow>=10.0.0 python-docx>=1.0.0 PyPDF2>=3.0.0

echo.
echo ========================================
echo CUDA Version Installation Complete!
echo ========================================
echo.
echo Select "CUDA GPU" in Settings to enable GPU acceleration.
echo.

pause
