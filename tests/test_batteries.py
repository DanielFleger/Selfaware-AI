"""Her ballistas on large towers, as her starter plays them (ai/run.py, ballistas), and where such a tower stands (ai/brain/battery.py).
What the game does with these orders was seen in it on 01.01.2027 (head of battery.py); here it is replaced by a stand-in."""

from types import SimpleNamespace

import pytest
import test_brain_bastion as towers
import test_brain_ring as land
import test_rampart

run = test_rampart.run
battery, bastion, mason = run.battery, run.bastion, run.mason
ring, cell, spot = battery.ring, battery.cell, land.spot
TICK, GUILD = 5000, 24
DOOR = (test_rampart.KEEP[0] + 3, test_rampart.KEEP[1] + 7)


@pytest.fixture
def play(monkeypatch):
    """Her starter after her opening, with an engineers' guild and more gold than she has a use for."""
    p, said, _notes, _bridge, _world, _locked = test_rampart.stand_in.seated()
    guild = {"b": 5, "h": 5, "mapper": 88, "laufzeit": GUILD, "name": "Ingenieursgilde"}
    p.table = {**p.table, battery.GUILD: guild}
    p.roads, p.home, p.settled, p.keep, p.idle = (
        test_rampart.Ground(),
        test_rampart.KEEP,
        True,
        {},
        True,
    )
    p.prices, p.buying = (
        {run.works.STONE: 7, run.works.WOOD: 1},
        {run.works.STONE: 14, run.works.WOOD: 4},
    )
    done = []
    monkeypatch.setattr(p, "promised", set)
    monkeypatch.setattr(p, "ground_anew", lambda tick, sides: p.roads.map)
    p.hands = SimpleNamespace(
        masonry=lambda parts: (
            done.append(("lay", [(q.mapper, q.start) for q in parts])) or len(parts)
        ),
        onto_tower=lambda tile, height, engine: done.append(("engine", tile, height, engine)) or 1,
        order=lambda orders: done.append(("order", orders)),
        recruit=lambda kind, number: done.append(("recruit", kind, number)) or number,
        look=lambda units, fields: (TICK, {nr: {f: play_.crew for f in fields} for nr in units}),
        place=lambda entry, around, **how: (160, 160),
        build=lambda entry, place: done.append(("build", entry["mapper"], place)) or True,
        buy=lambda ware, lots=1: done.append(("buy", ware, lots)) or lots,
    )

    class play_:  # noqa: N801
        player, lines, crew = p, said, 0

        @staticmethod
        def look(tick=TICK, **more):
            buildings = {GUILD: 1, run.economy.MARKET_TYPE: 1}
            base = {
                "gold": 20000,
                "stone": 200,
                "wood": 100,
                "buildings": buildings,
                "idle_peasants": 9,
            }
            base["machines"] = {}
            done.clear()
            p.ballistas({"tick": tick}, test_rampart.picture(**{**base, **more}))
            return list(done)

        @staticmethod
        def raised(parts=("tower", "wall", "steps")):
            large(p.roads.map, p.batteries.all[-1], parts, p.slot)

    return play_


def large(m, one, parts, owner):
    """Such a tower on the map, as the game's own map showed it on 01.01.2027."""
    towers.raised(m, one, [part for part in parts if part != "tower"], owner=owner)
    if "tower" in parts:
        number = 40 + one.corner[0] + 200 * one.corner[1]
        land.lay(m, {ring.tile_of(c): (0x8000, towers.TOP) for c in one.tower()})
        before = getattr(m, "larges", [])
        at = one.corner[0] - land.LEFT, one.corner[1] - land.TOP
        m.larges = [*before, (number, owner, one.kind, at)]
        land.houses(m, *m.larges)


def test_she_builds_the_guild_first_and_only_once_in_a_while(play):
    bare = {"buildings": {run.economy.MARKET_TYPE: 1}}
    assert play.look(**bare) == [("build", 88, (160, 160))]
    assert play.look(TICK + 50, **bare) == [], "the one she has ordered is on its way"
    assert play.look(TICK + mason.EVERY, **bare) == [("build", 88, (160, 160))]


