from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
for h in range(0, 24, 3):
    idx = min(h, len(steps)-1)
    obs = steps[idx][0].observation
    me = obs.farms[0]
    a = steps[idx][0].action
    ops = []
    if isinstance(a, dict):
        ops.append("F:" + (a.get("farmer", ["?"])[0] if a.get("farmer") else "?"))
        for j, ha in enumerate(a.get("hands", [])):
            ops.append(f"h{j}:" + (ha[0] if ha else "?"))
    print(f"h{h:>2} $={me['money']:.0f} units={ops}")
print()
# day 0 op histogram
for d in (0, 1):
    ops = Counter()
    for h in range(24):
        a = steps[min(d*24+h, len(steps)-1)][0].action
        if isinstance(a, dict):
            ops[a.get("farmer", ["?"])[0]] += 1
            for ha in a.get("hands", []):
                ops[ha[0] if ha else "?"] += 1
    print(f"day{d} ops: {dict(ops)}")
