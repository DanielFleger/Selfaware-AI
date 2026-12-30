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


def test_match_uses_confirmed_recruits_and_last_snapshot(tmp_path, monkeypatch):
    path = tmp_path / "match_test.jsonl.gz"
    snapshots = tmp_path / "match_test.snapshots-1.jsonl.gz"
    lines = [
        {"kind": "header", "time_utc": "2026-12-30T00:00:00Z", "map": "private"},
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
    first = {"tick": 1, "units": {"columns": ["health", "type", "owner"], "rows": []}}
    write(snapshots, [first])
    with pytest.raises(ValueError, match="final snapshot"):
        learn.main()
    assert not (tmp_path / "out").exists()
    last = {"tick": 9, "units": dict(first["units"], rows=[[5, 73, 3], [0, 73, 3], [5, 63, 3]])}
    write(snapshots, [first, last])
    learn.main()
    learn.main()
    index = (tmp_path / "out" / "match_partien.jsonl").read_text(encoding="utf-8")
    assert "private" not in index and str(tmp_path) not in index
    row = json.loads(index)
    assert row["anwerbungen"] == 2 and row["letzter_tick"] == 9
    assert row["truppen_ende"] == {"3": {"73": 1}}
    result = tmp_path / "out" / ("partie_" + row["partie"] + ".json")
    assert [s["t"] for s in json.loads(result.read_text())["truppen"]] == [1, 9]
