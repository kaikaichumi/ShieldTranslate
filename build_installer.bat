@echo off
chcp 65001 >nul 2>&1
setlocal

set "APP_NAME=TranslateGemmaDesktop"
set "APP_EXE=dist\%APP_NAME%\%APP_NAME%.exe"
set "ISS_FILE=installer.iss"

echo ========================================
echo Build Installer - %APP_NAME%
echo ========================================
echo.

if not exist "%APP_EXE%" (
    echo [INFO] EXE not found. Building EXE first...
    call build_exe.bat
)

if not exist "%APP_EXE%" (
    echo [ERROR] EXE build failed, installer build aborted.
    exit /b 1
)

if not exist "%ISS_FILE%" (
    echo [ERROR] %ISS_FILE% not found.
    exit /b 1
)

where iscc >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Inno Setup 6 ISCC.exe not found in PATH.
    echo Install from: https://jrsoftware.org/isdl.php
    exit /b 1
)

echo [1/1] Building installer with Inno Setup...
iscc "%ISS_FILE%"
if errorlevel 1 (
    echo [ERROR] Installer build failed.
    exit /b 1
)

echo.
echo ========================================
echo Installer build completed!
echo Output folder: installer_output
echo ========================================
echo.

endlocal
