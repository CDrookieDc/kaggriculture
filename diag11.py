from collections import Counter
from kaggle_environments import make

for name, agent_file in (("MINE", "main.py"), ("ORIG", "opponent.py")):
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
    env.run([agent_file, "starter"])
    steps = env.steps
    obs_f = steps[-1][0].observation
    print(f"== {name} final: {obs_f.farms[0]['money']:.0f}")
    for d in (2, 4, 8, 12, 20, 26):
        idx = min(d*24+23, len(steps)-1)
        obs = steps[idx][0].observation
        f = obs.farms[0]
        c = Counter()
        for row in f["tiles"]:
            for t in row:
                if isinstance(t, dict):
                    if t.get("kind") == "PLANT": c[t["crop"][:4]] += 1
                    elif "animal" in t: c[t["animal"]] += 1
                    elif t.get("kind") in ("COOP","PASTURE"): c["empty"] += 1
        print(f"  d{d:>2} ${f['money']:>7.0f} hands={len(f['hands']):>2} q={len(f['unlocked_quadrants'])} {dict(c)}")
    sold = Counter()
    for st in steps:
        a = st[0].get("action") or {}
        for o in (a.get("market") or []):
            if o[0] == "SELL": sold[o[1]] += o[2]
    print(f"  sold: {dict(sold)}")
