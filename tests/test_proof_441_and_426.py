"""Comprehensive tests for post-match fault detector (#441, #366, #393, #395, #421, #430)
and branch-point A/B decision replayer (#426) in `ai/proof/`.
"""

from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

from ai.eye import lives as lived
from ai.eye import scene as scenes
from ai.proof import (
    OrderProposal,
    PolicyDecision,
    compare_at_tick,
    detect_faults,
    format_comparison_json,
    format_comparison_markdown,
    format_json,
    format_markdown,
    load_recording,
)
from ai.proof.__main__ import main as cli_main
from ai.proof.recording import LOOK_BY_NAME, MAP_SIZE

HERS, FOE = 2, 3


def _spot(x: int, y: int) -> int:
    return lived.spot(x, y)


def _rle_ground(special: dict[tuple[int, int], int]) -> list[int]:
    """Build a valid 400x400 RLE ground layer with sparse special tiles."""
    size = MAP_SIZE * MAP_SIZE
    ordered = sorted((y * MAP_SIZE + x, code) for (x, y), code in special.items())
    runs: list[int] = []
    pos = 0
    for idx, code in ordered:
        if idx > pos:
            runs.extend((scenes.GROUND, idx - pos))
        runs.extend((code, 1))
        pos = idx + 1
    if pos < size:
        runs.extend((scenes.GROUND, size - pos))
    return runs


def _write_lives(path: Path, lines: list[dict], *, gz: bool = False) -> Path:
    head = {
        "lives": 1,
        "seed": 1735800000,
        "map": "Close Encounters",
        "players": [
            {"place": HERS, "team": 1, "name": "SamurAI"},
            {"place": FOE, "team": 2, "name": "Saladin"},
        ],
    }
    text = "\n".join(json.dumps(row, separators=(",", ":")) for row in (head, *lines)) + "\n"
    if gz:
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            handle.write(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


def _meaning(kind: int, state: int, reason: str = "", walks: bool = False) -> tuple[str, dict]:
    key = f"{kind}|{state}|{int(walks)}|{reason}|0"
    return key, lived.meaning(kind, state, walks, reason or None, 0)


# ---- 1. #393: Faithful 34-Assassin Stalled-Storm Repro ----


def test_393_34_assassin_stalled_storm_repro_and_no_false_positive_on_win(tmp_path: Path):
    k_storm, m_storm = _meaning(73, 101, "strike_lord", walks=True)
    k_leave, m_leave = _meaning(73, 101, "strike_leaves", walks=True)
    special = {
        **{(260, y): LOOK_BY_NAME["wall"] for y in range(112, 129)},
        **{(259, y): LOOK_BY_NAME["moat"] for y in range(112, 129)},
    }
    lines: list[dict] = [
        {
            "t": 1800,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "w": {k_storm: m_storm, k_leave: m_leave},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
                [3, 1003, FOE, 45, _spot(260, 120), 5, 5, 1000, 0],
            ],
            "n": [
                [100, 5000, FOE, 55, _spot(280, 120), 150000, 150000],
                *[
                    [200 + i, 6000 + i, FOE, 70, _spot(266, 116 + i), 12000, 12000]
                    for i in range(8)
                ],
                *[[1 + i, 100 + i, HERS, 73, _spot(120, 120), 15000, 15000] for i in range(34)],
            ],
            "s": [[1 + i, k_storm, 0, 0] for i in range(34)],
        },
        # March to staging and toward castle perimeter
        {
            "t": 2050,
            "m": [x for i in range(34) for x in (1 + i, _spot(245, 120))],
        },
        # Stall right in front of moat & wall at (257, 120) under heavy archer fire
        {
            "t": 2180,
            "m": [x for i in range(34) for x in (1 + i, _spot(257, 120))],
            "h": [x for i in range(20) for x in (1 + i, 0)],
            "d": [[1 + i, 15000, "arrow", 6000 + (i % 8), FOE, 70, 0, 1, True] for i in range(20)],
        },
        # 20 assassins die at (257, 120); remaining 14 retreat without reaching Lord at (280, 120)
        {
            "t": 2220,
            "g": [x for i in range(20) for x in (1 + i, 6000 + (i % 8))],
            "s": [[21 + i, k_leave, 0, 0] for i in range(14)],
            "m": [x for i in range(14) for x in (21 + i, _spot(230, 120))],
        },
    ]

    path = _write_lives(tmp_path / "lives_393.jsonl.gz", lines, gz=True)
    trace = load_recording(path)
    findings = detect_faults(trace, seat=HERS)
    stalls = [f for f in findings if f.category == "assault_stalled_before_lord"]
    assert len(stalls) == 1, findings
    stall = stalls[0]
    assert 2180 <= stall.tick <= 2260
    assert abs(stall.tile[0] - 257) <= 3 and abs(stall.tile[1] - 120) <= 3
    assert stall.gold_cost >= 1200.0  # 20 assassins * 60g
    assert stall.code_ref == "ai/brain/strike.py:Strikes._press"
    assert stall.details["squad_size"] == 34
    assert stall.details["units_lost"] == 20
    assert stall.details["closest_dist_to_lord"] >= 20
    assert {"archer_fire", "wall", "moat"} <= set(stall.details["blockers"])

    # Clean win control: assassins reach Lord tile and kill Lord -> no stall fault
    win_lines = [
        lines[0],
        {"t": 2050, "m": [x for i in range(34) for x in (1 + i, _spot(279, 120))]},
        {"t": 2120, "h": [100, 0], "d": [[100, 150000, "blow", 100, HERS, 73, 0, 1, True]]},
        {"t": 2121, "g": [100, 100]},
    ]
    win_trace = load_recording(_write_lives(tmp_path / "lives_win.jsonl", win_lines))
    win_stalls = [
        f
        for f in detect_faults(win_trace, seat=HERS)
        if f.category == "assault_stalled_before_lord"
    ]
    assert win_stalls == []


