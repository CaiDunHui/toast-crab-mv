@echo off
chcp 65001 >nul
cd /d "%~dp0.."

where python >nul 2>nul
if errorlevel 1 (
  echo [X] 没找到 Python 3.10+
  echo     下载 https://www.python.org/downloads/
  echo     安装时务必勾选 "Add Python to PATH"
  echo.
  pause
  exit /b 1
)

echo 正在启动 ToastCrab MV 编辑器...
echo 浏览器会自动打开 http://127.0.0.1:8787
echo 关闭这个窗口即可停止服务。
echo.
python tools\server.py %*
pause
