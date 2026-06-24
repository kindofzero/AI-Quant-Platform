@echo off
echo ============================================
echo  AI Quant Platform — Web UI Launcher
echo ============================================
echo.
echo Starting backend (port 8899)...
start "WebUI Backend" cmd /c "cd /d %~dp0backend && python -m uvicorn main:app --host 0.0.0.0 --port 8899"
timeout /t 3 /nobreak >nul
echo Starting frontend (port 3000)...
start "WebUI Frontend" cmd /c "cd /d %~dp0frontend && npm run dev"
echo.
echo Backend:  http://localhost:8899
echo Frontend: http://localhost:3000
echo.
pause
