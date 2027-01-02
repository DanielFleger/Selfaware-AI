"""The linked eyes: one picture of the match for one SamurAI place.

Daniel 24.12.2026: "dass die ki nicht nur blind was macht sondern auch dynmisch auf die anderen spieler/umgebung
eingehe.t Natürlich auch in einem team arbeiten kann". read() puts together what the economy (economy.py) and the army
(army.py) decide from; it decides nothing itself.

Fair play (Daniel 04.11.2026: "SamurAI darf alles, was ein Mensch kann"): the eye's view holds the gold, goods and
popularity of every player. This is the one place that picks out her own, so nothing of another player's can reach a
decision. Of the others she knows what anybody sees on the map: where their units stand, whose they are, of which type.
Of her own units she knows more, as their owner does: whether a fighter stands with nothing to do, whether a peasant
sits at the camp fire, and whether one is on his way to become a soldier.

What two views tell together - how units move, who moves together, where a band is heading - comes from her watch
(watch.py, next to this file): read() takes the moves her starter hands it and decides by them who comes at her.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import importlib.util
import math
import os
import sys


def _beside(name):
    """A module that lies next to this file, loaded once and shared via sys.modules."""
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
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        sys.modules.setdefault("ai.facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    sys.modules.setdefault("ai.facts", module)
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        if sys.modules.get("ai.facts") is module:
            del sys.modules["ai.facts"]
        raise
    return module


_FACTS = _facts()
watch = _beside("watch")

WOOD = _FACTS.EYE_GOODS_INDEX[
    "WOOD"
]  # source: ai/facts.py EYE_GOODS_INDEX (0-based in eye.json; wood is ware 2)
STONE = _FACTS.EYE_GOODS_INDEX["STONE"]  # source: ai/facts.py EYE_GOODS_INDEX (stone is ware 4)
FOOD = _FACTS.EYE_GOODS_INDEX[
    "FOOD"
]  # source: ai/facts.py EYE_GOODS_INDEX; bread 10, cheese 11, meat 12, fruit 13
GOLD = _FACTS.EYE_GOODS_INDEX["GOLD"]  # source: ai/facts.py EYE_GOODS_INDEX; gold is ware 15
HUNDREDTHS = _FACTS.HUNDREDTHS  # source: ai/facts.py, the game counts popularity in hundredths

PEASANT = _FACTS.PEASANT  # source: ai/facts.py, type 1 UT_PEASANT "peasants wait at the campground"
LORD = _FACTS.LORD  # source: ai/facts.py, type 55
RANGED = _FACTS.RANGED_UNITS  # source: ai/facts.py, the unit table
MELEE = _FACTS.MELEE_UNITS  # source: ai/facts.py, the unit table
_FIGHTER_TYPES = frozenset((*MELEE, *RANGED))
_SOLDIER_TYPES = frozenset((*MELEE, *RANGED, LORD))

RAIDERS = _FACTS.RAIDERS  # source: ai/facts.py - slaves. They light buildings (the catalog's
# mil.burn_granary, Daniel 17.11.2026) and do 10 damage a blow where a swordsman does 100 (the PC's notes on the
# lord): in a host they only die - all six of each place were gone 2400 ticks after the march of team probe 9
ASSASSIN = _FACTS.ASSASSIN  # source: ai/facts.py
ASSASSIN_SEEN = _FACTS.ASSASSIN_SEEN  # source: ai/facts.py / ai/catalog/tactics.json mil.assassin_blind_path - an assassin is seen only within 20
# tiles of an enemy soldier, or while he fights (fairness F9: she sees of them what the screen shows)

RANGE = dict(
    _FACTS.RANGE
)  # source: ai/facts.py / shc-lexicon unit_ranges.json, "base" - how far each kind of shooter shoots in the base game, in tiles
# (sight_terrain_rules.json: the game compares the squared distance in tiles with the squared range). Anybody sees
# where a shooter stands and knows how far his kind shoots

PARTS = ("pop_food", "pop_crowding", "pop_fear", "pop_ale", "pop_religion", "pop_fair")

THREAT_RADIUS = (
    _FACTS.THREAT_RADIUS
)  # source: ai/facts.py - what stands this near a keep stands at that keep. The number
# came from altbestand 3 ("arrows reach 40 tiles", the Team-Liga); in the base game an Arabian archer shoots 54 tiles
# (RANGE above). Held against her records on 25.12.2026: rows of the Snake's archers who were shooting at a unit in the
# same list - 849 of them, 99 of 100 within 56 tiles, the farthest 58.6 (the seventh checker, pruefer7/skripte/
# g2_zielart.py; the list is read a moment after the shot). A shooter who reaches her keep from farther off than
# this radius is answered like a band at her buildings (ai/brain/army.py, _sortie), not like an enemy at her keep
LORD_AT_HOME = _FACTS.LORD_AT_HOME  # source: ai/facts.py, tiles from his own keep
AT_THE_KEEP = (
    4,
    5,
)  # source: the lists in the records of team probes 5 and 7 (24.12.2026), read by the checker of that evening
# (belege/2026-12-24_team-partie/pruefer, pruef_standing.py): a peasant who has just come stands at the keep in these
# states first - 48 of place 2 did so in probe 7, half of them for 161 to 174 ticks, the longest for 221 - and then
# walks to the fire. The eye's count of her peasants holds them too
AT_THE_FIRE = (
    7,
    8,
)  # source: the same lists - at tick 3000 of probe 7 all eight peasants of place 2 around the camp fire read 7 or 8;
# her recruits and the workers of new workplaces came from peasants in these states
FIGHTING = (
    106,
    107,
)  # source: src/selfaware/execution/kampfschutz.py KAMPF_EINHEIT and KAMPF_GEBAEUDE (measured 12./13.11.2026)
STANDING = 1  # source: the same lists - who stands, and for a moment who has just been told where to go. Whoever has fought on his
# way is led on to his goal by the game, but not over a wall any more (0x0053D850: it looks for the way with the switch for
# climbing off, 0x0053D3D0): where none leads there on foot he stands from then on, and his goal is still the old one. Of
# 341 climbs in SAI's matches of 26.12.2026 one was begun after a fight without a new order (DD-Berichte/SAI/belege/
# 2026-12-27_klettern/pruefer/arbeit/e15_spuren.txt)
RALLYING = 105  # source: the game's code, UpdateAssassin (0x005744D0) and UpdateSlave (0x00571C00), case 0x69: a man is in this
# state from when he is raised until he is sent at an enemy. Wherever he comes to on another order, the game leads him back
# to the place at her keep where new men gather, within 40 ticks: 17 of 18 assassins who had stood for 200 ticks where she
# had sent them, and nobody of 147 in another state (DD-Berichte/SAI/belege/2026-12-26_raubzug/heimweg_zustand.txt)
STROLLING = (
    STANDING,
    2,
)  # source: DD-Berichte/SAI/belege/2026-12-26_raubzug/tempo_je_feld.txt - a slave who walks in one of
# these states takes 16 ticks for a tile instead of 12
AT_EASE = (
    1,
    2,
    RALLYING,
)  # source: session WEG's trials of the moat, 27.12.2026 - whom an order to dig finds free: who digs (124) or
# is between two tiles (0) blocks his tile when he is sent away


def counts(table):
    """The view's "owner:type" -> number. The eye writes an empty table as an empty list."""
    return table if isinstance(table, dict) else {}


