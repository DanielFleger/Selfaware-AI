"""Canonical SHA-256 balance and physics fingerprints for cross-install safety.

Guarantees:
  - Vanilla Steam 1.41 == Vanilla GOG 1.41 (ignores exe size, folder path, start resources, name)
  - Vanilla 1.41 != Ascension (or any rebalancer config changing costs, prices, tax, food, fear, etc.)
  - Zero cross-balance contamination in yield memory or cached planning priors.

100% Python stdlib-only.
"""

from __future__ import annotations

import hashlib
import json
import struct
import weakref
from collections.abc import Sequence
from typing import Any

from ai.corpus.openshc_physics import discrete_scaling
from ai.corpus.schema import (
    MELEE_MATRIX_DIM,
    VANILLA_MELEE_MATRIX,
    VANILLA_NOMINAL_RANGES,
    VANILLA_SIEGE_BALLISTA_DAMAGE,
    VANILLA_SIEGE_BALLISTA_DEFAULT_DAMAGE,
    VANILLA_SIEGE_CATAPULT_DAMAGE,
    VANILLA_SIEGE_CATAPULT_DEFAULT_DAMAGE,
    VANILLA_SIEGE_MANGONEL_DAMAGE,
    VANILLA_SIEGE_MANGONEL_DEFAULT_DAMAGE,
    VANILLA_SIEGE_ONE_SHOT_THRESHOLD,
    VANILLA_SIEGE_TREBUCHET_DAMAGE,
    VANILLA_SIEGE_TREBUCHET_DEFAULT_DAMAGE,
    CombatRules,
    LiveRuleset,
    effective_melee_matrix,
)

TOOLKIT_PROJECTION_VERSION = "openshc-tools-ai.v1"
TOOLKIT_COMBAT_PROJECTION_VERSION = "openshc-tools-ai.combat.v2"
TOOLKIT_MELEE_PROJECTION_VERSION = "openshc-tools-ai.melee.v1"

_BALANCE_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}
_PHYSICS_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}
_TOOLKIT_BALANCE_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}
_TOOLKIT_PHYSICS_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}
_TOOLKIT_COMBAT_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}
_TOOLKIT_MELEE_FP_CACHE: dict[int, tuple[weakref.ref[Any], str]] = {}


def _cache_get(
    cache: dict[int, tuple[weakref.ref[LiveRuleset], str]], rules: LiveRuleset
) -> str | None:
    entry = cache.get(id(rules))
    if entry is not None and entry[0]() is rules:
        return entry[1]
    return None


def _cache_put(
    cache: dict[int, tuple[weakref.ref[LiveRuleset], str]], rules: LiveRuleset, digest: str
) -> None:
    key = id(rules)
    try:
        ref = weakref.ref(rules, lambda _r, k=key, c=cache: c.pop(k, None))
    except TypeError:
        return
    cache[key] = (ref, digest)


