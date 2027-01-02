"""Every tick of a match is written down, also when the game does several of them before anybody looks (#442): the eye goes round through
several files, the recorder takes them in their order, and it starts and ends with SamurAI.

Logic only: the real eye.lua on a stand-in of the game's memory (tests/test_eye_tells_everything.py). The recorder is the real one."""

# ruff: noqa: F811 - the fixture `game` is taken over from another file
import gzip
import json
import os
import subprocess
import sys
import threading

import pytest

from ai import run
from ai.eye import lives
from ai.eye import scene as scenes
from tests import test_eye_tells_everything as world
from tests.test_eye_scene_page import load
from tests.test_eye_tells_everything import game  # noqa: F401 - the fixture

NR = 1  # source: ai/eye/eye.lua, the records of the units go from place 1 on


def ticks(game, many, first=100):
    """The game does this many ticks; the archer is one tile further at each."""
    for n in range(many):
        game.unit(NR, world.ARCHER, world.HERS, (first + n, 200))
        game.put(world.TICK, "<i", game.tick)
        game.tick += 1
        game.eye[b"tick"]()


def told(found):
    return [(one.tick, one.unit(NR)["tile"][0]) for one in found]


def file_of(game, number):
    place = number % scenes.RING
    return game.folder / ("eye.all" + (str(place) if place else ""))


def test_every_tick_of_a_burst_is_there_in_its_order(game):
    first = game.look()
    ticks(game, 20)
    found = list(scenes.following(str(game.folder), first))
    assert told(found) == [(first.tick + 1 + n, 100 + n) for n in range(20)]
    assert list(scenes.following(str(game.folder), found[-1])) == []
    ticks(game, 3, 50)
    assert [x for _, x in told(scenes.following(str(game.folder), found[-1]))] == [50, 51, 52]
    assert scenes.read(str(game.folder)).unit(NR)["tile"][0] == 52  # the page still gets the newest


def test_who_comes_too_late_goes_on_with_the_oldest_there_is_and_the_gap_is_told(game):
    first, book = game.look(), lives.Lives()
    book.take(first)
    ticks(game, scenes.RING + 5)
    found = list(scenes.following(str(game.folder), first))
    assert [one.number for one in found] == [first.number + 6 + n for n in range(scenes.RING)]
    lines = [book.take(one) for one in found]
    assert lines[0]["o"] == 5 and not any("o" in line for line in lines[1:])


def test_one_that_is_just_being_written_comes_the_next_time(game):
    first = game.look()
    ticks(game, 2)
    path = file_of(game, first.number + 2)
    whole = path.read_bytes()
    path.write_bytes(whole[:4] + bytes(4) + whole[8:])
    found = list(scenes.following(str(game.folder), first))
    assert [one.number for one in found] == [first.number + 1]
    path.write_bytes(whole)
    found = list(scenes.following(str(game.folder), found[-1]))
    assert [one.number for one in found] == [first.number + 2]


def test_one_that_was_broken_off_does_not_end_the_recording(game):
    first = game.look()
    ticks(game, 3)
    path = file_of(game, first.number + 2)
    path.write_bytes(path.read_bytes()[:200])
    found = list(scenes.following(str(game.folder), first))
    assert [one.number for one in found] == [first.number + 1, first.number + 3]


def test_a_map_that_changed_within_the_burst_loses_no_tick(game):
    first = game.look()
    ticks(game, 2)
    game.building(7, world.HUT, world.HERS, (110, 200))
    ticks(game, 2, 102)
    found = list(scenes.following(str(game.folder), first))
    assert [x for _, x in told(found)] == [100, 101, 102, 103]


def test_the_next_start_of_the_game_goes_on_with_its_own_views(game):
    ticks(game, 5)
    last = list(scenes.following(str(game.folder)))[-1]
    game.lua.execute(b"local now = os.time; os.time = function() return now() + 100 end")
    game.eye = game.lua.execute(world.EYE.read_text(encoding="utf-8").encode("utf-8"))
    game.tick = 7
    ticks(game, 2, 60)
    found = list(scenes.following(str(game.folder), last))
    assert told(found) == [(7, 60), (8, 61)] and found[0].born > last.born
    assert told(scenes.following(str(game.folder))) == [(7, 60), (8, 61)]


windows = pytest.mark.skipif(
    sys.platform != "win32", reason="the recorder sleeps on Windows' own signs"
)


@pytest.fixture
def page():
    return load("eye_page_recording", "ai", "eye", "eye_page.py")


