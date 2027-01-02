"""Wave 10 Stage-2 comprehensive integration tests for Lane C:
- Opus #1: `shop_gold`, `shop_pieces`, zero Vanilla `army.PRICE` leaks across Vanilla 1.41 & Ascension 1.2.0
- Opus #3 + #7 + Astra P1.1: `hands.logs()`, single-read `tree_logs()`, demand-tiered `wood_gold()`,
  marginal `_live_eco_payback_months()`, `forest.Forest` + `hut_doors()`, Astra safe 1/month `relocate_hut()`,
  12-month `DELIVERED_RECENT`, bounded caches, directed multi-source BFS, position-keyed `lay_out()`,
  preserved `brews`/`ale_source`
- Opus #4 + Astra P1.2: Per-look `ResourceLedger` (shared `defense_coverage` `max()`, consistent `lord_guard`,
  summed independent stone claims, no standing-defense double-subtraction, all 5 pack priority orders,
  idempotent spend/settle/cancel & epoch reset)
- Opus #5 + Astra P0.2: All dead Mind intents wired (`economy_intent`, `supply_mode`, `recruit_reserve_met`,
  all 6 `castle_intent` actions + `quartermaster` `enclose_castle`, `squad_fronts >= 2` multi-front split)
- Opus #6 + #8 + #10 + #11: Early small ring across all 5 packs & Ascension 0k bootstrap gate,
  `takings.TakingsBook` verified-death-only + `--frozen` strict neutrality, `weigh_peasant_allocation()`,
  `sync_storm=True` for stealth strikes, Sovereign L0-fair worker-hunting harass.
"""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from ai import corpus, facts, run
from ai.brain import army, economy, growth, mason, roads, siege, strike, works
from ai.hands import hands
from ai.mind.decision import DecisionContext, EngineBridgeConfig, MindEngine
from ai.mind.profile import load_all_personalities, validate_pack
from ai.observe.seat_view import build_seat_view

_PACKS_CACHE = None


def get_builtin_pack(pack_id: str, *, fairness_profile: str | None = None):
    global _PACKS_CACHE
    if _PACKS_CACHE is None:
        _PACKS_CACHE = load_all_personalities()
    pack = _PACKS_CACHE[pack_id]
    if fairness_profile is not None and pack.fairness_profile != fairness_profile:
        raw = pack.to_dict()
        raw["fairness_profile"] = fairness_profile
        pack = validate_pack(raw)
    return pack


ASCENSION_CONFIG_PATH = corpus.CANONICAL_ASCENSION_PRESET_PATH


def _ascension_rules():
    if ASCENSION_CONFIG_PATH.exists():
        return corpus.from_rebalancer_file(str(ASCENSION_CONFIG_PATH))
    return corpus.from_rebalancer_json(
        {
            "buildings": {
                "Woodcutter hut": {"cost": [5, 0, 0, 0, 0]},
                "Blacksmith": {"cost": [20, 6, 2, 0, 0]},
                "Mercenary post": {"cost": [0, 0, 0, 0, 50]},
                "Marketplace": {"cost": [0, 0, 0, 0, 0]},
                "Dairy farm": {"cost": [7, 0, 0, 0, 15]},
            },
            "resources": {
                "Wood": {"buy": 15},
                "Stone": {"buy": 70, "sell": 35, "skirmishBonus": False},
                "Iron": {"buy": 270, "sell": 135, "baseDelivery": 2, "skirmishBonus": False},
                "Cheese": {"buy": 55, "sell": 30, "baseDelivery": 4},
                "Sword": {"buy": 350, "sell": 155},
                "Leather": {"buy": 160, "baseDelivery": 2},
            },
            "units": {
                "Arabian slave": {"goldCost": 12},
                "Arabian swordsman": {"goldCost": 140},
                "Arabian assassin": {"goldCost": 70},
                "Arabian horse archer": {"goldCost": 75},
            },
        },
        base=corpus.VANILLA,
        name="synthetic_ascension_120",
        strict=True,
    )


class _DummyHands:
    def __init__(self):
        self.calls: list[tuple] = []
        self.torn_down: list[int] = []
        self.bought: list[tuple[int, int]] = []
        self.sold: list[int] = []
        self.levels: list[tuple[str, int]] = []
        self.built: list[tuple[int, tuple[int, int]]] = []
        self.marked: list[list] = []
        self.walled: list[tuple] = []
        self.recruited: list[tuple[int, int]] = []

    def __getattr__(self, name):
        def _fn(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return True

        return _fn

    def tear_down(self, number):
        self.torn_down.append(number)
        self.calls.append(("tear_down", (number,), {}))
        return True

    def buy(self, ware, lots):
        self.bought.append((ware, lots))
        self.calls.append(("buy", (ware, lots), {}))
        return lots

    def sell(self, ware):
        self.sold.append(ware)
        self.calls.append(("sell", (ware,), {}))
        return True

    def set_level(self, command, level):
        self.levels.append((command, level))
        self.calls.append(("set_level", (command, level), {}))
        return True

    def build(self, btype, tile):
        self.built.append((btype, tuple(tile)))
        self.calls.append(("build", (btype, tile), {}))
        return True

    def mark_moat(self, strokes):
        self.marked.append(list(strokes))
        self.calls.append(("mark_moat", (strokes,), {}))
        return True

    def wall(self, start, end, length):
        self.walled.append((tuple(start), tuple(end), length))
        self.calls.append(("wall", (start, end, length), {}))
        return True

    def recruit(self, kind, number):
        self.recruited.append((kind, number))
        self.calls.append(("recruit", (kind, number), {}))
        return number

    @staticmethod
    def square(middle, reach):
        x, y = middle
        return {"x0": x - reach, "y0": y - reach, "x1": x + reach, "y1": y + reach}


def _build_table():
    table = {}
    for bid, code in corpus.schema.BUILDING_CODE_BY_ID.items():
        table[code] = {"mapper": bid, "b": 4, "laufzeit": bid, "name": code}
    for code, side in (
        ("BT_WOODCUTTERSHUT", 3),
        ("BT_GRANARY", 4),
        ("BT_APPLEFARM", 10),
        ("BT_DAIRYFARM", 10),
        ("BT_HOVEL", 4),
        ("BT_MERCENARYPOST", 5),
        ("BT_MARKETPLACE", 5),
        ("BT_STOCKPILE", 5),
        ("BT_BARRACKS", 5),
        ("BT_ARMORY", 4),
    ):
        if code in table:
            table[code]["b"] = side
    table["fallgrube"] = {"mapper": 67, "b": 1, "laufzeit": 67, "name": "fallgrube"}
    return table


def _make_player(
    *,
    slot: int = 2,
    rules=None,
    pack_id: str | None = None,
    fairness_profile: str = "fair_human_strict",
    frozen: bool = False,
):
    rules = rules or corpus.VANILLA
    dh = _DummyHands()
    pack = get_builtin_pack(pack_id, fairness_profile=fairness_profile) if pack_id else None
    cfg = EngineBridgeConfig(fairness_profile=fairness_profile)
    p = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        lambda _msg: None,
        slot=slot,
        rules=rules,
        probe_rules=False,
        engine_config=cfg,
        frozen=frozen,
    )
    p.fairness_profile = fairness_profile
    p.slot = slot
    p.hands = dh
    p.sat = True
    p.home = (100, 100)
    p.piles = [(104, 100)]
    p.stores = [(96, 100)]
    p.wood_at = [(104, 100)]
    p.prices = {w: float(rules.sell_unit_price(w)) for w in range(1, 25)}
    p.buying = {w: float(rules.buy_unit_price(w)) for w in range(1, 25)}
    p.types.update(corpus.schema.BUILDING_ID_BY_CODE)
    for code, bid in p.types.items():
        if bid in rules.building_costs:
            w, st, ir, pi, g = rules.building_cost(bid)
            p.cost[code] = w
            p.price[code] = {"wood": w, "stone": st, "iron": ir, "pitch": pi, "gold": g}
    p.settled = True
    p.opening = []
    p.corners = {}
    if pack is not None:
        p._bind_mind_pack(pack, slot=slot)
    return p, dh


def _mind_bundle(
    *,
    eco_action: str = "expand_economy",
    eco_params: dict | None = None,
    mil_action: str = "buildup",
    mil_params: dict | None = None,
    castle_action: str = "build_granary_ring",
    castle_params: dict | None = None,
    fairness_profile: str = "fair_human_strict",
):
    return SimpleNamespace(
        fairness_profile=fairness_profile,
        economy_intent=SimpleNamespace(action=eco_action, params=dict(eco_params or {})),
        military_intent=SimpleNamespace(
            action=mil_action,
            params=dict(mil_params or {"recruit_reserve_met": True}),
        ),
        castle_intent=SimpleNamespace(
            action=castle_action,
            params=dict(castle_params or {"enclose_allowed": True}),
        ),
    )


def _base_picture(p: run.Player, **overrides):
    pic = {
        "tick": 1200,
        "blind": False,
        "home": p.home,
        "gold": 2000,
        "stone": 100,
        "wood": 100,
        "food": 80,
        "population": 24,
        "rations": economy.NORMAL,
        "tax_level": p.rules.tax.neutral_level,
        "popularity": 75.0,
        "weekly_change_without_tax": 2.0,
        "busy_peasants": 0,
        "waiting_peasants": 8,
        "goods": {w: 0 for w in range(1, 25)},
        "buildings": {
            economy.MARKET_TYPE: 1,
            army.POST_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 4,
            p.types[works.DAIRY_FARM]: 2,
        },
        "units": {},
        "kinds": {},
        "positions": {},
        "hostile": {},
        "hostile_kinds": {},
        "enemy_workers": {},
        "enemies": [1],
        "allies": [],
        "keeps": {p.slot: p.home, 1: (180, 180)},
        "lord_tiles": {p.slot: p.home, 1: (180, 180)},
        "lords_health": {p.slot: 10000, 1: 10000},
        "threats": {},
        "approaching": {},
        "defence_kinds": {},
        "field_kinds": {},
        "fortress_gates": [],
        "fortress_towers": [],
        "siege_engines": [],
        "houses": 3,
        "claimed": {},
        "army": {"melee": [], "ranged": [], "total": [], "raiders": []},
        "means": {"idle": 8, "income": 0.0, "fire": 8},
        "fear_level": 0,
    }
    pic["goods"][works.WOOD] = pic["wood"]
    pic["goods"][works.STONE] = pic["stone"]
    pic.update(overrides)
    return pic


# ===========================================================================
# GROUP 1: Opus #1 — shop_gold, shop_pieces & zero Vanilla army.PRICE leaks
# ===========================================================================


def test_opus1_shop_gold_live_iron_and_rules_vanilla_and_ascension():
    asc = _ascension_rules()
    p_asc, _ = _make_player(rules=asc)
    p_van, _ = _make_player(rules=corpus.VANILLA)

    place = (106, 100)
    plan_ways = {place: (4, 6)}
    p_asc.shop_plan = SimpleNamespace(ways=plan_ways)
    p_van.shop_plan = SimpleNamespace(ways=plan_ways)

    # Ascension swords: live iron opportunity cost drops swords (~11.1) BELOW cheese (~18-21)
    asc_swords = p_asc.shop_gold(works.SWORDS, place)
    asc_swords_no_iron = works.by_place(
        works.SWORDS,
        (4, 6),
        p_asc.prices[works.SWORDS],
        p_asc.wood_price(),
        economy.MONTH_TICKS,
        iron=0,
        rules=asc,
    )
    assert asc_swords < asc_swords_no_iron - 10.0
    assert 6.0 <= asc_swords <= 15.0

    # Ascension leather: effective_delivery=2 doubles leather yield vs Vanilla delivery=1!
    asc_leather = p_asc.shop_gold(works.LEATHER, place)
    van_leather_with_asc_price = works.by_place(
        works.LEATHER,
        (4, 6),
        p_asc.prices[works.LEATHER],
        p_asc.wood_price(),
        economy.MONTH_TICKS,
        rules=corpus.VANILLA,
    )
    assert asc_leather == pytest.approx(2.0 * van_leather_with_asc_price, rel=1e-6)
    assert asc_leather > asc_swords

    # Vanilla maces: live iron opportunity cost drops maces from ~27.1 -> ~13.2
    van_maces = p_van.shop_gold(works.MACES, place)
    van_maces_no_iron = works.by_place(
        works.MACES,
        (4, 6),
        p_van.prices[works.MACES],
        p_van.wood_price(),
        economy.MONTH_TICKS,
        iron=0,
        rules=corpus.VANILLA,
    )
    assert van_maces < van_maces_no_iron - 10.0
    assert 10.0 <= van_maces <= 16.0

    # When buying iron, _iron_price() switches to market buy price -> swords drop even further!
    p_asc.bought[works.IRON] = 5
    asc_swords_bought_iron = p_asc.shop_gold(works.SWORDS, place)
    assert p_asc._iron_price() == pytest.approx(p_asc.buying[works.IRON])
    assert asc_swords_bought_iron < asc_swords


