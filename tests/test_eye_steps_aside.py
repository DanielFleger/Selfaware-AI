"""ai/eye/eye.lua lets her men step aside from an arrow in flight (sidestep). Logic only: the real eye.lua runs in lupa over a
stand-in for the game's memory, byte by byte as the records lie in the game. Whether it saves them is for a match to show."""

import struct
from pathlib import Path

import game_memory
import pytest

lupa = pytest.importorskip("lupa")

EYE = Path(__file__).resolve().parent.parent / "ai" / "eye" / "eye.lua"
SOURCE = EYE.read_text(encoding="utf-8")


def named(name):
    """The number eye.lua gives this name (constants from source; VAs from the test AOB layout)."""
    if name in game_memory.TEST_ADDRESSES:
        return game_memory.TEST_ADDRESSES[name]
    line = next(line for line in SOURCE.splitlines() if line.startswith("local %s " % name))
    return int(line.split("=")[1].split("--")[0].strip(), 0)


UNITS, UNIT_SIZE, UNITS_STATE = named("UNITS"), named("UNIT_SIZE"), named("UNITS_STATE")
ENTITIES, ENTITY_SIZE, ENTITY_COUNT = named("ENTITIES"), named("ENTITY_SIZE"), named("ENTITY_COUNT")
ROWS, LOGIC, LINKS = named("ROWS"), named("LOGIC"), named("LINKS")
WIDE = 400  # source: ai/brain/ways.py SIZE; here every row has as many tiles
PAGE = 4096  # source: made up for this test - the memory is kept in pieces of so many bytes, because the eye reads whole lists of records
HERS, MATE, HIS = 2, 3, 5  # source: made up for this test - any three of the game's eight places
ASSASSIN, ARCHER, ARROW, FIRE = 73, 22, 1, 9  # source: UnitType.hpp, EntityType.hpp
WALKS, STANDS, FIGHTS, OPEN, WALL = (
    2,
    0,
    5,
    0xFF,
    256,
)  # source: processUnitMove, saveUnitStateBeforeInterruption (0x00533F90); Logic1.hpp; all eight links

EMPTY = bytes(PAGE)


