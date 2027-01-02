"""When SamurAI's castle gets its ring of wall, moat and gate, and what of it she orders next (ai/brain/mason.py). The land and
the rings on it come from tests/test_brain_ring.py: a meadow, her door in the middle of it, the enemy in the south."""

import copy
import importlib.util
import math
from pathlib import Path

import pytest
import test_brain_ring as land

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mason, aims = load("mason"), load("aims")
ring, cell = mason.ring, mason.cell
STONE, WOOD = mason.STONE, mason.WOOD
SELLS, BUYS = {STONE: 7, WOOD: 1}, {STONE: 14, WOOD: 4}  # source: measured in the game, 26.12.2026
RICH, POOR = {STONE: 1000, WOOD: 1000}, {STONE: 0, WOOD: 0}
SLAVE = 5  # gold
DOOR, GRASS = land.spot(30, 30), land.GROUND["."]
CREW = 8  # as many as there are tiles to dig beside the bridge
EARNS = 10.0  # gold a tick: so much that whatever holds an army up pays for all her men


def planned():
    """(the bare map, her mason with a ring planned on it)."""
    m, found = land.usual()
    found, him = copy.copy(found), mason.Mason()
    for name in ("strip", "first"):
        setattr(found, name, set(getattr(found, name)))
    for name in ("line", "second"):
        setattr(found, name, dict(getattr(found, name)))
    him.ring = found
    return ring.laid(m), him


def fears(walkers=0, climbers=0, lasts=math.inf, income=EARNS):
    return mason.Threat(walkers, climbers, lasts, income)


def due(him, m, threat, has=RICH, buys=BUYS, crew=CREW, more=0):
    return him.choose(m, threat, has, SELLS, buys, crew, more, lambda men: men * SLAVE)


def kinds(parts):
    return {part.kind for part in parts}


def price(parts, table=SELLS):
    return sum(table[ware] * n for ware, n in mason.takes(parts).items())


def walls(him, m):
    """The parts a low wall with its gate and the bridge in front of it takes."""
    parts = him.missing(m)
    return parts["gate"] + parts["bridge"] + parts["low"] + parts["back"]


def saved(gold, lasts=mason.PAYS_BACK):
    """What so much gold that need not lie ready is worth to her by then: from the tick on which her crew has dug the tiles
    beside the bridge."""
    return mason.rent(gold, lasts - mason.DIG)


def worth(price, lasts=mason.PAYS_BACK):
    """The gold a low wall has to save her to be worth this price."""
    return price / saved(1, lasts)


# --- what gold is worth, and for how long ---


def test_gold_brings_itself_back_in_the_same_time_as_in_her_choice_of_what_to_go_at():
    assert mason.PAYS_BACK == aims.PAYS_BACK
    assert mason.rent(300, mason.PAYS_BACK) == 300 == mason.rent(300, math.inf)
    assert mason.rent(300, mason.PAYS_BACK / 3) == pytest.approx(100)
    assert mason.rent(300, 0) == 0 == mason.rent(300, -400)


def aim(enemy, work, chance=1.0, waits=0.0, what="lord"):
    return aims.Aim(enemy, what, 10, 500.0, work, chance=chance, waits=waits)


def test_the_last_enemy_has_fallen_when_one_lord_after_the_other_has(monkeypatch):
    monkeypatch.setattr(mason, "FELL", ())
    looked = [aim(4, 2000.0), aim(4, 900.0, waits=300.0), aim(5, 1000.0, chance=0.5)]
    # at place 4 the faster way, at place 5 two storms
    assert mason.lasts(looked, [4, 5], 0) == pytest.approx(1200 + 2000)
    assert mason.lasts(looked, [4], 0) == pytest.approx(1200)
    assert mason.lasts(looked, [], 0) == 0


def test_no_enemy_is_reckoned_to_fall_sooner_than_the_lords_of_her_recorded_matches_did():
    looked = [aim(4, 2000.0)]
    says = [mason.lasts(looked, [4], tick) for tick in (0, 3000, 12000)]
    assert says == [mason.stood(tick) for tick in (0, 3000, 12000)]
    assert (
        says[0] > says[1] > says[2] > 2000
    )  # the longer a match has gone on, the sooner it is over
    assert mason.lasts([aim(4, 40000.0)], [4], 0) == 40000
    assert mason.lasts([], [], 0) == 0  # nobody is left


