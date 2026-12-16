# Build Bois Club YouTube Downloader as a Windows .exe.
# Bundles ffmpeg.exe so users don't need to install it.
#
# Usage:
#   pwsh ./Scripts/build_windows.ps1

$ErrorActionPreference = 'Stop'

$Root    = (Resolve-Path "$PSScriptRoot/..").Path
$AppName = 'Bois Club YouTube Downloader'
$Venv    = Join-Path $Root '.venv-build'
$Dist    = Join-Path $Root 'dist'
$Build   = Join-Path $Root 'build'
$FfDir   = Join-Path $Root '.ffmpeg'
$FfExe   = Join-Path $FfDir 'ffmpeg.exe'
$ProbeExe = Join-Path $FfDir 'ffprobe.exe'
$NodeExe = (Get-Command node -ErrorAction Stop).Source

Set-Location $Root

Write-Host "==> python venv ($Venv)"
python -m venv $Venv
& "$Venv/Scripts/python.exe" -m pip install --upgrade pip wheel | Out-Null
& "$Venv/Scripts/pip.exe" install --upgrade -r requirements.txt pyinstaller | Out-Null

if (-not (Test-Path $FfExe) -or -not (Test-Path $ProbeExe)) {
    Write-Host "==> fetching ffmpeg (gyan.dev essentials build)"
    New-Item -ItemType Directory -Force -Path $FfDir | Out-Null
    $zip = Join-Path $FfDir 'ffmpeg.zip'
    try {
        Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile $zip -MaximumRetryCount 3 -RetryIntervalSec 5
    } catch {
        Write-Host "==> gyan.dev failed, falling back to BtbN"
        Invoke-WebRequest -Uri 'https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip' -OutFile $zip -MaximumRetryCount 3 -RetryIntervalSec 5
    }
    Expand-Archive -Path $zip -DestinationPath $FfDir -Force
    $extracted = Get-ChildItem $FfDir -Directory | Where-Object { $_.Name -like 'ffmpeg-*' } | Select-Object -First 1
    Copy-Item (Join-Path $extracted.FullName 'bin/ffmpeg.exe') $FfExe -Force
    Copy-Item (Join-Path $extracted.FullName 'bin/ffprobe.exe') $ProbeExe -Force
    Remove-Item $zip
}

Write-Host "==> pyinstaller"
& "$Venv/Scripts/pyinstaller.exe" `
    --noconfirm `
    --windowed `
    --onedir `
    --name "$AppName" `
    --add-binary "$FfExe;." `
    --add-binary "$ProbeExe;." `
    --add-binary "$NodeExe;." `
    --collect-all yt_dlp_ejs `
    --collect-all spotdl `
    --collect-all spotapi `
    ytmp3.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed' }

Write-Host ""
Write-Host "Built: $Dist/$AppName/"
