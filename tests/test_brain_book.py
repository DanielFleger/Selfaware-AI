"""What each of her fighters is at (ai/brain/book.py): goal, what comes after it, his way and the ways that were not taken. With the real
council (ai/brain/army.py) in the pictures of tests/test_brain_army.py and the storms of tests/test_brain_strike.py, without the game."""

import types

import pytest
import test_brain_army as armies
import test_brain_raid as raids_
import test_brain_strike as strikes_

army, book = armies.army, armies.army.book
HIS, KEEP, HOME, OUT, LATE = strikes_.HIS, strikes_.KEEP, strikes_.HOME, strikes_.OUT, strikes_.LATE
ASSASSIN = army.ASSASSIN
MEN = [101, 102, 103]


def council(**parts):
    """A council of which only these parts have anybody."""
    nobody = types.SimpleNamespace
    strikes = parts.get("strikes") or army.strike.Strikes()
    raids = parts.get("raids") or army.raid.Raids()
    host = parts.get("host") or nobody(out=set(), band=None)
    return nobody(
        strikes=strikes,
        raids=raids,
        host=host,
        led=parts.get("led", {}),
        diggers=parts.get("diggers", set()),
        weighed=[],
        trouble=parts.get("trouble", []),
    )


def order(verb, aim, reason, mode="strike", place=HIS):
    return {
        "mode": mode,
        "verb": verb,
        army.AIM[verb]: aim,
        "because": {"reason": reason, "place": place},
    }


def looked(men, plan, before=None, **parts):
    """The book after a look at which these men stood there and this was the plan."""
    new = before or book.Book(army.FIGHT["pace"], ASSASSIN)
    new.told()
    s = strikes_.picture(men, **parts.pop("seen", {}))
    new.look(council(**parts), s, plan, sorted(men))
    return new


# --- ways ---


def test_a_way_is_kept_by_its_turns_and_comes_back_tile_by_tile():
    way = strikes_.along((10, 10), (14, 14), (20, 14), (20, 9))
    assert book.turns(way) == ((10, 10), (14, 14), (20, 14), (20, 9))
    assert book.between(book.turns(way)) == way
    # whoever climbs stands on his tile for a while; that is no turn
    assert book.between(book.turns([*way[:3], way[2], way[2], *way[3:]])) == way
    # stations are no way tile by tile: they come out as they went in
    stations = [(10, 10), (17, 12), (40, 13)]
    assert list(book.turns(stations)) == book.between(stations) == stations
    assert book.turns([]) == () and book.between([]) == [] and book.turns([(5, 5)]) == ((5, 5),)


# --- what each of them is at ---


def test_whoever_marches_to_a_castle_has_the_tile_where_they_gather_and_then_the_lord():
    strikes = strikes_.on_the_way(MEN)
    strikes.squads[0].aim = army.strike.aims.Aim(
        HIS, "lord", 3, 900.0, 800.0
    )  # source: made up for this test
    plan = [(MEN, order("move", (200, 200), "strike_gathers"))]
    new = looked(dict.fromkeys(MEN, HOME), plan, strikes=strikes, seen={"enemy_lords": {HIS: 900}})
    (change,) = new.changes
    assert change.units == MEN and change.intent == book.Intent(
        "strike", "strike_gathers", HIS, ("to", OUT), (("target", 900),)
    )
    assert book.between(change.way) == strikes.squads[0].walk
    assert (
        change.ticks == army.strike.PACE * (len(strikes.squads[0].walk) - 1) and change.costs == 0
    )


def test_what_a_way_costs_is_what_he_loses_on_it_by_her_reckoning():
    men, strikes = {101: OUT}, strikes_.squad_at_work([101])
    way = strikes_.along(OUT, (245, 204))
    strikes._send(101, ("house", 1), way[1:], way)
    seen = {"foes": strikes_.ONE_ARCHER}
    new = looked(men, [([101], order("raze", 1, "strike_house"))], strikes=strikes, seen=seen)
    scene = strikes_.picture(men, **seen)["scene"]()
    assert new.changes[0].costs == pytest.approx(scene.costs(way, 0.0)) and new.changes[0].costs > 0
    assert new.changes[0].intent.goal == ("building", 1)
    assert new.changes[0].intent.then == (("to", OUT),)  # and then back to the others


