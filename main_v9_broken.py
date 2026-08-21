"""Kaggressure agent v8 — mass-wheat + animal fert engine + adaptive melon.

Three review rounds showed the H2H meta clearly: against a mass-wheat opponent
the shared wheat price floors at ~$20-25 and volume wins; a goose economy
splits its land between coops and wheat and loses the volume war. v8 adopts
the proven wheat-farm skeleton and layers four edges the current leader lacks:

1. Adaptive melon de-sync: melon tiles of BOTH farms are public. If the
   opponent grows melons, cycle 2 shrinks to 4 tiles (their dump floors the
   price anyway); otherwise full 12 tiles.
2. No market feed buying: buying wheat props up the price for wheat-selling
   opponents (measured: 438 units bought = ~$16k gifted). Self-grown only;
   emergency buying only to save a starving animal.
3. Fertilizer collection is price-aware (skips when the glut floors it).
4. Task stealing: idle units (empty sector) take the nearest unclaimed job
   anywhere, fixing the sector-lock idle problem (was 138/168 turns PASS).

Opening: 1 cow + sheep from day 0 (fert prints ~$90/animal/day from day 1),
fill pastures to 5 by day 9, 12 melon tiles by the shed (two cycles), wheat
everywhere else, replanted continuously.
"""

CROPS = {
    "WHEAT":      {"seed": 10,  "max_yield_day": 4,  "harvest_age": 4},
    "CARROT":     {"seed": 20,  "max_yield_day": 3,  "harvest_age": 3},
    "TOMATO":     {"seed": 50,  "max_yield_day": 11, "harvest_age": 12, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "max_yield_day": 16, "harvest_age": 17, "ongoing": True},
    "MELON":      {"seed": 80,  "max_yield_day": 12, "harvest_age": 10},
}

ANIMALS = {"COW": 400, "SHEEP": 500}

MELON_N = 12
N_PASTURE = 9
STRAW_N = 40
TARGET_COWS = 6
DAILY_SELL_CAP = {"MILK": 8, "WOOL": 8, "STRAWBERRY": 14}

_ZONES = {}
_SOLD = {"day": -1, "n": {}}


