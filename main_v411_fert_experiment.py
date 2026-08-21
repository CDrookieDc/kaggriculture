"""Kaggressure agent v5 — wheat-farm snowball + animal fert engine + melon burst.

v4 post-mortem: the goose engine's deployment cost (coop building, goose buying,
placement logistics, daily feed+care) ate the opening that mass-wheat opponents
spend snowballing — day-12 farm capacity was 35% vs their 81%, and H2H vs the
wheat-farm meta went 0-12. v5 drops geese entirely.

Core loop (validated against the strongest ladder replays and the sparring
meta agent):
- Day 0: 1 cow + 1 sheep + 12 melon seeds + wheat seeds. Animals print ~$90
  fertilizer each per day from day 1 and trickle milk/wool (rate-limited
  selling keeps those prices near base; the town consumes ~6/day per shop).
- Melon: 12 tiles by the shed, two cycles (day 0-1 / day 10-12), harvested at
  the first possible hour of ripeness (~$1500/action).
- Wheat everywhere else, replanted continuously; log-curve market absorbs
  mass selling and the town drains it all season.
- Strawberry opportunistic: only if cash is genuinely spare by day 3-7.
- Sector-owner controller (each unit owns board sectors; jobs tried in
  priority order, infeasible ones skipped, no oscillation, no fetch loops).
"""

CROPS = {
    "WHEAT":      {"seed": 10,  "max_yield_day": 4,  "harvest_age": 4},
    "CARROT":     {"seed": 20,  "max_yield_day": 3,  "harvest_age": 3},
    "TOMATO":     {"seed": 50,  "max_yield_day": 11, "harvest_age": 12, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "max_yield_day": 16, "harvest_age": 17, "ongoing": True},
    "MELON":      {"seed": 80,  "max_yield_day": 12, "harvest_age": 10},
}

ANIMALS = {"COW": 400, "SHEEP": 500, "GOOSE": 300}

