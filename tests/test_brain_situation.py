"""The linked eyes (ai/brain/situation.py): what one SamurAI place makes of the eye's view and the list of units.

Four places as in the team match of 24.12.2026: the human (1) and SamurAI (2) against SamurAI (3) and the Snake (4)."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "situation.py"
spec = importlib.util.spec_from_file_location("samurai_situation", PATH)
situation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(situation)

KEEPS = {
    1: (73, 207),
    2: (131, 268),
    3: (272, 139),
    4: (322, 198),
}  # source: measured 24.12.2026 on the map Green Haven
TEAMS = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 4, 7: 5, 8: 6}  # empty places have a number too
MONK, ARCHER, SWORDSMAN, LORD, PEASANT = 37, 70, 75, 55, 1
HERS = 2


def place(slot, **more):
    goods = [0] * 24
    goods[14] = 7000 + slot  # everybody's gold is another number, so that a mix-up shows
    entry = {"slot": slot, "team": TEAMS[slot], "popularity": 7550, "population": 12, "housing": 18}
    parts = {"pop_tax": -300, "pop_food": 100, "pop_crowding": -50, "pop_fear": 25}
    parts.update(pop_ale=0, pop_religion=50, pop_fair=0)
    return dict(entry, tax_level=8, rations=2, goods=goods, **parts) | more


def view(units=None, buildings=None, **her):
    players = [place(slot, **(her if slot == HERS else {})) for slot in range(1, 9)]
    tables = {"units": units or {}, "buildings": buildings or {}}
    return dict(tables, tick=500, players=players)


def unit(nr, owner, kind, x, y):
    return {"nr": nr, "owner": owner, "type": kind, "x": x, "y": y}


def beside(slot, tiles):
    return KEEPS[slot][0] + tiles, KEEPS[slot][1]


HER_LORD = unit(1, HERS, LORD, *KEEPS[HERS])


def read(units=(HER_LORD,), the_view=None, keeps=KEEPS, me=HERS):
    return situation.read(the_view or view(), units, keeps, me)


def test_allies_and_enemies_are_told_by_the_team_numbers():
    s = read()
    assert (s["me"], s["team"], s["allies"], s["enemies"]) == (2, 1, [1], [3, 4])
    other = read(me=3)
    assert (other["team"], other["allies"], other["enemies"]) == (2, [4], [1, 2])


def test_of_the_others_she_knows_the_team_and_of_her_own_lord_where_he_stands_and_his_health():
    s = read(units=(dict(HER_LORD, health=9000), unit(2, 3, LORD, *KEEPS[3])))
    assert s["own_lord"] == (KEEPS[HERS], 9000)
    assert s["teams"] == {1: 1, 3: 2, 4: 2}
    assert read(units=()).get("own_lord") is None


def test_a_place_without_a_keep_is_nobody():
    s = read(keeps={2: KEEPS[2], 4: KEEPS[4]})
    assert (s["allies"], s["enemies"]) == ([], [4])


def test_an_enemy_whose_lord_has_fallen_is_no_goal_any_more_and_his_men_are_feared_until_they_are_gone():
    lords = [HER_LORD, unit(30, 3, LORD, *KEEPS[3])]
    units, seen = [*lords, unit(40, 4, ARCHER, *beside(4, 1))], {3, 4}
    s = situation.read(view(), units, KEEPS, HERS, lords=seen)
    assert (set(s["keeps"]), s["enemies"]) == ({1, 2, 3}, [3, 4])
    assert s["hostile"] == {40: beside(4, 1)}
    # whose lord she has never seen has not fallen, nor has anybody when there is no list
    assert set(situation.read(view(), units, KEEPS, HERS, lords={3})["keeps"]) == set(KEEPS)
    assert set(situation.read(view(), None, KEEPS, HERS, lords=seen)["keeps"]) == set(KEEPS)


def test_without_a_keep_of_her_own_she_has_no_home():
    assert read(keeps={1: KEEPS[1], 3: KEEPS[3]})["home"] is None


def test_her_own_economy_is_read_in_the_units_a_player_sees():
    goods = [0] * 24
    for index, number in ((1, 40), (3, 30), (9, 1), (10, 2), (11, 4), (12, 8), (14, 1500)):
        goods[index] = number
    s = read(the_view=view({"2:1": 3, "1:1": 9}, {"2:8": 1, "2:3": 2, "3:8": 5}, goods=goods))
    assert (s["wood"], s["stone"], s["food"], s["gold"]) == (40, 30, 15, 1500)
    assert (s["popularity"], s["tax_level"], s["rations"]) == (75.5, 8, 2)
    assert (s["population"], s["housing"], s["idle_peasants"]) == (12, 18, 3)
    assert s["buildings"] == {8: 1, 3: 2}


def test_the_weekly_change_leaves_the_tax_out():
    assert read()["weekly_change_without_tax"] == 1.25


def test_nothing_of_another_players_treasury_or_popularity_is_in_the_picture():
    secret = 987654
    spied = view()
    for player in spied["players"]:
        if player["slot"] != HERS:
            hidden = set(player) - {"slot", "team", "goods"}
            player.update(dict.fromkeys(hidden, secret), goods=[secret] * 24)
    assert str(secret) not in str(read(the_view=spied))
    assert read(the_view=spied) == read()


def test_health_and_target_of_another_players_unit_do_not_get_into_the_picture():
    raider = dict(unit(9, 4, ARCHER, *beside(HERS, 5)), health=987654, target=1)
    assert read([raider])["threats"] == {2: [unit(9, 4, ARCHER, *beside(HERS, 5))]}


def test_the_army_is_her_own_fighters_without_the_lord_and_the_peasants():
    at = KEEPS[HERS]
    units = [unit(9, 2, MONK, *at), unit(5, 2, SWORDSMAN, *at), unit(7, 2, ARCHER, *at)]
    units += [HER_LORD, unit(2, 2, PEASANT, *at), unit(3, 1, MONK, *at)]
    s = read(units)
    assert s["army"] == {"melee": [5, 9], "ranged": [7], "raiders": []}
    assert s["positions"] == dict.fromkeys((5, 7, 9), at)


@pytest.mark.parametrize("units", [None, []])
def test_without_the_list_of_units_she_is_blind_and_sees_no_army_and_no_threat(units):
    s = read(units)
    assert s["blind"] and s["threats"] == {} and s["hostile"] == {}
    assert s["army"] == {"melee": [], "ranged": [], "raiders": []}
    assert not read()["blind"]


def test_empty_tables_that_arrive_as_lists_are_read_as_empty():
    bare = dict(view(), units=[], buildings=[])
    s = read(the_view=bare)
    assert (s["buildings"], s["idle_peasants"], s["enemy_fighters"]) == ({}, 0, {3: 0, 4: 0})


def test_enemy_fighters_near_her_keep_and_near_an_allys_keep_are_threats_nearest_first():
    far = situation.THREAT_RADIUS
    units = [
        unit(20, 3, ARCHER, *beside(2, far)),
        unit(21, 4, MONK, *beside(2, 3)),
        unit(22, 4, MONK, *beside(1, -5)),
        unit(23, 4, MONK, *beside(2, far + 1)),
        unit(24, 1, MONK, *beside(2, 1)),
        unit(25, 4, PEASANT, *beside(2, 1)),
        unit(26, 0, MONK, *beside(2, 1)),
    ]
    threats = read(units)["threats"]
    assert {slot: [u["nr"] for u in found] for slot, found in threats.items()} == {
        2: [21, 20],
        1: [22],
    }


def test_an_enemy_at_an_enemys_keep_threatens_nobody():
    assert read([unit(20, 3, MONK, *KEEPS[4])])["threats"] == {}


def test_a_lord_is_a_threat_only_away_from_his_own_keep():
    near = dict(KEEPS)
    near[3] = beside(
        2, 30
    )  # a castle so near that its lord at home stands within the threat radius
    at_home = unit(30, 3, LORD, *near[3])
    away = unit(30, 3, LORD, *beside(2, 5))
    assert read([at_home], keeps=near)["threats"] == {}
    assert [u["nr"] for u in read([away], keeps=near)["threats"][2]] == [30]


def test_the_enemy_lords_are_named_by_their_unit_numbers():
    units = [HER_LORD, unit(30, 3, LORD, *KEEPS[3]), unit(31, 1, LORD, *KEEPS[1])]
    assert read(units)["enemy_lords"] == {3: 30}


def test_the_fighters_of_each_enemy_are_counted_without_lord_peasants_and_slaves():
    # what a host against him has to beat; his slaves light buildings and do not stand in a fight
    counts = {"3:37": 12, "3:70": 2, "3:55": 1, "3:71": 6, "4:1": 8, "4:22": 6, "1:24": 7}
    s = read(the_view=view(counts))
    assert s["enemy_fighters"] == {3: 14, 4: 6}


def test_she_sees_who_stands_at_which_castle_and_how_far_the_enemys_shooters_reach():
    # Daniel 25.12.2026: "das auge ist komplett nur muss es halt schlau in ein gehirn ... gebracht werden"
    near = situation.THREAT_RADIUS
    units = [
        HER_LORD,
        unit(40, 3, MONK, *beside(3, 2)),  # at his own castle
        unit(41, 3, ARCHER, *KEEPS[3]),  # a shooter at his own castle
        unit(42, 3, MONK, *beside(3, near + 1)),  # away from it
        unit(43, 3, SLAVE, *beside(3, 1)),  # his slaves are no fighters
        unit(44, 1, MONK, *beside(1, 3)),  # her ally's fighter at his own keep
        unit(45, 1, MONK, *beside(1, near + 1)),
    ]
    s = read(units)
    assert s["defence"] == {3: 2, 4: 0}
    assert s["field"] == {3: 1, 4: 0}  # one of his fighters has left his castle
    assert s["guards"] == {1: 1}
    assert s["shooters"] == [(KEEPS[3], situation.RANGE[ARCHER])]
    # what a slave of hers has to fear on his way: every fighter with his tile and how far he shoots, the slaves of the
    # enemy too - they were among the fighters the danger was measured with
    away, slave = beside(3, near + 1), beside(3, 1)
    archer = (KEEPS[3], situation.RANGE[ARCHER])
    assert sorted(s["foes"]) == sorted([(beside(3, 2), 0), archer, (away, 0), (slave, 0)])
    assert s["houses"] is None  # her starter fills it from the list of buildings
    assert (
        read([])["defence"] == {} == read([])["field"]
    )  # without the list she does not know who stands where


def test_every_ware_of_hers_is_in_the_picture_by_the_number_the_market_knows_it_by():
    s = read()
    assert s["goods"][15] == 7000 + HERS  # gold is ware 15; everybody's is another number
    assert sorted(s["goods"]) == list(range(1, 25))


def test_assassins_she_does_not_see_do_not_count_among_an_enemys_fighters():
    # the eye counts every unit of a place, the hidden ones too; she reckons only with the ones she sees
    # (ai/catalog/fairness.json F9; the second checker's P11: 40 hidden assassins made her host 40 strong)
    seen = situation.ASSASSIN_SEEN
    hidden = unit(50, 4, ASSASSIN, *beside(HERS, seen + 1))
    shown = unit(51, 4, ASSASSIN, *beside(HERS, seen))
    counts = {"4:%d" % ASSASSIN: 2, "4:22": 6}
    s = read([HER_LORD, hidden, shown], the_view=view(counts))
    assert s["enemy_fighters"] == {3: 0, 4: 7}


def test_of_the_bridges_table_only_what_anybody_sees_of_a_unit_is_taken_along():
    # the table holds health and targets too (ai/record/tables.py); they are for the record of a match, not for her play
    table = {
        "columns": ["number", "owner", "type", "x", "y", "health", "state", "target_unit"],
        "rows": [[30, 2, 37, 138, 276, 900, 101, 116], [116, 4, 24, 344, 218, 350, 124, 0]],
    }
    seen = situation.units_seen(table)
    assert seen == [unit(30, 2, MONK, 138, 276), unit(116, 4, 24, 344, 218)]
    assert situation.units_seen({"columns": table["columns"], "rows": []}) == []


def test_the_columns_of_the_table_may_stand_in_any_order():
    table = {"columns": ["y", "x", "type", "owner", "number"], "rows": [[276, 138, 37, 2, 30]]}
    assert situation.units_seen(table) == [unit(30, 2, MONK, 138, 276)]


OWN_COLUMNS = (
    "number",
    "owner",
    "type",
    "x",
    "y",
    "state",
    "walk_x",
    "walk_y",
    "health",
    "melee_target",
)


def table_of(rows):
    """Her list of units; a row without its last number belongs to somebody who strikes at nobody."""
    return {"columns": OWN_COLUMNS, "rows": [row + [0] * (10 - len(row)) for row in rows]}


OWN = table_of(
    [
        [30, 2, 37, 138, 276, 1, 138, 276, 900],  # a monk of hers who stands where he wanted to go
        [31, 2, 37, 140, 276, 1, 146, 284, 800],  # one on his way
        [32, 2, 37, 141, 276, 106, 141, 276, 300, 116],  # one who fights where he stands
        # a peasant away from fire and keep: on his way to the post or to a workplace, or just appeared - all three
        # read 109 (team probes 4, 5 and 7)
        [56, 2, 1, 136, 278, 109, 136, 278, 100],
        [57, 2, 1, 136, 279, 0, 136, 279, 100],  # a recruit a moment later: state 0 (team probe 5)
        # one who has just come and still stands at her keep (team probes 5 and 7)
        [52, 2, 1, 134, 277, 5, 134, 277, 100],
        [53, 2, 1, 136, 278, 8, 136, 278, 100],  # a peasant at the camp fire
        [54, 2, 1, 133, 280, 7, 134, 281, 100],  # and one walking to it
        [116, 4, 24, 344, 218, 1, 344, 218, 500],  # somebody else's unit standing still
    ]
)


def test_of_her_own_units_she_also_knows_who_stands_idle_and_which_peasants_wait_or_are_away():
    seen = {u["nr"]: u for u in situation.units_seen(OWN, HERS)}
    assert [nr for nr, u in seen.items() if u.get("idle")] == [30, 56, 57, 52, 53]
    assert [nr for nr, u in seen.items() if u.get("waits")] == [53, 54]
    assert [nr for nr, u in seen.items() if u.get("busy")] == [
        56,
        57,
    ]  # neither at the fire nor at the keep
    assert [seen[nr]["health"] for nr in (30, 31, 32)] == [900, 800, 300]
    # of the others only what anybody sees
    assert not {"idle", "busy", "health"} & set(seen[116])
    # nobody asked for: nothing more than the five
    assert not {"idle", "health"} & set(situation.units_seen(OWN)[0])


def test_the_picture_names_her_idle_fighters_and_counts_her_peasants_at_the_fire_and_away():
    s = read(situation.units_seen(OWN, HERS) + [HER_LORD])
    assert s["idle"] == [30] and s["busy_peasants"] == 2  # the idle peasants are no fighters
    # what her melee units have left, for the reckoning of a strike; {} while she has no list
    assert s["health"] == {30: 900, 31: 800, 32: 300} and read()["health"] == {}
    assert (
        s["waiting_peasants"] == 2
    )  # not the ones away, and not the one who still stands at her keep
    assert read()["idle"] == [] and read()["busy_peasants"] == 0 and read()["waiting_peasants"] == 0
    assert read(units=None)["waiting_peasants"] is None  # without the list she does not know


def test_who_stands_short_of_where_he_wanted_to_go_halts():
    rows = [
        [71, 2, MONK, 140, 276, 1, 146, 284, 100],
        [72, 2, MONK, 141, 276, 1, 141, 276, 100],  # he has come there
        [73, 2, MONK, 142, 276, 101, 146, 284, 100],  # he walks
        [74, 2, MONK, 143, 276, 106, 146, 284, 100],  # somebody holds him up
        [76, 4, MONK, 300, 200, 1, 301, 201, 100],  # not hers
    ]
    seen = {u["nr"]: u for u in situation.units_seen(table_of(rows), HERS)}
    assert {nr: u.get("halts") for nr, u in seen.items()} == {
        71: True,
        72: False,
        73: False,
        74: False,
        76: None,
    }
    assert [nr for nr, u in seen.items() if u.get("idle")] == [72]


def test_whoever_stands_there_for_good_has_nothing_to_do_either():
    units = situation.units_seen(OWN, HERS) + [HER_LORD]
    s = situation.read(view(), units, KEEPS, HERS, None, {31, 56, 116})
    # a peasant is no fighter, and what others do is theirs
    assert s["idle"] == [30, 31] and read(units)["idle"] == [30]


SLAVE, ASSASSIN = situation.RAIDERS[0], situation.ASSASSIN


def test_she_knows_where_her_men_go_and_whom_the_game_leads_home_again():
    # from when he is raised until his first order at an enemy a man is in state 105
    rows = [
        [71, 2, SLAVE, 140, 276, 105, 160, 284, 100],
        [72, 2, ASSASSIN, 141, 276, 105, 141, 276, 100],
        [73, 2, ASSASSIN, 142, 276, 101, 150, 270, 100],
        [74, 2, ARCHER, 143, 276, 105, 143, 280, 100],
        [75, 2, PEASANT, 144, 276, 105, 144, 281, 100],
        [76, 4, SLAVE, 300, 200, 105, 301, 201, 100],  # not hers
    ]
    seen = {u["nr"]: u for u in situation.units_seen(table_of(rows), HERS)}
    assert {nr: u["goes"] for nr, u in seen.items() if nr < 75} == {
        71: (160, 284),
        72: (141, 276),
        73: (150, 270),
        74: (143, 280),
    }
    assert [seen[nr]["unsent"] for nr in (71, 72, 73)] == [True, True, False]
    assert not {"goes", "unsent"} & set(seen[76])
    s = read([*seen.values(), HER_LORD])
    # in the picture: her fighters, not her peasants; and only who goes at an enemy hand to hand is led home
    assert sorted(s["goes"]) == [71, 72, 73, 74] and s["goes"][73] == (150, 270)
    assert s["unsent"] == [71, 72]
    assert read()["goes"] == {} and read()["unsent"] == []


def test_she_sees_whom_each_of_her_men_fights():
    # the game stops whoever walks past an enemy, and after that one has fallen he stands on for a while (hands.Press)
    rows = [
        [71, 2, ASSASSIN, 140, 276, 106, 160, 284, 100, 116],
        [72, 2, ASSASSIN, 141, 276, 106, 160, 284, 100, 0],  # his enemy has fallen
        [
            73,
            2,
            ASSASSIN,
            142,
            276,
            101,
            160,
            284,
            100,
            116,
        ],  # walks: whom he struck before does not count
        [74, 2, ASSASSIN, 143, 276, 107, 160, 284, 100, 0],  # at a house
        [75, 2, 1, 144, 276, 106, 160, 284, 100, 116],  # a peasant of hers
    ]
    seen = situation.units_seen(table_of(rows), HERS)
    assert [u["fights"] for u in seen] == [116, 0, None, None, 116]
    assert read([*seen, HER_LORD])["fights"] == {71: 116, 72: 0}
    assert read()["fights"] == {}


def test_she_sees_which_of_her_slaves_only_strolls():
    # he takes 16 ticks for a tile then instead of 12, and goes on so whatever she tells him (schlendern.txt)
    rows = [
        [71, 2, SLAVE, 140, 276, situation.STANDING, 160, 284, 100],
        [72, 2, SLAVE, 141, 276, 2, 160, 284, 100],
        [73, 2, SLAVE, 142, 276, 101, 160, 284, 100],  # runs
        [74, 2, SLAVE, 143, 276, situation.STANDING, 143, 276, 100],  # stands where he wanted to go
        [75, 2, ASSASSIN, 144, 276, situation.STANDING, 160, 284, 100],  # walks as fast as ever
        [76, 4, SLAVE, 300, 200, situation.STANDING, 160, 284, 100],  # not hers
    ]
    seen = situation.units_seen(table_of(rows), HERS)
    assert read([*seen, HER_LORD])["strolls"] == {71, 72} and read()["strolls"] == set()


def test_her_slaves_are_no_part_of_her_host():
    # team probe 9 (24.12.2026): all six start slaves of each place marched with the swordsmen and were gone
    at = KEEPS[HERS]
    s = read([HER_LORD, unit(5, 2, SWORDSMAN, *at), unit(6, 2, SLAVE, *at), unit(8, 2, SLAVE, *at)])
    assert s["army"] == {"melee": [5], "ranged": [], "raiders": [6, 8]}
    assert s["positions"][6] == at  # where they stand she knows: a raid will need it


def test_an_enemys_slave_at_her_keep_is_a_threat_all_the_same():
    raider = unit(40, 4, SLAVE, *beside(HERS, 3))  # he lights buildings
    assert read([HER_LORD, raider])["threats"] == {2: [raider]}


def test_every_enemy_fighter_she_sees_is_named_with_his_tile_wherever_he_stands():
    far = unit(
        30, 3, MONK, 200, 200
    )  # between the castles: no threat at a keep, but her host may run into him
    friend = unit(31, 1, MONK, 201, 200)
    s = read([HER_LORD, far, friend, unit(32, 3, PEASANT, 202, 200)])
    assert s["hostile"] == {30: (200, 200)} and s["threats"] == {}


def test_an_enemy_assassin_is_seen_only_near_one_of_her_soldiers():
    # ai/catalog/fairness.json F9 and tactics.json mil.assassin_blind_path: 20 tiles
    seen = situation.ASSASSIN_SEEN
    hidden = unit(50, 4, ASSASSIN, *beside(HERS, seen + 1))
    shown = unit(51, 4, ASSASSIN, *beside(HERS, seen))
    s = read([HER_LORD, hidden, shown])  # her lord stands at her keep
    assert s["hostile"] == {51: (shown["x"], shown["y"])}
    assert [u["nr"] for u in s["threats"][2]] == [51]
    # a peasant of hers beside him does not show him: peasants and workers do not count
    worker = unit(2, 2, PEASANT, hidden["x"], hidden["y"])
    assert 50 not in read([HER_LORD, hidden, worker])["hostile"]


def test_assassins_at_an_allys_keep_are_seen_by_his_soldiers_and_are_a_threat_there():
    """The game shows them as soon as any enemy of theirs stands near (sight_terrain_rules.json)."""
    at_him = unit(50, 4, ASSASSIN, *beside(1, 5))
    worker = unit(61, 1, PEASANT, at_him["x"], at_him["y"])
    assert read([HER_LORD, at_him, worker])["threats"] == {}
    s = read([HER_LORD, at_him, worker, unit(60, 1, ARCHER, *beside(1, 0))])
    assert [u["nr"] for u in s["threats"][1]] == [50]
    # a soldier of another enemy of hers tells her nothing she would count on
    assert 50 not in read([HER_LORD, at_him, unit(62, 3, ARCHER, *beside(1, 0))])["hostile"]


def test_fighters_of_an_ally_at_an_enemys_keep_are_counted_there():
    # he attacks that enemy: her host goes with him (ai/brain/army.py)
    reach = situation.THREAT_RADIUS
    units = [
        HER_LORD,
        unit(60, 1, MONK, *beside(3, 5)),  # two fighters of her ally at the keep of place 3
        unit(61, 1, ARCHER, *beside(3, reach)),
        unit(62, 1, MONK, *beside(3, reach + 1)),  # one too far away
        unit(63, 1, PEASANT, *beside(3, 2)),  # a peasant of his
        unit(64, 2, MONK, *beside(3, 2)),  # her own fighter
        unit(65, 4, MONK, *beside(3, 2)),  # the other enemy's
    ]
    assert read(units)["allies_at"] == {3: 2, 4: 0}
    assert read()["allies_at"] == {3: 0, 4: 0} and read(None)["allies_at"] == {3: 0, 4: 0}


def test_of_every_lord_she_knows_what_he_has_left_and_of_nobody_else_who_is_not_hers():
    # ai/catalog/fairness.json F12
    lord = situation.LORD
    rows = [
        [3, HERS, lord, 134, 277, 1, 134, 277, 900],
        [4, 4, lord, 344, 218, 1, 344, 218, 500],
        [5, 4, MONK, 345, 218, 1, 345, 218, 400],
    ]
    seen = {u["nr"]: u for u in situation.units_seen(table_of(rows), HERS)}
    assert (seen[3]["health"], seen[4]["health"]) == (900, 500) and "health" not in seen[5]
    assert "idle" in seen[3] and "idle" not in seen[4]


def test_her_engines_and_engineers_are_no_fighters_but_she_knows_them():
    """Tower ballistas stood in her castle in the Saladin match of 01.01.2027 (match_20270101T013036Z), and nobody was raised for them:
    the list she looked them up in held fighters only."""
    seen = read(
        (HER_LORD, unit(7, HERS, 61, 100, 101), unit(8, HERS, 30, 90, 91), unit(9, 1, 61, 5, 5))
    )
    assert seen["machines"] == {7: (61, (100, 101)), 8: (30, (90, 91))}
    assert not {7, 8} & set(seen["kinds"]) and not {7, 8} & set(seen["positions"])


def test_she_sees_which_engineer_of_an_enemy_carries_a_pot_of_oil():
    place, me = 4, HERS
    columns = [
        "number",
        "owner",
        "type",
        "x",
        "y",
        "state",
        "walk_x",
        "walk_y",
        "health",
        "melee_target",
    ]
    engineer = situation.ENGINEER
    rows = [
        [70, place, engineer, 344, 218, 11, 344, 218, 500, 0],
        [71, place, engineer, 345, 218, 1, 345, 218, 500, 0],
        [72, me, engineer, 138, 276, 11, 138, 276, 500, 0],
    ]
    seen = situation.units_seen({"columns": columns, "rows": rows}, me)
    assert [u["nr"] for u in seen if u.get("oil")] == [70, 72]
    s = read([*seen, HER_LORD])
    assert s["pourers"][place] == [(344, 218)] and not any(
        tiles for other, tiles in s["pourers"].items() if other != place
    )
