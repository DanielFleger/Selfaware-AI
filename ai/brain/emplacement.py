"""Pure siege emplacement scoring helper: what enemy targets an engine reaches and how many
visible shooters reach it.

  stands(places, targets, shooters, reach, home=None)
      Pareto-optimal candidate tiles, fewest visible shooters first; every next stand reaches
      strictly more target value than all stands before it. Deterministic tie-breaking on
      engineer walk distance to `home` and then tile coordinates `(x, y)`.
  in_reach(place, targets, reach)
      Targets an engine at `place` reaches, highest value first, then nearest, then `(x, y)`.
  spread(circles, low, high, *, max_area=MAX_SPREAD_AREA)
      Bounded 2D row-prefix circle accumulator over `[low[0]..high[0]] x [low[1]..high[1]]`.

Pure scoring helper only — ZERO game I/O, ZERO command dispatch, ZERO competing siege authority.
Distances match OpenSHC Euclidean tile checks (`UpdateTrebuchet` 0x00569410,
`acquireShootTarget` 0x0054B0D0): `(dx)^2 + (dy)^2 <= reach^2`.
"""

import dataclasses
import math
from collections import namedtuple
from collections.abc import Collection, Mapping, Sequence
from itertools import accumulate

Stand = namedtuple("Stand", "place value shooters")
Stand.__doc__ = (
    "A candidate place for an engine: tile `(x, y)`, summed target value in live effective reach, "
    "and count of visible enemy shooters whose reach covers `place`."
)

# Default OpenSHC 1.41 HD unit ranges used only when live `rules` / `fight` omit an engine.
_DEFAULT_ENGINE_REACH: dict[int, float] = {
    39: 75.0,  # UT_S_CATAPULT
    40: 85.0,  # UT_S_TREBUCHET
    59: 4.0,  # UT_S_BATTERINGRAM
    61: 85.0,  # UT_S_BALLISTA
    62: 85.0,  # UT_S_MANGONEL
    77: 75.0,  # UT_S_FIREBALLISTA
}
_DEFAULT_FORT_WEIGHTS: dict[int, float] = {
    45: 8.0,  # large gatehouse
    46: 6.0,  # small gatehouse
    47: 6.0,  # wood gatehouse
    48: 6.0,  # wood gatehouse
    74: 6.0,  # lookout tower
    75: 8.0,  # perimeter tower
    76: 10.0,  # defense tower
    77: 12.0,  # square tower
    78: 14.0,  # round tower
    86: 8.0,  # mangonel
    87: 10.0,  # ballista
}
_HIDDEN_TRAP_TYPES = frozenset({67, 68})


@dataclasses.dataclass(frozen=True)
class EmplacementChoice:
    """Target-aware siege emplacement selection for a specific enemy slot & engine type."""

    place: tuple[int, int]
    target_slot: int | None
    engine_type: int
    engine_reach: float
    raw_reach: float
    target_value: float
    shooters: int
    in_range_targets: tuple[tuple[int, int, float], ...]
    used_fallback: bool = False


# Full SHC 1.41 map is 400x400 = 160,000 tiles; cap grid allocation to prevent unbounded OOM.
MAX_SPREAD_AREA = 200_000


def _circle_half_width(reach: int | float, dy: int) -> int:
    """Largest non-negative integer `dx` such that `dx*dx + dy*dy <= reach*reach`."""
    rem = reach * reach - dy * dy
    if rem < 0:
        return -1
    if isinstance(reach, int) and not isinstance(reach, bool):
        return math.isqrt(rem)
    half = int(math.floor(math.sqrt(rem)))
    r_sq = reach * reach
    while (half + 1) * (half + 1) + dy * dy <= r_sq:
        half += 1
    while half >= 0 and half * half + dy * dy > r_sq:
        half -= 1
    return half