def test_opus1_shop_pieces_uses_live_rules_effective_delivery():
    asc = _ascension_rules()
    p_asc, _ = _make_player(rules=asc)
    p_van, _ = _make_player(rules=corpus.VANILLA)

    at = (106, 100)
    for pl in (p_asc, p_van):
        pl.corners = {pl.types[works.TANNER]: [at]}
        pl.shop_ways = {at: (5, 5)}
        pl.shop_since = {at: 0}

    pieces_asc = p_asc.shop_pieces(works.TANNER, since=4000)
    pieces_van = p_van.shop_pieces(works.TANNER, since=4000)
    expected_ratio = corpus.effective_delivery(asc, works.LEATHER, 0) / corpus.effective_delivery(
        corpus.VANILLA, works.LEATHER, 0
    )
    assert pieces_asc > 0.0 and pieces_van > 0.0
    assert pieces_asc == pytest.approx(pieces_van * expected_ratio, rel=1e-6)


def test_opus1_zero_vanilla_army_price_leaks():
    # Custom non-vanilla ruleset with sharply distinct unit gold costs
    custom_rules = dataclasses.replace(
        corpus.VANILLA,
        name="custom_prices_test",
        unit_gold_cost={
            **corpus.VANILLA.unit_gold_cost,
            army.ARAB_SWORDSMAN: 155,
            army.ASSASSIN: 135,
            army.SLAVE: 25,
            facts.HORSE_ARCHER: 125,
        },
    )

    p, _ = _make_player(rules=custom_rules)
    assert p._unit_gold_price(army.ARAB_SWORDSMAN) == 155
    assert p._unit_gold_price(army.ASSASSIN) == 135
    assert p._unit_gold_price(army.SLAVE) == 25
    assert p._unit_gold_price(facts.HORSE_ARCHER) == 125

    # price_of_men uses live rules prices (NOT army.PRICE[ARAB_SWORDSMAN]=80)
    p.open_needs = [
        {"purpose": "defence", "unit_type": army.ARAB_SWORDSMAN, "missing": 3},
        {"purpose": "lord_guard", "unit_type": army.ASSASSIN, "missing": 2},
    ]
    assert p.price_of_men("defence") == 3 * 155
    assert p.price_of_men("lord_guard") == 2 * 135

    # stake() uses live unit prices
    pic = _base_picture(
        p,
        gold=500,
        kinds={10: army.ARAB_SWORDSMAN, 11: army.ASSASSIN},
    )
    assert p.stake(pic, seen=None) == 500 + 155 + 135

    # threat() uses live Arab Swordsman & Assassin prices (not Vanilla 80/60)
    p_van, _ = _make_player(rules=corpus.VANILLA)
    pic_threat = _base_picture(
        p,
        enemies=[1],
        approaching={1: 8},
        field_kinds={1: {army.ARAB_SWORDSMAN: 8}},
        defence_kinds={1: {army.ARAB_SWORDSMAN: 8}},
        hostile={99: (115, 100)},
        hostile_kinds={99: army.ASSASSIN},
        enemy_assassins={1: 4},
    )
    p.open_needs = [{"purpose": "lord_guard", "unit_type": army.ASSASSIN, "missing": 2}]
    p_van.open_needs = [{"purpose": "lord_guard", "unit_type": army.ASSASSIN, "missing": 2}]
    t_custom = p.threat(pic_threat)
    t_van = p_van.threat(pic_threat)
    assert t_custom.climbers > t_van.climbers
    assert t_custom.walkers > t_van.walkers

    # buy_stone() respects live rules Assassin price when comparing strike ROI vs ring stone ROI
    p_bs, dh_bs = _make_player(rules=custom_rules)
    p_bs.open_needs = [
        {"purpose": "lord_guard", "unit_type": army.ASSASSIN, "missing": 2},  # 2 * 135 = 270
        {"purpose": "strike", "unit_type": army.ASSASSIN, "missing": 2},  # 2 * 135 = 270
    ]
    p_bs.council.strikes.planned = (
        1,
        None,
        SimpleNamespace(men=2, more=SimpleNamespace(gold=600.0, men=2)),
    )
    p_bs.slots = None
    work_st = SimpleNamespace(lack={mason.STONE: 10}, gain=10.0)
    pic_bs = _base_picture(p_bs, gold=600, stone=0, blind=True)
    # 600 - 150(reserve) - 270(lord_guard) - 270(strike) < 0 -> buys NO stone!
    p_bs.buy_stone(1200, pic_bs, work_st)
    assert dh_bs.bought == []

    # Mason is instantiated with live rules (non-None on non-vanilla)
    assert p.mason.rules is custom_rules
    assert p_van.mason.rules is None


# ===========================================================================
# GROUP 2: Opus #3 + #7 + Astra P1.1 — Wood, Payback, Forest, Relocate, Caches
# ===========================================================================


def test_opus3_hands_logs_and_match_cache_single_read():
    fs = hands.FELLABLE_STATE
    go = hands.GROWN_OUT
    ok = hands.ORCHARD_KIND
    non_orchard = 1 if ok != 1 else 2
    text = (
        "x y zustand stufe rest art\n"
        f"10 20 {fs} {go - 2} 8 {non_orchard}\n"  # fellable non-orchard tree -> INCLUDED
        f"12 22 {fs} {go - 1} 6 {non_orchard}\n"  # fellable non-orchard tree -> INCLUDED
        f"14 24 {fs} {go - 2} 8 {ok}\n"  # orchard -> EXCLUDED
        f"16 26 {fs - 1} {go - 2} 8 {non_orchard}\n"  # state != FELLABLE_STATE -> EXCLUDED
        f"18 28 {fs} {go} 8 {non_orchard}\n"  # stage >= GROWN_OUT -> EXCLUDED
        f"20 30 {fs} {go - 2} 0 {non_orchard}\n"  # rest == 0 -> EXCLUDED
    )
    parsed = hands.logs(text)
    assert parsed == {(10, 20): 8, (12, 22): 6}
    assert hands.trees(text) == [(10, 20), (12, 22)]

    reads = []

    def _read(name):
        reads.append(name)
        return text

    p, _ = _make_player()
    p.read_file = _read
    p.hands.tree_logs = lambda rf: hands.logs(rf("baeume.txt"))
    mc = run.MatchCache()
    p.cache = mc
    r1 = mc.tree_logs(p.hands, _read, tick=500)
    r2 = mc.tree_logs(p.hands, _read, tick=500)
    assert r1 == [((10, 20), 8), ((12, 22), 6)]
    assert r2 == r1
    assert reads == ["baeume.txt"]


def test_opus3_demand_tiered_wood_gold_and_non_pinned_marginal_payback():
    asc = _ascension_rules()
    for ruleset in (corpus.VANILLA, asc):
        p, _ = _make_player(rules=ruleset, pack_id="eco_boomer")
        p.wood_used = [30.0, 30.0, 30.0]
        p.wood_most = 30
        buy_w = p.buying[works.WOOD]
        sell_w = p.prices[works.WOOD]
        assert buy_w > sell_w

        # Deficit of 20 wood -> first 20 valued at buy price, remaining 10 at sell price!
        val_mixed = p.wood_gold(30.0, already_coming=10.0)
        assert val_mixed == pytest.approx(20.0 * buy_w + 10.0 * sell_w)

        # Fully saturated -> ALL marginal wood valued strictly at sell price!
        val_sat = p.wood_gold(30.0, already_coming=40.0)
        assert val_sat == pytest.approx(30.0 * sell_w)
        assert val_sat < val_mixed

        # Marginal payback is NOT pinned at ~1.9m from saturated cheap dairy/apple farms!
        pic_sat = _base_picture(
            p,
            population=16,
            wood=150,
            buildings={
                economy.MARKET_TYPE: 1,
                army.POST_TYPE: 1,
                p.types[growth.GRANARY]: 1,
                p.types[growth.HUT]: 8,
                p.types[works.DAIRY_FARM]: 6,
                p.types[growth.APPLE_FARM]: 4,
            },
        )
        p.known = {works.CHEESE: 30.0, works.FRUIT: 28.0, works.WOOD: 18.0}
        p.sums = {
            works.BOWS: [8.0],
            works.SPEARS: [7.0],
            works.SWORDS: [6.0],
            works.MACES: [6.0],
            works.LEATHER: [8.0],
            works.IRON_ARMOR: [5.0],
            works.WOOD: [4.0],
            works.CHEESE: [30.0],
            works.FRUIT: [28.0],
        }
        p.wood_used = [10.0, 10.0, 10.0]
        p.wood_most = 10
        pb = p._live_eco_payback_months(pic_sat)
        # If min(paybacks) over saturated farms were used, pb would be ~0.7-1.9m.
        # Real marginal workplace payback must be materially higher (> 6 months)!
        assert pb > 6.0


def test_opus3_forest_hut_place_and_astra_safe_hut_relocation():
    p, dh = _make_player(rules=_ascension_rules())
    p.home = (100, 100)
    p.piles = [(100, 100)]
    p.stores = [(70, 70)]  # Keep granary outside FARM_ZONE of the (106,100) timber cluster
    p.reach = 60
    # Dense fresh cluster near (106, 100) vs sparse distant tree at (145, 100)
    p.tree_logs = [
        ((106, 100), 16),
        ((107, 100), 16),
        ((106, 101), 16),
        ((145, 100), 4),
    ]
    p.huts = [(144, 100)]
    p.hut_doors_map = {(144, 100): (145, 103)}

    chosen_tree = p.hut_place(force_forest=True)
    assert chosen_tree in {(106, 100), (107, 100), (106, 101)}

    # Test Astra safe 1/month hut relocation contract:
    # Two standing huts: one productive at (105, 100), one completely stranded at (60, 100) far from all trees
    p.hut_numbers = {(105, 100): 501, (60, 100): 502}
    p.huts = [(105, 100), (60, 100)]
    p.hut_doors_map = {(105, 100): (106, 103), (60, 100): (61, 103)}
    p.tree_logs = [
        ((106, 100), 20),
        ((107, 100), 20),
        ((108, 100), 20),
        ((109, 100), 20),
        ((110, 100), 20),
    ]
    p.wood_used = [60.0, 60.0, 60.0]
    p.wood_most = 60
    view = {"tick": economy.MONTH_TICKS * 2}
    pic = _base_picture(p, tick=view["tick"], wood=40, gold=500)
    seen = {"buildings": [], "units": []}

    # 1. Blocked before month 1
    assert p.relocate_hut({"tick": 400}, _base_picture(p, tick=400, wood=40), seen) is False
    # 2. Blocked when wood < 2 * hut_wood
    assert p.relocate_hut(view, _base_picture(p, tick=view["tick"], wood=3), seen) is False
    # 3. Blocked when only 1 hut stands (last productive hut protected!)
    saved_nums = dict(p.hut_numbers)
    p.hut_numbers = {(60, 100): 502}
    assert p.relocate_hut(view, pic, seen) is False
    p.hut_numbers = saved_nums
    # 4. Blocked when foe_near is True
    p.foe_near = lambda _v, _p, _s, _at: True
    assert p.relocate_hut(view, pic, seen) is False
    # 5. Succeeds cleanly when safe, profitable, and stranded; does NOT mutate huts_gone before observation!
    p.foe_near = lambda _v, _p, _s, _at: False
    assert p.huts_gone == 0
    assert p.relocate_hut(view, pic, seen) is True
    assert dh.torn_down == [502]
    assert p._relocating_hut == ((60, 100), 502, view["tick"])
    assert p.huts_gone == 0  # MUST NOT increment before observed demolition!
    # 6. Rate-limited to at most 1 relocation per economic month
    p._relocating_hut = None
    assert p.relocate_hut(view, pic, seen) is False

    # 7. Confirmed disappearance in castle_seen increments huts_gone by 1!
    p._relocating_hut = ((60, 100), 502, view["tick"])
    p.castle_seen(
        {
            "columns": ["number", "owner", "type", "x", "y", "ex", "ey"],
            "rows": [[501, p.slot, p.types[growth.HUT], 105, 100, 106, 103]],
        },
        pic,
    )
    assert p.huts_gone == 1
    assert p._relocating_hut is None


