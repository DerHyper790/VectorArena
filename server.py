"""Vector Arena — local authoritative multiplayer server. Python 3 standard library."""
import hashlib
import json
import math
import re
import os
import random
import secrets
import sqlite3
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import royale
import drop
import accounts

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "version.txt").read_text(encoding="utf-8-sig").strip()
LOCK = threading.RLock()
DB = sqlite3.connect(os.environ.get("VECTOR_DB", str(ROOT / "profiles.sqlite3")), check_same_thread=False)
DB.execute("CREATE TABLE IF NOT EXISTS profiles (token TEXT PRIMARY KEY, data TEXT NOT NULL)")
DB.commit()
accounts.init(DB)
AUTH_RATE = {}
ITEMS = json.loads((ROOT / "cosmetics.json").read_text(encoding="utf-8"))
CAT = {x["id"]: x for x in ITEMS}
MAPS = {
    "Foundry": [(220, 100, 75, 170), (705, 350, 75, 170), (390, 285, 220, 50),
                (105, 400, 115, 38), (780, 182, 115, 38)],
    "Relay": [(250, 140, 180, 45), (570, 435, 180, 45), (465, 100, 70, 145),
              (465, 375, 70, 145), (150, 300, 115, 35), (735, 285, 115, 35)],
}
MODES = ["Solo", "Duo", "Squad", "Zombies"]
USERS = {}
PARTIES = {}
ROOMS = {}
QUEUE = {}
INVITES = {}
RATE = {}
TICK = 1 / 30


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def save(u):
    if u["key"].startswith("acct_"):
        accounts.cloud_save(u["key"], u["profile"])
    DB.execute("INSERT OR REPLACE INTO profiles VALUES (?,?)",
               (u["key"], json.dumps(u["profile"])))
    DB.commit()


