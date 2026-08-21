import json
from collections import Counter
for ep, oppname in [("96035871", "porply"), ("96038144", "Yagawa")]:
    d = json.load(open(f"replays/episode-{ep}-replay.json"))
    teams = d['info']['TeamNames']
    b_idx = teams.index("Dancing_Chaos")
    st = d['steps']
    print(f"=== B vs {oppname} (B={b_idx}) ===")
    for dday in (5, 10, 15, 20, 25, 29):
        obs = st[min(dday*24+23,len(st)-1)][b_idx]['observation']
        f = obs['farms'][b_idx]
        c = Counter()
        for row in f['tiles']:
            for t in row:
                if isinstance(t, dict):
                    if t.get('kind')=='PLANT': c[t['crop']]+=1
                    elif 'animal' in t: c[t['animal']]+=1
                    elif t.get('kind') in ('COOP','PASTURE') and 'animal' not in t: c[t['kind']+'0']+=1
        print(f"  day{dday:>2}: money={f['money']:>7.0f} tiles={dict(c)}")
    sold = Counter()
    for si in range(len(st)):
        a = st[si][b_idx].get('action') or {}
        for o in a.get('market', []):
            if o[0]=='SELL': sold[o[1]] += o[2]
    print(f"  B 总卖出: {dict(sold)}")
