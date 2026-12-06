@echo off
REM Runs exactly one LocAchievs build cycle and appends output to build.log.
REM Intended for Windows Task Scheduler (every 15 minutes).
setlocal
cd /d "%~dp0"

if exist ".pause" (
    echo [SKIP] .pause file present. Build cycle skipped.
    exit /b 0
)

python "%~dp0watch.py" --once >> "%~dp0build.log" 2>&1
exit /b %ERRORLEVEL%
