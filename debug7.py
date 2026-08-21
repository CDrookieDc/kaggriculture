from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
# find strawberry tiles and follow them
for d in range(16, 24):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    me = obs.farms[0]
    stiles = []
    for y, row in enumerate(me["tiles"]):
        for x, t in enumerate(row):
            if isinstance(t, dict) and t.get("kind") == "PLANT" and t["crop"] == "STRAWBERRY":
                stiles.append(((x,y), t["planted_day"], t["yield_units"], "W" if t["watered_today"] else "-"))
    # count HARVEST ops on this day + shed
    ops = Counter()
    for h in range(24):
        a = steps[min(d*24+h, len(steps)-1)][0].action
        if isinstance(a, dict):
            ops[a.get("farmer",["?"])[0]] += 1
            for ha in a.get("hands", []):
                ops[ha[0] if ha else "?"] += 1
    priv = obs.private
    print(f"day{d}: straw={len(stiles)} {stiles[:5]} ops={dict(ops)} shedS={priv['shed'].get('STRAWBERRY',0)} invS={sum(i.get('STRAWBERRY',0) for i in priv['inventories'])}")
