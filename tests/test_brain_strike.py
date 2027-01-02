"""SamurAI's strikes (ai/brain/strike.py): when her assassins set off, where they gather, the waves in which they go in, how all of
them go at his lord, and whom they fight - on a meadow made by hand, with the lines of sight and the ways of ai/brain/cover.py,
without the game."""

import math
import types

import pytest
from open_ground import Ground, cover, load

strike = load("strike")
raid, battle, march, apart = strike.raid, strike.battle, strike.march, strike.apart
aims, assassin = strike.aims, strike.assassin

MEADOW = Ground((150, 140), (279, 269))
ME, HIS, OTHER = 2, 4, 5
HOME, KEEP, FAR = (160, 200), (250, 200), (160, 262)
LORD_AT = (252, 202)
ARCHER, SPEARMAN, SWORDSMAN, SLINGER, LORD, ASSASSIN = 22, 24, 27, 72, 55, 73
HIS_LORD = 900  # his number in the list of units. Without it nobody goes at him (picture)
HOVEL, HUT, GRANARY, MARKET, FARM, POST, BARRACKS = 1, 3, 19, 26, 32, 8, 9
LATE = 20000
ONE_ARCHER = {500: (ARCHER, (250, 204))}
OUT = (215, 200)  # out of sight of his lord and of everybody around him, 35 tiles from the keep


def house(number, kind, at, owner=HIS, burns=False, health=0):
    return raid.House(number, owner, kind, at, burns, health)


CASTLE = [
    house(1, GRANARY, (242, 214)),
    house(2, MARKET, (260, 188)),
    house(3, POST, (262, 212)),
    house(4, HOVEL, (238, 186)),
    house(6, GRANARY, (268, 198)),
    house(7, raid.CAMP, (250, 208)),
]


def picture(men=(), foes=(), houses=CASTLE, tick=LATE, lord=LORD_AT, **more):
    """What strike.py takes of her picture. `men`: {unit: tile} of her assassins, or their numbers when all of them stand
    at her keep; `foes`: {unit: (type, tile)} of the enemy's fighters."""
    at, foes, his = men if isinstance(men, dict) else dict.fromkeys(men, HOME), dict(foes), {}
    for kind, tile in foes.values():
        if kind != LORD and apart(tile, KEEP) <= 40:
            his[kind] = his.get(kind, 0) + 1
    s = {
        "me": ME,
        "tick": tick,
        "home": HOME,
        "keeps": {ME: HOME, HIS: KEEP, OTHER: FAR},
        "enemies": [HIS],
        "positions": dict(at),
        "kinds": dict.fromkeys(at, ASSASSIN),
        "army": {"melee": sorted(at), "ranged": [], "raiders": []},
        "idle": [],
        "threats": {},
        "approaching_kinds": {},
        "home_kinds": {},
        "hostile": {nr: tile for nr, (_kind, tile) in foes.items()},
        "hostile_kinds": {nr: kind for nr, (kind, _tile) in foes.items()},
        "lord_tiles": {HIS: lord} if lord else {},
        "enemy_lords": {},
        "defence_kinds": {HIS: his},
        "field_kinds": {},
        "houses": {h.number: h for h in houses},
        "unreachable": {},
        "means": None,  # nobody comes to her but those who are there
    }
    s = dict(s, **more)
    s.setdefault("scene", MEADOW.looks(s))
    return s


def ring(number, tile, first=101):
    """So many men on one tile: {unit: tile}."""
    return {first + n: tile for n in range(number)}


@pytest.fixture
def any_chance(monkeypatch):
    """A storm begins with any chance that pays: these tests are about something else."""
    monkeypatch.setattr(strike, "LIKELY", 0.0)


def squad_at_work(men, enemy=HIS):
    """Her strikes with these assassins gathered at his castle, and nothing given out yet."""
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), enemy, [OUT], LATE - 100, inside=True)]
    return strikes


def along(*corners):
    """Every tile of a way that leads over these."""
    way = [corners[0]]
    for corner in corners[1:]:
        while way[-1] != corner:
            step = [(b > a) - (b < a) for a, b in zip(way[-1], corner, strict=True)]
            way.append((way[-1][0] + step[0], way[-1][1] + step[1]))
    return way


def on_the_way(men, route=(OUT,), tick=LATE - 100):
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), HIS, route, tick, walk=along(HOME, *route))]
    return strikes


def one_of(over=False, storm=None):
    """The squad of a man whose next step is asked for."""
    return types.SimpleNamespace(over=over, storm=storm, enemy=HIS)


def told(orders):
    """{(verb, what): how many} of the orders."""
    return {(verb, what): len(units) for units, verb, what, _why, _enemy in orders}


def why(orders):
    """{reason: how many} of the orders."""
    found = {}
    for units, _verb, _what, reason, _enemy in orders:
        found[reason] = found.get(reason, 0) + len(units)
    return found


def at_houses(strikes):
    """{house: how many} of the goals."""
    found = {}
    for what, number in strikes.goal.values():
        if what == "house":
            found[number] = found.get(number, 0) + 1
    return found


def play(strikes, men, until, tick=LATE, step=32, **more):
    """The strike goes on: every man walks the game's own way to where he is sent, a tile in 16 ticks, and strikes when he is
    told to. Returns the last orders. `men` is changed: {unit: tile}; `more` is for picture(). `until(orders)` ends it."""
    houses = {h.number: h for h in more.pop("houses", CASTLE)}
    left = {nr: assassin.HITPOINTS.get(h.kind, 9999) for nr, h in houses.items()}
    busy = set(men)
    for now in range(tick, tick + 6000, step):
        idle = [nr for nr in men if nr not in busy]
        s = picture(men, houses=houses.values(), tick=now, idle=idle, **more)
        orders = strikes.decide(s)
        play.tick, play.houses, play.scene = now, houses, s["scene"]()
        if until(orders):
            return orders
        busy = set()
        for units, verb, what, *_ in orders:
            for nr in units:
                here, goal = men[nr], what
                if verb == "raze":
                    if strike.off(here, houses[what]) <= 1:
                        left[what] -= assassin.BLOW * step / strike.ROUND
                        busy.add(nr)
                        continue
                    goal = march.beside(here, houses[what])
                if here != goal:
                    tiles = MEADOW.lines.map.way(ASSASSIN, here, goal).tiles
                    men[nr] = tiles[min(step // strike.PACE, len(tiles) - 1)]
                    busy.add(nr)
        for number in [number for number, health in left.items() if health <= 0]:
            del left[number], houses[number]
    raise AssertionError("it never came to that")


def storming(men, chance=1.0, runs=False, entry=(OUT, LORD_AT)):
    """So many assassins of her other places at an enemy's lord."""
    return strike.Storming(men, chance, runs, list(entry))


def at_call(men, at=OUT):
    """So many assassins of her other places who stand there and go along when hers go at his lord."""
    return {HIS: [(at, strike.FULL)] * men}


def crews(**men):
    """The health these had together, place by place: p3=so many of place 3."""
    return {int(name[1:]): number * strike.FULL for name, number in men.items()}


# --- when they set off, and for what ---


def goes_for(what, men, enemy=HIS, waits=0.0, slaves=0):
    return aims.Aim(enemy, what, men, 500.0, 1000.0, waits=waits, slaves=slaves)


def planned(*plans):
    """Her strikes, with a reckoning that comes to these plans, one after the other; and what it was asked."""
    strikes, asked, left = strike.Strikes(), [], list(plans)

    def choose(_s, have, out, _anew=None):
        asked.append((have, out))
        return left.pop(0) if len(left) > 1 else left[0]

    strikes.aims.choose = choose
    return strikes, asked


def test_they_set_off_for_what_brings_most_all_of_them_when_there_is_nothing_else():
    strikes, asked = planned(aims.Plan(goes_for("houses", 6)))
    ((units, verb, tile, reason, enemy),) = strikes.decide(picture(range(101, 109)))
    assert (units, verb, reason, enemy) == (list(range(101, 109)), "move", "strike_gathers", HIS)
    assert strikes.out == set(units) and strikes.struck() == {HIS: 8} and asked == [(8, {})]
    assert [squad.units for squad in strikes.sent] == [units] and strikes.tally["sent"] == 8
    assert tile == strikes.squads[0].gather and strikes.squads[0].aim.what == "houses"
    assert strikes.decide(picture(range(101, 109), tick=LATE + 30)) and strikes.sent == []


TRAINER = house(77, POST, (236, 196))


@pytest.mark.parametrize(
    ("jobs", "first"),
    [(4.0, True), (12.0, False)],  # twenty workplaces bring 0.2 or 0.6 gold a tick each
)
def test_men_come_before_open_workplaces_when_each_of_them_brings_more(jobs, first):
    # eight are there, four are missing, and with them it is 2 gold a tick more: 0.5 for each of the four
    strikes, _ = planned(aims.Plan(None, goes_for("houses", 12), 12, 2.0))
    s = picture(range(101, 109), means={"open": 20, "jobs": jobs, "wants": 500})
    assert strikes.first(s) == first


@pytest.mark.parametrize(
    ("soldiers", "houses", "wants", "first"),
    [
        (30, [TRAINER], 900, True),  # he grows with every month she leaves him
        (4, [], 900, False),  # he raises nobody any more, and her inns bring more than his end
        (4, [], 0, True),  # her castle has no use for the gold: then he falls
    ],
)
def test_a_lord_who_raises_nobody_any_more_waits_while_her_castle_grows(
    soldiers, houses, wants, first
):
    strikes, _ = planned(aims.Plan(None, goes_for("lord", 28), 28, 1.0))  # twenty are missing
    foes = {700 + n: (SPEARMAN, LORD_AT) for n in range(soldiers)}
    s = picture(range(101, 109), foes, houses=houses, means={"wants": wants}, stake=4000)
    assert strikes.first(s) == first


@pytest.mark.parametrize(
    ("what", "gain", "jobs", "first"),
    [
        (
            "houses",
            0.4,
            0.7,
            True,
        ),  # 0.1 for each of the four who are missing, 0.05 for each of the 14 workplaces
        ("houses", 0.1, 0.7, False),  # normally he works
        ("lord", 0.4, 0.7, True),
        ("lord", 0.1, 0.7, False),
        ("lord", 0.1, 0.0, True),  # nothing to do at home
    ],
)
def test_every_peasant_goes_where_he_brings_most(what, gain, jobs, first, monkeypatch):
    # the owner's word of 30.12.2026: attack, defence, raid or work, weighed for everybody, and the first ones may well raid
    monkeypatch.setattr(aims, "presses", lambda *_told: 1.0)
    strikes, _ = planned(aims.Plan(None, goes_for(what, 12), 12, gain))
    s = picture(range(101, 109), means={"open": 14, "jobs": jobs, "wants": 0, "idle": 0})
    assert strikes.first(s) == first
    weighs = strikes.weighs(s)
    # of the lords she reckons with so many fall (aims.HELD)
    held = aims.HELD if what == "lord" else 1.0
    assert weighs == {"work": round(jobs / 14, 4), what: round(held * gain / 4, 4)}
    assert 0 < aims.HELD < 1


def test_work_counts_in_full_however_much_gold_lies_there():
    """With 40,000 gold it is people she lacks. For two days work counted the less the more gold she had, and everybody who came became
    an assassin: 25 people and 182 fighters at tick 11,200 (belege/2026-12-31_augen/saladin1_samurai.txt)."""
    means = {"open": 14, "jobs": 0.7, "wants": 0, "fire": 0, "arrivals": 50, "income": 0.0}
    poor, rich = (
        strike.Strikes._works({"means": dict(means, gold=gold)}) for gold in (3000, 40000)
    )
    assert poor == rich == pytest.approx(0.05)


@pytest.mark.parametrize(("grows", "first"), [(0.05, True), (0.2, False)])
def test_a_workplace_still_to_be_built_counts_as_work_too(grows, first, monkeypatch):
    # no workplace is open, because every peasant became an assassin: against a Saladin with 40,000 gold that fed itself
    monkeypatch.setattr(aims, "presses", lambda *_told: 1.0)
    strikes, _ = planned(aims.Plan(None, goes_for("lord", 12), 12, 0.4))
    s = picture(range(101, 109), means={"open": 0, "jobs": 0.0, "wants": 0, "next": grows})
    assert strikes.first(s) == first
    assert strikes.weighs(s) == {"work": grows, "lord": round(0.1 * aims.HELD, 4)}


def test_while_work_brings_more_than_a_storm_those_who_are_there_raid_in_small_parties(monkeypatch):
    monkeypatch.setattr(aims, "presses", lambda *_told: 1.0)
    strikes, _ = planned(aims.Plan(None, goes_for("lord", 28), 28, 0.1))
    few, more = (
        aims.Aim(HIS, "houses", men, gold, 1000.0) for men, gold in ((2, 300.0), (6, 900.0))
    )
    strikes.aims.offered = [few, more, goes_for("lord", 28)]
    s = picture((101, 102), means=NOBODY_COMES | {"open": 14, "jobs": 0.7, "wants": 0})
    plan = strikes.plan(s)
    # four more bring 0.6 gold a tick there, and 0.2 at work
    assert (plan.now, plan.more, plan.men) == (few, more, 6)
    assert strikes.offer(s) == (HIS, 6, "houses") and strikes.first(s)
    # but not where those before them fell for nothing (takings.py)
    book = strikes.takings.book(HIS)
    book.ticks, book.lost = 4 * aims.PAYS_BACK, 600
    book.hoped = strikes.plan(s).more.gold / strikes.plan(s).more.work / 6 * book.ticks
    assert strikes.plan(s).more.what == "lord"
    del strikes.takings.books[HIS]
    s["means"]["jobs"] = 14.0
    plan = strikes.plan(s)
    assert (plan.now, plan.more.what) == (few, "lord") and not strikes.first(s)
    # and nobody walks ahead to a lord for whom it takes that long
    strikes.aims.offered = []
    assert strikes._due(s, strikes.plan(s), 2) is None


@pytest.mark.parametrize(
    ("missing", "longer", "building", "first"),
    [
        (20, 1, False, True),
        (
            20,
            5,
            False,
            False,
        ),  # the lords of her matches stood five times as long as she reckons with
        (4, 5, False, True),  # hardly anybody is missing any more: then they come first
        (
            4,
            5,
            True,
            False,
        ),  # a building that brings its price back within a month comes before them
    ],
)
def test_who_is_missing_for_a_storm_comes_first_by_how_long_lords_really_stand(
    missing, longer, building, first
):
    lord = goes_for("lord", 8 + missing)
    gain = (
        2 * 20 * strike.assassin.COSTS * strike.aims.YIELDS
    )  # twice what twenty men cost her castle
    strikes, _ = planned(aims.Plan(None, lord, 8 + missing, gain))
    strike_aims, foes = strike.aims, {700 + n: (SPEARMAN, LORD_AT) for n in range(60)}
    means = {"wants": 900, "stands": longer * (lord.work + lord.waits)}
    if building:
        means["back"] = strike_aims.PLANS
    s = picture(range(101, 109), foes, houses=[TRAINER], means=means, stake=0)
    assert strikes.first(s) == first


def test_while_she_waits_for_men_against_a_lord_a_troop_goes_together_at_his_new_hovel(monkeypatch):
    """In a match of 01.01.2027 four were sent and each who fell was replaced alone: nine of 14 were shot beside the hovel."""
    strikes, _ = planned(aims.Plan(None, goes_for("lord", 40), 40, 1.0))
    monkeypatch.setattr(strikes, "_long", lambda *_told: False)
    few, more = (
        aims.Aim(HIS, "houses", men, gold, 1000.0) for men, gold in ((3, 900.0), (8, 600.0))
    )
    strikes.aims.offered = [few, more, goes_for("lord", 40)]
    hovel = house(4, HOVEL, (238, 186))
    hovel.holds = 1230.0
    s, men = dict(rulers={HIS: 2}, houses=[hovel]), range(101, 113)
    plan = strikes.plan(picture(men, **s))
    assert (plan.now, plan.more.what, plan.men) == (few._replace(men=strike.MEN), "lord", 40)
    assert strikes.plan(picture(men, **(s | {"rulers": {}}))).now is None, "a human player"
    assert strikes.plan(picture(range(101, 103), **s)).now is None, "so many are not there"
    assert strikes.plan(picture(men, **(s | {"houses": []}))).now is None, "nothing gives him room"
    # where that many have fallen for it more of them go, all together
    strikes.fell[4] = hovel.kind, hovel.corner, strike.MEN + 2
    assert strikes.plan(picture(men, **s)).now.men == strike.MEN + 3
    strikes.fell.clear()
    strikes.decide(picture(men, **s))
    assert len(strikes.out) == strike.MEN
    assert strikes.plan(picture(men, tick=LATE + 30, **s)).now is None, "enough are on their way"
    # with no aim among his houses nobody knows a way
    strikes.squads, strikes.aims.offered = [], []
    assert strikes.plan(picture(men, tick=LATE + 60, **s)).now is None


def test_the_price_of_a_man_would_come_back_as_fast_as_that_of_her_next_building():
    works, costs = strike.Strikes._works, strike.assassin.COSTS
    slow, fast = (
        4 / aims.YIELDS,
        0.25 / aims.YIELDS,
    )  # slower and sooner than what she earns with gold as a rule
    assert works({"means": {"wants": 900, "pays": fast}}) == pytest.approx(costs / fast)
    assert works({"means": {"wants": 900, "back": fast}}) == pytest.approx(costs / fast)
    assert works({"means": {"wants": 900, "pays": slow}}) == pytest.approx(costs * aims.YIELDS)
    assert works({"means": {"wants": 0, "pays": fast}}) == 0  # her castle has no use for the gold


@pytest.mark.parametrize("long", [True, False])
def test_nobody_walks_ahead_or_stays_for_a_lord_whose_men_take_long_to_come(long, monkeypatch):
    lord, houses = goes_for("lord", 28), goes_for("houses", 2)
    comes = {
        "open": 14,
        "jobs": 0.7,
        "wants": 0,
        "gold": 900,
        "income": 1.0,
        "fire": 9,
        "arrivals": 50,
    }
    s = picture(range(101, 105), means=comes)
    waits = aims.Plan(None, lord, 28, 0.1)
    strikes, _ = planned(waits)
    monkeypatch.setattr(strikes, "_long", lambda *_told: long)
    assert strikes._due(s, waits, 4) == (None if long else lord)
    # and those who raid meanwhile do not stay at his castle for them
    strikes, _ = planned(aims.Plan(houses, lord, 28, 0.1))
    monkeypatch.setattr(strikes, "_long", lambda *_told: long)
    monkeypatch.setattr(strikes, "_small", lambda _s, plan: plan)
    strikes.decide(s)
    assert strikes.squads and strikes.squads[0].then == (None if long else lord)


def test_the_work_a_raid_holds_up_is_not_taken_off_twice():
    # her aims have taken off already what the four who are missing keep from her open workplaces (Aims.offers, aims.holds_up)
    means = {"open": 14, "jobs": 0.7, "wants": 0, "idle": 0, "arrivals": 50}
    raid = goes_for("houses", 12)
    s = picture(range(101, 109), means=means)
    held = aims.holds_up(s, 4) / raid.work
    assert held > 0 and strike.Strikes._charged(s, raid, 4) == pytest.approx(held)
    works = 4 * strike.Strikes._works(s)
    for gain, first in ((works - held / 2, True), (works - 2 * held, False)):
        strikes, _ = planned(aims.Plan(None, raid, 12, gain))
        assert strikes.first(s) == first


def test_they_stay_farther_back_where_a_shooter_could_walk_up_to_them():
    archer = {500: (ARCHER, (250, 200))}
    s = picture(ring(3, (190, 200)), archer)
    scene, way = s["scene"](), along((190, 200), (240, 200))
    safe = strike.Strikes._safe
    last = safe(
        s, scene, way, 25, [101, 102, 103]
    )  # the tile they were to stand on is 35 tiles from him
    assert last < 25 and scene.safe(way[last]) and not scene.safe(way[last + 1])
    assert apart(way[last], (250, 200)) >= cover.FAR_OFF
    # who stands there already stays, and where no tile is safe it is the one they were to stand on
    assert safe(s, scene, way, 25, []) == 25
    assert safe(s, scene, way[25:], 5, [101]) == 5


def test_when_nobody_is_missing_no_man_comes_before_a_workplace():
    strikes, _ = planned(aims.Plan(goes_for("houses", 6), None, 0, 2.0))
    assert not strikes.first(picture(range(101, 109), means={"open": 20, "jobs": 0.0}))
    # nor before the map and the lists are there
    assert not strike.Strikes().first(dict(picture(range(101, 109)), houses=None))


def test_as_long_as_nobody_has_been_sent_at_an_enemy_they_are_reckoned_to_run():
    men, runs = range(101, 109), strike.assassin.RUN
    for who, unsent, pace in ((men, set(men), runs), (men, {101}, None), ((), set(), runs)):
        strikes, seen = strike.Strikes(), []
        strikes.aims.choose = lambda s, _have, _out, _anew, seen=seen: (
            seen.append(s.get("march")) or aims.Plan()
        )
        strikes.plan(picture(who, unsent=unsent))
        assert seen == [pace]


def test_when_there_is_a_second_aim_only_those_go_whom_the_first_one_takes():
    first, second = goes_for("lord", 5), goes_for("houses", 3, enemy=OTHER)
    strikes, asked = planned(aims.Plan(first, second), aims.Plan(second))
    s = dict(houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER])
    strikes.decide(picture(range(101, 109), **s))
    assert strikes.struck() == {HIS: 5} and len(strikes.waits(picture(range(101, 109)))) == 3
    # she reckons anew right after a strike has set off, with who is out already
    men = ring(5, (180, 200)) | ring(3, HOME, first=106)
    strikes.decide(picture(men, tick=LATE + 30, **s))
    assert strikes.struck() == {HIS: 5, OTHER: 3}
    assert asked == [(8, {}), (3, {HIS: aims.Others(5)})]


def test_those_who_go_at_his_houses_until_the_others_come_know_whom_they_wait_for():
    later = goes_for("lord", 6, waits=900)
    strikes, _ = planned(
        aims.Plan(goes_for("houses", 5), later, 11, 0.5), aims.Plan(None, later, 6)
    )
    strikes.decide(picture(range(101, 106)))
    (squad,) = strikes.squads
    assert (len(squad.units), squad.aim.what, squad.then) == (5, "houses", later)
    # what the others go at who have another enemy before them is not theirs
    first, second = goes_for("lord", 5), goes_for("houses", 3, enemy=OTHER)
    strikes, _ = planned(aims.Plan(first, second), aims.Plan(second))
    s = dict(houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER])
    strikes.decide(picture(range(101, 109), **s))
    assert [squad.then for squad in strikes.squads] == [None]


A_WHILE = (
    strike.SURVEY
)  # for a stubbed plan: the others take a while to come - any time between none and never


def test_who_waits_for_others_against_a_lord_waits_before_his_castle():
    # 29.12.2026: 28 of them waited at her keep and had the whole way before them when the last one was raised
    strikes, asked = planned(aims.Plan(None, goes_for("lord", 10, waits=A_WHILE), 10, 0.5))
    first = list(range(101, 109))
    assert strikes.offer(picture(first)) == (HIS, 10, "lord")
    ((units, verb, _tile, why, enemy),) = strikes.decide(picture(first))
    assert (units, verb, why, enemy) == (first, "move", "strike_gathers", HIS)
    (squad,) = strikes.squads
    assert strikes.out == set(first) and (squad.aim.what, squad.aim.men) == ("lord", 10)
    # who is raised after them follows at once, by the same reckoning: on 29.12.2026 he was sent to her farms first, away from there
    there = dict.fromkeys(first, squad.gather)
    strikes.decide(picture(there | {109: HOME}, tick=LATE + 32))
    reckoned = len(asked)
    assert strikes.out == {*first, 109} and strikes.planned[2].men == 9, "one fewer is missing"
    strikes.decide(picture(there | {109: HOME, 110: HOME}, tick=LATE + 64))
    assert strikes.out == {*first, 109, 110} and strikes.planned[2].men == 8
    assert len(asked) == reckoned, "she does not think anew for every man"
    # until a span of one reckoning is over
    strikes.decide(picture(there | {109: HOME, 110: HOME, 111: HOME}, tick=LATE + strike.SURVEY))
    assert 111 in strikes.out and len(asked) > reckoned


@pytest.mark.parametrize(
    "plan",
    [
        aims.Plan(None, goes_for("lord", 10), 10, 0.5),  # she can raise the others at once
        aims.Plan(
            None, goes_for("lord", 10, waits=math.inf), 10, 0.5
        ),  # nobody comes to her fire any more
        aims.Plan(
            None, goes_for("lord", 10, waits=A_WHILE, slaves=4), 10, 0.5, slaves=4
        ),  # slaves open his castle first
        aims.Plan(
            None, goes_for("houses", 10, waits=A_WHILE), 10, 0.5
        ),  # his houses are no reason to stand there
    ],
)
def test_when_they_wait_at_her_keep_all_the_same(plan):
    strikes, _ = planned(plan)
    assert strikes.decide(picture(range(101, 109))) == [] and strikes.out == set()


def test_with_her_own_reckoning_the_few_at_her_keep_go_ahead_when_the_others_take_time_to_come():
    # 29.12.2026, a whole match: the plan her reckoning makes carried no waiting time, and they stood at her keep as before
    slow = {"gold": 5000, "income": 1.0, "fire": 0, "arrivals": 50.0}
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, houses=(), means=slow, stake=9000)
    strikes = strike.Strikes()
    orders = strikes.decide(picture(range(101, 103), **s))
    plan = strikes.sent[0].aim
    assert (plan.what, plan.men > 2) == ("lord", True) and strikes.out == {101, 102}
    assert [why for _units, _verb, _tile, why, _enemy in orders] == ["strike_gathers"]


def test_who_waits_at_her_keep_for_others_goes_as_soon_as_they_are_there():
    strikes, asked = planned(aims.Plan(None, goes_for("lord", 10), 10, 0.5))
    s = picture(range(101, 109))
    assert strikes.offer(s) == (HIS, 10, "lord") and strikes.decide(s) == []
    assert strikes.waits_against() == HIS
    assert strikes.out == set() and strikes.waits(s) == list(range(101, 109))
    # the reckoning holds for a while: nobody asks again
    assert strikes.decide(picture(range(101, 110), tick=LATE + strike.SURVEY - 60)) == []
    assert len(asked) == 1
    ((units, *_rest),) = strikes.decide(picture(range(101, 112), tick=LATE + strike.SURVEY - 30))
    assert len(units) == 10, "one more than it takes stays"
    # and once more as things stand when they are about to go
    assert [have for have, _out in asked] == [8, 11]


def test_she_reckons_anew_when_an_enemy_has_fallen_or_others_have_come_to_his_lord():
    strikes, asked = planned(aims.Plan(None, goes_for("lord", 10, waits=600), 10, 0.5))
    s = dict(houses=[*CASTLE, *THEIRS])
    for enemies, more in (
        ([HIS, OTHER], {}),
        ([HIS, OTHER], {}),
        ([OTHER], {}),
        ([OTHER], dict(struck={OTHER: 6})),
        ([OTHER], dict(struck={OTHER: 5})),
    ):
        strikes.offer(picture(range(101, 109), enemies=enemies, **more, **s))
    # the plan of the picture before named somebody who has fallen: with it she went on to a castle that is not there
    assert [out for _have, out in asked] == [{}, {}, {OTHER: aims.Others(6)}]


def test_while_men_of_hers_go_at_a_lord_what_she_has_planned_at_home_holds():
    """In team probe 64 (27.12.2026) two places looked at their storm every 200 ticks, and reckoned in between what to raise men for."""
    s = dict(houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER])
    storms = dict(stormed={OTHER: storming(5, 0.4)})
    waits = aims.Plan(None, goes_for("lord", 10, waits=600), 10, 0.5)
    for plan, more, later, anew in (
        (waits, storms, strike.PLANS - 1, False),
        (waits, storms, strike.PLANS, True),
        (waits, {}, strike.SURVEY, True),
        # somebody can set off by it, and a lord who has fallen is none any more
        (aims.Plan(goes_for("lord", 8)), storms, strike.SURVEY, True),
        (waits, storms | {"enemies": [OTHER]}, 30, True),
    ):
        strikes, asked = planned(plan)
        strikes.offer(picture(range(101, 109), **s))
        strikes.offer(picture(range(101, 109), tick=LATE + later, **s | more))
        assert len(asked) == 1 + anew, (more, later)


def test_the_reckoning_is_made_anew_after_a_while_and_when_one_of_them_is_gone():
    strikes, asked = planned(aims.Plan(None, goes_for("lord", 10, waits=600), 10, 0.5))
    for later, men in ((0, 8), (strike.SURVEY - 1, 8), (strike.SURVEY, 8), (strike.SURVEY + 1, 7)):
        strikes.offer(picture(range(101, 101 + men), tick=LATE + later))
    assert [have for have, _out in asked] == [8, 8, 7]


def test_nobody_is_asked_for_when_nobody_is_missing():
    for plan in (
        aims.Plan(),
        aims.Plan(goes_for("houses", 6)),
        aims.Plan(*[goes_for("lord", 3)] * 2),
    ):
        strikes = planned(plan)[0]
        assert strikes.waits_against() is None, "she has reckoned nothing yet"
        assert strikes.offer(picture(range(101, 109))) is None and strikes.waits_against() is None


def test_nobody_sets_off_before_those_are_there_whom_she_could_raise_at_once():
    """The few who were at home went for an aim reckoned for more, and nobody was raised (the thirteenth checker, 27.12.2026)."""
    rich = {"gold": 5000, "income": 1.0, "fire": 30, "arrivals": 50.0}
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, houses=(), means=rich, stake=9000)
    for at_home in (range(0), range(101, 103)):
        strikes = strike.Strikes()
        assert strikes.decide(picture(at_home, **s)) == [] and strikes.out == set()
        (enemy, men, what), plan = strikes.offer(picture(at_home, **s)), strikes.planned[2]
        assert (enemy, what) == (HIS, "lord") and men == plan.more.men > len(at_home)
    strikes = strike.Strikes()
    strikes.decide(picture(range(101, 101 + men), **s))
    assert len(strikes.out) == men


def test_who_is_out_against_him_already_counts_of_hers_and_of_her_allies():
    strikes, asked = planned(aims.Plan())
    strikes.squads = [strike.Squad(range(6), HIS, [OUT], LATE)]
    strikes.plan(picture(range(101, 104), struck={HIS: 4, OTHER: 2}))
    assert asked == [(3, {HIS: aims.Others(10), OTHER: aims.Others(2)})]


def test_of_two_squads_the_other_one_helps():
    strikes = strike.Strikes()
    strikes.squads = [
        strike.Squad(range(6), HIS, [OUT], LATE),
        strike.Squad(range(10, 13), OTHER, [OUT], LATE),
    ]
    s = picture(range(101, 104))
    assert strikes._others(s) == {HIS: aims.Others(6), OTHER: aims.Others(3)}
    # for these themselves they are no help
    assert strikes._others(s, [3, 4]) == {OTHER: aims.Others(3)}


def test_who_is_at_his_lord_does_not_help_those_who_come_later():
    # she set off with two men because fourteen were at his lord: when the two got there nobody of them was left
    strikes, asked = planned(aims.Plan())
    strikes.squads = [strike.Squad(range(6), HIS, [OUT], LATE)]
    strikes.squads[0].storm = types.SimpleNamespace(chance=0.5)
    strikes.plan(picture(range(101, 104), struck={HIS: 9}, stormed={HIS: storming(8, 0.5)}))
    ((_have, out),) = asked
    assert out == {HIS: aims.Others(1, 0.75)}


def test_without_the_list_of_buildings_there_is_no_strike():
    strikes, asked = planned(aims.Plan(goes_for("houses", 6)))
    for missing in ("houses", "scene"):
        s = dict(picture(range(101, 109)), **{missing: None})
        assert strikes.offer(s) is None and strikes.decide(s) == [] and asked == []


def test_nobody_sets_off_while_an_enemy_stands_at_her_keep():
    strikes, _ = planned(aims.Plan(goes_for("houses", 6)))
    assert strikes.decide(picture(range(101, 107), threats={ME: [{"nr": 9}]})) == []
    assert strikes.decide(picture(range(101, 107), tick=LATE + 30))


def test_they_set_off_past_an_enemy_at_her_keep_when_her_council_says_not_everybody_is_needed_there():
    # 29.12.2026: an enemy stood at her keep for 27 of 100 ticks of a match, mostly one archer, and for all that time nobody set off
    strikes, _ = planned(aims.Plan(goes_for("houses", 6)))
    there = {ME: [{"nr": 9}]}
    assert strikes.decide(dict(picture(range(101, 107), threats=there), held_at_home=True)) == []
    assert strikes.decide(
        dict(picture(range(101, 107), threats=there, tick=LATE + 30), held_at_home=False)
    )


@pytest.mark.parametrize(
    ("coming", "at_home", "go"), [(3, 8, True), (12, 8, False), (12, 60, True)]
)
def test_while_an_army_comes_at_her_they_go_only_when_her_keep_holds_without_them(
    coming, at_home, go
):
    # until 27.12.2026 a single man on his way to her kept all of them at home
    comes = {HIS: {}, OTHER: {SWORDSMAN: coming}}
    strikes, _ = planned(aims.Plan(goes_for("houses", 6)))
    s = picture(range(101, 107), approaching_kinds=comes, home_kinds={ARCHER: at_home})
    assert bool(strikes.decide(s)) == go
    # one of her other places is not her keep: with nobody coming they go
    assert go or strikes.decide(picture(range(101, 107), tick=LATE + 30))


def test_only_who_stands_at_her_keep_is_reckoned_with():
    near, far = ((HOME[0] + strike.JOIN + more, HOME[1]) for more in (0, 1))
    strikes, asked = planned(aims.Plan(goes_for("houses", 6)))
    s = picture(ring(5, HOME) | ring(1, near, first=200) | ring(1, far, first=300))
    s["kinds"][105] = 75  # her swordsman stays
    ((units, *_rest),) = strikes.decide(s)
    assert units == [101, 102, 103, 104, 200] and asked == [(5, {})]


def test_by_her_own_reckoning_enough_of_them_set_off_for_his_lord():
    guards = {500 + n: (SPEARMAN, (LORD_AT[0] - 2 + n, LORD_AT[1] + 2)) for n in range(4)}
    s = picture(range(101, 125), foes=guards, enemy_lords={HIS: HIS_LORD}, stake=1500)
    strikes = strike.Strikes()
    orders = strikes.decide(s)
    (squad,) = strikes.squads
    assert squad.aim.what == "lord" and squad.aim.chance == 1 and len(squad.units) == 24
    # they gather out of sight and so far from him that he does not get nervous. That is near to her keep here, so they go straight on
    assert set(why(orders)) == {"strike_covers"}
    far = apart(squad.gather, LORD_AT)
    assert s["scene"]().hidden(squad.gather) and strike.aims.NERVOUS <= far < apart(HOME, LORD_AT)


# --- the way there ---


def test_they_gather_at_the_last_tile_out_of_sight():
    s = picture(range(101, 107), foes={500: (ARCHER, (240, 200))})
    route, walk = strike.Strikes()._route(s, list(range(101, 107)), HIS)
    scene, gather = s["scene"](), route[-1]
    assert all(scene.hidden(tile) for tile in walk)
    assert walk[0] == HOME and walk[-1] == gather and set(route) <= set(walk)
    # the archer sees them from 28 tiles on, before his lord does
    assert 28 < cover.distance(abs(gather[0] - 240), abs(gather[1] - 200)) < 30
    assert apart(HOME, gather) < len(walk) <= 1.2 * apart(HOME, gather)
    steps = [apart(a, b) for a, b in zip([HOME, *route], route, strict=False)]
    assert max(steps) <= cover.STAGE


def test_with_nothing_to_tear_down_and_no_lord_to_go_at_they_stay_where_they_are():
    s, men = picture(range(101, 107), houses=(), lord=None), list(range(101, 107))
    assert strike.Strikes()._route(s, men, HIS) == ([HOME], [HOME])
    # when only his lord is left they go out of sight as far as they get without making him nervous
    s = picture(range(101, 107), houses=())
    route, walk = strike.Strikes()._route(s, men, HIS)
    far = apart(route[-1], LORD_AT)
    assert strike.aims.NERVOUS <= far < apart(HOME, LORD_AT) and s["scene"]().hidden(route[-1])
    steps = [apart(a, b) for a, b in zip([HOME, *route], route, strict=False)]
    assert max(steps) <= cover.STAGE


def test_when_no_way_leads_to_his_houses_they_come_as_near_as_they_can():
    s = picture(range(101, 107), foes={500: (ARCHER, (240, 200))})
    s["scene"]().march = lambda *_a: None
    gather = strike.Strikes()._route(s, list(range(101, 107)), HIS)[0][-1]
    assert s["scene"]().hidden(gather) and apart(gather, KEEP) <= 38


def test_a_house_nobody_gets_at_is_none_they_go_to(monkeypatch):
    sides, walled = cover.sides, []
    monkeypatch.setattr(
        cover, "sides", lambda h, *ground: [] if h.number in walled else sides(h, *ground)
    )
    for shut, reach in (([4], 28), ([h.number for h in CASTLE], 0)):  # his hovel; all of them
        walled[:] = shut
        s = picture(range(101, 107), foes={500: (ARCHER, (240, 200))})
        gather = strike.Strikes()._route(s, list(range(101, 107)), HIS)[0][-1]
        assert s["scene"]().hidden(gather) and apart(gather, KEEP) > reach
        # and before his castle nobody gets it for a goal
        men = ring(6, OUT)
        strikes = squad_at_work(men)
        strikes.decide(picture(men))
        assert not set(at_houses(strikes)) & set(shut)
        strikes = one_is_done({101: (241, 189), 102: (241, 215)}, CASTLE)
        strikes.decide(picture({101: (241, 189), 102: (241, 215)}))
        assert strikes.goal[101][1] not in shut


def test_they_go_around_the_eyes_of_who_stands_far_from_his_castle():
    """An archer of another castle beside their way: they keep out of his sight, though the straight way is shorter."""
    archer = {500: (ARCHER, (181, 222))}
    s = picture(range(101, 107), foes=archer)
    scene, goal = s["scene"](), [(241, 200)]
    assert apart(archer[500][1], KEEP) > cover.HIS_EYES and scene.hidden(HOME)
    straight = picture(range(101, 107))["scene"]().march(HOME, goal, KEEP)
    around = scene.march(HOME, goal, KEEP)
    near = [tile for tile in around if tile[0] < 210]
    assert any(not scene.hidden(tile) for tile in straight if tile[0] < 210)
    assert all(scene.hidden(tile) for tile in near) and len(around) >= len(straight)
    route, _walk = strike.Strikes()._route(s, list(range(101, 107)), HIS)
    assert all(scene.hidden(tile) for tile in route) and route[-1][0] > 210


def test_who_starts_before_somebodys_eyes_stops_before_the_next_ones():
    class Scene:
        def __init__(self, eyes):
            self.eyes = eyes

        def hidden(self, tile):
            return tile[0] not in self.eyes

    way = [(x, 0) for x in range(10)]
    for eyes, at in (({0, 1, 7, 8}, 6), ({7, 8, 9}, 6), ({0, 1}, 9), ((), 9), (range(10), 0)):
        assert aims.unseen(Scene(eyes), way) == at


def goes_to(orders):
    return {nr: tile for units, _verb, tile, _why, _enemy in orders for nr in units}


