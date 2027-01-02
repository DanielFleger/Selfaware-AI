"""Focused offline tests for live game rules, balance-mod overlays, combat tables,
focus-fire tactics, same-tick resource ledger, travel-adjusted economy valuation,
prior-key canonicalization, and per-balance memory isolation.

All tests run 100% offline with synthetic balance overlays (no external mod checkout
or game installation required).
"""

from __future__ import annotations

import json
import os
import struct
import sys
from dataclasses import replace

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from ai import facts  # noqa: E402
from ai.brain import (  # noqa: E402
    battle,
    economy,
    forest,
    ground,
    growth,
    ledger,
    riders,
    tactics,
    takings,
    works,
)
from ai.corpus import (  # noqa: E402
    VANILLA,
    balance_fingerprint,
    from_rebalancer_json,
    physics_fingerprint,
    probe,
    schema,
)
from ai.record.yield_memory import YieldMemory  # noqa: E402


def _synthetic_ascension_rules():
    """Self-contained Ascension-like balance overlay for deterministic offline tests."""
    return from_rebalancer_json(
        {
            "buildings": {
                "Marketplace": {"cost": [0, 0, 0, 0, 0]},
                "Woodcutter": {"cost": [5, 0, 0, 0, 0]},
                "Hovel": {"cost": [5, 0, 0, 0, 0]},
                "Granary": {"cost": [5, 0, 0, 0, 0]},
                "Apple orchard": {"cost": [3, 0, 0, 0, 15]},
                "Dairy farm": {"cost": [7, 0, 0, 0, 15]},
                "Wheat farm": {"cost": [13, 0, 0, 0, 15]},
                "Chapel": {"cost": [0, 10, 0, 0, 75]},
                "Blacksmith": {"cost": [20, 6, 2, 0, 0]},
                "Armourer": {"cost": [20, 12, 6, 0, 0]},
                "Mercenary post": {"cost": [0, 0, 0, 0, 50]},
            },
            "resources": {
                "Wood": {"buy": 15, "sell": 5},
                "Stone": {"buy": 70, "sell": 35, "baseDelivery": 8, "skirmishBonus": False},
                "Iron": {"buy": 270, "sell": 135, "baseDelivery": 2, "skirmishBonus": False},
                "Cheese": {"buy": 60, "sell": 30, "baseDelivery": 4, "skirmishBonus": True},
                "Apples": {"buy": 40, "sell": 15},
                "Swords": {"buy": 360, "sell": 180},
            },
            "units": {
                "Arabian horse archer": {"goldCost": 110, "health": 20000},
                "Arabian archer": {"goldCost": 90, "health": 14000},
                "European archer": {"goldCost": 12, "health": 11000},
                "Arabian swordsman": {
                    "goldCost": 100,
                    "health": 42000,
                    "arrowDamage": 400,
                    "xbowDamage": 3200,
                    "baseMeleeDamage": 140,
                },
                "European spearman": {"meleeDamageVs": {"European knight": 65}},
            },
            "ranges": {
                "horse_archer_range": 40,
                "arabbow_range": 40,
                "archer_range": 40,
            },
            "taxation": {
                "gold": [-1.5, -0.75, 0.0, 0.25, 0.45, 0.70, 1.0, 1.4, 1.9, 2.5, 3.2, 4.0],
                "popularity": [700, 500, 0, -25, -50, -100, -150, -200, -300, -400, -500, -600],
            },
        },
        base=VANILLA,
        name="synthetic_ascension",
    )


# ---------------------------------------------------------------------------
# 1. Single Source of Truth (ai/facts.py) & Live Combat Tables (battle.py)
# ---------------------------------------------------------------------------


