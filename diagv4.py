from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
print(f"{'d':>3} {'money':>7} | {'WHEAT':>5} {'MELON':>5} {'STRAW':>5} | {'GOOSE':>5} {'COW':>3} {'SHEEP':>4} {'p0':>2} {'c0':>2} | shed: W E F S M WK | $w $e $f $s")
for d in range(0, 30, 2):
    obs = env.steps[min(d*24+23, len(env.steps)-1)][0].observation
    me = obs.farms[0]; priv = obs.private
    c = Counter(); 
    for row in me["tiles"]:
        for t in row:
            if isinstance(t, dict):
                k = t.get("kind")
                if k == "PLANT": c[t["crop"]] += 1
                elif k == "COOP":
                    c["GOOSE" if "animal" in t else "c0"] += 1
                elif k == "PASTURE":
                    if "animal" in t: c[t["animal"]] += 1
                    else: c["p0"] += 1
    s = priv["shed"]; p = obs.market["prices"]
    print(f"{d:>3} {me['money']:>7.0f} | {c['WHEAT']:>5} {c['MELON']:>5} {c['STRAWBERRY']:>5} | {c['GOOSE']:>5} {c['COW']:>3} {c['SHEEP']:>4} {c['p0']:>2} {c['c0']:>2} | {s.get('WHEAT',0):>2} {s.get('EGG',0):>2} {s.get('FERTILIZER',0):>2} {s.get('STRAWBERRY',0):>2} {s.get('MILK',0):>2} {s.get('WOOL',0):>2} | {p['WHEAT']:>2} {p['EGG']:>2} {p['FERTILIZER']:>2} {p['STRAWBERRY']:>3}")