def test_without_gold_to_spare_she_begins_nothing(play):
    play.player.idle = False
    assert play.look() == [] and not play.player.batteries.all


def test_the_tower_its_wall_the_stairs_the_engine_and_its_crew_one_after_the_other(play):
    (verb, parts), *_ = play.look()
    one = play.player.batteries.all[0]
    assert one.kind == bastion.SQUARE
    assert (verb, parts) == ("lay", [(113, one.corner), (ring.HIGH_WALL, one.wall)])
    play.raised(("tower", "wall"))
    assert play.look(TICK + 50) == [("lay", [(bastion.STAIRS, one.steps[0])])]
    play.raised(("steps",))
    x, y = one.corner
    top = (x + 2, y + 2)
    sent = play.look(TICK + 100)
    assert [s for s in sent if s[0] == "engine"] == [
        ("engine", top, play.player.roads.map.height[cell(top)], battery.BALLISTA)
    ]
    there = {"machines": {7: (battery.BALLISTA, top)}}
    sent = play.look(TICK + 150, **there)
    assert ("recruit", bastion.ENGINEER, 2) in sent and not [s for s in sent if s[0] == "engine"]
    assert not [s for s in play.look(TICK + 180, **there) if s[0] == "recruit"], (
        "they are on their way"
    )
    men = {8: (bastion.ENGINEER, (150, 150)), 9: (bastion.ENGINEER, (150, 151))}
    there = {"machines": {7: (battery.BALLISTA, top), **men}}
    sent = play.look(TICK + 200, **there)
    assert ("order", [([8, 9], "man", 7)]) in sent and not [s for s in sent if s[0] == "recruit"]
    again = play.look(TICK + 220, **there)
    assert not [s for s in again if s[0] == "order"], "they are on their way"
    play.crew = 2
    sent = play.look(TICK + 250, **there)
    assert not [s for s in sent if s[0] in ("order", "recruit")]
    assert any("ist besetzt" in line for line in play.lines)


def test_nobody_is_sent_up_to_an_engine_that_has_its_crew():
    men = {nr: (bastion.ENGINEER, (150, nr)) for nr in (8, 9)}
    for lacks, go in (({7: 2}, [(7, [8, 9])]), ({7: 1}, [(7, [8, 9])]), ({7: 0}, [])):
        assert battery.Batteries(2).unmanned({(1, 1): 7}, lacks, men)[0] == go, lacks


def test_who_fell_out_of_the_crew_is_raised_again(play):
    play.look()
    play.raised()
    x, y = play.player.batteries.all[0].corner
    there = {
        "machines": {7: (battery.BALLISTA, (x + 2, y + 2)), 8: (bastion.ENGINEER, (x + 1, y + 2))}
    }
    play.crew = 1
    assert ("recruit", bastion.ENGINEER, 1) in play.look(TICK + 50, **there)


def test_two_towers_and_no_third_one(play):
    for n in range(4):
        play.look(TICK + n * mason.EVERY)
        play.raised()
    assert len(play.player.batteries.all) == battery.NUMBER == 2
    one, two = play.player.batteries.all
    assert one.cells().isdisjoint(two.cells())


@pytest.mark.parametrize("side", (0, 2, 4, 6))
def test_the_wall_and_the_stairs_lie_outside_the_six_tiles(side):
    one = bastion.Bastion((100, 100), side, bastion.SQUARE)
    beside = [one.wall, *one.steps, one.foot]
    assert len(one.tower()) == 36 and not one.tower() & {cell(tile) for tile in beside}
    assert cell(one.wall) in ring.around(one.tower(), 1)
    assert all(bastion.ways.apart(a, b) == 1 for a, b in zip(beside, beside[1:], strict=False))


def test_as_near_to_her_keep_as_there_is_room(play):
    play.look()
    one = play.player.batteries.all[0]
    assert bastion.ways.apart(one.middle, test_rampart.KEEP) <= battery.AWAY


def test_nobody_is_laid_onto_a_site_somebody_stands_on(play):
    play.look()
    one = play.player.batteries.all[0]
    other = play.look(TICK + mason.EVERY, stood={one.corner})
    assert (113, one.corner) not in [q for s in other if s[0] == "lay" for q in s[1]]
    assert play.player.battery_waits
