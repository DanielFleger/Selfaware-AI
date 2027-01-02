"""What she foretold of a storm against what came of it (ai/eye/foretold.py)."""

import gzip
import json
import types

import pytest

from ai.eye import foretold

HERS, HIS = 2, 3
COURSE = [
    [0, 3, 1000, 0, 0, 0, 0, 0],
    [16, 2, 1000, 15000, 0, 0, 0, 0],
    [32, 2, 0, 15000, 0, 0, 0, 9000],
]
TOLD = {"against": HIS, "chance": 0.8, "fall": 1.0, "ticks": 32, "health": 1000}
RECORD = [
    {
        "kind": "event",
        "tick": 100,
        "name": "storm_foretold",
        "units": [1, 2, 3],
        "lord": 9,
        "course": COURSE,
        **TOLD,
    },
    {"kind": "event", "tick": 120, "name": "storm_looked", "men": 2, **TOLD},
    {"kind": "event", "tick": 140, "name": "storm_wins"},
]


def state(*living, lord=1000):
    units = {nr: (HERS, foretold.ASSASSIN, 15000) for nr in living}
    return units | ({9: (HIS, foretold.LORD, lord)} if lord else {})


SEEN = [
    (90, state(1, 2, 3)),
    (110, state(1, 2, 3)),
    (120, state(1, 3) | {2: (HIS, 75, 20000)}),
    (130, state(1, 2, 3, lord=400)),
    (140, state(1, lord=0)),
    (150, state()),
]


def test_every_look_at_a_storm_stands_beside_what_she_foretold_for_it():
    (one,) = foretold.storms(RECORD, SEEN)
    assert [(since, should[:2], came[:2]) for since, should, came in one["rows"]] == [
        (10, [3, 1000], [3, 1000]),
        (20, [2, 1000], [2, 1000]),
        (30, [2, 1000], [2, 400]),  # number 2 belongs to somebody new by now
        (40, [2, 0], [1, 0]),
    ]
    assert one["ends"] == (140, "storm_wins") and [look["tick"] for look in one["looks"]] == [120]
    assert one["rows"][0][2][2:] == [None] * 5


def test_the_lives_of_the_match_say_what_took_their_health():
    def life(number, *harms):
        harms = [
            (0, tick, loss, types.SimpleNamespace(how=how, kind=kind))
            for tick, loss, how, kind in harms
        ]
        return types.SimpleNamespace(
            number=number, born=5, harms=harms, was=lambda _tick: (HERS, foretold.ASSASSIN, 15000)
        )

    lives = types.SimpleNamespace(
        units={
            1: life(
                1,
                (99, 7, "arrow", 70),
                (105, 100, "arrow", 70),
                (115, 200, "fire", 0),
                (125, 30, "blow", 55),
            ),
            2: life(2, (135, 4000, "blow", 75), (160, 9, "blow", 75)),
            7: life(7, (115, 5000, "fire", 0)),  # not one of them
        }
    )
    (one,) = foretold.storms(RECORD, SEEN, lives)
    assert one["rows"][-1][2][2:] == [100, 200, 0, 30, 4000]
    assert one["rows"][0][2][2:] == [100, 0, 0, 0, 0]


def test_a_record_that_was_cut_off_is_told_as_far_as_it_goes(tmp_path, capsys):
    units = {"columns": ["number", "owner", "type", "health"]}
    shots = [
        {"tick": tick, "units": {**units, "rows": [[nr, *unit] for nr, unit in seen.items()]}}
        for tick, seen in SEEN
    ]
    for name, rows in (("match_1.jsonl.gz", RECORD), ("match_1.snapshots-1.jsonl.gz", shots)):
        blocks = [gzip.compress((json.dumps(row) + "\n").encode()) for row in rows]
        (tmp_path / name).write_bytes(b"".join(blocks) + blocks[0][:30])
    foretold.main([str(tmp_path / "match_1.jsonl.gz")])
    said = capsys.readouterr().out
    assert "Sturm ab Takt 100 mit 3 Mann" in said and "wins nach 40 Takten" in said
    assert "0/?" in said


@pytest.mark.parametrize("record", [[], RECORD[1:]])
def test_without_a_forecast_there_is_nothing_to_hold_against(record):
    assert foretold.storms(record, SEEN) == []
