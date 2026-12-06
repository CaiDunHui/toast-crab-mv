@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist "engine\index.html" (
  echo [X] 找不到 engine\index.html
  pause
  exit /b 1
)
echo 正在打开预览页...
start "" "%~dp0..\engine\index.html"
