# Build the Melo APK from Windows by delegating to WSL.
#
#   powershell -ExecutionPolicy Bypass -File scripts\build_apk.ps1
#
# Requires WSL2 with an Ubuntu distribution (needs admin once:
#   wsl --install -d Ubuntu
# then reboot). The APK lands in .\bin\ because the WSL build writes straight
# into the Windows folder.
#
# This file is intentionally ASCII-only: Windows PowerShell 5.1 reads a
# BOM-less .ps1 as ANSI, which would garble any non-ASCII text.

param([string]$Distro = "")

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

$wsl = Get-Command wsl -ErrorAction SilentlyContinue
if (-not $wsl) {
    Write-Host "WSL is not available. Run once as Administrator, then reboot:" -ForegroundColor Yellow
    Write-Host "    wsl --install -d Ubuntu"
    exit 2
}

$distros = @(& wsl -l -q 2>$null | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if (-not $distros) {
    Write-Host "No WSL distribution found. Run once as Administrator, then reboot:" -ForegroundColor Yellow
    Write-Host "    wsl --install -d Ubuntu"
    exit 2
}
if (-not $Distro) {
    $Distro = $distros[0]
}

$posix = (& wsl -d $Distro -- wslpath -a $root).Trim()
Write-Host "==> Building in WSL ($Distro): $posix"

# The shell script installs buildozer and its dependencies on first use.
& wsl -d $Distro -- bash -lc "cd '$posix' && bash scripts/build_apk.sh"
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$binDir = Join-Path $root "bin"
$apk = Get-ChildItem $binDir -Filter *.apk -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if (-not $apk) {
    Write-Host "Build finished but no APK was produced. Check the buildozer output." -ForegroundColor Red
    exit 1
}

$install = 'adb install -r "' + $apk.FullName + '"'
Write-Host ""
Write-Host ("APK: " + $apk.FullName) -ForegroundColor Green
Write-Host "With USB debugging enabled and platform-tools installed:" -ForegroundColor DarkGray
Write-Host ("    " + $install)