def owned(table, place):
    """One place's part of such a table: type -> number."""
    split = ((key.split(":"), number) for key, number in counts(table).items())
    return {int(kind): number for (owner, kind), number in split if int(owner) == place}


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


ENGINES = dict(
    _FACTS.ENGINE_BUILDING_REACH
)  # source: ai/facts.py / ai/catalog/fight.json "engines" and shc-lexicon siege_rules.json, "missiles" - tunneler (5), catapult, trebuchet, mangonel,
# tower, ram, shield, ballista, fire ballista, and from how many tiles away each of them does harm to a house. A ballista's bolt does
# none, nor does an arrow
SIEGE_RELOADABLE = _FACTS.SIEGE_RELOADABLE
FORTIFICATION_WEIGHTS = {
    _FACTS.GATEHOUSE_LARGE_TYPE: 8.0,
    _FACTS.GATEHOUSE_SMALL_TYPE: 6.0,
    _FACTS.TOWER_LOOKOUT_TYPE: 6.0,
    _FACTS.TOWER_PERIMETER_TYPE: 8.0,
    _FACTS.TOWER_DEFENSE_TYPE: 10.0,
    _FACTS.TOWER_SQUARE_TYPE: 12.0,
    _FACTS.TOWER_ROUND_TYPE: 14.0,
    _FACTS.MANGONEL_BUILDING_TYPE: 8.0,
    _FACTS.BALLISTA_BUILDING_TYPE: 10.0,
}
ECONOMY_BUILDINGS = frozenset(
    {
        _FACTS.HOVEL_TYPE,
        _FACTS.HUT_TYPE,
        _FACTS.OX_TETHER_TYPE,
        _FACTS.IRON_MINE_TYPE,
        _FACTS.PITCH_RIG_TYPE,
        _FACTS.FLETCHER_TYPE,
        _FACTS.BLACKSMITH_TYPE,
        _FACTS.POLETURNER_TYPE,
        _FACTS.ARMOURER_TYPE,
        _FACTS.TANNER_TYPE,
        _FACTS.QUARRY_TYPE,
        _FACTS.INN_TYPE,
        _FACTS.MARKET_TYPE,
        _FACTS.APPLE_FARM_TYPE,
        30,  # wheat farm
        31,  # hops farm
        33,  # dairy farm
        34,  # mill
        17,  # bakery
        18,  # brewery
    }
)
# Hidden trap building types (OpenSHC BuildingType.hpp, FAIRNESS.md F12):
# enemy killing pits (67) and pitch ditches (68) are invisible and MUST NEVER
# count as visible presence or visible buildings for a foreign seat.
HIDDEN_TRAP_BUILDINGS = frozenset({_FACTS.KILLING_PIT, _FACTS.PITCH_DITCH})


def seat_has_fair_presence(
    slot,
    player_row=None,
    *,
    keeps=None,
    visible_unit_slots=(),
    buildings_by_owner=None,
    is_ally=False,
    fairness_profile="fair_human_strict",
):
    """Determine whether a foreign seat slot is occupied using ONLY fair observable evidence.

    Grounded in `docs/FAIRNESS.md` (R3, F4, F12): NEVER reads foreign `population` or
    `housing` (nor foreign gold, goods, taxes, rations, popularity, or hidden enemy traps).
    Uses strictly publicly observable occupancy signals:
    - a standing visible keep (`slot in keeps`),
    - living visible units (`slot in visible_unit_slots`),
    - visible non-trap buildings (or any allied building when `is_ally=True`), or
    - public lobby/slot metadata (`current_ai > 0`, `ai_type > 0`, `kind == "human"`, `alive`).
    """
    _ = fairness_profile  # reserved for future profile hooks; never relaxes hidden-state ban
    if keeps and slot in keeps:
        return True
    if visible_unit_slots and slot in visible_unit_slots:
        return True
    if buildings_by_owner:
        b_map = buildings_by_owner.get(slot)
        if b_map:
            if is_ally:
                if any(cnt > 0 for cnt in b_map.values()):
                    return True
            elif any(cnt > 0 and bt not in HIDDEN_TRAP_BUILDINGS for bt, cnt in b_map.items()):
                return True
    if isinstance(player_row, dict):
        if int(player_row.get("current_ai", 0) or 0) > 0:
            return True
        if int(player_row.get("ai_type", 0) or 0) > 0:
            return True
        if str(player_row.get("kind", "")).strip().lower() == "human":
            return True
        if bool(player_row.get("alive", False)):
            return True
    return False


def spot(unit):
    return unit["x"], unit["y"]


_DEATH_STATES = frozenset({111, 112, 113, 114, 115, 116})
_O1_GRID_MAX_CELL = 64
_O1_DENSE_BUCKET_MIN = 8
_INF_COORD = 10**9


