from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "opponent_v61.py"])
steps = env.steps
print("final:", steps[-1][0].observation.farms[0]["money"], "vs", steps[-1][0].observation.farms[1]["money"])
for idx, name in ((0, "ME"), (1, "B61")):
    sold = Counter()
    for st in steps:
        a = st[idx].get("action") or {}
        for o in (a.get("market") or []):
            if o[0] == "SELL": sold[o[1]] += o[2]
    print(f"{name} sold: {dict(sold)}")
p = steps[-1][0].observation.market["prices"]
print("end prices:", {k: p[k] for k in ("WHEAT", "STRAWBERRY", "FERTILIZER", "MILK", "MELON", "EGG")})
for d in (8, 14, 20, 26):
    obs = steps[min(d*24+23, len(steps)-1)][0].observation
    def comp(fi):
        c = Counter()
        for row in obs.farms[fi]["tiles"]:
            for t in row:
                if isinstance(t, dict):
                    if t.get("kind") == "PLANT": c[t["crop"][:4]] += 1
                    elif "animal" in t: c[t["animal"]] += 1
                    elif t.get("kind") in ("COOP", "PASTURE"): c["e"] += 1
        return dict(c)
    print(f"d{d}: ME ${obs.farms[0]['money']:.0f} {comp(0)} | B ${obs.farms[1]['money']:.0f} {comp(1)}")
