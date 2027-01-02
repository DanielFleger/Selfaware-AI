"""The lives of everybody in a match: from the first tick to the last, who was where, what he did, why, and who made him do it.

    lives = Lives()
    line = lives.take(scene, view)      once for every new view; None when nothing has changed
    lives.units[uid]                    one life: when born, every tile he was on, every change of what he did, who killed him
    lives.told(uid)                     the same in words, one entry for each thing he did
    lives.when(uid, tick)               where he was then and what he did
    Lives.read(path)                    a match that was written down

What `take` gives back is a line of the match's file: only what is different from the view before. A match is all its lines one after
the other, and the page (scene.html) makes every moment of it out of the same lines. So there is one way to tell a match, whether it
runs right now or was played long ago. The letters of a line stand in LINE.

Why somebody does something is worked out here, at the moment it happens (causes.py), and goes into the line where that reason comes up
for the first time. So the file still tells the truth about a match when a rule of the brain has been changed since.
"""

import contextlib
import gzip
import io
import json
import os
import shutil
import threading
import time
from array import array
from bisect import bisect_right
from itertools import groupby

try:
    from ai.eye import causes as reasons
    from ai.eye import harm as harms
    from ai.eye import scene as scenes
except ImportError:  # loaded by its path, with this folder on the search path (eye_page.py)
    import causes as reasons
    import harm as harms
    import scene as scenes

LINE = {
    "t": "the tick",
    "w": "{key: meaning} of every key of 's' that comes up for the first time; the key is kind|state|walks|reason|band",
    "f": "{kind|state|state after it: [functions of the game that can have done it]}, also only the first time",
    "n": "[[number, uid, owner, kind, tile, health, full health]] of the units that are new",
    "k": "[[number, owner, kind, full health]] of the units that have become something else: a peasant who was employed or recruited",
    "m": "[number, tile, number, tile ...] of the units that are on another tile; a tile is y * 400 + x",
    "h": "[number, health ...] of the units whose health is another one",
    "d": "[[number, loss, how, uid, place, kind, aimed at, how many can have been it, whether that is sure]] of the units that have lost "
    "health since the line before: who hurt them (harm.py Harm)",
    "s": "[[number, key, aim, load]] of the units that do something else or do it somewhere else",
    "V": "[[number, terrain, building height, graphics offset, submerged, draw order, hidden, campfire frame or 0]] when appearance changes",
    "g": "[number, killer, number, killer ...] of the units that are gone; the killer by uid, 0 where the game names nobody",
    "N": "[[number, uid, owner, kind, tile, width, depth, full health, direction]] of the buildings that are new",
    "S": "[[number, how it fares, health, staff, ware, stock, inn visually active if known]] of the buildings where one of these has changed",
    "D": "the same as 'd' of the buildings that have lost health or were repaired (a loss below 0)",
    "G": "[number ...] of the buildings that are gone",
    "T": "[[number, uid, kind, tile]] of the trees that are new",
    "U": "[[number, how it fares, logs, growth stage, apple palette]] of the trees where one of these has changed",
    "X": "[number ...] of the trees that are gone",
    "p": "{place: {what: how much}} of the players' numbers that have changed; the wares are g1 to g24, 15 of them is gold",
    "B": "{ground, height}: [value, how often, value, how often ...] over the 400 x 400 tiles, row by row - the map at the first line. What "
    "the ground is stands in scene.py LOOKS; walls and buildings count into the height",
    "L": "[tile, ground, height, tile, ground, height ...] of the tiles where one of these has changed: a wall, a moat, a field",
    "c": "the clock outside the game, seconds since 1970, where it is another second",
    "o": "how many ticks nobody has seen before this line, where it is more than one",
    "M": "{place: mind summary} of the seats whose declarative mind intent or blocked gates changed",
    "R": "[[number, status, reason, verb, tick, adjusted, uid]] of the units whose hand dispatch or refusal outcome changed",
}
UNIT = (
    "uid",
    "owner",
    "unitType",
    "tile",
    "x",
    "y",
    "health",
    "maxHealth",
    "state",
    "movementStatus",
)
UNIT += ("dying", "requestedDestinationX", "requestedDestinationY", "resourceToDeposit")
UNIT += ("attackedUnitID", "aiUnitBehaviourType", "workplaceBuildingTilePosition")
UNIT += (
    "terrainOrClimbHeight",
    "loweredViewHeightOffset",
    "buildingHeight",
    "offsetGraphicsHeight",
    "negativeHeight",
    "renderBatchMode",
    "isHidden",
    "gfxNumber",
)
BUILDING = ("uid", "owner", "buildingType", "x", "y", "maxHealth", "currentHealth")
BUILDING += ("currentEmployeeCount", "currentStoredResourceType", "currentNumberOfResource")
BUILDING += (
    "buildingTypeBasedEmployeeCount",
    "fireDuration",
    "sleeping",
    "hasAccessToKeep",
    "buildingVariation",
    "buildingIsVisuallyActive",
)
PLAYER = ("popularity", "population", "housing", "army", "tax_level", "rations", "fear_level")


