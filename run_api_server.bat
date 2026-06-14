@echo off
setlocal
cd /d "%~dp0"
py -3 tools\run_api_server.py --root "%~dp0" --host 127.0.0.1 --port 8787
endlocal
