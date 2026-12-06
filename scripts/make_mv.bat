@echo off
chcp 65001 >nul
cd /d "%~dp0.."
python tools\build.py --config config\config.json %*
if errorlevel 1 (
  echo.
  echo [!] 出片失败，请看上面的提示。
  pause
)
