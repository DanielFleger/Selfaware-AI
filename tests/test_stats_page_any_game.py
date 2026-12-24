"""The statistics page (selfaware.tools.analysis.wertung_seite) on any computer and for any game.

Piece 4 of the plan of 24.12.2026 (#372; Daniel: "fixe dass es auch bei anderen balances funtkioniert nicht nur team
liga"): the page loads where the folder of the Team-Liga is missing, it lists the records of the new SamurAI
(ai/record/record.py) beside the older Lageprotokolle, every match carries its balance, and a record is rated from its
snapshots by the same reckoning. Measured on the laptop on 24.12.2026 before this piece: the page showed "Instanz
team-liga (2) gibt es nicht" and listed no match of the new SamurAI.

No game and no server: the page's functions are called as the server calls them, on a data folder of the test."""

import datetime
import gzip
import json
import os

import pytest

from selfaware import workspace
from selfaware.baukasten import regler as RG
from selfaware.telemetry import wertung as W
from selfaware.tools.analysis import wertung_seite as WS

rec = W.record_module()
LORD = W.LORD
SEED = 1798129064  # source: the mark of the probe match of 24.12.2026 17:17:44 (SAI_2026-12-24_probe_frische-partie.txt)
OLD_UNITS = (
    "nr besitzer typ x y leben zustand zielart zieleinheit zieluid zielgebaeude ziel zielx ziely laufx laufy "
    "auswahlvon auswahlmarke gruppe gruppenuid ladung arbeitsplatz erreichbar nahziel nahangreifer"
)
OLD_BUILDINGS = "nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer"


@pytest.fixture
def data(tmp_path, monkeypatch):
    """A data folder of the test's own, with nothing reckoned yet and no match running."""
    folder = tmp_path / "research"
    (folder / "matches").mkdir(parents=True)
    monkeypatch.setattr(workspace, "DATA", str(folder))
    monkeypatch.setattr(WS, "ZWISCHEN", str(folder / "zwischen"))
    monkeypatch.setattr(WS, "LAUFEND", str(folder / "partie_laufend.json"))
    monkeypatch.setattr(WS, "AUFSTELLUNGEN", str(folder / "aufstellungen.json"))
    monkeypatch.setattr(WS, "KAPUTT", {})
    monkeypatch.setattr(WS, "STAND", dict(WS.STAND, fehler=[]))
    monkeypatch.setattr(W, "REGLER_DATEI", str(tmp_path / "regler.json"))
    monkeypatch.setattr(W, "VERLAUF_DATEI", str(tmp_path / "verlauf.jsonl"))
    monkeypatch.setattr(RG, "SCHALTER_DATEI", str(tmp_path / "schalter.json"))
    monkeypatch.setattr(RG, "STELL_DATEI", str(tmp_path / "stell.json"))
    return folder


def units(*rows):
    """A snapshot's table of units: each row is (number, owner, type, health); the other columns are 0."""
    columns = list(rec.tables.UNIT_COLUMNS.values())
    table = []
    for number, owner, kind, health in rows:
        row = dict.fromkeys(columns, 0)
        row.update(number=number, owner=owner, type=kind, health=health, x=100 + number, y=100)
        table.append([row[column] for column in columns])
    return {"columns": columns, "rows": table}


NO_BUILDINGS = {"columns": list(rec.tables.BUILDING_COLUMNS.values()), "rows": []}
BOTH_LORDS = units((1, 1, LORD, 100000), (2, 2, LORD, 100000))


def record_match(data, at, ticks=(100, 200), instance="vanilla", place=2):
    """A record of the new SamurAI in the data folder, written with her own journal: begun at the UTC time `at`, her
    place taken at tick 1 (None: no place of hers), and a snapshot with both lords at each of `ticks`. Gives its name."""
    said = []
    game = {"instance": instance, "folder": "c:/game", "exe_bytes": 8383664, "extensions": []}
    journal = rec.Journal(
        str(data / "matches"), game, lambda: at, lambda: "0123abcd4567", said.append
    )
    journal.enter(
        {"tick": 1, "map": "Close Encounters", "seed": SEED}, [{"place": 1, "ai_type": 0}]
    )
    if place is not None:
        journal.note("event", tick=1, name="place_taken", place=place, how="shown")
    for tick in ticks:
        journal.note(
            "snapshot", tick=tick, all_knowing=True, units=BOTH_LORDS, buildings=NO_BUILDINGS
        )
    journal.close()
    assert said == []
    return os.path.basename(journal.record.path)


