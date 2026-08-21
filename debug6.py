from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
for d in (2, 3, 4):
    for h in (0, 1, 2, 5):
        idx = min(d*24+h, len(steps)-1)
        obs = steps[idx][0].observation
        me = obs.farms[0]
        a = steps[idx][0].action
        m = a.get("market", []) if isinstance(a, dict) else []
        print(f"d{d}h{h} $={me['money']:.0f} hands={len(me['hands'])} mkt={m}")
    print()
