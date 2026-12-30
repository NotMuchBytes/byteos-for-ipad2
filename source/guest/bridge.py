"""Shared bridge protocol; no third-party dependencies."""
import json
import urllib.error
import urllib.request

APPS = {
    "chat": ("ChatGPT", "https://chatgpt.com/"),
    "video": ("YouTube", "https://www.youtube.com/"),
    "school": ("Edunation", "https://app.edu-nation.net/PublicArea.aspx"),
    "market": ("OpenSooq", "https://jo.opensooq.com/"),
    "search": ("Web search", "https://www.google.com/"),
}

class Bridge:
    def __init__(self, base="http://10.0.2.2:8765", token=""):
        self.base = base.rstrip("/")
        self.token = token

    def call(self, path, payload=None):
        if not self.token:
            raise RuntimeError("No pairing token. Run the Windows launcher first.")
        data = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.base + path, data=data, headers={
            "Authorization": "Bearer " + self.token, "Content-Type": "application/json"
        })
        # QEMU's host alias should never be sent to an HTTP proxy.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(req, timeout=3) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            error.close()
            raise

    def stats(self):
        return self.call("/stats")

    def open_app(self, app):
        if app not in APPS:
            raise ValueError("Unknown app")
        return self.call("/open", {"app": app})
