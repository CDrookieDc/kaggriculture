# Kaggriculture Agent

Agent for the [Kaggressure](https://www.kaggle.com/competitions/kaggriculture) Kaggle simulation competition — a two-player farming economy sim (720 turns = 30 days x 24 turns, 10x10 farm, $3000 starting money). Winner = most money in the bank at season end.

## Strategy (B v9.4 — current best)

Based on extensive analysis of real Kaggle ladder replays (top performers Ryo Hasegawa ~127k, Leonardo Palis, Crop Dusta), the winning architecture is a **multi-core mixed farm**, not a single-crop vertical:

- **Animal engine (the core)** — a large, cow-heavy herd (12 cow + 2 sheep in B v9.4). Animals passively produce ~1 fertilizer (~$90) / day each regardless of feeding; fed animals produce milk/wool (premium prices). This is the highest per-tile ROI and provides the cash flow from day 1 that funds everything else. Cows dominate because milk has the highest unit value.
- **Strawberry (high-variance spike)** — ~30-40 tiles planted day 3-15, watered+fertilized on production days (age 9/11/13/15) to double yield 4→8, sold at a **dynamic rate cap** tied to town shop demand (via `unlocked_shops`) so the price stays near base and doesn't crash to $1.
- **Wheat (stable floor)** — fills remaining tiles; the town drains it ~31/day so it's the safest mass-scale crop.
- **Melon burst** — 8-12 tiles for the day-10 and day-20 cash spikes.
- **Key lesson from the ladder**: don't over-commit to any one engine. Pure-strawberry or pure-goose strategies lose to opponents who run a balanced multi-core (animals + wheat + moderate strawberry) because the shared market price craters when everyone sells the same thing. The strongest players (Ryo, Crop Dusta) maintain a large animal engine + adaptive strawberry + wheat floor.

## Controller

Sector-owner design: the board is split into a grid of sectors, each unit (farmer + hired hands, hands are cheap: $1,1,2,3,.../day) owns the tiles of its sectors. This eliminates job-reassignment oscillation. Each turn a unit works the highest-priority pending op on tiles it owns: feed/care/harvest/collect-fertilizer for animals, water/fertilize/harvest for crops, drop goods at the shed when full, fetch wheat/fert/animals from the shed when its own work needs them.

## Results (local, kaggle-environments 1.32.7)

| Matchup | Score (me : opp) |
|---|---|
| B v9.4 vs `starter` | **64k-85k (avg ~76.6k)** |
| B v9.4 vs A v23 | 4:0 (65k : 56k) |
| B v9.4 vs online v5.5 | 4:0 (73k : 66k) |
| B v9.4 vs B v6.1 | 2:6 (thin losses) |

B v9.4 was validated in the round-15/16 review and **submitted to Kaggle** (submission 560xxx).

## Repo layout

```
main.py        # the agent (this exact file was submitted to Kaggle)
run_test.py    # run a match: python run_test.py <opponent> <seed> [first|second]
diag2.py       # per-day diagnostics table (money/geese/eggs/market prices)
decomp.py      # units-sold-by-product decomposition
data/          # competition rules (README.md, AGENTS.md) from the Kaggle data page
```

## Local testing

```bash
conda create -n kag11 python=3.11 -y && conda activate kag11
pip install kaggle-environments
python run_test.py starter 42
```

## Iteration history

| Version | vs starter | Change |
|---|---|---|
| v1 | 18754 | wheat everywhere + melon + land expansion |
| v2 | 16462 | + geese (broken placement — geese stuck in shed) |
| v2.1 | 22496 | fixed goose logistics priority |
| v3 | 27376 | sector-owner controller (killed movement thrash) |
| v3.2 | 32094 | dynamic fertilizer priority, stable endgame |
