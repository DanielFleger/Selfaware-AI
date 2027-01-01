"""The towers inside her ring, as her starter plays them (ai/run.py, bastions): when she begins one, what she orders and buys for it,
and who goes up. Where one stands and when one gets up is tested in tests/test_brain_bastion.py; the ground is the meadow of
tests/test_brain_ring.py."""

from types import SimpleNamespace

import pytest
import test_brain_bastion as towers
import test_brain_ring as land
import test_rampart

run = test_rampart.run
army, W, EVERY = run.army, run.works, run.mason.EVERY
ring, bastion = run.bastion.ring, run.bastion
cell, spot = ring.cell, land.spot
TICK = 5000
STRIP = {cell(spot(x, 20)) for x in range(24, 37)}  # a moat north of her door
INSIDE = {cell(spot(x, y)) for x in range(20, 50) for y in range(22, 48)}


@pytest.fixture
def play(monkeypatch):
    """Her starter inside a ring she has begun, with more gold than she has a use for."""
    p, said, notes, bridge, _world, _locked = test_rampart.stand_in.seated()
    p.roads, p.home, p.settled, p.keep, p.idle = (
        test_rampart.Ground(),
        test_rampart.KEEP,
        True,
        {},
        True,
    )
    p.mason.ring = SimpleNamespace(within=INSIDE, strip=STRIP, taken=STRIP, marked=lambda m: set())
    p.mason.begun = True
    p.prices, p.buying = {W.STONE: 7, W.WOOD: 1}, {W.STONE: 14, W.WOOD: 4}
    monkeypatch.setattr(p, "promised", set)

    class Play:
        player, lines, notes_ = p, said, notes

        @staticmethod
        def look(tick=TICK, **more):
            seen = test_rampart.picture(**dict({"gold": 20000}, **more))
            before = len(bridge.sent)
            p.bastions({"tick": tick}, seen)
            return bridge.sent[before:]

        @staticmethod
        def raised(parts=("tower", "wall", "steps")):
            towers.raised(p.roads.map, p.towers.all[-1], parts, owner=p.slot)

    return Play


def built(sent):
    """What the game was asked for: (mapper, its first tile) each."""
    orders = [
        order for message in sent for order in (message if isinstance(message, list) else [message])
    ]
    found = []
    for order in orders:
        if "baue" in order:
            found.append((order["baue"]["mapper"], (order["baue"]["x"], order["baue"]["y"])))
        elif "spielbefehl" in order and order["spielbefehl"]["nr"] == 25:
            x, y, _x, _y, mapper, _tiles = order["spielbefehl"]["werte"]
            found.append((mapper, (x, y)))
    return found


def test_she_begins_a_tower_while_gold_lies_idle_and_says_what_for(play):
    sent = built(play.look())
    one = play.player.towers.all[0]
    assert sent == [(bastion.MAPPER, one.corner), (ring.HIGH_WALL, one.wall)]
    assert "baut einen Turm" in play.lines[-1] and "Zweck:" in play.lines[-1]
    assert play.player.tower_posts == []


@pytest.mark.parametrize("why", ["no idle gold", "no ring begun", "stopped", "blind"])
def test_she_begins_none_without_idle_gold_or_a_ring(why, play):
    p = play.player
    p.idle, p.mason.begun, p.stopped = (
        why != "no idle gold",
        why != "no ring begun",
        why == "stopped",
    )
    assert built(play.look(blind=why == "blind")) == []


def test_the_stairs_come_when_the_wall_stands_and_the_archers_when_one_gets_up(play):
    play.look()
    play.raised(["tower", "wall"])
    one = play.player.towers.all[0]
    assert built(play.look(TICK + EVERY)) == [(bastion.STAIRS, one.steps[0])]
    assert play.player.tower_posts == []
    play.raised(["steps"])
    play.look(TICK + 2 * EVERY)
    assert play.player.tower_posts[: bastion.CREW] == one.posts()
    assert any("steht, mit Mauerstück und Treppe" in line for line in play.lines)


def test_between_two_looks_at_her_towers_passes_as_long_as_between_two_at_her_ring(play):
    play.look()
    assert built(play.look(TICK + EVERY - 1)) == []
    assert built(play.look(TICK + EVERY)) != []


def test_one_after_the_other_and_no_more_than_her_moat_needs(play):
    play.look()
    for n in range(1, 12):
        standing = len(play.player.towers.all)
        play.raised()
        play.look(TICK + n * EVERY)
        assert len(play.player.towers.all) <= standing + 1
    assert play.player.towers.bare([spot(x, 20) for x in range(24, 37)]) == []
    assert sum("Für weitere Türme" in line for line in play.lines) == 1


def test_what_is_shot_down_comes_again_even_when_her_gold_is_needed(play):
    play.look()
    play.raised()
    play.look(TICK + EVERY)
    play.player.idle = False
    one = play.player.towers.all[0]
    land.lay(play.player.roads.map, {one.wall: (0x8000, 8)})
    assert built(play.look(TICK + EVERY + run.mason.MONTH)) == [(ring.HIGH_WALL, one.wall)]
    assert play.player.tower_posts == []