# ---- 2. #421 / #397: Bad Staging Under Fire & Scattered Arrival & Too-Far Staging ----


def test_421_bad_staging_under_fire_and_397_scattered_arrival(tmp_path: Path):
    k_gather, m_gather = _meaning(73, 1, "strike_gathers", walks=False)
    lines = [
        {
            "t": 1000,
            "w": {k_gather: m_gather},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
            ],
            "n": [
                [100, 5000, FOE, 70, _spot(270, 120), 12000, 12000],
                [101, 5001, FOE, 70, _spot(270, 121), 12000, 12000],
                # 8 assassins staging inside archer range at (240, 120)
                *[[1 + i, 100 + i, HERS, 73, _spot(240, 120), 15000, 15000] for i in range(8)],
                # 8 swordsmen that will trickle piecemeal across 260 ticks (#397)
                *[[20 + i, 200 + i, HERS, 75, _spot(160, 140), 20000, 20000] for i in range(8)],
            ],
            "s": [[1 + i, k_gather, 0, 0] for i in range(8)],
        },
        # Stationary staging group shot down at (240, 120)
        {
            "t": 1100,
            "h": [x for i in range(8) for x in (1 + i, 0 if i < 4 else 9000)],
            "d": [
                [1 + i, 15000 if i < 4 else 6000, "arrow", 5000, FOE, 70, 0, 1, True]
                for i in range(8)
            ],
        },
        {"t": 1110, "g": [x for i in range(4) for x in (1 + i, 5000)]},
        # Scattered arrival: units 20..27 arrive at enemy perimeter 40 ticks apart (280-tick spread!)
        {"t": 1500, "m": [20, _spot(250, 120), 21, _spot(249, 120)]},
        {"t": 1560, "m": [22, _spot(250, 120), 23, _spot(249, 120)], "g": [20, 5000, 21, 5000]},
        {"t": 1650, "m": [24, _spot(250, 120), 25, _spot(249, 120)], "g": [22, 5000, 23, 5000]},
        {"t": 1760, "m": [26, _spot(250, 120), 27, _spot(249, 120)], "g": [24, 5000]},
    ]
    trace = load_recording(_write_lives(tmp_path / "lives_421.jsonl", lines))
    staging = [f for f in detect_faults(trace, seat=HERS) if f.category == "bad_staging_under_fire"]
    subtypes = {f.details["subtype"] for f in staging}
    assert "staging_under_fire" in subtypes, staging
    assert "scattered_arrival" in subtypes, staging
    under = next(f for f in staging if f.details["subtype"] == "staging_under_fire")
    assert under.tile == (240, 120)
    assert under.code_ref == "ai/brain/strike.py:Strikes._meeting"
    assert under.gold_cost >= 240.0
    scattered = next(f for f in staging if f.details["subtype"] == "scattered_arrival")
    assert scattered.code_ref == "ai/brain/march.py:March.gathered"
    assert scattered.details["arrival_spread_ticks"] >= 200

    # Staging unnecessarily far away (95 tiles from enemy keep, zero nearby shooters)
    far_lines = [
        {
            "t": 1000,
            "w": {k_gather: m_gather},
            "N": [
                [1, 1001, HERS, 41, _spot(80, 120), 7, 7, 2000, 0],
                [2, 1002, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
            ],
            "n": [[1 + i, 100 + i, HERS, 73, _spot(185, 120), 15000, 15000] for i in range(7)],
            "s": [[1 + i, k_gather, 0, 0] for i in range(7)],
        },
        {"t": 1300, "m": [1, _spot(186, 120)]},
    ]
    far_trace = load_recording(_write_lives(tmp_path / "lives_far.jsonl", far_lines))
    far_faults = [
        f for f in detect_faults(far_trace, seat=HERS) if f.category == "bad_staging_under_fire"
    ]
    assert any(f.details.get("subtype") == "staging_too_far" for f in far_faults)


# ---- 3. #430: Fire & Plague Losses (Units, Buildings, and ucp3.log) ----


def test_430_fire_and_plague_losses_units_buildings_and_log(tmp_path: Path):
    lines = [
        {
            "t": 2000,
            "N": [
                [1, 1001, HERS, 41, _spot(100, 100), 7, 7, 2000, 0],
                [2, 1002, HERS, 19, _spot(110, 100), 4, 4, 600, 0],  # granary, no well!
                [3, 1003, HERS, 1, _spot(114, 100), 4, 4, 400, 0],  # hovel
                [4, 1004, FOE, 41, _spot(280, 100), 7, 7, 2000, 0],
            ],
            "S": [
                [2, "runs", 600, 0, 0, 0],
                [3, "runs", 400, 0, 0, 0],
            ],
            "n": [
                # 4 stationary swordsmen standing in fire at (150, 100)
                *[[1 + i, 100 + i, HERS, 75, _spot(150, 100), 20000, 20000] for i in range(4)],
                # 3 stationary archers standing in cow plague cloud at (120, 130)
                *[[10 + i, 200 + i, HERS, 22, _spot(120, 130), 10000, 10000] for i in range(3)],
            ],
        },
        {
            "t": 2040,
            "h": [
                *[x for i in range(4) for x in (1 + i, 5000)],
                *[x for i in range(3) for x in (10 + i, 9600)],
            ],
            "d": [
                *[[1 + i, 15000, "fire", 0, FOE, 0, 0, 1, True] for i in range(4)],
                *[[10 + i, 400, "unknown", 0, FOE, 0, 0, 1, False] for i in range(3)],
            ],
            "S": [[2, "burns", 200, 0, 0, 0], [3, "burns", 100, 0, 0, 0]],
            "D": [
                [2, 400, "flames", 0, FOE, 0, 0, 1, True],
                [3, 300, "flames", 0, FOE, 0, 0, 1, True],
            ],
        },
        {
            "t": 2060,
            "h": [x for i in range(3) for x in (10 + i, 9200)],
            "d": [[10 + i, 400, "unknown", 0, FOE, 0, 0, 1, False] for i in range(3)],
        },
        {
            "t": 2080,
            "h": [
                *[x for i in range(4) for x in (1 + i, 0)],
                *[x for i in range(3) for x in (10 + i, 8800)],
            ],
            "d": [
                *[[1 + i, 5000, "fire", 0, FOE, 0, 0, 1, True] for i in range(4)],
                *[[10 + i, 400, "unknown", 0, FOE, 0, 0, 1, False] for i in range(3)],
            ],
            "G": [2, 3],
        },
        {"t": 2085, "g": [x for i in range(4) for x in (1 + i, 0)]},
    ]
    log_path = tmp_path / "ucp3.log"
    log_path.write_text(
        "tick 2600 seat 2: diseased cow cloud hit idle garrison at (115, 118)\n",
        encoding="utf-8",
    )
    trace = load_recording(_write_lives(tmp_path / "lives_430.jsonl", lines), log_path=log_path)
    fp = [f for f in detect_faults(trace, seat=HERS) if f.category == "fire_or_plague_losses"]
    hazards = {f.details["hazard"] for f in fp}
    assert {"fire", "plague", "building_fire"} <= hazards, fp
    b_fire = next(f for f in fp if f.details["hazard"] == "building_fire")
    assert b_fire.details["missing_well"] is True
    assert b_fire.gold_cost >= 350.0  # granary 250 + hovel 110


# ---- 4. Idle Treasury & Workers (lives + eye.json) ----


def test_idle_treasury_and_workers_in_lives_and_eye_json(tmp_path: Path):
    k_idle, m_idle = _meaning(1, 8, "", walks=False)
    lines = [
        {
            "t": 1000,
            "w": {k_idle: m_idle},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 100), 7, 7, 2000, 0],
                [2, 1002, FOE, 41, _spot(280, 100), 7, 7, 2000, 0],
            ],
            "n": [[1 + i, 100 + i, HERS, 1, _spot(103, 110), 1000, 1000] for i in range(6)],
            "s": [[1 + i, k_idle, 0, 0] for i in range(6)],
            "p": {str(HERS): {"g15": 2600, "population": 20, "housing": 24}},
        },
        {"t": 1600, "p": {str(HERS): {"g15": 3400, "population": 24, "housing": 24}}},
        {"t": 2200, "p": {str(HERS): {"g15": 4100, "population": 24, "housing": 24}}},
    ]
    trace = load_recording(_write_lives(tmp_path / "lives_idle.jsonl", lines))
    idle = [f for f in detect_faults(trace, seat=HERS) if f.category == "idle_treasury_and_workers"]
    assert len(idle) == 1
    assert idle[0].details["peak_gold"] == 4100
    assert idle[0].details["free_peasants"] == 6
    assert set(idle[0].details["missing"]) == {"weapon workshops", "towers", "siege"}
    assert idle[0].code_ref == "ai/brain/economy.py:next_build"

    # Also test single-tick eye.json snapshot
    eye = {
        "tick": 3200,
        "map": "Green Haven",
        "players": [
            {
                "slot": HERS,
                "team": 1,
                "current_ai": 16,
                "ai_type": 0,
                "population": 30,
                "housing": 32,
                "army": 4,
                "popularity": 8000,
                "tax_level": 4,
                "rations": 2,
                "fear_level": 0,
                "goods": [0] * 14 + [2800] + [0] * 9,
            },
            {
                "slot": FOE,
                "team": 2,
                "current_ai": 4,
                "ai_type": 5,
                "population": 40,
                "housing": 48,
                "army": 35,
                "popularity": 7500,
                "tax_level": 4,
                "rations": 2,
                "fear_level": 0,
                "goods": [0] * 14 + [900] + [0] * 9,
            },
        ],
        "units": {f"{HERS}:1": 6, f"{FOE}:75": 25},
        "buildings": {f"{HERS}:41": 1, f"{FOE}:41": 1},
    }
    eye_path = tmp_path / "eye.json"
    eye_path.write_text(json.dumps(eye), encoding="utf-8")
    eye_trace = load_recording(eye_path)
    eye_idle = [
        f for f in detect_faults(eye_trace, seat=HERS) if f.category == "idle_treasury_and_workers"
    ]
    assert len(eye_idle) == 1
    assert eye_idle[0].details["peak_gold"] == 2800

    # Healthy low-treasury active economy should NOT trigger idle_treasury_and_workers
    healthy_lines = [
        {
            "t": 1000,
            "N": [
                [1, 1001, HERS, 41, _spot(100, 100), 7, 7, 2000, 0],
                [2, 1002, HERS, 12, _spot(110, 100), 4, 4, 400, 0],  # fletcher
                [3, 1003, HERS, 76, _spot(115, 100), 5, 5, 1200, 0],  # tower
                [4, 1004, FOE, 41, _spot(280, 100), 7, 7, 2000, 0],
            ],
            "p": {str(HERS): {"g15": 450, "population": 20, "housing": 24}},
        },
        {"t": 2200, "p": {str(HERS): {"g15": 600}}},
    ]
    h_trace = load_recording(_write_lives(tmp_path / "lives_healthy.jsonl", healthy_lines))
    assert not any(
        f.category == "idle_treasury_and_workers" for f in detect_faults(h_trace, seat=HERS)
    )


