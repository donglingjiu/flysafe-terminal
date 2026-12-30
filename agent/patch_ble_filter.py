#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_ble_filter.py - 给 device_discovery.py 加 --ble-named-only 开关 (v3.7)
匿名 BLE 设备(办公环境动辄上百台)不再刷屏; 需要全量档案时不加开关即可。"""
import io, re

FP = "agent/device_discovery.py"
src = io.open(FP, encoding="utf-8-sig").read()

o1 = 'p.add_argument("--no-ble", action="store_true")'
n1 = (o1 + "\n    p.add_argument(\"--ble-named-only\", action=\"store_true\", "
          "help=\"BLE 只保留有名设备(降噪)\")")
o2 = "bl = [] if args.no_ble else discover_ble(args.ble)"
n2 = (o2 + "\n    if args.ble_named_only:\n"
          "        bl = [d for d in bl if d.get('name') not in ('(unknown)', '')]")

for o, n, tag in ((o1, n1, "arg"), (o2, n2, "filter")):
    if o not in src:
        raise SystemExit("[X] 未找到锚点({}), 文件可能已改动, 停止".format(tag))
    src = src.replace(o, n, 1)

io.open(FP, "w", encoding="utf-8", newline="").write(src)
print("[OK] --ble-named-only 已加入 device_discovery.py")
