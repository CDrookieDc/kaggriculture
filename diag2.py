import sys
from collections import Counter
from kaggle_environments import make

opponent = sys.argv[1] if len(sys.argv) > 1 else "starter"
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
env.run(["main.py", opponent])

print(f"{'d':>3} {'money':>7} {'hands':>5} {'wheat':>5} {'melon':>5} {'geese':>5} {'coop0':>5} {'eggs':>5} {'fert':>5} {'shedW':>5} {'shedE':>5} {'shedG':>5} {'e$':>3} {'f$':>3} {'w$':>3} {'q':>2}")
for d in range(30):
    obs = env.steps[min(d*24+23, len(env.steps)-1)][0].observation
    me = obs.farms[0]; priv = obs.private
    c = Counter()
    coops0 = 0
    for row in me["tiles"]:
        for t in row:
            if isinstance(t, dict):
                if t.get("kind") == "PLANT": c[t["crop"]] += 1
                elif t.get("kind") == "COOP":
                    if "animal" in t: c["GEESE"] += 1
                    else: coops0 += 1
    s = priv["shed"]
    p = obs.market["prices"]
    print(f"{d:>3} {me['money']:>7.0f} {len(me['hands']):>5} {c['WHEAT']:>5} {c['MELON']:>5} {c['GEESE']:>5} {coops0:>5} {s.get('EGG',0):>5} {s.get('FERTILIZER',0):>5} {s.get('WHEAT',0):>5} {s.get('EGG',0):>5} {s.get('GOOSE',0):>5} {p['EGG']:>3} {p['FERTILIZER']:>3} {p['WHEAT']:>3} {len(me['unlocked_quadrants']):>2}")
print("final:", env.steps[-1][0].observation.farms[0]["money"], "opp:", env.steps[-1][0].observation.farms[1]["money"])