# ---- 5. #395: Stockpile Not Relocated + Beer/Wheat Eco + Unprioritized Recruit Buildings ----


def test_395_stockpile_beer_eco_and_recruit_priority_repro(tmp_path: Path):
    special = {
        (140, 100): LOOK_BY_NAME["stone"],
        (142, 100): LOOK_BY_NAME["iron"],
    }
    lines = [
        {
            "t": 400,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "T": [[1, 9001, 0, _spot(144, 100)]],
            "N": [
                [1, 1001, HERS, 41, _spot(100, 100), 7, 7, 2000, 0],
                [2, 1002, HERS, 10, _spot(104, 100), 5, 5, 1000, 0],  # stockpile left at keep!
                [3, 1003, HERS, 31, _spot(112, 100), 4, 4, 300, 0],  # hop farm
                [4, 1004, HERS, 30, _spot(116, 100), 4, 4, 300, 0],  # wheat farm
                [5, 1005, HERS, 18, _spot(120, 100), 4, 4, 400, 0],  # brewery
                [6, 1006, HERS, 26, _spot(108, 105), 5, 5, 400, 0],  # market
                # Enemy castle with untouched barracks & merc post + 4 low-prio houses razed
                [10, 2010, FOE, 41, _spot(280, 100), 7, 7, 2000, 0],
                [11, 2011, FOE, 9, _spot(270, 100), 5, 5, 800, 0],  # barracks (untouched!)
                [12, 2012, FOE, 8, _spot(270, 106), 5, 5, 600, 0],  # merc post (untouched!)
                [13, 2013, FOE, 1, _spot(265, 100), 4, 4, 300, 0],  # hovel
                [14, 2014, FOE, 3, _spot(265, 105), 3, 3, 300, 0],  # woodcutter
                [15, 2015, FOE, 32, _spot(260, 100), 5, 5, 300, 0],  # apple farm
                [16, 2016, FOE, 7, _spot(260, 106), 3, 3, 300, 0],  # hunter
            ],
            "p": {str(HERS): {"g14": 0, "g15": 1000}},
        },
        # Bought 5 ale at market despite building hops + wheat + brewery!
        {"t": 800, "p": {str(HERS): {"g14": 5, "g15": 900}}},
        # Raiders raze 4 low-priority enemy buildings while ignoring Barracks & Merc Post nearby
        {
            "t": 2000,
            "D": [
                [13, 300, "hewn", 0, HERS, 73, 0, 1, True],
                [14, 300, "hewn", 0, HERS, 73, 0, 1, True],
                [15, 300, "hewn", 0, HERS, 73, 0, 1, True],
                [16, 300, "hewn", 0, HERS, 73, 0, 1, True],
            ],
        },
        {"t": 2001, "G": [13, 14, 15, 16]},
    ]
    trace = load_recording(_write_lives(tmp_path / "lives_395.jsonl", lines))
    eco = [f for f in detect_faults(trace, seat=HERS) if f.category == "stockpile_or_eco_mistake"]
    subtypes = {f.details["subtype"] for f in eco}
    assert {
        "stockpile_far_from_deposits",
        "redundant_ale_wheat_chain",
        "ignored_enemy_recruitment_buildings",
    } <= subtypes, eco


