#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_m26_wire.py - 一键拉起接线 (M2.6-B)
R1 import | R2 timer字段 | R3 initState定时刷新 | R4 WS ready吞异常+3s自动重连
R5 按钮async拉起 | R6 _autoLaunch顶层函数 | R7 进程面板
全部: 正则锚定 count==1 才落笔; 改前 repr 打印 _connect 全文备料。"""
import io, re, sys

FP = "lib/main.dart"
src = io.open(FP, encoding="utf-8-sig").read()

# ---- 备料: _connect() 全文 repr ----
m = re.search(r"void _connect\(\) \{", src)
if m:
    nm = re.compile(r"\n  \}").search(src, m.end())
    print("--- _connect() 全文(第%d行起, repr) ---" % (src[:m.start()].count("\n")+1))
    print(repr(src[m.start():nm.start()+3] if nm else "(未定界)"))
print("--- 501行上下文 ---")
for i, l in enumerate(src.splitlines(), 1):
    if "_connect)" in l:
        print("%4d: %r" % (i, l))

def sub1(tag, pat, new, src, is_re=False):
    if is_re:
        hits = pat.findall(src)
        if len(hits) != 1:
            sys.exit("[X] %s 锚定 %d 次(预期1), 不落笔" % (tag, len(hits)))
        return pat.sub(new, src, count=1)
    if src.count(pat) != 1:
        sys.exit("[X] %s 锚定 %d 次(预期1), 不落笔" % (tag, src.count(pat)))
    return src.replace(pat, new, 1)

# R1 import
src = sub1("R1-import",
    "import 'package:web_socket_channel/web_socket_channel.dart';",
    "import 'package:web_socket_channel/web_socket_channel.dart';\n"
    "import 'package:flutter/foundation.dart' show kIsWeb;\n"
    "import 'process_launcher.dart';", src)

# R2 timer 字段
src = sub1("R2-field", "  WebSocketChannel? _ch;",
    "  WebSocketChannel? _ch;\n  Timer? _procTimer;", src)

# R3 initState 定时刷新(面板实时)
src = sub1("R3-timer", "    _connect();",
    "    _connect();\n"
    "    if (!kIsWeb) {\n"
    "      _procTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {\n"
    "        if (mounted) setState(() {});\n"
    "      });\n"
    "    }", src)

# R4 WS ready 吞异常 + 3s 自动重连(修 unhandled + 一键拉起后自动连上)
src = sub1("R4-ws",
    re.compile(r"(final ch = WebSocketChannel\.connect\(Uri\.parse\('ws://127\.0\.0\.1:5678'\)\);)"),
    r"\1\n"
    r"    ch.ready.catchError((_) {});\n"
    r"    Future.delayed(const Duration(seconds: 3), () {\n"
    r"      if (mounted && _wsState != 'open') _connect();\n"
    r"    });", src, is_re=True)

# R5 按钮: push 前插拉起(async 化)
src = sub1("R5-button",
    re.compile(r": \(\) => Navigator\.push\("),
    ": () async {\n"
    "                  if (!kIsWeb) { _autoLaunch(device); }\n"
    "                  Navigator.push(", src, is_re=True)

# R6 顶层拉起函数
src = sub1("R6-fn", "class DeviceDetailPage extends StatelessWidget {",
    "Future<void> _autoLaunch(Device device) async {\n"
    "  final adapter = device.adapterHint ?? 'udpjson';\n"
    "  final err = await procStart('engine', [\n"
    "    'python', '-u', 'agent/diagnosis_engine.py', '--adapter', adapter, '--ws', '5678',\n"
    "  ]);\n"
    "  if (err != null) debugPrint('[LAUNCH] engine: ' + err);\n"
    "  if ((device.txt['board'] ?? '') == 'mock') {\n"
    "    await procStart('mock', [\n"
    "      'python', 'agent/mock_mqtt_device.py', '--schedule',\n"
    "      'normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10',\n"
    "    ]);\n"
    "  }\n"
    "}\n\n"
    "class DeviceDetailPage extends StatelessWidget {", src)

# R7 进程面板(引导卡后、事件流 Expanded 前)
PANEL = (
  "          if (!kIsWeb)\n"
  "            ...procSlots().map((s) => Container(\n"
  "                  margin: const EdgeInsets.only(top: 8),\n"
  "                  padding: const EdgeInsets.all(10),\n"
  "                  decoration: BoxDecoration(\n"
  "                      color: Colors.black87,\n"
  "                      borderRadius: BorderRadius.circular(8)),\n"
  "                  child: Column(\n"
  "                      crossAxisAlignment: CrossAxisAlignment.start,\n"
  "                      children: [\n"
  "                        Row(children: [\n"
  "                          Icon(\n"
  "                              s.running\n"
  "                                  ? Icons.play_circle\n"
  "                                  : Icons.stop_circle,\n"
  "                              size: 16,\n"
  "                              color: s.running\n"
  "                                  ? Colors.greenAccent\n"
  "                                  : Colors.grey),\n"
  "                          const SizedBox(width: 6),\n"
  "                          Text(\n"
  "                              '${s.label}: '\n"
  "                              '${s.running ? \"RUNNING\" : \"STOPPED\"}',\n"
  "                              style: const TextStyle(\n"
  "                                  fontSize: 12,\n"
  "                                  fontWeight: FontWeight.bold)),\n"
  "                          const Spacer(),\n"
  "                          if (s.running)\n"
  "                            GestureDetector(\n"
  "                                onTap: () => procStop(s.label),\n"
  "                                child: const Text('停止',\n"
  "                                    style: TextStyle(\n"
  "                                        fontSize: 12,\n"
  "                                        color: Colors.redAccent))),\n"
  "                        ]),\n"
  "                        const SizedBox(height: 4),\n"
  "                        Text(\n"
  "                            s.tail.isEmpty ? '(无输出)' : s.tail.join('\\n'),\n"
  "                            style: const TextStyle(\n"
  "                                fontFamily: 'monospace',\n"
  "                                fontSize: 10,\n"
  "                                color: Colors.white70)),\n"
  "                      ]),\n"
  "                )),\n")
src = sub1("R7-panel",
    re.compile(r"Expanded\(\r?\n\s+child: LayoutBuilder\("),
    PANEL + "Expanded(\n        child: LayoutBuilder(", src, is_re=True)

io.open(FP, "w", encoding="utf-8", newline="").write(src)
print("\n[OK] 七处接线全部落笔")
