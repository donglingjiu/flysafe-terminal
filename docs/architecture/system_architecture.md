# 系统架构

## 双端五层

~~~mermaid
flowchart LR
    subgraph A [机载端 Safety Agent]
        A1[协议解析 MAVLink/ROS2]
        A2[遥测聚合与黑匣子]
        A3[指令仲裁与预授权]
    end

    subgraph B [地面端 现场主权终端]
        B1[连接层 USB/BLE/WiFi/U盘]
        B2[诊断层 失控归因引擎]
        B3[接管层 T0-T4五级授权]
        B4[取证层 独立黑匣子]
        B5[管理层 主权与机队台账]
    end

    A1 <--> B1
    A2 --> B4
    A3 --> B3
~~~

## 协议双栈

| 协议 | 用途 | 许可 | 平台支持 |
|------|------|------|---------|
| MAVLink v2 | 无人机核心 | MIT | Android/iOS/桌面 全支持 |
| ROS2 / VDA5050 | 机器人车队 | 开源 | 官方 ROS2 包 |
