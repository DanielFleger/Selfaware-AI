"""Her gate stays open while her men are on their way out or back through it.

Why: a gate shuts for a single enemy within 25 tiles of its corner and stays shut until nobody has been there for 1,200 ticks. In a match
against a Saladin of 01.01.2027 four of his mounted archers rode up just as 112 assassins set off for his lord. Half of them
were through, 81 turned back or climbed over their own wall for 1,900 ticks, and the storm was called off: it had grown too dear
(DD-Berichte/SAI/belege/2026-12-31_augen/tor_partie17.txt).

What the game does, READ in its code: the gate looks for enemies every 50 ticks (updateGateDrawBridgeOpenCloseLogic 0x004224F0); who opens it
with a click gets it open, and for 600 ticks it does not look for anybody (ActionGateOpenOrClose 0x004654F0). The bridge over the moat
goes down with it (applyGateOrDrawbridgeOpenCloseChange).

Safety invariants:
- Route-aware per-gate matching: only open a specific gatehouse that exiting/returning friendly units are
  actually crossing or approaching along their forward travel corridor/route (never an opposite gate!).
- Live arrival-time threat window: count every enemy who can reach the gate within the 600-tick forced-open
  window plus safety margin (`dist * ticks_per_tile <= STAYS + SAFETY_MARGIN`, or already within `HEARS`),
  reading live `rules` movement speeds so fast Knights / Horse Archers at 51–80 tiles cannot slip inside.
"""

from collections.abc import Mapping

GATES = {45, 46}  # source: ai/brain/ways.py GATES
STAYS = 600  # source: the game's code, ActionGateOpenOrClose 0x004654F0 - so many ticks it stays open after the click
HEARS = 25  # source: the game's code, BuildingsStateConstants.hpp GAO_ENEMY_NEAR_DISTANCE, 200 steps of 8 a tile
SAFETY_MARGIN = 250  # ticks added to STAYS (600 + 250 = 850 -> ~80 tiles for Vanilla Knights/Horse Archers at 10.67 t/tile)
THREAT_WINDOW = STAYS + SAFETY_MARGIN
RIDES = (
    2 * HEARS
)  # legacy radial reference; live threat checks use arrival time (`THREAT_WINDOW`) instead
CORRIDOR_HALF_WIDTH = (
    14  # max Chebyshev distance from a unit's forward travel corridor/route to the gatehouse
)
RETURN_APPROACH = (
    55  # max Chebyshev distance from the gate for returning friendly units to request opening
)

# OpenSHC `updateUnits.cpp` movement ticks/tile: 8 * (delay + run + 1) / (run + 1).
# Mirrors `ai/brain/ways.py` DELAY / OTHERS / RUN so modded `rules.unit_speed_level` overrides apply live.
_DEFAULT_DELAY = {
    **dict.fromkeys((1, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 31, 32, 34, 53), 1),
    **dict.fromkeys((22, 24, 26, 28, 29, 30, 60, 70, 71, 72, 73, 74), 1),
    **dict.fromkeys((36, 58, 59, 75), 3),
    27: 4,
    77: 5,
    39: 6,
}
_DEFAULT_OTHERS = 2
_DEFAULT_RUN = {
    **dict.fromkeys((5, 15, 22, 26, 29, 39, 53, 58, 60, 70, 71, 72), 1),
    28: 2,
    74: 2,
}
FASTEST_PACE = 8.0 * (1 + 2 + 1) / (2 + 1)  # 10.667 ticks/tile (Vanilla Knight / Horse Archer)


def _apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def _rules_speed_map(rules):
    if rules is None:
        return None
    for attr in ("unit_speed_level", "unit_speeds", "unit_speed"):
        val = getattr(rules, attr, None)
        if isinstance(val, Mapping) and val:
            return val
    if isinstance(rules, Mapping):
        for key in ("unit_speed_level", "unit_speeds", "unit_speed"):
            val = rules.get(key)
            if isinstance(val, Mapping) and val:
                return val
    return None


