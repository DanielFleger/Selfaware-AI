"""L2-L3 Declarative Mind Decision Engine with structured gate audit traces.

Evaluates a validated `AIPackV2` against an immutable L0 `SeatView`, a lazy
`ConceptStore` DAG, seat-isolated Bayesian `SeatBeliefTracker`, `FairnessProfile`,
and `WitsProfile`.

Scores candidate intents across all five domains:
  1. `portfolio` (strategy & ace switching with hysteresis + minimum phase dwell)
  2. `economy` (stockpile move, fletcher retooling, payback/horizon expansion,
     wood/food reserves, weapon production vs mercenaries, eco/combat fear factor,
     popularity buffer & tax/ration control)
  3. `military` (counter-adapted role selection, risk-quantile commit gate,
     multi-front squad splitting, defence chest coverage, spare peasant raid floor,
     lord sortie HP gate)
  4. `castle` (target phase progression, granary ring, moat ROI, tower bias,
     enclose perimeter cap)
  5. `team` (ally defense relief, surplus tribute share, joint strike coordination)

Every single leaf parameter in `ai-pack.v2.schema.json` directly governs at least
one scored decision or gate (AoT Lesson #8 — zero dead knobs).
"""

from __future__ import annotations

import json
import math
import os
import weakref
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from ai import facts
from ai.brain import battle
from ai.mind.beliefs import ROLE_NAMES, SeatBeliefTracker
from ai.mind.profile import CASTLE_PHASES, AIPackV2
from ai.mind.store import ConceptStore
from ai.mind.wits import WitsProfile, get_wits_profile
from ai.observe.fairness import FairnessProfile, get_fairness_profile
from ai.observe.seat_view import FIGHTING_STATES, SeatView

DEFAULT_ENGINE_CONFIG_PATH = Path("ucp") / "villagestudio" / "selfaware_engine_config.json"

# Stronghold Crusader campfire peasant seat limit (`determinePeasantSitPosition.cpp` &
# `popularity_rules.json`). Future recruitment reserves cannot exceed attainable camp slots.
CAMPFIRE_CAPACITY = 24

# Hard lord critical HP threshold (Doctrine Section 6.3). Falling below this immediately
# triggers home-crisis survival preemption independent of portfolio `min_phase_dwell_ticks`.
LORD_CRITICAL_HP_FRAC = 0.35

# Strictly combat-capable Stronghold Crusader unit types derived from `ai/facts.py`
# (NEVER civilians like woodcutters, farmers, bakers, peasants, or ox drivers).
SIEGE_UNIT_TYPES: frozenset[int] = frozenset(facts.ENGINE_BUILDING_REACH.keys())
COMBAT_UNIT_TYPES: frozenset[int] = frozenset(
    (*facts.MELEE_UNITS, *facts.RANGED_UNITS, *facts.RAIDERS, *SIEGE_UNIT_TYPES)
)

# Minimum hostile-to-defense combat power ratio required for imminent keep threats to
# force home-crisis preemption when defenders are weak/damaged (`< 1.5` power). For healthy
# garrisons (`>= 1.5`), small raids (<= 3 units) require a genuine threat ratio against
# effective defense capacity (defenders + healthy Lord) so 3 swordsmen vs 12 defenders or
# 1 raider vs 4 defenders NEVER abort a 48-man strike force attacking the enemy Lord.
HOME_CRISIS_POWER_RATIO = 0.35
SMALL_RAID_MAX_UNITS = 3
SMALL_RAID_CRISIS_POWER_RATIO = 0.75
HEALTHY_GARRISON_MIN_POWER = 1.50
ACTIVE_ASSAULT_COLLAPSE_RATIO = 1.25
OVERWHELMING_ASSAULT_POWER_RATIO = 1.50

# Separate launch vs sustain risk-quantile lower confidence bound thresholds (Opus P0 #1):
# Launching a NEW assault requires `lcb >= LAUNCH_LCB_FLOOR` (`0.52`), while an ALREADY-ACTIVE
# assault sustains down to `SUSTAIN_LCB_FLOOR` (`0.36`), and an engaged Lord-finish push
# (enemy Lord `<= LORD_FINISH_ENEMY_HP_FRAC` with our troops on the Lord) stays committed
# unless wiped out (`< LORD_FINISH_MIN_UNITS`) or home keep faces genuine collapse.
LAUNCH_LCB_FLOOR = 0.52
SUSTAIN_LCB_FLOOR = 0.36
LORD_FINISH_ENEMY_HP_FRAC = 0.35
LORD_FINISH_MIN_UNITS = 2

# Nearby third-party home-risk check radius (retained as reference constant; actual risk uses
# smooth arrival-time decay `arrival_time_risk_weight` with zero binary cliff at 85 vs 86 tiles!).
FFA_HOME_RISK_RADIUS = 85
HOME_RISK_HALF_LIFE_TICKS = 2200.0
HOME_RISK_DECAY_EXP = 2.6

# Live-range siege-camp alarm safety margin beyond max enemy siege-engine range (Opus Wave 14 #3).
# Vanilla 1.41: max(85, 75, 85) + 6 = 91 tiles; Ascension 1.2.0: max(68, 57, 68) + 6 = 74 tiles.
SIEGE_ALARM_SAFETY_MARGIN = 6
SIEGE_CAMP_ENGINE_TYPES: frozenset[int] = frozenset(
    {
        facts.CATAPULT,
        facts.TREBUCHET,
        facts.MANGONEL,
        facts.BALLISTA,
        facts.FIRE_BALLISTA,
        facts.SIEGE_TOWER,
        facts.BATTERING_RAM,
        facts.SIEGE_TENT,
    }
)
SIEGE_CAMP_ESCORT_RADIUS = 18

# Civilian worker unit types (OpenSHC `UnitType.hpp` 1..21 excluding combat units) for exposed-worker
# raid evaluation (`allow_raid`, decoupled from `commit_attack`, Opus Wave 14 #2).
WORKER_UNIT_TYPES: frozenset[int] = frozenset(
    {1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21}
)
FAST_RAIDER_TYPES: frozenset[int] = frozenset({facts.HORSE_ARCHER, facts.KNIGHT})
STEALTH_OR_DISPOSABLE_RAIDER_TYPES: frozenset[int] = frozenset({facts.ASSASSIN, facts.SLAVE})
MELEE_BREACH_TYPES: frozenset[int] = frozenset(
    {
        facts.SPEARMAN,
        facts.PIKEMAN,
        facts.MACEMAN,
        facts.SWORDSMAN,
        facts.KNIGHT,
        facts.MONK,
        facts.ASSASSIN,
        facts.ARAB_SWORDSMAN,
        facts.TUNNELER,
    }
)

# Multi-enemy target switching hysteresis (Opus Wave 14 #5): require a challenger to beat the
# currently tracked target by >= 18% relative (and >= 0.04 absolute) so 1-archer fluctuations
# never flip targets back and forth.
TARGET_SWITCH_HYSTERESIS = 0.18

# Fortification weights aligned with `ai/mind/beliefs.py` for L0 visible castle bulk.
_FORT_BUILDING_WEIGHTS: Mapping[int, float] = MappingProxyType(
    {
        facts.TOWER_LOOKOUT_TYPE: 1.0,
        facts.TOWER_PERIMETER_TYPE: 1.0,
        facts.TOWER_DEFENSE_TYPE: 1.5,
        facts.TOWER_SQUARE_TYPE: 2.0,
        facts.TOWER_ROUND_TYPE: 2.0,
        facts.GATEHOUSE_LARGE_TYPE: 1.0,
        facts.GATEHOUSE_SMALL_TYPE: 1.0,
        facts.BRIDGE_TYPE: 0.5,
        facts.MANGONEL_BUILDING_TYPE: 1.5,
        facts.BALLISTA_BUILDING_TYPE: 1.5,
    }
)
_OUTER_ECO_BUILDING_TYPES: frozenset[int] = frozenset(
    {
        facts.HUT_TYPE,
        facts.APPLE_FARM_TYPE,
        facts.QUARRY_TYPE,
        facts.IRON_MINE_TYPE,
        facts.PITCH_RIG_TYPE,
        30,  # BT_WHEATFARM
        31,  # BT_HOPFARM
        33,  # BT_DAIRYFARM
    }
)

# Bounded, gentle late-game stalemate escalation (Opus #1): strictly 0.0 during early/mid-game
# (<= 8000 ticks) and strictly disabled when outmatched (`l0_win_prob < 0.44`) or in home crisis,
# so two cautious AIs at exact parity eventually break late-game deadlocks without disrupting
# early-game caution or existing Wave 9-12 parity tests.
PARITY_ESCALATION_START_TICK = 8000
PARITY_ESCALATION_FULL_TICK = 28000
PARITY_ESCALATION_MIN_WIN_PROB = 0.47
PARITY_ESCALATION_MIN_UNITS = 12
PARITY_ESCALATION_MAX_BONUS = 0.15
PARITY_ESCALATION_UNCERTAINTY_DAMP = 0.35

# Crisp Hand contract for Mind `fear_target` & `tax_mode` outputs (Stage 2 `ai/run.py` wiring):
FEAR_TARGET_RANGE: tuple[int, int] = (-5, 5)
TAX_MODE_CONTRACTS: Mapping[str, Mapping[str, Any]] = MappingProxyType(
    {
        "cut_tax_boost_pop": MappingProxyType(
            {
                "tax_direction": "down_to_neutral",
                "harvest_allowed": False,
                "ration_boost_allowed": True,
                "description": (
                    "Popularity below pop_buffer - 2: drop tax to neutral (<= neutral_level) "
                    "and allow ration bump until popularity recovers above pop_buffer."
                ),
            }
        ),
        "hold_tax_steady": MappingProxyType(
            {
                "tax_direction": "hold_at_buffer",
                "harvest_allowed": False,
                "ration_boost_allowed": False,
                "description": (
                    "Popularity within [pop_buffer - 2, pop_buffer + 6]: hold steady tax "
                    "without spending headroom below pop_buffer."
                ),
            }
        ),
        "raise_tax_harvest": MappingProxyType(
            {
                "tax_direction": "step_up_harvest",
                "harvest_allowed": True,
                "ration_boost_allowed": False,
                "description": (
                    "Popularity exceeds pop_buffer + 6: Hand is authorized to step tax UP "
                    "to harvest surplus popularity into gold (respecting arrival guard while growing)."
                ),
            }
        ),
    }
)

# Explicit structured contract separating Hand-consumed Mind outputs (read by `ai/run.py` &
# `ai/brain/army.py`) from telemetry-only diagnostic fields (audit/logging/creator only).
HAND_CONSUMED_FIELDS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "portfolio": ("active_strategy", "active_ace", "home_crisis_preempted"),
        "economy": (
            "tax_mode",
            "fear_target",
            "supply_mode",
            "retool_crossbows",
            "payback_approved",
            "effective_payback_months",
            "wood_reserve_met",
            "food_reserve_met",
        ),
        "military": (
            "primary_role",
            "squad_fronts",
            "commit_attack",
            "allow_raid",
            "target_slot",
            "assault_active",
            "lord_finish_active",
            "recall_mode",
            "recall_units_needed",
            "home_collapse",
            "defence_chest_met",
            "required_chest",
            "uncovered_threat_gold",
            "deployment_ready",
            "recruit_reserve_met",
            "effective_recruit_floor",
            "lord_order",
            "home_crisis_active",
            "siege_camp_detected",
            "siege_camp_threat",
            "siege_camp_alarm_radius",
        ),
        "castle": (
            "target_phase",
            "normalized_castle_phase",
            "phase_advance_wanted",
            "enclose_allowed",
        ),
        "team": ("tribute_gold", "joint_target"),
    }
)

TELEMETRY_ONLY_FIELDS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "portfolio": (
            "primary_strategy",
            "switched",
            "dwell_passed",
            "strategy_scores",
            "home_crisis_reasons",
            "fallback_preference",
            "f8_rules_active",
            "f10_rng_active",
            "lookahead_depth",
        ),
        "economy": (
            "relocate_stockpile",
            "payback_max_months",
            "horizon_months",
            "payback_cap_ok",
            "horizon_covers_payback",
            "payback_binding_axis",
            "payback_masked",
            "post_payback_yield_months",
            "eco_chain_depth",
            "option_scores",
            "tax_harvest_allowed",
            "in_combat_fear_phase",
        ),
        "military": (
            "role_scores",
            "standing_home_defense_gold",
            "ready_combat_units",
            "raid_peasants_ready",
            "campfire_capacity",
            "free_people_for_recruit",
            "recruit_reserve_fraction",
            "lcb_win_prob",
            "effective_lcb_floor",
            "launch_lcb_floor",
            "sustain_lcb_floor",
            "enemy_lord_hp_ratio",
            "home_risk_hp",
            "home_risk_score",
            "parity_escalation_bonus",
            "target_fort_index",
            "raid_reason",
            "exposed_worker_value",
            "raider_escape_safe",
            "siege_camp_engines",
            "siege_camp_escorts",
            "siege_camp_nearest_dist",
            "ally_active_units",
            "ally_idle_units",
            "ally_effective_weight",
            "f8_wave_read",
            "f10_shot_foresight",
        ),
        "castle": ("castle_progress", "castle_planning_depth", "option_scores"),
        "team": ("option_scores",),
    }
)

# Canonical operational fallback directives wired from `strategy-author.v1` `fallback`.
FALLBACK_DIRECTIVES: Mapping[str, Mapping[str, Any]] = MappingProxyType(
    {
        "deny_replacements": MappingProxyType(
            {
                "preferred_strategy": "mil.raid_race",
                "preferred_role": "fire_raider",
                "economy_action": "consolidate_treasury",
                "castle_action": "build_front_wall",
                "team_priority": "join_ally_strike",
                "description": "Harass enemy recruitment and resource lines when primary offensive stalls.",
            }
        ),
        "stabilize_economy": MappingProxyType(
            {
                "preferred_strategy": "eco.growth_first",
                "preferred_role": "ranged_dps",
                "economy_action": "fallback_stabilize_economy",
                "castle_action": "build_granary_ring",
                "team_priority": "coordinate_passive",
                "description": "Restore popularity, food, and wood buffers before re-engaging.",
            }
        ),
        "fortify_keep": MappingProxyType(
            {
                "preferred_strategy": "mil.turtle_then_strike",
                "preferred_role": "ranged_dps",
                "economy_action": "consolidate_treasury",
                "castle_action": "build_and_man_tower",
                "team_priority": "defend_ally",
                "description": "Harden keep towers, moat, and garrison when stalled or pressured.",
            }
        ),
        "counter_raid": MappingProxyType(
            {
                "preferred_strategy": "mil.raid_race",
                "preferred_role": "mobile_skirmish",
                "economy_action": "bank_gold_for_mercs",
                "castle_action": "build_front_wall",
                "team_priority": "join_ally_strike",
                "description": "Launch fast mobile counter-raids against exposed enemy wings.",
            }
        ),
        "support_ally": MappingProxyType(
            {
                "preferred_strategy": "mil.turtle_then_strike",
                "preferred_role": "heavy_melee",
                "economy_action": "consolidate_treasury",
                "castle_action": "build_granary_ring",
                "team_priority": "defend_ally",
                "description": "Prioritize ally defense relief, tribute, and joint strikes.",
            }
        ),
    }
)


# Effective gold replacement value per healthy combat unit (Vanilla 1.41 SHC baseline;
# live ruleset `unit_gold_costs` overrides any unit when provided on `DecisionContext`).
_DEFAULT_UNIT_DEFENSE_GOLD: Mapping[int, float] = MappingProxyType(
    {
        facts.SLAVE: 5.0,
        facts.SLINGER: 12.0,
        facts.SPEARMAN: 18.0,
        facts.ARCHER: 25.0,
        facts.MACEMAN: 40.0,
        facts.PIKEMAN: 55.0,
        facts.CROSSBOWMAN: 60.0,
        facts.ASSASSIN: 60.0,
        facts.ARAB_ARCHER: 75.0,
        facts.SWORDSMAN: 75.0,
        facts.ARAB_SWORDSMAN: 80.0,
        facts.HORSE_ARCHER: 80.0,
        facts.KNIGHT: 90.0,
        facts.FIRE_THROWER: 100.0,
        facts.MONK: 25.0,
        facts.CATAPULT: 150.0,
        facts.TREBUCHET: 150.0,
        facts.BATTERING_RAM: 150.0,
        facts.SIEGE_TOWER: 150.0,
        facts.BALLISTA: 50.0,
        facts.MANGONEL: 50.0,
        facts.FIRE_BALLISTA: 150.0,
        facts.PORTABLE_SHIELD: 5.0,
    }
)


def _unit_combat_power(unit_type: int, health: int) -> float:
    """Health-fraction weighted combat power for genuine combat units (0.0 for civilians/dead)."""
    if unit_type not in COMBAT_UNIT_TYPES or health <= 0:
        return 0.0
    max_hp = float(facts.HEALTH.get(unit_type, 10000))
    return min(1.0, float(health) / max(1.0, max_hp))


def _unit_defense_gold_value(
    unit_type: int,
    health: int,
    unit_gold_costs: Mapping[int, int] | None = None,
) -> float:
    """Health-weighted gold defense value of one standing combat unit (0.0 for civilians/dead)."""
    power = _unit_combat_power(unit_type, health)
    if power <= 0.0:
        return 0.0
    base_val = _DEFAULT_UNIT_DEFENSE_GOLD.get(unit_type, 65.0)
    if unit_gold_costs and unit_type in unit_gold_costs:
        live_cost = float(unit_gold_costs[unit_type])
        # European units have weapon/armor value beyond raw barracks gold; keep max of live & base
        unit_val = live_cost if unit_type >= 70 else max(live_cost, base_val)
    else:
        unit_val = base_val
    return power * unit_val


def _standing_home_defense_gold(
    seat_view: SeatView,
    unit_gold_costs: Mapping[int, int] | None = None,
) -> float:
    """Compute standing home defense gold value from own combat units near home/castle."""
    home = seat_view.home
    home_x = home[0] if home is not None else 0
    home_y = home[1] if home is not None else 0
    threat_rad = facts.THREAT_RADIUS
    outer_rad = threat_rad * 2
    total = 0.0
    for own_u in seat_view.own_units:
        val = _unit_defense_gold_value(own_u.unit_type, own_u.health, unit_gold_costs)
        if val <= 0.0:
            continue
        if home is None:
            total += val
            continue
        dx = own_u.x - home_x
        if dx < 0:
            dx = -dx
        dy = own_u.y - home_y
        if dy < 0:
            dy = -dy
        dist_home = dx if dx >= dy else dy
        if dist_home <= threat_rad:
            total += val
        elif dist_home <= outer_rad:
            total += 0.25 * val
    return total


# Canonical Stronghold Crusader AI character ID -> aiSwapper lobby slot name
# (grounded in OpenSHC AICState / tools/league/worker_runner.py).
CHARACTER_NAME_BY_AI_ID: Mapping[int, str] = MappingProxyType(
    {
        1: "rat",
        2: "snake",
        3: "pig",
        4: "wolf",
        5: "saladin",
        6: "caliph",
        7: "sultan",
        8: "richard",
        9: "frederick",
        10: "phillip",
        11: "wazir",
        12: "emir",
        13: "nizar",
        14: "sheriff",
        15: "marshal",
        16: "abbot",
    }
)
AI_ID_BY_CHARACTER_NAME: Mapping[str, int] = MappingProxyType(
    {name: ai_id for ai_id, name in CHARACTER_NAME_BY_AI_ID.items()}
)


def _is_contained_in(target: Path, root: Path) -> bool:
    try:
        target.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _is_safe_pack_id(pack_id: str) -> bool:
    return bool(pack_id) and all(c.isalnum() or c in ("_", "-") for c in pack_id)


