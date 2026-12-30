"""Regression checks for the new Windows controls policy."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "guest"), str(ROOT / "host")]
from windows_controls import finite, macros_from, perform


class WindowsControlsTests(unittest.TestCase):
    def test_only_predefined_media_and_website_actions_can_be_configured(self):
        action = {"label": "School", "steps": ["volume_down", "web:school"]}
        parsed = macros_from({"macros": {"school": action}})
        self.assertEqual(parsed["school"], action)
        for step in ("powershell.exe", "web:https://example.com", "Win+R"):
            with self.subTest(step=step), self.assertRaises(ValueError):
                macros_from({"macros": {"bad": {"label": "Bad", "steps": [step]}}})

    def test_optional_web_requirement_blocks_whole_macro_before_sending_keys(self):
        with patch("windows_controls.os.name", "nt"), patch("windows_controls.webbrowser.open") as browser:
            self.assertFalse(perform(["mute", "web:school"], allow_open=False))
        browser.assert_not_called()

    def test_sensor_rejects_non_finite_and_out_of_range_readings(self):
        self.assertIsNone(finite(float("nan")))
        self.assertIsNone(finite(101, 0, 100))
        self.assertIsNone(finite(True))
        self.assertEqual(finite("47.609", 0, 100), 47.6)
