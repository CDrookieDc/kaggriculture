from collections import Counter
from kaggle_environments import make
env = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': 42}, debug=False)
env.run(['review_r3_A.py','review_r3_B.py'])
st = env.steps
for name, idx in [('A',0),('B',1)]:
    s = Counter(); buy = Counter()
    for si in range(len(st)):
        a = st[si][idx].action
        if isinstance(a, dict):
            for o in a.get('market', []):
                if o[0]=='SELL': s[o[1]] += o[2]
                if o[0]=='BUY_PRODUCT': buy[o[1]] += o[2]
    print(f'{name}: 卖出={dict(s)}  外购小麦={buy.get("WHEAT",0)}')
print()
print('甜瓜价格走势:')
for d in range(0,30,3):
    obs = st[min(d*24+23,len(st)-1)][0].observation
    print(f'  day{d:>2}: ${obs.market["prices"]["MELON"]}')
