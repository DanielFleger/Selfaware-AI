"""The moat around her granary (ai/brain/ditch.py) and how her starter has it dug (ai/run.py, granary_moat). The meadow of
tests/test_brain_ring.py stands for the ground of the game, her door in its middle."""

import pytest
import test_brain_ring as land
import test_rampart as beside
import test_run as stand_in

run = stand_in.run
ditch, hands, castle = run.ditch, run.hands, run.castle
ring = ditch.ring
SIZE, TICK = 4, 5000
GRANARY = land.spot(20, 26)
CORNERS = castle.corners(GRANARY, SIZE)
EVERY, MONTH = run.mason.EVERY, run.mason.MONTH
MOAT = 21  # the number of the game's command


def ground(water=True):
    """The meadow with her granary on it, a low wall on its four sides and, if so, the moat outside of that."""
    m = land.board(land.meadow())[0]
    land.houses(m, (7, land.HER, 19, (20, 26)))
    walls = [tile for side in castle.sides(GRANARY, SIZE) for tile in castle.tiles(side)]
    moat = [tile for row in ditch.rows(GRANARY, SIZE) for tile in row] if water else []
    return ring.laid(m, {ring.cell(t): ring.WALL for t in walls}, [ring.cell(t) for t in moat])


def next_to_it(m, step, shut=()):
    """The tiles straight or slantwise beside her granary somebody gets to from her door, never over those in `shut`."""
    there = ring.flood(step(m), [ring.cell(beside.DOOR)], {ring.cell(tile) for tile in shut})
    around = ring.square(GRANARY, SIZE, 1) - ring.square(GRANARY, SIZE)
    return {ring.tile_of(c) for c in around & there.keys()}


def test_the_water_lies_outside_of_each_wall_and_leaves_the_corners_open():
    rows = ditch.rows((100, 200), 4)
    assert [(row[0], row[-1]) for row in rows] == [
        ((100, 198), (103, 198)),
        ((100, 205), (103, 205)),
        ((98, 200), (98, 203)),
        ((105, 200), (105, 203)),
    ]
    around = ditch.Ditch(GRANARY, SIZE, beside.DOOR)
    assert around.tiles == 16 and around.left(ground(water=False)) == 16
    assert around.left(ground()) == 0


def test_with_the_moat_the_only_way_to_her_granary_leads_over_a_pit():
    for step in (ring.climb, ring.walk):
        assert next_to_it(ground(), step, shut=CORNERS) == set()
        assert next_to_it(ground(), step) >= set(CORNERS)  # her farmers get there
    assert next_to_it(ground(water=False), ring.climb, shut=CORNERS)  # an assassin gets over a wall


def test_as_many_dig_as_her_next_raid_takes_and_find_room():
    around, bare, dug = ditch.Ditch(GRANARY, SIZE, beside.DOOR), ground(water=False), ground()
    assert around.crew(bare, 0) == ditch.CREW and around.crew(bare, 13) == 13
    assert around.crew(dug, 13) == 0 == around.men
    around.works.ring.strip = {min(around.works.ring.strip)}
    assert around.crew(bare, 13) == ring.CROWD


def test_nothing_is_built_where_her_moat_goes():
    for tile in {tile for row in ditch.rows(GRANARY, SIZE) for tile in row}:
        assert castle.reserved(tile, 1, GRANARY, SIZE)


# --- as her starter plays it ---


@pytest.fixture
def play():
    """Her starter with a granary that has its walls, on the meadow."""
    p, said, notes, bridge, _world, _locked = stand_in.seated()
    p.roads, p.home, p.settled = beside.Ground(), beside.KEEP, True
    p.roads.map, p.stores, p.raid_size = ground(water=False), [GRANARY], 0

    class Play:
        player, lines, sent = p, said, bridge.sent
        bridge_, notes_ = bridge, notes

        @staticmethod
        def look(tick=TICK, **more):
            p.granary_moat({"tick": tick}, beside.picture(**more))
            return p.moat()

        @staticmethod
        def strokes():
            commands = [c["spielbefehl"] for c in bridge.sent if "spielbefehl" in c]
            return [c["werte"] for c in commands if c["nr"] == MOAT]

        @staticmethod
        def events(name):
            return [e for e in notes.of("event") if e["name"] == name]

    return Play


def test_she_marks_the_moat_and_her_slaves_find_something_to_dig(play):
    work = play.look()
    assert play.strokes() and (work.men, work.kept) == (ditch.CREW, 0)
    marked = {ring.cell(tile) for row in ditch.rows(GRANARY, SIZE) for tile in row}
    m = play.player.roads.map
    assert {c for c in marked if m.logic[c] & ring.PLANNED} == marked
    who = {n: (beside.DOOR[0] + n, beside.DOOR[1] + 1) for n in range(4)}
    sent = work.spades(who, ())
    assert sorted(n for units in sent.values() for n in units) == [0, 1, 2, 3] and len(sent) == 4
    assert {ring.cell(tile) for tile in sent} <= marked
    (event,) = play.events("ditch_begun")
    assert (event["moat"], event["place"]) == (16, list(GRANARY))
    (order,) = play.notes_.of("order")
    assert (order["verb"], order["answer"], order["purpose"]) == ("mark", "queued", "castle")
    (line,) = play.lines
    assert "legt einen Graben um ihren Kornspeicher an: 16 Felder Wasser" in line


