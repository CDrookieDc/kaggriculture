from collections import Counter
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main_a.py", "starter"])
sold = Counter()
for st in env.steps:
    a = st[0].action
    if isinstance(a, dict):
        for o in a.get("market", []):
            if o[0] == "SELL":
                sold[o[1]] += o[2]
print("units sold:", dict(sold))
print("final:", env.steps[-1][0].observation.farms[0]["money"])
