"""SamurAI's watch: what she remembers of the units on the map from one view to the next.

Daniel 25.12.2026: "[his words, kept local]"

Until that day her picture of a match (situation.py) was built anew at every view and knew only where everybody
stood. Whether an army "comes at her" was a question of place - of all keeps hers is the nearest to it -, and where her
own men were sent was judged by the tile they were sent to alone.

This file adds what two views tell together:
  how a unit moves        from where it stood at her view before: tiles a tick, in x and in y (Watch.look)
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

import math

GROUP = 8  # source: the PC's overview of a match (src/selfaware/services/uebersicht.py: a formation is a chain of
# units at most 8 tiles apart). Not measured in the base game - Daniel's to decide
MEMORY = 400  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: ticks. Where a unit stood
# longer ago than this says nothing about how it moves now. Her views lay 20 to 120 ticks apart in team probe 38
FASTEST = 0.25  # source: own choice SAI 25.12.2026 - tiles a tick. The fastest unit measured walks a tile in 10.6
# ticks (the PC's notes, S119: knight and horse archer, Team-Liga); the game gives a unit's slot in its list to
# the next unit when it has died, and a "move" faster than this is such a change of hands, not a walk
STANDS = 0.01  # source: own choice SAI 25.12.2026 - tiles a tick. Slower than a tile in 100 ticks is standing: the
# slowest walker measured takes 44 ticks for a tile (Arab swordsmen in the base game, team probe 21)
MARGIN = 6  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: tiles beside a straight way that
# count as the way. The game's way lies beside the straight line where something stands in it; by how much is not
# measured in the base game


class Watch:
    """Where every unit stood at her last view with the list of units, and how each has moved since the view before.
    A watch belongs to one match as it stands: after a load or in a new match a new one is needed."""

    def __init__(self):
        self.tick = None
        self.at = {}  # (number, owner, type) -> the tile it stood at
        self.moves = {}  # number -> (tiles a tick in x, in y) since the view before

    def look(self, tick, units):
        """Take the list of a view - each unit with "nr", "owner", "type", "x", "y" - and return {number: move} for
        every unit that stood in the list of the view before too. A unit is the same one when its slot, its owner
        and its type are the same and it has not moved faster than anybody walks. Nothing is known of how anybody
        moves at her first list, after a list older than MEMORY, and after a tick that is not later than the last."""
        span = None if self.tick is None else tick - self.tick
        known = span is not None and 0 < span <= MEMORY
        now, moves = {}, {}
        for unit in units:
            key = (unit["nr"], unit["owner"], unit["type"])
            here = (unit["x"], unit["y"])
            now[key] = here
            before = self.at.get(key)
            if known and before is not None:
                move = ((here[0] - before[0]) / span, (here[1] - before[1]) / span)
                if math.hypot(*move) <= FASTEST:
                    moves[unit["nr"]] = move
        self.tick, self.at, self.moves = tick, now, moves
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
    moves = moves or {}
    left = {unit["nr"]: unit for unit in units}
    found = []
    while left:
        number, first = next(iter(left.items()))
        del left[number]
        members, edge = [first], [first]
        while edge:
            unit = edge.pop()
            near = [
                other
                for other in left.values()
                if other["owner"] == unit["owner"]
                and max(abs(other["x"] - unit["x"]), abs(other["y"] - unit["y"])) <= link
            ]
            for other in near:
                del left[other["nr"]]
            members += near
            edge += near
        kinds = {}
        for unit in members:
            kinds[unit["type"]] = kinds.get(unit["type"], 0) + 1
        seen = [moves[unit["nr"]] for unit in members if unit["nr"] in moves]
        move = None
        if seen and 2 * len(seen) >= len(members):
            move = tuple(sum(part[axis] for part in seen) / len(seen) for axis in (0, 1))
        found.append(
            {
                "owner": first["owner"],
                "units": sorted(unit["nr"] for unit in members),
                "kinds": kinds,
                "centre": tuple(
                    sum(unit[axis] for unit in members) / len(members) for axis in ("x", "y")
                ),
                "tiles": {unit["nr"]: (unit["x"], unit["y"]) for unit in members},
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
    """The place a band is heading for: of `places` ({name: tile}) the one its course leads nearest to, among those
    it comes within `within` tiles of - (name, ticks until it is that near, how near its course leads). None for a
    band that stands, one nothing is known of, and one whose course leads to none of them."""
    found = []
    for name, tile in places.items():
        there = approach(band["centre"], band["move"], tile, within)
        if there is not None:
            found.append((there[1], there[0], name))
    if not found:
        return None
    nearest, ticks, name = min(found, key=lambda entry: (entry[0], entry[1], str(entry[2])))
    return name, ticks, nearest


def under_fire(tile, shooters, margin=0):
    """How many of the shooters reach a tile - `shooters`: [(tile, range)], as her picture names the enemy shooters
    she sees. `margin`: tiles around the tile that count too."""
    return sum(1 for at, reach in shooters if math.dist(tile, at) <= reach + margin)


def exposed(start, goal, shooters, margin=MARGIN):
    """(how many tiles of the straight way from `start` to `goal` an enemy shooter reaches, how far along that way
    the first of them lies - None when none does, the most shooters that reach one tile of it). The way is the
    straight line with `margin` tiles to either side: the game's own way she does not read yet (the head of this
    file). 0 tiles for a way no shooter reaches."""
    length = max(abs(goal[0] - start[0]), abs(goal[1] - start[1]))
    reached, first, most = 0, None, 0
    for step in range(length + 1):
        share = step / length if length else 0
        tile = tuple(start[axis] + (goal[axis] - start[axis]) * share for axis in (0, 1))
        hit = under_fire(tile, shooters, margin)
        if hit:
            reached += 1
            most = max(most, hit)
            if first is None:
                first = step
    return reached, first, most
