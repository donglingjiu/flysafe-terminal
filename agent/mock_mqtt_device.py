#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_mqtt_device.py v1 - 通用设备模拟器(M2.1): 模拟洗衣机电控板
  默认 UDP 模式: 0.25s 一包 JSON -> 127.0.0.1:14561 (配 --adapter udpjson)
  --mqtt 模式  : publish 到 --mqtt-host (真 MQTT 链路, 默认 broker.emqx.io 国内可达)
  遥测语义: hb=链路  motion=滚筒运动(liveness)  voltage_mv=电控板12V轨  roll_deg=滚筒晃动
剧本: --schedule "normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10"
"""
import time, json, socket, math, argparse
try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

T0 = time.time()


def seg_packet(t, seg):
    d = {"device": "washer-01", "ts": round(t, 1), "hb": 1}
    if seg == "normal":
        d["motion"] = 1
        d["voltage_mv"] = 11200 + int(60 * math.sin(t / 2.0))
        d["roll_deg"] = round(25 + 8 * math.sin(t / 1.5), 1)
    elif seg == "brownout":
        d["motion"] = 1
        d["voltage_mv"] = int(9300 + 250 * math.sin(t / 1.2))
        d["roll_deg"] = round(25 + 4 * math.sin(t / 2.5), 1)
    elif seg == "motion_stop":
        d["motion"] = 0
        d["voltage_mv"] = 11200
        d["roll_deg"] = 0.0
    elif seg == "comm_loss":
        return None
    return d


def main():
    p = argparse.ArgumentParser(description="mock appliance telemetry")
    p.add_argument("--schedule", default="normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10")
    p.add_argument("--mqtt", action="store_true")
    p.add_argument("--mqtt-host", default="broker.emqx.io")
    p.add_argument("--mqtt-port", type=int, default=1883)
    p.add_argument("--topic", default="flysafe/washer-01/telemetry")
    p.add_argument("--ip", default="127.0.0.1")
    p.add_argument("--port", type=int, default=14561)
    p.add_argument("--src", type=int, default=14562)
    args = p.parse_args()

    sock, cl = None, None
    if args.mqtt:
        if mqtt is None:
            print("[MOCK] paho-mqtt 未安装, 无法 MQTT 模式")
            return
        cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        cl.connect(args.mqtt_host, args.mqtt_port, keepalive=30)
        cl.loop_start()
        print("[MOCK] mqtt -> {}:{} topic={}".format(args.mqtt_host, args.mqtt_port, args.topic))
    else:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", args.src))
        print("[MOCK] udp -> {}:{} (src {})".format(args.ip, args.port, args.src))

    plan = []
    for part in args.schedule.split(","):
        name, _, dur = part.partition(":")
        plan.append((name.strip(), float(dur or 5)))
    print("[MOCK] plan: " + " -> ".join("{}({}s)".format(n, d) for n, d in plan))

    t_seg, last_print = 0.0, -9.0
    for name, dur in plan:
        print("[MOCK] >>> switch to {} (total {:.1f}s)".format(name, t_seg))
        t_end = t_seg + dur
        while time.time() - T0 < t_end:
            t = time.time() - T0
            d = seg_packet(t, name)
            if d is not None:
                payload = json.dumps(d).encode()
                if cl:
                    cl.publish(args.topic, payload)
                else:
                    sock.sendto(payload, (args.ip, args.port))
                if t - last_print >= 2.0:
                    print("[MOCK] [{:6.1f}s|{}] motion={} volt={}mV roll={}".format(
                        t, name, d.get("motion"), d.get("voltage_mv"), d.get("roll_deg")))
                    last_print = t
            else:
                if t - last_print >= 2.0:
                    print("[MOCK] t={:6.1f}s PACKET SILENT".format(t))
                    last_print = t
            time.sleep(0.25)
        t_seg = t_end
    print("[MOCK] plan finished")
    if cl:
        cl.loop_stop()


if __name__ == "__main__":
    main()
