"""SamurAI's army (ai/brain/army.py): whom she recruits, and the orders of her council.

Four places as in the team match of 24.12.2026: the human (1) and SamurAI (2) against SamurAI (3) and the Snake (4).
The pictures come from the real ai/brain/situation.py, so the two files are tested together."""

import importlib.util
from pathlib import Path

import pytest
from open_ground import Ground

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"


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
MONK, ARCHER, LORD = 37, 70, 55
SLAVE = situation.RAIDERS[0]
HERS, ALLY, NEAREST = 2, 1, 3  # the keep of place 3 is nearer to hers than the Snake's
HOME, FRONT = KEEPS[HERS], army.beside(KEEPS[HERS])
EARLY, LATE = 500, army.NO_LORD_ATTACK_BEFORE
STAGE = army.staging_tile(HOME, KEEPS[NEAREST])
ARCHERS = [901, 902]
HOST = list(range(101, 101 + army.ATTACK_SIZE))  # just enough melee units to attack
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


def recruit(**more):
    wanted = army.recruit(castle(**more))
    return wanted and wanted[:2]


def test_whom_she_can_recruit_workplaces_before_her_guard_and_an_alarm_before_workplaces():
    assert army.at_hand(castle(), 6, 4) == 2
    assert army.at_hand(castle(), 4, 17) < 0  # more workplaces wait than men sit at her fire
    quiet, comes = {NEAREST: 0, 4: 0}, {NEAREST: 0, 4: 3}
    assert army.at_hand(dict(castle(), approaching=quiet, torches=[]), 4, 17) < 0
    assert army.at_hand(dict(castle(), approaching=comes), 4, 17) == 4
    assert army.at_hand(dict(castle(), approaching=quiet, torches=[{"nr": 1}]), 4, 17) == 4


def test_she_recruits_nobody_without_a_mercenary_post():
    assert recruit(post=0) is None and recruit() is not None


def test_she_recruits_the_archers_of_the_guard_first_and_then_swordsmen_for_the_host():
    size = army.GUARD_SIZE
    assert recruit() == (70, army.WAVE)
    assert recruit(archers=size - 1) == (70, 1)
    assert recruit(archers=size) == (75, army.WAVE)


def test_every_recruit_is_for_a_need_that_is_open_and_the_order_names_it():
    # Daniel 24.12.2026: "die einheiten haben ja eine intention sonst dürfen sie nicht gebaut werden"
    guard, host = army.GUARD_SIZE, army.ATTACK_SIZE
    kind, number, need = army.recruit(castle())
    assert need == {
        "purpose": "keep_guard",
        "unit_type": 70,
        "size": guard,
        "missing": guard,
        "against": None,
    }
    kind, number, need = army.recruit(castle(archers=guard, melee=host - 3))
    assert (kind, number) == (75, 3)
    assert need == {
        "purpose": "host",
        "unit_type": 75,
        "size": host,
        "missing": 3,
        "against": NEAREST,
    }


def test_gold_is_not_spent_on_a_later_need_while_her_most_urgent_one_waits(monkeypatch):
    # the guard of her keep comes first: while she cannot pay an archer she recruits no swordsman either, however
    # cheap he is - the gold would be gone when the archer is due
    monkeypatch.setitem(army.PRICE, 75, 10)
    short_of = army.GOLD_RESERVE + army.PRICE[ARCHER] - 1
    assert recruit(gold=short_of) is None
    assert recruit(gold=short_of, archers=army.GUARD_SIZE, melee=army.ATTACK_SIZE - 2) == (75, 2)


def test_with_her_guard_and_her_host_complete_she_recruits_nobody_however_much_gold_she_has():
    # team probes 9 and 10 (24.12.2026): she recruited swordsmen without end, 51 melee units at tick 12000
    guard, host = army.GUARD_SIZE, army.ATTACK_SIZE
    assert recruit(gold=99999, archers=guard, melee=host) is None
    assert recruit(gold=99999, archers=guard, melee=host - 1) == (75, 1)
    assert army.needs(castle(archers=guard, melee=host)) == []


def test_her_host_is_raised_to_what_stands_at_his_castle_and_only_when_her_gold_pays_all_of_it_at_once():
    guard, host, price = army.GUARD_SIZE, army.ATTACK_SIZE, army.PRICE[75]
    strong = castle(archers=guard, melee=host, enemy_fighters=host + 10)
    assert army.strike_size(strong, NEAREST) == host + 10
    assert army.needs(strong)[0]["missing"] == 10
    weak = castle(archers=guard, melee=host, enemy_fighters=3)
    assert army.strike_size(weak, NEAREST) == host and army.needs(weak) == []
    # what he has sent away does not stand in her way: as many as stand at his castle now
    away = dict(strong, defence={NEAREST: 5})
    assert army.strike_size(away, NEAREST) == host and army.needs(away) == []
    # the host is for the nearest enemy, whatever one farther away has
    assert army.target(strong) == NEAREST
    # team probe 17 (25.12.2026): two players of her kind raised each other man by man to 90 swordsmen who stood at
    # home. A host that is not complete stands idle: her gold has to pay all the missing ones at once
    short = dict(strong, gold=army.GOLD_RESERVE + 10 * price - 1)
    assert army.needs(short) == []
    assert army.needs(dict(short, gold=short["gold"] + 1))[0]["missing"] == 10
    # and against an enemy who answers her she does not raise it on (her starter: hold)
    assert army.needs(dict(strong, held=(NEAREST,))) == []
    assert army.needs(dict(strong, held=(4,)))[0]["missing"] == 10


def test_the_gold_for_the_host_she_would_raise_now_is_set_aside_from_the_time_it_is_due():
    guard, host, price = army.GUARD_SIZE, army.ATTACK_SIZE, army.PRICE[75]
    assert army.chest(castle(archers=guard, melee=host - 4)) == 4 * price
    # four short, people content: a peasant comes every 100 ticks, so those four are due 400 ticks before the day -
    # not at tick 8000, though a whole host could be due by then
    assert army.chest(castle(archers=guard, melee=host - 4, tick=8000)) == 0
    # no more than the fewest she goes against a lord with: a bigger host she raises when her gold pays all of it
    # (the third checker's P2, 25.12.2026: against 100 swordsmen 8240 gold lay locked and her economy bought nothing)
    assert army.chest(castle(archers=guard, melee=host, enemy_fighters=host + 10)) == 0
    assert army.chest(castle(archers=guard, enemy_fighters=100)) == host * price
    # while she holds against him she still saves for filling her host up to what she raised it to (the fourth
    # checker's Q8, 25.12.2026: "held" freed that gold, and after a lost host nothing was set aside)
    assert army.chest(dict(castle(archers=guard), held={NEAREST: host})) == host * price
    assert army.chest(dict(castle(archers=guard, melee=host), held={NEAREST: host})) == 0
    # with her people unhappy a peasant takes long and the host reads as due from the first tick: her start gold
    # stays free until a host can be due at all
    first = army.NO_LORD_ATTACK_BEFORE - host * army.ARRIVAL_CLOCK // max(army.ARRIVAL_STEPS)
    assert army.chest(castle(archers=guard, tick=first - 1, popularity=50)) == 0
    assert army.chest(castle(archers=guard, tick=first, popularity=50)) == host * price
    assert army.chest(castle(archers=guard, melee=host)) == 0  # complete
    assert army.chest(castle(archers=guard, coming=host)) == 0  # the ones on their way count
    assert army.chest(castle(archers=guard, tick=EARLY)) == 0  # not due yet
    assert army.chest(castle(archers=guard, alone=True)) == 0  # nobody to strike at


# what a wave of slaves is reckoned to bring now (ai/brain/raid.py, offer): from whom, gold for each, how many they are
PAYS = (NEAREST, 90.0, 9)


def test_she_recruits_slaves_for_a_squad_while_a_raid_is_reckoned_to_pay():
    # Daniel 25.12.2026: "[his words, kept local]"
    guard, size = army.GUARD_SIZE, PAYS[2]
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
    assert recruit(tick=EARLY, raid=PAYS)[0] == 70  # the guard of her keep comes first


def test_only_peasants_no_work_waits_for_become_slaves():
    guard, spare = army.GUARD_SIZE, army.SPARE
    assert recruit(archers=guard, tick=EARLY, raid=PAYS, idle=spare)[0] == SLAVE
    assert recruit(archers=guard, tick=EARLY, raid=PAYS, idle=spare - 1) is None


STRIKE = (
    NEAREST,
    15,
)  # the next strike as strike.Strikes.offer names it: at whom, and how many assassins


def after_guard(**more):
    """Her castle with its guard complete and a strike worth its price; `more` as castle() takes it, and what the starter
    adds about strikes."""
    about = {key: more.pop(key) for key in ("strikers_waiting", "strikes_sent") if key in more}
    seen = castle(**dict({"archers": army.GUARD_SIZE, "tick": EARLY}, **more))
    return dict(seen, strike=STRIKE, **about)


def test_the_assassins_of_the_first_strike_are_recruited_as_soon_as_no_work_waits_for_a_peasant():
    kind, number, need = army.recruit(after_guard())
    assert (kind, number) == (army.ASSASSIN, army.WAVE) and army.PRICE[kind] == 60
    assert need == {
        "purpose": "strike",
        "unit_type": army.ASSASSIN,
        "size": 15,
        "missing": 15,
        "against": NEAREST,
    }
    # with a peasant or two, and with gold for a man or two: his castle has fewest guards now
    assert army.recruit(after_guard(idle=1))[:2] == (army.ASSASSIN, 1)
    assert army.recruit(after_guard(gold=army.GOLD_RESERVE + 60))[:2] == (army.ASSASSIN, 1)
    # who waits at her keep and who is on his way there counts
    some = after_guard(strikers_waiting=12)
    some["coming"][army.ASSASSIN] = 2
    assert army.recruit(some)[:2] == (army.ASSASSIN, 1)
    assert "strike" not in [
        need["purpose"] for need in army.needs(after_guard(strikers_waiting=15))
    ]
    # her guard comes first, and the strike before a raid
    assert army.recruit(after_guard(archers=0))[0] == ARCHER
    order = [need["purpose"] for need in army.needs(after_guard(raid=PAYS))]
    assert order == ["strike", "raid"]


def test_a_later_strike_takes_only_peasants_she_can_spare_and_gold_for_all_of_them():
    pays = army.GOLD_RESERVE + 15 * army.PRICE[army.ASSASSIN]
    assert (
        army.recruit(after_guard(strikes_sent=15, gold=pays, idle=army.SPARE))[0] == army.ASSASSIN
    )
    assert army.recruit(after_guard(strikes_sent=15, gold=pays - 1, idle=army.SPARE)) is None
    assert army.recruit(after_guard(strikes_sent=15, gold=pays, idle=army.SPARE - 1)) is None
    # one that has begun is completed
    begun = after_guard(strikes_sent=15, strikers_waiting=5, gold=300, idle=1)
    assert army.recruit(begun)[:2] == (army.ASSASSIN, 1)


def test_an_army_on_its_way_to_her_is_met_before_a_strike_is_raised():
    s = dict(after_guard(melee=1), approaching={NEAREST: 3, 4: 0})
    s["approaching_kinds"] = {NEAREST: {SWORDSMAN: 3}}
    order = [need["purpose"] for need in army.needs(s)]
    assert order.index("defence") < order.index("strike")


def test_an_enemy_whose_castle_her_assassins_are_at_keeps_no_gold_of_hers_waiting():
    # probes of 26.12.2026: 560 gold lay for swordsmen against each Snake from tick 3000 to 8000
    s = after_guard(tick=EARLY)
    s["defence_kinds"] = {NEAREST: {SWORDSMAN: 12}, 4: {SWORDSMAN: 4}}
    assert army.watch_need(s)[1] == NEAREST
    assert army.watch_need(dict(s, engaged={NEAREST}))[1] == 4
    assert army.watch_need(dict(s, engaged={NEAREST, 4})) == (0, None, 0)


def test_her_assassins_do_not_count_as_men_of_her_host():
    s = castle(archers=army.GUARD_SIZE, melee=army.ATTACK_SIZE)
    assert "host" not in [need["purpose"] for need in army.needs(s)]
    s["kinds"] = {0: army.ASSASSIN, 1: army.ASSASSIN}
    (need,) = [need for need in army.needs(s) if need["purpose"] == "host"]
    assert need["missing"] == 2


