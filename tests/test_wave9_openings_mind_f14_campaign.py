"""Wave 9 Lane 9B regression suite:
1. F14 seen-only assassins (sighting, fog retention, reappearance, death/slot-reuse/UID retirement,
   epoch/rewind reset, human == AI equality under fair_human_strict & fair_vs_shc_ai).
2. 0k / 2k / 3k / 10k openings on BOTH Vanilla 1.41 and Ascension 1.2.0 (0g/25g/49g/70g Ascension
   stall fix, Vanilla + 10k opening_plan parity, target_rations/target_popularity/buy_variety_foods
   live wiring, 10k 1v1 Mind recruit cap scaling).
3. Mind -> Hand intent loop & live `_build_mind_context` contract tests proving every newly wired
   knob changes real Hand execution.
4. Campaign arrival synchronization staging gate, 2v2 shared campaign target (team-isolated), and
   1vMany coalition awareness in `decision.py` & `army.py`.
5. Hot-tick perf fixes: `fight_for_rules` weakref O(1) cache + GC cleanup, siege tent/engine lookup
   dicts, and `(map_revision, seed_tile)` connected road reachability cache preserving detour routes.
"""

from __future__ import annotations

import copy
import dataclasses
import gc
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

import ai.corpus as corpus
import ai.run as run
from ai import facts
from ai.brain import army, economy, growth, roads, works
from ai.mind.decision import EngineBridgeConfig, MindEngine
from ai.mind.profile import load_all_personalities, validate_pack
from ai.observe.seat_view import build_seat_view

REPO = Path(__file__).resolve().parent.parent
ASCENSION_JSON = corpus.CANONICAL_ASCENSION_PRESET_PATH


def _ascension_rules():
    if ASCENSION_JSON.is_file():
        return corpus.from_rebalancer_file(str(ASCENSION_JSON))
    # Valid rebalancer-1.1.9 schema fallback if the preset file is explicitly absent/monkeypatched
    return corpus.from_rebalancer_json(
        {
            "buildings": {
                "Hovel": {"cost": [5, 0, 0, 0, 0]},
                "Woodcutter hut": {"cost": [5, 0, 0, 0, 0]},
                "Mercenary post": {"cost": [0, 0, 0, 0, 50]},
                "Marketplace": {"cost": [0, 0, 0, 0, 0]},
                "Dairy farm": {"cost": [7, 0, 0, 0, 15]},
                "Apple farm": {"cost": [3, 0, 0, 0, 15]},
                "Chapel": {"cost": [0, 10, 0, 0, 75]},
            },
            "resources": {
                "Wood": {"buy": 15},
                "Stone": {"buy": 70, "sell": 35, "skirmishBonus": False},
                "Iron": {"buy": 270, "sell": 135, "baseDelivery": 2, "skirmishBonus": False},
                "Cheese": {"buy": 55, "sell": 30, "baseDelivery": 4},
                "Fruit": {"buy": 40, "sell": 15},
            },
            "units": {
                "Arabian archer": {"goldCost": 60, "health": 15000},
                "Arabian swordsman": {"goldCost": 140, "health": 42000},
            },
        },
        base=corpus.VANILLA,
        name="synthetic_ascension_120",
        strict=True,
    )


def _load_table():
    table = {}
    for bid, code in corpus.schema.BUILDING_CODE_BY_ID.items():
        table[code] = {"mapper": bid, "b": 4, "laufzeit": bid, "name": code}
    # Ensure canonical sizes for key buildings used in geometry checks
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
    return table


class _StubHands:
    """Minimal recording Hands stub for targeted Player unit tests."""

    def __init__(self, slot: int = 2):
        self.slot = slot
        self.tick = 0
        self.levels: list[tuple[int, int]] = []
        self.buys: list[tuple[int, int]] = []
        self.sales: list[int] = []
        self.walls_sent: list[tuple] = []
        self.moat_marks: list[list] = []
        self.construct_calls: list[tuple[list[int], int]] = []
        self.man_calls: list[tuple[list[int], int]] = []
        self.orders_sent: list[list] = []
        self.stopped = None

    def set_level(self, cmd, level):
        self.levels.append((cmd, level))
        return True

    def buy(self, ware, lots=1):
        self.buys.append((ware, lots))
        return lots

    def sell(self, ware):
        self.sales.append(ware)
        return True

    def wall(self, a, b, size):
        self.walls_sent.append((a, b, size))
        return True

    def walls(self, _read, _low, _high):
        return set()

    def mark_moat(self, strokes):
        self.moat_marks.append(list(strokes))
        return True

    def construct_siege(self, eng_ids, tent_nr):
        self.construct_calls.append((list(eng_ids), int(tent_nr)))
        return True

    def man_siege(self, eng_ids, engine_nr):
        self.man_calls.append((list(eng_ids), int(engine_nr)))
        return True

    def order(self, orders):
        self.orders_sent.append(list(orders))
        return [run.hands.Told("queued", (100, 100), 1) for _ in orders]

    @staticmethod
    def square(middle, reach):
        return {
            "x0": max(0, middle[0] - reach),
            "y0": max(0, middle[1] - reach),
            "x1": min(399, middle[0] + reach),
            "y1": min(399, middle[1] + reach),
        }


def _make_player(
    *,
    slot: int = 2,
    rules=None,
    pack=None,
    engine_config=None,
):
    table = _load_table()
    said: list[str] = []
    p = run.Player(
        lambda _cmds: ["OK"],
        table,
        lambda _name: "",
        said.append,
        slot=slot,
        rules=rules,
        probe_rules=False,
        engine_config=engine_config,
    )
    p.slot = slot
    p.home = (100, 100)
    p.hands = _StubHands(slot)
    p.sat = True
    # Populate live prices and building costs from active ruleset
    for code, b_id in p.types.items():
        if b_id in p.rules.building_costs:
            w, st, ir, pi, g = p.rules.building_cost(b_id)
            p.price[code] = {"wood": w, "stone": st, "iron": ir, "pitch": pi, "gold": g}
            p.cost[code] = w
    p.prices = {w: p.rules.sell_unit_price(w) for w in range(1, 25)}
    p.buying = {w: p.rules.buy_unit_price(w) for w in range(1, 25)}
    p.deposits = {"stone": [(110, 110)], "iron": [(115, 115)]}
    p.trees = [(105, 105)]
    if pack is not None:
        p._bind_mind_pack(pack, slot=slot)
    return p, said


def _basic_view(
    *,
    tick: int = 100,
    slot: int = 2,
    gold: int = 2000,
    wood: int = 100,
    stone: int = 50,
    food: int = 40,
    population: int = 8,
    housing: int = 10,
    popularity: int = 7500,
    tax_level: int = 3,
    rations: int = 2,
    buildings: dict[str, int] | None = None,
    units: dict[str, int] | None = None,
    enemy_entry: int = -1,
    enemy_ai_type: int = 14,
    enemy_current_ai: int = 13,
    enemy_team: int = 2,
    own_team: int = 1,
):
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = wood
    goods[facts.EYE_GOODS_INDEX["STONE"]] = stone
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = food
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    blds = dict(buildings or {f"{slot}:19": 1, f"{slot}:26": 1, f"{slot}:8": 1, "1:8": 1})
    blds.setdefault(f"{slot}:20", 1)
    blds.setdefault("1:20", 1)
    return {
        "view": run.MATCH_VIEW,
        "tick": tick,
        "seed": 42,
        "map": "TestMap",
        "buildings": blds,
        "units": dict(units or {f"{slot}:1": 8, f"{slot}:55": 1, "1:55": 1}),
        "players": [
            {
                "slot": slot,
                "team": own_team,
                "human_entry": 1,
                "ai_type": 0,
                "current_ai": 16,
                "population": population,
                "housing": housing,
                "popularity": popularity,
                "tax_level": tax_level,
                "rations": rations,
                "food": food,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "goods": goods,
            },
            {
                "slot": 1,
                "team": enemy_team,
                "human_entry": enemy_entry,
                "ai_type": enemy_ai_type,
                "current_ai": enemy_current_ai,
                "population": 10,
                "housing": 16,
                "popularity": 7500,
                "tax_level": 3,
                "rations": 2,
                "food": 30,
                "goods": [0] * 24,
            },
        ],
    }


def _pack_with(base_id: str = "sovereign", **overrides):
    raw = copy.deepcopy(load_all_personalities()[base_id].to_dict())
    for section, vals in overrides.items():
        if isinstance(vals, dict) and isinstance(raw.get(section), dict):
            raw[section].update(vals)
        else:
            raw[section] = vals
    return validate_pack(raw)


# ===========================================================================
# 1. F14 Seen-Only Assassins
# ===========================================================================


def test_f14_sighting_fog_retention_blind_and_reappearance_no_double_count():
    p, _ = _make_player(slot=2)
    v = _basic_view(tick=100)
    own_s = {"nr": 10, "owner": 2, "type": facts.ARAB_SWORDSMAN, "x": 100, "y": 100}
    a1 = {"nr": 90, "owner": 1, "type": facts.ASSASSIN, "x": 105, "y": 100}
    a2 = {"nr": 91, "owner": 1, "type": facts.ASSASSIN, "x": 115, "y": 100}
    a2_fog = {"nr": 91, "owner": 1, "type": facts.ASSASSIN, "x": 145, "y": 100}  # dist 45 > 20

    pic1 = {
        "tick": 100,
        "blind": False,
        "enemies": [1],
        "allies": [],
        "keeps": {1: (250, 250), 2: (100, 100)},
        "hostile": {90: (105, 100), 91: (115, 100)},
        "lord_tiles": {},
        "positions": {10: (100, 100)},
    }
    vis1 = run.situation.visible_units(v, [own_s, a1, a2], 2)
    p.see_fall(pic1, vis1)
    res1 = p.his_assassins(v, pic1)
    assert res1[1] == army.strike.aims.Unseen(2, 2, math.inf)
    assert p.his_met[1] == 2 and p.his_fell == {}

    # Tick 140: a2 walks into fog -> visibility gate strips a2 -> MUST NOT be treated as dead!
    pic2 = dict(pic1, tick=140, hostile={90: (105, 100)})
    vis2 = run.situation.visible_units(v, [own_s, a1, a2_fog], 2)
    assert [u["nr"] for u in vis2] == [10, 90]
    p.see_fall(pic2, vis2)
    res2 = p.his_assassins(v, pic2)
    assert res2[1] == army.strike.aims.Unseen(2, 2, math.inf)
    assert p.his_fell == {}

    # Tick 180: blind observation -> retained intact!
    pic3 = dict(pic1, tick=180, blind=True, hostile={})
    p.see_fall(pic3, None)
    assert p.his_assassins(v, pic3)[1].all == 2

    # Tick 220: a2 reappears in sight -> NOT double-counted!
    pic4 = dict(pic1, tick=220, hostile={90: (105, 100), 91: (115, 100)})
    vis4 = run.situation.visible_units(v, [own_s, a1, a2], 2)
    p.see_fall(pic4, vis4)
    assert p.his_assassins(v, pic4)[1].all == 2
    assert p.his_met[1] == 2


