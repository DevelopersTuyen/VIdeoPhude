$ErrorActionPreference = 'Stop'
$workspaceRoot = Split-Path $PSScriptRoot -Parent
$managerPython = Join-Path $workspaceRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $managerPython)) { throw 'Run setup.ps1 in the project root first.' }
$distributionParent = Join-Path $PSScriptRoot 'dist'
if (Test-Path -LiteralPath (Join-Path $distributionParent 'QuanLyKey')) {
    $distributionParent = Join-Path $distributionParent ('release-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
}
& $managerPython -X utf8 -m PyInstaller --noconfirm --distpath $distributionParent --workpath (Join-Path $PSScriptRoot 'build') (Join-Path $PSScriptRoot 'QuanLyKey.spec')
if ($LASTEXITCODE -ne 0) { throw 'Key manager packaging failed.' }
$bundleFolder = Join-Path $distributionParent 'QuanLyKey'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.md') -Destination (Join-Path $bundleFolder 'README.md')
$sourceSettings = Join-Path $PSScriptRoot '.private\settings.bin'
$portableSettings = Join-Path $PSScriptRoot 'dist\QuanLyKey\.private\settings.bin'
if ((Test-Path -LiteralPath $portableSettings) -and ((-not (Test-Path -LiteralPath $sourceSettings)) -or (Get-Item -LiteralPath $portableSettings).LastWriteTimeUtc -gt (Get-Item -LiteralPath $sourceSettings).LastWriteTimeUtc)) {
    $sourceSettings = $portableSettings
}
if (Test-Path -LiteralPath $sourceSettings) {
    $bundlePrivate = Join-Path $bundleFolder '.private'
    New-Item -ItemType Directory -Path $bundlePrivate -Force | Out-Null
    Copy-Item -LiteralPath $sourceSettings -Destination (Join-Path $bundlePrivate 'settings.bin')
}
Write-Host ('Owner application: ' + (Join-Path $bundleFolder 'QuanLyKey.exe'))
