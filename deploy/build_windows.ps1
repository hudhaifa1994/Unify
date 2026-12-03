# Build & Package Script for Windows Desktop (.exe + Inno Setup Installer)
# Prerequisites on Windows build machine: Flutter SDK 3.22+, Visual Studio 2022 (Desktop C++), Inno Setup 6
param(
    [string]$ApiBaseUrl = "https://accounting.alakkad-media.com/api/v1"
)

$ErrorActionPreference = "Stop"
Push-Location "$PSScriptRoot\..\apps\flutter_app"

Write-Host "1. Ensuring official Windows app icon is placed..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path "windows\runner\resources" | Out-Null
Copy-Item "..\..\assets\branding\windows_app_icon.ico" "windows\runner\resources\app_icon.ico" -Force

Write-Host "2. Fetching Flutter dependencies & running tests..." -ForegroundColor Cyan
flutter pub get
flutter test

Write-Host "3. Building Windows x64 Release binary..." -ForegroundColor Cyan
flutter build windows --release --dart-define="AKKAD_API_URL=$ApiBaseUrl"

Pop-Location

$ISCC = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $ISCC) {
    Write-Host "4. Building Windows Installer (.exe) via Inno Setup..." -ForegroundColor Cyan
    & $ISCC "$PSScriptRoot\windows\al_akkad_installer.iss"
    Write-Host "Installer created in dist\windows-installer\" -ForegroundColor Green
} else {
    Write-Host "Inno Setup not found at $ISCC. Release binary is ready at apps\flutter_app\build\windows\x64\runner\Release\" -ForegroundColor Yellow
}
