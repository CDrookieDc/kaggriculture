from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
for d in (9, 10, 11, 12):
    for h in (0, 5, 10, 15, 20, 23):
        idx = min(d*24+h, len(steps)-1)
        a = steps[idx][0].action
        obs = steps[idx][0].observation
        priv = obs.private
        melon_fields = sum(1 for row in obs.farms[0]["tiles"] for t in row if isinstance(t, dict) and t.get("kind")=="PLANT" and t.get("crop")=="MELON")
        inv_melon = sum(inv.get("MELON",0) for inv in priv["inventories"])
        m = a.get("market", []) if isinstance(a, dict) else []
        sm = [o for o in m if o[0]=="SELL"]
        print(f"d{d}h{h:>2} $={obs.farms[0]['money']:.0f} melonTiles={melon_fields} invM={inv_melon} shedM={priv['shed'].get('MELON',0)} shedW={priv['shed'].get('WHEAT',0)} sells={sm}")
    print()
