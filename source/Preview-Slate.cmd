@echo off
setlocal
where pyw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 "%~dp0host\preview.py" %*
  exit /b
)
where pythonw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0host\preview.py" %*
  exit /b
)
where py.exe >nul 2>nul
if errorlevel 1 (
  python "%~dp0host\preview.py" %*
) else (
  py -3 "%~dp0host\preview.py" %*
)
if errorlevel 1 pause
