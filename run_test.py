import sys
import json

from kaggle_environments import make

opponent = sys.argv[1] if len(sys.argv) > 1 else "starter"
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
me_first = (sys.argv[3] != "second") if len(sys.argv) > 3 else True

agents = ["main.py", opponent] if me_first else [opponent, "main.py"]
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
env.run(agents)

final = env.steps[-1]
my_idx = 0 if me_first else 1
for i, s in enumerate(final):
    tag = "ME  " if i == my_idx else "OPP "
    print(f"{tag}P{i}: reward={s.reward:.0f} status={s.status}")

me_money = final[my_idx].observation.farms[my_idx]["money"]
opp_money = final[1 - my_idx].observation.farms[1 - my_idx]["money"]
print(f"RESULT seed={seed} me={me_money:.0f} opp={opp_money:.0f} "
      f"{'WIN' if me_money > opp_money else ('LOSE' if me_money < opp_money else 'TIE')}")

# money trajectory (me)
for d in (5, 10, 15, 20, 25, 29):
    step_idx = min(d * 24, len(env.steps) - 1)
    obs = env.steps[step_idx][0].observation
    print(f"day {d:2d}: me=${obs.farms[my_idx]['money']:.0f} opp=${obs.farms[1 - my_idx]['money']:.0f}")

# sanity stats at end
obs = final[0].observation
print("unlocked:", obs.farms[my_idx]["unlocked_quadrants"],
      "shops:", obs.town["unlocked_shops"])
print("final prices:", {k: v for k, v in obs.market["prices"].items()})
