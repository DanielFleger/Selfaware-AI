#!/usr/bin/env python3
"""Standalone Strategy Authoring CLI (`strategy-author.v1` -> `ai-pack.v2`).

Provides six offline subcommands for creating, validating, compiling, comparing,
testing, and packaging declarative Stronghold Crusader AI personalities:
  - `scaffold`: generate a starter `strategy-author.v1` JSON from an archetype
  - `compile`: compile `strategy-author.v1` -> schema-validated `ai-pack.v2`
  - `validate`: strictly validate `strategy-author.v1` or `ai-pack.v2` + dead-knob audit
  - `simulate-switches`: run a balance-aware offline MindEngine sweep reporting
    active aces/strategies plus economy, military, and castle actions across
    Vanilla 1.41 vs Ascension 1.2.0 and 0k/2k/3k/10k start gold
  - `diff`: compare two packs' parameter deltas and behavioral switch differences
    across Vanilla 1.41 and Ascension 1.2.0
  - `package`: build and validate a standalone UCP 3.0.8 personality plugin
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def _prioritize_repo_root() -> None:
    """Keep `REPO_ROOT` at `sys.path[0]` so live repo modules always precede `site-packages`."""
    repo_str = str(REPO_ROOT)
    repo_norm = os.path.normcase(os.path.abspath(repo_str))
    if (
        not sys.path
        or not sys.path[0]
        or os.path.normcase(os.path.abspath(sys.path[0])) != repo_norm
    ):
        sys.path[:] = [
            p for p in sys.path if not p or os.path.normcase(os.path.abspath(p)) != repo_norm
        ]
        sys.path.insert(0, repo_str)


_prioritize_repo_root()

from ai import corpus, facts  # noqa: E402
from ai.brain import army  # noqa: E402
from ai.corpus import openshc_physics as shc_physics  # noqa: E402
from ai.corpus import schema as corpus_schema  # noqa: E402
from ai.mind.author import (  # noqa: E402
    AUTHOR_AXES,
    AUTHOR_SCHEMA_VERSION,
    UNIMPLEMENTED_RUNTIME_KNOBS,
    AuthorSpec,
    AuthorValidationError,
    _slugify_pack_id,
    compile_author_spec,
    default_axes_for_template,
)
from ai.mind.decision import (  # noqa: E402
    CAMPFIRE_CAPACITY,
    LORD_CRITICAL_HP_FRAC,
    TELEMETRY_ONLY_FIELDS,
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

# Explicit single-source catalog of authoring/runtime knobs that are telemetry-only / unwired
# in live `ai/run.py` execution. Exposed cleanly so both `creator validate` and Mind->Hand
# contract tests share one honest inventory.
TELEMETRY_ONLY_KNOBS: Mapping[str, str] = MappingProxyType(
    {
        "economy.relocate_stockpile": UNIMPLEMENTED_RUNTIME_KNOBS["economy.relocate_stockpile"],
        "difficulty.lookahead_depth": UNIMPLEMENTED_RUNTIME_KNOBS["lookahead_depth"],
        "lookahead_depth": UNIMPLEMENTED_RUNTIME_KNOBS["lookahead_depth"],
    }
)

# MindEngine `DecisionBundle` outputs explicitly classified as telemetry/metadata-only
# (not consumed as live Hand actuators in `ai/run.py`), unified directly with
# `ai.mind.decision.TELEMETRY_ONLY_FIELDS` so both contract & creator audits stay in lockstep.
_TELEMETRY_ONLY_MIND_OUTPUT_DESCRIPTIONS: dict[str, str] = {
    f"{domain}_intent.params.{field_name}": (
        f"Telemetry/diagnostic {domain} Mind output (audit/logging/creator only; not a Hand actuator)."
    )
    for domain, field_names in TELEMETRY_ONLY_FIELDS.items()
    for field_name in field_names
}
_TELEMETRY_ONLY_MIND_OUTPUT_DESCRIPTIONS.update(
    {
        "economy_intent.params.relocate_stockpile": UNIMPLEMENTED_RUNTIME_KNOBS[
            "economy.relocate_stockpile"
        ],
        "portfolio_intent.params.lookahead_depth": UNIMPLEMENTED_RUNTIME_KNOBS["lookahead_depth"],
    }
)
TELEMETRY_ONLY_MIND_OUTPUTS: Mapping[str, str] = MappingProxyType(
    _TELEMETRY_ONLY_MIND_OUTPUT_DESCRIPTIONS
)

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

# Offline Ascension 1.2.0 economic/fortification deltas from `ascension_ai.json` so balance-aware
# payback, wood burn, and tower ROI stay 100% consistent even when the sibling checkout is absent.
_ASCENSION_120_RESOURCE_BUY: Mapping[int, int] = {
    2: 15,  # RT_WOOD (5-lot: 3g/ea vs Vanilla 4g/ea)
    3: 180,  # RT_HOPS
    6: 270,  # RT_IRON
    7: 200,  # RT_PITCH
    11: 55,  # RT_CHEESE
    14: 240,  # RT_ALE
    16: 145,  # RT_FLOUR
    17: 180,  # RT_BOW
    18: 270,  # RT_CROSSBOW
    19: 90,  # RT_SPEAR
    21: 300,  # RT_MACE
    22: 350,  # RT_SWORD
    23: 160,  # RT_LEATHERARMOR
    24: 400,  # RT_IRONARMOR
}
_ASCENSION_120_RESOURCE_SELL: Mapping[int, int] = {
    3: 90,
    6: 135,
    7: 75,
    9: 50,
    11: 30,
    12: 15,
    13: 15,
    14: 120,
    16: 75,
    17: 90,  # RT_BOW (18g/ea vs Vanilla 15g/ea)
    19: 45,
    22: 155,
    24: 180,
}
_ASCENSION_120_RESOURCE_DELIVERY: Mapping[int, int] = {
    6: 2,  # RT_IRON double pickup
    11: 4,  # RT_CHEESE
    23: 2,  # RT_LEATHERARMOR
}
_ASCENSION_120_BUILDING_COSTS: Mapping[int, tuple[int, int, int, int, int]] = {
    1: (5, 0, 0, 0, 0),  # BT_HOVEL
    3: (5, 0, 0, 0, 0),  # BT_WOODCUTTERSHUT
    5: (40, 0, 0, 0, 0),  # BT_IRONMINE
    6: (25, 0, 0, 0, 0),  # BT_PITCHRIG
    8: (0, 0, 0, 0, 50),  # BT_MERCENARYPOST
    9: (0, 10, 0, 0, 0),  # BT_BARRACKS
    12: (18, 0, 0, 0, 100),  # BT_FLETCHER
    20: (25, 0, 0, 0, 0),  # BT_QUARRY
    26: (0, 0, 0, 0, 0),  # BT_MARKETPLACE
    30: (13, 0, 0, 0, 15),  # BT_WHEATFARM
    31: (10, 0, 0, 0, 35),  # BT_HOPSFARM
    32: (3, 0, 0, 0, 15),  # BT_APPLEFARM
    33: (7, 0, 0, 0, 15),  # BT_DAIRYFARM
    45: (0, 18, 0, 0, 0),  # BT_GATEHOUSELARGE
    75: (0, 6, 0, 0, 0),  # BT_TOWER2
    76: (0, 12, 0, 0, 0),  # BT_TOWER3
    77: (0, 25, 0, 0, 0),  # BT_TOWER4
}
_ASCENSION_120_FEAR_PROD: tuple[int, ...] = (180, 164, 148, 132, 116, 100, 92, 84, 76, 68, 60)

_CHAIN_BUILDING_ID: Mapping[str, int] = {
    "apple": corpus_schema.BT_APPLEFARM,
    "dairy": corpus_schema.BT_DAIRYFARM,
    "wood": corpus_schema.BT_WOODCUTTERSHUT,
    "stone": corpus_schema.BT_QUARRY,
    "iron": corpus_schema.BT_IRONMINE,
    "bows": corpus_schema.BT_FLETCHER,
    "crossbows": corpus_schema.BT_FLETCHER,
}
_CHAIN_WORKERS: Mapping[str, float] = {
    "apple": 1.0,
    "dairy": 1.0,
    "wood": 1.0,
    "stone": 4.0,
    "iron": 2.0,
    "bows": 1.0,
    "crossbows": 1.0,
}

# Realistic SHC enclosure perimeter floor for real maps (e.g. Green Haven ring ~225 tiles).
_MIN_REAL_CASTLE_PERIMETER = 80
_TYPICAL_ENCLOSE_PERIMETER_MIN = 110
_MIN_REALISTIC_MIDGAME_PAYBACK_MONTHS = 5.0
_MIN_WORKSHOP_PAYBACK_MONTHS = 10.0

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
        "axis_overrides": {"tempo": 88.0, "investment": 14.0, "commitment": 82.0, "fronts": 85.0},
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


_UNIT_SHORT_NAMES: Mapping[int, str] = MappingProxyType(
    {
        facts.ARCHER: "EuroArch",
        facts.CROSSBOWMAN: "Xbow",
        facts.SPEARMAN: "Spear",
        facts.PIKEMAN: "Pike",
        facts.MACEMAN: "Mace",
        facts.SWORDSMAN: "EuroSw",
        facts.KNIGHT: "Knight",
        facts.ENGINEER: "Eng",
        facts.ARAB_ARCHER: "ArabArch",
        facts.SLAVE: "Slave",
        facts.SLINGER: "Slinger",
        facts.ASSASSIN: "Assn",
        facts.HORSE_ARCHER: "HArch",
        facts.ARAB_SWORDSMAN: "ArabSw",
        facts.FIRE_THROWER: "FireThr",
    }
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
    own_team: int = 1,
    allies: Sequence[Mapping[str, Any]] = (),
    enemies: Sequence[Mapping[str, Any]] | None = None,
    own_buildings: Mapping[int, int] | None = None,
    idle_peasants: int = 14,
) -> Any:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = wood
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 60
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = food
    bmap: dict[str, int] = {}
    eff_own_b = (
        dict(own_buildings)
        if own_buildings is not None
        else {facts.POST_TYPE: 1, facts.GRANARY_TYPE: 1, facts.MARKET_TYPE: 1}
    )
    for bt, cnt in eff_own_b.items():
        if cnt:
            bmap[f"1:{int(bt)}"] = int(cnt)

    players: list[dict[str, Any]] = [
        {
            "slot": 1,
            "team": int(own_team),
            "seat_kind": "samurai",
            "popularity": 8000,
            "population": 40,
            "housing": 48,
            "tax_level": 4,
            "rations": 2,
            "goods": goods,
        }
    ]
    keeps: dict[int, tuple[int, int]] = {1: (100, 100)}
    unit_counts: dict[str, int] = {
        f"1:{facts.PEASANT}": int(idle_peasants),
        f"1:{facts.LORD}": 1,
    }
    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": own_lord_hp},
    ]
    next_lord_nr = 2
    for ally in allies:
        aslot = int(ally["slot"])
        akeep = tuple(ally.get("keep", (180, 100)))
        keeps[aslot] = (int(akeep[0]), int(akeep[1]))
        players.append(
            {
                "slot": aslot,
                "team": int(ally.get("team", own_team)),
                "seat_kind": "human",
                "goods": [0] * 24,
            }
        )
        bmap[f"{aslot}:{facts.POST_TYPE}"] = 1
        unit_counts[f"{aslot}:{facts.LORD}"] = 1
        raw_units.append(
            {
                "nr": next_lord_nr,
                "owner": aslot,
                "type": facts.LORD,
                "x": keeps[aslot][0],
                "y": keeps[aslot][1],
                "health": int(ally.get("lord_hp", 150000)),
            }
        )
        next_lord_nr += 1
        for u in ally.get("units", ()):
            raw_units.append(dict(u))

    eff_enemies = (
        list(enemies)
        if enemies is not None
        else [{"slot": 2, "team": 2, "keep": (280, 280), "lord_hp": 150000}]
    )
    for enemy in eff_enemies:
        eslot = int(enemy["slot"])
        ekeep = tuple(enemy.get("keep", (280, 280)))
        keeps[eslot] = (int(ekeep[0]), int(ekeep[1]))
        players.append(
            {
                "slot": eslot,
                "team": int(enemy.get("team", 2)),
                "seat_kind": "human",
                "goods": [0] * 24,
            }
        )
        bmap[f"{eslot}:{facts.POST_TYPE}"] = 1
        for bt, cnt in (enemy.get("buildings") or {}).items():
            bmap[f"{eslot}:{int(bt)}"] = int(cnt)
        unit_counts[f"{eslot}:{facts.LORD}"] = 1
        raw_units.append(
            {
                "nr": next_lord_nr,
                "owner": eslot,
                "type": facts.LORD,
                "x": keeps[eslot][0],
                "y": keeps[eslot][1],
                "health": int(enemy.get("lord_hp", 150000)),
            }
        )
        next_lord_nr += 1

    if enemy_buildings:
        primary_e = int(eff_enemies[0]["slot"]) if eff_enemies else 2
        for bt, cnt in enemy_buildings.items():
            bmap[f"{primary_e}:{int(bt)}"] = int(cnt)

    for u in own_units:
        raw_units.append(dict(u))
        ut = int(u["type"])
        key = f"1:{ut}"
        unit_counts[key] = unit_counts.get(key, 0) + 1
    for u in enemy_units:
        raw_units.append(dict(u))
        uo = int(u["owner"])
        ut = int(u["type"])
        key = f"{uo}:{ut}"
        unit_counts[key] = unit_counts.get(key, 0) + 1

    raw_view = {
        "tick": tick,
        "players": players,
        "units": unit_counts,
        "buildings": bmap,
    }
    return build_seat_view(
        raw_view,
        raw_units,
        keeps,
        1,
        fairness=fairness,
    )


def _balance_ruleset(balance: str) -> corpus_schema.LiveRuleset:
    """Resolve full OpenSHC `LiveRuleset` for `'vanilla'` or `'ascension'`.

    For `'ascension'`, prefers an installed sibling `Hillclimb-Ascension` balance JSON when
    present and otherwise loads the self-contained canonical Ascension 1.2.0 preset embedded
    at `ai/corpus/presets/ascension_1_2_0.json` (producing exact canonical fingerprint
    `e20b0f382b0a7742` even on clean checkouts with no sibling game folders).
    """
    key = str(balance).strip().lower()
    if key == "vanilla":
        return corpus.VANILLA
    if key == "ascension":
        for cand in _ASCENSION_CONFIG_CANDIDATES:
            if cand.is_file():
                return corpus.probe.from_rebalancer_file(str(cand), base=corpus.VANILLA)
        if corpus.CANONICAL_ASCENSION_PRESET_PATH.is_file():
            return corpus.load_canonical_ascension_rules()
        base = corpus.VANILLA
        unit_costs = {int(k): int(v) for k, v in base.unit_gold_cost.items()}
        unit_costs.update(_ASCENSION_120_UNIT_GOLD_COSTS)
        res_buy = dict(base.resource_buy)
        res_buy.update(_ASCENSION_120_RESOURCE_BUY)
        res_sell = dict(base.resource_sell)
        res_sell.update(_ASCENSION_120_RESOURCE_SELL)
        res_deliv = dict(base.resource_delivery)
        res_deliv.update(_ASCENSION_120_RESOURCE_DELIVERY)
        bld_costs = dict(base.building_costs)
        bld_costs.update(_ASCENSION_120_BUILDING_COSTS)
        fear_cfg = dataclasses.replace(base.fear, productivity=_ASCENSION_120_FEAR_PROD)
        return dataclasses.replace(
            base,
            name="ascension_120_offline_fallback",
            unit_gold_cost=MappingProxyType(unit_costs),
            resource_buy=MappingProxyType(res_buy),
            resource_sell=MappingProxyType(res_sell),
            resource_delivery=MappingProxyType(res_deliv),
            building_costs=MappingProxyType(bld_costs),
            fear=fear_cfg,
        )
    raise ValueError(f"Unsupported balance {balance!r}; expected 'vanilla' or 'ascension'")


def _balance_unit_gold_costs(balance: str) -> dict[int, int]:
    rules = _balance_ruleset(balance)
    return {int(k): int(v) for k, v in rules.unit_gold_cost.items()}


def _chain_payback_months(
    rules: corpus_schema.LiveRuleset,
    chain: str,
    *,
    fear_level: int = -5,
    dist: float = 12.0,
) -> float:
    """Compute live marginal payback in game-months from OpenSHC ruleset building/resource physics."""
    bid = _CHAIN_BUILDING_ID[chain]
    w, st, ir, pi, g = rules.building_cost(bid)
    cost_gold = (
        float(g)
        + float(w) * rules.buy_unit_price(corpus_schema.RT_WOOD)
        + float(st) * rules.buy_unit_price(corpus_schema.RT_STONE)
        + float(ir) * rules.buy_unit_price(corpus_schema.RT_IRON)
        + float(pi) * rules.buy_unit_price(corpus_schema.RT_PITCH)
    )
    if cost_gold <= 0.0:
        return 0.5
    per_worker = shc_physics.worker_cycle_prior(
        chain, dist, rules, fear_level=fear_level, skirmish=True
    )
    monthly_gain = per_worker * _CHAIN_WORKERS.get(chain, 1.0)
    if monthly_gain <= 0.0:
        return 36.0
    return round(max(0.5, min(36.0, cost_gold / monthly_gain)), 2)


def _build_scenario_context(
    pack: AIPackV2,
    rules: corpus_schema.LiveRuleset,
    unit_costs: Mapping[int, int],
    *,
    scenario_label: str,
    step_gold: int,
    start_gold: int | None,
) -> DecisionContext:
    """Build a balance-aware `DecisionContext` from live ruleset costs, payback, and geometry."""
    fear_eco = int(pack.economy.fear_factor_eco_target)
    use_workshops = pack.economy.weapon_prod_vs_merc_bias >= 0.45

    # Select realistic candidate economic expansion chain for the scenario & gold tier.
    if scenario_label in ("boom", "turtle"):
        cand_chain = "crossbows" if use_workshops else "iron"
    elif scenario_label in ("neutral", "post_crisis_recovery"):
        if start_gold is not None and start_gold == 0:
            cand_chain = "dairy"
        elif start_gold is not None and start_gold >= 10000:
            cand_chain = "crossbows"
        else:
            cand_chain = "crossbows" if use_workshops else "stone"
    elif scenario_label == "tight_budget":
        cand_chain = "iron" if (start_gold is not None and start_gold >= 3000) else "stone"
    elif scenario_label in ("rush", "siege"):
        cand_chain = "dairy"
    else:  # home_crisis
        cand_chain = "apple"

    payback_months = _chain_payback_months(rules, cand_chain, fear_level=fear_eco, dist=12.0)

    # Live fletcher net margins per crafted weapon using ruleset wood buy & weapon sell prices.
    wood_buy = rules.buy_unit_price(corpus_schema.RT_WOOD)
    xbow_margin = round(
        rules.sell_unit_price(corpus_schema.RT_CROSSBOW) - 3.0 * wood_buy,
        2,
    )
    bow_margin = round(
        rules.sell_unit_price(corpus_schema.RT_BOW) - 2.0 * wood_buy,
        2,
    )

    # Monthly wood burn priced directly from ruleset building wood costs (hovel + hut + farms + workshop).
    hovel_w = rules.building_cost(corpus_schema.BT_HOVEL)[0]
    hut_w = rules.building_cost(corpus_schema.BT_WOODCUTTERSHUT)[0]
    dairy_w = rules.building_cost(corpus_schema.BT_DAIRYFARM)[0]
    fletcher_w = rules.building_cost(corpus_schema.BT_FLETCHER)[0]
    base_burn = float(hovel_w + hut_w + dairy_w)
    if scenario_label in ("boom", "turtle"):
        base_burn += float(fletcher_w)
    if start_gold is not None and start_gold >= 10000:
        base_burn *= 1.35
    elif start_gold is not None and start_gold == 0:
        base_burn *= 0.70
    elif step_gold < 350:
        base_burn *= 0.85
    monthly_wood_burn = round(max(10.0, base_burn), 2)

    # Balance-aware tower ROI (Ascension reduces Tower4 stone 35->25, Tower2 10->6, Tower3 15->12).
    van_t4_stone = float(max(1, corpus.VANILLA.building_cost(corpus_schema.BT_TOWER4)[1]))
    cur_t4_stone = float(max(1, rules.building_cost(corpus_schema.BT_TOWER4)[1]))
    tower_cost_ratio = van_t4_stone / cur_t4_stone
    base_tower = 0.60 if scenario_label in ("turtle", "siege", "home_crisis") else 0.50
    tower_base_value = round(min(1.10, base_tower * tower_cost_ratio), 4)

    # Balance-aware wall ROI (gatehouse & tower stone economics).
    van_gate_stone = float(max(1, corpus.VANILLA.building_cost(corpus_schema.BT_GATEHOUSELARGE)[1]))
    cur_gate_stone = float(max(1, rules.building_cost(corpus_schema.BT_GATEHOUSELARGE)[1]))
    wall_base_value = round(0.55 * (van_gate_stone / cur_gate_stone), 4)

    # Scenario-realistic castle geometry & phase progression.
    if scenario_label in ("boom", "turtle"):
        castle_phase = "SECURE_FRONT"
        perimeter = 200 if scenario_label == "turtle" else 175
        granary_exposed = False
    elif scenario_label in ("siege", "home_crisis"):
        castle_phase = "SECURE_FRONT"
        perimeter = 165
        granary_exposed = False
    else:
        castle_phase = "PROTECT_VITALS"
        perimeter = 140
        granary_exposed = True

    moat_base_roi = 0.62 if scenario_label in ("rush", "home_crisis", "turtle") else 0.52
    if scenario_label == "ffa_weak_neighbor":
        open_fronts = 3
    elif scenario_label == "2v2_ally_crisis":
        open_fronts = 2
    else:
        open_fronts = 3 if (start_gold is not None and start_gold >= 10000) else 2
    ally_under_attack = scenario_label == "2v2_ally_crisis"
    ally_tribute_requested = scenario_label == "2v2_ally_crisis"

    return DecisionContext(
        crossbow_net_margin=xbow_margin,
        bow_net_margin=bow_margin,
        candidate_eco_payback_months=payback_months,
        monthly_wood_burn=monthly_wood_burn,
        castle_perimeter_tiles=perimeter,
        current_castle_phase=castle_phase,
        granary_exposed=granary_exposed,
        moat_base_roi=moat_base_roi,
        tower_base_value=tower_base_value,
        wall_base_value=wall_base_value,
        open_front_targets=open_fronts,
        ally_under_attack=ally_under_attack,
        ally_tribute_requested=ally_tribute_requested,
        unit_gold_costs=unit_costs,
        rules=rules,
    )


def evaluate_hand_dry_run(
    pack: AIPackV2,
    bundle: Any,
    rules: corpus_schema.LiveRuleset,
    *,
    gold: int,
    idle_peasants: int = 14,
    own_units: Sequence[Mapping[str, Any]] = (),
    enemy_units: Sequence[Mapping[str, Any]] = (),
    buildings: Mapping[int, int] | None = None,
    goods: Mapping[int, int] | None = None,
    unit_gold_costs: Mapping[int, int] | None = None,
    n_enemies: int = 1,
    has_ally: bool = False,
    ally_under_attack: bool = False,
    near_own_wooden: bool = True,
    army_cap_override: int | None = None,
) -> dict[str, Any]:
    """Run real Hand recruitment, budget/chest gating, and tribute dry-run for a Mind bundle.

    Uses live `army.choose_role_unit(...)`, real Mercenary Post / Barracks availability,
    defence chest reserves, army cap scaling, and `team.tribute_surplus_share` gating so
    creators see either the exact recruited unit + count OR the exact Hand refusal reason!
    """
    eff_costs = (
        {int(k): int(v) for k, v in unit_gold_costs.items()}
        if unit_gold_costs is not None
        else {int(k): int(v) for k, v in rules.unit_gold_cost.items()}
    )
    live_fight = army.fight_for_rules(rules)
    bmap = (
        {int(k): int(v) for k, v in buildings.items()}
        if buildings is not None
        else {facts.POST_TYPE: 1, facts.GRANARY_TYPE: 1, facts.MARKET_TYPE: 1}
    )
    gmap = {int(k): int(v) for k, v in (goods or {}).items()}
    has_merc_post = int(bmap.get(facts.POST_TYPE, 0)) >= 1
    has_barracks = (
        int(bmap.get(facts.BARRACKS_TYPE, 0)) >= 1 and int(bmap.get(facts.ARMOURY_TYPE, 0)) >= 1
    )

    mil_intent = bundle.military_intent
    mil_action = str(mil_intent.action or "")
    mil_params = dict(mil_intent.params)
    team_intent = bundle.team_intent
    team_action = str(team_intent.action or "")
    team_params = dict(team_intent.params)
    active_strategy = str(bundle.active_strategy or "")

    primary_role = str(mil_params.get("primary_role") or "ranged_dps")
    is_emergency = mil_action in ("defend_home", "emergency_home_defense")

    standing_combat = sum(1 for u in own_units if int(u.get("type", 0)) != facts.LORD)
    n_e = max(1, int(n_enemies))
    excess_gold = max(0, int(gold) - 2000)
    scaled_1v1 = min(220, 64 + min(136, excess_gold // 75))
    army_cap = (
        int(army_cap_override)
        if army_cap_override is not None
        else min(240, max(scaled_1v1, 60 * n_e))
    )

    # Mirror `Player._allocate_mind_force_plan` single-subtraction chest floor
    net_deficit = max(0.0, float(mil_params.get("uncovered_threat_gold", 0.0) or 0.0))
    cov = float(pack.military.defence_chest_coverage)
    if active_strategy == "mil.turtle_then_strike":
        cov *= 1.15
    elif active_strategy == "mil.raid_race":
        cov *= 0.90
    if is_emergency:
        chest_floor = int(army.GOLD_RESERVE)
    elif standing_combat >= 6:
        chest_floor = max(int(army.GOLD_RESERVE), int(round(cov * net_deficit)))
    else:
        raw_threat_chest = max(150.0, net_deficit)
        chest_floor = max(
            int(army.GOLD_RESERVE),
            int(round(min(raw_threat_chest, cov * max(150.0, net_deficit)))),
        )
    if n_e >= 2 and standing_combat < min(120, 30 * n_e):
        chest_floor = min(chest_floor, 1000)

    # Tribute dry-run gating (matches `Player._maybe_send_tribute`)
    tribute_share = float(pack.team.tribute_surplus_share)
    mind_tribute = int(team_params.get("tribute_gold", 0) or 0)
    tribute_refusal: str | None = None
    dry_tribute_gold = 0
    if not has_ally:
        tribute_refusal = "no_ally"
    elif tribute_share <= 0.0:
        tribute_refusal = "tribute_disabled"
    else:
        t_reserve = (
            max(300, chest_floor + 150)
            if float(pack.team.ally_defense_priority) >= 1.2
            else max(600, chest_floor + 400)
        )
        surplus = max(0, int(gold) - t_reserve)
        if surplus < 100:
            tribute_refusal = "insufficient_surplus"
        elif ally_under_attack or mind_tribute >= 100:
            share_cap = int(round(surplus * tribute_share))
            base_amt = max(250, mind_tribute) if mind_tribute > 0 else min(250, max(100, share_cap))
            amt = min(max(base_amt, mind_tribute), surplus)
            if amt >= 100:
                dry_tribute_gold = int(amt)
            else:
                tribute_refusal = "below_minimum_tribute"
        else:
            tribute_refusal = "ally_not_in_need"

    # Enemy unit kind aggregation for matchup selection
    enemy_kinds: dict[int, int] = {}
    for u in enemy_units:
        ut = int(u.get("type", 0))
        if ut and ut != facts.LORD:
            enemy_kinds[ut] = enemy_kinds.get(ut, 0) + 1
    own_kinds: dict[int, int] = {}
    for u in own_units:
        ut = int(u.get("type", 0))
        if ut and ut != facts.LORD:
            own_kinds[ut] = own_kinds.get(ut, 0) + 1

    avail_gold = max(0, int(gold) - chest_floor)

    def _result(
        *,
        status: str,
        unit_type: int | None = None,
        source: str | None = None,
        count: int = 0,
        unit_cost: int | None = None,
        refusal_reason: str | None = None,
    ) -> dict[str, Any]:
        return {
            "status": status,
            "unit_type": unit_type,
            "unit_name": _UNIT_SHORT_NAMES.get(unit_type, f"u{unit_type}")
            if unit_type is not None
            else None,
            "source": source,
            "count": int(count),
            "unit_gold_cost": unit_cost,
            "total_gold_cost": int(count * (unit_cost or 0)),
            "refusal_reason": refusal_reason,
            "chest_floor_gold": int(chest_floor),
            "available_gold": int(avail_gold),
            "army_cap": int(army_cap),
            "standing_combat": int(standing_combat),
            "tribute_action": "send_tribute" if dry_tribute_gold > 0 else team_action,
            "tribute_gold": int(dry_tribute_gold),
            "tribute_refusal_reason": tribute_refusal,
        }

    # Gate 1: Recruiting buildings available
    if not has_merc_post and not has_barracks:
        return _result(status="refused", refusal_reason="no_merc_post")
    # Gate 2: Campfire peasants
    if int(idle_peasants) < 1:
        return _result(status="refused", refusal_reason="no_peasants")
    # Gate 3: Army cap headroom
    headroom = max(0, army_cap - standing_combat)
    if headroom < 1:
        return _result(status="refused", refusal_reason="army_cap_reached")

    # Gate 4: Defence chest posture check
    min_unit_price = min((int(p) for p in eff_costs.values() if p and p > 0), default=80)
    can_mass = (mil_action != "build_defence_chest") or (
        standing_combat >= 6 and (net_deficit <= 0.0 or int(gold) >= (chest_floor + min_unit_price))
    )
    if not (is_emergency or can_mass):
        return _result(status="refused", refusal_reason="defence_chest_reserve")

    # Gate 5: Role -> concrete live-rules unit via `army.choose_role_unit`
    eff_role = primary_role
    if is_emergency:
        sw_p = eff_costs.get(facts.ARAB_SWORDSMAN, 80)
        eff_role = "heavy_melee" if (int(gold) - int(army.GOLD_RESERVE)) >= sw_p else "ranged_dps"
    elif eff_role == "siege_breach":
        eff_role = "ranged_dps"

    chosen = army.choose_role_unit(
        eff_role,
        enemy_kinds=enemy_kinds,
        has_merc_post=has_merc_post,
        has_barracks=has_barracks,
        buildings=bmap,
        goods=gmap,
        gold=max(200, int(gold)),
        idle_peasants=int(idle_peasants),
        beside=own_kinds,
        rules=rules,
        fight=live_fight,
        prices=eff_costs,
        near_own_wooden=near_own_wooden,
    )
    if chosen is None:
        return _result(
            status="refused",
            refusal_reason="no_merc_post" if not has_merc_post else "no_trainable_unit",
        )
    unit_type, source = int(chosen[0]), str(chosen[1])
    unit_cost = int(eff_costs.get(unit_type, army.ALL_RECRUIT_PRICE.get(unit_type, 80)))
    if unit_cost > 0 and avail_gold < unit_cost:
        return _result(
            status="refused",
            unit_type=unit_type,
            source=source,
            unit_cost=unit_cost,
            refusal_reason="defence_chest_reserve",
        )
    affordable_cnt = int(idle_peasants) if unit_cost <= 0 else avail_gold // unit_cost
    count = min(int(idle_peasants), affordable_cnt, int(army.WAVE), headroom)
    if count < 1:
        return _result(
            status="refused",
            unit_type=unit_type,
            source=source,
            unit_cost=unit_cost,
            refusal_reason="defence_chest_reserve",
        )
    return _result(
        status="recruit",
        unit_type=unit_type,
        source=source,
        count=count,
        unit_cost=unit_cost,
        refusal_reason=None,
    )


def detect_dead_knobs(
    pack: AIPackV2,
    *,
    rules: corpus_schema.LiveRuleset | None = None,
    raw_spec: Mapping[str, Any] | None = None,
    engine_config: EngineBridgeConfig | Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Inspect a validated `AIPackV2` for dead, shadowed, contradictory, or telemetry-only knobs.

    Flags telemetry-only/unwired runtime knobs (`economy.relocate_stockpile=True`,
    `lookahead_depth`) whether inherited from a template, authored directly in `ai-pack.v2`,
    or set as an explicit override. Returns structured findings (`knob`, `code`, `severity`,
    `value`, `reason`) without mutating the pack.
    """
    active_rules = corpus.VANILLA if rules is None else rules
    findings: list[dict[str, Any]] = []

    def _add(
        knob: str,
        code: str,
        value: Any,
        reason: str,
        *,
        telemetry_only: bool = False,
        source: str | None = None,
    ) -> None:
        item: dict[str, Any] = {
            "knob": knob,
            "code": code,
            "severity": "warning",
            "value": value,
            "reason": reason,
        }
        if telemetry_only:
            item["telemetry_only"] = True
        if source is not None:
            item["source"] = source
        findings.append(item)

    # 1. Castle enclosure perimeter cap shadowed on real SHC castles
    perim_max = int(pack.castle.enclose_perimeter_max_tiles)
    if perim_max <= _MIN_REAL_CASTLE_PERIMETER:
        _add(
            "castle.enclose_perimeter_max_tiles",
            "enclose_perimeter_shadowed",
            perim_max,
            (
                f"enclose_perimeter_max_tiles={perim_max} <= {_MIN_REAL_CASTLE_PERIMETER}: "
                "real SHC castle rings run ~110-260 tiles, so `build_front_wall` always shadows "
                "`enclose_castle` and full enclosure can never activate."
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

    # 2. Economy payback_max_months masked by growth_horizon_ticks or below realistic floors.
    #    Allow <= 0.5m integer-rounding tolerance for continuous author-slider compilation so
    #    untouched scaffolds pass `--strict` while genuine masking (>= 1m gap) still warns.
    horizon_months = round(pack.economy.growth_horizon_ticks / float(facts.MONTH_TICKS), 2)
    payback_max = int(pack.economy.payback_max_months)
    effective_payback = min(float(payback_max), horizon_months)
    if horizon_months + 0.5 < float(payback_max):
        _add(
            "economy.payback_max_months",
            "payback_masked_by_growth_horizon",
            payback_max,
            (
                f"economy.payback_max_months={payback_max}m is shadowed by "
                f"economy.growth_horizon_ticks={pack.economy.growth_horizon_ticks} "
                f"({horizon_months:.2f}m < {payback_max}m); MindEngine caps effective payback "
                f"at {effective_payback:.2f}m."
            ),
        )
    if effective_payback < _MIN_REALISTIC_MIDGAME_PAYBACK_MONTHS:
        _add(
            "economy.payback_max_months",
            "payback_below_realistic_floor",
            payback_max,
            (
                f"effective payback cap {effective_payback:.2f}m (payback_max_months={payback_max}m, "
                f"horizon={horizon_months:.2f}m) sits below realistic quarry/iron/workshop payback "
                "floors (~7-15m), preventing midgame economic expansion."
            ),
        )
    elif (
        pack.economy.weapon_prod_vs_merc_bias >= 0.50
        and effective_payback < _MIN_WORKSHOP_PAYBACK_MONTHS
    ):
        xbow_pb = _chain_payback_months(
            active_rules,
            "crossbows",
            fear_level=pack.economy.fear_factor_eco_target,
        )
        _add(
            "economy.weapon_prod_vs_merc_bias",
            "workshop_bias_starved_by_payback",
            pack.economy.weapon_prod_vs_merc_bias,
            (
                f"weapon_prod_vs_merc_bias={pack.economy.weapon_prod_vs_merc_bias:.2f} prefers "
                f"weapon workshops, but effective payback cap {effective_payback:.2f}m is below "
                f"fletcher crossbow payback (~{xbow_pb:.2f}m in {active_rules.name})."
            ),
        )

    # 3. Military spare_peasant_raid_floor exceeding SHC campfire capacity (24)
    raid_floor = int(pack.military.spare_peasant_raid_floor)
    if raid_floor > CAMPFIRE_CAPACITY:
        _add(
            "military.spare_peasant_raid_floor",
            "raid_floor_exceeds_campfire_cap",
            raid_floor,
            (
                f"spare_peasant_raid_floor={raid_floor} exceeds Stronghold Crusader's hard "
                f"campfire capacity of {CAMPFIRE_CAPACITY} idle peasants; values above "
                f"{CAMPFIRE_CAPACITY} are unreachable dead headroom clamped to {CAMPFIRE_CAPACITY}."
            ),
        )

    # 4. Lord sortie HP floor below hard critical survival floor (0.35)
    lord_min_hp = float(pack.military.lord_sortie_min_hp_frac)
    if lord_min_hp < LORD_CRITICAL_HP_FRAC:
        _add(
            "military.lord_sortie_min_hp_frac",
            "lord_sortie_below_hard_floor",
            lord_min_hp,
            (
                f"lord_sortie_min_hp_frac={lord_min_hp:.2f} < hard survival floor "
                f"{LORD_CRITICAL_HP_FRAC:.2f}; MindEngine clamps sorties to >= "
                f"{LORD_CRITICAL_HP_FRAC:.2f}."
            ),
        )

    # 5. Ability vs knob contradictions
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

    # 6. Portfolio switching contradictions
    if len(pack.portfolio.aces) < 2:
        _add(
            "portfolio.switch_hysteresis",
            "single_ace_no_switch",
            pack.portfolio.switch_hysteresis,
            "Portfolio defines only 1 ace, so switch_hysteresis and min_phase_dwell_ticks can never switch aces.",
        )
    if not any(a.strategy == pack.portfolio.primary_strategy for a in pack.portfolio.aces):
        _add(
            "portfolio.primary_strategy",
            "primary_strategy_missing_from_aces",
            pack.portfolio.primary_strategy,
            f"primary_strategy={pack.portfolio.primary_strategy!r} has no matching ace in portfolio.aces.",
        )

    # 7. Zeroed castle option weights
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

    # 8. Telemetry-only / unwired runtime knobs — flagged whether inherited from a template,
    #    set directly in `ai-pack.v2`, or passed as an explicit `strategy-author.v1` override.
    if pack.economy.relocate_stockpile:
        is_override = (
            isinstance(raw_spec, Mapping)
            and isinstance(raw_spec.get("overrides"), Mapping)
            and "economy.relocate_stockpile" in raw_spec["overrides"]
        )
        source = "override" if is_override else "inherited"
        _add(
            "economy.relocate_stockpile",
            "unimplemented_runtime_knob",
            True,
            (
                f"economy.relocate_stockpile=True ({source}): "
                f"{TELEMETRY_ONLY_KNOBS['economy.relocate_stockpile']}"
            ),
            telemetry_only=True,
            source=source,
        )

    raw_ld: Any = None
    if isinstance(engine_config, Mapping):
        raw_ld = engine_config.get("lookahead_depth")
        if raw_ld is None and isinstance(engine_config.get("difficulty"), Mapping):
            diff_map = engine_config["difficulty"]
            raw_ld = diff_map.get("lookaheadDepth", diff_map.get("lookahead_depth"))
    elif engine_config is not None:
        raw_ld = getattr(engine_config, "lookahead_depth", None)
    if raw_ld is not None:
        _add(
            "difficulty.lookahead_depth",
            "unimplemented_runtime_knob",
            raw_ld,
            (f"lookahead_depth={raw_ld!r}: {TELEMETRY_ONLY_KNOBS['difficulty.lookahead_depth']}"),
            telemetry_only=True,
            source="engine_config",
        )

    return findings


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
    rules = _balance_ruleset(bal)
    eff_costs = (
        {int(k): int(v) for k, v in unit_gold_costs.items()}
        if unit_gold_costs is not None
        else {int(k): int(v) for k, v in rules.unit_gold_cost.items()}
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
        (
            "2v2_ally_crisis",
            {
                "ticks": (dwell + 200, dwell + 600),
                "gold": 1800,
                "wood": 150,
                "food": 120,
                "own_team": 1,
                "own_units": _own_army(10, facts.SWORDSMAN, 14000),
                "allies": [
                    {
                        "slot": 2,
                        "team": 1,
                        "keep": (180, 100),
                        "lord_hp": 75000,
                        "units": [
                            {
                                "nr": 210 + i,
                                "owner": 2,
                                "type": facts.ARCHER,
                                "x": 182 + i,
                                "y": 100,
                                "health": 4000,
                            }
                            for i in range(2)
                        ],
                    }
                ],
                "enemies": [
                    {"slot": 3, "team": 2, "keep": (300, 120), "lord_hp": 150000},
                    {"slot": 4, "team": 2, "keep": (300, 280), "lord_hp": 150000},
                ],
                "enemy_units": [
                    {
                        "nr": 240 + i,
                        "owner": 3,
                        "type": facts.SWORDSMAN,
                        "x": 186 + (i % 4),
                        "y": 102 + (i // 4),
                        "health": 15000,
                    }
                    for i in range(10)
                ]
                + [
                    {
                        "nr": 260 + i,
                        "owner": 4,
                        "type": facts.ARCHER,
                        "x": 295 + (i % 4),
                        "y": 278 + (i // 4),
                        "health": 5000,
                    }
                    for i in range(8)
                ],
                "enemy_buildings": {},
                "own_lord_hp": 150000,
            },
        ),
        (
            "ffa_weak_neighbor",
            {
                "ticks": (dwell + 200, dwell + 600),
                "gold": 1500,
                "wood": 140,
                "food": 120,
                "own_team": 0,
                "own_units": _own_army(14, facts.SWORDSMAN, 18000)
                + [
                    {
                        "nr": 30 + i,
                        "owner": 1,
                        "type": facts.ARCHER,
                        "x": 110 + (i % 6),
                        "y": 106,
                        "health": 5000,
                    }
                    for i in range(12)
                ],
                "enemies": [
                    {"slot": 2, "team": 0, "keep": (200, 120), "lord_hp": 150000},
                    {"slot": 3, "team": 0, "keep": (310, 120), "lord_hp": 150000},
                    {"slot": 4, "team": 0, "keep": (310, 300), "lord_hp": 150000},
                ],
                "enemy_units": [
                    {
                        "nr": 300 + i,
                        "owner": 2,
                        "type": facts.ARCHER,
                        "x": 202 + i,
                        "y": 120,
                        "health": 5000,
                    }
                    for i in range(5)
                ]
                + [
                    {
                        "nr": 320 + i,
                        "owner": 3,
                        "type": facts.SWORDSMAN,
                        "x": 312 + (i % 6),
                        "y": 120 + (i // 6),
                        "health": 18000,
                    }
                    for i in range(60)
                ]
                + [
                    {
                        "nr": 420 + i,
                        "owner": 4,
                        "type": facts.SWORDSMAN,
                        "x": 312 + (i % 6),
                        "y": 300 + (i // 6),
                        "health": 18000,
                    }
                    for i in range(60)
                ],
                "enemy_buildings": {},
                "own_lord_hp": 150000,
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
        final_ctx: DecisionContext | None = None
        final_step_spec: dict[str, Any] = {}
        for t, step_spec in steps:
            step_gold = eff_start_gold if eff_start_gold is not None else int(step_spec["gold"])
            final_gold = step_gold
            final_step_spec = step_spec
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
                own_team=int(step_spec.get("own_team", 1)),
                allies=step_spec.get("allies", ()),
                enemies=step_spec.get("enemies"),
                own_buildings=step_spec.get("own_buildings"),
                idle_peasants=int(step_spec.get("idle_peasants", 14)),
            )
            ctx = _build_scenario_context(
                pack,
                rules,
                eff_costs,
                scenario_label=label,
                step_gold=step_gold,
                start_gold=eff_start_gold,
            )
            final_ctx = ctx
            bundle = engine.evaluate(sv, st, context=ctx)
            switched_any = switched_any or bool(bundle.switched_ace)
        assert bundle is not None and final_ctx is not None
        seen_aces.add(bundle.active_ace)
        seen_strategies.add(bundle.active_strategy)
        hyst_gate = next(
            (g for g in bundle.portfolio_intent.gates if g.gate_name == "portfolio.hysteresis"),
            None,
        )
        mil_params = dict(bundle.military_intent.params)
        eco_params = dict(bundle.economy_intent.params)
        castle_params = dict(bundle.castle_intent.params)
        team_params = dict(bundle.team_intent.params)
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
        hand_dry = evaluate_hand_dry_run(
            pack,
            bundle,
            rules,
            gold=final_gold,
            idle_peasants=int(final_step_spec.get("idle_peasants", 14)),
            own_units=final_step_spec.get("own_units", ()),
            enemy_units=final_step_spec.get("enemy_units", ()),
            buildings=final_step_spec.get("own_buildings"),
            unit_gold_costs=eff_costs,
            n_enemies=len(final_step_spec["enemies"])
            if final_step_spec.get("enemies") is not None
            else 1,
            has_ally=bool(final_step_spec.get("allies")),
            ally_under_attack=bool(final_ctx.ally_under_attack),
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
                "castle_action": bundle.castle_intent.action,
                "team_action": bundle.team_intent.action,
                "tribute_gold": int(team_params.get("tribute_gold", 0) or 0),
                "commit_attack": bool(mil_params.get("commit_attack", False)),
                "target_slot": mil_params.get("target_slot"),
                "primary_role": primary_role,
                "primary_unit_cost": role_unit_cost,
                "affordable_primary_units": affordable_primary,
                "defence_chest_gold": round(defence_chest, 2),
                "candidate_eco_payback_months": final_ctx.candidate_eco_payback_months,
                "payback_approved": bool(eco_params.get("payback_approved", False)),
                "monthly_wood_burn": final_ctx.monthly_wood_burn,
                "crossbow_net_margin": final_ctx.crossbow_net_margin,
                "bow_net_margin": final_ctx.bow_net_margin,
                "tower_base_value": final_ctx.tower_base_value,
                "enclose_allowed": bool(castle_params.get("enclose_allowed", False)),
                "margin": hyst_gate.inputs.get("margin") if hyst_gate is not None else 0.0,
                "strategy_scores": dict(bundle.portfolio_intent.params.get("strategy_scores", {})),
                "hand_dry_run": hand_dry,
            }
        )

    out: dict[str, Any] = {
        "pack_id": pack.id,
        "pack_name": pack.name,
        "balance": bal,
        "ruleset_name": rules.name,
        "balance_fingerprint": corpus.balance_fingerprint(rules),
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
    """Compare MindEngine posture switching, economy, castle, and military economics across Vanilla 1.41 and Ascension 1.2.0."""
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
    economy_action_divergent = [
        scen for scen in v_rows if v_rows[scen]["economy_action"] != a_rows[scen]["economy_action"]
    ]
    economy_divergent = [
        scen
        for scen in v_rows
        if (
            v_rows[scen]["economy_action"] != a_rows[scen]["economy_action"]
            or v_rows[scen]["payback_approved"] != a_rows[scen]["payback_approved"]
            or v_rows[scen]["candidate_eco_payback_months"]
            != a_rows[scen]["candidate_eco_payback_months"]
            or v_rows[scen]["monthly_wood_burn"] != a_rows[scen]["monthly_wood_burn"]
        )
    ]
    castle_action_divergent = [
        scen for scen in v_rows if v_rows[scen]["castle_action"] != a_rows[scen]["castle_action"]
    ]
    castle_divergent = [
        scen
        for scen in v_rows
        if (
            v_rows[scen]["castle_action"] != a_rows[scen]["castle_action"]
            or v_rows[scen]["tower_base_value"] != a_rows[scen]["tower_base_value"]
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
    v_rules = _balance_ruleset("vanilla")
    a_rules = _balance_ruleset("ascension")
    fear_eco = int(pack.economy.fear_factor_eco_target)
    ruleset_economy_deltas = {
        "wood_buy_gold": {
            "vanilla": v_rules.buy_unit_price(corpus_schema.RT_WOOD),
            "ascension": a_rules.buy_unit_price(corpus_schema.RT_WOOD),
        },
        "bow_sell_gold": {
            "vanilla": v_rules.sell_unit_price(corpus_schema.RT_BOW),
            "ascension": a_rules.sell_unit_price(corpus_schema.RT_BOW),
        },
        "crossbow_payback_months": {
            "vanilla": _chain_payback_months(v_rules, "crossbows", fear_level=fear_eco),
            "ascension": _chain_payback_months(a_rules, "crossbows", fear_level=fear_eco),
        },
        "iron_payback_months": {
            "vanilla": _chain_payback_months(v_rules, "iron", fear_level=fear_eco),
            "ascension": _chain_payback_months(a_rules, "iron", fear_level=fear_eco),
        },
        "dairy_payback_months": {
            "vanilla": _chain_payback_months(v_rules, "dairy", fear_level=fear_eco),
            "ascension": _chain_payback_months(a_rules, "dairy", fear_level=fear_eco),
        },
        "square_tower_stone": {
            "vanilla": v_rules.building_cost(corpus_schema.BT_TOWER4)[1],
            "ascension": a_rules.building_cost(corpus_schema.BT_TOWER4)[1],
        },
    }
    comp: dict[str, Any] = {
        "pack_id": pack.id,
        "pack_name": pack.name,
        "primary_strategy": pack.portfolio.primary_strategy,
        "balances": {"vanilla": vanilla_rep, "ascension": ascension_rep},
        "divergent_scenarios": divergent,
        "economy_action_divergent_scenarios": economy_action_divergent,
        "economy_divergent_scenarios": economy_divergent,
        "castle_action_divergent_scenarios": castle_action_divergent,
        "castle_divergent_scenarios": castle_divergent,
        "military_action_divergent_scenarios": military_action_divergent,
        "military_divergent_scenarios": military_divergent,
        "unit_gold_cost_deltas": cost_deltas,
        "ruleset_economy_deltas": ruleset_economy_deltas,
        "comparison_note": (
            "MindContext is built from live Vanilla 1.41 vs Ascension 1.2.0 rulesets: "
            "unit gold cost deltas act on military actions & defence chests, live marginal "
            "payback & wood/weapon economics act on economy actions, and tower/gate stone "
            "economics act on castle actions."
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
                    row["castle_action"],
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


def _flatten_pack_params(raw: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Flatten a pack dict into dotted leaf paths (excluding identity metadata)."""
    skip_root = {"schema_version", "id", "name", "lobby_slot"}
    flat: dict[str, Any] = {}
    for key, val in raw.items():
        if not prefix and key in skip_root:
            continue
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(val, Mapping):
            flat.update(_flatten_pack_params(val, path))
        elif isinstance(val, list) and path == "portfolio.aces":
            flat[path] = list(val)
            for idx, item in enumerate(val):
                if isinstance(item, Mapping):
                    flat.update(_flatten_pack_params(item, f"{path}.{idx}"))
        else:
            flat[path] = val
    return flat


def diff_packs(
    pack_a: AIPackV2,
    pack_b: AIPackV2,
    *,
    start_gold: int | None = None,
) -> dict[str, Any]:
    """Compare two packs' parameter deltas AND behavioral switch differences across Vanilla + Ascension."""
    flat_a = _flatten_pack_params(pack_a.to_dict())
    flat_b = _flatten_pack_params(pack_b.to_dict())
    param_deltas: list[dict[str, Any]] = []
    for path in sorted(set(flat_a) | set(flat_b)):
        if path == "portfolio.aces":
            continue
        va = flat_a.get(path)
        vb = flat_b.get(path)
        if va == vb:
            continue
        delta: float | int | None = None
        if (
            isinstance(va, (int, float))
            and not isinstance(va, bool)
            and isinstance(vb, (int, float))
            and not isinstance(vb, bool)
        ):
            diff_val = vb - va
            delta = round(diff_val, 4) if isinstance(diff_val, float) else diff_val
        param_deltas.append({"path": path, "pack_a": va, "pack_b": vb, "delta": delta})

    sim_a = simulate_pack_switches_both_balances(pack_a, start_gold=start_gold)
    sim_b = simulate_pack_switches_both_balances(pack_b, start_gold=start_gold)

    compare_fields = (
        "active_ace",
        "active_strategy",
        "economy_action",
        "military_action",
        "castle_action",
        "team_action",
        "primary_role",
    )
    by_balance: dict[str, Any] = {}
    total_behavioral_diffs = 0
    for bal in ("vanilla", "ascension"):
        rows_a = {r["scenario"]: r for r in sim_a["balances"][bal]["scenarios"]}
        rows_b = {r["scenario"]: r for r in sim_b["balances"][bal]["scenarios"]}
        bal_rows: list[dict[str, Any]] = []
        div_scenarios: list[str] = []
        for scen in rows_a:
            ra, rb = rows_a[scen], rows_b[scen]
            changed_fields = {
                f: {"pack_a": ra[f], "pack_b": rb[f]}
                for f in compare_fields
                if ra.get(f) != rb.get(f)
            }
            if changed_fields:
                div_scenarios.append(scen)
                total_behavioral_diffs += 1
            bal_rows.append(
                {
                    "scenario": scen,
                    "differs": bool(changed_fields),
                    "changed_fields": changed_fields,
                    "pack_a": {
                        "active_ace": ra["active_ace"],
                        "active_strategy": ra["active_strategy"],
                        "economy_action": ra["economy_action"],
                        "military_action": ra["military_action"],
                        "castle_action": ra["castle_action"],
                        "defence_chest_gold": ra["defence_chest_gold"],
                        "candidate_eco_payback_months": ra["candidate_eco_payback_months"],
                    },
                    "pack_b": {
                        "active_ace": rb["active_ace"],
                        "active_strategy": rb["active_strategy"],
                        "economy_action": rb["economy_action"],
                        "military_action": rb["military_action"],
                        "castle_action": rb["castle_action"],
                        "defence_chest_gold": rb["defence_chest_gold"],
                        "candidate_eco_payback_months": rb["candidate_eco_payback_months"],
                    },
                }
            )
        by_balance[bal] = {
            "divergent_scenarios": div_scenarios,
            "divergent_count": len(div_scenarios),
            "scenario_count": len(bal_rows),
            "rows": bal_rows,
        }

    out: dict[str, Any] = {
        "pack_a": {
            "id": pack_a.id,
            "name": pack_a.name,
            "primary_strategy": pack_a.portfolio.primary_strategy,
            "dead_knobs": detect_dead_knobs(pack_a),
        },
        "pack_b": {
            "id": pack_b.id,
            "name": pack_b.name,
            "primary_strategy": pack_b.portfolio.primary_strategy,
            "dead_knobs": detect_dead_knobs(pack_b),
        },
        "total_parameter_deltas": len(param_deltas),
        "parameter_deltas": param_deltas,
        "behavioral_divergence_count": total_behavioral_diffs,
        "behavioral_diffs": by_balance,
    }
    if start_gold is not None:
        out["start_gold"] = int(start_gold)
    return out


def _print_diff_report(diff_rep: Mapping[str, Any]) -> None:
    pa = diff_rep["pack_a"]
    pb = diff_rep["pack_b"]
    gold_tag = f", start_gold={diff_rep['start_gold']}" if "start_gold" in diff_rep else ""
    print(f"Pack Diff: {pa['name']} ({pa['id']}) vs {pb['name']} ({pb['id']}){gold_tag}")
    print(f"\nParameter Deltas ({diff_rep['total_parameter_deltas']}):")
    if diff_rep["parameter_deltas"]:
        print(f"{'Parameter':<42} {'Pack A':<22} {'Pack B':<22} {'Delta':>10}")
        print("-" * 100)
        for row in diff_rep["parameter_deltas"]:
            delta_s = "" if row["delta"] is None else f"{row['delta']:+}"
            print(
                f"{row['path']:<42} {str(row['pack_a']):<22} {str(row['pack_b']):<22} {delta_s:>10}"
            )
    else:
        print("  (none - identical behavioral parameters)")

    for bal in ("vanilla", "ascension"):
        b_rep = diff_rep["behavioral_diffs"][bal]
        print(
            f"\n[{bal.upper()}] Behavioral Differences: "
            f"{b_rep['divergent_count']}/{b_rep['scenario_count']} scenarios"
        )
        print(
            f"{'Scenario':<21} {'Domain/Field':<18} {'Pack A (' + pa['id'] + ')':<28} "
            f"{'Pack B (' + pb['id'] + ')':<28}"
        )
        print("-" * 98)
        any_row = False
        for row in b_rep["rows"]:
            if not row["differs"]:
                continue
            any_row = True
            for idx, (field_name, vals) in enumerate(row["changed_fields"].items()):
                scen_col = row["scenario"] if idx == 0 else ""
                print(
                    f"{scen_col:<21} {field_name:<18} "
                    f"{str(vals['pack_a']):<28} {str(vals['pack_b']):<28}"
                )
        if not any_row:
            print("  (identical decisions across all scenarios)")

    v_cnt = diff_rep["behavioral_diffs"]["vanilla"]["divergent_count"]
    v_tot = diff_rep["behavioral_diffs"]["vanilla"]["scenario_count"]
    a_cnt = diff_rep["behavioral_diffs"]["ascension"]["divergent_count"]
    a_tot = diff_rep["behavioral_diffs"]["ascension"]["scenario_count"]
    print(
        f"\nSummary: {diff_rep['total_parameter_deltas']} parameter deltas, "
        f"{diff_rep['behavioral_divergence_count']}/{v_tot + a_tot} behavioral scenario differences "
        f"(Vanilla: {v_cnt}/{v_tot}, Ascension: {a_cnt}/{a_tot})."
    )


def _cmd_validate(args: argparse.Namespace) -> int:
    path = Path(args.json_path)
    as_json = bool(getattr(args, "json", False))
    strict = bool(getattr(args, "strict", False))
    try:
        raw = _load_json_file(path)
    except ValueError as exc:
        if as_json:
            print(
                json.dumps(
                    {
                        "valid": False,
                        "format": "unknown",
                        "errors": [str(exc)],
                        "warnings": [],
                        "dead_knobs": [],
                    },
                    indent=2,
                )
            )
        else:
            print(f"FAIL validate: {exc}", file=sys.stderr)
        return 1
    fmt, pack, errors = validate_json_data(raw)
    if errors or pack is None:
        if as_json:
            print(
                json.dumps(
                    {
                        "valid": False,
                        "format": fmt,
                        "errors": list(errors),
                        "warnings": [],
                        "dead_knobs": [],
                    },
                    indent=2,
                )
            )
        else:
            print(f"FAIL validate ({fmt}) {path}:", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
        return 1

    warnings: list[str] = []
    builtin_owner = BUILTIN_LOBBY_SLOTS.get(pack.lobby_slot)
    if builtin_owner is not None and pack.id != builtin_owner:
        slot_warn = (
            f"lobby_slot {pack.lobby_slot!r} collides with built-in personality "
            f"{builtin_owner!r}; choose a free slot from {list(FREE_LOBBY_SLOTS)}."
        )
        warnings.append(slot_warn)
        if not as_json:
            print(f"WARNING: {slot_warn}", file=sys.stderr)

    engine_cfg_data: Mapping[str, Any] | None = None
    engine_cfg_path = getattr(args, "engine_config", None)
    if engine_cfg_path:
        loaded_ec = _load_json_file(Path(engine_cfg_path))
        if isinstance(loaded_ec, Mapping):
            engine_cfg_data = loaded_ec

    dead_knobs = detect_dead_knobs(pack, raw_spec=raw, engine_config=engine_cfg_data)
    for dk in dead_knobs:
        warnings.append(f"dead-knob [{dk['knob']}]: {dk['reason']}")

    strict_failed = strict and bool(dead_knobs or warnings)
    if as_json:
        payload = {
            "valid": not strict_failed,
            "schema_valid": True,
            "strict": strict,
            "format": fmt,
            "pack_id": pack.id,
            "pack_name": pack.name,
            "lobby_slot": pack.lobby_slot,
            "fairness_profile": pack.fairness_profile,
            "primary_strategy": pack.portfolio.primary_strategy,
            "errors": (
                [
                    f"Strict validation failed: {len(dead_knobs)} dead knob(s) / {len(warnings)} warning(s)"
                ]
                if strict_failed
                else []
            ),
            "warnings": warnings,
            "dead_knobs": dead_knobs,
        }
        print(json.dumps(payload, indent=2))
        return 1 if strict_failed else 0

    aces = ", ".join(f"{a.id}:{a.strategy}({a.weight:.2f})" for a in pack.portfolio.aces)
    print(
        f"PASS validate ({fmt}): id={pack.id}, name={pack.name!r}, slot={pack.lobby_slot}, "
        f"fairness={pack.fairness_profile}, primary={pack.portfolio.primary_strategy}, "
        f"aces=[{aces}]"
    )
    if dead_knobs:
        print(f"Dead-knob warnings ({len(dead_knobs)}):")
        for dk in dead_knobs:
            print(f"  WARNING dead-knob [{dk['knob']}] ({dk['code']}): {dk['reason']}")
    if strict_failed:
        print("FAIL validate (--strict): dead-knob or slot warnings present.", file=sys.stderr)
        return 1
    return 0


def _fmt_hand_dry_run(hd: Mapping[str, Any] | None) -> str:
    if not isinstance(hd, Mapping):
        return "-"
    if hd.get("status") == "recruit":
        base = f"+{hd.get('count', 0)}x{hd.get('unit_name') or hd.get('unit_type')}"
    else:
        base = f"refuse:{hd.get('refusal_reason') or 'blocked'}"
    trib = int(hd.get("tribute_gold", 0) or 0)
    if trib > 0:
        base += f" trib={trib}g"
    return base


def _print_single_switch_report(report: Mapping[str, Any]) -> None:
    gold_tag = f", start_gold={report['start_gold']}" if "start_gold" in report else ""
    print(
        f"Switch Simulation ({report['balance'].upper()}): {report['pack_name']} "
        f"({report['pack_id']}) [primary={report['primary_strategy']}{gold_tag}]"
    )
    print(
        f"{'Scenario':<21} {'Active Ace':<18} {'Strategy':<22} "
        f"{'Economy':<24} {'Military':<26} {'Castle':<20} {'Hand Dry-Run':<28} {'PB(m)':>5} {'Margin':>7}"
    )
    print("-" * 178)
    for row in report["scenarios"]:
        print(
            f"{row['scenario']:<21} {row['active_ace']:<18} {row['active_strategy']:<22} "
            f"{row['economy_action']:<24} {row['military_action']:<26} {row['castle_action']:<20} "
            f"{_fmt_hand_dry_run(row.get('hand_dry_run')):<28} "
            f"{float(row['candidate_eco_payback_months']):>5.1f} {float(row['margin']):>7.3f}"
        )
    print("-" * 178)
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
            f"{'Scenario':<21} {'Active Ace':<18} {'Economy':<24} {'Military':<26} "
            f"{'Castle':<20} {'Hand Dry-Run':<28} {'PB(m)':>5} {'Chest':>7} {'Margin':>7}"
        )
        print("-" * 164)
        for row in rep["scenarios"]:
            print(
                f"{row['scenario']:<21} {row['active_ace']:<18} {row['economy_action']:<24} "
                f"{row['military_action']:<26} {row['castle_action']:<20} "
                f"{_fmt_hand_dry_run(row.get('hand_dry_run')):<28} "
                f"{float(row['candidate_eco_payback_months']):>5.1f} "
                f"{float(row['defence_chest_gold']):>7.1f} "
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
        "Divergent economy action scenarios (vanilla vs ascension): "
        + (
            ", ".join(comp["economy_action_divergent_scenarios"])
            if comp["economy_action_divergent_scenarios"]
            else "none"
        )
    )
    print(
        "Divergent castle action scenarios (vanilla vs ascension): "
        + (
            ", ".join(comp["castle_action_divergent_scenarios"])
            if comp["castle_action_divergent_scenarios"]
            else "none"
        )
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


def _cmd_diff(args: argparse.Namespace) -> int:
    try:
        pack_a, _, _ = load_pack_or_author(Path(args.pack_a))
        pack_b, _, _ = load_pack_or_author(Path(args.pack_b))
    except (ValueError, AuthorValidationError, PackValidationError) as exc:
        print(f"FAIL diff: {exc}", file=sys.stderr)
        return 1
    gold_arg = getattr(args, "gold", None)
    start_gold = int(gold_arg) if gold_arg is not None else None
    diff_rep = diff_packs(pack_a, pack_b, start_gold=start_gold)
    if args.json:
        print(json.dumps(diff_rep, indent=2))
        return 0
    _print_diff_report(diff_rep)
    return 0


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

    bal = str(getattr(args, "balance", "vanilla") or "vanilla")
    gold_arg = getattr(args, "gold", None)
    if gold_arg == "all":
        multi = simulate_pack_switches_by_gold(
            pack,
            balance=bal,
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

    report = simulate_pack_switches(pack, balance=bal, start_gold=start_gold)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    _print_single_switch_report(report)
    return 0


def _ensure_live_repo_tools() -> None:
    """Guarantee `tools.ucp_series.build_series` resolves from the live repo checkout,
    never from a stale static copy in `site-packages`."""
    _prioritize_repo_root()
    live_tools_dir = str(REPO_ROOT / "tools")
    live_tools_norm = os.path.normcase(os.path.abspath(live_tools_dir))
    expected_bs = os.path.normcase(
        os.path.abspath(str(REPO_ROOT / "tools" / "ucp_series" / "build_series.py"))
    )
    existing_bs = sys.modules.get("tools.ucp_series.build_series")
    if existing_bs is not None:
        bs_file = getattr(existing_bs, "__file__", None) or ""
        if bs_file and os.path.normcase(os.path.abspath(bs_file)) != expected_bs:
            for mod_name in list(sys.modules):
                if mod_name == "tools.ucp_series" or mod_name.startswith("tools.ucp_series."):
                    sys.modules.pop(mod_name, None)
    tools_mod = sys.modules.get("tools")
    if tools_mod is not None and hasattr(tools_mod, "__path__"):
        paths = list(tools_mod.__path__)
        if not paths or os.path.normcase(os.path.abspath(paths[0])) != live_tools_norm:
            tools_mod.__path__ = [
                live_tools_dir,
                *(p for p in paths if os.path.normcase(os.path.abspath(p)) != live_tools_norm),
            ]


def _cmd_package(args: argparse.Namespace) -> int:
    _ensure_live_repo_tools()
    from tools.ucp_series.build_series import (
        AUTHOR,
        DEFAULT_CUSTOM_OUTPUT_DIR,
        SERIES_VERSION,
        build_custom_personality_plugin,
        validate_single_plugin,
    )

    as_json = bool(getattr(args, "json", False))
    out_root = (
        Path(args.output_dir)
        if getattr(args, "output_dir", None)
        else (REPO_ROOT / DEFAULT_CUSTOM_OUTPUT_DIR)
    )
    if args.slot is not None:
        _, warn = validate_custom_lobby_slot(args.slot, allow_collision=args.allow_slot_collision)
        if warn and not as_json:
            print(f"WARNING: {warn}", file=sys.stderr)
    try:
        plug_dir, pack = build_custom_personality_plugin(
            out_root / "plugins",
            Path(args.pack_json),
            plugin_name=args.plugin_name,
            display_name=args.display_name,
            lobby_slot=args.slot,
            author=args.author or AUTHOR,
            version=args.version or SERIES_VERSION,
            competitive_equal_troops=bool(args.competitive),
            description=args.description,
            titles=args.titles,
            taunts=args.taunts,
            portrait_path=args.portrait,
        )
        report = validate_single_plugin(plug_dir)
    except (ValueError, FileNotFoundError, AuthorValidationError, PackValidationError) as exc:
        if as_json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"FAIL package: {exc}", file=sys.stderr)
        return 1

    payload = {
        "ok": report.ok,
        "plugin_dir": str(plug_dir),
        "plugin_name": plug_dir.name,
        "pack_id": pack.id,
        "pack_name": pack.name,
        "lobby_slot": pack.lobby_slot,
        "author": args.author or AUTHOR,
        "version": args.version or SERIES_VERSION,
        "errors": list(report.errors),
    }
    if as_json:
        print(json.dumps(payload, indent=2))
        return 0 if report.ok else 1
    if not report.ok:
        print(f"FAIL package ({plug_dir}):", file=sys.stderr)
        for err in report.errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(
        f"PASS package: {plug_dir.name} (id={pack.id}, slot={pack.lobby_slot}, "
        f"author={payload['author']}, version={payload['version']}) -> {plug_dir}"
    )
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
    p_val.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit machine-readable JSON validation & dead-knob output.",
    )
    p_val.add_argument(
        "--strict",
        action="store_true",
        default=False,
        help="Exit non-zero if any dead-knob or slot-collision warnings are detected.",
    )
    p_val.add_argument(
        "--engine-config",
        default=None,
        help="Optional selfaware_engine_config.json path to audit unused runtime knobs (e.g. lookahead_depth).",
    )
    p_val.set_defaults(func=_cmd_validate)

    p_pkg = sub.add_parser(
        "package",
        help="Package a custom strategy-author.v1 or ai-pack.v2 pack as a standalone UCP 3.0.8 plugin.",
    )
    p_pkg.add_argument("pack_json", help="Input strategy-author.v1 or ai-pack.v2 JSON path.")
    p_pkg.add_argument("--author", default="CustomAuthor", help="Author name for plugin metadata.")
    p_pkg.add_argument(
        "--version", default="1.0.0", help="Semantic version X.Y.Z (default: 1.0.0)."
    )
    p_pkg.add_argument(
        "--output-dir",
        default=None,
        help="Safe output root directory (default: dist/custom-plugins, never overwrites plugin/ucp-series).",
    )
    p_pkg.add_argument("--plugin-name", default=None, help="Optional explicit UCP3 plugin name.")
    p_pkg.add_argument("--display-name", default=None, help="Optional plugin display name.")
    p_pkg.add_argument("--slot", default=None, help="Optional SHC lobby slot override.")
    p_pkg.add_argument(
        "--allow-slot-collision",
        action="store_true",
        default=False,
        help="Warn instead of failing if --slot collides with a built-in personality slot.",
    )
    p_pkg.add_argument("--description", default=None, help="Optional custom character description.")
    p_pkg.add_argument(
        "--title",
        dest="titles",
        action="append",
        default=None,
        help="Custom character title (repeatable).",
    )
    p_pkg.add_argument(
        "--taunt",
        dest="taunts",
        action="append",
        default=None,
        help="Custom taunt line (repeatable).",
    )
    p_pkg.add_argument("--portrait", default=None, help="Optional custom portrait image file path.")
    p_pkg.add_argument(
        "--competitive",
        action="store_true",
        default=False,
        help="Use identical competitive startTroops.",
    )
    p_pkg.add_argument("--json", action="store_true", default=False, help="Emit JSON output.")
    p_pkg.set_defaults(func=_cmd_package)

    p_sim = sub.add_parser(
        "simulate-switches",
        help="Run a balance-aware offline posture sweep through MindEngine.",
    )
    p_sim.add_argument("pack_json", help="Path to ai-pack.v2 or strategy-author.v1 JSON.")
    p_sim.add_argument(
        "--balance",
        choices=("vanilla", "ascension"),
        default="vanilla",
        help="Ruleset balance to simulate when --both-balances is not set (default: vanilla).",
    )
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

    p_diff = sub.add_parser(
        "diff",
        help="Compare two packs' parameter deltas and Vanilla/Ascension behavioral switches.",
    )
    p_diff.add_argument("pack_a", help="First ai-pack.v2 or strategy-author.v1 JSON path.")
    p_diff.add_argument("pack_b", help="Second ai-pack.v2 or strategy-author.v1 JSON path.")
    p_diff.add_argument(
        "--gold",
        choices=("0", "2000", "3000", "10000"),
        default=None,
        help="Optional start-gold tier for behavioral diff comparison.",
    )
    p_diff.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit machine-readable JSON diff output.",
    )
    p_diff.set_defaults(func=_cmd_diff)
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
