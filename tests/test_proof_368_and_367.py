"""Comprehensive tests for Bau-Zähler (#368) and Task-Score Benchmark Evaluator (#367) in `ai/proof/`."""

from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

from ai.eye import lives as lived
from ai.eye import scene as scenes
from ai.proof import (
    REFUSAL_REASONS,
    RESOURCE_KINDS,
    TASK_NAMES,
    analyze_build_attempts,
    format_builds_json,
    format_builds_markdown,
    format_tasks_json,
    format_tasks_markdown,
    load_recording,
    score_tasks,
)
from ai.proof.__main__ import main as cli_main
from ai.proof.recording import LOOK_BY_NAME, MAP_SIZE

HERS, FOE = 2, 3


def _spot(x: int, y: int) -> int:
    return lived.spot(x, y)


def _rle_ground(special: dict[tuple[int, int], int]) -> list[int]:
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
        "seed": 1735800441,
        "map": "Close Encounters",
        "players": [
            {"place": HERS, "team": 1, "name": "SamurAI", "current_ai": 16, "ai_type": 0},
            {"place": FOE, "team": 2, "name": "Saladin", "current_ai": 6, "ai_type": 7},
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


# ==============================================================================
# PART 1: #368 — Bau-Zähler (Build-Refusal Diagnostic Counter)
# ==============================================================================


def test_368_farm_26_6412_tick_refusal_repro_with_gegenprobe(tmp_path: Path):
    """Faithful 40-farm repro: Farm 26 at (190, 310) rejected 6,412 ticks by walking farmer."""
    # Lives recording:
    # - Keep + Granary + Farm 1 stand from tick 100
    # - Apple farmer (kind 13) stands on (194, 315) inside Farm 26's 10x10 footprint (190..199, 310..319)
    #   from tick 1000 until tick 7411; steps clear to (210, 315) at tick 7412.
    # - A chicken (kind 62) stands on Farm 27's footprint (202, 310) at tick 1000 — per OpenSHC
    #   isBuildingPlacementAllowedAtTile, chickens do NOT block human/held placement!
    # - Farm 26 finally appears at (190, 310) at tick 7413; Farm 27 appears at (202, 310) at tick 1002.
    lives_lines = [
        {
            "t": 100,
            "N": [
                [1, 1001, HERS, 41, _spot(175, 345), 7, 7, 2000, 0],
                [2, 1002, HERS, 19, _spot(190, 336), 4, 4, 600, 0],
            ],
            "p": {str(HERS): {"g2": 500, "g15": 2000, "population": 30, "housing": 34}},
        },
        {
            "t": 1000,
            "n": [
                [10, 5010, HERS, 13, _spot(194, 315), 1000, 1000],  # Apple farmer blocking Farm 26
                [11, 5011, 0, 62, _spot(205, 314), 500, 500],  # Chicken on Farm 27 (non-blocking!)
            ],
        },
        {
            "t": 1002,
            "N": [[3, 1003, HERS, 32, _spot(202, 310), 10, 10, 300, 0]],  # Farm 27 succeeds!
        },
        {
            "t": 7412,
            "m": [10, _spot(210, 315)],  # Farmer leaves Farm 26 footprint
        },
        {
            "t": 7413,
            "N": [[4, 1004, HERS, 32, _spot(190, 310), 10, 10, 300, 0]],  # Farm 26 finally stands!
        },
    ]
    lives_path = _write_lives(tmp_path / "lives_40farm.jsonl", lives_lines)

    # Companion ucp3.log: 1 attempt for Farm 27 + 6,412 rejected ticks + 1 final accepted tick for Farm 26
    log_lines = [
        f"Spieler {HERS} BAUE Tick 1001: Mapper 72 bei (202,310), Groesse 10, Drehung 0 - abgesetzt=true"
    ]
    log_lines.extend(
        f"Spieler {HERS} BAUE Tick {t}: Mapper 72 bei (190,310), Groesse 10, Drehung 0 - abgesetzt=true"
        for t in range(1000, 7413)
    )
    log_path = tmp_path / "ucp3.log"
    log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    t0 = time.perf_counter()
    report = analyze_build_attempts(lives_path, log_path=log_path, seat=HERS)
    elapsed = time.perf_counter() - t0

    assert elapsed < 0.8, f"6,412-tick Gegenprobe took {elapsed:.3f}s"
    assert report.total_attempts == 6414
    assert report.accepted_count == 2  # Farm 27 (tick 1001) + Farm 26 final retry (tick 7412)
    assert report.rejected_count == 6412
    assert report.reason_counts["occupied_by_unit"] == 6412
    assert report.reason_counts["accepted"] == 2
    assert report.cross_check["accounting_balanced"] is True
    assert report.cross_check["sum_of_branches"] == 6414
    assert report.cross_check["reclassified_by_crosscheck"] == 6412

    # Hotspot #1 must be Farm 26 at (190, 310)
    top_spot = report.by_seat_building_tile[0]
    assert top_spot.seat == HERS
    assert top_spot.building_kind == "BT_APPLEFARM"
    assert top_spot.tile == (190, 310)
    assert top_spot.rejected == 6412
    assert top_spot.accepted == 1
    assert top_spot.tick_span == 6412
    assert top_spot.dominant_refusal == "occupied_by_unit"

    streak = report.cross_check["longest_rejection_streak"]
    assert streak is not None
    assert streak["building_kind"] == "BT_APPLEFARM"
    assert streak["tile"] == [190, 310]
    assert streak["rejected_attempts"] == 6412
    assert streak["tick_span"] == 6411
    assert streak["dominant_reason"] == "occupied_by_unit"

    # Chicken exemption verified: Farm 27 at (202, 310) was accepted cleanly
    farm27 = next(row for row in report.by_seat_building_tile if row.tile == (202, 310))
    assert farm27.accepted == 1 and farm27.rejected == 0


def test_368_all_ten_refusal_branches_and_all_five_resources(tmp_path: Path):
    """Verify decomposition across all 10 refusal branches, all 5 resources, and multiple seats."""
    # Mix ucp3.log lines + match JSONL records + snapshot Gegenprobe
    log_text = "\n".join(
        [
            # 1. accepted (confirmed in console)
            "Spieler 2 BAUE Tick 200: Mapper 51 bei (105,105), Groesse 3, Drehung 0 - abgesetzt=true",
            "Spieler 2 Takt 205: Holzfällerhütte steht (bestätigt, Befehl war bei Takt 200).",
            # 2. terrain_blocked via PLATZ OpenSHC BRE_UNKNOWN_22 (farm not fertile)
            "Spieler 2 Tick 210 PLATZ (140,140) Mapper 72 Groesse 10: geht nicht (Fehler 1, Grund 22)",
            # 3. enemy_too_close via PLATZ OpenSHC BRE_UNKNOWN_17
            "Spieler 2 Tick 220 PLATZ (240,120) Mapper 112 Groesse 5: geht nicht (Fehler 1, Grund 17)",
            # 4. occupied_by_unit via BAUE error detail
            "Spieler 2 BAUE Tick 230: Mapper 77 bei (112,112), Groesse 5, Drehung 0 - abgesetzt=false - Einheit auf Bauplatz",
            # 5. occupied_by_building via BAUE error detail
            "Spieler 2 BAUE Tick 240: Mapper 54 bei (110,110), Groesse 4, Drehung 0 - abgesetzt=false - Gebaeude belegt",
            # 6. no_free_place via PLATZSUCHE 0 frei (plus a non-empty search that should NOT count as refusal)
            "Spieler 2 Tick 245 PLATZSUCHE Mapper 50 Groesse 4 um (100,100): 5 frei von 12 geprueft: (101,100) (102,100)",
            "Spieler 2 Tick 250 PLATZSUCHE Mapper 90 Groesse 4 um (150,150): 0 frei von 200 geprueft: ",
            # 7. not_stamped via ABSENDER Befehl 28 paired with BAUE
            "Spieler 2 Tick 260 ABSENDER: Eintrag 5 passt nicht - Befehl 28 nicht gestempelt",
            "Spieler 2 BAUE Tick 260: Mapper 80 bei (118,118), Groesse 4, Drehung 0 - abgesetzt=true",
            # 8. unconfirmed_timeout via BAUE queued + console "ist nicht entstanden"
            "Spieler 2 BAUE Tick 270: Mapper 113 bei (130,130), Groesse 6, Drehung 0 - abgesetzt=true",
            "Spieler 2 Takt 350: Eckiger Turm bei (130,130) ist nicht entstanden.",
            # 9. missing_resources for wood, stone, gold, iron, pitch
            "Spieler 2 BAUE Tick 280: Mapper 72 bei (120,120), Groesse 10, Drehung 0 - abgesetzt=false - Holz fehlt",
            "Spieler 2 BAUE Tick 285: Mapper 114 bei (125,125), Groesse 6, Drehung 0 - abgesetzt=false - Stein fehlt",
            "Spieler 2 BAUE Tick 290: Mapper 95 bei (128,128), Groesse 6, Drehung 0 - abgesetzt=false - Gold fehlt",
            "Spieler 2 BAUE Tick 295: Mapper 180 bei (132,132), Groesse 4, Drehung 0 - abgesetzt=false - Eisen fehlt",
            "Spieler 2 BAUE Tick 300: Mapper 99 bei (135,135), Groesse 1, Drehung 0 - abgesetzt=false - Pech fehlt",
            # 10. other (unknown refusal)
            "Spieler 2 BAUE Tick 310: Mapper 312 bei (138,138), Groesse 3, Drehung 0 - abgesetzt=false - limit",
            # Another seat (seat 3) to verify multi-player separation and --seat filtering
            "Spieler 3 BAUE Tick 320: Mapper 87 bei (270,120), Groesse 5, Drehung 0 - abgesetzt=true",
        ]
    )
    log_path = tmp_path / "ucp3.log"
    log_path.write_text(log_text + "\n", encoding="utf-8")

    # Also test match record JSONL (.jsonl.gz) with decision/outcome/order/tower_given_up
    match_path = tmp_path / "match_builds.jsonl.gz"
    match_rows = [
        {"kind": "header", "format": 1, "map": "Green Haven", "seat": 2},
        {
            "kind": "decision",
            "tick": 400,
            "wanted": "BT_FLETCHER",
            "purpose": "income",
            "place": [108, 108],
            "answer": "queued",
        },
        {
            "kind": "outcome",
            "tick": 410,
            "order_tick": 400,
            "wanted": "BT_FLETCHER",
            "place": [108, 108],
            "result": "confirmed",
        },
        {
            "kind": "decision",
            "tick": 420,
            "wanted": "BT_QUARRY",
            "purpose": "income",
            "place": [160, 160],
            "answer": "queued",
        },
        {
            "kind": "outcome",
            "tick": 520,
            "order_tick": 420,
            "wanted": "BT_QUARRY",
            "place": [160, 160],
            "result": "not_built",
        },
        {"kind": "event", "tick": 540, "name": "tower_given_up", "place": [144, 144]},
        {
            "kind": "order",
            "tick": 550,
            "verb": "wall",
            "purpose": "castle",
            "around": [140, 140],
            "to": [148, 140],
            "answer": "not_stamped",
        },
    ]
    with gzip.open(match_path, "wt", encoding="ascii") as handle:
        for row in match_rows:
            handle.write(json.dumps(row) + "\n")

    report = analyze_build_attempts(match_path, log_path=log_path)
    assert set(report.seats) == {2, 3}
    assert report.cross_check["accounting_balanced"] is True
    assert report.cross_check["place_searches"] == 2
    assert report.cross_check["empty_place_searches"] == 1

    # Every single one of the 10 canonical refusal branches is populated!
    for branch in REFUSAL_REASONS:
        assert report.reason_counts[branch] >= 1, (
            f"Branch {branch!r} missing: {report.reason_counts}"
        )

    # Every single one of the 5 resources is populated in missing_resource_counts!
    for res in RESOURCE_KINDS:
        assert report.missing_resource_counts[res] == 1, report.missing_resource_counts

    # Seat filtering isolates seat 2 cleanly
    seat2_report = analyze_build_attempts(match_path, log_path=log_path, seat=2)
    assert seat2_report.seats == (2,)
    assert seat2_report.total_attempts == report.total_attempts - 1

    # Markdown & JSON exporters
    md = format_builds_markdown(seat2_report)
    assert "# Bau-Zähler Build-Refusal Report (#368)" in md
    assert "`occupied_by_unit`" in md
    assert "`missing_resources`" in md
    parsed = json.loads(format_builds_json(seat2_report))
    assert parsed["cross_check"]["accounting_balanced"] is True
    assert sum(parsed["reason_counts"].values()) == parsed["meta"]["total_attempts"]


def test_368_crosscheck_detects_building_overlap_enemy_and_missing_resources(tmp_path: Path):
    """Gegenprobe against MatchTrace distinguishes building overlap, enemy proximity, and wood shortage."""
    lives_lines = [
        {
            "t": 500,
            "N": [
                [1, 1001, HERS, 41, _spot(100, 100), 7, 7, 2000, 0],
                [2, 1002, HERS, 1, _spot(115, 100), 4, 4, 400, 0],  # Standing Hovel at (115,100)
                [3, 1003, FOE, 41, _spot(280, 100), 7, 7, 2000, 0],
            ],
            "n": [
                [50, 5050, FOE, 75, _spot(165, 100), 20000, 20000],  # Enemy within 15t of (160,100)
            ],
            "p": {str(HERS): {"g2": 2, "g4": 0, "g15": 500}},  # Only 2 wood!
        },
        {
            "t": 600,
            "p": {str(HERS): {"g2": 50, "g4": 50, "g15": 500}},  # Now plenty of resources
        },
    ]
    trace = load_recording(_write_lives(tmp_path / "lives_gc.jsonl", lives_lines))
    trace.decisions.extend(
        [
            # Tick 510: only 2 wood -> BT_APPLEFARM needs 5 wood -> missing_resources(wood)
            {
                "kind": "decision",
                "tick": 510,
                "wanted": "BT_APPLEFARM",
                "purpose": "food",
                "place": [130, 100],
                "answer": "queued",
            },
            # Tick 610: overlaps standing Hovel at (115, 100) -> occupied_by_building
            {
                "kind": "decision",
                "tick": 610,
                "wanted": "BT_HOVEL",
                "purpose": "room",
                "place": [116, 101],
                "answer": "queued",
            },
            # Tick 620: enemy swordsman at (165, 100) within 15t of (160, 100) -> enemy_too_close
            {
                "kind": "decision",
                "tick": 620,
                "wanted": "BT_TOWER3",
                "purpose": "castle",
                "place": [158, 100],
                "answer": "queued",
            },
        ]
    )

    report = analyze_build_attempts(trace, seat=HERS)
    assert report.reason_counts["missing_resources"] == 1
    assert report.missing_resource_counts["wood"] == 1
    assert report.reason_counts["occupied_by_building"] == 1
    assert report.reason_counts["enemy_too_close"] == 1
    assert report.cross_check["reclassified_by_crosscheck"] == 3
    assert report.cross_check["accounting_balanced"] is True


# ==============================================================================
# PART 2: #367 — Task-Score Benchmark Evaluator
# ==============================================================================


def test_367_all_five_tasks_strong_all_round_match_and_determinism(tmp_path: Path):
    """Strong all-round match scores high across all 5 tasks and is 100% deterministic."""
    k_pick, m_pick = _meaning(13, 3, "", walks=False)  # PICKING_APPLES (work="works")
    k_haul, m_haul = _meaning(13, 7, "", walks=True)  # TAKING_GOODS_TO_STORE (work="hauls")
    k_tower, m_tower = _meaning(22, 1, "mans_tower", walks=False)

    # Own castle walls (44 tiles) & moat (36 tiles) around keep (100, 120)
    special = {
        **{(118, y): LOOK_BY_NAME["wall"] for y in range(100, 144)},
        **{(120, y): LOOK_BY_NAME["moat"] for y in range(102, 138)},
    }

    lines: list[dict] = [
        {
            "t": 0,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "w": {k_pick: m_pick, k_haul: m_haul, k_tower: m_tower},
            "N": [
                # Keep, Granary, Market, Armory, Barracks, Guild, Well, Gatehouse
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, HERS, 19, _spot(90, 120), 4, 4, 600, 0],
                [3, 1003, HERS, 26, _spot(96, 112), 5, 5, 400, 0],
                [4, 1004, HERS, 11, _spot(108, 112), 4, 4, 600, 0],
                [5, 1005, HERS, 9, _spot(108, 128), 5, 5, 800, 0],
                [6, 1006, HERS, 24, _spot(102, 130), 5, 5, 600, 0],
                [7, 1007, HERS, 27, _spot(105, 118), 3, 3, 300, 0],
                [8, 1008, HERS, 45, _spot(118, 120), 7, 7, 1000, 0],
                # 8 Woodcutters + 1 Quarry + 1 Iron Mine
                *[
                    [10 + i, 1100 + i, HERS, 3, _spot(70 + i * 3, 110), 3, 3, 300, 0]
                    for i in range(8)
                ],
                [18, 1118, HERS, 20, _spot(65, 125), 6, 6, 600, 0],
                [19, 1119, HERS, 5, _spot(65, 132), 4, 4, 500, 0],
                # 6 Weapon workshops (fletchers + poleturners + blacksmiths)
                *[
                    [20 + i, 1200 + i, HERS, 12 + (i % 3), _spot(90 + i * 4, 102), 4, 4, 400, 0]
                    for i in range(6)
                ],
                # 3 Heavy Towers (2 Square 77 + 1 Round 78)
                [30, 1300, HERS, 77, _spot(112, 108), 6, 6, 1800, 0],
                [31, 1301, HERS, 77, _spot(112, 122), 6, 6, 1800, 0],
                [32, 1302, HERS, 78, _spot(112, 136), 6, 6, 2000, 0],
                # Staggered Apple Farm wave 1 (3 farms close to granary)
                *[
                    [40 + i, 1400 + i, HERS, 32, _spot(78, 108 + i * 10), 10, 10, 300, 0]
                    for i in range(3)
                ],
                # Enemy castle + barracks + merc post
                [80, 2080, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
                [81, 2081, FOE, 9, _spot(270, 116), 5, 5, 800, 0],
                [82, 2082, FOE, 8, _spot(270, 124), 5, 5, 600, 0],
            ],
            "n": [
                # 6 Active Apple Farmers (first 3 born now)
                *[
                    [1 + i, 100 + i, HERS, 13, _spot(82, 110 + i * 10), 1000, 1000]
                    for i in range(3)
                ],
                # 12 Euro Archers + Crossbows manning the 3 heavy towers
                *[
                    [
                        10 + i,
                        200 + i,
                        HERS,
                        22 if i % 2 == 0 else 23,
                        _spot(114, 110 + (i // 4) * 14),
                        10000,
                        10000,
                    ]
                    for i in range(12)
                ],
                # 2 Tower Ballistas (61) + 4 Engineers (30)
                [25, 250, HERS, 61, _spot(114, 110), 10000, 10000],
                [26, 251, HERS, 61, _spot(114, 124), 10000, 10000],
                *[
                    [27 + i, 260 + i, HERS, 30, _spot(114, 110 + (i // 2) * 14), 5000, 5000]
                    for i in range(4)
                ],
                # Combined-arms offensive force: Euro Crossbows (23), Pikemen (25), Macemen (26), Swordsmen (27),
                # plus Catapults (39), Battering Ram (59), Portable Shields (60), Arab Horse Archers (74)
                *[[40 + i, 300 + i, HERS, 23, _spot(230, 115 + i), 12000, 12000] for i in range(6)],
                *[[46 + i, 306 + i, HERS, 26, _spot(232, 115 + i), 16000, 16000] for i in range(6)],
                *[[52 + i, 312 + i, HERS, 25, _spot(234, 115 + i), 20000, 20000] for i in range(4)],
                *[[56 + i, 316 + i, HERS, 74, _spot(228, 115 + i), 14000, 14000] for i in range(4)],
                [60, 320, HERS, 39, _spot(225, 118), 15000, 15000],  # Catapult
                [61, 321, HERS, 39, _spot(225, 122), 15000, 15000],  # Catapult
                [62, 322, HERS, 59, _spot(226, 120), 25000, 25000],  # Battering Ram
                [63, 323, HERS, 60, _spot(230, 120), 10000, 10000],  # Portable Shield
                # Enemy Lord + 8 defenders
                [100, 5000, FOE, 55, _spot(280, 120), 150000, 150000],
                *[
                    [101 + i, 5001 + i, FOE, 75, _spot(272, 116 + i), 20000, 20000]
                    for i in range(8)
                ],
            ],
            "s": [
                *[[1 + i, k_pick, 0, 0] for i in range(3)],
                *[[10 + i, k_tower, 0, 0] for i in range(12)],
            ],
            "p": {
                str(HERS): {
                    "g13": 10,
                    "g15": 600,
                    "population": 24,
                    "housing": 32,
                    "popularity": 9500,
                }
            },
        },
        # Staggered Apple Farm wave 2 at tick 400 (Seasoning!) + active apple deliveries
        {
            "t": 400,
            "N": [
                [43 + i, 1403 + i, HERS, 32, _spot(88, 108 + i * 10), 10, 10, 300, 0]
                for i in range(3)
            ],
            "n": [
                [4 + i, 103 + i, HERS, 13, _spot(90, 110 + i * 10), 1000, 1000] for i in range(3)
            ],
            "s": [[4 + i, k_haul, 0, 0] for i in range(3)],
            "p": {
                str(HERS): {
                    "g13": 38,
                    "g15": 450,
                    "population": 42,
                    "housing": 48,
                    "popularity": 9600,
                }
            },
        },
        # Tick 1600: Strong steady apple harvest + clean assault destroys enemy barracks, defenders, and Lord
        {
            "t": 1600,
            "p": {
                str(HERS): {
                    "g13": 68,
                    "g15": 500,
                    "population": 54,
                    "housing": 56,
                    "popularity": 9800,
                }
            },
            "D": [
                [81, 800, "stone", 320, HERS, 39, 0, 1, True],
                [82, 600, "stone", 321, HERS, 39, 0, 1, True],
            ],
            "h": [
                100,
                0,
                *[x for i in range(8) for x in (101 + i, 0)],
            ],
            "d": [
                [100, 150000, "blow", 306, HERS, 26, 0, 1, True],
                *[[101 + i, 20000, "bolt", 300 + (i % 6), HERS, 23, 0, 1, True] for i in range(8)],
            ],
        },
        {
            "t": 1605,
            "G": [81, 82],
            "g": [100, 306, *[x for i in range(8) for x in (101 + i, 300 + (i % 6))]],
            "p": {
                str(HERS): {
                    "g13": 76,
                    "g15": 420,
                    "population": 54,
                    "housing": 56,
                    "popularity": 9800,
                }
            },
        },
    ]

    path = _write_lives(tmp_path / "lives_strong.jsonl.gz", lines, gz=True)
    trace = load_recording(path)
    report1 = score_tasks(trace, seat=HERS)
    report2 = score_tasks(trace, seat=HERS)

    # Strict determinism check
    assert report1.to_dict() == report2.to_dict()
    assert tuple(t.task_id for t in report1.tasks) == TASK_NAMES
    for task in report1.tasks:
        assert 0.0 <= task.score <= 100.0
        assert task.score >= 80.0, f"Expected strong score >= 80 for {task.task_id}, got {task}"
    assert report1.composite_score >= 85.0
    assert report1.composite_grade in ("S", "A")

    # Verify Markdown & JSON export
    md = format_tasks_markdown(report1)
    assert "# Task-Score Benchmark Report (#367)" in md
    for name in TASK_NAMES:
        assert f"`{name}`" in md
    js = json.loads(format_tasks_json(report1))
    assert js["meta"]["composite_score"] == report1.composite_score
    assert set(js["scores"]) == set(TASK_NAMES)


def test_367_weak_and_degenerate_traces_score_low_per_task(tmp_path: Path):
    """Weak traces (idle farmers, hoarded gold, merc-only trap, stalled storm, no castle) score low."""
    k_rest, m_rest = _meaning(13, 1, "", walks=False)  # RESTING (work="rests")
    k_storm, m_storm = _meaning(73, 101, "strike_lord", walks=True)
    k_leave, m_leave = _meaning(73, 101, "strike_leaves", walks=True)
    special = {
        **{(260, y): LOOK_BY_NAME["wall"] for y in range(112, 129)},
        **{(259, y): LOOK_BY_NAME["moat"] for y in range(112, 129)},
    }
    lines = [
        {
            "t": 1000,
            "B": {"ground": _rle_ground(special), "height": [0, MAP_SIZE * MAP_SIZE]},
            "w": {k_rest: m_rest, k_storm: m_storm, k_leave: m_leave},
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, HERS, 32, _spot(145, 120), 10, 10, 300, 0],  # 1 far farm, NO granary!
                [3, 1003, HERS, 9, _spot(108, 120), 5, 5, 800, 0],  # Barracks unused!
                [4, 1004, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
                [5, 1005, FOE, 45, _spot(260, 120), 5, 5, 1000, 0],
            ],
            "n": [
                # 1 resting apple farmer, 6 idle peasants, 24 merc assassins (0 barracks, 0 siege)
                [90, 900, HERS, 13, _spot(145, 120), 1000, 1000],
                *[[70 + i, 700 + i, HERS, 1, _spot(102, 124), 1000, 1000] for i in range(6)],
                *[[1 + i, 100 + i, HERS, 73, _spot(120, 120), 15000, 15000] for i in range(24)],
                [100, 5000, FOE, 55, _spot(280, 120), 150000, 150000],
                *[
                    [200 + i, 6000 + i, FOE, 70, _spot(266, 116 + i), 12000, 12000]
                    for i in range(8)
                ],
            ],
            "s": [
                [90, k_rest, 0, 0],
                *[[1 + i, k_storm, 0, 0] for i in range(24)],
            ],
            "p": {
                str(HERS): {
                    "g13": 0,
                    "g15": 3500,
                    "population": 14,
                    "housing": 16,
                    "popularity": 4500,
                }
            },
        },
        # Stalled storm in front of moat/wall: 18 assassins die, zero enemy damage
        {
            "t": 1800,
            "m": [x for i in range(24) for x in (1 + i, _spot(257, 120))],
            "h": [x for i in range(18) for x in (1 + i, 0)],
            "d": [[1 + i, 15000, "arrow", 6000 + (i % 8), FOE, 70, 0, 1, True] for i in range(18)],
            "p": {
                str(HERS): {
                    "g13": 0,
                    "g15": 4200,
                    "population": 14,
                    "housing": 16,
                    "popularity": 4500,
                }
            },
        },
        {
            "t": 1840,
            "g": [x for i in range(18) for x in (1 + i, 6000 + (i % 8))],
            "s": [[19 + i, k_leave, 0, 0] for i in range(6)],
            "m": [x for i in range(6) for x in (19 + i, _spot(230, 120))],
        },
    ]

    trace = load_recording(_write_lives(tmp_path / "lives_weak.jsonl", lines))
    report = score_tasks(trace, seat=HERS)

    assert report.get("seasoning_apples").score <= 20.0
    assert report.get("eco_growth_curve").score <= 25.0
    assert report.get("castle_fortification").score <= 5.0
    assert report.get("combined_arms_and_siege").score <= 25.0
    assert report.get("assault_efficiency").score <= 25.0
    assert report.composite_score <= 20.0
    assert report.composite_grade == "F"


def test_367_eye_json_single_and_multi_frame_scoring(tmp_path: Path):
    """Task evaluator works seamlessly on compact single-tick and multi-tick `eye.json` traces."""
    # Multi-tick eye.json frames (aggregate counts only, no full lives stream)
    goods_t1 = [0] * 24
    goods_t1[12] = 15  # g13 apples
    goods_t1[14] = 500  # g15 gold

    goods_t2 = [0] * 24
    goods_t2[12] = 65  # +50 apples delivered
    goods_t2[14] = 400

    frames = [
        {
            "tick": 1000,
            "map": "Green Haven",
            "players": [
                {
                    "slot": HERS,
                    "team": 1,
                    "current_ai": 16,
                    "ai_type": 0,
                    "population": 36,
                    "housing": 40,
                    "army": 30,
                    "popularity": 9000,
                    "goods": goods_t1,
                },
                {
                    "slot": FOE,
                    "team": 2,
                    "current_ai": 6,
                    "ai_type": 7,
                    "population": 30,
                    "housing": 32,
                    "army": 20,
                    "popularity": 7000,
                    "goods": [0] * 24,
                },
            ],
            "units": {
                f"{HERS}:13": 4,  # 4 apple farmers
                f"{HERS}:23": 12,  # Euro crossbows
                f"{HERS}:26": 10,  # Euro macemen
                f"{HERS}:39": 2,  # Catapults
                f"{HERS}:61": 2,  # Tower ballistas
                f"{HERS}:30": 4,  # Engineers
                f"{FOE}:75": 15,
                f"{FOE}:55": 1,
            },
            "buildings": {
                f"{HERS}:41": 1,
                f"{HERS}:19": 1,
                f"{HERS}:32": 4,  # 4 apple farms
                f"{HERS}:3": 8,  # 8 woodcutters
                f"{HERS}:12": 4,  # 4 fletchers
                f"{HERS}:13": 2,  # 2 blacksmiths
                f"{HERS}:11": 1,  # Armory
                f"{HERS}:26": 1,  # Market
                f"{HERS}:77": 3,  # 3 square towers
                f"{HERS}:45": 1,  # Gatehouse
                f"{HERS}:90": 40,  # Walls
                f"{FOE}:41": 1,
                f"{FOE}:9": 1,
            },
        },
        {
            "tick": 2600,
            "map": "Green Haven",
            "players": [
                {
                    "slot": HERS,
                    "team": 1,
                    "current_ai": 16,
                    "ai_type": 0,
                    "population": 52,
                    "housing": 56,
                    "army": 28,
                    "popularity": 9500,
                    "goods": goods_t2,
                },
                {
                    "slot": FOE,
                    "team": 2,
                    "current_ai": 6,
                    "ai_type": 7,
                    "population": 10,
                    "housing": 16,
                    "army": 2,
                    "popularity": 5000,
                    "goods": [0] * 24,
                },
            ],
            "units": {
                f"{HERS}:13": 4,
                f"{HERS}:23": 11,
                f"{HERS}:26": 9,
                f"{HERS}:39": 2,
                f"{HERS}:61": 2,
                f"{HERS}:30": 4,
                f"{FOE}:75": 2,  # 13 enemy swordsmen killed + Lord killed!
            },
            "buildings": {
                f"{HERS}:41": 1,
                f"{HERS}:19": 1,
                f"{HERS}:32": 4,
                f"{HERS}:3": 8,
                f"{HERS}:12": 4,
                f"{HERS}:13": 2,
                f"{HERS}:11": 1,
                f"{HERS}:26": 1,
                f"{HERS}:77": 3,
                f"{HERS}:45": 1,
                f"{HERS}:90": 40,
                f"{FOE}:41": 1,  # Enemy barracks razed!
            },
        },
    ]
    eye_multi = tmp_path / "eye_multi.json"
    eye_multi.write_text(json.dumps(frames), encoding="utf-8")

    rep_multi = score_tasks(eye_multi)
    assert rep_multi.seat == HERS
    assert rep_multi.composite_score >= 75.0
    assert rep_multi.get("seasoning_apples").score >= 80.0
    assert rep_multi.get("eco_growth_curve").score >= 80.0
    assert rep_multi.get("castle_fortification").score >= 70.0
    assert rep_multi.get("combined_arms_and_siege").score >= 75.0
    assert rep_multi.get("assault_efficiency").score >= 80.0

    # Single-tick eye.json also evaluates cleanly without errors
    eye_single = tmp_path / "eye_single.json"
    eye_single.write_text(json.dumps(frames[0]), encoding="utf-8")
    rep_single = score_tasks(eye_single, seat=HERS)
    assert 0.0 <= rep_single.composite_score <= 100.0
    assert rep_single.get("assault_efficiency").metrics["estimated_from_single_snapshot"] is True


# ==============================================================================
# PART 3: CLI Smoke Tests (`builds` & `tasks`, Markdown & JSON)
# ==============================================================================


def test_cli_builds_and_tasks_subcommands(tmp_path: Path, capsys):
    # 1. `python -m ai.proof builds <log> --seat 2 --json` and Markdown
    log_path = tmp_path / "ucp3.log"
    log_path.write_text(
        "\n".join(
            [
                "Spieler 2 BAUE Tick 100: Mapper 72 bei (190,310), Groesse 10, Drehung 0 - abgesetzt=false - Einheit auf Bauplatz",
                "Spieler 2 BAUE Tick 101: Mapper 72 bei (190,310), Groesse 10, Drehung 0 - abgesetzt=true",
                "Spieler 2 Takt 105: Obstgarten steht (bestätigt, Befehl war bei Takt 101).",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    rc = cli_main(["builds", str(log_path), "--seat", "2", "--json"])
    assert rc == 0
    b_json = json.loads(capsys.readouterr().out)
    assert b_json["meta"]["total_attempts"] == 2
    assert b_json["reason_counts"]["occupied_by_unit"] == 1
    assert b_json["reason_counts"]["accepted"] == 1
    assert b_json["cross_check"]["accounting_balanced"] is True

    rc = cli_main(["builds", str(log_path), "--seat", "2"])
    assert rc == 0
    b_md = capsys.readouterr().out
    assert "# Bau-Zähler Build-Refusal Report (#368)" in b_md
    assert "`BT_APPLEFARM`" in b_md

    # 2. `python -m ai.proof tasks <recording> --seat 2 --json` and Markdown
    lines = [
        {
            "t": 1000,
            "N": [
                [1, 1001, HERS, 41, _spot(100, 120), 7, 7, 2000, 0],
                [2, 1002, HERS, 19, _spot(94, 120), 4, 4, 600, 0],
                [3, 1003, HERS, 32, _spot(82, 120), 10, 10, 300, 0],
                [4, 1004, FOE, 41, _spot(280, 120), 7, 7, 2000, 0],
            ],
            "p": {str(HERS): {"g13": 10, "g15": 400, "population": 20, "housing": 24}},
        },
        {
            "t": 1800,
            "p": {str(HERS): {"g13": 14, "g15": 500, "population": 24, "housing": 24}},
        },
    ]
    rec_path = _write_lives(tmp_path / "lives_cli_tasks.jsonl", lines)

    rc = cli_main(["tasks", str(rec_path), "--seat", str(HERS), "--json"])
    assert rc == 0
    t_json = json.loads(capsys.readouterr().out)
    assert t_json["meta"]["seat"] == HERS
    assert set(t_json["scores"]) == set(TASK_NAMES)
    assert 0.0 <= t_json["meta"]["composite_score"] <= 100.0

    rc = cli_main(["tasks", str(rec_path), "--seat", str(HERS)])
    assert rc == 0
    t_md = capsys.readouterr().out
    assert "# Task-Score Benchmark Report (#367)" in t_md
    assert "Composite Score:" in t_md


def test_368_and_367_sandbox_journal_and_empty_edge_cases(tmp_path: Path):
    """Sandbox retry journals (food_speed_run style) and empty inputs behave cleanly."""
    # Empty build log -> zeroed balanced report
    empty_builds = analyze_build_attempts([])
    assert empty_builds.total_attempts == 0
    assert empty_builds.acceptance_rate == 0.0
    assert empty_builds.cross_check["accounting_balanced"] is True
    assert empty_builds.cross_check["longest_rejection_streak"] is None

    # Sandbox retry journal (`units_on`, `place_check`, `placed_after_retry`)
    journal_path = tmp_path / "speed_run.jsonl"
    journal_rows = [
        {
            "step": "refused",
            "tick": 1200,
            "seat": 1,
            "building": "apple_farm",
            "xy": [190, 310],
            "units_on": [{"typ": 13, "x": 193, "y": 314}],
        },
        {
            "step": "refused",
            "tick": 1201,
            "seat": 1,
            "building": "apple_farm",
            "xy": [190, 310],
            "place_check": "m",  # base-36 'm' = 22 = BRE_UNKNOWN_22 (non-fertile)
        },
        {
            "step": "placed_after_retry",
            "tick": 1202,
            "seat": 1,
            "building": "apple_farm",
            "xy": [190, 310],
        },
    ]
    journal_path.write_text("\n".join(json.dumps(r) for r in journal_rows) + "\n", encoding="utf-8")
    j_report = analyze_build_attempts(journal_path)
    assert j_report.total_attempts == 3
    assert j_report.reason_counts["occupied_by_unit"] == 1
    assert j_report.reason_counts["terrain_blocked"] == 1
    assert j_report.reason_counts["accepted"] == 1
    assert j_report.cross_check["accounting_balanced"] is True

    # Empty recording for #367 -> clean 0.0 across all 5 tasks
    empty_rec = _write_lives(tmp_path / "lives_empty.jsonl", [{"t": 0}])
    e_report = score_tasks(empty_rec, seat=HERS)
    assert e_report.composite_score == 0.0
    assert e_report.composite_grade == "F"
    assert all(task.score == 0.0 for task in e_report.tasks)