def _zones(size):
    z = _ZONES.get(size)
    if z is None:
        h = size // 2
        cx = cy = h - 0.5
        key = lambda t: (abs(t[0] - cx) + abs(t[1] - cy), t[1], t[0])
        nw = sorted([(x, y) for y in range(h) for x in range(h)], key=key)
        melon = set(nw[:MELON_N])
        pasture = set(nw[MELON_N:MELON_N + N_PASTURE])
        used = melon | pasture
        ring = sorted(((x, y) for y in range(size) for x in range(size) if (x, y) not in used), key=key)
        straw = set(ring[:STRAW_N])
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

    if _SOLD["day"] != day:
        _SOLD.update(day=day, n={})

    units = [tuple(me.get("farmer") or (0, 0))] + [tuple(h) for h in hands]
    n_units = len(units)
    melon_t, pasture_t, straw_t, shed_t = _zones(size)
    melon_window = day <= 2 or 9 <= day <= 12
    straw_window = 3 <= day <= 12
    fert_price = prices.get("FERTILIZER", 100)

    # opponent melon acreage is public: dodge their second-dump window
    opp = farms[1 - player] if len(farms) > 1 else None
    opp_melon = 0
    if opp:
        for row_ in (opp.get("tiles") or []):
            for t_ in row_:
                if isinstance(t_, dict) and t_.get("kind") == "PLANT" and t_.get("crop") == "MELON":
                    opp_melon += 1

    animals = 0
    pasture_empty = []
    n_unlocked = 0

    # tile_ops[(x, y)] = (prio, op, need); op None => resolved from carried item
    tile_ops = {}
    plantable_empty = 0
    for y in range(size):
        row = tiles[y]
        for x in range(size):
            t = row[x]
            if t != "LOCKED":
                n_unlocked += 1
            if t is None:
                if (x, y) in pasture_t and day <= 9 and animals + len(pasture_empty) < N_PASTURE:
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
                    if cd.get("ongoing"):
                        if t.get("yield_units", 0) >= 2:
                            tile_ops[(x, y)] = (6, ["HARVEST"], None)
                    elif age >= cd["harvest_age"]:
                        if t["crop"] == "MELON":
                            prio = 2  # rots fast after age 10; ~$1500/action
                        else:
                            prio = 2 if age > cd["harvest_age"] else 6
                        tile_ops[(x, y)] = (prio, ["HARVEST"], None)
                    elif not t.get("watered_today", False):
                        wstart = (cd["max_yield_day"] + 1) // 2
                        survival = t.get("consecutive_unwatered", 0) >= 1 or t.get("planted_day") == day
                        if survival:
                            tile_ops[(x, y)] = (4, ["WATER"], None)
                        elif (not cd.get("ongoing")
                              and wstart <= age <= cd["max_yield_day"] and day <= 28):
                            tile_ops[(x, y)] = (10, ["WATER"], None)
                elif kind == "PASTURE":
                    if "animal" in t:
                        animals += 1
                        fed = t.get("fed_today", False)
                        if not fed and t.get("consecutive_unfed", 0) >= 1:
                            op, prio, need = ["FEED"], 1, "wheat"
                        elif t.get("yield_units", 0) >= 3:
                            op, prio, need = ["HARVEST"], 2, None
                        elif t.get("fertilizer_available", False) and fert_price >= 25 and day <= 28:
                            op, prio, need = ["COLLECT_FERTILIZER"], 3, None
                        elif not fed and day <= 28:
                            op, prio, need = ["FEED"], 5, "wheat"
                        elif not t.get("cared_today", False) and day <= 27:
                            op, prio, need = ["CARE"], 7, None
                        elif t.get("yield_units", 0) >= 2:
                            op, prio, need = ["HARVEST"], 6, None
                        else:
                            op, prio, need = None, 99, None
                        if op is not None:
                            tile_ops[(x, y)] = (prio, op, need)
                    else:
                        pasture_empty.append((x, y))
                        tile_ops[(x, y)] = (11, None, "place_animal")

    # plant jobs (never exceed seeds per crop: over-planting voids all PLANTs)
    mbudget = seeds.get("MELON", 0)
    if 9 <= day <= 12 and opp_melon >= 3:
        mbudget = min(mbudget, 4)  # opponent dumps cycle 2 too: don't double-dump
    if melon_window:
        for (x, y) in sorted(melon_t):
            if tiles[y][x] is None and mbudget > 0 and (x, y) not in tile_ops:
                tile_ops[(x, y)] = (12, ["PLANT", "MELON"], None)
                mbudget -= 1
    sbudget = seeds.get("STRAWBERRY", 0)
    if straw_window:
        for (x, y) in sorted(straw_t):
            if tiles[y][x] is None and sbudget > 0 and (x, y) not in tile_ops:
                tile_ops[(x, y)] = (12, ["PLANT", "STRAWBERRY"], None)
                sbudget -= 1
    wbudget = seeds.get("WHEAT", 0)
    if day <= 25:
        for y in range(size):
            for x in range(size):
                if wbudget <= 0:
                    break
                if tiles[y][x] is not None or (x, y) in tile_ops:
                    continue
                if (x, y) in melon_t and melon_window:
                    continue
                if (x, y) in pasture_t and day <= 9:
                    continue
                if (x, y) in straw_t and straw_window:
                    continue
                tile_ops[(x, y)] = (12, ["PLANT", "WHEAT"], None)
                wbudget -= 1

    # ---- per-unit control ----
    if day >= 29:
        want_hands = 3
    elif day >= 27:
        want_hands = 6
    else:
        want_hands = min(13, 3 + n_unlocked // 8 + animals // 4)
    n_expected = want_hands + 1

    inv_list = []
    for i in range(n_units):
        inv = invs[i] if i < len(invs) and isinstance(invs[i], dict) else {}
        inv_list.append(inv)

    assigned = [None] * n_units

    def _shed_run(i, item, count):
        ux, uy = units[i]
        tx, ty = min(shed_t, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
        if (ux, uy) == (tx, ty):
            assigned[i] = ["PICKUP", item, max(1, count)]
        else:
            assigned[i] = [_step_toward(ux, uy, tx, ty)]

    owned = [[] for _ in range(n_units)]
    for (x, y), job in tile_ops.items():
        owner = _sector_owner(x, y, size, n_expected)
        if owner < n_units:
            owned[owner].append((job[0], x, y) + job[1:])

    all_jobs = [(p, x, y, op, need) for (x, y), (p, op, need) in tile_ops.items()]
    claimed = set()

    def _try_jobs(i, jobs):
        """Try jobs in priority order; skip infeasible; mark tile claimed."""
        inv = inv_list[i]
        ux, uy = units[i]
        jobs = sorted(jobs, key=lambda j: (j[0], abs(ux - j[1]) + abs(uy - j[2])))
        for (prio, x, y, op, need) in jobs:
            if (x, y) in claimed:
                continue
            if need == "wheat":
                if inv.get("WHEAT", 0) > 0:
                    claimed.add((x, y))
                    assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
                    return True
                if shed.get("WHEAT", 0) > 0:
                    feeds = sum(1 for j in jobs if j[4] == "wheat" and (j[1], j[2]) not in claimed)
                    _shed_run(i, "WHEAT", min(shed.get("WHEAT", 0), feeds + 1, 12))
                    return True
                continue  # nothing to feed with; try the next job
            if need == "place_animal":
                carried = next((a for a in ("COW", "SHEEP") if inv.get(a, 0) > 0), None)
                if carried:
                    claimed.add((x, y))
                    assigned[i] = ["PLACE", carried] if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
                    return True
                if day <= 8 and (shed.get("COW", 0) > 0 or shed.get("SHEEP", 0) > 0):
                    _shed_run(i, "COW" if shed.get("COW", 0) > 0 else "SHEEP", 1)
                    return True
                continue
            if op is None:
                continue
            claimed.add((x, y))
            assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
            return True
        return False

    for i in range(n_units):
        inv = inv_list[i]
        ux, uy = units[i]

        # carrying an animal: place on nearest empty pasture (or back to shed)
        carried = next((a for a in ("COW", "SHEEP") if inv.get(a, 0) > 0), None)
        if carried is not None:
            if pasture_empty:
                tx, ty = min(pasture_empty, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
                assigned[i] = ["PLACE", carried] if (ux, uy) == (tx, ty) else [_step_toward(ux, uy, tx, ty)]
            else:
                tx, ty = min(shed_t, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
                if (ux, uy) == (tx, ty):
                    assigned[i] = ["PLACE", carried, inv.get(carried, 1)]
                else:
                    assigned[i] = [_step_toward(ux, uy, tx, ty)]
            continue
        # full inventory: drop goods at the shed
        goods = sum(v for k, v in inv.items() if k != "WHEAT")
        if goods >= 8 or (day >= 28 and sum(inv.values()) > 0):
            tx, ty = min(shed_t, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
            assigned[i] = ["DROP"] if (ux, uy) == (tx, ty) else [_step_toward(ux, uy, tx, ty)]
            continue

        # own sector first, then steal the nearest unclaimed job anywhere
        if owned[i] and _try_jobs(i, owned[i]):
            continue
        if _try_jobs(i, all_jobs):
            continue
        # still idle: fetch an animal for an empty pasture
        if pasture_empty and day <= 8 and (shed.get("COW", 0) > 0 or shed.get("SHEEP", 0) > 0):
            _shed_run(i, "COW" if shed.get("COW", 0) > 0 else "SHEEP", 1)

    farmer_op = assigned[0] if assigned[0] is not None else ["PASS"]
    hand_ops = [assigned[i] if assigned[i] is not None else ["PASS"] for i in range(1, n_units)]

    # ---- market ----
    mo = []

    def _sell(item, n):
        if n > 0:
            mo.append(["SELL", item, n])
            _SOLD["n"][item] = _SOLD["n"].get(item, 0) + n

    _sell("MELON", shed.get("MELON", 0))
    if fert_price >= 25 or day >= 28:
        _sell("FERTILIZER", shed.get("FERTILIZER", 0))

    # premium goods: fixed daily caps, pace up near season end to clear stock
    for item in ("STRAWBERRY", "MILK", "WOOL"):
        have = shed.get(item, 0)
        if have <= 0:
            continue
        cap = DAILY_SELL_CAP.get(item, 8)
        pace = -(-have // max(1, 29 - day))
        rate = cap if day < 26 else max(cap, pace)
        remaining = max(0, rate - _SOLD["n"].get(item, 0))
        _sell(item, min(have, remaining))

    if day >= 28:
        n = shed.get("WHEAT", 0)
        if n > 0:
            mo.append(["SELL", "WHEAT", n])
    else:
        surplus = shed.get("WHEAT", 0) - (animals + 8)
        if surplus > 0:
            mo.append(["SELL", "WHEAT", surplus])
    for item in ("EGG", "TOMATO", "CARROT"):
        n = shed.get(item, 0)
        if n > 0:
            mo.append(["SELL", item, n])

    if hour <= 1 and day <= 28 and len(hands) < want_hands:
        for _ in range(min(6, want_hands - len(hands))):
            mo.append(["HIRE"])

    # feed wheat: self-grown only; buy only to save a starving animal
    starving = any(isinstance(t, dict) and t.get("kind") == "PASTURE" and "animal" in t
                   and t.get("consecutive_unfed", 0) >= 1 for row_ in tiles for t in row_)
    if starving and shed.get("WHEAT", 0) == 0 and day <= 28 and money >= 800:
        need = min(6, int((money - 500) // max(1, prices.get("WHEAT", 25))))
        if need > 0:
            mo.append(["BUY_PRODUCT", "WHEAT", need])

    # animals: fert-engine ramp toward 6 cows + 3 sheep (funds strawberries)
    if day <= 10:
        cows_n = sheep_n = 0
        for row_ in tiles:
            for t_ in row_:
                if isinstance(t_, dict) and t_.get("kind") == "PASTURE" and "animal" in t_:
                    if t_["animal"] == "COW":
                        cows_n += 1
                    elif t_["animal"] == "SHEEP":
                        sheep_n += 1
        carried_cs = sum(inv_list[i].get("COW", 0) + inv_list[i].get("SHEEP", 0)
                         for i in range(n_units))
        stock_c = shed.get("COW", 0) + sum(inv_list[i].get("COW", 0) for i in range(n_units))
        stock_s = shed.get("SHEEP", 0) + sum(inv_list[i].get("SHEEP", 0) for i in range(n_units))
        want = None
        if day == 0 and stock_c == 0:
            want = "COW"
        elif cows_n + stock_c < TARGET_COWS:
            want = "COW"
        elif sheep_n + stock_s < N_PASTURE - TARGET_COWS:
            want = "SHEEP"
        if want and (pasture_empty or stock_c + stock_s - carried_cs > 0):
            reserve = 1100 if day == 0 else 500
            if money >= ANIMALS[want] + reserve:
                mo.append(["BUY_ANIMAL", want, 1])

    if 3 <= day <= 11:
        have = seeds.get("STRAWBERRY", 0)
        planted = sum(1 for row_ in tiles for t_ in row_
                      if isinstance(t_, dict) and t_.get("crop") == "STRAWBERRY")
        need = min(8, STRAW_N - have - planted)
        if need > 0 and money >= need * 100 + 500:
            mo.append(["BUY_SEED", "STRAWBERRY", need])

    if day == 0 or 9 <= day <= 11:
        need = MELON_N - seeds.get("MELON", 0)
        if need > 0 and money >= need * 80 + 300:
            mo.append(["BUY_SEED", "MELON", need])

    if 1 <= day <= 22 and nq < 4:
        cost = [1000, 2000, 4000][nq - 1]
        if money >= cost + 1100:
            mo.append(["BUY_LAND"])

    if day <= 24:
        need = min(plantable_empty + 20, 60) - seeds.get("WHEAT", 0)
        if day == 0:
            need = min(need, 18)
        need = max(0, min(need, int((money - 250) // 10)))
        if need > 0:
            mo.append(["BUY_SEED", "WHEAT", need])

    return {"farmer": farmer_op, "hands": hand_ops, "market": mo[:10]}
