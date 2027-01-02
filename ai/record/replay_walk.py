"""Replay a foot approach on a frozen recorded castle, using the strike's live order logic.

This measures moves and garrison pressure in an isolated scenario. It does not run the game,
simulate its economy, or predict combat against the castle as a whole.
"""

import argparse
import gzip
import json
import math
import sys
from dataclasses import dataclass, field
from types import SimpleNamespace

import stage  # imported as a script, as in fates.py

strike = stage._load("brain", "strike")
combat_model = stage._load("record", "replay_combat")
cover, ways = stage.roads.cover, stage.ways
ASSASSIN, FULL = strike.ASSASSIN, strike.FULL  # source: ai/brain/assassin.py
THROW_PERIOD = 143  # source: project handoff, nominal throw interval for this replay
THROW_DAMAGE = 50  # source: shc-lexicon spread_rules.json, vanilla fire-thrower ground damage
SPREAD_HEIGHT = (
    24  # source: shc-lexicon spread_rules.json, maximum difference between two spread tiles
)
SIDES = ((-1, 0), (1, 0), (0, 1), (0, -1))  # source: UpdateFireEntity neighbour order
LOOK = 24  # source: fixed replay parameter, ticks between observations
MEN = 12  # source: fixed route comparison scenario


@dataclass
class Walker:
    tile: tuple
    health: int
    starts: int
    route: object = None
    sent: int = 0
    arrived: int | None = None
    died: int | None = None
    goal: tuple | None = None
    track: list = field(default_factory=list)
    orders: list = field(default_factory=list)
    damage_by: dict = field(default_factory=dict)
    fatal_hit: tuple | None = None

    def hit(self, tick, cause, source, loss):
        used = min(self.health, loss)
        if not used:
            return
        by = self.damage_by.setdefault(cause, {})
        by[source] = by.get(source, 0) + used
        self.health -= used
        if not self.health:
            self.died = tick
            self.fatal_hit = cause, source


@dataclass(frozen=True)
class FireTiming:
    phase: int = (
        0  # source: replay assumption, first throw delayed by this many ticks after contact
    )
    flight: int = 12  # source: replay assumption, fixed projectile flight time
    lifetime: int = (
        160  # source: replay assumption, sensitivity can be checked with other durations
    )
    spread: int = 4  # source: replay assumption, ticks between igniting consecutive neighbours


class Throws:
    """Stationary, visible fire throwers. Incoming fire is independent of the planner's area costs."""

    def __init__(self, scene, timing):
        self.map, self.lines = scene.map, scene.lines
        self.timing = timing
        self.launches = []
        self.pending = {}
        self.until = {}
        self.throwers = [
            (nr, ways.tile_of(cell), None)
            for nr, cell, kind in scene.shooters
            if kind == cover.FIRE_THROWER
        ]
        self.sight = {}

    def _sees(self, start, target):
        key = start, target
        if key not in self.sight:
            self.sight[key] = math.dist(start, target) <= cover.THROW_REACH and self.lines.open(
                ways.cell(start), ways.cell(target)
            )
        return self.sight[key]

    def _ignite(self, when, ground):
        cell = ways.cell(ground)
        if ways.on_map(ground) and not self.map.logic[cell] & cover.FIREPROOF:
            self.pending.setdefault(when, []).append(ground)

    def advance(self, tick, targets, guards=None):
        for index, (nr, start, next_throw) in enumerate(self.throwers):
            if guards is not None and nr in guards and not guards[nr].health:
                continue
            if next_throw is not None and tick < next_throw:
                continue
            tile = min(
                (target for target in targets if self._sees(start, target)),
                key=lambda goal: (math.dist(start, goal), goal),
                default=None,
            )
            if tile is None:
                continue
            if next_throw is None and self.timing.phase:
                self.throwers[index] = (nr, start, tick + self.timing.phase)
                continue
            self.throwers[index] = (nr, start, tick + THROW_PERIOD)
            landing = tick + self.timing.flight
            self.launches.append((tick, start, tile, landing))
            self._ignite(landing, tile)
            # Controlled centre impact and first ring. The game also randomizes the impact offset.
            for step, (dx, dy) in enumerate(SIDES, 1):
                there = tile[0] + dx, tile[1] + dy
                if (
                    ways.on_map(there)
                    and abs(self.map.height[ways.cell(tile)] - self.map.height[ways.cell(there)])
                    < SPREAD_HEIGHT
                ):
                    self._ignite(landing + step * self.timing.spread, there)

        for tile in self.pending.pop(tick, ()):
            self.until[tile] = tick + self.timing.lifetime

    def damage(self, tile, tick):
        return THROW_DAMAGE if tick < self.until.get(tile, 0) else 0


def plan(scene, start, goal, center, men):
    price = strike.PRICE * men
    radius = max(ways.apart(start, center), ways.apart(goal, center)) + cover.STAGE
    tree = scene.tree(start, price, [[goal]], within=(center, radius), men=men)
    if tree.cost(goal) is None:
        raise ValueError(f"No planned foot approach from {start} to {goal}.")
    tiles = tree.way(goal)
    if (tiles[0], tiles[-1]) != (start, goal):
        raise ValueError("The chosen endpoints do not lie on a walkable tile.")
    return tiles


