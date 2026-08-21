from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
steps = env.steps
for d in (14, 16, 18):
    idx = min(d*24+23, len(steps)-1)
    obs = steps[idx][0].observation
    me = obs.farms[0]
    st = []
    for row in me["tiles"]:
        for t in row:
            if isinstance(t, dict) and t.get("crop") == "STRAWBERRY":
                st.append((t["planted_day"], "W" if t["watered_today"] else "-",
                           t.get("fertilized_until_day", -1), t["yield_units"]))
    c = Counter((p, w, f if f >= d else -1, y) for p, w, f, y in st)
    print(f"day{d}: straw={len(st)} (planted, wateredToday, fertActive, yield): {dict(list(c.items())[:8])}")
    ops = Counter()
    for h in range(24):
        a = steps[min(d*24+h, len(steps)-1)][0].action
        if isinstance(a, dict):
            ops[a.get("farmer", ["?"])[0]] += 1
            for ha in a.get("hands", []):
                ops[ha[0] if ha else "?"] += 1
    print(f"   ops={dict(ops)}")