def test_who_still_stands_when_the_last_lord_of_her_matches_had_fallen_may_stand_for_ever():
    assert mason.stood(max(fell for fell in mason.FELL if fell < math.inf)) == math.inf


def test_an_enemy_whose_lord_she_cannot_kill_stands_for_ever():
    looked = [aim(4, 2000.0), aim(5, 900.0, what="houses"), aim(5, 900.0, chance=0.0)]
    assert mason.lasts(looked, [4, 5], 0) == math.inf


def test_what_comes_first_keeps_its_stone_and_what_costs_nothing_is_always_there():
    def part(kind, stone, wood=0.0):
        return ring.Part(kind, 46, 0, (1, 1), (1, 1), 4, stone, wood, False)

    gate, wall, bit, moat = (
        part("gate", 10.0),
        part("wall", 3.0),
        part("wall", 1.0),
        part("moat", 0),
    )
    assert mason.affordable([gate, wall, bit, moat], {STONE: 9, WOOD: 0}) == [moat]
    assert mason.affordable([gate, wall, bit], {STONE: 12, WOOD: 0}) == [gate]
    assert mason.affordable([gate, wall, bit], {STONE: 14, WOOD: 0}) == [gate, wall, bit]


# --- what is due ---


def test_with_nobody_to_fear_nothing_of_a_ring_is_due():
    m, him = planned()
    work = due(him, m, fears(), more=20)
    assert (work.lay, work.men, work.gain) == ([], 0, 0.0)
    assert work.keep == work.lack == {STONE: 0, WOOD: 0}


def test_a_low_wall_is_due_as_soon_as_the_men_it_saves_her_cost_more_than_its_stone():
    m, him = planned()
    cost = price(walls(him, m))
    assert due(him, m, fears(worth(cost - 1))).lay == []
    work = due(him, m, fears(worth(cost + 1)))
    assert work.lay == walls(him, m) and kinds(work.lay) == {"gate", "bridge", "wall"}
    assert work.gain == pytest.approx(1) and work.men == CREW
    assert work.keep == mason.takes(work.lay) and work.lack == {STONE: 0, WOOD: 0}


def test_without_anybody_to_dig_beside_the_bridge_a_wall_shuts_nobody_out_and_is_not_due():
    m, him = planned()
    assert due(him, m, fears(99999), crew=0).lay == []
    walled = land.finished(m, him.ring, ("wall", "gate", "bridge"))
    him.look(100, walled)
    assert him.holds == 0
    beside, _row, _water = him.undug(walled)
    assert len(beside) == CREW
    him.look(200, ring.laid(walled, moat=beside))
    assert him.holds == mason.HOLDS["wall"]
    # once they are dug nobody is needed for it, and nobody who stands about is sent there for it
    for crew in (0, CREW):
        threat = fears(2 * worth(price(walls(him, m))))  # so little that the wall alone is enough
        work = due(him, ring.laid(m, moat=beside), threat, crew=crew)
        assert work.lay and work.men == 0


def test_it_saves_no_more_than_comes_in_while_it_holds_an_army_up():
    m, him = planned()
    enough = worth(price(walls(him, m))) / mason.HOLDS["wall"]
    assert due(him, m, fears(99999, income=enough * 0.99)).lay == []
    assert due(him, m, fears(99999, income=enough * 1.01)).lay


def test_against_an_enemy_who_is_about_to_fall_no_ring_pays():
    m, him = planned()
    half = mason.PAYS_BACK / 2  # gold saved for so long brings half of itself
    least = worth(price(walls(him, m)), half)
    assert least > 1.9 * worth(price(walls(him, m)))
    assert due(him, m, fears(least * 0.99, lasts=half)).lay == []
    assert due(him, m, fears(least * 1.01, lasts=half)).lay


def test_a_moat_is_due_against_assassins_and_the_more_there_is_to_save_the_more_dig():
    m, him = planned()
    work = due(him, m, fears(climbers=3000), crew=0, more=200)
    low = set(him.missing(m)["low"])
    assert {"gate", "bridge"} <= kinds(work.lay) and low.isdisjoint(work.lay)
    more = due(him, m, fears(climbers=6000), crew=0, more=200)
    assert 0 < work.men < more.men < 200
    assert due(him, m, fears(climbers=6000), crew=0, more=30).men == 30  # nobody else can come
    assert due(him, m, fears(climbers=6000), crew=0).men == 0
    # and no more than find room on it
    crowd = due(him, m, fears(climbers=10**9), more=10**4).men
    assert crowd == ring.CROWD * len(him.undug(m)[1])