def test_they_hear_at_once_of_the_last_station_the_game_leads_them_to_as_well():
    """Every halt costs them the time until her next look."""
    route = [(200, 200), (200, 220), (240, 220)]
    men = {101: HOME, 102: (170, 200), 103: (200 - strike.THERE, 200), 104: (200, 210)}
    # nobody is in their way: for hardly more than over the others all of them get to the last one
    strikes = on_the_way(men, route)
    assert goes_to(strikes.decide(picture(men, lord=None))) == dict.fromkeys(men, (240, 220))


def test_they_go_from_station_to_station_where_the_way_of_the_game_costs_more():
    """Four archers beside the short way: she leads her men around them, and the game would not."""
    archers, goal = {500 + n: (ARCHER, (196 + n, 212)) for n in range(4)}, (236, 200)
    s = dict(foes=archers, houses=(), lord=None, enemies=[HIS])
    scene = picture({101: HOME}, **s)["scene"]()
    costs = lambda tiles: scene.costs(tiles, strike.PRICE)  # noqa: E731
    walk = scene.tree(HOME, strike.PRICE, [[goal]]).way(goal)
    route = scene.stations(walk, strike.PRICE, cover.STAGE)
    assert costs(scene.way(strike.ASSASSIN, HOME, goal).tiles) > cover.MORE * costs(walk)
    strikes, at, stops = on_the_way([101], route), HOME, []
    strikes.squads[0].walk = walk
    while at != goal:
        ((_man, tile),) = goes_to(strikes.decide(picture({101: at}, **s))).items()
        # the game takes him there on a way that costs hardly more than hers
        hers = walk[walk.index(at) : walk.index(tile) + 1]
        assert costs(scene.way(strike.ASSASSIN, at, tile).tiles) <= cover.MORE * costs(hers) + 1e-6
        stops.append(tile)
        at = tile
    assert len(stops) == 2 < len(route) and set(stops) <= set(route)


def test_those_who_stand_together_share_one_reckoning_of_the_way():
    men = {101: HOME, 102: (HOME[0] + strike.SAME, 200), 103: (HOME[0] + strike.SAME + 1, 200)}
    strikes = on_the_way(men, route=[(200, 200), OUT])
    # this one hears of the last station already, and nobody asks for him
    strikes.squads[0].at = {104: 1}
    s = picture(men | {104: HOME}, lord=None, enemies=[HIS])
    scene, asked = s["scene"](), []
    way = scene.way
    scene.way = lambda kind, one, other: asked.append((one, other)) or way(kind, one, other)
    assert goes_to(strikes.decide(s)) == dict.fromkeys(men, OUT)
    # to his station and to the last one, for the first of them and for the one who is too far from him
    assert asked == [(men[nr], tile) for nr in (101, 103) for tile in ((200, 200), OUT)]


def test_who_stands_beside_one_who_goes_to_another_station_is_reckoned_for_himself():
    """Two at the same place, one of them on the first part of the way and one on the last: where the first one may go on to is no
    answer for the second."""
    route = [(200, 200), (200, 220), (240, 220)]
    strikes = on_the_way([101, 102], route)
    squad, asked = strikes.squads[0], []
    squad.at = {101: 0, 102: 1}
    s = picture({101: (189, 200), 102: (189, 201)}, lord=None, enemies=[HIS])
    way = s["scene"]().way
    s["scene"]().way = lambda kind, one, other: asked.append((one, other)) or way(kind, one, other)
    leads = strikes._leads(s, squad)
    assert (leads((189, 200), 0), leads((189, 201), 1)) == (2, 2)
    assert [tile for _, tile in asked] == [route[0], route[2], route[1], route[2]]


def test_the_game_may_lead_him_there_for_a_little_more_than_what_is_left_of_the_way():
    """And a long way behind him is no reason to let it lead him around by a dear one."""
    begin, station, goal = HOME, (210, 200), (222, 200)
    strikes = on_the_way([101], [begin, station, goal])
    squad = strikes.squads[0]
    s = picture({101: station}, lord=None, enemies=[HIS])
    scene = s["scene"]()
    way, costs = scene.way, lambda tiles: scene.costs(tiles, strike.PRICE)
    straight, beside = along(station, goal), along(station, (210, 201), (222, 201), goal)
    longer = straight + along(goal, (222, 212)) + along((222, 212), goal)
    left = costs(straight)
    assert left < costs(beside) < cover.MORE * left < costs(longer) < cover.MORE * costs(squad.walk)

    def leads_to(tiles):
        """Whether he hears of the last station when the game leads him there over these."""
        scene.way = lambda kind, one, other: (
            types.SimpleNamespace(tiles=tiles) if other == goal else way(kind, one, other)
        )
        return strikes._leads(s, squad)(station, 1)

    assert (leads_to(beside), leads_to(longer)) == (2, 1)


def test_a_way_chosen_anew_sends_nobody_back():
    # one of them is far ahead when she looks for the way of the one in the middle once more
    men = ring(5, (170, 200)) | {200: (OUT[0] - strike.NEARLY - 1, 200)}
    strikes = on_the_way(men, tick=LATE - strike.PLANS)
    # and what they were told on the old way says nothing on the new one
    strikes.squads[0].at = dict.fromkeys(men, 0)
    orders = strikes.decide(picture(men))
    (squad,) = strikes.squads
    assert squad.planned == LATE and squad.walk[0][0] < 175 and len(squad.route) > 1
    assert goes_to(orders) == dict.fromkeys(men, squad.gather)


def test_who_has_no_way_to_his_station_goes_where_there_is_one():
    route = [(200, 200), (240, 220)]
    strikes = on_the_way([101], route)
    s = picture({101: HOME}, lord=None, enemies=[HIS])
    scene, way = s["scene"](), s["scene"]().way
    scene.way = lambda kind, one, other: None if other == route[0] else way(kind, one, other)
    assert goes_to(strikes.decide(s)) == {101: route[1]}
    # and with none to any of them he keeps to the next one
    strikes = on_the_way([101], route)
    scene.way = lambda *_a: None
    assert goes_to(strikes.decide(s)) == {101: route[0]}


def test_when_the_looks_lie_farther_apart_they_hear_earlier_where_to_go_on_to():
    """Daniel plays at more than twice the speed of the trials: until the next look a man gets so much farther, and most of all one
    who runs."""
    his, men = house(1, GRANARY, (242, 214)), {101: (230, 216)}
    for gap, on in ((30, 4), (60, 6), (110, 10), (900, strike.AHEAD_AT_MOST)):
        strikes = squad_at_work(men)
        strikes.decide(picture(men, houses=(), tick=LATE - gap))
        strikes.decide(picture(men, houses=(), tick=LATE))
        strikes.goal, strikes.house = {101: ("house", 1)}, {1: his}
        for off, stations in ((on, 1), (on + 1, 2)):
            strikes.path = {101: [(230 + off, 216), (241, 216)]}
            strikes._step(picture(men, houses=[his]), 101, one_of())
            assert len(strikes.path[101]) == stations, (gap, off)


def test_they_wait_for_each_other_before_his_castle():
    near, far = (OUT[0] - strike.THERE, 200), (180, 200)
    strikes = on_the_way(range(101, 111))
    men = ring(7, near) | ring(3, far, first=108)
    assert why(strikes.decide(picture(men))) == {"strike_gathers": 10}
    assert not strikes.squads[0].inside
    men = ring(8, near) | ring(2, far, first=109)
    strikes.decide(picture(men, tick=LATE + 30))
    assert strikes.squads[0].inside
    # the ones who are late are waited for a month, and then no more
    slow, men = on_the_way(range(101, 111)), ring(1, near) | ring(9, far, first=102)
    for later, inside in ((0, False), (strike.WAIT - 1, False), (strike.WAIT, True)):
        slow.decide(picture(men, tick=LATE + later))
        assert slow.squads[0].inside is inside, later


def test_when_somebody_comes_so_near_that_he_sees_them_they_wait_farther_back():
    men = ring(3, OUT) | ring(7, (180, 200), first=104)
    strikes, near = on_the_way(men), {500: (SPEARMAN, (OUT[0] + 20, 200))}
    orders = strikes.decide(picture(men, foes=near))
    (squad,), scene = strikes.squads, picture(men, foes=near)["scene"]()
    assert not scene.hidden(OUT) and scene.hidden(squad.gather)
    assert 0 < apart(squad.gather, OUT) <= 12, "no farther than it takes"
    # those who are there and those who are still coming hear of the same tile
    assert told(orders) == {("move", squad.gather): 10} and not squad.inside
    # when he is gone they stay there, and wait for the others
    strikes.decide(picture(ring(3, squad.gather) | ring(7, (190, 200), first=104), tick=LATE + 60))
    assert strikes.squads[0].gather == squad.gather and not squad.inside
    # while all of them are still far away nothing is known of who will stand there then
    far = ring(10, (OUT[0] - strike.NEARLY - 1, 200))
    strikes = on_the_way(far)
    strikes.decide(picture(far, foes=near))
    assert strikes.squads[0].gather == OUT


def test_a_squad_that_never_comes_nearer_begins_all_the_same():
    lost, men = on_the_way(range(101, 107), tick=LATE), ring(6, (180, 200))
    assert lost.squads[0].far == apart(HOME, OUT)
    # every month they look for another way, but the first clock runs on
    for begun in range(LATE, LATE + 6 * strike.PLANS, 40):
        lost.decide(picture(men, tick=begun))
        if lost.squads[0].inside:
            break
    squad = lost.squads[0]
    late = squad.sent + 2 * squad.far * strike.WALK + strike.WAIT
    assert squad.sent == LATE and begun > LATE + strike.PLANS and late <= begun < late + 40


def test_they_choose_their_way_anew_only_while_all_of_them_are_far_from_him():
    for gap, anew in ((strike.NEARLY, False), (strike.NEARLY + 1, True)):
        men = ring(5, HOME) | {200: (OUT[0] - gap, 200)}
        strikes = on_the_way(men, tick=LATE - strike.PLANS)
        strikes.decide(picture(men))
        assert (strikes.squads[0].planned == LATE) is anew, gap
    # and once in a while only
    strikes = on_the_way(men, tick=LATE - strike.PLANS + 1)
    strikes.decide(picture(men))
    assert strikes.squads[0].planned < LATE
    # when the way left is shorter than the one they had, the time they may take begins anew
    for far, sent in ((5000, LATE), (10, LATE - strike.PLANS)):
        strikes = on_the_way(men, tick=LATE - strike.PLANS)
        strikes.squads[0].far = far
        strikes.decide(picture(men))
        assert strikes.squads[0].sent == sent and strikes.squads[0].far <= far


def test_most_of_them_keep_on_while_some_tear_down_what_lies_beside_the_way():
    farms = [house(30 + n, FARM, (175 + 11 * n, 204)) for n in range(3)]
    men = {101 + n: (170 + 3 * n, 202) for n in range(10)}
    strikes = on_the_way(men)
    orders = strikes.decide(picture(men, houses=farms))
    assert sum(at_houses(strikes).values()) == 2, "a fifth of them at most"
    assert why(orders)["strike_gathers"] == 8


def test_on_their_way_they_leave_alone_what_somebody_sees():
    men, hut = ring(10, (195, 200)), house(30, HUT, (206, 200))
    alone = on_the_way(men)
    alone.decide(picture(men, houses=[hut]))
    assert at_houses(alone) == {30: 1}
    watched = on_the_way(men)
    watched.decide(picture(men, houses=[hut], foes={500: (SPEARMAN, (226, 200))}))
    assert at_houses(watched) == {}
    # and on the way to his lord they lose no time
    for what, stops in (("lord", {}), ("houses", {30: 1})):
        strikes = on_the_way(men)
        strikes.squads[0].aim = goes_for(what, 10)
        strikes.decide(picture(men, houses=[hut]))
        assert at_houses(strikes) == stops, what
    # one side of it out of sight is enough
    half = on_the_way(men)
    s = picture(men, houses=[hut])
    scene, west = s["scene"](), [(205, 200), (205, 201), (205, 202)]
    scene.level[:] = bytes(len(scene.level))
    for _, tile in scene.sides(hut):
        scene.level[cover.ways.cell(tile)] = tile not in west
    half.decide(s)
    ((man, goal),) = half.goal.items()
    assert goal == ("house", 30) and half.tiles[man][-1] in west


def test_who_is_far_from_a_house_beside_the_way_does_not_go_back_to_it():
    hut = house(30, HUT, (206, 200))
    # the one who is near has an enemy to meet, the others are 25 tiles on
    men = {101: (200, 200)} | ring(9, (231, 200), first=110)
    strikes = on_the_way(men, route=[(262, 200)])
    s = picture(men, houses=[hut], foes=comes(3, at=(200, 200)), lord=None, enemies=[HIS])
    strikes.decide(s)
    assert strikes.goal == {101: ("foe", 500)}


def test_a_house_somebody_is_at_already_is_none_of_a_wave():
    men, hut = ring(10, (205, 200)), house(30, HUT, (216, 200))
    strikes = on_the_way(men)
    strikes.decide(picture(men, houses=[hut]))
    assert strikes.squads[0].inside and at_houses(strikes) == {30: 1}


def test_who_is_at_work_beside_the_way_has_not_gathered():
    men = ring(7, OUT) | {110: (215, 204)} | ring(2, (180, 200), first=120)
    strikes, farm = on_the_way(men), house(5, FARM, (216, 205))
    strikes.goal, strikes.path = {110: ("house", 5)}, {110: [(215, 206)]}
    strikes.house, strikes.tiles, strikes.back = {5: farm}, {110: [(215, 206)]}, {110: []}
    strikes.decide(picture(men, houses=[*CASTLE, farm]))
    assert not strikes.squads[0].inside, "seven of ten stand there"


# --- a wave ---


def test_each_of_them_gets_a_house_of_his_own_and_sneaks_to_his_last_tile_out_of_sight():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    s = picture(men, foes=ONE_ARCHER)
    orders = strikes.decide(s)
    assert at_houses(strikes) == {1: 1, 2: 1, 3: 1, 4: 1, 6: 1}
    assert {verb for _u, verb, *_rest in orders} == {"move"}
    assert set(why(orders)) <= {"strike_covers", "strike_waits"}
    scene = s["scene"]()
    assert all(scene.hidden(strikes.path[nr][-1]) for nr in men)
    assert all(not scene.hidden(tile) for nr in men for tile in strikes.tiles[nr][1:])
    assert strikes.squads[0].wave == "gathers"
    # in from there, and out again the way he came
    for nr in men:
        assert strikes.tiles[nr][0] == strikes.path[nr][-1] == strikes.back[nr][-1]
        assert strike.off(strikes.tiles[nr][-1], strikes.house[strikes.goal[nr][1]]) == 1
        assert strikes.back[nr] == strikes.tiles[nr][::-1]
    ((enemy, going, count, gain),) = strikes.waves
    assert (enemy, going, count) == (HIS, sorted(men), {1: 1, 2: 1, 3: 1, 4: 1, 6: 1})
    assert 0 < gain <= sum(h.razed for h in CASTLE if h.kind != raid.CAMP)


def test_of_a_wave_everybody_goes_to_the_tile_nearest_to_him():
    north, south = house(4, HOVEL, (238, 176)), house(5, HOVEL, (238, 222))
    # the higher number stands in the north
    men = {101: (214, 212), 102: (214, 188)}
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=[north, south]))
    assert strikes.goal == {101: ("house", 5), 102: ("house", 4)}


@pytest.mark.parametrize("near, far", [(4, 5), (5, 4)])
def test_the_nearer_man_takes_the_longer_way(near, far):
    # the last of them is at his house as early as can be
    men, huts = {101: (215, 200), 102: (190, 200)}, {near: (225, 199), far: (245, 199)}
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=[house(n, HUT, at) for n, at in huts.items()], lord=None))
    assert strikes.goal == {101: ("house", far), 102: ("house", near)}


def test_who_fights_when_a_wave_is_thought_of_is_none_of_it():
    men = ring(1, (OUT[0], OUT[1] - 30)) | ring(5, OUT, first=110)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=comes(3, at=men[101], kind=ARCHER)))
    assert strikes.goal[101] == ("foe", 500) and sum(at_houses(strikes).values()) == 5
    # and when all of them do there is none
    alone = squad_at_work([101])
    alone.decide(picture({101: men[101]}, foes=comes(3, at=men[101], kind=ARCHER)))
    assert alone.goal == {101: ("foe", 500)} and alone.squads[0].wave is None


def test_who_fights_does_not_count_for_a_storm():
    men = ring(1, (OUT[0], OUT[1] - 30)) | ring(15, OUT, first=110)
    strikes = squad_at_work(men)
    foes = {**BESIDE_HIM, 600: (ARCHER, men[101])}
    strikes.decide(picture(men, foes=foes, enemy_lords={HIS: HIS_LORD}))
    assert strikes.goal[101] == ("foe", 600) and strikes.squads[0].storm.hers == 15


def test_who_is_at_a_house_already_goes_on_there_when_the_others_begin_a_wave():
    men, farm = ring(5, OUT), house(5, FARM, (214, 205))
    strikes = squad_at_work(men)
    strikes._send(101, ("house", 5), [OUT], [OUT], [OUT])
    strikes.house[5] = farm
    strikes.decide(picture(men, houses=[*CASTLE, farm]))
    ((_enemy, going, count, _gain),) = strikes.waves
    assert strikes.goal[101] == ("house", 5) and 101 not in going and 5 not in count


def test_houses_the_men_of_her_other_places_will_surely_fell_are_none_of_a_wave():
    men = ring(5, OUT)
    for sure, others in ((1.0, False), (0.9, True)):
        strikes = squad_at_work(men)
        strikes.decide(picture(men, claimed={1: sure, 2: sure}))
        assert bool({1, 2} & set(at_houses(strikes))) == others, sure


@pytest.mark.parametrize(
    "falls, called, goes", [(0.69, False, False), (0.7, False, True), (0.1, True, True)]
)
def test_no_storm_begins_that_will_more_likely_than_not_fail_as_all_such_did(falls, called, goes):
    """01.01.2027: the seven of 25 storms at one Saladin that had begun with less than that all failed."""
    strikes = squad_at_work(ring(8, OUT))
    press = types.SimpleNamespace(
        reckoned=(0.0, falls, 0.0, 100), men=[], all=([], 8), hers=8, meets=0, brings=4
    )
    strikes._storm, strikes._pays = lambda *_told: press, lambda *_told: True
    strikes._later = lambda *_told, **_more: 0
    strikes._wave = lambda *_told: strike.Wave({}, 0.0, 0.0, 100.0, {})
    did, strikes.squads[0].called = [], called
    strikes._go_at_him = lambda *_told: did.append("storm")
    s, squad = (
        picture(ring(8, OUT), foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}),
        strikes.squads[0],
    )
    strikes._think(s, squad, strikes._houses(s, HIS))
    assert did == ["storm"] * goes


@pytest.mark.parametrize(
    "falls, now, then, wave_, hunt, away, does",
    [
        (0, 5, 4, 4, 4, 4, "_go_at_him"),
        (0, 4, 4, 4, 4, 4, "_go_at_him"),  # as much now as later: now
        (0, 4, 5, 3, 3, 3, "_go_in"),  # his lord later brings most: with the wave in the meantime
        (0, 4, 5, 0, 3, 3, None),  # there is none: they wait for the others
        (0, 4, 3, 5, 4, 4, "_go_in"),
        (0, 4, 3, 5, 6, 4, "_go_hunting"),
        (0, 4, 3, 5, 5, 4, "_go_in"),
        (0, 4, 6, 0, 5, 4, None),
        (0, 4, 3, 5, 5, 6, "_turn"),
        (0, 4, 3, 0, 0, 4, "_go_at_him"),  # another castle has to bring more, not as much
        (0, -1, 0, 0, 0, 0, None),
        # source: 20261230T121929Z strike_thinks at 2865, all rates in hundredths of gold per tick
        (0.58, 35.4, 0, 82.0, 23.2, 0, "_go_at_him"),
        # Holding the rates fixed, the choice turns at 1 - 35.4/82.0.
        (0.57, 35.4, 0, 82.0, 23.2, 0, "_go_at_him"),
        (0.56, 35.4, 0, 82.0, 23.2, 0, "_go_in"),
        # his houses fall with him: they count only as far as he lives on, whom they hunt counts in any case
        (0.5, 4, 3, 7, 3, 3, "_go_at_him"),
        (0.5, 4, 3, 9, 3, 3, "_go_in"),
        (1, 4, 3, 99, 3, 3, "_go_at_him"),
        (1, 4, 5, 9, 3, 3, "_go_in"),
        (1, 4, 3, 0, 5, 3, "_go_hunting"),
    ],
)
@pytest.mark.usefixtures("any_chance")
def test_they_do_what_brings_most_for_a_tick(falls, now, then, wave_, hunt, away, does):
    men, did = ring(8, OUT), []
    strikes = squad_at_work(men)
    press = types.SimpleNamespace(
        reckoned=(0.0, falls, 0.0, 100), men=[], meets=0, brings=now, all=([], 0)
    )
    strikes._storm = lambda *_told: press
    strikes._pays = lambda *_told: now > 0
    strikes._later = lambda *_told, **_more: then
    count = {1: 1} if wave_ else {}
    strikes._wave = lambda *_told: strike.Wave(count, wave_ * 100, 0.0, 100.0, {})
    strikes._prey = lambda *_told: {600: LORD_AT}
    strikes._hunt = lambda *_told: (hunt, "those")
    strikes._elsewhere = lambda *_told: (away, types.SimpleNamespace(rate=away))
    for name in ("_go_at_him", "_go_hunting", "_go_in", "_turn"):
        setattr(strikes, name, lambda *_told, _name=name: did.append(_name))
    s, squad = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}), strikes.squads[0]
    strikes._think(s, squad, strikes._houses(s, HIS))
    assert did == ([does] if does else [])
    # that is what these eight have found there, and from afar it is worth no more to them (_elsewhere)
    assert strikes.found == {HIS: (LATE, 8, max(now, then, wave_, hunt))}
    if not does:  # nothing here is worth it - or it is worth waiting for
        assert squad.poor == (then <= 0) and strikes.aims.bare == {HIS: (LATE + strike.AVOIDED, 8)}


def test_what_wounded_men_find_there_is_what_so_many_fewer_have_found():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, health=dict.fromkeys(men, strike.FULL / 2)))
    [(tick, found_by, _rate)] = strikes.found.values()
    assert (tick, found_by) == (LATE, 4)


def test_who_waits_far_from_his_keep_goes_in_all_the_same():
    far = (KEEP[0] - strike.FIELD_ROUND - 12, 200)
    men = ring(3, far)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    assert sum(at_houses(strikes).values()) == 3


def test_who_stands_at_his_tile_already_stays_there_and_a_house_out_of_sight_needs_no_dash():
    men = ring(1, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    at = strikes.path[101][-1]
    there = squad_at_work([101])
    orders = there.decide(picture({101: at}))
    assert there.path[101] == [at] and why(orders) == {"strike_waits": 1}
    # nobody sees this hut: he waits beside it and strikes
    men, hut = ring(1, OUT), house(9, HUT, (224, 160))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=[hut]))
    beside = strikes.path[101][-1]
    assert strikes.entry[101][:2] == [[beside], 1] and strike.off(beside, hut) == 1


@pytest.mark.usefixtures("any_chance")
def test_a_wave_whose_men_all_have_to_fight_is_over():
    men = ring(2, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    assert strikes.squads[0].wave == "gathers"
    strikes.decide(picture(men, foes=comes(3), tick=LATE + 30))
    assert set(strikes.goal.values()) == {("foe", 500)} and strikes.squads[0].wave is None


def test_a_wave_for_which_nobody_waits_any_more_has_begun():
    # who should have waited is dead
    strikes = squad_at_work([101])
    strikes.squads[0].wave = "gathers"
    strikes._begin(picture([101]), strikes.squads[0])
    assert strikes.squads[0].wave == "works"


def test_when_a_wave_is_done_they_think_of_the_next_one_before_they_leave():
    """Houses are left here, and there are others at the next castle."""
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.squads[0].wave, strikes.rests = "works", dict.fromkeys(men, LATE)  # all are done
    for later, wave in ((0, None), (strike.RESTS - 1, None), (strike.RESTS, "gathers")):
        s = picture(men, houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER], tick=LATE + later)
        orders = strikes.decide(s)
        assert strikes.squads[0].wave == wave and len(strikes.squads) == 1, later
        assert "strike_holds" not in why(orders)


def test_who_has_gathered_before_somebodys_eyes_goes_out_of_sight_first():
    seen = (240, 206)
    men = ring(5, seen)
    strikes = on_the_way(men, route=[seen], tick=LATE - 2 * strike.WAIT)
    orders = strikes.decide(picture(men))
    assert strikes.squads[0].inside and strikes.squads[0].wave is None
    assert why(orders) == {"strike_leaves": 5}


def test_nobody_goes_in_before_the_others_are_there():
    men = ring(5, OUT)
    strikes = together(squad_at_work(men))
    play(strikes, men, lambda _o: strikes.squads[0].wave == "works", foes=ONE_ARCHER)
    # who is no entry any more has gone on from there
    ready = [
        nr
        for nr in men
        if nr not in strikes.entry or apart(men[nr], strikes.path[nr][-1]) <= strike.AHEAD
    ]
    assert len(ready) >= march.TOGETHER * len(men) and strikes.razes == set()


def test_all_who_wait_there_come_to_their_houses_at_the_same_time():
    men = ring(5, OUT)
    strikes, came, ready = together(squad_at_work(men)), {}, set()

    def seen(_orders):
        if strikes.squads[0].wave == "works" and not ready:
            # the wave begins when four of five are there: the fifth is still on his way to his tile
            ready.update(nr for nr in men if apart(men[nr], strikes.tiles[nr][0]) <= strike.AHEAD)
        came.update({nr: play.tick for nr in strikes.razes if nr not in came})
        return len(came) == 5

    play(strikes, men, seen, foes=ONE_ARCHER)
    came = [came[nr] for nr in ready]
    assert len(came) >= 4 and max(came) - min(came) <= strike.ROUND, came


def test_the_whole_castle_falls_and_then_they_are_out_of_sight_again():
    men = ring(5, OUT)
    strikes = squad_at_work(men)

    def out(_orders):
        hidden = all(map(play.scene.hidden, men.values()))
        return len(play.houses) == 1 and hidden and strikes.squads[0].over

    orders = play(strikes, men, out, foes=ONE_ARCHER)
    assert strikes.tally["razed"] == {GRANARY: 2, MARKET: 1, POST: 1, HOVEL: 1}
    assert set(why(orders)) == {"strike_holds"} and strikes.tally["lost"] == 0


def test_when_somebody_shoots_at_one_who_waits_they_go_in_at_once():
    men = ring(5, OUT)
    strikes, foes = together(squad_at_work(men)), ONE_ARCHER
    strikes.decide(picture(men, foes=foes))
    first = min(men, key=lambda nr: apart(men[nr], strikes.path[nr][-1]))
    men[first] = strikes.path[first][-1]
    strikes.decide(picture(men, foes=foes, tick=LATE + 30))
    assert strikes.squads[0].wave == "gathers", "one of five is there"
    near = {**foes, 501: (ARCHER, (men[first][0] + 15, men[first][1]))}
    strikes.decide(picture(men, foes=near, tick=LATE + 60))
    assert strikes.squads[0].wave == "works"


def test_who_is_told_to_go_in_while_he_is_on_his_way_to_his_tile_goes_there_first():
    men = ring(1, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=ONE_ARCHER))
    at, dash = strikes.path[101][-1], strikes.entry[101][0]
    strikes.entry[101][2], strikes.path[101] = LATE, [at]
    here = (at[0] - strike.AHEAD - 1, at[1])
    assert strikes._step(picture({101: here}), 101, one_of()) == ("move", at, "strike_covers")
    # before it is his turn he waits there
    near = (at[0] - strike.AHEAD, at[1])
    waits = strikes._step(picture({101: near}, tick=LATE - 1), 101, one_of())
    assert waits == ("move", at, "strike_waits")
    assert strikes._step(picture({101: near}), 101, one_of()) == ("move", dash[0], "strike_covers")
    assert strikes.entry == {}


def test_who_is_out_of_sight_holds_when_nothing_is_worth_it_any_more_and_waits_otherwise():
    strikes = squad_at_work([101])
    strikes.goal, strikes.path = {101: ("out", OUT)}, {101: [OUT]}
    for over, reason in ((False, "strike_waits"), (True, "strike_holds")):
        assert strikes._step(picture({101: OUT}), 101, one_of(over)) == ("move", OUT, reason)
    far = (OUT[0] - strike.THERE - 1, OUT[1])
    assert strikes._step(picture({101: far}), 101, one_of()) == ("move", OUT, "strike_leaves")


def at_his_lord(near, over=False):
    """(Her strikes with one man on the last stretch to his lord, so many tiles from him, the squad he is in, where he is)."""
    strikes, here = squad_at_work([101]), (LORD_AT[0] - near, LORD_AT[1])
    strikes.goal, strikes.path = {101: ("lord", HIS_LORD)}, {101: [LORD_AT]}
    return strikes, one_of(storm=types.SimpleNamespace(over=over, door=None)), {101: here}


def test_who_was_never_sent_at_an_enemy_runs_to_his_lord_and_hears_only_there_that_he_is_to_strike():
    # the order to strike makes him walk: 16 ticks for a tile instead of 12
    strikes, squad, men = at_his_lord(strike.STRUCK_FROM + 1)
    assert strikes._step(picture(men, unsent=[101]), 101, squad) == ("move", LORD_AT, "strike_lord")
    assert strikes.charges == {101: LORD_AT}  # her quick hand has to know it
    # who has heard such an order before gets it at once, and he is none of those any more
    assert strikes._step(picture(men), 101, squad) == ("attack", HIS_LORD, "strike_lord")
    assert strikes.charges == {}
    strikes, squad, men = at_his_lord(strike.STRUCK_FROM)
    assert strikes._step(picture(men, unsent=[101]), 101, squad)[0] == "attack"


def test_over_a_wall_no_order_to_walk_leads_him():
    strikes, squad, men = at_his_lord(20, over=True)
    assert strikes._step(picture(men, unsent=[101]), 101, squad) == (
        "attack",
        HIS_LORD,
        "strike_lord",
    )
    assert strikes.charges == {}


def test_who_gets_another_goal_runs_to_no_lord_any_more():
    strikes, squad, men = at_his_lord(20)
    strikes._step(picture(men, unsent=[101]), 101, squad)
    strikes._send(101, ("out", OUT), [OUT])
    assert strikes.charges == {}


def test_most_of_them_have_to_run_for_a_storm_to_be_reckoned_with_men_who_run():
    men = [101, 102, 103, 104]
    paces = [strike.Strikes._pace({"unsent": men[:n]}, men) for n in range(5)]
    assert paces == [strike.PACE] * 3 + [assassin.RUN] * 2
    assert strike.Strikes._pace({}, men) == strike.PACE


@pytest.mark.parametrize(("unsent", "pace"), [((), strike.PACE), (range(101, 113), assassin.RUN)])
def test_a_storm_is_reckoned_at_the_pace_of_those_who_go_in(unsent, pace):
    men, paces = ring(12, OUT), []
    strikes = knows(squad_at_work(men), (12, 1500, 0.5, 9.0))
    castle = strikes.aims.castle
    strikes.aims.castle = lambda *told, **how: paces.append(how["pace"]) or castle(*told, **how)
    him = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, houses=(), stake=9000)
    strikes.decide(picture(men, unsent=list(unsent), **him))
    press = strikes.squads[0].storm
    assert paces and set(paces) == {pace}
    assert press and press.castle.step == pace


def test_who_strikes_at_a_house_stays_at_it():
    # the others push him a tile or two aside: he is not told to walk again
    strikes = at_work({101: BESIDE}, 1)
    aside = picture({101: (BESIDE[0] - 5, BESIDE[1])})
    assert strikes._step(aside, 101, one_of()) == ("raze", 1, "strike_house")
    strikes.razes = set()
    assert strikes._step(aside, 101, one_of()) == ("move", BESIDE, "strike_covers")
    # and who stands idle two tiles from the tile that was chosen for him strikes from there
    strikes.path[101], stopped = [(BESIDE[0], BESIDE[1] - 2)], {101: (BESIDE[0] - 2, BESIDE[1])}
    assert strikes._step(picture(stopped), 101, one_of())[0] == "move"
    assert strikes._step(picture(stopped, idle=[101]), 101, one_of())[0] == "raze"


def test_whoever_does_not_come_to_his_tile_is_not_waited_for_for_ever():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    squad = strikes.squads[0]
    walks = strike.PACE * max(apart(OUT, strikes.path[nr][-1]) for nr in men)
    assert squad.limit >= LATE + walks + strike.RESTS
    strikes.decide(picture(men, tick=squad.limit - 1))
    assert squad.wave == "gathers"
    strikes.decide(picture(men, tick=squad.limit))
    assert squad.wave == "works"


def all_around(archers, at=(249, 214)):
    """So many archers in a ring around a tile: no side of a house there is out of their line."""
    x, y = at
    ring_of = [
        (x - 9, y - 9),
        (x + 9, y + 9),
        (x - 9, y + 9),
        (x + 9, y - 9),
        (x, y - 9),
        (x, y + 9),
    ]
    return {500 + n: (ARCHER, ring_of[n % 6]) for n in range(archers)}


ASIDE = (208, 200)  # out of the sight of all of these, too


def test_when_a_wave_costs_more_than_it_brings_nobody_goes():
    men, hut = ring(2, ASIDE), [house(9, HUT, (247, 212))]
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, foes=all_around(30), houses=hut))
    assert at_houses(strikes) == {} and set(why(orders)) == {"strike_holds"}
    squad = strikes.squads[0]
    assert squad.poor and squad.wave is None
    # his archers are gone: the next time they think of it, it is worth it
    strikes.decide(picture(men, houses=hut, tick=LATE + strike.WAVES - 1))
    assert at_houses(strikes) == {}
    strikes.decide(picture(men, houses=hut, tick=LATE + strike.WAVES))
    assert at_houses(strikes) == {9: 1} and not squad.poor


def test_what_is_too_dear_for_one_of_them_they_do_all_together():
    huts = [house(20 + n, HOVEL, (238 + 5 * n, 212)) for n in range(5)]
    foes, one, five = all_around(12), ring(1, ASIDE), ring(5, ASIDE)
    alone, together = squad_at_work(one), squad_at_work(five)
    alone.decide(picture(one, foes=foes, houses=huts))
    together.decide(picture(five, foes=foes, houses=huts))
    assert at_houses(alone) == {}
    assert len(at_houses(together)) >= 4


def test_they_wait_until_most_of_them_are_out_of_sight():
    men = ring(3, OUT) | ring(3, (240, 206), first=111)
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men))
    assert strikes.squads[0].wave is None and at_houses(strikes) == {}
    assert why(orders)["strike_leaves"] == 3
    # some do not get out of sight: a month later the others do not wait any longer
    strikes.decide(picture(men, tick=LATE + strike.WAIT))
    assert strikes.squads[0].wave == "gathers"


def one_is_done(men, houses):
    """In the middle of a wave: 102 strikes at the granary, 101 has nothing to do any more."""
    strikes = squad_at_work(men)
    strikes.squads[0].wave = "works"
    strikes.goal, strikes.house = {102: ("house", 1)}, {1: houses[0]}
    strikes.path, strikes.tiles, strikes.back = {102: [(241, 215)]}, {102: [(241, 215)]}, {102: []}
    strikes.razes = {102}
    return strikes


def test_who_is_done_goes_on_to_the_next_house_while_the_others_are_at_work():
    men = {101: (241, 189), 102: (241, 215)}
    houses = [house(1, GRANARY, (242, 214)), house(8, HOVEL, (242, 180))]
    strikes = one_is_done(men, houses)
    strikes.decide(picture(men, houses=houses, foes=ONE_ARCHER))
    assert strikes.goal[101] == ("house", 8)


def test_who_is_done_goes_from_station_to_station():
    men, houses = {101: (230, 200)}, {8: house(8, HOVEL, (242, 180))}
    for some in (lambda way, *_: [way[4], way[-1]], lambda way, *_: []):
        strikes, s = squad_at_work(men), picture(men, houses=houses.values(), lord=None)
        scene = s["scene"]()
        scene.stations = some
        strikes._next(dict(s, scene=lambda scene=scene: scene), strikes.squads[0], houses)
        tiles = strikes.tiles[101]
        assert strikes.path[101] == (some(tiles) or [tiles[-1]])


def test_who_goes_on_reckons_with_the_shooters_the_others_have_on_them():
    men = {101: (241, 189), 102: (241, 215)}
    houses = [house(1, GRANARY, (242, 214)), house(8, HOVEL, (242, 180))]
    strikes, s, seen = one_is_done(men, houses), picture(men, houses=houses, foes=all_around(6)), []
    scene = s["scene"]()
    tree = scene.tree
    scene.tree = lambda *a, **more: seen.append(more) or tree(*a, **more)
    strikes._next(dict(s, scene=lambda: scene), strikes.squads[0], s["houses"])
    drawn = scene.shoot(scene.marks(men[102]))
    assert seen[-1]["drawn"] == drawn != 0 and seen[-1]["share"] == 1 / 2


def test_who_fights_an_enemy_with_the_number_of_a_house_does_not_count_there():
    men, hut = {101: (230, 216), 102: (232, 216)}, {9: house(9, HUT, (240, 214))}
    strikes = squad_at_work(men)
    strikes.goal, strikes.path = {102: ("foe", 9)}, {102: [men[102]]}
    strikes.tiles, strikes.back = {102: [men[102]]}, {102: []}
    strikes._next(picture(men, houses=hut.values(), lord=None), strikes.squads[0], hut)
    assert strikes.goal[101] == ("house", 9)


def test_who_is_done_leaves_when_nothing_is_worth_it_any_more():
    men = {101: (243, 205), 102: (241, 215)}
    houses = [house(1, GRANARY, (242, 214)), house(8, HUT, (257, 212))]
    strikes = one_is_done(men, houses)
    s = picture(men, houses=houses, foes=all_around(30))
    orders = strikes.decide(s)
    assert strikes.goal[101][0] == "out" and s["scene"]().hidden(strikes.goal[101][1])
    assert why(orders) == {"strike_house": 1, "strike_leaves": 1}


