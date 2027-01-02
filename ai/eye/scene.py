"""The scene: everything about every unit, every building, every tree and the map, as the game holds it at one tick.

eye.lua hands out the game's own records (eye.all, at every tick) and the layers of the map (eye.land, whenever a tile has
changed). This file takes them apart and says in the fixed words of ai/catalog/status.json what each one is doing:

    scene = read(folder)                  the newest whole view, or None
    scene.unit(nr), scene.building(nr)    the status of one of them, in plain names
    scene.units.all(nr)                   every field of its record under the name OpenSHC gives it
    scene.units.rows(("owner", "x", "y")) the same few fields of all of them, quickly
    scene.way(nr)                         the way it is walking, tile by tile, as the game has planned it
    scene.course(nr)                      the same way with the tick at which it is on each of the tiles
    scene.tree(nr), scene.deposits()      a tree; where stone, iron and pitch lie in the ground
    scene.known_to(place)                 the same scene with only what a player on that place may know

Why somebody does what he does stands in causes.py, and what he has done so far in lives.py.

It decides nothing. Where a field stands comes from ai/catalog/memory.json and what a state means from states.json. Both were
read from the game's code; `check` holds them against the scene itself, so that a wrong place shows up in the first match.

Fair play (docs/FAIRNESS.md): the scene knows everything, for the page and for measuring. SamurAI's brain may only be
given what `known_to` leaves over.
"""

import json
import math
import os
import struct
from array import array
from functools import cached_property, lru_cache
from operator import itemgetter

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog")
HEAD = struct.Struct("<4s15I")  # source: ai/eye/eye.lua HEAD
END = struct.Struct("<i")
MATCH = 14  # source: ai/eye/eye.lua MATCH
SIZE = 400  # source: ai/brain/ways.py SIZE, the map is a diamond inside 400 x 400 tiles
TILES = 80400  # source: TileMapState.hpp, every layer has as many tiles
KINDS = 80  # source: UnitPropertiesDefinedData.hpp, every table of the kinds has 80 rows

# source: ai/eye/eye.lua counted - an empty place, and one that is being cleared
GONE_UNIT = (0, 12)
GONE_BUILDING = (0, 3)  # source: BuildingLogicalState.hpp, BLS_NONE and BLS_REMOVE
GONE_TREE = (0, 3)  # source: TreeState.hpp, an empty place, and one that is being cleared
WALKING = (2, 4)  # source: processUnitMove 0x00578C40, movementStatus of whoever is on his way
PARTS = 8  # source: processUnitMove, a tile has eight steps of the way
# source: ai/brain/ways.py STEPS
STEPS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
# source: BuildingType.hpp, killing pit and pitch ditch - hidden in the game (docs/FAIRNESS.md F12)
PITS = (67, 68)
ASSASSIN, ASSASSIN_SEEN = 73, 20  # source: ai/brain/situation.py ASSASSIN, ASSASSIN_SEEN
FIGHTS = (106, 107)  # source: UnitState.hpp US_MELEE_ATTACK, US_MELEE_ATTACK_WALL

# the pieces of eye.land. source: ai/eye/eye.lua PIECES
LAYERS = (
    "rows",
    "logic",
    "growth",
    "building",
    "height",
    "wall_owner",
    "damage",
    "area",
    "steps",
    "kinds",
    "growing",
)
FORMS = {
    "rows": "i",
    "logic": "I",
    "building": "H",
    "area": "H",
    "kinds": "i",
    "growing": "i",
}
# where the tables stand among the numbers of `kinds`. source: UnitPropertiesDefinedData.hpp, offsets divided by 4
HEALTH, ARROW, STONE, BOLT, MELEE = 0xA14 // 4, 0xB54 // 4, 0xC94 // 4, 0xDD4 // 4, 0xF14 // 4
# with which part of a step he is on the next tile, for each of the eight directions. source: processUnitMove, field_0x119cc
ENTERS = 0x119CC // 4

ENGINES = {1: "mangonel", 2: "ballista"}  # source: DefensiveTowerEngineType.hpp
GATES = {0: "open", 1: "closing", 2: "closed", 3: "opening"}  # source: GatePhase.hpp
GATEHOUSES = (45, 46)  # source: BuildingType.hpp

# ---- trees. source: Tree.hpp, TreeType.hpp and updateTreeStage 0x004F3960
APPLE_TREE = 15
SHRUBS = (0, *range(5, 15), *range(16, 20))  # they give no wood
ALIVE = 2  # source: UpdateWoodcutter - he only goes to a tree in this state
STAGES, LOGS, STEPS_TO = (
    7,
    0,
    280,
)  # Land.growing: seven stages for each kind; where the logs and the steps begin
GROWN = 3  # a tree of this stage gives the most logs, and an apple tree has apples; from the next one on nobody goes there
GROWS_EVERY = (
    8 * 64
)  # ticks between two steps of a tree on average: every 8 ticks one of 64 numbers is drawn
WOODCUTTER = 3  # source: UnitType.hpp
AT_THE_TREE = (
    1,
    2,
    3,
)  # source: UnitState_Woodcutter.hpp - walking to it, felling it, chopping it up

