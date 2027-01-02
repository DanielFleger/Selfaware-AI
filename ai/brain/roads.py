"""The map of ways her places share: when it is read from the game, and what her slaves and her assassins have to fear on each
tile of it (scene).

ways.py knows how the game walks; this module keeps one such map for all of her places in a match. The game stands still
while it writes the map: 0.4 seconds for the whole of it, 0.03 for a square of 100 tiles a side (belege/
2026-12-25_karte-der-wege, measured in play). So the whole map is read once, and the ground around each enemy keep once a
game month - what walls and moats stand there no other list tells -, once more when that keep is gone, and her own whenever
she builds at her ring (again).
Houses come and go with the list of buildings, which she has at every view."""

import importlib.util
import math
import os
import sys


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(key, None)
        raise
    return module


cover = _beside("cover")
ways = cover.ways

MONTH = 800  # source: shc-lexicon popularity_rules.json, calendar - so many ticks has a game month
AROUND = 50  # source: own choice SAI 26.12.2026 - tiles to each side of an enemy keep that are read again every month
LAST = 399  # source: ai/hands/hands.py MAP_TILES - the last tile of a row


class Roads:
    """One map of ways for all her places. Before its first reading, and where the game gives no answer, there is no scene and
    nobody of hers sets off."""

    def __init__(self):
        self.map = None
        self.rev = 0
        self.read_at = {}  # an enemy keep - None: the whole map - -> the tick it was last read
        self.flat = {}  # a keep that is gone -> the tick its ground was asked for since, for ever when it was read
        self.table, self.tick = None, None  # the list of buildings and the tick it is of
        self.flames = None  # the bridge's list of the tiles that burn, of the same tick
        self.same = (
            None  # (between which corners the ground was read anew last, what the game wrote)
        )
        self.laid = None  # the tick of the list of buildings that is on the map
        self.lines = None  # cover.Lines: which tiles a shooter has a free line to on this map
        self._seed = None
        self._map_name = None
        self._load_epoch = None
        self._keeps = set()
        self._again_tick = None
        self._again_seen = set()

    def look(
        self,
        tick,
        buildings,
        keeps,
        ask,
        flames=None,
        gone=(),
        seed=None,
        map_name=None,
        load_epoch=None,
    ):
        """At a view: the list of buildings, and what of the map is due. `keeps`: the tiles of her enemies' keeps;
        `ask(low, high)` asks the game for the map between two corners and returns what it wrote. What it raises goes on
        to the caller - and is not asked again before a month is over. `flames`: the bridge's list of the tiles that burn.
        `gone`: the tiles of the keeps that stand no more. READ in the game's code (destroyPlayerCompletely 0x00457B40): some time
        after a lord has fallen his walls go in one tick with his houses - only his moat stays -, but the list of buildings tells of
        the houses alone. Until 28.12.2026 nobody read that ground again: his walls stood on her map for the rest of the match, and
        whoever had felled him thought himself shut in there (belege/2026-12-27_klettern/daten/marsch/ruinen.jsonl)"""
        reset = self.tick is not None and tick < self.tick
        if not reset:
            for attr, val in (
                ("_seed", seed),
                ("_map_name", map_name),
                ("_load_epoch", load_epoch),
            ):
                prev = getattr(self, attr)
                if val is not None and prev is not None and val != prev:
                    reset = True
                    break
        if reset:
            prev_rev = self.rev
            self.__init__()  # a load, or another match
            self.rev = prev_rev + 1
        if seed is not None:
            self._seed = seed
        if map_name is not None:
            self._map_name = map_name
        if load_epoch is not None:
            self._load_epoch = load_epoch
        self._keeps.update(keeps)
        self.table, self.tick, self.flames = buildings, tick, flames
        if self.map is None:
            if tick - self.read_at.get(None, tick - MONTH) >= MONTH:
                self.read_at[None] = tick
                text = ask((0, 0), (LAST, LAST))
                found = ways.Ways()
                found.read(text)
                self.map = found
                self.rev += 1
                self.flat = dict.fromkeys(gone, math.inf)
            return
        ruins = [keep for keep in gone if tick - self.flat.get(keep, -math.inf) >= MONTH]
        if ruins:
            keep = ruins[0]
            self.flat[keep] = tick
            self.again([(at - AROUND, at + AROUND) for at in keep], ask, tick=tick)
            self.flat[keep] = math.inf
            return
        old = [keep for keep in keeps if tick - self.read_at.get(keep, self.read_at[None]) >= MONTH]
        if old:
            keep = min(old, key=lambda keep: (self.read_at.get(keep, -1), keep))
            self.read_at[keep] = tick
            self.again([(at - AROUND, at + AROUND) for at in keep], ask, tick=tick)

    def again(self, sides, ask, tick=None):
        """Reads the ground between two corners anew: walls and moats may have come and gone. `sides`: (the least, the most) of its
        tiles in either direction."""
        low, high = (tuple(min(LAST, max(0, side[n])) for side in sides) for n in (0, 1))
        if tick is not None:
            if self._again_tick != tick:
                self._again_tick, self._again_seen = tick, set()
            if (low, high) in self._again_seen:
                return
        rows = [
            range(ways.cell((low[0], y)), ways.cell((high[0], y)) + 1)
            for y in range(low[1], high[1] + 1)
        ]

        def ground():
            """What a line of fire there goes by."""
            layers = self.map.height, self.map.logic, self.map.kind
            return [[layer[row.start : row.stop] for layer in layers] for row in rows]

        text = ask(low, high)
        if tick is not None:
            self._again_seen.add((low, high))
        when = self.tick if tick is None else tick
        if when is not None:
            for keep in self._keeps | {k for k in self.read_at if k is not None}:
                k_low = max(0, keep[0] - AROUND), max(0, keep[1] - AROUND)
                k_high = min(LAST, keep[0] + AROUND), min(LAST, keep[1] + AROUND)
                if (
                    low[0] <= k_low[0]
                    and low[1] <= k_low[1]
                    and high[0] >= k_high[0]
                    and high[1] >= k_high[1]
                ):
                    if when > self.read_at.get(keep, -math.inf):
                        self.read_at[keep] = when
        # as it was at the last look: nothing to reckon anew. The first line has the tick in it
        same = (low, high), text.partition("\n")[2]
        if self.same == same:
            return
        before = ground()
        self.map.read(text)
        self.rev += 1
        self.same = same
        self.laid = None
        if self.lines is not None:
            self.lines.laid(
                place
                for row, was, now in zip(rows, before, ground(), strict=True)
                if was != now
                for place, *lies in zip(row, *was, *now, strict=True)
                if lies[:3] != lies[3:]
            )

    def lay(self):
        """The map with the list of buildings she saw last on it, None before its first reading."""
        if self.map is not None:
            self._lay()
        return self.map

    def _lay(self):
        """The list of buildings she saw last on the map."""
        if self.laid != self.tick:
            before = dict(self.map.stands)
            before_rev = self.map._rev
            new, gone = self.map.build(self.table)
            if self.lines is not None and (new or gone):
                changed = {place for number in gone for place in before[number][1]}
                changed.update(place for number in new for place in self.map.stands[number][1])
                self.lines.laid(changed)
            before_flames = self.map.flames
            self.map.fires(self.flames or "")
            if self.map._rev != before_rev or self.map.flames != before_flames:
                self.rev += 1
            self.laid = self.tick

    def scene(self, hostile, kinds, lords, around, place=None, team=None):
        """What her men have to fear from these soldiers and lords (cover.Scene), None before the map is there. `around`:
        the tiles it is about; `team`: the places on her side, whose gates let her men through."""
        if self.map is None:
            return None
        self._lay()
        if self.lines is None:
            self.lines = cover.Lines(self.map)
        return cover.Scene(self.lines, hostile, kinds, lords, around, place, team)
