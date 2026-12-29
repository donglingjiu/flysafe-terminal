#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagnosis_engine.py - 失控归因诊断引擎
监听 MAVLink UDP 遥测流 -> 六类故障归因 -> 每2秒输出置信度
  python diagnosis_engine.py --connection udpin:127.0.0.1:14540
"""
import time
import argparse
from pymavlink import mavutil

FAULT_KEYS = ["communication", "sensor", "power", "firmware", "interference", "logic"]


class FaultDiagnosisEngine:
    def __init__(self, connection_string="udpin:127.0.0.1:14540"):
        self.conn_str = connection_string
        self.weights = {k: 0.0 for k in FAULT_KEYS}
        self.last_heartbeat = None
        self.last_gps = None
        self.gps_ever_seen = False
        self.hb_timeout_fired = False
        self.gps_lost_fired = False

    def connect(self):
        try:
            self.conn = mavutil.mavlink_connection(self.conn_str)
            print("[DIAG] listening on {} ...".format(self.conn_str))
            return True
        except Exception as e:
            print("[DIAG] connect failed: {}".format(e))
            return False

    def feed(self, msg_type, msg, now):
        if msg_type == "HEARTBEAT":
            if self.hb_timeout_fired:
                print("[DIAG] heartbeat RECOVERED")
            self.hb_timeout_fired = False
            self.last_heartbeat = now

        if msg_type == "GLOBAL_POSITION_INT":
            self.gps_ever_seen = True
            if self.gps_lost_fired:
                print("[DIAG] GPS stream RECOVERED")
            self.gps_lost_fired = False
            self.last_gps = now

        if msg_type == "SYS_STATUS":
            v = msg.voltage_battery
            if 0 < v < 10500:
                self.weights["power"] += 1.0
                print("[DIAG] voltage drop {}mV -> power +1".format(v))

        if msg_type == "ATTITUDE":
            if abs(msg.roll) > 1.0 or abs(msg.pitch) > 1.0:
                self.weights["sensor"] += 0.5

    def diagnose(self):
        total = sum(self.weights.values())
        if total <= 0:
            return None, 0.0
        conf = {k: v / total for k, v in self.weights.items()}
        return max(conf.items(), key=lambda kv: kv[1])

    def run(self):
        if not self.connect():
            return
        print("[DIAG] monitoring... (Ctrl+C stop)")
        last_report = 0.0
        try:
            while True:
                now = time.time()

                # 心跳超时独立检测（静默时没有消息进来，必须主循环侧检查）
                if (self.last_heartbeat is not None
                        and not self.hb_timeout_fired
                        and now - self.last_heartbeat > 5.0):
                    self.weights["communication"] += 1.0
                    print("[DIAG] heartbeat TIMEOUT >5s -> communication +1")
                    self.hb_timeout_fired = True

                # GPS 流中断独立检测
                if (self.gps_ever_seen
                        and not self.gps_lost_fired
                        and now - self.last_gps > 3.0):
                    self.weights["sensor"] += 1.0
                    print("[DIAG] GPS stream lost >3s -> sensor +1")
                    self.gps_lost_fired = True

                msg = self.conn.recv_match(blocking=False)
                if msg is not None:
                    self.feed(msg.get_type(), msg, now)

                if now - last_report >= 2.0:
                    fault, conf = self.diagnose()
                    if fault:
                        print("[DIAG] == FAULT: {:<14} confidence {:>6.1%} ==".format(fault, conf))
                    else:
                        print("[DIAG] == STATUS: normal ==")
                    last_report = now
                time.sleep(0.05)
        except KeyboardInterrupt:
            print("\n[DIAG] stopped")
        finally:
            try:
                self.conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Fault diagnosis engine (MAVLink)")
    p.add_argument("--connection", default="udpin:127.0.0.1:14540")
    args = p.parse_args()
    FaultDiagnosisEngine(args.connection).run()
