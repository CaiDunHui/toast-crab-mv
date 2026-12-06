@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

echo ========================================
echo  ToastCrab MV 环境检查
echo ========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [X] 没找到 Python 3.10+
  echo     下载 https://www.python.org/downloads/
  echo     安装时务必勾选 "Add Python to PATH"
  echo.
  pause
  exit /b 1
)
python --version

echo.
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [!] 没找到 ffmpeg —— 只影响导出 MP4，预览不受影响
  echo     下载 https://ffmpeg.org/download.html
) else (
  ffmpeg -version 2>nul | findstr /b "ffmpeg version"
)

echo.
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" (
  echo [OK] Chrome
) else (
  echo [!] 没在默认位置找到 Chrome；逐帧导出需要它（Edge 也可以）
)

echo.
echo [1/4] 安装核心依赖（编辑器 / 抓帧 / 图片处理）...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo [!] 安装失败，试试国内源：
  echo     python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
)

echo.
echo [2/4] 可选：音频分析（BPM / 节拍 / 段落，约 100 MB）
set /p INSTALL_AUDIO=安装? [Y/n]:
if /I not "%INSTALL_AUDIO%"=="N" (
  python -m pip install -r requirements-audio.txt
)

echo.
echo [3/4] 可选：本地 Whisper 歌词识别（额外依赖 + 首次下载模型）
set /p INSTALL_WHISPER=安装? [y/N]:
if /I "%INSTALL_WHISPER%"=="Y" (
  python -m pip install -r requirements-whisper.txt
)

echo.
echo [4/4] 生成配置...
if not exist "config\config.json" (
  copy "config\config.example.json" "config\config.json" >nul
  echo [OK] 已生成 config\config.json
) else (
  echo [OK] config\config.json 已存在，跳过
)

echo.
echo ========================================
echo  完成。
echo  1. 把歌放进 assets\audio\
echo  2. 双击 scripts\preview.bat 预览
echo ========================================
pause
