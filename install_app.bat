@echo off
title "TaliGent NextGen - Installer & Setup Wizard"
chcp 65001 >nul
cd /d "%~dp0"

REM Check if bundled portable Python is available in dist_release or runtime
if exist "%~dp0dist_release\TaliGent-NextGen\runtime\python\python.exe" (
    "%~dp0dist_release\TaliGent-NextGen\runtime\python\python.exe" install_app.py %*
) else if exist "%~dp0runtime\python\python.exe" (
    "%~dp0runtime\python\python.exe" install_app.py %*
) else (
    python install_app.py %*
)

if errorlevel 1 (
    echo.
    echo [!] Setup wizard finished with an error.
    pause
)
