@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

rem Paths
set "ARBOR_VENV=%~dp0tools\Arbor\.venv"
set "CONFIG=%USERPROFILE%\.arbor\config.yaml"

rem Arguments
set "PROMPT_TEXT=%~1"
set "CHOICE=%~2"
if "%CHOICE%"=="" set "CHOICE=1"

rem Model selection
if "%CHOICE%"=="1" (
  set "MODEL=qwen3-coder:30b"
  set "PROVIDER=openai"
  set "BASE_URL=http://localhost:11434/v1"
  set "API_KEY=ollama"
  set "MODEL_NAME=Local qwen3-coder:30b"
) else if "%CHOICE%"=="2" (
  set "MODEL=gpt-oss:120b-cloud"
  set "PROVIDER=openai"
  set "BASE_URL=http://localhost:11434/v1"
  set "API_KEY=ollama"
  set "MODEL_NAME=Cloud gpt-oss:120b"
) else if "%CHOICE%"=="3" (
  set "MODEL=qwen3-coder:480b-cloud"
  set "PROVIDER=openai"
  set "BASE_URL=http://localhost:11434/v1"
  set "API_KEY=ollama"
  set "MODEL_NAME=Cloud qwen3-coder:480b"
) else if "%CHOICE%"=="4" (
  set "MODEL=deepseek-v3.1:671b-cloud"
  set "PROVIDER=openai"
  set "BASE_URL=http://localhost:11434/v1"
  set "API_KEY=ollama"
  set "MODEL_NAME=Cloud deepseek-v3.1:671b"
) else if "%CHOICE%"=="5" (
  set "MODEL=glm-4.6:cloud"
  set "PROVIDER=openai"
  set "BASE_URL=http://localhost:11434/v1"
  set "API_KEY=ollama"
  set "MODEL_NAME=Cloud glm-4.6"
) else if "%CHOICE%"=="6" (
  set "MODEL=groq/llama-3.3-70b-versatile"
  set "PROVIDER=litellm"
  set "BASE_URL="
  set "API_KEY=YOUR_GROQ_API_KEY"
  set "MODEL_NAME=Groq llama-3.3-70b"
) else (
  echo Invalid choice %CHOICE%, using default 1
  set "CHOICE=1"
  set "MODEL=qwen3-coder:30b"
  set "PROVIDER=openai"
  set "BASE_URL=http://localhost:11434/v1"
  set "API_KEY=ollama"
  set "MODEL_NAME=Local qwen3-coder:30b"
)

rem Write config
echo Writing config to %CONFIG%...
if "%PROVIDER%"=="litellm" (
  (
    echo llm:
    echo   provider: %PROVIDER%
    echo   model: %MODEL%
    echo   api_key: "%API_KEY%"
  ) > "%CONFIG%"
) else (
  (
    echo llm:
    echo   provider: %PROVIDER%
    echo   model: %MODEL%
    echo   base_url: %BASE_URL%
    echo   api_key: "%API_KEY%"
  ) > "%CONFIG%"
)

rem Activate environment
call "%ARBOR_VENV%\Scripts\activate.bat"
cd /d "%~dp0"

rem Run Arbor
if "%PROMPT_TEXT%"=="" (
  echo Starting Arbor…
  arbor
) else (
  echo Starting Arbor with prompt…
  arbor "%PROMPT_TEXT%"
)
