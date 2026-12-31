#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_m26_wire_v2.py - 一键拉起接线 v2
R1 import | R2 timer字段 | R3 initState定时刷新 | R4 WS ready吞异常+3s重连(闪退修复!)
R5 按钮async拉起(? null锚定) | R6 _autoLaunch | R7 进程面板 | R8 WS诊断插桩"""
import io, re, sys

FP = "lib/main.dart"
src = io.open(FP, encoding="utf-8-sig").read()

# 备料: listen 回调段 repr(诊断插桩位置核对)
m = re.search(r"ch\.stream\.listen", src)
if m:
    seg = src[m.start():m.start()+520]
    print("--- listen 回调段 repr ---")
    print(repr(seg))

def sub1(tag, pat, new, src, is_re=False):
    if is_re:
        n = len(pat.findall(src))
        if n != 1:
            sys.exit("[X] %s 锚定 %d 次(预期1), 不落笔" % (tag, n))
        return pat.sub(new, src, count=1)
    c = src.count(pat)
    if c != 1:
        sys.exit("[X] %s 锚定 %d 次(预期1), 不落笔" % (tag, c))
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

# R4 WS ready 吞异常 + 3s 自动重连
src = sub1("R4-ws",
    re.compile(r"(final ch = WebSocketChannel\.connect\(Uri\.parse\('ws://127\.0\.0\.1:5678'\)\);)"),
    r"\1\n"
    r"    ch.ready.catchError((_) {});\n"
    r"    Future.delayed(const Duration(seconds: 3), () {\n"
    r"      if (mounted && _wsState != 'open') _connect();\n"
    r"    });", src, is_re=True)

# R5 按钮 async 拉起(? null 上下文锁定 probable 按钮三元)
src = sub1("R5-button",
    re.compile(r"(\? null\r?\n\s+): \(\) => Navigator\.push\("),
    r"\1: () async {\n"
    r"                  if (!kIsWeb) { _autoLaunch(device); }\n"
    r"                  Navigator.push(", src, is_re=True)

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

# R8 WS 诊断插桩(回调开头打印帧类型/前120字符, 定位 connecting 停滞)
src = sub1("R8-dbg", re.compile(r"\(msg\) \{"),
    "(msg) {\n"
    "        // ignore: avoid_print\n"
    "        print('[WS][DBG] ' + (msg is String\n"
    "            ? 'S[' + msg.substring(0, msg.length.clamp(0, 120)) + ']'\n"
    "            : 'T=' + msg.runtimeType.toString()));", src, is_re=True)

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
print("\n[OK] 八处接线全部落笔")
