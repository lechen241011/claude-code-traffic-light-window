@echo off
chcp 65001 >nul
echo ============================================
echo   Claude Code Traffic Light - 安装
echo ============================================
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python 3.10+
    echo 下载地址: https://www.python.org/downloads/
    echo   安装时请勾选 "Add Python to PATH"
    pause
    exit /b 1
)

echo [1/3] 创建桌面快捷方式...
set "SCRIPT_DIR=%~dp0"
set "VBS_PATH=%SCRIPT_DIR%start_silent.vbs"
set "DESKTOP=%USERPROFILE%\Desktop"
set "SHORTCUT=%DESKTOP%\Claude Code Traffic Light.lnk"

powershell -Command "$ws=New-Object -ComObject WScript.Shell; $sc=$ws.CreateShortcut('%SHORTCUT%'); $sc.TargetPath=wscript.exe; $sc.Arguments='\"%VBS_PATH%\"'; $sc.WorkingDirectory='%SCRIPT_DIR%'; $sc.Description='Claude Code 红绿灯状态监控'; $sc.Save()"
if %errorlevel% equ 0 (
    echo   桌面快捷方式已创建
) else (
    echo   快捷方式创建失败
)

echo.
echo [2/3] 设置开机自启...
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Claude Code Traffic Light.lnk"

powershell -Command "$ws=New-Object -ComObject WScript.Shell; $sc=$ws.CreateShortcut('%STARTUP%'); $sc.TargetPath=wscript.exe; $sc.Arguments='\"%VBS_PATH%\"'; $sc.WorkingDirectory='%SCRIPT_DIR%'; $sc.Description='Claude Code 红绿灯状态监控'; $sc.Save()"
if %errorlevel% equ 0 (
    echo   开机自启已设置
) else (
    echo   开机自启设置失败（可手动放入启动文件夹）
)

echo.
echo [3/3] 安装完成！
echo.
echo 无需 pip 安装依赖，Python 自带 tkinter 即可。
echo.
echo 使用方式:
echo   1. 双击桌面快捷方式 "Claude Code Traffic Light"
echo   2. 桌面右上角出现红绿灯悬浮窗
echo   3. 右键悬浮窗添加要监控的项目
echo.
echo 下次开机将自动启动。
echo.
pause
