@echo off
setlocal

cd /d "%~dp0"
set "APP_ROOT=%CD%"
set "APP_ICON=%APP_ROOT%\assets\ai_quant_platform.ico"

set "PYTHONW="

rem 1. Try py -3 launcher specifically for pythonw.exe
for /f "usebackq delims=" %%P in (`py -3 -c "import sys, pathlib; p=pathlib.Path(sys.executable); q=p.with_name('pythonw.exe'); print(q if q.exists() else '')" 2^>nul`) do (
    if "%%P" neq "" set "PYTHONW=%%P"
)

rem 2. Try 'where' command for pyw.exe
if not defined PYTHONW (
    for /f "delims=" %%P in ('where pyw.exe 2^>nul') do if not defined PYTHONW set "PYTHONW=%%P"
)

rem 3. Try 'where' command for pythonw.exe
if not defined PYTHONW (
    for /f "delims=" %%P in ('where pythonw.exe 2^>nul') do if not defined PYTHONW set "PYTHONW=%%P"
)

rem 4. Last resort: fall back to python.exe but we prefer not to.
if not defined PYTHONW (
    for /f "delims=" %%P in ('where python.exe 2^>nul') do if not defined PYTHONW set "PYTHONW=%%P"
)

if not defined PYTHONW (
    echo Python was not found. Please install Python 3 and add it to PATH.
    pause
    exit /b 1
)

start "" "%PYTHONW%" "%APP_ROOT%\main.py" --mode ui
exit /b 0