# what lies in the ground: ware -> (the bit of its tiles, how many of them a workplace needs under it, the workplace).
# source: Logic1.hpp L_BOULDERS, L_IRON, L_OIL; shc-lexicon map_rules.json; BuildingType.hpp; ResourceType.hpp
DEPOSITS = {4: (0x20000, 8, 20), 6: (0x80000, 4, 5), 7: (0x80000000, 1, 6)}
KEEPS = range(40, 45)  # source: BuildingType.hpp
# what a tile looks like, the first that fits: (its bits, the word of it, its number on the page). source of the bits: Logic1.hpp. A moat
# that is only planned has a bit of its own, which goes when it is dug (planMoat, advanceMoatDigProgress 0x00500500); a crenellated wall
# keeps the bit of a wall (placeWalls), and so does a low one
OUTSIDE, GROUND = 0, 1
LOOKS = (
    (0x30, "border", 9),
    (0x40000000, "moat", 4),
    (0x4000, "moat_planned", 15),
    (0x800, "stairs", 18),
    (0x200 | 0x400000, "crenel", 16),
    (0x10000, "low_wall", 17),
    (0x100, "wall", 7),
    (DEPOSITS[6][0], "iron", 13),
    (DEPOSITS[4][0], "stone", 12),
    (DEPOSITS[7][0], "pitch", 14),
    (0x1, "sea", 2),
    (0x100000, "river", 19),
    (0x200000, "ford", 3),
    (0x80, "rock", 5),
    (0x20000000, "marsh", 8),
    (0x1000000 | 0x2000000 | 0x4000000 | 0x8000000, "farm_field", 11),
)
# No attack takes health from these. source: BuildingTypeHasHealth 0x005B9458 in Stronghold Crusader.exe (read 01.01.2027), which
# processDamageToBuilding and processEntityDamageToBuildingCollateral ask first. Stockpile, ruins, keeps, drawbridge, campfire, signpost,
# parade grounds, campground, killing pit, pitch ditch, doors of a keep, pond. The pile of a quarry has no health at all (BuildingHP
# 0x005BA218), and what has none is not hit either
UNBREAKABLE = (10, 21, *range(39, 45), 49, 51, 52, 53, *range(55, 60), 67, 68, 71, 72, 73, 104)
# who strolls about without a goal: burning man, drunk, healer, dog, jester, chicken, mother, child, juggler, fire-eater. Their way is
# drawn by lot and the goal in their record is an old one. source: the callers of planRandomWalkForUnit, UnitType.hpp
STROLLS = {2, 34, 35, 52, 57, 62, 63, 64, 65, 66}
NO_WORKERS = {
    1,
    9,
}  # a peasant at the camp fire and an ox name a building they belong to, and it has no list with them


def _load(name):
    with open(os.path.join(CATALOG, name), encoding="utf-8") as file:
        return json.load(file)


MEMORY, STATES, WORDS = _load("memory.json"), _load("states.json"), _load("status.json")
STATE_LIST = {int(kind): STATES["kinds"][name] for kind, name in STATES["of_type"].items()}
GROUP = {kind: group for group, kinds in WORDS["groups"].items() for kind in kinds}
# a state the lists of the game's code do not name
UNKNOWN = {"de": "unbekannt", "body": "decides", "work": None}


@lru_cache(maxsize=None)
def state_of(kind, state):
    """(name, what states.json says about it) of a state of this kind of unit; the name is None where the code has none."""
    name = STATE_LIST.get(kind, {}).get(str(state)) or STATES["kinds"]["all"].get(str(state))
    return name, STATES["names"].get(name, UNKNOWN)


def task_word(reason, walks):
    """The word for what somebody with this reason of an order is there for; "free" is who has none. None for a reason that a newer
    or older brain gives and that has no word (yet)."""
    if reason == "free":
        return reason
    word = WORDS["reasons"].get(reason, {}).get("word")
    return "marches" if word == "gathers" and walks else word


SENT = ("fighter", "engine", "lord")  # the groups of units that get orders


class Records:
    """The records of all units, all buildings or all trees, as they lay in memory. Place 1 is the first."""

    def __init__(self, raw, size, fields, gone, state="logicalState"):
        self.raw, self.size, self.fields, self.state = raw, size, fields, state
        self.many = len(raw) // size
        self.gone = gone
        self._readers = _readers(json.dumps(fields), size)

    def get(self, nr, name):
        """One field of one record; a field with several numbers comes as a tuple."""
        at, code, many = self.fields[name]
        found = struct.unpack_from("<%d%s" % (many, code), self.raw, (nr - 1) * self.size + at)
        return found if many > 1 else found[0]

    def all(self, nr):
        """Every field of one record under its name."""
        return {name: self.get(nr, name) for name in self.fields}

    def rows(self, names):
        """[(number, field, field ...)] of everyone who is there, the fields in the order asked for. One number each."""
        reader, order = self._readers((self.state, *names))
        gone = self.gone
        found = []
        for nr, row in enumerate(reader.iter_unpack(self.raw), 1):
            state, *values = order(row)
            if state not in gone:
                found.append((nr, *values))
        return found

    @cached_property
    def there(self):
        """The numbers of everyone who is there."""
        return tuple(row[0] for row in self.rows(("uid",)))


@lru_cache(maxsize=None)
def _readers(fields, size):
    fields = json.loads(fields)

    @lru_cache(maxsize=None)
    def reader(names):
        """How to take these fields out of a record of `size` bytes in one go, and how to put them into this order."""
        form, at = ["<"], 0
        inside = sorted(set(names), key=lambda name: fields[name][0])
        for name in inside:
            start, code, many = fields[name]
            if many != 1:
                raise ValueError("%s has %d numbers" % (name, many))
            form.append("%dx%s" % (start - at, code))
            at = start + struct.calcsize(code)
        form.append("%dx" % (size - at))
        return struct.Struct("".join(form)), itemgetter(*(inside.index(name) for name in names))

    return reader