# ---- 6. Army Cap / Merc-Only Trap ----


def test_army_cap_and_merc_only_trap(tmp_path: Path):
    lines = [
        {
            "t": 500,
            "N": [
                [1, 1001, HERS, 41, _spot(100, 100), 7, 7, 2000, 0],
                [2, 1002, HERS, 9, _spot(108, 100), 5, 5, 800, 0],  # Barracks standing!
                [3, 1003, HERS, 11, _spot(114, 100), 4, 4, 600, 0],  # Armoury standing!
                [4, 1004, HERS, 8, _spot(108, 108), 5, 5, 600, 0],  # Mercenary Post
                [5, 1005, FOE, 41, _spot(280, 100), 7, 7, 2000, 0],
            ],
            "p": {str(HERS): {"g15": 3200, "g18": 12}},  # 12 crossbows sitting unused in Armoury!
        },
        # 12 mercenaries recruited, zero European Barracks troops
        {
            "t": 900,
            "n": [[1 + i, 100 + i, HERS, 75, _spot(110, 105), 20000, 20000] for i in range(12)],
            "p": {str(HERS): {"g15": 2400}},
        },
        # Then recruitment stalls completely for 1500 ticks despite 3500g idle treasury
        {"t": 2500, "p": {str(HERS): {"g15": 3500}}},
    ]
    trace = load_recording(_write_lives(tmp_path / "lives_merc.jsonl", lines))
    traps = [
        f for f in detect_faults(trace, seat=HERS) if f.category == "army_cap_or_merc_only_trap"
    ]
    subtypes = {f.details["subtype"] for f in traps}
    assert {"merc_only_trap", "stalled_recruitment"} <= subtypes, traps
    merc = next(f for f in traps if f.details["subtype"] == "merc_only_trap")
    assert merc.code_ref == "ai/brain/host.py:mix"
    assert merc.details["unused_weapons_gold"] > 0


