@echo off
title WhoOptimize Launcher

net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

cd /d "%~dp0"
if exist "WhoOptimize.exe" (
    start "" "WhoOptimize.exe"
    exit /b
)
if exist "dist\WhoOptimize.exe" (
    start "" "dist\WhoOptimize.exe"
    exit /b
)

set "PY="
python -c "import sys; print(sys.executable)" >nul 2>&1
if %errorlevel% equ 0 set "PY=python"
if not defined PY (
    py -3 -c "import sys; print(sys.executable)" >nul 2>&1
    if %errorlevel% equ 0 set "PY=py -3"
)
for %%V in (313 312 311 310) do (
    if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
    if not defined PY if exist "C:\Python%%V\python.exe" set PY="C:\Python%%V\python.exe"
)
if not defined PY (
    echo [ERROR] Real Python 3.10+ not found on this PC!
    echo Download from: https://www.python.org/downloads/
    echo Make sure to check: Add python.exe to PATH
    pause
    exit /b 1
)
echo [OK] Using Python: %PY%

%PY% -c "import webview" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing pywebview (first run only)...
    %PY% -m pip install --upgrade pip pywebview
    if %errorlevel% neq 0 (
        echo [ERROR] Could not install pywebview.
        pause
        exit /b 1
    )
)

%PY% "WhoOptimize.pyw"
if %errorlevel% neq 0 (
    echo [ERROR] WhoOptimize exited with error code %errorlevel%.
    pause
)