def pace_of(kind=None, *, rules=None):
    """Live ticks per tile for `kind` using OpenSHC `8 * (delay + run + 1) / (run + 1)`.
    When `kind is None`, fail-safes to `FASTEST_PACE` (Knight / Horse Archer)."""
    if kind is None:
        return FASTEST_PACE
    kind_i = int(kind)
    speed_map = _rules_speed_map(rules)
    if speed_map is not None and kind_i in speed_map and speed_map[kind_i] is not None:
        delay = max(0, int(speed_map[kind_i]))
    else:
        delay = _DEFAULT_DELAY.get(kind_i, _DEFAULT_OTHERS)
    run = _DEFAULT_RUN.get(kind_i, 0)
    return 8.0 * (delay + run + 1) / (run + 1)


def arrival_ticks(dist, kind=None, *, rules=None):
    """Estimated ticks for an enemy of `kind` at Chebyshev distance `dist` to reach the gate."""
    return max(0.0, float(dist)) * pace_of(kind, rules=rules)


def enemy_threatens_gate(gate_tile, foe_tile, foe_kind=None, *, rules=None, window=None):
    """True when an enemy at `foe_tile` can arrive at `gate_tile` within the open-gate safety window."""
    dist = _apart(foe_tile, gate_tile)
    if dist <= HEARS:
        return True
    limit = THREAT_WINDOW if window is None else float(window)
    return arrival_ticks(dist, foe_kind, rules=rules) <= limit


def _iter_foes(foes, foe_kinds=None):
    """Yield `(tile, kind)` pairs from dict `{nr: tile}`, `(tile, kind)`, `(x, y, kind)`, or `(x, y)`."""
    if not foes:
        return
    if isinstance(foes, Mapping):
        kinds = foe_kinds if isinstance(foe_kinds, Mapping) else {}
        for nr, tile in foes.items():
            if tile is not None:
                yield tile, kinds.get(nr)
        return
    for item in foes:
        if item is None:
            continue
        if (
            isinstance(item, (tuple, list))
            and len(item) == 2
            and isinstance(item[0], (tuple, list))
        ):
            yield item[0], item[1]
        elif isinstance(item, (tuple, list)) and len(item) == 3:
            yield (item[0], item[1]), item[2]
        else:
            yield item, None


def threat_count(gate_tile, foes, *, foe_kinds=None, rules=None, window=None):
    """Number of enemies able to reach `gate_tile` before the forced-open window expires."""
    return sum(
        1
        for tile, kind in _iter_foes(foes, foe_kinds)
        if enemy_threatens_gate(gate_tile, tile, kind, rules=rules, window=window)
    )


def own_gates(listed, slot):
    """[(number, uid, (x, y))] of this seat's standing gatehouses from `listed`."""
    if not listed or not isinstance(listed, Mapping):
        return []
    columns = listed.get("columns") or ()
    if "uid" not in columns:
        return []
    try:
        number, kind, x, y, owner, uid = (
            columns.index(name) for name in ("number", "type", "x", "y", "owner", "uid")
        )
    except ValueError:
        return []
    found = []
    for row in listed.get("rows") or ():
        if row[owner] == slot and row[kind] in GATES:
            found.append((row[number], row[uid], (row[x], row[y])))
    return found


def _segment_corridor(p, q, gate, *, require_forward=True):
    """Return Chebyshev perpendicular distance from `gate` to segment `p -> q`, or None if behind/degenerate."""
    vx, vy = q[0] - p[0], q[1] - p[1]
    l2 = vx * vx + vy * vy
    if l2 == 0:
        return None
    raw_t = ((gate[0] - p[0]) * vx + (gate[1] - p[1]) * vy) / l2
    if require_forward:
        if raw_t > 1.0:
            return None
        if raw_t <= 0.0 and not (_apart(p, gate) <= 5 and raw_t >= -0.05):
            return None
    t = max(0.0, min(1.0, raw_t))
    cx = p[0] + t * vx
    cy = p[1] + t * vy
    return max(abs(gate[0] - cx), abs(gate[1] - cy))


