"""Kaggriculture agent v3 — sector-owner controller.

Strategy: 8 melon tiles by the shed (two cycles), ~28 goose coops clustered at
the center (eggs + fertilizer engine, log-curve market absorbs mass selling),
wheat everywhere else (feeds geese + sells; the town drains wheat all season).

Controller: the board is split into a G x G grid of sectors; each unit owns the
tiles of its sectors (stable within a day), so units stop oscillating between
reassigned jobs. Each turn a unit works the highest-priority pending op on the
tiles it owns: feed/care/harvest/collect for geese, water/harvest/plant for
crops, drop at the shed when carrying goods, fetch wheat/geese from the shed
when its own work needs them.
"""

CROPS = {
    "WHEAT":      {"seed": 10,  "max_yield_day": 4,  "harvest_age": 4},
    "CARROT":     {"seed": 20,  "max_yield_day": 3,  "harvest_age": 3},
    "TOMATO":     {"seed": 50,  "max_yield_day": 11, "harvest_age": 12},
    "STRAWBERRY": {"seed": 100, "max_yield_day": 16, "harvest_age": 17},
    "MELON":      {"seed": 80,  "max_yield_day": 12, "harvest_age": 10},
}

MAX_GEESE = 30
GOOSE_COST = 300

_ZONES = {}


