"""Tactical Micro Planners: Focus-Fire, Horse-Archer Kiting & Anti-Projectile Zig-Zag Weaving.

Grounded in OpenSHC (SHC 1.41 C++ & UCP3 Rebalancer / Ascension):
- Focus-fire target selection consumes live OpenSHC combat tables (`unit_health`,
  `arrow_damage`, `bolt_damage`, `sling_damage`, `unit_range`, `SIEGE_UNIT_TYPES`
  half-damage rule from `processEntityDamageToUnit.cpp:235-252`) via a cached immutable
  `CombatSnapshot` — zero hardcoded Vanilla HP/bolt heuristics and strict L0 fairness
  when foreign live HP is hidden.
- O(N) spatial cell-grid focus-fire assignment with compact remaining-HP tracking,
  zero per-shooter dict copying, single-pass linear argmax, exact deterministic
  tie-breaking, and optional `protected_shooters` exclusion.
- Horse-archer kiting (`UT_A_HARCHER = 74`): maintains safe standoff outside melee
  initiation (`<= 2` tiles) and shorter-range counters while staying inside active
  firing range (54 Vanilla / 40 Ascension).
- Anti-Crossbow & Tower-Ballista zig-zag weave (`prepareProjectileTarget.cpp:27-65`,
  `ai/brain/weave.py` `LEG = 2`, native `GCT_UNIT_EXTEND_RALLY_POINT = 71`, `Tribe.hpp:76`
  max 10 rally points): forces >= 90 deg alternating turns across enemy bolt trajectories
  to break the engine's linear lead-prediction `(leadDistance * 133 / 100) / speed`.
"""

from __future__ import annotations

import collections.abc
import dataclasses
import heapq
import importlib.util
import math
import os
import sys
import weakref
from types import MappingProxyType
from typing import Collection, Mapping


def _load_loader():
    mod = sys.modules.get("samurai__loader") or sys.modules.get("ai._loader")
    if mod is not None:
        sys.modules.setdefault("samurai__loader", mod)
        return mod
    path = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_loader.py")
    )
    spec = importlib.util.spec_from_file_location("samurai__loader", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["samurai__loader"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        if sys.modules.get("samurai__loader") is mod:
            del sys.modules["samurai__loader"]
        raise
    return mod


def _load_corpus_schema():
    existing = getattr(facts, "_CORPUS_SCHEMA", None)
    if existing is not None:
        return existing
    mod = sys.modules.get("ai.corpus.schema") or sys.modules.get("samurai_corpus_schema")
    if mod is not None:
        return mod
    path = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "corpus", "schema.py")
    )
    return _LOADER.load_file("samurai_corpus_schema", path)


_LOADER = _load_loader()
facts = _LOADER.load_facts()
weave = _LOADER.beside(__file__, "weave")
_SCHEMA = _load_corpus_schema()


def _on_map(tile: tuple[int, int]) -> bool:
    """True when `(x, y)` lies inside Stronghold Crusader's 400x400 diamond map."""
    x, y = tile
    if y < 0 or y >= facts.MAP_TILES:
        return False
    half = facts.MAP_TILES // 2
    first = half - 1 - y if y < half else y - half
    return first <= x < facts.MAP_TILES - first


