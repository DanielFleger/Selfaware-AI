"""Strict stdlib validator, typed loader & leaf enumerator for `ai.json` v2 packs.

Matches `S:/Projects/UCP/OpenSHC-Tools-AI/schemas/ai-pack.v2.schema.json` exactly:
every required key, type, regex pattern, enum, numeric range, and
`additionalProperties: false` constraint is enforced without third-party packages.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from ai.mind.wits import WITS_TIER_ORDER
from ai.observe.fairness import FAIRNESS_PROFILES, get_fairness_profile

LOBBY_SLOTS: tuple[str, ...] = (
    "rat",
    "snake",
    "pig",
    "wolf",
    "saladin",
    "caliph",
    "sultan",
    "richard",
    "frederick",
    "phillip",
    "wazir",
    "emir",
    "nizar",
    "sheriff",
    "marshal",
    "abbot",
)

STRATEGIES: tuple[str, ...] = (
    "eco.growth_first",
    "mil.raid_race",
    "mil.turtle_then_strike",
)

CASTLE_PHASES: tuple[str, ...] = (
    "PROTECT_VITALS",
    "SECURE_FRONT",
    "ENCLOSE",
    "GARRISON",
    "EXTEND",
)

ROLE_AFFINITY_KEYS: tuple[str, ...] = (
    "stealth_strike",
    "fire_raider",
    "ranged_dps",
    "heavy_melee",
    "siege_breach",
    "mobile_skirmish",
)

_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")
_ACE_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
_ABILITY_RE = re.compile(r"^[a-z]+\.[a-z0-9_]+$")

_ROOT_REQUIRED = frozenset(
    {
        "schema_version",
        "id",
        "name",
        "fairness_profile",
        "difficulty",
        "portfolio",
        "economy",
        "military",
        "castle",
        "team",
    }
)
_ROOT_ALLOWED = _ROOT_REQUIRED | frozenset({"lobby_slot", "abilities"})


class PackValidationError(ValueError):
    """Raised when an `ai.json` v2 pack fails schema or structural validation."""

    def __init__(self, errors: Sequence[str]) -> None:
        self.errors = tuple(errors)
        super().__init__("Invalid ai.json v2 pack:\n  - " + "\n  - ".join(self.errors))


@dataclass(frozen=True)
class LeafParamSpec:
    """Metadata describing one tunable leaf parameter of `ai.json` v2."""

    path: str
    kind: str  # "float", "int", "bool", "enum"
    low: Any
    high: Any
    choices: tuple[Any, ...] = ()
    evolvable: bool = True


# Authoritative list of EVERY behavioral leaf parameter in ai-pack.v2.schema.json.
SCHEMA_LEAF_SPECS: tuple[LeafParamSpec, ...] = (
    LeafParamSpec(
        "fairness_profile",
        "enum",
        "fair_human_strict",
        "samurai_daniel_legacy",
        choices=tuple(FAIRNESS_PROFILES.keys()),
        evolvable=False,
    ),
    LeafParamSpec(
        "difficulty",
        "enum",
        "casual",
        "nemesis",
        choices=WITS_TIER_ORDER,
        evolvable=False,
    ),
    LeafParamSpec(
        "abilities",
        "enum",
        ["eco.popularity_forecast", "mil.defend"],
        "all",
        choices=(["eco.popularity_forecast", "mil.defend"], "all"),
        evolvable=False,
    ),
    # Portfolio
    LeafParamSpec(
        "portfolio.primary_strategy",
        "enum",
        "eco.growth_first",
        "mil.raid_race",
        choices=STRATEGIES,
        evolvable=False,
    ),
    LeafParamSpec(
        "portfolio.aces.0.strategy",
        "enum",
        "eco.growth_first",
        "mil.turtle_then_strike",
        choices=STRATEGIES,
        evolvable=False,
    ),
    LeafParamSpec("portfolio.aces.0.weight", "float", 0.1, 2.0),
    LeafParamSpec("portfolio.switch_hysteresis", "float", 0.05, 0.50),
    LeafParamSpec("portfolio.min_phase_dwell_ticks", "int", 200, 4800),
    # Economy (10)
    LeafParamSpec("economy.growth_horizon_ticks", "int", 2400, 38400),
    LeafParamSpec("economy.payback_max_months", "int", 4, 36),
    LeafParamSpec("economy.wood_reserve_months", "float", 0.25, 3.0),
    LeafParamSpec("economy.food_reserve_units", "int", 10, 120),
    LeafParamSpec("economy.relocate_stockpile", "bool", False, True),
    LeafParamSpec("economy.retool_fletchers", "bool", False, True),
    LeafParamSpec("economy.weapon_prod_vs_merc_bias", "float", 0.0, 1.0),
    LeafParamSpec("economy.fear_factor_eco_target", "int", -5, 0),
    LeafParamSpec("economy.fear_factor_combat_target", "int", -5, 5),
    LeafParamSpec("economy.pop_buffer", "int", 50, 95),
    # Military (12)
    LeafParamSpec("military.role_affinity.stealth_strike", "float", 0.3, 2.0),
    LeafParamSpec("military.role_affinity.fire_raider", "float", 0.3, 2.0),
    LeafParamSpec("military.role_affinity.ranged_dps", "float", 0.3, 2.0),
    LeafParamSpec("military.role_affinity.heavy_melee", "float", 0.3, 2.0),
    LeafParamSpec("military.role_affinity.siege_breach", "float", 0.3, 2.0),
    LeafParamSpec("military.role_affinity.mobile_skirmish", "float", 0.3, 2.0),
    LeafParamSpec("military.risk_quantile", "float", 0.25, 0.90),
    LeafParamSpec("military.counter_adaptation_weight", "float", 0.0, 1.0),
    LeafParamSpec("military.multi_front_split_bias", "float", 0.0, 1.0),
    LeafParamSpec("military.defence_chest_coverage", "float", 0.5, 2.0),
    LeafParamSpec("military.spare_peasant_raid_floor", "int", 6, 40),
    LeafParamSpec("military.lord_sortie_min_hp_frac", "float", 0.25, 0.95),
    # Castle (5)
    LeafParamSpec(
        "castle.target_phase",
        "enum",
        "PROTECT_VITALS",
        "EXTEND",
        choices=CASTLE_PHASES,
        evolvable=False,
    ),
    LeafParamSpec("castle.granary_ring_priority", "float", 0.0, 1.5),
    LeafParamSpec("castle.moat_roi_multiplier", "float", 0.2, 2.5),
    LeafParamSpec("castle.tower_investment_bias", "float", 0.0, 2.0),
    LeafParamSpec("castle.enclose_perimeter_max_tiles", "int", 80, 360),
    # Team (3)
    LeafParamSpec("team.ally_defense_priority", "float", 0.2, 2.0),
    LeafParamSpec("team.tribute_surplus_share", "float", 0.0, 0.6),
    LeafParamSpec("team.joint_strike_bias", "float", 0.5, 2.0),
)

LEAF_SPECS_BY_PATH: Mapping[str, LeafParamSpec] = MappingProxyType(
    {spec.path: spec for spec in SCHEMA_LEAF_SPECS}
)


@dataclass(frozen=True)
class AceSpec:
    id: str
    strategy: str
    weight: float


@dataclass(frozen=True)
class PortfolioSpec:
    primary_strategy: str
    aces: tuple[AceSpec, ...]
    switch_hysteresis: float
    min_phase_dwell_ticks: int


@dataclass(frozen=True)
class EconomySpec:
    growth_horizon_ticks: int
    payback_max_months: int
    wood_reserve_months: float
    food_reserve_units: int
    relocate_stockpile: bool
    retool_fletchers: bool
    weapon_prod_vs_merc_bias: float
    fear_factor_eco_target: int
    fear_factor_combat_target: int
    pop_buffer: int


@dataclass(frozen=True)
class RoleAffinitySpec:
    stealth_strike: float
    fire_raider: float
    ranged_dps: float
    heavy_melee: float
    siege_breach: float
    mobile_skirmish: float

    def as_mapping(self) -> Mapping[str, float]:
        return MappingProxyType(
            {
                "stealth_strike": self.stealth_strike,
                "fire_raider": self.fire_raider,
                "ranged_dps": self.ranged_dps,
                "heavy_melee": self.heavy_melee,
                "siege_breach": self.siege_breach,
                "mobile_skirmish": self.mobile_skirmish,
            }
        )


@dataclass(frozen=True)
class MilitarySpec:
    role_affinity: RoleAffinitySpec
    risk_quantile: float
    counter_adaptation_weight: float
    multi_front_split_bias: float
    defence_chest_coverage: float
    spare_peasant_raid_floor: int
    lord_sortie_min_hp_frac: float


@dataclass(frozen=True)
class CastleSpec:
    target_phase: str
    granary_ring_priority: float
    moat_roi_multiplier: float
    tower_investment_bias: float
    enclose_perimeter_max_tiles: int


@dataclass(frozen=True)
class TeamSpec:
    ally_defense_priority: float
    tribute_surplus_share: float
    joint_strike_bias: float


@dataclass(frozen=True)
class AIPackV2:
    """Validated, immutable declarative AI personality pack (`ai.json` v2)."""

    schema_version: int
    id: str
    name: str
    lobby_slot: str
    fairness_profile: str
    difficulty: str
    abilities: str | tuple[str, ...]
    portfolio: PortfolioSpec
    economy: EconomySpec
    military: MilitarySpec
    castle: CastleSpec
    team: TeamSpec

    def has_ability(self, ability_id: str) -> bool:
        if self.abilities == "all":
            return True
        return ability_id in self.abilities

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "id": self.id,
            "name": self.name,
            "lobby_slot": self.lobby_slot,
            "fairness_profile": self.fairness_profile,
            "difficulty": self.difficulty,
            "abilities": "all" if self.abilities == "all" else list(self.abilities),
            "portfolio": {
                "primary_strategy": self.portfolio.primary_strategy,
                "aces": [
                    {"id": a.id, "strategy": a.strategy, "weight": a.weight}
                    for a in self.portfolio.aces
                ],
                "switch_hysteresis": self.portfolio.switch_hysteresis,
                "min_phase_dwell_ticks": self.portfolio.min_phase_dwell_ticks,
            },
            "economy": {
                "growth_horizon_ticks": self.economy.growth_horizon_ticks,
                "payback_max_months": self.economy.payback_max_months,
                "wood_reserve_months": self.economy.wood_reserve_months,
                "food_reserve_units": self.economy.food_reserve_units,
                "relocate_stockpile": self.economy.relocate_stockpile,
                "retool_fletchers": self.economy.retool_fletchers,
                "weapon_prod_vs_merc_bias": self.economy.weapon_prod_vs_merc_bias,
                "fear_factor_eco_target": self.economy.fear_factor_eco_target,
                "fear_factor_combat_target": self.economy.fear_factor_combat_target,
                "pop_buffer": self.economy.pop_buffer,
            },
            "military": {
                "role_affinity": dict(self.military.role_affinity.as_mapping()),
                "risk_quantile": self.military.risk_quantile,
                "counter_adaptation_weight": self.military.counter_adaptation_weight,
                "multi_front_split_bias": self.military.multi_front_split_bias,
                "defence_chest_coverage": self.military.defence_chest_coverage,
                "spare_peasant_raid_floor": self.military.spare_peasant_raid_floor,
                "lord_sortie_min_hp_frac": self.military.lord_sortie_min_hp_frac,
            },
            "castle": {
                "target_phase": self.castle.target_phase,
                "granary_ring_priority": self.castle.granary_ring_priority,
                "moat_roi_multiplier": self.castle.moat_roi_multiplier,
                "tower_investment_bias": self.castle.tower_investment_bias,
                "enclose_perimeter_max_tiles": self.castle.enclose_perimeter_max_tiles,
            },
            "team": {
                "ally_defense_priority": self.team.ally_defense_priority,
                "tribute_surplus_share": self.team.tribute_surplus_share,
                "joint_strike_bias": self.team.joint_strike_bias,
            },
        }


def _is_int(v: Any) -> bool:
    """Match JSON Schema `"type": "integer"` (RFC 8259): accept ints and finite integral
    floats such as `300.0`, while rejecting booleans, fractional floats (`300.5`), and NaN/Inf."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v.is_integer()
    return False


