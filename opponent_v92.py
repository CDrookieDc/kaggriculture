"""Kaggriculture sparring agent — mixed-farm meta (fertilizer engine opening).

Strawberry-flow meta (round-6 Kaggle evidence): day-0 animal fert engine funds
a 30-36 tile strawberry expansion (the highest-value staple once fert doubles
production-day yields); 8-tile melon for the day-10 cash spike; wheat fills.
- Day 0: 1 cow + 3 sheep bought immediately. Animals passively produce 1
  fertilizer (~$90) each per day whether or not they are fed, so the fert
  engine pays from day 1 and milk/wool trickle in as bonus revenue.
- 12 melon tiles by the shed, two cycles (day 0-1 / day 10-12).
- ~24 strawberry tiles planted day 4-7 (one 17-day cycle), sold rate-limited
  so the glut-linear price curve is cushioned by town drain.
- Wheat everywhere else, replanted continuously; sold freely (log curve).
- Sector-owner controller (each unit owns a board sector) to avoid movement
  thrash.
"""

CROPS = {
    "WHEAT":      {"seed": 10,  "max_yield_day": 4,  "harvest_age": 4},
    "CARROT":     {"seed": 20,  "max_yield_day": 3,  "harvest_age": 3},
    "TOMATO":     {"seed": 50,  "max_yield_day": 11, "harvest_age": 12},
    "STRAWBERRY": {"seed": 100, "max_yield_day": 16, "harvest_age": 17},
    "MELON":      {"seed": 80,  "max_yield_day": 12, "harvest_age": 10},
}

ANIMALS = {
    "COW":   {"cost": 400, "structure": "PASTURE"},
    "SHEEP": {"cost": 500, "structure": "PASTURE"},
}

N_MELON = 12
N_PASTURE = 14
WHEAT_FARM_CAP = 24
N_STRAWBERRY = 20
# premium goods are sold at most this many units per day so town drain keeps
# the price near base (the curves are steep on the glut side)
DAILY_SELL_CAP = {"MILK": 12, "WOOL": 12, "STRAWBERRY": 20, "EGG": 25}

_ZONES = {}
_sold_today = {"day": -1}
_boost = {"game_day": -1, "on": False}


def _straw_target(straw_shops):
    # town demand composition is visible in unlocked_shops; it forecasts the
    # season's strawberry absorption far better than price history
    if straw_shops >= 2:
        return 36
    return 28 if straw_shops == 1 else 20


def _zones(size):
    z = _ZONES.get(size)
    if z is None:
        h = size // 2
        cx = cy = h - 0.5
        key = lambda t: (abs(t[0] - cx) + abs(t[1] - cy), t[1], t[0])
        nw = sorted([(x, y) for y in range(h) for x in range(h)], key=key)
        melon = set(nw[:N_MELON])
        pasture = set(nw[N_MELON:N_MELON + N_PASTURE])
        # SE quadrant stays locked all season (3-quadrant chassis); never zone it
        usable = [(x, y) for y in range(size) for x in range(size)
                  if not (x >= h and y >= h)]
        rest = sorted([t for t in usable if t not in melon and t not in pasture], key=key)
        straw = set(rest[:N_STRAWBERRY])
        shed = [(h - 1, h - 1), (h, h - 1), (h - 1, h), (h, h)]
        z = (melon, pasture, straw, shed)
        _ZONES[size] = z
    return z