def test_opus7_12_month_delivered_bounded_caches_directed_bfs_and_position_keyed_layout():
    assert run.RECENT == 3
    assert run.DELIVERED_RECENT == 12
    # Upstream regression guard: NEVER strip brews/ale_source or add BREAD/ALE to works.BOUGHT
    assert not hasattr(works, "BOUGHT") or (
        works.BREAD not in works.BOUGHT and works.ALE not in works.BOUGHT
    )
    assert hasattr(economy, "brews")
    assert hasattr(run.Player, "ale_source")

    p, _ = _make_player()
    # 12-month realization window for delivered() AND bounded history over 20 simulated months
    p.shop_months[works.BOWS] = [(0, 10.0)] * 4 + [(10, 10.0)] * 12
    assert p.delivered(works.BOWS) == pytest.approx(1.0)
    p.shop_months[works.BOWS] = [(5, 10.0)] * 12
    assert p.delivered(works.BOWS) == pytest.approx(0.5)
    p.corners = {p.types[works.FLETCHER]: [(106, 100)]}
    p.shop_ways = {(106, 100): (4, 4)}
    p.shop_since = {(106, 100): 0}
    p.frozen = True
    for m_idx in range(1, 21):
        t = m_idx * economy.MONTH_TICKS
        p.staff = {works.WOOD: 2, works.BOWS: 1}
        p.made = {works.WOOD: 16, works.BOWS: 4}
        p.month_goods = {works.WOOD: 0, works.BOWS: 0}
        v = {
            "tick": t,
            "map": "bounded_test",
            "players": [
                {
                    "slot": p.slot,
                    "population": 24,
                    "housing": 32,
                    "food": 80,
                    "gold": 1000,
                    "popularity": 7500,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": [0] * 24,
                }
            ],
            "buildings": {},
            "units": {},
        }
        p.close_month(
            v,
            _base_picture(p, tick=t),
            {works.WOOD: 2, works.BOWS: 1},
            {},
        )
    assert len(p.sums.get(works.WOOD, ())) <= run.DELIVERED_RECENT
    assert len(p.shop_months.get(works.BOWS, ())) <= run.DELIVERED_RECENT

    # Directed multi-source BFS in _local_areas_from_roads: one-way edge A -> B MUST NOT reach A from B!
    links = bytearray(roads.ways.CELLS)
    a_tile = (200, 200)
    b_tile = (201, 200)  # East of A: bit index 2 in CLOCKWISE (E = (1, 0) -> bit 1<<2 = 4)
    c_tile = (202, 200)
    east_bit = next(1 << i for i, (dx, dy) in enumerate(roads.ways.STEPS) if (dx, dy) == (1, 0))
    links[roads.ways.cell(a_tile)] = east_bit
    links[roads.ways.cell(b_tile)] = east_bit
    # Notice C has NO reverse edge back to B or A!
    fake_map = SimpleNamespace(link=links, _rev=1)
    p.roads = SimpleNamespace(lay=lambda: fake_map, rev=1, map=fake_map)

    p.wood_at = [a_tile]
    area_from_a, walked_from_a = p._local_areas_from_roads(a_tile, 3)
    assert a_tile in walked_from_a and b_tile in walked_from_a and c_tile in walked_from_a
    assert area_from_a[c_tile] == 1

    # From C (no outgoing edges), directed reachability MUST NOT reach B or A!
    p.wood_at = [b_tile]
    _area_from_b, walked_from_b = p._local_areas_from_roads(a_tile, 3)
    assert b_tile in walked_from_b and c_tile in walked_from_b
    assert a_tile not in walked_from_b

    # Cache hit on same (map_rev, seeds)
    assert len(p._road_reach_cache) == 2

    # lay_out() key uses actual workshop positions, NOT mere count!
    p.piles = [(104, 100)]
    p.wood_at = [(104, 100)]
    p.deposits = {"stone": [], "iron": []}
    p.shop_plan = SimpleNamespace(
        ways={(110, 100): (5, 5), (114, 100): (6, 6)} | {(110 + i, 104): (7, 7) for i in range(25)},
        blocks=(),
    )
    p.corners = {p.types[works.POLETURNER]: [(108, 100)]}
    calls = []
    p.hands.free_ground = lambda *_a, **_k: (calls.append(1), ((100, 100), [[1]]))[-1]
    p.hands.areas = lambda *_a, **_k: ((100, 100), [[1]])
    p.next_pile = lambda: None
    p.roads = SimpleNamespace(lay=lambda: None, rev=1, map=None)
    pic = _base_picture(p, tick=1600)
    # Seed initial signature at position (108, 100)
    p._shop_laid_tick = 1600
    p._shop_laid_sig = (
        ((108, 100),),
        (),
        ((104, 100),),
        (1, 0),
    )
    p.shop_month = 1
    # Same count (1 workshop), SAME position -> cache hits, NO free_ground query!
    p.lay_out({"tick": 1600}, pic)
    assert len(calls) == 0
    # Same count (1 workshop), DIFFERENT position (109, 100) -> cache MISSES, recomputes!
    p.corners = {p.types[works.POLETURNER]: [(109, 100)]}
    p.shop_month = 1
    p.lay_out({"tick": 2400}, _base_picture(p, tick=2400))
    assert len(calls) == 1


# ===========================================================================
# GROUP 3: Opus #4 + Astra P1.2 — Unified Per-Look ResourceLedger
# ===========================================================================


def test_opus4_resource_ledger_shared_defense_lord_guard_summed_stone_and_no_double_sub():
    p, dh = _make_player(rules=_ascension_rules(), pack_id="siege_fortress")
    p.chest_seen = 400
    p.mind_decision = _mind_bundle(
        eco_action="expand_economy",
        eco_params={"payback_approved": False},
        mil_action="defend_home",
    )
    p.open_needs = [
        {"purpose": "defence", "unit_type": army.ARAB_SWORDSMAN, "missing": 3},  # 3 * 110 = 330
        {"purpose": "lord_guard", "unit_type": army.ASSASSIN, "missing": 2},  # 2 * 95 = 190
        {"purpose": "keep_guard", "unit_type": army.ARAB_ARCHER, "missing": 2},
        {"purpose": "raid", "unit_type": army.SLAVE, "missing": 5},
    ]
    pic = _base_picture(p, gold=2500, stone=120, wood=80, blind=True)
    snap = p._refresh_resource_ledger(pic, tick=1200)

    # Shared defense_coverage takes max(chest_seen=400, def_men=330, mind_chest), NEVER sum!
    mind_chest = int(round(p.mind_pack.military.defence_chest_coverage * max(150.0, 400.0)))
    expected_def = max(400.0, float(p.price_of_men("defence")), float(mind_chest))
    expected_independent = (
        army.GOLD_RESERVE
        + p.price_of_men("lord_guard")
        + p.price_of_men("keep_guard")
        + p.price_of_men("raid")
    )
    assert snap.reserved["gold"] == pytest.approx(expected_def + expected_independent)

    # `lord_guard` is consistently reserved in gold_to_spare() AND means()!
    spare_with_lg = p.gold_to_spare(pic, men=True, chest=True)
    p.open_needs = [n for n in p.open_needs if n["purpose"] != "lord_guard"]
    spare_without_lg = p.gold_to_spare(pic, men=True, chest=True)
    assert spare_without_lg - spare_with_lg == pytest.approx(2 * p._unit_gold_price(army.ASSASSIN))

    # Stone claims in trade() SUM cleanly across granary + ring + siege_reload + barracks + bastion!
    p.open_needs = []
    p.keep = {works.STONE: 12}
    p.ring_work = SimpleNamespace(keep={mason.STONE: 15})
    p.mind_decision = _mind_bundle(castle_action="build_and_man_tower")
    pic_trade = _base_picture(
        p,
        gold=1200,
        stone=100,
        wood=60,
        goods={works.WOOD: 60, works.STONE: 100, works.CHEESE: 0},
        buildings={
            economy.MARKET_TYPE: 1,
            army.POST_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 4,
            p.types[works.DAIRY_FARM]: 2,
        },
        siege_engines=[{"nr": 900, "type": siege.facts.CATAPULT, "x": 110, "y": 100}],
    )
    p.trade({"tick": 1200}, pic_trade)
    snap_after_trade = p.ledger.snapshot()
    barracks_st = int((p.price.get(economy.BARRACKS) or {}).get("stone", 0))
    gate_st, tower_st = p._bastion_stone_costs()
    expected_min_stone = 12 + 15 + siege.facts.SIEGE_RELOAD_STONE + barracks_st + gate_st + tower_st
    assert snap_after_trade.reserved["stone"] >= expected_min_stone

    # All 5 packs expose distinct priority orders & reset cleanly on load_epoch change!
    orders_by_pack = {}
    for pid in ("siege_fortress", "quartermaster", "eco_boomer", "sovereign", "assassin_raider"):
        pl, _ = _make_player(pack_id=pid)
        orders_by_pack[pid] = pl._ledger_priority_order()
        assert isinstance(orders_by_pack[pid], tuple) and len(orders_by_pack[pid]) >= 6
    assert orders_by_pack["siege_fortress"].index("fortification") < orders_by_pack[
        "siege_fortress"
    ].index("economy")
    assert orders_by_pack["eco_boomer"].index("economy") < orders_by_pack["eco_boomer"].index(
        "offense"
    )
    assert orders_by_pack["assassin_raider"].index("offense") < orders_by_pack[
        "assassin_raider"
    ].index("fortification")

    # Idempotent spend/settle & epoch reset
    cmd_id = p.pays(1200, 150, deducted=False, purpose="offense")
    assert p.ledger.snapshot().unsettled_spending["gold"] == pytest.approx(150.0)
    p.ledger.settle(cmd_id)
    assert p.ledger.snapshot().unsettled_spending["gold"] == pytest.approx(0.0)
    p._load_epoch += 1
    snap_reset = p._refresh_resource_ledger(pic, tick=1205)
    assert snap_reset.unsettled_spending["gold"] == pytest.approx(0.0)


def test_opus4_allocate_mind_force_plan_no_double_subtraction_of_standing_defense():
    p, _ = _make_player(rules=_ascension_rules(), pack_id="sovereign")
    p.chest_seen = 0
    pic = _base_picture(p, gold=1000, units={facts.HORSE_ARCHER: 5})
    bundle = _mind_bundle(
        eco_action="expand_economy",
        eco_params={"payback_approved": True},
        mil_action="buildup",
        mil_params={"recruit_reserve_met": True},
    )
    reckoned = dict(pic, idle_peasants=5, strike_peasants=5, unit_prices=p._live_unit_prices())
    # Mock watch_chest so it already returns NET shortfall = 400 (after standing defenders!)
    p._watch_chest = lambda _pic: 400
    wanted = p._allocate_mind_force_plan(
        tick=1200,
        picture=pic,
        reckoned=reckoned,
        mind_bundle=bundle,
        live_fight=p._live_fight(),
        wanted=None,
        quick=False,
        free=5,
        fire=5,
        gold=1000,
        have=pic["units"],
        standing_combat=5,
        n_enemies=1,
        open_jobs=0,
        view={"tick": 1200},
    )
    # Must keep gold floor >= coverage * watch_chest (0.9 * 400 = 360) rather than wiping it to
    # GOLD_RESERVE=150 by subtracting standing defense (5 * 85 = 425) twice!
    expected_floor = int(round(p.mind_pack.military.defence_chest_coverage * 400))
    assert p._last_mind_gold_floor >= expected_floor
    assert wanted is not None


# ===========================================================================
# GROUP 4: Opus #5 — Dead Mind Intents Wired + Quartermaster Enclose Castle
# ===========================================================================


def test_opus5_economy_intents_and_supply_mode_steer_runtime():
    p, dh = _make_player(rules=_ascension_rules(), pack_id="eco_boomer")
    p.known = {
        works.WOOD: 10.0,
        works.CHEESE: 14.0,
        works.BOWS: 16.0,
    }
    p.shop_plan = SimpleNamespace(ways={(108, 100): (5, 5)}, store=(106, 100))
    p.next_shop = lambda _w: (108, 100)
    p.shop_gold = lambda _w, _at: 26.0
    p.tree_with_room = lambda: (105, 100)
    p.hut_place = lambda **_k: (105, 100)
    p.open_deposits = lambda _k: []
    p.farm_place = lambda _c, _g: (102, 102)
    p.can_build = lambda _c: True

    pic = _base_picture(
        p,
        gold=800,
        wood=80,
        food=80,
        buildings={
            economy.MARKET_TYPE: 1,
            army.POST_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 3,
            p.types[works.DAIRY_FARM]: 3,
        },
    )
    s = {"open_jobs": 0, "peasants": 6, "have": {}, "workers": {}, "free": 6, "idle": 6}

    # 1. expand_woodcutters prioritizes woodcutter hut
    p.mind_decision = _mind_bundle(eco_action="expand_woodcutters")
    ch_wood = p.choice(pic, s)
    assert ch_wood is not None and ch_wood[1] == works.WOOD

    # 2. expand_food_production prioritizes food producer
    p.mind_decision = _mind_bundle(eco_action="expand_food_production")
    ch_food = p.choice(pic, s)
    assert ch_food is not None and ch_food[1] in works.FOOD

    # 3. build_weapon_workshops vs bank_gold_for_mercs / consolidate_treasury
    p.mind_decision = _mind_bundle(
        eco_action="build_weapon_workshops",
        eco_params={"supply_mode": "weapon_workshops"},
    )
    ch_ws = p.choice(pic, s)
    assert ch_ws is not None and ch_ws[1] in run.WORKSHOPS.values()

    p.mind_decision = _mind_bundle(eco_action="consolidate_treasury")
    ch_cons = p.choice(pic, s)
    # Consolidate treasury strips discretionary gold workshops (Fletcher costs 100g)
    assert ch_cons is None or (p.price.get(ch_cons[0]) or {}).get("gold", 0) == 0

    # 4. stabilize_popularity cuts tax to <= neutral and boosts rations when food allows
    p.mind_decision = _mind_bundle(eco_action="stabilize_popularity")
    p.rations = economy.NORMAL
    pic_pop = _base_picture(
        p,
        popularity=55.0,
        tax_level=p.rules.tax.neutral_level + 2,
        rations=economy.NORMAL,
        food=80,
    )
    p.provide({"tick": 1200}, pic_pop)
    tax_cmds = [lvl for cmd, lvl in dh.levels if cmd == hands.TAX]
    assert tax_cmds and tax_cmds[-1] <= p.rules.tax.neutral_level


