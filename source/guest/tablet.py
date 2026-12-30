"""X11 tablet controls, including a non-focus-taking on-screen keyboard."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tkinter as tk
from tkinter import messagebox
import urllib.error

from file_manager import FileManager

BG = "#ECF7FF"
PANEL = "#D7EAF8"
INK = "#122A47"


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL, text=True, timeout=2).strip()


class Keyboard:
    def __init__(self, root):
        self.root = root
        self.pending_hide = None
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.configure(bg=BG, padx=6, pady=5)
        self.window.attributes("-topmost", True)
        self.shift = False
        self.keys = []
        for labels in ("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"):
            row = tk.Frame(self.window, bg=BG)
            row.pack(fill="x")
            for letter in labels:
                button = self.button(row, letter, lambda key=letter: self.character(key))
                self.keys.append((button, letter))
        row = tk.Frame(self.window, bg=BG)
        row.pack(fill="x")
        for label, command in [("Shift", self.toggle_shift), ("-", lambda: self.send("minus")),
                               (".", lambda: self.send("period")), ("@", lambda: self.send("at")),
                               ("/", lambda: self.send("slash")), ("Space", lambda: self.send("space")),
                               ("⌫", lambda: self.send("BackSpace")), ("Enter", lambda: self.send("Return")),
                               ("Hide", self.hide)]:
            self.button(row, label, command)
        self.listener = None
        root.after(600, self.listen)

    def button(self, parent, label, command):
        button = tk.Button(parent, text=label, command=command, takefocus=False, font=("DejaVu Sans", 16),
                           bg=PANEL, fg=INK, activebackground="#A9D5F4", activeforeground=INK, relief="flat")
        button.pack(fill="both", side="left", expand=True, padx=2, pady=2)
        return button

    def toggle_shift(self):
        self.shift = not self.shift
        symbols = dict(zip("1234567890", "!@#$%^&*()"))
        for button, letter in self.keys:
            button.config(text=symbols.get(letter, letter.upper()) if self.shift else letter)

    def character(self, key):
        if self.shift:
            key = "shift+" + key
            self.toggle_shift()
        self.send(key)

    def send(self, key):
        try:
            subprocess.Popen(["xdotool", "key", "--clearmodifiers", "--delay", "0", key],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.hide()

    def show(self):
        if self.pending_hide is not None:
            self.root.after_cancel(self.pending_hide)
            self.pending_hide = None
        width = self.root.winfo_screenwidth()
        bottom = self.root.winfo_screenheight() - 43
        self.window.geometry(f"{width}x226+0+{bottom - 226}")
        self.window.deiconify()
        self.window.lift()

    def hide(self):
        self.pending_hide = None
        self.window.withdraw()

    def toggle(self):
        if self.window.winfo_ismapped():
            self.hide()
        else:
            self.show()

    def listen(self):
        try:
            import gi
            gi.require_version("Atspi", "2.0")
            from gi.repository import Atspi, GLib
            context = GLib.MainContext.default()
            Atspi.set_main_context(context)
            Atspi.init()
            self.atspi = Atspi
            self.listener = Atspi.EventListener.new(self.focus_changed, None)
            self.listener.register("object:state-changed:focused")
        except (AttributeError, ImportError, RuntimeError, TypeError, ValueError) as exc:
            print(f"Automatic keyboard unavailable: {exc}", flush=True)
            return

        def pump():
            for _ in range(12):
                if not context.pending():
                    break
                context.iteration(False)
            self.root.after(60, pump)
        pump()

    def focus_changed(self, event, *_):
        if not event.detail1:
            if self.pending_hide is None and self.window.winfo_ismapped():
                self.pending_hide = self.root.after(180, self.hide)
            return
        try:
            if event.source.get_state_set().contains(self.atspi.StateType.EDITABLE):
                self.show()
        except Exception as exc:
            # An accessibility object can disappear during a tab or window transition.
            print(f"Accessibility focus changed: {type(exc).__name__}", flush=True)


class Tablet:
    def __init__(self, shell, config):
        self.shell, self.root, self.config = shell, shell.root, config
        self.files = None
        self.keyboard = Keyboard(self.root)
        self.brightness = 1.0
        self.drawer = None
        self.nav = tk.Toplevel(self.root)
        self.nav.withdraw()
        self.nav.overrideredirect(True)
        self.nav.attributes("-topmost", True)
        self.nav.configure(bg=BG)
        width, height = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.nav.geometry(f"{width}x42+0+{height - 42}")
        for label, command in [
            ("⌂  Home", self.home), ("▣  Apps", self.apps), ("⌨  Keyboard", self.keyboard.toggle),
            ("⚙  Quick settings", self.quick)
        ]:
            self.button(self.nav, label, command).pack(side="left", fill="both", expand=True, padx=2)
        self.root.after(350, self.show_nav)

    def show_nav(self):
        self.nav.deiconify()
        self.nav.lift()
        # Reserve the bar when an app maximizes itself.
        try:
            end = self.root.winfo_screenwidth() - 1
            window = hex(self.nav.winfo_id())
            outer = run("xwininfo", "-id", window, "-tree").split("Parent window id:")[1].split()[0]
            run("xprop", "-id", outer, "-f", "_NET_WM_STRUT_PARTIAL", "32c",
                "-set", "_NET_WM_STRUT_PARTIAL", f"0,0,0,42,0,0,0,0,0,0,0,{end}")
        except (OSError, IndexError, subprocess.SubprocessError):
            pass

    def button(self, parent, label, command):
        return tk.Button(parent, text=label, command=command, takefocus=False, bg=PANEL, fg=INK,
                         activebackground="#A9D5F4", activeforeground=INK, relief="flat",
                         padx=12, pady=8, font=("DejaVu Sans", 13))

    def home(self):
        self.close_drawer()
        self.keyboard.hide()
        self.shell.go("home")
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.nav.lift()

    def browser(self, url):
        self.shell.guest_browser(url, firefox_only=True)

    def show_files(self):
        if self.files is None or not self.files.window.winfo_exists():
            self.files = FileManager(self, self.shell.open_files)
        self.files.window.deiconify()
        self.files.window.lift()
        self.files.window.focus_force()

    def close_drawer(self):
        if self.drawer is not None:
            self.drawer.destroy()
            self.drawer = None

    def panel(self, kind):
        self.keyboard.hide()
        if self.drawer is not None and self.drawer_kind == kind:
            self.close_drawer()
            return None
        self.close_drawer()
        win = self.drawer = tk.Toplevel(self.root)
        self.drawer_kind = kind
        win.title(kind)
        win.attributes("-topmost", True)
        win.geometry("560x408+448+285")
        win.configure(bg=BG, padx=18, pady=12)
        win.protocol("WM_DELETE_WINDOW", self.close_drawer)
        return win

    def label(self, parent, text):
        return tk.Label(parent, text=text, bg=BG, fg=INK, font=("DejaVu Sans", 13),
                        anchor="w", justify="left", wraplength=490)

    def apps(self):
        panel = self.panel("Open apps")
        if panel is None:
            return
        self.button(panel, "ByteOS Start", self.home).pack(fill="x", pady=3)
        try:
            ids = run("xprop", "-root", "_NET_CLIENT_LIST_STACKING").partition("#")[2]
            for item in reversed(re.findall(r"0x[0-9a-f]+", ids)[:20]):
                title = run("xdotool", "getwindowname", item)
                if title and title not in {"Open apps", "Quick settings", "ByteOS | Touch console"}:
                    self.button(panel, title[:56], lambda x=item: self.activate(x)).pack(fill="x", pady=2)
        except (OSError, subprocess.SubprocessError):
            self.label(panel, "App list is temporarily unavailable.").pack(fill="x")

    def activate(self, window):
        self.close_drawer()
        try:
            run("xdotool", "windowactivate", window)
        except (OSError, subprocess.SubprocessError):
            pass

    def quick(self):
        panel = self.panel("Quick settings")
        if panel is None:
            return
        try:
            network = "Connected" if "default " in run("ip", "route") else "Offline"
        except (OSError, subprocess.SubprocessError):
            network = "Unavailable"
        self.label(panel, "Network  ·  " + network).pack(fill="x")
        self.volume_status = self.label(panel, "Volume")
        self.volume_status.pack(fill="x", pady=(12, 0))
        self.group(panel, [("Volume −", lambda: self.volume("-5%")),
                           ("Volume +", lambda: self.volume("+5%")), ("Mute / unmute", lambda: self.volume("mute"))])
        self.group(panel, [("Dim screen", lambda: self.adjust_brightness(-.1)),
                           ("Brighten screen", lambda: self.adjust_brightness(.1))])
        self.group(panel, [("Shut down", lambda: self.confirm_power("poweroff")),
                           ("Restart", lambda: self.confirm_power("reboot"))])
        if self.config.get("rdp_fingerprint"):
            self.button(panel, "Remote Desktop", self.remote).pack(fill="x", pady=4)
        self.volume()

    def group(self, parent, items):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=4)
        for label, command in items:
            self.button(row, label, command).pack(side="left", expand=True, fill="x", padx=2)

    def volume(self, change=None):
        try:
            if change == "mute":
                run("pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle")
            elif change:
                run("pactl", "set-sink-volume", "@DEFAULT_SINK@", change)
            state = run("pactl", "get-sink-mute", "@DEFAULT_SINK@")
            amount = re.search(r"\d+%", run("pactl", "get-sink-volume", "@DEFAULT_SINK@"))
            text = "Muted" if state.endswith("yes") else amount.group() if amount else "Available"
        except (OSError, subprocess.SubprocessError):
            try:
                run("pulseaudio", "--start", "--exit-idle-time=30")
                text = "Audio ready · tap to adjust"
            except (OSError, subprocess.SubprocessError):
                text = "Audio output unavailable"
        self.volume_status.config(text="Volume  ·  " + text)

    def host_controls(self, actions):
        panel = self.panel("Windows PC controls")
        if panel is None:
            return
        status = self.label(panel, "Actions run on the Windows PC.")
        status.pack(fill="x", pady=5)
        def send(key):
            self.shell.task("pc-action", lambda: self.shell.bridge.call("/action", {"action": key}))
            status.config(text="Action requested. Result appears on PC monitor.")
        items = list(actions.items())
        for start in range(0, min(len(items), 14), 3):
            self.group(panel, [(title, lambda key=key: send(key)) for key, title in items[start:start+3]])

    def adjust_brightness(self, delta):
        try:
            output = next(line.split()[0] for line in run("xrandr").splitlines() if " connected" in line)
            amount = round(max(.4, min(1.0, self.brightness + delta)), 1)
            run("xrandr", "--output", output, "--brightness", str(amount))
            self.brightness = amount
        except (OSError, StopIteration, subprocess.SubprocessError):
            messagebox.showinfo("Display", "Brightness is unavailable on this display.", parent=self.drawer)

    def confirm_power(self, action):
        label = "Shut down" if action == "poweroff" else "Restart"
        if messagebox.askyesno(label, label + " ByteOS?", parent=self.drawer):
            self.shell.power(action)

    def remote(self):
        fingerprint = self.config.get("rdp_fingerprint", "")
        if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", fingerprint):
            return
        executable = shutil.which("xfreerdp3") or shutil.which("xfreerdp")
        if not executable:
            messagebox.showinfo("Remote Desktop", "FreeRDP is unavailable.", parent=self.drawer)
            return
        subprocess.Popen(["xterm", "-T", "ByteOS Remote Desktop sign-in", "-e", executable,
                          "/v:10.0.2.2", "/sec:nla", "/cert:fingerprint:sha256:" + fingerprint,
                          "-clipboard", "/size:1024x684"])
