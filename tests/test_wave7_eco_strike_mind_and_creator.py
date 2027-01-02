"""Wave 7C Offline Regression Suite:
1. Unconditional siege ammo sync & stone protection/procurement (`ai/run.py`, Astra P0 #4)
2. Economy seed-capital reserve & woodcutter collapse recovery (`ai/run.py`, Opus #2)
3. Massed assassin reinforcements & risk-scaled storm odds (`ai/brain/strike.py`, Opus #3)
4. Adaptive Mind ace switching across all 5 packs & `active_strategy` wiring (`ai/mind/decision.py`, `ai/run.py`, Opus #4)
5. Standalone Strategy Author CLI (`tools/creator.py`, Opus #5)
"""

from __future__ import annotations

import dataclasses
import json
import random
import subprocess
import sys
import types
from pathlib import Path

import pytest

from ai import corpus, facts
from ai import run as run_mod
from ai.brain import army, economy, growth, siege, situation, strike, works
from ai.hands import hands, wire
from ai.mind.decision import DecisionBundle, MindEngine, ScoredIntent
from ai.mind.profile import load_all_personalities, validate_pack
from tools import creator

REPO = Path(__file__).resolve().parent.parent


def _minimal_table():
    codes = (
        *run_mod.PLAN,
        *run_mod.COMFORTS,
        *run_mod.SAFETY,
        *run_mod.STORES,
        run_mod.ENGINEERS_GUILD,
    )
    return {
        code: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, code in enumerate(dict.fromkeys(codes))
    }


def _make_player(profile=None, slot=2):
    table = _minimal_table()
    p = run_mod.Player(
        lambda _c: [],
        table,
        lambda _f: "",
        lambda _m: None,
        slot=slot,
        profile=profile,
    )
    p.slot = slot
    p.home = (180, 180)
    p.cost = {code: 5 for code in p.types}
    p.cost[growth.HUT] = 5
    p.cost[growth.APPLE_FARM] = 5
    p.cost[works.FLETCHER] = 20
    p.price = {
        code: {"gold": 0, "wood": p.cost[code], "stone": 0, "iron": 0, "pitch": 0}
        for code in p.types
    }
    p.price[works.FLETCHER]["gold"] = 100
    p.buying = {
        works.WOOD: 4,
        works.STONE: 14,
        works.FRUIT: 8,
        works.LEATHER: 25,
    }
    p.prices = {
        works.WOOD: 1,
        works.STONE: 7,
        works.IRON: 23,
        works.PITCH: 20,
        works.ALE: 10,
        works.BOWS: 15,
        works.CROSSBOWS: 30,
    }
    return p


def _fake_bundle(
    *,
    active_strategy: str = "mil.raid_race",
    active_ace: str = "balanced_crown",
    mil_action: str = "launch_strike",
    primary_role: str = "mobile_skirmish",
    commit_attack: bool = True,
):
    mil = ScoredIntent(
        domain="military",
        action=mil_action,
        score=1.0,
        params={
            "primary_role": primary_role,
            "commit_attack": commit_attack,
        },
        gates=(),
    )
    eco = ScoredIntent(
        domain="economy",
        action="expand_economy",
        score=1.0,
        params={"payback_approved": True},
        gates=(),
    )
    team = ScoredIntent(
        domain="team",
        action="coordinate_passive",
        score=0.5,
        params={},
        gates=(),
    )
    port = ScoredIntent(
        domain="portfolio",
        action=f"hold_ace:{active_ace}",
        score=1.0,
        params={"active_strategy": active_strategy, "active_ace": active_ace},
        gates=(),
    )
    castle = ScoredIntent(domain="castle", action="hold", score=0.5, params={}, gates=())
    return DecisionBundle(
        tick=2000,
        me=2,
        load_epoch=0,
        active_strategy=active_strategy,
        active_ace=active_ace,
        switched_ace=False,
        wits_tier="tactician",
        fairness_profile="fair_human_strict",
        effective_cadence_ticks=16,
        portfolio_intent=port,
        economy_intent=eco,
        military_intent=mil,
        castle_intent=castle,
        team_intent=team,
        audit_trace=(),
    )


# ---------------------------------------------------------------------------
# 1. Unconditional Siege Ammo Sync & Stone Protection/Procurement (Astra P0 #4)
# ---------------------------------------------------------------------------


