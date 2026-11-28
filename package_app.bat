@echo off
title TaliGent NextGen - Build Standalone Production Package
chcp 65001 >nul
cd /d "%~dp0"

echo ==============================================================================
echo        TaliGent NextGen - Single-Click Standalone Application Packager
echo ==============================================================================
echo.
python package_app.py
if errorlevel 1 (
    echo.
    echo [!] Build encountered an error. Check console output above.
    pause
    exit /b 1
)

echo.
echo [] Build and packaging completed successfully!
pause