def older_match(data, name):
    """A Lageprotokoll of the earlier SamurAI in the data folder: two rounds with both lords."""
    lords = "\n".join(
        " ".join(str(value) for value in [number, owner, LORD, 10, 10, 100000] + [0] * 19)
        for number, owner in ((1, 1), (2, 2))
    )
    with gzip.open(data / name, "wt", encoding="utf-8") as file:
        for tick in (1000, 1100):
            round_ = {"t": tick, "st": {}, "intents": ""}
            round_["einheiten"] = "tick %d\n%s\n%s" % (tick, OLD_UNITS, lords)
            round_["gebaeude"] = OLD_BUILDINGS + "\n"
            file.write(json.dumps(round_) + "\n")
    return name


NOON = datetime.datetime(2026, 12, 24, 11, 0, 0, tzinfo=datetime.timezone.utc)
EVENING = datetime.datetime(2026, 12, 24, 16, 17, 45, tzinfo=datetime.timezone.utc)


def test_the_page_loads_where_the_game_folder_of_the_earlier_samurai_is_missing(data, monkeypatch):
    # measured on the laptop on 24.12.2026: this one box brought the whole page down
    def no_game_folder():
        raise RuntimeError("Instanz team-liga (2) gibt es nicht: C:\\\\Spiele\\\\Team-Liga")

    monkeypatch.setattr(WS, "stell_antwort", no_game_folder)
    answer = WS.regler_antwort()
    assert answer["stell"] is None
    assert answer["regler"] and answer["messgroessen"] and answer["handeln"]["an"] is False


def test_another_trouble_in_that_box_is_not_hidden(data, monkeypatch):
    monkeypatch.setattr(WS, "stell_antwort", lambda: {}["risikofreude"])
    with pytest.raises(KeyError):
        WS.regler_antwort()


def test_records_and_older_files_stand_in_one_list_newest_first(data):
    first = older_match(data, "lage_20261117_190000_i2_sp2.jsonl.gz")
    second = record_match(data, NOON)
    third = older_match(data, "lage_20261224_150000_i2_sp2.jsonl.gz")
    fourth = record_match(data, EVENING)
    assert [match["datei"] for match in WS.partien()] == [fourth, third, second, first]


def test_a_record_is_listed_with_the_time_of_this_computer_like_the_older_files(data):
    name = record_match(data, EVENING)
    begun = EVENING.astimezone().strftime("%d.%m.%Y %H:%M")
    assert [match["zeit"] for match in WS.partien() if match["datei"] == name] == [begun]


def test_every_match_tells_when_it_began_as_a_stamp_the_page_can_put_in_order(data):
    # the page sorts the overview of all games by it; a record's own name carries world time in another shape
    older = older_match(data, "lage_20261117_190000_i2_sp2.jsonl.gz")
    newer = record_match(data, EVENING)
    stamps = {match["datei"]: match["stempel"] for match in WS.partien()}
    assert stamps == {
        older: "20261117_190000",
        newer: EVENING.astimezone().strftime("%Y%m%d_%H%M%S"),
    }
    WS.alle_rechnen()
    assert [game["stempel"] for game in WS.spiele()["spiele"]] == [stamps[newer], stamps[older]]


def test_the_file_of_a_records_snapshots_is_no_match_of_its_own(data):
    name = record_match(data, EVENING)
    assert len(os.listdir(data / "matches")) == 2
    assert [match["datei"] for match in WS.partien()] == [name]


