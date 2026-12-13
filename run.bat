@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo [错误] 没有检测到 Python。
    echo 请先到 https://www.python.org/downloads/ 安装 Python 3.8 或更高版本，
    echo 安装时务必勾选 "Add Python to PATH"，装完重新双击本文件。
    echo.
    pause
    exit /b 1
)

if not exist "config.json" (
    echo.
    echo [提示] 还没有 config.json。
    echo 正在帮你从 config.example.json 复制一份，请填好学号和密码后重新运行。
    copy /y "config.example.json" "config.json" >nul
    notepad "config.json"
    exit /b 0
)

echo 正在运行：掉线会自动重连，关闭本窗口即停止。
echo 日志写入 autologin.log
echo.
python autologin.py
pause
