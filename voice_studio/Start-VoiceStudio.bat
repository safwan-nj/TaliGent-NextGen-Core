@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title TaliGent Voice Studio
echo.
echo  Starting TaliGent Voice Studio on http://127.0.0.1:4350 ...
echo  Press Ctrl+C to stop the server.
echo.
start "" "http://127.0.0.1:4350"
python server.py
if errorlevel 1 (
    echo.
    echo Server exited with an error.
    pause
)
