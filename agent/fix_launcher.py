#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_launcher.py - systemEncoding->decoder 两处 + 插值一处"""
import io
FP = "lib/process_launcher_io.dart"
src = io.open(FP, encoding="utf-8").read()
if src.count(".transform(systemEncoding)") != 2:
    import sys; sys.exit("[X] 锚定 %d 处(预期2)" % src.count(".transform(systemEncoding)"))
src = src.replace(".transform(systemEncoding)", ".transform(systemEncoding.decoder)")
if src.count("'[ERR] ' + l.trim()") != 1:
    import sys; sys.exit("[X] 插值锚定 %d 处(预期1)" % src.count("'[ERR] ' + l.trim()"))
src = src.replace("'[ERR] ' + l.trim()", "'[ERR] ${l.trim()}'")
io.open(FP, "w", encoding="utf-8", newline="").write(src)
print("[OK] launcher 修复完成")
