"""Finite, read-only boot diagnostics; exits after two idle measurements."""
import json
from pathlib import Path
import time


def report():
    memory = {line.split(':')[0]: int(line.split()[1])
              for line in Path('/proc/meminfo').read_text().splitlines()}
    return {'uptime_seconds': float(Path('/proc/uptime').read_text().split()[0]),
            'ram_total_kib': memory['MemTotal'],
            'ram_available_kib': memory['MemAvailable'],
            'ram_used_kib': memory['MemTotal'] - memory['MemAvailable'],
            'swap_used_kib': memory['SwapTotal'] - memory['SwapFree']}


deadline = time.monotonic() + 180
ready = Path('/run/slate/ready.json')
while not ready.exists() and time.monotonic() < deadline:
    time.sleep(.1)
if ready.exists():
    print('SLATE_READY ' + ready.read_text(), flush=True)
    time.sleep(30)
    print('SLATE_IDLE ' + json.dumps(report()), flush=True)
    time.sleep(30)
    print('SLATE_IDLE ' + json.dumps(report()), flush=True)
else:
    print('SLATE_BOOT_TIMEOUT', flush=True)
