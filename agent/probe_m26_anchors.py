#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_m26_anchors.py - 诊断页接线点实况 (M2.6-B 备料)
repr 打印精确空白: 按钮回调/WS 连接/引导卡/类名。"""
import io, re

FP = "lib/main.dart"
src = io.open(FP, encoding="utf-8-sig").read()
lines = src.splitlines()
print("(%d 行)" % len(lines))

print("\n=== A. 文件头部 import 区(前 20 行) ===")
for i, l in enumerate(lines[:20], 1):
    print("%4d: %r" % (i, l))

print("\n=== B. 页面/组件类名 ===")
for i, l in enumerate(lines, 1):
    if re.match(r"^class\s", l):
        print("%4d: %r" % (i, l))

print("\n=== C. 进入诊断按钮段(±300字符 repr) ===")
for m in re.finditer(r"进入诊断仪表盘", src):
    ln = src[:m.start()].count("\n") + 1
    print("--- 第%d行 ---" % ln)
    print(repr(src[max(0, m.start()-300):min(len(src), m.end()+300)]))

print("\n=== D. WS 连接相关行 ===")
for i, l in enumerate(lines, 1):
    if re.search(r"WebSocket|connect|ws5678|--ws|5678", l):
        print("%4d: %r" % (i, l.rstrip()))

print("\n=== E. 引导卡段(引擎未连接 ±600字符 repr) ===")
for m in re.finditer(r"引擎未连接", src):
    ln = src[:m.start()].count("\n") + 1
    print("--- 第%d行 ---" % ln)
    print(repr(src[max(0, m.start()-200):min(len(src), m.end()+600)]))

print("\n[OK] 探测完成, 请整段回传 (B轮接线的精确锚点)")
