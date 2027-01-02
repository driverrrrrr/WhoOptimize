@echo off
title WhoOptimize 2.0 - Build (onedir + Inno Setup)
cd /d "%~dp0"

echo [1/5] Checking real Python 3.10+...
set "PY="
where py >nul 2>nul && py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [ERROR] Real Python 3.10+ not found on this PC!
  echo Install Python from https://www.python.org/downloads/
  echo Make sure to check: Add python.exe to PATH
  pause
  exit /b 1
)
echo Using: %PY%

echo [2/5] Installing required packages...
%PY% -m pip install --upgrade pip > build_log.txt 2>&1
%PY% -m pip install pywebview pyinstaller pystray pillow >> build_log.txt 2>&1
if errorlevel 1 (
  echo [ERROR] pip install failed. Check build_log.txt
  pause
  exit /b 1
)

echo [3/5] Cleaning old build artifacts...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist WhoOptimize.spec del /q WhoOptimize.spec

echo [4/5] Building WhoOptimize (onedir, noupx, version metadata)...
%PY% -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --uac-admin --name "WhoOptimize" --icon "app.ico" --version-file "version_info.txt" --add-data "ui;ui" --add-data "tweaks_db.json;." --add-data "app.ico;." --collect-all webview --collect-all pythonnet --collect-all clr_loader --collect-all pystray --hidden-import clr --hidden-import pystray._win32 "WhoOptimize.pyw" >> build_log.txt 2>&1
if errorlevel 1 (
  echo [ERROR] PyInstaller failed. Check build_log.txt
  pause
  exit /b 1
)

echo [5/5] Building Inno Setup installer (if installed)...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if defined ISCC (
  "%ISCC%" "WhoOptimize_Setup.iss" >> build_log.txt 2>&1
  if errorlevel 1 (
    echo [WARN] Inno Setup failed. Check build_log.txt
  ) else (
    echo [DONE] Installer ready at: dist\WhoOptimize_Setup.exe
  )
) else (
  echo [INFO] Inno Setup 6 not found. Onedir build ready at: dist\WhoOptimize\WhoOptimize.exe
  echo [INFO] Install Inno Setup 6 from https://jrsoftware.org/isinfo.php to compile WhoOptimize_Setup.exe
)

pause
