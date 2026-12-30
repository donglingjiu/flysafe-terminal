#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v38_engine_v3.py - 基于实况的精准补丁 (v3.8-r3)
只动一处: asyncio.run(main_ws()) 包上 try/except OSError(10048 友好提示)。
锚点必须唯一命中, 内存 strict parse 通过才落笔; 顺带为 v3.9 打印 logline 全文。"""
import io, re, ast, sys

FP = "agent/diagnosis_engine.py"
src = io.open(FP, encoding="utf-8-sig").read()

O = "    asyncio.run(main_ws())"
N = ("    try:\n"
     "        asyncio.run(main_ws())\n"
     "    except OSError as e:\n"
     "        print('[BRIDGE][X] 端口', port, '被占用或不可用:', e)\n"
     "        print('[BRIDGE][X] 处置: 先停旧引擎(taskkill /F /IM python.exe) 或换端口(--ws 5679); 桥不启动')\n"
     "        return")

c = src.count(O)
if c != 1:
    sys.exit("[X] 锚点命中 %d 次(预期 1), 不落笔" % c)
cand = src.replace(O, N, 1)
try:
    ast.parse(cand)
except SyntaxError as e:
    sys.exit("[X] 语法校验失败, 不落笔: %s" % e)
io.open(FP, "w", encoding="utf-8", newline="").write(cand)
print("[OK] 10048 精准补丁落笔(asyncio.run try/except)")

f = io.open(FP, encoding="utf-8-sig"); ast.parse(f.read()); f.close()
print("[OK] strict parse OK")

# ---- v3.9 备料: logline 全文 + 主循环里的调用上下文 ----
print("\n--- logline 全文(降噪落点) ---")
cur = io.open(FP, encoding="utf-8-sig").read()
lines = cur.splitlines()
for i, ln in enumerate(lines, 1):
    if ln.startswith("def logline"):
        print("\n".join("%4d: %s" % (j, l) for j, l in
              zip(range(i, min(i + 8, len(lines) + 1)), lines[i - 1:i + 7])))
        break
print("\n--- logline 调用处(主循环上下文) ---")
for i, ln in enumerate(lines, 1):
    if "logline(" in ln and not ln.startswith("def "):
        print("%4d: %s" % (i, ln.rstrip()))
