import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guest"))
from guest_browser import GuestBrowser
from slate import Slate


class GuestBrowserTests(unittest.TestCase):
    def setUp(self):
        self.root = Mock()
        self.browser = GuestBrowser(self.root, "firefox-esr", "xdotool")
        self.process = Mock(pid=42)
        self.process.poll.return_value = None

    def test_preload_is_blank_single_instance_and_minimized(self):
        with patch("guest_browser.subprocess.Popen", return_value=self.process) as popen:
            self.browser.warm()
            self.browser.warm()
            popen.assert_called_once_with(["firefox-esr", "-P", "slate", "--new-instance", "about:blank"],
                                          start_new_session=True)
        with patch.object(self.browser, "_x11", side_effect=[["100"], []]) as x11:
            self.browser._tick()
            x11.assert_any_call("windowminimize", "100")

    def test_tap_while_starting_reuses_and_activates_the_preload(self):
        with patch("guest_browser.subprocess.Popen", return_value=self.process) as popen:
            self.browser.warm()
            self.browser.open("https://example.com/")
            popen.assert_called_once()
            with patch.object(self.browser, "_x11", side_effect=[["100"], []]) as x11:
                self.browser._tick()
                x11.assert_any_call("windowactivate", "100")
            popen.assert_called_with(["firefox-esr", "-P", "slate", "--new-tab", "https://example.com/"],
                                     start_new_session=True)
            self.assertEqual(popen.call_count, 2)

    def test_game_clears_start_timer_and_closes_only_owned_browser(self):
        self.browser.process = self.process
        ui = Slate.__new__(Slate)
        ui.browser, ui.root, ui.browser_warm_job = self.browser, self.root, "warm-job"
        ui.draw = Mock()
        with patch.object(self.browser, "_x11", side_effect=[["100"], []]) as x11:
            ui.start_game("courier")
            x11.assert_any_call("search", "--all", "--pid", "42", "--class", "firefox")
            x11.assert_any_call("windowclose", "100")
        self.root.after_cancel.assert_called_once_with("warm-job")
        self.assertEqual(ui.page, "courier")
        self.process.terminate.assert_not_called()

    def test_close_during_preload_discards_pending_urls(self):
        with patch("guest_browser.subprocess.Popen", return_value=self.process) as popen:
            self.browser.warm()
            self.browser.open("https://example.com/")
            with patch.object(self.browser, "_windows", return_value=[]):
                self.browser.close()
            self.process.poll.return_value = 0
            self.browser._tick()
            self.assertFalse(self.browser.pending)
            self.process.terminate.assert_called_once()
            popen.assert_called_once()

    def test_user_request_retries_if_preload_dies(self):
        replacement = Mock(pid=43)
        with patch("guest_browser.subprocess.Popen", side_effect=[self.process, replacement]) as popen:
            self.browser.warm()
            self.browser.open("https://example.com/")
            self.process.poll.return_value = 1
            self.browser._tick()
            popen.assert_called_with(["firefox-esr", "-P", "slate", "--new-instance", "https://example.com/"],
                                    start_new_session=True)
            self.assertIs(self.browser.process, replacement)
