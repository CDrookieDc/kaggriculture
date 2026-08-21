import json
from collections import Counter
for ep, oppname in [("96035871", "porply")]:
    d = json.load(open(f"replays/episode-{ep}-replay.json"))
    teams = d['info']['TeamNames']
    opp_idx = teams.index(oppname)
    st = d['steps']
    sold = Counter()
    for si in range(len(st)):
        a = st[si][opp_idx].get('action') or {}
        for o in a.get('market', []):
            if o[0]=='SELL': sold[o[1]] += o[2]
    print(oppname, "总卖出:", dict(sold))
    for dday in (5, 10, 15, 20, 25, 29):
        obs = st[min(dday*24+23,len(st)-1)][opp_idx]['observation']
        f = obs['farms'][opp_idx]
        c = Counter()
        for row in f['tiles']:
            for t in row:
                if isinstance(t, dict):
                    if t.get('kind')=='PLANT': c[t['crop']]+=1
                    elif 'animal' in t: c[t['animal']]+=1
                    elif t.get('kind') in ('COOP','PASTURE') and 'animal' not in t: c[t['kind']+'0']+=1
        print(f"  day{dday:>2}: money={f['money']:>7.0f} tiles={dict(c)}")