def test_f14_retirement_on_observable_death_slot_reuse_and_uid_change():
    p, _ = _make_player(slot=2)
    v = _basic_view(tick=100)
    pic = {
        "tick": 100,
        "blind": False,
        "enemies": [1],
        "allies": [],
        "keeps": {1: (250, 250), 2: (100, 100)},
        "hostile": {},
        "lord_tiles": {},
        "positions": {10: (100, 100)},
    }
    own_s = {"nr": 10, "owner": 2, "type": facts.ARAB_SWORDSMAN, "x": 100, "y": 100}
    a1 = {"nr": 90, "owner": 1, "type": facts.ASSASSIN, "x": 105, "y": 100, "uid": 1001}
    a2 = {"nr": 91, "owner": 1, "type": facts.ASSASSIN, "x": 106, "y": 100, "uid": 1002}
    a3 = {"nr": 92, "owner": 1, "type": facts.ASSASSIN, "x": 107, "y": 100, "uid": 1003}
    p.see_fall(pic, [own_s, a1, a2, a3])
    assert p.his_assassins(v, pic)[1].all == 3

    # 1. Observable death (`health == 0` / death state 111) retires a1!
    a1_dead = dict(a1, state=111, health=0)
    p.see_fall(dict(pic, tick=140), [own_s, a1_dead, a2, a3])
    assert p.his_assassins(v, dict(pic, tick=140))[1].all == 2
    assert p.his_fell[1] == 1

    # 2. Confirmed slot reuse with different type (slot 91 is now an Archer) retires a2!
    slot91_archer = {"nr": 91, "owner": 1, "type": facts.ARAB_ARCHER, "x": 106, "y": 100}
    p.see_fall(dict(pic, tick=180), [own_s, slot91_archer, a3])
    assert p.his_assassins(v, dict(pic, tick=180))[1].all == 1
    assert p.his_fell[1] == 2

    # 3. Confirmed slot reuse with different UID (slot 92 now holds a brand-new assassin UID 2003!)
    a3_new_uid = {"nr": 92, "owner": 1, "type": facts.ASSASSIN, "x": 107, "y": 100, "uid": 2003}
    p.see_fall(dict(pic, tick=220), [own_s, a3_new_uid])
    assert p.his_assassins(v, dict(pic, tick=220))[1].all == 1
    assert p.his_fell[1] == 3
    assert p.his_met[1] == 4


def test_f14_epoch_reset_and_tick_rewind_wipe_tracked_assassins():
    p, _ = _make_player(slot=2)
    v = _basic_view(tick=500)
    pic = {
        "tick": 500,
        "blind": False,
        "enemies": [1],
        "allies": [],
        "keeps": {1: (250, 250), 2: (100, 100)},
        "hostile": {},
        "lord_tiles": {},
        "positions": {10: (100, 100)},
    }
    a1 = {"nr": 90, "owner": 1, "type": facts.ASSASSIN, "x": 105, "y": 100}
    p.see_fall(pic, [a1])
    assert p.his_assassins(v, pic)[1].all == 1

    # Tick rewind wipes all future seen-assassin state!
    pic_rewind = dict(pic, tick=200)
    p.see_fall(pic_rewind, [])
    assert p.his_assassins(v, pic_rewind)[1].all == 0
    assert p.his_known == {} and p.his_met == {}

    # Re-seed, then increment _load_epoch -> epoch reset wipes cleanly!
    p.see_fall(dict(pic, tick=300), [a1])
    assert p.his_assassins(v, dict(pic, tick=300))[1].all == 1
    p._load_epoch += 1
    assert p.his_assassins(v, dict(pic, tick=350))[1].all == 0
    assert p.his_known == {}


@pytest.mark.parametrize("fp", ["fair_human_strict", "fair_vs_shc_ai"])
def test_f14_human_equals_computer_lord_under_both_fairness_profiles(fp):
    cfg = EngineBridgeConfig(enabled=True, fairness_profile=fp)
    p_human, _ = _make_player(slot=2, engine_config=cfg)
    p_nizar, _ = _make_player(slot=2, engine_config=cfg)
    p_snake, _ = _make_player(slot=2, engine_config=cfg)
    for pl in (p_human, p_nizar, p_snake):
        pl.had = {facts.ASSASSIN: 25}  # own recruits MUST NEVER leak into enemy estimate!

    v_human = _basic_view(tick=300, enemy_entry=1, enemy_ai_type=0, enemy_current_ai=0)
    v_nizar = _basic_view(tick=300, enemy_entry=-1, enemy_ai_type=14, enemy_current_ai=13)
    v_snake = _basic_view(tick=300, enemy_entry=-1, enemy_ai_type=3, enemy_current_ai=2)
    pic = {
        "tick": 300,
        "enemies": [1],
        "allies": [],
        "lord_tiles": {},
        "positions": {},
        "kinds": {},
    }

    # Unseen -> identical 0 with most=inf regardless of AI file limits (upstream removed per-lord
    # "assassins" table from fight.json; even if injected, his_assassins MUST ignore it!).
    had_assassins_key = "assassins" in army.FIGHT
    orig_assassins = dict(army.FIGHT["assassins"]) if had_assassins_key else None
    try:
        army.FIGHT.setdefault("assassins", {})[13] = 40
        r_h = p_human.his_assassins(v_human, pic)[1]
        r_n = p_nizar.his_assassins(v_nizar, pic)[1]
        r_s = p_snake.his_assassins(v_snake, pic)[1]
        assert r_h == r_n == r_s == army.strike.aims.Unseen(0, 0, math.inf)

        # Sight 4 enemy assassins -> still identical (4, 4, inf) for human, Nizar, and Snake!
        vis_4 = [
            {"nr": 90 + i, "owner": 1, "type": facts.ASSASSIN, "x": 105 + i, "y": 100}
            for i in range(4)
        ]
        for pl, vw in ((p_human, v_human), (p_nizar, v_nizar), (p_snake, v_snake)):
            pl.see_fall(pic, vis_4)
            assert pl.his_assassins(vw, pic)[1] == army.strike.aims.Unseen(4, 4, math.inf)
    finally:
        if had_assassins_key and orig_assassins is not None:
            army.FIGHT["assassins"] = orig_assassins
        else:
            army.FIGHT.pop("assassins", None)


# ===========================================================================
# 2. 0k / 2k / 3k / 10k Openings (Vanilla & Ascension) + 10k 1v1 Recruit Cap
# ===========================================================================


@pytest.mark.parametrize("gold_now", [0, 25, 49, 70])
def test_ascension_0k_stall_fix_never_blocks_farms_on_50g_mercenary_post(gold_now):
    asc = _ascension_rules()
    p, _ = _make_player(slot=2, rules=asc)
    post_gold = asc.building_cost(corpus.schema.BT_MERCENARYPOST)[4]
    assert post_gold == 50

    have = {
        growth.MARKET: 1,
        growth.GRANARY: 1,
        growth.HUT: 6,
        growth.HOVEL: 3,
        works.DAIRY_FARM: 0,
        economy.POST: 0,
    }
    s = {"wood": 30, "population": 10, "housing": 34, "peasants": 4, "open_jobs": 0, "have": have}
    pic = {
        "tick": 120,
        "gold": gold_now,
        "wood": 30,
        "stone": 0,
        "food": 10,
        "population": 10,
        "housing": 34,
        "popularity": 75.0,
        "rations": 2,
        "goods": {works.WOOD: 30, works.STONE: 0},
        "buildings": {p.types[k]: v for k, v in have.items() if k in p.types},
        "means": {"gold": gold_now},
        "approaching": {},
        "threats": {},
    }
    code, _, _ = p.grows(pic, s, 120, work=(works.DAIRY_FARM, works.CHEESE, "worth"))
    if gold_now == 0:
        # 0g cannot afford 15g farm or 50g post -> must NOT return unaffordable BT_MERCENARYPOST
        assert code != economy.POST
    else:
        # At 25g, 49g, and 70g (with < 2 farms and no imminent attack) builds Dairy Farm, NEVER stalls on Post!
        assert code == works.DAIRY_FARM, f"Expected BT_DAIRYFARM at {gold_now}g, got {code}"

    # Once 2 food farms stand and gold >= 50g, Mercenary Post IS placed cleanly!
    have_2farms = dict(have, **{works.DAIRY_FARM: 2})
    s2 = dict(s, have=have_2farms)
    pic_70 = dict(pic, gold=70, means={"gold": 70})
    code_after, _, _ = p.grows(pic_70, s2, 200, work=None)
    assert code_after == economy.POST

    # Under imminent home attack with gold >= 50g, Mercenary Post preempts even with < 2 farms!
    pic_attack = dict(pic, gold=70, approaching={1: 6})
    code_emerg, _, _ = p.grows(pic_attack, s, 200, work=None)
    assert code_emerg == economy.POST


@pytest.mark.parametrize("start_gold", [0, 2000, 3000, 10000])
def test_opening_plan_all_gold_tiers_vanilla_and_ascension(start_gold):
    asc = _ascension_rules()
    for name, ruleset in (("vanilla", corpus.VANILLA), ("ascension", asc)):
        plan = growth.opening_plan(ruleset, start_gold=start_gold)
        assert plan["wood_deadlock"] is False, (name, start_gold)
        assert plan["peasant_ramp_ready"] is True, (name, start_gold)
        if start_gold >= 8000:
            assert plan["target_rations"] == 4
            assert plan["target_popularity"] == 100
            assert plan["buy_variety_foods"] is True
            assert plan["counts"].get(growth.HOVEL, 0) >= 6
        elif start_gold >= 3000:
            assert plan["target_rations"] == 3


def test_vanilla_10k_opening_parity_wires_rations_popularity_and_variety_foods():
    p, _ = _make_player(slot=2, rules=corpus.VANILLA)
    v = _basic_view(
        tick=20,
        gold=10000,
        wood=100,
        stone=50,
        food=40,
        population=8,
        housing=10,
        popularity=5500,
        tax_level=3,
        rations=2,
        buildings={"2:19": 1, "2:26": 1, "2:20": 1, "1:20": 1},
    )
    pic = {
        "tick": 20,
        "gold": 10000,
        "wood": 100,
        "stone": 50,
        "food": 40,
        "population": 8,
        "housing": 10,
        "popularity": 55.0,
        "weekly_change_without_tax": 2.0,
        "food_part": 0.0,
        "ale": 0.0,
        "tax_level": 3,
        "rations": 2,
        "blind": False,
        "goods": {works.WOOD: 100, works.STONE: 50, works.FRUIT: 40},
        "buildings": {19: 1, 26: 1, 20: 1},
        "enemies": [1],
        "means": {"gold": 10000},
        "home": (100, 100),
        "positions": {},
        "kinds": {},
        "home_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "threats": {},
        "approaching": {},
        "field_most": {},
        "keeps": {1: (260, 260), 2: (100, 100)},
    }
    # 1. opening_plan active on Vanilla 10k!
    s = economy.counted(dict(pic, waiting_peasants=8), v, 2, p.types)
    first_step = p.next_of_opening(s, 20, picture=pic)
    assert p.opening_strategy is not None
    assert p.opening_strategy["target_rations"] == 4
    assert p.opening_strategy["target_popularity"] == 100
    assert p.opening_strategy["buy_variety_foods"] is True
    assert first_step == growth.HOVEL  # housing 10 - pop 8 < 5 -> hovel ramp first

    # 2. books() + provide() wire target_rations=4 & keep tax neutral while pop < target_popularity=100!
    p.books(v, pic)
    assert p.rations == 4
    p.provide(v, pic)
    assert (run.hands.RATIONS, 4) in p.hands.levels
    # Popularity 55 < 100 while growing -> must NOT raise tax!
    assert not any(cmd == run.hands.TAX and lvl > 3 for cmd, lvl in p.hands.levels)

    # 3. supply() executes buy_variety_foods on Vanilla 10k (not restricted to non-Vanilla)!
    p.supply(v, pic)
    bought_wares = [w for w, _ in p.hands.buys]
    assert any(w in works.FOOD and w != works.FRUIT for w in bought_wares), bought_wares