def test_who_waits_for_the_others_has_his_tile_first_and_what_they_go_at_after_it():
    strikes = strikes_.squad_at_work([101])
    strikes._send(101, ("lord", 900), [(218, 200), (222, 203)], strikes_.along((222, 203), KEEP))
    strikes.entry[101] = [[KEEP], 28, None]
    new = looked({101: OUT}, [([101], order("move", (218, 200), "strike_covers"))], strikes=strikes)
    (change,) = new.changes
    assert change.intent.goal == ("to", (222, 203)) and change.intent.then == (("target", 900),)
    assert (
        change.way == ((218, 200), (222, 203)) and change.costs is None
    )  # its stations: nobody has reckoned it tile by tile
    # they go in: a new goal, and the way in
    del strikes.entry[101]
    new = looked(
        {101: (222, 203)}, [([101], order("attack", 900, "strike_lord"))], new, strikes=strikes
    )
    assert new.changes[0].intent.goal == ("target", 900) and new.changes[0].intent.then == ()
    assert book.between(new.changes[0].way)[-1] == KEEP


def test_only_what_changes_is_told_and_everybody_who_does_the_same_in_one_line():
    strikes = strikes_.on_the_way(MEN)
    plan = [(MEN, order("move", (200, 200), "strike_gathers"))]
    new = looked(dict.fromkeys(MEN, HOME), plan, strikes=strikes)
    assert [change.units for change in new.changes] == [MEN]
    # the next station of the same way is nothing new
    plan = [(MEN, order("move", (212, 200), "strike_gathers"))]
    assert looked(dict.fromkeys(MEN, (199, 200)), plan, new, strikes=strikes).changes == []
    # one of them turns back
    home = order("guard", HOME, "guard_home", "guard", strikes_.ME)
    strikes.squads[0].units = MEN[1:]
    new = looked(
        dict.fromkeys(MEN, (199, 200)),
        [(MEN[1:], plan[0][1]), (MEN[:1], home)],
        new,
        strikes=strikes,
    )
    assert [(change.units, change.intent.reason) for change in new.changes] == [
        ([101], "guard_home")
    ]


def test_the_stations_he_has_passed_are_no_change():
    raids, at = army.raid.Raids(), {701: (200, 200)}
    raids.goals, raids.path = {701: 7}, {701: [(205, 200), (215, 204), (230, 206)]}
    plan = [([701], order("move", (205, 200), "raid_covers", "raid"))]
    new = looked(at, plan, raids=raids)
    assert new.changes[0].intent.goal == ("building", 7)
    assert new.changes[0].intent.then == (("to", HOME),)
    del raids.path[701][0]
    plan = [([701], order("move", (215, 204), "raid_covers", "raid"))]
    assert looked(at, plan, new, raids=raids).changes == []


def test_whoever_is_in_no_part_of_the_plan_is_named():
    guard = order("guard", HOME, "guard_home", "guard", strikes_.ME)
    new = looked(dict.fromkeys(MEN, HOME), [(MEN[:2], guard)])
    assert new.idle == [103] and set(new.now) == {101, 102}
    # who digs is at it, though nobody names him
    assert looked(dict.fromkeys(MEN, HOME), [(MEN[:2], guard)], diggers={103}).idle == []


@pytest.mark.parametrize(
    "why", [{"trouble": [("raid", "KeyError: 7")]}, {"seen": {"houses": None}}]
)
def test_without_the_buildings_or_when_a_part_went_wrong_he_goes_on_with_what_he_was_told(why):
    guard = order("guard", HOME, "guard_home", "guard", strikes_.ME)
    new = looked(dict.fromkeys(MEN, HOME), [(MEN, guard)])
    if "seen" in why:
        why = {"seen": {"houses": (), "scene": None}}
        s = dict(strikes_.picture(dict.fromkeys(MEN, HOME)), houses=None)
        new.told()
        new.look(council(), s, [], MEN)
    else:
        new = looked(dict.fromkeys(MEN, HOME), [], new, **why)
    assert (new.idle, new.changes) == ([], []) and set(new.now) == set(MEN)
    # when nothing is missing he is without an order
    assert looked(dict.fromkeys(MEN, HOME), [], new).idle == MEN