def runs(layer):
    """[value, how often, value, how often ...]"""
    return [one for value, same in groupby(layer) for one in (value, sum(1 for _ in same))]


def spot(x, y):
    return y * scenes.SIZE + x


def meaning(kind, state, walks, reason, band):
    """What a unit of this kind does in this state, in the fixed words and in sentences."""
    name, told = scenes.state_of(kind, state)
    body = told["body"]
    if body in ("stands", "walks"):
        body = "walks" if walks else "stands"
    worker = scenes.GROUP.get(kind) == "worker"
    task = told.get("task")
    if task is None and reason:
        task = scenes.task_word(reason, walks)
    said = reasons.why(kind, name, reason, band, 1)
    return {
        "does": told["de"],
        "state": name,
        "body": body,
        "work": told["work"] if worker else None,
        "task": task,
        "waits": told.get("waits"),
        **said,
    }


class Life:
    """One unit from its first tick to its last. A peasant stays the same one when he becomes a woodcutter or an archer: `been` tells
    [(tick, owner, kind, full health)], and owner, kind and most are what he was last."""

    __slots__ = (
        *("number", "uid", "born", "gone", "killer", "been"),
        *("ticks", "tiles", "health_ticks", "healths", "did", "harms", "hands"),
    )

    def __init__(self, tick, number, uid, owner, kind, tile, health, most):
        self.number, self.uid, self.been = number, uid, [(tick, owner, kind, most)]
        self.born, self.gone, self.killer = tick, None, 0
        self.ticks, self.tiles = array("I", [tick]), array("I", [tile])
        self.health_ticks, self.healths = array("I", [tick]), array("i", [health])
        self.did = []  # [(tick, key, aim, load)]
        self.harms = []  # [(the tick of the line before, tick, loss, Harm)]
        self.hands = []  # [(tick, status, reason, verb, order_tick, adjusted)]

    owner = property(lambda self: self.been[-1][1])
    kind = property(lambda self: self.been[-1][2])
    most = property(lambda self: self.been[-1][3])

    def was(self, tick):
        """(owner, kind, full health) at a tick."""
        return self.been[max(0, bisect_right(self.been, tick, key=lambda one: one[0]) - 1)][1:]

    def tile(self, tick):
        at = self.tiles[max(0, bisect_right(self.ticks, tick) - 1)]
        return at % scenes.SIZE, at // scenes.SIZE

    def health(self, tick):
        return self.healths[max(0, bisect_right(self.health_ticks, tick) - 1)]