def test_unconditional_siege_sync_clears_pending_when_stone_below_10_and_procures_stone():
    """Catapult 629 regression (`stock 11->1->1->16`, `ammo 2->12->0->0`):
    - `lead()` ALWAYS syncs `siege_tracker` even when stone < 10.
    - Pending reload clears on `(stock=1, ammo=12)` instead of staying locked forever.
    - On `(stock=1, ammo=0)`, `trade()` protects stone and `supply()` buys up to `10 - stone` stone.
    - Once stone recovers to `16`, `lead()` immediately queues a fresh boulder reload!
    """
    p = _make_player(slot=2)
    reloaded_ids: list[int] = []
    bought_wares: list[tuple[int, int]] = []
    sold_wares: list[int] = []

    class _SiegeHands:
        tick = 3000

        def reload_siege(self, target_id, by_tribe=False):
            reloaded_ids.append(target_id)
            return True

        def buy(self, ware, lots=1):
            bought_wares.append((ware, lots))
            return lots

        def sell(self, ware):
            sold_wares.append(ware)
            return True

        def order(self, *_a, **_kw):
            return True

    p.hands = _SiegeHands()
    p.council.decide = lambda _pic: []
    p.council.trouble = []
    p.council.raids.claims = lambda: {}
    p.council.strikes.claims = lambda: {}
    p.council.strikes.front = lambda _pic: None

    def _pic(tick: int, stone: int, ammo: int, *, gold: int = 500, blind: bool = False):
        return {
            "tick": tick,
            "blind": blind,
            "home": (180, 180),
            "keeps": {1: (280, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": gold,
            "wood": 40,
            "stone": stone,
            "food": 60,
            "population": 20,
            "rations": 2,
            "goods": {works.WOOD: 40, works.STONE: stone, works.FRUIT: 60},
            "buildings": {
                economy.MARKET_TYPE: 1,
                p.types[growth.HUT]: 3,
                p.types[growth.APPLE_FARM]: 2,
            },
            "positions": {629: (210, 180)},
            "hostile": {},
            "threats": {},
            "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
            "siege_engines": (
                [] if blind else [{"nr": 629, "type": siege.facts.CATAPULT, "stone_ammo": ammo}]
            ),
        }

    # Step 1: stock=11, ammo=2 -> queues reload and marks 629 pending
    p.lead({"tick": 3000}, _pic(3000, stone=11, ammo=2))
    assert reloaded_ids == [629]
    assert 629 in p.siege_tracker.pending_reloads

    # Step 2: stock=1 (<10!), ammo=12 -> MUST still sync and clear pending_reloads!
    p.lead({"tick": 3040}, _pic(3040, stone=1, ammo=12))
    assert reloaded_ids == [629]  # did NOT call hands.reload_siege with stone < 10
    assert 629 not in p.siege_tracker.pending_reloads
    assert p.siege_tracker.ammo[629] == 12

    # Step 3: stock=1 (<10!), ammo=0 -> syncs ammo=0, protects stone in trade(), buys stone in supply()!
    pic_low = _pic(3080, stone=1, ammo=0, gold=500)
    p.lead({"tick": 3080}, pic_low)
    assert p.siege_tracker.ammo[629] == 0
    assert 629 not in p.siege_tracker.pending_reloads
    assert p._siege_reload_stone_deficit(pic_low) == 9

    # Blind view MUST NOT wipe live tracked engines!
    p.lead({"tick": 3090}, _pic(3090, stone=1, ammo=0, blind=True))
    assert 629 in p.siege_tracker.ammo

    # trade() protects stone below/at reload reserve (stone=9 and stone=14 -> 14-5 < 10)
    for protected_stone in (9, 14):
        sold_wares.clear()
        pic_tr = _pic(3100, stone=protected_stone, ammo=0, gold=500)
        p.trade({"tick": 3100}, pic_tr)
        assert works.STONE not in sold_wares

    # supply() buys up to ceil((10 - 1) / 5) = 2 lots of stone when gold > GOLD_RESERVE
    p.supply({"tick": 3100}, pic_low)
    stone_buys = [lots for ware, lots in bought_wares if ware == works.STONE]
    assert sum(stone_buys) == 2

    # Step 4: stock=16 (>=10!), ammo=0 -> reloads immediately (ZERO permanent pending lock!)
    p.lead({"tick": 3140}, _pic(3140, stone=16, ammo=0))
    assert reloaded_ids == [629, 629]

    # Step 5: engine destroyed (siege_engines=[]) with stone=0 -> still syncs and cleans up tracker!
    pic_dead = _pic(3200, stone=0, ammo=0)
    pic_dead["siege_engines"] = []
    p.lead({"tick": 3200}, pic_dead)
    assert p.siege_tracker.ammo == {}
    assert p.siege_tracker.pending_reloads == {}


# ---------------------------------------------------------------------------
# 2. Economy Seed-Capital Protection & Collapse Recovery (Opus #2)
# ---------------------------------------------------------------------------


def test_eco_seed_reserve_protects_workplace_capital_and_scales_by_strategy():
    """Sovereign idle-peasant surplus (`22 idle, 0 open jobs, <50 wood`) reserves payback seed
    capital scaled by `active_strategy`, drops to 0 during emergency defense, and leaves bare
    synthetic tests untouched."""
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    p = _make_player(profile=str(sov_path), slot=2)

    pic = {
        "tick": 2123,
        "gold": 400,
        "wood": 10,
        "stone": 10,
        "food": 40,
        "buildings": {
            economy.MARKET_TYPE: 1,
            army.POST_TYPE: 1,
            p.types[growth.HUT]: 3,
        },
        "goods": {works.WOOD: 10},
        "enemies": [1],
        "units": {facts.HORSE_ARCHER: 10},
        "hostile": {},
        "threats": {},
        "field_most": {},
        "approaching": {},
        "approaching_kinds": {},
        "home_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
    }

    r_eco = p._eco_seed_reserve(
        pic,
        _fake_bundle(active_strategy="eco.growth_first"),
        standing_combat=10,
        open_jobs=0,
        idle_peasants=22,
    )
    r_turtle = p._eco_seed_reserve(
        pic,
        _fake_bundle(active_strategy="mil.turtle_then_strike"),
        standing_combat=10,
        open_jobs=0,
        idle_peasants=22,
    )
    r_raid = p._eco_seed_reserve(
        pic,
        _fake_bundle(active_strategy="mil.raid_race"),
        standing_combat=10,
        open_jobs=0,
        idle_peasants=22,
    )
    r_emerg = p._eco_seed_reserve(
        pic,
        _fake_bundle(active_strategy="eco.growth_first", mil_action="emergency_home_defense"),
        standing_combat=10,
        open_jobs=0,
        idle_peasants=22,
    )
    assert r_eco > r_turtle > r_raid > 0
    assert r_emerg == 0

    # At 400g with `eco.growth_first`, discretionary Horse Archer recruitment MUST refuse to drain
    # seed capital (reason="eco_seed_reserve"), whereas at 1,670g it recruits while keeping floor!
    reckoned = dict(pic, strike_peasants=22, idle_peasants=22, unit_prices=p._live_unit_prices())
    bundle_eco = _fake_bundle(active_strategy="eco.growth_first")
    res_low = p._allocate_mind_force_plan(
        tick=2123,
        picture=pic,
        reckoned=reckoned,
        mind_bundle=bundle_eco,
        live_fight=army.FIGHT,
        wanted=None,
        quick=True,
        free=22,
        fire=22,
        gold=400,
        have={facts.HORSE_ARCHER: 10},
        standing_combat=10,
        n_enemies=1,
        open_jobs=0,
    )
    assert res_low is None
    assert p.last_mind_force_refusal["reason"] == "eco_seed_reserve"

    res_rich = p._allocate_mind_force_plan(
        tick=2123,
        picture=dict(pic, gold=1670),
        reckoned=dict(reckoned, gold=1670),
        mind_bundle=bundle_eco,
        live_fight=army.FIGHT,
        wanted=None,
        quick=True,
        free=22,
        fire=22,
        gold=1670,
        have={facts.HORSE_ARCHER: 10},
        standing_combat=10,
        n_enemies=1,
        open_jobs=0,
    )
    assert res_rich is not None
    # Press gold floor protects seed capital between views!
    assert p._last_mind_gold_floor >= army.GOLD_RESERVE + r_eco


def test_woodcutter_collapse_recovery_liquidates_buys_wood_blocks_troops_and_rebuilds_hut():
    """Ascension m1 Sovereign collapse (`0 huts, 4 gold, 0 wood, 25 idle peasants, surplus goods`):
    1. Non-emergency troop allocator refuses to spend recovery gold.
    2. `trade()` liquidates ONLY enough surplus goods (respecting SHC batch sizes & siege stone).
    3. `supply()` / `build_and_move()` buys 5 wood even when `gold_to_spare()` is negative.
    4. `wish()` immediately prioritizes `BT_WOODCUTTERSHUT` once wood >= hut_wood even after opening!
    """
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    p = _make_player(profile=str(sov_path), slot=2)
    p.settled = True
    p.opening = False
    p.chest_seen = 1200  # simulates negative gold_to_spare under normal logic

    sold_wares: list[int] = []
    bought_wares: list[tuple[int, int]] = []

    class _CollapseHands:
        tick = 11600

        def sell(self, ware):
            sold_wares.append(ware)
            return True

        def buy(self, ware, lots=1):
            bought_wares.append((ware, lots))
            return lots

    p.hands = _CollapseHands()
    # Active catapult protects its 10 stone during liquidation!
    p.siege_tracker.sync([{"nr": 901, "type": siege.facts.CATAPULT, "stone_ammo": 10}])

    pic_collapsed = {
        "tick": 11600,
        "blind": True,
        "gold": 4,
        "wood": 0,
        "stone": 10,  # protected by active catapult!
        "food": 25,
        "population": 40,
        "popularity": 75,
        "tax_level": 3,
        "rations": 2,
        "food_part": 0.0,
        "ale": 0.0,
        "weekly_change_without_tax": 0.0,
        "goods": {
            works.WOOD: 0,
            works.STONE: 10,
            works.PITCH: 3,  # < 5 -> sells all 3 (3 * 20g = 60g >= 20g recovery target!)
            works.IRON: 10,  # must NOT be sold once pitch alone covers 20g recovery!
            works.FRUIT: 25,
        },
        "buildings": {
            economy.MARKET_TYPE: 1,
            army.POST_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 0,
            p.types[growth.APPLE_FARM]: 2,
        },
        "enemies": [1],
        "keeps": {1: (80, 80), 2: (180, 180)},
        "units": {facts.HORSE_ARCHER: 8},
        "hostile": {},
        "threats": {},
        "field_most": {},
        "approaching": {},
        "approaching_kinds": {},
        "home_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
    }

    # 1. Discretionary troop recruitment is blocked while collapsed with low gold (even at 180g)
    pic_low_gold = dict(pic_collapsed, gold=150)
    reckoned = dict(
        pic_low_gold, strike_peasants=25, idle_peasants=25, unit_prices=p._live_unit_prices()
    )
    blocked = p._allocate_mind_force_plan(
        tick=11600,
        picture=pic_low_gold,
        reckoned=reckoned,
        mind_bundle=_fake_bundle(active_strategy="mil.raid_race"),
        live_fight=army.FIGHT,
        wanted=None,
        quick=False,
        free=25,
        fire=25,
        gold=150,
        have={facts.HORSE_ARCHER: 8},
        standing_combat=8,
        n_enemies=1,
        open_jobs=0,
    )
    assert blocked is None
    assert p.last_mind_force_refusal["reason"] in ("eco_collapse_recovery", "eco_seed_reserve")

    # 2. trade() liquidates PITCH (3 pieces -> 60g) and STOPS before touching IRON or protected STONE!
    p.trade({"tick": 11600}, pic_collapsed)
    assert sold_wares == [works.PITCH]
    assert works.STONE not in sold_wares

    # 3. Once 24g arrives from liquidation, supply() buys 1 lot (5 wood) despite chest_seen=1200!
    pic_post_sale = dict(pic_collapsed, tick=11640, gold=24)
    p.supply({"tick": 11640}, pic_post_sale)
    assert (works.WOOD, 1) in bought_wares

    # 4. Once 5 wood arrives, wish() immediately prioritizes BT_WOODCUTTERSHUT even with opening done!
    p.trees = [(185, 185)]
    pic_with_wood = dict(pic_collapsed, tick=11680, gold=4, wood=5)
    s_state = {
        "wood": 5,
        "population": 40,
        "housing": 48,
        "peasants": 25,
        "open_jobs": 0,
        "have": {
            growth.GRANARY: 1,
            economy.MARKET: 1,
            economy.POST: 1,
            growth.HOVEL: 5,
            growth.APPLE_FARM: 4,
            growth.HUT: 0,
        },
        "workers": {},
    }
    p.next_of_opening = lambda *_a, **_kw: None
    p.choice = lambda *_a, **_kw: (growth.APPLE_FARM, works.FRUIT, "worth", 10.0)
    p.comforts = lambda *_a, **_kw: economy.INN
    code, chosen, _begins = p.wish(pic_with_wood, s_state, 11680)
    assert code == growth.HUT
    assert chosen is None


# ---------------------------------------------------------------------------
# 3. Massed Assassin Strikes & Risk-Scaled Storm Odds (`ai/brain/strike.py`)
# ---------------------------------------------------------------------------


def _strike_picture(men, *, tick=20000, foes=(), means=None, **more):
    from tests.open_ground import Ground

    meadow = Ground((150, 140), (279, 269))
    home, keep, lord_at = (160, 200), (250, 200), (252, 202)
    at = men if isinstance(men, dict) else dict.fromkeys(men, home)
    foes_d = dict(foes)
    his = {}
    for kind, tile in foes_d.values():
        if kind != facts.LORD and strike.apart(tile, keep) <= 40:
            his[kind] = his.get(kind, 0) + 1
    s = {
        "me": 2,
        "tick": tick,
        "home": home,
        "keeps": {2: home, 4: keep},
        "enemies": [4],
        "positions": dict(at),
        "kinds": dict.fromkeys(at, facts.ASSASSIN),
        "army": {"melee": sorted(at), "ranged": [], "raiders": []},
        "idle": [],
        "threats": {},
        "approaching_kinds": {},
        "home_kinds": {},
        "hostile": {nr: tile for nr, (_k, tile) in foes_d.items()},
        "hostile_kinds": {nr: k for nr, (k, _t) in foes_d.items()},
        "lord_tiles": {4: lord_at},
        "enemy_lords": {4: 900},
        "defence_kinds": {4: his},
        "field_kinds": {},
        "houses": {1: strike.raid.House(1, 4, facts.POST_TYPE, (254, 200))},
        "unreachable": {},
        "means": means,
    }
    s.update(more)
    s.setdefault("scene", meadow.looks(s))
    return s


def test_strike_batches_reinforcements_no_one_man_trickle():
    """Follow-up reinforcements behind a dispatched squad hold until a batch of 3-5 men assembles
    instead of trickling out 1 man at a time."""
    strikes = strike.Strikes()
    plan = strike.aims.Plan(
        None,
        strike.aims.Aim(4, "lord", 12, 500.0, 1000.0, waits=strike.SURVEY),
        12,
        0.5,
    )
    strikes.aims.choose = lambda *_a: plan
    means_slow = {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 80.0}

    # First squad of 6 departs and is still marching (not yet storming!)
    first = list(range(101, 107))
    orders1 = strikes.decide(_strike_picture(first, tick=20000, means=means_slow))
    assert orders1 and strikes.out == set(first)
    marching = dict.fromkeys(first, (185, 200))

    # 1, 2, 3 newly trained reinforcements arrive at home -> batch for plan.men=12 is 4:
    # MUST hold at home for 1, 2, and 3 men!
    for n_new, t in ((1, 20040), (2, 20080), (3, 20120)):
        new_men = {200 + i: (160, 200) for i in range(n_new)}
        strikes.decide(_strike_picture(marching | new_men, tick=t, means=means_slow))
        assert strikes.out == set(first), f"should not trickle {n_new} reinforcement(s)"

    # Once 4 reinforcements assemble -> batch departs together!
    four_men = {200 + i: (160, 200) for i in range(4)}
    strikes.decide(_strike_picture(marching | four_men, tick=20160, means=means_slow))
    assert strikes.out == set(first) | set(four_men)

    # When an active squad IS storming the enemy lord right now, even 1 reinforcement rushes out!
    strikes.squads[0].storm = types.SimpleNamespace(runs=True, chance=0.6)
    strikes._press = lambda *_a: None
    strikes.decide(
        _strike_picture(marching | four_men | {301: (160, 200)}, tick=20180, means=means_slow)
    )
    assert 301 in strikes.out


def test_strike_blocks_suicide_storms_scales_with_risk_quantile_and_gathers_nearby():
    """Blocks 8%/18% suicide storms, scales min_storm_odds with `risk_quantile`, preserves narrow
    desperate overrides, and prefers gathering nearby assassins (`t <= 300, n >= 2`)."""
    out = (215, 200)
    men = {101 + i: out for i in range(11)}
    means_live = {"gold": 1500, "income": 1.0, "fire": 0, "arrivals": 80.0}
    troop = [(0, strike.FULL)] * 11

    strikes = strike.Strikes()
    strikes._anew = lambda _s, _e, m=0.0: 5000.0 if m else 4000.0
    strikes._over = lambda _s, _e, _r, _t, _b=0.0: 1200.0  # would otherwise pass _over < _anew!

    # 8% and 18% suicide storms are ALWAYS rejected across cautious, balanced, and aggressive
    for rq in (0.2, 0.5, 0.8):
        s = _strike_picture(men, means=means_live, risk_quantile=rq)
        assert strikes._pays(s, 4, (500.0, 0.08, 10.0, 300.0), troop) is False
        assert strikes._pays(s, 4, (500.0, 0.18, 9.0, 300.0), troop) is False

    # 40% storm: rejected for cautious (0.2 -> floor 0.50) and balanced (0.5 -> floor 0.425),
    # accepted for aggressive (0.8 -> floor 0.35)!
    assert (
        strikes._pays(
            _strike_picture(men, means=means_live, risk_quantile=0.2),
            4,
            (500.0, 0.40, 6.0, 300.0),
            troop,
        )
        is False
    )
    assert (
        strikes._pays(
            _strike_picture(men, means=means_live, risk_quantile=0.5),
            4,
            (500.0, 0.40, 6.0, 300.0),
            troop,
        )
        is False
    )
    assert (
        strikes._pays(
            _strike_picture(men, means=means_live, risk_quantile=0.8),
            4,
            (500.0, 0.40, 6.0, 300.0),
            troop,
        )
        is True
    )

    # Desperate override: critically wounded enemy lord (< 25% HP) allows low-odds finisher!
    s_crit = _strike_picture(
        men,
        means=means_live,
        risk_quantile=0.2,
        lords_health={4: 25000},  # 25k / 150k = 16.7% < 25%
    )
    assert strikes._pays(s_crit, 4, (500.0, 0.22, 6.0, 300.0), troop) is True

    # Gather nearby: 4 assassins arriving in 180 ticks (`<= 300`) stops a 55% storm in `_think`!
    sq_strikes = strike.Strikes()
    sq_strikes.begun = True
    squad = strike.Squad(sorted(men), 4, [out], 19900, inside=True)
    sq_strikes.squads = [squad]
    press = types.SimpleNamespace(
        reckoned=(1500.0, 0.55, 5.0, 350.0),
        men=troop,
        hers=11,
        meets=0.0,
        brings=12.0,
        worth=6000.0,
    )
    did: list[str] = []
    sq_strikes._storm = lambda *_a: press
    sq_strikes._pays = lambda *_a: True
    sq_strikes._later = lambda *_a, **_kw: 9.0  # lower raw rate than `now=12.0`
    sq_strikes._coming = lambda *_a: [(180.0, 4)]
    sq_strikes._wave = lambda *_a: strike.Wave({}, 0.0, 0.0, 100.0, {})
    sq_strikes._prey = lambda *_a: {}
    sq_strikes._go_at_him = lambda *_a: did.append("storm")

    s_gather = _strike_picture(men, tick=20000, means=means_live, risk_quantile=0.5)
    sq_strikes._think(s_gather, squad, {})
    assert did == [], "should gather nearby assassins arriving in 180 ticks instead of 55% storm"
    assert squad.poor is False


# ---------------------------------------------------------------------------
# 4. Adaptive Mind Ace Switching (All 5 Packs) & `active_strategy` Wiring
# ---------------------------------------------------------------------------


def test_all_five_packs_preserve_neutral_primary_and_switch_across_postures():
    """Every shipped personality keeps its primary ace on neutral opening AND activates >= 2
    distinct aces cleanly across varied opponent postures, eco slack, threats, and army ratios."""
    packs = load_all_personalities()
    assert len(packs) == 5
    uniform = dict.fromkeys(("rush", "raid", "eco_boom", "turtle", "siege_mass"), 0.2)
    rng = random.Random(2026)

    for pid, pack in packs.items():
        engine = MindEngine(pack)
        primary_ace = next(
            a.id for a in pack.portfolio.aces if a.strategy == pack.portfolio.primary_strategy
        )

        # 1. Neutral calm opening MUST keep signature primary ace & primary strategy!
        st0 = engine.new_state(1)
        st0.last_switch_tick = 0
        intent0, switched0 = engine._score_portfolio(
            st0, 5000, uniform, 0, 0.5, False, False, l0_win_prob=0.5
        )
        assert intent0.params["active_ace"] == primary_ace, pid
        assert intent0.params["active_strategy"] == pack.portfolio.primary_strategy, pid
        assert switched0 is False, pid

        # 2. Posture/eco/threat/army sweep MUST switch non-trivially and reach >= 2 distinct aces!
        seen_aces: set[str] = set()
        switches = 0
        for _ in range(1000):
            raw = [rng.gammavariate(0.5, 1.0) for _ in range(5)]
            tot = sum(raw)
            posture = dict(
                zip(
                    ("rush", "raid", "eco_boom", "turtle", "siege_mass"),
                    [v / tot for v in raw],
                    strict=True,
                )
            )
            st = engine.new_state(1)
            st.last_switch_tick = 0
            ht = rng.choices([0, 0, 0, 1, 2, 3, 5], k=1)[0]
            eco_s = rng.random()
            win_p = rng.uniform(0.15, 0.90)
            intent, sw = engine._score_portfolio(
                st, 5000, posture, ht, eco_s, False, False, l0_win_prob=win_p
            )
            seen_aces.add(intent.params["active_ace"])
            if sw:
                switches += 1

        assert switches > 0, f"{pid} never switched aces across 1,000 scenarios"
        assert len(seen_aces) >= 2, f"{pid} only reached {seen_aces}"


def test_run_wires_active_strategy_into_risk_quantile_and_campaign_mass():
    """`ai/run.py` `lead()` propagates `active_strategy`, strategy-nudged `risk_quantile`, and
    strategy-modulated `campaign_min_army` into `council.decide(picture)`."""
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    p = _make_player(profile=str(sov_path), slot=2)
    captured: list[dict] = []
    p.council.decide = lambda pic: captured.append(dict(pic)) or []
    p.council.trouble = []
    p.council.raids.claims = lambda: {}
    p.council.strikes.claims = lambda: {}
    p.council.strikes.front = lambda _pic: None

    base_pic = {
        "tick": 2500,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (280, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 1000,
        "wood": 60,
        "stone": 30,
        "food": 60,
        "positions": {},
        "hostile": {},
        "threats": {},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
    }

    for strat in ("mil.raid_race", "eco.growth_first", "mil.turtle_then_strike"):
        p.mind_decision = _fake_bundle(active_strategy=strat, mil_action="launch_strike")
        p.lead({"tick": 2500}, base_pic)

    raid_pic, eco_pic, turtle_pic = captured
    # Risk appetite: raid_race (+0.08) > eco_growth (0.0) > turtle_then_strike (-0.08)
    assert raid_pic["risk_quantile"] == pytest.approx(eco_pic["risk_quantile"] + 0.08, abs=1e-6)
    assert turtle_pic["risk_quantile"] == pytest.approx(eco_pic["risk_quantile"] - 0.08, abs=1e-6)
    # Campaign mass bar: raid_race < eco.growth_first < mil.turtle_then_strike
    assert raid_pic["campaign_min_army"] < eco_pic["campaign_min_army"]
    assert eco_pic["campaign_min_army"] < turtle_pic["campaign_min_army"]
    assert raid_pic["campaign_harass_enabled"] is True


# ---------------------------------------------------------------------------
# 5. Standalone Strategy Author CLI (`tools/creator.py`, Opus #5)
# ---------------------------------------------------------------------------


def test_creator_cli_end_to_end_scaffold_compile_validate_and_simulate(tmp_path, capsys):
    """End-to-end CLI verification of `scaffold` -> `compile` -> `validate` -> `simulate-switches`."""
    author_path = tmp_path / "iron_wolf.author.json"
    pack_path = tmp_path / "iron_wolf.pack.json"
    policy_path = tmp_path / "iron_wolf.policy.json"

    # 1. scaffold
    rc = creator.main(["scaffold", str(author_path), "--name", "Iron Wolf", "--archetype", "siege"])
    assert rc == 0
    assert author_path.is_file()
    author_data = json.loads(author_path.read_text(encoding="utf-8"))
    assert author_data["schema"] == "strategy-author.v1"
    assert author_data["name"] == "Iron Wolf"

    # 2. validate author JSON
    assert creator.main(["validate", str(author_path)]) == 0
    out_val_author = capsys.readouterr().out
    assert "PASS validate (strategy-author.v1)" in out_val_author

    # 3. compile -> ai-pack.v2 + policy
    rc = creator.main(
        [
            "compile",
            str(author_path),
            "--out",
            str(pack_path),
            "--policy-out",
            str(policy_path),
        ]
    )
    assert rc == 0
    assert pack_path.is_file() and policy_path.is_file()
    compiled_pack = validate_pack(json.loads(pack_path.read_text(encoding="utf-8")))
    assert compiled_pack.id == "iron_wolf"

    # 4. validate compiled ai-pack.v2
    assert creator.main(["validate", str(pack_path)]) == 0
    out_val_pack = capsys.readouterr().out
    assert "PASS validate (ai-pack.v2)" in out_val_pack

    # 5. simulate-switches (--json)
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(pack_path), "--json"]) == 0
    sim_report = json.loads(capsys.readouterr().out)
    assert sim_report["pack_id"] == "iron_wolf"
    assert len(sim_report["scenarios"]) == 10
    assert len(sim_report["distinct_aces_activated"]) >= 2
    by_scen = {row["scenario"]: row for row in sim_report["scenarios"]}
    assert by_scen["neutral"]["dwell_passed"] is True
    assert by_scen["neutral"]["active_strategy"] == compiled_pack.portfolio.primary_strategy
    assert by_scen["post_crisis_recovery"]["dwell_passed"] is True
    assert (
        by_scen["post_crisis_recovery"]["active_strategy"]
        == compiled_pack.portfolio.primary_strategy
    )

    # 6. Fail-closed rejection on bad JSON
    bad_path = tmp_path / "broken.json"
    bad_path.write_text(json.dumps({"schema": "strategy-author.v1", "bogus": 1}), encoding="utf-8")
    assert creator.main(["validate", str(bad_path)]) != 0

    # 7. Real subprocess CLI smoke test across all 5 shipped personalities
    sovereign_json = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "tools" / "creator.py"),
            "simulate-switches",
            str(sovereign_json),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Distinct aces reached:" in proc.stdout
    assert "post_crisis_recovery" in proc.stdout
    assert "Sovereign" in proc.stdout