def test_what_raids_cost_her_in_houses_makes_a_ring_worth_it_too():
    m, him = planned()
    left = mason.PAYS_BACK - mason.DIG  # each of her crew digs one tile beside the bridge first
    cost, raids = price(walls(him, m)) / left, fears()._replace
    assert due(him, m, raids(burnt=0.98 * cost)).lay == []
    work = due(him, m, raids(burnt=1.02 * cost))
    assert work.lay == walls(him, m)
    assert work.gain == pytest.approx(0.02 * cost * left)
    # who tears her houses down by hand comes over a wall: only the moat behind it keeps him out
    assert "moat" not in kinds(due(him, m, raids(torn=1.0)).lay)
    dug = due(him, m, raids(torn=50.0), more=200)
    assert dug.gain > 0 and dug.men > CREW


def test_fire_and_hands_are_reckoned_with_from_when_the_ring_is_shut_and_once_only():
    threat = fears(300, 100, lasts=1000)._replace(burnt=2.0, torn=1.0)
    both = mason.rent(400, 600) + 3 * 600
    assert mason.saves(threat, after=400) == pytest.approx(both)
    assert mason.saves(threat, climbers=False, after=400) == pytest.approx(
        mason.rent(300, 600) + 2 * 600
    )
    assert mason.saves(threat, False, False) == 0 == mason.saves(threat, after=1200)


def test_so_many_dig_that_one_more_or_one_less_would_bring_her_less():
    m, him = planned()
    row = len(him.undug(m)[1])

    def brings(men):
        return mason.rent(3000, mason.PAYS_BACK - mason.DIG * row / men) - SLAVE * men

    best = due(him, m, fears(climbers=3000), crew=0, more=200).men
    assert brings(best) >= max(brings(best - 1), brings(best + 1))


def test_those_who_stand_about_dig_for_nothing():
    m, him = planned()
    row = len(him.undug(m)[1])
    fee = price([p for name in ("gate", "bridge", "back") for p in him.missing(m)[name]])
    dug = mason.DIG * row / 40  # forty dig it in that time
    enough = (fee + 100) / mason.rent(1, mason.PAYS_BACK - dug)
    assert due(him, m, fears(climbers=enough), crew=40).men == 40
    assert due(him, m, fears(climbers=enough), crew=0, more=40).men == 0  # they would cost 200 gold


def test_wall_and_moat_do_not_save_the_same_gold_twice():
    m, him = planned()
    low, much = set(him.missing(m)["low"]), 40 * price(walls(him, m))
    # either of them alone holds an army up until her men are paid: the wall does it for less
    work = due(him, m, fears(much), crew=400)
    assert work.lay == walls(him, m) and work.men == 400
    # with less coming in each of them adds to the other
    both = due(him, m, fears(much, income=much / 9999), crew=400)
    second = him.missing(m)["second"]
    assert (
        low <= set(both.lay)
        and len(both.lay) == len(set(both.lay))
        and set(second) <= set(both.lay)
    )
    assert both.gain > due(him, m, fears(much, income=much / 9999), crew=8).gain


def test_what_she_lacks_is_bought_when_the_ring_is_worth_that_price_too():
    m, him = planned()
    parts = walls(him, m)
    needs, dear = mason.takes(parts), price(parts, BUYS)
    cheap = due(him, m, fears(worth((price(parts) + dear) / 2)), POOR)
    assert cheap.lay == parts and cheap.lack == {STONE: 0, WOOD: 0} and cheap.keep == needs
    assert due(him, m, fears(worth(dear * 1.1)), POOR).lack == pytest.approx(needs)
    half = {ware: n / 2 for ware, n in needs.items()}
    assert due(him, m, fears(worth(dear * 1.1)), half).lack == pytest.approx(half)
    # nor what the market does not sell - unless she has enough of that
    closed = {STONE: None, WOOD: 4}
    assert due(him, m, fears(worth(dear * 1.1)), POOR, buys=closed).lack[STONE] == 0
    no_wood, has = {STONE: 14, WOOD: None}, {STONE: 0, WOOD: 1000}
    assert due(him, m, fears(worth(dear * 1.1)), has, buys=no_wood).lack == {
        STONE: pytest.approx(needs[STONE]),
        WOOD: 0,
    }


