# run_matrix.ps1 - 一键矩阵轮测(单进程剧情编排, 无遥测空洞)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $root
$root = Split-Path -Parent $root
Set-Location $root

Write-Host "matrix started. Watch the ENGINE window." -ForegroundColor Cyan
Write-Host "plan: normal:8 -> gps_loss:15 -> comm_loss:18 -> voltage_drop:15 -> normal:12" -ForegroundColor Gray

python agent\mock_vehicle.py --schedule "normal:8,gps_loss:15,comm_loss:18,voltage_drop:15,normal:12"

Write-Host "matrix done. Check engine timeline (see README)." -ForegroundColor Green
