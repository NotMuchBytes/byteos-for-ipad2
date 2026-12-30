"""Small touchscreen file manager for the ByteOS guest."""
import os
from pathlib import Path
import shutil
import subprocess
import time
import tkinter as tk
from tkinter import messagebox, simpledialog


class FileManager:
    def __init__(self, tablet, inbox):
        self.tablet = tablet
        self.window = tk.Toplevel(tablet.root)
        self.window.title("ByteOS Files")
        self.window.geometry("900x560")
        self.path = Path.home()
        self.clipboard = None
        self.entries = []
        header = tk.Frame(self.window)
        header.pack(fill="x")
        for label, action in [
            ("Up", lambda: self.show(self.path.parent)),
            ("Home", lambda: self.show(Path.home())),
            ("Downloads", self.downloads), ("PC inbox", inbox),
            ("Show Trash", self.show_trash),
        ]:
            tk.Button(header, text=label, command=action, padx=12, pady=7).pack(side="left")
        self.address = tk.Label(self.window, anchor="w", padx=12)
        self.address.pack(fill="x")
        listing = tk.Frame(self.window)
        listing.pack(fill="both", expand=True)
        scroll = tk.Scrollbar(listing)
        scroll.pack(side="right", fill="y")
        self.list = tk.Listbox(listing, font=("DejaVu Sans", 15), activestyle="none",
                               yscrollcommand=scroll.set)
        self.list.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.list.yview)
        self.list.bind("<Double-Button-1>", lambda _event: self.open_selected())
        self.list.bind("<Return>", lambda _event: self.open_selected())
        buttons = tk.Frame(self.window)
        buttons.pack(fill="x")
        for label, action in [
            ("Open", self.open_selected), ("Copy", lambda: self.select_transfer(False)),
            ("Move", lambda: self.select_transfer(True)), ("Paste", self.paste),
            ("Rename", self.rename), ("Delete", self.trash),
        ]:
            tk.Button(buttons, text=label, command=action, padx=12, pady=8).pack(side="left", expand=True, fill="x")
        self.status = tk.Label(self.window, anchor="w", padx=10)
        self.status.pack(fill="x")
        self.show(self.path)

    def show(self, path):
        try:
            entries = sorted((p for p in path.iterdir() if not p.name.startswith(".")),
                             key=lambda p: (not p.is_dir(), p.name.casefold()))
        except OSError as exc:
            self.status.config(text=str(exc))
            return
        self.path, self.entries = path, entries
        self.address.config(text=str(path))
        self.list.delete(0, "end")
        for item in entries:
            self.list.insert("end", ("▸  " if item.is_dir() else "    ") + item.name)
        self.status.config(text=f"{len(entries)} items")

    def downloads(self):
        path = Path.home() / "Downloads"
        path.mkdir(exist_ok=True)
        self.show(path)

    def selected(self):
        selection = self.list.curselection()
        return self.entries[selection[0]] if selection else None

    def show_trash(self):
        trash = Path.home() / ".local/share/Trash/files"
        trash.mkdir(parents=True, exist_ok=True)
        self.show(trash)

    def open_selected(self):
        item = self.selected()
        if item is None:
            return
        if item.is_dir():
            self.show(item)
        else:
            self.tablet.browser(item.absolute().as_uri())

    def select_transfer(self, move):
        item = self.selected()
        if item is not None:
            self.clipboard = item, move
            self.status.config(text=f"{'Move' if move else 'Copy'} {item.name}. Open the destination and tap Paste.")

    def paste(self):
        if self.clipboard is None:
            return
        source, move = self.clipboard
        destination = self.path / source.name
        try:
            if os.path.lexists(destination):
                raise FileExistsError("That name already exists in the destination.")
            if source.is_dir() and self.path.resolve().is_relative_to(source.resolve()):
                raise ValueError("Choose a destination outside the selected folder.")
            if move:
                shutil.move(source, destination)
                self.clipboard = None
            elif source.is_symlink():
                destination.symlink_to(os.readlink(source))
            elif source.is_dir():
                shutil.copytree(source, destination, symlinks=True)
            else:
                shutil.copy2(source, destination)
        except (OSError, ValueError) as exc:
            self.status.config(text=str(exc))
        else:
            self.show(self.path)

    def rename(self):
        source = self.selected()
        if source is None:
            return
        dialog = NameDialog(self, source.name)
        name = dialog.result
        if not name or name == source.name:
            return
        if name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
            self.status.config(text="Enter a single filename.")
            return
        target = self.path / name
        if os.path.lexists(target):
            self.status.config(text="That name is already in use.")
            return
        try:
            source.rename(target)
            self.show(self.path)
        except OSError as exc:
            self.status.config(text=str(exc))

    def trash(self):
        source = self.selected()
        if source is None or not messagebox.askyesno("Move to Trash?", source.name, parent=self.window):
            return
        trash = Path.home() / ".local/share/Trash/files"
        try:
            trash.mkdir(parents=True, exist_ok=True)
            target = trash / source.name
            if os.path.lexists(target):
                target = trash / f"{time.time_ns()}-{source.name}"
            shutil.move(source, target)
            self.show(self.path)
            self.status.config(text="Moved to Trash. Use Show Trash to recover it.")
        except OSError as exc:
            self.status.config(text=str(exc))


class NameDialog(simpledialog.Dialog):
    def __init__(self, manager, name):
        self.manager, self.name = manager, name
        super().__init__(manager.window, "Rename file")

    def body(self, master):
        self.field = tk.Entry(master, font=("DejaVu Sans", 17), width=35)
        self.field.pack(padx=18, pady=12)
        self.field.insert(0, self.name)
        self.field.bind("<FocusIn>", lambda _event: self.manager.tablet.keyboard.show(), add="+")
        return self.field

    def apply(self):
        self.result = self.field.get()

    def grab_set(self):
        # The on-screen keyboard is a separate X11 window.
        pass

    def destroy(self):
        self.manager.tablet.keyboard.hide()
        super().destroy()