def test_she_recruits_no_host_before_its_time_has_come():
    # the second checker's P4 and Daniel 25.12.2026 (nothing on a guess): swordsmen recruited at tick 1000 stand
    # idle until she may attack a lord. Her host is due so long before that tick as its peasants take to arrive -
    # at a popularity of 100 one comes every 100 ticks (the game's clock of arrivals: 4000 at 40 a tick)
    guard, host = army.GUARD_SIZE, army.ATTACK_SIZE
    assert army.ticks_per_peasant(100) == 100 and army.ticks_per_peasant(50) == 400
    assert army.ticks_per_peasant(49) is None  # below 50 nobody comes
    due = army.NO_LORD_ATTACK_BEFORE - host * 100
    assert recruit(archers=guard, tick=due - 1) is None
    assert recruit(archers=guard, tick=due) == (75, army.WAVE)
    # with half the host there, the other half is due half as long before
    half = army.NO_LORD_ATTACK_BEFORE - (host // 2) * 100
    assert recruit(archers=guard, melee=host // 2, tick=half - 1) is None
    assert recruit(archers=guard, melee=host // 2, tick=half) == (75, army.WAVE)
    # while nobody comes to her fire: from the tick on from which she may attack
    late = army.NO_LORD_ATTACK_BEFORE
    assert recruit(archers=guard, tick=late - 1, popularity=40) is None
    assert recruit(archers=guard, tick=late, popularity=40) == (75, army.WAVE)


def test_she_answers_an_army_that_has_left_its_castle_with_as_many_fighters():
    # two players of her kind recruited against each other from the first tick (team probe 13: 89 recruits for a host
    # that never set off), and against the Snake's army at its castle both spent their start gold by tick 3000 (team
    # probe 15). Now: as many fighters as her strongest enemy has in the field - her archers count -, at any tick
    guard = army.GUARD_SIZE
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


def test_swordsmen_the_game_took_already_count_for_the_host():
    guard, host = army.GUARD_SIZE, army.ATTACK_SIZE
    assert recruit(archers=guard, melee=host - 4, coming=4) is None
    assert recruit(archers=guard, melee=host - 4, coming=3) == (75, 1)


def test_without_an_enemy_there_is_nothing_a_host_would_be_for():
    assert recruit(archers=army.GUARD_SIZE, alone=True) is None
    assert recruit(alone=True) == (70, army.WAVE)  # her keep is guarded all the same


def test_while_her_guard_is_short_no_gold_goes_into_the_host():
    # the most urgent need first: an archer costs 75, a swordsman 80
    reserve = army.GOLD_RESERVE
    assert recruit(gold=reserve + 74, archers=1) is None


def test_the_gold_reserve_is_never_touched():
    reserve, guard, host = army.GOLD_RESERVE, army.GUARD_SIZE, army.ATTACK_SIZE
    assert recruit(gold=reserve + 74) is None
    assert recruit(gold=reserve + 75) == (70, 1)
    assert recruit(gold=reserve + 159, archers=guard, melee=host - 2) is None
    assert recruit(gold=reserve + 160, archers=guard, melee=host - 2) == (75, 2)
    assert recruit(gold=0) is None


def test_a_need_that_is_open_takes_every_peasant_at_her_fire():
    # the second checker's P1 (team probe 14): two peasants were kept back for workplaces, they came one at a time,
    # and each got a workplace before she had three - no swordsman until tick 7028 with 2764 gold
    assert recruit(idle=0) is None
    assert recruit(idle=1) == (70, 1)
    assert recruit(idle=3) == (70, 3)


# --- the council ---


def unit(nr, owner, kind, at):
    return {"nr": nr, "owner": owner, "type": kind, "x": at[0], "y": at[1]}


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
    return situation.read(view, None if blind else units, keeps, HERS)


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


def on_guard(melee=(101, 102, 103), **more):
    """A council whose units have their guard orders."""
    council = army.Council()
    council.decide(picture(melee, **more))
    return council


def assaulting():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    council.decide(picture(HOST, at=STAGE, tick=LATE + 1, others=[THE_LORD]))
    assert council.mode == "assault"
    return council


def test_with_nothing_going_on_the_melee_guards_beside_the_keep_and_the_archers_at_it():
    council = army.Council()
    assert short(council.decide(picture())) == [
        ("guard", [101, 102, 103], FRONT),
        ("guard", ARCHERS, HOME),
    ]
    assert council.mode == "guard"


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


def test_when_the_attacked_enemy_is_gone_the_next_one_is_attacked():
    council = on_guard()
    council.decide(picture(others=[raider(701, tiles=4), raider(702, tiles=9)]))
    orders = council.decide(picture(others=[raider(702, tiles=9)]))
    assert short(orders) == [("attack", [101, 103], 702)]  # 102 was at him already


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
    # four monks against his three: as many of hers go as it takes to win beside them
    four = [raider(701 + i, ALLY, tiles=5 + i) for i in range(4)]
    takes = army.battle.needed({MONK: 4}, SWORDSMAN, army.FIGHT, beside=beside_him)
    assert 0 < takes <= 3
    assert short(council.decide(picture(others=four + his))) == [
        ("move", [101, 102, 103][:takes], army.beside(KEEPS[ALLY]))
    ]


def test_the_help_for_an_ally_is_reckoned_as_a_fight_not_by_heads():
    # Daniel's match of 25.12.2026: "Am Bergfried von Platz 1 stehen 10 Feinde und 9 eigene Kämpfer. Sie schickt 1
    # von 45 Nahkämpfern zu Hilfe." - ten swordsmen beside nine archers are no even match
    his = [unit(801 + i, ALLY, ARCHER, KEEPS[ALLY]) for i in range(9)]
    ten = [unit(701 + i, 4, SWORDSMAN, off(KEEPS[ALLY], 3 + i % 4)) for i in range(10)]
    takes = army.battle.needed({SWORDSMAN: 10}, SWORDSMAN, army.FIGHT, beside={ARCHER: 9})
    assert takes > 1
    council = on_guard(HOST)
    orders = council.decide(picture(HOST, others=ten + his))
    assert [(o["verb"], len(o["units"])) for o in orders] == [("move", min(takes, len(HOST)))]
    # without the kinds of the units she counts heads, as before: ten against nine, one of hers
    bare = dict(picture(HOST, others=ten + his), guard_kinds={})
    assert [len(o["units"]) for o in on_guard(HOST).decide(bare)] == [1]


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


def test_a_threat_at_home_goes_before_the_help_for_an_ally():
    council = on_guard()
    council.decide(picture(others=[raider(701, ALLY)]))
    orders = council.decide(picture(others=[raider(701, ALLY), raider(702)]))
    assert short(orders) == [("attack", [101, 102, 103], 702)]
    assert council.mode == "defend"


def test_without_melee_units_an_ally_in_danger_changes_nothing():
    council = on_guard(())
    assert council.decide(picture((), others=[raider(701, ALLY)])) == []


def test_before_daniels_tick_nobody_marches():
    council = on_guard(HOST)
    assert council.decide(picture(HOST, tick=LATE - 1, others=[THE_LORD])) == []
    assert council.mode == "guard"
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    assert council.mode == "march"


def test_with_too_few_melee_units_she_does_not_march():
    council = on_guard(HOST[1:])
    assert council.decide(picture(HOST[1:], tick=LATE, others=[THE_LORD])) == []


def test_the_march_leads_to_a_tile_before_the_nearest_enemy_keep_and_is_ordered_once():
    council = on_guard(HOST)
    orders = council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    assert short(orders) == [("move", HOST, STAGE)]
    assert army.distance(STAGE, KEEPS[NEAREST]) == army.STAGING
    on_the_way = picture(HOST, at=(200, 200), tick=LATE + 100, others=[THE_LORD])
    assert council.decide(on_the_way) == [] and council.mode == "march"


def test_of_two_enemy_keeps_equally_far_the_lower_place_is_the_goal():
    keeps = {2: (100, 100), 3: (100, 200), 4: (200, 100)}
    council = on_guard(HOST, keeps=keeps)
    orders = council.decide(picture(HOST, at=(100, 100), tick=LATE, keeps=keeps))
    assert short(orders) == [("move", HOST, (100, 200 - army.STAGING))]


def test_at_the_tile_before_the_keep_the_enemy_lord_is_attacked_and_they_stay_at_it():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    orders = council.decide(picture(HOST, at=STAGE, tick=LATE + 1, others=[THE_LORD]))
    assert short(orders) == [("attack", HOST, LORD_NR)] and council.mode == "assault"
    # at the keep they are far from the tile again: no way back, no second order
    at_the_lord = picture(HOST, at=KEEPS[NEAREST], tick=LATE + 2, others=[THE_LORD])
    assert council.decide(at_the_lord) == [] and council.mode == "assault"


def test_a_few_who_fell_behind_do_not_hold_the_others_back():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    s = picture(HOST, at=STAGE, tick=LATE + 1, others=[THE_LORD])
    s["positions"].update(dict.fromkeys(HOST[:3], HOME))
    council.decide(s)
    assert council.mode == "assault"


def test_a_lord_the_list_does_not_name_is_looked_for_at_his_keep():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE))
    orders = council.decide(picture(HOST, at=STAGE, tick=LATE + 1))
    assert short(orders) == [("move", HOST, army.beside(KEEPS[NEAREST]))]
    assert council.mode == "march"
    seen = picture(HOST, at=KEEPS[NEAREST], tick=LATE + 2, others=[THE_LORD])
    assert short(council.decide(seen)) == [("attack", HOST, LORD_NR)]


def test_losses_do_not_turn_the_assault_around_and_recruits_guard_at_home():
    council = assaulting()
    left = HOST[2:] + [300]
    s = picture(left, at=KEEPS[NEAREST], tick=LATE + 2, others=[THE_LORD])
    assert short(council.decide(s)) == [("guard", [300], FRONT)]
    assert council.mode == "assault"


def test_an_assault_goes_on_when_home_is_threatened():
    # her host stands at the enemy's lord, 140 tiles from home: called back it would come too late for both. The
    # second checker's P2: one raider who came again and again kept her host from ever arriving
    council = assaulting()
    s = picture(HOST, at=KEEPS[NEAREST], tick=LATE + 2, others=[THE_LORD, raider(701)])
    assert council.decide(s) == []
    assert council.mode == "assault"


def test_a_threat_at_home_is_met_by_her_melee_units_at_home_spread_over_the_enemies_there():
    # until 25.12.2026 all of them went at one enemy, and at the next one a picture later: in the assault of team
    # probe 38 her 17 orders named 5 of up to 23 attackers in 3700 ticks, and 34 swordsmen fell to 24
    council = on_guard(HOST)
    orders = council.decide(picture(HOST, others=[raider(701), raider(702, tiles=9)]))
    attacks = [o for o in short(orders) if o[0] == "attack"]
    assert attacks == [("attack", HOST[0::2], 701), ("attack", HOST[1::2], 702)]
    assert council.mode == "defend"


def test_of_a_host_on_its_way_only_as_many_turn_back_as_the_threat_takes_and_only_before_half_the_way():
    danger = [raider(701), raider(702, tiles=9)]
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    near_home = off(
        HOME, army.HOME_RADIUS + 5
    )  # out of her keep's surroundings, nearer to her than to the enemy
    turned = picture(HOST, at=near_home, tick=LATE + 1, others=[THE_LORD] + danger)
    back = short(council.decide(turned))
    assert ("attack", HOST[:1], 701) in back and (
        "attack",
        HOST[1:2],
        702,
    ) in back  # a man for each of the two
    assert council.mode == "defend"
    # past half the way nobody turns
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    far = off(KEEPS[NEAREST], -(army.HOME_RADIUS + 5))
    on = picture(HOST, at=far, tick=LATE + 1, others=[THE_LORD] + danger)
    assert council.decide(on) == [] and council.mode == "march"


def test_after_a_broken_off_assault_she_sets_off_anew_from_the_tile_before_the_keep():
    council = assaulting()
    council.decide(picture(HOST, tick=LATE + 2, others=[THE_LORD, raider(701)]))
    orders = council.decide(picture(HOST, tick=LATE + 3, others=[THE_LORD]))
    assert short(orders) == [("move", HOST, STAGE)] and council.mode == "march"


def test_an_ally_in_danger_does_not_end_the_march_help_comes_from_what_the_host_has_to_spare():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    s = picture(HOST, at=(200, 200), tick=LATE + 1, others=[THE_LORD, raider(701, ALLY)])
    assert council.decide(s) == [] and council.mode == "march"
    # three more than it takes to strike: up to three of them go to the ally
    big = HOST + [201, 202, 203]
    council = on_guard(big)
    council.decide(picture(big, tick=LATE, others=[THE_LORD]))
    danger = [raider(nr, ALLY, tiles=6) for nr in (701, 702, 703, 704)]
    orders = council.decide(picture(big, at=(200, 200), tick=LATE + 1, others=[THE_LORD] + danger))
    assert short(orders) == [("move", [101, 102, 103], army.beside(KEEPS[ALLY]))]
    assert len(council.party["units"]) == len(HOST)


def test_when_the_enemys_keep_is_gone_the_next_one_is_the_goal():
    council = assaulting()
    keeps = {place: at for place, at in KEEPS.items() if place != NEAREST}
    s = picture(HOST, at=KEEPS[NEAREST], tick=LATE + 2, keeps=keeps)
    assert short(council.decide(s)) == [("move", HOST, army.staging_tile(HOME, KEEPS[4]))]


def test_without_an_enemy_left_everybody_goes_home():
    council = assaulting()
    s = picture(HOST, at=KEEPS[NEAREST], tick=LATE + 2, keeps={1: KEEPS[1], 2: KEEPS[2]})
    assert short(council.decide(s)) == [("guard", HOST, FRONT)] and council.mode == "guard"


def test_an_enemy_lord_at_her_keep_is_not_attacked_before_daniels_tick():
    # Daniel 11.10.2026: the enemy lord takes no damage in the first year of the game (lordschutz.py)
    visitor = unit(LORD_NR, 4, LORD, off(HOME, 5))
    council = on_guard()
    assert council.decide(picture(others=[visitor])) == [] and council.mode == "guard"
    orders = council.decide(picture(others=[visitor], tick=LATE))
    assert short(orders) == [("attack", [101, 102, 103], LORD_NR)]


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


def allies_at(place, count, first=900):
    """Fighters of her ally standing at an enemy's keep."""
    return [unit(first + i, ALLY, MONK, off(KEEPS[place], 5)) for i in range(count)]


FAR_FARM = off(HOME, army.HOME_RADIUS + 15)  # a farm of hers out of sight of her keep


def every_kind_of_order():
    council = army.Council()
    danger = [raider(701, ALLY)]
    for s in (
        picture(HOST),
        picture(HOST, others=[raider(702)]),
        picture(HOST, others=danger),
        picture(HOST, at=army.beside(KEEPS[ALLY]), others=danger),
        picture(HOST, tick=LATE),
        picture(HOST, at=(200, 200), tick=LATE, others=[unit(950, 4, MONK, (203, 200))]),
        picture(HOST, at=STAGE, tick=LATE),
        picture(HOST, at=STAGE, tick=LATE, others=[THE_LORD]),
    ):
        for order in council.decide(s):
            assert council.mode in army.MODES
            yield order
    # and with an ally of hers at the enemy's keep, a host that would be too small alone
    yield from army.Council().decide(picture(HOST[:10], tick=LATE, others=allies_at(NEAREST, 20)))
    # a host that finds more fighters at the enemy's castle than it brings, before it has come half the way
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE))
    grown = [unit(700 + i, NEAREST, MONK, off(KEEPS[NEAREST], 3)) for i in range(len(HOST) + 1)]
    yield from council.decide(
        picture(HOST, at=off(HOME, army.HOME_RADIUS + 5), tick=LATE + 1, others=grown)
    )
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
    # and men who were never sent at an enemy before they are told to walk
    seen = with_houses(picture((), others=assassins()), HIS_GRANARY, HIS_MARKET)
    yield from army.Council().decide(dict(seen, unsent=ASSASSINS))
    # one of them has come to his last tile out of sight, another one is still on his way there
    council, both = striking(), (HIS_GRANARY, HIS_MARKET)
    list(council.decide(with_houses(picture((), others=assassins(at=there)), *both)))
    first, *rest = sorted(council.strikes.entry)
    del council.strikes.path[first][:-1]
    ready = assassins(council.strikes.path[first][-1], [first])
    ready += assassins(there, [nr for nr in ASSASSINS if nr != first])
    yield from council.decide(with_houses(picture((), others=ready, tick=EARLY + 30), *both))
    # slaves of an enemy at her buildings
    yield from army.Council().decide(dict(picture(), torches=[unit(990, 4, SLAVE, FAR_FARM)]))
    # fighters of an enemy at her buildings away from her keep
    yield from army.Council().decide(raided_far_out(HOST)[0])
    # her host before a lord it cannot get at
    council = assaulting()
    waited = LATE + 1 + 5 * army.QUEUE_STEP
    council.decide(
        stopped(HOST, STAGE, HOST, tick=waited, others=[THE_LORD])
    )  # the order goes out once more
    yield from council.decide(stopped(HOST, STAGE, HOST, tick=2 * waited, others=[THE_LORD]))


