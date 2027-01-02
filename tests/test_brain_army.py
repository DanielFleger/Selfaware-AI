"""SamurAI's army (ai/brain/army.py): whom she recruits, and the orders of her council.

Four places as in the team match of 24.12.2026: the human (1) and SamurAI (2) against SamurAI (3) and the Snake (4).
The pictures come from the real ai/brain/situation.py, so the two files are tested together."""

import functools
import importlib.util
import itertools
import math
import types
from pathlib import Path

import pytest
from open_ground import Ground

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"
ARCHERS_HOME = 8  # source: own choice SAI 24.12.2026 - her archers at her keep in these castles


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


army, situation = load("army"), load("situation")

KEEPS = {
    1: (73, 207),
    2: (131, 268),
    3: (272, 139),
    4: (322, 198),
}  # source: measured 24.12.2026 on the map Green Haven
TEAMS = {1: 1, 2: 1, 3: 2, 4: 2}
SNAKE = 2  # source: ai/catalog/fight.json, "lords"
MONK, ARCHER, LORD, SPEARMAN = 37, 70, 55, 24
SLAVE = situation.RAIDERS[0]
HERS, ALLY, NEAREST = 2, 1, 3  # the keep of place 3 is nearer to hers than the Snake's
HOME, FRONT = KEEPS[HERS], army.beside(KEEPS[HERS])
EARLY, LATE = 500, 12000
STAGE = (KEEPS[NEAREST][0] - 30, KEEPS[NEAREST][1])  # a tile before the castle of the nearest enemy
ARCHERS = [901, 902]
MEN = list(range(101, 125))  # a good two dozen melee units
LORD_NR = 803


# --- recruiting ---


def castle(
    gold=5000,
    idle=20,
    archers=0,
    post=1,
    melee=0,
    enemy_fighters=0,
    coming=0,
    alone=False,
    tick=LATE,
    popularity=100,
    afield=0,
    slaves=0,
    coming_slaves=0,
    raid=None,
    waiting=0,
):
    """What recruit() looks at: her gold, her free peasants, her post, her archers and melee units, the swordsmen the
    game took that the eye does not show yet, how many fighters her nearest enemy has, how many the one farther away
    has in the field (`afield`), the tick and her popularity. `alone`: no enemy at all. Her slaves, the ones on their
    way, what a squad more of them is reckoned to bring (`raid`: the enemy, the gold it costs him for each slave) and how
    many wait at her keep for one (`waiting`)."""
    s = {"gold": gold, "idle_peasants": idle, "buildings": {8: post} if post else {}}
    army_now = {"melee": list(range(melee)), "ranged": list(range(900, 900 + archers))}
    army_now["raiders"] = list(range(700, 700 + slaves))
    s.update(units={ARCHER: archers} if archers else {}, army=army_now)
    s.update(raid=raid, raiders_waiting=waiting)
    s.update(home=HOME, keeps=KEEPS, enemies=[] if alone else [NEAREST, 4])
    s.update(coming={75: coming, SLAVE: coming_slaves})
    s.update(tick=tick, popularity=popularity)
    s.update(field={NEAREST: 0, 4: afield})
    return dict(s, enemy_fighters={NEAREST: enemy_fighters, 4: afield})


def at_farm(units):
    """The picture's bands and estate with these enemies at a farm of hers far from her keep."""
    seen = picture((), others=units)
    return {"bands": seen["bands"], "estate": [FAR_FARM]}


def recruit(**more):
    wanted = army.recruit(castle(**more))
    return wanted and wanted[:2]


def test_whom_she_can_recruit_workplaces_before_her_guard_and_an_alarm_before_workplaces():
    assert army.at_hand(castle(), 6, 4) == 2
    assert army.at_hand(castle(), 4, 17) < 0  # more workplaces wait than men sit at her fire
    quiet, comes = {NEAREST: 0, 4: 0}, {NEAREST: 0, 4: 3}
    assert army.at_hand(dict(castle(), approaching=quiet, **at_farm([])), 4, 17) < 0
    assert army.at_hand(dict(castle(), approaching=comes), 4, 17) == 4
    one = [unit(1, 4, SLAVE, FAR_FARM)]
    assert army.at_hand(dict(castle(), approaching=quiet, **at_farm(one)), 4, 17) == 4


def test_she_recruits_nobody_without_a_mercenary_post():
    assert army.recruit(after_guard(post=0)) is None and army.recruit(after_guard()) is not None


def test_she_raises_nobody_without_a_need_and_no_archers_for_a_number():
    # Daniel 24.12.2026: a unit without an intention is not to be raised - 51 swordsmen stood at tick 12000 of team probe 9.
    # And on 30.12.2026: no archers whom nobody needs
    for archers in (0, ARCHERS_HOME):
        assert (
            recruit(archers=archers, gold=99999, tick=LATE) is None
        )  # source: made up for this test
        assert (
            army.needs(castle(archers=archers, gold=99999)) == []
        )  # source: made up for this test


def test_every_recruit_is_for_a_need_that_is_open_and_the_order_names_it():
    guard = ARCHERS_HOME
    kind, number, need = army.recruit(castle(archers=guard, melee=2, afield=guard + 5))
    assert (kind, number) == (75, 3)
    assert need == {
        "purpose": "defence",
        "unit_type": 75,
        "size": 5,
        "missing": 3,
        "against": 4,
    }


def test_her_lord_gets_the_swordsmen_he_needs_before_anybody_goes_out():
    # guard.wanted: against the assassins place 4 can have he needs five beside him
    s = castle(archers=ARCHERS_HOME, melee=4, coming=1, raid=(4, 90.0, 6), idle=30)
    s = dict(s, lord_guard=(4, 11, 5), own_lord=(HOME, 150000), strike=(4, 9, "lord"))
    s = dict(s, kinds={0: 75, 1: 75, 2: 73, 3: 75}, positions=dict.fromkeys(range(4), HOME))
    s["positions"][3] = off(HOME, army.HOME_RADIUS + 1)  # he is out: he does not stand beside him
    first, *later = army.needs(s)
    assert (first["purpose"], first["unit_type"]) == ("lord_guard", 75)
    assert (first["size"], first["missing"], first["against"]) == (5, 2, 4)  # two there, one coming
    assert [need["purpose"] for need in later] == ["raid", "strike"]
    s["coming"] = {75: 3}
    assert [need["purpose"] for need in army.needs(s)] == ["raid", "strike"]


def test_she_recruits_slaves_for_the_moat_before_the_men_for_her_next_strike():
    s = castle(archers=ARCHERS_HOME, slaves=7, waiting=4, coming_slaves=1)
    s = dict(s, strike=(NEAREST, 9, "lord"), diggers=2, moat_men=12)
    first, *later = army.needs(s)
    # two dig, four stand at home and one is on his way
    assert (first["purpose"], first["unit_type"], first["size"], first["missing"]) == (
        "moat",
        SLAVE,
        12,
        5,
    )
    assert [need["purpose"] for need in later] == ["strike"]
    # those a raid waits for are gone when it sets out: they are not counted for the moat
    raids = dict(s, raid=(NEAREST, 90.0, 9))
    assert [(n["purpose"], n["missing"]) for n in army.needs(raids)][:2] == [
        ("moat", 10),
        ("raid", 4),
    ]
    # her workplaces wait for her peasants: the ring has reckoned what that costs (mason.choose)
    few = dict(s, idle_peasants=0, gold=1000, buildings={army.POST_TYPE: 1})
    assert [need["purpose"] for need in army.needs(few)] == ["moat", "strike"]
    assert army.recruit(few) is None
    assert army.recruit(dict(few, ring_peasants=3))[:2] == (SLAVE, 3)
    assert army.levy(dict(few, ring_peasants=3), 4)[:3] == (SLAVE, 5, 1)
    # and before the swordsmen beside her lord: a closed ring makes these needless
    guarded = dict(s, lord_guard=(NEAREST, 9, 4))
    assert [need["purpose"] for need in army.needs(guarded)][:2] == ["moat", "lord_guard"]
    assert [n["purpose"] for n in army.needs(dict(s, moat_men=7))] == ["strike"]


def test_slaves_for_the_moat_of_her_granary_wait_until_her_strike_can_spare_them():
    s = castle(archers=ARCHERS_HOME, gold=army.GOLD_RESERVE + army.PRICE[73], idle=9)
    s = dict(s, ditch=4, strike=(NEAREST, 9, "lord"))
    assert [need["purpose"] for need in army.needs(s)] == ["strike"]
    ready = dict(s, strikers_waiting=9)
    poor = dict(s, gold=s["gold"] - 1)  # not enough for one more assassin
    many = dict(s, idle_peasants=army.SPARE)
    assert [n["purpose"] for n in army.needs(ready)] == ["moat"]
    assert [n["purpose"] for n in army.needs(poor)] == ["moat", "strike"]
    assert [n["purpose"] for n in army.needs(many)] == ["moat", "strike"]
    (need,) = army.needs(ready)
    assert (need["unit_type"], need["size"], need["missing"]) == (SLAVE, 4, 4)


def test_who_waits_for_a_raid_or_digs_already_is_counted_for_the_moat_of_her_granary():
    s = castle(archers=ARCHERS_HOME, waiting=2, coming_slaves=1, raid=(NEAREST, 90.0, 3))
    assert [n["missing"] for n in army.needs(dict(s, ditch=4))] == [1]
    assert army.needs(dict(s, ditch=4, diggers=1)) == []


def test_gold_is_not_spent_on_a_later_need_while_her_most_urgent_one_waits(monkeypatch):
    # an army comes at her: while she cannot pay a swordsman she recruits no assassin for a strike either, however cheap he
    # is - the gold would be gone when the swordsman is due
    monkeypatch.setitem(army.PRICE, army.ASSASSIN, 10)
    short_of = army.GOLD_RESERVE + army.PRICE[75] - 1
    assert army.recruit(after_guard(archers=0, gold=short_of, afield=2)) is None
    assert army.recruit(after_guard(archers=0, gold=short_of))[0] == army.ASSASSIN


# what a wave of slaves is reckoned to bring now (ai/brain/raid.py, offer): from whom, gold for each, how many they are
PAYS = (NEAREST, 90.0, 9)


def test_she_recruits_slaves_for_a_squad_while_a_raid_is_reckoned_to_pay():
    # Daniel 25.12.2026: raids at once, with assassins and slaves, and one has to be able to sacrifice men
    guard, size = ARCHERS_HOME, PAYS[2]
    kind, number, need = army.recruit(castle(archers=guard, tick=EARLY, raid=PAYS))
    assert (kind, number) == (SLAVE, army.WAVE)
    assert need == {
        "purpose": "raid",
        "unit_type": SLAVE,
        "size": size,
        "missing": size,
        "against": NEAREST,
    }
    # who waits at her keep and who is on his way there counts; who has set off does not
    some = {"slaves": 30, "waiting": size - 2, "coming_slaves": 1}
    assert recruit(archers=guard, tick=EARLY, raid=PAYS, **some) == (SLAVE, 1)
    enough = castle(archers=guard, tick=EARLY, raid=PAYS, waiting=size)
    assert army.recruit(enough) is None
    assert "raid" not in [need["purpose"] for need in army.needs(enough)]
    assert recruit(archers=guard, tick=EARLY) is None  # no raid pays: no slaves


def test_only_peasants_no_work_waits_for_become_slaves():
    guard, spare = ARCHERS_HOME, army.SPARE
    assert recruit(archers=guard, tick=EARLY, raid=PAYS, idle=spare)[0] == SLAVE
    assert recruit(archers=guard, tick=EARLY, raid=PAYS, idle=spare - 1) is None


STRIKE = (
    NEAREST,
    15,
    "lord",
)  # the next strike as strike.Strikes.offer names it: at whom, how many assassins, at what


def after_guard(strikers_waiting=0, **more):
    """Her castle with its guard complete and a strike worth waiting for; `more` as castle() takes it."""
    seen = castle(**dict({"archers": ARCHERS_HOME, "tick": EARLY}, **more))
    return dict(seen, strike=STRIKE, strikers_waiting=strikers_waiting)


def test_the_assassins_the_next_strike_takes_are_recruited_as_long_as_one_is_missing():
    kind, number, need = army.recruit(after_guard())
    assert (kind, number) == (army.ASSASSIN, army.WAVE) and army.PRICE[kind] == 60
    assert need == {
        "purpose": "strike",
        "unit_type": army.ASSASSIN,
        "size": 15,
        "missing": 15,
        "against": NEAREST,
        "what": "lord",
    }
    # with a peasant or two, and with gold for a man or two, at any tick: the sooner they are there the better
    for tick in (EARLY, LATE):
        assert army.recruit(after_guard(idle=1, tick=tick))[:2] == (army.ASSASSIN, 1)
        few = after_guard(gold=army.GOLD_RESERVE + 60, tick=tick)
        assert army.recruit(few)[:2] == (army.ASSASSIN, 1)
    # who waits at her keep and who is on his way there counts
    some = after_guard(strikers_waiting=12)
    some["coming"][army.ASSASSIN] = 2
    assert army.recruit(some)[:2] == (army.ASSASSIN, 1)
    assert army.needs(after_guard(strikers_waiting=15)) == []


def test_no_archers_come_when_nobody_is_needed_any_more():
    # in match 20261230T154958Z two archers were raised at tick 9,608 to fill a number of eight, and none of them was ever needed
    needs = [need["purpose"] for need in army.needs(after_guard(archers=0, raid=PAYS))]
    assert needs == ["raid", "strike"]


def test_archers_who_go_along_come_before_the_assassins_only_when_the_gold_brings_more_in_them():
    size = ARCHERS_HOME + 5
    first, later = (dict(after_guard(), escort=(NEAREST, size, before)) for before in (True, False))
    need = {
        "purpose": "escort",
        "unit_type": ARCHER,
        "size": size,
        "missing": 5,
        "against": NEAREST,
    }
    assert [n["purpose"] for n in army.needs(first)] == ["escort", "strike"]
    assert army.needs(later)[1] == need and army.needs(first)[0] == need
    assert army.recruit(first)[0] == ARCHER and army.recruit(later)[0] == army.ASSASSIN
    # those who are there or on their way are not raised again
    few = army.needs(dict(after_guard(archers=0), escort=(NEAREST, size, False)))
    assert [n["purpose"] for n in few] == ["strike", "escort"]
    assert few[1]["missing"] == size
    there = army.needs(dict(after_guard(archers=size), escort=(NEAREST, size, True)))
    assert [n["purpose"] for n in there] == ["strike"]


def test_her_council_tells_how_many_shooters_she_wants_and_whether_they_come_first():
    council, s = striking(), picture()
    assert council.wants_shooters(s) is None
    missing = army.strike.aims.Plan(men=10, gain=1.0)
    council.strikes.plan, council.strikes.waits = lambda _: missing, lambda _: []
    even = missing.gain / (
        10 * army.PRICE[army.ASSASSIN]
    )  # what a piece of gold brings in an assassin
    for rate, before in ((even * 2, True), (even / 2, False)):
        council.escort.size = NEAREST, 13, rate
        assert council.wants_shooters(s) == (NEAREST, 13, before)
    council.strikes.plan = lambda _: army.strike.aims.Plan()
    assert council.wants_shooters(s) == (NEAREST, 13, True)  # no assassin is missing
    council.escort.size = HERS, 13, even  # nobody she fights
    assert council.wants_shooters(s) is None


def test_for_a_strike_that_comes_before_her_workplaces_she_takes_the_peasants_these_wait_for():
    few = after_guard(archers=0, idle=-3)
    assert army.recruit(few) is None
    assert army.recruit(dict(few, strike_peasants=4))[:2] == (army.ASSASSIN, 4)
    # nobody else gets them, and it is never fewer than those no work waits for
    over = dict(after_guard(archers=0, idle=-3, strikers_waiting=15), strike_peasants=4)
    assert army.recruit(over) is None
    assert army.recruit(dict(after_guard(idle=3), strike_peasants=1))[:2] == (army.ASSASSIN, 3)


def test_while_work_brings_more_the_peasant_her_castle_builds_for_stays_at_her_fire():
    # match 20261230T215724Z: gold for everything, work worth more than the strike, and everybody who came became an assassin
    rich = dict(after_guard(idle=1), gold=9000, builds_for=1, strike_first=False)
    assert army.recruit(rich) is None
    assert army.levy(rich, 1)[2] == 1  # her quick hand leaves him there, too
    assert army.recruit(dict(rich, strike_first=True))[:2] == (army.ASSASSIN, 1)
    # with nothing to build for him, or one more than that, a strike has him
    assert army.recruit(dict(rich, builds_for=0))[:2] == (army.ASSASSIN, 1)
    assert army.recruit(dict(rich, idle_peasants=3))[:2] == (army.ASSASSIN, 2)
    # who defends her castle comes before any workplace
    assert army.may_take(rich, {"purpose": "defence"}) == 1


def test_the_slaves_who_open_a_castle_for_her_assassins_are_recruited_after_them():
    s = dict(castle(archers=ARCHERS_HOME, slaves=30, coming_slaves=2), opening=(NEAREST, 26, 9))
    need = {"purpose": "strike", "unit_type": SLAVE, "against": NEAREST, "what": "moat"}
    # who has gone out does not count, nine are at home and two on their way there
    assert army.needs(s) == [need | {"size": 26, "missing": 15}]
    assert army.recruit(s)[:2] == (SLAVE, army.WAVE)
    # also from the last peasants: her assassins wait for them as for each other
    assert army.recruit(dict(s, idle_peasants=1))[:2] == (SLAVE, 1)
    both = army.needs(dict(s, strike=STRIKE, strikers_waiting=3))
    assert [(n["unit_type"], n["missing"]) for n in both] == [(army.ASSASSIN, 12), (SLAVE, 15)]
    assert army.needs(dict(s, opening=(NEAREST, 11, 9))) == army.needs(dict(s, opening=None)) == []


def test_with_peasants_nobody_waits_for_slaves_come_before_her_assassins():
    # then gold is what her assassins wait for, and a squad of slaves costs half of one of them
    order = [need["purpose"] for need in army.needs(after_guard(raid=PAYS))]
    assert order == ["raid", "strike"]
    few = after_guard(raid=PAYS, idle=army.SPARE - 1)
    assert [need["purpose"] for need in army.needs(few)] == ["strike"]


def test_an_army_on_its_way_to_her_is_met_before_a_strike_is_raised():
    s = dict(after_guard(melee=1), approaching={NEAREST: 20, 4: 0})
    s["approaching_kinds"] = {NEAREST: {SWORDSMAN: 20}}
    order = [need["purpose"] for need in army.needs(s)]
    assert order.index("defence") < order.index("strike")


def test_her_men_who_are_out_against_an_enemy_count_against_his_army_as_at_home():
    # probes of 26.12.2026: 560 gold lay for swordsmen against each Snake from tick 3000 to 8000, while her assassins were at
    # their castles. And two who were left there for good are two and no more: they had taken her all of that gold
    s = after_guard(tick=EARLY)
    s["defence_kinds"] = {NEAREST: {SWORDSMAN: 12}, 4: {SWORDSMAN: 4}}
    short, against, _ = army.watch_need(s)
    assert against == NEAREST
    assert army.watch_need(dict(s, out={NEAREST: 2}))[:2] == (short - 2, NEAREST)
    other = army.watch_need(dict(s, out={NEAREST: short}))
    assert other[1] == 4 and 0 < other[0] < short
    assert army.watch_need(dict(s, out={NEAREST: short, 4: short}))[0] == 0


def test_how_long_a_peasant_takes_to_come_to_her_fire():
    # the game's clock of arrivals goes from 2000 to 4000, at 40 a tick at best (popularity_rules.json, arrivals.clock)
    assert army.ticks_per_peasant(100) == 50 and army.ticks_per_peasant(50) == 200
    assert army.ticks_per_peasant(49) is None  # below 50 nobody comes


def test_she_answers_an_army_that_has_left_its_castle_with_as_many_fighters():
    # two players of her kind recruited against each other from the first tick (team probe 13: 89 recruits who never set
    # off), and against the Snake's army at its castle both spent their start gold by tick 3000 (team probe 15). Now: as many fighters as her strongest enemy has in the field - her archers count -, at any tick
    guard = ARCHERS_HOME
    assert (
        recruit(archers=guard, tick=EARLY) is None
    )  # the enemy has no fighters: nothing to answer
    # an army that stands at its own castle is answered with the gold in her treasury, not with idle men
    assert recruit(archers=guard, tick=EARLY, enemy_fighters=guard + 30) is None
    assert recruit(archers=guard, tick=EARLY, afield=guard) is None  # her guard is as many
    kind, number, need = army.recruit(castle(archers=guard, tick=EARLY, afield=guard + 3))
    assert (kind, number) == (75, 3)
    assert need == {
        "purpose": "defence",
        "unit_type": 75,
        "size": 3,
        "missing": 3,
        "against": 4,  # the one with the army in the field, though he is the one farther away
    }
    assert recruit(archers=guard, melee=3, tick=EARLY, afield=guard + 3) is None


def test_swordsmen_the_game_took_already_count_for_her_defence():
    comes = {"archers": ARCHERS_HOME, "afield": ARCHERS_HOME + 6}
    assert recruit(melee=2, coming=4, **comes) is None
    assert recruit(melee=2, coming=3, **comes) == (75, 1)


def test_without_an_enemy_she_raises_nobody():
    assert recruit(archers=ARCHERS_HOME, alone=True) is None and recruit(alone=True) is None


def test_the_gold_reserve_is_never_touched():
    reserve = army.GOLD_RESERVE
    comes = {"archers": ARCHERS_HOME, "afield": ARCHERS_HOME + 2}
    assert army.recruit(after_guard(gold=reserve + army.PRICE[army.ASSASSIN] - 1)) is None
    assert army.recruit(after_guard(gold=reserve + army.PRICE[army.ASSASSIN]))[:2] == (73, 1)
    assert recruit(gold=reserve + 79, **comes) is None
    assert recruit(gold=reserve + 160, **comes) == (75, 2)
    assert recruit(gold=0) is None


def test_a_need_that_is_open_takes_every_peasant_at_her_fire():
    # the second checker's P1 (team probe 14): two peasants were kept back for workplaces, they came one at a time,
    # and each got a workplace before she had three - no swordsman until tick 7028 with 2764 gold
    assert army.recruit(after_guard(idle=0)) is None
    assert army.recruit(after_guard(idle=1))[:2] == (73, 1)
    assert army.recruit(after_guard(idle=3))[:2] == (73, 3)


# --- the council ---


def unit(nr, owner, kind, at):
    return {"nr": nr, "owner": owner, "type": kind, "x": at[0], "y": at[1], "at_ease": True}


def off(at, tiles):
    return at[0] + tiles, at[1]


def picture(
    melee=(101, 102, 103), at=HOME, others=(), tick=EARLY, ranged=ARCHERS, keeps=KEEPS, blind=False
):
    """What she sees: her melee units all standing `at` one tile, her archers at home, and the `others`."""
    names = ("popularity", "population", "housing", "tax_level", "rations", "pop_tax")
    empty = dict.fromkeys(names + situation.PARTS, 0)
    players = [dict(empty, slot=p, team=team, goods=[0] * 24) for p, team in TEAMS.items()]
    units = [unit(nr, HERS, MONK, at) for nr in melee] + [unit(1, HERS, LORD, HOME)]
    units += [unit(nr, HERS, ARCHER, HOME) for nr in ranged] + list(others)
    view = {"tick": tick, "players": players, "units": [], "buildings": []}
    seen = situation.read(view, None if blind else units, keeps, HERS)
    return dict(seen, rulers=dict.fromkeys(TEAMS, SNAKE))


def raider(nr, place=HERS, tiles=5, kind=MONK):
    """An enemy fighter near the keep of a place."""
    return unit(nr, 4, kind, off(KEEPS[place], tiles))


THE_LORD = unit(LORD_NR, NEAREST, LORD, KEEPS[NEAREST])


def short(orders):
    """The orders without their numbers: (verb, units, where or whom)."""
    return [
        (o["verb"], o["units"], *[o[key] for key in ("at", "to", "target", "building") if key in o])
        for o in orders
    ]


def all_go(test):
    """For a test of what her men do when everybody at home goes at the enemies at her keep (_spread): her lord counts as
    threatened in it. When he is, the tests of _lord_in_danger say."""

    @functools.wraps(test)
    def run(*args, **kwargs):
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(army.Council, "_lord_in_danger", lambda *_: True)
            return test(*args, **kwargs)

    return run


def on_guard(melee=(101, 102, 103), **more):
    """A council whose units have their guard orders."""
    council = army.Council()
    council.decide(picture(melee, **more))
    return council


def test_with_nothing_going_on_the_melee_guards_beside_the_keep_and_the_archers_at_it():
    council = army.Council()
    assert short(council.decide(picture())) == [
        ("guard", [101, 102, 103], FRONT),
        ("guard", ARCHERS, HOME),
    ]
    assert council.mode == "guard"


def by_her_lord(men=2, at=HOME, others=(), lord=HOME, **more):
    """Four swordsmen at home, and her lord needs so many of them beside him against place 4."""
    kinds = [unit(nr, HERS, 75, at) for nr in (101, 102, 103, 104)]
    s = picture((), others=[*kinds, *others], **more)
    return dict(s, lord_guard=(4, 9, men), own_lord=(lord, 150000))


def test_the_swordsmen_her_lord_needs_stand_right_beside_him_and_the_others_before_the_keep():
    council = army.Council()
    orders = council.decide(by_her_lord())
    assert short(orders) == [
        ("move", [101, 102], HOME),
        ("guard", [103, 104], FRONT),
        ("guard", ARCHERS, HOME),
    ]
    because = orders[0]["because"]
    assert (orders[0]["mode"], because["reason"], because["place"]) == ("guard", "guards_lord", 4)
    # the same ones stay with him, also when others are nearer by now, and one more comes when he needs one more
    s = by_her_lord(men=3)
    s["positions"].update({101: off(HOME, 9), 102: off(HOME, 9)})
    assert short(council.decide(s)) == [("move", [103], HOME)]
    # nobody needs them any more
    assert short(council.decide(by_her_lord() | {"lord_guard": None})) == [
        ("guard", [101, 102, 103], FRONT)
    ]


