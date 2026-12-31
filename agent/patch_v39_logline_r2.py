#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v39_logline_r2.py - 段落级正则替换, 对空白/粘贴失真免疫 (v3.9-r2)
锚点只需 def logline(s): 存在; 整段替换为指纹降噪版;
repr 打印改前实况(精确空白一目了然); import re 智能补齐。"""
import io, re, ast, sys

FP = "agent/diagnosis_engine.py"
src = io.open(FP, encoding="utf-8-sig").read()

m = re.search(r"def logline\(s\):", src)
if not m:
    sys.exit("[X] 未找到 def logline(s): - 请贴 A 结构清单")
nm = re.compile(r"\n(?=\S)").search(src, m.end())
end = nm.start() + 1 if nm else len(src)
seg = src[m.start():end]
print("--- 改前 logline 实况(repr, 精确空白) 第%d-%d行 ---" % (
    src[:m.start()].count("\n") + 1, src[:end].count("\n")))
print(repr(seg))          # ← 手动版若有, 这里原形毕露; 请把这段贴回

NEW = ('_LAST_SIG = [None]  # 上一条入列行的模板指纹(数字归一)\n\n\n'
       'def logline(s):\n'
       '    """终端始终打印; 事件流(log_tail)只记模板转折, 复述不占位 (v3.9)"""\n'
       '    print(ts() + s)\n'
       '    sig = re.sub(r"[\\d.]+", "#", s)\n'
       '    if sig == _LAST_SIG[0]:\n'
       '        return\n'
       '    _LAST_SIG[0] = sig\n'
       '    SNAPSHOT["log_tail"] = (SNAPSHOT["log_tail"] + [s])[-12:]\n\n')

cand = src[:m.start()] + NEW + src[end:]
if not re.search(r"^import [^\n]*\bre\b", cand, re.M):   # 智能补 import re
    O1 = "import time, sys, json, threading, asyncio, argparse"
    if cand.count(O1) != 1:
        sys.exit("[X] import 锚点异常, 不落笔")
    cand = cand.replace(O1, O1 + ", re", 1)

try:
    ast.parse(cand)
except SyntaxError as e:
    sys.exit("[X] 语法校验失败, 不落笔: %s" % e)
io.open(FP, "w", encoding="utf-8", newline="").write(cand)
print("[OK] logline 段落级替换落笔 + 内存 strict parse 通过")
