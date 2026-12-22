"""Spawn island, locked countdown, flight and parachute simulation."""
import math
import random

STAGING = 24
FLIGHT = 15


def island_point():
    t=random.random()*math.tau
    s=math.sqrt(random.random())*.78
    return 400+300*s*math.cos(t),250+165*s*math.sin(t)


def stage_actor(a):
    a["x"],a["y"]=island_point()
    a["drop"]="island"
    a["air_time"]=0
    a["jump_at"]=random.uniform(.13,.85)
    a["angle"]=random.random()*math.tau


def setup(r):
    r["phase"]="staging"
    r["until"]+=STAGING-12
    y=random.uniform(170,830)
    if random.random()<.5:
        r["route"]=[-30,y,1630,max(80,min(920,y+random.uniform(-140,140)))]
    else:
        r["route"]=[1630,y,-30,max(80,min(920,y+random.uniform(-140,140)))]
    r["plane"]=[r["route"][0],r["route"][1]]
    for a in r["actors"].values():
        stage_actor(a)
        if a["bot"]:
            a["arrive_at"]=r["started"]+random.uniform(0,12)
        if r.get("difficulty")=="Casual" and a["bot"] and not a["npc"]:
            a["hp"],a["shield"]=75,0


def add_group(r,p,ctx):
    """Replace a whole bot team while the staging room is still open."""
    import royale
    size={"Solo":1,"Duo":2,"Squad":4,"Zombies":4,"Horde":4}[r["mode"]]
    teams={}
    for a in r["actors"].values():
        teams.setdefault(a["team"],[]).append(a)
    if r["mode"]=="Horde":
        if sum(not a["bot"] for a in r["actors"].values())+len(p["members"])>4:
            return False
        team=0
    else:
        team=next((t for t,aa in teams.items() if all(a["bot"] for a in aa)),None)
        if team is None:
            return False
        for a in teams[team]:
            del r["actors"][a["id"]]
    for uid in p["members"]:
        u=ctx["by_id"](uid)
        if not u:
            continue
        item=ctx["CAT"].get(u["profile"]["equipped"].get("Operator"),ctx["CAT"]["default"])
        a=royale.make_actor(uid,u["profile"]["name"],team,item["color"],0,0)
        a["skin"]=item.get("id","default")
        a["weapon_skin"]=u["profile"]["equipped"].get("WeaponSkin")
        if r["mode"]=="Horde":
            a["mats"]=10
        stage_actor(a)
        r["actors"][uid]=a
        u["room"]=r["id"]
        u["move"]=[0,0]
    if r["mode"]!="Horde":
        count=sum(a["team"]==team for a in r["actors"].values())
        for j in range(size-count):
            uid="fill_"+str(team)+"_"+str(j)
            a=royale.make_actor(uid,"Runner "+str(team+1)+"."+str(j+1),team,"#a6b3c9",0,0,True)
            if r.get("difficulty")=="Casual":
                a["hp"],a["shield"]=75,0
            stage_actor(a)
            r["actors"][uid]=a
    ctx["QUEUE"].pop(p["id"],None)
    return True


def jump(r,a):
    a["drop"]="freefall"
    a["air_time"]=0
    a["altitude"]=1000
    a["x"]=max(20,min(1580,r["plane"][0]))
    a["y"]=max(20,min(980,r["plane"][1]))
    x1,y1,x2,y2=r["route"]
    a["angle"]=math.atan2(y2-y1,x2-x1)
    if a["bot"]:
        a["landing"]=list(__import__("royale").point(r,620))


def action(r,a,slot):
    if slot not in (14,15):
        return False
    if not a or not a["alive"] or a["bot"]:
        return True
    if slot==14 and r["phase"]=="flight" and a["drop"]=="aboard":
        jump(r,a)
    if slot==15 and a["drop"]=="freefall" and a["air_time"]>=.5:
        a["glide_start"]=a.get("altitude",1000)
        a["drop"]="glide"
        a["air_time"]=0
    return True


