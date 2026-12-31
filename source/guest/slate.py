#!/usr/bin/env python3
"""ByteOS: a compact, original tiled touch shell for Alpine Linux."""
import argparse
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk
import urllib.error
import webbrowser

from bridge import APPS, Bridge
from games import Courier, Pulse
from guest_browser import GuestBrowser
from tile_icons import tile_icon

W, H = 1024, 768
BG, PANEL = "#176C81", "#135466"
TEXT, MUTED, ACCENT = "#FFFFFF", "#E1F5FA", "#B6FFDE"
ON_TILE, DIVIDER = "#102A3D", "#69B1BC"
TEAL, COBALT, VIOLET = "#55DFC0", "#69C9F7", "#CBABF6"
CORAL, INK_BLUE, PLUM = "#FFA18D", "#92D9EB", "#EFACD8"
AMBER = "#FFC96F"
CONFIG = Path(os.environ.get("SLATE_CONFIG", "/etc/slate/bridge.json"))
FILES_URL = re.compile(r"http://10\.0\.2\.2:8767/[a-f0-9]{32}/")

class Slate:
    def __init__(self, root, config, windowed=False, desktop=False):
        self.started_at=time.perf_counter()
        self.vm=os.environ.get("SLATE_VM")=="1"
        self.tablet=None
        self.root=root
        self.browser = None
        self.browser_warm_job = None
        if self.vm and not desktop:
            firefox = shutil.which("firefox") or shutil.which("firefox-esr")
            xdotool = shutil.which("xdotool")
            if firefox and xdotool:
                self.browser = GuestBrowser(root, firefox, xdotool)
        self.bridge=Bridge(config.get("base","http://10.0.2.2:8765"),config.get("token",""))
        files_url=config.get("files_url", "")
        self.files_url=files_url if isinstance(files_url,str) and FILES_URL.fullmatch(files_url) else ""
        self.desktop=desktop
        self.mode="desktop" if desktop else "guest"
        self.page="home"
        self.status=""
        self.metrics=None
        self.mailbox=queue.Queue()
        self.busy=False
        self.last_request=0
        self.game=None
        self.game_clock=0
        self.time_label=""
        self.hits=[]
        self.focus_index=None
        self.scale=1
        self.ox=self.oy=0
        root.title("ByteOS | Touch console")
        root.configure(bg=BG)
        root.geometry("1024x768")
        if not windowed:
            root.attributes("-fullscreen",True)
        self.c=tk.Canvas(root,bg=BG,highlightthickness=0)
        self.c.pack(fill="both",expand=True)
        self.c.bind("<Configure>",lambda e:self.draw())
        self.c.bind("<Button-1>",self.click)
        for key,d in {"Up":(0,-1),"Down":(0,1),"Left":(-1,0),"Right":(1,0)}.items():
            root.bind("<"+key+">",lambda e,d=d:self.direction(*d))
        root.bind("<Tab>",lambda e:self.move_focus(1))
        root.bind("<Shift-Tab>",lambda e:self.move_focus(-1))
        root.bind("<Return>",self.activate_focus)
        root.bind("<space>",self.activate_focus)
        root.bind("<Escape>",lambda e:self.go("home"))
        root.bind("<F11>",lambda e:root.attributes("-fullscreen",not root.attributes("-fullscreen")))
        self.loop()
        if self.vm:
            from tablet import Tablet
            self.tablet=Tablet(self, config)
        self.queue_browser_warm()
        if os.environ.get("SLATE_READY_FILE"):
            root.after_idle(self.report_ready)
    def report_ready(self):
        if not self.root.winfo_ismapped() or self.c.winfo_width()<=1:
            self.root.after(50,self.report_ready)
            return
        self.root.update_idletasks()
        self.draw()
        report={"guest_uptime_seconds":float(Path("/proc/uptime").read_text().split()[0]),
                "ui_startup_ms":round((time.perf_counter()-self.started_at)*1000,2),
                "home_render_ms":round(self.last_draw_ms,2),
                "width":self.c.winfo_width(),"height":self.c.winfo_height()}
        Path(os.environ["SLATE_READY_FILE"]).write_text(json.dumps(report),encoding="utf-8")
    def pos(self,x,y):
        return self.ox+x*self.scale,self.oy+y*self.scale
    def rect(self,x,y,w,h,fill,outline=""):
        a,b=self.pos(x,y); d,e=self.pos(x+w,y+h)
        return self.c.create_rectangle(a,b,d,e,fill=fill,outline=outline,width=max(1,int(self.scale)))
    def txt(self,x,y,s,size=20,color=TEXT,anchor="nw",bold=False,width=None):
        a,b=self.pos(x,y)
        props={"text":str(s),"anchor":anchor,"fill":color,"font":("DejaVu Sans",-max(8,int(size*self.scale)),"bold" if bold else "normal")}
        if width: props["width"]=int(width*self.scale)
        return self.c.create_text(a,b,**props)
    def button(self,x,y,w,h,label,action,color=PANEL,ink=None):
        self.rect(x,y,w,h,color)
        self.txt(x+w/2,y+h/2,label,17,ink or (TEXT if color==PANEL else ON_TILE),"center",True)
        self.hits.append((x,y,w,h,action))
    def tile(self,x,y,w,h,label,sub,mark,color,action):
        self.rect(x,y,w,h,color)
        tile_icon(self,mark,x+w/2,y+(h-40)/2,ON_TILE)
        self.txt(x+14,y+h-(52 if sub else 34),label,16,ON_TILE,bold=True)
        if sub:
            self.txt(x+14,y+h-27,sub,13,ON_TILE)
        self.hits.append((x,y,w,h,action))
    def click(self,e):
        self.focus_index=None
        x,y=(e.x-self.ox)/self.scale,(e.y-self.oy)/self.scale
        for a,b,w,h,fn in reversed(self.hits):
            if a<=x<=a+w and b<=y<=b+h:
                if getattr(self,"vm",False) and self.page=="home":
                    a1,b1=self.pos(a+3,b+3); a2,b2=self.pos(a+w-3,b+h-3)
                    highlight=self.c.create_rectangle(a1,b1,a2,b2,outline=ON_TILE,width=3)
                    def follow():
                        self.c.delete(highlight)
                        fn()
                    self.root.after(75,follow)
                else:
                    fn()
                return
        self.draw()
    def move_focus(self,step):
        if self.hits:
            if self.focus_index is None:
                self.focus_index=0 if step>0 else len(self.hits)-1
            else:
                self.focus_index=(self.focus_index+step)%len(self.hits)
            self.draw()
        return "break"
    def activate_focus(self,event=None):
        if self.focus_index is not None and self.focus_index<len(self.hits):
            self.hits[self.focus_index][4]()
        return "break"
    def direction(self,dx,dy):
        if self.page=="courier":
            self.steer(dx,dy)
        elif self.page=="home" and self.hits:
            if self.focus_index is None:
                return self.move_focus(1)
            x,y,w,h,_=self.hits[self.focus_index]
            center_x,center_y=x+w/2,y+h/2
            candidates=[]
            for index,(x,y,w,h,_) in enumerate(self.hits):
                tx,ty=x+w/2-center_x,y+h/2-center_y
                forward=tx*dx+ty*dy
                if forward>0:
                    cross=abs(tx*dy-ty*dx)
                    candidates.append((forward+2*cross,index))
            if candidates:
                self.focus_index=min(candidates)[1]
                self.draw()
        return "break"
    def go(self,page):
        self.page=page
        self.focus_index=None
        self.status=""
        self.game=None
        if page=="monitor":
            self.metrics=None
            self.last_request=0
        self.draw()
        if page == "home":
            self.queue_browser_warm()

    def queue_browser_warm(self):
        browser = getattr(self, "browser", None)
        if browser is not None and self.mode == "guest" and self.browser_warm_job is None:
            self.browser_warm_job = self.root.after(2500, self.warm_browser)

    def warm_browser(self):
        self.browser_warm_job = None
        if self.page == "home" and self.mode == "guest":
            try:
                self.browser.warm()
            except OSError:
                pass

    def start_game(self,name):
        if getattr(self, "browser", None) is not None:
            if self.browser_warm_job is not None:
                self.root.after_cancel(self.browser_warm_job)
                self.browser_warm_job = None
            self.browser.close()
        self.page=name
        self.focus_index=None
        self.game=Courier() if name=="courier" else Pulse()
        self.game_clock=time.monotonic()
        self.draw()
    def steer(self,dx,dy):
        if self.page=="courier" and self.game:
            self.game.steer(dx,dy)
    def tap(self,index):
        if self.page=="pulse" and self.game:
            self.game.tap(index); self.draw()
    def task(self,kind,fn):
        if self.busy:
            self.status="A request is already in progress."; self.draw(); return
        self.busy=True
        def work():
            try: self.mailbox.put((kind,fn(),None))
            except (OSError,ValueError,RuntimeError,urllib.error.URLError,webbrowser.Error) as e:
                self.mailbox.put((kind,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def open_app(self,app):
        if self.mode=="desktop":
            self.status="Opening your default browser..."
            def launch():
                if not webbrowser.open(APPS[app][1],new=2):
                    raise RuntimeError("No default browser is configured on this PC.")
            self.task("desktop-open",launch)
        elif self.mode=="host":
            self.status="Sending browser request to PC..."
            self.task("open",lambda:self.bridge.open_app(app))
        else:
            self.guest_browser(APPS[app][1])
        self.draw()
    def guest_browser(self,url,firefox_only=False):
        names=("firefox","firefox-esr")
        if not firefox_only:
            names+=("netsurf-gtk","netsurf","chromium","chromium-browser")
        browser=next((path for name in names if (path:=shutil.which(name))),None)
        if not browser:
            self.status="Firefox is required to open the inbox." if firefox_only else "No guest browser installed."
            return
        args=[browser]
        if getattr(self,"vm",False) and Path(browser).name in ("firefox","firefox-esr"):
            args.extend(("-P","slate"))
        try:
            audio=shutil.which("pulseaudio")
            if audio:
                subprocess.Popen([audio,"--start","--exit-idle-time=30"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            managed = getattr(self, "browser", None)
            if managed is not None and browser == managed.command[0]:
                managed.open(url)
            else:
                subprocess.Popen(args+[url],start_new_session=True)
            self.status="Browser opening. Use Home or Apps to return."
        except OSError:
            self.status="Couldn't open the guest browser."
    def open_files(self):
        url=getattr(self,"files_url", "")
        if url:
            self.guest_browser(url,firefox_only=True)
        else:
            self.status="Start File Drop on Windows to get the inbox address."
        self.draw()
    def set_mode(self,mode):
        self.mode=mode; self.status=""; self.draw()
    def draw(self):
        draw_started=time.perf_counter()
        cw,ch=max(1,self.c.winfo_width()),max(1,self.c.winfo_height())
        self.scale=min(cw/W,ch/H) if cw>1 and ch>1 else 1
        self.ox=(cw-W*self.scale)/2 if cw>1 else 0
        self.oy=(ch-H*self.scale)/2 if ch>1 else 0
        self.c.delete("all"); self.hits=[]
        self.rect(0,0,W,H,BG)
        if self.page!="home":
            self.txt(34,25,"ByteOS",33,TEXT)
            self.txt(990,36,time.strftime("%H:%M"),20,TEXT,"ne")
            self.rect(34,84,956,1,DIVIDER)
            self.button(34,100,118,48,"‹  Start",lambda:self.go("home"))
        if self.page=="home": self.home()
        elif self.page=="monitor": self.monitor()
        elif self.page=="settings": self.settings()
        elif self.page=="games": self.arcade()
        elif self.page=="courier": self.courier()
        elif self.page=="pulse": self.pulse()
        left,right=(52,972) if self.page=="home" else (34,990)
        self.rect(left,688,right-left,1,DIVIDER)
        browser_label={"desktop":"Windows browser", "host":"Windows browser", "guest":"ByteOS browser"}[self.mode]
        self.txt(left,701,self.status or browser_label,13,MUTED,width=right-left)
        if self.page=="home" and not self.status:
            self.txt(right,701,"Tab to select  ·  Enter to open",13,MUTED,"ne")
        focus=getattr(self,"focus_index",None)
        if focus is not None and focus<len(self.hits):
            x,y,w,h,_=self.hits[focus]
            a,b=self.pos(x+3,y+3); c,d=self.pos(x+w-3,y+h-3)
            self.c.create_rectangle(a,b,c,d,outline=ON_TILE if self.page=="home" else TEXT,width=max(2,int(2*self.scale)))
        self.last_draw_ms=(time.perf_counter()-draw_started)*1000
    def home(self):
        if hasattr(self.c,"create_polygon"):
            for coords,color in [((0,768,460,768,1024,437,1024,318),"#1B7488"),
                                ((318,768,620,768,1024,518,1024,464),"#237E90")]:
                points=[v for x,y in zip(coords[::2],coords[1::2]) for v in self.pos(x,y)]
                self.c.create_polygon(*points,fill=color,outline="")
        self.txt(52,43,"Start",68,TEXT)
        self.rect(55,130,36,3,ACCENT)
        self.txt(972,63,"ByteOS",29,TEXT,"ne",True)
        self.txt(972,105,time.strftime("%H:%M"),17,MUTED,"ne")
        self.txt(52,162,"Web & school",18,MUTED,bold=True)
        self.txt(544,162,"System & play",18,MUTED,bold=True)

        edge,gap=136,10
        pitch=edge+gap
        wide=2*edge+gap
        first_row=202
        entries=(
            (0,0,wide,"chat","chat",TEAL),
            (2,0,edge,"search","search",INK_BLUE),
            (0,1,wide,"video","video",CORAL),
            (2,1,edge,"school","school",COBALT),
            (0,2,edge,"market","market",AMBER),
        )
        for col,row,width,app,mark,color in entries:
            self.tile(52+col*pitch,first_row+row*pitch,width,edge,
                      APPS[app][0],"",mark,color,lambda app=app:self.open_app(app))

        left,top=52+pitch,first_row+2*pitch
        today=time.localtime()
        self.rect(left,top,wide,edge,PLUM)
        self.txt(left+17,top+5,str(today.tm_mday),67,ON_TILE)
        self.txt(left+116,top+32,time.strftime("%A",today),19,ON_TILE,bold=True)
        self.txt(left+116,top+61,time.strftime("%B %Y",today),16,ON_TILE)
        self.txt(left+15,top+105,"Today",15,ON_TILE)

        monitor_note="CPU · memory · disk"
        if self.metrics:
            monitor_note=f"CPU {self.metrics['cpu_percent']}%  ·  RAM {self.metrics['ram_used_gib']} GiB"
        self.tile(544,first_row,edge,edge,"Settings","","settings",INK_BLUE,lambda:self.go("settings"))
        self.tile(544+pitch,first_row,wide,edge,"PC monitor",monitor_note,"monitor",TEAL,lambda:self.go("monitor"))
        self.tile(544,first_row+pitch,wide,edge,"Arcade","Offline games","arcade",VIOLET,lambda:self.go("games"))
        tablet=getattr(self,"tablet",None)
        self.tile(544+2*pitch,first_row+pitch,edge,edge,"Files","","files",COBALT,
                  tablet.show_files if tablet else self.open_files)
        self.tile(544,first_row+2*pitch,edge,edge,"Courier","","courier",CORAL,lambda:self.start_game("courier"))
        self.tile(544+pitch,first_row+2*pitch,edge,edge,"Pulse","","pulse",PLUM,lambda:self.start_game("pulse"))
    def monitor(self):
        self.txt(174,101,"PC monitor",30,TEXT,bold=True)
        self.button(822,104,168,45,"Refresh",self.refresh)
        if not self.metrics:
            self.txt(34,185,"Waiting for PC data" if self.busy else "PC not connected",24,TEXT,bold=True)
            help_text=("Reopen Preview-Slate.cmd to start PC monitoring automatically."
                       if self.desktop else "Start the Windows launcher with the companion enabled.\nThe guest connects to the QEMU host alias using its pairing token.")
            self.txt(34,234,help_text,17,MUTED)
            return
        m=self.metrics
        self.txt(34,170,m["hostname"]+"  /  "+m["os"],20,MUTED)
        for i,(label,val,total,suffix) in enumerate([
            ("CPU",m["cpu_percent"],100,"%"),
            ("Memory",m["ram_used_gib"],m["ram_total_gib"]," GiB"),
            ("System disk",m["disk_used_gib"],m["disk_total_gib"]," GiB")]):
            x=34+i*322
            self.rect(x,222,310,230,PANEL)
            self.txt(x+20,245,label,17,MUTED,bold=True)
            self.txt(x+20,291,str(val)+suffix,31,TEXT,bold=True)
            self.rect(x+20,382,270,14,"#344951")
            self.rect(x+20,382,270*max(0,min(1,val/max(total,0.01))),14,ACCENT)
            self.txt(x+20,408,("of "+str(total)+suffix) if i else "Utilization",13,MUTED)
        age=max(0,int(time.time()-m["timestamp"]))
        self.txt(34,480,"Last update: "+str(age)+" seconds ago",16,MUTED)
        def value(key, unit):
            number=m.get(key)
            return f"{number}{unit}" if number is not None else "unavailable"
        self.txt(34,519,f"GPU {value('gpu_percent','%')}   ·   GPU temp {value('gpu_temp_c',' °C')}   ·   CPU temp {value('cpu_temp_c',' °C')}",15,MUTED)
        self.txt(34,553,f"VRAM {value('vram_used_mib',' MiB')} / {value('vram_total_mib',' MiB')}   ·   FPS {value('fps','')}",15,MUTED)
        if m.get("actions") and getattr(self,"tablet",None):
            self.button(34,601,224,52,"Host controls",lambda:self.tablet.host_controls(m["actions"]))
    def refresh(self):
        if not self.busy:
            self.last_request=time.monotonic()
            self.task("stats",self.bridge.stats)
    def settings(self):
        self.txt(174,101,"Settings",30,TEXT,bold=True)
        self.txt(34,181,"Web apps",22,TEXT,bold=True)
        if self.desktop:
            self.txt(34,218,"Websites open in your default Windows browser.",15,MUTED)
            self.button(34,258,300,65,"Windows browser",lambda:self.set_mode("desktop"),TEAL)
            self.txt(34,345,"No browser installation inside a VM or manual pairing is needed for this preview.",15,MUTED)
        else:
            self.txt(34,218,"Choose where a website opens.",15,MUTED)
            self.button(34,258,300,65,"Guest browser",lambda:self.set_mode("guest"),TEAL if self.mode=="guest" else PANEL)
            self.button(346,258,300,65,"Windows PC browser",lambda:self.set_mode("host"),TEAL if self.mode=="host" else PANEL)
            browser_help=("Firefox ESR is installed. PC mode opens the site on Windows and requires\nthe optional AllowHostWeb launcher setting."
                          if getattr(self,"vm",False) else "Guest mode requires a separately installed browser. PC mode opens the site on Windows,\nnot inside the tablet screen, and requires the optional allow-host-web switch.")
            self.txt(34,345,browser_help,15,MUTED)
        self.txt(34,430,"Local PC monitor" if self.desktop else "PC pairing",22,TEXT,bold=True)
        self.txt(34,472,("Token configured" if self.bridge.token else "Token not configured")+"  •  "+self.bridge.base,16,MUTED)
        if getattr(self,"vm",False):
            self.button(34,532,210,56,"Shut down",lambda:self.power("poweroff"))
            self.button(260,532,210,56,"Restart",lambda:self.power("reboot"))
        else:
            self.button(34,532,210,56,"Exit session",self.root.destroy)
        self.txt(34,611,"F11 toggles fullscreen; Esc returns home. Arrow keys steer Courier.",14,MUTED)
    def arcade(self):
        self.txt(174,101,"Arcade",30,TEXT,bold=True)
        self.tile(34,190,468,235,"Courier","Collect parcels. Avoid collisions.","courier",TEAL,lambda:self.start_game("courier"))
        self.tile(514,190,476,235,"Pulse","Tap the glowing panel in 30 seconds.","pulse",VIOLET,lambda:self.start_game("pulse"))
        self.txt(34,455,"Both games work offline. No ROMs, ads or downloads.",16,MUTED)
    def courier(self):
        g=self.game
        self.txt(174,101,"Courier",30,TEXT,bold=True)
        self.txt(990,112,"Score  "+str(g.score),20,ACCENT,"ne",True)
        x0,y0,s=34,172,36
        self.rect(x0,y0,18*s,13*s,"#24373f")
        for x in range(18):
            for y in range(13):
                self.rect(x0+x*s+1,y0+y*s+1,s-2,s-2,"#16282e")
        if g.parcel:
            x,y=g.parcel; self.rect(x0+x*s+5,y0+y*s+5,s-10,s-10,"#ffcc76")
        for i,(x,y) in enumerate(g.body):
            self.rect(x0+x*s+3,y0+y*s+3,s-6,s-6,ACCENT if i==0 else "#3e9e92")
        for x,y,label,dx,dy in [(821,298,"↑",0,-1),(737,382,"←",-1,0),(821,382,"↓",0,1),(905,382,"→",1,0)]:
            self.button(x,y,74,74,label,lambda dx=dx,dy=dy:self.steer(dx,dy))
        self.button(737,500,242,58,"Restart",lambda:self.start_game("courier"))
        if g.over:
            self.rect(132,340,454,100,PANEL)
            self.txt(359,390,"Run complete • "+str(g.score),22,TEXT,"center",True)
    def pulse(self):
        g=self.game
        self.txt(174,101,"Pulse",30,TEXT,bold=True)
        self.txt(990,112,f"{g.left}s  /  Score {g.score}",20,ACCENT,"ne",True)
        for i in range(9):
            x=34+(i%3)*322; y=180+(i//3)*137
            self.button(x,y,310,125,"●" if i==g.target and g.left else "·",lambda i=i:self.tap(i),
                        TEAL if i==g.target and g.left else PANEL)
        self.button(34,610,250,55,"Play again",lambda:self.start_game("pulse"))
        if not g.left: self.txt(315,625,"Time's up! Score: "+str(g.score),22,TEXT,bold=True)
    def loop(self):
        now=time.monotonic(); redraw=False
        while True:
            try: kind,result,error=self.mailbox.get_nowait()
            except queue.Empty: break
            self.busy=False
            if kind=="stats":
                self.metrics=result
                self.status="PC unavailable: "+error if error else "PC connected"
            elif kind=="pc-action":
                self.status="Host action failed: "+error if error else "Windows action sent."
            else:
                self.status="Browser request failed: "+error if error else "Windows browser launch requested."
            redraw=True
        if self.page=="monitor" and now-self.last_request>5 and not self.busy:
            self.refresh()
        if self.page=="courier" and self.game and not self.game.over and now-self.game_clock>=.23:
            self.game.tick(); self.game_clock=now; redraw=True
        if self.page=="pulse" and self.game and self.game.left and now-self.game_clock>=1:
            ticks=int(now-self.game_clock); self.game.left=max(0,self.game.left-ticks)
            self.game_clock+=ticks; redraw=True
        clock=time.strftime("%H:%M")
        if clock!=self.time_label:
            self.time_label=clock; redraw=True
        if redraw: self.draw()
        self.root.after(100 if self.page in ("courier","pulse") else 500,self.loop)
    def power(self,action):
        if action not in ("poweroff","reboot"):
            return
        try:
            subprocess.Popen(["doas","-n","/sbin/"+action])
            self.status="Shutting down..." if action=="poweroff" else "Restarting..."
        except OSError as error:
            self.status="Power action failed: "+str(error)
        self.draw()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--windowed",action="store_true")
    p.add_argument("--config",type=Path,default=CONFIG)
    args=p.parse_args()
    try: config=json.loads(args.config.read_text(encoding="utf-8-sig"))
    except (OSError,ValueError): config={}
    root=tk.Tk()
    Slate(root,config,args.windowed,desktop=os.name=="nt")
    root.mainloop()

if __name__=="__main__":
    main()