def test_who_stands_beside_her_lord_goes_with_him_and_not_for_every_step():
    council = army.Council()
    council.decide(by_her_lord())
    assert council.decide(by_her_lord(lord=off(HOME, army.TAKEN))) == []
    there = off(HOME, army.TAKEN + 1)
    assert short(council.decide(by_her_lord(lord=there))) == [("move", [101, 102], there)]


def test_who_stands_beside_her_lord_goes_at_who_comes_at_her_keep_and_for_nothing_else():
    council = army.Council()
    slaves = [unit(990 + n, 4, SLAVE, FAR_FARM) for n in range(4)]
    s = dict(by_her_lord(men=3, others=slaves), estate=[FAR_FARM])
    orders = [(o["verb"], o["units"]) for o in council.decide(s)]
    assert orders[0] == ("attack", [104])  # only who is free goes for the slaves at her farm
    assert ("move", [101, 102, 103]) in orders
    at_keep = council.decide(by_her_lord(men=3, others=[raider(701), raider(702)]))
    # the one who is free goes at the first of them; for the second one of the three beside her lord has to go, and no more
    assert sorted(nr for o in at_keep if o["verb"] == "attack" for nr in o["units"]) == [101, 104]


def test_a_guard_order_is_given_once_and_a_new_unit_gets_its_own():
    council = on_guard()
    assert council.decide(picture()) == []
    assert short(council.decide(picture([101, 102, 103, 104]))) == [("guard", [104], FRONT)]


def test_a_threat_at_home_is_attacked_by_the_melee():
    council = on_guard()
    orders = council.decide(picture(others=[raider(701, tiles=9), raider(702, tiles=4)]))
    # the enemy nearest to her keep first; her men are dealt out over the two of them (_spread)
    assert short(orders) == [("attack", [101, 103], 702), ("attack", [102], 701)]
    assert council.mode == "defend"


def test_an_attack_is_not_ordered_twice_and_a_new_enemy_gets_a_man_the_first_one_has_to_spare():
    council = on_guard()
    council.decide(picture(others=[raider(701, tiles=9)]))
    assert council.decide(picture(others=[raider(701, tiles=8)])) == []
    # another enemy comes nearer: one of her men wins against a monk, so one of the three is taken off the first
    # (until 25.12.2026 nobody changed his enemy, and the one who came later got no man - the sixth checker's T1)
    both = [raider(701, tiles=7), raider(702, tiles=2)]
    orders = short(council.decide(picture(others=both)))
    assert [(verb, len(units), whom) for verb, units, whom in orders] == [("attack", 1, 702)]
    assert council.decide(picture(others=both)) == []


@all_go
def test_when_the_attacked_enemy_is_gone_the_next_one_is_attacked():
    council = on_guard()
    council.decide(picture(others=[raider(701, tiles=4), raider(702, tiles=9)]))
    orders = council.decide(picture(others=[raider(702, tiles=9)]))
    assert short(orders) == [("attack", [101, 103], 702)]  # 102 was at him already


@all_go
def test_when_the_threat_at_home_is_gone_the_melee_guards_again():
    council = on_guard()
    council.decide(picture(others=[raider(701)]))
    assert short(council.decide(picture())) == [("guard", [101, 102, 103], FRONT)]
    assert council.mode == "guard"


def test_an_ally_in_danger_gets_as_many_of_her_melee_units_as_he_is_short_of():
    # Daniel 19.10.2026: "nur zum Verteidigen ist das Overkill"; 25.12.2026: "ohne unnötige einheiten vom angriff
    # anzuziehen". Until then half of her melee units went, whatever stood there (the second checker's P2)
    council = on_guard()
    orders = council.decide(picture(others=[raider(701, ALLY)]))
    assert short(orders) == [("move", [101], army.beside(KEEPS[ALLY]))]
    assert council.mode == "help"
    two = [raider(701, ALLY), raider(702, ALLY, tiles=6)]
    assert short(on_guard().decide(picture(others=two))) == [
        ("move", [101, 102], army.beside(KEEPS[ALLY]))
    ]


def test_an_ally_who_holds_his_own_gets_nobody():
    his = [unit(801 + i, ALLY, MONK, off(KEEPS[ALLY], 2 + i)) for i in range(2)]
    his.append(unit(803, ALLY, ARCHER, KEEPS[ALLY]))
    beside_him = {MONK: 2, ARCHER: 1}
    # two monks and an archer of his against one monk: by the reckoning of a fight he wins - nobody goes
    assert army.battle.needed({MONK: 1}, SWORDSMAN, army.FIGHT, beside=beside_him) == 0
    council = on_guard()
    assert council.decide(picture(others=[raider(701, ALLY)] + his)) == []
    assert council.mode == "guard"
    # five monks against his three: as many of hers go as it takes to win beside them
    four = [raider(701 + i, ALLY, tiles=5 + i % 4) for i in range(5)]
    takes = army.battle.needed({MONK: 5}, SWORDSMAN, army.FIGHT, beside=beside_him, far=5)
    assert 0 < takes <= 3
    assert short(council.decide(picture(others=four + his))) == [
        ("move", [101, 102, 103][:takes], army.beside(KEEPS[ALLY]))
    ]


def test_the_help_for_an_ally_is_reckoned_as_a_fight_not_by_heads():
    # Daniel's match of 25.12.2026: "Am Bergfried von Platz 1 stehen 10 Feinde und 9 eigene Kämpfer. Sie schickt 1
    # von 45 Nahkämpfern zu Hilfe." - ten swordsmen beside nine archers are no even match
    his = [unit(801 + i, ALLY, ARCHER, KEEPS[ALLY]) for i in range(9)]
    ten = [unit(701 + i, 4, SWORDSMAN, off(KEEPS[ALLY], 3 + i % 4)) for i in range(10)]
    takes = army.battle.needed({SWORDSMAN: 10}, SWORDSMAN, army.FIGHT, beside={ARCHER: 9}, far=3)
    assert takes > 1
    council = on_guard(MEN)
    orders = council.decide(picture(MEN, others=ten + his))
    assert [(o["verb"], len(o["units"])) for o in orders] == [("move", min(takes, len(MEN)))]
    # without the kinds of the units she counts heads, as before: ten against nine, one of hers
    bare = dict(picture(MEN, others=ten + his), guard_kinds={})
    assert [len(o["units"]) for o in on_guard(MEN).decide(bare)] == [1]


def test_the_helpers_attack_the_enemy_at_the_allys_keep_once_they_are_there():
    council = on_guard()
    danger = [raider(701, ALLY, 9), raider(702, ALLY, 4)]
    council.decide(picture(others=danger))
    there = army.beside(KEEPS[ALLY])
    just_not = off(there, army.ARRIVED + 1)
    assert council.decide(picture(at=just_not, others=danger)) == []
    orders = council.decide(picture(at=off(there, army.ARRIVED), others=danger))
    assert short(orders) == [("attack", [101, 102], 702)]
    # the fight leads them away from the tile: they are not sent back to it
    assert council.decide(picture(at=off(there, 20), others=danger)) == []


def test_when_the_ally_is_safe_the_helpers_guard_at_home_again():
    council = on_guard()
    council.decide(picture(others=[raider(701, ALLY)]))
    assert short(council.decide(picture())) == [("guard", [101], FRONT)]
    assert council.mode == "guard"


def test_the_helpers_stay_the_same_units_when_her_army_changes_meanwhile():
    council = on_guard()
    danger = [raider(701, ALLY)]
    council.decide(picture(others=danger))
    orders = council.decide(picture([101, 102, 103, 104, 105, 106], others=danger))
    assert short(orders) == [("guard", [104, 105, 106], FRONT)]
    assert council.decide(picture([101, 102], others=danger)) == []


@all_go
def test_a_threat_at_home_goes_before_the_help_for_an_ally():
    council = on_guard()
    council.decide(picture(others=[raider(701, ALLY)]))
    orders = council.decide(picture(others=[raider(701, ALLY), raider(702)]))
    assert short(orders) == [("attack", [101, 102, 103], 702)]
    assert council.mode == "defend"


def test_without_melee_units_an_ally_in_danger_changes_nothing():
    council = on_guard(())
    assert council.decide(picture((), others=[raider(701, ALLY)])) == []


@all_go
def test_a_threat_at_home_is_met_by_her_melee_units_at_home_spread_over_the_enemies_there():
    # until 25.12.2026 all of them went at one enemy, and at the next one a picture later: in the assault of team
    # probe 38 her 17 orders named 5 of up to 23 attackers in 3700 ticks, and 34 swordsmen fell to 24
    council = on_guard(MEN)
    orders = council.decide(picture(MEN, others=[raider(701), raider(702, tiles=9)]))
    attacks = [o for o in short(orders) if o[0] == "attack"]
    assert attacks == [("attack", MEN[0::2], 701), ("attack", MEN[1::2], 702)]
    assert council.mode == "defend"


@pytest.mark.parametrize(("part", "back"), [(0.4, 2), (0.6, 0)])
def test_of_those_on_their_way_to_an_ally_as_many_turn_back_as_the_threat_takes_before_half_the_way(
    part, back
):
    # called back from farther off they would come too late for both (the second checker's P2)
    keeps = {**KEEPS, ALLY: (131, 148)}
    trouble = [unit(710 + i, 4, MONK, off(keeps[ALLY], 5 + i)) for i in range(4)]
    council = on_guard(keeps=keeps)
    council.decide(picture(others=trouble, keeps=keeps))
    assert council.helpers["units"] == [101, 102, 103]
    here = tuple(round(a + part * (b - a)) for a, b in zip(HOME, keeps[ALLY], strict=True))
    assert army.distance(here, HOME) > army.HOME_RADIUS
    danger = [raider(701), raider(702, tiles=9)]
    council.decide(picture(at=here, tick=EARLY + 1, others=trouble + danger, keeps=keeps))
    assert len(council.marks) == back and len(council.helpers["units"]) == 3 - back


def test_an_enemy_lord_at_her_keep_is_attacked_at_any_tick():
    # until 26.12.2026 no lord took harm in the first year of the game; Daniel had that rule taken out
    visitor = unit(LORD_NR, 4, LORD, off(HOME, 5))
    orders = on_guard().decide(picture(others=[visitor], tick=EARLY))
    assert short(orders) == [("attack", [101, 102, 103], LORD_NR)]


@all_go
def test_an_order_that_could_not_be_handed_to_the_game_comes_again_with_the_next_picture():
    council = on_guard()
    danger = picture(others=[raider(701)])
    first = council.decide(danger)
    assert council.decide(danger) == []  # given: not named a second time
    council.forget([101, 103])
    again = council.decide(danger)
    assert short(again) == [("attack", [101, 103], 701)]
    assert again[0]["because"]["reason"] == first[0]["because"]["reason"]


def test_her_own_lord_never_gets_an_order():
    orders = army.Council().decide(picture(others=[raider(701)]))
    assert 1 not in [nr for order in orders for nr in order["units"]]


def test_a_unit_that_is_gone_is_forgotten():
    council = on_guard()
    council.decide(picture([101, 102]))
    assert short(council.decide(picture())) == [("guard", [103], FRONT)]


def test_when_she_is_blind_she_orders_nothing_and_forgets_nothing():
    council = on_guard()
    assert council.decide(picture(blind=True)) == []
    assert council.decide(picture()) == []


def test_without_a_keep_of_her_own_she_orders_nothing():
    assert army.Council().decide(picture(keeps={1: KEEPS[1], 3: KEEPS[3]})) == []


FAR_FARM = off(HOME, army.HOME_RADIUS + 15)  # a farm of hers out of sight of her keep


HOST = list(range(401, 413))  # source: made up for these tests


def her_host(out=True, foe=False, lord=False, home=False):
    """(her council, a picture) with twelve swordsmen of hers who go at the nearest enemy together: at home before they set `out`, or at
    his granary, with a `foe` beside them or with his `lord` in the open."""
    at = HOME if home or not out else off(KEEPS[NEAREST], 20)
    others = [unit(nr, HERS, SWORDSMAN, at) for nr in HOST]
    others += [unit(960, NEAREST, ARCHER, off(KEEPS[NEAREST], 16))] if foe else []
    seen = with_houses(picture((), others=[*others, *([THE_LORD] if lord else [])]), HIS_GRANARY)
    council = army.Council()
    council.host.plan = army.host.Plan(NEAREST, {SWORDSMAN: len(HOST)})
    if out:
        council.host.band = army.host.Band(NEAREST, HOST, None, council.host.plan, seen["kinds"])
    return council, seen


def by_reason(orders):
    return {order["because"]["reason"]: order for order in orders}


def every_kind_of_order():
    council = army.Council()
    danger = [raider(701, ALLY)]
    for s in (
        picture(MEN),
        picture(MEN, others=[raider(702)]),
        picture(MEN, others=danger),
        picture(MEN, at=army.beside(KEEPS[ALLY]), others=danger),
    ):
        for order in council.decide(s):
            assert council.mode in army.MODES
            yield order
    # her archers go up a tower of hers
    yield from army.Council().decide(dict(ringed(army.AROUND + 2), towers=TOWER))
    # her lord goes down himself and comes back
    council = army.Council()
    for s in (her_lord([his_lord()], his=1), her_lord(at=off(HOME, army.KEEP_TILES + 1))):
        yield from council.decide(s)
    # her assassins at home: they wait for more of them
    council = army.Council()
    council.strikes.plan, council.strikes.planned = lambda _s: WAITS, (EARLY, frozenset(), WAITS)
    yield from council.decide(with_houses(picture((), others=assassins()), HIS_GRANARY))
    # they wait out at her farms
    yield from army.Council().decide(with_farms(picture((), others=assassins())))
    # her host sets out, meets his men, tears down what stands outside, and goes at his lord
    for more in ({"out": False}, {"foe": True}, {}, {"lord": True}):
        council, seen = her_host(**more)
        yield from council.decide(seen)
    # her slaves: on their way to a house nobody guards, at it, and where they gather because somebody does
    council, orders = set_off(picture(others=slaves()), HIS_GRANARY)
    yield from orders
    beside_it = picture(others=arrived(council), tick=EARLY + 2000)
    yield from council.decide(with_houses(beside_it, HIS_GRANARY))
    x, y = HIS_GRANARY[-1]
    sides = [(x - 6, y + 2), (x + 10, y + 2), (x + 2, y - 6)]
    guards = [unit(970 + i, NEAREST, ARCHER, at) for i, at in enumerate(sides)]
    yield from set_off(picture(others=slaves() + guards), HIS_GRANARY)[1]
    # her assassins: they set off, fight, tear down, leave his castle, and wait
    there, near = off(KEEPS[NEAREST], 22), off(KEEPS[NEAREST], 10)
    guard = unit(960, NEAREST, MONK, off(KEEPS[NEAREST], 20))
    bowman = unit(961, NEAREST, ARCHER, KEEPS[NEAREST])
    for council, seen, theirs in (
        (army.Council(), picture((), others=assassins()), (HIS_GRANARY, HIS_MARKET)),
        (striking(), picture((), others=assassins(at=there) + [guard]), (HIS_GRANARY,)),
        (striking(), picture((), others=assassins(at=(272, 166))), (HIS_GRANARY,)),
        (striking(), picture((), others=assassins(at=near) + [bowman]), ()),
        (striking(), picture((), others=assassins(at=there)), ()),
        (
            razing(HIS_GRANARY, (279, 165)),
            picture((), others=assassins(at=(279, 165))),
            (HIS_GRANARY,),
        ),
    ):
        yield from council.decide(with_houses(seen, *theirs))
    # and slaves who were never sent at an enemy before they are told to walk
    council = army.Council()
    seen = dict(with_houses(picture((), others=slaves()), HIS_GRANARY), unsent=SLAVES)
    walk = council._order(seen, "raid", "move", STAGE, "raid_gathers", NEAREST)
    for units, order in council._sent_out(seen, [(SLAVES, walk)]):
        yield dict(order, units=units)
    # one of them has come to his last tile out of sight, another one is still on his way there
    council, both = striking(), (HIS_GRANARY, HIS_MARKET)
    list(council.decide(with_houses(picture((), others=assassins(at=there)), *both)))
    first, *rest = sorted(council.strikes.entry)
    del council.strikes.path[first][:-1]
    ready = assassins(council.strikes.path[first][-1], [first])
    ready += assassins(there, [nr for nr in ASSASSINS if nr != first])
    yield from council.decide(with_houses(picture((), others=ready, tick=EARLY + 30), *both))
    # slaves of an enemy at her buildings
    seen = picture(others=[unit(990, 4, SLAVE, FAR_FARM)])
    yield from army.Council().decide(dict(seen, estate=[FAR_FARM]))
    # fighters of an enemy at her buildings away from her keep
    yield from army.Council().decide(raided_far_out(MEN)[0])
    # assassins nobody sees at one of them
    yield from army.Council().decide(torn_down_unseen(MEN))
    # the swordsmen beside her own lord
    yield from army.Council().decide(by_her_lord())
    # and her assassins at his lord, where all of them have gathered
    council, seen = storming()
    yield from council.decide(seen)
    yield from council.decide(
        dict(seen, tick=seen["tick"] + 40)
    )  # some had a step to go to their own tile
    # and at one of his soldiers who stands far from him
    yield from hunting()
    # her slaves at the moat of her ring
    yield from army.Council().decide(dict(picture(others=slaves()), moat=moat(6)))
    # her shooters in a ring around her keep
    yield from army.Council().decide(ringed())
    # and those who go along with a strike at houses
    yield from covering()[1]
    # her mounted archers at an enemy's workers
    yield from harrying()[1]
    # and those who open the castle of an enemy for her assassins
    yield from behind_slaves()[1]


BEHIND_WATER = Ground(
    (120, 120), (350, 290), moats={(x, y) for x in (200, 201) for y in range(120, 291)}
)
MONTH = 800


def behind_slaves():
    """(her council, its orders) while her slaves open the castle of the nearest enemy, that lies behind water, for sixteen of
    her assassins: as they set off, and when all of them stand where they were to wait for each other."""
    council, men, spades = army.Council(), list(range(201, 217)), list(range(301, 321))
    at, orders = dict.fromkeys(men + spades, HOME), []
    for tick in (EARLY, EARLY + MONTH, EARLY + MONTH + 40, EARLY + MONTH + 80):
        others = [unit(nr, HERS, army.ASSASSIN, at[nr]) for nr in men]
        others += [unit(nr, HERS, SLAVE, at[nr]) for nr in spades]
        s = picture((), others=[*others, THE_LORD], tick=tick)
        s = dict(s, houses={}, stake=9000, fills=True, idle=men + spades)
        s = dict(s, spades=council.spades(s))
        orders += council.decide(dict(s, scene=BEHIND_WATER.looks(s)))
        ((squad,), (crew,)) = council.strikes.squads, council.strikes.sappers.values()
        at = dict.fromkeys(men, squad.gather) | dict.fromkeys(spades, crew.gather)
    return council, orders


def test_her_host_sets_out_together_and_nobody_of_it_guards_her_keep_meanwhile():
    council, seen = her_host(out=False)
    told = by_reason(council.decide(seen))
    assert sorted(told["host_gathers"]["units"]) == HOST
    assert not set(HOST) & set(told.get("guard_home", {"units": ()})["units"])
    assert council.host.out == set(HOST) and council.mode == "strike"


def test_host_planning_starts_at_the_tile_beside_the_keep(monkeypatch):
    council, seen = her_host(out=False)
    starts = []
    monkeypatch.setattr(council.host, "wants", lambda s, *_: starts.append(s.get("gathers")))
    assert council.wants_host(seen, {}) is None
    assert starts == [army.beside(seen["home"])]


def test_her_host_stays_when_her_keep_would_not_hold_without_it(monkeypatch):
    council, seen = her_host(out=False)
    monkeypatch.setattr(council, "_holds", lambda _s, _units: False)
    assert "host_gathers" not in by_reason(council.decide(seen)) and not council.host.out


def test_swordsmen_who_go_with_the_host_do_not_count_as_staying_at_her_keep():
    council, seen = her_host(out=False)
    seen["approaching_kinds"] = {NEAREST: {SWORDSMAN: 10}}  # source: made up for this test
    assert council._holds(seen, []) and not council._holds(seen, HOST)
    assert "host_gathers" not in by_reason(council.decide(seen)) and not council.host.out
    assert council.host.stay > 0, "more of them have to come, who stay"


def test_her_host_goes_on_while_somebody_comes_whom_the_others_beat(monkeypatch):
    for holds in (True, False):
        council, seen = her_host()
        monkeypatch.setattr(council, "_needed", lambda _s: True)
        monkeypatch.setattr(council, "_holds", lambda _s, _units, holds=holds: holds)
        assert ("host_razes" in by_reason(council.decide(seen))) is holds


def test_who_is_out_with_her_host_hears_no_other_order_when_somebody_stands_at_her_keep(
    monkeypatch,
):
    council, seen = her_host(home=True)
    foe, guard = raider(702), 980
    seen["hostile"][702], seen["hostile_kinds"][702] = (foe["x"], foe["y"]), foe["type"]
    seen["threats"] = {**seen["threats"], HERS: [foe]}
    seen["positions"][guard], seen["kinds"][guard] = HOME, SWORDSMAN
    seen["army"] = dict(seen["army"], melee=[*seen["army"]["melee"], guard])
    monkeypatch.setattr(council, "_holds", lambda _s, _units: True)
    told = [nr for order in council.decide(seen) for nr in order["units"]]
    assert council.host.out == set(HOST) <= set(told) and guard in told
    assert len(told) == len(set(told))


def growing(first, pays, **more):
    """A picture in which her host lacks men beside a strike that lacks some, too."""
    lacks = NEAREST, [(SWORDSMAN, 7, 12), (ARCHER, 2, 4)], first, pays
    return dict(castle(**more), host=lacks, strike=(NEAREST, 20, "lord"))


@pytest.mark.parametrize("first", [True, False])
def test_who_brings_more_is_raised_first_the_host_or_the_strike(first):
    found = [
        need for need in army.needs(growing(first, True)) if need["purpose"] in ("host", "strike")
    ]
    names = [need["purpose"] for need in found]
    assert names == (["host", "host", "strike"] if first else ["strike", "host", "host"])
    host = next(need for need in found if need["purpose"] == "host")
    assert (host["unit_type"], host["missing"], host["size"], host["against"]) == (
        SWORDSMAN,
        7,
        12,
        NEAREST,
    )


def test_her_council_weighs_the_host_against_the_strike_and_against_work(monkeypatch):
    council, seen = her_host(out=False)
    seen["means"] = {"gold": 9000, "income": 0.0, "fire": 20, "arrivals": 50, "stands": 0}
    plan = army.host.Plan(
        NEAREST, {SWORDSMAN: 15}, gain=3000.0, work=1000.0
    )  # source: made up for this test
    asked = []

    def wants(_s, have, *_more):
        asked.append(dict(have))
        council.host.plan = plan
        return plan

    monkeypatch.setattr(council.host, "wants", wants)
    monkeypatch.setattr(council.strikes, "plan", lambda _s: WAITS)
    found = {}
    for fights, works in ((0.0, 0.0), (99.0, 0.0), (0.0, 99.0)):
        monkeypatch.setattr(council.strikes, "_fights", lambda _s, _plan, fights=fights: fights)
        monkeypatch.setattr(council.strikes, "_works", lambda _s, _price, works=works: works)
        found[fights, works] = council.wants_host(seen, {SWORDSMAN: 1})
    lacks = [(SWORDSMAN, 2, 15)]  # twelve at home, one on his way
    assert found == {
        (0.0, 0.0): (NEAREST, lacks, True, True),
        (99.0, 0.0): (NEAREST, lacks, False, True),
        (0.0, 99.0): (NEAREST, lacks, True, False),
    }
    # who stands beside her lord is not of the host, and with nobody missing there is nothing to want
    council.by_lord = set(HOST[:5])
    assert council.wants_host(seen, {})[1] == [(SWORDSMAN, 8, 15)] and asked[-1][SWORDSMAN] == 7
    council.by_lord = set()
    assert council.wants_host(seen, {SWORDSMAN: 3}) is None


def test_the_host_leaves_her_castle_what_work_brings_more_with():
    for pays in (True, False):
        s = growing(True, pays, gold=5000, idle=6)
        s.update(castle_gold=1000, builds_for=4)
        need = next(need for need in army.needs(s) if need["purpose"] == "host")
        assert army.kept_from(s, need) == army.GOLD_RESERVE + (0 if pays else 1000)
        assert army.may_take(s, need) == (6 if pays else 2)


def test_every_order_tells_its_reason_and_the_numbers_it_rests_on():
    told = [order["because"] for order in every_kind_of_order()]
    # one of them her starter gives (run.py, off_the_moat)
    assert {because.pop("reason") for because in told} == set(army.REASONS) - {
        "clears_moat",
        "clears_site",
    }
    assert all(type(number) is int for because in told for number in because.values())


def stopped(units, at, idle, **more):
    """A picture in which the units named `idle` stand with nothing to do."""
    return dict(picture(units, at=at, **more), idle=list(idle))