@dataclass(frozen=True)
class EngineBridgeConfig:
    """Runtime settings written by UCP3 `selfaware-engine/init.lua` to JSON."""

    enabled: bool = True
    fairness_profile: str | None = None
    wits_tier: str | None = None
    decision_cadence_ticks: int | None = None
    lookahead_depth: int | None = None
    multitask_squad_cap: int | None = None
    counter_adaptation_scale: float | None = None
    telemetry_enabled: bool = True
    decision_trace: bool = False
    snapshot_interval_ticks: int | None = None
    balance_auto_probe: bool = True
    personalities: Mapping[str, Mapping[str, Any]] = field(
        default_factory=lambda: MappingProxyType({})
    )
    schema_version: str = "selfaware-engine-bridge.v1"
    source_path: str | None = None

    def configured_ai_ids(self, *, repo_root: Path | None = None) -> frozenset[int]:
        """Return Stronghold Crusader `current_ai` IDs bound to resolvable, schema-valid UCP3 packs."""
        if not self.enabled or not self.personalities:
            return frozenset()
        ids: set[int] = set()
        for key, entry in self.personalities.items():
            norm_key = str(key).strip().lower()
            ai_id = AI_ID_BY_CHARACTER_NAME.get(norm_key)
            if ai_id is None or not isinstance(entry, Mapping):
                continue
            if not (entry.get("pack_path") or entry.get("packPath") or entry.get("id")):
                continue
            resolved = self.resolve_personality_pack(norm_key, ai_id=ai_id, repo_root=repo_root)
            if resolved is None:
                continue
            try:
                raw_pack = json.loads(resolved.read_text(encoding="utf-8"))
                if not isinstance(raw_pack, Mapping):
                    continue
                if raw_pack.get("schema") == "strategy-author.v1":
                    from ai.mind.author import compile_author_spec

                    compile_author_spec(raw_pack)
                else:
                    from ai.mind.profile import validate_pack

                    validate_pack(raw_pack)
            except Exception:
                continue
            ids.add(ai_id)
        return frozenset(ids)

    def resolve_personality_pack(
        self,
        slot_or_key: int | str,
        *,
        ai_id: int | None = None,
        repo_root: Path | None = None,
    ) -> Path | None:
        """Resolve a configured personality pack JSON path for `slot_or_key` or `ai_id`.

        Enforces strict path containment within trusted game/repo roots (rejects `..`
        traversal and out-of-root absolute paths).
        """
        if not self.enabled or not self.personalities:
            return None
        lookup_keys: list[str] = [str(slot_or_key), str(slot_or_key).strip().lower()]
        if ai_id is not None:
            char_name = CHARACTER_NAME_BY_AI_ID.get(int(ai_id))
            if char_name:
                lookup_keys.append(char_name)
        entry = None
        for k in lookup_keys:
            cand_entry = self.personalities.get(k)
            if isinstance(cand_entry, Mapping):
                entry = cand_entry
                break
        if entry is None:
            return None

        roots: list[Path] = []
        if self.source_path:
            src_p = Path(self.source_path).resolve()
            # Typical layout: <game_dir>/ucp/villagestudio/selfaware_engine_config.json
            # Trust game root (parent of `ucp/`) and the bridge dir itself, NOT broad OS parents.
            if (
                src_p.parent.name.lower() == "villagestudio"
                and src_p.parent.parent.name.lower() == "ucp"
            ):
                roots.append(src_p.parent.parent.parent)
            roots.append(src_p.parent)
        if repo_root is not None:
            roots.append(Path(repo_root).resolve())
        if not roots:
            return None

        pack_path = entry.get("pack_path") or entry.get("packPath")
        if isinstance(pack_path, str) and pack_path.strip():
            raw_p = Path(pack_path)
            if raw_p.is_absolute():
                resolved = raw_p.resolve()
                if resolved.is_file() and any(_is_contained_in(resolved, r) for r in roots):
                    return resolved
            elif ".." not in raw_p.parts:
                for base in roots:
                    joined = (base / raw_p).resolve()
                    if joined.is_file() and _is_contained_in(joined, base):
                        return joined
        pack_id = entry.get("id")
        if isinstance(pack_id, str) and _is_safe_pack_id(pack_id.strip()):
            clean_id = pack_id.strip()
            for base in roots:
                joined = (base / "ai" / "personalities" / clean_id / "ai.json").resolve()
                if joined.is_file() and _is_contained_in(joined, base):
                    return joined
        return None

    def resolve_fairness_profile(self, fallback: str = "fair_human_strict") -> FairnessProfile:
        if not self.enabled or self.fairness_profile is None:
            return get_fairness_profile(fallback)
        return get_fairness_profile(self.fairness_profile)

    def resolve_wits_profile(self, fallback: str = "standard") -> WitsProfile:
        tier_name = self.wits_tier if (self.enabled and self.wits_tier is not None) else fallback
        base = get_wits_profile(tier_name)
        if not self.enabled:
            return base
        return WitsProfile(
            tier=base.tier,
            tier_rank=base.tier_rank,
            decision_cadence_ticks=(
                self.decision_cadence_ticks
                if self.decision_cadence_ticks is not None
                else base.decision_cadence_ticks
            ),
            lookahead_depth=(
                self.lookahead_depth if self.lookahead_depth is not None else base.lookahead_depth
            ),
            multitask_squad_cap=(
                self.multitask_squad_cap
                if self.multitask_squad_cap is not None
                else base.multitask_squad_cap
            ),
            counter_adaptation_scale=(
                self.counter_adaptation_scale
                if self.counter_adaptation_scale is not None
                else base.counter_adaptation_scale
            ),
            eco_chain_depth=base.eco_chain_depth,
            castle_planning_depth=base.castle_planning_depth,
            micro_precision=base.micro_precision,
            allow_cheats=False,
        )


def _opt_clamped_int(raw: Any, lo: int, hi: int) -> int | None:
    if raw is None or isinstance(raw, bool):
        return None
    val = int(round(float(raw)))
    return max(lo, min(hi, val))


def _strict_cfg_bool(raw: Mapping[str, Any], key: str, default: bool) -> bool:
    if key not in raw or raw[key] is None:
        return default
    val = raw[key]
    if not isinstance(val, bool):
        raise ValueError(f"Engine bridge config '{key}' must be a boolean, got {val!r}")
    return val


def load_engine_config(
    path: str | os.PathLike[str] | None = None,
) -> EngineBridgeConfig | None:
    """Load UCP3 `ucp/villagestudio/selfaware_engine_config.json` when present.

    Returns `None` if the bridge config file does not exist. Validates `fairness_profile`,
    `wits_tier`, and strict boolean flags when enabled.
    """
    if path is not None:
        cfg_path = Path(path)
    else:
        env_path = os.environ.get("SELFAWARE_ENGINE_CONFIG")
        cfg_path = Path(env_path) if env_path else DEFAULT_ENGINE_CONFIG_PATH
    if not cfg_path.is_file():
        return None

    raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise ValueError(f"Engine bridge config at {cfg_path} must be a JSON object")

    enabled = _strict_cfg_bool(raw, "enabled", True)
    if not enabled:
        return EngineBridgeConfig(
            enabled=False,
            schema_version=str(raw.get("schema_version", "selfaware-engine-bridge.v1")),
            source_path=str(cfg_path),
        )

    fairness_name = raw.get("fairness_profile")
    if fairness_name is not None:
        if not isinstance(fairness_name, str):
            raise ValueError(
                f"Engine bridge config 'fairness_profile' must be a string, got {fairness_name!r}"
            )
        get_fairness_profile(fairness_name)

    wits_tier = raw.get("wits_tier")
    if wits_tier is not None:
        if not isinstance(wits_tier, str):
            raise ValueError(
                f"Engine bridge config 'wits_tier' must be a string, got {wits_tier!r}"
            )
        get_wits_profile(wits_tier)

    raw_scale = raw.get("counter_adaptation_scale")
    scale: float | None = None
    if raw_scale is not None and not isinstance(raw_scale, bool):
        f_scale = float(raw_scale)
        is_pct = f_scale > 1.0 or (
            isinstance(raw_scale, int)
            and str(raw.get("schema_version", "")) == "selfaware-engine-bridge.v1"
        )
        scale = max(0.0, min(1.0, f_scale / 100.0 if is_pct else f_scale))

    raw_personalities = raw.get("personalities")
    parsed_personalities: dict[str, Mapping[str, Any]] = {}
    if isinstance(raw_personalities, Mapping):
        for slot_k, entry in raw_personalities.items():
            if not isinstance(slot_k, str) or not isinstance(entry, Mapping):
                continue
            clean_entry: dict[str, Any] = {}
            for ek in ("id", "pack_path", "packPath", "fairness_profile", "fairnessProfile"):
                val = entry.get(ek)
                if val is not None:
                    if not isinstance(val, str):
                        raise ValueError(
                            f"Engine bridge config personalities[{slot_k!r}].{ek} must be a string"
                        )
                    clean_entry[ek] = val
            if "packPath" in clean_entry and "pack_path" not in clean_entry:
                clean_entry["pack_path"] = clean_entry["packPath"]
            if "fairnessProfile" in clean_entry and "fairness_profile" not in clean_entry:
                clean_entry["fairness_profile"] = clean_entry["fairnessProfile"]
            parsed_personalities[slot_k.strip().lower()] = MappingProxyType(clean_entry)

    return EngineBridgeConfig(
        enabled=True,
        fairness_profile=fairness_name,
        wits_tier=wits_tier,
        decision_cadence_ticks=_opt_clamped_int(raw.get("decision_cadence_ticks"), 1, 120),
        lookahead_depth=_opt_clamped_int(raw.get("lookahead_depth"), 1, 4),
        multitask_squad_cap=_opt_clamped_int(raw.get("multitask_squad_cap"), 1, 16),
        counter_adaptation_scale=scale,
        telemetry_enabled=_strict_cfg_bool(raw, "telemetry_enabled", True),
        decision_trace=_strict_cfg_bool(raw, "decision_trace", False),
        snapshot_interval_ticks=_opt_clamped_int(raw.get("snapshot_interval_ticks"), 1, 800),
        balance_auto_probe=_strict_cfg_bool(raw, "balance_auto_probe", True),
        personalities=MappingProxyType(parsed_personalities),
        schema_version=str(raw.get("schema_version", "selfaware-engine-bridge.v1")),
        source_path=str(cfg_path),
    )


# Canonical tactical role counter matrix (`counter_table[own_role][enemy_role]`).
# Grounded in ai/catalog/tactics.json (`mil.counter_pick`) and OpenSHC damage tables,
# dynamically modulated from live `rules` unit gold/HP/damage/range via
# `role_counter_matrix_for_rules(rules)`.
ROLE_COUNTER_MATRIX: Mapping[str, Mapping[str, float]] = MappingProxyType(
    {
        "stealth_strike": MappingProxyType(
            {
                "stealth_strike": 1.00,
                "fire_raider": 1.10,
                "ranged_dps": 1.44,
                "heavy_melee": 1.46,
                "siege_breach": 1.58,
                "mobile_skirmish": 0.90,
            }
        ),
        "fire_raider": MappingProxyType(
            {
                "stealth_strike": 0.85,
                "fire_raider": 1.00,
                "ranged_dps": 0.70,
                "heavy_melee": 0.78,
                "siege_breach": 1.35,
                "mobile_skirmish": 0.72,
            }
        ),
        "ranged_dps": MappingProxyType(
            {
                "stealth_strike": 0.98,
                "fire_raider": 1.62,
                "ranged_dps": 1.00,
                "heavy_melee": 1.48,
                "siege_breach": 1.25,
                "mobile_skirmish": 1.42,
            }
        ),
        "heavy_melee": MappingProxyType(
            {
                "stealth_strike": 1.36,
                "fire_raider": 1.38,
                "ranged_dps": 1.42,
                "heavy_melee": 1.00,
                "siege_breach": 1.28,
                "mobile_skirmish": 1.30,
            }
        ),
        "siege_breach": MappingProxyType(
            {
                "stealth_strike": 0.65,
                "fire_raider": 0.85,
                "ranged_dps": 1.34,
                "heavy_melee": 1.12,
                "siege_breach": 1.00,
                "mobile_skirmish": 0.70,
            }
        ),
        "mobile_skirmish": MappingProxyType(
            {
                "stealth_strike": 1.28,
                "fire_raider": 1.28,
                "ranged_dps": 1.08,
                "heavy_melee": 0.94,
                "siege_breach": 1.48,
                "mobile_skirmish": 1.00,
            }
        ),
    }
)

# Representative recruitable unit sets per abstract military role for live-rules counter derivation.
_ROLE_REP_UNITS: Mapping[str, tuple[int, ...]] = MappingProxyType(
    {
        "stealth_strike": (facts.ASSASSIN,),
        "fire_raider": (facts.SLAVE, facts.FIRE_THROWER),
        "ranged_dps": (facts.CROSSBOWMAN, facts.ARAB_ARCHER, facts.ARCHER, facts.SLINGER),
        "heavy_melee": (
            facts.SWORDSMAN,
            facts.ARAB_SWORDSMAN,
            facts.PIKEMAN,
            facts.MACEMAN,
            facts.SPEARMAN,
        ),
        "siege_breach": (facts.CATAPULT, facts.TREBUCHET, facts.BATTERING_RAM),
        "mobile_skirmish": (facts.HORSE_ARCHER, facts.KNIGHT),
    }
)

# Baseline Vanilla effective gold costs (gold + approximate kit value) when `rules` omits an entry.
_ROLE_BASELINE_UNIT_COSTS: Mapping[int, float] = MappingProxyType(
    {
        facts.ARCHER: 32.0,
        facts.CROSSBOWMAN: 75.0,
        facts.SPEARMAN: 22.0,
        facts.PIKEMAN: 75.0,
        facts.MACEMAN: 65.0,
        facts.SWORDSMAN: 95.0,
        facts.KNIGHT: 115.0,
        facts.CATAPULT: 150.0,
        facts.TREBUCHET: 150.0,
        facts.BATTERING_RAM: 150.0,
        facts.ARAB_ARCHER: 75.0,
        facts.SLAVE: 5.0,
        facts.SLINGER: 12.0,
        facts.ASSASSIN: 60.0,
        facts.HORSE_ARCHER: 80.0,
        facts.ARAB_SWORDSMAN: 80.0,
        facts.FIRE_THROWER: 100.0,
    }
)

_ROLE_COUNTER_CACHE: dict[int, tuple[weakref.ref, Mapping[str, Mapping[str, float]]]] = {}
_VANILLA_PAIR_EFF_CACHE: dict[tuple[str, str], float] | None = None


def _unit_live_effective_cost(uid: int, rules: Any) -> float:
    base = float(_ROLE_BASELINE_UNIT_COSTS.get(uid, 60.0))
    if rules is None:
        return base
    costs = getattr(rules, "unit_gold_cost", None) or getattr(rules, "unit_prices", None)
    if isinstance(costs, Mapping) and costs.get(uid) is not None:
        gold = float(costs[uid])
        # European barracks units also carry equipment/horse overhead beyond raw recruit gold
        req = facts.EURO_UNIT_REQUIREMENTS.get(uid)
        if req is not None:
            equip_overhead = max(0.0, base - float(req["gold"]))
            return max(5.0, gold + 0.50 * equip_overhead)
        return max(5.0, gold)
    return base


def _role_pair_stat_efficiency(
    own_role: str,
    enemy_role: str,
    table: Mapping[str, Any],
    rules: Any,
) -> float:
    """Compute live cost-normalized combat effectiveness of `own_role` vs `enemy_role`."""
    health = table.get("health") or {}
    melee = table.get("melee") or {}
    shots = table.get("shots") or {}
    reach = table.get("reach") or {}
    own_units = _ROLE_REP_UNITS[own_role]
    enemy_units = _ROLE_REP_UNITS[enemy_role]

    if own_role == "siege_breach":
        # Siege breach value scales with live catapult/trebuchet reach vs enemy shooter reach
        siege_rng = 0.5 * (
            float(
                (getattr(rules, "unit_range", None) or {}).get(facts.CATAPULT, 75)
                if rules is not None
                else 75
            )
            + float(
                (getattr(rules, "unit_range", None) or {}).get(facts.TREBUCHET, 85)
                if rules is not None
                else 85
            )
        )
        shooter_rng = float(reach.get(facts.CROSSBOWMAN, 54))
        return max(0.4, siege_rng / max(20.0, shooter_rng))

    pair_scores: list[float] = []
    for o_u in own_units:
        o_hp = float(health.get(o_u, 10000))
        o_cost = _unit_live_effective_cost(o_u, rules)
        o_rng = float(reach.get(o_u, 0))
        o_shot_row = shots.get(o_u) or {}
        o_melee_row = melee.get(o_u) or {}
        best_vs_enemies: list[float] = []
        for e_u in enemy_units:
            e_hp = float(health.get(e_u, 10000))
            e_cost = _unit_live_effective_cost(e_u, rules)
            e_rng = float(reach.get(e_u, 0))
            e_shot_row = shots.get(e_u) or {}
            e_melee_row = melee.get(e_u) or {}

            # Own offensive DPS proxy against e_u (ranged volleys + melee)
            o_melee_dps = float(o_melee_row.get(e_u, 15))
            o_ranged_dps = float(o_shot_row.get(e_u, 0.0)) * (
                120.0 if o_u == facts.CROSSBOWMAN else (45.0 if o_u == facts.SLINGER else 70.0)
            )
            if o_rng > 0:
                range_factor = 0.75 + 0.25 * min(1.4, o_rng / 48.0)
                o_dps = max(o_melee_dps, o_ranged_dps * range_factor)
            else:
                o_dps = o_melee_dps

            # Enemy offensive DPS proxy against o_u
            e_melee_dps = float(e_melee_row.get(o_u, 15))
            e_ranged_dps = float(e_shot_row.get(o_u, 0.0)) * (
                120.0 if e_u == facts.CROSSBOWMAN else (45.0 if e_u == facts.SLINGER else 70.0)
            )
            if e_rng > 0:
                e_range_factor = 0.75 + 0.25 * min(1.4, e_rng / 48.0)
                e_dps = max(e_melee_dps, e_ranged_dps * e_range_factor)
            else:
                e_dps = e_melee_dps

            # Lanchester-like cost-normalized exchange ratio: (own_hp*own_dps/own_cost) / (e_hp*e_dps/e_cost)
            own_eff = (o_hp * max(5.0, o_dps)) / max(5.0, o_cost * o_cost)
            enemy_eff = (e_hp * max(5.0, e_dps)) / max(5.0, e_cost * e_cost)
            ratio = math.sqrt(max(0.05, own_eff) / max(0.05, enemy_eff))
            best_vs_enemies.append(max(0.35, min(2.50, ratio)))
        if best_vs_enemies:
            pair_scores.append(sum(best_vs_enemies) / float(len(best_vs_enemies)))
    if not pair_scores:
        return 1.0
    # Favor the best counter-unit(s) available in `own_role` (top-2 average) so a role carrying
    # a strong counter (e.g. Swordsman vs Maceman, Crossbow vs Heavy) gets full credit.
    pair_scores.sort(reverse=True)
    top = pair_scores[: min(2, len(pair_scores))]
    return sum(top) / float(len(top))


def _vanilla_pair_efficiencies() -> dict[tuple[str, str], float]:
    global _VANILLA_PAIR_EFF_CACHE
    if _VANILLA_PAIR_EFF_CACHE is None:
        base_tbl = battle.table_for_rules(None)
        _VANILLA_PAIR_EFF_CACHE = {
            (o_r, e_r): _role_pair_stat_efficiency(o_r, e_r, base_tbl, None)
            for o_r in ROLE_NAMES
            for e_r in ROLE_NAMES
        }
    return _VANILLA_PAIR_EFF_CACHE


def role_counter_matrix_for_rules(rules: Any = None) -> Mapping[str, Mapping[str, float]]:
    """Derive a balance-aware role counter matrix from live `rules` unit gold/HP/damage/range.

    Under Vanilla (`rules is None` or unmodded), returns canonical `ROLE_COUNTER_MATRIX`.
    Under modded balances (e.g. Ascension 1.2.0), modulates every `(own_role, enemy_role)` entry
    using live `rules` unit stat efficiency ratios relative to Vanilla so price/HP/damage/range
    changes directly shift counter-role attractiveness!
    """
    if rules is None or getattr(rules, "is_modded", None) is False:
        return ROLE_COUNTER_MATRIX
    if getattr(rules, "provenance", None) == "openshc_141_base":
        return ROLE_COUNTER_MATRIX

    rid = id(rules)
    cached = _ROLE_COUNTER_CACHE.get(rid)
    if cached is not None and cached[0]() is rules:
        return cached[1]

    live_tbl = battle.table_for_rules(rules)
    van_eff = _vanilla_pair_efficiencies()
    derived: dict[str, Mapping[str, float]] = {}
    for o_r in ROLE_NAMES:
        row: dict[str, float] = {}
        for e_r in ROLE_NAMES:
            base_val = float(ROLE_COUNTER_MATRIX[o_r][e_r])
            live_val = _role_pair_stat_efficiency(o_r, e_r, live_tbl, rules)
            ref_val = max(1e-6, van_eff[(o_r, e_r)])
            # Bounded smooth modulation from live stat shift (0.72x .. 1.38x)
            shift = max(0.72, min(1.38, (live_val / ref_val) ** 0.55))
            row[e_r] = round(max(0.50, min(1.95, base_val * shift)), 4)
        derived[o_r] = MappingProxyType(row)
    result = MappingProxyType(derived)
    try:
        ref = weakref.ref(rules, lambda _r, _id=rid: _ROLE_COUNTER_CACHE.pop(_id, None))
        _ROLE_COUNTER_CACHE[rid] = (ref, result)
    except TypeError:
        pass
    return result


PHASE_INDEX: Mapping[str, int] = MappingProxyType(
    {phase: idx for idx, phase in enumerate(CASTLE_PHASES)}
)

# Runtime/campaign phase aliases mapped onto canonical `CASTLE_PHASES` so live runtime labels
# like `"HARASS_AND_BREACH"` (emitted once settled + tower/closed ring) never fall back to 0%!
CASTLE_PHASE_ALIASES: Mapping[str, str] = MappingProxyType(
    {
        "PROTECT_VITALS": "PROTECT_VITALS",
        "SECURE_FRONT": "SECURE_FRONT",
        "HARASS_AND_BREACH": "ENCLOSE",
        "ENCLOSE": "ENCLOSE",
        "GARRISON": "GARRISON",
        "EXTEND": "EXTEND",
        "FORTIFY_KEEP": "SECURE_FRONT",
        "BREACH": "ENCLOSE",
        "EXPAND": "EXTEND",
    }
)

# Minimum `team.joint_strike_bias` required to proactively export `joint_target` / choose
# `join_ally_strike` when the ally is NOT critically threatened (0.85 * 0.65 = 0.5525 > 0.55).
JOINT_STRIKE_BIAS_THRESHOLD = 0.65


def normalize_castle_phase(phase: str | None) -> str:
    """Normalize runtime/campaign castle phase labels into canonical `CASTLE_PHASES`."""
    if not phase:
        return "PROTECT_VITALS"
    key = str(phase).strip().upper().replace("-", "_").replace(" ", "_")
    if key in PHASE_INDEX:
        return key
    return CASTLE_PHASE_ALIASES.get(key, "PROTECT_VITALS")


def _chebyshev(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def live_siege_alarm_radius(
    rules: Any = None, *, safety_margin: int = SIEGE_ALARM_SAFETY_MARGIN
) -> int:
    """Return live max enemy siege-engine reach + safety margin (tiles).

    Vanilla 1.41: `max(85, 75, 85) + 6 = 91` tiles.
    Ascension 1.2.0: `max(68, 57, 68) + 6 = 74` tiles.
    """
    u_rng = (
        getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None)
        if rules is not None
        else None
    )
    if isinstance(u_rng, Mapping):
        treb = int(u_rng.get(facts.TREBUCHET, 85) or 85)
        cat = int(u_rng.get(facts.CATAPULT, 75) or 75)
        bal = int(u_rng.get(facts.BALLISTA, 85) or 85)
    else:
        treb, cat, bal = 85, 75, 85
    return max(treb, cat, bal) + max(0, int(safety_margin))


def arrival_time_risk_weight(dist_tiles: float, pace_ticks_per_tile: float) -> float:
    """Smooth C-infinity arrival-time home risk weight in `(0.0, 1.0]` from `ETA = dist * pace`.

    Replaces the 85-vs-86-tile binary cliff with continuous arrival-time decay: urgent at close
    range, smooth through medium range (`|w(85) - w(86)| < 0.01`), fading smoothly toward 0 at
    far range. Faster raiders (Knights / Horse Archers) carry strictly higher urgency than slow
    infantry at the same distance.
    """
    d = max(0.0, float(dist_tiles))
    pace = max(4.0, float(pace_ticks_per_tile))
    eta_ticks = d * pace
    return 1.0 / (1.0 + (eta_ticks / HOME_RISK_HALF_LIFE_TICKS) ** HOME_RISK_DECAY_EXP)


