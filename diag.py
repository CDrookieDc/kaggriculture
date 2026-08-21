"""Dump per-day diagnostics for main.py vs an opponent."""
import sys
from collections import Counter

from kaggle_environments import make

opponent = sys.argv[1] if len(sys.argv) > 1 else "starter"
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42

env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
env.run(["main.py", opponent])

print(f"{'day':>3} {'money':>7} {'hands':>5} {'plants':>22} {'melonsSold':>10} {'wheatSold':>9} {'shedW':>5} {'shedM':>5} {'wprice':>6} {'mprice':>6} {'quads':>3}")
sold_m = Counter()
sold_w = Counter()
prev_shed = {"MELON": 0, "WHEAT": 0}
for d in range(30):
    step_idx = min(d * 24 + 23, len(env.steps) - 1)
    obs = env.steps[step_idx][0].observation
    me = obs.farms[0]
    priv = obs.private
    plants = Counter()
    for row in me["tiles"]:
        for t in row:
            if isinstance(t, dict) and t.get("kind") == "PLANT":
                plants[t["crop"]] += 1
    # track sells via money deltas is noisy; approximate sold = prev_shed + harvested - cur_shed is hard.
    # simpler: print shed stocks and prices
    print(f"{d:>3} {me['money']:>7.0f} {len(me['hands']):>5} {str(dict(plants)):>22} "
          f"{'':>10} {'':>9} {priv['shed'].get('WHEAT',0):>5} {priv['shed'].get('MELON',0):>5} "
          f"{obs.market['prices']['WHEAT']:>6} {obs.market['prices']['MELON']:>6} {len(me['unlocked_quadrants']):>3}")

final = env.steps[-1][0].observation
print("final:", final.farms[0]["money"], "opp:", final.farms[1]["money"])
print("shops:", final.town["unlocked_shops"])
