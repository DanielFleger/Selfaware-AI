"""SamurAI's first brain: her opening and the phase "grow" of the strategy eco.growth_first
(ai/catalog/strategies.json).

It looks at what the eye shows for her place and names the next building, or nothing (Daniel 22.12.2026: "erste haende
dann schon ein kleiner test im spiel"). The tax, the rations and the army are the business of economy.py and army.py,
next to this file; which workplace a free peasant gets is reckoned in works.py. She asks again after every order she
gives, with that order counted in (ai/run.py), so that all she has the wood for goes out in one go.

The order (Daniel 25.12.2026, his own opening; the plan he approved that evening):
  1. no granary                      -> a granary (food has nowhere to go without it)
  2. no market                       -> a market: from then on her gold buys the wood for the rest
  3. fewer than ROOM_AHEAD places are free in her houses
                                     -> a hovel (people come only while there is room), however many peasants are
                                        free; while the wood for it is missing, step 6
  4. her castle is still small (OPENING_PEOPLE) and lacks something of OPENING
                                     -> four hovels, ten woodcutters' huts, seven apple farms, in this order. The
                                        workplaces stand before their people come: a peasant arrives every 50 ticks at
                                        best, and an apple tree ripens without a farmer (shc-lexicon
                                        tactics_rules.json, seasoning). The farms come as two groups: the first
                                        half at once (FIRST_GROUP), the other half when the trees of the first turn
                                        ripe - whether her castle is still small then or not (ai/run.py, orchard)
  5. no mercenary post               -> a mercenary post (economy.py puts it before step 3 as soon as she has gold for
                                        fighters)
  6. a peasant at the fire is free   -> the workplace her reckoning names for him (`work`, ai/brain/works.py: the
                                        chain whose workers bring most). Nothing while it names none
  7. otherwise                       -> nothing
A building the map has no place for is passed over.

Until 25.12.2026 a hut came first, then the granary, and a workplace only for a peasant who already sat at her fire; the
post came with ten people and the market after it. In Daniel's three matches of that noon that made 1 to 3 huts, 1 to 4
apple farms and one hovel by tick 1000, her houses were full from tick 500 to 560 on, and 1700 to 2000 gold lay unused
until tick 1200 (evidence: DD-Berichte/SAI/belege/2026-12-25_lexikon-armee/eroeffnung_heute.txt, unbenutzt_heute.txt).
Before that a free peasant got a hut or an apple farm in turn: 12 huts at tick 1500 with 2 wood in her store (team probe
15), up to 64 huts for one tree (the second checker's P3).

"Free" is a peasant at the fire for whom no workplace is open. A new workplace does not get its worker at once (read from
the eye on 23.12.2026 at tick 201 of the first probe match: her hut stood, four peasants sat at the fire, no woodcutter
yet; the reading is not kept in an evidence file). So a workplace without its worker counts as an open job and takes one
peasant off the free ones - otherwise she would build one workplace per view. Other free peasants still get workplaces.

Costs come from the game (ai/hands asks its cost table), never from this file.
"""

import importlib.util
import os
import sys


