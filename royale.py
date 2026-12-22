"""Authoritative top-down survival arena and cooperative horde simulation."""
import math
import random
import secrets
import drop
import energy
import catalog

W, H = 1600, 1000
ITEMS = {
    "dash": ("Dash", "Common", "ability"),
    "guard": ("Schild", "Common", "ability"),
    "focus": ("Fokus", "Epic", "ability"),
    "med": ("Medkit", "Rare", "consumable"),
    "cell": ("Energiezelle", "Rare", "consumable"),
    "armor": ("Schildzelle", "Epic", "consumable"),
    "wood": ("Material", "Common", "resource"),
    "small": ("Kleiner Schildtrank", "Uncommon", "consumable"),
    "bigshield": ("Großer Schildtrank", "Rare", "consumable"),
}
RARITIES = {"Common": 0, "Uncommon": 1, "Rare": 2, "Epic": 3, "Legendary": 4, "Mythic": 5}
ITEMS.update({k:(w["name"],w["rarity"],"weapon") for k,w in catalog.WEAPONS.items()})
ITEMS.update({k:(v["name"],"Common","ammo") for k,v in catalog.AMMO.items()})
POIS = {
    "Foundry": [(250,180),(650,160),(1120,180),(1300,520),(950,720),(480,720),(140,520)],
    "Relay": [(220,220),(680,250),(1150,210),(1250,670),(760,720),(290,690)],
}


def dist(a,b):
    return math.hypot(a["x"]-b["x"],a["y"]-b["y"])


def walls_for(name):
    walls, doors = [], []
    for x,y in POIS[name]:
        # A small building with a doorway and a separate movable door.
        walls.extend([(x,y,135,13),(x,y+13,13,95),(x+122,y+13,13,95),
                      (x,y+95,48,13),(x+87,y+95,48,13)])
        doors.append(dict(x=x+48,y=y+95,w=39,h=13,open=False))
    walls.extend([(520,390,90,35),(950,420,65,90),(760,560,95,28),
                  (340,460,55,60),(1190,390,75,30),(1060,620,85,32)])
    return walls, doors


def blocked(r,x,y,rad=12):
    if x<rad or x>W-rad or y<rad or y>H-rad:
        return True
    rects=r["walls"]+[ (d["x"],d["y"],d["w"],d["h"]) for d in r["doors"] if not d["open"] ]+r["builds"]
    return any(x+rad>a and x-rad<a+w and y+rad>b and y-rad<b+h for a,b,w,h in rects)


def point(r, radius=700):
    for _ in range(200):
        t=random.random()*math.tau
        s=math.sqrt(random.random())*radius
        x,y=800+math.cos(t)*s,500+math.sin(t)*s
        if not blocked(r,x,y,22):
            return x,y
    return 800,500


def item_count(kind):
    if kind in catalog.WEAPONS:
        return catalog.WEAPONS[kind]["mag"]
    if kind in catalog.AMMO:
        return catalog.AMMO[kind]["pack"]
    return 0


def loot(r,x,y,kind=None,rarity=None,count=None):
    if kind is None:
        roll=random.random()
        if roll<.52:
            keys=list(catalog.WEAPONS)
            kind=random.choices(keys,[catalog.WEAPONS[k]["weight"] for k in keys])[0]
        elif roll<.73:
            kind=random.choice(list(catalog.AMMO))
        else:
            kind=random.choice(["small","bigshield","med","cell","focus"])
    if kind in catalog.WEAPONS:
        rarity=catalog.WEAPONS[kind]["rarity"]
    elif rarity is None:
        rarity=random.choices(list(RARITIES),[32,28,21,12,6,1])[0]
    r["loot"].append(dict(id=secrets.token_hex(4),x=x,y=y,kind=kind,rarity=rarity,
                          count=item_count(kind) if count is None else count))


