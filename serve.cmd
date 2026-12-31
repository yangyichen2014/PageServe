@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw "%~dp0serve_gui.py" %*
) else (
  python "%~dp0serve_gui.py" %*
  if errorlevel 1 pause
)