def test_she_looks_at_it_again_only_after_a_while_and_says_when_it_is_dug(play):
    play.look()
    del play.sent[:]
    p = play.player
    play.look(TICK + EVERY - 1)
    assert len(p.roads.asked) == 1 and play.sent == []
    p.roads.map = ground()
    assert play.look(TICK + EVERY) is None and play.sent == []
    assert len(play.events("ditch_closed")) == 1 and "ist fertig" in play.lines[-1]
    play.look(TICK + EVERY + MONTH - 1)
    assert len(p.roads.asked) == 2
    p.roads.map = ground(water=False)  # somebody has filled it in
    assert play.look(TICK + EVERY + MONTH).men and play.sent
    assert [len(play.events(name)) for name in ("ditch_begun", "ditch_closed")] == [1, 1]


@pytest.mark.parametrize(
    "why", ["raid", "opening", "no granary", "no map", "a wall comes", "blind", "stopped"]
)
def test_no_moat_is_marked_before_the_wall_stands_or_without_a_map(why, play):
    p, more = play.player, {}
    if why == "raid":  # the slaves she starts with go there first
        more = beside.crew()
    elif why == "opening":
        p.settled = False
    elif why == "no granary":
        p.stores = []
    elif why == "no map":
        p.roads.map = None
    elif why == "a wall comes":
        p.ring_asked = ((100, 100), 4, TICK)
    elif why == "blind":
        more = {"blind": True}
    else:
        p.stopped = True
    assert play.look(**more) is None and play.sent == [] and play.lines == []


def test_a_new_granary_gets_a_moat_of_its_own(play):
    play.look()
    old = play.player.water
    play.player.stores = [land.spot(40, 40)]
    play.look(TICK + 1)
    assert play.player.water is not old and len(play.events("ditch_begun")) == 2


def test_when_a_stroke_goes_in_without_her_stamp_she_stops(play):
    play.bridge_.unstamped_orders = ("spielbefehl",)
    play.look()
    assert play.player.stopped
    (order,) = play.notes_.of("order")
    assert order["answer"] == "not_stamped"


def test_ground_the_game_does_not_show_is_left_alone(play):
    play.player.roads.silent = True
    play.look()
    assert play.strokes() == [] and play.events("ways_unknown")


# --- nobody stands in the way of it ---


def in_the_way(play, tile, kind, idle=True):
    """Her picture with one man of hers, number 5, on this tile."""
    army = run.army
    s = {name: {} for name in ("threats", "allies_at", "defence")}
    s.update(tick=TICK, me=play.slot, army={"melee": [5], "ranged": []})
    return s | {"positions": {5: tile}, "kinds": {5: kind}, "idle": [5] if idle else []}, army


@pytest.fixture
def marked(play):
    """Her starter while the moat around her granary is marked and not dug; and one of its tiles, one in the middle of a side."""
    play = play.player
    play.water = ditch.Ditch(GRANARY, SIZE, beside.DOOR)
    m = play.roads.map
    for c in play.water.works.ring.strip:
        m.logic[c] |= ring.PLANNED
    return play, ditch.rows(GRANARY, SIZE)[0][1]


def free_beside(play, tile, was):
    return (
        play.roads.map.link[ring.cell(tile)]
        and ring.cell(tile) not in play.water.works.ring.strip
        and ring.apart(tile, was) <= 2
    )


def test_who_stands_on_a_marked_tile_and_does_not_dig_goes_aside(marked):
    """In match 20261230T142528Z an assassin stood on the last tile of the moat for 12,800 ticks, and the game let nobody dig there"""
    play, tile = marked
    s, army = in_the_way(play, tile, run.army.ASSASSIN)
    (order,) = play.off_the_moat([], s)
    assert (order["units"], order["verb"], order["because"]["reason"]) == (
        [5],
        "move",
        "clears_moat",
    )
    assert free_beside(play, order["to"], tile)
    for kind in (
        army.SLAVE,
        24,
    ):  # source: UnitType.hpp - a spearman; both dig, and keep nobody from it
        assert play.off_the_moat([], in_the_way(play, tile, kind)[0]) == []
    assert play.off_the_moat([], in_the_way(play, tile, army.LORD)[0]) == []
    assert play.off_the_moat([], in_the_way(play, tile, army.ASSASSIN, idle=False)[0]) == []
    assert play.off_the_moat([], in_the_way(play, (tile[0], tile[1] - 5), army.ASSASSIN)[0]) == []


def test_nobody_is_sent_to_a_marked_tile_but_the_diggers(marked):
    play, tile = marked
    s, _ = in_the_way(play, (tile[0], tile[1] - 9), run.army.ASSASSIN)
    walk = {
        "verb": "move",
        "mode": "strike",
        "units": [5],
        "to": tile,
        "because": {"reason": "strike_holds"},
    }
    (order,) = play.off_the_moat([walk], s)
    assert free_beside(play, order["to"], tile) and walk["to"] == tile
    assert {**order, "to": tile} == walk
    dig, there = dict(walk, verb="dig"), dict(walk, to=(tile[0], tile[1] - 5))
    assert play.off_the_moat([dig, there], s) == [dig, there]
    # as soon as it is dug nobody is told anything any more
    for c in play.water.works.ring.strip:
        play.roads.map.logic[c] &= ~ring.PLANNED
    assert play.off_the_moat([walk], in_the_way(play, tile, run.army.ASSASSIN)[0]) == [walk]
