"""Regression tests for PR #7 runtime, fairness, persistence, and Rust-loader fixes.

Covers:
1. Opus P0 #1: Singleton `ai._native` / `samurai__native` loading in both orders and private
   `ctypes.PYFUNCTYPE` prototypes so `ctypes.pythonapi` is never mutated and double reloads
   never trigger `ctypes.ArgumentError`.
2. Astra P0 #1: FFA `team == 0` strict isolation (solo seats are enemies, never allies;
   hidden assassins, killing pits 67, pitch ditches 68, and underground tunnelers UT_TUNNELER=5
   are strictly masked in `SeatView`, `Player._allies`, `enforce_fairness_view`, `allies()`,
   and `Seats.glance()`).
3. Astra P0 #5 & Opus P1: `--frozen` read-only `YieldMemory` (loads prior yields read-only,
   performs zero `observe()` mutations in `close_month()` and zero writes in `closing()`),
   `--match-dir` path scoping, and two-seat non-frozen concurrent delta merge without clobbering
   or double-counting baseline statistics.
4. Opus P1: Canonical UCP3/v2 `wits_tier` cadence scaling (`casual`, `standard`, `tactician`,
   `nemesis`) plus legacy aliases (`novice`, `veteran`, `grandmaster`) in `Player.due()`.
"""

from __future__ import annotations

import ctypes
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ai import _loader, facts  # noqa: E402
from ai.mind.decision import EngineBridgeConfig  # noqa: E402
from ai.observe.seat_view import build_seat_view  # noqa: E402
from ai.record.yield_memory import YieldMemory  # noqa: E402

