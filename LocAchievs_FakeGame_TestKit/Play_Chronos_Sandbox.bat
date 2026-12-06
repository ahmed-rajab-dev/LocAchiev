@echo off
cd /d "%~dp0"
set "PY_CMD=python"
where py >nul 2>&1 && set "PY_CMD=py -3"
%PY_CMD% Chronos_Sandbox\ChronosSandbox.py %*
echo.
pause