def test_facts_melee_matrix_and_battle_table_omit_assassins_for_fairness():
    assert len(facts.MELEE_MATRIX_80X80) == 80
    assert all(len(row) == 80 for row in facts.MELEE_MATRIX_80X80)
    assert facts.can_unit_melee(facts.SWORDSMAN) is True
    assert facts.can_unit_melee(facts.CATAPULT) is False

    # Fairness contract: battle tables must never carry an assassin-count entry
    vanilla_tbl = facts.battle_table()
    assert "assassins" not in vanilla_tbl
    assert "assassins" not in battle.table_for_rules(VANILLA)

    mod = _synthetic_ascension_rules()
    mod_tbl = battle.table_for_rules(mod)
    assert "assassins" not in mod_tbl
    assert battle.is_immutable_table(mod_tbl)
    assert mod_tbl["health"][facts.ARAB_SWORDSMAN] == 42000
    assert mod_tbl["melee"][facts.SPEARMAN][facts.KNIGHT] == 65
    assert mod.unit_range[facts.HORSE_ARCHER] == 40
    assert VANILLA.unit_range[facts.HORSE_ARCHER] == 54

    # Live rules alter battle forecasts cleanly without mutating the Vanilla baseline
    assert battle.needed({facts.SWORDSMAN: 10}, facts.ARAB_SWORDSMAN, mod_tbl) < battle.needed(
        {facts.SWORDSMAN: 10}, facts.ARAB_SWORDSMAN, battle.table_for_rules(VANILLA)
    )
    assert battle.gets_at(facts.HORSE_ARCHER, facts.SWORDSMAN, mod_tbl) is True
    assert battle.caught({facts.SWORDSMAN: 5}, facts.HORSE_ARCHER, mod_tbl) == {facts.SWORDSMAN: 5}
    assert battle.caught({facts.HORSE_ARCHER: 3}, facts.SWORDSMAN, mod_tbl) == {}


# ---------------------------------------------------------------------------
# 2. Focus-Fire Tactics, Live Ranges, Siege Half-Damage & One-Shot Guards
# ---------------------------------------------------------------------------


def test_tactics_live_range_siege_half_damage_strict_oneshot_and_zero_damage_guard():
    mod = _synthetic_ascension_rules()

    # Live weapon range changes targeting reach (54 Vanilla vs 40 modded)
    shooter = {"nr": 1, "type": facts.HORSE_ARCHER, "x": 100, "y": 100}
    target_48 = {"nr": 2, "type": facts.SWORDSMAN, "x": 148, "y": 100}
    assert tactics.assign_focus_fire([shooter], [target_48], rules=VANILLA) == {1: 2}
    assert tactics.assign_focus_fire([shooter], [target_48], rules=mod) == {}

    # OpenSHC processEntityDamageToUnit.cpp:250-252: siege victims take halved non-siege shots
    vanilla_snap = tactics.resolve_combat_snapshot(rules=VANILLA)
    dmg_ram = tactics.shot_damage(facts.CROSSBOWMAN, facts.BATTERING_RAM, snapshot=vanilla_snap)
    raw_bolt = vanilla_snap.bolt_damage[facts.BATTERING_RAM]
    assert dmg_ram == raw_bolt // 2

    # Strict `>` siege one-shot threshold (damage == threshold does NOT one-shot; +1 does)
    threshold = vanilla_snap.siege_one_shot_threshold
    eq_rules = from_rebalancer_json(
        {"units": {"European swordsman": {"ballistaBoltDamage": threshold}}},
        base=VANILLA,
        name="eq_threshold",
    )
    gt_rules = from_rebalancer_json(
        {"units": {"European swordsman": {"ballistaBoltDamage": threshold + 1}}},
        base=VANILLA,
        name="gt_threshold",
    )
    assert tactics.is_siege_one_shot(facts.BALLISTA, facts.SWORDSMAN, rules=eq_rules) is False
    assert tactics.is_siege_one_shot(facts.BALLISTA, facts.SWORDSMAN, rules=gt_rules) is True

    # Zero-damage immunity guard: siege shooter dealing 0 damage must NOT receive wasted shots
    zero_siege_rules = from_rebalancer_json(
        {"units": {"European swordsman": {"ballistaBoltDamage": 0}}},
        base=VANILLA,
        name="zero_ballista",
    )
    ballista = {"nr": 10, "type": facts.BALLISTA, "x": 100, "y": 100}
    immune_enemy = {"nr": 20, "type": facts.SWORDSMAN, "x": 110, "y": 100}
    assert tactics.shot_damage(facts.BALLISTA, facts.SWORDSMAN, rules=zero_siege_rules) == 0.0
    assert tactics.assign_focus_fire([ballista], [immune_enemy], rules=zero_siege_rules) == {}

    # Protected shooters are excluded and excess shooters spill without overkill
    shooters = [{"nr": i, "type": facts.CROSSBOWMAN, "x": 100, "y": 100} for i in range(1, 7)]
    weak_enemies = [
        {"nr": 101, "type": facts.ARCHER, "x": 112, "y": 100},
        {"nr": 102, "type": facts.ARCHER, "x": 114, "y": 100},
    ]
    assigned = tactics.assign_focus_fire(
        shooters,
        weak_enemies,
        rules=VANILLA,
        protected_shooters={1},
    )
    assert 1 not in assigned
    assert set(assigned.values()) == {101, 102}

    # Horse-archer kiting and anti-projectile zig-zag weaving respect live range & rally cap
    kite = tactics.horse_archer_kite_step(
        unit_id=7,
        unit_pos=(100, 100),
        enemies=[{"nr": 99, "type": facts.SWORDSMAN, "x": 105, "y": 100}],
        rules=mod,
    )
    assert kite.action == "kite_back"
    assert kite.destination[0] < 100

    weave_plan = tactics.plan_anti_projectile_weave(
        start=(100, 100),
        goal=(130, 100),
        threats=[{"nr": 88, "type": facts.CROSSBOWMAN, "x": 120, "y": 110}],
        rules=VANILLA,
    )
    assert weave_plan.active_threats == (facts.CROSSBOWMAN,)
    assert 1 <= len(weave_plan.waypoints) <= facts.MAX_RALLY_POINTS


