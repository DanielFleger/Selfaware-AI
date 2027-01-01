"""ai/eye/lives.py: from the first tick to the last, where everybody was, what he did and why, and which function made him do it.
The game's memory is a stand-in (test_eye_tells_everything.Game); the eye and its files are real."""

import json

import pytest

pytest.importorskip("lupa")

import test_eye_tells_everything as world  # noqa: E402

from ai.eye import lives as lifes  # noqa: E402
from ai.eye import scene as scenes  # noqa: E402

AT = world.UNITS
SPOT = lambda x, y: 400 * y + x  # noqa: E731


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return world.Game(tmp_path)


def where(game, nr, tile):
    game.put(AT + nr * 0x490 + 0xC4, "<hh", *tile)


def state(game, nr, name):
    kind = game.look().units.get(nr, "unitType")
    game.put(AT + nr * 0x490 + 0x2C0, "<h", world.scene_state(kind, name))


def field(game, nr, name, value):
    at, form, _ = scenes.MEMORY["unit"][name]
    game.put(AT + nr * 0x490 + at, "<" + form, value)


def orders(game, **told):
    seed = game.look().seed
    text = json.dumps({"seed": seed, "tick": 1, "units": {n[1:]: o for n, o in told.items()}})
    (game.folder / "tasks2.json").write_text(text)


def test_the_whole_life_of_an_assassin(game):
    """Recruited, told to gather, sent at the lord, struck down by an archer: every step with its reason and its rule."""
    lines = []
    lives = lifes.Lives(lines.append)
    game.unit(3, world.ARCHER, world.HIS, (120, 200))
    lives.take(game.look())
    game.unit(5, world.ASSASSIN, world.HERS, (100, 200))
    orders(game, u5=["strike_gathers", "move", [102, 200]])
    state(game, 5, "MOVE_TO_DESTINATION")
    game.walk(5, (100, 200), [2, 2])
    lives.take(game.look())
    born = lives.last
    for x in (101, 102):
        where(game, 5, (x, 200))
        lives.take(game.look())
    orders(game, u5=["strike_lord", "attack", 3])
    lives.take(game.look())
    sent = lives.last
    state(game, 5, "MELEE_ATTACK")
    field(game, 5, "attackedUnitID", 3)
    lives.take(game.look())
    struck = lives.last
    game.put(AT + 5 * 0x490 + 0x3C8, "<i", 0)
    field(game, 5, "lastAttackerUnitID", 3)
    field(game, 5, "dying", 1)
    lives.take(game.look())
    game.put(AT + 5 * 0x490 + 0x8C, "<H", 0)  # his place is empty
    lives.take(game.look())

    life = lives.units[1005]
    assert (life.born, life.gone, life.killer) == (born, lives.last, 1003)
    assert list(life.tiles) == [SPOT(100, 200), SPOT(101, 200), SPOT(102, 200)]
    told = lives.told(1005)
    assert [step["by"][0]["rule"] for step in told[:2]] == ["strike_gathers", "strike_lord"]
    assert told[0]["tiles"] == 2 and told[0]["aim"] == SPOT(102, 200) and told[1]["aim"] == "u3"
    assert told[1]["from"] == sent and told[2]["from"] == struck
    # the order has not changed when he begins to strike: it is the game that has made him do it
    assert told[2]["by"][0]["who"] == "game" and told[2]["by"][0]["at"].startswith("0x00")
    assert all(step["why"] and step["does"] for step in told)
    assert lives.when(1005, born)["tile"] == (100, 200) and lives.when(1005, born - 1) is None
    assert lives.when(1005, sent)["aim"] == "u3" and lives.when(1005, lives.last) is None


