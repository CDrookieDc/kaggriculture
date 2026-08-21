from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "opponent.py"])
steps = env.steps
me_fin = steps[-1][0].observation.farms[0]["money"]
op_fin = steps[-1][0].observation.farms[1]["money"]
print(f"final me={me_fin:.0f} opp={op_fin:.0f}")
sold_me = Counter(); sold_op = Counter()
for st in steps:
    for idx, c in ((0, sold_me), (1, sold_op)):
        a = st[idx].get("action") or {}
        for o in (a.get("market") or []):
            if o[0] == "SELL":
                c[o[1]] += o[2]
print("me sold:", dict(sold_me))
print("op sold:", dict(sold_op))
for d in (6, 12, 18, 24, 28):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    def comp(fi):
        c = Counter()
        for row in obs.farms[fi]["tiles"]:
            for t in row:
                if isinstance(t, dict):
                    if t.get("kind") == "PLANT": c[t["crop"][:4]] += 1
                    elif "animal" in t: c[t["animal"]] += 1
                    elif t.get("kind") in ("COOP", "PASTURE"): c["e"+t["kind"][0]] += 1
        return dict(c)
    print(f"d{d}: me ${obs.farms[0]['money']:.0f} {comp(0)} | op ${obs.farms[1]['money']:.0f} {comp(1)}")
