from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
for d in (0, 1, 2):
    ops = Counter(); mkt = Counter()
    for h in range(24):
        a = steps[min(d*24+h, len(steps)-1)][0].action
        if isinstance(a, dict):
            ops[a.get("farmer", ["?"])[0]] += 1
            for ha in a.get("hands", []):
                ops[ha[0] if ha else "?"] += 1
            for o in a.get("market", []):
                mkt[o[0] + ":" + str(o[1] if len(o)>1 else "")] += 1
    print(f"day{d}: ops={dict(ops)}")
    print(f"       mkt={dict(mkt)}")
