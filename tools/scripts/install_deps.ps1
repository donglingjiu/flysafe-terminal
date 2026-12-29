# install_deps.ps1 - 依赖检查（Windows PowerShell 5.1+ / 7+ 兼容）
Write-Host "[1/3] Python + pymavlink..." -ForegroundColor Cyan
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "  MISSING: python (need 3.9+)" -ForegroundColor Red
} else {
    python -m pip install --quiet --upgrade pip
    python -m pip install --quiet pymavlink
    python --version
    Write-Host "  OK" -ForegroundColor Green
}

Write-Host "[2/3] Flutter SDK..." -ForegroundColor Cyan
if (Get-Command flutter -ErrorAction SilentlyContinue) {
    flutter --version
    Write-Host "  OK (6 platforms: windows/linux/macos/web/android/ios)" -ForegroundColor Green
} else {
    Write-Host "  MISSING: https://docs.flutter.dev/get-started/install/windows" -ForegroundColor Yellow
}

Write-Host "[3/3] Docker (optional, for real SITL later)..." -ForegroundColor Cyan
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker --version
    Write-Host "  OK" -ForegroundColor Green
} else {
    Write-Host "  SKIP (demo uses mock_vehicle.py, no docker needed)" -ForegroundColor Yellow
}
