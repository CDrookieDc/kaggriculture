import sys
from kaggle_environments import make

a, b = sys.argv[1], sys.argv[2]
seeds = [int(s) for s in sys.argv[3].split(",")]
for seed in seeds:
    for order in (0, 1):
        agents = [a, b] if order == 0 else [b, a]
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run(agents)
        fin = env.steps[-1]
        ra, rb = fin[0].reward, fin[1].reward
        sa, sb = fin[0].status, fin[1].status
        ai = agents.index(a)
        my = ra if ai == 0 else rb
        op = rb if ai == 0 else ra
        myst = sa if ai == 0 else sb
        print(f"seed={seed} {'first' if order==0 else 'second'}: A({a})={my:.0f} B({b})={op:.0f} "
              f"{'A_WIN' if my>op else ('B_WIN' if my<op else 'TIE')} status={myst}")