# ---------------------------------------------------------------------------
# 1. Opus P0 #1: Native loader singleton + private PYFUNCTYPE isolation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "snippet",
    [
        # Order A: _loader.load_native() FIRST, then `import ai._native`
        (
            "import sys; from ai import _loader; "
            "m1 = _loader.load_native(); "
            "import ai._native as m2; "
            "assert m1 is m2; "
            "assert sys.modules['samurai__native'] is sys.modules['ai._native']; "
            "buf = bytearray(m1.CELLS); "
            "assert (not m1.enabled()) or m1.cover_see(buf, [(100, 100)])"
        ),
        # Order B: `import ai._native` FIRST, then _loader.load_native()
        (
            "import sys; import ai._native as m1; "
            "from ai import _loader; "
            "m2 = _loader.load_native(); "
            "assert m1 is m2; "
            "assert sys.modules['samurai__native'] is sys.modules['ai._native']; "
            "buf = bytearray(m2.CELLS); "
            "assert (not m2.enabled()) or m2.cover_see(buf, [(100, 100)])"
        ),
    ],
    ids=["loader_then_import", "import_then_loader"],
)
def test_load_native_and_import_share_singleton_in_both_orders(snippet):
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO}{os.pathsep}{REPO / 'src'}"
    proc = subprocess.run(
        [sys.executable, "-c", snippet],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"


def test_private_pyfunctype_never_mutates_pythonapi_or_breaks_reloaded_native():
    native_a = _loader.load_native()
    assert native_a is not None
    assert sys.modules.get("samurai__native") is native_a
    assert sys.modules.get("ai._native") is native_a

    # Shared ctypes.pythonapi entries must NOT have been mutated with module-private _PyBuffer.
    assert ctypes.pythonapi.PyObject_GetBuffer.argtypes is None
    assert ctypes.pythonapi.PyBuffer_Release.argtypes is None

    # Force a completely separate copy of ai/_native.py under a brand-new module name.
    native_path = REPO / "ai" / "_native.py"
    spec = importlib.util.spec_from_file_location("test_isolated_native_copy", native_path)
    assert spec is not None and spec.loader is not None
    native_b = importlib.util.module_from_spec(spec)
    sys.modules["test_isolated_native_copy"] = native_b
    try:
        spec.loader.exec_module(native_b)
        assert native_b is not native_a
        assert native_b._PyBuffer is not native_a._PyBuffer
        assert ctypes.pythonapi.PyObject_GetBuffer.argtypes is None
        assert ctypes.pythonapi.PyBuffer_Release.argtypes is None

        # Pinning buffers via BOTH module instances simultaneously must raise zero ArgumentError.
        for mod in (native_a, native_b):
            pins = mod._PinSet()
            try:
                buf = bytearray(mod.CELLS)
                ptr = pins.pin(buf, "B", 1, mod.CELLS, writable=True)
                assert ptr is not None and ptr != 0
            finally:
                pins.release()

        if native_a.enabled():
            buf_a = bytearray(native_a.CELLS)
            buf_b = bytearray(native_b.CELLS)
            assert native_a.cover_see(buf_a, [(200, 200)]) is True
            assert native_b.cover_see(buf_b, [(200, 200)]) is True
            assert buf_a == buf_b
    finally:
        sys.modules.pop("test_isolated_native_copy", None)


# ---------------------------------------------------------------------------
# 2. Astra P0 #1: FFA team == 0 strict isolation & underground tunneler masking
# ---------------------------------------------------------------------------


def _ffa_raw_view(teams: dict[int, int]) -> dict:
    return {
        "tick": 1200,
        "players": [
            {
                "slot": slot,
                "team": team,
                "goods": [0] * 24,
                "popularity": 5000,
                "population": 12,
                "housing": 16,
                "tax_level": 3,
                "rations": 2,
                "fear_factor": 0,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
            }
            for slot, team in sorted(teams.items())
        ],
        "buildings": {
            "1:41": 1,
            "1:67": 3,  # own killing pits
            "1:68": 2,  # own pitch ditches
            "2:41": 1,
            "2:1": 4,  # visible enemy hovels
            "2:67": 9,  # hidden enemy killing pits
            "2:68": 7,  # hidden enemy pitch ditches
        },
        "units": {"1:1": 4, "2:1": 4},
    }


def test_seat_view_ffa_team_zero_strips_traps_assassins_and_underground_tunnelers():
    raw_view = _ffa_raw_view({1: 0, 2: 0})
    keeps = {1: (100, 100), 2: (260, 260)}
    raw_units = [
        # Own lord + own soldier at (100, 100)
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 50000, "state": 1},
        {
            "nr": 2,
            "owner": 1,
            "type": facts.SWORDSMAN,
            "x": 102,
            "y": 100,
            "health": 10000,
            "state": 1,
        },
        # Own underground tunneler (MUST stay in own_units)
        {
            "nr": 3,
            "owner": 1,
            "type": facts.TUNNELER,
            "x": 180,
            "y": 180,
            "health": 10000,
            "state": 3,
            "underground": True,
        },
        # Slot 2 (team == 0 FFA enemy!) hidden assassin > 20 tiles away -> STRIPPED
        {
            "nr": 10,
            "owner": 2,
            "type": facts.ASSASSIN,
            "x": 160,
            "y": 160,
            "health": 10000,
            "state": 1,
        },
        # Slot 2 revealed assassin <= 20 tiles away -> VISIBLE
        {
            "nr": 11,
            "owner": 2,
            "type": facts.ASSASSIN,
            "x": 115,
            "y": 100,
            "health": 10000,
            "state": 1,
        },
        # Slot 2 underground tunnelers right beside our keep (distance 2!) -> ALL STRIPPED!
        {
            "nr": 20,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 102,
            "y": 102,
            "health": 10000,
            "state": 1,
            "underground": True,
        },
        {
            "nr": 21,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 101,
            "y": 102,
            "health": 10000,
            "state": 3,  # OpenSHC UST_WORKING_3 (tunneling underground)
        },
        {
            "nr": 22,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 103,
            "y": 100,
            "health": 10000,
            "state": 4,  # OpenSHC UST_WAITING_4 (collapsing underground)
        },
        {
            "nr": 23,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 104,
            "y": 100,
            "health": 10000,
            "state": 9,  # OpenSHC UST_WORKING_9 (going underground)
        },
        {
            "nr": 24,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 105,
            "y": 100,
            "health": 10000,
            "state": 1,
            "tunnelerFinishedDigging": 2,
        },
        # Slot 2 visible tunnelers: above-ground, explicitly revealed, or actively fighting
        {
            "nr": 30,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 200,
            "y": 200,
            "health": 10000,
            "state": 1,
        },
        {
            "nr": 31,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 105,
            "y": 105,
            "health": 10000,
            "state": 3,
            "revealed": True,
        },
        {
            "nr": 32,
            "owner": 2,
            "type": facts.TUNNELER,
            "x": 106,
            "y": 106,
            "health": 10000,
            "state": 106,
            "underground": True,
        },
    ]
    raw_hazards = [
        {"x": 101, "y": 101, "kind": "killing_pit", "owner": 1, "triggered": False},
        {"x": 250, "y": 250, "kind": "killing_pit", "owner": 2, "triggered": False},
        {"x": 251, "y": 251, "kind": "pitch_ditch", "owner": 2, "triggered": False},
        {"x": 252, "y": 252, "kind": "fire", "owner": 2, "triggered": False},
    ]

    sv = build_seat_view(
        raw_view,
        raw_units,
        keeps,
        me=1,
        fairness="fair_human_strict",
        raw_hazards=raw_hazards,
    )

    # FFA team == 0: slot 2 MUST be an enemy, NEVER an ally!
    assert dict(sv.allies) == {}
    assert set(sv.enemies.keys()) == {2}
    assert sv.own_economy.buildings[facts.KILLING_PIT] == 3
    assert sv.own_economy.buildings[facts.PITCH_DITCH] == 2

    # Hidden traps (67 & 68) MUST be stripped from slot 2's visible_buildings and hazards!
    enemy_bldgs = sv.enemies[2].visible_buildings
    assert facts.KILLING_PIT not in enemy_bldgs
    assert facts.PITCH_DITCH not in enemy_bldgs
    assert enemy_bldgs[1] == 4 and enemy_bldgs[41] == 1
    assert [(h.owner, h.kind) for h in sv.visible_hazards] == [
        (1, "killing_pit"),
        (2, "fire"),
    ]

    # Hidden assassin (10) AND all unrevealed underground tunnelers (20..24) MUST be stripped!
    visible_enemy_nrs = {u.nr for u in sv.visible_enemy_units()}
    assert visible_enemy_nrs == {11, 30, 31, 32}
    for hidden_nr in (10, 20, 21, 22, 23, 24):
        assert hidden_nr not in visible_enemy_nrs

    # Domain snapshot projection must also contain zero hidden enemy entities.
    snap = sv.to_domain_snapshot()
    snap_enemy_uids = {e.ref.uid for e in snap.entities if e.owner == 2}
    assert snap_enemy_uids == {11, 30, 31, 32}

    # Counter-check: positive team == 1 teammates remain allies and see each other's traps & tunnelers.
    sv_team = build_seat_view(
        _ffa_raw_view({1: 1, 2: 1}),
        raw_units,
        keeps,
        me=1,
        fairness="fair_human_strict",
        raw_hazards=raw_hazards,
    )
    assert set(sv_team.allies.keys()) == {2}
    assert dict(sv_team.enemies) == {}
    assert sv_team.allies[2].visible_buildings[facts.KILLING_PIT] == 9
    assert sv_team.allies[2].visible_buildings[facts.PITCH_DITCH] == 7
    assert {u.nr for u in sv_team.visible_ally_units()} == {10, 11, 20, 21, 22, 23, 24, 30, 31, 32}


