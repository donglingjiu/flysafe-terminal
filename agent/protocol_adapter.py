#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
protocol_adapter.py v1 - 通用接入层 (M2.1)
统一遥测事件: ("heartbeat",{}) ("gps",{}) ("voltage",{"mv":int})
             ("attitude",{"roll_rad":f,"pitch_rad":f})
遥测 JSON 契约(udpjson/mqtt 共用):
  {"device":"washer-01","ts":12.3,"hb":1,"motion":1,"voltage_mv":11200,"roll_deg":0.5,"pitch_deg":-0.2}
  - 任何包 -> heartbeat(链路存活)
  - motion / gps_fix -> gps 事件(liveness 流, 语义=设备生命迹象)
  - voltage_mv -> voltage 事件(设备电控板供电轨, mV)
  - roll_deg/pitch_deg -> attitude 事件(自动转弧度)
"""
import json, math, socket, queue, time
from pymavlink import mavutil
try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

_T0 = time.time()


def _ts():
    return "[{:6.1f}s]".format(time.time() - _T0)


def json_to_events(d):
    ev = [("heartbeat", {})]
    if d.get("gps_fix") or d.get("motion"):
        ev.append(("gps", {}))
    mv = d.get("voltage_mv")
    if mv is not None:
        ev.append(("voltage", {"mv": int(mv)}))
    r, p = d.get("roll_deg"), d.get("pitch_deg")
    if r is not None or p is not None:
        ev.append(("attitude", {"roll_rad": math.radians(r or 0), "pitch_rad": math.radians(p or 0)}))
    return ev


class TelemetryAdapter:
    name = "base"

    def connect(self):
        return False

    def poll(self):
        return []

    def close(self):
        pass


class MavlinkAdapter(TelemetryAdapter):
    """MAVLink: 无人机/飞控(M0 已验证链路, 行为等价迁移)"""

    def __init__(self, conn_str):
        self.name = "mavlink"
        self.conn_str = conn_str
        self.conn = None

    def connect(self):
        try:
            self.conn = mavutil.mavlink_connection(self.conn_str)
            print(_ts() + "[ADP] mavlink listening on {} ...".format(self.conn_str))
            return True
        except Exception as e:
            print(_ts() + "[ADP] mavlink connect failed: {}".format(e))
            return False

    def poll(self):
        ev = []
        while True:
            m = self.conn.recv_match(blocking=False)
            if m is None:
                break
            t = m.get_type()
            if t == "HEARTBEAT":
                ev.append(("heartbeat", {}))
            elif t == "GLOBAL_POSITION_INT":
                ev.append(("gps", {}))
            elif t == "SYS_STATUS":
                ev.append(("voltage", {"mv": m.voltage_battery}))
            elif t == "ATTITUDE":
                ev.append(("attitude", {"roll_rad": m.roll, "pitch_rad": m.pitch}))
        return ev

    def close(self):
        if self.conn:
            try:
                self.conn.close()
            except Exception:
                pass


class UdpJsonAdapter(TelemetryAdapter):
    """JSON 遥测 over UDP: mock 设备 / 本地桥"""

    def __init__(self, ip, port):
        self.name = "udpjson"
        self.ip, self.port = ip, port
        self.sock = None

    def connect(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.bind((self.ip, self.port))
            self.sock.setblocking(False)
            print(_ts() + "[ADP] udpjson listening on {}:{}".format(self.ip, self.port))
            return True
        except Exception as e:
            print(_ts() + "[ADP] udpjson bind failed: {}".format(e))
            return False

    def poll(self):
        ev = []
        while True:
            try:
                data, _ = self.sock.recvfrom(65536)
            except BlockingIOError:
                break
            except Exception:
                break
            try:
                d = json.loads(data.decode("utf-8", "replace"))
            except Exception:
                continue
            ev.extend(json_to_events(d))
        return ev

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass


class MqttAdapter(TelemetryAdapter):
    """MQTT: ESPHome / Tasmota / 自定义设备(topic 支持 + 通配)"""

    def __init__(self, host, port, topic):
        self.name = "mqtt"
        self.host, self.port, self.topic = host, port, topic
        self.q = queue.Queue()
        self.cl = None

    def _on_msg(self, client, userdata, msg):
        try:
            self.q.put(json.loads(msg.payload.decode("utf-8", "replace")))
        except Exception:
            pass

    def connect(self):
        if mqtt is None:
            print(_ts() + "[ADP] paho-mqtt 未安装 (pip install paho-mqtt)")
            return False
        try:
            self.cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            self.cl.on_message = self._on_msg
            self.cl.connect_async(self.host, self.port, keepalive=30)
            self.cl.loop_start()
            self.cl.subscribe(self.topic)
            print(_ts() + "[ADP] mqtt {}:{} sub='{}'".format(self.host, self.port, self.topic))
            return True
        except Exception as e:
            print(_ts() + "[ADP] mqtt connect failed: {}".format(e))
            return False

    def poll(self):
        ev = []
        while True:
            try:
                d = self.q.get_nowait()
            except queue.Empty:
                break
            ev.extend(json_to_events(d))
        return ev

    def close(self):
        if self.cl:
            try:
                self.cl.loop_stop()
            except Exception:
                pass


def make_adapter(args):
    if args.adapter == "mavlink":
        return MavlinkAdapter(args.connection)
    if args.adapter == "udpjson":
        ip, _, port = args.bind.rpartition(":")
        return UdpJsonAdapter(ip or "127.0.0.1", int(port))
    if args.adapter == "mqtt":
        return MqttAdapter(args.mqtt_host, args.mqtt_port, args.mqtt_topic)
    raise ValueError("unknown adapter: " + args.adapter)