def _unit_gate_score(entry, home, gate):
    """Match score `(corridor_dist, start_dist)` when unit `entry` crosses `gate`, else None.

    `entry` is either `(at, to)` or `(at, to, route_points)`.
    """
    if len(entry) >= 3:
        at, to, route = entry[0], entry[1], entry[2]
    else:
        at, to, route = entry[0], entry[1], None
    at_home = _apart(at, home)
    to_home = _apart(to, home)
    gate_home = _apart(gate, home)

    exiting = at_home <= gate_home and to_home > gate_home and _apart(to, gate) > HEARS
    returning = at_home > gate_home and to_home <= gate_home and _apart(at, gate) <= RETURN_APPROACH
    if not (exiting or returning):
        return None

    # Build explicit polyline segments when route waypoints are available, else direct segment at -> to.
    points = [at]
    if route:
        for pt in route:
            if pt is not None and tuple(pt) != tuple(points[-1]):
                points.append(pt)
    if tuple(to) != tuple(points[-1]):
        points.append(to)

    if len(points) < 2:
        return None

    if len(points) == 2:
        # Side alignment: exiting units must move toward this gate's outward side from home;
        # returning units must move inward from this gate's outward side toward home.
        hx, hy = gate[0] - home[0], gate[1] - home[1]
        tx, ty = to[0] - at[0], to[1] - at[1]
        if hx != 0 or hy != 0:
            side_dot = hx * tx + hy * ty
            if exiting and side_dot <= 0:
                return None
            if returning and side_dot >= 0:
                return None
        perp = _segment_corridor(at, to, gate, require_forward=True)
        if perp is None or perp > CORRIDOR_HALF_WIDTH:
            return None
        return (perp, _apart(at, gate))

    best_perp = None
    for idx in range(len(points) - 1):
        p, q = points[idx], points[idx + 1]
        perp = _segment_corridor(p, q, gate, require_forward=(idx == 0))
        if perp is None:
            continue
        if best_perp is None or perp < best_perp:
            best_perp = perp
    if best_perp is None or best_perp > CORRIDOR_HALF_WIDTH:
        return None
    return (best_perp, _apart(at, gate))


def to_open(listed, slot, home, leave, foes, *, foe_kinds=None, rules=None, window=None):
    """[(number, uid)] of her gates that should be held open now.

    `listed`: filtered building table (`columns`, `rows`).
    `leave`: iterable of `(at, to)` or `(at, to, route_points)` for exiting/returning friendly units.
    `foes`: `{nr: (x, y)}` (with optional `foe_kinds={nr: type}`) or iterable of `(x, y)` / `((x, y), kind)`.
    `rules`: optional live `LiveRuleset` supplying modded unit speeds.

    Each friendly unit is matched ONLY to the specific gatehouse along its travel corridor, and a gate
    opens only when friendly units crossing that gate strictly outnumber enemies able to reach that gate
    within the live arrival-time safety window (`THREAT_WINDOW`).
    """
    gates = own_gates(listed, slot)
    if not gates or not leave:
        return []
    crossers = {nr: 0 for nr, _, _ in gates}
    for entry in leave:
        best_nr = None
        best_score = None
        for nr, _uid, gate_tile in gates:
            score = _unit_gate_score(entry, home, gate_tile)
            if score is not None and (best_score is None or score < best_score):
                best_nr = nr
                best_score = score
        if best_nr is not None:
            crossers[best_nr] += 1

    found = []
    for nr, uid, gate_tile in gates:
        out = crossers[nr]
        if out <= 0:
            continue
        if out > threat_count(gate_tile, foes, foe_kinds=foe_kinds, rules=rules, window=window):
            found.append((nr, uid))
    return found