def test_every_order_tells_its_reason_and_the_numbers_it_rests_on():
    told = [order["because"] for order in every_kind_of_order()]
    assert {because.pop("reason") for because in told} == set(army.REASONS)
    assert all(type(number) is int for because in told for number in because.values())


@pytest.mark.parametrize("keep", [HOME, off(HOME, army.STAGING), off(HOME, 3)])
def test_a_keep_nearer_than_the_staging_way_is_attacked_from_home(keep):
    assert army.staging_tile(HOME, keep) == HOME


def stopped(units, at, idle, **more):
    """A picture in which the units named `idle` stand with nothing to do."""
    return dict(picture(units, at=at, **more), idle=list(idle))


def test_a_unit_that_stands_short_of_the_tile_it_was_sent_to_gets_its_order_again():
    # measured 24.12.2026 (team probe 4): monks stood where a fight on the march had ended, and never walked on
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    half_way = (200, 200)
    walking = picture(HOST, at=half_way, tick=LATE + 100, others=[THE_LORD])
    assert council.decide(walking) == []  # on their way: nothing
    stuck = stopped(HOST, half_way, HOST[:3], tick=LATE + 200, others=[THE_LORD])
    assert short(council.decide(stuck)) == [("move", HOST[:3], STAGE)]
    # at the same tile again: the order did not move them, it is not given a third time
    assert council.decide(stuck) == []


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


# --- an enemy her men cannot get at, and a party that is spent (the checker's findings R6 and R7, 24.12.2026) ---

AT_HOME = [101, 102, 103]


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


def test_an_enemy_out_of_reach_alone_does_not_keep_her_from_marching():
    council = on_guard(HOST)
    danger = [raider(701)]
    council.decide(picture(HOST, tick=LATE, others=danger))  # home goes first: all at him
    still = stopped(HOST, HOME, HOST, tick=LATE + army.QUEUE_STEP, others=danger)
    assert short(council.decide(still)) == [("move", HOST, STAGE)]
    assert council.mode == "march"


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


MORE = list(range(301, 301 + army.ATTACK_SIZE))  # a whole second host


def test_a_party_that_never_came_to_its_tile_gives_way_to_a_whole_new_host():
    # one monk left of the first host, standing where a fight on the march ended: he kept everybody else at home
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE))
    half_way = (200, 200)
    left = HOST[:1]
    few = picture(left + MORE[:-1], at=half_way, tick=LATE + 500)
    orders = short(council.decide(few))
    assert [o for o in orders if o[0] == "move"] == []  # one short of a new host
    assert ("guard", left, FRONT) in orders  # and alone he does not go on: he comes home
    enough = picture(left + MORE, at=half_way, tick=LATE + 600)
    moves = [o for o in short(council.decide(enough)) if o[0] == "move"]
    assert moves == [("move", left + MORE, STAGE)]  # they set off together
    assert council.party["units"] == sorted(left + MORE)


def test_what_is_left_of_a_lost_assault_gives_way_too_once_it_stands_with_nothing_to_do():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE))
    council.decide(
        picture(HOST, at=STAGE, tick=LATE + 400, others=[THE_LORD])
    )  # arrived: at the lord
    left = HOST[:2]
    fighting = picture(left + MORE, at=STAGE, tick=LATE + 800, others=[THE_LORD])
    assert (
        council.decide(fighting) != [] and council.party["units"] == left
    )  # the new ones guard at home
    spent = stopped(left + MORE, STAGE, left, tick=LATE + 900, others=[THE_LORD])
    council.decide(spent)
    assert council.party["units"] == sorted(left + MORE)


# --- the host fights together on its way (team probe 9, 24.12.2026: two hosts met in single file) ---

ON_THE_WAY = (200, 200)


def marching(tick=LATE + 100, at=ON_THE_WAY, others=()):
    """A council whose host is on its march, and the picture of it at a tile on its way."""
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE))
    return council, picture(HOST, at=at, tick=tick, others=list(others))


def foe(nr, tiles, kind=MONK, owner=4):
    return unit(nr, owner, kind, off(ON_THE_WAY, tiles))


def test_an_enemy_fighter_near_her_host_on_its_way_is_attacked_by_the_whole_host():
    council, met = marching(others=[foe(701, army.CLASH), foe(702, 5)])
    assert short(council.decide(met)) == [
        ("attack", HOST, 702)
    ]  # the nearest to the middle of the host
    assert council.mode == "clash"


def test_an_enemy_farther_than_that_does_not_stop_the_march():
    council, met = marching(others=[foe(701, army.CLASH + 1)])
    assert council.decide(met) == [] and council.mode == "march"  # they have their marching orders


def test_the_host_stays_at_the_enemy_it_fights_while_he_is_near_and_takes_the_next_when_he_is_gone():
    council, met = marching(others=[foe(701, 5), foe(702, 9)])
    council.decide(met)
    nearer = picture(HOST, at=ON_THE_WAY, tick=LATE + 110, others=[foe(701, 6), foe(702, 2)])
    assert council.decide(nearer) == []
    gone = picture(HOST, at=ON_THE_WAY, tick=LATE + 120, others=[foe(702, 2)])
    assert short(council.decide(gone)) == [("attack", HOST, 702)]


def test_when_no_enemy_is_near_any_more_the_host_walks_on():
    council, met = marching(others=[foe(701, 5)])
    council.decide(met)
    clear = picture(HOST, at=ON_THE_WAY, tick=LATE + 200)
    assert short(council.decide(clear)) == [("move", HOST, STAGE)] and council.mode == "march"


def test_peasants_and_allies_on_the_way_are_nobodys_enemy():
    council, met = marching(others=[foe(701, 3, kind=1), foe(702, 3, owner=1)])
    assert council.decide(met) == []


def test_an_enemy_the_host_cannot_get_at_does_not_hold_it_on_its_way():
    council, met = marching(others=[foe(701, 5)])
    council.decide(met)
    stuck = stopped(HOST, ON_THE_WAY, HOST, tick=LATE + 100 + army.QUEUE_STEP, others=[foe(701, 5)])
    assert short(council.decide(stuck)) == [("move", HOST, STAGE)]
    # he stays out of her reckoning while he stands at that tile, and counts again from another one
    assert council.decide(picture(HOST, at=ON_THE_WAY, tick=LATE + 200, others=[foe(701, 5)])) == []
    moved = picture(HOST, at=ON_THE_WAY, tick=LATE + 300, others=[foe(701, 4)])
    assert short(council.decide(moved)) == [("attack", HOST, 701)]


# --- her slaves: which houses are worth it is tested in tests/test_brain_raid.py ---

SLAVES = [61, 62, 63, 64, 65, 66]
GRANARY, MARKET = 19, 26
HIS_GRANARY = (45, NEAREST, GRANARY, (280, 160))  # number, owner, type, corner of a house
MEADOW = Ground((120, 120), (350, 290))  # all of the four keeps but the human's lie on it


HIS_MARKET = (46, NEAREST, MARKET, (280, 169))
ASSASSINS = [71, 72, 73, 74, 75, 76]


def assassins(at=HOME, units=ASSASSINS):
    return [unit(nr, HERS, army.ASSASSIN, at) for nr in units]


def striking(units=ASSASSINS):
    """A council whose assassins are at work in the castle of the nearest enemy."""
    council = army.Council()
    council.strikes.begun = True
    council.strikes.squads = [
        army.strike.Squad(units, NEAREST, [off(KEEPS[NEAREST], 30)], EARLY, inside=True)
    ]
    return council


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


def test_who_was_never_sent_at_an_enemy_is_sent_at_a_house_before_he_is_told_to_walk():
    # in probe 14 (26.12.2026) the game led 43 assassins home from the tile where they were to wait for the others
    council, seen = army.Council(), picture(others=assassins())
    far_off = (47, NEAREST, 1, (300, 120))
    seen = with_houses(seen, HIS_GRANARY, HIS_MARKET, far_off)
    orders = council.decide(dict(seen, unsent=ASSASSINS))
    assert of_a_strike(orders) == [("raze", ASSASSINS, "sets_out")]
    (first,) = [o for o in orders if o["mode"] == "strike"]
    gather = council.strikes.squads[0].route[0]
    corners = {row[0]: row[3] for row in (HIS_GRANARY, HIS_MARKET, far_off)}
    assert first["building"] == min(corners, key=lambda nr: army.distance(corners[nr], gather))
    assert first["because"]["place"] == NEAREST
    # as long as the game has not heard it he is not told to walk, and it is said once
    assert of_a_strike(council.decide(dict(seen, unsent=ASSASSINS, tick=EARLY + 40))) == []
    # then each goes where his way leads; the two who are still in that state hear the same order again
    orders = council.decide(dict(seen, unsent=[71, 72], tick=EARLY + 80))
    assert of_a_strike(orders) == [
        ("raze", [71, 72], "sets_out"),
        ("move", ASSASSINS[2:], "strike_gathers"),
    ]


@pytest.mark.parametrize("theirs", [None, {}])
def test_without_a_house_to_send_him_at_he_is_told_to_walk(theirs):
    council = army.Council()
    walk = army.Council()._order(picture(), "march", "move", STAGE, "strong_enough", NEAREST)
    s = dict(picture(HOST), unsent=HOST, houses=theirs)
    assert council._sent_out(s, [(HOST, walk)]) == [(HOST, walk)]
    # the houses of another enemy are none, nor is his camp fire
    other = {nr: army.raid.House(nr, 4, 1, (200, 200)) for nr in (1, 2)}
    camp = {3: army.raid.House(3, NEAREST, army.raid.CAMP, (200, 200))}
    assert council._sent_out(dict(s, houses=other | camp), [(HOST, walk)]) == [(HOST, walk)]


