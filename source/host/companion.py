"""Read-only PC monitoring + optional allowlisted web launch on the host."""
import argparse
import ctypes
import hmac
import json
import os
import platform
import shutil
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guest"))
from bridge import APPS

def cpu_ticks():
    if os.name == "nt":
        class FT(ctypes.Structure):
            _fields_ = [("low", ctypes.c_uint32), ("high", ctypes.c_uint32)]
        idle, kernel, user = FT(), FT(), FT()
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            raise OSError("GetSystemTimes failed")
        val = lambda x: (x.high << 32) | x.low
        return val(kernel) + val(user), val(idle)
    with open("/proc/stat") as f:
        fields = list(map(int, f.readline().split()[1:9]))
    return sum(fields), fields[3] + fields[4]

def memory():
    if os.name == "nt":
        class MS(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (name, ctypes.c_uint64) for name in
                ("total", "available", "page_total", "page_available", "virtual_total", "virtual_available", "extended")
            ]
        m = MS()
        m.length = ctypes.sizeof(m)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            raise OSError("GlobalMemoryStatusEx failed")
        return m.total, m.available
    with open("/proc/meminfo") as f:
        d = {line.split(":")[0]: int(line.split()[1]) * 1024 for line in f if ":" in line}
    return d["MemTotal"], d["MemAvailable"]

def stats():
    a, ai = cpu_ticks()
    time.sleep(0.15)
    b, bi = cpu_ticks()
    cpu = 100 * (1 - (bi-ai)/max(1,b-a))
    total, free = memory()
    disk = shutil.disk_usage(Path.home().anchor)
    gib = 1024**3
    return {"hostname": platform.node(), "os": platform.system(),
            "cpu_percent": round(max(0,min(100,cpu)),1),
            "ram_used_gib": round((total-free)/gib,2), "ram_total_gib": round(total/gib,2),
            "disk_used_gib": round(disk.used/gib,2), "disk_total_gib": round(disk.total/gib,2),
            "timestamp": time.time()}

def make_handler(token, allow_open=False):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # avoid leaking request information
        def reply(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def authorized(self):
            supplied = self.headers.get("Authorization","")
            return hmac.compare_digest(supplied.encode(), ("Bearer "+token).encode())
        def do_GET(self):
            if not self.authorized():
                return self.reply(401, {"error":"Unauthorized"})
            if self.path != "/stats":
                return self.reply(404, {"error":"Unknown endpoint"})
            try:
                return self.reply(200, stats())
            except (OSError, ValueError, KeyError):
                return self.reply(503, {"error":"Metrics unavailable"})
        def do_POST(self):
            if not self.authorized():
                return self.reply(401, {"error":"Unauthorized"})
            if self.path != "/open":
                return self.reply(404, {"error":"Unknown endpoint"})
            if not allow_open:
                return self.reply(403, {"error":"Host web launch disabled"})
            try:
                n = int(self.headers.get("Content-Length","0"))
                if not 0 < n <= 1024:
                    raise ValueError()
                self.connection.settimeout(3)
                payload = json.loads(self.rfile.read(n))
                if not isinstance(payload,dict) or not isinstance(payload.get("app"),str):
                    raise ValueError()
                app = payload["app"]
                if app not in APPS:
                    raise ValueError()
            except (ValueError, OSError, KeyError):
                return self.reply(400, {"error":"Invalid app"})
            try:
                opened = webbrowser.open(APPS[app][1], new=2)
            except (OSError, webbrowser.Error):
                opened = False
            return self.reply(200 if opened else 502, {"opened": bool(opened)})
    return Handler

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True, type=Path)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--allow-open", action="store_true")
    args = p.parse_args()
    token = json.loads(args.config.read_text(encoding="utf-8-sig"))["token"]
    if not isinstance(token,str) or len(token)<32:
        p.error("Pairing token must be at least 32 characters")
    with ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(token, args.allow_open)) as server:
        print("PC companion listening on loopback only", flush=True)
        server.serve_forever()

if __name__ == "__main__":
    main()