class Game:
    """The game's memory, and what the eye tells its men."""

    def __init__(self, folder):
        self.pages, self.told, self.climbing = {}, [], []
        self.put(named("VIEW"), "<i", named("MATCH"))
        for place, team in ((HERS, 1), (MATE, 1), (HIS, 2)):
            self.put(named("TEAMS") + 4 * place, "<i", team)
        for y in range(80, 140):
            self.put(ROWS + 12 * y, "<i", y * WIDE)
        self.links, self.breaks, self.folder = OPEN, False, folder
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True, encoding=None)
        core = self.lua.eval(b"{}")
        game_memory.attach_aob(
            core,
            lambda at: struct.unpack("<i", self.read(at, 4))[0],
            bytes_keys=True,
        )
        core[b"readString"] = self.read
        core[b"writeInteger"] = self.write
        core[b"exposeCode"] = lambda _at, _args, _how: self.goal
        self.lua.globals()[b"core"] = core
        self.lua.globals()[b"her_places"] = self.lua.table_from({HERS: True})
        # her places come from a file her starter holds; who holds it is tested in test_eye_keeps_seats.py
        text = SOURCE.replace("  hers = {}\n", "  hers = her_places\n")
        assert "hers = her_places" in text
        self.eye, self.tick = self.lua.execute(text.encode("utf-8")), 100
        (folder / "ucp" / "villagestudio").mkdir(parents=True)

    def put(self, at, form, *values):
        for n, byte in enumerate(struct.pack(form, *values)):
            self.pages.setdefault((at + n) // PAGE, bytearray(PAGE))[(at + n) % PAGE] = byte

    def write(self, at, value):
        if at == named("NO_CLIMBING") and value:
            self.climbing.append(len(self.told))
        self.put(at, "<i", value)

    def read(self, at, length):
        if at - LINKS in range(WIDE * WIDE) and length == 1:
            return bytes([self.links])
        first, last = at // PAGE, (at + length - 1) // PAGE
        whole = b"".join(self.pages.get(page, EMPTY) for page in range(first, last + 1))
        return bytes(whole[at - first * PAGE :][:length])

    def text(self):
        return next(self.folder.rglob("eye*.json")).read_text(encoding="utf-8")

    def goal(self, _state, nr, x, y, _again):
        if self.breaks:
            raise ValueError
        self.told.append((nr, (x, y)))
        self.put(UNITS + nr * UNIT_SIZE + 0xEC, "<hh", x, y)
        self.put(UNITS + nr * UNIT_SIZE + 0xF6, "<h", WALKS)
        return 1

    def man(
        self, nr, tile, to=None, step=8, faces=2, kind=ASSASSIN, owner=HERS, status=None, **more
    ):
        at, (x, y) = UNITS + nr * UNIT_SIZE, tile
        self.put(UNITS_STATE, "<i", 20)
        self.put(at + 0x8C, "<HH", 2, kind)
        self.put(at + 0x96, "<Hi", owner, 1000 + nr)
        self.put(at + 0xC4, "<hh", x, y)
        self.put(at + 0xD4, "<i", y * WIDE + x)
        self.put(at + 0xEC, "<hh", *(to or tile))
        self.put(at + 0xF6, "<hh", status or (WALKS if to else STANDS), step)
        self.put(at + 0x2B4, "<h", faces)
        for name, offset in (
            ("climbs", 0x294),
            ("dying", 0x2A0),
            ("hidden", 0x358),
            ("told", 0x39C),
        ):
            self.put(at + offset, "<h", more.get(name, 0))

    def shot(self, nr, start, target, kind=ARROW, owner=HIS, state=2):
        at = ENTITIES + nr * ENTITY_SIZE
        self.put(ENTITY_COUNT, "<i", 40)
        self.put(at + 0x28, "<HHHHi", state, kind, owner, 0, 500 + nr)
        self.put(at + 0x38, "<hh", *(8 * n + 4 for n in start))
        self.put(at + 0x3E, "<hh", *(8 * n + 4 for n in target))

    def look(self):
        """One tick of the game; the orders it brought."""
        self.told.clear()
        self.put(named("TICK"), "<i", self.tick)
        self.tick += 1
        self.eye[b"tick"]()
        return list(self.told)


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return Game(tmp_path)


def test_a_man_who_stands_steps_out_of_the_line_of_an_arrow_once(game):
    game.man(1, (100, 100))
    assert game.look() == []
    game.shot(7, (120, 100), (100, 100))
    ((nr, (x, y)),) = game.look()
    assert nr == 1 and abs(y - 100) == 1 and abs(x - 100) <= 1
    assert game.climbing == [0], "he is not to climb for it"
    assert game.look() == [], "the same arrow is no reason to go on"


def test_who_walks_hears_it_late_in_his_step_and_then_goes_on_to_where_he_was_going(game):
    game.man(1, (100, 100), to=(130, 100), step=1)
    game.shot(7, (100, 125), (103, 100))  # it comes down where he will be
    assert game.look() == []
    game.man(1, (101, 100), to=(130, 100), step=5)
    ((nr, side),) = game.look()
    assert nr == 1 and side != (102, 100)
    game.man(1, (101, 100), to=side, step=7)
    assert game.look() == []
    game.man(1, side, to=side, step=5)
    assert game.look() == [(1, (130, 100))]
    assert game.look() == []


def test_whom_a_fight_holds_up_on_his_way_keeps_the_goal_he_had(game):
    """READ, resumeMovementAfterInterruption 0x0053D850: after the fight he walks on to the goal in his record"""
    game.man(1, (100, 100), to=(130, 100), step=8, status=FIGHTS)
    game.shot(7, (100, 125), (100, 100))
    assert game.look() == [] == game.look()


def test_whom_a_fight_holds_up_beside_his_way_goes_on_afterwards(game):
    game.man(1, (101, 100), to=(130, 100), step=5)
    game.shot(7, (100, 125), (103, 100))
    ((_, side),) = game.look()
    game.man(1, (101, 100), to=side, step=8, status=FIGHTS)
    assert game.look() == [] == game.look()
    game.man(1, side, to=side, step=5)
    assert game.look() == [(1, (130, 100))]


def test_a_sidestep_that_breaks_off_is_counted(game):
    game.man(1, (100, 100))
    game.shot(7, (120, 100), (100, 100))
    game.breaks = True
    assert game.look() == []
    assert '"dodge_failed":1' in game.text()


def test_an_order_he_has_heard_meanwhile_is_not_taken_back(game):
    game.man(1, (100, 100), to=(130, 100), step=5)
    game.shot(7, (100, 125), (102, 100))
    ((_, side),) = game.look()
    game.man(1, side, to=(90, 90), step=5)
    assert game.look() == [] and game.look() == []


def test_an_arrow_that_has_come_down_before_he_could_hear_it_moves_nobody(game):
    game.man(1, (100, 100), to=(130, 100), step=1)
    game.shot(7, (100, 110), (102, 100))
    assert game.look() == []
    game.shot(7, (100, 110), (102, 100), state=0)
    game.man(1, (101, 100), to=(130, 100), step=5)
    assert game.look() == []


@pytest.mark.parametrize(
    ("man", "shot"),
    [
        ({"told": 1}, {}),  # he attacks or digs
        ({"climbs": 3}, {}),
        ({"dying": 1}, {}),
        ({"hidden": 1}, {}),
        ({"owner": MATE}, {}),
        ({"kind": 1}, {}),  # a peasant
        ({"kind": ARCHER}, {}),  # he stands and shoots
        ({}, {"owner": MATE}),
        ({}, {"owner": HERS}),
        ({}, {"kind": FIRE}),
        ({}, {"target": (104, 100)}),  # at somebody else
    ],
)
def test_who_goes_on_with_what_he_does(game, man, shot):
    game.man(1, (100, 100), **man)
    game.shot(7, **{"start": (120, 100), "target": (100, 100), **shot})
    assert game.look() == []


def test_an_archer_on_his_way_steps_aside_too(game):
    game.man(1, (100, 100), to=(130, 100), step=5, kind=ARCHER)
    game.shot(7, (100, 125), (102, 100))
    assert len(game.look()) == 1


def test_he_goes_only_where_a_step_leads_and_onto_no_wall(game):
    game.man(1, (100, 100))
    game.shot(7, (120, 100), (100, 100))
    game.links = 1 << 4  # only to the south
    game.put(LOGIC + 4 * (101 * WIDE + 100), "<i", WALL)
    assert game.look() == []
    game.man(2, (110, 100))
    game.shot(8, (130, 100), (110, 100))
    assert (2, (110, 101)) in game.look()


def test_nobody_leaves_a_wall_for_an_arrow(game):
    game.man(1, (100, 100))
    game.put(LOGIC + 4 * (100 * WIDE + 100), "<i", WALL)
    game.shot(7, (120, 100), (100, 100))
    assert game.look() == []


@pytest.mark.parametrize(("mode", "steps"), [(99, 1), (0, 1), (1, 0), (2, 0)])
def test_in_a_match_over_the_network_nobody_steps_aside(game, mode, steps):
    """source: GameMode.hpp - 1 and 2 are the network's; what one computer tells its game alone makes the two games differ"""
    game.put(named("GAME_MODE"), "<i", mode)
    game.man(1, (100, 100))
    game.shot(7, (120, 100), (100, 100))
    assert len(game.look()) == steps


def test_without_a_place_of_hers_nothing_is_told(game):
    game.lua.globals()[b"her_places"][HERS] = None
    game.man(1, (100, 100))
    game.shot(7, (120, 100), (100, 100))
    assert game.look() == []
