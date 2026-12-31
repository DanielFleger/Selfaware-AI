"""What became of every single one of hers in a recorded match: what he was to do and why, by which way, how he really went, what he did
there, what it took off him and who did that - and, when asked for, whether there was a better way (--ways).

It is the first stage of docs/backlog/abnahme/420.json ("einheitenstatus", "wegvergleich"). It reads what the eye has written of everybody at
every tick (track.py) and what her fighters were at (record.py "intent"). A match before 31.12.2026 has neither: there it goes by the lists of
all units, one every few dozen ticks, and by her orders - a cause is proven then only when no other one could have reached him. All of that is
all-knowing, so this is a developer's measuring tool and nothing of it reaches her while she plays.

    py -3.11 ai/record/fates.py <match_....jsonl.gz> [<fates.jsonl>] [--ways]
"""

import bisect
import collections
import itertools
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage as ground  # noqa: E402

record, book, raid = (
    ground._load(*one) for one in (("record", "record"), ("brain", "book"), ("brain", "raid"))
)
track, units, ways = ground.track, ground.units, ground.ways
with open(os.path.join(HERE, "..", "catalog", "fight.json"), encoding="utf-8") as _file:
    FIGHT = json.load(_file)

LORD, SLINGER, ASSASSIN, THROWER = 55, 72, 73, 76  # source: ai/catalog/fight.json "names"
SHOTS = {
    **{1: "arrow", 7: "bolt", 33: "stone", 8: "oil", 9: "flame", 34: "flame", 37: "flame"},
    **{2: "boulder", 3: "boulder", 4: "boulder", 20: "ballista", 23: "cow"},
}  # source: OpenSHC EntityType.hpp
STONE = 500  # source: shc-lexicon units.json, DAT_STONE_DAMAGE of every soldier
FLAME, BLAZE = (
    50,
    100,
)  # source: shc-lexicon army_rules.json - a fire thrower's flame, a tile that burns; health a tick
STEPS = range(
    75, 126, 5
)  # source: shc-lexicon fear_factor.json "Combat" - per cent, level -5 to +5
BLOW = 2  # source: ai/record/memory.py BLOW, tiles
BESIDE = 6  # source: own choice SAI 31.12.2026, tiles from a burning house's corner - the largest house she meets is 6 wide or less
THERE = (
    3  # source: own choice SAI 31.12.2026, tiles - so near to where he was sent he has got there
)
STOOD = 64  # source: own choice SAI 31.12.2026, ticks - four tiles of an assassin's pace: who has not left his tile for so long stands
BLINK = 20  # source: ai/eye/eye.lua HOUSES and at most some 400 houses - after so many ticks the eye has seen a house again
PRICE = 5.0  # source: ai/brain/strike.py PRICE - the health a tick is worth on a way
DOES = {
    **{
        101: "walks",
        105: "walks",
        106: "strikes",
        107: "strikes",
        123: "aims",
        124: "digs",
        125: "fills",
    },
    **dict.fromkeys((126, 127, 128, 129), "climbs"),
}  # source: UnitState.hpp


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def from_lists(snapshots):
    """The track of a match of which only the lists of all units and buildings are left, in the eye's own lines. The lists tell neither who
    struck somebody nor the mark of a unit: whoever is missing once, or is of another kind, is somebody else."""
    was, stood, marks, text = {}, {}, itertools.count(1), []
    for snapshot in snapshots:
        if not text:
            text.append("begin 0 %d" % snapshot["tick"])
        text.append("t %d" % snapshot["tick"])
        now = set()
        for one in _rows(snapshot["units"]):
            nr, at = one["number"], (one["x"], one["y"])
            now.add(nr)
            to = one.get("walk_x", at[0]), one.get("walk_y", at[1])
            does = [
                one.get(name, 0)
                for name in (
                    "target_kind",
                    "target_unit",
                    "target_uid",
                    "target_building",
                    "melee_target",
                )
            ]
            is_now = {
                "is": (one["owner"], one["type"]),
                "j": at,
                "h": max(0, one["health"]),
                "g": to,
                "a": one["state"],
                "o": tuple(does),
            }
            old = was.get(nr)
            if old is None or old["is"] != is_now["is"]:
                if old is not None:
                    text.append("x %d" % nr)
                text.append(
                    "n %d %d %d %d %d %d %d"
                    % (nr, next(marks), one["owner"], one["type"], *at, is_now["h"])
                )
                old = dict(is_now, g=None, a=None, o=None)
            for word in "jhgao":
                if is_now[word] != old[word]:
                    what = is_now[word]
                    if word == "h":
                        what = what, 0, 0, one.get("melee_attackers", 0), 0
                    text.append(
                        " ".join(
                            [word, str(nr), *map(str, what if isinstance(what, tuple) else [what])]
                        )
                    )
            was[nr] = is_now
        for nr in [nr for nr in was if nr not in now]:
            text.append("x %d" % nr)
            del was[nr]
        now = {}
        for one in _rows(snapshot["buildings"]):
            now[one["number"]] = (
                one.get("uid", 0),
                one["owner"],
                one["type"],
                one["x"],
                one["y"],
                one["health"],
                one["fire"] > 0,
            )
        for nr in [nr for nr, old in stood.items() if now.get(nr, ())[:5] != old[:5]]:
            text.append("v %d" % nr)
            del stood[nr]
        for nr, one in now.items():
            old = stood.get(nr)
            if old is None:
                text.append("b %d %d %d %d %d %d %d" % (nr, *one[:6]))
            elif old[5] != one[5]:
                text.append("d %d %d" % (nr, one[5]))
            if one[6] != (old is not None and old[6]):
                text.append("u %d %d" % (nr, one[6]))
        stood = now
    return "\n".join(text) + "\n"


