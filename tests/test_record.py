"""SamurAI's match record (ai/record/record.py): what a record file holds, what it refuses, and how the starter's journal
writes one per match. The files go to pytest's own folder. No game and no clock: the time and the ids are handed in."""

import datetime
import gzip
import importlib.util
import json
import os
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "record" / "record.py"
spec = importlib.util.spec_from_file_location("samurai_record", PATH)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)

WHEN = datetime.datetime(2026, 12, 24, 13, 59, 1, tzinfo=datetime.timezone.utc)
GAME = {  # source: the vanilla instance on the laptop, 24.12.2026 (the size of its program, one of its extensions)
    "instance": "vanilla",
    "folder": "c:/game",
    "exe_bytes": 8383664,
    "extensions": [{"name": "aiSwapper", "version": "1.3.0"}],
}
CONFIG = """meta:
  version: 1.0.0
config-sparse:
  plugins:
    Selfaware-AI:
  load-order:
  - extension: aiSwapper
    version: 1.2.0
config-full:
  modules:
    aiSwapper:
  load-order:
  - extension: winProcHandler
    version: 1.0.0
  - extension: aiSwapper
    version: 1.3.0
  - extension: Selfaware-AI
    version: 0.2.0
"""
SEED = 1798114976  # source: the mark of the probe match started 24.12.2026 13:22:56 (SAI_2026-12-24_probe_partie-kennzeichen.txt)
OTHER_SEED = 1798050411  # source: the mark of the Rat match of 23.12.2026 19:26:51 (the same probe)
VIEW = {"tick": 1, "map": "Close Encounters", "seed": SEED}
PLACES = [{"place": 2, "ai_type": 17, "population": 0, "housing": 0}]


def taking(tick=1):
    return {"kind": "event", "tick": tick, "name": "place_taking", "place": 2}


def journal(folder, said=None, ids=("0123abcd4567", "89ef0123aaaa")):
    ids = iter(ids)
    said = [] if said is None else said
    return record.Journal(
        str(folder), GAME, lambda: WHEN, lambda: next(ids), said.append, "abc1234"
    )


