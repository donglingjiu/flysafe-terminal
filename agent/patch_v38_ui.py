#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v38_ui.py - main.dart 八处精修 (v3.8), 每处替换必须恰好命中一次"""
import io, sys

FP = "lib/main.dart"
src = io.open(FP, encoding="utf-8-sig").read()

PATCHES = [
    # 1) Device 加 shortType getter(服务类型截短)
    ("  bool get isAnonymous => isBle && (name.isEmpty || name == '(unknown)');",
     "  bool get isAnonymous => isBle && (name.isEmpty || name == '(unknown)');\n"
     "  String get shortType => type.contains('._') ? type.split('.').first : type;"),
    # 2) 列表 tile 用 shortType
    (": Text('${d.type}   ${d.addr}:${d.port}'),",
     ": Text('${d.shortType}   ${d.addr}:${d.port}'),"),
    # 3) 详情页用 shortType
    ("if (!device.isBle) Text(device.type),",
     "if (!device.isBle) Text(device.shortType),"),
    # 4) 空态横幅灰色(等待快照不再冒充"正常绿")
    ("      color: faults ? Colors.red.shade700 : Colors.green.shade600,",
     "      color: _snap == null\n"
     "          ? Colors.grey.shade600\n"
     "          : (faults ? Colors.red.shade700 : Colors.green.shade600),"),
    # 5) 空态电压灰色
    ("    final vColor = (mv > 0 && mv < 10500) ? Colors.red : Colors.green;",
     "    final vColor = mv == 0\n"
     "        ? Colors.grey\n"
     "        : (mv < 10500 ? Colors.red : Colors.green);"),
    # 6) mqtt 设备按钮禁用+诚实文案
    ("                label: const Text('进入诊断仪表盘'),\n"
     "                onPressed: () => Navigator.push(",
     "                label: Text(device.adapterHint == 'mqtt'\n"
     "                    ? '进入诊断仪表盘 (mqtt 接入 M2.3+ 敬请期待)'\n"
     "                    : '进入诊断仪表盘'),\n"
     "                onPressed: device.adapterHint == 'mqtt'\n"
     "                    ? null\n"
     "                    : () => Navigator.push("),
    # 7) 诊断页加 _cmdHint getter
    ("  Widget _led(String label, num? ageMs) {",
     "  String get _cmdHint {\n"
     "    if (widget.adapterHint == 'udpjson') {\n"
     "      return 'python -u agent/diagnosis_engine.py --adapter udpjson --ws 5678\\n'\n"
     "          'python agent/mock_mqtt_device.py --schedule '\n"
     "          '\"normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10\"';\n"
     "    }\n"
     "    if (widget.adapterHint == 'mqtt') {\n"
     "      return '(M2.3+) ESPHome 设备经 MQTT 接入, 敬请期待';\n"
     "    }\n"
     "    return '(该设备暂无直接接入方案)';\n"
     "  }\n\n"
     "  Widget _led(String label, num? ageMs) {"),
    # 8) 诊断页"引擎未连接"引导卡(amber 底+可复制命令)
    ("        Expanded(\n          child: LayoutBuilder(builder: (c, box) {",
     "        if (_wsState != 'open' || _snap == null)\n"
     "          Card(\n"
     "            color: Colors.amber.shade50,\n"
     "            child: Padding(\n"
     "              padding: const EdgeInsets.all(10),\n"
     "              child: Column(\n"
     "                  crossAxisAlignment: CrossAxisAlignment.start,\n"
     "                  children: [\n"
     "                    Text('引擎未连接 (${widget.adapterHint})',\n"
     "                        style: const TextStyle(fontWeight: FontWeight.bold)),\n"
     "                    const SizedBox(height: 4),\n"
     "                    SelectableText(_cmdHint,\n"
     "                        style: const TextStyle(\n"
     "                            fontFamily: 'monospace', fontSize: 12)),\n"
     "                  ]),\n"
     "            ),\n"
     "          ),\n"
     "        Expanded(\n          child: LayoutBuilder(builder: (c, box) {"),
]

for i, (o, n) in enumerate(PATCHES, 1):
    c = src.count(o)
    if c != 1:
        sys.exit("[X] 补丁#%d 锚点命中 %d 次(预期 1), 停止不落笔" % (i, c))
    src = src.replace(o, n, 1)

io.open(FP, "w", encoding="utf-8", newline="").write(src)
print("[OK] 8 处补丁全部命中并写入")
