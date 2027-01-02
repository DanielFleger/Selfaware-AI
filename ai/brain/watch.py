"""SamurAI's watch: what she remembers of the units on the map from one view to the next.

Daniel 25.12.2026: she has to know of everybody on the field and where he is, at every moment. The old mistake was to think
of the goal alone and not of the ways to it: they can be shut or lead elsewhere, somebody can stand in them, or they lie
under fire. So wherever units move: who could shoot at them on the way?

Until that day her picture of a match (situation.py) was built anew at every view and knew only where everybody
stood. Whether an army "comes at her" was a question of place - of all keeps hers is the nearest to it -, and where her
own men were sent was judged by the tile they were sent to alone.

This file adds what two views tell together:
  how a unit moves        from where it stood about 200 ticks ago: tiles a tick, in x and in y (Watch.look)
  who moves together      bands - the fighters of one place that stand in a chain (bands)
  where a band is heading the point of its course that lies nearest to a castle, and when it is there if it goes on
                          as it goes (approach, heads_for). A course is a straight line here: the game leads a unit
                          around water, walls and cliffs, and she does not read its way yet. So this says "it is
                          coming" early and corrects itself at every view; it does not say which way it takes
  where she is shot at    the tiles of a straight way with a margin around it that an enemy shooter reaches
                          (under_fire, exposed) - for a way she plans. For a unit that walks she looks at where it
                          stands and where it is heading at every view, not at a plan made once

Fair play: all of it comes from where units stand, which anybody sees (docs/FAIRNESS.md R3: the stored walk target of
a foreign soldier is not hers to read; his movement is).

What is NOT here and why (BEFEHLE.md section 19 names the measurements that are missing): the game's own way for a
unit (its path plan can be read from the unit's record - proven for workers in the Team-Liga, not for soldiers and not
in the base game), the map's layer of ways (walls, water, cliffs: the bridge's "wegkarte" gives it, the whole map has
not been read in the base game), and the line of sight (hills and buildings shelter: the PC's
src/selfaware/services/sichtlinie_spiel.py copies the game's rule and needs that layer).
"""

import importlib.util
import math
import os
import sys


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        raise
    return module


_FACTS = _facts()

GROUP = 8  # source: the PC's overview of a match (src/selfaware/services/uebersicht.py: a formation is a chain of
# units at most 8 tiles apart). Not measured in the base game - Daniel's to decide
MEMORY = 400  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: ticks. Where a unit stood
# longer ago than this says nothing about how it moves now. Her views lay 20 to 120 ticks apart in team probe 38
FASTEST = 0.25  # source: own choice SAI 25.12.2026 - tiles a tick. The fastest unit measured walks a tile in 10.6
# ticks (the PC's notes, S119: knight and horse archer, Team-Liga); the game gives a unit's slot in its list to
# the next unit when it has died, and a "move" faster than this is such a change of hands, not a walk
STANDS = 0.01  # source: own choice SAI 25.12.2026 - tiles a tick. Slower than a tile in 100 ticks is standing: the
# slowest walker measured takes 44 ticks for a tile (Arab swordsmen in the base game, team probe 21)
LOOK_BACK = _FACTS.WEEK_TICKS  # source: ai/facts.py WEEK_TICKS / seventh checker's U5 (25.12.2026)
# - ticks. The list names whole tiles: from one view to the next, 24 ticks apart, one man on a dead straight march at
# her keep read "hers" at 22 % of the views and another castle at 25 %. That is the span he proposes; not measured in
# the game
STRIKES = 24  # source: ai/brain/army.py CLASH - within so many tiles a unit in the aggressive stance goes for an enemy
# by itself (the PC's notes, Wissensregister S11; not measured in the base game)
MARGIN = 6  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: tiles beside a straight way that
# count as the way. The game's way lies farther beside the straight line than that: in 772 recorded walks of 40 tiles
# and more the farthest point lay 8 to 11 tiles beside it in the middle of the walks, 20 to 22 at nine of ten, 39 at
# the most (the seventh checker's U9, c3_wege.py). So a way that reads "clear" can still lead under fire - of 498
# such walks 9 did