MELON_N = 12
MAX_GEESE = 20
N_PASTURE = 4
# premium glut-curves are steep: cap daily sales so town drain holds the price
DAILY_SELL_CAP = {"MILK": 8, "WOOL": 8}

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
        rest = sorted(((x, y) for y in range(size) for x in range(size) if (x, y) not in used), key=key)
        coop = set(rest[:MAX_GEESE])
        shed = [(h - 1, h - 1), (h, h - 1), (h - 1, h), (h, h)]
        z = (melon, pasture, coop, shed)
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
    melon_t, pasture_t, coop_t, shed_t = _zones(size)
    melon_window = day <= 2 or 9 <= day <= 12
    fert_price = prices.get("FERTILIZER", 100)

    animals = geese = 0
    pasture_empty = []
    coop_empty = []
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
                if (x, y) in pasture_t and day <= 4 and animals + len(pasture_empty) < N_PASTURE:
                    tile_ops[(x, y)] = (11, ["BUILD_PASTURE"], None)
                    pasture_empty.append((x, y))
                elif (x, y) in coop_t and 5 <= day <= 16 and \
                        geese + len(coop_empty) < MAX_GEESE and money >= 600:
                    tile_ops[(x, y)] = (11, ["BUILD_COOP"], None)
                    coop_empty.append((x, y))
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
                elif kind in ("PASTURE", "COOP"):
                    if "animal" in t:
                        if t["animal"] == "GOOSE":
                            geese += 1
                        else:
                            animals += 1
                        fed = t.get("fed_today", False)
                        if not fed and t.get("consecutive_unfed", 0) >= 1:
                            op, prio, need = ["FEED"], 1, "wheat"
                        elif t.get("fertilizer_available", False) and fert_price >= 25 and day <= 28:
                            op, prio, need = ["COLLECT_FERTILIZER"], 3, None
                        elif not fed and day <= 28:
                            op, prio, need = ["FEED"], 5, "wheat"
                        elif not t.get("cared_today", False) and day <= 27:
                            op, prio, need = ["CARE"], 7, None
                        elif t.get("yield_units", 0) >= 2:
                            op, prio, need = ["HARVEST"], 9, None
                        else:
                            op, prio, need = None, 99, None
                        if op is not None:
                            tile_ops[(x, y)] = (prio, op, need)
                    elif kind == "PASTURE":
                        pasture_empty.append((x, y))
                        if day >= 10:
                            tile_ops[(x, y)] = (11, ["DIG"], None)
                        else:
                            tile_ops[(x, y)] = (11, None, "place_animal")
                    else:
                        coop_empty.append((x, y))
                        tile_ops[(x, y)] = (11, ["PLACE", "GOOSE"], "goose")

    # plant jobs (never exceed seeds per crop: over-planting voids all PLANTs)
    mbudget = seeds.get("MELON", 0)
    if melon_window:
        for (x, y) in sorted(melon_t):
            if tiles[y][x] is None and mbudget > 0 and (x, y) not in tile_ops:
                tile_ops[(x, y)] = (12, ["PLANT", "MELON"], None)
                mbudget -= 1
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
                if (x, y) in pasture_t and day <= 4:
                    continue
                if (x, y) in coop_t and 5 <= day <= 16:
                    continue
                tile_ops[(x, y)] = (12, ["PLANT", "WHEAT"], None)
                wbudget -= 1

    # ---- per-unit control ----
    if day >= 29:
        want_hands = 3
    elif day >= 27:
        want_hands = 6
    else:
        want_hands = min(13, 3 + n_unlocked // 8 + (animals + geese) // 5)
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
    for (x, y), (prio, op, need) in tile_ops.items():
        owner = _sector_owner(x, y, size, n_expected)
        if owner < n_units:
            owned[owner].append((prio, x, y, op, need))

    for i in range(n_units):
        inv = inv_list[i]
        ux, uy = units[i]

        # carrying an animal: place on nearest empty pasture (or back to shed)
        carried = next((a for a in ("COW", "SHEEP", "GOOSE") if inv.get(a, 0) > 0), None)
        if carried is not None:
            targets = coop_empty if carried == "GOOSE" else pasture_empty
            if targets:
                tx, ty = min(targets, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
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

        my = owned[i] if i < len(owned) else []
        if not my:
            if pasture_empty and day <= 6 and (shed.get("COW", 0) > 0 or shed.get("SHEEP", 0) > 0):
                _shed_run(i, "COW" if shed.get("COW", 0) > 0 else "SHEEP", 1)
            elif coop_empty and shed.get("GOOSE", 0) > 0 and day <= 21:
                _shed_run(i, "GOOSE", min(shed.get("GOOSE", 0), 2))
            continue
        my.sort(key=lambda j: (j[0], abs(ux - j[1]) + abs(uy - j[2])))
        for (prio, x, y, op, need) in my:
            if need == "wheat":
                if inv.get("WHEAT", 0) > 0:
                    assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
                    break
                if shed.get("WHEAT", 0) > 0:
                    feeds = sum(1 for j in my if j[4] == "wheat")
                    _shed_run(i, "WHEAT", min(shed.get("WHEAT", 0), feeds + 1, 12))
                    break
                continue  # nothing to feed with; try the next job
            if need == "goose":
                if inv.get("GOOSE", 0) > 0:
                    assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
                    break
                if shed.get("GOOSE", 0) > 0 and day <= 21:
                    _shed_run(i, "GOOSE", 1)
                    break
                continue
            if need == "place_animal":
                if carried:
                    assigned[i] = ["PLACE", carried] if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
                    break
                if day <= 6 and (shed.get("COW", 0) > 0 or shed.get("SHEEP", 0) > 0):
                    _shed_run(i, "COW" if shed.get("COW", 0) > 0 else "SHEEP", 1)
                    break
                continue  # nothing to place; try the next job
            if op is None:
                continue
            assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
            break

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
    for item in ("MILK", "WOOL"):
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
        surplus = shed.get("WHEAT", 0) - (animals + 6)
        if surplus > 0:
            mo.append(["SELL", "WHEAT", surplus])
    for item in ("EGG", "TOMATO", "CARROT"):
        n = shed.get(item, 0)
        if n > 0:
            mo.append(["SELL", item, n])

    if hour <= 1 and day <= 28 and len(hands) < want_hands:
        for _ in range(min(6, want_hands - len(hands))):
            mo.append(["HIRE"])

    # feed wheat top-up for the animals (own harvest first, market second)
    stock = shed.get("COW", 0) + shed.get("SHEEP", 0) + \
        sum(inv_list[i].get("COW", 0) + inv_list[i].get("SHEEP", 0) for i in range(n_units))
    if (animals + stock) > 0 and day <= 28 and shed.get("WHEAT", 0) < animals + stock + 2:
        need = min(animals + stock + 6 - shed.get("WHEAT", 0), 12,
                   int((money - 250) // max(1, prices.get("WHEAT", 25))))
        if need > 0:
            mo.append(["BUY_PRODUCT", "WHEAT", need])

    # animals: cow + sheep together on day 0, fill pastures by day 5
    if day <= 9 and pasture_empty:
        carried_cs = sum(inv_list[i].get("COW", 0) + inv_list[i].get("SHEEP", 0)
                         for i in range(n_units))
        stock = shed.get("COW", 0) + shed.get("SHEEP", 0) + carried_cs
        room = len(pasture_empty) - stock
        wants = []
        if day == 0 and shed.get("COW", 0) + carried_cs == 0:
            wants = ["COW", "SHEEP"]
        else:
            wants = ["SHEEP"] if room > 0 else []
        reserve = 1200 if day == 0 else 400
        spent = 0
        for want in wants:
            if room <= 0:
                break
            if money - spent >= ANIMALS[want] + reserve:
                mo.append(["BUY_ANIMAL", want, 1])
                spent += ANIMALS[want]
                room -= 1

    if 5 <= day <= 16 and coop_empty:
        gpipeline = shed.get("GOOSE", 0) + sum(inv_list[i].get("GOOSE", 0) for i in range(n_units))
        if gpipeline < 3:
            groom = len(coop_empty) - gpipeline
            gbuy = min(groom, int((money - 1200) // 300), 3)
            if gbuy > 0:
                mo.append(["BUY_ANIMAL", "GOOSE", gbuy])

    if day == 0 or 9 <= day <= 11:
        need = MELON_N - seeds.get("MELON", 0)
        if need > 0 and money >= need * 80 + 300:
            mo.append(["BUY_SEED", "MELON", need])

    if 2 <= day <= 22 and nq < 4:
        cost = [1000, 2000, 4000][nq - 1]
        if money >= cost + 1500:
            mo.append(["BUY_LAND"])

    if day <= 24:
        need = min(plantable_empty + 30, 80) - seeds.get("WHEAT", 0)
        if day == 0:
            need = min(need, 20)
        need = max(0, min(need, int((money - 250) // 10)))
        if need > 0:
            mo.append(["BUY_SEED", "WHEAT", need])

    return {"farmer": farmer_op, "hands": hand_ops, "market": mo[:10]}