def test_10k_1v1_mind_recruit_cap_scales_with_gold_and_income():
    pack = _pack_with("sovereign")
    p, _ = _make_player(slot=2, pack=pack)

    cap_0k = p._mind_army_cap(n_enemies=1, gold=0, income_per_tick=0.0)
    cap_2k = p._mind_army_cap(n_enemies=1, gold=2000, income_per_tick=0.2)
    cap_5k = p._mind_army_cap(n_enemies=1, gold=5000, income_per_tick=1.0)
    cap_10k = p._mind_army_cap(n_enemies=1, gold=10000, income_per_tick=1.5)
    assert cap_0k == 64
    assert cap_2k == 64
    assert 90 <= cap_5k <= 140
    assert 160 <= cap_10k <= 220

    # Live _allocate_mind_force_plan at 70 standing troops in 1v1:
    # Refuses at 2k gold (cap=64), recruits decisively at 10k gold (cap >= 170)!
    bundle = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="focused_strike:mobile_skirmish",
            params={"primary_role": "mobile_skirmish", "commit_attack": True},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    pic_base = {
        "tick": 1500,
        "gold": 2000,
        "wood": 80,
        "buildings": {army.POST_TYPE: 1, economy.MARKET_TYPE: 1, 3: 6},
        "enemies": [1],
        "means": {"income": 0.2},
        "threats": {},
        "approaching": {},
        "field_most": {},
        "keeps": {1: (250, 250), 2: (100, 100)},
        "home": (100, 100),
        "positions": {},
        "kinds": {},
        "home_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
    }
    have_70 = {facts.HORSE_ARCHER: 70}
    reck_2k = dict(pic_base, strike_peasants=10, unit_prices=p._live_unit_prices())
    res_2k = p._allocate_mind_force_plan(
        tick=1500,
        picture=pic_base,
        reckoned=reck_2k,
        mind_bundle=bundle,
        live_fight=army.FIGHT,
        wanted=None,
        quick=False,
        free=10,
        fire=10,
        gold=2000,
        have=have_70,
        standing_combat=70,
        n_enemies=1,
    )
    assert res_2k is None
    assert p.last_mind_force_refusal["reason"] == "army_cap_reached"

    pic_10k = dict(pic_base, gold=10000, means={"income": 1.5})
    reck_10k = dict(pic_10k, strike_peasants=10, unit_prices=p._live_unit_prices())
    res_10k = p._allocate_mind_force_plan(
        tick=1500,
        picture=pic_10k,
        reckoned=reck_10k,
        mind_bundle=bundle,
        live_fight=army.FIGHT,
        wanted=None,
        quick=False,
        free=10,
        fire=10,
        gold=10000,
        have=have_70,
        standing_combat=70,
        n_enemies=1,
    )
    assert res_10k is not None
    assert res_10k[1] >= 1


# ===========================================================================
# 3. Close Mind -> Hand Intent Loop & Live `_build_mind_context`
# ===========================================================================


def test_live_build_mind_context_real_wood_burn_payback_perimeter_and_granary():
    asc = _ascension_rules()
    pack = _pack_with("sovereign", economy={"payback_max_months": 8})
    p, _ = _make_player(slot=2, rules=asc, pack=pack)
    p.wood_most = 45
    p.stores = [(104, 104)]
    p.own_tiles = [(95, 95), (112, 112)]
    p.ring_whole = False
    p.known = {works.WOOD: 22.0, works.CHEESE: 26.0, works.FRUIT: 18.0}

    pic = {
        "tick": 400,
        "home": (100, 100),
        "enemies": [1],
        "allies": [],
        "threats": {},
        "lords_health": {},
        "buildings": {p.types[growth.GRANARY]: 1, p.types[growth.HUT]: 3},
        "fortress_towers": [],
        "critical_job_vacancies": 0,
    }
    ctx = p._build_mind_context(pic)
    assert ctx.monthly_wood_burn == pytest.approx(45.0)
    # Real hut/dairy payback (~1-3 months), NOT hardcoded 12.0m (which would fail payback_max_months=8!)
    assert 0.5 <= ctx.candidate_eco_payback_months < 6.0
    assert ctx.granary_exposed is True
    assert ctx.castle_perimeter_tiles != 180
    assert ctx.unit_gold_costs[facts.ARAB_SWORDSMAN] == asc.unit_gold_cost[facts.ARAB_SWORDSMAN]

    # When granary ring is whole -> granary_exposed flips False!
    p.ring_whole = True
    ctx_walled = p._build_mind_context(pic)
    assert ctx_walled.granary_exposed is False

    # When yields collapse -> marginal payback rises sharply (> 12m)!
    p.settled = True
    p.known = dict.fromkeys(p.active_chains(), 0.5)
    p.sums = {w: [0.5] for w in p.active_chains()}
    ctx_poor = p._build_mind_context(
        dict(
            pic,
            buildings={
                p.types[growth.GRANARY]: 1,
                p.types[growth.HUT]: 10,
                p.types[works.DAIRY_FARM]: 6,
            },
        )
    )
    assert ctx_poor.candidate_eco_payback_months > 12.0


def test_mind_fear_targets_and_planned_assault_change_evaluate_fear():
    asc = _ascension_rules()
    pack_peace_eco = _pack_with(
        "eco_boomer",
        economy={"fear_factor_eco_target": -5, "fear_factor_combat_target": 5},
    )
    pack_neutral = _pack_with(
        "eco_boomer",
        economy={"fear_factor_eco_target": 0, "fear_factor_combat_target": 0},
    )
    p_eco, _ = _make_player(slot=2, rules=asc, pack=pack_peace_eco)
    p_neu, _ = _make_player(slot=2, rules=asc, pack=pack_neutral)
    p_eco.growing = False
    p_neu.growing = False

    pic_peace = {
        "population": 40,
        "popularity": 98.0,
        "weekly_change_without_tax": 6.0,
        "fear_level": 0,
        "pop_fear": 0.0,
        "approaching": {},
        "hostile": {},
        "home": (100, 100),
        "positions": {},
        "kinds": {},
        "home_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "threats": {},
        "field_most": {},
        "keeps": {1: (260, 260), 2: (100, 100)},
    }
    plan_eco = p_eco.evaluate_fear(pic_peace)
    plan_neu = p_neu.evaluate_fear(pic_peace)
    assert (
        plan_eco["level"] == -5
        and plan_eco["delta_objects"] > 0
        and plan_eco["building_code"] is not None
    )
    assert plan_neu["level"] == 0 and plan_neu["delta_objects"] == 0

    # Own planned assault (`commit_attack=True` / active campaign) pivots fear to war_target (+5)!
    p_eco.mind_decision = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="focused_strike:ranged_dps", params={"commit_attack": True}
        ),
    )
    plan_war = p_eco.evaluate_fear(pic_peace)
    assert plan_war["level"] == 5 and plan_war["in_war"] is True and plan_war["delta_objects"] > 0


def test_mind_economy_reserves_pop_buffer_and_weapon_bias_change_hand():
    # 1. wood_reserve_months & food_reserve_units gate `trade()` sales and `hungry()`
    pack_low = _pack_with(
        "sovereign", economy={"wood_reserve_months": 0.25, "food_reserve_units": 15}
    )
    pack_high = _pack_with(
        "sovereign", economy={"wood_reserve_months": 3.0, "food_reserve_units": 100}
    )
    p_lo, _ = _make_player(slot=2, pack=pack_low)
    p_hi, _ = _make_player(slot=2, pack=pack_high)
    for pl in (p_lo, p_hi):
        pl.wood_most = 25
    v = _basic_view(tick=900, wood=70, food=65)
    pic = {
        "tick": 900,
        "gold": 500,
        "wood": 70,
        "stone": 0,
        "food": 65,
        "population": 16,
        "rations": 2,
        "goods": {works.WOOD: 70, works.FRUIT: 65},
        "buildings": {
            economy.MARKET_TYPE: 1,
            p_lo.types[growth.GRANARY]: 1,
            p_lo.types[growth.APPLE_FARM]: 3,
        },
        "enemies": [],
        "open_needs": [],
    }
    assert p_lo.hungry(pic) is False
    assert p_hi.hungry(pic) is True  # food 65 < food_reserve_units 100!
    p_lo.trade(v, pic)
    p_hi.trade(v, pic)
    assert works.WOOD in p_lo.hands.sales and works.FRUIT in p_lo.hands.sales
    assert works.WOOD not in p_hi.hands.sales and works.FRUIT not in p_hi.hands.sales

    # 2. pop_buffer gates `provide()` tax level
    pack_pop_lo = _pack_with("sovereign", economy={"pop_buffer": 55})
    pack_pop_hi = _pack_with("sovereign", economy={"pop_buffer": 90})
    p_plo, _ = _make_player(slot=2, pack=pack_pop_lo)
    p_phi, _ = _make_player(slot=2, pack=pack_pop_hi)
    p_plo.growing = p_phi.growing = False
    p_plo.rations = p_phi.rations = 2
    pic_pop = {
        "tick": 900,
        "gold": 500,
        "food": 40,
        "population": 30,
        "popularity": 75.0,
        "weekly_change_without_tax": 0.0,
        "tax_level": 3,
        "rations": 2,
    }
    p_plo.provide(v, pic_pop)
    p_phi.provide(v, pic_pop)
    assert (run.hands.TAX, economy.LOW_TAX) in p_plo.hands.levels
    assert not any(cmd == run.hands.TAX and lvl > economy.NO_TAX for cmd, lvl in p_phi.hands.levels)

    # 3. weapon_prod_vs_merc_bias drives `_eco_seed_reserve` & `comforts()` European Barracks gating
    pack_merc = _pack_with("sovereign", economy={"weapon_prod_vs_merc_bias": 0.05})
    pack_shop = _pack_with("sovereign", economy={"weapon_prod_vs_merc_bias": 0.95})
    p_m, _ = _make_player(slot=2, pack=pack_merc)
    p_w, _ = _make_player(slot=2, pack=pack_shop)
    pic_bar = {
        "tick": 1200,
        "gold": 1500,
        "wood": 80,
        "stone": 40,
        "food": 60,
        "population": 40,
        "popularity": 95.0,
        "weekly_change_without_tax": 2.0,
        "food_part": 0.0,
        "ale": 0.0,
        "rations": 2,
        "goods": {works.WOOD: 80, works.STONE: 40, works.ALE: 0},
        "buildings": {economy.MARKET_TYPE: 1, p_m.types[growth.HUT]: 8},
        "blind": False,
        "enemies": [1],
        "approaching": {},
        "hostile": {},
        "home": (100, 100),
        "positions": {},
        "kinds": {},
        "home_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "threats": {},
        "field_most": {},
        "keeps": {1: (260, 260), 2: (100, 100)},
    }
    s_bar = {
        "wood": 80,
        "population": 40,
        "housing": 50,
        "peasants": 12,
        "open_jobs": 0,
        "have": {works.ARMOURY: 1, works.FLETCHER: 1, economy.BARRACKS: 0, economy.INN: 0},
    }
    # Force no inn / chapel demand so comforts() reaches European Barracks check
    p_m.inns_due = p_w.inns_due = 0
    for pl in (p_m, p_w):
        pl.no_place.add(economy.INN)
        pl.no_place.add(economy.CHAPEL)
    assert p_m.comforts(pic_bar, s_bar, False) != economy.BARRACKS
    assert p_w.comforts(pic_bar, s_bar, False) == economy.BARRACKS
    res_m = p_m._eco_seed_reserve(pic_bar, None, standing_combat=10, open_jobs=0, idle_peasants=10)
    res_w = p_w._eco_seed_reserve(pic_bar, None, standing_combat=10, open_jobs=0, idle_peasants=10)
    assert res_w > res_m


