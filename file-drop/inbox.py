"""Serve files selected in the Windows drop window to ByteOS's local VM."""
import base64
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
from threading import Lock, Thread
from urllib.parse import quote, urlsplit


class Inbox(ThreadingHTTPServer):
    def __init__(self, port, state):
        super().__init__(("127.0.0.1", port), Handler)
        try:
            state.parent.mkdir(parents=True, exist_ok=True)
            if state.exists():
                self.key = state.read_text(encoding="ascii").strip()
                if not re.fullmatch(r"[a-f0-9]{32}", self.key):
                    raise ValueError("Invalid inbox key. Move runtime/inbox.key aside and reopen File Drop.")
            else:
                self.key = secrets.token_hex(16)
                state.write_text(self.key + "\n", encoding="ascii")
        except (OSError, ValueError):
            self.server_close()
            raise
        self.entry_path = "/" + self.key + "/"
        self.allowed_hosts = {f"127.0.0.1:{self.server_port}", f"10.0.2.2:{self.server_port}"}
        self.files = {}
        self.lock = Lock()

    def add(self, selections):
        added, skipped = [], []
        with self.lock:
            existing = set(self.files.values())
            for name in selections:
                candidate = Path(name)
                try:
                    path = candidate.resolve(strict=True)
                    if not path.is_file():
                        raise ValueError("Select individual files")
                    if path not in existing:
                        self.files[secrets.token_hex(12)] = path
                        existing.add(path)
                        added.append(path.name)
                except (OSError, ValueError, RuntimeError):
                    skipped.append(candidate.name)
        return {"added": added, "skipped": skipped, "total": len(self.files)}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get("Host") not in self.server.allowed_hosts:
            self.send_error(404)
        elif path == self.server.entry_path:
            self.show_inbox()
        elif path.startswith(self.server.entry_path + "file/"):
            self.download(path.removeprefix(self.server.entry_path + "file/"))
        else:
            self.send_error(404)

    def headers_for(self, kind, size, filename=None):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        if filename:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe=""))
        self.end_headers()

    def show_inbox(self):
        with self.server.lock:
            files = list(self.server.files.items())
        entries = "".join(f'<li><a href="file/{key}">{escape(path.name)}</a></li>'
                          for key, path in files)
        content = f'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ByteOS Files</title>
<style>body{{font:18px system-ui,sans-serif;background:#ECF7FF;color:#122A47;margin:0}}main{{max-width:650px;margin:8vh auto;padding:24px}}a{{color:#fff;background:#346597;padding:14px;display:block;overflow-wrap:anywhere}}ul{{padding:0;list-style:none}}li{{margin:7px 0}}p{{line-height:1.5}}.refresh{{display:inline-block;background:#006f65}}</style>
<main><h1>ByteOS Files</h1><p>Drop files into the Windows File Drop window, then tap Refresh. Tap a filename to download it.</p>
<a class="refresh" href="./">Refresh</a>
{f'<ul>{entries}</ul>' if entries else '<p>No files waiting.</p>'}</main></html>'''.encode("utf-8")
        self.headers_for("text/html; charset=utf-8", len(content))
        self.wfile.write(content)

    def download(self, file_id):
        with self.server.lock:
            path = self.server.files.get(file_id)
        if path is None:
            self.send_error(404)
            return
        try:
            stream = path.open("rb")
        except OSError:
            self.send_error(404, "Selected file is no longer available")
            return
        with stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                self.send_error(404)
                return
            self.headers_for("application/octet-stream", info.st_size, path.name)
            try:
                shutil.copyfileobj(stream, self.wfile, length=128 * 1024)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass


def main():
    state = Path(__file__).resolve().parent / "runtime" / "inbox.key"
    try:
        server = Inbox(8767, state)
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}), flush=True)
        return 1
    with server:
        Thread(target=server.serve_forever, daemon=True).start()
        print(json.dumps({"url": f"http://10.0.2.2:{server.server_port}{server.entry_path}"}), flush=True)
        for line in sys.stdin:
            try:
                paths = json.loads(base64.b64decode(line))
                result = server.add(paths)
            except (ValueError, TypeError):
                result = {"error": "Invalid file selection"}
            print(json.dumps(result), flush=True)
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
