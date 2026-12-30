#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
device_discovery.py v1 - 设备发现层 (M2.2)
  mDNS/DNS-SD: zeroconf 浏览常见服务类型 + FLYSAFE 自定义 _flysafe._udp
  BLE:         bleak 被动扫描(可选, 失败/为空不阻塞)
  输出: 终端清单 + JSON 设备档案落盘(名称/地址/端口/固件/TXT=软硬件信息)
用法:
  python agent/device_discovery.py --mdns 8 --ble 6 --log docs\validation\inventory.txt
"""
import json, socket, time, argparse, asyncio, datetime, sys

MDNS_TYPES = [
    "_flysafe._udp.local.",          # FLYSAFE 遥测契约(udpjson)
    "_esphomelib._tcp.local.",       # ESPHome 固件设备
    "_home-assistant._tcp.local.",
    "_http._tcp.local.",             # 路由器/打印机/NAS web
    "_googlecast._tcp.local.",       # 电视/投屏
    "_airplay._tcp.local.",
    "_ipp._tcp.local.",              # 打印机
    "_workstation._tcp.local.",      # Windows/Samba 主机
    "_androidtvremote2._tcp.local.",
    "_spotify-connect._tcp.local.",
]


class Tee:
    def __init__(self, path):
        self.t = sys.__stdout__
        self.f = open(path, "a", encoding="utf-8", buffering=1)

    def write(self, s):
        self.t.write(s)
        self.f.write(s)

    def flush(self):
        self.t.flush()
        self.f.flush()


def diagnose_hint(stype, txt):
    if stype.startswith("_flysafe"):
        return True, "udpjson", "proto={}".format(txt.get("proto", "udpjson"))
    if stype.startswith("_esphomelib"):
        return True, "mqtt", "esphome->mqtt/ha"
    return False, None, None


def discover_mdns(seconds):
    from zeroconf import Zeroconf, ServiceBrowser
    found = {}

    class Listener:
        def add_service(self, zc, t, name):
            try:
                info = zc.get_service_info(t, name)
            except Exception:
                return
            if not info:
                return
            addrs = [socket.inet_ntoa(a) for a in info.addresses] if info.addresses else []
            txt = {}
            try:
                for k, v in (info.properties or {}).items():
                    kk = k.decode() if isinstance(k, bytes) else str(k)
                    vv = v.decode() if isinstance(v, bytes) else str(v)
                    txt[kk] = vv
            except Exception:
                pass
            found[(t, name)] = {
                "source": "mdns", "type": t,
                "name": name.split(".")[0],
                "fullname": name,
                "addr": addrs[0] if addrs else "?",
                "port": info.port,
                "txt": txt,
                "server": info.server or "",
            }

        def update_service(self, zc, t, name):
            pass

        def remove_service(self, zc, t, name):
            pass

    zc = Zeroconf()
    browsers = [ServiceBrowser(zc, t, Listener()) for t in MDNS_TYPES]
    time.sleep(seconds)
    try:
        for b in browsers:
            b.cancel()
        zc.close()
    except Exception:
        pass
    return list(found.values())


def discover_ble(seconds):
    try:
        from bleak import BleakScanner
    except ImportError:
        print("[BLE] bleak 未安装, 跳过 (pip install bleak)")
        return []
    async def _scan():
        try:
            return await BleakScanner.discover(timeout=seconds)
        except Exception as e:
            print("[BLE] 扫描失败({}), 跳过".format(e))
            return []
    try:
        devs = asyncio.run(_scan())
    except Exception as e:
        print("[BLE] 运行异常({}), 跳过".format(e))
        return []
    out = []
    for d in devs:
        out.append({
            "source": "ble",
            "name": d.name or "(unknown)",
            "addr": d.address,
            "rssi": getattr(d, "rssi", None),
            "uuids": list(getattr(d, "uuids", []) or [])[:6],
        })
    return out


def print_inventory(inv):
    print("== FLYSAFE 设备发现 (M2.2)  {} ==".format(inv["scanned_at"]))
    md = [d for d in inv["devices"] if d["source"] == "mdns"]
    bl = [d for d in inv["devices"] if d["source"] == "ble"]
    print("[mDNS] 浏览 {} 类服务 {}s, 发现 {} 台:".format(len(MDNS_TYPES), inv["mdns_seconds"], len(md)))
    for d in md:
        txt = " ".join("{}={}".format(k, v) for k, v in list(d["txt"].items())[:4])
        tag = "★可诊断({}|{})".format(d["adapter_hint"], d["hint_note"]) if d["diagnosable"] == "probable" else "档案"
        print("  + {:<26} {:<28} {:>15}:{:<5} {} [{}]".format(
            d["name"][:26], d["type"], d["addr"], d["port"], txt[:60], tag))
    print("[BLE] 扫描 {}s, 发现 {} 台:".format(inv["ble_seconds"], len(bl)))
    for d in bl:
        print("  + {:<22} {} rssi={} svc={}".format(d["name"][:22], d["addr"], d.get("rssi"), len(d.get("uuids") or [])))
    n = sum(1 for d in md if d["diagnosable"] == "probable")
    print("== 汇总: mDNS {} 台 / BLE {} 台, 可诊断 probable {} 台 ==".format(len(md), len(bl), n))


def main():
    p = argparse.ArgumentParser(description="FLYSAFE device discovery (M2.2)")
    p.add_argument("--mdns", type=float, default=8.0, help="mDNS 浏览秒数")
    p.add_argument("--ble", type=float, default=6.0, help="BLE 扫描秒数")
    p.add_argument("--no-ble", action="store_true")
    p.add_argument("--log", default=None, help="人类可读清单落盘(.txt)")
    p.add_argument("--json", default=None, help="JSON 档案落盘(.json)")
    args = p.parse_args()

    if args.log:
        sys.stdout = Tee(args.log)
    print("[DISC] 本机 IP: {}".format(socket.gethostbyname(socket.gethostname()) if socket.gethostname() else "?"))
    md = discover_mdns(args.mdns)
    bl = [] if args.no_ble else discover_ble(args.ble)

    devices = []
    for d in md:
        ok, hint, note = diagnose_hint(d["type"], d["txt"])
        d["diagnosable"] = "probable" if ok else "no"
        d["adapter_hint"] = hint
        d["hint_note"] = note
        devices.append(d)
    devices += bl

    inv = {
        "scanned_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mdns_seconds": args.mdns, "ble_seconds": 0 if args.no_ble else args.ble,
        "devices": devices,
    }
    print_inventory(inv)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(inv, f, ensure_ascii=False, indent=2)
        print("[DISC] JSON 档案: {}".format(args.json))
    if args.log:
        print("[DISC] 清单落盘: {}".format(args.log))


if __name__ == "__main__":
    main()