# ---------------------------------------------------------------------------
# 3. Same-Tick Resource Reservation Ledger (ledger.py)
# ---------------------------------------------------------------------------


def test_resource_ledger_prevents_overcommit_and_deduplicates_shared_defense_claims():
    led = ledger.ResourceLedger()
    led.begin_look(100, gold=300, stone=20, wood=40, peasants=6, defense_chest_floor=100)

    # Discretionary spend cannot dip below defense_chest_floor (300 - 100 = 200 spare)
    assert led.reserve("offense", gold=250) is None
    tok_eco = led.reserve("economy", gold=120, stone=12, wood=20, peasants=2, label="build:smith")
    assert tok_eco is not None
    assert led.available("stone") == pytest.approx(8.0)
    assert led.available("wood") == pytest.approx(20.0)

    # Independent second stone consumer sums rather than taking max -> 12 + 12 > 20 refused!
    assert led.reserve("fortification", stone=12) is None
    tok_wall = led.reserve("fortification", stone=8, label="build:tower")
    assert tok_wall is not None
    assert led.available("stone") == pytest.approx(0.0)

    # Releasing restores capacity; committing ties it to a pending spend until settled
    assert led.release(tok_wall) is True
    assert led.available("stone") == pytest.approx(8.0)
    assert led.commit(tok_eco) is True
    led.begin_look(110, gold=300, stone=20, wood=40, peasants=6, defense_chest_floor=100)
    # Unsettled pending command still holds its stone across the next look tick
    assert led.available("stone") == pytest.approx(8.0)
    assert led.settle(tok_eco.token_id) is True
    assert led.available("stone") == pytest.approx(20.0)

    # Shared claim group deduplicates overlapping defense reserves via max() instead of sum()
    led.begin_look(120, gold=500, stone=0, wood=0, peasants=0, defense_chest_floor=0)
    led.reserve(purpose="watch_chest", gold=200, shared_claim_id="defense_coverage")
    led.reserve(purpose="lord_guard", gold=150, shared_claim_id="defense_coverage")
    assert led.reserved("gold") == pytest.approx(200.0)
    assert led.available("gold") == pytest.approx(300.0)


# ---------------------------------------------------------------------------
# 4. Travel-Adjusted Economy, Prior-Key Canonicalization & 4-Week Household
# ---------------------------------------------------------------------------


