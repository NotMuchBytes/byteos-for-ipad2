"""Run Slate locally with a private, session-only monitoring companion."""
import argparse
from pathlib import Path
import secrets
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guest"))
from companion import make_handler
from slate import Slate


def start_monitor():
    # A fresh port and token keep previews independent of the VM and each other.
    token = secrets.token_hex(32)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(token))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, {"base": f"http://127.0.0.1:{server.server_port}", "token": token}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--no-monitor", action="store_true")
    args = parser.parse_args()
    root = tk.Tk()
    root.withdraw()
    server = None
    try:
        config = {}
        if not args.no_monitor:
            try:
                server, config = start_monitor()
            except OSError as error:
                messagebox.showwarning("ByteOS monitoring unavailable",
                                       f"Slate will still open. PC monitoring could not start:\n{error}", parent=root)
        Slate(root, config, windowed=not args.fullscreen, desktop=True)
        root.deiconify()
        root.mainloop()
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
