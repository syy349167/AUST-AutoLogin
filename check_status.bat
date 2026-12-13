@echo off
chcp 65001 >nul
cd /d "%~dp0"
python autologin.py --check
echo.
pause