def test_stone_she_does_not_have_is_bought_for_it(play, monkeypatch):
    bought = []
    monkeypatch.setattr(
        play.player.hands, "buy", lambda ware, lots: bought.append((ware, lots)) or lots
    )
    assert built(play.look(stone=0, goods={W.STONE: 0})) == []
    assert bought == [(W.STONE, 4)]
    assert "für einen Turm" in play.lines[-1]


def test_the_stone_for_her_next_tower_is_not_sold(play):
    p = play.player
    assert p.tower_stone() == 0, "she has looked for no place yet"
    play.look(stone=0, goods={W.STONE: 0})
    assert p.tower_stone() == 18, "a tower, a tile of wall and five of stairs"
    play.raised()
    play.look(TICK + EVERY)
    p.towers.next = []
    assert p.tower_stone() == (0 if len(p.towers.all) == len(p.towers.done) else 18)
    p.towers.done = {one.corner for one in p.towers.all}
    assert p.tower_stone() == 0


def test_nothing_is_ordered_where_an_enemy_stands(play):
    play.look()
    one = play.player.towers.all[0]
    foe = {99: one.corner}
    assert (bastion.MAPPER, one.corner) not in built(play.look(TICK + EVERY, hostile=foe))


def test_no_house_of_hers_goes_onto_its_ground_from_the_plan_of_the_ring_on(play):
    p = play.player
    p.mason.begun = False
    assert built(play.look()) == [] and p.towers.all == []
    kept = list(p.towers.next)
    assert kept and not any(p.allowed(run.growth.HUT)(one.corner) for one in kept)
    p.mason.begun = True
    assert built(play.look(TICK + 1))[0] == (bastion.MAPPER, kept[0].corner)
    assert not p.allowed(run.growth.HUT)(kept[0].corner)


def test_with_another_ring_her_towers_are_planned_anew(play):
    p = play.player
    p.mason.begun = False
    play.look()
    before = p.towers.next
    south = {cell(spot(x, 50)) for x in range(24, 37)}
    p.mason.ring = SimpleNamespace(within=INSIDE, strip=south, taken=south)
    play.look(TICK + 1)
    assert p.towers.next and p.towers.next != before


def test_a_part_waits_until_nobody_stands_on_its_ground(play):
    """In probe 2 the game dropped every part on whose ground somebody stood, and she gave up four of five towers"""
    play.look()
    play.raised(["tower", "wall"])
    one = play.player.towers.all[0]
    assert built(play.look(TICK + EVERY, stood={one.steps[2]})) == []
    for later in range(1, 9):  # she looks at every view, not at every fourth of a hundred ticks
        assert built(play.look(TICK + EVERY + later, stood={one.steps[4]})) == []
    assert built(play.look(TICK + EVERY + 9, stood={one.foot})) == [(bastion.STAIRS, one.steps[0])]
    assert built(play.look(TICK + EVERY + 10)) == [], "once is enough"


def test_a_place_on_which_somebody_always_stands_is_given_up_in_the_end(play):
    play.look()
    play.raised(["tower", "wall"])
    one = play.player.towers.all[0]
    for n in range(1, bastion.REFUSED + 2):
        assert one in play.player.towers.all
        play.look(TICK + n * EVERY, stood={one.steps[2]})
    assert one not in play.player.towers.all
    assert any("kommt die Treppe seit" in line for line in play.lines)


def test_she_begins_where_nobody_stands(play):
    p = play.player
    p.mason.begun = False
    play.look()
    best = p.towers.next[0]
    p.mason.begun = True
    play.look(TICK + 1, stood={best.middle})
    assert p.towers.all and best.middle not in map(ring.tile_of, p.towers.all[0].cells())
    # nowhere is room: she waits, and the places stay kept from her houses
    play.player.towers.all, play.player.towers.next = [], [best]
    assert (
        built(play.look(TICK + 1 + EVERY, stood={spot(x, y) for x in range(60) for y in range(60)}))
        == []
    )
    assert p.towers.next and not any("Für weitere Türme" in line for line in play.lines)


def test_whoever_of_hers_stands_on_the_ground_of_a_tower_goes_aside(play):
    p = play.player
    play.look()
    one = p.towers.all[0]
    seen = test_rampart.picture(
        idle=[5], kinds={5: army.ARAB_ARCHER}, positions={5: one.steps[1]}, threats={}
    )
    (order,) = p.off_the_moat([], seen)
    assert (order["units"], order["because"]["reason"]) == ([5], "clears_site")
    assert cell(order["to"]) not in one.cells()
    p.towers.done.add(one.corner)
    assert p.off_the_moat([], seen) == []


def test_the_ground_of_all_her_towers_is_read_anew(play, monkeypatch):
    """After a restart her ring is the piece beside its gate. In probe 2 a wall of a tower beyond it stood for 1,200 ticks and she
    did not see it (belege/2026-12-31_augen/probe2d_samurai.txt)"""
    p, read = play.player, []
    play.look()
    monkeypatch.setattr(p.mason, "sides", lambda: [(100, 104), (100, 104)])
    monkeypatch.setattr(p, "ground_anew", lambda tick, sides: read.append(sides) or p.roads.map)
    play.look(TICK + EVERY)
    for c in p.towers.all[0].cells():
        assert all(
            low < at < high for at, (low, high) in zip(ring.tile_of(c), read[0], strict=True)
        )
    assert all(low <= 100 and high >= 104 for low, high in read[0])