def make_actor(uid,name,team,color,x,y,bot=False,npc=False):
    return dict(id=uid,name=name,team=team,color=color,skin="default",weapon_skin=None,x=x,y=y,angle=0,bot=bot,npc=npc,
                hp=100,shield=0,energy=100,score=0,tags=0,alive=True,down=0,
                guard=0,focus=0,cd={},inv=[None,None,None,None,None],counts=[0]*5,reload=None,
                mats=0,think=0,target=None,last_hit=None)


def event(r,kind,now,**kw):
    r["event_id"]+=1
    r["events"].append(dict(id=r["event_id"],kind=kind,at=now,**kw))
    r["events"]=r["events"][-50:]


def start_room(groups,ctx):
    import time
    now=time.monotonic()
    p=groups[0]
    mode=p["mode"]
    walls,doors=walls_for(p["map"])
    r=dict(id=secrets.token_hex(5),map=p["map"],mode=mode,difficulty=p.get("difficulty","Casual"),phase="buy",until=now+12,
           started=now,actors={},walls=walls,doors=doors,builds=[],loot=[],events=[],
           event_id=0,radius=900,base=dict(x=800,y=500,hp=500,max_hp=500,level=1),structures=[],wave=0,
           next_wave=0,next_drop=now+40,winner=None,finished=False)
    team_size={"Solo":1,"Duo":2,"Squad":4,"Zombies":4,"Horde":4}[mode]
    teams=0
    for group in groups:
        if mode=="Horde":
            team=0
        else:
            team=teams
            teams+=1
        x,y=(800+random.randint(-65,65),500+random.randint(-65,65)) if mode=="Horde" else point(r)
        if blocked(r,x,y):
            x,y=800,500
        for j,uid in enumerate(group["members"]):
            u=ctx["by_id"](uid)
            if not u:
                continue
            item=ctx["CAT"].get(u["profile"]["equipped"].get("Operator"),ctx["CAT"]["default"])
            ax,ay=x+j*18,y
            if blocked(r,ax,ay):
                ax,ay=x,y
            r["actors"][uid]=make_actor(uid,u["profile"]["name"],team,item["color"],ax,ay)
            r["actors"][uid]["skin"]=item.get("id","default")
            r["actors"][uid]["weapon_skin"]=u["profile"]["equipped"].get("WeaponSkin")
            if mode=="Horde":
                r["actors"][uid]["mats"]=10
            u["room"]=r["id"]
            u["move"]=[0,0]
        ctx["QUEUE"].pop(group["id"],None)
    if mode!="Horde":
        for team in range(teams):
            members=sum(a["team"]==team for a in r["actors"].values())
            for j in range(team_size-members):
                uid="bot_"+str(team)+"_"+str(j)
                x,y=point(r)
                r["actors"][uid]=make_actor(uid,"Runner "+str(team+1)+"."+str(j+1),team,"#e879f9",x,y,True)
        total={"Solo":12,"Duo":6,"Squad":4,"Zombies":4}[mode]
        for team in range(teams,total):
            x,y=point(r)
            for j in range(team_size):
                uid="bot_"+str(team)+"_"+str(j)
                ax,ay=x+j*16,y
                if blocked(r,ax,ay):
                    ax,ay=x,y
                r["actors"][uid]=make_actor(uid,"Runner "+str(team+1)+"."+str(j+1),team,"#a6b3c9",ax,ay,True)
    for _ in range(72):
        x,y=point(r,780)
        if random.random()<.25:
            r["loot"].append(dict(id=secrets.token_hex(4),x=x,y=y,kind="crate",
                                  rarity=random.choices(list(RARITIES),[25,25,25,15,8,2])[0]))
        else:
            loot(r,x,y)
    for kind,w in catalog.WEAPONS.items():
        for _ in range(w.get("min_spawn",0)):
            x,y=point(r,780)
            loot(r,x,y,kind)
    drop.setup(r)
    ctx["ROOMS"][r["id"]]=r


def eliminate(r,a,source,now):
    if not a["alive"]:
        return
    a["alive"]=False
    a["down"]=0
    if source and source["id"]!=a["id"]:
        source["tags"]+=1
        source["score"]+=100
    for i,kind in enumerate(a["inv"]):
        if kind:
            base,_,grade=kind.partition("@")
            if base in ITEMS:
                loot(r,a["x"]+random.randint(-15,15),a["y"]+random.randint(-15,15),base,grade or "Common",a["counts"][i])
    event(r,"out",now,text=(source["name"]+" · "+a["name"]) if source else a["name"]+" · Zone")