# ---------------------------------------------------------------------------
# 6. Wave 7.1B Review Finding Regressions (Opus P1/P2 + Astra P0/P1/P2)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("pop", [44, 46, 48])
def test_zero_hut_collapse_preempts_real_next_of_opening_hovel_and_never_builds_hopfarm(pop):
    """Opus P1-1: At pop 44/46/48 with 48 housing, REAL `next_of_opening()` returns `BT_HOVEL`
    (6 wood), making `opening=True`. Collapse recovery MUST preempt hovel/opening/hopfarm, buy
    emergency wood even while `self.opening` is True, wait when wood < hut_wood, and rebuild
    `BT_WOODCUTTERSHUT` once wood >= 5."""
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    p = _make_player(profile=str(sov_path), slot=2)
    p.settled = True
    p._seen_huts = True
    p.cost[growth.HOVEL] = 6
    p.cost[growth.HUT] = 5
    p.cost[works.HOP_FARM] = 5
    p.price[growth.HOVEL] = {"gold": 0, "wood": 6, "stone": 0, "iron": 0, "pitch": 0}
    p.price[works.HOP_FARM] = {"gold": 0, "wood": 5, "stone": 0, "iron": 0, "pitch": 0}
    p.price[growth.HUT] = {"gold": 0, "wood": 5, "stone": 0, "iron": 0, "pitch": 0}
    p.trees = [(185, 185)]

    s_base = {
        "wood": 5,
        "population": pop,
        "housing": 48,
        "peasants": 18,
        "open_jobs": 0,
        "have": {
            growth.GRANARY: 1,
            growth.MARKET: 1,
            growth.POST: 1,
            growth.HOVEL: 5,
            growth.APPLE_FARM: 4,
            growth.HUT: 0,
        },
        "workers": {},
    }
    # Confirm REAL `next_of_opening()` genuinely returns BT_HOVEL at pop 44/46/48 vs 48 housing!
    assert p.next_of_opening(s_base, 11680) == growth.HOVEL

    pic = {
        "tick": 11680,
        "blind": True,
        "gold": 4,
        "wood": 5,
        "stone": 0,
        "food": 30,
        "population": pop,
        "housing": 48,
        "rations": 2,
        "goods": {works.WOOD: 5, works.FRUIT: 30},
        "buildings": {
            economy.MARKET_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 0,
        },
        "enemies": [1],
    }
    p.choice = lambda *_a, **_kw: (works.HOP_FARM, works.HOPS, "worth", 12.0)
    p.comforts = lambda *_a, **_kw: economy.INN

    # With 5 wood: MUST choose BT_WOODCUTTERSHUT, NEVER BT_HOPFARM or BT_HOVEL!
    code, chosen, _begins = p.wish(pic, s_base, 11680)
    assert code == growth.HUT
    assert chosen is None

    # With 3 wood (< 5) and a cheap 2-wood workplace: MUST return None rather than spending wood!
    p.cost[works.HOP_FARM] = 2
    code_wait, chosen_wait, _ = p.wish(dict(pic, wood=3), dict(s_base, wood=3), 11680)
    assert code_wait is None and chosen_wait is None

    # In shopping() with 0 wood & spare gold: BT_WOODCUTTERSHUT is strictly FIRST in wanted!
    p.cost[works.HOP_FARM] = 5
    pic_buy = dict(pic, gold=500, wood=0, goods={works.WOOD: 0, works.FRUIT: 30})
    wanted, lots = p.shopping(pic_buy, dict(s_base, wood=0), 11680)
    assert wanted and wanted[0][0] == growth.HUT
    assert lots >= 1

    # In build_and_move() with self.opening=True (due to HOVEL) and chest_seen=1200 (negative spare):
    # MUST still trigger emergency wood buy!
    bought: list[tuple[int, int]] = []

    class _BuyHands:
        tick = 11680

        def buy(self, ware, lots=1):
            bought.append((ware, lots))
            return lots

    p.hands = _BuyHands()
    p.opening = True
    p.chest_seen = 1200
    p.build = lambda *_a, **_kw: []
    pic_low = dict(pic, gold=24, wood=0, goods={works.WOOD: 0, works.FRUIT: 30})
    p.build_and_move({"tick": 11680}, pic_low)
    assert (works.WOOD, 1) in bought


