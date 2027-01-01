"""Wave 8C parity verification between Unified `LiveRuleset` and `OpenSHC-Tools-AI`.

Verifies:
  1. Standalone deterministic `openshc-tools-ai.v1` projection payloads & fingerprints
     plus `VANILLA.ale.flagon_cap == 400` (always runs in standalone CI).
  2. Zero regression to Unified's richer internal `balance_fingerprint` and
     `physics_fingerprint`.
  3. When sibling `OpenSHC-Tools-AI` is present on disk:
     - All 33/33 `openshc_facts.balance.Ruleset` Vanilla 1.41 fields match `VANILLA`
       identically (including `beer_flagon_cap == 400`, all 76 building costs, 18
       recruit costs, and four 20-entry resource tables excluding resource 8).
     - Bit-for-bit balance & physics fingerprint parity across Vanilla 1.41,
       Ascension 1.2.0, ChristmasCalendar 1.0.1, and custom rebalancer overlays
       (Python Unified == Python Toolkit == Node ESM Toolkit).
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

import pytest

from ai.corpus import VANILLA, from_rebalancer_file, from_rebalancer_json, schema
from ai.corpus.fingerprint import (
    TOOLKIT_PROJECTION_VERSION,
    balance_fingerprint,
    physics_fingerprint,
    toolkit_balance_fingerprint,
    toolkit_balance_payload,
    toolkit_physics_fingerprint,
    toolkit_physics_payload,
)
from ai.corpus.schema import vanilla_ruleset

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
TOOLKIT_ROOT = WORKSPACE_ROOT / "OpenSHC-Tools-AI"
ASCENSION_JSON = (
    WORKSPACE_ROOT
    / "Hillclimb-Ascension"
    / "ucp"
    / "plugins"
    / "Ascension-AI-Balance-1.2.0"
    / "resources"
    / "balance"
    / "ascension_ai.json"
)
CALENDAR_JSON = (
    WORKSPACE_ROOT
    / "Calendar"
    / "ucp"
    / "plugins"
    / "ChristmasCalendar-Balance-1.0.1"
    / "resources"
    / "balance"
    / "calendar.json"
)

# Pinned canonical SHA-256[:16] digests for `openshc-tools-ai.v1` Vanilla 1.41
EXPECTED_VANILLA_TOOLKIT_BALANCE_FP = "1e6df98709df4955"
EXPECTED_VANILLA_TOOLKIT_PHYSICS_FP = "2052e47d49a613ea"
# Pinned Unified internal digests (must remain 100% unchanged)
EXPECTED_VANILLA_INTERNAL_BALANCE_FP = "f7d6a2efac68572e"
EXPECTED_VANILLA_INTERNAL_PHYSICS_FP = "5e9b798da9759b5d"


def _load_toolkit_balance():
    py_dir = TOOLKIT_ROOT / "python"
    if not (py_dir / "openshc_facts" / "balance.py").is_file():
        pytest.skip(f"Sibling OpenSHC-Tools-AI checkout not found at {TOOLKIT_ROOT}")
    py_str = str(py_dir)
    if py_str not in sys.path:
        sys.path.insert(0, py_str)
    return importlib.import_module("openshc_facts.balance")


def _node_toolkit_fingerprints(overlay_cfg: dict | None = None, name: str = "overlay") -> dict:
    mjs = TOOLKIT_ROOT / "js" / "openshc-balance.mjs"
    if not mjs.is_file() or shutil.which("node") is None:
        return {}
    cfg_json = json.dumps(overlay_cfg)
    node_code = f"""