def test_run_py_ffa_team_zero_never_treats_opponents_as_allies():
    import test_run as stand_in

    from ai import run as ai_run

    table = ai_run.building_table()
    cfg = EngineBridgeConfig(
        enabled=True,
        fairness_profile="fair_human_strict",
        wits_tier="standard",
    )
    bridge = stand_in.Bridge(keeps={1: (100, 100), 2: (200, 200)})
    player = ai_run.Player(
        send=bridge,
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=2,
        engine_config=cfg,
    )
    ffa_view = {
        "view": ai_run.MATCH_VIEW,
        "tick": 100,
        "seed": 42,
        "map": "FFA Arena",
        "buildings": {"1:41": 1, "1:67": 5, "1:68": 4, "2:41": 1, "2:67": 2},
        "units": {"1:1": 4, "2:1": 4},
        "players": [
            {
                "slot": 1,
                "team": 0,
                "ai_type": 0,
                "current_ai": 0,
                "human_entry": 1,
                "gold": 5000,
                "goods": [0] * 24,
                "population": 4,
                "housing": 10,
            },
            {
                "slot": 2,
                "team": 0,
                "ai_type": 0,
                "current_ai": ai_run.HER_COMPUTER,
                "human_entry": 1,
                "gold": 2000,
                "goods": [0] * 24,
                "population": 4,
                "housing": 10,
            },
        ],
    }

    # enforce_fairness_view must strip slot 1's killing pits (67) and pitch (68) when both are team 0.
    clean = player.enforce_fairness_view(ffa_view)
    assert "1:67" not in clean["buildings"]
    assert "1:68" not in clean["buildings"]
    assert clean["buildings"]["2:67"] == 2

    # Player.take() must set self._allies == () when both seats have team == 0.
    player.slot = 2
    player.take(clean)
    assert player._allies == ()

    # run.allies() must return empty ally lists for team == 0 solo players.
    assert ai_run.allies(ffa_view) == {1: [], 2: []}

    # Counter-check: positive team == 1 pairs teammates properly.
    team_view = dict(
        ffa_view,
        players=[dict(p, team=1) for p in ffa_view["players"]],
    )
    assert ai_run.allies(team_view) == {1: [2], 2: [1]}
    clean_team = player.enforce_fairness_view(team_view)
    assert clean_team["buildings"]["1:67"] == 5
    assert clean_team["buildings"]["1:68"] == 4

    # Seats.glance() must NOT let seat 1's storm shorten seat 2's cooldown when both are team 0.
    class FakeFront:
        def __init__(self, storms: bool) -> None:
            self.storms = storms

    class FakeSeatPlayer:
        def __init__(self, fronts: dict) -> None:
            self.fronts = fronts
            self.board = {}
            self.roads = None
            self.match_cache = None
            self.between = None
            self.press = None
            self.stopped = False

        def glance(self, _v) -> None:
            pass

    now = [10.0]

    def fake_clock() -> float:
        now[0] += 1.0
        return now[0]

    seats_obj = ai_run.Seats(
        make=lambda _p, _h, _s: FakeSeatPlayer({}),
        say=lambda _m: None,
        fresh=lambda: ffa_view,
        clock=fake_clock,
    )
    p1 = FakeSeatPlayer({1: FakeFront(storms=True)})
    p2 = FakeSeatPlayer({2: FakeFront(storms=False)})
    seats_obj.players = {1: p1, 2: p2}
    seats_obj._team_of = {1: 0, 2: 0}
    seats_obj.glance()
    # Seat 1 has a storm -> IN_A_STORM cooldown; Seat 2 has NO storm and team 0 != ally -> 1.0x cooldown.
    assert seats_obj.next_glance[1] < seats_obj.next_glance[2]


