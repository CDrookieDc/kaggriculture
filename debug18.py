from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
steps = env.steps
for d in (0, 1, 2):
    seen = {}
    for h in range(24):
        idx = min(d*24+h, len(steps)-1)
        a = steps[idx][0].action
        obs = steps[idx][0].observation
        for o in (a.get("market", []) if isinstance(a, dict) else []):
            if o[0] != "SELL":
                key = tuple(o)
                if key not in seen:
                    seen[key] = f"d{d}h{h} ${obs.farms[0]['money']:.0f}"
    print(f"day{d} buys:", seen)