def test_the_lines_alone_tell_the_same_lives(game, tmp_path):
    """What stands in the file is all there is: read again, it gives the same lives, also after a power cut in the last line."""
    scribe = lifes.Scribe(str(tmp_path / "lives"))
    game.building(7, world.HUT, world.HERS, (110, 200), entry=(111, 203), workers=[4], places=1)
    game.tree(1, world.OLIVE, (120, 200))
    game.unit(4, world.WOODCUTTER, world.HERS, (100, 200), u338=7)
    game.walk(4, (100, 200), [2, 2])
    view = {"map": "test", "players": [{"slot": 2, "population": 9, "goods": [0, 40]}]}
    for x in (100, 101, 102, 102):
        where(game, 4, (x, 200))
        assert scribe.take(game.look(), view)
        view = json.loads(json.dumps(view))
        view["players"][0]["goods"][1] += 1
    game.put(world.TREES + world.TREE_SIZE + scenes.MEMORY["tree"]["state"][0], "<h", 0)
    assert scribe.take(game.look(), view)
    lives, loose = scribe.lives, scribe.path
    with open(loose, encoding="utf-8") as file:
        head, *rest = file.read().splitlines()
    assert json.loads(head)["map"] == "test" and rest == scribe.lines
    with open(loose, "a", encoding="utf-8") as file:
        file.write('{"t": 9')
    read = lifes.Lives.read(loose)
    scribe.close()
    scribe.packing.join()
    assert not (tmp_path / "lives" / loose).exists()
    for again in (read, lifes.Lives.read(loose + ".gz")):
        assert again.units.keys() == lives.units.keys() and again.told(1004) == lives.told(1004)
        assert (again.first, again.last) == (lives.first, lives.last)
        assert again.buildings == lives.buildings and again.trees == lives.trees
        assert again.players == lives.players
    assert lives.trees[9001]["gone"] == lives.last and lives.buildings[5007]["gone"] is None
    assert [much["g2"] for _, much in lives.players[2]] == [40, 41, 42, 43, 44]


def test_a_number_that_somebody_else_has_now_is_another_life(game):
    lives = lifes.Lives()
    game.unit(4, world.ARCHER, world.HERS, (100, 200))
    lives.take(game.look())
    game.unit(4, world.WOODCUTTER, world.HIS, (150, 200))
    field(game, 4, "uid", 7777)
    lives.take(game.look())
    old, new = lives.units[1004], lives.units[7777]
    assert (old.gone, old.killer, new.born, new.gone) == (lives.last, 0, lives.last, None)
    assert (old.kind, new.kind, lives.here[4]) == (world.ARCHER, world.WOODCUTTER, new)


def test_a_peasant_who_is_recruited_stays_the_same_man_and_is_told_as_what_he_is(game):
    lives = lifes.Lives()
    game.unit(4, world.PEASANT, world.HERS, (100, 200), health=(100, 100))
    lives.take(game.look())
    game.unit(4, world.ARCHER, world.HERS, (100, 200), health=(3000, 3000))
    lives.take(game.look())
    recruited = lives.last
    game.unit(4, world.ARCHER, world.HIS, (100, 200), health=(3000, 3000))
    lives.take(game.look())
    life = lives.units[1004]
    assert life.was(recruited - 1) == (world.HERS, world.PEASANT, 100)
    assert life.was(recruited) == (world.HERS, world.ARCHER, 3000)
    assert (life.owner, life.kind, life.most) == (world.HIS, world.ARCHER, 3000)
    before, now = lives.when(1004, recruited - 1), lives.when(1004, recruited)
    assert (before["kind"], now["kind"], now["most"]) == (world.PEASANT, world.ARCHER, 3000)
    assert life.did[1][1].startswith(
        "%d|" % world.ARCHER
    )  # and what he does is what an archer does


def test_a_fighter_seen_before_her_first_orders_gets_his_reason_with_them(game):
    lives = lifes.Lives()
    game.unit(5, world.ASSASSIN, world.HERS, (100, 200))
    lives.take(game.look())
    assert lives.when(1005, lives.last)["task"] != "free"
    orders(game)  # her starter is there now, and it has none for him
    lives.take(game.look())
    assert lives.when(1005, lives.last)["task"] == "free"