def test_economy_value_by_way_prior_key_canonicalization_and_4week_household():
    mod = _synthetic_ascension_rules()

    # Near placements strictly out-value far placements for travel-sensitive chains
    near_fruit = economy.value_by_way(works.FRUIT, 6.0, rules=VANILLA, sell_price=4.0)
    far_fruit = economy.value_by_way(works.FRUIT, 42.0, rules=VANILLA, sell_price=4.0)
    assert near_fruit > far_fruit > 0.0

    # Vanilla prior keys unify Steam / Clean.zip / Hillclimb aliases while isolating balance mods
    canonical = economy.canonical_prior_key(VANILLA, "141_steam")
    assert canonical == economy.canonical_prior_key(VANILLA, "vanilla_clean")
    mod_key = economy.canonical_prior_key(mod, "ascension")
    assert canonical != mod_key

    priors = {
        "measured": [
            {
                "game": canonical,
                "balance_fingerprint": balance_fingerprint(VANILLA),
                "worth": {"fruit": 11.5},
            },
            {
                "game": mod_key,
                "balance_fingerprint": balance_fingerprint(mod),
                "worth": {"cheese": 19.0},
            },
        ]
    }
    assert economy.resolve_prior_entry(priors, VANILLA, instance_name="141_clean") == {
        works.FRUIT: 11.5
    }
    assert economy.resolve_prior_entry(priors, mod, instance_name="ascension") == {
        works.CHEESE: 19.0
    }
    # Modded balance NEVER falls back to Vanilla prior entry
    other_mod = replace(mod, name="other_mod", tax=replace(mod.tax, neutral_level=4))
    assert economy.resolve_prior_entry(priors, other_mod, instance_name="custom_other_mod") == {}

    # 4-week household solver & peasant arrival forecast
    arrivals_hi = economy.forecast_peasant_arrivals(
        popularity=100.0, ticks=800, housing_free=30, population=20
    )
    arrivals_lo = economy.forecast_peasant_arrivals(
        popularity=40.0, ticks=800, housing_free=30, population=20
    )
    assert arrivals_hi["arrivals"] > 0 and arrivals_lo["arrivals"] == 0

    plan_van = economy.solve_household_4week(
        population=40,
        current_pop=8500,
        gold=400,
        food_available=120.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        food_inflow_per_week=10.0,
        food_unit_price=8.0,
    )
    plan_mod = economy.solve_household_4week(
        population=40,
        current_pop=8500,
        gold=400,
        food_available=120.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=mod,
        food_inflow_per_week=10.0,
        food_unit_price=12.0,
    )
    assert 0 <= plan_van["rations"] <= 4
    assert 0 <= plan_mod["rations"] <= 4

    # Sub-50 discrete 5-lot affordability guard: with 15 gold (cannot buy a 40g 5-lot) no impossible buy
    sub50_state = {
        "popularity": 42.0,
        "weekly_change_without_tax": 0.0,
        "food": 0,
        "food_part": 0.0,
        "rations": 2,
        "population": 40,
        "housing": 58,
        "ale": 0.0,
        "religion": 0.0,
        "gold": 15,
    }
    rations_sub50 = economy.household(
        sub50_state, growing=True, food_price=4.0, made=0.0, buy=8.0, gold=15, rules=VANILLA
    )[0]
    assert rations_sub50 == 0


# ---------------------------------------------------------------------------
# 5. Live-Rules Forest, Takings (L0 Fairness + Unpriced Safety), and Riders
# ---------------------------------------------------------------------------


def test_forest_takings_and_riders_live_rules_and_fairness():
    mod = _synthetic_ascension_rules()

    # Forest: empty store & inaccessible tree guards, bounded marginal losses, live rules
    trees = {(104, 100): 8, (105, 100): 8, (106, 100): 8, (130, 100): 8}
    f_empty = forest.Forest(trees, [], [], 9600, rules=VANILLA)
    assert f_empty.best(list(trees)) == []
    assert f_empty.marginal_estimates() == []

    f_live = forest.Forest(
        trees,
        [(100, 100)],
        [(103, 100), (106, 101)],
        9600,
        rules=mod,
    )
    est = f_live.marginal_estimates()
    assert len(est) == 2 and all(v >= 0.0 for v in est)
    losses = f_live.marginal_losses(max_evals=2)
    assert len(losses) <= 2

    # Takings: unpriced unit returns 0.0 safely; TakingsBook enforces L0 fairness & frozen neutrality
    assert takings.unit_replacement_cost(9999, rules=VANILLA) == 0.0
    assert takings.unit_replacement_cost(facts.HORSE_ARCHER, rules=mod) == pytest.approx(110.0)

    book_frozen = takings.TakingsBook(frozen=True, rules=mod)
    book_live = takings.TakingsBook(frozen=False, rules=mod)
    # Fogged or unverified disappearances must be ignored cleanly (zero leak!)
    assert (
        book_live.record_verified_kill(
            2, unit_kind=facts.PEASANT, tick=120, verified_death=False, cause="fog_disappear"
        )
        == 0.0
    )
    assert (
        book_live.record_verified_kill(
            2, unit_kind=facts.PEASANT, tick=120, verified_death=True, cause="slot_reuse"
        )
        == 0.0
    )
    # Verified observed death records positive value when live; frozen book stays neutral (1.0x)
    assert (
        book_live.record_verified_kill(
            2, unit_kind=facts.PEASANT, tick=120, verified_death=True, cause="observed_death"
        )
        > 0.0
    )
    book_frozen.record_verified_kill(
        2, unit_kind=facts.PEASANT, tick=120, verified_death=True, cause="observed_death"
    )
    assert book_frozen.yield_multiplier(2) == pytest.approx(1.0)
    assert book_frozen.paid(2, expected_rate=0.01) == pytest.approx(0.01)

    # Riders: Vanilla raw_range 54 (reach 44) vs modded raw_range 40 (reach 30) & live price/HP
    van_bal = riders.resolve_rider_balance(rules=VANILLA)
    mod_bal = riders.resolve_rider_balance(rules=mod)
    assert van_bal.raw_range == pytest.approx(54.0)
    assert van_bal.reach == pytest.approx(54.0 - riders.MARGIN)
    assert mod_bal.raw_range == pytest.approx(40.0)
    assert mod_bal.reach == pytest.approx(40.0 - riders.MARGIN)
    assert mod_bal.rider_price == pytest.approx(110.0)
    assert mod_bal.rider_hp == 20000
    assert van_bal.rider_price == pytest.approx(float(riders.PRICE))

    # Works & ground live rules keep Vanilla 8-chain default while enabling 16 chains for mods
    assert len(works.chains_for(None)) == 8
    assert len(works.chains_for(mod)) == 16
    assert ground.ox_load(VANILLA, 0) == pytest.approx(12.0)
    assert ground.ox_load(mod, 0) == pytest.approx(8.0)

    # Opening capital scaling across 0k / 2k / 3k / 10k adapts cleanly to Vanilla & modded rules
    for start_gold in (0, 2000, 3000, 10000):
        plan_van = growth.opening_plan(VANILLA, start_gold=start_gold)
        plan_mod = growth.opening_plan(mod, start_gold=start_gold)
        assert plan_van["wood_deadlock"] is False
        assert plan_mod["wood_deadlock"] is False
        assert plan_van["best_food"] == growth.APPLE_FARM
        assert plan_mod["best_food"] == growth.DAIRY_FARM


