[CmdletBinding()]
param(
    [switch]$Licensed,
    [string]$LicenseConfig
)

$ErrorActionPreference = 'Stop'
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not $LicenseConfig) { $LicenseConfig = Join-Path $PSScriptRoot '.private\licensing\public-client.json' }
# -Licensed remains accepted for compatibility; every normal build now enforces licensing.
$previousLicenseConfig = $env:VOT_LICENSE_CONFIG
if (-not (Test-Path -LiteralPath $projectPython)) { throw 'Run setup.ps1 before building.' }
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:VOT_LICENSE_CONFIG = (Resolve-Path -LiteralPath $LicenseConfig).Path
    & $projectPython -X utf8 -m pip install --disable-pip-version-check --progress-bar off -c './code/requirements-windows.lock.txt' -e './code[build,processing]'
    if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
    $buildLabel = 'release-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0, 6)
    $buildWorkspace = Join-Path (Join-Path $PSScriptRoot 'build') $buildLabel
    $distributionParent = Join-Path $PSScriptRoot 'dist'
    if (Test-Path -LiteralPath (Join-Path $distributionParent 'VideoAIStudio')) {
        $distributionParent = Join-Path $distributionParent $buildLabel
    }
    & $projectPython -X utf8 -m PyInstaller --noconfirm --distpath $distributionParent --workpath $buildWorkspace code\VideoAIStudio.spec
    if ($LASTEXITCODE -ne 0) { throw 'Packaging failed.' }
    $portableFolder = Join-Path $distributionParent 'VideoAIStudio'
    & $projectPython -X utf8 code\scripts\release_files.py $portableFolder
    if ($LASTEXITCODE -ne 0) { throw 'Release documentation generation failed.' }
    Write-Host ('Portable app: ' + (Join-Path $portableFolder 'Video.O.T.exe'))
} finally {
    $env:VOT_LICENSE_CONFIG = $previousLicenseConfig
    Pop-Location
}
