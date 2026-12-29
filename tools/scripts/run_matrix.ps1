# run_matrix.ps1 v2 - 带引擎存活检查(防止无人接收的空跑)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $root
$root = Split-Path -Parent $root
Set-Location $root

# 检查1: 引擎必须已在运行(矩阵的归因剧本必须有人接收)
$eng = Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
       Where-Object { $_.CommandLine -match "diagnosis_engine" }
if (-not $eng) {
    Write-Host "[ABORT] diagnosis_engine.py 未在运行!" -ForegroundColor Red
    Write-Host "  请先在窗口A执行(带落盘):" -ForegroundColor Yellow
    Write-Host "  python -u agent\diagnosis_engine.py 2>&1 | Tee-Object docs\validation\engine_matrix.log" -ForegroundColor Yellow
    return
}
Write-Host "[OK] 引擎存活 PID=$($eng.ProcessId)" -ForegroundColor Green

# 检查2: 任何时候只允许一个 mock 发包(防止双mock并发污染归因)
$mocks = Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
         Where-Object { $_.CommandLine -match "mock_vehicle" }
if ($mocks) {
    Write-Host "[ABORT] 已有 mock_vehicle 在跑 PID: $($mocks.ProcessId -join ',')!" -ForegroundColor Red
    Write-Host "  请先 Ctrl+C 关闭它再跑矩阵" -ForegroundColor Yellow
    return
}
Write-Host "[OK] 无残留 mock" -ForegroundColor Green

Write-Host "matrix started. Watch the ENGINE window." -ForegroundColor Cyan
Write-Host "plan: normal:8 -> gps_loss:15 -> comm_loss:18 -> voltage_drop:15 -> normal:12" -ForegroundColor Gray

python agent\mock_vehicle.py --schedule "normal:8,gps_loss:15,comm_loss:18,voltage_drop:15,normal:12"

Write-Host "matrix done. 引擎日志已落盘 docs\validation\engine_matrix.log" -ForegroundColor Green
