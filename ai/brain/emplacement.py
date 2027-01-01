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

from __future__ import annotations

import math
from collections import namedtuple
from itertools import accumulate

Stand = namedtuple("Stand", "place value shooters")
Stand.__doc__ = (
    "A candidate place for an engine: tile `(x, y)`, summed target value in live effective reach, "
    "and count of visible enemy shooters whose reach covers `place`."
)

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

    use_spread = area <= max_area and area <= max(
        256, len(cand_places) * (len(active_targets) + len(active_shooters))
    )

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

    best: dict[int, tuple] = {}
    if use_spread:
        worth = spread(
            [(x, y, reach, sval) for x, y, sval in scaled_targets], low, high, max_area=max_area
        )
        danger = (
            spread([(x, y, far, 1) for x, y, far in active_shooters], low, high, max_area=max_area)
            if active_shooters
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
        for place in cand_places:
            sval, reached = _direct_score(place, scaled_targets, active_shooters, reach)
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
