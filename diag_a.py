from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
steps = env.steps
sold = Counter()
for st in steps:
    a = st[0].get("action") or {}
    for o in (a.get("market") or []):
        if o[0] == "SELL": sold[o[1]] += o[2]
print("sold:", dict(sold), "final:", steps[-1][0].observation.farms[0]["money"])
for d in (4, 8, 12, 16, 20, 24, 28):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    f = obs.farms[0]
    c = Counter()
    for row in f["tiles"]:
        for t in row:
            if isinstance(t, dict):
                if t.get("kind") == "PLANT": c[t["crop"][:4]] += 1
                elif "animal" in t: c[t["animal"]] += 1
                elif t.get("kind") in ("COOP","PASTURE"): c["e"+t["kind"][0]] += 1
    print(f"d{d:>2} ${f['money']:>7.0f} h={len(f['hands']):>2} {dict(c)}")