def test_so_many_new_goals_at_one_look():
    number = strike.GOALS + 3
    many = {n: house(n, HUT, (200 + 5 * (n % 5), 150 + 6 * (n // 5))) for n in range(1, number + 1)}
    men = ring(number, (210, 175))
    strikes = squad_at_work(men)
    strikes._next(picture(men, houses=many.values(), lord=None), strikes.squads[0], many)
    assert sum(at_houses(strikes).values()) == strike.GOALS
    # as many as may have a goal at a time
    strikes = squad_at_work(men)
    s = picture(men, houses=many.values(), lord=None)
    strikes._next(s, strikes.squads[0], many, most=2)
    assert len(strikes.goal) == 2


def test_a_second_man_comes_only_when_he_is_there_in_time():
    big, near, far = {1: house(1, BARRACKS, (242, 214))}, (241, 216), (200, 216)
    for tile, both in ((near, True), (far, False)):
        men = {101: near, 102: tile}
        strikes = squad_at_work(men)
        strikes.goal, strikes.razes, strikes.house = {101: ("house", 1)}, {101}, dict(big)
        strikes.path, strikes.tiles, strikes.back = {101: [near]}, {101: [near]}, {101: []}
        strikes._next(picture(men, houses=big.values(), lord=None), strikes.squads[0], {1: big[1]})
        assert (102 in strikes.goal) is both
        assert not both or strikes.tiles[102][-1] != near, "there the first one stands"


def test_who_is_done_takes_no_side_from_which_nobody_got_a_blow_in():
    men, hut = ring(1, (230, 216)), {9: house(9, HUT, (240, 214))}
    s, west = picture(men, houses=hut.values(), lord=None), [(239, 214), (239, 215), (239, 216)]
    for vain, left in (([], west), (west, None), ([t for _, t in s["scene"]().sides(hut[9])], ())):
        strikes = squad_at_work(men)
        strikes.vain = {9: vain}
        strikes._next(s, strikes.squads[0], hut)
        if left == ():
            assert strikes.goal == {}, "no side is left"
        else:
            assert (strikes.tiles[101][-1] in west) is (left == west)


def test_who_finds_nothing_beside_his_way_or_no_goal_was_left_does_not_rest():
    men, hut = ring(1, ASIDE), {9: house(9, HUT, (247, 212))}
    s = picture(men, foes=all_around(30), houses=hut.values())
    for near, rests in ((strike.NEAR_BY, {}), (None, {101: LATE})):
        strikes = squad_at_work(men)
        strikes._next(s, strikes.squads[0], hut, near=near)
        assert strikes.goal == {} and strikes.rests == rests
    # as many as may get a goal at one look have one: the others are thought of at the next one
    number = strike.GOALS + 3
    many = {n: house(n, HUT, (200 + 5 * (n % 5), 150 + 6 * (n // 5))) for n in range(1, number + 1)}
    men = ring(number, (210, 175))
    strikes = squad_at_work(men)
    strikes._next(picture(men, houses=many.values(), lord=None), strikes.squads[0], many)
    assert strikes.rests == {}


def test_of_two_men_at_one_hut_only_the_one_who_found_nothing_rests():
    men, hut = {101: (238, 214), 102: (236, 214)}, {9: house(9, HUT, (240, 214))}
    strikes = squad_at_work(men)
    strikes._next(picture(men, houses=hut.values(), lord=None), strikes.squads[0], hut)
    (at_it,) = strikes.goal
    assert strikes.rests == {(set(men) - {at_it}).pop(): LATE}


def test_who_found_nothing_worth_it_looks_again_after_a_while_only():
    men, hut = ring(1, ASIDE), {9: house(9, HUT, (247, 212))}
    strikes = squad_at_work(men)
    # thirty archers around it, then nobody any more
    for later, foes, goes in (
        (0, all_around(30), False),
        (strike.RESTS - 1, {}, False),
        (strike.RESTS, {}, True),
    ):
        s = picture(men, foes=foes, houses=hut.values(), tick=LATE + later)
        strikes._next(s, strikes.squads[0], hut)
        assert (101 in strikes.goal) is goes, later


def goes_at_it(archers, mate=False, health=None, at=ASIDE):
    """Whether a man who is done goes at a hut with so many archers around it."""
    men, near = {101: at}, (246, 213)
    houses = {9: house(9, HUT, (247, 212)), 1: house(1, GRANARY, (242, 214))}
    if mate:
        men[102] = near
    strikes = squad_at_work(men)
    if mate:
        strikes.goal, strikes.razes, strikes.house = {102: ("house", 1)}, {102}, dict(houses)
        strikes.path, strikes.tiles, strikes.back = {102: [near]}, {102: [near]}, {102: [near]}
    s = picture(men, foes=all_around(archers), houses=houses.values(), health=health or {})
    strikes._next(s, strikes.squads[0], {9: houses[9]})
    return 101 in strikes.goal


def test_who_is_done_goes_by_the_fire_it_costs_all_of_them_more():
    south = (258, 226)
    assert goes_at_it(3, at=south) and not goes_at_it(4, at=south)
    # when somebody is at work there at whom they shoot already it costs less
    assert goes_at_it(5, mate=True, at=south) and not goes_at_it(6, mate=True, at=south)
    # who has little left does not live to see it fall
    assert not goes_at_it(1, health={101: 100}) and goes_at_it(0, health={101: 100})
    # and who stands in the fire loses hardly more by it than by leaving
    assert goes_at_it(11, at=(246, 211)) and not goes_at_it(12, at=(246, 211))


def test_the_next_one_goes_by_the_fire_that_the_ones_before_him_draw():
    # nobody goes at the hut alone under two archers
    men, houses = ring(3, ASIDE), [house(1, GRANARY, (242, 214)), house(9, HUT, (247, 212))]
    strikes = squad_at_work(men)
    s = picture(men, foes=all_around(2), houses=houses)
    strikes._next(s, strikes.squads[0], {h.number: h for h in houses})
    assert at_houses(strikes) == {1: 2, 9: 1}


class Row:
    """Tiles in a row: what stands east of `edge` is seen, by a shooter for each tile, and a tick there costs 1 + x."""

    def __init__(self, edge=4):
        self.edge = edge

    def hidden(self, tile):
        return tile[0] <= self.edge

    def marks(self, tile):
        return 0 if self.hidden(tile) else 1 << tile[0]

    def exactly(self, tile):
        return {(6, 0): 9.0, (7, 0): 1.0, (8, 0): 1.0, (9, 0): 5.0}[tile]

    def out(self, tile, price, waits=True):
        return [tile, "out"]


class Costs:
    """A tree whose ways lead along the row; tiles with a negative x are not on it."""

    def cost(self, tile):
        return None if tile[0] < 0 else 100.0 * tile[0]

    def way(self, tile):
        return [(x, tile[1]) for x in range(tile[0] + 1)]


def test_the_best_side_of_a_house_costs_least_the_way_and_the_work_together():
    sides = [(0.0, (6, 0)), (0.0, (7, 0)), (0.0, (8, 0)), (2.0, (9, 0)), (0.0, (-1, 0))]

    def best(ticks, number=1):
        return strike.Strikes._best(Row(), Costs(), sides, 1.0, ticks, number)

    # so little to do that the way counts, and then so much that the fire there does
    assert best(1) == [(6, 0)]
    assert best(100) == [(7, 0)] and best(100, 2) == [(7, 0), (8, 0)]
    # the quick look says that nobody sees them on the first three; the others are not looked at exactly
    assert best(100, 4) == [(7, 0), (8, 0), (9, 0), (6, 0)] and strike.CHECKED == 3
    assert strike.Strikes._best(Row(), Costs(), sides[-1:], 1.0, 100, 1) == []


def test_out_of_the_castle_they_go_the_way_of_the_wave_or_the_one_they_came():
    squad = strike.Squad([101], HIS, [(0, 0)], LATE)
    out, came = strike.Strikes._out_of, [(x, 1) for x in range(3, 8)]
    assert out(Row(), squad, (7, 0), came) == [(7, 1), (6, 1), (5, 1), (4, 1)]
    squad.tree = Costs()
    assert out(Row(), squad, (7, 0), came) == [(7, 0), (6, 0), (5, 0), (4, 0)]
    # no way of the tree leads here; no tile of his own way was out of sight; nobody knows a way
    assert out(Row(), squad, (-1, 0), came) == [(7, 1), (6, 1), (5, 1), (4, 1)]
    for way in (came[2:], None):
        assert out(Row(), squad, (-1, 0), way) == [(-1, 0), "out"]


def test_who_shoots_at_a_man_from_now_on():
    strikes, tiles, seen = strike.Strikes(), [(x, 0) for x in range(9)], Row(-1).marks
    s = picture({101: (5, 1)})
    each, hut = strike.EACH, house(9, HUT, (9, 0))
    strikes.path, strikes.back = {101: [tiles[-1]]}, {101: tiles[::-1]}
    strikes.tiles, strikes.house = {101: tiles}, {9: hut}
    home = [seen(tile) for tile in tiles[::-1][::each]]
    strikes.goal = {101: ("house", 9)}
    s["houses"] = {9: hut}
    rounds = strike.blows_for(hut) * strike.ROUND
    came = [seen(tile) for tile in tiles[6::each]]  # from the last of the tiles beside him on
    before = strikes._before(s, Row(-1), 101)
    assert before == came + [seen(tiles[-1])] * strike.steps_of(rounds) + home
    # two of them have done with it in half the time
    strikes.goal[102] = ("house", 9)
    work = len(strikes._before(s, Row(-1), 101)) - len(came) - len(home)
    assert work == strike.steps_of(rounds / 2) < strike.steps_of(rounds)
    # on his way out of sight nothing is to be done there
    strikes.goal = {101: ("out", tiles[-1])}
    assert strikes._before(s, Row(-1), 101) == came + home
    # who fights stands where he is, and who waits for the wave is not seen
    strikes.goal = {101: ("foe", 500)}
    assert strikes._before(s, Row(-1), 101) == [seen((5, 1))] * strike.FIGHTS
    strikes.goal, strikes.entry = {101: ("house", 9)}, {101: [[], 1, None]}
    assert strikes._before(s, Row(-1), 101) == []


def test_in_how_many_ticks_a_man_is_at_work():
    strikes = strike.Strikes()
    strikes.path = {101: [(10, 0), (10, 5)]}
    assert strikes._until(101, (0, 0)) == 15 * strike.PACE
    strikes.entry = {101: [[(10, 12)], 7, None]}
    assert strikes._until(101, (0, 0)) == 22 * strike.PACE
    strikes.razes = {101}
    assert strikes._until(101, (0, 0)) == -strike.ROUND / 2, "in the middle between two blows"


def test_two_men_never_stand_on_the_same_side_tile():
    big, men = [house(1, BARRACKS, (242, 214))], ring(4, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=big))
    stands = [strikes.tiles[nr][-1] for nr in strikes.goal if strikes.goal[nr][0] == "house"]
    assert len(stands) == len(set(stands)) >= 1


def test_who_is_seen_where_he_waits_goes_somewhere_else():
    men = ring(3, OUT)
    strikes = squad_at_work(men)
    s = picture(men, houses=(), idle=sorted(men))
    assert why(strikes.decide(s)) == {"strike_holds": 3}
    comes_near = {500: (SPEARMAN, (OUT[0] + strike.CLOSE + 3, OUT[1]))}
    s = picture(men, houses=(), foes=comes_near, idle=sorted(men), tick=LATE + 30)
    orders = strikes.decide(s)
    assert why(orders) == {"strike_leaves": 3}
    assert all(s["scene"]().hidden(strikes.goal[nr][1]) for nr in men)


def test_two_squads_that_become_one_go_on_at_the_soldiers_of_both():
    strikes = squad_at_work([101])
    strikes.squads.append(strike.Squad([201], HIS, [OUT], LATE, inside=True))
    strikes.squads[0].prey, strikes.squads[1].prey = {600}, {601}
    strikes._join(picture(ring(1, OUT) | ring(1, OUT, 201)))
    assert [squad.prey for squad in strikes.squads] == [{600, 601}]


def test_a_hunt_does_not_hold_the_house_wave_after_its_last_attacker_falls():
    strikes = squad_at_work([101, 102, 103])
    wave = strikes.squads[0]
    wave.wave, wave.next = "works", LATE + strike.WAVES
    before = picture(ring(3, OUT))
    strikes.house[1] = before["houses"][1]
    strikes._send(101, ("house", 1))
    hunters = strike.Squad([201], HIS, [OUT], LATE, inside=True)
    hunters.wave, hunters.hunts, hunters.prey = "gathers", True, {600}
    strikes.squads.append(hunters)
    s = picture({102: OUT, 103: OUT, 201: OUT}, tick=LATE)
    strikes._look(s)
    strikes._join(s)
    assert wave.units == [102, 103] and hunters.units == [201]
    assert wave.wave is None and wave.next == LATE
    strikes._at_his_castle(s, wave, strikes._houses(s, HIS))
    assert strikes.waves and hunters.wave == "gathers"


def test_for_a_house_that_cost_a_man_more_of_them_go_together_the_next_time():
    """Match 20270101T022057Z: four went at a hovel beside three archers, each of them alone, and it stood for 15,250 ticks."""
    men, hut = ring(6, OUT), house(5, FARM, (214, 205))
    strikes = squad_at_work([*men, 109])
    strikes._send(109, ("house", 5))
    strikes.house[5] = hut
    strikes.decide(picture(men, houses=[hut]))
    assert strikes._fell_at(5, hut) == 1 and at_houses(strikes) == {5: 2}
    # two more: then it takes four
    gone = [nr for nr, goal in strikes.goal.items() if goal == ("house", 5)]
    left = {nr: tile for nr, tile in men.items() if nr not in gone}
    strikes.decide(picture(left, houses=[hut], tick=LATE + strike.WAVES))
    assert strikes._fell_at(5, hut) == 3 and at_houses(strikes) in ({}, {5: 4})
    # another house that has got its number is none they have fallen at, and when it has fallen all is well
    assert strikes._fell_at(5, house(5, HUT, (214, 205))) == 0
    strikes._send(next(iter(left)), ("house", 5))
    strikes.decide(picture(left, houses=(), tick=LATE + 2 * strike.WAVES))
    assert strikes._fell_at(5, hut) == 0


def test_squads_at_the_same_castle_become_one():
    men = ring(4, OUT) | ring(3, (OUT[0], OUT[1] + 5), first=201)
    strikes = squad_at_work(range(101, 105))
    strikes.squads.append(strike.Squad([201, 202, 203], HIS, [OUT], LATE, walk=along(HOME, OUT)))
    strikes.squads[1].there = LATE
    strikes.decide(picture(men, houses=()))
    assert len(strikes.squads) == 2 and strikes.squads[1].inside, "they have just come"
    strikes.decide(picture(men, houses=(), tick=LATE + 30))
    assert [sorted(squad.units) for squad in strikes.squads] == [[*range(101, 105), 201, 202, 203]]
    assert strikes.struck() == {HIS: 7}
    # they think of a wave soon, though the first ones have just found that none is worth it
    first = strikes.squads[0]
    assert first.next == LATE + 30 + strike.RESTS and not first.poor
    # not those at another castle
    strikes.squads.append(strike.Squad([301], OTHER, [OUT], LATE, inside=True))
    strikes._join(picture(men))
    assert len(strikes.squads) == 2


# --- the reckonings of a wave ---


def test_the_way_from_a_man_to_his_tile_leads_over_where_the_two_ways_part():
    class Tree:
        ways = {
            (2, 0): [(0, 0), (1, 0), (2, 0)],
            (1, 2): [(0, 0), (1, 0), (1, 1), (1, 2)],
            (0, 0): [(0, 0)],
        }

        def cost(self, tile):
            return 1.0 if tile in self.ways else None

        def way(self, tile):
            return self.ways[tile]

    to = Tree.ways[1, 2]
    assert strike.through(Tree(), (2, 0), to) == [(2, 0), (1, 0), (1, 1), (1, 2)]
    assert strike.through(Tree(), (0, 0), to) == to
    assert strike.through(Tree(), (1, 2), to) == [(1, 2)]
    assert strike.through(Tree(), (1, 2), Tree.ways[0, 0]) == [(1, 2), (1, 1), (1, 0), (0, 0)]
    assert strike.through(Tree(), (9, 9), to) == [(9, 9), *to], "no way of the tree leads to him"


def test_how_many_blows_a_house_takes():
    kinds = (FARM, HOVEL, GRANARY, BARRACKS)
    assert [strike.blows_for(house(1, kind, (0, 0))) for kind in kinds] == [2, 2, 5, 8]
    # one that is known to have less left takes fewer
    assert strike.blows_for(house(1, GRANARY, (0, 0), health=90)) == 2


def test_when_a_house_falls_and_what_each_of_them_brings():
    assert strike.felled([0], 5) == (5 * strike.ROUND, [5])
    assert strike.felled([0] * 5, 5) == (strike.ROUND, [1] * 5)
    assert strike.felled([0, 0], 5) == (3 * strike.ROUND, [3, 2])
    # the second one comes after two blows of the first
    assert strike.felled([0, 2 * strike.ROUND], 5)[1] in ([3, 2], [4, 1])
    # one who comes too late for the last blow helps nothing
    assert strike.felled([0, 10 * strike.ROUND], 5) == (5 * strike.ROUND, [5, 0])
    assert strike.felled([10 * strike.ROUND, 0], 5) == (5 * strike.ROUND, [0, 5])


def test_how_far_a_tile_is_from_a_house():
    at = house(1, HOVEL, (10, 20))  # its tiles: 10 to 13 and 20 to 23
    tiles = ((9, 20), (14, 20), (10, 19), (10, 24), (13, 23), (5, 30))
    assert [strike.off(tile, at) for tile in tiles] == [1, 1, 1, 1, 0, 7]


def test_who_stands_near_each_other_shares_a_reckoning():
    at = {1: (0, 0), 2: (strike.SAME, 0), 3: (strike.SAME + 1, 0), 4: (0, 1)}
    assert strike.together([1, 2, 3, 4], at) == [[1, 2, 4], [3]]


# --- all of them at his lord ---

BESIDE_HIM = {500 + n: (SPEARMAN, (LORD_AT[0] - 2 + n, LORD_AT[1] + 2)) for n in range(4)}


def storm(
    strikes, men, until, tick=LATE, step=32, foes=BESIDE_HIM, changes=None, ground=MEADOW, **more
):
    """A storm goes on: every man walks a tile in 16 ticks where he is sent, and whoever stands beside his lord strikes at him;
    nobody strikes back. When he has fallen his keep is gone. `until(orders)` ends it, `changes(tick, foes)` gives the
    enemies of that look. Who is told to attack climbs over the walls of the `ground` when no way leads around them, here in
    as little time as a step takes. Returns the last orders."""
    left, busy, foes = strike.FIGHT["health"][LORD], set(men), dict(foes)
    for now in range(tick, tick + 6000, step):
        foes = changes(now - tick, foes) if changes else foes
        his = dict(foes=foes, enemy_lords={HIS: HIS_LORD}) if left > 0 else BEATEN
        idle = [nr for nr in men if nr not in busy]
        s = picture(men, tick=now, idle=idle, **(more | his))
        s["scene"] = ground.looks(s)
        orders = strikes.decide(s)
        storm.tick, storm.left, storm.scene = now, left, s["scene"]()
        if until(orders):
            return orders
        busy = set()
        for units, verb, what, *_ in orders:
            for nr in units:
                goal = LORD_AT if verb == "attack" and what == HIS_LORD else what
                if verb == "attack" and apart(men[nr], LORD_AT) <= 2:
                    left -= strike.FIGHT["melee"][ASSASSIN][LORD] * step
                    busy.add(nr)
                elif men[nr] != goal and verb != "raze":
                    how = dict(climbs=verb == "attack")
                    tiles = ground.lines.map.way(ASSASSIN, men[nr], goal, **how).tiles
                    men[nr] = tiles[min(step // strike.PACE, len(tiles) - 1)]
                    busy.add(nr)
    raise AssertionError("it never came to that")


def drawn_up(strikes, men, tile):
    """Whether these wait for the others a few on each tile, on this one and beside it."""
    spots = [strikes.path[nr][-1] for nr in men]
    near = all(apart(spot, tile) <= strike.FROM_IT for spot in spots)
    return near and max(map(spots.count, spots)) <= strike.ABREAST


def test_before_a_storm_only_a_few_of_them_stand_on_one_tile():
    """source: 0x0052F260 - of men on one tile each sets off later than the one before him. On 30.12.2026 41 men came to a lord over 376 ticks"""
    men = ring(46, OUT)
    strikes = squad_at_work(men)
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    strikes.decide(s)
    ((_enemy, _how, units, press),) = strikes.storms
    assert len(units) == 46 and drawn_up(strikes, men, press.entry[0])
    assert not any(s["scene"]().harm(strikes.path[nr][-1]) for nr in men), (
        "nor is anybody shot at there"
    )


def test_who_draws_his_guards_out_stands_abreast_though_it_is_worse_beside_the_tile():
    """A flame burns everybody on its tile: 120 stood on three, and 82 burnt (match 20270101T061052Z)."""
    men, free = {nr: OUT for nr in range(1, 31)}, types.SimpleNamespace
    s, burning, worse = picture(men), (OUT[0] + 1, OUT[1]), (OUT[0] - 1, OUT[1])
    scene = free(map=free(link=dict.fromkeys(range(1 << 18), 255)), hidden=lambda _tile: False)
    scene.harm = lambda tile: {OUT: 1.0, worse: 9.0}.get(tile, 2.0)
    scene.burns = lambda tile: 5.0 if tile == burning else 0.0
    assert set(strike.Strikes._spots(s, scene, OUT, men).values()) == {OUT}
    lord = OUT[0] + strike.LURES + 7, OUT[1]
    spots = list(strike.Strikes._spots(s, scene, OUT, men, lord).values())
    assert max(apart(spot, lord) for spot in spots) == apart(OUT, lord), (
        "from farther off his guards do not see them"
    )
    assert max(map(spots.count, spots)) == strike.ABREAST and OUT in spots
    assert not {burning, worse} & set(spots) and max(apart(spot, OUT) for spot in spots) <= 4
    near = OUT[0] + strike.LURES - 3, OUT[1]
    spots = strike.Strikes._spots(s, scene, OUT, men, near).values()
    assert apart(OUT, near) < max(apart(spot, near) for spot in spots) <= strike.LURES
    scene.burns = lambda _tile: 5.0
    assert set(strike.Strikes._spots(s, scene, OUT, men, lord).values()) == {OUT}, (
        "nowhere is it any better"
    )


def test_where_his_outer_wall_stands_far_out_they_draw_his_guards_from_a_nearer_tile():
    """In match 20270101T062540Z 129 waited 25 tiles from him before that wall, and nobody came out."""
    men, free = {nr: OUT for nr in range(1, 9)}, types.SimpleNamespace
    strikes = squad_at_work(men)
    (squad,) = strikes.squads
    lord = LORD_AT
    far, calm, shot, burning, close = (
        (lord[0] + n, lord[1]) for n in (strike.LURES + 1, strike.LURES - 2, 9, 10, strike.AROUND)
    )
    ground = free(reached=lambda: [far, shot, burning, close, calm], cost=lambda _tile: 1.0)
    scene = free(
        tree=lambda *_told, **_how: ground,
        harm=lambda tile: float(tile == shot),
        burns=lambda tile: tile == burning,
    )
    strikes.aims.way_in = lambda _scene, tile, _lord: [tile, lord]
    assert strikes._within_sight(picture(men), squad, scene, lord) == [calm, lord]
    strikes.aims.way_in = lambda _scene, tile, _lord: None if tile == calm else [tile, lord]
    assert strikes._within_sight(picture(men), squad, scene, lord) == [shot, lord], (
        "from there no way leads in to him"
    )
    ground.reached = lambda: [far, close]
    assert strikes._within_sight(picture(men), squad, scene, lord) is None


def test_they_go_to_that_tile_to_draw_them_out(monkeypatch):
    gathers = lambda _self, _s, _squad, _scene, way, _last: next(  # noqa: E731
        n for n, tile in enumerate(way) if apart(tile, LORD_AT) <= 20
    )
    monkeypatch.setattr(strike.Strikes, "_draws_up", gathers)
    monkeypatch.setattr(
        strike, "AROUND", strike.LURES
    )  # so no tile of their own way is near enough

    def nearer(_self, _s, squad, *_told):
        way = squad.storm.way
        return next(way[n:] for n, tile in enumerate(way) if apart(tile, LORD_AT) <= 12)

    monkeypatch.setattr(strike.Strikes, "_within_sight", nearer)
    did, near, _waited, _press = before_his_stairs(15)
    assert did[:2] == ["begins", "lures"] and 9 <= min(near) <= strike.LURES


def test_where_there_is_no_room_more_of_them_stand_on_one_tile():
    tile, men = OUT, {nr: OUT for nr in range(1, 9)}
    s = picture(men)
    scene = s["scene"]()
    shut = types.SimpleNamespace(map=types.SimpleNamespace(link=dict.fromkeys(range(1 << 18), 0)))
    shut.harm, shut.hidden = scene.harm, scene.hidden
    assert set(strike.Strikes._spots(s, shut, tile, men).values()) == {tile}


def test_those_at_his_castle_go_in_without_waiting_for_who_still_stands_at_her_own():
    """In match 20270102T155848Z some 90 stood near a lord with nine fighters left and 22 at her own keep. She reckoned the storm of all of
    them with the walk of these, held it against men raised anew, who would have been there sooner, and waited until the end of the
    record, 17,000 ticks long."""
    men = ring(60, OUT) | ring(20, HOME, first=301)
    strikes = squad_at_work(men)
    strikes.squads[0].next = 0
    rich = {
        "gold": 15000,
        "income": 1.0,
        "jobs": 0.0,
        "arrivals": 50,
        "open": 0,
        "wants": 0,
        "idle": 0,
        "fire": 0,
    }
    s = picture(
        men,
        BESIDE_HIM,
        houses=(),
        enemy_lords={HIS: HIS_LORD},
        means=rich,
        tick=LATE + 2 * strike.WAIT,
    )
    strikes.decide(s)
    ((_enemy, thought),) = strikes.thoughts
    assert thought.does == "storm" and strikes.squads[0].storm
    assert len(thought.press.men) == 60, "who is at her own keep comes behind and does not count"


def test_enough_of_them_go_at_his_lord_all_at_once_from_the_tile_where_they_draw_up():
    men = ring(8, OUT) | ring(8, (OUT[0], OUT[1] - 25), first=201)
    strikes = squad_at_work(men)
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    orders = strikes.decide(s)
    ((enemy, how, units, press),) = strikes.storms
    assert (enemy, how, units) == (HIS, "begins", sorted(men)) and press.reckoned[1] == 1
    assert set(strikes.goal.values()) == {("lord", HIS_LORD)}
    # for her other places: how many, how likely, and that they have not gone in yet
    told_them = strikes.storms_at(men, {})[HIS]
    assert told_them[:3] == (16, 1.0, False) and told_them.entry == press.entry
    assert strikes.front(s).beside == {HIS: [(tile, strike.FULL) for tile in men.values()]}
    assert {verb for _u, verb, *_rest in orders} == {"move"}
    gather = press.entry[0]
    assert drawn_up(strikes, men, gather) and not s["scene"]().harm(gather)
    assert min(apart(gather, tile) for _, tile in BESIDE_HIM.values()) == 2 * strike.aims.GAP + 1
    # nobody goes on from there before most of them have come, and then all of them do: they come at him together
    seen = []

    def there(_orders):
        waits = [nr for nr in men if nr in strikes.entry]
        near = sum(apart(men[nr], strikes.path[nr][-1]) <= strike.AHEAD for nr in waits)
        seen.append(near if waits else len(men))
        return press.runs

    storm(strikes, men, there)
    assert seen[-1] >= strike.march.TOGETHER * len(men) > max(seen[:-1])
    assert strikes.squads[0].storm is press
    storm(strikes, men, lambda _o: press.beside and press.beside[1] >= 8, tick=storm.tick)
    assert set(strikes.goal.values()) == {("lord", HIS_LORD)} and not strikes.entry


# --- without a halt ---


def near_him(men, reckoned=(500, 1.0, 1.0, 400.0), later=0.0, tick=LATE, **more):
    """A look at a squad on its way to his lord, whose first man is near the tile where they want to gather: (her strikes, the picture,
    her orders). `reckoned`: what a storm brings; `later`: what waiting for others brings for a tick."""
    strikes = on_the_way(men, route=((190, 200), OUT))
    strikes.squads[0].aim = strike.aims.Aim(HIS, "lord", len(men), 1.0, 1.0)
    strikes.aims.meeting = lambda *_told: OUT
    if reckoned:
        strikes.aims.expect = lambda *_told, **_how: reckoned
    strikes._later = lambda *_told: later
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=tick, **more)
    return strikes, s, strikes.decide(s)


NEAR_OUT = (
    OUT[0] - strike.NEARLY,
    OUT[1],
)  # so near to the tile where they gather that she thinks of his lord


def test_they_go_straight_on_at_his_lord_while_they_still_walk():
    men = ring(12, NEAR_OUT) | ring(2, (NEAR_OUT[0] - 15, OUT[1]), first=201)
    strikes, s, orders = near_him(men)
    (squad,) = strikes.squads
    assert squad.storm and squad.inside and {verb for _u, verb, *_rest in orders} == {"move"}
    assert set(strikes.goal.values()) == {("lord", HIS_LORD)}
    last = squad.storm.way[squad.storm.last]
    assert not s["scene"]().harm(last) and drawn_up(strikes, men, last)
    spots = {strikes.path[nr][-1] for nr in men}
    # who is still far away goes to where they gather first, and his way there counts
    assert strikes.path[201][0] == (190, 200) and OUT in strikes.path[201]
    assert squad.storm.ticks >= apart(men[201], last) * strike.PACE
    # nobody stops before the first of them is where they draw up
    stood, before = [], {}

    def until(_orders):
        stood.extend(nr for nr in men if men[nr] == before.get(nr) and men[nr] not in spots)
        before.update(men)
        return squad.storm.runs or any(apart(tile, last) <= strike.AHEAD for tile in men.values())

    storm(strikes, men, until, tick=LATE + 32)
    assert not stood


@pytest.mark.parametrize(
    ("more", "straight"),
    [
        ({}, True),
        ({"reckoned": (-1, 0.0, 9.0, 400.0)}, False),
        ({"reckoned": (9000, 0.71, 1.0, 400.0)}, True),
        (
            {"reckoned": (9000, 0.69, 1.0, 400.0)},
            False,
        ),  # no storm begins with a small chance, on the way neither
        ({"later": 9.0}, False),  # others are coming, and together it brings more
        ({"unreachable": {HIS_LORD}}, False),
        ({"enemy_lords": {}}, False),
    ],
)
def test_when_they_stop_before_his_castle_all_the_same(more, straight):
    men = ring(12, NEAR_OUT)
    told = {name: more.pop(name) for name in ("reckoned", "later") if name in more}
    strikes, s, _ = near_him(men, **told, lord=LORD_AT)
    if more:
        strikes = on_the_way(men)
        strikes.squads[0].aim = strike.aims.Aim(HIS, "lord", 12, 1.0, 1.0)
        strikes.aims.meeting = lambda *_told: OUT
        strikes.decide(s | more)
    assert bool(strikes.squads[0].storm) == straight and strikes.squads[0].inside == straight
    assert strikes.squads[0].asked, "she thinks of it once"


def test_who_is_far_away_or_goes_for_his_houses_does_not_think_of_his_lord_on_the_way():
    far = near_him(ring(12, (NEAR_OUT[0] - 1, OUT[1])))[0].squads[0]
    assert not far.asked and not far.storm
    strikes = on_the_way(ring(12, NEAR_OUT))
    strikes.squads[0].aim = strike.aims.Aim(HIS, "houses", 12, 1.0, 1.0)
    strikes.decide(picture(ring(12, NEAR_OUT), foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}))
    assert not strikes.squads[0].asked


def nobody_goes_ahead(monkeypatch):
    """She waits for all of them, whoever is there already: what these tests are about begins behind that (Strikes._first_there)."""
    monkeypatch.setattr(strike, "CORES", ())
    monkeypatch.setattr(strike.Strikes, "_enough", lambda *_told: False)


def hunters(strikes):
    """The squad that hunts, apart from those who wait."""
    return next(squad for squad in strikes.squads if squad.hunts)


def on_the_last_tile(there, behind, **more):
    """A storm at his lord with so many of her men on their last tile out of sight and so many 30 tiles behind it: (her strikes, the
    storm, the squad)."""
    men = ring(there + behind, OUT)
    strikes = squad_at_work(men)
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, **s))
    squad = strikes.squads[0]
    press, gather = squad.storm, strikes.path[101][-1]
    back = (gather[0] - 30, gather[1])
    at = {nr: (gather if n < there else back) for n, nr in enumerate(sorted(men))}
    for name, value in more.items():
        setattr(strikes.aims, name, value)
    strikes.decide(picture(at, tick=LATE + 32, **s))
    return strikes, press, squad


def test_they_go_in_when_four_fifths_of_them_stand_on_the_last_tile(monkeypatch):
    nobody_goes_ahead(monkeypatch)
    assert not on_the_last_tile(7, 3)[1].runs
    assert on_the_last_tile(8, 2)[1].runs


def test_while_they_wait_she_leaves_a_storm_that_is_not_worth_it_even_with_all_of_them_there(
    monkeypatch,
):
    nobody_goes_ahead(monkeypatch)
    # the checker of 29.12.2026: behind the waiting she no longer saw that a storm had stopped paying, until its limit
    nothing = lambda *_told, **_how: (0.0, 0.0, 16.0, 700.0)  # noqa: E731
    strikes, press, squad = on_the_last_tile(8, 8, expect=nothing)
    assert not press.runs and squad.storm is not press
    assert [how for _enemy, how, *_rest in strikes.storms] == ["breaks_off"]
    # and she stays while it is worth it
    strikes, press, squad = on_the_last_tile(8, 8)
    assert not press.runs and squad.storm is press


def with_one_at_a_house(storm_men, seen=False):
    """A storm whose men are all still far, and one of hers who waits for a house of the same castle on a tile of his own: the
    storm. `seen`: an archer of his stands where he sees that man."""
    men = ring(storm_men, (OUT[0], OUT[1] - 25))
    strikes = squad_at_work(men)
    s = dict(enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, foes=BESIDE_HIM, **s))
    press = strikes.squads[0].storm
    assert press and not press.runs
    tile = (OUT[0], OUT[1] + 25)
    strikes.squads.append(strike.Squad([301], HIS, [OUT], LATE, inside=True))
    strikes.squads[-1].wave = "gathers"
    strikes._send(301, ("house", CASTLE[0].number), [tile], [tile], [tile])
    strikes.house[CASTLE[0].number] = CASTLE[0]
    strikes.entry[301] = [[tile], 5, None]
    foes = {**BESIDE_HIM, 700: (ARCHER, (tile[0] + 12, tile[1]))} if seen else BESIDE_HIM
    strikes.decide(picture(men | {301: tile}, foes=foes, tick=LATE + 32, **s))
    return press


def test_one_who_waits_for_a_house_on_a_tile_of_his_own_does_not_set_the_storm_off():
    # 29.12.2026: such a man set a storm of 23 off who were 24 tiles and more from where they gather, and they went in one by one
    assert not with_one_at_a_house(23).runs
    assert not with_one_at_a_house(23, seen=True).runs, "nor when somebody sees him there"


def test_who_never_comes_is_not_waited_for_for_ever():
    men = ring(8, OUT) | ring(8, (OUT[0], OUT[1] - 25), first=201)
    strikes = squad_at_work(men)
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, **s))
    (squad,) = strikes.squads
    strikes.decide(picture(men, tick=squad.limit - 1, **s))
    assert squad.storm and not squad.storm.runs
    strikes.decide(picture(men, tick=squad.limit, **s))
    assert squad.storm.runs


def test_who_comes_at_him_another_way_is_as_near_to_him_as_he_is():
    """In probe 17 three of 13 went around the other side of his castle, and she took them for farther behind with every step."""
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm and strikes.squads[0].storm.runs)
    press, length = strikes.squads[0].storm, len(strikes.squads[0].storm.entry) - 1
    x, y = press.entry[-1]

    around = {(LORD_AT[0] + i, LORD_AT[1] + j) for i in range(-2, 3) for j in range(-2, 3)}

    def step(here, reach=around):
        return strikes._gone(press.entry, press.far, here, reach)

    assert step((x, y)) == length and step(press.entry[0]) == 0
    assert {step(tile) for tile in around} == {length}, "from whichever side he strikes him"
    # who stands beside him and does not reach him, for he stands up on his keep, has still to go
    assert step((LORD_AT[0] + 1, LORD_AT[1]), reach=()) < length
    for off_the_way in ((x, y - 9), (x + 9, y), (x + 9, y + 9)):
        assert step(off_the_way) == length - 9
    assert step((x - length - 5, y)) == -5
    assert step((0, 0)) == length - max(x, y), "no way: by the tiles between them"
    # four of them stand on his other side now: the storm goes on as if they stood on the way
    before = press.chance
    for nr in list(men)[:4]:
        men[nr] = (x + 9, y)
    storm(strikes, men, lambda _o: True, tick=storm.tick + 32)
    assert strikes.squads[0].storm is press and press.chance >= before > 0


# the same land with a wall across it, a tile thick and 90 high, between OUT and his castle
WALL_AT = 226
CUT_OFF = Ground((150, 140), (279, 269), {(WALL_AT, y) for y in range(140, 270)})


def test_over_a_wall_they_go_at_his_lord_from_its_foot_on_told_to_attack_him():
    men = ring(16, OUT)
    strikes, told_there = squad_at_work(men), {}

    def look(orders):
        for nr in [nr for units, verb, *_rest in orders if verb == "attack" for nr in units]:
            told_there.setdefault(nr, men[nr])
        return all(x > WALL_AT for x, _y in men.values())

    storm(strikes, men, look, ground=CUT_OFF)
    press = strikes.squads[0].storm
    gather = press.way[press.last]
    # they have gathered at its foot; whoever is told to walk stays before it, the order to attack comes just there
    assert gather == press.entry[0] and gather[0] == WALL_AT - 1 and press.entry.count(gather) == 24
    assert set(told_there) == set(men)
    assert all(apart(tile, gather) <= strike.AHEAD for tile in told_there.values())
    storm(strikes, men, lambda _o: press.beside, tick=storm.tick, ground=CUT_OFF)


def test_where_the_foot_of_the_wall_is_under_fire_they_walk_there_and_are_told_to_attack_then():
    # archers of his stand before the wall, and so they have to gather farther off
    men, archers = ring(16, OUT), {700 + y: (ARCHER, (WALL_AT - 1, y)) for y in (185, 215)}
    strikes, told_there, sent = squad_at_work(men), {}, set()

    def look(orders):
        for units, verb, what, reason, _enemy in orders:
            if reason == "strike_lord":
                sent.update({what} if verb == "move" else ())
                told_there.update(
                    {nr: men[nr] for nr in units if verb == "attack" and nr not in told_there}
                )
        return len(told_there) == len(men)

    storm(strikes, men, look, ground=CUT_OFF, foes=BESIDE_HIM | archers)
    press = strikes.squads[0].storm
    foot = storm.scene.ahead(press.way)[-1]
    assert foot[0] == WALL_AT - 1 and apart(press.entry[0], foot) > strike.AHEAD
    assert sent == {foot} and all(apart(tile, foot) <= strike.AHEAD for tile in told_there.values())


@pytest.mark.parametrize(("step", "early"), [(32, strike.AHEAD), (96, 9)])
def test_over_his_wall_they_walk_on_her_way_and_it_is_reckoned_on_the_one_the_game_leads_them(
    step, early
):
    # archers of his stand before the wall: she has them climb it at another place than the game does. The more ticks between two
    # looks, the earlier they are told to attack him
    archers = {700 + y: (ARCHER, (WALL_AT - 1, y)) for y in (180, 205)}
    men, asked = ring(16, OUT), []
    more = dict(ground=CUT_OFF, foes=BESIDE_HIM | archers, step=step)

    def begins(**stormed):
        strikes = squad_at_work(men)
        strikes.looked = LATE - step
        castle = strikes.aims.castle
        strikes.aims.castle = lambda *told, **but: asked.append(told[2]) or castle(*told, **but)
        storm(strikes, dict(men), lambda _o: strikes.squads[0].storm, **more, **stormed)
        return strikes, strikes.squads[0].storm

    strikes, press = begins()
    scene, hers = storm.scene, press.way[press.last :]
    led = scene.as_led(press.way, LORD_AT, press.last, early)
    assert press.entry == led[press.last :] and press.entry in asked and hers not in asked
    foot, there = scene.ahead(press.way)[-1], scene.ahead(press.entry)[-1]
    assert apart(foot, there) > strike.AHEAD
    assert {tuple(strikes.entry[nr][0][-2:]) for nr in men} == {(foot, hers[-1])}
    # those of her other places go in on the way these walk, and reckon with the same
    those = strikes.storms_at(men, {})[HIS]
    assert those.entry == hers
    other, too = begins(stormed={HIS: those._replace(chance=0.1)}, beside=at_call(16))
    assert too.way[too.last :] == hers and too.entry == press.entry
    assert {tuple(other.entry[nr][0][-2:]) for nr in men} == {(foot, hers[-1])}


def storm_of_others(ground):
    """Those of her other place who gather at OUT to go at him over the wall, and where they climb it."""
    men, strikes = ring(16, OUT), squad_at_work(ring(16, OUT))
    storm(strikes, men, lambda _o: strikes.squads[0].storm, ground=ground)
    way = strikes.squads[0].storm.way
    return storming(16, 0.1, entry=way), storm.scene.ahead(way)[-1]


def test_who_stands_where_the_others_will_climb_waits_for_them_there_unless_somebody_sees_him(
    monkeypatch,
):
    """In a replayed match (27.12.2026) her strikes gave no orders at all in a look like this."""
    nobody_goes_ahead(monkeypatch)
    those, foot = storm_of_others(CUT_OFF)
    men = dict.fromkeys(range(201, 204), foot)
    more = dict(stormed={HIS: those}, beside=at_call(16), ground=CUT_OFF)
    archer = {700: (ARCHER, (foot[0], foot[1] + 20))}

    def gather(foes):
        strikes = squad_at_work(men)
        storm(strikes, dict(men), lambda _o: strikes.squads[0].storm, foes=foes, **more)
        press = strikes.squads[0].storm
        assert len(press.men) == 16 + 3
        assert {strikes.path[nr][-1] for nr in men} == {press.way[press.last]}
        return press.way[press.last]

    assert gather(BESIDE_HIM) == foot
    assert gather(BESIDE_HIM | archer) == those.entry[0]


def test_who_would_have_to_climb_to_get_to_the_others_goes_in_on_a_way_of_his_own():
    inner = WALL_AT + 8
    walls = CUT_OFF.walls | {(inner, y) for y in range(140, 270)}
    ground = Ground(CUT_OFF.low, CUT_OFF.high, walls)
    those = storm_of_others(ground)[0]
    men = dict.fromkeys(range(201, 204), (WALL_AT + 3, 200))
    strikes = squad_at_work(men)
    more = dict(stormed={HIS: those}, beside=at_call(16))
    storm(strikes, men, lambda _o: strikes.squads[0].storm, ground=ground, **more)
    press = strikes.squads[0].storm
    assert min(x for x, _ in press.way) > WALL_AT and press.last < len(storm.scene.ahead(press.way))
    assert storm.scene.ahead(press.way)[-1][0] == inner - 1


def test_she_reckons_with_the_order_to_attack_him_where_they_are_told():
    assert (cover.AHEAD, cover.PACE) == (strike.AHEAD, strike.PACE)


def test_they_go_around_his_wall_where_a_way_on_foot_leads_to_him():
    # over the wall it would be shorter, but the game does not lead them over it then
    gap = [(WALL_AT, y) for y in range(238, 241)]
    men, ground = ring(16, OUT), Ground(CUT_OFF.low, CUT_OFF.high, CUT_OFF.walls - set(gap))
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm, ground=ground)
    press = strikes.squads[0].storm
    assert [tile for tile in press.way if tile[0] == WALL_AT][0] in gap
    # and whoever stands before it farther north has still to go to the gap
    storm(strikes, men, lambda _o: press.runs, tick=storm.tick, ground=ground)
    assert press.far.cost((WALL_AT - 1, 200)) == 38 + press.far.cost(gap[0])


