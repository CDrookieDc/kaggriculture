# Kaggriculture Agent

Agent for the [Kaggressure](https://www.kaggle.com/competitions/kaggriculture) Kaggle simulation competition — a two-player farming economy sim (720 turns = 30 days x 24 turns, 10x10 farm, $3000 starting money). Winner = most money in the bank at season end.

## Strategy

Based on analysis of the market price curves (each product has its own scarcity/glut shape; see `data/README.md`):

- **Goose economy (core engine)** — ~28 coops clustered around the shed. Fed + cared geese produce 2 eggs/day/tile forever; the egg market's log-shaped glut curve absorbs mass selling. Every goose also drops 1 free ~$90 fertilizer/day (highest value-per-action in the game, collected while price >= $60).
- **Wheat backbone** — fills all remaining tiles on 5-day cycles (plant, water plant-day + days 2-4, harvest at age 4 = 4 units). The town shops drain wheat all season, keeping the price at or above the $25 base (often $40+).
- **Melon burst** — 8 tiles by the shed, two cycles (planted day 0-1 and day 10-12, harvested day 10 and 20-22, ~$6-7k per cycle). The town center drains 1 melon/day so the price barely dips.
- **Avoided on purpose** — cows/sheep/strawberry/tomato/carrot: their market curves crash to the $1 floor after ~100-150 units sold.

## Controller

Sector-owner design: the board is split into a 3x3 grid of sectors, each unit (farmer + hired hands, hands are cheap: $1,1,2,3,.../day) owns the tiles of its sectors. This eliminates job-reassignment oscillation (an earlier greedy-assignment version wasted 70% of turns walking back and forth). Each turn a unit works the highest-priority pending op on tiles it owns: feed/care/harvest/collect-fertilizer for geese, water/harvest/plant for crops, drop goods at the shed when full, fetch wheat/geese from the shed when its own work needs them.

## Results (local, kaggle-environments 1.32.7)

| Matchup | Score (me : opp) |
|---|---|
| vs `starter` | 31k-34k : 3.4k (all seeds, both positions) |
| vs `random` / `pass` | 28k-34k, all wins |
| self-play | ~24k : ~25k (balanced, no crashes) |

Submitted as a single `main.py` (v3.2).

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
