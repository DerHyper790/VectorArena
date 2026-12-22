"""Editable game-item definitions. Loaded once when the server starts."""
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
RARITIES={"Common","Uncommon","Rare","Epic","Legendary","Mythic"}

def read(name):
    return json.loads((ROOT/name).read_text(encoding="utf-8"))

AMMO=read("ammo.json")
WEAPONS=read("weapons.json")
if not AMMO or not WEAPONS:
    raise ValueError("Mindestens eine Waffe und eine Munitionsart sind erforderlich")
for key,entry in AMMO.items():
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",key) or not 1<=entry["pack"]<=999:
        raise ValueError(f"Ungültige Munition: {key}")
for key,w in WEAPONS.items():
    if (not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",key) or w["rarity"] not in RARITIES
        or w["ammo"] not in AMMO or not re.fullmatch(r"[a-zA-Z0-9_-]+\.(svg|png|webp|jpg)",w["image"],re.I)
        or not 1<=w["mag"]<=999 or min(w["reload"],w["range"],w["interval"],w["damage"],w["weight"])<=0
        or type(w.get("min_spawn",0)) is not int or not 0<=w.get("min_spawn",0)<=100
        or not isinstance(w["spread"],list) or not 1<=len(w["spread"])<=12):
        raise ValueError(f"Ungültige Waffe: {key}")