# --- with the real council ---


def test_every_fighter_of_hers_has_a_goal_and_a_reason_at_every_look():
    seen = armies.with_slaves()
    ones, looks = army.Council(), 0
    for tick in range(armies.EARLY, armies.EARLY + 400, 40):
        s = dict(armies.with_houses(seen, armies.HIS_GRANARY), tick=tick)
        ones.decide(s)
        everybody = {nr for part in s["army"].values() for nr in part}
        assert set(ones.book.now) >= everybody and ones.book.idle == [] and ones.trouble == []
        looks += bool(ones.book.changes)
    assert 1 <= looks < 10  # not at every look


def test_what_was_told_once_is_not_told_again_at_a_view_without_the_units():
    ones, seen = army.Council(), armies.picture(armies.MEN)
    ones.decide(seen)
    assert ones.book.changes
    ones.decide(dict(seen, blind=True))
    assert (ones.book.changes, ones.book.weighed, ones.book.idle) == ([], [], [])


def test_what_goes_wrong_in_the_book_costs_nobody_his_order(monkeypatch):
    ones, seen = army.Council(), armies.picture(armies.MEN)
    usual = army.Council().decide(seen)
    monkeypatch.setattr(ones.book, "look", lambda *_: 1 / 0)
    assert ones.decide(seen) == usual
    assert [part for part, _ in ones.trouble] == ["book"]


# --- the ways she has looked at ---


def test_a_storm_leaves_every_way_it_was_weighed_on_and_the_best_of_them():
    men = strikes_.ring(20, OUT)
    strikes = strikes_.squad_at_work(men)
    strikes_.storm(strikes, men, lambda _orders: strikes.storms)  # she goes at him
    ((_, _, _, press),) = strikes.storms
    storms = [one for one in strikes.weighed if one.ways[0].goal == ("target", strikes_.HIS_LORD)]
    assert storms and storms[-1].ways[storms[-1].best].tiles == press.way
    for one in storms:
        assert one.place == HIS and set(one.units) == set(men)
        best = one.ways[one.best]
        assert best.counts == max(way.counts for way in one.ways)
        assert best.tiles[-1] in strikes_.storm.scene.strikes_at(strikes_.LORD_AT)
        assert best.ticks > 0 and 0 <= best.chance <= 1 and best.falls >= 0
    # at the next look only what was weighed then is there
    strikes.told()
    assert strikes.weighed == []


def test_who_tears_down_a_house_leaves_the_others_he_could_have_gone_at():
    men = strikes_.ring(1, OUT)
    strikes = strikes_.squad_at_work(men)
    strikes.squads[0].wave = "works"
    s = strikes_.picture(men, lord=None)
    strikes._next(
        s, strikes.squads[0], {h.number: h for h in strikes_.CASTLE if h.kind != raids_.raid.CAMP}
    )
    (one,) = strikes.weighed
    assert one.units == [101] and one.best == 0 and 1 < len(one.ways) <= book.BEST
    assert one.ways[0].goal == ("building", strikes.goal[101][1])
    counts = [way.counts for way in one.ways]
    assert counts == sorted(counts, reverse=True) and one.ways[0].tiles[0] == OUT


def test_a_raid_leaves_the_houses_it_could_have_begun_at():
    raids, s = raids_.raid.Raids(), raids_.picture(*raids_.TOWN)
    slaves = s["army"]["raiders"]
    raids._send(s, slaves, True)
    (one,) = raids.weighed
    assert one.units == sorted(slaves) and len(one.ways) > 1
    kinds = {way.goal[0] for way in one.ways}
    assert kinds == {"building"} and one.ways[one.best].counts == max(
        way.counts for way in one.ways
    )