@pytest.mark.parametrize(
    "name, expected",
    [
        ("lage_20261117_190000_i2_sp2.jsonl.gz", "team-liga"),
        ("lage_20261117_190000_i1.jsonl.gz", "steam"),
        ("lage_20261117_190000_i4_sp2.jsonl.gz", "Instanz 4 (Archiv)"),
        ("lage_20261117_190000_i77.jsonl.gz", "unbekannt"),
        ("lage_20261117_190000_ix.jsonl.gz", "unbekannt"),
    ],
)
def test_an_older_file_names_its_balance_by_the_instance_number_in_its_name(
    data, monkeypatch, name, expected
):
    from selfaware.game.ucp import instanzen

    listed = {
        "instanzen": [{"nummer": 1, "name": "steam"}, {"nummer": 2, "name": "team-liga"}],
        "archiv": [{"nummer": 4, "seit": "2026-11-15"}],
    }
    monkeypatch.setattr(instanzen, "liste", lambda: listed)
    assert WS.balance(older_match(data, name)) == expected


def test_without_the_list_of_instances_an_older_files_balance_is_unknown(data, monkeypatch):
    from selfaware.game.ucp import instanzen

    def unreadable():
        raise RuntimeError("Instanzen-Liste nicht lesbar")

    monkeypatch.setattr(instanzen, "liste", unreadable)
    assert WS.balance(older_match(data, "lage_20261117_190000_i2_sp2.jsonl.gz")) == "unbekannt"


@pytest.mark.parametrize("instance", ["vanilla", "team-liga", "ascension"])
def test_a_record_names_its_balance_itself(data, instance):
    assert WS.balance(record_match(data, EVENING, instance=instance)) == instance


def test_a_record_that_does_not_tell_its_balance_is_listed_as_unknown_and_rated_all_the_same(data):
    # the plan's counter-check: neither hidden nor a crash
    name = "match_20261224T161745Z_vanilla_0123abcd.jsonl.gz"
    record = rec.Record(str(data / "matches" / name))
    record.line("header", format=1, language="en", match="0123abcd4567", map="A", tick=1, places=[])
    listed = WS.partien()
    assert [(match["datei"], match["balance"]) for match in listed] == [(name, "unbekannt")]
    assert WS.partie(name)["balance"] == "unbekannt"


def test_a_file_that_is_no_record_at_all_does_not_stop_the_list(data):
    name = "match_20261224T161745Z_vanilla_0123abcd.jsonl.gz"
    (data / "matches" / name).write_bytes(b"no gzip at all")
    older = older_match(data, "lage_20261117_190000_i2_sp2.jsonl.gz")
    assert [(match["datei"], match["balance"]) for match in WS.partien()] == [
        (name, "unbekannt"),
        (older, "team-liga"),
    ]


def test_a_record_is_rated_from_its_snapshots_for_the_place_it_names_as_hers(data):
    name = record_match(data, EVENING, ticks=(100, 200, 300))
    rated = WS.partie(name)
    assert (rated["spieler"], rated["letzter_takt"], rated["spieler_angenommen"]) == (2, 300, False)
    assert rated["balance"] == "vanilla"
    assert [
        (player["nr"], player["name"], player["belegt"]) for player in rated["spieler_anzeige"]
    ] == [
        (1, "Spieler 1", False),
        (2, "SamurAI", True),
    ]
    assert [unit["typ"] for unit in rated["einheiten"]] == [
        LORD
    ]  # her lord; the other lord is not hers to rate


def test_a_record_that_names_no_place_of_hers_is_rated_with_an_assumed_player_and_plain_names(data):
    rated = WS.partie(record_match(data, EVENING, place=None))
    assert rated["spieler_angenommen"] is True
    assert [player["name"] for player in rated["spieler_anzeige"]] == ["Spieler 1", "Spieler 2"]


def test_a_record_without_a_single_snapshot_is_shown_as_an_empty_rating(data):
    rated = WS.partie(record_match(data, EVENING, ticks=()))
    assert (rated["einheiten"], rated["letzter_takt"], rated["spieler_anzeige"]) == ([], None, [])