# ---------------------------------------------------------------------------
# 3. Astra P0 #5 & Opus P1: --frozen read-only YieldMemory & multi-seat merge
# ---------------------------------------------------------------------------


def _make_month_close_inputs(ai_run):
    view = {
        "view": ai_run.MATCH_VIEW,
        "tick": 1600,
        "seed": 99,
        "map": "Test Map",
        "buildings": {"2:32": 2, "2:41": 1},
        "units": {"2:13": 2},
        "players": [
            {
                "slot": 2,
                "team": 0,
                "goods": [0] * 24,
                "population": 8,
                "housing": 16,
                "tax_level": 3,
                "rations": 2,
                "popularity": 6000,
            }
        ],
    }
    picture = {
        "goods": {ai_run.works.FRUIT: 20},
        "buildings": {},
        "workers": {},
        "fear_level": 0,
    }
    return view, picture


def test_frozen_player_reads_prior_yield_memory_without_mutating_or_writing(tmp_path):
    from ai import run as ai_run

    ym_path = tmp_path / "yield_memory.json"
    seed_mem = YieldMemory()
    seed_mem.observe(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0, 25.0, workers=10.0)
    seed_mem.save(str(ym_path))

    before_bytes = ym_path.read_bytes()
    before_mtime_ns = ym_path.stat().st_mtime_ns

    table = ai_run.building_table()
    player = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=2,
        frozen=True,
        yield_memory_path=str(ym_path),
    )
    player.slot = 2

    # 1a. Astra P1 #11: Frozen player MUST ignore unpinned mutable disk `yield_memory_path`!
    assert player.yield_mem.cell_count() == 0

    # 1b. Explicitly pinned immutable `frozen_prior` matching (balance, policy) IS loaded read-only!
    pinned_player = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=2,
        frozen=True,
        yield_memory_path=str(ym_path),
        frozen_prior={
            "balance_fingerprint": ai_run.corpus.balance_fingerprint(player.rules),
            "policy_fingerprint": player._policy_fingerprint(),
            "yield_memory": YieldMemory.load(str(ym_path)),
        },
    )
    pinned_player.slot = 2
    assert pinned_player.yield_mem.cell_count() == 1
    prior_val = pinned_player.yield_mem.prior(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0)
    est_val = pinned_player.yield_mem.estimate(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0)
    assert est_val != pytest.approx(prior_val)
    loaded_snapshot = pinned_player.yield_mem.to_dict()

    # 2. close_month() in frozen mode MUST NOT call yield_mem.observe() or mutate in-memory cells!
    pinned_player.prices = {ai_run.works.FRUIT: 4.0, ai_run.works.WOOD: 1.0}
    pinned_player.buying = {ai_run.works.WOOD: 4.0}
    pinned_player.staff = {**dict.fromkeys(ai_run.works.CHAINS, 0), ai_run.works.FRUIT: 2}
    pinned_player.made = {ai_run.works.FRUIT: 20}
    pinned_player.bought = {}
    pinned_player.month_goods = {}
    view, picture = _make_month_close_inputs(ai_run)
    pinned_player.close_month(view, picture, True)
    assert pinned_player.yield_mem.to_dict() == loaded_snapshot

    # 3. closing() in frozen mode MUST NOT write or touch yield_memory.json on disk!
    pinned_player.closing()
    player.closing()
    assert ym_path.read_bytes() == before_bytes
    assert ym_path.stat().st_mtime_ns == before_mtime_ns

    # 4. Frozen player with a non-existent path MUST NOT create any file on disk!
    missing_path = tmp_path / "never_created" / "yield_memory.json"
    p_missing = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=2,
        frozen=True,
        yield_memory_path=str(missing_path),
    )
    p_missing.slot = 2
    p_missing.prices = {ai_run.works.FRUIT: 4.0, ai_run.works.WOOD: 1.0}
    p_missing.staff = {**dict.fromkeys(ai_run.works.CHAINS, 0), ai_run.works.FRUIT: 2}
    p_missing.made = {ai_run.works.FRUIT: 20}
    p_missing.bought = {}
    p_missing.month_goods = {}
    p_missing.close_month(view, picture, True)
    p_missing.closing()
    assert not missing_path.exists()


