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
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from ai import facts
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
    schema_version: str = "selfaware-engine-bridge.v1"
    source_path: str | None = None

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


def load_engine_config(
    path: str | os.PathLike[str] | None = None,
) -> EngineBridgeConfig | None:
    """Load UCP3 `ucp/villagestudio/selfaware_engine_config.json` when present.

    Returns `None` if the bridge config file does not exist. Validates `fairness_profile`
    and `wits_tier` against the canonical profiles when enabled.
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

    enabled = bool(raw.get("enabled", True))
    if not enabled:
        return EngineBridgeConfig(
            enabled=False,
            schema_version=str(raw.get("schema_version", "selfaware-engine-bridge.v1")),
            source_path=str(cfg_path),
        )

    fairness_name = raw.get("fairness_profile")
    if fairness_name is not None:
        fairness_name = str(fairness_name)
        get_fairness_profile(fairness_name)

    wits_tier = raw.get("wits_tier")
    if wits_tier is not None:
        wits_tier = str(wits_tier)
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

    return EngineBridgeConfig(
        enabled=True,
        fairness_profile=fairness_name,
        wits_tier=wits_tier,
        decision_cadence_ticks=_opt_clamped_int(raw.get("decision_cadence_ticks"), 1, 120),
        lookahead_depth=_opt_clamped_int(raw.get("lookahead_depth"), 1, 4),
        multitask_squad_cap=_opt_clamped_int(raw.get("multitask_squad_cap"), 1, 16),
        counter_adaptation_scale=scale,
        telemetry_enabled=bool(raw.get("telemetry_enabled", True)),
        decision_trace=bool(raw.get("decision_trace", False)),
        snapshot_interval_ticks=_opt_clamped_int(raw.get("snapshot_interval_ticks"), 1, 800),
        balance_auto_probe=bool(raw.get("balance_auto_probe", True)),
        schema_version=str(raw.get("schema_version", "selfaware-engine-bridge.v1")),
        source_path=str(cfg_path),
    )


# Counter matrix: counter_table[own_role][enemy_role] -> effectiveness multiplier.
# Grounded in ai/catalog/tactics.json (`mil.counter_pick`) and OpenSHC damage tables.
ROLE_COUNTER_MATRIX: Mapping[str, Mapping[str, float]] = MappingProxyType(
    {
        "stealth_strike": MappingProxyType(
            {
                "stealth_strike": 1.0,
                "fire_raider": 1.1,
                "ranged_dps": 1.35,
                "heavy_melee": 1.45,
                "siege_breach": 1.55,
                "mobile_skirmish": 0.90,
            }
        ),
        "fire_raider": MappingProxyType(
            {
                "stealth_strike": 0.85,
                "fire_raider": 1.0,
                "ranged_dps": 0.70,
                "heavy_melee": 0.80,
                "siege_breach": 1.35,
                "mobile_skirmish": 0.75,
            }
        ),
        "ranged_dps": MappingProxyType(
            {
                "stealth_strike": 0.95,
                "fire_raider": 1.55,
                "ranged_dps": 1.0,
                "heavy_melee": 1.45,
                "siege_breach": 1.25,
                "mobile_skirmish": 1.15,
            }
        ),
        "heavy_melee": MappingProxyType(
            {
                "stealth_strike": 0.90,
                "fire_raider": 1.40,
                "ranged_dps": 1.35,
                "heavy_melee": 1.0,
                "siege_breach": 1.25,
                "mobile_skirmish": 1.05,
            }
        ),
        "siege_breach": MappingProxyType(
            {
                "stealth_strike": 0.65,
                "fire_raider": 0.85,
                "ranged_dps": 1.30,
                "heavy_melee": 1.10,
                "siege_breach": 1.0,
                "mobile_skirmish": 0.70,
            }
        ),
        "mobile_skirmish": MappingProxyType(
            {
                "stealth_strike": 1.25,
                "fire_raider": 1.45,
                "ranged_dps": 1.30,
                "heavy_melee": 0.95,
                "siege_breach": 1.40,
                "mobile_skirmish": 1.0,
            }
        ),
    }
)

PHASE_INDEX: Mapping[str, int] = MappingProxyType(
    {phase: idx for idx, phase in enumerate(CASTLE_PHASES)}
)


def _chebyshev(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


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
    critical_job_vacancies: int = 0
    promised_recruits: int = 0
    min_ready_wave_units: int = 1
    home_crisis_override: bool = False
    telemetry_enabled: bool = True
    balance_auto_probe: bool = True
    context_provenance: str = "ESTIMATE"

    def __post_init__(self) -> None:
        if self.context_provenance not in ("ESTIMATE", "UNKNOWN"):
            raise ValueError(
                "DecisionContext holds supplemental estimates and must carry 'ESTIMATE' or 'UNKNOWN' provenance"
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


@dataclass(frozen=True)
class GateTrace:
    """Structured audit entry for a single decision gate."""

    gate_name: str
    passed: bool
    reason: str
    provenance_kind: str
    inputs: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))


@dataclass(frozen=True)
class ScoredIntent:
    """Top chosen action and score in one decision domain."""

    domain: str
    action: str
    score: float
    params: Mapping[str, Any]
    gates: tuple[GateTrace, ...]


@dataclass(frozen=True)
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
                "tribute_gold": self.team_intent.params["tribute_gold"],
                "joint_target": self.team_intent.params["joint_target"],
            },
        }

    def to_domain_intents(
        self,
        snapshot: Any,
        *,
        valid_horizon_ticks: int = 50,
    ) -> tuple[Any, ...]:
        """Translate scored domain decisions into canonical `selfaware.domain.models.Intent` objects."""
        from selfaware.domain.models import Command, Intent, Resources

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
        valid_until = max(0, int(snapshot.tick) + max(1, int(valid_horizon_ticks)))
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


class MindState:
    """Per-seat stateful memory holding ConceptStore, Beliefs, and active portfolio ace."""

    def __init__(self, seat: int, pack: AIPackV2, *, load_epoch: int = 0) -> None:
        self.seat = int(seat)
        self.load_epoch = int(load_epoch)
        self.active_strategy: str = pack.portfolio.primary_strategy
        self.active_ace: str = pack.portfolio.aces[0].id
        self.last_switch_tick: int = 0
        self.store = ConceptStore(seat=self.seat, load_epoch=self.load_epoch)
        self.beliefs = SeatBeliefTracker(observer=self.seat, load_epoch=self.load_epoch)
        self._register_concepts()

    def _register_concepts(self) -> None:
        self.store.register_input("own_gold", kind="PROVEN")
        self.store.register_input("own_wood", kind="PROVEN")
        self.store.register_input("own_food", kind="PROVEN")
        self.store.register_input("own_popularity", kind="PROVEN")
        self.store.register_input("own_idle_peasants", kind="PROVEN")
        self.store.register_input("home_threat_count", kind="PROVEN")
        self.store.register_input("enemy_posture_summary", kind="ESTIMATE")
        self.store.register_input("enemy_role_summary", kind="ESTIMATE")
        self.store.register_input("f8_intel_available", kind="PROVEN")
        self.store.register_input("f10_rng_available", kind="PROVEN")

        self.store.register_concept(
            "threat_cost_gold",
            ("home_threat_count",),
            lambda deps, _t: int(deps["home_threat_count"].value or 0) * 65.0,
            kind="PROVEN",
        )
        self.store.register_concept(
            "net_pressure_score",
            ("home_threat_count", "enemy_posture_summary"),
            lambda deps, _t: (
                min(1.0, (deps["home_threat_count"].value or 0) / 10.0) * 0.6
                + float((deps["enemy_posture_summary"].value or {}).get("rush", 0.2)) * 0.25
                + float((deps["enemy_posture_summary"].value or {}).get("raid", 0.2)) * 0.15
            ),
            kind="ESTIMATE",
        )
        self.store.register_concept(
            "eco_slack_score",
            ("own_gold", "own_wood", "own_food", "threat_cost_gold"),
            lambda deps, _t: (
                max(
                    0.0,
                    float(deps["own_gold"].value or 0) - float(deps["threat_cost_gold"].value or 0),
                )
                / 600.0
                + min(1.0, float(deps["own_wood"].value or 0) / 80.0) * 0.3
                + min(1.0, float(deps["own_food"].value or 0) / 60.0) * 0.3
            ),
            kind="PROVEN",
        )

    def reset_for_epoch(self, load_epoch: int, pack: AIPackV2, *, tick: int = 0) -> None:
        self.load_epoch = int(load_epoch)
        self.active_strategy = pack.portfolio.primary_strategy
        self.active_ace = pack.portfolio.aces[0].id
        self.last_switch_tick = int(tick)
        self.store.begin_epoch(self.load_epoch, tick=tick)
        self.beliefs.reset(self.load_epoch)


class MindEngine:
    """Stateless evaluator pairing `AIPackV2` + `SeatView` + `MindState` -> `DecisionBundle`."""

    def __init__(
        self,
        pack: AIPackV2,
        *,
        engine_config: EngineBridgeConfig | str | os.PathLike[str] | None = None,
    ) -> None:
        self.pack = pack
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
    ) -> tuple[Any, ...]:
        """Register affordable intents from `bundle` into an existing `ActionLedger`.

        Respects `ledger.reserved` resources so already-committed gold/wood cannot be
        double-spent across domains.
        """
        intents = bundle.to_domain_intents(snapshot, valid_horizon_ticks=valid_horizon_ticks)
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

        # Count home threats and imminent keep attackers strictly from visible enemy units
        home_threats = 0
        imminent_keep_threats = 0
        enemy_home_threat_hp = 0
        own_home_defense_hp = 0
        if seat_view.home is not None:
            for u in seat_view.visible_enemy_units():
                dist_home = _chebyshev((u.x, u.y), seat_view.home)
                if dist_home <= facts.THREAT_RADIUS:
                    home_threats += 1
                    if u.unit_type not in (facts.PEASANT, facts.LORD):
                        enemy_home_threat_hp += max(1, u.health)
                        if dist_home <= facts.LORD_AT_HOME:
                            imminent_keep_threats += 1
            for own_u in seat_view.own_units:
                if (
                    own_u.unit_type not in (facts.PEASANT, facts.LORD)
                    and own_u.health > 0
                    and _chebyshev((own_u.x, own_u.y), seat_view.home) <= facts.THREAT_RADIUS
                ):
                    own_home_defense_hp += max(1, own_u.health)

        lord_hp = seat_view.own_lord.health if seat_view.own_lord is not None else ctx.lord_max_hp
        lord_hp_frac = lord_hp / float(max(1, ctx.lord_max_hp))

        # Derive combat-engagement state strictly from L0 SeatView (zero bypass!)
        active_fighting = any(
            u.fights is not None or u.state in FIGHTING_STATES for u in seat_view.own_units
        ) or any(fu.is_fighting for fu in seat_view.visible_enemy_units())

        # Derive estimated battle win probability & uncertainty strictly from L0 SeatView + beliefs
        own_combat_hp = sum(
            max(1, u.health)
            for u in seat_view.own_units
            if u.unit_type not in (facts.PEASANT, facts.LORD)
        )
        enemy_combat_hp = sum(
            max(1, fu.health)
            for fu in seat_view.visible_enemy_units()
            if fu.unit_type not in (facts.PEASANT, facts.LORD)
        )
        l0_win_prob = (own_combat_hp + 300.0) / float(own_combat_hp + enemy_combat_hp + 600.0)
        if eff_f8:
            # F8 computer-AI wave timing advantage strictly against eligible shc_ai seats
            l0_win_prob = min(0.95, l0_win_prob + 0.04)
        l0_uncertainty = 0.16 + 0.32 * (1.0 - avg_belief_coverage)
        if eff_f10:
            # F10 shot foresight narrows combat variance when explicitly enabled
            l0_uncertainty *= 0.55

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

        # 1. Portfolio / Ace switching with immediate home-crisis survival preemption + dwell
        home_crisis_reasons: list[str] = []
        if lord_hp_frac < LORD_CRITICAL_HP_FRAC:
            home_crisis_reasons.append("lord_hp_critical")
        if imminent_keep_threats > 0:
            home_crisis_reasons.append("imminent_keep_threat")
        if (
            home_threats >= 4
            and enemy_home_threat_hp > max(1, own_home_defense_hp) * 2
            and eco.gold < float(threat_cost_cv.value)
        ):
            home_crisis_reasons.append("overwhelming_home_assault")
        if ctx.home_crisis_override:
            home_crisis_reasons.append("explicit_crisis_override")
        home_crisis = bool(home_crisis_reasons)

        portfolio_intent, switched = self._score_portfolio(
            st,
            tick,
            agg_posture,
            home_threats,
            float(eco_slack_cv.value),
            eff_f8,
            eff_f10,
            home_crisis=home_crisis,
            home_crisis_reasons=tuple(home_crisis_reasons),
            lord_hp_frac=lord_hp_frac,
            imminent_keep_threats=imminent_keep_threats,
            ctx_provenance=ctx.context_provenance,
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
        )
        audit.extend(economy_intent.gates)

        # 3. Military domain
        military_intent = self._score_military(
            seat_view,
            ctx,
            agg_roles,
            agg_posture,
            float(threat_cost_cv.value),
            home_threats,
            eff_f8,
            eff_f10,
            l0_win_prob=l0_win_prob,
            l0_uncertainty=l0_uncertainty,
            home_crisis=home_crisis,
        )
        audit.extend(military_intent.gates)

        # 4. Castle domain
        castle_intent = self._score_castle(seat_view, ctx, home_threats, agg_posture)
        audit.extend(castle_intent.gates)

        # 5. Team domain
        team_intent = self._score_team(seat_view, ctx, float(threat_cost_cv.value))
        audit.extend(team_intent.gates)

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
        home_crisis: bool = False,
        home_crisis_reasons: tuple[str, ...] = (),
        lord_hp_frac: float = 1.0,
        imminent_keep_threats: int = 0,
        ctx_provenance: str = "ESTIMATE",
    ) -> tuple[ScoredIntent, bool]:
        port = self.pack.portfolio
        # Situational utility of each strategy (0..1.5)
        strat_fit = {
            "eco.growth_first": 0.65
            + 0.45 * agg_posture["eco_boom"]
            + 0.30 * agg_posture["turtle"]
            + 0.15 * min(1.0, eco_slack)
            - 0.35 * agg_posture["rush"],
            "mil.raid_race": 0.60
            + 0.50 * agg_posture["eco_boom"]
            + 0.35 * agg_posture["raid"]
            + (0.12 if eff_f8 else 0.0)
            - 0.25 * agg_posture["turtle"],
            "mil.turtle_then_strike": 0.58
            + 0.55 * agg_posture["rush"]
            + 0.35 * agg_posture["siege_mass"]
            + 0.08 * min(5, home_threats),
        }
        # Primary strategy carries an explicit identity prior bonus
        strat_fit[port.primary_strategy] += 0.22

        ace_scores: dict[str, tuple[float, str]] = {}
        for ace in port.aces:
            score = strat_fit.get(ace.strategy, 0.5) * ace.weight
            ace_scores[ace.id] = (round(score, 4), ace.strategy)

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
                    "home_crisis_preempted": home_crisis,
                    "home_crisis_reasons": home_crisis_reasons,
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
        in_combat = active_fighting or home_threats >= 3 or pressure >= 0.48
        can_dial_fear = self.pack.has_ability("eco.fear_factor_dial")
        fear_target = (
            econ_cfg.fear_factor_combat_target if in_combat else econ_cfg.fear_factor_eco_target
        )
        if not can_dial_fear:
            fear_target = 0
        gates.append(
            GateTrace(
                gate_name="economy.fear_factor",
                passed=can_dial_fear,
                reason=f"in_combat={in_combat}, target={fear_target}",
                provenance_kind="PROVEN" if (active_fighting or home_threats >= 3) else "ESTIMATE",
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
        use_weapon_workshops = econ_cfg.weapon_prod_vs_merc_bias >= 0.50 and self.pack.has_ability(
            "eco.weapon_chain"
        )
        supply_mode = "weapon_workshops" if use_weapon_workshops else "mercenary_gold"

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
            eco_bonus = 0.15 if active_strategy == "eco.growth_first" else 0.0
            depth_bonus = 0.05 * self.wits.eco_chain_depth
            if use_weapon_workshops:
                candidates.append(
                    (
                        "build_weapon_workshops",
                        0.85
                        + 0.35 * econ_cfg.weapon_prod_vs_merc_bias
                        + eco_bonus
                        + depth_bonus
                        + horizon_yield_bonus,
                    )
                )
            else:
                candidates.append(
                    (
                        "bank_gold_for_mercs",
                        0.85
                        + 0.35 * (1.0 - econ_cfg.weapon_prod_vs_merc_bias)
                        + eco_bonus
                        + depth_bonus
                        + horizon_yield_bonus,
                    )
                )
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
                    "fear_target": fear_target,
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
        l0_win_prob: float = 0.55,
        l0_uncertainty: float = 0.30,
        home_crisis: bool = False,
    ) -> ScoredIntent:
        mil = self.pack.military
        eco = seat_view.own_economy
        gates: list[GateTrace] = []

        # 1. Counter-adapted role scoring (affinity + weighted Bayesian counter score)
        aff = mil.role_affinity.as_mapping()
        eff_counter_w = mil.counter_adaptation_weight * self.wits.counter_adaptation_scale
        role_scores: dict[str, float] = {}
        for role in ROLE_NAMES:
            if role == "stealth_strike" and not self.pack.has_ability("mil.assassins"):
                role_scores[role] = 0.0
                continue
            if role == "siege_breach" and not self.pack.has_ability("mil.siege"):
                role_scores[role] = 0.0
                continue
            counter_ev = sum(
                agg_roles.get(e_role, 0.0) * ROLE_COUNTER_MATRIX[role][e_role]
                for e_role in ROLE_NAMES
            )
            blended = (1.0 - eff_counter_w) * aff[role] + eff_counter_w * (aff[role] * counter_ev)
            role_scores[role] = round(blended, 4)
        primary_role = max(ROLE_NAMES, key=lambda r: (role_scores[r], -ROLE_NAMES.index(r)))

        # 2. Defence chest coverage gate
        required_chest = round(mil.defence_chest_coverage * max(150.0, threat_cost_gold), 2)
        chest_covered = eco.gold >= required_chest
        gates.append(
            GateTrace(
                gate_name="military.defence_chest",
                passed=chest_covered,
                reason=f"gold={eco.gold} vs chest={required_chest}",
                provenance_kind="PROVEN",
                inputs={"gold": eco.gold, "required_chest": required_chest},
            )
        )

        # 3a. Deployment readiness: ALREADY-READY combat troops can launch even with 0 idle peasants!
        ready_combat_units = sum(
            1
            for u in seat_view.own_units
            if u.unit_type not in (facts.PEASANT, facts.LORD) and u.health > 0
        )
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

        # 4. Risk-quantile commit gate (strictly from L0 SeatView win prob & belief uncertainty)
        # Conservative lower confidence bound on win probability:
        # lcb = p_win - (risk_quantile - 0.5) * uncertainty
        lcb_win_prob = l0_win_prob - (mil.risk_quantile - 0.5) * l0_uncertainty
        commit_attack_ok = lcb_win_prob >= 0.52
        gates.append(
            GateTrace(
                gate_name="military.risk_quantile",
                passed=commit_attack_ok,
                reason=(
                    f"lcb={lcb_win_prob:.3f} (p={l0_win_prob:.2f}, "
                    f"u={l0_uncertainty:.2f}, q={mil.risk_quantile:.2f}) >= 0.52"
                ),
                provenance_kind="ESTIMATE",
                inputs={
                    "risk_quantile": mil.risk_quantile,
                    "l0_win_prob": round(l0_win_prob, 4),
                    "l0_uncertainty": round(l0_uncertainty, 4),
                    "lcb_win_prob": round(lcb_win_prob, 4),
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
        if home_crisis or (home_threats >= 4 and not chest_covered):
            action = "emergency_home_defense"
            score = 1.65 if home_crisis else 1.45
        elif not chest_covered:
            action = "build_defence_chest"
            score = 1.05
        elif commit_attack_ok and deployment_ready:
            # Ready wave launches regardless of idle campfire peasant count (never deadlocked!).
            if squad_fronts >= 2:
                action = f"multi_front_strike:{primary_role}"
            else:
                action = f"focused_strike:{primary_role}"
            score = 1.10 + 0.20 * lcb_win_prob
        elif recruit_reserve_met:
            action = f"recruit_and_mass:{primary_role}"
            score = 0.88 + 0.15 * role_scores[primary_role]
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
                    "defence_chest_met": chest_covered,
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
    ) -> ScoredIntent:
        castle = self.pack.castle
        gates: list[GateTrace] = []

        cur_idx = PHASE_INDEX.get(ctx.current_castle_phase, 0)
        target_idx = PHASE_INDEX.get(castle.target_phase, 0)
        # Wits castle planning depth caps non-essential late extensions on lower tiers
        eff_target_idx = min(target_idx, self.wits.castle_planning_depth)
        phase_wants_advance = cur_idx < eff_target_idx
        gates.append(
            GateTrace(
                gate_name="castle.target_phase",
                passed=phase_wants_advance,
                reason=f"current={ctx.current_castle_phase}({cur_idx}) vs target={castle.target_phase}({eff_target_idx})",
                provenance_kind=ctx.context_provenance,
                inputs={
                    "current_phase": ctx.current_castle_phase,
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
        moat_score = ctx.moat_base_roi * castle.moat_roi_multiplier
        tower_score = ctx.tower_base_value * castle.tower_investment_bias * threat_mult
        enclose_score = (
            ctx.wall_base_value * (1.25 if phase_wants_advance else 0.40)
            if enclose_allowed
            else 0.0
        )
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
                params=MappingProxyType({"tribute_gold": 0}),
                gates=tuple(gates),
            )

        # 1. Ally defense relief (derived strictly from L0 SeatView visible threats near ally keep)
        ally_threat_units = 0
        ally_lord_injured = False
        enemy_units = seat_view.visible_enemy_units()
        for ally_seat in seat_view.allies.values():
            if ally_seat.keep is not None:
                for eu in enemy_units:
                    if (
                        eu.unit_type not in (facts.PEASANT, facts.LORD)
                        and _chebyshev((eu.x, eu.y), ally_seat.keep) <= facts.THREAT_RADIUS * 2
                    ):
                        ally_threat_units += 1
            if ally_seat.lord_health is not None and ally_seat.lord_health < int(
                0.75 * ctx.lord_max_hp
            ):
                ally_lord_injured = True
        ally_threat_strength = min(
            1.5, ally_threat_units / 3.0 + (0.45 if ally_lord_injured else 0.0)
        )
        defend_score = ally_threat_strength * team.ally_defense_priority

        # 2. Surplus tribute share (strictly from public ally request signal or visible poverty, NEVER hidden ally gold!)
        surplus_gold = max(0.0, eco.gold - max(250.0, threat_cost_gold))
        tribute_gold = int(round(surplus_gold * team.tribute_surplus_share))
        ally_visibly_struggling = any(
            len(a.visible_buildings) <= 1 for a in seat_view.allies.values()
        )
        tribute_wanted = (
            ctx.ally_tribute_requested or ally_visibly_struggling
        ) and tribute_gold >= 50
        tribute_score = (
            min(1.8, (tribute_gold / 250.0) * (1.0 + team.tribute_surplus_share))
            if tribute_wanted
            else 0.0
        )

        # 3. Joint strike with ally (derived strictly from visible ally units engaging/approaching an enemy)
        ally_attacking_enemy: int | None = None
        ally_units = seat_view.visible_ally_units()
        for enemy_slot in sorted(seat_view.enemies):
            enemy_seat = seat_view.enemies[enemy_slot]
            if enemy_seat.keep is None:
                continue
            for au in ally_units:
                if au.unit_type in (facts.PEASANT, facts.LORD):
                    continue
                if (
                    au.is_fighting
                    or _chebyshev((au.x, au.y), enemy_seat.keep) <= facts.THREAT_RADIUS * 2
                ):
                    ally_attacking_enemy = enemy_slot
                    break
            if ally_attacking_enemy is not None:
                break
        joint_score = 0.85 * team.joint_strike_bias if ally_attacking_enemy is not None else 0.0

        options = [
            ("defend_ally", defend_score),
            ("send_tribute", tribute_score),
            ("join_ally_strike", joint_score),
            ("coordinate_passive", 0.55),
        ]
        action, score = max(options, key=lambda item: (item[1], item[0]))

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
                    "joint_target": ally_attacking_enemy,
                    "option_scores": MappingProxyType({k: round(v, 4) for k, v in options}),
                }
            ),
            gates=tuple(gates),
        )
