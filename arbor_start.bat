@echo off
set "ARBOR_VENV=%~dp0tools\Arbor\.venv"
set "PROMPT_TEXT=%~1"

if "%PROMPT_TEXT%"=="" (
    echo Використання: arbor_start.bat "Ваш промпт для Arbor"
    exit /b 1
)

echo Запускаємо Arbor...
call "%ARBOR_VENV%\Scripts\activate.bat"
cd /d "%~dp0"
arbor "%PROMPT_TEXT%"