class _SoldierGrid:
    """Exact per-seat Chebyshev spatial grid (cell size = visibility radius) with O(1) orthogonal
    checks, O(1) prefix/suffix diagonal envelopes for dense buckets (`len >= 8`, `radius <= 64`),
    and per-tile query caching. Bit-for-bit identical to `distance(spot(unit), tile) <= radius`."""

    __slots__ = ("radius", "cell", "buckets", "_exact", "_seen_cache")

    def __init__(self, soldiers, radius=None):
        rad = ASSASSIN_SEEN if radius is None else radius
        self.radius = rad
        self.buckets = {}
        self._exact = None
        self._seen_cache = {}
        if rad < 0:
            self.cell = 1
            return
        if rad == 0:
            self.cell = 1
            self._exact = set(soldiers)
            return
        cell = rad
        self.cell = cell
        buckets = self.buckets
        seen_tiles = set()
        for tile in soldiers:
            if tile in seen_tiles:
                continue
            seen_tiles.add(tile)
            sx, sy = tile
            key = (sx // cell, sy // cell)
            entry = buckets.get(key)
            if entry is None:
                buckets[key] = [sx, sx, sy, sy, [tile]]
            else:
                if sx < entry[0]:
                    entry[0] = sx
                elif sx > entry[1]:
                    entry[1] = sx
                if sy < entry[2]:
                    entry[2] = sy
                elif sy > entry[3]:
                    entry[3] = sy
                entry[4].append(tile)
        if cell <= _O1_GRID_MAX_CELL and buckets:
            inf = _INF_COORD
            ninf = -_INF_COORD
            for (kx, ky), entry in list(buckets.items()):
                if len(entry[4]) < _O1_DENSE_BUCKET_MIN:
                    continue
                base_y = ky * cell
                row_min = [inf] * cell
                row_max = [ninf] * cell
                for sx, sy in entry[4]:
                    ry = sy - base_y
                    if sx < row_min[ry]:
                        row_min[ry] = sx
                    if sx > row_max[ry]:
                        row_max[ry] = sx
                pre_min = [inf] * cell
                pre_max = [ninf] * cell
                cur_min = inf
                cur_max = ninf
                for ry in range(cell):
                    if row_min[ry] < cur_min:
                        cur_min = row_min[ry]
                    if row_max[ry] > cur_max:
                        cur_max = row_max[ry]
                    pre_min[ry] = cur_min
                    pre_max[ry] = cur_max
                suf_min = [inf] * cell
                suf_max = [ninf] * cell
                cur_min = inf
                cur_max = ninf
                for ry in range(cell - 1, -1, -1):
                    if row_min[ry] < cur_min:
                        cur_min = row_min[ry]
                    if row_max[ry] > cur_max:
                        cur_max = row_max[ry]
                    suf_min[ry] = cur_min
                    suf_max[ry] = cur_max
                buckets[(kx, ky)] = (
                    entry[0],
                    entry[1],
                    entry[2],
                    entry[3],
                    pre_min,
                    pre_max,
                    suf_min,
                    suf_max,
                )

    def sees(self, x, y):
        """True iff any indexed soldier tile has Chebyshev distance `<= self.radius` from `(x, y)`."""
        radius = self.radius
        if radius < 0:
            return False
        if radius == 0:
            return (x, y) in self._exact
        buckets = self.buckets
        if not buckets:
            return False
        pt = (x, y)
        cached = self._seen_cache.get(pt)
        if cached is not None:
            return cached
        cell = self.cell
        bx = x // cell
        by = y // cell
        if (bx, by) in buckets:
            self._seen_cache[pt] = True
            return True
        lo_x = x - radius
        hi_x = x + radius
        lo_y = y - radius
        hi_y = y + radius
        # 4 orthogonal neighbor cells: exact O(1) bound check (every tile already within radius on the other axis)
        e = buckets.get((bx - 1, by))
        if e is not None and e[1] >= lo_x:
            self._seen_cache[pt] = True
            return True
        e = buckets.get((bx + 1, by))
        if e is not None and e[0] <= hi_x:
            self._seen_cache[pt] = True
            return True
        e = buckets.get((bx, by - 1))
        if e is not None and e[3] >= lo_y:
            self._seen_cache[pt] = True
            return True
        e = buckets.get((bx, by + 1))
        if e is not None and e[2] <= hi_y:
            self._seen_cache[pt] = True
            return True
        # 4 diagonal corner cells: O(1) prefix/suffix table for dense buckets, tiny direct scan for sparse
        oy = y - by * cell
        e = buckets.get((bx - 1, by - 1))
        if e is not None and e[1] >= lo_x and e[3] >= lo_y:
            if len(e) == 8:
                if e[7][oy] >= lo_x:
                    self._seen_cache[pt] = True
                    return True
            else:
                for sx, sy in e[4]:
                    if sx >= lo_x and sy >= lo_y:
                        self._seen_cache[pt] = True
                        return True
        e = buckets.get((bx + 1, by - 1))
        if e is not None and e[0] <= hi_x and e[3] >= lo_y:
            if len(e) == 8:
                if e[6][oy] <= hi_x:
                    self._seen_cache[pt] = True
                    return True
            else:
                for sx, sy in e[4]:
                    if sx <= hi_x and sy >= lo_y:
                        self._seen_cache[pt] = True
                        return True
        e = buckets.get((bx - 1, by + 1))
        if e is not None and e[1] >= lo_x and e[2] <= hi_y:
            if len(e) == 8:
                if e[5][oy] >= lo_x:
                    self._seen_cache[pt] = True
                    return True
            else:
                for sx, sy in e[4]:
                    if sx >= lo_x and sy <= hi_y:
                        self._seen_cache[pt] = True
                        return True
        e = buckets.get((bx + 1, by + 1))
        if e is not None and e[0] <= hi_x and e[2] <= hi_y:
            if len(e) == 8:
                if e[4][oy] <= hi_x:
                    self._seen_cache[pt] = True
                    return True
            else:
                for sx, sy in e[4]:
                    if sx <= hi_x and sy <= hi_y:
                        self._seen_cache[pt] = True
                        return True
        self._seen_cache[pt] = False
        return False


def soldier_grid(soldiers, radius=None):
    """Build a per-seat Chebyshev spatial bucket index (cell size = visibility radius)."""
    return _SoldierGrid(soldiers, radius=radius)


def is_threat(unit, keeps):
    """Whoever does harm: a fighter; a lord only when he has left his own keep, a siege engine only when it has left its castle."""
    if unit["type"] in ENGINES:
        return distance(spot(unit), keeps[unit["owner"]]) > THREAT_RADIUS
    if unit["type"] == LORD:
        return distance(spot(unit), keeps[unit["owner"]]) > LORD_AT_HOME
    return unit["type"] in _FIGHTER_TYPES


def shows(unit, soldiers):
    """Whether she sees an enemy unit. Anybody sees every unit of the map - but an assassin only within ASSASSIN_SEEN
    tiles of one of her soldiers (that he also shows while he fights she does not use: she does not read what a
    unit does). `soldiers` may be an iterable of `(x, y)` tiles or a prebuilt `_SoldierGrid`."""
    if unit["type"] != ASSASSIN:
        return True
    if isinstance(soldiers, _SoldierGrid):
        return soldiers.sees(unit["x"], unit["y"])
    ux, uy = unit["x"], unit["y"]
    radius = ASSASSIN_SEEN
    return any(abs(ux - sx) <= radius and abs(uy - sy) <= radius for sx, sy in soldiers)


RECRUIT_TICKS = 24  # source: measured 25.12.2026 (BEFEHLE.md section 18: her views lay 20 to 120 ticks apart in team
# probe 38) and ai/brain/army.py WAVE (she recruits five at a view): at her slowest a recruit every 24 ticks
SHOWN_AFTER = 64  # source: BEFEHLE.md section 7, measured 24.12.2026 - the eye shows a recruit 32 to 64 ticks after
# the command
HASTE = 2  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: she begins twice as early as
# recruiting a man for each of his takes


def alarm(fighters):
    """How many ticks before a band of so many fighters is at her castle she counts it as coming, when it is on
    course for her and not yet nearer to her keep than to any other: twice the time it takes her to recruit a man
    for each of his at her slowest. Earlier than that its course may still turn."""
    return HASTE * (fighters * RECRUIT_TICKS + SHOWN_AFTER)


def _resolve_ranges(fight=None, ranges=None):
    """Resolve active shooter range map: explicit `ranges` > `fight["reach"]` > Vanilla `RANGE`."""
    active = dict(RANGE)
    source = (
        ranges
        if ranges is not None
        else ((fight or {}).get("reach") if isinstance(fight, dict) else None)
    )
    if source:
        for kind, dist in source.items():
            try:
                k = int(kind)
            except (TypeError, ValueError):
                continue
            if k in active and dist is not None and dist > 0:
                active[k] = dist
    return active


def _resolve_engines(fight=None, ranges=None):
    """Resolve active siege engine building-damage reach without turning non-damaging engines nonzero."""
    active = dict(ENGINES)
    source = (
        ranges
        if ranges is not None
        else ((fight or {}).get("reach") if isinstance(fight, dict) else None)
    )
    if source:
        for kind, base_reach in active.items():
            if base_reach > 0:
                val = source.get(kind)
                if val is not None and val > 0:
                    active[kind] = val
    return active


def reaches(unit, tile, *, ranges=None):
    """Whether a shooter reaches a tile from where he stands; False for a unit that does not shoot."""
    active = RANGE if ranges is None else ranges
    return unit["type"] in active and math.dist(spot(unit), tile) <= active[unit["type"]]


def near(keep, units):
    """The units within the threat radius of a keep, the nearest first. For three hours on 25.12.2026 a shooter who
    reached the keep from farther off counted too: then everybody at home went at him, by the recorded lists 9 of 10
    men at one archer 54 tiles away, and before an enemy's own castle 24 men into 30 swordsmen (the seventh checker's
    U4). He is met by as many as it takes now (ai/brain/army.py, _sortie)."""
    close = [u for u in units if distance(spot(u), keep) <= THREAT_RADIUS]
    return sorted(close, key=lambda u: (distance(spot(u), keep), u["nr"]))


def units_seen(table, me=None):
    """The rows of the bridge's table of every unit (ai/record/tables.py: English column names, rows of numbers) as
    read() takes them. Only what anybody sees of a unit is taken along - its number, owner, type and tile; the table
    holds more (health, targets), which is for the record of a match and not for her play.
    The units of the place `me` carry ten things more, which their owner sees: their "health"; the tile it "goes" to; "idle" -
    it stands where it wanted to go and does not fight -, "halts" - it stands short of that (STANDING) -, "strolls" - it walks
    on to that, but slowly (STROLLING) -, "fights" - the number of the unit it strikes at, 0 when that one has fallen and it
    stands on until its blow has run out, None when it fights no unit -, "at_ease" - it has no work in hand (AT_EASE) -,
    "unsent" - the game leads it home from wherever it walks to (RALLYING) -, "waits" - a peasant at the camp fire, free for a
    workplace or to be recruited - and "busy" - a peasant who is neither there nor standing at the keep where the new ones
    stand: he is on his way to a workplace or to become a soldier (both read state 109 for a while, and so does a peasant who
    has just appeared - the state alone does not tell a recruit)."""
    columns = table["columns"]
    at = [columns.index(name) for name in ("number", "owner", "type", "x", "y")]
    own = ("state", "walk_x", "walk_y", "health", "melee_target")
    own = None if me is None else [columns.index(name) for name in own]
    group_col = columns.index("group") if "group" in columns else None
    ammo_col = columns.index("stone_ammo") if "stone_ammo" in columns else None
    state_col = columns.index("state") if "state" in columns else None
    health_col = columns.index("health") if "health" in columns else None
    uid_col = (
        columns.index("uid")
        if "uid" in columns
        else (columns.index("kennung") if "kennung" in columns else None)
    )
    seen = []
    for row in table["rows"]:
        unit = dict(zip(("nr", "owner", "type", "x", "y"), (row[i] for i in at), strict=True))
        if own and unit["owner"] == me:
            if uid_col is not None and row[uid_col] is not None and int(row[uid_col]) > 0:
                unit["uid"] = int(row[uid_col])
            state, walk_x, walk_y, unit["health"], foe = (row[i] for i in own)
            unit["goes"] = walk_x, walk_y
            there = unit["goes"] == spot(unit)
            unit["idle"] = there and state not in FIGHTING
            unit["fights"] = foe if state == FIGHTING[0] else None
            unit["halts"] = state == STANDING and not there
            unit["strolls"] = state in STROLLING and not there
            unit["at_ease"] = state in AT_EASE
            unit["unsent"] = state == RALLYING
            peasant = unit["type"] == PEASANT
            unit["waits"] = peasant and state in AT_THE_FIRE
            unit["busy"] = peasant and state not in AT_THE_FIRE + AT_THE_KEEP
            if group_col is not None:
                unit["tribe"] = row[group_col]
            if ammo_col is not None and unit["type"] in SIEGE_RELOADABLE and row[ammo_col] >= 0:
                unit["stone_ammo"] = row[ammo_col]
        if (state_col is not None and row[state_col] in _DEATH_STATES) or (
            health_col is not None and row[health_col] is not None and row[health_col] <= 0
        ):
            # Strictly observable corpse/death animation; never exposes live foreign HP or state.
            unit["dying"] = True
        if own and unit["type"] == LORD:
            unit["health"] = row[
                own[3]
            ]  # of any lord: whoever points at him sees it (ai/catalog/fairness.json F12)
        seen.append(unit)
    return seen


class _VisibleUnits(list):
    """List subclass carrying the per-seat `_SoldierGrid` built during `visible_units()` so
    an immediately following `read()` reuses the exact same index without rebuilding it."""

    __slots__ = ("_vis_me", "_vis_radius", "_vis_soldiers", "_vis_grid")

    def __init__(self, items, me, radius, soldiers, grid):
        super().__init__(items)
        self._vis_me = me
        self._vis_radius = radius
        self._vis_soldiers = soldiers
        self._vis_grid = grid

    def living(self):
        """Return a `_VisibleUnits` subset excluding dying units while preserving the cached
        `_SoldierGrid` (which already excluded dying own soldiers during `visible_units()`)."""
        return _VisibleUnits(
            [u for u in self if not u.get("dying")],
            self._vis_me,
            self._vis_radius,
            self._vis_soldiers,
            self._vis_grid,
        )


def visible_units(view, units, me, *, soldier_grid=None):
    """L0 fairness visibility gate: strips enemy assassins outside `ASSASSIN_SEEN` tiles of `me`'s soldiers
    before movement history (`Watch.look`), tactical reading (`situation.read`), or fall tracking (`see_fall`)
    ever inspect them. Prevents hidden assassin paths or survival/death state from leaking into decisions.
    Fails closed for unknown foreign owners omitted from `view['players']` and null coordinates."""
    if not units:
        return []
    players = {int(p["slot"]): p for p in view.get("players", ()) if p.get("slot") is not None}
    her = players.get(me)
    her_team = int(her.get("team", 0)) if her is not None else 0
    allies = {
        slot
        for slot, p in players.items()
        if slot != me and her_team > 0 and int(p.get("team", 0)) == her_team
    }
    has_hostile_assassin = False
    soldiers = []
    for u in units:
        owner = u.get("owner")
        kind = u.get("type")
        if owner == me and kind in _SOLDIER_TYPES and not u.get("dying"):
            ux, uy = u.get("x"), u.get("y")
            if ux is not None and uy is not None:
                soldiers.append((int(ux), int(uy)))
        elif (
            kind == ASSASSIN and owner is not None and int(owner) != me and int(owner) not in allies
        ):
            has_hostile_assassin = True
    if not has_hostile_assassin:
        return list(units)
    grid = (
        soldier_grid
        if isinstance(soldier_grid, _SoldierGrid) and soldier_grid.radius == ASSASSIN_SEEN
        else _SoldierGrid(soldiers, ASSASSIN_SEEN)
    )
    filtered = []
    for u in units:
        owner = u.get("owner")
        if (
            u.get("type") == ASSASSIN
            and owner is not None
            and int(owner) != me
            and int(owner) not in allies
        ):
            ux, uy = u.get("x"), u.get("y")
            if ux is None or uy is None or not grid.sees(int(ux), int(uy)):
                continue
        filtered.append(u)
    return _VisibleUnits(filtered, me, ASSASSIN_SEEN, soldiers, grid)


def read(
    view,
    units,
    keeps,
    me,
    moves=None,
    stuck=(),
    lords=(),
    *,
    fight=None,
    ranges=None,
    soldier_grid=None,
):
    """The picture for the place `me`. `units`: every unit of the map as {"nr", "owner", "type", "x", "y"}; None or
    empty when the list could not be had ("blind"). `keeps`: place -> (x, y) of the keeps that stand NOW; a place
    without one is nobody. `moves`: how the units have moved since her view before (watch.Watch.look), or None. `stuck`: those of
    hers who stand short of their goal for good (watch.Watch.stuck): they have nothing to do either. `lords`: the places whose
    lord she has seen in this match. `fight`/`ranges`: optional live combat table or shooter range override map."""
    active_range = _resolve_ranges(fight=fight, ranges=ranges)
    active_engines = _resolve_engines(fight=fight, ranges=ranges)
    players = {p["slot"]: p for p in view["players"]}
    her = players[me]
    others = sorted(place for place in keeps if place != me)
    allies = [
        place
        for place in others
        if her["team"] > 0 and place in players and players[place].get("team") == her["team"]
    ]
    enemies = [
        place
        for place in others
        if not (her["team"] > 0 and place in players and players[place].get("team") == her["team"])
    ]
    # only what anybody sees of a unit goes on from here, whatever else the list holds (health, targets)
    seen = [
        {key: u[key] for key in ("nr", "owner", "type", "x", "y")}
        for u in units or ()
        if u.get("x") is not None and u.get("y") is not None
    ]
    # An enemy whose lord has fallen is beaten that moment, though his keep and his men are there for some 300 ticks more
    # (belege/2026-12-27_klettern/ergebnisse/k47_verluste_nach_dem_fall.txt): nobody goes at him any more, and his men are feared
    # until they are gone. A lord who lives is in every list from the second one on (k48_lord_immer_in_der_liste.txt there)
    living = {u["owner"] for u in seen if u["type"] == LORD}
    beaten = [place for place in enemies if seen and place in lords and place not in living]
    enemies_set = frozenset(enemies)
    mine = [u for u in seen if u["owner"] == me]
    own = [
        u
        for u in units or ()
        if u["owner"] == me and u.get("x") is not None and u.get("y") is not None
    ]  # with what units_seen() added for her own
    soldiers = [spot(u) for u in own if u["type"] in _SOLDIER_TYPES and not u.get("dying")]
    has_enemy_assassin = any(u["type"] == ASSASSIN and u["owner"] in enemies_set for u in seen)
    soldier_buckets = None
    if has_enemy_assassin:
        if isinstance(soldier_grid, _SoldierGrid) and soldier_grid.radius == ASSASSIN_SEEN:
            soldier_buckets = soldier_grid
        elif (
            isinstance(units, _VisibleUnits)
            and units._vis_me == me
            and units._vis_radius == ASSASSIN_SEEN
            and units._vis_grid is not None
            and units._vis_soldiers == soldiers
        ):
            soldier_buckets = units._vis_grid
        else:
            soldier_buckets = _SoldierGrid(soldiers, ASSASSIN_SEEN)
    hostile = [
        u
        for u in seen
        if u["owner"] in enemies_set
        and is_threat(u, keeps)
        and (u["type"] != ASSASSIN or soldier_buckets.sees(u["x"], u["y"]))
    ]
    threats = {place: near(keeps[place], hostile) for place in [me] + allies if place in keeps}
    her_units = owned(view["units"], me)
    goods = her["goods"]
    fighters = [
        u for u in seen if u["type"] in MELEE + RANGED and u["type"] not in RAIDERS + (ASSASSIN,)
    ]
    fighters += [u for u in hostile if u["type"] == ASSASSIN]  # the assassins she sees

    def at_keep(unit):
        """Whether a fighter stands at the keep of his own place."""
        return distance(spot(unit), keeps[unit["owner"]]) <= THREAT_RADIUS

    # every enemy who does harm and has left his own castle, whatever his kind - fighters, slaves with torches, siege engines -,
    # in bands, and where each band is heading by its course
    afield = [u for u in hostile if u["type"] != LORD and not at_keep(u)]
    bands, band_of = [], {}
    by_number = {u["nr"]: u for u in afield}
    for band in watch.bands(afield, moves):
        goal = watch.heads_for(band, keeps, THREAT_RADIUS) if watch.walks(band["move"]) else None
        members = [by_number[nr] for nr in band["units"]]
        told = {
            "owner": band["owner"],
            "units": band["units"],
            "kinds": band["kinds"],
            "centre": band["centre"],
            "tiles": band["tiles"],
            # from how far each of them does harm to a house; 0 for who has to come to it. With every shooter at the reach of his arrows
            # here, 2037 men instead of 842 were sent at the same enemies, summed over the looks of a match (29.12.2026,
            # DD-Berichte/SAI/belege/2026-12-29_abwehr-alle/nachspielen_1.txt)
            "far": {u["nr"]: active_engines.get(u["type"], 0) for u in members},
            "walks": watch.walks(band["move"]),
            "heads_for": goal[0] if goal else None,
            "ticks": round(goal[1]) if goal else None,
            # one of them stands at her keep; a shooter among them reaches it from where he stands
            "at_her_keep": me in keeps
            and any(distance(spot(u), keeps[me]) <= THREAT_RADIUS for u in members),
            "reaches_her": me in keeps
            and any(reaches(u, keeps[me], ranges=active_range) for u in members),
        }
        bands.append(told)
        band_of.update(dict.fromkeys(band["units"], told))

    def comes_at_her(unit):
        """Whether a fighter who has left his own castle comes at her. A band that walks comes at the castle its
        course leads to (watch.heads_for), and not at hers while it marches at another castle past her. A band
        that stands, one she does not know the move of, and one whose course leads to no castle: of all keeps on the
        map hers is the nearest to it - the rule for everybody until 25.12.2026, by which an army counted only once
        it was past half its way, and her recruits came that much later.
        A band of which one man stands at her keep comes at her whatever its course says, unless it walks home to its
        own castle: 21 swordsmen 43 tiles from her keep, shifting by a tile or two, read as "not coming" at two of
        four views (the seventh checker's U3, record of team probe 31).
        A band on course for her that is still far off counts only from the tick at which she has to begin
        recruiting against it (alarm): her record of team probe 38 through this rule without that limit - bands of
        4 to 9 fighters on course for her castle 2900 to 6300 ticks away, which then turned elsewhere.
        An army that has just turned back or goes at another castle is not coming at her. Final probes of the
        night (team probes 25 and 27, 25.12.2026): every host that left its castle made the other place recruit
        for its defence at once - 79 of 91 swordsmen in probe 27 were recruited so, and those men stayed: two
        players of her kind stood at 44 and 41 swordsmen at tick 24000."""
        if me not in keeps or at_keep(unit):
            return False
        here = spot(unit)
        nearest = min(keeps, key=lambda place: (distance(here, keeps[place]), place != me)) == me
        band = band_of.get(unit["nr"])
        if band is None:
            return nearest
        if band["heads_for"] == unit["owner"]:
            return False
        if band["at_her_keep"]:
            return True
        if band["heads_for"] is None:
            return nearest
        if band["heads_for"] != me:
            return False
        return nearest or band["ticks"] <= alarm(len(band["units"]))

    for band in bands:
        band["comes"] = any(comes_at_her(by_number[nr]) for nr in band["units"])

    def by_kind(group):
        """unit type -> how many of these units."""
        found = {}
        for unit in group:
            found[unit["type"]] = found.get(unit["type"], 0) + 1
        return found

    def at_his_keep(place):
        """How many fighters of a place stand at its own keep."""
        return sum(
            1
            for u in fighters
            if u["owner"] == place and distance(spot(u), keeps[place]) <= THREAT_RADIUS
        )

    raw_pop_fear = her.get("pop_fear", her.get("furcht_beliebtheit", 0)) or 0
    raw_fear_level = her.get("fear_level", her.get("furcht", 0)) or 0

    return {
        "me": me,
        "tick": view["tick"],
        "blind": not units,
        "team": her["team"],
        "teams": {
            place: players[place].get("team", 0) if place in players else 0 for place in others
        },
        "allies": allies,
        "enemies": enemies,
        "home": keeps.get(me),
        # her own lord: the tile he stands on and the health he has left
        "own_lord": next(
            ((spot(u), u["health"]) for u in own if u["type"] == LORD and "health" in u), None
        ),
        # the same with everything its owner sees of him, and what every lord on the map has left
        "lord_unit": next((u for u in own if u["type"] == LORD and "health" in u), None),
        "lords_health": {
            u["owner"]: u["health"] for u in units or () if u["type"] == LORD and "health" in u
        },
        "keeps": {place: tile for place, tile in keeps.items() if place not in beaten},
        "gold": goods[GOLD],
        "wood": goods[WOOD],
        "stone": goods[STONE],
        "pending_start_gold": int(her.get("pending_start_gold", 0) or 0),
        "pending_start_wood": int(her.get("pending_start_wood", 0) or 0),
        "pending_start_stone": int(her.get("pending_start_stone", 0) or 0),
        "pending_start_bread": int(her.get("pending_start_bread", 0) or 0),
        # every ware of hers by the number the market knows it by (the eye lists ware n at entry n - 1)
        "goods": {ware: pieces for ware, pieces in enumerate(goods, start=1)},
        "food": sum(goods[ware] for ware in FOOD),
        "fruit": goods[FOOD[-1]],
        "popularity": her["popularity"] / HUNDREDTHS,
        "weekly_change_without_tax": sum(
            raw_pop_fear if part == "pop_fear" else her[part] for part in PARTS
        )
        / HUNDREDTHS,
        # what her food, her working inns, her blessed people and her fear factor add to it, in points a week
        "food_part": her["pop_food"] / HUNDREDTHS,
        "ale": her["pop_ale"] / HUNDREDTHS,
        "religion": her["pop_religion"] / HUNDREDTHS,
        "pop_fear": raw_pop_fear / HUNDREDTHS,
        "fear_level": int(raw_fear_level),
        "population": her["population"],
        "housing": her["housing"],
        "tax_level": her["tax_level"],
        "rations": her["rations"],
        "idle_peasants": her_units.get(PEASANT, 0),
        "buildings": owned(view["buildings"], me),
        "units": her_units,  # her own, type -> number; there also when she is blind
        "army": {
            "melee": sorted(
                u["nr"] for u in mine if u["type"] in MELEE and u["type"] not in RAIDERS
            ),
            "ranged": sorted(u["nr"] for u in mine if u["type"] in RANGED),
            "raiders": sorted(u["nr"] for u in mine if u["type"] in RAIDERS),
        },
        # every enemy fighter she sees, with his tile: what her fighters may run into on their way
        "hostile": {u["nr"]: spot(u) for u in hostile},
        # ... and what kind of fighter he is
        "hostile_kinds": {u["nr"]: u["type"] for u in hostile},
        # everybody of her enemies she can fairly see, workers too: whose he is, what he is and his tile (takings.py)
        "people": {
            u["nr"]: (u["owner"], u["type"], spot(u))
            for u in seen
            if u["owner"] in enemies_set
            and (
                u["type"] != ASSASSIN
                or (soldier_buckets is not None and soldier_buckets.sees(u["x"], u["y"]))
            )
        },
        # enemy place -> the tile his lord stands at
        "lord_tiles": {
            u["owner"]: spot(u) for u in seen if u["type"] == LORD and u["owner"] in enemies
        },
        # enemy place -> how many fighters of her allies stand at his keep: an ally of hers is attacking there
        "allies_at": {
            place: sum(
                1
                for u in seen
                if u["owner"] in allies
                and u["type"] in MELEE + RANGED
                and distance(spot(u), keeps[place]) <= THREAT_RADIUS
            )
            for place in enemies
        },
        # enemy place -> how many of his fighters stand at his own castle: what a host that strikes now has to
        # beat. Empty while she has no list of the units
        "defence": {place: at_his_keep(place) for place in enemies} if units else {},
        # enemy place -> how many of his fighters stand away from his own castle: an army that has set off
        "field": (
            {
                place: sum(1 for u in fighters if u["owner"] == place) - at_his_keep(place)
                for place in enemies
            }
            if units
            else {}
        ),
        # enemy place -> how many of those come at her (comes_at_her): what her defence at home has to meet
        "approaching": (
            {
                place: sum(1 for u in afield if u["owner"] == place and comes_at_her(u))
                for place in enemies
            }
            if units
            else {}
        ),
        "approaching_kinds": (
            {
                place: by_kind([u for u in afield if u["owner"] == place and comes_at_her(u)])
                for place in enemies
            }
            if units
            else {}
        ),
        # ally -> how many of his own fighters stand at his keep: an ally who holds his own needs nobody of hers
        "guards": {place: at_his_keep(place) for place in allies},
        # ... and who they are, by kind - his lord with them: what fights beside the men she sends him. Empty while
        # she has no list of the units
        "guard_kinds": (
            {
                place: by_kind(
                    [
                        u
                        for u in seen
                        if u["owner"] == place
                        and u["type"] in MELEE + RANGED + (LORD,)
                        and at_keep(u)
                    ]
                )
                for place in allies
            }
            if units
            else {}
        ),
        # where the enemy shooters she sees stand and how far each of them shoots: [(tile, range)]
        "shooters": [
            (spot(u), active_range[u["type"]]) for u in hostile if u["type"] in active_range
        ],
        # every enemy fighter she sees with his tile and how far he shoots, 0 for one who fights hand to hand: what a
        # slave of hers has to fear on his way (ai/brain/raid.py)
        "foes": [
            (spot(u), active_range.get(u["type"], 0))
            for u in hostile
            if u["type"] in MELEE + RANGED
        ],
        # the houses of her enemies that burn, number -> raid.House; her starter fills it from the list of buildings
        # when it has one, and names the "roads" to them
        "houses": None,
        "positions": {u["nr"]: spot(u) for u in mine if u["type"] in MELEE + RANGED},
        # for the reckoning of a fight (ai/brain/battle.py): the kind of each fighter of hers; her shooters, who
        # fight beside her men at home - not her lord: a fight that leaves him alone is not won (the third
        # checker's P5, 25.12.2026); and by kind who stands at each enemy's castle, who of his is in
        # the field, and who of her allies stands at his keep. Empty while she has no list of the units
        "kinds": {u["nr"]: u["type"] for u in mine if u["type"] in MELEE + RANGED},
        "home_kinds": by_kind([u for u in mine if u["type"] in RANGED]),
        "defence_kinds": (
            {
                place: by_kind([u for u in fighters if u["owner"] == place and at_keep(u)])
                for place in enemies
            }
            if units
            else {}
        ),
        "field_kinds": (
            {
                place: by_kind([u for u in fighters if u["owner"] == place and not at_keep(u)])
                for place in enemies
            }
            if units
            else {}
        ),
        "allies_at_kinds": {
            place: by_kind(
                [
                    u
                    for u in seen
                    if u["owner"] in allies
                    and u["type"] in MELEE + RANGED
                    and distance(spot(u), keeps[place]) <= THREAT_RADIUS
                ]
            )
            for place in enemies
        },
        "idle": sorted(
            u["nr"]
            for u in own
            if (u.get("idle") or u["nr"] in stuck) and u["type"] in MELEE + RANGED
        ),
        "goes": {u["nr"]: u["goes"] for u in own if "goes" in u and u["type"] in MELEE + RANGED},
        "at_ease": {u["nr"] for u in own if u.get("at_ease") and u["type"] in RAIDERS},
        "strolls": {u["nr"] for u in own if u.get("strolls") and u["type"] in RAIDERS},
        "fights": {
            u["nr"]: u["fights"] for u in own if u.get("fights") is not None and u["type"] in MELEE
        },
        "unsent": sorted(u["nr"] for u in own if u.get("unsent") and u["type"] in MELEE),
        "recruits": sorted(u["nr"] for u in own if u.get("unsent") and u["type"] in RANGED),
        "health": {u["nr"]: u["health"] for u in own if "health" in u and u["type"] in MELEE},
        "busy_peasants": sum(1 for u in own if u.get("busy")),
        # her peasants at the camp fire; None while she has no list - the eye's own count of her peasants is too high
        "waiting_peasants": sum(1 for u in own if u.get("waits")) if units else None,
        "threats": {place: found for place, found in threats.items() if found},
        "enemy_lords": {
            u["owner"]: u["nr"] for u in seen if u["type"] == LORD and u["owner"] in enemies
        },
        # the enemies who have left their castles and do harm, of every kind, in bands (watch.bands): each with its owner, its units,
        # their kinds, its middle, whether it walks, and - for one whose course leads to a castle - which castle
        # and in how many ticks it is there if it goes on as it goes
        "bands": bands,
        # how far the shooter of hers who shoots farthest shoots, in tiles; 0 without one
        "reach": max(
            (active_range[u["type"]] for u in mine if u["type"] in active_range), default=0
        ),
        "reach_table": dict(active_range),
        # the tiles of her buildings; her starter fills it from the list of buildings when it has one
        "estate": [],
        # (the tile, how many men) where somebody nobody sees tears her houses down; her starter fills it (struck_unseen)
        "struck_unseen": None,
        # her own houses {number: raid.House}, the tile before the door of each, and where some fell to somebody's hands of late:
        # her starter fills these, too, for those who wait out there (lookout.py)
        "mine": {},
        "doors": {},
        "struck_lately": [],
        # her men who are out at these houses: at home all the same. Her starter fills it (army.Council.afield)
        "posted": (),
        # what a host against him has to beat: his melee units and shooters. His slaves are not counted (RAIDERS)
        "enemy_fighters": {
            place: sum(
                number
                for kind, number in owned(view["units"], place).items()
                if kind in MELEE + RANGED and kind not in RAIDERS + (ASSASSIN,)
            )
            # his assassins only as far as she sees them: the eye's count holds the hidden ones too (fairness F9,
            # the second checker's P11)
            + sum(1 for u in hostile if u["owner"] == place and u["type"] == ASSASSIN)
            for place in enemies
        },
        # Own reloadable siege engines (Catapult/Trebuchet) from the live unit table for boulder-reload tracking
        "siege_engines": [
            {
                "nr": u["nr"],
                "type": u["type"],
                "x": u["x"],
                "y": u["y"],
                **({"uid": int(u["uid"])} if u.get("uid") is not None else {}),
                **({"stone_ammo": u["stone_ammo"]} if "stone_ammo" in u else {}),
                **({"tribe": u["tribe"]} if "tribe" in u else {}),
            }
            for u in own
            if u["type"] in SIEGE_RELOADABLE
        ],
        "unit_uids": {
            u["nr"]: int(u["uid"]) for u in own if u.get("uid") is not None and int(u["uid"]) > 0
        },
        # Publicly visible fortification & economy indices per enemy (F12: visible buildings on the map)
        "enemy_fortifications": {
            place: float(
                sum(
                    number * FORTIFICATION_WEIGHTS[kind]
                    for kind, number in owned(view["buildings"], place).items()
                    if kind in FORTIFICATION_WEIGHTS
                )
            )
            for place in enemies
        },
        "enemy_economy": {
            place: float(
                sum(
                    number
                    for kind, number in owned(view["buildings"], place).items()
                    if kind in ECONOMY_BUILDINGS
                )
            )
            for place in enemies
        },
    }
