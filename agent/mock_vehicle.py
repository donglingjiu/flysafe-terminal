#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_vehicle.py - 模拟飞控：按剧情向 127.0.0.1:14540 发送 MAVLink 遥测流
  python mock_vehicle.py --scenario normal        正常飞行
  python mock_vehicle.py --scenario gps_loss      第6秒起GPS停发(传感器故障)
  python mock_vehicle.py --scenario comm_loss     第6秒起全静默(通信故障)
  python mock_vehicle.py --scenario voltage_drop  第6秒起电压骤降(动力故障)
"""
import time
import math
import argparse
from pymavlink import mavutil

FAULT_T = 6.0  # 故障注入时刻(秒)


class MockVehicle:
    def __init__(self, target_ip="127.0.0.1", target_port=14540, scenario="normal"):
        self.conn = mavutil.mavlink_connection(
            "udpout:{}:{}".format(target_ip, target_port),
            source_system=1, source_component=1)
        self.scenario = scenario
        self.t0 = time.time()

    def elapsed(self):
        return time.time() - self.t0

    def send_heartbeat(self):
        self.conn.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_QUADROTOR,
            mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            0,
            mavutil.mavlink.MAV_STATE_ACTIVE)

    def send_attitude(self):
        t = self.elapsed()
        self.conn.mav.attitude_send(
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
        self.conn.mav.global_position_int_send(
            int(t * 1000) & 0xFFFFFFFF,
            lat, lon, alt, alt - 10000,
            0, 0, 0,
            int(((t * 20) % 360) * 100) & 0xFFFF)

    def send_sys_status(self, voltage_mv):
        self.conn.mav.sys_status_send(
            0x03, 0x03, 0x03,
            300,
            voltage_mv,
            -1,
            80,
            0, 0, 0, 0, 0, 0)

    def run(self):
        print("[MOCK] scenario={} -> udp {}:{}  (fault at t={:.0f}s, Ctrl+C stop)".format(
            self.scenario, "127.0.0.1", 14540, FAULT_T))
        seq = 0
        while True:
            t = self.elapsed()

            # 剧情: 通信全静默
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
    p = argparse.ArgumentParser(description="Mock flight controller (MAVLink over UDP)")
    p.add_argument("--scenario", default="normal",
                   choices=["normal", "gps_loss", "comm_loss", "voltage_drop"])
    p.add_argument("--port", type=int, default=14540)
    p.add_argument("--ip", default="127.0.0.1")
    args = p.parse_args()
    MockVehicle(args.ip, args.port, scenario=args.scenario).run()