def test_a_unit_that_stands_short_of_the_tile_it_was_sent_to_gets_its_order_again():
    # measured 24.12.2026 (team probe 4): monks stood where a fight on their way had ended, and never walked on
    trouble, there = [raider(701 + i, ALLY, 5 + i) for i in range(4)], army.beside(KEEPS[ALLY])
    council = on_guard(MEN)
    council.decide(picture(MEN, others=trouble))
    gone = list(council.helpers["units"])
    assert len(gone) == 3
    half_way = tuple((a + b) // 2 for a, b in zip(HOME, there, strict=True))

    def seen(idle, tick):
        s = stopped(MEN, HOME, idle, tick=tick, others=trouble)
        s["positions"].update(dict.fromkeys(gone, half_way))
        return s

    assert council.decide(seen([], EARLY + 100)) == []  # on their way: nothing
    assert short(council.decide(seen(gone[:2], EARLY + 200))) == [("move", gone[:2], there)]
    # at the same tile again: the order did not move them, it is not given a third time
    assert council.decide(seen(gone[:2], EARLY + 200)) == []


def test_a_unit_that_stands_at_its_tile_is_left_alone():
    council = on_guard()
    assert council.decide(stopped([101, 102, 103], FRONT, [101, 102, 103])) == []
    near = off(FRONT, army.ARRIVED)
    assert council.decide(stopped([101, 102, 103], near, [101, 102, 103])) == []


def test_a_guard_led_away_from_her_keep_is_sent_back_and_one_who_stands_around_it_is_left_alone():
    # the second checker's P6 (team probe 13, place 2): the game moved her gathered men off their tile again and
    # again, and she sent single men back up to eight times
    council = on_guard()
    near = off(FRONT, army.ARRIVED + 5)
    assert council.decide(stopped([101, 102, 103], near, [102])) == []
    away = off(HOME, army.HOME_RADIUS + 5)
    assert short(council.decide(stopped([101, 102, 103], away, [102]))) == [("guard", [102], FRONT)]


def test_a_unit_that_stands_while_its_target_lives_is_sent_at_it_again_once_per_tile():
    council = on_guard()
    danger = [raider(701)]
    council.decide(picture(others=danger))
    moved = off(HOME, 3)
    again = council.decide(stopped([101, 102, 103], moved, [101], others=danger))
    assert short(again) == [("attack", [101], 701)]
    assert council.decide(stopped([101, 102, 103], moved, [101], others=danger)) == []


# --- an enemy her men cannot get at (the checker's finding R6, 24.12.2026) ---

AT_HOME = [101, 102, 103]


@all_go
def test_an_enemy_her_men_cannot_get_at_goes_out_of_her_reckoning_and_they_take_the_next_one():
    # measured 24.12.2026 (team probe 3): the game takes an attack on an archer on a tower, and nothing happens. Such
    # a prey pinned all her melee units for the rest of the match
    council = on_guard()
    danger = [raider(701, tiles=4), raider(702, tiles=9)]
    council.decide(picture(others=danger))  # 101 and 103 at 701, 102 at 702 - from where they stand
    gone_out = EARLY + army.QUEUE_STEP
    stuck = [
        101,
        103,
    ]  # the two who were sent at 701 stand where they stood; 102 is on his way to 702
    early = stopped(AT_HOME, HOME, stuck, tick=gone_out - 1, others=danger)
    assert council.decide(early) == []  # the bridge may still hold the order
    still = stopped(AT_HOME, HOME, stuck, tick=gone_out, others=danger)
    assert short(council.decide(still)) == [("attack", stuck, 702)]
    assert council.mode == "defend" and 701 in council.out_of_reach


@all_go
def test_an_order_far_back_in_the_bridges_queue_is_given_the_time_the_orders_before_it_may_take():
    council = on_guard()
    danger = [raider(701, tiles=4), raider(702, tiles=9)]
    council.decide(picture(others=danger))
    council.queued(701, 3)  # two orders go out before it
    stuck = [101, 103]  # the two sent at 701; 102 is on his way to 702
    after_one = stopped(AT_HOME, HOME, stuck, tick=EARLY + army.QUEUE_STEP, others=danger)
    assert council.decide(after_one) == []
    after_three = stopped(AT_HOME, HOME, stuck, tick=EARLY + 3 * army.QUEUE_STEP, others=danger)
    assert short(council.decide(after_three)) == [("attack", stuck, 702)]


@pytest.mark.parametrize(
    "at, idle",
    [
        (HOME, [101, 102]),  # one of them fights or walks
        (off(HOME, 2), AT_HOME),  # they have moved since the order: it was taken
    ],
)
def test_while_one_of_her_men_moves_or_fights_the_enemy_stays_her_prey(at, idle):
    council = on_guard()
    danger = [raider(701, tiles=4), raider(702, tiles=9)]
    council.decide(picture(others=danger))
    later = stopped(AT_HOME, at, idle, tick=EARLY + 5 * army.QUEUE_STEP, others=danger)
    orders = council.decide(later)
    # the two at him stay at him: nobody of them is sent at the other one
    assert not [o for o in short(orders) if o[-1] == 702 and set(o[1]) & {101, 103}]
    assert council.prey == {HERS: 701} and council.marks[101] == council.marks[103] == 701


@all_go
def test_an_enemy_who_went_away_and_comes_back_is_a_threat_again():
    council = on_guard()
    danger = [raider(701)]
    council.decide(picture(others=danger))
    out_of_reach = stopped(AT_HOME, HOME, AT_HOME, tick=EARLY + army.QUEUE_STEP, others=danger)
    assert short(council.decide(out_of_reach)) == [("guard", AT_HOME, FRONT)]
    assert council.decide(picture(tick=EARLY + 100, others=danger)) == []  # he still stands there
    council.decide(picture(tick=EARLY + 200))  # gone
    back = council.decide(picture(tick=EARLY + 300, others=danger))
    assert short(back) == [("attack", AT_HOME, 701)]


# --- her slaves: which houses are worth it is tested in tests/test_brain_raid.py ---

SLAVES = [61, 62, 63, 64, 65, 66]
GRANARY, MARKET = 19, 26
HIS_GRANARY = (45, NEAREST, GRANARY, (280, 160))  # number, owner, type, corner of a house
MEADOW = Ground((120, 120), (350, 290))  # all of the four keeps but the human's lie on it


HIS_MARKET = (46, NEAREST, MARKET, (280, 169))
ASSASSINS = [71, 72, 73, 74, 75, 76]


def assassins(at=HOME, units=ASSASSINS):
    return [unit(nr, HERS, army.ASSASSIN, at) for nr in units]


WAITS = army.strike.aims.Plan(
    None, army.strike.aims.Aim(NEAREST, "lord", 10, 900.0, 1500.0, waits=0.0), 10, 0.5
)  # better to wait at her keep until ten of them are there: she can raise them at once


def striking(units=ASSASSINS):
    """A council whose assassins are at work in the castle of the nearest enemy."""
    council = army.Council()
    council.strikes.begun = True
    council.strikes.squads = [
        army.strike.Squad(units, NEAREST, [off(KEEPS[NEAREST], 30)], EARLY, inside=True)
    ]
    return council


def storming():
    """A council whose assassins have gathered out of sight before the lord of the nearest enemy, and her picture of it. With all
    she has herself at stake he is worth more to her than his granary."""
    men = list(range(201, 217))
    council, at = striking(men), off(KEEPS[NEAREST], 30)
    for tick in (EARLY, EARLY + 40):
        seen = picture((), others=[*assassins(at, men), THE_LORD], tick=tick)
        seen = with_houses(dict(seen, stake=5000), HIS_GRANARY)
        if tick == EARLY:
            council.decide(seen)
            at = council.strikes.path[men[0]][-1]
    return council, seen


def hunting():
    """The orders to her assassins who stand out of sight, and a spearman of the nearest enemy stands far from his lord."""
    council, at = striking(), off(KEEPS[NEAREST], 30)
    stray = unit(962, NEAREST, SPEARMAN, (at[0], at[1] + 24))
    for tick in (EARLY, EARLY + 40, EARLY + 80):
        seen = picture((), others=[*assassins(at), THE_LORD, stray], tick=tick)
        yield from council.decide(with_houses(seen))
        at = council.strikes.path[ASSASSINS[0]][-1]


def razing(theirs, at):
    """A council whose assassins have come to a house of the nearest enemy, to this tile beside it."""
    council, house = striking(), army.raid.House(*theirs)
    strikes = council.strikes
    strikes.squads[0].wave = "works"
    strikes.house, strikes.razes = {house.number: house}, set(ASSASSINS)
    for nr in ASSASSINS:
        strikes.goal[nr], strikes.path[nr] = ("house", house.number), [at]
        strikes.tiles[nr], strikes.back[nr] = [at], []
    return council


def slaves(at=HOME, units=SLAVES):
    return [unit(nr, HERS, SLAVE, at) for nr in units]


def moat(men, kept=0, tiles=8):
    """A moat worth so many men, while a raid waits for `kept` of those at home. Two of them dig at each of its tiles, and nobody
    where somebody digs already."""
    ditch = [(HOME[0] + 12 + i, HOME[1]) for i in range(tiles)]

    def spades(idle, busy):
        free = iter([tile for tile in ditch if tile not in busy])
        pairs = [sorted(idle)[i : i + 2] for i in range(0, len(idle), 2)]
        return {tile: pair for pair, tile in zip(pairs, free, strict=False)}

    return army.Moat(men, kept, spades)


def at_the_moat(orders):
    """[(units, tile)] of the orders to dig."""
    digging = [o for o in orders if o["mode"] == "dig"]
    assert {o["verb"] for o in digging} <= {"dig"}
    assert {o["because"]["reason"] for o in digging} <= {"digs_moat"}
    return [(o["units"], o["to"]) for o in digging]


def with_slaves(**more):
    """Her slaves at home on the map of ways, and what there is to dig (`moat`)."""
    return dict(with_houses(picture(others=slaves())), **more)


def digging(orders, seen):
    """The picture after it: those who dig are at their tiles and no longer at ease."""
    s = dict(seen, tick=seen["tick"] + 40, positions=dict(seen["positions"]), goes={})
    for units, tile in at_the_moat(orders):
        s["positions"].update(dict.fromkeys(units, tile))
        s["goes"].update(dict.fromkeys(units, tile))
    s["at_ease"] = set(SLAVES) - set(s["goes"])
    return s


def test_her_slaves_dig_the_moat_and_who_is_done_hears_his_next_tile():
    council, seen = army.Council(), with_slaves(moat=moat(6))
    orders = council.decide(seen)
    first = [((HOME[0] + 12 + i, HOME[1]), SLAVES[2 * i : 2 * i + 2]) for i in range(3)]
    assert at_the_moat(orders) == [(units, tile) for tile, units in first]
    assert council.mode == "dig" and council.trouble == []
    seen = digging(orders, seen)
    assert council.decide(seen) == []  # at work: nothing to say
    done = dict(seen, tick=seen["tick"] + 40, at_ease={63})
    assert at_the_moat(council.decide(done)) == [([63], (HOME[0] + 15, HOME[1]))]


def test_a_raid_that_waits_for_her_slaves_comes_before_the_moat():
    council, seen = army.Council(), with_slaves()
    orders = council.decide(dict(seen, moat=moat(6, kept=4)))
    assert at_the_moat(orders) == [([61, 62], (HOME[0] + 12, HOME[1]))]
    assert ("guard", SLAVES[2:], FRONT) in short(orders)
    # now it waits for five: only the first of the two goes on digging
    seen = dict(digging(orders, seen), moat=moat(6, kept=5))
    assert short(council.decide(seen)) == [("guard", [62], FRONT)]
    assert council.diggers == {61}
    assert at_the_moat(army.Council().decide(with_slaves(moat=moat(6, 6)))) == []


def test_no_more_of_them_dig_than_the_moat_is_worth():
    seen = with_slaves(moat=moat(3))
    council = army.Council()
    assert [units for units, _tile in at_the_moat(council.decide(seen))] == [[61, 62], [63]]
    council.decide(dict(seen, moat=moat(1), tick=EARLY + 40))
    assert council.diggers == {61}


def test_who_digs_leaves_before_an_enemy_and_nobody_new_sets_out_while_one_stands_at_her_keep():
    council, seen = army.Council(), with_slaves(moat=moat(4))
    seen = digging(council.decide(seen), seen)
    # an enemy near the second tile of the ditch, not near the first, and nowhere near her keep
    seen["hostile"] = {701: off(HOME, 13 + army.CLASH)}
    orders = council.decide(seen)
    # two who had nothing to do take the place of the two who leave
    assert ("guard", [63, 64], FRONT) in short(orders)
    assert council.diggers == {61, 62, 65, 66}
    foe = raider(701, tiles=-30)
    at_her_keep = picture(others=[*slaves(), foe])
    assert at_her_keep["threats"][HERS]
    seen = dict(with_houses(at_her_keep), moat=moat(4))
    assert at_the_moat(army.Council().decide(seen)) == []


def test_who_keeps_watch_far_from_her_keep_digs_when_nobody_is_at_home():
    """Probe 2 of 31.12.2026: three tiles of her ring were missing, and everybody who can dig stood at her farms."""
    away = [off(HOME, army.raid.WAITING + 10 * i) for i in range(1, 1 + len(SLAVES))]
    watching = [unit(nr, HERS, SLAVE, at) for nr, at in zip(SLAVES, away, strict=True)]
    ditch = moat(2)._replace(
        far=lambda tile: -tile[0]
    )  # the nearest to it stands farthest to the right
    seen = dict(with_houses(picture(others=watching)), moat=ditch)
    council = army.Council()
    council.decide(seen)
    nearest = sorted(SLAVES, key=lambda nr: -seen["positions"][nr][0])[:2]
    assert council.diggers == set(nearest)
    # with somebody at her keep the others stay where they are
    watching[0] = unit(SLAVES[0], HERS, SLAVE, HOME)
    council = army.Council()
    council.decide(dict(with_houses(picture(others=watching)), moat=ditch._replace(men=1)))
    assert council.diggers == {SLAVES[0]}


def test_without_a_moat_her_slaves_go_home_again():
    council, seen = army.Council(), with_slaves(moat=moat(6))
    seen = digging(council.decide(seen), seen)
    orders = council.decide(dict(seen, moat=None))
    assert ("guard", SLAVES, FRONT) in short(orders) and council.diggers == set()


def test_who_opens_a_castle_goes_on_no_raid_and_does_not_dig():
    council, orders = behind_slaves()
    (crew,) = council.strikes.sappers.values()
    told = [o for o in orders if set(o["units"]) & set(crew.units)]
    assert {o["mode"] for o in told} == {"strike"} and told[-1]["verb"] == "fill"
    assert told[-1]["to"] == crew.lane.stages[0].order and told[-1]["because"]["place"] == NEAREST
    s = with_houses(picture((), others=slaves(units=crew.units)), HIS_GRANARY, HIS_MARKET)
    rest = council.without_diggers(s)["army"]["raiders"]
    assert len(crew.units) >= 12 and not set(rest) & set(crew.units)


def test_slaves_at_home_without_a_raid_or_a_ditch_can_open_a_castle():
    council, s = army.Council(), with_slaves()
    assert council.spades(s) == SLAVES
    council.diggers, council.raids.goals, council.raids.out = {61}, {62: 45}, {63}
    s["positions"][64] = off(HOME, army.raid.WAITING + 5)
    assert council.spades(s) == [65, 66]
    assert council.spades(dict(s, blind=True)) == council.spades(dict(s, home=None)) == []


def test_slaves_the_next_strike_takes_wait_for_it_with_her_assassins():
    aims, council = army.strike.aims, army.Council()
    later = aims.Aim(NEAREST, "lord", 6, 900.0, 1500.0, slaves=9)
    plan = aims.Plan(None, later, 0, 0.5, 9)
    council.strikes.plan, council.strikes.planned = lambda _s: plan, (EARLY, frozenset(), plan)
    seen = with_houses(picture((), others=assassins() + slaves()), HIS_GRANARY, HIS_MARKET)
    orders = []
    for tick in range(EARLY, EARLY + 400, 40):
        orders += council.decide(dict(seen, tick=tick, spades=council.spades(seen)))
    # no raid takes them away meanwhile, and nobody tells them twice
    assert not council.raids.goals and council.strikes.spades == SLAVES
    assert [(o["verb"], sorted(o["units"]), o["because"]["reason"]) for o in orders[:1]] == [
        ("guard", sorted(ASSASSINS + SLAVES), "gather_for_strike")
    ]
    assert not [o for o in orders[1:] if set(o["units"]) & set(SLAVES)]


def test_who_has_gone_to_a_moat_has_not_fallen_on_a_raid():
    council, seen = army.Council(), with_slaves(moat=moat(4))
    council.decide(dict(seen, moat=None))
    council.decide(dict(seen, tick=EARLY + 40))
    council.decide(dict(seen, tick=EARLY + 80))
    assert council.diggers == set(SLAVES[:4]) and council.raids.tally["lost"] == 0
    gone = dict(seen, tick=EARLY + 120, army=dict(seen["army"], raiders=SLAVES[:5]))
    council.decide(gone)
    assert council.raids.tally["lost"] == 1


def test_who_has_gone_to_open_a_castle_has_not_fallen_on_a_raid_either():
    council, seen = army.Council(), with_slaves()
    council.decide(seen)
    council.decide(dict(seen, tick=EARLY + 40))
    council.strikes.decide = lambda _s: []
    council.strikes.sappers[1] = types.SimpleNamespace(units=SLAVES[:4], ground=None)
    council.decide(dict(seen, tick=EARLY + 80))
    assert council.raids.tally["lost"] == 0
    gone = dict(seen, tick=EARLY + 120, army=dict(seen["army"], raiders=SLAVES[:5]))
    council.decide(gone)
    assert council.raids.tally["lost"] == 1


def test_slaves_who_are_done_with_his_moat_go_on_as_a_raid_does():
    council, s = army.Council(), with_houses(with_slaves(), HIS_GRANARY)
    council.decide(s)
    s = dict(s, tick=EARLY + 40, positions=s["positions"] | dict.fromkeys(SLAVES, (262, 150)))

    def done(_s):
        council.strikes.freed = SLAVES[:3]
        return []

    council.strikes.decide = done
    orders = council.decide(s)
    # in the middle of his castle they go at a house of his, and nobody calls them home
    assert council.raids.out == set(SLAVES[:3])
    assert {nr for o in orders if o["mode"] == "raid" for nr in o["units"]} == set(SLAVES[:3])


def test_who_did_not_hear_that_he_is_to_fill_in_a_moat_is_told_once_more():
    council, s, water = army.Council(), with_slaves(), (230, 200)
    s["at_ease"] = set(SLAVES[:2])  # the others are at it
    assert not council._lost(s, 61, "fill", water)
    council.told[61] = council.told[63] = [council.pictures - army.UNHEARD, None, 0]
    assert council._lost(s, 61, "fill", water) and not council._lost(s, 63, "fill", water)


def test_a_slave_at_a_moat_goes_on_no_raid():
    council = army.Council()
    seen = with_houses(with_slaves(moat=moat(6)), HIS_GRANARY, HIS_MARKET)
    for tick in range(EARLY, EARLY + 400, 40):
        council.decide(dict(seen, tick=tick))
    assert council.diggers == set(SLAVES) and not council.raids.goals


def test_who_did_not_hear_that_he_is_to_dig_is_told_once_more():
    council, seen = army.Council(), with_slaves(moat=moat(6))
    said = at_the_moat(council.decide(seen))
    again = [
        at_the_moat(council.decide(dict(seen, tick=EARLY + 40 * n)))
        for n in range(1, army.UNHEARD + 1)
    ]
    assert again == [[]] * (army.UNHEARD - 1) + [said]


def with_houses(seen, *theirs):
    """The picture with these houses of her enemies on it and open ground around them, as her starter fills them in."""
    s = dict(seen, houses={row[0]: army.raid.House(*row) for row in theirs})
    return dict(s, scene=MEADOW.looks(s))


def burning(orders):
    return [o for o in short(orders) if o[0] == "burn"]


def on_raid(orders):
    return short(o for o in orders if o["mode"] == "raid")


def set_off(seen, *theirs):
    """Her council and what it orders at the look at which her slaves set off: for some looks before that it reckons."""
    council, s = army.Council(), with_houses(seen, *theirs)
    for _look in range(10):
        orders = council.decide(s)
        if council.raids.goals:
            return council, orders
    raise AssertionError("they do not set off")


def arrived(council):
    """Her slaves once each has come by his stations to the last one, beside his house."""
    for stations in council.raids.path.values():
        del stations[:-1]
    return [unit(nr, HERS, SLAVE, stations[0]) for nr, stations in council.raids.path.items()]


def test_her_slaves_gather_beside_her_keep_while_no_raid_is_worth_it():
    # the second checker's P7: they had no order and no purpose at all
    orders = army.Council().decide(with_houses(picture(others=slaves())))
    mine = [o for o in orders if set(o["units"]) & set(SLAVES)]
    assert [(o["verb"], o["units"], o["at"], o["because"]["reason"]) for o in mine] == [
        ("guard", SLAVES, FRONT, "guard_home")
    ]


def test_six_slaves_go_one_way_together_and_each_house_gets_some_of_them():
    # a critique of 25.12.2026: she did not see which goals were taken already, and all of them went at one house
    seen = picture(others=slaves())
    council, orders = set_off(seen, HIS_GRANARY, HIS_MARKET)
    raids = council.raids
    assert set(raids.goals.values()) == {45, 46}
    ((verb, units, to),) = on_raid(orders)
    assert (verb, units) == ("move", SLAVES) and to == raids.path[61][0]
    because = next(o for o in orders if o["mode"] == "raid")["because"]
    assert (because["reason"], because["place"]) == ("raid_covers", NEAREST)
    # the order is given once
    assert on_raid(council.decide(with_houses(seen, HIS_GRANARY, HIS_MARKET))) == []
    # and beside their houses each of them hears his own
    seen = picture(others=arrived(council), tick=EARLY + 1300)
    orders = council.decide(with_houses(seen, HIS_GRANARY, HIS_MARKET))
    groups = [(n, [nr for nr in SLAVES if raids.goals[nr] == n]) for n in (45, 46)]
    assert sorted(on_raid(orders)) == sorted(("burn", units, n) for n, units in groups)
    assert {o["because"]["reason"] for o in orders if o["mode"] == "raid"} == {"raid_pays"}


# --- orders the game does not carry out, and the one that has to come first ---


def of_a_strike(orders):
    return [
        (o["verb"], o["units"], o["because"]["reason"]) for o in orders if o["mode"] == "strike"
    ]


def test_who_is_sent_at_a_house_at_once_needs_no_other_order_first():
    near = (279, 171)
    council = razing(HIS_MARKET, near)
    seen = with_houses(picture(others=assassins(at=near)), HIS_GRANARY, HIS_MARKET)
    orders = council.decide(dict(seen, unsent=ASSASSINS))
    assert of_a_strike(orders) == [("raze", ASSASSINS, "strike_house")]


def test_an_assassin_who_was_never_sent_at_an_enemy_is_told_to_run():
    # he runs, 12 ticks for a tile, until he has been sent at an enemy or a house once; after that he takes 16
    seen = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET)
    orders = army.Council().decide(dict(seen, unsent=ASSASSINS))
    assert of_a_strike(orders) == [("move", ASSASSINS, "strike_gathers")]
    assert {o["mode"] for o in orders if o.get("runs")} == {"strike"}
    # those who have heard it already walk, on an order of their own
    orders = army.Council().decide(dict(seen, unsent=ASSASSINS[:3]))
    assert [(o["units"], o.get("runs", False)) for o in orders if o["mode"] == "strike"] == [
        (ASSASSINS[:3], True),
        (ASSASSINS[3:], False),
    ]


def test_her_quick_hand_learns_whom_a_running_man_is_to_strike_and_where_that_one_stands():
    council, at = army.Council(), (300, 120)
    council.given = {71: ("move", at), 72: ("move", (1, 1)), 73: ("attack", 900)}
    council.strikes.charges = {71: at, 72: at}
    council.strikes.goal = {71: ("lord", 900), 72: ("lord", 900)}
    # 72 has not got that order yet
    assert council.goals() == {71: ("attack", 900, True, at), 73: ("attack", 900, False, None)}


def test_her_quick_hand_learns_who_goes_to_a_tile_and_is_to_stay_with_the_others():
    council, at = army.Council(), (300, 120)
    council.given = {71: ("move", at), 72: ("guard", at), 73: ("attack", 900), 74: ("raze", 5)}
    council.given[101] = ("move", at)  # an archer: they stand better apart
    council.given[77] = ("move", at)  # he runs at a lord, and hears near him that he is to strike
    council.strikes.charges = {77: at}
    council.melee = (71, 72, 73, 74, 75, 76, 77)
    council.given[76] = ("move", at)
    # the game does not always take the tile they were sent to; and who guards at home may stand about
    council.told = {76: [0, (301, 120), 0], 71: [0, None, 0]}
    assert council.stays() == {71: at, 76: (301, 120)}


def test_who_fights_hand_to_hand_is_known_from_the_last_picture():
    council = on_guard()
    council.decide(picture([101, 102]))
    assert council.melee == (101, 102)


def test_an_assassin_who_stands_beside_the_tile_of_all_of_them_is_sent_onto_it():
    council = army.Council()
    seen = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET)
    (told,) = [o for o in council.decide(seen) if o["mode"] == "strike"]
    tile = tuple(told["to"])
    council.taken(ASSASSINS, tile)
    s = dict(seen, idle=[71, 72, 73], unsent=[])
    s["positions"] = seen["positions"] | {71: tile, 72: off(tile, 1)}
    aim = ("move", tile)
    assert 72 in council.strikes.out
    assert [council._stalled(s, nr, aim) for nr in (71, 72)] == [False, True]
    # somebody else may stand near it
    council.strikes.squads[0].units = [nr for nr in ASSASSINS if nr != 72]
    assert not council._stalled(s, 72, aim)


def test_who_was_never_sent_at_an_enemy_and_is_on_no_strike_is_sent_at_a_house_first():
    # in probe 14 (26.12.2026) the game led 43 assassins home from the tile where they were to wait for the others
    council, far_off = army.Council(), (47, NEAREST, 1, (300, 120))
    s = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET, far_off)
    s["unsent"] = ASSASSINS[:3]  # the others have heard it already
    walk = council._order(s, "strike", "move", STAGE, "strike_gathers", NEAREST)
    first, rest = council._sent_out(s, [(ASSASSINS, walk)])
    assert first[0] == ASSASSINS[:3] and rest == (ASSASSINS[3:], walk)
    corners = {row[0]: row[3] for row in (HIS_GRANARY, HIS_MARKET, far_off)}
    nearest = min(corners, key=lambda nr: army.distance(corners[nr], STAGE))
    assert (first[1]["verb"], first[1]["building"], first[1]["mode"]) == ("raze", nearest, "strike")
    assert first[1]["because"] == {**walk["because"], "reason": "sets_out"}


def test_as_long_as_the_game_has_not_heard_that_order_he_is_not_told_to_walk():
    council = army.Council()
    s = with_houses(picture(others=slaves()), HIS_GRANARY, HIS_MARKET)
    s["unsent"] = SLAVES
    walk = council._order(s, "raid", "move", STAGE, "raid_gathers", NEAREST)
    council._raid = lambda s: [(SLAVES, walk)]
    said = [council.decide(dict(s, tick=EARLY + 40 * n)) for n in range(2)]
    assert on_raid(said[0]) == [("burn", SLAVES, 45)] and on_raid(said[1]) == []
    # the two who are still in that state hear the same order again, the others go where their way leads
    orders = council.decide(dict(s, unsent=SLAVES[:2], tick=EARLY + 80))
    assert on_raid(orders) == [("burn", SLAVES[:2], 45), ("move", SLAVES[2:], STAGE)]