def _rows(table):
    return [dict(zip(table["columns"], row, strict=True)) for row in table["rows"]]


def as_intent(order):
    """An order of a match without a book, as a line of it."""
    goal = {
        name: order[name] for name in ("to", "target", "building") if order.get(name) is not None
    }
    return dict(order, goal=goal, then=[], way=[], mode=order.get("mode") or order["verb"])


class Match:
    """`told`: everybody in it. `exact`: the eye has written it down tick by tick. `team`: the places on her side."""

    def __init__(self, path):
        self.lines = record.read(path)
        self.place = record.her_place(self.lines)
        teams = {one["place"]: one["team"] for one in self.lines[0]["places"]}
        self.team = {
            place for place, team in teams.items() if team and team == teams[self.place]
        } | {self.place}
        self.told = track.Track(record.tracks(path, self.lines))
        self.exact = self.told.match is not None
        intents = list(record.beside(path, self.lines, "intent"))
        self.looks = []  # the ticks of the lists, when there is nothing else
        if not self.exact:
            snapshots = list(record.snapshots(path, self.lines))
            self.told, self.looks = (
                track.Track([from_lists(snapshots)]),
                [one["tick"] for one in snapshots],
            )
        if not intents:
            orders = [line for line in self.lines if line["kind"] == "order" and line.get("units")]
            intents = [as_intent(line) for line in orders if line.get("answer") == "queued"]
        self.stage = ground.Stage(self.told, self.team)
        self.foes_at = {}
        by_number = collections.defaultdict(list)
        for life in self.told.lives.values():
            by_number[life.number].append(life)
        self.by_number = by_number
        self.intents = collections.defaultdict(list)
        for line in intents:
            for number in line["units"]:
                life = self.who(number, line["tick"])
                if life is not None:
                    self.intents[life].append(line)
        self.landed, self.deeds, self.parts = (collections.defaultdict(list) for _ in range(3))
        for shot in self.told.shots:
            if shot.shooter is not None and shot.down is not None:
                self.landed[shot.shooter].append(shot)
        for life in self.told.lives.values():
            for hit in life.hits:
                if hit.striker is not None:
                    self.deeds[hit.striker].append((hit.tick, life, hit.loss, hit.left <= 0))
        hers = [life for life in self.told.lives.values() if life.owner == self.place]
        for house in self.told.houses:
            went = self.went(house)
            if went is not None and house.owner not in self.team:
                those = [life for life in hers if self._at_it(life, house, went)]
                for life in those:
                    self.parts[life].append((went, house.kind, 1 / len(those)))

    @staticmethod
    def went(house):
        """The tick at which a house was gone or began to burn; None while it stands."""
        return min(
            (
                tick
                for tick in (house.gone, house.burns[0][0] if house.burns else None)
                if tick is not None
            ),
            default=None,
        )

    def _before(self, tick):
        """The list before that tick; of a match written down tick by tick, a tile's walk before."""
        return (
            self.looks[max(0, bisect.bisect_left(self.looks, tick) - 1)]
            if self.looks
            else tick - BLINK
        )

    def _at_it(self, life, house, went):
        """Whether he struck at a house, or was sent at it and stood beside it, when it went or just before."""
        sites = ground.cells_of(house.kind, house.tile, {})
        for tick in (went, self._before(went)):
            if life.there(tick) and min(apart(tile, life.tile(tick)) for tile in sites) <= BLOW:
                task = self.task_at(life, tick)
                if DOES.get((life._at("states", tick) or (0, 0))[1]) == "strikes" or (
                    task and task["goal"].get("building") == house.number
                ):
                    return True
        return False

    def task_at(self, life, tick):
        """The line of what he was to do then, None when nothing."""
        rows = self.intents.get(life, ())
        at = bisect.bisect_right(rows, tick, key=lambda line: line["tick"])
        return rows[at - 1] if at and not rows[at - 1].get("idle") else None

    def who(self, number, tick):
        """Who had this place in the game's list then - or came to it a little later: a recruit has his order before a list shows him."""
        lives = self.by_number.get(number, ())
        there = [life for life in lives if life.there(tick)]
        later = [life for life in lives if life.born > tick]
        return there[-1] if there else min(later, key=lambda life: life.born, default=None)

    # ---- what took his health

    def cause(self, life, hit):
        """(what took it, whether that is proven): the game names who struck him last, the track what came down on him and what burned."""
        if not self.exact:
            return self._could(life, hit.tick, hit.loss)
        if hit.fire == 2:
            return ["flame"], True
        him, here = hit.striker, life.tile(hit.tick)
        if him is not None:
            for shot in self.landed.get(him, ()):
                if abs(shot.down - hit.tick) <= 1 and apart(shot.target, here) <= BLOW:
                    return [SHOTS.get(shot.kind, "shot")], True
            if apart(him.tile(hit.tick), here) <= BLOW:
                return ["blow"], True
        if hit.fire and hit.loss % FLAME == 0:
            return ["flame"], True
        return [], False

    def _could(self, life, tick, loss=None):
        """The same out of two lists: every source that could have reached him between them. One: proven. Several, or none: open. Without
        `loss` it is about his end, of which nobody knows how much the last hit took: only what was too slow or not there is ruled out."""
        before = self._before(tick)
        ticks, near = tick - before, set()
        for then in (before, tick):
            at = life.tile(then)
            for kind, tile in self._foes(then):
                if kind is None:
                    if apart(tile, at) <= BESIDE:
                        near.add("flame")
                    continue
                far = apart(tile, at) - ticks / FIGHT["pace"].get(str(kind), math.inf)
                if far <= FIGHT["reach"].get(str(kind), -math.inf):
                    near.add({SLINGER: "stone", THROWER: "flame"}.get(kind, "arrow"))
                elif far <= BLOW:
                    near.add("blow")
        if loss is None:
            alone = [one for one in near if one != "flame" or life.left(before) <= BLAZE * ticks]
        else:
            alone = [one for one in near if self._fits(one, life.kind, loss, ticks)]
        return sorted(alone or near), len(alone) == 1

    @staticmethod
    def _fits(source, kind, loss, ticks):
        """Whether this source alone can have taken exactly so much off this kind in so many ticks."""
        if source in ("arrow", "stone"):
            hit = FIGHT["arrow"].get(str(kind)) if source == "arrow" else STONE
            return bool(hit) and any(loss * 100 % (hit * step) == 0 for step in STEPS)
        return source != "flame" or (loss % FLAME == 0 and loss <= BLAZE * max(ticks, 1))

    def _foes(self, tick):
        """[(kind, tile)] of her enemies' fighters at a list, and (None, corner) of every house that burned."""
        if tick not in self.foes_at:
            world = self.told.at(tick)
            foes = [
                (kind, tile)
                for _, owner, kind, tile, health, _ in world.units.values()
                if owner
                and owner not in self.team
                and health > 0
                and (kind == LORD or kind in units.UNITS)
            ]
            self.foes_at[tick] = foes + [(None, one[3]) for one in world.houses.values() if one[5]]
        return self.foes_at[tick]

    # ---- one of hers

    def tale(self, life, better=False):
        """The line of one of hers."""
        end = life.fell if life.fell is not None else life.gone
        last = self.told.tick + 1 if end is None else end
        told = [(max(line["tick"], life.born), line) for line in self.intents.get(life, ())]
        found = [
            self._task(
                life, line, begin, min(until, last), until if until <= last else None, better
            )
            for (begin, line), until in zip(
                told, [begin for begin, _ in told[1:]] + [math.inf], strict=False
            )
            if begin <= last and not line.get("idle")
        ]
        fights = next((tick for tick, kind, _ in life.kinds if kind in units.UNITS), None)
        line = {
            "unit": life.number,
            "kind": life.kind,
            "was": life.kinds,
            "born": life.born,
            "gone": end,
        }
        line["cost"] = units.price(life.kind) if life.kind in units.UNITS else 0
        line["end"] = self._end(life)
        line.update(self._lost(life, -1, last))
        line.update(self._did(life, -1, last))
        line["idle"] = (
            0
            if fights is None
            else max(0, last - fights - sum(task["to"] - task["from"] for task in found))
        )
        line["tasks"] = found
        return line

    def _end(self, life):
        """When, where and by whose hand he fell; None for whoever did not."""
        if life.fell is None and (self.exact or life.gone is None):
            return (
                None
                if life.gone is None
                else {
                    "tick": life.gone,
                    "tile": life.tile(life.gone),
                    "by": [],
                    "proven": False,
                    "left": True,
                }
            )
        tick = life.fell if life.fell is not None else life.gone
        hits = [hit for hit in life.hits if hit.tick == tick]
        by, proven = self.cause(life, hits[-1]) if hits else self._could(life, tick)
        end = {"tick": tick, "tile": life.tile(tick), "by": by, "proven": proven}
        him = hits[-1].striker if hits and by != ["flame"] else None
        if him is not None and proven:
            end["striker"] = {
                "unit": him.number,
                "kind": him.kind,
                "tile": him.tile(tick),
                "place": him.owner,
            }
        return end

    def _lost(self, life, begin, until):
        """{"lost": {what took it: health}} after one tick and up to another; "open" is what nobody can prove."""
        lost = collections.Counter()
        for hit in life.hits:
            if begin < hit.tick <= until:
                by, proven = self.cause(life, hit)
                lost[by[0] if proven else "open"] += hit.loss
        return {"lost": dict(lost)}

    def _did(self, life, begin, until):
        """What he did to them in that time: the health he took off her enemies, whom he felled, his part in the houses he was at, and what
        all of that is worth in gold."""
        deeds = [
            deed
            for deed in self.deeds.get(life, ())
            if begin < deed[0] <= until and deed[1].owner not in self.team
        ]
        felled = [victim.kind for _, victim, _, fell in deeds if fell]
        razed = [
            (kind, round(part, 3))
            for tick, kind, part in self.parts.get(life, ())
            if begin < tick <= until + BLINK
        ]
        worth = sum(units.price(kind) for kind in felled if kind in units.UNITS)
        worth += sum(raid.WORTH.get(kind, 0) * part for kind, part in razed)
        return {
            "dealt": sum(deed[2] for deed in deeds),
            "felled": felled,
            "razed": razed,
            "took": round(worth),
        }

    def _task(self, life, line, begin, until, turned, better):
        """One thing he had to do. `turned`: the tick at which he got something else to do, None when it was his last."""
        goal = next(iter(line["goal"].items()), (None, None))
        came = self._came(life, goal, begin, until)
        done = self._done(goal, came, begin, until)
        gone = life.fell if life.fell is not None else life.gone
        fell = turned is None and gone is not None
        walk = [life.tile(begin)] + [tile for tick, tile in life.walk if begin < tick <= until]
        because = line.get("because") or {}
        heard = next((tick for tick, _ in life.goals if begin <= tick <= until), None)
        task = {
            **{
                "from": begin,
                "to": until,
                "mode": line["mode"],
                "reason": because.get("reason"),
                "place": because.get("place"),
            },
            **{
                "goal": line["goal"],
                "then": line["then"],
                "way": line["way"],
                "costs": line.get("costs"),
                "ticks": line.get("ticks"),
            },
            **{"heard": heard, "walked": book.turns(walk), "tiles": len(walk) - 1, "came": came},
            "result": "done" if done else "came" if came is not None else "not reached",
            "ended": "fell" if fell else "match over" if turned is None else "new goal",
            "does": self._does(life, begin, until),
            **self._lost(life, begin - 1, until),
            **self._did(life, begin - 1, until),
        }
        if better and task["lost"]:
            task["better"] = self.better(life, task)
        return task

    def _came(self, life, goal, begin, until):
        """The tick at which he had come to what he was sent at, None when he did not."""
        what, which = goal
        if what in (None, book.AGAINST):
            return None
        near, at = THERE, None
        if what == book.TO:
            at = lambda tick: tuple(which)  # noqa: E731
        elif what == book.TARGET:
            him = self.who(which, begin)
            near = max(BLOW, FIGHT["reach"].get(str(life.kind), 0))
            at = None if him is None else him.tile
        else:
            house = self._house(which, begin)
            if house is not None:
                near = BLOW
                sites = ground.cells_of(house.kind, house.tile, {})
                at = lambda tick: min(sites, key=lambda tile: apart(tile, life.tile(tick)))  # noqa: E731
        if at is None:
            return None
        steps = [begin, *(tick for tick, _ in life.walk if begin < tick <= until)]
        return next(
            (
                tick
                for tick in steps
                if at(tick) and life.tile(tick) and apart(at(tick), life.tile(tick)) <= near
            ),
            None,
        )

    def _house(self, number, tick):
        return next(
            (one for one in self.told.houses if one.number == number and one.there(tick)), None
        )

    def _done(self, goal, came, begin, until):
        what, which = goal
        if what == book.TARGET:
            him = self.who(which, begin)
            fell = him and (him.fell if him.fell is not None else None if self.exact else him.gone)
            return fell is not None and begin <= fell <= until + BLINK
        if what == book.BUILDING:
            houses = [one for one in self.told.houses if one.number == which and one.there(begin)]
            return any(
                (went := self.went(one)) is not None and begin <= went <= until + BLINK
                for one in houses
            )
        return what == book.TO and came is not None

    @staticmethod
    def _does(life, begin, until):
        """{what he did: for how many ticks}, by the state the game had him in."""
        rows = [(begin, None), *((tick, state) for tick, state in life.states if tick < until)]
        found = collections.Counter()
        for (tick, state), end in zip(rows, [row[0] for row in rows[1:]] + [until], strict=True):
            ticks = end - max(tick, begin)
            if ticks > 0:
                found[DOES.get(state, "stands")] += ticks
        return dict(found)

    # ---- the way he should have gone

    def better(self, life, task):
        """What he lost on this task held against what he could have done, with every enemy where he really stood: of what he lost on the
        march the best way to where he was going, of what he lost where he stood the nearest tile on which nobody would have hit him."""
        begin, until = task["from"], task["to"]
        stood, went = [], []
        for hit in life.hits:
            if begin <= hit.tick <= until:
                here = life._at("walk", hit.tick)
                (stood if hit.tick - here[0] > STOOD or task["tiles"] == 0 else went).append(hit)
        found = {}
        if went:
            found["marching"] = self._other_way(life, task, sum(hit.loss for hit in went))
        if stood:
            found["standing"] = self._other_tile(life, stood)
        return found

    def _danger(self, life, tick, around):
        scene = self.stage.scene(tick, around)
        return scene, scene and (scene if life.kind == ASSASSIN else scene.seen_by_all())

    def _other_way(self, life, task, lost):
        begin, here = task["from"], life.tile(task["from"])
        way = book.between(task["way"])
        steps = [apart(*two) for two in itertools.pairwise(way)]
        his = way if steps and max(steps) == 1 else book.between(task["walked"])
        goal, pace = (
            his[-1],
            FIGHT["pace"].get(str(life.kind), 16),
        )  # source: ai/brain/assassin.py PACE
        scene, danger = self._danger(life, begin, [here, goal])
        told = {"tick": begin, "lost": lost, "had": life.left(begin)}
        if scene is None or here == goal:
            return dict(told, verdict="open")

        def takes(tiles):
            return round(pace * math.fsum(map(danger.harm, tiles[1:])))

        harm = None if danger is scene else danger.at
        best = scene.home(here, goal, PRICE, harm)
        if not best and life.kind == ASSASSIN:
            tree = scene.tree(here, PRICE, [[goal]], climbs=True)
            best = tree.way(goal) if tree.cost(goal) is not None else []
        told.update(his=takes(his), tiles=len(his) - 1)
        if not best:
            return dict(told, verdict="no way there")
        told.update(best=takes(best), best_tiles=len(best) - 1, way=book.turns(best))
        if told["best"] >= told["had"]:
            return dict(told, verdict="not to go at all")
        return dict(
            told,
            verdict="another way" if told["best"] * 2 <= told["his"] else "this way, but not then",
        )

    def _other_tile(self, life, hits):
        tick, here = hits[0].tick, life.tile(hits[0].tick)
        scene, danger = self._danger(life, tick, [here])
        told = {
            "tick": tick,
            "tile": here,
            "lost": sum(hit.loss for hit in hits),
            "had": life.left(tick) + hits[0].loss,
        }
        if scene is None:
            return dict(told, verdict="open")
        out = scene.out(here, PRICE)
        pace = FIGHT["pace"].get(str(life.kind), 16)  # source: ai/brain/assassin.py PACE
        costs = round(pace * math.fsum(map(danger.harm, out[1:])))
        told.update(away=len(out) - 1, safe=out[-1], costs=costs)
        if len(out) < 2:
            return dict(told, verdict="nobody was to be seen there")
        return dict(told, verdict="to leave" if costs < told["had"] else "too late to leave")


