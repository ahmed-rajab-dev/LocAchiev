@echo off
cd /d "%~dp0"
set "PY_CMD=python"
where py >nul 2>&1 && set "PY_CMD=py -3"
%PY_CMD% setup_fake_game.py %*
echo.
pause