def test_her_guard_at_home_is_not_sent_at_a_house_first():
    council, seen = army.Council(), with_houses(picture(HOST), HIS_GRANARY)
    orders = council.decide(dict(seen, unsent=HOST))
    assert ("guard", HOST, FRONT) in short(orders) and not [
        o for o in orders if o["verb"] == "raze"
    ]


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
    # an assassin who stands walks as fast as ever
    s = dict(s, idle=ASSASSINS, positions=dict.fromkeys(ASSASSINS, HOME))
    s["army"] = dict(s["army"], raiders=[], melee=ASSASSINS)
    assert council._sent_out(s, [(ASSASSINS, far)]) == [(ASSASSINS, far)]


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


def test_too_few_for_a_strike_they_guard_her_keep_with_the_others():
    few = assassins(units=ASSASSINS[:5])
    council = army.Council()
    orders = council.decide(with_houses(picture(others=few), HIS_GRANARY, HIS_MARKET))
    assert ("guard", ASSASSINS[:5] + [101, 102, 103], FRONT) in [
        (verb, sorted(units), at) for verb, units, at in short(orders)
    ]
    # and they fight an enemy at her keep like the others
    near = with_houses(picture(others=few + [raider(702)], tick=EARLY + 1), HIS_GRANARY, HIS_MARKET)
    fights = [o for o in council.decide(near) if o["mode"] == "defend"]
    assert set(ASSASSINS[:5]) & {nr for o in fights for nr in o["units"]}


def test_who_is_on_a_strike_is_not_called_home_and_not_sent_with_the_host():
    # hand test of 26.12.2026: her council called assassins home who had just torn a farm down
    council, there = striking(), assassins(at=(272, 166))
    orders = council.decide(with_houses(picture(HOST, others=there, tick=LATE), HIS_GRANARY))
    hers = [o for o in orders if set(o["units"]) & set(ASSASSINS)]
    assert sorted(nr for o in hers for nr in o["units"]) == ASSASSINS
    assert {o["mode"] for o in hers} == {"strike"}
    # nothing to do: they stay where they are, and hear it once
    alone = with_houses(picture(HOST, others=there, tick=LATE + 100))
    hers = [o for o in council.decide(alone) if set(o["units"]) & set(ASSASSINS)]
    assert [(o["verb"], o["to"]) for o in hers] == [("move", (272, 166))]
    later = with_houses(picture(HOST, others=there, tick=LATE + 200))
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


def test_her_host_gathers_where_the_shooters_at_the_enemys_keep_do_not_reach():
    keep = KEEPS[NEAREST]
    assert army.staging_tile(HOME, keep) == STAGE
    tile = army.staging_tile(HOME, keep, [(keep, 54)])  # an archer on his keep
    assert 54 < army.distance(tile, keep) <= 56
    # a shooter who does not stand at that keep changes nothing
    assert army.staging_tile(HOME, keep, [((10, 10), 54)]) == STAGE


def test_coming_into_a_match_with_her_host_before_the_enemys_castle_she_takes_it_up_again():
    # the second checker's P8: after a load a new council sent a host home that stood before the castle
    weak, strong = garrisoned(10), garrisoned(40)
    there = dict(picture(HOST, at=STAGE, tick=LATE, others=[THE_LORD]), **weak)
    council = army.Council()
    assert short(council.decide(there))[0] == ("attack", HOST, LORD_NR)
    assert council.mode == "assault"
    # before a castle the reckoning says it does not win at, it is taken up too - and led home, not into the assault
    lost = dict(picture(HOST, at=STAGE, tick=LATE, others=[THE_LORD]), **strong)
    council = army.Council()
    orders = council.decide(lost)
    assert [o["because"]["reason"] for o in orders if o["verb"] == "guard"][0] == "outnumbered"
    # her units at home are no host
    council = army.Council()
    council.decide(dict(picture(HOST, tick=LATE), **strong))
    assert council.party is None and council.mode == "guard"


def test_her_melee_units_at_home_gather_for_the_host_and_her_shooters_guard_the_keep():
    # Daniel 12.11.2026: "es sollte immer eine Begründung geben, selbst 'warten um für Push zu sammeln'"
    council = army.Council()
    orders = council.decide(picture())
    reasons = {o["verb"] + str(len(o["units"])): o["because"]["reason"] for o in orders}
    assert reasons == {"guard3": "gather_for_strike", "guard2": "guard_home"}


# --- strong enough to set off: as many melee units as the enemy has fighters (team probe 12, 24.12.2026) ---


def garrisoned(fighters, at_home=None):
    """What a picture says of the nearest enemy when he has so many monks, `at_home` of them at his castle (all of
    them unless a number is given) - his lord is there too, as the reckoning of a fight takes it."""
    at_home = fighters if at_home is None else at_home
    return {
        "enemy_fighters": {NEAREST: fighters, 4: 0},
        "defence": {NEAREST: at_home, 4: 0},
        "defence_kinds": {NEAREST: {MONK: at_home} if at_home else {}, 4: {}},
    }


def facing(fighters, melee=HOST, **more):
    """The picture with so many fighters of the nearest enemy standing at his castle."""
    return dict(picture(melee, **more), **garrisoned(fighters))


def test_she_strikes_while_the_enemys_army_is_away_and_turns_back_when_it_has_come_home():
    # he has more fighters than she has melee units, but only a few of them stand at his castle
    council = on_guard(HOST)
    away = dict(picture(HOST, tick=LATE), **garrisoned(60, at_home=5))
    assert short(council.decide(away)) == [("move", HOST, STAGE)]
    # they are back before she has come half the way: she turns round
    near_home = off(HOME, army.HOME_RADIUS + 5)
    back = dict(picture(HOST, at=near_home, tick=LATE + 400), **garrisoned(60))
    orders = council.decide(back)
    assert short(orders) == [("guard", HOST, FRONT)]
    assert orders[0]["because"]["reason"] == "outnumbered" and council.party is None
    # also past half the way, and at the tile where she gathers before his castle (team probe 24, 25.12.2026: 24
    # swordsmen gathered there, the reckoning said "not enough", the rule "past half the way she goes on" sent
    # them in, and all 24 fell)
    for where in (off(KEEPS[NEAREST], -(army.HOME_RADIUS + 5)), STAGE):
        council = on_guard(HOST)
        council.decide(away)
        orders = council.decide(dict(picture(HOST, at=where, tick=LATE + 400), **garrisoned(60)))
        assert orders[0]["because"]["reason"] == "outnumbered" and council.party is None
    # only the assault itself is not broken off: from the order to go at his lord on she goes on
    council = on_guard(HOST)
    council.decide(away)
    begun = dict(
        picture(HOST, at=STAGE, tick=LATE + 400, others=[THE_LORD]), **garrisoned(60, at_home=5)
    )
    assert short(council.decide(begun)) == [("attack", HOST, LORD_NR)] and council.party["assault"]
    home_again = dict(picture(HOST, at=STAGE, tick=LATE + 500, others=[THE_LORD]), **garrisoned(60))
    assert council.decide(home_again) == [] and council.party is not None


def test_she_sets_off_only_against_a_castle_her_host_wins_at_by_the_reckoning_of_the_fight():
    # after place 3 had fallen she would have set off with 24 against the Snake's 74. And heads are not the measure
    # (team probe 20, 25.12.2026): his lord fights too - against as many men as she has, she does not win
    council = on_guard(HOST)
    for his in (len(HOST) + 1, len(HOST), len(HOST) - 4):
        orders = council.decide(facing(his, tick=LATE))
        assert [o for o in short(orders) if o[0] == "move"] == [] and council.mode == "guard"
        # she never set off: nobody is "turned back" either
        assert [o for o in orders if o["because"]["reason"] == "outnumbered"] == []
    orders = council.decide(facing(len(HOST) - 6, tick=LATE))
    assert short(orders) == [("move", HOST, STAGE)] and council.mode == "march"


def test_a_host_that_has_lost_a_man_goes_on_when_it_still_wins_and_one_man_alone_comes_home():
    # a host of 24 that had lost one man turned back from 11 defenders: 23 is fewer than she sets off with (team
    # probe 20, 25.12.2026)
    near_home = off(HOME, army.HOME_RADIUS + 5)
    council = on_guard(HOST)
    council.decide(facing(11, tick=LATE))
    lost_one = HOST[:-1]
    assert council.decide(facing(11, lost_one, at=near_home, tick=LATE + 300)) == []  # they walk on
    assert council.party["units"] == lost_one
    alone = council.decide(
        facing(0, HOST[:1], at=near_home, tick=LATE + 600)
    )  # nobody there but his lord
    assert [o["because"]["reason"] for o in alone] == ["outnumbered"] and council.party is None


def test_a_new_host_beside_what_is_left_of_a_spent_one_has_to_be_strong_enough_too():
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE))
    left, strong = HOST[:1], len(MORE) + 5
    stuck = dict(picture(left + MORE, at=(200, 200), tick=LATE + 600), **garrisoned(strong))
    council.decide(stuck)
    assert council.party is None  # 25 are not enough against 29 fighters at his castle


# --- she plays in a team: with an ally at an enemy's keep she goes with him (Daniel 24.12.2026; team probe 13) ---


def test_with_an_ally_at_the_enemys_keep_his_fighters_count_for_being_strong_enough():
    # two players of her kind only faced each other: each wanted a host as big as the other's fighters (probe 13)
    few = HOST[:10]
    council = on_guard(few)
    assert council.decide(picture(few, tick=LATE)) == []  # ten are no host
    with_him = picture(few, tick=LATE, others=allies_at(NEAREST, army.ATTACK_SIZE - 10))
    orders = council.decide(with_him)
    assert short(orders) == [("move", few, STAGE)] and council.mode == "march"
    told = orders[0]["because"]
    assert (told["reason"], told["allies"], told["place"]) == (
        "with_the_ally",
        army.ATTACK_SIZE - 10,
        NEAREST,
    )


def test_together_they_still_have_to_be_as_many_as_the_enemy_has_fighters():
    few = HOST[:10]
    council = on_guard(few)
    one_short = picture(few, tick=LATE, others=allies_at(NEAREST, army.ATTACK_SIZE - 11))
    assert council.decide(one_short) == [] and council.mode == "guard"


def test_her_host_is_for_the_enemy_her_ally_attacks_also_when_another_one_is_nearer():
    snake = 4
    council = on_guard(HOST)
    there = picture(HOST, tick=LATE, others=allies_at(snake, 3))
    assert army.target(there) == snake and army.target(picture(HOST, tick=LATE)) == NEAREST
    orders = council.decide(there)
    assert short(orders) == [("move", HOST, army.staging_tile(HOME, KEEPS[snake]))]


def test_before_daniels_tick_she_does_not_march_with_an_ally_either():
    council = on_guard(HOST)
    assert council.decide(picture(HOST, tick=EARLY, others=allies_at(NEAREST, 30))) == []


def test_a_host_on_its_way_with_an_ally_goes_on_when_the_ally_has_left_that_keep():
    # else it would walk towards one castle and turn around whenever the ally's raid is over
    snake = 4
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=allies_at(snake, 3)))
    on_the_way = picture(HOST, at=(250, 230), tick=LATE + 500)  # no ally there any more
    assert council.decide(on_the_way) == [] and council.mode == "march"
    assert council.party["goal"] == ("march", snake)
    # when that keep is gone, the next enemy is her target again
    keeps = {place: at for place, at in KEEPS.items() if place != snake}
    after = picture(HOST, at=(250, 230), tick=LATE + 900, keeps=keeps)
    assert short(council.decide(after)) == [("move", HOST, STAGE)]


# --- the slaves of an enemy at her buildings (team probe 18, 25.12.2026: farms burnt all match long) ---


def test_slaves_at_her_buildings_are_met_by_as_many_melee_units_and_the_rest_stay_at_her_keep():
    torches = [unit(990 + i, 4, SLAVE, off(FAR_FARM, i)) for i in range(2)]
    council = on_guard(HOST)
    orders = council.decide(dict(picture(HOST), torches=torches))
    assert [(o["verb"], len(o["units"]), o["target"]) for o in orders] == [("attack", 2, 990)]
    because = orders[0]["because"]
    assert (orders[0]["mode"], because["reason"], because["place"]) == (
        "defend",
        "torch_at_home",
        4,
    )
    # nobody at home: nobody goes - and no order without units
    alone = army.Council().decide(dict(picture(()), torches=torches))
    assert [o for o in alone if o["verb"] == "attack"] == []
    # fighters at her keep come first: what they take does not go for the slaves
    busy = council.decide(dict(picture(HOST, others=[raider(702)]), torches=torches))
    assert [o["because"]["reason"] for o in busy] == ["threat_at_home"]


def test_only_the_slaves_of_an_enemy_near_a_building_of_hers_are_torches():
    farm = FAR_FARM
    near, far = off(farm, army.CLASH), off(farm, army.CLASH + 1)
    seen = [
        unit(1, 4, SLAVE, near),
        unit(2, 4, SLAVE, far),
        unit(3, 4, MONK, near),  # a fighter is the business of her keep's defence and of her host
        unit(4, ALLY, SLAVE, near),
        unit(5, HERS, SLAVE, near),
    ]
    assert [u["nr"] for u in army.torches(seen, [NEAREST, 4], [farm])] == [1]
    assert army.torches(seen, [NEAREST, 4], []) == []


