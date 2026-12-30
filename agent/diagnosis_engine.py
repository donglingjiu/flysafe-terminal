#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagnosis_engine.py v3.4 = v3.3(相关性+恢复+drain+自退) + 内嵌遥测桥
  --ws 5678: 后台线程 10Hz 广播 JSON 快照(心跳龄/GPS龄/电压/姿态/诊断结论/日志尾)
  浏览器看到的 = 引擎看到的; FAULT横幅 = M0验证过的归因结论直通前端
"""
import time, sys, json, threading, asyncio, argparse
from pymavlink import mavutil
try:
    import websockets
except ImportError:
    websockets = None

FAULT_KEYS = ["communication", "sensor", "power", "firmware", "interference", "logic"]
CORR_WINDOW, LINK_SYMPTOMS = 3.0, ["sensor"]
T0 = time.time()

SNAPSHOT = {"t": 0.0, "hb_age_ms": None, "gps_age_ms": None,
            "voltage_mv": None, "roll_deg": 0.0, "pitch_deg": 0.0,
            "fault": None, "conf": 0.0, "symptoms": [], "log_tail": []}
WS_CLIENTS = set()


def ts():
    return "[{:6.1f}s]".format(time.time() - T0)


def logline(s):
    """打印 + 落快照日志尾(前端事件流)"""
    print(ts() + s)
    SNAPSHOT["log_tail"] = (SNAPSHOT["log_tail"] + [s])[-12:]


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


def ws_bridge(port):
    async def handler(ws):
        WS_CLIENTS.add(ws)
        try:
            await ws.wait_closed()
        finally:
            WS_CLIENTS.discard(ws)

    async def push_loop():
        while True:
            if WS_CLIENTS:
                data = json.dumps(SNAPSHOT, ensure_ascii=False)
                for c in list(WS_CLIENTS):
                    try:
                        await c.send(data)
                    except Exception:
                        WS_CLIENTS.discard(c)
            await asyncio.sleep(0.1)

    async def main_ws():
        async with websockets.serve(handler, "127.0.0.1", port):
            await push_loop()

    asyncio.run(main_ws())


class FaultDiagnosisEngine:
    def __init__(self, connection_string="udpin:127.0.0.1:14540", max_runtime=None):
        self.conn_str = connection_string
        self.max_runtime = max_runtime
        self.weights = {k: 0.0 for k in FAULT_KEYS}
        self.trigger_times = {k: None for k in FAULT_KEYS}
        self.last_heartbeat = None
        self.last_gps = None
        self.gps_ever_seen = False
        self.hb_timeout_fired = False
        self.gps_lost_fired = False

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
                logline("[DIAG] heartbeat RECOVERED -> attribution reset")
                self.reset_account()
            self.hb_timeout_fired = False
            self.last_heartbeat = now

        if msg_type == "GLOBAL_POSITION_INT":
            self.gps_ever_seen = True
            if self.gps_lost_fired:
                logline("[DIAG] GPS stream RECOVERED -> sensor cleared")
                self.gps_lost_fired = False
                self.weights["sensor"] = 0.0
                self.trigger_times["sensor"] = None
            self.last_gps = now

        if msg_type == "SYS_STATUS":
            v = msg.voltage_battery
            SNAPSHOT["voltage_mv"] = v
            if 0 < v < 10500:
                self.weights["power"] += 1.0
                self.trigger_times["power"] = now
                logline("[DIAG] voltage drop {}mV -> power +1".format(v))
            elif v >= 10500 and self.weights["power"] > 0:
                logline("[DIAG] voltage RECOVERED -> power cleared")
                self.weights["power"] = 0.0
                self.trigger_times["power"] = None

        if msg_type == "ATTITUDE":
            SNAPSHOT["roll_deg"] = round(msg.roll * 57.2958, 1)
            SNAPSHOT["pitch_deg"] = round(msg.pitch * 57.2958, 1)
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

                if (self.last_heartbeat is not None
                        and not self.hb_timeout_fired
                        and now - self.last_heartbeat > 5.0):
                    self.weights["communication"] += 1.0
                    self.trigger_times["communication"] = now
                    logline("[DIAG] heartbeat TIMEOUT >5s -> communication +1")
                    self.hb_timeout_fired = True

                if (self.gps_ever_seen
                        and not self.gps_lost_fired
                        and now - self.last_gps > 3.0):
                    self.weights["sensor"] += 1.0
                    self.trigger_times["sensor"] = now
                    logline("[DIAG] GPS stream lost >3s -> sensor +1")
                    self.gps_lost_fired = True

                while True:
                    msg = self.conn.recv_match(blocking=False)
                    if msg is None:
                        break
                    self.feed(msg.get_type(), msg, now)

                # 快照: 链路龄与诊断结论实时同步给前端
                SNAPSHOT["t"] = round(now - T0, 1)
                SNAPSHOT["hb_age_ms"] = int((now - self.last_heartbeat) * 1000) if self.last_heartbeat else None
                SNAPSHOT["gps_age_ms"] = int((now - self.last_gps) * 1000) if self.last_gps else None

                if last_report is None or now - last_report >= 2.0:
                    fault, conf, symptoms = self.diagnose()
                    SNAPSHOT["fault"] = fault
                    SNAPSHOT["conf"] = round(conf, 3)
                    SNAPSHOT["symptoms"] = symptoms
                    if fault:
                        if symptoms:
                            logline("[DIAG] == FAULT: {:<14} confidence {:>6.1%}  [root-cause cluster, symptoms: {}] ==".format(
                                fault, conf, ",".join(symptoms)))
                        else:
                            logline("[DIAG] == FAULT: {:<14} confidence {:>6.1%} ==".format(fault, conf))
                    else:
                        logline("[DIAG] == STATUS: normal ==")
                    last_report = now

                if self.max_runtime and now - T0 > self.max_runtime:
                    print(ts() + "[DIAG] max-runtime reached -> clean shutdown (log flushed)")
                    break
                time.sleep(0.05)
        except KeyboardInterrupt:
            print("\n[DIAG] stopped cleanly")
        finally:
            try:
                self.conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Fault diagnosis engine v3.4 (built-in telemetry bridge)")
    p.add_argument("--connection", default="udpin:127.0.0.1:14540")
    p.add_argument("--log", default=None)
    p.add_argument("--max-runtime", type=float, default=None)
    p.add_argument("--ws", type=int, default=None, help="WS 广播端口(如 5678), 浏览器仪表盘数据源")
    args = p.parse_args()
    if args.log:
        sys.stdout = TeeWriter(args.log)
    if args.ws and websockets:
        threading.Thread(target=ws_bridge, args=(args.ws,), daemon=True).start()
        print(ts() + "[BRIDGE] telemetry bridge on ws://127.0.0.1:{}".format(args.ws))
    elif args.ws:
        print(ts() + "[BRIDGE] websockets 未安装, 桥未启动 (pip install websockets)")
    FaultDiagnosisEngine(args.connection, max_runtime=args.max_runtime).run()
