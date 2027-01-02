"""ai/record/fates.py tells of every one of hers in a recorded match what he was to do, how he went, what came of it and what killed him, and
holds what he lost against a better way on the ground of that tick (ai/record/stage.py). Logic only: the track is written by hand in the eye's
own lines (test_eye_track.py holds those against its memory), the record by the real journal."""

import importlib.util
import math
from pathlib import Path

import pytest
from test_record import SEED, VIEW, journal

HERE = Path(__file__).parents[1] / "ai" / "record"


def load(name):
    spec = importlib.util.spec_from_file_location("ai_record_" + name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fates = load("fates")
ways, track = fates.ways, fates.track
HERS, HIS = 2, 1  # source: made up for these tests
PLACES = [{"place": HIS, "team": 1}, {"place": HERS, "team": 2}]
ASSASSIN, SLAVE, ARCHER, SWORDSMAN, FARM = (
    73,
    71,
    22,
    75,
    30,
)  # source: UnitType.hpp, BuildingType.hpp
FULL, ARROW = 15000, 1500  # source: ai/catalog/fight.json, an assassin
PACE = 16  # source: ai/brain/assassin.py
START, GOAL, POST = (170, 200), (230, 200), (200, 180)  # source: made up for these tests


def man(nr, kind, at, owner=HERS, health=FULL):
    return "n %d %d %d %d %d %d %d" % (nr, 1000 + nr, owner, kind, *at, health)


def walk(nr, begin, one, other):
    """He goes straight from one tile to the other, a step every PACE ticks."""
    step = [(there > here) - (there < here) for here, there in zip(one, other, strict=True)]
    way = track.STEPS.index(tuple(step))
    many = max(abs(there - here) for here, there in zip(one, other, strict=True))
    return {begin + PACE * n: ["s %d" % (nr * 8 + way)] for n in range(1, many + 1)}


def shot(nr, begin, down, shooter, one, other, kind=1):
    """Something flies from one tile to another and comes down at that tick."""
    return {
        begin: ["p %d %d %d %d %d %d %d %d %d" % (nr, 7000 + nr, HIS, kind, shooter, *one, *other)],
        down: ["q %d" % nr],
    }


def text_of(*parts, begin=100, until=3000):
    """The track out of {tick: [lines]}."""
    ticks = {}
    for part in parts:
        for tick, lines in part.items():
            ticks.setdefault(tick, []).extend(lines)
    ticks.setdefault(until, [])
    told = [
        "t %d\n%s" % (tick, "".join(line + "\n" for line in ticks[tick])) for tick in sorted(ticks)
    ]
    return "begin %d %d gold\n" % (SEED, begin) + "".join(told)


def ground(half=60, walls=()):
    """A square of plain ground around the middle of the map, in the eye's lines."""
    land, (x0, y0) = ways.Ways(), (200, 200)
    square = [(x, y) for x in range(x0 - half, x0 + half) for y in range(y0 - half, y0 + half)]
    for tile in square:
        land.logic[ways.cell(tile)] = ways.WALL if tile in walls else 0
        land.height[ways.cell(tile)] = 98 if tile in walls else 8
    tiles = [track.tile_of(number) for number in range(80400)]  # source: ai/eye/eye.lua TILES
    rows = [
        (land._link(ways.cell(t)), land.logic[ways.cell(t)], land.height[ways.cell(t)])
        for t in tiles
    ]
    piece, found = 1005, []  # source: ai/eye/eye.lua PIECE
    for at in range(0, len(rows), piece):
        steps, what, high = zip(*rows[at : at + piece], strict=True)
        found.append(
            "k %d %s %s %s"
            % (at, bytes(steps).hex(), "".join("%x," % one for one in what), bytes(high).hex())
        )
    return found


@pytest.fixture(scope="module")
def plain():
    return ground()


def intent(tick, units, reason, goal, **more):
    because = {"reason": reason, "place": HIS}
    return dict(
        {
            "tick": tick,
            "units": units,
            "mode": "strike",
            "because": because,
            "goal": goal,
            "then": [],
            "way": [],
        },
        **more,
    )


def told(folder, text, *intents, better=False):
    j = journal(folder)
    j.enter(VIEW, PLACES)
    j.note("event", tick=2, name="place_taken", place=HERS)
    if text:
        j.note("track", tick=99, text=text)
    for line in intents:
        j.note("intent", **line)
    j.close()
    match, lines = fates.fates(
        j.record.path if j.record else str(next(folder.glob("match_*z"))), better
    )
    return match, {line["unit"]: line for line in lines}


def hits(nr, ticks, by, place=HIS, loss=ARROW, had=FULL):
    """At each of these ticks he loses so much to this one of the enemy's."""
    return {
        tick: ["h %d %d %d %d 0 0" % (nr, max(0, had - loss * n), by, place)]
        for n, tick in enumerate(ticks, 1)
    }


def test_who_is_shot_on_his_way_has_his_order_his_way_and_the_archer_who_did_it(tmp_path):
    ticks = [300 + 10 * n for n in range(10)]
    arrows = [shot(10 + n, tick - 9, tick, 2, POST, (182, 200)) for n, tick in enumerate(ticks)]
    text = text_of(
        {
            100: [man(1, ASSASSIN, START), man(2, ARCHER, POST, HIS)],
            101: ["g 1 230 200", "a 1 101"],
        },
        walk(1, 101, START, (183, 200)),
        *arrows,
        hits(1, ticks, 2),
        {391: ["a 1 111"], 500: ["x 1"]},
    )
    way = [START, GOAL]
    match, lines = told(
        tmp_path,
        text,
        intent(
            101,
            [1],
            "strike_covers",
            {"to": GOAL},
            then=[{"building": 9}],
            way=way,
            costs=0,
            ticks=960,
        ),
    )
    line, task = lines[1], lines[1]["tasks"][0]
    assert match.exact and set(lines) == {1}, "the archer is not hers"
    assert (line["end"]["tick"], line["end"]["by"], line["end"]["proven"]) == (390, ["arrow"], True)
    assert line["end"]["striker"] == {"unit": 2, "kind": ARCHER, "tile": POST, "place": HIS}
    assert line["lost"] == {"arrow": FULL} and line["gone"] == 390
    assert (task["result"], task["ended"], task["came"], task["heard"]) == (
        "not reached",
        "fell",
        None,
        101,
    )
    assert (
        task["way"] == [list(tile) for tile in way]
        and task["then"] == [{"building": 9}]
        and task["costs"] == 0
    )
    assert (
        task["walked"] == (START, line["end"]["tile"]) == (START, (183, 200))
        and task["tiles"] == 13
    )
    assert task["does"] == {"walks": 289} and line["idle"] == 1


def test_what_a_blow_and_what_a_flame_took_is_told_apart_and_nobody_is_named_without_a_proof(
    tmp_path,
):
    text = text_of(
        {
            100: [
                man(1, ASSASSIN, START),
                man(2, SWORDSMAN, (171, 200), HIS),
                man(3, SLAVE, GOAL, health=600),
                man(4, SLAVE, (200, 230), health=600),
            ]
        },
        {
            200: ["h 1 14000 2 1 1 0"],
            210: ["f 230 200", "h 3 500 0 0 0 1"],
            211: ["h 3 0 0 0 0 2"],
            300: ["h 4 350 0 0 0 0"],
        },
        {400: ["f 170 200", "h 1 13900 2 1 0 1"]},
    )
    _, lines = told(tmp_path, text)
    # who struck him last still stands in his record when a flame burns him: the swordsman has gone nowhere, so this one stays his blow
    assert lines[1]["lost"] == {"blow": 1100} and lines[1]["end"] is None
    assert (
        lines[3]["lost"] == {"flame": 600}
        and lines[3]["end"]["by"] == ["flame"]
        and "striker" not in lines[3]["end"]
    )
    assert lines[4]["lost"] == {"open": 250}


def test_what_he_has_done_to_the_enemy_counts_with_its_gold_and_a_house_for_all_who_stood_at_it(
    tmp_path,
):
    text = text_of(
        {
            100: [
                man(1, ASSASSIN, START),
                man(3, ASSASSIN, (171, 201)),
                man(2, ARCHER, (171, 200), HIS, 2000),
            ]
        },
        {
            101: ["b 9 77 1 %d 172 198 100" % FARM],
            110: ["h 2 0 1 2 1 0", "a 1 107", "a 3 107"],
            150: ["d 9 40"],
            160: ["v 9"],
            170: ["a 1 1", "a 3 1"],
        },
    )
    _, lines = told(
        tmp_path,
        text,
        intent(101, [1, 3], "strike_house", {"building": 9}),
        intent(200, [1], "strike_waits", {"to": START}),
    )
    first, last = lines[1]["tasks"]
    assert (first["result"], first["ended"], first["to"]) == ("done", "new goal", 200)
    assert (first["dealt"], first["felled"], first["razed"]) == (2000, [ARCHER], [(FARM, 0.5)])
    assert first["took"] == round(fates.units.price(ARCHER) + fates.raid.WORTH[FARM] / 2)
    assert lines[3]["razed"] == [(FARM, 0.5)] and lines[3]["felled"] == []
    assert (last["result"], last["ended"], last["took"]) == ("done", "match over", 0)
    assert first["does"]["strikes"] == 60


def test_the_time_a_fighter_had_nothing_to_do_is_counted(tmp_path):
    text = text_of({100: [man(1, 1, START)], 150: [man(1, ASSASSIN, START)]}, until=1000)
    idle = {"tick": 700, "units": [1], "idle": True}
    _, lines = told(tmp_path, text, intent(200, [1], "strike_waits", {"to": START}), idle)
    assert lines[1]["was"] == [(100, 1, HERS), (150, ASSASSIN, HERS)]
    assert lines[1]["idle"] == (200 - 150) + (1001 - 700)


def test_there_was_a_way_around_the_archer_and_it_is_named(tmp_path, plain):
    text = text_of(
        {100: [man(1, ASSASSIN, START), man(2, ARCHER, POST, HIS), *plain]},
        walk(1, 101, START, GOAL),
        hits(1, [500, 520], 2),
    )
    _, lines = told(
        tmp_path,
        text,
        intent(101, [1], "strike_covers", {"to": GOAL}, way=[START, GOAL]),
        better=True,
    )
    march = lines[1]["tasks"][0]["better"]["marching"]
    assert (march["verdict"], march["best"], march["lost"]) == ("another way", 0, 2 * ARROW)
    assert march["his"] > 0 and march["best_tiles"] >= march["tiles"] == 60
    # and it keeps out of his sight: 28 tiles, source: ai/brain/cover.py SEEN
    assert min(math.dist(tile, POST) for tile in fates.book.between(march["way"])) >= 28


def test_where_every_way_costs_more_than_he_has_he_should_not_have_gone(tmp_path, plain):
    archers = [man(10 + n, ARCHER, (222 + n % 8, 190 + n // 8), HIS) for n in range(40)]
    text = text_of(
        {100: [man(1, ASSASSIN, START), *archers, *plain]},
        walk(1, 101, START, (200, 200)),
        hits(1, [500], 10),
    )
    _, lines = told(
        tmp_path,
        text,
        intent(101, [1], "strike_covers", {"to": GOAL}, way=[START, GOAL]),
        better=True,
    )
    march = lines[1]["tasks"][0]["better"]["marching"]
    assert march["verdict"] == "not to go at all" and march["best"] >= march["had"] == FULL


def test_who_was_shot_where_he_stood_has_the_nearest_tile_on_which_nobody_would_have_hit_him(
    tmp_path, plain
):
    here = (200, 204)
    text = text_of(
        {100: [man(1, ASSASSIN, here), man(2, ARCHER, POST, HIS), *plain]}, hits(1, [500, 520], 2)
    )
    _, lines = told(tmp_path, text, intent(101, [1], "strike_waits", {"to": here}), better=True)
    stood = lines[1]["tasks"][0]["better"]["standing"]
    assert (stood["verdict"], stood["tick"], stood["lost"]) == ("to leave", 500, 2 * ARROW)
    assert 0 < stood["away"] and math.dist(stood["safe"], POST) >= 28 and stood["costs"] < FULL


def test_of_a_match_without_a_track_the_lists_and_her_orders_tell_what_they_can(tmp_path):
    columns = "number owner type x y health state melee_attackers".split()

    def listed(tick, *rows, fire=0):
        houses = {
            "columns": "number owner type x y health uid fire".split(),
            "rows": [[9, HIS, FARM, 172, 198, 100, 77, fire]],
        }
        return dict(
            tick=tick,
            all_knowing=True,
            units={"columns": columns, "rows": [list(row) for row in rows]},
            buildings=houses,
        )

    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("event", tick=2, name="place_taken", place=HERS)
    archer = 2, HIS, ARCHER, *POST, 10000, 1, 0
    order = dict(
        tick=101,
        verb="move",
        units=[1],
        to=list(GOAL),
        answer="queued",
        because={"reason": "strike_covers", "place": HIS},
    )
    j.note("order", mode="strike", purpose="strike", **order)
    j.note("snapshot", **listed(100, (1, HERS, ASSASSIN, *START, FULL, 1, 0), archer))
    j.note("snapshot", **listed(130, (1, HERS, ASSASSIN, 172, 200, FULL - ARROW, 101, 0), archer))
    j.note("snapshot", **listed(160, archer))
    j.close()
    match, (line,) = fates.fates(
        str(next(p for p in tmp_path.glob("match_*z") if "snap" not in p.name))
    )
    assert not match.exact
    assert line["end"] == {"tick": 160, "tile": (172, 200), "by": ["arrow"], "proven": True}
    assert line["lost"] == {"arrow": ARROW}
    (task,) = line["tasks"]
    assert (task["reason"], task["goal"], task["ended"]) == (
        "strike_covers",
        {"to": list(GOAL)},
        "fell",
    )
    assert task["walked"] == (START, (172, 200))


def test_her_purposes_side_by_side(tmp_path):
    text = text_of(
        {100: [man(1, ASSASSIN, START), man(2, SWORDSMAN, (171, 200), HIS)]},
        {200: ["h 1 0 2 1 1 0"], 300: ["x 1"]},
    )
    _, lines = told(tmp_path, text, intent(101, [1], "strike_waits", {"to": START}))
    row = fates.table(lines.values())["strike", "strike_waits"]
    assert (row["tasks"], row["done"], row["fell"], row["gold taken"], row["health lost"]) == (
        1,
        1,
        1,
        0,
        FULL,
    )
    assert row["gold lost"] == fates.units.price(ASSASSIN)