def replay(
    scene, route, *, men=MEN, health=FULL, look=LOOK, gap=0, timing=None, combat=None, limit
):
    """Run the actual strike order function; the map's timed path implements each resulting order."""
    start, target = route[0], route[-1]
    controller = strike.Strikes()
    stations = controller._in(scene, route, men)
    enemy, target_id = 2, 1  # source: synthetic fixed target IDs, no unit on the save is modified
    squad = SimpleNamespace(enemy=enemy, storm=None)
    walkers = {
        index: Walker(start, health, index * gap, track=[(0, start)]) for index in range(men)
    }
    for nr in walkers:
        controller._send(nr, ("lord", target_id), stations, route)

    flames = Throws(scene, timing or FireTiming())
    fire = combat is None or combat.mode == "all"

    def scene_at():
        return scene

    active = dict(walkers)
    for tick in range(limit + 1):
        for nr, walker in list(active.items()):
            if walker.route is not None:
                tile = walker.route.at(tick - walker.sent)
                if walker.tile != tile:
                    walker.tile = tile
                    walker.track.append((tick, tile))
            if walker.tile == target:
                walker.arrived = tick
                del active[nr]
        if not active:
            break

        if fire:
            flames.advance(
                tick,
                {walker.tile for walker in active.values()},
                combat.guards if combat else None,
            )
        hits = combat.damage(active) if combat else {}
        for nr, walker in list(active.items()):
            for cause, source, loss in hits.get(nr, ()):
                walker.hit(tick, cause, source, loss)
            if fire:
                walker.hit(tick, "ground_fire", None, flames.damage(walker.tile, tick))
            if walker.died is not None:
                del active[nr]

        if tick % look:
            continue
        view = {
            "positions": {nr: walker.tile for nr, walker in active.items()},
            "lord_tiles": {enemy: target},
            "scene": scene_at,
            "tick": tick,
        }
        for nr, walker in active.items():
            if tick < walker.starts:
                continue
            verb, aim, reason = controller._step(view, nr, squad)
            order = (verb, aim)
            if order == walker.goal:
                continue
            walker.goal, walker.sent = order, tick
            walker.route = (
                scene.way(ASSASSIN, walker.tile, aim)
                if verb == "move"
                else scene.led(walker.tile, target)
            )
            walker.orders.append((tick, verb, aim, reason, walker.route is not None))

    return {
        "planned": route,
        "stations": stations,
        "throws": flames.launches,
        "arrived": sum(walker.arrived is not None for walker in walkers.values()),
        "dead": sum(walker.died is not None for walker in walkers.values()),
        "unfinished": len(active),
        "units": {
            nr: {
                "walk": walker.track,
                "orders": walker.orders,
                "arrived": walker.arrived,
                "died": walker.died,
                "health": walker.health,
                "cause": walker.fatal_hit[0] if walker.fatal_hit else None,
                "fatal_source": walker.fatal_hit[1] if walker.fatal_hit else None,
                "damage_by": walker.damage_by,
            }
            for nr, walker in walkers.items()
        },
        "defender_damage": dict(combat.losses) if combat else {},
        "defender_dead": [nr for nr, man in combat.guards.items() if not man.health]
        if combat
        else [],
    }


def _tile(text):
    x, y = map(int, text.split(","))
    return x, y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", help="Plain or gzip-compressed track with the recorded terrain")
    parser.add_argument("--tick", type=int, required=True)
    parser.add_argument("--team", type=int, nargs="+", required=True)
    for name in ("start", "goal", "center"):
        parser.add_argument("--" + name, type=_tile, required=True)
    parser.add_argument("--men", type=int, default=MEN)
    parser.add_argument("--health", type=int, default=FULL)
    parser.add_argument("--look", type=int, default=LOOK)
    parser.add_argument("--gap", type=int, default=0)
    parser.add_argument("--phase", type=int, default=0)
    parser.add_argument("--combat", choices=combat_model.MODES, default="fire")
    parser.add_argument(
        "--arrow-phase",
        type=float,
        default=0.0,
        help="Fraction of the first hit charged at contact",
    )
    parser.add_argument("--lifetime", type=int, default=FireTiming.lifetime)
    parser.add_argument("--limit", type=int, required=True)
    args = parser.parse_args()
    if (
        min(args.men, args.health, args.look, args.lifetime, args.limit) <= 0
        or min(args.gap, args.phase) < 0
        or not 0 <= args.arrow_phase < 1
    ):
        parser.error(
            "Men, health, look, lifetime and limit must be positive. Gap and phase must be nonnegative. "
            "Arrow phase must be in [0, 1)."
        )
    reader = gzip.open if args.track.endswith(".gz") else open
    with reader(args.track, "rt", encoding="ascii") as source:
        track = stage.track.Track([source.read()])
    scene = stage.Stage(track, args.team).scene(args.tick, [args.start, args.goal, args.center])
    if scene is None:
        parser.error("The track does not contain a recorded map.")
    try:
        route = plan(scene, args.start, args.goal, args.center, args.men)
    except ValueError as error:
        parser.error(str(error))
    combat = None
    if args.combat != "fire":
        defenders = combat_model.garrison(track, args.tick, args.team)
        combat = combat_model.ApproachCombat(scene, defenders, args.combat, args.arrow_phase)
    print(
        json.dumps(
            replay(
                scene,
                route,
                men=args.men,
                health=args.health,
                look=args.look,
                gap=args.gap,
                timing=FireTiming(phase=args.phase, lifetime=args.lifetime),
                combat=combat,
                limit=args.limit,
            )
        )
    )


if __name__ == "__main__":
    sys.exit(main())