def hit(r,a,b,amount,now):
    if not b["alive"] or b["down"] or b["guard"]>now:
        return
    if (r.get("difficulty")=="Casual" and a and a["bot"] and not b["bot"]
        and now-b.get("landed_at",now)>0 and now-b.get("landed_at",now)<25):
        return
    energy.cancel(b)
    absorbed=min(b["shield"],amount)
    b["shield"]-=absorbed
    b["hp"]-=amount-absorbed
    b["last_hit"]=a["id"] if a else None
    event(r,"tag",now,x=b["x"],y=b["y"],amount=amount,critical=bool(a and a["focus"]>now))
    if b["hp"]<=0:
        allies=[x for x in r["actors"].values() if x["team"]==b["team"] and x["id"]!=b["id"] and x["alive"] and not x["down"] and not x["npc"]]
        if allies and not b["npc"] and r["mode"]!="Solo":
            b["down"]=now+12
            b["hp"]=1
            event(r,"out",now,text=b["name"]+" · am Boden")
        else:
            eliminate(r,b,a,now)


def open_crate(r,l,now):
    r["loot"].remove(l)
    rewards=[random.choices(list(catalog.WEAPONS),[w["weight"] for w in catalog.WEAPONS.values()])[0],
             random.choice(["small","bigshield","med"]),None]
    for i,k in enumerate(rewards):
        x,y=l["x"]+(i-1)*19,l["y"]+18
        if blocked(r,x,y,3):
            x,y=l["x"],l["y"]
        loot(r,x,y,k,l["rarity"] if i==0 else None)
    event(r,"crate",now,x=l["x"],y=l["y"],text="Kiste geöffnet")


def interact(r,a,now,pickup_index=None):
    # Revive first, then doors and loot.
    for b in r["actors"].values():
        if b["alive"] and b["down"] and b["team"]==a["team"] and dist(a,b)<55:
            b["down"]=0
            b["hp"]=40
            event(r,"revive",now,x=b["x"],y=b["y"])
            return
    for d in r["doors"]:
        if math.hypot(a["x"]-(d["x"]+d["w"]/2),a["y"]-(d["y"]+d["h"]/2))<48:
            d["open"]=not d["open"]
            return
    nearby=sorted((l for l in r["loot"] if dist(a,l)<48),key=lambda l:dist(a,l))
    if not nearby:
        return
    l=nearby[0]
    kind=l["kind"]
    if kind=="crate":
        open_crate(r,l,now)
        return
    if kind=="wood":
        a["mats"]+=5
    elif kind in ITEMS:
        if pickup_index is not None and (type(pickup_index) is not int or not 0<=pickup_index<5):
            return
        if kind in catalog.AMMO:
            stack=next((i for i,v in enumerate(a["inv"]) if energy.split(v)[0]==kind),None)
            if stack is not None:
                a["counts"][stack]+=l.get("count",item_count(kind))
                r["loot"].remove(l)
                event(r,"pickup",now,x=a["x"],y=a["y"],text=ITEMS[kind][0])
                return
        if pickup_index is None and None not in a["inv"]:
            event(r,"notice",now,text="Inventar voll · X lässt den gewählten Slot fallen")
            return
        if None in a["inv"]:
            idx=pickup_index if pickup_index is not None and a["inv"][pickup_index] is None else a["inv"].index(None)
        else:
            idx=pickup_index
        previous=a["inv"][idx]
        if previous:
            old_kind,old_grade=energy.split(previous)
            loot(r,a["x"],a["y"],old_kind,old_grade,a["counts"][idx])
        a["inv"][idx]=kind+"@"+l["rarity"]
        a["counts"][idx]=l.get("count",item_count(kind))
        if a.get("reload") and a["reload"]["slot"]==idx:
            a["reload"]=None
    r["loot"].remove(l)
    event(r,"pickup",now,x=a["x"],y=a["y"],text=ITEMS.get(kind,(kind,))[0])


