[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw 'Install Python 3.12 64-bit with Python Launcher (py), then run setup again.'
    }
    & py -3.12 -X utf8 -m venv (Join-Path $projectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.12 virtual environment.' }
}

& $venvPython -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)'
if ($LASTEXITCODE -ne 0) { throw 'The project virtual environment must use Python 3.12 64-bit.' }

& $venvPython -X utf8 -m pip install --disable-pip-version-check --progress-bar off -c (Join-Path $projectRoot 'code\requirements-windows.lock.txt') -e ((Join-Path $projectRoot 'code') + '[dev,processing]')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Review the pip output above.' }

$localConfig = Join-Path $projectRoot 'config.json'
if (-not (Test-Path -LiteralPath $localConfig)) {
    Copy-Item -LiteralPath (Join-Path $projectRoot 'code\config.example.json') -Destination $localConfig
}

Write-Host 'Setup complete. Run: powershell -ExecutionPolicy Bypass -File .\run.ps1'