def test_mind_lord_order_and_min_hp_frac_enforce_hand_lord_sortie():
    c = army.Council()
    full_hp = army.FIGHT["health"][army.LORD]
    lord_75 = {
        "nr": 55,
        "owner": 2,
        "type": army.LORD,
        "x": 100,
        "y": 100,
        "health": int(full_hp * 0.75),
    }
    slave_foe = {"nr": 701, "owner": 1, "type": army.SLAVE, "x": 103, "y": 100}
    base_s = {
        "me": 2,
        "home": (100, 100),
        "lord_unit": lord_75,
        "threats": {2: [slave_foe]},
        "hostile": {701: (103, 100)},
        "hostile_kinds": {701: army.SLAVE},
        "lords_health": {},
        "enemies": [1],
        "keeps": {1: (260, 260), 2: (100, 100)},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "bands": [],
        "tick": 1000,
    }
    # 1. Mind `lord_hold_keep` strictly blocks Lord sortie even against a single slave!
    assert c._lord(dict(base_s, lord_order="lord_hold_keep"), []) == []

    # 2. High `lord_sortie_min_hp_frac = 0.85` blocks Lord sortie at 75% HP!
    assert c._lord(dict(base_s, lord_order="lord_sortie", lord_sortie_min_hp_frac=0.85), []) == []

    # 3. Low `lord_sortie_min_hp_frac = 0.45` with `lord_sortie` allows Lord sortie at 75% HP!
    out = c._lord(dict(base_s, lord_order="lord_sortie", lord_sortie_min_hp_frac=0.45), [])
    assert len(out) == 1 and out[0][0] == [55] and out[0][1]["verb"] == "attack"


def test_mind_castle_choices_and_team_defend_ally_change_hand():
    # 1. Castle `granary_ring_priority` gates `fortify()`
    pack_no_ring = _pack_with("sovereign", castle={"granary_ring_priority": 0.0})
    pack_ring = _pack_with("sovereign", castle={"granary_ring_priority": 1.5})
    p_nr, _ = _make_player(slot=2, pack=pack_no_ring)
    p_rg, _ = _make_player(slot=2, pack=pack_ring)
    for pl in (p_nr, p_rg):
        pl.stores = [(120, 120)]
        pl.mind_decision = SimpleNamespace(
            castle_intent=SimpleNamespace(
                action="hold_fortifications", params={"enclose_allowed": True}
            )
        )
    v = _basic_view(tick=600, stone=60)
    pic = {"tick": 600, "blind": False, "stone": 60}
    p_nr.fortify(v, pic, [])
    p_rg.fortify(v, pic, [])
    assert p_nr.hands.walls_sent == []
    assert len(p_rg.hands.walls_sent) == 1

    # 2. Castle `moat_roi_multiplier` gates `granary_moat()`
    pack_no_moat = _pack_with("sovereign", castle={"moat_roi_multiplier": 0.2})
    p_nm, _ = _make_player(slot=2, pack=pack_no_moat)
    p_nm.settled = True
    p_nm.stores = [(120, 120)]
    p_nm.roads.map = SimpleNamespace()
    p_nm.mind_decision = SimpleNamespace(
        castle_intent=SimpleNamespace(action="build_granary_ring", params={"enclose_allowed": True})
    )
    called_ground = []
    p_nm.ground_anew = lambda *_a, **_kw: called_ground.append(True) or None
    p_nm.granary_moat(v, dict(pic, army={"raiders": []}, positions={}, hostile={}))
    assert called_ground == []

    # 3. Castle `enclose_allowed = False` suppresses new `rampart()` `plan_ring()`
    p_no_enc, _ = _make_player(slot=2, pack=pack_ring)
    p_enc, _ = _make_player(slot=2, pack=pack_ring)
    planned = []
    for tag, pl, allow in (("no_enc", p_no_enc, False), ("enc", p_enc, True)):
        pl.settled = True
        pl.roads.map = SimpleNamespace()
        pl.threat = lambda _pic: run.mason.Threat(0, 0, 0, 0.0, 0.0, 0.0)
        pl.plan_ring = lambda _pic, _seen, t=tag: planned.append(t)
        pl.mind_decision = SimpleNamespace(
            castle_intent=SimpleNamespace(
                action="enclose_castle" if allow else "build_front_wall",
                params={"enclose_allowed": allow},
            )
        )
        pl.rampart(v, {"tick": 600, "blind": False, "stone": 100, "wood": 50}, {"buildings": []})
    assert planned == ["enc"]

    # 4. Team `defend_ally` vs low `ally_defense_priority` changes `_help()` relief dispatch!
    c_help = army.Council()
    c_selfish = army.Council()
    melee_ids = [101, 102, 103, 104, 105, 106, 107, 108]
    ranged_ids = [201, 202, 203, 204, 205, 206, 207, 208]
    ally_threats = {
        4: [
            {"nr": 901, "owner": 1, "type": facts.ARAB_SWORDSMAN, "x": 182, "y": 100},
            {"nr": 902, "owner": 1, "type": facts.ARAB_SWORDSMAN, "x": 183, "y": 100},
            {"nr": 903, "owner": 1, "type": facts.ARAB_SWORDSMAN, "x": 184, "y": 100},
        ]
    }
    s_ally = {
        "me": 2,
        "tick": 2000,
        "home": (100, 100),
        "allies": [4],
        "enemies": [1],
        "teams": {1: 2, 2: 1, 4: 1},
        "keeps": {1: (300, 300), 2: (100, 100), 4: (180, 100)},
        "army": {"melee": melee_ids, "ranged": ranged_ids, "raiders": []},
        "positions": {
            **{nr: (102, 100) for nr in melee_ids},
            **{nr: (100, 100) for nr in ranged_ids},
        },
        "kinds": {
            **dict.fromkeys(melee_ids, facts.ARAB_SWORDSMAN),
            **dict.fromkeys(ranged_ids, facts.ARAB_ARCHER),
        },
        "home_kinds": {facts.ARAB_SWORDSMAN: 8, facts.ARAB_ARCHER: 8},
        "guard_kinds": {
            4: {facts.ARAB_SWORDSMAN: 3, army.LORD: 1}
        },  # ally holds w/ Lord -> `short` empty, but power deficit > 0!
        "guards": {4: 3},
        "threats": {2: [], 4: ally_threats[4]},
        "hostile": {901: (182, 100), 902: (183, 100), 903: (184, 100)},
        "hostile_kinds": {
            901: facts.ARAB_SWORDSMAN,
            902: facts.ARAB_SWORDSMAN,
            903: facts.ARAB_SWORDSMAN,
        },
        "lords_health": {4: army.FIGHT["health"][army.LORD]},
        "bands": [
            {
                "owner": 1,
                "units": [901, 902, 903],
                "kinds": {facts.ARAB_SWORDSMAN: 3},
                "centre": (183, 100),
                "tiles": [(182, 100), (183, 100), (184, 100)],
                "walks": True,
                "heads_for": 4,
                "ticks": 20,
                "at_her_keep": False,
                "reaches_her": False,
                "comes": False,
            }
        ],
    }
    out_defend = c_help._help(
        dict(s_ally, team_action="defend_ally", ally_defense_priority=1.5),
        ally_threats,
        set(),
    )
    out_selfish = c_selfish._help(
        dict(s_ally, team_action="coordinate_passive", ally_defense_priority=0.2),
        ally_threats,
        set(),
    )
    assert len(out_defend) >= 1 and out_defend[0][1]["mode"] == "help"
    assert out_selfish == []


# ===========================================================================
# 4. Campaign Staging Sync + 2v2 Shared Target + 1vMany Coalition Awareness
# ===========================================================================


def _make_campaign_pic(
    *,
    tick: int = 2000,
    melee_pos=(110, 220),
    ranged_pos=(180, 315),
    melee_n: int = 12,
    ranged_n: int = 12,
    enemies=(3,),
    teams=None,
    keeps=None,
    defence=None,
    field=None,
    hostile=None,
    hostile_kinds=None,
    fights=None,
    lords_health=None,
    joint_target=None,
):
    keeps = keeps or {1: (60, 190), 3: (200, 340)}
    melee_ids = list(range(100, 100 + melee_n))
    ranged_ids = list(range(200, 200 + ranged_n))
    home_m = [190, 191, 192, 193]
    home_r = [290, 291, 292, 293, 294, 295, 296, 297]
    all_m = melee_ids + home_m
    all_r = ranged_ids + home_r
    positions = {
        **{nr: melee_pos for nr in melee_ids},
        **{nr: ranged_pos for nr in ranged_ids},
        **{nr: keeps[1] for nr in home_m + home_r},
    }
    kinds = {
        **dict.fromkeys(all_m, facts.ARAB_SWORDSMAN),
        **dict.fromkeys(all_r, facts.HORSE_ARCHER),
    }
    return {
        "me": 1,
        "tick": tick,
        "blind": False,
        "home": keeps[1],
        "keeps": keeps,
        "enemies": list(enemies),
        "allies": [],
        "teams": teams or {1: 1, **{e: 2 for e in enemies}},
        "army": {"melee": all_m, "ranged": all_r, "raiders": []},
        "positions": positions,
        "kinds": kinds,
        "home_kinds": {facts.ARAB_SWORDSMAN: 4, facts.HORSE_ARCHER: 8},
        "defence": defence if defence is not None else {e: 10 for e in enemies},
        "field": field or {},
        "threats": {},
        "approaching": {},
        "bands": [],
        "hostile": hostile if hostile is not None else {901: (202, 338)},
        "hostile_kinds": hostile_kinds if hostile_kinds is not None else {901: facts.ARAB_ARCHER},
        "enemy_lords": {e: 50 + e for e in enemies},
        "lord_tiles": {e: keeps[e] for e in enemies},
        "lords_health": lords_health or {e: army.FIGHT["health"][army.LORD] for e in enemies},
        "fights": fights or {},
        "idle": all_m + all_r,
        "at_ease": all_m + all_r,
        "goes": {},
        "out_of_reach": {},
        "houses": {},
        "his_assassins": {},
        "lord_guard": None,
        "campaign_enabled": True,
        "joint_target": joint_target,
    }


def test_campaign_staging_gate_syncs_fast_and_slow_and_never_deadlocks():
    c = army.Council()
    # Launch wave while fast ranged are far ahead near rally_point (dist ~32 from keep (200,340))
    # and slow melee lag 70 tiles back!
    s1 = _make_campaign_pic(tick=2000, melee_pos=(100, 230), ranged_pos=(178, 315))
    orders1 = c.decide(s1)
    assert c._campaign_state.target == 3
    assert c._campaign_state.phase == "stage"
    assert c._campaign_state.stage_released is False
    assert c._campaign_state.stage_start_tick == 2000
    rally = c._campaign_state.rally_point
    assert rally is not None
    # Ranged hold at staging rally_point instead of sprinting to standoff(12) ahead of melee!
    ranged_moves = [o for o in orders1 if o["verb"] == "move" and 200 in o["units"]]
    assert ranged_moves and ranged_moves[0]["to"] == rally

    # 1. Timeout release: after >= _CAMPAIGN_STAGE_MAX_WAIT ticks, releases even if melee stuck!
    c_to = copy.deepcopy(c)
    s_timeout = _make_campaign_pic(
        tick=2000 + army._CAMPAIGN_STAGE_MAX_WAIT + 10,
        melee_pos=(100, 230),
        ranged_pos=(178, 315),
    )
    c_to.decide(s_timeout)
    assert c_to._campaign_state.stage_released is True

    # 2. Immediate release under fire (hostile within 16 tiles of committed unit)!
    c_fire = copy.deepcopy(c)
    s_fire = _make_campaign_pic(
        tick=2040,
        melee_pos=(100, 230),
        ranged_pos=(178, 315),
        hostile={901: (202, 338), 902: (176, 312)},
        hostile_kinds={901: facts.ARAB_ARCHER, 902: facts.ARAB_SWORDSMAN},
    )
    c_fire.decide(s_fire)
    assert c_fire._campaign_state.stage_released is True

    # 3. Immediate release when enemy Lord is wounded/exposed!
    c_lord = copy.deepcopy(c)
    s_lord = _make_campaign_pic(
        tick=2040,
        melee_pos=(100, 230),
        ranged_pos=(178, 315),
        lords_health={3: int(army.FIGHT["health"][army.LORD] * 0.5)},
    )
    c_lord.decide(s_lord)
    assert c_lord._campaign_state.stage_released is True

    # 4. Cohesive assembly release once melee arrive at rally_point!
    s_joined = _make_campaign_pic(tick=2080, melee_pos=rally, ranged_pos=rally)
    c.decide(s_joined)
    assert c._campaign_state.stage_released is True


