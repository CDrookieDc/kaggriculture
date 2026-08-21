from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
for d in (3, 4, 5, 6):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    me = obs.farms[0]
    melons = []
    wheat_unwat = 0
    for y, row in enumerate(me["tiles"]):
        for x, t in enumerate(row):
            if isinstance(t, dict) and t.get("kind") == "PLANT":
                if t["crop"] == "MELON":
                    melons.append((x, y, "W" if t["watered_today"] else "-", t["consecutive_unwatered"]))
                elif t["crop"] == "WHEAT" and not t["watered_today"] and t["consecutive_unwatered"] >= 1:
                    wheat_unwat += 1
    a = steps[idx][0].action
    ops = Counter()
    ops[a.get("farmer", ["?"])[0]] += 1
    for h in a.get("hands", []):
        ops[h[0] if h else "?"] += 1
    print(f"day{d}: melons={len(melons)} {melons[:6]} wheat_unwat_surv={wheat_unwat} ops={dict(ops)} hands={len(me['hands'])}")