@pytest.mark.parametrize("theirs", [None, {}])
def test_without_a_house_to_send_him_at_he_is_told_to_walk(theirs):
    council = army.Council()
    walk = army.Council()._order(picture(), "strike", "move", STAGE, "strike_gathers", NEAREST)
    s = dict(picture(MEN), unsent=MEN, houses=theirs)
    assert council._sent_out(s, [(MEN, walk)]) == [(MEN, walk)]
    # the houses of another enemy are none, nor is his camp fire
    other = {nr: army.raid.House(nr, 4, 1, (200, 200)) for nr in (1, 2)}
    camp = {3: army.raid.House(3, NEAREST, army.raid.CAMP, (200, 200))}
    assert council._sent_out(dict(s, houses=other | camp), [(MEN, walk)]) == [(MEN, walk)]


def test_her_guard_at_home_is_not_sent_at_a_house_first():
    council, seen = army.Council(), with_houses(picture(MEN), HIS_GRANARY)
    orders = council.decide(dict(seen, unsent=MEN))
    assert ("guard", MEN, FRONT) in short(orders) and not [o for o in orders if o["verb"] == "raze"]


def test_a_slave_who_has_come_to_a_stop_is_sent_at_a_house_before_he_walks_on():
    # told to walk on he takes 16 ticks for a tile, sent at a house first 12 (heimweg_zustand.txt)
    council = army.Council()
    s = with_houses(picture(others=slaves()), HIS_GRANARY, HIS_MARKET)
    s["idle"] = SLAVES[:4]
    s["positions"].update({61: off(HOME, army.ARRIVED), 62: off(HOME, army.ARRIVED + 1)})
    near, far = (
        council._order(s, "raid", "move", tile, "raid_covers", NEAREST) for tile in (HOME, STAGE)
    )
    first, stay, walk = council._sent_out(s, [(SLAVES[:2], near), (SLAVES[2:], far)])
    # one order for all of them, wherever each of them goes: 61 is there already, 65 and 66 walk
    assert first[0] == [62, 63, 64] and first[1]["because"]["reason"] == "sets_out"
    assert (first[1]["verb"], first[1]["building"], first[1]["mode"]) == ("burn", 45, "raid")
    assert (stay, walk) == (([61], near), (SLAVES[4:], far))
    # an order at a house nobody can reach leaves them where they are: whoever had it and still stands there is told to walk
    council.given, council.stood = dict.fromkeys(SLAVES, ("burn", 45)), dict(s["positions"])
    council.stood[64] = off(HOME, 1)  # this one has come on a little and has stopped again
    council.told = {nr: [council.pictures - army.UNHEARD, None, 0] for nr in SLAVES}
    council.told[63][0] += 1  # and this one may still set off for the house
    again, walk = council._sent_out(s, [(SLAVES[1:], far)])
    assert again[0] == [63, 64] and walk == ([62, 65, 66], far)
    council.given[62] = ("move", STAGE)
    assert council._sent_out(s, [([62], far)])[0][1]["verb"] == "burn"
    # an assassin who stands walks as fast as ever
    s = dict(s, idle=ASSASSINS, positions=dict.fromkeys(ASSASSINS, HOME))
    s["army"] = dict(s["army"], raiders=[], melee=ASSASSINS)
    assert council._sent_out(s, [(ASSASSINS, far)]) == [(ASSASSINS, far)]


@pytest.mark.parametrize(
    ("left", "strolls", "runs"),
    [(army.SOON + 1, False, True), (army.SOON, False, False), (0, False, False), (60, True, False)],
)
def test_a_slave_who_strolls_or_is_about_to_stand_is_sent_at_a_house_first(left, strolls, runs):
    # five of six strolled all the way to his castle in probe 18 (27.12.2026): 16 ticks for a tile instead of 12
    council = army.Council()
    s = with_houses(picture(others=slaves()), HIS_GRANARY)
    s["goes"] = {61: off(s["positions"][61], left)}
    s["strolls"] = {61} if strolls else set()
    walk = council._order(s, "raid", "move", STAGE, "raid_gathers", NEAREST)
    (units, order), *_rest = council._sent_out(s, [([61], walk)])
    assert units == [61]
    assert (order["verb"], order["because"]["reason"]) == (
        ("move", "raid_gathers") if runs else ("burn", "sets_out")
    )
    # who has nowhere to go but where he is may stand
    near = council._order(s, "raid", "move", off(s["positions"][61], 3), "raid_gathers", NEAREST)
    assert council._sent_out(s, [([61], near)]) == [([61], near)]


def heard(council, seen, looks, since=0, **more):
    """Who of a strike hears an order at each of so many looks after the first one, or after the one `since`."""
    found = []
    for look in range(since + 1, since + looks + 1):
        orders = council.decide(dict(seen, tick=EARLY + 40 * look, **more))
        found.append([units for _verb, units, _why in of_a_strike(orders)])
    return found


def test_a_task_nobody_has_is_nothing_her_fighters_do():
    council = striking()
    council.decide(with_houses(picture((), others=assassins(), ranged=()), HIS_GRANARY))
    assert council.playing == {"strike"}


def test_who_has_fallen_is_forgotten():
    # the game gives the number of a dead man to the next one it raises
    council = army.Council()
    council.decide(with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET))
    fallen = ASSASSINS[0]
    assert all(fallen in notes for notes in (council.given, council.stood, council.told))
    left = [one for one in assassins() if one["nr"] != fallen]
    council.decide(with_houses(picture(others=left, tick=EARLY + 40), HIS_GRANARY, HIS_MARKET))
    assert not any(fallen in notes for notes in (council.given, council.stood, council.told))


def test_an_order_to_walk_the_game_did_not_carry_out_is_given_again_and_then_less_and_less_often():
    council = army.Council()
    seen = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET)
    (told,) = [o for o in council.decide(seen) if o["mode"] == "strike"]
    x, y = told["to"]
    # 71 walks somewhere else; the others go to the tile, or to one beside it
    goes = dict.fromkeys(ASSASSINS, (x, y)) | {71: HOME, 72: (x - army.TAKEN, y)}
    assert heard(council, seen, 7, goes=goes) == [[], [[71]], [], [], [], [[71]], []]


def test_an_order_that_did_not_reach_the_game_is_a_new_one_the_next_time():
    council = army.Council()
    seen = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET)
    (told,) = [o for o in council.decide(seen) if o["mode"] == "strike"]
    goes = dict.fromkeys(ASSASSINS, tuple(told["to"])) | {71: HOME}
    assert heard(council, seen, 2, goes=goes) == [[], [[71]]]
    council.forget([71])
    # at once, and then as soon again as any other one
    assert heard(council, seen, 3, since=2, goes=goes) == [[[71]], [], [[71]]]


def test_whoever_was_told_something_else_meanwhile_hears_the_new_order_again_as_soon_as_any_first_one():
    council = army.Council()
    seen = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET)
    (told,) = [o for o in council.decide(seen) if o["mode"] == "strike"]
    goes = dict.fromkeys(ASSASSINS, tuple(told["to"])) | {71: HOME}
    assert heard(council, seen, 2, goes=goes) == [[], [[71]]]
    council.given[71] = ("guard", HOME)
    assert heard(council, seen, 3, since=2, goes=goes) == [[[71]], [], [[71]]]


def test_an_order_is_carried_out_when_he_goes_to_the_tile_the_game_took_for_it():
    council = army.Council()
    seen = with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET)
    (told,) = [o for o in council.decide(seen) if o["mode"] == "strike"]
    taken = off(told["to"], 2 * army.TAKEN + 1)
    council.taken(ASSASSINS[1:] + [999], taken)  # 999 has fallen meanwhile
    goes = dict.fromkeys(ASSASSINS, taken)
    assert heard(council, seen, 3, goes=goes) == [[], [[71]], []]


def test_an_assassin_who_stands_idle_before_his_house_hears_his_order_again():
    near = (279, 171)
    council = razing(HIS_MARKET, near)
    seen = with_houses(picture(others=assassins(at=near)), HIS_MARKET)
    assert of_a_strike(council.decide(seen)) == [("raze", ASSASSINS, "strike_house")]
    # before he tries another side of it (strike.VAIN)
    assert heard(council, seen, 4, idle=[71]) == [[], [[71]], [], []]


def test_who_shoots_from_where_he_stands_has_heard_his_order_and_so_has_who_guards():
    council, s = army.Council(), dict(picture(), idle=ARCHERS, goes=dict.fromkeys(ARCHERS, STAGE))
    council.told = dict.fromkeys(ARCHERS + [101], [0, None, 0])
    council.pictures = 9
    archer = ARCHERS[0]
    assert not council._lost(s, archer, "attack", 701) and council._lost(s, archer, "move", HOME)
    assert not council._lost(s, archer, "guard", HOME)
    assert council._lost(dict(s, idle=[101]), 101, "attack", 701)
    # who has just been told, or never, has not lost anything
    council.told[101] = [8, None, 0]
    assert not council._lost(dict(s, idle=[101]), 101, "attack", 701)
    assert not council._lost(dict(s, idle=[102]), 102, "attack", 701)


def test_her_assassins_set_off_together_and_the_others_stay_on_guard():
    council = army.Council()
    seen = picture(others=assassins())
    orders = council.decide(with_houses(seen, HIS_GRANARY, HIS_MARKET))
    (strike,) = [o for o in orders if o["mode"] == "strike"]
    assert (strike["verb"], strike["units"]) == ("move", ASSASSINS)
    assert strike["because"]["reason"] == "strike_gathers" and strike["because"]["place"] == NEAREST
    assert ("guard", [101, 102, 103], FRONT) in short(orders) and council.mode == "strike"
    # given once, and again to one who stands on the way with nothing to do
    halfway = tuple((a + b) // 2 for a, b in zip(HOME, strike["to"], strict=True))
    half = picture(others=assassins(at=halfway), tick=EARLY + 200)
    assert not [
        o
        for o in council.decide(with_houses(half, HIS_GRANARY, HIS_MARKET))
        if o["mode"] == "strike"
    ]
    stands = dict(half, idle=[72], tick=EARLY + 200 + army.QUEUE_STEP)
    again = council.decide(with_houses(stands, HIS_GRANARY, HIS_MARKET))
    assert [o["units"] for o in again if o["mode"] == "strike"] == [[72]]


def test_without_raids_her_slaves_dig_and_go_home_as_always(monkeypatch):
    """What her slaves do beside their raids is her defence: switching the raids off takes nothing of it away."""
    make = army.Council.__init__
    monkeypatch.setattr(
        army.Council, "__init__", lambda self, learnt=None: make(self, learnt, army.SWITCHES)
    )
    test_her_slaves_dig_the_moat_and_who_is_done_hears_his_next_tile()
    test_without_a_moat_her_slaves_go_home_again()
    test_who_digs_leaves_before_an_enemy_and_nobody_new_sets_out_while_one_stands_at_her_keep()


def test_with_her_strikes_switched_off_her_assassins_guard_like_everybody_else():
    council = army.Council(without=army.SWITCHES)
    orders = council.decide(with_houses(picture(others=assassins()), HIS_GRANARY, HIS_MARKET))
    assert {order["mode"] for order in orders} == {"guard"}
    assert set(ASSASSINS) <= {nr for order in orders for nr in order["units"]}
    # who comes at her keep is met all the same
    fights = council.decide(picture(others=[*assassins(), raider(702)], tick=EARLY + 200))
    assert [order for order in fights if order["mode"] == "defend"]


@all_go
def test_those_who_wait_for_the_others_fight_an_enemy_at_her_keep():
    council = army.Council()
    council.strikes.plan, council.strikes.planned = lambda _s: WAITS, (EARLY, frozenset(), WAITS)
    seen = picture(others=[*assassins(), raider(702)])
    fights = council.decide(with_houses(seen, HIS_GRANARY, HIS_MARKET))
    assert set(ASSASSINS) <= {nr for o in fights if o["mode"] == "defend" for nr in o["units"]}


def test_who_is_on_a_strike_is_not_called_home():
    # hand test of 26.12.2026: her council called assassins home who had just torn a farm down
    council, there = striking(), assassins(at=(272, 166))
    orders = council.decide(with_houses(picture(MEN, others=there, tick=LATE), HIS_GRANARY))
    hers = [o for o in orders if set(o["units"]) & set(ASSASSINS)]
    assert sorted(nr for o in hers for nr in o["units"]) == ASSASSINS
    assert {o["mode"] for o in hers} == {"strike"}
    # nothing to do: they stay where they are, and hear it once
    alone = with_houses(picture(MEN, others=there, tick=LATE + 100))
    hers = [o for o in council.decide(alone) if set(o["units"]) & set(ASSASSINS)]
    assert [(o["verb"], o["to"]) for o in hers] == [("move", (272, 166))]
    later = with_houses(picture(MEN, others=there, tick=LATE + 200))
    assert not [
        o for o in council.decide(dict(later, idle=ASSASSINS)) if set(o["units"]) & set(ASSASSINS)
    ]


def test_an_assassin_who_stands_idle_at_his_house_hears_the_order_again():
    council = razing(HIS_GRANARY, (279, 165))
    seen = picture((), others=assassins(at=(272, 166)), tick=LATE)
    council.decide(with_houses(seen, HIS_GRANARY))
    there = picture((), others=assassins(at=(279, 165)), tick=LATE + 200)
    again = council.decide(dict(with_houses(there, HIS_GRANARY), idle=[71, 72]))
    assert [(o["verb"], o["units"]) for o in again if o["mode"] == "strike"] == [("raze", [71, 72])]


def test_a_guard_they_did_not_get_at_is_left_alone():
    council, there = striking(), assassins(at=(272, 166))
    guard = [unit(960, NEAREST, MONK, (268, 161))]
    seen = with_houses(picture((), others=there + guard, tick=LATE), HIS_GRANARY)
    assert [o["target"] for o in council.decide(seen) if o["verb"] == "attack"] == [960]
    council.out_of_reach = {960: (268, 161)}
    after = council.decide(dict(seen, tick=LATE + 30))
    assert not [o for o in after if o["verb"] == "attack"]


def test_a_house_that_burned_down_is_left_for_the_next_one_and_with_none_left_they_come_home():
    council = army.Council()
    other = (47, NEAREST, MARKET, (280, 230))
    at = (279, 162)
    council.raids.out = set(SLAVES)
    council.decide(with_houses(picture(others=slaves(at=at)), HIS_GRANARY))
    assert set(council.raids.goals.values()) == {45}
    council.decide(with_houses(picture(others=slaves(at=at), tick=EARLY + 1), other))
    assert council.raids.goals == dict.fromkeys(SLAVES, 47)
    home = council.decide(with_houses(picture(others=slaves(at=at), tick=EARLY + 2)))
    assert [o for o in short(home) if set(o[1]) & set(SLAVES)] == [("guard", SLAVES, FRONT)]


def test_without_the_list_of_buildings_every_slave_keeps_the_order_he_has():
    council, _orders = set_off(picture(others=slaves()), HIS_GRANARY)
    goals = dict(council.raids.goals)
    blind = picture(others=slaves(at=(200, 200)), tick=EARLY + 900)
    assert blind["houses"] is None
    assert not [o for o in council.decide(blind) if set(o["units"]) & set(SLAVES)]
    assert council.raids.goals == goals and sorted(goals) == SLAVES and council.trouble == []


def test_a_slave_who_stands_with_nothing_to_do_on_his_way_is_sent_on_again():
    council, _orders = set_off(picture(others=slaves()), HIS_GRANARY)
    station = council.raids.path[61][0]
    half_way = tuple((a + b) // 2 for a, b in zip(HOME, station, strict=True))
    later = with_houses(picture(others=slaves(at=half_way), tick=EARLY + 100), HIS_GRANARY)
    assert on_raid(council.decide(later)) == []
    assert on_raid(council.decide(dict(later, idle=[61]))) == [("burn", [61], 45)]
    # he runs again: now he hears where to
    assert on_raid(council.decide(dict(later, tick=EARLY + 140))) == [("move", [61], station)]


def test_a_slave_who_waits_for_the_others_before_the_castle_is_left_in_peace():
    guards = [unit(900 + i, NEAREST, ARCHER, (284, 166 + i)) for i in range(4)]
    hovels = [(47 + i, NEAREST, 1, (290 + 7 * i, 160)) for i in range(2)]
    castle = (HIS_GRANARY, HIS_MARKET, *hovels)
    council, _orders = set_off(picture(others=slaves() + guards), *castle)
    (squad,) = council.raids.marches
    squad.route = squad.route[-1:]
    early, late = SLAVES[:3], SLAVES[3:]
    there = slaves(at=squad.gather, units=early) + slaves(units=late)
    goes, found = dict.fromkeys(SLAVES, squad.gather), []
    for tick in range(900, 1100, 40):
        seen = with_houses(picture(others=there + guards, tick=tick), *castle)
        found += on_raid(council.decide(dict(seen, idle=early, goes=goes)))
    # the late ones have heard once where they gather, and nobody who stands there is told anything
    assert [(verb, set(units) <= set(late)) for verb, units, _to in found] in ([], [("move", True)])


def test_a_waiting_slave_the_game_has_led_away_is_called_back_to_her_keep():
    # a squad gathers there: farther off than raid.WAITING he does not count as one of it
    council = army.Council()
    council.decide(with_houses(picture(others=slaves())))
    waits = army.raid.WAITING
    near, away = (slaves(at=off(HOME, tiles)) for tiles in (waits, waits + 1))
    for where, expected in ((near, []), (away, [("guard", [61], FRONT)])):
        seen = dict(with_houses(picture(others=where, tick=EARLY + 100)), idle=[61])
        assert [o for o in short(council.decide(seen)) if 61 in o[1]] == expected


def test_her_assassins_at_home_say_whether_they_guard_or_wait_for_others():
    # Daniel 12.11.2026: there is a reason for everything, also for waiting until the others are there
    few, houses = ASSASSINS[:3], (HIS_GRANARY, HIS_MARKET)
    for plan, reason, whom in ((WAITS, "gather_for_strike", NEAREST), (None, "guard_home", HERS)):
        council = army.Council()
        council.strikes.plan = lambda _s, plan=plan: plan
        council.strikes.planned = (EARLY, frozenset(few), plan)
        orders = council.decide(with_houses(picture(others=assassins(units=few)), *houses))
        ((verb, at, because),) = [
            (o["verb"], o["at"], o["because"]) for o in orders if set(few) <= set(o["units"])
        ]
        assert (verb, at, because["reason"], because["place"]) == ("guard", FRONT, reason, whom)
        others = [o["because"]["reason"] for o in orders if 101 in o["units"] or 901 in o["units"]]
        assert others == ["guard_home", "guard_home"]


# --- the slaves of an enemy at her buildings (team probe 18, 25.12.2026: farms burnt all match long) ---


def test_slaves_at_her_buildings_are_met_by_as_many_men_and_the_rest_stay_at_her_keep():
    torches = [unit(990 + i, 4, SLAVE, off(FAR_FARM, i)) for i in range(2)]
    council = on_guard(MEN)
    orders = council.decide(dict(picture(MEN, others=torches), estate=[FAR_FARM]))
    orders = [o for o in orders if o["verb"] == "attack"]
    assert [(o["verb"], len(o["units"]), o["target"]) for o in orders] == [("attack", 2, 990)]
    because = orders[0]["because"]
    assert (orders[0]["mode"], because["reason"], because["place"]) == (
        "defend",
        "raid_at_home",
        4,
    )
    # nobody at home: nobody goes - and no order without units
    alone = army.Council().decide(dict(picture((), others=torches), estate=[FAR_FARM]))
    assert [o for o in alone if o["verb"] == "attack"] == []


@pytest.mark.parametrize(
    "kind, reach",
    [
        (SLAVE, army.CLASH),
        (MONK, army.CLASH),
        (22, army.CLASH),  # an arrow does nothing to a house
        (39, 75),  # a catapult, a trebuchet, a fire ballista
        (40, 85),
        (77, 54),
        (59, army.CLASH),  # a ram has to come to it
    ],
)
def test_whoever_does_harm_to_a_building_of_hers_from_where_he_stands_is_at_her_houses(kind, reach):
    for tiles, there in ((reach, True), (reach + 1, False)):
        band = at_farm([unit(1, 4, kind, off(FAR_FARM, tiles))])
        assert bool(army.raiding(band)) is there
    # nobody of an ally's or of her own, and nothing without a house
    others = [unit(1, ALLY, kind, FAR_FARM), unit(2, HERS, kind, FAR_FARM)]
    assert army.raiding(at_farm(others)) == []
    assert army.raiding(dict(at_farm([unit(1, 4, kind, FAR_FARM)]), estate=[])) == []


@pytest.mark.parametrize("kind", [39, 40, 77, 59, 5])
def test_a_siege_engine_that_does_harm_at_her_houses_is_torn_down(kind):
    engine = [unit(990, 4, kind, FAR_FARM)]
    orders = on_guard(MEN).decide(dict(picture(MEN, others=engine), estate=[FAR_FARM]))
    assert [o["target"] for o in orders if o["verb"] == "attack"] == [990]
    # at the castle of its owner it does her none
    seen = picture(MEN, others=[unit(990, 4, kind, KEEPS[4])])
    assert seen["bands"] == [] and 990 not in seen["hostile"]


def test_her_slaves_who_are_at_nothing_go_at_an_enemy_too_and_on_no_raid_meanwhile():
    seen = picture((), others=[*slaves(), unit(990, 4, SLAVE, FAR_FARM)])
    council = army.Council()
    orders = council.decide(dict(seen, estate=[FAR_FARM]))
    out = [o for o in orders if o["verb"] == "attack"]
    assert [o["target"] for o in out] == [990] and out[0]["units"]
    assert set(out[0]["units"]) <= set(SLAVES) and council.defending == set(out[0]["units"])
    free = council.without_diggers(seen)["army"]["raiders"]
    assert sorted([*free, *council.defending]) == SLAVES
    # who digs is not called off
    council.diggers = set(SLAVES)
    assert council._men(seen) == []


def test_slaves_at_her_buildings_are_a_need_for_as_many_melee_units():
    guard = ARCHERS_HOME
    torches = at_farm([unit(990 + i, 4, SLAVE, FAR_FARM) for i in range(3)])
    quiet = castle(archers=guard, tick=EARLY)
    kind, number, need = army.recruit(dict(quiet, **torches))
    # whoever wins there for the least of what she has: with gold and peasants to spare that need not be a swordsman
    assert army.battle.wins({kind: number}, {SLAVE: 3}, army.FIGHT) and number == 3
    assert (kind, number) == army.cheapest({SLAVE: 3}, {}, 3, quiet["gold"], quiet["idle_peasants"])
    assert (need["purpose"], need["size"], need["against"]) == ("defence", 3, 4)
    assert army.recruit(dict(castle(archers=guard, tick=EARLY, melee=3), **torches)) is None


def test_a_host_of_slaves_is_a_need_while_it_is_still_on_its_way():
    guard = ARCHERS_HOME
    host = {"approaching": {4: guard + 6}, "approaching_kinds": {4: {SLAVE: guard + 6}}}
    need = army.needs(dict(castle(archers=guard, tick=EARLY), **host))[0]
    # one for each whom no shooter of hers is left for
    assert (need["purpose"], need["missing"], need["against"]) == ("defence", 6, 4)


def test_a_shooter_who_stands_beside_her_keep_with_nothing_to_do_is_sent_onto_it_again():
    # two of her eight archers stood in the square of her mercenary post to the end of team probe 19 (25.12.2026)
    council = army.Council()
    council.decide(picture(()))  # her two archers get their order at her keep
    off_it = picture(())
    off_it["positions"][901] = off(HOME, army.KEEP_TILES + 5)
    off_it["idle"] = [901, 902]
    assert short(council.decide(off_it)) == [("guard", [901], HOME)]
    on_it = picture(())
    on_it["positions"][902] = off(HOME, army.KEEP_TILES)
    on_it["idle"] = [901, 902]
    assert army.Council().decide(on_it) != [] and council.decide(on_it) == []


# --- the third checker's findings (25.12.2026) ---

SWORDSMAN = 75


def keep_with(melee, at, field):
    """What needs() looks at: her eight archers at her keep, so many melee units all standing `at` one tile, and
    the armies of her enemies in the field by kind."""
    s = castle(archers=ARCHERS_HOME, melee=melee, tick=EARLY)
    s.update(positions={nr: at for nr in range(melee)}, field_kinds=field)
    return dict(s, home_kinds={ARCHER: ARCHERS_HOME})


def beside_her_archers(his):
    return army.battle.needed(his, SWORDSMAN, army.FIGHT, beside={ARCHER: ARCHERS_HOME})


def test_for_the_defence_only_her_men_at_her_keep_count():
    # P6: her 24 stood before another castle, 20 swordsmen of a third place 15 tiles from her keep: no need, nobody
    # recruited, with 9000 gold
    twenty = {4: {SWORDSMAN: 20}}
    need = army.needs(keep_with(24, off(HOME, army.HOME_RADIUS + 60), twenty))[0]
    size = beside_her_archers(twenty[4])
    assert (need["purpose"], need["missing"], need["against"]) == ("defence", size, 4) and size > 0
    at_home = army.needs(keep_with(24, off(HOME, army.HOME_RADIUS), twenty))
    assert [found for found in at_home if found["purpose"] == "defence"] == []


def test_of_two_armies_in_the_field_the_one_that_takes_most_of_hers_decides():
    # P10: 10 archers of one place and 9 swordsmen of another - she looked at the army with more heads
    both = {NEAREST: {ARCHER: 10}, 4: {SWORDSMAN: 9}}
    need = army.needs(keep_with(0, HOME, both))[0]
    assert beside_her_archers(both[4]) > beside_her_archers(both[NEAREST])
    assert (need["purpose"], need["against"]) == ("defence", 4)
    assert need["missing"] == beside_her_archers(both[4])


def test_a_fight_at_her_keep_that_only_her_lord_outlives_is_not_won():
    # P5: with her lord in the line six swordsmen against her eight archers read as won - by him alone, with every
    # archer dead. Her picture no longer counts him among the ones who fight beside her men (situation: home_kinds)
    six = {SWORDSMAN: 6}
    with_him = {ARCHER: ARCHERS_HOME, LORD: 1}
    assert army.battle.needed(six, SWORDSMAN, army.FIGHT, beside=with_him) == 0
    assert army.needs(keep_with(0, HOME, {4: six}))[0]["missing"] == beside_her_archers(six) > 0


def test_against_slaves_alone_at_her_keep_goes_a_man_for_each():
    # P7: one slave within 40 tiles of her keep took 16 to 22 of her 24 men (team probes 21 and 22)
    slave = [raider(701, tiles=15, kind=SLAVE)]
    assert short(on_guard(MEN).decide(picture(MEN, others=slave))) == [("attack", [101], 701)]
    # more of them than she has men: everybody is at one, and nobody else is called for that
    many = [raider(701 + i, tiles=15 + i, kind=SLAVE) for i in range(5)]
    orders = short(on_guard(MEN[:3]).decide(picture(MEN[:3], others=many)))
    assert [(verb, len(men)) for verb, men, _ in orders] == [("attack", 1)] * 3


def test_a_slave_one_of_her_men_goes_for_at_her_keep_is_not_answered_twice_at_her_buildings():
    council = on_guard()
    slave = raider(701, tiles=15, kind=SLAVE)
    seen = dict(picture(others=[slave]), estate=[HOME])
    assert short(council.decide(seen)) == [("attack", [101], 701)]


def test_every_number_an_order_rests_on_is_a_word_the_record_of_a_match_knows():
    # team probe 26 (25.12.2026): a new number in the order of a host that turns back was no word of the record. Six
    # times her starter could not write that order down ("Das ging nicht"), and it did not go out to her men
    path = BRAIN.parent / "record" / "record.py"
    spec = importlib.util.spec_from_file_location("samurai_record_words", path)
    record = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(record)
    orders = list(every_kind_of_order())
    assert orders and all(set(order["because"]) <= record.WORDS for order in orders)


# --- after the final probes of the night (team probes 25 and 27, 25.12.2026): only an army that comes at her ---


def test_her_picture_tells_which_of_his_fighters_in_the_field_come_at_her():
    # every host that left its castle made the other place recruit for its defence at once: 79 of 91 swordsmen in
    # team probe 27 were recruited so, and two players of her kind stood at 44 and 41 swordsmen at tick 24000
    out = situation.THREAT_RADIUS + 10
    his = [
        unit(
            701, NEAREST, MONK, off(KEEPS[NEAREST], -out)
        ),  # has left his castle, still nearer to it than to hers
        unit(702, NEAREST, MONK, off(HOME, out)),  # her keep is the nearest of all to him
        unit(703, NEAREST, MONK, off(KEEPS[ALLY], -out)),  # he goes at her ally
        unit(704, NEAREST, MONK, KEEPS[NEAREST]),  # at home
    ]
    s = picture(others=his)
    assert s["field"][NEAREST] == 3 and s["field_kinds"][NEAREST] == {MONK: 3}
    assert s["approaching"][NEAREST] == 1 and s["approaching_kinds"][NEAREST] == {MONK: 1}
    assert s["approaching"][4] == 0 and s["approaching_kinds"][4] == {}


def test_her_defence_answers_what_comes_at_her_not_everything_he_has_in_the_field():
    twenty = {4: {SWORDSMAN: 20}}
    told_nothing = keep_with(
        0, HOME, twenty
    )  # a picture that does not tell who comes at her: all in the field
    assert army.needs(told_nothing)[0]["missing"] == beside_her_archers(twenty[4])
    nobody = dict(told_nothing, approaching_kinds={4: {}}, approaching={4: 0})
    assert army.needs(nobody) == []
    nine = dict(told_nothing, approaching_kinds={4: {SWORDSMAN: 9}}, approaching={4: 9})
    need = army.needs(nine)[0]
    assert (need["purpose"], need["against"], need["missing"]) == (
        "defence",
        4,
        beside_her_archers({SWORDSMAN: 9}),
    )
    assert 0 < beside_her_archers({SWORDSMAN: 9}) < beside_her_archers(twenty[4])
    # the same by heads, for a picture without the kinds: three more than her guard in the field, nobody coming
    guard = ARCHERS_HOME
    by_heads = castle(archers=guard, tick=EARLY, afield=guard + 3)
    assert army.recruit(by_heads)[:2] == (75, 3)
    assert army.recruit(dict(by_heads, approaching={NEAREST: 0, 4: 0})) is None
    assert army.recruit(dict(by_heads, approaching={NEAREST: 0, 4: guard + 2}))[:2] == (75, 2)


# --- the fourth checker's findings (25.12.2026) ---


def test_for_slaves_at_her_buildings_only_her_men_at_her_keep_count_too():
    # six slaves at her farm while her host stood before another castle: no need, and nobody went for them
    away = keep_with(24, off(HOME, army.HOME_RADIUS + 60), {})
    lit = [unit(990 + i, 4, SLAVE, FAR_FARM) for i in range(6)]
    need = army.needs(dict(away, **at_farm(lit)))[0]
    assert (need["purpose"], need["missing"], need["against"]) == ("defence", 6, 4)


def test_a_helper_who_has_fallen_is_gone_from_her_helpers():
    council = on_guard(MEN)
    trouble = [raider(701, place=ALLY), raider(702, place=ALLY)]
    council.decide(picture(MEN, others=trouble))
    helpers = list(council.helpers["units"])
    assert len(helpers) == 2
    council.decide(picture([nr for nr in MEN if nr != helpers[0]], others=trouble))
    assert helpers[0] not in council.helpers["units"]


def test_a_fighter_as_near_to_her_keep_as_to_another_comes_at_her():
    keeps = {1: (100, 100), 2: (200, 100), 3: (300, 300), 4: (400, 300)}
    between = unit(701, NEAREST, MONK, (150, 100))  # 50 tiles from her keep and 50 from her ally's
    s = picture(others=[between], keeps=keeps)
    assert s["approaching"][NEAREST] == 1


# --- the long probe of 25.12.2026: an army at her door ---

SWORDSMAN = army.ARAB_SWORDSMAN
ASSASSIN = army.ASSASSIN
GUARD = list(range(901, 901 + ARCHERS_HOME))  # the archers of her keep's guard


def coming_at_her(number, first=600):
    """Swordsmen of the nearest enemy on their way to her: out of the surroundings of every keep, hers the nearest."""
    at = off(HOME, army.HOME_RADIUS + 20)
    return [unit(first + i, NEAREST, SWORDSMAN, at) for i in range(number)]


def test_whether_an_army_that_comes_at_her_takes_her_keep_once_some_of_her_men_have_gone():
    # team probe 34, tick 55461: his 51 swordsmen stood before her castle, his own stood nearly empty - and her 44
    # set off against it. They met outside her walls, away from her archers; she lost all 44 and her town
    s = picture(MEN, tick=LATE, others=[THE_LORD] + coming_at_her(10), ranged=GUARD)
    assert s["approaching"][NEAREST] == 10
    takes = army.battle.outmatched_at_home
    assert takes(s, MEN, army.FIGHT) and not takes(s, [], army.FIGHT)
    # against a few men her lord and her archers hold her keep without them
    few = picture(MEN, tick=LATE, others=[THE_LORD] + coming_at_her(3), ranged=GUARD)
    assert few["approaching"][NEAREST] == 3 and not takes(few, MEN, army.FIGHT)
    untold = {key: value for key, value in s.items() if key != "approaching_kinds"}
    assert not takes(untold, MEN, army.FIGHT)


# --- her defence spread over the attackers (25.12.2026, after the long probes 38 and 39) ---


@all_go
def test_each_enemy_at_her_keep_gets_as_many_as_win_against_one_of_his_kind_before_anybody_gets_more():
    alone = army.battle.needed({SWORDSMAN: 1}, SWORDSMAN, army.FIGHT)
    assert alone == 2  # by her table one swordsman does not win against one
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(3)]
    men = MEN[:4]
    council = on_guard(men)
    orders = short(council.decide(picture(men, others=foes)))
    # four men, three swordsmen: two for each of the two nearest to her keep - and nobody for the third: one man
    # alone does not win against him
    assert [(len(order[1]), order[-1]) for order in orders] == [(2, 700), (2, 701)]
    # with more men than that takes the rest is dealt out evenly
    council = on_guard(MEN)
    orders = short(council.decide(picture(MEN, others=foes)))
    assert [(len(order[1]), order[-1]) for order in orders] == [(8, 700), (8, 701), (8, 702)]


@all_go
def test_a_man_keeps_his_enemy_while_that_one_stands_at_her_keep():
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(3)]
    council = on_guard(MEN)
    council.decide(picture(MEN, others=foes))
    marks = dict(council.marks)
    assert len(marks) == len(MEN) and set(marks.values()) == {700, 701, 702}
    # the enemies have moved, and the nearest is another one now: nobody gets a new enemy, and no order goes out
    moved = [
        unit(700, NEAREST, SWORDSMAN, off(HOME, 9)),
        unit(701, NEAREST, SWORDSMAN, off(HOME, 3)),
    ]
    moved.append(unit(702, NEAREST, SWORDSMAN, off(HOME, 6)))
    assert council.decide(picture(MEN, others=moved)) == [] and council.marks == marks
    # one of them has fallen: his men are dealt out over the two who are left
    orders = short(council.decide(picture(MEN, others=moved[1:])))
    assert sorted(nr for order in orders for nr in order[1]) == sorted(
        nr for nr, foe in marks.items() if foe == 700
    )
    assert {order[-1] for order in orders} == {701, 702}
    # nobody is left at her keep: she forgets who went at whom
    council.decide(picture(MEN))
    assert council.marks == {}