def test_opus5_recruit_reserve_met_gates_discretionary_raids_not_defense():
    p, dh = _make_player(rules=corpus.VANILLA, pack_id="sovereign")
    p.mind_decision = _mind_bundle(
        mil_action="buildup",
        mil_params={"recruit_reserve_met": False},
    )
    pic = _base_picture(
        p,
        gold=1200,
        houses=4,
        buildings={
            economy.MARKET_TYPE: 1,
            army.POST_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 3,
            p.types[works.DAIRY_FARM]: 2,
        },
    )
    p.pictured = pic
    # Pretend raids has a live offer -> recruit_reserve_met=False MUST clear raid recruitment!
    p.council.raids.offer = lambda _s: (1, (170, 170), 8, 50.0)
    p.council.strikes.offer = lambda _s: None
    p.council.strikes.waits = lambda _s: []
    p.council.strikes.first = lambda _s: False
    p.council.strikes.wants_slaves = lambda _s: False
    p.council.wants_shooters = lambda _s: False
    p.council.raids.waits = lambda _s: 0
    view = {
        "tick": 1200,
        "players": [
            {
                "slot": p.slot,
                "population": 24,
                "housing": 32,
                "food": 80,
                "gold": 1200,
                "popularity": 7500,
                "tax_level": p.rules.tax.neutral_level,
                "rations": economy.NORMAL,
                "goods": [0] * 24,
            }
        ],
        "units": {f"{p.slot}:{facts.PEASANT}": 9},
        "buildings": {},
    }
    p.raise_men(view, pic)
    assert p.raid_size == 0

    # Now add active home threat -> emergency_home_defense MUST NOT be locked by recruit_reserve_met=False!
    p.mind_decision = _mind_bundle(
        mil_action="emergency_home_defense",
        mil_params={"recruit_reserve_met": False},
    )
    pic_def = _base_picture(
        p,
        gold=1200,
        threats={p.slot: 5},
        approaching={1: 6},
        approaching_kinds={1: {army.ARAB_SWORDSMAN: 6}},
    )
    p.pictured = pic_def
    p.asked = None
    dh.recruited.clear()
    p.raise_men(view, pic_def)
    assert any(n["purpose"] == "defence" for n in p.open_needs)


def test_opus5_all_six_castle_intents_and_quartermaster_enclose_castle():
    # 1. Quartermaster CAN select enclose_castle once granary is protected,
    #    while selecting build_granary_ring when granary is exposed!
    qm = get_builtin_pack("quartermaster")
    engine = MindEngine(qm, engine_config=EngineBridgeConfig(fairness_profile=qm.fairness_profile))
    raw_view = {
        "tick": 3600,
        "players": [
            {
                "slot": 2,
                "team": 1,
                "gold": 1000,
                "population": 24,
                "housing": 32,
                "popularity": 7500,
                "tax_level": 3,
                "rations": 2,
                "food": 80,
                "goods": [0] * 24,
                "buildings": {},
                "units": {},
            },
            {
                "slot": 1,
                "team": 2,
                "gold": 1000,
                "population": 24,
                "housing": 32,
                "popularity": 7500,
                "tax_level": 3,
                "rations": 2,
                "food": 80,
                "goods": [0] * 24,
                "buildings": {},
                "units": {},
            },
        ],
        "buildings": [],
        "units": [],
    }
    sv = build_seat_view(
        raw_view,
        [],
        {2: (100, 100), 1: (180, 180)},
        2,
        fairness=qm.fairness_profile,
    )
    ctx_exposed = DecisionContext(
        granary_exposed=True,
        castle_perimeter_tiles=100,
        current_castle_phase="PROTECT_VITALS",
    )
    ctx_protected = DecisionContext(
        granary_exposed=False,
        castle_perimeter_tiles=100,
        current_castle_phase="PROTECT_VITALS",
    )
    dec_exp = engine.evaluate(sv, context=ctx_exposed).castle_intent
    dec_prot = engine.evaluate(sv, context=ctx_protected).castle_intent
    assert dec_exp.action == "build_granary_ring"
    assert dec_prot.action == "enclose_castle"

    # 2. All 6 castle_intent actions actively steer runtime rampart() / bastion():
    p, _ = _make_player(rules=_ascension_rules(), pack_id="siege_fortress")
    p.roads = SimpleNamespace(map=object(), lay=lambda: None, rev=1)
    planned_calls = []
    p.plan_ring = lambda pic, seen, *, small=False: planned_calls.append(small)
    pic = _base_picture(p, tick=2400, stone=120, wood=80, gold=1500)
    seen = {
        "buildings": [{"nr": 1, "owner": p.slot, "type": p.types[growth.HUT], "x": 100, "y": 100}]
    }

    # hold_fortifications blocks new ring planning before begun
    p.mind_decision = _mind_bundle(castle_action="hold_fortifications")
    p.rampart({"tick": 2400}, pic, seen)
    assert planned_calls == []

    # build_front_wall -> plans early small keep ring (small=True)
    p.ring_tick = None
    p.settled = False
    p.mind_decision = _mind_bundle(
        castle_action="build_front_wall",
        castle_params={"enclose_allowed": False},
    )
    p.rampart({"tick": 2500}, pic, seen)
    assert planned_calls == [True]

    # enclose_castle -> plans full ring (small=False) when settled & enclose_allowed
    planned_calls.clear()
    p.ring_tick = None
    p.settled = True
    p.mind_pack = get_builtin_pack("quartermaster")
    p.mind_decision = _mind_bundle(
        castle_action="enclose_castle",
        castle_params={"enclose_allowed": True},
    )
    p.rampart({"tick": 2600}, pic, seen)
    assert planned_calls == [False]

    # build_and_man_tower -> _wants_bastion() returns True
    p.mind_decision = _mind_bundle(castle_action="build_and_man_tower")
    assert p._wants_bastion(pic, require_settled=False) is True


@pytest.mark.parametrize("fairness_profile", ["fair_human_strict", "fair_vs_shc_ai"])
def test_opus5_multi_front_squad_split_across_two_enemies(fairness_profile):
    p, _ = _make_player(
        rules=_ascension_rules(),
        pack_id="sovereign",
        fairness_profile=fairness_profile,
    )
    p.mind_decision = _mind_bundle(
        mil_action="multi_front_strike:1",
        mil_params={"squad_fronts": 2, "recruit_reserve_met": True},
        fairness_profile=fairness_profile,
    )
    p.council._campaign_target = 1
    units_ids = list(range(100, 120))  # 20 Horse Archers -> plenty to split auxiliary squad!
    pic = _base_picture(
        p,
        enemies=[1, 3],
        keeps={p.slot: (100, 100), 1: (180, 180), 3: (20, 180)},
        lord_tiles={p.slot: (100, 100), 1: (180, 180), 3: (20, 180)},
        positions={uid: (110, 110) for uid in units_ids},
        kinds={uid: facts.HORSE_ARCHER for uid in units_ids},
        enemy_workers={901: {"owner": 3, "type": facts.PEASANT, "pos": (45, 160)}},
    )
    orders = [
        {
            "mode": "strike",
            "verb": "move",
            "units": units_ids,
            "to": (170, 170),
            "purpose": "campaign",
            "because": {"reason": "campaign_assault", "against": 1},
        }
    ]
    out = p._apply_worker_harass_and_multifront(1200, pic, orders, garrisoned_ids=frozenset())
    assert 3 in p.multi_front_assignments
    aux_ids = set(p.multi_front_assignments[3])
    assert len(aux_ids) >= 3
    # Primary strike still retains lethal majority!
    prim_orders = [o for o in out if (o.get("because") or {}).get("against") == 1]
    aux_orders = [o for o in out if (o.get("because") or {}).get("against") == 3]
    assert prim_orders and len(prim_orders[0]["units"]) >= 12
    assert aux_orders and set(aux_orders[0]["units"]) == aux_ids


# ===========================================================================
# GROUP 5: Opus #6 + #8 + #10 + #11 — Small Ring, Takings, Sync Storm, Harass
# ===========================================================================


def test_opus6_early_small_ring_all_5_packs_and_ascension_0k_bootstrap_gate():
    asc = _ascension_rules()
    # 1. Verify live building_costs_for_rules on both Vanilla & Ascension
    g_van, b_van = mason.ring.building_costs_for_rules(corpus.VANILLA)
    g_asc, b_asc = mason.ring.building_costs_for_rules(asc)
    assert g_van > 0 and b_van > 0 and g_asc > 0 and b_asc > 0

    # 2. Ascension 0k bootstrap gate: requires >= 2 food producers AND Mercenary Post!
    p_eco, _ = _make_player(rules=asc, pack_id="eco_boomer")
    p_eco.settled = False
    pic_early = _base_picture(
        p_eco,
        buildings={p_eco.types[growth.GRANARY]: 1, p_eco.types[works.DAIRY_FARM]: 1},
    )
    assert p_eco._ring_bootstrap_ready(pic_early) is False
    plan_small, allow_dig = p_eco._small_ring_policy(pic_early)
    assert plan_small is True and allow_dig is False  # Reserve ground early, DO NOT dig yet!

    pic_ready = _base_picture(
        p_eco,
        buildings={
            p_eco.types[growth.GRANARY]: 1,
            p_eco.types[works.DAIRY_FARM]: 2,
            army.POST_TYPE: 1,
        },
    )
    assert p_eco._ring_bootstrap_ready(pic_ready) is True
    plan_small2, allow_dig2 = p_eco._small_ring_policy(pic_ready)
    assert plan_small2 is True and allow_dig2 is True

    # 3. All 5 pack policies + packless Vanilla preservation
    p_sf, _ = _make_player(rules=asc, pack_id="siege_fortress")
    assert p_sf._small_ring_policy(pic_ready) == (True, True)

    p_qm, _ = _make_player(rules=asc, pack_id="quartermaster")
    pic_ally_hit = _base_picture(p_qm, allies=[3], threats={3: 6}, buildings=pic_ready["buildings"])
    assert p_qm._small_ring_policy(pic_ally_hit) == (False, False)  # Defer while ally under attack!
    assert p_qm._small_ring_policy(pic_ready) == (True, True)

    for pid in ("sovereign", "assassin_raider"):
        pl, _ = _make_player(rules=asc, pack_id=pid)
        assert pl._small_ring_policy(pic_ready)[0] is False  # No threat -> riders/strike first!
        pic_threat = _base_picture(pl, threats={pl.slot: 4}, buildings=pic_ready["buildings"])
        assert pl._small_ring_policy(pic_threat) == (True, True)

    p_packless, _ = _make_player(rules=corpus.VANILLA, pack_id=None)
    assert p_packless._small_ring_policy(pic_ready) == (False, True)

    # 4. Garrisoned defenders / pending raiders are NEVER counted as free diggers in rampart()!
    p_sf.roads = SimpleNamespace(map=object(), lay=lambda: None, rev=1)
    p_sf.ground_anew = lambda _t, _b: object()
    p_sf.ring_ground = lambda _t: object()
    p_sf.ring_stands = lambda *_a: None
    p_sf.lay_ring = lambda *_a: None
    p_sf.council.diggers = {10, 11, 12}
    p_sf.garrison_orders = [SimpleNamespace(unit_ids=(10, 11))]
    p_sf.council.raids.waits = lambda _s: 4
    p_sf.raid_size = 4
    seen_crew = []
    fake_builder = SimpleNamespace(
        none=False,
        begun=True,
        ring=object(),
        asked=False,
        small=False,
        shut=False,
        holds=0,
        planning=lambda: False,
        ready=lambda: True,
        outgrown=lambda _s: False,
        look=lambda _t, _m: None,
        choose=lambda _m, _th, _has, _sells, _buy, crew, _more, _sp: (
            seen_crew.append(crew),
            SimpleNamespace(lay=[], men=0, keep={mason.STONE: 0}),
        )[-1],
    )
    p_sf.mason = fake_builder
    p_sf.rampart(
        {"tick": 2400},
        _base_picture(p_sf, tick=2400),
        {
            "buildings": [
                {"nr": 1, "owner": p_sf.slot, "type": p_sf.types[growth.HUT], "x": 100, "y": 100}
            ]
        },
    )
    # Only unit 12 is free (10 & 11 are garrisoned; all 4 waiting raiders reserved by raid_size=4)!
    assert seen_crew == [1]


