@echo off
setlocal
cd /d "%~dp0"

echo Starting AI Quant Platform API and Web UI...
echo.

start "AI Quant API" cmd /k run_api_server.bat
timeout /t 3 /nobreak >nul

cd /d "%~dp0web_ui\frontend"
if not exist node_modules (
    echo Installing Web UI dependencies...
    npm install
    if errorlevel 1 (
        echo Failed to install Web UI dependencies.
        pause
        exit /b 1
    )
)

start "AI Quant Web UI" cmd /k npm run dev
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:5173"

endlocal
