#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_device_broadcaster.py v1 - mDNS 模拟设备广播器 (M2.2 验收)
注册 4 台模拟设备(保持运行), 供 device_discovery.py 扫描:
  flysafe-washer-01  _esphomelib._tcp  board/version/mac  (ESPHome 洗衣机)
  flysafe-plug-02    _esphomelib._tcp  board/version/mac  (智能插座)
  flysafe-gateway    _http._tcp        version            (网关 web, 仅档案)
  washer-01-telem    _flysafe._udp     proto=udpjson      (M2.1 遥测契约)
Ctrl+C 停止(自动注销)。首次运行若弹防火墙授权窗请允许。
"""
import socket, time
from zeroconf import Zeroconf, ServiceInfo


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


ip = local_ip()
ipb = socket.inet_aton(ip)
zc = Zeroconf()
infos = [
    ServiceInfo("_esphomelib._tcp.local.", "flysafe-washer-01._esphomelib._tcp.local.",
                port=8266,
                properties={"board": "esp32dev", "version": "2026.12.0",
                            "mac": "AA:BB:CC:DD:EE:01", "friendly_name": "washer-01"},
                server="flysafe-washer-01.local.", addresses=[ipb]),
    ServiceInfo("_esphomelib._tcp.local.", "flysafe-plug-02._esphomelib._tcp.local.",
                port=8266,
                properties={"board": "esp8266", "version": "2026.12.0",
                            "mac": "AA:BB:CC:DD:EE:02"},
                server="flysafe-plug-02.local.", addresses=[ipb]),
    ServiceInfo("_http._tcp.local.", "flysafe-gateway._http._tcp.local.",
                port=80,
                properties={"version": "0.3.1", "path": "/"},
                server="flysafe-gateway.local.", addresses=[ipb]),
    ServiceInfo("_flysafe._udp.local.", "washer-01-telem._flysafe._udp.local.",
                port=14561,
                properties={"proto": "udpjson", "device": "washer-01", "board": "mock"},
                server="washer-01-telem.local.", addresses=[ipb]),
]
print("[BC] 本机 IP: {}".format(ip))
for i in infos:
    zc.register_service(i)
    print("[BC] registered: {}".format(i.name))
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n[BC] unregistering...")
    for i in infos:
        zc.unregister_service(i)
    zc.close()
    print("[BC] bye")