# ---------------------------------------------------------------------------
# 6. ai/run.py Live Rules, Frozen Prior Isolation & Balance-Qualified Memory
# ---------------------------------------------------------------------------


def test_run_frozen_prior_mismatch_isolation_yield_memory_and_distance_payback(tmp_path):
    from ai import run as ai_run

    mod = _synthetic_ascension_rules()
    van_key = f"{physics_fingerprint(VANILLA)}:{balance_fingerprint(VANILLA)}"
    mod_key = f"{physics_fingerprint(mod)}:{balance_fingerprint(mod)}"
    assert van_key != mod_key

    table = {
        code: {"laufzeit": bid, "mapper": bid, "b": 4, "name": code}
        for bid, code in schema.BUILDING_CODE_BY_ID.items()
    }

    # 1. Pinned Vanilla prior applies on Vanilla, but is rejected on modded ruleset!
    probe_player = ai_run.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        rules=VANILLA,
    )
    pinned = {
        "balance_fingerprint": balance_fingerprint(VANILLA),
        "policy_fingerprint": probe_player._policy_fingerprint(),
        "known": {works.FRUIT: 14.0},
    }
    p_van = ai_run.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        rules=VANILLA,
        frozen=True,
        frozen_prior=pinned,
        yield_memory_path=str(tmp_path / "yield_mem.json"),
    )
    assert p_van.known.get(works.FRUIT) == pytest.approx(14.0)
    assert p_van._frozen_prior_applied is True

    p_mod = ai_run.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        rules=mod,
        frozen=True,
        frozen_prior=pinned,
        yield_memory_path=str(tmp_path / "yield_mem.json"),
    )
    assert works.FRUIT not in p_mod.known
    assert p_mod._frozen_prior_applied is False

    # 2. Distance-aware comes_back() / pays_back() distinguishes near vs far placements
    p_mod.prices = {works.WOOD: 1.0, works.FRUIT: 3.0, works.CHEESE: 6.0, works.STONE: 7.0}
    p_mod.buying = {works.WOOD: 3.0, works.FRUIT: 8.0, works.CHEESE: 12.0, works.STONE: 14.0}
    p_mod.price = {
        works.DAIRY_FARM: {"wood": 7, "stone": 0, "iron": 0, "pitch": 0, "gold": 15},
    }
    p_mod.cost = {works.DAIRY_FARM: 7}
    assert p_mod.value(works.CHEESE, way=6.0) > p_mod.value(works.CHEESE, way=45.0)
    assert p_mod.comes_back(works.DAIRY_FARM, works.CHEESE, way=6.0) is True

    # 3. Balance-qualified experience() / lessons() / told() unify Steam & Clean.zip Vanilla
    #    while strictly isolating modded balances
    months_path = tmp_path / "months.jsonl"
    rows = [
        {
            "game": "steam:8383664",
            "balance_fingerprint": balance_fingerprint(VANILLA),
            "books": ai_run.BOOKS,
            "worth": {"fruit": 12.0},
        },
        {
            "game": "ascension:8383664",
            "balance_fingerprint": balance_fingerprint(mod),
            "books": ai_run.BOOKS,
            "worth": {"fruit": 30.0},
        },
    ]
    months_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    exp_van, n_van = ai_run.experience(str(months_path), "clean:8376320", rules=VANILLA)
    exp_mod, n_mod = ai_run.experience(str(months_path), "ascension:8383664", rules=mod)
    assert n_van == 1 and exp_van[works.FRUIT] == pytest.approx(12.0)
    assert n_mod == 1 and exp_mod[works.FRUIT] == pytest.approx(30.0)

    # 4. YieldMemory round-trip persists cleanly with strict cross-balance isolation
    ym_path = tmp_path / "ym.json"
    ym = YieldMemory(k0=4.0)
    for _ in range(5):
        ym.observe(VANILLA, "fruit", 12.0, 22.0, fear_level=0)
    ym.save(str(ym_path))
    reloaded = YieldMemory.load(str(ym_path))
    assert reloaded.estimate(VANILLA, "fruit", 12.0, fear_level=0) != pytest.approx(
        reloaded.prior(VANILLA, "fruit", 12.0, fear_level=0)
    )
    assert reloaded.estimate(mod, "fruit", 12.0, fear_level=0) == pytest.approx(
        reloaded.prior(mod, "fruit", 12.0, fear_level=0)
    )
    assert json.loads(ym_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 7. Live Balance Probing, Match-Reset Isolation & Unstamped Halt Regression Tests
# ---------------------------------------------------------------------------


def _full_building_table() -> dict[str, dict]:
    return {
        code: {"laufzeit": bid, "mapper": bid, "b": 4, "name": code}
        for bid, code in schema.BUILDING_CODE_BY_ID.items()
    }


def _valid_ascension_building_costs_peek_line() -> str:
    """Build a valid `PEEK 0x...` hex line for `ADDR_BUILDING_COSTS` with Ascension Blacksmith cost."""
    words = [0] * probe.WORDS_BUILDING_COSTS
    for bid, cost in VANILLA.building_costs.items():
        if 1 <= bid < 110:
            off = bid * 5
            words[off : off + 5] = list(cost)
    # Apply synthetic Ascension Blacksmith cost (20 wood, 6 stone, 2 iron, 0 pitch, 0 gold)
    bs_off = schema.BT_BLACKSMITH * 5
    words[bs_off : bs_off + 5] = [20, 6, 2, 0, 0]
    raw = struct.pack(f"<{probe.WORDS_BUILDING_COSTS}i", *words)
    u32s = struct.unpack(f"<{probe.WORDS_BUILDING_COSTS}I", raw)
    return f"PEEK 0x{probe.ADDR_BUILDING_COSTS:08X}: " + " ".join(f"{w:08X}" for w in u32s)


def test_live_launcher_factory_enables_probe_rules(monkeypatch, tmp_path):
    """Live launcher factory in `ai.run.main()` constructs `Player` with `probe_rules=True`,
    while `Player.__init__` keeps `probe_rules=False` default for synthetic unit tests."""
    from ai import run as ai_run
    from selfaware.game.ucp import shc

    table = _full_building_table()
    default_player = ai_run.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
    )
    assert default_player._probe_rules is False

    bridge_dir = tmp_path / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    bridge_text = (
        "\n".join(f"if cmd.{word} ~= nil then end" for word in ai_run.hands.COMMANDS)
        + f"\n-- {ai_run.hands.EYE_HOOK}\n"
    )
    (bridge_dir / "logik.lua").write_text(bridge_text, encoding="utf-8")

    captured: list[dict] = []

    class CapturingPlayer:
        def __init__(self, *args, **kwargs):
            captured.append({"args": args, "kwargs": kwargs})
            self.stopped = False

        def halt(self, tick, what):
            self.stopped = True

        def closing(self):
            pass

        def leave(self):
            pass

        def step(self, view):
            pass

    class Kernel:
        @staticmethod
        def FindFirstChangeNotificationW(folder, subtree, what):
            return "change-handle"

        @staticmethod
        def FindNextChangeNotification(handle):
            return True

        @staticmethod
        def WaitForSingleObject(handle, how_long):
            return 258

    class User:
        @staticmethod
        def MsgWaitForMultipleObjects(count, handles, wait_all, how_long, wake_mask):
            return 1  # game_ended immediately after Seats/make instantiation

    class Handles(list):
        def __mul__(self, count):
            return lambda *handles: list(handles)

    class Check:
        k32, u32, H = Kernel, User, Handles()
        FILE_NOTIFY = INFINITE = None
        BAD_HANDLE = object()

        @staticmethod
        def folder():
            return str(tmp_path)

        @staticmethod
        def game_process(base):
            return 1234, "proc-handle"

    class Channel:
        @staticmethod
        def freigeben():
            pass

    monkeypatch.setattr(
        ai_run,
        "load",
        lambda name, *parts: Check if name == "start_check" else (_ for _ in ()).throw(OSError()),
    )
    monkeypatch.setattr(ai_run, "say", lambda msg: None)
    monkeypatch.setattr(ai_run, "only_one", lambda name: "lock-handle")
    monkeypatch.setattr(ai_run, "building_table", lambda: table)
    monkeypatch.setattr(ai_run.Eye, "look", lambda self: (None, None))
    monkeypatch.setattr(ai_run, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(ai_run, "Player", CapturingPlayer)
    monkeypatch.setattr(ai_run, "MATCHES", str(tmp_path / "matches"))
    monkeypatch.setattr(
        ai_run,
        "game_description",
        lambda base: {"instance": "vanilla", "exe_bytes": 8383664, "folder": base},
    )
    monkeypatch.setattr(ai_run, "commit", lambda: "abc1234")
    monkeypatch.setattr(ai_run, "hold_seats", lambda folder, slot, also=(): ["held"])
    monkeypatch.setattr(ai_run, "release_seats", lambda held, folder: held.clear())
    monkeypatch.setattr(ai_run.atexit, "register", lambda call, *args: None)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-test-probe")
    monkeypatch.setattr(shc, "share_channel", lambda: Channel)
    monkeypatch.setattr(shc, "empty_command_file", lambda: None)

    rc = ai_run.main(["--attach", "--slot", "2"])
    assert rc == 0
    assert len(captured) >= 1
    assert captured[0]["kwargs"].get("probe_rules") is True


def test_new_match_resets_ascension_rules_and_probe_state():
    """Setting Ascension rules during a match and then calling `new_match()` must reset
    `rules` back to Vanilla, clear `_rules_probed` / `_balance_verified` / `_probe_attempts`,
    and drop leaked extended building types and priors."""
    from ai import run as ai_run

    table = _full_building_table()
    mod = _synthetic_ascension_rules()
    player = ai_run.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        probe_rules=True,
    )
    assert player.rules is VANILLA
    assert player._rules_probed is False
    assert player._balance_verified is False
    assert player.balance_verified is False
    assert player._probe_attempts == 0

    # Simulate Match 1 probing Ascension rules
    player._set_rules(mod)
    player._sync_types_for_rules()
    player._rules_probed = True
    player._balance_verified = True
    player._probe_attempts = 2
    player.told_worth = {works.CHEESE: 42.0}
    assert player._is_non_vanilla() is True
    assert player.balance_verified is True
    assert works.DAIRY_FARM in player.types
    assert player.cutting.rules is mod
    assert player.council.riders.rules is mod

    # Match 2 begins: new_match() must cleanly reset everything back to Vanilla baseline
    player.new_match()
    assert player.rules is VANILLA
    assert balance_fingerprint(player.rules) == balance_fingerprint(VANILLA)
    assert player._is_non_vanilla() is False
    assert player._rules_probed is False
    assert player._balance_verified is False
    assert player.balance_verified is False
    assert player._probe_attempts == 0
    assert player.cutting.rules is VANILLA
    assert player.council.riders.rules is VANILLA
    assert works.DAIRY_FARM not in player.types
    assert player.told_worth == {}


