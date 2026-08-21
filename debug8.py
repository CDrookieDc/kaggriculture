from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
for d in range(0, 11):
    idx = min(d*24+12, len(steps)-1)
    obs = steps[idx][0].observation
    me = obs.farms[0]; priv = obs.private
    a = steps[idx][0].action
    m = a.get("market", []) if isinstance(a, dict) else []
    straw_tiles = sum(1 for row in me["tiles"] for t in row if isinstance(t, dict) and t.get("crop") == "STRAWBERRY")
    print(f"d{d} $={me['money']:.0f} strawTiles={straw_tiles} seeds={dict((k,v) for k,v in priv['seeds'].items() if v)} mkt={m[:5]}")