class Watch:
    """Where every unit stood at her last views with the list of units, and how each has moved over about the last
    LOOK_BACK ticks. A watch belongs to one match as it stands: after a load or in a new match a new one is needed."""

    def __init__(self):
        self.tick = None
        self.trail = {}  # (number, owner, type) -> [(tick, tile)] of her views, the oldest first
        self.moves = {}  # number -> (tiles a tick in x, in y)
        self.halts = {}  # unit of hers that stands short of its goal -> (since when, (where, its goal))
        self.stuck = (
            set()
        )  # the numbers of those who have stood so for as long as the slowest walker never does

    def look(self, tick, units):
        """Take a list - each unit with "nr", "owner", "type", "x", "y"; `tick` is the list's own - and return
        {number: move} for every unit that stood in the list before too. A unit is the same one when its slot, its
        owner and its type are the same and it has not moved faster than anybody walks. Its move is measured from
        the latest list that is LOOK_BACK ticks old or older, else from the oldest one she has of it. A unit that
        has stood at one tile for as long as the slowest walker never does stands, whatever it did before. Nothing
        is known of how anybody moves at her first list, after a list older than MEMORY, and after a tick that lies
        before the last; the same list once more tells nothing new, and what she knew stays. A unit of hers that "halts"
        (situation.units_seen) may only just have been told to go; when it stands so for longer, at one tile with one
        goal, it is `stuck`: 6 of 427 went on by themselves in 60 matches of 26. and 27.12.2026, the others stood until they
        heard something new or fell (DD-Berichte/SAI/belege/2026-12-27_klettern/ergebnisse/v1_steht.txt)."""
        span = None if self.tick is None else tick - self.tick
        if span == 0:
            return self.moves
        known = span is not None and 0 < span <= MEMORY
        trail, moves, halts = {}, {}, {}
        for unit in units:
            ux, uy = unit.get("x"), unit.get("y")
            if ux is None or uy is None:
                continue
            key = (unit["nr"], unit["owner"], unit["type"])
            here = (ux, uy)
            if unit.get("halts"):
                stands = here, unit["goes"]
                since, before = self.halts.get(key, (tick, stands)) if known else (tick, stands)
                halts[key] = since if stands == before else tick, stands
            steps = self.trail.get(key, []) if known else []
            if steps and math.dist(here, steps[-1][1]) > FASTEST * span:
                steps = []  # the slot has changed hands
            steps = steps + [(tick, here)]
            while len(steps) > 2 and tick - steps[1][0] >= LOOK_BACK:
                steps = steps[1:]
            trail[key] = steps
            if len(steps) < 2:
                continue
            since, before = steps[0]
            here_since = tick
            for then, tile in reversed(steps):
                if tile != here:
                    break
                here_since = then
            if (tick - here_since) * STANDS >= 1:
                moves[unit["nr"]] = (0.0, 0.0)
            else:
                moves[unit["nr"]] = tuple(
                    (here[axis] - before[axis]) / (tick - since) for axis in (0, 1)
                )
        self.tick, self.trail, self.moves, self.halts = tick, trail, moves, halts
        self.stuck = {key[0] for key, (since, _) in halts.items() if (tick - since) * STANDS >= 1}
        return moves


def pace(move):
    """Tiles a tick."""
    return math.hypot(*move)


def walks(move):
    """Whether a unit with this move walks; False for one that stands and for one nothing is known of."""
    return move is not None and pace(move) > STANDS


