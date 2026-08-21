import json
from collections import Counter
d = json.load(open("replays/episode-96038144-replay.json"))
teams = d['info']['TeamNames']
opp_idx = teams.index("Yagawa")
st = d['steps']
sold = Counter()
for si in range(len(st)):
    a = st[si][opp_idx].get('action') or {}
    for o in a.get('market', []):
        if o[0]=='SELL': sold[o[1]] += o[2]
print("Yagawa 总卖出:", dict(sold))
print()
for dday in (3,6,10,15,20,25,29):
    obs = st[min(dday*24+23,len(st)-1)][opp_idx]['observation']
    f = obs['farms'][opp_idx]
    c = Counter()
    for row in f['tiles']:
        for t in row:
            if isinstance(t, dict):
                if t.get('kind')=='PLANT': c[t['crop']]+=1
                elif 'animal' in t: c[t['animal']]+=1
                elif t.get('kind') in ('COOP','PASTURE') and 'animal' not in t: c[t['kind']+'0']+=1
    p = obs['market']['prices']
    print(f"day{dday:>2}: money={f['money']:>7.0f} hands={len(f['hands'])} tiles={dict(c)} | S${p['STRAWBERRY']} M${p['MILK']} W${p['WOOL']} w${p['WHEAT']}")