class Land:
    """The layers of the map. A tile is (x, y), as everywhere in SamurAI; `at` gives its place in the layers."""

    def __init__(self, raw):
        magic, self.number, self.tick, pieces, self.born, *_ = HEAD.unpack_from(raw)
        self.raw = raw  # as it came, for the page's view with the game's pictures (pictures.py)
        sizes = struct.unpack_from("<%dI" % pieces, raw, HEAD.size)
        at = HEAD.size + 4 * pieces
        if magic != b"LND1" or len(raw) != at + sum(sizes) + END.size:
            raise ValueError("eye.land")
        for name, size in zip(LAYERS, sizes, strict=True):
            layer = array(FORMS.get(name, "B"))
            layer.frombytes(raw[at : at + size])
            setattr(self, name, layer)
            at += size
        # each row of the game's table: the x of its first tile, the place of that tile, and what to add to an x
        self.adds = self.rows[2::3]
        self.firsts, self.begins = self.rows[0::3], self.rows[1::3]

    def ends(self, y):
        """The place after the last tile of row y."""
        return self.begins[y + 1] if y + 1 < SIZE else TILES

    def at(self, x, y):
        """The place of a tile in the layers, None outside the map."""
        if not 0 <= y < SIZE:
            return None
        place = self.adds[y] + x
        return place if self.begins[y] <= place < self.ends(y) else None

    def on(self, layer, x, y):
        """What a layer says about a tile, 0 outside the map."""
        place = self.at(x, y)
        return 0 if place is None else getattr(self, layer)[place]

    @cached_property
    def sites(self):
        """{number of a building: [its tiles]}, from the game's own map of the buildings."""
        found, building = {}, self.building
        for y in range(SIZE):
            begin, x0 = self.begins[y], self.firsts[y]
            for x, number in enumerate(building[begin : self.ends(y)], x0):
                if number:
                    found.setdefault(number, []).append((x, y))
        return found

    @cached_property
    def looks(self):
        """The number of what each tile looks like (LOOKS), in the order of the layers."""
        known = {
            what: next((number for bits, _, number in LOOKS if what & bits), GROUND)
            for what in set(self.logic)
        }
        return bytes(map(known.__getitem__, self.logic))

    def rolled(self, layer):
        """A layer as SIZE x SIZE bytes, row by row, 0 outside the map."""
        layer, found = bytes(layer), bytearray(SIZE * SIZE)
        for y in range(SIZE):
            begin, end = self.begins[y], self.ends(y)
            at = y * SIZE + self.firsts[y]
            found[at : at + end - begin] = layer[begin:end]
        return bytes(found)

    @cached_property
    def deposits(self):
        """[(ware, [its tiles])] of every field of stone, iron and pitch, the largest first: tiles that touch each other, also
        at a corner. The game never uses them up."""
        found, logic = [], self.logic
        for ware, (bit, _, _) in DEPOSITS.items():
            left = set()
            for y in range(SIZE):
                begin, x0 = self.begins[y], self.firsts[y]
                for x, what in enumerate(logic[begin : self.ends(y)], x0):
                    if what & bit:
                        left.add((x, y))
            while left:
                field, edge = [], [left.pop()]
                while edge:
                    x, y = edge.pop()
                    field.append((x, y))
                    for dx, dy in STEPS:
                        if (near := (x + dx, y + dy)) in left:
                            left.discard(near)
                            edge.append(near)
                found.append((ware, sorted(field)))
        return sorted(found, key=lambda one: -len(one[1]))

    def melee(self, kind, victim):
        """What one tick hand to hand takes off the victim's health."""
        return self.kinds[MELEE + KINDS * kind + victim]


def side_of(tile, tiles):
    """On which side of these tiles a tile lies, as a direction from 0 (up the map, y gets smaller) clockwise to 7."""
    left, right = min(x for x, _ in tiles), max(x for x, _ in tiles)
    top, bottom = min(y for _, y in tiles), max(y for _, y in tiles)
    step = (tile[0] > right) - (tile[0] < left), (tile[1] > bottom) - (tile[1] < top)
    return STEPS.index(step) if step in STEPS else None


# what the list of all units is made of
UNIT = (
    *(
        "uid",
        "owner",
        "unitType",
        "x",
        "y",
        "health",
        "maxHealth",
        "state",
        "movementStatus",
        "dying",
    ),
    *("facingDirection", "requestedDestinationX", "requestedDestinationY"),
)