# ---- 7. #414 / #419: Unanswered Siege / Fortress ----


def test_414_419_unanswered_siege_or_fortress(tmp_path: Path):
    special = {
        **{(262, y): LOOK_BY_NAME["wall"] for y in range(110, 130)},
        **{(260, y): LOOK_BY_NAME["moat"] for y in range(110, 130)},
    }
    lines = [
        {
            "t": 1000,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
                [3, 1003, FOE, 77, _spot(266, 118), 6, 6, 1800, 0],  # Square tower
                [4, 1004, FOE, 45, _spot(262, 120), 5, 5, 1000, 0],  # Gatehouse
            ],
            "n": [
                # Wave 1: 6 Arab swordsmen thrown at fortress
                *[[1 + i, 100 + i, HERS, 75, _spot(255, 120), 20000, 20000] for i in range(6)],
            ],
        },
        {"t": 1200, "g": [x for i in range(6) for x in (1 + i, 0)]},
        # Wave 2: 6 more swordsmen thrown 600 ticks later, still zero siege / sappers
        {
            "t": 1800,
            "n": [[10 + i, 200 + i, HERS, 75, _spot(256, 121), 20000, 20000] for i in range(6)],
        },
        {"t": 2000, "g": [x for i in range(6) for x in (10 + i, 0)]},
    ]
    trace = load_recording(_write_lives(tmp_path / "lives_fortress.jsonl", lines))
    fort = [
        f for f in detect_faults(trace, seat=HERS) if f.category == "unanswered_siege_or_fortress"
    ]
    assert len(fort) == 1
    assert fort[0].details["melee_lost"] == 12
    assert fort[0].details["waves"] == 2
    assert fort[0].gold_cost == 12 * 80.0
    assert fort[0].code_ref == "ai/brain/sappers.py:opening"


# ---- 8. #426 / foretold.py: Forecast vs Outcome Mismatch ----


