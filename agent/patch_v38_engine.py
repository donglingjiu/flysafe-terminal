#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v38_engine.py - 引擎两项 (v3.8)
  1) ws_bridge: bind 失败(10048 端口占用)时友好提示并退出, 不再甩 traceback
  2) 探测 log_tail 相关行(为 v3.9 失联复述降噪定位)
安全机制: 参数名校验 + 实现符号校验, 任何不符立即 fail-fast 不落笔。"""
import io, re, ast, sys

FP = "agent/diagnosis_engine.py"
src = io.open(FP, encoding="utf-8-sig").read()

m = re.search(r"def ws_bridge\(([^)]*)\):", src)
if not m:
    sys.exit("[X] 未找到 def ws_bridge(...) - 请贴出引擎中含 BRIDGE 的函数段")
args = m.group(2).strip()
for need in ("host", "port", "snapref"):
    if need not in args:
        sys.exit("[X] ws_bridge 参数与预期不同: (%s) - 请贴出该函数" % args)

nm = re.compile(r"\n(?=\S)").search(src, m.end())
end = nm.start() + 1 if nm else len(src)
seg = src[m.start():end]
for sym in ("WebSocketServer", "Client"):
    if sym not in seg:
        sys.exit("[X] ws_bridge 实现与预期不同(缺 %s), 请原样贴出:\n%s" % (sym, seg))

NEW = ("def ws_bridge(" + args + "):\n"
       "    \"\"\"WS 桥线程: bind 失败(端口占用/权限)友好提示并退出 (v3.8)\"\"\"\n"
       "    try:\n"
       "        srv = WebSocketServer((host, port), lambda ws: Client(ws, snapref))\n"
       "    except OSError as e:\n"
       "        print('[BRIDGE][X] 端口', port, '被占用或不可用:', e)\n"
       "        print('[BRIDGE][X] 处置: 先停旧引擎(taskkill /F /IM python.exe) 或换端口(--ws 5679); 桥不启动')\n"
       "        return\n"
       "    print('[BRIDGE] telemetry bridge on ws://%s:%s' % (host, port))\n"
       "    srv.serve_forever()\n\n")

src = src[:m.start()] + NEW + src[end:]
io.open(FP, "w", encoding="utf-8", newline="").write(src)
print("[OK] ws_bridge 已升级 v3.8 (10048 友好提示)")

f = io.open(FP, encoding="utf-8-sig")
ast.parse(f.read()); f.close()
print("[OK] strict parse OK")

print("\n--- log_tail 探测(为 v3.9 失联复述降噪, 请把下面输出贴回) ---")
for i, line in enumerate(io.open(FP, encoding="utf-8-sig").read().splitlines(), 1):
    if "log_tail" in line:
        print("%4d: %s" % (i, line.rstrip()))
