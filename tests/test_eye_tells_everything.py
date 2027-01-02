"""The eye tells everything about everybody: eye.lua hands out the game's own records and the layers of the map, and
ai/eye/scene.py says in the fixed words of ai/catalog/status.json what each unit and each building is doing.

Logic only: the game's memory is a stand-in, filled here at the places the game's code names. That the running game has the same
things at the same places tells Scene.check in a match, and here the list of places that were measured in the game before."""

import json
import struct
from pathlib import Path

import game_memory
import pytest

from ai.brain import army
from ai.eye import causes as reasons
from ai.eye import scene as scenes

lupa = pytest.importorskip("lupa")

EYE = Path(__file__).resolve().parent.parent / "ai" / "eye" / "eye.lua"
PAGE = 1 << 16
# source: ai/eye/eye.lua, the names of the same places
TICK, VIEW, SEED, UNIT_COUNT, BUILDING_COUNT = 0x0117CADC, 0x01FE7D1C, None, 0x01387F38, 0x00F98528
UNITS, BUILDINGS, ROWS, TILE_MAP, KINDS = 0x0138854C, 0x00F98534, 0x023372F8, 0x01A93208, 0x00B4DF4C
LOGIC, SITE, HEIGHT, AREA = 0x165160, 0x2029B0, 0x29FA30, 0x363ED0
TREES, TREE_COUNT, TREE_SIZE, GROWING = 0x00F2CC54, 0x00F2CC48, 0x9C, 0x00B47EB8
MATCH, MENU = 14, 41  # source: ai/eye/eye.lua MATCH; tests/test_eye_writes_on_screen_change.py
HERS, MATE, HIS = 2, 3, 5  # made up for this test: any three of the game's eight places
PEASANT, WOODCUTTER, ARCHER, ASSASSIN, LORD, CHILD = 1, 3, 22, 73, 55, 64  # source: UnitType.hpp
UID_OF_TARGET = (
    "targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID"
)
HUT, KEEP, PIT = 3, 41, 67  # source: BuildingType.hpp
OLIVE, SHRUB, APPLE = 1, 7, 15  # source: TreeType.hpp
IRON, STONE = 0x80000, 0x20000  # source: Logic1.hpp L_IRON, L_BOULDERS