def test_woodcutter_collapse_stone_survival_fallback_and_fresh_spare_in_supply():
    """Opus P2 #4 + P2 #7:
    - With 12 stone (protected by an active catapult) and 0 other goods at 4 gold, collapse
      liquidation runs its survival fallback pass and sells stone so the castle rebuilds a hut.
    - `supply()` recomputes `spare` AFTER emergency wood purchase so downstream ale/variety buys
      never double-count gold already spent on wood."""
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    p = _make_player(profile=str(sov_path), slot=2)
    p.settled = True
    p._seen_huts = True
    p.siege_tracker.sync([{"nr": 901, "type": siege.facts.CATAPULT, "stone_ammo": 10}])

    sold: list[int] = []
    bought: list[tuple[int, int]] = []

    class _Hands:
        tick = 11600

        def sell(self, ware):
            sold.append(ware)
            return True

        def buy(self, ware, lots=1):
            bought.append((ware, lots))
            return lots

    p.hands = _Hands()

    # Case 1 (Opus P2 #4): ONLY 12 stone (12 - 5 = 7 < keep_stone=10) + 0 other goods + 4 gold
    pic_stone_only = {
        "tick": 11600,
        "blind": True,
        "gold": 4,
        "wood": 0,
        "stone": 12,
        "food": 25,
        "population": 40,
        "popularity": 75,
        "tax_level": 3,
        "rations": 2,
        "food_part": 0.0,
        "ale": 0.0,
        "weekly_change_without_tax": 0.0,
        "goods": {works.WOOD: 0, works.STONE: 12, works.FRUIT: 25},
        "buildings": {
            economy.MARKET_TYPE: 1,
            p.types[growth.GRANARY]: 1,
            p.types[growth.HUT]: 0,
            p.types[growth.APPLE_FARM]: 2,
        },
        "enemies": [1],
        "keeps": {1: (80, 80), 2: (180, 180)},
    }
    p.trade({"tick": 11600}, pic_stone_only)
    assert sold == [works.STONE], "must fall back to selling siege stone when no other goods exist"

    # Case 2 (Opus P2 #7): supply() buys 1 lot of wood (20g) from 160g gold leaving 140g;
    # with GOLD_RESERVE=100, post-wood spare is 40g (< 1 lot of ale at 100g = 5 * 20g).
    # Stale pre-wood spare would have been 60g (enough for 1 lot of ale at 50g = 5 * 10g)!
    p2 = _make_player(profile=str(sov_path), slot=2)
    p2.settled = True
    p2._seen_huts = True
    p2.buying[works.ALE] = 10  # 1 lot = 50g
    p2.price[economy.INN] = {"gold": 0, "wood": 20, "stone": 0, "iron": 0, "pitch": 0}
    p2.inns_due = 1
    p2.slots = [(works.ALE, 0, 10, (180, 180))]
    bought.clear()
    p2.hands = _Hands()

    # Gold = GOLD_RESERVE + 60g = 160g:
    # - Pre-wood spare = 60g (>= 50g ale lot -> stale spare would buy ale!)
    # - Emergency wood buy spends 20g -> gold drops to 140g -> fresh spare = 40g (< 50g -> NO ale!)
    gold_start = army.GOLD_RESERVE + 60
    pic_sup = {
        "tick": 11640,
        "blind": True,
        "gold": gold_start,
        "wood": 0,
        "stone": 0,
        "food": 40,
        "population": 20,
        "rations": 2,
        "goods": {works.WOOD: 0, works.ALE: 0, works.FRUIT: 40},
        "buildings": {
            economy.MARKET_TYPE: 1,
            p2.types[growth.GRANARY]: 1,
            p2.types[economy.INN]: 1,
            p2.types[growth.HUT]: 0,
        },
        "enemies": [],
    }
    p2.supply({"tick": 11640}, pic_sup)
    assert (works.WOOD, 1) in bought
    assert not any(ware == works.ALE for ware, _ in bought), (
        f"stale spare double-spent emergency wood gold on ale: {bought}"
    )


