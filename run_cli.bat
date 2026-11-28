@echo off
chcp 65001 >nul
title TaliGent NextGen - CLI Control Interface
cd /d "%~dp0"

REM Configure local portable runtimes if present
if exist "%~dp0runtime\python\python.exe" (
    set "PATH=%~dp0runtime\python;%~dp0runtime\python\Lib\site-packages;%~dp0runtime\node;%~dp0runtime\ffmpeg;%PATH%"
    set "PYTHONEXECUTABLE=%~dp0runtime\python\python.exe"
    set "PYTHONHOME=%~dp0runtime\python"
    if exist "%~dp0runtime\python\Lib\site-packages\certifi\cacert.pem" (
        set "SSL_CERT_FILE=%~dp0runtime\python\Lib\site-packages\certifi\cacert.pem"
    )
    "%~dp0runtime\python\python.exe" cli_launcher.py %*
) else if exist "%~dp0dist_release\TaliGent-NextGen\runtime\python\python.exe" (
    "%~dp0dist_release\TaliGent-NextGen\runtime\python\python.exe" cli_launcher.py %*
) else (
    python cli_launcher.py %*
)

if errorlevel 1 (
    echo.
    echo [!] CLI Launcher exited with an error. Check console output above.
    pause
)