class Game:
    """The game's memory in pages, and the eye that looks at it."""

    def __init__(self, folder):
        self.pages, self.folder = {}, folder / "ucp" / "villagestudio"
        self.folder.mkdir(parents=True)
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True, encoding=None)
        core = self.lua.eval(b"{}")
        game_memory.attach_aob(
            core,
            lambda at: struct.unpack("<i", self.read(at, 4))[0],
            bytes_keys=True,
        )
        core[b"readString"] = self.read
        core[b"writeInteger"] = lambda at, value: self.put(at, "<i", value)
        self.lua.globals()[b"core"] = core
        self.eye = self.lua.execute(EYE.read_text(encoding="utf-8").encode("utf-8"))
        self.put(VIEW, "<i", MATCH)
        place = 0
        for y in range(
            400
        ):  # the diamond of the map: two tiles in the first row, two more in each row after it
            first, many = (199 - y, 2 * y + 2) if y < 200 else (y - 200, 2 * (400 - y))
            self.put(ROWS + 12 * y, "<iii", first, place, place - first)
            place += many
        assert place == 80400
        self.put(KINDS + 0x119CC, "<8i", 4, 4, 3, 3, 3, 4, 4, 4)  # as in the exe
        self.tick = 100

    def put(self, at, form, *values):
        for n, byte in enumerate(struct.pack(form, *values), at):
            self.pages.setdefault(n // PAGE, bytearray(PAGE))[n % PAGE] = byte

    def read(self, at, length):
        piece = bytearray()
        while length:
            page, start = divmod(at, PAGE)
            many = min(length, PAGE - start)
            held = self.pages.get(page)
            piece += held[start : start + many] if held else bytes(many)
            at, length = at + many, length - many
        return bytes(piece)

    def tile(self, x, y):
        return struct.unpack("<i", self.read(ROWS + 12 * y + 8, 4))[0] + x

    def unit(self, nr, kind, owner, tile, health=(100, 100), state=1, **more):
        at, (x, y) = UNITS + nr * 0x490, tile
        self.put(UNIT_COUNT, "<i", max(nr, struct.unpack("<i", self.read(UNIT_COUNT, 4))[0]))
        self.put(at + 0x8C, "<HH", 2, kind)
        self.put(at + 0x96, "<Hi", owner, 1000 + nr)
        self.put(at + 0xC4, "<hh", x, y)
        self.put(at + 0xD4, "<i", self.tile(x, y))
        self.put(at + 0x2C0, "<h", state)
        self.put(at + 0x3C8, "<ii", *health)
        self.put(KINDS + 0xA14 + 4 * kind, "<i", health[1])
        for offset, value in more.items():  # u338=5: a number of two bytes at +0x338
            self.put(at + int(offset[1:], 16), "<h", value)

    def walk(self, nr, start, steps, done=0, slow=1, run=0):
        """He is on his way from `start`, `steps` as directions, and has begun `done` of them."""
        at, (x, y) = UNITS + nr * 0x490, start
        for step in steps:
            x, y = x + scenes.STEPS[step][0], y + scenes.STEPS[step][1]
        half = [*steps, 0][: len(steps) + len(steps) % 2]
        plan = [low | high << 4 for low, high in zip(half[::2], half[1::2], strict=True)]
        self.put(at + 0xFE, "<%dB" % len(plan), *plan)
        self.put(at + 0xFA, "<hh", done, len(steps))
        self.put(at + self.field("ladderExitXPosition"), "<hh", *start)
        self.put(at + 0xC8, "<hh", x, y)
        self.put(at + 0xEC, "<hh", x, y)
        self.put(at + 0xF6, "<h", 2)
        self.put(at + 0x34A, "<h", slow)
        self.put(at + 0x2BE, "<h", run)

    @staticmethod
    def field(name):
        return scenes.MEMORY["unit"][name][0]

    def building(self, nr, kind, owner, corner, side=3, entry=None, workers=(), places=0, **more):
        at, (x, y) = BUILDINGS + nr * 0x32C, corner
        many = struct.unpack("<i", self.read(BUILDING_COUNT, 4))[0]
        self.put(BUILDING_COUNT, "<i", max(nr, many))
        self.put(at + 0xD0, "<hh", 2, kind)
        self.put(at + 0xD6, "<hi", owner, 5000 + nr)
        self.put(at + 0xEE, "<hh", x, y)
        self.put(at + 0xF8, "<i", side)
        self.put(at + 0xFE, "<hh", *(entry or (0, 0)))
        self.put(at + 0x10C, "<hh", 300, 400)
        self.put(at + 0x198, "<hhh", places, len(workers), places - len(workers))
        self.put(at + 0x19E, "<4h", *[*workers, 0, 0, 0, 0][:4])
        self.put(at + 0x2BC, "<h", 1)
        for offset, value in more.items():
            self.put(at + int(offset[1:], 16), "<h", value)
        for dx in range(side):
            for dy in range(side):
                self.put(TILE_MAP + SITE + 2 * self.tile(x + dx, y + dy), "<H", nr)

    def tree(self, nr, kind, tile, stage=3, logs=9, health=(50, 50), **more):
        at, (x, y) = TREES + nr * TREE_SIZE, tile
        self.put(TREE_COUNT, "<i", max(nr + 1, struct.unpack("<i", self.read(TREE_COUNT, 4))[0]))
        is_so = dict(state=2, treeType=kind, uid=9000 + nr, xPosition=x, yPosition=y, stage=stage)
        is_so |= dict(tile=self.tile(x, y), woodChunksLeft=logs, health=health[0])
        for name, value in {**is_so, "maxHealth": health[1], **more}.items():
            offset, form, _ = scenes.MEMORY["tree"][name]
            self.put(at + offset, "<" + form, value)

    def ground(self, bit, *tiles):
        for x, y in tiles:
            self.put(TILE_MAP + LOGIC + 4 * self.tile(x, y), "<I", bit)

    def look(self, before=None):
        """One tick of the game, and what is read of it."""
        self.put(TICK, "<i", self.tick)
        self.tick += 1
        self.eye[b"tick"]()
        return scenes.read(str(self.folder), before)

    def told(self):
        return json.loads((self.folder / "eye.json").read_text(encoding="utf-8"))["whole"]


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return Game(tmp_path)


def test_a_worker_on_his_way_is_told_with_everything(game):
    game.building(7, HUT, HERS, (110, 200), entry=(111, 203), workers=[4], places=1)
    # two steps east, one south-east, two south; the second has begun, and he still counts as being on the tile before it
    game.unit(4, WOODCUTTER, HERS, (101, 200), health=(60, 100), state=1, u338=7, u2B4=2, u388=3)
    game.walk(4, (100, 200), [2, 2, 3, 4, 4], done=2, slow=1)
    game.put(TILE_MAP + HEIGHT + game.tile(101, 200), "<B", 9)
    game.put(TILE_MAP + AREA + 2 * game.tile(101, 200), "<H", 77)
    his = game.look().unit(4)
    assert his["tile"] == (101, 200) and his["height"] == 9 and his["area"] == 77
    assert (his["health"], his["most_health"]) == (60, 100)
    assert (his["body"], his["group"], his["workplace"], his["load"]) == ("walks", "worker", 7, 3)
    assert his["way"] == [(102, 200), (103, 201), (103, 202), (103, 203)]
    assert his["goal"] == (103, 203) and his["way_fits"]
    assert his["ticks_a_tile"] == 16  # source: processUnitMove, a move every 2 ticks, 8 a tile
    # three whole tiles, and on the last one he counts as being there after 3 of 8 parts
    assert his["ticks_left"] == 3 * 16 + 6 and his["way_ticks"][-1] == game.tick - 1 + 54
    assert his["came_from"] == (100, 200)
    assert his["work"] == scenes.state_of(WOODCUTTER, 1)[1]["work"] and his["does"]


def test_a_walker_without_a_valid_speed_has_no_forecast(game):
    game.unit(4, WOODCUTTER, HERS, (100, 200))
    game.walk(4, (100, 200), [2, 2, 3], run=-1)

    seen = game.look()
    assert seen.way(4)
    assert seen.course(4) == []
    assert seen.unit(4)["ticks_a_tile"] is None


def test_who_strolls_about_goes_where_his_way_ends_and_not_to_an_old_goal(game):
    game.unit(4, CHILD, HERS, (100, 200))
    game.walk(4, (100, 200), [2, 2, 3])
    for old in (0xC8, 0xEC):  # both goals in his record are those of an earlier way
        game.put(UNITS + 4 * 0x490 + old, "<hh", 150, 250)
    seen = game.look()
    assert seen.unit(4)["goal"] == seen.unit(4)["way"][-1] == (103, 201)
    assert reasons.Causes(seen).aim(4) == (103, 201)
    game.unit(5, WOODCUTTER, HERS, (100, 200))
    game.walk(5, (100, 200), [2, 2, 3])
    game.put(UNITS + 5 * 0x490 + 0xEC, "<hh", 150, 250)
    assert game.look().unit(5)["goal"] == (150, 250)


def test_a_way_that_is_planned_as_far_as_a_gate_is_no_wrong_way(game):
    game.unit(4, WOODCUTTER, HERS, (10, 200))
    game.walk(4, (10, 200), [2] * 9)
    game.put(UNITS + 4 * 0x490 + 0xC8, "<hh", 20, 201)
    assert not game.look().unit(4)["way_fits"]
    game.put(UNITS + 4 * 0x490 + game.field("climbDataID"), "<h", 200)
    assert game.look().unit(4)["way_fits"]


def test_every_field_of_a_record_can_be_asked_for_by_name(game):
    game.unit(3, ARCHER, HERS, (100, 200), state=2)
    record = game.look().units.all(3)
    assert len(record) == len(scenes.MEMORY["unit"]) > 200
    assert (record["unitType"], record["owner"], record["uid"]) == (ARCHER, HERS, 1003)


def test_a_building_is_told_with_its_ground_its_entrance_and_how_it_fares(game):
    game.building(7, HUT, HERS, (110, 200), side=3, entry=(111, 203), workers=[4], places=1)
    game.building(8, HUT, HERS, (120, 200), side=3, entry=(123, 201), places=1)
    game.building(9, HUT, HERS, (130, 200), side=3, entry=(131, 199), places=1, b2BC=0)
    game.building(10, KEEP, HERS, (140, 200), side=7, b2BE=12)
    game.unit(4, ARCHER, HERS, (141, 201))
    seen = game.look()
    its = seen.building(7)
    assert (its["wide"], its["deep"], len(its["tiles"])) == (3, 3, 9)
    assert (its["entry"], its["entry_side"]) == ((111, 203), 4)  # the south side
    assert (its["health"], its["most_health"], its["workers"]) == (300, 400, [4])
    assert [seen.building(nr)["fares"] for nr in (7, 8, 9, 10)] == [
        "runs",
        "unstaffed",
        "cut_off",
        "burns",
    ]
    assert [seen.building(nr)["entry_side"] for nr in (8, 9)] == [2, 0]
    assert seen.building(10)["on_top"] == [4] and seen.unit(4)["stands_on"] == 10
    assert seen.building(11) is None and seen.building(0) is None


def test_the_same_state_is_a_stand_or_a_walk_by_how_he_moves(game):
    game.unit(1, ASSASSIN, HERS, (100, 200), state=105)
    game.unit(2, ASSASSIN, HERS, (100, 201), state=105)
    game.walk(2, (100, 201), [2, 2])
    seen = game.look()
    assert [seen.unit(nr)["body"] for nr in (1, 2)] == ["stands", "walks"]


def test_a_fighter_shows_the_task_his_brain_gave_him_and_no_other_match_does(game):
    for nr in (1, 2, 3):
        game.unit(nr, ASSASSIN, HERS, (100, 200 + nr))
    game.walk(2, (100, 202), [2, 2])
    game.unit(4, ASSASSIN, HIS, (90, 200))
    game.unit(5, CHILD, HERS, (91, 200))
    seed = game.look().seed
    path = game.folder / "tasks2.json"
    path.write_text(
        json.dumps(
            {
                "seed": seed,
                "tick": 100,
                "units": {
                    "1": ["gather_for_strike", "move", [100, 201]],
                    "2": ["raid_gathers", "move", [102, 202]],
                },
            }
        )
    )
    seen = game.look()
    assert [seen.unit(nr)["task"] for nr in (1, 2, 3, 4)] == ["gathers", "marches", "free", None]
    # nobody sends a child anywhere, so it is not one of hers without an order
    assert seen.unit(5)["task"] is None and reasons.NO_ORDER not in str(
        reasons.Causes(seen).unit(5)["why"]
    )
    path.write_text(
        json.dumps(
            {
                "seed": seed + 1,
                "tick": 100,
                "units": {"1": ["gather_for_strike", "move", [100, 201]]},
            }
        )
    )
    assert game.look().unit(1)["task"] is None


def test_the_map_is_written_only_when_it_has_changed_and_taken_over_otherwise(game):
    game.unit(1, ARCHER, HERS, (100, 200))
    first = game.look()
    second = game.look(first)
    assert second.land is first.land and second.land_number == first.land_number == 1
    game.put(TILE_MAP + LOGIC + 4 * game.tile(100, 200), "<I", 0x100)
    third = game.look(second)
    assert third.land_number == 2 and third.land.on("logic", 100, 200) == 0x100
    assert third.land.at(0, 0) is None and third.land.on("logic", 0, 0) == 0


def test_the_file_stays_open_and_is_opened_anew_when_another_one_lies_there(game, monkeypatch):
    """Opening it after every tick is what costs the time; a file that has been put in its place must be seen all the same."""
    game.unit(1, ARCHER, HERS, (100, 200))
    first = game.look()
    place = first.number % scenes.RING
    its = first.ring.files[place]
    for _ in range(scenes.RING):  # once round: the same file again
        game.unit(1, ARCHER, HERS, (101, 200))
        second = game.look(first)
    assert second.number == first.number + scenes.RING
    assert second.ring.files[place] is its and second.unit(1)["tile"] == (101, 200)
    monkeypatch.setattr(scenes.os.path, "samestat", lambda *_: False)
    third = game.look(second)
    assert third.ring.files[place] is not its and its.closed
    assert third.number == second.number + 1


def test_outside_a_match_nobody_is_there(game):
    game.unit(1, ARCHER, HERS, (100, 200))
    game.put(VIEW, "<i", MENU)
    seen = game.look()
    assert (
        seen.view == MENU
        and seen.units.many == 0
        and seen.unit(1) is None
        and seen.list_units() == []
    )


@pytest.mark.parametrize("hurt", ["being written", "written meanwhile", "half"])
def test_what_is_not_whole_is_not_taken(game, hurt, monkeypatch):
    game.unit(1, ARCHER, HERS, (100, 200))
    assert game.look() is not None
    path = game.folder / "eye.all1"  # the first view of the game
    raw = path.read_bytes()
    if hurt == "being written":
        path.write_bytes(raw[:4] + struct.pack("<I", 0) + raw[8:])
    elif hurt == "half":
        path.write_bytes(raw[:200])
    else:
        real, reads = open, []

        def slow(name, *args, **more):
            """A file whose first bytes are others when they are read again: looked up first, then read whole, then once more."""
            file = real(name, *args, **more)
            if not str(name).endswith("eye.all1"):
                return file

            class Slow:
                __enter__, __exit__ = lambda self: self, lambda self, *_: file.close()
                seek = staticmethod(file.seek)
                fileno, closed = staticmethod(file.fileno), False

                @staticmethod
                def read(*size):
                    reads.append(size)
                    piece = file.read(*size)
                    return piece if len(reads) <= 2 else piece[:4] + b"\x63\0\0\0" + piece[8:]

            return Slow()

        monkeypatch.setattr("builtins.open", slow)
    assert scenes.read(str(game.folder)) is None


def test_the_number_is_zero_as_long_as_the_eye_writes(game):
    """What stands in the file at each moment the eye pushes it out: closed, still closed, open."""
    game.unit(1, ARCHER, HERS, (100, 200))
    game.look()
    path, seen = game.folder / "eye.all1", []
    game.lua.globals()[b"look"] = lambda: seen.append(
        struct.unpack_from("<I", path.read_bytes(), 4)[0]
    )
    game.lua.execute(b"""
      local real = io.open
      io.open = function(path, mode)
        local file = real(path, mode)
        if not file or not path:find("eye.all1", 1, true) then return file end
        local own = {}
        function own:setvbuf(...) return file:setvbuf(...) end
        function own:seek(...) return file:seek(...) end
        function own:write(...) return file:write(...) and self end
        function own:close() return file:close() end
        function own:flush() local done = file:flush(); look(); return done end
        return own
      end""")
    game.eye = game.lua.execute(EYE.read_text(encoding="utf-8").encode("utf-8"))
    assert game.look() is not None
    assert seen == [0, 0, 1]


def test_an_error_in_it_costs_nobody_the_view_and_is_told(game):
    game.unit(1, ARCHER, HERS, (100, 200))
    game.look()
    assert game.told()["failed"] == 0
    read = game.lua.globals()[b"core"][b"readString"]

    def broken(at, length):
        if length > 300000:
            raise ValueError
        return read(at, length)

    # the eye took the function over by name of the table, so the table is what has to change
    game.lua.globals()[b"core"][b"readString"] = broken
    assert game.look() is not None  # the last whole one still lies there
    game.look()
    assert game.told()["failed"] >= 1
    game.lua.globals()[b"core"][b"readString"] = read
    assert game.look().unit(1)["kind"] == ARCHER


def test_a_player_knows_of_the_others_only_what_the_screen_shows(game):
    game.unit(1, LORD, HERS, (100, 200))
    game.unit(2, ASSASSIN, HIS, (110, 200))
    game.unit(3, ASSASSIN, HIS, (140, 200))
    game.unit(4, WOODCUTTER, HIS, (150, 200), u338=7)
    game.unit(5, ASSASSIN, MATE, (170, 200))
    game.walk(2, (110, 200), [6, 6])
    game.walk(4, (150, 200), [2])
    game.building(7, HUT, HIS, (152, 200), workers=[4], places=1)
    game.building(8, PIT, HIS, (160, 200), side=2)
    game.unit(6, ARCHER, HIS, (160, 200))  # he stands on his own hidden pit
    seen = game.look()
    hers = seen.known_to(HERS, friends=(MATE,))
    assert 3 in hers.unseen and hers.unit(3) is None and 3 not in hers.unit_numbers
    assert hers.building(8) is None and 8 not in hers.building_numbers
    assert seen.unit(6)["stands_on"] == 8 and hers.unit(6)["stands_on"] is None
    assert hers.building(7)["burns"] is False and "burns_for" not in hers.building(7)
    near = hers.unit(2)
    assert near["body"] == "walks" and near["tile"] == (110, 200)
    assert (
        not {"goal", "way", "band", "strikes_at", "told_unit", "aims_at", "task", "order", "load"}
        & near.keys()
    )
    assert hers.unit(4)["way"] == [(151, 200)] and hers.unit(4)["workplace"] == 7
    assert not {"workers", "stock", "open_places", "fares", "reached"} & hers.building(7).keys()
    assert hers.unit(5) == seen.unit(5) and hers.unit(1) == seen.unit(1)
    his = seen.known_to(HIS)
    assert his.unit(3)["tile"] == (140, 200) and his.building(8)["kind"] == PIT


def test_a_field_at_a_wrong_place_shows_up_in_the_check(game, monkeypatch):
    game.building(7, HUT, HERS, (110, 200), entry=(111, 203), workers=[4], places=1)
    game.unit(4, WOODCUTTER, HERS, (100, 200), u338=7)
    game.walk(4, (100, 200), [2, 3, 4])
    asked = game.look().check()
    assert len(asked) == 9 and all(good == many > 0 for good, many in asked.values()), asked
    wrong = {
        **scenes.MEMORY["unit"],
        "y": [0xC2, "h", 1],
    }
    monkeypatch.setitem(scenes.MEMORY, "unit", wrong)
    game.unit(4, WOODCUTTER, HERS, (100, 200), health=(60, 100), u338=7)
    asked = scenes.read(str(game.folder)).check()
    assert asked["a unit's tile lies at its x and y"][0] == 0


def test_the_catalog_has_the_places_that_were_measured_in_the_game():
    """The places the bridge and the eye have read in running matches before (logik.lua lagebild and gebaeude, eye.lua units)."""
    unit = {name: at for name, (at, *_) in scenes.MEMORY["unit"].items()}
    measured = {
        **{
            "logicalState": 0x8C,
            "unitType": 0x8E,
            "owner": 0x96,
            "uid": 0x98,
            "x": 0xC4,
            "y": 0xC6,
            "tile": 0xD4,
        },
        **{
            "destinationXPosition": 0xC8,
            "requestedDestinationX": 0xEC,
            "movementStatus": 0xF6,
            "stepProgress": 0xF8,
        },
        **{
            "dying": 672,
            "facingDirection": 0x2B4,
            "state": 704,
            "tribeID": 728,
            "tribeUID": 740,
            "health": 968,
        },
        **{
            "isHidden": 0x358,
            "targetingType": 924,
            UID_OF_TARGET: 928,
            "targetID_OR_targetBuildingID": 822,
        },
        **{
            "attackedUnitID": 830,
            "attackedBy": 942,
            "resourceToDeposit": 904,
            "workplaceBuildingID_1": 824,
        },
    }
    assert {name: unit.get(name) for name in measured} == measured
    building = {name: at for name, (at, *_) in scenes.MEMORY["building"].items()}
    # the bridge counts from 20 bytes earlier on (logik.lua, GEBAEUDE)
    measured = {
        **{
            "uid": 0xEC - 20,
            "currentNumberOfResource": 0x198 - 20,
            "currentLimitOfResource": 0x19C - 20,
        },
        **{"currentStoredResourceType": 0x1A0 - 20, "fireDuration": 0x2D2 - 20},
    }
    assert {name: building.get(name) for name in measured} == measured


def test_every_word_that_is_used_stands_in_the_list_of_words():
    words, states = scenes.WORDS, scenes.STATES
    used = {name for kind in states["kinds"].values() for name in kind.values()}
    assert used == states["names"].keys()
    for said in states["names"].values():
        assert said["de"] and said["body"] in words["body"]
        assert said["work"] is None or said["work"] in words["work"]
        assert said.get("task") is None or said["task"] in words["task"]
    assert words["reasons"].keys() == set(army.REASONS)
    assert {rule["word"] for rule in words["reasons"].values()} <= words["task"].keys()
    assert all(rule["why"] and rule["then"] for rule in words["reasons"].values())
    assert all(rule["why"] and rule["by"] for rule in words["bands"].values())
    # no two words of one list look the same to a person
    for part in ("body", "work", "task", "building", "tree"):
        assert len({word["de"] for word in words[part].values()}) == len(words[part])


# ---- trees, and what lies in the ground


def test_a_tree_is_told_with_its_wood_and_who_goes_to_it(game):
    # the olive tree: logs of its stages, and the steps after which it reaches them. source: 0x00B47EB8 in the exe
    game.put(GROWING + 4 * 7 * OLIVE, "<7i", 1, 2, 4, 9, 9, 0, 0)
    game.put(GROWING + 4 * (280 + 7 * OLIVE), "<7i", 0, 24, 48, 72, 96, 120, 130)
    game.tree(1, OLIVE, (120, 200))
    game.tree(2, OLIVE, (121, 200), stage=1, logs=2, stageTracker=30)
    game.tree(3, OLIVE, (122, 200), health=(20, 50))
    game.tree(4, OLIVE, (123, 200), fellState=2)
    game.tree(5, SHRUB, (124, 200), stage=0, logs=0)
    game.tree(6, APPLE, (125, 200), logs=0, appleFarmID=7)
    game.tree(7, OLIVE, (126, 200), stage=4)
    game.tree(8, OLIVE, (127, 200), burningCountdown=5)
    game.tree(9, OLIVE, (128, 200), state=0)
    game.unit(4, WOODCUTTER, HERS, (100, 200), state=1, u338=7)
    game.put(UNITS + 4 * 0x490 + game.field("workplaceBuildingTilePosition"), "<h", 1)
    game.put(UNITS + 4 * 0x490 + game.field("woodcutterTreeUID"), "<i", 9001)
    seen = game.look()
    fares = {row[0]: row[5] for row in seen.list_trees()}
    said = ("grown", "grows", "chopped", "lies", "scenery", "ripe", "withers", "burns")
    assert fares == dict(enumerate(said, 1))
    full, young = seen.tree(1), seen.tree(2)
    assert (full["tile"], full["logs"], full["cutters"]) == ((120, 200), 9, [4])
    assert (young["logs"], young["most_logs"], young["cutters"]) == (2, 9, [])
    assert young["grown_in"] == (72 - 30) * 8 * 64  # source: updateTreeStage, one step in 512 ticks
    assert seen.tree(9) is None and seen.tree(0) is None and seen.tree(10) is None
    assert reasons.Causes(seen).unit(4)["aim"] == "t1"
    # the number has gone to another tree since: he does not go to that one
    game.put(UNITS + 4 * 0x490 + game.field("woodcutterTreeUID"), "<i", 8888)
    assert game.look().tree(1)["cutters"] == []


def test_what_lies_in_the_ground_is_told_by_field(game):
    # two tiles that touch only at a corner are one field; the third lies by itself
    game.ground(IRON, (120, 200), (121, 200), (121, 201), (122, 202), (140, 200))
    game.ground(STONE, *[(160 + a, 200 + b) for a in range(3) for b in range(3)])
    game.building(3, KEEP, HERS, (100, 200), side=7)
    game.building(4, 5, HERS, (120, 200), side=2)  # an iron mine. source: BuildingType.hpp
    found = game.look().deposits()
    assert [(one["ware"], len(one["tiles"]), one["enough"]) for one in found] == [
        (4, 9, True),
        (6, 4, True),
        (6, 1, False),
    ]
    iron = found[1]
    assert iron["workplaces"] == [4] and iron["free"] == 1  # the mine covers three of the four
    assert iron["far"] == {HERS: 20}


# ---- when he is where


def simulate(slow, run, begun, progress, steps, waited=0):
    """The game's own walk (updateUnits and processUnitMove), part by part: {tile: ticks from now until he is on it}."""
    enters = (4, 4, 3, 3, 3, 4, 4, 4)
    (x, y), left, found, tick, wait = (100, 200), list(steps), {}, 0, waited
    part, at = (progress, left.pop(0)) if begun else (8, None)
    while left or at is not None:
        tick += 1
        wait += 1
        if wait <= slow + run:
            continue
        wait = 0
        for _ in range(run + 1):
            if part >= 8:
                if not left:
                    return found
                part, at = 0, left.pop(0)
            part += 1
            if at is not None and part == enters[at]:
                x, y = x + scenes.STEPS[at][0], y + scenes.STEPS[at][1]
                found[x, y] = tick
        if part >= 8 and not left:
            at = None
    return found


@pytest.mark.parametrize("slow,run", [(1, 0), (4, 0), (2, 1), (0, 3)])
@pytest.mark.parametrize("begun", [False, True])
def test_when_he_is_where_is_what_the_game_makes_of_it(game, slow, run, begun):
    steps = [2, 3, 4, 4, 2, 1]
    game.unit(4, ARCHER, HERS, (100, 200))
    game.walk(4, (100, 200), steps, done=1 if begun else 0, slow=slow, run=run)
    game.put(UNITS + 4 * 0x490 + 0xF8, "<h", 1 if begun else 8)
    seen = game.look()
    course = seen.course(4)
    truth = simulate(slow, run, begun, 1, steps)
    assert [(x, y) for _, x, y in course] == list(truth) == seen.unit(4)["way"]
    # he moves only every slow + run + 1 ticks, so that is how close it can be told
    for (tick, x, y), needs in zip(course, truth.values(), strict=True):
        assert abs(tick - seen.tick - needs) <= slow + run + 1, (x, y)
    assert seen.unit(4)["ticks_left"] == course[-1][0] - seen.tick


def test_who_has_to_let_others_go_first_is_late_only_until_that_has_worn_off(game):
    """source: updateUnits, processUnitMove - a move every slow + run + delay + 1 ticks, and 2 less of the delay after each of them"""
    steps = [2] * 20
    game.unit(4, ARCHER, HERS, (100, 200))
    game.walk(4, (100, 200), steps, done=0, slow=1, run=0)
    game.put(UNITS + 4 * 0x490 + 0xF8, "<h", 8)
    late = scenes.MEMORY["unit"]["moveDelay"]
    before = game.look()
    for delay in (3, 20):
        game.put(UNITS + 4 * 0x490 + late[0], "<" + late[1], delay)
        seen = game.look()
        ticks, left, moves = 0, delay, 0
        while moves < 8 * 19 + 1:
            ticks, left, moves = ticks + 2 + left, left - 2 if left > 1 else 0, moves + 1
        with_none = before.course(4)[-1][0] - before.tick
        lasts = seen.course(4)[-1][0] - seen.tick
        assert lasts - with_none == ticks - 2 * moves == {3: 4, 20: 110}[delay]


# ---- why, where to, what then, and by which function


def test_a_worker_is_told_with_reason_goal_next_step_and_function(game):
    game.building(7, HUT, HERS, (110, 200), entry=(111, 203), workers=[4], places=1)
    game.unit(
        4, WOODCUTTER, HERS, (100, 200), state=scene_state(WOODCUTTER, "GOING_TO_WORKPLACE"), u338=7
    )
    game.walk(4, (110, 202), [3, 4])  # up to the entrance of his hut
    game.put(UNITS + 4 * 0x490 + 0xEC, "<hh", 111, 203)
    his = reasons.Causes(game.look()).unit(4)
    assert his["aim"] == "b7" and his["why"] and his["does"] and his["then"]
    assert his["by"] == [{"who": "game", "name": "UpdateWoodcutter", "at": "0x0054C710"}]


def scene_state(kind, name):
    kind_name = scenes.STATES["of_type"][str(kind)]
    known = scenes.STATES["kinds"][kind_name] | scenes.STATES["kinds"]["all"]
    return next(int(nr) for nr, said in known.items() if said == name)


def test_a_fighter_is_told_with_the_rule_of_the_brain_that_sent_him(game):
    for nr in (1, 2):
        game.unit(nr, ASSASSIN, HERS, (100, 200 + nr))
    game.unit(3, ASSASSIN, HIS, (90, 200), state=scene_state(ASSASSIN, "MOVE_TO_DESTINATION"))
    game.unit(4, ASSASSIN, MATE, (95, 200))
    game.put(UNITS + 4 * 0x490 + game.field("aiUnitBehaviourType"), "<h", 1)
    path = game.folder / "tasks2.json"
    orders = {"1": ["strike_lord", "attack", 3]}
    path.write_text(json.dumps({"seed": game.look().seed, "tick": 100, "units": orders}))
    causes = reasons.Causes(game.look())
    hers, free, his, mates = (causes.unit(nr) for nr in (1, 2, 3, 4))
    assert hers["aim"] == "u3" and hers["why"] == scenes.WORDS["reasons"]["strike_lord"]["why"]
    by = hers["by"][0]
    assert (by["who"], by["file"], by["rule"]) == ("brain", "ai/brain/strike.py", "strike_lord")
    line = (EYE.parent.parent.parent / by["file"]).read_text(encoding="utf-8").splitlines()
    assert "strike_lord" in line[by["line"] - 1]
    assert reasons.NO_ORDER in free["why"]
    assert his["why"] == reasons.UNTOLD  # the game keeps no reason, and that is what is said
    assert mates["why"].endswith(scenes.WORDS["bands"]["1"]["why"])
    assert mates["by"][0]["who"] == "lord"


def test_a_reason_without_a_sentence_stops_nobody_and_is_named(game):
    game.unit(1, ASSASSIN, HERS, (100, 200))
    orders = {"1": ["a_new_rule", "move", [101, 200]]}
    text = json.dumps({"seed": game.look().seed, "tick": 100, "units": orders})
    (game.folder / "tasks2.json").write_text(text)
    seen = game.look()
    assert seen.unit(1)["task"] is None and "a_new_rule" in reasons.Causes(seen).unit(1)["why"]


def test_every_reason_of_the_brain_is_found_in_its_source_and_every_function_is_named():
    assert reasons.rules().keys() == set(army.REASONS)
    moves, states = reasons.MOVES, scenes.STATES
    assert moves["update"].keys() == set(states["of_type"].values())
    for kind, table in moves["next"].items():
        known = set(states["kinds"][kind].values()) | set(states["kinds"]["all"].values())
        assert table.keys() - {"*"} <= known
    addresses = [at for _, at in moves["update"].values()]
    addresses += [at for table in moves["outside"].values() for at in table.values()]
    assert all(0x00401000 <= int(at, 16) < 0x00B00000 for at in addresses)


def test_everybody_has_a_reason_in_every_state_the_game_knows_and_a_function():
    """Only whom a person has sent somewhere goes without: the game does not keep why."""
    states, sent = scenes.STATES, set()
    for number, kind in states["of_type"].items():
        for state in {**states["kinds"]["all"], **states["kinds"][kind]}.values():
            told = reasons.why(int(number), state, None, 0, 1)
            assert told["why"] and told["by"], (kind, state)
            if told["why"] == reasons.UNTOLD:
                sent.add(state)
    assert sent == {"MOVE_TO_DESTINATION"}


def test_what_follows_is_a_state_of_that_kind():
    states = scenes.STATES
    for kind, table in reasons.MOVES["next"].items():
        known = set(states["kinds"][kind].values()) | set(states["kinds"]["all"].values())
        assert {state for after in table.values() for state in after} <= known, kind


def test_a_lord_who_is_shot_at_says_so(game):
    there = scene_state(55, "RETREATING_TO_KEEP")
    game.unit(6, 55, 1, (77, 210), state=there)
    quiet = reasons.Causes(game.look()).unit(6)["why"]
    at, form, _ = scenes.MEMORY["unit"]["underFireCounter"]
    game.put(UNITS + 6 * 0x490 + at, "<" + form, 190)  # ten ticks after a hit
    assert reasons.Causes(game.look()).unit(6)["why"] == reasons.SHOT_AT != quiet