def test_2v2_shared_campaign_target_across_allied_seats_and_team_isolation():
    made = {}

    def mk(place, how, speak):
        pl, _ = _make_player(slot=place)
        made[place] = pl
        return pl

    seats = run.Seats(mk, lambda _m: None, slot=None, also=(1, 4, 2))
    v_2v2 = {
        "view": run.MATCH_VIEW,
        "tick": 3000,
        "seed": 77,
        "map": "2v2Map",
        "buildings": {"1:20": 1, "4:20": 1, "2:20": 1, "3:20": 1},
        "units": {},
        "players": [
            {"slot": 1, "team": 1, "current_ai": 16},
            {"slot": 4, "team": 1, "current_ai": 16},
            {"slot": 2, "team": 2, "current_ai": 16},
            {"slot": 3, "team": 2, "current_ai": 5},
        ],
    }
    for s_id in (1, 4, 2):
        if s_id not in seats.players:
            seats.seat(s_id, "told")
        seats._bind_team(v_2v2, s_id)

    p1, p4, p2 = seats.players[1], seats.players[4], seats.players[2]
    assert p1.campaigns is p4.campaigns
    assert p1.campaigns is not p2.campaigns

    # Seat 1 has active campaign on enemy 3 -> publishes to shared team_campaigns[1]
    p1.campaigns[1] = {"target": 3, "tick": 3000, "size": 24, "mode": "assault"}

    # Seat 4 calls lead() -> receives joint_target == 3 from Seat 1's shared campaign!
    seen_in_council = {}

    def _capture_decide(pic):
        seen_in_council["joint_target"] = pic.get("joint_target")
        seen_in_council["ally_campaign_targets"] = pic.get("ally_campaign_targets")
        return []

    p4.council.decide = _capture_decide
    pic4 = {
        "me": 4,
        "tick": 3040,
        "blind": False,
        "home": (60, 260),
        "allies": [1],
        "enemies": [2, 3],
        "keeps": {1: (60, 190), 4: (60, 260), 2: (320, 60), 3: (320, 320)},
        "positions": {},
        "kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "out": {},
        "struck": {},
        "lord_tiles": {},
        "defence_kinds": {},
        "field_kinds": {},
        "fortress_gates": [],
        "fortress_towers": [],
    }
    p4.lead({"tick": 3040}, pic4)
    assert seen_in_council["joint_target"] == 3
    assert seen_in_council["ally_campaign_targets"] == {1: 3}

    # Opposing team seat 2 sees ZERO entries from Team 1's campaigns!
    assert 1 not in p2.campaigns


def test_1vmany_coalition_awareness_in_decision_win_prob_and_campaign_launch():
    # 1. Mind `decision.py` win-prob: 1v3 allied coalition MUST have strictly lower win-prob than 1v3 FFA!
    pack = _pack_with("sovereign")
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 1000
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 60
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 60

    def _eval_3enemy(teams_by_slot):
        units = [
            {"nr": 1, "owner": 1, "type": facts.LORD, "x": 60, "y": 190, "health": 150000},
            *[
                {
                    "nr": 10 + i,
                    "owner": 1,
                    "type": facts.SWORDSMAN,
                    "x": 65 + i,
                    "y": 190,
                    "health": 20000,
                }
                for i in range(6)
            ],
        ]
        for eslot, pos in ((2, (320, 60)), (3, (200, 340)), (4, (320, 340))):
            units.append(
                {
                    "nr": 50 + eslot,
                    "owner": eslot,
                    "type": facts.LORD,
                    "x": pos[0],
                    "y": pos[1],
                    "health": 150000,
                }
            )
            for i in range(5):
                units.append(
                    {
                        "nr": eslot * 100 + i,
                        "owner": eslot,
                        "type": facts.SWORDSMAN,
                        "x": pos[0] + i,
                        "y": pos[1],
                        "health": 20000,
                    }
                )
        view_d = {
            "tick": 3000,
            "players": [
                {
                    "slot": 1,
                    "team": teams_by_slot[1],
                    "seat_kind": "samurai",
                    "popularity": 8000,
                    "population": 40,
                    "housing": 48,
                    "tax_level": 4,
                    "rations": 2,
                    "goods": goods,
                },
                *[
                    {"slot": es, "team": teams_by_slot[es], "seat_kind": "human", "goods": [0] * 24}
                    for es in (2, 3, 4)
                ],
            ],
            "units": {f"1:{facts.LORD}": 1, "2:55": 1, "3:55": 1, "4:55": 1},
            "buildings": {"1:8": 1, "1:19": 1},
        }
        sv = build_seat_view(
            view_d,
            units,
            {1: (60, 190), 2: (320, 60), 3: (200, 340), 4: (320, 340)},
            1,
            fairness="fair_human_strict",
        )
        b = MindEngine(pack).evaluate(sv)
        risk_gate = next(
            g for g in b.military_intent.gates if g.gate_name == "military.risk_quantile"
        )
        return risk_gate.inputs["l0_win_prob"], b.military_intent.params["commit_attack"]

    wp_ffa, commit_ffa = _eval_3enemy({1: 1, 2: 0, 3: 0, 4: 0})
    wp_coalition, commit_coalition = _eval_3enemy({1: 1, 2: 2, 3: 2, 4: 2})
    assert wp_coalition < wp_ffa - 0.12
    assert commit_ffa is True and commit_coalition is False

    # 2. `army.py` campaign launch strength accounts for nearby allied enemy keep / field forces!
    keeps_close = {
        1: (60, 190),
        3: (200, 300),
        4: (240, 300),
    }  # keep 4 is only 40 tiles from keep 3!
    s_ffa = _make_campaign_pic(
        tick=4000,
        melee_pos=(65, 190),
        ranged_pos=(65, 195),
        melee_n=14,
        ranged_n=14,  # 28 push units >= int(20 * 1.15) = 23
        enemies=(3, 4),
        teams={1: 1, 3: 0, 4: 0},
        keeps=keeps_close,
        defence={3: 20, 4: 20},
    )
    s_coal = dict(
        s_ffa, teams={1: 1, 3: 2, 4: 2}, campaign_harass_enabled=False
    )  # 3 & 4 allied (40 tiles apart -> eff_def=30 -> req=34 > 28!)
    c_ffa, c_coal = army.Council(), army.Council()
    c_ffa.decide(s_ffa)
    c_coal.decide(s_coal)
    assert c_ffa._campaign_state.target == 3 and c_ffa._campaign_state.mode == "assault"
    assert c_coal._campaign_state.target is None  # respects nearby teammate 4's reinforcements!


# ===========================================================================
# 5. Hot-Tick Performance Fixes
# ===========================================================================


def test_fight_for_rules_weakref_cache_hits_and_gc_cleanup(monkeypatch):
    asc = _ascension_rules()
    modded = dataclasses.replace(asc, name="wave9_perf_test_rules")
    army._FIGHT_RULES_OBJ_CACHE.pop(id(modded), None)

    calls = []
    orig_extract = army._extract_unit_combat_maps

    def _counting_extract(r):
        calls.append(id(r))
        return orig_extract(r)

    monkeypatch.setattr(army, "_extract_unit_combat_maps", _counting_extract)

    first = army.fight_for_rules(modded)
    for _ in range(50):
        again = army.fight_for_rules(modded)
        assert again is first
    assert len(calls) == 1, f"Expected 1 extraction + 50 O(1) weakref hits, got {len(calls)}"

    # Verify weakref finalizer cleans up automatically on GC (zero memory leak!)
    rid = id(modded)
    assert rid in army._FIGHT_RULES_OBJ_CACHE
    del modded
    gc.collect()
    assert rid not in army._FIGHT_RULES_OBJ_CACHE


def test_siege_step_e_lookup_dicts_assign_tents_and_engines_cleanly():
    p, _ = _make_player(slot=2)
    p.mind_pack = _pack_with("siege_fortress")
    v = _basic_view(
        tick=2000,
        gold=2000,
        buildings={"2:8": 1, f"2:{facts.ENGINEERS_GUILD_TYPE}": 1, "2:20": 1, "1:20": 1},
    )
    pic = {
        "tick": 2000,
        "home": (100, 100),
        "gold": 2000,
        "wood": 100,
        "stone": 100,
        "buildings": {8: 1, facts.ENGINEERS_GUILD_TYPE: 1, 20: 1},
        "units": {facts.ENGINEER: 6, facts.BALLISTA: 1},
        "enemies": [1],
        "keeps": {1: (280, 280), 2: (100, 100)},
        "fortress_towers": [],
        "siege_engines": [],
        "hostile": {},
    }
    seen = {
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "health",
                "state",
                "target_kind",
                "target_unit",
                "target_building",
            ],
            "rows": [
                # 4 idle engineers, 1 already walking to tent 501, 1 unmanned tower ballista (state=6)
                [301, 2, facts.ENGINEER, 102, 100, 5000, 1, 0, 0, 0],
                [302, 2, facts.ENGINEER, 103, 100, 5000, 1, 0, 0, 0],
                [303, 2, facts.ENGINEER, 104, 100, 5000, 1, 0, 0, 0],
                [
                    304,
                    2,
                    facts.ENGINEER,
                    105,
                    100,
                    5000,
                    105,
                    15,
                    0,
                    501,
                ],  # rallying stale target -> idle!
                [
                    305,
                    2,
                    facts.ENGINEER,
                    106,
                    100,
                    5000,
                    101,
                    15,
                    0,
                    501,
                ],  # actively walking to tent 501!
                [
                    401,
                    2,
                    facts.BALLISTA,
                    110,
                    100,
                    10000,
                    6,
                    0,
                    0,
                    0,
                ],  # unmanned ballista (needs 2)
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health", "fire"],
            "rows": [
                [
                    501,
                    2,
                    corpus.schema.BT_CATAPULT,
                    108,
                    100,
                    500,
                    0,
                ],  # catapult tent (needs 2; 305 already walking -> needs 1!)
            ],
        },
    }
    bundle = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="recruit_and_mass:siege_breach", params={"primary_role": "siege_breach"}
        )
    )
    actions = p.manage_siege_production(2000, v, pic, bundle, seen=seen)
    assert "construct_siege" in actions
    assert "man_siege" in actions
    assert len(p.hands.construct_calls) == 1 and len(p.hands.construct_calls[0][0]) == 1
    assert len(p.hands.man_calls) == 1 and len(p.hands.man_calls[0][0]) == 2
    # Zero engineer assigned to both tent and ballista simultaneously!
    assert set(p.hands.construct_calls[0][0]).isdisjoint(p.hands.man_calls[0][0])


