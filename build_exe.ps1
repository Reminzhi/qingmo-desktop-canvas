$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

python tools\make_icon.py
if ($LASTEXITCODE -ne 0) { throw 'Icon generation failed.' }

python -m PyInstaller `
    --noconfirm `
    --onefile `
    --windowed `
    --name "QingMoDesktopCanvas" `
    --icon "assets\app.ico" `
    --add-data "assets\app.ico;assets" `
    --hidden-import PySide6.QtNetwork `
    main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }

python tools\finalize_build.py
if ($LASTEXITCODE -ne 0) { throw 'Build finalization failed.' }

Write-Host 'Build complete. See the dist folder.'

