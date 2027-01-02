"""Where an enemy's shooters hit her men and where they do not: tile by tile, and the ways on which they are hit least.

What Daniel asked for on 26.12.2026: raiders who take the way on which they are under fire least, as the earlier SamurAI
reckoned it (src/selfaware/services/sicht.py, sichtlinie_spiel.py, schussfeld.py and micro/wegfuehrung.py).

Two rules of the game decide whether an assassin is hit (shc-lexicon sight_terrain_rules.json, read from its code):

  seen   shooters pass over an assassin who has none of their soldiers within 20 tiles. Workers do not count
  line   a shooter takes a man only with a free line from his eye to the man's breast. Houses, towers and hills stop it; who
         stands high on a keep shoots over what lies right before him

Measured in 14 records of seven matches of 26.12.2026 (belege/2026-12-26_raubzug, sicht_auswerten.txt): an assassin whom
somebody sees loses 7.8 health in a tick, one whom nobody sees 0.7; seen but with no free line to him 1.2. Around the
houses they tore down the men stood in the line of 8.8 shooters on average. The best tile beside the same house was in the
line of 1.5, and in 64 of 100 cases in nobody's (deckung_am_haus.txt). His shooters mostly stay where they are: 78 of 100
stood on the same tile 200 ticks later (wo_stehen_die_schuetzen.txt), so cover holds for the time a house takes.

Lines    keeps what does not change from one picture to the next, for all her places: how high everything on the map is, and
         which tiles each shooter has a free line to from where he stands
Scene    is one picture for her assassins: who shoots, who sees, and what a tile or a way costs
Plain    is the same picture for men whom everybody sees and one arrow kills: her slaves
grow     finds the ways that cost least, stations the tiles of such a way at which her men hear where to go on to

Nothing here talks to the game, and nothing here decides: strike.py and raid.py ask.

What is NOT here: big rocks, which stop a line too (from three by three tiles on; the map of ways names a rock, not its size, so
where there are such rocks she takes fewer tiles for covered than there are - Green Haven has none); engines on towers; pitch
and pits, which nobody can see (docs/FAIRNESS.md, F12). Trees stop nothing."""

import functools
import importlib.util
import math
import os
import sys
from array import array
from collections import OrderedDict
from heapq import heappop, heappush
from itertools import accumulate
from operator import add, mul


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


ways, volley = _beside("ways"), _beside("volley")
_native = ways._native
CELLS, WIDE = ways.CELLS, ways.WIDE
# the bits of the map of ways -> the steps allowed there
STEPS = [tuple(off for off, _ in look) for look in ways.LOOK]

# How far a shooter shoots and what he takes off a man in his line in a tick. source: shc-lexicon unit_ranges.json, base game
REACH = {22: 54, 23: 54, 70: 54, 74: 54, 72: 22, 76: 11}
TAKES = {22: 2.1, 70: 3.0, 72: 8.4, 23: 2.8, 74: 3.5, 76: 37.0}


def _resolve_reach(reach=None, fight=None, rules=None):
    """Resolve active shooter reach map: explicit `reach` > `fight["reach"]` > `rules.unit_range` > `REACH`."""
    source = reach
    if source is None and isinstance(fight, dict):
        source = fight.get("reach")
    if source is None and rules is not None:
        source = getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None)
    if not source:
        return REACH
    merged = dict(REACH)
    changed = False
    for kind, val in source.items():
        try:
            k = int(kind)
        except (TypeError, ValueError):
            continue
        if k in merged and val is not None and val > 0:
            r = max(1, int(round(val)))
            if merged[k] != r:
                merged[k] = r
                changed = True
    return merged if changed else REACH


# source: belege/2026-12-26_raubzug/sicht_auswerten.txt for archers (22) and slingers (72): the best fit over all troops
# of seven matches. The Arab archer (70) and the crossbowman (23) are so many times that, volley.HARDER. No horse archer and no
# fire thrower was among them: these are the archers' number times what they take against an archer when they shoot all the
# time (sight_terrain_rules.json) - a guess, not measured
FAR = tuple(most for most, _ in volley.RATES[volley.ARCHER])  # the stretches of Scene.marks
_DEFAULT_FAR = FAR
_FAR_SQ = tuple(most * most for most in FAR)
_LOW_BIT_7 = tuple((x & -x).bit_length() - 1 if x else -1 for x in range(128))
_POW_CACHE = {}  # men -> list of (num / men) ** -FEWER (grown on demand)


def _pow_table(men, need_n):
    tbl = _POW_CACHE.get(men)
    if tbl is None or len(tbl) <= need_n:
        fewer = -volley.FEWER
        start = 0 if tbl is None else len(tbl)
        if tbl is None:
            tbl = []
            _POW_CACHE[men] = tbl
        tbl.extend(1.0 if num <= men else (num / men) ** fewer for num in range(start, need_n + 1))
    return tbl


# The game's line of sight. source: arrowShootingRelated 0x00404A10, computeLineOfSightDistance 0x00402E20, returnSomeHeight
# 0x004FF990, acquireShootTarget 0x0054B0D0 - ported line by line in src/selfaware/services/sichtlinie_spiel.py, which
# tests/test_brain_cover.py holds this file against
EYE, BREAST = 30, 26  # so high above what they stand on are a shooter's eye and the middle of a man
STEEP = 54  # who stands so much higher shoots over what is right before him ...
# ... over so many eighths of a tile; the smaller number along a row or a column of tiles, or where something higher than the
# man stands within three tiles before him
OVER, OVER_LESS = 100, 28
ROCK, WALL, CRENEL, BUILT, STAIRS = 0x80, 0x100, 0x200, 0x400, 0x800
MERLON, KEEP = 0x400000, 0x10000000
OWN = (
    WALL | CRENEL | MERLON
)  # while the line runs over these from its beginning on, a shooter stands on them
TOWERS = {40: 64, 41: 92, 42: 190, 45: 128, 46: 128, 74: 296, 75: 148, 76: 180, 77: 192, 78: 192}
HIGHER = {45, 46, 61, 74, 75, 76, 77, 78}  # these count 10 more when they stand in a line
TALL = {
    **dict.fromkeys((1, 2), 55),
    **dict.fromkeys((3, 7, 8, 28, 30, 31, 32, 33, 107), 40),
    **dict.fromkeys((12, 13, 14, 15, 16, 17, 18, 34), 75),
    **{9: 84, 11: 85, 19: 80, 22: 95, 23: 80, 24: 70, 25: 70, 26: 70, 35: 70, 36: 90, 37: 100},
    **{38: 100, 69: 200, 70: 65, 106: 84},
}  # source: data/research/sichtformel_20261122/hoehentabelle_speicher.txt - read from the running game, by building type
HUT = 7  # a hunter's hut stops no line

# Fire. A burning tile takes so much health off everybody on it in a tick, however many they are - an assassin of 15,000 gets nine tiles
# far in it -, and lights the four tiles beside it, each a little weaker, so that it reaches two steps from a burning house. source:
# the game's code, processFireDamageToUnit 0x00532460, UpdateFireEntity 0x00405680
FLAME = 100
# The flames around a house come and go: so much did her men lose in a tick in the mean who stood so many steps - up, down, left and
# right - from a burning house. source: ten records of 27.12.2026 (belege/2026-12-27_feuer/feuer_messen_27.txt): 22 of the 160
# assassins who fell in them fell in the flames, 19 of one storm in her slaves' own fire
HEAT = (75, 50, 17)
FIREPROOF = 0xBA7001B1  # source: 0x00405680 - a flame harms nobody on tiles with one of these bits: walls, towers, keeps, water

# How surely an assassin is seen, by the tiles between him and the nearest of his soldiers: up to so many, in so many of ten ticks
SEEN = ((28, 0.2), (23, 0.4), (20, 0.65), (18, 1.0))
# source: belege/2026-12-26_raubzug/sicht_auswerten.txt - what they lost at that distance against what they lost nearer to
# them. The game asks only every 128 ticks who is near, and the soldiers walk about: that is why it does not end at 20 tiles.
# It ended at 26 until 27.12.2026. So most of her men waited 26 or 27 tiles from the nearest of his soldiers, and there 26 of the 34
# fell who fell while they waited: 1.14 health in a tick, 0.11 at 28 and 29 tiles, 0.08 at 30 and 31 (warten_stufen_28_46.txt)
SURELY = (0.0, *(share for _, share in SEEN))
CLOSE = 2  # source: SEEN - from this stretch on his soldiers are within 23 tiles (Scene.quiet)
SHOWS = 3  # source: the same - who is so surely seen counts as one the shooters shoot at when a wave is played forward (wave.py)
STRUCK = 20  # source: ai/catalog/fight.json - what a spearman takes off an assassin in a tick when they fight ...
STRIKES = 2  # source: ai/brain/strike.py - ... and so near he strikes at one of them
LORD_STRIKES, LORDS_REACH = 150, 5  # source: the same two files - a lord
# A soldier strikes whoever stands at most so many tiles from him and not so much higher or lower: from the ground nobody reaches
# a lord on his keep, whether he stands at its edge or not. source: processMeleeInitiation 0x00549C70 (shc-lexicon
# melee_rules.json). All 304 looks at soldiers who struck a lord were at men on his keep, 275 of them two tiles from him
# (belege/2026-12-26_raubzug/lord_wie_nah.txt)
ARM, ABOVE = 2, 33

ASSASSIN = 73  # source: ai/brain/situation.py, the unit table
PACE = 16  # source: ai/brain/strike.py - ticks an assassin needs for a tile
AHEAD = (
    4  # source: ai/brain/strike.py - so many tiles before his station a man hears where to go on to
)
STAGE = 24  # source: own choice SAI 26.12.2026 - the longest stretch from one station of a way to the next
MORE = 1.2  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: the game's own way from one station to the
# next may cost so many times what the planned one costs
ROUND_IT = 10  # source: own choice SAI 26.12.2026 - when the first side of the last house is met, a tree goes on for so many
# tiles: another side of it may be the one that is covered
FAR_OFF = 39  # source: measured 30.12.2026 in the 14 latest matches (belege/2026-12-30_partie-verbuendet, warten_ferne.txt)
# An assassin who stood 27 to 38 tiles from the nearest shooter lost 0.20 to 0.76 health in a tick, at 39 to 47 tiles 0.00 to 0.02: his
# soldiers walk about, and one of them comes near enough to see him. Whoever finds no cover waits so far from every shooter.
# So near to the corner of a gate of his her men find it shut. It shuts for an enemy nearer than 25 tiles to that corner, at most 110
# ticks after he has come so near, and in these they walk 7 tiles. source: the game's code, 0x004224F0 (every 50 ticks) and
# 0x00532BA0 (whom it looks at, every 40 or 60); seen 27.12.2026 (belege/2026-12-26_burgring/ergebnisse/r8_im_spiel_6.txt)
HEARS = 17
# Who sees a tile so far from a keep stands at another castle.
HIS_EYES = 68  # source: ai/brain/situation.py THREAT_RADIUS, and 28 tiles more (SEEN)
NEAR = 35  # source: own choice SAI 26.12.2026 - so many tiles around her men and his keep she looks who shoots there
VIEWS = 8  # source: own choice SAI 26.12.2026 - so many shooters who have moved are looked at anew at one picture: 12 ms each
# (linie_vergleich.py). Of the others she goes by what they had a free line to from where they stood before
NEW_VIEWS = 8  # Astra P1 #6: per-look refresh budget for never-seen-before shooters so 192 fresh archers converge smoothly instead of bursting
KEPT = 400  # source: own choice SAI 26.12.2026 - so many views are kept, for shooters who go back to their posts
SEAT_VIEWS_MAX = (
    8  # max concurrent observer seats whose active views are pinned against cross-seat eviction
)
FREE_MAX = 16384  # cap for Lines.free LRU cache
GROUNDS_MAX = 8  # LRU capacity for Lines.grounds (prevents alternating-seat thrashing)
FANS_MAX = 32  # LRU capacity for Lines.fans (bounded across modded live shooter ranges)
TAKES_MAX = 16384  # cap for Aim.takes cache
FILL = {lvl: memoryview(bytes((lvl,)) * WIDE) for lvl in range(256)}
_ZERO_TO_ONE = bytes((1, *([0] * 255)))
_NONZERO_TO_ONE = bytes((0, *([1] * 255)))
_ZERO_INTS = array("i", bytes(4 * CELLS))
_ALL_SEEN_LEVEL = bytes((len(SEEN),)) * CELLS  # level=4 -> SURELY[4] == 1.0 (SeenByAll)
_REV_BIT_TRANS = tuple(
    bytes((1 << ((d + 4) & 7)) if (b >> d) & 1 else 0 for b in range(256)) for d in range(8)
)
_HOME_TREES_MAX = 16
_HOME_PY_SEEN_MAX = 64  # LRU cap for Scene._home_py_seen reverse-routing counters


def _reverse_link(link):
    """Transposed link table where edge v->u exists iff edge u->v exists in `link`."""
    acc = 0
    for d, off in enumerate(ways.OFF):
        plane = link.translate(_REV_BIT_TRANS[d])
        if off > 0:
            acc |= int.from_bytes(plane[:-off], "little") << (8 * off)
        else:
            acc |= int.from_bytes(plane[-off:], "little")
    return bytearray(acc.to_bytes(CELLS, "little"))


@functools.lru_cache(maxsize=64)
def _fan_cached(reach):
    """Cached exact O(R^2) perimeter generator for `fan(reach)` (identical order to O(R^3) scan)."""
    number, found = {(0, 0): 0}, []
    r_sq = reach * reach
    for ring in range(1, reach + 1):
        side = range(-ring, ring + 1)
        ring_m1 = ring - 1
        # Exact same (x, y) lexicographic order as `for x in side for y in side if max(|x|,|y|)==ring`
        pts = [(-ring, y) for y in side]
        for x in range(-ring + 1, ring):
            pts.append((x, -ring))
            pts.append((x, ring))
        pts.extend((ring, y) for y in side)
        for x, y in pts:
            if x * x + y * y > r_sq:
                continue
            bx = int(abs(x) * ring_m1 / ring + 0.5) * (1 if x > 0 else -1)
            by = int(abs(y) * ring_m1 / ring + 0.5) * (1 if y > 0 else -1)
            back = (1 if x > 0 else -1) if abs(y) <= abs(x) else WIDE * (1 if y > 0 else -1)
            number[x, y] = len(found) + 1
            found.append((x, y, number[bx, by], back, ring))
    return tuple(found)


@functools.lru_cache(maxsize=128)
def _disk_spans_r2_fast(r2_limit):
    """Cached interior flat-cell difference-array intervals `(a_off, b_off)` for `0 < dx^2+dy^2 <= r2_limit`."""
    if r2_limit <= 0:
        return ()
    r = math.isqrt(r2_limit)
    spans = []
    for dy in range(-r, r + 1):
        dx = math.isqrt(r2_limit - dy * dy)
        row = dy * WIDE
        if dy == 0:
            if dx > 0:
                spans.append((row - dx, row))
                spans.append((row + 1, row + dx + 1))
        else:
            spans.append((row - dx, row + dx + 1))
    return tuple(spans)


@functools.lru_cache(maxsize=128)
def _disk_spans_r2_rel(r2_limit):
    """Cached border-clamped `(dy, x0, x1)` spans for `0 < dx^2+dy^2 <= r2_limit`."""
    if r2_limit <= 0:
        return ()
    r = math.isqrt(r2_limit)
    spans = []
    for dy in range(-r, r + 1):
        dx = math.isqrt(r2_limit - dy * dy)
        if dy == 0:
            if dx > 0:
                spans.append((0, -dx, -1))
                spans.append((0, 1, dx))
        else:
            spans.append((dy, -dx, dx))
    return tuple(spans)


def _stamp_disk_r2(diff, cell, r2_limit, delta):
    """Stamp `delta` onto `0 < dx^2 + dy^2 <= r2_limit` around `cell` in 1D difference array `diff`.

    Returns `(lo_cell, hi_cell)` bounding the touched cell indices (or `(CELLS, 0)` if empty).
    """
    if r2_limit <= 0 or not delta:
        return CELLS, 0
    r = math.isqrt(r2_limit)
    cy, cx = divmod(cell, WIDE)
    if r + 2 <= cx < WIDE - 2 - r and r + 2 <= cy < WIDE - 2 - r:
        spans = _disk_spans_r2_fast(r2_limit)
        if not spans:
            return CELLS, 0
        for a_off, b_off in spans:
            diff[cell + a_off] += delta
            diff[cell + b_off] -= delta
        return cell + spans[0][0], cell + spans[-1][1]
    lo_c, hi_c = CELLS, 0
    for dy, x0, x1 in _disk_spans_r2_rel(r2_limit):
        ry = cy + dy
        if 2 <= ry < WIDE - 2:
            lo = cx + x0
            if lo < 2:
                lo = 2
            hi = cx + x1
            if hi >= WIDE - 2:
                hi = WIDE - 3
            if lo <= hi:
                a = ry * WIDE + lo
                b = ry * WIDE + hi + 1
                diff[a] += delta
                diff[b] -= delta
                if a < lo_c:
                    lo_c = a
                if b > hi_c:
                    hi_c = b
    return lo_c, hi_c


def _disk_bbox(cell, reach):
    """Tight `(lo_cell, hi_cell)` slice bounding `0 < dx^2 + dy^2 <= reach^2` around `cell`."""
    if reach <= 0:
        return CELLS, 0
    cy, cx = divmod(cell, WIDE)
    y0 = max(2, cy - reach)
    y1 = min(WIDE - 3, cy + reach)
    if y0 > y1:
        return CELLS, 0
    x0 = max(2, cx - reach)
    x1 = min(WIDE - 3, cx + reach)
    if x0 > x1:
        return CELLS, 0
    return y0 * WIDE + x0, y1 * WIDE + x1 + 1


def _deferred_disk_cells(cell, reach, link):
    """Materialize `array('i')` of walkable cells (`link[c] != 0`) in open-range disk around `cell`."""
    r2 = reach * reach
    out = array("i")
    if r2 <= 0:
        return out
    cy, cx = divmod(cell, WIDE)
    append = out.append
    for dy, x0, x1 in _disk_spans_r2_rel(r2):
        ry = cy + dy
        if 2 <= ry < WIDE - 2:
            lo = cx + x0
            if lo < 2:
                lo = 2
            hi = cx + x1
            if hi >= WIDE - 2:
                hi = WIDE - 3
            row = ry * WIDE
            for c in range(row + lo, row + hi + 1):
                if link[c]:
                    append(c)
    return out


def fan(reach):
    """All tiles within `reach` of a shooter, ring by ring: (x and y from him, the number in this list of the tile before it on
    the line, the step back towards him, its ring)."""
    return _fan_cached(reach)


