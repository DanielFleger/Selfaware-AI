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


def test_whatever_a_line_may_carry_is_a_word_of_the_record():
    """In the probes 23 and 24 (27.12.2026) an order to run was a field of an order and no word: the record refused it 58 times, and each
    time the rest of that look was lost - her quick hand, the men she wanted to raise, what she wanted to build."""
    for kind, fields in record.FIELDS.items():
        assert set(fields) <= record.WORDS, kind
    assert record.TEXTS <= record.WORDS


def test_a_field_deep_inside_a_line_is_looked_at_too(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="holz"):
        r.line(
            "decision", tick=1, wanted="BT_HOVEL", because={"have": [{"holz": 3}]}, answer="queued"
        )


def test_the_games_own_code_names_may_stand_as_field_names(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line(
        "decision",
        tick=1,
        wanted="BT_HOVEL",
        purpose="room",
        because={"have": {"BT_GRANARY": 1}},
        answer="queued",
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


DECIDED = {"tick": 1, "wanted": "BT_HOVEL", "answer": "queued"}


@pytest.mark.parametrize(
    "kind, fields",
    [
        ("event", {"tick": 1, "name": "place_taken", "place": "Platz 2"}),  # a number field
        ("decision", dict(DECIDED, because={"wood": "viel"})),  # deep inside
        ("decision", dict(DECIDED, around=[100, "hundert"])),  # inside a list
        ("header", {"tick": 1, "game": {"extensions": [{"name": "aiSwapper", "tick": "eins"}]}}),
    ],
)
def test_text_in_a_field_that_holds_none_is_refused(tmp_path, kind, fields):
    # 24.12.2026: the list of instances has a German note on each game's mod; it went into a header as it was
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="holds no text"):
        r.line(kind, **fields)
    assert not (tmp_path / "m.jsonl.gz").exists()


BECAUSE = {
    "reason": "threat_at_home",
    "tick": 9,
    "place": 2,
    "melee": 12,
    "ranged": 2,
    "threats": 3,
}
ATTACK = {
    "tick": 9,
    "verb": "attack",
    "mode": "defend",
    "units": [30, 31],
    "target": 116,
    "because": BECAUSE,
    "answer": "queued",
}


def test_an_order_to_her_fighters_is_written_with_its_mode_its_reason_and_its_numbers(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line("order", **ATTACK)
    r.line(
        "order",
        tick=9,
        verb="guard",
        mode="guard",
        units=[30],
        around=[134, 281],
        to=[134, 281],
        because=dict(BECAUSE, reason="guard_home"),
        answer="queued",
    )
    r.line(
        "order",
        tick=9,
        verb="move",
        mode="help",
        units=[30],
        around=[76, 220],
        to=None,
        because=dict(BECAUSE, reason="ally_threatened"),
        answer="no_way",
    )
    assert [line["verb"] for line in record.read(r.path)] == ["attack", "guard", "move"]


def test_recruits_the_tax_and_the_rations_are_orders_too_and_what_came_of_recruits_is_an_outcome(
    tmp_path,
):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    counted = {"gold": 1750, "idle_peasants": 6, "have": 0}
    r.line(
        "order",
        tick=340,
        verb="recruit",
        unit_type=70,
        number=2,
        purpose="lord_guard",
        because=counted,
        answer="queued",
    )
    r.line("outcome", tick=341, order_tick=340, unit_type=70, number=2, result="recruited")
    r.line("outcome", tick=341, order_tick=340, unit_type=70, number=0, result="not_recruited")
    r.line(
        "order",
        tick=596,
        verb="tax",
        purpose="reserve",
        level=8,
        because={"popularity": 96, "change": 0, "shown": 3},
        answer="queued",
    )
    r.line(
        "order",
        tick=596,
        verb="rations",
        purpose="popularity",
        level=2,
        because={"shown": 0},
        answer="refused",
    )
    assert [line["kind"] for line in record.read(r.path)] == [
        "order",
        "outcome",
        "outcome",
        "order",
        "order",
    ]


def test_what_she_decides_and_orders_is_not_written_down_without_a_purpose(tmp_path):
    # Daniel 24.12.2026: "die einheiten haben ja eine intention sonst dürfen sie nicht gebaut werden ... Genauso auch
    # alle bfehle und alle ausgaben". The second checker's P10: a recruit and a build went into the record without one
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    lines = [
        ("decision", dict(tick=1, wanted="BT_HOVEL", because={}, answer="queued")),
        (
            "order",
            dict(
                tick=1, verb="recruit", unit_type=70, number=2, because={"gold": 9}, answer="queued"
            ),
        ),
        ("order", dict(tick=1, verb="tax", level=4, because={"shown": 3}, answer="queued")),
    ]
    for kind, fields in lines:
        with pytest.raises(ValueError):
            r.line(kind, **fields)
    assert not (tmp_path / "m.jsonl.gz").exists()
    r.line("order", **ATTACK)  # an order to her fighters names its reason instead
    for kind, fields in lines:
        r.line(kind, purpose="reserve", **fields)
    assert len(record.read(r.path)) == 4


def test_what_the_next_peasant_is_for_goes_into_the_record(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    r.line("event", tick=4, name="peasant_for", weighs={"work": 0.02, "houses": 0.07}, aim="houses")
    r.line("event", tick=6, name="peasant_for", weighs={"work": 0.02, "lord": 0.01})
    lines = record.read(r.path)
    assert [line.get("aim") for line in lines] == ["houses", None]
    assert lines[0]["weighs"] == {"work": 0.02, "houses": 0.07}


@pytest.mark.parametrize(
    "fields",
    [
        dict(ATTACK, verb="retreat"),  # a verb that is not listed
        dict(ATTACK, answer="eingereiht"),
        dict(ATTACK, mode="panic"),
        dict(ATTACK, purpose="fun"),  # a purpose that is not listed
        dict(
            ATTACK, because=dict(BECAUSE, reason="because")
        ),  # a reason that is not listed, deep inside
        dict(
            ATTACK, health=100
        ),  # a field an order does not carry: what no player sees must not slip in
        {key: value for key, value in ATTACK.items() if key != "verb"},
    ],
)
def test_an_order_with_a_word_that_is_not_listed_is_refused(tmp_path, fields):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError):
        r.line("order", **fields)
    assert not (tmp_path / "m.jsonl.gz").exists()


def test_the_records_words_for_her_council_are_the_councils_own():
    # the record keeps its own lists, so that it needs no other part of her to be read; they must not drift apart
    spec = importlib.util.spec_from_file_location(
        "samurai_army", PATH.parent.parent / "brain" / "army.py"
    )
    army = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(army)
    assert record.MODES == army.MODES and record.REASONS == army.REASONS
    assert set(army.PURPOSES) <= set(record.PURPOSES)
    assert set(army.AIM) <= set(record.VERBS)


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
        "lords": [],
    }


def test_a_computer_player_has_another_mark_when_his_castles_or_his_logic_change(tmp_path):
    def marks(size=1):
        text = (tmp_path / "ucp-config.yml").read_text(encoding="utf-8")
        return {
            one["current_ai"]: one["version"] for one in record.lords(str(tmp_path), text, size)
        }

    (tmp_path / "aiv").mkdir()
    (tmp_path / "mod").mkdir()
    for name in ("Wolf1.aiv", "Pig1.aiv"):
        (tmp_path / "aiv" / name).write_bytes(b"castle")
    (tmp_path / "ucp-config.yml").write_text(CONFIG, encoding="utf-8")
    first = marks()
    wolf, pig = (record.LORDS.index(name) + 1 for name in ("wolf", "pig"))
    assert len(first) == len(record.LORDS) and first == marks()
    (tmp_path / "aiv" / "Wolf1.aiv").write_bytes(b"another castle")
    castle = marks()
    assert castle[wolf] != first[wolf] and castle[pig] == first[pig]
    swap = (
        "config-full:\n  ai:\n    wolf:\n      aic:\n        root: mod/\n    pig:\n      aic: 1\n"
    )
    (tmp_path / "ucp-config.yml").write_text("\n" + swap, encoding="utf-8")
    before = marks()
    (tmp_path / "mod" / "character.json").write_text("{}", encoding="utf-8")
    logic = marks()
    assert logic[wolf] != before[wolf] and logic[pig] == before[pig]
    assert marks(size=2)[pig] != logic[pig]  # another program, another logic of its own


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
            "seat": None,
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


def test_a_record_that_names_another_map_is_not_this_matchs_whatever_its_mark(tmp_path):
    # the checker's finding of 24.12.2026: a match started without the lobby's start button keeps the mark of the game
    # run - then the map tells two such matches apart
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    assert journal(tmp_path).find(SEED, "The Valley") is None
    assert journal(tmp_path).find(SEED, "Close Encounters") is not None


def test_a_map_that_is_not_named_on_one_side_decides_nothing(tmp_path):
    # measured 24.12.2026: after a load in a fresh game run the game names no map
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    assert journal(tmp_path).find(SEED, "") is not None and journal(tmp_path).find(SEED) is not None
    k = journal(tmp_path / "other", ids=("ffff0000aaaa",))
    k.enter(dict(VIEW, map=""), PLACES)
    assert journal(tmp_path / "other").find(SEED, "Close Encounters") is not None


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


def come_back(folder, tick, loaded=False):
    """A further starter comes into the match of the record in `folder` at this tick - `loaded` when it has seen that
    the match was loaded; gives its journal."""
    again = journal(folder)
    path, lines = again.find(SEED)
    again.resume(path, lines, tick, record.coming_back(lines, tick, loaded)[0])
    return again


def test_going_on_in_a_record_adds_to_the_same_file_and_counts_its_parts(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("event", tick=9000, name="keep_lost", place=2)
    for tick in (8960, 300):
        again = come_back(tmp_path, tick)
        again.note("event", tick=tick + 1, name="place_taken", place=2)
    (file,) = tmp_path.iterdir()
    resumed = [line for line in record.read(str(file)) if line.get("name") == "resumed"]
    assert resumed == [  # each with the part she took it to grow out of
        {"kind": "event", "tick": 8960, "name": "resumed", "segment": 2, "parent": 1},
        {"kind": "event", "tick": 300, "name": "resumed", "segment": 3, "parent": 1},
    ]
    assert len(record.read(str(file))) == 6


def line(tick, name="keep_found", **more):
    return dict({"kind": "event", "tick": tick, "name": name}, **more)


def led_here(lines, tick, loaded=False):
    """The lines that tell how the match came to stand at this tick, as she reckons them when she comes back there."""
    return record.coming_back(lines, tick, loaded)[1]


def test_what_was_written_after_the_tick_she_came_back_at_did_not_happen_in_the_match_that_stands():
    lines = [
        {"kind": "header", "tick": 1},
        line(100),
        line(900),  # the match went on to tick 900 ...
        line(300, "resumed"),  # ... and was loaded at tick 300
        line(400),
        line(700),
    ]
    assert [(entry.get("name"), entry["tick"]) for entry in led_here(lines, 800)] == [
        (None, 1),
        ("keep_found", 100),
        ("resumed", 300),
        ("keep_found", 400),
        ("keep_found", 700),
    ]
    assert [entry["tick"] for entry in led_here(lines, 350)] == [1, 100, 300]


def test_coming_back_at_the_tick_she_left_at_undoes_nothing():
    # the starter was started again while the match went on: no load
    lines = [line(100), line(900), line(900, "resumed"), line(950)]
    assert [entry["tick"] for entry in led_here(lines, 1000)] == [100, 900, 900, 950]


def test_two_loads_one_after_the_other_each_undo_what_came_after_their_tick():
    lines = [line(100), line(900), line(500, "resumed"), line(600), line(200, "resumed"), line(250)]
    assert [entry["tick"] for entry in led_here(lines, 9999)] == [100, 200, 250]


def test_her_place_is_the_last_one_the_eye_showed_as_taken():
    lines = [
        line(1, "place_taking", place=2),
        line(2, "place_taken", place=2),
        line(50, "place_taken", place=5),
        line(60, "keep_found", place=7),
    ]
    assert record.her_place(lines) == 5
    assert record.her_place(lines[:1]) is None and record.her_place([]) is None


def test_the_record_tells_a_load_from_a_mere_return_by_how_far_the_part_she_was_last_in_reached():
    # the checker's finding of 24.12.2026: what an earlier way of the match reached must not count - else every return
    # from a menu was called a load
    lines = [
        {"kind": "header", "tick": 1},
        line(5000),
        line(1000, "resumed", segment=2, parent=1),
        line(1200, "match_left"),
    ]
    parent, memory, went_back = record.coming_back(lines, 1201)
    assert parent == 2 and not went_back
    assert [entry["tick"] for entry in memory] == [1, 1000, 1200]
    assert record.coming_back(lines, 1100)[2]  # a tick that part had passed already: it was loaded
    assert record.coming_back(lines[:2], 4000) == (1, lines[:1], True)
    assert record.coming_back([], 5) == (None, [], False)


def test_a_stop_counts_for_the_match_on_whichever_way_of_it_it_stands():
    lines = [
        {"kind": "header", "tick": 1},
        line(600, "stopped", place=2),
        line(300, "resumed", segment=2),
    ]
    assert record.stopped(lines) and not record.stopped(lines[:1])


def way_a_then_b():
    """Way A runs to tick 5000 (a save at 4500); the save of tick 1000 is loaded and way B runs to 1990."""
    return [
        {"kind": "header", "tick": 1},
        line(900, place=1),
        line(3000, place=2),
        line(5000, place=3),
        line(1000, "resumed", segment=2, parent=1),
        line(1990, place=4),
    ]


def keeps_found(lines):
    return [entry.get("place") for entry in lines if entry.get("name") == "keep_found"]


def test_a_load_she_has_seen_to_a_tick_only_an_earlier_way_told_of_leads_back_to_that_way():
    # the checker's finding of 24.12.2026 (an older save loaded, then a newer one): way B's lines counted and way A's
    # were gone
    parent, memory, went_back = record.coming_back(way_a_then_b(), 4500, loaded=True)
    assert parent == 1 and went_back and keeps_found(memory) == [1, 2]


def test_without_a_sign_of_a_load_the_match_went_on_from_the_part_she_was_last_in():
    # the game does not tell her which save was loaded. A menu, her starter started again, a match that went on while
    # she was away: all of them look like this, and all of them go on from the part she was last in.
    parent, memory, went_back = record.coming_back(way_a_then_b(), 4500)
    assert parent == 2 and not went_back and keeps_found(memory) == [1, 4]


def test_a_load_to_a_tick_no_part_told_of_goes_on_from_the_part_she_was_last_in():
    assert record.coming_back(way_a_then_b(), 6000, loaded=True)[0] == 2


def three_ways(third_from, third_to):
    """Way A to tick 5000, the save of tick 1000 loaded (way B to 4800), and a third part out of way B."""
    return [
        {"kind": "header", "tick": 1},
        line(5000),
        line(1000, "resumed", segment=2, parent=1),
        line(4800),
        line(third_from, "resumed", segment=3, parent=2),
        line(third_to),
    ]


def test_when_the_match_stands_before_the_part_she_was_last_in_the_latest_part_that_told_of_the_tick_is_taken():
    assert (
        record.coming_back(three_ways(3000, 3500), 2000)[0] == 2
    )  # both earlier ways told of tick 2000


def test_of_two_earlier_ways_that_told_of_the_tick_a_load_she_has_seen_leads_to_the_later_one():
    assert record.coming_back(three_ways(2000, 2500), 4500, loaded=True)[0] == 2


def test_a_part_that_told_of_the_tick_goes_before_a_later_one_that_did_not():
    lines = [
        {"kind": "header", "tick": 1},
        line(900),
        line(600, "resumed", segment=2, parent=1),
        line(700),
        line(850, "resumed", segment=3, parent=1),
        line(870),
    ]
    assert (
        record.coming_back(lines, 800)[0] == 1
    )  # the match stands before part 3; part 2 told of tick 700 only


def test_what_this_starter_has_seen_of_the_match_counts_for_the_part_she_was_last_in():
    # her last line there is of tick 1990, but she has seen the match up to tick 2400 - a save of tick 2300 is that way's
    assert record.coming_back(way_a_then_b(), 2300, loaded=True)[0] == 1
    parent, memory, went_back = record.coming_back(way_a_then_b(), 2300, loaded=True, seen_to=2400)
    assert parent == 2 and went_back
    assert not record.coming_back(way_a_then_b(), 2400, seen_to=2400)[
        2
    ]  # back at the tick she left at: no load


def test_whoever_reads_the_record_follows_the_part_she_wrote_down_and_not_the_ticks():
    back_in_a = way_a_then_b() + [line(4500, "resumed", segment=3, parent=1), line(4600, place=5)]
    assert [part["parent"] for part in record.parts(back_in_a)] == [None, 1, 1]
    assert keeps_found(led_here(back_in_a, 9999)) == [1, 2, 5]
    # the same lines without what she wrote: reckoned from the ticks, the match went on from way B
    unwritten = [{k: v for k, v in entry.items() if k != "parent"} for entry in back_in_a]
    assert [part["parent"] for part in record.parts(unwritten)] == [None, 1, 2]


def test_a_part_she_wrote_down_as_grown_out_of_nothing_stands_alone():
    lines = [{"kind": "header", "tick": 1}, line(100), line(50, "resumed", segment=2, parent=None)]
    assert [part["parent"] for part in record.parts(lines)] == [None, None]
    assert [entry["tick"] for entry in led_here(lines, 60)] == [50]


def test_a_match_that_went_on_while_she_was_not_there_grows_out_of_the_part_she_was_last_in():
    # her starter was closed at tick 500, the match went on, she comes back at tick 800: no part reaches that tick
    lines = [{"kind": "header", "tick": 1}, line(500), line(800, "resumed", segment=2), line(850)]
    assert [entry["tick"] for entry in led_here(lines, 9999)] == [1, 500, 800, 850]


def test_of_two_parts_that_both_reach_the_tick_she_came_back_at_the_later_one_is_taken():
    # which save was loaded is not written anywhere: the later way is the guess, and it is one
    lines = [
        {"kind": "header", "tick": 1},
        line(5000, place=1),
        line(1000, "resumed", segment=2),
        line(4800, place=2),
        line(4500, "resumed", segment=3),
    ]
    assert [part["parent"] for part in record.parts(lines)] == [None, 1, 2]


def test_a_part_that_nothing_earlier_leads_to_stands_alone():
    # she first came into the match at tick 5000; a save of tick 300 is loaded - of that stretch she knows nothing
    lines = [
        {"kind": "header", "tick": 5000},
        line(5100),
        line(300, "resumed", segment=2),
        line(350),
    ]
    assert [entry["tick"] for entry in led_here(lines, 9999)] == [300, 350]
    assert record.coming_back(lines[:2], 300) == (
        None,
        [],
        True,
    )  # coming there: nothing leads here, it was loaded


def test_the_same_save_loaded_twice_leads_back_to_the_part_the_save_was_made_in_both_times():
    # seen in the probe match of 24.12.2026: saved at tick 600, loaded in the same game run and in a fresh one
    lines = [
        {"kind": "header", "tick": 1},
        line(900, "match_left"),
        line(600, "resumed", segment=2),
        line(1000, "game_closed"),
        line(600, "resumed", segment=3),
        line(3600, "game_closed"),
    ]
    assert [part["parent"] for part in record.parts(lines)] == [None, 1, 1]


def test_a_part_she_left_at_the_tick_she_had_come_in_at_leads_on_when_she_comes_back_at_that_tick():
    # the match stood (her starter was ended and started again while the game was held): what she wrote there is kept
    lines = [
        {"kind": "header", "tick": 1},
        line(1, place=7),
        line(1, "resumed", segment=2),
    ]
    assert [part["parent"] for part in record.parts(lines)] == [None, 1]
    assert keeps_found(led_here(lines, 9999)) == [7]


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
    assert its_snapshots.name == "match_20261224T135901Z_vanilla_0123abcd.snapshots-1.jsonl.gz"
    assert str(its_snapshots) == record.snapshot_path(str(of_the_match), 1)
    assert record.snapshot_files(str(of_the_match)) == [(1, str(its_snapshots))]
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
        j = journal(tmp_path / str(lists))
        j.enter(VIEW, PLACES)
        for tick in range(lists):
            j.note("snapshot", **snapshot(tick))
        j.close()
        return os.path.getsize(record.snapshot_path(j.record.path, 1))

    one, fifty = size_with(1), size_with(50)
    assert fifty < 10 * one


def test_coming_back_into_a_match_its_snapshots_go_into_the_file_of_the_next_part(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.close()
    again = come_back(tmp_path, 1)
    again.note("snapshot", **snapshot(2))
    again.close()
    path = again.record.path
    assert [part for part, file in record.snapshot_files(path)] == [1, 2]
    assert [taken["tick"] for taken in record.snapshots(path, record.read(path))] == [1, 2]


def test_a_starter_that_died_harms_no_snapshot_that_is_written_after_it(tmp_path):
    # the checker's finding of 24.12.2026: a stream without its end mark, and behind it a new one in the same file -
    # of 800 lists 399 came back. Now what follows a starter that died goes into a file of its own.
    killed = journal(tmp_path)
    killed.enter(VIEW, PLACES)
    for tick in (1, 2, 3):
        killed.note("snapshot", **snapshot(tick))
    # she is not ended: no end mark is written, as after a kill. Her handle stays open while the next one writes.
    again = come_back(tmp_path, 3)
    for tick in (4, 5):
        again.note("snapshot", **snapshot(tick))
    again.close()
    path = again.record.path
    assert [taken["tick"] for taken in record.snapshots(path, record.read(path))] == [1, 2, 3, 4, 5]
    killed.close()


def test_a_file_of_snapshots_that_is_there_already_is_not_written_behind(tmp_path):
    said = []
    j = journal(tmp_path, said)
    j.enter(VIEW, PLACES)
    left_over = record.snapshot_path(j.record.path, 1)
    with open(left_over, "wb") as file:
        file.write(b"a stream somebody else began")
    j.note("snapshot", **snapshot(1))
    with open(left_over, "rb") as file:
        assert file.read() == b"a stream somebody else began"
    assert len(said) == 1 and said[0].startswith("Ich kann die Aufzeichnung nicht schreiben (")


def test_the_snapshots_of_a_loaded_match_are_those_of_the_match_as_it_stands(tmp_path):
    # way A to tick 300, the save of tick 100 loaded (way B to 250), then a save of tick 280 of way A
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    for tick in (100, 200, 300):
        j.note("snapshot", **snapshot(tick))
    j.note("event", tick=300, name="match_left")
    j.close()
    b = come_back(tmp_path, 100)
    for tick in (150, 250):
        b.note("snapshot", **snapshot(tick))
    b.note("event", tick=250, name="match_left")
    b.close()
    back = come_back(tmp_path, 280, loaded=True)  # she saw the load: only way A told of tick 280
    back.note("snapshot", **snapshot(290))
    back.close()
    path = back.record.path
    assert [taken["tick"] for taken in record.snapshots(path, record.read(path))] == [100, 200, 290]


def test_a_part_in_which_she_took_no_list_leaves_no_gap_in_what_follows(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("snapshot", **snapshot(1))
    j.close()
    come_back(tmp_path, 5).close()  # she came and went, and took no list
    again = come_back(tmp_path, 9)
    again.note("snapshot", **snapshot(10))
    again.close()
    path = again.record.path
    assert [part for part, file in record.snapshot_files(path)] == [1, 3]
    assert [taken["tick"] for taken in record.snapshots(path, record.read(path))] == [1, 10]


def test_snapshots_are_handed_out_one_after_the_other_and_not_all_read_first(tmp_path, monkeypatch):
    # she takes one at every tick she sees: a whole match must not have to fit into memory to be read
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    for tick in range(1, 31):
        j.note("snapshot", **snapshot(tick))
    j.close()
    path = j.record.path
    lines = record.read(path)
    taken_apart, take_apart = [], json.loads
    monkeypatch.setattr(
        record.json, "loads", lambda text: taken_apart.append(1) or take_apart(text)
    )
    first = next(record.snapshots(path, lines))
    assert first["tick"] == 1 and len(taken_apart) == 1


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
    streams = sorted(path for path in tmp_path.iterdir() if ".snapshots-" in path.name)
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


# --- every kind of line has its own fields ---


@pytest.mark.parametrize(
    "kind, fields",
    [
        # the checker's three of 24.12.2026: each was taken, because a word was looked at only in its own kind of line
        ("decision", dict(DECIDED, result="nicht gebaut")),
        (
            "outcome",
            {
                "tick": 1,
                "order_tick": 1,
                "wanted": "BT_HOVEL",
                "result": "confirmed",
                "answer": "abgesetzt=true",
            },
        ),
        ("event", {"tick": 1, "name": "place_taken", "map": "Das ist deutsch"}),
        ("header", {"tick": 1, "name": "place_taken"}),
        (
            "snapshot",
            {
                "tick": 1,
                "all_knowing": True,
                "units": UNITS,
                "buildings": BUILDINGS,
                "wanted": "BT_HOVEL",
            },
        ),
    ],
)
def test_a_field_that_belongs_to_another_kind_of_line_is_refused(tmp_path, kind, fields):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="carries no field"):
        r.line(kind, **fields)
    assert not (tmp_path / "m.jsonl.gz").exists()


@pytest.mark.parametrize("wanted", ["Holzfaellerhuette", "bt_hovel", "", None, 3])
def test_what_she_wanted_is_named_as_the_games_own_code_names_it(tmp_path, wanted):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="own code"):
        r.line("decision", **dict(DECIDED, wanted=wanted))
    with pytest.raises(ValueError, match="own code"):
        r.line("outcome", tick=1, order_tick=1, wanted=wanted, place=[1, 1], result="confirmed")


# --- one record per place she plays (24.12.2026) ---


def seat_journal(folder, seat, ident="0123abcd4567"):
    return record.Journal(str(folder), GAME, lambda: WHEN, lambda: ident, print, seat=seat)


def test_a_journal_for_one_place_writes_that_place_into_the_header(tmp_path):
    j = seat_journal(tmp_path, 3)
    j.enter(VIEW, PLACES)
    assert record.read(j.record.path)[0]["seat"] == 3


def test_two_places_of_one_match_each_find_their_own_record(tmp_path):
    # Daniel 24.12.2026: he and SamurAI against a team that "hat auch eine samurai" - her program plays both
    for seat, ident in ((2, "aaaa00000000"), (3, "bbbb00000000")):
        j = seat_journal(tmp_path, seat, ident)
        j.enter(VIEW, PLACES)
        j.note("event", tick=5, name="place_taken", place=seat)
    for seat in (2, 3):
        path, lines = seat_journal(tmp_path, seat).find(SEED)
        assert lines[0]["seat"] == seat and record.her_place(lines) == seat
    assert seat_journal(tmp_path, 4).find(SEED) is None


def test_a_record_from_before_places_were_named_belongs_to_the_place_she_held_in_it(tmp_path):
    j = journal(tmp_path)
    j.enter(VIEW, PLACES)
    j.note("event", tick=5, name="place_taken", place=2)
    assert record.read(j.record.path)[0]["seat"] is None
    assert seat_journal(tmp_path, 2).find(SEED) is not None
    assert seat_journal(tmp_path, 3).find(SEED) is None


def test_mind_decision_trace_signature_writes_and_reads_cleanly_through_real_journal(tmp_path):
    """Live regression guard: ai/run.py logs DecisionBundle.decision_actions_signature() under kind='mind'."""
    j = seat_journal(tmp_path, 2)
    j.enter(VIEW, PLACES)
    sig = {
        "active_strategy": "eco_boom",
        "active_ace": "assassin_raider",
        "switched_ace": False,
        "portfolio_action": "hold_ace",
        "economy": {
            "action": "expand_eco",
            "tax_mode": "optimal_net",
            "fear_target": -5,
            "supply_mode": "apple_bread",
            "retool_crossbows": False,
            "relocate_stockpile": True,
            "payback_approved": True,
            "wood_reserve_met": True,
            "food_reserve_met": True,
        },
        "military": {
            "action": "recruit_strike",
            "primary_role": "assassin",
            "squad_fronts": 2,
            "commit_attack": True,
            "defence_chest_met": True,
            "raid_peasants_ready": True,
            "lord_order": "hold_keep",
        },
        "castle": {
            "action": "dig_moat",
            "phase_advance_wanted": False,
            "enclose_allowed": True,
        },
        "team": {
            "action": "solo_none",
            "tribute_gold": 0,
            "joint_target": None,
        },
    }
    j.note("mind", tick=10, **sig)
    j.close()
    lines = record.read(j.record.path)
    mind_lines = [entry for entry in lines if entry["kind"] == "mind"]
    assert len(mind_lines) == 1
    assert mind_lines[0]["tick"] == 10
    assert mind_lines[0]["active_ace"] == "assassin_raider"
    assert mind_lines[0]["military"]["primary_role"] == "assassin"


def test_ascension_all_16_ware_chains_write_cleanly_to_record(tmp_path):
    """Live Ascension regression guard: prices_read, month, and decision lines accept all 16 works.ALL_NAMES."""
    from ai.brain import works

    j = seat_journal(tmp_path, 2)
    j.enter(VIEW, PLACES)
    all_prices = {name: 10 for name in works.ALL_NAMES.values()}
    j.note("event", tick=11, name="prices_read", prices=all_prices)
    j.note("month", tick=800, index=1, made=all_prices, people=all_prices, worth=all_prices)
    for ware_id in works.ALL_CHAINS:
        chain_name = works.ALL_NAMES[ware_id]
        j.note(
            "decision",
            tick=1355,
            wanted="BT_DAIRYFARM",
            purpose="trial",
            because={"chain": chain_name, "why": "trial"},
            place=[100, 100],
            answer="queued",
        )
    j.close()
    lines = record.read(j.record.path)
    assert any(line.get("name") == "prices_read" and "cheese" in line["prices"] for line in lines)
    assert sum(1 for line in lines if line["kind"] == "decision") == len(works.ALL_CHAINS)


def test_phase4_tactical_order_verbs_and_fields_write_cleanly_to_real_journal(tmp_path):
    """Live 1v3 gauntlet regression guard: weave_march, recruit_euro, reload_siege, send_goods."""
    j = seat_journal(tmp_path, 1)
    j.enter(VIEW, PLACES)
    j.note(
        "order",
        tick=1929,
        verb="weave_march",
        purpose="strike",
        units=[10, 11],
        waypoints=[[100, 100], [105, 102], [110, 100]],
        rally_start_step=1,
        answer="queued",
    )
    j.note(
        "order",
        tick=2000,
        verb="recruit_euro",
        purpose="defence",
        unit_type=24,
        number=4,
        answer="queued",
    )
    j.note(
        "order",
        tick=2050,
        verb="reload_siege",
        purpose="siege",
        target=50,
        by_tribe=False,
        answer="queued",
    )
    j.note(
        "order",
        tick=2100,
        verb="send_goods",
        purpose="tribute",
        to=2,
        ware=15,
        amount=500,
        answer="queued",
    )
    j.close()
    orders = [line for line in record.read(j.record.path) if line["kind"] == "order"]
    assert [o["verb"] for o in orders] == [
        "weave_march",
        "recruit_euro",
        "reload_siege",
        "send_goods",
    ]


# --- P0-5: unique match_uid attempt identity & frozen_runtime header metadata ---


def test_mirrored_same_seed_matches_with_distinct_match_uid_never_cross_contaminate(tmp_path):
    """P0-5 regression: mirrored/corner-swapped matches sharing (seed, instance, map, seat)
    but carrying distinct `match_uid` values NEVER resume each other's journal."""
    t1 = WHEN
    t2 = WHEN + datetime.timedelta(seconds=5)
    j1 = record.Journal(
        str(tmp_path),
        GAME,
        lambda: t1,
        lambda: "aaaa11110000",
        print,
        seat=2,
        match_uid="blk-42-mirror-A",
        frozen_runtime=True,
    )
    j1.enter(VIEW, PLACES)
    j1.note("event", tick=10, name="place_taken", place=2)
    j1.close()

    head1 = record.header(j1.record.path)
    assert head1["match_uid"] == "blk-42-mirror-A"
    assert head1["frozen_runtime"] is True

    # Mirrored match on the EXACT same (seed, instance, map, seat) with a distinct match_uid
    j2 = record.Journal(
        str(tmp_path),
        GAME,
        lambda: t2,
        lambda: "bbbb22220000",
        print,
        seat=2,
        match_uid="blk-42-mirror-B",
        frozen_runtime=False,
    )
    assert j2.find(SEED, "Close Encounters") is None
    j2.enter(VIEW, PLACES)
    j2.note("event", tick=20, name="place_taken", place=2)
    j2.close()

    assert j1.record.path != j2.record.path
    head2 = record.header(j2.record.path)
    assert head2["match_uid"] == "blk-42-mirror-B"
    assert head2["frozen_runtime"] is False

    # Each match_uid resolves exclusively to its own journal (even when both share seed/map/seat)
    found_a = record.Journal(
        str(tmp_path), GAME, lambda: t2, lambda: "cccc00000000", print, seat=2
    ).find(SEED, "Close Encounters", match_uid="blk-42-mirror-A")
    found_b = record.Journal(
        str(tmp_path), GAME, lambda: t2, lambda: "dddd00000000", print, seat=2
    ).find(SEED, "Close Encounters", match_uid="blk-42-mirror-B")
    assert found_a is not None and found_a[0] == j1.record.path
    assert found_b is not None and found_b[0] == j2.record.path
    assert [line["tick"] for line in found_a[1]] == [1, 10]
    assert [line["tick"] for line in found_b[1]] == [1, 20]

    # Same match_uid can still cleanly resume its own journal
    resumer = record.Journal(
        str(tmp_path),
        GAME,
        lambda: t2,
        lambda: "eeee00000000",
        print,
        seat=2,
        match_uid="blk-42-mirror-A",
    )
    path_a, lines_a = resumer.find(SEED, "Close Encounters")
    resumer.resume(path_a, lines_a, tick=30, parent=1)
    resumer.close()
    assert any(line.get("name") == "resumed" for line in record.read(path_a))
    assert not any(line.get("name") == "resumed" for line in record.read(j2.record.path))


def test_match_uid_never_resumes_missing_or_mismatched_journal_on_find_open_or_resume(tmp_path):
    """A Journal with match_uid NEVER resumes a legacy record lacking match_uid (or having a
    different match_uid), and a legacy Journal (match_uid=None) NEVER hijacks a UID-tagged record."""
    legacy = seat_journal(tmp_path, 2, "1111aaaa0000")
    legacy.enter(VIEW, PLACES)
    legacy.note("event", tick=5, name="place_taken", place=2)
    legacy.close()
    legacy_path = legacy.record.path
    legacy_lines = record.read(legacy_path)
    assert "match_uid" not in legacy_lines[0]
    assert "frozen_runtime" not in legacy_lines[0]

    uid_journal = record.Journal(
        str(tmp_path),
        GAME,
        lambda: WHEN + datetime.timedelta(seconds=5),
        lambda: "2222bbbb0000",
        print,
        seat=2,
        match_uid="attempt-1",
    )
    assert uid_journal.find(SEED, "Close Encounters") is None
    with pytest.raises(ValueError, match="match_uid"):
        uid_journal.open(legacy_path, 2)
    with pytest.raises(ValueError, match="match_uid"):
        uid_journal.resume(legacy_path, legacy_lines, tick=10, parent=1)

    uid_journal.enter(VIEW, PLACES)
    uid_journal.close()
    uid_path = uid_journal.record.path
    uid_lines = record.read(uid_path)

    # Mismatched match_uid cannot open or resume attempt-1
    other_uid = record.Journal(
        str(tmp_path),
        GAME,
        lambda: WHEN,
        lambda: "3333cccc0000",
        print,
        seat=2,
        match_uid="attempt-2",
    )
    with pytest.raises(ValueError, match="match_uid"):
        other_uid.open(uid_path, 2)
    with pytest.raises(ValueError, match="match_uid"):
        other_uid.resume(uid_path, uid_lines, tick=15, parent=1)

    # Legacy find (match_uid=None) skips the UID-tagged record and finds ONLY the legacy record
    legacy_found = seat_journal(tmp_path, 2).find(SEED, "Close Encounters")
    assert legacy_found is not None and legacy_found[0] == legacy_path


def test_header_validates_match_uid_and_frozen_runtime_types(tmp_path):
    r = record.Record(str(tmp_path / "m.jsonl.gz"))
    with pytest.raises(ValueError, match="match_uid"):
        r.line("header", tick=1, match_uid="   ")
    with pytest.raises(ValueError, match="holds no text"):
        r.line("header", tick=1, frozen_runtime="true")
    with pytest.raises(ValueError, match="frozen_runtime"):
        r.line("header", tick=1, frozen_runtime=1)
    r.line("header", tick=1, match_uid="uid-ok", frozen_runtime=True)
    assert record.read(r.path) == [
        {"kind": "header", "tick": 1, "match_uid": "uid-ok", "frozen_runtime": True}
    ]


def test_frozen_runtime_mismatch_refuses_cross_reopen_even_with_identical_match_uid(tmp_path):
    """Astra P0-5 regression: when `match_uid` is used and `frozen_runtime` is specified (on the
    Journal or passed to `find`/`open`/`resume`), a `frozen_runtime=True` caller NEVER matches or
    reopens a `frozen_runtime=False` or missing-flag journal (and vice versa) even with identical
    `match_uid`."""
    shared_uid = "same-uid-42"
    t1 = WHEN
    t2 = WHEN + datetime.timedelta(seconds=5)

    # 1. Directory with ONLY a frozen_runtime=True journal
    dir_true = tmp_path / "only_true"
    j_true = record.Journal(
        str(dir_true),
        GAME,
        lambda: t1,
        lambda: "1111aaaa0000",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=True,
    )
    j_true.enter(VIEW, PLACES)
    j_true.note("event", tick=10, name="place_taken", place=2)
    j_true.close()
    true_path = j_true.record.path
    true_lines = record.read(true_path)

    # frozen_runtime=False on Journal refuses find/open/resume
    j_false_caller = record.Journal(
        str(dir_true),
        GAME,
        lambda: t2,
        lambda: "2222bbbb0000",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=False,
    )
    assert j_false_caller.find(SEED, "Close Encounters") is None
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_false_caller.open(true_path, 2)
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_false_caller.resume(true_path, true_lines, tick=20, parent=1)

    # Call-level frozen_runtime=False kwarg also refuses find/open/resume
    j_neutral = record.Journal(
        str(dir_true), GAME, lambda: t2, lambda: "3333cccc0000", print, seat=2
    )
    assert (
        j_neutral.find(SEED, "Close Encounters", match_uid=shared_uid, frozen_runtime=False) is None
    )
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_neutral.open(true_path, 2, match_uid=shared_uid, frozen_runtime=False)
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_neutral.resume(
            true_path, true_lines, tick=20, parent=1, match_uid=shared_uid, frozen_runtime=False
        )

    # Matching frozen_runtime=True caller finds and resumes cleanly
    j_true_again = record.Journal(
        str(dir_true),
        GAME,
        lambda: t2,
        lambda: "4444dddd0000",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=True,
    )
    found_true = j_true_again.find(SEED, "Close Encounters")
    assert found_true is not None and found_true[0] == true_path
    j_true_again.resume(found_true[0], found_true[1], tick=25, parent=1)
    j_true_again.close()

    # 2. Directory with ONLY a frozen_runtime=False journal
    dir_false = tmp_path / "only_false"
    j_false = record.Journal(
        str(dir_false),
        GAME,
        lambda: t1,
        lambda: "5555eeee0000",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=False,
    )
    j_false.enter(VIEW, PLACES)
    j_false.note("event", tick=12, name="place_taken", place=2)
    j_false.close()
    false_path = j_false.record.path
    false_lines = record.read(false_path)

    # frozen_runtime=True on Journal refuses find/open/resume
    j_true_caller = record.Journal(
        str(dir_false),
        GAME,
        lambda: t2,
        lambda: "6666ffff0000",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=True,
    )
    assert j_true_caller.find(SEED, "Close Encounters") is None
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_true_caller.open(false_path, 2)
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_true_caller.resume(false_path, false_lines, tick=30, parent=1)

    # Call-level frozen_runtime=True kwarg also refuses find/open/resume
    j_neutral_f = record.Journal(
        str(dir_false), GAME, lambda: t2, lambda: "777700001111", print, seat=2
    )
    assert (
        j_neutral_f.find(SEED, "Close Encounters", match_uid=shared_uid, frozen_runtime=True)
        is None
    )
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_neutral_f.open(false_path, 2, match_uid=shared_uid, frozen_runtime=True)
    with pytest.raises(ValueError, match="frozen_runtime"):
        j_neutral_f.resume(
            false_path, false_lines, tick=30, parent=1, match_uid=shared_uid, frozen_runtime=True
        )

    # Matching frozen_runtime=False caller finds and resumes cleanly
    j_false_again = record.Journal(
        str(dir_false),
        GAME,
        lambda: t2,
        lambda: "888811112222",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=False,
    )
    found_false = j_false_again.find(SEED, "Close Encounters")
    assert found_false is not None and found_false[0] == false_path
    j_false_again.resume(found_false[0], found_false[1], tick=35, parent=1)
    j_false_again.close()

    # 3. Journal with identical match_uid but MISSING frozen_runtime in header: refused by BOTH True & False
    dir_missing = tmp_path / "only_missing"
    j_missing = record.Journal(
        str(dir_missing),
        GAME,
        lambda: t1,
        lambda: "9999aaaa0000",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=None,
    )
    j_missing.enter(VIEW, PLACES)
    j_missing.close()
    missing_path = j_missing.record.path
    missing_lines = record.read(missing_path)
    assert "frozen_runtime" not in missing_lines[0]

    for frz_flag in (True, False):
        caller = record.Journal(
            str(dir_missing),
            GAME,
            lambda: t2,
            lambda: "aaaa99990000",
            print,
            seat=2,
            match_uid=shared_uid,
            frozen_runtime=frz_flag,
        )
        assert caller.find(SEED, "Close Encounters") is None
        with pytest.raises(ValueError, match="frozen_runtime"):
            caller.open(missing_path, 2)
        with pytest.raises(ValueError, match="frozen_runtime"):
            caller.resume(missing_path, missing_lines, tick=40, parent=1)

    # 4. Combined directory holding BOTH frozen_runtime=True and frozen_runtime=False with same match_uid
    dir_both = tmp_path / "combined"
    jf = record.Journal(
        str(dir_both),
        GAME,
        lambda: t1,
        lambda: "aaaa00001111",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=True,
    )
    jf.enter(VIEW, PLACES)
    jf.note("event", tick=15, name="place_taken", place=2)
    jf.close()

    jl = record.Journal(
        str(dir_both),
        GAME,
        lambda: t2,
        lambda: "bbbb00002222",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=False,
    )
    assert jl.find(SEED, "Close Encounters") is None
    jl.enter(VIEW, PLACES)
    jl.note("event", tick=25, name="place_taken", place=2)
    jl.close()

    res_true = record.Journal(
        str(dir_both),
        GAME,
        lambda: t2,
        lambda: "cccc00003333",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=True,
    ).find(SEED, "Close Encounters")
    res_false = record.Journal(
        str(dir_both),
        GAME,
        lambda: t2,
        lambda: "dddd00004444",
        print,
        seat=2,
        match_uid=shared_uid,
        frozen_runtime=False,
    ).find(SEED, "Close Encounters")
    assert res_true is not None and res_true[0] == jf.record.path
    assert res_false is not None and res_false[0] == jl.record.path