def advance(r,now,dt,ctx):
    import royale
    phase=r["phase"]
    if phase=="staging":
        if now>=r["until"]:
            r["phase"]="flight"
            r["flight_start"]=now
            r["until"]=now+FLIGHT
            for a in r["actors"].values():
                a["drop"]="aboard"
                a["air_time"]=0
        else:
            for a in r["actors"].values():
                if a.get("arrive_at",0)>now:
                    continue
                u=ctx["by_id"](a["id"])
                if a["bot"]:
                    if a["think"]<now or not a["target"]:
                        a["target"]=island_point()
                        a["think"]=now+3
                    dx,dy=a["target"][0]-a["x"],a["target"][1]-a["y"]
                    n=math.hypot(dx,dy) or 1
                    mx,my=dx/n,dy/n
                else:
                    mx,my=u["move"] if u and now-u["input_at"]<.4 else (0,0)
                x,y=a["x"]+mx*130*dt,a["y"]+my*130*dt
                if ((x-400)/325)**2+((y-250)/180)**2<1:
                    a["x"],a["y"]=x,y
                if mx or my:
                    a["angle"]=math.atan2(my,mx)
                if u and u.get("aim"):
                    a["angle"]=math.atan2(u["aim"][1],u["aim"][0])
        return True
    if phase not in ("flight","play"):
        return False
    if phase=="flight":
        t=max(0,min(1,(now-r["flight_start"])/FLIGHT))
        x1,y1,x2,y2=r["route"]
        r["plane"]=[x1+(x2-x1)*t,y1+(y2-y1)*t]
        for a in r["actors"].values():
            if a["drop"]=="aboard":
                a["x"],a["y"]=r["plane"]
                if (a["bot"] and t>=a["jump_at"]) or t>=1:
                    jump(r,a)
        if t>=1:
            r["phase"]="play"
            r["started"]=now
            r["until"]=now+240
            r["next_wave"]=now+5
            r["next_drop"]=now+45
    for a in r["actors"].values():
        if a["drop"] not in ("freefall","glide"):
            continue
        a["air_time"]+=dt
        if a["drop"]=="freefall":
            a["altitude"]=max(650,1000-350*a["air_time"]/5.5)
        if a["drop"]=="freefall" and a["air_time"]>=(2.8 if a["bot"] else 5.5):
            a["glide_start"]=a["altitude"]
            a["drop"]="glide"
            a["air_time"]=0
        if a["drop"]=="glide":
            a["altitude"]=max(0,a.get("glide_start",650)*(1-a["air_time"]/4.2))
        u=ctx["by_id"](a["id"])
        if a["bot"]:
            tx,ty=a.get("landing") or (800,500)
            dx,dy=tx-a["x"],ty-a["y"]
            n=math.hypot(dx,dy) or 1
            mx,my=dx/n,dy/n
        else:
            mx,my=u["move"] if u and now-u["input_at"]<.4 else (0,0)
        speed=185 if a["drop"]=="freefall" else 115
        a["x"]=max(18,min(1582,a["x"]+mx*speed*dt))
        a["y"]=max(18,min(982,a["y"]+my*speed*dt))
        if mx or my:
            a["angle"]=math.atan2(my,mx)
        if a["drop"]=="glide" and a["air_time"]>=4.2:
            if royale.blocked(r,a["x"],a["y"],18):
                ox,oy=a["x"],a["y"]
                for rad in range(25,301,25):
                    found=False
                    for j in range(16):
                        x,y=ox+rad*math.cos(j*math.tau/16),oy+rad*math.sin(j*math.tau/16)
                        if not royale.blocked(r,x,y,18):
                            a["x"],a["y"]=x,y
                            found=True
                            break
                    if found:
                        break
            a["drop"]="landed"
            a["altitude"]=0
            a["air_time"]=0
            a["landed_at"]=now
            a["think"]=now+2
    return False


def landing_info(a):
    state=a.get("drop")
    t=a.get("air_time",0)
    if state=="freefall":
        return dict(altitude=a.get("altitude",1000),land_in=max(0,5.5-t)+4.2)
    if state=="glide":
        return dict(altitude=a.get("altitude",650),land_in=max(0,4.2-t))
    return dict(altitude=0,land_in=0)


def info(r):
    return dict(plane=r.get("plane"),route=r.get("route"),staging=r["phase"]=="staging",
                flight_seconds=FLIGHT)