def test_her_defence_gets_the_peasants_at_her_fire_before_her_raid():
    # team probe 38 (25.12.2026): while 24 swordsmen came at her she recruited 14 slaves for her raids
    coming = {NEAREST: {SWORDSMAN: 30}}
    s = dict(
        castle(gold=5000, archers=ARCHERS_HOME, raid=PAYS),
        approaching_kinds=coming,
        approaching={NEAREST: 30},
    )
    purposes = [need["purpose"] for need in army.needs(s)]
    assert purposes == ["defence", "raid"]
    # without an army that comes at her the raid is her first need, as before
    calm = dict(s, approaching_kinds={NEAREST: {}}, approaching={NEAREST: 0})
    assert [need["purpose"] for need in army.needs(calm)][0] == "raid"


@all_go
def test_an_enemy_who_has_more_of_her_men_than_he_takes_gets_no_new_ones_before_the_others_have_theirs():
    # eight men against one swordsman: two win against him, the six left over go at him too
    first = unit(700, NEAREST, SWORDSMAN, off(HOME, 4))
    men = MEN[:8]
    council = on_guard(men)
    council.decide(picture(men, others=[first]))
    assert set(council.marks.values()) == {700} and len(council.marks) == 8
    # two more swordsmen come, and eight men of hers who have no enemy yet: two for each of the new ones first, and
    # only the four who are left then are dealt out, one after the other - her prey first
    more = [
        unit(701, NEAREST, SWORDSMAN, off(HOME, 6)),
        unit(702, NEAREST, SWORDSMAN, off(HOME, 8)),
    ]
    fresh = MEN[8:16]
    orders = short(council.decide(picture(men + fresh, others=[first] + more)))
    at = {
        foe: sorted(nr for nr, mark in council.marks.items() if mark == foe)
        for foe in (700, 701, 702)
    }
    assert [len(at[foe]) for foe in (700, 701, 702)] == [10, 3, 3]
    assert set(at[701] + at[702]) <= set(fresh) and set(men) <= set(at[700])
    assert (
        sorted(nr for order in orders for nr in order[1]) == fresh
    )  # nobody of the eight gets a new order


def test_the_men_of_hers_who_stand_nearest_to_an_enemy_go_at_him():
    east = unit(700, NEAREST, SWORDSMAN, off(HOME, 4))
    west = unit(701, NEAREST, SWORDSMAN, off(HOME, -6))
    men = MEN[:4]
    council = on_guard(men)
    seen = picture(men, others=[east, west])
    seen["positions"].update(
        {101: off(HOME, -5), 102: off(HOME, -4), 103: off(HOME, 3), 104: off(HOME, 2)}
    )
    # the enemy nearest to her keep is served first - by the two who stand beside him, not by the first two of her list
    assert short(council.decide(seen)) == [("attack", [103, 104], 700), ("attack", [101, 102], 701)]


# --- the sixth checker's findings on her defence (25.12.2026): T1, T5 and T12 ---


@all_go
def test_attackers_who_come_after_the_first_get_the_men_he_has_beyond_what_he_takes():
    # the first attacker within her radius gets everybody; a picture later eleven more stand at her keep and she has
    # no man without an enemy
    first = unit(700, NEAREST, SWORDSMAN, off(HOME, 38))
    council = on_guard(MEN)
    council.decide(picture(MEN, others=[first]))
    assert set(council.marks.values()) == {700} and len(council.marks) == len(MEN)
    late = [unit(701 + i, NEAREST, SWORDSMAN, off(HOME, 2 + i % 3)) for i in range(11)]
    orders = short(council.decide(picture(MEN, others=[first] + late)))
    men = {foe: sum(1 for mark in council.marks.values() if mark == foe) for foe in range(700, 712)}
    # two win against a swordsman: each of the twelve has his two now, and nobody stands without an enemy
    assert set(men.values()) == {2} and len(council.marks) == len(MEN)
    # only the men who changed their enemy got an order: the two who stay at the first one did not
    assert sorted(nr for order in orders for nr in order[1]) == sorted(
        nr for nr, foe in council.marks.items() if foe != 700
    )
    # and nothing moves at the next picture
    assert council.decide(picture(MEN, others=[first] + late)) == []


@all_go
def test_men_are_taken_off_an_enemy_only_while_another_has_too_few_and_never_below_what_he_takes():
    first = unit(700, NEAREST, SWORDSMAN, off(HOME, 4))
    men = MEN[:8]
    council = on_guard(men)
    council.decide(picture(men, others=[first]))
    second = unit(701, NEAREST, SWORDSMAN, off(HOME, 6))
    council.decide(picture(men, others=[first, second]))
    at = [sum(1 for mark in council.marks.values() if mark == foe) for foe in (700, 701)]
    assert at == [6, 2]  # two were taken off the first one - as many as the second takes, not more
    # with only two men, both stay at the first enemy: no one is taken off an enemy who has just what he takes
    pair = on_guard(MEN[:2])
    pair.decide(picture(MEN[:2], others=[first]))
    assert short(pair.decide(picture(MEN[:2], others=[first, second]))) == []
    assert set(pair.marks.values()) == {700}
    # ... also when the one who comes later stands nearer to her keep: her two stay where they win
    farther = unit(700, NEAREST, SWORDSMAN, off(HOME, 6))
    nearer = unit(701, NEAREST, SWORDSMAN, off(HOME, 4))
    pair = on_guard(MEN[:2])
    pair.decide(picture(MEN[:2], others=[farther]))
    assert short(pair.decide(picture(MEN[:2], others=[farther, nearer]))) == []
    assert set(pair.marks.values()) == {700}


def test_a_man_who_does_not_win_alone_goes_with_the_others_and_not_at_an_enemy_of_his_own():
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(2)]
    men = MEN[:3]
    council = on_guard(men)
    orders = short(council.decide(picture(men, others=foes)))
    # three men, two swordsmen who take two each: all three at the one nearest to her keep
    assert [(len(order[1]), order[-1]) for order in orders] == [(3, 700)]
    # one man against one swordsman: nobody has what he takes, so he goes at the nearest to her keep all the same
    alone = on_guard(MEN[:1])
    assert short(alone.decide(picture(MEN[:1], others=foes))) == [("attack", MEN[:1], 700)]


# --- the gold that lies ready for her defence (25.12.2026) ---


RIDER, ASSASSIN = 74, 73  # source: ai/catalog/fight.json, "names"


def test_against_horse_archers_she_keeps_the_gold_for_those_who_get_at_them_not_for_500_swordsmen():
    s = castle(gold=5000, archers=0, melee=4)
    s.update(defence_kinds={NEAREST: {RIDER: 12}}, field_kinds={}, home_kinds={})
    kind, number = army.against_army({RIDER: 12})
    assert kind == ASSASSIN and army.battle.wins({kind: number}, {RIDER: 12}, army.FIGHT)
    price = number * army.PRICE[kind]
    assert (
        price <= army.watch_chest(s) < price + army.PRICE[SWORDSMAN]
    )  # her four swordsmen are no help
    # those of the right kind on their way count
    assert army.watch_need(dict(s, coming={kind: number})) == (0, NEAREST, 12)
    # the largest army is the one that takes most of her gold, riders among them
    assert army.harder({RIDER: 12}, {SWORDSMAN: 1}) and not army.harder({RIDER: 1}, {SWORDSMAN: 12})
    assert army.swordsmen_against({RIDER: 12, SWORDSMAN: 2}) == army.swordsmen_against(
        {SWORDSMAN: 2}
    )
    # and at once when they come: whoever wins, for the smallest part of what she has
    assert army.cheapest({RIDER: 12}, {}, 0, 5000, 20)[0] != SWORDSMAN


def test_nobody_runs_after_a_horse_archer_who_rides_off_and_nobody_stops_working_for_him():
    rider = unit(700, NEAREST, RIDER, off(HOME, 12))
    for men, foes, sent in (
        ([unit(nr, HERS, SWORDSMAN, off(HOME, 3)) for nr in MEN[:4]], [rider], []),
        # at the swordsman beside him they go as before
        (
            [unit(nr, HERS, SWORDSMAN, off(HOME, 3)) for nr in MEN[:4]],
            [rider, unit(701, NEAREST, SWORDSMAN, off(HOME, 14))],
            [701],
        ),
    ):
        council = army.Council()
        orders = council.decide(picture((), others=[*men, *foes]))
        assert [o["target"] for o in orders if o["verb"] == "attack"] == sent
        assert bool(council.marks) == bool(sent)


def test_against_riders_among_walkers_each_goes_at_those_he_gets_at():
    riders = [unit(700 + n, NEAREST, RIDER, off(HOME, 10 + n)) for n in range(6)]
    slave = unit(720, NEAREST, SLAVE, off(HOME, 20))
    hers = [unit(MEN[n], HERS, SWORDSMAN if n < 4 else ASSASSIN, off(HOME, 3)) for n in range(10)]
    guard = [one["nr"] for one in hers]
    s = picture((), others=[*hers, *riders, slave])
    sent = {
        order["target"]: men
        for men, order in army.Council()._spread(s, guard, [*riders, slave])
        if men
    }
    assert set(sent) == {one["nr"] for one in [*riders, slave]}
    assert sent[720] == guard[:4]  # the swordsmen
    assert sorted(nr for foe, men in sent.items() if foe != 720 for nr in men) == guard[4:]
    # too few who get at riders: the swordsmen still go at the slave, and nobody is left out
    few = guard[:5]
    sent = {
        order["target"]: men
        for men, order in army.Council()._spread(s, few, [*riders, slave])
        if men
    }
    assert sorted(nr for men in sent.values() for nr in men) == few and sent[720] == guard[:4]
    # the assassin stands nearer to the slave, but the rider is one only he gets at
    slave = unit(720, NEAREST, SLAVE, off(HOME, 5))
    two = [unit(MEN[0], HERS, SWORDSMAN, off(HOME, 1)), unit(MEN[1], HERS, ASSASSIN, off(HOME, 4))]
    s = picture((), others=[*two, riders[0], slave])
    sent = {
        order["target"]: men
        for men, order in army.Council()._spread(s, MEN[:2], [riders[0], slave])
        if men
    }
    assert sent == {720: [MEN[0]], 700: [MEN[1]]}


def test_assassins_who_are_out_against_him_already_count_against_his_riders():
    s = castle(gold=5000, archers=0, melee=4)
    s.update(defence_kinds={NEAREST: {RIDER: 12}}, field_kinds={}, home_kinds={})
    kind, number = army.against_army({RIDER: 12})
    assert kind == ASSASSIN and army.watch_chest(s) > 0
    assert army.watch_chest(dict(s, out={NEAREST: number})) == 0
    assert army.watch_chest(dict(s, out={4: number})) == army.watch_chest(
        s
    )  # out against somebody else


def test_the_gold_for_her_defence_is_what_the_swordsmen_against_the_stronger_of_his_armies_would_cost():
    s = castle(gold=5000, archers=ARCHERS_HOME, melee=4)
    s.update(home_kinds={ARCHER: ARCHERS_HOME})
    assert army.watch_chest(s) == 0 and army.watch_need(s) == (0, None, 0)
    # everything an enemy has now counts, at his castle and in the field - before he has sent anybody out, too:
    # the enemy who takes most of hers decides
    s.update(
        defence_kinds={NEAREST: {SWORDSMAN: 10}, 4: {SWORDSMAN: 2}},
        field_kinds={NEAREST: {SWORDSMAN: 6}},
    )
    takes = army.battle.needed({SWORDSMAN: 16}, SWORDSMAN, army.FIGHT, beside=s["home_kinds"])
    assert takes > 4
    assert army.watch_need(s) == (takes - 4, NEAREST, 16)
    assert army.watch_chest(s) == (takes - 4) * army.PRICE[SWORDSMAN]
    assert army.watch_chest(dict(s, field_most={})) == (takes - 4) * army.PRICE[SWORDSMAN]
    # the largest army he has had in the field in this match counts when he has fewer now: he may raise it again
    beaten = dict(s, defence_kinds={NEAREST: {SWORDSMAN: 1}}, field_kinds={})
    assert army.watch_chest(beaten) == 0
    shown = {NEAREST: {SWORDSMAN: 16}, 4: {SWORDSMAN: 3}}
    sent = dict(beaten, field_most=shown)
    assert army.watch_chest(sent) == (takes - 4) * army.PRICE[SWORDSMAN]
    # and what he has now counts when it is more than he has ever sent
    grown = dict(s, field_most={NEAREST: {SWORDSMAN: 3}})
    assert army.watch_chest(grown) == (takes - 4) * army.PRICE[SWORDSMAN]
    # the men on their way to her post count too, and with enough of them nothing is kept
    assert (
        army.watch_chest(dict(sent, coming={SWORDSMAN: 3})) == (takes - 7) * army.PRICE[SWORDSMAN]
    )
    assert army.watch_chest(dict(sent, coming={SWORDSMAN: takes})) == 0


def besieged(his, gold=0, income=0.0, **more):
    s = castle(gold=0, archers=ARCHERS_HOME, melee=0)
    s.update(home_kinds={ARCHER: ARCHERS_HOME}, stake=1000, defence_kinds={NEAREST: his})
    return dict(s, means={"gold": gold, "income": income}, **more)


def test_a_ring_spares_her_lord_the_army_she_has_no_men_against_as_far_as_it_gives_her_time():
    price, his = army.PRICE[SWORDSMAN], {SPEARMAN: 60}
    takes = army.battle.needed(his, SWORDSMAN, army.FIGHT, beside={ARCHER: ARCHERS_HOME})
    assert takes > 6
    assert army.spared_by_ring(besieged(his), 100, 10) == 0, "without income time is worth nothing"
    # a man for every ten ticks: ten stand there more when it has got through the wall and one more behind the moat
    some = besieged(his, income=price / 10)
    assert army.spared_by_ring(some, 20, 10) == pytest.approx(1000 * 3 / takes)
    assert army.spared_by_ring(some, 10 * takes, 0) == pytest.approx(1000), "all of it"
    assert army.spared_by_ring(besieged(his, gold=takes * price, income=9.0), 100, 10) == 0
    assert army.spared_by_ring(besieged({}), 100, 10) == 0
    with_men = dict(some, coming={SWORDSMAN: takes})
    assert army.spared_by_ring(with_men, 20, 10) == 0


def test_an_army_with_nobody_who_fills_in_a_moat_waits_for_one_from_his_castle():
    """source: the order UIT_FILL_MOAT in the game's code - swordsmen, crossbowmen and all mercenaries but the slaves do not know it"""
    none, one = {SWORDSMAN: 30}, {SWORDSMAN: 30, SLAVE: 1}
    s = besieged(none, income=0.1)
    his, walk = s["keeps"][NEAREST], 0
    walk = army.distance(his, s["home"]) * army.raid.SLAVE_PACE
    assert walk > 0
    takes = army.battle.needed(none, SWORDSMAN, army.FIGHT, beside={ARCHER: ARCHERS_HOME})
    # his way here gives her time as if the wall held so much longer
    pays = army.PRICE[SWORDSMAN] / walk * 1.01  # one swordsman more in that time
    s = besieged(none, income=pays)
    assert army.spared_by_ring(s, 0, 1) == pytest.approx(1000 / takes)
    assert army.spared_by_ring(s, 1, 0) == 0, "a wall alone they tear down"
    assert army.spared_by_ring(besieged(one, income=pays), 0, 1) == 0
    assert army.spared_by_ring(besieged(none), 0, 1) == 0, "without income time is worth nothing"


def test_a_ring_holds_up_no_archer_and_its_wall_no_army_with_a_siege_engine():
    price, long = army.PRICE[SWORDSMAN], 10**6
    archers = besieged({ARCHER: 60}, income=price / 10)
    assert army.battle.needed({ARCHER: 60}, SWORDSMAN, army.FIGHT, beside=archers["home_kinds"])
    assert army.spared_by_ring(archers, long, long) == 0, "they shoot over it"
    with_ram = besieged({SWORDSMAN: 30, 59: 1}, income=price / 10)
    assert army.spared_by_ring(with_ram, long, 0) == 0 < army.spared_by_ring(with_ram, 0, long)


# --- who comes at her: by the course of a band, from her watch (25.12.2026) ---


def seen_with(others, moves, keeps=KEEPS):
    """Her picture with these other units and how they have moved since her view before."""
    names = ("popularity", "population", "housing", "tax_level", "rations", "pop_tax")
    empty = dict.fromkeys(names + situation.PARTS, 0)
    players = [dict(empty, slot=p, team=team, goods=[0] * 24) for p, team in TEAMS.items()]
    units = [unit(1, HERS, LORD, HOME)] + list(others)
    view = {"tick": LATE, "players": players, "units": [], "buildings": []}
    return situation.read(view, units, keeps, HERS, moves)


def towards(start, goal, pace=0.05):
    """A move of `pace` tiles a tick from one tile straight at another."""
    way = (goal[0] - start[0], goal[1] - start[1])
    length = (way[0] ** 2 + way[1] ** 2) ** 0.5
    return (pace * way[0] / length, pace * way[1] / length)


