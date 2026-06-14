param(
    [string]$VenvPath = ".venv"
)

$ErrorActionPreference = "Stop"

Write-Host "Using project directory: $PSScriptRoot"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python is not installed or not available in PATH. Install Python 3.11 first."
}

$pythonVersion = & python --version
Write-Host "Detected $pythonVersion"

if (-not (Test-Path $VenvPath)) {
    Write-Host "Creating virtual environment at $VenvPath"
    python -m venv $VenvPath
}

$venvPython = Join-Path $VenvPath "Scripts\\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "Virtual environment python was not created correctly: $venvPython"
}

Write-Host "Upgrading pip"
& $venvPython -m pip install --upgrade pip

$lockFile = Join-Path $PSScriptRoot "requirements-lock.txt"
$baseFile = Join-Path $PSScriptRoot "requirements.txt"

if (Test-Path $lockFile) {
    Write-Host "Installing dependencies from requirements-lock.txt"
    & $venvPython -m pip install -r $lockFile
}
elseif (Test-Path $baseFile) {
    Write-Host "requirements-lock.txt not found, using requirements.txt"
    & $venvPython -m pip install -r $baseFile
}
else {
    throw "No requirements file found."
}

Write-Host ""
Write-Host "Done."
Write-Host "To activate the environment run:"
Write-Host ".\\.venv\\Scripts\\Activate.ps1"
Write-Host ""
Write-Host "To start the UI run:"
Write-Host "python main.py --mode ui"
