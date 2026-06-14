@echo off
setlocal
cd /d "%~dp0"
py -3 tools\run_research_agent.py --objective "Continuously improve AI Quant Platform safely without touching live trading automatically"
pause
