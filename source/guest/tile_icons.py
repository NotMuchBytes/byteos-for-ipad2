"""Website favicons and original vector artwork for ByteOS tools."""
from pathlib import Path
import tkinter as tk

ASSETS = Path(__file__).with_name("site-icons")
WEBSITES = {"chat", "video", "search", "school", "market"}


def website_icon(ui, key, x, y):
    if not hasattr(ui.c, "create_image"):
        return False
    if not hasattr(ui, "site_images"):
        ui.site_images = {}
    factor = max(1, round(2 / ui.scale))
    cache_key = key, factor
    if cache_key not in ui.site_images:
        try:
            raw = tk.PhotoImage(master=ui.c, file=ASSETS / (key + ".png"))
            ui.site_images[cache_key] = raw.subsample(factor)
        except (OSError, tk.TclError):
            return False
    ui.c.create_image(*ui.pos(x, y), image=ui.site_images[cache_key])
    return True


def tile_icon(ui, key, x, y, ink):
    if key in WEBSITES and website_icon(ui, key, x, y):
        return
    canvas = ui.c
    if not hasattr(canvas, "create_line"):
        return
    def points(values):
        return [v for dx, dy in zip(values[::2], values[1::2])
                for v in ui.pos(x + dx, y + dy)]
    width = max(1, round(3 * ui.scale))
    def line(*v):
        canvas.create_line(*points(v), fill=ink, width=width, capstyle="round", joinstyle="round")
    def oval(*v, fill=""):
        canvas.create_oval(*points(v), outline=ink, fill=fill, width=width)
    def box(*v):
        canvas.create_rectangle(*points(v), outline=ink, width=width)
    def polygon(*v, fill=""):
        canvas.create_polygon(*points(v), outline=ink, fill=fill, width=width, joinstyle="round")
    if key == "chat":
        polygon(-21,-13, 21,-13, 21,10, 3,10, -8,19, -8,10, -21,10)
        for dx in (-9,0,9):
            oval(dx-1,-2,dx+1,0,fill=ink)
    elif key == "video":
        box(-22,-15,22,15)
        polygon(-5,-8, 10,0, -5,8,fill=ink)
    elif key == "search":
        oval(-19,-18,9,10)
        line(7,8,20,21)
    elif key == "school":
        polygon(-24,-9,0,-20,24,-9,0,2)
        line(-15,-4,-15,9,0,16,15,9,15,-4)
        line(23,-8,23,10)
    elif key == "market":
        box(-17,-7,17,17)
        line(-7,-7,-7,-13,0,-18,7,-13,7,-7)
        line(-9,7,9,7)
    elif key == "settings":
        for dy, knob in ((-13,-8),(0,8),(13,-2)):
            line(-21,dy,21,dy)
            oval(knob-4,dy-4,knob+4,dy+4,fill=ink)
    elif key == "monitor":
        box(-21,-16,21,11)
        line(-17,0,-11,0,-7,-6,0,5,5,-5,10,0,17,0)
        line(0,11,0,18)
        line(-8,18,8,18)
    elif key == "arcade":
        polygon(-16,-12,16,-12,23,9,20,15,14,15,8,7,-8,7,-14,15,-20,15,-23,9)
        line(-16,-2,-4,-2)
        line(-10,-8,-10,4)
        oval(7,-6,10,-3,fill=ink)
        oval(13,0,16,3,fill=ink)
    elif key == "files":
        polygon(-22,-11,-6,-11,-1,-6,22,-6,22,15,-22,15)
        line(-22,-1,22,-1)
    elif key == "courier":
        polygon(-19,-10,0,-20,19,-10,19,11,0,21,-19,11)
        line(-19,-10,0,0,19,-10)
        line(0,0,0,20)
    elif key == "pulse":
        line(-22,1,-13,1,-7,-11,0,15,7,-5,12,1,22,1)
