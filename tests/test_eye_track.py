"""ai/eye/eye.lua writes down what everybody on the map does (track), and ai/record/track.py puts the match together again from it. Logic only,
over the stand-in of test_eye_steps_aside.py: whatever its memory holds at a tick has to come out of the track for that tick."""

import importlib.util
import random
import struct
from pathlib import Path

import pytest
from test_eye_steps_aside import (
    ARCHER,
    ARROW,
    ASSASSIN,
    FIRE,
    HERS,
    HIS,
    UNIT_SIZE,
    UNITS,
    WALKS,
    Game,
    named,
)

spec = importlib.util.spec_from_file_location(
    "ai_record_track", Path(__file__).parents[1] / "ai" / "record" / "track.py"
)
track = importlib.util.module_from_spec(spec)
spec.loader.exec_module(track)

HEALTH, STRIKER, FOE, BURNT, PLAN = (
    named(name) for name in ("HEALTH", "STRIKER", "FOE", "BURNT", "PLAN")
)
STATE, VICTIM, STRUCK, DYING = (
    0x2C0,
    0x33E,
    0x3AE,
    0x2A0,
)  # source: Unit.hpp, as eye.lua DEED takes them
BUILDINGS, BUILDING_SIZE = named("BUILDINGS"), named("BUILDING_SIZE")
HERE = (110, 110)  # source: made up for these tests
WOODCUTTER, SWORDSMAN, BURNING_MAN, HUT = 3, 75, 49, 3  # source: UnitType.hpp, BuildingType.hpp
FULL = 10000  # source: made up for these tests


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return Game(tmp_path)


def of(nr, offset, game, form, *values):
    game.put(UNITS + nr * UNIT_SIZE + offset, form, *values)


def stands(game, nr, tile, health=FULL, **more):
    game.man(nr, tile, **more)
    of(nr, HEALTH, game, "<i", health)


def hit(game, nr, left, striker=0, place=0, by=0):
    of(nr, HEALTH, game, "<i", left)
    of(nr, STRIKER, game, "<h", striker)
    of(nr, FOE, game, "<h", place)
    of(nr, STRUCK, game, "<h", by)


def house(game, nr, tile, kind=HUT, owner=HIS, health=200, state=1, burns=0):
    at = BUILDINGS + nr * BUILDING_SIZE
    game.put(named("BUILDING_COUNT"), "<i", 10)
    game.put(at + 208, "<HHHHi", state, kind, 0, owner, 7000 + nr)
    game.put(at + 0xEE, "<hh", *tile)
    game.put(at + 0x10C, "<h", health)
    game.put(at + named("ON_FIRE"), "<h", burns)


def over(game):
    """The match is over; what the eye has written of it, put together again."""
    game.put(named("VIEW"), "<i", 30)  # source: shc-lexicon, the screen of the results
    game.look()
    assert '"track_failed":0' in game.text()
    (path,) = game.folder.rglob("track.txt")
    return track.Track([path.read_text()])


def only(told):
    (life,) = told.lives.values()
    return life


def test_every_step_has_its_tick(game):
    game.man(1, HERE, to=(113, 112))
    game.look()
    for tile in ((111, 111), (112, 112), (113, 112)):
        game.look()
        of(1, 0xC4, game, "<hh", *tile)
        game.look()
    life = only(over(game))
    assert life.walk == [(100, HERE), (102, (111, 111)), (104, (112, 112)), (106, (113, 112))]
    assert life.goals == [(100, (113, 112))]
    assert (life.kind, life.owner, life.born, life.gone) == (ASSASSIN, HERS, 100, None)


def test_who_is_set_somewhere_else_has_jumped(game):
    game.man(1, HERE)
    game.look()
    of(1, 0xC4, game, "<hh", 130, 120)
    game.look()
    assert only(over(game)).walk == [(100, HERE), (101, (130, 120))]


def test_every_loss_names_who_struck_him_and_what_is_left(game):
    stands(game, 1, HERE)
    stands(game, 2, (130, 110), kind=ARCHER, owner=HIS)
    game.look()
    hit(game, 1, FULL - 1500, striker=2, place=HIS)
    game.look()
    game.look()
    hit(game, 1, FULL - 1700, striker=3, place=HIS, by=2)
    game.look()
    told = over(game)
    his, hers = told.lives[2, 1002], told.lives[1, 1001]
    assert hers.hits == [
        (101, 1500, FULL - 1500, his, HIS, 0, 0),
        (103, 200, FULL - 1700, None, HIS, 2, 0),
    ], "nobody stands in place 3 of the list"
    assert hers.fell is None and hers.left(102) == FULL - 1500


