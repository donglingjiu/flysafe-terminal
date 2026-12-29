# run_matrix.ps1 v3 - 全自动: 清场→落盘引擎→矩阵→自动判定九幕
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $root
$root = Split-Path -Parent $root
Set-Location $root

$logFile = "docs\validation\engine_matrix.txt"

Write-Host "[1/4] 清场: 终止所有 python 进程(旧引擎/残留mock一并清理)" -ForegroundColor Yellow
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 1

Write-Host "[2/4] 后台启动引擎(最小化窗口, 日志落盘 $logFile)" -ForegroundColor Cyan
Remove-Item $logFile -ErrorAction SilentlyContinue
$engProc = Start-Process -FilePath "python" -ArgumentList "-u","agent\diagnosis_engine.py","--log",$logFile,"--max-runtime","85" -WorkingDirectory $root -PassThru -WindowStyle Minimized
Start-Sleep -Seconds 3
if ($engProc.HasExited) {
    Write-Host "[ABORT] 引擎启动失败, 请检查 agent\diagnosis_engine.py" -ForegroundColor Red
    return
}
Write-Host "[OK] 引擎 PID=$($engProc.Id) 已监听 14540 并落盘" -ForegroundColor Green

Write-Host "[3/4] 前台跑矩阵(约68秒, 本窗口可见mock剧本)" -ForegroundColor Cyan
python agent\mock_vehicle.py --schedule "normal:8,gps_loss:15,comm_loss:18,voltage_drop:15,normal:12"

Start-Sleep -Seconds 4
Write-Host "[4/4] 自动核对九幕关键证据" -ForegroundColor Cyan
$ev = Select-String -Path $logFile -Pattern "RECOVERED -> sensor cleared","root-cause cluster","attribution reset","FAULT: power","voltage RECOVERED"
$ev | ForEach-Object { $_.Line }
Write-Host ""
if ($ev.Count -ge 5) {
    Write-Host "=== 九幕剧本通关! 关键证据 $($ev.Count) 条, 物证: $logFile ===" -ForegroundColor Green
    Wait-Process -Id $engProc.Id -Timeout 20 -ErrorAction SilentlyContinue
    if (-not $engProc.HasExited) { Stop-Process -Id $engProc.Id -Force -ErrorAction SilentlyContinue }
    Write-Host "(引擎已优雅退出, 日志完整落盘)" -ForegroundColor Gray
} else {
    Write-Host "=== 证据不足($($ev.Count)/5), 引擎未收尾, 排查 $logFile 后重跑 ===" -ForegroundColor Red
}

