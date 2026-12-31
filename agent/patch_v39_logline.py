#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v39_logline.py - 失联复述不占事件流 (v3.9)
  1) import 追加 re
  2) logline 升级: 数字归一模板指纹, 相邻同模板只打印不入列
安全: 双锚点唯一命中 + 内存 ast.parse 通过才落笔。
顺带探测 protocol_adapter.py(为 UDP 14561 占用提示备料)。"""
import io, re, ast, sys

FP = "agent/diagnosis_engine.py"
src = io.open(FP, encoding="utf-8-sig").read()

O1 = "import time, sys, json, threading, asyncio, argparse"
N1 = "import time, sys, json, threading, asyncio, argparse, re"
O2 = ('def logline(s):\n'
      '    print(ts() + s)\n'
      '    SNAPSHOT["log_tail"] = (SNAPSHOT["log_tail"] + [s])[-12:]')
N2 = ('_LAST_SIG = [None]  # 上一条入列行的模板指纹(数字归一)\n\n\n'
      'def logline(s):\n'
      '    """终端始终打印; 事件流(log_tail)只记模板转折, 复述不占位 (v3.9)"""\n'
      '    print(ts() + s)\n'
      '    sig = re.sub(r"[\\d.]+", "#", s)\n'
      '    if sig == _LAST_SIG[0]:\n'
      '        return\n'
      '    _LAST_SIG[0] = sig\n'
      '    SNAPSHOT["log_tail"] = (SNAPSHOT["log_tail"] + [s])[-12:]')

for tag, (o, n) in zip(("import", "logline"), ((O1, N1), (O2, N2))):
    if src.count(o) != 1:
        sys.exit("[X] 锚点(%s)命中 %d 次(预期 1), 不落笔" % (tag, src.count(o)))
    src = src.replace(o, n, 1)

try:
    ast.parse(src)                        # 内存里先过语法关
except SyntaxError as e:
    sys.exit("[X] 语法校验失败, 不落笔: %s" % e)
io.open(FP, "w", encoding="utf-8", newline="").write(src)
print("[OK] logline 模板指纹降噪已落笔 + 内存 strict parse 通过")

f = io.open(FP, encoding="utf-8-sig"); ast.parse(f.read()); f.close()
print("[OK] strict parse OK")

print("\n--- protocol_adapter.py 体检(UDP 占用提示备料) ---")
try:
    pa = io.open("agent/protocol_adapter.py", encoding="utf-8-sig").read()
    plines = pa.splitlines()
    print("(%d 行)" % len(plines))
    print("-- 顶层结构 --")
    for i, ln in enumerate(plines, 1):
        if re.match(r"^(def |class |@|[A-Z][A-Za-z0-9_]* *=|import |from )", ln):
            print("%4d: %s" % (i, ln.rstrip()))
    print("-- bind/recvfrom 相关行 --")
    for i, ln in enumerate(plines, 1):
        if "bind" in ln or "recvfrom" in ln:
            print("%4d: %s" % (i, ln.rstrip()))
except FileNotFoundError:
    print("[X] 未找到 agent/protocol_adapter.py - 请确认文件名")