def test_slaves_at_her_buildings_are_a_need_for_as_many_melee_units():
    guard = army.GUARD_SIZE
    torches = [unit(990 + i, 4, SLAVE, FAR_FARM) for i in range(3)]
    quiet = castle(archers=guard, tick=EARLY)
    kind, number, need = army.recruit(dict(quiet, torches=torches))
    assert (kind, number) == (75, 3)
    assert (need["purpose"], need["size"], need["against"]) == ("defence", 3, 4)
    assert army.recruit(dict(castle(archers=guard, tick=EARLY, melee=3), torches=torches)) is None


def test_no_host_sets_off_with_what_is_left_while_her_men_are_busy_at_home():
    # with her men at home after one slave, the single man who stood away from her keep marched against a castle
    # alone, an ally's army being there (team probe 19, 25.12.2026: "Sie zieht mit 1 Nahkämpfern gegen Platz 1")
    away = off(HOME, army.HOME_RADIUS + 20)
    ally_there = allies_at(NEAREST, 40)
    danger = [raider(702)]
    council = army.Council()
    home, lone = [101, 102, 103], [104]
    s = picture(home, tick=LATE, others=ally_there + danger)
    s["army"]["melee"] = sorted(home + lone)
    s["positions"][104], s["kinds"][104] = away, MONK
    told = council.decide(s)
    assert [o["because"]["reason"] for o in told if o["verb"] != "guard"] == ["threat_at_home"]
    assert council.party is None
    # nobody busy at home: the same man goes with the ally's army, as before
    calm = picture(home, tick=LATE, others=ally_there)
    marching = [o for o in army.Council().decide(calm) if o["mode"] == "march"]
    assert [o["because"]["reason"] for o in marching] == ["with_the_ally"]


def test_the_men_of_a_host_that_has_set_off_are_not_called_to_slaves_at_her_buildings():
    # team probe 20 (25.12.2026): 300 ticks after her 24 had set off, one of them was called to a slave at her farms -
    # and 23 turned back
    council = on_guard(HOST)
    council.decide(facing(10, tick=LATE))
    assert council.party is not None
    still_near = off(HOME, 5)
    torches = [unit(990, 4, SLAVE, FAR_FARM)]
    orders = council.decide(dict(facing(10, at=still_near, tick=LATE + 50), torches=torches))
    assert [o for o in orders if o["because"]["reason"] == "torch_at_home"] == []
    assert council.party["units"] == HOST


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
    s = castle(archers=army.GUARD_SIZE, melee=melee, tick=EARLY)
    s.update(positions={nr: at for nr in range(melee)}, field_kinds=field)
    return dict(s, home_kinds={ARCHER: army.GUARD_SIZE})


def beside_her_archers(his):
    return army.battle.needed(his, SWORDSMAN, army.FIGHT, beside={ARCHER: army.GUARD_SIZE})


def test_a_man_of_her_host_who_has_fallen_is_gone_from_it_before_anything_else_is_decided():
    # P1: one dead man of a marching host and an ally in trouble - every picture ended in a KeyError, and nobody
    # got an order, not even for her own keep
    council = on_guard(HOST)
    council.decide(facing(10, tick=LATE))
    assert council.party["units"] == HOST
    trouble = [raider(701, place=ALLY)]
    later = dict(picture(HOST[1:], at=(200, 200), tick=LATE + 50, others=trouble), **garrisoned(10))
    council.decide(later)
    assert council.party["units"] == HOST[1:]


def test_for_the_defence_only_her_men_at_her_keep_count():
    # P6: her 24 stood before another castle, 20 swordsmen of a third place 15 tiles from her keep: no need, nobody
    # recruited, with 9000 gold
    twenty = {4: {SWORDSMAN: 20}}
    need = army.needs(keep_with(army.ATTACK_SIZE, off(HOME, army.HOME_RADIUS + 60), twenty))[0]
    size = beside_her_archers(twenty[4])
    assert (need["purpose"], need["missing"], need["against"]) == ("defence", size, 4) and size > 0
    at_home = army.needs(keep_with(army.ATTACK_SIZE, off(HOME, army.HOME_RADIUS), twenty))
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
    with_him = {ARCHER: army.GUARD_SIZE, LORD: 1}
    assert army.battle.needed(six, SWORDSMAN, army.FIGHT, beside=with_him) == 0
    assert army.needs(keep_with(0, HOME, {4: six}))[0]["missing"] == beside_her_archers(six) > 0


def test_against_slaves_alone_at_her_keep_goes_a_man_for_each_and_her_host_sets_off_all_the_same():
    # P7: one slave within 40 tiles of her keep took 16 to 22 of her 24 men (team probes 21 and 22), and no host
    # could set off while one stood at a farm
    men = HOST + [125]
    council = on_guard(men)
    slave = [raider(701, tiles=15, kind=SLAVE)]
    orders = short(council.decide(facing(10, melee=men, tick=LATE, others=slave)))
    assert ("attack", [101], 701) in orders and ("move", men[1:], STAGE) in orders
    # a fighter among them: everybody at home goes, and no host sets off
    council = on_guard(men)
    both = slave + [raider(702, tiles=9)]
    orders = short(council.decide(facing(10, melee=men, tick=LATE, others=both)))
    assert all(order[0] == "attack" for order in orders) and {order[-1] for order in orders} == {
        701,
        702,
    }
    assert sorted(nr for order in orders for nr in order[1]) == men


def test_a_slave_one_of_her_men_goes_for_at_her_keep_is_not_answered_twice_at_her_buildings():
    council = on_guard()
    slave = raider(701, tiles=15, kind=SLAVE)
    seen = dict(picture(others=[slave]), torches=[slave])
    assert short(council.decide(seen)) == [("attack", [101], 701)]


def test_a_host_that_turned_back_sets_off_again_in_that_game_month_only_when_it_is_bigger():
    # P11: with his garrison at 22 and 26 in turn her 26 got "march" and "guard" at alternate pictures, and every
    # order began the walk anew (team probe 21: set off at tick 13530, back at 13591)
    men = HOST + [125, 126]
    mine = {MONK: len(men)}
    weak = max(n for n in range(60) if army.battle.wins(mine, {MONK: n, LORD: 1}, army.FIGHT))
    council = on_guard(men)
    assert ("move", men, STAGE) in short(council.decide(facing(weak, melee=men, tick=LATE)))
    back = council.decide(facing(weak + 1, melee=men, at=off(HOME, 5), tick=LATE + 50))
    assert [order["because"]["reason"] for order in back] == ["outnumbered"]
    again = short(council.decide(facing(weak, melee=men, tick=LATE + 100)))
    assert [order for order in again if order[0] == "move"] == [] and council.party is None
    more = men + [127]
    assert ("move", more, STAGE) in short(council.decide(facing(weak, melee=more, tick=LATE + 150)))
    council = on_guard(men)
    council.decide(facing(weak, melee=men, tick=LATE))
    council.decide(facing(weak + 1, melee=men, at=off(HOME, 5), tick=LATE + 50))
    next_month = short(council.decide(facing(weak, melee=men, tick=LATE + army.MONTH_TICKS)))
    assert ("move", men, STAGE) in next_month


def test_the_men_of_a_host_that_has_set_off_are_not_called_to_a_slave_at_her_keep():
    council = on_guard(HOST)
    council.decide(facing(10, tick=LATE))
    slave = [raider(701, tiles=15, kind=SLAVE)]
    orders = council.decide(facing(10, at=off(HOME, 5), tick=LATE + 50, others=slave))
    assert [order for order in orders if order["because"]["reason"] == "threat_at_home"] == []
    assert council.party["units"] == HOST


def test_while_fighters_stand_at_her_keep_no_new_host_sets_off():
    # her men stand away from her keep with no host, and an enemy fighter is at her keep: as many as there are
    # threats are called home - the others do not set off against a castle meanwhile
    men, away = HOST + MORE, off(HOME, army.HOME_RADIUS + 20)
    council = on_guard(men, at=away)
    threat = [raider(701)]
    orders = short(council.decide(facing(10, melee=men, at=away, tick=LATE, others=threat)))
    assert [order for order in orders if order[0] == "move"] == [] and council.party is None
    assert ("attack", men[:1], 701) in orders


def test_while_she_helps_an_ally_no_new_host_sets_off():
    men = HOST + MORE
    council = on_guard(men)
    trouble = [raider(701, place=ALLY)]
    orders = short(council.decide(facing(10, melee=men, tick=LATE, others=trouble)))
    assert [order for order in orders if order[0] == "move" and order[2] == STAGE] == []
    assert council.party is None and council.helpers is not None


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
    guard = army.GUARD_SIZE
    by_heads = castle(archers=guard, tick=EARLY, afield=guard + 3)
    assert army.recruit(by_heads)[:2] == (75, 3)
    assert army.recruit(dict(by_heads, approaching={NEAREST: 0, 4: 0})) is None
    assert army.recruit(dict(by_heads, approaching={NEAREST: 0, 4: guard + 2}))[:2] == (75, 2)


# --- the fourth checker's findings (25.12.2026): an assault that has ended, a lord out of reach, another target ---

WAITED = LATE + 1 + 5 * army.QUEUE_STEP  # after the game has had the order of assaulting()


def idle_before_him(council, men, tick):
    """Her men stand idle at the tile where they got the order to go at his lord."""
    return council.decide(stopped(men, STAGE, men, tick=tick, others=[THE_LORD]))


def test_an_assault_whose_men_all_stand_idle_gets_its_order_once_more_before_anything_is_concluded():
    # Q6: an order the game dropped looks the same - one view with all men idle marked his lord as out of reach
    council = assaulting()
    too_early = LATE + 1 + army.QUEUE_STEP - 1  # the game may not have had the order yet
    assert idle_before_him(council, HOST, too_early) == []
    again = idle_before_him(council, HOST, WAITED)
    assert short(again) == [("attack", HOST, LORD_NR)] and council.walled == {}
    assert council.party["units"] == HOST


