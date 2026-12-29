# start_demo.ps1 - 一键启动: 模拟飞控 + 诊断引擎
$root = Split-Path -Parent $MyInvocation.MyCommand.Path   # tools\scripts
$root = Split-Path -Parent $root                          # tools
$root = Split-Path -Parent $root                          # 项目根
Set-Location $root

Write-Host "start demo: mock_vehicle + diagnosis_engine" -ForegroundColor Cyan
Start-Process cmd -ArgumentList "/k", "python agent\mock_vehicle.py --scenario gps_loss"
Start-Sleep -Seconds 2
Start-Process cmd -ArgumentList "/k", "python agent\diagnosis_engine.py"
Write-Host "OK. Watch window#2: after t=6s expect FAULT sensor ->100%" -ForegroundColor Green
