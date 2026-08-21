import json
from kaggle_environments import make
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 42}, debug=True)
env.run(["main.py", "starter"])
steps = env.steps
# reconstruct the observation my agent saw at day 1 hour 5 (step 29)
# steps[29] is state AFTER step-29 action... observation lives at steps[29][0].observation
obs = steps[29][0].observation
obs = json.loads(json.dumps(obs))  # plain dict
import main
# clear module state to avoid cross-run contamination
main._SOLD.update(day=-1, n={})
act = main.agent(obs)
print("farmer:", act["farmer"], " hands:", act["hands"])
print("market:", act["market"])
me = obs["farms"][0]
# recompute owned the same way the agent does
from main import _sector_owner
n_exp = 7
counts = {}
for y in range(10):
    for x in range(10):
        t = me["tiles"][y][x]
        if t is None or (isinstance(t, dict) and t.get("kind") in ("PLANT","WEED","PASTURE","COOP")):
            o = _sector_owner(x, y, 10, n_exp)
            counts[o] = counts.get(o, 0) + 1
print("jobs-ish per owner:", counts)
print("seeds:", obs["private"]["seeds"])
print("hands:", me["hands"], "farmer:", me["farmer"])