def use_slot(r,a,slot,now,ctx,pickup_index=None):
    allowed=r["phase"] in ("flight","play") and a.get("drop","landed")=="landed"
    if not allowed or not a["alive"] or a["down"] or a["npc"]:
        return
    if slot in (12,13):
        u=ctx["by_id"](a["id"])
        cosmetic="Emote" if slot==12 else "Spray"
        item=u and u["profile"]["equipped"].get(cosmetic)
        if item and a["cd"].get(cosmetic,0)<=now:
            a["cd"][cosmetic]=now+4
            event(r,cosmetic.lower(),now,x=a["x"],y=a["y"],text=a["name"]+" · "+cosmetic)
        return
    if slot==6:
        interact(r,a,now,pickup_index)
        return
    if slot in (7,8,9,10,11):
        return
    if slot==0:
        energy.begin_reload(r,a,0 if pickup_index is None else pickup_index,now)
        return
    if not 1<=slot<=5:
        return
    if a.get("channel") and a["channel"]["index"]!=slot-1:
        energy.cancel(a)
    entry=a["inv"][slot-1]
    if not entry:
        return
    kind,_,grade=entry.partition("@")
    tier=RARITIES.get(grade,0)
    if a["cd"].get(kind,0)>now:
        return
    if kind in energy.EMITTERS:
        i=slot-1
        if a.get("reload"):
            return
        if a["counts"][i]<=0:
            energy.begin_reload(r,a,i,now)
        elif energy.fire(r,a,kind,grade,now):
            a["counts"][i]-=1
    elif kind=="dash" and a["energy"]>=25:
        a["energy"]-=25
        a["cd"][kind]=now+3
        for _ in range(12):
            x=a["x"]+math.cos(a["angle"])*5
            y=a["y"]+math.sin(a["angle"])*5
            if blocked(r,x,y):
                break
            a["x"],a["y"]=x,y
        event(r,"pulse",now,x=a["x"],y=a["y"])
    elif kind=="guard" and a["energy"]>=30:
        a["energy"]-=30
        a["cd"][kind]=now+9
        a["guard"]=now+3
    elif kind=="focus" and a["energy"]>=20:
        a["energy"]-=20
        a["cd"][kind]=now+10
        a["focus"]=now+4+tier
    elif kind in energy.POTIONS:
        energy.begin(r,a,slot-1,kind,now)


def swap(r,a,value):
    try:
        i,j=[int(x) for x in value.split(",")]
    except (ValueError,AttributeError):
        raise ValueError("Ungültige Slots")
    if not (0<=i<5 and 0<=j<5) or not a or not a["alive"]:
        raise ValueError("Ungültige Slots")
    energy.cancel(a)
    a["inv"][i],a["inv"][j]=a["inv"][j],a["inv"][i]
    a["counts"][i],a["counts"][j]=a["counts"][j],a["counts"][i]
    a["reload"]=None


def drop_item(r,a,index,now):
    if not a or not a["alive"] or type(index) is not int or not 0<=index<5:
        return
    entry=a["inv"][index]
    if not entry:
        return
    kind,grade=energy.split(entry)
    if kind not in ITEMS:
        return
    energy.cancel(a)
    a["inv"][index]=None
    loot(r,a["x"],a["y"],kind,grade,a["counts"][index])
    a["counts"][index]=0
    a["reload"]=None
    event(r,"pickup",now,x=a["x"],y=a["y"],text="Gegenstand abgelegt")


def move(r,a,mx,my,dt):
    if mx or my:
        a["angle"]=math.atan2(my,mx)
    speed=(105 if r.get("difficulty")=="Casual" else 145) if a["npc"] else (110 if a["bot"] and r.get("difficulty")=="Casual" else 175)
    x,y=a["x"]+mx*speed*dt,a["y"]+my*speed*dt
    if not blocked(r,x,a["y"]):
        a["x"]=x
    if not blocked(r,a["x"],y):
        a["y"]=y