def test_unstamped_probe_balance_halts_without_followup_commands():
    """An unstamped bridge reply during `probe_balance()` must halt the player cleanly and
    short-circuit `supplied()` / `step()` so ZERO follow-up commands (e.g. `rohstoffkarte`)
    are sent."""
    from ai import run as ai_run

    table = _full_building_table()
    sent_batches: list[list[dict]] = []
    read_files: list[str] = []
    said: list[str] = []

    def unstamped_send(cmds):
        sent_batches.append([dict(c) for c in cmds])
        return [f"ABSENDER: Eintrag 0 - Befehl 1 {ai_run.hands.UNSTAMPED}"]

    player = ai_run.Player(
        send=unstamped_send,
        table=table,
        read_file=lambda name: read_files.append(name) or "",
        say=said.append,
        slot=1,
        probe_rules=True,
    )
    view = {
        "view": ai_run.MATCH_VIEW,
        "tick": 10,
        "seed": 12345,
        "map": "Green Haven",
        "players": [
            {
                "slot": 1,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
                "team": 1,
                "population": 8,
                "housing": 16,
                "gold": 2000,
                "wood": 100,
                "stone": 50,
            }
        ],
        "buildings": {f"1:{schema.BT_MANORHOUSE}": 1},
        "units": {},
    }
    # Place player directly in the seated state right before supplied() runs on this tick
    player.last = dict(view)
    player.outside = False
    player.slot = 1
    player.hands = ai_run.hands.Hands(player.send, 1)
    player.home = (100, 100)
    player.sat = True

    result = player.step(view)
    assert result is None
    assert player.stopped is True
    assert player._rules_probed is False
    assert player._balance_verified is False
    assert player.balance_verified is False
    # Exactly one command batch (the PEEK batch) was sent; ZERO follow-up commands!
    assert len(sent_batches) == 1
    assert all("peek" in cmd for cmd in sent_batches[0])
    assert not any(
        "rohstoffkarte" in cmd or "kosten" in cmd or "lagebild" in cmd
        for batch in sent_batches
        for cmd in batch
    )
    assert read_files == []

    # Subsequent ticks and direct calls must also send zero commands
    next_view = dict(view, tick=11)
    assert player.step(next_view) is None
    assert player.supplied(next_view) is False
    player.probe_balance(next_view)
    assert len(sent_batches) == 1


