"""The way of the track from the eye's file into the record and out again: track.Tail takes what is new of the file, her starter lays it
beside the record (Player.write_track), and record.tracks gives the pieces of the match that stands to track.Track. What the eye writes and what
comes out of it is in test_eye_track.py. Logic only: files in a folder of the test's own, no game."""

import pytest
from test_record import PLACES, SEED, VIEW, come_back, journal, record, snapshot
from test_run import TABLE, Bridge, files, looker, run, view

track = run.track
MATCH, OTHER = SEED, SEED + 1


def born(nr, tile, health=100):
    return "n %d %d 2 73 %d %d %d\n" % (nr, 1000 + nr, *tile, health)


@pytest.fixture
def file(tmp_path):
    return tmp_path / "track.txt"


def add(file, text):
    with open(file, "ab") as end:
        end.write(text.encode("ascii"))


def test_only_what_has_come_to_the_file_since_the_last_time_is_given_and_only_whole_lines(file):
    tail = track.Tail(file)
    assert tail.since(MATCH) == "", "there is no file before the game's first match"
    add(file, "begin %d 7 gold\nt 7\nx 1\nt 8\nx" % MATCH)
    assert tail.since(MATCH) == "begin %d 7 gold\nt 7\nx 1\nt 8\n" % MATCH
    assert tail.since(MATCH) == ""
    add(file, " 2\n")
    assert tail.since(MATCH) == "x 2\n"


def test_what_belongs_to_another_match_is_passed_over(file):
    tail = track.Tail(file)
    add(file, "begin %d 7 gold\nt 7\nx 1\nbegin %d 1 gold\nt 1\nx 2\n" % (OTHER, MATCH))
    assert tail.since(MATCH) == "begin %d 1 gold\nt 1\nx 2\n" % MATCH
    add(file, "x 3\nbegin %d 9 gold\nt 9\n" % OTHER)
    assert tail.since(MATCH) == "x 3\n"
    add(file, "x 4\n")
    assert tail.since(MATCH) == ""


def test_a_file_that_is_shorter_than_before_is_a_new_one(file):
    tail = track.Tail(file)
    add(file, "begin %d 7 gold\nt 7\nx 1\nx 2\nx 3\n" % MATCH)
    tail.since(MATCH)
    file.write_bytes(b"")
    add(file, "begin %d 8 gold\nt 8\n" % MATCH)
    assert tail.since(MATCH) == "begin %d 8 gold\nt 8\n" % MATCH


def test_the_track_goes_beside_the_record_with_every_list_and_its_rest_when_she_leaves(file):
    p, _, notes = looker(500, tail=track.Tail(file))
    add(file, "begin %d 1 gold\nt 1\n" % MATCH + born(1, (5, 5)))
    p.step(dict(view(3, seed=MATCH), track_failed=0))
    add(file, "t 4\nx 1\n")
    p.step(dict(view(4, seed=MATCH), track_failed=0))
    assert len(notes.of("track")) == 1, "no list is due at tick 4"
    p.step(dict(view(5, seed=MATCH, screen=30), track_failed=0))
    first, rest = notes.of("track")
    assert (first["tick"], rest["tick"]) == (3, 4) and rest["text"] == "t 4\nx 1\n"
    told = track.Track([first["text"], rest["text"]])
    assert told.lives[1, 1001].gone == 4


def test_the_rest_of_the_track_is_written_when_the_game_closes(file):
    p, _, notes = looker(500, tail=track.Tail(file))
    p.step(dict(view(3, seed=MATCH), track_failed=0))
    add(file, "begin %d 1 gold\nt 1\nx 1\n" % MATCH)
    p.closing()
    assert [line["text"] for line in notes.of("track")] == ["begin %d 1 gold\nt 1\nx 1\n" % MATCH]


def test_a_file_beside_an_eye_without_a_track_is_left_alone(file):
    # the eye in the game's folder is an older one, the file one a newer eye left there: the same match may stand in it
    p, _, notes = looker(500, tail=track.Tail(file))
    add(file, "begin %d 1 gold\nt 1\nx 1\n" % MATCH)
    p.step(view(3, seed=MATCH))
    p.closing()
    assert notes.of("track") == []


def test_a_track_that_breaks_off_is_said_once():
    said = []
    p = run.Player(Bridge(), TABLE, files(), said.append)
    for failed in (0, 1, 2):
        p.step(dict(view(1 + failed), track_failed=failed))
    assert len([line for line in said if "Spur" in line]) == 1


def test_a_loaded_match_has_the_track_of_the_way_it_stands_on(tmp_path):
    # to tick 300, then the save of tick 100 loaded: what one did after it has not happened
    begin = "begin %d %%d gold\nt %%d\n" % MATCH
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note(
        "track",
        tick=200,
        text=begin % (50, 50) + born(1, (5, 5)) + "t 90\nj 1 6 6\nt 200\nj 1 7 7\n",
    )
    j.note("track", tick=300, text="t 300\nx 1\n")
    j.close()
    again = come_back(tmp_path, 100)
    again.note("track", tick=140, text=begin % (100, 100) + born(1, (6, 6)) + "t 140\nj 1 9 9\n")
    again.note("snapshot", **snapshot(150))
    again.close()
    path = again.record.path
    told = track.Track(record.tracks(path, record.read(path)))
    assert told.lives[1, 1001].walk == [(50, (5, 5)), (90, (6, 6)), (140, (9, 9))]
    assert told.lives[1, 1001].gone is None
    assert [taken["tick"] for taken in record.snapshots(path, record.read(path))] == [150], (
        "the track is no list"
    )