def test_a_band_on_course_for_her_counts_from_the_tick_she_has_to_begin_recruiting_against_it():
    # six swordsmen of place 3: alarm(6) is twice (6 x 24 + 64) = 416 ticks
    assert situation.alarm(6) == 416
    snake = KEEPS[4]
    # 50 tiles from her keep and nearer to their own castle's side of the map... but on course for her, a tile in
    # 20 ticks: within 40 tiles of her keep in about 200 ticks - they count
    start = (HOME[0] + 50, HOME[1])
    band = [unit(700 + i, NEAREST, SWORDSMAN, (start[0], start[1] + i)) for i in range(6)]
    moves = dict.fromkeys(range(700, 706), towards(start, HOME))
    s = seen_with(band, moves)
    assert s["approaching"][NEAREST] == 6 and s["bands"][0]["heads_for"] == HERS
    assert 150 < s["bands"][0]["ticks"] < 250
    # the same six on the same course from far off, nearer to the Snake's keep than to hers: not yet
    far = (snake[0] - 30, snake[1])
    band = [unit(700 + i, NEAREST, SWORDSMAN, (far[0], far[1] + i)) for i in range(6)]
    moves = dict.fromkeys(range(700, 706), towards(far, HOME))
    s = seen_with(band, moves)
    assert s["bands"][0]["heads_for"] == HERS and s["bands"][0]["ticks"] > 416
    assert s["approaching"][NEAREST] == 0
    # twenty from there at a run: other keeps are nearer to them than hers, and they count all the same - she has
    # to begin recruiting against twenty earlier than they take to come (alarm(20) is 1088 ticks)
    host = [unit(700 + i, NEAREST, SWORDSMAN, (far[0], far[1] + i)) for i in range(20)]
    running = dict.fromkeys(range(700, 720), towards(far, HOME, pace=situation.watch.FASTEST))
    s = seen_with(host, running)
    nearest = min(KEEPS, key=lambda place: army.distance(far, KEEPS[place]))
    assert nearest != HERS and s["bands"][0]["heads_for"] == HERS
    assert 416 < s["bands"][0]["ticks"] <= situation.alarm(20) == 1088
    assert s["approaching"][NEAREST] == 20


def test_a_band_that_marches_at_another_castle_past_her_is_not_coming_at_her():
    # nearer to her keep than to any other, and on course for her ally's castle
    start = (HOME[0] + 45, HOME[1] - 20)
    band = [unit(700 + i, NEAREST, SWORDSMAN, (start[0], start[1] + i)) for i in range(6)]
    marching = dict.fromkeys(range(700, 706), towards(start, KEEPS[ALLY]))
    s = seen_with(band, marching)
    assert s["bands"][0]["heads_for"] == ALLY and s["approaching"][NEAREST] == 0
    # the same band standing there, or one she does not know the move of: hers is the nearest keep - it counts
    assert seen_with(band, dict.fromkeys(range(700, 706), (0.0, 0.0)))["approaching"][NEAREST] == 6
    assert seen_with(band, None)["approaching"][NEAREST] == 6


def test_a_shooter_who_reaches_her_keep_from_beyond_her_radius_is_met_by_as_many_as_it_takes():
    # until the seventh checker's U4 (25.12.2026) he counted as an enemy at her keep, and everybody at home went
    reach = situation.RANGE[ARCHER]
    assert reach > situation.THREAT_RADIUS
    archer = unit(700, NEAREST, ARCHER, (HOME[0] + reach, HOME[1]))
    seen = picture(MEN, others=[archer])
    assert HERS not in seen["threats"] and seen["bands"][0]["reaches_her"]
    (order,) = on_guard(MEN).decide(seen)
    assert (order["verb"], order["target"]) == ("attack", 700)
    # they win though he shoots at them on their way, and one man less would not do or would cost more
    takes = len(order["units"])
    assert 0 < takes < len(MEN) and army.battle.wins({MONK: takes}, {ARCHER: 1}, army.FIGHT, reach)
    # one tile farther off he does not reach it, and a swordsman there reaches nothing: nobody goes
    beyond = unit(702, NEAREST, ARCHER, (HOME[0] + reach + 1, HOME[1]))
    swordsman = unit(701, NEAREST, SWORDSMAN, (HOME[0] + reach, HOME[1] + 1))
    for other in (beyond, swordsman):
        lone = picture(MEN, others=[other])
        assert not lone["bands"][0]["reaches_her"]
        assert on_guard(MEN).decide(lone) == []


def test_her_men_do_not_run_at_an_enemys_castle_because_one_of_his_archers_reaches_her_keep():
    # the seventh checker's U4: his keep 62 tiles from hers, his archer 10 tiles before it, 30 swordsmen beside him -
    # all 24 of hers went
    keeps = {**KEEPS, NEAREST: (HOME[0] + 62, HOME[1])}
    archer = unit(700, NEAREST, ARCHER, (HOME[0] + 52, HOME[1]))
    garrison = [
        unit(800 + i, NEAREST, SWORDSMAN, (HOME[0] + 60, HOME[1] - 15 + i)) for i in range(30)
    ]
    seen = dict(picture(MEN, others=[archer] + garrison, keeps=keeps))
    council = on_guard(MEN, keeps=keeps)
    assert council.decide(seen) == []
    # out of his castle he is met - by as many as win against everybody near him, not against him alone
    others = [archer] + garrison[:6]
    away = {**KEEPS, NEAREST: (HOME[0] + 110, HOME[1])}
    near_him = dict(picture(MEN, others=others, keeps=away))
    assert not near_him["threats"].get(HERS)
    takes = army.battle.needed({ARCHER: 1, SWORDSMAN: 6}, MONK, army.FIGHT)
    orders = on_guard(MEN, keeps=away).decide(near_him)
    assert [len(o["units"]) for o in orders if o["verb"] == "attack"] == [takes]


# --- her buildings away from her keep (25.12.2026) ---

SLINGER = 72  # shc-lexicon units.json: UT_ARAB_SLINGER, as ai/brain/situation.py RANGE names it
OUT = off(
    HOME, 70
)  # a farm of hers 70 tiles east of her keep: beyond her radius, and beyond her archers' reach


def raided_far_out(men, raiders=3, kind=SWORDSMAN, tick=EARLY):
    """(her picture, the raiders): so many enemy fighters stand at a building of hers far from her keep."""
    band = [unit(700 + i, NEAREST, kind, (OUT[0] + 3 + i, OUT[1])) for i in range(raiders)]
    return dict(picture(men, tick=tick, others=band), estate=[OUT]), band


def test_fighters_at_her_buildings_far_from_her_keep_get_as_many_of_her_men_as_win_against_them():
    seen, band = raided_far_out(MEN)
    takes = army.battle.needed({SWORDSMAN: 3}, MONK, army.FIGHT)
    assert 3 < takes < len(MEN)
    council = on_guard(MEN)
    orders = council.decide(seen)
    out = [o for o in orders if o["because"]["reason"] == "raid_at_home" and o["verb"] == "attack"]
    assert [
        (len(o["units"]), o["target"], o["because"]["place"], o["because"]["threats"]) for o in out
    ] == [(takes, 700, NEAREST, 3)]
    assert council.mode == "defend"
    # the others stay where they are, and nothing is ordered again while the band stands there
    assert council.decide(seen) == []
    # the one they were at has fallen: the same men at the next one
    left = dict(picture(MEN, others=band[1:]), estate=[OUT])
    again = [o for o in council.decide(left) if o["verb"] == "attack"]
    assert [(sorted(o["units"]), o["target"]) for o in again] == [(sorted(out[0]["units"]), 701)]
    # the band is gone: they guard at home again
    home = council.decide(dict(picture(MEN), estate=[OUT]))
    assert [(o["verb"], sorted(o["units"])) for o in home if o["verb"] == "guard"][0] == (
        "guard",
        sorted(out[0]["units"]),
    )


def torn_down_unseen(men, raiders=2, at=OUT, others=(), can=9, **more):
    """Her picture when so many assassins nobody sees tear her farm down; NEAREST can have `can` of them."""
    unseen = {NEAREST: army.strike.aims.Unseen(can, can)}
    seen = dict(picture(men, others=others, **more), estate=[OUT], his_assassins=unseen)
    return dict(seen, struck_unseen=(at, raiders))


def test_whoever_tears_her_farm_down_unseen_is_hunted_though_she_has_never_seen_an_assassin():
    seen = dict(torn_down_unseen(MEN, can=0), his_assassins={})
    # everybody sees who has a mercenary post, and only such an enemy can have assassins
    keeps = {enemy: seen["keeps"][enemy] for enemy in seen["enemies"]}
    far, *_, near = sorted(keeps, key=lambda enemy: -army.distance(OUT, keeps[enemy]))
    assert army.hunted(dict(seen, posts={far, near})) == (OUT, near, 2)
    assert army.hunted(dict(seen, posts={far})) == (OUT, far, 2)
    assert army.hunted(seen) is None, "a siege engine, for one"
    seen["posts"] = {far, near}
    assert army.hunted(dict(seen, struck_unseen=None)) is None


def hunters(orders):
    return [o for o in orders if o["because"]["reason"] == "unseen_at_home"]


def test_where_nobody_sees_who_tears_her_farm_down_as_many_go_as_beat_so_many_assassins():
    takes = army.battle.needed({ASSASSIN: 2}, MONK, army.FIGHT)
    assert 0 < takes < len(MEN)
    council = on_guard(MEN)
    (told,) = hunters(council.decide(torn_down_unseen(MEN)))
    assert (told["mode"], told["verb"], told["to"], len(told["units"])) == (
        "defend",
        "move",
        OUT,
        takes,
    )
    assert told["because"]["place"] == NEAREST and council.mode == "defend"
    assert council.decide(torn_down_unseen(MEN)) == []
    # nobody strikes any more: they stay there, for whoever came once comes again
    quiet = dict(torn_down_unseen(MEN), struck_unseen=None)
    assert council.decide(quiet) == [] and council.hunt["units"] == told["units"]
    # now at another farm: the same men go there, and one more when there are more of them
    more = army.battle.needed({ASSASSIN: 4}, MONK, army.FIGHT)
    other = off(OUT, 9)
    (again,) = hunters(council.decide(torn_down_unseen(MEN, raiders=4, at=other)))
    assert again["to"] == other and len(again["units"]) == more > takes
    assert set(told["units"]) <= set(again["units"])


def test_when_they_come_out_of_hiding_the_men_who_have_come_go_at_them():
    council = on_guard(MEN)
    (told,) = hunters(council.decide(torn_down_unseen(MEN)))
    his = [unit(700 + i, NEAREST, ASSASSIN, off(OUT, 3 + i)) for i in range(2)]
    hers = [unit(nr, HERS, MONK, OUT) for nr in told["units"]]
    at_home = [nr for nr in MEN if nr not in told["units"]]
    there = torn_down_unseen(at_home, others=his + hers)
    assert set(there["hostile"]) == {700, 701} and army.distance(OUT, HOME) > army.HOME_RADIUS
    assert not torn_down_unseen(MEN, others=his)["hostile"], "from her keep nobody sees them"
    struck = [o for o in council.decide(there) if o["verb"] == "attack"]
    assert [(o["because"]["reason"], o["target"] in (700, 701)) for o in struck] == [
        ("raid_at_home", True)
    ]
    assert set(struck[0]["units"]) <= set(told["units"])


def test_nobody_goes_there_for_nothing():
    # too few of them are free to win: nobody goes, and she raises the men it takes
    few = torn_down_unseen(MEN[:1], raiders=6)
    assert hunters(on_guard(MEN[:1]).decide(few)) == []
    few = dict(few, gold=5000, idle_peasants=20)
    (need,) = [n for n in army.needs(few) if n["purpose"] == "defence"]
    hers = {MONK: 1, need["unit_type"]: need["missing"]}
    assert need["against"] == NEAREST and army.battle.wins(hers, {ASSASSIN: 6}, army.FIGHT)
    # none of her enemies can have assassins: it is something else
    none = torn_down_unseen(MEN, can=0)
    assert hunters(on_guard(MEN).decide(none)) == []
    assert not [n for n in army.needs(dict(none, units={})) if n["purpose"] == "defence"]
    # and an army at her keep comes first: who was out there comes back
    council = on_guard(MEN)
    assert hunters(council.decide(torn_down_unseen(MEN)))
    attacked = torn_down_unseen(MEN, others=[raider(701 + i) for i in range(3)])
    orders = council.decide(attacked)
    assert not hunters(orders) and council.hunt is None
    assert {o["because"]["reason"] for o in orders if o["verb"] == "attack"} == {"threat_at_home"}


def test_a_band_she_does_not_beat_with_her_men_at_home_gets_none_of_her_melee_units():
    seen, band = raided_far_out(MEN[:2], raiders=6)
    council = on_guard(MEN[:2])
    orders = council.decide(seen)
    assert council.outings == []
    # her shooters go out all the same: the band has no shooter, and they stand off farther than it goes for them
    assert [(o["verb"], o["units"]) for o in orders] == [("move", ARCHERS)]
    # without shooters of hers nothing is ordered at all
    bare = dict(picture(MEN[:2], others=band, ranged=()), estate=[OUT])
    assert on_guard(MEN[:2], ranged=()).decide(bare) == []


@all_go
def test_enemies_at_her_keep_come_first_nobody_goes_out_to_her_farms_then():
    seen, band = raided_far_out(MEN)
    at_keep = unit(800, NEAREST, SWORDSMAN, off(HOME, 5))
    both = dict(picture(MEN, others=band + [at_keep]), estate=[OUT])
    orders = on_guard(MEN).decide(both)
    assert {o["because"]["reason"] for o in orders} == {"threat_at_home"}
    # and fighters who stand far from all her buildings are nobody's business
    elsewhere = dict(picture(MEN, others=band), estate=[off(HOME, -70)])
    assert on_guard(MEN).decide(elsewhere) == []


def test_her_shooters_go_out_to_where_they_reach_a_band_at_her_buildings_that_does_not_reach_them():
    seen, band = raided_far_out(MEN)
    reach = seen["reach"]
    assert reach == situation.RANGE[ARCHER]
    council = on_guard(MEN)
    orders = council.decide(seen)
    sally = [o for o in orders if o["verb"] == "move"]
    assert [(o["units"], o["mode"], o["because"]["reason"]) for o in sally] == [
        (ARCHERS, "defend", "raid_at_home")
    ]
    # on the straight line from the band to her keep, SALLY_MARGIN tiles inside their reach
    centre = (OUT[0] + 4, OUT[1])
    there = sally[0]["to"]
    assert there[1] == HOME[1] and round(centre[0] - there[0]) == reach - army.SALLY_MARGIN
    assert council.sally == there
    # a band with an archer of its own reaches that tile: they stay on her keep
    mixed, _band = raided_far_out(MEN, kind=ARCHER)
    assert not [o for o in on_guard(MEN).decide(mixed) if o["verb"] == "move"]
    # a band of slingers does not - they shoot less than half as far: her shooters stand them off
    assert situation.RANGE[SLINGER] + army.watch.MARGIN < reach - army.SALLY_MARGIN
    slingers, _band = raided_far_out(MEN, kind=SLINGER)
    assert [o["to"] for o in on_guard(MEN).decide(slingers) if o["verb"] == "move"] == [there]
    # a band they reach from her keep: they stay too
    near_farm = off(HOME, reach - 5)
    close = [unit(700 + i, NEAREST, SWORDSMAN, (near_farm[0] + i, near_farm[1])) for i in range(3)]
    reached = dict(picture(MEN, others=close), estate=[near_farm])
    orders = on_guard(MEN).decide(reached)
    assert [o["verb"] for o in orders if o["because"]["reason"] == "raid_at_home"] == ["attack"]
    # when the band is gone her shooters guard her keep again
    back = council.decide(dict(picture(MEN), estate=[OUT]))
    assert ("guard", ARCHERS, HOME) in [(o["verb"], o["units"], o["at"]) for o in back]
    assert council.sally is None


