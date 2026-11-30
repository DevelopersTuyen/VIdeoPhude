[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    throw 'Run setup.ps1 before starting the application.'
}

Push-Location -LiteralPath $PSScriptRoot
try {
    & $venvPython -X utf8 -m video_ai_studio
    $appExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $appExitCode
