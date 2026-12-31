"""Own ByteOS's Firefox process and keep preloading off the Start screen."""
import subprocess
import time


class GuestBrowser:
    def __init__(self, root, executable, xdotool):
        self.root = root
        self.command = [executable, "-P", "slate"]
        self.xdotool = xdotool
        self.process = None
        self.timer = None
        self.pending = []
        self.window = None
        self.warming = False
        self.start_deadline = None
        self.close_deadline = None
        self.terminating = False

    def running(self):
        return self.process is not None and self.process.poll() is None

    def _x11(self, *args):
        try:
            result = subprocess.run([self.xdotool, *args], capture_output=True, text=True, timeout=0.2)
            return result.stdout.split() if result.returncode == 0 else []
        except (OSError, subprocess.TimeoutExpired):
            return []

    def _windows(self, visible=False):
        options = ["--onlyvisible"] if visible else []
        return self._x11("search", *options, "--all", "--pid", str(self.process.pid), "--class", "firefox")

    def _launch(self, url, warm=False):
        self.process = subprocess.Popen(self.command + ["--new-instance", url], start_new_session=True)
        self.window = None
        self.warming = warm
        self.start_deadline = time.monotonic() + 20
        self._schedule()

    def warm(self):
        if not self.running():
            self._launch("about:blank", warm=True)

    def open(self, url):
        if self.close_deadline is not None and self.running():
            self.pending.append(url)
        elif not self.running():
            self.close_deadline = None
            self._launch(url)
        elif self.start_deadline is not None:
            self.pending.append(url)
        else:
            self._open_tab(url)

    def _open_tab(self, url):
        subprocess.Popen(self.command + ["--new-tab", url], start_new_session=True)
        if self.window:
            self._x11("windowactivate", self.window)

    def _schedule(self):
        if self.timer is None:
            self.timer = self.root.after(250, self._tick)

    def _resume_requested_tabs(self):
        if self.pending:
            try:
                self._launch(self.pending.pop(0))
            except OSError:
                self.pending.clear()

    def _tick(self):
        self.timer = None
        if self.close_deadline is not None:
            if self.running():
                if time.monotonic() >= self.close_deadline:
                    self._terminate(force=self.terminating)
                    self.terminating = True
                    self.close_deadline = time.monotonic() + 1.5
                self._schedule()
                return
            self.close_deadline = None
            self._resume_requested_tabs()
            return
        if not self.running():
            self.start_deadline = None
            self._resume_requested_tabs()
            return
        windows = self._windows(visible=True)
        if not windows and time.monotonic() < self.start_deadline:
            self._schedule()
            return
        self.start_deadline = None
        if windows:
            self.window = windows[0]
            if self.warming and not self.pending:
                self._x11("windowminimize", self.window)
        elif self.warming and not self.pending:
            self.close()
            return
        self.warming = False
        pending, self.pending = self.pending, []
        for url in pending:
            try:
                self._open_tab(url)
            except OSError:
                break

    def _terminate(self, force=False):
        try:
            if force:
                self.process.kill()
            else:
                self.process.terminate()
        except ProcessLookupError:
            pass

    def close(self):
        self.pending.clear()
        self.start_deadline = None
        if self.running() and self.close_deadline is None:
            windows = self._windows()
            for window in windows:
                self._x11("windowclose", window)
            if not windows:
                self._terminate()
            self.terminating = not windows
            self.close_deadline = time.monotonic() + 1.5
            self._schedule()