@windows
def test_the_recorder_writes_every_tick_and_ends_with_her_starter(
    game,
    page,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(page, "LIVES", str(tmp_path / "lives"))
    begun, follow = threading.Event(), page.Newest.follow
    monkeypatch.setattr(page.Newest, "follow", lambda *its: (begun.set(), follow(*its))[1])
    many = scenes.RING - 2
    ticks(game, 5)  # the last ticks of the match before still lie there
    begins = game.tick
    with subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE) as starter:
        source, ended = str(game.folder / "eye.json"), []
        one = threading.Thread(target=lambda: ended.append(page.record(source, {}, starter.pid)))
        one.start()
        begun.wait()
        # the page that is open beside it only shows the match
        k32 = page.windows()
        mine = k32.WaitForSingleObject(page.pen(k32, str(game.folder)), 0)
        assert mine not in (0, page.ABANDONED)
        ticks(game, many)
        starter.stdin.close()
        one.join()
    assert ended == [0]
    assert (
        k32.WaitForSingleObject(page.pen(k32, str(game.folder)), 0) == 0
    )  # given back, not left behind
    (path,) = (tmp_path / "lives").iterdir()
    reading = gzip.open if path.suffix == ".gz" else open
    with reading(path, "rt", encoding="utf-8") as file:
        lines = [line for line in map(json.loads, file) if "t" in line]
    assert [line["t"] for line in lines] == list(range(begins, begins + many))
    assert not any("o" in line for line in lines)


def test_slow_writing_does_not_hold_up_the_fetching(game, page, tmp_path):
    """What the eye has written is fetched although the line of an earlier tick is not done: more ticks than the ring has files."""
    newest, held, many = (
        page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives")),
        threading.Event(),
        3 * scenes.RING,
    )
    take, step = newest.scribe.take, scenes.RING // 2
    newest.scribe.take = lambda *its: (held.wait(), take(*its))[1]
    done = []

    def wait(_):
        if len(done) * step >= many:
            held.set()
            return True
        ticks(game, step)
        done.append(1)
        return False

    newest.follow(None, wait)
    lines = [line for line in map(json.loads, newest.scribe.lines) if "t" in line]
    newest.scribe.close()
    newest.scribe.packing.join()
    assert len(lines) >= many and not any("o" in line for line in lines)


@windows
def test_a_recorder_without_a_starter_writes_nothing(game, page, tmp_path, monkeypatch):
    monkeypatch.setattr(page, "LIVES", str(tmp_path / "lives"))
    with subprocess.Popen([sys.executable, "-c", ""]) as gone:
        gone.wait()
    ticks(game, 2)
    assert page.record(str(game.folder / "eye.json"), {}, gone.pid) in (0, 1)
    assert not (tmp_path / "lives").exists()


def test_a_match_that_is_not_his_to_write_is_only_shown(game, tmp_path):
    scribe = lives.Scribe(str(tmp_path / "lives"), may=lambda: False)
    scribe.take(game.look(), None)
    assert scribe.lines and not (tmp_path / "lives").exists()


class Process:
    """Stands in for the recorder's process."""

    def __init__(self, words=(), **_more):
        self.words, self.returncode = words, None

    def poll(self):
        return self.returncode


def test_she_starts_the_recorder_and_says_once_when_it_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(run.subprocess, "Popen", Process)
    one, other = run.start_recorder("C:/Games/One"), run.start_recorder("C:/Games/Other")
    words = one.process.words
    assert words[-3].endswith("eye_page.py") and os.path.exists(words[-3])
    assert words[-2:] == ["--record", str(os.getpid())]
    assert one.log != other.log  # two of her for two games at once
    new_eye = {"tick": 1, "ring": scenes.RING}
    assert one.trouble(new_eye) is None
    with open(one.log, "w", encoding="utf-8") as file:
        file.write("Traceback\nOSError: the disk is full\n\n")
    one.process.returncode = 1
    assert "the disk is full" in one.trouble(new_eye) and one.trouble(new_eye) is None

    def fails(*_its, **_more):
        raise OSError("no more processes")

    monkeypatch.setattr(run.subprocess, "Popen", fails)
    assert "no more processes" in run.start_recorder("C:/Games/One").trouble(new_eye)