def balance_fingerprint(rules: LiveRuleset) -> str:
    """Deterministic 16-hex SHA-256 identifying the active economic & combat balance rules.

    Deliberately excludes match-session fields (`name`, `start_resources`,
    `skirmish_no_rush_ticks`) and host/install details so Vanilla Steam and Vanilla GOG
    produce the exact same 16-hex digest.
    """
    cached = _cache_get(_BALANCE_FP_CACHE, rules)
    if cached is not None:
        return cached
    payload = {
        "tax": [
            rules.tax.neutral_level,
            list(rules.tax.pop_weekly),
            list(rules.tax.gold_x100),
        ],
        "food": [
            list(rules.food.ration_pop),
            list(rules.food.variety_pop),
            rules.food.food_clock,
            rules.food.per_person,
            rules.food.ai_percent,
            rules.food.held_percent,
            [list(r) for r in rules.food.ration_share],
        ],
        "fear": [
            list(rules.fear.pop_weekly),
            list(rules.fear.productivity),
            list(rules.fear.combat_pct),
            rules.fear.coverage_shift,
            rules.fear.coverage_minus_one,
            rules.fear.resting_factor,
        ],
        "ale": [
            list(rules.ale.thresholds),
            list(rules.ale.bonuses),
            list(rules.ale.multipliers) if rules.ale.multipliers is not None else None,
            rules.ale.coverage_per_inn,
            rules.ale.flagons_per_barrel,
            rules.ale.flagon_cap,
            rules.ale.ale_rate,
        ],
        "religion": [
            list(rules.religion.thresholds),
            list(rules.religion.bonuses),
            list(rules.religion.multipliers) if rules.religion.multipliers is not None else None,
            rules.religion.church_bonus,
            rules.religion.cathedral_bonus,
            rules.religion.bless_duration_ticks,
            rules.religion.priest_speed_level,
        ],
        "pgr": list(rules.peasant_clock_skirmish),
        "crowding": [list(rules.crowding_thresholds), list(rules.crowding_penalties)],
        "costs": sorted((int(k), list(v)) for k, v in rules.building_costs.items()),
        "housing": sorted((int(k), int(v)) for k, v in rules.building_housing.items()),
        "employees": sorted((int(k), int(v)) for k, v in rules.building_employees.items()),
        "storage": sorted((int(k), int(v)) for k, v in rules.storage_limits.items()),
        "buy": sorted((int(k), int(v)) for k, v in rules.resource_buy.items()),
        "sell": sorted((int(k), int(v)) for k, v in rules.resource_sell.items()),
        "delivery": sorted((int(k), int(v)) for k, v in rules.resource_delivery.items()),
        "skirmish_bonus": sorted(
            (int(k), bool(v)) for k, v in rules.resource_skirmish_bonus.items()
        ),
        "units": sorted((int(k), int(v)) for k, v in rules.unit_gold_cost.items()),
        "unit_health": sorted((int(k), int(v)) for k, v in rules.unit_health.items()),
        "unit_arrow": sorted((int(k), int(v)) for k, v in rules.unit_arrow_damage.items()),
        "unit_xbow": sorted((int(k), int(v)) for k, v in rules.unit_xbow_damage.items()),
        "unit_stone": sorted((int(k), int(v)) for k, v in rules.unit_stone_damage.items()),
        "unit_speed": sorted((int(k), int(v)) for k, v in rules.unit_speed_level.items()),
        "unit_range": sorted((int(k), int(v)) for k, v in rules.unit_range.items()),
        "unit_bldg_dmg": sorted((int(k), int(v)) for k, v in rules.unit_building_damage.items()),
        "unit_melee": sorted((int(k), int(v)) for k, v in rules.unit_base_melee.items()),
        "unit_melee_vs": sorted(
            (int(att), sorted((int(d), int(v)) for d, v in row.items()))
            for att, row in rules.unit_melee_vs.items()
        ),
        "flags": [
            rules.global_skirmish_bonus,
            rules.iron_double_pickup,
            rules.leather_per_cow,
            bool(rules.siege_half_ammo),
        ],
        "siege_half_ammo": bool(rules.siege_half_ammo),
    }
    eff_melee = effective_melee_matrix(rules)
    if eff_melee != VANILLA_MELEE_MATRIX:
        payload["melee_matrix_raw_sha256"] = melee_matrix_raw_sha256(eff_melee)
    siege_block = _siege_unit_damage_fields(rules)
    if siege_block != _VANILLA_SIEGE_UNIT_DAMAGE_FIELDS:
        payload["siege_unit_damage"] = siege_block
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:16]
    _cache_put(_BALANCE_FP_CACHE, rules, digest)
    return digest