def daily():
    day = int(time.time() // 86400)
    rng = random.Random(day)
    return ["default"] + [x["id"] for x in rng.sample(ITEMS[1:], 5)]


def join(body):
    token = body.get("token", "")
    if isinstance(token, str) and len(token) <= 100 and token:
        key = digest(token)
        if key in USERS:
            return dict(token=token, id=USERS[key]["id"])
        account = accounts.resolve(DB, token)
        profile_key = "acct_" + account[0] if account else key
        row = DB.execute("SELECT data FROM profiles WHERE token=?", (profile_key,)).fetchone()
        cloud = accounts.cloud_load(profile_key) if account else None
        if cloud or row:
            profile = cloud or json.loads(row[0])
            key = profile_key
        elif account:
            profile = dict(version=1, name=account[1].split("@")[0][:18], credits=1500,
                           owned=["default"], equipped={"Operator":"default"}, wins=0, matches=0)
            key = profile_key
        else:
            token = ""
    else:
        token = ""
    if not token:
        token = secrets.token_urlsafe(32)
        key = digest(token)
        name = str(body.get("name", "Runner"))[:18].strip() or "Runner"
        profile = dict(version=1, name=name, credits=1500, owned=["default"],
                       equipped={"Operator": "default"}, wins=0, matches=0)
    uid = secrets.token_hex(3).upper()
    while any(u["id"] == uid for u in USERS.values()):
        uid = secrets.token_hex(3).upper()
    session_key = digest(token)
    u = dict(key=key, id=uid, profile=profile, role=account[2] if token and 'account' in locals() and account else "player", seen=time.monotonic(), party=None,
             room=None, move=[0, 0], input_at=0, seq=0, held=0)
    USERS[session_key] = u
    save(u)
    make_party(u)
    return dict(token=token, id=uid)


def make_party(u):
    pid = secrets.token_hex(5)
    p = dict(id=pid, leader=u["id"], members=[u["id"]], ready=set(),
             map="Foundry", mode="Solo", difficulty="Casual")
    PARTIES[pid] = p
    u["party"] = pid
    return p


def by_id(uid):
    return next((u for u in USERS.values() if u["id"] == uid), None)

def disconnect(u):
    room = ROOMS.get(u["room"])
    if room:
        a = room["actors"].get(u["id"])
        if a and a["alive"]:
            royale.eliminate(room, a, None, time.monotonic())
    leave_party(u)
    for key, candidate in list(USERS.items()):
        if candidate is u:
            USERS.pop(key, None)


def leave_party(u):
    p = PARTIES.get(u["party"])
    if p:
        p["ready"].discard(u["id"])
        if u["id"] in p["members"]:
            p["members"].remove(u["id"])
        QUEUE.pop(p["id"], None)
        if not p["members"]:
            PARTIES.pop(p["id"], None)
        elif p["leader"] == u["id"]:
            p["leader"] = p["members"][0]
    u["party"] = None


def command(u, b):
    action = b.get("action")
    value = b.get("value")
    p = PARTIES.get(u["party"])
    profile = u["profile"]
    if action == "dev_start":
        if u["role"] not in ("developer", "admin") or u["room"]:
            raise ValueError("Keine Berechtigung.")
        if not p or len(p["members"]) != 1:
            raise ValueError("Bitte zuerst die Party verlassen.")
        QUEUE.pop(p["id"], None)
        royale.start_room([p], globals())
        r = ROOMS[u["room"]]
        r["actors"] = {u["id"]:r["actors"][u["id"]]}
        r["dev"] = True
        r["phase"] = "play"
        r["until"] = time.monotonic()+86400
        r["started"] = time.monotonic()
        r["loot"] = []
        a = r["actors"][u["id"]]
        a.update(x=800, y=500, drop="landed", air_time=0)
        for i in range(4):
            uid = "target_"+str(i)
            r["actors"][uid] = royale.make_actor(uid, "Testziel "+str(i+1), -1, "#e5aa53", 720+i*55, 390, True, True)
            r["actors"][uid]["drop"] = "landed"
        return
    if action == "dev_grant":
        r = ROOMS.get(u["room"])
        if u["role"] not in ("developer", "admin") or not r or not r.get("dev"):
            raise ValueError("Keine Berechtigung.")
        if not isinstance(value, str) or value not in royale.ITEMS:
            raise ValueError("Unbekannter Gegenstand.")
        a = r["actors"][u["id"]]
        slot = next((i for i,v in enumerate(a["inv"]) if v is None), None)
        if slot is None:
            raise ValueError("Inventar voll.")
        grade = royale.ITEMS[value][1]
        a["inv"][slot] = value+"@"+grade
        a["counts"][slot] = royale.item_count(value)
        return
    if action == "dev_reset":
        r = ROOMS.get(u["room"])
        if u["role"] not in ("developer", "admin") or not r or not r.get("dev"):
            raise ValueError("Keine Berechtigung.")
        for i in range(4):
            uid = "target_"+str(i)
            a = royale.make_actor(uid, "Testziel "+str(i+1), -1, "#e5aa53", 720+i*55, 390, True, True)
            a["drop"] = "landed"
            r["actors"][uid] = a
        return
    if action == "name":
        if not isinstance(value, str) or not 2 <= len(value.strip()) <= 18:
            raise ValueError("Name muss 2 bis 18 Zeichen haben")
        name = "".join(c for c in value.strip() if c.isalnum() or c in " _-")
        if len(name) < 2:
            raise ValueError("Ungültiger Name")
        profile["name"] = name
        save(u)
        return
    if action == "swap":
        room = ROOMS.get(u["room"])
        if not room:
            raise ValueError("Kein aktives Match")
        royale.swap(room, room["actors"].get(u["id"]), value)
        return
    if action == "exit":
        room=ROOMS.get(u["room"])
        if room:
            a=room["actors"].get(u["id"])
            if a and a["alive"]:
                royale.eliminate(room,a,None,time.monotonic())
            u["room"]=None
            if p:
                p["ready"].discard(u["id"])
        return
    if action == "bundle":
        if u["room"] and ROOMS[u["room"]]["phase"] not in ("buy","staging"):
            raise ValueError("Shop nur in der Lobby oder Kaufphase")
        ids = [x for x in daily()[1:3] if x not in profile["owned"]]
        price = round(sum(CAT[x]["price"] for x in ids) * .85)
        if not ids or profile["credits"] < price:
            raise ValueError("Bundle nicht verfügbar")
        profile["credits"] -= price
        profile["owned"].extend(ids)
        save(u)
        return
    if action in ("buy", "equip"):
        if action == "buy" and u["room"] and ROOMS[u["room"]]["phase"] not in ("buy","staging"):
            raise ValueError("Shop nur in der Lobby oder Kaufphase")
        if not isinstance(value, str) or value not in CAT:
            raise ValueError("Unbekannter Gegenstand")
        item = CAT[value]
        if action == "buy":
            if value not in daily() or value in profile["owned"]:
                raise ValueError("Nicht im heutigen Angebot oder bereits besitzt")
            if profile["credits"] < item["price"]:
                raise ValueError("Zu wenig Credits")
            profile["credits"] -= item["price"]
            profile["owned"].append(value)
        else:
            if value not in profile["owned"]:
                raise ValueError("Gegenstand fehlt")
            profile["equipped"][item["slot"]] = value
        save(u)
        return
    if u["room"]:
        raise ValueError("Während des Matches gesperrt")
    if action == "accept":
        invite = INVITES.pop(u["id"], None)
        dest = PARTIES.get(invite[0]) if invite and invite[1] > time.monotonic() else None
        if not dest or len(dest["members"]) >= 4 or dest["id"] in QUEUE:
            raise ValueError("Einladung abgelaufen")
        if p and len(p["members"]) > 1:
            raise ValueError("Zuerst Party verlassen")
        leave_party(u)
        dest["members"].append(u["id"])
        u["party"] = dest["id"]
        return
    if not p:
        p = make_party(u)
    if action == "leave":
        leave_party(u)
        make_party(u)
    elif action == "invite":
        target = by_id(value)
        if not target or target == u or len(p["members"]) >= 4 or p["id"] in QUEUE:
            raise ValueError("Spieler nicht verfügbar")
        INVITES[target["id"]] = (p["id"], time.monotonic() + 40, u["profile"]["name"])
    elif action == "ready":
        if u["id"] in p["ready"]:
            p["ready"].remove(u["id"])
            QUEUE.pop(p["id"], None)
        else:
            p["ready"].add(u["id"])
    elif action in ("map", "mode") and p["leader"] == u["id"] and p["id"] not in QUEUE:
        choices = list(MAPS) if action == "map" else MODES
        if value and value not in choices:
            raise ValueError("Ungültige Auswahl")
        p[action] = value or choices[(choices.index(p[action]) + 1) % len(choices)]
        p["ready"].clear()
    elif action == "difficulty" and p["leader"] == u["id"] and p["id"] not in QUEUE:
        if value not in ("Casual","Standard"):
            raise ValueError("Ungültige Schwierigkeit")
        p["difficulty"]=value
        p["ready"].clear()
    elif action == "queue" and p["leader"] == u["id"]:
        if len(p["ready"]) != len(p["members"]):
            raise ValueError("Alle müssen bereit sein")
        limit = {"Solo": 1, "Duo": 2, "Squad": 4, "Zombies": 4, "Horde": 4}[p["mode"]]
        if len(p["members"]) > limit:
            raise ValueError("Party zu groß für diesen Modus")
        QUEUE[p["id"]] = time.monotonic()
    elif action == "cancel" and p["leader"] == u["id"]:
        QUEUE.pop(p["id"], None)
    else:
        raise ValueError("Aktion nicht möglich")


def matchmaking():
    now = time.monotonic()
    for pid in list(QUEUE):
        if pid not in QUEUE:
            continue
        p = PARTIES.get(pid)
        if not p or any(not by_id(x) or by_id(x)["room"] for x in p["members"]):
            QUEUE.pop(pid, None)
            continue
        joined=False
        for room in list(ROOMS.values()):
            if (room["phase"]=="staging" and room["until"]>now and room["map"]==p["map"]
                and room["mode"]==p["mode"] and room["difficulty"]==p["difficulty"]):
                if drop.add_group(room,p,globals()):
                    joined=True
                    break
        if joined:
            continue
        chosen = [p]
        count = len(p["members"])
        for other in list(QUEUE):
            q = PARTIES.get(other)
            if other == pid or not q or q["map"] != p["map"] or q["mode"] != p["mode"] or q["difficulty"] != p["difficulty"]:
                continue
            if count + len(q["members"]) <= 4:
                chosen.append(q)
                count += len(q["members"])
            if count >= 4:
                break
        if count >= 4 or now - QUEUE[pid] > 1:
            royale.start_room(chosen, globals())


def snapshot(u,room_id=None,event_id=None):
    now = time.monotonic()
    p = PARTIES.get(u["party"])
    party = None
    if p:
        party = dict(leader=p["leader"], map=p["map"], mode=p["mode"], difficulty=p["difficulty"], queued=p["id"] in QUEUE,
                     members=[dict(id=x, name=by_id(x)["profile"]["name"] if by_id(x) else "?",
                                   ready=x in p["ready"]) for x in p["members"]])
    room = ROOMS.get(u["room"])
    view = None
    if room:
        view = royale.snapshot(room, u, now)
        if room_id==room["id"] and type(event_id) is int and event_id>=0:
            view.pop("walls",None)
            view["events"]=[e for e in view["events"] if e["id"]>event_id]
    inv = INVITES.get(u["id"])
    profile = dict(u["profile"])
    profile["level"] = 1 + (profile.get("matches",0)*100 + profile.get("tags",0)*25)//500
    return dict(id=u["id"], profile=profile, role=u["role"],
                dev_items=royale.ITEMS if room and room.get("dev") else None, party=party, room=view, seq=u["seq"],
                invite=inv[2] if inv and inv[1] > now else None, shop=daily(), items=ITEMS,
                online=len(USERS))


def loop():
    last = time.monotonic()
    while True:
        now = time.monotonic()
        dt = min(.08, now-last)
        last = now
        with LOCK:
            matchmaking()
            for room in list(ROOMS.values()):
                if not any(u["room"]==room["id"] for u in USERS.values()):
                    ROOMS.pop(room["id"],None)
                    continue
                royale.simulate(room, now, dt, globals())
            for key, u in list(USERS.items()):
                if now-u["seen"] > 45:
                    room = ROOMS.get(u["room"])
                    if room:
                        a = room["actors"].get(u["id"])
                        if a and a["alive"]:
                            royale.eliminate(room, a, None, now)
                    leave_party(u)
                    USERS.pop(key, None)
                    RATE.pop(key, None)
        time.sleep(TICK)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send(self, code, data, mime="application/json; charset=utf-8"):
        payload = data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/version":
            return self.send(200, {"version":VERSION})
        if path == "/version.js":
            return self.send(200, ("window.VECTOR_VERSION=" + json.dumps(VERSION) + ";").encode(),
                             "text/javascript; charset=utf-8")
        if path == "/healthz":
            return self.send(200, {"ok":True})
        files = {"/": ("index.html", "text/html; charset=utf-8"),
                 "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                 "/style.css": ("style.css", "text/css; charset=utf-8"),
                 "/game.js": ("game.js", "text/javascript; charset=utf-8"),
                 "/preview.js": ("preview.js", "text/javascript; charset=utf-8"),
                 "/weapons.json": ("weapons.json", "application/json; charset=utf-8"),
                 "/ammo.json": ("ammo.json", "application/json; charset=utf-8"),
                 "/cosmetics.json": ("cosmetics.json", "application/json; charset=utf-8"),
                 "/operator.svg": ("operator.svg", "image/svg+xml")}
        asset=re.fullmatch(r"/assets/([a-zA-Z0-9_-]+\.(svg|png|webp|jpg))",path,re.I)
        if asset:
            file=ROOT/"assets"/asset.group(1)
            mime={"svg":"image/svg+xml","png":"image/png","webp":"image/webp","jpg":"image/jpeg"}[asset.group(2).lower()]
            if file.is_file():
                return self.send(200,file.read_bytes(),mime)
            return self.send(404,{"error":"Bild nicht gefunden"})
        if path not in files:
            return self.send(404, {"error": "Not found"})
        name, mime = files[path]
        self.send(200, (ROOT/name).read_bytes(), mime)

    def do_POST(self):
        try:
            if self.headers.get("X-Vector-Version") != VERSION:
                return self.send(426, {"error":"Ein Update ist erforderlich.", "version":VERSION})
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                return self.send(413, {"error": "Request too large"})
            b = json.loads(self.rfile.read(length))
            if not isinstance(b, dict):
                raise ValueError("Invalid request")
            with LOCK:
                if self.path == "/api/join":
                    return self.send(200, join(b))
                if self.path in ("/api/auth/login", "/api/auth/register"):
                    ip = self.client_address[0]
                    if os.getenv("VECTOR_TRUST_PROXY") == "1":
                        forwarded = self.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
                        if forwarded:
                            ip = forwarded
                    now = time.monotonic()
                    if len(AUTH_RATE) > 10000:
                        for k in list(AUTH_RATE):
                            if not any(now-t < 60 for t in AUTH_RATE[k]):
                                AUTH_RATE.pop(k, None)
                    email_key = digest(str(b.get("email", "")).strip().lower()[:254])
                    rate_keys = [("ip", ip), ("email", email_key)]
                    attempts = [[t for t in AUTH_RATE.get(k, []) if now-t < 60] for k in rate_keys]
                    if len(attempts[0]) >= 120 or len(attempts[1]) >= 10:
                        return self.send(429, {"error":"Zu viele Versuche. Bitte eine Minute warten."})
                    for key, times in zip(rate_keys, attempts):
                        AUTH_RATE[key] = times+[now]
                    token = accounts.authenticate(DB, b.get("email"), b.get("password"),
                                                  self.path.endswith("/register"))
                    account = accounts.resolve(DB, token)
                    for old in list(USERS.values()):
                        if old["key"] == "acct_" + account[0]:
                            disconnect(old)
                    return self.send(200, join({"token":token}))
                token = b.get("token", "")
                u = USERS.get(digest(token)) if isinstance(token, str) and len(token) <= 100 else None
                if not u:
                    return self.send(401, {"error": "Sitzung abgelaufen"})
                now = time.monotonic()
                u["seen"] = now
                if u["key"].startswith("acct_"):
                    account = accounts.resolve(DB, token)
                    if not account:
                        return self.send(401, {"error":"Sitzung abgelaufen"})
                    u["role"] = account[2]
                if self.path == "/api/auth/logout":
                    DB.execute("DELETE FROM auth_sessions WHERE token_hash=?", (digest(token),))
                    DB.commit()
                    disconnect(u)
                    return self.send(200, {"ok":True})
                if self.path == "/api/tick":
                    move = b.get("move", [0, 0])
                    if isinstance(move, list) and len(move) == 2 and all(type(n) in (int, float) and math.isfinite(n) for n in move):
                        x, y = [max(-1, min(1, n)) for n in move]
                        norm = max(1, math.hypot(x, y))
                        u["move"] = [x/norm, y/norm]
                        u["input_at"] = now
                    room = ROOMS.get(u["room"])
                    a = room["actors"].get(u["id"]) if room else None
                    aim=b.get("aim")
                    if (isinstance(aim,list) and len(aim)==2
                        and all(type(n) in (int,float) and math.isfinite(n) for n in aim)):
                        norm=math.hypot(*aim)
                        if norm>.001:
                            u["aim"]=[aim[0]/norm,aim[1]/norm]
                            if a:
                                a["angle"]=math.atan2(u["aim"][1],u["aim"][0])
                    actions = b.get("actions", [])
                    if isinstance(actions, list):
                        for event in actions[:20]:
                            if not isinstance(event, dict):
                                continue
                            seq, slot = event.get("seq"), event.get("slot")
                            if type(seq) is int and seq > u["seq"] and type(slot) is int and 0 <= slot <= 20:
                                u["seq"] = seq
                                if slot==20 and a:
                                    royale.energy.cancel(a)
                                    continue
                                if slot==19 and room and room["phase"] in ("flight","play") and a and a.get("drop")=="landed":
                                    royale.drop_item(room,a,event.get("index"),now)
                                    continue
                                if slot==6 and a:
                                    index=event.get("index",0)
                                    if type(index) is int and 0<=index<5:
                                        royale.use_slot(room,a,6,now,globals(),index)
                                    continue
                                if slot==0 and a:
                                    index=event.get("index",0)
                                    if type(index) is int and 0<=index<5:
                                        royale.use_slot(room,a,0,now,globals(),index)
                                    continue
                                if slot in (7,8,9,10,11):
                                    continue
                                if room and drop.action(room,a,slot):
                                    continue
                                if a:
                                    royale.use_slot(room, a, slot, now, globals())
                    return self.send(200, snapshot(u,b.get("room_id"),b.get("event_id")))
                if self.path == "/api/cmd":
                    if now - RATE.get(u["key"], -10) < .15:
                        raise ValueError("Bitte kurz warten")
                    RATE[u["key"]] = now
                    command(u, b)
                    return self.send(200, snapshot(u))
                return self.send(404, {"error": "Not found"})
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as e:
            self.send(400, {"error": str(e)})
        except Exception as e:
            print("Request error:", e, flush=True)
            self.send(500, {"error": "Serverfehler"})


def serve():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8081"))
    httpd=ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=loop, daemon=True).start()
    print(f"Vector Arena: http://{host}:{port}", flush=True)
    if "--open" in sys.argv:
        threading.Timer(.5,lambda:webbrowser.open(f"http://127.0.0.1:{port}")).start()
    httpd.serve_forever()


if __name__ == "__main__":
    serve()


