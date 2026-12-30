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
import weakref

from ai.corpus.schema import LiveRuleset

_BALANCE_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}
_PHYSICS_FP_CACHE: dict[int, tuple[weakref.ref[LiveRuleset], str]] = {}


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