class Lives:
    def __init__(self, write=None, clock=None):
        self.write = write  # gets every line as text
        self.clock, self._second = (
            clock,
            None,
        )  # time.time, where the lives are written down as they happen
        self.meanings, self.movers = {}, {}
        self.units, self.buildings, self.trees = {}, {}, {}  # uid -> life
        self.here = {}  # number -> life of the unit that has it now
        self.players = {}  # place -> [(tick, {what: how much})]
        self.minds = {}  # place -> [(tick, mind summary)]
        self.first = self.last = None
        self.missed = 0  # ticks between two lines that nobody has seen
        self._seen, self._built, self._grown, self._owned = {}, {}, {}, {}
        self._mind_seen, self._hand_seen = {}, {}
        self._wood = None  # the records of the trees, as they lay there the last time
        self._land = None  # (number of the land, ground, height), as the map was the last time
        self._struck = {}  # number of somebody who is dying -> the uid of who struck him last

    # ---- from a scene to a line

    def take(self, scene, view=None):
        """What is new in this scene, as a line; None when it is the same moment as before."""
        if self.last is not None and scene.tick <= self.last:
            return None
        line = {"t": scene.tick}
        if self.last is not None and scene.tick - self.last > 1:
            line["o"] = scene.tick - self.last - 1
        kept = (
            self._seen,
            self._built,
            self._grown,
            self._wood,
            self._land,
            dict(self._struck),
            dict(self._mind_seen),
            dict(self._hand_seen),
        )
        try:
            self._units(scene, line, (view or {}).get("players", ()))
            self._buildings(scene, line)
            self._trees(scene, line)
            self._mind_and_hand(scene, line)
            self._ground(scene, line)
            if view:
                self._players(view, line)
        except Exception:  # as if this view had never been there: the next one tells what is new since the last whole line
            (
                self._seen,
                self._built,
                self._grown,
                self._wood,
                self._land,
                self._struck,
                self._mind_seen,
                self._hand_seen,
            ) = kept
            for told, all_told in (
                (line.get("w", ()), self.meanings),
                (line.get("f", ()), self.movers),
            ):
                for key in told:
                    all_told.pop(key, None)
            raise
        if self.clock and (now := int(self.clock())) != self._second:
            line["c"] = self._second = now
        self.add(line)
        return line

    def _units(self, scene, line, players):
        causes, seen, now = reasons.Causes(scene), self._seen, {}
        new, turned, moved, healths, hurt, does, drawing = [], [], [], [], [], [], []
        for nr, *row in scene.units.rows(UNIT):
            uid, owner, kind, _, x, y, health, most, state, moves, dying, to_x, to_y = row[:13]
            load, foe, band, tree = row[13:17]
            terrain, lowered, raised, offset, submerged, batch, hidden, picture = row[17:]
            # UpdatePeasant uses several animation substates within WAITING_AT_CAMPFIRE (type 1, state 8).
            draw = (
                terrain + lowered,
                raised,
                offset,
                submerged,
                batch,
                hidden,
                picture if kind == 1 and state == 8 else 0,
            )
            walks = moves in scenes.WALKING
            # whether anybody tells what her fighters are there for at all is a part of it: without that he is nobody's, not free
            order = scene._order_for(nr, owner) if owner in scene.tasks else reasons.UNTOLD
            # what he does is looked into only when one of these is another one than before: that is what costs time
            to = (to_x, to_y) if walks else None
            if walks and kind in scenes.STROLLS:
                to = scene.goal(nr)
            sign = (state, walks, to, load, foe, band, order, tree)
            tile, being = spot(x, y), (owner, kind, most)
            was = seen.get(nr)
            now[nr] = uid, tile, health, sign, being, draw
            if was is None or was[0] != uid or draw != was[5]:
                drawing.append([nr, *draw])
            if (dying or health <= 0) and nr not in self._struck:
                self._struck[nr] = self._striker(scene, nr)
            if was is None or was[0] != uid:
                new.append([nr, uid, owner, kind, tile, health, most])
                was = None
            else:
                if was[4] != being:
                    turned.append([nr, *being])
                if was[1] != tile:
                    moved += nr, tile
                if was[2] != health:
                    healths += nr, health
                    if health < was[2]:
                        loss = was[2] - health
                        hurt.append([nr, loss, *harms.harm(scene, nr, loss, players)])
            if was is None or was[3] != sign or was[4] != being:
                key = self._key(line, kind, state, walks, causes.reason(nr, kind, owner), band)
                aim = causes.aim(nr)
                aim = aim if isinstance(aim, str) else spot(*aim) if aim else 0
                before = self.here[nr].did[-1] if was and self.here[nr].did else None
                if before is None or before[1:] != (key, aim, load):
                    does.append([nr, key, aim, load])
                    if was and was[3][0] != state and was[4][1] == kind:
                        self._mover(line, kind, was[3][0], state)
        gone = []
        for nr, was in seen.items():
            if nr not in now or now[nr][0] != was[0]:
                gone += nr, self._struck.pop(nr, 0)
        self._seen = now
        self._put(line, n=new, k=turned, m=moved, h=healths, d=hurt, s=does, g=gone, V=drawing)

    def _striker(self, scene, nr):
        """The uid of the unit that struck or shot this one last; 0 where the game names nobody, as with fire."""
        by = scene.units.get(nr, "lastAttackerUnitID")
        return scene.units.get(by, "uid") if 1 <= by <= scene.units.many else 0

    def _key(self, line, kind, state, walks, reason, band):
        key = "%d|%d|%d|%s|%d" % (kind, state, walks, reason or "", band)
        if key not in self.meanings:
            line.setdefault("w", {})[key] = self.meanings[key] = meaning(
                kind, state, walks, reason, band
            )
        return key

    def _mover(self, line, kind, before, after):
        key = "%d|%d|%d" % (kind, before, after)
        if key not in self.movers:
            names = scenes.state_of(kind, before)[0], scenes.state_of(kind, after)[0]
            line.setdefault("f", {})[key] = self.movers[key] = reasons.mover(kind, *names)

    def _buildings(self, scene, line):
        new, fares, now, hurt, by = [], [], {}, [], None
        sites = scene.land.sites if scene.land else {}
        for nr, *row in scene.buildings.rows(BUILDING):
            uid, owner, kind, x, y, most, health, staff, ware, stock = row[:10]
            it = dict(zip(BUILDING, row, strict=True))
            state = [scene.fares(it), health, staff, ware, stock]
            if kind == 22:  # an inn can be staffed while its beer animation is idle
                state.append(int(bool(it["buildingIsVisuallyActive"])))
            was = self._built.get(nr)
            now[nr] = uid, state
            if was is None or was[0] != uid:
                tiles = sites.get(nr) or [(x, y)]
                wide = max(a for a, _ in tiles) - min(a for a, _ in tiles) + 1
                deep = max(b for _, b in tiles) - min(b for _, b in tiles) + 1
                new.append(
                    [nr, uid, owner, kind, spot(x, y), wide, deep, most, it["buildingVariation"]]
                )
            elif health != was[1][1]:
                by = harms.besieged(scene) if by is None else by
                loss = was[1][1] - health
                if told := harms.house(scene, nr, loss, by):
                    hurt.append([nr, loss, *told])
            if was is None or was != now[nr]:
                fares.append([nr, *state])
        gone = [nr for nr, was in self._built.items() if nr not in now or now[nr][0] != was[0]]
        self._built = now
        self._put(line, N=new, S=fares, D=hurt, G=gone)

    def _trees(self, scene, line):
        if scene.trees.raw == self._wood:  # not one of them has changed, as on most ticks
            return
        self._wood = scene.trees.raw
        new, fares, now = [], [], {}
        for nr, uid, kind, x, y, state, logs, stage in scene.list_trees():
            was = self._grown.get(nr)
            palette = (
                scene.trees.get(nr, "appleTreeColorVariation")
                if kind == scenes.APPLE_TREE
                else None
            )
            now[nr] = uid, state, logs, stage, palette
            if was is None or was[0] != uid:
                new.append([nr, uid, kind, spot(x, y)])
            if was is None or was != now[nr]:
                fares.append([nr, state, logs, stage, palette])
        gone = [nr for nr, was in self._grown.items() if nr not in now or now[nr][0] != was[0]]
        self._grown = now
        self._put(line, T=new, U=fares, X=gone)

    def _mind_and_hand(self, scene, line):
        changed_mind = {}
        for place, info in sorted(getattr(scene, "mind", {}).items()):
            if info and self._mind_seen.get(place) != info:
                changed_mind[str(place)] = info
                self._mind_seen[place] = info
        hand_rows = []
        active_uids = {}
        for nr, uid, owner in scene.units.rows(("uid", "owner")):
            active_uids[nr] = uid
            info = scene._hand_for(nr, owner)
            if not info:
                continue
            sig = (
                str(info.get("status", "")),
                str(info.get("reason", "")),
                str(info.get("verb", "")),
                int(info.get("tick", 0)),
                int(bool(info.get("adjusted", False))),
            )
            if self._hand_seen.get(nr) != (uid, sig):
                hand_rows.append([nr, *sig, int(uid)])
                self._hand_seen[nr] = (uid, sig)
        for nr in list(self._hand_seen):
            if active_uids.get(nr) != self._hand_seen[nr][0]:
                self._hand_seen.pop(nr, None)
        self._put(line, M=changed_mind, R=hand_rows)

    def _ground(self, scene, line):
        land, was = scene.land, self._land
        if land is None or (was and was[0] == (land.born, land.number)):
            return
        ground, height = land.rolled(land.looks), land.rolled(land.height)
        self._land = (land.born, land.number), ground, height
        if was is None:
            line["B"] = {"ground": runs(ground), "height": runs(height)}
            return
        other, size = [], scenes.SIZE
        for at in range(0, size * size, size):  # row by row: nearly all of them are as they were
            row = slice(at, at + size)
            if ground[row] != was[1][row] or height[row] != was[2][row]:
                for n in range(at, at + size):
                    if ground[n] != was[1][n] or height[n] != was[2][n]:
                        other += n, ground[n], height[n]
        self._put(line, L=other)

    def _players(self, view, line):
        found = {}
        for player in view.get("players", ()):
            has = {name: player.get(name) for name in PLAYER if player.get(name) is not None}
            has |= {"g%d" % (n + 1): much for n, much in enumerate(player.get("goods", ()))}
            was = self._owned.setdefault(player["slot"], {})
            other = {name: much for name, much in has.items() if was.get(name, 0) != much}
            if other:
                found[str(player["slot"])] = other
                was.update(other)
        self._put(line, p=found)

    @staticmethod
    def _put(line, **parts):
        line.update({name: part for name, part in parts.items() if part})

    # ---- from lines to lives

    def add(self, line):
        """Put a line behind the ones before it."""
        tick, before = line["t"], self.last
        self.first = tick if self.first is None else self.first
        self.last = tick
        self.missed += line.get("o", 0)
        self.meanings.update(line.get("w", {}))
        self.movers.update(line.get("f", {}))
        gone = line.get("g", ())
        for nr, killer in zip(gone[::2], gone[1::2], strict=True):
            life = self.here.pop(nr)
            life.gone, life.killer = tick, killer
        for nr, uid, owner, kind, tile, health, most in line.get("n", ()):
            self.here[nr] = self.units[uid] = Life(tick, nr, uid, owner, kind, tile, health, most)
        for nr, *being in line.get("k", ()):
            self.here[nr].been.append((tick, *being))
        moved = line.get("m", ())
        for nr, tile in zip(moved[::2], moved[1::2], strict=True):
            life = self.here[nr]
            life.ticks.append(tick)
            life.tiles.append(tile)
        healths = line.get("h", ())
        for nr, health in zip(healths[::2], healths[1::2], strict=True):
            life = self.here[nr]
            life.health_ticks.append(tick)
            life.healths.append(health)
        for nr, loss, *by in line.get("d", ()):
            self.here[nr].harms.append((before, tick, loss, harms.Harm(*by)))
        for nr, key, aim, load in line.get("s", ()):
            self.here[nr].did.append((tick, key, aim, load))
        self._things(tick, line, self.buildings, "N", "S", "G")
        for nr, loss, *by in line.get("D", ()):
            self._numbers["N", nr]["harms"].append((before, tick, loss, harms.Harm(*by)))
        self._things(tick, line, self.trees, "T", "U", "X")
        for place, other in line.get("p", {}).items():
            self.players.setdefault(int(place), []).append((tick, other))
        for place, mind_info in line.get("M", {}).items():
            self.minds.setdefault(int(place), []).append((tick, mind_info))
        for row in line.get("R", ()):
            nr, status, reason, verb, order_tick, adjusted = row[:6]
            h_uid = row[6] if len(row) > 6 else None
            life = self.here.get(nr)
            if life is not None and (h_uid is None or life.uid == h_uid):
                life.hands.append((tick, status, reason, verb, order_tick, bool(adjusted)))
        if self.write:
            self.write(json.dumps(line, separators=(",", ":"), ensure_ascii=False))

    def _things(self, tick, line, lives, new, fares, gone):
        """Buildings and trees: {"uid": {"is": [what they are], "born", "gone", "fared": [(tick, how it fares ...)], "harms": [as of a unit]}}"""
        of = self._numbers = getattr(self, "_numbers", {})
        for nr in line.get(gone, ()):
            of.pop((new, nr))["gone"] = tick
        for nr, uid, *what in line.get(new, ()):
            of[new, nr] = lives[uid] = {
                "number": nr,
                "is": what,
                "born": tick,
                "gone": None,
                "fared": [],
                "harms": [],
            }
        for nr, *state in line.get(fares, ()):
            of[new, nr]["fared"].append((tick, *state))

    # ---- what the lives tell

    def mind_at(self, place, tick):
        """The seat's declarative Mind summary at or before `tick`, or None."""
        history = self.minds.get(place)
        if not history:
            return None
        at = bisect_right(history, tick, key=lambda one: one[0]) - 1
        return history[at][1] if at >= 0 else None

    def when(self, uid, tick):
        """Where a unit was at a tick and what it did; None before its birth and after its end."""
        life = self.units.get(uid)
        if life is None or tick < life.born or (life.gone is not None and tick >= life.gone):
            return None
        done = [one for one in life.did if one[0] <= tick]
        owner, kind, most = life.was(tick)
        found = {"tile": life.tile(tick), "health": life.health(tick)}
        found |= {"owner": owner, "kind": kind, "most": most}
        if done:
            since, key, aim, load = done[-1]
            found |= {"since": since, "aim": aim, "load": load, **self.meanings[key]}
        if life.hands:
            seen_hands = [one for one in life.hands if one[0] <= tick]
            if seen_hands:
                h_tick, h_status, h_reason, h_verb, h_order_tick, h_adj = seen_hands[-1]
                found["hand"] = {
                    "seen_tick": h_tick,
                    "status": h_status,
                    "reason": h_reason,
                    "verb": h_verb,
                    "tick": h_order_tick,
                    "adjusted": h_adj,
                }
        mind = self.mind_at(owner, tick)
        if mind is not None:
            found["mind"] = mind
        return found

    def told(self, uid):
        """[{"from", "to", "tile", "tiles", "health", "aim", "by" ...}] - everything a unit did, one after the other, with the
        function that made it change to it: a rule of the brain where the reason is a new one, else one of the game."""
        life, found = self.units[uid], []
        ends = [one[0] for one in life.did[1:]] + [
            life.gone if life.gone is not None else self.last
        ]
        before = None
        for (tick, key, aim, load), end in zip(life.did, ends, strict=True):
            said = self.meanings[key]
            kind, state, _, reason, _ = key.split("|")
            ruled = reason and (before is None or before[3] != reason or before[1] == state)
            if ruled or before is None:
                by = said["by"]
            else:
                named = before[0] == kind and self.movers.get("%s|%s|%s" % (kind, before[1], state))
                by = [{"who": "game", "name": n, "at": at} for n, at in named] if named else []
            walked = [t for t in life.ticks[1:] if tick <= t < end]
            found.append(
                {
                    **{"from": tick, "to": end, "tile": life.tile(tick), "tiles": len(walked)},
                    **{"health": life.health(tick), "aim": aim, "load": load},
                    **{**said, "by": by or said["by"]},
                }
            )
            before = key.split("|")
        return found

    # ---- files

    @classmethod
    def read(cls, path):
        """The lives of a match from its file; a last line that is not whole (the PC went off) is left out."""
        lives = cls()
        opened = gzip.open if path.endswith(".gz") else io.open
        with opened(path, "rt", encoding="utf-8") as file:
            for text in file:
                try:
                    line = json.loads(text)
                except ValueError:
                    break
                if "t" in line:
                    lives.add(line)
        return lives


