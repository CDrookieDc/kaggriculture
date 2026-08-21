from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "opponent_v61.py"])
steps = env.steps
for d in (19, 21, 23):
    ops = [Counter(), Counter()]
    for idx in (0, 1):
        for h in range(24):
            a = steps[min(d*24+h, len(steps)-1)][idx].action
            if isinstance(a, dict):
                ops[idx][a.get("farmer", ["?"])[0]] += 1
                for ha in a.get("hands", []):
                    ops[idx][ha[0] if ha else "?"] += 1
    obs = steps[min(d*24+23, len(steps)-1)][0].observation
    def straw_states(fi):
        c = Counter()
        for row in obs.farms[fi]["tiles"]:
            for t in row:
                if isinstance(t, dict) and t.get("crop") == "STRAWBERRY":
                    c[(t.get("planted_day"), "W" if t["watered_today"] else "-",
                       "F" if t.get("fertilized_until_day", -1) >= d else ".",
                       min(t.get("yield_units", 0), 4))] += 1
        return dict(list(c.items())[:6])
    print(f"day{d} ME ops={dict(ops[0])}")
    print(f"        ME straw(pday,wat,fert,yld)={straw_states(0)}")
    print(f"day{d} B  ops={dict(ops[1])}")
    print(f"        B  straw={straw_states(1)}")
    print()