def test_the_wall_right_before_the_second_one_belongs_to_both():
    """In the south the ground is stony: no moat can be dug there, so a second wall stands behind the first."""
    m, found = land.plan(land.meadow(q=(0, 34, 60, 60)))
    him = mason.Mason()
    him.ring, m = found, ring.laid(m)
    parts, before = him.missing(m), ring.around(found.second, 1)
    assert parts["low"] and parts["back"] and parts["second"]
    for name in ("low", "back"):
        for part in parts[name]:
            touches = not before.isdisjoint(map(cell, ring.course(part.start, part.end)))
            assert touches == (name == "back")
    # against assassins alone the rest of the low wall is not needed
    work = due(him, m, fears(climbers=10**6), more=200)
    assert set(parts["back"]) | set(parts["second"]) <= set(work.lay)
    assert set(parts["low"]).isdisjoint(work.lay)


def test_a_moat_with_its_first_row_only_is_not_closed_and_men_are_raised_for_the_second():
    """Until 02.01.2027 the second row was left to who stood about, and where nobody did it was never dug."""
    m, him = planned()
    m = land.finished(m, him.ring)
    m = ring.laid(m, moat=him.ring.first | him.ring.gate.beside())
    _beside, row, water = him.undug(m)
    assert row and row < water
    assert all(any(c + off in him.ring.first for off in land.ring.OFF) for c in row)
    work = due(him, m, fears(climbers=3000), crew=0, more=60)
    assert work.men > 0 and work.gain > 0


def test_behind_the_rows_that_close_the_moat_only_those_dig_who_have_nothing_better_to_do():
    m, him = planned()
    m = land.finished(m, him.ring)
    m = ring.laid(m, moat=him.undug(m)[1])
    _beside, row, water = him.undug(m)
    assert not row and water
    work = due(him, m, fears(climbers=3000), crew=7, more=60)
    assert (work.lay, work.men) == ([], 7)
    done = due(him, land.moated(m, him.ring), fears(climbers=3000), crew=7, more=60)
    assert (done.lay, done.men, done.gain) == ([], 0, 0)


# --- what is ordered ---


def test_only_what_her_stone_pays_for_is_ordered_and_the_gate_first():
    m, him = planned()
    work = due(him, m, fears(99999))
    assert him.orders(work, POOR) == [] and not him.begun
    first = him.orders(work, {STONE: ring.GATE_STONE, WOOD: 0})
    assert [part.kind for part in first] == ["gate"] and him.begun
    wooden = him.orders(work, {STONE: ring.GATE_STONE, WOOD: ring.BRIDGE_WOOD})
    assert [part.kind for part in wooden] == ["gate", "bridge"]
    # a bridge is worth nothing before its gate
    assert him.orders(work, {STONE: ring.GATE_STONE - 1, WOOD: ring.BRIDGE_WOOD}) == []
    assert him.orders(work, RICH) == work.lay


def test_a_part_the_game_does_not_take_is_ordered_tile_by_tile_and_then_its_tile_is_left_out():
    m, him = planned()
    work = due(him, m, fears(99999))
    walls_due = [part for part in work.lay if part.kind == "wall"]
    long = max(walls_due, key=lambda part: part.tiles)
    only = work._replace(lay=[long])
    for _look in range(mason.REFUSED):
        assert him.orders(only, RICH) == [long]
    single = him.orders(only, RICH)
    assert [part.start for part in single] == list(ring.course(long.start, long.end))
    assert {part.tiles for part in single} == {1}
    assert sum(part.stone for part in single) == pytest.approx(long.stone)
    # all of them but one stand at the next look
    last = work._replace(lay=[single[0]])
    for _look in range(mason.REFUSED):
        assert him.orders(last, RICH) == [single[0]]
    assert cell(long.start) in him.ring.line
    assert him.orders(last, RICH) == [] and cell(long.start) not in him.ring.line


def test_what_stood_at_one_look_begins_to_count_anew():
    m, him = planned()
    work = due(him, m, fears(99999))
    long = max((part for part in work.lay if part.kind == "wall"), key=lambda part: part.tiles)
    only, none = work._replace(lay=[long]), work._replace(lay=[])
    for _look in range(mason.REFUSED):
        him.orders(only, RICH)
    him.orders(none, RICH)
    assert him.orders(only, RICH) == [long]


