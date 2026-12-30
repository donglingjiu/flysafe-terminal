#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_v38_ui2.py - Device.txt 过滤空键(修": None")"""
import io, sys
FP = "lib/main.dart"
src = io.open(FP, encoding="utf-8-sig").read()
O = ("        txt = ((j['txt'] ?? const {}) as Map)\n"
     "            .map((k, v) => MapEntry(k.toString(), v.toString()));")
N = ("        txt = ((j['txt'] ?? const {}) as Map)\n"
     "            .map((k, v) => MapEntry(k.toString(), v.toString()))\n"
     "            ..removeWhere((k, v) => k.isEmpty || v == 'null');")
if src.count(O) != 1:
    sys.exit("[X] 锚点命中 %d 次, 不落笔" % src.count(O))
io.open(FP, "w", encoding="utf-8", newline="").write(src.replace(O, N, 1))
print("[OK] txt 空键过滤已写入")
