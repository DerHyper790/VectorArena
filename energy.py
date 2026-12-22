"""Fictional, top-down energy actions and timed consumables."""
import math
import catalog

EMITTERS = {k:(w["range"],w["interval"],w["damage"],tuple(w["spread"]))
            for k,w in catalog.WEAPONS.items()}
POTIONS = {
    "small": (2, 25, 50, "shield"),
    "bigshield": (5, 50, 100, "shield"),
    "med": (3, 45, 100, "hp"),
    "cell": (2, 50, 100, "energy"),
    "armor": (3, 35, 100, "shield"),
}
COLORS = {"Common":"#a6aeb9","Uncommon":"#4ade80","Rare":"#3b82f6",
          "Epic":"#a855f7","Legendary":"#fbbf24","Mythic":"#fb7185"}


def split(entry):
    kind,_,grade=(entry or "").partition("@")
    return kind,grade or "Common"


def obstruction(r,x,y,dx,dy,length):
    import royale
    # Short segments stop the visual and effect at solid map geometry.
    for s in range(10,int(length)+1,10):
        if royale.blocked(r,x+dx*s,y+dy*s,1):
            return max(0,s-10)
    return length


def fire(r,a,kind,grade,now):
    import royale
    length,interval,power,offsets=EMITTERS[kind]
    tier=royale.RARITIES.get(grade,0)
    if a["cd"].get(kind,0)>now:
        return False
    a["cd"][kind]=now+(2.2 if a["bot"] and r["difficulty"]=="Casual" else interval)
    a["channel"]=None
    angle=a["angle"]
    touched=set()
    for off in offsets:
        dx,dy=math.cos(angle+off),math.sin(angle+off)
        reach=obstruction(r,a["x"],a["y"],dx,dy,length)
        target=None
        for b in r["actors"].values():
            if not b["alive"] or b["down"] or b["team"]==a["team"] or b.get("drop","landed")!="landed":
                continue
            vx,vy=b["x"]-a["x"],b["y"]-a["y"]
            along=vx*dx+vy*dy
            side=abs(vx*dy-vy*dx)
            if 0<along<reach and side<16:
                reach=along
                target=b
        if target and target["id"] not in touched:
            touched.add(target["id"])
            amount=power+3*tier+(8 if a["focus"]>now else 0)
            if a["bot"] and r["difficulty"]=="Casual":
                amount=10
            royale.hit(r,a,target,amount,now)
        royale.event(r,"beam",now,x=a["x"],y=a["y"],
                     tx=a["x"]+dx*reach,ty=a["y"]+dy*reach,
                     color=COLORS.get(grade,"#39d7ed"))
    return True


def begin(r,a,index,kind,now):
    duration,amount,cap,field=POTIONS[kind]
    if a[field]>=cap or a.get("channel"):
        return
    a["reload"]=None
    a["channel"]=dict(kind=kind,index=index,end=now+duration,x=a["x"],y=a["y"],
                      duration=duration)


def update(r,a,now,moving):
    import royale
    ch=a.get("channel")
    if not ch:
        return
    displaced=math.hypot(a["x"]-ch["x"],a["y"]-ch["y"])>1
    if moving or displaced or a["down"] or not a["alive"] or a["inv"][ch["index"]] is None:
        a["channel"]=None
        return
    if now>=ch["end"]:
        kind,_=split(a["inv"][ch["index"]])
        if kind==ch["kind"]:
            _,amount,cap,field=POTIONS[kind]
            a[field]=min(cap,a[field]+amount)
            a["inv"][ch["index"]]=None
            royale.event(r,"pickup",now,x=a["x"],y=a["y"],text="Trank verwendet")
        a["channel"]=None


def cancel(a):
    a["channel"]=None


def begin_reload(r,a,index,now):
    import royale
    if type(index) is not int or not 0<=index<5 or a.get("reload"):
        return
    kind,_=split(a["inv"][index])
    if kind not in catalog.WEAPONS:
        return
    w=catalog.WEAPONS[kind]
    if a["counts"][index]>=w["mag"]:
        return
    available=sum(a["counts"][i] for i,v in enumerate(a["inv"]) if split(v)[0]==w["ammo"])
    if not available and not a["bot"]:
        if a["cd"].get("dry_notice",0)<now:
            royale.event(r,"notice",now,text="Keine passende Munition")
            a["cd"]["dry_notice"]=now+2
        return
    cancel(a)
    a["reload"]=dict(slot=index,end=now+w["reload"],kind=kind)


def reload_update(a,now):
    ch=a.get("reload")
    if not ch or now<ch["end"]:
        return
    a["reload"]=None
    i=ch["slot"]
    if not a["alive"] or a["down"] or split(a["inv"][i])[0]!=ch["kind"]:
        return
    w=catalog.WEAPONS[ch["kind"]]
    needed=w["mag"]-a["counts"][i]
    if a["bot"]:
        a["counts"][i]=w["mag"]
        return
    for j,v in enumerate(a["inv"]):
        if split(v)[0]!=w["ammo"] or needed<=0:
            continue
        amount=min(needed,a["counts"][j])
        a["counts"][i]+=amount
        a["counts"][j]-=amount
        needed-=amount
        if a["counts"][j]==0:
            a["inv"][j]=None