def test_where_an_enemy_stands_nothing_is_ordered_and_it_counts_as_no_refusal():
    m, him = planned()
    work = due(him, m, fears(99999))
    gate, *_rest = work.lay
    for _look in range(mason.REFUSED + 2):
        found = him.orders(work, RICH, lambda tile: tile == gate.start)
        assert found == work.lay[1:] or gate not in found
    assert gate in him.orders(work, RICH)
    # one end of a wall is enough
    wall = max((part for part in work.lay if part.kind == "wall"), key=lambda part: part.tiles)
    only = work._replace(lay=[wall])
    for end in (wall.start, wall.end):
        assert him.orders(only, RICH, lambda tile, end=end: tile == end) == []
    assert him.orders(only, RICH) == [wall]


# --- the moat ---


def test_how_far_it_is_to_the_nearest_tile_that_is_marked():
    m, him = planned()
    assert him.far(m, land.spot(30, 30)) == 0, "nothing is marked yet"
    him.strokes(m, 6)
    marked = [ring.tile_of(c) for c in him.ring.strip if m.logic[c] & ring.PLANNED]
    far = him.far(m, land.spot(30, 30))
    assert far == min(ring.ways.apart(land.spot(30, 30), tile) for tile in marked) > 0
    assert him.far(m, marked[0]) == 0


def test_a_marked_tile_can_be_dug_at_once_and_one_without_a_mark_at_the_next_looks_is_left_out():
    m, him = planned()
    ground = ring.laid(m)
    strokes = him.strokes(m, 6)
    marked = [c for c in him.ring.strip if m.logic[c] & ring.PLANNED]
    assert strokes and marked and him.begun
    ((tile, who),) = him.spades(m, {61: land.spot(30, 12)}, []).items()
    assert who == [61] and cell(tile) in marked
    assert him.spades(m, {}, []) == {}
    # the game has taken all of them but one, look after look
    refused = next(c for c in marked if c in him.ring.first)
    for _look in range(mason.REFUSED):
        assert refused in him.ring.strip
        seen = ring.laid(ground)
        for c in set(marked) - {refused}:
            seen.logic[c] |= ring.PLANNED
        him.strokes(seen, 6)
    assert refused not in him.ring.strip and refused not in him.ring.first
    assert set(marked) - {refused} <= him.ring.strip


def test_with_nobody_to_dig_no_ground_is_marked():
    m, him = planned()
    assert him.strokes(m, 0) == [] and not him.begun


# --- whether it is closed ---


def test_a_wall_all_around_holds_who_walks_and_only_a_moat_holds_assassins_too():
    m, him = planned()
    assert (him.look(100, m), him.holds, him.looked) == (False, 0, 100)
    walled = land.finished(m, him.ring, ("wall", "gate", "bridge", "moat"))
    assert (him.look(500, walled), him.holds) == (False, mason.HOLDS["wall"])
    everything = land.moated(land.finished(m, him.ring), him.ring)
    assert (him.look(900, everything), him.holds) == (True, sum(mason.HOLDS.values()))
    # a hole in both
    hole = ring.laid(everything)
    land.lay(hole, dict.fromkeys(map(ring.tile_of, him.ring.strip | set(him.ring.line)), GRASS))
    assert (him.look(1300, hole), him.holds) == (False, 0)


def test_a_moat_alone_holds_an_army_up_for_as_long_as_digging_across_takes():
    m, him = planned()
    built = land.finished(m, him.ring, ("gate", "bridge", "moat", "second"))
    back = him.missing(built)["back"]
    built = land.ordered(built, him.ring, back) if back else built
    shut = him.look(100, land.moated(built, him.ring))
    assert (shut, him.holds) == (True, mason.HOLDS["moat"])


def test_where_the_second_wall_is_missing_the_moat_holds_nobody_up_yet():
    m, found = land.plan(land.meadow(q=(0, 34, 60, 60)))
    him = mason.Mason()
    him.ring = found
    walled = land.moated(land.finished(m, found, ("gate", "bridge", "wall", "moat")), found)
    assert (him.look(100, walled), him.holds) == (False, mason.HOLDS["wall"])
    both = land.moated(land.finished(m, found), found)
    assert (him.look(500, both), him.holds) == (True, sum(mason.HOLDS.values()))


def test_an_assassin_who_came_in_before_it_closed_is_reckoned_with_for_a_while():
    m, him = planned()
    everything = land.moated(land.finished(m, him.ring), him.ring)
    assert not him.safe(900)
    him.look(900, everything)
    him.look(1300, everything)
    assert not him.safe(899 + mason.INSIDE) and him.safe(900 + mason.INSIDE)
    # with a gap in it nobody is safe, and it counts anew from the tick on which it is closed again
    him.look(5000, m)
    assert not him.safe(5000)
    him.look(5400, everything)
    assert not him.safe(5400 + mason.INSIDE - 1) and him.safe(5400 + mason.INSIDE)