def steer(r,a,tx,ty):
    dx,dy=tx-a["x"],ty-a["y"]
    norm=math.hypot(dx,dy)
    if norm<5:
        return 0,0
    dx,dy=dx/norm,dy/norm
    for turn in (0,.55,-.55,1.1,-1.1,1.7,-1.7,2.4,-2.4):
        x=dx*math.cos(turn)-dy*math.sin(turn)
        y=dx*math.sin(turn)+dy*math.cos(turn)
        if not blocked(r,a["x"]+x*24,a["y"]+y*24):
            return x,y
    return -dy,dx


def finish(r,winner,now,ctx):
    if r["finished"]:
        return
    r["finished"]=True
    r["winner"]=winner
    r["phase"]="results"
    r["until"]=now+12
    for a in r["actors"].values():
        u=ctx["by_id"](a["id"])
        if u and u["room"]==r["id"]:
            profile=u["profile"]
            won=winner is not None and a["team"]==winner
            profile["credits"]+=100+a["score"]//5+(150 if won else 0)
            profile["matches"]+=1
            profile["wins"]+=int(won)
            profile["tags"]=profile.get("tags",0)+a["tags"]
            try:
                ctx["save"](u)
            except Exception as e:
                print("Save failed:",e,flush=True)


def simulate(r,now,dt,ctx):
    if r["phase"]=="results":
        if now>=r["until"]:
            for a in r["actors"].values():
                u=ctx["by_id"](a["id"])
                if u and u["room"]==r["id"]:
                    u["room"]=None
                    p=ctx["PARTIES"].get(u["party"])
                    if p:
                        p["ready"].clear()
            ctx["ROOMS"].pop(r["id"],None)
        return
    if drop.advance(r,now,dt,ctx):
        return
    elapsed=now-r["started"] if r["phase"]=="play" else 0
    if r["mode"]=="Horde":
        for s in r["structures"]:
            if s["kind"]=="collector" and now>=s["next"]:
                for a in r["actors"].values():
                    if a["alive"] and not a["npc"]:
                        a["mats"]+=1
                s["next"]=now+5
            elif s["kind"]=="relay" and now>=s["next"]:
                if math.hypot(s["rect"][0]+18-800,s["rect"][1]+18-500)<180:
                    r["base"]["hp"]=min(r["base"]["max_hp"],r["base"]["hp"]+6)
                s["next"]=now+4
    if r.get("dev"):
        pass
    elif r["mode"]!="Horde":
        grace=30 if r.get("difficulty")=="Casual" else 15
        progress=max(0,min(1,(elapsed-grace)/(220-grace)))
        r["radius"]=900-(900-55)*progress
        if r["phase"]=="play" and now>=r["next_drop"]:
            x,y=point(r,max(60,r["radius"]*.65))
            loot(r,x,y,"bigshield","Mythic")
            event(r,"drop",now,x=x,y=y)
            r["next_drop"]=now+40
        if r["phase"]=="play" and r["mode"]=="Zombies" and now>=r["next_wave"]:
            r["wave"]+=1
            for i in range(2+min(4,r["wave"]) if r["difficulty"]=="Casual" else 3+min(5,r["wave"])):
                x,y=point(r,min(700,r["radius"]*.8))
                uid="z_"+str(r["wave"])+"_"+str(i)
                r["actors"][uid]=make_actor(uid,"Horde", -1,"#86efac",x,y,True,True)
            r["next_wave"]=now+25
            event(r,"wave",now,text="Horde in der Zone")
    elif now>=r["next_wave"]:
        r["wave"]+=1
        if r["wave"]>5:
            finish(r,0,now,ctx)
            return
        for i in range(2+r["wave"] if r["difficulty"]=="Casual" else 3+r["wave"]*2):
            t=random.random()*math.tau
            x,y=800+math.cos(t)*410,500+math.sin(t)*410
            if blocked(r,x,y):
                x,y=point(r,440)
            uid="z_"+str(r["wave"])+"_"+str(i)
            r["actors"][uid]=make_actor(uid,"Horde "+str(r["wave"]),-1,"#86efac",x,y,True,True)
        r["next_wave"]=now+28
        event(r,"wave",now,text="Welle "+str(r["wave"]))
    for a in list(r["actors"].values()):
        if not a["alive"] or a.get("drop","landed")!="landed":
            continue
        if a["down"]:
            if a["down"]<=now:
                eliminate(r,a,r["actors"].get(a["last_hit"]),now)
            continue
        a["energy"]=min(100,a["energy"]+dt*10)
        u=ctx["by_id"](a["id"]) if not a["bot"] else None
        moving=bool(u and now-u["input_at"]<.4 and any(u["move"]))
        energy.update(r,a,now,moving)
        energy.reload_update(a,now)
        if not r.get("dev") and r["phase"]=="play" and r["mode"]!="Horde" and math.hypot(a["x"]-800,a["y"]-500)>r["radius"]:
            if a["cd"].get("zone",0)<=now:
                a["cd"]["zone"]=now+1
                a["hp"]-=5 if r.get("difficulty")=="Casual" else 10
                if a["hp"]<=0:
                    eliminate(r,a,None,now)
                    continue
        if a["bot"]:
            if r.get("dev"):
                continue
            enemies=[b for b in r["actors"].values() if b["alive"] and not b["down"] and b["team"]!=a["team"]]
            enemy=min(enemies,key=lambda b:dist(a,b),default=None)
            if a["npc"]:
                for s in r["structures"]:
                    x,y,w,h=s["rect"]
                    if math.hypot(a["x"]-x-w/2,a["y"]-y-h/2)<45 and a["cd"].get("build",0)<=now:
                        s["hp"]-=18
                        a["cd"]["build"]=now+1
                        if s["hp"]<=0:
                            r["builds"].remove(s["rect"])
                            r["structures"].remove(s)
                        break
                if r["mode"]=="Zombies":
                    tx,ty=(enemy["x"],enemy["y"]) if enemy else (800,500)
                    if enemy and dist(a,enemy)<42 and a["cd"].get("bite",0)<=now:
                        a["cd"]["bite"]=now+1.5
                        hit(r,a,enemy,10 if r["difficulty"]=="Casual" else 18,now)
                elif enemy and dist(a,enemy)<70:
                    tx,ty=enemy["x"],enemy["y"]
                    if dist(a,enemy)<42 and a["cd"].get("bite",0)<=now:
                        a["cd"]["bite"]=now+1.5
                        hit(r,a,enemy,10 if r["difficulty"]=="Casual" else 18,now)
                else:
                    tx,ty=r["base"]["x"],r["base"]["y"]
                    if math.hypot(a["x"]-tx,a["y"]-ty)<50 and a["cd"].get("base",0)<=now:
                        r["base"]["hp"]-=12
                        a["cd"]["base"]=now+1.5
            elif not any(energy.split(v)[0] in energy.EMITTERS for v in a["inv"] if v):
                targets=[l for l in r["loot"] if l["kind"] in energy.EMITTERS or l["kind"]=="crate"]
                item=min(targets,key=lambda l:dist(a,l),default=None)
                if item and dist(a,item)<36:
                    if item["kind"]=="crate":
                        open_crate(r,item,now)
                    else:
                        idx=next((i for i,v in enumerate(a["inv"]) if v is None),None)
                        if idx is not None:
                            a["inv"][idx]=item["kind"]+"@"+item["rarity"]
                            a["counts"][idx]=item.get("count",item_count(item["kind"]))
                            r["loot"].remove(item)
                tx,ty=(item["x"],item["y"]) if item else (800,500)
            elif enemy and dist(a,enemy)<170:
                tx,ty=enemy["x"],enemy["y"]
                if dist(a,enemy)<(165 if r.get("difficulty")=="Casual" else 300):
                    a["angle"]=math.atan2(enemy["y"]-a["y"],enemy["x"]-a["x"])
                    idx=next(i for i,v in enumerate(a["inv"]) if energy.split(v)[0] in energy.EMITTERS)
                    use_slot(r,a,idx+1,now,ctx)
            elif math.hypot(a["x"]-800,a["y"]-500)>r["radius"]*.7:
                tx,ty=800,500
            else:
                if a["think"]<now or not a["target"]:
                    a["think"]=now+4
                    a["target"]=point(r,min(650,r["radius"]*.7))
                tx,ty=a["target"]
            mx,my=steer(r,a,tx,ty)
        else:
            u=ctx["by_id"](a["id"])
            mx,my=u["move"] if u and now-u["input_at"]<.4 else (0,0)
        move(r,a,mx,my,dt)
        if u and u.get("aim"):
            a["angle"]=math.atan2(u["aim"][1],u["aim"][0])
    if r.get("dev"):
        return
    if r["mode"]=="Horde":
        if r["base"]["hp"]<=0:
            finish(r,None,now,ctx)
            return
        alive=[a for a in r["actors"].values() if a["alive"] and not a["npc"]]
        if not alive:
            finish(r,None,now,ctx)
    else:
        teams={a["team"] for a in r["actors"].values() if a["alive"] and not a["npc"]}
        if len(teams)<=1:
            finish(r,next(iter(teams),None),now,ctx)
        elif now>=r["until"]:
            counts={t:sum(a["alive"] and a["team"]==t for a in r["actors"].values()) for t in teams}
            best=max(counts,key=counts.get)
            finish(r,best,now,ctx)
    r["events"]=[e for e in r["events"] if now-e["at"]<4]