def test_426_forecast_vs_outcome_mismatch_via_foretold_and_match_record(tmp_path: Path):
    match_path = tmp_path / "match_20270102T120000Z_vanilla_abcd1234.jsonl.gz"
    snap_path = tmp_path / "match_20270102T120000Z_vanilla_abcd1234.snapshots-1.jsonl.gz"

    course = [
        [0, 20, 150000, 0, 0, 0, 0, 0],
        [40, 19, 80000, 15000, 0, 0, 0, 0],
        [80, 18, 0, 30000, 0, 0, 0, 0],
    ]
    record_rows = [
        {
            "kind": "header",
            "format": 1,
            "language": "en",
            "map": "Close Encounters",
            "seed": 1735800001,
            "seat": HERS,
            "tick": 0,
            "places": [
                {"place": HERS, "team": 1, "current_ai": 16},
                {"place": FOE, "team": 2, "current_ai": 6},
            ],
        },
        {
            "kind": "event",
            "tick": 1000,
            "name": "storm_foretold",
            "units": list(range(1, 21)),
            "lord": 99,
            "against": FOE,
            "chance": 0.92,
            "fall": 2.0,  # Predicted 90% survival (2/20 fall)
            "ticks": 80,
            "health": 150000,
            "course": course,
        },
        {"kind": "event", "tick": 1080, "name": "storm_fails"},
        {
            "kind": "event",
            "tick": 1400,
            "name": "raid_sent",
            "against": FOE,
            "units": list(range(40, 50)),  # 10 slaves
            "lost": 1.0,  # Predicted 90% survival
            "gold": 400,
            "ticks": 100,
            "gather": [240, 130],
        },
    ]

    cols = ["number", "owner", "type", "x", "y", "health", "state"]
    bcols = ["number", "owner", "type", "x", "y", "health", "fire"]
    snap_rows = [
        {
            "kind": "snapshot",
            "tick": 990,
            "all_knowing": True,
            "units": {
                "columns": cols,
                "rows": [
                    [99, FOE, 55, 280, 120, 150000, 1],
                    *[[nr, HERS, 73, 250, 120, 15000, 101] for nr in range(1, 21)],
                    *[[nr, HERS, 71, 240, 130, 6000, 101] for nr in range(40, 50)],
                ],
            },
            "buildings": {
                "columns": bcols,
                "rows": [
                    [1, HERS, 41, 100, 120, 2000, 0],
                    [2, FOE, 41, 280, 120, 2000, 0],
                ],
            },
        },
        {
            "kind": "snapshot",
            "tick": 1080,
            "all_knowing": True,
            "units": {
                "columns": cols,
                "rows": [
                    [99, FOE, 55, 280, 120, 145000, 1],
                    # Only 5 of 20 assassins survived (75% actual losses!)
                    *[[nr, HERS, 73, 260, 120, 8000, 101] for nr in range(1, 6)],
                    *[[nr, HERS, 71, 240, 130, 6000, 101] for nr in range(40, 50)],
                ],
            },
            "buildings": {
                "columns": bcols,
                "rows": [
                    [1, HERS, 41, 100, 120, 2000, 0],
                    [2, FOE, 41, 280, 120, 2000, 0],
                ],
            },
        },
        {
            "kind": "snapshot",
            "tick": 1520,
            "all_knowing": True,
            "units": {
                "columns": cols,
                "rows": [
                    [99, FOE, 55, 280, 120, 145000, 1],
                    *[[nr, HERS, 73, 260, 120, 8000, 101] for nr in range(1, 6)],
                    # Only 2 of 10 slaves survived (80% actual losses!)
                    *[[nr, HERS, 71, 265, 130, 3000, 101] for nr in range(40, 42)],
                ],
            },
            "buildings": {
                "columns": bcols,
                "rows": [
                    [1, HERS, 41, 100, 120, 2000, 0],
                    [2, FOE, 41, 280, 120, 2000, 0],
                ],
            },
        },
    ]

    with gzip.open(match_path, "wt", encoding="ascii") as handle:
        for row in record_rows:
            handle.write(json.dumps(row) + "\n")
    with gzip.open(snap_path, "wt", encoding="ascii") as handle:
        for row in snap_rows:
            handle.write(json.dumps(row) + "\n")

    trace = load_recording(match_path)
    findings = detect_faults(trace, seat=HERS)
    mismatches = [f for f in findings if f.category == "forecast_vs_outcome_mismatch"]
    assert len(mismatches) == 2, mismatches
    storm_mm = next(f for f in mismatches if f.details["source"] == "storm_foretold")
    assert storm_mm.details["predicted_survival"] >= 0.80
    assert storm_mm.details["actual_loss_rate"] >= 0.70
    assert storm_mm.gold_cost == 13.0 * 60.0  # (15 actual - 2 predicted) * 60g
    assert storm_mm.code_ref == "ai/brain/storm.py:Storm._played"
    raid_mm = next(f for f in mismatches if f.details["source"] == "raid_sent")
    assert raid_mm.code_ref == "ai/brain/raid.py:Fear.losses"
    assert raid_mm.details["actual_lost"] == 8

    # Verify descending gold-cost ranking and Markdown + JSON report exporters (#366)
    costs = [f.gold_cost for f in findings]
    assert costs == sorted(costs, reverse=True)
    md = format_markdown(findings, trace, seat=HERS)
    assert "# Post-Match Fault Report (#441)" in md
    assert "`forecast_vs_outcome_mismatch`" in md
    parsed_json = json.loads(format_json(findings, trace, seat=HERS))
    assert parsed_json["meta"]["finding_count"] == len(findings)
    assert parsed_json["findings"][0]["gold_cost"] == findings[0].gold_cost