class Scribe:
    """Follows the matches: takes every new scene, writes the lines of each match into a file of its own, and keeps them for the page."""

    def __init__(self, folder=None, who=None):
        self.who = who or (lambda player: None)  # the name of a player of eye.json
        self.folder, self.file, self.path, self.match = folder, None, None, None
        # number: which match this is, since the scribe was started
        self.lives, self.lines, self.number = Lives(), [], 0
        self.packing = None  # the thread that packs the file of the match before
        self.trouble = (
            None  # why this match is not in a file any more; the page still gets every line
        )

    def take(self, scene, view=None):
        """True when there is a new line."""
        if scene.view != scenes.MATCH:
            return False
        # another match, or the same one from an earlier moment on (a saved game was loaded)
        match = scene.born, scene.seed
        if match != self.match or (self.lives.last is not None and scene.tick < self.lives.last):
            self.close()
            self.match, self.lines, self.number = match, [], self.number + 1
            self.lives = Lives(self._line, time.time)
            self._open(scene, view)
        return self.lives.take(scene, view) is not None

    def _open(self, scene, view):
        self.trouble = None
        if self.folder is None:
            return
        os.makedirs(self.folder, exist_ok=True)
        name = "lives_%s_%d" % (scene.seed, scene.tick)
        count = 1
        while any(
            os.path.exists(os.path.join(self.folder, "%s_%d.jsonl%s" % (name, count, end)))
            for end in ("", ".gz")
        ):
            count += 1
        self.path = os.path.join(self.folder, "%s_%d.jsonl" % (name, count))
        self.file = io.open(self.path, "w", encoding="utf-8", newline="\n")
        head = {"lives": 1, "seed": scene.seed, "map": (view or {}).get("map")}
        head |= about(scene.tick, view or {}, self.who) | {"began": int(time.time())}
        head["letters"] = LINE
        self.file.write(json.dumps(head, ensure_ascii=False) + "\n")

    def _line(self, text):
        self.lines.append(text)
        if self.file:
            try:
                self.file.write(text + "\n")
                self.file.flush()
            except OSError as error:  # a line that is missing or not whole would make the rest worthless: the file ends here
                self.trouble = "Die Mitschrift endet bei dieser Stelle: %s" % error
                self.close()

    def close(self):
        """The match is over: its file is packed, beside the next match - a long one takes seconds."""
        if not self.file:
            return
        file, self.file = self.file, None
        with contextlib.suppress(OSError):  # a full disk: what is written so far stays
            file.close()
        self.packing = threading.Thread(target=pack, args=(self.path,), name="pack lives")
        self.packing.start()


def about(tick, view, who):
    """What the head of a match's file says about it: who sits where and who stands with whom, and the game's date at this tick. Empty
    places are in it, too: who owns nothing on the map does not play."""
    found = {}
    if view.get("players"):
        found["players"] = [
            {"place": one["slot"], "team": one.get("team"), "name": who(one)}
            for one in view["players"]
        ]
    if view.get("year"):
        found["date"] = {"tick": tick, **{part: view[part] for part in ("year", "month", "week")}}
    return found


def pack(path):
    """Packs a match's file to about a tenth of its size. The loose one goes once the packed one is whole; where that does not work - a
    full disk, somebody reads it just then - the loose one stays, and it can be read as well."""
    whole = False
    with contextlib.suppress(OSError):
        with open(path, "rb") as loose, gzip.open(path + ".gz", "wb") as packed:
            shutil.copyfileobj(loose, packed)
        with open(path, "rb") as loose, gzip.open(path + ".gz", "rb") as packed:
            whole = loose.read() == packed.read()
    with contextlib.suppress(OSError):
        os.remove(path if whole else path + ".gz")
