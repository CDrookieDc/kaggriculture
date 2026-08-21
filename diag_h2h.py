from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "opponent.py"])
steps = env.steps
sold = Counter()
for st in steps:
    a = st[0].get("action") or {}
    for o in (a.get("market") or []):
        if o[0] == "SELL": sold[o[1]] += o[2]
        elif o[0] == "BUY_PRODUCT": sold["BUY_"+o[1]] += o[2]
print("me:", dict(sold))
sold_b = Counter()
for st in steps:
    a = st[1].get("action") or {}
    for o in (a.get("market") or []):
        if o[0] == "SELL": sold_b[o[1]] += o[2]
print("B :", dict(sold_b))
for d in (8, 12, 16, 20, 24, 28):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    f = obs.farms[0]
    c = Counter()
    for row in f["tiles"]:
        for t in row:
            if isinstance(t, dict):
                if t.get("kind") == "PLANT": c[t["crop"][:4]] += 1
                elif "animal" in t: c[t["animal"]] += 1
    print(f"d{d:>2} me ${f['money']:>7.0f} shedW={obs['private']['shed'].get('WHEAT',0):>3} {dict(c)} wheat$={obs['market']['prices']['WHEAT']}")