# ---- 9. #426: Branch-Point A/B Replayer at Exact Tick T ----


def test_426_branch_point_ab_replayer_builtin_custom_and_recorded(tmp_path: Path):
    k_gather, m_gather = _meaning(73, 1, "strike_gathers", walks=False)
    special = {
        **{(262, y): LOOK_BY_NAME["wall"] for y in range(110, 130)},
        **{(260, y): LOOK_BY_NAME["moat"] for y in range(110, 130)},
    }
    lines = [
        {
            "t": 2000,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "w": {k_gather: m_gather},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, HERS, 9, _spot(108, 120), 5, 5, 800, 0],  # Standing Barracks
                [3, 1003, HERS, 11, _spot(114, 120), 4, 4, 600, 0],  # Standing Armoury
                [10, 2010, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
                [11, 2011, FOE, 77, _spot(266, 118), 6, 6, 1800, 0],  # Square tower
                [12, 2012, FOE, 9, _spot(270, 126), 5, 5, 800, 0],  # Enemy barracks
            ],
            "n": [
                [100, 5000, FOE, 55, _spot(280, 120), 150000, 150000],
                *[
                    [110 + i, 5100 + i, FOE, 70, _spot(268, 115 + i), 12000, 12000]
                    for i in range(10)
                ],
                *[[1 + i, 100 + i, HERS, 73, _spot(245, 120), 15000, 15000] for i in range(16)],
            ],
            "s": [[1 + i, k_gather, 0, 0] for i in range(16)],
            "p": {str(HERS): {"g15": 1800, "population": 40, "housing": 48}},
        }
    ]
    rec_path = _write_lives(tmp_path / "lives_426.jsonl", lines)

    # Built-in preset comparison: legacy merc rush vs combined-arms siege
    comp = compare_at_tick(
        rec_path,
        2000,
        "baseline_merc_rush",
        "combined_arms_siege",
        seat=HERS,
    )
    assert comp.tick == 2000
    assert comp.seat == HERS
    assert comp.old_decision.staging_shooters_in_range > 0
    assert comp.new_decision.staging_shooters_in_range == 0
    assert comp.loss_gold_delta < 0  # NEW loses significantly less gold than OLD
    assert comp.net_gold_delta > 0  # NEW achieves better net gold effect
    assert len(comp.new_decision.siege_orders) >= 2  # moat sappers + catapult breach
    assert comp.order_diff["barracks_vs_merc"]["new_barracks"] > 0
    assert comp.order_diff["barracks_vs_merc"]["old_barracks"] == 0

    md = format_comparison_markdown(comp)
    assert "# Branch-Point A/B Comparison at Tick 2000 (#426)" in md
    assert "`predicted_losses_gold`" in md
    cmp_json = json.loads(format_comparison_json(comp))
    assert cmp_json["net_gold_delta"] == comp.net_gold_delta

    # Compare "recorded" vs dynamic module:callable spec
    comp_rec = compare_at_tick(
        rec_path,
        2000,
        "recorded",
        "ai.proof.variant:combined_arms_siege_policy",
        seat=HERS,
    )
    assert comp_rec.old_decision.policy_name == "recorded"
    assert comp_rec.old_decision.staging_tile == (245, 120)
    assert comp_rec.old_decision.staging_shooters_in_range > 0
    assert comp_rec.new_decision.staging_shooters_in_range == 0

    # Custom Python callables receive the exact same tick T snapshot
    seen_ticks: list[int] = []

    def custom_old(snap):
        seen_ticks.append(snap.tick)
        return {
            "orders": [
                {
                    "verb": "attack",
                    "units": [1, 2, 3, 4],
                    "target_seat": FOE,
                    "reason": "strike_lord",
                }
            ],
            "chosen_targets": ["lord_direct"],
            "predicted_losses_units": 3.5,
            "predicted_losses_gold": 210.0,
            "predicted_damage_gold": 50.0,
            "predicted_survival_rate": 0.125,
        }

    def custom_new(snap):
        seen_ticks.append(snap.tick)
        return PolicyDecision(
            policy_name="siege_first",
            tick=snap.tick,
            seat=snap.seat,
            orders=(OrderProposal(verb="raze", units=(1, 2, 3, 4), target_building=12),),
            siege_orders=(OrderProposal(verb="siege", unit_type=39, count=2, target_seat=FOE),),
            chosen_targets=("enemy_barracks", "fortress_walls"),
            predicted_losses_units=0.5,
            predicted_losses_gold=30.0,
            predicted_damage_gold=540.0,
            predicted_survival_rate=0.875,
        )

    custom_cmp = compare_at_tick(rec_path, 2000, custom_old, custom_new, seat=HERS)
    assert seen_ticks == [2000, 2000]
    assert custom_cmp.loss_gold_delta == -180.0
    assert custom_cmp.net_gold_delta == 670.0