import {{
  VANILLA, applyRebalancerOverlay, balanceFingerprint, physicsFingerprint
}} from {json.dumps(mjs.as_uri())};
const cfg = {cfg_json};
const r = cfg === null ? VANILLA : applyRebalancerOverlay(VANILLA, cfg, {json.dumps(name)}, {{ strict: true }});
console.log(JSON.stringify({{
  balance: balanceFingerprint(r),
  physics: physicsFingerprint(r),
  beer_flagon_cap: r.beer_flagon_cap,
}}));
"""
    out = subprocess.check_output(["node", "--input-type=module", "-e", node_code], text=True)
    return json.loads(out)


def test_vanilla_flagon_cap_and_pinned_toolkit_fingerprints():
    """Standalone CI check: Vanilla flagon cap == 400 and deterministic toolkit projection hashes."""
    assert TOOLKIT_PROJECTION_VERSION == "openshc-tools-ai.v1"
    assert VANILLA.ale.flagon_cap == 400

    bal_payload = toolkit_balance_payload(VANILLA)
    phys_payload = toolkit_physics_payload(VANILLA)

    assert set(bal_payload) == {
        "tax",
        "food",
        "fear",
        "beer",
        "religion",
        "crowding",
        "pgr",
        "costs",
        "buy",
        "sell",
        "delivery",
        "skirmish_bonus",
        "units",
        "flags",
    }
    assert bal_payload["beer"][5] == 400
    assert len(bal_payload["costs"]) == 76
    assert len(bal_payload["units"]) == 18
    for key in ("buy", "sell", "delivery", "skirmish_bonus"):
        entries = bal_payload[key]
        assert len(entries) == 20
        assert all(rid != schema.RT_PARTIALPITCH for rid, _ in entries)

    assert phys_payload == {
        "iron_double_pickup": False,
        "global_skirmish_bonus": True,
        "food_clock": 15000,
    }

    assert toolkit_balance_fingerprint(VANILLA) == EXPECTED_VANILLA_TOOLKIT_BALANCE_FP
    assert toolkit_physics_fingerprint(VANILLA) == EXPECTED_VANILLA_TOOLKIT_PHYSICS_FP
    assert toolkit_balance_fingerprint(VANILLA) == toolkit_balance_fingerprint(vanilla_ruleset())
    assert toolkit_physics_fingerprint(VANILLA) == toolkit_physics_fingerprint(vanilla_ruleset())


def test_internal_fingerprints_unchanged_and_projection_invariance():
    """Unified internal hashes stay unchanged; toolkit projection ignores unified-only fields."""
    assert balance_fingerprint(VANILLA) == EXPECTED_VANILLA_INTERNAL_BALANCE_FP
    assert physics_fingerprint(VANILLA) == EXPECTED_VANILLA_INTERNAL_PHYSICS_FP
    assert balance_fingerprint(VANILLA) != toolkit_balance_fingerprint(VANILLA)
    assert physics_fingerprint(VANILLA) != toolkit_physics_fingerprint(VANILLA)

    # Unified-only fields must not perturb toolkit projection hashes
    unified_only = replace(
        VANILLA,
        name="custom_install_alias",
        layout_id="shc_141_gog_variant",
        start_resources=MappingProxyType({schema.RT_WOOD: 250}),
        unit_health=MappingProxyType({schema.UT_E_KNIGHT: 99999}),
        siege_half_ammo=True,
        fear=replace(VANILLA.fear, resting_factor=3),
    )
    assert toolkit_balance_fingerprint(unified_only) == EXPECTED_VANILLA_TOOLKIT_BALANCE_FP
    assert toolkit_physics_fingerprint(unified_only) == EXPECTED_VANILLA_TOOLKIT_PHYSICS_FP
    assert balance_fingerprint(unified_only) != EXPECTED_VANILLA_INTERNAL_BALANCE_FP
    assert physics_fingerprint(unified_only) != EXPECTED_VANILLA_INTERNAL_PHYSICS_FP

    # Shared balance & physics fields MUST perturb toolkit projection hashes
    flagon_changed = replace(VANILLA, ale=replace(VANILLA.ale, flagon_cap=250))
    assert toolkit_balance_fingerprint(flagon_changed) != EXPECTED_VANILLA_TOOLKIT_BALANCE_FP
    assert toolkit_physics_fingerprint(flagon_changed) == EXPECTED_VANILLA_TOOLKIT_PHYSICS_FP

    iron_changed = replace(VANILLA, iron_double_pickup=True)
    assert toolkit_balance_fingerprint(iron_changed) != EXPECTED_VANILLA_TOOLKIT_BALANCE_FP
    assert toolkit_physics_fingerprint(iron_changed) != EXPECTED_VANILLA_TOOLKIT_PHYSICS_FP


def test_vanilla_33_of_33_fields_and_fingerprints_match_openshc_tools_ai():
    """Verify all 33/33 OpenSHC-Tools-AI Ruleset fields & digests match VANILLA identically."""
    tb = _load_toolkit_balance()
    tv = tb.VANILLA
    all_fields = dataclasses.fields(tb.Ruleset)
    ruleset_fields = [f for f in all_fields if f.name != "combat"]
    assert len(ruleset_fields) == 33
    assert any(f.name == "combat" for f in all_fields)

    unified_mapped = {
        "name": VANILLA.name,
        "tax_neutral_level": VANILLA.tax.neutral_level,
        "tax_pop_weekly": VANILLA.tax.pop_weekly,
        "tax_gold_x100": VANILLA.tax.gold_x100,
        "food_ration_pop": VANILLA.food.ration_pop,
        "food_variety_pop": VANILLA.food.variety_pop,
        "food_clock": VANILLA.food.food_clock,
        "fear_pop_weekly": VANILLA.fear.pop_weekly,
        "fear_productivity": VANILLA.fear.productivity,
        "fear_combat_pct": VANILLA.fear.combat_pct,
        "fear_coverage_shift": VANILLA.fear.coverage_shift,
        "beer_thresholds": VANILLA.ale.thresholds,
        "beer_bonuses": VANILLA.ale.bonuses,
        "beer_coverage_per_inn": VANILLA.ale.coverage_per_inn,
        "beer_flagons_per_barrel": VANILLA.ale.flagons_per_barrel,
        "religion_thresholds": VANILLA.religion.thresholds,
        "religion_bonuses": VANILLA.religion.bonuses,
        "church_bonus": VANILLA.religion.church_bonus,
        "cathedral_bonus": VANILLA.religion.cathedral_bonus,
        "peasant_clock_skirmish": VANILLA.peasant_clock_skirmish,
        "crowding_thresholds": VANILLA.crowding_thresholds,
        "crowding_penalties": VANILLA.crowding_penalties,
        "building_costs": dict(VANILLA.building_costs),
        "resource_buy": dict(VANILLA.resource_buy),
        "resource_sell": dict(VANILLA.resource_sell),
        "resource_delivery": dict(VANILLA.resource_delivery),
        "resource_skirmish_bonus": dict(VANILLA.resource_skirmish_bonus),
        "unit_gold_cost": dict(VANILLA.unit_gold_cost),
        "global_skirmish_bonus": VANILLA.global_skirmish_bonus,
        "iron_double_pickup": VANILLA.iron_double_pickup,
        "beer_flagon_cap": VANILLA.ale.flagon_cap,
        "beer_multipliers": VANILLA.ale.multipliers,
        "religion_multipliers": VANILLA.religion.multipliers,
    }
    assert set(unified_mapped) == {f.name for f in ruleset_fields}

    # Explicit structural assertions called out in Astra P1 #8
    assert tv.beer_flagon_cap == VANILLA.ale.flagon_cap == 400
    assert len(tv.building_costs) == len(VANILLA.building_costs) == 76
    assert len(tv.unit_gold_cost) == len(VANILLA.unit_gold_cost) == 18
    for attr in ("resource_buy", "resource_sell", "resource_delivery", "resource_skirmish_bonus"):
        t_map = dict(getattr(tv, attr))
        u_map = dict(getattr(VANILLA, attr))
        assert len(t_map) == len(u_map) == 20
        assert schema.RT_PARTIALPITCH not in t_map
        assert schema.RT_PARTIALPITCH not in u_map

    # Exact 33/33 equality check
    for field in ruleset_fields:
        t_val = getattr(tv, field.name)
        if isinstance(t_val, MappingProxyType):
            t_val = dict(t_val)
        assert unified_mapped[field.name] == t_val, f"Vanilla mismatch on field {field.name!r}"

    # Bit-for-bit fingerprint parity (Python Unified == Python Toolkit == JS Toolkit)
    assert toolkit_balance_fingerprint(VANILLA) == tv.balance_fingerprint
    assert toolkit_balance_fingerprint(VANILLA) == tb.balance_fingerprint(tb.vanilla_ruleset())
    assert toolkit_physics_fingerprint(VANILLA) == tv.physics_fingerprint
    assert toolkit_physics_fingerprint(VANILLA) == tb.physics_fingerprint(tb.vanilla_ruleset())

    js = _node_toolkit_fingerprints(None)
    if js:
        assert js["beer_flagon_cap"] == 400
        assert js["balance"] == toolkit_balance_fingerprint(VANILLA)
        assert js["physics"] == toolkit_physics_fingerprint(VANILLA)


def test_ascension_overlay_fingerprints_match_openshc_tools_ai():
    """Verify exact bit-for-bit balance & physics fingerprint parity on Ascension 1.2.0."""
    tb = _load_toolkit_balance()
    if not ASCENSION_JSON.is_file():
        pytest.skip(f"Ascension balance JSON not found at {ASCENSION_JSON}")

    raw_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
    asc_unified = from_rebalancer_file(str(ASCENSION_JSON), name="ascension_1.2.0")
    asc_toolkit = tb.apply_rebalancer_overlay(
        tb.VANILLA, raw_cfg, name="ascension_1.2.0", strict=True
    )

    assert asc_unified.ale.flagon_cap == asc_toolkit.beer_flagon_cap == 400
    assert toolkit_balance_fingerprint(asc_unified) == asc_toolkit.balance_fingerprint
    assert toolkit_physics_fingerprint(asc_unified) == asc_toolkit.physics_fingerprint
    assert toolkit_balance_fingerprint(asc_unified) != toolkit_balance_fingerprint(VANILLA)
    assert toolkit_physics_fingerprint(asc_unified) != toolkit_physics_fingerprint(VANILLA)

    js = _node_toolkit_fingerprints(raw_cfg, name="ascension_1.2.0")
    if js:
        assert js["beer_flagon_cap"] == 400
        assert js["balance"] == toolkit_balance_fingerprint(asc_unified)
        assert js["physics"] == toolkit_physics_fingerprint(asc_unified)


def test_calendar_and_custom_overlays_match_openshc_tools_ai():
    """Verify parity across custom overlays (incl. flagon_cap & discrete scaling) and Calendar 1.0.1."""
    tb = _load_toolkit_balance()

    custom_cfg = {
        "buildings": {"Blacksmith": {"cost": [18, 4, 1, 0, 50]}},
        "resources": {
            "Stone": {"buy": 80, "sell": 40, "baseDelivery": 10, "skirmishBonus": False},
            "Beer": {"buy": 150, "sell": 75},
        },
        "units": {"European crossbowman": {"goldCost": 28}},
        "taxation": {
            "popularity": [200, 125, 25, -25, -75, -125, -200, -275, -350, -450, -600, -800],
            "gold": [
                "1.20",
                "0.60",
                "0.00",
                "0.40",
                "0.60",
                "0.80",
                "1.00",
                "1.20",
                "1.40",
                "1.60",
                "2.00",
                "2.50",
            ],
        },
        "food": {"ration_bonuses": [-225, -100, 100, 225], "variety_bonuses": [25, 60, 100]},
        "beer": {
            "thresholds": [25, 50, 75, 100],
            "multipliers": [2, 2, 3, 1],
            "coverage_per_inn": 25,
            "flagons_per_beer": 140,
            "flagon_cap": 250,
        },
        "religion": {
            "thresholds": [25, 50, 75, 100],
            "multipliers": [1, 3, 1, 5],
            "church_bonus": 30,
            "cathedral_bonus": 60,
        },
        "population": {
            "crowding": {"thresholds": [80, 110, 140], "penalties": [0, -75, -150, -250]}
        },
        "enable_iron_double_pickup": True,
    }
    u_custom = from_rebalancer_json(custom_cfg, name="custom_overlay")
    t_custom = tb.apply_rebalancer_overlay(
        tb.VANILLA, custom_cfg, name="custom_overlay", strict=True
    )

    assert u_custom.ale.flagon_cap == t_custom.beer_flagon_cap == 250
    assert toolkit_balance_fingerprint(u_custom) == t_custom.balance_fingerprint
    assert toolkit_physics_fingerprint(u_custom) == t_custom.physics_fingerprint

    js_custom = _node_toolkit_fingerprints(custom_cfg, name="custom_overlay")
    if js_custom:
        assert js_custom["beer_flagon_cap"] == 250
        assert js_custom["balance"] == toolkit_balance_fingerprint(u_custom)
        assert js_custom["physics"] == toolkit_physics_fingerprint(u_custom)

    if CALENDAR_JSON.is_file():
        cal_cfg = json.loads(CALENDAR_JSON.read_text(encoding="utf-8"))
        u_cal = from_rebalancer_file(str(CALENDAR_JSON), name="christmas_calendar_1.0.1")
        t_cal = tb.apply_rebalancer_overlay(
            tb.VANILLA, cal_cfg, name="christmas_calendar_1.0.1", strict=True
        )
        assert u_cal.ale.flagon_cap == t_cal.beer_flagon_cap == 400
        assert toolkit_balance_fingerprint(u_cal) == t_cal.balance_fingerprint
        assert toolkit_physics_fingerprint(u_cal) == t_cal.physics_fingerprint
        assert toolkit_physics_fingerprint(u_cal) == toolkit_physics_fingerprint(VANILLA)

        js_cal = _node_toolkit_fingerprints(cal_cfg, name="christmas_calendar_1.0.1")
        if js_cal:
            assert js_cal["beer_flagon_cap"] == 400
            assert js_cal["balance"] == toolkit_balance_fingerprint(u_cal)
            assert js_cal["physics"] == toolkit_physics_fingerprint(u_cal)


def test_overlay_edge_cases_match_openshc_tools_ai_triple_parity():
    """Astra P2 #3: religion multipliers without thresholds, `food.food_value`, and legacy
    top-level `crowding` MUST match identically across Unified Python, Toolkit Python, and JS."""
    tb = _load_toolkit_balance()

    edge_cases = [
        (
            "religion_multipliers_no_thresholds",
            {"religion": {"multipliers": [1, 3, 1, 5]}},
        ),
        (
            "food_value_override",
            {"food": {"food_value": 12000}},
        ),
        (
            "top_level_crowding",
            {"crowding": {"thresholds": [60, 90, 120], "penalties": [0, -50, -125, -225]}},
        ),
    ]
    for case_name, cfg in edge_cases:
        u = from_rebalancer_json(cfg, name=case_name)
        t = tb.apply_rebalancer_overlay(tb.VANILLA, cfg, name=case_name, strict=True)
        assert toolkit_balance_fingerprint(u) == t.balance_fingerprint, case_name
        assert toolkit_physics_fingerprint(u) == t.physics_fingerprint, case_name
        if case_name == "religion_multipliers_no_thresholds":
            assert u.religion.thresholds == (25, 50, 75, 100)
            assert t.religion_thresholds == (25, 50, 75, 100)
        elif case_name == "food_value_override":
            assert u.food.food_clock == t.food_clock == 12000
            assert toolkit_physics_fingerprint(u) != toolkit_physics_fingerprint(VANILLA)
        elif case_name == "top_level_crowding":
            assert u.crowding_thresholds == t.crowding_thresholds == (60, 90, 120)
            assert u.crowding_penalties == t.crowding_penalties == (0, -50, -125, -225)
        js = _node_toolkit_fingerprints(cfg, name=case_name)
        if js:
            assert js["balance"] == toolkit_balance_fingerprint(u), case_name
            assert js["physics"] == toolkit_physics_fingerprint(u), case_name
