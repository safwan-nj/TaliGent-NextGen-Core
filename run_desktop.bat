@echo off
title TaliGent NextGen — Desktop Launcher
chcp 65001 >nul
cd /d "%~dp0"

echo ================================================================
echo           TaliGent NextGen Desktop Launcher
echo ================================================================
echo.
echo Select Launcher Language / اختر لغة الإطلاق / Sprache wählen:
echo  [1] English (Default)
echo  [2] Deutsch (German)
echo  [3] العربية (Arabic)
echo.
set /p lang_choice="Select [1/2/3] (press Enter for English): "

if "%lang_choice%"=="3" (
    set TALIGENT_LANG=ar
) else if "%lang_choice%"=="2" (
    set TALIGENT_LANG=de
) else (
    set TALIGENT_LANG=en
)

echo.
python run_desktop.py --lang=%TALIGENT_LANG% %*
if errorlevel 1 (
    echo.
    echo [!] Launcher exited with an error. Check console output above.
    pause
)
