"""SamurAI's match record (ai/record/record.py): what a record file holds, what it refuses, and how the starter's journal
writes one per match. The files go to pytest's own folder. No game and no clock: the time and the ids are handed in."""

import datetime
import gzip
import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "record" / "record.py"
spec = importlib.util.spec_from_file_location("samurai_record", PATH)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)

WHEN = datetime.datetime(2026, 12, 24, 13, 59, 1, tzinfo=datetime.timezone.utc)
GAME = {  # source: the vanilla instance on the laptop, 24.12.2026 (the size of its program, one of its extensions)
    "instance": "vanilla",
    "mod": None,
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
VIEW = {"tick": 1, "map": "Close Encounters"}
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
    game = record.describe_game(str(tmp_path), "team-liga", "Team-Liga")
    assert game["instance"] == "team-liga" and game["mod"] == "Team-Liga"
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
        "mod": None,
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
