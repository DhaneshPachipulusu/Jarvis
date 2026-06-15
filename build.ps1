# Builds the Dhanesh Assistant: PyInstaller exe, then (if Inno Setup is installed)
# a one-click installer. Run from the project root:  .\build.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "==> Building exe with PyInstaller..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m PyInstaller Dhanesh.spec --noconfirm --distpath dist --workpath build
if (-not (Test-Path "dist\DhaneshAssistant\DhaneshAssistant.exe")) {
    throw "Build failed: exe not found."
}
Write-Host "    exe ready: dist\DhaneshAssistant\DhaneshAssistant.exe" -ForegroundColor Green

# Find the Inno Setup compiler if present.
$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($iscc) {
    Write-Host "==> Building installer with Inno Setup..." -ForegroundColor Cyan
    & $iscc "installer.iss"
    Write-Host "    installer ready: installer\DhaneshAssistant-Setup.exe" -ForegroundColor Green
} else {
    Write-Host "==> Inno Setup not found - skipping installer." -ForegroundColor Yellow
    Write-Host "    Either install it from https://jrsoftware.org/isdl.php and re-run,"
    Write-Host "    or just zip the 'dist\DhaneshAssistant' folder to share it."
}