def test_two_unfrozen_seats_merge_yield_memory_without_clobbering_or_double_counting(tmp_path):
    from ai import run as ai_run

    ym_path = tmp_path / "shared_yield_memory.json"
    # Pre-existing baseline D0 on disk: Wood with weight=4.0, observed=10.0 (weighted_sum=40.0)
    baseline = YieldMemory()
    baseline.observe(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0, 10.0, workers=4.0)
    baseline.save(str(ym_path))

    table = ai_run.building_table()
    # Both seats load the exact same baseline D0 before either closes!
    seat_a = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=1,
        frozen=False,
        yield_memory_path=str(ym_path),
    )
    seat_b = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=2,
        frozen=False,
        yield_memory_path=str(ym_path),
    )

    # Seat A learns Fruit + one more Wood month; Seat B learns Stone + one more Wood month.
    seat_a.yield_mem.observe(ai_run.corpus.VANILLA, ai_run.works.FRUIT, 15.0, 18.0, workers=2.0)
    seat_a.yield_mem.observe(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0, 20.0, workers=3.0)

    seat_b.yield_mem.observe(ai_run.corpus.VANILLA, ai_run.works.STONE, 25.0, 30.0, workers=5.0)
    seat_b.yield_mem.observe(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0, 15.0, workers=2.0)

    seat_a.closing()
    seat_b.closing()
    # Calling closing() a second time MUST be idempotent (no double-counting).
    seat_b.closing()

    reloaded = YieldMemory.load(str(ym_path))
    assert reloaded.cell_count() == 3

    wood_cell = reloaded.cell(ai_run.corpus.VANILLA, ai_run.works.WOOD, 15.0)
    fruit_cell = reloaded.cell(ai_run.corpus.VANILLA, ai_run.works.FRUIT, 15.0)
    stone_cell = reloaded.cell(ai_run.corpus.VANILLA, ai_run.works.STONE, 25.0)

    assert wood_cell is not None
    assert fruit_cell is not None
    assert stone_cell is not None

    # Exact sufficient statistics: D0 (4*10=40) + A (3*20=60) + B (2*15=30) = 130 over weight 9, 3 months!
    assert wood_cell.weight_sum == pytest.approx(9.0)
    assert wood_cell.weighted_yield_sum == pytest.approx(130.0)
    assert wood_cell.clean_months == 3

    assert fruit_cell.weight_sum == pytest.approx(2.0)
    assert fruit_cell.weighted_yield_sum == pytest.approx(36.0)
    assert fruit_cell.clean_months == 1

    assert stone_cell.weight_sum == pytest.approx(5.0)
    assert stone_cell.weighted_yield_sum == pytest.approx(150.0)
    assert stone_cell.clean_months == 1


@pytest.mark.parametrize(
    "dir_name, extra_flags, expected_frozen",
    [
        ("m_live", [], False),
        ("m_frozen", ["--frozen"], True),
    ],
    ids=["live_match_dir", "frozen_match_dir"],
)
def test_main_scopes_yield_memory_path_to_match_dir_for_both_frozen_and_live(
    monkeypatch, tmp_path, dir_name, extra_flags, expected_frozen
):
    import test_run as stand_in

    ai_run = stand_in.run
    captured: list[tuple[bool, str | None]] = []
    expected_dir = str(tmp_path / dir_name)
    v0 = stand_in.view(0, screen=41)
    v1 = stand_in.view(10, screen=14)

    with monkeypatch.context() as mp:
        orig_setattr = mp.setattr

        def _wrapped_setattr(target, name, value, *a, **kw):
            if target is ai_run and name == "Player":
                watcher_cls = value

                class RecordingWatcher(watcher_cls):
                    def __init__(self, *args, **more):
                        captured.append((bool(more.get("frozen")), more.get("yield_memory_path")))
                        super().__init__(*args, **more)

                return orig_setattr(target, name, RecordingWatcher, *a, **kw)
            return orig_setattr(target, name, value, *a, **kw)

        mp.setattr = _wrapped_setattr
        stand_in.starter_run(
            mp,
            tmp_path / ("game_" + dir_name),
            [(v0, 0), (v1, 1)],
            argv=["--slot", "2", "--match-dir", expected_dir, *extra_flags],
        )

    expected_ym_path = None if expected_frozen else os.path.join(expected_dir, "yield_memory.json")
    assert captured == [(expected_frozen, expected_ym_path)]


