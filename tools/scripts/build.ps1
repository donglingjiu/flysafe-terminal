# build.ps1 - 构建生产版本
param([string]$Target = 'apk')   # apk | web | windows | all

Set-Location (Join-Path (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)) '.')
Write-Host "building flutter target: $Target" -ForegroundColor Cyan

flutter pub get

if ($Target -eq 'apk' -or $Target -eq 'all') {
    flutter build apk --release
    Write-Host "APK: build\app\outputs\flutter-apk\app-release.apk" -ForegroundColor Green
}
if ($Target -eq 'web' -or $Target -eq 'all') {
    flutter build web --release
    Write-Host "Web: build\web" -ForegroundColor Green
}
if ($Target -eq 'windows' -or $Target -eq 'all') {
    flutter build windows --release
    Write-Host "Win: build\windows\x64\runner\Release\" -ForegroundColor Green
}

# iOS 仅在 macOS 上执行（PowerShell 5.1 无 $IsMacOS，用版本号判断兼容）
$isMac = ($PSVersionTable.PSVersion.Major -ge 6) -and ($IsMacOS)
if ($isMac -and ($Target -eq 'all')) {
    flutter build ios --release
}