# --- the plan ---


def on_the_meadow(him, monkeypatch, mates=(), foe=(30, 58), drawing=None, house=(28, 25, 4)):
    """Plans her ring on the meadow, where the game lets her build 20 tiles from her door."""
    m, _marks = land.board(drawing or land.meadow())
    monkeypatch.setattr(ring, "REACH", {ring.SIZE: 20})
    x, y, side = house
    him.plan(
        m, DOOR, [(*land.spot(x, y), side)], land.HER, {land.HER}, [land.spot(*foe)], (), mates
    )
    him._thread.join()
    return m


def test_a_plan_is_made_beside_her_looks_and_then_her_ring_is_there(monkeypatch):
    him = mason.Mason()
    assert not (him.asked or him.planning() or him.ready() or him.none)
    assert (him.holds, him.shut, him.looked) == (0, False, None)
    on_the_meadow(him, monkeypatch)
    assert him.asked and not him.planning()
    assert him.ready() and not him.none and him.trouble is None
    assert him.ready(), "it stays there, however often she asks"
    # its gate looks to the south, where her enemy is
    assert him.ring.gate.bridge and him.ring.gate.front[1] > DOOR[1]
    (left, right), (top, bottom) = him.sides()
    tiles = [ring.tile_of(c) for c in him.ring.taken]
    assert (left, right) == (min(x for x, _ in tiles) - 2, max(x for x, _ in tiles) + 2)
    assert (top, bottom) == (min(y for _, y in tiles) - 2, max(y for _, y in tiles) + 2)


def test_the_ring_she_had_begun_before_a_restart_is_planned_with_its_old_gate(monkeypatch):
    first = mason.Mason()
    on_the_meadow(first, monkeypatch)
    assert first.ready()
    gate = first.ring.gate
    again = mason.Mason((gate.front, gate.out, gate.bridge))
    assert again.begun
    on_the_meadow(again, monkeypatch, foe=(30, 2))  # the nearest gate would look to the north now
    assert again.ready() and again.ring.gate == gate


@pytest.mark.parametrize("what", ["no ring", "no gate", "goes wrong"])
def test_without_a_gate_or_after_a_mistake_she_plays_on_without_a_ring(what, monkeypatch):
    him, (_m, whole) = mason.Mason(), land.usual()
    bare = copy.copy(whole)
    bare.gate = None

    def plans(*_some):
        if what == "goes wrong":
            raise KeyError("a tile")
        return None if what == "no ring" else bare

    monkeypatch.setattr(ring, "plan", plans)
    on_the_meadow(him, monkeypatch)
    assert not him.ready() and him.none and him.ring is None
    assert him.trouble == ("KeyError: 'a tile'" if what == "goes wrong" else None)


def test_a_plan_worked_out_by_a_python_of_its_own_is_the_same():
    m, foe = ring.laid(land.board(land.meadow())[0]), land.spot(30, 58)
    told = m, DOOR, [(*land.spot(28, 25), 4)], land.HER, [land.HER], [foe], set(), None, []
    here, there = mason.planned(*told), mason.aside(*told)
    assert there.line == here.line and there.strip == here.strip
    assert type(there.built) is mason.ways.Ways and there.built.logic == here.built.logic
    assert [part.kind for part in there.parts(m)] == [part.kind for part in here.parts(m)]


def test_what_goes_wrong_in_a_python_of_its_own_is_told_as_a_mistake():
    him = mason.Mason(reckon=mason.aside)
    him.plan(land.board(land.meadow())[0], None, [], land.HER, [land.HER], [], set())
    him._thread.join()
    assert not him.ready() and him.none and him.trouble.startswith("RuntimeError: TypeError")


def test_a_ring_that_shuts_a_mate_off_from_her_enemy_is_not_built(monkeypatch):
    # a pass from north to south, her castle in the middle of it, her mate in the north, the enemy in the south
    drawing = land.land(D=(30, 30), **{"~1": (0, 0, 21, 60), "~2": (39, 0, 60, 60)})
    him = mason.Mason()
    on_the_meadow(him, monkeypatch, [land.spot(30, 2)], drawing=drawing, house=(28, 26, 4))
    alone = mason.Mason()
    on_the_meadow(alone, monkeypatch, drawing=drawing, house=(28, 26, 4))
    assert alone.ready() and not him.ready() and him.none and him.trouble is None
    # on an open meadow he walks around it
    beside = mason.Mason()
    on_the_meadow(beside, monkeypatch, [land.spot(30, 2)])
    assert beside.ready()


