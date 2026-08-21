import sys
from kaggle_environments import make
a, b = sys.argv[1], sys.argv[2]
seeds = [42, 7, 123]
wa = wb = 0
for s in seeds:
    for order in (0, 1):
        agents = [a, b] if order == 0 else [b, a]
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": s}, debug=True)
        env.run(agents)
        r0, r1 = env.steps[-1][0].reward, env.steps[-1][1].reward
        ia = order  # index of a
        ra, rb = (r0, r1) if order == 0 else (r1, r0)
        win = "A" if ra > rb else ("B" if rb > ra else "T")
        if win == "A": wa += 1
        elif win == "B": wb += 1
        print(f"seed={s} order={order}: A({a})={ra:.0f} B({b})={rb:.0f} -> {win}")
print(f"TOTAL: A {wa} - {wb} B")