def test_what_the_flames_have_to_do_with_it(game):
    stands(game, 1, HERE, told=1)
    stands(game, 2, (111, 110), told=1)
    stands(game, 3, (120, 110), told=1, health=100)
    game.shot(7, HERE, HERE, kind=FIRE)
    game.look()
    for nr in (1, 2):
        hit(game, nr, FULL - 100)
    hit(game, 3, 0)
    of(3, BURNT, game, "<h", 1)
    game.look()
    of(3, 0x8E, game, "<H", BURNING_MAN)
    game.look()
    told = over(game)
    assert [told.lives[nr, 1000 + nr].hits[0].fire for nr in (1, 2, 3)] == [1, 0, 2], (
        "the tile beside a flame does not burn"
    )
    assert told.lives[3, 1003].fell == 101 and told.lives[3, 1003].kind == ASSASSIN
    assert told.at(100).fires == {HERE}


def test_a_blow_that_kills_at_once_leaves_no_health_behind(game):
    stands(game, 1, HERE)
    game.look()
    of(1, DYING, game, "<h", 1)
    game.look()
    game.look()
    game.look()
    game.look()
    of(1, 0x8C, game, "<H", 0)
    game.look()
    life = only(over(game))
    assert life.gone == 105 and 101 <= life.fell <= 104, "what he does is looked at in turns"


def test_the_way_the_game_has_planned_for_him(game):
    game.man(1, HERE)
    game.look()
    game.man(1, HERE, to=(113, 112))
    of(1, PLAN, game, "<hh", 0, 3)
    of(1, PLAN + 4, game, "<BB", 3 | 3 << 4, 2)  # two steps south-east, one east
    game.look()
    life = only(over(game))
    assert life.ways() == [(101, [HERE, (111, 111), (112, 112), (113, 112)])]


def test_a_way_begins_where_he_stood_when_he_was_sent_not_where_he_has_come_to_since(game):
    game.man(1, HERE)
    game.look()
    game.man(1, (111, 111), to=(113, 112))
    of(1, PLAN, game, "<hh", 1, 3)
    of(1, PLAN + 4, game, "<BB", 3 | 3 << 4, 2)
    game.look()
    assert only(over(game)).ways()[0][1][0] == HERE


def test_where_the_eye_sends_him_and_why(game):
    stands(game, 1, HERE)
    game.look()
    game.shot(7, (130, 110), HERE)
    ((_, tile),) = game.look()
    told = over(game)
    life = only(told)
    assert life.sent == [(101, "aside", tile)] and life.goals[-1] == (101, tile)
    (shot,) = told.shots
    assert (shot.tick, shot.owner, shot.kind, shot.start, shot.target) == (
        101,
        HIS,
        ARROW,
        (130, 110),
        HERE,
    )


def test_when_an_arrow_has_come_down_and_who_shot_it(game):
    stands(game, 2, (130, 110), kind=ARCHER, owner=HIS)
    game.look()
    game.shot(7, (130, 110), HERE)
    game.put(named("ENTITIES") + 7 * named("ENTITY_SIZE") + 0xA2, "<h", 2)
    game.look()
    game.look()
    game.shot(7, (130, 110), HERE, state=0)
    game.look()
    (shot,) = over(game).shots
    assert (shot.tick, shot.down, shot.shooter.uid) == (101, 103, 1002)


def test_a_fighters_state_and_whom_he_strikes(game):
    stands(game, 1, HERE)
    for _ in range(named("TURNS")):
        game.look()
    of(1, STATE, game, "<h", 106)
    of(1, VICTIM, game, "<h", 9)
    for _ in range(named("TURNS")):
        game.look()
    life = only(over(game))
    assert [state for _, state in life.states] == [0, 106]
    assert [row[-1] for row in life.orders] == [0, 9]


def test_buildings_come_burn_lose_health_and_go(game):
    house(game, 3, (120, 120))
    game.look()
    house(game, 3, (120, 120), health=150, burns=5)
    game.look()
    house(game, 3, (120, 120), state=3)
    game.look()
    told = over(game)
    assert told.at(100).houses == {3: (7003, HIS, HUT, (120, 120), 200, False)}
    assert told.at(101).houses == {3: (7003, HIS, HUT, (120, 120), 150, True)}
    assert told.at(102).houses == {}


def test_the_gold_of_everybody(game):
    at = named("PLAYERS") + HIS * named("PLAYER_SIZE")
    gold = 1232 + 4 * 15  # source: eye.lua GOODS; ai/catalog - the fifteenth ware is gold
    game.put(at + gold, "<i", 40000)
    for _ in range(8):
        game.look()
    game.put(at + gold, "<i", 39000)
    for _ in range(8):
        game.look()
    told = over(game)
    assert told.at(107).coffers[HIS] == {"goods15": 40000}
    assert told.at(115).coffers[HIS] == {"goods15": 39000}


def test_the_map_as_it_was_first_and_every_tile_that_changes(game):
    logic, links, high = named("LOGIC"), named("LINKS"), named("HEIGHTS")
    game.put(logic + 4 * 70, "<I", 0x1000)
    game.put(links + 70, "<B", 0xFF)
    all_of_it = named("TILES") // named("PIECE")
    for _ in range(all_of_it):
        game.look()
    game.put(logic + 4 * 70, "<I", 0x40000000)
    game.put(links + 70, "<B", 0)
    game.put(high + 71, "<B", 8)
    game.put(logic + 4 * 72, "<I", 0x8000)  # only how it looks
    for _ in range(all_of_it):
        game.look()
    told = over(game)
    x, y = track.tile_of(70)
    before, after = told.ground(100 + all_of_it - 1), told.ground(100 + 2 * all_of_it)
    assert before[x, y] == (0xFF, 0x1000, 0) and after[x, y] == (0, 0x40000000, 0)
    assert after[track.tile_of(71)] == (0, 0, 8)
    assert len(told.land[72]) == 1 and len(before) == named("TILES")