def test_local_areas_from_roads_cache_preserves_detour_routes_and_hits_cache():
    p, _ = _make_player(slot=2)
    cell = roads.ways.cell

    # Build a synthetic road map around map center (200, 200) (valid isometric SHC tile!)
    # where (200, 200) reaches (204, 200) ONLY by detouring north through y = 190
    # (OUTSIDE the local query box [195..205, 195..205]!)
    link = [0] * (400 * 400)
    path = [
        (200, 200),
        (200, 199),
        (200, 198),
        (200, 197),
        (200, 196),
        (200, 195),
        (200, 194),
        (200, 193),
        (200, 192),
        (200, 191),
        (200, 190),
        (201, 190),
        (202, 190),
        (203, 190),
        (204, 190),
        (204, 191),
        (204, 192),
        (204, 193),
        (204, 194),
        (204, 195),
        (204, 196),
        (204, 197),
        (204, 198),
        (204, 199),
        (204, 200),
    ]
    step_bit = {}
    for bit_idx in range(8):
        off = roads.ways.CLOCKWISE[1 << bit_idx][0]
        step_bit[off] = 1 << bit_idx
    for a, b in zip(path, path[1:], strict=False):
        ca, cb = cell(a), cell(b)
        link[ca] |= step_bit[cb - ca]
        link[cb] |= step_bit[ca - cb]

    class _TrackedLink:
        def __init__(self, data):
            self._data = data
            self.reads = 0

        def __getitem__(self, idx):
            self.reads += 1
            return self._data[idx]

    tracked = _TrackedLink(link)
    fake_map = SimpleNamespace(link=tracked, _rev=1)
    p.roads = SimpleNamespace(lay=lambda: fake_map, rev=1)
    p.wood_at = [(200, 200)]

    # 1. First call floods full component -> preserves route detouring via y=190 outside [195..205]!
    area1, walked1 = p._local_areas_from_roads((200, 200), reach=5)
    assert area1[(200, 200)] == 1
    assert area1[(204, 200)] == 1 and (204, 200) in walked1
    assert area1[(202, 200)] == 0
    reads_first = tracked.reads
    assert reads_first >= len(path)

    # 2. Second call at identical map revision hits `(map_rev, seed_tile)` cache (ZERO BFS re-flood)!
    tracked.reads = 0
    area2, walked2 = p._local_areas_from_roads((200, 200), reach=5)
    assert area2 == area1 and walked2 == walked1
    assert tracked.reads == 1  # only the single seed `link[cell(t)]` check — zero BFS reads!

    # 3. Bumping `roads.rev` invalidates the cache cleanly!
    p.roads.rev = 2
    tracked.reads = 0
    area3, walked3 = p._local_areas_from_roads((200, 200), reach=5)
    assert area3 == area1 and walked3 == walked1
    assert tracked.reads >= len(path)


# ===========================================================================
# 6. Wave 9.1 Sign-Off Regressions (Rampart Work, Midgame Restart, F14 Deaths,
#    Directed Road Cache, Campaign Staging March & 152x512 Proximity Perf)
# ===========================================================================


def test_rampart_low_moat_roi_replaces_men_without_attribute_error():
    """Astra P0: `moat_roi_multiplier <= 0.25` with positive digging demand MUST zero `work.men`
    via `work._replace(men=0)` cleanly instead of raising `AttributeError`."""
    from ai.brain import mason

    p, _ = _make_player(slot=2)
    p.home = (150, 150)
    p.settled = True
    p.mind_pack = _pack_with("assassin_raider", castle={"moat_roi_multiplier": 0.2})
    p.mind_decision = SimpleNamespace(
        castle_intent=SimpleNamespace(action="enclose_castle", params={"enclose_allowed": True})
    )
    p.buying = {works.WOOD: 4, works.STONE: 14}
    laid = []
    p.lay_ring = lambda tick, pic, m, work, has, threat: laid.append(work)

    class _FakeBuilder:
        none = False
        begun = True
        asked = False
        shut = False
        holds = 0
        ring = object()

        def planning(self):
            return False

        def ready(self):
            return True

        def outgrown(self, *_a):
            return False

        def look(self, *_a):
            return None

        def choose(self, *_a):
            return mason.Work(lay=[(155, 155)], men=6, keep={}, lack={}, gain=10.0)

    p.mason = _FakeBuilder()
    p.ring_sites = lambda _s, _small=False: ()
    p.ring_ground = lambda _t: object()
    p.ring_stands = lambda *_a: None
    p.roads = SimpleNamespace(map=object(), lay=lambda: object())
    p.threat = lambda _pic: 0
    pic = {
        "tick": 3000,
        "blind": False,
        "home": (150, 150),
        "gold": 500,
        "wood": 40,
        "stone": 40,
        "goods": {works.WOOD: 40, works.STONE: 40},
        "means": {"idle": 10, "fire": 10},
        "threats": {},
        "approaching": {},
        "hostile": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "positions": {},
        "kinds": {},
        "buildings": {},
    }
    p.rampart({"tick": 3000}, pic, {"tick": 3000})
    assert p.ring_work == mason.Work(lay=[(155, 155)], men=0, keep={}, lack={}, gain=10.0)
    assert laid and laid[-1].men == 0


def test_midgame_vanilla_restart_does_not_reenter_opening_plan():
    """Opus Blocker #1: A mid-match Vanilla restart at tick >= 400 with >= 3000g MUST NOT
    treat accumulated mid-game treasury as a 3k/10k start and re-enter `opening_plan`."""
    p, _ = _make_player(slot=2, rules=corpus.VANILLA)
    pic_mid = {
        "tick": 1560,
        "gold": 3840,
        "wood": 120,
        "stone": 80,
        "food": 100,
        "goods": {works.WOOD: 120, works.STONE: 80},
    }
    state = {"population": 23, "housing": 32, "have": {growth.HUT: 6, growth.APPLE_FARM: 4}}
    assert p._uses_opening_plan(state, pic_mid) is False

    # Contrast: a genuinely fresh Vanilla 3k/10k start at tick 40 DOES use opening_plan!
    p_fresh, _ = _make_player(slot=2, rules=corpus.VANILLA)
    pic_fresh = {**pic_mid, "tick": 40}
    assert p_fresh._uses_opening_plan(state, pic_fresh) is True


def test_f14_live_units_seen_retires_dead_assassins_and_matches_gate_guards_across_profiles():
    """Astra P1 + Opus Blocker #3: Visible assassins with death state 111 or health 0 retire
    immediately through real `units_seen -> visible_units -> see_fall`, explicit `dead_units`
    retires even with empty visible units, and `fair_human_strict` == `fair_vs_shc_ai` on guards."""
    from ai.mind.decision import EngineBridgeConfig

    def _sight_cycle(p, rows, *, tick, dead_units=()):
        view = {
            "view": run.MATCH_VIEW,
            "tick": tick,
            "seed": 123,
            "map": "Test",
            "players": [
                {
                    "slot": 2,
                    "team": 1,
                    "human_entry": 1,
                    "current_ai": 16,
                    "popularity": 7500,
                    "population": 20,
                    "housing": 32,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_fear": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fair": 0,
                    "goods": [0] * 24,
                },
                {
                    "slot": 4,
                    "team": 2,
                    "human_entry": -1,
                    "current_ai": 13,
                    "goods": [0] * 24,
                },
            ],
            "buildings": {f"2:{economy.MARKET_TYPE}": 1, f"4:{army.POST_TYPE}": 1},
            "units": {},
        }
        seen = {
            "tick": tick,
            "units": {
                "columns": [
                    "number",
                    "owner",
                    "type",
                    "x",
                    "y",
                    "state",
                    "walk_x",
                    "walk_y",
                    "health",
                    "melee_target",
                ],
                "rows": rows,
            },
            "buildings": {"columns": ["number", "owner", "type", "x", "y", "health"], "rows": []},
        }
        p.castles = {2: (100, 100), 4: (280, 280)}
        p.standing = lambda _v: {2: (100, 100), 4: (280, 280)}
        p.leads = lambda _v: True
        pic = p.sight(view, seen)
        if dead_units:
            pic["dead_units"] = list(dead_units)
            p.see_fall(pic, ())
        return view, pic

    p, _ = _make_player(slot=2)
    own_guard = [10, 2, facts.ARCHER, 105, 105, 1, 105, 105, 10000, 0]
    own_lord = [1, 2, facts.LORD, 100, 100, 1, 100, 100, 150000, 0]
    a1_alive = [501, 4, facts.ASSASSIN, 110, 105, 1, 110, 105, 15000, 0]
    a2_alive = [502, 4, facts.ASSASSIN, 111, 105, 1, 111, 105, 15000, 0]
    a3_alive = [503, 4, facts.ASSASSIN, 112, 105, 1, 112, 105, 15000, 0]

    # Sight 3 visible enemy assassins
    v1, pic1 = _sight_cycle(p, [own_lord, own_guard, a1_alive, a2_alive, a3_alive], tick=1000)
    assert p.his_assassins(v1, pic1)[4].all == 3

    # a1 dies with state=111, a2 dies with health=0 -> BOTH retired through real units_seen!
    a1_state111 = [501, 4, facts.ASSASSIN, 110, 105, 111, 110, 105, 1000, 0]
    a2_hp0 = [502, 4, facts.ASSASSIN, 111, 105, 1, 111, 105, 0, 0]
    v2, pic2 = _sight_cycle(p, [own_lord, own_guard, a1_state111, a2_hp0, a3_alive], tick=1040)
    assert p.his_assassins(v2, pic2)[4].all == 1

    # Explicit dead_units=[503] with EMPTY unit list still retires a3 cleanly!
    p.see_fall({"tick": 1080, "blind": False, "enemies": [4], "dead_units": [503]}, ())
    pic3 = {"tick": 1080, "enemies": [4], "field_kinds": {}, "defence_kinds": {}}
    assert p.his_assassins(v2, pic3)[4].all == 0

    # Profile parity on gatehouse guards: fair_human_strict == fair_vs_shc_ai on identical sighting
    p_strict, _ = _make_player(
        slot=2,
        engine_config=EngineBridgeConfig(enabled=True, fairness_profile="fair_human_strict"),
    )
    p_ai, _ = _make_player(
        slot=2,
        engine_config=EngineBridgeConfig(enabled=True, fairness_profile="fair_vs_shc_ai"),
    )
    assert p_strict.fairness_profile == "fair_human_strict"
    assert p_ai.fairness_profile == "fair_vs_shc_ai"
    for pl in (p_strict, p_ai):
        pl._enemy_assassins_seen = {4}
    assert bool(getattr(p_strict, "_enemy_assassins_seen", ())) is True
    assert bool(getattr(p_ai, "_enemy_assassins_seen", ())) is True
    gates = [{"id": 10, "tile": (105, 105)}]
    for pl in (p_strict, p_ai):
        pl_pic = {
            "home": (100, 100),
            "positions": {201: (102, 102), 202: (102, 103), 203: (102, 104)},
            "army": {"melee": [201, 202, 203], "ranged": [], "raiders": []},
            "hostile": {},
            "enemies": [4],
        }
        res = pl.garrison_fortifications(
            1200,
            pl_pic,
            gatehouses=gates,
            towers=[],
            assassin_threat=bool(getattr(pl, "_enemy_assassins_seen", ())),
            dispatch=False,
        )
        gate_o = [o for o in res if o.role == "gatehouse_guard"]
        assert len(gate_o) == 1 and gate_o[0].unit_ids == (201, 202)


def test_directed_road_cache_never_assumes_reciprocal_reachability():
    """Astra P1: On a directed graph `A -> B <-> C` (`Ways._link()`), calling with seeds `[A, B]`
    followed by `[B]` MUST return only `{B, C}` and NEVER wrongly retain `A`."""
    p, _ = _make_player(slot=2)
    cell = roads.ways.cell
    link = [0] * (400 * 400)
    step_bit = {}
    for bit_idx in range(8):
        off = roads.ways.CLOCKWISE[1 << bit_idx][0]
        step_bit[off] = 1 << bit_idx
    a, b, c = (200, 200), (201, 200), (202, 200)
    ca, cb, cc = cell(a), cell(b), cell(c)
    # Directed A -> B, bidirectional B <-> C (NO edge B -> A!)
    link[ca] |= step_bit[cb - ca]
    link[cb] |= step_bit[cc - cb]
    link[cc] |= step_bit[cb - cc]

    fake_map = SimpleNamespace(link=link, _rev=1)
    p.roads = SimpleNamespace(lay=lambda: fake_map, rev=1)

    p.wood_at = [a, b]
    area_ab, walked_ab = p._local_areas_from_roads(b, reach=4)
    assert {a, b, c} <= walked_ab and area_ab[a] == 1

    # Now seed ONLY with [b]: MUST reach {b, c} and MUST NOT include `a`!
    p.wood_at = [b]
    area_b, walked_b = p._local_areas_from_roads(b, reach=4)
    assert b in walked_b and c in walked_b
    assert a not in walked_b and area_b[a] == 0