def test_opus8_peasant_allocation_and_takings_verified_deaths_and_frozen_isolation(tmp_path):
    asc = _ascension_rules()
    # 1. Non-frozen TakingsBook records ONLY verified observable deaths engaged by committed raiders
    #    (NEVER fog disappearance or unrelated deaths!)
    p_live, _ = _make_player(rules=asc, pack_id="sovereign", frozen=False)
    p_live.council._campaign_state = SimpleNamespace(
        mode="harass", target=1, unit_ids=frozenset({401})
    )
    pic = _base_picture(
        p_live,
        enemies=[1],
        tick=1000,
        positions={401: (200, 200)},
        kinds={401: facts.HORSE_ARCHER},
    )
    visible_t1 = [
        {
            "nr": 401,
            "owner": p_live.slot,
            "type": facts.HORSE_ARCHER,
            "x": 200,
            "y": 200,
            "state": 1,
            "health": 1000,
            "dying": False,
        },
        {
            "nr": 500,
            "owner": 1,
            "type": facts.PEASANT,
            "x": 205,
            "y": 200,
            "state": 1,
            "health": 100,
            "dying": False,
        },
        {
            "nr": 501,
            "owner": 1,
            "type": facts.PEASANT,
            "x": 206,
            "y": 200,
            "state": 1,
            "health": 100,
            "dying": False,
        },
    ]
    p_live._update_takings(1000, pic, visible_t1, verified_dead_ids=set())
    assert p_live.takings.telemetry["worker_kills"] == 0

    # Unit 500 disappears silently (fog) -> MUST NOT count as kill!
    p_live._update_takings(1050, pic, [visible_t1[0], visible_t1[2]], verified_dead_ids=set())
    assert p_live.takings.telemetry["worker_kills"] == 0

    # Unit 501 enters dying state 111 near committed raider 401 -> VERIFIED attributed raid kill!
    visible_t3 = [
        visible_t1[0],
        {
            "nr": 501,
            "owner": 1,
            "type": facts.PEASANT,
            "x": 206,
            "y": 200,
            "state": 111,
            "health": 0,
            "dying": True,
        },
    ]
    p_live._update_takings(1100, pic, visible_t3, verified_dead_ids={501})
    assert p_live.takings.telemetry["worker_kills"] == 1
    assert p_live.takings.books[1].took > 0.0

    # 2. Strict --frozen isolation: yield_multiplier == 1.0 ALWAYS & zero persistent file writes!
    exp_file = tmp_path / "experience.jsonl"
    p_frozen, _ = _make_player(rules=asc, pack_id="sovereign", frozen=True)
    p_frozen.experience = exp_file
    assert p_frozen.takings.frozen is True
    p_frozen._update_takings(1000, pic, visible_t1, verified_dead_ids=set())
    p_frozen._update_takings(1100, pic, visible_t3, verified_dead_ids={501})
    assert p_frozen.takings.yield_multiplier(1) == pytest.approx(1.0)
    # Yield memory does not mutate or write experience file when frozen
    ym_before = (
        dict(p_frozen.yield_mem._records) if hasattr(p_frozen.yield_mem, "_records") else None
    )
    p_frozen.staff = {works.WOOD: 2}
    p_frozen.made = {works.WOOD: 20}
    p_frozen.month_goods = {works.WOOD: 0}
    p_frozen.close_month(
        {
            "tick": 1600,
            "map": "test_map",
            "players": [
                {
                    "slot": p_frozen.slot,
                    "population": 24,
                    "housing": 32,
                    "food": 80,
                    "gold": 1000,
                    "popularity": 7500,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": [0] * 24,
                }
            ],
            "buildings": {},
            "units": {},
        },
        pic,
        {},
        {},
    )
    assert not exp_file.exists()
    if ym_before is not None:
        assert dict(p_frozen.yield_mem._records) == ym_before

    # 3. strike.weigh_peasant_allocation weighs peasants against open eco workplaces
    alloc_eco = strike.weigh_peasant_allocation(
        [{"name": "harass", "value_per_tick": 0.015, "unit_type": facts.HORSE_ARCHER}],
        open_workplace_rates=[0.06, 0.05],
        open_jobs=2,
        ticks_per_peasant=120.0,
        rules=asc,
    )
    alloc_war = strike.weigh_peasant_allocation(
        [{"name": "harass", "value_per_tick": 0.12, "unit_type": facts.HORSE_ARCHER}],
        open_workplace_rates=[0.005, 0.004],
        open_jobs=2,
        ticks_per_peasant=120.0,
        rules=asc,
    )
    assert alloc_eco.choice == "work"
    assert alloc_war.choice == "harass"
    assert alloc_war.unit_type == facts.HORSE_ARCHER
    assert alloc_war.net_gain > 0.0


def test_opus10_sync_storm_wired_for_stealth_packs():
    p_assn, _ = _make_player(rules=_ascension_rules(), pack_id="assassin_raider")
    p_eco, _ = _make_player(rules=_ascension_rules(), pack_id="eco_boomer")
    p_sf, _ = _make_player(rules=_ascension_rules(), pack_id="siege_fortress")

    assert p_assn._wants_sync_storm() is True
    assert p_eco._wants_sync_storm() is False
    assert p_sf._wants_sync_storm() is False

    # Sync flag propagates cleanly into Strikes instance!
    p_assn.council.strikes.sync_storm = p_assn._wants_sync_storm()
    assert p_assn.council.strikes.sync_storm is True


def test_opus11_sovereign_worker_hunting_harass_strict_l0_fair():
    p, _ = _make_player(
        rules=_ascension_rules(),
        pack_id="sovereign",
        fairness_profile="fair_human_strict",
    )
    # Unprotected visible living enemy worker at (145, 145) (>10 tiles from enemy keep (180,180) and guards)
    # Guarded worker at (178, 178) inside enemy keep aura -> MUST BE IGNORED
    pic = _base_picture(
        p,
        popularity=50.0,
        enemies=[1],
        keeps={p.slot: (100, 100), 1: (180, 180)},
        lord_tiles={p.slot: (100, 100), 1: (180, 180)},
        hostile={
            701: (172, 172),
            702: (173, 172),
            703: (174, 172),
            704: (172, 173),
            705: (173, 173),
            706: (174, 173),
        },
        hostile_kinds={
            701: army.ARAB_SWORDSMAN,
            702: army.ARAB_SWORDSMAN,
            703: army.ARAB_SWORDSMAN,
            704: army.ARAB_SWORDSMAN,
            705: army.ARAB_SWORDSMAN,
            706: army.ARAB_SWORDSMAN,
        },
        enemy_workers={
            801: {"owner": 1, "type": facts.PEASANT, "pos": (178, 178)},  # near keep -> protected
            802: {"owner": 1, "type": facts.PEASANT, "pos": (145, 145)},  # exposed -> prime target!
        },
    )
    # 1. Move-patrol harass redirects onto exposed worker 802
    move_orders = [
        {
            "mode": "strike",
            "verb": "move",
            "units": [10, 11, 12],
            "to": (150, 150),
            "purpose": "campaign",
            "because": {"reason": "campaign_harass", "against": 1},
        }
    ]
    out_move = p._apply_worker_harass_and_multifront(
        1200, pic, move_orders, garrisoned_ids=frozenset()
    )
    assert out_move[0]["verb"] == "attack"
    assert out_move[0]["target"] == 802
    assert out_move[0]["because"]["worker_hunt"] is True

    # 2. Attack against heavily guarded fighter (4 guards nearby) also redirects onto exposed worker 802
    orders = [
        {
            "mode": "strike",
            "verb": "attack",
            "units": [10, 11, 12],
            "target": 701,
            "purpose": "campaign",
            "because": {"reason": "campaign_harass", "against": 1},
        }
    ]
    out = p._apply_worker_harass_and_multifront(1200, pic, orders, garrisoned_ids=frozenset())
    assert len(out) == 1
    assert out[0]["verb"] == "attack"
    assert out[0]["target"] == 802
    assert out[0]["because"]["worker_hunt"] is True

    # If ONLY protected worker exists (near keep/guards), MUST NOT redirect onto 801!
    pic_guarded = dict(pic, enemy_workers={801: pic["enemy_workers"][801]})
    out_guarded = p._apply_worker_harass_and_multifront(
        1200, pic_guarded, orders, garrisoned_ids=frozenset()
    )
    assert out_guarded[0]["target"] == 701
    assert not out_guarded[0]["because"].get("worker_hunt")


# ===========================================================================
# GROUP 6: Wave 10.1 Astra + Opus Sign-Off Blocker Regressions
# ===========================================================================


def test_wave10_1_opus1_real_mind_parity_recruits_at_561_1k_2k_3k_and_10k_forced():
    """Opus Blocker #1: Real `MindEngine` + `raise_men` agrees on uncovered defense deficit and
    recruits cleanly at parity across 561g, 1,000g, 2,000g, 3,000g (Vanilla & Ascension) AND
    never stalls at 10,000g over an 80g shortfall under forced `build_defence_chest`."""
    asc = _ascension_rules()
    cases = [
        (corpus.VANILLA, "eco_boomer", 561, 12, 10),
        (corpus.VANILLA, "eco_boomer", 1000, 20, 20),
        (corpus.VANILLA, "siege_fortress", 2000, 20, 20),
        (asc, "eco_boomer", 2000, 20, 20),
        (asc, "siege_fortress", 3000, 20, 20),
    ]
    for ruleset, pack_id, gold_val, my_archers, foe_swords in cases:
        p, dh = _make_player(rules=ruleset, pack_id=pack_id)
        p.home = (100, 100)
        p.castles = {2: (100, 100), 1: (250, 250)}
        p.survey = lambda *_a, **_k: None
        p.council.strikes.offer = lambda _pic: None
        p.council.strikes.waits = lambda _pic: []
        p.council.strikes.first = lambda _pic: False
        p.council.strikes.wants_slaves = lambda _pic: False
        p.council.strikes.claims = lambda: {}
        p.council.wants_shooters = lambda _pic: 0
        p.council.raids.waits = lambda _pic: 0
        p.council.raids.offer = lambda _pic: None
        rows = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
        ]
        for i in range(20):
            rows.append([20 + i, 2, facts.PEASANT, 101, 101, 5000, 7, 101, 101, 0])
        for i in range(my_archers):
            rows.append([100 + i, 2, facts.ARAB_ARCHER, 104, 104, 10000, 1, 104, 104, 0])
        for i in range(foe_swords):
            rows.append([300 + i, 1, facts.ARAB_SWORDSMAN, 240, 240, 20000, 1, 240, 240, 0])
        goods_vec = [0] * 24
        goods_vec[1] = 80  # wood
        goods_vec[14] = gold_val  # gold
        view = {
            "view": facts.MATCH_VIEW,
            "tick": 2400,
            "map": "Green Haven",
            "seed": 7,
            "players": [
                {
                    "slot": 2,
                    "team": 1,
                    "gold": gold_val,
                    "population": 40,
                    "housing": 64,
                    "popularity": 7500,
                    "food": 80,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": list(goods_vec),
                },
                {
                    "slot": 1,
                    "team": 2,
                    "gold": gold_val,
                    "population": 40,
                    "housing": 64,
                    "popularity": 7500,
                    "food": 80,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": list(goods_vec),
                },
            ],
            "buildings": {
                f"2:{facts.POST_TYPE}": 1,
                f"2:{facts.MARKET_TYPE}": 1,
                f"2:{facts.GRANARY_TYPE}": 1,
                f"2:{facts.HUT_TYPE}": 4,
                f"2:{facts.KEEPS[0]}": 1,
                f"1:{facts.KEEPS[0]}": 1,
            },
            "units": {
                f"2:{facts.PEASANT}": 20,
                "2:3": 4,
                f"2:{facts.LORD}": 1,
                f"2:{facts.ARAB_ARCHER}": my_archers,
                f"1:{facts.LORD}": 1,
                f"1:{facts.ARAB_SWORDSMAN}": foe_swords,
            },
        }
        seen = {
            "tick": 2400,
            "units": {
                "columns": [
                    "number",
                    "owner",
                    "type",
                    "x",
                    "y",
                    "health",
                    "state",
                    "walk_x",
                    "walk_y",
                    "melee_target",
                ],
                "rows": rows,
            },
            "buildings": {
                "columns": ["number", "owner", "type", "x", "y"],
                "rows": [
                    [10, 2, facts.KEEPS[0], 100, 100],
                    [11, 1, facts.KEEPS[0], 250, 250],
                ],
            },
        }
        pic = p.sight(view, seen)
        p.pictured = pic
        p.raise_men(view, pic)
        assert dh.recruited, (
            f"{ruleset.name}/{pack_id}@{gold_val}g ({my_archers}v{foe_swords}) refused: "
            f"{getattr(p, 'last_mind_force_refusal', None)}"
        )

    # Forced `build_defence_chest` at 10,000g over an 80g shortfall MUST still recruit!
    p_f, _ = _make_player(rules=corpus.VANILLA, pack_id="eco_boomer")
    pic_f = _base_picture(
        p_f,
        gold=10000,
        units={facts.PEASANT: 16, facts.ARAB_ARCHER: 30},
        buildings={army.POST_TYPE: 1},
    )
    reckoned_f = dict(
        pic_f, idle_peasants=16, strike_peasants=16, unit_prices=p_f._live_unit_prices()
    )
    bundle_f = _mind_bundle(
        mil_action="build_defence_chest",
        mil_params={"primary_role": "ranged_dps", "uncovered_threat_gold": 80.0},
    )
    res_f = p_f._allocate_mind_force_plan(
        tick=2400,
        picture=pic_f,
        reckoned=reckoned_f,
        mind_bundle=bundle_f,
        live_fight=p_f._live_fight(),
        wanted=None,
        quick=False,
        free=16,
        fire=16,
        gold=10000,
        have=pic_f["units"],
        standing_combat=30,
        n_enemies=1,
        open_jobs=0,
        view={"tick": 2400},
    )
    assert res_f is not None


