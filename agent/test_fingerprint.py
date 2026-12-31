#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_fingerprint.py - 指纹归一语义离线验证 (v3.9)
复述(模板相同)应折叠, 转折(模板变化)应保留。"""
import re

def sig(s):
    return re.sub(r"[\d.]+", "#", s)

CASES = [
    # (行A, 行B, 预期同模板?)
    ("[DIAG] == STATUS: normal ==",
     "[DIAG] == STATUS: normal ==", True),                          # 每拍复述 -> 折叠
    ("[DIAG] == FAULT: communication confidence 85.3% ==",
     "[DIAG] == FAULT: communication confidence 98.2% ==", True),   # confidence 微变 -> 折叠
    ("[DIAG] == FAULT: communication confidence 85.3% ==",
     "[DIAG] heartbeat RECOVERED -> attribution reset", False),     # 转折 -> 保留
    ("[DIAG] voltage drop 9800mV -> power +1",
     "[DIAG] voltage drop 9500mV -> power +1", True),               # 同跌落事件 -> 折叠
]

ok = True
for a, b, expect in CASES:
    got = (sig(a) == sig(b))
    mark = "OK" if got == expect else "XX"
    if got != expect: ok = False
    print("[{}] {} | {}".format(mark, sig(a)[:46], sig(b)[:46]))
print("\n[{}] 指纹语义 {}".format("OK" if ok else "XX", "通过, 可以落笔" if ok else "有误, 停止"))
