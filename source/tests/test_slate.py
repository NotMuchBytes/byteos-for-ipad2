import json
import random
import sys
import threading
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"guest"),str(ROOT/"host")]
from games import Courier, Pulse
from bridge import Bridge, APPS
from companion import make_handler, stats
from slate import Slate

TOKEN="a"*64

class GameTests(unittest.TestCase):
    def test_move_and_collect(self):
        g=Courier(random.Random(4))
        g.parcel=(9,6)
        g.tick()
        self.assertEqual(g.score,1)
        self.assertEqual(len(g.body),4)
        self.assertNotIn(g.parcel,g.body)
    def test_reverse_and_wall(self):
        g=Courier()
        g.steer(-1,0); g.tick()
        self.assertEqual(g.body[0],(9,6))
        g.body=[(17,6),(16,6),(15,6)]
        g.tick(); self.assertTrue(g.over)
    def test_self_collision(self):
        g=Courier(); g.body=[(3,3),(3,4),(4,4),(4,3),(5,3)]
        g.tick(); self.assertTrue(g.over)
    def test_tail_cell_can_be_reused(self):
        g=Courier(); g.body=[(3,3),(3,4),(4,4),(4,3)]; g.parcel=(0,0)
        g.tick(); self.assertFalse(g.over); self.assertEqual(g.body[0],(4,3))
    def test_pulse(self):
        g=Pulse(random.Random(1),seconds=2)
        old=g.target; g.tap(old)
        self.assertEqual(g.score,1); self.assertNotEqual(g.target,old)
        g.tap((g.target+1)%9); self.assertEqual(g.score,0)
        g.tick(); g.tick(); g.tap(g.target)
        self.assertEqual(g.score,0); self.assertEqual(g.left,0)

class BridgeTests(unittest.TestCase):
    def start(self,allow=False):
        server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(TOKEN,allow))
        t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return Bridge(f"http://127.0.0.1:{server.server_port}",TOKEN)
    def test_real_metrics(self):
        s=stats()
        self.assertTrue(0<=s["cpu_percent"]<=100)
        self.assertTrue(0<=s["ram_used_gib"]<=s["ram_total_gib"])
        self.assertTrue(0<=s["disk_used_gib"]<=s["disk_total_gib"])
    def test_http_stats(self):
        b=self.start()
        self.assertIn("cpu_percent",b.stats())
    def test_token_required(self):
        b=self.start(); b.token="wrong"
        with self.assertRaises(urllib.error.HTTPError) as err: b.stats()
        self.assertEqual(err.exception.code,401)
    def test_missing_token(self):
        with self.assertRaises(RuntimeError): Bridge().stats()
    def test_host_open_disabled(self):
        b=self.start()
        with self.assertRaises(urllib.error.HTTPError) as err: b.open_app("chat")
        self.assertEqual(err.exception.code,403)
    def test_allowlisted_open(self):
        b=self.start(True)
        with patch("companion.webbrowser.open",return_value=True) as opened:
            self.assertEqual(b.open_app("school"),{"opened":True})
            opened.assert_called_once_with(APPS["school"][1],new=2)
    def test_reject_unknown_app_and_url(self):
        b=self.start(True)
        with patch("companion.webbrowser.open") as opened:
            for payload in [{"app":"https://example.com"},{"app":["chat"]},{"url":"https://example.com"}]:
                with self.assertRaises(urllib.error.HTTPError) as err: b.call("/open",payload)
                self.assertEqual(err.exception.code,400)
            opened.assert_not_called()

class FakeCanvas:
    def __init__(self): self.rects=[]; self.texts=[]
    def winfo_width(self): return 1024
    def winfo_height(self): return 768
    def delete(self,*args): self.rects.clear(); self.texts.clear()
    def create_rectangle(self,*args,**kwargs): self.rects.append(args)
    def create_text(self,*args,**kwargs): self.texts.append((args,kwargs))

class LayoutTests(unittest.TestCase):
    def test_pages_render_at_target_coordinates(self):
        # Exercises real layout/drawing code with a recording canvas, not X11.
        import time
        ui=Slate.__new__(Slate); ui.c=FakeCanvas(); ui.root=type("Root",(),{"destroy":lambda s:None})()
        ui.mode="guest"; ui.desktop=False; ui.status=""; ui.bridge=Bridge(); ui.busy=False; ui.metrics=None
        for page in ("home","monitor","settings","games","courier","pulse"):
            ui.page=page
            ui.game=Courier() if page=="courier" else Pulse() if page=="pulse" else None
            ui.draw()
            self.assertGreater(len(ui.hits),0)
            for x,y,w,h,_ in ui.hits:
                self.assertTrue(0<=x<x+w<=1024 and 0<=y<y+h<=768,page)
            for x1,y1,x2,y2 in ui.c.rects:
                self.assertTrue(0<=x1<=x2<=1024 and 0<=y1<=y2<=768,page)
        ui.page="monitor"; ui.metrics={"hostname":"Test","os":"Linux","cpu_percent":50,"ram_used_gib":2,"ram_total_gib":4,"disk_used_gib":4,"disk_total_gib":8,"timestamp":time.time()}
        ui.draw()
        self.assertTrue(any("Memory" in kw["text"] for _,kw in ui.c.texts))
    def test_home_touch_navigation(self):
        ui=Slate.__new__(Slate); ui.c=FakeCanvas(); ui.page="home"; ui.mode="guest"; ui.desktop=False; ui.status=""
        ui.bridge=Bridge(); ui.metrics=None; ui.busy=False
        ui.draw()
        ui.click(type("Event",(),{"x":850,"y":240})())
        self.assertEqual(ui.page,"monitor")

if __name__=="__main__": unittest.main()