def test_a_view_that_goes_wrong_costs_nothing_of_the_lives(game, monkeypatch):
    lines = []
    lives = lifes.Lives(lines.append)
    game.unit(4, world.ARCHER, world.HERS, (100, 200))
    lives.take(game.look())
    where(game, 4, (101, 200))
    state(game, 4, "MOVE_TO_DESTINATION")
    with monkeypatch.context() as broken:
        broken.setattr(lives, "_trees", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            lives.take(game.look())
    lives.take(game.look())
    again = lifes.Lives()
    for line in lines:
        again.add(json.loads(line))
    assert len(lines) == 2 and again.told(1004) == lives.told(1004)
    assert again.units[1004].tile(again.last) == (101, 200)


def test_a_full_disk_ends_the_file_but_not_the_lives(game, tmp_path):
    scribe = lifes.Scribe(str(tmp_path / "lives"))
    game.unit(4, world.ARCHER, world.HERS, (100, 200))
    scribe.take(game.look())

    class Full:
        def write(self, _):
            raise OSError("no space left")

        def close(self):
            raise OSError("no space left")

    scribe.file.close()
    scribe.file = Full()
    assert scribe.take(game.look()) and scribe.take(game.look())
    scribe.packing.join()
    assert len(scribe.lines) == 3 and "no space left" in scribe.trouble


def test_a_file_somebody_reads_just_then_stays_as_it_is(tmp_path, monkeypatch):
    path = tmp_path / "lives.jsonl"
    path.write_text('{"t":1}\n')
    monkeypatch.setattr(
        lifes.os, "remove", lambda *_: (_ for _ in ()).throw(PermissionError("in use"))
    )
    lifes.pack(str(path))
    assert lifes.Lives.read(str(path)).last == lifes.Lives.read(str(path) + ".gz").last == 1


def test_nothing_new_is_a_short_line_and_missed_ticks_are_told(game):
    lines = []
    lives = lifes.Lives(lines.append)
    game.unit(4, world.ARCHER, world.HERS, (100, 200))
    scene = game.look()
    assert lives.take(scene) and lives.take(scene) is None  # the same moment is no new line
    lives.take(game.look())
    assert json.loads(lines[1]) == {"t": scene.tick + 1}
    game.tick += 5
    lives.take(game.look())
    assert json.loads(lines[2]) == {"t": scene.tick + 7, "o": 5} and lives.missed == 5


def test_an_earlier_moment_of_the_match_begins_a_new_book(game, tmp_path):
    """A saved game was loaded: what comes after it is another course of things, and the first one stays as it is."""
    scribe = lifes.Scribe(str(tmp_path / "lives"))
    game.unit(4, world.ARCHER, world.HERS, (100, 200))
    game.tick = 200
    scribe.take(game.look())
    scribe.take(game.look())
    game.tick = 150
    scribe.take(game.look())
    assert scribe.number == 2 and scribe.lives.first == 150 and len(scribe.lines) == 1
    game.put(world.VIEW, "<i", world.MENU)
    assert not scribe.take(game.look())  # nobody lives in the menu
    first = scribe.packing
    scribe.close()
    for packs in (first, scribe.packing):
        packs.join()
    files = sorted((tmp_path / "lives").iterdir())
    assert len(files) == 2 and all(file.suffix == ".gz" for file in files)
    assert sorted(lifes.Lives.read(str(file)).first for file in files) == [150, 200]


def test_a_match_that_begins_again_at_the_same_tick_gets_a_file_of_its_own(game, tmp_path):
    for _ in range(2):
        scribe = lifes.Scribe(str(tmp_path / "lives"))
        game.unit(4, world.ARCHER, world.HERS, (100, 200))
        game.tick = 100
        scribe.take(game.look())
        scribe.close()
        scribe.packing.join()
    assert len(list((tmp_path / "lives").iterdir())) == 2
