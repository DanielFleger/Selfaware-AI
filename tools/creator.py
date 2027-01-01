#!/usr/bin/env python3
"""Standalone Strategy Authoring CLI (`strategy-author.v1` -> `ai-pack.v2`).

Provides four offline subcommands for creating, validating, compiling, and
testing declarative Stronghold Crusader AI personalities:
  - `scaffold`: generate a starter `strategy-author.v1` JSON from an archetype
  - `compile`: compile `strategy-author.v1` -> schema-validated `ai-pack.v2`
  - `validate`: strictly validate either `strategy-author.v1` or `ai-pack.v2`
  - `simulate-switches`: run an offline MindEngine posture sweep reporting
    active aces/strategies across neutral, rush, boom, turtle, siege, and
    home-crisis scenarios
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai import corpus, facts  # noqa: E402
from ai.mind.author import (  # noqa: E402
    AUTHOR_AXES,
    AUTHOR_SCHEMA_VERSION,
    AuthorSpec,
    AuthorValidationError,
    _slugify_pack_id,
    compile_author_spec,
    default_axes_for_template,
)
from ai.mind.decision import (  # noqa: E402
    DecisionContext,
    EngineBridgeConfig,
    MindEngine,
)
from ai.mind.profile import (  # noqa: E402
    LOBBY_SLOTS,
    AIPackV2,
    PackValidationError,
    check_pack_fairness_conflicts,
    load_all_personalities,
    validate_pack,
)
from ai.observe.seat_view import build_seat_view  # noqa: E402

BUILTIN_LOBBY_SLOTS: Mapping[str, str] = {
    pack.lobby_slot: pack.id for pack in load_all_personalities().values()
}
FREE_LOBBY_SLOTS: tuple[str, ...] = tuple(
    slot for slot in LOBBY_SLOTS if slot not in BUILTIN_LOBBY_SLOTS
)
DEFAULT_CUSTOM_LOBBY_SLOT: str = "caliph" if "caliph" in FREE_LOBBY_SLOTS else FREE_LOBBY_SLOTS[0]
DEFAULT_FAIRNESS_PROFILE: str = "fair_human_strict"

# Exact Ascension 1.2.0 unit gold costs (`Ascension-AI-Balance-1.2.0/resources/balance/ascension_ai.json`),
# used as offline fallback when the sibling plugin file is unavailable in standalone CI.
_ASCENSION_120_UNIT_GOLD_COSTS: Mapping[int, int] = {
    5: 25,  # UT_TUNNELER
    22: 10,  # UT_E_ARCHER
    23: 30,  # UT_E_XBOW
    24: 5,  # UT_E_SPEAR
    25: 40,  # UT_E_PIKE
    26: 20,  # UT_E_MACE
    27: 80,  # UT_E_SWORD
    28: 160,  # UT_E_KNIGHT
    29: 20,  # UT_LADDERMAN
    30: 100,  # UT_ENGINEER
    37: 10,  # UT_MONK
    70: 60,  # UT_A_ARCHER
    71: 12,  # UT_A_SLAVE
    72: 12,  # UT_A_SLINGER
    73: 70,  # UT_A_ASSASSIN
    74: 75,  # UT_A_HARCHER
    75: 140,  # UT_A_SWORDSMAN
    76: 125,  # UT_A_FIRETHROWER
}

_ROLE_PRIMARY_UNIT: Mapping[str, int] = {
    "stealth_strike": facts.ASSASSIN,
    "fire_raider": facts.SLAVE,
    "mobile_skirmish": facts.HORSE_ARCHER,
    "ranged_dps": facts.ARAB_ARCHER,
    "heavy_melee": facts.ARAB_SWORDSMAN,
    "siege_breach": facts.ENGINEER,
}

_ASCENSION_CONFIG_CANDIDATES: tuple[Path, ...] = (
    REPO_ROOT.parent
    / "Hillclimb-Ascension"
    / "ucp"
    / "plugins"
    / "Ascension-AI-Balance-1.2.0"
    / "resources"
    / "balance"
    / "ascension_ai.json",
    REPO_ROOT.parent
    / "hillclimb-ascension"
    / "ucp"
    / "plugins"
    / "Ascension-AI-Balance-1.2.0"
    / "resources"
    / "balance"
    / "ascension_ai.json",
)

ARCHETYPE_PRESETS: Mapping[str, Mapping[str, Any]] = {
    "rush": {
        "template": "assassin_raider",
        "fallback": "deny_replacements",
        "default_slot": "caliph",
        "axis_overrides": {"tempo": 88.0, "commitment": 82.0, "fronts": 85.0},
    },
    "boom": {
        "template": "eco_boomer",
        "fallback": "stabilize_economy",
        "default_slot": "sultan",
        "axis_overrides": {"tempo": 25.0, "investment": 88.0, "supply": 82.0},
    },
    "siege": {
        "template": "siege_fortress",
        "fallback": "fortify_keep",
        "default_slot": "pig",
        "axis_overrides": {"breach": 92.0, "fortification": 80.0, "commitment": 35.0},
    },
    "turtle": {
        "template": "siege_fortress",
        "fallback": "fortify_keep",
        "default_slot": "frederick",
        "axis_overrides": {
            "tempo": 15.0,
            "recovery": 88.0,
            "fortification": 95.0,
            "commitment": 20.0,
        },
    },
    "team": {
        "template": "quartermaster",
        "fallback": "support_ally",
        "default_slot": "phillip",
        "axis_overrides": {"support": 92.0, "recovery": 78.0, "investment": 62.0},
    },
}


def validate_custom_lobby_slot(
    slot: str, *, allow_collision: bool = False
) -> tuple[str, str | None]:
    """Validate a custom lobby slot and guard against collisions with the 5 built-in packs."""
    cleaned = str(slot).strip().lower()
    if cleaned not in LOBBY_SLOTS:
        raise ValueError(
            f"Unknown lobby slot {slot!r}; choose from {list(LOBBY_SLOTS)} "
            f"(free non-colliding slots: {list(FREE_LOBBY_SLOTS)})"
        )
    if cleaned in BUILTIN_LOBBY_SLOTS:
        owner = BUILTIN_LOBBY_SLOTS[cleaned]
        msg = (
            f"Lobby slot {cleaned!r} collides with built-in personality {owner!r} "
            f"(reserved built-in slots: {sorted(BUILTIN_LOBBY_SLOTS)}; "
            f"free slots: {list(FREE_LOBBY_SLOTS)})"
        )
        if not allow_collision:
            raise ValueError(msg)
        return cleaned, msg
    return cleaned, None


def _extract_author_lobby_slot(
    raw: Mapping[str, Any],
) -> tuple[dict[str, Any], str | None, list[str]]:
    """Separate creator-level optional `lobby_slot` from strict `strategy-author.v1` fields."""
    core = dict(raw)
    if "lobby_slot" not in core:
        return core, None, []
    slot_val = core.pop("lobby_slot")
    if not isinstance(slot_val, str) or slot_val.strip().lower() not in LOBBY_SLOTS:
        return (
            core,
            None,
            [f"lobby_slot={slot_val!r} not in {LOBBY_SLOTS}"],
        )
    return core, slot_val.strip().lower(), []


def build_scaffold_spec(
    name: str,
    archetype: str = "rush",
    *,
    slot: str | None = None,
    fairness_profile: str = DEFAULT_FAIRNESS_PROFILE,
    allow_slot_collision: bool = False,
) -> dict[str, Any]:
    """Create a validated `strategy-author.v1` JSON dict for the requested archetype."""
    if archetype not in ARCHETYPE_PRESETS:
        raise ValueError(
            f"Unknown archetype {archetype!r}; choose from {sorted(ARCHETYPE_PRESETS)}"
        )
    preset = ARCHETYPE_PRESETS[archetype]
    template = str(preset["template"])
    chosen_slot = (
        str(preset.get("default_slot", DEFAULT_CUSTOM_LOBBY_SLOT)) if slot is None else slot
    )
    resolved_slot, _warn = validate_custom_lobby_slot(
        chosen_slot, allow_collision=allow_slot_collision
    )
    axes = default_axes_for_template(template)
    for k, v in preset.get("axis_overrides", {}).items():
        if k in AUTHOR_AXES:
            axes[k] = float(v)
    author_core: dict[str, Any] = {
        "schema": AUTHOR_SCHEMA_VERSION,
        "id": _slugify_pack_id(name, template),
        "name": name.strip(),
        "template": template,
        "axes": {k: round(float(axes[k]), 2) for k in AUTHOR_AXES},
        "fallback": str(preset["fallback"]),
        "overrides": {"fairness_profile": str(fairness_profile)},
    }
    # Fail-closed verification that the generated strategy-author.v1 core is 100% schema-valid.
    AuthorSpec.from_dict(author_core)
    raw = dict(author_core)
    raw["lobby_slot"] = resolved_slot
    return raw


def _load_json_file(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Could not read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def _json_plain(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {str(k): _json_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_plain(v) for v in obj]
    return obj


def load_pack_or_author(
    path: Path | str,
    *,
    lobby_slot_override: str | None = None,
    check_fairness: bool = False,
) -> tuple[AIPackV2, dict[str, Any] | None, str]:
    """Load and validate either an `ai-pack.v2` JSON or a `strategy-author.v1` JSON.

    Strips and preserves creator-level `lobby_slot` on `strategy-author.v1` inputs
    before calling `compile_author_spec`. Returns `(pack_v2, operation_policy, format_label)`.
    """
    src = Path(path)
    raw = _load_json_file(src)
    if not isinstance(raw, Mapping):
        raise ValueError(f"Pack file {src} must be a JSON object")

    op_policy: dict[str, Any] | None = None
    if raw.get("schema") == AUTHOR_SCHEMA_VERSION:
        core, author_slot, slot_errors = _extract_author_lobby_slot(raw)
        if slot_errors:
            raise ValueError("; ".join(slot_errors))
        spec = AuthorSpec.from_dict(core)
        compiled = compile_author_spec(spec)
        pack_dict = compiled.pack_v2.to_dict()
        op_policy = _json_plain(compiled.operation_policy)
        if lobby_slot_override is not None:
            pack_dict["lobby_slot"] = str(lobby_slot_override).strip().lower()
        elif author_slot is not None:
            pack_dict["lobby_slot"] = author_slot
        src_fmt = AUTHOR_SCHEMA_VERSION
    else:
        pack_dict = dict(raw)
        if lobby_slot_override is not None:
            pack_dict["lobby_slot"] = str(lobby_slot_override).strip().lower()
        src_fmt = "ai-pack.v2"

    pack = validate_pack(pack_dict)
    if check_fairness:
        conflicts = check_pack_fairness_conflicts(pack)
        if conflicts:
            raise ValueError("Fairness conflicts: " + "; ".join(conflicts))
    return pack, op_policy, src_fmt


def validate_json_data(raw: Any) -> tuple[str, AIPackV2, list[str]]:
    """Validate either `strategy-author.v1` or `ai-pack.v2` data.

    Returns `(format_label, validated_pack_v2, errors)`.
    """
    if not isinstance(raw, Mapping):
        return "unknown", None, ["Root JSON value must be an object"]  # type: ignore[return-value]
    if raw.get("schema") == AUTHOR_SCHEMA_VERSION:
        core, author_slot, slot_errors = _extract_author_lobby_slot(raw)
        if slot_errors:
            return AUTHOR_SCHEMA_VERSION, None, slot_errors  # type: ignore[return-value]
        try:
            spec = AuthorSpec.from_dict(core)
            compiled = compile_author_spec(spec)
            pack_dict = compiled.pack_v2.to_dict()
            if author_slot is not None:
                pack_dict["lobby_slot"] = author_slot
            pack = validate_pack(pack_dict)
            conflicts = list(check_pack_fairness_conflicts(pack))
            return AUTHOR_SCHEMA_VERSION, pack, conflicts
        except (AuthorValidationError, PackValidationError) as exc:
            return AUTHOR_SCHEMA_VERSION, None, list(exc.errors)  # type: ignore[return-value]
    if raw.get("schema_version") == 2:
        try:
            pack = validate_pack(raw)
            conflicts = list(check_pack_fairness_conflicts(pack))
            return "ai-pack.v2", pack, conflicts
        except PackValidationError as exc:
            return "ai-pack.v2", None, list(exc.errors)  # type: ignore[return-value]
    return (
        "unknown",
        None,  # type: ignore[return-value]
        [
            "Unrecognized schema: expected either "
            f"'schema': {AUTHOR_SCHEMA_VERSION!r} or 'schema_version': 2"
        ],
    )


def _make_switch_sv(
    *,
    tick: int,
    gold: int,
    wood: int,
    food: int,
    own_units: Sequence[Mapping[str, Any]],
    enemy_units: Sequence[Mapping[str, Any]],
    enemy_buildings: Mapping[int, int] | None = None,
    own_lord_hp: int = 150000,
    fairness: str = "fair_human_strict",
) -> Any:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = wood
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 60
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = food
    bmap: dict[str, int] = {
        "1:8": 1,
        "1:19": 1,
        "1:26": 1,
        "2:8": 1,
    }
    for bt, cnt in (enemy_buildings or {}).items():
        bmap[f"2:{bt}"] = int(cnt)
    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": own_lord_hp},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
    ]
    raw_units.extend(dict(u) for u in own_units)
    raw_units.extend(dict(u) for u in enemy_units)
    raw_view = {
        "tick": tick,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": 8000,
                "population": 40,
                "housing": 48,
                "tax_level": 4,
                "rations": 2,
                "goods": goods,
            },
            {"slot": 2, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {f"1:{facts.PEASANT}": 14, f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
        "buildings": bmap,
    }
    return build_seat_view(
        raw_view,
        raw_units,
        {1: (100, 100), 2: (280, 280)},
        1,
        fairness=fairness,
    )


def _balance_unit_gold_costs(balance: str) -> dict[int, int]:
    key = str(balance).strip().lower()
    base = {int(k): int(v) for k, v in corpus.VANILLA.unit_gold_cost.items()}
    if key == "vanilla":
        return base
    if key == "ascension":
        for cand in _ASCENSION_CONFIG_CANDIDATES:
            if cand.is_file():
                asc_rules = corpus.probe.from_rebalancer_file(str(cand), base=corpus.VANILLA)
                return {int(k): int(v) for k, v in asc_rules.unit_gold_cost.items()}
        base.update(_ASCENSION_120_UNIT_GOLD_COSTS)
        return base
    raise ValueError(f"Unsupported balance {balance!r}; expected 'vanilla' or 'ascension'")


SIMULATE_GOLD_TIERS: tuple[int, ...] = (0, 2000, 3000, 10000)


def simulate_pack_switches(
    pack: AIPackV2,
    *,
    balance: str = "vanilla",
    unit_gold_costs: Mapping[int, int] | None = None,
    start_gold: int | None = None,
) -> dict[str, Any]:
    """Run an offline MindEngine posture sweep across canonical match regimes + crisis recovery."""
    bal = str(balance).strip().lower()
    if start_gold is not None and int(start_gold) < 0:
        raise ValueError(f"start_gold must be non-negative, got {start_gold!r}")
    eff_start_gold = int(start_gold) if start_gold is not None else None
    eff_costs = (
        {int(k): int(v) for k, v in unit_gold_costs.items()}
        if unit_gold_costs is not None
        else _balance_unit_gold_costs(bal)
    )
    raw_dwell = int(pack.portfolio.min_phase_dwell_ticks)
    dwell = max(400, raw_dwell)
    # Run multiple belief steps after dwell expires so Bayesian posture beliefs converge cleanly.
    step_ticks = (dwell + 200, dwell + 600, dwell + 1000)

    def _own_army(
        count: int, utype: int = facts.SWORDSMAN, hp: int = 12000
    ) -> list[dict[str, Any]]:
        return [
            {"nr": 10 + i, "owner": 1, "type": utype, "x": 115 + (i % 6), "y": 102, "health": hp}
            for i in range(count)
        ]

    neutral_spec: dict[str, Any] = {
        "ticks": (raw_dwell + 100,),
        "gold": 500,
        "wood": 80,
        "food": 80,
        "own_units": _own_army(4, facts.ARCHER, 5000),
        "enemy_units": [
            {
                "nr": 50 + i,
                "owner": 2,
                "type": facts.ARCHER,
                "x": 270 + i,
                "y": 270,
                "health": 5000,
            }
            for i in range(4)
        ],
        "enemy_buildings": {},
        "own_lord_hp": 150000,
    }
    crisis_spec: dict[str, Any] = {
        "ticks": (200,),
        "gold": 300,
        "wood": 30,
        "food": 40,
        "own_units": _own_army(2, facts.ARCHER, 4000),
        "enemy_units": [
            {
                "nr": 120 + i,
                "owner": 2,
                "type": facts.SWORDSMAN,
                "x": 104 + (i % 3),
                "y": 103 + (i // 3),
                "health": 18000,
            }
            for i in range(8)
        ],
        "enemy_buildings": {},
        "own_lord_hp": 40000,
    }

    scenarios: list[tuple[str, dict[str, Any]]] = [
        (
            "tight_budget",
            {
                "ticks": (raw_dwell + 100,),
                "gold": 310,
                "wood": 40,
                "food": 50,
                "own_units": _own_army(6, facts.ARAB_ARCHER, 5000),
                "enemy_units": [
                    {
                        "nr": 140 + i,
                        "owner": 2,
                        "type": facts.SLAVE,
                        "x": 132 + i,
                        "y": 100,
                        "health": 1500,
                    }
                    for i in range(8)
                ],
                "enemy_buildings": {},
                "own_lord_hp": 150000,
            },
        ),
        (
            "neutral",
            neutral_spec,
        ),
        (
            "rush",
            {
                "ticks": (dwell + 100, dwell + 300, dwell + 500),
                "gold": 350,
                "wood": 40,
                "food": 60,
                "own_units": _own_army(4, facts.ARCHER, 5000),
                "enemy_units": [
                    {
                        "nr": 60 + i,
                        "owner": 2,
                        "type": facts.MACEMAN,
                        "x": 122 + (i % 4),
                        "y": 112 + (i // 4),
                        "health": 12000,
                    }
                    for i in range(10)
                ],
                "enemy_buildings": {},
                "own_lord_hp": 150000,
            },
        ),
        (
            "boom",
            {
                "ticks": step_ticks,
                "gold": 1200,
                "wood": 150,
                "food": 120,
                "own_units": _own_army(18, facts.HORSE_ARCHER, 12000),
                "enemy_units": [
                    {"nr": 70, "owner": 2, "type": facts.ARCHER, "x": 276, "y": 276, "health": 4000}
                ],
                "enemy_buildings": {
                    facts.APPLE_FARM_TYPE: 10,
                    facts.HUT_TYPE: 8,
                    12: 6,
                },
                "own_lord_hp": 150000,
            },
        ),
        (
            "turtle",
            {
                "ticks": step_ticks,
                "gold": 1800,
                "wood": 220,
                "food": 200,
                "own_units": _own_army(6, facts.ARCHER, 6000),
                "enemy_units": [
                    {
                        "nr": 80 + i,
                        "owner": 2,
                        "type": facts.CROSSBOWMAN,
                        "x": 275 + (i % 4),
                        "y": 275 + (i // 4),
                        "health": 8000,
                    }
                    for i in range(12)
                ],
                "enemy_buildings": {
                    facts.TOWER_SQUARE_TYPE: 5,
                    facts.TOWER_ROUND_TYPE: 3,
                },
                "own_lord_hp": 150000,
            },
        ),
        (
            "siege",
            {
                "ticks": step_ticks,
                "gold": 400,
                "wood": 45,
                "food": 60,
                "own_units": _own_army(5, facts.ARCHER, 5000),
                "enemy_units": [
                    {
                        "nr": 90 + i,
                        "owner": 2,
                        "type": facts.CATAPULT if i < 4 else facts.SWORDSMAN,
                        "x": 132 + (i % 5),
                        "y": 118 + (i // 5),
                        "health": 15000,
                    }
                    for i in range(14)
                ],
                "enemy_buildings": {},
                "own_lord_hp": 150000,
            },
        ),
        ("home_crisis", crisis_spec),
        (
            "post_crisis_recovery",
            {
                "phases": (
                    (200, crisis_spec),
                    (240, neutral_spec),
                    (200 + raw_dwell + 100, neutral_spec),
                ),
            },
        ),
    ]

    cfg = EngineBridgeConfig(
        enabled=True,
        fairness_profile=pack.fairness_profile,
        wits_tier=pack.difficulty,
        telemetry_enabled=False,
        balance_auto_probe=False,
    )
    engine = MindEngine(pack, engine_config=cfg)
    results: list[dict[str, Any]] = []
    seen_aces: set[str] = set()
    seen_strategies: set[str] = set()

    for label, spec in scenarios:
        st = engine.new_state(1)
        st.last_switch_tick = 0
        bundle = None
        switched_any = False
        steps = spec["phases"] if "phases" in spec else tuple((t, spec) for t in spec["ticks"])
        final_gold = 0
        for t, step_spec in steps:
            step_gold = eff_start_gold if eff_start_gold is not None else int(step_spec["gold"])
            final_gold = step_gold
            sv = _make_switch_sv(
                tick=t,
                gold=step_gold,
                wood=step_spec["wood"],
                food=step_spec["food"],
                own_units=step_spec["own_units"],
                enemy_units=step_spec["enemy_units"],
                enemy_buildings=step_spec["enemy_buildings"],
                own_lord_hp=step_spec["own_lord_hp"],
                fairness=pack.fairness_profile,
            )
            bundle = engine.evaluate(
                sv,
                st,
                context=DecisionContext(monthly_wood_burn=20.0, unit_gold_costs=eff_costs),
            )
            switched_any = switched_any or bool(bundle.switched_ace)
        assert bundle is not None
        seen_aces.add(bundle.active_ace)
        seen_strategies.add(bundle.active_strategy)
        hyst_gate = next(
            (g for g in bundle.portfolio_intent.gates if g.gate_name == "portfolio.hysteresis"),
            None,
        )
        mil_params = dict(bundle.military_intent.params)
        primary_role = str(mil_params.get("primary_role") or "")
        role_unit = _ROLE_PRIMARY_UNIT.get(primary_role, facts.ARAB_ARCHER)
        role_unit_cost = int(eff_costs.get(role_unit, 60))
        affordable_primary = final_gold // max(1, role_unit_cost)
        chest_gate = next(
            (g for g in bundle.military_intent.gates if g.gate_name == "military.defence_chest"),
            None,
        )
        defence_chest = (
            float(chest_gate.inputs["required_chest"])
            if (chest_gate is not None and "required_chest" in chest_gate.inputs)
            else float(
                chest_gate.inputs.get("required_gold", mil_params.get("defence_chest_gold", 0.0))
                if chest_gate is not None
                else mil_params.get("defence_chest_gold", 0.0)
            )
        )
        results.append(
            {
                "scenario": label,
                "gold": final_gold,
                "active_ace": bundle.active_ace,
                "active_strategy": bundle.active_strategy,
                "switched_ace": switched_any,
                "dwell_passed": bool(bundle.portfolio_intent.params.get("dwell_passed", False)),
                "portfolio_action": bundle.portfolio_intent.action,
                "economy_action": bundle.economy_intent.action,
                "military_action": bundle.military_intent.action,
                "primary_role": primary_role,
                "primary_unit_cost": role_unit_cost,
                "affordable_primary_units": affordable_primary,
                "defence_chest_gold": round(defence_chest, 2),
                "margin": hyst_gate.inputs.get("margin") if hyst_gate is not None else 0.0,
                "strategy_scores": dict(bundle.portfolio_intent.params.get("strategy_scores", {})),
            }
        )

    out: dict[str, Any] = {
        "pack_id": pack.id,
        "pack_name": pack.name,
        "balance": bal,
        "unit_gold_costs": dict(sorted(eff_costs.items())),
        "primary_strategy": pack.portfolio.primary_strategy,
        "defined_aces": [a.id for a in pack.portfolio.aces],
        "distinct_aces_activated": sorted(seen_aces),
        "distinct_strategies_activated": sorted(seen_strategies),
        "switch_count": sum(1 for r in results if r["switched_ace"]),
        "scenarios": results,
    }
    if eff_start_gold is not None:
        out["start_gold"] = eff_start_gold
    return out


def simulate_pack_switches_both_balances(
    pack: AIPackV2, *, start_gold: int | None = None
) -> dict[str, Any]:
    """Compare MindEngine posture switching and military unit economics across Vanilla 1.41 and Ascension 1.2.0."""
    vanilla_rep = simulate_pack_switches(pack, balance="vanilla", start_gold=start_gold)
    ascension_rep = simulate_pack_switches(pack, balance="ascension", start_gold=start_gold)
    v_rows = {r["scenario"]: r for r in vanilla_rep["scenarios"]}
    a_rows = {r["scenario"]: r for r in ascension_rep["scenarios"]}
    divergent = [
        scen
        for scen in v_rows
        if (
            v_rows[scen]["active_ace"] != a_rows[scen]["active_ace"]
            or v_rows[scen]["active_strategy"] != a_rows[scen]["active_strategy"]
        )
    ]
    military_action_divergent = [
        scen
        for scen in v_rows
        if v_rows[scen]["military_action"] != a_rows[scen]["military_action"]
    ]
    military_divergent = [
        scen
        for scen in v_rows
        if (
            v_rows[scen]["military_action"] != a_rows[scen]["military_action"]
            or v_rows[scen]["primary_unit_cost"] != a_rows[scen]["primary_unit_cost"]
            or v_rows[scen]["affordable_primary_units"] != a_rows[scen]["affordable_primary_units"]
            or v_rows[scen]["defence_chest_gold"] != a_rows[scen]["defence_chest_gold"]
        )
    ]
    v_costs = vanilla_rep["unit_gold_costs"]
    a_costs = ascension_rep["unit_gold_costs"]
    cost_deltas = {
        uid: {"vanilla": v_costs.get(uid), "ascension": a_costs.get(uid)}
        for uid in sorted(set(v_costs) | set(a_costs))
        if v_costs.get(uid) != a_costs.get(uid)
    }
    comp: dict[str, Any] = {
        "pack_id": pack.id,
        "pack_name": pack.name,
        "primary_strategy": pack.portfolio.primary_strategy,
        "balances": {"vanilla": vanilla_rep, "ascension": ascension_rep},
        "divergent_scenarios": divergent,
        "military_action_divergent_scenarios": military_action_divergent,
        "military_divergent_scenarios": military_divergent,
        "unit_gold_cost_deltas": cost_deltas,
        "comparison_note": (
            "Portfolio ace switching is driven primarily by enemy posture/economy signals; "
            "unit gold cost deltas between Vanilla 1.41 and Ascension 1.2.0 act on military "
            "actions, defence-chest sizing, and primary-unit affordability."
        ),
    }
    if start_gold is not None:
        comp["start_gold"] = int(start_gold)
    return comp


def simulate_pack_switches_by_gold(
    pack: AIPackV2,
    *,
    balance: str = "vanilla",
    both_balances: bool = False,
    gold_tiers: Sequence[int] = SIMULATE_GOLD_TIERS,
) -> dict[str, Any]:
    """Run MindEngine switch sweeps across multiple SHC start-gold tiers (0/2k/3k/10k)."""
    tiers = tuple(int(g) for g in gold_tiers)
    if both_balances:
        per_tier: dict[str, Any] = {
            str(g): simulate_pack_switches_both_balances(pack, start_gold=g) for g in tiers
        }
        return {
            "pack_id": pack.id,
            "pack_name": pack.name,
            "primary_strategy": pack.portfolio.primary_strategy,
            "both_balances": True,
            "gold_tiers": list(tiers),
            "tiers": per_tier,
        }

    bal = str(balance).strip().lower()
    per_tier_single: dict[str, Any] = {
        str(g): simulate_pack_switches(pack, balance=bal, start_gold=g) for g in tiers
    }
    scenario_names = (
        [r["scenario"] for r in per_tier_single[str(tiers[0])]["scenarios"]] if tiers else []
    )
    divergent_across_gold: list[str] = []
    for scen in scenario_names:
        sigs = set()
        for g in tiers:
            row = next(r for r in per_tier_single[str(g)]["scenarios"] if r["scenario"] == scen)
            sigs.add(
                (
                    row["active_ace"],
                    row["active_strategy"],
                    row["economy_action"],
                    row["military_action"],
                )
            )
        if len(sigs) > 1:
            divergent_across_gold.append(scen)
    return {
        "pack_id": pack.id,
        "pack_name": pack.name,
        "balance": bal,
        "primary_strategy": pack.portfolio.primary_strategy,
        "gold_tiers": list(tiers),
        "tiers": per_tier_single,
        "divergent_scenarios_across_gold": divergent_across_gold,
    }


def _cmd_scaffold(args: argparse.Namespace) -> int:
    if args.slot is not None:
        _, warn = validate_custom_lobby_slot(args.slot, allow_collision=args.allow_slot_collision)
        if warn:
            print(f"WARNING: {warn}", file=sys.stderr)
    spec = build_scaffold_spec(
        args.name,
        args.archetype,
        slot=args.slot,
        allow_slot_collision=args.allow_slot_collision,
    )
    out_path = Path(args.out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(
        f"PASS scaffold: wrote {AUTHOR_SCHEMA_VERSION} ({args.archetype}, template={spec['template']}, "
        f"slot={spec['lobby_slot']}, fairness={spec['overrides']['fairness_profile']}) -> {out_path}"
    )
    return 0


def _cmd_compile(args: argparse.Namespace) -> int:
    raw = _load_json_file(Path(args.author_json))
    if not isinstance(raw, Mapping):
        print("FAIL compile: Root JSON value must be an object", file=sys.stderr)
        return 1
    core, author_slot, slot_errors = _extract_author_lobby_slot(raw)
    if slot_errors:
        print("FAIL compile:\n  - " + "\n  - ".join(slot_errors), file=sys.stderr)
        return 1
    try:
        res = compile_author_spec(core)
        pack_dict = res.pack_v2.to_dict()
        chosen_slot = args.slot if args.slot is not None else author_slot
        if chosen_slot is not None:
            resolved_slot, warn = validate_custom_lobby_slot(
                chosen_slot, allow_collision=args.allow_slot_collision
            )
            if warn:
                print(f"WARNING: {warn}", file=sys.stderr)
            pack_dict["lobby_slot"] = resolved_slot
        elif pack_dict.get("lobby_slot") in BUILTIN_LOBBY_SLOTS and pack_dict.get(
            "id"
        ) != BUILTIN_LOBBY_SLOTS.get(pack_dict.get("lobby_slot", "")):
            pack_dict["lobby_slot"] = DEFAULT_CUSTOM_LOBBY_SLOT
        validated = validate_pack(pack_dict)
        conflicts = check_pack_fairness_conflicts(validated)
    except (AuthorValidationError, PackValidationError, ValueError) as exc:
        print(f"FAIL compile: {exc}", file=sys.stderr)
        return 1
    if conflicts:
        print("FAIL compile: fairness conflicts:\n  - " + "\n  - ".join(conflicts), file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(pack_dict, indent=2) + "\n", encoding="utf-8")
    if args.policy_out:
        pol_path = Path(args.policy_out)
        pol_path.parent.mkdir(parents=True, exist_ok=True)
        pol_path.write_text(
            json.dumps(dict(res.operation_policy), indent=2, default=dict) + "\n",
            encoding="utf-8",
        )
    print(
        f"PASS compile: {validated.id} ({validated.name}) -> {out_path} "
        f"[slot={validated.lobby_slot}, fairness={validated.fairness_profile}, "
        f"primary={validated.portfolio.primary_strategy}, fp={res.pack_fingerprint[:12]}, "
        f"traces={len(res.scenario_traces)}]"
    )
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    path = Path(args.json_path)
    try:
        raw = _load_json_file(path)
    except ValueError as exc:
        print(f"FAIL validate: {exc}", file=sys.stderr)
        return 1
    fmt, pack, errors = validate_json_data(raw)
    if errors or pack is None:
        print(f"FAIL validate ({fmt}) {path}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    builtin_owner = BUILTIN_LOBBY_SLOTS.get(pack.lobby_slot)
    if builtin_owner is not None and pack.id != builtin_owner:
        print(
            f"WARNING: lobby_slot {pack.lobby_slot!r} collides with built-in personality "
            f"{builtin_owner!r}; choose a free slot from {list(FREE_LOBBY_SLOTS)}.",
            file=sys.stderr,
        )
    aces = ", ".join(f"{a.id}:{a.strategy}({a.weight:.2f})" for a in pack.portfolio.aces)
    print(
        f"PASS validate ({fmt}): id={pack.id}, name={pack.name!r}, slot={pack.lobby_slot}, "
        f"fairness={pack.fairness_profile}, primary={pack.portfolio.primary_strategy}, "
        f"aces=[{aces}]"
    )
    return 0


def _print_single_switch_report(report: Mapping[str, Any]) -> None:
    gold_tag = f", start_gold={report['start_gold']}" if "start_gold" in report else ""
    print(
        f"Switch Simulation: {report['pack_name']} ({report['pack_id']}) "
        f"[primary={report['primary_strategy']}{gold_tag}]"
    )
    print(
        f"{'Scenario':<21} {'Active Ace':<20} {'Active Strategy':<24} {'Switched':<9} {'Margin':>7}"
    )
    print("-" * 85)
    for row in report["scenarios"]:
        print(
            f"{row['scenario']:<21} {row['active_ace']:<20} {row['active_strategy']:<24} "
            f"{str(row['switched_ace']):<9} {float(row['margin']):>7.3f}"
        )
    print("-" * 85)
    print(
        f"Distinct aces reached: {len(report['distinct_aces_activated'])}/"
        f"{len(report['defined_aces'])} ({', '.join(report['distinct_aces_activated'])})"
    )


def _print_both_balances_report(comp: Mapping[str, Any]) -> None:
    gold_tag = f", start_gold={comp['start_gold']}" if "start_gold" in comp else ""
    print(
        f"Switch Simulation (Vanilla vs Ascension): {comp['pack_name']} ({comp['pack_id']}) "
        f"[primary={comp['primary_strategy']}{gold_tag}]"
    )
    for bal_name in ("vanilla", "ascension"):
        rep = comp["balances"][bal_name]
        print(f"\n[{bal_name.upper()}]")
        print(
            f"{'Scenario':<21} {'Active Ace':<18} {'Active Strategy':<22} "
            f"{'Switched':<9} {'Chest':>7} {'Margin':>7}"
        )
        print("-" * 90)
        for row in rep["scenarios"]:
            print(
                f"{row['scenario']:<21} {row['active_ace']:<18} {row['active_strategy']:<22} "
                f"{str(row['switched_ace']):<9} {float(row['defence_chest_gold']):>7.1f} "
                f"{float(row['margin']):>7.3f}"
            )
        print(
            f"Distinct aces reached ({bal_name}): {len(rep['distinct_aces_activated'])}/"
            f"{len(rep['defined_aces'])} ({', '.join(rep['distinct_aces_activated'])})"
        )
    print(
        "\nDivergent ace/strategy scenarios (vanilla vs ascension): "
        + (", ".join(comp["divergent_scenarios"]) if comp["divergent_scenarios"] else "none")
    )
    print(
        "Divergent military action scenarios (vanilla vs ascension): "
        + (
            ", ".join(comp["military_action_divergent_scenarios"])
            if comp["military_action_divergent_scenarios"]
            else "none"
        )
    )
    print(
        "Divergent military/economics scenarios (vanilla vs ascension): "
        + (
            ", ".join(comp["military_divergent_scenarios"])
            if comp["military_divergent_scenarios"]
            else "none"
        )
    )
    delta_parts = [
        f"u{uid}:{d['vanilla']}->{d['ascension']}"
        for uid, d in sorted(comp["unit_gold_cost_deltas"].items())
    ]
    print(
        f"Unit gold cost deltas ({len(delta_parts)} units, vanilla -> ascension): "
        + (", ".join(delta_parts) if delta_parts else "none")
    )
    print(f"Note: {comp['comparison_note']}")


def _cmd_simulate_switches(args: argparse.Namespace) -> int:
    path = Path(args.pack_json)
    try:
        raw = _load_json_file(path)
    except ValueError as exc:
        print(f"FAIL simulate-switches: {exc}", file=sys.stderr)
        return 1
    fmt, pack, errors = validate_json_data(raw)
    if errors or pack is None:
        print(f"FAIL simulate-switches ({fmt}) {path}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    gold_arg = getattr(args, "gold", None)
    if gold_arg == "all":
        multi = simulate_pack_switches_by_gold(
            pack,
            both_balances=bool(args.both_balances),
        )
        if args.json:
            print(json.dumps(multi, indent=2))
            return 0
        for g in multi["gold_tiers"]:
            print(f"\n=== Start Gold Tier: {g} ===")
            if args.both_balances:
                _print_both_balances_report(multi["tiers"][str(g)])
            else:
                _print_single_switch_report(multi["tiers"][str(g)])
        if not args.both_balances:
            div_g = multi.get("divergent_scenarios_across_gold") or []
            print(
                "\nDivergent scenarios across gold tiers: "
                + (", ".join(div_g) if div_g else "none")
            )
        return 0

    start_gold = int(gold_arg) if gold_arg is not None else None
    if args.both_balances:
        comp = simulate_pack_switches_both_balances(pack, start_gold=start_gold)
        if args.json:
            print(json.dumps(comp, indent=2))
            return 0
        _print_both_balances_report(comp)
        return 0

    report = simulate_pack_switches(pack, start_gold=start_gold)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    _print_single_switch_report(report)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="creator",
        description="Stronghold Crusader AI Strategy Author CLI (strategy-author.v1 / ai-pack.v2).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scaf = sub.add_parser("scaffold", help="Generate a starter strategy-author.v1 JSON file.")
    p_scaf.add_argument("out_path", help="Destination path for the author JSON file.")
    p_scaf.add_argument("--name", required=True, help="Human-readable AI personality name.")
    p_scaf.add_argument(
        "--archetype",
        choices=tuple(ARCHETYPE_PRESETS.keys()),
        default="rush",
        help="Starter archetype preset (default: rush).",
    )
    p_scaf.add_argument(
        "--slot",
        default=None,
        help=(
            "SHC lobby slot for this custom AI (defaults to a free non-colliding slot; "
            f"free slots: {', '.join(FREE_LOBBY_SLOTS)})."
        ),
    )
    p_scaf.add_argument(
        "--allow-slot-collision",
        action="store_true",
        default=False,
        help="Warn instead of failing if --slot collides with a built-in personality slot.",
    )
    p_scaf.set_defaults(func=_cmd_scaffold)

    p_comp = sub.add_parser("compile", help="Compile strategy-author.v1 into ai-pack.v2 JSON.")
    p_comp.add_argument("author_json", help="Input strategy-author.v1 JSON path.")
    p_comp.add_argument("--out", required=True, help="Output ai-pack.v2 JSON path.")
    p_comp.add_argument(
        "--slot",
        default=None,
        help="Optional SHC lobby slot override for the compiled ai-pack.v2 pack.",
    )
    p_comp.add_argument(
        "--allow-slot-collision",
        action="store_true",
        default=False,
        help="Warn instead of failing if --slot collides with a built-in personality slot.",
    )
    p_comp.add_argument(
        "--policy-out",
        default=None,
        help="Optional output path for the compiled operation policy JSON.",
    )
    p_comp.set_defaults(func=_cmd_compile)

    p_val = sub.add_parser("validate", help="Validate strategy-author.v1 or ai-pack.v2 JSON.")
    p_val.add_argument("json_path", help="Path to JSON file to validate.")
    p_val.set_defaults(func=_cmd_validate)

    p_sim = sub.add_parser(
        "simulate-switches",
        help="Run an offline posture sweep through MindEngine and report ace switches.",
    )
    p_sim.add_argument("pack_json", help="Path to ai-pack.v2 or strategy-author.v1 JSON.")
    p_sim.add_argument(
        "--gold",
        choices=("0", "2000", "3000", "10000", "all"),
        default=None,
        help="Optional start-gold tier to simulate (0, 2000, 3000, 10000, or all).",
    )
    p_sim.add_argument(
        "--both-balances",
        action="store_true",
        default=False,
        help="Compare Vanilla 1.41 and Ascension balance switching side by side.",
    )
    p_sim.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    p_sim.set_defaults(func=_cmd_simulate_switches)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
