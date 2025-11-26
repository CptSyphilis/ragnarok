@echo off
setlocal

rem Ragnarok launcher: tries py, then python, then aborts
set SCRIPT_DIR=%~dp0
set APP_DIR=%SCRIPT_DIR%..
set BACKEND=%APP_DIR%\backend\scr

where py >nul 2>nul && (
  py "%BACKEND%\core.py" scan --path .
  goto :eof
)

where python >nul 2>nul && (
  python "%BACKEND%\core.py" scan --path .
  goto :eof
)

echo Python not found. Please install Python 3.8+ and try again.
start https://www.python.org/downloads/
exit /b 1