def _chessboard(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

HIGH_PRIORITY_THREATS = {
    facts.FIRE_THROWER: 2.2,
    facts.CROSSBOWMAN: 1.9,
    facts.ASSASSIN: 1.85,
    facts.HORSE_ARCHER: 1.75,
    facts.TREBUCHET: 2.0,
    facts.CATAPULT: 1.9,
    facts.BATTERING_RAM: 1.8,
    facts.SIEGE_TOWER: 1.8,
    facts.FIRE_BALLISTA: 1.9,
    facts.BALLISTA: 1.7,
    facts.SWORDSMAN: 1.5,
    facts.ARAB_SWORDSMAN: 1.5,
    facts.KNIGHT: 1.6,
    facts.MACEMAN: 1.45,
    facts.ARAB_ARCHER: 1.35,
    facts.ARCHER: 1.25,
    facts.SLAVE: 0.45,
    facts.PEASANT: 0.15,
}
ANTI_PROJECTILE_RANGES = {
    facts.BALLISTA: 85.0,
    facts.FIRE_BALLISTA: 54.0,
    facts.CROSSBOWMAN: 54.0,
    facts.ARCHER: 54.0,
    facts.ARAB_ARCHER: 54.0,
    facts.HORSE_ARCHER: 54.0,
    facts.SLINGER: 22.0,
}
DEFAULT_BOLT_WEAVE_LEG = weave.LEG  # 2 tiles per turn (`ai/brain/weave.py`)

# OpenSHC `processEntityDamageToUnit.cpp:144-164, 250-252` siege engine unit types
# whose non-siege projectile damage (arrows, bolts, sling stones) is halved (`_damage /= 2`).
_SIEGE_UNIT_TYPES: frozenset[int] = frozenset(_SCHEMA.SIEGE_UNIT_TYPES)

# Siege shooters whose projectiles check `siege_one_shot_threshold` (`damage > threshold` -> splat)
_SIEGE_PROJECTILE_SHOOTERS: frozenset[int] = frozenset(
    {
        facts.BALLISTA,
        facts.FIRE_BALLISTA,
        facts.MANGONEL,
        facts.CATAPULT,
        facts.TREBUCHET,
    }
)

# OpenSHC `processEntityDamageToUnit.cpp:263-318` Vanilla siege unit damage baselines
_MANGONEL_DAMAGE: Mapping[int, int] = _SCHEMA.VANILLA_SIEGE_MANGONEL_DAMAGE
_MANGONEL_DEFAULT_DAMAGE = _SCHEMA.VANILLA_SIEGE_MANGONEL_DEFAULT_DAMAGE
_BASE_BALLISTA_DAMAGE: Mapping[int, int] = _SCHEMA.VANILLA_SIEGE_BALLISTA_DAMAGE
_BASE_CATAPULT_DAMAGE: Mapping[int, int] = _SCHEMA.VANILLA_SIEGE_CATAPULT_DAMAGE
_BASE_TREBUCHET_DAMAGE: Mapping[int, int] = _SCHEMA.VANILLA_SIEGE_TREBUCHET_DAMAGE
_BASE_BALLISTA_DEFAULT = _SCHEMA.VANILLA_SIEGE_BALLISTA_DEFAULT_DAMAGE
_BASE_CATAPULT_DEFAULT = _SCHEMA.VANILLA_SIEGE_CATAPULT_DEFAULT_DAMAGE
_BASE_TREBUCHET_DEFAULT = _SCHEMA.VANILLA_SIEGE_TREBUCHET_DEFAULT_DAMAGE
_BASE_SIEGE_ONE_SHOT_THRESHOLD = _SCHEMA.VANILLA_SIEGE_ONE_SHOT_THRESHOLD

# Vanilla 1.41 `ai/catalog/fight.json` shot-scale baselines against UT_A_ASSASSIN (73)
_VANILLA_ARROW_BASELINE = 1500.0
_VANILLA_BOLT_BASELINE = 8000.0
_VANILLA_STONE_BASELINE = 500.0
_ARROW_SHOOTERS = (facts.ARCHER, facts.ARAB_ARCHER, facts.HORSE_ARCHER)
_UNIT_TYPE_DIM = 80


def _dist(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ---------------------------------------------------------------------------
# Immutable OpenSHC Combat Snapshot & Caching (Astra P1 #9)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class CombatSnapshot:
    """Immutable OpenSHC combat tables resolved once per ruleset/fight combination."""

    unit_health: Mapping[int, int]
    arrow_damage: Mapping[int, int]
    bolt_damage: Mapping[int, int]
    sling_damage: Mapping[int, int]
    unit_range: Mapping[int, float]
    threat_dps: Mapping[int, float]
    ballista_damage: Mapping[int, int] = dataclasses.field(
        default_factory=lambda: _BASE_BALLISTA_DAMAGE
    )
    mangonel_damage: Mapping[int, int] = dataclasses.field(default_factory=lambda: _MANGONEL_DAMAGE)
    catapult_damage: Mapping[int, int] = dataclasses.field(
        default_factory=lambda: _BASE_CATAPULT_DAMAGE
    )
    trebuchet_damage: Mapping[int, int] = dataclasses.field(
        default_factory=lambda: _BASE_TREBUCHET_DAMAGE
    )
    ballista_default_damage: int = _BASE_BALLISTA_DEFAULT
    mangonel_default_damage: int = _MANGONEL_DEFAULT_DAMAGE
    catapult_default_damage: int = _BASE_CATAPULT_DEFAULT
    trebuchet_default_damage: int = _BASE_TREBUCHET_DEFAULT
    siege_one_shot_threshold: int = _BASE_SIEGE_ONE_SHOT_THRESHOLD


def _compute_threat_dps(unit_type: int, melee_max: float) -> float:
    if unit_type in facts.RANGE:
        ranged_factor = 1.6 if unit_type in (facts.CROSSBOWMAN, facts.FIRE_THROWER) else 1.25
        base = max(float(melee_max), 55.0 * ranged_factor)
    elif unit_type in facts.ENGINES:
        base = 120.0
    else:
        base = float(melee_max)
    return base * HIGH_PRIORITY_THREATS.get(unit_type, 1.0)


def _build_vanilla_base_dicts() -> tuple[
    dict[int, int],
    dict[int, int],
    dict[int, int],
    dict[int, int],
    dict[int, float],
    dict[int, float],
]:
    vc = _SCHEMA.VANILLA_COMBAT
    health: dict[int, int] = {int(k): int(v) for k, v in facts.HEALTH.items()}
    for k, v in vc.unit_health.items():
        if v is not None:
            health[int(k)] = int(v)

    arrow: dict[int, int] = {int(k): int(v) for k, v in facts.ARROW.items()}
    for k, v in vc.unit_arrow_damage.items():
        if v is not None:
            arrow[int(k)] = int(v)

    bolt: dict[int, int] = {int(k): int(v) for k, v in vc.unit_bolt_damage.items() if v is not None}
    sling: dict[int, int] = {
        int(k): int(v) for k, v in vc.unit_sling_damage.items() if v is not None
    }

    ranges: dict[int, float] = {int(k): float(v) for k, v in facts.RANGE.items() if v > 0}
    for k, eng in facts.ENGINES.items():
        reach = eng.get("reach", 0)
        if reach > 0:
            ranges[int(k)] = float(reach)
    for k, v in vc.unit_nominal_range.items():
        if v is not None and v > 0:
            ranges[int(k)] = float(v)

    melee_max: dict[int, float] = {}
    for uid, row in facts.MELEE.items():
        melee_max[int(uid)] = float(max(row.values(), default=10.0)) if row else 10.0

    return health, arrow, bolt, sling, ranges, melee_max


(
    _BASE_HEALTH,
    _BASE_ARROW,
    _BASE_BOLT,
    _BASE_SLING,
    _BASE_RANGES,
    _BASE_MELEE_MAX,
) = _build_vanilla_base_dicts()


def _build_threat_dps_map(melee_max: Mapping[int, float]) -> Mapping[int, float]:
    all_uids = set(melee_max) | set(_BASE_HEALTH) | set(HIGH_PRIORITY_THREATS) | set(facts.RANGE)
    return MappingProxyType(
        {uid: _compute_threat_dps(uid, melee_max.get(uid, 10.0)) for uid in all_uids}
    )


_VANILLA_SNAPSHOT = CombatSnapshot(
    unit_health=MappingProxyType(dict(_BASE_HEALTH)),
    arrow_damage=MappingProxyType(dict(_BASE_ARROW)),
    bolt_damage=MappingProxyType(dict(_BASE_BOLT)),
    sling_damage=MappingProxyType(dict(_BASE_SLING)),
    unit_range=MappingProxyType(dict(_BASE_RANGES)),
    threat_dps=_build_threat_dps_map(_BASE_MELEE_MAX),
)

# Weakref-backed O(1) cache for immutable frozen rulesets (LiveRuleset / CombatRules)
# when invoked without ad-hoc mutable `fight` or `unit_ranges` overlays.
_SNAPSHOT_RULES_CACHE: dict[int, tuple[weakref.ref, CombatSnapshot]] = {}


def _first_mapping(obj, *names: str) -> Mapping | None:
    for name in names:
        val = getattr(obj, name, None)
        if isinstance(val, collections.abc.Mapping) and val:
            return val
    return None


def _first_mapping_present(obj, *names: str) -> Mapping | None:
    for name in names:
        val = getattr(obj, name, None)
        if isinstance(val, collections.abc.Mapping):
            return val
    return None


def _is_vanilla_rules(rules) -> bool:
    if rules is None or rules is _SCHEMA.VANILLA or rules is _SCHEMA.VANILLA_COMBAT:
        return True
    if getattr(rules, "is_modded", None) is False:
        return True
    if getattr(rules, "provenance", None) == "openshc_141_base":
        if isinstance(rules, _SCHEMA.CombatRules):
            return rules == _SCHEMA.VANILLA_COMBAT
        return True
    return False


def _replace_int_map(
    baseline: Mapping[int, int], src: Mapping | None
) -> tuple[dict[int, int], bool]:
    if src is None:
        return dict(baseline), False
    out: dict[int, int] = {}
    for k, v in src.items():
        if v is None:
            continue
        try:
            out[int(k)] = int(v)
        except (TypeError, ValueError):
            continue
    return out, (out != baseline)


def _overlay_int_map(dst: dict[int, int], src: Mapping | None) -> bool:
    if not src:
        return False
    changed = False
    for k, v in src.items():
        if v is None:
            continue
        try:
            ki = int(k)
            vi = int(v)
        except (TypeError, ValueError):
            continue
        if dst.get(ki) != vi:
            dst[ki] = vi
            changed = True
    return changed


def _overlay_range_map(dst: dict[int, float], src: Mapping | None) -> bool:
    if not src:
        return False
    changed = False
    for k, v in src.items():
        if v is None:
            continue
        try:
            ki = int(k)
            vf = float(v)
        except (TypeError, ValueError):
            continue
        if vf > 0.0 and dst.get(ki) != vf:
            dst[ki] = vf
            changed = True
    return changed


def _extract_duck_units_overrides(
    rules,
    health: dict[int, int],
    arrow: dict[int, int],
    bolt: dict[int, int],
    sling: dict[int, int],
    ranges: dict[int, float],
    melee_max: dict[int, float],
    ballista: dict[int, int],
    mangonel: dict[int, int],
    catapult: dict[int, int],
    trebuchet: dict[int, int],
) -> bool:
    units_map = getattr(rules, "units", None)
    if not isinstance(units_map, collections.abc.Mapping):
        return False
    changed = False
    for raw_uid, spec in units_map.items():
        try:
            uid = int(raw_uid)
        except (TypeError, ValueError):
            continue
        get = (
            spec.get
            if isinstance(spec, collections.abc.Mapping)
            else lambda k, d=None, o=spec: getattr(o, k, d)
        )
        hp = get("health") if get("health") is not None else get("hp")
        if hp is not None:
            health[uid] = int(hp)
            changed = True
        arr = get("arrow_damage") if get("arrow_damage") is not None else get("arrowDamage")
        if arr is not None:
            arrow[uid] = int(arr)
            changed = True
        blt = get("bolt_damage")
        if blt is None:
            blt = get("xbow_damage") if get("xbow_damage") is not None else get("xbowDamage")
        if blt is not None:
            bolt[uid] = int(blt)
            changed = True
        slg = get("sling_damage")
        if slg is None:
            slg = get("stone_damage") if get("stone_damage") is not None else get("stoneDamage")
        if slg is not None:
            sling[uid] = int(slg)
            changed = True
        bal = (
            get("ballista_damage")
            if get("ballista_damage") is not None
            else get("ballistaBoltDamage")
        )
        if bal is not None:
            ballista[uid] = int(bal)
            changed = True
        man = (
            get("mangonel_damage") if get("mangonel_damage") is not None else get("mangonelDamage")
        )
        if man is not None:
            mangonel[uid] = int(man)
            changed = True
        cat = (
            get("catapult_damage")
            if get("catapult_damage") is not None
            else get("catapultRockDamage")
        )
        if cat is not None:
            catapult[uid] = int(cat)
            changed = True
        treb = (
            get("trebuchet_damage")
            if get("trebuchet_damage") is not None
            else get("trebuchetRockDamage")
        )
        if treb is not None:
            trebuchet[uid] = int(treb)
            changed = True
        rng = get("range") if get("range") is not None else get("nominal_range")
        if rng is not None and float(rng) > 0:
            ranges[uid] = float(rng)
            changed = True
        bm = get("base_melee")
        if bm is None:
            bm = get("melee_damage") if get("melee_damage") is not None else get("baseMeleeDamage")
        if bm is not None:
            melee_max[uid] = max(melee_max.get(uid, 0.0), float(bm))
            changed = True
    return changed


def _build_rules_snapshot(rules) -> CombatSnapshot:
    if _is_vanilla_rules(rules):
        return _VANILLA_SNAPSHOT

    is_frozen = bool(getattr(getattr(rules, "__dataclass_params__", None), "frozen", False))
    if is_frozen:
        rid = id(rules)
        cached = _SNAPSHOT_RULES_CACHE.get(rid)
        if cached is not None and cached[0]() is rules:
            return cached[1]

    health = dict(_BASE_HEALTH)
    arrow = dict(_BASE_ARROW)
    bolt = dict(_BASE_BOLT)
    sling = dict(_BASE_SLING)
    ranges = dict(_BASE_RANGES)
    melee_max = dict(_BASE_MELEE_MAX)
    ballista, bal_changed = _replace_int_map(
        _BASE_BALLISTA_DAMAGE,
        _first_mapping_present(rules, "unit_ballista_damage", "ballista_damage"),
    )
    mangonel, man_changed = _replace_int_map(
        _MANGONEL_DAMAGE,
        _first_mapping_present(rules, "unit_mangonel_damage", "mangonel_damage"),
    )
    catapult, cat_changed = _replace_int_map(
        _BASE_CATAPULT_DAMAGE,
        _first_mapping_present(rules, "unit_catapult_damage", "catapult_damage"),
    )
    trebuchet, treb_changed = _replace_int_map(
        _BASE_TREBUCHET_DAMAGE,
        _first_mapping_present(rules, "unit_trebuchet_damage", "trebuchet_damage"),
    )
    ballista_def = _BASE_BALLISTA_DEFAULT
    mangonel_def = _MANGONEL_DEFAULT_DAMAGE
    catapult_def = _BASE_CATAPULT_DEFAULT
    trebuchet_def = _BASE_TREBUCHET_DEFAULT
    one_shot_thresh = _BASE_SIEGE_ONE_SHOT_THRESHOLD

    changed = bal_changed or man_changed or cat_changed or treb_changed
    changed |= _overlay_int_map(health, _first_mapping(rules, "unit_health", "unit_hp", "health"))
    changed |= _overlay_int_map(arrow, _first_mapping(rules, "unit_arrow_damage", "arrow_damage"))
    changed |= _overlay_int_map(
        bolt,
        _first_mapping(rules, "unit_xbow_damage", "unit_bolt_damage", "bolt_damage", "xbow_damage"),
    )
    changed |= _overlay_int_map(
        sling,
        _first_mapping(
            rules, "unit_stone_damage", "unit_sling_damage", "sling_damage", "stone_damage"
        ),
    )
    changed |= _overlay_range_map(
        ranges, _first_mapping(rules, "unit_range", "unit_nominal_range", "ranges")
    )

    for attr, cur in (
        ("siege_ballista_default_damage", ballista_def),
        ("ballista_default_damage", ballista_def),
    ):
        val = getattr(rules, attr, None)
        if val is not None and int(val) != cur:
            ballista_def = int(val)
            changed = True
            break
    for attr, cur in (
        ("siege_mangonel_default_damage", mangonel_def),
        ("mangonel_default_damage", mangonel_def),
    ):
        val = getattr(rules, attr, None)
        if val is not None and int(val) != cur:
            mangonel_def = int(val)
            changed = True
            break
    for attr, cur in (
        ("siege_catapult_default_damage", catapult_def),
        ("catapult_default_damage", catapult_def),
    ):
        val = getattr(rules, attr, None)
        if val is not None and int(val) != cur:
            catapult_def = int(val)
            changed = True
            break
    for attr, cur in (
        ("siege_trebuchet_default_damage", trebuchet_def),
        ("trebuchet_default_damage", trebuchet_def),
    ):
        val = getattr(rules, attr, None)
        if val is not None and int(val) != cur:
            trebuchet_def = int(val)
            changed = True
            break
    raw_os = getattr(rules, "siege_one_shot_threshold", None)
    if raw_os is not None and int(raw_os) != one_shot_thresh:
        one_shot_thresh = int(raw_os)
        changed = True

    # Melee threat DPS updates from modded 80x80 matrix or base/vs overrides
    m_matrix = getattr(rules, "unit_melee_matrix", None)
    if (
        isinstance(m_matrix, (tuple, list))
        and len(m_matrix) >= _UNIT_TYPE_DIM
        and m_matrix != _SCHEMA.VANILLA_MELEE_MATRIX
    ):
        def_ids = tuple(k for k in facts.HEALTH if 0 <= k < _UNIT_TYPE_DIM)
        for att in facts.MELEE:
            if 0 <= att < len(m_matrix) and m_matrix[att] != _SCHEMA.VANILLA_MELEE_MATRIX[att]:
                row = m_matrix[att]
                melee_max[att] = float(max((row[d] for d in def_ids), default=10))
                changed = True
    else:
        bm_map = _first_mapping(rules, "unit_base_melee", "melee_damage")
        if bm_map:
            for k, v in bm_map.items():
                if v is not None:
                    melee_max[int(k)] = max(melee_max.get(int(k), 0.0), float(v))
                    changed = True
        vs_map = _first_mapping(rules, "unit_melee_vs")
        if vs_map:
            for k, row in vs_map.items():
                if isinstance(row, collections.abc.Mapping) and row:
                    hi = max((float(v) for v in row.values() if v is not None), default=0.0)
                    if hi > melee_max.get(int(k), 0.0):
                        melee_max[int(k)] = hi
                        changed = True

    changed |= _extract_duck_units_overrides(
        rules,
        health,
        arrow,
        bolt,
        sling,
        ranges,
        melee_max,
        ballista,
        mangonel,
        catapult,
        trebuchet,
    )

    snap = (
        _VANILLA_SNAPSHOT
        if not changed
        else CombatSnapshot(
            unit_health=MappingProxyType(health),
            arrow_damage=MappingProxyType(arrow),
            bolt_damage=MappingProxyType(bolt),
            sling_damage=MappingProxyType(sling),
            unit_range=MappingProxyType(ranges),
            threat_dps=_build_threat_dps_map(melee_max),
            ballista_damage=MappingProxyType(ballista),
            mangonel_damage=MappingProxyType(mangonel),
            catapult_damage=MappingProxyType(catapult),
            trebuchet_damage=MappingProxyType(trebuchet),
            ballista_default_damage=ballista_def,
            mangonel_default_damage=mangonel_def,
            catapult_default_damage=catapult_def,
            trebuchet_default_damage=trebuchet_def,
            siege_one_shot_threshold=one_shot_thresh,
        )
    )
    if is_frozen:
        rid = id(rules)
        try:
            ref = weakref.ref(rules, lambda _r, _id=rid: _SNAPSHOT_RULES_CACHE.pop(_id, None))
            _SNAPSHOT_RULES_CACHE[rid] = (ref, snap)
        except TypeError:
            pass
    return snap


def resolve_combat_snapshot(
    *,
    unit_ranges: Mapping[int, float] | None = None,
    rules=None,
    fight: Mapping | None = None,
) -> CombatSnapshot:
    """Resolve ONE immutable OpenSHC combat snapshot for `(rules, fight, unit_ranges)`.

    Precedence:
    - Weapon range: `unit_ranges` > `fight["reach"]` > `rules.unit_range` > Vanilla 1.41.
    - Exact HP / arrow / bolt / sling tables: explicit modded `rules` exact integers >
      non-Vanilla `fight` overlays > authoritative OpenSHC Vanilla 1.41 (`VANILLA_COMBAT`).
    """
    base = _build_rules_snapshot(rules)
    has_fight = isinstance(fight, collections.abc.Mapping) and bool(fight)
    has_ur = bool(unit_ranges)
    if not has_fight and not has_ur:
        return base

    rules_is_vanilla = _is_vanilla_rules(rules)
    health = dict(base.unit_health)
    arrow = dict(base.arrow_damage)
    bolt = dict(base.bolt_damage)
    sling = dict(base.sling_damage)
    ranges = dict(base.unit_range)
    melee_changed = False
    melee_max: dict[int, float] | None = None
    changed = False

    if has_fight:
        # 1. Range precedence: fight["reach"] overrides rules.unit_range
        f_reach = fight.get("reach")
        if isinstance(f_reach, collections.abc.Mapping):
            changed |= _overlay_range_map(ranges, f_reach)

        # 2. Health overlay from fight when rules did not already set a modded value
        f_health = fight.get("health")
        if isinstance(f_health, collections.abc.Mapping):
            rules_hp = (
                {}
                if rules_is_vanilla
                else (_first_mapping(rules, "unit_health", "unit_hp", "health") or {})
            )
            for k, v in f_health.items():
                if v is None:
                    continue
                try:
                    ki = int(k)
                    vi = int(v)
                except (TypeError, ValueError):
                    continue
                if ki in rules_hp and rules_hp[ki] is not None:
                    continue
                if vi != _BASE_HEALTH.get(ki) and health.get(ki) != vi:
                    health[ki] = vi
                    changed = True

        # 3. Projectile damage overlay from fight["shots"] ONLY where scale diverges from Vanilla
        #    (prevents float-rounding drift on unmodified Vanilla tables like 0.0187*8000=149.6!)
        f_shots = fight.get("shots")
        if isinstance(f_shots, collections.abc.Mapping):
            rules_arr = (
                {}
                if rules_is_vanilla
                else (_first_mapping(rules, "unit_arrow_damage", "arrow_damage") or {})
            )
            rules_blt = (
                {}
                if rules_is_vanilla
                else (
                    _first_mapping(
                        rules, "unit_xbow_damage", "unit_bolt_damage", "bolt_damage", "xbow_damage"
                    )
                    or {}
                )
            )
            rules_slg = (
                {}
                if rules_is_vanilla
                else (
                    _first_mapping(
                        rules,
                        "unit_stone_damage",
                        "unit_sling_damage",
                        "sling_damage",
                        "stone_damage",
                    )
                    or {}
                )
            )

            for shooter_id in _ARROW_SHOOTERS:
                row = f_shots.get(shooter_id)
                if isinstance(row, collections.abc.Mapping):
                    van_row = facts.SHOTS.get(shooter_id, {})
                    for k, scale in row.items():
                        if scale is None:
                            continue
                        try:
                            ki = int(k)
                            sf = float(scale)
                        except (TypeError, ValueError):
                            continue
                        if ki in rules_arr and rules_arr[ki] is not None:
                            continue
                        van_s = van_row.get(ki)
                        if van_s is not None and abs(sf - float(van_s)) <= 1e-6:
                            continue
                        vi = max(0, round(sf * _VANILLA_ARROW_BASELINE))
                        if arrow.get(ki) != vi:
                            arrow[ki] = vi
                            changed = True
                    break

            xbow_row = f_shots.get(facts.CROSSBOWMAN)
            if isinstance(xbow_row, collections.abc.Mapping):
                van_row = facts.SHOTS.get(facts.CROSSBOWMAN, {})
                for k, scale in xbow_row.items():
                    if scale is None:
                        continue
                    try:
                        ki = int(k)
                        sf = float(scale)
                    except (TypeError, ValueError):
                        continue
                    if ki in rules_blt and rules_blt[ki] is not None:
                        continue
                    van_s = van_row.get(ki)
                    if van_s is not None and abs(sf - float(van_s)) <= 1e-6:
                        continue
                    vi = max(0, round(sf * _VANILLA_BOLT_BASELINE))
                    if bolt.get(ki) != vi:
                        bolt[ki] = vi
                        changed = True

            sling_row = f_shots.get(facts.SLINGER)
            if isinstance(sling_row, collections.abc.Mapping):
                van_row = facts.SHOTS.get(facts.SLINGER, {})
                for k, scale in sling_row.items():
                    if scale is None:
                        continue
                    try:
                        ki = int(k)
                        sf = float(scale)
                    except (TypeError, ValueError):
                        continue
                    if ki in rules_slg and rules_slg[ki] is not None:
                        continue
                    van_s = van_row.get(ki)
                    if van_s is not None and abs(sf - float(van_s)) <= 1e-6:
                        continue
                    vi = max(0, round(sf * _VANILLA_STONE_BASELINE))
                    if sling.get(ki) != vi:
                        sling[ki] = vi
                        changed = True

        # 4. Melee overrides from fight when rules is Vanilla
        f_melee = fight.get("melee")
        if rules_is_vanilla and isinstance(f_melee, collections.abc.Mapping):
            for k, row in f_melee.items():
                if not isinstance(row, collections.abc.Mapping) or not row:
                    continue
                try:
                    ki = int(k)
                    hi = float(max(row.values()))
                except (TypeError, ValueError):
                    continue
                if hi != _BASE_MELEE_MAX.get(ki):
                    if melee_max is None:
                        melee_max = dict(_BASE_MELEE_MAX)
                    melee_max[ki] = hi
                    melee_changed = True
                    changed = True

    if has_ur:
        changed |= _overlay_range_map(ranges, unit_ranges)

    if not changed:
        return base

    return CombatSnapshot(
        unit_health=MappingProxyType(health),
        arrow_damage=MappingProxyType(arrow),
        bolt_damage=MappingProxyType(bolt),
        sling_damage=MappingProxyType(sling),
        unit_range=MappingProxyType(ranges),
        threat_dps=_build_threat_dps_map(melee_max) if melee_changed else base.threat_dps,
        ballista_damage=base.ballista_damage,
        mangonel_damage=base.mangonel_damage,
        catapult_damage=base.catapult_damage,
        trebuchet_damage=base.trebuchet_damage,
        ballista_default_damage=base.ballista_default_damage,
        mangonel_default_damage=base.mangonel_default_damage,
        catapult_default_damage=base.catapult_default_damage,
        trebuchet_default_damage=base.trebuchet_default_damage,
        siege_one_shot_threshold=base.siege_one_shot_threshold,
    )


def _resolve_unit_ranges(
    unit_ranges: dict[int, float] | None = None,
    *,
    rules=None,
    fight: dict | None = None,
) -> dict[int, float] | None:
    """Resolve live weapon range overrides with merged precedence:
    `unit_ranges` > `fight["reach"]` > `rules.unit_range` (preserves siege/ballista ranges)."""
    merged: dict[int, float] = {}
    sources: list[Mapping] = []
    if rules is not None:
        r_map = getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None)
        if r_map:
            sources.append(r_map)
    if isinstance(fight, collections.abc.Mapping) and isinstance(
        fight.get("reach"), collections.abc.Mapping
    ):
        sources.append(fight["reach"])
    if unit_ranges:
        sources.append(unit_ranges)
    for src in sources:
        for k, v in src.items():
            try:
                ki = int(k)
                vf = float(v)
            except (TypeError, ValueError):
                continue
            if vf > 0:
                merged[ki] = vf
    return merged or None


def _unit_reach(
    unit_type: int,
    *,
    max_range: float | None = None,
    resolved_ranges: Mapping[int, float] | None = None,
    fallback: float = 12.0,
) -> float:
    if max_range is not None:
        return float(max_range)
    if resolved_ranges is not None and unit_type in resolved_ranges:
        return float(resolved_ranges[unit_type])
    if unit_type in facts.RANGE:
        return float(facts.RANGE[unit_type])
    if unit_type in facts.ENGINES:
        return float(facts.ENGINES[unit_type]["reach"])
    return fallback


def _unit_threat_dps(unit_type: int, snapshot: CombatSnapshot | None = None) -> float:
    """Estimate combat danger rate of an enemy unit type from active OpenSHC tables."""
    snap = _VANILLA_SNAPSHOT if snapshot is None else snapshot
    cached = snap.threat_dps.get(unit_type)
    if cached is not None:
        return cached
    return _compute_threat_dps(unit_type, 10.0)


def _shot_damage_int(shooter_type: int, target_type: int, snap: CombatSnapshot) -> int:
    """Exact OpenSHC single-shot damage (`processEntityDamageToUnit.cpp:235-318`)."""
    if shooter_type == facts.BALLISTA:
        return int(snap.ballista_damage.get(target_type, snap.ballista_default_damage))
    if shooter_type == facts.FIRE_BALLISTA:
        return int((snap.ballista_damage.get(target_type, snap.ballista_default_damage) * 2) // 3)
    if shooter_type == facts.CATAPULT:
        return int(snap.catapult_damage.get(target_type, snap.catapult_default_damage))
    if shooter_type == facts.TREBUCHET:
        return int(snap.trebuchet_damage.get(target_type, snap.trebuchet_default_damage))
    if shooter_type == facts.MANGONEL:
        return int(snap.mangonel_damage.get(target_type, snap.mangonel_default_damage))
    if shooter_type == facts.FIRE_THROWER:
        return 6000

    # Non-siege projectiles (`processEntityDamageToUnit.cpp:235-252`):
    # ET_ARROW_AND_DEFAULT -> ARROW_DAMAGE, ET_SLINGER -> STONE_DAMAGE, else -> BOLT_DAMAGE
    if shooter_type == facts.CROSSBOWMAN:
        raw = snap.bolt_damage.get(target_type)
        if raw is None:
            raw = snap.arrow_damage.get(target_type, 1500)
    elif shooter_type == facts.SLINGER:
        raw = snap.sling_damage.get(target_type)
        if raw is None:
            raw = snap.arrow_damage.get(target_type, 500)
    else:
        raw = snap.arrow_damage.get(target_type, 1500)

    dmg = int(raw)
    if target_type in _SIEGE_UNIT_TYPES:
        dmg //= 2
    return max(1, dmg)


def _is_siege_one_shot_hit(shooter_type: int, damage: int, snap: CombatSnapshot) -> bool:
    """True iff a siege projectile hit triggers OpenSHC's instant splat (`damage > threshold`)."""
    return (
        shooter_type in _SIEGE_PROJECTILE_SHOOTERS
        and damage > 0
        and damage > snap.siege_one_shot_threshold
    )


def is_siege_one_shot(
    shooter_type: int,
    target_type: int,
    *,
    rules=None,
    fight: Mapping | None = None,
    snapshot: CombatSnapshot | None = None,
) -> bool:
    """True iff a hit from `shooter_type` onto `target_type` triggers instant siege splat."""
    snap = snapshot if snapshot is not None else resolve_combat_snapshot(rules=rules, fight=fight)
    st = int(shooter_type)
    dmg = _shot_damage_int(st, int(target_type), snap)
    return _is_siege_one_shot_hit(st, dmg, snap)


def shot_damage(
    shooter_type: int,
    target_type: int,
    *,
    rules=None,
    fight: Mapping | None = None,
    snapshot: CombatSnapshot | None = None,
) -> float:
    """Single-shot damage from `shooter_type` onto `target_type` under active OpenSHC tables."""
    snap = snapshot if snapshot is not None else resolve_combat_snapshot(rules=rules, fight=fight)
    return float(_shot_damage_int(int(shooter_type), int(target_type), snap))


def _shot_damage_estimate(
    shooter_type: int,
    target_type: int,
    *,
    rules=None,
    fight: Mapping | None = None,
    snapshot: CombatSnapshot | None = None,
) -> float:
    """Backward-compatible wrapper around `shot_damage` using active OpenSHC tables."""
    return shot_damage(shooter_type, target_type, rules=rules, fight=fight, snapshot=snapshot)


# ---------------------------------------------------------------------------
# 1. Focus-Fire Target Selection & O(N) Spatial-Grid Overkill-Aware Assignment
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class FocusTarget:
    """Scored focus-fire candidate."""

    unit_id: int
    unit_type: int
    score: float
    remaining_hp: int
    max_hp: int
    shots_to_kill: int | float
    distance: float


def score_focus_fire_target(
    shooter_tile: tuple[int, int],
    shooter_type: int,
    enemy: dict,
    own_keep: tuple[int, int] | None = None,
    max_range: float | None = None,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
    snapshot: CombatSnapshot | None = None,
) -> FocusTarget | None:
    """Score a single enemy target for focus-fire (finish wounded + eliminate high-DPS threats)."""
    snap = (
        snapshot
        if snapshot is not None
        else resolve_combat_snapshot(unit_ranges=unit_ranges, rules=rules, fight=fight)
    )
    reach = _unit_reach(shooter_type, max_range=max_range, resolved_ranges=snap.unit_range)
    ex = int(enemy["x"])
    ey = int(enemy["y"])
    dx = shooter_tile[0] - ex
    dy = shooter_tile[1] - ey
    d = math.sqrt(dx * dx + dy * dy)
    if d > reach:
        return None
    utype = int(enemy["type"])
    max_hp = int(enemy.get("max_hp", snap.unit_health.get(utype, 10000)))
    hp = int(enemy.get("hp", max_hp))
    if hp <= 0:
        return None

    dmg_i = _shot_damage_int(int(shooter_type), utype, snap)
    if dmg_i <= 0:
        return FocusTarget(
            unit_id=int(enemy["nr"]),
            unit_type=utype,
            score=0.0,
            remaining_hp=hp,
            max_hp=max_hp,
            shots_to_kill=math.inf,
            distance=d,
        )
    shots = (
        1 if _is_siege_one_shot_hit(int(shooter_type), dmg_i, snap) else (hp + dmg_i - 1) // dmg_i
    )
    dps = _unit_threat_dps(utype, snap)

    # Strong finish-wounded bonus: removing an almost-dead enemy eliminates 100% of its DPS!
    hp_ratio = min(1.0, hp / max(1, max_hp))
    wound_mult = 1.0 + 2.5 * (1.0 - hp_ratio)
    proximity_mult = 1.0 + (20.0 / (d if d > 4.0 else 4.0))
    if own_keep is None:
        keep_mult = 1.0
    else:
        kdx = ex - own_keep[0]
        kdy = ey - own_keep[1]
        kd = math.sqrt(kdx * kdx + kdy * kdy)
        keep_mult = 1.0 + (25.0 / (kd if kd > 5.0 else 5.0))

    # Vulnerable enemy lord bonus if already below 50% HP
    lord_bonus = 2.0 if (utype == facts.LORD and hp_ratio <= 0.5) else 1.0

    score = (((dps * wound_mult) * proximity_mult) * (keep_mult * lord_bonus)) / float(shots)
    return FocusTarget(
        unit_id=int(enemy["nr"]),
        unit_type=utype,
        score=score,
        remaining_hp=hp,
        max_hp=max_hp,
        shots_to_kill=shots,
        distance=d,
    )


def select_focus_fire_target(
    shooter_tile: tuple[int, int],
    shooter_type: int,
    enemies: list[dict],
    own_keep: tuple[int, int] | None = None,
    max_range: float | None = None,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
    snapshot: CombatSnapshot | None = None,
) -> FocusTarget | None:
    """Select the single best focus-fire target via O(N) linear argmax (no full sort)."""
    if not enemies:
        return None
    snap = (
        snapshot
        if snapshot is not None
        else resolve_combat_snapshot(unit_ranges=unit_ranges, rules=rules, fight=fight)
    )
    best: FocusTarget | None = None
    for enemy in enemies:
        item = score_focus_fire_target(
            shooter_tile,
            shooter_type,
            enemy,
            own_keep,
            max_range,
            snapshot=snap,
        )
        if item is None or not math.isfinite(item.shots_to_kill):
            continue
        if best is None or (
            item.score > best.score
            or (
                item.score == best.score
                and (
                    item.remaining_hp < best.remaining_hp
                    or (
                        item.remaining_hp == best.remaining_hp
                        and (
                            item.distance < best.distance
                            or (item.distance == best.distance and item.unit_id < best.unit_id)
                        )
                    )
                )
            )
        ):
            best = item
    return best


def assign_focus_fire(
    shooters: list[dict],
    enemies: list[dict],
    own_keep: tuple[int, int] | None = None,
    allow_overkill: bool = False,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
    protected_shooters: Collection[int] | None = None,
) -> dict[int, int]:
    """Assign each shooter to an enemy target with O(N) spatial grid & strict overkill prevention.

    Allocates shooters (ascending `nr`) to the highest-priority in-range target until its
    remaining HP is covered by one lethal volley, then spills excess shooters onto the
    next-highest uncovered target in range.
    - Resolves one immutable OpenSHC `CombatSnapshot` ONCE per call (live `unit_health`,
      `arrow_damage`, `bolt_damage`, `sling_damage`, `unit_range`).
    - Builds a spatial cell grid (`cell = max(1, ceil(max_reach))`) over enemy candidates
      and inspects only cells within Chebyshev reach of each shooter.
    - Tracks remaining enemy HP in place (zero per-shooter full-dict copying) and selects
      targets via a single linear argmax pass (no `sorted()` over enemies).
    - Skips any shooter whose `nr` is in `protected_shooters` (when provided).
    - When `allow_overkill=False` (default), excess shooters are NOT reallocated onto targets
      already lethally covered. When `allow_overkill=True`, excess shooters spill onto the
      least-overkilled in-range threat.
    """
    if not shooters or not enemies:
        return {}

    protected = (
        frozenset(int(uid) for uid in protected_shooters)
        if protected_shooters is not None
        else None
    )

    # Resolve combat tables ONCE per call.
    snap = resolve_combat_snapshot(unit_ranges=unit_ranges, rules=rules, fight=fight)
    snap_ranges = snap.unit_range
    snap_health = snap.unit_health
    snap_dps = snap.threat_dps

    # Filter, sort, and resolve shooter metadata once.
    active_shooters: list[tuple[int, int, int, int, float]] = []
    max_reach = 0.0
    shooter_type_order: list[int] = []
    stype_to_idx: dict[int, int] = {}
    for s in shooters:
        sid = int(s["nr"])
        if protected is not None and sid in protected:
            continue
        stype = int(s["type"])
        reach = snap_ranges.get(stype)
        if reach is None:
            if stype in facts.RANGE:
                reach = float(facts.RANGE[stype])
            elif stype in facts.ENGINES:
                reach = float(facts.ENGINES[stype]["reach"])
            else:
                reach = 12.0
        if reach > max_reach:
            max_reach = reach
        if stype not in stype_to_idx:
            stype_to_idx[stype] = len(shooter_type_order)
            shooter_type_order.append(stype)
        active_shooters.append((sid, stype, int(s["x"]), int(s["y"]), reach))

    if not active_shooters:
        return {}
    active_shooters.sort(key=lambda item: item[0])

    n_stypes = len(shooter_type_order)
    # Precompute dense 0..79 integer shot-damage LUT per distinct shooter type present.
    dmg_luts: list[list[int]] = [
        [_shot_damage_int(stype, ut, snap) for ut in range(_UNIT_TYPE_DIM)]
        for stype in shooter_type_order
    ]
    is_siege_stype: list[bool] = [
        stype in _SIEGE_PROJECTILE_SHOOTERS for stype in shooter_type_order
    ]
    one_shot_thresh = snap.siege_one_shot_threshold

    # Deduplicate enemies by `nr` (preserving last entry to match dict comprehension parity),
    # then group live enemies by exact spatial/type/max-HP invariant `(utype, ex, ey, max_hp_denom)`
    # inside a 2-level spatial cell grid:
    # - Exact Dominance Theorem: every enemy sharing `(utype, ex, ey, max_hp_denom)` has identical
    #   distance, proximity multiplier, keep multiplier, shot damage, and base threat for EVERY
    #   shooter. For non-negative `dps`, score is monotone non-increasing in remaining `hp`, and
    #   ties break by lower `(hp, eid)`. Thus sorting each group ascending by `(hp, eid)` guarantees
    #   the single head enemy `members[head_pos]` strictly dominates all other members for EVERY
    #   shooter. When hit, its HP decreases so it stays at `head_pos`; when lethally covered,
    #   `head_pos += 1` pops it in O(1) with zero re-sorting — eliminating O(S * E) blowup even
    #   when thousands of enemies stack on a handful of neighboring tiles!
    # - Coarse grid (`cell = max(1, ceil(max_reach))`) + fine sub-cells (`fine_cell = 8`) with
    #   tight AABB & per-shooter-type upper bound `max_base_by_si` enable O(1) exact branch-and-bound
    #   pruning across wider formations with 100% bit-for-bit parity.
    dedup: dict[int, dict] = {}
    for e in enemies:
        dedup[int(e["nr"])] = e

    cell = max(1, math.ceil(max_reach))
    fine_cell = 8
    sqrt = math.sqrt
    lord_type = facts.LORD
    has_keep = own_keep is not None
    kx = own_keep[0] if has_keep else 0
    ky = own_keep[1] if has_keep else 0

    raw_groups: dict[tuple[int, int, int, int], list] = {}
    assigned_dmg: list[int] = []
    live_count = 0

    for eid, e in dedup.items():
        utype = int(e["type"])
        max_hp = int(e.get("max_hp", snap_health.get(utype, 10000)))
        hp = int(e.get("hp", max_hp))
        if hp <= 0:
            continue
        ex = int(e["x"])
        ey = int(e["y"])
        max_hp_denom = max_hp if max_hp > 1 else 1
        gkey = (utype, ex, ey, max_hp_denom)
        bucket = raw_groups.get(gkey)
        if allow_overkill:
            item = (hp, eid, live_count)
            assigned_dmg.append(0)
        else:
            item = (hp, eid)
        if bucket is None:
            raw_groups[gkey] = [item]
        else:
            bucket.append(item)
        live_count += 1

    if live_count == 0:
        return {}

    # Hot mutable group record layout (active head of `(utype, ex, ey, max_hp_denom)`):
    # [0] head_eid, [1] ex, [2] ey, [3] utype, [4] head_hp, [5] head_dps_wound,
    # [6] head_keep_lord, [7] head_eidx, [8] g_bases (list[float]), [9] members (sorted tuple list),
    # [10] head_pos, [11] max_hp_denom, [12] dps, [13] keep_mult, [14] is_lord, [15] ok_group
    # Fine sub-cell record layout:
    # [0] min_x, [1] min_y, [2] max_x, [3] max_y, [4] max_base_by_si, [5] groups, [6] ckey, [7] fkey
    coarse_grid: dict[tuple[int, int], list[list]] = {}
    fine_grid: dict[tuple[int, int, int, int], list] = {}
    all_overkill_sources: list[tuple[tuple[int, int], list]] | None = [] if allow_overkill else None

    for (utype, ex, ey, max_hp_denom), members in raw_groups.items():
        dps = snap_dps.get(utype)
        if dps is None:
            dps = _compute_threat_dps(utype, 10.0)
        if has_keep:
            kdx = ex - kx
            kdy = ey - ky
            kd = sqrt(kdx * kdx + kdy * kdy)
            keep_mult = 1.0 + 25.0 / (kd if kd > 5.0 else 5.0)
        else:
            keep_mult = 1.0
        is_lord = utype == lord_type
        if len(members) > 1:
            members.sort()
        # Defensive guard: negative synthetic DPS cannot assume low-HP dominance; split into singletons.
        group_slices = [[m] for m in members] if (dps < 0.0 and len(members) > 1) else [members]
        ckey = (ex // cell, ey // cell)
        fkey = (ckey[0], ckey[1], ex // fine_cell, ey // fine_cell)

        for g_members in group_slices:
            m0 = g_members[0]
            hp = m0[0]
            eid = m0[1]
            head_eidx = m0[2] if allow_overkill else -1
            hp_ratio = hp / max_hp_denom
            if hp_ratio > 1.0:
                hp_ratio = 1.0
            dps_wound = dps * (1.0 + 2.5 * (1.0 - hp_ratio))
            keep_lord = keep_mult * 2.0 if (is_lord and hp_ratio <= 0.5) else keep_mult
            base_num = dps_wound * keep_lord
            g_bases = [0.0] * n_stypes
            for si in range(n_stypes):
                lut = dmg_luts[si]
                dmg = (
                    lut[utype]
                    if 0 <= utype < _UNIT_TYPE_DIM
                    else _shot_damage_int(shooter_type_order[si], utype, snap)
                )
                if dmg <= 0:
                    g_bases[si] = 0.0
                    continue
                s_need = (
                    1 if (is_siege_stype[si] and dmg > one_shot_thresh) else (hp + dmg - 1) // dmg
                )
                g_bases[si] = base_num / s_need

            grp = [
                eid,
                ex,
                ey,
                utype,
                hp,
                dps_wound,
                keep_lord,
                head_eidx,
                g_bases,
                g_members,
                0,
                max_hp_denom,
                dps,
                keep_mult,
                is_lord,
                None,
            ]
            if all_overkill_sources is not None:
                all_overkill_sources.append((ckey, grp))

            fc = fine_grid.get(fkey)
            if fc is None:
                fc = [ex, ey, ex, ey, list(g_bases), [grp], ckey, fkey]
                fine_grid[fkey] = fc
                cbucket = coarse_grid.get(ckey)
                if cbucket is None:
                    coarse_grid[ckey] = [fc]
                else:
                    cbucket.append(fc)
            else:
                if ex < fc[0]:
                    fc[0] = ex
                elif ex > fc[2]:
                    fc[2] = ex
                if ey < fc[1]:
                    fc[1] = ey
                elif ey > fc[3]:
                    fc[3] = ey
                max_bases = fc[4]
                for si in range(n_stypes):
                    if g_bases[si] > max_bases[si]:
                        max_bases[si] = g_bases[si]
                fc[5].append(grp)

    assignments: dict[int, int] = {}
    coarse_get = coarse_grid.get
    fine_get = fine_grid.get
    cell_range = range
    last_hit_fc: list | None = None
    ok_grid: dict[tuple[int, int], list[list]] | None = None
    ok_get = None
    dirty_ogs: list[list] = []

    for sid, stype, sx, sy, reach in active_shooters:
        if not coarse_grid and not allow_overkill:
            break
        si = stype_to_idx[stype]
        dmg_lut = dmg_luts[si]
        si_is_siege = is_siege_stype[si]
        reach_int = math.ceil(reach)
        reach_sq_pad = (reach + 1e-9) ** 2
        cx_min = (sx - reach_int) // cell
        cx_max = (sx + reach_int) // cell
        cy_min = (sy - reach_int) // cell
        cy_max = (sy + reach_int) // cell

        best_score = -1.0
        best_thresh = -1.0
        best_hp = 0
        best_dist = 0.0
        best_eid = 0
        best_grp = None
        best_fc = None

        if coarse_grid:
            # Seed `best_score` immediately from the previous damaged target's fine cell and the
            # shooter's own fine cell so almost all lower-scoring fine sub-cells prune in O(1)!
            seed1 = last_hit_fc
            seed2 = fine_get((sx // cell, sy // cell, sx // fine_cell, sy // fine_cell))
            if seed2 is seed1:
                seed2 = None
            for seed_fc in (seed1, seed2):
                if seed_fc is None:
                    continue
                dx_m = (
                    seed_fc[0] - sx
                    if sx < seed_fc[0]
                    else (sx - seed_fc[2] if sx > seed_fc[2] else 0)
                )
                dy_m = (
                    seed_fc[1] - sy
                    if sy < seed_fc[1]
                    else (sy - seed_fc[3] if sy > seed_fc[3] else 0)
                )
                d_min_sq = dx_m * dx_m + dy_m * dy_m
                if d_min_sq > reach_sq_pad:
                    continue
                prox_max = 6.0 if d_min_sq <= 16 else (1.0 + 20.0 / sqrt(d_min_sq))
                if seed_fc[4][si] * prox_max < best_thresh:
                    continue
                for grp in seed_fc[5]:
                    dx = sx - grp[1]
                    dy = sy - grp[2]
                    d2 = dx * dx + dy * dy
                    if d2 > reach_sq_pad:
                        continue
                    d = sqrt(d2)
                    if d > reach:
                        continue
                    hp = grp[4]
                    utype = grp[3]
                    dmg = (
                        dmg_lut[utype]
                        if 0 <= utype < _UNIT_TYPE_DIM
                        else _shot_damage_int(stype, utype, snap)
                    )
                    if dmg <= 0:
                        continue
                    shots = 1 if (si_is_siege and dmg > one_shot_thresh) else (hp + dmg - 1) // dmg
                    prox = 1.0 + 20.0 / (d if d > 4.0 else 4.0)
                    score = (grp[5] * prox * grp[6]) / shots
                    if score > best_score or (
                        score == best_score
                        and (
                            hp < best_hp
                            or (
                                hp == best_hp
                                and (d < best_dist or (d == best_dist and grp[0] < best_eid))
                            )
                        )
                    ):
                        best_score = score
                        best_thresh = score * 0.999999999999
                        best_hp = hp
                        best_dist = d
                        best_eid = grp[0]
                        best_grp = grp
                        best_fc = seed_fc

            for cx in cell_range(cx_min, cx_max + 1):
                for cy in cell_range(cy_min, cy_max + 1):
                    cbucket = coarse_get((cx, cy))
                    if cbucket is None:
                        continue
                    for fc in cbucket:
                        if fc is seed1 or fc is seed2:
                            continue
                        dx_m = fc[0] - sx if sx < fc[0] else (sx - fc[2] if sx > fc[2] else 0)
                        dy_m = fc[1] - sy if sy < fc[1] else (sy - fc[3] if sy > fc[3] else 0)
                        d_min_sq = dx_m * dx_m + dy_m * dy_m
                        if d_min_sq > reach_sq_pad:
                            continue
                        prox_max = 6.0 if d_min_sq <= 16 else (1.0 + 20.0 / sqrt(d_min_sq))
                        if fc[4][si] * prox_max < best_thresh:
                            continue
                        for grp in fc[5]:
                            dx = sx - grp[1]
                            dy = sy - grp[2]
                            d2 = dx * dx + dy * dy
                            if d2 > reach_sq_pad:
                                continue
                            d = sqrt(d2)
                            if d > reach:
                                continue
                            hp = grp[4]
                            utype = grp[3]
                            dmg = (
                                dmg_lut[utype]
                                if 0 <= utype < _UNIT_TYPE_DIM
                                else _shot_damage_int(stype, utype, snap)
                            )
                            if dmg <= 0:
                                continue
                            shots = (
                                1
                                if (si_is_siege and dmg > one_shot_thresh)
                                else (hp + dmg - 1) // dmg
                            )
                            prox = 1.0 + 20.0 / (d if d > 4.0 else 4.0)
                            score = (grp[5] * prox * grp[6]) / shots
                            if score > best_score or (
                                score == best_score
                                and (
                                    hp < best_hp
                                    or (
                                        hp == best_hp
                                        and (
                                            d < best_dist or (d == best_dist and grp[0] < best_eid)
                                        )
                                    )
                                )
                            ):
                                best_score = score
                                best_thresh = score * 0.999999999999
                                best_hp = hp
                                best_dist = d
                                best_eid = grp[0]
                                best_grp = grp
                                best_fc = fc

        if best_grp is not None:
            assignments[sid] = best_eid
            utype = best_grp[3]
            dmg = (
                dmg_lut[utype]
                if 0 <= utype < _UNIT_TYPE_DIM
                else _shot_damage_int(stype, utype, snap)
            )
            if allow_overkill:
                assigned_dmg[best_grp[7]] += dmg
                og_ref = best_grp[15]
                if og_ref is not None and not og_ref[5]:
                    og_ref[5] = True
                    dirty_ogs.append(og_ref)
            old_hp = best_grp[4]
            new_hp = 0 if (si_is_siege and dmg > one_shot_thresh) else (old_hp - dmg)
            if new_hp <= 0:
                # O(1) head-pointer pop of lethally covered target inside its group
                next_pos = best_grp[10] + 1
                g_members = best_grp[9]
                fc_groups = best_fc[5]
                if next_pos < len(g_members):
                    best_grp[10] = next_pos
                    nxt = g_members[next_pos]
                    next_hp = nxt[0]
                    best_grp[0] = nxt[1]
                    if allow_overkill:
                        best_grp[7] = nxt[2]
                    if next_hp != old_hp:
                        best_grp[4] = next_hp
                        hp_ratio = next_hp / best_grp[11]
                        if hp_ratio > 1.0:
                            hp_ratio = 1.0
                        new_dps_w = best_grp[12] * (1.0 + 2.5 * (1.0 - hp_ratio))
                        best_grp[5] = new_dps_w
                        best_grp[6] = (
                            best_grp[13] * 2.0
                            if (best_grp[14] and hp_ratio <= 0.5)
                            else best_grp[13]
                        )
                        r_num = new_dps_w * best_grp[6]
                        old_g_bases = best_grp[8]
                        new_g_bases = [0.0] * n_stypes
                        max_bases = best_fc[4]
                        need_recompute = False
                        for ksi in range(n_stypes):
                            klut = dmg_luts[ksi]
                            kdmg = (
                                klut[utype]
                                if 0 <= utype < _UNIT_TYPE_DIM
                                else _shot_damage_int(shooter_type_order[ksi], utype, snap)
                            )
                            if kdmg <= 0:
                                bval = 0.0
                            else:
                                ks_need = (
                                    1
                                    if (is_siege_stype[ksi] and kdmg > one_shot_thresh)
                                    else (next_hp + kdmg - 1) // kdmg
                                )
                                bval = r_num / ks_need
                            new_g_bases[ksi] = bval
                            if bval > max_bases[ksi]:
                                max_bases[ksi] = bval
                            elif old_g_bases[ksi] >= max_bases[ksi] and bval < max_bases[ksi]:
                                need_recompute = True
                        best_grp[8] = new_g_bases
                        if need_recompute:
                            new_max = [0.0] * n_stypes
                            for g in fc_groups:
                                gb = g[8]
                                for ksi in range(n_stypes):
                                    if gb[ksi] > new_max[ksi]:
                                        new_max[ksi] = gb[ksi]
                            best_fc[4] = new_max
                    last_hit_fc = best_fc
                else:
                    # Group exhausted -> O(1) swap-pop from fine sub-cell
                    old_g_bases = best_grp[8]
                    pos = fc_groups.index(best_grp)
                    last = fc_groups.pop()
                    if pos < len(fc_groups):
                        fc_groups[pos] = last
                    if not fc_groups:
                        del fine_grid[best_fc[7]]
                        cb = coarse_grid[best_fc[6]]
                        cpos = cb.index(best_fc)
                        clast = cb.pop()
                        if cpos < len(cb):
                            cb[cpos] = clast
                        if not cb:
                            del coarse_grid[best_fc[6]]
                        if last_hit_fc is best_fc:
                            last_hit_fc = None
                    else:
                        max_bases = best_fc[4]
                        need_recompute = False
                        for ksi in range(n_stypes):
                            if old_g_bases[ksi] >= max_bases[ksi]:
                                need_recompute = True
                                break
                        if need_recompute:
                            new_max = [0.0] * n_stypes
                            for g in fc_groups:
                                gb = g[8]
                                for ksi in range(n_stypes):
                                    if gb[ksi] > new_max[ksi]:
                                        new_max[ksi] = gb[ksi]
                            best_fc[4] = new_max
                        last_hit_fc = best_fc
            else:
                best_grp[4] = new_hp
                hp_ratio = new_hp / best_grp[11]
                if hp_ratio > 1.0:
                    hp_ratio = 1.0
                new_dps_w = best_grp[12] * (1.0 + 2.5 * (1.0 - hp_ratio))
                best_grp[5] = new_dps_w
                if best_grp[14] and hp_ratio <= 0.5:
                    best_grp[6] = best_grp[13] * 2.0
                r_num = new_dps_w * best_grp[6]
                g_bases = best_grp[8]
                max_bases = best_fc[4]
                for ksi in range(n_stypes):
                    klut = dmg_luts[ksi]
                    kdmg = (
                        klut[utype]
                        if 0 <= utype < _UNIT_TYPE_DIM
                        else _shot_damage_int(shooter_type_order[ksi], utype, snap)
                    )
                    if kdmg <= 0:
                        bval = 0.0
                    else:
                        ks_need = (
                            1
                            if (is_siege_stype[ksi] and kdmg > one_shot_thresh)
                            else (new_hp + kdmg - 1) // kdmg
                        )
                        bval = r_num / ks_need
                    g_bases[ksi] = bval
                    if bval > max_bases[ksi]:
                        max_bases[ksi] = bval
                last_hit_fc = best_fc
            continue

        if allow_overkill and all_overkill_sources is not None:
            # Lazily build per-group overkill min-heaps keyed by `(ratio, init_hp, eid)` so dense
            # stacked overkill also runs in O(S * G + S * log E) with 100% exact parity.
            if ok_grid is None:
                ok_grid = {}
                for o_ckey, o_grp in all_overkill_sources:
                    o_mhp = o_grp[11]
                    o_dps = o_grp[12]
                    o_km = o_grp[13]
                    o_lord = o_grp[14]
                    o_heap = []
                    max_init_hp = 0
                    for init_hp, m_eid, m_eidx in o_grp[9]:
                        if init_hp > max_init_hp:
                            max_init_hp = init_hp
                        hr = init_hp / o_mhp
                        if hr > 1.0:
                            hr = 1.0
                        dw = o_dps * (1.0 + 2.5 * (1.0 - hr))
                        kl = o_km * 2.0 if (o_lord and hr <= 0.5) else o_km
                        o_heap.append(
                            (assigned_dmg[m_eidx] / init_hp, init_hp, m_eid, m_eidx, dw, kl)
                        )
                    heapq.heapify(o_heap)
                    fast_dom = o_dps > 0.0 and o_mhp <= 1_000_000_000 and max_init_hp <= o_mhp
                    # og layout: [0] ex, [1] ey, [2] utype, [3] fast_dom, [4] heap, [5] dirty
                    og = [o_grp[1], o_grp[2], o_grp[3], fast_dom, o_heap, False]
                    o_grp[15] = og
                    ob = ok_grid.get(o_ckey)
                    if ob is None:
                        ok_grid[o_ckey] = [og]
                    else:
                        ob.append(og)
                ok_get = ok_grid.get
            elif dirty_ogs:
                for d_og in dirty_ogs:
                    d_heap = d_og[4]
                    for idx_h, item in enumerate(d_heap):
                        d_heap[idx_h] = (
                            assigned_dmg[item[3]] / item[1],
                            item[1],
                            item[2],
                            item[3],
                            item[4],
                            item[5],
                        )
                    heapq.heapify(d_heap)
                    d_og[5] = False
                dirty_ogs.clear()

            # Spread backup shots onto the least-overkilled valid in-range threat.
            best_ok_ratio = math.inf
            best_ok_score = -1.0
            best_ok_dist = math.inf
            best_ok_eid = 0
            best_ok_utype = 0
            best_ok_og = None
            best_ok_item = None
            best_ok_pos = 0
            for cx in cell_range(cx_min, cx_max + 1):
                for cy in cell_range(cy_min, cy_max + 1):
                    og_bucket = ok_get((cx, cy))
                    if og_bucket is None:
                        continue
                    for og in og_bucket:
                        og_heap = og[4]
                        top = og_heap[0]
                        if top[0] > best_ok_ratio:
                            continue
                        dx = sx - og[0]
                        dy = sy - og[1]
                        d2 = dx * dx + dy * dy
                        if d2 > reach_sq_pad:
                            continue
                        d = sqrt(d2)
                        if d > reach:
                            continue
                        a_utype = og[2]
                        dmg = (
                            dmg_lut[a_utype]
                            if 0 <= a_utype < _UNIT_TYPE_DIM
                            else _shot_damage_int(stype, a_utype, snap)
                        )
                        if dmg <= 0:
                            continue
                        prox = 1.0 + 20.0 / (d if d > 4.0 else 4.0)
                        if og[3]:
                            ratio = top[0]
                            shots = (
                                1
                                if (si_is_siege and dmg > one_shot_thresh)
                                else (top[1] + dmg - 1) // dmg
                            )
                            score = (top[4] * prox * top[5]) / shots
                            a_eid = top[2]
                            if ratio < best_ok_ratio or (
                                score > best_ok_score
                                or (
                                    score == best_ok_score
                                    and (
                                        d < best_ok_dist
                                        or (d == best_ok_dist and a_eid < best_ok_eid)
                                    )
                                )
                            ):
                                best_ok_ratio = ratio
                                best_ok_score = score
                                best_ok_dist = d
                                best_ok_eid = a_eid
                                best_ok_utype = a_utype
                                best_ok_og = og
                                best_ok_item = top
                                best_ok_pos = 0
                        else:
                            top_ratio = top[0]
                            for pos_h, item in enumerate(og_heap):
                                if item[0] != top_ratio:
                                    continue
                                ratio = item[0]
                                shots = (
                                    1
                                    if (si_is_siege and dmg > one_shot_thresh)
                                    else (item[1] + dmg - 1) // dmg
                                )
                                score = (item[4] * prox * item[5]) / shots
                                a_eid = item[2]
                                if ratio < best_ok_ratio or (
                                    score > best_ok_score
                                    or (
                                        score == best_ok_score
                                        and (
                                            d < best_ok_dist
                                            or (d == best_ok_dist and a_eid < best_ok_eid)
                                        )
                                    )
                                ):
                                    best_ok_ratio = ratio
                                    best_ok_score = score
                                    best_ok_dist = d
                                    best_ok_eid = a_eid
                                    best_ok_utype = a_utype
                                    best_ok_og = og
                                    best_ok_item = item
                                    best_ok_pos = pos_h

            if best_ok_og is not None and best_ok_item is not None:
                assignments[sid] = best_ok_eid
                dmg = (
                    dmg_lut[best_ok_utype]
                    if 0 <= best_ok_utype < _UNIT_TYPE_DIM
                    else _shot_damage_int(stype, best_ok_utype, snap)
                )
                a_idx = best_ok_item[3]
                assigned_dmg[a_idx] += dmg
                new_item = (
                    assigned_dmg[a_idx] / best_ok_item[1],
                    best_ok_item[1],
                    best_ok_item[2],
                    a_idx,
                    best_ok_item[4],
                    best_ok_item[5],
                )
                og_heap = best_ok_og[4]
                if best_ok_pos == 0:
                    heapq.heapreplace(og_heap, new_item)
                else:
                    og_heap[best_ok_pos] = new_item
                    heapq.heapify(og_heap)

    return assignments


focus_fire_ranged = assign_focus_fire


# ---------------------------------------------------------------------------
# 2. Horse-Archer Kiting Vector & Range Maintenance
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class KiteOrder:
    """Per-unit Horse Archer kiting command (`UT_A_HARCHER = 74`)."""

    unit_id: int
    action: str  # "kite_back", "circle_strafe", "advance_to_range", "hold_fire"
    destination: tuple[int, int]
    target_id: int | None
    nearest_threat_dist: float


def horse_archer_kite_step(
    unit_id: int,
    unit_pos: tuple[int, int],
    enemies: list[dict],
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    min_safe_range: float = 16.0,
    optimal_range: float = 34.0,
    max_fire_range: float | None = None,
    step_tiles: int = 8,
    strafe_sign: int = 1,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
) -> KiteOrder:
    """Compute a kiting movement vector & target for a Horse Archer (`UT_A_HARCHER = 74`).

    - Too close (`nearest_dist < min_safe_range`): retreat along inverse-distance-weighted
      repulsion vector away from melee/close pursuers (with tangential bias if blocked or at border).
    - Inside optimal band (`min_safe_range <= nearest_dist <= max_fire_range`): circle-strafe
      perpendicularly around the focus target so horse archers keep moving while firing and dodge
      return bolts.
    - Too far (`nearest_dist > max_fire_range`): advance cleanly toward optimal range.
    """
    if not enemies:
        return KiteOrder(unit_id, "hold_fire", tuple(unit_pos), None, math.inf)

    snap = resolve_combat_snapshot(unit_ranges=unit_ranges, rules=rules, fight=fight)
    resolved = _resolve_unit_ranges(unit_ranges, rules=rules, fight=fight)
    if max_fire_range is None:
        if resolved is not None and facts.HORSE_ARCHER in resolved:
            eff_max_fire = max(min_safe_range + 2.0, resolved[facts.HORSE_ARCHER] - 4.0)
            eff_optimal = min(optimal_range, max(min_safe_range + 2.0, eff_max_fire - 6.0))
        else:
            eff_max_fire = 50.0
            eff_optimal = optimal_range
    else:
        eff_max_fire = float(max_fire_range)
        eff_optimal = optimal_range

    obst = frozenset(blocked)
    target = select_focus_fire_target(
        unit_pos, facts.HORSE_ARCHER, enemies, max_range=400.0, snapshot=snap
    )
    target_id = target.unit_id if target is not None else int(enemies[0]["nr"])

    # Determine nearest immediate threat (melee / fast close-range killers weigh heavily)
    nearest_d = math.inf
    nearest_pos = (int(enemies[0]["x"]), int(enemies[0]["y"]))
    repulse_x, repulse_y = 0.0, 0.0

    for enemy in enemies:
        epos = (int(enemy["x"]), int(enemy["y"]))
        d = _dist(unit_pos, epos)
        if d < nearest_d:
            nearest_d = d
            nearest_pos = epos
        # Repulse from any enemy inside safe buffer (higher weight for melee/fire throwers/xbow)
        utype = int(enemy["type"])
        danger_radius = max(
            min_safe_range,
            24.0
            if utype in (facts.CROSSBOWMAN, facts.SLINGER, facts.FIRE_THROWER)
            else min_safe_range,
        )
        if d < danger_radius:
            weight = 1.0 / max(1.0, d * d)
            if utype in facts.MELEE_UNITS or utype == facts.FIRE_THROWER:
                weight *= 2.0
            dx = unit_pos[0] - epos[0]
            dy = unit_pos[1] - epos[1]
            norm = max(1e-6, math.hypot(dx, dy))
            repulse_x += (dx / norm) * weight
            repulse_y += (dy / norm) * weight

    def _pick_valid_tile(vx: float, vy: float) -> tuple[int, int]:
        norm = math.hypot(vx, vy)
        if norm < 1e-6:
            vx, vy, norm = 1.0, 0.0, 1.0
        ux, uy = vx / norm, vy / norm
        # Try desired vector, then slight angular deflections (+/-30, +/-60, +/-90, +/-120 deg)
        for angle_deg in (
            0,
            30 * strafe_sign,
            -30 * strafe_sign,
            60 * strafe_sign,
            -60 * strafe_sign,
            90 * strafe_sign,
            -90 * strafe_sign,
            135 * strafe_sign,
            -135 * strafe_sign,
        ):
            rad = math.radians(angle_deg)
            rx = ux * math.cos(rad) - uy * math.sin(rad)
            ry = ux * math.sin(rad) + uy * math.cos(rad)
            for scale in (step_tiles, max(2, step_tiles // 2), 1):
                cand = (round(unit_pos[0] + rx * scale), round(unit_pos[1] + ry * scale))
                if cand != unit_pos and _on_map(cand) and cand not in obst:
                    return cand
        return tuple(unit_pos)

    if nearest_d < min_safe_range:
        # Kite directly away from combined threat repulsion vector
        dest = _pick_valid_tile(repulse_x, repulse_y)
        return KiteOrder(unit_id, "kite_back", dest, target_id, nearest_d)

    if nearest_d > eff_max_fire:
        # Advance smoothly into firing range (stopping near optimal_range)
        advance_dist = min(step_tiles, max(1, round(nearest_d - eff_optimal)))
        dx = nearest_pos[0] - unit_pos[0]
        dy = nearest_pos[1] - unit_pos[1]
        norm = max(1e-6, math.hypot(dx, dy))
        cand = (
            round(unit_pos[0] + (dx / norm) * advance_dist),
            round(unit_pos[1] + (dy / norm) * advance_dist),
        )
        dest = cand if _on_map(cand) and cand not in obst else _pick_valid_tile(dx, dy)
        return KiteOrder(unit_id, "advance_to_range", dest, target_id, nearest_d)

    # Optimal range band: circle-strafe perpendicular to nearest threat to stay mobile & firing
    dx = nearest_pos[0] - unit_pos[0]
    dy = nearest_pos[1] - unit_pos[1]
    tang_x = -dy * strafe_sign
    tang_y = dx * strafe_sign
    # Slight radial correction toward `eff_optimal`
    radial_err = (nearest_d - eff_optimal) / max(1.0, eff_optimal)
    dest = _pick_valid_tile(tang_x + dx * radial_err * 0.35, tang_y + dy * radial_err * 0.35)
    return KiteOrder(unit_id, "circle_strafe", dest, target_id, nearest_d)


def plan_horse_archer_kiting(
    horse_archers: list[dict],
    enemies: list[dict],
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    min_safe_range: float = 16.0,
    optimal_range: float = 34.0,
    max_fire_range: float | None = None,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
) -> list[KiteOrder]:
    """Plan kiting vectors for a group of Horse Archers, alternating strafe sides."""
    resolved = _resolve_unit_ranges(unit_ranges, rules=rules, fight=fight)
    orders: list[KiteOrder] = []
    for idx, unit in enumerate(sorted(horse_archers, key=lambda u: int(u["nr"]))):
        sign = 1 if idx % 2 == 0 else -1
        orders.append(
            horse_archer_kite_step(
                unit_id=int(unit["nr"]),
                unit_pos=(int(unit["x"]), int(unit["y"])),
                enemies=enemies,
                blocked=blocked,
                min_safe_range=min_safe_range,
                optimal_range=optimal_range,
                max_fire_range=max_fire_range,
                strafe_sign=sign,
                unit_ranges=resolved,
                rules=rules,
                fight=fight,
            )
        )
    return orders


# ---------------------------------------------------------------------------
# 3. Anti-Crossbow & Tower-Ballista Zig-Zag Weave Planner
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class WeavePlan:
    """Zig-zag weave waypoint sequence defeating OpenSHC linear lead-aiming.

    Matches `TribesState::addRallyPoint` (`addRallyPoint.cpp:8`, `Tribe.hpp:76` 10-slot array):
    - When `occupied_rally_slots == 0`, `initial_move` is slot 0 (`GCT_UNITS_MOVE`) and
      `rally_extensions` occupy slots `1..len(waypoints)-1` (`rally_start_step = 1`).
    - When appending to a tribe with `occupied_rally_slots > 0`, `initial_move` is None and
      `rally_extensions` occupy slots `occupied_rally_slots..9` (`rally_start_step = occupied_rally_slots`).
    """

    start: tuple[int, int]
    goal: tuple[int, int]
    waypoints: tuple[tuple[int, int], ...]
    active_threats: tuple[int, ...]
    leg_tiles: int = DEFAULT_BOLT_WEAVE_LEG
    rally_command_code: int = facts.GCT_UNIT_EXTEND_RALLY_POINT
    initial_move: tuple[int, int] | None = None
    rally_extensions: tuple[tuple[int, int], ...] = ()
    rally_start_step: int = 1


def _in_threat_arc(
    tile: tuple[int, int],
    threats: list[dict],
    resolved_ranges: dict[int, float] | None = None,
) -> list[dict]:
    active = []
    for t in threats:
        tpos = (int(t["x"]), int(t["y"]))
        utype = int(t.get("type", facts.CROSSBOWMAN))
        default_reach = (
            resolved_ranges[utype]
            if (resolved_ranges is not None and utype in resolved_ranges)
            else ANTI_PROJECTILE_RANGES.get(utype, 54.0)
        )
        reach = float(t.get("range", default_reach))
        if _dist(tile, tpos) <= reach:
            active.append(t)
    return active


def _segment_entry_progress(
    a: tuple[int, int],
    b: tuple[int, int],
    threats: list[dict],
    resolved_ranges: dict[int, float] | None = None,
) -> tuple[float | None, list[dict]]:
    """Return `(earliest_entry_dist, intersecting_threats)` where straight segment `a -> b` enters
    any threat's firing arc, or `(None, [])` if the straight line stays completely clear of all arcs.
    """
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    seg_len = math.hypot(dx, dy)
    if seg_len < 1e-6:
        in_arc = _in_threat_arc(a, threats, resolved_ranges)
        return (0.0 if in_arc else None), in_arc
    ux, uy = dx / seg_len, dy / seg_len
    earliest: float | None = None
    crossing: list[dict] = []
    for t in threats:
        tx, ty = float(t["x"]), float(t["y"])
        utype = int(t.get("type", facts.CROSSBOWMAN))
        default_reach = (
            resolved_ranges[utype]
            if (resolved_ranges is not None and utype in resolved_ranges)
            else ANTI_PROJECTILE_RANGES.get(utype, 54.0)
        )
        reach = float(t.get("range", default_reach))
        # Solve |(a + s*u) - t|^2 <= reach^2 for s in [0, seg_len]
        fx, fy = a[0] - tx, a[1] - ty
        proj = -(fx * ux + fy * uy)
        perp_sq = (fx * fx + fy * fy) - proj * proj
        r_sq = reach * reach
        if perp_sq > r_sq:
            continue
        half_chord = math.sqrt(max(0.0, r_sq - perp_sq))
        s_enter = proj - half_chord
        s_exit = proj + half_chord
        if s_exit < 0.0 or s_enter > seg_len:
            continue
        crossing.append(t)
        clamped_enter = max(0.0, s_enter)
        if earliest is None or clamped_enter < earliest:
            earliest = clamped_enter
    return earliest, crossing


def _tile_wall_safe(
    tile: tuple[int, int],
    blocked: frozenset[tuple[int, int]],
    wall_tiles: frozenset[tuple[int, int]],
) -> bool:
    if not _on_map(tile) or tile in blocked or tile in wall_tiles:
        return False
    if wall_tiles:
        x, y = tile
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (x + dx, y + dy) in wall_tiles:
                    return False
    return True


def plan_anti_projectile_weave(
    start: tuple[int, int],
    goal: tuple[int, int],
    threats: list[dict],
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    wall_tiles: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    leg_tiles: int = DEFAULT_BOLT_WEAVE_LEG,
    max_waypoints: int = facts.MAX_RALLY_POINTS,
    side: int = 1,
    occupied_rally_slots: int = 0,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
) -> WeavePlan:
    """Build alternating zig-zag waypoints to dodge Crossbowmen & Tower Ballistas.

    Grounded in `prepareProjectileTarget.cpp:27-65`, `addRallyPoint.cpp:8`, and `weave.py`:
    - Rejects blocked, off-map, or wall-adjacent final destinations (`goal`).
    - Detects straight-line segments that enter a firing arc (even when `start` is outside range),
      approaching up to the safe arc boundary before initiating zig-zag weaving.
    - While inside/entering any firing arc, oscillates laterally by `leg_tiles` (default 2) so
      consecutive headings turn by ~90 deg, defeating linear lead-prediction.
    - Accounts for `occupied_rally_slots` (0..10) and initial move slot 0 so total rally count
      never exceeds `MAX_RALLY_POINTS (10)` in `Tribe.hpp:76` (`step = 0..9`).
    """
    obst = frozenset(blocked)
    walls = frozenset(wall_tiles)
    resolved = _resolve_unit_ranges(unit_ranges, rules=rules, fight=fight)
    occupied = max(0, min(facts.MAX_RALLY_POINTS, int(occupied_rally_slots)))
    remaining_slots = max(0, facts.MAX_RALLY_POINTS - occupied)
    cap = min(max(0, int(max_waypoints)), remaining_slots)
    leg = max(1, int(leg_tiles))
    cur = tuple(start)
    target = tuple(goal)

    def _finish(wps: list[tuple[int, int]], seen: set[int]) -> WeavePlan:
        tup = tuple(wps)
        if occupied == 0:
            init_mv = tup[0] if tup else None
            exts = tup[1:] if len(tup) > 1 else ()
            r_start = 1
        else:
            init_mv = None
            exts = tup
            r_start = occupied
        return WeavePlan(
            start=tuple(start),
            goal=target,
            waypoints=tup,
            active_threats=tuple(sorted(seen)),
            leg_tiles=leg,
            rally_command_code=facts.GCT_UNIT_EXTEND_RALLY_POINT,
            initial_move=init_mv,
            rally_extensions=exts,
            rally_start_step=r_start,
        )

    if cap <= 0 or not _tile_wall_safe(target, obst, walls):
        return _finish([], set())

    axis_dx = target[0] - cur[0]
    axis_dy = target[1] - cur[1]
    axis_len = math.hypot(axis_dx, axis_dy)
    if axis_len < 1e-6:
        return _finish([], set())

    waypoints: list[tuple[int, int]] = []
    seen_threats: set[int] = set()
    flip = 1 if side >= 0 else -1
    ax, ay = axis_dx / axis_len, axis_dy / axis_len
    px, py = -ay, ax
    progress = 0.0

    while len(waypoints) < cap and _chessboard(cur, target) > 0:
        active = _in_threat_arc(cur, threats, resolved)
        remaining = axis_len - progress

        if not active:
            entry_dist, crossing = _segment_entry_progress(cur, target, threats, resolved)
            if not crossing:
                if target != cur and _tile_wall_safe(target, obst, walls):
                    waypoints.append(target)
                break
            # Straight route enters a firing arc: advance up to the safe boundary right before the
            # arc if we're still more than `leg` tiles outside, then begin weaving across the arc!
            for t in crossing:
                seen_threats.add(int(t.get("type", facts.CROSSBOWMAN)))
            if entry_dist is not None and entry_dist > leg:
                safe_advance = max(1.0, entry_dist - 1.0)
                approach_prog = min(axis_len, progress + safe_advance)
                approach = (
                    round(start[0] + ax * approach_prog),
                    round(start[1] + ay * approach_prog),
                )
                if (
                    approach != cur
                    and _tile_wall_safe(approach, obst, walls)
                    and not _in_threat_arc(approach, threats, resolved)
                ):
                    waypoints.append(approach)
                    cur = approach
                    progress = approach_prog
                    continue
            # Within `leg` of entering the arc: treat next step as entering threat fire & weave!
            active = crossing

        if remaining <= leg:
            if target != cur and _tile_wall_safe(target, obst, walls):
                waypoints.append(target)
            break

        for t in active:
            seen_threats.add(int(t.get("type", facts.CROSSBOWMAN)))

        next_progress = min(axis_len, progress + leg)
        base_x = start[0] + ax * next_progress
        base_y = start[1] + ay * next_progress

        cand = (round(base_x + px * leg * flip), round(base_y + py * leg * flip))
        if not _tile_wall_safe(cand, obst, walls):
            alt = (round(base_x - px * leg * flip), round(base_y - py * leg * flip))
            straight = (round(base_x), round(base_y))
            if _tile_wall_safe(alt, obst, walls):
                cand = alt
            elif _tile_wall_safe(straight, obst, walls):
                cand = straight
            else:
                break

        if cand == cur:
            break
        waypoints.append(cand)
        cur = cand
        progress = next_progress
        flip = -flip

    return _finish(waypoints, seen_threats)


plan_kiting_weave = plan_anti_projectile_weave


if __name__ in sys.modules:
    sys.modules.setdefault("samurai_tactics", sys.modules[__name__])
