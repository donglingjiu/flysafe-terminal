# build.ps1 - 构建生产版本 (v2: 修复cwd漂移到tools的问题)
param([string]$Target = 'apk')   # apk | web | windows | all

# 三层 Split-Path 回推项目根: tools\scripts -> tools -> 项目根
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $root
$root = Split-Path -Parent $root
Set-Location $root

Write-Host "building flutter target: $Target  (cwd=$PWD)" -ForegroundColor Cyan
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

$isMac = ($PSVersionTable.PSVersion.Major -ge 6) -and ($IsMacOS)
if ($isMac -and ($Target -eq 'all')) {
    flutter build ios --release
}