def _zones(size):
    z = _ZONES.get(size)
    if z is None:
        h = size // 2
        cx = cy = h - 0.5
        nw = [(x, y) for y in range(h) for x in range(h)]
        nw.sort(key=lambda t: (abs(t[0] - cx) + abs(t[1] - cy), t[1], t[0]))
        melon = set(nw[:8])
        allt = [(x, y) for y in range(size) for x in range(size) if (x, y) not in melon]
        allt.sort(key=lambda t: (abs(t[0] - cx) + abs(t[1] - cy), t[1], t[0]))
        coop = set(allt[:MAX_GEESE])
        shed = [(h - 1, h - 1), (h, h - 1), (h - 1, h), (h, h)]
        z = (melon, coop, shed)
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
    melon_t, coop_t, shed_t = _zones(size)
    melon_window = day <= 2 or 9 <= day <= 12
    build_window = 5 <= day <= 18

    geese = 0
    coop_empty = []
    n_unlocked = 0
    fert_price = prices.get("FERTILIZER", 100)

    # tile_ops[(x, y)] = (prio, op, need)  — one top op per tile this turn
    tile_ops = {}
    plantable_empty = 0
    for y in range(size):
        row = tiles[y]
        for x in range(size):
            t = row[x]
            if t != "LOCKED":
                n_unlocked += 1
            if t is None:
                if (x, y) in coop_t and build_window and geese + len(coop_empty) < MAX_GEESE and money >= 600:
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
                    if age >= cd["harvest_age"]:
                        if t["crop"] == "MELON":
                            prio = 2  # melon harvest = ~$1500 per action
                        else:
                            prio = 2 if age > cd["harvest_age"] else 6
                        tile_ops[(x, y)] = (prio, ["HARVEST"], None)
                    elif not t.get("watered_today", False):
                        wstart = (cd["max_yield_day"] + 1) // 2
                        survival = t.get("consecutive_unwatered", 0) >= 1 or t.get("planted_day") == day
                        if survival:
                            tile_ops[(x, y)] = (4, ["WATER"], None)
                        elif wstart <= age <= cd["max_yield_day"] and day <= 28:
                            tile_ops[(x, y)] = (10, ["WATER"], None)
                elif kind == "COOP":
                    if "animal" in t:
                        geese += 1
                        fed = t.get("fed_today", False)
                        if not fed and t.get("consecutive_unfed", 0) >= 1:
                            op, prio, need = ["FEED"], 1, "wheat"
                        elif t.get("yield_units", 0) >= 3:
                            op, prio, need = ["HARVEST"], 2, None
                        elif not fed and day <= 28:
                            op, prio, need = ["FEED"], 5, "wheat"
                        elif not t.get("cared_today", False) and day <= 27:
                            op, prio, need = ["CARE"], 7, None
                        elif t.get("fertilizer_available", False) and day <= 28:
                            fp = 3 if fert_price >= 60 else (7 if fert_price >= 30 else 99)
                            op, prio, need = ["COLLECT_FERTILIZER"], fp, None
                        elif t.get("yield_units", 0) >= 2:
                            op, prio, need = ["HARVEST"], 9, None
                        else:
                            op, prio, need = None, 99, None
                        if op is not None:
                            tile_ops[(x, y)] = (prio, op, need)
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
                tile_ops[(x, y)] = (12, ["PLANT", "WHEAT"], None)
                wbudget -= 1

    # ---- per-unit control ----
    if day >= 29:
        want_hands = 3
    elif day >= 27:
        want_hands = 6
    else:
        want_hands = min(13, 3 + n_unlocked // 8 + geese // 5)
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

        # carrying a goose: place it
        if inv.get("GOOSE", 0) > 0 and coop_empty:
            tx, ty = min(coop_empty, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
            assigned[i] = ["PLACE", "GOOSE"] if (ux, uy) == (tx, ty) else [_step_toward(ux, uy, tx, ty)]
            continue
        # full inventory: drop goods at the shed
        goods = sum(v for k, v in inv.items() if k != "WHEAT")
        if goods >= 8 or (day >= 28 and sum(inv.values()) > 0):
            tx, ty = min(shed_t, key=lambda t: abs(t[0] - ux) + abs(t[1] - uy))
            assigned[i] = ["DROP"] if (ux, uy) == (tx, ty) else [_step_toward(ux, uy, tx, ty)]
            continue

        my = owned[i] if i < len(owned) else []
        if not my:
            if shed.get("GOOSE", 0) > 0 and coop_empty and day <= 21:
                _shed_run(i, "GOOSE", min(shed.get("GOOSE", 0), 2))
            continue
        my.sort(key=lambda j: j[0])
        top_prio = my[0][0]
        cands = [j for j in my if j[0] == top_prio]
        prio, x, y, op, need = min(cands, key=lambda j: abs(ux - j[1]) + abs(uy - j[2]))
        if need == "wheat" and inv.get("WHEAT", 0) <= 0:
            feeds = sum(1 for j in my if j[4] == "wheat")
            _shed_run(i, "WHEAT", min(shed.get("WHEAT", 0), feeds + 1, 14))
            continue
        if need == "goose" and inv.get("GOOSE", 0) <= 0:
            if shed.get("GOOSE", 0) > 0 and day <= 21:
                _shed_run(i, "GOOSE", 1)
            continue
        assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]

    farmer_op = assigned[0] if assigned[0] is not None else ["PASS"]
    hand_ops = [assigned[i] if assigned[i] is not None else ["PASS"] for i in range(1, n_units)]

    # ---- market ----
    mo = []
    n = shed.get("MELON", 0)
    if n > 0:
        mo.append(["SELL", "MELON", n])
    n = shed.get("EGG", 0)
    if n > 0:
        mo.append(["SELL", "EGG", n])
    n = shed.get("FERTILIZER", 0)
    if n > 0:
        mo.append(["SELL", "FERTILIZER", n])

    if day >= 28:
        for item in ("WHEAT", "MILK", "WOOL", "TOMATO", "STRAWBERRY", "CARROT"):
            n = shed.get(item, 0)
            if n > 0:
                mo.append(["SELL", item, n])
    else:
        surplus = shed.get("WHEAT", 0) - (geese + 6)
        if surplus > 0:
            mo.append(["SELL", "WHEAT", surplus])
    for item in ("MILK", "WOOL", "TOMATO", "STRAWBERRY", "CARROT"):
        n = shed.get(item, 0)
        if n > 0:
            mo.append(["SELL", item, n])

    if hour <= 1 and day <= 28 and len(hands) < want_hands:
        for _ in range(min(6, want_hands - len(hands))):
            mo.append(["HIRE"])

    if geese > 0 and day <= 28 and shed.get("WHEAT", 0) < geese * 0.7:
        need = min(geese + 10 - shed.get("WHEAT", 0), int((money - 1500) // max(1, prices.get("WHEAT", 25))))
        if need > 0:
            mo.append(["BUY_PRODUCT", "WHEAT", need])

    if 5 <= day <= 19 and coop_empty:
        pipeline = shed.get("GOOSE", 0) + sum(inv_list[i].get("GOOSE", 0) for i in range(n_units))
        if pipeline < 3:
            room = len(coop_empty) - pipeline
            buy = min(room, int((money - 1800) // GOOSE_COST), 3)
            if buy > 0:
                mo.append(["BUY_ANIMAL", "GOOSE", buy])

    if day == 0 or 9 <= day <= 11:
        need = 8 - seeds.get("MELON", 0)
        if need > 0 and money >= need * 80 + 300:
            mo.append(["BUY_SEED", "MELON", need])

    if day <= 22 and nq < 4:
        cost = [1000, 2000, 4000][nq - 1]
        if money >= cost + 1800:
            mo.append(["BUY_LAND"])

    if day <= 24:
        need = min(plantable_empty + 30, 80) - seeds.get("WHEAT", 0)
        need = max(0, min(need, int((money - 300) // 10)))
        if need > 0:
            mo.append(["BUY_SEED", "WHEAT", need])

    return {"farmer": farmer_op, "hands": hand_ops, "market": mo[:10]}
