#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
device_discovery.py v1 - 璁惧鍙戠幇灞?(M2.2)
  mDNS/DNS-SD: zeroconf 娴忚甯歌鏈嶅姟绫诲瀷 + FLYSAFE 鑷畾涔?_flysafe._udp
  BLE:         bleak 琚姩鎵弿(鍙€? 澶辫触/涓虹┖涓嶉樆濉?
  杈撳嚭: 缁堢娓呭崟 + JSON 璁惧妗ｆ钀界洏(鍚嶇О/鍦板潃/绔彛/鍥轰欢/TXT=杞‖浠朵俊鎭?
鐢ㄦ硶:
  python agent/device_discovery.py --mdns 8 --ble 6 --log docs/validation/inventory.txt
"""
import json, socket, time, argparse, asyncio, datetime, sys

MDNS_TYPES = [
    "_flysafe._udp.local.",          # FLYSAFE 閬ユ祴濂戠害(udpjson)
    "_esphomelib._tcp.local.",       # ESPHome 鍥轰欢璁惧
    "_home-assistant._tcp.local.",
    "_http._tcp.local.",             # 璺敱鍣?鎵撳嵃鏈?NAS web
    "_googlecast._tcp.local.",       # 鐢佃/鎶曞睆
    "_airplay._tcp.local.",
    "_ipp._tcp.local.",              # 鎵撳嵃鏈?    "_workstation._tcp.local.",      # Windows/Samba 涓绘満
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
        print("[BLE] bleak 鏈畨瑁? 璺宠繃 (pip install bleak)")
        return []
    async def _scan():
        try:
            return await BleakScanner.discover(timeout=seconds)
        except Exception as e:
            print("[BLE] 鎵弿澶辫触({}), 璺宠繃".format(e))
            return []
    try:
        devs = asyncio.run(_scan())
    except Exception as e:
        print("[BLE] 杩愯寮傚父({}), 璺宠繃".format(e))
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
    print("== FLYSAFE 璁惧鍙戠幇 (M2.2)  {} ==".format(inv["scanned_at"]))
    md = [d for d in inv["devices"] if d["source"] == "mdns"]
    bl = [d for d in inv["devices"] if d["source"] == "ble"]
    print("[mDNS] 娴忚 {} 绫绘湇鍔?{}s, 鍙戠幇 {} 鍙?".format(len(MDNS_TYPES), inv["mdns_seconds"], len(md)))
    for d in md:
        txt = " ".join("{}={}".format(k, v) for k, v in list(d["txt"].items())[:4])
        tag = "鈽呭彲璇婃柇({}|{})".format(d["adapter_hint"], d["hint_note"]) if d["diagnosable"] == "probable" else "妗ｆ"
        print("  + {:<26} {:<28} {:>15}:{:<5} {} [{}]".format(
            d["name"][:26], d["type"], d["addr"], d["port"], txt[:60], tag))
    print("[BLE] 鎵弿 {}s, 鍙戠幇 {} 鍙?".format(inv["ble_seconds"], len(bl)))
    for d in bl:
        print("  + {:<22} {} rssi={} svc={}".format(d["name"][:22], d["addr"], d.get("rssi"), len(d.get("uuids") or [])))
    n = sum(1 for d in md if d["diagnosable"] == "probable")
    print("== 姹囨€? mDNS {} 鍙?/ BLE {} 鍙? 鍙瘖鏂?probable {} 鍙?==".format(len(md), len(bl), n))


def main():
    p = argparse.ArgumentParser(description="FLYSAFE device discovery (M2.2)")
    p.add_argument("--mdns", type=float, default=8.0, help="mDNS 娴忚绉掓暟")
    p.add_argument("--ble", type=float, default=6.0, help="BLE 鎵弿绉掓暟")
    p.add_argument("--no-ble", action="store_true")
    p.add_argument("--ble-named-only", action="store_true", help="BLE 只保留有名设备(降噪)")
    p.add_argument("--log", default=None, help="浜虹被鍙娓呭崟钀界洏(.txt)")
    p.add_argument("--json", default=None, help="JSON 妗ｆ钀界洏(.json)")
    args = p.parse_args()

    if args.log:
        sys.stdout = Tee(args.log)
    print("[DISC] 鏈満 IP: {}".format(socket.gethostbyname(socket.gethostname()) if socket.gethostname() else "?"))
    md = discover_mdns(args.mdns)
    bl = [] if args.no_ble else discover_ble(args.ble)
    if args.ble_named_only:
        bl = [d for d in bl if d.get('name') not in ('(unknown)', '')]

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
        print("[DISC] JSON 妗ｆ: {}".format(args.json))
    if args.log:
        print("[DISC] 娓呭崟钀界洏: {}".format(args.log))


if __name__ == "__main__":
    main()