def test_where_a_gate_farther_off_would_lead_them_around_a_house_leads_them_over(monkeypatch):
    men, near_the_wall = ring(16, OUT), house(8, HUT, (WALL_AT + 1, 200))
    nowhere = house(9, HUT, (100, 100))
    houses = {h.number: h for h in [*CASTLE, near_the_wall, nowhere]}
    strikes, told_there, starts = knows(squad_at_work(men), (16, 1500, 0.5, 9.0)), {}, set()
    # on foot to him, through a gate that stands open somewhere, and to the far side of the hovel; to all of his other houses over
    # the wall
    hovel = houses[4]

    def led(_scene, start, goal):
        if goal != LORD_AT:
            starts.add(start)
        around = goal == LORD_AT or strike.off(goal, hovel) <= 3 and goal[0] > hovel.corner[0]
        return types.SimpleNamespace(climbs={} if around else {9: (373, 0)})

    monkeypatch.setattr(cover.Scene, "led", led)

    def look(orders):
        for units, verb, what, reason, _enemy in orders:
            told_there.update({nr: (verb, what, reason, men[nr]) for nr in units if verb != "move"})
        return len(told_there) == len(men)

    storm(strikes, men, look, ground=CUT_OFF, houses=houses.values())
    press = strikes.squads[0].storm
    assert {one[:3] for one in told_there.values()} == {("raze", 1, "strike_lord")}
    # asked is from where they are told so
    foot = storm.scene.ahead(press.way)[-1]
    assert {apart(start, foot) for start in starts} == {strike.AHEAD}
    assert all(apart(one[3], press.entry[0]) <= strike.AHEAD for one in told_there.values())
    # whoever is over is told to attack him, and so is everybody once the house has gone
    first, *others = men
    men[first] = (WALL_AT + 1, OUT[1] - 5)
    him = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, scene=lambda: storm.scene)
    s = picture(men, tick=storm.tick + 32, houses=houses.values(), **him)
    assert told(strikes.decide(s)) == {("attack", HIS_LORD): 1, ("raze", 1): len(others)}
    s = dict(s, tick=storm.tick + 64, houses={2: houses[2]})
    assert told(strikes.decide(s)) == {("attack", HIS_LORD): len(men)}


@pytest.mark.parametrize("ground", [MEADOW, CUT_OFF])
def test_where_the_order_to_attack_him_leads_them_to_him_they_need_no_house(ground):
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm, ground=ground)
    assert strikes.squads[0].storm.door is None


def test_who_stands_at_the_foot_of_a_wall_has_the_whole_climb_before_him():
    way = [(228, 200), *[(229, 200)] * 24, *[(230, 200)] * 3, (231, 200)]
    nowhere = types.SimpleNamespace(cost=lambda _tile: None)
    gone = [strike.Strikes._gone(way, nowhere, tile, ()) for tile in dict.fromkeys(way)]
    assert gone == [0, 1, 25, 28]


def test_who_climbs_his_wall_somewhere_else_is_as_near_to_him_as_he_is():
    men = ring(16, OUT)
    strikes = squad_at_work(men)

    def runs(_orders):
        return strikes.squads[0].storm and strikes.squads[0].storm.runs

    storm(strikes, men, runs, ground=CUT_OFF)
    press = strikes.squads[0].storm
    x, y = press.entry[0]
    over = next(n for n, tile in enumerate(press.entry) if tile[0] > WALL_AT)

    def step(*here):
        return strikes._gone(press.entry, press.far, here, ())

    # they climb near the north end of it: up to 20 tiles farther south it is as far to him, 17 farther north eight tiles more
    assert [step(x, y + off) for off in (0, 9, 20, -17)] == [0, 0, 0, -8] and step(x - 5, y) == -5
    assert [step(x + 2, y + off) for off in (0, 9, 20, -17)] == [over, over, over, over - 8]


def test_to_houses_behind_a_wall_they_do_not_gather_beyond_it():
    # so far from his castle nobody sees them behind it either
    line = {(205, y) for y in range(140, 270)}
    s = picture(range(101, 107))
    s["scene"] = Ground(CUT_OFF.low, CUT_OFF.high, line).looks(s)
    route, _walk = strike.Strikes()._route(s, list(range(101, 107)), HIS)
    assert route[-1][0] < 205


def test_when_he_has_fallen_they_go_on_to_the_next_enemy():
    men = ring(16, OUT)
    strikes, ended = squad_at_work(men), []

    def over(_orders):
        ended.extend(one for one in strikes.storms if one[1] != "begins")
        return ended

    orders = storm(strikes, men, over, houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER])
    ((enemy, how, units, press),) = ended
    assert (enemy, how, units) == (HIS, "wins", sorted(men)) and strikes.tally["lords"] == 1
    assert {enemy for *_rest, enemy in orders} == {OTHER} and why(orders) == {"strike_gathers": 16}
    # nobody strikes back on this meadow: no luck explains that, and it teaches her nothing
    assert strikes.aims.learnt == [] and press.luck is None


def test_too_few_of_them_tear_houses_down_instead():
    men = ring(4, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}))
    assert strikes.storms == [] and at_houses(strikes)


def test_too_few_who_know_that_others_are_coming_wait_for_them():
    men, many = ring(5, OUT), {700 + n: (ARCHER, (242 + n, 210)) for n in range(20)}
    # archers whom nobody gets at
    s = dict(foes={**BESIDE_HIM, **many}, enemy_lords={HIS: HIS_LORD}, houses=[])
    s["unreachable"] = dict.fromkeys(many)
    alone = squad_at_work(men)
    assert set(why(alone.decide(picture(men, **s)))) == {"strike_leaves"}, (
        "and out of reach of the archers"
    )
    assert not alone.storms
    # twenty more are on their way
    both = men | ring(20, (180, 200), first=301)
    strikes = squad_at_work(men)
    strikes.squads.append(strike.Squad(range(301, 321), HIS, [OUT], LATE, walk=along(HOME, OUT)))
    orders = strikes.decide(picture(both, **s))
    assert "strike_holds" not in why(orders) and strikes.storms == []


def helped(men, number):
    """A storm of these at him, and as many swordsmen come to his help once it runs: (her strikes, how it ended, her orders)."""
    strikes, ended = squad_at_work(men), []
    guard = {
        800 + n: (SWORDSMAN, (LORD_AT[0] - 4 + n % 8, LORD_AT[1] - 3 - n // 8))
        for n in range(number)
    }
    run = []

    def more(_tick, foes):
        run.extend([1] if strikes.squads[0].storm and strikes.squads[0].storm.runs else [])
        return {**foes, **guard} if run else foes

    def over(_orders):
        ended.extend(one for one in strikes.storms if one[1] != "begins")
        return ended

    return strikes, ended, storm(strikes, men, over, changes=more)


def test_they_leave_when_so_many_come_to_his_help_that_he_will_not_fall():
    men = ring(16, OUT)
    strikes, ended, orders = helped(men, 60)
    assert ended[0][1] == "breaks_off" and "strike_lord" not in why(orders)
    # nobody has fallen yet, and no luck brings sixty swordsmen: that teaches her nothing
    assert strikes.aims.learnt == [] and ended[0][3].luck is None
    assert strikes.storms_at(men, {}) == {} and strikes.squads[0].next == storm.tick + strike.RESTS


def pressed(falls, leaving=0.0, fallen=0, caught=0.0):
    """One look at a storm of 16 men in which his lord still falls in so many cases of one, and leaving which costs so many men's
    lives: (her strikes, the storm). `caught`: so many of them would not come out from so near to him."""
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    press, real = strikes.squads[0].storm, strikes.aims.castle

    def stands(*told, **more):
        castle = real(*told, **more)
        castle.leaving = lambda _troop: leaving * strike.FULL
        strikes.aims.stood = castle
        return castle

    strikes.aims.castle, strikes._caught = stands, lambda *_told: caught * strike.FULL
    strikes.aims.expect = lambda *_told, **_how: (0.0, falls, 3.0, 500.0)
    # to begin anew takes her 8,000 ticks without anybody, and 250 fewer for each man who is there
    strikes._anew = lambda _s, _enemy, men=0.0: 8000 - 250 * men
    men = dict(sorted(men.items())[fallen:])
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=storm.tick + 32)
    s.update(means=RAISES, enemies=[HIS, OTHER])
    strikes.aims.asked, strikes.aims.learn = [], lambda *a: strikes.aims.asked.append(a) or 1.9
    strikes.decide(s)
    return strikes, press


def test_who_stands_near_to_his_lord_already_goes_on_for_he_would_not_come_out_again():
    """01.01.2027: of 456 men who were called back from within twenty tiles of a lord 395 fell, and he had lost nothing."""
    for caught, falls, goes_on in (
        (0, 0.4, False),
        (14, 0.4, True),
        (14, 0.1, True),
        (4, 0.0, False),
    ):
        strikes, press = pressed(falls, caught=caught)
        assert (strikes.squads[0].storm is press) == goes_on, (caught, falls)


def test_nearly_all_within_twenty_tiles_of_his_lord_are_lost_when_they_turn_back():
    s = {"positions": {1: (250, 222), 2: (272, 190), 3: (231, 202)}, "health": {2: 5000}}
    assert LORD_AT == (252, 202)
    assert strike.Strikes._caught(s, [1, 2, 3], LORD_AT) == pytest.approx(0.87 * 20000)
    assert strike.Strikes._caught(s, [1, 3], (250, 205)) == pytest.approx(0.87 * 30000)


def test_who_cannot_get_out_of_his_castle_goes_on(monkeypatch):
    """Match 20270101T023810Z: 99 left a storm inside his walls for 14 who had fallen, stood there, and 70 of them were shot."""
    for shut_in, falls, goes_on in ((0, 0.45, False), (16, 0.45, True), (16, 0.0, False)):
        held = lambda _s, _scene, men, n=shut_in: list(men)[:n]  # noqa: E731
        monkeypatch.setattr(strike.Strikes, "_shut_in", staticmethod(held))
        strikes, press = pressed(falls, 2)
        assert (strikes.squads[0].storm is press) == goes_on, (shut_in, falls)


def test_shut_in_is_who_is_shot_at_and_finds_no_way_out_of_it():
    fire, ways_out = {(1, 1), (2, 2)}, {(1, 1): [(1, 1), (0, 0)]}
    scene = types.SimpleNamespace(
        marks=lambda tile: tile in fire, out=lambda tile, _price: ways_out.get(tile, [tile])
    )
    s = {"positions": {101: (1, 1), 102: (2, 2), 103: (3, 3), 104: (2, 2)}}
    assert strike.Strikes._shut_in(s, scene, [101, 102, 103, 104]) == [102, 104]


def marches_off(number, tiles=10):
    """What changes(tick, foes) makes of so many archers of his: 300 ticks long they stand at his castle, then they walk."""
    at = KEEP[0] - 20, KEEP[1] - 20

    def changes(now, his):
        walked = min(tiles, max(0, now - 300) // 16)
        return his | {800 + n: (70, (at[0] - walked, at[1] - n % 5)) for n in range(number)}

    return changes


HE_MARCHES = marches_off(strike.MARCHES)


def before_his_stairs(guards, kind=75, out_at=None, marches=HE_MARCHES, most=6000, marched=None):
    """Sixteen of hers go at his lord, with so many of his around him. So many ticks after they have begun to wait for them three of these
    come out. (What they did, in this order; how near to him the nearest of them stood while they waited; how long they
    waited; the storm)."""
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    (squad,) = strikes.squads
    strikes.marched = {HIS: marched} if marched else {}
    strikes.aims.expect = lambda *_told, **_how: (0.0, 1.0, 3.0, 500.0)
    foes = {
        700 + n: (kind, (LORD_AT[0] + n % 5 - 2, LORD_AT[1] + n // 5 - 2)) for n in range(guards)
    }
    did, near, held = [], [], []

    def comes_out(now, his):
        his = marches(now, his)
        if out_at is None or not held or LATE + now < held[0] + out_at:
            return his
        return his | dict.fromkeys([700, 701, 702], (kind, (LORD_AT[0], LORD_AT[1] + 12)))

    def until(_orders):
        did.extend(how for _enemy, how, *_rest in strikes.storms)
        if squad.storm and squad.storm.held is not None:
            held.append(storm.tick)
            near.append(min(apart(tile, LORD_AT) for tile in men.values()))
        return (
            storm.tick >= LATE + most
            or "breaks_off" in did
            or bool(squad.storm and squad.storm.runs)
        )

    storm(strikes, men, until, foes=foes, changes=comes_out)
    return did, set(near), held[-1] - held[0] if held else None, squad.storm


def test_they_go_up_to_his_lord_only_while_few_of_his_strong_ones_stand_there():
    """01.01.2027, eleven storms at one Saladin: up his stairs they come one behind the other. With 16 swordsmen and more around him
    four of five failed, with at most 12 all six won."""
    for guards, kind in ((12, 75), (20, 70)):  # archers do not stop them
        did, near, waited, press = before_his_stairs(guards, kind)
        assert (did, near, waited, press.runs) == (["begins"], set(), None, True), (guards, kind)


def test_they_draw_his_guards_out_before_they_go_up(monkeypatch):
    """His fighters go at whoever is within 25 tiles of them. In match 20270101T045848Z 206 waited 66 tiles from him, and none came."""
    gathers = lambda _self, _s, _squad, _scene, way, _last: next(  # noqa: E731
        n for n, tile in enumerate(way) if apart(tile, LORD_AT) <= 20
    )
    monkeypatch.setattr(strike.Strikes, "_draws_up", gathers)
    spots, asked = strike.Strikes._spots, []
    monkeypatch.setattr(
        strike.Strikes, "_spots", staticmethod(lambda *told: asked.append(told[4]) or spots(*told))
    )
    did, near, waited, press = before_his_stairs(15, out_at=200)
    assert did == ["begins", "lures"] and press.runs and press.lures
    assert asked[0] is None and apart(asked[-1], LORD_AT) <= 2, (
        "in his sight they stand abreast wherever it is"
    )
    assert 8 < min(near) <= 18
    assert 200 <= waited <= 264


@pytest.mark.parametrize(
    "marches",
    [marches_off(0), marches_off(strike.MARCHES - 1), marches_off(strike.MARCHES, tiles=8)],
    ids=["nobody", "too few", "not far enough"],
)
def test_they_wait_out_of_sight_for_the_day_he_marches_off_himself(marches):
    """His gates are shut before them until then, and nobody comes out: 112 stood before his castle for nothing in match
    20270101T051027Z, and 15 of them fell."""
    did, near, _waited, press = before_his_stairs(15, marches=marches, most=3000)
    assert did == ["begins"] and not near and not press.runs


def test_an_attack_of_his_with_14_men_is_one():
    """So many walked at a time in match 20270101T061052Z, and 27 of his 33 swordsmen came out at hers then. It took 20 of them."""
    assert "lures" in before_his_stairs(15, marches=marches_off(14), most=1500)[0]


def test_they_come_too_late_when_his_gates_have_shut_again():
    """source: BuildingsStateConstants.hpp GAO_INITIAL_OPEN_TICKS, 2,500"""
    for since, goes in ((2000, True), (2500, False)):
        did, *_ = before_his_stairs(15, marches=marches_off(0), most=400, marched=LATE - since)
        assert ("lures" in did) == goes, since


def test_she_forgets_that_he_marched_off_when_his_gates_shut_again():
    strikes, foes = (
        strike.Strikes(),
        {nr: tile for nr, tile in ring(20, (KEEP[0] + 9, KEEP[1]), first=800).items()},
    )
    away = {nr: (x + 9, y) for nr, (x, y) in foes.items()}
    for tick, his in ((LATE, foes), (LATE + 100, foes), (LATE + 200, away), (LATE + 600, away)):
        strikes._sees_him_march(
            picture(foes={nr: (70, tile) for nr, tile in his.items()}, tick=tick)
        )
    assert strikes.marched == {HIS: LATE + 200}
    # swordsmen who run out at hers are no attack of his, and who walks about far from his castle neither
    for kind, at in ((75, 9), (70, 60)):
        strikes = strike.Strikes()
        for tick, far in ((LATE, 0), (LATE + 200, 9)):
            strikes._sees_him_march(
                picture(foes={nr: (kind, (KEEP[0] + at + far, KEEP[1])) for nr in foes}, tick=tick)
            )
        assert strikes.marched == {}, kind


def test_until_they_go_up_his_guards_are_reckoned_as_drawn_out():
    men, told = ring(16, OUT), []
    strikes = squad_at_work(men)
    (squad,) = strikes.squads
    castle = strikes.aims.castle

    def asked(*given, **how):
        press = squad.storm
        told.append((bool(press and press.runs), how.get("draws", False)))
        return castle(*given, **how)

    strikes.aims.castle = asked
    storm(
        strikes, men, lambda _orders: len(told) > 40 or [runs for runs, _ in told].count(True) > 2
    )
    assert (False, False) not in told and (
        True,
        False,
    ) in told  # for another way in they would gather anew (_regather)


def test_when_his_guards_do_not_come_out_within_a_month_they_leave_him():
    did, _near, waited, press = before_his_stairs(15)
    assert did == ["begins", "lures", "breaks_off"] and press is None
    # it counts from the last look at which he was still marching off: two looks of this test after they had drawn up
    assert strike.PLANS - 64 <= waited <= strike.PLANS + 64


def test_when_he_marches_off_while_they_wait_they_give_his_guards_another_month():
    """In match 20270101T055238Z they left him 500 ticks after his gates had opened."""
    first, again = (
        marches_off(strike.MARCHES),
        {800 + n: (70, (KEEP[0] - 30, KEEP[1] - 20 - n % 5)) for n in range(20)},
    )

    def twice(now, his):
        later = LATE + 1100
        if now + LATE < later:
            return first(now, his)
        walked = min(10, (now + LATE - later) // 16)
        return his | {nr: (kind, (x - walked, y)) for nr, (kind, (x, y)) in again.items()}

    did, _near, waited, press = before_his_stairs(15, marches=twice)
    assert did == ["begins", "lures", "breaks_off"] and press is None
    assert waited > strike.PLANS + 200


def test_who_is_strong_beats_an_assassin_man_against_man():
    assert strike.STRONG == {27, 28, 75}


def test_who_is_shut_in_tears_down_what_is_nearest_and_does_not_wait_there(monkeypatch):
    men, near, far = ring(3, WITHIN), house(9, HUT, (244, 164)), house(10, HUT, (262, 164))
    strikes = squad_at_work(men)
    (squad,) = strikes.squads
    s = picture(men, houses=[near, far])
    s["scene"] = CUT_OFF.looks(s)
    monkeypatch.setattr(strike.Strikes, "_shut_in", staticmethod(lambda _s, _scene, men: men))
    strikes._rest(s, squad)
    assert {strikes.goal[nr] for nr in men} == {("house", 9)} and strikes.house[9] is not None
    # where nothing stands they go out of sight, as far as they can
    strikes = squad_at_work(men)
    s = picture(men, houses=[])
    s["scene"] = CUT_OFF.looks(s)
    strikes._rest(s, strikes.squads[0])
    assert {strikes.goal[nr][0] for nr in men} == {"out"}


def test_they_go_on_as_long_as_he_falls_sooner_so_than_when_they_leave():
    """500 ticks more, and all begins anew when he does not fall: 4,500 ticks at five in ten. Who leaves begins with these 16 in 4,000
    - but to leave costs the fire on the way out, too: with two men fewer it is 4,500 and the 200 ticks these two take."""
    for falls, leaving, goes_on in (
        (0.6, 0, True),
        (0.5, 0, False),
        (0.5, 2, True),
        (0.45, 2, False),
    ):
        strikes, press = pressed(falls, leaving)
        assert (strikes.squads[0].storm is press) == goes_on, (falls, leaving)


def test_a_storm_they_leave_teaches_her_what_it_would_have_cost():
    strikes, press = pressed(0.4, fallen=1)
    assert [how for _enemy, how, *_rest in strikes.storms] == ["breaks_off"] and press.luck == 1.9
    ((castle, men, left, lost),) = strikes.aims.asked
    assert (castle, men) == (press.castle, press.men)
    troop = [(0, strike.FULL)] * 15
    assert (left, lost) == strikes.aims.ended(strikes.aims.stood, troop, strike.FULL)


def test_a_storm_they_leave_before_anybody_was_hurt_teaches_her_nothing():
    # 29.12.2026: 42 men left one of which nobody had come near him, and from then on she reckoned with twice the losses
    strikes, press = pressed(0.4)
    assert [how for _enemy, how, *_rest in strikes.storms] == ["breaks_off"]
    assert strikes.aims.asked == [] and press.luck is None


def test_which_end_of_a_storm_teaches_her_something():
    """One that failed does; one that was won when somebody of hers was beside him at the last look; and one she leaves because it goes
    badly. Not one he fell in to somebody else, nor one that took too long or never began. Men of her other places who live on are
    not lost."""
    men, full = ring(6, OUT), strike.FULL
    for how, runs, beside, stood, others, told in (
        ("fails", True, 0, None, 0, (7000, 4 * full)),
        ("fails", False, 0, None, 0, None),
        ("fails", True, 0, None, 3, (7000, 1 * full)),
        ("wins", True, 2, None, 0, (0.0, 4 * full)),
        ("wins", True, 0, None, 0, None),
        ("breaks_off", True, 2, None, 0, None),
        ("breaks_off", True, 0, ("stood", "troop"), 0, ("stood", "troop", 4 * full)),
    ):
        strikes, asked = squad_at_work(men), []
        press = types.SimpleNamespace(
            **dict(runs=runs, beside=beside, men=[(0, full)] * 10, castle="castle", left=7000),
            **dict(luck=None, mates={}),
        )
        strikes.squads[0].storm = press
        strikes.aims.ended = lambda castle, troop, lost: ((castle, troop), lost)
        strikes.aims.learn = lambda *a, _asked=asked: _asked.append(a) or 1.5
        s = picture(men, crews={HIS: crews(p3=others)})
        strikes._ends(s, strikes.squads[0], how, stood)
        expected = told if stood is None else (told[:2], told[2])
        assert asked == ([("castle", press.men, *expected)] if told else []), (how, beside, others)
        assert strikes.storms[-1][:2] == (HIS, how) and strikes.squads[0].storm is None


def test_the_men_of_the_other_place_have_not_fallen_because_it_saw_first_that_he_has():
    """It takes its squad for a camp then, and nobody of it is at call at his castle any more. In 22 of 22 pairs of storms won by both
    places the one that looked later learnt from that how badly it had gone."""
    men, full = ring(6, OUT), strike.FULL
    for others, how, lost in (
        (dict(p3=0), "wins", 1),
        (dict(p3=2), "wins", 2),
        (dict(p3=0), "fails", 4),
        # of two other places one has seen it already, and one has not
        (dict(p3=3, p4=0), "wins", 0),
        ({}, "wins", 0),
    ):
        strikes, asked = squad_at_work(men), []
        strikes.squads[0].storm = types.SimpleNamespace(
            **dict(runs=True, beside=2, men=[(0, full)] * 10, castle="castle", left=7000),
            **dict(luck=None, mates=crews(p3=3) if len(others) == 1 else crews(p3=3, p4=1)),
        )
        strikes.aims.learn = lambda *a, _asked=asked: _asked.append(a) or 1.5
        strikes._ends(picture(men, crews={HIS: crews(**others)}), strikes.squads[0], how)
        assert asked[0][3] == lost * full, (others, how)


def test_each_look_at_a_storm_counts_the_men_of_the_other_place():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    more = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, stake=3000)
    strikes.decide(picture(men, beside=at_call(12), crews={HIS: crews(p3=12)}, **more))
    assert strikes.squads[0].storm
    now = dict(beside=at_call(9), crews={HIS: crews(p3=5, p4=4)}, tick=LATE + 32)
    strikes.decide(picture(men, **now, **more))
    assert strikes.squads[0].storm.mates == crews(p3=5, p4=4)


def test_a_storm_those_of_another_place_stayed_out_of_teaches_her_nothing():
    """It was reckoned with their men."""
    strikes, full = squad_at_work(men := ring(6, OUT)), strike.FULL
    strikes.aims.learn = None
    strikes.squads[0].storm = types.SimpleNamespace(
        runs=True, beside=0, men=[(0, full)] * 10, castle="castle", left=7000, luck=None
    )
    strikes._ends(picture(men, declined={HIS}), strikes.squads[0], "fails")
    assert strikes.storms[-1][:2] == (HIS, "fails") and strikes.storms[-1][3].luck is None


def test_once_they_go_in_all_of_them_have_the_order_to_attack_him_whoever_comes_at_them(
    monkeypatch,
):
    nobody_goes_ahead(monkeypatch)
    # who has it fights whoever catches him and goes on by himself; who is told to walk would stand there afterwards
    # (nach_dem_kampf_lord.txt)
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = dict(enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, foes=BESIDE_HIM, **s))
    gather = strikes.path[101][-1]
    x, y = gather
    # one of his fighters has found those who are still on their way
    men.update(ring(10, gather, first=107))
    near = {**BESIDE_HIM, 600: (SPEARMAN, (OUT[0] + 2, OUT[1]))}
    strikes.decide(picture(men, foes=near, tick=LATE + 32, **s))
    assert [goal for goal in strikes.goal.values() if goal[0] == "foe"]
    press = strikes.squads[0].storm
    near = {
        **near,
        700: (ARCHER, (x + 12, y)),
    }  # and an archer shoots at those who wait, when most of them are there: all of them go
    men.update(ring(3, gather, first=104))
    orders = strikes.decide(picture(men, foes=near, tick=LATE + 64, **s))
    assert press.runs and set(strikes.goal.values()) == {("lord", HIS_LORD)}
    orders = strikes.decide(picture(men, foes=near, tick=LATE + 96, **s))
    assert told(orders)["attack", HIS_LORD] >= 10 and ("attack", 600) not in told(orders)


def test_the_more_they_are_the_straighter_they_go_at_him():
    # the fire takes what it takes from all of them together, the time takes it from each of them
    row = {700 + n: (ARCHER, (226 + n % 8, 196 + n // 8)) for n in range(40)}
    foes = {**BESIDE_HIM, **row, 990: (SPEARMAN, (229, 199))}

    def way(number):
        men = ring(number, OUT)
        s = picture(men, foes=foes, enemy_lords={HIS: HIS_LORD})
        around = KEEP, strike.FIELD_ROUND
        squad = squad_at_work(men)
        his = squad.squads[0]
        return squad._storm(s, his, s["scene"](), OUT, around, HIS_LORD, LORD_AT, sorted(men)).way

    assert len(way(1)) > len(way(40)) + 5


def test_who_stands_beside_his_lord_strikes_on_whoever_strikes_at_him():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    x, y = LORD_AT
    at = dict.fromkeys(men, (x - 1, y))
    s = dict(enemy_lords={HIS: HIS_LORD}, tick=storm.tick + 400)
    orders = strikes.decide(picture(at, foes={600: (SPEARMAN, (x - 1, y + 1))}, **s))
    assert told(orders) == {("attack", HIS_LORD): 16}


def test_who_comes_to_a_storm_goes_in_with_the_others():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    late = ring(3, (OUT[0] + 3, OUT[1]), first=301)
    strikes.squads.append(strike.Squad(sorted(late), HIS, [OUT], LATE, inside=True))
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=storm.tick + 32)
    orders = strikes.decide(picture(men | late, **s))
    assert len(strikes.squads) == 1 and all(strikes.goal[nr] == ("lord", HIS_LORD) for nr in late)
    assert set(why(orders)) == {"strike_lord"}


def test_who_waits_for_a_wave_goes_in_when_his_squad_has_become_part_of_a_storm():
    """In a replayed match (27.12.2026, nachspiel_partie.py, match 1) five men stood 1,100 ticks where they had waited for a wave,
    near a lord who had next to nothing left: they belonged to a storm by then, and nobody told them to go."""
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    waits, works = 301, 302
    late = dict.fromkeys((waits, works), (OUT[0] + 3, OUT[1]))
    strikes.squads.append(strike.Squad(sorted(late), HIS, [OUT], LATE, inside=True))
    strikes.squads[-1].wave = "gathers"
    for nr, at in ((waits, CASTLE[0]), (works, CASTLE[1])):
        strikes._send(nr, ("house", at.number), [late[nr]], [late[nr]], [late[nr]])
        strikes.house[at.number] = at
    strikes.entry[waits] = [[late[waits]], 5, None]
    strikes.razes.add(works)
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=storm.tick + 32)
    strikes.decide(picture(men | late, **s))
    assert {strikes.goal[nr] for nr in late} == {("lord", HIS_LORD)}
    assert waits not in strikes.entry and works not in strikes.razes


def test_who_waits_where_a_lord_has_fallen_walks_only_when_somebody_sees_him():
    row, camp = Row(), strike.Camp([5], HIS, (3, 0))
    s = {"scene": lambda: row}
    assert strike.Strikes._waits_there(s, camp)[2] == (3, 0)
    row.edge = 2  # a soldier of his has come nearer
    assert strike.Strikes._waits_there(s, camp)[2] == tuple("out")


def test_who_is_shot_at_where_he_waits_for_a_storm_steps_out_of_it_and_the_others_go_on_waiting():
    # match 20261230T154958Z: two of 40 were shot at where they waited, all of them went in, 6 stood at the gathering place, and
    # they came to his lord one after the other over 346 ticks
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = dict(enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, foes=BESIDE_HIM, **s))
    gather, press = strikes.path[101][-1], strikes.squads[0].storm
    men.update(ring(4, gather))
    strikes.decide(picture(men, foes=BESIDE_HIM, tick=LATE + 32, **s))
    assert not press.runs, "it is worth it to wait for the others"
    before = strikes.entry[101][1]
    near = {**BESIDE_HIM, 700: (ARCHER, (gather[0] + 12, gather[1]))}
    seen = picture(men, foes=near, tick=LATE + 64, **s)
    orders = strikes.decide(seen)
    assert not press.runs and seen["scene"]().marks(gather)
    goes = {nr: tile for units, verb, tile, *_ in orders if verb == "move" for nr in units}
    assert set(goes) >= {101, 102, 103, 104}
    assert not seen["scene"]().marks(strikes.path[101][-1]), "where nobody sees him"
    assert strikes.entry[101][1] > before, "his way in is that much longer now"


def test_who_is_shot_at_goes_in_when_most_of_them_are_there():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = dict(enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, foes=BESIDE_HIM, **s))
    gather, press = strikes.path[101][-1], strikes.squads[0].storm
    men.update(ring(15, gather))
    near = {**BESIDE_HIM, 700: (ARCHER, (gather[0] + 12, gather[1]))}
    strikes.decide(picture(men, foes=near, tick=LATE + 32, **s))
    assert press.runs


def test_when_his_lord_has_gone_somewhere_else_before_they_go_in_they_think_anew():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, **s))
    first = strikes.squads[0].storm
    there = (LORD_AT[0] - 8, LORD_AT[1])
    strikes.decide(picture(men, lord=there, tick=LATE + 32, **s))
    again = strikes.squads[0].storm
    assert again is not first and apart(again.entry[-1], there) == 2
    assert (first.why, again.why) == ("moved", None)


def test_a_lord_nobody_gets_to_is_left_alone_for_a_while():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    s, press = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}), strikes.squads[0].storm
    # they stand where they are: a wall, a moat
    at, late = dict(men), int(press.until) + 1
    strikes.decide(picture(at, tick=late - 2, **s))
    assert strikes.squads[0].storm is press
    strikes.decide(picture(at, tick=late, **s))
    assert strikes.squads[0].storm is None and ("lord", HIS_LORD) in strikes.avoided
    assert press.why == "stuck"
    strikes.decide(picture(at, tick=late + strike.RESTS + strike.WAIT, **s))
    assert strikes.squads[0].storm is None and strikes.squads[0].wave == "gathers"
    # and one her men have found out they do not get at (army.py) from the start
    others = squad_at_work(ring(16, OUT))
    others.decide(picture(ring(16, OUT), unreachable={HIS_LORD: LORD_AT}, **s))
    assert others.squads[0].storm is None


def test_allied_assassins_who_wait_at_his_castle_are_reckoned_with():
    men, many = ring(6, OUT), {700 + n: (ARCHER, (242 + n, 210)) for n in range(20)}
    s = dict(foes={**BESIDE_HIM, **many}, enemy_lords={HIS: HIS_LORD})
    alone, together = squad_at_work(men), squad_at_work(men)
    alone.decide(picture(men, **s))
    assert alone.squads[0].storm is None
    together.decide(picture(men, beside=at_call(14), **s))
    press = together.squads[0].storm
    assert press and together.at_hand() == {HIS: sorted(men)}
    # she reckons with all of them and tells of her own
    assert (len(press.men), press.hers) == (20, 6)


def test_when_an_ally_goes_at_his_lord_they_think_of_it_at_once():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.squads[0].next = LATE + 300  # they have just thought of what to do
    strikes.goal, strikes.path = {nr: ("out", OUT) for nr in men}, {nr: [OUT] for nr in men}
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, **s))
    assert strikes.squads[0].storm is None
    s.update(stormed={HIS: storming(12, 0.5)}, beside=at_call(12))
    strikes.decide(picture(men, tick=LATE + 30, **s))
    assert strikes.squads[0].storm
    # once: when they have left it they do not begin again as long as the others are there
    strikes._break_off(picture(men, tick=LATE + 60, **s), strikes.squads[0], 300)
    strikes.decide(picture(men, tick=LATE + 60, **s))
    assert strikes.squads[0].storm is None
    # when others go at him later on, they think of that again
    strikes.decide(picture(men, tick=LATE + 90, **dict(s, stormed={})))
    strikes.squads[0].next = LATE + 900
    strikes.decide(picture(men, tick=LATE + 120, **s))
    assert strikes.squads[0].storm


def test_whom_the_others_call_come_from_the_houses_they_are_at(monkeypatch):
    nobody_goes_ahead(monkeypatch)
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))  # nobody knows where his lord is: a wave at his houses
    play(strikes, men, lambda _o: strikes.squads[0].wave == "works" and strikes.razes)
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=play.tick + 30)
    s.update(stormed={HIS: storming(12)}, beside=at_call(12))
    strikes.decide(picture(men, **s))
    assert set(strikes.goal.values()) == {("lord", HIS_LORD)} and strikes.squads[0].storm.hers == 8


def test_whom_the_others_call_stay_when_it_is_not_worth_it_and_tell_them():
    men, many = ring(2, OUT), {700 + n: (ARCHER, (242 + n, 210)) for n in range(20)}
    strikes = squad_at_work(men)
    s = dict(foes={**BESIDE_HIM, **many}, enemy_lords={HIS: HIS_LORD})
    assert strikes.front(picture(men, **s)).beside == at_call(2)
    calls = dict(s, stormed={HIS: storming(1, 0.0)}, beside=at_call(1))
    strikes.decide(picture(men, **calls))
    told = strikes.front(picture(men, **calls))
    assert strikes.squads[0].storm is None and (told.beside, told.declines) == ({}, (HIS,))
    # when the others have left him these are at call again
    strikes.decide(picture(men, tick=LATE + 30, **s))
    told = strikes.front(picture(men, tick=LATE + 30, **s))
    assert (told.beside, told.declines) == (at_call(2), ())


def test_who_has_set_off_counts_on_the_others_until_they_stay_out_of_it():
    """In probe 46 they left him 425 ticks after they had begun: the 30 men of the other place set off at that very tick."""
    men, s = ring(8, OUT), dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, stake=3000)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, beside=at_call(12), **s))
    (squad,) = strikes.squads
    assert squad.storm and len(squad.storm.men) == 8 + 12
    asked = []
    strikes.aims.expect = lambda _castle, troop, _worth, runs=False, began=0: (
        asked.append(len(troop)) or (0.0, 0.9 if len(troop) == 20 else 0.0, 0.0, 100.0)
    )
    squad.limit = LATE  # they do not wait any longer
    strikes.decide(picture(men, beside=at_call(12), tick=LATE + 30, **s))
    assert asked[-1] == 20 and squad.storm and squad.storm.runs
    strikes.decide(picture(men, declined={HIS}, tick=LATE + 60, **s))
    assert asked[-1] == 8 and not squad.storm


