# check_matrix.ps1 - 九幕证据分类判定(防单类海量命中淹没)
param([string]$LogFile = "docs\validation\engine_matrix.txt")
$patterns = [ordered]@{
    "1.症状清账(sensor cleared)"   = "RECOVERED -> sensor cleared"
    "2.相关性归因(cluster)"        = "root-cause cluster"
    "3.链路恢复重置(reset)"        = "attribution reset"
    "4.电源故障(power FAULT)"      = "FAULT: power"
    "5.电压恢复清账(voltage cleared)" = "voltage RECOVERED"
}
$pass = 0
foreach ($k in $patterns.Keys) {
    $n = (Select-String -Path $LogFile -Pattern $patterns[$k]).Count
    $ok = if ($n -ge 1) { "PASS" } else { "MISS" }
    if ($n -ge 1) { $pass++ }
    Write-Host ("[{0}] {1}: {2} 条" -f $ok, $k, $n) -ForegroundColor $(if ($n -ge 1) {"Green"} else {"Red"})
}
Write-Host ""
if ($pass -ge 5) {
    Write-Host "=== 五类证据齐备, 九幕剧本真通关! ($LogFile) ===" -ForegroundColor Green
} else {
    Write-Host "=== 缺 $((5 - $pass)) 类证据, 未通关 ===" -ForegroundColor Red
}