def _beside(name):
    """A module that lies next to this file, loaded once and shared via sys.modules."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        raise
    return module


_FACTS = _facts()
works = _beside("works")


def _corpus():
    """Load ai.corpus once as singleton package even when growth.py is loaded standalone."""
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    import ai.corpus as corpus

    return corpus


_CORPUS = _corpus()
_SCHEMA = _CORPUS.schema
_PHYS = _CORPUS.openshc_physics
VANILLA = _SCHEMA.VANILLA
WOOD = _FACTS.EYE_GOODS_INDEX[
    "WOOD"
]  # source: ai/facts.py EYE_GOODS_INDEX (0-based in eye.json; wood is ware 2)
PEASANT = _FACTS.PEASANT  # source: ai/facts.py, type 1 UT_PEASANT "peasants wait at the campground"

HUT, GRANARY, APPLE_FARM, HOVEL = works.HUT, "BT_GRANARY", works.APPLE_FARM, "BT_HOVEL"
MARKET, POST = (
    "BT_MARKETPLACE",
    "BT_MERCENARYPOST",
)  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entries with mapper 77 and 86
KEEP_HOLDS = 10  # source: the eye's "housing" before her first hovel, in all six openings of Daniel's matches of
# 25.12.2026 (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/wohnraum_am_anfang.txt)
HOVEL_HOLDS = 8  # source: shc-lexicon buildings/hovel.json, population_provided.game
OPENING = (
    (HOVEL, 4),
    (HUT, 10),
    (APPLE_FARM, 7),
)  # source: Daniel 25.12.2026 - granary, market, houses, then woodcutters (not sparing, a good ten), then apple
# farms. Four hovels and seven farms are what the 100 wood of the start pay for beside that: 5 + 5 + 24 + 30 + 35 = 99
# So many of her opening's farms are her first group; the others are her second, planted when the trees of the first turn
# ripe. From then on one of the two groups always bears, and every farmer picks where the trees are ripe (he takes any ripe
# apple tree within 30 tiles, whoever planted it)
FARMS = dict(OPENING)[APPLE_FARM]
FIRST_GROUP = (FARMS + 1) // 2  # source: Daniel 04.10.2026, seasoning
OPENING_PEOPLE = (
    KEEP_HOLDS + HOVEL_HOLDS * dict(OPENING)[HOVEL]
)  # source: what those houses hold. A castle
# that has outgrown them - one she takes over in the middle of a match - is not measured by the opening
ROOM_AHEAD = 5  # source: the plan Daniel approved on 25.12.2026 - a hovel as soon as fewer than five places are free.
# At her fastest a peasant comes every 50 ticks (processSingleTimeTick 0x0045CA20: the clock starts at 2000 of 4000 and
# gains 40 a tick), so five places last 250 ticks; an order of hers stood after 10 to 200 (auftrag_gegen_liste.txt)


def staff(view, slot, types):
    """(code name -> buildings of hers, unit type -> units of hers who work at one of her workplaces)."""
    units = view["units"]
    have = {
        name: view["buildings"].get("%d:%d" % (slot, number), 0) for name, number in types.items()
    }
    # every kind of unit that works at one of her workplaces: an iron mine has two kinds (works.py, "helper")
    kinds = {
        work[key]
        for work in works.ALL_WORKS.values()
        for key in ("worker", "helper")
        if key in work
    } | {work["worker"] for work in works.SERVICES.values()}
    return have, {kind: units.get("%d:%d" % (slot, kind), 0) for kind in kinds}


def waiting(view, slot, types):
    """{code name: how many of her workplaces of this kind wait for a worker} (works.waiting)."""
    return works.waiting(*staff(view, slot, types))


def state(view, slot, types):
    """What the brain needs of the eye's view for one place. `types` maps a building's code name to its type number."""
    player = [p for p in view["players"] if p["slot"] == slot][0]
    units, (have, workers) = view["units"], staff(view, slot, types)
    return {
        "wood": player["goods"][WOOD],
        "population": player["population"],
        "housing": player["housing"],
        "peasants": units.get("%d:%d" % (slot, PEASANT), 0),
        "open_jobs": works.open_jobs(have, workers),
        "have": have,
    }


def free(s):
    """Peasants at the fire for whom no workplace is open."""
    return s["peasants"] - s["open_jobs"]


def opening(s, blocked=()):
    """The next building of steps 1 to 5 above, without looking at the wood; None when nothing of them is missing.
    `blocked` are buildings the map has no place for: she passes them over instead of asking for them again and again
    (probe 3 on 23.12.2026: with no place left for an apple farm she stood still, although wood, free peasants and full
    houses were there)."""
    have = s["have"]

    def lacks(code, number=1):
        return code not in blocked and have.get(code, 0) < number

    if lacks(GRANARY):
        return GRANARY
    if lacks(MARKET):
        return MARKET
    # little room left: a hovel first, however many peasants are free - people come only while there is room, and
    # everybody at her fire pays tax and can be recruited.
    # Until 25.12.2026 a hovel came only when nobody was free: with 5 to 10 peasants always at her fire her castle
    # stood at "114 of 114" people for 3000 ticks (team probes 21, 22 and 24). Then for two hours: the hovel first
    # only while fewer than eight were free - and once her books of food named an apple farm for every free
    # peasant, she stood at "42 of 42" from tick 4300 to 7300 with up to 23 of them at her fire (team probe 31).
    # Then only once her houses were full - and until the next one stood nobody came
    if s["housing"] - s["population"] < ROOM_AHEAD and HOVEL not in blocked:
        return HOVEL
    if s["population"] <= OPENING_PEOPLE:
        for code, number in OPENING:
            if lacks(code, number):
                return code
    if s.get("farms_owed") and lacks(APPLE_FARM, FARMS):
        return APPLE_FARM  # held back for the trees of her first group (FIRST_GROUP): due at any size of her castle
    return POST if lacks(POST) else None


def wanted(s, blocked=(), work=None):
    """The building the order above asks for, without looking at the wood. `work` is the workplace her reckoning names
    for a free peasant, or None."""
    return opening(s, blocked) or (work if free(s) > 0 else None)


def next_build(s, cost, blocked=(), work=None):
    """The next building, or None when nothing is wanted or the wood is missing. `cost` maps a code name to its wood."""
    want = wanted(s, blocked, work)
    if want is None or s["wood"] >= cost[want]:
        return want
    if free(s) <= 0:
        return None
    # too little wood for it, and a peasant sits at her fire with nothing to do
    if want == HOVEL and work is not None and s["wood"] >= cost[work]:
        # the workplace she can pay goes first - with 5 wood, full houses and no gold she built nothing, though an
        # apple farm costs just that (the fifth checker's S10)
        return work
    if not s["have"].get(HUT) and HUT not in blocked and s["wood"] >= cost[HUT]:
        # and nobody fells a tree: without a hut that wood may never come
        return HUT
    return None


def counted_in(s, code):
    """The state as it is once this building stands: its wood is spent, its workplaces wait for their people."""
    have = dict(s["have"])
    have[code] = have.get(code, 0) + 1
    crew = {**works.ALL_WORKS, **works.SERVICES}.get(code, {}).get("crew", 0)
    room = HOVEL_HOLDS if code == HOVEL else 0
    return dict(s, have=have, open_jobs=s["open_jobs"] + crew, housing=s["housing"] + room)


# --- Balance-Agnostic First-Principles Opening Planner (all gold starts & balances) ---
CHAPEL, INN = "BT_CHAPEL", "BT_INN"
BARRACKS, ENGINEERS_GUILD, STABLES = "BT_BARRACKS", "BT_ENGINEERSGUILD", "BT_STABLES"
ARMOURY = works.ARMOURY
DAIRY_FARM, HUNTER = works.DAIRY_FARM, works.HUNTER
QUARRY, OX_TETHER, IRON_MINE, PITCH_RIG = (
    works.QUARRY,
    works.OX_TETHER,
    works.IRON_MINE,
    works.PITCH_RIG,
)
BLACKSMITH, ARMOURER, FLETCHER, POLETURNER, TANNER = (
    works.BLACKSMITH,
    works.ARMOURER,
    works.FLETCHER,
    works.POLETURNER,
    works.TANNER,
)

# Direct food buildings evaluated by continuous capital-shadow-price ROI
_FOOD_CHAINS = (
    (APPLE_FARM, _SCHEMA.RT_APPLE),
    (DAIRY_FARM, _SCHEMA.RT_CHEESE),
    (HUNTER, _SCHEMA.RT_MEAT),
)
# Export weapon/armor workshops evaluated by continuous capital-shadow-price ROI
_WORKSHOP_CHAINS = (
    (FLETCHER, _SCHEMA.RT_CROSSBOW),
    (POLETURNER, _SCHEMA.RT_SPEAR),
    (BLACKSMITH, _SCHEMA.RT_SWORD),
    (ARMOURER, _SCHEMA.RT_IRONARMOR),
    (TANNER, _SCHEMA.RT_LEATHERARMOR),
)
_LOT = 5


def capital_shadow_price(capital_gold, tick=0, no_rush_ticks=0):
    """Continuous shadow price of capital lambda(K, t) in [0.015 .. 0.30] per month.

    High when liquid capital K is scarce (0k start -> strict wood/gold conservation, zero
    deadlocks); smoothly drops as K grows (2k -> 3k -> 10k -> aggressive compounding,
    instant popularity=100 ramp, early comfort buildings and weapon workshops).
    """
    k = max(0.0, float(capital_gold))
    no_rush_months = max(0.0, float(no_rush_ticks)) / _PHYS.MONTH_TICKS
    time_factor = 1.0 / (1.0 + max(0.0, float(tick)) / (6.0 * _PHYS.MONTH_TICKS))
    horizon_factor = 1.0 / (1.0 + no_rush_months / 12.0)
    base = 0.28 / (1.0 + k / 1500.0)
    return max(0.015, round(base * (0.7 + 0.3 * time_factor) * horizon_factor, 6))


def _effective_building_cost(code, rules, stock, has_market, wood_scarcity=1.0):
    """Effective gold-equivalent capital cost C(b) accounting for in-stock vs bought materials."""
    w, st, ir, pi, g = rules.building_cost(code)

    def mat_cost(ware, qty, scarcity=1.0):
        if qty <= 0:
            return 0.0
        in_stock = max(0, int(stock.get(ware, 0)))
        from_stock = min(qty, in_stock)
        bought = qty - from_stock
        sell_p = rules.sell_unit_price(ware)
        buy_p = rules.buy_unit_price(ware)
        # In-stock resources cost opportunity value (sell price, or scarcity-weighted buy price)
        stock_val = from_stock * (sell_p if sell_p > 0 else buy_p * 0.5) * scarcity
        if bought > 0:
            if not has_market or buy_p <= 0:
                return float("inf")
            stock_val += bought * buy_p
        return stock_val

    return (
        float(g)
        + mat_cost(_SCHEMA.RT_WOOD, w, wood_scarcity)
        + mat_cost(_SCHEMA.RT_STONE, st, 1.0)
        + mat_cost(_SCHEMA.RT_IRON, ir, 1.0)
        + mat_cost(_SCHEMA.RT_PITCH, pi, 1.0)
    )


def opening_score(
    code,
    rules,
    lam,
    *,
    have=None,
    stock=None,
    population=24,
    housing=42,
    no_rush_ticks=0,
    has_market=True,
):
    """First-principles continuous capital-shadow-price ROI: Score(b, lambda(K, t)) = V(b) - lambda * C(b)."""
    active = VANILLA if rules is None else rules
    have = have or {}
    stock = stock or {}
    wood_scarcity = 1.6 if stock.get(_SCHEMA.RT_WOOD, 0) < 30 else 1.0
    cost = _effective_building_cost(code, active, stock, has_market, wood_scarcity)
    if cost == float("inf"):
        return float("-inf")

    # Compute marginal monthly economic/popularity value V(b) directly from OpenSHC physics
    if code == HUT:
        # Value of a woodcutter measured at wood buy price while growing (saves buying wood!)
        wood_deliv = _PHYS.effective_delivery(active, _SCHEMA.RT_WOOD, 0)
        wood_mo = (
            wood_deliv * _PHYS.MONTH_TICKS / (_PHYS.WOOD_WORK_TICKS + _PHYS.WOOD_TILE_TICKS * 16.0)
        )
        # Diminishing return after 10 huts
        diminish = 1.0 / (1.0 + 0.12 * max(0, have.get(HUT, 0) - 4))
        value = wood_mo * max(active.buy_unit_price(_SCHEMA.RT_WOOD), 2.0) * diminish
    elif code == APPLE_FARM:
        value = _PHYS.worker_cycle_prior(_SCHEMA.RT_APPLE, 12.0, active)
    elif code == DAIRY_FARM:
        value = _PHYS.worker_cycle_prior(_SCHEMA.RT_CHEESE, 12.0, active)
    elif code == HUNTER:
        # Hunters walk farther to roaming deer herds (~28 tiles) and deplete finite deer quickly
        diminish = 1.0 / (1.0 + 0.5 * have.get(HUNTER, 0))
        value = _PHYS.worker_cycle_prior(_SCHEMA.RT_MEAT, 28.0, active) * diminish
    elif code == HOVEL:
        room_added = active.building_housing.get(_SCHEMA.BT_HOVEL, HOVEL_HOLDS)
        # Each peasant earns tax/production once housed
        value = room_added * 1.4
    elif code == CHAPEL:
        priests_now = have.get(CHAPEL, 0)
        pct_now = _PHYS.priest_blessed_pct(priests_now, max(16, population), active)
        pct_next = _PHYS.priest_blessed_pct(priests_now + 1, max(16, population), active)
        delta_pop = (
            _PHYS.religion_popularity_weekly(active, pct_next)
            - _PHYS.religion_popularity_weekly(active, pct_now)
        ) / 100.0
        # Value of +1.0 weekly popularity: enables ~2 tax steps + faster arrival ramp
        tax_step_val = max(
            0.35, (active.tax.gold_x100[min(11, active.tax.neutral_level + 2)] / 100.0)
        )
        value = delta_pop * max(20, population) * tax_step_val * 0.75
    elif code == INN:
        inns_now = have.get(INN, 0)
        ale_now = _PHYS.ale_popularity_weekly(active, inns_now, max(16, population)) / 100.0
        ale_next = _PHYS.ale_popularity_weekly(active, inns_now + 1, max(16, population)) / 100.0
        delta_pop = ale_next - ale_now
        ale_upkeep = (
            _PHYS.MONTH_TICKS / (active.ale.flagons_per_barrel * active.ale.ale_rate)
        ) * active.buy_unit_price(_SCHEMA.RT_ALE)
        tax_step_val = max(
            0.35, (active.tax.gold_x100[min(11, active.tax.neutral_level + 2)] / 100.0)
        )
        value = delta_pop * max(20, population) * tax_step_val * 0.75 - ale_upkeep
    elif code == QUARRY:
        # Stone quarry + paired ox tethers: value scales with live stone output & sell/buy price
        stone_dist = 18.0
        oxen_req = _PHYS.quarry_ox_ratio(stone_dist, active, fear_level=0, skirmish=True)
        cut_mo = _PHYS.quarry_stone_output(active, fear_level=0, skirmish=True)
        deliv_mo = _PHYS.quarry_delivered_stone_per_month(
            cut_mo, active, fear_level=0, skirmish=True
        )
        stone_val = max(
            active.sell_unit_price(_SCHEMA.RT_STONE),
            0.70 * active.buy_unit_price(_SCHEMA.RT_STONE),
        )
        ox_cost = oxen_req * _effective_building_cost(
            OX_TETHER, active, stock, has_market, wood_scarcity
        )
        if ox_cost == float("inf"):
            return float("-inf")
        cost += ox_cost
        diminish = 1.0 / (1.0 + 0.18 * have.get(QUARRY, 0))
        value = deliv_mo * stone_val * diminish
    elif code == IRON_MINE:
        # Iron mine (2 workers): honors live `iron_double_pickup` & live iron price!
        iron_val = _PHYS.worker_cycle_prior(_SCHEMA.RT_IRON, 16.0, active) * 2.0
        # Extra self-supply premium when iron workshops (Blacksmith/Armourer) are lucrative
        iron_buy = active.buy_unit_price(_SCHEMA.RT_IRON)
        iron_sell = max(1.0, active.sell_unit_price(_SCHEMA.RT_IRON))
        self_supply_mult = 1.0 + min(0.35, max(0.0, (iron_buy / iron_sell) - 1.0) * 0.25)
        diminish = 1.0 / (1.0 + 0.15 * have.get(IRON_MINE, 0))
        value = iron_val * self_supply_mult * diminish
    elif code == PITCH_RIG:
        pitch_val = _PHYS.worker_cycle_prior(_SCHEMA.RT_PITCH, 18.0, active)
        diminish = 1.0 / (1.0 + 0.22 * have.get(PITCH_RIG, 0))
        value = pitch_val * diminish
    elif code in (FLETCHER, POLETURNER, BLACKSMITH, ARMOURER, TANNER):
        if code == TANNER and have.get(DAIRY_FARM, 0) <= 0:
            return float("-inf")
        ware_map = dict(_WORKSHOP_CHAINS)
        ware = ware_map[code]
        export_val = _PHYS.worker_cycle_prior(ware, 6.0, active)
        # Blend export profit with self-equipping buy-price savings for military workshops
        craft = _PHYS.WORKSHOP_CRAFT_TICKS[ware]
        w_in = _PHYS.WORKSHOP_WOOD_INPUT.get(ware, 0)
        i_in = _PHYS.WORKSHOP_IRON_INPUT.get(ware, 0)
        inputs = w_in + i_in + (1 if ware == _SCHEMA.RT_LEATHERARMOR else 0)
        round_t = (
            craft
            + inputs * (2.0 * 6.0 * _PHYS.WORKSHOP_TILE_TICKS + _PHYS.WORKSHOP_LOAD_TICKS)
            + 2.0 * 6.0 * _PHYS.WORKSHOP_TILE_TICKS
            + _PHYS.WORKSHOP_DEPOSIT_TICKS
        )
        deliv = _PHYS.effective_delivery(active, ware, 0)
        cow_cost = (
            (
                2.5
                * _PHYS.effective_delivery(active, _SCHEMA.RT_CHEESE, 0)
                / max(1, active.leather_per_cow)
            )
            * active.sell_unit_price(_SCHEMA.RT_CHEESE)
            if ware == _SCHEMA.RT_LEATHERARMOR
            else 0.0
        )
        equip_round = (
            deliv * active.buy_unit_price(ware)
            - w_in * active.buy_unit_price(_SCHEMA.RT_WOOD)
            - i_in * active.sell_unit_price(_SCHEMA.RT_IRON)
            - cow_cost
        )
        equip_val = max(0.0, equip_round * _PHYS.MONTH_TICKS / round_t)
        value = 0.55 * export_val + 0.45 * equip_val
        # No-rush bonus favors higher-capex export workshops
        if no_rush_ticks > 0:
            value *= 1.0 + min(0.35, no_rush_ticks / (24.0 * _PHYS.MONTH_TICKS))
    else:
        value = 0.0

    return round(value - lam * cost, 4)


def _normalize_deposits(deposits):
    """Normalize flexible `deposits` input into `{"stone": int, "iron": int, "pitch": int}` slots.

    Accepts `None`, tile-list dicts (`{"stone": [(x, y), ...], "iron": [...], "pitch": [...]}`),
    integer cluster counts (`{"stone": 2, "iron": 3}`), or booleans (`{"stone": True}`).
    """
    out = {"stone": 0, "iron": 0, "pitch": 0}
    if not isinstance(deposits, dict):
        return out
    tile_divisors = {"stone": 24, "iron": 16, "pitch": 12}
    max_slots = {"stone": 3, "iron": 4, "pitch": 2}
    for kind in ("stone", "iron", "pitch"):
        raw = deposits.get(kind)
        if raw is None or raw is False:
            out[kind] = 0
        elif raw is True:
            out[kind] = 1
        elif isinstance(raw, (int, float)):
            out[kind] = max(0, min(max_slots[kind], int(raw)))
        elif isinstance(raw, (list, tuple, set)):
            n_tiles = len(raw)
            if n_tiles <= 0:
                out[kind] = 0
            else:
                est = max(1, (n_tiles + tile_divisors[kind] - 1) // tile_divisors[kind])
                out[kind] = min(max_slots[kind], est)
    return out


def opening_plan(
    rules=None,
    start_gold=2000,
    start_goods=None,
    no_rush_ticks=0,
    *,
    deposits=None,
):
    """Build a complete, deadlock-free opening plan for any `(rules, start_gold, start_goods, no_rush_ticks)`.

    Handles all 4 skirmish gold starts (`0, 2000, 3000, 10000`) across both Vanilla 1.41
    and rebalancer mods (e.g., Ascension) via continuous capital-shadow-price ROI
    `Score(b, lambda(K, t))` with zero hardcoded mod checks:
      - 0k Ascension: zero wood deadlocks (free market + early woodcutters before spending wood,
        liquidates surplus stone only when needed for gold-cost food farms).
      - 2k/3k/10k Ascension: naturally selects Dairy Farm (6 cheese/trip @ 6g), Chapel
        (75g + 10 stone), and Blacksmith/Armourer (0g + stone/iron) by ROI.
      - 10k Vanilla & Ascension: triggers instant Tick-1 popularity=100 ramp (double rations,
        multi-food variety, immediate comfort building, housing surge).
    """
    active = VANILLA if rules is None else rules
    stock = {
        _SCHEMA.RT_WOOD: 100,
        _SCHEMA.RT_STONE: 50,
        _SCHEMA.RT_IRON: 0,
        _SCHEMA.RT_PITCH: 0,
        _SCHEMA.RT_BREAD: 60,
    }
    if start_goods is not None:
        stock = _SCHEMA.normalize_goods(start_goods)
    gold = float(start_gold)
    lam = capital_shadow_price(gold, tick=0, no_rush_ticks=no_rush_ticks)
    keep_housing = active.building_housing.get(_SCHEMA.BT_STONEKEEP, KEEP_HOLDS)
    hovel_housing = active.building_housing.get(_SCHEMA.BT_HOVEL, HOVEL_HOLDS)
    have: dict[str, int] = {}
    steps: list[dict] = []

    hut_wood = active.building_cost(HUT)[0]
    market_cost = active.building_cost(MARKET)

    def can_buy_material(ware, needed, cur_gold):
        if needed <= 0:
            return True, 0.0, 0
        if not have.get(MARKET):
            return False, 0.0, 0
        unit_p = active.buy_unit_price(ware)
        if unit_p <= 0:
            return False, 0.0, 0
        lots = -(-needed // _LOT)
        spent = lots * _LOT * unit_p
        return cur_gold >= spent, spent, lots * _LOT

    def liquidate_for_gold(gold_needed, min_stone_keep=15):
        """Sell surplus stone (and iron if needed) at Market via exact OpenSHC sale batches."""
        nonlocal gold
        if gold >= gold_needed or not have.get(MARKET):
            return
        for ware, min_keep in ((_SCHEMA.RT_STONE, min_stone_keep), (_SCHEMA.RT_IRON, 0)):
            while gold < gold_needed:
                cur = stock.get(ware, 0)
                if cur <= min_keep:
                    break
                qty = _PHYS.sell_batch_amount(cur)
                if qty <= 0 or cur - qty < min_keep:
                    break
                sold_qty, rev = _PHYS.sell_batch_revenue(active, ware, cur)
                if sold_qty <= 0 or rev <= 0:
                    break
                stock[ware] = cur - sold_qty
                gold += rev

    def liquidatable_gold(min_stone_keep=15):
        """Extra gold realizable immediately by selling surplus stone/iron via exact OpenSHC batches."""
        if not have.get(MARKET):
            return 0.0
        extra = 0
        for ware, min_keep in ((_SCHEMA.RT_STONE, min_stone_keep), (_SCHEMA.RT_IRON, 0)):
            sim_stock = stock.get(ware, 0)
            while sim_stock > min_keep:
                qty = _PHYS.sell_batch_amount(sim_stock)
                if qty <= 0 or sim_stock - qty < min_keep:
                    break
                sold_qty, rev = _PHYS.sell_batch_revenue(active, ware, sim_stock)
                if sold_qty <= 0 or rev <= 0:
                    break
                sim_stock -= sold_qty
                extra += rev
        return float(extra)

    def try_place(code, purpose, score=0.0, allow_buy=True, reserve_wood_for_hut=True):
        """Attempt to fund and append `code` to `steps`; guarantees zero wood deadlocks."""
        nonlocal gold
        w, st, ir, pi, g = active.building_cost(code)
        # Never spend our last wood on a non-woodcutter when we have 0 huts and cannot buy wood!
        if reserve_wood_for_hut and code != HUT and have.get(HUT, 0) == 0 and w > 0:
            rem_wood = stock.get(_SCHEMA.RT_WOOD, 0) - w
            wood_buy_lot = active.buy_unit_price(_SCHEMA.RT_WOOD) * _LOT
            can_buy_wood = (
                bool(have.get(MARKET))
                and wood_buy_lot > 0
                and (gold + liquidatable_gold(min_stone_keep=0)) >= g + wood_buy_lot
            )
            if rem_wood < hut_wood and not can_buy_wood:
                return False

        # Compute total cash required: direct gold cost + market purchases for missing materials
        buy_needed = 0.0
        for ware, req in (
            (_SCHEMA.RT_WOOD, w),
            (_SCHEMA.RT_STONE, st),
            (_SCHEMA.RT_IRON, ir),
            (_SCHEMA.RT_PITCH, pi),
        ):
            short = req - stock.get(ware, 0)
            if short > 0:
                if not allow_buy or not have.get(MARKET):
                    return False
                unit_p = active.buy_unit_price(ware)
                if unit_p <= 0:
                    return False
                buy_needed += -(-short // _LOT) * _LOT * unit_p

        total_gold_needed = float(g) + buy_needed
        # On low-gold starts (e.g., 0g with free Market + 50 stone), liquidate surplus stone
        # to cover both direct gold costs and bootstrap material purchases (wood for hut/granary!).
        if total_gold_needed > gold and have.get(MARKET):
            # Survival bootstrap (0 huts or 0 granaries) may sell down to 0 stone if required;
            # otherwise preserve 15 stone for barracks/chapel.
            essential = (code == HUT and have.get(HUT, 0) == 0) or (
                code == GRANARY and have.get(GRANARY, 0) == 0
            )
            liquidate_for_gold(total_gold_needed, min_stone_keep=0 if essential else 15)
        if g > gold:
            return False

        sim_gold = gold - g
        purchases: list[tuple[int, int, float]] = []
        for ware, req in (
            (_SCHEMA.RT_WOOD, w),
            (_SCHEMA.RT_STONE, st),
            (_SCHEMA.RT_IRON, ir),
            (_SCHEMA.RT_PITCH, pi),
        ):
            short = req - stock.get(ware, 0)
            if short > 0:
                if not allow_buy:
                    return False
                ok, spent, bought_qty = can_buy_material(ware, short, sim_gold)
                if not ok:
                    return False
                sim_gold -= spent
                purchases.append((ware, bought_qty, spent))

        # Commit purchases and building cost
        gold = sim_gold
        for ware, bought_qty, _spent in purchases:
            stock[ware] = stock.get(ware, 0) + bought_qty
        for ware, req in (
            (_SCHEMA.RT_WOOD, w),
            (_SCHEMA.RT_STONE, st),
            (_SCHEMA.RT_IRON, ir),
            (_SCHEMA.RT_PITCH, pi),
        ):
            if req > 0:
                stock[ware] = stock.get(ware, 0) - req
        have[code] = have.get(code, 0) + 1
        steps.append(
            {
                "code": code,
                "purpose": purpose,
                "cost": (w, st, ir, pi, g),
                "score": round(score, 4),
            }
        )
        return True

    # Phase 1: Zero-cost Market immediately (Ascension 0w/0g market!), else Granary -> Market,
    # with wood-deadlock protection (place Woodcutter FIRST if wood is tight on 0k start!)
    if sum(market_cost) == 0:
        try_place(MARKET, "selling", score=100.0, allow_buy=False, reserve_wood_for_hut=False)

    # Guarantee sustainable wood immediately when capital is scarce (0k) or wood is tight
    if gold < 500 or stock.get(_SCHEMA.RT_WOOD, 0) < 35:
        for _ in range(3):
            if stock.get(_SCHEMA.RT_WOOD, 0) >= hut_wood + active.building_cost(GRANARY)[0]:
                try_place(HUT, "wood", score=50.0, allow_buy=False, reserve_wood_for_hut=False)
        if have.get(HUT, 0) == 0:
            try_place(
                HUT,
                "wood",
                score=50.0,
                allow_buy=bool(have.get(MARKET)),
                reserve_wood_for_hut=False,
            )

    try_place(GRANARY, "food_store", score=90.0, allow_buy=bool(have.get(MARKET)))
    if not have.get(MARKET):
        try_place(MARKET, "selling", score=85.0, allow_buy=False)
    # If we still have 0 huts (e.g. very tight wood), build at least 1 hut now!
    if have.get(HUT, 0) == 0:
        try_place(HUT, "wood", score=60.0, allow_buy=True, reserve_wood_for_hut=False)

    # Phase 2: Housing + Woodcutter foundation scaled cleanly by capital tier & live rules.
    dep_slots = _normalize_deposits(deposits)
    high_gold_ramp = start_gold >= 8000
    mid_high_start = start_gold >= 3000
    target_hovels = (
        9 if high_gold_ramp else (5 if mid_high_start else (4 if start_gold >= 1500 else 3))
    )
    target_huts = 16 if high_gold_ramp else (10 if start_gold >= 1500 else 6)
    # Keep a safe military/defense war chest (~42% on 10k = 4,200g; 35% on 3k) while
    # productively deploying up to ~55-58% of 10k starting gold into compounding economy/extraction/workshops!
    cash_reserve_floor = (
        max(4000.0, float(start_gold) * 0.42)
        if high_gold_ramp
        else (max(900.0, float(start_gold) * 0.35) if mid_high_start else 0.0)
    )
    low_wood_bootstrap = (
        start_gold < 500
        and bool(have.get(MARKET))
        and stock.get(_SCHEMA.RT_WOOD, 0) < active.building_cost(HOVEL)[0] * target_hovels
        and liquidatable_gold(min_stone_keep=15) > 0.0
    )
    allow_market_buy = start_gold >= 500 or low_wood_bootstrap

    # Build initial hovels for peasant arrival ramp
    for _ in range(target_hovels):
        if not try_place(HOVEL, "room", score=30.0, allow_buy=allow_market_buy):
            break

    # Phase 3: Best direct food chain by continuous capital-shadow-price ROI
    est_pop = keep_housing + have.get(HOVEL, 0) * hovel_housing
    food_ranked = sorted(
        (
            (
                opening_score(
                    code,
                    active,
                    lam,
                    have=have,
                    stock=stock,
                    population=est_pop,
                    has_market=bool(have.get(MARKET)),
                ),
                code,
            )
            for code, _ware in _FOOD_CHAINS
        ),
        reverse=True,
    )
    best_food_code = food_ranked[0][1]
    food_target = (
        12 if high_gold_ramp else (7 if mid_high_start else (6 if start_gold >= 1500 else 3))
    )

    def _place_one_food():
        for sc, code in food_ranked:
            if try_place(code, "food", score=sc, allow_buy=allow_market_buy):
                return True
        return False

    food_built = 0
    if 0 < start_gold < 500 and have.get(HUT, 0) >= 3:
        for _ in range(min(2, food_target)):
            if _place_one_food():
                food_built += 1
            else:
                break

    while have.get(HUT, 0) < target_huts:
        sc = opening_score(
            HUT,
            active,
            lam,
            have=have,
            stock=stock,
            population=est_pop,
            has_market=bool(have.get(MARKET)),
        )
        if not try_place(HUT, "wood", score=sc, allow_buy=allow_market_buy):
            break

    while food_built < food_target:
        if _place_one_food():
            food_built += 1
        else:
            break

    if high_gold_ramp and len(food_ranked) >= 2 and gold > cash_reserve_floor + 300.0:
        sec_food_sc, sec_food_code = food_ranked[1]
        if sec_food_sc > 0.0:
            for _ in range(4):
                if gold <= cash_reserve_floor + 200.0:
                    break
                if try_place(sec_food_code, "food", score=sec_food_sc, allow_buy=allow_market_buy):
                    food_built += 1

    # Phase 3b: Deposit-aware resource extraction (Quarries+Oxen, Iron Mines, Pitch Rigs)
    # when matching map deposits exist and clear positive ROI under live `rules`!
    extraction_candidates: list[tuple[float, str, str, int]] = []
    if dep_slots["stone"] > 0:
        q_sc = opening_score(
            QUARRY,
            active,
            lam,
            have=have,
            stock=stock,
            population=est_pop,
            no_rush_ticks=no_rush_ticks,
            has_market=bool(have.get(MARKET)),
        )
        if q_sc > 0.0:
            q_cap = min(
                dep_slots["stone"],
                2 if high_gold_ramp else (1 if start_gold >= 1500 else (1 if q_sc >= 8.0 else 0)),
            )
            if q_cap > 0:
                extraction_candidates.append((q_sc, QUARRY, "stone", q_cap))
    if dep_slots["iron"] > 0:
        im_sc = opening_score(
            IRON_MINE,
            active,
            lam,
            have=have,
            stock=stock,
            population=est_pop,
            no_rush_ticks=no_rush_ticks,
            has_market=bool(have.get(MARKET)),
        )
        if im_sc > 0.0:
            im_cap = min(
                dep_slots["iron"],
                3
                if high_gold_ramp
                else (2 if mid_high_start else (1 if start_gold >= 1500 else 0)),
            )
            if im_cap > 0:
                extraction_candidates.append((im_sc, IRON_MINE, "iron", im_cap))
    if dep_slots["pitch"] > 0:
        pr_sc = opening_score(
            PITCH_RIG,
            active,
            lam,
            have=have,
            stock=stock,
            population=est_pop,
            no_rush_ticks=no_rush_ticks,
            has_market=bool(have.get(MARKET)),
        )
        if pr_sc > 0.0:
            pr_cap = min(dep_slots["pitch"], 2 if high_gold_ramp else (1 if mid_high_start else 0))
            if pr_cap > 0:
                extraction_candidates.append((pr_sc, PITCH_RIG, "pitch", pr_cap))

    extraction_candidates.sort(reverse=True)
    for ext_sc, ext_code, _dep_kind, ext_cap in extraction_candidates:
        for _ in range(ext_cap):
            if (high_gold_ramp or mid_high_start) and gold <= cash_reserve_floor + 150.0:
                break
            if not try_place(ext_code, "income", score=ext_sc, allow_buy=allow_market_buy):
                break
            if ext_code == QUARRY:
                ox_n = max(1, int(round(_PHYS.quarry_ox_ratio(18.0, active))))
                for _ in range(ox_n):
                    if not try_place(
                        OX_TETHER, "income", score=ext_sc * 0.8, allow_buy=allow_market_buy
                    ):
                        break

    # Phase 4: Comfort building (Chapel vs Inn) selected strictly by ROI Score(b, lambda)
    comfort_candidates = [
        (
            opening_score(
                code,
                active,
                lam,
                have=have,
                stock=stock,
                population=max(32, est_pop),
                no_rush_ticks=no_rush_ticks,
                has_market=bool(have.get(MARKET)),
            ),
            code,
        )
        for code in (CHAPEL, INN)
    ]
    comfort_candidates.sort(reverse=True)
    best_comfort_score, best_comfort_code = comfort_candidates[0]
    if best_comfort_score > 0.0 and (start_gold >= 1500 or best_comfort_score > 8.0):
        comfort_count = 3 if high_gold_ramp else 1
        for _ in range(comfort_count):
            if high_gold_ramp and gold <= cash_reserve_floor + 200.0:
                break
            if not try_place(
                best_comfort_code,
                "popularity",
                score=best_comfort_score,
                allow_buy=allow_market_buy,
            ):
                break
        if high_gold_ramp and len(comfort_candidates) >= 2 and gold > cash_reserve_floor + 400.0:
            sec_c_sc, sec_c_code = comfort_candidates[1]
            if sec_c_sc > 0.0:
                for _ in range(2):
                    if gold <= cash_reserve_floor + 300.0:
                        break
                    if not try_place(
                        sec_c_code, "popularity", score=sec_c_sc, allow_buy=allow_market_buy
                    ):
                        break

    # Phase 5: Recruitment & siege infrastructure (Mercenary Post, plus Barracks/Guild/Stables on 3k/10k)
    if no_rush_ticks < 6 * _PHYS.MONTH_TICKS and (
        gold >= active.building_cost(POST)[4] + 100 or active.building_cost(POST)[4] == 0
    ):
        try_place(POST, "recruiting", score=15.0, allow_buy=allow_market_buy)
    if mid_high_start and gold > cash_reserve_floor + 250.0:
        try_place(BARRACKS, "recruiting", score=14.0, allow_buy=allow_market_buy)
    if high_gold_ramp and gold > cash_reserve_floor + 500.0:
        try_place(ENGINEERS_GUILD, "recruiting", score=12.0, allow_buy=allow_market_buy)
    if high_gold_ramp and gold > cash_reserve_floor + 600.0:
        try_place(STABLES, "recruiting", score=11.0, allow_buy=allow_market_buy)

    # Phase 6: High-ROI export & military weapon workshops scaled by capital tier
    if start_gold >= 1500 or no_rush_ticks > 0:
        eval_stock = dict(stock)
        eval_stock[_SCHEMA.RT_WOOD] = max(eval_stock.get(_SCHEMA.RT_WOOD, 0), 40)
        shop_ranked = sorted(
            (
                (
                    opening_score(
                        code,
                        active,
                        lam,
                        have=have,
                        stock=eval_stock,
                        population=est_pop,
                        no_rush_ticks=no_rush_ticks,
                        has_market=bool(have.get(MARKET)),
                    ),
                    code,
                )
                for code, _ware in _WORKSHOP_CHAINS
            ),
            reverse=True,
        )
        top_shops = [(sc, code) for sc, code in shop_ranked if sc > 2.0]
        if top_shops and (start_gold >= 2000 or no_rush_ticks >= 6 * _PHYS.MONTH_TICKS):
            if try_place(
                ARMOURY, "weapon_store", score=top_shops[0][0], allow_buy=allow_market_buy
            ):
                if high_gold_ramp:
                    shop_pool = top_shops[:4]
                    shop_budget = 22
                    placed_shops = 0

                    def _shop_fits_reserve(s_code: str) -> bool:
                        sw, ss, si, sp, sg = active.building_cost(s_code)
                        est_buy = 0.0
                        for ware_k, req_k in (
                            (_SCHEMA.RT_WOOD, sw),
                            (_SCHEMA.RT_STONE, ss),
                            (_SCHEMA.RT_IRON, si),
                            (_SCHEMA.RT_PITCH, sp),
                        ):
                            miss = max(0, req_k - stock.get(ware_k, 0))
                            if miss > 0:
                                lots = (miss + _LOT - 1) // _LOT
                                est_buy += lots * _LOT * active.buy_unit_price(ware_k)
                        return (gold - sg - est_buy) >= cash_reserve_floor

                    for idx in range(shop_budget):
                        if gold <= cash_reserve_floor:
                            break
                        sc, code = shop_pool[idx % len(shop_pool)]
                        if _shop_fits_reserve(code) and try_place(
                            code, "income", score=sc, allow_buy=allow_market_buy
                        ):
                            placed_shops += 1
                        else:
                            for alt_sc, alt_code in top_shops:
                                if gold <= cash_reserve_floor:
                                    break
                                if _shop_fits_reserve(alt_code) and try_place(
                                    alt_code, "income", score=alt_sc, allow_buy=allow_market_buy
                                ):
                                    placed_shops += 1
                                    break
                            else:
                                break
                elif mid_high_start:
                    shop_pool = top_shops[:3]
                    for idx in range(3):
                        if gold <= cash_reserve_floor:
                            break
                        sc, code = shop_pool[idx % len(shop_pool)]
                        try_place(code, "income", score=sc, allow_buy=allow_market_buy)
                else:
                    for sc, code in top_shops[:2]:
                        try_place(code, "income", score=sc, allow_buy=allow_market_buy)

    # Phase 7: Verify wood-deadlock invariant (must have >=1 woodcutter OR enough wood/gold to build one!)
    wood_buy_lot = active.buy_unit_price(_SCHEMA.RT_WOOD) * _LOT
    wood_deadlock = (
        have.get(HUT, 0) == 0
        and stock.get(_SCHEMA.RT_WOOD, 0) < hut_wood
        and not (have.get(MARKET) and wood_buy_lot > 0 and gold >= wood_buy_lot)
    )

    target_rations = 4 if high_gold_ramp else (3 if start_gold >= 3000 else 2)
    target_popularity = 100 if high_gold_ramp else active.top_arrivals_popularity()
    buy_variety_foods = high_gold_ramp or (
        start_gold >= 3000 and max(active.food.variety_pop, default=0) >= 100
    )
    gold_deployed = round(max(0.0, float(start_gold) - gold), 2)
    capital_utilization = round(gold_deployed / float(start_gold), 4) if start_gold > 0 else 0.0

    return {
        "lambda": lam,
        "steps": steps,
        "buildings": [step["code"] for step in steps],
        "counts": dict(have),
        "best_food": best_food_code,
        "best_comfort": best_comfort_code if best_comfort_score > 0.0 else None,
        "target_rations": target_rations,
        "target_popularity": target_popularity,
        "buy_variety_foods": buy_variety_foods,
        "wood_deadlock": wood_deadlock,
        "final_wood": stock.get(_SCHEMA.RT_WOOD, 0),
        "final_stone": stock.get(_SCHEMA.RT_STONE, 0),
        "final_gold": round(gold, 2),
        "gold_deployed": gold_deployed,
        "capital_utilization": capital_utilization,
        "barracks_planned": have.get(BARRACKS, 0),
        "workshops_planned": sum(have.get(c, 0) for c, _ in _WORKSHOP_CHAINS),
        "extraction_planned": {
            "quarries": have.get(QUARRY, 0),
            "ox_tethers": have.get(OX_TETHER, 0),
            "iron_mines": have.get(IRON_MINE, 0),
            "pitch_rigs": have.get(PITCH_RIG, 0),
        },
        "deposits_available": dep_slots,
        "housing": keep_housing + have.get(HOVEL, 0) * hovel_housing,
        "peasant_ramp_ready": (
            not wood_deadlock
            and have.get(GRANARY, 0) >= 1
            and food_built >= 1
            and (keep_housing + have.get(HOVEL, 0) * hovel_housing) >= 26
        ),
    }


plan_opening = opening_plan