@pytest.mark.parametrize(
    ("falls", "stake", "go"),
    [
        (0.3, {}, False),
        (0.3, {"stake": 60000}, True),
        (0.0, {"stake": 60000}, False),
        (None, {}, True),
    ],
)
@pytest.mark.usefixtures("any_chance")
def test_those_at_work_at_his_houses_go_at_his_lord_as_soon_as_that_is_worth_more(falls, stake, go):
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    play(strikes, men, lambda _o: strikes.squads[0].wave == "works" and strikes.razes)
    before, squad = dict(strikes.goal), strikes.squads[0]
    # now they know where he is. The houses are about to fall: if he is likely to live on they leave them only for much more, but if
    # he falls the houses fall with him
    expect = strikes.aims.expect
    if falls is not None:
        strikes.aims.expect = lambda *told, **how: (0.0, falls, *expect(*told, **how)[2:])
    squad.next = play.tick + 30
    s = picture(men, tick=play.tick + 30, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, **stake)
    strikes.decide(s)
    assert (squad.storm is not None) is go
    assert strikes.goal == (dict.fromkeys(men, ("lord", HIS_LORD)) if go else before)


def test_what_those_bring_who_are_at_work():
    men = ring(2, (241, 214)) | ring(1, OUT, first=300)
    strikes, houses = squad_at_work(men), {h.number: h for h in CASTLE}
    for nr in (101, 102):
        strikes._send(nr, ("house", 1), [(241, 214)], [(241, 214)])
        strikes.razes.add(nr)
    s = picture(men)
    ticks = strike.felled([-strike.ROUND / 2] * 2, strike.blows_for(houses[1]))[0]
    squad = strikes.squads[0]
    assert strikes._at_work(s, squad, houses) == pytest.approx(houses[1].worth / ticks)
    assert strikes._at_work(s, squad, {}) == 0


def test_one_who_is_shut_in_does_not_keep_the_others_from_his_lord():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    asked, reckon = [], strikes._storm

    def from_there(s, squad, scene, root, *rest):
        asked.append(root)
        return None if len(asked) == 1 else reckon(s, squad, scene, root, *rest)

    men[116] = s["positions"][116] = (OUT[0] - 9, OUT[1])
    strikes._storm = from_there
    strikes.decide(s)
    assert asked == [OUT, men[116]] and strikes.squads[0].storm


def test_two_places_go_in_together(monkeypatch):
    nobody_goes_ahead(monkeypatch)
    far = HOME

    def runs(others, theirs):
        """Whether her men, who stand on the tile where they draw up, go in while those of her other place stand at `theirs`."""
        s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, beside=at_call(8, theirs))
        men = ring(8, OUT)
        strikes = squad_at_work(men)
        strikes.decide(picture(men, stormed={HIS: others}, **s))
        press = strikes.squads[0].storm
        assert press.entry == list(others.entry) or press.entry[0] == others.entry[0]
        gather = strikes.path[101][-1]
        at = dict.fromkeys(men, gather)
        strikes.decide(picture(at, tick=LATE + 32, stormed={HIS: others}, **s))
        assert strikes.squads[0].storm is press
        return press.runs

    entry = squad_at_work(ring(16, OUT))
    entry.decide(picture(ring(16, OUT), foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}))
    entry = entry.squads[0].storm.entry
    assert not runs(storming(8, entry=entry), far), "they wait for the men of her other place"
    assert runs(storming(8, entry=entry), entry[0]), "all of both places are there"
    assert runs(storming(8, runs=True, entry=entry), far), "the others have gone in"


def test_what_she_tells_her_other_places_of_her_own():
    """Only who is there, and nobody twice."""
    waits, walks, at_him = ring(3, OUT), ring(4, (190, 200), 201), ring(5, OUT, 301)
    men = {**waits, **walks, **at_him}
    strikes = squad_at_work(waits)
    strikes.squads.append(strike.Squad(sorted(walks), HIS, [OUT], LATE, walk=along(HOME, OUT)))
    strikes.squads.append(strike.Squad([401], OTHER, [OUT], LATE, walk=along(HOME, OUT)))
    entry = [OUT, LORD_AT]
    for units, chance, runs in ((at_him, 0.5, False), (ring(2, OUT, 501), 0.2, True)):
        squad = strike.Squad(sorted(units), HIS, [OUT], LATE, inside=True)
        squad.storm = types.SimpleNamespace(chance=chance, runs=runs, way=entry, last=0)
        strikes.squads.append(squad)
    # one of those who walk has fallen since she looked after them last, and the two of the last storm
    del men[204]
    men[401] = (190, 200)
    front = strikes.front(dict(picture(men), positions=men))
    assert front.out == {HIS: 3 + 3 + 5, OTHER: 1} and front.beside == at_call(3 + 5)
    ((ticks, number),) = front.comes[HIS]
    assert number == 3 and ticks == pytest.approx(25 * strike.WALK)
    assert [number for _, number in front.comes[OTHER]] == [1]
    those = front.storms[HIS]
    assert (those.men, those.runs, those.entry) == (5, True, entry)
    assert those.chance == pytest.approx(0.6)
    # of a squad all of whom have fallen nobody comes
    gone = strikes.front(dict(picture({}), positions={}))
    assert gone.comes == {HIS: [], OTHER: []} and gone.out == {HIS: 0, OTHER: 0}


def test_who_hunts_is_not_at_call_and_comes_when_the_hunt_is_over():
    """In probes 44 and 45 the men of the other place went in for a storm with those, found themselves alone and left again."""
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    hunting(strikes, men, foes, lambda orders: "strike_hunts" in why(orders), houses=())
    squad = hunters(strikes)
    s, party = picture(men, foes=foes, houses=(), tick=hunting.tick), set(squad.party)
    waits = sorted(set(men) - party)
    assert squad.wave == "works" and strikes.at_hand() == {HIS: waits} and party and waits
    squad.done = hunting.tick + 200
    front = strikes.front(s)
    assert sorted(front.beside[HIS]) == sorted((tuple(men[nr]), strike.FULL) for nr in waits)
    assert front.comes == {HIS: [(200, len(party))]}
    # she counts on them herself, too, when she thinks of a storm later
    assert (200, len(party)) in strikes._coming(s, squad)
    late = strikes.front(dict(s, tick=hunting.tick + 900))
    assert late.comes == {HIS: [(0, len(party))]}, "it takes longer than she has reckoned"
    # another place goes at his lord: those who wait go along at once, and whoever hunts comes after them
    more = dict(
        enemy_lords={HIS: HIS_LORD}, stormed={HIS: storming(12)}, beside=at_call(12), stake=3000
    )
    strikes.decide(dict(s, tick=hunting.tick + 32, **more))
    (storms,) = [one for one in strikes.squads if one.storm]
    assert sorted(storms.units) == waits and storms.storm.all[1] == len(waits)
    assert {nr for nr, (what, _) in strikes.goal.items() if what == "lord"} >= set(waits)


def test_whom_they_only_gather_for_they_leave_when_another_place_goes_at_his_lord():
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=foes, houses=()))
    assert hunters(strikes).wave == "gathers" and strikes.at_hand() == {HIS: sorted(men)}
    more = dict(
        enemy_lords={HIS: HIS_LORD}, stormed={HIS: storming(12)}, beside=at_call(12), stake=3000
    )
    strikes.decide(picture(men, foes=foes, houses=(), tick=LATE + 32, **more))
    assert all(squad.storm and squad.prey == set() for squad in strikes.squads)


def test_a_storm_begins_when_the_last_man_of_her_other_places_can_be_there(monkeypatch):
    nobody_goes_ahead(monkeypatch)
    men, s = ring(8, OUT), dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    meets = []
    for off in (0, 30):
        strikes = squad_at_work(men)
        there = at_call(8, (OUT[0] - off, OUT[1]))
        strikes.decide(picture(men, stormed={HIS: storming(8)}, beside=there, **s))
        press = strikes.squads[0].storm
        assert len(press.men) == 16 and press.ticks == press.meets + press.reckoned[3]
        meets.append(press.meets)
        assert strikes.squads[0].limit >= LATE + 1.5 * press.meets
    assert meets[1] == pytest.approx(meets[0] + 30 * strike.PACE, abs=2 * strike.PACE)


def test_who_stands_on_another_side_of_his_castle_goes_in_from_there(monkeypatch):
    """In probe 44 eleven of them walked half around it to those of the other place, and his lord had fallen without them."""
    nobody_goes_ahead(monkeypatch)
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD})
    far_side = (LORD_AT[0], LORD_AT[1] + apart(LORD_AT, OUT))
    others = squad_at_work(ring(16, OUT))
    others.decide(picture(ring(16, OUT), **s))
    entry = others.squads[0].storm.entry
    more = dict(stormed={HIS: storming(16, entry=entry)}, beside=at_call(16), **s)
    here, there = squad_at_work(ring(8, OUT)), squad_at_work(ring(8, far_side))
    here.decide(picture(ring(8, OUT), **more))
    there.decide(picture(ring(8, far_side), **more))
    with_them, alone = here.squads[0].storm, there.squads[0].storm
    assert with_them.way[with_them.last] == entry[0]
    assert apart(alone.way[alone.last], far_side) < apart(alone.way[alone.last], OUT)
    assert len(alone.men) == 24, "each reckons with all of them"


def test_two_storms_at_one_lord_go_the_way_of_the_first_that_has_one():
    first, second = storming(2, entry=()), storming(3, entry=(OUT, LORD_AT))
    assert first.and_(second).entry == second.and_(first).entry == [OUT, LORD_AT]


def test_what_her_other_places_tell_her():
    def front(**more):
        return strike.Front(**(dict(out={}, beside={}, storms={}) | more))

    at_him, too = storming(5, 0.5), storming(3, 0.2, runs=True)
    fronts = {
        2: front(out={HIS: 9}, beside=at_call(1), wounds={HIS: 1}),
        3: front(
            out={HIS: 7, OTHER: 1},
            beside=at_call(2),
            storms={HIS: at_him},
            wounds={HIS: 500},
            comes={HIS: [(300, 2)]},
            opens=(HIS,),
            home=strike.joint.Home(4, OUT),
            camps=(strike.joint.Home(6, FAR),),
            meetings={HIS: OUT},
        ),
        6: front(
            out={HIS: 3},
            beside=at_call(1, FAR),
            storms={HIS: too},
            wounds={HIS: 70},
            declines=(OTHER,),
        ),
    }
    s = strike.heard(fronts, 2)
    assert s["struck"] == {HIS: 10, OTHER: 1} and s["wounds"] == {HIS: 570}
    assert s["beside"] == {HIS: at_call(2)[HIS] + at_call(1, FAR)[HIS]} and s["opens"] == {HIS}
    assert s["crews"] == {HIS: crews(p3=2, p6=1)}
    assert s["comes"] == {HIS: [(300, 2)]}
    assert s["homes"] == {3: strike.joint.Home(4, OUT)}
    assert s["camps"] == {3: (strike.joint.Home(6, FAR),)} and s["meetings"] == {3: {HIS: OUT}}
    those = s["stormed"][HIS]
    assert (those.men, those.runs) == (8, True)
    assert those.chance == pytest.approx(0.6)
    assert s["declined"] == {OTHER}
    nothing = {name: {} for name in s} | {"opens": set(), "declined": set()}
    assert strike.heard({2: fronts[2]}, 2) == nothing


def test_those_of_her_other_places_who_are_on_the_way_are_worth_waiting_for():
    men, many = ring(5, OUT), {700 + n: (ARCHER, (242 + n, 210)) for n in range(20)}
    s = dict(foes={**BESIDE_HIM, **many}, enemy_lords={HIS: HIS_LORD}, houses=[])
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, comes={HIS: [(600, 20)]}, **s))
    assert "strike_holds" not in why(orders) and strikes.storms == []
    # and what she tells the others of hers who are on the way
    walks = on_the_way(ring(4, (190, 200)))
    ((ticks, number),) = walks.front(picture(ring(4, (190, 200)))).comes[HIS]
    assert number == 4 and ticks == pytest.approx(25 * strike.WALK)


# --- one tile on which all of hers gather before his castle ---

MEET = (222, 190)  # out of sight of his lord, and not on the way they set off on


def goes_at_him(men, tile=MEET, route=(OUT,)):
    """(Her strikes with a squad on its way to his lord, what it asked for: [(from where they come, how many)]) - where all of hers
    are well off to gather is `tile`."""
    strikes, asked = on_the_way(men, route=route), []
    strikes.squads[0].aim = aims.Aim(HIS, "lord", len(men), 1.0, 1.0)
    strikes._later = lambda *_told: 9.0  # they wait for others

    def meeting(_s, _enemy, starts, number):
        asked.append((starts, number))
        return tile

    strikes.aims.meeting = meeting
    return strikes, asked


def at_him(men, **more):
    """A look at his castle, with no house in it that would be worth a wave."""
    more = dict(enemy_lords={HIS: HIS_LORD}, houses=[]) | more
    return picture(men, foes=BESIDE_HIM, **more)


def tiles_told(orders):
    """{tile: how many} of those who are told to go to one."""
    found = {}
    for units, verb, tile, *_ in orders:
        assert verb == "move"
        found[tile] = found.get(tile, 0) + len(units)
    return found


def test_who_was_on_the_way_to_another_tile_goes_to_the_one_on_which_all_of_hers_gather():
    men = ring(6, (180, 200)) | ring(2, (172, 200), first=201)
    strikes, asked = goes_at_him(men)
    orders = strikes.decide(at_him(men))
    (squad,) = strikes.squads
    assert asked == [([(180, 200)], 8)], "all of them come from one place"
    assert squad.meeting == squad.gather == MEET and squad.walk[-1] == MEET
    assert why(orders) == {"strike_gathers": 8}
    # the next look finds the same one, and nobody chooses again
    strikes.decide(at_him(men, tick=LATE + 32))
    assert len(asked) == 1 and squad.gather == MEET


def test_the_first_of_her_places_chooses_the_tile_and_the_others_take_it():
    men, theirs = ring(6, (180, 200)), (228, 180)
    strikes, asked = goes_at_him(men)
    strikes.decide(at_him(men, meetings={3: {HIS: theirs, OTHER: OUT}}))
    assert asked == [] and strikes.squads[0].gather == theirs
    # when each has one after all, the one of the place with the lowest number counts
    for place, tile in ((3, MEET), (1, theirs)):
        strikes, _ = goes_at_him(men)
        strikes.aims.meetings[HIS] = MEET
        strikes.decide(at_him(men, meetings={place: {HIS: theirs}}))
        assert strikes.squads[0].gather == tile
        assert strikes.front(at_him(men)).meetings == {HIS: tile}


def soldier_near(tile, away):
    return {**BESIDE_HIM, 600: (SPEARMAN, (tile[0] + away, tile[1]))}


@pytest.mark.parametrize(("away", "stay"), [(25, True), (21, False)])
def test_the_tile_is_left_when_a_soldier_of_his_has_come_near_to_it(away, stay):
    men, other = ring(6, (180, 200)), (218, 210)
    strikes, asked = goes_at_him(men, tile=other)
    strikes.aims.meetings[HIS] = MEET
    s = picture(men, foes=soldier_near(MEET, away), enemy_lords={HIS: HIS_LORD})
    strikes.decide(s)
    assert strikes.squads[0].gather == (MEET if stay else other) and len(asked) == (not stay)


def test_a_tile_from_which_no_way_leads_to_him_any_more_is_chosen_anew():
    men, other = ring(6, (180, 200)), (218, 210)
    strikes, asked = goes_at_him(men, tile=other)
    strikes.aims.meetings[HIS] = MEET
    strikes.aims.way_in = lambda _scene, tile, _lord: None if tile == MEET else [tile, LORD_AT]
    strikes.decide(at_him(men))
    assert strikes.squads[0].gather == other and len(asked) == 1


def test_where_there_is_no_such_tile_each_goes_its_own_way_and_she_looks_again_a_month_later():
    men = ring(6, (180, 200))
    strikes, asked = goes_at_him(men, tile=None)
    for tick, times in ((LATE, 1), (LATE + 32, 1), (LATE + strike.PLANS, 2)):
        strikes.decide(at_him(men, tick=tick))
        assert len(asked) == times and strikes.squads[0].gather == OUT
        assert strikes.squads[0].meeting is None and strikes.aims.meetings == {}


def test_the_tile_from_which_most_of_them_come_is_named_first():
    """Whoever cannot get there does not count (aims.Aims.meeting)."""
    men, one, home = ring(3, (180, 200)), (243, 206), strike.joint.Home
    strikes, _ = goes_at_him(men)
    beside = {HIS: [(one, strike.FULL), ((200, 230), strike.FULL), ((201, 231), strike.FULL)]}
    s = at_him(men, beside=beside, camps={3: (home(9, (240, 160), reaches=(HIS,)),)})
    own, two = (180, 200), (200, 230)
    assert strikes._comers(s, HIS, sorted(men), 0) == (6, [own, two, one])
    assert strikes._comers(s, HIS, sorted(men), 15) == (15, [(240, 160), own, two, one])


def test_where_slaves_open_his_castle_there_is_no_such_tile():
    men = ring(6, (180, 200))
    strikes, asked = goes_at_him(men)
    strikes.sappers[HIS] = object()
    assert strikes._meeting(at_him(men), HIS, list(men)) is None and asked == []


def test_who_is_at_his_houses_goes_to_the_tile_another_place_has_named():
    men, theirs = ring(6, (216, 196)), (228, 180)
    for what, told in (("lord", {3: {OTHER: OUT}}), ("houses", {}), ("houses", {3: {HIS: theirs}})):
        strikes, asked = goes_at_him(men)
        squad = strikes.squads[0]
        squad.inside, squad.aim = True, goes_for(what, 6)
        strikes._gathers(at_him(men, meetings=told), squad)
        known = told.get(3, {}).get(HIS)
        assert squad.meeting == (known or (MEET if what == "lord" else None)), (what, told)
        assert len(asked) == (what == "lord")


def test_who_still_walks_hears_at_once_when_it_is_another_tile_and_who_has_it_is_not_told_again():
    men, theirs = ring(6, (216, 196)), (228, 180)
    strikes, _ = goes_at_him(men)
    squad = strikes.squads[0]
    squad.inside = True
    for tile in (MEET, MEET, theirs):  # nobody is idle: all of them are still on their way
        squad.meeting, sent = tile, []
        strikes._send = lambda nr, goal, *_way, _sent=sent: (
            _sent.append((nr, goal)) or strikes.goal.update({nr: goal})
        )
        heard = {goal for goal in strikes.goal.values()} != {("out", tile)}
        strikes._rest(at_him(men), squad)
        assert sent == ([(nr, ("out", tile)) for nr in men] if heard else [])


def test_that_there_is_no_such_tile_for_one_lord_says_nothing_about_another():
    men = ring(6, (180, 200))
    strikes, asked = goes_at_him(men, tile=None)
    s = at_him(men, lord_tiles={HIS: LORD_AT, OTHER: FAR})
    for enemy, times in ((HIS, 1), (HIS, 1), (OTHER, 2), (OTHER, 2)):
        assert strikes._meeting(s, enemy, list(men)) is None and len(asked) == times


def test_with_a_castle_that_is_gone_she_looks_for_such_a_tile_again_at_once():
    men = ring(6, (180, 200))
    strikes, asked = goes_at_him(men, tile=None)
    for tick, gone, times in (
        (LATE, 0, 1),
        (LATE + 32, 0, 1),
        (LATE + 64, 1, 2),
        (LATE + 96, 1, 2),
    ):
        strikes.decide(at_him(men, tick=tick, gone=gone))
        assert len(asked) == times


def test_who_waits_for_the_same_storm_somewhere_else_counts_when_they_choose_the_tile():
    men = ring(6, (180, 200))
    waits, reaches = strike.joint.Home(12, FAR, reaches=(HIS,)), dict(reaches=(HIS,))
    for every, starts, number in ((0, [(180, 200)], 6), (18, [(180, 200), FAR], 18)):
        strikes, asked = goes_at_him(men)
        strikes.squads[0].aim = strikes.squads[0].aim._replace(every=every)
        few = strike.joint.Home(0.4, (150, 150), **reaches)
        strikes.decide(at_him(men, homes={3: waits, 6: few, 7: waits._replace(reaches=())}))
        assert asked == [(starts, number)]


def test_those_of_her_other_places_who_are_there_already_count_too_but_not_from_everywhere():
    men, there = ring(6, (180, 200)), [(200 + 12 * n, 240) for n in range(5)]
    strikes, asked = goes_at_him(men)
    strikes.decide(
        at_him(men, beside={HIS: [(tile, strike.FULL) for tile in there for _ in range(2)]})
    )
    assert asked == [([(180, 200), *there[: strike.COMERS - 1]], 16)]


def test_before_his_castle_all_of_them_stand_on_that_one_tile():
    men = {101: MEET, 102: (216, 194), 103: (225, 188), 104: (219, 185)}
    strikes, _ = goes_at_him(men)
    strikes.squads[0].inside = True
    orders = strikes.decide(at_him(men, idle=sorted(men)))
    assert tiles_told(orders) == {MEET: 4} and set(why(orders)) <= {"strike_waits", "strike_holds"}
    assert set(strikes.goal.values()) == {("out", MEET)}
    # his goal stays, wherever he is for the moment
    strikes.decide(at_him(men, idle=[], tick=LATE + 32))
    assert set(strikes.goal.values()) == {("out", MEET)}


def test_who_does_not_get_to_that_tile_goes_out_of_sight_where_he_is():
    men = {101: MEET, 102: (216, 194)}
    strikes, _ = goes_at_him(men)
    strikes.squads[0].inside, shut = True, (216, 194)
    tree = types.SimpleNamespace(cost=lambda tile: None if tile == shut else 0.0, way=lambda t: [t])
    strikes._ways_back = lambda *_told: tree
    strikes.decide(at_him(men, idle=sorted(men)))
    assert strikes.goal == {101: ("out", MEET), 102: ("out", shut)}


def test_all_of_them_go_at_his_lord_from_that_tile_as_the_game_leads_them():
    men = ring(5, MEET) | ring(3, (216, 196), first=201)
    strikes, _ = goes_at_him(men)
    strikes._later, strikes.squads[0].inside = lambda *_told: 0.0, True
    strikes.aims.expect = lambda *_told, **_how: (500, 1.0, 1.0, 400.0)
    s = at_him(men, idle=sorted(men))
    orders = strikes.decide(s)
    (squad,) = strikes.squads
    press, scene = squad.storm, s["scene"]()
    assert press.way == strikes.aims.way_in(scene, MEET, LORD_AT)
    # they draw up on it as far on as nobody shoots at them and nobody of his is near
    here = press.way[press.last]
    assert drawn_up(strikes, men, here) and sum(tiles_told(orders).values()) == 8
    # one order leads them in from there
    assert {tuple(strikes.entry[nr][0]) for nr in men} == {(press.way[-1],)}


def test_when_others_of_hers_have_gone_in_already_nobody_walks_back_to_that_tile():
    near = (232, 182)
    men = ring(5, near)
    runs = {HIS: strike.Storming(9, 0.9, True, [MEET, LORD_AT])}
    for stormed, first in (({}, MEET), (runs, near)):
        strikes, _ = goes_at_him(men)
        strikes._later, strikes.squads[0].inside = lambda *_told: 0.0, True
        strikes.aims.expect = lambda *_told, **_how: (500, 1.0, 1.0, 400.0)
        strikes.decide(at_him(men, idle=sorted(men), stormed=stormed))
        assert strikes.squads[0].storm.way[0] == first


def test_when_nobody_is_out_against_him_any_more_the_tile_is_forgotten():
    men = ring(6, (180, 200))
    strikes, _ = goes_at_him(men)
    strikes.decide(at_him(men))
    assert strikes.front(at_him(men)).meetings == {HIS: MEET}
    strikes.decide(at_him({}, tick=LATE + 32))
    assert strikes.aims.meetings == {} and strikes.front(at_him({})).meetings == {}


# --- all her places at one lord (joint.py) ---

ELSEWHERE = (160, 215)  # the keep of her other place
NOBODY_COMES = {"gold": 0, "income": 0.0, "fire": 0, "arrivals": None}


def test_what_a_place_tells_the_others_of_those_at_its_keep():
    lord = goes_for("lord", 9)
    strikes, _ = planned(aims.Plan(None, lord, 9, 1.0, rate=0.4))
    men = {101: HOME, 102: HOME, 103: OUT}  # the third is far from it
    s = picture(men, means=NOBODY_COMES, health={101: aims.FULL, 102: aims.FULL / 2})
    way = strikes.aims.way(s, HIS, HOME)
    strikes.decide(s)
    his = {HIS: lord.rate}
    assert way and strikes.front(s).home == (1.5, HOME, NOBODY_COMES, (HIS,), 0.4, his, None)
    # a castle that slaves have to open first is nothing the others can count on
    strikes.aims.ways[HIS] = (LATE, LORD_AT, way._replace(opening=object()))
    assert strikes.front(s).home.reaches == ()


def test_the_storm_she_wants_all_of_them_for_stays_said_while_her_men_are_on_the_way(monkeypatch):
    every = goes_for("lord", 8)._replace(every=20)
    monkeypatch.setattr(strike.joint, "plan", lambda *_a: aims.Plan(None, every, 8, 1.0))
    strikes, _ = planned(aims.Plan())
    men = ring(8, HOME)
    s = picture(men, homes={3: strike.joint.Home(11, ELSEWHERE, None, (HIS,))})
    assert strikes.decide(s) == [] and strikes.front(s).home.says == HIS
    s = picture(men, homes={3: strike.joint.Home(12, ELSEWHERE, None, (HIS,))}, tick=LATE + 30)
    ((units, *_, enemy),) = strikes.decide(s)
    assert (units, enemy) == (sorted(men), HIS), "all of them are there now"
    strikes.planned = None
    assert strikes.front(s).home.says == HIS and strikes.front(s).home.men == 0
    assert strikes.front(dict(s, keeps={ME: HOME})).home.says is None, "he has fallen"


def test_she_reckons_anew_as_soon_as_the_first_of_her_places_names_another_lord():
    strikes, asked = planned(aims.Plan())
    for later, says in ((0, None), (8, None), (16, HIS), (24, HIS)):
        homes = {ME - 1: strike.joint.Home(4, ELSEWHERE, says=says)}
        strikes.decide(picture(ring(4, HOME), homes=homes, tick=LATE + later))
        assert len(asked) == (1 if says is None else 2)


def test_two_places_go_at_one_lord_together_whom_neither_would_go_at_alone():
    x, y = LORD_AT
    beside = [(x - 3 + n % 6, y + 2 + n // 6) for n in range(90)]
    foes = {500 + n: (SPEARMAN, at) for n, at in enumerate(beside)}
    foes |= {900 + n: (ARCHER, at) for n, at in enumerate(beside[:10])}
    more = dict(means=NOBODY_COMES, stake=9000, enemy_lords={HIS: HIS_LORD})
    more["enemies"] = [HIS, OTHER]  # at the last lord either of them would go by itself

    def match(*numbers):
        """{place: (the tick at which its men set off, what for)} within a few reckonings of theirs."""
        places = {
            place: (strike.Strikes(), at, dict.fromkeys(range(100 * place, 100 * place + n), at))
            for place, at, n in zip((ME, 3), (HOME, ELSEWHERE), numbers, strict=True)
        }
        fronts, went = {}, {}
        for tick in range(LATE - strike.SURVEY, LATE + 3 * strike.SURVEY, strike.SURVEY // 4):
            for place, (strikes, at, men) in places.items():
                if place in went:
                    continue
                keeps = {place: at, HIS: KEEP, OTHER: FAR}
                s = picture(men, foes, tick=tick, me=place, home=at, keeps=keeps, **more)
                s.update(strike.heard(fronts, place))
                # what trained his soldiers is down: from then on they wait for more men
                s["houses"] = {nr: h for nr, h in s["houses"].items() if h.kind not in raid.TRAINS}
                strikes.offer(s)  # whom she raises is asked before anybody is there (army.py)
                if tick >= LATE:
                    strikes.decide(s)
                fronts[place] = strikes.front(s)
                if strikes.sent:
                    went[place] = tick, strikes.sent[0].aim.what
        return went

    both = match(16, 17)
    assert {what for _, what in both.values()} == {"lord"} and len(both) == 2
    first, second = (tick for tick, _ in both.values())
    assert abs(first - second) <= strike.SURVEY // 4
    for alone in (match(16, 0), match(0, 17)):
        assert "lord" not in {what for _, what in alone.values()}


def test_who_is_wounded_counts_for_what_he_has_left():
    """None of them heals. She counted heads: four men with a quarter left were four men to those who planned with them."""
    men, full = ring(4, OUT), aims.FULL
    hurt = {nr: full / 4 for nr in men}
    assert strike.strength(men, {}) == 4 and strike.strength(men, hurt) == 1
    strikes = squad_at_work(men)
    s = picture(men, health=hurt)
    front = strikes.front(s)
    assert front.out == {HIS: 1} and strikes.struck() == {HIS: 4}
    assert front.beside == {HIS: [(OUT, full / 4)] * 4}
    assert strikes._others(s) == {HIS: aims.Others(1, 0.0)}
    # and at his lord each of them has what he has left, for the men of her other places, too
    strikes = squad_at_work(ring(16, OUT))
    those = dict(stormed={HIS: storming(1)}, beside={HIS: [(OUT, full / 4)] * 4})
    storm(strikes, ring(16, OUT), lambda _o: strikes.squads[0].storm.runs, **those)
    theirs = [health for _step, health in strikes.squads[0].storm.men[16:]]
    assert theirs == [full / 4] * 4


def test_wounded_men_at_home_do_not_set_off_as_if_they_were_whole():
    first, second = goes_for("lord", 3), goes_for("houses", 9, enemy=OTHER, waits=400)
    strikes, asked = planned(aims.Plan(first, second, 9))
    men = range(101, 109)
    hurt, s = dict.fromkeys(men, aims.FULL / 2), dict(houses=[*CASTLE, *THEIRS])
    strikes.decide(picture(men, health=hurt, enemies=[HIS, OTHER], **s))
    assert asked[0] == (4, {}) and strikes.struck() == {HIS: 6}, "six halves are three men"


def test_the_wounds_of_a_lord_stay_when_a_storm_is_over_and_her_other_places_hear_of_them():
    men, blow = ring(16, OUT), strike.FIGHT["melee"][ASSASSIN][LORD]
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    x, y = LORD_AT
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, lords_full={HIS: 105000})
    at = ring(4, (x - 1, y)) | ring(12, OUT, first=105)
    for later in (32, 64, 96):
        strikes.decide(picture(at, tick=storm.tick + later, **s))
    # four of them stood beside him for 64 ticks, and since some moment in the 32 before the first of these looks
    struck = 4 * (64 + 16) * blow
    assert strikes.aims.wounds == {HIS: struck} == strikes.front(picture(at, **s)).wounds
    assert strikes.squads[0].storm.left == 105000 - struck
    # what the men of her other places have taken off him counts, too: each of them reckons its own blows
    strikes.decide(picture(at, tick=storm.tick + 96, wounds={HIS: 30000}, **s))
    assert strikes.squads[0].storm.left == 105000 - struck - 30000


def test_what_her_quick_hand_has_counted_is_what_they_took_off_him_whether_they_stand_beside_him_or_not():
    men, blow = ring(16, OUT), strike.FIGHT["melee"][ASSASSIN][LORD]
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    x, y = LORD_AT
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, lords_full={HIS: 105000})
    at = ring(4, (x - 1, y)) | ring(12, OUT, first=105)
    soldier = next(iter(BESIDE_HIM))
    for later, blows in ((32, {}), (64, {HIS_LORD: 90.0, soldier: 50.0}), (96, {HIS_LORD: 7.5})):
        strikes.decide(picture(at, tick=storm.tick + later, blows=blows, **s))
    assert strikes.aims.wounds == {HIS: round(97.5 * blow)}
    assert strikes.squads[0].storm.left == 105000 - round(97.5 * blow)
    # and when nobody of them is out any more, too
    strikes.squads.clear()
    strikes.decide(picture(at, tick=storm.tick + 128, blows={HIS_LORD: 10}, idle=[], **s))
    assert strikes.aims.wounds == {HIS: round(107.5 * blow)}


def test_who_stands_beside_him_at_blows_with_somebody_else_takes_nothing_off_him():
    men, blow = ring(16, OUT), strike.FIGHT["melee"][ASSASSIN][LORD]
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    x, y = LORD_AT
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, lords_full={HIS: 105000})
    at = ring(4, (x - 1, y)) | ring(12, OUT, first=105)
    soldier = next(iter(BESIDE_HIM))
    # of the four one strikes him, one a soldier of his, one stands on over somebody who has fallen, one does nothing yet
    fights = {101: HIS_LORD, 102: soldier, 103: 0}
    for later in (32, 64, 96):
        strikes.decide(picture(at, tick=storm.tick + later, fights=fights, **s))
    assert strikes.aims.wounds == {HIS: 1 * (64 + 16) * blow}
    # and while none of them strikes him nothing is taken off him
    strikes.decide(picture(at, tick=storm.tick + 128, fights={}, **s))
    strikes.decide(picture(at, tick=storm.tick + 160, fights={}, **s))
    assert strikes.aims.wounds == {HIS: (1 * (64 + 16) + 16) * blow}


def test_a_storm_in_which_all_of_them_fall_teaches_her_that_it_costs_more():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    assert strikes.decide(picture({}, foes=BESIDE_HIM, tick=storm.tick + 32)) == []
    ((_enemy, how, units, press),) = strikes.storms
    assert (how, units, press.hers) == ("fails", [], 16) and strikes.squads == []
    # what it teaches goes by the health his lord had left and by all they have lost
    asked = []
    strikes = squad_at_work(men := ring(16, OUT))
    strikes.aims.learn = lambda *a: asked.append(a) or 2.5
    storm(strikes, men, lambda _o: strikes.squads[0].storm.runs)
    strikes.decide(picture({}, foes=BESIDE_HIM, tick=storm.tick + 32))
    ((*_rest, press),) = strikes.storms
    assert asked == [(press.castle, press.men, press.left, 16 * strike.FULL)]
    assert press.luck == 2.5


# --- who comes at them ---


def comes(gap, kind=SPEARMAN, nr=500, at=OUT):
    """An enemy who fights hand to hand, so many tiles east of a tile."""
    return {nr: (kind, (at[0] + gap, at[1]))}


@pytest.mark.usefixtures("any_chance")
def test_whoever_comes_close_is_met_by_as_many_as_it_takes_and_the_others_go_on():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    before = dict(strikes.goal)
    after = strikes.decide(picture(men, foes=comes(strike.CLOSE), tick=LATE + 30))
    takes = strike.math.ceil(strike.SURE * battle.needed({SPEARMAN: 1}, ASSASSIN, strike.FIGHT))
    assert told(after)["attack", 500] == takes == 2
    assert why(after)["strike_guards"] == takes
    fight = {nr for nr, (what, _aim) in strikes.goal.items() if what == "foe"}
    same = {nr: goal for nr, goal in before.items() if nr not in fight and goal[0] == "house"}
    assert {nr: strikes.goal[nr] for nr in same} == same


@pytest.mark.parametrize(
    ("shot", "kind", "far", "waits"),
    [
        ("his", SPEARMAN, strike.CLOSE, True),  # he comes to them, out of his archers' line
        ("both", SPEARMAN, strike.CLOSE, False),  # her man is under fire where he stands, too
        ("none", SPEARMAN, strike.CLOSE, False),
        ("his", SPEARMAN, strike.STRIKES, False),  # he is there
        ("his", ARCHER, strike.CLOSE, False),  # a shooter does not come
    ],
)
def test_who_stands_in_cover_lets_a_soldier_come_out_of_his_archers_line(shot, kind, far, waits):
    men, foes = ring(8, OUT), comes(far, kind=kind)
    under = {"his": {foes[500][1]}, "both": {foes[500][1], OUT}, "none": set()}[shot]
    s = picture(men, foes=foes)
    s["scene"]().shot = under.__contains__
    orders = squad_at_work(men).decide(s)
    assert (("attack", 500) not in told(orders)) is waits


def test_who_is_not_close_yet_is_nobodys_business():
    men = ring(8, OUT)
    orders = squad_at_work(men).decide(picture(men, foes=comes(strike.CLOSE + 1)))
    assert not [o for o in orders if o[1] == "attack"]


def test_an_archer_who_comes_along_takes_one_man():
    men = ring(6, OUT)
    orders = squad_at_work(men).decide(picture(men, foes=comes(strike.CLOSE, kind=ARCHER)))
    assert told(orders)["attack", 500] == 1


def test_nobody_goes_in_to_one_who_stands_near_the_keep():
    # there all of his shooters hit them: only who strikes at them already is fought
    edge = LORD_AT[0] - strike.INSIDE
    near, out = ({500: (SPEARMAN, (x, LORD_AT[1]))} for x in (edge, edge - 1))
    men = ring(8, (edge - strike.CLOSE + 1, LORD_AT[1]))
    assert ("attack", 500) not in told(squad_at_work(men).decide(picture(men, foes=near)))
    assert ("attack", 500) in told(squad_at_work(men).decide(picture(men, foes=out)))
    men = ring(8, (edge - strike.STRIKES, LORD_AT[1]))
    assert ("attack", 500) in told(squad_at_work(men).decide(picture(men, foes=near)))


@pytest.mark.usefixtures("any_chance")
def test_only_who_is_near_lends_help():
    enemy = OUT[0] + strike.CLOSE
    men = ring(1, OUT) | ring(4, (enemy - strike.HELP, OUT[1]), first=110)
    away = ring(4, (enemy - strike.HELP - 1, OUT[1]), first=120)
    orders = squad_at_work(men | away).decide(picture(men | away, foes=comes(strike.CLOSE)))
    fight = {nr for units, verb, *_rest in orders if verb == "attack" for nr in units}
    assert len(fight) == 2 and 101 in fight and not fight & set(away)
    alone = ring(1, OUT) | away
    orders = told(squad_at_work(alone).decide(picture(alone, foes=comes(strike.CLOSE))))
    assert orders["attack", 500] == 1


def test_who_comes_together_is_met_by_enough_for_all_of_them():
    three = comes(3) | comes(4, nr=501) | comes(5, nr=502)
    men = ring(9, OUT)
    orders = told(squad_at_work(men).decide(picture(men, foes=three)))
    needed = battle.needed({SPEARMAN: 3}, ASSASSIN, strike.FIGHT)
    at_them = sum(n for (verb, _what), n in orders.items() if verb == "attack")
    assert at_them >= strike.math.ceil(strike.SURE * needed) and ("attack", 500) in orders


@pytest.mark.usefixtures("any_chance")
def test_the_nearest_of_them_turn_on_who_comes_close_whatever_their_numbers():
    men = {101: (209, 200), 102: (212, 201), 103: (215, 200), 105: (214, 200)}
    strikes = squad_at_work(men)
    for later in (0, 30, 60):
        orders = strikes.decide(picture(men, foes=comes(strike.CLOSE), tick=LATE + later))
        assert [units for units, verb, *_rest in orders if verb == "attack"] == [[103, 105]]


def test_two_who_come_at_them_far_from_each_other_are_two_matters():
    apart_by = strike.HELP + 1
    men = ring(1, OUT) | ring(1, (OUT[0], OUT[1] + apart_by + 1), first=201)
    foes = comes(3) | comes(3, nr=501, at=men[201])
    orders = told(squad_at_work(men).decide(picture(men, foes=foes)))
    assert orders == {("attack", 500): 1, ("attack", 501): 1}


def test_against_two_who_are_far_from_each_other_go_as_many_as_against_one_each():
    there = (OUT[0], OUT[1] + strike.HELP + 2)
    men, foes = ring(4, OUT) | ring(4, there, first=201), comes(3) | comes(3, nr=501, at=there)
    orders = told(squad_at_work(men).decide(picture(men, foes=foes)))
    alone = told(squad_at_work(ring(4, OUT)).decide(picture(ring(4, OUT), foes=comes(3))))
    assert orders["attack", 500] == orders["attack", 501] == alone["attack", 500]


