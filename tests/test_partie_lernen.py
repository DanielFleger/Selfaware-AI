"""Learning from a match journal and its separate snapshots."""

import gzip
import json
import sys

import pytest

from selfaware.learning import partie_lernen as learn


def write(path, lines):
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        for line in lines:
            print(json.dumps(line), file=stream)


def test_a_finished_match_with_all_its_snapshots_goes_into_the_memory_once(tmp_path, monkeypatch):
    path = tmp_path / "match_test.jsonl.gz"
    snapshots = tmp_path / "match_test.snapshots-1.jsonl.gz"
    lines = [
        {"kind": "header", "match": "m", "time_utc": "2026-12-30T00:00:00Z", "map": "private"},
        {"kind": "event", "name": "place_taken", "place": 3},
        {"kind": "order", "verb": "recruit", "number": 7},
        {"kind": "outcome", "result": "recruited", "number": 2, "unit_type": 73},
    ]
    monkeypatch.setattr(learn, "AUS", str(tmp_path / "out"))
    monkeypatch.setattr(sys, "argv", ["partie_lernen", str(path)])
    write(path, lines)
    with pytest.raises(ValueError, match="finished"):
        learn.main()
    write(path, lines + [{"kind": "event", "name": "match_left", "tick": 8}])
    columns = "number owner type x y health target_unit target_building melee_target".split()
    houses = {"columns": "number owner type x y fire".split(), "rows": []}

    def seen(tick, *rows):
        lords = [[1, 3, 55, 9, 9, 5, 0, 0, 0], [2, 2, 55, 300, 300, 5, 0, 0, 0]]
        return {
            "tick": tick,
            "units": {"columns": columns, "rows": lords + list(rows)},
            "buildings": houses,
        }

    write(snapshots, [seen(1)])
    with pytest.raises(ValueError, match="final snapshot"):
        learn.main()
    assert not (tmp_path / "out").exists()
    write(snapshots, [seen(1), seen(9, [5, 3, 73, 9, 9, 5, 0, 0, 0], [6, 3, 73, 9, 9, 0, 0, 0, 0])])
    learn.main()
    learn.main()
    kept = (tmp_path / "out" / "matches.jsonl").read_text(encoding="utf-8")
    assert "private" not in kept and str(tmp_path) not in kept
    row = json.loads(kept)
    assert row["raised"] == {"3": {"73": 1}} and row["end"] == 9 and row["result"] == "open"
    assert row["phases"][-1]["places"]["3"]["army"] == {"73": 1}