def test_her_shooters_do_not_go_out_to_a_tile_or_by_a_way_an_enemy_shooter_reaches():
    seen, band = raided_far_out(MEN)
    reach, margin = seen["reach"], army.watch.MARGIN
    tile = (OUT[0] + 4 - (reach - army.SALLY_MARGIN), OUT[1])
    # an archer of another place stands where he reaches the tile her shooters would go to
    lurking = dict(seen, shooters=[((tile[0], tile[1] + reach + margin), reach)])
    orders = on_guard(MEN).decide(lurking)
    assert [o["verb"] for o in orders if o["because"]["reason"] == "raid_at_home"] == ["attack"]
    # ... or their way from her keep to it, though not the tile itself
    halfway = ((HOME[0] + tile[0]) // 2, HOME[1])
    assert army.watch.under_fire(tile, [((halfway[0], halfway[1] + 3), 2)], margin) == 0
    by_the_way = dict(seen, shooters=[((halfway[0], halfway[1] + 3), 2)])
    assert not [o for o in on_guard(MEN).decide(by_the_way) if o["verb"] == "move"]
    # one tile farther off he reaches neither: they go
    clear = dict(seen, shooters=[((tile[0], tile[1] + reach + margin + 1), reach)])
    assert [o["verb"] for o in on_guard(MEN).decide(clear) if o["verb"] == "move"] == ["move"]
    # a shooter who comes to reach them while they are out sends them back onto her keep
    council = on_guard(MEN)
    council.decide(clear)
    back = council.decide(lurking)
    assert ("guard", ARCHERS, HOME) in [(o["verb"], o["units"], o["at"]) for o in back]
    assert council.sally is None


def band_at(tiles_from_home, row=0):
    """Her picture with three enemy swordsmen in a row whose middle one stands so far east of her keep, and her farm
    at OUT."""
    there = [
        unit(700 + i, NEAREST, SWORDSMAN, (HOME[0] + tiles_from_home - 1 + i, HOME[1] + row))
        for i in range(3)
    ]
    return dict(picture(MEN, others=there), estate=[OUT])


def test_her_shooters_keep_the_tile_they_went_out_to_while_it_still_serves():
    reach, margin = situation.RANGE[ARCHER], army.SALLY_MARGIN
    council = on_guard(MEN)
    first = [o["to"] for o in council.decide(band_at(74)) if o["verb"] == "move"]
    assert first == [(HOME[0] + 74 - (reach - margin), HOME[1])]
    # the band shifts a few tiles to and fro: no new order - an archer who gets a new tile at every picture walks and
    # never shoots
    for shifted in (77, 71, 74 + margin // 2, 74 - margin):
        assert not [o for o in council.decide(band_at(shifted)) if o["verb"] == "move"]
    assert council.sally == first[0]
    # it comes on by more than SALLY_MARGIN: they fall back before it, to SALLY_MARGIN inside their reach again
    nearer = 74 - margin - 1
    back = [o["to"] for o in council.decide(band_at(nearer)) if o["verb"] == "move"]
    assert back == [(HOME[0] + nearer - (reach - margin), HOME[1])]
    # it draws off so far that they would hardly reach it: they follow
    farther = nearer + margin
    follow = [o["to"] for o in council.decide(band_at(farther)) if o["verb"] == "move"]
    assert follow == [(HOME[0] + farther - (reach - margin), HOME[1])]


def test_her_shooters_go_out_for_a_band_beyond_their_reach_and_stay_out_until_it_is_well_within_it():
    reach, margin = situation.RANGE[ARCHER], army.SALLY_MARGIN
    assert OUT[0] - HOME[0] - (reach - 2) <= army.CLASH  # a band there still stands at her farm
    # a band they reach from her keep, if only just: they do not leave it
    council = on_guard(MEN)
    assert not [o for o in council.decide(band_at(reach - 2)) if o["verb"] == "move"]
    assert council.sally is None
    # out already, they fall back before the same band instead of running home at once ...
    council = on_guard(MEN)
    council.decide(band_at(74))
    out = [o["to"] for o in council.decide(band_at(reach - 2)) if o["verb"] == "move"]
    assert out == [(HOME[0] + reach - 2 - (reach - margin), HOME[1])]
    # ... and are back on her keep once it stands SALLY_MARGIN inside their reach
    home = council.decide(band_at(reach - margin))
    assert ("guard", ARCHERS, HOME) in [(o["verb"], o["units"], o["at"]) for o in home]
    assert council.sally is None


def test_a_band_with_a_man_at_her_keep_is_her_keeps_business_also_when_her_men_cannot_get_at_him():
    # one of the band stands within her radius, where her men did not get at him: nobody is sent out to the band at
    # her farm on top of that
    near_farm = off(HOME, army.HOME_RADIUS + 3)
    band = [
        unit(700 + i, NEAREST, SWORDSMAN, (HOME[0] + army.HOME_RADIUS - 1 + 2 * i, HOME[1]))
        for i in range(3)
    ]
    seen = dict(picture(MEN, others=band), estate=[near_farm])
    assert len(seen["bands"]) == 1 and [u["nr"] for u in seen["threats"][HERS]] == [700]
    council = on_guard(MEN)
    council.out_of_reach = {700: (band[0]["x"], band[0]["y"])}
    assert council.decide(seen) == []
    # the same band wholly outside her radius is met at her farm
    away = [dict(u, x=u["x"] + 2) for u in band]
    met = on_guard(MEN).decide(dict(picture(MEN, others=away), estate=[near_farm]))
    assert [o["because"]["reason"] for o in met if o["verb"] == "attack"] == ["raid_at_home"]


# --- the seventh checker's findings (25.12.2026, belege/2026-12-25_verteidigung/pruefer7) ---


def straight_at(units, goal, pace=0.05):
    """The moves of these units, all of them straight at one tile."""
    return {u["nr"]: towards((u["x"], u["y"]), goal, pace) for u in units}


def moving_picture(others, moves, men=MEN, estate=(OUT,), **more):
    """Her picture with these enemy units and how they have moved; her farm stands at OUT."""
    names = ("popularity", "population", "housing", "tax_level", "rations", "pop_tax")
    empty = dict.fromkeys(names + situation.PARTS, 0)
    players = [dict(empty, slot=p, team=team, goods=[0] * 24) for p, team in TEAMS.items()]
    units = [unit(nr, HERS, SWORDSMAN, HOME) for nr in men] + [unit(1, HERS, LORD, HOME)]
    units += [unit(nr, HERS, ARCHER, HOME) for nr in ARCHERS] + list(others)
    view = {"tick": EARLY, "players": players, "units": [], "buildings": []}
    seen = situation.read(view, units, KEEPS, HERS, moves)
    return dict(seen, estate=list(estate), **more)


def guards(men=MEN):
    """A council whose swordsmen and archers guard at home."""
    council = army.Council()
    council.decide(moving_picture([], None, men))
    return council


def test_she_does_not_run_out_to_meet_an_army_that_is_on_its_way_to_her_keep():
    # U1: 20 swordsmen pass her farm on their way to her keep
    host = [unit(700 + i, NEAREST, SWORDSMAN, (OUT[0] + 2, OUT[1] - 10 + i)) for i in range(20)]
    seen = moving_picture(host, straight_at(host, HOME))
    assert seen["bands"][0]["heads_for"] == HERS and seen["approaching"][NEAREST] == 20
    council = guards()
    assert council.decide(seen) == [] and council.outings == [] and council.sally is None
    # the same army standing at her farm is met - if she has the men for it
    standing = moving_picture(host[:8], dict.fromkeys(range(700, 708), (0.0, 0.0)))
    out = [o for o in guards().decide(standing) if o["verb"] == "attack"]
    assert [len(o["units"]) for o in out] == [army.swordsmen_against({SWORDSMAN: 8})]


def test_nobody_leaves_for_her_farms_while_another_army_would_take_her_keep_without_them():
    # U1: raiders at a farm in the west while an army comes from the east
    west = off(HOME, -70)
    raiders = [unit(700 + i, NEAREST, SWORDSMAN, (west[0] - 3 - i, west[1])) for i in range(8)]
    host = [unit(800 + i, 4, SWORDSMAN, (HOME[0] + 50, HOME[1] - 10 + i)) for i in range(20)]
    still = dict.fromkeys(range(700, 708), (0.0, 0.0))
    both = moving_picture(raiders + host, {**still, **straight_at(host, HOME)}, estate=[west])
    assert {band["owner"]: band["comes"] for band in both["bands"]}[4]
    council = guards()
    assert council.decide(both) == [] and council.outings == []
    # with nobody on his way to her keep the same raiders are met, and her shooters go out too
    alone = moving_picture(raiders, still, estate=[west])
    assert {o["verb"] for o in guards().decide(alone)} == {"attack", "move"}
    # a few men who come do not hold her swordsmen back, but her shooters stay on her keep
    few = moving_picture(
        raiders + host[:2], {**still, **straight_at(host[:2], HOME)}, estate=[west]
    )
    assert {o["verb"] for o in guards().decide(few)} == {"attack"}
    # two raiders at her farm and six who come at her keep: she would hold it without the men it takes - and all of
    # them stay, for the stronger ones come first
    six = moving_picture(
        raiders[:2] + host[:6], {**still, **straight_at(host[:6], HOME)}, estate=[west]
    )
    two = MEN[: army.swordsmen_against({SWORDSMAN: 2})]
    assert not army.battle.outmatched_at_home(six, two, army.FIGHT)
    assert guards().decide(six) == []


def test_her_shooters_go_no_farther_from_her_keep_than_her_own_radius():
    # U2: by the first form of the rule up to 95 tiles
    reach = situation.RANGE[ARCHER]
    last = army.HOME_RADIUS + reach - army.SALLY_MARGIN
    for tiles, goes in ((last, True), (last + 1, False)):
        band = [
            unit(700 + i, NEAREST, SWORDSMAN, (HOME[0] + tiles, HOME[1] - 1 + i)) for i in range(3)
        ]
        seen = moving_picture(band, None, estate=[off(HOME, tiles)])
        council = guards()
        moved = [o["to"] for o in council.decide(seen) if o["verb"] == "move"]
        assert moved == ([(HOME[0] + army.HOME_RADIUS, HOME[1])] if goes else [])


def test_a_band_with_a_man_at_her_keep_comes_at_her_whatever_its_course_says_unless_it_walks_home():
    # U3: 21 men around 43 tiles from her keep, some within 40, shifting by a tile
    band = [
        unit(700 + i, NEAREST, SWORDSMAN, (HOME[0] + 38 + i // 3, HOME[1] + i % 3))
        for i in range(21)
    ]
    elsewhere = straight_at(band, KEEPS[4])
    seen = moving_picture(band, elsewhere)
    assert seen["bands"][0]["at_her_keep"] and seen["bands"][0]["heads_for"] != HERS
    assert seen["approaching"][NEAREST] == 21
    # on their way home to their own castle they do not
    assert moving_picture(band, straight_at(band, KEEPS[NEAREST]))["approaching"][NEAREST] == 0
    # nor does a band that walks home from her farm, though hers is the nearest keep to it
    leaving = [unit(700 + i, NEAREST, SWORDSMAN, (HOME[0] + 50, HOME[1] + i)) for i in range(6)]
    away = moving_picture(leaving, straight_at(leaving, KEEPS[NEAREST]))
    assert away["bands"][0]["heads_for"] == NEAREST and away["approaching"][NEAREST] == 0


def test_a_man_at_her_farm_whom_her_men_cannot_get_at_holds_nobody_there():
    # U12: they stood for good before an enemy she knew to be out of reach, and her archers with them
    band = [unit(700, NEAREST, SWORDSMAN, (OUT[0] + 3, OUT[1]))]
    seen = moving_picture(band, None)
    council = guards()
    assert {o["verb"] for o in council.decide(seen)} == {"attack", "move"}
    council.out_of_reach = {700: (OUT[0] + 3, OUT[1])}
    home = council.decide(seen)
    assert council.outings == [] and council.sally is None
    assert {o["verb"] for o in home} == {"guard"}


def test_of_a_sortie_the_nearest_men_at_home_go_and_a_new_one_for_a_man_who_has_fallen():
    # U19: the choice of the men was tested by nothing
    band = [unit(700 + i, NEAREST, SWORDSMAN, (OUT[0] + 3 + i, OUT[1])) for i in range(2)]
    seen = moving_picture(band, None)
    takes = army.swordsmen_against({SWORDSMAN: 2})
    assert 1 < takes < 6
    nearest = MEN[10 : 10 + takes]
    where = {**seen["positions"], **{nr: off(HOME, 20) for nr in nearest}}
    abroad = MEN[-1]
    where[abroad] = off(HOME, army.HOME_RADIUS + 5)  # nearer still, but not at home
    placed = dict(seen, positions=where)
    council = guards()
    council.decide(moving_picture([], None))
    sent = [o["units"] for o in council.decide(placed) if o["verb"] == "attack"]
    assert sent == [nearest]
    # one of them falls: one more goes, the others are not ordered again
    alive = [nr for nr in MEN if nr != nearest[0]]
    fewer = moving_picture(band, None, men=alive)
    fewer = dict(fewer, positions={nr: at for nr, at in where.items() if nr != nearest[0]})
    more_men = [o["units"] for o in council.decide(fewer) if o["verb"] == "attack"]
    assert [len(units) for units in more_men] == [1] and more_men[0][0] not in nearest
    ((outing),) = council.outings
    assert len(outing["units"]) == takes and set(nearest[1:]) <= set(outing["units"])


def test_each_band_at_her_buildings_gets_its_own_men_the_one_nearest_to_her_keep_first():
    # until 27.12.2026 only the nearest one did: single assassins stood at farms on all sides of her keep at once
    near, far = off(HOME, -50), OUT
    bands = [unit(700, NEAREST, SWORDSMAN, off(far, 2)), unit(800, 4, SWORDSMAN, off(near, -2))]
    seen, one = moving_picture(bands, None, estate=[near, far]), army.swordsmen_against({75: 1})
    council = guards()
    sent = [(o["target"], o["units"]) for o in council.decide(seen) if o["verb"] == "attack"]
    assert [target for target, _units in sent] == [800, 700]
    assert [len(units) for _target, units in sent] == [one, one] and not {*sent[0][1]} & {
        *sent[1][1]
    }
    assert council.decide(seen) == [], "they stay at them"
    # with men for one of them that one is met, and nobody goes alone at the other
    few = moving_picture(bands, None, men=MEN[: 2 * one - 1], estate=[near, far])
    council = guards(MEN[: 2 * one - 1])
    assert [o["target"] for o in council.decide(few) if o["verb"] == "attack"] == [800]
    # one of the two has fallen: his men go home, the others stay at theirs
    council = guards()
    council.decide(seen)
    left = moving_picture(bands[:1], None, estate=[near, far])
    home = council.decide(left)
    assert {(o["verb"], *o["units"]) for o in home if o["verb"] != "move"} == {
        ("guard", *sent[0][1])
    }
    assert [outing["units"] for outing in council.outings] == [sent[1][1]]


def test_who_goes_from_farm_to_farm_toward_her_keep_is_met_when_none_of_hers_falls():
    # the seventh checker's U1 says of an even fight that it is better fought at her keep; two against one is none
    raider_, farm = [unit(700, NEAREST, ASSASSIN, off(OUT, 1))], off(OUT, 2)
    hers = [unit(nr, HERS, ASSASSIN, OUT) for nr in (71, 72)]
    seen = moving_picture(raider_ + hers, straight_at(raider_, HOME), men=(), estate=[farm])
    assert [band["heads_for"] for band in seen["bands"]] == [HERS]
    seen["positions"].update({71: off(HOME, 30), 72: off(HOME, 31)})
    out = [o for o in army.Council().decide(seen) if o["verb"] == "attack"]
    assert [(o["units"], o["target"]) for o in out] == [([71, 72], 700)]
    # one of hers would fall with him: he waits for him at her keep
    alone = moving_picture(raider_ + hers[:1], straight_at(raider_, HOME), men=(), estate=[farm])
    alone["positions"][71] = off(HOME, 30)
    assert not [o for o in army.Council().decide(alone) if o["verb"] == "attack"]


# --- where her assassins wait (lookout.py, 27.12.2026) ---

FARMS = [off(HOME, 60), off(HOME, -30)]  # one of them farther out than her keep's own ground


def with_farms(seen, **more):
    """The picture with two farms of hers, one on each side of her keep, and an enemy who can have assassins."""
    houses = {n: army.raid.House(n, HERS, 32, at, False, 100) for n, at in enumerate(FARMS, 401)}
    doors = {number: off(house.corner, 1) for number, house in houses.items()}
    unseen = {NEAREST: army.strike.aims.Unseen(9, 9)}
    return dict({**seen, "his_assassins": unseen, **more}, mine=houses, doors=doors)


def test_her_assassins_wait_in_pairs_out_at_her_farms_and_set_off_from_there():
    seen = with_farms(picture(others=assassins(units=ASSASSINS[:4])))
    council = army.Council()
    posted = [o for o in council.decide(seen) if o["because"]["reason"] == "watches_farms"]
    assert {(o["mode"], o["verb"], o["to"], len(o["units"])) for o in posted} == {
        ("guard", "move", off(at, 1), 2) for at in FARMS
    }
    assert council.mode == "guard" and all("runs" not in o for o in posted)
    # who guards her keep, and her archers, stay there
    assert council.decide(seen) == []
    # out there they still wait for the strike like those at her keep
    out = dict(seen, positions={**seen["positions"], **council.lookouts.at})
    away = dict(out, posted=council.lookouts.at)
    assert army.distance(HOME, FARMS[0]) > army.strike.JOIN
    assert sorted(council.strikes._near(away)) == ASSASSINS[:4]
    assert council.strikes._near(dict(out, posted={})) == []


def test_who_waits_far_out_at_her_farms_counts_as_at_home_and_goes_at_who_comes_there():
    pair, there = ASSASSINS[:2], off(FARMS[0], 1)
    raider_ = unit(700, NEAREST, ASSASSIN, off(FARMS[0], 9))
    assert army.distance(there, HOME) > army.HOME_RADIUS
    seen = with_farms(
        picture((), others=assassins(at=there, units=pair) + [raider_]), estate=[FARMS[0]]
    )
    # somebody of hers whom she has not sent there is on his way somewhere: he is not at home
    assert army.at_home(seen) == 0 and army.at_home(dict(seen, posted=pair)) == 2
    council = army.Council()
    council.lookouts.at = dict.fromkeys(pair, there)
    (told,) = [o for o in council.decide(seen) if o["verb"] == "attack"]
    assert (told["units"], told["target"]) == (pair, 700)
    # while they are at him they still count, and somebody unseen at the next farm is theirs, too
    assert council.afield() == {*pair} and council.lookouts.at == {}
    quiet = with_farms(picture((), others=assassins(at=there, units=pair)), estate=[FARMS[0]])
    (sent,) = hunters(council.decide(dict(quiet, struck_unseen=(FARMS[0], 1))))
    assert sent["units"] == pair and council.afield() == {*pair}


def test_who_waits_stands_out_at_her_farms_against_whoever_may_come():
    # whether an enemy can have assassins does not matter: slaves, fighters and siege engines come to her farms, too
    none = {NEAREST: army.strike.aims.Unseen(0, 0)}
    for unseen in (none, {}):
        seen = with_farms(picture(others=assassins() + slaves()), houses={}, his_assassins=unseen)
        orders = army.Council().decide(seen)
        assert any(o["because"]["reason"] == "watches_farms" for o in orders)


def test_slaves_without_a_raid_wait_one_by_one_at_the_farms_no_pair_sees():
    pair = assassins(units=ASSASSINS[:2])
    seen = with_farms(picture(others=pair + slaves(units=SLAVES[:3])), houses={})
    council = army.Council()
    posted = [o for o in council.decide(seen) if o["because"]["reason"] == "watches_farms"]
    (two,) = [o["to"] for o in posted if o["units"] == ASSASSINS[:2]]
    # the pair at one farm, the slaves at the other
    (rest,) = [o["to"] for o in posted if set(o["units"]) <= set(SLAVES)]
    assert {two, rest} == {off(at, 1) for at in FARMS}
    # out there they still wait for a raid
    away = {**seen["positions"], **council.lookouts.at, **council.scouts.at}
    assert army.distance(HOME, FARMS[0]) > army.raid.WAITING
    out = dict(seen, positions=away, posted=council.afield())
    assert council.raids.at_home(out) == SLAVES[:3]
    # one of them sees what comes there: the others wait at her keep
    assert council.raids.at_home(dict(out, posted=())) == SLAVES[1:3]


def test_who_was_never_sent_at_an_enemy_runs_out_to_the_farms_and_is_kept_there():
    # the game leads him home again otherwise (situation.py, RALLYING)
    seen = with_farms(picture(others=assassins(units=ASSASSINS[:2])), unsent=ASSASSINS[:2])
    posted = [o for o in army.Council().decide(seen) if o["because"]["reason"] == "watches_farms"]
    assert [(o["units"], o["runs"]) for o in posted] == [(ASSASSINS[:2], True)]


def test_an_army_on_its_way_to_her_keep_calls_them_home():
    host = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 60 + i % 5)) for i in range(20)]
    hers = assassins(units=ASSASSINS[:4])
    seen = moving_picture(host + hers, straight_at(host, HOME), estate=[off(HOME, 58)])
    council = army.Council()
    council.decide(with_farms(picture(MEN, others=hers)))
    assert len(council.lookouts.at) == 4
    home = council.decide(with_farms(seen))
    assert council.lookouts.at == {}
    (told,) = [o for o in home if set(ASSASSINS[:4]) <= set(o["units"])]
    assert (told["verb"], told["at"]) == ("guard", FRONT)


def test_a_man_left_alone_at_an_enemy_goes_where_he_makes_up_the_number_that_enemy_takes():
    # U17: his fellow has fallen; alone he does not win, and nobody is free to join him
    first, second = (unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + 4 * i)) for i in range(2))
    council = on_guard(MEN[:4])
    council.decide(picture(MEN[:4], others=[first, second]))
    pairs = {
        foe: sorted(nr for nr, his in council.marks.items() if his == foe) for foe in (700, 701)
    }
    assert [len(men) for men in pairs.values()] == [2, 2]
    alive = pairs[700][:1] + pairs[701]
    council.decide(picture(alive, others=[first, second]))
    # the two who are enough for theirs stay; the man left alone joins them instead of dying at the first one
    assert {nr: council.marks[nr] for nr in pairs[701]} == dict.fromkeys(pairs[701], 701)
    assert council.marks[pairs[700][0]] == 701
    # with a fifth man at home the first enemy has his two again
    five = on_guard(MEN[:5])
    five.decide(picture(MEN[:5], others=[first, second]))
    gone = next(nr for nr, foe in five.marks.items() if foe == 700)
    left = [nr for nr in MEN[:5] if nr != gone]
    five.decide(picture(left, others=[first, second]))
    assert sorted(five.marks.values()) == [700, 700, 701, 701]


@all_go
def test_the_man_farthest_from_his_enemy_is_taken_off_him_and_of_the_enemy_with_most_to_spare():
    # U19: whom she takes off, and from whom
    foes = [
        unit(700, NEAREST, SWORDSMAN, off(HOME, 4)),
        unit(701, NEAREST, SWORDSMAN, off(HOME, -4)),
    ]
    men = MEN[:7]
    council = on_guard(men)
    seen = picture(men, others=foes)
    council.decide(seen)
    at = {foe: sorted(nr for nr, his in council.marks.items() if his == foe) for foe in (700, 701)}
    rich = max(at, key=lambda foe: len(at[foe]))
    assert sorted(len(mine) for mine in at.values()) == [3, 4]
    third = unit(702, NEAREST, SWORDSMAN, off(HOME, 12))
    where = dict(picture(men, others=foes + [third]))
    tile = next((u["x"], u["y"]) for u in foes if u["nr"] == rich)
    far_off = at[rich][1]
    where["positions"] = {
        **where["positions"],
        **dict.fromkeys(at[rich], tile),
        far_off: off(tile, 30),
    }
    council.decide(where)
    # two men for the third enemy: the first one from the enemy with four, and there the one farthest from him
    assert council.marks[far_off] == 702
    assert sorted(council.marks.values()).count(702) == 2


def test_which_of_two_armies_is_the_harder_one_is_reckoned_not_counted():
    # U7: 21 archers are more heads than 20 swordsmen, and take far fewer of her men
    archers_, swordsmen = {ARCHER: 21}, {SWORDSMAN: 20}
    assert army.swordsmen_against(archers_) < army.swordsmen_against(swordsmen)
    assert not army.harder(archers_, swordsmen) and army.harder(swordsmen, archers_)
    assert army.harder(archers_, {}) and army.harder(archers_, None) and not army.harder({}, None)


@all_go
def test_a_man_is_taken_off_the_enemy_with_most_to_spare_not_off_the_nearest_one():
    foes = [
        unit(700, NEAREST, SWORDSMAN, off(HOME, 4)),
        unit(701, NEAREST, SWORDSMAN, off(HOME, -4)),
    ]
    council = on_guard(MEN[:8])
    council.decide(picture(MEN[:8], others=foes))
    at = {foe: sorted(nr for nr, his in council.marks.items() if his == foe) for foe in (700, 701)}
    assert [len(men) for men in at.values()] == [4, 4]
    # one of the four at the first enemy falls, and an archer comes who takes one man
    alive = [nr for nr in MEN[:8] if nr != at[700][0]]
    archer = unit(702, NEAREST, ARCHER, off(HOME, 12))
    council.decide(picture(alive, others=foes + [archer]))
    men = sorted(council.marks.values())
    assert [men.count(foe) for foe in (700, 701, 702)] == [3, 3, 1]


@all_go
def test_her_shooters_stay_on_her_keep_while_an_enemy_lord_stands_at_it():
    # a lord is in no band of fighters: that somebody stands at her keep is what holds her shooters there
    band = [unit(700 + i, NEAREST, SWORDSMAN, (OUT[0] + 3 + i, OUT[1])) for i in range(2)]
    lord = unit(LORD_NR, NEAREST, LORD, off(HOME, 5))
    seen = dict(moving_picture(band + [lord], None), tick=LATE)
    orders = guards().decide(seen)
    assert {o["because"]["reason"] for o in orders} == {"threat_at_home"}
    assert "move" in {
        o["verb"] for o in guards().decide(dict(moving_picture(band, None), tick=LATE))
    }


def test_her_men_do_not_leave_while_an_army_that_only_stands_near_would_take_her_keep_without_them():
    west = off(HOME, -70)
    raiders = [unit(700 + i, NEAREST, SWORDSMAN, (west[0] - 3 - i, west[1])) for i in range(8)]
    camp = [unit(800 + i, 4, SWORDSMAN, (HOME[0] + 60, HOME[1] - 10 + i)) for i in range(20)]
    seen = moving_picture(raiders + camp, None, estate=[west])
    assert [band["heads_for"] for band in seen["bands"]] == [None, None]
    orders = guards().decide(seen)
    assert not [o for o in orders if o["verb"] == "attack"]
    # her shooters are not held back: nobody is on his way to her keep
    assert [o["verb"] for o in orders] == ["move"]


@pytest.mark.parametrize(("part", "name"), [("strikes", "strike"), ("raids", "raid")])
def test_what_goes_wrong_in_a_strike_or_a_raid_costs_her_no_other_order(part, name):
    # the eleventh checker's R1 (26.12.2026): an enemy was beaten while her assassins stood in his castle, and from then on
    # nobody of hers got an order any more, though a swordsman stood at her keep
    council = striking()

    def broken(_s):
        raise KeyError(NEAREST)

    getattr(council, part).decide = broken
    seen = with_houses(picture(others=[*assassins(off(KEEPS[NEAREST], 30)), raider(701)]))
    orders = council.decide(seen)
    ((told, what),) = council.trouble
    assert told == name and what.startswith("KeyError: %d, test_brain_army.py Zeile " % NEAREST)
    assert [o["verb"] for o in orders if o["mode"] == "defend"] == ["attack"]
    assert not [o for o in orders if o["mode"] == name]
    # it is over with the next picture that goes well
    setattr(council, part, getattr(army.Council(), part))
    council.decide(seen)
    assert council.trouble == []


def test_her_slaves_leave_the_house_her_own_assassins_tear_down():
    council = army.Council()
    seen = with_houses(picture(others=slaves()), HIS_GRANARY, HIS_MARKET)
    asked = []
    council.raids.decide = lambda s: asked.append(s["claimed"]) or {}
    council.strikes.claims = lambda: {45: 1.0}
    council.decide(dict(seen, claimed={46: 0.5}))
    council.decide(seen)
    assert asked == [{45: 1.0, 46: 0.5}, {45: 1.0}]


def test_one_enemy_who_does_not_threaten_her_lord_gets_as_few_men_as_it_takes_and_the_others_keep_their_orders():
    # 29.12.2026: one Arabian archer who walked past took 29 of her 30 men, one would have won, 5 did not come back
    council = on_guard(MEN)
    orders = short(council.decide(picture(MEN, others=[raider(701, tiles=9)])))
    # one monk against one monk leaves nobody; of two both are left, and a third would add nothing
    assert orders == [("attack", [101, 102], 701)]


def test_every_enemy_at_her_keep_gets_his_own_men_and_nobody_goes_at_two():
    council = on_guard(MEN)
    orders = short(
        council.decide(picture(MEN, others=[raider(701, tiles=9), raider(702, tiles=4)]))
    )
    assert [(verb, len(men), foe) for verb, men, foe in orders] == [
        ("attack", 2, 702),
        ("attack", 2, 701),
    ]
    assert len({nr for _, men, _ in orders for nr in men}) == 4


def test_a_man_who_is_at_an_enemy_stays_at_him_at_the_next_look():
    council = on_guard(MEN)
    first = short(council.decide(picture(MEN, others=[raider(701, tiles=9)])))
    council.marks = {123: 701, 124: 701}
    again = short(council.decide(picture(MEN, others=[raider(701, tiles=9)], tick=EARLY + 100)))
    assert first == [("attack", [101, 102], 701)]
    assert [men for verb, men, _ in again if verb == "attack"] == [[123, 124]]


def test_of_her_men_at_home_the_ones_nearest_to_the_enemy_go():
    seen = picture(MEN, others=[raider(701, tiles=9)])
    seen["positions"].update({103: off(KEEPS[HERS], 9), 104: off(KEEPS[HERS], 8)})
    assert short(on_guard(MEN).decide(seen)) == [("attack", [103, 104], 701)]


def held_up_to(mine):
    """The most monks this side of hers wins against, by the reckoning of a fight."""
    return max(k for k in range(1, 60) if not army.battle.falls(mine, {MONK: k}, army.FIGHT, 9))


def monks_at_her_keep(number):
    return [raider(700 + nr, tiles=9) for nr in range(1, number + 1)]


def test_when_the_enemies_at_her_keep_win_against_her_lord_and_who_stands_with_him_everybody_goes():
    holds = held_up_to({LORD: 1, ARCHER: len(ARCHERS)})
    council = on_guard(MEN)
    assert not council._lord_in_danger(picture(MEN, others=monks_at_her_keep(holds)))
    assert council._lord_in_danger(picture(MEN, others=monks_at_her_keep(holds + 1)))
    orders = short(council.decide(picture(MEN, others=monks_at_her_keep(holds + 1))))
    assert sorted(nr for verb, men, _ in orders if verb == "attack" for nr in men) == MEN
    assert council.held


def test_the_swordsmen_beside_her_lord_count_for_him():
    alone, guarded = (
        held_up_to({LORD: 1, ARCHER: len(ARCHERS)}),
        held_up_to({LORD: 1, ARCHER: len(ARCHERS), SWORDSMAN: 2}),
    )
    assert guarded > alone
    council = army.Council()
    s = by_her_lord(men=2, others=monks_at_her_keep(alone + 1))
    council._beside_lord(s)
    assert council.by_lord == {101, 102} and not council._lord_in_danger(s)
    council.by_lord = set()
    assert council._lord_in_danger(s)
    # and only while they stand at her keep
    council.by_lord = {101, 102}
    s["positions"].update(dict.fromkeys((101, 102), off(KEEPS[HERS], 90)))
    assert council._lord_in_danger(s)


def test_her_shooters_count_for_her_lord_only_while_they_stand_at_her_keep():
    many = list(range(901, 925))
    alone, with_them = held_up_to({LORD: 1}), held_up_to({LORD: 1, ARCHER: len(many)})
    assert with_them > alone
    s = picture(MEN, others=monks_at_her_keep(alone + 1), ranged=many)
    council = on_guard(MEN)
    assert not council._lord_in_danger(s)
    s["positions"].update(dict.fromkeys(many, off(KEEPS[HERS], 90)))
    assert council._lord_in_danger(s)


def test_a_band_counts_whole_when_one_of_it_stands_at_her_keep_or_it_comes_at_her_and_not_from_far_away():
    council = on_guard(MEN)
    seen = picture(MEN, others=[raider(701, tiles=9)])
    others = dict.fromkeys(range(801, 813), MONK)
    hostile = {**seen["hostile_kinds"], **others}

    def with_band(**band):
        told = {"at_her_keep": False, "comes": False, "heads_for": HERS, "units": sorted(others)}
        return dict(seen, bands=[dict(told, **band)], hostile_kinds=hostile)

    assert not council._lord_in_danger(dict(seen, bands=[]))
    # on 29.12.2026 8 pikemen who marched her way 113 tiles off made two mounted archers a threat to her lord
    assert not council._lord_in_danger(with_band())
    assert council._lord_in_danger(with_band(comes=True))
    # one of twenty stands inside her radius, the others just outside it
    assert council._lord_in_danger(with_band(at_her_keep=True))


def test_who_stands_at_her_keep_and_is_in_a_band_is_counted_once():
    holds = held_up_to({LORD: 1, ARCHER: len(ARCHERS)})
    seen = picture(MEN, others=monks_at_her_keep(holds))
    theirs = [unit["nr"] for unit in seen["threats"][HERS]]
    twice = dict(seen, bands=[{"at_her_keep": True, "comes": True, "units": theirs}])
    assert len(theirs) == holds and not on_guard(MEN)._lord_in_danger(twice)


def test_an_enemy_her_men_cannot_get_at_still_counts_against_her_lord():
    holds = held_up_to({LORD: 1, ARCHER: len(ARCHERS)})
    council = on_guard(MEN)
    seen = picture(MEN, others=monks_at_her_keep(holds + 1))
    council.out_of_reach = {unit["nr"] for unit in seen["threats"][HERS]}
    # also when her picture tells of no band they belong to
    assert council._lord_in_danger(dict(seen, bands=[]))


def test_without_the_kinds_of_her_men_she_cannot_reckon_it_and_everybody_goes():
    council = on_guard(MEN)
    seen = picture(MEN, others=[raider(701, tiles=9)])
    assert council._lord_in_danger(dict(seen, kinds={}))


def test_when_no_squad_of_hers_wins_against_an_enemy_everybody_goes_as_before():
    council = on_guard((101,))
    orders = short(council.decide(picture((101,), others=[raider(701, tiles=9)])))
    # one monk does not win against one monk: no squad, so the old way
    assert orders == [("attack", [101], 701)]


def test_of_the_squads_that_win_she_takes_the_one_that_loses_least_and_of_those_the_smallest():
    seen = picture(MEN)
    # two monks win against one and lose nobody: the third and fourth stay
    assert army.fewest(seen, [101, 102, 103, 104], {MONK: 1}) == [101, 102]
    # one alone does not win: no squad
    assert army.fewest(seen, [101], {MONK: 1}) is None
    # the order she is given is the order they go in
    assert army.fewest(seen, [104, 103, 102, 101], {MONK: 1}) == [104, 103]
    his, fallen = {MONK: 3}, {}
    for number in (4, 5, 6, 7):
        left, theirs = army.battle.fight({MONK: number}, his, army.FIGHT)
        assert not theirs
        fallen[number] = number - sum(left.values())
    assert fallen == {4: 1, 5: 1, 6: 1, 7: 0}
    # with six of them one falls in any squad that wins: the smallest of these
    assert army.fewest(seen, MEN[:6], his) == MEN[:4]
    # with more of them seven lose nobody: no loss goes before few men
    assert army.fewest(seen, MEN, his) == MEN[:7]


def test_who_stands_beside_her_lord_stays_there_while_the_others_are_enough():
    council = army.Council()
    orders = council.decide(by_her_lord(men=2, others=[raider(701, tiles=9)]))
    attacks = [o["units"] for o in orders if o["verb"] == "attack"]
    # 101 and 102 are the two he needs beside him; of the other two one swordsman wins against a monk and loses nobody
    assert attacks == [[103]]
    assert [o["units"] for o in orders if o["because"]["reason"] == "guards_lord"] == [[101, 102]]
    # when nobody else is at home, one of those beside him goes - one, not all of them
    alone = army.Council()
    orders = alone.decide(by_her_lord(men=4, others=[raider(701, tiles=9)]))
    assert [o["units"] for o in orders if o["verb"] == "attack"] == [[101]]


