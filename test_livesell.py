from kaggle_environments import make

def prober(obs):
    # day0: buy a cow; day1: try SELL COW 1 from the shed
    day, hour = obs.get("day", 0), obs.get("hour", 0)
    if day == 0 and hour == 0:
        return {"farmer": ["PASS"], "hands": [], "market": [["BUY_ANIMAL", "COW", 1]]}
    if day == 1 and hour == 0:
        return {"farmer": ["PASS"], "hands": [], "market": [["SELL", "COW", 1]]}
    return {"farmer": ["PASS"], "hands": [], "market": []}

env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 1}, debug=True)
env.run([prober, "pass"])
for step_idx in (0, 23, 24, 25, 48):
    obs = env.steps[min(step_idx, len(env.steps)-1)][0].observation
    m = obs["farms"][0]["money"]
    cow = obs["private"]["shed"].get("COW", 0)
    print(f"step {step_idx}: money={m:.0f} shedCOW={cow}")