def test_wave10_1_takings_single_corpse_across_200_tick_boundary_and_no_home_peasant_loss():
    """Opus #3 + Astra P0.4: Unchanged corpse visible across tick 1190..1600 (and 5 dying assassins
    across 1399..1400) counts ONCE, and an own peasant dying at home is NEVER booked as a raid loss."""
    p, _ = _make_player(rules=corpus.VANILLA, pack_id="sovereign")
    p.frozen = False
    p.home = (100, 100)
    # Active harass squad against enemy 1 positioned in combat range of the targets
    p.council._campaign_state = SimpleNamespace(
        mode="harass", target=1, unit_ids=frozenset({501, 502})
    )
    pic = _base_picture(
        p,
        tick=1190,
        home=(100, 100),
        keeps={2: (100, 100), 1: (240, 240)},
        positions={501: (232, 235), 502: (110, 108)},
        kinds={501: facts.HORSE_ARCHER, 502: facts.HORSE_ARCHER},
    )

    # 1. Single enemy peasant corpse seen across ticks 1190, 1200, 1399, 1400, 1600 -> 1 kill ONLY!
    corpse_peasant = {
        "nr": 700,
        "owner": 1,
        "type": facts.PEASANT,
        "x": 235,
        "y": 235,
        "state": 111,
        "health": 0,
        "dying": True,
    }
    for t in (1190, 1200, 1399, 1400, 1600):
        p._update_takings(t, pic, [corpse_peasant], {700})
    assert p.takings.telemetry["worker_kills"] == 1

    # 2. Five unchanged dying enemy assassins across ticks 1399 -> 1400 -> 5 kills ONLY (never 10)!
    dying_assassins = [
        {
            "nr": 710 + i,
            "owner": 1,
            "type": facts.ASSASSIN,
            "x": 108,
            "y": 108,
            "state": 111,
            "health": 0,
            "dying": True,
        }
        for i in range(5)
    ]
    p._update_takings(1399, pic, dying_assassins, {710 + i for i in range(5)})
    p._update_takings(1400, pic, dying_assassins, {710 + i for i in range(5)})
    assert p.takings.telemetry["soldier_kills"] == 5

    # 3. Own peasant dying at home MUST NOT be booked as a raid loss against enemy 1!
    home_peasant = {
        "nr": 801,
        "owner": 2,
        "type": facts.PEASANT,
        "x": 102,
        "y": 102,
        "state": 111,
        "health": 0,
        "dying": True,
    }
    p._update_takings(1405, pic, [home_peasant], {801})
    assert p.takings.telemetry["own_losses"] == 0

    # 4. Actual own raider (nr=501, Horse Archer in harass squad) dying IS booked once!
    raider_dead = {
        "nr": 501,
        "owner": 2,
        "type": facts.HORSE_ARCHER,
        "x": 230,
        "y": 230,
        "state": 111,
        "health": 0,
        "dying": True,
    }
    p._update_takings(1410, pic, [raider_dead], {501})
    p._update_takings(1610, pic, [raider_dead], {501})
    assert p.takings.telemetry["own_losses"] == 1