@pytest.mark.usefixtures("any_chance")
def test_they_stay_at_him_until_he_is_gone_or_far_off_again():
    men = ring(2, OUT)
    strikes = squad_at_work(men)
    assert told(strikes.decide(picture(men, foes=comes(5)))) == {("attack", 500): 2}
    # another one comes nearer: nobody changes sides
    both = comes(strike.HELP) | comes(3, nr=501)
    assert told(strikes.decide(picture(men, foes=both, tick=LATE + 30))) == {("attack", 500): 2}
    back = picture(men, foes=comes(strike.HELP), tick=LATE + 60)
    assert told(strikes.decide(back)) == {("attack", 500): 2}
    off = picture(men, foes=comes(strike.HELP + 1), tick=LATE + 90)
    assert ("attack", 500) not in told(strikes.decide(off))


def test_nobody_goes_at_a_lord_or_at_who_stands_beside_him():
    x, y = LORD_AT
    men, beside = ring(12, (x - 8, y)), (x - strike.LORDS_REACH, y)
    foes = {500: (SPEARMAN, beside), 501: (ARCHER, (x, y + 2)), 502: (LORD, LORD_AT)}
    orders = squad_at_work(men).decide(picture(men, foes=foes))
    assert not [o for o in orders if o[1] == "attack"]
    farther = {500: (SPEARMAN, (beside[0] - 1, y))}
    assert [o for o in squad_at_work(men).decide(picture(men, foes=farther)) if o[1] == "attack"]
    # one of two lords is enough
    s = picture(foes={500: (SPEARMAN, (x, y + 2)), 501: (SPEARMAN, (200, 200))})
    s["lord_tiles"][OTHER] = FAR
    assert set(strike.Strikes()._foes(s)) == {501}


def test_his_shooters_around_the_keep_are_nobodys_goal():
    # in seven trials nobody ever got at one of them there
    x, y = LORD_AT
    men = ring(8, (x - strike.INSIDE - 1, y))
    at_the_keep = {500: (SLINGER, (x - strike.INSIDE, y)), 501: (ARCHER, (x - 3, y + 2))}
    orders = squad_at_work(men).decide(picture(men, foes=at_the_keep))
    assert not [o for o in orders if o[1] == "attack"]


def test_an_enemy_they_cannot_get_at_is_left_alone():
    men, guards = ring(8, OUT), comes(4, kind=SLINGER) | comes(5, nr=501)
    out_of_reach = {nr: tile for nr, (_kind, tile) in guards.items()}
    s = picture(men, foes=guards, unreachable=out_of_reach)
    assert not [o for o in squad_at_work(men).decide(s) if o[1] == "attack"]
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, foes=guards))
    assert {what for _u, verb, what, *_ in orders if verb == "attack"} == {500, 501}
    assert not [o for o in strikes.decide(dict(s, tick=LATE + 30)) if o[1] == "attack"]


# --- the houses ---


def test_a_house_beside_the_lord_is_left_alone():
    x, y = LORD_AT
    near, far = (house(1, GRANARY, (x + strike.LORDS_REACH + more, y - 2), HIS) for more in (0, 1))
    hovel = house(2, HOVEL, (238, 186))
    for his, left in (([near, hovel], {2}), ([far, hovel], {1, 2})):
        assert set(strike.Strikes()._houses(picture(houses=his), HIS)) == left


def test_a_house_the_lord_comes_to_is_left_at_once():
    men, pair = ring(4, (240, 216)), [house(1, GRANARY, (242, 214)), house(8, HOVEL, (250, 214))]
    strikes = squad_at_work(men)
    strikes.goal = {101: ("house", 1), 102: ("house", 1), 103: ("house", 8), 104: ("house", 8)}
    strikes.path = {nr: [(241, 216)] for nr in men}
    strikes.tiles, strikes.back = {nr: [(241, 216)] for nr in men}, {nr: [] for nr in men}
    strikes.house = {h.number: h for h in pair}
    strikes.decide(picture(men, houses=pair, lord=(258, 216)))
    assert at_houses(strikes) == {1: 2}


def at_work(men, number, houses=CASTLE):
    """Her strikes with these men striking at one house, in the middle of a wave."""
    strikes = squad_at_work(men)
    strikes.squads[0].wave = "works"
    strikes.goal = dict.fromkeys(men, ("house", number))
    strikes.path = {nr: [tile] for nr, tile in men.items()}
    strikes.tiles, strikes.back = {nr: [tile] for nr, tile in men.items()}, {nr: [] for nr in men}
    strikes.razes, strikes.house = set(men), {h.number: h for h in houses}
    return strikes


BESIDE = (241, 216)  # west of the granary, number 1


def test_a_felled_house_is_counted_and_its_men_go_on():
    men, left = ring(2, BESIDE), [h for h in CASTLE if h.number != 1]
    strikes = at_work(men, 1)
    assert told(strikes.decide(picture(men))) == {("raze", 1): 2}
    strikes.decide(picture(men, houses=left, tick=LATE + 90))
    assert strikes.tally["razed"] == {GRANARY: 1} and 1 not in at_houses(strikes)
    # one that vanishes while nobody stands at it was not felled by them
    strikes = at_work(ring(2, (230, 216)), 1)
    strikes.decide(picture(ring(2, (230, 216)), houses=left, tick=LATE + 30))
    assert strikes.tally["razed"] == {}
    # nor are those they stood at when his lord fell, and with him all he had
    strikes = at_work(men, 1)
    strikes.decide(picture(men, houses=(), tick=LATE + 30, keeps={ME: HOME}, lord=None))
    assert strikes.tally["razed"] == {} and strikes.squads == []


def test_a_house_that_falls_frees_its_own_men_only():
    men = {101: BESIDE, 102: (230, 216), 103: (237, 188)}
    strikes = at_work(men, 1)
    strikes.goal[103] = ("house", 4)
    strikes._look(picture(men, houses=[h for h in CASTLE if h.number != 1]))
    # one of its men stood at it, the other one was still on his way
    assert strikes.goal == {103: ("house", 4)} and strikes.tally["razed"] == {GRANARY: 1}
    # somebody else's man who stands beside it did not fell it
    men = {102: (230, 216), 103: BESIDE}
    strikes = at_work(men, 1)
    strikes.goal[103] = ("house", 4)
    strikes._look(picture(men, houses=[h for h in CASTLE if h.number != 1]))
    assert strikes.goal == {103: ("house", 4)} and strikes.tally["razed"] == {}


def test_a_number_the_game_gave_to_another_house_is_no_goal_any_more():
    men = ring(2, BESIDE)
    strikes = at_work(men, 1)
    anew = [house(1, HOVEL, (270, 240)) if h.number == 1 else h for h in CASTLE]
    strikes._look(picture(men, houses=anew, tick=LATE + 90))
    assert strikes.tally["razed"] == {GRANARY: 1} and strikes.goal == {}


def test_a_house_that_burns_needs_nobody():
    men = ring(2, BESIDE)
    strikes = at_work(men, 1)
    fire = [house(1, GRANARY, (242, 214), burns=True) if h.number == 1 else h for h in CASTLE]
    strikes.decide(picture(men, houses=fire, tick=LATE + 30))
    assert 1 not in at_houses(strikes) and strikes.tally["razed"] == {}


def test_who_gets_no_blow_in_tries_another_side_and_then_another_house():
    men, one = {101: BESIDE}, [h for h in CASTLE if h.number == 1]
    strikes = at_work(men, 1, one)
    tick, tried = LATE, []
    for _ in range(strike.CHECKED):
        strikes.decide(picture(men, houses=one, idle=[101], tick=tick))
        strikes.decide(picture(men, houses=one, idle=[101], tick=tick + strike.VAIN))
        tried = strikes.vain.get(1, tried)
        strikes.goal, strikes.path = {101: ("house", 1)}, {101: [(242 + len(tried), 213)]}
        strikes.razes, strikes.still = {101}, {}
        tick += strike.VAIN + 30
    assert strikes.avoided[("house", 1)] > tick and 1 not in strikes.vain
    s = picture(men, houses=one, tick=tick)
    assert strikes._houses(s, HIS) == {}
    strikes._look(dict(s, tick=strikes.avoided[("house", 1)] - 1))
    assert strikes._houses(s, HIS) == {}
    strikes._look(dict(s, tick=strikes.avoided[("house", 1)]))
    assert set(strikes._houses(s, HIS)) == {1}


def test_his_time_before_a_house_begins_anew_when_he_has_struck_in_between():
    men, one = {101: BESIDE}, [h for h in CASTLE if h.number == 1]
    strikes = at_work(men, 1, one)
    for later, idle in ((0, [101]), (100, []), (strike.VAIN, [101]), (2 * strike.VAIN - 1, [101])):
        strikes.decide(picture(men, houses=one, idle=idle, tick=LATE + later))
        assert strikes.vain == {}, later
    # then he leaves this side of it, and has to come to the next one before he strikes
    strikes._look(picture(men, houses=one, idle=[101], tick=LATE + 2 * strike.VAIN))
    assert strikes.vain == {1: [BESIDE]} and strikes.goal == {} and strikes.razes == set()


def test_what_was_in_vain_at_a_house_does_not_count_for_the_next_one_with_its_number():
    strikes = at_work({101: BESIDE}, 1)
    strikes.vain = {1: [BESIDE], 2: [(259, 189)]}
    strikes._look(picture({101: BESIDE}, houses=[h for h in CASTLE if h.number != 1]))
    assert strikes.vain == {2: [(259, 189)]}


def test_a_side_from_which_nobody_got_a_blow_in_is_not_taken_again():
    men, one = {101: OUT}, [h for h in CASTLE if h.number == 1]
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=one))
    first = strikes.tiles[101][-1]
    again = squad_at_work(men)
    again.vain = {1: [first]}
    again.decide(picture(men, houses=one))
    assert again.tiles[101][-1] != first


def test_who_waits_for_the_others_has_not_stood_there_in_vain():
    men = ring(5, OUT)
    strikes, foes = together(squad_at_work(men)), ONE_ARCHER
    strikes.decide(picture(men, foes=foes))
    first = min(men, key=lambda nr: apart(men[nr], strikes.path[nr][-1]))
    men[first] = strikes.path[first][-1]
    for later in range(30, 3 * strike.VAIN, 30):
        strikes.decide(picture(men, foes=foes, idle=[first], tick=LATE + later))
        assert first in strikes.entry, later


def test_who_waited_long_for_the_wave_has_not_stood_there_in_vain_when_it_begins():
    men = ring(1, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=ONE_ARCHER))
    at, goal = {101: strikes.path[101][-1]}, strikes.goal[101]
    strikes.path[101] = [at[101]]
    strikes.squads[0].wave, strikes.entry[101][2] = "works", LATE + 3 * strike.VAIN
    # the picture after he was told to go in still shows him standing there
    for later in (30, 3 * strike.VAIN - 1, 3 * strike.VAIN, 3 * strike.VAIN + 30):
        strikes.decide(picture(at, foes=ONE_ARCHER, tick=LATE + later, idle=[101]))
    assert strikes.goal[101] == goal and 101 not in strikes.entry and strikes.vain == {}


def test_the_time_he_stood_without_a_goal_does_not_count_before_his_house():
    men, one = {101: BESIDE}, [h for h in CASTLE if h.number == 1]
    strikes = squad_at_work(men)
    for later in (0, strike.VAIN):
        strikes._look(picture(men, houses=one, idle=[101], tick=LATE + later))
    strikes._send(101, ("house", 1), [BESIDE])
    strikes.house[1] = one[0]
    for later in (strike.VAIN + 30, 2 * strike.VAIN + 29):
        strikes._look(picture(men, houses=one, idle=[101], tick=LATE + later))
        assert strikes.vain == {}, later
    strikes._look(picture(men, houses=one, idle=[101], tick=LATE + 2 * strike.VAIN + 30))
    assert strikes.vain == {1: [BESIDE]}


def test_an_enemy_nobody_gets_at_is_left_alone_for_a_while():
    men = ring(2, OUT)
    strikes, foes = squad_at_work(men), comes(4)
    strikes.decide(picture(men, foes=foes, houses=()))
    until = 10 + strike.STUCK + strike.AVOIDED
    looks = {10: True, 9 + strike.STUCK: True, 10 + strike.STUCK: False, until - 1: False}
    for later, at_him in {**looks, until: True}.items():
        orders = strikes.decide(picture(men, foes=foes, houses=(), idle=[*men], tick=LATE + later))
        assert (("attack", 500) in told(orders)) is at_him, later


def test_the_slaves_of_her_places_leave_the_houses_to_them():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    orders = strikes.decide(picture(men, foes=comes(4), tick=LATE + 30))
    houses = set(at_houses(strikes))
    assert ("attack", 500) in told(orders) and houses
    assert strikes.claims() == dict.fromkeys(houses, 1.0)


# --- a few of them at some of his soldiers ---

STRAYS = {600 + n: (SPEARMAN, (232 + n, 224)) for n in range(3)}  # out of the reach of his lord


def hunting(strikes, men, foes, until, tick=LATE, step=32, changes=None, **more):
    """They go at his soldiers: every man walks a tile in 16 ticks where he is sent, and who is told to attack somebody two tiles
    away strikes at him; nobody strikes back. `foes` is changed: {unit: (type, tile)}. `until(orders)` ends it."""
    left = {nr: strike.FIGHT["health"][kind] for nr, (kind, _tile) in foes.items()}
    busy = set(men)
    for now in range(tick, tick + 6000, step):
        if changes:
            changes(now - tick, foes)
        idle = [nr for nr in men if nr not in busy]
        orders = strikes.decide(picture(men, tick=now, idle=idle, foes=foes, **more))
        hunting.tick = now
        if until(orders):
            return orders
        busy = set()
        for units, verb, what, *_ in orders:
            for nr in units:
                goal = foes[what][1] if verb == "attack" else what
                if verb == "attack" and apart(men[nr], goal) <= 2:
                    left[what] -= strike.FIGHT["melee"][ASSASSIN][foes[what][0]] * step
                    busy.add(nr)
                elif men[nr] != goal:
                    tiles = MEADOW.lines.map.way(ASSASSIN, men[nr], goal).tiles
                    men[nr] = tiles[min(step // strike.PACE, len(tiles) - 1)]
                    busy.add(nr)
        for nr in [nr for nr, health in left.items() if health <= 0]:
            del left[nr], foes[nr]
    raise AssertionError("it never came to that")


def test_as_many_as_it_takes_go_together_at_soldiers_who_stand_away_from_the_others():
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    s = picture(men, foes=foes, houses=())
    orders = strikes.decide(s)
    ((enemy, units, found),) = strikes.hunts
    assert enemy == HIS and found.falls == set(STRAYS) and found.gain > 0
    assert len(units) == found.men < len(men) and set(units) == hunters(strikes).party
    # each of his has somebody, nobody two more than the others
    at = [sum(goal == ("foe", nr) for goal in strikes.goal.values()) for nr in STRAYS]
    assert sum(at) == len(units) and max(at) - min(at) <= 1 <= min(at)
    assert set(why(orders)) <= {"strike_covers", "strike_waits"}
    # out of sight until most of them are there, and then all at once
    gathers = {strikes.path[nr][-1] for nr in units}
    assert all(s["scene"]().hidden(tile) for tile in gathers) and hunters(strikes).wave == "gathers"
    orders = hunting(strikes, men, foes, lambda orders: "strike_hunts" in why(orders), houses=())
    assert hunters(strikes).wave == "works" and why(orders)["strike_hunts"] == len(units)
    # the others stay where they are
    assert {strikes.goal[nr][0] for nr in set(men) - set(units)} == {"out"}
    hunting(strikes, men, foes, lambda _o: not foes, tick=hunting.tick + 32, houses=())
    # it is over, and they think again
    tick = hunting.tick + 32
    hunting(
        strikes, men, foes, lambda _o: not any(q.wave for q in strikes.squads), tick=tick, houses=()
    )
    assert all(squad.prey == set() for squad in strikes.squads) and hunting.tick <= tick + 64


def test_whose_man_has_fallen_goes_at_the_next_one_of_those_they_hunt():
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    hunting(strikes, men, foes, lambda orders: "strike_hunts" in why(orders), houses=())
    party, fallen = hunters(strikes).party, min(foes)
    free = [nr for nr in party if strikes.goal[nr] == ("foe", fallen)]
    assert free and len(party) >= len(foes)
    del foes[fallen]
    strikes.decide(picture(men, foes=foes, houses=(), tick=hunting.tick + 32))
    assert {strikes.goal[nr] for nr in party} == {("foe", nr) for nr in foes}
    assert hunters(strikes).party == party
    # nobody of the others goes after them
    assert {strikes.goal[nr][0] for nr in set(men) - party} == {"out"}


def test_a_hunt_ends_when_its_time_is_up_and_they_are_at_call_again():
    """In team probe 61 all 63 men at Saladin's castle went after ten soldiers who did not stand and wait for them, and 38 of them came
    together again 4,000 ticks later."""
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    hunting(strikes, men, foes, lambda orders: "strike_hunts" in why(orders), houses=())
    squad = hunters(strikes)
    # all of them have gone away together, out of the sight of those who hunt them
    for nr in foes:
        foes[nr] = (SPEARMAN, (foes[nr][1][0], 262))
    squad.done = hunting.tick + 64
    strikes.decide(picture(men, foes=foes, houses=(), tick=squad.done - 1))
    waits = sorted(set(men) - squad.party)
    assert squad.prey == set(STRAYS) and strikes.at_hand() == {HIS: waits} and squad.party
    strikes.decide(picture(men, foes=foes, houses=(), tick=squad.done))
    assert squad.prey == set() and squad.wave is None and strikes.at_hand() == {HIS: sorted(men)}
    assert {what for what, _ in strikes.goal.values()} == {"out"}


def test_who_has_hunted_goes_out_of_sight_again_and_not_at_a_house_by_himself():
    """In team probe 61 thirty of them tore down farms after a hunt, one here and one there."""
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    hunting(strikes, men, foes, lambda orders: "strike_hunts" in why(orders), houses=())
    squad = hunters(strikes)
    orders = strikes.decide(picture(men, tick=hunting.tick + 32))
    assert not at_houses(strikes) and why(orders) == {"strike_waits": 8}
    assert (squad.wave, squad.hunts, squad.next) == (None, False, hunting.tick + 32 + strike.RESTS)


def test_a_house_a_computer_lord_does_not_miss_is_worth_less_to_her_wherever_she_weighs_it():
    plain, felt = (
        strike.Strikes()._houses(picture(**how), HIS) for how in ({}, {"rulers": {HIS: 2}})
    )
    assert plain == {nr: house for nr, house in picture()["houses"].items() if nr in plain}
    part = strike.aims.FELT
    for nr, house in plain.items():
        assert (felt[nr].worth, felt[nr].same) == pytest.approx(
            (part * house.worth, part * house.same)
        )
        assert felt[nr].corner == house.corner and felt[nr].health == house.health
    assert any(house.same for house in plain.values()), (
        "his market brings gold as other houses of his do"
    )


def test_who_hunts_goes_from_station_to_station_until_he_is_near_his_man():
    strikes, his = squad_at_work([101]), (240, 200)
    stations = [(225, 190), (232, 195), (239, 200)]
    foes = {600: (SPEARMAN, his)}
    for here, does in (
        ((222, 188), ("move", stations[1])),  # he has come to the first of them
        ((210, 188), ("move", stations[0])),
        ((his[0] - strike.HELP, his[1]), ("attack", 600)),  # wherever he should have gone
    ):
        strikes._send(101, ("foe", 600), list(stations))
        verb, what, reason = strikes._step(picture({101: here}, foes=foes), 101, one_of())
        assert (verb, what, reason) == (*does, "strike_hunts"), here
    strikes._send(101, ("foe", 600), stations[-1:])
    assert strikes._step(picture({101: (222, 188)}, foes=foes), 101, one_of())[0] == "attack"


def test_a_soldier_who_has_gone_to_his_lord_is_left_alone():
    men, foes = ring(8, OUT), dict(STRAYS)
    strikes = squad_at_work(men)
    hunting(strikes, men, foes, lambda orders: "strike_hunts" in why(orders), houses=())
    foes[600] = (SPEARMAN, (LORD_AT[0] - strike.LORDS_REACH, LORD_AT[1]))
    strikes.decide(picture(men, foes=foes, houses=(), tick=hunting.tick + 32))
    assert hunters(strikes).prey == {601, 602} and ("foe", 600) not in strikes.goal.values()


def test_they_hunt_only_when_nothing_else_brings_more():
    """Enough men for his lord go at him, however many of his soldiers stand about; too few go at these."""
    foes = {**BESIDE_HIM, **STRAYS}
    lord = dict(enemy_lords={HIS: HIS_LORD}, houses=(), stake=3000)
    for number, hunts in ((16, False), (4, True)):
        strikes = squad_at_work(men := ring(number, OUT))
        strikes.decide(picture(men, foes=foes, **lord))
        assert (bool(strikes.hunts), bool(strikes.storms)) == (hunts, not hunts), number
        # and what she held against each other can be read afterwards
        ((enemy, thought),) = strikes.thoughts
        assert (enemy, thought.units) == (HIS, sorted(men))
        assert thought.does == ("hunt" if hunts else "storm")
        best = max(thought.now, thought.later, thought.wave, thought.hunt)
        assert best == (thought.hunt if hunts else thought.now) > 0
    # and a wave at houses that bring more goes first
    rich = squad_at_work(men := ring(8, OUT))
    near = [house(80 + n, MARKET, (224 + 6 * n, 176)) for n in range(4)]
    rich.decide(picture(men, foes=STRAYS, houses=near))
    assert rich.waves and not rich.hunts
    assert [thought.does for _enemy, thought in rich.thoughts] == ["wave"]


def test_nobody_hunts_whom_her_men_cannot_get_at():
    men = ring(8, OUT)
    for more in (dict(unreachable=dict.fromkeys(STRAYS)), dict(lord=(233, 222))):
        strikes = squad_at_work(men)
        strikes.decide(picture(men, foes=STRAYS, houses=(), **more))
        assert strikes.hunts == [] and strikes.squads[0].prey == set()
    # nor whom one of them has stood before in vain
    strikes = squad_at_work(men)
    strikes.avoided = {("foe", nr): LATE + 500 for nr in STRAYS}
    strikes.decide(picture(men, foes=STRAYS, houses=()))
    assert strikes.hunts == []


# --- how soon his lord has fallen ---

RAISES = {"gold": 0, "income": 0.6, "fire": 0, "arrivals": 50}  # a man in 100 ticks


def knows(strikes, *tried, enemy=HIS):
    """What she has reckoned last of storms at him with men from her keep: (how many, the ticks until it is over, in how many cases of
    one he falls, how many of them that costs)."""
    strikes.aims.tried[enemy] = list(tried)
    return strikes


def test_who_begins_anew_goes_with_as_many_as_he_falls_to_soonest():
    strikes = knows(strike.Strikes(), (10, 1000, 0.5, 4.0), (20, 1000, 1.0, 4.0))
    strikes._worn = lambda _enemy: 0.0
    s = picture(means=RAISES)
    # ten wait 1,000 ticks and need two tries of 1,000, after each of which four men are missing; twenty wait 2,000 and need one.
    # What as many would do as are there already, or few more, these do themselves
    for there, takes in ((0, 3400), (8, 2600), (10, 2400), (16, 1800), (17, math.inf)):
        assert strikes._anew(s, HIS, there) == pytest.approx(takes), there
    # who stands at her keeps comes along, and the other place raises some, too
    s = picture(ring(5, HOME), means=RAISES, tick=LATE + 1)
    assert strikes._anew(s, HIS) == pytest.approx(1500 + 1400)
    s = picture(means=RAISES, homes={3: strike.joint.Home(5, ELSEWHERE, RAISES)}, tick=LATE + 2)
    assert strikes._anew(s, HIS) == pytest.approx(750 + 1200)


def test_the_more_men_are_there_the_sooner_she_begins_anew_however_little_comes_in():
    """In team probe 62 a single man went at Saladin with 12 cases of 100: with little gold to come 32 men were worth nothing to her,
    because she looked no farther ahead than 9,600 ticks."""
    strikes = knows(strike.Strikes(), (60, 4000, 0.7, 30.0))
    strikes._worn = lambda _enemy: 0.0
    s = picture(means=RAISES | {"income": 0.0})
    left = [strikes._anew(s, HIS, there) for there in (0, 20, 40)]
    assert left[0] - left[1] == pytest.approx(left[1] - left[2])
    assert left[0] - left[1] == pytest.approx(20 * strike.COSTS / strike.aims.POOR)


def test_where_as_many_fall_as_she_raises_nobody_waits_for_a_stronger_storm():
    """In team probe 65, 54 of hers stood before Saladin's castle for 7,000 ticks: 34 men came to them and 21 fell, and at every look a
    stronger storm was as far away as at the one before."""
    strikes, s = knows(strike.Strikes(), (60, 1000, 1.0, 0.0)), picture(means=RAISES)
    # one man comes in 100 ticks, and one of 40 falls in 200 or in 100
    for tick, worn, waits in (
        (LATE, 0.0, 2000),
        (LATE + 1, strike.FULL / 40 / 200, 4000),
        (LATE + 2, strike.FULL / 40 / 100, math.inf),
    ):
        strikes._worn = lambda _enemy, worn=worn: worn
        assert strikes._anew(dict(s, tick=tick), HIS, 40.0) == pytest.approx(waits + 1000), waits
        # who begins anew without anybody there loses nobody by waiting
        assert strikes._anew(dict(s, tick=tick), HIS) == pytest.approx(6000 + 1000)


def test_she_learns_at_this_castle_what_it_costs_to_wait_there():
    men = ring(20, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=()))
    assert strikes._worn(HIS) == pytest.approx(strike.WEARS), "as in earlier matches"
    # in 100 ticks one of them has fallen, and the others have lost 300 health each
    del men[101]
    has = dict.fromkeys(men, strike.FULL - 300)
    strikes.decide(picture(men, houses=(), health=has, tick=LATE + 100))
    lost, stood = 19 * 300 + strike.FULL, 20 * 100
    known = strike.WEARS * strike.MAN_TICKS
    assert strikes._worn(HIS) == pytest.approx((known + lost) / (strike.MAN_TICKS + stood))
    # whoever goes at something then does not wait, whatever he loses, and neither do those in a storm
    strikes.goal[102] = "house", 45
    strikes._who_waits(picture(men, health=has, tick=LATE + 100))
    assert set(strikes.waited[1][HIS]) == set(men) - {102}
    strikes.squads[0].storm = object()
    strikes._who_waits(picture(men, health=has, tick=LATE + 100))
    assert strikes.waited[1] == {HIS: {}} and strikes.worn
    # and when nobody is at his castle any more it is forgotten
    strikes.squads = []
    strikes._who_waits(picture(men, tick=LATE + 200))
    assert strikes.worn == {} and strikes._worn(HIS) == pytest.approx(strike.WEARS)


def test_both_places_find_the_same_when_they_think_of_beginning_anew():
    """In a match played anew (28.12.2026) one place began a storm that counted on the men of both, and the other one stayed away: it had
    never reckoned anything for this lord by itself."""
    one, other = knows(strike.Strikes(), (20, 1000, 1.0, 4.0)), knows(strike.Strikes())
    s = picture(means=RAISES)
    assert other._anew(s, HIS) == strike.aims.PAYS_BACK
    told = strike.heard({3: one.front(s), ME: other.front(s)}, ME)
    later = dict(s, tick=LATE + 1, tried=told["tried"])
    assert other._anew(later, HIS) == one._anew(later, HIS) < strike.aims.PAYS_BACK


def test_when_the_others_have_gone_in_only_her_own_men_can_be_kept_for_another_storm():
    men = ring(8, OUT)
    more = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, beside=at_call(12))
    for stormed, kept in (({}, 20.0), ({HIS: storming(12)}, 8.0)):
        strikes, asked = squad_at_work(men), []
        strikes._over = lambda *_told, **_more: 1000.0
        strikes._anew = lambda _s, _enemy, there=0.0, asked=asked: asked.append(there) or 5000.0
        strikes.decide(picture(men, stormed=stormed, **more))
        assert strikes.squads[0].storm and asked[0] == kept


def test_what_a_storm_comes_to_when_he_does_not_fall():
    strikes = knows(strike.Strikes(), (20, 1000, 1.0, 0.0))
    strikes._worn = lambda _enemy: 0.0
    s, troop = picture(means=RAISES, enemies=[HIS, OTHER]), [(0, strike.FULL)] * 10
    anew = strikes._anew(s, HIS)
    assert anew == pytest.approx(2000 + 1000)
    for chance, lost, takes in (
        (1.0, 4.0, 300 + 500 + 400),  # the way, the fight, and until the four are there again
        (0.0, 10.0, 300 + 500 + anew),
        # half of the time all ten fall and she begins anew, half of the time he falls and four of them
        (0.5, 7.0, 300 + 500 + 200 + anew / 2),
    ):
        told = (0.0, chance, lost, 500.0)
        assert strikes._over(s, HIS, told, troop, 300.0) == pytest.approx(takes), chance
        # with ten more soon at hand, for whom she waits 1,000 ticks, only what is sure is worth it
        assert strikes._pays(s, HIS, told, troop, 300.0) == (takes < 1000 + 1000), chance
        # whoever falls with the last lord is not raised anew
        alone = {1.0: 300 + 500, 0.0: takes, 0.5: takes - 200}[chance]
        last = dict(s, enemies=[HIS])
        assert strikes._over(last, HIS, told, troop, 300.0) == alone
        # but where she weighs now against later he counts: the owner wants as few losses as possible
        assert strikes._over(last, HIS, told, troop, 300.0, dear=True) == pytest.approx(takes)


def test_at_the_last_lord_they_go_in_though_most_of_them_fall():
    """With him the match is won. In nine team probes 27 to 62 of her men lived when the first lord fell, and the second one fell 4,361 to
    10,886 ticks later."""
    strikes, troop = knows(strike.Strikes(), (20, 1000, 1.0, 0.0)), [(0, strike.FULL)] * 10
    strikes._worn = lambda _enemy: 0.0
    told = (0.0, 0.9, 9.5, 500.0)
    two = picture(means=RAISES, enemies=[HIS, OTHER])
    assert strikes._over(two, HIS, told, troop, 400.0) == pytest.approx(400 + 500 + 850 + 300)
    assert not strikes._pays(two, HIS, told, troop, 400.0), "with ten more he falls sooner"
    assert strikes._pays(picture(means=RAISES), HIS, told, troop, 400.0)


def later(strikes, men, found, **more):
    """With how many men the best storm after this wave or hunt is reckoned, and the gold for a tick it comes to: he falls to them, and
    nobody of them. Two more men are on the way."""
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, stake=3000, **more)
    s["comes"] = {HIS: [(0, 2)]}
    scene, asked = s["scene"](), []
    units = sorted(ring(len(men), OUT))
    press = strikes._storm(s, strikes.squads[0], scene, OUT, (KEEP, 60), HIS_LORD, LORD_AT, units)
    strikes.aims.expect = lambda _c, troop, _worth, _runs=False: (
        asked.append(len(troop)) or (0.0, 1.0, 0.0, 100.0)
    )
    rate = strikes._later(s, strikes.squads[0], found, press, sorted(men))
    return press, asked, rate


def test_whom_a_wave_costs_her_does_not_make_his_lord_worth_more():
    """The losses of a wave were taken off what it brings and added to what falls with his lord: they cost nothing (the thirteenth
    checker, 27.12.2026)."""
    men = ring(9, OUT)
    calm = strike.Wave({1: 2}, 300.0, 0.0, 200.0, {})
    # the same houses, and three men fall for them
    dear = calm._replace(gain=300.0 - 3 * assassin.COSTS, lost=3.0 * strike.FULL)
    press, asked, rate = later(squad_at_work(men), men, calm)
    assert asked == [11] and press.whole > 0
    # 200 ticks of the wave, 100 of the storm, and the way from where they gather to where it begins
    assert rate == pytest.approx(press.worth / (300 + press.whole))
    press, asked, less = later(squad_at_work(men), men, dear)
    assert asked == [8]
    assert rate - less == pytest.approx(3 * assassin.COSTS / (300 + press.whole))


def test_who_falls_while_they_wait_does_not_go_in_with_the_later_storm():
    men, calm, comes = ring(9, OUT), strike.Wave({1: 2}, 300.0, 0.0, 200.0, {}), []
    # health a tick: so little that none of them has fallen until the last of them is there
    for worn in (0.0, strike.FULL / 4000):
        strikes = squad_at_work(men)
        strikes._worn, seen = lambda _enemy, _worn=worn: _worn, []
        press, _asked, _rate = later(strikes, men, calm)
        s = dict(picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, stake=3000))
        s["comes"] = {HIS: [(0, 2)]}
        strikes.aims.expect = lambda _c, troop, _worth, _runs=False, _seen=seen: (
            _seen.append([has for _, has in troop]) or (0.0, 1.0, 0.0, 100.0)
        )
        strikes._later(s, strikes.squads[0], calm, press, sorted(men))
        comes.append(sum(seen[0][:9]))
    assert comes[0] == 9 * strike.FULL
    assert comes[1] == pytest.approx(9 * strike.FULL * (1 - 200.0 / 4000)), (
        "as long as the wave takes: on the way in they are reckoned apart"
    )


def test_those_of_her_other_places_who_are_there_go_in_with_the_later_storm_too():
    men, calm = ring(9, OUT), strike.Wave({1: 2}, 300.0, 1.0, 200.0, {})
    press, asked, _rate = later(squad_at_work(men), men, calm, beside=at_call(12))
    assert (press.hers, len(press.men)) == (9, 21)
    # one of hers falls in the wave, and two more come
    assert asked == [8 + 12 + 2]


def test_whom_she_raises_at_home_for_his_lord_counts_for_the_later_storm():
    """Four more she still has to raise and to send: the storm with them begins when they are there. Those for another lord never come."""
    men, calm = ring(9, OUT), strike.Wave({1: 2}, 300.0, 0.0, 200.0, {})
    s = picture(men)
    walk = apart(s["home"], s["keeps"][HIS]) * strike.WALK
    for enemy, numbers in ((HIS, [11, 15]), (OTHER, [11])):
        strikes, begins = squad_at_work(men), []
        more = strike.aims.Aim(enemy, "lord", 4, 900.0, 2000.0, waits=700.0)
        strikes.planned = (LATE, 0, strike.aims.Plan(None, more, 4, 0.0))
        reckon = strikes.aims.castle

        def castle(s, his, entry, tick, _reckon=reckon, _begins=begins, **how):
            _begins.append((entry, tick - s["tick"]))
            return _reckon(s, his, entry, tick, **how)

        strikes.aims.castle = castle
        press, asked, _rate = later(strikes, men, calm)
        assert asked == numbers
        # on this way in: what she reckons for her keep in between leads over another one
        begun = [ticks for entry, ticks in begins if entry is press.entry]
        waits = [ticks + press.whole for ticks in (200.0, 700.0 + walk)]
        assert begun[-len(numbers) :] == waits[: len(numbers)]


def test_waiting_for_nobody_is_never_better_than_going_at_him_now():
    """Match 20270101T013439Z: the later storm was reckoned without the way from where they gather, the one now with it. So with 117
    men and a chance of 1.0 waiting was worth twice as much as going."""
    men = ring(16, OUT)
    strikes, nothing = squad_at_work(men), strike.Wave({}, 0.0, 0.0, 0.0, {})
    press, _asked, _rate = later(strikes, men, nothing)
    s = dict(picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}))
    s["comes"] = {HIS: [(0, 0)]}
    strikes.aims.expect = lambda *_a, **_k: (0.0, 1.0, 0.0, 100.0)
    now = press.worth / strikes._over(s, HIS, (0.0, 1.0, 0.0, 100.0), press.all[0], press.whole)
    assert strikes._later(s, strikes.squads[0], nothing, press, sorted(men)) == pytest.approx(now)


def test_with_some_of_his_soldiers_gone_a_storm_may_do_without_anybody_more():
    men, calm = ring(9, OUT), strike.Wave({1: 2}, 300.0, 0.0, 200.0, {})
    for but, numbers in (((), [11]), (frozenset(STRAYS), [9, 11])):
        strikes = squad_at_work(men)
        reckon = strikes._later
        strikes._later = lambda *told, _reckon=reckon, _but=but: _reckon(*told, _but)
        _press, asked, _rate = later(strikes, men, calm)
        assert asked == numbers, but


def test_a_storm_without_those_they_hunt_first_counts_for_the_hunt():
    """What a hunt brings by itself, or with the storm after it: the better of the two."""
    men, foes = ring(9, OUT), {**BESIDE_HIM, **STRAYS}
    s = picture(men, foes=foes, enemy_lords={HIS: HIS_LORD}, houses=())
    strikes, asked = squad_at_work(men), []
    later = strikes._later

    def told(_s, _squad, one, press, those, but=()):
        asked.append((one.lost, but))
        return later(_s, _squad, one, press, those, but)

    strikes._later = told
    strikes.decide(s)
    assert (0.0, ()) in asked and {but for _, but in asked} >= {frozenset(STRAYS)}


# --- when nothing is left ---


THEIRS = [house(21, GRANARY, (170, 250), owner=OTHER), house(22, MARKET, (180, 258), owner=OTHER)]


def test_when_his_castle_is_down_all_of_them_go_on_to_the_next_enemy():
    men = ring(4, OUT) | ring(4, (OUT[0] + 4, OUT[1]), first=110)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=THEIRS, enemies=[HIS, OTHER]))
    (squad,) = strikes.squads
    assert squad.enemy == OTHER and squad.units == sorted(men) and not squad.inside
    assert strikes.sent == [squad] and strikes.tally["sent"] == 0, "nobody new set off"
    # and they hear where to: they had stood where they were (the twelfth checker's S1, 26.12.2026)
    s = picture(men, houses=THEIRS, enemies=[HIS, OTHER], tick=LATE + 60)
    orders = strikes.decide(s)
    (station,) = {tile for _, _, tile, _, enemy in orders if enemy == OTHER}
    assert why(orders) == {"strike_gathers": 8} and station in squad.route
    assert apart(station, s["keeps"][OTHER]) < apart(OUT, s["keeps"][OTHER])


def test_they_go_on_when_that_brings_more_than_what_is_left_here():
    men, hut = ring(8, OUT), house(9, HUT, (238, 186))
    rich = [house(21 + n, GRANARY, (170 + 8 * n, 250), owner=OTHER) for n in range(3)]
    for left, stay in (([hut], False), (CASTLE, True)):
        strikes = squad_at_work(men)
        strikes.decide(picture(men, houses=[*left, *rich], enemies=[HIS, OTHER]))
        assert strikes.squads[0].enemy == (HIS if stay else OTHER)


def test_from_a_castle_that_was_not_worth_it_nobody_comes_back_at_once():
    men, hut = ring(8, ASIDE), house(9, HUT, (247, 212))
    archers = all_around(30)
    s = picture(men, foes=archers, houses=[hut], unreachable=dict.fromkeys(archers))
    strikes = squad_at_work(men)
    strikes.decide(s)
    # from afar the hut looks worth it, but they have just seen that it is not
    for later, thought_worth_it in (
        (0, False),
        (strike.AVOIDED - 1, False),
        (strike.AVOIDED, True),
    ):
        now = dict(picture(men, houses=[hut]), tick=LATE + later)
        assert bool(strikes.aims.raids(now, HIS, HOME, [8], 8)) is thought_worth_it