def snapshot(r,u,now):
    me=r["actors"].get(u["id"])
    camera=me if me and me["alive"] else next((a for a in r["actors"].values()
        if a["alive"] and me and a["team"]==me["team"]),None)
    if not camera:
        camera=next((a for a in r["actors"].values() if a["alive"] and not a["npc"]),me)
    actors=[]
    for a in r["actors"].values():
        if r["phase"]=="staging" and a.get("arrive_at",0)>now:
            continue
        if a!=me and a!=camera and not (me and a["team"]==me["team"]) and (not camera or dist(a,camera)>640):
            continue
        fields=("id","name","team","color","skin","weapon_skin","x","y","angle","bot","npc","hp","shield","energy","score","tags","alive","mats")
        held=next((energy.split(v)[0] for v in a["inv"] if v and energy.split(v)[0] in energy.EMITTERS),None)
        actors.append({k:a[k] for k in fields}|({"inv":a["inv"],"counts":a["counts"],
                      "reload_left":max(0,a["reload"]["end"]-now) if a.get("reload") else 0} if a==me else {})|
                      dict(held=held)|drop.landing_info(a)|
                      dict(drop=a.get("drop","landed"),air_time=a.get("air_time",0),
                           channel=(dict(kind=a["channel"]["kind"],duration=a["channel"]["duration"],
                               left=max(0,a["channel"]["end"]-now)) if a.get("channel") and a==me else None),
                           down=max(0,a["down"]-now) if a["down"] else 0,
                           guard=a["guard"]>now,focus=a["focus"]>now,
                           cd={k:max(0,v-now) for k,v in a["cd"].items()} if a==me else {}))
    return dict(id=r["id"],map=r["map"],mode=r["mode"],phase=r["phase"],difficulty=r["difficulty"],
                deployment=drop.info(r),
                time=max(0,r["until"]-now),actors=actors,walls=r["walls"],doors=r["doors"],
                shrink_in=max(0,(30 if r["difficulty"]=="Casual" else 15)-(now-r["started"])) if r["phase"]=="play" else 30,
                builds=r["builds"],structures=r["structures"],loot=[l for l in r["loot"] if camera and dist(l,camera)<700],
                camera=camera["id"] if camera else None,
                remaining=sum(a["alive"] and not a["npc"] and
                    (r["phase"]!="staging" or a.get("arrive_at",0)<=now) for a in r["actors"].values()),
                radius=r["radius"],center=[800,500],
                base=r["base"],wave=r["wave"],winner=r["winner"],events=r["events"],
                items=ITEMS)