def physics_fingerprint(rules: LiveRuleset) -> str:
    """Deterministic 16-hex SHA-256 of underlying worker-cycle & game-clock physics."""
    cached = _cache_get(_PHYSICS_FP_CACHE, rules)
    if cached is not None:
        return cached
    payload = {
        "iron_double_pickup": rules.iron_double_pickup,
        "global_skirmish_bonus": rules.global_skirmish_bonus,
        "food_clock": rules.food.food_clock,
        "ale_rate": rules.ale.ale_rate,
        "bless_duration_ticks": rules.religion.bless_duration_ticks,
        "fear_coverage_shift": rules.fear.coverage_shift,
        "fear_coverage_minus_one": rules.fear.coverage_minus_one,
        "fear_resting_factor": rules.fear.resting_factor,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:16]
    _cache_put(_PHYSICS_FP_CACHE, rules, digest)
    return digest


def layout_fingerprint(
    layout_id: str,
    table_addresses: dict[str, int] | None = None,
) -> str:
    """Deterministic 16-hex SHA-256 fingerprinting executable memory layout separately from balance."""
    payload = {
        "layout_id": str(layout_id),
        "tables": sorted((k, int(v)) for k, v in (table_addresses or {}).items()),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def toolkit_balance_payload(rules: LiveRuleset) -> dict[str, Any]:
    """Project `LiveRuleset` onto the exact `OpenSHC-Tools-AI` canonical balance JSON schema.

    Schema version: `TOOLKIT_PROJECTION_VERSION` (`openshc-tools-ai.v1`).
    Produces the exact JSON structure hashed by `openshc_facts.balance.balance_fingerprint`
    and `js/openshc-balance.mjs:balanceFingerprint` so cross-repo digests match bit-for-bit.
    """
    beer_thresholds = [int(x) for x in rules.ale.thresholds]
    beer_multipliers = (
        [int(x) for x in rules.ale.multipliers] if rules.ale.multipliers is not None else None
    )
    beer_bonuses = (
        [
            discrete_scaling(t, rules.ale.thresholds, rules.ale.multipliers)
            for t in rules.ale.thresholds
        ]
        if rules.ale.multipliers is not None
        else [int(x) for x in rules.ale.bonuses]
    )

    religion_thresholds = [int(x) for x in rules.religion.thresholds]
    religion_multipliers = (
        [int(x) for x in rules.religion.multipliers]
        if rules.religion.multipliers is not None
        else None
    )
    religion_bonuses = (
        [
            discrete_scaling(t, rules.religion.thresholds, rules.religion.multipliers)
            for t in rules.religion.thresholds
        ]
        if rules.religion.multipliers is not None
        else [int(x) for x in rules.religion.bonuses]
    )

    return {
        "tax": [
            int(rules.tax.neutral_level),
            [int(x) for x in rules.tax.pop_weekly],
            [int(x) for x in rules.tax.gold_x100],
        ],
        "food": [
            [int(x) for x in rules.food.ration_pop],
            [int(x) for x in rules.food.variety_pop],
            int(rules.food.food_clock),
        ],
        "fear": [
            [int(x) for x in rules.fear.pop_weekly],
            [int(x) for x in rules.fear.productivity],
            [int(x) for x in rules.fear.combat_pct],
            int(rules.fear.coverage_shift),
        ],
        "beer": [
            beer_thresholds,
            beer_bonuses,
            beer_multipliers,
            int(rules.ale.coverage_per_inn),
            int(rules.ale.flagons_per_barrel),
            int(rules.ale.flagon_cap),
        ],
        "religion": [
            religion_thresholds,
            religion_bonuses,
            religion_multipliers,
            int(rules.religion.church_bonus),
            int(rules.religion.cathedral_bonus),
        ],
        "crowding": [
            [int(x) for x in rules.crowding_thresholds],
            [int(x) for x in rules.crowding_penalties],
        ],
        "pgr": [int(x) for x in rules.peasant_clock_skirmish],
        "costs": [
            [int(k), [int(c) for c in v]]
            for k, v in sorted(rules.building_costs.items(), key=lambda kv: int(kv[0]))
        ],
        "buy": [
            [int(k), int(v)]
            for k, v in sorted(rules.resource_buy.items(), key=lambda kv: int(kv[0]))
        ],
        "sell": [
            [int(k), int(v)]
            for k, v in sorted(rules.resource_sell.items(), key=lambda kv: int(kv[0]))
        ],
        "delivery": [
            [int(k), int(v)]
            for k, v in sorted(rules.resource_delivery.items(), key=lambda kv: int(kv[0]))
        ],
        "skirmish_bonus": [
            [int(k), bool(v)]
            for k, v in sorted(rules.resource_skirmish_bonus.items(), key=lambda kv: int(kv[0]))
        ],
        "units": [
            [int(k), int(v)]
            for k, v in sorted(rules.unit_gold_cost.items(), key=lambda kv: int(kv[0]))
        ],
        "flags": [bool(rules.global_skirmish_bonus), bool(rules.iron_double_pickup)],
    }


def toolkit_balance_fingerprint(rules: LiveRuleset) -> str:
    """Deterministic 16-hex SHA-256 matching `OpenSHC-Tools-AI` (`openshc-tools-ai.v1`)."""
    cached = _cache_get(_TOOLKIT_BALANCE_FP_CACHE, rules)
    if cached is not None:
        return cached
    raw = json.dumps(toolkit_balance_payload(rules), separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    digest = hashlib.sha256(raw).hexdigest()[:16]
    _cache_put(_TOOLKIT_BALANCE_FP_CACHE, rules, digest)
    return digest


def toolkit_physics_payload(rules: LiveRuleset) -> dict[str, Any]:
    """Project `LiveRuleset` onto the exact `OpenSHC-Tools-AI` canonical physics JSON schema.

    Schema version: `TOOLKIT_PROJECTION_VERSION` (`openshc-tools-ai.v1`).
    """
    return {
        "iron_double_pickup": bool(rules.iron_double_pickup),
        "global_skirmish_bonus": bool(rules.global_skirmish_bonus),
        "food_clock": int(rules.food.food_clock),
    }


def toolkit_physics_fingerprint(rules: LiveRuleset) -> str:
    """Deterministic 16-hex SHA-256 worker-physics digest matching `OpenSHC-Tools-AI`."""
    cached = _cache_get(_TOOLKIT_PHYSICS_FP_CACHE, rules)
    if cached is not None:
        return cached
    raw = json.dumps(toolkit_physics_payload(rules), separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    digest = hashlib.sha256(raw).hexdigest()[:16]
    _cache_put(_TOOLKIT_PHYSICS_FP_CACHE, rules, digest)
    return digest


def _merge_canonical_int_table(
    baseline: dict[int, int] | Any,
    overrides: Any,
) -> list[list[int]]:
    merged = {int(k): int(v) for k, v in baseline.items()}
    for k, v in overrides.items():
        ik = int(k)
        if ik in merged:
            merged[ik] = int(v)
    return [[k, merged[k]] for k in sorted(merged)]


def _canonical_siege_damage_table(
    baseline: dict[int, int] | Any,
    overrides: Any,
    default_damage: int,
) -> list[list[int]]:
    """Canonical sorted `[[uid, dmg], ...]` of all victims whose siege damage != default_damage."""
    merged = {int(k): int(v) for k, v in baseline.items()}
    if overrides:
        for k, v in overrides.items():
            merged[int(k)] = int(v)
    d = int(default_damage)
    return [[k, merged[k]] for k in sorted(merged) if merged[k] != d]


def _siege_unit_damage_fields(rules: LiveRuleset) -> dict[str, Any]:
    bal_def = int(rules.siege_ballista_default_damage)
    man_def = int(rules.siege_mangonel_default_damage)
    cat_def = int(rules.siege_catapult_default_damage)
    treb_def = int(rules.siege_trebuchet_default_damage)
    return {
        "siege_one_shot_threshold": int(rules.siege_one_shot_threshold),
        "siege_ballista_default_damage": bal_def,
        "siege_mangonel_default_damage": man_def,
        "siege_catapult_default_damage": cat_def,
        "siege_trebuchet_default_damage": treb_def,
        "unit_ballista_damage": _canonical_siege_damage_table(
            VANILLA_SIEGE_BALLISTA_DAMAGE, rules.unit_ballista_damage, bal_def
        ),
        "unit_mangonel_damage": _canonical_siege_damage_table(
            VANILLA_SIEGE_MANGONEL_DAMAGE, rules.unit_mangonel_damage, man_def
        ),
        "unit_catapult_damage": _canonical_siege_damage_table(
            VANILLA_SIEGE_CATAPULT_DAMAGE, rules.unit_catapult_damage, cat_def
        ),
        "unit_trebuchet_damage": _canonical_siege_damage_table(
            VANILLA_SIEGE_TREBUCHET_DAMAGE, rules.unit_trebuchet_damage, treb_def
        ),
    }


_VANILLA_SIEGE_UNIT_DAMAGE_FIELDS: dict[str, Any] = {
    "siege_one_shot_threshold": VANILLA_SIEGE_ONE_SHOT_THRESHOLD,
    "siege_ballista_default_damage": VANILLA_SIEGE_BALLISTA_DEFAULT_DAMAGE,
    "siege_mangonel_default_damage": VANILLA_SIEGE_MANGONEL_DEFAULT_DAMAGE,
    "siege_catapult_default_damage": VANILLA_SIEGE_CATAPULT_DEFAULT_DAMAGE,
    "siege_trebuchet_default_damage": VANILLA_SIEGE_TREBUCHET_DEFAULT_DAMAGE,
    "unit_ballista_damage": _canonical_siege_damage_table(
        VANILLA_SIEGE_BALLISTA_DAMAGE, {}, VANILLA_SIEGE_BALLISTA_DEFAULT_DAMAGE
    ),
    "unit_mangonel_damage": _canonical_siege_damage_table(
        VANILLA_SIEGE_MANGONEL_DAMAGE, {}, VANILLA_SIEGE_MANGONEL_DEFAULT_DAMAGE
    ),
    "unit_catapult_damage": _canonical_siege_damage_table(
        VANILLA_SIEGE_CATAPULT_DAMAGE, {}, VANILLA_SIEGE_CATAPULT_DEFAULT_DAMAGE
    ),
    "unit_trebuchet_damage": _canonical_siege_damage_table(
        VANILLA_SIEGE_TREBUCHET_DAMAGE, {}, VANILLA_SIEGE_TREBUCHET_DEFAULT_DAMAGE
    ),
}


def toolkit_combat_payload(rules: LiveRuleset) -> dict[str, Any]:
    """Project `LiveRuleset` onto the exact `OpenSHC-Tools-AI` v2 canonical combat JSON schema.

    Schema version: `TOOLKIT_COMBAT_PROJECTION_VERSION` (`openshc-tools-ai.combat.v2`).
    Merges `LiveRuleset` combat override maps onto the pinned SHC 1.41 HD (`3BB0A8C1`)
    Vanilla baselines so Vanilla, live-RAM-probed, and rebalancer-overlay rulesets produce
    the exact same JSON structure hashed by `openshc_facts.balance.combat_fingerprint`
    and `js/openshc-balance.mjs:combatFingerprint`.
    """
    from ai.corpus import probe

    payload: dict[str, Any] = {
        "version": TOOLKIT_COMBAT_PROJECTION_VERSION,
        "unit_range": _merge_canonical_int_table(VANILLA_NOMINAL_RANGES, rules.unit_range),
        "unit_health": _merge_canonical_int_table(probe._VANILLA_UNIT_HEALTH, rules.unit_health),
        "unit_speed_level": _merge_canonical_int_table(
            probe._VANILLA_UNIT_SPEED, rules.unit_speed_level
        ),
        "unit_arrow_damage": _merge_canonical_int_table(
            probe._VANILLA_UNIT_ARROW_DAMAGE, rules.unit_arrow_damage
        ),
        "unit_xbow_damage": _merge_canonical_int_table(
            probe._VANILLA_UNIT_XBOW_DAMAGE, rules.unit_xbow_damage
        ),
        "unit_stone_damage": _merge_canonical_int_table(
            probe._VANILLA_UNIT_STONE_DAMAGE, rules.unit_stone_damage
        ),
        "siege_half_ammo": bool(rules.siege_half_ammo),
    }
    payload.update(_siege_unit_damage_fields(rules))
    return payload


def toolkit_combat_fingerprint(rules: LiveRuleset) -> str:
    """Deterministic 16-hex SHA-256 combat digest matching `OpenSHC-Tools-AI` (`combat.v2`)."""
    cached = _cache_get(_TOOLKIT_COMBAT_FP_CACHE, rules)
    if cached is not None:
        return cached
    raw = json.dumps(toolkit_combat_payload(rules), separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    digest = hashlib.sha256(raw).hexdigest()[:16]
    _cache_put(_TOOLKIT_COMBAT_FP_CACHE, rules, digest)
    return digest


def melee_matrix_raw_sha256(matrix: Sequence[Sequence[int]]) -> str:
    """Full 64-hex SHA-256 of the row-major 80x80 signed little-endian int32 melee matrix (25,600 B)."""
    if len(matrix) != MELEE_MATRIX_DIM:
        raise ValueError(f"Expected {MELEE_MATRIX_DIM} melee matrix rows, got {len(matrix)}")
    flat: list[int] = []
    for r_idx, row in enumerate(matrix):
        if len(row) != MELEE_MATRIX_DIM:
            raise ValueError(
                f"Expected {MELEE_MATRIX_DIM} columns in melee row {r_idx}, got {len(row)}"
            )
        for v in row:
            iv = int(v)
            if iv < -(1 << 31) or iv >= (1 << 31):
                raise ValueError(f"Melee damage {iv} outside signed int32 range")
            flat.append(iv)
    raw = struct.pack(f"<{MELEE_MATRIX_DIM * MELEE_MATRIX_DIM}i", *flat)
    return hashlib.sha256(raw).hexdigest()


def toolkit_melee_payload(rules: LiveRuleset | CombatRules) -> dict[str, Any]:
    """Project `LiveRuleset` or `CombatRules` onto the exact `OpenSHC-Tools-AI` `melee.v1` schema.

    Schema version: `TOOLKIT_MELEE_PROJECTION_VERSION` (`openshc-tools-ai.melee.v1`).
    Matches `openshc_facts.balance.melee_payload` and `js/openshc-balance.mjs:meleePayload`
    bit-for-bit across Vanilla 1.41, Ascension 1.2.0, and custom rebalancer overlays.
    """
    return {
        "version": TOOLKIT_MELEE_PROJECTION_VERSION,
        "rows": MELEE_MATRIX_DIM,
        "cols": MELEE_MATRIX_DIM,
        "raw_sha256": melee_matrix_raw_sha256(effective_melee_matrix(rules)),
    }


def toolkit_melee_fingerprint(rules: LiveRuleset | CombatRules) -> str:
    """Deterministic 16-hex SHA-256 80x80 melee digest matching `OpenSHC-Tools-AI` (`melee.v1`)."""
    cached = _cache_get(_TOOLKIT_MELEE_FP_CACHE, rules)
    if cached is not None:
        return cached
    raw = json.dumps(toolkit_melee_payload(rules), separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    digest = hashlib.sha256(raw).hexdigest()[:16]
    _cache_put(_TOOLKIT_MELEE_FP_CACHE, rules, digest)
    return digest
