"""Kaggressure agent v4 — mixed farm: fert animals + melon + strawberry + geese + wheat.

Lessons from ladder replays (lost 120k vs 89k opponents):
- Animals from day 0 print fertilizer (~$90 each/day, no feeding needed to
  survive the first day); milk/wool are bonus income sold at the town's
  consumption rate so prices stay near base.
- Premium crops (strawberry) don't crash if sold no faster than the town shops
  drain them (~6 units/day per demanding shop instance + 1 for the center).
- Wheat at scale is the single biggest earner; keep ~50+ wheat tiles.

Controller (unchanged from v3): sector-owner grid so units never oscillate.
Zones by distance to the shed: 12 melon (NW), 20 goose coops, 4 pastures,
20 strawberries (day 4-9, one 17-day cycle), everything else wheat.
"""

CROPS = {
    "WHEAT":      {"seed": 10,  "max_yield_day": 4,  "harvest_age": 4},
    "CARROT":     {"seed": 20,  "max_yield_day": 3,  "harvest_age": 3},
    "TOMATO":     {"seed": 50,  "max_yield_day": 11, "harvest_age": 12, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "max_yield_day": 16, "harvest_age": 17, "ongoing": True},
    "MELON":      {"seed": 80,  "max_yield_day": 12, "harvest_age": 10},
}

