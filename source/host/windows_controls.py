"""Windows sensor sampling and opt-in actions for the authenticated companion."""
import ctypes
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from threading import Lock, Thread
import time
import webbrowser

from bridge import APPS

MEDIA_KEYS = {"mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
              "next": 0xB0, "previous": 0xB1, "play_pause": 0xB3}
NAME = re.compile(r"[a-z][a-z0-9_-]{0,31}")


def finite(value, lo=0, hi=100000):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    return round(number, 1) if math.isfinite(number) and lo <= number <= hi else None


class Sensors:
    def __init__(self, external=None):
        self.external = external
        self.lock = Lock()
        self.last = -30.0
        self.current = {}

    def snapshot(self):
        if os.name != "nt":
            return {}
        with self.lock:
            if time.monotonic() - self.last >= 10:
                self.last = time.monotonic()
                Thread(target=self.refresh, daemon=True).start()
            return dict(self.current)

    def refresh(self):
        result = {}
        command = shutil.which("nvidia-smi.exe")
        options = {"timeout": 5, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
                   "stderr": subprocess.DEVNULL, "text": True, "encoding": "utf-8", "errors": "replace"}
        if command:
            try:
                output = subprocess.check_output([command,
                    "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits"], **options)
                first = output.splitlines()[0].split(",")
                for name, value in zip(("gpu_percent", "gpu_temp_c", "vram_used_mib", "vram_total_mib"), first):
                    result[name] = finite(value)
            except (OSError, IndexError, subprocess.SubprocessError):
                pass
        if result.get("gpu_percent") is None:
            system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
            ps = system_root / "System32/WindowsPowerShell/v1.0/powershell.exe"
            script = (
                "$g=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine;"
                "$m=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory;"
                r"$e=$g|Group-Object { $_.Name -replace '^pid_\d+_','' }|ForEach-Object "
                "{ ($_.Group|Measure-Object UtilizationPercentage -Sum).Sum };"
                "$peak=($e|Measure-Object -Maximum).Maximum;"
                "$vram=($m|Measure-Object DedicatedUsage -Sum).Sum;"
                "@{gpu_percent=$peak;vram_used_mib=$vram/1MB}|ConvertTo-Json -Compress"
            )
            try:
                values = json.loads(subprocess.check_output([str(ps), "-NoProfile", "-NonInteractive",
                                                            "-Command", script], **options))
                if values.get("gpu_percent") is not None:
                    result["gpu_percent"] = finite(min(values["gpu_percent"], 100))
                    result["vram_used_mib"] = finite(values.get("vram_used_mib"))
            except (OSError, ValueError, TypeError, subprocess.SubprocessError):
                pass
        if self.external:
            try:
                with self.external.open(encoding="utf-8-sig") as stream:
                    sample = json.loads(stream.read(4096))
                timestamp = finite(sample.get("timestamp"), 0, 1e12)
                if timestamp and abs(time.time() - timestamp) <= 20:
                    for name, minimum, maximum in [
                        ("cpu_temp_c", -20, 150), ("gpu_temp_c", -20, 150),
                        ("fps", 0, 2000), ("gpu_percent", 0, 100),
                        ("vram_used_mib", 0, 300000), ("vram_total_mib", 0, 300000),
                    ]:
                        value = finite(sample.get(name), minimum, maximum)
                        if value is not None:
                            result[name] = value
            except (OSError, AttributeError, ValueError):
                pass
        with self.lock:
            self.current = result


def macros_from(config):
    actions = {key: {"label": key.replace("_", " ").title(), "steps": [key]} for key in MEDIA_KEYS}
    custom = config.get("macros") or {}
    if not isinstance(custom, dict):
        raise ValueError("macros must be an object")
    for name, item in list(custom.items())[:8]:
        if not NAME.fullmatch(name) or name in actions or not isinstance(item, dict):
            raise ValueError(f"Invalid macro name: {name}")
        label, steps = item.get("label"), item.get("steps")
        if not isinstance(label, str) or not 1 <= len(label) <= 25:
            raise ValueError(f"Invalid macro label: {name}")
        if not isinstance(steps, list) or not 1 <= len(steps) <= 6 or not all(
            isinstance(step, str) and (step in MEDIA_KEYS or
            (step.startswith("web:") and step[4:] in APPS)) for step in steps
        ):
            raise ValueError(f"Macro {name} contains an unsupported step")
        actions[name] = {"label": label, "steps": steps}
    return actions


def perform(steps, allow_open):
    if os.name != "nt":
        return False
    if not allow_open and any(step.startswith("web:") for step in steps):
        return False
    for step in steps:
        if step in MEDIA_KEYS:
            key = MEDIA_KEYS[step]
            ctypes.windll.user32.keybd_event(key, 0, 0, 0)
            ctypes.windll.user32.keybd_event(key, 0, 2, 0)
        elif not webbrowser.open(APPS[step[4:]][1], new=2):
            return False
        time.sleep(.12)
    return True
