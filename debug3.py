import json
from collections import Counter
from kaggle_environments import make

env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])

steps = env.steps
# day 20-23: print my market orders, shed, seeds at hours 0,1,2
for d in (20, 21, 22):
    for h in (0, 1, 2, 12, 23):
        idx = min(d*24 + h, len(steps)-1)
        a = steps[idx][0].action
        obs = steps[idx][0].observation
        priv = obs.private
        m = a.get("market", []) if isinstance(a, dict) else []
        print(f"d{d}h{h:>2} money={obs.farms[0]['money']:.0f} shed={dict((k,v) for k,v in priv['shed'].items() if v)} seeds={dict((k,v) for k,v in priv['seeds'].items() if v)} mkt={m}")
    print()

# op histogram per day 18-27
for d in range(18, 28):
    ops = Counter(); mk = Counter()
    for h in range(24):
        idx = min(d*24 + h, len(steps)-1)
        a = steps[idx][0].action
        if isinstance(a, dict):
            ops[a.get("farmer", ["?"])[0]] += 1
            for ha in a.get("hands", []):
                ops[ha[0] if ha else "?"] += 1
            for o in a.get("market", []):
                mk[o[0]] += 1
    print(f"day {d}: ops={dict(ops)}  market={dict(mk)}")
