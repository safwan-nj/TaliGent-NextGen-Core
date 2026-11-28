@echo off
title "TaliGent NextGen - System Doctor & Health Diagnostic"
chcp 65001 >nul
cd /d "%~dp0"

REM Find Python executable (portable runtime preferred)
if exist "%~dp0runtime\python\python.exe" (
    "%~dp0runtime\python\python.exe" doctor.py %*
) else if exist "%~dp0dist_release\TaliGent-NextGen\runtime\python\python.exe" (
    "%~dp0dist_release\TaliGent-NextGen\runtime\python\python.exe" doctor.py %*
) else (
    python doctor.py %*
)

if errorlevel 1 (
    echo.
    echo [!] Doctor finished with a warning or error.
    pause
)
