@echo off
chcp 65001 >nul
cd /d "%~dp0"
python autologin.py --once
echo.
pause