def fates(path, better=False):
    """The lines of everybody of hers in the record at `path`, in the order they came."""
    match = Match(path)
    hers = [life for life in match.told.lives.values() if life.owner == match.place]
    return match, [
        match.tale(life, better) for life in sorted(hers, key=lambda life: (life.born, life.number))
    ]


def table(lines):
    """What each of her purposes cost and brought: {(mode, reason): Counter}."""
    found = collections.defaultdict(collections.Counter)
    for line in lines:
        whole = max(1, line["cost"])
        for task in line["tasks"]:
            row = found[task["mode"], task["reason"]]
            fell = task["ended"] == "fell"
            row.update(
                {
                    "tasks": 1,
                    task["result"]: 1,
                    "fell": fell,
                    "gold lost": whole if fell else 0,
                    "gold taken": task["took"],
                }
            )
            row.update(
                {"ticks": task["to"] - task["from"], "health lost": sum(task["lost"].values())}
            )
    return found


def main(argv):
    files = [one for one in argv if not one.startswith("--")]
    match, found = fates(files[0], "--ways" in argv)
    if files[1:]:
        with open(files[1], "w", encoding="utf-8", newline="\n") as file:
            file.writelines(json.dumps(line) + "\n" for line in found)
    fighters = [line for line in found if line["kind"] in units.UNITS]
    fallen = [line for line in fighters if line["end"] and not line["end"].get("left")]
    print(
        "written by",
        "the eye, tick by tick" if match.exact else "lists only: %d of them" % len(match.looks),
    )
    print("hers %d, fighters %d, fallen %d" % (len(found), len(fighters), len(fallen)))
    print("fallen by kind", dict(collections.Counter(line["kind"] for line in fallen)))
    took = collections.Counter()
    for line in fighters:
        took.update(line["lost"])
    whole = sum(took.values()) or 1
    print("health lost by", {one: round(lost / whole, 3) for one, lost in took.most_common()})
    ends = collections.Counter(
        line["end"]["by"][0] if line["end"]["proven"] else "open: " + "/".join(line["end"]["by"])
        for line in fallen
    )
    print("what ended them", dict(ends.most_common()))
    print("ticks without anything to do", sum(line["idle"] for line in fighters))
    for (mode, reason), row in sorted(
        table(fighters).items(), key=lambda one: -one[1]["gold lost"]
    ):
        print("%-10s %-18s" % (mode, reason), dict(row))
    verdicts = collections.Counter(
        (how, one["verdict"])
        for line in fallen
        for task in line["tasks"][-1:]
        for how, one in task.get("better", {}).items()
    )
    if verdicts:
        print("the last thing the fallen were at:", dict(verdicts.most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
