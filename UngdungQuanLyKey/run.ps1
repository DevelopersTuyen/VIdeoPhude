$ErrorActionPreference = 'Stop'
$managerPython = Join-Path (Split-Path $PSScriptRoot -Parent) '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $managerPython)) { throw 'Run setup.ps1 from the project root first.' }
Start-Process -FilePath $managerPython -ArgumentList @('-X', 'utf8', '-m', 'key_manager.app') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
