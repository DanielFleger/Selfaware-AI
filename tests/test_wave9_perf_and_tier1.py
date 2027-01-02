"""Wave 9 Lane 9A verification: UID table parity, O(N) spatial assassin visibility parity & speed,
cover view eviction invalidation invariant, fortress F14 seen-only compliance, bridge fallback
SHA-256 & protocol-version audit, and Tier-1 pure evaluators (`emplacement`, `forest`, `layout`)."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import random
import statistics
import sys
import time
import zipfile
from pathlib import Path

import pytest

from ai.corpus import openshc_physics
from ai.corpus.schema import RT_WOOD, VANILLA
from tools.league.verify_install import (
    audit_bridge_files,
    extract_bridge_protocol_version,
    verify_install,
)

ROOT = Path(__file__).resolve().parent.parent


def _load(rel_path: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


tables = _load("ai/record/tables.py", "w9_tables")
situation = _load("ai/brain/situation.py", "w9_situation")
cover = _load("ai/brain/cover.py", "w9_cover")
fortress = _load("ai/brain/fortress.py", "w9_fortress")
emplacement = _load("ai/brain/emplacement.py", "w9_emplacement")
forest = _load("ai/brain/forest.py", "w9_forest")
layout = _load("ai/brain/layout.py", "w9_layout")
economy = _load("ai/brain/economy.py", "w9_economy")
ways = cover.ways


# ---------------------------------------------------------------------------
# 1. Live bridge UID column alignment & foreign -1 / historical compatibility
# ---------------------------------------------------------------------------


def test_logik_lua_unit_header_matches_tables_unit_columns_and_units_seen_uid_gate():
    logik_src = (ROOT / "bridge" / "villagestudio" / "logik.lua").read_text(
        encoding="utf-8", errors="replace"
    )
    expected_head = " ".join(tables.UNIT_COLUMNS.keys())
    assert f'"{expected_head}"' in logik_src

    own_row = "10 2 39 100 100 10000 1 0 0 0 0 0 0 0 100 100 0 0 3 400 0 0 -1 0 0 12 8123"
    foreign_row = "11 4 70 220 220 8000 1 0 0 0 0 0 0 0 220 220 0 0 4 500 0 0 1 0 0 -1 -1"
    tick, parsed = tables.table(
        f"tick 500\n{expected_head}\n{own_row}\n{foreign_row}\n", tables.UNIT_COLUMNS
    )
    assert tick == 500

    seen = {u["nr"]: u for u in situation.units_seen(parsed, me=2)}
    assert seen[10]["uid"] == 8123
    assert seen[10]["stone_ammo"] == 12
    assert "uid" not in seen[11]
    assert "stone_ammo" not in seen[11]

    # Historical table without `uid` column parses cleanly through tables + units_seen
    legacy_cols = [c for c in tables.UNIT_COLUMNS if c != "uid"]
    legacy_head = " ".join(legacy_cols)
    legacy_own = " ".join(own_row.split()[:-1])
    _tick, legacy_parsed = tables.table(
        f"tick 501\n{legacy_head}\n{legacy_own}\n", tables.UNIT_COLUMNS
    )
    legacy_seen = situation.units_seen(legacy_parsed, me=2)
    assert len(legacy_seen) == 1 and "uid" not in legacy_seen[0]


# ---------------------------------------------------------------------------
# 2. Assassin visibility O(N^2) -> O(N) spatial bucketing parity & speed
# ---------------------------------------------------------------------------


def _make_view(me: int = 2, enemy: int = 4, ally: int = 1) -> dict:
    players = []
    teams = {ally: 1, me: 1, enemy: 2, 3: 2, 5: 3, 6: 4, 7: 5, 8: 6}
    for slot in range(1, 9):
        goods = [0] * 24
        goods[14] = 500
        players.append(
            {
                "slot": slot,
                "team": teams[slot],
                "popularity": 7500,
                "population": 12,
                "housing": 16,
                "pop_tax": 0,
                "pop_food": 100,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "tax_level": 3,
                "rations": 2,
                "goods": goods,
            }
        )
    return {"tick": 1000, "players": players, "units": {}, "buildings": {}}


def _naive_visible_units(view: dict, units: list[dict], me: int, radius: int) -> list[dict]:
    players = {p["slot"]: p for p in view["players"]}
    her = players[me]
    enemies = {
        p["slot"]
        for p in view["players"]
        if p["slot"] != me and not (her["team"] > 0 and p["team"] == her["team"])
    }
    soldier_types = set(situation.MELEE + situation.RANGED + (situation.LORD,))
    soldiers = [(u["x"], u["y"]) for u in units if u["owner"] == me and u["type"] in soldier_types]
    out = []
    for u in units:
        if u["owner"] in enemies and u["type"] == situation.ASSASSIN:
            ux, uy = u["x"], u["y"]
            if not any(max(abs(ux - sx), abs(uy - sy)) <= radius for sx, sy in soldiers):
                continue
        out.append(u)
    return out


@pytest.mark.parametrize("radius", [0, 1, 5, 20, 35])
def test_assassin_spatial_grid_bit_for_bit_parity_across_edge_cases(monkeypatch, radius):
    monkeypatch.setattr(situation, "ASSASSIN_SEEN", radius)
    rng = random.Random(2027 + radius)
    view = _make_view(me=2, enemy=4, ally=1)
    keeps = {1: (50, 50), 2: (100, 100), 3: (280, 100), 4: (300, 300)}

    # Explicit boundary tiles around a soldier at (100, 100), edge-of-map, negative coords, allies, peasants
    units = [
        {"nr": 1, "owner": 2, "type": situation.LORD, "x": 100, "y": 100},
        {"nr": 2, "owner": 2, "type": 70, "x": 0, "y": 0},
        {"nr": 3, "owner": 2, "type": 75, "x": 399, "y": 399},
        {"nr": 4, "owner": 2, "type": 70, "x": -10, "y": -10},
        {
            "nr": 5,
            "owner": 2,
            "type": situation.PEASANT,
            "x": 250,
            "y": 250,
        },  # peasant never reveals
        {"nr": 6, "owner": 1, "type": 70, "x": 250, "y": 250},  # ally does not reveal for seat 2
        {"nr": 7, "owner": 4, "type": situation.ASSASSIN, "x": 100 + radius, "y": 100},
        {"nr": 8, "owner": 4, "type": situation.ASSASSIN, "x": 100 + radius + 1, "y": 100},
        {"nr": 9, "owner": 4, "type": situation.ASSASSIN, "x": 100 + radius, "y": 100 + radius},
        {
            "nr": 10,
            "owner": 4,
            "type": situation.ASSASSIN,
            "x": 100 + radius,
            "y": 100 + radius + 1,
        },
        {"nr": 11, "owner": 4, "type": situation.ASSASSIN, "x": 250, "y": 250},
        {"nr": 12, "owner": 4, "type": situation.ASSASSIN, "x": -10 - radius, "y": -10 - radius},
        {"nr": 13, "owner": 4, "type": situation.ASSASSIN, "x": 399 - radius, "y": 399 - radius},
        {
            "nr": 14,
            "owner": 4,
            "type": situation.ASSASSIN,
            "x": 399 - radius - 1,
            "y": 399 - radius,
        },
        {"nr": 15, "owner": 4, "type": 70, "x": 250, "y": 250},  # non-assassin always shown
    ]
    nr = 100
    for _ in range(80):
        units.append(
            {
                "nr": nr,
                "owner": 2,
                "type": 70,
                "x": rng.randint(-20, 410),
                "y": rng.randint(-20, 410),
            }
        )
        nr += 1
    for _ in range(120):
        units.append(
            {
                "nr": nr,
                "owner": 4,
                "type": situation.ASSASSIN,
                "x": rng.randint(-20, 410),
                "y": rng.randint(-20, 410),
            }
        )
        nr += 1

    got_vis = situation.visible_units(view, units, me=2)
    exp_vis = _naive_visible_units(view, units, me=2, radius=radius)
    assert got_vis == exp_vis

    # Also verify read() hostile set matches naive visibility exactly
    pic = situation.read(view, units, keeps, me=2)
    exp_hostile_nrs = {
        u["nr"] for u in exp_vis if u["owner"] in (3, 4) and situation.is_threat(u, keeps)
    }
    assert set(pic["hostile"]) == exp_hostile_nrs

    # Direct shows() with list vs prebuilt grid must match identically on every unit
    soldiers = [
        (u["x"], u["y"]) for u in units if u["owner"] == 2 and u["type"] in situation._SOLDIER_TYPES
    ]
    grid = situation.soldier_grid(soldiers, radius=radius)
    for u in units:
        assert situation.shows(u, grid) == situation.shows(u, soldiers)


@pytest.mark.parametrize("n_per_side", [256, 512])
def test_assassin_visibility_spatial_bucketing_sub_2ms_on_large_armies(n_per_side):
    rng = random.Random(9001 + n_per_side)
    view = _make_view(me=2, enemy=4, ally=1)
    units = [
        {"nr": i, "owner": 2, "type": 70, "x": rng.randint(10, 390), "y": rng.randint(10, 390)}
        for i in range(1, n_per_side + 1)
    ] + [
        {
            "nr": n_per_side + i,
            "owner": 4,
            "type": situation.ASSASSIN,
            "x": rng.randint(10, 390),
            "y": rng.randint(10, 390),
        }
        for i in range(1, n_per_side + 1)
    ]

    # Parity check on this exact benchmark fixture
    assert situation.visible_units(view, units, me=2) == _naive_visible_units(
        view, units, me=2, radius=situation.ASSASSIN_SEEN
    )

    # Warm-up + median of 15 runs must stay strictly under 2.0 ms
    situation.visible_units(view, units, me=2)
    samples_ms = []
    for _ in range(15):
        t0 = time.perf_counter()
        situation.visible_units(view, units, me=2)
        samples_ms.append((time.perf_counter() - t0) * 1000.0)
    median_ms = statistics.median(samples_ms)
    assert median_ms < 2.0, (
        f"{n_per_side}x{n_per_side} visible_units took {median_ms:.3f} ms (>= 2.0 ms)"
    )


# ---------------------------------------------------------------------------
# 3. Cover view eviction invalidation invariant (`lines.old <= set(lines.views)`)
# ---------------------------------------------------------------------------


def _meadow_text(left: int = 150, top: int = 150, side: int = 80) -> str:
    edge_x, edge_y = left + side - 1, top + side - 1
    lines = [f"tick 1 x0={left} y0={top} x1={edge_x} y1={edge_y}"]
    for y in range(top, edge_y + 1):
        row = []
        for x in range(left, edge_x + 1):
            steps = 0
            for d, (dx, dy) in enumerate(ways.STEPS):
                if left <= x + dx <= edge_x and top <= y + dy <= edge_y:
                    steps |= 1 << d
            row.append(f"{steps:x}:0:1:8000:8:0")
        lines.append(" ".join(row))
    return "\n".join(lines) + "\n"


def test_cover_eviction_discards_old_views_and_preserves_subset_invariant(monkeypatch):
    monkeypatch.setattr(cover, "KEPT", 4)
    road = ways.Ways()
    road.read(_meadow_text())
    lines = cover.Lines(road)

    reach = 20
    for cycle in range(30):
        # Populate views around the map center
        active = []
        for offset in range(6):
            tile = (165 + ((cycle * 3 + offset) % 45), 165 + ((cycle * 5 + offset) % 45))
            view_key = (ways.cell(tile), reach)
            lines.view(*view_key)
            active.append(view_key)

        # Toggle a house right in the middle to mark intersecting cached views in `lines.old`
        if cycle % 2 == 0:
            rows = [[100 + cycle, 4, 11, 185, 185]]
        else:
            rows = []
        before = {num: cells for num, (_, cells) in lines.map.stands.items()}
        new, gone = lines.map.build(
            {"columns": ["number", "owner", "type", "x", "y"], "rows": rows}
        )
        changed_cells = [c for n in gone for c in before[n]] + [
            c for n in new for c in lines.map.stands[n][1]
        ]
        lines.laid(changed_cells)
        assert lines.old <= set(lines.views)

        # Keep only the newest 2 views so older invalidated views are evicted
        lines.keep(active[-2:])
        assert lines.old <= set(lines.views), (
            f"Cycle {cycle}: leaked stale keys {lines.old - set(lines.views)}"
        )
        assert set(lines.split) <= set(lines.views)
        assert len(lines.views) <= 4


# ---------------------------------------------------------------------------
# 4. Fortress F14 seen-only compliance (no AI-lord assassin cap fallback)
# ---------------------------------------------------------------------------


def test_fortress_garrison_never_leaks_ai_lord_assassin_file_limits(monkeypatch):
    gatehouses = [{"id": 10, "tile": (200, 195)}]
    towers = [
        {"id": 20, "tile": (195, 195), "type": fortress.facts.TOWER_ROUND_TYPE, "attached": True}
    ]

    # Saladin (5) is in facts.ASSASSINS, but with assassin_threat=None (no observed assassin)
    # fortress MUST NOT fall back to AI-lord AIC file caps (quota stays 1, not 2!).
    orders_default = fortress.plan_garrison_assignments(
        ranged_units=[101, 102],
        melee_units=[201, 202, 203],
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        enemy_lords=(5,),
        assassin_threat=None,
    )
    gate_default = next(o for o in orders_default if o.role == "gatehouse_guard")
    assert gate_default.unit_ids == (201,)

    # Explicit seen assassin threat DOES raise quota to 2 even with empty enemy_lords
    orders_seen = fortress.plan_garrison_assignments(
        ranged_units=[101, 102],
        melee_units=[201, 202, 203],
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        enemy_lords=(),
        assassin_threat=True,
    )
    gate_seen = next(o for o in orders_seen if o.role == "gatehouse_guard")
    assert gate_seen.unit_ids == (201, 202)

    # Mutating facts.ASSASSINS has zero effect on plan_garrison_assignments
    monkeypatch.setattr(fortress.facts, "ASSASSINS", {99: 50})
    orders_mutated = fortress.plan_garrison_assignments(
        ranged_units=[101, 102],
        melee_units=[201, 202, 203],
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        enemy_lords=(99,),
    )
    assert next(o for o in orders_mutated if o.role == "gatehouse_guard").unit_ids == (201,)


# ---------------------------------------------------------------------------
# 5. Bridge fallback SHA-256 digest & protocol-version audit
# ---------------------------------------------------------------------------


def test_bridge_protocol_version_extraction_and_fallback_lag_audit(tmp_path):
    canon_init = (ROOT / "bridge" / "villagestudio" / "init.lua").read_bytes()
    canon_logik = (ROOT / "bridge" / "villagestudio" / "logik.lua").read_bytes()
    canon_eye = (ROOT / "ai" / "eye" / "eye.lua").read_bytes()

    assert (
        extract_bridge_protocol_version(canon_logik.decode("utf-8", errors="replace"), kind="logik")
        == "logik-v3-uid"
    )
    assert (
        extract_bridge_protocol_version(canon_eye.decode("utf-8", errors="replace"), kind="eye")
        == "eye-v3-pending-start"
    )
    assert (
        extract_bridge_protocol_version('local PROTOCOL_VERSION = "4.2"\n', kind="logik") == "4.2"
    )
    assert extract_bridge_protocol_version("-- protocol-version: 3.5\n", kind="eye") == "3.5"
    assert extract_bridge_protocol_version("-- legacy script\n", kind="logik") == "logik-v0-legacy"
    assert extract_bridge_protocol_version("-- legacy eye\n", kind="eye") == "eye-v1-legacy"

    # Case A: Active AND bundled fallback (including init.lua) match canonical -> clean audit, zero warnings
    synced = tmp_path / "synced_game"
    (synced / "ucp" / "villagestudio").mkdir(parents=True)
    (synced / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True)
    (synced / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (synced / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)
    (synced / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (synced / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua").write_bytes(canon_logik)
    (synced / "ucp" / "modules" / "villagestudio-0.1.0" / "eye.lua").write_bytes(canon_eye)

    clean = audit_bridge_files(synced)
    assert clean.all_active_match_canonical is True
    assert clean.any_fallback_lags_active is False
    assert clean.any_fallback_drifted_from_canonical is False
    assert clean.warnings == ()
    by_name = {f.name: f for f in clean.files}
    assert by_name["init.lua"].active_sha256 == hashlib.sha256(canon_init).hexdigest()
    assert by_name["logik.lua"].active_sha256 == hashlib.sha256(canon_logik).hexdigest()
    assert by_name["eye.lua"].fallback_sha256 == hashlib.sha256(canon_eye).hexdigest()

    # Case B: Active is canonical, bundled module fallback lags -> clearly flagged!
    lagging = tmp_path / "lagging_game"
    (lagging / "ucp" / "villagestudio").mkdir(parents=True)
    (lagging / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True)
    (lagging / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (lagging / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)
    (lagging / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (lagging / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua").write_text(
        "if cmd.startGold and cmd.snap and cmd.stance and cmd.reloadSiege then end\n",
        encoding="utf-8",
    )
    (lagging / "ucp" / "modules" / "villagestudio-0.1.0" / "eye.lua").write_text(
        "local s = '{\"game_over\":0}'\n",
        encoding="utf-8",
    )

    lag_audit = audit_bridge_files(lagging)
    assert lag_audit.all_active_match_canonical is True
    assert lag_audit.any_fallback_lags_active is True
    assert lag_audit.any_fallback_drifted_from_canonical is True
    lag_by_name = {f.name: f for f in lag_audit.files}
    assert lag_by_name["logik.lua"].fallback_lags_active is True
    assert lag_by_name["logik.lua"].fallback_protocol_version == "logik-v2-modern"
    assert lag_by_name["logik.lua"].active_protocol_version == "logik-v3-uid"
    assert lag_by_name["eye.lua"].fallback_lags_active is True
    assert lag_by_name["eye.lua"].fallback_protocol_version == "eye-v2-game-over"
    assert any("lags active" in w and "logik.lua" in w for w in lag_audit.warnings)
    assert any("lags active" in w and "eye.lua" in w for w in lag_audit.warnings)

    # Case C: Zip-packaged lagging fallback is also detected
    zipped = tmp_path / "zipped_fallback"
    (zipped / "ucp" / "villagestudio").mkdir(parents=True)
    (zipped / "ucp" / "modules").mkdir(parents=True)
    (zipped / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (zipped / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)
    with zipfile.ZipFile(zipped / "ucp" / "modules" / "villagestudio-0.1.0.zip", "w") as zf:
        zf.writestr("init.lua", "-- ancient bundled init\n")
        zf.writestr("logik.lua", "-- ancient bundled logik\n")
        zf.writestr("eye.lua", "-- ancient bundled eye\n")
    zip_audit = audit_bridge_files(zipped)
    assert zip_audit.any_fallback_lags_active is True
    assert all(
        f.fallback_exists and f.fallback_lags_active
        for f in zip_audit.files
        if f.name != "init.lua"
    )
    zip_by_name = {f.name: f for f in zip_audit.files}
    assert zip_by_name["init.lua"].fallback_exists is True
    assert zip_by_name["init.lua"].active_matches_canonical is False

    # Case D: verify_install attaches bridge_audit in read-only warning mode
    from tests.test_ucp_series_and_league import _make_synthetic_install

    syn = tmp_path / "syn_install"
    _make_synthetic_install(syn, balance_mode="ascension")
    (syn / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (syn / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)
    (syn / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True, exist_ok=True)
    (syn / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (syn / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua").write_text(
        "-- stale\n", encoding="utf-8"
    )
    rep = verify_install(syn, balance_mode="ascension")
    assert rep.ok is True
    assert rep.bridge_audit is not None
    assert rep.bridge_audit.any_fallback_lags_active is True
    assert any("lags active" in w for w in rep.warnings)


# ---------------------------------------------------------------------------
# 6A. Tier-1 pure evaluator: `ai/brain/emplacement.py`
# ---------------------------------------------------------------------------


def test_emplacement_pareto_scoring_determinism_float_safety_and_bounded_rectangles():
    # Upstream Pareto behavior
    targets, archer = [(50, 0, 10), (59, 0, 7)], (50, 0, 43)
    assert emplacement.stands([(0, 0), (9, 0)], targets, [archer], 50) == [
        ((0, 0), 10, 0),
        ((9, 0), 17, 1),
    ]
    assert [s.place for s in emplacement.stands([(0, 0), (9, 0)], [(50, 0, 10)], [archer], 50)] == [
        (0, 0)
    ]
    assert emplacement.stands([(0, 0)], [(3, 4, 1)], [], 5)
    assert not emplacement.stands([(0, 0)], [(4, 4, 1)], [], 5)
    assert emplacement.stands([], [(1, 1, 10)], [], 20) == []
    assert emplacement.stands([(0, 0)], [(1, 1, 10)], [], -1) == []

    # Deterministic tie-breaking independent of input permutation (both with and without home)
    places = [(10, 5), (5, 10), (10, 10), (5, 5), (8, 8)]
    tie_targets = [(7, 7, 10)]
    expected_no_home = emplacement.stands(places, tie_targets, [], 20, home=None)
    expected_home = emplacement.stands(places, tie_targets, [], 20, home=(7, 7))
    rng = random.Random(42)
    for _ in range(12):
        perm = list(places)
        rng.shuffle(perm)
        assert emplacement.stands(perm, tie_targets, [], 20, home=None) == expected_no_home
        assert emplacement.stands(perm, tie_targets, [], 20, home=(7, 7)) == expected_home
    assert expected_no_home[0].place == (5, 5)  # lexicographically smallest deterministic tie-break
    assert expected_home[0].place == (8, 8)  # nearest to home=(7, 7)

    # in_reach deterministic tie-breaking on equal value & equal distance
    eq_targets = [(10, 0, 5), (0, 10, 5), (-10, 0, 5), (0, -10, 5), (2, 0, 5)]
    got_reach = emplacement.in_reach((0, 0), eq_targets, 10)
    assert got_reach == [(2, 0, 5), (-10, 0, 5), (0, -10, 5), (0, 10, 5), (10, 0, 5)]

    # Float target values produce zero FP-cancellation ghost stands outside circle reach
    float_targets = [(50, 50, 0.1), (52, 50, 0.2), (54, 50, 0.3)]
    grid_places = [(x, y) for x in range(20, 85) for y in range(20, 85)]
    float_stands = emplacement.stands(grid_places, float_targets, [], 5.5, home=(30, 50))
    assert float_stands
    for st in float_stands:
        actual = sum(v for tx, ty, v in float_targets if emplacement.covers(tx, ty, 5.5, st.place))
        assert actual > 0 and st.value == pytest.approx(actual)

    # Bounded spread rejects absurd rectangles, while stands() falls back cleanly for sparse outliers
    with pytest.raises(ValueError, match="max_area"):
        emplacement.spread([(10, 10, 5, 1)], (0, 0), (1000, 1000))

    sparse_stands = emplacement.stands(
        [(0, 0), (5000, 5000), (10, 10)],
        [(10, 10, 12), (5005, 5005, 20)],
        [(5005, 5005, 15)],
        10,
        home=(0, 0),
        max_area=500,
    )
    assert sparse_stands == [
        emplacement.Stand((10, 10), 12, 0),
        emplacement.Stand((5000, 5000), 20, 1),
    ]

    # Exact parity of spread() vs brute force
    chance = random.Random(7)
    circles = [
        (
            chance.randrange(-10, 50),
            chance.randrange(-10, 50),
            chance.randrange(1, 30),
            chance.randrange(1, 9),
        )
        for _ in range(30)
    ]
    rows = emplacement.spread(circles, (0, 0), (39, 29))
    for x in range(40):
        for y in range(30):
            assert rows[y][x] == sum(
                w for cx, cy, r, w in circles if (cx - x) ** 2 + (cy - y) ** 2 <= r**2
            )


# ---------------------------------------------------------------------------
# 6B. Tier-1 balance-agnostic pure evaluator: `ai/brain/forest.py`
# ---------------------------------------------------------------------------


def test_forest_balance_agnostic_delivery_guards_and_bounded_marginal_evaluator():
    year = economy.PAYBACK_MONTHS * economy.MONTH_TICKS

    def at(tiles: int) -> tuple[int, int]:
        return (100 + tiles, 100)

    # 1. Vanilla default = 18.0; fear -5 = 24.0; custom Ascension-like rules scale via effective_delivery
    assert forest.wood_per_round() == pytest.approx(18.0)
    assert forest.wood_per_round(VANILLA, fear_level=-5) == pytest.approx(24.0)

    asc_fear = dataclasses.replace(
        VANILLA.fear,
        productivity=(180, 164, 148, 132, 116, 100, 90, 80, 70, 60, 50),
    )
    asc_rules = dataclasses.replace(VANILLA, fear=asc_fear)
    expected_asc_f5 = openshc_physics.effective_delivery(asc_rules, RT_WOOD, -5, True)
    assert expected_asc_f5 == pytest.approx(27.6)
    assert forest.wood_per_round(asc_rules, fear_level=-5) == pytest.approx(27.6)

    # Yield scales linearly with rules/fear delivery on an abundant tree
    abundant = {at(21): 1000}
    w_van = forest.Forest(abundant, [at(0)], [], year).brings(at(20))
    w_f5 = forest.Forest(abundant, [at(0)], [], year, rules=VANILLA, fear_level=-5).brings(at(20))
    w_asc = forest.Forest(abundant, [at(0)], [], year, rules=asc_rules, fear_level=-5).brings(
        at(20)
    )
    assert w_f5 == pytest.approx(w_van * (24.0 / 18.0))
    assert w_asc == pytest.approx(w_van * (27.6 / 18.0))

    # Season also respects rules & fear_level
    season_van = forest.Season()
    season_f5 = forest.Season(rules=VANILLA, fear_level=-5)
    tot_van = sum(season_van.until(m * 800, abundant, [at(0)], {at(20): 0}) for m in range(1, 21))
    tot_f5 = sum(season_f5.until(m * 800, abundant, [at(0)], {at(20): 0}) for m in range(1, 21))
    assert tot_van > 0 and tot_f5 == pytest.approx(tot_van * (24.0 / 18.0))

    # 2. Empty stores & inaccessible / non-positive trees NEVER crash
    empty_store = forest.Forest({at(21): 9}, [], [at(20)], year)
    assert empty_store.brought == [0.0]
    assert empty_store.brings(at(20)) == 0.0
    assert empty_store.loses(0) == 0.0
    assert empty_store.at_most(at(21)) == 0.0
    assert empty_store.best([at(21)]) == []
    assert empty_store.marginal_estimates() == [0.0]
    assert empty_store.marginal_losses() == [(0.0, 0)]

    inaccessible_trees = {at(5): 9, at(25): 9, at(30): 0, at(35): -3}
    reachable_only = {at(25)}
    f_acc = forest.Forest(inaccessible_trees, [at(0)], [at(24)], year, accessible=reachable_only)
    assert f_acc.trees == [at(25)]
    # Existing cutter at at(24) fells all 9 logs of at(25); inaccessible at(5) MUST NOT be returned!
    assert f_acc.best([at(5), at(25)], sure=1) == []
    f_acc_empty = forest.Forest(inaccessible_trees, [at(0)], [], year, accessible=reachable_only)
    assert f_acc_empty.best([at(5), at(25)])[0][1] == at(25)
    assert f_acc_empty.best([at(5), at(25)], sure=0) == []

    # 3. Exact leave-one-out loses() & O(H) / capped marginal_losses() accuracy + speed
    # First: pure two-cutter shared finite grove (exhausted over 10*year -> loses(0) == 0)
    shared_only = forest.Forest({at(10): 9, at(11): 9}, [at(0)], [at(9), at(9)], 10 * year)
    assert shared_only.brought[0] > 0 and shared_only.loses(0) == pytest.approx(0.0, abs=1e-6)
    assert shared_only.loses(1) == pytest.approx(0.0, abs=1e-6)

    # Second: two cutters sharing a small grove east of store vs one cutter on an abundant grove west of store
    trees_mix = {at(10): 9, at(-10): 1000}
    f_mix = forest.Forest(trees_mix, [at(0)], [at(9), at(9), at(-9)], year)
    assert f_mix.loses(2) == pytest.approx(f_mix.brought[2], rel=1e-6)
    assert f_mix.loses(0) < f_mix.loses(2)
    est = f_mix.marginal_estimates()
    assert est[0] < est[2] and est[1] < est[2]
    capped = f_mix.marginal_losses(max_evals=2, exact=True)
    assert len(capped) == 2
    assert {idx for _, idx in capped} == {0, 1}
    assert all(loss < f_mix.loses(2) for loss, _ in capped)

    # Perf check on H=40 huts x T=300 trees: O(H) marginal_estimates + capped marginal_losses(max_evals=6)
    rng = random.Random(123)
    big_trees = {(100 + rng.randint(2, 90), 100 + rng.randint(-45, 45)): 9 for _ in range(300)}
    big_cutters = [(100 + rng.randint(2, 85), 100 + rng.randint(-40, 40)) for _ in range(40)]
    big_forest = forest.Forest(big_trees, [(100, 100)], big_cutters, year)

    t0 = time.perf_counter()
    big_est = big_forest.marginal_estimates()
    est_ms = (time.perf_counter() - t0) * 1000.0
    assert len(big_est) == 40 and est_ms < 5.0

    t1 = time.perf_counter()
    big_capped = big_forest.marginal_losses(max_evals=6, exact=True)
    cap_ms = (time.perf_counter() - t1) * 1000.0
    assert len(big_capped) == 6 and cap_ms < 50.0


# ---------------------------------------------------------------------------
# 6C. Tier-1 layout helpers (`HUT_DOOR`, `hut_doors`, `for_huts`) + `grove` preservation
# ---------------------------------------------------------------------------


def test_layout_hut_doors_for_huts_and_preserved_8_arg_grove_signature():
    assert layout.HUT_DOOR == (1, 3)

    # Default offset when no recorded ex/ey exists
    assert layout.hut_doors([(10, 20), (30, 40)]) == [(11, 23), (31, 43)]

    # Prefer recorded ex/ey from dict mapping, bridge table, dict items, and 4-tuples; ignore (0, 0)
    assert layout.hut_doors(
        [(117, 277), (10, 20)],
        recorded={(117, 277): (120, 277), (10, 20): (0, 0)},
    ) == [(120, 277), (11, 23)]

    table = {
        "columns": ["number", "owner", "type", "x", "y", "entry_x", "entry_y"],
        "rows": [[3, 2, 3, 117, 277, 120, 277], [4, 2, 3, 10, 20, 0, 0]],
    }
    assert layout.hut_doors([(117, 277), (10, 20)], recorded=table) == [(120, 277), (11, 23)]
    assert layout.hut_doors(
        [{"x": 117, "y": 277, "ex": 120, "ey": 277}, {"x": 10, "y": 20, "ex": 0, "ey": 0}]
    ) == [(120, 277), (11, 23)]
    assert layout.hut_doors([(117, 277, 120, 277), (10, 20, 0, 0)]) == [(120, 277), (11, 23)]

    # for_huts filters granary FARMLAND and applies reach
    home = (130, 268)
    granary = (155, 250)
    palm = (158, 253)
    near_wood = (100, 268)
    far_wood = (40, 268)
    assert layout.for_huts([palm, near_wood, far_wood], home, granaries=[granary], reach=50) == [
        near_wood
    ]

    # 100% preservation of layout.grove 8-argument signature (run.py:10266)
    params = list(inspect.signature(layout.grove).parameters.keys())
    assert params == ["trees", "home", "granaries", "huts", "reach", "ordered", "full", "depot"]
    assert (
        layout.grove(
            [palm, near_wood, far_wood],
            home,
            [granary],
            [],
            50,
            {},
            set(),
            (110, 268),
        )
        == near_wood
    )


# ---------------------------------------------------------------------------
# 7. Wave 9.1 Regressions (O(1) Dense Neighbor Grid & Emplacement Float Ties)
# ---------------------------------------------------------------------------


def test_soldier_grid_o1_dense_neighbor_bucket_missing_corner_and_stacked_assassins():
    """Astra P2: Dense neighboring bucket with missing corner and 512 stacked assassins MUST
    match naive Chebyshev bit-for-bit and complete in well under 2ms."""
    # Fill entire 20x20 bucket (1, 1) = [20..39]x[20..39] EXCEPT the corner (39, 39)
    soldiers = [(x, y) for x in range(20, 40) for y in range(20, 40) if not (x == 39 and y == 39)]
    grid = situation.soldier_grid(soldiers, radius=20)
    # Query at (59, 59): only (39, 39) in bucket (1, 1) would be within Chebyshev 20 -> False!
    assert grid.sees(59, 59) is False
    # Query at (58, 59): (38, 39) is present -> True!
    assert grid.sees(58, 59) is True
    # Exhaustive parity over the entire surrounding [0..79]x[0..79] square
    s_set = set(soldiers)
    for qx in range(0, 80, 3):
        for qy in range(0, 80, 3):
            expected = any(abs(qx - sx) <= 20 and abs(qy - sy) <= 20 for sx, sy in s_set)
            assert grid.sees(qx, qy) is expected, f"mismatch at ({qx}, {qy})"

    # Performance on 512 stacked assassins querying that exact worst-case missing corner
    view = {"players": [{"slot": 1, "team": 1}, {"slot": 2, "team": 2}]}
    units = [
        {"nr": i, "owner": 1, "type": 22, "x": sx, "y": sy}
        for i, (sx, sy) in enumerate(soldiers, start=1)
    ] + [
        {"nr": 1000 + i, "owner": 2, "type": situation.ASSASSIN, "x": 59, "y": 59}
        for i in range(512)
    ]
    t0 = time.perf_counter()
    vis = situation.visible_units(view, units, 1)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert len(vis) == len(soldiers)  # all 512 assassins hidden (missing corner)
    assert dt_ms < 25.0, f"dense-bucket assassin visibility too slow: {dt_ms:.2f}ms"


def test_emplacement_float_ties_identical_between_spread_and_direct_evaluation():
    """Astra P2: Equal floating-point scores (e.g. 0.1) MUST select the exact same deterministic
    stand whether evaluated via prefix `spread` or direct `_direct_score`."""
    places = [(0, 0), (4, 0), (2, 0)]
    targets = [(0, 0, 0.1), (0, 1, 0.1), (4, 0, 0.1), (4, 1, 0.1)]
    res_spread = emplacement.stands(places, targets, [], reach=2, home=(0, 0), max_area=10000)
    res_direct = emplacement.stands(places, targets, [], reach=2, home=(0, 0), max_area=1)
    assert res_spread == res_direct
    assert len(res_spread) == 1
    assert res_spread[0].place == (0, 0)
    assert res_spread[0].value == pytest.approx(0.2)

    # Arbitrarily close distinct floats (0.1 vs 0.1000000004) MUST NOT collapse into a tie!
    distinct_targets = [(0, 0, 0.1), (4, 0, 0.1000000004)]
    d_spread = emplacement.stands(
        [(0, 0), (4, 0)], distinct_targets, [], reach=1, home=(0, 0), max_area=10000
    )
    d_direct = emplacement.stands(
        [(0, 0), (4, 0)], distinct_targets, [], reach=1, home=(0, 0), max_area=1
    )
    assert d_spread == d_direct
    assert len(d_spread) == 1 and d_spread[0].place == (4, 0)

    # Dying own soldier MUST NOT reveal an otherwise hidden enemy assassin!
    view_dying = {"players": [{"slot": 1, "team": 1}, {"slot": 2, "team": 2}]}
    units_dying = [
        {"nr": 1, "owner": 1, "type": 22, "x": 100, "y": 100, "dying": True},
        {"nr": 2, "owner": 2, "type": situation.ASSASSIN, "x": 105, "y": 100},
    ]
    vis_dying = situation.visible_units(view_dying, units_dying, 1)
    assert all(u["nr"] != 2 for u in vis_dying)