def test_empty_peek_no_data_retries_bounded_and_verifies_on_valid_data():
    """`PEEK: no data` (or empty/unusable hex rows) must NOT permanently lock Vanilla as
    verified on the first call: a subsequent call retries and verifies when real PEEK data
    arrives, and persistent empty replies stop after `_MAX_PROBE_ATTEMPTS` with
    `_balance_verified` remaining `False`."""
    from ai import run as ai_run

    table = _full_building_table()
    valid_peek_line = _valid_ascension_building_costs_peek_line()

    # --- Case A: 1st call returns "PEEK: no data", 2nd call returns valid Ascension costs ---
    call_count = 0

    def flaky_send(cmds):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ["PEEK: no data"]
        return [valid_peek_line]

    p_retry = ai_run.Player(
        send=flaky_send,
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        probe_rules=True,
    )
    p_retry.slot = 1
    p_retry.hands = ai_run.hands.Hands(p_retry.send, 1)

    res1 = p_retry.probe_balance({"tick": 0})
    assert call_count == 1
    assert res1 is VANILLA
    assert p_retry._rules_probed is False
    assert p_retry._balance_verified is False
    assert p_retry.balance_verified is False
    assert p_retry._probe_attempts == 1

    res2 = p_retry.probe_balance({"tick": 1})
    assert call_count == 2
    assert p_retry._rules_probed is True
    assert p_retry._balance_verified is True
    assert p_retry.balance_verified is True
    assert p_retry._probe_attempts == 2
    assert res2.building_cost(schema.BT_BLACKSMITH) == (20, 6, 2, 0, 0)
    assert p_retry._is_non_vanilla() is True

    # Already verified: 3rd call must NOT query the bridge again
    p_retry.probe_balance({"tick": 2})
    assert call_count == 2

    # --- Case B: All bounded retries return empty/unusable PEEK replies ---
    empty_calls = 0
    empty_replies = [
        ["PEEK: no data"],
        [f"PEEK 0x{probe.ADDR_BUILDING_COSTS:08X}:    "],
        ["PEEK 0xDEADBEEF: 00000000"],
    ]

    def empty_send(cmds):
        nonlocal empty_calls
        idx = min(empty_calls, len(empty_replies) - 1)
        empty_calls += 1
        return empty_replies[idx]

    p_empty = ai_run.Player(
        send=empty_send,
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        probe_rules=True,
    )
    p_empty.slot = 1
    p_empty.hands = ai_run.hands.Hands(p_empty.send, 1)

    max_attempts = p_empty._MAX_PROBE_ATTEMPTS
    for tick in range(max_attempts + 2):
        p_empty.probe_balance({"tick": tick})

    assert empty_calls == max_attempts
    assert p_empty._probe_attempts == max_attempts
    assert p_empty._rules_probed is False
    assert p_empty._balance_verified is False
    assert p_empty.balance_verified is False
    assert p_empty.rules is VANILLA