def test_campaign_harass_enabled_meaningfully_gated_by_strategy_and_pack():
    """Opus P2 #3: `campaign_harass_enabled` is explicitly False under `mil.turtle_then_strike`
    and under `eco.growth_first` for low-mobile_skirmish packs with < 12 ranged, while True under
    `mil.raid_race`."""
    eco_path = REPO / "ai" / "personalities" / "eco_boomer" / "ai.json"
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"

    def _run_lead(profile_path, active_strategy, ranged_count):
        p = _make_player(profile=str(profile_path), slot=2)
        seen: list[dict] = []
        p.council.decide = lambda pic: seen.append(dict(pic)) or []
        p.council.trouble = []
        p.council.raids.claims = lambda: {}
        p.council.strikes.claims = lambda: {}
        p.council.strikes.front = lambda _pic: None
        p.mind_decision = _fake_bundle(active_strategy=active_strategy, mil_action="launch_strike")
        pic = {
            "tick": 2500,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (280, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": 1000,
            "wood": 60,
            "stone": 30,
            "food": 60,
            "positions": {},
            "hostile": {},
            "threats": {},
            "army": {"melee": [], "ranged": list(range(1, ranged_count + 1)), "raiders": []},
        }
        p.lead({"tick": 2500}, pic)
        return seen[-1]

    assert _run_lead(sov_path, "mil.raid_race", 4)["campaign_harass_enabled"] is True
    assert _run_lead(sov_path, "mil.turtle_then_strike", 20)["campaign_harass_enabled"] is False
    assert _run_lead(eco_path, "eco.growth_first", 8)["campaign_harass_enabled"] is False
    assert _run_lead(eco_path, "eco.growth_first", 14).get("campaign_harass_enabled", True) is True
    # Sovereign has high mobile_skirmish share (> 0.25), so eco.growth_first keeps skirmishing
    assert _run_lead(sov_path, "eco.growth_first", 6).get("campaign_harass_enabled", True) is True


def test_mind_identity_preservation_and_post_crisis_calm_recovery_for_all_five_packs():
    """Opus P1-2 & P2 #1:
    - All 5 packs keep their signature primary strategy in neutral AND ordinary mid-game castles.
    - All 5 packs (especially Sovereign hyst=0.16 and EcoBoomer hyst=0.30) exit post-crisis
      turtle cleanly back to their primary ace after 1 dwell in calm neutral state.
    - `tools/creator.py` verifies post-dwell neutral AND post-crisis recovery for all 5 packs."""
    packs = load_all_personalities()
    uniform = dict.fromkeys(("rush", "raid", "eco_boom", "turtle", "siege_mass"), 0.20)
    midgame_castle = {
        "rush": 0.03,
        "raid": 0.16,
        "eco_boom": 0.45,
        "turtle": 0.30,
        "siege_mass": 0.06,
    }

    for pid, pack in packs.items():
        engine = MindEngine(pack)
        primary_ace = next(
            a.id for a in pack.portfolio.aces if a.strategy == pack.portfolio.primary_strategy
        )

        # 1. Ordinary mid-game castle (typical real-match posture + eco_slack=1.85) holds primary!
        st_mid = engine.new_state(1)
        st_mid.last_switch_tick = 0
        it_mid, _ = engine._score_portfolio(
            st_mid, 5000, midgame_castle, 0, 1.85, False, False, l0_win_prob=0.65
        )
        assert it_mid.params["active_strategy"] == pack.portfolio.primary_strategy, pid

        # 2. Post-crisis calm recovery: crisis -> turtle -> 1 dwell later in calm -> primary ace!
        st = engine.new_state(1)
        it_crisis, _ = engine._score_portfolio(
            st, 200, uniform, 5, 0.3, False, False, l0_win_prob=0.25, home_crisis=True
        )
        assert it_crisis.params["active_strategy"] == "mil.turtle_then_strike", pid
        it_calm, _ = engine._score_portfolio(
            st,
            200 + pack.portfolio.min_phase_dwell_ticks + 10,
            uniform,
            0,
            0.5,
            False,
            False,
            l0_win_prob=0.5,
            home_crisis=False,
        )
        assert it_calm.params["active_ace"] == primary_ace, (
            f"{pid} stuck in post-crisis turtle: {it_calm.params}"
        )
        assert it_calm.params["active_strategy"] == pack.portfolio.primary_strategy, pid

        # 3. creator.simulate_pack_switches verifies post-dwell neutral, recovery & 3/3 aces!
        rep = creator.simulate_pack_switches(pack)
        assert len(rep["distinct_aces_activated"]) == 3, f"{pid}: {rep['distinct_aces_activated']}"
        by_s = {r["scenario"]: r for r in rep["scenarios"]}
        assert by_s["neutral"]["dwell_passed"] is True
        assert by_s["neutral"]["active_strategy"] == pack.portfolio.primary_strategy
        assert by_s["post_crisis_recovery"]["dwell_passed"] is True
        assert by_s["post_crisis_recovery"]["active_strategy"] == pack.portfolio.primary_strategy


def test_watched_preserves_wire_line_and_wrapped_attributes():
    """Astra P0 #3: `Player.watched()` attaches `_wire_line` and `__wrapped__` so transport
    helpers can deterministically recover the live `wire.Line`."""
    line = wire.Line(lambda _cmds: ["OK"])
    p = run_mod.Player(line.ask, _minimal_table(), lambda _f: "", lambda _m: None, slot=2)
    assert getattr(p.send, "_wire_line", None) is line
    assert getattr(p.send, "__wrapped__", None) == line.ask

    # Double-wrapping still exposes the underlying wire.Line!
    wrapped_again = p.watched(p.send)
    assert getattr(wrapped_again, "_wire_line", None) is line
    assert getattr(wrapped_again, "__wrapped__", None) is p.send

    # Plain callable gets _wire_line=None and __wrapped__=fn
    plain = lambda _cmds: []  # noqa: E731
    w_plain = p.watched(plain)
    assert getattr(w_plain, "_wire_line", "sentinel") is None
    assert getattr(w_plain, "__wrapped__", None) is plain


def test_live_uid_propagation_clears_stale_siege_reload_reservation_end_to_end():
    """Astra P1 #4: UID change `5001 -> 9999` on the SAME unit `nr` flowing through
    `situation.units_seen -> situation.read -> Player._extract_own_siege -> Player.lead()`
    immediately clears the stale reload reservation without leaking hidden enemy assassin UIDs."""
    p = _make_player(slot=2)
    reloaded: list[int] = []

    class _Hands:
        tick = 4000

        def reload_siege(self, target_id, by_tribe=False):
            reloaded.append(target_id)
            return True

    p.hands = _Hands()
    p.council.decide = lambda _pic: []
    p.council.trouble = []
    p.council.raids.claims = lambda: {}
    p.council.strikes.claims = lambda: {}
    p.council.strikes.front = lambda _pic: None

    keeps = {1: (280, 180), 2: (180, 180)}

    def _raw_view(tick: int, stone: int):
        goods = [0] * 24
        goods[facts.EYE_GOODS_INDEX["STONE"]] = stone
        goods[facts.EYE_GOODS_INDEX["GOLD"]] = 500
        goods[facts.EYE_GOODS_INDEX["WOOD"]] = 50
        return {
            "tick": tick,
            "players": [
                {"slot": 1, "team": 1, "goods": [0] * 24},
                {
                    "slot": 2,
                    "team": 2,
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
                    "goods": goods,
                },
            ],
            "units": {},
            "buildings": {"2:26": 1},
        }

    cols = [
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
        "stone_ammo",
        "uid",
    ]
    # Include a far-away hidden enemy assassin (nr=999, uid=7777) to verify no UID fairness leak!
    table_1 = {
        "columns": cols,
        "rows": [
            [1, 2, facts.LORD, 180, 180, 1, 180, 180, 150000, 0, -1, 1001],
            [629, 2, siege.facts.CATAPULT, 200, 180, 1, 200, 180, 10000, 0, 2, 5001],
            [999, 1, facts.ASSASSIN, 275, 180, 2, 275, 180, 10000, 0, -1, 7777],
        ],
    }
    v1 = _raw_view(4000, stone=12)
    u1 = situation.units_seen(table_1, me=2)
    assert any(u["nr"] == 629 and u.get("uid") == 5001 for u in u1)
    pic1 = situation.read(v1, u1, keeps, me=2)
    assert pic1["unit_uids"].get(629) == 5001
    assert 999 not in pic1["unit_uids"], "hidden enemy assassin UID must never leak into unit_uids"
    p._extract_own_siege(pic1, table_1)
    assert pic1["siege_engines"][0]["uid"] == 5001

    # Queue reload for catapult 629 (uid=5001) -> pending_reloads[629] == 2
    p.lead(v1, pic1)
    assert reloaded == [629]
    assert 629 in p.siege_tracker.pending_reloads
    assert p.siege_tracker.engine_uids[629] == 5001

    # Next tick: slot 629 reused by a NEW catapult with uid=9999 (German 'kennung' alias too!),
    # same ammo=2, stone=2 (< 10 so no fresh reload is dispatched): old pending MUST clear!
    cols_de = [*cols[:-1], "kennung"]
    table_2 = {
        "columns": cols_de,
        "rows": [
            [1, 2, facts.LORD, 180, 180, 1, 180, 180, 150000, 0, -1, 1001],
            [629, 2, siege.facts.CATAPULT, 200, 180, 1, 200, 180, 10000, 0, 2, 9999],
        ],
    }
    v2 = _raw_view(4040, stone=2)
    u2 = situation.units_seen(table_2, me=2)
    pic2 = situation.read(v2, u2, keeps, me=2)
    p._extract_own_siege(pic2, table_2)
    assert pic2["siege_engines"][0]["uid"] == 9999

    p.lead(v2, pic2)
    assert 629 not in p.siege_tracker.pending_reloads
    assert p.siege_tracker.engine_uids[629] == 9999


def test_siege_sync_before_hand_on_reserved_stone_deficit_and_ascension_half_ammo():
    """Astra P1 #5 + P2 #1:
    - `hand_on()` raising `hands.NoAnswer` STILL observes `ammo 2 -> 12` and clears pending!
    - Stock 16 with 10 reserved (engine A pending) + second empty engine B triggers 4-stone deficit!
    - Ascension `siege_half_ammo=True` produces `boulders_added=10` (Vanilla produces `20`)."""
    p = _make_player(slot=2)
    reloaded: list[int] = []

    class _Hands:
        tick = 5000

        def reload_siege(self, target_id, by_tribe=False):
            reloaded.append(target_id)
            return True

    p.hands = _Hands()
    p.council.decide = lambda _pic: []
    p.council.trouble = []
    p.council.raids.claims = lambda: {}
    p.council.strikes.claims = lambda: {}
    p.council.strikes.front = lambda _pic: None

    def _pic(tick: int, stone: int, engines: list[dict]):
        return {
            "tick": tick,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (280, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": 600,
            "wood": 40,
            "stone": stone,
            "food": 60,
            "positions": {},
            "hostile": {},
            "threats": {},
            "army": {"melee": [], "ranged": [], "raiders": []},
            "siege_engines": engines,
        }

    # 1. Queue reload on engine 629 at ammo=2
    p.lead(
        {"tick": 5000},
        _pic(5000, stone=12, engines=[{"nr": 629, "type": siege.facts.CATAPULT, "stone_ammo": 2}]),
    )
    assert 629 in p.siege_tracker.pending_reloads

    # 2. Next tick: `hand_on()` raises `hands.NoAnswer`, yet ammo 2 -> 12 MUST STILL be observed!
    def _boom(*_a, **_kw):
        raise hands.NoAnswer("unrelated move timeout")

    p.hand_on = _boom
    with pytest.raises(hands.NoAnswer):
        p.lead(
            {"tick": 5040},
            _pic(
                5040,
                stone=2,
                engines=[{"nr": 629, "type": siege.facts.CATAPULT, "stone_ammo": 12}],
            ),
        )
    assert 629 not in p.siege_tracker.pending_reloads
    assert p.siege_tracker.ammo[629] == 12

    # 3. Stock 16 with 10 reserved for pending engine A (629) + empty engine B (630) -> deficit 4!
    p.siege_tracker.sync(
        [
            {"nr": 629, "type": siege.facts.CATAPULT, "stone_ammo": 2},
            {"nr": 630, "type": siege.facts.CATAPULT, "stone_ammo": 0},
        ],
        tick=5080,
    )
    p.siege_tracker.reserve_reload(629, tick=5080)
    assert p.siege_tracker.pending_stone_reserved == 10
    pic_two = _pic(
        5080,
        stone=16,
        engines=[
            {"nr": 629, "type": siege.facts.CATAPULT, "stone_ammo": 2},
            {"nr": 630, "type": siege.facts.CATAPULT, "stone_ammo": 0},
        ],
    )
    assert p._siege_reload_stone_deficit(pic_two) == 4

    # 4. Ascension `siege_half_ammo=True` emits `boulders_added=10` (Vanilla emits `20`)!
    p_asc = _make_player(slot=2)
    p_asc.hands = _Hands()
    p_asc.rules = dataclasses.replace(corpus.VANILLA, siege_half_ammo=True)
    orders_asc = p_asc.reload_siege_engines(
        5100,
        _pic(
            5100,
            stone=15,
            engines=[{"nr": 701, "type": siege.facts.CATAPULT, "stone_ammo": 0, "tribe": 5}],
        ),
    )
    assert len(orders_asc) == 1
    assert orders_asc[0].boulders_added == 10

    orders_asc_tribe = p_asc.reload_siege_engines(
        5120,
        _pic(
            5120,
            stone=25,
            engines=[{"nr": 702, "type": siege.facts.CATAPULT, "stone_ammo": 0, "tribe": 7}],
        ),
        prefer_tribe_mode=True,
    )
    assert len(orders_asc_tribe) == 1
    assert orders_asc_tribe[0].boulders_added == 10

    p_van = _make_player(slot=2)
    p_van.hands = _Hands()
    orders_van = p_van.reload_siege_engines(
        5100,
        _pic(5100, stone=15, engines=[{"nr": 703, "type": siege.facts.CATAPULT, "stone_ammo": 0}]),
    )
    assert len(orders_van) == 1
    assert orders_van[0].boulders_added == 20


@pytest.mark.parametrize(
    "slow_means",
    [
        {"gold": 0, "income": 0.02, "fire": 10, "arrivals": 80.0},  # 3,000 ticks/man by gold
        {"gold": 0, "income": 0.001, "fire": 10, "arrivals": 80.0},  # 60,000 ticks/man by gold
        {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 3000.0},  # 3,000 ticks/man by fire
        {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 550.0},  # 1,650 total > 1,500 cap
    ],
)
def test_strike_reinforcement_batch_wait_cap_releases_waiting_men_when_slow(slow_means):
    """Opus P2 #2: 1-3 waiting reinforcements NEVER sit idle for 6,000 ticks when recruit wait
    exceeds the finite batching cap (per_man > 600 or total fill_wait > 1500), while fast
    recruitment (arrivals=80-150) continues to batch cleanly."""
    strikes = strike.Strikes()
    plan = strike.aims.Plan(
        None,
        strike.aims.Aim(4, "lord", 12, 500.0, 1000.0, waits=strike.SURVEY),
        12,
        0.5,
    )
    strikes.aims.choose = lambda *_a: plan
    fast_means = {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 120.0}

    first = list(range(101, 107))
    orders1 = strikes.decide(_strike_picture(first, tick=20000, means=fast_means))
    assert orders1 and strikes.out == set(first)
    marching = dict.fromkeys(first, (185, 200))

    # Fast recruitment (120 ticks/man -> fill_wait=360 <= 1500): holds 1 waiting man for batch!
    strikes.decide(_strike_picture(marching | {201: (160, 200)}, tick=20040, means=fast_means))
    assert 201 not in strikes.out

    # Slow recruitment (exceeds 600 ticks/man or 1500 total cap): releases waiting man cleanly!
    strikes.decide(_strike_picture(marching | {201: (160, 200)}, tick=20080, means=slow_means))
    assert 201 in strikes.out


def test_wave72_live_unit_uid_end_to_end_tables_lists_and_fairness_masking():
    """Astra P1 (2e720be):
    1. `bridge/villagestudio/logik.lua` emits `uid` (Unit + 0x98, OpenSHC Unit.hpp:96) masked to -1
       for foreign units, and `ai/record/tables.py` accepts `"uid"` in `UNIT_COLUMNS`.
    2. Through real `Player.lists()` -> `situation.units_seen` -> `situation.read` -> `_extract_own_siege`
       -> `lead()`, replacing catapult slot 629 from uid=5001 to uid=9999 clears pending reload and
       frees all 10 reserved stone.
    3. Direct `situation.read()` NEVER exposes foreign/hidden assassin UID 7777 even when enemy keep
       is absent, and shared `MatchCache` neutralizes unit `uid` (-1) while keeping building `uid`."""
    from ai.brain import situation
    from ai.record import tables as record_tables

    lua_src = (REPO / "bridge" / "villagestudio" / "logik.lua").read_text(encoding="utf-8")
    assert "munition uid" in lua_src
    assert "readInt(u + 0x98)" in lua_src
    assert record_tables.UNIT_COLUMNS.get("uid") == "uid"

    header = " ".join(record_tables.UNIT_COLUMNS.keys())
    b_header = " ".join(record_tables.BUILDING_COLUMNS.keys())

    def _unit_row(nr, owner, utype, x, y, hp, state, ammo, uid):
        vals = [
            nr,
            owner,
            utype,
            x,
            y,
            hp,
            state,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            x,
            y,
            0,
            0,
            0,
            0,
            0,
            0,
            -1,
            0,
            0,
            ammo,
            uid,
        ]
        return " ".join(str(v) for v in vals)

    lagebild_t1 = "\n".join(
        [
            "tick 4000",
            header,
            _unit_row(1, 2, facts.LORD, 180, 180, 150000, 1, -1, 1001),
            _unit_row(629, 2, siege.facts.CATAPULT, 200, 180, 10000, 1, 2, 5001),
            _unit_row(999, 1, facts.ASSASSIN, 275, 180, 10000, 2, -1, -1),
        ]
    )
    lagebild_t2 = "\n".join(
        [
            "tick 4040",
            header,
            _unit_row(1, 2, facts.LORD, 180, 180, 150000, 1, -1, 1001),
            _unit_row(629, 2, siege.facts.CATAPULT, 200, 180, 10000, 1, 2, 9999),
            _unit_row(999, 1, facts.ASSASSIN, 275, 180, 10000, 2, -1, -1),
        ]
    )
    gebaeude_txt = "\n".join(
        [
            b_header,
            "10 2 1 180 180 5000 4242 1 0 0 0 0 0 180 180",
        ]
    )

    state = {"units_txt": lagebild_t1}
    reloaded: list[int] = []

    class _ProdHands:
        tick = 4000

        def everything(self, _read_file, _home):
            return state["units_txt"], gebaeude_txt

        def reload_siege(self, target_id, by_tribe=False):
            reloaded.append(target_id)
            return True

    cache = run_mod.MatchCache()
    p = _make_player(slot=2)
    p.match_cache = cache
    p.hands = _ProdHands()
    p.read_file = lambda _name: ""
    p.council.decide = lambda _pic: []
    p.council.trouble = []
    p.council.raids.claims = lambda: {}
    p.council.strikes.claims = lambda: {}
    p.council.strikes.front = lambda _pic: None

    seen1 = p.lists(4000)
    assert "uid" in seen1["units"]["columns"]
    u1 = situation.units_seen(seen1["units"], me=2)

    def _eye_view(tick: int, stone: int):
        goods = [0] * 24
        goods[facts.EYE_GOODS_INDEX["STONE"]] = stone
        goods[facts.EYE_GOODS_INDEX["GOLD"]] = 500
        goods[facts.EYE_GOODS_INDEX["WOOD"]] = 50
        return {
            "view": facts.MATCH_VIEW,
            "tick": tick,
            "players": [
                {"slot": 1, "team": 1, "goods": [0] * 24},
                {
                    "slot": 2,
                    "team": 2,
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
                    "goods": goods,
                },
            ],
            "buildings": {"2:26": 1},
            "units": {},
        }

    view1 = _eye_view(4000, stone=12)
    pic1 = situation.read(view1, u1, {2: (180, 180)}, me=2)
    p._extract_own_siege(pic1, seen1["units"])
    assert pic1["unit_uids"].get(629) == 5001
    assert 999 not in pic1["unit_uids"]
    assert pic1["siege_engines"][0]["uid"] == 5001

    # Queue reload -> reserves 10 stone for uid=5001
    p.lead(view1, pic1)
    assert reloaded == [629]
    assert p.siege_tracker.pending_reloads == {629: 2}
    assert p.siege_tracker.pending_stone_reserved == 10

    # Multi-seat cache sharing neutralizes unit `uid` (-1) for Seat 3 without wiping building `uid`!
    p3 = _make_player(slot=3)
    p3.match_cache = cache
    p3.hands = _ProdHands()
    p3.read_file = lambda _name: ""
    seen3 = p3.lists(4000)
    u3_cols = seen3["units"]["columns"]
    u3_uid_idx = u3_cols.index("uid")
    assert all(r[u3_uid_idx] == -1 for r in seen3["units"]["rows"])
    b3_cols = seen3["buildings"]["columns"]
    assert seen3["buildings"]["rows"][0][b3_cols.index("uid")] == 4242

    # Direct situation.read() with synthetic enemy assassin UID 7777 & absent enemy keep MUST NOT leak!
    direct_units = [
        {"nr": 1, "owner": 2, "type": facts.LORD, "x": 180, "y": 180, "uid": 1001},
        {"nr": 999, "owner": 1, "type": facts.ASSASSIN, "x": 275, "y": 180, "uid": 7777},
    ]
    pic_direct = situation.read(view1, direct_units, {2: (180, 180)}, me=2)
    assert pic_direct["unit_uids"] == {1: 1001}
    assert 999 not in pic_direct["unit_uids"]

    # Tick 4040: slot 629 replaced with new catapult uid=9999 (stone=2 < 10) -> reservation cleared!
    state["units_txt"] = lagebild_t2
    seen2 = p.lists(4040)
    u2 = situation.units_seen(seen2["units"], me=2)
    view2 = _eye_view(4040, stone=2)
    pic2 = situation.read(view2, u2, {2: (180, 180)}, me=2)
    p._extract_own_siege(pic2, seen2["units"])
    assert pic2["siege_engines"][0]["uid"] == 9999

    p.lead(view2, pic2)
    assert p.siege_tracker.pending_reloads == {}
    assert p.siege_tracker.pending_stone_reserved == 0
    assert p.siege_tracker.engine_uids[629] == 9999