ANIMALS_INFO = {
    "GOOSE": {"cost": 300, "structure": "COOP", "product": "EGG"},
    "COW":   {"cost": 400, "structure": "PASTURE", "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "product": "WOOL"},
}

MELON_N = 12
MAX_GEESE = 20
N_PASTURE = 5
STRAW_N = 22
DAILY_SELL_CAP = {"MILK": 8, "WOOL": 8, "STRAWBERRY": 12}

SHOPS_DEMAND = {
    "BAKERY": ("EGG", "WHEAT"),
    "PIZZA_SHOP": ("MILK", "TOMATO", "WHEAT"),
    "BRUNCH_SPOT": ("EGG", "WHEAT", "STRAWBERRY"),
    "YARN_STORE": ("WOOL",),
    "ICE_CREAM_SHOP": ("STRAWBERRY", "MILK", "WHEAT"),
    "PET_CAFE": ("CARROT",),
    "SMOOTHIE_SHOP": ("STRAWBERRY", "MILK"),
    "FARMERS_MARKET": ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY"),
}

_ZONES = {}
_SOLD = {"day": -1, "n": {}}


def _zones(size):
    z = _ZONES.get(size)
    if z is None:
        h = size // 2
        cx = cy = h - 0.5
        key = lambda t: (abs(t[0] - cx) + abs(t[1] - cy), t[1], t[0])
        nw = [(x, y) for y in range(h) for x in range(h)]
        nw.sort(key=key)
        melon = set(nw[:MELON_N])
        pasture = set(nw[MELON_N:MELON_N + N_PASTURE])
        rest = [(x, y) for y in range(size) for x in range(size)
                if (x, y) not in melon and (x, y) not in pasture]
        rest.sort(key=key)
        coop = set(rest[:MAX_GEESE])
        straw = set(rest[MAX_GEESE:MAX_GEESE + STRAW_N])
        shed = [(h - 1, h - 1), (h, h - 1), (h - 1, h), (h, h)]
        z = (melon, coop, pasture, straw, shed)
        _ZONES[size] = z
    return z


def _drain_rate(item, shops):
    r = 1  # town center, once per day
    for s in shops:
        prods = SHOPS_DEMAND.get(s, ())
        mult = 2 if len(prods) == 1 else 1
        if item in prods:
            r += 6 * mult
    return r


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
    shops = (obs.get("town") or {}).get("unlocked_shops") or []

    if _SOLD["day"] != day:
        _SOLD.update(day=day, n={})

    units = [tuple(me.get("farmer") or (0, 0))] + [tuple(h) for h in hands]
    n_units = len(units)
    melon_t, coop_t, pasture_t, straw_t, shed_t = _zones(size)
    melon_window = day <= 2 or 9 <= day <= 12
    coop_build_window = 5 <= day <= 16
    straw_window = 3 <= day <= 8
    pasture_window = day <= 5

    geese = cows = sheep = 0
    coop_empty = []
    pasture_empty = []
    n_unlocked = 0
    fert_price = prices.get("FERTILIZER", 100)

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
                if (x, y) in pasture_t and pasture_window and \
                        cows + sheep + len(pasture_empty) < N_PASTURE:
                    tile_ops[(x, y)] = (11, ["BUILD_PASTURE"], None)
                    pasture_empty.append((x, y))
                elif (x, y) in coop_t and coop_build_window and \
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
                            prio = 2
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
                elif kind in ("COOP", "PASTURE"):
                    if "animal" in t:
                        a = t["animal"]
                        if a == "GOOSE":
                            geese += 1
                        elif a == "COW":
                            cows += 1
                        else:
                            sheep += 1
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
                        if kind == "COOP":
                            coop_empty.append((x, y))
                            tile_ops[(x, y)] = (11, ["PLACE", "GOOSE"], "goose")
                        else:
                            pasture_empty.append((x, y))
                            tile_ops[(x, y)] = (11, None, "place_animal")
    animals = geese + cows + sheep

    # plant jobs (never exceed seeds per crop: over-planting voids all PLANTs)
    sbudget = seeds.get("STRAWBERRY", 0)
    if straw_window:
        for (x, y) in sorted(straw_t):
            if tiles[y][x] is None and sbudget > 0 and (x, y) not in tile_ops:
                tile_ops[(x, y)] = (12, ["PLANT", "STRAWBERRY"], None)
                sbudget -= 1
    mbudget = seeds.get("MELON", 0)
    if melon_window:
        for (x, y) in sorted(melon_t):
            if tiles[y][x] is None and mbudget > 0 and (x, y) not in tile_ops:
                tile_ops[(x, y)] = (12, ["PLANT", "MELON"], None)
                mbudget -= 1
    wbudget = seeds.get("WHEAT", 0)
    if day <= 2:
        wbudget = min(wbudget, 12)
    if day <= 25:
        for y in range(size):
            for x in range(size):
                if wbudget <= 0:
                    break
                if tiles[y][x] is not None or (x, y) in tile_ops:
                    continue
                if (x, y) in melon_t and melon_window:
                    continue
                if (x, y) in coop_t and coop_build_window:
                    continue
                if (x, y) in straw_t and straw_window:
                    continue
                if (x, y) in pasture_t and pasture_window:
                    continue
                tile_ops[(x, y)] = (12, ["PLANT", "WHEAT"], None)
                wbudget -= 1

    # ---- per-unit control ----
    if day >= 29:
        want_hands = 3
    elif day >= 27:
        want_hands = 6
    else:
        want_hands = min(13, 3 + n_unlocked // 8 + animals // 5, 4 + 2 * day)
        if money < 300:
            want_hands = min(want_hands, 5)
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

        # carrying an animal: place it on a matching structure (or back to shed)
        carried = None
        for a in ("COW", "SHEEP", "GOOSE"):
            if inv.get(a, 0) > 0:
                carried = a
                break
        if carried is not None:
            struct = ANIMALS_INFO[carried]["structure"]
            targets = coop_empty if struct == "COOP" else pasture_empty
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
            # idle: fetch an animal from the shed if structures wait
            if pasture_empty and day <= 8 and (shed.get("COW", 0) > 0 or shed.get("SHEEP", 0) > 0):
                _shed_run(i, "COW" if shed.get("COW", 0) > 0 else "SHEEP", 1)
            elif coop_empty and shed.get("GOOSE", 0) > 0 and day <= 21:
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
        if need == "place_animal":
            if inv.get("COW", 0) > 0 or inv.get("SHEEP", 0) > 0:
                a = "COW" if inv.get("COW", 0) > 0 else "SHEEP"
                assigned[i] = ["PLACE", a] if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]
            elif day <= 8 and (shed.get("COW", 0) > 0 or shed.get("SHEEP", 0) > 0):
                _shed_run(i, "COW" if shed.get("COW", 0) > 0 else "SHEEP", 1)
            continue
        if op is None:
            continue
        assigned[i] = list(op) if (ux, uy) == (x, y) else [_step_toward(ux, uy, x, y)]

    farmer_op = assigned[0] if assigned[0] is not None else ["PASS"]
    hand_ops = [assigned[i] if assigned[i] is not None else ["PASS"] for i in range(1, n_units)]

    # ---- market ----
    mo = []

    def _sell(item, n):
        if n > 0:
            mo.append(["SELL", item, n])
            _SOLD["n"][item] = _SOLD["n"].get(item, 0) + n

    # free-selling products (absorbing curves or batches priced in already)
    _sell("MELON", shed.get("MELON", 0))
    _sell("EGG", shed.get("EGG", 0))
    _sell("FERTILIZER", shed.get("FERTILIZER", 0))

    # rate-limited premium products: fixed daily caps, clear stock by day 29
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
        surplus = shed.get("WHEAT", 0) - (animals + 6)
        if surplus > 0:
            mo.append(["SELL", "WHEAT", surplus])
    for item in ("TOMATO", "CARROT"):
        n = shed.get(item, 0)
        if n > 0 and day >= 26:
            mo.append(["SELL", item, n])

    if hour <= 1 and day <= 28 and len(hands) < want_hands:
        for _ in range(min(6, want_hands - len(hands))):
            mo.append(["HIRE"])

    # feed wheat top-up
    if animals > 0 and day <= 28 and shed.get("WHEAT", 0) < animals * 0.7:
        need = min(animals + 10 - shed.get("WHEAT", 0), int((money - 1500) // max(1, prices.get("WHEAT", 25))))
        if need > 0:
            mo.append(["BUY_PRODUCT", "WHEAT", need])

    # fert animals: cow + sheep early, fill pastures by day 6
    if day <= 6 and pasture_empty:
        carried_cs = sum(inv_list[i].get("COW", 0) + inv_list[i].get("SHEEP", 0)
                         for i in range(n_units))
        stock = shed.get("COW", 0) + shed.get("SHEEP", 0) + carried_cs
        room = len(pasture_empty) - stock
        if room > 0:
            reserve = 1400 if day == 0 else 800
            want = "COW" if day == 0 and shed.get("COW", 0) + carried_cs == 0 else "SHEEP"
            cost = 400 if want == "COW" else 500
            if money >= cost + reserve:
                mo.append(["BUY_ANIMAL", want, 1])

    # geese for empty coops (small placement pipeline)
    if 5 <= day <= 16 and coop_empty:
        pipeline = shed.get("GOOSE", 0) + sum(inv_list[i].get("GOOSE", 0) for i in range(n_units))
        if pipeline < 3:
            room = len(coop_empty) - pipeline
            buy = min(room, int((money - 1800) // 300), 3)
            if buy > 0:
                mo.append(["BUY_ANIMAL", "GOOSE", buy])

    if 2 <= day <= 7:
        batch = 12 if day <= 5 else STRAW_N
        need = min(batch, STRAW_N) - seeds.get("STRAWBERRY", 0)
        if need > 0 and money >= need * 100 + 700:
            mo.append(["BUY_SEED", "STRAWBERRY", need])

    if day == 0 or 9 <= day <= 11:
        need = MELON_N - seeds.get("MELON", 0)
        if need > 0 and money >= need * 80 + 300:
            mo.append(["BUY_SEED", "MELON", need])

    if 3 <= day <= 22 and nq < 4:
        cost = [1000, 2000, 4000][nq - 1]
        if money >= cost + 1500:
            mo.append(["BUY_LAND"])

    if day <= 24:
        cap = 20 if day == 0 else (25 if day <= 9 else 30)
        need = min(plantable_empty, cap) - seeds.get("WHEAT", 0)
        need = max(0, min(need, int((money - 250) // 10)))
        if need > 0:
            mo.append(["BUY_SEED", "WHEAT", need])

    return {"farmer": farmer_op, "hands": hand_ops, "market": mo[:10]}
