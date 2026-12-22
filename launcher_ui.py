"""Dark desktop launcher interface for Vector Arena."""
import json
import os
import queue
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, simpledialog
import urllib.request
import webbrowser

BG="#101521"; SIDE="#171e2d"; PANEL="#202a3c"; EDGE="#34435a"
TEXT="#f2f5ff"; MUTED="#a6b5cc"; ACCENT="#57d4ee"; GOLD="#ffc55c"


def run(api):
    settings=api.read_settings()
    root=tk.Tk()
    root.title("Vector Arena")
    root.geometry("960x620")
    root.minsize(760,520)
    root.configure(bg=BG)
    events=queue.Queue()
    child=None
    busy=False
    page="home"
    status=tk.StringVar(value="Versionsprüfung wird gestartet …")
    url=tk.StringVar(value=settings.get("game_url",""))
    repo=tk.StringVar(value=settings.get("github_repo",""))
    shell=tk.Frame(root,bg=BG);shell.pack(fill="both",expand=True)
    side=tk.Frame(shell,bg=SIDE,width=185);side.pack(side="left",fill="y");side.pack_propagate(False)
    main=tk.Frame(shell,bg=BG);main.pack(side="left",fill="both",expand=True)
    body=tk.Frame(main,bg=BG);body.pack(fill="both",expand=True,padx=25,pady=22)
    footer=tk.Frame(main,bg=SIDE,height=35);footer.pack(fill="x",side="bottom")
    tk.Label(footer,textvariable=status,bg=SIDE,fg=MUTED,anchor="w",font=("Segoe UI",10)).pack(fill="x",padx=15,pady=7)
    tk.Label(side,text="◈  VECTOR",bg=SIDE,fg=TEXT,font=("Segoe UI",20,"bold")).pack(anchor="w",padx=16,pady=(22,0))
    tk.Label(side,text="ARENA  /  LAUNCHER",bg=SIDE,fg=ACCENT,font=("Segoe UI",9,"bold")).pack(anchor="w",padx=19,pady=(0,30))
    nav={}
    def button(parent,label,command,color=PANEL,fg=TEXT):
        b=tk.Button(parent,text=label,command=command,bg=color,fg=fg,activebackground=EDGE,
                    activeforeground=TEXT,relief="flat",bd=0,highlightthickness=0,
                    font=("Segoe UI",11,"bold"),padx=14,pady=9,cursor="hand2")
        b.bind("<Enter>",lambda e:b.configure(bg=EDGE))
        b.bind("<Leave>",lambda e:b.configure(bg=color))
        return b
    def draw(canvas):
        canvas.delete("all")
        w=max(300,canvas.winfo_width());h=max(150,canvas.winfo_height())
        for y in range(h):
            t=y/max(1,h)
            c=(int(34+22*t),int(48+14*t),int(96+40*t))
            canvas.create_line(0,y,w,y,fill="#%02x%02x%02x"%c)
        for x in range(-h,w+100,52):
            canvas.create_polygon(x,0,x+18,0,x+h+18,h,x+h,h,fill="#38477c",outline="")
        cx=w*.78;cy=h*.50;r=min(h*.35,w*.16)
        for scale,color in ((1.38,"#5662a4"),(1.19,"#485892"),(1.04,"#71c6de")):
            s=r*scale;canvas.create_oval(cx-s,cy-s,cx+s,cy+s,outline=color,width=2)
        canvas.create_oval(cx-r*.95,cy-r*.95,cx+r*.95,cy+r*.95,fill="#263d64",outline="#182b48",width=4)
        canvas.create_oval(cx-r*.76,cy-r*.78,cx+r*.76,cy+r*.78,fill="#68a5ba",outline="#24364e",width=4)
        canvas.create_polygon(cx-r*.65,cy-r*.15,cx,cy-r*.69,cx+r*.59,cy-r*.15,
                              cx+r*.30,cy+r*.48,cx-r*.37,cy+r*.45,fill="#547b9e",outline="#263a57",width=3)
        canvas.create_polygon(cx-r*.40,cy-r*.15,cx+r*.45,cy-r*.30,cx+r*.34,cy+r*.01,
                              cx-r*.32,cy+r*.12,fill="#7aebf4",outline="#263a57",width=3)
        canvas.create_polygon(cx-r*.28,cy+r*.27,cx+r*.24,cy+r*.22,cx+r*.1,cy+r*.49,
                              cx-r*.26,cy+r*.49,fill="#ffc55c",outline="#263a57",width=2)
        canvas.create_text(18,18,text="VECTOR  /  SEASON 01",fill=ACCENT,anchor="nw",font=("Segoe UI",10,"bold"))
        canvas.create_text(18,h*.43,text="VECTOR ARENA",fill=TEXT,anchor="w",font=("Segoe UI",25,"bold"))
        canvas.create_text(19,h*.43+34,text="2D BATTLE ROYALE",fill=MUTED,anchor="w",font=("Segoe UI",11,"bold"))
    def save():
        value=url.get().strip().rstrip("/")
        r=repo.get().strip()
        if value and not api.valid_url(value): raise ValueError("Bitte eine gültige HTTPS-Spieladresse eingeben.")
        import re
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",r): raise ValueError("GitHub-Repository als Besitzer/Name eingeben.")
        settings.update(game_url=value,github_repo=r,auto_update=True)
        api.SETTINGS.write_text(json.dumps(settings,indent=2),encoding="utf-8")
    def check(intent="check"):
        nonlocal busy
        if busy:return
        try:save()
        except (OSError,ValueError) as e:
            status.set(str(e));return
        busy=True;status.set("Prüfe GitHub-Release …")
        repository=settings["github_repo"]; game_url=settings["game_url"]
        def worker():
            try:
                release=api.check_release(repository)
                if release:
                    events.put(("installing",release[2]))
                    api.install_update(release)
                    events.put(("installed",None));return
                if intent=="online":
                    if not game_url:raise ValueError("Bitte zuerst die Online-Spieladresse unter Einstellungen eintragen.")
                    data=json.loads(api.request(game_url+"/api/version",10000))
                    if data.get("version")!=api.VERSION:raise ValueError("Spielserver und Launcher haben unterschiedliche Versionen.")
                events.put(("ready",intent))
            except Exception as e:events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def local_start():
        nonlocal child
        if child and child.poll() is None:
            status.set("Lokaler Server läuft bereits.");return
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        env=dict(os.environ,HOST="127.0.0.1",PORT=str(port))
        cmd=[sys.executable,"--serve"] if getattr(sys,"frozen",False) else [sys.executable,str(api.ROOT/"launcher.py"),"--serve"]
        child=subprocess.Popen(cmd,env=env,creationflags=api.NO_WINDOW)
        def wait():
            for _ in range(60):
                if child.poll() is not None:break
                try:
                    with socket.create_connection(("127.0.0.1",port),timeout=.2):
                        webbrowser.open("http://127.0.0.1:"+str(port));events.put(("local",None));return
                except OSError:time.sleep(.2)
            events.put(("error","Lokaler Server konnte nicht gestartet werden."))
        threading.Thread(target=wait,daemon=True).start()
    def poll():
        nonlocal busy
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=="installing":status.set("Installiere Version "+value+" …")
                elif kind=="installed":close();return
                elif kind=="error":busy=False;status.set("Update/Start: "+value[:100])
                elif kind=="local":busy=False;status.set("Lokales Spiel läuft.")
                elif kind=="ready":
                    busy=False;status.set("Version "+api.VERSION+" · Aktuell")
                    if value=="online":webbrowser.open(settings["game_url"])
                    elif value=="local":local_start()
        except queue.Empty:pass
        root.after(150,poll)
    def role():
        path=api.DATA/"profiles.sqlite3"
        if not path.exists():messagebox.showinfo("Lokale Rollen","Erstelle zuerst ein lokales Konto.");return
        email=simpledialog.askstring("Lokale Rollen","E-Mail des lokalen Kontos:")
        if not email:return
        value=simpledialog.askstring("Lokale Rollen","Rolle: player, developer oder admin")
        if value not in ("player","developer","admin"):return
        try:
            with sqlite3.connect(path) as db:
                if not db.execute("UPDATE accounts SET role=? WHERE email=?",(value,email.strip().lower())).rowcount:
                    raise ValueError("Konto nicht gefunden.")
            messagebox.showinfo("Lokale Rollen","Rolle gespeichert.")
        except (ValueError,sqlite3.Error) as e:messagebox.showerror("Lokale Rollen",str(e))
    def title(text,sub):
        tk.Label(body,text=text,bg=BG,fg=TEXT,font=("Segoe UI",23,"bold")).pack(anchor="w")
        tk.Label(body,text=sub,bg=BG,fg=MUTED,font=("Segoe UI",11)).pack(anchor="w",pady=(0,15))
    def show(dest):
        nonlocal page
        page=dest
        for widget in body.winfo_children():widget.destroy()
        for key,b in nav.items():b.configure(bg=ACCENT if key==dest else SIDE,fg=BG if key==dest else TEXT)
        if dest=="settings":
            title("Einstellungen","Verbindung und Update-Verhalten")
            for label,var in (("HTTPS-Spieladresse",url),("GitHub-Repository",repo)):
                tk.Label(body,text=label,bg=BG,fg=TEXT,font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(7,2))
                tk.Entry(body,textvariable=var,bg=PANEL,fg=TEXT,insertbackground=TEXT,relief="flat",
                         font=("Segoe UI",12)).pack(fill="x",ipady=8)
            tk.Label(body,text="Updates sind für den Online-Start erforderlich.",bg=BG,fg=MUTED).pack(anchor="w",pady=12)
            button(body,"Speichern",lambda:save_ui(),GOLD,BG).pack(anchor="w")
            button(body,"Lokale Rollen verwalten",role).pack(anchor="w",pady=8)
        else:
            title("Startseite" if dest=="home" else "Bibliothek","Dein Spiel und deine Updates")
            hero=tk.Canvas(body,height=200,bg=PANEL,highlightthickness=1,highlightbackground=EDGE)
            hero.pack(fill="x");hero.bind("<Configure>",lambda e:draw(hero))
            row=tk.Frame(body,bg=BG);row.pack(fill="x",pady=13)
            button(row,"▶  Online spielen",lambda:check("online"),GOLD,BG).pack(side="left")
            button(row,"Update prüfen",lambda:check()).pack(side="left",padx=8)
            button(body,"Lokal testen",lambda:check("local")).pack(anchor="w",pady=4)
            tk.Label(body,text="Online-Spiel startet im Browser. Neue Versionen werden vor dem Start installiert.",
                     bg=BG,fg=MUTED,wraplength=620,justify="left").pack(anchor="w",pady=8)
    def save_ui():
        try:save();status.set("Einstellungen gespeichert.")
        except (ValueError,OSError) as e:status.set(str(e))
    for key,label in (("home","⌂   Startseite"),("library","▣   Bibliothek"),("settings","⚙   Einstellungen")):
        b=button(side,label,lambda key=key:show(key),SIDE)
        b.pack(fill="x",padx=8,pady=3);nav[key]=b
    tk.Label(side,text="VERSION "+api.VERSION,bg=SIDE,fg=MUTED,font=("Segoe UI",9,"bold")).pack(side="bottom",anchor="w",padx=15,pady=14)
    def close():
        if child and child.poll() is None:child.terminate()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    show("home")
    root.after(150,poll)
    root.after(400,lambda:check())
    root.mainloop()