def test_campaign_staging_gate_holds_at_120_and_200_tiles_and_handles_same_class_and_perf():
    """Opus Blocker #2 + Astra P2:
    1. At 120-tile keep distance, fast Horse Archers (10.7 t/tile) hold at rally_point until
       slow Arab Swordsmen (32 t/tile) arrive (even when arrival is > 720 ticks after launch!).
    2. Same-class fast Knights ahead of slow Swordsmen ALSO trigger the per-unit staging gate.
    3. 152 committed units x 512 distant hostiles stays fast (no O(U*H) stall)."""
    import time as time_mod

    # 1. Real march simulation at 120-tile distance (home=(100,200), keep=(220,200))
    c = army.Council()
    keeps = {1: (100, 200), 3: (220, 200)}
    ha_x, sw_x = 104.0, 104.0
    held_ticks = 0
    release_gap = None
    for tick in range(1000, 5000, 40):
        pos = {
            **{100 + i: (round(sw_x), 200) for i in range(10)},
            **{200 + i: (round(ha_x), 200) for i in range(10)},
        }
        kinds = {
            **{100 + i: facts.ARAB_SWORDSMAN for i in range(10)},
            **{200 + i: facts.HORSE_ARCHER for i in range(10)},
        }
        s = _make_campaign_pic(
            tick=tick,
            melee_pos=(round(sw_x), 200),
            ranged_pos=(round(ha_x), 200),
            melee_n=10,
            ranged_n=10,
            keeps=keeps,
            defence={3: 6},
        )
        s["positions"].update(pos)
        s["kinds"].update(kinds)
        orders = c.decide(s)
        st = c._campaign_state
        if st.phase == "stage" and not st.stage_released:
            held_ticks += 40
        if st.stage_released and held_ticks > 0:
            release_gap = abs(ha_x - sw_x)
            break
        # Advance each group toward its ordered destination at real catalog pace!
        for o in orders:
            if o["verb"] == "move":
                tx = float(o["to"][0])
                if 200 in o["units"]:
                    step = 40.0 / 10.7
                    ha_x = min(tx, ha_x + step) if tx > ha_x else max(tx, ha_x - step)
                if 100 in o["units"]:
                    step = 40.0 / 32.0
                    sw_x = min(tx, sw_x + step) if tx > sw_x else max(tx, sw_x - step)
    assert held_ticks >= 400, f"expected real staging hold at 120 tiles, got {held_ticks} ticks"
    assert release_gap is not None and release_gap <= army._CAMPAIGN_STAGE_RADIUS + 2

    # 2. Same-class Knights ahead of slow Swordsmen ALSO trigger staging gate (zero ranged units)!
    c_same = army.Council()
    st_same = c_same._campaign_state
    st_same.target = 3
    st_same.unit_ids = set(range(100, 116))
    st_same.phase = "march"
    st_same.launch_tick = 1900
    st_same.last_progress_tick = 2280
    st_same.rally_point = (178, 315)
    c_same.campaign_out = set(range(100, 116))

    s_same = _make_campaign_pic(
        tick=2300,
        melee_pos=(100, 230),
        ranged_pos=(100, 230),
        melee_n=16,
        ranged_n=0,
        defence={3: 6},
    )
    for i in range(8):
        s_same["positions"][100 + i] = (178, 315)
        s_same["kinds"][100 + i] = facts.KNIGHT
    for i in range(8, 16):
        s_same["positions"][100 + i] = (100, 230)
        s_same["kinds"][100 + i] = facts.ARAB_SWORDSMAN
    c_same.decide(s_same)
    assert c_same._campaign_state.phase == "stage"
    assert c_same._campaign_state.stage_released is False

    # 3. Perf: 152 committed units x 512 distant hostiles stays fast!
    c_perf = army.Council()
    s_perf = _make_campaign_pic(
        tick=2000,
        melee_pos=(100, 230),
        ranged_pos=(178, 315),
        melee_n=76,
        ranged_n=76,
        hostile={5000 + i: (360 + (i % 20), 20 + (i // 20)) for i in range(512)},
        hostile_kinds={5000 + i: facts.ARCHER for i in range(512)},
    )
    c_perf.decide(s_perf)
    t0 = time_mod.perf_counter()
    for _ in range(5):
        c_perf.decide(s_perf)
    med_ms = (time_mod.perf_counter() - t0) * 1000.0 / 5.0
    assert med_ms < 25.0, f"_campaign() regressed on 152x512 hostiles: {med_ms:.2f}ms"


def test_wave92_mind_ignores_dying_corpses_and_staging_handles_fast_majority_and_gatehouse():
    """Astra P1 + Opus Must-Fixes #1 & #2:
    1. `_evaluate_mind()` receives `living_visible` so a dying assassin (state 111 / HP 0) NEVER
       triggers `home_threat_count=1` or `emergency_home_defense` under either fairness profile.
    2. Fast majority (12 Horse Archers + 8 Arab Swordsmen) at 120 & 200 tiles holds cleanly at
       the 32-tile standoff without jumping to `enemy_keep` or stalling (`campaign_stalled`).
    3. Fast Knights with a standing enemy gatehouse at 120 tiles STILL hold at rally_point."""
    # 1. Mind ignores dead assassin corpses (state 111 and health 0) under BOTH fairness profiles!
    for fp in ("fair_human_strict", "fair_vs_shc_ai"):
        for dead_row in (
            [501, 4, facts.ASSASSIN, 106, 100, 111, 106, 100, 1000, 0],
            [502, 4, facts.ASSASSIN, 106, 100, 1, 106, 100, 0, 0],
        ):
            cfg = EngineBridgeConfig(enabled=True, fairness_profile=fp)
            pack = _pack_with("sovereign", fairness_profile=fp)
            p, _ = _make_player(slot=2, pack=pack, engine_config=cfg)
            assert p.mind_engine is not None
            assert p.mind_engine.fairness.name == fp
            p.castles = {2: (100, 100), 4: (280, 280)}
            p.standing = lambda _v: {2: (100, 100), 4: (280, 280)}
            p.leads = lambda _v: True
            view = {
                "view": run.MATCH_VIEW,
                "tick": 1200,
                "seed": 42,
                "map": "Test",
                "players": [
                    {
                        "slot": 2,
                        "team": 1,
                        "human_entry": 1,
                        "current_ai": 16,
                        "popularity": 8000,
                        "population": 24,
                        "housing": 32,
                        "tax_level": 3,
                        "rations": 2,
                        "pop_food": 0,
                        "pop_crowding": 0,
                        "pop_fear": 0,
                        "pop_ale": 0,
                        "pop_religion": 0,
                        "pop_fair": 0,
                        "goods": [0] * 24,
                    },
                    {"slot": 4, "team": 2, "human_entry": -1, "current_ai": 13, "goods": [0] * 24},
                ],
                "buildings": {f"2:{economy.MARKET_TYPE}": 1, f"4:{army.POST_TYPE}": 1},
                "units": {},
            }
            seen = {
                "tick": 1200,
                "units": {
                    "columns": [
                        "number",
                        "owner",
                        "type",
                        "x",
                        "y",
                        "state",
                        "walk_x",
                        "walk_y",
                        "health",
                        "melee_target",
                    ],
                    "rows": [
                        [1, 2, facts.LORD, 100, 100, 1, 100, 100, 150000, 0],
                        [10, 2, facts.ARCHER, 103, 100, 1, 103, 100, 10000, 0],
                        dead_row,
                    ],
                },
                "buildings": {
                    "columns": ["number", "owner", "type", "x", "y", "health"],
                    "rows": [],
                },
            }
            p._mind_last_tick = -9999
            p.sight(view, seen)
            assert p.mind_decision is not None
            assert p.mind_decision.fairness_profile == fp
            assert p.mind_decision.military_intent.action != "emergency_home_defense"
            assert p.mind_state is not None
            assert int(p.mind_state.store.get("home_threat_count", current_tick=1200).value) == 0

    # 2. Fast-majority 12/8 march at 120 AND 200 tiles (no rally jump to keep, no campaign_stalled!)
    for keep_dist in (120, 200):
        c = army.Council()
        keeps = {1: (100, 200), 3: (100 + keep_dist, 200)}
        ha_x, sw_x = 104.0, 104.0
        held_ticks = 0
        release_gap = None
        for tick in range(1000, 8000, 40):
            s = _make_campaign_pic(
                tick=tick,
                melee_pos=(round(sw_x), 200),
                ranged_pos=(round(ha_x), 200),
                melee_n=8,
                ranged_n=12,
                keeps=keeps,
                defence={3: 6},
            )
            orders = c.decide(s)
            st = c._campaign_state
            assert st.last_recall_reason != "campaign_stalled", (
                f"fast-majority march stalled at {keep_dist} tiles!"
            )
            if st.phase == "stage" and not st.stage_released:
                held_ticks += 40
            if st.stage_released and held_ticks > 0:
                release_gap = abs(ha_x - sw_x)
                break
            for o in orders:
                if o["verb"] == "move":
                    tx = float(o["to"][0])
                    if 200 in o["units"]:
                        step = 40.0 / 10.7
                        ha_x = min(tx, ha_x + step) if tx > ha_x else max(tx, ha_x - step)
                    if 100 in o["units"]:
                        step = 40.0 / 32.0
                        sw_x = min(tx, sw_x + step) if tx > sw_x else max(tx, sw_x - step)
        assert held_ticks >= 400, f"expected full hold at {keep_dist} tiles, got {held_ticks}"
        assert release_gap is not None and release_gap <= army._CAMPAIGN_STAGE_RADIUS + 2

    # 3. Fast Knights + slow Swordsmen at 120 tiles WITH standing enemy gatehouse still hold cleanly!
    # Populate canonical `s["enemy_fortifications"]` (matching real `Player._extract_fortifications()`).
    c_gate = army.Council()
    keeps_g = {1: (100, 200), 3: (220, 200)}
    kn_x, sw_x = 104.0, 104.0
    held_gate = 0
    gap_gate = None
    gate_house = SimpleNamespace(owner=3, kind=facts.GATEHOUSE_SMALL_TYPE, corner=(212, 200))
    gate_fort = {
        "nr": 77,
        "type": facts.GATEHOUSE_SMALL_TYPE,
        "x": 212,
        "y": 200,
        "hp": 1200,
    }
    for tick in range(1000, 6000, 40):
        s = _make_campaign_pic(
            tick=tick,
            melee_pos=(round(sw_x), 200),
            ranged_pos=(round(kn_x), 200),
            melee_n=16,
            ranged_n=4,
            keeps=keeps_g,
            defence={3: 6},
        )
        s["houses"] = {77: gate_house}
        s["enemy_fortifications"] = {3: [dict(gate_fort)]}
        for i in range(8):
            s["positions"][100 + i] = (round(kn_x), 200)
            s["kinds"][100 + i] = facts.KNIGHT
        for i in range(8, 16):
            s["positions"][100 + i] = (round(sw_x), 200)
            s["kinds"][100 + i] = facts.ARAB_SWORDSMAN
        for i in range(4):
            s["positions"][200 + i] = (round(kn_x), 200)
            s["kinds"][200 + i] = facts.HORSE_ARCHER
        orders = c_gate.decide(s)
        st = c_gate._campaign_state
        if st.phase == "stage" and not st.stage_released:
            held_gate += 40
        if st.stage_released and held_gate > 0:
            gap_gate = abs(kn_x - sw_x)
            break
        for o in orders:
            if o["verb"] == "move":
                tx = float(o["to"][0])
                if 100 in o["units"]:
                    step = 40.0 / 10.7
                    kn_x = min(tx, kn_x + step) if tx > kn_x else max(tx, kn_x - step)
                if 108 in o["units"]:
                    step = 40.0 / 32.0
                    sw_x = min(tx, sw_x + step) if tx > sw_x else max(tx, sw_x - step)
    assert held_gate >= 400, f"gatehouse cancelled Knights hold (held={held_gate})"
    assert gap_gate is not None and gap_gate <= army._CAMPAIGN_STAGE_RADIUS + 2
    assert 77 in c_gate._campaign_state.known_gatehouses


def test_p02_mind_emergency_cache_invalidation_manual_pack_and_fortification_producer():
    """Astra P0.2-A/B/C full closure:
    - P0.2-A(i): 5 live assassins at tick 1200 -> dying state 111 at tick 1201 clears emergency_home_defense.
    - P0.2-A(ii): 5 live assassins at tick 1200 -> health 0 with living state 1 at tick 1201 clears emergency.
    - P0.2-A(iii): Ordinary unchanged sightings stay cached until exact effective_cadence_ticks boundary.
    - P0.2-A(iv): Fog/missing snapshot (no verified death) does NOT falsely invalidate emergency cache.
    - P0.2-A(v): Tick rewind resets transient Mind state & tracked home threats cleanly.
    - P0.2-B: `_ensure_mind_for_view()` never unbinds an explicitly/manually bound pack on unmapped character.
    - P0.2-C: Real `Player._extract_fortifications()` excludes hp<=0, state=3, traps 67/68 and feeds
      `Council._campaign()` `known_gatehouses`, `last_progress_tick`, and stale `out_of_reach` clearing."""

    def _view_at(tick: int, *, current_ai: int = 16):
        return {
            "view": run.MATCH_VIEW,
            "tick": tick,
            "seed": 42,
            "map": "Test",
            "players": [
                {
                    "slot": 2,
                    "team": 1,
                    "human_entry": 1,
                    "current_ai": current_ai,
                    "popularity": 8000,
                    "population": 24,
                    "housing": 32,
                    "tax_level": 3,
                    "rations": 2,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_fear": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fair": 0,
                    "goods": [0] * 24,
                },
                {"slot": 4, "team": 2, "human_entry": -1, "current_ai": 13, "goods": [0] * 24},
            ],
            "buildings": {f"2:{economy.MARKET_TYPE}": 1, f"4:{army.POST_TYPE}": 1},
            "units": {},
        }

    def _seen_at(tick: int, unit_rows, bldg_rows=()):
        return {
            "tick": tick,
            "units": {
                "columns": [
                    "number",
                    "owner",
                    "type",
                    "x",
                    "y",
                    "state",
                    "walk_x",
                    "walk_y",
                    "health",
                    "melee_target",
                ],
                "rows": [
                    [1, 2, facts.LORD, 100, 100, 1, 100, 100, 150000, 0],
                    [10, 2, facts.ARCHER, 103, 100, 1, 103, 100, 10000, 0],
                    *unit_rows,
                ],
            },
            "buildings": {
                "columns": ["number", "owner", "type", "x", "y", "health", "state"],
                "rows": list(bldg_rows),
            },
        }

    def _make_mind_player(fp: str):
        cfg = EngineBridgeConfig(enabled=True, fairness_profile=fp)
        pack = _pack_with("sovereign", fairness_profile=fp)
        p, _ = _make_player(slot=2, pack=pack, engine_config=cfg)
        p.castles = {2: (100, 100), 4: (280, 280)}
        p.standing = lambda _v: {2: (100, 100), 4: (280, 280)}
        p.leads = lambda _v: True
        return p

    live_5 = [[501 + i, 4, facts.ASSASSIN, 106, 100, 1, 106, 100, 15000, 0] for i in range(5)]
    dead_state111_5 = [
        [501 + i, 4, facts.ASSASSIN, 106, 100, 111, 106, 100, 1000, 0] for i in range(5)
    ]
    dead_hp0_5 = [[501 + i, 4, facts.ASSASSIN, 106, 100, 1, 106, 100, 0, 0] for i in range(5)]

    # (i) Live 5 assassins at tick 1200 -> dying state 111 at tick 1201 clears emergency_home_defense!
    for fp in ("fair_human_strict", "fair_vs_shc_ai"):
        p = _make_mind_player(fp)
        assert p.mind_engine.fairness.name == fp
        p.sight(_view_at(1200), _seen_at(1200, live_5))
        assert p.mind_decision is not None
        assert p.mind_decision.fairness_profile == fp
        assert p.mind_decision.military_intent.action == "emergency_home_defense"
        # Tick 1201: observed death via state=111 invalidates stale emergency immediately!
        p.sight(_view_at(1201), _seen_at(1201, dead_state111_5))
        assert p.mind_decision.military_intent.action != "emergency_home_defense"
        assert int(p.mind_state.store.get("home_threat_count", current_tick=1201).value) == 0

    # (ii) Zero HP with living state 1 also invalidates stale emergency immediately!
    p_hp0 = _make_mind_player("fair_human_strict")
    p_hp0.sight(_view_at(1200), _seen_at(1200, live_5))
    assert p_hp0.mind_decision.military_intent.action == "emergency_home_defense"
    p_hp0.sight(_view_at(1201), _seen_at(1201, dead_hp0_5))
    assert p_hp0.mind_decision.military_intent.action != "emergency_home_defense"
    assert int(p_hp0.mind_state.store.get("home_threat_count", current_tick=1201).value) == 0

    # (iii) Ordinary unchanged sightings stay strictly cached until exact effective_cadence_ticks!
    p_cache = _make_mind_player("fair_human_strict")
    eval_calls = []
    orig_eval = p_cache.mind_engine.evaluate

    def spy_eval(*a, **kw):
        eval_calls.append(a[0].tick)
        return orig_eval(*a, **kw)

    p_cache.mind_engine.evaluate = spy_eval
    p_cache.sight(_view_at(1200), _seen_at(1200, []))
    cadence = p_cache.mind_decision.effective_cadence_ticks
    assert eval_calls == [1200]
    p_cache.sight(_view_at(1201), _seen_at(1201, []))
    p_cache.sight(_view_at(1200 + cadence - 1), _seen_at(1200 + cadence - 1, []))
    assert eval_calls == [1200], "Unchanged sighting must stay cached before exact cadence boundary"
    p_cache.sight(_view_at(1200 + cadence), _seen_at(1200 + cadence, []))
    assert eval_calls == [1200, 1200 + cadence]

    # (iv) Fog / missing snapshot (no verified death) MUST NOT falsely invalidate emergency cache!
    p_fog = _make_mind_player("fair_human_strict")
    p_fog.sight(_view_at(1200), _seen_at(1200, live_5))
    assert p_fog.mind_decision.military_intent.action == "emergency_home_defense"
    # At tick 1201, assassins are simply absent (walked into fog / missing snapshot, NOT verified dead)
    p_fog.sight(_view_at(1201), _seen_at(1201, []))
    assert p_fog.mind_decision.military_intent.action == "emergency_home_defense"
    assert p_fog._mind_last_tick == 1200

    # (v) Tick rewind resets transient Mind state & tracked home threats cleanly!
    p_fog.sight(_view_at(1100), _seen_at(1100, []))
    assert p_fog._mind_last_tick == 1100
    assert p_fog.mind_decision.military_intent.action != "emergency_home_defense"
    assert p_fog._mind_home_threat_ids == set()

    # (vi) P0.2-B: Manual pack binding is NEVER unbound when view has an unmapped character!
    p_manual = _make_mind_player("fair_vs_shc_ai")
    assert p_manual._explicit_mind_pack is True
    p_manual._ensure_mind_for_view(_view_at(1300, current_ai=11))  # unmapped character
    assert p_manual.mind_pack is not None and p_manual.mind_engine is not None

    # (vii) P0.2-C: Real `_extract_fortifications()` producer contract (hp > 0, state != 3, no traps)
    # + end-to-end gatehouse tracking / removal / last_progress_tick / stale out_of_reach clearing!
    p_fort, _ = _make_player(slot=2)
    p_fort.castles = {2: (100, 100), 4: (220, 100)}
    p_fort.standing = lambda _v: {2: (100, 100), 4: (220, 100)}
    p_fort.leads = lambda _v: True
    bldg_rows = [
        [77, 4, facts.GATEHOUSE_SMALL_TYPE, 212, 100, 1200, 1],  # live gatehouse -> INCLUDED
        [78, 4, facts.TOWER_SQUARE_TYPE, 215, 105, 0, 1],  # zero-HP destroyed -> EXCLUDED
        [79, 4, facts.GATEHOUSE_LARGE_TYPE, 214, 100, 500, 3],  # rubble state=3 -> EXCLUDED
        [80, 4, 67, 205, 100, 100, 1],  # hidden killing pit -> EXCLUDED (L0)
        [81, 4, 68, 206, 100, 100, 1],  # hidden pitch ditch -> EXCLUDED (L0)
    ]
    pic_f = p_fort.sight(_view_at(1500), _seen_at(1500, [], bldg_rows=bldg_rows))
    forts_4 = pic_f["enemy_fortifications"][4]
    assert [f["nr"] for f in forts_4] == [77]
    assert forts_4[0]["hp"] == 1200

    # Feed real producer output into Council._campaign(): gatehouse tracked, then removed ->
    # updates `last_progress_tick` and clears stale `out_of_reach[enemy_lord]`!
    c_f = army.Council()
    keeps_f = {1: (100, 200), 3: (220, 200)}
    s_with_gate = _make_campaign_pic(
        tick=2000,
        melee_pos=(190, 200),
        ranged_pos=(185, 200),
        melee_n=14,
        ranged_n=6,
        keeps=keeps_f,
        defence={3: 4},
    )
    s_with_gate["enemy_fortifications"] = {3: [{**forts_4[0], "x": 212, "y": 200}]}
    c_f.decide(s_with_gate)
    assert c_f._campaign_state.known_gatehouses == {77}
    # Simulate stale lord unreachability while gatehouse was blocking
    enemy_lord = s_with_gate["enemy_lords"][3]
    c_f.out_of_reach[enemy_lord] = keeps_f[3]
    c_f._campaign_state.last_progress_tick = 1800

    # Now gatehouse falls (hp -> 0 excluded by real `_extract_fortifications()`)
    pic_f2 = p_fort.sight(
        _view_at(2120),
        _seen_at(2120, [], bldg_rows=[[77, 4, facts.GATEHOUSE_SMALL_TYPE, 212, 100, 0, 1]]),
    )
    assert pic_f2["enemy_fortifications"][4] == []
    s_gate_gone = _make_campaign_pic(
        tick=2120,
        melee_pos=(190, 200),
        ranged_pos=(185, 200),
        melee_n=14,
        ranged_n=6,
        keeps=keeps_f,
        defence={3: 4},
    )
    s_gate_gone["enemy_fortifications"] = {3: pic_f2["enemy_fortifications"][4]}
    c_f.decide(s_gate_gone)
    assert c_f._campaign_state.known_gatehouses == set()
    assert c_f._campaign_state.last_progress_tick == 2120
    assert enemy_lord not in c_f.out_of_reach
