@echo off
setlocal EnableExtensions
title AI Quant Platform - Close Ubuntu WSL

set "DISTRO=Ubuntu-24.04"
set "WSL=%SystemRoot%\System32\wsl.exe"
if not exist "%WSL%" set "WSL=%SystemRoot%\Sysnative\wsl.exe"

echo.
echo ============================================================
echo  AI Quant Platform - close Ubuntu / WSL
echo ============================================================
echo This file uses only official Windows WSL commands:
echo   wsl.exe -l -v
echo   wsl.exe --terminate %DISTRO%
echo   wsl.exe --shutdown
echo.

if not exist "%WSL%" (
    echo ERROR: wsl.exe was not found.
    pause
    exit /b 1
)

echo [1/3] WSL status before:
"%WSL%" -l -v

echo.
echo [2/3] Closing %DISTRO%...
"%WSL%" --terminate "%DISTRO%"

echo.
echo Waiting 3 seconds...
timeout /t 3 /nobreak >nul

echo.
echo [3/3] WSL status after:
"%WSL%" -l -v

echo.
echo If Ubuntu is still Running, press Y to run full 'wsl.exe --shutdown'.
echo Otherwise press Enter to close.
choice /c YN /n /m "Run full WSL shutdown? [Y/N]: "
if errorlevel 2 goto done

echo.
echo Running full WSL shutdown...
"%WSL%" --shutdown
timeout /t 2 /nobreak >nul

echo.
echo Final WSL status:
"%WSL%" -l -v

:done
echo.
echo Done.
pause