def test_a_host_that_would_win_and_cannot_get_at_his_lord_goes_home_and_none_sets_off_while_he_stands_there():
    # the third checker's P8: such a host stood before him for the rest of the match. Not seen in a game
    council = assaulting()
    idle_before_him(council, HOST, WAITED)
    orders = idle_before_him(council, HOST, 2 * WAITED)
    assert short(orders) == [("guard", HOST, FRONT)]
    assert orders[0]["because"]["reason"] == "lord_out_of_reach" and council.party is None
    month = army.MONTH_TICKS
    assert council.walled == {NEAREST: (KEEPS[NEAREST], len(HOST))}
    assert council.turned[NEAREST] == (2 * WAITED // month, len(HOST))
    # with him as her only enemy: nobody sets off while he stands at that tile
    still = dict(picture(HOST, tick=2 * WAITED + 2 * month, others=[THE_LORD]), enemies=[NEAREST])
    assert [order for order in short(council.decide(still)) if order[0] == "move"] == []
    # the fifth checker's S8: a lord who stepped two tiles, or whom the list does not name at a view, is no more
    # in reach than before - host after host walked there and back
    stepped = unit(LORD_NR, NEAREST, LORD, off(KEEPS[NEAREST], 2))
    for others in ([stepped], []):
        view = dict(picture(HOST, tick=2 * WAITED + 3 * month, others=others), enemies=[NEAREST])
        assert [order for order in short(council.decide(view)) if order[0] == "move"] == []
        assert NEAREST in council.walled
    # S6: with every enemy walled she never attacked again - with more men than stood before him she tries again
    more = HOST + [150]
    bigger = dict(picture(more, tick=2 * WAITED + 4 * month, others=[THE_LORD]), enemies=[NEAREST])
    assert ("move", more, STAGE) in short(council.decide(bigger))


def test_a_lord_who_has_left_the_place_where_she_could_not_get_at_him_is_in_reach_again():
    council = assaulting()
    idle_before_him(council, HOST, WAITED)
    idle_before_him(council, HOST, 2 * WAITED)
    assert NEAREST in council.walled
    month = army.MONTH_TICKS
    away = unit(LORD_NR, NEAREST, LORD, off(KEEPS[NEAREST], army.ARRIVED + 1))
    moved = dict(picture(HOST, tick=2 * WAITED + 3 * month, others=[away]), enemies=[NEAREST])
    assert ("move", HOST, STAGE) in short(council.decide(moved)) and council.walled == {}


def test_a_host_that_lost_men_before_a_lord_it_cannot_get_at_goes_home_too():
    # Q3: with one man shot the host stood idle before his keep for the rest of the match - "cannot get at him" was
    # only told of a host without a loss, and her needs counted the men who stood there
    for fallen in (1, 12):
        council = assaulting()
        left = HOST[fallen:]
        idle_before_him(council, left, WAITED)
        orders = idle_before_him(council, left, 2 * WAITED)
        assert short(orders) == [("guard", left, FRONT)]
        assert orders[0]["because"]["reason"] == "lord_out_of_reach" and NEAREST in council.walled


def test_what_is_left_of_a_lost_assault_turns_back_and_his_lord_is_not_out_of_reach():
    # two men left of 24: by her reckoning they do not win - they have lost, and she goes against him again
    council = assaulting()
    left = HOST[:2]
    idle_before_him(council, left, WAITED)
    orders = idle_before_him(council, left, 2 * WAITED)
    assert short(orders) == [("guard", left, FRONT)]
    assert orders[0]["because"]["reason"] == "outnumbered" and council.walled == {}


def test_an_enemy_whose_lord_her_men_cannot_get_at_is_not_her_target_while_another_one_is_left():
    # Q5: one lord out of reach ended her attacks on everybody
    s = picture()
    assert army.target(s) == NEAREST
    assert army.target(dict(s, walled=(NEAREST,))) == 4
    assert army.target(dict(s, walled=(NEAREST, 4))) == NEAREST  # nobody else is left
    # the fifth checker's S2: also where an ally of hers stands at his keep - she was "with her ally" there, the
    # march was refused, and she went for nobody
    attacked = dict(s, walled=(NEAREST,), allies_at={NEAREST: 5, 4: 0})
    assert army.target(attacked) == 4
    assert army.target(dict(attacked, walled=())) == NEAREST  # in reach: she is with her ally
    assert army.target(dict(attacked, walled=(NEAREST, 4))) == NEAREST  # nobody else is left
    council = assaulting()
    idle_before_him(council, HOST, WAITED)
    idle_before_him(council, HOST, 2 * WAITED)
    month = army.MONTH_TICKS
    other = short(council.decide(picture(HOST, tick=2 * WAITED + 2 * month, others=[THE_LORD])))
    assert ("move", HOST, army.staging_tile(HOME, KEEPS[4])) in other


def test_while_she_holds_she_fills_her_host_up_to_what_she_raised_it_to_and_no_further():
    # Q8: after a lost host she had no men and still counted as "stood at 24, he answered": no host need at all
    guard, host = army.GUARD_SIZE, army.ATTACK_SIZE
    strong = castle(archers=guard, melee=host - 10, enemy_fighters=host + 20, gold=9000)
    assert army.needs(strong)[0]["size"] == host + 20
    need = army.needs(dict(strong, held={NEAREST: host}))[0]
    assert (need["purpose"], need["size"], need["missing"]) == ("host", host, 10)
    full = castle(archers=guard, melee=host, enemy_fighters=host + 20, gold=9000)
    assert army.needs(dict(full, held={NEAREST: host})) == []


def test_for_slaves_at_her_buildings_only_her_men_at_her_keep_count_too():
    # six slaves at her farm while her host stood before another castle: no need, and nobody went for them
    away = keep_with(army.ATTACK_SIZE, off(HOME, army.HOME_RADIUS + 60), {})
    lit = [unit(990 + i, 4, SLAVE, FAR_FARM) for i in range(6)]
    need = army.needs(dict(away, torches=lit))[0]
    assert (need["purpose"], need["missing"], need["against"]) == ("defence", 6, 4)


def test_a_helper_who_has_fallen_is_gone_from_her_helpers():
    council = on_guard(HOST)
    trouble = [raider(701, place=ALLY), raider(702, place=ALLY)]
    council.decide(picture(HOST, others=trouble))
    helpers = list(council.helpers["units"])
    assert len(helpers) == 2
    council.decide(picture([nr for nr in HOST if nr != helpers[0]], others=trouble))
    assert helpers[0] not in council.helpers["units"]


def test_a_fighter_as_near_to_her_keep_as_to_another_comes_at_her():
    keeps = {1: (100, 100), 2: (200, 100), 3: (300, 300), 4: (400, 300)}
    between = unit(701, NEAREST, MONK, (150, 100))  # 50 tiles from her keep and 50 from her ally's
    s = picture(others=[between], keeps=keeps)
    assert s["approaching"][NEAREST] == 1


# --- the long probe and the fifth checker (25.12.2026, morning): an army at her door, a new order after a fight ---

SWORDSMAN = army.ARAB_SWORDSMAN
GUARD = list(range(901, 901 + army.GUARD_SIZE))  # the archers of her keep's guard


def coming_at_her(number, first=600):
    """Swordsmen of the nearest enemy on their way to her: out of the surroundings of every keep, hers the nearest."""
    at = off(HOME, army.HOME_RADIUS + 20)
    return [unit(first + i, NEAREST, SWORDSMAN, at) for i in range(number)]


def test_her_host_does_not_set_off_while_an_army_comes_at_her_that_would_take_her_castle_without_it():
    # team probe 34, tick 55461: his 51 swordsmen stood before her castle, his own stood nearly empty - and her 44
    # set off against it. The hosts met outside her walls, away from her archers; she lost all 44 and her town
    s = picture(HOST, tick=LATE, others=[THE_LORD] + coming_at_her(10), ranged=GUARD)
    assert s["approaching"][NEAREST] == 10
    # without her host her keep falls to them by her reckoning; with it at home it holds
    assert army.outmatched_at_home(s, HOST) and not army.outmatched_at_home(s)
    council = on_guard(HOST, ranged=GUARD)
    assert [o for o in short(council.decide(s)) if o[0] == "move"] == [] and council.party is None
    assert council.kept_home == (NEAREST, 10)  # her starter says why she stays
    # he is gone: she sets off
    gone = picture(HOST, tick=LATE + 1, others=[THE_LORD], ranged=GUARD)
    assert ("move", HOST, STAGE) in short(council.decide(gone)) and council.kept_home is None
    # too few men for a host of her own: it is not his army that keeps her at home
    few = on_guard(HOST[1:], ranged=GUARD)
    few.decide(picture(HOST[1:], tick=LATE, others=[THE_LORD] + coming_at_her(10), ranged=GUARD))
    assert few.kept_home is None


def test_a_few_men_who_come_at_her_do_not_hold_her_host_at_home():
    # her lord and her archers hold her keep against them by her own reckoning: her host is not needed for it
    s = picture(HOST, tick=LATE, others=[THE_LORD] + coming_at_her(3), ranged=GUARD)
    assert s["approaching"][NEAREST] == 3 and not army.outmatched_at_home(s, HOST)
    council = on_guard(HOST, ranged=GUARD)
    assert ("move", HOST, STAGE) in short(council.decide(s))


def test_a_host_on_its_way_goes_on_when_an_army_comes_at_her_and_a_picture_that_does_not_tell_holds_nobody():
    # two hosts that pass each other would both turn back, for ever: only the setting off waits
    council = on_guard(HOST, ranged=GUARD)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD], ranged=GUARD))
    others = [THE_LORD] + coming_at_her(30)
    on = picture(HOST, at=(200, 200), tick=LATE + 100, others=others, ranged=GUARD)
    assert army.outmatched_at_home(on, HOST)
    assert council.decide(on) == [] and council.mode == "march" and council.kept_home is None
    untold = {key: value for key, value in on.items() if key != "approaching_kinds"}
    assert not army.outmatched_at_home(untold, HOST)


def test_after_a_fight_the_order_to_go_at_his_lord_may_be_given_once_more():
    # the fifth checker's S7: one new order for the life of a host - after a fight on the way a single order the
    # game dropped read as "his lord is out of reach"
    council = assaulting()
    idle_before_him(council, HOST, WAITED)  # they stand idle: the order once more
    assert council.party["asked_again"]
    # a fight while his lord is not in the list of units (in her assault nothing else takes her host off him)
    foe = unit(777, NEAREST, MONK, off(STAGE, 1))
    fight = stopped(HOST, STAGE, [], tick=WAITED + 1, others=[foe])
    assert ("attack", HOST, 777) in short(council.decide(fight))
    assert not council.party["asked_again"]
    idle_before_him(
        council, HOST, 3 * WAITED
    )  # he has fallen: the order to go at his lord, new after the fight
    again = idle_before_him(
        council, HOST, 4 * WAITED
    )  # idle again: once more, and nothing is concluded yet
    assert short(again) == [("attack", HOST, LORD_NR)] and council.walled == {}


def test_once_the_assault_has_begun_a_defender_near_her_host_does_not_take_it_off_his_lord():
    # the long probes of 25.12.2026: one order to go at his lord, then order after order "everybody at this one
    # defender" while he recruited - no lord fell in any probe. Daniel 24.11.2026: the lord is priority number one
    council = assaulting()
    defender = unit(777, NEAREST, MONK, off(KEEPS[NEAREST], 3))
    at_his_keep = picture(
        HOST, at=off(KEEPS[NEAREST], 2), tick=LATE + 2, others=[THE_LORD, defender]
    )
    assert (
        council.decide(at_his_keep) == [] and council.mode == "assault"
    )  # the order stands: his lord
    # on her way there, before the assault, her host fights whom it meets - together
    council = on_guard(HOST)
    council.decide(picture(HOST, tick=LATE, others=[THE_LORD]))
    met = unit(778, NEAREST, MONK, (201, 200))
    on_the_way = picture(HOST, at=(200, 200), tick=LATE + 100, others=[THE_LORD, met])
    assert short(council.decide(on_the_way)) == [("attack", HOST, 778)]


# --- her defence spread over the attackers (25.12.2026, after the long probes 38 and 39) ---


def test_each_enemy_at_her_keep_gets_as_many_as_win_against_one_of_his_kind_before_anybody_gets_more():
    alone = army.battle.needed({SWORDSMAN: 1}, SWORDSMAN, army.FIGHT)
    assert alone == 2  # by her table one swordsman does not win against one
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(3)]
    men = HOST[:4]
    council = on_guard(men)
    orders = short(council.decide(picture(men, others=foes)))
    # four men, three swordsmen: two for each of the two nearest to her keep - and nobody for the third: one man
    # alone does not win against him
    assert [(len(order[1]), order[-1]) for order in orders] == [(2, 700), (2, 701)]
    # with more men than that takes the rest is dealt out evenly
    council = on_guard(HOST)
    orders = short(council.decide(picture(HOST, others=foes)))
    assert [(len(order[1]), order[-1]) for order in orders] == [(8, 700), (8, 701), (8, 702)]


def test_a_man_keeps_his_enemy_while_that_one_stands_at_her_keep():
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(3)]
    council = on_guard(HOST)
    council.decide(picture(HOST, others=foes))
    marks = dict(council.marks)
    assert len(marks) == len(HOST) and set(marks.values()) == {700, 701, 702}
    # the enemies have moved, and the nearest is another one now: nobody gets a new enemy, and no order goes out
    moved = [
        unit(700, NEAREST, SWORDSMAN, off(HOME, 9)),
        unit(701, NEAREST, SWORDSMAN, off(HOME, 3)),
    ]
    moved.append(unit(702, NEAREST, SWORDSMAN, off(HOME, 6)))
    assert council.decide(picture(HOST, others=moved)) == [] and council.marks == marks
    # one of them has fallen: his men are dealt out over the two who are left
    orders = short(council.decide(picture(HOST, others=moved[1:])))
    assert sorted(nr for order in orders for nr in order[1]) == sorted(
        nr for nr, foe in marks.items() if foe == 700
    )
    assert {order[-1] for order in orders} == {701, 702}
    # nobody is left at her keep: she forgets who went at whom
    council.decide(picture(HOST))
    assert council.marks == {}


def test_her_defence_gets_the_peasants_at_her_fire_before_her_raid():
    # team probe 38 (25.12.2026): while 24 swordsmen came at her she recruited 14 slaves for her raids
    coming = {NEAREST: {SWORDSMAN: 30}}
    s = dict(
        castle(gold=5000, archers=army.GUARD_SIZE, raid=PAYS),
        approaching_kinds=coming,
        approaching={NEAREST: 30},
    )
    purposes = [need["purpose"] for need in army.needs(s)]
    assert purposes == ["defence", "raid"]
    # without an army that comes at her the raid is her first need, as before
    calm = dict(s, approaching_kinds={NEAREST: {}}, approaching={NEAREST: 0})
    assert [need["purpose"] for need in army.needs(calm)][0] == "raid"


def test_an_enemy_who_has_more_of_her_men_than_he_takes_gets_no_new_ones_before_the_others_have_theirs():
    # eight men against one swordsman: two win against him, the six left over go at him too
    first = unit(700, NEAREST, SWORDSMAN, off(HOME, 4))
    men = HOST[:8]
    council = on_guard(men)
    council.decide(picture(men, others=[first]))
    assert set(council.marks.values()) == {700} and len(council.marks) == 8
    # two more swordsmen come, and eight men of hers who have no enemy yet: two for each of the new ones first, and
    # only the four who are left then are dealt out, one after the other - her prey first
    more = [
        unit(701, NEAREST, SWORDSMAN, off(HOME, 6)),
        unit(702, NEAREST, SWORDSMAN, off(HOME, 8)),
    ]
    fresh = HOST[8:16]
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
    men = HOST[:4]
    council = on_guard(men)
    seen = picture(men, others=[east, west])
    seen["positions"].update(
        {101: off(HOME, -5), 102: off(HOME, -4), 103: off(HOME, 3), 104: off(HOME, 2)}
    )
    # the enemy nearest to her keep is served first - by the two who stand beside him, not by the first two of her list
    assert short(council.decide(seen)) == [("attack", [103, 104], 700), ("attack", [101, 102], 701)]