def _is_num(v: Any) -> bool:
    """Match JSON Schema `"type": "number"`: accept finite ints/floats, reject bool and NaN/Inf."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v)
    return False


def _check_object_keys(
    obj: Any,
    section: str,
    required: frozenset[str],
    allowed: frozenset[str],
    errors: list[str],
) -> bool:
    if not isinstance(obj, Mapping):
        errors.append(f"{section} must be an object")
        return False
    keys = frozenset(obj.keys())
    missing = sorted(required - keys)
    extra = sorted(keys - allowed)
    if missing:
        errors.append(f"{section} missing required keys: {missing}")
    if extra:
        errors.append(f"{section} has forbidden extra keys: {extra}")
    return not missing and not extra


def _check_int_range(
    obj: Mapping[str, Any], key: str, prefix: str, lo: int, hi: int, errors: list[str]
) -> int:
    val = obj.get(key)
    if not _is_int(val):
        errors.append(f"{prefix}.{key} must be an integer, got {type(val).__name__}")
        return lo
    if not (lo <= val <= hi):
        errors.append(f"{prefix}.{key}={val} out of range [{lo}, {hi}]")
    return int(val)


def _check_num_range(
    obj: Mapping[str, Any], key: str, prefix: str, lo: float, hi: float, errors: list[str]
) -> float:
    val = obj.get(key)
    if not _is_num(val):
        errors.append(f"{prefix}.{key} must be a number, got {type(val).__name__}")
        return lo
    fval = float(val)
    if not (lo <= fval <= hi):
        errors.append(f"{prefix}.{key}={fval} out of range [{lo}, {hi}]")
    return fval


def _check_bool(obj: Mapping[str, Any], key: str, prefix: str, errors: list[str]) -> bool:
    val = obj.get(key)
    if not isinstance(val, bool):
        errors.append(f"{prefix}.{key} must be a boolean, got {type(val).__name__}")
        return False
    return val


def validate_pack(raw: Mapping[str, Any]) -> AIPackV2:
    """Strictly validate a parsed JSON dict against `ai-pack.v2.schema.json`."""
    errors: list[str] = []
    if not _check_object_keys(raw, "root", _ROOT_REQUIRED, _ROOT_ALLOWED, errors):
        raise PackValidationError(errors)

    sv = raw.get("schema_version")
    if not _is_int(sv) or int(sv) != 2:
        errors.append(f"schema_version must equal 2, got {sv!r}")

    pack_id = raw.get("id")
    if not isinstance(pack_id, str) or not _ID_RE.match(pack_id):
        errors.append(f"id={pack_id!r} must match ^[a-z][a-z0-9_-]{{1,31}}$")

    name = raw.get("name")
    if not isinstance(name, str) or not (1 <= len(name) <= 64):
        errors.append(f"name={name!r} must be a string of length 1..64")

    lobby_slot = raw.get("lobby_slot", "abbot")
    if not isinstance(lobby_slot, str) or lobby_slot not in LOBBY_SLOTS:
        errors.append(f"lobby_slot={lobby_slot!r} not in {LOBBY_SLOTS}")

    fairness_profile = raw.get("fairness_profile")
    if not isinstance(fairness_profile, str) or fairness_profile not in FAIRNESS_PROFILES:
        errors.append(
            f"fairness_profile={fairness_profile!r} not in {tuple(FAIRNESS_PROFILES.keys())}"
        )

    difficulty = raw.get("difficulty")
    if not isinstance(difficulty, str) or difficulty not in WITS_TIER_ORDER:
        errors.append(f"difficulty={difficulty!r} not in {WITS_TIER_ORDER}")

    abilities_raw = raw.get("abilities", "all")
    abilities_val: str | tuple[str, ...] = "all"
    if abilities_raw == "all":
        abilities_val = "all"
    elif isinstance(abilities_raw, list):
        seen_ab: set[str] = set()
        for idx, item in enumerate(abilities_raw):
            if not isinstance(item, str) or not _ABILITY_RE.match(item):
                errors.append(f"abilities[{idx}]={item!r} must match ^[a-z]+\\.[a-z0-9_]+$")
            elif item in seen_ab:
                errors.append(f"abilities contains duplicate entry {item!r}")
            else:
                seen_ab.add(item)
        abilities_val = tuple(abilities_raw)
    else:
        errors.append("abilities must be 'all' or a list of unique ability IDs")

    # portfolio
    p_raw = raw.get("portfolio", {})
    p_req = frozenset({"primary_strategy", "aces", "switch_hysteresis", "min_phase_dwell_ticks"})
    aces_parsed: list[AceSpec] = []
    p_primary = STRATEGIES[0]
    p_hyst = 0.15
    p_dwell = 800
    if _check_object_keys(p_raw, "portfolio", p_req, p_req, errors):
        p_primary = str(p_raw["primary_strategy"])
        if p_primary not in STRATEGIES:
            errors.append(f"portfolio.primary_strategy={p_primary!r} not in {STRATEGIES}")
        p_hyst = _check_num_range(p_raw, "switch_hysteresis", "portfolio", 0.05, 0.50, errors)
        p_dwell = _check_int_range(p_raw, "min_phase_dwell_ticks", "portfolio", 200, 4800, errors)
        aces_raw = p_raw.get("aces")
        if not isinstance(aces_raw, list) or not (1 <= len(aces_raw) <= 6):
            errors.append("portfolio.aces must be an array of 1..6 ace entries")
        else:
            ace_req = frozenset({"id", "strategy", "weight"})
            for idx, ace in enumerate(aces_raw):
                if _check_object_keys(ace, f"portfolio.aces[{idx}]", ace_req, ace_req, errors):
                    a_id = ace["id"]
                    if not isinstance(a_id, str) or not _ACE_ID_RE.match(a_id):
                        errors.append(f"portfolio.aces[{idx}].id={a_id!r} invalid pattern")
                    a_strat = ace["strategy"]
                    if not isinstance(a_strat, str) or a_strat not in STRATEGIES:
                        errors.append(
                            f"portfolio.aces[{idx}].strategy={a_strat!r} not in {STRATEGIES}"
                        )
                    a_weight = _check_num_range(
                        ace, "weight", f"portfolio.aces[{idx}]", 0.1, 2.0, errors
                    )
                    aces_parsed.append(
                        AceSpec(id=str(a_id), strategy=str(a_strat), weight=a_weight)
                    )

    # economy
    e_raw = raw.get("economy", {})
    e_req = frozenset(
        {
            "growth_horizon_ticks",
            "payback_max_months",
            "wood_reserve_months",
            "food_reserve_units",
            "relocate_stockpile",
            "retool_fletchers",
            "weapon_prod_vs_merc_bias",
            "fear_factor_eco_target",
            "fear_factor_combat_target",
            "pop_buffer",
        }
    )
    econ_spec = None
    if _check_object_keys(e_raw, "economy", e_req, e_req, errors):
        econ_spec = EconomySpec(
            growth_horizon_ticks=_check_int_range(
                e_raw, "growth_horizon_ticks", "economy", 2400, 38400, errors
            ),
            payback_max_months=_check_int_range(
                e_raw, "payback_max_months", "economy", 4, 36, errors
            ),
            wood_reserve_months=_check_num_range(
                e_raw, "wood_reserve_months", "economy", 0.25, 3.0, errors
            ),
            food_reserve_units=_check_int_range(
                e_raw, "food_reserve_units", "economy", 10, 120, errors
            ),
            relocate_stockpile=_check_bool(e_raw, "relocate_stockpile", "economy", errors),
            retool_fletchers=_check_bool(e_raw, "retool_fletchers", "economy", errors),
            weapon_prod_vs_merc_bias=_check_num_range(
                e_raw, "weapon_prod_vs_merc_bias", "economy", 0.0, 1.0, errors
            ),
            fear_factor_eco_target=_check_int_range(
                e_raw, "fear_factor_eco_target", "economy", -5, 0, errors
            ),
            fear_factor_combat_target=_check_int_range(
                e_raw, "fear_factor_combat_target", "economy", -5, 5, errors
            ),
            pop_buffer=_check_int_range(e_raw, "pop_buffer", "economy", 50, 95, errors),
        )

    # military
    m_raw = raw.get("military", {})
    m_req = frozenset(
        {
            "role_affinity",
            "risk_quantile",
            "counter_adaptation_weight",
            "multi_front_split_bias",
            "defence_chest_coverage",
            "spare_peasant_raid_floor",
            "lord_sortie_min_hp_frac",
        }
    )
    mil_spec = None
    if _check_object_keys(m_raw, "military", m_req, m_req, errors):
        ra_raw = m_raw.get("role_affinity", {})
        ra_req = frozenset(ROLE_AFFINITY_KEYS)
        ra_vals = {k: 1.0 for k in ROLE_AFFINITY_KEYS}
        if _check_object_keys(ra_raw, "military.role_affinity", ra_req, ra_req, errors):
            for k in ROLE_AFFINITY_KEYS:
                ra_vals[k] = _check_num_range(ra_raw, k, "military.role_affinity", 0.3, 2.0, errors)
        mil_spec = MilitarySpec(
            role_affinity=RoleAffinitySpec(**ra_vals),
            risk_quantile=_check_num_range(m_raw, "risk_quantile", "military", 0.25, 0.90, errors),
            counter_adaptation_weight=_check_num_range(
                m_raw, "counter_adaptation_weight", "military", 0.0, 1.0, errors
            ),
            multi_front_split_bias=_check_num_range(
                m_raw, "multi_front_split_bias", "military", 0.0, 1.0, errors
            ),
            defence_chest_coverage=_check_num_range(
                m_raw, "defence_chest_coverage", "military", 0.5, 2.0, errors
            ),
            spare_peasant_raid_floor=_check_int_range(
                m_raw, "spare_peasant_raid_floor", "military", 6, 40, errors
            ),
            lord_sortie_min_hp_frac=_check_num_range(
                m_raw, "lord_sortie_min_hp_frac", "military", 0.25, 0.95, errors
            ),
        )

    # castle
    c_raw = raw.get("castle", {})
    c_req = frozenset(
        {
            "target_phase",
            "granary_ring_priority",
            "moat_roi_multiplier",
            "tower_investment_bias",
            "enclose_perimeter_max_tiles",
        }
    )
    castle_spec = None
    if _check_object_keys(c_raw, "castle", c_req, c_req, errors):
        t_phase = str(c_raw["target_phase"])
        if t_phase not in CASTLE_PHASES:
            errors.append(f"castle.target_phase={t_phase!r} not in {CASTLE_PHASES}")
        castle_spec = CastleSpec(
            target_phase=t_phase,
            granary_ring_priority=_check_num_range(
                c_raw, "granary_ring_priority", "castle", 0.0, 1.5, errors
            ),
            moat_roi_multiplier=_check_num_range(
                c_raw, "moat_roi_multiplier", "castle", 0.2, 2.5, errors
            ),
            tower_investment_bias=_check_num_range(
                c_raw, "tower_investment_bias", "castle", 0.0, 2.0, errors
            ),
            enclose_perimeter_max_tiles=_check_int_range(
                c_raw, "enclose_perimeter_max_tiles", "castle", 80, 360, errors
            ),
        )

    # team
    t_raw = raw.get("team", {})
    t_req = frozenset({"ally_defense_priority", "tribute_surplus_share", "joint_strike_bias"})
    team_spec = None
    if _check_object_keys(t_raw, "team", t_req, t_req, errors):
        team_spec = TeamSpec(
            ally_defense_priority=_check_num_range(
                t_raw, "ally_defense_priority", "team", 0.2, 2.0, errors
            ),
            tribute_surplus_share=_check_num_range(
                t_raw, "tribute_surplus_share", "team", 0.0, 0.6, errors
            ),
            joint_strike_bias=_check_num_range(
                t_raw, "joint_strike_bias", "team", 0.5, 2.0, errors
            ),
        )

    if errors:
        raise PackValidationError(errors)

    assert econ_spec is not None and mil_spec is not None
    assert castle_spec is not None and team_spec is not None
    return AIPackV2(
        schema_version=2,
        id=str(pack_id),
        name=str(name),
        lobby_slot=str(lobby_slot),
        fairness_profile=str(fairness_profile),
        difficulty=str(difficulty),
        abilities=abilities_val,
        portfolio=PortfolioSpec(
            primary_strategy=p_primary,
            aces=tuple(aces_parsed),
            switch_hysteresis=p_hyst,
            min_phase_dwell_ticks=p_dwell,
        ),
        economy=econ_spec,
        military=mil_spec,
        castle=castle_spec,
        team=team_spec,
    )


def load_pack(path: str | os.PathLike[str]) -> AIPackV2:
    """Read and strictly validate an `ai.json` v2 file."""
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    return validate_pack(raw)


def load_all_personalities(
    personalities_dir: str | os.PathLike[str] | None = None,
) -> Mapping[str, AIPackV2]:
    """Load and validate all `ai/personalities/*/ai.json` packs."""
    base = (
        Path(personalities_dir)
        if personalities_dir is not None
        else Path(__file__).resolve().parent.parent / "personalities"
    )
    packs: dict[str, AIPackV2] = {}
    for ai_file in sorted(base.glob("*/ai.json")):
        pack = load_pack(ai_file)
        packs[pack.id] = pack
    return MappingProxyType(packs)


def check_pack_fairness_conflicts(
    pack: AIPackV2,
    *,
    tactics: Sequence[str] = (),
    opponent_seat_kinds: Mapping[int, str] | None = None,
) -> tuple[str, ...]:
    """Run fairness-vs-ability/tactic conflict checks for a validated pack."""
    profile = get_fairness_profile(pack.fairness_profile)
    return profile.check_conflicts(
        abilities=pack.abilities,
        tactics=tactics,
        opponent_seat_kinds=opponent_seat_kinds,
    )


def get_pack_leaf(raw: Mapping[str, Any], path: str) -> Any:
    """Read a dotted leaf parameter path (supports integer list indices like `portfolio.aces.0.weight`)."""
    cur: Any = raw
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        else:
            cur = cur[part]
    return cur


def set_pack_leaf(raw: Mapping[str, Any], path: str, value: Any) -> dict[str, Any]:
    """Return a deep-copied dict with dotted leaf `path` set to `value`."""
    out = copy.deepcopy(dict(raw))
    parts = path.split(".")
    cur: Any = out
    for part in parts[:-1]:
        if isinstance(cur, list):
            cur = cur[int(part)]
        else:
            cur = cur[part]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = copy.deepcopy(value)
    else:
        cur[last] = copy.deepcopy(value)
    return out
