from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
steps = env.steps
for d in range(2, 11):
    row = []
    for h in (0, 12, 23):
        idx = min(d*24+h, len(steps)-1)
        obs = steps[idx][0].observation
        a = steps[idx][0].action
        m = [o for o in (a.get("market", []) if isinstance(a, dict) else []) if o[0] == "BUY_SEED" and o[1] == "STRAWBERRY"]
        row.append(f"h{h}:${obs.farms[0]['money']:.0f}s{obs.private['seeds'].get('STRAWBERRY',0)}{'BUY' if m else ''}")
    print(f"day{d}: " + " | ".join(row))
