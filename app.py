#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ai书来话长 · 桌面版启动器：打开软件窗口（不是浏览器）。"""
import os, sys, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server
from http.server import ThreadingHTTPServer

def start_server():
    for p in range(8765, 8775):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), server.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            return p
        except OSError:
            continue
    raise RuntimeError("端口被占用，请关闭其他正在运行的软件窗口")

def main():
    port = start_server()
    url = f"http://127.0.0.1:{port}/"
    try:
        import webview
        webview.create_window("Ai书来话长 · 读书号制作", url,
                              width=1150, height=880, min_size=(900, 700))
        webview.start()
    except Exception:
        # 桌面窗口打不开时退回浏览器，保证能用；同时把错误写进日志方便排查
        import traceback
        traceback.print_exc()
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "启动错误.txt"), "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except Exception:
            pass
        import webbrowser
        webbrowser.open(url)
        threading.Event().wait()

if __name__ == "__main__":
    main()