def test_before_anything_is_ordered_a_ring_is_planned_anew_when_her_town_has_outgrown_it():
    _m, him = planned()
    inside, outside = (*land.spot(28, 25), 4), (*land.spot(2, 2), 4)
    assert not him.outgrown([inside]) and him.outgrown([inside, outside])
    him.ring.left_out = [outside]  # there is no room for it
    assert not him.outgrown([inside, outside])
    him.ring.left_out, him.begun = [], True
    assert not him.outgrown([inside, outside])


def test_what_is_at_stake_with_her_lord_counts_for_as_long_as_the_ring_is_closed():
    risk = mason.Threat(0, 0, mason.PAYS_BACK, EARNS, lord=1000.0)
    assert mason.saves(risk) == 1000 and mason.saves(risk, climbers=False) == 0
    assert mason.saves(risk, after=mason.PAYS_BACK / 4) == 750
    assert mason.saves(risk, after=mason.PAYS_BACK) == 0
    soon = risk._replace(
        lasts=2000
    )  # the last enemy falls by then: what closes after that is for nothing
    assert mason.saves(soon, after=1000) == 500 and mason.saves(soon, after=3000) == 0
    assert mason.saves(risk._replace(lasts=0)) == 0


def small_ring(monkeypatch, house, gate=None):
    him = mason.Mason(gate)
    m, _marks = land.board(land.meadow())
    monkeypatch.setattr(ring, "REACH", {ring.SIZE: 20})
    him.plan(m, DOOR, [house], land.HER, {land.HER}, [land.spot(30, 58)], (), (), True)
    him._thread.join()
    assert him.ready(), him.trouble
    return m, him


def test_the_small_ring_goes_around_her_keep_and_not_across_a_house(monkeypatch):
    far = (*land.spot(46, 30), 4)
    _m, him = small_ring(monkeypatch, far)
    alone = him.ring
    assert ring.square(far[:2], far[2]).isdisjoint(
        alone.within | alone.taken
    )  # a house far off stays outside
    x, y = ring.tile_of(min(c for c in alone.line if ring.tile_of(c)[0] > DOOR[0]))
    _m, him = small_ring(monkeypatch, (x, y, 4))  # one where the wall would stand comes inside
    assert mason.crossed(him.ring, [(x, y, 4)]) == []
    assert ring.square((x, y), 4) <= him.ring.within
    assert not him.ring.leaks(him.ring.done) and not him.ring.climbs(him.ring.done)


def water_to_fill(found):
    """How many tiles of its moat lie on the way in that crosses fewest of them, past the bridge, when no wall of it stands."""
    bridge = found.gate.block(range(-1, found.gate.depth + 3), range(-3, 4))
    open_to = (found.strip | found.within | found.beyond | found.line.keys()) - bridge
    reached, crossed = set(found.beyond), 0
    while not (reached & found.within) - found.strip:
        edge, crossed = list(reached), crossed + 1
        reached |= {
            c + off for c in edge for off in land.ring.OFF if c + off in open_to & found.strip
        }
        edge = list(reached)
        while edge:  # over dry land everybody walks on
            c = edge.pop()
            dry = {c + off for off in land.ring.OFF} & open_to - found.strip - reached
            reached |= dry
            edge += dry
    return crossed


def test_whoever_fills_a_single_tile_of_the_small_moat_is_not_in_yet(monkeypatch):
    """In match 20270102T155848Z most of it was one tile wide: that one closed sooner than one as wide as ever. Here there is no room
    for the wide one."""
    plan = ring.plan
    monkeypatch.setattr(
        ring,
        "plan",
        lambda *told, **how: None if how["width"] == ring.WIDTH else plan(*told, **how),
    )
    _m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    assert water_to_fill(him.ring) >= 2  # source: the owner, 30.12.2026 and 02.01.2027


def test_a_small_ring_she_had_begun_is_kept_although_a_house_stands_on_its_ground_by_now(
    monkeypatch,
):
    _m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    begun = him.ring
    x, y = ring.tile_of(min(begun.strip - begun.gate.house()))
    house = (x, y, 4)
    assert mason.crossed(begun, [house])
    _m, again = small_ring(monkeypatch, house, tuple(begun.gate))
    assert again.ring.gate == begun.gate and mason.crossed(again.ring, [house])