def _sector_owner(x, y, size, n_units):
    g = 1
    while g * g < n_units:
        g += 1
    sx = min(g - 1, x * g // size)
    sy = min(g - 1, y * g // size)
    return (sy * g + sx) % n_units


def _step_toward(x, y, tx, ty):
    if x < tx:
        return "EAST"
    if x > tx:
        return "WEST"
    if y < ty:
        return "SOUTH"
    return "NORTH"


def agent(obs):
    player = obs.get("player", 0)
    farms = obs.get("farms") or []
    if not farms or player >= len(farms):
        return {"farmer": ["PASS"], "hands": [], "market": []}
    me = farms[player]
    tiles = me.get("tiles") or []
    size = len(tiles)
    if size == 0:
        return {"farmer": ["PASS"], "hands": [], "market": []}

    day = obs.get("day", 0)
    hour = obs.get("hour", 0)
    money = me.get("money", 0)
    priv = obs.get("private") or {}
    seeds = priv.get("seeds") or {}
    shed = priv.get("shed") or {}
    invs = priv.get("inventories") or []
    prices = (obs.get("market") or {}).get("prices") or {}
    hands = me.get("hands") or []
    nq = len(me.get("unlocked_quadrants") or ["NW"])

    units = [tuple(me.get("farmer") or (0, 0))] + [tuple(h) for h in hands]
    n_units = len(units)
    melon_t, pasture_t, straw_t, shed_t = _zones(size)
    melon_window = day <= 2 or 9 <= day <= 12
    straw_window = 3 <= day <= 15

    # per-day rate-limit bookkeeping (process state persists across turns)
    if _sold_today["day"] != day:
        _sold_today.clear()
        _sold_today["day"] = day
    # one-time market read on day 8: a strawberry price still >= $160 means no
    # opponent is dumping strawberries -> commit to the big 34-tile ramp
    if day == 8 and _boost["game_day"] != 8:
        _boost["game_day"] = 8
        _boost["on"] = prices.get("STRAWBERRY", 120) >= 130

    # observed town demand for strawberries drives the sell cap: with no
    # strawberry shops a fixed rate crashes the price to the floor
    straw_shops = sum(1 for s in (obs.get("town") or {}).get("unlocked_shops", [])
                      if s in ("BRUNCH_SPOT", "ICE_CREAM_SHOP", "SMOOTHIE_SHOP", "FARMERS_MARKET"))
    straw_cap = max(5, 6 * straw_shops + 2)
    if prices.get("STRAWBERRY", 120) < 110:
        straw_cap = max(4, straw_cap // 2)

    animals = 0
    pasture_empty = []
    fert_price = prices.get("FERTILIZER", 100)

    # tile_ops[(x, y)] = (prio, op, need)
    tile_ops = {}
    plantable_empty = 0
    for y in range(size):
        row = tiles[y]
        for x in range(size):
            t = row[x]
            if t is None:
                if (x, y) in pasture_t and day <= 14 and animals + len(pasture_empty) < N_PASTURE:
                    tile_ops[(x, y)] = (11, ["BUILD_PASTURE"], None)
                    pasture_empty.append((x, y))
                else:
                    plantable_empty += 1
            elif isinstance(t, dict):
                kind = t.get("kind")
                if kind == "WEED":
                    tile_ops[(x, y)] = (13, ["DIG"], None)
                elif kind == "PLANT":
                    cd = CROPS.get(t.get("crop"))
                    if cd is None:
                        continue
                    age = day - t.get("planted_day", 0)
                    if (t.get("crop") == "STRAWBERRY" and age <= 15
                            and not t.get("watered_today", False)
                            and age in (9, 11, 13, 15)):
                        # production fires at EOD of ages 9/11/13/15; watering
                        # that day (with fert) doubles the yield 4 -> 8
                        tile_ops[(x, y)] = (3, ["WATER"], None)
                    elif t.get("crop") == "STRAWBERRY" and 7 <= age <= 15 \
                            and t.get("fertilized_until_day", -1) < day:
                        tile_ops[(x, y)] = (5, ["FERTILIZE"], "fert")
                    if t.get("crop") == "STRAWBERRY" and t.get("yield_units", 0) >= 4:
                        tile_ops[(x, y)] = (2, ["HARVEST"], None)
                    if age >= cd["harvest_age"]:
                        if t["crop"] == "MELON":
                            prio = 2
                        else:
                            prio = 2 if age > cd["harvest_age"] else 6
                        tile_ops[(x, y)] = (prio, ["HARVEST"], None)
                    elif not t.get("watered_today", False):
                        # one-time crops gain yield from window watering;
                        # ongoing crops (strawberry) only need survival water
                        wstart = (cd["max_yield_day"] + 1) // 2
                        survival = t.get("consecutive_unwatered", 0) >= 1 or t.get("planted_day") == day
                        if survival:
                            tile_ops[(x, y)] = (5, ["WATER"], None)
                        elif (t["crop"] in ("WHEAT", "CARROT", "MELON")
                              and wstart <= age <= cd["max_yield_day"] and day <= 28):
                            tile_ops[(x, y)] = (10, ["WATER"], None)
                elif kind == "PASTURE":
                    if "animal" in t:
                        animals += 1
                        fed = t.get("fed_today", False)
                        if not fed and t.get("consecutive_unfed", 0) >= 1:
                            op, prio, need = ["FEED"], 1, "wheat"
                        elif t.get("fertilizer_available", False) and day <= 28:
                            op, prio, need = ["COLLECT_FERTILIZER"], 4, None
                        elif not fed and day <= 28:
                            op, prio, need = ["FEED"], 5, "wheat"
                        elif t.get("yield_units", 0) >= 4:
                            op, prio, need = ["HARVEST"], 3, None
                        elif not t.get("cared_today", False) and day <= 27 \
                                and prices.get("MILK", 0) >= 90:
                            op, prio, need = ["CARE"], 4, None
                        elif t.get("yield_units", 0) >= 4:
                            op, prio, need = ["HARVEST"], 9, None
                        else:
                            op, prio, need = None, 99, None
                        if op is not None:
                            tile_ops[(x, y)] = (prio, op, need)
                    else:
                        pasture_empty.append((x, y))
                        tile_ops[(x, y)] = (11, ["PLACE_ANIMAL"], "animal")

    # plant jobs (never exceed seeds per crop: over-planting voids all PLANTs)
    mbudget = seeds.get("MELON", 0)
    if melon_window:
        for (x, y) in sorted(melon_t):
            if tiles[y][x] is None and mbudget > 0 and (x, y) not in tile_ops:
                tile_ops[(x, y)] = (12, ["PLANT", "MELON"], None)
                mbudget -= 1
    sbudget = seeds.get("STRAWBERRY", 0)
    straw_target = _straw_target(straw_shops)
    if straw_window:
        planted = 0
        for (x, y) in sorted(straw_t):
            if tiles[y][x] is None and sbudget > 0 and (x, y) not in tile_ops and planted < straw_target:
                tile_ops[(x, y)] = (12, ["PLANT", "STRAWBERRY"], None)
                sbudget -= 1
                planted += 1
    wbudget = seeds.get("WHEAT", 0)
    if day <= 25:
        h = size // 2
        cx = cy = h - 0.5
        n_wheat = sum(1 for row in tiles for t in row
                      if isinstance(t, dict) and t.get("kind") == "PLANT"
                      and t.get("crop") == "WHEAT")
        slots = max(0, WHEAT_FARM_CAP - n_wheat)
        near = sorted(
            [(x, y) for y in range(size) for x in range(size)
             if tiles[y][x] is None and (x, y) not in tile_ops
             and not ((x, y) in melon_t and melon_window)
             and not ((x, y) in straw_t and straw_window)],
            key=lambda t: (abs(t[0] - cx) + abs(t[1] - cy), t[1], t[0]))
        for (x, y) in near[:slots]:
            if wbudget <= 0:
                break
            tile_ops[(x, y)] = (12, ["PLANT", "WHEAT"], None)
            wbudget -= 1

    # ---- per-unit sector control ----
    if day >= 29:
        want_hands = 6
    elif day >= 24:
        want_hands = 10
    else:
        n_unlocked = sum(1 for row in tiles for t in row if t != "LOCKED")
        n_straw = sum(1 for row in tiles for t in row
                      if isinstance(t, dict) and t.get("kind") == "PLANT"
                      and t.get("crop") == "STRAWBERRY")
        want_hands = min(14, 4 + n_unlocked // 7 + animals // 2 + n_straw // 4)
    n_expected = want_hands + 1

    inv_list = []
    for i in range(n_units):
        inv = invs[i] if i < len(invs) and isinstance(invs[i], dict) else {}
        inv_list.append(inv)

    # which animal is a unit carrying? (for PLACE on pasture)
    carried_animal = None
    for i in range(n_units):
        for a in ANIMALS:
            if inv_list[i].get(a, 0) > 0:
                carried_animal = a

    assigned = [None] * n_units

    def _shed_run(i, item, count):
        ux, uy = units[i]
        tx, ty = min(shed_t, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
        if (ux, uy) == (tx, ty):
            assigned[i] = ["PICKUP", item, max(1, count)]
        else:
            assigned[i] = [_step_toward(ux, uy, tx, ty)]

    owned = [[] for _ in range(n_units)]
    all_jobs = sorted(tile_ops.items(), key=lambda kv: kv[1][0])
    for (x, y), (prio, op, need) in tile_ops.items():
        owner = _sector_owner(x, y, size, n_expected)
        if owner < n_units:
            owned[owner].append((prio, x, y, op, need))

    claimed = set()

    def _try_jobs(i, jobs, mark_claimed=True):
        """Work the highest-priority actionable job; returns True if assigned."""
        inv = inv_list[i]
        ux, uy = units[i]
        my_animal = next((a for a in ANIMALS if inv.get(a, 0) > 0), None)
        for j in sorted(jobs, key=lambda j: (j[0], abs(ux - j[1]) + abs(uy - j[2]))):
            if mark_claimed and (j[1], j[2]) in claimed:
                continue
            if j[4] == "wheat" and inv.get("WHEAT", 0) <= 0 and shed.get("WHEAT", 0) <= 0:
                continue  # nothing to feed with; try the next job
            if j[4] == "animal" and not my_animal and (shed.get("COW", 0) + shed.get("SHEEP", 0)) <= 0:
                continue  # no animal to place; try the next job
            if j[4] == "fert" and inv.get("FERTILIZER", 0) <= 0 and shed.get("FERTILIZER", 0) <= 0:
                continue  # no fertilizer to spread; try the next job
            prio, x, y, op, need = j
            if mark_claimed:
                claimed.add((x, y))
            if need == "wheat" and inv.get("WHEAT", 0) <= 0:
                feeds = sum(1 for k in jobs if k[4] == "wheat")
                _shed_run(i, "WHEAT", min(shed.get("WHEAT", 0), feeds + 1, 16))
            elif need == "fert" and inv.get("FERTILIZER", 0) <= 0:
                ferts = sum(1 for k in jobs if k[4] == "fert")
                _shed_run(i, "FERTILIZER", min(shed.get("FERTILIZER", 0), ferts + 1, 10))
            elif need == "animal" and not my_animal:
                a = "COW" if shed.get("COW", 0) > 0 else "SHEEP"
                _shed_run(i, a, 1)
            else:
                assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
            return True
        return False

    # shepherd units (index 1..K) work animals only; hands spawn at the shed,
    # right on top of the pasture cluster
    K = min(max(1, animals // 2), 6)
    is_shepherd = [i == 0] + [1 <= i <= K for i in range(1, n_units)]
    ANIMAL_OPS = ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST", "PLACE", "PICKUP", "DROP")

    for i in range(n_units):
        inv = inv_list[i]
        ux, uy = units[i]

        # carrying an animal: place on nearest empty pasture
        my_animal = next((a for a in ANIMALS if inv.get(a, 0) > 0), None)
        if my_animal and pasture_empty:
            tx, ty = min(pasture_empty, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
            assigned[i] = ["PLACE", my_animal] if (ux, uy) == (tx, ty) else [_step_toward(ux, uy, tx, ty)]
            continue
        goods = sum(v for k, v in inv.items() if k != "WHEAT")
        if goods >= (4 if day >= 22 else 8) or (day >= 28 and sum(inv.values()) > 0):
            tx, ty = min(shed_t, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
            assigned[i] = ["DROP"] if (ux, uy) == (tx, ty) else [_step_toward(ux, uy, tx, ty)]
            continue

        my_jobs = owned[i] if i < len(owned) else []
        if is_shepherd[i] and animals > 0:
            my_jobs = [j for j in my_jobs if j[3][0] in ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST")]
        if _try_jobs(i, my_jobs):
            continue
        if pasture_empty and shed.get("COW", 0) + shed.get("SHEEP", 0) > 0 and day <= 17:
            a = "COW" if shed.get("COW", 0) > 0 else "SHEEP"
            _shed_run(i, a, 1)
            continue

    # job stealing: idle units help with any unclaimed pending work (with only
    # the NW quadrant unlocked most sectors are dead, so owners alone starve)
    steal_jobs = [(p, x, y, op, need) for (x, y), (p, op, need) in all_jobs]
    for i in range(n_units):
        if assigned[i] is None:
            if is_shepherd[i] and animals > 0:
                _try_jobs(i, [j for j in steal_jobs
                              if j[3][0] in ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST")])
            else:
                _try_jobs(i, steal_jobs)

    farmer_op = assigned[0] if assigned[0] is not None else ["PASS"]
    hand_ops = [assigned[i] if assigned[i] is not None else ["PASS"] for i in range(1, n_units)]

    # ---- market ----
    # buys are queued before sells so the 10-order cap never drops a hire or a
    # seed/animal purchase; the rate-limiter only counts sells that survive it.
    mo_buys = []
    mo_sells = []

    def _sell(item, n):
        if item == "STRAWBERRY":
            cap = straw_cap if day < 28 else None
        else:
            cap = DAILY_SELL_CAP.get(item) if day < 26 else None
        if cap is not None:
            n = min(n, cap - _sold_today.get(item, 0))
        if n > 0:
            mo_sells.append(["SELL", item, n])

    _sell("MELON", shed.get("MELON", 0))
    straw_fert_need = sum(1 for row in tiles for t in row
                          if isinstance(t, dict) and t.get("kind") == "PLANT"
                          and t.get("crop") == "STRAWBERRY"
                          and 7 <= day - t.get("planted_day", 0) <= 15
                          and t.get("fertilized_until_day", -1) < day)
    _sell("FERTILIZER", max(0, shed.get("FERTILIZER", 0) - straw_fert_need))
    _sell("MILK", shed.get("MILK", 0))
    _sell("WOOL", shed.get("WOOL", 0))
    _sell("STRAWBERRY", shed.get("STRAWBERRY", 0))
    for item in ("TOMATO", "CARROT", "EGG"):
        _sell(item, shed.get(item, 0))
    if day >= 28:
        _sell("WHEAT", shed.get("WHEAT", 0))
    else:
        keep_wheat = animals + (8 if day < 22 else 3)
        surplus = shed.get("WHEAT", 0) - keep_wheat
        if surplus > 0:
            mo_sells.append(["SELL", "WHEAT", surplus])

    if hour <= 1 and day <= 29 and len(hands) < want_hands:
        for _ in range(min(6, want_hands - len(hands))):
            mo_buys.append(["HIRE"])

    # top up feed wheat for the animals
    if (animals > 0 or shed.get("COW", 0) + shed.get("SHEEP", 0) > 0) and day <= 28 and shed.get("WHEAT", 0) < animals + 2:
        need = min(animals + 6 - shed.get("WHEAT", 0), 10,
                   int((money - 250) // max(1, prices.get("WHEAT", 25))))
        if need > 0:
            mo_buys.append(["BUY_PRODUCT", "WHEAT", need])

    # strawberry seeds: the core investment; fert/melon income funds the ramp
    if 3 <= day <= 15:
        planted_straw = sum(1 for row in tiles for t in row
                            if isinstance(t, dict) and t.get("kind") == "PLANT"
                            and t.get("crop") == "STRAWBERRY")
        empty_straw = sum(1 for (x, y) in straw_t if tiles[y][x] is None)
        target = _straw_target(straw_shops)
        want = min(14, target - planted_straw - seeds.get("STRAWBERRY", 0), empty_straw)
        if want > 0 and money >= want * 100 + 400:
            mo_buys.append(["BUY_SEED", "STRAWBERRY", want])

    # animal buys
    buys = []
    if day == 0:
        buys = ["COW", "COW", "SHEEP"]
    elif 1 <= day <= 20 and animals < N_PASTURE:
        n_cows = sum(1 for row in tiles for t in row
                     if isinstance(t, dict) and t.get("animal") == "COW")
        n_sheep = animals - n_cows
        buys = ["COW"] if n_cows < 12 else (["SHEEP"] if n_sheep < 2 else [])
    room = len(pasture_empty) - shed.get("COW", 0) - shed.get("SHEEP", 0) \
        - sum(inv_list[i].get(a, 0) for i in range(n_units) for a in ANIMALS)
    afford = []
    # at 16 animals the herd IS the engine (fert+milk is unconditional income);
    # strawberries only get the leftover cash unless the market looks empty
    if 3 <= day <= 13:
        planted_straw = sum(1 for row in tiles for t in row
                            if isinstance(t, dict) and t.get("kind") == "PLANT"
                            and t.get("crop") == "STRAWBERRY")
        target = _straw_target(straw_shops)
        straw_lien = max(0, target - planted_straw - seeds.get("STRAWBERRY", 0)) * 100
    else:
        straw_lien = 0
    reserve = 1500 if day == 0 else 500
    for a in buys:
        if room <= 0:
            break
        if money - straw_lien - sum(ANIMALS[b]["cost"] for b in afford) >= ANIMALS[a]["cost"] + reserve:
            afford.append(a)
            room -= 1
    if afford:
        from collections import Counter
        cnt = Counter(afford)
        for a, n in cnt.items():
            mo_buys.append(["BUY_ANIMAL", a, n])

    if day == 0 or 9 <= day <= 11:
        need = N_MELON - seeds.get("MELON", 0)
        if need > 0 and money >= need * 80 + 200:
            mo_buys.append(["BUY_SEED", "MELON", need])

    if 2 <= day <= 22 and nq < 3:
        cost = [1000, 2000, 4000][nq - 1]
        if money >= cost + 1500:
            mo_buys.append(["BUY_LAND"])

    if day <= 24 and not (day == 0 and hour > 2):
        n_wheat_now = sum(1 for row in tiles for t in row
                          if isinstance(t, dict) and t.get("kind") == "PLANT"
                          and t.get("crop") == "WHEAT")
        need = min(plantable_empty + 30, 80, WHEAT_FARM_CAP + 12 - n_wheat_now - seeds.get("WHEAT", 0)) - seeds.get("WHEAT", 0)
        need = max(0, min(need, int((money - 250) // 10)))
        if day == 0:
            need = min(need, 20)
        if need > 0:
            mo_buys.append(["BUY_SEED", "WHEAT", need])

    # global spend governor: never let this turn's buy orders take cash below
    # ~$120 (dropped trailing orders just delay a day; starving cash stalls
    # the whole farm, and the reviewer's hard rule is no cash < $100)
    def _order_cost(o):
        if o[0] == "HIRE":
            return [1, 1, 2, 3, 5, 8, 13, 21][min(o[1] if len(o) > 1 else 1, 7)] if False else 21
        if o[0] == "BUY_SEED":
            return CROPS.get(o[1], {"seed": 0})["seed"] * o[2]
        if o[0] == "BUY_ANIMAL":
            return ANIMALS.get(o[1], {"cost": 0})["cost"] * o[2]
        if o[0] == "BUY_PRODUCT":
            return max(1, prices.get(o[1], 50)) * o[2]
        if o[0] == "BUY_LAND":
            return [1000, 2000, 4000][nq - 1] if nq <= 4 else 4000
        return 0

    while mo_buys and money - sum(_order_cost(o) for o in mo_buys) < 120:
        mo_buys.pop()

    mo = (mo_buys + mo_sells)[:10]
    for o in mo:
        if o[0] == "SELL" and o[1] in DAILY_SELL_CAP:
            _sold_today[o[1]] = _sold_today.get(o[1], 0) + o[2]
    return {"farmer": farmer_op, "hands": hand_ops, "market": mo}