# --- the sixth checker's findings on her defence (25.12.2026): T1, T5 and T12 ---


def test_attackers_who_come_after_the_first_get_the_men_he_has_beyond_what_he_takes():
    # the first attacker within her radius gets everybody; a picture later eleven more stand at her keep and she has
    # no man without an enemy
    first = unit(700, NEAREST, SWORDSMAN, off(HOME, 38))
    council = on_guard(HOST)
    council.decide(picture(HOST, others=[first]))
    assert set(council.marks.values()) == {700} and len(council.marks) == len(HOST)
    late = [unit(701 + i, NEAREST, SWORDSMAN, off(HOME, 2 + i % 3)) for i in range(11)]
    orders = short(council.decide(picture(HOST, others=[first] + late)))
    men = {foe: sum(1 for mark in council.marks.values() if mark == foe) for foe in range(700, 712)}
    # two win against a swordsman: each of the twelve has his two now, and nobody stands without an enemy
    assert set(men.values()) == {2} and len(council.marks) == len(HOST)
    # only the men who changed their enemy got an order: the two who stay at the first one did not
    assert sorted(nr for order in orders for nr in order[1]) == sorted(
        nr for nr, foe in council.marks.items() if foe != 700
    )
    # and nothing moves at the next picture
    assert council.decide(picture(HOST, others=[first] + late)) == []


def test_men_are_taken_off_an_enemy_only_while_another_has_too_few_and_never_below_what_he_takes():
    first = unit(700, NEAREST, SWORDSMAN, off(HOME, 4))
    men = HOST[:8]
    council = on_guard(men)
    council.decide(picture(men, others=[first]))
    second = unit(701, NEAREST, SWORDSMAN, off(HOME, 6))
    council.decide(picture(men, others=[first, second]))
    at = [sum(1 for mark in council.marks.values() if mark == foe) for foe in (700, 701)]
    assert at == [6, 2]  # two were taken off the first one - as many as the second takes, not more
    # with only two men, both stay at the first enemy: no one is taken off an enemy who has just what he takes
    pair = on_guard(HOST[:2])
    pair.decide(picture(HOST[:2], others=[first]))
    assert short(pair.decide(picture(HOST[:2], others=[first, second]))) == []
    assert set(pair.marks.values()) == {700}
    # ... also when the one who comes later stands nearer to her keep: her two stay where they win
    farther = unit(700, NEAREST, SWORDSMAN, off(HOME, 6))
    nearer = unit(701, NEAREST, SWORDSMAN, off(HOME, 4))
    pair = on_guard(HOST[:2])
    pair.decide(picture(HOST[:2], others=[farther]))
    assert short(pair.decide(picture(HOST[:2], others=[farther, nearer]))) == []
    assert set(pair.marks.values()) == {700}


def test_a_man_who_does_not_win_alone_goes_with_the_others_and_not_at_an_enemy_of_his_own():
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(2)]
    men = HOST[:3]
    council = on_guard(men)
    orders = short(council.decide(picture(men, others=foes)))
    # three men, two swordsmen who take two each: all three at the one nearest to her keep
    assert [(len(order[1]), order[-1]) for order in orders] == [(3, 700)]
    # one man against one swordsman: nobody has what he takes, so he goes at the nearest to her keep all the same
    alone = on_guard(HOST[:1])
    assert short(alone.decide(picture(HOST[:1], others=foes))) == [("attack", HOST[:1], 700)]


def test_her_swordsmen_come_before_her_raid_also_while_her_host_is_short_of_more_men_than_her_defence():
    # thirty swordsmen come at her, she has twenty, and forty fighters stand at his castle: the entry is for her
    # host (twenty short), and it still goes before the slaves
    coming = {NEAREST: {SWORDSMAN: 30}}
    s = dict(
        castle(
            gold=5000,
            archers=army.GUARD_SIZE,
            melee=20,
            enemy_fighters=40,
            raid=PAYS,
        ),
        approaching_kinds=coming,
        approaching={NEAREST: 30},
    )
    found = [(need["purpose"], need["unit_type"]) for need in army.needs(s)]
    assert found == [("host", army.ARAB_SWORDSMAN), ("raid", army.SLAVE)]
    assert army.recruit(s)[0] == army.ARAB_SWORDSMAN
    # without an army that comes at her the raid goes first, as before
    calm = dict(s, approaching_kinds={NEAREST: {}}, approaching={NEAREST: 0})
    assert [need["purpose"] for need in army.needs(calm)] == ["raid", "host"]


# --- her stance "defend" (Daniel 25.12.2026: "[his words, kept local]") ---


def test_while_she_only_defends_she_raises_no_host_and_still_guards_raids_and_answers_an_army():
    rich = castle(
        gold=5000,
        archers=army.GUARD_SIZE,
        enemy_fighters=40,
        raid=PAYS,
    )
    assert [need["purpose"] for need in army.needs(rich)] == ["raid", "host"]
    watching = dict(rich, stance="defend")
    assert [need["purpose"] for need in army.needs(watching)] == ["raid"]
    # an army that comes at her is answered as before
    coming = dict(watching, approaching_kinds={NEAREST: {SWORDSMAN: 30}}, approaching={NEAREST: 30})
    assert [need["purpose"] for need in army.needs(coming)] == ["defence", "raid"]
    # and her guard of archers comes first, as before
    bare = dict(castle(gold=5000, enemy_fighters=40), stance="defend")
    assert [need["purpose"] for need in army.needs(bare)] == ["keep_guard"]


def test_while_she_only_defends_her_men_stay_at_home_whatever_stands_at_his_castle():
    council = on_guard(HOST)
    late = dict(picture(HOST, tick=LATE, others=[THE_LORD]), stance="defend")
    assert council.decide(late) == [] and council.party is None and council.mode == "guard"
    # the same picture without the stance: her host sets off
    assert short(on_guard(HOST).decide(picture(HOST, tick=LATE, others=[THE_LORD])))[0][0] == "move"
    # a council that begins in this stance tells her men that they guard, not that they gather for a strike
    fresh = army.Council()
    orders = fresh.decide(late)
    assert {order["because"]["reason"] for order in orders} == {"guard_home"}


def test_while_she_only_defends_enemies_at_her_keep_are_attacked_as_before():
    council = on_guard(HOST)
    foes = [unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + i)) for i in range(3)]
    orders = short(council.decide(dict(picture(HOST, tick=LATE, others=foes), stance="defend")))
    assert [(len(order[1]), order[-1]) for order in orders] == [(8, 700), (8, 701), (8, 702)]


def test_the_gold_for_her_defence_is_what_the_swordsmen_against_the_stronger_of_his_armies_would_cost():
    s = castle(gold=5000, archers=army.GUARD_SIZE, melee=4)
    s.update(stance="defend", home_kinds={ARCHER: army.GUARD_SIZE})
    assert army.chest(s) == 0 and army.watch_need(s) == (0, None, 0)
    # everything an enemy has now counts, at his castle and in the field - before he has sent anybody out, too:
    # the enemy who takes most of hers decides
    s.update(
        defence_kinds={NEAREST: {SWORDSMAN: 10}, 4: {SWORDSMAN: 2}},
        field_kinds={NEAREST: {SWORDSMAN: 6}},
    )
    takes = army.battle.needed({SWORDSMAN: 16}, SWORDSMAN, army.FIGHT, beside=s["home_kinds"])
    assert takes > 4
    assert army.watch_need(s) == (takes - 4, NEAREST, 16)
    assert army.chest(s) == (takes - 4) * army.PRICE[SWORDSMAN]
    assert army.chest(dict(s, field_most={})) == (takes - 4) * army.PRICE[SWORDSMAN]
    # the largest army he has had in the field in this match counts when he has fewer now: he may raise it again
    beaten = dict(s, defence_kinds={NEAREST: {SWORDSMAN: 1}}, field_kinds={})
    assert army.chest(beaten) == 0
    shown = {NEAREST: {SWORDSMAN: 16}, 4: {SWORDSMAN: 3}}
    sent = dict(beaten, field_most=shown)
    assert army.chest(sent) == (takes - 4) * army.PRICE[SWORDSMAN]
    # and what he has now counts when it is more than he has ever sent
    grown = dict(s, field_most={NEAREST: {SWORDSMAN: 3}})
    assert army.chest(grown) == (takes - 4) * army.PRICE[SWORDSMAN]
    # the men on their way to her post count too, and with enough of them nothing is kept
    assert army.chest(dict(sent, coming={SWORDSMAN: 3})) == (takes - 7) * army.PRICE[SWORDSMAN]
    assert army.chest(dict(sent, coming={SWORDSMAN: takes})) == 0
    # in the stance "conquer" the chest is the one of her host, as before
    plain = {key: value for key, value in sent.items() if key != "stance"}
    assert army.chest(dict(sent, stance="conquer")) == army.chest(plain)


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
    seen = picture(HOST, others=[archer])
    assert HERS not in seen["threats"] and seen["bands"][0]["reaches_her"]
    takes = army.swordsmen_against({ARCHER: 1})
    orders = on_guard(HOST).decide(seen)
    assert [(o["verb"], len(o["units"]), o["target"]) for o in orders] == [("attack", takes, 700)]
    assert 0 < takes < len(HOST)
    # one tile farther off he does not reach it, and a swordsman there reaches nothing: nobody goes
    beyond = unit(702, NEAREST, ARCHER, (HOME[0] + reach + 1, HOME[1]))
    swordsman = unit(701, NEAREST, SWORDSMAN, (HOME[0] + reach, HOME[1] + 1))
    for other in (beyond, swordsman):
        lone = picture(HOST, others=[other])
        assert not lone["bands"][0]["reaches_her"]
        assert on_guard(HOST).decide(lone) == []


def test_her_men_do_not_run_at_an_enemys_castle_because_one_of_his_archers_reaches_her_keep():
    # the seventh checker's U4: his keep 62 tiles from hers, his archer 10 tiles before it, 30 swordsmen beside him -
    # all 24 of hers went, also while she only defends
    keeps = {**KEEPS, NEAREST: (HOME[0] + 62, HOME[1])}
    archer = unit(700, NEAREST, ARCHER, (HOME[0] + 52, HOME[1]))
    garrison = [
        unit(800 + i, NEAREST, SWORDSMAN, (HOME[0] + 60, HOME[1] - 15 + i)) for i in range(30)
    ]
    seen = dict(picture(HOST, others=[archer] + garrison, keeps=keeps), stance="defend")
    council = on_guard(HOST, keeps=keeps)
    assert council.decide(seen) == []
    # out of his castle he is met - by as many as win against everybody near him, not against him alone
    others = [archer] + garrison[:6]
    away = {**KEEPS, NEAREST: (HOME[0] + 110, HOME[1])}
    near_him = dict(picture(HOST, others=others, keeps=away), stance="defend")
    assert not near_him["threats"].get(HERS)
    takes = army.swordsmen_against({ARCHER: 1, SWORDSMAN: 6})
    orders = on_guard(HOST, keeps=away).decide(near_him)
    assert [len(o["units"]) for o in orders if o["verb"] == "attack"] == [takes]


# --- her buildings away from her keep (25.12.2026): "dort verteidigen, wo angegriffen wird" ---

SLINGER = 72  # shc-lexicon units.json: UT_ARAB_SLINGER, as ai/brain/situation.py RANGE names it
OUT = off(
    HOME, 70
)  # a farm of hers 70 tiles east of her keep: beyond her radius, and beyond her archers' reach


def raided_far_out(men, raiders=3, kind=SWORDSMAN, tick=EARLY):
    """(her picture, the raiders): so many enemy fighters stand at a building of hers far from her keep."""
    band = [unit(700 + i, NEAREST, kind, (OUT[0] + 3 + i, OUT[1])) for i in range(raiders)]
    return dict(picture(men, tick=tick, others=band), estate=[OUT]), band


def test_fighters_at_her_buildings_far_from_her_keep_get_as_many_of_her_men_as_win_against_them():
    seen, band = raided_far_out(HOST)
    takes = army.battle.needed({SWORDSMAN: 3}, SWORDSMAN, army.FIGHT)
    assert 3 < takes < len(HOST)
    council = on_guard(HOST)
    orders = council.decide(seen)
    out = [o for o in orders if o["because"]["reason"] == "raid_at_home" and o["verb"] == "attack"]
    assert [
        (len(o["units"]), o["target"], o["because"]["place"], o["because"]["threats"]) for o in out
    ] == [(takes, 700, NEAREST, 3)]
    assert council.mode == "defend"
    # the others stay where they are, and nothing is ordered again while the band stands there
    assert council.decide(seen) == []
    # the one they were at has fallen: the same men at the next one
    left = dict(picture(HOST, others=band[1:]), estate=[OUT])
    again = [o for o in council.decide(left) if o["verb"] == "attack"]
    assert [(sorted(o["units"]), o["target"]) for o in again] == [(sorted(out[0]["units"]), 701)]
    # the band is gone: they guard at home again
    home = council.decide(dict(picture(HOST), estate=[OUT]))
    assert [(o["verb"], sorted(o["units"])) for o in home if o["verb"] == "guard"][0] == (
        "guard",
        sorted(out[0]["units"]),
    )