def test_wave10_1_p02_mind_fog_worker_death_and_slot_reuse_never_clear_emergency():
    """Astra P0.2: 5 assassins + 1 worker at tick 1200; at 1201 assassins vanish into fog and only
    the worker dies (or an unrelated corpse occupies a reused slot) -> `emergency_home_defense`
    MUST stay active under BOTH fairness profiles!"""
    for fp in ("fair_human_strict", "fair_vs_shc_ai"):
        pack = dataclasses.replace(get_builtin_pack("sovereign"), fairness_profile=fp)
        p, _ = _make_player(rules=corpus.VANILLA)
        p.fairness_profile = fp
        p._base_fairness_profile = fp
        p._bind_mind_pack(pack, explicit=True)
        p.home = (100, 100)

        def _mk_view(t):
            return {
                "view": facts.MATCH_VIEW,
                "tick": t,
                "players": [
                    {
                        "slot": 2,
                        "team": 1,
                        "gold": 200,
                        "population": 16,
                        "housing": 24,
                        "popularity": 7500,
                        "food": 40,
                        "tax_level": 3,
                        "rations": 2,
                        "goods": [0] * 24,
                    },
                    {
                        "slot": 1,
                        "team": 2,
                        "gold": 200,
                        "population": 16,
                        "housing": 24,
                        "popularity": 7500,
                        "food": 40,
                        "tax_level": 3,
                        "rations": 2,
                        "goods": [0] * 24,
                    },
                ],
                "buildings": {},
                "units": {},
            }

        own_lord = {
            "nr": 1,
            "uid": 1001,
            "owner": 2,
            "type": facts.LORD,
            "x": 100,
            "y": 100,
            "health": 150000,
            "state": 1,
        }
        assns_live = [
            {
                "nr": 600 + i,
                "uid": 9000 + i,
                "owner": 1,
                "type": facts.ASSASSIN,
                "x": 103 + i,
                "y": 103,
                "health": 10000,
                "state": 1,
            }
            for i in range(5)
        ]
        worker_live = {
            "nr": 650,
            "uid": 9500,
            "owner": 1,
            "type": facts.PEASANT,
            "x": 106,
            "y": 106,
            "health": 5000,
            "state": 1,
        }
        pic0 = _base_picture(p, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)})
        b0 = p._evaluate_mind(_mk_view(1200), pic0, [own_lord, *assns_live, worker_live])
        assert b0.military_intent.action == "emergency_home_defense"

        # Case A: 5 assassins vanish into fog while ONLY the worker dies -> MUST stay cached emergency!
        worker_dead = dict(worker_live, state=111, health=0, dying=True)
        pic1 = _base_picture(p, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)})
        b1 = p._evaluate_mind(_mk_view(1201), pic1, [own_lord, worker_dead])
        assert b1.military_intent.action == "emergency_home_defense"

        # Case B: Unrelated dying workers occupy reused slots 600..604 -> MUST stay cached emergency!
        reused_dead = [
            {
                "nr": 600 + i,
                "uid": 9900 + i,
                "owner": 1,
                "type": facts.PEASANT,
                "x": 103 + i,
                "y": 103,
                "health": 0,
                "state": 111,
                "dying": True,
            }
            for i in range(5)
        ]
        pic2 = _base_picture(p, tick=1202, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)})
        b2 = p._evaluate_mind(_mk_view(1202), pic2, [own_lord, *reused_dead])
        assert b2.military_intent.action == "emergency_home_defense"

        # Case B2: Same-type reused slot dying far away (teleported to enemy keep) -> MUST stay cached emergency!
        teleported_dead = [
            {
                "nr": 600 + i,
                "owner": 1,
                "type": facts.ASSASSIN,
                "x": 240 + i,
                "y": 240,
                "health": 0,
                "state": 111,
                "dying": True,
            }
            for i in range(5)
        ]
        pic2b = _base_picture(p, tick=1202, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)})
        b2b = p._evaluate_mind(_mk_view(1202), pic2b, [own_lord, *teleported_dead])
        assert b2b.military_intent.action == "emergency_home_defense"

        # Case C: Fresh player — staggered deaths (3 die at 1201, remaining 2 die at 1202) MUST stay
        # emergency at 1201 and immediately clear at 1202 via BOTH direct `_evaluate_mind()` AND `Player.sight()`!
        p_stag, _ = _make_player(rules=corpus.VANILLA)
        p_stag.fairness_profile = fp
        p_stag._base_fairness_profile = fp
        p_stag._bind_mind_pack(pack, explicit=True)
        p_stag.home = (100, 100)
        p_stag.castles = {2: (100, 100), 1: (250, 250)}
        p_stag.survey = lambda *_a, **_k: None
        pic_s0 = _base_picture(
            p_stag, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bs0 = p_stag._evaluate_mind(_mk_view(1200), pic_s0, [own_lord, *assns_live])
        assert bs0.military_intent.action == "emergency_home_defense"
        # Tick 1201: 3 assassins die, 2 remain alive -> stays emergency
        wave1 = [
            *(dict(a, state=111, health=0, dying=True) for a in assns_live[:3]),
            *assns_live[3:],
        ]
        pic_s1 = _base_picture(
            p_stag, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bs1 = p_stag._evaluate_mind(_mk_view(1201), pic_s1, [own_lord, *wave1])
        assert bs1.military_intent.action == "emergency_home_defense"
        # Tick 1202: remaining 2 assassins die (first 3 corpses already faded) -> IMMEDIATELY clears!
        wave2 = [dict(a, state=111, health=0, dying=True) for a in assns_live[3:]]
        pic_s2 = _base_picture(
            p_stag, tick=1202, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bs2 = p_stag._evaluate_mind(_mk_view(1202), pic_s2, [own_lord, *wave2])
        assert bs2.military_intent.action != "emergency_home_defense"

        # Case D: Fog gap on tick 1201 followed by corpse in same slot at 1202 -> MUST stay cached emergency!
        p_fog, _ = _make_player(rules=corpus.VANILLA)
        p_fog.fairness_profile = fp
        p_fog._base_fairness_profile = fp
        p_fog._bind_mind_pack(pack, explicit=True)
        p_fog.home = (100, 100)
        pic_f0 = _base_picture(
            p_fog, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bf0 = p_fog._evaluate_mind(_mk_view(1200), pic_f0, [own_lord, *assns_live])
        assert bf0.military_intent.action == "emergency_home_defense"
        # Tick 1201: all 5 disappear into fog
        pic_f1 = _base_picture(
            p_fog, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bf1 = p_fog._evaluate_mind(_mk_view(1201), pic_f1, [own_lord])
        assert bf1.military_intent.action == "emergency_home_defense"
        # Tick 1202: corpses appear in slots 600..604 after fog gap -> could be slot reuse, MUST stay cached!
        assns_dead = [dict(a, state=111, health=0, dying=True) for a in assns_live]
        pic_f2 = _base_picture(
            p_fog, tick=1202, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bf2 = p_fog._evaluate_mind(_mk_view(1202), pic_f2, [own_lord, *assns_dead])
        assert bf2.military_intent.action == "emergency_home_defense"

        # Case E: L0 hidden foreign-UID invariance & staggered deaths through real `Player.sight()`!
        def _sight_staggered_for_uids(corpse_uids, _fp=fp, _pack=pack):
            ps, _ = _make_player(rules=corpus.VANILLA)
            ps.fairness_profile = _fp
            ps._base_fairness_profile = _fp
            ps._bind_mind_pack(_pack, explicit=True)
            ps.home = (100, 100)
            ps.castles = {2: (100, 100), 1: (250, 250)}
            ps.survey = lambda *_a, **_k: None
            cols = [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "health",
                "state",
                "walk_x",
                "walk_y",
                "melee_target",
                "uid",
            ]
            goods_v = [0] * 14 + [200] + [0] * 9

            def _v(t):
                return {
                    "view": facts.MATCH_VIEW,
                    "tick": t,
                    "map": "Green Haven",
                    "seed": 1,
                    "players": [
                        {
                            "slot": 2,
                            "team": 1,
                            "gold": 200,
                            "population": 16,
                            "housing": 24,
                            "popularity": 7500,
                            "food": 40,
                            "tax_level": 3,
                            "rations": 2,
                            "pop_food": 0,
                            "pop_crowding": 0,
                            "pop_ale": 0,
                            "pop_religion": 0,
                            "pop_fear": 0,
                            "pop_fair": 0,
                            "goods": list(goods_v),
                        },
                        {
                            "slot": 1,
                            "team": 2,
                            "gold": 200,
                            "population": 16,
                            "housing": 24,
                            "popularity": 7500,
                            "food": 40,
                            "tax_level": 3,
                            "rations": 2,
                            "pop_food": 0,
                            "pop_crowding": 0,
                            "pop_ale": 0,
                            "pop_religion": 0,
                            "pop_fear": 0,
                            "pop_fair": 0,
                            "goods": list(goods_v),
                        },
                    ],
                    "buildings": {
                        f"2:{facts.KEEPS[0]}": 1,
                        f"2:{facts.POST_TYPE}": 1,
                        f"1:{facts.KEEPS[0]}": 1,
                    },
                    "units": {
                        f"2:{facts.LORD}": 1,
                        f"1:{facts.LORD}": 1,
                        f"1:{facts.ASSASSIN}": 5,
                    },
                }

            def _s(t, u_rows):
                return {
                    "tick": t,
                    "units": {"columns": cols, "rows": u_rows},
                    "buildings": {
                        "columns": ["number", "owner", "type", "x", "y", "health", "state"],
                        "rows": [
                            [10, 2, facts.KEEPS[0], 100, 100, 1000, 1],
                            [11, 1, facts.KEEPS[0], 250, 250, 1000, 1],
                        ],
                    },
                }

            base_lords = [
                [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0, 1001],
                [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0, 2002],
            ]
            r0 = [
                *base_lords,
                *[
                    [600 + i, 1, facts.ASSASSIN, 103 + i, 103, 10000, 1, 103 + i, 103, 0, 9000 + i]
                    for i in range(5)
                ],
            ]
            r1 = [
                *base_lords,
                *[
                    [
                        600 + i,
                        1,
                        facts.ASSASSIN,
                        103 + i,
                        103,
                        0,
                        111,
                        103 + i,
                        103,
                        0,
                        corpse_uids[i],
                    ]
                    for i in range(3)
                ],
                *[
                    [600 + i, 1, facts.ASSASSIN, 103 + i, 103, 10000, 1, 103 + i, 103, 0, 9000 + i]
                    for i in range(3, 5)
                ],
            ]
            r2 = [
                *base_lords,
                *[
                    [
                        600 + i,
                        1,
                        facts.ASSASSIN,
                        103 + i,
                        103,
                        0,
                        111,
                        103 + i,
                        103,
                        0,
                        corpse_uids[i],
                    ]
                    for i in range(3, 5)
                ],
            ]
            p0 = ps.sight(_v(1200), _s(1200, r0))
            p1 = ps.sight(_v(1201), _s(1201, r1))
            p2 = ps.sight(_v(1202), _s(1202, r2))
            return (
                p0["mind_decision"].military_intent.action,
                p1["mind_decision"].military_intent.action,
                p2["mind_decision"].military_intent.action,
            )

        sig_same_uid = _sight_staggered_for_uids([9000, 9001, 9002, 9003, 9004])
        sig_pert_uid = _sight_staggered_for_uids([9000, 9001, 9002, 9003, 9999])
        assert sig_same_uid[0] == "emergency_home_defense"
        assert sig_same_uid[1] == "emergency_home_defense"
        assert sig_same_uid[2] != "emergency_home_defense"
        # Strict L0 fairness boundary: perturbing hidden foreign UID NEVER alters decisions!
        assert sig_pert_uid == sig_same_uid


def test_wave10_1_p03_p07_sight_fairness_propagation_single_grid_and_zero_hp_own_gates(monkeypatch):
    """Astra P0.3, P0.7 & own-gate zero-HP exclusion:
    1. Real `Player.sight()` propagates `strict_fairness=True` & `fairness_profile`, so changing AI 1
       to AI 2 yields identical `Aims.growth()` and `felt()`.
    2. Real `Player.sight()` with 1,024 units constructs `_SoldierGrid` ONCE (not twice!).
    3. `_extract_fortifications()` excludes zero-HP destroyed OWN gates/towers as well as enemy ones."""
    from ai.brain import aims as aims_mod

    sit_mod = run.situation
    p_strict, _ = _make_player(rules=corpus.VANILLA)
    p_strict.fairness_profile = "fair_human_strict"
    p_strict.home = (100, 100)
    p_strict.castles = {2: (100, 100), 1: (250, 250)}

    def _sight_for_ai(ai_id):
        rows = [[1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0]]
        for i in range(512):
            rows.append(
                [10 + i, 2, facts.ARCHER, 102 + (i % 16), 102 + (i // 16), 8000, 1, 102, 102, 0]
            )
        # Put 1 enemy assassin within sight of our archers (110, 102) so BOTH visible_units()
        # and read() see an enemy assassin, plus 510 hidden distant assassins!
        rows.append([599, 1, facts.ASSASSIN, 110, 102, 10000, 1, 110, 102, 0])
        for i in range(510):
            rows.append(
                [600 + i, 1, facts.ASSASSIN, 240 + (i % 16), 240 + (i // 16), 10000, 1, 240, 240, 0]
            )
        v = {
            "view": facts.MATCH_VIEW,
            "tick": 2000,
            "map": "Green Haven",
            "seed": 1,
            "players": [
                {
                    "slot": 2,
                    "team": 1,
                    "gold": 1000,
                    "population": 20,
                    "housing": 32,
                    "popularity": 7500,
                    "food": 50,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": [0] * 24,
                },
                {
                    "slot": 1,
                    "team": 2,
                    "current_ai": ai_id,
                    "human_entry": -1,
                    "gold": 1000,
                    "population": 20,
                    "housing": 32,
                    "popularity": 7500,
                    "food": 50,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": [0] * 24,
                },
            ],
            "buildings": {f"2:{facts.KEEPS[0]}": 1, f"1:{facts.KEEPS[0]}": 1},
            "units": {f"2:{facts.LORD}": 1, f"2:{facts.ARCHER}": 512, f"1:{facts.ASSASSIN}": 511},
        }
        s = {
            "tick": 2000,
            "units": {
                "columns": [
                    "number",
                    "owner",
                    "type",
                    "x",
                    "y",
                    "health",
                    "state",
                    "walk_x",
                    "walk_y",
                    "melee_target",
                ],
                "rows": rows,
            },
            "buildings": {
                "columns": ["number", "owner", "type", "x", "y", "health", "state"],
                "rows": [
                    [10, 2, facts.KEEPS[0], 100, 100, 1000, 1],
                    [11, 1, facts.KEEPS[0], 250, 250, 1000, 1],
                    [20, 2, facts.GATEHOUSE_SMALL_TYPE, 110, 100, 0, 1],  # destroyed own gate!
                    [21, 2, facts.GATEHOUSE_SMALL_TYPE, 115, 100, 500, 1],  # standing own gate!
                    [22, 1, facts.GATEHOUSE_SMALL_TYPE, 240, 250, 0, 1],  # destroyed enemy gate!
                ],
            },
        }
        return p_strict.sight(v, s)

    grid_builds = []
    orig_grid = sit_mod._SoldierGrid

    class _CountingGrid(orig_grid):
        def __init__(self, *args, **kwargs):
            grid_builds.append(len(args[0]) if args else 0)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(sit_mod, "_SoldierGrid", _CountingGrid)
    pic_ai1 = _sight_for_ai(1)
    assert len(grid_builds) == 1, f"Expected 1 _SoldierGrid build in sight(), got {grid_builds}"
    assert pic_ai1["strict_fairness"] is True
    assert pic_ai1["fairness_profile"] == "fair_human_strict"
    # Zero-HP destroyed own gate 20 and enemy gate 22 are excluded; standing own gate 21 kept!
    assert [g["id"] for g in pic_ai1["fortress_gates"]] == [21]
    assert pic_ai1["enemy_fortifications"][1] == []

    pic_ai2 = _sight_for_ai(2)
    assert aims_mod.felt(pic_ai1, 1) == aims_mod.felt(pic_ai2, 1)
    assert aims_mod.Aims().growth(pic_ai1, 1, 8000) == aims_mod.Aims().growth(pic_ai2, 1, 8000)


def test_wave10_3_p02_obs_timestamp_incomplete_evidence_and_direct_hidden_assassin_parity():
    """Astra Wave 10.2 P0.2 blockers (both fairness profiles & both sight() and direct _evaluate_mind()):
    1. Spatial continuity uses the unit-list observation timestamp (`seen["tick"]` / `_obs_tick`)
       while decision cadence stays on `view["tick"]`:
       - view 1200->1208, obs 1202->1209 (dt=7, max_move=4), 5-tile move -> RETAIN emergency!
       - view 1200->1207, obs 1201->1209 (dt=8, max_move=5), 5-tile move -> CLEAR emergency!
    2. Incomplete death evidence NEVER clears emergency:
       - 4 verified corpses + bare `dead_units=[505]` -> RETAIN emergency!
       - Missing live position (`x=None, y=None`) followed by corpse 164 tiles away -> RETAIN emergency!
    3. Direct `_evaluate_mind()` prefilters hidden enemy assassins identically to `Player.sight()`:
       - Assassin crossing from visible `x=123` to hidden `x=124` (dying outside `ASSASSIN_SEEN=20`
         of own soldier at `x=103`) -> BOTH `Player.sight()` AND direct `_evaluate_mind()` RETAIN emergency!"""
    cols = [
        "number",
        "owner",
        "type",
        "x",
        "y",
        "health",
        "state",
        "walk_x",
        "walk_y",
        "melee_target",
    ]
    goods_v = [0] * 14 + [200] + [0] * 9

    def _mk_sight_view(t):
        return {
            "view": facts.MATCH_VIEW,
            "tick": t,
            "map": "Green Haven",
            "seed": 1,
            "players": [
                {
                    "slot": 2,
                    "team": 1,
                    "gold": 200,
                    "population": 16,
                    "housing": 24,
                    "popularity": 7500,
                    "food": 40,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": list(goods_v),
                },
                {
                    "slot": 1,
                    "team": 2,
                    "gold": 200,
                    "population": 16,
                    "housing": 24,
                    "popularity": 7500,
                    "food": 40,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fear": 0,
                    "pop_fair": 0,
                    "goods": list(goods_v),
                },
            ],
            "buildings": {
                f"2:{facts.KEEPS[0]}": 1,
                f"2:{facts.POST_TYPE}": 1,
                f"1:{facts.KEEPS[0]}": 1,
            },
            "units": {
                f"2:{facts.LORD}": 1,
                f"2:{facts.ARCHER}": 1,
                f"1:{facts.LORD}": 1,
                f"1:{facts.ASSASSIN}": 5,
            },
        }

    def _mk_seen(obs_t, rows):
        return {
            "tick": obs_t,
            "units": {"columns": cols, "rows": rows},
            "buildings": {
                "columns": ["number", "owner", "type", "x", "y", "health", "state"],
                "rows": [
                    [10, 2, facts.KEEPS[0], 100, 100, 1000, 1],
                    [11, 1, facts.KEEPS[0], 250, 250, 1000, 1],
                ],
            },
        }

    for fp in ("fair_human_strict", "fair_vs_shc_ai"):
        pack = dataclasses.replace(get_builtin_pack("sovereign"), fairness_profile=fp)

        def _fresh_player(_fp=fp, _pack=pack):
            pl, _ = _make_player(rules=corpus.VANILLA)
            pl.fairness_profile = _fp
            pl._base_fairness_profile = _fp
            pl._bind_mind_pack(_pack, explicit=True)
            pl.home = (100, 100)
            pl.castles = {2: (100, 100), 1: (250, 250)}
            pl.survey = lambda *_a, **_k: None
            return pl

        # 1a. View 1200->1208, unit-list 1202->1209 (dt_obs=7 -> max_move=4), 5-tile move -> RETAIN!
        p_ret = _fresh_player()
        r0 = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            [501, 1, facts.ASSASSIN, 103, 103, 10000, 1, 103, 103, 0],
        ]
        r1_5tiles = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            [501, 1, facts.ASSASSIN, 108, 103, 0, 111, 108, 103, 0],
        ]
        pic_r0 = p_ret.sight(_mk_sight_view(1200), _mk_seen(1202, r0))
        assert pic_r0["mind_decision"].military_intent.action == "emergency_home_defense"
        pic_r1 = p_ret.sight(_mk_sight_view(1208), _mk_seen(1209, r1_5tiles))
        assert pic_r1["mind_decision"].military_intent.action == "emergency_home_defense"
        # Cadence still uses view["tick"] (1215 - 1200 = 15 < 16 stays cached; 1216 re-evaluates!)
        pic_r2 = p_ret.sight(_mk_sight_view(1215), _mk_seen(1220, r0[:2]))
        assert pic_r2["mind_decision"].military_intent.action == "emergency_home_defense"
        pic_r3 = p_ret.sight(_mk_sight_view(1216), _mk_seen(1221, r0[:2]))
        assert pic_r3["mind_decision"].military_intent.action != "emergency_home_defense"

        # 1b. View 1200->1207, unit-list 1201->1209 (dt_obs=8 -> max_move=5), 5-tile move -> CLEAR!
        p_clr = _fresh_player()
        pic_c0 = p_clr.sight(_mk_sight_view(1200), _mk_seen(1201, r0))
        assert pic_c0["mind_decision"].military_intent.action == "emergency_home_defense"
        pic_c1 = p_clr.sight(_mk_sight_view(1207), _mk_seen(1209, r1_5tiles))
        assert pic_c1["mind_decision"].military_intent.action != "emergency_home_defense"

        # 2a. Four verified corpses + bare `dead_units=[505]` -> RETAIN emergency!
        p_bare = _fresh_player()
        own_lord = {
            "nr": 1,
            "owner": 2,
            "type": facts.LORD,
            "x": 100,
            "y": 100,
            "health": 150000,
            "state": 1,
        }
        five_assns = [
            {
                "nr": 501 + i,
                "owner": 1,
                "type": facts.ASSASSIN,
                "x": 103 + i,
                "y": 103,
                "health": 10000,
                "state": 1,
            }
            for i in range(5)
        ]
        pic_b0 = _base_picture(
            p_bare, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bb0 = p_bare._evaluate_mind(_mk_sight_view(1200), pic_b0, [own_lord, *five_assns])
        assert bb0.military_intent.action == "emergency_home_defense"
        four_dead = [dict(a, state=111, health=0, dying=True) for a in five_assns[:4]]
        pic_b1 = _base_picture(
            p_bare, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        pic_b1["dead_units"] = [505]
        bb1 = p_bare._evaluate_mind(_mk_sight_view(1201), pic_b1, [own_lord, *four_dead])
        assert bb1.military_intent.action == "emergency_home_defense"

        # 2b. Missing live position followed by corpse 164 tiles away -> RETAIN emergency!
        p_miss = _fresh_player()
        sword_live = {
            "nr": 505,
            "owner": 1,
            "type": facts.SWORDSMAN,
            "x": 103,
            "y": 103,
            "health": 10000,
            "state": 1,
        }
        pic_m0 = _base_picture(
            p_miss, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bm0 = p_miss._evaluate_mind(_mk_sight_view(1200), pic_m0, [own_lord, sword_live])
        assert bm0.military_intent.action == "emergency_home_defense"
        sword_no_pos = {"nr": 505, "owner": 1, "type": facts.SWORDSMAN, "health": 10000, "state": 1}
        pic_m1 = _base_picture(
            p_miss, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bm1 = p_miss._evaluate_mind(_mk_sight_view(1201), pic_m1, [own_lord, sword_no_pos])
        assert bm1.military_intent.action == "emergency_home_defense"
        sword_far_corpse = {
            "nr": 505,
            "owner": 1,
            "type": facts.SWORDSMAN,
            "x": 267,
            "y": 103,
            "health": 0,
            "state": 111,
            "dying": True,
        }
        pic_m2 = _base_picture(
            p_miss, tick=1202, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bm2 = p_miss._evaluate_mind(_mk_sight_view(1202), pic_m2, [own_lord, sword_far_corpse])
        assert bm2.military_intent.action == "emergency_home_defense"

        # 3. Direct `_evaluate_mind()` vs `Player.sight()` parity on assassin crossing x=123 -> x=124
        # (4 die visibly at x=123 while the 5th dies hidden at x=124, 21 tiles from own archer at x=103
        # and 24 tiles from own lord at x=100 -> BOTH MUST retain emergency; if all 5 die visibly at x=123
        # BOTH MUST clear emergency!).
        p_sig = _fresh_player()
        p_dir = _fresh_player()
        s_rows_0 = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [10, 2, facts.ARCHER, 103, 100, 10000, 1, 103, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            *[[501 + i, 1, facts.ASSASSIN, 123, 100, 10000, 1, 123, 100, 0] for i in range(5)],
        ]
        s_rows_1_hidden = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [10, 2, facts.ARCHER, 103, 100, 10000, 1, 103, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            *[[501 + i, 1, facts.ASSASSIN, 123, 100, 0, 111, 123, 100, 0] for i in range(4)],
            [505, 1, facts.ASSASSIN, 124, 100, 0, 111, 124, 100, 0],
        ]
        ps0 = p_sig.sight(_mk_sight_view(1200), _mk_seen(1200, s_rows_0))
        ps1 = p_sig.sight(_mk_sight_view(1201), _mk_seen(1201, s_rows_1_hidden))
        assert ps0["mind_decision"].military_intent.action == "emergency_home_defense"
        assert ps1["mind_decision"].military_intent.action == "emergency_home_defense"

        own_archer = {
            "nr": 10,
            "owner": 2,
            "type": facts.ARCHER,
            "x": 103,
            "y": 100,
            "health": 10000,
            "state": 1,
        }
        assns_vis_edge = [
            {
                "nr": 501 + i,
                "owner": 1,
                "type": facts.ASSASSIN,
                "x": 123,
                "y": 100,
                "health": 10000,
                "state": 1,
            }
            for i in range(5)
        ]
        assns_4_vis_1_hid = [
            *(dict(a, state=111, health=0, dying=True) for a in assns_vis_edge[:4]),
            {
                "nr": 505,
                "owner": 1,
                "type": facts.ASSASSIN,
                "x": 124,
                "y": 100,
                "health": 0,
                "state": 111,
                "dying": True,
            },
        ]
        pic_d0 = _base_picture(
            p_dir, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bd0 = p_dir._evaluate_mind(
            _mk_sight_view(1200), pic_d0, [own_lord, own_archer, *assns_vis_edge]
        )
        assert bd0.military_intent.action == "emergency_home_defense"
        pic_d1 = _base_picture(
            p_dir, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        bd1 = p_dir._evaluate_mind(
            _mk_sight_view(1201), pic_d1, [own_lord, own_archer, *assns_4_vis_1_hid]
        )
        assert bd1.military_intent.action == "emergency_home_defense"
        assert bd1.military_intent.action == ps1["mind_decision"].military_intent.action

        # Positive control: when all 5 die visibly at x=123, BOTH paths clear emergency immediately!
        p_sig_ok = _fresh_player()
        p_dir_ok = _fresh_player()
        s_rows_1_vis = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [10, 2, facts.ARCHER, 103, 100, 10000, 1, 103, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            *[[501 + i, 1, facts.ASSASSIN, 123, 100, 0, 111, 123, 100, 0] for i in range(5)],
        ]
        assert (
            p_sig_ok.sight(_mk_sight_view(1200), _mk_seen(1200, s_rows_0))[
                "mind_decision"
            ].military_intent.action
            == "emergency_home_defense"
        )
        assert (
            p_sig_ok.sight(_mk_sight_view(1201), _mk_seen(1201, s_rows_1_vis))[
                "mind_decision"
            ].military_intent.action
            != "emergency_home_defense"
        )
        pic_ok0 = _base_picture(
            p_dir_ok, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        assert (
            p_dir_ok._evaluate_mind(
                _mk_sight_view(1200), pic_ok0, [own_lord, own_archer, *assns_vis_edge]
            ).military_intent.action
            == "emergency_home_defense"
        )
        pic_ok1 = _base_picture(
            p_dir_ok, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        all_5_vis_dead = [dict(a, state=111, health=0, dying=True) for a in assns_vis_edge]
        assert (
            p_dir_ok._evaluate_mind(
                _mk_sight_view(1201), pic_ok1, [own_lord, own_archer, *all_5_vis_dead]
            ).military_intent.action
            != "emergency_home_defense"
        )

        # 4. Astra Wave 10.3 Gap #1: Partial `view["players"]` omitting previously tracked enemy 1
        # MUST fail closed for hidden assassin corpses at x=124 across raw rows, `_verified_dead_meta`,
        # AND `Player.sight()`!
        v_partial_1201 = _mk_sight_view(1201)
        v_partial_1201["players"] = [
            p_row for p_row in v_partial_1201["players"] if p_row["slot"] == 2
        ]

        # 4a. Direct raw rows with enemy omitted from view["players"]
        p_part_raw = _fresh_player()
        pic_pr0 = _base_picture(
            p_part_raw, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        assert (
            p_part_raw._evaluate_mind(
                _mk_sight_view(1200), pic_pr0, [own_lord, own_archer, *assns_vis_edge]
            ).military_intent.action
            == "emergency_home_defense"
        )
        pic_pr1 = _base_picture(
            p_part_raw, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        assert (
            p_part_raw._evaluate_mind(
                v_partial_1201, pic_pr1, [own_lord, own_archer, *assns_4_vis_1_hid]
            ).military_intent.action
            == "emergency_home_defense"
        )

        # 4b. Direct `_verified_dead_meta` with enemy omitted from view["players"]
        p_part_meta = _fresh_player()
        pic_pm0 = _base_picture(
            p_part_meta, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        assert (
            p_part_meta._evaluate_mind(
                _mk_sight_view(1200), pic_pm0, [own_lord, own_archer, *assns_vis_edge]
            ).military_intent.action
            == "emergency_home_defense"
        )
        pic_pm1 = _base_picture(
            p_part_meta, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        pic_pm1["_verified_dead_meta"] = {
            **{501 + i: (1, facts.ASSASSIN, (123, 100)) for i in range(4)},
            505: (1, facts.ASSASSIN, (124, 100)),
        }
        assert (
            p_part_meta._evaluate_mind(
                v_partial_1201, pic_pm1, [own_lord, own_archer]
            ).military_intent.action
            == "emergency_home_defense"
        )

        # 4c. `Player.sight()` with partial `view["players"]` omitting enemy 1
        p_part_sig = _fresh_player()
        assert (
            p_part_sig.sight(_mk_sight_view(1200), _mk_seen(1200, s_rows_0))[
                "mind_decision"
            ].military_intent.action
            == "emergency_home_defense"
        )
        assert (
            p_part_sig.sight(v_partial_1201, _mk_seen(1201, s_rows_1_hidden))[
                "mind_decision"
            ].military_intent.action
            == "emergency_home_defense"
        )

        # 5. Astra Wave 10.3 Gap #2: Null coordinates (`x=None, y=None`) in synthetic `Player.sight()`
        # snapshots MUST NEVER raise `TypeError` (watch.py, situation.py, run.py) and MUST retain emergency!
        p_null = _fresh_player()
        null_rows_0 = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            [505, 1, facts.SWORDSMAN, 103, 103, 10000, 1, 103, 103, 0],
            [506, 1, facts.ASSASSIN, 104, 103, 10000, 1, 104, 103, 0],
        ]
        null_rows_1 = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            [505, 1, facts.SWORDSMAN, None, None, 10000, 1, 103, 103, 0],
            [506, 1, facts.ASSASSIN, None, None, 0, 111, 104, 103, 0],
            [507, 1, facts.PEASANT, None, None, 5000, 1, 105, 105, 0],
        ]
        null_rows_2 = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [2, 1, facts.LORD, 250, 250, 150000, 1, 250, 250, 0],
            [505, 1, facts.SWORDSMAN, 267, 103, 0, 111, 267, 103, 0],
            [506, 1, facts.ASSASSIN, 104, 103, 0, 111, 104, 103, 0],
        ]
        assert (
            p_null.sight(_mk_sight_view(1200), _mk_seen(1200, null_rows_0))[
                "mind_decision"
            ].military_intent.action
            == "emergency_home_defense"
        )
        assert (
            p_null.sight(_mk_sight_view(1201), _mk_seen(1201, null_rows_1))[
                "mind_decision"
            ].military_intent.action
            == "emergency_home_defense"
        )
        assert (
            p_null.sight(_mk_sight_view(1202), _mk_seen(1202, null_rows_2))[
                "mind_decision"
            ].military_intent.action
            == "emergency_home_defense"
        )

        # 6. Astra Wave 10.4 direct-call gap: `_VisibleUnits.living()` paired with independently
        # supplied hidden `_verified_dead_meta` (even with enemy omitted from `view["players"]`)
        # MUST validate metadata against the cached `_SoldierGrid` (zero extra grid builds!) and
        # retain `emergency_home_defense`!
        p_vis_meta = _fresh_player()
        vis_0 = run.situation.visible_units(
            _mk_sight_view(1200), [own_lord, own_archer, *assns_vis_edge], 2
        )
        assert isinstance(vis_0, run.situation._VisibleUnits)
        pic_vm0 = _base_picture(
            p_vis_meta, tick=1200, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        assert (
            p_vis_meta._evaluate_mind(
                _mk_sight_view(1200), pic_vm0, vis_0.living()
            ).military_intent.action
            == "emergency_home_defense"
        )
        vis_1 = run.situation.visible_units(
            v_partial_1201, [own_lord, own_archer, *assns_4_vis_1_hid], 2
        )
        assert isinstance(vis_1, run.situation._VisibleUnits)
        pic_vm1 = _base_picture(
            p_vis_meta, tick=1201, home=(100, 100), keeps={2: (100, 100), 1: (250, 250)}
        )
        pic_vm1["_verified_dead_meta"] = {
            **{501 + i: (1, facts.ASSASSIN, (123, 100)) for i in range(4)},
            505: (1, facts.ASSASSIN, (124, 100)),
        }
        assert (
            p_vis_meta._evaluate_mind(
                v_partial_1201, pic_vm1, vis_1.living()
            ).military_intent.action
            == "emergency_home_defense"
        )

        # 7. Opus Wave 10.4 non-blocking follow-up: visible dying enemy LORD, CATAPULT, TREBUCHET,
        # BATTERING_RAM, BALLISTA, and MANGONEL in `Player.sight()` MUST NEVER raise FileNotFoundError
        # inside `takings.unit_replacement_cost()` (dead `_load_units()` removed), while priced kills
        # in the same snapshot still credit cleanly!
        for special_kind in (
            facts.LORD,
            facts.CATAPULT,
            facts.TREBUCHET,
            facts.BATTERING_RAM,
            facts.BALLISTA,
            facts.MANGONEL,
        ):
            assert run.takings.unit_replacement_cost(special_kind, rules=corpus.VANILLA) == 0.0
            assert run.takings.unit_replacement_cost(special_kind, rules=None) == 0.0
        assert run.takings.unit_replacement_cost(facts.SWORDSMAN, rules=None) > 0.0
        p_dead_special = _fresh_player()
        p_dead_special.council._campaign_state = SimpleNamespace(
            mode="harass", target=1, unit_ids=frozenset({601})
        )
        special_dead_rows = [
            [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
            [601, 2, facts.HORSE_ARCHER, 142, 100, 8000, 1, 142, 100, 0],
            [2, 1, facts.LORD, 250, 250, 0, 111, 250, 250, 0],
            [520, 1, facts.CATAPULT, 140, 100, 0, 111, 140, 100, 0],
            [521, 1, facts.TREBUCHET, 141, 100, 0, 111, 141, 100, 0],
            [522, 1, facts.BATTERING_RAM, 142, 100, 0, 111, 142, 100, 0],
            [523, 1, facts.BALLISTA, 143, 100, 0, 111, 143, 100, 0],
            [524, 1, facts.MANGONEL, 144, 100, 0, 111, 144, 100, 0],
            [525, 1, facts.SWORDSMAN, 145, 100, 0, 111, 145, 100, 0],
        ]
        pic_spec = p_dead_special.sight(_mk_sight_view(1200), _mk_seen(1200, special_dead_rows))
        assert pic_spec["mind_decision"] is not None
        assert p_dead_special.takings.telemetry["soldier_kills"] == 1