def _live_unit_combat_scalar(unit_type: int, table: Mapping[str, Any]) -> float:
    """Single-unit combat strength proxy derived from live `battle.table_for_rules(rules)`."""
    hp_tbl = table.get("health") or {}
    melee_tbl = table.get("melee") or {}
    shots_tbl = table.get("shots") or {}
    reach_tbl = table.get("reach") or {}
    hp = float(hp_tbl.get(unit_type, facts.HEALTH.get(unit_type, 10000)) or 10000)
    hp_term = (max(1000.0, hp) / 12000.0) ** 0.75
    m_row = melee_tbl.get(unit_type) or {}
    m_vals = [float(m_row[v]) for v in (22, 27, 70, 75) if v in m_row]
    melee_term = (sum(m_vals) / float(len(m_vals)) / 30.0) if m_vals else 0.45
    ranged_term = 0.0
    if unit_type in shots_tbl:
        s_row = shots_tbl[unit_type] or {}
        s_vals = [float(s_row[v]) for v in (22, 27, 70, 75) if v in s_row]
        shot_eff = (sum(s_vals) / float(len(s_vals))) if s_vals else 0.15
        rng = float(reach_tbl.get(unit_type, 40) or 40)
        ranged_term = shot_eff * 1.15 * (0.65 + 0.35 * min(1.5, rng / 50.0))
    atk_term = max(melee_term, ranged_term) + 0.20 * min(melee_term, ranged_term)
    val = 0.45 * hp_term + 0.55 * atk_term
    if unit_type in (facts.KNIGHT, facts.HORSE_ARCHER):
        val *= 1.08
    return max(0.15, val)


_COMBAT_SCALE_CACHE: dict[
    tuple[int, tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]],
    tuple[Any, float],
] = {}
_COMBAT_SCALE_CACHE_MAX = 4096


def _combat_matchup_scale(
    own_counts: Mapping[int, float],
    enemy_counts: Mapping[int, float],
    table: Mapping[str, Any],
) -> float:
    """Compute exact live combat scale factor `s*` where `s* * own_counts` ties `enemy_counts`.

    Uses live `battle.wins` over `table = battle.table_for_rules(rules)` so matchup asymmetries
    (e.g. 20 Archers vs 10 Knights) reflect true armor/arrow/melee physics while identical
    mirror matchups (`24 Sw vs 17 Sw`, `20 Sw vs 20 Sw`) yield exact `17/24` and `1.00`.
    """
    health_tbl = table.get("health") or {}
    own_valid = {
        int(k): float(v) for k, v in own_counts.items() if v > 1e-6 and int(k) in health_tbl
    }
    en_valid = {
        int(k): float(v) for k, v in enemy_counts.items() if v > 1e-6 and int(k) in health_tbl
    }
    if not own_valid or not en_valid:
        own_p = sum(
            float(v) * _live_unit_combat_scalar(int(k), table)
            for k, v in own_counts.items()
            if v > 1e-6
        )
        en_p = sum(
            float(v) * _live_unit_combat_scalar(int(k), table)
            for k, v in enemy_counts.items()
            if v > 1e-6
        )
        return en_p / max(1e-6, own_p)

    # Exact fast-path for pure homogeneous mirror matchups (identical unit type on both sides)
    if len(own_valid) == 1 and len(en_valid) == 1:
        ok = next(iter(own_valid))
        ek = next(iter(en_valid))
        if ok == ek:
            return en_valid[ek] / max(1e-6, own_valid[ok])

    tot_max = max(sum(own_valid.values()), sum(en_valid.values()))
    if tot_max < 25.0:
        # Normalize small / wounded fractional counts up to ~200 virtual units so
        # `max(1, round(...))` never collapses ratios (e.g. 0.0288 vs 0.0133 -> 1 vs 1!).
        scale_k = 200.0 / max(1e-9, tot_max)
    elif tot_max <= 90.0:
        scale_k = 4.0
    else:
        scale_k = 1.0
    own_int = {k: max(1, int(round(v * scale_k))) for k, v in own_valid.items()}
    en_int = {k: max(1, int(round(v * scale_k))) for k, v in en_valid.items()}

    own_sig = tuple(sorted(own_int.items()))
    en_sig = tuple(sorted(en_int.items()))
    ckey = (id(table), own_sig, en_sig)
    cached = _COMBAT_SCALE_CACHE.get(ckey)
    if cached is not None and cached[0] is table:
        return cached[1]

    def _scaled(mult: float) -> dict[int, int]:
        return {k: max(1, int(round(v * mult))) for k, v in own_int.items()}

    # Bracket [lo_win, hi_win] for smallest multiplier where own wins
    lo_w, hi_w = 0.02, 16.0
    for _ in range(11):
        mid = 0.5 * (lo_w + hi_w)
        if battle.wins(_scaled(mid), en_int, table):
            hi_w = mid
        else:
            lo_w = mid
    s_win = 0.5 * (lo_w + hi_w)

    # Bracket [lo_l, hi_l] for largest multiplier where enemy still wins (symmetrizes ties!)
    lo_l, hi_l = 0.02, min(16.0, hi_w * 1.15)
    for _ in range(10):
        mid = 0.5 * (lo_l + hi_l)
        if battle.wins(en_int, _scaled(mid), table):
            lo_l = mid
        else:
            hi_l = mid
    s_lose = 0.5 * (lo_l + hi_l)

    s_star = max(0.02, 0.5 * (s_win + s_lose)) if s_lose <= s_win + 0.05 else max(0.02, s_win)
    if len(_COMBAT_SCALE_CACHE) >= _COMBAT_SCALE_CACHE_MAX:
        _COMBAT_SCALE_CACHE.clear()
    _COMBAT_SCALE_CACHE[ckey] = (table, s_star)
    return s_star


def estimate_combat_win_prob(
    own_counts: Mapping[int, float],
    enemy_counts: Mapping[int, float],
    *,
    rules: Any = None,
    table: Mapping[str, Any] | None = None,
    fort_index: float = 0.0,
    own_siege_count: int = 0,
    home_risk_power: float = 0.0,
    enemy_has_live_lord: bool = True,
) -> float:
    """Unified live-stats combat + fortification win probability in `[0.04, 0.95]`.

    Uses `battle.table_for_rules(rules)` live DPS/armor/HP matchup simulation (`battle.wins`),
    defender fortification index (walls/towers/gatehouses, discounted when siege is present),
    keep-assault realism for pure-ranged squads lacking melee/siege, and smooth arrival-time
    third-party home-risk deduction.
    """
    live_tbl = table if table is not None else battle.table_for_rules(rules)
    own_tot = sum(max(0.0, float(v)) for v in own_counts.values())
    en_tot = sum(max(0.0, float(v)) for v in enemy_counts.values())

    own_power = sum(
        max(0.0, float(v)) * _live_unit_combat_scalar(int(k), live_tbl)
        for k, v in own_counts.items()
        if v > 1e-6
    )
    if home_risk_power > 0.0 and own_power > 0.0:
        offense_frac = max(0.0, 1.0 - 0.90 * float(home_risk_power) / max(1e-6, own_power))
    elif home_risk_power > 0.0:
        offense_frac = 0.0
    else:
        offense_frac = 1.0

    eff_fort = max(0.0, float(fort_index))
    siege_disc = 0.35 if own_siege_count >= 2 else (0.60 if own_siege_count == 1 else 1.0)
    fort_mult = 1.0 + siege_disc * min(1.35, max(0.0, eff_fort - 1.0) * 0.12)

    if own_tot <= 1e-6 and en_tot <= 1e-6:
        return 0.50
    if offense_frac <= 1e-6 or own_tot <= 1e-6:
        return max(0.04, 0.50 / (en_tot + 1.0))
    if en_tot <= 1e-6:
        eff_own_u = own_tot * offense_frac
        base_p = (eff_own_u + 0.5) / (eff_own_u + 1.0)
        # Only heavy unbreached fortifications dampen an assault on an empty castle
        if eff_fort >= 4.0 and own_siege_count == 0:
            s_empty = ((1.0 - base_p) / max(1e-6, base_p)) * fort_mult
            return max(0.05, min(0.95, 1.0 / (1.0 + s_empty)))
        return max(0.55, min(0.95, base_p))

    s_star = _combat_matchup_scale(own_counts, enemy_counts, live_tbl)

    # `battle.wins` simulates melee/archer duels only and treats siege artillery (Catapult,
    # Trebuchet, Mangonel, Ballista, Fire Ballista) as 0-damage dummies. Fold artillery power
    # smoothly into `s_star` so escorted siege batteries count toward battlefield strength!
    siege_art_types = (
        facts.CATAPULT,
        facts.TREBUCHET,
        facts.MANGONEL,
        facts.BALLISTA,
        facts.FIRE_BALLISTA,
    )
    own_art = sum(float(own_counts.get(k, 0.0)) for k in siege_art_types)
    en_art = sum(float(enemy_counts.get(k, 0.0)) for k in siege_art_types)
    if own_art > 1e-6 or en_art > 1e-6:
        own_non_art = max(0.0, own_tot - own_art)
        en_non_art = max(0.0, en_tot - en_art)
        scale_eps = max(1e-6, 0.1 * max(own_tot, en_tot))
        art_mult = (en_non_art + 1.35 * en_art + scale_eps) / (
            own_non_art + 1.35 * own_art + scale_eps
        )
        base_ratio = (en_non_art + scale_eps) / (own_non_art + scale_eps)
        if base_ratio > 1e-6:
            s_star *= max(0.35, min(2.8, art_mult / base_ratio))

    # Pure-ranged forces without melee or siege face keep height (/3 arrow dmg) + 150k HP Lord
    own_melee_cnt = sum(
        float(v) for k, v in own_counts.items() if int(k) in MELEE_BREACH_TYPES and v > 1e-6
    )
    if own_melee_cnt <= 1e-6 and own_siege_count <= 0 and en_tot >= 4.0 and enemy_has_live_lord:
        fort_mult *= 2.65

    s_eff = (s_star / max(1e-6, offense_frac)) * fort_mult
    p = 1.0 / (1.0 + s_eff)

    # Smooth Bayesian shrinkage toward 0.50 ONLY for tiny / heavily-wounded skirmishes (< 12
    # total unit-equivalents) so 4-vs-2 early clashes aren't overconfident; vanishes to 0.0 >= 12.
    tot_units = own_tot + en_tot
    if tot_units < 12.0:
        shrink = ((12.0 - tot_units) / 12.0) * 0.35
        p = (1.0 - shrink) * p + shrink * 0.50

    return max(0.04, min(0.95, p))


@dataclass(frozen=True)
class DecisionContext:
    """Supplemental own-seat / map-geometry / public-signal observations for one step.

    Structurally excludes hidden foreign state (raw win probabilities, foreign gold,
    or unfiltered ally treasury) so `DecisionContext` can NEVER bypass the L0 `SeatView`
    fairness gate. Every heuristic/default field here carries `ESTIMATE` provenance.
    """

    stockpile_move_gain_gold: float = 0.0
    crossbow_net_margin: float = 32.0
    bow_net_margin: float = 18.0
    candidate_eco_payback_months: float = 12.0
    monthly_wood_burn: float = 30.0
    castle_perimeter_tiles: int = 180
    current_castle_phase: str = "PROTECT_VITALS"
    granary_exposed: bool = False
    moat_base_roi: float = 0.55
    tower_base_value: float = 0.55
    wall_base_value: float = 0.55
    open_front_targets: int = 2
    lord_max_hp: int = 150000
    ally_tribute_requested: bool = False
    ally_under_attack: bool = False
    critical_job_vacancies: int = 0
    promised_recruits: int = 0
    min_ready_wave_units: int = 1
    home_crisis_override: bool = False
    telemetry_enabled: bool = True
    balance_auto_probe: bool = True
    context_provenance: str = "ESTIMATE"
    instance_id: int | None = None
    session_id: str | None = None
    fallback_preference: str | None = None
    unit_gold_costs: Mapping[int, int] | None = None
    rules: Any = None
    target_slot: int | None = None
    campaign_active: bool = False
    lord_finish_active: bool = False
    enemy_lord_hp_ratio: float | None = None
    assault_units_count: int = 0
    enemy_fortification_scores: Mapping[int, float] | None = None
    exposed_worker_count: int | None = None
    exposed_worker_value: float | None = None

    def __post_init__(self) -> None:
        if self.context_provenance not in ("ESTIMATE", "UNKNOWN"):
            raise ValueError(
                "DecisionContext holds supplemental estimates and must carry 'ESTIMATE' or 'UNKNOWN' provenance"
            )
        if (
            self.fallback_preference is not None
            and self.fallback_preference not in FALLBACK_DIRECTIVES
        ):
            raise ValueError(
                f"Unknown fallback_preference={self.fallback_preference!r}; "
                f"expected one of {tuple(FALLBACK_DIRECTIVES.keys())}"
            )

    @classmethod
    def from_engine_config(
        cls,
        engine_config: EngineBridgeConfig | None,
        **overrides: Any,
    ) -> DecisionContext:
        kwargs: dict[str, Any] = {}
        if engine_config is not None and engine_config.enabled:
            kwargs["telemetry_enabled"] = engine_config.telemetry_enabled
            kwargs["balance_auto_probe"] = engine_config.balance_auto_probe
        kwargs.update(overrides)
        return cls(**kwargs)


@dataclass(frozen=True, slots=True)
class GateTrace:
    """Structured audit entry for a single decision gate."""

    gate_name: str
    passed: bool
    reason: str
    provenance_kind: str
    inputs: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))


@dataclass(frozen=True, slots=True)
class ScoredIntent:
    """Top chosen action and score in one decision domain."""

    domain: str
    action: str
    score: float
    params: Mapping[str, Any]
    gates: tuple[GateTrace, ...]