class Lines:
    """What lies between shooters and men on one map of ways. One such object does for all of her places."""

    def __init__(self, road):
        self.map = road  # ways.Ways
        self.top = array("i", bytes(4 * CELLS))  # how high what lies on each cell stands in a line
        self.feet = array("i", bytes(4 * CELLS))  # and how high somebody stands on it
        self.fans = OrderedDict()  # reach -> fan(reach), LRU-bounded by FANS_MAX
        # (cell, reach) -> the cells that a shooter there has a free line to; those needed last stand last
        self.views = {}
        self.old = set()  # the views from before a house came or went within their reach
        self.aims = {}  # one of her places -> Aim
        self._seat_views = (
            OrderedDict()
        )  # place -> tuple of active view keys (prevents multi-seat eviction thrash)
        self._view_sets = OrderedDict()  # id(cells) -> (cells, frozenset(cells)), bounded LRU
        self.grounds = OrderedDict()  # (tile, how far around it) -> ground()
        self.free = (
            OrderedDict()
        )  # (cell of a shooter, cell of a man) -> whether the line between them is free
        self.split = {}  # view -> (ends, its cells by how far they are from the shooter): rings()
        self.climbs = None  # over(back=False)
        self._climbs_cache = {}  # back -> (road_rev, list of over-wall bits)
        self._rev_link_cache = None  # (link_bytes, rev_link_bytearray)
        self._link_nz_cache = None  # (link_bytes, link_nz_bytes)
        self.laid(range(CELLS))

    def link_nz(self):
        """Cached 0/1 mask of walkable cells (`self.map.link[c] != 0`), byte-exact."""
        link = self.map.link
        cached = self._link_nz_cache
        if cached is not None and cached[0] == link:
            return cached[1]
        link_bytes = bytes(link)
        nz = link_bytes.translate(_NONZERO_TO_ONE)
        self._link_nz_cache = (link_bytes, nz)
        return nz

    def reverse_link(self):
        """Transposed `self.map.link` (v->u iff u->v in `self.map.link`), byte-exact cached."""
        link = self.map.link
        cached = self._rev_link_cache
        if cached is not None and cached[0] == link:
            return cached[1]
        rev = _reverse_link(link)
        self._rev_link_cache = (bytes(link), rev)
        return rev

    def over(self, back=False):
        """For each cell the steps besides those on foot by which an assassin gets over walls (ways.steep), as bits."""
        rev = getattr(self.map, "_rev", None)
        cached = self._climbs_cache.get(back)
        if cached is not None and cached[0] == rev:
            return cached[1]
        steep = self.map.steep(back=back)
        link = self.map.link
        found = bytearray(
            (int.from_bytes(steep, "little") & ~int.from_bytes(link, "little")).to_bytes(
                len(steep), "little"
            )
        )
        self._climbs_cache[back] = (rev, found)
        if not back:
            self.climbs = found
        return found

    def laid(self, cells):
        """These cells of the map have changed: a house came or went, or the game's map was read anew."""
        self.climbs = None
        self._climbs_cache.clear()
        logic, height = self.map.logic, self.map.height
        kinds, numbers = self.map.kind, self.map.number
        new = []
        for cell in cells:
            what, ground, kind = logic[cell], height[cell], kinds[cell]
            high = stand = ground
            if what & KEEP:
                high += TOWERS.get(kind, 0)
            elif what & BUILT and kind != HUT:
                high += TOWERS.get(kind, TALL.get(kind, 0)) + 10 * (kind in HIGHER)
            if what & STAIRS:
                stand += 12
            elif what & WALL:
                stand += 40 if numbers[cell] else 4
            elif what & BUILT:
                stand += 2
            elif what & KEEP:
                stand += TOWERS.get(kind, 0)
            if (high, stand) != (self.top[cell], self.feet[cell]):
                self.top[cell], self.feet[cell] = high, stand
                new.append(cell)
        if new and (self.views or self.free or self.aims):
            across, down = [cell % WIDE for cell in new], [cell // WIDE for cell in new]
            low, high = (min(across), min(down)), (max(across), max(down))

            def meets(one, other, spare=0):
                """Whether the rectangle between two cells, so much larger, meets the one that has changed."""
                x, y = sorted((one % WIDE, other % WIDE)), sorted((one // WIDE, other // WIDE))
                return (
                    x[0] - spare <= high[0]
                    and x[1] + spare >= low[0]
                    and y[0] - spare <= high[1]
                    and y[1] + spare >= low[1]
                )

            invalidated = {view for view in self.views if meets(view[0], view[0], view[1])}
            self.old |= invalidated
            if self.aims:
                for aim in self.aims.values():
                    if aim._seen_views:
                        aim._stale_views |= {
                            view for view in aim._seen_views if meets(view[0], view[0], view[1])
                        }
            self.free = OrderedDict(
                (pair, free) for pair, free in self.free.items() if not meets(*pair)
            )

    def ground(self, middle, tiles):
        """For each cell 0 when it lies within so many tiles of the middle, else 2."""
        key = (middle, tiles)
        found = self.grounds.get(key)
        if found is None:
            found = bytearray(b"\2") * CELLS
            low, high = max(0, middle[0] - tiles), min(WIDE - 5, middle[0] + tiles)
            span = high - low + 1
            if span > 0:
                zeros = bytes(span)
                for y in range(max(0, middle[1] - tiles), min(WIDE - 5, middle[1] + tiles) + 1):
                    first = ways.cell((low, y))
                    found[first : first + span] = zeros
            self.grounds[key] = found
            if len(self.grounds) > GROUNDS_MAX:
                self.grounds.popitem(last=False)
        else:
            self.grounds.move_to_end(key)
        return found

    def view(self, cell, reach):
        """The cells within reach that a shooter on this one has a free line to and where somebody can stand. One sweep
        outwards: each tile asks the one before it how steep a line has to be to get so far. It agrees with the game at 91
        of 100 tiles (schneller_blick_genau.txt)."""
        view = cell, reach
        if view not in self.views or view in self.old:
            fan_table = self.fans.get(reach)
            if fan_table is None:
                fan_table = fan(reach)
                self.fans[reach] = fan_table
                if len(self.fans) > FANS_MAX:
                    self.fans.popitem(last=False)
            else:
                self.fans.move_to_end(reach)
            swept = self._sweep(fan_table, cell, reach)
            self.views[view] = swept if isinstance(swept, array) else array("i", swept)
            self.old.discard(view)
            self.split.pop(view, None)
        return self.views[view]

    def _cell_set(self, cells):
        """Lazily cache a `frozenset` for a view's `cells` array when sparse bitmask lookup runs."""
        key = id(cells)
        found = self._view_sets.get(key)
        if found is None or found[0] is not cells:
            fs = frozenset(cells)
            self._view_sets[key] = (cells, fs)
            self._view_sets.move_to_end(key)
            if len(self._view_sets) > KEPT * SEAT_VIEWS_MAX:
                self._view_sets.popitem(last=False)
            return fs
        self._view_sets.move_to_end(key)
        return found[1]

    def keep(self, needed, *, place=None):
        """A picture goes by these views: they all stay, and of the others the last ones, KEPT in all.

        When `place` is given (multi-seat matches), active views of concurrent seats are pinned
        separately so alternating seats do NOT evict each other's static terrain LOS geometry
        (while keeping observer-specific shooter lists strictly isolated in `self.aims[place]`).
        """
        for view in needed:
            if view in self.views:
                self.views[view] = self.views.pop(view)
        if place is not None:
            self._seat_views[place] = tuple(needed)
            self._seat_views.move_to_end(place)
            while len(self._seat_views) > SEAT_VIEWS_MAX:
                self._seat_views.popitem(last=False)
            pinned = {
                v for seat_vs in self._seat_views.values() for v in seat_vs if v in self.views
            }
            for view in pinned:
                self.views[view] = self.views.pop(view)
            cap = max(KEPT * max(1, len(self._seat_views)), len(pinned))
        else:
            cap = max(KEPT, len(needed))
        excess = len(self.views) - cap
        if excess > 0:
            for view in list(self.views)[:excess]:
                arr = self.views.pop(view)
                self.old.discard(view)
                self.split.pop(view, None)
                self._view_sets.pop(id(arr), None)

    @staticmethod
    def _split_cells(view, cells, ends):
        """Partition `cells` into distance rings defined by `ends` around `view[0]`."""
        at_x, at_y, squares = view[0] % WIDE, view[0] // WIDE, [end * end for end in ends]
        found = [array("i") for _ in ends]
        for cell in cells:
            x, y = cell % WIDE - at_x, cell // WIDE - at_y
            for square, ring in zip(squares, found, strict=True):
                if x * x + y * y < square:
                    ring.append(cell)
                    break
        return found

    def rings(self, view, ends):
        """The cells of a view by their distance from the shooter: one list for each of `ends`, those nearer than so many
        tiles and not in the list before. Kept as long as the view is."""
        if self.split.get(view, (None,))[0] != ends:
            self.split[view] = ends, self._split_cells(view, self.views[view], ends)
        return self.split[view][1]

    def _sweep(self, around, cell, reach):
        if _native is not None and _native.enabled():
            res = _native.lines_sweep(
                self.top, self.feet, self.map.link, self.map.number, self.map.logic, cell, reach
            )
            if res is not None:
                return res
        top, feet, link, numbers = self.top, self.feet, self.map.link, self.map.number
        at_x, at_y = cell % WIDE, cell // WIDE
        edge = not (reach <= at_x < WIDE - reach and reach <= at_y < WIDE - reach)
        stands, own = feet[cell] + EYE, numbers[cell]
        eye = stands + 10 if self.map.logic[cell] & KEEP else stands
        never = -math.inf
        steep, over, found = [never] * (len(around) + 1), [never] * (len(around) + 1), []
        for number, (x, y, before, back, ring) in enumerate(around, 1):
            if edge and not (0 <= at_x + x < WIDE and 0 <= at_y + y < WIDE):
                continue
            there = cell + y * WIDE + x
            most, high = steep[before], over[before]
            if link[there]:
                man = feet[there] + BREAST
                line = (man - eye) / ring
                if line >= most or (
                    line >= high
                    and man + STEEP < stands
                    and not (
                        (ring > 2 and top[there - back] > man)
                        or (ring > 3 and top[there - 2 * back] > man)
                        or (ring > 4 and top[there - 3 * back] > man)
                    )
                ):
                    found.append(there)
            if not own or numbers[there] != own:
                line = (top[there] - eye) / ring
                if line > most:
                    most = line
                if line > high and ring > 12:
                    high = line
            steep[number], over[number] = most, high
        return found

    def open(self, shooter, man):
        """Whether the game lets a shooter on one cell shoot at a man on another: the line is free from one to the other or
        back. Exact, and slower than a look at view()."""
        key = (shooter, man)
        free = self.free.get(key)
        if free is None:
            eye, breast = self.feet[shooter] + EYE, self.feet[man] + BREAST
            free = self._line(shooter, eye, man, breast) or self._line(man, breast, shooter, eye)
            self.free[key] = free
            if len(self.free) > FREE_MAX:
                self.free.popitem(last=False)
        else:
            self.free.move_to_end(key)
        return free

    def _line(self, start, high, goal, low):
        """Whether the line from the middle of one cell, so high, to the middle of another is free. The game walks it in
        eighths of a tile and checks every second one; all the checks on one tile are done here at once."""
        top, logic, numbers = self.top, self.map.logic, self.map.number
        over = OVER if low + STEEP < high else 0
        if logic[start] & KEEP:
            high += 10
        to_x, to_y = goal % WIDE - start % WIDE, goal // WIDE - start // WIDE
        along, across = (1 if to_x >= 0 else -1), (WIDE if to_y >= 0 else -WIDE)
        far, side = abs(to_x), abs(to_y)
        if side > far:
            along, across, far, side = across, along, side, far
        if not far:
            return False  # the game says so: nobody shoots at his own tile
        if over and (
            not side or any(low < top[goal - along * step] for step in range(1, min(far - 1, 4)))
        ):
            over = OVER_LESS
        # the eighth at which the next tile begins, counted from the middle of the first: the fourth, or going back the fifth
        ahead, aside = (4 if along > 0 else 3), (4 if across > 0 else 3)
        own, begins = numbers[start] or -1, True
        fall, way = high - low, 8 * far
        for tile in range(far + 1):
            first = max(2, 8 * tile - ahead + ahead % 2)
            last = min(way, 8 * tile - ahead + ahead % 2 + 6)
            turns = [
                ((2 * side * 8 * at + way - 1) // (2 * way) + aside) // 8
                for at in range(first, last + 1, 2)
            ]
            begin = first
            for turn in dict.fromkeys(turns):
                end = begin + 2 * turns.count(turn) - 2
                cell = start + along * tile + across * turn
                what = logic[cell]
                if not what & OWN:
                    begins = False
                if (
                    begin > over
                    and (
                        what & ROCK
                        or (numbers[cell] != own and not (begins and what & (MERLON | CRENEL)))
                    )
                    and (high - end * fall // way if fall >= 0 else high + begin * -fall // way)
                    < top[cell]
                ):
                    return False
                begin = end + 2
        return True


class _WhoSnapshot:
    """Immutable lazy snapshot of `Aim.who` for `Plain` (zero eager 163k big-int allocation)."""

    __slots__ = (
        "_entries",
        "_deferred",
        "_shot_mask",
        "_link_nz",
        "_overrides",
        "_lines",
        "_dense",
        "_cell_cache",
        "_def_index",
    )

    def __init__(self, entries, deferred, shot_mask, link_nz, overrides, lines=None, dense=None):
        self._entries = entries  # tuple of (bit, cells)
        self._deferred = deferred  # tuple of (bit, cell, reach)
        self._shot_mask = shot_mask  # array('i') copy (non-zero wherever any shooter hits)
        self._link_nz = link_nz  # bytes 0/1 mask of walkable cells when _deferred is non-empty
        self._overrides = overrides  # dict copy
        self._lines = lines
        self._dense = dense
        self._cell_cache = {}
        self._def_index = None

    def _deferred_grid(self):
        if self._def_index is None:
            grid = {}
            max_r = 0
            for bit, s_cell, reach in self._deferred:
                sy, sx = divmod(s_cell, WIDE)
                if reach > max_r:
                    max_r = reach
                grid.setdefault((sx >> 6, sy >> 6), []).append((1 << bit, sx, sy, reach * reach))
            self._def_index = ((max_r + 63) >> 6, grid)
        return self._def_index

    def _materialize(self):
        dense = [0] * CELLS
        for bit, cells in self._entries:
            mark = 1 << bit
            for cell in cells:
                dense[cell] |= mark
        if self._deferred:
            link_nz = self._link_nz
            for bit, s_cell, reach in self._deferred:
                mark = 1 << bit
                r2 = reach * reach
                cy, cx = divmod(s_cell, WIDE)
                for dy, x0, x1 in _disk_spans_r2_rel(r2):
                    ry = cy + dy
                    if 2 <= ry < WIDE - 2:
                        lo = cx + x0
                        if lo < 2:
                            lo = 2
                        hi = cx + x1
                        if hi >= WIDE - 2:
                            hi = WIDE - 3
                        row = ry * WIDE
                        for c in range(row + lo, row + hi + 1):
                            if link_nz is None or link_nz[c]:
                                dense[c] |= mark
        for cell, val in self._overrides.items():
            dense[cell] = val
        self._dense = dense
        return dense

    def __len__(self):
        return CELLS

    def __getitem__(self, cell):
        if cell in self._overrides:
            return self._overrides[cell]
        if self._dense is not None:
            return self._dense[cell]
        cached = self._cell_cache.get(cell)
        if cached is not None:
            return cached
        if self._shot_mask[cell] == 0:
            return 0
        mask = 0
        lines = self._lines
        for bit, cells in self._entries:
            if lines is not None:
                if cell in lines._cell_set(cells):
                    mask |= 1 << bit
            elif cell in cells:
                mask |= 1 << bit
        if self._deferred and (self._link_nz is None or self._link_nz[cell]):
            ty, tx = divmod(cell, WIDE)
            gx, gy = tx >> 6, ty >> 6
            span, grid = self._deferred_grid()
            for bx in range(gx - span, gx + span + 1):
                for by in range(gy - span, gy + span + 1):
                    bucket = grid.get((bx, by))
                    if bucket is None:
                        continue
                    for mark, sx, sy, r2 in bucket:
                        dx = tx - sx
                        dy = ty - sy
                        d2 = dx * dx + dy * dy
                        if 0 < d2 <= r2:
                            mask |= mark
        self._cell_cache[cell] = mask
        return mask

    def __iter__(self):
        if self._dense is not None:
            return iter(self._dense)
        if not self._entries and not self._deferred and not self._overrides:
            return iter(bytes(CELLS))
        return iter(self._materialize())


class _AimWho:
    """Lazy-materialized bitmask view over `Aim.bits` backed by native `_shot_count` and
    conservative deferred open-range disks.

    Eliminates the O(N_shooters * 9000) per-cell Python big-int `|=` / `&=` loop in `Aim.set()`
    (which took ~184 ms for 192 archers!) while preserving 100% exact bitmask semantics,
    object identity (`after.who is first.who`), indexing, iteration, and manual item overrides.
    """

    __slots__ = (
        "_aim",
        "_dense",
        "_overrides",
        "_cell_cache",
        "_def_index",
        "_exact_index",
        "_local_sets",
    )

    def __init__(self, aim):
        self._aim = aim
        self._dense = None
        self._overrides = {}
        self._cell_cache = {}
        self._def_index = None
        self._exact_index = None
        self._local_sets = {}

    def _invalidate(self):
        self._dense = None
        self._overrides.clear()
        self._cell_cache.clear()
        self._def_index = None
        self._exact_index = None
        self._local_sets.clear()

    def _deferred_grid(self):
        if self._def_index is None:
            grouped = {}
            max_r = 0
            for bit, s_cell, reach, _kind, _t10 in self._aim._deferred.values():
                if reach > max_r:
                    max_r = reach
                key = (s_cell, reach)
                grouped[key] = grouped.get(key, 0) | (1 << bit)
            grid = {}
            for (s_cell, reach), mark in grouped.items():
                sy, sx = divmod(s_cell, WIDE)
                grid.setdefault((sx >> 6, sy >> 6), []).append((mark, sx, sy, reach * reach))
            self._def_index = ((max_r + 63) >> 6, grid)
        return self._def_index

    def _exact_grid(self):
        if self._exact_index is None:
            aim = self._aim
            last = aim.last
            seen_views = aim._seen_views
            grouped = {}  # id(cells) -> [cells, combined_mark, view_info_or_None]
            for nr, entry in aim.bits.items():
                cells = entry[1]
                if cells is None:
                    continue
                cid = id(cells)
                rec = grouped.get(cid)
                mark = 1 << entry[0]
                if rec is None:
                    vinfo = None
                    lrec = last.get(nr)
                    if lrec is not None and seen_views.get(lrec[1]) is cells:
                        vinfo = lrec[1]
                    grouped[cid] = [cells, mark, vinfo]
                else:
                    rec[1] |= mark
                    if rec[2] is None:
                        lrec = last.get(nr)
                        if lrec is not None and seen_views.get(lrec[1]) is cells:
                            rec[2] = lrec[1]
            grid = {}
            fallback = []
            max_r = 0
            for cells, mark, vinfo in grouped.values():
                cset = self._cell_set(cells)
                if vinfo is not None:
                    s_cell, reach = vinfo
                    sy, sx = divmod(s_cell, WIDE)
                    if reach > max_r:
                        max_r = reach
                    grid.setdefault((sx >> 6, sy >> 6), []).append((mark, cset, sx, sy, reach))
                else:
                    fallback.append((mark, cset))
            self._exact_index = ((max_r + 63) >> 6, grid, tuple(fallback))
        return self._exact_index

    def _cell_set(self, cells):
        lines = self._aim._lines
        if lines is not None:
            return lines._cell_set(cells)
        key = id(cells)
        found = self._local_sets.get(key)
        if found is None or found[0] is not cells:
            fs = frozenset(cells)
            self._local_sets[key] = (cells, fs)
            return fs
        return found[1]

    def _materialize(self):
        dense = [0] * CELLS
        for entry in self._aim.bits.values():
            if entry[1] is not None:
                mark = 1 << entry[0]
                for cell in entry[1]:
                    dense[cell] |= mark
        if self._aim._deferred:
            link_nz = self._aim._link_nz()
            for bit, s_cell, reach, _kind, _t10 in self._aim._deferred.values():
                mark = 1 << bit
                r2 = reach * reach
                cy, cx = divmod(s_cell, WIDE)
                for dy, x0, x1 in _disk_spans_r2_rel(r2):
                    ry = cy + dy
                    if 2 <= ry < WIDE - 2:
                        lo = cx + x0
                        if lo < 2:
                            lo = 2
                        hi = cx + x1
                        if hi >= WIDE - 2:
                            hi = WIDE - 3
                        row = ry * WIDE
                        for c in range(row + lo, row + hi + 1):
                            if link_nz is None or link_nz[c]:
                                dense[c] |= mark
        for cell, val in self._overrides.items():
            dense[cell] = val
        self._dense = dense
        return dense

    def snapshot(self):
        """Return an immutable snapshot isolated from subsequent `Aim` updates or mutations."""
        if self._dense is not None:
            return _WhoSnapshot(
                (), (), self._aim._shot_mask_copy(), None, {}, self._aim._lines, list(self._dense)
            )
        entries = tuple(
            (entry[0], entry[1]) for entry in self._aim.bits.values() if entry[1] is not None
        )
        deferred = tuple((d[0], d[1], d[2]) for d in self._aim._deferred.values())
        link_nz = self._aim._link_nz() if deferred else None
        return _WhoSnapshot(
            entries,
            deferred,
            self._aim._shot_mask_copy(),
            link_nz,
            dict(self._overrides),
            self._aim._lines,
        )

    def __len__(self):
        return CELLS

    def __getitem__(self, cell):
        if cell in self._overrides:
            return self._overrides[cell]
        if self._dense is not None:
            return self._dense[cell]
        cached = self._cell_cache.get(cell)
        if cached is not None:
            return cached
        if not self._aim._has_shot_at(cell):
            return 0
        mask = 0
        ty, tx = divmod(cell, WIDE)
        gx, gy = tx >> 6, ty >> 6
        e_span, e_grid, e_fallback = self._exact_grid()
        if e_grid:
            for bx in range(gx - e_span, gx + e_span + 1):
                for by in range(gy - e_span, gy + e_span + 1):
                    bucket = e_grid.get((bx, by))
                    if bucket is None:
                        continue
                    for emark, cset, sx, sy, reach in bucket:
                        if (
                            -reach <= tx - sx <= reach
                            and -reach <= ty - sy <= reach
                            and cell in cset
                        ):
                            mask |= emark
        for emark, cset in e_fallback:
            if cell in cset:
                mask |= emark
        if self._aim._deferred:
            link_nz = self._aim._link_nz()
            if link_nz is None or link_nz[cell]:
                span, grid = self._deferred_grid()
                for bx in range(gx - span, gx + span + 1):
                    for by in range(gy - span, gy + span + 1):
                        bucket = grid.get((bx, by))
                        if bucket is None:
                            continue
                        for mark, sx, sy, r2 in bucket:
                            dx = tx - sx
                            dy = ty - sy
                            d2 = dx * dx + dy * dy
                            if 0 < d2 <= r2:
                                mask |= mark
        self._cell_cache[cell] = mask
        return mask

    def __setitem__(self, cell, value):
        self._overrides[cell] = value
        self._cell_cache.pop(cell, None)
        if self._dense is not None:
            self._dense[cell] = value
        self._aim._who_mutated = True
        self._aim._rev += 1

    def __iter__(self):
        if self._dense is not None:
            return iter(self._dense)
        if not self._aim.bits and not self._overrides:
            return iter(bytes(CELLS))
        return iter(self._materialize())


class Aim:
    """Which shooters have a free line to which cell, for one of her places: kept from one picture to the next, for most of them
    stand where they stood."""

    def __init__(self, *, reach=None, fight=None, rules=None, lines=None):
        self._lines = lines
        self.bits = {}  # shooter -> (his bit, the cells of his view or None if deferred, his kind, his tenths or None)
        self.free = []  # the bits nobody has any more
        self.takes = {
            0: 0.0
        }  # some shooters, as bits -> what they take off a man in their line in a tick
        self.last = {}  # shooter -> (the cell he was on at the last picture, the view she went by)
        self.reach = _resolve_reach(reach=reach, fight=fight, rules=rules)
        self._exact_takes_tenths = array("i", bytes(4 * CELLS))
        self._exact_shot_count = array("i", bytes(4 * CELLS))
        self._takes_tenths = self._exact_takes_tenths
        self._shot_count = self._exact_shot_count
        self._deferred = {}  # shooter -> (bit, cell, reach, kind, t10)
        self._def_diff = None
        self._def_shot_diff = None
        self._combined_takes_tenths = None
        self._combined_shot_count = None
        self._def_pos_tenths = True
        self._def_link_id = None
        # Per-seat observer-isolated view readiness & retained immutable snapshots
        # (view -> cells); prevents cross-seat warming & post-laid() contamination
        self._seen_views = OrderedDict()
        self._stale_views = set()
        self._takes_exact = True
        self._takes_snap = dict(TAKES)
        self._who_mutated = False
        self._rev = 0
        self.who = _AimWho(self)

    def _link_nz(self):
        return self._lines.link_nz() if self._lines is not None else None

    def _mark_seen(self, view, cells):
        self._seen_views[view] = cells
        self._seen_views.move_to_end(view)
        self._stale_views.discard(view)

    def _trim_seen(self, keep_views):
        cap = max(KEPT, len(keep_views))
        for view in keep_views:
            if view in self._seen_views:
                self._seen_views.move_to_end(view)
        excess = len(self._seen_views) - cap
        if excess > 0:
            for _ in range(excess):
                evicted, _ = self._seen_views.popitem(last=False)
                self._stale_views.discard(evicted)

    def _has_shot_at(self, cell):
        if not self._deferred:
            return self._exact_shot_count[cell] != 0
        if self._def_pos_tenths:
            return self._takes_tenths[cell] != 0 or self._exact_shot_count[cell] != 0
        return self._shot_count[cell] != 0

    def _shot_mask_copy(self):
        if not self._deferred:
            return array("i", self._exact_shot_count)
        if self._def_pos_tenths:
            if not any(
                entry[1] is not None and (entry[3] is None or entry[3] <= 0)
                for entry in self.bits.values()
            ):
                return array("i", self._takes_tenths)
            return array(
                "i",
                (
                    1 if (a or b) else 0
                    for a, b in zip(self._takes_tenths, self._exact_shot_count, strict=True)
                ),
            )
        return array("i", self._shot_count)

    def _deferred_cells_for(self, nr):
        """Materialize walkable disk `array('i')` for one deferred shooter (used only by drawn-fire trees)."""
        d = self._deferred.get(nr)
        if d is None:
            return array("i")
        link = self._lines.map.link if self._lines is not None else bytes(b"\x01") * CELLS
        return _deferred_disk_cells(d[1], d[2], link)

    @staticmethod
    def _tenths(kind):
        t = TAKES[kind]
        t10 = round(t * 10)
        return t10 if abs(t10 - t * 10) <= 1e-12 else None

    def _fold_deferred(self):
        """Materialize `self._takes_tenths` (and `self._shot_count` if needed) from exact + deferred diffs."""
        if not self._deferred:
            self._def_diff = None
            self._def_shot_diff = None
            self._def_pos_tenths = True
            self._def_link_id = None
            self._takes_tenths = self._exact_takes_tenths
            self._shot_count = self._exact_shot_count
            return
        lo_c, hi_c = CELLS, 0
        all_pos = True
        for _bit, s_cell, reach, _kind, t10 in self._deferred.values():
            if t10 is None or t10 <= 0:
                all_pos = False
            b_lo, b_hi = _disk_bbox(s_cell, reach)
            if b_lo < lo_c:
                lo_c = b_lo
            if b_hi > hi_c:
                hi_c = b_hi
        self._def_pos_tenths = all_pos
        link_nz = self._link_nz()
        self._def_link_id = id(link_nz) if link_nz is not None else None
        use_native_fold = _native is not None and _native.enabled()
        exact_entries = [e for e in self.bits.values() if e[1] is not None]
        if use_native_fold and len(exact_entries) <= 32:
            if self._combined_takes_tenths is None:
                self._combined_takes_tenths = array("i", _ZERO_INTS)
            else:
                self._combined_takes_tenths[:] = _ZERO_INTS
            if lo_c < hi_c and self._def_diff is not None:
                acc = accumulate(self._def_diff[lo_c:hi_c])
                if link_nz is not None and 0 in link_nz[lo_c:hi_c]:
                    acc = map(mul, acc, link_nz[lo_c:hi_c])
                self._combined_takes_tenths[lo_c:hi_c] = array("i", acc)
            for entry in exact_entries:
                t10 = entry[3] if len(entry) >= 4 else None
                if t10:
                    _native.aim_add_tenths(self._combined_takes_tenths, entry[1], t10)
        else:
            if self._combined_takes_tenths is None:
                self._combined_takes_tenths = array("i", self._exact_takes_tenths)
            else:
                self._combined_takes_tenths[:] = self._exact_takes_tenths
            if lo_c < hi_c and self._def_diff is not None:
                acc = accumulate(self._def_diff[lo_c:hi_c])
                if link_nz is not None and 0 in link_nz[lo_c:hi_c]:
                    acc = map(mul, acc, link_nz[lo_c:hi_c])
                self._combined_takes_tenths[lo_c:hi_c] = array(
                    "i", map(add, self._exact_takes_tenths[lo_c:hi_c], acc)
                )
        self._takes_tenths = self._combined_takes_tenths
        if all_pos:
            self._def_shot_diff = None
            self._shot_count = self._exact_shot_count
        else:
            if self._def_shot_diff is None:
                self._def_shot_diff = [0] * (CELLS + 1)
                for _bit, s_cell, reach, _kind, _t10 in self._deferred.values():
                    _stamp_disk_r2(self._def_shot_diff, s_cell, reach * reach, 1)
            if self._combined_shot_count is None:
                self._combined_shot_count = array("i", self._exact_shot_count)
            else:
                self._combined_shot_count[:] = self._exact_shot_count
            if lo_c < hi_c:
                acc_c = accumulate(self._def_shot_diff[lo_c:hi_c])
                if link_nz is not None:
                    acc_c = map(mul, acc_c, link_nz[lo_c:hi_c])
                self._combined_shot_count[lo_c:hi_c] = array(
                    "i", map(add, self._exact_shot_count[lo_c:hi_c], acc_c)
                )
            self._shot_count = self._combined_shot_count

    def _sync_takes(self):
        """Re-sync cached hits & `_takes_tenths` whenever ANY `TAKES` entry changes."""
        if self._takes_snap == TAKES:
            if self._deferred:
                link_nz = self._link_nz()
                cur_id = id(link_nz) if link_nz is not None else None
                if cur_id != self._def_link_id:
                    self._fold_deferred()
                    self._rev += 1
            return
        self._takes_snap = dict(TAKES)
        self.takes = {0: 0.0}
        tt = self._exact_takes_tenths
        use_native_tt = _native is not None and _native.enabled()
        exact = True
        batch_t10 = {}  # id(cells) -> [cells, delta_t10]
        def_dirty = False
        for nr, entry in list(self.bits.items()):
            bit, cells, kind = entry[0], entry[1], entry[2]
            old_t10 = entry[3] if len(entry) >= 4 else None
            new_t10 = self._tenths(kind)
            if cells is not None:
                if old_t10 != new_t10:
                    delta = (new_t10 or 0) - (old_t10 or 0)
                    if delta:
                        cid = id(cells)
                        rec = batch_t10.get(cid)
                        if rec is None:
                            batch_t10[cid] = [cells, delta]
                        else:
                            rec[1] += delta
                    self.bits[nr] = bit, cells, kind, new_t10
            else:
                d = self._deferred.get(nr)
                if d is not None:
                    d_bit, s_cell, reach, d_kind, d_old_t10 = d
                    if d_old_t10 != new_t10:
                        delta = (new_t10 or 0) - (d_old_t10 or 0)
                        if delta and self._def_diff is not None:
                            _stamp_disk_r2(self._def_diff, s_cell, reach * reach, delta)
                        self._deferred[nr] = (d_bit, s_cell, reach, d_kind, new_t10)
                        self.bits[nr] = bit, None, kind, new_t10
                        def_dirty = True
            if new_t10 is None:
                exact = False
        for cells, delta in batch_t10.values():
            if delta and not (use_native_tt and _native.aim_add_tenths(tt, cells, delta)):
                for cell in cells:
                    tt[cell] += delta
        self._takes_exact = exact
        if self._deferred and (def_dirty or batch_t10):
            self._fold_deferred()
        self._rev += 1

    def set(self, now, *, deferred=None):
        """These are the shooters now: `now` = {unit: (the cells he has a free line to, his kind)}
        and optional `deferred` = {unit: (cell, reach, kind)} for conservative open-range disks.

        Batches exact updates per unique view `cells` array via native `_native.aim_add_tenths`,
        and folds deferred conservative disks via a single O(R) 1D difference-array pass,
        avoiding O(N * 9000) Python big-int bitset loops while preserving exact bitmask semantics.
        """
        self._sync_takes()
        deferred = deferred or {}
        tt = self._exact_takes_tenths
        sc = self._exact_shot_count
        use_native_tt = _native is not None and _native.enabled()

        # Identify exact and deferred shooters that left or changed
        gone_exact = []
        gone_def = []
        for nr, entry in list(self.bits.items()):
            if entry[1] is not None:
                if now.get(nr) != (entry[1], entry[2]):
                    gone_exact.append(nr)
            else:
                d = self._deferred.get(nr)
                new_d = deferred.get(nr)
                if d is None or new_d is None or (d[1], d[2], d[3]) != new_d:
                    gone_def.append(nr)

        # Batch delta_t10 and delta_count per unique exact `cells` object
        batch = {}  # id(cells) -> [cells, delta_t10, delta_count]
        for nr in gone_exact:
            entry = self.bits.pop(nr)
            bit, cells = entry[0], entry[1]
            t10 = entry[3] if len(entry) >= 4 else None
            self.free.append(bit)
            cid = id(cells)
            rec = batch.get(cid)
            dt = -t10 if t10 is not None else 0
            if rec is None:
                batch[cid] = [cells, dt, -1]
            else:
                rec[1] += dt
                rec[2] -= 1

        def_changed = False
        for nr in gone_def:
            entry = self.bits.pop(nr)
            self.free.append(entry[0])
            d = self._deferred.pop(nr, None)
            if d is not None:
                def_changed = True
                _bit, s_cell, reach, _kind, old_t10 = d
                if self._def_diff is not None and old_t10:
                    _stamp_disk_r2(self._def_diff, s_cell, reach * reach, -old_t10)
                if self._def_shot_diff is not None:
                    _stamp_disk_r2(self._def_shot_diff, s_cell, reach * reach, -1)

        added = False
        for nr, (cells, kind) in now.items():
            if nr not in self.bits:
                added = True
                bit = self.free.pop() if self.free else len(self.bits)
                t10 = self._tenths(kind)
                self.bits[nr] = bit, cells, kind, t10
                cid = id(cells)
                rec = batch.get(cid)
                dt = t10 if t10 is not None else 0
                if rec is None:
                    batch[cid] = [cells, dt, 1]
                else:
                    rec[1] += dt
                    rec[2] += 1

        # Group newly added deferred shooters by (cell, reach) so stacked shooters stamp once!
        def_add_groups = {}  # (cell, reach) -> [sum_t10, sum_count]
        for nr, (s_cell, reach, kind) in deferred.items():
            if nr not in self.bits:
                added = True
                def_changed = True
                bit = self.free.pop() if self.free else len(self.bits)
                t10 = self._tenths(kind)
                self.bits[nr] = bit, None, kind, t10
                self._deferred[nr] = (bit, s_cell, reach, kind, t10)
                gkey = (s_cell, reach)
                rec = def_add_groups.get(gkey)
                dt = t10 if t10 is not None else 0
                if rec is None:
                    def_add_groups[gkey] = [dt, 1]
                else:
                    rec[0] += dt
                    rec[1] += 1

        if def_add_groups:
            if self._def_diff is None:
                self._def_diff = [0] * (CELLS + 1)
            for (s_cell, reach), (dt, dc) in def_add_groups.items():
                if dt:
                    _stamp_disk_r2(self._def_diff, s_cell, reach * reach, dt)
                if self._def_shot_diff is not None and dc:
                    _stamp_disk_r2(self._def_shot_diff, s_cell, reach * reach, dc)

        exact_changed = bool(batch)
        for cells, dt, dc in batch.values():
            if dt:
                if not (use_native_tt and _native.aim_add_tenths(tt, cells, dt)):
                    if dc and not use_native_tt:
                        for cell in cells:
                            tt[cell] += dt
                            sc[cell] += dc
                        dc = 0
                    else:
                        for cell in cells:
                            tt[cell] += dt
            if dc:
                if not (use_native_tt and _native.aim_add_tenths(sc, cells, dc)):
                    for cell in cells:
                        sc[cell] += dc

        self._takes_exact = all(
            len(entry) >= 4 and entry[3] is not None for entry in self.bits.values()
        )

        # Re-fold combined buffer whenever deferred set changed, exact changed while deferred is active,
        # or walkable map link changed while deferred is active.
        link_nz = self._link_nz() if self._deferred else None
        link_changed = bool(self._deferred) and (
            (id(link_nz) if link_nz is not None else None) != self._def_link_id
        )
        if def_changed or (self._deferred and (exact_changed or link_changed)):
            self._fold_deferred()
        elif not self._deferred and self._takes_tenths is not self._exact_takes_tenths:
            self._fold_deferred()

        if gone_exact or gone_def:
            self.takes = {0: 0.0}  # their bits may stand for others now
        if gone_exact or gone_def or added or link_changed:
            self.who._invalidate()
            self._who_mutated = False
            self._rev += 1

    def hits(self, who):
        """What these shooters, given as bits, take off a man in their line in a tick."""
        if self._takes_snap != TAKES:
            self._sync_takes()
        takes = self.takes.get(who)
        if takes is None:
            if self._takes_exact:
                total_t = 0
                for entry in self.bits.values():
                    if who >> entry[0] & 1:
                        t10 = entry[3] if len(entry) >= 4 else self._tenths(entry[2])
                        if t10 is None:
                            total_t = None
                            break
                        total_t += t10
                if total_t is not None:
                    takes = total_t / 10.0
                else:
                    takes = sum(
                        TAKES[entry[2]] for entry in self.bits.values() if who >> entry[0] & 1
                    )
            else:
                takes = sum(TAKES[entry[2]] for entry in self.bits.values() if who >> entry[0] & 1)
            if len(self.takes) >= TAKES_MAX:
                self.takes = {0: 0.0}
            self.takes[who] = takes
        return takes


def distance(across, down):
    """Tiles between two tiles as the game measures it when it asks who is near: the longer side and two fifths of the
    shorter one squared over the longer (sight_terrain_rules.json)."""
    longer, shorter = max(across, down), min(across, down)
    return longer + 0.4 * shorter * shorter / longer if longer else 0.0


def ground(tiles):
    """[(rows down, tiles to each side)] of the ground so near to somebody."""
    found = []
    for down in range(-tiles, tiles + 1):
        aside = 0
        while distance(aside + 1, abs(down)) <= tiles:
            aside += 1
        found.append((down, aside))
    return found


GROUND = [(level, ground(tiles)) for level, (tiles, _) in enumerate(SEEN, 1)]
_FILL_SPANS = tuple(tuple(bytes((lvl,)) * n for n in range(64)) for lvl in range(len(SEEN) + 1))
_GROUND_FAST = tuple(
    (
        level,
        max(max(abs(down), aside) for down, aside in near),
        tuple(
            (down * WIDE - aside, 2 * aside + 1, _FILL_SPANS[level][2 * aside + 1])
            for down, aside in near
        ),
        near,
    )
    for level, near in GROUND
)


class _MarchShut:
    """Zero-hash membership + array-backed shut-cell view for `Scene.march()` -> `Ways._courses()`."""

    __slots__ = ("_level", "_lo_x", "_hi_x", "_lo_y", "_hi_y", "_base", "_arr")

    def __init__(self, level, lo_x, hi_x, lo_y, hi_y, base, arr):
        self._level = level
        self._lo_x = lo_x
        self._hi_x = hi_x
        self._lo_y = lo_y
        self._hi_y = hi_y
        self._base = base
        self._arr = arr

    def __contains__(self, cell):
        if cell in self._base:
            return True
        if self._level[cell]:
            y = cell // WIDE - 2
            if y < self._lo_y or y > self._hi_y:
                return True
            x = cell % WIDE - 2
            return x < self._lo_x or x > self._hi_x
        return False

    def __iter__(self):
        return iter(self._arr)

    def __len__(self):
        return len(self._arr)

    def __bool__(self):
        return bool(self._arr)

    def __or__(self, other):
        out = set(self._arr)
        out.update(other)
        return out


class Scene:
    """What her men have to fear at one picture. `hostile` {unit: tile} and `kinds` {unit: kind}: the soldiers of her
    enemies; `lords`: the tiles of their lords; `around`: the tiles it is about - her men, the keep they go to."""

    def __init__(
        self,
        lines,
        hostile,
        kinds,
        lords,
        around,
        place=None,
        team=None,
        *,
        reach=None,
        fight=None,
        rules=None,
        new_views=None,
    ):
        """`place`: which of her places asks, so that what does not change is kept for it. `team`: the places on her side; the
        gates of all others are closed to her men (ways.gates), for they shut before anybody is through. `reach`/`fight`/`rules`:
        optional live shooter range overrides (defaulting to Vanilla `REACH`). `new_views`: optional per-look fresh shooter
        sweep cap (defaults to `NEW_VIEWS`)."""
        self.lines, self.map = lines, lines.map
        self._place = place
        self._new_views = new_views
        self.reach = _resolve_reach(reach=reach, fight=fight, rules=rules)
        self.gates = frozenset() if team is None else frozenset(self.map.gates(team))
        # how surely somebody there is seen: 0 not at all, else a place in SURELY
        self.level = bytearray(CELLS)
        self.fights = {}  # cell -> what those who fight hand to hand take off a man there in a tick
        self.shooters = []  # (unit, cell, kind), the nearest first
        self.posts = None  # the same as sees() wants them
        if place is not None:
            aim = lines.aims.get(place)
            if aim is None:
                aim = Aim(lines=lines)
                lines.aims[place] = aim
            else:
                aim._lines = lines
            self.aim = aim
        else:
            self.aim = Aim(lines=lines)
        self.aim.reach = self.reach
        self.who, self.hits = self.aim.who, self.aim.hits
        self.marked, self.taken = (
            {},
            {0: (0.0, 0)},
        )  # tile -> marks(); marks -> what fire() needs of them
        self._shooter_rates = None
        self._shooter_rates_far = None
        self._flat_shooter_rates = None
        self._shooter_full_mask = 0
        self._native_band_pack = None
        self._native_band_pack_meta = None
        self._fire_bases = {}
        self._posts_by_bit = None
        self._marks_by_bit = None
        self._marks_by_bit_meta = None
        self._seen_by_row = None
        self._march_others = {}
        self.heat = heat(self.map)
        self.beside = {}  # house number -> sides()
        self.exact = {}  # tile -> exactly()
        self._home_trees = OrderedDict()  # (goal_cell, price, mode, use_native) -> reverse tree
        self._home_py_seen = OrderedDict()  # (goal_cell, price, mode) -> call count without native
        self._see([*hostile.values(), *lords])
        for nr, tile in hostile.items():
            if kinds.get(nr) not in self.reach:
                self._fight(tile, STRUCK, STRIKES)
        for tile in lords:
            self._fight(tile, LORD_STRIKES, LORDS_REACH)
        self._aim(hostile, kinds, around)

    def _see(self, eyes):
        if _native is not None and _native.enabled():
            if _native.cover_see(self.level, eyes):
                return
        eyes = {divmod(ways.cell(tile), WIDE) for tile in eyes if ways.on_map(tile)}
        if not eyes:
            return
        buf = self.level
        for level, margin, fast_near, near in _GROUND_FAST:
            limit = WIDE - margin
            fill = FILL[level]
            for row, middle in eyes:
                if margin <= row < limit and margin <= middle < limit:
                    base = row * WIDE + middle
                    for rel_start, span, fill_bytes in fast_near:
                        idx = base + rel_start
                        buf[idx : idx + span] = fill_bytes
                else:
                    for down, aside in near:
                        r = row + down
                        if 0 <= r < WIDE:
                            first, end = middle - aside, middle + aside + 1
                            if first < 0:
                                first = 0
                            if end > WIDE:
                                end = WIDE
                            begin = r * WIDE
                            buf[begin + first : begin + end] = fill[: end - first]

    def _fight(self, tile, takes, reach):
        tx, ty = tile
        fights = self.fights
        fights_get = fights.get
        wide = WIDE
        if (
            reach == 1
            and 2 <= tx <= 397
            and 2 <= ty <= 397
            and ways.on_map((tx - 1, ty - 1))
            and ways.on_map((tx + 1, ty + 1))
            and ways.on_map((tx - 1, ty + 1))
            and ways.on_map((tx + 1, ty - 1))
        ):
            c0 = (ty + 2) * wide + tx + 2
            for off in ways.AROUND:
                c = c0 + off
                fights[c] = fights_get(c, 0) + takes
            return
        row_fn = ways.row
        y0 = ty - reach
        if y0 < 0:
            y0 = 0
        y1 = ty + reach
        if y1 >= ways.SIZE:
            y1 = ways.SIZE - 1
        x0 = tx - reach
        x1 = tx + reach
        for y in range(y0, y1 + 1):
            first, last = row_fn(y)
            lx = x0 if x0 >= first else first
            rx = x1 if x1 <= last else last
            if lx <= rx:
                base = (y + 2) * wide + 2
                for c in range(base + lx, base + rx + 1):
                    fights[c] = fights_get(c, 0) + takes

    def _aim(self, hostile, kinds, around):
        """What every shooter has a free line to. Respects per-look exact LoS-sweep budgets
        (`VIEWS` for moved/invalidated shooters and `NEW_VIEWS` for fresh shooters, prioritized
        by closest distance then highest threat DPS) with strict per-seat readiness isolation so
        another observer warming shared `lines.views` never alters this seat's promotion count.

        Fresh shooters beyond `NEW_VIEWS` are NEVER dropped (Opus B1): they stay in
        `self.shooters` and contribute conservative unblocked open-range danger across their live
        weapon reach, then promote up to `NEW_VIEWS` per look to exact raycast LoS views."""
        lines, aim, left, near, last = self.lines, self.aim, VIEWS, {}, self.aim.last
        new_left = NEW_VIEWS if self._new_views is None else self._new_views
        reach_map = self.reach
        for nr, tile in hostile.items():
            reach = reach_map.get(kinds.get(nr))
            if reach and ways.on_map(tile):
                far = min((ways.apart(tile, other) for other in around), default=0)
                if far <= reach + NEAR:
                    near[nr] = far
        now, deferred, aim.last = {}, {}, {}
        seen_views, stale_views = aim._seen_views, aim._stale_views
        for nr in sorted(near, key=lambda nr: (near[nr], -TAKES.get(kinds[nr], 0.0), nr)):
            kind, cell = kinds[nr], ways.cell(hostile[nr])
            reach = reach_map[kind]
            view, (stood, before) = (cell, reach), last.get(nr, (None, None))
            if before is not None and before[1] != reach:
                before = None
            seat_known = view in seen_views
            seat_before = before if (before is not None and before in seen_views) else None
            if not seat_known and seat_before is None:
                if new_left > 0:
                    new_left -= 1
                    cells = lines.view(*view)
                    aim._mark_seen(view, cells)
                else:
                    # Conservative unblocked open-range disk until promoted on a subsequent look
                    self.shooters.append((nr, cell, kind))
                    deferred[nr] = (cell, reach, kind)
                    continue
            elif (not seat_known or view in stale_views) and stood == cell and left > 0:
                left -= 1
                cells = lines.view(*view)
                aim._mark_seen(view, cells)
            elif not seat_known:
                view = seat_before  # he walks: where he stops she looks
                cells = seen_views[view]
                seen_views.move_to_end(view)
            else:
                cells = seen_views[view]
                seen_views.move_to_end(view)
            aim.last[nr] = cell, view
            self.shooters.append((nr, cell, kind))
            now[nr] = cells, kind
        exact_views = dict.fromkeys(view for _, view in aim.last.values())
        aim._trim_seen(exact_views)
        lines.keep(exact_views, place=self._place)
        aim.set(now, deferred=deferred)

    def _who_overridden(self):
        """True when explicit shooter-mask overrides or a replaced `self.who` diverge from `self.aim._takes_tenths`."""
        return bool(
            self.aim._who_mutated
            or self.who is not self.aim.who
            or getattr(self.who, "_overrides", None)
        )

    def harm(self, tile):
        """The health a man on this tile loses in a tick, or all of them who stand around it."""
        return self._harm(ways.cell(tile)) if ways.on_map(tile) else 0.0

    def _harm(self, cell):
        seen = self.level[cell]
        if seen:
            aim = self.aim
            if aim._takes_snap != TAKES:
                aim._sync_takes()
            if aim._takes_exact and not self._who_overridden():
                hits = SURELY[seen] * (aim._takes_tenths[cell] / 10.0)
            else:
                hits = SURELY[seen] * self.hits(self.who[cell])
        else:
            hits = 0.0
        return hits + self.fights.get(cell, 0.0) + self.heat.get(cell, 0.0)

    def strikes_at(self, tile):
        """The tiles from which a man strikes somebody who stands on this one."""
        feet, (x, y), arm = self.lines.feet, tile, range(-ARM, ARM + 1)
        around = [(x + i, y + j) for j in arm for i in arm if ways.on_map((x + i, y + j))]
        return [one for one in around if abs(feet[ways.cell(one)] - feet[ways.cell(tile)]) < ABOVE]

    def on_ground(self, tile):
        """Whether somebody on this tile stands on the ground: not on a wall, a tower, a keep or stairs."""
        return not self.map.logic[ways.cell(tile)] & (WALL | KEEP | STAIRS | BUILT)

    def hidden(self, tile):
        """Whether nobody sees an assassin there, and nobody is about to."""
        return not self.level[ways.cell(tile)]

    def shot(self, tile):
        """Whether a shooter of theirs has a free line to it."""
        cell = ways.cell(tile)
        if not self._who_overridden():
            return self.aim._has_shot_at(cell)
        return bool(self.who[cell])

    def covered(self, tile):
        """Whether an assassin can wait there: nobody sees him, and no shooter has a free line to him, however far off he stands. Those who
        waited 22 to 28 tiles from the nearest shooter lost 12,000 to 28,060 health in each of three matches of 30.12.2026: a soldier
        walks up, sees them, and then all who have a line shoot (belege/2026-12-30_partie-probe, wo_getroffen_*.txt)."""
        return not self.level[ways.cell(tile)] and not self.shot(tile)

    def _far_off(self, cell):
        """Whether `cell` is safely outside shooter reach: empirically `FAR_OFF` tiles under Vanilla
        `REACH`, or strictly beyond every visible shooter's live effective range (`self.reach`) when
        modded/custom shooter ranges are active."""
        x, y = cell % WIDE, cell // WIDE
        if self.reach is REACH:
            return all(
                max(abs(at % WIDE - x), abs(at // WIDE - y)) >= FAR_OFF
                for _, at, _ in self.shooters
            )
        reach_map = self.reach
        for _, at, kind in self.shooters:
            r = reach_map.get(kind, 0)
            dx = at % WIDE - x
            dy = at // WIDE - y
            if dx * dx + dy * dy <= r * r:
                return False
        return True

    def safe(self, tile):
        """Whether her men can wait safely there: behind cover from every shooter (`covered`) or
        outside shooter standoff distance (`_far_off`)."""
        return self.covered(tile) or self._far_off(ways.cell(tile))

    def quiet(self, tile):
        """Whether an assassin who waits there fares hardly worse than out of sight: nobody is within 23 tiles of it. Who stood 28 to 30
        tiles from the nearest of his soldiers lost 0.48 health a tick when none had been nearer in the 800 ticks before, 0.65 when
        one had come up to 24 to 28 tiles, and 3.93 when one had come nearer than that (27.12.2026, warten_nach_naehe.txt in
        belege/2026-12-26_raubzug). A tile where they wait already is not left for less."""
        return self.level[ways.cell(tile)] < CLOSE

    def sides(self, house):
        """[(what it costs a man in a tick, tile)] of the tiles from which a house can be torn down. They strike from its four
        sides, never from a corner (3592 looks to 7, daneben_und_schlaegt_nicht.txt)."""
        if house.number not in self.beside:
            self.beside[house.number] = [
                (self._harm(ways.cell(tile)), tile) for tile in sides(house, self.map)
            ]
        return self.beside[house.number]

    def exactly(self, tile):
        """harm() by the game's own line from every shooter to this tile. Beside a house it is the house itself that covers a
        man, and there the quick view errs at more tiles than elsewhere."""
        if tile not in self.exact:
            cell = ways.cell(tile)
            level, hits = self.level[cell], 0.0
            if level:
                hits = SURELY[level] * sum(
                    TAKES[kind]
                    for _, shooter, kind in self.shooters
                    if self._reaches(shooter, cell, kind) and self.lines.open(shooter, cell)
                )
            self.exact[tile] = hits + self.fights.get(cell, 0.0) + self.heat.get(cell, 0.0)
        return self.exact[tile]

    def burns(self, tile):
        """The health fire takes off everybody on this tile in a tick (heat())."""
        return self.heat.get(ways.cell(tile), 0.0)

    def fire_near(self, tile, far):
        """Whether something burns no farther than so many tiles from this one."""
        return any(ways.apart(ways.tile_of(cell), tile) <= far for cell in self.heat)

    def _reaches(self, shooter, cell, kind):
        x, y = shooter % WIDE - cell % WIDE, shooter // WIDE - cell // WIDE
        reach = self.reach[kind]
        return x * x + y * y <= reach * reach

    # --- ways ---

    def marks(self, tile):
        """The shooters who shoot at a man on this tile, as bits, for fire(): they have a free line to him, and somebody is near
        enough to see him. Each shooter has a bit for every stretch of volley.RATES, and here the one for the tiles between
        the two is set. So the marks of several tiles put together tell from how near he shoots."""
        marks = self.marked.get(tile)
        if marks is None:
            if not self.shows(tile):
                self.marked[tile] = 0
                return 0
            if getattr(self.sees, "__func__", None) is Scene.sees and self.posts is None:
                who = self.who[ways.cell(tile)]
                if not who:
                    self.marked[tile] = 0
                    return 0
                meta = (len(self.shooters), FAR, self.aim._rev)
                by_bit = self._marks_by_bit
                if by_bit is None or self._marks_by_bit_meta != meta:
                    bits = self.aim.bits
                    w = len(FAR)
                    by_bit = {}
                    if FAR is _DEFAULT_FAR and w == 7:
                        for at, (nr, cell, _) in enumerate(self.shooters):
                            entry = bits.get(nr)
                            if entry is not None:
                                across, down = ways.tile_of(cell)
                                chunk_idx, rem_at = divmod(at, 8)
                                by_bit[entry[0]] = (chunk_idx, rem_at * 7, across, down)
                    else:
                        for at, (nr, cell, _) in enumerate(self.shooters):
                            entry = bits.get(nr)
                            if entry is not None:
                                across, down = ways.tile_of(cell)
                                by_bit[entry[0]] = (at * w, across, down)
                    self._marks_by_bit = by_bit
                    self._marks_by_bit_meta = meta
                x, y = tile
                left = who
                if FAR is _DEFAULT_FAR and len(FAR) == 7:
                    f0, f1, f2, f3, f4, f5 = (
                        _FAR_SQ[0],
                        _FAR_SQ[1],
                        _FAR_SQ[2],
                        _FAR_SQ[3],
                        _FAR_SQ[4],
                        _FAR_SQ[5],
                    )
                    last_n = len(_FAR_SQ) - 1
                    chunks = {}
                    max_chunk = -1
                    while left:
                        low = left & -left
                        bit = low.bit_length() - 1
                        left ^= low
                        info = by_bit.get(bit)
                        if info is not None:
                            cidx, sub_shift, across, down = info
                            dx = across - x
                            dy = down - y
                            d2 = dx * dx + dy * dy
                            if d2 <= f0:
                                near = 0
                            elif d2 <= f1:
                                near = 1
                            elif d2 <= f2:
                                near = 2
                            elif d2 <= f3:
                                near = 3
                            elif d2 <= f4:
                                near = 4
                            elif d2 <= f5:
                                near = 5
                            else:
                                near = last_n
                            chunks[cidx] = chunks.get(cidx, 0) | (1 << (sub_shift + near))
                            if cidx > max_chunk:
                                max_chunk = cidx
                    if max_chunk < 0:
                        marks = 0
                    elif max_chunk == 0:
                        marks = chunks[0]
                    else:
                        buf = bytearray((max_chunk + 1) * 7)
                        for cidx, cval in chunks.items():
                            off = cidx * 7
                            buf[off : off + 7] = cval.to_bytes(7, "little")
                        marks = int.from_bytes(buf, "little")
                else:
                    marks = 0
                    far_sq = tuple(most * most for most in FAR)
                    last_n = len(far_sq) - 1
                    while left:
                        low = left & -left
                        bit = low.bit_length() - 1
                        left ^= low
                        info = by_bit.get(bit)
                        if info is not None:
                            shift, across, down = info
                            dx = across - x
                            dy = down - y
                            d2 = dx * dx + dy * dy
                            near = next((n for n, m2 in enumerate(far_sq) if d2 <= m2), last_n)
                            marks |= 1 << (shift + near)
                self.marked[tile] = marks
                return marks
            marks, sees = 0, self.sees(tile)
            if sees:
                w = len(FAR)
                last_n = w - 1
                for at, (nr, _, _) in enumerate(self.shooters):
                    seen_s = sees.get(nr)
                    if seen_s is not None:
                        far = seen_s[1]
                        near = next((n for n, most in enumerate(FAR) if far <= most), last_n)
                        marks |= 1 << at * w + near
            self.marked[tile] = marks
        return marks

    def _ensure_shooter_rates(self):
        w = len(FAR)
        rates = self._shooter_rates
        if rates is None or len(rates) != len(self.shooters) or self._shooter_rates_far is not FAR:
            reach = self.reach
            rates = tuple(
                tuple(
                    volley.rate(kind, min(FAR[n], reach[kind]), max_range=reach[kind])
                    for n in range(w)
                )
                for _, _, kind in self.shooters
            )
            self._shooter_rates = rates
            self._shooter_rates_far = FAR
            self._flat_shooter_rates = None
            self._shooter_full_mask = (1 << (len(rates) * w)) - 1 if rates else 0
            self._fire_bases.clear()
        return rates

    def _can_use_native_bands(self):
        return (
            _native is not None
            and _native.enabled()
            and getattr(self.marks, "__func__", None) is Scene.marks
            and getattr(self.sees, "__func__", None) is Scene.sees
            and getattr(self.fire, "__func__", None) is Scene.fire
            and not self._who_overridden()
            and self.posts is None
            and not self.marked
        )

    def _compute_tile_bands_native(self, unique_tiles):
        """Compute `(k_active, w, flat_rates, fewer, tile_to_idx, tile_bands, tile_has_fire, tile_fire_1)`
        directly via Rust `cover_tile_bands`, bypassing multi-kilobit `Scene.marks` bitsets."""
        if _native is None or not _native.enabled():
            return None
        rates = self._ensure_shooter_rates()
        w = len(FAR)
        n_shooters = len(self.shooters)
        tile_to_idx = {tile: idx for idx, tile in enumerate(unique_tiles)}
        n_tiles = len(unique_tiles)
        if n_tiles == 0 or n_shooters == 0:
            return (
                0,
                w,
                array("d"),
                float(volley.FEWER),
                tile_to_idx,
                bytearray(),
                bytearray(n_tiles),
                array("d", [0.0] * n_tiles),
            )
        all_rates = self._flat_shooter_rates
        if all_rates is None:
            all_rates = array("d")
            for row in rates:
                all_rates.extend(row)
            self._flat_shooter_rates = all_rates
        far_sq = array("i", _FAR_SQ if FAR is _DEFAULT_FAR else (m * m for m in FAR))
        meta = (n_shooters, self.aim._rev)
        pack = self._native_band_pack
        if pack is None or self._native_band_pack_meta != meta:
            aim = self.aim
            bits = aim.bits
            last = aim.last
            seen_views = aim._seen_views
            deferred_map = aim._deferred
            grouped_views = {}  # id(cells) -> [cells, vinfo, [(at, sx, sy), ...]]
            def_at = array("i")
            def_sx = array("i")
            def_sy = array("i")
            def_dx = array("i")
            def_dy = array("i")
            def_reach = array("i")
            for at, (nr, s_cell, _kind) in enumerate(self.shooters):
                entry = bits.get(nr)
                if entry is None:
                    continue
                sy, sx = divmod(s_cell, WIDE)
                cells = entry[1]
                if cells is not None:
                    cid = id(cells)
                    rec = grouped_views.get(cid)
                    if rec is None:
                        vinfo = None
                        lrec = last.get(nr)
                        if lrec is not None and seen_views.get(lrec[1]) is cells:
                            vinfo = lrec[1]
                        grouped_views[cid] = [cells, vinfo, [(at, sx, sy)]]
                    else:
                        rec[2].append((at, sx, sy))
                        if rec[1] is None:
                            lrec = last.get(nr)
                            if lrec is not None and seen_views.get(lrec[1]) is cells:
                                rec[1] = lrec[1]
                else:
                    d = deferred_map.get(nr)
                    if d is not None:
                        d_cell, reach = d[1], d[2]
                        dy, dx = divmod(d_cell, WIDE)
                        def_at.append(at)
                        def_sx.append(sx)
                        def_sy.append(sy)
                        def_dx.append(dx)
                        def_dy.append(dy)
                        def_reach.append(reach)
            view_arrays = []
            view_bbox_has = bytearray()
            view_vx = array("i")
            view_vy = array("i")
            view_reach = array("i")
            view_sh_off = array("i", [0])
            exact_sh_at = array("i")
            exact_sh_sx = array("i")
            exact_sh_sy = array("i")
            for cells, vinfo, sh_list in grouped_views.values():
                if not (isinstance(cells, array) and cells.typecode == "i" and cells.itemsize == 4):
                    cells = array("i", cells)
                view_arrays.append(cells)
                if vinfo is not None:
                    v_cell, v_r = vinfo
                    vy, vx = divmod(v_cell, WIDE)
                    view_bbox_has.append(1)
                    view_vx.append(vx)
                    view_vy.append(vy)
                    view_reach.append(v_r)
                else:
                    view_bbox_has.append(0)
                    view_vx.append(0)
                    view_vy.append(0)
                    view_reach.append(0)
                for at, sx, sy in sh_list:
                    exact_sh_at.append(at)
                    exact_sh_sx.append(sx)
                    exact_sh_sy.append(sy)
                view_sh_off.append(len(exact_sh_at))
            pack = (
                view_arrays,
                view_bbox_has,
                view_vx,
                view_vy,
                view_reach,
                view_sh_off,
                exact_sh_at,
                exact_sh_sx,
                exact_sh_sy,
                def_at,
                def_sx,
                def_sy,
                def_dx,
                def_dy,
                def_reach,
            )
            self._native_band_pack = pack
            self._native_band_pack_meta = meta
        (
            view_arrays,
            view_bbox_has,
            view_vx,
            view_vy,
            view_reach,
            view_sh_off,
            exact_sh_at,
            exact_sh_sx,
            exact_sh_sy,
            def_at,
            def_sx,
            def_sy,
            def_dx,
            def_dy,
            def_reach,
        ) = pack
        link_nz = self.aim._link_nz() if def_at else None
        tile_cells = array("i", (ways.cell(t) for t in unique_tiles))
        res = _native.cover_tile_bands(
            self.level,
            SHOWS,
            link_nz,
            tile_cells,
            n_shooters,
            far_sq,
            all_rates,
            float(volley.FEWER),
            view_arrays,
            view_bbox_has,
            view_vx,
            view_vy,
            view_reach,
            view_sh_off,
            exact_sh_at,
            exact_sh_sx,
            exact_sh_sy,
            def_at,
            def_sx,
            def_sy,
            def_dx,
            def_dy,
            def_reach,
        )
        if res is None:
            return None
        active_ats, tile_bands, tile_has_fire, tile_fire_1 = res
        flat_rates = array("d")
        for at in active_ats:
            flat_rates.extend(rates[at])
        return (
            len(active_ats),
            w,
            flat_rates,
            float(volley.FEWER),
            tile_to_idx,
            tile_bands,
            tile_has_fire,
            tile_fire_1,
        )

    def _fire_entry(self, marks):
        entry = self.taken.get(marks)
        if entry is not None:
            return entry
        rates = self._ensure_shooter_rates()
        w = len(FAR)
        n_rates = len(rates)
        if w == 7 and marks.bit_length() > 128:
            # 8 shooters = 56 bits = 7 bytes per chunk: avoids O(K) multi-kilobit shifts/XORs
            raw_len = ((marks.bit_length() + 55) // 56) * 7
            raw = marks.to_bytes(raw_len, "little")
            low7 = _LOW_BIT_7
            from_bytes = int.from_bytes
            takes, number = 0.0, 0
            at_base = 0
            for pos in range(0, raw_len, 7):
                if at_base >= n_rates:
                    break
                chunk = from_bytes(raw[pos : pos + 7], "little")
                if chunk:
                    limit = min(8, n_rates - at_base)
                    for j in range(limit):
                        own = chunk & 127
                        if own:
                            takes += rates[at_base + j][low7[own]]
                            number += 1
                        chunk >>= 7
                        if not chunk:
                            break
                at_base += 8
            entry = (takes, number)
            self.taken[marks] = entry
            return entry
        mask_w = (1 << w) - 1
        takes, number, left = 0.0, 0, marks
        while left:
            low = left & -left
            at = (low.bit_length() - 1) // w
            if at >= n_rates:
                break
            shift = at * w
            own = (left >> shift) & mask_w
            near = (own & -own).bit_length() - 1
            takes += rates[at][near]
            number += 1
            left ^= own << shift
        entry = (takes, number)
        self.taken[marks] = entry
        return entry

    def _fire_base(self, was):
        """Precompute exact dominated-mask descriptor for fast `fire(was | who, men)` queries."""
        fb = self._fire_bases.get(was)
        if fb is not None:
            return fb
        rates = self._ensure_shooter_rates()
        w = len(FAR)
        n_rates = len(rates)
        mask_w = (1 << w) - 1
        base_takes, base_number = 0.0, 0
        dom = 0
        near_rate = {}
        if w == 7 and was.bit_length() > 128:
            raw_len = ((was.bit_length() + 55) // 56) * 7
            raw = was.to_bytes(raw_len, "little")
            low7 = _LOW_BIT_7
            from_bytes = int.from_bytes
            dom_buf = bytearray(raw_len)
            at_base = 0
            for pos in range(0, raw_len, 7):
                if at_base >= n_rates:
                    break
                chunk = from_bytes(raw[pos : pos + 7], "little")
                if chunk:
                    dom_chunk = 0
                    limit = min(8, n_rates - at_base)
                    for j in range(limit):
                        own = chunk & 127
                        if own:
                            near = low7[own]
                            at = at_base + j
                            r_val = rates[at][near]
                            base_takes += r_val
                            base_number += 1
                            dom_chunk |= ((1 << (7 - near)) - 1) << (j * 7 + near)
                            if near > 0:
                                near_rate[at] = r_val
                        chunk >>= 7
                        if not chunk:
                            break
                    dom_buf[pos : pos + 7] = dom_chunk.to_bytes(7, "little")
                at_base += 8
            dom = from_bytes(dom_buf, "little")
        else:
            left = was
            while left:
                low = left & -left
                at = (low.bit_length() - 1) // w
                if at >= n_rates:
                    break
                shift = at * w
                own = (left >> shift) & mask_w
                near = (own & -own).bit_length() - 1
                r_val = rates[at][near]
                base_takes += r_val
                base_number += 1
                dom |= ((1 << (w - near)) - 1) << (shift + near)
                if near > 0:
                    near_rate[at] = r_val
                left ^= own << shift
        inv_dom = self._shooter_full_mask ^ dom
        self.taken[was] = (base_takes, base_number)
        fb = (base_takes, base_number, inv_dom, near_rate, rates, w, n_rates, mask_w)
        if len(self._fire_bases) >= 2048:
            self._fire_bases.clear()
        self._fire_bases[was] = fb
        return fb

    @staticmethod
    def _fire_with_base(fb, who, men=1):
        """Exact `fire(was | who, men)` using precomputed `_fire_base(was)` in O(|new_or_closer_bits|)."""
        base_takes, base_number, inv_dom, near_rate, rates, w, n_rates, mask_w = fb
        diff = who & inv_dom
        if not diff:
            takes, number = base_takes, base_number
        else:
            takes, number = base_takes, base_number
            left = diff
            while left:
                low = left & -left
                bit = low.bit_length() - 1
                at = bit // w
                if at >= n_rates:
                    break
                shift = at * w
                near = bit - shift
                r_new = rates[at][near]
                r_old = near_rate.get(at)
                if r_old is None:
                    takes += r_new
                    number += 1
                else:
                    takes += r_new - r_old
                left ^= low
                if left:
                    rem = (left >> shift) & mask_w
                    if rem:
                        left ^= rem << shift
        if number <= men:
            return takes
        return takes * (number / men) ** -volley.FEWER

    def _fire_entry_chunks(self, marks, active_chunks, raw_len):
        """Exact `_fire_entry(marks)` scanning only `active_chunks` (non-zero 7-byte chunk offsets)."""
        entry = self.taken.get(marks)
        if entry is not None:
            return entry
        rates = self._ensure_shooter_rates()
        n_rates = len(rates)
        raw = marks.to_bytes(raw_len, "little")
        low7 = _LOW_BIT_7
        from_bytes = int.from_bytes
        takes, number = 0.0, 0
        for pos, at_base in active_chunks:
            chunk = from_bytes(raw[pos : pos + 7], "little")
            if chunk:
                limit = 8 if at_base + 8 <= n_rates else n_rates - at_base
                for j in range(limit):
                    own = chunk & 127
                    if own:
                        takes += rates[at_base + j][low7[own]]
                        number += 1
                    chunk >>= 7
                    if not chunk:
                        break
        entry = (takes, number)
        self.taken[marks] = entry
        return entry

    def _make_more_tracker(self, unique_whos, all_union=0):
        """Build an exact incremental shooter-band tracker for `wave._waves` `more_runs` scoring.

        Compacts to only shooters present in `all_union` / `unique_whos` (critical for FFA8 where
        only ~110 of 768 shooters see a given enemy's castle), pre-decodes each `who_u` once, and
        updates `(takes(was | who_u), number(was | who_u))` in O(|improved_shooters| * |active_whos|).
        """
        rates = self._ensure_shooter_rates()
        w = len(FAR)
        n_rates = len(rates)
        m = len(unique_whos)
        if not n_rates or not m:
            return None
        mask_w = (1 << w) - 1
        union_mask = all_union
        for who in unique_whos:
            union_mask |= who
        if not union_mask:
            return None

        # Compact active shooter indices and active 7-byte chunk offsets
        active_chunks = None
        raw_len = 0
        active_ats = []
        low7 = _LOW_BIT_7
        from_bytes = int.from_bytes
        if w == 7 and union_mask.bit_length() > 128:
            raw_len = ((union_mask.bit_length() + 55) // 56) * 7
            u_raw = union_mask.to_bytes(raw_len, "little")
            chunks_list = []
            at_base = 0
            for pos in range(0, raw_len, 7):
                if at_base >= n_rates:
                    break
                chunk = from_bytes(u_raw[pos : pos + 7], "little")
                if chunk:
                    chunks_list.append((pos, at_base))
                    limit = 8 if at_base + 8 <= n_rates else n_rates - at_base
                    for j in range(limit):
                        if chunk & 127:
                            active_ats.append(at_base + j)
                        chunk >>= 7
                        if not chunk:
                            break
                at_base += 8
            active_chunks = tuple(chunks_list)
        else:
            left = union_mask
            while left:
                low = left & -left
                at = (low.bit_length() - 1) // w
                if at >= n_rates:
                    break
                active_ats.append(at)
                shift = at * w
                own = (left >> shift) & mask_w
                left ^= own << shift

        k_active = len(active_ats)
        if not k_active:
            return None
        at_to_idx = {at: idx for idx, at in enumerate(active_ats)}
        compact_rates = tuple(rates[at] for at in active_ats)
        # Exact power-of-two integer scaling so incremental parent deltas have ZERO
        # multi-generation floating-point drift (exact IEEE-754 tie parity with Rust/ref).
        shift = 52
        for row in compact_rates:
            for r in row:
                if r > 0.0:
                    _m, exp = math.frexp(r)
                    need = 53 - exp
                    if need > shift:
                        shift = need
        if shift > 64:
            return None
        inv_scale = math.ldexp(1.0, -shift)
        compact_rates_int = tuple(
            tuple(int(math.ldexp(r, shift)) for r in row) for row in compact_rates
        )
        shooter_users_lists = [[] for _ in range(k_active)]
        base_u_takes_int = [0] * m
        base_u_num = [0] * m
        for u, who in enumerate(unique_whos):
            if not who:
                continue
            takes_i, number = 0, 0
            if active_chunks is not None:
                raw = who.to_bytes(raw_len, "little")
                for pos, at_base in active_chunks:
                    chunk = from_bytes(raw[pos : pos + 7], "little")
                    if chunk:
                        limit = 8 if at_base + 8 <= n_rates else n_rates - at_base
                        for j in range(limit):
                            own = chunk & 127
                            if own:
                                near = low7[own]
                                idx = at_to_idx[at_base + j]
                                r_i = compact_rates_int[idx][near]
                                shooter_users_lists[idx].append((near, u, r_i))
                                takes_i += r_i
                                number += 1
                            chunk >>= 7
                            if not chunk:
                                break
            else:
                left = who
                while left:
                    low = left & -left
                    at = (low.bit_length() - 1) // w
                    if at >= n_rates:
                        break
                    shift_b = at * w
                    own = (left >> shift_b) & mask_w
                    near = (own & -own).bit_length() - 1
                    idx = at_to_idx[at]
                    r_i = compact_rates_int[idx][near]
                    shooter_users_lists[idx].append((near, u, r_i))
                    takes_i += r_i
                    number += 1
                    left ^= own << shift_b
            base_u_takes_int[u] = takes_i
            base_u_num[u] = number
            self.taken[who] = (takes_i * inv_scale, number)
        shooter_users = tuple(tuple(sorted(lst)) for lst in shooter_users_lists)
        pow1 = _pow_table(1, k_active)
        base_u_h1 = tuple(
            (ti * inv_scale) if n <= 1 else (ti * inv_scale) * pow1[n]
            for ti, n in zip(base_u_takes_int, base_u_num, strict=True)
        )
        return _SceneMoreTracker(
            self,
            compact_rates_int,
            inv_scale,
            w,
            n_rates,
            k_active,
            mask_w,
            self._shooter_full_mask,
            at_to_idx,
            active_chunks,
            raw_len,
            shooter_users,
            base_u_takes_int,
            base_u_num,
            base_u_h1,
        )

    def _pack_const_wave_inputs(self, offer_items):
        """Pack active shooter rates and per-side band bytes for native `wave_run_const_sides`."""
        rates = self._ensure_shooter_rates()
        w = len(FAR)
        n_rates = len(rates)
        n_offers = len(offer_items)
        max_sides = max(len(o.sides) for _, o in offer_items)
        mask_w = (1 << w) - 1
        union_mask = 0
        for _, offer in offer_items:
            for way, at_m in offer.sides:
                if way:
                    for wm in way:
                        if wm != at_m:
                            return None
                union_mask |= at_m
        active_chunks = None
        raw_len = 0
        active_ats = []
        low7 = _LOW_BIT_7
        from_bytes = int.from_bytes
        if union_mask:
            if w == 7 and union_mask.bit_length() > 128:
                raw_len = ((union_mask.bit_length() + 55) // 56) * 7
                u_raw = union_mask.to_bytes(raw_len, "little")
                chunks_list = []
                at_base = 0
                for pos in range(0, raw_len, 7):
                    if at_base >= n_rates:
                        break
                    chunk = from_bytes(u_raw[pos : pos + 7], "little")
                    if chunk:
                        chunks_list.append((pos, at_base))
                        limit = 8 if at_base + 8 <= n_rates else n_rates - at_base
                        for j in range(limit):
                            if chunk & 127:
                                active_ats.append(at_base + j)
                            chunk >>= 7
                            if not chunk:
                                break
                    at_base += 8
                active_chunks = tuple(chunks_list)
            else:
                left = union_mask
                while left:
                    low = left & -left
                    at = (low.bit_length() - 1) // w
                    if at >= n_rates:
                        break
                    active_ats.append(at)
                    shift = at * w
                    own = (left >> shift) & mask_w
                    left ^= own << shift
        k_active = len(active_ats)
        at_to_idx = {at: idx for idx, at in enumerate(active_ats)}
        flat_rates = array("d")
        for at in active_ats:
            flat_rates.extend(rates[at])
        nm = n_offers * max_sides
        side_bands = bytearray([w] * (nm * k_active)) if k_active > 0 else bytearray()
        side_has_fire = bytearray(nm)
        way_lens = array("i", bytes(4 * nm))
        decoded_cache = {}
        for i, (_, offer) in enumerate(offer_items):
            base_s = i * max_sides
            for s_idx, (way, at_m) in enumerate(offer.sides):
                slot = base_s + s_idx
                way_lens[slot] = len(way)
                if at_m and k_active > 0:
                    side_has_fire[slot] = 1
                    row_b = decoded_cache.get(at_m)
                    if row_b is None:
                        row_b = bytearray([w] * k_active)
                        if active_chunks is not None:
                            raw = at_m.to_bytes(raw_len, "little")
                            for pos, at_base in active_chunks:
                                chunk = from_bytes(raw[pos : pos + 7], "little")
                                if chunk:
                                    limit = 8 if at_base + 8 <= n_rates else n_rates - at_base
                                    for j in range(limit):
                                        own = chunk & 127
                                        if own:
                                            row_b[at_to_idx[at_base + j]] = low7[own]
                                        chunk >>= 7
                                        if not chunk:
                                            break
                        else:
                            left = at_m
                            while left:
                                low = left & -left
                                at = (low.bit_length() - 1) // w
                                if at >= n_rates:
                                    break
                                shift = at * w
                                own = (left >> shift) & mask_w
                                row_b[at_to_idx[at]] = (own & -own).bit_length() - 1
                                left ^= own << shift
                        decoded_cache[at_m] = row_b
                    dst_off = slot * k_active
                    side_bands[dst_off : dst_off + k_active] = row_b
        return (
            k_active,
            w,
            flat_rates,
            float(volley.FEWER),
            max_sides,
            way_lens,
            side_bands,
            side_has_fire,
        )

    def fire(self, marks, men=1):
        """The health so many men lose in a tick, all of them together, whom the shooters with these marks() see, each man at least
        one of them: every shooter takes the nearest he sees, and where there are more shooters than men some aim at the
        same one (volley.alone)."""
        takes, number = self._fire_entry(marks)
        if number <= men:
            return takes
        return takes * (number / men) ** -volley.FEWER

    def shoot(self, marks):
        """The shooters with these marks(), as tree() wants those who are `drawn`."""
        drawn = 0
        bits = self.aim.bits
        for at, (nr, _, _) in enumerate(self.shooters):
            if marks >> at * len(FAR) & (1 << len(FAR)) - 1:
                entry = bits.get(nr)
                if entry is not None:
                    drawn |= 1 << entry[0]
        return drawn

    def shows(self, tile):
        """Whether somebody is so near to this tile that he sees an assassin there."""
        return self.level[ways.cell(tile)] >= SHOWS

    def sees(self, tile):
        """The shooters who have a free line to a man on this tile, as volley.py wants them: {unit: (his kind, how many tiles he is
        away)}. At an assassin they shoot where one shows()."""
        who = self.who[ways.cell(tile)]
        if not who:
            return {}
        if self.posts is None:
            bits = self.aim.bits
            self.posts = [
                (bits[nr][0], nr, kind, *ways.tile_of(cell))
                for nr, cell, kind in self.shooters
                if nr in bits
            ]
            self._posts_by_bit = {post[0]: post for post in self.posts}
        by_bit = self._posts_by_bit
        if by_bit is None:
            by_bit = self._posts_by_bit = {post[0]: post for post in self.posts}
        x, y = tile
        out = {}
        left = who
        hypot = math.hypot
        while left:
            low = left & -left
            bit = low.bit_length() - 1
            left ^= low
            post = by_bit.get(bit)
            if post is not None:
                _, nr, kind, across, down = post
                out[nr] = (kind, hypot(across - x, down - y))
        return out

    def march(self, start, goals, keep, walls=True, *, on_foot=True):
        """The game's way to the nearest of these tiles, out of sight of everybody who stands far from this keep and around the
        flames where that can be: from one end of the map to the other, quickly. When none leads there on foot, over his
        walls (`walls`: not when it is only asked for one on foot): so the game leads assassins who are told to attack. As
        paced() has it. None when no way leads to any of them."""
        keep_t = tuple(keep)
        tries = self._march_others.get(keep_t)
        if tries is None:
            by_row = self._seen_by_row
            if by_row is None:
                seen_mask = self.level.translate(_NONZERO_TO_ONE)
                find = seen_mask.find
                rows_list = []
                pos = find(1)
                while pos != -1:
                    r = pos // WIDE
                    row_end = (r + 1) * WIDE
                    y = r - 2
                    row_base = r * WIDE + 2
                    row_cells = []
                    while pos != -1 and pos < row_end:
                        row_cells.append(pos)
                        pos = find(1, pos + 1)
                    rows_list.append((y, row_base, array("i", row_cells)))
                by_row = tuple(rows_list)
                self._seen_by_row = by_row
            kx, ky = keep_t
            lo_x, hi_x = kx - HIS_EYES, kx + HIS_EYES
            lo_y, hi_y = ky - HIS_EYES, ky + HIS_EYES
            others_arr = array("i")
            for y, row_base, row_cells in by_row:
                if y < lo_y or y > hi_y:
                    others_arr.extend(row_cells)
                else:
                    lo_c = row_base + lo_x
                    hi_c = row_base + hi_x
                    for c in row_cells:
                        if c < lo_c or c > hi_c:
                            others_arr.append(c)
            gates_set = self.gates
            gates_entry = (gates_set, array("i", gates_set))
            tries = [gates_entry]
            base_set = gates_set
            if self.heat:
                base_set = gates_set | self.heat.keys()
                tries.insert(0, (base_set, array("i", base_set)))
            if others_arr:
                if base_set:
                    comb_arr = array("i", others_arr)
                    comb_arr.extend(base_set)
                else:
                    comb_arr = others_arr
                shut_obj = _MarchShut(self.level, lo_x, hi_x, lo_y, hi_y, base_set, comb_arr)
                tries.insert(0, (shut_obj, comb_arr))
            self._march_others[keep_t] = tries
        start = self.map.footing(tuple(start), start, ASSASSIN)
        nearest_fn = getattr(self.map.nearest, "__func__", None)
        native_nearest = (
            nearest_fn is ways.Ways.nearest
            or getattr(nearest_fn, "__qualname__", None) == "Ways.nearest"
        )

        def led(shut_entry, climbs=False):
            if native_nearest:
                return self.map.nearest(
                    ASSASSIN, start, goals, climbs=climbs, _shut_cells=shut_entry
                )
            return self.map.nearest(
                ASSASSIN,
                start,
                goals,
                closed=[ways.tile_of(c) for c in shut_entry[1]],
                climbs=climbs,
            )

        if on_foot:
            way = led(tries[0])
            if not way and len(tries) > 1:
                # where nobody gets there around the gates alone, nobody does around more: a look over the whole map each
                least = led(tries[-1])
                way = least and (next(filter(None, map(led, tries[1:-1])), None) or least)
            if way:
                return self.paced(way.tiles)
        if not walls:
            return None
        for shut_entry in tries:
            way = led(shut_entry, climbs=True)
            if way:
                return self.paced(self._walked(way.tiles, shut_entry))
        return None

    def _walked(self, tiles, shut_entry):
        """A way over walls, on foot as far as they get so. The game takes a climb for a step like any other: from inside her
        castle it leads them over her own wall where that is shorter than through her gate."""
        steps = enumerate(zip(tiles, tiles[1:], strict=False))
        for at in [at for at, (one, two) in steps if self._hangs(one, two)][::-1]:
            if (
                isinstance(shut_entry, tuple)
                and len(shut_entry) == 2
                and isinstance(shut_entry[1], array)
            ):
                way = self.map.nearest(ASSASSIN, tiles[0], [tiles[at]], _shut_cells=shut_entry)
            else:
                way = self.map.nearest(ASSASSIN, tiles[0], [tiles[at]], closed=shut_entry)
            if way:
                return [*way.tiles, *tiles[at + 1 :]]
        return tiles

    def tree(
        self,
        start,
        price,
        goals=(),
        most=math.inf,
        within=None,
        drawn=0,
        share=0.0,
        climbs=False,
        men=1,
    ):
        """The ways from a tile on which her men lose least: a Tree. `price`: the health a tick is worth to them, for the way
        costs them time, too; `men`: how many go there together - an arrow hits one of them, a flame all. `goals`: groups of
        tiles, the sides of one house each. It ends a little after one tile of each group is met, or after so many tiles;
        without either it covers all the ground they get to.
        `within`: (a tile, how far around it they may go).
        `drawn`: the shooters, as bits, who have somebody else to shoot at: of what these take only the `share` counts.
        `climbs`: over walls, too. The game leads her men so only when no way on foot leads to whom they attack."""
        level, who, fights, hits, others = self.level, self.who, self.fights, self.hits, ~drawn
        heat = self.heat
        self.aim._sync_takes()
        who_overridden = self._who_overridden()
        use_fast_tt = self.aim._takes_exact and not who_overridden
        if use_fast_tt:
            tt = self.aim._takes_tenths
            if drawn:
                drawn_tt = array("i", bytes(4 * CELLS))
                drawn_def_diff = None
                drawn_lo, drawn_hi = CELLS, 0
                for nr, entry in self.aim.bits.items():
                    if drawn >> entry[0] & 1:
                        t10 = entry[3] if len(entry) >= 4 else self.aim._tenths(entry[2])
                        if t10 is None:
                            use_fast_tt = False
                            break
                        if t10:
                            if entry[1] is not None:
                                for c in entry[1]:
                                    drawn_tt[c] += t10
                            else:
                                d = self.aim._deferred.get(nr)
                                if d is not None:
                                    if drawn_def_diff is None:
                                        drawn_def_diff = [0] * (CELLS + 1)
                                    b_lo, b_hi = _stamp_disk_r2(
                                        drawn_def_diff, d[1], d[2] * d[2], t10
                                    )
                                    if b_lo < drawn_lo:
                                        drawn_lo = b_lo
                                    if b_hi > drawn_hi:
                                        drawn_hi = b_hi
                if use_fast_tt and drawn_def_diff is not None and drawn_lo < drawn_hi:
                    link_nz = self.lines.link_nz()
                    acc_d = map(
                        mul,
                        accumulate(drawn_def_diff[drawn_lo:drawn_hi]),
                        link_nz[drawn_lo:drawn_hi],
                    )
                    drawn_tt[drawn_lo:drawn_hi] = array(
                        "i", map(add, drawn_tt[drawn_lo:drawn_hi], acc_d)
                    )
            else:
                drawn_tt = None

        if use_fast_tt and drawn_tt is None:

            def tick(cell):
                harm, seen = fights.get(cell, 0.0), level[cell]
                if cell in heat:
                    harm += men * heat[cell]
                if seen:
                    harm += SURELY[seen] * (tt[cell] / 10.0)
                return price + harm

        elif use_fast_tt:

            def tick(cell):
                harm, seen = fights.get(cell, 0.0), level[cell]
                if cell in heat:
                    harm += men * heat[cell]
                if seen:
                    dt = drawn_tt[cell]
                    take = ((tt[cell] - dt) / 10.0) + share * (dt / 10.0)
                    harm += SURELY[seen] * take
                return price + harm

        else:

            def tick(cell):
                harm, seen = fights.get(cell, 0.0), level[cell]
                if cell in heat:
                    harm += men * heat[cell]
                if seen:
                    shoot = who[cell]
                    take = hits(shoot & others) + share * hits(shoot & drawn)
                    harm += SURELY[seen] * take
                return price + harm

        def step(cell):
            return PACE * tick(cell)

        def climb(cell, there):
            at, after = self.map.hangs(cell, there)
            return at * tick(cell) + max(PACE, after) * tick(there)

        start = self.map.footing(tuple(start), start, ASSASSIN)
        start_cell = ways.cell(start)
        spare = ROUND_IT * PACE * price
        if (
            _native is not None
            and _native.enabled()
            and self.aim._takes_exact
            and not who_overridden
        ):
            drawn_shooters = None
            native_ok = True
            if drawn:
                drawn_shooters = []
                for nr, entry in self.aim.bits.items():
                    bit, cells, kind = entry[0], entry[1], entry[2]
                    if drawn >> bit & 1:
                        if cells is None:
                            cells = self.aim._deferred_cells_for(nr)
                        if not isinstance(cells, array) or cells.typecode != "i":
                            native_ok = False
                            break
                        t10 = entry[3] if len(entry) >= 4 else self.aim._tenths(kind)
                        if t10 is None:
                            native_ok = False
                            break
                        drawn_shooters.append((cells, t10))
            if native_ok:
                start_shut = start_cell in self.gates
                if not start_shut and within is not None:
                    mid, rad = within
                    low_x, high_x = max(0, mid[0] - rad), min(WIDE - 5, mid[0] + rad)
                    low_y, high_y = max(0, mid[1] - rad), min(WIDE - 5, mid[1] + rad)
                    start_shut = not (low_x <= start[0] <= high_x and low_y <= start[1] <= high_y)
                use_flood = (
                    not climbs
                    and most == math.inf
                    and not start_shut
                    and (within is None or within[1] >= 40)
                )
                over_link = self.lines.over() if climbs else None
                res = _native.cover_scene_tree(
                    self.map.link,
                    self.level,
                    self.aim._takes_tenths,
                    fights,
                    heat,
                    drawn_shooters,
                    start_cell,
                    price,
                    goals,
                    most,
                    within,
                    self.gates,
                    share,
                    men,
                    spare,
                    climbs,
                    use_flood,
                    over_link=over_link,
                    logic=self.map.logic if climbs else None,
                    height=self.map.height if climbs else None,
                )
                if res is not None:
                    costs_mv, before_view, done, order, topo = res
                    return Tree(
                        costs_mv,
                        before_view,
                        done,
                        self.paced if climbs else None,
                        order=order,
                        topo=topo,
                    )
        shut = barred(self.lines.ground(*within) if within else bytes(CELLS), self.gates)
        if (
            not climbs
            and most == math.inf
            and not shut[start_cell]
            and (within is None or within[1] >= 40)
        ):
            if within is None:
                free = level.translate(_ZERO_TO_ONE)
            else:
                safe_level = level.translate(_ZERO_TO_ONE)
                free = bytearray(CELLS)
                mid, rad = within
                low_x, high_x = max(0, mid[0] - rad), min(WIDE - 5, mid[0] + rad)
                span = high_x - low_x + 1
                if span > 0:
                    for y in range(max(0, mid[1] - rad), min(WIDE - 5, mid[1] + rad) + 1):
                        first = ways.cell((low_x, y))
                        free[first : first + span] = safe_level[first : first + span]
            for c in self.gates:
                free[c] = 0
            for c in fights:
                free[c] = 0
            for c in heat:
                free[c] = 0
            begun = flood(
                self.map.link,
                start_cell,
                free,
                PACE * price,
                step,
                goals=goals,
                spare=spare,
                shut=shut,
            )
            return grow(self.map.link, {}, step, goals, most, shut, spare, begun=begun)
        begins = {start_cell: 0.0}
        over = (self.lines.over(), climb, self.paced) if climbs else None
        return grow(self.map.link, begins, step, goals, most, shut, spare, over=over)

    def _hangs(self, one, two):
        """(The ticks somebody hangs at the wall between two tiles of a way, those until he goes on from the second); None where
        he walks from the one to the other, and between tiles that do not touch."""
        one, two = ways.cell(one), ways.cell(two)
        if two - one not in ways.OFF or self.map.link[one] >> ways.OFF.index(two - one) & 1:
            return None
        return self.map.hangs(one, two)

    def paced(self, tiles):
        """The tiles on which somebody is every PACE ticks who goes this way: the one at the foot of a wall he climbs stands there
        as often as that takes."""
        found = list(tiles[:1])
        for one, two in zip(tiles, tiles[1:], strict=False):
            at, after = self._hangs(one, two) or (0, 0)
            found += [one] * (at // PACE) + [two] * (after // PACE + 1)
        return found

    def spread(self, house, men):
        """The tiles to which so many men may go whom she tells to tear a house down: those right beside it, and where they are
        more than these the next rings around it. source: the game's code, 0x004A75B0 and 0x00524930"""
        (x, y), found, link = house.corner, {}, self.map.link
        for far in range(1, 14):
            row = range(-far, house.side + far)
            for tile in ((x + i, y + j) for i in row for j in row):
                if ways.on_map(tile) and link[ways.cell(tile)]:
                    found[tile] = far
            if len(found) >= men:
                break
        return list(found)

    def led(self, start, goal):
        """The game's own way for assassins who are told on this tile to attack who or what is there: on foot where a way leads to it,
        through a gate of his that stands open, too - the nearer ones have shut before them -, else over his walls. None when
        there is none."""
        shut = []
        for kind, cells in self.map.stands.values():
            if kind in ways.GATES and cells[0] in self.gates:
                if ways.apart(ways.tile_of(cells[0]), start) <= HEARS:
                    shut += map(ways.tile_of, cells)
        return self.map.way(ASSASSIN, start, goal, closed=shut, climbs=True)

    def ahead(self, tiles):
        """As much of a way as they walk before the first wall they climb, the tile at its foot included. An order to walk leads
        nobody over a wall, only one to attack: they need it there at the latest."""
        steps = enumerate(zip(tiles, tiles[1:], strict=False))
        foot = next((at for at, (one, two) in steps if self._hangs(one, two)), None)
        if foot is None:
            return tiles
        while (
            foot and tiles[foot - 1] == tiles[foot]
        ):  # there he stands as long as he climbs (paced)
            foot -= 1
        return tiles[: foot + 1]

    def as_led(self, tiles, lord, last=0, early=AHEAD):
        """Her way to his lord as they really go it, as paced() has it; they gather at its tile number `last`. On foot that is the way
        itself. Over his walls it is hers up to the tile where they hear the order to attack him, `early` tiles before the
        first wall and not before they have gathered; from there on the game leads them its own shortest way, whoever shoots
        at it."""
        ahead = self.ahead(tiles)
        if len(ahead) == len(tiles):
            return tiles
        at = max(last, len(ahead) - 1 - early)
        led = self.led(ahead[at], lord)
        if led and not led.climbs:
            # through a gate that stands open farther off. A house near by leads them over the walls instead (strike.py _door). She
            # reckons with the shortest way over them, a little too well: at the four such castles of 26 it takes 65, 20, 44 and
            # 33 men on that one, 79, 22, 51 and 34 by the house (DD-Berichte/SAI/belege/2026-12-27_klettern/ergebnisse/v3b_tuer.txt)
            shut = [ways.tile_of(cell) for cell in self.gates]
            led = self.map.way(ASSASSIN, ahead[at], lord, closed=shut, climbs=True)
        if not led:
            return tiles
        beside, rest = set(self.strikes_at(lord)), self.paced(led.tiles)
        end = next((n for n, tile in enumerate(rest) if tile in beside), len(rest) - 1)
        return tiles[:at] + rest[: end + 1]

    def out(self, start, price, waits=True, *, pace=PACE):
        """The way out of their sight on which her men lose least, as tiles; only the start when they are out of it. Where hardly farther
        off (ROUND_IT) house, wall or hill stand between them and every shooter, it leads there (covered), else until every shooter
        is FAR_OFF (or outside live `self.reach` under modded ranges). Whoever is to wait goes that far in any case, and stands behind
        something nearer only when he does not get there.
        `waits`: whether somebody is to wait there; else it ends out of sight (or covered within `ROUND_IT`), for what it costs to get away."""
        start = self.map.footing(tuple(start), start, ASSASSIN)
        first, link, harm, gates = ways.cell(start), self.map.link, self._harm, self.gates
        costs, before, line = {first: 0.0}, {first: None}, [(0.0, first)]
        far_span = (
            FAR_OFF
            if self.reach is REACH
            else max(
                ROUND_IT,
                max((self.reach.get(kind, 0) for _, _, kind in self.shooters), default=0) + 1,
            )
        )
        unseen = far = behind = None
        near = most = math.inf
        while line:
            cost, cell = heappop(line)
            if cost > most or (far is not None and cost > near):
                break
            if not self.level[cell]:
                unshot = (
                    not self.aim._has_shot_at(cell)
                    if not self._who_overridden()
                    else not self.who[cell]
                )
                if unshot and cost <= near:
                    if not waits or self._far_off(cell):
                        return way_to(cell, before)
                    if behind is None:
                        behind = cell
                if unseen is None:
                    unseen = cell
                    near = cost + ROUND_IT * pace * price
                    most = cost + far_span * pace * price if waits else near
                if waits and far is None and self._far_off(cell):
                    far = cell
            for off in STEPS[link[cell]]:
                there = cell + off
                if there in gates:
                    continue
                new = cost + pace * (price + harm(there))
                if new < costs.get(there, math.inf):
                    costs[there], before[there] = new, cell
                    heappush(line, (new, there))
        end = next((c for c in (far, behind, unseen) if c is not None), None)
        return [start] if end is None else way_to(end, before)

    def seen_by_all(self):
        """The same danger for somebody who is no assassin: him everybody sees who has a free line to him."""
        return SeenByAll(self)

    def _home_mode(self, harm):
        """Classify `harm` for shared reverse route tree caching: 'assassin', 'all', or None (custom)."""
        if harm is None or harm == self._harm:
            return "assassin"
        if (
            getattr(harm, "__func__", None) is SeenByAll.at
            and isinstance(getattr(harm, "__self__", None), SeenByAll)
            and harm.__self__.scene is self
        ):
            return "all"
        return None

    def _fast_harm(self, mode, harm):
        """Return a hoisted harm callable avoiding per-cell TAKES/override checks inside inner loops."""
        if mode is not None and self.aim._takes_exact and not self._who_overridden():
            tenths = self.aim._takes_tenths
            fights = self.fights
            heat_map = self.heat
            if mode == "assassin":
                level = self.level

                def _harm_assassin(c):
                    seen = level[c]
                    hits = SURELY[seen] * (tenths[c] / 10.0) if seen else 0.0
                    return hits + fights.get(c, 0.0) + heat_map.get(c, 0.0)

                return _harm_assassin
            if mode == "all":

                def _harm_all(c):
                    return (tenths[c] / 10.0) + fights.get(c, 0.0) + heat_map.get(c, 0.0)

                return _harm_all
        return harm

    def _home_astar(self, start, goal, first, last, price, harm):
        mode = self._home_mode(harm)
        if mode is not None:
            self.aim._sync_takes()
            harm = self._fast_harm(mode, self._harm if mode == "assassin" else harm)
        link, gates = self.map.link, self.gates
        costs, before, done, step = {first: 0.0}, {first: None}, set(), PACE * price
        line = [(step * ways.apart(start, goal), first)]
        while line:
            _, cell = heappop(line)
            if cell == last:
                return way_to(cell, before)
            if cell in done:
                continue
            done.add(cell)
            for off in STEPS[link[cell]]:
                there = cell + off
                if there in gates or there in done:
                    continue
                new = costs[cell] + step + PACE * harm(there)
                if new < costs.get(there, math.inf):
                    costs[there], before[there] = new, cell
                    heappush(line, (new + step * ways.apart(ways.tile_of(there), goal), there))
        return []

    def _home_tree_valid(self, entry, mode, rev_link):
        (
            _costs,
            _before,
            _done,
            cached_rev_link,
            aim_rev,
            cached_gates,
            cached_heat,
            cached_fights,
            cached_level,
        ) = entry
        if cached_rev_link is not rev_link or aim_rev != self.aim._rev:
            return False
        if cached_gates != self.gates or cached_heat != self.heat or cached_fights != self.fights:
            return False
        if mode == "assassin" and cached_level != self.level:
            return False
        return True

    def _build_home_tree(self, last, price, mode, use_native, rev_link):
        if use_native:
            level = self.level if mode == "assassin" else _ALL_SEEN_LEVEL
            use_flood = mode == "assassin"
            res = _native.cover_scene_tree(
                rev_link,
                level,
                self.aim._takes_tenths,
                self.fights,
                self.heat,
                None,
                last,
                price,
                (),
                math.inf,
                None,
                self.gates,
                0.0,
                1.0,
                0.0,
                False,
                use_flood,
            )
            if res is not None:
                costs_mv, before_view, done, _order, _topo = res
                return costs_mv, before_view, done
        shut = barred(bytes(CELLS), self.gates)
        if mode == "assassin":
            harm_fn = self._fast_harm("assassin", self._harm)

            def step(cell):
                return PACE * (price + harm_fn(cell))

            free = self.level.translate(_ZERO_TO_ONE)
            for c in self.gates:
                free[c] = 0
            for c in self.fights:
                free[c] = 0
            for c in self.heat:
                free[c] = 0
            begun = flood(rev_link, last, free, PACE * price, step, shut=shut)
            tree = grow(rev_link, {}, step, shut=shut, begun=begun)
        else:
            who, hits, fights, heat_map = self.who, self.hits, self.fights, self.heat
            if self.aim._takes_exact and not self._who_overridden():
                tt = self.aim._takes_tenths

                def step(cell):
                    return PACE * (
                        price + (tt[cell] / 10.0) + fights.get(cell, 0.0) + heat_map.get(cell, 0.0)
                    )

                free = bytearray(b"\x01") * CELLS
                for entry in self.aim.bits.values():
                    if entry[1] is not None:
                        for c in entry[1]:
                            free[c] = 0
                if self.aim._deferred:
                    for c, val in enumerate(tt):
                        if val:
                            free[c] = 0
                for c in self.gates:
                    free[c] = 0
                for c in fights:
                    free[c] = 0
                for c in heat_map:
                    free[c] = 0
                begun = flood(rev_link, last, free, PACE * price, step, shut=shut)
                tree = grow(rev_link, {}, step, shut=shut, begun=begun)
            else:

                def step(cell):
                    return PACE * (
                        price + hits(who[cell]) + fights.get(cell, 0.0) + heat_map.get(cell, 0.0)
                    )

                tree = grow(rev_link, {last: 0.0}, step, shut=shut)
        return tree.costs, tree.before, tree.done

    def _extract_home_way(self, costs, before, done, first, last, start):
        if first == last:
            return [start]
        if done[first] == 1:
            return _walk_forward(first, before)
        if first in self.gates:
            best_v = None
            best_cost = math.inf
            gates = self.gates
            for off in STEPS[self.map.link[first]]:
                there = first + off
                if there in gates or done[there] != 1:
                    continue
                cost = costs[there]
                if cost < best_cost:
                    best_cost = cost
                    best_v = there
            if best_v is not None:
                return [start, *_walk_forward(best_v, before)]
        return []

    def home(self, start, goal, price, harm=None):
        """The way on foot from one tile to another on which somebody loses least, as tiles; [] when none leads there. `harm`: what he
        loses in a tick on a cell, an assassin's when left out; `price`: the health a tick is worth to him. Shared reverse route trees
        (native when available) are cached per `(goal, price, mode)` so many units returning to the same goal reuse one search."""
        start = tuple(start)
        goal = self.map.footing(tuple(goal), start)
        start = self.map.footing(start, goal)
        first, last = ways.cell(start), ways.cell(goal)
        if not (0 <= first < CELLS and 0 <= last < CELLS):
            return []
        if first == last:
            return [start]
        if last in self.gates:
            return []
        mode = self._home_mode(harm)
        if mode is None or not math.isfinite(price) or price < 0.0:
            return self._home_astar(start, goal, first, last, price, harm or self._harm)
        self.aim._sync_takes()
        who_overridden = self._who_overridden()
        if self.who is not self.aim.who:
            # Caller replaced `scene.who` with an external mutable sequence: bypass shared reverse
            # tree cache and native `_takes_tenths` so arbitrary external mutations are always exact.
            return self._home_astar(
                start,
                goal,
                first,
                last,
                price,
                self._harm if mode == "assassin" else harm,
            )
        use_native = bool(
            _native is not None
            and _native.enabled()
            and self.aim._takes_exact
            and not who_overridden
        )
        price_f = float(price)
        if not use_native:
            py_key = (last, price_f, mode)
            hits = self._home_py_seen.get(py_key, 0) + 1
            self._home_py_seen[py_key] = hits
            self._home_py_seen.move_to_end(py_key)
            if len(self._home_py_seen) > _HOME_PY_SEEN_MAX:
                self._home_py_seen.popitem(last=False)
            if hits == 1:
                return self._home_astar(
                    start,
                    goal,
                    first,
                    last,
                    price,
                    self._harm if mode == "assassin" else harm,
                )
        rev_link = self.lines.reverse_link()
        cache_key = (last, price_f, mode, use_native)
        entry = self._home_trees.get(cache_key)
        if entry is not None and self._home_tree_valid(entry, mode, rev_link):
            self._home_trees.move_to_end(cache_key)
            costs, before, done = entry[0], entry[1], entry[2]
        else:
            costs, before, done = self._build_home_tree(last, price_f, mode, use_native, rev_link)
            snap_level = bytes(self.level) if mode == "assassin" else None
            self._home_trees[cache_key] = (
                costs,
                before,
                done,
                rev_link,
                self.aim._rev,
                frozenset(self.gates),
                dict(self.heat),
                dict(self.fights),
                snap_level,
            )
            self._home_trees.move_to_end(cache_key)
            if len(self._home_trees) > _HOME_TREES_MAX:
                self._home_trees.popitem(last=False)
        return self._extract_home_way(costs, before, done, first, last, start)

    def to_go(self, goal, climbs=False, far=math.inf):
        """A Tree whose cost() is the number of tiles somebody has still to go from a tile to this one, by the ways her men have.
        `climbs`: over walls, too; there one of them counts for as many as paced() makes of it, and nobody asks about tiles from
        where it is more than `far`."""
        if _native is not None and _native.enabled():
            res = _native.cover_to_go(
                self.map.link,
                ways.cell(goal),
                self.gates,
                climbs,
                over_link=self.lines.over(back=True) if climbs else None,
                logic=self.map.logic if climbs else None,
                height=self.map.height if climbs else None,
                far=far,
            )
            if res is not None:
                costs_mv, before_view, done, order, topo = res
                return Tree(costs_mv, before_view, done, order=order, topo=topo)

        def climb(cell, there):  # he comes from there
            hung = self.map.hangs(there, cell)
            return sum(ticks // PACE for ticks in hung) + 1 if hung else math.inf

        if climbs:
            over = self.lines.over(back=True), climb, None
            shut = barred(bytes(CELLS), self.gates)
            begins = {ways.cell(goal): 0}
            return grow(self.map.link, begins, lambda _cell: 1, shut=shut, over=over, far=far)
        free, done = bytearray(b"\x01") * CELLS, bytearray(CELLS)
        for cell in self.gates:
            free[cell] = 0
        costs, before, _, reached = flood(
            self.map.link, ways.cell(goal), free, 1, lambda _cell: math.inf
        )
        for cell in reached:
            done[cell] = 1
        return Tree(costs, before, done, order=reached, topo=reached)

    def costs(self, tiles, price, men=1):
        """What a way costs from its first tile on, by tree()'s reckoning."""
        cells = [ways.cell(tile) for tile in tiles[1:]]
        others = (men - 1) * sum(self.heat.get(cell, 0.0) for cell in cells) if self.heat else 0.0
        return PACE * (sum(price + self._harm(cell) for cell in cells) + others)

    def stations(self, tiles, price, stage=math.inf, men=1):
        """The tiles of a way at which her men hear where to go on to (stations()): as few as can be, for they stand at each of them
        until her next look; `price` and `men` as for tree()."""

        def costs(way):
            return self.costs(way, price, men)

        return stations(lambda one, other: self.way(ASSASSIN, one, other), tiles, costs, stage)

    def way(self, kind, one, other):
        """The game's own way from one tile to another; None when there is none, or when it leads through a gate that will be
        shut by then."""
        way = self.map.way(kind, one, other)
        return None if way and any(ways.cell(tile) in self.gates for tile in way.tiles) else way


class _SceneMoreTracker:
    """Exact fixed-point parent-delta `(takes, number)` tracker for `fire(was | who_u, men)`.

    Stores `takes(was | who_u) = (base_t_int + delta_t[u]) * inv_scale` using exact power-of-two
    shifted integers so incremental subset-parent updates via inverted `shooter_users[idx]` lists
    have ZERO floating-point drift across generations while visiting only the few shooters that
    actually improved between `parent` and `was`."""

    __slots__ = (
        "scene",
        "rates_int",
        "inv_scale",
        "w",
        "n_rates",
        "k_active",
        "mask_w",
        "full_mask",
        "at_to_idx",
        "active_chunks",
        "raw_len",
        "shooter_users",
        "live_u_cap",
        "base_u_h1",
        "zero_state",
        "states",
        "recent_parents",
    )

    def __init__(
        self,
        scene,
        compact_rates_int,
        inv_scale,
        w,
        n_rates,
        k_active,
        mask_w,
        full_mask,
        at_to_idx,
        active_chunks,
        raw_len,
        shooter_users,
        base_u_takes_int,
        base_u_num,
        base_u_h1,
    ):
        self.scene = scene
        self.rates_int = compact_rates_int
        self.inv_scale = inv_scale
        self.w = w
        self.n_rates = n_rates
        self.k_active = k_active
        self.mask_w = mask_w
        self.full_mask = full_mask
        self.at_to_idx = at_to_idx
        self.active_chunks = active_chunks
        self.raw_len = raw_len
        self.shooter_users = shooter_users
        self.live_u_cap = len(base_u_takes_int)
        self.base_u_h1 = base_u_h1
        # state = (was_int, was_near_ba[k_active], inv_dom, base_t_int, base_n, delta_t_int, delta_n)
        self.zero_state = (
            0,
            bytearray([w] * k_active),
            full_mask,
            0,
            0,
            base_u_takes_int,
            base_u_num,
        )
        self.states = {0: self.zero_state}
        self.recent_parents = []

    def compact_active(self, active_u_set):
        """Drop dead `u` indices (already removed from `remaining`) from `shooter_users`."""
        self.shooter_users = tuple(
            tuple(entry for entry in lst if entry[1] in active_u_set) for lst in self.shooter_users
        )
        self.live_u_cap = len(active_u_set)

    def pow_table(self, men):
        return _pow_table(men, self.k_active)

    def fire_fast(self, marks, men):
        """Exact `scene.fire(marks, men)` scanning only `active_chunks` on cache misses."""
        if not marks:
            return 0.0
        if self.active_chunks is not None:
            takes, number = self.scene._fire_entry_chunks(marks, self.active_chunks, self.raw_len)
        else:
            takes, number = self.scene._fire_entry(marks)
        if number <= men:
            return takes
        return takes * _pow_table(men, number)[number]

    def get_state(self, was, parents=(), active_us=None):
        """Return `(was, was_near, inv_dom, base_t_int, base_n, delta_t, delta_n)` via exact parent delta."""
        _ = active_us
        st = self.states.get(was)
        if st is not None:
            return st
        best_p = self.zero_state
        best_diff = was
        best_cnt = was.bit_count()
        for pool in (parents, self.recent_parents):
            for p in pool:
                p_was = p[0]
                if (p_was & was) == p_was:
                    diff = was & p[2]
                    if not diff:
                        self.scene.taken[was] = (p[3] * self.inv_scale, p[4])
                        if len(self.states) >= 8192:
                            self.states = {0: self.zero_state}
                        self.states[was] = p
                        return p
                    cnt = diff.bit_count()
                    if cnt < best_cnt:
                        best_p = p
                        best_diff = diff
                        best_cnt = cnt

        w = self.w
        n_rates = self.n_rates
        mask_w = self.mask_w
        rates_int = self.rates_int
        at_to_idx = self.at_to_idx
        shooter_users = self.shooter_users
        was_near = bytearray(best_p[1])
        inv_dom = best_p[2]
        base_t_int = best_p[3]
        base_n = best_p[4]
        delta_t = best_p[5][:]
        delta_n = best_p[6][:]
        active_chunks = self.active_chunks

        if active_chunks is not None and best_cnt > 24:
            raw_len = self.raw_len
            raw = best_diff.to_bytes(raw_len, "little")
            dom_buf = bytearray(raw_len)
            low7 = _LOW_BIT_7
            from_bytes = int.from_bytes
            for pos, at_base in active_chunks:
                chunk = from_bytes(raw[pos : pos + 7], "little")
                if chunk:
                    dom_chunk = 0
                    limit = 8 if at_base + 8 <= n_rates else n_rates - at_base
                    for j in range(limit):
                        own = chunk & 127
                        if own:
                            near = low7[own]
                            idx = at_to_idx.get(at_base + j)
                            if idx is not None:
                                old_wn = was_near[idx]
                                if near < old_wn:
                                    was_near[idx] = near
                                    dom_chunk |= ((1 << (old_wn - near)) - 1) << (j * 7 + near)
                                    r_row = rates_int[idx]
                                    new_r = r_row[near]
                                    if old_wn == w:
                                        base_t_int += new_r
                                        base_n += 1
                                        for hb, u, hr_i in shooter_users[idx]:
                                            delta_n[u] -= 1
                                            if hb < near:
                                                delta_t[u] -= new_r
                                            else:
                                                delta_t[u] -= hr_i
                                    else:
                                        old_r = r_row[old_wn]
                                        diff_r = new_r - old_r
                                        base_t_int += diff_r
                                        for hb, u, hr_i in shooter_users[idx]:
                                            if hb >= old_wn:
                                                break
                                            if hb < near:
                                                delta_t[u] -= diff_r
                                            else:
                                                delta_t[u] += old_r - hr_i
                        chunk >>= 7
                        if not chunk:
                            break
                    if dom_chunk:
                        dom_buf[pos : pos + 7] = dom_chunk.to_bytes(7, "little")
            inv_dom ^= from_bytes(dom_buf, "little")
        else:
            left = best_diff
            while left:
                low = left & -left
                bit = low.bit_length() - 1
                at = bit // w
                if at >= n_rates:
                    break
                shift_b = at * w
                near = bit - shift_b
                own = (left >> shift_b) & mask_w
                left ^= own << shift_b
                idx = at_to_idx.get(at)
                if idx is None:
                    continue
                old_wn = was_near[idx]
                if near < old_wn:
                    was_near[idx] = near
                    inv_dom ^= ((1 << (old_wn - near)) - 1) << (shift_b + near)
                    r_row = rates_int[idx]
                    new_r = r_row[near]
                    if old_wn == w:
                        base_t_int += new_r
                        base_n += 1
                        for hb, u, hr_i in shooter_users[idx]:
                            delta_n[u] -= 1
                            if hb < near:
                                delta_t[u] -= new_r
                            else:
                                delta_t[u] -= hr_i
                    else:
                        old_r = r_row[old_wn]
                        diff_r = new_r - old_r
                        base_t_int += diff_r
                        for hb, u, hr_i in shooter_users[idx]:
                            if hb >= old_wn:
                                break
                            if hb < near:
                                delta_t[u] -= diff_r
                            else:
                                delta_t[u] += old_r - hr_i

        self.scene.taken[was] = (base_t_int * self.inv_scale, base_n)
        st = (was, was_near, inv_dom, base_t_int, base_n, delta_t, delta_n)
        if len(self.states) >= 8192:
            self.states = {0: self.zero_state}
        self.states[was] = st
        rp = self.recent_parents
        rp.append(st)
        if len(rp) > 24:
            del rp[:8]
        return st


class SeenByAll:
    """A Scene as it is for somebody whom everybody sees (Scene.seen_by_all): weave.py asks it as it asks a Scene."""

    def __init__(self, scene):
        self.scene, self.map = scene, scene.map

    def harm(self, tile):
        return self.at(ways.cell(tile)) if ways.on_map(tile) else 0.0

    def at(self, cell):
        """The health he loses in a tick on this cell: every shooter counts who has a free line to it."""
        scene = self.scene
        aim = scene.aim
        if aim._takes_snap != TAKES:
            aim._sync_takes()
        if aim._takes_exact and not scene._who_overridden():
            shots_val = aim._takes_tenths[cell] / 10.0
        else:
            shots_val = scene.hits(scene.who[cell])
        return shots_val + scene.fights.get(cell, 0.0) + scene.heat.get(cell, 0.0)


def heat(ground):
    """{cell: the health a man there loses in a tick by fire}: where a flame is now (FLAME), and around the houses that burn (HEAT)."""
    found = {cell: FLAME for cell in ground.flames if not ground.logic[cell] & FIREPROOF}
    lit = [ground.stands[number][1] for number in ground.afire if number in ground.stands]
    rim, seen = {cell for cells in lit for cell in cells}, set()
    for takes in HEAT:
        seen |= rim
        reached = [cell for cell in rim if not ground.logic[cell] & FIREPROOF]
        for cell in reached:
            found[cell] = max(found.get(cell, 0), takes)
        rim = {cell + off for cell in reached for off in (1, -1, WIDE, -WIDE)} - seen
    return found


def sides(house, ground):
    """The tiles from which a house can be torn down or lit and where somebody can stand: before its four sides, never at a
    corner (178 of 184 slaves who lit one stood so, sklaven_wo_sie_zuenden.txt)."""
    (x, y), side = house.corner, house.side
    row = range(side)
    tiles = [(x + at, y - 1) for at in row] + [(x + at, y + side) for at in row]
    tiles += [(x - 1, y + at) for at in row] + [(x + side, y + at) for at in row]
    return [tile for tile in tiles if ways.on_map(tile) and ground.link[ways.cell(tile)]]


class Plain:
    """The ground of a Scene as it is for men whom everybody sees: her slaves. A shooter has one target at a time and an arrow
    kills, so what a squad of them loses goes by how many shooters have one of them in their line, and for how long -
    not by how many they are."""

    def __init__(self, scene, rates, near=(), more=1.0):
        """`rates` {kind of a shooter: ((tiles, how many he hits in 1,000 ticks when the nearest one in his line is no farther
        off), ...)}; `more`: so many times as many shooters as she sees. `near` [(tile, rings)] or [(tile, rings, weight)]:
        what stands around a tile besides, by the tiles from it: ((tiles, how many fall there in 1,000 ticks), ...)."""
        self.map, self.lines, self.gates = scene.map, scene.lines, scene.gates
        self.reach = scene.reach
        # Snapshot isolated from subsequent `scene.who` / `scene.aim` updates without eager 163k big-int copy.
        self.who = scene.who.snapshot() if isinstance(scene.who, _AimWho) else list(scene.who)
        self.eyes = {}  # a shooter's bit -> (his tile, how he hits, by the square of the tiles to him)
        self._eye_reach = {}  # a shooter's bit -> active reach
        falls = self.falls = array(
            "d", bytes(8 * CELLS)
        )  # cell -> how many of a squad fall there in 1,000 ticks
        safe = self.safe = bytearray(b"\x01") * CELLS  # 1 where falls == 0.0
        bits, last, deferred_map = scene.aim.bits, scene.aim.last, scene.aim._deferred
        def_diff = None
        def_lo, def_hi = CELLS, 0
        for nr, cell, kind in scene.shooters:
            bit_entry = bits.get(nr)
            if bit_entry is None:
                continue
            steps = tuple((end, more * rate) for end, rate in rates[kind])
            reach = scene.reach[kind]
            last_entry = last.get(nr)
            exact_cells = bit_entry[1]
            if last_entry is not None and exact_cells is not None:
                self.eyes[bit_entry[0]] = ways.tile_of(cell), steps
                self._eye_reach[bit_entry[0]] = reach
                view = last_entry[1]
                ends = tuple(end for end, _ in steps)
                if scene.lines.views.get(view) is exact_cells:
                    split = scene.lines.rings(view, ends)
                else:
                    split = scene.lines._split_cells(view, exact_cells, ends)
                for (_, rate), ring_cells in zip(steps, split, strict=True):
                    if rate:
                        for c in ring_cells:
                            falls[c] += rate
                            safe[c] = 0
            elif nr in deferred_map:
                self.eyes[bit_entry[0]] = ways.tile_of(cell), steps
                self._eye_reach[bit_entry[0]] = reach
                # Decompose step rings into concentric open-range disks clipped to `reach`
                # (matches `lines.rings` strict `< end` and `<= reach` per-tile semantics).
                reach_r2 = reach * reach
                if def_diff is None:
                    def_diff = [0.0] * (CELLS + 1)
                n_steps = len(steps)
                for idx, (end, rate) in enumerate(steps):
                    next_rate = steps[idx + 1][1] if idx + 1 < n_steps else 0.0
                    delta_w = rate - next_rate
                    if not delta_w:
                        continue
                    r2_lim = min(reach_r2, math.ceil(end * end) - 1)
                    if r2_lim > 0:
                        b_lo, b_hi = _stamp_disk_r2(def_diff, cell, r2_lim, delta_w)
                        if b_lo < def_lo:
                            def_lo = b_lo
                        if b_hi > def_hi:
                            def_hi = b_hi
        if def_diff is not None and def_lo < def_hi:
            link_nz = scene.lines.link_nz()
            running = 0.0
            for c in range(def_lo, def_hi):
                running += def_diff[c]
                if running > 1e-12 and link_nz[c]:
                    falls[c] += running
                    safe[c] = 0
        # Reconcile any explicit shooter-mask overrides on `scene.who` into `falls` & `safe`
        who_overrides = getattr(scene.who, "_overrides", None)
        if who_overrides:
            for c in who_overrides:
                if 0 <= c < CELLS:
                    rate_sum = sum(rate for _, rate in self.shots(c).values())
                    falls[c] = rate_sum
                    safe[c] = 0 if rate_sum > 0.0 else 1
        merged = {}
        for entry in near:
            if len(entry) == 3:
                tile, steps, weight = entry
            else:
                tile, steps = entry
                weight = 1.0
            if weight and steps:
                key = ways.cell(tile), steps
                merged[key] = merged.get(key, 0.0) + weight
        self._near = []
        self._hands = None
        for (middle, steps), weight in merged.items():
            offsets = disc(steps)
            far = int(steps[-1][0])
            margin = far * WIDE + far
            self._near.append((middle, far, margin, steps, weight))
            if margin <= middle < CELLS - margin:
                if weight == 1.0:
                    for off, rate in offsets:
                        c = middle + off
                        falls[c] += rate
                        safe[c] = 0
                else:
                    for off, rate in offsets:
                        c = middle + off
                        falls[c] += weight * rate
                        safe[c] = 0
            else:
                if weight == 1.0:
                    for off, rate in offsets:
                        c = middle + off
                        if 0 <= c < CELLS:
                            falls[c] += rate
                            safe[c] = 0
                else:
                    for off, rate in offsets:
                        c = middle + off
                        if 0 <= c < CELLS:
                            falls[c] += weight * rate
                            safe[c] = 0

    @property
    def hands(self):
        """cell -> how many of them those who fight hand to hand kill there (built lazily on access)."""
        if self._hands is None:
            hands = {}
            for middle, _far, margin, steps, weight in self._near:
                offsets = disc(steps)
                if margin <= middle < CELLS - margin:
                    if weight == 1.0:
                        for off, rate in offsets:
                            c = middle + off
                            hands[c] = hands.get(c, 0.0) + rate
                    else:
                        for off, rate in offsets:
                            c = middle + off
                            hands[c] = hands.get(c, 0.0) + weight * rate
                else:
                    if weight == 1.0:
                        for off, rate in offsets:
                            c = middle + off
                            if 0 <= c < CELLS:
                                hands[c] = hands.get(c, 0.0) + rate
                    else:
                        for off, rate in offsets:
                            c = middle + off
                            if 0 <= c < CELLS:
                                hands[c] = hands.get(c, 0.0) + weight * rate
            self._hands = hands
        return self._hands

    def hand(self, cell):
        """How many of a squad those who fight hand to hand kill on this cell in 1,000 ticks."""
        if not self._near or not (0 <= cell < CELLS) or self.safe[cell]:
            return 0.0
        if self._hands is not None:
            return self._hands.get(cell, 0.0)
        total, half = 0.0, WIDE // 2
        for middle, far, margin, steps, weight in self._near:
            if far >= half:
                return self.hands.get(cell, 0.0)
            off = cell - middle
            if -margin <= off <= margin:
                dy = (off + half) // WIDE
                dx = off - dy * WIDE
                if -far <= dx <= far and -far <= dy <= far:
                    dist = math.hypot(dx, dy)
                    for within, rate in steps:
                        if dist <= within:
                            total += weight * rate
                            break
        return total

    def shots(self, cell, exactly=False):
        """{shooter: (tiles to him, how many he hits in 1,000 ticks)} of all who have a free line to a man on this cell.
        `exactly`: by the game's own line, for a tile where they stay; the quick view errs beside a house more than
        elsewhere."""
        who, (x, y), found = self.who[cell], ways.tile_of(cell), {}
        for bit, ((at_x, at_y), steps) in self.eyes.items():
            if exactly or who >> bit & 1:
                off = math.hypot(x - at_x, y - at_y)
                if exactly and off > self._eye_reach.get(bit, math.inf):
                    continue
                rate = next((rate for end, rate in steps if off < end), 0)
                if rate and (not exactly or self.lines.open(ways.cell((at_x, at_y)), cell)):
                    found[bit] = off, rate
        return found

    def tree(self, start, price, pace, goals=(), within=None):
        """The ways from a tile on which a squad loses least. `price`: what 1,000 ticks are worth, in men; `pace`: ticks for a
        tile; `goals`: groups of tiles, as in Scene.tree(); `within`: only on the ground so many tiles around the start."""
        spare = ROUND_IT * pace * price
        if _native is not None and _native.enabled():
            win = (tuple(start), within) if within is not None else None
            res = _native.cover_plain_tree(
                self.map.link,
                self.falls,
                self.safe,
                ways.cell(start),
                price,
                pace,
                goals,
                win,
                self.gates,
                spare,
            )
            if res is not None:
                costs_mv, before_view, done, order, topo = res
                return Tree(costs_mv, before_view, done, order=order, topo=topo)
        step = self._step(price, pace)
        shut = self.lines.ground(tuple(start), within) if within is not None else bytes(CELLS)
        shut = barred(shut, self.gates)
        if within is None:
            free = self.safe[:]
        else:
            free = bytearray(CELLS)
            x0, y0 = start
            low_x, high_x = max(0, x0 - within), min(WIDE - 5, x0 + within)
            span = high_x - low_x + 1
            if span > 0:
                safe = self.safe
                for y in range(max(0, y0 - within), min(WIDE - 5, y0 + within) + 1):
                    first = ways.cell((low_x, y))
                    free[first : first + span] = safe[first : first + span]
        for cell in self.gates:
            free[cell] = 0
        begun = flood(
            self.map.link,
            ways.cell(start),
            free,
            pace * price,
            step,
            goals=goals,
            spare=spare,
            shut=shut,
        )
        return grow(self.map.link, {}, step, goals, shut=shut, spare=spare, begun=begun)

    def branches(self, tiles, price, pace, goals, within):
        """The same from a row of tiles, for some of a squad that goes there together: with the others until it costs least to
        part from them. `within`: only on the ground so many tiles around the last one."""
        starts = {ways.cell(tile): pace * price * number for number, tile in enumerate(tiles)}
        spare = ROUND_IT * pace * price
        if _native is not None and _native.enabled():
            res = _native.cover_plain_branches(
                self.map.link,
                self.falls,
                starts,
                price,
                pace,
                goals,
                (tiles[-1], within),
                self.gates,
                spare,
            )
            if res is not None:
                costs_mv, before_view, done, order, topo = res
                return Tree(costs_mv, before_view, done, order=order, topo=topo)
        shut = barred(self.lines.ground(tiles[-1], within), self.gates)
        return grow(self.map.link, starts, self._step(price, pace), goals, shut=shut, spare=spare)

    def _step(self, price, pace):
        falls = self.falls
        return lambda cell: pace * (price + falls[cell])

    def lost(self, tiles, pace):
        """How many of a squad have fallen when they are on each of these tiles."""
        lost, found = 0.0, []
        for tile in tiles:
            found.append(lost)
            lost += pace * self.falls[ways.cell(tile)] / 1000
        return found


@functools.lru_cache(maxsize=256)
def disc(steps):
    """[(cell from the middle, how many fall there)] around somebody who fights hand to hand."""
    far, found = int(steps[-1][0]), []
    for y in range(-far, far + 1):
        for x in range(-far, far + 1):
            off = math.hypot(x, y)
            rate = next((rate for within, rate in steps if off <= within), 0)
            if rate:
                found.append((y * WIDE + x, rate))
    return tuple(found)


def barred(shut, gates):
    """This ground (0 where somebody may go) with these cells closed, too."""
    if gates:
        shut = bytearray(shut)
        for cell in gates:
            shut[cell] = 2
    return shut


def flood(link, start, free, cost, step, goals=(), spare=0.0, shut=None):
    """The ways from `start` over `free` ground (a byte for each cell, used up here), where every step costs `cost` and nowhere
    less: in sorted waves, exact predecessor/order equivalent to Dijkstra `grow()`. (What it costs to be on each cell,
    the cell before it, [(cost, cell)] of the ground beyond at which they arrive, the free cells finalized): grow() goes
    on from there. `step`: as for grow()."""
    costs, before, beyond = [math.inf] * CELLS, [None] * CELLS, set()
    free[start], costs[start], spent = 0, 0.0, 0.0
    front, reached = [start], []
    of = {}
    if goals:
        for number, tiles in enumerate(goals):
            for tile in tiles:
                of.setdefault(ways.cell(tile), []).append(number)
    left = {number for numbers in of.values() for number in numbers}
    end, min_beyond = math.inf, math.inf
    steps_tbl = STEPS
    while front:
        if spent > end:
            break
        if spent >= min_beyond:
            # A path through non-free cells at `min_beyond` may now be cheaper or tie: hand off frontier to Dijkstra
            beyond.update(front)
            break
        reached.extend(front)
        if left:
            for cell in front:
                if cell in of:
                    left.difference_update(of[cell])
                    if not left:
                        end = spent + spare
                        break
        next_spent = spent + cost
        new = []
        add_new = new.append
        if shut is None:
            for cell in front:
                for off in steps_tbl[link[cell]]:
                    there = cell + off
                    if free[there]:
                        free[there] = 0
                        costs[there], before[there] = next_spent, cell
                        add_new(there)
                    elif costs[there] > spent:
                        other = spent + step(there)
                        if other < costs[there]:
                            costs[there], before[there] = other, cell
                            beyond.add(there)
                            if other < min_beyond:
                                min_beyond = other
        else:
            for cell in front:
                for off in steps_tbl[link[cell]]:
                    there = cell + off
                    if free[there]:
                        free[there] = 0
                        costs[there], before[there] = next_spent, cell
                        add_new(there)
                    elif not shut[there] and costs[there] > spent:
                        other = spent + step(there)
                        if other < costs[there]:
                            costs[there], before[there] = other, cell
                            beyond.add(there)
                            if other < min_beyond:
                                min_beyond = other
        new.sort()
        front = new
        spent = next_spent
    return costs, before, sorted((costs[cell], cell) for cell in beyond), reached


def grow(
    link,
    starts,
    step,
    goals=(),
    most=math.inf,
    shut=None,
    spare=0.0,
    begun=None,
    over=None,
    far=math.inf,
):
    """The cheapest ways from `starts` {cell: what it costs to be there}: a Tree. `link`: the steps allowed on each cell;
    `step`: a function, cell -> what a step onto it costs. `goals`: groups of tiles; the search ends when one tile of each
    group is met and `spare` more has been spent, or after `most` tiles; without either it covers all the ground they
    get to. `shut`: for each cell something else than 0 where nobody goes. `begun`: what flood() has found already,
    instead of `starts`. `over`: the steps besides that lead over walls, as `link`; what one of them costs, a function of its
    two cells; and Scene.paced. `far`: without goals it ends where the ways cost more than this."""
    never = math.inf
    # 0: not come to yet, 1: its way is found, 2: nobody goes there
    done = bytearray(shut) if shut else bytearray(CELLS)
    of = {}  # cell -> the groups it belongs to
    for number, tiles in enumerate(goals):
        for tile in tiles:
            of.setdefault(ways.cell(tile), []).append(number)
    left, end = {number for numbers in of.values() for number in numbers}, far
    if begun:
        costs, before, line, reached = begun
        for cell in reached:
            done[cell] = 1
        for cell in of.keys() & set(reached):
            left.difference_update(of[cell])
        if of and not left:
            end = spare + max(min(costs[ways.cell(at)] for at in tiles) for tiles in goals if tiles)
    else:
        costs, before, reached = [never] * CELLS, [None] * CELLS, []
        for cell, cost in starts.items():
            costs[cell] = cost
        line = sorted((cost, cell) for cell, cost in starts.items())
    steps, met, popped = [0.0] * CELLS, 0, []
    add_popped = popped.append
    while line:
        cost, cell = heappop(line)
        if done[cell]:
            continue
        if cost > end or met >= most:
            break
        done[cell] = 1
        met += 1
        add_popped(cell)
        if left and cell in of:
            left.difference_update(of[cell])
            if not left:
                end = cost + spare
        for off in STEPS[link[cell]]:
            there = cell + off
            if done[there]:
                continue
            new = steps[there]
            if not new:
                new = steps[there] = step(there)
            new += cost
            if new < costs[there]:
                costs[there], before[there] = new, cell
                heappush(line, (new, there))
        for off in STEPS[over[0][cell]] if over else ():
            there = cell + off
            if not done[there]:
                new = cost + over[1](cell, there)
                if new < costs[there]:
                    costs[there], before[there] = new, cell
                    heappush(line, (new, there))
    topo = (reached + popped) if begun else popped
    return Tree(costs, before, done, over and over[2], order=topo, topo=topo)


def stations(way, tiles, costs, stage=STAGE):
    """The tiles of a way at which her men hear where to go on to. Between two of them the game takes its own way, and each is so
    far on that this one costs hardly more than the planned one. `way`: the game's own way from one tile to another, None
    when there is none; `costs`: what a row of tiles costs; `stage`: the longest stretch that is tried."""
    found, at = [], 0
    while at < len(tiles) - 1:
        to = min(at + stage, len(tiles) - 1)
        while to > at + 1:
            taken = way(tiles[at], tiles[to])
            if taken and costs(taken.tiles) <= MORE * costs(tiles[at : to + 1]):
                break
            to = at + (to - at + 1) // 2
        found.append(tiles[to])
        at = to
    return found


def way_to(cell, before):
    """The tiles from the start to this cell, both of them included. `before`: cell -> the one before it, None at the start."""
    found = []
    if _native is not None and isinstance(before, _native.BeforeView):
        arr = before._mv
        while cell >= 0:
            found.append(ways.tile_of(cell))
            cell = arr[cell]
        return found[::-1]
    while cell is not None:
        found.append(ways.tile_of(cell))
        cell = before[cell]
    return found[::-1]


def _walk_forward(cell, before):
    """Follow parent pointers in a reverse tree from `cell` to the root (`goal`), yielding forward tiles."""
    found = []
    if _native is not None and isinstance(before, _native.BeforeView):
        arr = before._mv
        while cell >= 0:
            found.append(ways.tile_of(cell))
            cell = arr[cell]
        return found
    while cell is not None:
        found.append(ways.tile_of(cell))
        cell = before[cell]
    return found


class Tree:
    """The cheapest ways from one tile (Scene.tree)."""

    def __init__(self, costs, before, done, paced=None, order=None, topo=None):
        self.costs, self.before, self.done, self.paced = costs, before, done, paced
        self.order = order  # cells in non-decreasing cost order when known
        self._topo = topo  # cells in valid parent-before-child topological order when known

    def cost(self, tile):
        """What the way to a tile costs, None when none was found."""
        cell = ways.cell(tile)
        return self.costs[cell] if self.done[cell] == 1 else None

    def reached(self):
        """All tiles some way leads to."""
        return [ways.tile_of(cell) for cell, done in enumerate(self.done) if done == 1]

    def way(self, tile):
        """The tiles from the start to this one, both of them included; in a tree that leads over walls as Scene.paced() has it."""
        tiles = way_to(ways.cell(tile), self.before)
        return self.paced(tiles) if self.paced else tiles