def bands(units, moves=None, link=GROUP):
    """The units in bands, the largest first: units of one owner that stand in a chain at most `link` tiles apart.
    Each band: {"owner", "units": [numbers], "kinds": {type: how many}, "centre": the mean of their tiles, "tiles":
    {number: tile}, "move": the mean move of its members she knows the move of, or None while she knows it of fewer
    than half of them}."""
    left = {unit["nr"]: unit for unit in units}
    if not left:
        return []
    moves = moves or {}
    found = []

    if link < 0:
        for unit in left.values():
            nr = unit["nr"]
            found.append(
                {
                    "owner": unit["owner"],
                    "units": [nr],
                    "kinds": {unit["type"]: 1},
                    "centre": (float(unit["x"]), float(unit["y"])),
                    "tiles": {nr: (unit["x"], unit["y"])},
                    "move": tuple(float(v) for v in moves[nr]) if nr in moves else None,
                }
            )
        return sorted(
            found, key=lambda band: (-len(band["units"]), band["owner"], band["units"][0])
        )

    cell_size = max(1, math.ceil(link)) if link > 0 else 1
    same_cell_always_near = link > 0 and cell_size <= link
    buckets = {}
    for unit in left.values():
        cx = int(unit["x"] // cell_size)
        cy = int(unit["y"] // cell_size)
        owner_buckets = buckets.get(unit["owner"])
        if owner_buckets is None:
            owner_buckets = {}
            buckets[unit["owner"]] = owner_buckets
        key = (cx, cy)
        bucket = owner_buckets.get(key)
        if bucket is None:
            owner_buckets[key] = [unit]
        else:
            bucket.append(unit)

    order = list(left.values())
    for first in order:
        nr0 = first["nr"]
        if nr0 not in left:
            continue
        del left[nr0]
        owner = first["owner"]
        owner_buckets = buckets[owner]
        members = [first]
        edge = [first]
        while edge:
            unit = edge.pop()
            ux, uy = unit["x"], unit["y"]
            cx = int(ux // cell_size)
            cy = int(uy // cell_size)
            for nx in (cx - 1, cx, cx + 1):
                for ny in (cy - 1, cy, cy + 1):
                    key = (nx, ny)
                    cell_units = owner_buckets.get(key)
                    if not cell_units:
                        continue
                    if same_cell_always_near and nx == cx and ny == cy:
                        del owner_buckets[key]
                        for other in cell_units:
                            onr = other["nr"]
                            if onr in left:
                                del left[onr]
                                members.append(other)
                                edge.append(other)
                    else:
                        rem = None
                        for other in cell_units:
                            onr = other["nr"]
                            if onr not in left:
                                continue
                            if abs(other["x"] - ux) <= link and abs(other["y"] - uy) <= link:
                                del left[onr]
                                members.append(other)
                                edge.append(other)
                            else:
                                if rem is None:
                                    rem = [other]
                                else:
                                    rem.append(other)
                        if rem is None:
                            del owner_buckets[key]
                        else:
                            owner_buckets[key] = rem

        kinds = {}
        sx = 0
        sy = 0
        tiles = {}
        seen_x = 0.0
        seen_y = 0.0
        seen_n = 0
        unit_nrs = []
        for unit in members:
            nr = unit["nr"]
            unit_nrs.append(nr)
            kind = unit["type"]
            kinds[kind] = kinds.get(kind, 0) + 1
            x, y = unit["x"], unit["y"]
            sx += x
            sy += y
            tiles[nr] = (x, y)
            mv = moves.get(nr)
            if mv is not None:
                seen_x += mv[0]
                seen_y += mv[1]
                seen_n += 1
        unit_nrs.sort()
        count = len(members)
        move = (seen_x / seen_n, seen_y / seen_n) if seen_n and 2 * seen_n >= count else None
        found.append(
            {
                "owner": owner,
                "units": unit_nrs,
                "kinds": kinds,
                "centre": (sx / count, sy / count),
                "tiles": tiles,
                "move": move,
            }
        )
    return sorted(found, key=lambda band: (-len(band["units"]), band["owner"], band["units"][0]))


def approach(centre, move, point, within):
    """(ticks until something that goes on as it goes is within `within` tiles of `point`, how near to it its course
    leads) - or None when it stands, when nothing is known of how it moves, or when its course does not lead that
    near. 0 ticks for something that is that near already. Distances are straight ones."""
    if not walks(move):
        return None
    off = (centre[0] - point[0], centre[1] - point[1])
    speed = pace(move)
    # the time at which the course is nearest to the point; a course that leads away is nearest now
    nearest_at = max(0.0, -(off[0] * move[0] + off[1] * move[1]) / (speed * speed))
    nearest = math.hypot(off[0] + move[0] * nearest_at, off[1] + move[1] * nearest_at)
    if nearest > within:
        return None
    if math.hypot(*off) <= within:
        return 0.0, nearest
    return nearest_at - math.sqrt(within * within - nearest * nearest) / speed, nearest


def heads_for(band, places, within):
    """The place a band is heading for: of `places` ({name: tile}) one whose keep its course leads towards and comes
    within `within` tiles of - (name, ticks until it is that near, how near its course leads). Of several the first
    one its course leads into (within STRIKES tiles of its keep: that near it goes for whoever stands there), and
    only when it leads into none the one it passes nearest. None for a band that stands, one nothing is known of,
    and one whose course leads to none of them.
    Until 25.12.2026, 16:30, the one the course leads nearest to, however far behind the others it lay: an army 506
    ticks from her keep whose course led 16 tiles past it and on into her ally's castle was "his", also while it
    stood at her keep (the seventh checker's U3)."""
    found = []
    for name, tile in places.items():
        there = approach(band["centre"], band["move"], tile, within)
        if there is None:
            continue
        way = [tile[axis] - band["centre"][axis] for axis in (0, 1)]
        if way[0] * band["move"][0] + way[1] * band["move"][1] <= 0:
            continue  # it walks away from there
        ticks, nearest = there
        into = nearest <= STRIKES
        found.append((not into, ticks if into else nearest, str(name), (name, ticks, nearest)))
    return min(found)[3] if found else None


def under_fire(tile, shooters, margin=0):
    """How many of the shooters reach a tile - `shooters`: [(tile, range)], as her picture names the enemy shooters
    she sees. `margin`: tiles around the tile that count too."""
    return sum(1 for at, reach in shooters if math.dist(tile, at) <= reach + margin)


def beside(point, start, goal):
    """How far a point lies from the straight line between two tiles."""
    along = (goal[0] - start[0], goal[1] - start[1])
    square = along[0] * along[0] + along[1] * along[1]
    share = 0.0
    if square:
        share = ((point[0] - start[0]) * along[0] + (point[1] - start[1]) * along[1]) / square
        share = min(1.0, max(0.0, share))
    return math.dist(point, (start[0] + along[0] * share, start[1] + along[1] * share))


def exposed(start, goal, shooters, margin=MARGIN):
    """(how many tiles of the straight way from `start` to `goal` an enemy shooter reaches, how far along that way
    the first of them lies - None when none does, the most shooters that reach one tile of it). The way is the
    straight line with `margin` tiles to either side: the game's own way she does not read yet (the head of this
    file). 0 tiles for a way no shooter reaches."""
    sx, sy = start
    gx, gy = goal
    ax, ay = gx - sx, gy - sy
    length = max(abs(ax), abs(ay))
    if not shooters:
        return 0, None, 0
    square = ax * ax + ay * ay
    inv_sq = 1.0 / square if square else 0.0
    min_x = sx if sx <= gx else gx
    max_x = gx if sx <= gx else sx
    min_y = sy if sy <= gy else gy
    max_y = gy if sy <= gy else sy
    # only those who reach the straight line at all are asked tile by tile
    near_shooters = []
    for one in shooters:
        (px, py), reach = one
        rm = reach + margin
        if px < min_x - rm or px > max_x + rm or py < min_y - rm or py > max_y + rm:
            continue
        if square:
            share = ((px - sx) * ax + (py - sy) * ay) * inv_sq
            if share <= 0.0:
                dx, dy = px - sx, py - sy
            elif share >= 1.0:
                dx, dy = px - gx, py - gy
            else:
                dx = px - (sx + ax * share)
                dy = py - (sy + ay * share)
        else:
            dx, dy = px - sx, py - sy
        if dx * dx + dy * dy <= rm * rm:
            near_shooters.append((px, py, rm * rm))
    if not near_shooters:
        return 0, None, 0
    reached, first, most = 0, None, 0
    inv_len = 1.0 / length if length else 0.0
    for step in range(length + 1):
        share = step * inv_len
        tx = sx + ax * share
        ty = sy + ay * share
        hit = 0
        for px, py, rm2 in near_shooters:
            dx = tx - px
            dy = ty - py
            if dx * dx + dy * dy <= rm2:
                hit += 1
        if hit:
            reached += 1
            if hit > most:
                most = hit
            if first is None:
                first = step
    return reached, first, most