@dataclass(frozen=True, slots=True)
class DecisionBundle:
    """Complete auditable output of one Mind evaluation step."""

    tick: int
    me: int
    load_epoch: int
    active_strategy: str
    active_ace: str
    switched_ace: bool
    wits_tier: str
    fairness_profile: str
    effective_cadence_ticks: int
    portfolio_intent: ScoredIntent
    economy_intent: ScoredIntent
    military_intent: ScoredIntent
    castle_intent: ScoredIntent
    team_intent: ScoredIntent
    audit_trace: tuple[GateTrace, ...]
    instance_id: int | None = None
    session_id: str | None = None

    @property
    def seat_slot(self) -> int:
        """Authoritative seat slot on which this DecisionBundle was evaluated."""
        return self.me

    def validate_for_commit(
        self,
        snapshot: Any,
        ledger: Any | None = None,
        *,
        max_age_ticks: int = 50,
        valid_horizon_ticks: int | None = None,
        expected_seat: int | None = None,
        expected_load_epoch: int | None = None,
        expected_instance_id: int | None = None,
        expected_session_id: str | None = None,
    ) -> tuple[bool, tuple[str, ...]]:
        """Validate authoritative `(seat_slot, load_epoch, tick, instance_id, session_id)` identity."""
        reasons: list[str] = []
        snap_session = getattr(snapshot, "session", None)
        snap_tick_raw = getattr(snapshot, "tick", None)
        if snap_session is None:
            reasons.append("snapshot missing authoritative session")
        if snap_tick_raw is None or isinstance(snap_tick_raw, bool):
            reasons.append("snapshot missing authoritative tick")

        ledger_session = getattr(ledger, "session", None) if ledger is not None else None
        if ledger is not None and ledger_session is None:
            reasons.append("ledger missing authoritative session")
        if (
            snap_session is not None
            and ledger_session is not None
            and snap_session != ledger_session
        ):
            reasons.append(f"snapshot session {snap_session} != ledger session {ledger_session}")

        if snap_session is not None:
            snap_seat = int(snap_session.player)
            snap_epoch = str(snap_session.epoch)
            snap_instance = int(snap_session.instance)
            if self.seat_slot != snap_seat:
                reasons.append(f"seat mismatch: bundle.seat_slot={self.seat_slot} != {snap_seat}")
            if str(self.load_epoch) != snap_epoch:
                reasons.append(
                    f"epoch mismatch: bundle.load_epoch={self.load_epoch} != {snap_epoch}"
                )
            if self.instance_id is not None and self.instance_id != snap_instance:
                reasons.append(
                    f"instance mismatch: bundle.instance_id={self.instance_id} != {snap_instance}"
                )
            if expected_instance_id is not None and snap_instance != int(expected_instance_id):
                reasons.append(
                    f"expected instance mismatch: snapshot.instance={snap_instance} != {expected_instance_id}"
                )

        if ledger_session is not None:
            ledger_seat = int(ledger_session.player)
            ledger_epoch = str(ledger_session.epoch)
            ledger_instance = int(ledger_session.instance)
            if self.seat_slot != ledger_seat:
                reasons.append(
                    f"ledger seat mismatch: bundle.seat_slot={self.seat_slot} != {ledger_seat}"
                )
            if str(self.load_epoch) != ledger_epoch:
                reasons.append(
                    f"ledger epoch mismatch: bundle.load_epoch={self.load_epoch} != {ledger_epoch}"
                )
            if self.instance_id is not None and self.instance_id != ledger_instance:
                reasons.append(
                    f"ledger instance mismatch: bundle.instance_id={self.instance_id} != {ledger_instance}"
                )

        if expected_seat is not None and self.seat_slot != int(expected_seat):
            reasons.append(
                f"expected seat mismatch: bundle.seat_slot={self.seat_slot} != {expected_seat}"
            )
        if expected_load_epoch is not None and self.load_epoch != int(expected_load_epoch):
            reasons.append(
                f"expected epoch mismatch: bundle.load_epoch={self.load_epoch} != {expected_load_epoch}"
            )
        if (
            expected_instance_id is not None
            and self.instance_id is not None
            and self.instance_id != int(expected_instance_id)
        ):
            reasons.append(
                f"expected instance mismatch: bundle.instance_id={self.instance_id} != {expected_instance_id}"
            )
        if expected_session_id is not None and self.session_id != expected_session_id:
            reasons.append(
                f"session_id mismatch: bundle.session_id={self.session_id!r} != {expected_session_id!r}"
            )
        snap_session_id = getattr(snapshot, "session_id", None)
        if (
            self.session_id is not None
            and snap_session_id is not None
            and self.session_id != snap_session_id
        ):
            reasons.append(
                f"snapshot session_id mismatch: bundle.session_id={self.session_id!r} != {snap_session_id!r}"
            )

        if snap_tick_raw is not None and not isinstance(snap_tick_raw, bool):
            current_tick = int(snap_tick_raw)
            eff_max_age = max(0, int(max_age_ticks))
            if valid_horizon_ticks is not None:
                horizon_cap = max(1, int(valid_horizon_ticks))
                valid_until = max(0, int(self.tick) + horizon_cap)
                if valid_until < current_tick:
                    reasons.append(
                        f"expired intent horizon: valid_until={valid_until} < current_tick={current_tick} "
                        f"(bundle.tick={self.tick}, valid_horizon_ticks={valid_horizon_ticks})"
                    )
                eff_max_age = min(eff_max_age, horizon_cap)
            if self.tick > current_tick:
                reasons.append(
                    f"future bundle tick: bundle.tick={self.tick} > current_tick={current_tick}"
                )
            elif (current_tick - self.tick) > eff_max_age:
                reasons.append(
                    f"stale bundle tick: age={current_tick - self.tick} > max_age_ticks={eff_max_age} "
                    f"(bundle.tick={self.tick}, current_tick={current_tick})"
                )

        return (len(reasons) == 0, tuple(reasons))

    def hand_directives(self) -> Mapping[str, Any]:
        """Extract the crisp Hand-consumed Mind directive contract for `ai/run.py` / `Council`.

        Contains ONLY fields declared in `HAND_CONSUMED_FIELDS` plus domain actions and
        explicit `tax_mode` / `fear_target` contracts, cleanly separated from telemetry.
        """
        port_p = self.portfolio_intent.params
        eco_p = self.economy_intent.params
        mil_p = self.military_intent.params
        cas_p = self.castle_intent.params
        team_p = self.team_intent.params
        tax_mode = str(eco_p.get("tax_mode", "hold_tax_steady"))
        fear_target = max(
            FEAR_TARGET_RANGE[0],
            min(FEAR_TARGET_RANGE[1], int(eco_p.get("fear_target", 0) or 0)),
        )
        return MappingProxyType(
            {
                "active_strategy": self.active_strategy,
                "active_ace": self.active_ace,
                "home_crisis_preempted": bool(port_p.get("home_crisis_preempted", False)),
                "economy_action": self.economy_intent.action,
                "tax_mode": tax_mode,
                "tax_harvest_allowed": tax_mode == "raise_tax_harvest",
                "tax_contract": TAX_MODE_CONTRACTS.get(
                    tax_mode, TAX_MODE_CONTRACTS["hold_tax_steady"]
                ),
                "fear_target": fear_target,
                "supply_mode": eco_p.get("supply_mode", "mercenary_gold"),
                "retool_crossbows": bool(eco_p.get("retool_crossbows", False)),
                "payback_approved": bool(eco_p.get("payback_approved", False)),
                "effective_payback_months": float(eco_p.get("effective_payback_months", 12.0)),
                "wood_reserve_met": bool(eco_p.get("wood_reserve_met", True)),
                "food_reserve_met": bool(eco_p.get("food_reserve_met", True)),
                "military_action": self.military_intent.action,
                "primary_role": mil_p.get("primary_role", "heavy_melee"),
                "squad_fronts": int(mil_p.get("squad_fronts", 1) or 1),
                "commit_attack": bool(mil_p.get("commit_attack", False)),
                "allow_raid": bool(mil_p.get("allow_raid", False)),
                "target_slot": mil_p.get("target_slot"),
                "assault_active": bool(mil_p.get("assault_active", False)),
                "lord_finish_active": bool(mil_p.get("lord_finish_active", False)),
                "recall_mode": str(mil_p.get("recall_mode", "none")),
                "recall_units_needed": int(mil_p.get("recall_units_needed", 0) or 0),
                "home_collapse": bool(mil_p.get("home_collapse", False)),
                "defence_chest_met": bool(mil_p.get("defence_chest_met", True)),
                "required_chest": float(mil_p.get("required_chest", 0.0)),
                "uncovered_threat_gold": float(mil_p.get("uncovered_threat_gold", 0.0)),
                "deployment_ready": bool(mil_p.get("deployment_ready", False)),
                "recruit_reserve_met": bool(mil_p.get("recruit_reserve_met", False)),
                "effective_recruit_floor": int(mil_p.get("effective_recruit_floor", 0) or 0),
                "lord_order": str(mil_p.get("lord_order", "lord_hold_keep")),
                "home_crisis_active": bool(mil_p.get("home_crisis_active", False)),
                "siege_camp_detected": bool(mil_p.get("siege_camp_detected", False)),
                "siege_camp_threat": float(mil_p.get("siege_camp_threat", 0.0)),
                "siege_camp_alarm_radius": int(mil_p.get("siege_camp_alarm_radius", 91) or 91),
                "castle_action": self.castle_intent.action,
                "target_phase": cas_p.get("target_phase", "PROTECT_VITALS"),
                "normalized_castle_phase": cas_p.get("normalized_castle_phase", "PROTECT_VITALS"),
                "phase_advance_wanted": bool(cas_p.get("phase_advance_wanted", False)),
                "enclose_allowed": bool(cas_p.get("enclose_allowed", False)),
                "team_action": self.team_intent.action,
                "tribute_gold": int(team_p.get("tribute_gold", 0) or 0),
                "joint_target": team_p.get("joint_target"),
            }
        )

    def signature(self) -> dict[str, Any]:
        """Canonical deterministic decision summary across all 5 domains."""
        return {
            "active_strategy": self.active_strategy,
            "active_ace": self.active_ace,
            "switched_ace": self.switched_ace,
            "wits_tier": self.wits_tier,
            "fairness_profile": self.fairness_profile,
            "effective_cadence_ticks": self.effective_cadence_ticks,
            "portfolio": {
                "action": self.portfolio_intent.action,
                "params": dict(self.portfolio_intent.params),
            },
            "economy": {
                "action": self.economy_intent.action,
                "params": dict(self.economy_intent.params),
            },
            "military": {
                "action": self.military_intent.action,
                "params": dict(self.military_intent.params),
            },
            "castle": {
                "action": self.castle_intent.action,
                "params": dict(self.castle_intent.params),
            },
            "team": {
                "action": self.team_intent.action,
                "params": dict(self.team_intent.params),
            },
        }

    def decision_actions_signature(self) -> dict[str, Any]:
        """Behavioral decision signature excluding echoed static config metadata.

        Omits direct echoes of `fairness_profile`, `wits_tier`, `effective_cadence_ticks`,
        `primary_strategy`, and `target_phase` so knob-sensitivity tests verify that every
        parameter alters ACTUAL chosen decisions rather than echoed metadata.
        """
        return {
            "active_strategy": self.active_strategy,
            "active_ace": self.active_ace,
            "switched_ace": self.switched_ace,
            "portfolio_action": self.portfolio_intent.action,
            "economy": {
                "action": self.economy_intent.action,
                "tax_mode": self.economy_intent.params["tax_mode"],
                "fear_target": self.economy_intent.params["fear_target"],
                "supply_mode": self.economy_intent.params["supply_mode"],
                "retool_crossbows": self.economy_intent.params["retool_crossbows"],
                "relocate_stockpile": self.economy_intent.params["relocate_stockpile"],
                "payback_approved": self.economy_intent.params["payback_approved"],
                "wood_reserve_met": self.economy_intent.params["wood_reserve_met"],
                "food_reserve_met": self.economy_intent.params["food_reserve_met"],
            },
            "military": {
                "action": self.military_intent.action,
                "primary_role": self.military_intent.params["primary_role"],
                "squad_fronts": self.military_intent.params["squad_fronts"],
                "commit_attack": self.military_intent.params["commit_attack"],
                "defence_chest_met": self.military_intent.params["defence_chest_met"],
                "raid_peasants_ready": self.military_intent.params["raid_peasants_ready"],
                "lord_order": self.military_intent.params["lord_order"],
            },
            "castle": {
                "action": self.castle_intent.action,
                "phase_advance_wanted": self.castle_intent.params["phase_advance_wanted"],
                "enclose_allowed": self.castle_intent.params["enclose_allowed"],
            },
            "team": {
                "action": self.team_intent.action,
                "tribute_gold": self.team_intent.params.get("tribute_gold", 0),
                "joint_target": self.team_intent.params.get("joint_target"),
            },
        }

    def to_domain_intents(
        self,
        snapshot: Any,
        *,
        valid_horizon_ticks: int = 50,
        max_age_ticks: int | None = None,
    ) -> tuple[Any, ...]:
        """Translate scored domain decisions into canonical `selfaware.domain.models.Intent` objects."""
        from selfaware.domain.models import Command, Intent, Resources

        horizon_cap = max(1, int(valid_horizon_ticks))
        eff_max_age = (
            horizon_cap if max_age_ticks is None else min(horizon_cap, max(0, int(max_age_ticks)))
        )
        ok, reasons = self.validate_for_commit(
            snapshot,
            max_age_ticks=eff_max_age,
            valid_horizon_ticks=horizon_cap,
        )
        if not ok:
            raise ValueError(
                "Cannot convert mismatched/stale DecisionBundle to domain intents: "
                + "; ".join(reasons)
            )

        def _sanitize_arg(value: Any) -> Any:
            if value is None or isinstance(value, (str, int, bool)):
                return value
            if isinstance(value, float):
                return int(round(value * 1000))
            if isinstance(value, Mapping):
                return {str(k): _sanitize_arg(v) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                return [_sanitize_arg(v) for v in value]
            return str(value)

        scored = (
            self.portfolio_intent,
            self.economy_intent,
            self.military_intent,
            self.castle_intent,
            self.team_intent,
        )
        intents = []
        valid_until = max(0, int(self.tick) + max(1, int(valid_horizon_ticks)))
        for idx, item in enumerate(scored):
            cmd = Command(
                name=f"{item.domain}.{item.action}",
                arguments=_sanitize_arg(item.params),
            )
            cost_map: dict[str, int] = {}
            tribute_gold = item.params.get("tribute_gold")
            if isinstance(tribute_gold, int) and tribute_gold > 0:
                cost_map["gold"] = tribute_gold
            intents.append(
                Intent(
                    intent_id=f"{snapshot.snapshot_id}:{item.domain}:{idx}",
                    engine=f"mind.{item.domain}",
                    command=cmd,
                    snapshot_id=snapshot.snapshot_id,
                    valid_until_tick=valid_until,
                    priority=max(0, int(round(item.score * 100))),
                    cost=Resources(cost_map),
                    reason=f"{self.active_strategy}/{self.active_ace}",
                )
            )
        return tuple(intents)


def _concept_threat_cost_gold(deps: Mapping[str, Any], _t: int) -> float:
    return int(deps["home_threat_count"].value or 0) * 65.0


def _concept_net_pressure_score(deps: Mapping[str, Any], _t: int) -> float:
    posture = deps["enemy_posture_summary"].value or {}
    return (
        min(1.0, (deps["home_threat_count"].value or 0) / 10.0) * 0.6
        + float(posture.get("rush", 0.2)) * 0.25
        + float(posture.get("raid", 0.2)) * 0.15
    )


def _concept_eco_slack_score(deps: Mapping[str, Any], _t: int) -> float:
    return (
        max(
            0.0,
            float(deps["own_gold"].value or 0) - float(deps["threat_cost_gold"].value or 0),
        )
        / 600.0
        + min(1.0, float(deps["own_wood"].value or 0) / 80.0) * 0.3
        + min(1.0, float(deps["own_food"].value or 0) / 60.0) * 0.3
    )


class MindState:
    """Per-seat stateful memory holding ConceptStore, Beliefs, and active portfolio ace."""

    def __init__(self, seat: int, pack: AIPackV2, *, load_epoch: int = 0) -> None:
        self.seat = int(seat)
        self.load_epoch = int(load_epoch)
        self.active_strategy: str = pack.portfolio.primary_strategy
        self.active_ace: str = pack.portfolio.aces[0].id
        self.last_switch_tick: int = 0
        self.last_target_slot: int | None = None
        self.prev_ally_positions: dict[int, tuple[int, int]] = {}
        self.store = ConceptStore(seat=self.seat, load_epoch=self.load_epoch)
        self.beliefs = SeatBeliefTracker(observer=self.seat, load_epoch=self.load_epoch)
        self._register_concepts()

    def _register_concepts(self) -> None:
        store = self.store
        store.register_input("own_gold", kind="PROVEN")
        store.register_input("own_wood", kind="PROVEN")
        store.register_input("own_food", kind="PROVEN")
        store.register_input("own_popularity", kind="PROVEN")
        store.register_input("own_idle_peasants", kind="PROVEN")
        store.register_input("home_threat_count", kind="PROVEN")
        store.register_input("enemy_posture_summary", kind="ESTIMATE")
        store.register_input("enemy_role_summary", kind="ESTIMATE")
        store.register_input("f8_intel_available", kind="PROVEN")
        store.register_input("f10_rng_available", kind="PROVEN")

        store.register_concept(
            "threat_cost_gold",
            ("home_threat_count",),
            _concept_threat_cost_gold,
            kind="PROVEN",
        )
        store.register_concept(
            "net_pressure_score",
            ("home_threat_count", "enemy_posture_summary"),
            _concept_net_pressure_score,
            kind="ESTIMATE",
        )
        store.register_concept(
            "eco_slack_score",
            ("own_gold", "own_wood", "own_food", "threat_cost_gold"),
            _concept_eco_slack_score,
            kind="PROVEN",
        )

    def reset_for_epoch(self, load_epoch: int, pack: AIPackV2, *, tick: int = 0) -> None:
        self.load_epoch = int(load_epoch)
        self.active_strategy = pack.portfolio.primary_strategy
        self.active_ace = pack.portfolio.aces[0].id
        self.last_switch_tick = int(tick)
        self.last_target_slot = None
        self.prev_ally_positions.clear()
        self.store.begin_epoch(self.load_epoch, tick=tick)
        self.beliefs.reset(self.load_epoch)


class MindEngine:
    """Stateless evaluator pairing `AIPackV2` + `SeatView` + `MindState` -> `DecisionBundle`."""

    def __init__(
        self,
        pack: AIPackV2,
        *,
        engine_config: EngineBridgeConfig | str | os.PathLike[str] | None = None,
        operation_policy: Mapping[str, Any] | None = None,
        fallback_preference: str | None = None,
    ) -> None:
        self.pack = pack
        self.operation_policy: Mapping[str, Any] | None = operation_policy
        resolved_fallback = fallback_preference
        if resolved_fallback is None and operation_policy is not None:
            raw_fb = operation_policy.get("fallback")
            if raw_fb is not None:
                resolved_fallback = str(raw_fb)
        if resolved_fallback is not None and resolved_fallback not in FALLBACK_DIRECTIVES:
            raise ValueError(
                f"Unknown fallback_preference={resolved_fallback!r}; "
                f"expected one of {tuple(FALLBACK_DIRECTIVES.keys())}"
            )
        self.fallback_preference: str | None = resolved_fallback

        cfg = (
            load_engine_config(engine_config)
            if isinstance(engine_config, (str, os.PathLike))
            else engine_config
        )
        self.engine_config: EngineBridgeConfig | None = cfg
        if cfg is not None and cfg.enabled:
            self.fairness = cfg.resolve_fairness_profile(pack.fairness_profile)
            self.wits = cfg.resolve_wits_profile(pack.difficulty)
            self.telemetry_enabled = cfg.telemetry_enabled
            self.decision_trace = cfg.decision_trace
            self.balance_auto_probe = cfg.balance_auto_probe
        else:
            self.fairness = get_fairness_profile(pack.fairness_profile)
            self.wits = get_wits_profile(pack.difficulty)
            self.telemetry_enabled = True
            self.decision_trace = False
            self.balance_auto_probe = True

    def new_state(self, seat: int, *, load_epoch: int = 0) -> MindState:
        return MindState(seat=seat, pack=self.pack, load_epoch=load_epoch)

    def commit_to_ledger(
        self,
        bundle: DecisionBundle,
        snapshot: Any,
        ledger: Any,
        *,
        valid_horizon_ticks: int = 50,
        max_age_ticks: int | None = None,
        expected_seat: int | None = None,
        expected_load_epoch: int | None = None,
        expected_instance_id: int | None = None,
        expected_session_id: str | None = None,
        strict: bool = False,
    ) -> tuple[Any, ...]:
        """Register affordable intents from `bundle` into an existing `ActionLedger`.

        Fail-closed validates `(seat_slot, load_epoch, tick, instance_id, session_id)`
        against `snapshot` and `ledger` BEFORE registering any intent. Any mismatch or
        expired/future tick registers ZERO intents into `ledger` (returning `()`, or
        raising `ValueError` when `strict=True`). Also respects `ledger.reserved`
        resources so already-committed gold/wood cannot be double-spent across domains.
        """
        horizon_cap = max(1, int(valid_horizon_ticks))
        eff_max_age = (
            horizon_cap if max_age_ticks is None else min(horizon_cap, max(0, int(max_age_ticks)))
        )
        ok, reasons = bundle.validate_for_commit(
            snapshot,
            ledger,
            max_age_ticks=eff_max_age,
            valid_horizon_ticks=horizon_cap,
            expected_seat=expected_seat,
            expected_load_epoch=expected_load_epoch,
            expected_instance_id=expected_instance_id,
            expected_session_id=expected_session_id,
        )
        if not ok:
            if strict:
                raise ValueError(
                    "Rejected stale/mismatched DecisionBundle in commit_to_ledger: "
                    + "; ".join(reasons)
                )
            return ()

        intents = bundle.to_domain_intents(
            snapshot,
            valid_horizon_ticks=valid_horizon_ticks,
            max_age_ticks=eff_max_age,
        )
        registered = []
        for intent in intents:
            available = snapshot.resources.available_after(ledger.reserved)
            if not available.covers(intent.cost):
                continue
            ledger.register(snapshot, intent)
            registered.append(intent)
        return tuple(registered)

    def evaluate(
        self,
        seat_view: SeatView,
        state: MindState | None = None,
        *,
        context: DecisionContext | None = None,
    ) -> DecisionBundle:
        if not isinstance(seat_view, SeatView):
            raise TypeError("MindEngine.evaluate requires an immutable L0 SeatView")
        ctx = (
            context
            if context is not None
            else DecisionContext.from_engine_config(self.engine_config)
        )
        st = (
            state
            if state is not None
            else self.new_state(seat_view.me, load_epoch=seat_view.load_epoch)
        )
        if seat_view.load_epoch != st.load_epoch:
            st.reset_for_epoch(seat_view.load_epoch, self.pack, tick=seat_view.tick)

        tick = seat_view.tick
        eco = seat_view.own_economy
        # Enforce effective fairness profile (strictest of pack and SeatView)
        eff_f8 = self.fairness.allow_computer_ai_rules and bool(seat_view.computer_ai_intel)
        eff_f10 = self.fairness.allow_rng_pointer_read and (seat_view.rng_pointer is not None)
        eff_cadence = max(self.fairness.decision_interval_ticks, self.wits.decision_cadence_ticks)

        # Update Bayesian opponent beliefs from L0 SeatView
        enemy_snaps = st.beliefs.observe(seat_view)
        agg_posture = {p: 0.0 for p in ("rush", "raid", "eco_boom", "turtle", "siege_mass")}
        agg_roles = {r: 0.0 for r in ROLE_NAMES}
        avg_belief_coverage = 0.0
        if enemy_snaps:
            for snap in enemy_snaps.values():
                avg_belief_coverage += snap.eco_estimate.coverage / len(enemy_snaps)
                for p, val in snap.posture_probs.items():
                    agg_posture[p] += val / len(enemy_snaps)
                for r, val in snap.role_comp.items():
                    agg_roles[r] += val / len(enemy_snaps)
        else:
            for p in agg_posture:
                agg_posture[p] = 1.0 / len(agg_posture)
            for r in agg_roles:
                agg_roles[r] = 1.0 / len(agg_roles)

        # Single-pass unit statistics over `own_units` and `visible_foreign_units`
        # (replaces 6 redundant loops and 4 `visible_enemy_units()` tuple allocations).
        home = seat_view.home
        home_x = home[0] if home is not None else 0
        home_y = home[1] if home is not None else 0
        threat_rad = facts.THREAT_RADIUS
        lord_home_rad = facts.LORD_AT_HOME
        combat_types = COMBAT_UNIT_TYPES
        lord_type = facts.LORD
        fighting_states = FIGHTING_STATES
        power_fn = _unit_combat_power
        live_tbl = battle.table_for_rules(ctx.rules)
        pace_tbl = live_tbl.get("pace") or {}
        siege_alarm_rad = live_siege_alarm_radius(ctx.rules)
        u_range_map = (
            getattr(ctx.rules, "unit_range", None)
            if ctx.rules is not None and isinstance(getattr(ctx.rules, "unit_range", None), Mapping)
            else {}
        )

        home_threats = 0
        imminent_keep_threats = 0
        enemy_home_threat_hp = 0
        own_home_defense_hp = 0
        home_defenders = 0
        hostile_threat_power = 0.0
        home_defense_power = 0.0
        standing_home_defense_gold = 0.0
        active_fighting = False
        own_combat_hp = 0
        ready_combat_units = 0
        enemy_combat_hp = 0
        own_combat_counts: dict[int, float] = {}
        own_siege_count = 0
        own_fast_raiders = 0
        own_stealth_raiders = 0
        outer_rad = threat_rad * 2
        unit_costs = ctx.unit_gold_costs
        enemy_slots = seat_view.enemies
        enemy_targets_pos: list[tuple[int, tuple[int, int], tuple[int, int] | None]] = []
        for eslot, eseat in enemy_slots.items():
            anchor = eseat.keep or eseat.lord_tile
            if anchor is not None:
                enemy_targets_pos.append((eslot, anchor, eseat.lord_tile))
        engaged_by_enemy: dict[int, int] = {}
        engaged_at_enemy_units = 0

        for own_u in seat_view.own_units:
            hp = own_u.health
            if hp <= 0:
                continue
            ut = own_u.unit_type
            is_combat = ut in combat_types
            if is_combat:
                ready_combat_units += 1
                own_combat_hp += hp
                u_pow = power_fn(ut, hp)
                own_combat_counts[ut] = own_combat_counts.get(ut, 0.0) + u_pow
                if ut in SIEGE_CAMP_ENGINE_TYPES:
                    own_siege_count += 1
                if ut in FAST_RAIDER_TYPES:
                    own_fast_raiders += 1
                if ut in STEALTH_OR_DISPOSABLE_RAIDER_TYPES:
                    own_stealth_raiders += 1
                u_val = _unit_defense_gold_value(ut, hp, unit_costs)
                if home is not None:
                    dx = own_u.x - home_x
                    if dx < 0:
                        dx = -dx
                    dy = own_u.y - home_y
                    if dy < 0:
                        dy = -dy
                    dist_home = dx if dx >= dy else dy
                    if dist_home <= threat_rad:
                        home_defenders += 1
                        own_home_defense_hp += hp
                        home_defense_power += u_pow
                        standing_home_defense_gold += u_val
                    elif dist_home <= outer_rad:
                        standing_home_defense_gold += 0.25 * u_val
                else:
                    standing_home_defense_gold += u_val
                # Check if own combat unit is actively engaged near an enemy keep / lord
                if enemy_targets_pos:
                    ux, uy = own_u.x, own_u.y
                    for eslot, e_keep_pt, e_lord_pt in enemy_targets_pos:
                        d_k = max(abs(ux - e_keep_pt[0]), abs(uy - e_keep_pt[1]))
                        d_l = (
                            max(abs(ux - e_lord_pt[0]), abs(uy - e_lord_pt[1]))
                            if e_lord_pt is not None
                            else d_k
                        )
                        if d_k <= threat_rad or d_l <= threat_rad:
                            engaged_at_enemy_units += 1
                            engaged_by_enemy[eslot] = engaged_by_enemy.get(eslot, 0) + 1
                            break
            if not active_fighting and (is_combat or ut == lord_type):
                if own_u.fights is not None or own_u.state in fighting_states:
                    active_fighting = True

        ally_slots = seat_view.allies
        has_allies = bool(ally_slots)
        enemy_units_list: list[Any] = []
        ally_units_list: list[Any] = []
        ally_combat_units: list[Any] = []
        enemy_hp_by_slot: dict[int, int] = {}
        enemy_counts_by_slot: dict[int, dict[int, float]] = {}
        enemy_unit_positions_by_slot: dict[int, list[tuple[int, int, int, int]]] = {}
        enemy_workers_by_slot: dict[int, list[tuple[int, int, int]]] = {}
        for fu in seat_view.visible_foreign_units:
            owner = fu.owner
            if owner in enemy_slots:
                if has_allies:
                    enemy_units_list.append(fu)
                hp = fu.health
                if hp <= 0:
                    continue
                ut = fu.unit_type
                if ut in WORKER_UNIT_TYPES:
                    enemy_workers_by_slot.setdefault(owner, []).append((fu.x, fu.y, ut))
                is_combat = ut in combat_types
                if is_combat:
                    enemy_combat_hp += hp
                    enemy_hp_by_slot[owner] = enemy_hp_by_slot.get(owner, 0) + hp
                    slot_cnts = enemy_counts_by_slot.setdefault(owner, {})
                    u_pow = power_fn(ut, hp)
                    slot_cnts[ut] = slot_cnts.get(ut, 0.0) + u_pow
                    enemy_unit_positions_by_slot.setdefault(owner, []).append((fu.x, fu.y, hp, ut))
                    if home is not None:
                        dx = fu.x - home_x
                        if dx < 0:
                            dx = -dx
                        dy = fu.y - home_y
                        if dy < 0:
                            dy = -dy
                        dist_home = dx if dx >= dy else dy
                        if dist_home <= threat_rad:
                            home_threats += 1
                            enemy_home_threat_hp += hp
                            hostile_threat_power += u_pow
                            if dist_home <= lord_home_rad:
                                imminent_keep_threats += 1
                if not active_fighting and fu.is_fighting and (is_combat or ut == lord_type):
                    active_fighting = True
            elif has_allies and owner in ally_slots:
                ally_units_list.append(fu)
                if fu.health > 0 and fu.unit_type in combat_types:
                    ally_combat_units.append(fu)

        # Live-range Siege-Camp Alarm (Opus Wave 14 #3):
        # Detect enemy siege engines staging within live `siege_alarm_rad` (~91t Vanilla /
        # ~74t Ascension) + nearby escorts within `SIEGE_CAMP_ESCORT_RADIUS` (18 tiles).
        siege_camp_pts: list[tuple[int, int, int, int]] = []  # (owner, x, y, d_home)
        if home is not None:
            for eslot, u_list in enemy_unit_positions_by_slot.items():
                e_seat = enemy_slots.get(eslot)
                e_keep = (e_seat.keep or e_seat.lord_tile) if e_seat is not None else None
                for ux, uy, _uhp, ut in u_list:
                    if ut not in SIEGE_CAMP_ENGINE_TYPES:
                        continue
                    d_home = _chebyshev((ux, uy), home)
                    if d_home > siege_alarm_rad:
                        continue
                    d_own = _chebyshev((ux, uy), e_keep) if e_keep is not None else 10**6
                    eng_reach = int(u_range_map.get(ut, facts.RANGE.get(ut, 0)) or 0)
                    # Ignore non-artillery rams/siege towers sitting passively inside enemy's own keep
                    if eng_reach == 0 and d_own <= 20 and d_home > 45:
                        continue
                    if (
                        d_own > 20
                        or d_home < d_own
                        or d_home <= max(threat_rad, eng_reach + SIEGE_ALARM_SAFETY_MARGIN)
                    ):
                        siege_camp_pts.append((eslot, ux, uy, d_home))

        siege_camp_engines = len(siege_camp_pts)
        siege_camp_escorts = 0
        siege_camp_nearest_dist: int | None = None
        if siege_camp_engines > 0:
            siege_camp_nearest_dist = min(pt[3] for pt in siege_camp_pts)
            for eslot, u_list in enemy_unit_positions_by_slot.items():
                eng_for_slot = [(ex, ey) for o, ex, ey, _ in siege_camp_pts if o == eslot]
                if not eng_for_slot:
                    continue
                for ux, uy, _uhp, ut in u_list:
                    if ut in SIEGE_CAMP_ENGINE_TYPES:
                        continue
                    if any(
                        _chebyshev((ux, uy), (ex, ey)) <= SIEGE_CAMP_ESCORT_RADIUS
                        for ex, ey in eng_for_slot
                    ):
                        siege_camp_escorts += 1
        siege_camp_detected = siege_camp_engines > 0
        siege_camp_threat = (
            round(siege_camp_engines * 1.5 + siege_camp_escorts * 0.35, 3)
            if siege_camp_detected
            else 0.0
        )
        siege_camp_threat_gold = (
            siege_camp_engines * 150.0 + siege_camp_escorts * 65.0 if siege_camp_detected else 0.0
        )

        # Active-Ally Weighting in 2v2 (Opus Wave 14 #5):
        # Credit allied combat units ONLY when actively fighting, near the front/enemy, or
        # advancing outside their own keep — NEVER blindly crediting 50% of an idle home garrison!
        effective_own_counts: dict[int, float] = dict(own_combat_counts)
        ally_active_units = 0
        ally_idle_units = 0
        ally_weighted_sum = 0.0
        new_ally_positions: dict[int, tuple[int, int]] = {}
        if has_allies and ally_combat_units:
            prev_ally_pos = st.prev_ally_positions
            for au in ally_combat_units:
                ax, ay = au.x, au.y
                new_ally_positions[au.nr] = (ax, ay)
                a_seat = ally_slots.get(au.owner)
                a_keep = (a_seat.keep or a_seat.lord_tile) if a_seat is not None else None
                d_ally_keep = _chebyshev((ax, ay), a_keep) if a_keep is not None else 10**6
                d_nearest_enemy = min(
                    (_chebyshev((ax, ay), ek) for _, ek, _ in enemy_targets_pos),
                    default=10**6,
                )
                prev_pt = prev_ally_pos.get(au.nr)
                advancing = False
                if prev_pt is not None and enemy_targets_pos:
                    prev_d_enemy = min(_chebyshev(prev_pt, ek) for _, ek, _ in enemy_targets_pos)
                    if d_nearest_enemy < prev_d_enemy - 1:
                        advancing = True
                if au.is_fighting:
                    aw = 0.70
                elif d_nearest_enemy <= outer_rad:
                    aw = 0.65
                elif a_keep is not None and d_ally_keep > threat_rad:
                    aw = (
                        0.55 if advancing else (0.45 if d_nearest_enemy < d_ally_keep * 2 else 0.35)
                    )
                elif advancing:
                    aw = 0.40
                else:
                    aw = 0.0
                if aw > 0.0:
                    ally_active_units += 1
                    ally_weighted_sum += aw
                    effective_own_counts[au.unit_type] = effective_own_counts.get(
                        au.unit_type, 0.0
                    ) + aw * power_fn(au.unit_type, au.health)
                else:
                    ally_idle_units += 1
        st.prev_ally_positions = new_ally_positions
        ally_total_units = ally_active_units + ally_idle_units
        ally_effective_weight = (
            round(ally_weighted_sum / float(ally_total_units), 4) if ally_total_units > 0 else 0.0
        )

        lord_hp = seat_view.own_lord.health if seat_view.own_lord is not None else ctx.lord_max_hp
        lord_hp_frac = lord_hp / float(max(1, ctx.lord_max_hp))
        max_lord_hp_f = float(max(1, ctx.lord_max_hp))

        # Per-enemy fortification index (walls / towers / gatehouses) from visible L0 buildings
        # and supplemental `ctx.enemy_fortification_scores`.
        enemy_fort_by_slot: dict[int, float] = {}
        ctx_fort_map = ctx.enemy_fortification_scores or {}
        for eslot, eseat in enemy_slots.items():
            b_fort = sum(
                float(_FORT_BUILDING_WEIGHTS.get(int(bt), 0.0)) * float(cnt)
                for bt, cnt in eseat.visible_buildings.items()
                if cnt and int(bt) in _FORT_BUILDING_WEIGHTS
            )
            c_fort = max(0.0, float(ctx_fort_map.get(eslot, 0.0) or 0.0)) / 6.0
            enemy_fort_by_slot[eslot] = round(max(b_fort, c_fort), 3)

        # Distance + Lord-HP + Hysteresis Multi-Enemy Target Selection (Opus Wave 14 #5)
        # + Unified Live-Stats Combat+Fortification Win Prob & Smooth Arrival-Time Home Risk (#1):
        coalition_members: dict[tuple[str, int], list[int]] = {}
        for eslot, eseat in enemy_slots.items():
            eteam = getattr(eseat, "team", 0)
            ckey = ("team", int(eteam)) if eteam and int(eteam) > 0 else ("solo", int(eslot))
            coalition_members.setdefault(ckey, []).append(eslot)

        selected_target_slot: int | None = None
        selected_coalition_slots: set[int] = set()
        target_enemy_counts: dict[int, float] = {}
        target_fort_index = 0.0
        target_has_live_lord = True
        home_risk_hp = 0.0
        third_party_home_risk_power = 0.0
        incoming_home_risk_score = 0.0

        if coalition_members:
            coalition_evals: list[
                tuple[tuple[str, int], list[int], dict[int, float], float, float, int, int]
            ] = []
            for ckey, members in coalition_members.items():
                sorted_members = sorted(members)
                member_powers: dict[int, float] = {}
                for s_m in sorted_members:
                    cnts_m = enemy_counts_by_slot.get(s_m) or {}
                    member_powers[s_m] = sum(
                        float(v) * _live_unit_combat_scalar(int(k), live_tbl)
                        for k, v in cnts_m.items()
                        if v > 1e-6
                    )
                if len(sorted_members) == 1:
                    rep_slot = sorted_members[0]
                    c_counts = dict(enemy_counts_by_slot.get(rep_slot) or {})
                else:

                    def _member_rank(
                        s_m: int, _powers: dict[int, float] = member_powers
                    ) -> tuple[float, int, int]:
                        e_s = enemy_slots.get(s_m)
                        anc = (e_s.keep or e_s.lord_tile) if e_s is not None else None
                        d_m = (
                            _chebyshev(home, anc)
                            if (home is not None and anc is not None)
                            else 10**6
                        )
                        return (_powers.get(s_m, 0.0), d_m, s_m)

                    rep_slot = min(sorted_members, key=_member_rank)
                    c_counts = dict(enemy_counts_by_slot.get(rep_slot) or {})
                    for s_m in sorted_members:
                        if s_m == rep_slot:
                            continue
                        for k_u, v_u in (enemy_counts_by_slot.get(s_m) or {}).items():
                            c_counts[k_u] = c_counts.get(k_u, 0.0) + 0.50 * float(v_u)

                dist_anchor = 150
                if home is not None:
                    best_d = 10**6
                    for s_m in sorted_members:
                        e_seat = enemy_slots.get(s_m)
                        anchor = (e_seat.keep or e_seat.lord_tile) if e_seat is not None else None
                        if anchor is not None:
                            d_a = _chebyshev(home, anchor)
                            if d_a < best_d:
                                best_d = d_a
                    if best_d < 10**6:
                        dist_anchor = best_d

                c_power = sum(
                    float(v) * _live_unit_combat_scalar(int(k), live_tbl)
                    for k, v in c_counts.items()
                    if v > 1e-6
                )
                c_fort = enemy_fort_by_slot.get(rep_slot, 0.0)
                dist_decay = 1.0 / (1.0 + max(0.0, float(dist_anchor) - 40.0) / 90.0)
                eff_defense = c_power * (1.0 + 0.08 * c_fort)
                strength_ease = 1.0 / (1.0 + eff_defense / 12.0)

                rep_seat = enemy_slots.get(rep_slot)
                rep_lhp = rep_seat.lord_health if rep_seat is not None else None
                lord_ratio = (
                    (float(rep_lhp) / max_lord_hp_f)
                    if (rep_lhp is not None and rep_lhp > 0)
                    else 1.0
                )
                wounded_bonus = (
                    0.55 * (1.0 - lord_ratio) * (0.45 + 0.55 * dist_decay)
                    if 0.0 < lord_ratio < 0.80
                    else 0.0
                )
                priority_score = dist_decay * strength_ease + wounded_bonus
                if (
                    ctx.target_slot is None
                    and st.last_target_slot is not None
                    and st.last_target_slot in sorted_members
                ):
                    priority_score *= 1.0 + TARGET_SWITCH_HYSTERESIS

                coalition_evals.append(
                    (ckey, sorted_members, c_counts, c_fort, priority_score, dist_anchor, rep_slot)
                )

            chosen_eval = None
            if ctx.target_slot is not None:
                for item in coalition_evals:
                    if int(ctx.target_slot) in item[1]:
                        chosen_eval = item
                        selected_target_slot = int(ctx.target_slot)
                        break
            if chosen_eval is None:
                # Choose highest-priority target coalition (tiebreak by nearest to home, then lowest slot)
                chosen_eval = max(
                    coalition_evals,
                    key=lambda item: (round(item[4], 6), -item[5], -item[6]),
                )
                selected_target_slot = chosen_eval[6]

            st.last_target_slot = selected_target_slot
            selected_coalition_slots = set(chosen_eval[1])
            target_enemy_counts = chosen_eval[2]
            target_fort_index = chosen_eval[3]
            sel_seat = enemy_slots.get(selected_target_slot)
            if sel_seat is not None and sel_seat.lord_health is not None:
                target_has_live_lord = sel_seat.lord_health > 0

            # Smooth arrival-time home risk across all enemy field units (ZERO 85-vs-86 cliff!)
            if home is not None:
                for other_slot, u_list in enemy_unit_positions_by_slot.items():
                    o_seat = enemy_slots.get(other_slot)
                    o_keep = (o_seat.keep or o_seat.lord_tile) if o_seat is not None else None
                    is_third_party = (
                        len(coalition_evals) >= 2 and other_slot not in selected_coalition_slots
                    )
                    for ux, uy, uhp, ut in u_list:
                        d_home = _chebyshev((ux, uy), home)
                        d_own = _chebyshev((ux, uy), o_keep) if o_keep is not None else 10**6
                        if d_own > threat_rad or d_home < d_own:
                            u_pace = float(pace_tbl.get(ut, 16.0) or 16.0)
                            w = arrival_time_risk_weight(d_home, u_pace)
                            u_scalar = power_fn(ut, uhp) * _live_unit_combat_scalar(ut, live_tbl)
                            incoming_home_risk_score += u_scalar * w
                            if is_third_party:
                                home_risk_hp += float(uhp) * w
                                third_party_home_risk_power += u_scalar * w
        else:
            st.last_target_slot = None
            for slot_cnts in enemy_counts_by_slot.values():
                for k_u, v_u in slot_cnts.items():
                    target_enemy_counts[k_u] = target_enemy_counts.get(k_u, 0.0) + float(v_u)

        l0_win_prob = estimate_combat_win_prob(
            effective_own_counts,
            target_enemy_counts,
            rules=ctx.rules,
            table=live_tbl,
            fort_index=target_fort_index,
            own_siege_count=own_siege_count,
            home_risk_power=third_party_home_risk_power,
            enemy_has_live_lord=target_has_live_lord,
        )
        # Open-field army strength ratio for high-level portfolio selection (stationary enemy
        # castle towers shouldn't look like a marching army forcing us to turtle when we should boom!).
        portfolio_win_prob = (
            estimate_combat_win_prob(
                effective_own_counts,
                target_enemy_counts,
                rules=ctx.rules,
                table=live_tbl,
                fort_index=0.0,
                own_siege_count=own_siege_count,
                home_risk_power=third_party_home_risk_power,
                enemy_has_live_lord=False,
            )
            if (target_fort_index > 0.0 or target_has_live_lord)
            else l0_win_prob
        )
        if eff_f8:
            # F8 computer-AI wave timing advantage strictly against eligible shc_ai seats
            l0_win_prob = min(0.95, l0_win_prob + 0.04)
            portfolio_win_prob = min(0.95, portfolio_win_prob + 0.04)
        l0_uncertainty = 0.16 + 0.32 * (1.0 - avg_belief_coverage)
        if eff_f10:
            # F10 shot foresight narrows combat variance when explicitly enabled
            l0_uncertainty *= 0.55

        # Exposed worker value & raider escape safety for decoupled `allow_raid` (Opus Wave 14 #2)
        if ctx.exposed_worker_value is not None:
            exposed_worker_value = max(0.0, float(ctx.exposed_worker_value))
        elif ctx.exposed_worker_count is not None:
            exposed_worker_value = float(max(0, int(ctx.exposed_worker_count)))
        else:
            exp_val = 0.0
            eval_slots = (
                [selected_target_slot]
                if selected_target_slot is not None
                else list(enemy_slots.keys())
            )
            for eslot in eval_slots:
                e_seat = enemy_slots.get(eslot)
                e_keep = (e_seat.keep or e_seat.lord_tile) if e_seat is not None else None
                e_combat_pts = [
                    (ux, uy) for ux, uy, _, _ in enemy_unit_positions_by_slot.get(eslot, ())
                ]
                for wx, wy, _wt in enemy_workers_by_slot.get(eslot, ()):
                    d_ek = _chebyshev((wx, wy), e_keep) if e_keep is not None else 10**6
                    if d_ek <= 10:
                        continue
                    nearby_guards = sum(
                        1 for gx, gy in e_combat_pts if _chebyshev((wx, wy), (gx, gy)) <= 8
                    )
                    if nearby_guards < 2:
                        exp_val += 1.0
            if exp_val == 0.0:
                outer_eco_cnt = sum(
                    int(cnt)
                    for eslot in eval_slots
                    if (e_s := enemy_slots.get(eslot)) is not None
                    for bt, cnt in e_s.visible_buildings.items()
                    if cnt and int(bt) in _OUTER_ECO_BUILDING_TYPES
                )
                if outer_eco_cnt >= 2:
                    exp_val = round(0.5 * outer_eco_cnt, 2)
            exposed_worker_value = round(exp_val, 2)

        enemy_fast_interceptors = sum(
            float(target_enemy_counts.get(ut, 0.0)) for ut in FAST_RAIDER_TYPES
        )
        if own_fast_raiders >= 3:
            raider_escape_safe = float(own_fast_raiders) >= enemy_fast_interceptors
        elif own_stealth_raiders >= 3:
            raider_escape_safe = exposed_worker_value >= 1.5
        else:
            raider_escape_safe = False

        # Push L0 inputs into ConceptStore
        st.store.set_input("own_gold", eco.gold, tick=tick)
        st.store.set_input("own_wood", eco.wood, tick=tick)
        st.store.set_input("own_food", eco.food, tick=tick)
        st.store.set_input("own_popularity", eco.popularity, tick=tick)
        st.store.set_input("own_idle_peasants", eco.idle_peasants, tick=tick)
        st.store.set_input("home_threat_count", home_threats, tick=tick)
        st.store.set_input(
            "enemy_posture_summary",
            MappingProxyType(dict(agg_posture)),
            tick=tick,
            kind="ESTIMATE",
            coverage=1.0 if enemy_snaps else 0.0,
        )
        st.store.set_input(
            "enemy_role_summary",
            MappingProxyType(dict(agg_roles)),
            tick=tick,
            kind="ESTIMATE",
            coverage=1.0 if enemy_snaps else 0.0,
        )
        st.store.set_input("f8_intel_available", eff_f8, tick=tick)
        st.store.set_input("f10_rng_available", eff_f10, tick=tick)

        threat_cost_cv = st.store.get("threat_cost_gold", current_tick=tick)
        eco_slack_cv = st.store.get("eco_slack_score", current_tick=tick)
        pressure_cv = st.store.get("net_pressure_score", current_tick=tick)

        audit: list[GateTrace] = [
            GateTrace(
                gate_name="fairness.profile_capabilities",
                passed=True,
                reason=f"profile={self.fairness.name}, f8={eff_f8}, f10={eff_f10}",
                provenance_kind="PROVEN",
                inputs={
                    "profile": self.fairness.name,
                    "allow_f8": self.fairness.allow_computer_ai_rules,
                    "f8_intel_used": eff_f8,
                    "allow_f10": self.fairness.allow_rng_pointer_read,
                    "f10_rng_used": eff_f10,
                    "cadence_ticks": eff_cadence,
                },
            ),
            GateTrace(
                gate_name="wits.tier_budget",
                passed=True,
                reason=f"tier={self.wits.tier}, lookahead={self.wits.lookahead_depth}",
                provenance_kind="PROVEN",
                inputs={
                    "tier": self.wits.tier,
                    "cadence_ticks": self.wits.decision_cadence_ticks,
                    "squad_cap": self.wits.multitask_squad_cap,
                    "counter_scale": self.wits.counter_adaptation_scale,
                    "eco_chain_depth": self.wits.eco_chain_depth,
                    "castle_planning_depth": self.wits.castle_planning_depth,
                },
            ),
        ]

        active_fallback = ctx.fallback_preference or self.fallback_preference
        if active_fallback is not None:
            fb_dir = FALLBACK_DIRECTIVES[active_fallback]
            audit.append(
                GateTrace(
                    gate_name="fallback.preference",
                    passed=True,
                    reason=f"fallback={active_fallback}, preferred_strategy={fb_dir['preferred_strategy']}",
                    provenance_kind="PROVEN",
                    inputs={
                        "fallback": active_fallback,
                        "preferred_strategy": fb_dir["preferred_strategy"],
                        "preferred_role": fb_dir["preferred_role"],
                    },
                )
            )

        # Derive active-assault & Lord-finish commitment state from explicit context OR L0 SeatView
        # (own combat troops engaged at enemy keep/lord + F12 visible enemy lord health).
        max_lord_hp_f = float(max(1, ctx.lord_max_hp))
        observed_enemy_lord_hp_ratio: float | None = None
        for eslot, eseat in enemy_slots.items():
            e_lhp = eseat.lord_health
            if e_lhp is None or e_lhp <= 0:
                continue
            if engaged_by_enemy.get(eslot, 0) >= LORD_FINISH_MIN_UNITS or (
                ctx.campaign_active and len(enemy_slots) == 1
            ):
                ratio = float(e_lhp) / max_lord_hp_f
                if observed_enemy_lord_hp_ratio is None or ratio < observed_enemy_lord_hp_ratio:
                    observed_enemy_lord_hp_ratio = ratio
        effective_enemy_lord_hp_ratio = (
            float(ctx.enemy_lord_hp_ratio)
            if ctx.enemy_lord_hp_ratio is not None
            else observed_enemy_lord_hp_ratio
        )
        effective_assault_units = max(int(ctx.assault_units_count), engaged_at_enemy_units)
        assault_active = bool(
            ctx.campaign_active or ctx.lord_finish_active or engaged_at_enemy_units >= 4
        )
        # Opus B3: Lord-finish lock (0.0 LCB floor override) is ONLY active when the enemy Lord
        # is actually critically wounded (<= LORD_FINISH_ENEMY_HP_FRAC = 0.35), NEVER at 100% HP!
        enemy_lord_critically_wounded = (
            effective_enemy_lord_hp_ratio is not None
            and 0.0 < effective_enemy_lord_hp_ratio <= LORD_FINISH_ENEMY_HP_FRAC
        )
        lord_finish_active = bool(
            ready_combat_units >= LORD_FINISH_MIN_UNITS
            and enemy_lord_critically_wounded
            and (
                ctx.lord_finish_active
                or engaged_at_enemy_units >= LORD_FINISH_MIN_UNITS
                or ctx.campaign_active
            )
        )

        # 1. Portfolio / Ace switching with realistic home-crisis survival preemption + dwell.
        # Aligned with Council small-raid immunity & proportional recall (Opus P0 #1 & B2):
        # - A handful of raiders (1-3 units) well below healthy home garrison capacity (e.g.
        #   3 swordsmen vs 12 defenders or 1 raider vs 4 defenders) NEVER triggers a full-army
        #   crisis recall!
        # - During an active assault / Lord-finish, moderate threats that exceed home defenders
        #   without threatening keep collapse request PROPORTIONAL partial recall (`recall_mode="partial"`)
        #   instead of aborting a 48-man strike force attacking the enemy Lord.
        # - Genuine home collapse (critical Lord HP < 0.35, undefended keep under assault, or
        #   overwhelming hostile power at keep) immediately triggers full crisis recall.
        lord_credit = 2.0 if lord_hp_frac >= 0.50 else 0.0
        effective_home_defense_power = home_defense_power + lord_credit
        healthy_small_raid_covered = (
            home_threats <= SMALL_RAID_MAX_UNITS
            and imminent_keep_threats <= SMALL_RAID_MAX_UNITS
            and home_defense_power >= HEALTHY_GARRISON_MIN_POWER
            and lord_hp_frac >= 0.50
            and hostile_threat_power < SMALL_RAID_CRISIS_POWER_RATIO * effective_home_defense_power
        )

        home_crisis_reasons: list[str] = []
        home_collapse = False
        recall_mode = "none"
        recall_units_needed = 0

        if ctx.home_crisis_override:
            home_crisis_reasons.append("explicit_crisis_override")
            home_collapse = True
        if lord_hp_frac < LORD_CRITICAL_HP_FRAC:
            home_crisis_reasons.append("lord_hp_critical")
            home_collapse = True
        overwhelm_base = (
            effective_home_defense_power
            if (assault_active or lord_finish_active)
            else home_defense_power
        )
        if home_threats >= 4 and (
            home_defenders == 0
            or hostile_threat_power >= OVERWHELMING_ASSAULT_POWER_RATIO * overwhelm_base
            or (
                enemy_home_threat_hp > max(1, own_home_defense_hp) * 2
                and eco.gold < float(threat_cost_cv.value)
            )
        ):
            home_crisis_reasons.append("overwhelming_home_assault")
            home_collapse = True

        if imminent_keep_threats > 0 and not healthy_small_raid_covered:
            if assault_active or lord_finish_active:
                collapse_mult = (
                    OVERWHELMING_ASSAULT_POWER_RATIO
                    if lord_finish_active
                    else ACTIVE_ASSAULT_COLLAPSE_RATIO
                )
                undefended_collapse = home_defenders == 0 and (
                    imminent_keep_threats >= 4 or hostile_threat_power >= 3.0 or lord_hp_frac < 0.75
                )
                if undefended_collapse or (
                    hostile_threat_power >= collapse_mult * effective_home_defense_power
                ):
                    home_crisis_reasons.append("imminent_keep_threat")
                    home_collapse = True
                elif hostile_threat_power > home_defense_power and not home_collapse:
                    def_base = (
                        effective_home_defense_power
                        if (lord_finish_active and home_defenders > 0)
                        else home_defense_power
                    )
                    deficit = max(1, math.ceil(hostile_threat_power * 1.25 - def_base))
                    max_partial_frac = 0.40 if effective_assault_units >= 16 else 0.45
                    min_remain_squad = 8 if effective_assault_units >= 16 else 4
                    if (
                        effective_assault_units >= 6
                        and deficit <= max(1, int(effective_assault_units * max_partial_frac))
                        and (effective_assault_units - deficit) >= min_remain_squad
                    ):
                        recall_mode = "partial"
                        recall_units_needed = deficit
                    elif hostile_threat_power >= ACTIVE_ASSAULT_COLLAPSE_RATIO * home_defense_power:
                        home_crisis_reasons.append("imminent_keep_threat")
                        home_collapse = True
            elif home_defenders == 0 or (
                hostile_threat_power >= HOME_CRISIS_POWER_RATIO * home_defense_power
            ):
                home_crisis_reasons.append("imminent_keep_threat")
                home_collapse = True

        # Moderate non-imminent home threat during an active assault: proportional partial recall
        if (
            not home_crisis_reasons
            and recall_mode == "none"
            and (assault_active or lord_finish_active)
            and home_threats > 0
            and not healthy_small_raid_covered
            and hostile_threat_power > (effective_home_defense_power if home_defenders > 0 else 0.0)
        ):
            def_base = (
                effective_home_defense_power
                if (lord_finish_active and home_defenders > 0)
                else home_defense_power
            )
            deficit = max(1, math.ceil(hostile_threat_power * 1.25 - def_base))
            max_partial_frac = 0.40 if effective_assault_units >= 16 else 0.45
            min_remain_squad = 8 if effective_assault_units >= 16 else 4
            if (
                effective_assault_units >= 6
                and deficit <= max(1, int(effective_assault_units * max_partial_frac))
                and (effective_assault_units - deficit) >= min_remain_squad
            ):
                recall_mode = "partial"
                recall_units_needed = deficit

        # Siege-camp alarm recall during an active assault when home defenders cannot clear it
        if (
            siege_camp_detected
            and not home_crisis_reasons
            and recall_mode == "none"
            and (assault_active or lord_finish_active)
            and home_defense_power < siege_camp_threat * 1.5
        ):
            if home_defenders == 0 and siege_camp_engines >= 2 and not lord_finish_active:
                home_crisis_reasons.append("siege_camp_threat")
                home_collapse = True
            else:
                deficit = max(2, math.ceil(siege_camp_threat * 1.6 - home_defense_power))
                max_partial_frac = 0.45 if effective_assault_units >= 12 else 0.50
                min_remain_squad = 6 if effective_assault_units >= 12 else 4
                if (
                    effective_assault_units >= 6
                    and deficit <= max(2, int(effective_assault_units * max_partial_frac))
                    and (effective_assault_units - deficit) >= min_remain_squad
                ):
                    recall_mode = "partial"
                    recall_units_needed = deficit
                elif not lord_finish_active and home_defenders < siege_camp_engines * 2:
                    home_crisis_reasons.append("siege_camp_threat")
                    home_collapse = True

        home_crisis = bool(home_crisis_reasons)
        if home_crisis:
            recall_mode = "full"
            recall_units_needed = max(effective_assault_units, ready_combat_units)

        portfolio_intent, switched = self._score_portfolio(
            st,
            tick,
            agg_posture,
            home_threats,
            float(eco_slack_cv.value),
            eff_f8,
            eff_f10,
            l0_win_prob=portfolio_win_prob,
            home_crisis=home_crisis,
            home_crisis_reasons=tuple(home_crisis_reasons),
            lord_hp_frac=lord_hp_frac,
            imminent_keep_threats=imminent_keep_threats,
            hostile_threat_power=hostile_threat_power,
            home_defense_power=home_defense_power,
            home_defenders=home_defenders,
            ctx_provenance=ctx.context_provenance,
            fallback_pref=active_fallback,
        )
        audit.extend(portfolio_intent.gates)

        # 2. Economy domain
        economy_intent = self._score_economy(
            seat_view,
            ctx,
            tick,
            home_threats,
            float(pressure_cv.value),
            st.active_strategy,
            active_fighting=active_fighting,
            assault_active=assault_active,
            fallback_pref=active_fallback,
        )
        audit.extend(economy_intent.gates)

        # Focus counter-role composition primarily on our chosen target when multiple enemies exist
        effective_roles = agg_roles
        if (
            selected_target_slot is not None
            and selected_target_slot in enemy_snaps
            and len(enemy_snaps) >= 2
        ):
            t_roles = enemy_snaps[selected_target_slot].role_comp
            effective_roles = {
                r: 0.70 * float(t_roles.get(r, 0.0)) + 0.30 * float(agg_roles.get(r, 0.0))
                for r in ROLE_NAMES
            }

        # 3. Military domain
        effective_threat_cost_gold = float(threat_cost_cv.value) + siege_camp_threat_gold
        military_intent = self._score_military(
            seat_view,
            ctx,
            effective_roles,
            agg_posture,
            effective_threat_cost_gold,
            home_threats,
            eff_f8,
            eff_f10,
            active_strategy=st.active_strategy,
            l0_win_prob=l0_win_prob,
            l0_uncertainty=l0_uncertainty,
            home_crisis=home_crisis,
            home_collapse=home_collapse,
            assault_active=assault_active,
            lord_finish_active=lord_finish_active,
            enemy_lord_hp_ratio=effective_enemy_lord_hp_ratio,
            recall_mode=recall_mode,
            recall_units_needed=recall_units_needed,
            hostile_threat_power=hostile_threat_power,
            home_defense_power=home_defense_power,
            fallback_pref=active_fallback,
            ready_combat_units=ready_combat_units,
            standing_home_defense_gold=standing_home_defense_gold,
            target_slot=selected_target_slot,
            home_risk_hp=home_risk_hp,
            home_risk_score=incoming_home_risk_score,
            target_fort_index=target_fort_index,
            own_siege_count=own_siege_count,
            own_fast_raiders=own_fast_raiders,
            own_stealth_raiders=own_stealth_raiders,
            exposed_worker_value=exposed_worker_value,
            raider_escape_safe=raider_escape_safe,
            siege_camp_detected=siege_camp_detected,
            siege_camp_threat=siege_camp_threat,
            siege_camp_alarm_radius=siege_alarm_rad,
            siege_camp_engines=siege_camp_engines,
            siege_camp_escorts=siege_camp_escorts,
            siege_camp_nearest_dist=siege_camp_nearest_dist,
            ally_active_units=ally_active_units,
            ally_idle_units=ally_idle_units,
            ally_effective_weight=ally_effective_weight,
        )
        audit.extend(military_intent.gates)

        # 4. Castle domain
        castle_intent = self._score_castle(
            seat_view,
            ctx,
            home_threats,
            agg_posture,
            fallback_pref=active_fallback,
        )
        audit.extend(castle_intent.gates)

        # 5. Team domain
        team_intent = self._score_team(
            seat_view,
            ctx,
            float(threat_cost_cv.value),
            fallback_pref=active_fallback,
            enemy_units=enemy_units_list if has_allies else None,
            ally_units=ally_units_list if has_allies else None,
        )
        audit.extend(team_intent.gates)

        resolved_instance_id = (
            ctx.instance_id
            if ctx.instance_id is not None
            else getattr(seat_view, "instance_id", None)
        )
        resolved_session_id = (
            ctx.session_id if ctx.session_id is not None else getattr(seat_view, "session_id", None)
        )

        return DecisionBundle(
            tick=tick,
            me=seat_view.me,
            load_epoch=seat_view.load_epoch,
            active_strategy=st.active_strategy,
            active_ace=st.active_ace,
            switched_ace=switched,
            wits_tier=self.wits.tier,
            fairness_profile=self.fairness.name,
            effective_cadence_ticks=eff_cadence,
            portfolio_intent=portfolio_intent,
            economy_intent=economy_intent,
            military_intent=military_intent,
            castle_intent=castle_intent,
            team_intent=team_intent,
            audit_trace=tuple(audit),
            instance_id=resolved_instance_id,
            session_id=resolved_session_id,
        )

    def _score_portfolio(
        self,
        st: MindState,
        tick: int,
        agg_posture: Mapping[str, float],
        home_threats: int,
        eco_slack: float,
        eff_f8: bool,
        eff_f10: bool,
        *,
        l0_win_prob: float = 0.5,
        home_crisis: bool = False,
        home_crisis_reasons: tuple[str, ...] = (),
        lord_hp_frac: float = 1.0,
        imminent_keep_threats: int = 0,
        hostile_threat_power: float = 0.0,
        home_defense_power: float = 0.0,
        home_defenders: int = 0,
        ctx_provenance: str = "ESTIMATE",
        fallback_pref: str | None = None,
    ) -> tuple[ScoredIntent, bool]:
        port = self.pack.portfolio
        # Measure positive posture excess above neutral/ordinary-castle baselines so calm starts
        # and typical mid-game castles preserve every pack's signature identity, while genuine
        # tactical/economic extremes carry strong swing to clear `switch_hysteresis` once dwell
        # elapses.
        ex_rush = max(0.0, float(agg_posture.get("rush", 0.20)) - 0.30)
        ex_raid = max(0.0, float(agg_posture.get("raid", 0.20)) - 0.35)
        ex_boom = max(0.0, float(agg_posture.get("eco_boom", 0.20)) - 0.44)
        ex_turtle = max(0.0, float(agg_posture.get("turtle", 0.20)) - 0.42)
        ex_siege = max(0.0, float(agg_posture.get("siege_mass", 0.20)) - 0.30)

        # Center eco slack at neutral (0.50 -> 0.0) without saturating normal mid-game gold
        # (~1.2..1.9) into a permanent unprovoked eco-strategy bias.
        eco_val = float(eco_slack)
        eco_high = max(0.0, min(1.0, (eco_val - 0.85) / 2.25))
        eco_low = max(0.0, min(1.0, (0.30 - eco_val) / 0.30))

        win_p = max(0.0, min(1.0, float(l0_win_prob)))
        army_strong = max(0.0, win_p - 0.60)
        army_weak = max(0.0, 0.40 - win_p)
        threat_sig = min(4, max(0, int(home_threats) - 1)) / 4.0
        calm = max(0.0, 1.0 - threat_sig)

        strat_fit = {
            "eco.growth_first": max(
                0.25,
                0.80
                + 3.00 * ex_turtle
                + 0.16 * eco_high * calm
                - 0.12 * eco_low
                - 1.00 * ex_rush
                - 0.80 * ex_siege
                - 0.16 * ex_raid
                - 0.35 * threat_sig
                - 0.90 * army_strong
                - 0.40 * army_weak,
            ),
            "mil.raid_race": max(
                0.25,
                0.80
                + 3.15 * ex_boom
                + 0.15 * ex_raid
                + 1.55 * army_strong * calm
                + (0.10 if eff_f8 else 0.0)
                - 1.25 * ex_turtle
                - 0.85 * ex_rush
                - 0.70 * ex_siege
                - 0.35 * threat_sig
                - 0.75 * army_weak,
            ),
            "mil.turtle_then_strike": max(
                0.25,
                0.80
                + 1.85 * ex_rush
                + 1.75 * ex_siege
                + 0.18 * ex_raid
                + 0.65 * threat_sig
                + 1.15 * army_weak
                - 1.10 * ex_boom * calm
                - 1.20 * ex_turtle * calm
                - 0.50 * army_strong * calm,
            ),
        }
        # Strong identity prior ensures every pack holds its signature strategy in neutral/normal
        # play AND clears `switch_hysteresis` cleanly when exiting post-crisis turtle after 1 dwell.
        strat_fit[port.primary_strategy] += 0.25
        if fallback_pref is not None:
            fb_strat = FALLBACK_DIRECTIVES[fallback_pref]["preferred_strategy"]
            if fb_strat in strat_fit:
                strat_fit[fb_strat] += 0.08

        ace_scores: dict[str, tuple[float, str]] = {}
        strategy_scores: dict[str, float] = {}
        for ace in port.aces:
            # Monotonic weight prior (`0.50 + 0.35 * weight` -> 0.535..1.200 across schema 0.1..2.0)
            # preserves crisp inter-pack divergence (e.g. SamurAI vs Sovereign, Quartermaster vs
            # SiegeFortress) while allowing genuine tactical/economic extremes to switch aces.
            weight_prior = 0.50 + 0.35 * float(ace.weight)
            score = strat_fit.get(ace.strategy, 0.5) * weight_prior
            r_score = round(score, 4)
            ace_scores[ace.id] = (r_score, ace.strategy)
            prev_s = strategy_scores.get(ace.strategy)
            if prev_s is None or r_score > prev_s:
                strategy_scores[ace.strategy] = r_score

        active_id = st.active_ace if st.active_ace in ace_scores else port.aces[0].id
        active_score, active_strat = ace_scores[active_id]
        best_id = max(ace_scores, key=lambda aid: (ace_scores[aid][0], aid == active_id))
        best_score, best_strat = ace_scores[best_id]

        dwell_elapsed = tick - st.last_switch_tick
        dwell_ok = dwell_elapsed >= port.min_phase_dwell_ticks
        margin = best_score - active_score
        hyst_ok = margin >= port.switch_hysteresis

        switched = False
        chosen_id = active_id
        chosen_strat = active_strat
        chosen_score = active_score
        if home_crisis:
            # Home-crisis survival preemption bypasses portfolio dwell and hysteresis immediately.
            defensive_aces = [a for a in port.aces if a.strategy == "mil.turtle_then_strike"]
            if defensive_aces:
                def_ace = max(defensive_aces, key=lambda a: (a.weight, a.id == active_id))
                chosen_id = def_ace.id
                chosen_score = max(ace_scores[def_ace.id][0], 1.80)
            else:
                chosen_id = active_id
                chosen_score = max(active_score, 1.80)
            chosen_strat = "mil.turtle_then_strike"
            switched = (chosen_id != active_id) or (chosen_strat != active_strat)
            st.active_ace = chosen_id
            st.active_strategy = chosen_strat
            st.last_switch_tick = tick
        elif best_id != active_id and dwell_ok and hyst_ok:
            switched = True
            chosen_id = best_id
            chosen_strat = best_strat
            chosen_score = best_score
            st.active_ace = chosen_id
            st.active_strategy = chosen_strat
            st.last_switch_tick = tick
        else:
            st.active_ace = active_id
            st.active_strategy = active_strat

        crisis_prov = (
            ctx_provenance if home_crisis_reasons == ("explicit_crisis_override",) else "PROVEN"
        )
        gates = (
            GateTrace(
                gate_name="portfolio.home_crisis_preemption",
                passed=home_crisis,
                reason=(
                    f"preempted={home_crisis}, reasons={list(home_crisis_reasons)}, "
                    f"lord_hp_frac={lord_hp_frac:.2f}, imminent_keep_threats={imminent_keep_threats}"
                ),
                provenance_kind=crisis_prov,
                inputs={
                    "home_crisis": home_crisis,
                    "reasons": home_crisis_reasons,
                    "lord_hp_frac": round(lord_hp_frac, 4),
                    "lord_critical_threshold": LORD_CRITICAL_HP_FRAC,
                    "imminent_keep_threats": imminent_keep_threats,
                    "hostile_combat_near_home": home_threats,
                    "home_defenders": home_defenders,
                    "hostile_threat_power": round(hostile_threat_power, 6),
                    "home_defense_power": round(home_defense_power, 6),
                    "dwell_bypassed": home_crisis and not dwell_ok,
                },
            ),
            GateTrace(
                gate_name="portfolio.dwell",
                passed=dwell_ok or home_crisis,
                reason=(
                    f"elapsed={dwell_elapsed} vs min_dwell={port.min_phase_dwell_ticks}"
                    + (" (preempted by home crisis)" if (home_crisis and not dwell_ok) else "")
                ),
                provenance_kind="PROVEN",
                inputs={
                    "elapsed": dwell_elapsed,
                    "min_dwell": port.min_phase_dwell_ticks,
                    "preempted_by_crisis": home_crisis and not dwell_ok,
                },
            ),
            GateTrace(
                gate_name="portfolio.hysteresis",
                passed=hyst_ok or home_crisis,
                reason=f"margin={margin:.3f} vs hysteresis={port.switch_hysteresis:.3f}",
                provenance_kind="ESTIMATE",
                inputs={
                    "active_ace": active_id,
                    "challenger_ace": best_id,
                    "margin": round(margin, 4),
                    "hysteresis": port.switch_hysteresis,
                },
            ),
        )
        if home_crisis:
            action = f"preempt_home_crisis:{chosen_id}"
        elif switched:
            action = f"switch_ace:{chosen_id}"
        else:
            action = f"hold_ace:{chosen_id}"
        intent = ScoredIntent(
            domain="portfolio",
            action=action,
            score=round(chosen_score, 4),
            params=MappingProxyType(
                {
                    "primary_strategy": port.primary_strategy,
                    "active_strategy": chosen_strat,
                    "active_ace": chosen_id,
                    "switched": switched,
                    "dwell_passed": dwell_ok,
                    "strategy_scores": MappingProxyType(strategy_scores),
                    "home_crisis_preempted": home_crisis,
                    "home_crisis_reasons": home_crisis_reasons,
                    "fallback_preference": fallback_pref,
                    "f8_rules_active": eff_f8,
                    "f10_rng_active": eff_f10,
                    "lookahead_depth": self.wits.lookahead_depth,
                }
            ),
            gates=gates,
        )
        return intent, switched

    def _score_economy(
        self,
        seat_view: SeatView,
        ctx: DecisionContext,
        tick: int,
        home_threats: int,
        pressure: float,
        active_strategy: str,
        *,
        active_fighting: bool = False,
        assault_active: bool = False,
        fallback_pref: str | None = None,
    ) -> ScoredIntent:
        econ_cfg = self.pack.economy
        eco = seat_view.own_economy
        gates: list[GateTrace] = []
        ctx_prov = ctx.context_provenance

        # 1. Opening stockpile relocation check
        can_relocate = (
            econ_cfg.relocate_stockpile
            and tick <= 400
            and ctx.stockpile_move_gain_gold >= 15.0
            and self.pack.has_ability("ecs.layout_throughput")
        )
        gates.append(
            GateTrace(
                gate_name="economy.relocate_stockpile",
                passed=can_relocate,
                reason=f"flag={econ_cfg.relocate_stockpile}, gain={ctx.stockpile_move_gain_gold}",
                provenance_kind=ctx_prov,
                inputs={"flag": econ_cfg.relocate_stockpile, "tick": tick},
            )
        )

        # 2. Fletcher retooling check (bows -> crossbows; fletcher count strictly from L0 SeatView)
        fletchers = eco.buildings.get(12, 0)
        can_retool = (
            econ_cfg.retool_fletchers
            and fletchers > 0
            and ctx.crossbow_net_margin > ctx.bow_net_margin
            and self.pack.has_ability("eco.weapon_chain")
        )
        gates.append(
            GateTrace(
                gate_name="economy.retool_fletchers",
                passed=can_retool,
                reason=f"flag={econ_cfg.retool_fletchers}, fletchers={fletchers}",
                provenance_kind=ctx_prov,
                inputs={"flag": econ_cfg.retool_fletchers, "fletchers": fletchers},
            )
        )

        # 3. Food reserve gate (strictly proven from L0 SeatView own economy)
        food_low = eco.food < econ_cfg.food_reserve_units
        gates.append(
            GateTrace(
                gate_name="economy.food_reserve",
                passed=not food_low,
                reason=f"food={eco.food} vs reserve={econ_cfg.food_reserve_units}",
                provenance_kind="PROVEN",
                inputs={"food": eco.food, "reserve": econ_cfg.food_reserve_units},
            )
        )

        # 4. Wood reserve gate (depends on estimated monthly_wood_burn)
        required_wood = round(econ_cfg.wood_reserve_months * ctx.monthly_wood_burn, 2)
        wood_ok = eco.wood >= required_wood
        gates.append(
            GateTrace(
                gate_name="economy.wood_reserve",
                passed=wood_ok,
                reason=f"wood={eco.wood} vs required={required_wood}",
                provenance_kind=ctx_prov,
                inputs={"wood": eco.wood, "required_wood": required_wood},
            )
        )

        # 5. Popularity buffer -> tax/ration directive (strictly proven from L0 SeatView)
        if eco.popularity < econ_cfg.pop_buffer - 2:
            tax_mode = "cut_tax_boost_pop"
        elif eco.popularity > econ_cfg.pop_buffer + 6:
            tax_mode = "raise_tax_harvest"
        else:
            tax_mode = "hold_tax_steady"
        gates.append(
            GateTrace(
                gate_name="economy.pop_buffer",
                passed=eco.popularity >= econ_cfg.pop_buffer,
                reason=f"pop={eco.popularity:.1f} vs buffer={econ_cfg.pop_buffer} -> {tax_mode}",
                provenance_kind="PROVEN",
                inputs={"popularity": eco.popularity, "pop_buffer": econ_cfg.pop_buffer},
            )
        )

        # 6. Fear factor target (eco phase vs combat phase derived strictly from L0 SeatView)
        in_combat = active_fighting or assault_active or home_threats >= 3 or pressure >= 0.48
        can_dial_fear = self.pack.has_ability("eco.fear_factor_dial")
        fear_target = (
            econ_cfg.fear_factor_combat_target if in_combat else econ_cfg.fear_factor_eco_target
        )
        if not can_dial_fear:
            fear_target = 0
        fear_target = max(FEAR_TARGET_RANGE[0], min(FEAR_TARGET_RANGE[1], int(fear_target)))
        gates.append(
            GateTrace(
                gate_name="economy.fear_factor",
                passed=can_dial_fear,
                reason=f"in_combat={in_combat}, target={fear_target}",
                provenance_kind=(
                    "PROVEN"
                    if (active_fighting or assault_active or home_threats >= 3)
                    else "ESTIMATE"
                ),
                inputs={"in_combat": in_combat, "fear_target": fear_target},
            )
        )

        # 7. Growth horizon & payback gate: expose effective payback AND separate forecast depth
        # so `payback_max_months` vs `growth_horizon_ticks / 800` never silently mask each other.
        horizon_months = econ_cfg.growth_horizon_ticks / float(facts.MONTH_TICKS)
        effective_payback_months = round(min(float(econ_cfg.payback_max_months), horizon_months), 4)
        payback_cap_ok = ctx.candidate_eco_payback_months <= econ_cfg.payback_max_months
        horizon_covers_payback = ctx.candidate_eco_payback_months <= horizon_months
        payback_ok = ctx.candidate_eco_payback_months <= effective_payback_months
        if horizon_months < float(econ_cfg.payback_max_months):
            payback_binding_axis = "growth_horizon_ticks"
        elif float(econ_cfg.payback_max_months) < horizon_months:
            payback_binding_axis = "payback_max_months"
        else:
            payback_binding_axis = "equal"
        payback_masked = abs(float(econ_cfg.payback_max_months) - horizon_months) > 1e-6
        post_payback_yield_months = round(
            max(0.0, horizon_months - ctx.candidate_eco_payback_months), 4
        )
        # Scale across full 48-month v2 horizon range so forecast depth never saturates early
        horizon_yield_bonus = min(0.12, post_payback_yield_months / 400.0)
        gates.append(
            GateTrace(
                gate_name="economy.payback_horizon",
                passed=payback_ok,
                reason=(
                    f"payback={ctx.candidate_eco_payback_months}m <= "
                    f"effective={effective_payback_months:.2f}m "
                    f"(max={econ_cfg.payback_max_months}m, horizon={horizon_months:.2f}m, "
                    f"binding={payback_binding_axis})"
                ),
                provenance_kind=ctx_prov,
                inputs={
                    "payback_months": ctx.candidate_eco_payback_months,
                    "payback_max_months": econ_cfg.payback_max_months,
                    "horizon_months": round(horizon_months, 2),
                    "effective_payback_months": effective_payback_months,
                    "payback_cap_ok": payback_cap_ok,
                    "horizon_covers_payback": horizon_covers_payback,
                    "binding_axis": payback_binding_axis,
                    "masked": payback_masked,
                    "post_payback_yield_months": post_payback_yield_months,
                },
            )
        )

        # 8. Weapon workshops vs mercenary economy orientation
        has_weapon_chain = self.pack.has_ability("eco.weapon_chain")
        use_weapon_workshops = econ_cfg.weapon_prod_vs_merc_bias >= 0.50 and has_weapon_chain
        supply_mode = "weapon_workshops" if use_weapon_workshops else "mercenary_gold"

        eco_bonus = 0.15 if active_strategy == "eco.growth_first" else 0.0
        depth_bonus = 0.05 * self.wits.eco_chain_depth
        workshop_score = (
            (
                0.85
                + 0.35 * econ_cfg.weapon_prod_vs_merc_bias
                + eco_bonus
                + depth_bonus
                + horizon_yield_bonus
            )
            if has_weapon_chain
            else 0.0
        )
        merc_score = (
            0.85
            + 0.35 * (1.0 - econ_cfg.weapon_prod_vs_merc_bias)
            + eco_bonus
            + depth_bonus
            + horizon_yield_bonus
        )

        # Select primary economy action by priority & score
        candidates: list[tuple[str, float]] = []
        if can_relocate:
            candidates.append(("relocate_stockpile", 1.50))
        if can_retool:
            candidates.append(("retool_fletchers_crossbow", 1.35))
        if food_low:
            candidates.append(("expand_food_production", 1.25))
        if not wood_ok:
            candidates.append(("expand_woodcutters", 1.15))
        if payback_ok and wood_ok:
            if use_weapon_workshops:
                candidates.append(("build_weapon_workshops", workshop_score))
            else:
                candidates.append(("bank_gold_for_mercs", merc_score))
        elif fallback_pref == "stabilize_economy":
            candidates.append(("fallback_stabilize_economy", 0.95))
        else:
            candidates.append(("consolidate_treasury", 0.72))

        if tax_mode == "cut_tax_boost_pop":
            candidates.append(("stabilize_popularity", 1.20))

        action, score = max(candidates, key=lambda item: (item[1], item[0]))
        return ScoredIntent(
            domain="economy",
            action=action,
            score=round(score, 4),
            params=MappingProxyType(
                {
                    "tax_mode": tax_mode,
                    "tax_harvest_allowed": tax_mode == "raise_tax_harvest",
                    "fear_target": fear_target,
                    "in_combat_fear_phase": in_combat,
                    "supply_mode": supply_mode,
                    "retool_crossbows": can_retool,
                    "relocate_stockpile": can_relocate,
                    "payback_approved": payback_ok,
                    "effective_payback_months": effective_payback_months,
                    "payback_max_months": econ_cfg.payback_max_months,
                    "horizon_months": round(horizon_months, 2),
                    "payback_cap_ok": payback_cap_ok,
                    "horizon_covers_payback": horizon_covers_payback,
                    "payback_binding_axis": payback_binding_axis,
                    "payback_masked": payback_masked,
                    "post_payback_yield_months": post_payback_yield_months,
                    "wood_reserve_met": wood_ok,
                    "food_reserve_met": not food_low,
                    "eco_chain_depth": self.wits.eco_chain_depth,
                    "option_scores": MappingProxyType(
                        {
                            "build_weapon_workshops": round(workshop_score, 4),
                            "bank_gold_for_mercs": round(merc_score, 4),
                        }
                    ),
                }
            ),
            gates=tuple(gates),
        )

    def _score_military(
        self,
        seat_view: SeatView,
        ctx: DecisionContext,
        agg_roles: Mapping[str, float],
        agg_posture: Mapping[str, float],
        threat_cost_gold: float,
        home_threats: int,
        eff_f8: bool,
        eff_f10: bool,
        *,
        active_strategy: str = "",
        l0_win_prob: float = 0.55,
        l0_uncertainty: float = 0.30,
        home_crisis: bool = False,
        home_collapse: bool = False,
        assault_active: bool = False,
        lord_finish_active: bool = False,
        enemy_lord_hp_ratio: float | None = None,
        recall_mode: str = "none",
        recall_units_needed: int = 0,
        hostile_threat_power: float = 0.0,
        home_defense_power: float = 0.0,
        fallback_pref: str | None = None,
        ready_combat_units: int | None = None,
        standing_home_defense_gold: float | None = None,
        target_slot: int | None = None,
        home_risk_hp: float = 0.0,
        home_risk_score: float = 0.0,
        target_fort_index: float = 0.0,
        own_siege_count: int = 0,
        own_fast_raiders: int = 0,
        own_stealth_raiders: int = 0,
        exposed_worker_value: float = 0.0,
        raider_escape_safe: bool = False,
        siege_camp_detected: bool = False,
        siege_camp_threat: float = 0.0,
        siege_camp_alarm_radius: int = 91,
        siege_camp_engines: int = 0,
        siege_camp_escorts: int = 0,
        siege_camp_nearest_dist: int | None = None,
        ally_active_units: int = 0,
        ally_idle_units: int = 0,
        ally_effective_weight: float = 0.0,
    ) -> ScoredIntent:
        mil = self.pack.military
        eco = seat_view.own_economy
        gates: list[GateTrace] = []

        # 1. Balance-aware counter-adapted role scoring (Opus #3):
        # Never multiply `counter_ev` by tiny non-top pack affinities (which locked `sovereign`'s
        # 2.0 vs 0.35 permanently even at `counter_adaptation_weight=0.98`!). Combine a live-rules
        # matchup counter score with a bounded pack-identity bias scaled by enemy composition skew
        # so packs preserve distinct identities on calm/mixed openings while genuinely adapting to
        # concrete enemy armies (crossbows, macemen, slaves, horse archers, swordsmen, assassins, siege).
        aff = mil.role_affinity.as_mapping()
        eff_counter_w = mil.counter_adaptation_weight * self.wits.counter_adaptation_scale
        counter_matrix = role_counter_matrix_for_rules(ctx.rules)
        uniform_p = 1.0 / float(len(ROLE_NAMES))
        l1_skew = sum(abs(float(agg_roles.get(r, uniform_p)) - uniform_p) for r in ROLE_NAMES)
        comp_skew = min(1.0, max(0.0, l1_skew / (2.0 * (1.0 - uniform_p))))
        # Soft-saturating skew activation: uniform/unobserved starts keep pure pack identity,
        # while genuine skewed enemy armies (`comp_skew >= 0.45`, e.g. massed crossbows/macemen/
        # slaves/horse archers/assassins/siege) unlock full `eff_counter_w` counter-picking!
        skew_activation = min(1.0, comp_skew / 0.45)
        counter_strength = eff_counter_w * skew_activation

        role_scores: dict[str, float] = {}
        for role in ROLE_NAMES:
            if role == "stealth_strike" and not self.pack.has_ability("mil.assassins"):
                role_scores[role] = 0.0
                continue
            if role == "siege_breach" and not self.pack.has_ability("mil.siege"):
                role_scores[role] = 0.0
                continue
            counter_ev = sum(
                agg_roles.get(e_role, 0.0) * counter_matrix[role][e_role] for e_role in ROLE_NAMES
            )
            # Fixed schema max affinity (2.0) keeps each role's score strictly independent of
            # other roles' affinity perturbations (zero Jacobian cross-talk across author axes!)
            identity_bias = 0.22 * (float(aff[role]) / 2.0)
            counter_term = 1.0 + 2.60 * (counter_ev - 1.0) + identity_bias
            blended = (1.0 - counter_strength) * float(aff[role]) + counter_strength * counter_term
            if fallback_pref == "counter_raid" and role == "mobile_skirmish":
                blended += 0.15
            role_scores[role] = round(blended, 4)
        primary_role = max(ROLE_NAMES, key=lambda r: (role_scores[r], -ROLE_NAMES.index(r)))

        # 2. Deployment readiness & Deficit-based Defence Chest coverage gate:
        # Compute ready combat units and standing home defense value FIRST so a fully
        # armed castle never deadlocks in `build_defence_chest` when its standing garrison
        # already covers local threats. Early fragile seats (< 6 combat units) keep the
        # baseline 150g cushion so `defence_chest_coverage` remains sharp and monotonic.
        if ready_combat_units is None:
            ready_combat_units = sum(
                1 for u in seat_view.own_units if u.unit_type in COMBAT_UNIT_TYPES and u.health > 0
            )
        if standing_home_defense_gold is None:
            standing_home_defense_gold = _standing_home_defense_gold(seat_view, ctx.unit_gold_costs)
        standing_home_defense_gold = round(max(0.0, float(standing_home_defense_gold)), 2)
        uncovered_threat_gold = round(max(0.0, threat_cost_gold - standing_home_defense_gold), 2)
        if ready_combat_units < 6:
            required_chest = round(
                mil.defence_chest_coverage * max(150.0, uncovered_threat_gold), 2
            )
        else:
            required_chest = round(mil.defence_chest_coverage * uncovered_threat_gold, 2)
        chest_covered = eco.gold >= required_chest
        gates.append(
            GateTrace(
                gate_name="military.defence_chest",
                passed=chest_covered,
                reason=(
                    f"gold={eco.gold} vs chest={required_chest} "
                    f"(threat={threat_cost_gold:.1f}, standing_def={standing_home_defense_gold:.1f}, "
                    f"uncovered={uncovered_threat_gold:.1f})"
                ),
                provenance_kind="PROVEN",
                inputs={
                    "gold": eco.gold,
                    "required_chest": required_chest,
                    "threat_cost_gold": round(threat_cost_gold, 2),
                    "standing_home_defense_gold": standing_home_defense_gold,
                    "uncovered_threat_gold": uncovered_threat_gold,
                },
            )
        )

        # 3a. Deployment readiness: ONLY genuine combat units (`COMBAT_UNIT_TYPES`) with health > 0!
        # Already-ready combat troops can launch even with 0 idle peasants; civilians NEVER count.
        min_wave = max(1, int(ctx.min_ready_wave_units))
        deployment_ready = ready_combat_units >= min_wave
        gates.append(
            GateTrace(
                gate_name="military.deployment_readiness",
                passed=deployment_ready,
                reason=(
                    f"ready_combat_units={ready_combat_units} >= min={min_wave} "
                    f"(idle_peasants={eco.idle_peasants} never locks ready wave)"
                ),
                provenance_kind="PROVEN",
                inputs={
                    "ready_combat_units": ready_combat_units,
                    "min_ready_wave_units": min_wave,
                    "idle_peasants": eco.idle_peasants,
                },
            )
        )

        # 3b. Future recruitment reserve: strictly capped at attainable campfire capacity (<= 24)
        # and adjusted for critical job vacancies & promised recruits.
        effective_recruit_floor = min(mil.spare_peasant_raid_floor, CAMPFIRE_CAPACITY)
        recruit_reserve_fraction = round(effective_recruit_floor / float(CAMPFIRE_CAPACITY), 4)
        free_people_for_recruit = max(
            0,
            eco.idle_peasants
            - max(0, int(ctx.critical_job_vacancies))
            - max(0, int(ctx.promised_recruits)),
        )
        recruit_reserve_met = free_people_for_recruit >= effective_recruit_floor
        gates.append(
            GateTrace(
                gate_name="military.spare_peasant_raid_floor",
                passed=recruit_reserve_met,
                reason=(
                    f"free_people={free_people_for_recruit} vs "
                    f"effective_floor={effective_recruit_floor} "
                    f"(raw={mil.spare_peasant_raid_floor}, camp_cap={CAMPFIRE_CAPACITY})"
                ),
                provenance_kind="PROVEN",
                inputs={
                    "idle_peasants": eco.idle_peasants,
                    "free_people_for_recruit": free_people_for_recruit,
                    "floor": mil.spare_peasant_raid_floor,
                    "effective_recruit_floor": effective_recruit_floor,
                    "campfire_capacity": CAMPFIRE_CAPACITY,
                    "recruit_reserve_fraction": recruit_reserve_fraction,
                },
            )
        )

        # 4. Risk-quantile commit gate with launch vs sustain hysteresis, Lord-finish lock
        # (Opus P0 #1) & bounded late-game stalemate parity escalation (Opus #1):
        # - Launching a NEW assault requires `lcb >= LAUNCH_LCB_FLOOR` (`0.52`).
        # - An ALREADY-ACTIVE assault sustains down to `SUSTAIN_LCB_FLOOR` (`0.36`).
        # - An engaged Lord-finish push (enemy Lord `<= 0.35` HP with our troops on the Lord)
        #   stays committed unless wiped out (`< LORD_FINISH_MIN_UNITS`) or home keep collapses!
        # - Slow late-game parity escalation (`tick > 8000`, `ready_combat_units >= 12`,
        #   `l0_win_prob >= 0.44`, not in home crisis) gently breaks exact-parity stalemates
        #   without ever affecting early-game caution or pushing losing armies into suicide!
        parity_escalation_bonus = 0.0
        eff_uncertainty = l0_uncertainty
        if (
            not assault_active
            and not home_crisis
            and not siege_camp_detected
            and seat_view.tick > PARITY_ESCALATION_START_TICK
            and ready_combat_units >= PARITY_ESCALATION_MIN_UNITS
            and l0_win_prob >= PARITY_ESCALATION_MIN_WIN_PROB
        ):
            stalemate_progress = min(
                1.0,
                (seat_view.tick - PARITY_ESCALATION_START_TICK)
                / float(PARITY_ESCALATION_FULL_TICK - PARITY_ESCALATION_START_TICK),
            )
            fort_damp = (
                1.0 / (1.0 + 0.35 * max(0.0, target_fort_index - 3.0))
                if (target_fort_index >= 4.0 and own_siege_count <= 0)
                else 1.0
            )
            parity_escalation_bonus = round(
                PARITY_ESCALATION_MAX_BONUS * stalemate_progress * fort_damp, 4
            )
            eff_uncertainty = l0_uncertainty * (
                1.0 - PARITY_ESCALATION_UNCERTAINTY_DAMP * stalemate_progress * fort_damp
            )
        lcb_win_prob = min(
            0.95,
            l0_win_prob - (mil.risk_quantile - 0.5) * eff_uncertainty + parity_escalation_bonus,
        )
        lord_finish_wounded = (
            lord_finish_active
            and enemy_lord_hp_ratio is not None
            and 0.0 < enemy_lord_hp_ratio <= LORD_FINISH_ENEMY_HP_FRAC
        )
        if (
            lord_finish_wounded
            and not home_collapse
            and ready_combat_units >= LORD_FINISH_MIN_UNITS
        ):
            effective_lcb_floor = 0.0
            commit_attack_ok = True
        elif assault_active:
            effective_lcb_floor = SUSTAIN_LCB_FLOOR
            commit_attack_ok = lcb_win_prob >= SUSTAIN_LCB_FLOOR
        else:
            effective_lcb_floor = LAUNCH_LCB_FLOOR
            commit_attack_ok = lcb_win_prob >= LAUNCH_LCB_FLOOR
        gates.append(
            GateTrace(
                gate_name="military.risk_quantile",
                passed=commit_attack_ok,
                reason=(
                    f"lcb={lcb_win_prob:.3f} (p={l0_win_prob:.2f}, "
                    f"u={eff_uncertainty:.2f}, q={mil.risk_quantile:.2f}, "
                    f"esc={parity_escalation_bonus:.3f}) >= "
                    f"{effective_lcb_floor:.2f} "
                    f"(assault_active={assault_active}, lord_finish={lord_finish_active})"
                ),
                provenance_kind="ESTIMATE",
                inputs={
                    "risk_quantile": mil.risk_quantile,
                    "l0_win_prob": round(l0_win_prob, 4),
                    "l0_uncertainty": round(l0_uncertainty, 4),
                    "lcb_win_prob": round(lcb_win_prob, 4),
                    "parity_escalation_bonus": parity_escalation_bonus,
                    "target_slot": target_slot,
                    "home_risk_hp": round(home_risk_hp, 2),
                    "launch_lcb_floor": LAUNCH_LCB_FLOOR,
                    "sustain_lcb_floor": SUSTAIN_LCB_FLOOR,
                    "effective_lcb_floor": effective_lcb_floor,
                    "assault_active": assault_active,
                    "lord_finish_active": lord_finish_active,
                    "enemy_lord_hp_ratio": (
                        round(enemy_lord_hp_ratio, 4) if enemy_lord_hp_ratio is not None else None
                    ),
                },
            )
        )

        # 5. Multi-front split calculation (bounded by WitsProfile.multitask_squad_cap)
        raw_fronts = 1 + round(mil.multi_front_split_bias * max(0, ctx.open_front_targets - 1))
        squad_fronts = max(1, min(self.wits.multitask_squad_cap, raw_fronts))

        # 6. Lord sortie HP fraction gate (respects hard 0.35 critical floor AND authored minimum)
        lord_hp = seat_view.own_lord.health if seat_view.own_lord is not None else ctx.lord_max_hp
        lord_hp_frac = lord_hp / float(max(1, ctx.lord_max_hp))
        effective_lord_min = max(LORD_CRITICAL_HP_FRAC, mil.lord_sortie_min_hp_frac)
        lord_sortie_ok = home_threats > 0 and lord_hp_frac >= effective_lord_min
        lord_order = "lord_sortie" if lord_sortie_ok else "lord_hold_keep"
        gates.append(
            GateTrace(
                gate_name="military.lord_sortie",
                passed=lord_sortie_ok,
                reason=(
                    f"hp_frac={lord_hp_frac:.2f} vs min={effective_lord_min:.2f} "
                    f"(authored={mil.lord_sortie_min_hp_frac:.2f}, hard_floor={LORD_CRITICAL_HP_FRAC:.2f})"
                ),
                provenance_kind="PROVEN",
                inputs={
                    "lord_hp_frac": round(lord_hp_frac, 3),
                    "min_hp_frac": mil.lord_sortie_min_hp_frac,
                    "effective_min_hp_frac": effective_lord_min,
                },
            )
        )

        # Choose top military intent
        uncovered_mass_threat = (
            home_threats >= 4
            and not chest_covered
            and not lord_finish_active
            and not (assault_active and hostile_threat_power < home_defense_power)
        )

        # 7. Live-range Siege-Camp Alarm gate (Opus Wave 14 #3)
        if siege_camp_detected:
            gates.append(
                GateTrace(
                    gate_name="military.siege_camp_alarm",
                    passed=False,
                    reason=(
                        f"engines={siege_camp_engines}, escorts={siege_camp_escorts}, "
                        f"dist={siege_camp_nearest_dist} <= alarm_rad={siege_camp_alarm_radius}, "
                        f"threat={siege_camp_threat:.2f}"
                    ),
                    provenance_kind="PROVEN",
                    inputs={
                        "siege_camp_engines": siege_camp_engines,
                        "siege_camp_escorts": siege_camp_escorts,
                        "siege_camp_nearest_dist": siege_camp_nearest_dist,
                        "siege_camp_alarm_radius": siege_camp_alarm_radius,
                        "siege_camp_threat": siege_camp_threat,
                    },
                )
            )

        # 8. Decoupled Raid Permission `allow_raid` (Opus Wave 14 #2):
        # Evaluated from exposed worker value + raider escape safety + raiding personality,
        # completely independent of full-assault `commit_attack`!
        eff_strategy = active_strategy or self.pack.portfolio.primary_strategy
        is_raiding_personality = (
            self.pack.portfolio.primary_strategy == "mil.raid_race"
            or eff_strategy == "mil.raid_race"
            or max(
                float(aff.get("mobile_skirmish", 0.0)),
                float(aff.get("fire_raider", 0.0)),
                float(aff.get("stealth_strike", 0.0)),
            )
            >= 0.45
            or (eff_strategy != "mil.turtle_then_strike" and own_fast_raiders >= 6)
        )
        raider_pool = own_fast_raiders + own_stealth_raiders
        if home_crisis or uncovered_mass_threat:
            allow_raid = False
            raid_reason = "veto_home_crisis"
        elif siege_camp_detected:
            allow_raid = False
            raid_reason = "veto_siege_camp"
        elif not is_raiding_personality:
            allow_raid = False
            raid_reason = "non_raiding_personality"
        elif exposed_worker_value <= 0.0:
            allow_raid = False
            raid_reason = "no_exposed_workers"
        elif raider_pool < 3:
            allow_raid = False
            raid_reason = "insufficient_raiders"
        elif not raider_escape_safe:
            allow_raid = False
            raid_reason = "escape_unsafe"
        else:
            allow_raid = True
            raid_reason = "authorized_worker_raid"
        gates.append(
            GateTrace(
                gate_name="military.allow_raid",
                passed=allow_raid,
                reason=(
                    f"allow_raid={allow_raid} ({raid_reason}; exposed_val={exposed_worker_value:.2f}, "
                    f"fast={own_fast_raiders}, stealth={own_stealth_raiders}, "
                    f"escape_safe={raider_escape_safe})"
                ),
                provenance_kind="ESTIMATE",
                inputs={
                    "allow_raid": allow_raid,
                    "raid_reason": raid_reason,
                    "exposed_worker_value": round(exposed_worker_value, 2),
                    "own_fast_raiders": own_fast_raiders,
                    "own_stealth_raiders": own_stealth_raiders,
                    "raider_escape_safe": raider_escape_safe,
                    "is_raiding_personality": is_raiding_personality,
                },
            )
        )

        if home_crisis or uncovered_mass_threat:
            action = "emergency_home_defense"
            score = 1.65 if home_crisis else 1.45
        elif siege_camp_detected and not lord_finish_active:
            action = "anti_siege_sortie"
            score = 1.50
        elif (
            commit_attack_ok
            and deployment_ready
            and (
                chest_covered
                or ready_combat_units >= max(8, min_wave)
                or lord_finish_active
                or assault_active
            )
        ):
            # Ready wave launches regardless of idle campfire peasant count (never deadlocked!),
            # and an active assault / already-funded army sustains rather than stalling in
            # `build_defence_chest` when home is not in crisis.
            if squad_fronts >= 2:
                action = f"multi_front_strike:{primary_role}"
            else:
                action = f"focused_strike:{primary_role}"
            score = 1.10 + 0.20 * lcb_win_prob
        elif not chest_covered:
            action = "build_defence_chest"
            score = 1.05
        elif recruit_reserve_met:
            action = f"recruit_and_mass:{primary_role}"
            score = 0.88 + 0.15 * role_scores[primary_role]
        elif fallback_pref is not None:
            action = f"fallback_{fallback_pref}:{primary_role}"
            score = 0.74 + 0.10 * agg_posture.get("turtle", 0.2)
        else:
            action = f"hold_and_prepare:{primary_role}"
            score = 0.70 + 0.10 * agg_posture.get("turtle", 0.2)

        return ScoredIntent(
            domain="military",
            action=action,
            score=round(score, 4),
            params=MappingProxyType(
                {
                    "primary_role": primary_role,
                    "role_scores": MappingProxyType(role_scores),
                    "squad_fronts": squad_fronts,
                    "commit_attack": commit_attack_ok,
                    "allow_raid": allow_raid,
                    "raid_reason": raid_reason,
                    "exposed_worker_value": round(exposed_worker_value, 2),
                    "raider_escape_safe": raider_escape_safe,
                    "target_slot": target_slot,
                    "target_fort_index": round(target_fort_index, 3),
                    "home_risk_hp": round(home_risk_hp, 2),
                    "home_risk_score": round(home_risk_score, 4),
                    "parity_escalation_bonus": parity_escalation_bonus,
                    "assault_active": assault_active,
                    "lord_finish_active": lord_finish_active,
                    "lcb_win_prob": round(lcb_win_prob, 4),
                    "effective_lcb_floor": effective_lcb_floor,
                    "launch_lcb_floor": LAUNCH_LCB_FLOOR,
                    "sustain_lcb_floor": SUSTAIN_LCB_FLOOR,
                    "enemy_lord_hp_ratio": (
                        round(enemy_lord_hp_ratio, 4) if enemy_lord_hp_ratio is not None else None
                    ),
                    "recall_mode": recall_mode,
                    "recall_units_needed": recall_units_needed,
                    "home_collapse": home_collapse,
                    "defence_chest_met": chest_covered,
                    "required_chest": required_chest,
                    "standing_home_defense_gold": standing_home_defense_gold,
                    "uncovered_threat_gold": uncovered_threat_gold,
                    "deployment_ready": deployment_ready,
                    "ready_combat_units": ready_combat_units,
                    "raid_peasants_ready": recruit_reserve_met,
                    "recruit_reserve_met": recruit_reserve_met,
                    "effective_recruit_floor": effective_recruit_floor,
                    "campfire_capacity": CAMPFIRE_CAPACITY,
                    "free_people_for_recruit": free_people_for_recruit,
                    "recruit_reserve_fraction": recruit_reserve_fraction,
                    "lord_order": lord_order,
                    "home_crisis_active": home_crisis,
                    "siege_camp_detected": siege_camp_detected,
                    "siege_camp_threat": siege_camp_threat,
                    "siege_camp_alarm_radius": siege_camp_alarm_radius,
                    "siege_camp_engines": siege_camp_engines,
                    "siege_camp_escorts": siege_camp_escorts,
                    "siege_camp_nearest_dist": siege_camp_nearest_dist,
                    "ally_active_units": ally_active_units,
                    "ally_idle_units": ally_idle_units,
                    "ally_effective_weight": ally_effective_weight,
                    "f8_wave_read": eff_f8,
                    "f10_shot_foresight": eff_f10,
                }
            ),
            gates=tuple(gates),
        )

    def _score_castle(
        self,
        seat_view: SeatView,
        ctx: DecisionContext,
        home_threats: int,
        agg_posture: Mapping[str, float],
        *,
        fallback_pref: str | None = None,
    ) -> ScoredIntent:
        castle = self.pack.castle
        gates: list[GateTrace] = []

        norm_phase = normalize_castle_phase(ctx.current_castle_phase)
        cur_idx = PHASE_INDEX.get(norm_phase, 0)
        target_idx = PHASE_INDEX.get(castle.target_phase, 0)
        castle_progress = round(cur_idx / float(max(1, len(CASTLE_PHASES) - 1)), 4)
        # Wits castle planning depth caps non-essential late extensions on lower tiers
        eff_target_idx = min(target_idx, self.wits.castle_planning_depth)
        phase_wants_advance = cur_idx < eff_target_idx
        gates.append(
            GateTrace(
                gate_name="castle.target_phase",
                passed=phase_wants_advance,
                reason=(
                    f"current={ctx.current_castle_phase}->{norm_phase}({cur_idx}) "
                    f"vs target={castle.target_phase}({eff_target_idx})"
                ),
                provenance_kind=ctx.context_provenance,
                inputs={
                    "current_phase": ctx.current_castle_phase,
                    "normalized_phase": norm_phase,
                    "castle_progress": castle_progress,
                    "target_phase": castle.target_phase,
                    "effective_target_idx": eff_target_idx,
                },
            )
        )

        # Perimeter cap gate for full enclosure
        enclose_allowed = ctx.castle_perimeter_tiles <= castle.enclose_perimeter_max_tiles
        gates.append(
            GateTrace(
                gate_name="castle.enclose_perimeter",
                passed=enclose_allowed,
                reason=f"perimeter={ctx.castle_perimeter_tiles} <= max={castle.enclose_perimeter_max_tiles}",
                provenance_kind=ctx.context_provenance,
                inputs={
                    "perimeter": ctx.castle_perimeter_tiles,
                    "max_tiles": castle.enclose_perimeter_max_tiles,
                },
            )
        )

        # Score specific castle build options
        threat_mult = 1.0 + 0.15 * min(4, home_threats) + 0.25 * agg_posture.get("rush", 0.2)
        granary_score = (
            (0.95 if ctx.granary_exposed else 0.45) * castle.granary_ring_priority * threat_mult
        )
        fort_fb_bonus = 0.25 if fallback_pref == "fortify_keep" else 0.0
        moat_score = ctx.moat_base_roi * castle.moat_roi_multiplier + fort_fb_bonus
        tower_score = (
            ctx.tower_base_value * castle.tower_investment_bias * threat_mult + fort_fb_bonus
        )
        enclose_mult = (
            1.45
            if (
                phase_wants_advance and not ctx.granary_exposed and castle.target_phase == "ENCLOSE"
            )
            else (1.25 if phase_wants_advance else 0.40)
        )
        enclose_score = ctx.wall_base_value * enclose_mult if enclose_allowed else 0.0
        partial_wall_score = ctx.wall_base_value * 0.75 if not enclose_allowed else 0.35

        options = [
            ("build_granary_ring", granary_score),
            ("dig_moat", moat_score),
            ("build_and_man_tower", tower_score),
            ("enclose_castle", enclose_score),
            ("build_front_wall", partial_wall_score),
            ("hold_fortifications", 0.48 if not phase_wants_advance else 0.20),
        ]
        action, score = max(options, key=lambda item: (item[1], item[0]))

        return ScoredIntent(
            domain="castle",
            action=action,
            score=round(score, 4),
            params=MappingProxyType(
                {
                    "target_phase": castle.target_phase,
                    "normalized_castle_phase": norm_phase,
                    "castle_progress": castle_progress,
                    "phase_advance_wanted": phase_wants_advance,
                    "enclose_allowed": enclose_allowed,
                    "castle_planning_depth": self.wits.castle_planning_depth,
                    "option_scores": MappingProxyType({k: round(v, 4) for k, v in options}),
                }
            ),
            gates=tuple(gates),
        )

    def _score_team(
        self,
        seat_view: SeatView,
        ctx: DecisionContext,
        threat_cost_gold: float,
        *,
        fallback_pref: str | None = None,
        enemy_units: Sequence[Any] | None = None,
        ally_units: Sequence[Any] | None = None,
    ) -> ScoredIntent:
        team = self.pack.team
        eco = seat_view.own_economy
        has_allies = bool(seat_view.allies)
        gates: list[GateTrace] = [
            GateTrace(
                gate_name="team.has_allies",
                passed=has_allies,
                reason=f"allies={sorted(seat_view.allies)}",
                provenance_kind="PROVEN",
                inputs={"ally_count": len(seat_view.allies)},
            )
        ]

        if not has_allies:
            return ScoredIntent(
                domain="team",
                action="solo_no_ally",
                score=0.0,
                params=MappingProxyType({"tribute_gold": 0, "joint_target": None}),
                gates=tuple(gates),
            )

        # 1. Ally defense relief (strictly combat enemy units visible near ally keep)
        ally_threat_units = 0
        ally_lord_injured = False
        ally_lord_hp_ratio = 1.0
        if enemy_units is None:
            enemy_units = seat_view.visible_enemy_units()
        max_lord_hp = float(max(1, ctx.lord_max_hp))
        for ally_seat in seat_view.allies.values():
            if ally_seat.keep is not None:
                for eu in enemy_units:
                    if (
                        eu.unit_type in COMBAT_UNIT_TYPES
                        and eu.health > 0
                        and _chebyshev((eu.x, eu.y), ally_seat.keep) <= facts.THREAT_RADIUS * 2
                    ):
                        ally_threat_units += 1
            if ally_seat.lord_health is not None:
                hp_ratio = float(ally_seat.lord_health) / max_lord_hp
                ally_lord_hp_ratio = min(ally_lord_hp_ratio, hp_ratio)
                if hp_ratio < 0.75:
                    ally_lord_injured = True
        ally_threat_strength = min(
            1.5, ally_threat_units / 3.0 + (0.45 if ally_lord_injured else 0.0)
        )
        support_fb_def = 0.35 if fallback_pref == "support_ally" else 0.0
        support_fb_trib = 0.25 if fallback_pref == "support_ally" else 0.0
        defend_score = ally_threat_strength * team.ally_defense_priority + (
            support_fb_def if ally_threat_strength > 0.0 else 0.0
        )

        # 2. Surplus tribute share (strictly from public distress signals, NEVER hidden ally gold!)
        # Triggers whenever an ally is visibly distressed (active attack, enemy threat near keep,
        # wounded lord < 75% HP, depleted buildings <= 1, or explicit public tribute request)
        # AND our seat holds genuine gold surplus (`own_gold >= 300`, `tribute_gold >= 50`).
        surplus_gold = max(0.0, eco.gold - max(250.0, threat_cost_gold))
        tribute_gold = int(round(surplus_gold * team.tribute_surplus_share))
        ally_visibly_struggling = any(
            len(a.visible_buildings) <= 1 for a in seat_view.allies.values()
        )
        ally_distressed = (
            ctx.ally_tribute_requested
            or ctx.ally_under_attack
            or ally_threat_units > 0
            or ally_lord_injured
            or ally_visibly_struggling
        )
        ally_distress_urgency = ally_threat_strength
        if ctx.ally_under_attack:
            ally_distress_urgency = max(ally_distress_urgency, 0.75)
        if ally_visibly_struggling:
            ally_distress_urgency = max(ally_distress_urgency, 0.65)
        if ctx.ally_tribute_requested:
            ally_distress_urgency = max(ally_distress_urgency, 0.60)
        tribute_wanted = ally_distressed and eco.gold >= 300 and tribute_gold >= 50
        if tribute_wanted:
            base_tribute = (tribute_gold / 250.0) * (0.65 + team.tribute_surplus_share)
            tribute_score = min(
                3.5,
                base_tribute * (0.55 + 0.35 * team.ally_defense_priority)
                + ally_distress_urgency
                * team.ally_defense_priority
                * (1.25 * team.tribute_surplus_share)
                + support_fb_trib,
            )
        else:
            tribute_score = 0.0

        # 3. Joint strike with ally (strictly visible combat ally units engaging/approaching an enemy).
        # Select the enemy slot whose keep/visible combat units are CLOSEST to fighting/advancing
        # ally units (NEVER defaulting blindly to the lowest-numbered enemy slot!).
        ally_attacking_enemy: int | None = None
        if ally_units is None:
            ally_units = seat_view.visible_ally_units()
        enemy_anchors: dict[int, list[tuple[int, int]]] = {}
        for eslot in sorted(seat_view.enemies):
            eseat = seat_view.enemies[eslot]
            pts: list[tuple[int, int]] = []
            if eseat.keep is not None:
                pts.append(eseat.keep)
            for eu in enemy_units:
                if eu.owner == eslot and eu.unit_type in COMBAT_UNIT_TYPES and eu.health > 0:
                    pts.append((eu.x, eu.y))
            if pts:
                enemy_anchors[eslot] = pts

        living_allies = [
            au for au in ally_units if au.unit_type in COMBAT_UNIT_TYPES and au.health > 0
        ]
        if enemy_anchors and living_allies:
            fighting_allies = [au for au in living_allies if au.is_fighting]
            if fighting_allies:
                votes: dict[int, int] = {}
                min_dist_by_slot: dict[int, int] = {}
                for au in fighting_allies:
                    apos = (au.x, au.y)
                    best_eslot: int | None = None
                    best_key: tuple[int, int, int] | None = None
                    for eslot, pts in enemy_anchors.items():
                        d_any = min(_chebyshev(apos, pt) for pt in pts)
                        e_keep = seat_view.enemies[eslot].keep
                        d_keep = _chebyshev(apos, e_keep) if e_keep is not None else d_any
                        cand_key = (d_any, d_keep, eslot)
                        if best_key is None or cand_key < best_key:
                            best_key = cand_key
                            best_eslot = eslot
                    if best_eslot is not None and best_key is not None:
                        votes[best_eslot] = votes.get(best_eslot, 0) + 1
                        prev_d = min_dist_by_slot.get(best_eslot)
                        if prev_d is None or best_key[0] < prev_d:
                            min_dist_by_slot[best_eslot] = best_key[0]
                if votes:
                    ally_attacking_enemy = min(
                        votes,
                        key=lambda eslot: (-votes[eslot], min_dist_by_slot[eslot], eslot),
                    )
            else:
                adv_radius = facts.THREAT_RADIUS * 2
                adv_votes: dict[int, int] = {}
                adv_min_dist: dict[int, int] = {}
                for au in living_allies:
                    apos = (au.x, au.y)
                    best_eslot = None
                    best_d = adv_radius + 1
                    best_keep_d = adv_radius + 1
                    for eslot, pts in enemy_anchors.items():
                        e_keep = seat_view.enemies[eslot].keep
                        d_keep = _chebyshev(apos, e_keep) if e_keep is not None else adv_radius + 1
                        d_any = min(_chebyshev(apos, pt) for pt in pts)
                        if d_keep <= adv_radius or d_any <= facts.THREAT_RADIUS:
                            if best_eslot is None or (d_keep, d_any, eslot) < (
                                best_keep_d,
                                best_d,
                                best_eslot,
                            ):
                                best_eslot = eslot
                                best_d = d_any
                                best_keep_d = d_keep
                    if best_eslot is not None:
                        adv_votes[best_eslot] = adv_votes.get(best_eslot, 0) + 1
                        prev_d = adv_min_dist.get(best_eslot)
                        if prev_d is None or best_keep_d < prev_d:
                            adv_min_dist[best_eslot] = best_keep_d
                if adv_votes:
                    ally_attacking_enemy = min(
                        adv_votes,
                        key=lambda eslot: (-adv_votes[eslot], adv_min_dist[eslot], eslot),
                    )

        ally_critically_threatened = bool(ally_lord_hp_ratio < 0.50 or ally_threat_units >= 4)
        joint_bias_ok = team.joint_strike_bias >= JOINT_STRIKE_BIAS_THRESHOLD
        joint_authorized = ally_attacking_enemy is not None and (
            joint_bias_ok or ally_critically_threatened
        )
        joint_score = 0.85 * team.joint_strike_bias if ally_attacking_enemy is not None else 0.0
        exported_joint_target = ally_attacking_enemy if joint_authorized else None

        options = [
            ("defend_ally", defend_score),
            ("send_tribute", tribute_score),
            ("join_ally_strike", joint_score if joint_bias_ok else min(0.54, joint_score)),
            ("coordinate_passive", 0.55),
        ]
        action, score = max(options, key=lambda item: (item[1], item[0]))

        gates.append(
            GateTrace(
                gate_name="team.joint_strike",
                passed=joint_authorized,
                reason=(
                    f"bias={team.joint_strike_bias:.2f} vs threshold={JOINT_STRIKE_BIAS_THRESHOLD:.2f}, "
                    f"detected_enemy={ally_attacking_enemy}, exported={exported_joint_target}, "
                    f"ally_critical={ally_critically_threatened}"
                ),
                provenance_kind="PROVEN",
                inputs={
                    "joint_strike_bias": round(team.joint_strike_bias, 4),
                    "joint_strike_threshold": JOINT_STRIKE_BIAS_THRESHOLD,
                    "detected_target": ally_attacking_enemy,
                    "exported_joint_target": exported_joint_target,
                    "ally_critically_threatened": ally_critically_threatened,
                },
            )
        )
        gates.append(
            GateTrace(
                gate_name="team.tribute_surplus",
                passed=tribute_wanted,
                reason=f"surplus={surplus_gold:.0f}, share={team.tribute_surplus_share:.2f} -> {tribute_gold}g",
                provenance_kind=ctx.context_provenance,
                inputs={
                    "surplus_gold": surplus_gold,
                    "tribute_gold": tribute_gold,
                    "ally_tribute_requested": ctx.ally_tribute_requested,
                    "ally_under_attack": ctx.ally_under_attack or ally_threat_units > 0,
                    "ally_lord_hp_ratio": round(ally_lord_hp_ratio, 4),
                    "ally_threat_strength": round(ally_threat_strength, 3),
                },
            )
        )
        return ScoredIntent(
            domain="team",
            action=action,
            score=round(score, 4),
            params=MappingProxyType(
                {
                    "tribute_gold": tribute_gold if action == "send_tribute" else 0,
                    "joint_target": exported_joint_target,
                    "option_scores": MappingProxyType(
                        {
                            "defend_ally": round(defend_score, 4),
                            "send_tribute": round(tribute_score, 4),
                            "join_ally_strike": round(joint_score, 4),
                            "coordinate_passive": 0.55,
                        }
                    ),
                }
            ),
            gates=tuple(gates),
        )