RICH = [house(21 + n, GRANARY, (170 + 8 * n, 250), owner=OTHER) for n in range(3)]
WITHIN = (240, 160)  # behind the wall of CUT_OFF, out of sight of his lord


@pytest.mark.parametrize("behind_it", [[], [house(9, HUT, (244, 164))]])
def test_only_who_can_walk_away_goes_on_to_the_next_enemy(behind_it):
    # a storm over his wall was broken off: some of them are over it already, and no order to walk leads them back
    outside, within = ring(6, OUT), ring(9, WITHIN, first=201)
    men = outside | within
    strikes = squad_at_work(men)
    for nr in men:  # they have waited there since
        strikes._send(nr, ("out", men[nr]), [men[nr]])
    s = picture(men, houses=[*behind_it, *RICH], enemies=[HIS, OTHER])
    s["scene"] = CUT_OFF.looks(s)
    offers, asked = strikes.aims.offers, set()
    strikes.aims.offers = lambda *told: asked.add(told[3]) or offers(*told)
    wave, waves = strikes._wave, []
    strikes._wave = lambda *told: waves.append(wave(*told)) or waves[-1]
    orders = strikes.decide(s)
    assert asked == {len(outside)}
    assert {squad.enemy: (squad.units, squad.inside) for squad in strikes.squads} == {
        HIS: (sorted(within), True),
        OTHER: (sorted(outside), False),
    }
    assert [squad.enemy for squad in strikes.sent] == [OTHER]
    # both hear at once what to do: those outside set off, the others stay where they are
    where = {enemy: (units, verb, tile) for units, verb, tile, _why, enemy in orders}
    assert where[OTHER][:2] == (sorted(outside), "move") and where[OTHER][2][0] < WALL_AT
    assert where[HIS] == (sorted(within), "move", WITHIN)
    assert sorted(nr for units, *_ in orders for nr in units) == sorted(men)
    assert strikes.goal == {nr: ("out", WITHIN) for nr in within}
    # and these think at the next look of what to do now that they are alone
    assert next(squad for squad in strikes.squads if squad.enemy == HIS).next == LATE
    # whoever has left comes back only for more than that, however much better it looks from afar
    [here] = waves
    brings = here.gain / here.ticks if behind_it else 0.0
    assert strikes.found == {HIS: (LATE, len(outside), brings)} and bool(brings) == bool(behind_it)
    assert strikes._elsewhere(s, sorted(outside), OTHER)[0] <= brings


@pytest.mark.parametrize("gather", [OUT, (172, 200)])
def test_whoever_can_walk_back_to_where_they_gathered_can_leave(gather):
    # however far from his castle that was
    men = ring(3, OUT) | ring(2, WITHIN, first=201) | {301: (172, 150)}
    s, squad = picture(men), types.SimpleNamespace(gather=gather, enemy=HIS)
    s["scene"] = CUT_OFF.looks(s)
    can = strike.Strikes._can_leave(s, s["scene"](), squad, sorted(men))
    assert can == [101, 102, 103, 301]


def test_who_is_shut_in_goes_nowhere_and_tells_nothing_about_his_castle():
    men = ring(9, WITHIN)
    strikes = squad_at_work(men)
    s = picture(men, houses=RICH, enemies=[HIS, OTHER])
    s["scene"] = CUT_OFF.looks(s)
    strikes.decide(s)
    assert [(squad.enemy, squad.units) for squad in strikes.squads] == [(HIS, sorted(men))]
    assert strikes.sent == [] and strikes.aims.bare == {} == strikes.found


@pytest.mark.parametrize(("health", "count"), [(strike.FULL, 8), (strike.FULL / 2, 4)])
def test_whoever_goes_on_leaves_word_of_what_it_was_worth_there(health, count):
    men, hut = ring(8, ASIDE), house(9, HUT, (247, 212))
    archers, wounds = all_around(30), {"health": dict.fromkeys(men, health)}
    s = picture(men, foes=archers, houses=[hut, *RICH], enemies=[HIS, OTHER], **wounds)
    s["unreachable"] = dict.fromkeys(archers)
    strikes = squad_at_work(men)
    strikes.decide(s)
    assert [squad.enemy for squad in strikes.squads] == [OTHER]
    assert strikes.found == {HIS: (LATE, count, 0.0)}
    # those at home may still find his houses worth it: it was these eight who had something better to do
    assert strikes.aims.bare == {}


def test_from_afar_a_castle_is_worth_no_more_than_those_found_there_who_have_just_been_at_it():
    strikes, s = strike.Strikes(), picture(ring(12, OUT), enemies=[HIS, OTHER])
    offers = {}
    strikes.aims.offers = lambda _s, place, *_some: offers[place]

    def rate(what, men, ago=100, found=0.02):
        offers[OTHER] = [aims.Aim(OTHER, what, men, 500.0, 1000.0)]
        strikes.found = {OTHER: (LATE - ago, 8, found)}
        gold, aim = strikes._elsewhere(s, list(range(101, 101 + men)), HIS)
        assert aim == offers[OTHER][0]
        return gold

    # eight of them found 0.02 a tick: as much for a man
    assert [rate("houses", men) for men in (4, 8, 12)] == pytest.approx([0.01, 0.02, 0.03])
    assert rate("houses", 8, found=0.9) == 0.5
    # more of them may bring down the lord, and after a while things have changed
    assert [rate("lord", men) for men in (4, 8, 12)] == pytest.approx([0.01, 0.02, 0.5])
    assert [rate("houses", 8, ago) for ago in (strike.AVOIDED - 1, strike.AVOIDED)] == [0.02, 0.5]
    # where nobody has been that counts which looks best
    offers[6] = [aims.Aim(6, "houses", 8, 100.0, 1000.0)]
    s["keeps"][6], s["enemies"] = (160, 145), [HIS, 6, OTHER]
    offers[OTHER], strikes.found = [aims.Aim(OTHER, "houses", 8, 500.0, 1000.0)], {}
    assert strikes._elsewhere(s, list(range(101, 109)), HIS)[1].enemy == OTHER
    strikes.found = {OTHER: (LATE, 8, 0.02)}
    assert strikes._elsewhere(s, list(range(101, 109)), HIS) == (0.1, offers[6][0])


@pytest.mark.parametrize("been_there", [False, True])
def test_they_do_not_run_to_and_fro_between_two_castles(been_there):
    men, hut = ring(8, OUT), house(9, HUT, (238, 186))
    strikes = squad_at_work(men)
    if been_there:  # and have found nothing worth it
        strikes.found[OTHER] = LATE - 1300, 8, 0.0
    strikes.decide(picture(men, houses=[hut, *RICH], enemies=[HIS, OTHER]))
    assert [squad.enemy for squad in strikes.squads] == [HIS if been_there else OTHER]
    assert at_houses(strikes) == ({9: 1} if been_there else {})


def test_while_some_are_at_work_nobody_goes_on_to_the_next_castle():
    men, hut = ring(8, OUT), house(9, HUT, (238, 186))
    strikes = squad_at_work(men)
    strikes._send(101, ("house", 9), [OUT], [OUT], [OUT])
    strikes.house[9] = hut
    strikes.decide(picture(men, houses=[hut, *RICH], enemies=[HIS, OTHER]))
    assert [(squad.enemy, squad.units) for squad in strikes.squads] == [(HIS, sorted(men))]


def test_nobody_goes_on_to_an_enemy_who_has_nothing_to_offer():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, houses=(), enemies=[HIS, OTHER]))
    assert set(why(orders)) == {"strike_holds"} and len(strikes.squads) == 1


def test_of_two_others_who_have_the_same_they_go_on_to_the_nearer_one():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    s = picture(men, houses=THEIRS, enemies=[HIS, 6, OTHER])
    s["keeps"][6] = (160, 145)
    s["houses"][40] = house(40, GRANARY, (165, 150), owner=6)
    s["houses"][41] = house(41, MARKET, (175, 158), owner=6)
    strikes.decide(s)
    assert [squad.enemy for squad in strikes.squads] == [6], "55 tiles; the other one 62"


def test_with_nothing_to_do_their_order_stays_the_same():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    ((units, verb, tile, reason, _enemy),) = strikes.decide(picture(men, houses=()))
    assert (len(units), verb, tile, reason) == (8, "move", OUT, "strike_holds")
    # they shift by a tile
    moved = ring(8, (OUT[0] + 1, OUT[1] + 1))
    s = picture(moved, houses=(), idle=sorted(moved), tick=LATE + 130)
    assert strikes.decide(s)[0][2] == OUT


# --- losses, a load, and what others see of it ---


def test_the_fallen_are_counted_and_a_squad_without_men_is_gone():
    men = ring(6, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    strikes.decide(picture(ring(3, OUT), tick=LATE + 30))
    assert strikes.tally["lost"] == 3 and strikes.struck() == {HIS: 3}
    assert strikes.decide(picture({}, tick=LATE + 60)) == []
    assert strikes.tally["lost"] == 6 and strikes.struck() == {} and strikes.claims() == {}
    assert not (strikes.goal or strikes.path or strikes.tiles or strikes.back or strikes.entry)


def test_assassins_she_finds_in_the_field_are_on_a_strike():
    men = ring(6, (225, 212)) | ring(2, HOME, first=200)
    strikes, _ = planned(aims.Plan())
    strikes.decide(picture(men))
    assert strikes.out == set(range(101, 107)) and strikes.squads[0].inside
    assert strikes.tally["sent"] == 0
    # later on nobody is taken for one who set off: he is on his way to an ally, say
    strikes, _ = planned(aims.Plan())
    strikes.decide(picture(ring(3, HOME)))
    strikes.decide(picture(ring(3, (225, 212)), tick=LATE + 30))
    assert strikes.out == set()


def test_after_a_restart_each_of_them_is_on_a_strike_against_the_nearest_enemy():
    men = ring(3, (207, 200)) | ring(3, (160, 240), first=111) | ring(2, HOME, first=200)
    strikes, _ = planned(aims.Plan())
    s = dict(houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER, 9])
    strikes.decide(picture(men, **s))
    assert {squad.enemy: squad.units for squad in strikes.squads} == {
        HIS: [101, 102, 103],
        OTHER: [111, 112, 113],
    }
    inside = {squad.enemy: squad.inside for squad in strikes.squads}
    assert inside == {HIS: False, OTHER: True}, "43 tiles from his keep, and 22"
    # who is so near to his keep does not gather first, though the last tile out of sight is farther on
    for gap, near in ((strike.CASTLE, True), (strike.CASTLE + 1, False)):
        men, strikes = ring(6, (KEEP[0] - gap, 206)), strike.Strikes()
        strikes.decide(picture(men))
        assert strikes.squads[0].inside is near, gap
        assert apart((KEEP[0] - gap, 206), strikes.squads[0].gather) > strike.THERE or near


def test_without_the_list_of_buildings_or_the_map_nobody_gets_a_new_order():
    men = ring(6, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    before = dict(strikes.goal)
    assert strikes.decide(dict(picture(men, tick=LATE + 30), houses=None)) == []
    assert strikes.decide(dict(picture(men, tick=LATE + 60), scene=None)) == []
    assert strikes.goal == before and strikes.out == set(men)


# --- an enemy who is beaten while they are out against him ---

BEATEN = {"keeps": {ME: HOME, OTHER: FAR}, "enemies": [OTHER], "lord_tiles": {}}


@pytest.mark.parametrize("inside", [True, False])
def test_when_their_enemy_is_beaten_they_go_on_to_the_next_one(inside):
    men = ring(8, OUT)
    strikes = squad_at_work(men) if inside else on_the_way(men)
    strikes.decide(picture(men))
    after = strikes.decide(picture(men, houses=THEIRS, tick=LATE + 40, **BEATEN))
    assert {enemy for *_rest, enemy in after} == {OTHER}
    assert [(squad.enemy, squad.units) for squad in strikes.squads] == [(OTHER, sorted(men))]
    assert strikes.sent == strikes.squads and strikes.tally["lost"] == 0
    assert not any(goal[0] == "house" and goal[1] < 20 for goal in strikes.goal.values())


@pytest.mark.parametrize("still", [{"keeps": {ME: HOME, HIS: KEEP}}, {"enemies": [HIS]}, {}])
def test_with_nobody_left_to_go_at_they_are_her_fighters_at_home_again(still):
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    gone = {"keeps": {ME: HOME}, "enemies": [], "lord_tiles": {}, **still}
    seen = picture(men, tick=LATE + 40, **gone)  # his houses still stand there
    assert strikes.decide(seen) == [] and strikes.squads == []
    assert strikes.out == set() and sorted(strikes.waits(seen)) == sorted(men)
    assert strikes.goal == {}


@pytest.mark.parametrize("struck", [{}, {HIS: 4}])
def test_who_is_asked_first_whom_she_raises_does_not_forget_those_to_whom_a_lord_has_just_fallen(
    struck,
):
    """Men of her other places may still be out against him: then nothing else has changed since she was asked."""
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, struck=struck))
    after = picture(men, houses=THEIRS, tick=LATE + 40, struck=struck, **BEATEN)
    # it reckons for this picture when nobody has told her yet who stands there (army.py)
    strikes.offer(after)
    assert {enemy for *_rest, enemy in strikes.decide(after)} == {OTHER}


def wait_for(monkeypatch, every, enemy=OTHER, men=0):
    """All her places go at this lord together as soon as so many of them are there. Returns the pictures of these reckonings."""
    aim, seen = goes_for("lord", men, enemy=enemy)._replace(every=every), []
    monkeypatch.setattr(
        strike.joint, "plan", lambda _a, _r, s, *_rest: seen.append(s) or aims.Plan(None, aim, men)
    )
    return seen


def fallen(men, **more):
    """Her strikes at the look at which his lord is gone, with these men at his castle: (strikes, that picture)."""
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    return strikes, picture(men, houses=THEIRS, tick=LATE + 40, **(BEATEN | more))


def test_where_a_lord_has_fallen_they_wait_until_all_of_her_places_can_go_at_the_next_one(
    monkeypatch,
):
    seen = wait_for(monkeypatch, every=20)
    men = ring(8, OUT)
    homes = {3: strike.joint.Home(11, ELSEWHERE, None, (OTHER,))}
    his = BEATEN | {"lord_tiles": {OTHER: (FAR[0] + 2, FAR[1] + 2)}}
    strikes, s = fallen(men, homes=homes, **his)
    strikes.aims.way(s, OTHER, HOME)  # she knows how her men get there
    ((units, verb, tile, reason, enemy),) = strikes.decide(s)
    assert (units, verb, reason, enemy) == (sorted(men), "move", "strike_holds", HIS)
    assert s["scene"]().hidden(tile) and apart(tile, OUT) <= 1
    assert strikes.squads == [] and strikes.out == set(men), "nobody else has them"
    # she counts them, and tells the others of them
    (camp,) = seen[-1]["camps"][ME]
    assert (camp.men, camp.at, camp.reaches) == (8, OUT, (OTHER,)) and seen[-1]["soon"] == 40
    assert strikes.front(s).camps == (camp,)
    # one more at her other place, and all of them are there
    homes = {3: homes[3]._replace(men=12)}
    s = picture(men, houses=THEIRS, tick=LATE + 80, homes=homes, **his)
    orders = strikes.decide(s)
    (squad,) = strikes.squads
    assert (squad.units, squad.enemy, squad.aim.men) == (sorted(men), OTHER, 8)
    assert {enemy for *_rest, enemy in orders} == {OTHER} and strikes.front(s).camps == ()


@pytest.mark.parametrize(("takes", "sets_off"), [(4, True), (30, False)])
def test_what_those_at_her_keep_do_alone_is_nothing_to_those_in_the_field(
    monkeypatch, takes, sets_off
):
    """These go on to what brings most for them."""
    lord = goes_for("lord", 4, enemy=OTHER)
    monkeypatch.setattr(strike.joint, "plan", lambda *_told: aims.Plan(None, lord, takes))
    there, at_home = ring(8, OUT), ring(4, HOME, first=201)
    strikes = squad_at_work(there)
    strikes.decide(picture(there))
    strikes.aims.offers = lambda *_told: [goes_for("houses", 8, enemy=OTHER)]
    strikes.decide(picture(there | at_home, houses=THEIRS, tick=LATE + 40, **BEATEN))
    sent = {squad.aim.what: squad.units for squad in strikes.squads}
    assert sent == {"houses": sorted(there)} | ({"lord": sorted(at_home)} if sets_off else {})


def test_who_waits_where_somebody_sees_him_goes_out_of_sight(monkeypatch):
    wait_for(monkeypatch, every=20)
    men = ring(8, OUT)
    archers = {700 + n: (ARCHER, (OUT[0] + 9, OUT[1] + n)) for n in range(3)}
    strikes, s = fallen(men, foes=archers)
    ((units, verb, tile, *_),) = strikes.decide(s)
    assert not s["scene"]().hidden(OUT) and s["scene"]().hidden(tile)
    assert (units, verb) == (sorted(men), "move")


def test_who_waits_in_the_field_comes_home_when_somebody_is_at_her_keep(monkeypatch):
    wait_for(monkeypatch, every=20)
    men = ring(8, OUT)
    strikes, s = fallen(men)
    strikes.decide(s)
    s = picture(men, houses=THEIRS, tick=LATE + 80, threats={ME: [500]}, **BEATEN)
    assert strikes.decide(s) == [] and strikes.out == set()


def test_whoever_falls_while_they_wait_in_the_field_is_counted(monkeypatch):
    wait_for(monkeypatch, every=20)
    men = ring(3, OUT)
    strikes, s = fallen(men)
    strikes.decide(s)
    for left in (2, 0):
        men = ring(left, OUT)
        s = picture(men, houses=THEIRS, tick=s["tick"] + 40, **BEATEN)
        strikes.decide(s)
        assert strikes.out == set(men) and strikes.tally["lost"] == 3 - left
    assert strikes.front(s).camps == ()


def test_men_of_another_place_beside_a_fallen_lord_wait_there_too(monkeypatch):
    """That place has not looked since he fell: they are neither at its keep nor on the way."""
    seen = wait_for(monkeypatch, every=20)
    there = at_call(4)[HIS] + [(OUT, aims.FULL / 2)]
    beside = {HIS: there, 6: at_call(3, FAR)[HIS]}
    strike.Strikes().decide(picture(ring(4, HOME), houses=THEIRS, beside=beside, **BEATEN))
    camps = [(one.men, one.at, one.reaches) for one in seen[-1]["camps"][0]]
    assert camps == [(4.5, OUT, ()), (3, FAR, ())]
    assert seen[-1]["camps"][ME] == []
    standing = picture(ring(4, HOME), beside=at_call(5))
    strike.Strikes().decide(standing)
    assert seen[-1]["camps"] == {ME: []}, "he stands: they are at work there"


def test_who_waits_in_the_field_for_her_other_places_goes_along_too(monkeypatch):
    seen = wait_for(monkeypatch, every=20)
    theirs = [strike.joint.Home(6, FAR, None, (OTHER,), 0.3, {OTHER: 0.3})]
    strikes, s = fallen(ring(8, OUT), camps={3: theirs})
    strikes.decide(s)
    assert seen[-1]["camps"][3] == theirs and [camp.men for camp in seen[-1]["camps"][ME]] == [8]


@pytest.mark.parametrize(
    ("what", "found", "brings", "lords"),
    [
        ("lord", {}, 0.5, {OTHER: 0.5}),
        ("lord", {OTHER: (LATE, 8, 0.2)}, 0.2, {OTHER: 0.2}),  # that is what they found there
        ("houses", {}, 0.5, {}),
    ],
)
def test_what_they_would_do_from_the_field_by_themselves_counts_in_what_all_places_do(
    monkeypatch, what, found, brings, lords
):
    seen = wait_for(monkeypatch, every=20)
    strikes, s = fallen(ring(8, OUT))
    strikes.found = found
    strikes.aims.offers = lambda *_told: [goes_for(what, 8, enemy=OTHER)]  # 500 gold in 1,000 ticks
    strikes.decide(s)
    (camp,) = seen[-1]["camps"][ME]
    assert (camp.rate, camp.lords) == (brings, lords)


def test_wounded_men_count_at_the_next_castle_for_what_they_have_left():
    men, asked = ring(8, OUT), []
    strikes = squad_at_work(men)
    strikes.aims.offers = lambda _s, enemy, _here, have, _others: asked.append((enemy, have)) or []
    hurt = dict.fromkeys(men, aims.FULL / 4)
    strikes._elsewhere(picture(men, health=hurt, enemies=[HIS, OTHER]), sorted(men), HIS)
    assert asked == [(OTHER, 2)]


def test_an_enemy_whose_lord_is_not_seen_is_not_beaten():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, lord=None))
    assert [squad.enemy for squad in strikes.squads] == [HIS]


# --- a castle only water shuts: slaves open it for them (sappers.py) ---

WATER = {(x, y) for x in (230, 231) for y in range(140, 270)}  # between her keep and his castle
ISLAND = Ground((150, 140), (279, 269), moats=WATER)
SPADES = list(range(301, 314))  # so many slaves does it take there (aims.py)
SLAVE = 71


def by_water(men=(), slaves=HOME, scene=None, ground=ISLAND, **more):
    """The picture with her slaves on this tile, or {slave: tile}. They are at home as long as nobody says otherwise."""
    at = men if isinstance(men, dict) else dict.fromkeys(men, HOME)
    slaves = slaves if isinstance(slaves, dict) else dict.fromkeys(SPADES, slaves)
    usual = {"enemy_lords": {HIS: HIS_LORD}, "houses": (), "stake": 9000, "fills": True}
    s = picture(at, **{**usual, "spades": sorted(slaves), **more})
    s["positions"] |= slaves
    s["army"] = dict(s["army"], raiders=sorted(slaves))
    s["scene"] = scene or ground.looks(s)
    return s


MEN = range(101, 117)


def test_who_has_to_wait_for_slaves_asks_for_them_and_keeps_those_who_are_there():
    later = goes_for("lord", 16, slaves=13)
    strikes, _ = planned(aims.Plan(None, later, 0, 0.5, 13))
    s = by_water(MEN, dict.fromkeys(SPADES[:5], HOME))
    assert strikes.offer(s) is None and strikes.wants_slaves(s) == (HIS, 13, 5)
    assert strikes.decide(s) == [] and strikes.out == set() and strikes.waits_against() == HIS
    assert strikes.spades == SPADES[:5] and strikes.slaves == set(SPADES[:5])
    # they go as soon as the last of them is there
    strikes.aims.way = lambda *_a: aims.Aims().way(by_water(MEN), HIS, HOME)
    strikes.decide(by_water(MEN, tick=LATE + 30))
    assert strikes.out == set(MEN) and strikes.sappers[HIS].units == SPADES and not strikes.spades


def test_slaves_do_not_wait_for_men_who_are_still_missing():
    """Until these are there they may go at his houses: a raid is shorter than the raising of ten assassins."""
    strikes, _ = planned(aims.Plan(None, goes_for("lord", 20, slaves=13), 20, 0.5, 13))
    s = by_water(MEN)
    assert strikes.decide(s) == [] and strikes.spades == [] and strikes.slaves == set()
    assert strikes.offer(s) == (HIS, 20, "lord") and strikes.wants_slaves(s) == (HIS, 13, 13)


def test_nobody_wants_slaves_where_none_is_missing():
    for plan in (aims.Plan(), aims.Plan(goes_for("houses", 6)), aims.Plan(None, WAITS, 10, 0.5)):
        strikes, _ = planned(plan)
        assert strikes.wants_slaves(by_water(MEN)) is None
    assert strike.Strikes().wants_slaves(dict(by_water(MEN), houses=None)) is None


WAITS = goes_for("lord", 10, waits=600)


def opened(men=MEN, **more):
    """Her strikes at the picture at which slaves and assassins set off together for a castle in the water, and that picture."""
    strikes = strike.Strikes()
    s = by_water(men, **more)
    return strikes, s, strikes.decide(s)


def test_they_set_off_together_each_on_a_way_of_their_own():
    strikes, s, orders = opened()
    (squad,), crew = strikes.squads, strikes.sappers[HIS]
    assert squad.units == list(MEN) and crew.units == SPADES
    assert why(orders) == {"strike_gathers": 16, "strike_sappers": 13}
    assert {enemy for *_, enemy in orders} == {HIS} and strikes.lanes == [
        (HIS, "goes", SPADES, crew)
    ]
    assert strikes.front(s).opens == (HIS,) and strikes.slaves == set(SPADES)
    # both of them stop before the water
    assert squad.gather[0] < 230 > crew.gather[0]
    # and it is said once
    strikes.decide(dict(s, tick=LATE + 32))
    assert strikes.lanes == []


def test_no_more_slaves_go_than_it_takes():
    strikes, _, orders = opened(slaves=dict.fromkeys([*SPADES, 401, 402], HOME))
    assert strikes.sappers[HIS].units == SPADES and why(orders)["strike_sappers"] == len(SPADES)


def test_who_is_under_way_already_is_not_at_home_any_more():
    strikes, s, _ = opened()
    more = {**dict.fromkeys(SPADES, (170, 200)), **dict.fromkeys([401, 402], HOME)}
    s = by_water(MEN, more)
    assert strikes._spades(s) == [401, 402] and strikes._opens(s) == {HIS}
    assert strikes._opens(dict(s, opens={OTHER})) == {HIS, OTHER}


def test_whoever_chooses_next_knows_whose_castles_are_being_opened_and_who_is_left_for_it():
    strikes, _, _ = opened()
    asked = []
    strikes.aims.choose = lambda s, *_a: asked.append((s["opens"], s["spades"])) or aims.Plan()
    slaves = dict.fromkeys(SPADES, OUT) | dict.fromkeys([401, 402], HOME)
    s = by_water(dict.fromkeys(MEN, OUT), slaves, opens={OTHER}, tick=LATE + strike.SURVEY)
    assert strikes.wants_slaves(s) is None
    assert asked == [({HIS, OTHER}, [401, 402])]


def stands(strikes, men=None, slaves=None, later=1000, scene=None, **more):
    """The orders when all of them stand where they were to gather, so many ticks later."""
    (squad,), crew = strikes.squads, strikes.sappers.get(HIS)
    men = men or dict.fromkeys(squad.units, squad.gather)
    slaves = slaves or dict.fromkeys(SPADES, crew.gather if crew else OUT)
    s = by_water(men, slaves, scene, tick=squad.sent + later, spades=[], **more)
    s["idle"] = sorted(s["positions"])
    return s, strikes.decide(s)


def test_the_slaves_go_in_when_most_of_the_men_stand_out_of_sight_before_his_castle():
    strikes, _, _ = opened()
    (squad,), crew = strikes.squads, strikes.sappers[HIS]
    # three of four are there: less than march.TOGETHER
    half = dict.fromkeys(MEN, squad.gather) | dict.fromkeys(MEN[:4], (180, 200))
    _, orders = stands(strikes, half)
    assert why(orders)["strike_sappers"] == 13 and crew.waits and strikes.lanes == []
    _, orders = stands(strikes, later=1032)
    assert squad.inside
    _, orders = stands(strikes, later=1064)
    assert why(orders)["strike_fills"] == 13 and [how for _, how, *_ in strikes.lanes] == ["begins"]
    assert strikes.ground == [crew.ground] and crew.begun == LATE + 1064


@pytest.mark.parametrize(
    "there, waited, go",
    [
        (13, 0, True),
        (12, 0, False),  # less than march.TOGETHER of 16
        (1, strike.WAIT - 1, False),
        (1, strike.WAIT, True),  # the others may have fallen on the way, or fight
        (0, strike.WAIT, False),
    ],
)
def test_the_slaves_wait_for_most_of_the_men_but_not_for_ever(there, waited, go):
    strikes, s, _ = opened()
    crew, asked = strikes.sappers[HIS], []
    strikes.squads = [
        strike.Squad(list(units), HIS, [OUT], LATE, inside=units == MEN[:there])
        for units in (MEN[:there], MEN[there:])
    ]
    strikes._hides = lambda _s, squad: squad.inside and squad.units
    crew.lead = lambda _s, ready: asked.append(bool(ready)) or []
    for tick in (LATE, LATE + waited):
        strikes._open(dict(s, tick=tick))
    assert asked[-1] is go


def test_a_squad_that_finds_no_cover_waits_no_longer_than_for_its_own_people():
    strikes, _, _ = opened()
    (squad,) = strikes.squads
    squad.inside, squad.next = True, LATE + 1000
    seen = types.SimpleNamespace(hidden=lambda _tile: False)
    s = {"positions": dict.fromkeys(MEN, OUT), "scene": lambda: seen}
    assert not strikes._hides(dict(s, tick=LATE + 1000 + strike.WAIT - 1), squad)
    assert strikes._hides(dict(s, tick=LATE + 1000 + strike.WAIT), squad)
    squad.inside = False
    assert not strikes._hides(dict(s, tick=LATE + 9000), squad)


def filling(**more):
    """Both stand where they gather, and the slaves are at it."""
    strikes, _, _ = opened(**more)
    for later in (1000, 1032):
        s, _ = stands(strikes, later=later)
    assert strikes.sappers[HIS].begun
    return strikes, s


def dug(strikes):
    """The scene when the lane is there."""
    lane, made = strikes.sappers[HIS].lane, []

    def scene():
        if not made:
            made.append(strike.sappers.through(ISLAND.looks(by_water(MEN))(), lane))
        return made[0]

    return scene


def test_while_they_fill_nobody_else_goes_anywhere_and_behind_them_all_go_in_at_once():
    strikes, s = filling()
    for later in (1064, 1400):
        _, orders = stands(strikes, later=later)
        assert why(orders)["strike_fills"] == 13 and strikes.storms == [] and strikes.squads
        assert why(orders).get("strike_leaves", 0) == why(orders).get("strike_lord", 0) == 0
    scene, crew = dug(strikes), strikes.sappers[HIS]
    _, orders = stands(strikes, later=1432, scene=scene)
    assert strikes.lanes == [(HIS, "open", SPADES, crew)] and strikes.sappers == {}
    assert strikes.freed == SPADES and strikes.slaves == set()
    assert [how for _, how, *_ in strikes.storms] == ["begins"] and len(strikes.squads) == 1
    assert strikes.aims.lanes == {HIS: [1, 1]} and strikes.aims.opens(HIS) == 1
    # the storm leads over the lane: they gather behind it now, nearer to him
    press = strikes.squads[0].storm
    ways_ = [*press.way, *(tile for nr in MEN for tile in press.tree.way(s["positions"][nr]))]
    assert set(crew.lane.tiles) & set(ways_)


def test_when_all_of_them_have_fallen_the_men_think_anew_and_she_knows_it_for_the_next_time():
    strikes, s = filling()
    gone = dict(s, tick=s["tick"] + 32)
    gone["army"] = dict(s["army"], raiders=[])
    gone["positions"] = {nr: tile for nr, tile in s["positions"].items() if nr in MEN}
    strikes.decide(gone)
    assert [(how, units) for _, how, units, _ in strikes.lanes] == [("shut", [])]
    assert strikes.aims.lanes == {HIS: [1, 0]} and strikes.aims.opens(HIS) == 0.5
    assert strikes.sappers == {} and strikes.squads[0].next > gone["tick"], "they have thought"


@pytest.mark.parametrize("done", ["open", "shut"])
def test_as_soon_as_the_slaves_are_done_the_men_think_anew_about_a_castle_that_is_another_now(done):
    strikes, s = filling()
    (squad,), crew = strikes.squads, strikes.sappers[HIS]
    squad.next, strikes.aims.ways[HIS] = s["tick"] + 900, "the way before the water"
    crew.lead = lambda *_told: setattr(crew, "done", done) or []
    strikes._open(s)
    assert squad.next == s["tick"] and HIS not in strikes.aims.ways


@pytest.mark.parametrize(
    "waits, begun, think",
    [(False, None, True), (True, None, False), (False, LATE, False)],
)
def test_before_his_castle_they_do_other_things_until_the_slaves_have_come(waits, begun, think):
    strikes, asked = squad_at_work(dict.fromkeys(MEN, OUT)), []
    strikes._think = lambda *_told: asked.append("they think")
    strikes.sappers[HIS] = types.SimpleNamespace(waits=waits, begun=begun, units=SPADES)
    s = by_water(dict.fromkeys(MEN, OUT), OUT)
    strikes._at_his_castle(s, strikes.squads[0], {})
    assert bool(asked) is think


def test_without_anybody_who_goes_in_behind_them_the_slaves_have_nothing_to_do_there():
    strikes, s = filling()
    left = {nr: tile for nr, tile in s["positions"].items() if nr not in MEN}
    s = by_water({}, left, tick=s["tick"] + 32, spades=[])
    assert strikes.decide(s) == [] and strikes.freed == SPADES and strikes.sappers == {}
    assert [how for _, how, *_ in strikes.lanes] == ["shut"]
    assert strikes.aims.lanes == {}, "that says nothing about the water"
    # it is said once
    strikes.decide(dict(s, tick=s["tick"] + 32))
    assert strikes.freed == strikes.lanes == []


def test_nobody_leaves_a_castle_that_slaves_are_opening(monkeypatch):
    asked = []
    for opens, more in ((), 1), ({HIS}, 0):
        strikes = squad_at_work(dict.fromkeys(MEN, OUT))
        monkeypatch.setattr(
            strikes, "_elsewhere", lambda s, men, enemy: asked.append(men) or (0, None)
        )
        asked.clear()
        strikes.decide(by_water(dict.fromkeys(MEN, OUT), {}, fills=False, opens=opens))
        assert len(asked) == more, opens


def test_the_way_to_a_castle_they_open_leads_before_the_water():
    """A squad that sets out later, or anew, goes where the others wait for the lane."""
    strikes, s, _ = opened()
    route, walk = strikes._route(s, MEN, HIS, goes_for("lord", 16))
    assert route[-1] == walk[-1] == strikes.squads[0].gather and len(walk) > 1
    # nobody can tell from where they are now whether slaves could open it: these are at it
    under_way = dict(s, positions=s["positions"] | dict.fromkeys(MEN, (170, 200)))
    assert strikes._route(under_way, MEN, HIS, goes_for("lord", 16))[0][-1] == route[-1]
    strikes.sappers.clear()
    away = dict(s, home=(150, 262), fills=False)
    assert strikes._route(away, MEN, HIS, goes_for("lord", 16)) != (route, walk)


# --- a lord they have left (29.12.2026: five storms of the same 24 men at one lord, and each of them left) ---


def after_leaving(men, tick, guards=0, before=(16, 0)):
    """Whether so many of hers at his castle begin a storm, when she has left this lord with `before`: (men, his fighters)."""
    strikes = squad_at_work(men)
    strikes.left_him[HIS_LORD] = before
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=tick)
    strikes.decide(dict(s, defence_kinds={HIS: {SPEARMAN: guards}}))
    return bool(strikes.squads[0].storm)


def test_a_lord_she_has_left_is_not_stormed_again_as_things_stood_then():
    assert not after_leaving(ring(16, OUT), LATE)
    assert not after_leaving(ring(16, OUT), LATE + 50 * strike.RESTS), "time alone changes nothing"
    assert after_leaving(ring(17, OUT), LATE), "one more man"
    assert not after_leaving(ring(16, OUT), LATE, guards=5, before=(16, 5))
    assert after_leaving(ring(16, OUT), LATE, guards=4, before=(16, 5)), "he has one fighter fewer"


def test_leaving_a_storm_that_does_not_pay_is_remembered_with_her_men_and_his_fighters():
    nothing = lambda *_told, **_how: (0.0, 0.0, 16.0, 700.0)  # noqa: E731
    waiting = on_the_last_tile(8, 8, expect=nothing)[0]
    assert waiting.left_him[HIS_LORD][0] == 16
    strikes, _ended, _orders = helped(ring(16, OUT), 60)
    assert strikes.left_him[HIS_LORD][0] == 16


@pytest.mark.parametrize(("flames", "stays"), [([1.0], True), (None, False)])
def test_who_stands_at_him_does_not_walk_down_into_the_flames(flames, stays):
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm and strikes.squads[0].storm.beside)
    press, castle = strikes.squads[0].storm, strikes.aims.castle

    def burning(*told, **how):
        found = castle(*told, **how)
        found.burns = flames and [0.0] * len(found.sees)
        return found

    strikes.aims.castle = burning
    strikes.aims.expect = lambda *_told, **_how: (0.0, 0.0, 16.0, 700.0)
    strikes.decide(picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=storm.tick + 32))
    assert (strikes.squads[0].storm is press) == stays


# --- a wall he builds while they are on their way ---


def gaps(*middles):
    """The wall across the land with gaps three tiles wide."""
    gone = {(WALL_AT, y) for middle in middles for y in range(middle - 1, middle + 2)}
    return Ground(CUT_OFF.low, CUT_OFF.high, CUT_OFF.walls - gone)


def crosses(press, start=OUT):
    """Where the wall is crossed by whoever goes at him on this way from there."""
    return [tile for tile in strike.through(press.tree, start, press.way) if tile[0] == WALL_AT]


def on_their_way(ground):
    """16 men who have just begun to go in through a gap: (her strikes, the men, the storm)."""
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    storm(strikes, men, lambda _o: strikes.squads[0].storm, ground=ground)
    press = strikes.squads[0].storm
    storm(strikes, men, lambda _o: press.runs, tick=storm.tick, ground=ground)
    assert not press.over and crosses(press)
    return strikes, men, press


def turns(strikes, men, ground, **more):
    """Until they have chosen another way or left him: how, and the storm they are on then."""
    seen = []

    def look(_orders):
        seen.extend(how for _enemy, how, *_rest in strikes.storms)
        return seen

    storm(strikes, men, look, tick=storm.tick + 32, ground=ground, **more)
    return seen[0], strikes.squads[0].storm


def test_when_he_walls_up_their_way_they_take_another_gap_and_gather_for_it_first():
    strikes, men, press = on_their_way(gaps(210))
    how, now = turns(strikes, men, gaps(250))
    assert how == "turns" and now is not press and (now.turn, now.turned) == ("walled", 1)
    (x, y), what = now.barred
    assert (x, what) == (WALL_AT, "wall") and abs(y - 210) <= 1, "she names what stands there now"
    assert not now.over and {y for _x, y in crosses(now)} <= {249, 250, 251}
    # together again: nobody goes in before most of them are there
    assert not now.runs and now.went == set(men)
    assert all(strikes.entry[nr][2] is None for nr in men), "each waits at the new tile"
    storm(strikes, men, lambda _o: now.runs, tick=storm.tick + 32, ground=gaps(250))
    there = [nr for nr in men if apart(men[nr], now.entry[0]) <= strike.AHEAD_AT_MOST]
    assert len(there) >= march.TOGETHER * len(men)


def test_where_no_gap_is_left_they_climb_or_leave_him_whatever_brings_more():
    strikes, men, press = on_their_way(gaps(210))
    how, now = turns(strikes, men, CUT_OFF)
    assert (how, now.over) == ("turns", True)
    strikes, men, press = on_their_way(gaps(210))
    strikes._pays = lambda *_told, **_how: False
    how, now = turns(strikes, men, CUT_OFF)
    assert (how, now, press.why) == ("breaks_off", None, "walled")


