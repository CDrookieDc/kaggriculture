from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
steps = env.steps
for d in (5, 9, 10, 11, 12):
    for h in (0, 8, 16, 23):
        idx = min(d*24+h, len(steps)-1)
        a = steps[idx][0].action
        obs = steps[idx][0].observation
        m = [o for o in (a.get("market", []) if isinstance(a, dict) else []) if o[0] in ("BUY_SEED",)]
        if m or h in (0, 16):
            print(f"d{d}h{h:>2} $={obs.farms[0]['money']:.0f} seeds={obs.private['seeds'].get('STRAWBERRY',0)} buys={m}")
