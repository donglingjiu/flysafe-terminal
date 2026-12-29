#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_vehicle.py - 模拟飞控 v2（原生UDP发送 + pymavlink打包器分离）
  架构: MAVLink打包器(*_send) -> UDPSender.write(buf) -> 原生socket.sendto
  本地源端口 14550（--srcport 可改），目标 127.0.0.1:14540（引擎监听端口）
  修复: pymavlink 的 udpout 模式会把目标端口绑定为本地源端口(0.0.0.0:14540)，
        与引擎的 udpin:14540 冲突导致 WinError 10048。
        v2 改用原生socket指定独立源端口，与引擎端口彻底解耦，
        启动顺序不再敏感。

  用法:
    python mock_vehicle.py --scenario normal         正常飞行
    python mock_vehicle.py --scenario gps_loss       第6秒起GPS停发(传感器故障)
    python mock_vehicle.py --scenario comm_loss      第6秒起全静默(通信故障)
    python mock_vehicle.py --scenario voltage_drop   第6秒起电压骤降(动力故障)
"""
import time
import math
import argparse
import socket
from pymavlink import mavutil

FAULT_T = 6.0  # 故障注入时刻(秒)


class UDPSender:
    """pymavlink 打包器的输出对象: 只要求实现 write(buf) 方法"""

    def __init__(self, sock, addr):
        self.sock = sock
        self.addr = addr

    def write(self, buf):
        self.sock.sendto(buf, self.addr)


class MockVehicle:
    def __init__(self, target_ip="127.0.0.1", target_port=14540,
                 src_port=14550, scenario="normal"):
        # 原生UDP socket: 本地绑定14550(源端口), 完全不碰引擎的14540
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", src_port))
        # MAVLink打包器: 所有 *_send() 最终调用 UDPSender.write() 发包
        self.mav = mavutil.mavlink.MAVLink(
            UDPSender(self.sock, (target_ip, target_port)),
            srcSystem=1, srcComponent=1)
        self.scenario = scenario
        self.t0 = time.time()

    def elapsed(self):
        return time.time() - self.t0

    def send_heartbeat(self):
        self.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_QUADROTOR,
            mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            0,
            mavutil.mavlink.MAV_STATE_ACTIVE)

    def send_attitude(self):
        t = self.elapsed()
        self.mav.attitude_send(
            int(t * 1000) & 0xFFFFFFFF,
            0.1 * math.sin(t),
            0.1 * math.sin(t * 1.3),
            0.2 * math.sin(t * 0.7),
            0, 0, 0)

    def send_position(self):
        t = self.elapsed()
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
        print("[MOCK] scenario={} -> {}:{}  (src port {}, fault at t={:.0f}s, Ctrl+C stop)".format(
            self.scenario, "127.0.0.1", 14540, self.sock.getsockname()[1], FAULT_T))
        seq = 0
        while True:
            t = self.elapsed()

            if self.scenario == "comm_loss" and t > FAULT_T:
                if seq % 40 == 0:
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
                print("[MOCK] t={:5.1f}s  {}  volt={}mV".format(t, state, volt))
            seq += 1
            time.sleep(0.05)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Mock flight controller (raw UDP + pymavlink packer)")
    p.add_argument("--scenario", default="normal",
                   choices=["normal", "gps_loss", "comm_loss", "voltage_drop"])
    p.add_argument("--port", type=int, default=14540, help="target port (engine listens here)")
    p.add_argument("--ip", default="127.0.0.1")
    p.add_argument("--srcport", type=int, default=14550, help="local source port (avoid conflicts)")
    args = p.parse_args()
    MockVehicle(args.ip, args.port, src_port=args.srcport, scenario=args.scenario).run()