def _is_finite_num(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def covers(x: int, y: int, reach: int | float, at: tuple[int, int]) -> bool:
    """True iff `(at[0] - x)^2 + (at[1] - y)^2 <= reach^2` for finite non-negative `reach`."""
    if not (_is_finite_num(reach) and _is_finite_num(x) and _is_finite_num(y)):
        return False
    if not (_is_finite_num(at[0]) and _is_finite_num(at[1])) or reach < 0:
        return False
    dx = at[0] - x
    dy = at[1] - y
    return dx * dx + dy * dy <= reach * reach


def in_reach(
    place: tuple[int, int],
    targets,
    reach: int | float,
) -> list:
    """Targets an engine at `place` reaches under live effective `reach`, highest value first,
    then nearest to `place`, then lexicographically smallest `(x, y)` for determinism."""
    if not (_is_finite_num(reach) and _is_finite_num(place[0]) and _is_finite_num(place[1])):
        return []
    if reach < 0:
        return []
    px, py = place
    found = [
        one for one in targets if _is_finite_num(one[2]) and covers(one[0], one[1], reach, place)
    ]
    return sorted(
        found,
        key=lambda one: (
            -one[2],
            (one[0] - px) * (one[0] - px) + (one[1] - py) * (one[1] - py),
            one[0],
            one[1],
        ),
    )


def spread(
    circles,
    low: tuple[int, int],
    high: tuple[int, int],
    *,
    max_area: int = MAX_SPREAD_AREA,
) -> list[list]:
    """Sum weights of circles `(x, y, reach, weight)` covering every tile in `[low..high]`.

    Raises `ValueError` if bounds/circle parameters are non-finite or the rectangle area exceeds
    `max_area`. Returns `[]` when the rectangle is empty (`low[0] > high[0]` or `low[1] > high[1]`).
    """
    if not (
        _is_finite_num(low[0])
        and _is_finite_num(low[1])
        and _is_finite_num(high[0])
        and _is_finite_num(high[1])
    ):
        raise ValueError("spread() bounds must be finite numbers")
    low_x, low_y = int(low[0]), int(low[1])
    high_x, high_y = int(high[0]), int(high[1])
    if low_x > high_x or low_y > high_y:
        return []
    wide = high_x - low_x + 1
    tall = high_y - low_y + 1
    area = wide * tall
    if area > max_area:
        raise ValueError(
            f"Candidate rectangle {wide}x{tall} ({area} tiles) exceeds bounded max_area={max_area}"
        )
    rows = [[0] * (wide + 1) for _ in range(tall)]
    for x, y, reach, weight in circles:
        if not (
            _is_finite_num(x)
            and _is_finite_num(y)
            and _is_finite_num(reach)
            and _is_finite_num(weight)
        ):
            raise ValueError("spread() circle parameters must be finite numbers")
        if reach < 0 or weight == 0:
            continue
        r_span = int(math.floor(reach))
        if x + r_span < low_x or x - r_span > high_x or y + r_span < low_y or y - r_span > high_y:
            continue
        row_lo = max(low_y, int(math.ceil(y - r_span)))
        row_hi = min(high_y, int(math.floor(y + r_span)))
        for row in range(row_lo, row_hi + 1):
            half = _circle_half_width(reach, row - y)
            if half < 0:
                continue
            first = max(low_x, int(x) - half)
            last = min(high_x, int(x) + half)
            if first <= last:
                diff_row = rows[row - low_y]
                diff_row[first - low_x] += weight
                diff_row[last - low_x + 1] -= weight
    return [list(accumulate(row[:-1])) for row in rows]


def _direct_score(
    place: tuple[int, int], targets, shooters, reach: int | float
) -> tuple[float | int, int]:
    """Exact fallback evaluator when candidate tiles span a sparse or unbounded rectangle."""
    px, py = place
    r_sq = reach * reach
    value = 0
    for tx, ty, val in targets:
        dx = px - tx
        if dx > reach or dx < -reach:
            continue
        dy = py - ty
        if dy > reach or dy < -reach:
            continue
        if dx * dx + dy * dy <= r_sq:
            value += val
    reached = 0
    for sx, sy, far in shooters:
        dx = px - sx
        if dx > far or dx < -far:
            continue
        dy = py - sy
        if dy > far or dy < -far:
            continue
        if dx * dx + dy * dy <= far * far:
            reached += 1
    return value, reached


def _build_shooter_grid(
    weighted_shooters: Sequence[tuple[int, int, float, float, int]],
    cell_size: int = 32,
) -> tuple[
    dict[
        tuple[int, int], tuple[int, int, int, int, float, list[tuple[int, int, float, float, int]]]
    ],
    int,
]:
    """Build a compact 2D spatial bucket index over deduplicated `(x, y, far, far_sq, count)` shooters."""
    raw: dict[tuple[int, int], list[tuple[int, int, float, float, int]]] = {}
    max_far = 0.0
    for item in weighted_shooters:
        sx, sy, far, _far_sq, _cnt = item
        if far > max_far:
            max_far = far
        raw.setdefault((sx // cell_size, sy // cell_size), []).append(item)
    grid: dict[
        tuple[int, int],
        tuple[int, int, int, int, float, list[tuple[int, int, float, float, int]]],
    ] = {}
    for key, items in raw.items():
        min_x = min(it[0] for it in items)
        max_x = max(it[0] for it in items)
        min_y = min(it[1] for it in items)
        max_y = max(it[1] for it in items)
        b_far = max(it[2] for it in items)
        grid[key] = (min_x, max_x, min_y, max_y, b_far, items)
    return grid, max(1, int(math.ceil(max_far / float(cell_size)))) if max_far > 0.0 else 0


def _count_shooters_grid(
    px: int,
    py: int,
    grid: dict[
        tuple[int, int],
        tuple[int, int, int, int, float, list[tuple[int, int, float, float, int]]],
    ],
    cell_span: int,
    cell_size: int = 32,
) -> int:
    """Exact count of visible shooters covering `(px, py)` via spatial bucket pruning."""
    if not grid:
        return 0
    bx = px // cell_size
    by = py // cell_size
    reached = 0
    for gx in range(bx - cell_span, bx + cell_span + 1):
        for gy in range(by - cell_span, by + cell_span + 1):
            bucket = grid.get((gx, gy))
            if bucket is None:
                continue
            min_x, max_x, min_y, max_y, b_far, items = bucket
            if px < min_x - b_far or px > max_x + b_far or py < min_y - b_far or py > max_y + b_far:
                continue
            for sx, sy, far, far_sq, cnt in items:
                dx = px - sx
                if dx > far or dx < -far:
                    continue
                dy = py - sy
                if dy > far or dy < -far:
                    continue
                if dx * dx + dy * dy <= far_sq:
                    reached += cnt
    return reached


def _score_place_fast(
    place: tuple[int, int],
    uniq_targets: Sequence[tuple[int, int, int]],
    reach: int | float,
    r_sq: int | float,
    shooter_grid: dict | None,
    shooter_span: int,
    weighted_shooters: Sequence[tuple[int, int, float, float, int]],
    cell_size: int = 32,
) -> tuple[int, int]:
    """Exact fast scoring of one candidate tile using deduplicated targets & spatial shooter grid."""
    px, py = place
    sval = 0
    for tx, ty, sw in uniq_targets:
        dx = px - tx
        if dx > reach or dx < -reach:
            continue
        dy = py - ty
        if dy > reach or dy < -reach:
            continue
        if dx * dx + dy * dy <= r_sq:
            sval += sw
    if sval <= 0:
        return 0, 0
    if shooter_grid is not None:
        reached = _count_shooters_grid(px, py, shooter_grid, shooter_span, cell_size)
    else:
        reached = 0
        for sx, sy, far, far_sq, cnt in weighted_shooters:
            dx = px - sx
            if dx > far or dx < -far:
                continue
            dy = py - sy
            if dy > far or dy < -far:
                continue
            if dx * dx + dy * dy <= far_sq:
                reached += cnt
    return sval, reached


def stands(
    places,
    targets,
    shooters,
    reach: int | float,
    home: tuple[int, int] | None = None,
    *,
    max_area: int = MAX_SPREAD_AREA,
) -> list[Stand]:
    """Return Pareto-optimal `Stand(place, value, shooters)` entries, fewest visible shooters first.

    Every subsequent stand reaches strictly higher target value than all prior stands.
    Ties at equal `(shooters, value)` break deterministically by nearest Euclidean distance to
    engineer origin `home` (when given) and then smallest tile coordinates `(x, y)`.

    Uses bounded row-prefix accumulation (`spread`) when the filtered candidate bounding box fits
    within `max_area` and is denser than direct circle evaluation; otherwise falls back seamlessly
    to exact direct scoring so sparse or far-apart candidate coordinates never OOM.
    """
    if not places or not targets or not _is_finite_num(reach) or reach < 0:
        return []
    if home is not None and not (_is_finite_num(home[0]) and _is_finite_num(home[1])):
        raise ValueError("stands() home coordinate must be finite")

    active_targets = []
    for x, y, val in targets:
        if not (_is_finite_num(x) and _is_finite_num(y) and _is_finite_num(val)):
            raise ValueError("stands() target parameters must be finite numbers")
        if val > 0:
            active_targets.append((x, y, val))
    if not active_targets:
        return []

    active_shooters = []
    for x, y, far in shooters:
        if not (_is_finite_num(x) and _is_finite_num(y) and _is_finite_num(far)):
            raise ValueError("stands() shooter parameters must be finite numbers")
        if far >= 0:
            active_shooters.append((x, y, far))

    # Pre-filter candidate places to the union bounding box of targets expanded by `reach`:
    # tiles outside this box can never reach any target (value == 0).
    r_pad = int(math.ceil(reach))
    min_tx = min(x for x, _, _ in active_targets) - r_pad
    max_tx = max(x for x, _, _ in active_targets) + r_pad
    min_ty = min(y for _, y, _ in active_targets) - r_pad
    max_ty = max(y for _, y, _ in active_targets) + r_pad

    cand_places = []
    for p in places:
        if not (_is_finite_num(p[0]) and _is_finite_num(p[1])):
            raise ValueError("stands() candidate place coordinates must be finite numbers")
        if min_tx <= p[0] <= max_tx and min_ty <= p[1] <= max_ty:
            cand_places.append((int(p[0]), int(p[1])))
    if not cand_places:
        return []

    low_x = min(x for x, _ in cand_places)
    high_x = max(x for x, _ in cand_places)
    low_y = min(y for _, y in cand_places)
    high_y = max(y for _, y in cand_places)
    low = (low_x, low_y)
    high = (high_x, high_y)

    # Spatial bounding-box pre-filter on targets & shooters against the surviving candidate box so
    # both spread() and sparse direct scoring ignore distant circles immediately.
    active_targets = [
        (x, y, val)
        for x, y, val in active_targets
        if low_x - r_pad <= x <= high_x + r_pad and low_y - r_pad <= y <= high_y + r_pad
    ]
    if not active_targets:
        return []
    active_shooters = [
        (x, y, far)
        for x, y, far in active_shooters
        if (
            low_x - math.ceil(far) <= x <= high_x + math.ceil(far)
            and low_y - math.ceil(far) <= y <= high_y + math.ceil(far)
        )
    ]

    area = (high_x - low_x + 1) * (high_y - low_y + 1)

    has_float_weights = any(isinstance(val, float) for _, _, val in active_targets)
    if has_float_weights:
        # Exact IEEE-754 power-of-2 integer scaling: zero rounding loss, preserves arbitrarily close
        # distinct floats (e.g. 0.1 vs 0.1000000004) with exact int prefix/direct parity!
        ratios = [(x, y, float(val).as_integer_ratio()) for x, y, val in active_targets]
        weight_scale = max(den for _, _, (_, den) in ratios)
        scaled_targets = [(x, y, num * (weight_scale // den)) for x, y, (num, den) in ratios]
    else:
        weight_scale = 1
        scaled_targets = [(x, y, int(val)) for x, y, val in active_targets]

    # Deduplicate identical target coordinates (summing exact scaled weights) and identical
    # shooter circles `(x, y, far)` (summing multiplicities) with zero precision loss.
    merged_targets: dict[tuple[int, int], int] = {}
    for tx, ty, sw in scaled_targets:
        tkey = (int(tx), int(ty))
        merged_targets[tkey] = merged_targets.get(tkey, 0) + sw
    uniq_targets = [(tx, ty, sw) for (tx, ty), sw in merged_targets.items()]

    merged_shooters: dict[tuple[int, int, float], int] = {}
    for sx, sy, far in active_shooters:
        skey = (int(sx), int(sy), float(far))
        merged_shooters[skey] = merged_shooters.get(skey, 0) + 1
    weighted_shooters = [
        (sx, sy, far, far * far, cnt) for (sx, sy, far), cnt in merged_shooters.items()
    ]

    # Cost-based dispatch: only build full 2D prefix grids when candidate density actually makes
    # O(area + sum(diameter)) cheaper than O(|places| * local_circles). Avoids 40ms grid storms
    # when scoring ~50 arc candidates against 500 shooters across a wide bounding box!
    r_int = max(1, int(math.ceil(reach)))
    spread_work = (3 * area) + 6 * (
        len(uniq_targets) * r_int
        + sum(max(1, int(math.ceil(far))) for _, _, far, _, _ in weighted_shooters)
    )
    direct_work = len(cand_places) * (len(uniq_targets) + len(weighted_shooters))
    use_spread = area <= max_area and len(cand_places) > 128 and spread_work < direct_work

    best: dict[int, tuple] = {}
    if use_spread:
        worth = spread(
            [(x, y, reach, sval) for x, y, sval in uniq_targets], low, high, max_area=max_area
        )
        danger = (
            spread(
                [(x, y, far, cnt) for x, y, far, _, cnt in weighted_shooters],
                low,
                high,
                max_area=max_area,
            )
            if weighted_shooters
            else None
        )
        for place in cand_places:
            across = place[0] - low_x
            down = place[1] - low_y
            sval = worth[down][across]
            if sval <= 0:
                continue
            reached = danger[down][across] if danger is not None else 0
            way_sq = (
                (place[0] - home[0]) ** 2 + (place[1] - home[1]) ** 2 if home is not None else 0
            )
            key = (sval, -way_sq, -place[0], -place[1])
            prev = best.get(reached)
            if prev is None or key > prev[0]:
                value = sval / weight_scale if has_float_weights else sval
                best[reached] = (key, sval, value, place)
    else:
        r_sq = reach * reach
        cell_size = 32
        shooter_grid = None
        shooter_span = 0
        if len(weighted_shooters) >= 24:
            shooter_grid, shooter_span = _build_shooter_grid(weighted_shooters, cell_size)
        for place in cand_places:
            sval, reached = _score_place_fast(
                place,
                uniq_targets,
                reach,
                r_sq,
                shooter_grid,
                shooter_span,
                weighted_shooters,
                cell_size,
            )
            if sval <= 0:
                continue
            way_sq = (
                (place[0] - home[0]) ** 2 + (place[1] - home[1]) ** 2 if home is not None else 0
            )
            key = (sval, -way_sq, -place[0], -place[1])
            prev = best.get(reached)
            if prev is None or key > prev[0]:
                value = sval / weight_scale if has_float_weights else sval
                best[reached] = (key, sval, value, place)

    found: list[Stand] = []
    best_sval = -1
    for reached in sorted(best):
        _, sval, value, place = best[reached]
        if not found or sval > best_sval:
            best_sval = sval
            found.append(Stand(place, value, reached))
    return found


def engine_reach_for_rules(
    engine_type: int,
    rules=None,
    *,
    fight: Mapping | None = None,
    margin: float = 3.0,
) -> tuple[float, float]:
    """Return `(effective_reach, raw_reach)` for `engine_type` from live `rules` / `fight`.

    Respects modded balance ranges (e.g. Ascension Catapult=57, Trebuchet=68 vs Vanilla 75/85)
    with zero Vanilla hardcoding whenever `rules` or `fight` supplies live ranges.
    """
    etype = int(engine_type)
    raw: float | None = None
    if rules is not None:
        u_rng = getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None)
        if isinstance(u_rng, Mapping) and etype in u_rng and u_rng[etype] is not None:
            val = float(u_rng[etype])
            if math.isfinite(val) and val > 0:
                raw = val
    if raw is None and isinstance(fight, Mapping):
        f_rng = fight.get("reach")
        if isinstance(f_rng, Mapping) and etype in f_rng and f_rng[etype] is not None:
            val = float(f_rng[etype])
            if math.isfinite(val) and val > 0:
                raw = val
    if raw is None:
        raw = float(_DEFAULT_ENGINE_REACH.get(etype, 75.0))
    eff = max(4.0, raw - max(0.0, float(margin))) if raw > 12.0 else max(1.0, raw)
    return eff, raw


def _shooter_reach_for_rules(unit_type: int, rules=None, fight: Mapping | None = None) -> float:
    ut = int(unit_type)
    if rules is not None:
        u_rng = getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None)
        if isinstance(u_rng, Mapping) and ut in u_rng and u_rng[ut] is not None:
            val = float(u_rng[ut])
            if math.isfinite(val) and val > 0:
                return val
    if isinstance(fight, Mapping):
        f_rng = fight.get("reach")
        if isinstance(f_rng, Mapping) and ut in f_rng and f_rng[ut] is not None:
            val = float(f_rng[ut])
            if math.isfinite(val) and val > 0:
                return val
    return 0.0


def _extract_target_points(
    target_slot: int | None,
    target_keep: tuple[int, int] | None,
    enemy_keeps: Mapping[int, tuple[int, int]] | None,
    enemy_fortifications: Mapping[int, Sequence] | None,
    enemy_walls: Mapping[int, object] | None,
) -> list[tuple[int, int, float]]:
    """Build weighted siege targets strictly scoped to `target_slot` when provided."""
    targets: list[tuple[int, int, float]] = []
    if target_slot is not None:
        slots: list[int] = [int(target_slot)]
    elif target_keep is not None:
        # Caller scoped strictly to a specific keep coordinate without a uniquely matched slot:
        # never pull in fortifications, walls, or keeps belonging to other seats.
        return [(int(target_keep[0]), int(target_keep[1]), 10.0)]
    elif enemy_keeps:
        slots = sorted(int(s) for s in enemy_keeps)
    elif enemy_fortifications:
        slots = sorted(int(s) for s in enemy_fortifications)
    else:
        slots = []

    if enemy_fortifications:
        for slot in slots:
            f_list = enemy_fortifications.get(slot)
            if not isinstance(f_list, (list, tuple)):
                continue
            for item in f_list:
                if not isinstance(item, Mapping):
                    continue
                btype = int(item.get("type", 0))
                if btype in _HIDDEN_TRAP_TYPES:
                    continue
                fx, fy = item.get("x"), item.get("y")
                if fx is None or fy is None:
                    continue
                w = float(_DEFAULT_FORT_WEIGHTS.get(btype, 6.0))
                targets.append((int(fx), int(fy), w))

    if enemy_walls:
        for slot in slots:
            w_val = enemy_walls.get(slot)
            if isinstance(w_val, (list, tuple)):
                for item in w_val:
                    if isinstance(item, Mapping):
                        wx, wy = item.get("x"), item.get("y")
                        if wx is not None and wy is not None:
                            targets.append((int(wx), int(wy), 4.0))
                    elif isinstance(item, (list, tuple)) and len(item) >= 2:
                        targets.append((int(item[0]), int(item[1]), 4.0))

    if not targets:
        if target_keep is not None:
            targets.append((int(target_keep[0]), int(target_keep[1]), 10.0))
        elif enemy_keeps:
            for slot in slots:
                ek = enemy_keeps.get(slot)
                if ek is not None:
                    targets.append((int(ek[0]), int(ek[1]), 10.0))
    return targets


def select_emplacement(
    engine_type: int,
    home: tuple[int, int],
    *,
    target_slot: int | None = None,
    campaign_target: int | None = None,
    target_keep: tuple[int, int] | None = None,
    enemy_keeps: Mapping[int, tuple[int, int]] | None = None,
    enemy_fortifications: Mapping[int, Sequence] | None = None,
    enemy_walls: Mapping[int, object] | None = None,
    hostile: Mapping[int, tuple[int, int]] | None = None,
    hostile_kinds: Mapping[int, int] | None = None,
    blocked: Collection[tuple[int, int]] = (),
    rules=None,
    fight: Mapping | None = None,
    places: Sequence[tuple[int, int]] | None = None,
    map_size: int = 400,
    range_margin: float = 3.0,
    min_keep_clearance: int = 22,
    max_area: int = MAX_SPREAD_AREA,
) -> EmplacementChoice | None:
    """Select a target-aware, live-rules siege firing tile for `engine_type`.

    Strictly scopes candidate arcs and fortification targets to the active `target_slot`
    (or `campaign_target` / `target_keep`) so Enemy 3 and Enemy 4 always resolve distinct
    valid in-range firing positions under live `rules` Catapult/Trebuchet ranges (e.g.,
    Vanilla 75/85 vs Ascension 57/68).
    """
    active_target = target_slot if target_slot is not None else campaign_target
    active_keep = (int(target_keep[0]), int(target_keep[1])) if target_keep is not None else None
    if active_target is None and active_keep is not None and enemy_keeps:
        matched_slots = [
            int(sl)
            for sl, ek in enemy_keeps.items()
            if ek is not None and (int(ek[0]), int(ek[1])) == active_keep
        ]
        if len(matched_slots) == 1:
            active_target = matched_slots[0]
    if active_keep is None and active_target is not None and enemy_keeps:
        active_keep = enemy_keeps.get(active_target)
    if active_keep is None and active_target is None and enemy_keeps:
        nearest_slot = min(
            enemy_keeps,
            key=lambda sl: (
                max(abs(enemy_keeps[sl][0] - home[0]), abs(enemy_keeps[sl][1] - home[1])),
                sl,
            ),
        )
        active_keep = enemy_keeps[nearest_slot]
        active_target = nearest_slot

    engine_reach, raw_reach = engine_reach_for_rules(
        engine_type, rules=rules, fight=fight, margin=range_margin
    )
    targets = _extract_target_points(
        active_target, active_keep, enemy_keeps, enemy_fortifications, enemy_walls
    )
    if not targets:
        return None

    shooters: list[tuple[int, int, float]] = []
    if hostile and hostile_kinds:
        for hnr, hpos in hostile.items():
            hkind = hostile_kinds.get(hnr)
            if hkind is None:
                continue
            s_reach = _shooter_reach_for_rules(int(hkind), rules=rules, fight=fight)
            if s_reach > 0.0:
                shooters.append((int(hpos[0]), int(hpos[1]), s_reach))

    blocked_set = {(int(p[0]), int(p[1])) for p in blocked}
    all_keeps = list((enemy_keeps or {}).values())
    if active_keep is not None and active_keep not in all_keeps:
        all_keeps.append(active_keep)
    lo_bound, hi_bound = 4, max(4, int(map_size) - 5)

    if places is not None:
        candidates = [
            (int(p[0]), int(p[1]))
            for p in places
            if (int(p[0]), int(p[1])) not in blocked_set
            and lo_bound <= int(p[0]) <= hi_bound
            and lo_bound <= int(p[1]) <= hi_bound
        ]
    else:
        anchor = min(
            targets,
            key=lambda t: (
                max(abs(t[0] - home[0]), abs(t[1] - home[1])),
                -t[2],
                t[0],
                t[1],
            ),
        )
        tx, ty = anchor[0], anchor[1]
        vx, vy = home[0] - tx, home[1] - ty
        vnorm = math.hypot(vx, vy) or 1.0
        base_ang = math.atan2(vy / vnorm, vx / vnorm)

        candidates = []
        seen: set[tuple[int, int]] = set()
        for r_frac in (0.95, 0.85, 0.72, 0.58):
            rad = max(min(12.0, engine_reach), engine_reach * r_frac)
            if rad > engine_reach:
                rad = engine_reach
            for deg in (0, 15, -15, 30, -30, 45, -45, 65, -65, 90, -90, 120, -120):
                ang = base_ang + math.radians(deg)
                cx = round(tx + rad * math.cos(ang))
                cy = round(ty + rad * math.sin(ang))
                pt = (cx, cy)
                if (
                    pt not in seen
                    and lo_bound <= cx <= hi_bound
                    and lo_bound <= cy <= hi_bound
                    and pt not in blocked_set
                    and all(
                        max(abs(cx - ek[0]), abs(cy - ek[1])) >= min_keep_clearance
                        for ek in all_keeps
                    )
                ):
                    seen.add(pt)
                    candidates.append(pt)

    scored = stands(candidates, targets, shooters, engine_reach, home=home, max_area=max_area)
    if scored:
        safe = [st for st in scored if st.shooters == 0]
        chosen = safe[-1] if safe else scored[0]
        hit_targets = tuple(in_reach(chosen.place, targets, engine_reach))
        return EmplacementChoice(
            place=tuple(chosen.place),
            target_slot=active_target,
            engine_type=int(engine_type),
            engine_reach=engine_reach,
            raw_reach=raw_reach,
            target_value=float(chosen.value),
            shooters=int(chosen.shooters),
            in_range_targets=hit_targets,
            used_fallback=False,
        )

    # Relaxed clearance fallback strictly anchored on the active target so target 3 and target 4
    # still get distinct valid in-range tiles even in tight corners — NEVER returning a blocked
    # or out-of-range tile!
    anchor = targets[0]
    tx, ty = anchor[0], anchor[1]
    vx, vy = home[0] - tx, home[1] - ty
    vnorm = math.hypot(vx, vy) or 1.0
    rad = max(min(6.0, engine_reach), min(engine_reach * 0.85, vnorm))
    fb_seed = (
        max(lo_bound, min(hi_bound, round(tx + (vx / vnorm) * rad))),
        max(lo_bound, min(hi_bound, round(ty + (vy / vnorm) * rad))),
    )

    fb: tuple[int, int] | None = (
        fb_seed if fb_seed not in blocked_set and in_reach(fb_seed, targets, raw_reach) else None
    )
    if fb is None and candidates:
        # Pick the best unblocked explicit/generated candidate that still reaches at least one target
        in_range_cands = [pt for pt in candidates if in_reach(pt, targets, raw_reach)]
        if in_range_cands:
            fb = min(
                in_range_cands,
                key=lambda pt: (
                    -sum(t[2] for t in in_reach(pt, targets, raw_reach)),
                    (pt[0] - fb_seed[0]) ** 2 + (pt[1] - fb_seed[1]) ** 2,
                    (pt[0] - home[0]) ** 2 + (pt[1] - home[1]) ** 2,
                    pt[0],
                    pt[1],
                ),
            )
    if fb is None:
        # Expanding unblocked ring search around `fb_seed` (strictly requires >= 1 in-range target)
        max_ring = min(24, max(8, int(math.ceil(raw_reach))))
        for r in range(1, max_ring + 1):
            ring_hits: list[tuple[tuple[int, int, int, int], tuple[int, int]]] = []
            for dx in range(-r, r + 1):
                for dy in (-r, r) if abs(dx) < r else range(-r, r + 1):
                    cx = fb_seed[0] + dx
                    cy = fb_seed[1] + dy
                    if not (lo_bound <= cx <= hi_bound and lo_bound <= cy <= hi_bound):
                        continue
                    pt = (cx, cy)
                    if pt in blocked_set:
                        continue
                    if in_reach(pt, targets, raw_reach):
                        ring_hits.append(
                            (
                                (
                                    dx * dx + dy * dy,
                                    (cx - home[0]) ** 2 + (cy - home[1]) ** 2,
                                    cx,
                                    cy,
                                ),
                                pt,
                            )
                        )
            if ring_hits:
                ring_hits.sort(key=lambda item: item[0])
                fb = ring_hits[0][1]
                break
        if fb is None:
            # Relaxed angular sweep around anchor across multiple radii skipping blocked tiles
            base_ang = math.atan2(vy / vnorm, vx / vnorm)
            for r_frac in (0.95, 0.80, 0.65, 0.50, 0.35, 0.20):
                arad = min(raw_reach, max(1.0, raw_reach * r_frac))
                for deg in range(0, 360, 15):
                    ang = base_ang + math.radians(deg)
                    cx = max(lo_bound, min(hi_bound, round(tx + arad * math.cos(ang))))
                    cy = max(lo_bound, min(hi_bound, round(ty + arad * math.sin(ang))))
                    pt = (cx, cy)
                    if pt not in blocked_set and in_reach(pt, targets, raw_reach):
                        fb = pt
                        break
                if fb is not None:
                    break
    if fb is None:
        return None

    hit_targets = tuple(in_reach(fb, targets, raw_reach))
    if not hit_targets:
        return None
    fx, fy = fb
    fb_shooters = 0
    for sx, sy, sr in shooters:
        dx = fx - sx
        if dx > sr or dx < -sr:
            continue
        dy = fy - sy
        if dy > sr or dy < -sr:
            continue
        if dx * dx + dy * dy <= sr * sr:
            fb_shooters += 1
    return EmplacementChoice(
        place=fb,
        target_slot=active_target,
        engine_type=int(engine_type),
        engine_reach=engine_reach,
        raw_reach=raw_reach,
        target_value=float(sum(t[2] for t in hit_targets)),
        shooters=fb_shooters,
        in_range_targets=hit_targets,
        used_fallback=True,
    )