# ---------------------------------------------------------------------------
# 4. Opus P1: Canonical UCP3/v2 + legacy wits_tier cadence scaling in Player.due()
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "tier, expected_scale, expected_gap",
    [
        ("casual", 1.5, 60),
        ("standard", 1.0, 40),
        ("tactician", 0.75, 30),
        ("nemesis", 0.5, 20),
        ("novice", 2.0, 80),
        ("veteran", 0.75, 30),
        ("grandmaster", 0.5, 20),
    ],
)
def test_wits_tier_cadence_scaling_in_player_due(tier, expected_scale, expected_gap):
    from ai import run as ai_run

    table = ai_run.building_table()
    cfg = EngineBridgeConfig(
        enabled=True,
        fairness_profile="fair_vs_shc_ai",
        wits_tier=tier,
    )
    player = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=2,
        engine_config=cfg,
    )
    assert player.wits_cadence_scale == pytest.approx(expected_scale)

    player.slot = 2
    player.last = {"seed": 7, "map": "Green Haven", "tick": 100}
    player.led = 100
    base_view = {
        "view": ai_run.MATCH_VIEW,
        "seed": 7,
        "map": "Green Haven",
        "buildings": {"2:40": 1},
        "units": {"2:22": 4},
    }
    assert player.due(dict(base_view, tick=100 + expected_gap - 1)) is False
    assert player.due(dict(base_view, tick=100 + expected_gap)) is True


# ---------------------------------------------------------------------------
# 5. Astra Final Sign-Off P0/P1 Regression Probes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("underground_state", [3, 4, 9])
def test_runtime_sight_strips_underground_enemy_tunnelers_before_situation_read(underground_state):
    """Astra P0 #1: underground enemy tunnelers (states 3, 4, 9) must NEVER enter runtime
    `situation.read()` or appear in visible enemy units, while revealed/above-ground ones do."""
    from ai import run as ai_run

    table = ai_run.building_table()
    cfg = EngineBridgeConfig(enabled=True, fairness_profile="fair_human_strict")
    player = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _msg: None,
        slot=1,
        engine_config=cfg,
    )
    player.slot = 1
    player._allies = frozenset()

    cols = ["nr", "owner", "type", "x", "y", "health", "walk_x", "walk_y", "state", "melee_target"]
    seen_units = {
        "columns": cols,
        "rows": [
            [1, 1, 21, 100, 100, 150000, 100, 100, 1, 0],  # own lord
            [32, 1, 37, 102, 100, 100, 102, 100, 1, 0],  # own monk
            [
                700,
                2,
                5,
                106,
                100,
                100,
                106,
                100,
                underground_state,
                0,
            ],  # enemy underground tunneler
            [701, 2, 5, 108, 100, 100, 108, 100, 1, 0],  # enemy above-ground tunneler
        ],
    }
    filtered = player.enforce_fairness_units(seen_units)
    kept_nrs = [row[0] for row in filtered["rows"]]
    assert 700 not in kept_nrs
    assert 701 in kept_nrs
    # Input table / shared MatchCache must never be mutated
    assert len(seen_units["rows"]) == 4

    seen_copy = player.enforce_fairness_seen(
        {"units": seen_units, "buildings": {"columns": [], "rows": []}}
    )
    assert [row[0] for row in seen_copy["units"]["rows"]] == [1, 32, 701]


def test_commit_to_ledger_rejects_expired_intent_horizon_even_when_max_age_is_larger():
    """Astra P0 #3: bundle at tick 100 committed at tick 111 with valid_horizon_ticks=10 and
    max_age_ticks=50 must register 0 intents because valid_until=110 < 111."""
    from ai.mind.decision import MindEngine
    from ai.mind.profile import load_all_personalities
    from selfaware.execution.ledger import ActionLedger

    pack = load_all_personalities()["sovereign"]
    engine = MindEngine(pack)
    raw_view = {
        "tick": 100,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "goods": [0] * 24,
                "popularity": 7000,
                "population": 20,
                "housing": 24,
            },
            {"slot": 2, "team": 2, "goods": [0] * 24},
        ],
        "buildings": {"1:8": 1, "2:8": 1},
        "units": {"1:21": 1, "2:21": 1},
    }
    sv100 = build_seat_view(raw_view, [], {1: (100, 100), 2: (300, 300)}, me=1, load_epoch=1)
    bundle = engine.evaluate(sv100, engine.new_state(1, load_epoch=1))

    sv111 = build_seat_view(
        dict(raw_view, tick=111), [], {1: (100, 100), 2: (300, 300)}, me=1, load_epoch=1
    )
    snap111 = sv111.to_domain_snapshot(instance=1)
    ledger = ActionLedger(snap111.session)

    registered = engine.commit_to_ledger(
        bundle,
        snap111,
        ledger,
        valid_horizon_ticks=10,
        max_age_ticks=50,
    )
    assert registered == ()
    assert len(ledger.records) == 0