def test_the_number_of_a_tile_is_the_games():
    ways = importlib.util.spec_from_file_location(
        "ai_brain_ways", Path(__file__).parents[1] / "ai" / "brain" / "ways.py"
    )
    module = importlib.util.module_from_spec(ways)
    ways.loader.exec_module(module)
    number = 0
    for y in range(module.SIZE):
        first, last = module.row(y)
        assert track.tile_of(number) == (first, y) and track.tile_of(number + last - first) == (
            last,
            y,
        )
        number += last - first + 1
    assert number == named("TILES")


def test_another_man_in_the_same_place_of_the_list(game):
    stands(game, 1, HERE)
    game.look()
    of(1, 0x98, game, "<i", 77)
    hit(game, 1, 9000)
    game.look()
    told = over(game)
    assert told.lives[1, 1001].gone == 101 and told.lives[1, 77].born == 101
    assert not told.lives[1, 77].hits, "the second has lost nothing"


def test_a_loaded_match_goes_on_from_where_it_was_saved(game):
    game.man(1, HERE)
    for tile in ((111, 110), (112, 110), (113, 110)):
        game.look()
        of(1, 0xC4, game, "<hh", *tile)
    game.look()
    game.tick = 102  # source: made up for this test
    of(1, 0xC4, game, "<hh", 112, 111)
    game.man(2, HERE, owner=HIS)
    game.look()
    told = over(game)
    assert told.lives[1, 1001].walk == [(100, HERE), (101, (111, 110)), (102, (112, 111))]
    assert told.lives[2, 1002].born == 102


def test_the_same_piece_twice_tells_no_more_than_once(game):
    stands(game, 1, HERE)
    for left in (9000, 8000, 7000):
        game.look()
        hit(game, 1, left)
    game.look()
    over(game)
    (path,) = game.folder.rglob("track.txt")
    text = path.read_text()
    cut = text.index("\n", len(text) // 2) + 1
    twice = track.Track([text[:cut], text])
    assert [(hit_.tick, hit_.loss) for hit_ in only(twice).hits] == [
        (101, 1000),
        (102, 1000),
        (103, 1000),
    ]


def test_nothing_is_written_for_a_match_that_is_not_hers(game):
    game.lua.globals()[b"her_places"] = game.lua.table_from({})
    game.man(1, HERE)
    game.look()
    assert not list(game.folder.rglob("track.txt"))


def test_a_long_match_goes_into_the_file_while_it_lasts(game):
    stands(game, 1, HERE, kind=SWORDSMAN)
    for tick in range(named("SHEET")):
        of(1, HEALTH, game, "<i", 20000 - 10 * tick)
        game.look()
    (path,) = game.folder.rglob("track.txt")
    assert path.stat().st_size


def test_the_whole_match_comes_out_again_as_it_was(game):
    """Sixty units of three places walk, are hit, burn, die, and others take their place, for 150 ticks: at every tick the track says what
    the memory held."""
    dice, men, truth = random.Random(5), {}, {}
    for nr in range(1, 20):
        men[nr] = [
            1000 + nr,
            dice.choice((HERS, HIS)),
            dice.choice((ASSASSIN, ARCHER, WOODCUTTER)),
            (90 + 2 * nr, 100 + nr % 7),
            FULL,
        ]
    for tick in range(100, 250):
        for nr, man in men.items():
            if dice.random() < 0.1:
                man[3] = man[3][0] + dice.randint(-1, 1), man[3][1] + dice.randint(-1, 1)
            if dice.random() < 0.05:
                man[4] = max(0, man[4] - dice.randint(1, 4000))
            if dice.random() < 0.01:
                man[:] = [man[0] + 100, HIS, ASSASSIN, HERE, FULL]
            uid, owner, kind, tile, health = man
            stands(game, nr, tile, owner=owner, kind=kind, health=health, status=WALKS, to=tile)
            of(nr, 0x98, game, "<i", uid)
        game.look()
        truth[tick] = {
            nr: (
                uid,
                owner,
                kind,
                struct.unpack("<hh", game.read(UNITS + nr * UNIT_SIZE + 0xC4, 4)),
                health,
            )
            for nr, (uid, owner, kind, _, health) in men.items()
        }
    told = over(game)
    for tick, units in truth.items():
        seen = told.at(tick).units
        assert {nr: row[:4] for nr, row in seen.items()} == {
            nr: row[:4] for nr, row in units.items()
        }, tick
        fighters = {nr for nr, row in units.items() if row[2] != WOODCUTTER}
        assert {nr: seen[nr][4] for nr in fighters} == {nr: units[nr][4] for nr in fighters}, tick
