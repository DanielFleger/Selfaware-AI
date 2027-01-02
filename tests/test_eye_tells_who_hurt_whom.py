"""ai/eye/harm.py: who took health from somebody, with what, and which function of the game did it. The game's memory is a stand-in
(test_eye_tells_everything.Game); the tables of what a hit takes are put into it as they stand in the game."""

import pytest

pytest.importorskip("lupa")

import test_eye_tells_everything as world  # noqa: E402

from ai.eye import harm as harms  # noqa: E402
from ai.eye import lives as lifes  # noqa: E402
from ai.eye import scene as scenes  # noqa: E402

LORD, SLINGER, ARCHER, SWORDSMAN = 55, 72, 22, 75
HERS, HIS, MATE = 1, 5, 2
SIDES = [dict(slot=1, team=1), dict(slot=2, team=1), dict(slot=5, team=2)]


class Field(world.Game):
    def takes(self, table, kind, much):
        self.put(world.KINDS + 4 * (table + kind), "<i", much)

    def says(self, nr, **fields):
        for name, value in fields.items():
            at, form, _ = scenes.MEMORY["unit"][name]
            self.put(world.UNITS + nr * 0x490 + at, "<" + form, value)

    def aims(self, nr, at):
        self.says(nr, targetingType=harms.AT_A_UNIT)
        self.says(nr, targetedUnitID__OR__engineerMannedSiegeEngineRef=at)

    def loses(self, nr, much):
        """Somebody is there, and in the next view he has so much less: who it was."""
        lives = lifes.Lives()
        view = {"players": SIDES}
        lives.take(self.look(), view)
        had = lives.here[nr].healths[-1]
        self.says(nr, health=had - much)
        lives.take(self.look(), view)
        (before, tick, loss, by) = lives.here[nr].harms[-1]
        assert (tick - before, loss) == (1, much)
        return by


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    field = Field(tmp_path)
    field.takes(scenes.STONE, LORD, 100)  # source: read in the game, 01.01.2027: 0x00B4ECBC
    field.takes(scenes.ARROW, LORD, 100)
    field.takes(scenes.BOLT, LORD, 150)
    field.takes(scenes.MELEE, 80 * SWORDSMAN + LORD, 1200)
    field.unit(6, LORD, HERS, (77, 210), (150000, 150000), 13)
    return field


def shooter(game, nr, tile, kind=SLINGER, owner=HIS, state="LOADING_SLING"):
    game.unit(nr, kind, owner, tile, state=world.scene_state(kind, state))


def test_the_one_the_game_names_is_told_when_his_weapon_takes_as_much(game):
    shooter(game, 9, (93, 219))
    game.says(6, lastAttackerUnitID=9, lastEncounteredEnemyPlayerID=HIS)
    assert game.loses(6, 100) == harms.Harm("stone", 1009, HIS, SLINGER, 0, 1, True)
    assert game.loses(6, 33).how == "stone", "a third for who shoots from below"


def test_a_shot_that_was_meant_for_somebody_beside_him(game):
    game.unit(34, ARCHER, HERS, (79, 210))
    shooter(game, 9, (93, 219))
    game.aims(9, 34)
    game.says(6, lastAttackerUnitID=9, lastEncounteredEnemyPlayerID=HIS)
    assert game.loses(6, 33) == harms.Harm("stone", 1009, HIS, SLINGER, 1034, 1, True)


def test_where_the_game_names_nobody_those_are_told_who_can_have_done_it(game):
    """As it was in the recording of 25.12.2026 at tick 18563: no name, five slingers who shoot at the archer beside her lord."""
    game.unit(34, ARCHER, HERS, (79, 210))
    for nr in range(9, 14):
        shooter(game, nr, (93, 210 + nr))
        game.aims(nr, 34)
    shooter(
        game, 20, (70, 200), 70, MATE, "MELEE_ATTACK"
    )  # an archer of her mate: an arrow takes as much
    game.aims(20, 34)
    shooter(game, 21, (200, 200))  # far away at somebody else
    game.unit(35, ARCHER, HERS, (199, 190))
    game.aims(21, 35)
    assert game.loses(6, 33) == harms.Harm("stone", 0, HIS, SLINGER, 1034, 5, False)


def test_a_blow_fire_and_an_old_name(game):
    game.unit(9, SWORDSMAN, HIS, (78, 210), state=world.scene_state(SWORDSMAN, "MELEE_ATTACK"))
    game.says(6, lastAttackerUnitID=9, lastEncounteredEnemyPlayerID=HIS)
    assert game.loses(6, 1200) == harms.Harm("blow", 1009, HIS, SWORDSMAN, 0, 1, True)
    assert game.loses(6, 25) == harms.Harm("fire", sure=False), "his name still stands there"
    game.says(6, lastAttackerUnitID=0)
    assert game.loses(6, 25) == harms.Harm("fire", 0, HIS, 0, 0, 1, True)