def test_a_gap_that_leads_into_his_men_is_weighed_against_the_other_one():
    """Two gaps are left, one nearer to them than the other."""
    left, found = gaps(225, 165), {}
    army = {700 + n: (strike.aims.SPEARMAN, (WALL_AT + 3 + n % 6, 222 + n // 6)) for n in range(40)}
    for name, foes in (("free", BESIDE_HIM), ("held", BESIDE_HIM | army)):
        strikes, men, _press = on_their_way(gaps(210))
        how, now = turns(strikes, men, left, foes=foes)
        found[name] = how, now and min(abs(y - 225) for _x, y in crosses(now)) <= 1
    assert found == {"free": ("turns", True), "held": ("turns", False)}


def test_before_they_set_off_she_weighs_every_entrance_to_his_castle():
    army = {700 + n: (strike.aims.SPEARMAN, (WALL_AT + 3 + n % 6, 207 + n // 6)) for n in range(40)}
    for foes, middle in ((BESIDE_HIM, 210), (BESIDE_HIM | army, 165)):
        men, ground = ring(16, OUT), gaps(210, 165)
        strikes = squad_at_work(men)
        storm(strikes, men, lambda _o, one=strikes: one.squads[0].storm, ground=ground, foes=foes)
        (_, y), *_ = crosses(strikes.squads[0].storm)
        assert abs(y - middle) <= 1, (middle, y)


def test_who_is_behind_the_new_wall_already_goes_on():
    strikes, men, press = on_their_way(gaps(210))
    inside = sorted(men)[:4]
    storm(
        strikes,
        men,
        lambda _o: not set(inside) & set(strikes.entry),
        tick=storm.tick,
        ground=gaps(210),
    )
    men.update(dict.fromkeys(inside, press.entry[-6]))
    how, now = turns(strikes, men, gaps(250))
    assert how == "turns" and not any(nr in strikes.entry for nr in inside)
    assert {nr for _e, _h, units, _p in strikes.storms for nr in units} == set(men) - set(inside)


def test_what_lies_on_their_way_in_is_read_at_every_look_and_the_whole_castle_when_it_is_shut():
    strikes, _men, press = on_their_way(gaps(210))
    ((across, down),) = strikes.ground
    assert across == (
        min(x for x, _ in press.entry) - strike.THERE,
        max(x for x, _ in press.entry) + strike.THERE,
    )
    assert down[0] < down[1]
    press.shut = True
    assert strikes.ground == [[(at - strike.CASTLE, at + strike.CASTLE) for at in press.entry[-1]]]


def test_when_the_first_of_them_is_seen_the_others_do_not_go_in_from_far_away():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = dict(enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, foes=BESIDE_HIM, **s))
    press, gather = strikes.squads[0].storm, strikes.path[101][-1]
    men[101] = gather
    asked = []
    strikes._regather = lambda *told: asked.append(told[3:]) or True
    near = {**BESIDE_HIM, 700: (ARCHER, (gather[0] + 12, gather[1]))}
    strikes.decide(picture(men, foes=near, tick=LATE + 64, **s))
    ((units, why_, now),) = asked
    assert (sorted(units), why_) == (sorted(men), "seen") and now > 0 and not press.runs


@pytest.mark.parametrize("steps_out", [True, False])
def test_who_is_seen_again_where_he_gathers_anew_is_not_sent_to_a_third_tile(steps_out):
    """He steps out of the arrows and the others go on coming; where there is no way out of them all go in. In match 20270101T032137Z
    112 men turned four times in 1,400 ticks."""
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    s = dict(enemy_lords={HIS: HIS_LORD})
    strikes.decide(picture(men, foes=BESIDE_HIM, **s))
    press, gather = strikes.squads[0].storm, strikes.path[101][-1]
    men[101], press.turn, asked = gather, "seen", []
    strikes._regather = lambda *told: asked.append(told[3:]) or True
    if not steps_out:
        strikes._steps_out = lambda *_told: False
    near = {**BESIDE_HIM, 700: (ARCHER, (gather[0] + 12, gather[1]))}
    strikes.decide(picture(men, foes=near, tick=LATE + 64, **s))
    assert not asked and press.runs != steps_out
    if steps_out:
        assert strikes.goal[101][0] == "lord" and strikes.path[101][-1] != gather


def test_another_way_is_weighed_with_those_who_come_out_of_the_storm_they_are_in():
    # until 30.12.2026 as if all of them stood before his castle already: 43 turned round five tiles before a lord, 13 came out
    strikes, men, _press = on_their_way(gaps(210))
    squad, castle, asked = strikes.squads[0], strikes.aims.castle, []

    def dear(*told, **how):
        found = castle(*told, **how)
        found.leaving = lambda troop: price * sum(left for _, left in troop)
        return found

    strikes.aims.castle = dear
    pays = strikes._pays
    strikes._pays = lambda s, enemy, reckoned, *more, **how: (
        asked.append(reckoned) or pays(s, enemy, reckoned, *more, **how)
    )
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=storm.tick)
    s["scene"] = gaps(250).looks(s)
    scene = s["scene"]()
    found = {}
    for price in (0.0, 0.5, 1.0):
        squad.storm = _press
        goes = strikes._regather(s, squad, scene, list(men), "costs")
        found[price] = goes, asked[-1] if asked else None
    (_, free), (_, half), (goes, none_left) = found[0.0], found[0.5], found[1.0]
    assert half[2] >= free[2] + len(men) / 2 - 1 and half[1] <= free[1]
    assert not goes and none_left[1] == 0.0


def test_nobody_gathers_for_another_way_in_the_fire_he_stands_in():
    strikes, men, press = on_their_way(gaps(210))
    squad = strikes.squads[0]
    s = picture(men, foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=storm.tick)
    s["scene"] = gaps(250).looks(s)
    scene, goes = s["scene"](), []
    for flames in (0.0, cover.FLAME):
        squad.storm = press
        scene.area_fire = lambda _tile, flames=flames: flames
        goes.append(strikes._regather(s, squad, scene, list(men), "costs"))
    assert goes == [True, False]


# --- who goes in without the others ---


def together(strikes):
    """Each of them would lose more by going in alone than by waiting."""
    strikes._alone = lambda *_told: []
    return strikes


def test_whom_nobody_sees_goes_at_his_house_without_waiting_for_the_others():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    first = min(men, key=lambda nr: apart(men[nr], strikes.path[nr][-1]))
    men[first] = strikes.path[first][-1]
    strikes.decide(picture(men, tick=LATE + 32))
    assert (
        strikes.squads[0].wave == "gathers" and strikes.entry.get(first, [0, 0, 1])[2] is not None
    )
    assert all(strikes.entry[nr][2] is None for nr in men if nr != first)


@pytest.mark.parametrize(("rate", "goes"), [(0.0, False), (1000.0, True)])
def test_who_would_be_shot_at_alone_goes_when_waiting_costs_more_than_that(rate, goes):
    men, foes = ring(5, OUT), ONE_ARCHER
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=foes))
    squad = strikes.squads[0]
    strikes._line = lambda *_told: [1] * 20  # one archer has all of them in his line all the way
    first = min(strikes.entry)
    men[first], squad.rate = strikes.path[first][-1], rate
    strikes.decide(picture(men, foes=foes, tick=LATE + 32))
    assert (first not in strikes.entry or strikes.entry[first][2] is not None) == goes


def test_one_whom_nobody_sees_is_not_held_up_by_those_who_would_be_shot_at():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=ONE_ARCHER))
    free, seen = sorted(strikes.entry)[:2]
    strikes._line = lambda _s, _scene, nr: [0 if nr == free else 1] * 20
    strikes.squads[0].rate = 0.0
    men.update({nr: strikes.path[nr][-1] for nr in (free, seen)})
    strikes.decide(picture(men, foes=ONE_ARCHER, tick=LATE + 32))
    assert free not in strikes.entry or strikes.entry[free][2] is not None
    assert strikes.entry[seen][2] is None


def test_while_they_gather_for_a_wave_she_goes_on_weighing_a_storm():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=ONE_ARCHER))
    assert strikes.squads[0].wave == "gathers" and strikes.storms == []
    s = dict(foes=BESIDE_HIM, enemy_lords={HIS: HIS_LORD}, tick=LATE + strike.WAVES)
    strikes.decide(picture(men, **s))
    assert [enemy for enemy, _thought in strikes.thoughts] == [HIS]


@pytest.mark.parametrize(
    ("gold", "chance", "stronger", "pays"),
    [
        (-600.0, 0.0, math.inf, False),  # nobody stronger is to come, and it is hopeless
        (-600.0, 0.0, 9000.0, False),  # one is to come, but not for long
        (1600.0, 0.4, math.inf, False),  # 500 ticks for four in ten of the 1,000 she saves
        (1600.0, 0.6, math.inf, True),
        (-600.0, 0.6, math.inf, True),  # dear, but he falls sooner so
        (1600.0, 0.4, 100.0, False),  # a stronger one brings him down sooner
        (1600.0, 1.0, 5000.0, True),
    ],
)
def test_to_keep_them_is_never_worse_than_to_begin_anew_without_them(gold, chance, stronger, pays):
    strikes, s = strike.Strikes(), picture(ring(10, OUT), foes=BESIDE_HIM)
    strikes._anew = lambda _s, _enemy, men=0.0: stronger if men else 1000.0
    troop = [(0, strike.FULL)] * 10
    assert strikes._pays(s, HIS, (gold, chance, 9.0, 500.0), troop) is pays


@pytest.mark.parametrize("others", ["wait", "work"])
def test_who_was_sent_at_a_house_goes_at_it_though_others_have_come_to_the_castle_before_him(
    others,
):
    men = ring(1, OUT, 201)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    sent = strikes.squads[0]
    assert sent.wave == "gathers" and strikes.goal[201][0] == "house"
    before = strike.Squad([101, 102], HIS, [OUT], LATE - 200, inside=True)
    before.wave = "works" if others == "work" else None
    strikes.squads.insert(0, before)
    men = {**ring(2, OUT), 201: strikes.path[201][-1]}
    orders = strikes.decide(picture(men, tick=LATE + 32))
    assert strikes.squads == [before] and sorted(before.units) == [101, 102, 201]
    assert strikes.entry.get(201, [0, 0, LATE])[2] is not None, "he is told to begin"
    assert strikes.goal[201][0] == "house" and orders


def test_those_who_are_at_his_lord_go_on_with_that_when_others_come():
    strikes, s = strike.Strikes(), picture(ring(2, OUT) | ring(1, OUT, 201))
    at_him, sent = (strike.Squad([nr], HIS, [OUT], LATE, inside=True) for nr in (101, 201))
    at_him.storm, at_him.wave, sent.wave = object(), "storms", "gathers"
    strikes.squads = [sent, at_him]
    strikes._join(s)
    assert strikes.squads == [at_him] and at_him.wave == "storms"


def begun(ground, start=OUT, foes=None):
    """The storm of 16 men who gather on this tile, as it begins, and the scene of that look."""
    men = ring(16, start)
    strikes = squad_at_work(men)
    strikes.squads[0].meeting, strikes.squads[0].route = start, [start]
    storm(strikes, men, lambda _o: strikes.squads[0].storm, ground=ground, foes=foes or BESIDE_HIM)
    return strikes.squads[0].storm, storm.scene


def test_where_the_game_would_lead_them_over_his_wall_she_reckons_with_the_way_through_a_gap_too():
    """In a match of 29.12.2026 34 men climbed into his archers, and the next 24 walked in through an open side. The search of the game
    ends before it has found the gap on the far side of this castle."""
    (x, y), half = LORD_AT, 12
    inside = range(-half, half + 1)
    walls = {(x + a, y + b) for a in inside for b in inside if max(abs(a), abs(b)) == half}
    ground = Ground(CUT_OFF.low, CUT_OFF.high, walls - {(x + half, y + b) for b in (-1, 0, 1)})
    start = x - half - 4, y
    crowd = {700 + n: (ARCHER, (x - half + 2 + n % 4, y - 5 + n // 4)) for n in range(40)}
    press, scene = begun(ground, start, BESIDE_HIM | crowd)
    assert scene.led(start, LORD_AT).climbs
    assert not press.over
    assert scene.ahead(press.entry) == press.entry


def test_before_they_go_in_they_draw_up_on_the_last_tile_where_nobody_shoots_at_them():
    archers = {600 + n: (ARCHER, (LORD_AT[0] - 4, LORD_AT[1] - 4 + n)) for n in range(8)}
    press, scene = begun(gaps(200), foes=BESIDE_HIM | archers)
    here = press.entry[0]
    assert not scene.harm(here)
    after = press.entry[1:3]
    assert any(scene.harm((x + a, y + b)) for x, y in after for a in (-1, 0, 1) for b in (-1, 0, 1))
    assert apart(here, LORD_AT) < apart(OUT, LORD_AT)


def test_they_do_not_draw_up_among_his_men_where_he_has_no_shooters():
    press, _scene = begun(gaps(200))
    assert all(apart(press.entry[0], at) > 2 * strike.aims.GAP for _, at in BESIDE_HIM.values())


# --- several places to gather: each on his own side of the castle ---

# as far north of his lord as OUT is west of him
NORTH = (LORD_AT[0], LORD_AT[1] - (LORD_AT[0] - OUT[0]))


def waiting(men, meets=OUT, **more):
    """(Her strikes, the squad, the picture) of men at his castle, the others of whom gather on `meets`."""
    strikes = squad_at_work(men)
    (squad,) = strikes.squads
    squad.meeting = meets
    squad.route, squad.walk = [meets], [meets]
    return strikes, squad, at_him(men, **more)


def test_nobody_walks_away_from_the_lord_to_join_the_others():
    """Until 30.12.2026 whoever had nothing to do went to the one tile on which all of them gathered, around the castle, too."""
    strikes, squad, s = waiting({101: NORTH, 102: HOME, 103: OUT})
    strikes._rest(s, squad)
    assert strikes.goal[102] == ("out", OUT), "he comes from behind them: it lies on his way"
    assert strikes.goal[101][0] == "out" and apart(strikes.goal[101][1], NORTH) <= strike.THERE
    # and at the next look he is not asked again
    strikes._send = None
    strikes._rest(s, squad)


def storm_from_two_sides(**more):
    """(Her strikes, the squad, the picture, the storm) as it begins, 16 men on one side and two on another."""
    men = ring(16, OUT) | {201: NORTH, 202: NORTH}
    strikes, squad, s = waiting(men, **more)
    around = KEEP, strike.FIELD_ROUND
    press = strikes._storm(s, squad, s["scene"](), OUT, around, HIS_LORD, LORD_AT, sorted(men))
    strikes._go_at_him(s, squad, s["scene"](), press, sorted(men), how="goes on")
    return strikes, squad, press


def test_who_is_on_another_side_goes_at_the_lord_from_there():
    strikes, _squad, press = storm_from_two_sides()
    theirs = press.way[press.last]
    assert drawn_up(strikes, range(101, 117), theirs)
    for nr in (201, 202):
        waits, tiles = strikes.path[nr][-1], strikes.tiles[nr]
        assert strikes.goal[nr] == ("lord", HIS_LORD)
        assert waits != theirs and theirs not in tiles
        assert apart(NORTH, waits) + len(tiles) < apart(NORTH, theirs) + len(press.entry)
        assert tiles[-1] == press.entry[-1], "but all of them come to him on one point"


def test_all_sides_come_to_the_lord_at_once():
    strikes, squad, _press = storm_from_two_sides()
    men = {nr: strikes.path[nr][-1] for nr in squad.units}
    tick, nearer = LATE + strike.PACE, strike.THERE
    for nr in (201, 202):
        strikes.entry[nr][1] = strikes.entry[101][1] - nearer
    strikes._press(at_him(men, tick=tick), squad)
    assert squad.storm.runs and strikes.entry[101][2] == tick
    assert {strikes.entry[nr][2] for nr in (201, 202)} == {tick + nearer * strike.PACE}


def shot_at(men, nr):
    """Archers of his who see this one."""
    x, y = men[nr]
    return {600 + n: (ARCHER, (x + n, y + strike.THERE)) for n in range(8)}


def they_run():
    """(Her strikes, the squad, where each stands, the tick) as all of them go in, 201 and 202 a little nearer to him."""
    strikes, squad, _press = storm_from_two_sides()
    men = {nr: tuple(strikes.path[nr][-1]) for nr in squad.units}
    for nr in (201, 202):
        strikes.entry[nr][1] = strikes.entry[101][1] - strike.THERE
    tick = LATE + strike.PACE
    strikes._press(at_him(men, tick=tick), squad)
    assert squad.storm.runs
    return strikes, squad, men, tick


def under_fire(men, tick):
    """One look later somebody shoots at 201."""
    foes = BESIDE_HIM | shot_at(men, 201)
    s = picture(men, foes=foes, enemy_lords={HIS: HIS_LORD}, tick=tick + 1)
    scene = s["scene"]()
    assert scene.marks(men[201])
    return s, scene


def test_who_is_shot_at_while_he_waits_for_his_turn_does_not_go_in_alone():
    """In match 20270102T155848Z two who stood 13 and 16 tiles from a lord were told to go in as soon as an arrow came, and fell before
    the others had set off."""
    strikes, squad, men, tick = they_run()
    strikes.entry[201][2] += 2000
    arrives = strikes.entry[201][2] + strikes.entry[201][1] * strike.PACE
    s, scene = under_fire(men, tick)
    strikes._press(s, squad)
    _, tiles, start = strikes.entry[201]
    aside = tuple(strikes.path[201][-1])
    assert aside != men[201] and not scene.marks(aside), "he goes out of it"
    assert start > tick + 1 and start + tiles * strike.PACE == pytest.approx(arrives), (
        "and still comes with them"
    )
    assert strikes._step(s, 201, squad)[0] == "move"
    # on his way there he is not reckoned with a second time
    before, on_his_way = list(strikes.entry[201]), tuple(strikes.there[201][1])
    assert scene.marks(on_his_way)
    strikes._under_fire(s | {"positions": men | {201: on_his_way}}, scene, squad.storm, 201, {})
    assert strikes.entry[201] == before


def test_where_he_goes_out_of_the_fire_is_shot_at_too_then_he_goes_on_to_another_tile():
    strikes, squad, men, tick = they_run()
    strikes.entry[201][2] += 2000
    arrives = strikes.entry[201][2] + strikes.entry[201][1] * strike.PACE
    s, scene = under_fire(men, tick)
    strikes._press(s, squad)
    first, on_his_way = tuple(strikes.path[201][-1]), tuple(strikes.there[201][1])
    now = men | {201: on_his_way}
    foes = (
        BESIDE_HIM
        | shot_at(men, 201)
        | {n + 50: one for n, one in shot_at(now | {201: first}, 201).items()}
    )
    s = picture(now, foes=foes, enemy_lords={HIS: HIS_LORD}, tick=tick + 2)
    scene = s["scene"]()
    assert scene.marks(first) and scene.marks(on_his_way)
    strikes._under_fire(s, scene, squad.storm, 201, {})
    _, tiles, start = strikes.entry[201]
    there = tuple(strikes.path[201][-1])
    assert there != first and not scene.marks(there)
    assert tiles == squad.storm.far.cost(there), (
        "his way in is reckoned from there anew, not added to the old one"
    )
    assert start + tiles * strike.PACE == pytest.approx(arrives)


def test_who_would_come_too_late_by_stepping_out_of_the_fire_does_not():
    strikes, squad, men, tick = they_run()
    s, scene = under_fire(men, tick)
    way = scene.out(men[201], strike.PRICE)
    further = squad.storm.far.cost(tuple(way[-1]))
    for spare, goes in ((-1, False), (0, True)):
        strikes.entry[201][1] = further
        start = strikes.entry[201][2] = tick + 1 + (len(way) - 1) * strike.PACE + spare
        strikes.path[201] = [men[201]]
        strikes._under_fire(s, scene, squad.storm, 201, {})
        assert (strikes.path[201][-1] != men[201]) == goes
        assert strikes.entry[201][2] == start


def test_who_finds_no_way_out_of_the_fire_stays_unless_he_would_fall(monkeypatch):
    strikes, squad, men, tick = they_run()
    s, scene = under_fire(men, tick)
    monkeypatch.setattr(type(scene), "out", lambda *a, **k: [men[201]])
    waits = strikes.entry[201][2] - (tick + 1)
    for harm, goes in ((0.5 * strike.FULL / waits, False), (2 * strike.FULL / waits, True)):
        monkeypatch.setattr(type(scene), "harm", lambda *a, harm=harm, **k: harm)
        start = strikes.entry[201][2]
        strikes._under_fire(s, scene, squad.storm, 201, {})
        assert strikes.entry[201][2] == (tick + 1 if goes else start)


def still_behind(behind, many=8, guards=0, at_once=False, unsent=()):
    """(in how many ticks the last one comes for whom the others wait, in how many those who are there come, in how many he who is behind
    does): 16 stand on their last tile, `many` are still so many tiles before it. By her real reckoning."""
    men = ring(16, OUT) | ring(many, OUT, first=301)
    foes = BESIDE_HIM | {
        700 + n: (SWORDSMAN, (LORD_AT[0] + n % 5, LORD_AT[1] + 1 + n // 5)) for n in range(guards)
    }
    strikes, squad, _ = waiting(men)
    s = picture(
        men, foes=foes, enemy_lords={HIS: HIS_LORD}, houses=[], means=SHE_RAISES, unsent=set(unsent)
    )
    scene = s["scene"]()
    press = strikes._storm(
        s, squad, scene, OUT, (KEEP, strike.FIELD_ROUND), HIS_LORD, LORD_AT, sorted(men)
    )
    strikes._go_at_him(s, squad, scene, press, sorted(men), how="goes on")
    there = [nr for nr in men if nr < 300]
    s["positions"].update((nr, tuple(strikes.path[nr][-1])) for nr in there)
    for nr in set(men) - set(there):
        (x, y), way = strikes.path[nr][-1], list(range(behind, -1, -1))
        strikes.there[nr] = [(x - n, y) for n in way]
        s["positions"][nr] = (x - behind, y)
    far, reach = scene.to_go(press.entry[-1], climbs=False), set(scene.strikes_at(LORD_AT))
    troop = [
        (strikes._gone(press.entry, far, s["positions"][nr], reach), strike.FULL)
        for nr in squad.units
    ]
    castle = strikes.aims.castle(s, HIS, press.entry, s["tick"])
    last = strikes._last_one(s, squad, squad.units, there, castle, troop, at_once)
    drawn = max(strikes.entry[nr][1] for nr in there) * strike.PACE
    his = max(strikes.entry[nr][1] for nr in set(men) - set(there))
    return last, drawn, (his + behind) * strike.PACE


SHE_RAISES = dict(
    gold=0, income=0.5, jobs=0.0, arrivals=50, wants=1000, stands=8000, open=0, idle=0, fire=2
)


def test_the_others_wait_for_who_is_still_on_his_way_when_they_need_him_and_not_else():
    """Until 02.01.2027 only the way from his last tile on counted: who was not there yet came after all the others."""
    last, drawn, his = still_behind(8, many=24, guards=10)
    assert last == his > drawn, "they need him, and he is near"
    last, drawn, his = still_behind(8, many=1)
    assert last == drawn < his, "without him his lord falls as soon"
    last, drawn, _his = still_behind(8, many=24, guards=10, at_once=True)
    assert last == drawn, "those of her other place go in already"


def test_who_runs_is_not_waited_for_as_if_he_walked():
    last, _drawn, walks = still_behind(8, many=24, guards=10)
    runs, _drawn, _walks = still_behind(8, many=24, guards=10, unsent=range(301, 325))
    assert last == walks and runs == pytest.approx(walks / strike.PACE * assassin.RUN)


def test_a_storm_that_waits_for_its_last_one_is_given_the_time_for_it(monkeypatch):
    strikes, squad, _press = storm_from_two_sides()
    men = {nr: tuple(strikes.path[nr][-1]) for nr in squad.units}
    monkeypatch.setattr(strikes, "_last_one", lambda *a: 90000)
    tick = LATE + strike.PACE
    strikes._press(at_him(men, tick=tick), squad)
    assert squad.storm.runs and squad.storm.until == tick + 90000 + strike.STUCK


@pytest.mark.parametrize("late", [True, False])
def test_she_waits_for_nobody_once_they_have_waited_long_enough(monkeypatch, late):
    strikes, squad, _press = storm_from_two_sides()
    men = {nr: tuple(strikes.path[nr][-1]) for nr in squad.units}
    asked, tick = [], LATE + strike.PACE
    monkeypatch.setattr(strikes, "_last_one", lambda *a: asked.append(a[-1]) or 500)
    squad.limit = tick if late else tick + 1
    strikes._press(at_him(men, tick=tick), squad)
    assert [bool(one) for one in asked] == [late]


def test_while_the_others_wait_who_is_behind_comes_nearer_and_nobody_else(monkeypatch):
    """What she weighs for each wait: the same men, those who are there where they are, the others nearer by what they go meanwhile."""
    asked, real = [], strike.aims.Aims.expect
    monkeypatch.setattr(
        strike.aims.Aims,
        "expect",
        lambda self, castle, men, worth, **how: (
            asked.append(list(men)) or real(self, castle, men, worth, **how)
        ),
    )
    still_behind(8, many=3, guards=10)
    now = [men for men in asked if min(men)[0] < -2][-1]
    later = [men for men in asked if min(men)[0] >= -2][-1]
    far = [
        n for n, (at, _) in enumerate(now) if at < -2
    ]  # a few are drawn up just behind the last tile
    assert len(now) == len(later) == 19 and len(far) == 3
    assert [n for n, (a, b) in enumerate(zip(now, later, strict=True)) if a != b] == far
    assert all(later[n] == (pytest.approx(0, abs=1), strike.FULL) for n in far), (
        "with the wait for the last of them they are there"
    )


def test_who_is_told_to_attack_over_a_wall_walks_though_he_has_never_been_sent(monkeypatch):
    strikes = strike.Strikes()
    s = {"unsent": {1}}
    assert strikes._own_pace(s, types.SimpleNamespace(over=False), 1) == assassin.RUN
    assert strikes._own_pace(s, types.SimpleNamespace(over=True), 1) == strike.PACE


def test_what_is_left_of_his_way_goes_around_what_stands_in_it():
    strikes = strike.Strikes()
    strikes.path[1], strikes.there[1] = [(20, 10)], along((10, 10), (10, 30), (20, 30), (20, 10))
    for here, left in (((10, 10), 50), ((10, 29), 31), ((20, 15), 5), ((20, 10), 0), ((8, 10), 50)):
        assert strikes._still_to_go({"positions": {1: here}}, 1) == left


@pytest.mark.parametrize("step", [16, 48])
def test_runners_and_walkers_from_two_sides_come_to_him_together(step):
    """Each has his own pace, and every start falls on a look: nobody comes earlier or later than that explains."""
    strikes, squad, _press = storm_from_two_sides()
    strikes.gap = step
    men = {nr: tuple(strikes.path[nr][-1]) for nr in squad.units}
    fresh, comes = {201, 103}, {}
    s = at_him(men, tick=LATE + strike.PACE, unsent=fresh)
    strikes._press(s, squad)
    assert squad.storm.runs and squad.storm.until >= squad.storm.arrives + strike.STUCK
    ways = {nr: entry[1] for nr, entry in strikes.entry.items()}
    for tick in range(LATE + strike.PACE, LATE + 3000, step):
        for nr in sorted(strikes.entry):
            strikes._step(at_him(men, tick=tick, unsent=fresh), nr, squad)
            if nr not in strikes.entry:
                comes[nr] = tick + ways[nr] * (assassin.RUN if nr in fresh else strike.PACE)
    assert set(comes) == set(men)
    assert all(abs(when - squad.storm.arrives) <= step / 2 for when in comes.values())


def test_who_joins_a_storm_later_comes_with_the_others_not_before_them():
    strikes, squad, men, tick = they_run()
    press, near = squad.storm, 102
    strikes._free([near])
    strikes.goal[near] = ("house", 3)
    press.arrives = tick + 2000
    strikes._press(at_him(men, tick=tick + 1), squad)
    assert strikes.goal[near] == ("lord", HIS_LORD)
    _, tiles, start = strikes.entry[near]
    assert start > tick + 1 and start + tiles * strike.PACE == pytest.approx(press.arrives)
    assert strikes._step(at_him(men, tick=tick + 1), near, squad)[:2] == ("move", men[near])
    # and from beside the way, where he walks straight to him and not back to where the two ways part
    for here in ((237, 190), (242, 185), (227, 200)):
        late = at_him(men | {near: here}, tick=tick + 2)
        strikes._in_time(late, late["scene"](), press, near, [press.entry[-1]], 99)
        _, tiles, start = strikes.entry[near]
        assert tiles == press.far.cost(here) < 30 and start + tiles * strike.PACE == pytest.approx(
            press.arrives
        )


def test_who_joins_a_storm_later_and_is_shot_at_does_not_stand_there_for_it():
    strikes, squad, men, tick = they_run()
    s, scene = under_fire(men, tick)
    del strikes.entry[201]
    squad.storm.arrives = tick + 2000
    strikes._in_time(s, scene, squad.storm, 201, [], 20)
    assert 201 not in strikes.entry


@pytest.mark.parametrize(("before", "goes"), [(19, True), (21, False)])
def test_the_look_nearest_to_his_turn_is_his_turn(before, goes):
    strikes, squad, men, tick = they_run()
    strikes.gap = 40
    strikes.entry[201][2] = tick + before
    strikes._step(at_him(men, tick=tick), 201, squad)
    assert (201 not in strikes.entry) == goes


def test_who_has_time_until_the_others_are_there_goes_on_with_his_house():
    post = house(3, POST, (262, 212))
    men = ring(16, HOME) | {201: NORTH}
    strikes, squad, s = waiting(men, houses=[post])
    strikes.goal[201], strikes.house[3] = ("house", 3), post
    strikes.razes.add(201)
    around = KEEP, apart(HOME, KEEP) + strike.THERE
    press = strikes._storm(s, squad, s["scene"](), OUT, around, HIS_LORD, LORD_AT, sorted(men))
    strikes._go_at_him(s, squad, s["scene"](), press, sorted(men), how="goes on")
    until, number = strikes.works[201]
    assert number == 3 and LATE < until < squad.limit and set(strikes.works) == {201}
    assert strikes._step(s, 201, squad) == ("raze", 3, "strike_house")
    # when his time has come, when the others go in, or when the house has fallen he goes
    for tick, runs, left in ((until, False, [post]), (LATE, True, [post]), (LATE, False, [])):
        strikes.works[201], press.runs = (until, 3), runs
        verb, *_ = strikes._step(at_him(men, houses=left, tick=tick), 201, squad)
        assert verb == "move" and 201 not in strikes.works


@pytest.mark.parametrize("nearer", [True, False])
def test_every_month_they_look_for_a_tile_nearer_to_him(nearer):
    """In a match of 30.12.2026 nine men chose the tile and 37 set off from it, though there was a nearer one long since."""
    men, step = ring(6, (180, 200)), (aims.SAME + 1) * (1 if nearer else -1)
    found = MEET[0] + step, MEET[1]
    strikes, asked = goes_at_him(men, tile=found)
    strikes.aims.meetings[HIS] = MEET
    for tick, times in ((LATE, 0), (LATE + strike.PLANS - 1, 0), (LATE + strike.PLANS, 1)):
        strikes.decide(at_him(men, tick=tick))
        assert len(asked) == times
    assert strikes.squads[0].gather == (found if nearer else MEET)


@pytest.mark.parametrize("arrows", [0, 2])
def test_cover_behind_a_stretch_under_fire_is_used_when_that_costs_less_than_an_arrow(arrows):
    strikes, squad, s = waiting(ring(4, OUT))
    way = [(x, OUT[1]) for x in range(OUT[0], LORD_AT[0])]
    hit = way[strike.THERE]
    harm = max(1.0, arrows * strike.ARROW / strike.PACE)
    strikes.aims.narrows = lambda *_told: None
    scene = types.SimpleNamespace(
        ahead=lambda tiles: tiles, harm=lambda tile: harm if tile == hit else 0.0
    )
    here = way[strikes._draws_up(s, squad, scene, way, 0)]
    assert (here[0] > hit[0]) == (not arrows)


def test_who_leaves_under_fire_is_told_where_he_turns_and_who_is_out_of_sight_is_not():
    """Until 29.12.2026 her men walked straight back from a house where there was no cover."""
    here = (LORD_AT[0] - 16, LORD_AT[1])
    way = [(x, here[1]) for x in range(here[0], OUT[0] - 1, -1)]
    strikes = squad_at_work({101: here, 102: OUT})
    for nr in (101, 102):
        strikes._send(nr, ("out", way[-1]), [way[-1]], way)
    archers = {600 + n: (ARCHER, (LORD_AT[0] - 2, LORD_AT[1] + n)) for n in range(8)}
    s = picture({101: here, 102: OUT}, foes=archers, enemy_lords={HIS: HIS_LORD})
    strikes._weave(s)
    assert set(strikes.weaves) == {101}
    turns = strikes.weaves[101][1]
    assert turns[-1] == way[-1] and any(tile not in way for tile in turns)
    known = strikes.weaves[101]
    strikes._weave(s)
    assert strikes.weaves[101] is known


def test_who_goes_to_where_he_waits_for_the_others_turns_under_fire_and_no_farther_than_there():
    here = (LORD_AT[0] - 16, LORD_AT[1])
    way = [(x, here[1]) for x in range(here[0], OUT[0] - 1, -1)]
    strikes = squad_at_work({101: here})
    beyond = [(way[-1][0], y) for y in range(here[1] + 1, here[1] + 5)]
    strikes._send(101, ("lord", HIS_LORD), [way[6], way[-1]], way + beyond)
    strikes.entry[101] = [[LORD_AT], 1, None]
    archers = {600 + n: (ARCHER, (LORD_AT[0] - 2, LORD_AT[1] + n)) for n in range(8)}
    strikes._weave(picture({101: here}, foes=archers, enemy_lords={HIS: HIS_LORD}))
    tiles, turns = strikes.weaves[101]
    assert tiles[-1] == turns[-1] == way[-1] and any(tile not in way for tile in turns)
    # he does not come over the first station, but he goes by it
    beside = (way[7][0], way[7][1] + 2)
    assert strikes._past(101, beside, way[6]) and not strikes._past(101, here, way[6])
    strikes.entry.clear()
    strikes._weave(picture({101: here}, foes=archers, enemy_lords={HIS: HIS_LORD}))
    assert not strikes.weaves, "whoever goes at his lord goes straight"


def a_storm_that_runs(men):
    strikes = squad_at_work(men)
    storm(
        strikes,
        men,
        lambda _o: strikes.squads[0].storm and strikes.squads[0].storm.runs and not strikes.entry,
    )
    return strikes


def sent_at(strikes, men, foes, who=600, ground=MEADOW, later=32, **more):
    """How many are on the way to this fire thrower after one more look at the storm."""
    s = picture(
        men, dict(BESIDE_HIM) | foes, tick=storm.tick + later, enemy_lords={HIS: HIS_LORD}, **more
    )
    s["scene"] = ground.looks(s)
    strikes.decide(s)
    return sum(goal == ("foe", who) for goal in strikes.goal.values())


def test_while_they_storm_some_of_them_put_out_a_fire_thrower_who_reaches_them_and_go_on():
    """Match 20270101T013439Z: one fire thrower, seven tiles from the foot of the wall they climbed, burned 140 of 170 in 700 ticks.
    Nobody was sent at him: while a storm runs they turned on no soldier at all."""
    men = ring(16, OUT)
    strikes = a_storm_that_runs(men)
    x, y = men[101]
    burner = {600: (strike.BURNER, (x - 4, y))}

    went = sent_at(strikes, men, burner)
    assert 1 <= went < 8
    assert sum(goal[0] == "lord" for goal in strikes.goal.values()) == 16 - went
    assert sent_at(strikes, men, burner, later=64) == went, "and nobody else goes at him"

    assert sent_at(strikes, men, {}, later=96) == 0
    assert {goal[0] for goal in strikes.goal.values()} == {"lord"} and not strikes.detours


def test_more_of_them_go_at_a_fire_thrower_who_is_guarded_and_nobody_at_one_guarded_too_well():
    men = ring(40, OUT)
    x, y = men[101]
    burner = {600: (strike.BURNER, (x - 4, y))}

    def beside(number):
        return burner | {700 + n: (SWORDSMAN, (x - 5, y)) for n in range(number)}

    went = [sent_at(a_storm_that_runs(dict(men)), men, beside(number)) for number in (0, 15, 40)]
    assert 0 < went[0] < went[1] and went[2] == 0, went


def test_a_fire_thrower_beside_his_lord_is_put_out_too():
    """In matches 20 and 34 (belege/2026-12-31_augen/werfer_befehle.txt) his throwers stood 2 to 12 tiles from him, and nobody went at them."""
    men = ring(60, OUT)
    strikes = a_storm_that_runs(men)
    near = dict.fromkeys(men, (LORD_AT[0] - 11, LORD_AT[1]))
    assert sent_at(strikes, near, {600: (strike.BURNER, (LORD_AT[0] - 7, LORD_AT[1]))}) > 0


def test_nobody_leaves_a_storm_for_a_fire_thrower_that_is_lost_without_them(monkeypatch):
    men = ring(16, OUT)
    strikes = a_storm_that_runs(men)
    x, y = men[101]
    asked, expect = [], strikes.aims.expect

    def needs_all(castle, troop, worth):
        asked.append(len(troop))
        gold, _, *rest = expect(castle, troop, worth)
        return (gold, 1.0 if len(troop) == 16 else 0.1, *rest)

    monkeypatch.setattr(strikes.aims, "expect", needs_all)
    assert sent_at(strikes, men, {600: (strike.BURNER, (x - 4, y))}) == 0
    assert min(asked) < 16


def test_nobody_goes_at_a_fire_thrower_who_harms_none_of_them():
    men = ring(16, OUT)
    x, y = men[101]
    for far in (8, 11):
        assert sent_at(a_storm_that_runs(dict(men)), men, {600: (strike.BURNER, (x - far, y))}) == 0


def test_nobody_goes_at_a_fire_thrower_they_do_not_get_to_or_come_to_too_late():
    men = ring(16, OUT)
    strikes = a_storm_that_runs(men)
    x, y = men[101]
    at = x - 4, y
    burner = {600: (strike.BURNER, at)}
    around = {(at[0] + i, at[1] + j) for i in range(-1, 2) for j in range(-1, 2)} - {at}
    assert sent_at(strikes, men, burner, ground=Ground((150, 140), (279, 269), moats=around)) == 0
    assert sent_at(a_storm_that_runs(dict(men)), men, burner) > 0, "the same one without the moat"

    strikes = a_storm_that_runs(dict(men))
    press = strikes.squads[0].storm
    s = picture(men, burner, tick=storm.tick + 32, enemy_lords={HIS: HIS_LORD})
    s["scene"] = MEADOW.looks(s)
    press.lasts = 5 * strike.PACE  # he falls before they have come to this one and felled him
    strikes._puts_out(s, strikes.squads[0])
    assert not strikes.detours


def test_an_archer_beside_a_storm_draws_nobody_off_it():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    his = dict(enemy_lords={HIS: HIS_LORD})
    storm(
        strikes,
        men,
        lambda _o: strikes.squads[0].storm and strikes.squads[0].storm.runs and not strikes.entry,
    )
    x, y = men[101]
    foes = dict(BESIDE_HIM) | {600: (ARCHER, (x - 7, y))}
    strikes.decide(picture(men, foes, tick=storm.tick + 32, **his))
    assert {goal[0] for goal in strikes.goal.values()} == {"lord"}


def test_she_says_how_she_reckons_a_storm_will_go_when_it_begins_and_what_she_makes_of_it_later():
    men = ring(16, OUT)
    strikes = squad_at_work(men)
    begun = []

    def begins(_o):
        begun.extend(strikes.foretold)
        return bool(begun)

    storm(strikes, men, begins)
    ((enemy, press, units, course),) = begun
    assert enemy == HIS and press is strikes.squads[0].storm and sorted(units) == sorted(men)
    assert course[0][1] == 16 and course[-1][0] > course[0][0]
    sent_at(strikes, men, {})
    assert [one[0] for one in strikes.foretold] == [HIS] and strikes.foretold[0][3] is None
    strikes.told()
    assert strikes.foretold == []
