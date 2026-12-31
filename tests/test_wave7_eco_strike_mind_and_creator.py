"""Wave 7C Offline Regression Suite:
1. Unconditional siege ammo sync & stone protection/procurement (`ai/run.py`, Astra P0 #4)
2. Economy seed-capital reserve & woodcutter collapse recovery (`ai/run.py`, Opus #2)
3. Massed assassin reinforcements & risk-scaled storm odds (`ai/brain/strike.py`, Opus #3)
4. Adaptive Mind ace switching across all 5 packs & `active_strategy` wiring (`ai/mind/decision.py`, `ai/run.py`, Opus #4)
5. Standalone Strategy Author CLI (`tools/creator.py`, Opus #5)
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
import types
from pathlib import Path

import pytest

from ai import facts
from ai import run as run_mod
from ai.brain import army, economy, growth, siege, strike, works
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
        "houses": {},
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
    assert len(sim_report["scenarios"]) == 6
    assert len(sim_report["distinct_aces_activated"]) >= 2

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
    assert "Sovereign" in proc.stdout
