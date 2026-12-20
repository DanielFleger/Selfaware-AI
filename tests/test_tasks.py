# -*- coding: utf-8 -*-
"""Task catalogue for targeted tests (#367)."""

import json

import pytest

from selfaware.learning import task_catalogue as T


def test_catalogue_loads_with_the_four_tasks():
    ts = T.load_tasks()
    assert set(ts) == {"food_max", "seasoning", "lord_kill", "defend"}
    assert ts["food_max"].duration_ticks == 30000  # Daniel 26.11.: "kp 30k takte zeit"
    s = ts["seasoning"].score
    assert (s["metric"], s["goal"]) == ("apples_delivered", "max")
    assert "offiziell im Kornspeicher" in s["definition_de"]  # Daniel 29.11. 13:08


def test_game_names_come_from_the_enum_dump():
    n = T.game_names()
    assert n["BuildingType"]["BT_APPLEFARM"] == 32 and n["UnitType"]["UT_A_HARCHER"] == 74
    assert len(n["BuildingType"]) > 50 and len(n["UnitType"]) > 50


def test_seasoning_expands_to_every_plantation_and_offset():
    v = T.expand_variants(T.load_tasks()["seasoning"])
    assert len(v) == 4 + 16 + 1
    assert {"groups": 2, "offset_ticks": 1000, "plantations": 6} in v
    assert {"groups": 1, "offset_ticks": 0, "plantations": 8} in v


def _task(**over):
    d = {
        "id": "x",
        "title_de": "x",
        "source": "test",
        "start": {},
        "allowed": {},
        "duration_ticks": 100,
        "repeats": 2,
        "score": {"metric": "apples_delivered", "goal": "max"},
    }
    d.update(over)
    return d


@pytest.mark.parametrize(
    "over, wort",
    [
        ({"score": {"metric": "luck", "goal": "max"}}, "unknown metric"),
        ({"score": {"metric": "food_end", "goal": "most"}}, "goal"),
        ({"duration_ticks": 0}, "duration_ticks"),
        ({"repeats": 0}, "repeats"),
        ({"colour": "red"}, "unknown keys"),
        ({"allowed": {"buildings": ["apple_farm"]}}, "unknown buildings"),
        ({"allowed": {"units": ["UT_A_HARCHER", "horse_archer"]}}, "unknown units"),
    ],
)
def test_malformed_tasks_are_rejected(over, wort):
    with pytest.raises(T.TaskError, match=wort):
        T.parse_task(_task(**over))


def test_duplicate_ids_are_rejected(tmp_path):
    p = tmp_path / "tasks.json"
    p.write_text(json.dumps({"tasks": [_task(), _task()]}), encoding="utf-8")
    with pytest.raises(T.TaskError, match="duplicate"):
        T.load_tasks(str(p))


RUN = {
    "samples": [
        {"tick": 0, "apples": 10, "idle_farmers": 2, "food": 50},
        {"tick": 100, "apples": 40, "idle_farmers": 0, "food": 80},
        {"tick": 300, "apples": 90, "idle_farmers": 3, "food": 120},
    ],
    "events": [
        {"tick": 250, "type": "enemy_lord_dead", "enemy_gold": 340},
        {"tick": 90, "type": "own_unit_dead"},
        {"tick": 95, "type": "own_unit_dead"},
    ],
}


def test_metrics_from_a_run():
    assert T.apples_delivered(RUN) == 80
    assert T.idle_farmer_ticks(RUN) == 100 * 2 + 200 * 0
    assert T.food_end(RUN) == 120
    assert T.lord_kill_tick(RUN) == 250
    assert T.enemy_gold_at_kill(RUN) == 340
    assert T.own_losses(RUN) == 2
    assert T.own_lord_alive(RUN) == 1
    assert T.own_lord_alive(dict(RUN, events=[{"tick": 5, "type": "own_lord_dead"}])) == 0


def test_missing_field_gives_no_score():
    run = {"samples": [{"tick": 0, "apples": 1}, {"tick": 10}]}
    with pytest.raises(T.MeasurementError, match="apples"):
        T.apples_delivered(run)
    with pytest.raises(T.MeasurementError, match="no samples"):
        T.own_losses({"samples": []})


def test_summary_counts_missing_values_apart():
    s = T.summarize([10, None, 20])
    assert s == {
        "n": 2,
        "missing": 1,
        "mean": 15.0,
        "stdev": pytest.approx(7.0710678),
        "min": 10,
        "max": 20,
    }
    assert T.summarize([None])["mean"] is None


def test_ranking_follows_goal_and_puts_incomplete_variants_last():
    t = T.parse_task(_task(score={"metric": "lord_kill_tick", "goal": "min"}))
    runs = [
        {"variant": {"a": 1}, "scores": {"lord_kill_tick": 500}},
        {"variant": {"a": 1}, "scores": {"lord_kill_tick": 700}},
        {"variant": {"a": 2}, "scores": {"lord_kill_tick": 300}},
        {"variant": {"a": 2}, "scores": {"lord_kill_tick": None}},
        {"variant": {"a": 3}, "scores": {"lord_kill_tick": 800}},
    ]
    order = [r["variant"]["a"] for r in T.rank_variants(t, runs)]
    assert order == [1, 3, 2]  # min goal; variant 2 missed one kill, so it is not the best
    t2 = T.parse_task(_task())
    runs2 = [
        {"variant": {"a": 1}, "scores": {"apples_delivered": 5}},
        {"variant": {"a": 2}, "scores": {"apples_delivered": 9}},
    ]
    assert [r["variant"]["a"] for r in T.rank_variants(t2, runs2)] == [2, 1]


def test_lesson_stays_sandbox_until_a_real_game(tmp_path):
    p = str(tmp_path / "lessons.jsonl")
    T.record_lesson(
        "L1",
        "seasoning",
        "offset 1000 wins",
        "runs.jsonl: 412 vs 300 apples",
        "29.11.2026 13:00",
        "SAI",
        path=p,
    )
    assert T.lesson_status(p)["L1"]["mark"] == "sandbox"
    with pytest.raises(ValueError, match="real game"):
        T.mark_lesson("L1", "confirmed", "sandbox run 3", "x", "13:10", "SAI", path=p)
    with pytest.raises(ValueError, match="real game"):
        T.mark_lesson("L1", "confirmed", "", "x", "13:10", "SAI", path=p)
    T.mark_lesson(
        "L1",
        "confirmed",
        "Partie 2026-11-30 Team-Liga",
        "apples +20 %",
        "30.11. 20:00",
        "SAI",
        path=p,
    )
    assert T.lesson_status(p)["L1"]["mark"] == "confirmed"
    lines = open(p, encoding="utf-8").read().splitlines()
    assert (
        len(lines) == 2 and json.loads(lines[0])["mark"] == "sandbox"
    )  # history kept, nothing overwritten


def test_lesson_needs_evidence_and_unique_id(tmp_path):
    p = str(tmp_path / "lessons.jsonl")
    with pytest.raises(ValueError, match="evidence"):
        T.record_lesson("L1", "seasoning", "c", "", "t", "SAI", path=p)
    T.record_lesson("L1", "seasoning", "c", "e", "t", "SAI", path=p)
    with pytest.raises(ValueError, match="already exists"):
        T.record_lesson("L1", "seasoning", "c", "e", "t", "SAI", path=p)
