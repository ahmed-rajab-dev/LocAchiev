@echo off
REM Stops the background watcher started by watch.py or start_watcher_hidden.vbs.
setlocal
cd /d "%~dp0"

if not exist "LocAchiev_Data\watch.pid" (
    echo [INFO] No watcher PID file found. The watcher is probably not running.
    exit /b 0
)

set /p WATCH_PID=<"LocAchiev_Data\watch.pid"

if "%WATCH_PID%"=="" (
    echo [WARN] PID file is empty. Removing it.
    del /q "LocAchiev_Data\watch.pid" >nul 2>&1
    exit /b 0
)

taskkill /PID %WATCH_PID% /F >nul 2>&1
if errorlevel 1 (
    echo [WARN] Could not stop PID %WATCH_PID%. Creating .stop so the watcher exits on its next check.
    type nul > ".stop"
) else (
    del /q "LocAchiev_Data\watch.pid" >nul 2>&1
    echo [OK] Watcher stopped (PID %WATCH_PID%).
)
exit /b 0