def test_what_nothing_explains_is_not_made_up(game):
    assert game.loses(6, 7) == harms.Harm("unknown")
    game.unit(9, SWORDSMAN, HIS, (78, 210))
    game.says(6, lastAttackerUnitID=9, lastEncounteredEnemyPlayerID=HIS)
    assert game.loses(6, 7) == harms.Harm("blow", 1009, HIS, SWORDSMAN, 0, 1, False)


def test_where_several_strike_him_at_once_and_the_sum_fits_nobody_they_are_told_together(game):
    for nr, kind in ((9, SWORDSMAN), (10, ARCHER)):
        game.unit(nr, kind, HIS, (78, 201 + nr), state=world.scene_state(kind, "MELEE_ATTACK"))
        game.says(nr, attackedUnitID=6)
    assert game.loses(6, 1234) == harms.Harm("several", 0, HIS, 0, 0, 2, False)


def test_a_pit_and_a_building_that_falls(game):
    game.building(3, harms.PIT, HIS, (77, 210), side=1)
    assert game.loses(6, 18000) == harms.Harm("pit", 0, HIS, 0, 0, 1, True)
    assert game.loses(6, 75000).how == "collapse"


def test_fear_makes_a_hit_stronger_and_half_of_it_is_left_of_an_engine(game):
    land = game.look().land
    assert harms.takes(land, "stone", SLINGER, LORD, 5) == [125, 41]
    assert harms.takes(land, "stone", SLINGER, LORD, -5) == [75, 25]
    game.takes(scenes.STONE, 58, 2000)
    assert harms.takes(game.look().land, "stone", SLINGER, 58) == [1000, 333]


def test_every_way_has_a_word_and_a_function():
    words = scenes.WORDS["harm"]
    ways = {*harms.TABLE, "engine", "blow", "fire", "pit", "collapse", "unknown"}
    ways |= {"hewn", "thrown", "flames", "repair", "several"}
    assert words.keys() == ways
    assert all(
        word["de"] and word["by"] and word["at"]
        for name, word in words.items()
        if name != "unknown"
    )


# ---- buildings
def house_loses(game, much, before=lambda: None):
    """Building 3 is there, and in the next view it has so much less."""
    lives = lifes.Lives()
    lives.take(game.look(), None)
    before()
    at = world.BUILDINGS + 3 * 0x32C + 0x10C
    game.put(at, "<h", 300 - much)
    line = lives.take(game.look(), None)
    life = lives.buildings[5003]
    ((_, _, loss, by),) = life["harms"]
    assert loss == much and line["D"] == [[3, much, *by]]
    return by


@pytest.fixture
def home(game):
    game.building(3, 76, HERS, (80, 200))
    return game


def test_who_strikes_at_a_building_is_told(home):
    home.unit(9, SWORDSMAN, HIS, (79, 201), state=world.scene_state(SWORDSMAN, "MELEE_ATTACK_WALL"))
    home.says(9, attackAtTileX=80, attackAtTileY=201)
    home.unit(10, SWORDSMAN, HIS, (70, 201))  # he only stands there
    assert house_loses(home, 20) == harms.Harm("hewn", 1009, HIS, SWORDSMAN, 0, 1, True)


def test_of_several_who_strike_at_it_their_kind_and_number_are_told(home):
    there = world.scene_state(SWORDSMAN, "MELEE_ATTACK_WALL")
    for nr in (9, 10):
        home.unit(nr, SWORDSMAN, HIS, (79, 191 + nr), state=there)
        home.says(nr, attackAtTileX=80, attackAtTileY=201)
    assert house_loses(home, 20) == harms.Harm("hewn", 0, HIS, SWORDSMAN, 0, 2, True)


def test_a_fire_is_told_with_who_has_laid_it(home):
    def burn():
        for name, value in dict(fireDuration=40, ifFireThenResponsiblePlayer=HIS).items():
            at, form, _ = scenes.MEMORY["building"][name]
            home.put(world.BUILDINGS + 3 * 0x32C + at, "<" + form, value)

    assert house_loses(home, 4, burn) == harms.Harm("flames", 0, HIS, sure=True)


def test_a_repair_and_a_loss_nobody_is_seen_for(home):
    assert house_loses(home, -100) == harms.Harm("repair", 0, HERS, sure=True)
    home.put(world.BUILDINGS + 3 * 0x32C + 0x10C, "<h", 300)
    assert house_loses(home, 50) == harms.Harm("unknown")
