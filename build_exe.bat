@echo off
chcp 65001 >nul 2>&1
setlocal

set APP_NAME=ShieldTranslate
set ENTRY_SCRIPT=main.py
set ICON_FILE=assets\icons\shieldtranslate.ico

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
if not exist "%ICON_FILE%" (
    echo [ERROR] Icon file not found: %ICON_FILE%
    exit /b 1
)

python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --name %APP_NAME% ^
    --icon "%ICON_FILE%" ^
    --collect-all llama_cpp ^
    %ENTRY_SCRIPT%

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

REM Prevent accidental launch of intermediate executable under build\
if exist "build\%APP_NAME%\%APP_NAME%.exe" (
    del /q "build\%APP_NAME%\%APP_NAME%.exe" >nul 2>&1
)

echo.
echo ========================================
echo Build completed!
echo Output: dist\%APP_NAME%\%APP_NAME%.exe
echo NOTE: Please run ONLY dist\%APP_NAME%\%APP_NAME%.exe
echo ========================================
echo.

endlocal