def test_slaves_among_the_enemies_at_her_keep_are_answered_once():
    # the checker of 29.12.2026: with a fighter among them the slaves got their men, and then as many again (_douse)
    both = [raider(701, tiles=15, kind=SLAVE), raider(702, tiles=9)]
    seen = dict(picture(MEN, others=both), torches=both[:1])
    attacks = [
        (len(men), foe) for verb, men, foe in short(on_guard(MEN).decide(seen)) if verb == "attack"
    ]
    assert sorted(attacks) == [(1, 701), (2, 702)]


def test_while_her_lord_holds_her_men_still_go_out_to_a_band_at_her_farms():
    # `busy` is for the case that everybody is needed at her keep; one enemy there does not stop a sortie
    council = on_guard(MEN)
    calls = []
    council._sortie = lambda s, taken, busy: calls.append(busy) or []
    council.decide(picture(MEN, others=[raider(701, tiles=9)]))
    council.decide(picture(MEN, others=monks_at_her_keep(12), tick=EARLY + 100))
    assert calls == [False, True]


def test_her_strikes_hear_whether_everybody_is_needed_at_her_keep():
    council, heard = on_guard(MEN), []
    decide = council.strikes.decide
    council.strikes.decide = lambda s: heard.append(s["held_at_home"]) or decide(s)
    council.decide(picture(MEN))
    council.decide(picture(MEN, others=[raider(701, tiles=9)], tick=EARLY + 100))
    council.decide(picture(MEN, others=monks_at_her_keep(12), tick=EARLY + 200))
    assert heard == [False, False, True]


def test_while_her_lord_holds_the_help_for_an_ally_goes_on_beside_the_defence():
    # until 29.12.2026 an enemy at her keep took everybody, so nobody was left for an ally; now two go at him and the third helps
    council = on_guard()
    council.decide(picture(others=[raider(701, ALLY)]))
    orders = council.decide(picture(others=[raider(701, ALLY), raider(702)]))
    assert [(o["mode"], len(o["units"])) for o in orders if o["mode"] in ("defend", "help")] == [
        ("defend", 2),
        ("help", 1),
    ]
    assert council.mode == "defend"


def test_a_new_shooter_hears_his_first_order_as_a_click_until_the_game_counts_him_as_a_recruit_no_more():
    # 29.12.2026: two of them stood at the post from tick 2,400 to 13,277; the game had led them back there after her order
    council = army.Council()

    def look(tick, recruits):
        orders = council.decide(dict(picture((), tick=tick), recruits=recruits))
        return [
            (o["verb"], o["units"], o.get("first", False))
            for o in orders
            if set(o["units"]) & set(ARCHERS)
        ]

    assert look(EARLY, [902]) == [("guard", [902], True), ("guard", [901], False)]
    looks = [look(EARLY + 10 * n, [902]) for n in range(1, 8)]
    again = [orders for orders in looks if orders]
    assert again and all(orders == [("guard", [902], True)] for orders in again), (
        "he hears it again"
    )
    assert [] in looks, "but not at every look"
    assert [look(EARLY + 100 + 10 * n, []) for n in range(5)] == [[]] * 5


# --- her shooters at home stand in a ring around her keep (29.12.2026, backlog #400) ---


@pytest.mark.parametrize("number", [2, 3, 4, 8, 14])
def test_nobody_passes_unseen_between_two_of_the_ring_and_each_reaches_all_of_it(number):
    tiles = army.ring(HOME, number, 54)
    assert len(set(tiles)) == number
    sees = situation.ASSASSIN_SEEN
    for one, other in zip(tiles, tiles[1:] + tiles[:1], strict=True):
        assert math.dist(one, other) <= 2 * sees + 1.5  # tiles are whole numbers
    assert max(math.dist(a, b) for a in tiles for b in tiles) <= 54 + 1.5
    # as far out as that allows
    out = math.dist(tiles[0], HOME)
    assert out == pytest.approx(min(sees / math.sin(math.pi / number), 27), abs=1)
    assert army.ring(HOME, 1, 54) == []


def ringed(archers=8, **more):
    units = [unit(901 + n, HERS, ARCHER, HOME) for n in range(len(ARCHERS), archers)]
    return dict(picture((), others=units, **more), ground=list)


def in_ring(orders):
    return {
        nr: o["to"] for o in orders if o["because"]["reason"] == "rings_home" for nr in o["units"]
    }


def test_her_shooters_at_home_stand_in_a_ring_and_go_back_onto_the_keep_when_somebody_comes():
    council = army.Council()
    seen = ringed()
    ranged = seen["army"]["ranged"]
    posts = in_ring(council.decide(seen))
    assert sorted(posts) == ranged and set(posts.values()) == set(
        army.ring(HOME, len(ranged), seen["reach"])
    )
    host = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 30 + i % 5)) for i in range(20)]
    units = [unit(nr, HERS, ARCHER, posts[nr]) for nr in posts if nr not in ARCHERS]
    comes = dict(picture((), others=[*units, *host], tick=EARLY + 40), ground=list)
    orders = council.decide(comes)
    assert ("guard", ranged, HOME) in short(orders) and council.ring == {}


TOWER = [off(HOME, 12 + n) for n in range(9)]  # the places for archers on a tower of hers


def on_tower(orders):
    return {
        nr: o["to"] for o in orders if o["because"]["reason"] == "mans_tower" for nr in o["units"]
    }


def test_whoever_is_more_than_the_ring_needs_goes_up_her_tower_one_to_a_place():
    council = army.Council()
    seen = dict(ringed(army.AROUND + 5), towers=TOWER)
    ranged = seen["army"]["ranged"]
    orders = council.decide(seen)
    up = on_tower(orders)
    assert len(up) == len(ranged) - army.AROUND and sorted(up.values()) == sorted(TOWER[: len(up)])
    assert sorted([*up, *in_ring(orders)]) == ranged and not set(up) & set(in_ring(orders))
    # no more of them than there are places, and nobody while the ring needs them all
    many = army.Council().decide(dict(ringed(army.AROUND + 20), towers=TOWER))
    assert sorted(on_tower(many).values()) == sorted(TOWER)
    assert on_tower(army.Council().decide(dict(ringed(army.AROUND), towers=TOWER))) == {}


def test_who_is_on_a_tower_stays_there_whoever_comes_and_comes_down_when_it_falls():
    council = army.Council()
    seen = dict(ringed(army.AROUND + 5), towers=TOWER)
    up = on_tower(council.decide(seen))
    places = {nr: up.get(nr, HOME) for nr in seen["army"]["ranged"]}
    hers = [unit(nr, HERS, ARCHER, at) for nr, at in places.items() if nr not in ARCHERS]
    host = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 30 + i % 5)) for i in range(20)]
    comes = dict(picture((), others=[*hers, *host], tick=EARLY + 40), ground=list, towers=TOWER)
    told = {nr for order in council.decide(comes) for nr in order["units"]}
    assert council.aloft == up and not told & set(up)
    fallen = dict(picture((), others=hers, tick=EARLY + 80), ground=list, towers=[])
    council.decide(fallen)
    assert council.aloft == {} and set(up) <= set(council.ring) | set(council.given)


def test_archers_for_her_towers_are_her_last_need():
    s = castle(archers=army.AROUND, gold=99999)  # source: made up for this test
    assert army.needs(s) == []
    (need,) = army.needs(dict(s, tower_posts=9))
    assert (need["purpose"], need["unit_type"], need["missing"]) == ("tower", ARCHER, 9)
    assert army.needs(dict(castle(archers=army.AROUND + 9, gold=99999), tower_posts=9)) == []
    last = army.needs(dict(s, tower_posts=9, moat_men=7))[-1]
    assert last["purpose"] == "tower"


def test_a_place_in_the_ring_an_enemy_shooter_reaches_or_nobody_gets_to_stays_empty():
    first = army.ring(HOME, 8, 54)[0]
    blocked = dict(ringed(), ground=lambda tiles: [None if t == first else t for t in tiles])
    posts = in_ring(army.Council().decide(blocked))
    assert first not in posts.values() and sorted(posts) == blocked["army"]["ranged"]
    out = tuple(HOME[a] + 3 * (first[a] - HOME[a]) for a in (0, 1))
    shot_at = ringed()
    shot_at["shooters"] = [(out, 54)]
    posts = in_ring(army.Council().decide(shot_at))
    assert first not in posts.values() and posts
    # without the ground, or nowhere to stand: on her keep
    for ground in (None, lambda tiles: [None] * len(tiles)):
        orders = army.Council().decide(dict(ringed(), ground=ground))
        assert in_ring(orders) == {} and ("guard", shot_at["army"]["ranged"], HOME) in short(orders)


def test_a_few_crossbowmen_who_come_at_her_do_not_keep_all_her_men_at_home():
    # replay of 29.12.2026: 53 men free, a few crossbowmen at her houses on their way to her, and nobody went for nine looks
    enough = on_guard(MEN)._enough
    many = list(range(300, 353))
    s = {"kinds": dict.fromkeys(many, ASSASSIN) | dict.fromkeys(MEN, MONK)}
    squad = enough(s, [], many, {23: 5}, unhurt=True, far=20)
    assert squad and len(squad) < len(many)
    # an even fight hand to hand is still one she waits for at her keep
    assert enough(s, [], MEN, {MONK: len(MEN)}, unhurt=True, far=20) is None


def test_her_shooters_at_her_keep_are_no_help_against_those_at_a_farm_far_away():
    guard = ARCHERS_HOME
    quiet = castle(archers=guard, tick=EARLY)
    torn = at_farm([unit(990 + i, 4, SWORDSMAN, FAR_FARM) for i in range(3)])
    (far_off,) = [n for n in army.needs(dict(quiet, **torn)) if n["purpose"] == "defence"]
    assert army.battle.wins({far_off["unit_type"]: far_off["missing"]}, {SWORDSMAN: 3}, army.FIGHT)
    comes = {"approaching": {4: 3}, "approaching_kinds": {4: {SWORDSMAN: 3}}}
    assert army.battle.wins({ARCHER: guard}, {SWORDSMAN: 3}, army.FIGHT)
    assert [n for n in army.needs(dict(quiet, **comes)) if n["purpose"] == "defence"] == []


def test_whom_she_raises_is_who_takes_the_smallest_part_of_her_gold_and_her_peasants():
    his = {SWORDSMAN: 10}
    rich, many = army.cheapest(his, {}, 0, 100000, 20), army.cheapest(his, {}, 0, 800, 1000)
    for kind, number in (rich, many):
        assert army.battle.wins({kind: number}, his, army.FIGHT)
    # with gold to spare as few peasants as can be, with peasants to spare as little gold
    assert rich[1] == min(army.battle.needed(his, kind, army.FIGHT) for kind in army.PRICE)
    assert many[1] * army.PRICE[many[0]] == min(
        army.battle.needed(his, kind, army.FIGHT) * price for kind, price in army.PRICE.items()
    )
    # nobody is missing beside those who win already
    assert army.cheapest(his, {SWORDSMAN: 30}, 0, 800, 20)[1] == 0


# --- her shooters go along with a strike at houses (29.12.2026, escort.py, backlog #400) ---


def covering(bowman=ARCHER, at=(225, 185), extra=(), council=None, near=22, **more):
    """(her council, its orders): her assassins have gathered at a castle, three archers stand beside the house there, and eight
    shooters of hers stand `at` one tile, half the way to it."""
    council, there = council or striking(), off(KEEPS[NEAREST], near)
    x, y = HIS_GRANARY[-1]
    theirs = [unit(961 + n, NEAREST, bowman, (x + 6, y + n)) for n in range(3)]
    hers = [unit(901 + n, HERS, ARCHER, at) for n in range(8)]
    seen = picture((), others=assassins(at=there) + theirs + hers + list(extra), ranged=(), **more)
    return council, council.decide(dict(with_houses(seen, HIS_GRANARY), ground=list))


def harrying(**more):
    """(her council, its orders): four mounted archers of hers at home, and six farmers of an enemy who stand away from his keep."""
    council, field = army.Council(), off(KEEPS[NEAREST], 70)
    mounted = [unit(901 + n, HERS, army.riders.RIDER, HOME) for n in range(4)]
    farmers = [unit(981 + n, NEAREST, 13, (field[0] + n, field[1])) for n in range(6)]
    seen = picture((), others=mounted + farmers, ranged=(), **more)
    return council, council.decide(dict(seen, ground=list))


def test_her_mounted_archers_ride_at_the_farmers_of_an_enemy_and_get_no_other_order():
    council, orders = harrying()
    assert council.trouble == []
    (order,) = [o for o in orders if set(o["units"]) & {901, 902, 903, 904}]
    assert (order["mode"], order["verb"], order["because"]["reason"]) == (
        "strike",
        "move",
        "harries",
    )
    assert order["because"]["place"] == NEAREST and council.riders.out == set(order["units"]) == {
        901,
        902,
        903,
        904,
    }


def test_her_riders_who_are_out_are_not_offered_to_the_strike():
    council, orders = harrying()
    offered = []
    council.escort.decide = lambda _s, _squads, _prey, men, _holds: offered.append(set(men)) or []
    field = off(KEEPS[NEAREST], 70)
    mounted = [unit(901 + n, HERS, army.riders.RIDER, HOME) for n in range(4)]
    farmers = [unit(981 + n, NEAREST, 13, (field[0] + n, field[1])) for n in range(6)]
    council.decide(dict(picture((), others=mounted + farmers, ranged=()), ground=list))
    assert council.riders.out and offered == [set()]


def test_nobody_leads_her_riders_home_while_they_are_out():
    for out in (True, False):
        council, field = army.Council(), off(KEEPS[NEAREST], 70)
        council._way_home = lambda _scene, _kind, _here, goal, *_: (goal, [goal], ())
        mounted = [unit(901 + n, HERS, army.riders.RIDER, off(HOME, 60)) for n in range(4)]
        farmers = [
            unit(981 + n, NEAREST, 13, (field[0] + n, field[1])) for n in range(6 if out else 0)
        ]
        seen = picture((), others=mounted + farmers, ranged=())
        council.decide(dict(seen, ground=list, scene=lambda: None))
        assert council.trouble == [] and bool(council.riders.out) == out
        assert set(council.led) == (set() if out else {901, 902, 903, 904})


def test_her_shooters_go_along_with_a_strike_at_the_archer_beside_the_house():
    council, orders = covering()
    assert council.trouble == []
    (order,) = [o for o in orders if o["because"]["reason"] == "covers_strike"]
    assert (order["mode"], order["verb"], order["because"]["place"]) == ("strike", "move", NEAREST)
    assert set(order["units"]) == council.escort.out and council.escort.plan.foe in range(961, 964)
    # the others keep her keep, and nobody hears two orders
    told = [nr for o in orders for nr in o["units"]]
    assert len(told) == len(set(told))
    assert council.strikes.covered == council.escort.covers and NEAREST in council.escort.covers


def test_her_shooters_stay_when_nobody_shoots_there_or_it_does_not_pay_or_somebody_comes_at_her():
    council, orders = covering(bowman=SWORDSMAN)
    assert council.escort.out == set() and orders
    # nor when the way is so long that three archers are not worth it
    assert covering(at=HOME)[0].escort.out == set()
    council, _ = covering()
    assert council.escort.out
    covering(council=council, extra=[raider(702)], tick=EARLY + 30)
    assert council.escort.out == set()


def test_her_assassins_wait_out_of_sight_while_her_shooters_shoot_theirs_down(monkeypatch):
    # a castle where nothing is worth more than the three archers
    monkeypatch.setattr(army.raid, "WHOLE", frozenset())

    def does(covered, shot_at=()):
        council = striking()
        council.strikes.covered, council.strikes.shot_at = covered, set(shot_at)
        covering(council=council, near=40)
        ((_, thought),) = council.strikes.thoughts
        return thought.does

    # by themselves they hunt the three; whom her shooters see to they leave to these
    three = range(961, 964)
    # With the health of only the men at this house the original offer no longer pays.
    assert does({}, three) == "wait"
    monkeypatch.setitem(
        army.raid.WORTH, 19, 300
    )  # source: synthetic profitable granary for the escort comparison
    assert does({}) == "hunt" and does({}, three) == "wave"
    assert does({NEAREST: (10.0, 1000.0)}, three) == "covered"
    assert does({4: (10.0, 1000.0)}, three) == "wave"  # that is at another castle
    council, _ = covering()
    assert council.strikes.shot_at == council.escort.shoots_at == set(three)


# --- the way home ---

AWAY = (HOME[0] + 100, HOME[1])  # out on the meadow
KINDS = [army.ASSASSIN, SLAVE, ARCHER, MONK]


def out_there(kind, foes=()):
    """A man of this kind out there who has nothing to do, and what lights tiles before him: (her council after its first look at
    him, the picture, burns(tiles))."""
    land = Ground((120, 200), (300, 330))
    seen = dict(
        picture(melee=(), ranged=(), others=[unit(777, HERS, kind, AWAY), *foes]), houses={}
    )
    seen["scene"] = land.looks(seen)
    seen["scene"]()
    council = army.Council()
    council._strike = lambda _s: []  # his strike is over, as when the lord he went at has fallen

    def burns(tiles):
        land.lines.map.fires("x y\n" + "".join("%d %d\n" % tile for tile in tiles))
        seen["scene"] = land.looks(seen)

    burns([])
    council.decide(seen)
    assert council.trouble == [] and council.given[777][0] in ("guard", "move")
    return council, seen, burns


def walked_home(council, seen, kind):
    """Every tile he comes over whom her quick hand leads from turn to turn."""
    way = [AWAY]
    for turn in council.weaves()[777]:
        way += seen["scene"]().way(kind, way[-1], turn).tiles[1:]
    return way


@pytest.mark.parametrize("kind", KINDS)
def test_whoever_goes_home_is_led_around_ground_that_catches_fire_before_him(kind):
    council, seen, burns = out_there(kind)
    assert council.weaves() == {}, "nothing hits him: the game's own way will do"
    before = seen["scene"]().way(kind, AWAY, tuple(council.given[777][1])).tiles
    burns(before[3:9])
    council.decide(dict(seen, tick=EARLY + 40))
    way = walked_home(council, seen, kind)
    planned = council.led[777][1]
    assert not any(map(seen["scene"]().burns, [*way, *planned]))
    assert army.distance(way[-1], council.given[777][1]) <= 1
    # and the fire goes on to where he is led now
    burns([*before[3:9], *planned[5:8]])
    council.decide(dict(seen, tick=EARLY + 80))
    way = [*walked_home(council, seen, kind), *council.led[777][1]]
    assert not any(map(seen["scene"]().burns, way))


@pytest.mark.parametrize("kind", KINDS)
def test_whoever_goes_home_under_arrows_turns_every_other_tile(kind):
    council, seen, _burns = out_there(kind, [unit(700, 4, ARCHER, (AWAY[0] + 18, AWAY[1]))])
    scene, way = seen["scene"](), walked_home(council, seen, kind)
    harm = scene.harm if kind == army.ASSASSIN else scene.seen_by_all().harm
    way = way[: max(n for n, tile in enumerate(way) if harm(tile)) + 1]
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise(way)]
    runs = [steps[n : n + army.weave.LEG + 1] for n in range(len(steps) - army.weave.LEG)]
    # the last of them lead him out of it
    assert len(runs) > army.weave.LEG and all(len({*run}) > 1 for run in runs[: -army.weave.LEG])


def test_who_is_led_home_hears_no_other_order_until_he_is_there():
    council, seen, burns = out_there(SLAVE)
    burns([(AWAY[0] - 5, AWAY[1])])
    council.decide(dict(seen, tick=EARLY + 40))
    for n in range(2, 2 * army.UNHEARD + 3):
        # he walks to one of his turns, and not to where her council has sent him
        aside = dict(seen, tick=EARLY + 40 * n, goes={777: (AWAY[0], AWAY[1] - 9)}, idle=[777])
        aside["positions"] = {**seen["positions"], 777: (AWAY[0], AWAY[1] - 1)}
        assert not [one for one in council.decide(aside) if 777 in one["units"]]
        assert 777 in council.weaves()
    there = dict(aside, positions={**seen["positions"], 777: council.given[777][1]})
    council.decide(dict(there, tick=aside["tick"] + 40))
    assert council.weaves() == {}


# --- her own lord fights ---

WHOLE = army.FIGHT["health"][LORD]


def his_lord(tiles=3):
    return unit(LORD_NR, NEAREST, LORD, off(HOME, tiles))


def her_lord(others=(), health=WHOLE, at=HOME, his=WHOLE, melee=(), **more):
    """What she sees with her own lord and what he and the lord of place 3 have left."""
    seen = picture(melee, others=others, **more)
    lord = dict(unit(1, HERS, LORD, at), health=health)
    return dict(seen, lord_unit=lord, lords_health={HERS: health, NEAREST: his})


def of_her_lord(orders):
    return [(o["verb"], o["because"]["reason"]) for o in orders if o["units"] == [1]]


FIGHTS, RETURNS = ("attack", "lord_fights"), ("guard", "lord_returns")


def test_her_lord_goes_himself_at_a_lord_at_her_keep_who_is_nearly_beaten():
    council = army.Council()
    orders = council.decide(her_lord([his_lord()], his=WHOLE / 10))
    assert of_her_lord(orders) == [FIGHTS]
    [order] = [o for o in orders if o["units"] == [1]]
    assert (order["target"], order["because"]["place"], order["lord"]) == (LORD_NR, NEAREST, True)
    # once, as every order
    assert of_her_lord(council.decide(her_lord([his_lord()], his=WHOLE / 10))) == []


def test_her_lord_stays_when_he_would_keep_less_than_half_of_his_health_in_a_bad_case():
    # a lord with half of his health would leave him half of his own as reckoned, but not when it goes badly
    assert of_her_lord(army.Council().decide(her_lord([his_lord()], his=WHOLE / 2))) == []
    # neither does he go when he is hurt himself already, nor when more stand there than he beats
    hurt = her_lord([his_lord()], health=WHOLE / 2, his=WHOLE / 10)
    assert of_her_lord(army.Council().decide(hurt)) == []
    many = [his_lord()] + [raider(700 + n, tiles=4, kind=75) for n in range(3)]
    assert of_her_lord(army.Council().decide(her_lord(many, his=WHOLE / 10))) == []


def test_what_a_lord_has_left_whom_nobody_has_read_counts_as_all_of_it():
    seen = her_lord([his_lord()], his=WHOLE / 10)
    assert of_her_lord(army.Council().decide(dict(seen, lords_health={}))) == []


def test_her_lord_goes_at_the_slaves_nobody_else_goes_at_and_leaves_them_to_her_men():
    slaves = [raider(700 + n, kind=SLAVE) for n in range(3)]
    assert of_her_lord(army.Council().decide(her_lord(slaves))) == [FIGHTS]
    council = army.Council()
    orders = council.decide(her_lord(slaves, melee=MEN))
    taken = {o["target"] for o in orders if o["verb"] == "attack" and o["units"] != [1]}
    theirs = [o for o in orders if o["units"] == [1]]
    assert taken and not {o["target"] for o in theirs} & taken


def test_her_lord_goes_back_when_it_tips_and_when_nobody_is_left():
    down = off(HOME, army.KEEP_TILES + 1)
    for later in (
        her_lord([his_lord()], health=WHOLE / 2, at=down, his=WHOLE / 10),
        her_lord(at=down),
    ):
        council = army.Council()
        council.decide(her_lord([his_lord()], his=WHOLE / 10))
        orders = council.decide(later)
        assert of_her_lord(orders) == [RETURNS]
        [back] = [o for o in orders if o["units"] == [1]]
        assert back["at"] == HOME and back["first"]  # as a click, which takes him out of a fight
        assert of_her_lord(council.decide(later)) == []
        # at home he hears nothing more, and the next time he goes again
        assert of_her_lord(council.decide(her_lord())) == []
        assert of_her_lord(council.decide(her_lord([his_lord()], his=WHOLE / 10))) == [FIGHTS]


def test_her_lord_does_not_go_to_other_castles():
    assert of_her_lord(army.Council().decide(her_lord([THE_LORD], his=1))) == []


def test_everybody_has_a_task_at_every_picture_also_who_hears_nothing_new():
    """The eye shows of each of her fighters what he is there for (ai/eye/scene.py): an order goes out once, the task stays."""
    council = army.Council()
    assert council.tasks == {}
    first = council.decide(picture())
    everybody = {101, 102, 103, *ARCHERS}
    assert council.tasks.keys() == everybody
    for reason, verb, aim in council.tasks.values():
        assert reason in army.REASONS and verb in army.AIM and aim
    assert first and council.decide(picture()) == []  # nothing new to say
    assert council.tasks.keys() == everybody
    council.decide(picture(melee=(101,)))
    assert council.tasks.keys() == {101, *ARCHERS}  # who has fallen has none any more


def test_slaves_who_only_widen_her_moat_become_peasants_when_assassins_are_missing():
    """In the matches of 01.01.2027 at a Saladin 30 slaves dug on for 8,000 ticks behind a row that held already."""
    at = {nr: off(HOME, nr - 200) for nr in range(201, 231)}
    strikes = {"purpose": "strike", "unit_type": army.ASSASSIN, "missing": 40}
    s = {"me": HERS, "positions": at, "home": HOME, "threats": {}, "gold": 30000}
    crew = sorted(at)
    assert army.to_disband(s, [strikes], crew, 0) == [201, 202, 203, 204, 205]
    assert army.to_disband(s, [strikes], crew, 3) == [201, 202], "three peasants are there"
    assert army.to_disband(s, [strikes | {"missing": 1}], crew, 0) == [201]
    assert army.to_disband(s | {"gold": army.PRICE[army.ASSASSIN]}, [strikes], crew, 0) == [201]
    nobody = ([], [strikes | {"purpose": "moat"}], [strikes | {"unit_type": army.SLAVE}])
    assert all(army.to_disband(s, needs, crew, 0) == [] for needs in nobody)
    under_attack = s | {"threats": {HERS: [901]}}
    assert army.to_disband(under_attack, [strikes], crew, 0) == []
