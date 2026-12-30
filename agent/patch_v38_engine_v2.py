#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v38_engine_v2.py - 引擎体检+修复一体 (v3.8-r2)
修复 v1 手误: group(2) -> group(1);
流程: A.整体结构分析 -> B.ws_bridge实况 -> C.校验通过才落笔 -> D.log_tail探测"""
import io, re, ast, sys

FP = "agent/diagnosis_engine.py"
src = io.open(FP, encoding="utf-8-sig").read()
lines = src.splitlines()

print("=== 文件体检: %s | %d 行 | %d 字符 ===" % (FP, len(lines), len(src)))

print("\n--- A. 顶层结构(def/class/常量/import) ---")
for i, ln in enumerate(lines, 1):
    if re.match(r"^(def |class |@|[A-Z][A-Za-z0-9_]* *=|import |from )", ln):
        print("%4d: %s" % (i, ln.rstrip()))

m = re.search(r"def ws_bridge\(([^)]*)\):", src)
if not m:
    print("\n[X] 未找到 def ws_bridge - 桥可能用了别的名字, 请把 A 清单贴回")
    sys.exit(1)

nm = re.compile(r"\n(?=\S)").search(src, m.end())
end = nm.start() + 1 if nm else len(src)
seg = src[m.start():end]
print("\n--- B. ws_bridge 实况(第 %d-%d 行) ---" % (
    src[:m.start()].count("\n") + 1, src[:end].count("\n")))
print(seg.rstrip())

args = m.group(1).strip()                      # ← v1 手误修复处
need_ok = all(k in args for k in ("host", "port", "snapref"))
sym_ok = all(s in seg for s in ("WebSocketServer", "Client"))
print("\n--- C. 校验: args=(%s) | 参数齐全=%s | 符号匹配=%s ---" % (args, need_ok, sym_ok))

if need_ok and sym_ok:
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
    cand = src[:m.start()] + NEW + src[end:]
    try:
        ast.parse(cand)                        # 内存里先过语法关再落笔
    except SyntaxError as e:
        sys.exit("[X] 新代码语法校验失败, 不落笔: %s" % e)
    io.open(FP, "w", encoding="utf-8", newline="").write(cand)
    print("[OK] 10048 补丁已落笔(内存 strict parse 先行通过)")
else:
    print("[SKIP] 校验未过 - 只分析不修改; 请把 B 段实况原样贴回")

print("\n--- D. log_tail 探测(为 v3.9 失联复述降噪; 基于当前文件) ---")
cur = io.open(FP, encoding="utf-8-sig").read()
for i, ln in enumerate(cur.splitlines(), 1):
    if "log_tail" in ln:
        print("%4d: %s" % (i, ln.rstrip()))
