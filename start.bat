@echo off
rem Meeting Summary - double-click to start. Closing the browser page stops the app.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 launch.py %*
) else (
  python launch.py %*
)
if errorlevel 1 pause