class Scene:
    def __init__(self, raw, land=None, tasks=None, mind=None, hand=None):
        magic, self.number, self.tick, self.view, self.seed, *rest = HEAD.unpack_from(raw)
        units, unit_size, buildings, building_size, self.land_number, self.born, *rest = rest
        trees, tree_size, things, thing_size, self.pictures_number = rest
        middle = HEAD.size + units * unit_size
        behind = middle + buildings * building_size
        last = behind + trees * tree_size
        end = last + things * thing_size
        if (
            magic != b"EYE1"
            or len(raw) < end + END.size
            or END.unpack_from(raw, end)[0] != self.number
        ):
            raise ValueError("eye.all")
        sizes = (MEMORY["unit_size"], MEMORY["building_size"], MEMORY["tree_size"])
        if (unit_size, building_size, tree_size) != sizes:
            raise ValueError("records of another size")
        self.units = Records(raw[HEAD.size : middle], unit_size, MEMORY["unit"], GONE_UNIT)
        self.buildings = Records(
            raw[middle:behind], building_size, MEMORY["building"], GONE_BUILDING
        )
        self.trees = Records(raw[behind:last], tree_size, MEMORY["tree"], GONE_TREE, "state")
        # whole, as they lay in memory, for the page's view with the game's pictures (pictures.py); the things only while it is looked at
        self.raw, self.things = raw, things
        self.land = land
        # {place: {unit: (reason, verb, where or whom)}} - the orders of the SamurAIs that play here
        self.tasks = tasks or {}
        # {place: {unit: (uid, epoch)}} and {place: epoch} for strict UID/epoch identity matching
        self.task_meta = {}
        self.hand_meta = {}
        self.task_epoch = {}
        # {place: mind summary} and {place: {unit: hand dispatch/refusal outcome}} from tasks<place>.json
        self.mind = mind or {}
        self.hand = hand or {}
        self.file = None  # the open file this was read from (read)

    # ---- units

    def body(self, kind, state, movement, dying=0):
        """The word for what the body does. Whether somebody stands or walks tells his movement, not his state: a state
        like "goes to the gathering point" goes on after he has arrived."""
        if dying:
            return "dies"
        word = state_of(kind, state)[1]["body"]
        if word in ("stands", "walks"):
            return "walks" if movement in WALKING else "stands"
        return word

    def _order_for(self, nr, owner):
        """Return the task tuple for `(owner, nr)` ONLY when its explicit `(uid, epoch)` matches this unit."""
        order = self.tasks.get(owner, {}).get(nr)
        if order is None:
            return None
        meta = self.task_meta.get(owner, {}).get(nr)
        if meta is not None:
            exp_uid, exp_epoch = meta
            if exp_uid is not None:
                if (
                    not 1 <= nr <= self.units.many
                    or self.units.get(nr, "logicalState") in GONE_UNIT
                    or exp_uid <= 0
                    or self.units.get(nr, "uid") != exp_uid
                ):
                    return None
            seat_epoch = self.task_epoch.get(owner)
            if seat_epoch is not None and exp_epoch is not None and exp_epoch != seat_epoch:
                return None
        return order

    def _hand_for(self, nr, owner):
        """Return the Hand outcome for `(owner, nr)` ONLY when BOTH explicit `uid` and `epoch` match this unit."""
        info = self.hand.get(owner, {}).get(nr)
        if not isinstance(info, dict):
            return None
        if not 1 <= nr <= self.units.many or self.units.get(nr, "logicalState") in GONE_UNIT:
            return None
        meta = self.hand_meta.get(owner, {}).get(nr)
        exp_uid = info.get("uid")
        if exp_uid is None and meta is not None:
            exp_uid = meta[0]
        if exp_uid is None:
            return None
        try:
            exp_uid_i = int(exp_uid)
        except (TypeError, ValueError):
            return None
        if exp_uid_i <= 0 or self.units.get(nr, "uid") != exp_uid_i:
            return None
        exp_epoch = info.get("epoch")
        if exp_epoch is None and meta is not None:
            exp_epoch = meta[1]
        seat_epoch = self.task_epoch.get(owner)
        if seat_epoch is not None:
            if exp_epoch is None:
                return None
            try:
                if int(exp_epoch) != int(seat_epoch):
                    return None
            except (TypeError, ValueError):
                return None
        return info

    def task(self, nr, kind, owner, state, body):
        """The word for what a fighter is there for, None where nobody has said it."""
        by_state = state_of(kind, state)[1].get("task")
        if by_state:
            return by_state
        if owner not in self.tasks or GROUP.get(kind) not in SENT:
            return None
        order = self._order_for(nr, owner)
        return task_word(order[0] if order else "free", body == "walks")

    def way(self, nr):
        """The tiles he still has to walk, the next one first; [] for whoever is not on his way. The game keeps the whole
        plan in his record: the tile it began on, and half a byte for each step."""
        return self._plan(nr)[0]

    def _plan(self, nr):
        """(the tiles still to walk, whether the plan ends where his record says he is going, whether he is in the step to
        the first of these tiles already)"""
        get = self.units.get
        if get(nr, "movementStatus") not in WALKING:
            return [], True, False
        x, y = get(nr, "ladderExitXPosition"), get(nr, "ladderExitYPosition")
        done, whole = get(nr, "currentIndexInPathPlan"), get(nr, "totalSizeOfPathPlan")
        plan, tiles = get(nr, "pathPlanStart"), []
        for step in range(max(0, min(whole, 2 * len(plan)))):
            way = plan[step // 2] >> 4 if step & 1 else plan[step // 2] & 0xF
            if way >= len(STEPS):
                return [], False, False
            x, y = x + STEPS[way][0], y + STEPS[way][1]
            tiles.append((x, y))
        # through a gate, up a stair or a ladder his way is planned as far as that, and the rest from there. source: updateClimbing
        fits = get(nr, "climbDataID") != 0 or (x, y) == (
            get(nr, "destinationXPosition"),
            get(nr, "destinationYPosition"),
        )
        here = get(nr, "x"), get(nr, "y")
        ahead = tiles[max(0, done - 1) :]  # the step he is in was counted when it began
        if ahead and ahead[0] == here:
            return ahead[1:], fits, False
        return ahead, fits, done > 0 and bool(ahead)

    def goal(self, nr):
        """Where he walks to, None for somebody who does not walk."""
        get = self.units.get
        if get(nr, "movementStatus") not in WALKING:
            return None
        way, fits, _ = self._plan(nr)
        if way and not fits and get(nr, "unitType") in STROLLS:
            return way[-1]
        return get(nr, "requestedDestinationX"), get(nr, "requestedDestinationY")

    def course(self, nr):
        """[(tick, x, y)] - when he will be on each tile of his way, if nothing holds him up and he keeps his pace."""
        way, _, begun = self._plan(nr)
        pace = self.pace(nr)
        if not way or pace is None:
            return []
        part, progress = pace / PARTS, self.units.get(nr, "stepProgress")
        a_move = self.units.get(nr, "stateBasedSpeed") + 1  # so many parts he goes at once
        x, y = self.units.get(nr, "x"), self.units.get(nr, "y")
        begin = (
            -progress if begun else max(0, PARTS - progress)
        )  # of the step to the next tile, in parts from now on
        found = []
        for to in way:
            step = to[0] - x, to[1] - y
            enters = (
                self.land.kinds[ENTERS + STEPS.index(step)]
                if self.land and step in STEPS
                else PARTS // 2
            )
            parts = max(1, begin + enters)
            held = held_up(self.units.get(nr, "moveDelay"), math.ceil(parts / a_move))
            found.append((self.tick + math.ceil(parts * part) + held, *to))
            begin, (x, y) = begin + PARTS, to
        return found

    def pace(self, nr):
        """Ticks for one tile at an uninterrupted pace, or None without a valid speed."""
        get = self.units.get
        slow, run = get(nr, "calculatedMovementSpeed"), get(nr, "stateBasedSpeed")
        # source: updateUnits - a move every slow + run + delay + 1 ticks, of run + 1 parts; the delay wears off (held_up)
        if run < 0 or slow + run + 1 <= 0:
            return None
        return PARTS * (slow + run + 1) / (run + 1)

    def unit(self, nr):
        """The status of one unit, or None when there is none."""
        if not 1 <= nr <= self.units.many:
            return None
        r = self.units.all(nr)
        if r["logicalState"] in GONE_UNIT:
            return None
        kind, state = r["unitType"], r["state"]
        name, told = state_of(kind, state)
        body = self.body(kind, state, r["movementStatus"], r["dying"])
        group = GROUP.get(kind)
        course, fits = self.course(nr), self._plan(nr)[1]
        stands_on = self.land.on("building", r["x"], r["y"]) if self.land else 0
        his = {
            "number": nr,
            "uid": r["uid"],
            "owner": r["owner"],
            "kind": kind,
            "group": group,
            "tile": (r["x"], r["y"]),
            "height": self.land.on("height", r["x"], r["y"]) if self.land else None,
            "area": self.land.on("area", r["x"], r["y"]) if self.land else None,
            "stands_on": stands_on or None,  # number of the building, e.g. a tower
            "health": r["health"],
            "most_health": r["maxHealth"],
            "body": body,
            "work": told["work"] if group == "worker" else None,
            "task": self.task(nr, kind, r["owner"], state, body),
            "order": self._order_for(nr, r["owner"]),
            "state": state,
            "state_name": name,
            "does": told["de"],
            "faces": r["facingDirection"],
            "goal": self.goal(nr) if body == "walks" else None,
            "came_from": (r["ladderExitXPosition"], r["ladderExitYPosition"])
            if r["totalSizeOfPathPlan"] > 0
            else None,  # where his last way began
            "way": [(x, y) for _, x, y in course],
            "way_ticks": [tick for tick, *_ in course],
            "way_fits": fits,
            "ticks_a_tile": self.pace(nr),
            "ticks_left": course[-1][0] - self.tick if course else 0,
            "runs": r["stateBasedSpeed"] > 0,
            "workplace": r["workplaceBuildingID_1"] or None,
            "load": r["resourceToDeposit"],
            "hidden": bool(r["isHidden"]),
            "selected": bool(r["isSelected"]),
            "band": r["tribeID"] or None,
            "band_for": r["aiUnitBehaviourType"] or None,  # what a computer lord wants him for
            "strikes_at": r["attackedUnitID"] or None,
            "struck_by_many": r["attackedBy"],
            "last_struck_by": r["lastAttackerUnitID"] or None,
            "told_to": r["targetingType"],
            "told_unit": r["targetedUnitID__OR__engineerMannedSiegeEngineRef"] or None,
            "aims_at": r["aimedAtUnitID"] or None,
        }
        if self.land:
            at = self.land.kinds
            his["takes"] = {
                "arrow": at[ARROW + kind],
                "stone": at[STONE + kind],
                "bolt": at[BOLT + kind],
            }
        return his

    def list_units(self):
        """[(number, uid, owner, kind, x, y, health, most health, body, work, task, faces, what he does in German, his
        goal while he walks)] of all units, for a list or a map."""
        found = []
        for nr, *row in self.units.rows(UNIT):
            uid, owner, kind, x, y, health, most, state, moves, dying, faces, *goal = row
            body, told = self.body(kind, state, moves, dying), state_of(kind, state)[1]
            work = told["work"] if GROUP.get(kind) == "worker" else None
            task = self.task(nr, kind, owner, state, body)
            goal = goal if body == "walks" else None
            line = (nr, uid, owner, kind, x, y, health, most, body, work, task, faces)
            found.append((*line, told["de"], goal))
        return found

    # ---- buildings

    def fares(self, r):
        """The word for how a building fares, from its record."""
        places = r["buildingTypeBasedEmployeeCount"] > 0
        if r["fireDuration"] > 0:
            return "burns"
        if r["sleeping"]:
            return "asleep"
        if places and not r["hasAccessToKeep"]:
            return "cut_off"
        if places:
            return "runs" if r["currentEmployeeCount"] > 0 else "unstaffed"
        return "stands"

    def building(self, nr):
        """The status of one building, or None when there is none."""
        if not 1 <= nr <= self.buildings.many:
            return None
        r = self.buildings.all(nr)
        if r["logicalState"] in GONE_BUILDING:
            return None
        entry = (r["buildingEntryX"], r["buildingEntryY"])
        tiles = self.land.sites.get(nr, []) if self.land else []
        wide = max(x for x, _ in tiles) - min(x for x, _ in tiles) + 1 if tiles else None
        deep = max(y for _, y in tiles) - min(y for _, y in tiles) + 1 if tiles else None
        kind, workers = r["buildingType"], [w for w in r["workerID"] if w > 0]
        return {
            "number": nr,
            "uid": r["uid"],
            "owner": r["owner"],
            "kind": kind,
            "tile": (r["x"], r["y"]),
            "side": r["widthOrHeight"],  # tiles a side, as the game reckons with it
            "wide": wide,  # what it really covers on the map
            "deep": deep,
            "tiles": tiles,
            "faces": r["orientation"],
            "entry": entry if entry != (0, 0) else None,
            "entry_side": side_of(entry, tiles) if tiles and entry != (0, 0) else None,
            "area": self.land.on("area", *entry) if self.land else None,
            "reached": bool(r["hasAccessToKeep"]),
            "health": r["currentHealth"],
            "most_health": r["maxHealth"],
            "fares": self.fares(r),
            "burns_for": r["fireDuration"],
            "places": r["buildingTypeBasedEmployeeCount"],
            "staff": r["currentEmployeeCount"],
            "open_places": r["currentlyNeededEmployeeCount"],
            "workers": workers,
            "ware": r["currentStoredResourceType"] or None,
            "stock": r["currentNumberOfResource"],
            "room": r["currentLimitOfResource"],
            "makes": r["producedItemType"] or None,
            "gate": GATES.get(r["gatePhase"]) if kind in GATEHOUSES else None,
            "engine": ENGINES.get(r["defensiveTowerEngineType"]),
            "on_top": self._on_top.get(nr, []),
        }

    @cached_property
    def _on_top(self):
        """{building: [units that stand on its tiles]}"""
        found = {}
        if self.land:
            layer = self.land.building
            for nr, tile in self.units.rows(("tile",)):
                if 0 <= tile < TILES and layer[tile]:
                    found.setdefault(layer[tile], []).append(nr)
        return found

    def list_buildings(self):
        """[(number, uid, owner, kind, x, y, health, most health, how it fares, staff, places, entry x, entry y)] of all buildings."""
        names = (
            *(
                "uid",
                "owner",
                "buildingType",
                "x",
                "y",
                "currentHealth",
                "maxHealth",
                "currentEmployeeCount",
            ),
            *("buildingTypeBasedEmployeeCount", "buildingEntryX", "buildingEntryY"),
            *("fireDuration", "sleeping", "hasAccessToKeep"),
        )
        found = []
        for nr, *row in self.buildings.rows(names):
            uid, owner, kind, x, y, health, most, staff, places, entry_x, entry_y = row[:11]
            fares = self.fares(dict(zip(names, row, strict=True)))
            found.append(
                (nr, uid, owner, kind, x, y, health, most, fares, staff, places, entry_x, entry_y)
            )
        return found

    # ---- trees, and what lies in the ground

    def tree_fares(self, state, kind, stage, health, most, felled, burning):
        """The word for how a tree fares."""
        if burning > 0:
            return "burns"
        if felled:
            return "falls" if felled == 1 else "lies"
        if kind == APPLE_TREE:
            return "ripe" if stage == GROWN else "grows"
        if kind in SHRUBS or state != ALIVE:
            return "scenery"
        if stage > GROWN:
            return "withers"
        if health < most:
            return "chopped"
        return "grown" if stage == GROWN else "grows"

    TREE = ("state", "treeType", "stage", "health", "maxHealth", "fellState", "burningCountdown")

    def list_trees(self):
        """[(number, uid, kind, x, y, how it fares, logs left, stage)] of all trees and shrubs."""
        names = ("uid", "xPosition", "yPosition", "woodChunksLeft", *self.TREE)
        found = []
        for nr, uid, x, y, logs, *row in self.trees.rows(names):
            found.append((nr, uid, row[1], x, y, self.tree_fares(*row), logs, row[2]))
        return found

    @cached_property
    def cutters(self):
        """{tree: [the woodcutters who go to it or work at it]}"""
        found = {}
        names = ("unitType", "state", "workplaceBuildingTilePosition", "woodcutterTreeUID")
        for nr, kind, state, tree, uid in self.units.rows(names):
            if kind == WOODCUTTER and state in AT_THE_TREE and 1 <= tree <= self.trees.many:
                if self.trees.get(tree, "uid") == uid:
                    found.setdefault(tree, []).append(nr)
        return found

    def tree(self, nr):
        """The status of one tree, or None when there is none."""
        if not 1 <= nr <= self.trees.many:
            return None
        r = self.trees.all(nr)
        if r["state"] in GONE_TREE:
            return None
        kind, stage, fares = r["treeType"], r["stage"], self.tree_fares(*(r[n] for n in self.TREE))
        grown_in = most_logs = None
        if self.land and 0 <= kind < 20 and kind not in SHRUBS and kind != APPLE_TREE:
            row = STAGES * kind
            most_logs = self.land.growing[LOGS + row + GROWN]
            if fares == "grows":
                steps = self.land.growing[STEPS_TO + row + GROWN] - r["stageTracker"]
                grown_in = max(0, steps) * GROWS_EVERY
        return {
            "number": nr,
            "uid": r["uid"],
            "kind": kind,
            "tile": (r["xPosition"], r["yPosition"]),
            "fares": fares,
            "stage": stage,
            "logs": r["woodChunksLeft"],
            "most_logs": most_logs,  # what it gives when it is full-grown
            "grown_in": grown_in,  # ticks, on average
            "health": r["health"],
            "most_health": r["maxHealth"],
            "cutters": self.cutters.get(nr, []),
            "farm": r["appleFarmID"] or None,
        }

    def deposits(self):
        """Every field of stone, iron and pitch in the ground: its ware and tiles, which of them no building covers, the workplaces
        that stand on it, whether it is large enough for one, and how far it is from each keep (tiles, straight)."""
        if self.land is None:
            return []
        homes, places = {}, {}
        for nr, owner, kind, x, y in self.buildings.rows(("owner", "buildingType", "x", "y")):
            if kind in KEEPS:
                homes[owner] = x, y
            places[nr] = owner, kind
        found = []
        for number, (ware, tiles) in enumerate(self.land.deposits, 1):
            _, needs, workplace = DEPOSITS[ware]
            on = {}
            for tile in tiles:
                on[self.land.on("building", *tile)] = on.get(self.land.on("building", *tile), 0) + 1
            here = [nr for nr in on if nr in places and places[nr][1] == workplace]
            middle = sum(x for x, _ in tiles) / len(tiles), sum(y for _, y in tiles) / len(tiles)
            tile = min(tiles, key=lambda at: max(abs(at[0] - middle[0]), abs(at[1] - middle[1])))
            found.append(
                {
                    "number": number,
                    "ware": ware,
                    "tile": tile,
                    "tiles": tiles,
                    "free": on.get(0, 0),
                    "enough": len(tiles) >= needs,
                    "workplaces": here,
                    "far": {
                        owner: min(max(abs(x - home[0]), abs(y - home[1])) for x, y in tiles)
                        for owner, home in sorted(homes.items())
                    },
                }
            )
        return found

    # ---- what a player may know, and whether the numbers can be right

    def known_to(self, place, friends=()):
        return Known(self, place, friends)

    def check(self):
        """Hold the scene against itself: {question: (how many times right, how many times asked)}. A field that stands
        somewhere else in the game than ai/catalog/memory.json says answers these questions wrong in nearly every case."""
        asked = {}

        def ask(question, right):
            good, many = asked.get(question, (0, 0))
            asked[question] = good + bool(right), many + 1

        land = self.land
        names = (
            "unitType",
            "x",
            "y",
            "tile",
            "health",
            "maxHealth",
            "movementStatus",
            "state",
            "workplaceBuildingID_1",
        )
        for nr, kind, x, y, tile, health, most, moves, state, workplace in self.units.rows(names):
            ask("the state of a unit has a name", state_of(kind, state)[0])
            ask("health is at most the full health", 0 <= health <= most)
            if land:
                ask("a unit's tile lies at its x and y", land.at(x, y) == tile)
                if kind != 55:  # a lord's health hangs on who he is, not on his kind alone
                    ask("full health is that of the kind", most == land.kinds[HEALTH + kind])
            if moves in WALKING and kind not in STROLLS:
                ask("the plan of a way ends at its goal", self._plan(nr)[1])
            works = GROUP.get(kind) == "worker" and kind not in NO_WORKERS
            if works and 1 <= workplace <= self.buildings.many:
                ask(
                    "a worker is on his workplace's list",
                    nr in self.buildings.get(workplace, "workerID"),
                )
        for _, x, y, tile, stage, health, most in self.trees.rows(
            ("xPosition", "yPosition", "tile", "stage", "health", "maxHealth")
        ):
            ask("a tree's stage is one of seven", 0 <= stage < STAGES)
            ask("a tree's health is at most its full health", health <= most)
            if land:
                ask("a tree's tile lies at its x and y", land.at(x, y) == tile)
        for nr, x, y, health, most, entry_x, entry_y in self.buildings.rows(
            ("x", "y", "currentHealth", "maxHealth", "buildingEntryX", "buildingEntryY")
        ):
            ask("a building's health is at most its full health", 0 <= health <= most)
            tiles = land.sites.get(nr) if land else None
            if tiles:
                ask("a building stands on its own corner", (x, y) in tiles)
                if (entry_x, entry_y) != (0, 0):
                    near = min(max(abs(entry_x - a), abs(entry_y - b)) for a, b in tiles)
                    ask("an entrance lies beside its building", near <= 1)
        return asked


def held_up(delay, moves):
    """So many ticks longer somebody needs for his next moves who has to let others go first. source: processUnitMove - the delay gets 2
    less at every move (UMVT_MOVE_DELAY_DECAY)"""
    counts = min(moves, (delay + 1) // 2)
    return counts * delay - counts * (counts - 1)


class Known:
    """What a player on this place may know of the scene (docs/FAIRNESS.md). Of herself and her allies everything; of the
    others what the screen shows: who stands where, of which kind, how healthy, what his body does. Never where a soldier
    is going, whom he is after or who belongs to which band; of a worker also where he works and walks to (F13). An enemy
    assassin only while somebody of hers is near enough to see him or he fights (F14). Hidden pits and pitch not at all (F12)."""

    SEEN = (
        "number",
        "uid",
        "owner",
        "kind",
        "group",
        "tile",
        "height",
        "area",
        "stands_on",
        "health",
        "most_health",
    )
    # F9: seen by how he moves
    SEEN += ("body", "state", "state_name", "does", "faces", "ticks_a_tile", "runs", "takes")
    OF_WORKERS = ("work", "goal", "way", "way_ticks", "way_fits", "ticks_left", "workplace", "load")
    BUILDING = (
        "number",
        "uid",
        "owner",
        "kind",
        "tile",
        "side",
        "wide",
        "deep",
        "tiles",
        "faces",
        "entry",
        "entry_side",
    )
    BUILDING += ("area", "health", "most_health", "gate", "engine", "on_top")
    STOCKPILE = 10  # source: BuildingType.hpp BT_STOCKPILE - lies open on the map (F4)

    def __init__(self, scene, place, friends=()):
        self.scene, self.place = scene, place
        self.hers = {place, *friends}
        rows = scene.units.rows(("owner", "unitType", "x", "y", "state"))
        eyes = [
            (x, y)
            for _, owner, kind, x, y, _ in rows
            if owner in self.hers and GROUP.get(kind) in ("fighter", "lord")
        ]
        self.unseen = {
            nr
            for nr, owner, kind, x, y, state in rows
            if kind == ASSASSIN
            and owner not in self.hers
            and state not in FIGHTS
            and not any((x - a) ** 2 + (y - b) ** 2 <= ASSASSIN_SEEN**2 for a, b in eyes)
        }
        self.unit_numbers = tuple(row[0] for row in rows if row[0] not in self.unseen)
        kinds = scene.buildings.rows(("owner", "buildingType"))
        self.pits = {nr for nr, owner, kind in kinds if kind in PITS and owner not in self.hers}
        self.building_numbers = tuple(row[0] for row in kinds if row[0] not in self.pits)

    def unit(self, nr):
        his = None if nr in self.unseen else self.scene.unit(nr)
        if his is None or his["owner"] in self.hers:
            return his
        names = self.SEEN + (self.OF_WORKERS if his["group"] == "worker" else ())
        his = {name: his[name] for name in names if name in his}
        if his["stands_on"] in self.pits:
            his["stands_on"] = None
        return his

    def building(self, nr):
        its = None if nr in self.pits else self.scene.building(nr)
        if its is None or its["owner"] in self.hers:
            return its
        names = self.BUILDING + (("ware", "stock", "room") if its["kind"] == self.STOCKPILE else ())
        # that it burns is to be seen, since when is not
        its = {**{name: its[name] for name in names}, "burns": bool(its["burns_for"])}
        its["on_top"] = [nr for nr in its["on_top"] if nr not in self.unseen]
        return its


def _open(path, file=None):
    """The file, opened; the one that is open already, as long as it is still the one that lies there. Opening it anew after every tick
    costs more than ten times as much as reading it, because Windows' virus scanner looks through it each time (9.6 against 0.6 ms,
    measured on 31.12.2026)."""
    try:
        if file is not None and not file.closed:
            if os.path.samestat(os.stat(path), os.fstat(file.fileno())):
                return file
            file.close()
        # without a buffer of Python's own: that would give the beginning of the last tick once more
        return open(path, "rb", buffering=0)  # noqa: SIM115 - it stays open from scene to scene
    except OSError:
        return None


def _whole(file, magic):
    """What stands in a file of the eye, or None while the eye writes it: then its number is 0, or another one after
    reading than before."""
    if file is None:
        return None
    try:
        file.seek(0)
        raw = file.read()
        file.seek(0)
        again = file.read(HEAD.size)
    except OSError:
        return None
    if len(raw) < HEAD.size or raw[:4] != magic or again != raw[: HEAD.size]:
        return None
    return raw if HEAD.unpack_from(raw)[1] else None


_TASKS = {}  # path of a file of orders -> (its time and size, what stands in it)
_LEGACY_SLOT_BINDINGS = {}  # (path, seed) -> {nr: (order_tuple, bound_uid)} across file rewrites


def _parse_optional_int(value):
    if value is None or isinstance(value, bool):
        return None
    return int(value)


def read_tasks(folder):
    """{place: {unit: (reason, verb, where or whom)}} from the files the starters of the SamurAIs leave beside the eye (ai/run.py)."""
    found = {}
    # asking for a file that is not there costs about a millisecond on Windows, so the folder is asked once which ones there are
    with os.scandir(folder) as names:
        there = {one.name: one for one in names if one.name.startswith("tasks")}
    for place in range(1, 9):
        entry = there.get("tasks%d.json" % place)
        if entry is None:
            continue
        # a new version is another file that takes the place of the old one, so its time tells it apart
        state = entry.stat()
        sign = state.st_mtime_ns, state.st_size
        if _TASKS.get(entry.path, (None,))[0] != sign:
            try:
                with open(entry.path, encoding="utf-8") as file:
                    data = json.load(file)
            except (OSError, ValueError):
                continue
            try:
                file_epoch = _parse_optional_int(data.get("epoch"))
                units = {}
                unit_meta = {}
                for nr_k, raw_why in data["units"].items():
                    nr_i = int(nr_k)
                    if isinstance(raw_why, dict):
                        raw_order = raw_why.get("order")
                        if (
                            not isinstance(raw_order, (list, tuple))
                            or len(raw_order) != 3
                            or not isinstance(raw_order[0], str)
                        ):
                            raise ValueError("bad structured unit order")
                        u_uid = _parse_optional_int(raw_why.get("uid"))
                        u_epoch = _parse_optional_int(raw_why.get("epoch"))
                        if u_epoch is None:
                            u_epoch = file_epoch
                        units[nr_i] = tuple(raw_order)
                        unit_meta[nr_i] = (u_uid if u_uid is not None else 0, u_epoch)
                    elif (
                        isinstance(raw_why, (list, tuple))
                        and len(raw_why) == 3
                        and isinstance(raw_why[0], str)
                    ):
                        units[nr_i] = tuple(raw_why)
                        unit_meta[nr_i] = (None, file_epoch)
                    else:
                        raise ValueError("bad unit order")
                raw_mind = data.get("mind")
                mind = dict(raw_mind) if isinstance(raw_mind, dict) else None
                raw_hand = data.get("hand")
                hand = {}
                hand_meta = {}
                if isinstance(raw_hand, dict):
                    for nr_k, info in raw_hand.items():
                        if isinstance(info, dict):
                            try:
                                nr_i = int(nr_k)
                                h_uid = _parse_optional_int(info.get("uid"))
                                h_epoch = _parse_optional_int(info.get("epoch"))
                                if h_epoch is None:
                                    h_epoch = file_epoch
                                hand[nr_i] = dict(info)
                                hand_meta[nr_i] = (h_uid, h_epoch)
                            except (TypeError, ValueError):
                                continue
                _TASKS[entry.path] = (
                    sign,
                    dict(
                        data,
                        path=entry.path,
                        units=units,
                        unit_meta=unit_meta,
                        seed=data["seed"],
                        tick=int(data["tick"]),
                        epoch=file_epoch,
                        mind=mind,
                        hand=hand,
                        hand_meta=hand_meta,
                        men={},
                    ),
                )
            except (
                TypeError,
                ValueError,
                KeyError,
                AttributeError,
            ):  # somebody else's file, or an older starter's
                continue
        found[place] = _TASKS[entry.path][1]
    return found


def read(folder, before=None):
    """The newest whole scene in the bridge's folder, or None while there is none. `before`: the scene read last; its map
    is taken over when no tile has changed since."""
    file = _open(os.path.join(folder, "eye.all"), before and before.file)
    raw = _whole(file, b"EYE1")
    if raw is None:
        return None
    try:
        scene = Scene(raw)
    except ValueError:
        return None
    scene.file = file
    if scene.view != MATCH:
        return scene
    of = scene.born, scene.land_number  # the numbers begin anew with every start of the game
    if before is not None and before.land and (before.land.born, before.land.number) == of:
        scene.land = before.land
    else:
        file = _open(os.path.join(folder, "eye.land"))
        raw = _whole(file, b"LND1")
        if file is not None:
            file.close()
        if raw is None:
            return None
        scene.land = Land(raw)
        if (scene.land.born, scene.land.number) != of:  # the map belongs to a later tick already
            return None
    # orders of another match, or of a tick that has not come yet (a loaded game), are none of this scene
    valid = {
        place: told
        for place, told in read_tasks(folder).items()
        if told["seed"] == scene.seed and told["tick"] <= scene.tick
    }
    scene.task_epoch = {
        place: told["epoch"] for place, told in valid.items() if told.get("epoch") is not None
    }
    scene.tasks = {}
    scene.task_meta = {}
    for place, told in valid.items():
        matched_orders, matched_meta = orders_of_with_meta(scene, told)
        scene.tasks[place] = matched_orders
        if matched_meta:
            scene.task_meta[place] = matched_meta
    scene.mind = {place: told["mind"] for place, told in valid.items() if told.get("mind")}
    scene.hand = {}
    scene.hand_meta = {}
    for place, told in valid.items():
        outcomes, hmeta = hand_of_with_meta(scene, told)
        if outcomes:
            scene.hand[place] = outcomes
            scene.hand_meta[place] = hmeta
    return scene


def _order_key(why):
    """Hashable representation of an order tuple for legacy slot-binding continuity."""
    reason, verb, aim = why
    return (reason, verb, tuple(aim) if isinstance(aim, list) else aim)


def orders_of_with_meta(scene, told):
    """Match tasks to live units strictly by explicit `(uid, epoch)` when present, never letting a recycled slot inherit an old order."""
    unit_meta = told.get("unit_meta") or {}
    file_epoch = told.get("epoch")
    men = told.setdefault("men", {})
    legacy_key = (told.get("path"), told.get("seed"))
    legacy_bound = (
        _LEGACY_SLOT_BINDINGS.setdefault(legacy_key, {}) if legacy_key[0] is not None else {}
    )
    get = scene.units.get
    matched = {}
    matched_meta = {}
    for nr, why in told["units"].items():
        if not 1 <= nr <= scene.units.many or get(nr, "logicalState") in GONE_UNIT:
            continue
        live_uid = get(nr, "uid")
        meta = unit_meta.get(nr)
        exp_uid = meta[0] if meta is not None else None
        exp_epoch = meta[1] if meta is not None else file_epoch
        if exp_uid is not None:
            # Modern explicit UID-bound entry: NEVER infer identity from whichever unit occupies the slot!
            if exp_uid <= 0 or live_uid != exp_uid:
                continue
            if file_epoch is not None and (exp_epoch is None or exp_epoch != file_epoch):
                continue
            matched[nr] = why
            matched_meta[nr] = (exp_uid, exp_epoch)
        else:
            # Legacy 3-tuple file (no per-unit UID): preserve previous binding for unchanged order across rewrites.
            okey = _order_key(why)
            if nr not in men:
                prev = legacy_bound.get(nr)
                if prev is not None and prev[0] == okey:
                    men[nr] = prev[1]
                else:
                    men[nr] = live_uid
                    legacy_bound[nr] = (okey, live_uid)
            if men[nr] == live_uid:
                matched[nr] = why
                matched_meta[nr] = (live_uid, exp_epoch)
    return matched, matched_meta


def orders_of(scene, told):
    """The orders for the men they were given to: when one of them falls, the next one with his number has none of them."""
    return orders_of_with_meta(scene, told)[0]


def hand_of_with_meta(scene, told):
    """The Hand outcomes for the men they were given to: strictly requires explicit matching `(uid, epoch)` — NEVER infers from slot."""
    raw_hand = told.get("hand") or {}
    if not raw_hand:
        return {}, {}
    hand_meta = told.get("hand_meta") or {}
    file_epoch = told.get("epoch")
    get = scene.units.get
    matched = {}
    matched_meta = {}
    for nr, info in raw_hand.items():
        if not 1 <= nr <= scene.units.many or get(nr, "logicalState") in GONE_UNIT:
            continue
        meta = hand_meta.get(nr)
        exp_uid = meta[0] if meta is not None else _parse_optional_int(info.get("uid"))
        exp_epoch = meta[1] if meta is not None else _parse_optional_int(info.get("epoch"))
        if exp_uid is None or exp_uid <= 0:
            continue
        if get(nr, "uid") != exp_uid:
            continue
        if file_epoch is not None and (exp_epoch is None or exp_epoch != file_epoch):
            continue
        matched[nr] = info
        matched_meta[nr] = (exp_uid, exp_epoch)
    return matched, matched_meta


def hand_of(scene, told):
    """The Hand outcomes for the men they were given to: strictly UID- and epoch-isolated."""
    return hand_of_with_meta(scene, told)[0]