def test_the_moat_of_the_small_ring_needs_no_low_wall_and_is_due_when_enough_is_at_stake(
    monkeypatch,
):
    m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    work = due(him, m, fears()._replace(lord=9000.0), more=20)
    first = him.at_first(m)
    assert set(first) == set(work.lay) and {"gate", "bridge"} <= kinds(first)
    assert him.missing(m)["low"] and set(him.missing(m)["low"]).isdisjoint(work.lay)
    assert work.men > CREW and work.gain > 0
    assert due(him, m, fears()._replace(lord=100.0)) == mason.Work(
        [], {STONE: 0, WOOD: 0}, {STONE: 0, WOOD: 0}, 0, 0.0
    )


def test_the_small_ring_is_due_against_an_army_without_a_single_assassin(monkeypatch):
    m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    army = fears()._replace(climbers=0, lord=0.0)
    saved = due(him, m, army._replace(walkers=10**5, income=1000.0), more=20)
    assert saved.gain > 0 and saved.men and saved.lay, "the gold that lies ready against it"
    assert due(him, m, army._replace(walkers=10**5, income=0.0), more=20).gain == 0
    assert due(him, m, army._replace(walkers=0, lord=9000.0), more=20).gain > 0


def test_a_ring_is_weighed_against_what_she_will_have_when_somebody_comes(monkeypatch):
    m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    today = fears()._replace(climbers=0, lord=100.0)
    assert not due(him, m, today, more=20).lay
    early = today._replace(tick=0)
    assert due(him, m, early, more=20).lay
    assert mason.had(-5) == mason.GREW[0][1] and mason.had(10**6) == mason.GREW[-1][1]
    (low, less), (high, more) = mason.GREW[1:3]
    assert mason.had((low + high) / 2) == (less + more) / 2
    # what is there today counts in full, and what comes to it from the middle of the time on
    half = mason.MONTH / 2
    assert mason.at_stake(early, 0, mason.MONTH) == pytest.approx(
        100 + mason.had(half) - mason.had(0)
    )
    # the later the ring is closed, the less it saves
    saved = [mason.saves(early, after=after) for after in (0, mason.PAYS_BACK / 2, mason.PAYS_BACK)]
    assert saved[0] > saved[1] > saved[2] == 0


def test_the_moat_around_her_keep_is_dug_as_fast_as_the_one_around_her_granary(monkeypatch):
    _m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    assert him.dug(10, 5) == 10 * mason.DIG_SMALL / 5
    assert him.dug(10, 5, 5) == him.dug(10, 5) + mason.COMES  # all of them have to come first
    assert him.dug(0, 5, 5) == 0
    him.small = False
    assert him.dug(10, 5, 5) == 10 * mason.DIG / 5


def test_a_small_ring_not_begun_is_planned_anew_when_a_house_has_come_to_stand_on_its_line(
    monkeypatch,
):
    _m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
    on_it = (*ring.tile_of(min(him.ring.line)), 4)
    assert him.takes(on_it[:2], 4)  # nothing of it stands yet, and nobody is to build there
    assert him.outgrown([on_it]) and not him.outgrown([(*land.spot(46, 30), 4)])
    him.begun = True
    assert not him.outgrown([on_it])


def test_the_ground_of_a_ring_she_has_begun_is_kept_free():
    _m, him = planned()
    on_it = ring.tile_of(min(him.ring.taken))
    assert not him.takes(on_it, 1)
    him.begun = True
    assert him.takes(on_it, 1) and not him.takes(land.spot(28, 25), 4)
    assert not mason.Mason(("gate", 0, True)).takes(on_it, 1)  # begun, but not planned again yet


def test_while_an_enemy_stands_near_a_tile_without_a_mark_says_nothing_about_the_ground(
    monkeypatch,
):
    for near, stays in ((lambda _tile: True, True), (lambda _tile: False, False)):
        m, him = small_ring(monkeypatch, (*land.spot(46, 30), 4))
        whole = set(him.ring.strip)
        for _look in range(3 * mason.REFUSED):
            him.strokes(m, 14, near)
            for c in whole:  # the game has taken none of them
                m.logic[c] &= ~ring.PLANNED
        assert (him.ring.strip == whole) == stays