def test_a_record_gives_back_its_lines_in_the_order_they_were_written(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line("event", tick=1, name="place_taking", place=2)
    r.line("event", tick=9, name="place_taken", place=2)
    assert record.read(r.path) == [
        taking(),
        {"kind": "event", "tick": 9, "name": "place_taken", "place": 2},
    ]


def test_a_record_cut_off_in_its_last_line_still_gives_the_lines_before(tmp_path):
    # every line is closed as a gzip member of its own, so a starter that dies in a line loses that line only
    path = tmp_path / "m.jsonl.gz"
    r = record.Record(str(path))
    r.line("event", tick=1, name="place_taking", place=2)
    first = path.read_bytes()
    r.line("event", tick=9, name="place_taken", place=2)
    second = path.read_bytes()[len(first) :]
    path.write_bytes(first + second[: len(second) // 2])
    assert record.read(str(path)) == [taking()]


def test_a_field_that_is_not_listed_is_refused_and_nothing_is_written(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="besitzer"):
        r.line(
            "event", tick=1, name="place_taken", besitzer=2
        )  # a column name of the bridge's lists
    assert not (tmp_path / "m.jsonl.gz").exists()


def test_a_field_deep_inside_a_line_is_looked_at_too(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="holz"):
        r.line(
            "decision", tick=1, wanted="BT_HOVEL", because={"have": [{"holz": 3}]}, answer="queued"
        )


def test_the_games_own_code_names_may_stand_as_field_names(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line(
        "decision", tick=1, wanted="BT_HOVEL", because={"have": {"BT_GRANARY": 1}}, answer="queued"
    )
    assert record.read(r.path)[0]["because"] == {"have": {"BT_GRANARY": 1}}


@pytest.mark.parametrize(
    "kind, fields",
    [
        ("event", {"name": "Platz uebernommen"}),
        ("event", {}),
        ("decision", {"answer": "abgesetzt=true"}),
        ("outcome", {"result": "steht"}),
        ("remark", {"tick": 1}),
    ],
)
def test_a_word_or_a_kind_that_is_not_listed_is_refused(tmp_path, kind, fields):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError):
        r.line(kind, **fields)
    assert not (tmp_path / "m.jsonl.gz").exists()


@pytest.mark.parametrize(
    "fields",
    [
        {"place": "Platz 2"},  # a number field
        {"because": {"wood": "viel"}},  # deep inside
        {"around": [100, "hundert"]},  # inside a list
        {"extensions": [{"name": "aiSwapper", "folder": 7, "tick": "eins"}]},
    ],
)
def test_text_in_a_field_that_holds_none_is_refused(tmp_path, fields):
    # 24.12.2026: the list of instances has a German note on each game's mod; it went into a header as it was
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError):
        r.line("event", tick=1, name="place_taken", **fields)
    assert not (tmp_path / "m.jsonl.gz").exists()


def test_how_she_came_to_a_place_is_one_of_the_listed_ways(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    for how in record.HOWS:
        r.line("event", tick=1, name="place_taken", place=2, how=how)
    with pytest.raises(ValueError):
        r.line("event", tick=1, name="place_taken", place=2, how="geraten")
    assert len(record.read(r.path)) == len(record.HOWS)


def test_the_header_of_a_record_is_read_without_the_rest_of_the_file(tmp_path, monkeypatch):
    # she looks through every record when she comes into a match: one line of each, however long they are
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("event", tick=1, name="place_taking", place=2)
    j.note("event", tick=2, name="place_taken", place=2)
    (file,) = tmp_path.iterdir()
    taken_apart, take_apart = [], json.loads
    monkeypatch.setattr(
        record.json, "loads", lambda text: taken_apart.append(text) or take_apart(text)
    )
    assert record.header(str(file))["seed"] == SEED
    assert len(taken_apart) == 1
    assert [line["kind"] for line in record.read(str(file), most=2)] == ["header", "event"]


def test_a_file_that_does_not_begin_with_a_header_has_none(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line("event", tick=1, name="place_taking", place=2)
    (tmp_path / "broken.jsonl.gz").write_bytes(b"no gzip at all")
    assert record.header(r.path) is None
    assert record.header(str(tmp_path / "broken.jsonl.gz")) is None
    assert record.header(str(tmp_path / "missing.jsonl.gz")) is None


def test_a_record_is_plain_ascii_also_when_the_game_names_a_map_otherwise(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line("header", map="Dicht gedrängt", tick=1)
    with gzip.open(r.path, "rb") as f:
        assert max(f.read()) < 128  # source: ASCII ends at 127
    assert record.read(r.path)[0]["map"] == "Dicht gedrängt"


def test_a_new_record_is_named_after_its_time_its_instance_and_its_id(tmp_path):
    path = record.new_path(str(tmp_path), "team-liga", WHEN, "0123abcd4567")
    assert Path(path).name == "match_20261224T135901Z_team-liga_0123abcd.jsonl.gz"
    assert Path(path).parent == tmp_path
    odd = record.new_path(str(tmp_path), "My Game/2", WHEN, "0123abcd4567")
    assert Path(odd).name == "match_20261224T135901Z_my-game-2_0123abcd.jsonl.gz"


def test_the_extensions_of_a_game_are_its_full_loading_order():
    assert record.extensions(CONFIG) == [
        {"name": "winProcHandler", "version": "1.0.0"},
        {"name": "aiSwapper", "version": "1.3.0"},
        {"name": "Selfaware-AI", "version": "0.2.0"},
    ]


def test_a_config_without_the_full_part_gives_the_list_it_has_and_one_without_a_list_none():
    sparse_only = CONFIG.split("config-full:")[0]
    assert record.extensions(sparse_only) == [{"name": "aiSwapper", "version": "1.2.0"}]
    assert record.extensions("meta:\n  version: 1.0.0\n") == []


def test_a_game_is_described_by_its_instance_its_program_and_its_extensions(tmp_path):
    (tmp_path / record.EXE).write_bytes(b"x" * 321)
    (tmp_path / "ucp-config.yml").write_text(CONFIG, encoding="utf-8")
    game = record.describe_game(str(tmp_path), "team-liga")
    assert game["instance"] == "team-liga"
    assert game["folder"] == str(tmp_path) and game["exe_bytes"] == 321
    assert [e["name"] for e in game["extensions"]] == [
        "winProcHandler",
        "aiSwapper",
        "Selfaware-AI",
    ]


def test_a_folder_without_program_and_config_is_described_as_far_as_it_goes(tmp_path):
    game = record.describe_game(str(tmp_path), "vanilla")
    assert game == {
        "instance": "vanilla",
        "folder": str(tmp_path),
        "exe_bytes": None,
        "extensions": [],
    }


def test_entering_a_match_writes_a_header_with_the_game_the_map_and_the_places(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    files = list(tmp_path.iterdir())
    assert [f.name for f in files] == ["match_20261224T135901Z_vanilla_0123abcd.jsonl.gz"]
    assert record.read(str(files[0])) == [
        {
            "kind": "header",
            "format": record.FORMAT,
            "language": "en",
            "match": "0123abcd4567",
            "time_utc": "2026-12-24T13:59:01Z",
            "written_by": "ai/run.py",
            "commit": "abc1234",
            "game": GAME,
            "map": "Close Encounters",
            "seed": SEED,
            "tick": 1,
            "places": PLACES,
        }
    ]


def test_her_lines_go_into_the_record_of_the_match_she_is_in(tmp_path):
    j = journal(tmp_path)
    j.note("event", tick=1, name="place_taking", place=2)  # before any match: nowhere to write
    assert list(tmp_path.iterdir()) == []
    j.enter(VIEW, PLACES)
    j.note("event", tick=1, name="place_taking", place=2)
    j.enter(dict(VIEW, tick=5), PLACES)  # the next match gets a record of its own
    j.note("event", tick=5, name="place_taking", place=2)
    first, second = sorted(tmp_path.iterdir())
    assert [line["kind"] for line in record.read(str(first))] == ["header", "event"]
    assert [line.get("tick") for line in record.read(str(second))] == [5, 5]
    assert record.read(str(first))[0]["match"] != record.read(str(second))[0]["match"]


def test_a_record_that_cannot_be_written_is_said_once_and_she_goes_on(tmp_path):
    (tmp_path / "taken").write_text("a file where the folder should be", encoding="utf-8")
    said = []
    j = journal(tmp_path / "taken" / "matches", said)
    j.enter(VIEW, PLACES)
    j.note("event", tick=1, name="place_taking", place=2)
    j.note("event", tick=9, name="place_taken", place=2)
    assert len(said) == 1 and said[0].startswith("Ich kann die Aufzeichnung nicht schreiben (")
    assert said[0].endswith("Ich spiele weiter; diese Partie fehlt in der Statistik.")


def test_a_name_that_is_not_listed_is_her_own_mistake_and_is_not_swallowed(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    with pytest.raises(ValueError):
        j.note("event", tick=1, name="place_taken", platz=2)


# --- one match, one record: through saves and loads ---


def test_the_record_of_a_match_is_found_by_the_mark_of_the_match(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("event", tick=2, name="place_taken", place=2)
    path, lines = journal(tmp_path).find(SEED)
    assert [line["kind"] for line in lines] == ["header", "event"]
    assert path == str(next(tmp_path.iterdir()))


def test_a_match_with_another_mark_has_no_record(tmp_path):
    # the counter-check of the plan: the record of another match on the same map must not be taken
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    assert journal(tmp_path).find(OTHER_SEED) is None


def test_without_a_mark_no_record_is_found(tmp_path):
    j = journal(tmp_path)
    j.enter(dict(VIEW, seed=None), PLACES)  # written with an eye that named no mark
    assert journal(tmp_path).find(None) is None


def test_the_record_of_the_same_mark_in_another_game_is_not_this_games(tmp_path):
    # numbers of two balances are never mixed: a record belongs to the instance that wrote it
    ids = iter(["0123abcd4567"])
    other = dict(GAME, instance="team-liga")
    elsewhere = record.Journal(str(tmp_path), other, lambda: WHEN, lambda: next(ids), print)
    elsewhere.enter(VIEW, PLACES)
    assert journal(tmp_path).find(SEED) is None


def test_of_two_records_with_the_same_mark_the_newer_one_is_taken(tmp_path):
    # a match started without the lobby's start button keeps the mark of the game run (read in the game's code)
    later = WHEN + datetime.timedelta(hours=1)
    times, ids = iter([WHEN, later]), iter(["0123abcd4567", "89ef0123aaaa"])
    j = record.Journal(str(tmp_path), GAME, lambda: next(times), lambda: next(ids), print)
    j.enter(VIEW, PLACES)
    j.enter(VIEW, PLACES)
    path, lines = journal(tmp_path).find(SEED)
    assert lines[0]["match"] == "89ef0123aaaa"


def test_other_files_in_the_folder_and_a_missing_folder_are_no_records(tmp_path):
    assert journal(tmp_path / "nothing_here").find(SEED) is None
    (tmp_path / "match_broken.jsonl.gz").write_bytes(b"no gzip at all")
    (tmp_path / "notes.txt").write_text("seed %d" % SEED, encoding="ascii")
    assert journal(tmp_path).find(SEED) is None


def test_going_on_in_a_record_adds_to_the_same_file_and_counts_its_parts(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("event", tick=9000, name="keep_lost", place=2)
    for tick in (8960, 300):
        again = journal(tmp_path)
        path, lines = again.find(SEED)
        again.resume(path, lines, tick)
        again.note("event", tick=tick + 1, name="place_taken", place=2)
    (file,) = tmp_path.iterdir()
    resumed = [line for line in record.read(str(file)) if line.get("name") == "resumed"]
    assert resumed == [
        {"kind": "event", "tick": 8960, "name": "resumed", "segment": 2},
        {"kind": "event", "tick": 300, "name": "resumed", "segment": 3},
    ]
    assert len(record.read(str(file))) == 6


def line(tick, name="keep_found", **more):
    return dict({"kind": "event", "tick": tick, "name": name}, **more)


def test_what_was_written_after_the_tick_she_came_back_at_did_not_happen_in_the_match_that_stands():
    lines = [
        {"kind": "header", "tick": 1},
        line(100),
        line(900),  # the match went on to tick 900 ...
        line(300, "resumed"),  # ... and was loaded at tick 300
        line(400),
        line(700),
    ]
    standing = record.standing_lines(lines, 800)
    assert [(entry.get("name"), entry["tick"]) for entry in standing] == [
        (None, 1),
        ("keep_found", 100),
        ("resumed", 300),
        ("keep_found", 400),
        ("keep_found", 700),
    ]
    assert [entry["tick"] for entry in record.standing_lines(lines, 350)] == [1, 100, 300]


def test_coming_back_at_the_tick_she_left_at_undoes_nothing():
    # the starter was started again while the match went on: no load
    lines = [line(100), line(900), line(900, "resumed"), line(950)]
    assert [entry["tick"] for entry in record.standing_lines(lines, 1000)] == [100, 900, 900, 950]


def test_two_loads_one_after_the_other_each_undo_what_came_after_their_tick():
    lines = [line(100), line(900), line(500, "resumed"), line(600), line(200, "resumed"), line(250)]
    assert [entry["tick"] for entry in record.standing_lines(lines, 9999)] == [100, 200, 250]


def test_her_place_is_the_last_one_the_eye_showed_as_taken():
    lines = [
        line(1, "place_taking", place=2),
        line(2, "place_taken", place=2),
        line(50, "place_taken", place=5),
        line(60, "keep_found", place=7),
    ]
    assert record.her_place(lines) == 5
    assert record.her_place(lines[:1]) is None and record.her_place([]) is None


def test_a_record_that_tells_of_a_later_tick_shows_that_the_match_was_loaded():
    lines = [{"kind": "header", "tick": 1}, line(100), {"kind": "event", "name": "place_unknown"}]
    assert record.later_than(lines, 99)
    assert not record.later_than(lines, 100) and not record.later_than(lines, 5000)


# --- every unit and building of the map, at one tick ---

UNITS = {
    "columns": ["number", "owner", "type", "health"],
    "rows": [[1, 2, 22, 20000], [2, 1, 24, 15000]],
}
BUILDINGS = {"columns": ["number", "owner", "type", "x", "y"], "rows": [[1, 1, 41, 336, 186]]}


def test_a_snapshot_goes_into_the_record_with_both_tables_and_reads_back(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line("snapshot", tick=1000, all_knowing=True, units=UNITS, buildings=BUILDINGS)
    (line,) = record.read(r.path)
    assert (line["units"], line["buildings"], line["all_knowing"]) == (UNITS, BUILDINGS, True)


@pytest.mark.parametrize("marked", [{}, {"all_knowing": False}, {"all_knowing": 1}])
def test_a_snapshot_that_is_not_marked_all_knowing_is_refused(tmp_path, marked):
    # Daniel 04.11.2026: she may use only what a human can see - so what no player sees has to be told apart in the file
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="all_knowing"):
        r.line("snapshot", tick=1, units=UNITS, buildings=BUILDINGS, **marked)


@pytest.mark.parametrize(
    "part, column",
    [("units", "besitzer"), ("units", "entry_x"), ("buildings", "leben"), ("buildings", "walk_x")],
)
def test_a_snapshot_with_a_column_the_tables_do_not_name_is_refused(tmp_path, part, column):
    # a German column of the bridge, or a column of the other table
    tables = {"units": UNITS, "buildings": BUILDINGS}
    tables[part] = dict(tables[part], columns=tables[part]["columns"] + [column])
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match=column):
        r.line("snapshot", tick=1, all_knowing=True, **tables)


@pytest.mark.parametrize(
    "tables",
    [
        {"units": UNITS},
        {"buildings": BUILDINGS},
        {"units": UNITS, "buildings": {"columns": ["number"]}},
        {"units": [[1, 2]], "buildings": BUILDINGS},
    ],
)
def test_a_snapshot_without_both_tables_whole_is_refused(tmp_path, tables):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="no table of"):
        r.line("snapshot", tick=1, all_knowing=True, **tables)


def test_text_in_a_row_of_a_snapshot_is_refused(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    spoiled = dict(UNITS, rows=[[1, 2, "Bogenschuetze", 20000]])
    with pytest.raises(ValueError, match="holds no text"):
        r.line("snapshot", tick=1, all_knowing=True, units=spoiled, buildings=BUILDINGS)


# --- the snapshots of a match: a file of their own next to its record ---


def snapshot(tick):
    """A list as she takes one a tick after the other: the same units, one of them a tile further."""
    units = {
        "columns": ["number", "owner", "type", "x", "y"],
        "rows": [[n, 2, 22, 100 + n, 200] for n in range(60)],
    }
    units["rows"][0][3] = 100 + tick
    return dict(tick=tick, all_knowing=True, units=units, buildings=BUILDINGS)


def test_the_snapshots_of_a_match_go_into_the_file_next_to_its_record(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.note("event", tick=2, name="place_taken", place=2)
    j.note("snapshot", **snapshot(2))
    j.close()
    of_the_match, its_snapshots = sorted(tmp_path.iterdir())
    assert its_snapshots.name == "match_20261224T135901Z_vanilla_0123abcd.snapshots.jsonl.gz"
    assert str(its_snapshots) == record.snapshot_path(str(of_the_match))
    assert [line["kind"] for line in record.read(str(of_the_match))] == ["header", "event"]
    assert [line["tick"] for line in record.read(str(its_snapshots))] == [1, 2]


def test_a_match_without_a_snapshot_has_no_such_file(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.close()
    assert len(list(tmp_path.iterdir())) == 1


def test_a_snapshot_can_be_read_as_soon_as_it_is_written_also_from_a_writer_that_never_ended(
    tmp_path,
):
    # her starter is killed: the stream has no end mark, and still every line that was written reads back
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    for tick in (1, 2, 3):
        j.note("snapshot", **snapshot(tick))
        path = record.snapshot_path(j.record.path)
        assert [line["tick"] for line in record.read(path)] == list(range(1, tick + 1))
    with pytest.raises(EOFError):  # the stream has no end mark yet - as after a kill
        gzip.open(path).read()
    stream = j.stream.file  # held here, so that nothing but the end itself can close it
    j.close()
    assert stream.closed
    assert len(gzip.open(path).read().splitlines()) == 3


def test_snapshots_of_one_tick_after_the_other_pack_against_each_other(tmp_path):
    # one a tick: nearly the same list each time. As lines of the record itself they would take the full size each.
    def size_with(lists):
        folder = tmp_path / str(lists)
        j = journal(folder)
        j.enter(VIEW, PLACES)
        for tick in range(lists):
            j.note("snapshot", **snapshot(tick))
        j.close()
        return (
            (folder / "match_20261224T135901Z_vanilla_0123abcd.snapshots.jsonl.gz").stat().st_size
        )

    one, fifty = size_with(1), size_with(50)
    assert fifty < 10 * one


def test_coming_back_into_a_match_its_snapshots_go_on_in_the_same_file(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.close()
    again = journal(tmp_path)
    path, lines = again.find(SEED)
    again.resume(path, lines, 1)
    again.note("snapshot", **snapshot(2))
    again.close()
    assert len(list(tmp_path.iterdir())) == 2
    assert [line["tick"] for line in record.read(record.snapshot_path(path))] == [1, 2]


def test_the_file_of_snapshots_is_not_taken_for_a_record(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.close()
    path, lines = journal(tmp_path).find(SEED)
    assert path.endswith("0123abcd.jsonl.gz") and lines[0]["kind"] == "header"


def test_snapshots_that_cannot_be_written_are_said_once_and_she_goes_on(tmp_path):
    said = []
    j = journal(tmp_path, said)
    j.enter(VIEW, PLACES)
    blocked = record.snapshot_path(j.record.path)
    os.mkdir(blocked)  # a folder where the file should be
    j.note("snapshot", **snapshot(1))
    j.note("snapshot", **snapshot(2))
    j.note("event", tick=3, name="place_taken", place=2)
    assert len(said) == 1 and said[0].startswith("Ich kann die Aufzeichnung nicht schreiben (")


def test_a_snapshot_that_is_not_a_whole_one_is_her_own_mistake_and_is_not_swallowed(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    with pytest.raises(ValueError):
        j.note("snapshot", tick=1, units=UNITS, buildings=BUILDINGS)
    assert len(list(tmp_path.iterdir())) == 1  # and nothing of it was written


def test_closing_twice_and_closing_without_a_match_do_no_harm(tmp_path):
    j = journal(tmp_path)
    j.close()
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.close()
    j.close()
    j.note(
        "snapshot", **snapshot(2)
    )  # after an end she can still write: a further stream in the same file
    j.close()
    assert [line["tick"] for line in record.read(record.snapshot_path(j.record.path))] == [1, 2]


def test_every_match_has_its_own_file_of_snapshots(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.enter(dict(VIEW, seed=OTHER_SEED), PLACES)  # the next match
    j.note("snapshot", **snapshot(7))
    j.close()
    streams = sorted(path for path in tmp_path.iterdir() if path.name.endswith(record.SNAPSHOTS))
    assert [[line["tick"] for line in record.read(str(path))] for path in streams] == [[1], [7]]


def test_a_stream_that_cannot_be_ended_does_not_end_her(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)

    def no_room():
        raise OSError("No space left on device")

    j.stream.close = no_room
    j.close()
    j.note("event", tick=2, name="place_taken", place=2)  # her lines still go into the record
    assert len(record.read(j.record.path)) == 2
