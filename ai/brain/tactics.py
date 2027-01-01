"""Tactical Micro Planners: Focus-Fire, Horse-Archer Kiting & Anti-Projectile Zig-Zag Weaving.

Grounded in OpenSHC (SHC 1.41 C++):
- Focus-fire target selection: maximizes DPS removed per point of remaining enemy HP
  (`facts.HEALTH`, `facts.MELEE`, `facts.ARROW`, `facts.ENGINES`) and avoids volley overkill.
- Horse-archer kiting (`UT_A_HARCHER = 74`, range 54): maintains safe standoff outside melee
  initiation (`<= 2` tiles) and shorter-range counters while staying inside firing range.
- Anti-Crossbow & Tower-Ballista zig-zag weave (`prepareProjectileTarget.cpp:27-65`,
  `ai/brain/weave.py` `LEG = 2`, native `GCT_UNIT_EXTEND_RALLY_POINT = 71`, `Tribe.hpp:76`
  max 10 rally points): forces >= 90° alternating turns across enemy bolt trajectories to break
  the engine's linear lead-prediction `(leadDistance * 133 / 100) / speed`.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import math
import os
import sys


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


_LOADER = _load_loader()
facts = _LOADER.load_facts()
fortress = _LOADER.beside(__file__, "fortress")
weave = _LOADER.beside(__file__, "weave")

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


def _dist(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _resolve_unit_ranges(
    unit_ranges: dict[int, float] | None = None,
    *,
    rules=None,
    fight: dict | None = None,
) -> dict[int, float] | None:
    """Resolve live weapon range overrides with merged precedence:
    `unit_ranges` > `fight["reach"]` > `rules.unit_range` (preserves siege/ballista ranges)."""
    merged: dict[int, float] = {}
    sources: list[dict] = []
    if rules is not None:
        r_map = getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None)
        if r_map:
            sources.append(r_map)
    if isinstance(fight, dict) and isinstance(fight.get("reach"), dict):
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
    resolved_ranges: dict[int, float] | None = None,
    fallback: float = 12.0,
) -> float:
    if max_range is not None:
        return float(max_range)
    if resolved_ranges is not None and unit_type in resolved_ranges:
        return resolved_ranges[unit_type]
    if unit_type in facts.RANGE:
        return float(facts.RANGE[unit_type])
    if unit_type in facts.ENGINES:
        return float(facts.ENGINES[unit_type]["reach"])
    return fallback


def _unit_threat_dps(unit_type: int) -> float:
    """Estimate combat danger rate of an enemy unit type from OpenSHC tables."""
    melee_row = facts.MELEE.get(unit_type, {})
    melee_dps = max(melee_row.values(), default=10.0) if melee_row else 10.0
    if unit_type in facts.RANGE:
        ranged_factor = 1.6 if unit_type in (facts.CROSSBOWMAN, facts.FIRE_THROWER) else 1.25
        base = max(float(melee_dps), 55.0 * ranged_factor)
    elif unit_type in facts.ENGINES:
        base = 120.0
    else:
        base = float(melee_dps)
    return base * HIGH_PRIORITY_THREATS.get(unit_type, 1.0)


def _shot_damage_estimate(shooter_type: int, target_type: int) -> float:
    """Estimate single-shot damage from `shooter_type` onto `target_type`."""
    if shooter_type == facts.BALLISTA:
        return float(facts.BALLISTA_DAMAGE.get(target_type, facts.BALLISTA_DEFAULT_DAMAGE))
    if shooter_type == facts.FIRE_BALLISTA:
        return float(
            (facts.BALLISTA_DAMAGE.get(target_type, facts.BALLISTA_DEFAULT_DAMAGE) * 2) // 3
        )
    base_arrow = float(facts.ARROW.get(target_type, 1500))
    if shooter_type == facts.CROSSBOWMAN:
        # Crossbow bolts pierce heavy armor dramatically better than arrows
        return max(base_arrow * 1.5, 4000.0 if target_type != facts.LORD else 250.0)
    if shooter_type == facts.FIRE_THROWER:
        return 6000.0
    return max(50.0, base_arrow)


# ---------------------------------------------------------------------------
# 1. Focus-Fire Target Selection & Overkill-Aware Assignment
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class FocusTarget:
    """Scored focus-fire candidate."""

    unit_id: int
    unit_type: int
    score: float
    remaining_hp: int
    max_hp: int
    shots_to_kill: int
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
) -> FocusTarget | None:
    """Score a single enemy target for focus-fire (finish wounded + eliminate high-DPS threats)."""
    resolved = _resolve_unit_ranges(unit_ranges, rules=rules, fight=fight)
    reach = _unit_reach(shooter_type, max_range=max_range, resolved_ranges=resolved)
    pos = (int(enemy["x"]), int(enemy["y"]))
    d = _dist(shooter_tile, pos)
    if d > reach:
        return None
    utype = int(enemy["type"])
    max_hp = int(enemy.get("max_hp", facts.HEALTH.get(utype, 10000)))
    hp = int(enemy.get("hp", max_hp))
    if hp <= 0:
        return None

    shot_dmg = _shot_damage_estimate(shooter_type, utype)
    shots = max(1, math.ceil(hp / max(1.0, shot_dmg)))
    dps = _unit_threat_dps(utype)

    # Strong finish-wounded bonus: removing an almost-dead enemy eliminates 100% of its DPS!
    hp_ratio = min(1.0, hp / max(1, max_hp))
    wound_mult = 1.0 + 2.5 * (1.0 - hp_ratio)
    proximity_mult = 1.0 + (20.0 / max(4.0, d))
    keep_mult = 1.0 if own_keep is None else (1.0 + 25.0 / max(5.0, _dist(pos, own_keep)))

    # Vulnerable enemy lord bonus if already below 50% HP
    lord_bonus = 2.0 if (utype == facts.LORD and hp_ratio <= 0.5) else 1.0

    score = (dps * wound_mult * proximity_mult * keep_mult * lord_bonus) / float(shots)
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
) -> FocusTarget | None:
    """Select the single best focus-fire target for a unit."""
    resolved = _resolve_unit_ranges(unit_ranges, rules=rules, fight=fight)
    scored = [
        item
        for enemy in enemies
        if (
            item := score_focus_fire_target(
                shooter_tile,
                shooter_type,
                enemy,
                own_keep,
                max_range,
                unit_ranges=resolved,
            )
        )
        is not None
    ]
    if not scored:
        return None
    scored.sort(key=lambda item: (-item.score, item.remaining_hp, item.distance, item.unit_id))
    return scored[0]


def assign_focus_fire(
    shooters: list[dict],
    enemies: list[dict],
    own_keep: tuple[int, int] | None = None,
    allow_overkill: bool = False,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
) -> dict[int, int]:
    """Assign each shooter to an enemy target with strict overkill prevention.

    Allocates shooters to the highest-priority target until its remaining HP is covered by
    one lethal volley, then spills excess shooters onto the next-highest uncovered target in range.
    When `allow_overkill=False` (default), excess shooters are NOT reallocated onto targets that
    are already lethally covered (preventing wasted volleys onto dead targets). When
    `allow_overkill=True`, excess shooters spill onto the least-overkilled in-range threat.
    """
    if not shooters or not enemies:
        return {}
    resolved = _resolve_unit_ranges(unit_ranges, rules=rules, fight=fight)
    initial_hp = {
        int(e["nr"]): int(e.get("hp", facts.HEALTH.get(int(e["type"]), 10000)))
        for e in enemies
        if int(e.get("hp", facts.HEALTH.get(int(e["type"]), 10000))) > 0
    }
    remaining_hp = dict(initial_hp)
    assigned_dmg = dict.fromkeys(initial_hp, 0)
    by_id = {int(e["nr"]): e for e in enemies if int(e["nr"]) in remaining_hp}
    assignments: dict[int, int] = {}

    for shooter in sorted(shooters, key=lambda s: int(s["nr"])):
        sid = int(shooter["nr"])
        stype = int(shooter["type"])
        spos = (int(shooter["x"]), int(shooter["y"]))
        live_candidates = [dict(by_id[eid], hp=hp) for eid, hp in remaining_hp.items() if hp > 0]
        best = select_focus_fire_target(
            spos, stype, live_candidates, own_keep=own_keep, unit_ranges=resolved
        )
        if best is None and allow_overkill:
            # Spread backup shots onto the least-overkilled valid in-range threat rather than
            # piling onto a low-HP target that already received lethal damage.
            in_range = [
                item
                for enemy in by_id.values()
                if (
                    item := score_focus_fire_target(
                        spos, stype, enemy, own_keep=own_keep, unit_ranges=resolved
                    )
                )
                is not None
            ]
            if in_range:
                in_range.sort(
                    key=lambda item: (
                        assigned_dmg[item.unit_id] / max(1, initial_hp[item.unit_id]),
                        -item.score,
                        item.distance,
                        item.unit_id,
                    )
                )
                best = in_range[0]
        if best is None:
            continue
        assignments[sid] = best.unit_id
        if best.unit_id in remaining_hp:
            dmg = int(_shot_damage_estimate(stype, best.unit_type))
            assigned_dmg[best.unit_id] += dmg
            remaining_hp[best.unit_id] = max(0, remaining_hp[best.unit_id] - dmg)

    return assignments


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
    target = select_focus_fire_target(unit_pos, facts.HORSE_ARCHER, enemies, max_range=400.0)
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
                if cand != unit_pos and fortress.on_map(cand) and cand not in obst:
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
        dest = cand if fortress.on_map(cand) and cand not in obst else _pick_valid_tile(dx, dy)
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
    if not fortress.on_map(tile) or tile in blocked or tile in wall_tiles:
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
      consecutive headings turn by ~90°, defeating linear lead-prediction.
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

    while len(waypoints) < cap and fortress.chessboard(cur, target) > 0:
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
