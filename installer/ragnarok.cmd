@echo off
setlocal

rem Ragnarok launcher: tries py, then python, then aborts
rem Pass all args through; default to launching GUI if no args
set SCRIPT_DIR=%~dp0
set APP_DIR=%SCRIPT_DIR%..
set BACKEND=%APP_DIR%\backend\scr

if "%~1"=="" (
  rem No args: launch GUI
  where py >nul 2>nul && (
    py "%BACKEND%\gui.py"
    goto :eof
  )
  where python >nul 2>nul && (
    python "%BACKEND%\gui.py"
    goto :eof
  )
) else (
  rem Args provided: run core with args
  where py >nul 2>nul && (
    py "%BACKEND%\core.py" %*
    goto :eof
  )
  where python >nul 2>nul && (
    python "%BACKEND%\core.py" %*
    goto :eof
  )
)

echo Python not found. Please install Python 3.8+ and try again.
start https://www.python.org/downloads/
exit /b 1
