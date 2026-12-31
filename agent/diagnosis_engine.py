#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagnosis_engine.py v3.5 = v3.4(WS桥+快照) + 通用接入层(Adapter)
  诊断核心(六类权重/相关性归因/恢复清账/置信度/优雅退出)逐字保留
  --adapter mavlink  : MAVLink  --connection udpin:127.0.0.1:14540
  --adapter udpjson  : JSON over UDP  --bind 127.0.0.1:14561
  --adapter mqtt     : JSON over MQTT  --mqtt-host broker.emqx.io --mqtt-topic 'flysafe/+/telemetry'
  统一事件: heartbeat / gps(=liveness) / voltage(mv) / attitude(rad)
"""
import time, sys, json, threading, asyncio, argparse, re
from protocol_adapter import make_adapter
try:
    import websockets
except ImportError:
    websockets = None

FAULT_KEYS = ["communication", "sensor", "power", "firmware", "interference", "logic"]
CORR_WINDOW, LINK_SYMPTOMS = 3.0, ["sensor"]
T0 = time.time()

SNAPSHOT = {"t": 0.0, "source": None, "hb_age_ms": None, "gps_age_ms": None,
            "voltage_mv": None, "roll_deg": 0.0, "pitch_deg": 0.0,
            "fault": None, "conf": 0.0, "symptoms": [], "log_tail": []}
WS_CLIENTS = set()


def ts():
    return "[{:6.1f}s]".format(time.time() - T0)


_LAST_SIG = [None]  # 上一条入列行的模板指纹(数字归一)


_LAST_SIG = [None]  # 上一条入列行的模板指纹(数字归一)


def logline(s):
    """终端始终打印; 事件流(log_tail)只记模板转折, 复述不占位 (v3.9)"""
    print(ts() + s)
    sig = re.sub(r"[\d.]+", "#", s)
    if sig == _LAST_SIG[0]:
        return
    _LAST_SIG[0] = sig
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

    try:
        asyncio.run(main_ws())
    except OSError as e:
        print('[BRIDGE][X] 端口', port, '被占用或不可用:', e)
        print('[BRIDGE][X] 处置: 先停旧引擎(taskkill /F /IM python.exe) 或换端口(--ws 5679); 桥不启动')
        return


class FaultDiagnosisEngine:
    def __init__(self, adapter, max_runtime=None):
        self.adapter = adapter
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

    def feed(self, etype, fields, now):
        if etype == "heartbeat":
            if self.hb_timeout_fired:
                logline("[DIAG] heartbeat RECOVERED -> attribution reset")
                self.reset_account()
            self.hb_timeout_fired = False
            self.last_heartbeat = now

        elif etype == "gps":
            self.gps_ever_seen = True
            if self.gps_lost_fired:
                logline("[DIAG] liveness stream RECOVERED -> sensor cleared")
                self.gps_lost_fired = False
                self.weights["sensor"] = 0.0
                self.trigger_times["sensor"] = None
            self.last_gps = now

        elif etype == "voltage":
            v = fields.get("mv")
            SNAPSHOT["voltage_mv"] = v
            if 0 < v < 10500:
                self.weights["power"] += 1.0
                self.trigger_times["power"] = now
                self._vd_n = getattr(self, "_vd_n", 0) + 1
                if self._vd_n % 10 == 1:
                    logline("[DIAG] voltage drop {}mV -> power +1".format(v))
            elif v >= 10500 and self.weights["power"] > 0:
                logline("[DIAG] voltage RECOVERED -> power cleared")
                self.weights["power"] = 0.0
                self.trigger_times["power"] = None

        elif etype == "attitude":
            roll = fields.get("roll_rad", 0.0)
            pitch = fields.get("pitch_rad", 0.0)
            SNAPSHOT["roll_deg"] = round(roll * 57.2958, 1)
            SNAPSHOT["pitch_deg"] = round(pitch * 57.2958, 1)
            if abs(roll) > 1.0 or abs(pitch) > 1.0:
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
        if not self.adapter.connect():
            return
        SNAPSHOT["source"] = self.adapter.name
        print(ts() + "[DIAG] monitoring via {} adapter... (Ctrl+C stop)".format(self.adapter.name))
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
                    logline("[DIAG] liveness stream lost >3s -> sensor +1")
                    self.gps_lost_fired = True

                for etype, fields in self.adapter.poll():
                    self.feed(etype, fields, now)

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
            self.adapter.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Fault diagnosis engine v3.5 (pluggable adapters)")
    p.add_argument("--adapter", default="mavlink", choices=["mavlink", "udpjson", "mqtt"])
    p.add_argument("--connection", default="udpin:127.0.0.1:14540")
    p.add_argument("--bind", default="127.0.0.1:14561")
    p.add_argument("--mqtt-host", default="broker.emqx.io")
    p.add_argument("--mqtt-port", type=int, default=1883)
    p.add_argument("--mqtt-topic", default="flysafe/+/telemetry")
    p.add_argument("--log", default=None)
    p.add_argument("--max-runtime", type=float, default=None)
    p.add_argument("--ws", type=int, default=None)
    args = p.parse_args()
    if args.log:
        sys.stdout = TeeWriter(args.log)
    if args.ws and websockets:
        threading.Thread(target=ws_bridge, args=(args.ws,), daemon=True).start()
        print(ts() + "[BRIDGE] telemetry bridge on ws://127.0.0.1:{}".format(args.ws))
    elif args.ws:
        print(ts() + "[BRIDGE] websockets 未安装, 桥未启动")
    FaultDiagnosisEngine(make_adapter(args), max_runtime=args.max_runtime).run()