# ---- 10. CLI Smoke Tests (faults & compare, Markdown & JSON) ----


def test_cli_faults_and_compare_subcommands(tmp_path: Path, capsys):
    lines = [
        {
            "t": 1000,
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
            ],
            "n": [[1 + i, 100 + i, HERS, 1, _spot(103, 125), 1000, 1000] for i in range(6)],
            "p": {str(HERS): {"g15": 3000, "population": 20, "housing": 24}},
        },
        {"t": 1800, "p": {str(HERS): {"g15": 3600}}},
    ]
    path = _write_lives(tmp_path / "lives_cli.jsonl", lines)

    rc = cli_main(["faults", str(path), "--seat", str(HERS), "--top", "5", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["meta"]["seat"] == HERS
    assert any(f["category"] == "idle_treasury_and_workers" for f in payload["findings"])

    rc = cli_main(
        [
            "compare",
            str(path),
            "--tick",
            "1000",
            "--old",
            "baseline_merc_rush",
            "--new",
            "economy_aware",
            "--seat",
            str(HERS),
            "--json",
        ]
    )
    assert rc == 0
    cmp_out = json.loads(capsys.readouterr().out)
    assert cmp_out["tick"] == 1000
    assert cmp_out["new"]["recruitment_units"] > 0


# ---- 11. Performance Benchmark: < 0.5s on a 5,000-frame synthetic trace ----


def test_performance_5000_frame_synthetic_trace_under_half_second(tmp_path: Path):
    k_walk, m_walk = _meaning(73, 101, "strike_lord", walks=True)
    special = {
        **{(260, y): LOOK_BY_NAME["wall"] for y in range(110, 130)},
        (140, 100): LOOK_BY_NAME["stone"],
        (145, 100): LOOK_BY_NAME["iron"],
    }
    lines: list[dict] = [
        {
            "t": 1,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "w": {k_walk: m_walk},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, HERS, 10, _spot(105, 120), 5, 5, 1000, 0],
                [3, 1003, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
                [4, 1004, FOE, 77, _spot(265, 120), 6, 6, 1800, 0],
            ],
            "n": [
                [200, 9000, FOE, 55, _spot(280, 120), 150000, 150000],
                *[
                    [210 + i, 9100 + i, FOE, 70, _spot(266, 115 + i), 12000, 12000]
                    for i in range(10)
                ],
                *[
                    [1 + i, 100 + i, HERS, 73, _spot(120 + (i % 10), 120), 15000, 15000]
                    for i in range(30)
                ],
                *[[50 + i, 500 + i, HERS, 1, _spot(103, 125), 1000, 1000] for i in range(6)],
            ],
            "s": [[1 + i, k_walk, 0, 0] for i in range(30)],
            "p": {str(HERS): {"g15": 1800, "population": 36, "housing": 40}},
        }
    ]
    for frame in range(2, 5001):
        row: dict = {"t": frame}
        # Move 2 units per frame (10,000 movement events across 5,000 frames)
        u_idx = frame % 30
        x = min(255, 120 + (frame // 35))
        row["m"] = [1 + u_idx, _spot(x, 120 + (u_idx % 5))]
        if frame % 100 == 0:
            row["p"] = {str(HERS): {"g15": 1800 + (frame // 5)}}
        if frame % 500 == 0:
            row["d"] = [[1 + u_idx, 1500, "arrow", 9100, FOE, 70, 0, 1, True]]
            row["h"] = [1 + u_idx, max(1000, 15000 - (frame // 500) * 1500)]
        lines.append(row)

    path = _write_lives(tmp_path / "lives_5000.jsonl", lines)

    t0 = time.perf_counter()
    trace = load_recording(path)
    findings = detect_faults(trace, seat=HERS)
    elapsed = time.perf_counter() - t0

    assert trace.last_tick == 5000
    assert len(findings) >= 1
    assert elapsed < 0.5, f"5,000-frame scan took {elapsed:.3f}s (limit: 0.500s)"
