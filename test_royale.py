import time
import unittest
import royale
import drop
import energy


class RoyaleTests(unittest.TestCase):
    def context(self, mode="Solo", ready=True):
        user = dict(id="ABC", profile=dict(name="Tester", equipped={"Operator":"default"},
                                          credits=1500, wins=0, matches=0),
                    room=None, move=[0,0], input_at=0)
        room = {}
        ctx = dict(by_id=lambda uid: user if uid == "ABC" else None,
                   CAT={"default":{"color":"#a6b3c9"}}, ROOMS=room, QUEUE={},
                   PARTIES={}, save=lambda u: None)
        group = dict(id="party", members=["ABC"], map="Foundry", mode=mode)
        royale.start_room([group],ctx)
        r=next(iter(room.values()))
        if ready:
            now=time.monotonic()
            r["phase"]="play"
            r["started"]=now
            r["until"]=now+240
            r["next_wave"]=now+2
            for a in r["actors"].values():
                a["drop"]="landed"
                a["x"],a["y"]=royale.point(r)
        return r, ctx, user

    def test_empty_start_and_late_join(self):
        r,ctx,u=self.context(ready=False)
        a=r["actors"]["ABC"]
        self.assertEqual(a["inv"],[None]*5)
        self.assertEqual(a["shield"],0)
        other=dict(id="DEF",profile=dict(name="Other",equipped={"Operator":"default"}),room=None)
        ctx["by_id"]=lambda uid: {"ABC":u,"DEF":other}.get(uid)
        self.assertTrue(drop.add_group(r,dict(id="second",members=["DEF"]),ctx))
        self.assertEqual(r["actors"]["DEF"]["inv"],[None]*5)
        self.assertEqual(r["actors"]["DEF"]["shield"],0)

    def test_bot_collects_before_using(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        b=next(x for x in r["actors"].values() if x["bot"])
        r["actors"]={a["id"]:a,b["id"]:b}
        r["walls"],r["doors"],r["builds"]=[],[],[]
        b["x"],b["y"]=600,500
        r["loot"]=[dict(id="l",x=600,y=500,kind="pulse",rarity="Rare")]
        royale.simulate(r,time.monotonic(),.03,ctx)
        self.assertIn("pulse@Rare",b["inv"])

    def test_selected_slot_pickup_and_reorder(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["inv"][2]="small@Rare"
        r["doors"]=[]
        r["loot"]=[dict(id="l",x=a["x"],y=a["y"],kind="pump",rarity="Epic")]
        royale.use_slot(r,a,6,10,ctx,pickup_index=2)
        self.assertEqual(a["inv"],["pump@Epic",None,"small@Rare",None,None])
        royale.swap(r,a,"0,1")
        self.assertEqual(a["inv"][1],"pump@Epic")

    def test_gold_scar_and_pump_spawn(self):
        r,ctx,u=self.context()
        scars=[l for l in r["loot"] if l["kind"]=="scar"]
        self.assertGreaterEqual(len(scars),1)
        self.assertTrue(all(l["rarity"]=="Legendary" for l in scars))
        self.assertGreaterEqual(sum(l["kind"]=="pump" for l in r["loot"]),3)

    def test_ammo_reload_and_drop_preserve_counts(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["inv"]=["scar@Legendary","ammo_medium@Common",None,None,None]
        a["counts"]=[2,30,0,0,0]
        royale.use_slot(r,a,0,10,ctx,pickup_index=0)
        energy.reload_update(a,12)
        self.assertEqual(a["counts"][0],2)
        energy.reload_update(a,12.5)
        self.assertEqual(a["counts"][:2],[24,8])
        royale.drop_item(r,a,0,13)
        self.assertEqual(next(l for l in reversed(r["loot"]) if l["kind"]=="scar")["count"],24)

    def test_full_inventory_replaces_selected(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["inv"]=["small"]*5
        r["doors"]=[]
        r["loot"]=[dict(id="l",x=a["x"],y=a["y"],kind="pump",rarity="Common",count=3)]
        royale.use_slot(r,a,6,10,ctx,pickup_index=3)
        self.assertEqual(a["inv"][3],"pump@Common")
        self.assertEqual(a["counts"][3],3)
        self.assertTrue(any(l["kind"]=="small" for l in r["loot"]))

    def test_early_landing_can_move_and_collect(self):
        r,ctx,u=self.context()
        now=time.monotonic()
        r["phase"]="flight"
        r["flight_start"]=now
        r["until"]=now+15
        r["walls"],r["doors"],r["builds"]=[],[],[]
        a=r["actors"]["ABC"]
        a["x"],a["y"]=600,500
        u["move"],u["input_at"]=[1,0],now
        r["loot"]=[dict(id="l",x=600,y=500,kind="pump",rarity="Common",count=5)]
        royale.use_slot(r,a,6,now,ctx,0)
        self.assertEqual(a["inv"][0],"pump@Common")
        royale.simulate(r,now,.03,ctx)
        self.assertGreater(a["x"],600)

    def test_displacement_cancels_drink(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["inv"][0]="bigshield"
        a["shield"]=0
        royale.use_slot(r,a,1,10,ctx)
        a["x"]+=2
        energy.update(r,a,16,False)
        self.assertEqual(a["shield"],0)
        self.assertEqual(a["inv"][0],"bigshield")
        self.assertFalse(a.get("channel"))

    def test_modes(self):
        for mode in ("Solo","Duo","Squad","Zombies","Horde"):
            room, ctx, user = self.context(mode)
            self.assertEqual(user["room"],room["id"])
            view=royale.snapshot(room,user,time.monotonic())
            self.assertEqual(view["mode"],mode)
            self.assertTrue(view["actors"])
            self.assertTrue(view["loot"])

    def test_inventory_and_interaction(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        r["phase"]="play"
        r["doors"]=[]
        r["loot"]=[dict(id="l",x=a["x"],y=a["y"],kind="med",rarity="Rare")]
        a["inv"]=["pulse","dash","guard",None,None]
        royale.use_slot(r,a,6,10,ctx)
        self.assertIn("med@Rare",a["inv"])
        a["hp"]=20
        royale.swap(r,a,"3,4")
        royale.use_slot(r,a,5,11,ctx)
        self.assertEqual(a["hp"],20)
        energy.update(r,a,14.01,False)
        self.assertEqual(a["hp"],65)
        self.assertIsNone(a["inv"][4])

    def test_zone_and_results(self):
        r,ctx,u=self.context()
        now=time.monotonic()
        self.assertEqual(r["phase"],"play")
        royale.simulate(r,r["started"]+120,.03,ctx)
        self.assertLess(r["radius"],900)
        royale.finish(r,r["actors"]["ABC"]["team"],now,ctx)
        self.assertEqual(u["profile"]["wins"],1)
        self.assertEqual(r["phase"],"results")

    def test_horde_wave(self):
        r,ctx,u=self.context("Horde")
        now=time.monotonic()
        r["until"]=now
        royale.simulate(r,now,.03,ctx)
        royale.simulate(r,now+3,.03,ctx)
        self.assertEqual(r["wave"],1)
        self.assertTrue(any(a["npc"] for a in r["actors"].values()))

    def test_no_building(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["x"],a["y"],a["angle"],a["mats"]=800,500,0,50
        royale.use_slot(r,a,8,time.monotonic(),ctx)
        self.assertFalse(r["structures"])
        self.assertEqual(a["mats"],50)

    def test_shield_potions(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["inv"][0]="small@Rare"
        a["shield"]=35
        royale.use_slot(r,a,1,10,ctx)
        energy.update(r,a,11.9,False)
        self.assertEqual(a["shield"],35)
        energy.update(r,a,12,False)
        self.assertEqual(a["shield"],50)
        self.assertIsNone(a["inv"][0])
        a["inv"][0]="small"
        royale.use_slot(r,a,1,20,ctx)
        self.assertFalse(a.get("channel"))
        a["inv"][0]="bigshield"
        royale.use_slot(r,a,1,30,ctx)
        energy.update(r,a,34.9,False)
        self.assertEqual(a["shield"],50)
        energy.update(r,a,35,False)
        self.assertEqual(a["shield"],100)
        self.assertIsNone(a["inv"][0])

    def test_channel_interrupt(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        a["inv"][0]="bigshield"
        a["shield"]=10
        royale.use_slot(r,a,1,10,ctx)
        energy.update(r,a,11,True)
        self.assertFalse(a.get("channel"))
        self.assertEqual(a["inv"][0],"bigshield")
        self.assertEqual(a["shield"],10)

    def test_crate_drops_items(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        r["doors"]=[]
        r["loot"]=[dict(id="crate",x=a["x"],y=a["y"],kind="crate",rarity="Mythic")]
        royale.interact(r,a,10)
        self.assertEqual(len(r["loot"]),3)
        self.assertIn(r["loot"][0]["kind"],energy.EMITTERS)
        self.assertEqual(r["loot"][0]["rarity"],royale.catalog.WEAPONS[r["loot"][0]["kind"]]["rarity"])
        self.assertIn(r["loot"][1]["kind"],energy.POTIONS)

    def test_directional_energy(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        b=next(x for x in r["actors"].values() if x["team"]!=a["team"])
        r["actors"]={a["id"]:a,b["id"]:b}
        r["walls"],r["doors"],r["builds"]=[],[],[]
        r["difficulty"]="Standard"
        a["x"],a["y"],a["angle"]=600,500,0
        b["x"],b["y"],b["shield"],b["hp"]=720,500,50,100
        b["guard"]=0
        energy.fire(r,a,"pulse","Common",10)
        self.assertEqual(b["shield"],26)
        a["angle"]=1.57
        energy.fire(r,a,"pulse","Common",11)
        self.assertEqual(b["shield"],26)

    def test_shield_absorbs_first(self):
        r,ctx,u=self.context()
        a=r["actors"]["ABC"]
        b=next(x for x in r["actors"].values() if x["team"]!=a["team"])
        b["shield"]=50
        b["hp"]=100
        royale.hit(r,a,b,25,time.monotonic())
        self.assertEqual(b["shield"],25)
        self.assertEqual(b["hp"],100)

    def test_deployment(self):
        r,ctx,u=self.context(ready=False)
        now=time.monotonic()
        a=r["actors"]["ABC"]
        self.assertEqual(r["phase"],"staging")
        self.assertEqual(a["drop"],"island")
        royale.simulate(r,r["until"],.03,ctx)
        self.assertEqual(r["phase"],"flight")
        self.assertEqual(a["drop"],"aboard")
        drop.action(r,a,14)
        self.assertEqual(a["drop"],"freefall")
        a["air_time"]=.6
        drop.action(r,a,15)
        self.assertEqual(a["drop"],"glide")
        a["air_time"]=4.3
        royale.simulate(r,r["flight_start"]+1,.03,ctx)
        self.assertEqual(a["drop"],"landed")

    def test_join_staging_replaces_bot(self):
        r,ctx,u=self.context(ready=False)
        other=dict(id="DEF",profile=dict(name="Other",equipped={"Operator":"default"}),room=None)
        ctx["by_id"]=lambda uid: {"ABC":u,"DEF":other}.get(uid)
        p=dict(id="second",members=["DEF"])
        self.assertTrue(drop.add_group(r,p,ctx))
        self.assertEqual(other["room"],r["id"])
        self.assertEqual(r["actors"]["DEF"]["drop"],"island")
        self.assertNotEqual(r["actors"]["ABC"]["team"],r["actors"]["DEF"]["team"])


if __name__=="__main__":
    unittest.main()

