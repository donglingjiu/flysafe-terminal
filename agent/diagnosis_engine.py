#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagnosis_engine.py v3.2 - 相关性归因 + 恢复清账 + 内部落盘 + 缓冲排空
  v3.2 关键修复: 主循环每轮【排空接收缓冲】(drain loop)
    旧版每 50ms 只消费 1 条消息(20条/s), 而mock生产80条/s, 4:1赤字导致:
      - UDP缓冲积压/溢出, 引擎处理的是数秒前的旧消息
      - 时间基准滞后 → 相关性合并窗口(±3s)失效 → root-cause cluster 永不触发
      - 恢复信号(电压恢复/GPS恢复)在积压中丢失 → 僵尸FAULT永不消账
    v3.2 每轮把缓冲区取空, 消费速度=生产速度, 时间基准恢复实时性
"""
import time
import sys
import argparse
from pymavlink import mavutil

FAULT_KEYS = ["communication", "sensor", "power", "firmware", "interference", "logic"]

CORR_WINDOW = 3.0
LINK_SYMPTOMS = ["sensor"]
T0 = time.time()


def ts():
    return "[{:6.1f}s]".format(time.time() - T0)


class TeeWriter:
    def __init__(self, filepath):
        self.terminal = sys.__stdout__
        self.log = open(filepath, "a", encoding="utf-8", buffering=1)

    def write(self, s):
        self.terminal.write(s)
        self.log.write(s)

    def flush(self):
        self.terminal.flush()
        self.log.flush()


class FaultDiagnosisEngine:
    def __init__(self, connection_string="udpin:127.0.0.1:14540", max_runtime=None):
        self.conn_str = connection_string
        self.weights = {k: 0.0 for k in FAULT_KEYS}
        self.trigger_times = {k: None for k in FAULT_KEYS}
        self.last_heartbeat = None
        self.last_gps = None
        self.gps_ever_seen = False
        self.hb_timeout_fired = False
        self.gps_lost_fired = False
        self.max_runtime = max_runtime

    def reset_account(self):
        self.weights = {k: 0.0 for k in FAULT_KEYS}
        self.trigger_times = {k: None for k in FAULT_KEYS}
        self.gps_lost_fired = False
        self.hb_timeout_fired = False

    def connect(self):
        try:
            self.conn = mavutil.mavlink_connection(self.conn_str)
            print(ts() + "[DIAG] listening on {} ...".format(self.conn_str))
            return True
        except Exception as e:
            print(ts() + "[DIAG] connect failed: {}".format(e))
            return False

    def feed(self, msg_type, msg, now):
        if msg_type == "HEARTBEAT":
            if self.hb_timeout_fired:
                print(ts() + "[DIAG] heartbeat RECOVERED -> attribution reset")
                self.reset_account()
            self.hb_timeout_fired = False
            self.last_heartbeat = now

        if msg_type == "GLOBAL_POSITION_INT":
            self.gps_ever_seen = True
            if self.gps_lost_fired:
                print(ts() + "[DIAG] GPS stream RECOVERED -> sensor cleared")
                self.gps_lost_fired = False
                self.weights["sensor"] = 0.0
                self.trigger_times["sensor"] = None
            self.last_gps = now

        if msg_type == "SYS_STATUS":
            v = msg.voltage_battery
            if 0 < v < 10500:
                self.weights["power"] += 1.0
                self.trigger_times["power"] = now
                print(ts() + "[DIAG] voltage drop {}mV -> power +1".format(v))
            elif v >= 10500 and self.weights["power"] > 0:
                print(ts() + "[DIAG] voltage RECOVERED -> power cleared")
                self.weights["power"] = 0.0
                self.trigger_times["power"] = None

        if msg_type == "ATTITUDE":
            if abs(msg.roll) > 1.0 or abs(msg.pitch) > 1.0:
                self.weights["sensor"] += 0.5
                self.trigger_times["sensor"] = now

    def diagnose(self):
        total = sum(self.weights.values())
        if total <= 0:
            return None, 0.0, []

        symptoms = []
        comm_t = self.trigger_times.get("communication")
        if comm_t is not None:
            for s in LINK_SYMPTOMS:
                st = self.trigger_times.get(s)
                if st is not None and abs(comm_t - st) <= CORR_WINDOW:
                    symptoms.append(s)

        if symptoms:
            merged = self.weights["communication"]
            for s in symptoms:
                merged += self.weights[s]
                self.weights[s] = 0.0
            self.weights["communication"] = merged
            total = sum(self.weights.values())

        conf = {k: v / total for k, v in self.weights.items()}
        top = max(conf.items(), key=lambda kv: kv[1])
        return top[0], top[1], symptoms

    def run(self):
        if not self.connect():
            return
        print(ts() + "[DIAG] monitoring... (Ctrl+C stop)")
        last_report = None
        try:
            while True:
                now = time.time()
                if self.max_runtime and now - T0 > self.max_runtime:
                    print(ts() + "[DIAG] max-runtime reached -> clean shutdown (log flushed)")
                    break

                if (self.last_heartbeat is not None
                        and not self.hb_timeout_fired
                        and now - self.last_heartbeat > 5.0):
                    self.weights["communication"] += 1.0
                    self.trigger_times["communication"] = now
                    print(ts() + "[DIAG] heartbeat TIMEOUT >5s -> communication +1")
                    self.hb_timeout_fired = True

                if (self.gps_ever_seen
                        and not self.gps_lost_fired
                        and now - self.last_gps > 3.0):
                    self.weights["sensor"] += 1.0
                    self.trigger_times["sensor"] = now
                    print(ts() + "[DIAG] GPS stream lost >3s -> sensor +1")
                    self.gps_lost_fired = True

                # ---- v3.2 核心修复: 排空接收缓冲(消费速度匹配生产速度) ----
                while True:
                    msg = self.conn.recv_match(blocking=False)
                    if msg is None:
                        break
                    self.feed(msg.get_type(), msg, now)
                # ------------------------------------------------------

                if last_report is None or now - last_report >= 2.0:
                    fault, conf, symptoms = self.diagnose()
                    if fault:
                        if symptoms:
                            print(ts() + "[DIAG] == FAULT: {:<14} confidence {:>6.1%}  [root-cause cluster, symptoms: {}] ==".format(
                                fault, conf, ",".join(symptoms)))
                        else:
                            print(ts() + "[DIAG] == FAULT: {:<14} confidence {:>6.1%} ==".format(fault, conf))
                    else:
                        print(ts() + "[DIAG] == STATUS: normal ==")
                    last_report = now
                time.sleep(0.05)
        except KeyboardInterrupt:
            print("\n[DIAG] stopped cleanly")
        finally:
            try:
                self.conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Fault diagnosis engine v3.2 (correlation + recovery + drain-loop)")
    p.add_argument("--connection", default="udpin:127.0.0.1:14540")
    p.add_argument("--max-runtime", type=float, default=None, help="秒, 到时优雅退出并关闭日志文件")
    p.add_argument("--log", default=None,
                   help="落盘文件(UTF-8行缓冲), 用 .txt 绕开 .gitignore 的 *.log 规则")
    args = p.parse_args()
    if args.log:
        sys.stdout = TeeWriter(args.log)
    FaultDiagnosisEngine(args.connection, max_runtime=args.max_runtime).run()