def test_a_match_that_was_loaded_is_rated_as_it_stands_now(data):
    # ticks 100 to 300, then loaded at 150: what the earlier way wrote from 150 on did not happen in this match
    name = record_match(data, EVENING, ticks=(100, 200, 300, 150, 250))
    rounds = list(W.zeilen(WS.source(name)))
    assert [tick for tick, _units, _buildings, _intents in rounds] == [100, 150, 250]
    assert WS.partie(name)["letzter_takt"] == 250


def test_the_rounds_of_a_record_come_under_the_names_the_reckoning_uses(data):
    name = record_match(data, EVENING, ticks=(100,))
    ((tick, by_number, buildings, intents),) = W.zeilen(WS.source(name))
    assert (
        by_number[2]["besitzer"] == 2
        and by_number[2]["typ"] == LORD
        and by_number[2]["leben"] == 100000
    )
    assert set(by_number[1]) == set(OLD_UNITS.split()) and (buildings, intents) == ({}, {})


def test_the_rating_of_a_record_is_reckoned_again_when_its_snapshots_have_grown(data):
    name = record_match(data, EVENING, ticks=(100,))
    assert WS.partie(name)["letzter_takt"] == 100
    snapshots = rec.snapshot_path(WS.source(name))
    more = rec.Stream(snapshots)
    more.line(tick=400, all_knowing=True, units=BOTH_LORDS, buildings=NO_BUILDINGS)
    more.close()
    later = os.path.getmtime(WS._zwischen_pfad(name)) + 5  # the clock of the file system, moved on
    os.utime(snapshots, (later, later))
    assert WS.partie(name)["letzter_takt"] == 400


@pytest.mark.parametrize("ticks, last", [((100, 200), 200), ((), None)])
def test_a_rating_that_is_up_to_date_is_not_reckoned_again(data, monkeypatch, ticks, last):
    # also the rating of a record that has no file of snapshots next to it
    name = record_match(data, EVENING, ticks=ticks)
    WS.partie(name)
    monkeypatch.setattr(W, "messen", lambda path: pytest.fail("reckoned a second time"))
    assert WS.partie(name)["letzter_takt"] == last


@pytest.mark.parametrize(
    "name",
    [
        "match_20261224T161745Z_vanilla_0123abcd.snapshots.jsonl.gz",
        "matches/match_20261224T161745Z_vanilla_0123abcd.jsonl.gz",
        "../match_20261224T161745Z_vanilla_0123abcd.jsonl.gz",
        "match_20261224T161745Z_vanilla_9999ffff.jsonl.gz",
        "eye.json",
        "",
        None,
    ],
)
def test_a_name_that_is_no_match_of_the_data_folder_is_refused(data, name):
    record_match(data, EVENING)
    with pytest.raises(ValueError, match="unbekannte Partie"):
        WS.partie(name)


def test_the_overview_of_all_games_carries_each_games_balance(data):
    older = older_match(data, "lage_20261117_190000_i2_sp2.jsonl.gz")
    newer = record_match(data, EVENING)
    assert WS.alle_rechnen() == 2 and WS.STAND["fehler"] == []
    games = WS.spiele()["spiele"]
    assert [(game["datei"], game["balance"]) for game in games] == [
        (newer, "vanilla"),
        (older, "team-liga"),
    ]


def test_the_reckoning_tells_a_record_from_its_snapshots_and_from_an_older_file(data):
    hers = WS.source(record_match(data, EVENING))
    assert W.is_record(hers)
    assert not W.is_record(rec.snapshot_path(hers))
    assert not W.is_record(str(data / older_match(data, "lage_20261117_190000_i2_sp2.jsonl.gz")))


def test_the_place_a_match_is_reckoned_for_comes_from_the_record_itself(data):
    hers = WS.source(record_match(data, EVENING, place=2))
    assert (W.spieler_aus_name(hers), W.player_assumed(hers)) == (2, False)
    unknown = WS.source(record_match(data, NOON, place=None))
    assert (W.spieler_aus_name(unknown), W.player_assumed(unknown)) == (1, True)