def test_seat_view_explicit_none_idle_and_at_ease_match_false_parity():
    """Astra P2: explicit `idle=None, at_ease=None` on stationary own unit evaluates to False."""
    raw_view = {
        "tick": 200,
        "players": [{"slot": 1, "team": 1, "goods": [0] * 24}],
        "buildings": {"1:8": 1},
        "units": {"1:22": 1},
    }
    raw_units = [
        {
            "nr": 10,
            "owner": 1,
            "type": 22,
            "x": 100,
            "y": 100,
            "walk_x": 100,
            "walk_y": 100,
            "state": 1,
            "idle": None,
            "at_ease": None,
            "unsent": None,
        }
    ]
    sv = build_seat_view(raw_view, raw_units, {1: (100, 100)}, me=1)
    assert len(sv.own_units) == 1
    assert sv.own_units[0].idle is False
    assert sv.own_units[0].at_ease is False
    assert sv.own_units[0].unsent is False


def test_cross_process_yield_memory_file_lock_merges_without_lost_updates(tmp_path):
    """Astra P1 + Opus P2: two independent OS processes reading the same baseline merge cleanly
    via OS kernel file locking (zero `time.sleep` busy-waits)."""
    import subprocess

    from ai import run as ai_run

    ym_path = tmp_path / "yield_memory.json"
    seed = YieldMemory()
    seed.observe(ai_run.corpus.VANILLA, ai_run.works.WOOD, 10.0, 10.0, workers=1.0)
    seed.save(str(ym_path))

    worker_code = (
        "import sys\n"
        "from ai import run as ai_run\n"
        "ym_path, val = sys.argv[1], float(sys.argv[2])\n"
        "p = ai_run.Player(send=lambda _c: [], table=ai_run.building_table(), "
        "read_file=lambda _n: '', say=lambda _m: None, slot=2, yield_memory_path=ym_path)\n"
        "sys.stdout.write('READY\\n'); sys.stdout.flush()\n"
        "sys.stdin.readline()\n"
        "p.yield_mem.observe(ai_run.corpus.VANILLA, ai_run.works.WOOD, 10.0, val, workers=1.0)\n"
        "p.closing('done')\n"
    )
    proc_a = subprocess.Popen(
        [sys.executable, "-c", worker_code, str(ym_path), "10.0"],
        cwd=str(REPO),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    proc_b = subprocess.Popen(
        [sys.executable, "-c", worker_code, str(ym_path), "15.0"],
        cwd=str(REPO),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert proc_a.stdout is not None and proc_b.stdout is not None
    assert proc_a.stdin is not None and proc_b.stdin is not None
    assert proc_a.stdout.readline().strip() == "READY"
    assert proc_b.stdout.readline().strip() == "READY"
    proc_a.stdin.write("go\n")
    proc_a.stdin.flush()
    proc_b.stdin.write("go\n")
    proc_b.stdin.flush()
    assert proc_a.wait(timeout=8.0) == 0
    assert proc_b.wait(timeout=8.0) == 0

    merged = YieldMemory.load(str(ym_path))
    cell = next(iter(merged._cells.values()))
    assert cell.clean_months == 3
    assert cell.weighted_yield_sum == pytest.approx(35.0)


def test_fail_closed_fairness_default_and_probe_isolation_reset():
    """6h Big-Picture fixes: Player defaults to fail-closed `fair_human_strict`, honors
    `balance_auto_probe=False`, and resets probed rules back to Vanilla on new match."""
    from ai import run as ai_run

    table = ai_run.building_table()

    # 1. Default Player (engine_config=None) fails closed with strict FairnessGate active
    p_default = ai_run.Player(
        send=lambda _c: [], table=table, read_file=lambda _n: "", say=lambda _m: None, slot=2
    )
    assert p_default.fairness_profile == "fair_human_strict"
    assert p_default.fairness_gate is not None
    raw_view = {
        "buildings": {"1:67": 4, "1:68": 3, "2:67": 2},
        "players": [{"slot": 1, "team": 0, "gold": 9999}, {"slot": 2, "team": 0, "gold": 500}],
    }
    clean = p_default.enforce_fairness_view(raw_view)
    assert "1:67" not in clean["buildings"] and "1:68" not in clean["buildings"]
    assert clean["buildings"]["2:67"] == 2
    assert "gold" not in clean["players"][0]

    # 2. balance_auto_probe=False disables probing even if probe_rules=True was passed
    cfg_no_probe = EngineBridgeConfig(
        enabled=True, fairness_profile="fair_human_strict", balance_auto_probe=False
    )
    p_no_probe = ai_run.Player(
        send=lambda _c: [],
        table=table,
        read_file=lambda _n: "",
        say=lambda _m: None,
        slot=2,
        probe_rules=True,
        engine_config=cfg_no_probe,
    )
    assert p_no_probe._probe_rules is False

    # 3. reset() clears stale probed rules back to Vanilla before the next match probes
    p_probe = ai_run.Player(
        send=lambda _c: [],
        table=table,
        read_file=lambda _n: "",
        say=lambda _m: None,
        slot=2,
        probe_rules=True,
    )
    asc = ai_run.corpus.from_rebalancer_json({"siege": {"enable_half_siege_ammo": True}})
    p_probe._set_rules(asc)
    p_probe._rules_probed = True
    assert p_probe._is_non_vanilla() is True
    p_probe.new_match()
    assert p_probe.rules is ai_run.corpus.VANILLA
    assert p_probe._rules_probed is False


def test_seat_view_hides_distant_assassin_and_underground_tunneler_for_slot_absent_from_enemy_slots():
    """Astra P0-2 regression: an enemy slot with no public presence (no keep/buildings/pop, so
    absent from `enemy_slots`) or absent from `players`/`keeps` altogether MUST still have its
    distant assassins (>20 tiles, not fighting) and underground tunnelers (states {3, 4, 9}, not
    revealed/fighting) stripped fail-closed from `visible_foreign_units`."""
    raw_view = {
        "tick": 1500,
        "players": [
            {
                "slot": 1,
                "team": 0,
                "goods": [0] * 24,
                "popularity": 5000,
                "population": 10,
                "housing": 16,
            },
            # Slot 3: empty/inactive player row with NO keep, NO buildings, NO pop/ai_type -> NOT in enemy_slots!
            {"slot": 3, "team": 0, "goods": [0] * 24},
        ],
        "buildings": {"1:41": 1},
        "units": {"1:21": 1},
    }
    keeps = {1: (100, 100)}  # neither slot 3 nor slot 4 has a keep
    raw_units = [
        # Own lord + soldier at (100, 100)
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 50000, "state": 1},
        {
            "nr": 2,
            "owner": 1,
            "type": facts.SWORDSMAN,
            "x": 101,
            "y": 100,
            "health": 10000,
            "state": 1,
        },
        # Slot 3 (absent from enemy_slots!): distant assassin (>20 tiles, not fighting) -> MUST BE HIDDEN
        {
            "nr": 301,
            "owner": 3,
            "type": facts.ASSASSIN,
            "x": 200,
            "y": 200,
            "health": 10000,
            "state": 1,
        },
        # Slot 3 (absent from enemy_slots!): underground tunnelers in states 3, 4, 9 right beside keep -> ALL HIDDEN
        {
            "nr": 302,
            "owner": 3,
            "type": facts.TUNNELER,
            "x": 102,
            "y": 100,
            "health": 10000,
            "state": 3,
        },
        {
            "nr": 303,
            "owner": 3,
            "type": facts.TUNNELER,
            "x": 103,
            "y": 100,
            "health": 10000,
            "state": 4,
        },
        {
            "nr": 304,
            "owner": 3,
            "type": facts.TUNNELER,
            "x": 104,
            "y": 100,
            "health": 10000,
            "state": 9,
        },
        # Slot 4 (absent from players AND keeps): distant assassin + underground tunneler -> ALL HIDDEN
        {
            "nr": 401,
            "owner": 4,
            "type": facts.ASSASSIN,
            "x": 220,
            "y": 220,
            "health": 10000,
            "state": 1,
        },
        {
            "nr": 402,
            "owner": 4,
            "type": facts.TUNNELER,
            "x": 105,
            "y": 100,
            "health": 10000,
            "state": 3,
        },
    ]

    sv = build_seat_view(raw_view, raw_units, keeps, me=1, fairness="fair_human_strict")
    assert 3 not in sv.enemies and 4 not in sv.enemies
    assert dict(sv.allies) == {}
    assert sv.visible_foreign_units == ()

    snap = sv.to_domain_snapshot()
    assert {e.ref.uid for e in snap.entities} == {1, 2}

    # Counter-check 1: adding a near/revealed assassin (<=20 tiles) for slot 3 reveals ONLY that unit
    near_assassin = {
        "nr": 305,
        "owner": 3,
        "type": facts.ASSASSIN,
        "x": 110,
        "y": 100,
        "health": 10000,
        "state": 1,
    }
    sv_partial = build_seat_view(
        raw_view, [*raw_units, near_assassin], keeps, me=1, fairness="fair_human_strict"
    )
    assert [u.nr for u in sv_partial.visible_foreign_units] == [305]

    # Counter-check 2: genuine positive-team ally (slot 3, team == 1 == me's team) still sees allied stealth units
    ally_view = dict(
        raw_view,
        players=[dict(p, team=1) for p in raw_view["players"]],
    )
    sv_ally = build_seat_view(ally_view, raw_units, keeps, me=1, fairness="fair_human_strict")
    assert 3 in sv_ally.allies
    assert {u.nr for u in sv_ally.visible_foreign_units} == {301, 302, 303, 304}
