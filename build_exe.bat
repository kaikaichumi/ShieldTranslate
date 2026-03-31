@echo off
chcp 65001 >nul 2>&1
setlocal

set APP_NAME=TranslateGemmaDesktop
set ENTRY_SCRIPT=main.py

echo ========================================
echo Build EXE - %APP_NAME%
echo ========================================
echo.

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] venv not found. Please run install.bat or install_cuda.bat first.
    exit /b 1
)

call venv\Scripts\activate.bat

python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing PyInstaller...
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] Failed to install PyInstaller.
        exit /b 1
    )
)

echo [1/1] Building onedir package...
python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --name %APP_NAME% ^
    --collect-all llama_cpp ^
    %ENTRY_SCRIPT%

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

echo.
echo ========================================
echo Build completed!
echo Output: dist\%APP_NAME%\%APP_NAME%.exe
echo ========================================
echo.

endlocal
