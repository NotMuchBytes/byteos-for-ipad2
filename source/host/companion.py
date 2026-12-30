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
from threading import Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guest"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from bridge import APPS
from windows_controls import Sensors, macros_from, perform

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

def make_handler(token, allow_open=False, controls=None, sensors=None):
    action_lock = Lock()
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
                metrics = stats()
                if sensors:
                    metrics.update(sensors.snapshot())
                if controls:
                    metrics["actions"] = {key: item["label"] for key, item in controls.items()
                                          if allow_open or not any(step.startswith("web:") for step in item["steps"])}
                return self.reply(200, metrics)
            except (OSError, ValueError, KeyError):
                return self.reply(503, {"error":"Metrics unavailable"})
        def do_POST(self):
            if not self.authorized():
                return self.reply(401, {"error":"Unauthorized"})
            if self.path == "/action":
                if not controls:
                    return self.reply(403, {"error": "Host controls disabled"})
                self.connection.settimeout(2)
                try:
                    count = int(self.headers.get("Content-Length", "0"))
                    if not 0 < count <= 256:
                        raise ValueError()
                    body = json.loads(self.rfile.read(count))
                    action = controls[body["action"]]
                except (TypeError, OSError, ValueError, KeyError):
                    return self.reply(400, {"error": "Unknown action"})
                if not action_lock.acquire(blocking=False):
                    return self.reply(409, {"error": "Another host action is in progress"})
                try:
                    ok = perform(action["steps"], allow_open)
                except (OSError, webbrowser.Error):
                    return self.reply(503, {"error": "Windows action unavailable"})
                finally:
                    action_lock.release()
                return self.reply(200 if ok else 403, {"performed": ok})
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
    p.add_argument("--allow-controls", action="store_true")
    p.add_argument("--options", type=Path)
    args = p.parse_args()
    token = json.loads(args.config.read_text(encoding="utf-8-sig"))["token"]
    if not isinstance(token,str) or len(token)<32:
        p.error("Pairing token must be at least 32 characters")
    options = json.loads(args.options.read_text(encoding="utf-8-sig")) if args.options and args.options.is_file() else {}
    controls = macros_from(options) if args.allow_controls else None
    telemetry = Path(options["telemetry_file"]) if options.get("telemetry_file") else None
    with ThreadingHTTPServer(("127.0.0.1", args.port),
                             make_handler(token, args.allow_open, controls, Sensors(telemetry))) as server:
        print("PC companion listening on loopback only", flush=True)
        server.serve_forever()

if __name__ == "__main__":
    main()