def test_a_game_with_the_old_eye_is_told_of_once(game, tmp_path, monkeypatch):
    monkeypatch.setattr(run, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(run.subprocess, "Popen", Process)
    recorder = run.start_recorder("C:/Games/One")
    ticks(game, 1)
    view = json.loads((game.folder / "eye.json").read_text(encoding="utf-8"))
    assert view["ring"] == scenes.RING and recorder.trouble(view) is None
    del view["ring"]
    assert "alte Auge" in recorder.trouble(view) and recorder.trouble(view) is None


def test_an_eye_from_before_the_ring_is_still_read(game, tmp_path):
    """A game that was running already still has it: it writes every view into the first file."""
    old, before = tmp_path / "old", None
    old.mkdir()
    for _ in range(3):
        ticks(game, 1)
        newest = scenes.read(str(game.folder))
        (old / "eye.land").write_bytes((game.folder / "eye.land").read_bytes())
        (old / "eye.all").write_bytes(file_of(game, newest.number).read_bytes())
        found = list(scenes.following(str(old), before))
        assert [one.number for one in found] == [newest.number]
        assert scenes.read(str(old)).number == newest.number
        before = found[-1]


def test_one_that_was_in_the_making_while_the_files_were_looked_at_is_not_skipped(
    game, monkeypatch
):
    first = game.look()
    ticks(game, 2)
    late, later = file_of(game, first.number + 1), file_of(game, first.number + 2)
    done = {path: path.read_bytes() for path in (late, later)}
    for path, whole in done.items():
        path.write_bytes(whole[:4] + bytes(4) + whole[8:])
    ring, looked = scenes.Ring(str(game.folder)), []
    real = ring._file

    def slow(place):
        """The eye finishes both after the first of them was looked at."""
        file = real(place)
        looked.append(place)
        if len(looked) > 3 and place == (first.number + 2) % scenes.RING:
            for path, whole in done.items():
                path.write_bytes(whole)
        return file

    monkeypatch.setattr(ring, "_file", slow)
    raws, last = scenes.fetched(ring, (first.born, first.number))
    assert [scenes.HEAD.unpack_from(raw)[1] for raw in raws] == [first.number + 1, first.number + 2]
    assert last == (first.born, first.number + 2)


def heads(folder):
    found = []
    for path in sorted(folder.iterdir()):
        with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as file:
            found.append(json.loads(file.readline()))
    return found


def test_a_loaded_save_and_a_match_that_begin_in_a_burst_have_their_players(game, page, tmp_path):
    newest = page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives"))
    ticks(game, 5)
    newest.look()
    game.tick = 50  # a game saved earlier is loaded
    ticks(game, 3)
    newest.look()
    newest.scribe.close()
    newest.scribe.packing.join()
    told_of = heads(tmp_path / "lives")
    assert len(told_of) == 2 and all(head.get("players") for head in told_of), told_of
    assert newest.data["tick"] == game.tick - 1


def test_views_whose_map_never_comes_hold_nobody_up(game, page, tmp_path):
    """The game was closed while the map was written, and is started anew."""
    newest = page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives"))
    ticks(game, 3)
    newest.look()
    game.building(7, world.HUT, world.HERS, (110, 200))
    ticks(game, 2)
    land = game.folder / "eye.land"
    whole = land.read_bytes()
    land.write_bytes(whole[:4] + bytes(4) + whole[8:])
    newest.look()
    assert len(newest.raws) == 2
    game.lua.execute(b"local now = os.time; os.time = function() return now() + 100 end")
    game.eye = game.lua.execute(world.EYE.read_text(encoding="utf-8").encode("utf-8"))
    game.tick = 7
    ticks(game, 3, 60)
    newest.look()
    assert not newest.raws and newest.scene.tick == 9


def test_at_the_end_a_torn_map_costs_no_tick(game, page, tmp_path):
    newest = page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives"))
    ticks(game, 3)
    newest.look()
    game.building(7, world.HUT, world.HERS, (110, 200))
    ticks(game, 4)
    land = game.folder / "eye.land"
    whole = land.read_bytes()
    land.write_bytes(whole[:4] + bytes(4) + whole[8:])
    newest.follow(None, lambda _: True)
    assert not newest.raws and newest.scene.tick == game.tick - 1


def test_more_waiting_views_than_files_go_on_with_the_map_from_before(game, page, tmp_path):
    newest = page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives"))
    ticks(game, 3)
    newest.look()
    game.building(7, world.HUT, world.HERS, (110, 200))
    for _ in range(scenes.RING + 4):
        ticks(game, 1)
        land = game.folder / "eye.land"
        whole = land.read_bytes()
        land.write_bytes(whole[:4] + bytes(4) + whole[8:])
        newest.look()
    assert 0 < len(newest.raws) <= scenes.RING and newest.scene.tick > 103


def test_an_error_at_every_view_still_comes_to_an_end(game, page, tmp_path, monkeypatch):
    newest = page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives"))

    def broken(_folder):
        raise ValueError("the orders cannot be read")

    monkeypatch.setattr(page.scenes, "read_tasks", broken)
    ticks(game, 6)
    newest.follow(None, lambda _: True)
    assert not newest.raws and "cannot be read" in newest.trouble


def test_bad_views_at_the_end_do_not_take_the_others_with_them(game, page, tmp_path):
    newest = page.Newest(str(game.folder / "eye.json"), str(tmp_path / "lives"))
    ticks(game, 1)
    newest.look()
    ticks(game, 6)
    take = newest.scribe.take
    newest.scribe.take = lambda scene, data: (
        1 / 0 if scene.tick in (101, 103, 105) else take(scene, data)
    )
    newest.follow(None, lambda _: True)
    lines = [line for line in map(json.loads, newest.scribe.lines) if "t" in line]
    assert [line["t"] for line in lines] == [100, 102, 104, 106]


def test_who_has_clicked_on_a_building_is_still_in_the_match(game, tmp_path):
    """The game shows another screen then, and goes on behind it: in match 20270102T191539Z 261 ticks were missing because of that."""
    scribe = lives.Scribe(str(tmp_path / "lives"))
    game.unit(1, 73, 1, (200, 200))
    for tick, screen in enumerate((14, 16, 16, 14), 500):
        game.put(world.VIEW, "<i", screen)
        game.tick = tick
        scene = game.look()
        assert scene.units.there == (1,)
        assert scribe.take(scene)
    assert scribe.lives.last == 503 and scribe.lives.missed == 0
    game.put(world.VIEW, "<i", 41)  # the main menu is none of it
    game.tick = 504
    assert not scribe.take(game.look())
