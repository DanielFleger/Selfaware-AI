"""10-Axis Human Strategy Authoring Format (`strategy-author.v1`) Compiler & Orthogonality Suite.

Implements Doctrine Section 9.2 (Order #14):
- Keeps the strict `ai-pack.v2.schema.json` contract 100% untouched (zero extra keys
  inserted into v2!).
- Validates `AuthorSpec` fail-closed: exact schema identifier, shipped template,
  10 bounded sliders `0..100`, validated fallback enum, optional validated v2 overrides,
  and strict rejection of any unknown key or unimplemented behavior.
- Compiles all 10 sliders via Section 9.2 formulas into BOTH:
    1. A strictly schema-valid `AIPackV2` (`validate_pack(pack_v2.to_dict())` passes), AND
    2. A separate immutable `operation_policy` dict carrying continuous policy semantics
       beyond v2 (harassment delay penalty, exact exponential horizon, procurement preference,
       reserve demand quantile, maneuver bid, breach/fortification biases, downside quantile,
       extra-front value threshold, team relief weight / donation cap, and fallback directive).
- Generates 3 deterministic human-readable scenario traces (`0k_low_cash_opening`,
  `3k_contested_midgame`, `2v2_ally_in_distress`) executed via `MindEngine` on strict L0
  `SeatView` fixtures.
- Computes the 10x10 single-axis perturbation orthogonality Jacobian (`±delta`) verifying
  every axis produces a distinct non-zero behavioral delta and flagging collinear pairs
  (`|r| > 0.70`).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from types import MappingProxyType
from typing import Any

from ai import facts
from ai.mind.decision import (
    CAMPFIRE_CAPACITY,
    FALLBACK_DIRECTIVES,
    LORD_CRITICAL_HP_FRAC,
    DecisionContext,
    EngineBridgeConfig,
    MindEngine,
)
from ai.mind.profile import (
    CASTLE_PHASES,
    LEAF_SPECS_BY_PATH,
    AIPackV2,
    PackValidationError,
    check_pack_fairness_conflicts,
    load_all_personalities,
    set_pack_leaf,
    validate_pack,
)
from ai.observe.seat_view import build_seat_view

AUTHOR_SCHEMA_VERSION = "strategy-author.v1"
OPERATION_POLICY_SCHEMA_VERSION = "astra-operation-policy.v1"

AUTHOR_AXES: tuple[str, ...] = (
    "tempo",
    "investment",
    "supply",
    "recovery",
    "mobility",
    "breach",
    "fortification",
    "commitment",
    "fronts",
    "support",
)

VALID_TEMPLATES: tuple[str, ...] = (
    "assassin_raider",
    "eco_boomer",
    "siege_fortress",
    "sovereign",
    "quartermaster",
)

VALID_FALLBACKS: tuple[str, ...] = (
    "deny_replacements",
    "stabilize_economy",
    "fortify_keep",
    "counter_raid",
    "support_ally",
)

DESCRIPTOR_NAMES: tuple[str, ...] = (
    "tempo_exploitation",
    "investment_payback",
    "supply_integration",
    "recovery_cover",
    "mobility_reassignment",
    "breach_demolition_share",
    "fortification_fixed_share",
    "commitment_marginal_take",
    "fronts_effective_count",
    "support_partner_share",
)

COLLINEARITY_THRESHOLD = 0.70

# Realistic SHC runtime thresholds for honest dead-knob detection (Opus Authoring #4 & #5).
_MIN_REAL_CASTLE_PERIMETER = 80
_TYPICAL_ENCLOSE_PERIMETER_MIN = 110
_MIN_REALISTIC_MIDGAME_PAYBACK_MONTHS = 5.0
_MIN_WORKSHOP_PAYBACK_MONTHS = 10.0

# Knobs that are parsed in v2/bridge schemas but do not yet drive a live runtime executor.
UNIMPLEMENTED_RUNTIME_KNOBS: Mapping[str, str] = MappingProxyType(
    {
        "economy.relocate_stockpile": (
            "relocate_stockpile=True has no live stockpile tear-down/relocation executor in "
            "ai/run.py (stockpile_move_gain_gold defaults to 0.0 in live play)."
        ),
        "lookahead_depth": (
            "lookahead_depth is recorded in WitsProfile/audit traces only and does not drive "
            "multi-ply lookahead search in MindEngine or ai/run.py."
        ),
    }
)

# Clean built-in scaffold presets for all 5 shipped templates (`VALID_TEMPLATES`) so untouched
# scaffolds pass `--strict` validation cleanly with zero dead/shadowed/unimplemented knobs.
TEMPLATE_FALLBACKS: Mapping[str, str] = MappingProxyType(
    {
        "assassin_raider": "deny_replacements",
        "eco_boomer": "stabilize_economy",
        "siege_fortress": "fortify_keep",
        "sovereign": "counter_raid",
        "quartermaster": "support_ally",
    }
)

_AUTHOR_REQUIRED_KEYS = frozenset({"schema", "template", "name", "axes", "fallback"})
_AUTHOR_ALLOWED_KEYS = _AUTHOR_REQUIRED_KEYS | frozenset({"overrides", "id"})
_AXES_REQUIRED_KEYS = frozenset(AUTHOR_AXES)
_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")


class AuthorValidationError(ValueError):
    """Raised fail-closed when a `strategy-author.v1` specification is invalid."""

    def __init__(self, errors: Sequence[str]) -> None:
        self.errors = tuple(errors)
        super().__init__("Invalid strategy-author.v1 spec:\n  - " + "\n  - ".join(self.errors))


def _safe_sort_keys(keys: Any) -> list[Any]:
    """Deterministically sort arbitrary untrusted dict keys without raising `TypeError`."""
    return sorted(keys, key=lambda k: (type(k).__name__, repr(k)))


def _safe_to_float(val: Any) -> tuple[float | None, str | None]:
    """Convert numeric input to finite float without leaking `OverflowError`/`TypeError`."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None, f"must be a number, got {type(val).__name__}"
    try:
        fv = float(val)
    except (OverflowError, TypeError, ValueError) as exc:
        return None, f"numeric conversion failed ({type(exc).__name__}: {exc})"
    if not math.isfinite(fv):
        return None, f"value {fv!r} must be finite"
    return fv, None