def test_a_band_she_does_not_beat_with_her_men_at_home_gets_none_of_her_melee_units():
    seen, band = raided_far_out(HOST[:2], raiders=6)
    council = on_guard(HOST[:2])
    orders = council.decide(seen)
    assert council.outing is None
    # her shooters go out all the same: the band has no shooter, and they stand off farther than it goes for them
    assert [(o["verb"], o["units"]) for o in orders] == [("move", ARCHERS)]
    # without shooters of hers nothing is ordered at all
    bare = dict(picture(HOST[:2], others=band, ranged=()), estate=[OUT])
    assert on_guard(HOST[:2], ranged=()).decide(bare) == []


def test_enemies_at_her_keep_come_first_nobody_goes_out_to_her_farms_then():
    seen, band = raided_far_out(HOST)
    at_keep = unit(800, NEAREST, SWORDSMAN, off(HOME, 5))
    both = dict(picture(HOST, others=band + [at_keep]), estate=[OUT])
    orders = on_guard(HOST).decide(both)
    assert {o["because"]["reason"] for o in orders} == {"threat_at_home"}
    # and fighters who stand far from all her buildings are nobody's business
    elsewhere = dict(picture(HOST, others=band), estate=[off(HOME, -70)])
    assert on_guard(HOST).decide(elsewhere) == []


def test_her_shooters_go_out_to_where_they_reach_a_band_at_her_buildings_that_does_not_reach_them():
    seen, band = raided_far_out(HOST)
    reach = seen["reach"]
    assert reach == situation.RANGE[ARCHER]
    council = on_guard(HOST)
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
    mixed, _band = raided_far_out(HOST, kind=ARCHER)
    assert not [o for o in on_guard(HOST).decide(mixed) if o["verb"] == "move"]
    # a band of slingers does not - they shoot less than half as far: her shooters stand them off
    assert situation.RANGE[SLINGER] + army.watch.MARGIN < reach - army.SALLY_MARGIN
    slingers, _band = raided_far_out(HOST, kind=SLINGER)
    assert [o["to"] for o in on_guard(HOST).decide(slingers) if o["verb"] == "move"] == [there]
    # a band they reach from her keep: they stay too
    near_farm = off(HOME, reach - 5)
    close = [unit(700 + i, NEAREST, SWORDSMAN, (near_farm[0] + i, near_farm[1])) for i in range(3)]
    reached = dict(picture(HOST, others=close), estate=[near_farm])
    orders = on_guard(HOST).decide(reached)
    assert [o["verb"] for o in orders if o["because"]["reason"] == "raid_at_home"] == ["attack"]
    # when the band is gone her shooters guard her keep again
    back = council.decide(dict(picture(HOST), estate=[OUT]))
    assert ("guard", ARCHERS, HOME) in [(o["verb"], o["units"], o["at"]) for o in back]
    assert council.sally is None


def test_her_shooters_do_not_go_out_to_a_tile_or_by_a_way_an_enemy_shooter_reaches():
    seen, band = raided_far_out(HOST)
    reach, margin = seen["reach"], army.watch.MARGIN
    tile = (OUT[0] + 4 - (reach - army.SALLY_MARGIN), OUT[1])
    # an archer of another place stands where he reaches the tile her shooters would go to
    lurking = dict(seen, shooters=[((tile[0], tile[1] + reach + margin), reach)])
    orders = on_guard(HOST).decide(lurking)
    assert [o["verb"] for o in orders if o["because"]["reason"] == "raid_at_home"] == ["attack"]
    # ... or their way from her keep to it, though not the tile itself
    halfway = ((HOME[0] + tile[0]) // 2, HOME[1])
    assert army.watch.under_fire(tile, [((halfway[0], halfway[1] + 3), 2)], margin) == 0
    by_the_way = dict(seen, shooters=[((halfway[0], halfway[1] + 3), 2)])
    assert not [o for o in on_guard(HOST).decide(by_the_way) if o["verb"] == "move"]
    # one tile farther off he reaches neither: they go
    clear = dict(seen, shooters=[((tile[0], tile[1] + reach + margin + 1), reach)])
    assert [o["verb"] for o in on_guard(HOST).decide(clear) if o["verb"] == "move"] == ["move"]
    # a shooter who comes to reach them while they are out sends them back onto her keep
    council = on_guard(HOST)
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
    return dict(picture(HOST, others=there), estate=[OUT])


def test_her_shooters_keep_the_tile_they_went_out_to_while_it_still_serves():
    reach, margin = situation.RANGE[ARCHER], army.SALLY_MARGIN
    council = on_guard(HOST)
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
    council = on_guard(HOST)
    assert not [o for o in council.decide(band_at(reach - 2)) if o["verb"] == "move"]
    assert council.sally is None
    # out already, they fall back before the same band instead of running home at once ...
    council = on_guard(HOST)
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
    seen = dict(picture(HOST, others=band), estate=[near_farm])
    assert len(seen["bands"]) == 1 and [u["nr"] for u in seen["threats"][HERS]] == [700]
    council = on_guard(HOST)
    council.out_of_reach = {700: (band[0]["x"], band[0]["y"])}
    assert council.decide(seen) == []
    # the same band wholly outside her radius is met at her farm
    away = [dict(u, x=u["x"] + 2) for u in band]
    met = on_guard(HOST).decide(dict(picture(HOST, others=away), estate=[near_farm]))
    assert [o["because"]["reason"] for o in met if o["verb"] == "attack"] == ["raid_at_home"]


# --- the seventh checker's findings (25.12.2026, belege/2026-12-25_verteidigung/pruefer7) ---


def straight_at(units, goal, pace=0.05):
    """The moves of these units, all of them straight at one tile."""
    return {u["nr"]: towards((u["x"], u["y"]), goal, pace) for u in units}


def moving_picture(others, moves, men=HOST, estate=(OUT,), **more):
    """Her picture with these enemy units and how they have moved; her farm stands at OUT."""
    names = ("popularity", "population", "housing", "tax_level", "rations", "pop_tax")
    empty = dict.fromkeys(names + situation.PARTS, 0)
    players = [dict(empty, slot=p, team=team, goods=[0] * 24) for p, team in TEAMS.items()]
    units = [unit(nr, HERS, SWORDSMAN, HOME) for nr in men] + [unit(1, HERS, LORD, HOME)]
    units += [unit(nr, HERS, ARCHER, HOME) for nr in ARCHERS] + list(others)
    view = {"tick": EARLY, "players": players, "units": [], "buildings": []}
    seen = situation.read(view, units, KEEPS, HERS, moves)
    return dict(seen, estate=list(estate), **more)


def guards(men=HOST):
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
    assert council.decide(seen) == [] and council.outing is None and council.sally is None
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
    assert council.decide(both) == [] and council.outing is None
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
    assert not army.outmatched_at_home(six, HOST[: army.swordsmen_against({SWORDSMAN: 2})])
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
    assert council.outing is None and council.sally is None
    assert {o["verb"] for o in home} == {"guard"}


def test_of_a_sortie_the_nearest_men_at_home_go_and_a_new_one_for_a_man_who_has_fallen():
    # U19: the choice of the men was tested by nothing
    band = [unit(700 + i, NEAREST, SWORDSMAN, (OUT[0] + 3 + i, OUT[1])) for i in range(2)]
    seen = moving_picture(band, None)
    takes = army.swordsmen_against({SWORDSMAN: 2})
    assert 1 < takes < 6
    nearest = HOST[10 : 10 + takes]
    where = {**seen["positions"], **{nr: off(HOME, 20) for nr in nearest}}
    abroad = HOST[-1]
    where[abroad] = off(HOME, army.HOME_RADIUS + 5)  # nearer still, but not at home
    placed = dict(seen, positions=where)
    council = guards()
    council.decide(moving_picture([], None))
    sent = [o["units"] for o in council.decide(placed) if o["verb"] == "attack"]
    assert sent == [nearest]
    # one of them falls: one more goes, the others are not ordered again
    alive = [nr for nr in HOST if nr != nearest[0]]
    fewer = moving_picture(band, None, men=alive)
    fewer = dict(fewer, positions={nr: at for nr, at in where.items() if nr != nearest[0]})
    more_men = [o["units"] for o in council.decide(fewer) if o["verb"] == "attack"]
    assert [len(units) for units in more_men] == [1] and more_men[0][0] not in nearest
    assert len(council.outing["units"]) == takes and set(nearest[1:]) <= set(
        council.outing["units"]
    )


def test_of_two_bands_at_her_buildings_the_one_nearer_to_her_keep_is_met_and_no_man_of_her_host_goes():
    near, far = off(HOME, -50), OUT
    bands = [unit(700, NEAREST, SWORDSMAN, off(far, 2)), unit(800, 4, SWORDSMAN, off(near, -2))]
    seen = moving_picture(bands, None, estate=[near, far])
    council = guards()
    assert [o["target"] for o in council.decide(seen) if o["verb"] == "attack"] == [800]
    # the men of a host that has set off are not sent, though they still stand at home
    council = guards()
    council.party = {"goal": ("march", NEAREST), "units": HOST[:22], "arrived": False}
    plan = council._sortie(seen, set(), False)
    assert [units for units, order in plan if order["verb"] == "attack"] == [HOST[22:24]]


def test_a_man_left_alone_at_an_enemy_goes_where_he_makes_up_the_number_that_enemy_takes():
    # U17: his fellow has fallen; alone he does not win, and nobody is free to join him
    first, second = (unit(700 + i, NEAREST, SWORDSMAN, off(HOME, 4 + 4 * i)) for i in range(2))
    council = on_guard(HOST[:4])
    council.decide(picture(HOST[:4], others=[first, second]))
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
    five = on_guard(HOST[:5])
    five.decide(picture(HOST[:5], others=[first, second]))
    gone = next(nr for nr, foe in five.marks.items() if foe == 700)
    left = [nr for nr in HOST[:5] if nr != gone]
    five.decide(picture(left, others=[first, second]))
    assert sorted(five.marks.values()) == [700, 700, 701, 701]


def test_the_man_farthest_from_his_enemy_is_taken_off_him_and_of_the_enemy_with_most_to_spare():
    # U19: whom she takes off, and from whom
    foes = [
        unit(700, NEAREST, SWORDSMAN, off(HOME, 4)),
        unit(701, NEAREST, SWORDSMAN, off(HOME, -4)),
    ]
    men = HOST[:7]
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


def test_a_man_is_taken_off_the_enemy_with_most_to_spare_not_off_the_nearest_one():
    foes = [
        unit(700, NEAREST, SWORDSMAN, off(HOME, 4)),
        unit(701, NEAREST, SWORDSMAN, off(HOME, -4)),
    ]
    council = on_guard(HOST[:8])
    council.decide(picture(HOST[:8], others=foes))
    at = {foe: sorted(nr for nr, his in council.marks.items() if his == foe) for foe in (700, 701)}
    assert [len(men) for men in at.values()] == [4, 4]
    # one of the four at the first enemy falls, and an archer comes who takes one man
    alive = [nr for nr in HOST[:8] if nr != at[700][0]]
    archer = unit(702, NEAREST, ARCHER, off(HOME, 12))
    council.decide(picture(alive, others=foes + [archer]))
    men = sorted(council.marks.values())
    assert [men.count(foe) for foe in (700, 701, 702)] == [3, 3, 1]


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
    assert council.trouble == [(name, "KeyError: %d" % NEAREST)]
    assert [o["verb"] for o in orders if o["mode"] == "defend"] == ["attack"]
    assert not [o for o in orders if o["mode"] == name]
    # it is over with the next picture that goes well
    setattr(council, part, getattr(army.Council(), part))
    council.decide(seen)
    assert council.trouble == []


def test_after_a_new_start_late_in_a_match_the_first_strike_is_like_a_later_one():
    # the eleventh checker (26.12.2026): her tally begins anew, and she raised a strike from her last peasant at once
    late = army.FIRST_STRIKE_BEFORE
    assert army.recruit(after_guard(idle=1, tick=late - 1))[:2] == (army.ASSASSIN, 1)
    assert army.recruit(after_guard(idle=1, tick=late)) is None
    assert army.recruit(after_guard(idle=army.SPARE, tick=late))[0] == army.ASSASSIN


def test_her_slaves_leave_the_house_her_own_assassins_tear_down():
    council = army.Council()
    seen = with_houses(picture(others=slaves()), HIS_GRANARY, HIS_MARKET)
    asked = []
    council.raids.decide = lambda s: asked.append(s["claimed"]) or {}
    council.strikes.claims = lambda: {45: 1.0}
    council.decide(dict(seen, claimed={46: 0.5}))
    council.decide(seen)
    assert asked == [{45: 1.0, 46: 0.5}, {45: 1.0}]
