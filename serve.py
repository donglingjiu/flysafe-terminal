#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
serve.py v1 - FLYSAFE 静态服务编排 (v3.7)
  - 端口占用预检: 启动前 bind 测试, 被占则友好提示并建议换端口(替代吓人的 traceback)
  - no-cache 响应头: 浏览器不再缓存 main.dart.js, 告别"改了不生效/刷新还是旧版"
  - 默认端口 18080(冷门段), 默认仅本机可达(127.0.0.1)
用法:
  python serve.py                # http://127.0.0.1:18080
  python serve.py --port 18081   # 端口被占时一键换
  python serve.py --root build/web --port 18080  (默认值, 显式写出便于理解)
"""
import argparse, functools, http.server, socket, sys


def port_free(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError as e:
        print("[X] 端口 {} 被占用或不可用: {}".format(port, e))
        print("[X] 处置: 换端口  python serve.py --port {}  或找出占用进程后再启动".format(port + 1))
        return False
    finally:
        s.close()


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stdout.write("[HTTP] {} {}\n".format(
            self.log_date_time_string(), fmt % args))
        sys.stdout.flush()


def main():
    p = argparse.ArgumentParser(description="FLYSAFE static server (port-check + no-cache)")
    p.add_argument("--port", type=int, default=18080)
    p.add_argument("--root", default="build/web")
    a = p.parse_args()

    if not port_free(a.port):
        sys.exit(1)
    handler = functools.partial(NoCacheHandler, directory=a.root)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler)
    print("[OK] FLYSAFE 静态服务: http://127.0.0.1:{}  (root={})".format(a.port, a.root))
    print("[OK] no-cache 已启用: 页面改动刷新即见, 无需硬刷新 (Ctrl+C 停止)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] bye")
        srv.server_close()


if __name__ == "__main__":
    main()
