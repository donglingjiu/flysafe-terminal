#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_vehicle.py - 模拟飞控 v4（剧情编排调度器）
新增:
  --schedule "normal:8,gps_loss:15,comm_loss:18,voltage_drop:15,normal:12"
      单进程按剧本顺序切换剧情, 每段限时自动切换, 进程不退出,
      遥测流无空洞, 引擎可输出干净的归因剧本
  --duration 15
      单剧情限时自动停止
  修复: comm_loss 静默期打印改用独立计数器节流(旧版会刷屏)
"""
import time
import math
import argparse
import socket
from pymavlink import mavutil

FAULT_T = 6.0  # 每段剧情内的故障注入时刻(秒)


class UDPSender:
    def __init__(self, sock, addr):
        self.sock = sock
        self.addr = addr

    def write(self, buf):
        self.sock.sendto(buf, self.addr)


class MockVehicle:
    def __init__(self, target_ip="127.0.0.1", target_port=14540,
                 src_port=14550, schedule=None):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", src_port))
        self.mav = mavutil.mavlink.MAVLink(
            UDPSender(self.sock, (target_ip, target_port)),
            srcSystem=1, srcComponent=1)
        self.schedule = schedule
        self.scenario = self.schedule[0][0]
        self.t_start = time.time()   # 进程总时钟
        self.t0 = self.t_start       # 当前剧情时钟

    def send_heartbeat(self):
        self.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_QUADROTOR,
            mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            0,
            mavutil.mavlink.MAV_STATE_ACTIVE)

    def send_attitude(self):
        t = time.time() - self.t0
        self.mav.attitude_send(
            int(t * 1000) & 0xFFFFFFFF,
            0.1 * math.sin(t),
            0.1 * math.sin(t * 1.3),
            0.2 * math.sin(t * 0.7),
            0, 0, 0)

    def send_position(self):
        t = time.time() - self.t0
        lat = int(39.9e7 + 2000 * math.sin(t * 0.3))
        lon = int(116.4e7 + 2000 * math.cos(t * 0.3))
        alt = 50000
        self.mav.global_position_int_send(
            int(t * 1000) & 0xFFFFFFFF,
            lat, lon, alt, alt - 10000,
            0, 0, 0,
            int(((t * 20) % 360) * 100) & 0xFFFF)

    def send_sys_status(self, voltage_mv):
        self.mav.sys_status_send(
            0x03, 0x03, 0x03,
            300,
            voltage_mv,
            -1,
            80,
            0, 0, 0, 0, 0, 0)

    def run(self):
        plan = " -> ".join("{}({})".format(s, "{:.0f}s".format(d) if d else "inf")
                           for s, d in self.schedule)
        print("[MOCK] plan: {}".format(plan))
        print("[MOCK] target 127.0.0.1:14540  (src port {})".format(self.sock.getsockname()[1]))
        seq = 0
        silent_seq = 0
        idx = 0
        try:
            while True:
                scen, dur = self.schedule[idx]
                if self.scenario != scen:
                    self.scenario = scen
                    self.t0 = time.time()
                    print("[MOCK] >>> switch to {}  (total {:.1f}s)".format(
                        scen, time.time() - self.t_start))
                t = time.time() - self.t0

                # 当前剧情限时到 -> 切下一段
                if dur is not None and t >= dur:
                    idx += 1
                    if idx >= len(self.schedule):
                        break
                    continue

                # 剧情: 通信全静默(心跳/GPS/姿态/电压全停)
                if self.scenario == "comm_loss" and t > FAULT_T:
                    silent_seq += 1
                    if silent_seq % 40 == 0:
                        print("[MOCK] t={:5.1f}s  HEARTBEAT SILENT".format(t))
                    time.sleep(0.05)
                    continue

                self.send_heartbeat()
                self.send_attitude()

                gps_ok = not (self.scenario == "gps_loss" and t > FAULT_T)
                if gps_ok:
                    self.send_position()

                volt = 11200
                if self.scenario == "voltage_drop" and t > FAULT_T:
                    volt = int(9200 + 300 * math.sin(t))
                self.send_sys_status(volt)

                if seq % 100 == 0:
                    state = "GPS-OK" if gps_ok else "GPS-LOST"
                    print("[MOCK] [{:>6.1f}s|{}] {}  volt={}mV".format(
                        time.time() - self.t_start, self.scenario, state, volt))
                seq += 1
                time.sleep(0.05)
        except KeyboardInterrupt:
            print("\n[MOCK] stopped cleanly: total={:.1f}s, {} cycles".format(
                time.time() - self.t_start, seq))
        finally:
            self.sock.close()
        print("[MOCK] plan finished")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Mock flight controller v4 (scenario scheduler)")
    p.add_argument("--scenario", default="normal",
                   choices=["normal", "gps_loss", "comm_loss", "voltage_drop"])
    p.add_argument("--schedule", default=None,
                   help='plan, e.g. "normal:8,gps_loss:15,comm_loss:18,voltage_drop:15,normal:12"')
    p.add_argument("--duration", type=float, default=None,
                   help="single-scenario auto stop after N seconds")
    p.add_argument("--port", type=int, default=14540)
    p.add_argument("--ip", default="127.0.0.1")
    p.add_argument("--srcport", type=int, default=14550)
    args = p.parse_args()

    if args.schedule:
        sched = []
        for part in args.schedule.split(","):
            name, _, d = part.strip().partition(":")
            sched.append((name, float(d) if d else None))
    elif args.duration:
        sched = [(args.scenario, args.duration)]
    else:
        sched = [(args.scenario, None)]

    MockVehicle(args.ip, args.port, src_port=args.srcport, schedule=sched).run()
