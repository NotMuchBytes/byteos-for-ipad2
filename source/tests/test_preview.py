"""Preview lifecycle and native browser regression checks."""
import queue
import sys
import unittest
import webbrowser
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "guest"), str(ROOT / "host")]
from bridge import APPS, Bridge
from preview import start_monitor
from slate import Slate


class PreviewTests(unittest.TestCase):
    def monitor(self):
        server, config = start_monitor()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, config

    def test_previews_have_independent_connections(self):
        server, config = self.monitor()
        other, second = self.monitor()
        self.assertEqual(server.server_address[0], "127.0.0.1")
        self.assertNotEqual(server.server_port, other.server_port)
        self.assertNotEqual(config["token"], second["token"])
        self.assertIn("cpu_percent", Bridge(**config).stats())
        self.assertIn("ram_total_gib", Bridge(**second).stats())

    def test_preview_monitor_disallows_remote_browser_requests(self):
        import urllib.error
        _, config = self.monitor()
        with self.assertRaises(urllib.error.HTTPError) as error:
            Bridge(**config).open_app("chat")
        self.assertEqual(error.exception.code, 403)

    def test_native_browser_reports_success_and_failure(self):
        for result in (True, False):
            with self.subTest(result=result):
                ui = Slate.__new__(Slate)
                ui.mode = "desktop"
                ui.mailbox = queue.Queue()
                ui.busy = False
                ui.draw = lambda: None
                with patch("slate.webbrowser.open", return_value=result) as opened:
                    ui.open_app("chat")
                    kind, _, error = ui.mailbox.get(timeout=3)
                    opened.assert_called_once_with(APPS["chat"][1], new=2)
                self.assertEqual(kind, "desktop-open")
                self.assertEqual(error is None, result)

    def test_native_browser_exception_is_delivered_to_ui(self):
        ui = Slate.__new__(Slate)
        ui.mode = "desktop"
        ui.mailbox = queue.Queue()
        ui.busy = False
        ui.draw = lambda: None
        with patch("slate.webbrowser.open", side_effect=webbrowser.Error("Browser unavailable")):
            ui.open_app("chat")
            _, _, error = ui.mailbox.get(timeout=3)
        self.assertEqual(error, "Browser unavailable")


if __name__ == "__main__":
    unittest.main()
