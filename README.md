# FlySafe Terminal - 现场主权终端

跨品牌智能设备（无人机/机器人）的失控归因诊断 + 现场分级接管 + 独立取证终端。

## 快速开始

    # 一键启动演示（模拟飞控 + 诊断引擎，弹两个窗口）
    .\tools\scripts\start_demo.ps1

    # 手动分窗口运行
    python agent\mock_vehicle.py --scenario gps_loss
    python agent\diagnosis_engine.py

## 故障剧情（--scenario）

| 剧情 | 模拟故障 | 诊断引擎预期输出 |
|------|---------|----------------|
| normal | 正常飞行 | STATUS: normal |
| gps_loss | 第6秒起 GPS 停发 | FAULT: sensor（置信度趋近100%） |
| comm_loss | 第6秒起心跳静默 | FAULT: communication（置信度趋近100%） |
| voltage_drop | 第6秒起电压骤降 | FAULT: power（置信度趋近100%） |

## 目录结构

- agent\      机载端 Python（模拟飞控 + 六类归因诊断引擎）
- lib\        地面终端 Flutter 代码（windows/linux/macos/android/ios/web 六平台）
- docs\       架构文档（权限六级模型等）
- tools\scripts\  PowerShell 工具脚本
