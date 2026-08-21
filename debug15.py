from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
steps = env.steps
for d in range(12, 17):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    me = obs.farms[0]
    straw = []
    for y, row in enumerate(me["tiles"]):
        for x, t in enumerate(row):
            if isinstance(t, dict) and t.get("crop") == "STRAWBERRY":
                straw.append((t["planted_day"], "W" if t["watered_today"] else "-", t["consecutive_unwatered"]))
    ops = Counter()
    for h in range(24):
        a = steps[min(d*24+h, len(steps)-1)][0].action
        if isinstance(a, dict):
            ops[a.get("farmer", ["?"])[0]] += 1
            for ha in a.get("hands", []):
                ops[ha[0] if ha else "?"] += 1
    c = Counter((p, w, u) for p, w, u in straw)
    print(f"day{d}: straw={len(straw)} states={dict(list(c.items())[:6])} ops={dict(ops)}")
