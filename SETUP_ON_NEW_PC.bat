@echo off
setlocal
cd /d "%~dp0"
echo Installing AI Quant Platform dependencies...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_dependencies.ps1"
if errorlevel 1 (
  echo.
  echo Setup failed. Check the messages above.
  pause
  exit /b 1
)
echo.
echo Setup completed. You can now run run_app.bat
pause