def _canonical_fingerprint(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _freeze_mapping(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return MappingProxyType({str(k): _freeze_mapping(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return tuple(_freeze_mapping(v) for v in obj)
    return obj


def _unfreeze(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {str(k): _unfreeze(v) for k, v in obj.items()}
    if isinstance(obj, tuple):
        return [_unfreeze(v) for v in obj]
    return obj


def _slugify_pack_id(name: str, template: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not slug or not slug[0].isalpha():
        slug = f"p_{slug}" if slug else f"{template}_custom"
    if len(slug) < 2:
        slug = f"{slug}_ai"
    return slug[:32]


@dataclass(frozen=True)
class AuthorSpec:
    """Validated 10-axis human strategy authoring specification (`strategy-author.v1`)."""

    schema: str
    template: str
    name: str
    axes: Mapping[str, float]
    fallback: str
    overrides: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    pack_id: str | None = None

    def __post_init__(self) -> None:
        errors = _validate_author_fields(
            schema=self.schema,
            template=self.template,
            name=self.name,
            axes=self.axes,
            fallback=self.fallback,
            overrides=self.overrides,
            pack_id=self.pack_id,
        )
        if errors:
            raise AuthorValidationError(errors)
        frozen_axes = MappingProxyType({k: float(self.axes[k]) for k in AUTHOR_AXES})
        frozen_overrides = _freeze_mapping(dict(self.overrides))
        object.__setattr__(self, "axes", frozen_axes)
        object.__setattr__(self, "overrides", frozen_overrides)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> AuthorSpec:
        """Strictly parse and fail-closed validate a JSON dict against `strategy-author.v1`."""
        if not isinstance(raw, Mapping):
            raise AuthorValidationError(["Author spec root must be a JSON object"])
        raw_keys = list(raw.keys())
        non_str = [k for k in raw_keys if not isinstance(k, str)]
        if non_str:
            raise AuthorValidationError(
                [
                    "Author spec root keys must be strings; got non-string keys: "
                    f"{_safe_sort_keys(non_str)}"
                ]
            )
        keys = frozenset(raw_keys)
        missing = _safe_sort_keys(_AUTHOR_REQUIRED_KEYS - keys)
        extra = _safe_sort_keys(keys - _AUTHOR_ALLOWED_KEYS)
        if missing or extra:
            errs: list[str] = []
            if missing:
                errs.append(f"Missing required keys: {missing}")
            if extra:
                errs.append(f"Unknown/unimplemented keys rejected fail-closed: {extra}")
            raise AuthorValidationError(errs)

        overrides_raw = raw.get("overrides", {})
        if not isinstance(overrides_raw, Mapping):
            raise AuthorValidationError(["overrides must be a JSON object mapping dotted v2 paths"])

        return cls(
            schema=raw["schema"],
            template=raw["template"],
            name=raw["name"],
            axes=raw["axes"],
            fallback=raw["fallback"],
            overrides=overrides_raw,
            pack_id=raw.get("id"),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "schema": self.schema,
            "template": self.template,
            "name": self.name,
            "axes": {k: self.axes[k] for k in AUTHOR_AXES},
            "fallback": self.fallback,
        }
        if self.overrides:
            out["overrides"] = _unfreeze(self.overrides)
        if self.pack_id is not None:
            out["id"] = self.pack_id
        return out


def _validate_author_fields(
    *,
    schema: Any,
    template: Any,
    name: Any,
    axes: Any,
    fallback: Any,
    overrides: Any,
    pack_id: Any,
) -> list[str]:
    errors: list[str] = []
    if schema != AUTHOR_SCHEMA_VERSION:
        errors.append(f"schema must be {AUTHOR_SCHEMA_VERSION!r}, got {schema!r}")
    if not isinstance(template, str) or template not in VALID_TEMPLATES:
        errors.append(f"template={template!r} not in shipped personalities {VALID_TEMPLATES}")
    if not isinstance(name, str) or not (1 <= len(name.strip()) <= 64):
        errors.append(f"name={name!r} must be a non-empty string of length 1..64")
    if not isinstance(fallback, str) or fallback not in VALID_FALLBACKS:
        errors.append(f"fallback={fallback!r} not in validated fallbacks {VALID_FALLBACKS}")
    if pack_id is not None:
        if not isinstance(pack_id, str) or not _ID_RE.match(pack_id):
            errors.append(f"id={pack_id!r} must match ^[a-z][a-z0-9_-]{{1,31}}$")

    if not isinstance(axes, Mapping):
        errors.append("axes must be a mapping of all 10 authoring sliders (0..100)")
    else:
        raw_axis_keys = list(axes.keys())
        non_str_axes = [k for k in raw_axis_keys if not isinstance(k, str)]
        if non_str_axes:
            errors.append(
                f"axes keys must be strings; got non-string keys: {_safe_sort_keys(non_str_axes)}"
            )
        axis_keys = frozenset(k for k in raw_axis_keys if isinstance(k, str))
        missing_axes = _safe_sort_keys(_AXES_REQUIRED_KEYS - axis_keys)
        extra_axes = _safe_sort_keys(axis_keys - _AXES_REQUIRED_KEYS)
        if missing_axes:
            errors.append(f"axes missing required sliders: {missing_axes}")
        if extra_axes:
            errors.append(f"axes has unknown sliders rejected fail-closed: {extra_axes}")
        for k in AUTHOR_AXES:
            if k not in axes:
                continue
            v = axes[k]
            fv, err_msg = _safe_to_float(v)
            if err_msg is not None or fv is None:
                errors.append(f"axes.{k} {err_msg} (expected number in [0, 100])")
                continue
            if not (0.0 <= fv <= 100.0):
                errors.append(f"axes.{k}={fv} out of valid range [0, 100]")

    if not isinstance(overrides, Mapping):
        errors.append("overrides must be a mapping")
    else:
        for path in _safe_sort_keys(overrides.keys()):
            if not isinstance(path, str) or path not in LEAF_SPECS_BY_PATH:
                errors.append(
                    f"overrides.{path!r} is not a recognized ai-pack.v2 leaf path (rejected fail-closed)"
                )
                continue
            val = overrides[path]
            spec = LEAF_SPECS_BY_PATH[path]
            if spec.kind in ("int", "float"):
                fv, err_msg = _safe_to_float(val)
                if err_msg is not None or fv is None:
                    errors.append(f"overrides.{path} {err_msg}")
    return errors


@dataclass(frozen=True)
class ScenarioTrace:
    """Deterministic human-readable trace showing exact decision impact on one fixture."""

    scenario_id: str
    title: str
    summary: str
    decisions: Mapping[str, Any]


@dataclass(frozen=True)
class CompiledAuthorResult:
    """Output of compiling a `strategy-author.v1` spec into v2 pack + operation policy."""

    pack_v2: AIPackV2
    operation_policy: Mapping[str, Any]
    pack_fingerprint: str
    policy_fingerprint: str
    scenario_traces: tuple[ScenarioTrace, ...]
    spec: AuthorSpec | None = None


def default_axes_for_template(template_id: str) -> dict[str, float]:
    """Project a shipped v2 personality onto baseline `0..100` 10-axis coordinates."""
    if template_id not in VALID_TEMPLATES:
        raise AuthorValidationError(
            [f"template={template_id!r} not in shipped personalities {VALID_TEMPLATES}"]
        )
    pack = load_all_personalities()[template_id]

    def _clamp100(val: float) -> float:
        return round(max(0.0, min(100.0, val)), 2)

    # Inverse projections aligned with Section 9.2 formulas.
    # Enforce realistic authoring baseline floors so untouched template scaffolds compile cleanly
    # with zero dead/shadowed knobs (`payback >= 5m`, or `>= 10m` when workshop-biased).
    u_tempo = (4800.0 - float(pack.portfolio.min_phase_dwell_ticks)) / 4400.0
    raw_eff_payback = min(
        float(pack.economy.payback_max_months),
        pack.economy.growth_horizon_ticks / float(facts.MONTH_TICKS),
    )
    min_author_payback = (
        _MIN_WORKSHOP_PAYBACK_MONTHS
        if float(pack.economy.weapon_prod_vs_merc_bias) >= 0.50
        else _MIN_REALISTIC_MIDGAME_PAYBACK_MONTHS
    )
    eff_payback = max(min_author_payback, raw_eff_payback)
    u_investment = math.log(max(4.0, min(36.0, eff_payback)) / 4.0) / math.log(9.0)
    u_supply = float(pack.economy.weapon_prod_vs_merc_bias)
    u_recovery = 0.5 * (
        (float(pack.economy.wood_reserve_months) - 0.25) / 2.75
        + (float(pack.economy.food_reserve_units) - 10.0) / 110.0
    )
    u_mobility = (float(pack.military.role_affinity.mobile_skirmish) - 0.30) / 1.70
    u_breach = 0.5 * (
        (float(pack.military.role_affinity.siege_breach) - 0.30) / 1.70
        + (2.00 - float(pack.military.role_affinity.stealth_strike)) / 1.70
    )
    u_fort = 0.5 * (
        float(pack.castle.tower_investment_bias) / 2.0
        + (float(pack.castle.moat_roi_multiplier) - 0.20) / 2.30
    )
    u_commit = (0.90 - float(pack.military.risk_quantile)) / 0.35
    u_fronts = float(pack.military.multi_front_split_bias)
    u_support = 0.5 * (
        (float(pack.team.ally_defense_priority) - 0.50) / 1.50
        + float(pack.team.tribute_surplus_share) / 0.60
    )

    def _clamp100_ceil(val: float) -> float:
        return round(max(0.0, min(100.0, math.ceil(val * 100.0 - 1e-9) / 100.0)), 2)

    return {
        "tempo": _clamp100(100.0 * u_tempo),
        "investment": _clamp100_ceil(100.0 * u_investment),
        "supply": _clamp100(100.0 * u_supply),
        "recovery": _clamp100(100.0 * u_recovery),
        "mobility": _clamp100(100.0 * u_mobility),
        "breach": _clamp100(100.0 * u_breach),
        "fortification": _clamp100(100.0 * u_fort),
        "commitment": _clamp100(100.0 * u_commit),
        "fronts": _clamp100(100.0 * u_fronts),
        "support": _clamp100(100.0 * u_support),
    }


def _compile_v2_and_policy(
    spec: AuthorSpec,
    *,
    templates: Mapping[str, AIPackV2] | None = None,
) -> tuple[AIPackV2, dict[str, Any]]:
    packs = templates if templates is not None else load_all_personalities()
    base_pack = packs[spec.template]
    raw = copy.deepcopy(base_pack.to_dict())

    u = {k: float(spec.axes[k]) / 100.0 for k in AUTHOR_AXES}

    # Identity metadata (keeps strict v2 schema untouched)
    raw["id"] = (
        spec.pack_id if spec.pack_id is not None else _slugify_pack_id(spec.name, spec.template)
    )
    raw["name"] = spec.name.strip()[:64]

    # Axis 1: Tempo (prepare -> pressure)
    harassment_delay_penalty = round(0.25 * u["tempo"], 6)
    dwell_ticks = max(200, min(4800, int(round(4800.0 - 4400.0 * u["tempo"]))))
    switch_hyst = round(max(0.05, min(0.50, 0.45 - 0.38 * u["tempo"])), 4)
    raw["portfolio"]["min_phase_dwell_ticks"] = dwell_ticks
    raw["portfolio"]["switch_hysteresis"] = switch_hyst
    # Modulate raid vs patience ace weights strictly via tempo
    for ace in raw["portfolio"]["aces"]:
        if ace["strategy"] == "mil.raid_race":
            ace["weight"] = round(max(0.1, min(2.0, 0.40 + 1.50 * u["tempo"])), 4)
        elif ace["strategy"] == "eco.growth_first":
            ace["weight"] = round(max(0.1, min(2.0, 1.80 - 1.10 * u["tempo"])), 4)
        elif ace["strategy"] == "mil.turtle_then_strike":
            ace["weight"] = round(max(0.1, min(2.0, 1.60 - 0.90 * u["tempo"])), 4)

    # Axis 2: Investment (liquid -> long payback): 4 * 9^u months.
    # Align `payback_months` (floor) and `growth_horizon_ticks` (>= payback_months * MONTH_TICKS)
    # so rounding never causes `growth_horizon_ticks` to silently shadow `payback_max_months`.
    eff_horizon_months = 4.0 * (9.0 ** u["investment"])
    payback_months = max(4, min(36, int(math.floor(eff_horizon_months + 1e-9))))
    growth_horizon_ticks = max(
        payback_months * facts.MONTH_TICKS,
        max(2400, min(38400, int(round(eff_horizon_months * facts.MONTH_TICKS)))),
    )
    raw["economy"]["payback_max_months"] = payback_months
    raw["economy"]["growth_horizon_ticks"] = growth_horizon_ticks
    # Keep unimplemented runtime knob `relocate_stockpile` off by default unless explicitly
    # requested in `spec.overrides`, so untouched authored scaffolds stay 100% dead-knob clean.
    raw["economy"]["relocate_stockpile"] = False

    # Axis 3: Supply (immediate purchase -> integrate): +-15% local procurement preference
    local_procurement_pref = round(-0.15 + 0.30 * u["supply"], 6)
    raw["economy"]["weapon_prod_vs_merc_bias"] = round(u["supply"], 4)
    raw["economy"]["retool_fletchers"] = bool(u["supply"] >= 0.45)

    # Axis 4: Recovery (lean -> redundant): demand quantile 0.50 + 0.45*u
    reserve_quantile = round(0.50 + 0.45 * u["recovery"], 6)
    raw["economy"]["wood_reserve_months"] = round(0.25 + 2.75 * u["recovery"], 4)
    raw["economy"]["food_reserve_units"] = max(
        10, min(120, int(round(10.0 + 110.0 * u["recovery"])))
    )
    raw["economy"]["pop_buffer"] = max(50, min(95, int(round(50.0 + 45.0 * u["recovery"]))))
    # Keep future recruitment reserve strictly within Stronghold's 24-seat campfire limit!
    raw["military"]["spare_peasant_raid_floor"] = max(
        6, min(CAMPFIRE_CAPACITY, int(round(6.0 + 18.0 * u["recovery"])))
    )

    # Axis 5: Mobility (hold -> maneuver): up to 25% maneuver reassignment bid.
    # Preserves template `counter_adaptation_weight` so mobility never bleeds into breach roles.
    maneuver_bid_share = round(0.25 * u["mobility"], 6)
    raw["military"]["role_affinity"]["mobile_skirmish"] = round(0.30 + 1.70 * u["mobility"], 4)

    # Axis 6: Breach (bypass -> demolish): +-20% access bias
    demolition_bias = round(-0.20 + 0.40 * u["breach"], 6)
    bypass_bias = round(-demolition_bias, 6)
    raw["military"]["role_affinity"]["siege_breach"] = round(0.30 + 1.70 * u["breach"], 4)
    raw["military"]["role_affinity"]["stealth_strike"] = round(2.00 - 1.70 * u["breach"], 4)

    # Axis 7: Fortification (patrol -> fixed defense): +-20% fixed defense bias
    fixed_defense_bias = round(-0.20 + 0.40 * u["fortification"], 6)
    raw["castle"]["tower_investment_bias"] = round(2.00 * u["fortification"], 4)
    raw["castle"]["moat_roi_multiplier"] = round(0.20 + 2.30 * u["fortification"], 4)
    raw["castle"]["granary_ring_priority"] = round(1.50 * u["fortification"], 4)
    raw["castle"]["enclose_perimeter_max_tiles"] = max(
        80, min(360, int(round(80.0 + 280.0 * u["fortification"])))
    )
    phase_idx = min(len(CASTLE_PHASES) - 1, int(u["fortification"] * len(CASTLE_PHASES)))
    raw["castle"]["target_phase"] = CASTLE_PHASES[phase_idx]

    # Axis 8: Commitment (preserve -> gamble): downside quantile 0.90 - 0.35*u
    downside_quantile = round(0.90 - 0.35 * u["commitment"], 6)
    raw["military"]["risk_quantile"] = round(max(0.25, min(0.90, downside_quantile)), 4)
    raw["military"]["defence_chest_coverage"] = round(2.00 - 1.40 * u["commitment"], 4)
    raw["military"]["lord_sortie_min_hp_frac"] = round(
        max(LORD_CRITICAL_HP_FRAC, 0.90 - 0.55 * u["commitment"]), 4
    )

    # Axis 9: Fronts (concentrate -> split): extra front threshold 0.25 * (1 - u)
    extra_front_threshold = round(0.25 * (1.0 - u["fronts"]), 6)
    raw["military"]["multi_front_split_bias"] = round(u["fronts"], 4)

    # Axis 10: Support (local -> partner): weight 0.5 + 1.5*u, donation cap 0.6*u
    ally_relief_weight = round(0.5 + 1.5 * u["support"], 6)
    donation_cap = round(0.6 * u["support"], 6)
    raw["team"]["ally_defense_priority"] = round(ally_relief_weight, 4)
    raw["team"]["tribute_surplus_share"] = round(donation_cap, 4)
    raw["team"]["joint_strike_bias"] = round(ally_relief_weight, 4)

    # Apply any explicitly validated v2 overrides last and validate strictly fail-closed
    try:
        for path, val in spec.overrides.items():
            raw = set_pack_leaf(raw, path, _unfreeze(val))
        pack_v2 = validate_pack(raw)
    except (PackValidationError, OverflowError, TypeError, ValueError, KeyError, IndexError) as exc:
        raise AuthorValidationError([f"Invalid override/pack value: {exc}"]) from exc

    conflicts = check_pack_fairness_conflicts(pack_v2)
    if conflicts:
        raise AuthorValidationError(
            [f"Fairness conflict after compilation: {c}" for c in conflicts]
        )

    # Synchronize `operation_policy` with any explicitly overridden v2 leaves so policy
    # semantics NEVER drift out of sync with `pack_v2` (Opus P1).
    ov_keys = frozenset(spec.overrides.keys())
    first_window_pressure = round(u["tempo"], 4)
    if "portfolio.min_phase_dwell_ticks" in ov_keys:
        u_tempo_eff = max(
            0.0, min(1.0, (4800.0 - float(pack_v2.portfolio.min_phase_dwell_ticks)) / 4400.0)
        )
        harassment_delay_penalty = round(0.25 * u_tempo_eff, 6)
        first_window_pressure = round(u_tempo_eff, 4)

    if ov_keys & {"economy.payback_max_months", "economy.growth_horizon_ticks"}:
        eff_horizon_months = min(
            float(pack_v2.economy.payback_max_months),
            pack_v2.economy.growth_horizon_ticks / float(facts.MONTH_TICKS),
        )

    if "economy.weapon_prod_vs_merc_bias" in ov_keys:
        local_procurement_pref = round(
            -0.15 + 0.30 * float(pack_v2.economy.weapon_prod_vs_merc_bias), 6
        )

    if ov_keys & {
        "economy.wood_reserve_months",
        "economy.food_reserve_units",
        "economy.pop_buffer",
        "military.spare_peasant_raid_floor",
    }:
        rec_terms = (
            max(0.0, min(1.0, (float(pack_v2.economy.wood_reserve_months) - 0.25) / 2.75)),
            max(0.0, min(1.0, (float(pack_v2.economy.food_reserve_units) - 10.0) / 110.0)),
            max(0.0, min(1.0, (float(pack_v2.economy.pop_buffer) - 50.0) / 45.0)),
            max(
                0.0,
                min(
                    1.0,
                    (float(min(pack_v2.military.spare_peasant_raid_floor, CAMPFIRE_CAPACITY)) - 6.0)
                    / float(CAMPFIRE_CAPACITY - 6),
                ),
            ),
        )
        reserve_quantile = round(0.50 + 0.45 * (sum(rec_terms) / float(len(rec_terms))), 6)

    if "military.role_affinity.mobile_skirmish" in ov_keys:
        u_mob_eff = max(
            0.0, min(1.0, (float(pack_v2.military.role_affinity.mobile_skirmish) - 0.30) / 1.70)
        )
        maneuver_bid_share = round(0.25 * u_mob_eff, 6)

    if ov_keys & {"military.role_affinity.siege_breach", "military.role_affinity.stealth_strike"}:
        u_breach_eff = max(
            0.0,
            min(
                1.0,
                0.5
                * (
                    (float(pack_v2.military.role_affinity.siege_breach) - 0.30) / 1.70
                    + (2.00 - float(pack_v2.military.role_affinity.stealth_strike)) / 1.70
                ),
            ),
        )
        demolition_bias = round(-0.20 + 0.40 * u_breach_eff, 6)
        bypass_bias = round(-demolition_bias, 6)

    if ov_keys & {
        "castle.tower_investment_bias",
        "castle.moat_roi_multiplier",
        "castle.granary_ring_priority",
        "castle.enclose_perimeter_max_tiles",
    }:
        fort_terms = (
            max(0.0, min(1.0, float(pack_v2.castle.tower_investment_bias) / 2.0)),
            max(0.0, min(1.0, (float(pack_v2.castle.moat_roi_multiplier) - 0.20) / 2.30)),
            max(0.0, min(1.0, float(pack_v2.castle.granary_ring_priority) / 1.50)),
            max(
                0.0,
                min(1.0, (float(pack_v2.castle.enclose_perimeter_max_tiles) - 80.0) / 280.0),
            ),
        )
        fixed_defense_bias = round(-0.20 + 0.40 * (sum(fort_terms) / float(len(fort_terms))), 6)

    if "military.risk_quantile" in ov_keys:
        downside_quantile = round(float(pack_v2.military.risk_quantile), 6)

    if "military.multi_front_split_bias" in ov_keys:
        extra_front_threshold = round(
            0.25 * (1.0 - float(pack_v2.military.multi_front_split_bias)), 6
        )

    if "team.ally_defense_priority" in ov_keys:
        ally_relief_weight = round(float(pack_v2.team.ally_defense_priority), 6)

    if "team.tribute_surplus_share" in ov_keys:
        donation_cap = round(float(pack_v2.team.tribute_surplus_share), 6)

    operation_policy: dict[str, Any] = {
        "schema": OPERATION_POLICY_SCHEMA_VERSION,
        "author_schema": AUTHOR_SCHEMA_VERSION,
        "template": spec.template,
        "pack_id": pack_v2.id,
        "fallback": spec.fallback,
        "fallback_directive": dict(FALLBACK_DIRECTIVES[spec.fallback]),
        "downside_risk_quantile": downside_quantile,
        "overrides_applied": {k: _unfreeze(spec.overrides[k]) for k in sorted(ov_keys)},
        "axes": {k: float(spec.axes[k]) for k in AUTHOR_AXES},
        "tempo": {
            "harassment_delay_penalty_per_cycle": harassment_delay_penalty,
            "first_window_pressure": first_window_pressure,
        },
        "investment": {
            "effective_horizon_months": round(eff_horizon_months, 6),
        },
        "supply": {
            "local_procurement_preference": local_procurement_pref,
        },
        "recovery": {
            "reserve_demand_quantile": reserve_quantile,
            "campfire_capacity_cap": CAMPFIRE_CAPACITY,
        },
        "mobility": {
            "maneuver_reassignment_bid_share": maneuver_bid_share,
        },
        "breach": {
            "demolition_access_bias": demolition_bias,
            "bypass_access_bias": bypass_bias,
        },
        "fortification": {
            "fixed_defense_bias": fixed_defense_bias,
        },
        "commitment": {
            "discretionary_downside_quantile": downside_quantile,
            "lord_critical_guard_fixed": LORD_CRITICAL_HP_FRAC,
        },
        "fronts": {
            "extra_front_value_threshold": extra_front_threshold,
        },
        "support": {
            "ally_relief_extra_weight": ally_relief_weight,
            "discretionary_surplus_donation_cap": donation_cap,
            "team_only": True,
        },
    }
    return pack_v2, operation_policy


# ---------------------------------------------------------------------------
# Deterministic L0 Scenario Fixtures & 3 Human-Readable Traces
# ---------------------------------------------------------------------------


def _eval_config() -> EngineBridgeConfig:
    """Common fixed Wits tier + strict L0 fairness for comparable traces & Jacobian probes."""
    return EngineBridgeConfig(
        enabled=True,
        fairness_profile="fair_human_strict",
        wits_tier="tactician",
        telemetry_enabled=False,
        balance_auto_probe=False,
    )


def _scenario_0k_opening_inputs() -> tuple[Any, DecisionContext]:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 0
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 45
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 50
    goods[facts.EYE_GOODS_INDEX["BREAD"]] = 60
    raw_view = {
        "tick": 200,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": 7000,
                "population": 16,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
                "goods": goods,
            },
            {"slot": 2, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {f"1:{facts.PEASANT}": 12, f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
        "buildings": {"1:8": 1, "1:19": 1, "1:26": 1, "2:8": 1},
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
        {"nr": 2, "owner": 1, "type": facts.ARAB_ARCHER, "x": 104, "y": 100, "health": 100},
        {"nr": 3, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
        {"nr": 4, "owner": 2, "type": facts.SLAVE, "x": 135, "y": 110, "health": 80},
    ]
    sv = build_seat_view(
        raw_view,
        raw_units,
        {1: (100, 100), 2: (280, 280)},
        1,
        fairness="fair_human_strict",
    )
    ctx = DecisionContext(
        stockpile_move_gain_gold=28.0,
        candidate_eco_payback_months=12.0,
        monthly_wood_burn=30.0,
        castle_perimeter_tiles=180,
        current_castle_phase="PROTECT_VITALS",
        granary_exposed=True,
        open_front_targets=2,
    )
    return sv, ctx


def _scenario_3k_midgame_inputs() -> tuple[Any, DecisionContext]:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 950
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 65
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 45
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 70
    raw_view = {
        "tick": 2400,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": 7600,
                "population": 42,
                "housing": 48,
                "tax_level": 5,
                "rations": 2,
                "goods": goods,
            },
            {"slot": 2, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {f"1:{facts.PEASANT}": 14, f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
        "buildings": {"1:8": 1, "1:12": 2, "1:19": 1, "1:26": 1, "2:8": 1, "2:74": 2},
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 135000},
        *[
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.CROSSBOWMAN if i < 4 else facts.SWORDSMAN,
                "x": 115 + i,
                "y": 104,
                "health": 420,
            }
            for i in range(8)
        ],
        {"nr": 50, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
        *[
            {
                "nr": 60 + i,
                "owner": 2,
                "type": facts.ARAB_SWORDSMAN if i < 3 else facts.CATAPULT,
                "x": 130 + i,
                "y": 112,
                "health": 320,
                "state": 106,
            }
            for i in range(5)
        ],
    ]
    sv = build_seat_view(
        raw_view,
        raw_units,
        {1: (100, 100), 2: (280, 280)},
        1,
        fairness="fair_human_strict",
    )
    ctx = DecisionContext(
        candidate_eco_payback_months=12.0,
        monthly_wood_burn=30.0,
        castle_perimeter_tiles=220,
        current_castle_phase="SECURE_FRONT",
        granary_exposed=False,
        moat_base_roi=0.60,
        tower_base_value=0.60,
        wall_base_value=0.55,
        open_front_targets=4,
    )
    return sv, ctx


def _scenario_2v2_ally_distress_inputs() -> tuple[Any, DecisionContext]:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 1400
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 85
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 40
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 90
    raw_view = {
        "tick": 3600,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": 8000,
                "population": 48,
                "housing": 56,
                "tax_level": 5,
                "rations": 2,
                "goods": goods,
            },
            {"slot": 2, "team": 1, "seat_kind": "human", "goods": [0] * 24},
            {"slot": 3, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {
            f"1:{facts.PEASANT}": 16,
            f"1:{facts.LORD}": 1,
            f"2:{facts.LORD}": 1,
            f"3:{facts.LORD}": 1,
        },
        "buildings": {"1:8": 1, "1:19": 1, "2:8": 1, "3:8": 1},
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
        *[
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.HORSE_ARCHER,
                "x": 112 + i,
                "y": 104,
                "health": 350,
            }
            for i in range(6)
        ],
        # Ally lord wounded near ally keep (140, 120) with enemy attackers right outside!
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 140, "y": 120, "health": 85000},
        {
            "nr": 25,
            "owner": 2,
            "type": facts.KNIGHT,
            "x": 265,
            "y": 270,
            "health": 400,
            "state": 106,
        },
        {"nr": 3, "owner": 3, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
        *[
            {
                "nr": 70 + i,
                "owner": 3,
                "type": facts.ARAB_SWORDSMAN,
                "x": 144 + i,
                "y": 122,
                "health": 400,
                "state": 106,
            }
            for i in range(4)
        ],
    ]
    sv = build_seat_view(
        raw_view,
        raw_units,
        {1: (100, 100), 2: (140, 120), 3: (280, 280)},
        1,
        fairness="fair_human_strict",
    )
    ctx = DecisionContext(
        ally_tribute_requested=True,
        castle_perimeter_tiles=200,
        current_castle_phase="SECURE_FRONT",
        open_front_targets=3,
    )
    return sv, ctx


def _generate_scenario_traces(
    pack_v2: AIPackV2,
    policy: Mapping[str, Any],
) -> tuple[ScenarioTrace, ...]:
    engine = MindEngine(pack_v2, engine_config=_eval_config(), operation_policy=policy)

    # 1. 0k low-cash opening
    sv0, ctx0 = _scenario_0k_opening_inputs()
    b0 = engine.evaluate(sv0, engine.new_state(1), context=ctx0)
    t0_summary = (
        f"0k opening (tick {sv0.tick}): economy={b0.economy_intent.action} "
        f"(supply={b0.economy_intent.params['supply_mode']}, "
        f"effective_payback={b0.economy_intent.params['effective_payback_months']:.1f}m, "
        f"wood_reserve_met={b0.economy_intent.params['wood_reserve_met']}, "
        f"food_reserve_met={b0.economy_intent.params['food_reserve_met']}); "
        f"tempo_delay_penalty={policy['tempo']['harassment_delay_penalty_per_cycle']:.3f}/cycle; "
        f"reserve_q={policy['recovery']['reserve_demand_quantile']:.2f}; "
        f"fallback={policy['fallback']}."
    )
    trace0 = ScenarioTrace(
        scenario_id="0k_low_cash_opening",
        title="0k Low-Cash Opening",
        summary=t0_summary,
        decisions=_freeze_mapping(
            {
                "economy_action": b0.economy_intent.action,
                "supply_mode": b0.economy_intent.params["supply_mode"],
                "effective_payback_months": b0.economy_intent.params["effective_payback_months"],
                "payback_approved": b0.economy_intent.params["payback_approved"],
                "wood_reserve_met": b0.economy_intent.params["wood_reserve_met"],
                "food_reserve_met": b0.economy_intent.params["food_reserve_met"],
                "military_action": b0.military_intent.action,
                "tempo_delay_penalty": policy["tempo"]["harassment_delay_penalty_per_cycle"],
                "reserve_demand_quantile": policy["recovery"]["reserve_demand_quantile"],
                "fallback": policy["fallback"],
            }
        ),
    )

    # 2. 3k contested midgame
    sv3, ctx3 = _scenario_3k_midgame_inputs()
    b3 = engine.evaluate(sv3, engine.new_state(1), context=ctx3)
    breach_mode = (
        "demolition" if policy["breach"]["demolition_access_bias"] >= 0.0 else "bypass_covert"
    )
    t3_summary = (
        f"3k contested midgame (tick {sv3.tick}): military={b3.military_intent.action} "
        f"(role={b3.military_intent.params['primary_role']}, "
        f"fronts={b3.military_intent.params['squad_fronts']}, "
        f"commit={b3.military_intent.params['commit_attack']}, "
        f"downside_q={policy['commitment']['discretionary_downside_quantile']:.2f}); "
        f"breach_bias={breach_mode} ({policy['breach']['demolition_access_bias']:+.2f}); "
        f"castle={b3.castle_intent.action} "
        f"(fixed_bias={policy['fortification']['fixed_defense_bias']:+.2f}); "
        f"maneuver_bid={policy['mobility']['maneuver_reassignment_bid_share']:.2f}."
    )
    trace3 = ScenarioTrace(
        scenario_id="3k_contested_midgame",
        title="3k Contested Midgame",
        summary=t3_summary,
        decisions=_freeze_mapping(
            {
                "military_action": b3.military_intent.action,
                "primary_role": b3.military_intent.params["primary_role"],
                "squad_fronts": b3.military_intent.params["squad_fronts"],
                "commit_attack": b3.military_intent.params["commit_attack"],
                "castle_action": b3.castle_intent.action,
                "target_phase": b3.castle_intent.params["target_phase"],
                "supply_mode": b3.economy_intent.params["supply_mode"],
                "breach_mode": breach_mode,
                "demolition_access_bias": policy["breach"]["demolition_access_bias"],
                "fixed_defense_bias": policy["fortification"]["fixed_defense_bias"],
                "extra_front_value_threshold": policy["fronts"]["extra_front_value_threshold"],
                "maneuver_reassignment_bid_share": policy["mobility"][
                    "maneuver_reassignment_bid_share"
                ],
            }
        ),
    )

    # 3. 2v2 ally in distress
    sv2, ctx2 = _scenario_2v2_ally_distress_inputs()
    b2 = engine.evaluate(sv2, engine.new_state(1), context=ctx2)
    t2_summary = (
        f"2v2 ally in distress (tick {sv2.tick}): team={b2.team_intent.action} "
        f"(ally_relief_weight={policy['support']['ally_relief_extra_weight']:.2f}, "
        f"donation_cap={policy['support']['discretionary_surplus_donation_cap']:.2f}, "
        f"tribute_gold={b2.team_intent.params['tribute_gold']}, "
        f"joint_target={b2.team_intent.params['joint_target']}); "
        f"military={b2.military_intent.action}; fallback={policy['fallback']}."
    )
    trace2 = ScenarioTrace(
        scenario_id="2v2_ally_in_distress",
        title="2v2 Ally in Distress",
        summary=t2_summary,
        decisions=_freeze_mapping(
            {
                "team_action": b2.team_intent.action,
                "tribute_gold": b2.team_intent.params["tribute_gold"],
                "joint_target": b2.team_intent.params["joint_target"],
                "ally_relief_extra_weight": policy["support"]["ally_relief_extra_weight"],
                "discretionary_surplus_donation_cap": policy["support"][
                    "discretionary_surplus_donation_cap"
                ],
                "military_action": b2.military_intent.action,
                "fallback": policy["fallback"],
            }
        ),
    )

    return (trace0, trace3, trace2)


def detect_dead_knobs(
    pack: AIPackV2,
    *,
    engine_config: EngineBridgeConfig | Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Honest dead-knob & unimplemented-runtime-knob audit for an `AIPackV2` (+ optional bridge config).

    Flags genuinely unused/unimplemented runtime knobs (`economy.relocate_stockpile`,
    explicit `lookahead_depth`), masked/unreachable thresholds, ability contradictions,
    and zeroed castle options without mutating the pack.
    """
    findings: list[dict[str, Any]] = []

    def _add(knob: str, code: str, value: Any, reason: str) -> None:
        findings.append(
            {
                "knob": knob,
                "code": code,
                "severity": "warning",
                "value": value,
                "reason": reason,
            }
        )

    # 1. Genuinely unimplemented runtime knobs (Opus Authoring #4)
    if pack.economy.relocate_stockpile:
        _add(
            "economy.relocate_stockpile",
            "unimplemented_runtime_knob",
            True,
            UNIMPLEMENTED_RUNTIME_KNOBS["economy.relocate_stockpile"],
        )

    if engine_config is not None:
        if isinstance(engine_config, Mapping):
            raw_ld = engine_config.get("lookahead_depth")
        else:
            raw_ld = getattr(engine_config, "lookahead_depth", None)
        if raw_ld is not None:
            _add(
                "lookahead_depth",
                "unimplemented_runtime_knob",
                raw_ld,
                UNIMPLEMENTED_RUNTIME_KNOBS["lookahead_depth"],
            )

    # 2. Castle enclosure perimeter cap shadowed on real SHC castles
    perim_max = int(pack.castle.enclose_perimeter_max_tiles)
    if perim_max <= _MIN_REAL_CASTLE_PERIMETER:
        _add(
            "castle.enclose_perimeter_max_tiles",
            "enclose_perimeter_shadowed",
            perim_max,
            (
                f"enclose_perimeter_max_tiles={perim_max} <= {_MIN_REAL_CASTLE_PERIMETER}: "
                "real SHC castle rings run ~110-260 tiles, so full enclosure can never activate."
            ),
        )
    elif (
        pack.castle.target_phase in ("ENCLOSE", "GARRISON", "EXTEND")
        and perim_max < _TYPICAL_ENCLOSE_PERIMETER_MIN
    ):
        _add(
            "castle.enclose_perimeter_max_tiles",
            "enclose_phase_contradiction",
            perim_max,
            (
                f"castle.target_phase={pack.castle.target_phase!r} targets enclosure, but "
                f"enclose_perimeter_max_tiles={perim_max} < {_TYPICAL_ENCLOSE_PERIMETER_MIN} "
                "tiles will block enclosure on most maps."
            ),
        )

    # 3. Economy payback_max_months masked by growth_horizon_ticks or below realistic floors
    horizon_months = round(pack.economy.growth_horizon_ticks / float(facts.MONTH_TICKS), 2)
    payback_max = int(pack.economy.payback_max_months)
    effective_payback = min(float(payback_max), horizon_months)
    if horizon_months < float(payback_max):
        _add(
            "economy.payback_max_months",
            "payback_masked_by_growth_horizon",
            payback_max,
            (
                f"economy.payback_max_months={payback_max}m is shadowed by "
                f"economy.growth_horizon_ticks={pack.economy.growth_horizon_ticks} "
                f"({horizon_months:.2f}m < {payback_max}m)."
            ),
        )
    if effective_payback < _MIN_REALISTIC_MIDGAME_PAYBACK_MONTHS:
        _add(
            "economy.payback_max_months",
            "payback_below_realistic_floor",
            payback_max,
            (
                f"effective payback cap {effective_payback:.2f}m sits below realistic midgame "
                "expansion floors (~5-15m)."
            ),
        )
    elif (
        pack.economy.weapon_prod_vs_merc_bias >= 0.50
        and effective_payback < _MIN_WORKSHOP_PAYBACK_MONTHS
    ):
        _add(
            "economy.weapon_prod_vs_merc_bias",
            "workshop_bias_starved_by_payback",
            pack.economy.weapon_prod_vs_merc_bias,
            (
                f"weapon_prod_vs_merc_bias={pack.economy.weapon_prod_vs_merc_bias:.2f} prefers "
                f"weapon workshops, but effective payback cap {effective_payback:.2f}m < "
                f"{_MIN_WORKSHOP_PAYBACK_MONTHS:.1f}m."
            ),
        )

    # 4. Military spare_peasant_raid_floor exceeding SHC campfire capacity (24)
    raid_floor = int(pack.military.spare_peasant_raid_floor)
    if raid_floor > CAMPFIRE_CAPACITY:
        _add(
            "military.spare_peasant_raid_floor",
            "raid_floor_exceeds_campfire_cap",
            raid_floor,
            (
                f"spare_peasant_raid_floor={raid_floor} exceeds Stronghold Crusader's campfire "
                f"capacity of {CAMPFIRE_CAPACITY} idle peasants."
            ),
        )

    # 5. Lord sortie HP floor below hard critical survival floor (0.35)
    lord_min_hp = float(pack.military.lord_sortie_min_hp_frac)
    if lord_min_hp < LORD_CRITICAL_HP_FRAC:
        _add(
            "military.lord_sortie_min_hp_frac",
            "lord_sortie_below_hard_floor",
            lord_min_hp,
            (
                f"lord_sortie_min_hp_frac={lord_min_hp:.2f} < hard survival floor "
                f"{LORD_CRITICAL_HP_FRAC:.2f}."
            ),
        )

    # 6. Ability vs knob contradictions
    if pack.economy.retool_fletchers and not pack.has_ability("eco.weapon_chain"):
        _add(
            "economy.retool_fletchers",
            "ability_disabled_knob",
            True,
            "retool_fletchers=True cannot activate because ability 'eco.weapon_chain' is disabled.",
        )
    if pack.economy.weapon_prod_vs_merc_bias >= 0.50 and not pack.has_ability("eco.weapon_chain"):
        _add(
            "economy.weapon_prod_vs_merc_bias",
            "ability_disabled_knob",
            pack.economy.weapon_prod_vs_merc_bias,
            "weapon_prod_vs_merc_bias >= 0.50 cannot select workshops without 'eco.weapon_chain'.",
        )
    if pack.economy.relocate_stockpile and not pack.has_ability("ecs.layout_throughput"):
        _add(
            "economy.relocate_stockpile",
            "ability_disabled_knob",
            True,
            "relocate_stockpile=True cannot activate without ability 'ecs.layout_throughput'.",
        )
    if (
        pack.economy.fear_factor_eco_target != 0 or pack.economy.fear_factor_combat_target != 0
    ) and not pack.has_ability("eco.fear_factor_dial"):
        _add(
            "economy.fear_factor_eco_target",
            "ability_disabled_knob",
            (pack.economy.fear_factor_eco_target, pack.economy.fear_factor_combat_target),
            "Non-zero fear_factor targets are ignored because 'eco.fear_factor_dial' is disabled.",
        )
    if pack.military.role_affinity.stealth_strike > 1.0 and not pack.has_ability("mil.assassins"):
        _add(
            "military.role_affinity.stealth_strike",
            "ability_disabled_knob",
            pack.military.role_affinity.stealth_strike,
            "High stealth_strike affinity is zeroed because ability 'mil.assassins' is disabled.",
        )
    if pack.military.role_affinity.siege_breach > 1.0 and not pack.has_ability("mil.siege"):
        _add(
            "military.role_affinity.siege_breach",
            "ability_disabled_knob",
            pack.military.role_affinity.siege_breach,
            "High siege_breach affinity is zeroed because ability 'mil.siege' is disabled.",
        )

    # 7. Portfolio switching contradictions
    if len(pack.portfolio.aces) < 2:
        _add(
            "portfolio.switch_hysteresis",
            "single_ace_no_switch",
            pack.portfolio.switch_hysteresis,
            "Portfolio defines only 1 ace, so switch_hysteresis and min_phase_dwell_ticks never switch.",
        )
    if not any(a.strategy == pack.portfolio.primary_strategy for a in pack.portfolio.aces):
        _add(
            "portfolio.primary_strategy",
            "primary_strategy_missing_from_aces",
            pack.portfolio.primary_strategy,
            f"primary_strategy={pack.portfolio.primary_strategy!r} has no matching ace in portfolio.aces.",
        )

    # 8. Zeroed castle option weights
    if pack.castle.tower_investment_bias == 0.0:
        _add(
            "castle.tower_investment_bias",
            "zeroed_castle_option",
            0.0,
            "tower_investment_bias=0.0 permanently scores build_and_man_tower at 0.0.",
        )
    if pack.castle.granary_ring_priority == 0.0:
        _add(
            "castle.granary_ring_priority",
            "zeroed_castle_option",
            0.0,
            "granary_ring_priority=0.0 permanently scores build_granary_ring at 0.0.",
        )

    return findings


def build_template_scaffold(
    template_id: str,
    name: str | None = None,
    *,
    fallback: str | None = None,
    fairness_profile: str = "fair_human_strict",
    axis_overrides: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Build a clean `strategy-author.v1` scaffold dict for any of the 5 built-in templates."""
    if template_id not in VALID_TEMPLATES:
        raise AuthorValidationError(
            [f"template_id={template_id!r} not in shipped personalities {VALID_TEMPLATES}"]
        )
    axes = default_axes_for_template(template_id)
    if axis_overrides:
        for k, v in axis_overrides.items():
            if k in AUTHOR_AXES:
                axes[k] = float(v)
    label = (
        name.strip() if name and name.strip() else f"{template_id.replace('_', ' ').title()} Custom"
    )
    chosen_fb = TEMPLATE_FALLBACKS[template_id] if fallback is None else str(fallback)
    spec_dict: dict[str, Any] = {
        "schema": AUTHOR_SCHEMA_VERSION,
        "id": _slugify_pack_id(label, template_id),
        "name": label,
        "template": template_id,
        "axes": {k: round(float(axes[k]), 2) for k in AUTHOR_AXES},
        "fallback": chosen_fb,
        "overrides": {"fairness_profile": str(fairness_profile)},
    }
    AuthorSpec.from_dict(spec_dict)
    return spec_dict


def validate_author_spec(
    raw: AuthorSpec | Mapping[str, Any],
    *,
    strict: bool = False,
    engine_config: EngineBridgeConfig | Mapping[str, Any] | None = None,
) -> tuple[CompiledAuthorResult, list[dict[str, Any]]]:
    """Compile and validate a `strategy-author.v1` spec, returning `(compiled, dead_knobs)`.

    When `strict=True`, raises `AuthorValidationError` if any dead or unimplemented knob is found.
    """
    compiled = compile_author_spec(raw)
    dead_knobs = detect_dead_knobs(compiled.pack_v2, engine_config=engine_config)
    if strict and dead_knobs:
        raise AuthorValidationError(
            [f"dead-knob [{dk['knob']}] ({dk['code']}): {dk['reason']}" for dk in dead_knobs]
        )
    return compiled, dead_knobs


def compile_author_spec(
    spec: AuthorSpec | Mapping[str, Any],
    *,
    templates: Mapping[str, AIPackV2] | None = None,
) -> CompiledAuthorResult:
    """Compile a `strategy-author.v1` spec into a strict `AIPackV2`, policy, fingerprints & traces."""
    parsed = spec if isinstance(spec, AuthorSpec) else AuthorSpec.from_dict(spec)
    pack_v2, op_policy = _compile_v2_and_policy(parsed, templates=templates)
    pack_fp = _canonical_fingerprint(pack_v2.to_dict())
    policy_fp = _canonical_fingerprint(op_policy)
    traces = _generate_scenario_traces(pack_v2, op_policy)
    return CompiledAuthorResult(
        pack_v2=pack_v2,
        operation_policy=_freeze_mapping(op_policy),
        pack_fingerprint=pack_fp,
        policy_fingerprint=policy_fp,
        scenario_traces=traces,
        spec=parsed,
    )


# ---------------------------------------------------------------------------
# 10-Axis Behavioral Descriptors & Orthogonality Jacobian (±delta)
# ---------------------------------------------------------------------------


def _fronts_eval_config() -> EngineBridgeConfig:
    """High-cap Wits config isolating `multi_front_split_bias` across open front counts."""
    return EngineBridgeConfig(
        enabled=True,
        fairness_profile="fair_human_strict",
        wits_tier="nemesis",
        multitask_squad_cap=16,
        telemetry_enabled=False,
        balance_auto_probe=False,
    )


def _make_probe_sv(
    *,
    tick: int = 2400,
    gold: int = 900,
    wood: int = 200,
    food: int = 200,
    popularity: int = 7600,
    idle_peasants: int = 16,
    own_lord_hp: int = 150000,
    own_units_extra: Sequence[Mapping[str, Any]] = (),
    enemy_units_extra: Sequence[Mapping[str, Any]] = (),
    own_buildings: Mapping[int, int] | None = None,
    enemy_buildings: Mapping[int, int] | None = None,
    include_ally: bool = False,
    ally_units_extra: Sequence[Mapping[str, Any]] = (),
    ally_lord_hp: int = 150000,
    ally_buildings: Mapping[int, int] | None = None,
) -> Any:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = wood
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 50
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = food

    players: list[dict[str, Any]] = [
        {
            "slot": 1,
            "team": 1,
            "seat_kind": "samurai",
            "popularity": popularity,
            "population": 40,
            "housing": 48,
            "tax_level": 4,
            "rations": 2,
            "goods": goods,
        },
    ]
    keeps: dict[int, tuple[int, int]] = {1: (100, 100)}
    enemy_slot = 3 if include_ally else 2
    if include_ally:
        players.append({"slot": 2, "team": 1, "seat_kind": "human", "goods": [0] * 24})
        keeps[2] = (140, 120)
    players.append({"slot": enemy_slot, "team": 2, "seat_kind": "human", "goods": [0] * 24})
    keeps[enemy_slot] = (280, 280)

    bmap: dict[str, int] = {"1:8": 1, "1:19": 1, "1:26": 1, f"{enemy_slot}:8": 1}
    if own_buildings:
        for bt, cnt in own_buildings.items():
            bmap[f"1:{bt}"] = cnt
    if enemy_buildings:
        for bt, cnt in enemy_buildings.items():
            bmap[f"{enemy_slot}:{bt}"] = cnt
    if include_ally:
        bmap["2:8"] = 1
        if ally_buildings:
            for bt, cnt in ally_buildings.items():
                bmap[f"2:{bt}"] = cnt

    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": own_lord_hp},
        {
            "nr": 2,
            "owner": enemy_slot,
            "type": facts.LORD,
            "x": 280,
            "y": 280,
            "health": 150000,
        },
    ]
    if include_ally:
        raw_units.append(
            {"nr": 3, "owner": 2, "type": facts.LORD, "x": 140, "y": 120, "health": ally_lord_hp}
        )
    raw_units.extend(dict(u) for u in own_units_extra)
    raw_units.extend(dict(u) for u in enemy_units_extra)
    raw_units.extend(dict(u) for u in ally_units_extra)

    raw_view = {
        "tick": tick,
        "players": players,
        "units": {
            f"1:{facts.PEASANT}": idle_peasants,
            f"1:{facts.LORD}": 1,
            f"{enemy_slot}:{facts.LORD}": 1,
        },
        "buildings": bmap,
    }
    return build_seat_view(raw_view, raw_units, keeps, 1, fairness="fair_human_strict")


@lru_cache(maxsize=1)
def _cached_jacobian_probes() -> Mapping[str, Any]:
    """Pre-build immutable L0 SeatView fixtures once for fast, deterministic Jacobian evaluation."""
    sv3, ctx3 = _scenario_3k_midgame_inputs()
    sv2, ctx2 = _scenario_2v2_ally_distress_inputs()

    # 1. Tempo dwell & strategy-utility probe ladder (enemy eco-booming, zero home crisis)
    tempo_dwell_ticks = (600, 1200, 1800, 2400, 3000, 3600, 4200, 4600)
    tempo_svs = tuple(
        _make_probe_sv(
            tick=t,
            gold=700,
            wood=200,
            food=200,
            own_units_extra=(
                {
                    "nr": 10,
                    "owner": 1,
                    "type": facts.SWORDSMAN,
                    "x": 108,
                    "y": 100,
                    "health": 10000,
                },
            ),
            enemy_units_extra=(
                {"nr": 50, "owner": 2, "type": facts.ARCHER, "x": 270, "y": 270, "health": 5000},
            ),
            enemy_buildings={facts.APPLE_FARM_TYPE: 8, facts.HUT_TYPE: 6},
        )
        for t in tempo_dwell_ticks
    )

    # 2. Investment payback probe (ample wood/food so recovery never masks payback)
    inv_sv = _make_probe_sv(
        tick=1600,
        gold=800,
        wood=200,
        food=200,
        popularity=7600,
        own_units_extra=(
            {"nr": 10, "owner": 1, "type": facts.SWORDSMAN, "x": 108, "y": 100, "health": 10000},
        ),
        enemy_units_extra=(
            {"nr": 50, "owner": 2, "type": facts.ARCHER, "x": 270, "y": 270, "health": 5000},
        ),
    )

    # 3. Supply probe (ample wood/food/payback + 2 fletchers so workshop vs merc is cleanly exposed)
    supply_sv = _make_probe_sv(
        tick=1600,
        gold=800,
        wood=200,
        food=200,
        popularity=7600,
        own_buildings={12: 2},
        own_units_extra=(
            {"nr": 10, "owner": 1, "type": facts.SWORDSMAN, "x": 108, "y": 100, "health": 10000},
        ),
        enemy_units_extra=(
            {"nr": 50, "owner": 2, "type": facts.ARCHER, "x": 270, "y": 270, "health": 5000},
        ),
    )

    # 4. Recovery stress ladders (food, wood, popularity, campfire recruitment)
    food_svs = tuple(
        _make_probe_sv(tick=1600, food=f, wood=200, popularity=7600)
        for f in (15, 28, 42, 56, 70, 84, 98, 112)
    )
    wood_svs = tuple(
        _make_probe_sv(tick=1600, food=200, wood=w, popularity=7600)
        for w in (12, 24, 36, 48, 60, 72, 84)
    )
    pop_svs = tuple(
        _make_probe_sv(tick=1600, food=200, wood=200, popularity=p)
        for p in (5200, 5800, 6400, 7000, 7600, 8200, 8800, 9300)
    )
    # Strong distant enemy so `commit_attack=False` and ample gold so `defence_chest_met=True`:
    # military action depends strictly on `recruit_reserve_met` across idle_peasants!
    strong_far_enemy = tuple(
        {"nr": 60 + i, "owner": 2, "type": facts.SWORDSMAN, "x": 265 + i, "y": 265, "health": 20000}
        for i in range(8)
    )
    recruit_svs = tuple(
        _make_probe_sv(
            tick=1600,
            gold=2000,
            food=200,
            wood=200,
            idle_peasants=ip,
            own_units_extra=(
                {"nr": 10, "owner": 1, "type": facts.ARCHER, "x": 108, "y": 100, "health": 500},
            ),
            enemy_units_extra=strong_far_enemy,
        )
        for ip in (7, 9, 11, 13, 15, 17, 19, 21, 23)
    )

    # 8. Commitment ladders (marginal combat odds, defence chest gold, lord sortie HP)
    odds_svs = tuple(
        _make_probe_sv(
            tick=2400,
            gold=2000,
            own_units_extra=(
                {
                    "nr": 10,
                    "owner": 1,
                    "type": facts.SWORDSMAN,
                    "x": 115,
                    "y": 105,
                    "health": own_hp,
                },
            ),
            enemy_units_extra=(
                {"nr": 50, "owner": 2, "type": facts.SWORDSMAN, "x": 260, "y": 260, "health": 1000},
            ),
        )
        for own_hp in (1400, 1700, 2100, 2600, 3400)
    )
    # 5 enemies at dist 28..32 (within THREAT_RADIUS=40, > LORD_AT_HOME=10) vs 10 strong own
    # defenders -> `home_crisis=False`, `threat_cost_gold = 5 * 65 = 325`, so required_chest
    # spans `[195 .. 650]` across commitment `[0 .. 100]`.
    chest_defenders = tuple(
        {"nr": 10 + i, "owner": 1, "type": facts.SWORDSMAN, "x": 110 + i, "y": 100, "health": 20000}
        for i in range(10)
    )
    chest_enemies = tuple(
        {"nr": 60 + i, "owner": 2, "type": facts.ARCHER, "x": 128 + i, "y": 110, "health": 5000}
        for i in range(5)
    )
    chest_svs = tuple(
        _make_probe_sv(
            tick=2400,
            gold=g,
            own_units_extra=chest_defenders,
            enemy_units_extra=chest_enemies,
        )
        for g in (220, 300, 380, 460, 540, 620)
    )
    # Lord sortie ladder: 1 enemy at dist 25 (home_threats=1, home_crisis=False) with varying lord HP
    sortie_svs = tuple(
        _make_probe_sv(
            tick=2400,
            gold=1500,
            own_lord_hp=int(150000 * frac),
            own_units_extra=chest_defenders[:6],
            enemy_units_extra=(
                {"nr": 70, "owner": 2, "type": facts.ARCHER, "x": 125, "y": 105, "health": 5000},
            ),
        )
        for frac in (0.40, 0.50, 0.60, 0.70, 0.80, 0.88)
    )

    # 10. Clean 2v2 tribute probe (ally requesting gold, zero threats near ally keep)
    tribute_sv = _make_probe_sv(
        tick=3600,
        gold=1400,
        wood=150,
        food=150,
        include_ally=True,
        own_units_extra=(
            {"nr": 10, "owner": 1, "type": facts.SWORDSMAN, "x": 110, "y": 100, "health": 10000},
        ),
        enemy_units_extra=(
            {"nr": 60, "owner": 3, "type": facts.ARCHER, "x": 270, "y": 270, "health": 5000},
        ),
    )

    return MappingProxyType(
        {
            "sv3": sv3,
            "ctx3": ctx3,
            "sv2": sv2,
            "ctx2": ctx2,
            "tempo_svs": tempo_svs,
            "inv_sv": inv_sv,
            "supply_sv": supply_sv,
            "food_svs": food_svs,
            "wood_svs": wood_svs,
            "pop_svs": pop_svs,
            "recruit_svs": recruit_svs,
            "odds_svs": odds_svs,
            "chest_svs": chest_svs,
            "sortie_svs": sortie_svs,
            "tribute_sv": tribute_sv,
        }
    )


def _measure_10_descriptors(
    pack_v2: AIPackV2,
    policy: Mapping[str, Any] | None = None,
) -> dict[str, float]:
    """Measure all 10 behavioral descriptors STRICTLY from real `MindEngine.evaluate()` outputs.

    Performs ZERO direct readback of compiled `pack_v2` fields or `operation_policy` values:
    every descriptor is computed purely from emitted `DecisionBundle` actions, utility scores,
    gate decisions, force-split counts, and tribute allocations across L0 `SeatView` probes.
    """
    del policy  # Intentionally unused: descriptors MUST reflect real MindEngine decisions only!
    probes = _cached_jacobian_probes()
    engine = MindEngine(pack_v2, engine_config=_eval_config())
    fronts_engine = MindEngine(pack_v2, engine_config=_fronts_eval_config())

    sv3, ctx3 = probes["sv3"], probes["ctx3"]
    sv2, ctx2 = probes["sv2"], probes["ctx2"]
    b3 = engine.evaluate(sv3, engine.new_state(1), context=ctx3)
    b2 = engine.evaluate(sv2, engine.new_state(1), context=ctx2)

    # 1. tempo_exploitation: MindEngine dwell-gate pass rate + strategy utility margin + raid choice
    tempo_ctx = DecisionContext(monthly_wood_burn=10.0)
    dwell_passes = 0.0
    raid_shares: list[float] = []
    raid_active_count = 0.0
    tempo_svs = probes["tempo_svs"]
    for t_sv in tempo_svs:
        st_t = engine.new_state(1)
        st_t.last_switch_tick = 0
        bt = engine.evaluate(t_sv, st_t, context=tempo_ctx)
        p_params = bt.portfolio_intent.params
        if p_params.get("dwell_passed"):
            dwell_passes += 1.0
        s_scores = p_params.get("strategy_scores", {})
        raid_sc = float(s_scores.get("mil.raid_race", 0.0))
        eco_sc = float(s_scores.get("eco.growth_first", 0.0))
        turtle_sc = float(s_scores.get("mil.turtle_then_strike", 0.0))
        denom = raid_sc + 0.5 * (eco_sc + turtle_sc)
        if denom > 1e-6:
            raid_shares.append(raid_sc / denom)
        if bt.active_strategy == "mil.raid_race" or bt.switched_ace:
            raid_active_count += 1.0
    n_tempo = float(len(tempo_svs))
    dwell_pass_frac = dwell_passes / n_tempo
    mean_raid_share = sum(raid_shares) / float(len(raid_shares)) if raid_shares else 0.0
    raid_active_frac = raid_active_count / n_tempo
    tempo_desc = 0.45 * mean_raid_share + 0.40 * dwell_pass_frac + 0.15 * raid_active_frac

    # 2. investment_payback: MindEngine payback acceptance ladder + forecast post-payback yield
    inv_sv = probes["inv_sv"]
    payback_ladder = (4.5, 5.5, 7.0, 9.0, 12.0, 16.0, 21.0, 27.0, 32.0, 35.5)
    approved = 0.0
    for pm in payback_ladder:
        b_pm = engine.evaluate(
            inv_sv,
            engine.new_state(1),
            context=DecisionContext(candidate_eco_payback_months=pm, monthly_wood_burn=10.0),
        )
        if b_pm.economy_intent.params.get("payback_approved"):
            approved += 1.0
    ladder_frac = approved / float(len(payback_ladder))
    b_yield = engine.evaluate(
        inv_sv,
        engine.new_state(1),
        context=DecisionContext(candidate_eco_payback_months=4.0, monthly_wood_burn=10.0),
    )
    yield_months = float(b_yield.economy_intent.params.get("post_payback_yield_months", 0.0))
    yield_norm = min(1.0, max(0.0, yield_months / 32.0))
    investment_desc = 0.55 * ladder_frac + 0.45 * yield_norm

    # 3. supply_integration: MindEngine workshop vs merc utility margin + supply mode + retool action
    b_sup = engine.evaluate(
        probes["supply_sv"],
        engine.new_state(1),
        context=DecisionContext(candidate_eco_payback_months=4.0, monthly_wood_burn=10.0),
    )
    sup_params = b_sup.economy_intent.params
    eco_opts = sup_params.get("option_scores", {})
    ws_sc = float(eco_opts.get("build_weapon_workshops", 0.0))
    merc_sc = float(eco_opts.get("bank_gold_for_mercs", 0.0))
    # Utility margin cancels active_strategy & horizon bonuses cleanly, isolating supply!
    ws_margin_norm = min(1.0, max(0.0, ((ws_sc - merc_sc) + 0.35) / 0.70))
    supply_mode_flag = 1.0 if sup_params.get("supply_mode") == "weapon_workshops" else 0.0
    retool_flag = 1.0 if sup_params.get("retool_crossbows") else 0.0
    supply_desc = 0.65 * ws_margin_norm + 0.20 * supply_mode_flag + 0.15 * retool_flag

    # 4. recovery_cover: MindEngine reserve gate & recruitment hold decisions across stress ladders
    food_ctx = DecisionContext(monthly_wood_burn=10.0)
    food_short_frac = sum(
        1.0
        for f_sv in probes["food_svs"]
        if not engine.evaluate(
            f_sv, engine.new_state(1), context=food_ctx
        ).economy_intent.params.get("food_reserve_met", True)
    ) / float(len(probes["food_svs"]))

    wood_ctx = DecisionContext(monthly_wood_burn=30.0)
    wood_short_frac = sum(
        1.0
        for w_sv in probes["wood_svs"]
        if not engine.evaluate(
            w_sv, engine.new_state(1), context=wood_ctx
        ).economy_intent.params.get("wood_reserve_met", True)
    ) / float(len(probes["wood_svs"]))

    pop_scores: list[float] = []
    for p_sv in probes["pop_svs"]:
        tm = engine.evaluate(p_sv, engine.new_state(1), context=food_ctx).economy_intent.params.get(
            "tax_mode", "hold_tax_steady"
        )
        pop_scores.append(
            1.0 if tm == "cut_tax_boost_pop" else (0.5 if tm == "hold_tax_steady" else 0.0)
        )
    pop_caution_frac = sum(pop_scores) / float(len(pop_scores))

    recruit_hold_frac = sum(
        1.0
        for r_sv in probes["recruit_svs"]
        if not engine.evaluate(
            r_sv, engine.new_state(1), context=food_ctx
        ).military_intent.params.get("recruit_reserve_met", True)
    ) / float(len(probes["recruit_svs"]))
    recovery_desc = (
        0.25 * food_short_frac
        + 0.25 * wood_short_frac
        + 0.25 * pop_caution_frac
        + 0.25 * recruit_hold_frac
    )

    # 5. mobility_reassignment: MindEngine evaluated mobile_skirmish role utility
    role_scores = b3.military_intent.params.get("role_scores", {})
    mobile_score = float(role_scores.get("mobile_skirmish", 0.0))
    mobility_desc = min(1.0, max(0.0, mobile_score / 3.0))

    # 6. breach_demolition_share: MindEngine siege_breach vs stealth_strike role utility share
    siege_sc = float(role_scores.get("siege_breach", 0.0))
    stealth_sc = float(role_scores.get("stealth_strike", 0.0))
    breach_desc = (
        siege_sc / max(1e-6, siege_sc + stealth_sc) if (siege_sc + stealth_sc) > 0 else 0.0
    )

    # 7. fortification_fixed_share: MindEngine castle fixed-defense option scores + enclose gate ladder
    c_opts = b3.castle_intent.params.get("option_scores", {})
    fixed_val = (
        float(c_opts.get("build_and_man_tower", 0.0))
        + float(c_opts.get("dig_moat", 0.0))
        + float(c_opts.get("build_granary_ring", 0.0))
    )
    fixed_norm = min(1.0, max(0.0, fixed_val / 6.0))
    perim_ladder = (100, 160, 220, 280, 340)
    enclose_ok_frac = sum(
        1.0
        for p_tiles in perim_ladder
        if engine.evaluate(
            sv3,
            engine.new_state(1),
            context=DecisionContext(castle_perimeter_tiles=p_tiles, open_front_targets=4),
        ).castle_intent.params.get("enclose_allowed", False)
    ) / float(len(perim_ladder))
    fortification_desc = 0.70 * fixed_norm + 0.30 * enclose_ok_frac

    # 8. commitment_marginal_take: MindEngine risk LCB + attack commit + chest & lord sortie ladders
    risk_gate = next((g for g in b3.audit_trace if g.gate_name == "military.risk_quantile"), None)
    lcb_val = float(risk_gate.inputs.get("lcb_win_prob", 0.0)) if risk_gate is not None else 0.0
    lcb_norm = min(1.0, max(0.0, lcb_val))

    commit_frac = sum(
        1.0
        for o_sv in probes["odds_svs"]
        if engine.evaluate(o_sv, engine.new_state(1), context=food_ctx).military_intent.params.get(
            "commit_attack", False
        )
    ) / float(len(probes["odds_svs"]))

    chest_frac = sum(
        1.0
        for c_sv in probes["chest_svs"]
        if engine.evaluate(c_sv, engine.new_state(1), context=food_ctx).military_intent.params.get(
            "defence_chest_met", False
        )
    ) / float(len(probes["chest_svs"]))

    sortie_frac = sum(
        1.0
        for s_sv in probes["sortie_svs"]
        if engine.evaluate(s_sv, engine.new_state(1), context=food_ctx).military_intent.params.get(
            "lord_order"
        )
        == "lord_sortie"
    ) / float(len(probes["sortie_svs"]))
    commitment_desc = 0.35 * lcb_norm + 0.25 * commit_frac + 0.20 * chest_frac + 0.20 * sortie_frac

    # 9. fronts_effective_count: MindEngine emitted squad_fronts across open-front target ladder
    front_targets_ladder = (2, 4, 6, 8, 10, 12, 14, 16)
    front_ratios: list[float] = []
    for k_targets in front_targets_ladder:
        bf = fronts_engine.evaluate(
            sv3,
            fronts_engine.new_state(1),
            context=DecisionContext(open_front_targets=k_targets),
        )
        sf = float(bf.military_intent.params.get("squad_fronts", 1))
        front_ratios.append(min(1.0, max(0.0, (sf - 1.0) / float(k_targets - 1))))
    fronts_desc = sum(front_ratios) / float(len(front_ratios))

    # 10. support_partner_share: MindEngine 2v2 team relief scores + tribute allocation
    t_opts = b2.team_intent.params.get("option_scores", {})
    relief_sc = float(t_opts.get("defend_ally", 0.0)) + float(t_opts.get("join_ally_strike", 0.0))
    relief_norm = min(1.0, max(0.0, relief_sc / 6.0))
    b_trib = engine.evaluate(
        probes["tribute_sv"],
        engine.new_state(1),
        context=DecisionContext(ally_tribute_requested=True),
    )
    trib_gold = float(b_trib.team_intent.params.get("tribute_gold", 0))
    trib_opts = b_trib.team_intent.params.get("option_scores", {})
    trib_score_norm = min(1.0, max(0.0, float(trib_opts.get("send_tribute", 0.0)) / 1.8))
    trib_gold_norm = min(1.0, max(0.0, trib_gold / 700.0))
    support_desc = 0.55 * relief_norm + 0.25 * trib_gold_norm + 0.20 * trib_score_norm

    return {
        "tempo_exploitation": round(tempo_desc, 6),
        "investment_payback": round(investment_desc, 6),
        "supply_integration": round(supply_desc, 6),
        "recovery_cover": round(recovery_desc, 6),
        "mobility_reassignment": round(mobility_desc, 6),
        "breach_demolition_share": round(breach_desc, 6),
        "fortification_fixed_share": round(fortification_desc, 6),
        "commitment_marginal_take": round(commitment_desc, 6),
        "fronts_effective_count": round(fronts_desc, 6),
        "support_partner_share": round(support_desc, 6),
    }


def _pearson_corr(xs: Sequence[float], ys: Sequence[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx <= 1e-12 or dy <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, num / (dx * dy)))


def _average_ranks(xs: Sequence[float]) -> list[float]:
    n = len(xs)
    order = sorted(range(n), key=lambda i: xs[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and abs(xs[order[j]] - xs[order[i]]) <= 1e-12:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        for k in range(i, j):
            ranks[order[k]] = avg_rank
        i = j
    return ranks


def _spearman_corr(xs: Sequence[float], ys: Sequence[float]) -> float:
    return _pearson_corr(_average_ranks(xs), _average_ranks(ys))


@dataclass(frozen=True)
class OrthogonalityReport:
    """Single-axis `±delta` perturbation Jacobian & collinearity audit across all 10 axes."""

    template_id: str
    delta: float
    axes: tuple[str, ...]
    descriptors: tuple[str, ...]
    jacobian: Mapping[str, Mapping[str, float]]
    raw_deltas: Mapping[str, Mapping[str, float]]
    diagonal_deltas: Mapping[str, float]
    all_axes_active: bool
    collinear_pairs: tuple[tuple[str, str, float], ...]
    max_abs_offdiag_corr: float
    collinearity_threshold: float
    passed: bool


def compute_orthogonality_jacobian(
    template_id: str,
    delta: float = 10.0,
    *,
    collinearity_threshold: float = COLLINEARITY_THRESHOLD,
) -> OrthogonalityReport:
    """Measure single-axis `±delta` perturbations across all 10 axes on matched fixtures.

    Builds normalized `J_ij = Δdescriptor_i / Δaxis_j`, verifies every axis produces a
    non-zero intended behavioral delta, and flags any collinear axis pair (`|r| > 0.70`).
    """
    if template_id not in VALID_TEMPLATES:
        raise AuthorValidationError(
            [f"template_id={template_id!r} not in shipped personalities {VALID_TEMPLATES}"]
        )
    if delta <= 0.0 or delta > 50.0:
        raise ValueError(f"delta must be in (0, 50], got {delta}")

    templates = load_all_personalities()
    base_axes = default_axes_for_template(template_id)

    raw_deltas: dict[str, dict[str, float]] = {d: {} for d in DESCRIPTOR_NAMES}
    raw_slopes: dict[str, dict[str, float]] = {d: {} for d in DESCRIPTOR_NAMES}
    axis_fingerprint_changed: dict[str, bool] = {}

    for axis in AUTHOR_AXES:
        lo_val = max(0.0, base_axes[axis] - float(delta))
        hi_val = min(100.0, base_axes[axis] + float(delta))
        span = max(1e-6, hi_val - lo_val)

        axes_lo = dict(base_axes)
        axes_lo[axis] = lo_val
        axes_hi = dict(base_axes)
        axes_hi[axis] = hi_val

        res_lo = compile_author_spec(
            AuthorSpec(
                schema=AUTHOR_SCHEMA_VERSION,
                template=template_id,
                name=f"{template_id} {axis} lo",
                axes=axes_lo,
                fallback="deny_replacements",
            ),
            templates=templates,
        )
        res_hi = compile_author_spec(
            AuthorSpec(
                schema=AUTHOR_SCHEMA_VERSION,
                template=template_id,
                name=f"{template_id} {axis} hi",
                axes=axes_hi,
                fallback="deny_replacements",
            ),
            templates=templates,
        )
        axis_fingerprint_changed[axis] = (res_lo.pack_fingerprint != res_hi.pack_fingerprint) or (
            res_lo.policy_fingerprint != res_hi.policy_fingerprint
        )

        desc_lo = _measure_10_descriptors(res_lo.pack_v2)
        desc_hi = _measure_10_descriptors(res_hi.pack_v2)
        for d_name in DESCRIPTOR_NAMES:
            diff = desc_hi[d_name] - desc_lo[d_name]
            raw_deltas[d_name][axis] = round(diff, 6)
            raw_slopes[d_name][axis] = diff / span

    # Normalize each descriptor row by its spread across the 10 axis slopes
    norm_jacobian: dict[str, dict[str, float]] = {}
    for d_name in DESCRIPTOR_NAMES:
        row = raw_slopes[d_name]
        row_scale = max((abs(v) for v in row.values()), default=0.0)
        if row_scale <= 1e-12:
            norm_jacobian[d_name] = {a: 0.0 for a in AUTHOR_AXES}
        else:
            norm_jacobian[d_name] = {a: round(row[a] / row_scale, 6) for a in AUTHOR_AXES}

    diagonal_deltas = {
        axis: raw_deltas[desc][axis]
        for axis, desc in zip(AUTHOR_AXES, DESCRIPTOR_NAMES, strict=True)
    }
    all_axes_active = all(
        abs(diagonal_deltas[axis]) > 1e-6 and axis_fingerprint_changed[axis] for axis in AUTHOR_AXES
    )

    # Column-pair collinearity check (Pearson & Spearman rank) across all 10 descriptor rows
    cols = {
        axis: [norm_jacobian[d_name][axis] for d_name in DESCRIPTOR_NAMES] for axis in AUTHOR_AXES
    }
    collinear_pairs: list[tuple[str, str, float]] = []
    max_abs_corr = 0.0
    for i in range(len(AUTHOR_AXES)):
        for j in range(i + 1, len(AUTHOR_AXES)):
            a, b = AUTHOR_AXES[i], AUTHOR_AXES[j]
            r_p = _pearson_corr(cols[a], cols[b])
            r_s = _spearman_corr(cols[a], cols[b])
            r = r_p if abs(r_p) >= abs(r_s) else r_s
            abs_r = abs(r)
            if abs_r > max_abs_corr:
                max_abs_corr = abs_r
            if abs_r > collinearity_threshold:
                collinear_pairs.append((a, b, round(r, 4)))

    passed = all_axes_active and (len(collinear_pairs) == 0)
    return OrthogonalityReport(
        template_id=template_id,
        delta=float(delta),
        axes=AUTHOR_AXES,
        descriptors=DESCRIPTOR_NAMES,
        jacobian=_freeze_mapping(norm_jacobian),
        raw_deltas=_freeze_mapping(raw_deltas),
        diagonal_deltas=MappingProxyType(diagonal_deltas),
        all_axes_active=all_axes_active,
        collinear_pairs=tuple(collinear_pairs),
        max_abs_offdiag_corr=round(max_abs_corr, 6),
        collinearity_threshold=float(collinearity_threshold),
        passed=passed,
    )
