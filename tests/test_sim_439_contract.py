"""Offline tests for Issue #439 (OpenSHC Headless Fast Simulator harness).

Covers:
1. ``tools.sim.contract``: SimBackend protocol, exact ``ai/eye/eye.lua`` JSON schema parity,
   ``ai/hands/hands.py`` command validation & reply parsing compatibility, parallel worker
   isolation layouts.
2. ``tools.sim.openshc_probe``: Read-only verification against real ``S:\\Projects\\UCP\\OpenSHC``
   (skips cleanly when OpenSHC is absent on CI), verifying exact C++ anchors, coverage metrics,
   and non-invasive CMake headless blueprint generation.
3. ``tools.sim.fast_ucp_backend``: Phase 1 UCP3 acceleration config synthesis (``timeprovider``
   ``noLimiter`` + ``graphicsApiReplacer`` zero-vsync/continueOutOfFocus), worker workspace
   materialization, and strict dry-run launch guard (NEVER spawns Stronghold Crusader).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from tools.sim.contract import (
    BRIDGE_COMMANDS,
    EYE_GOLD_GOODS_INDEX,
    EYE_GOODS_COUNT,
    EYE_PLAYER_SLOTS,
    IN_MATCH_VIEW,
    DryRunSimBackend,
    MatchRules,
    PlayerSnapshot,
    SeatSpec,
    SimBackend,
    ViewSnapshot,
    plan_parallel_workers,
    validate_bridge_commands,
)
from tools.sim.fast_ucp_backend import (
    FastUcpConfig,
    FastUcpSimBackend,
    format_dry_run_summary,
    probe_ucp_acceleration_modules,
)
from tools.sim.openshc_probe import (
    DEFAULT_OPENSHC_DIR,
    HEADLESS_HOOK_SPECS,
    generate_headless_cmake_overlay,
    probe_openshc,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
HAS_OPENSHC = (DEFAULT_OPENSHC_DIR / "src" / "OpenSHC" / "Global" / "WinMain.cpp").is_file()


def _load_samurai_hands():
    spec = importlib.util.spec_from_file_location(
        "samurai_hands_sim439", REPO_ROOT / "ai" / "hands" / "hands.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bridge_commands_match_samurai_hands_verbatim():
    hands = _load_samurai_hands()
    assert BRIDGE_COMMANDS == hands.COMMANDS


def test_dry_run_backend_contract_and_eye_json_roundtrip():
    seats = (
        SeatSpec(slot=1, controller="samurai", ai_lord=16, team=1),
        SeatSpec(slot=2, controller="ai", ai_lord=8, team=2),
    )
    rules = MatchRules(game_intensity=1, advantage_balance=3, seed=439439)

    with DryRunSimBackend() as backend:
        assert isinstance(backend, SimBackend)
        caps = backend.capabilities()
        assert caps.is_real_engine is False
        assert caps.headless_no_render is True
        assert caps.uncapped_tick_rate is True

        snap0 = backend.start_match("The Valley", 2000, seats, rules)
        assert snap0.tick == 1
        assert snap0.view == IN_MATCH_VIEW
        assert snap0.map == "The Valley"
        assert snap0.seed == 439439
        assert snap0.write == snap0.written == 1
        assert len(snap0.players) == EYE_PLAYER_SLOTS
        assert snap0.players[0].human_entry == 1
        assert snap0.players[0].current_ai == 16
        assert snap0.players[0].ai_type == 0
        assert snap0.players[0].gold == 2000
        assert len(snap0.players[0].goods) == EYE_GOODS_COUNT
        assert snap0.players[1].human_entry == -1
        assert snap0.players[1].current_ai == 8
        assert snap0.players[1].ai_type == 9
        assert snap0.buildings["1:41"] == 1
        assert snap0.units["2:1"] == 1

        # Exact round-trip through eye.json wire format and hands.seat() compatibility.
        raw = snap0.to_eye_json()
        parsed_dict = json.loads(raw)
        assert parsed_dict["write"] == parsed_dict["written"]
        assert parsed_dict["players"][0]["goods"][EYE_GOLD_GOODS_INDEX] == 2000
        hands = _load_samurai_hands()
        assert hands.seat(parsed_dict["players"][0]) == "held"
        assert hands.seat(parsed_dict["players"][1]) == "computer"
        assert hands.seat(parsed_dict["players"][2]) is None
        assert ViewSnapshot.from_eye_json(raw) == snap0

        # Step 450 ticks -> tick 451 -> week 2, month 0, year 0.
        snap1 = backend.step_ticks(450)
        assert snap1.tick == 451
        assert snap1.week == 2
        assert snap1.month == 0
        assert snap1.year == 0
        assert snap1.write == 2

        # Submit real hands.py commands and verify hands.py parsers accept replies.
        replies = backend.submit_commands(
            [
                {"player": 1, "kosten": {"typ": 3}},
                {"player": 1, "baue": {"mapper": 51, "x": 200, "y": 200, "groesse": 3}},
                {"poke": 0x0191DE14, "wert": 1},
            ]
        )
        assert hands.wood_cost(replies) == 0
        assert any("BAUE Tick 451" in line and "abgesetzt=true" in line for line in replies)
        assert any("POKE 0x0191DE14" in line for line in replies)


def test_validate_bridge_commands_rejects_unknown_and_invalid_player():
    assert validate_bridge_commands(
        [
            {"player": 1, "werbe": {"typ": 70, "gebaeude": 0}},
            {"peek": 0x00617228, "worte": 25, "kurz": True},
            {"poke": 0x0191DE14, "wert": 1},
        ]
    ) == ["werbe", "peek", "poke"]
    with pytest.raises(ValueError, match="known bridge command word"):
        validate_bridge_commands([{"not_a_real_command": 1}])
    with pytest.raises(ValueError, match="unexpected top-level keys"):
        validate_bridge_commands([{"poke": 0x0191DE14, "wert": 1, "bogus": 2}])
    with pytest.raises(ValueError, match="invalid player slot"):
        validate_bridge_commands([{"player": 9, "gebaeude": {"typ": 41}}])


def test_view_snapshot_rejects_torn_write_and_bad_keys():
    players = tuple(PlayerSnapshot(slot=i) for i in range(1, EYE_PLAYER_SLOTS + 1))
    with pytest.raises(ValueError, match="torn snapshot"):
        ViewSnapshot(
            write=5,
            written=4,
            tick=10,
            view=IN_MATCH_VIEW,
            map="Green Haven",
            seed=1,
            week=0,
            month=0,
            year=0,
            max_units=0,
            building_slots=0,
            players=players,
            units={},
            buildings={},
        )
    with pytest.raises(ValueError, match="owner:type"):
        ViewSnapshot(
            write=1,
            tick=10,
            view=IN_MATCH_VIEW,
            map="Green Haven",
            seed=1,
            week=0,
            month=0,
            year=0,
            max_units=0,
            building_slots=0,
            players=players,
            units={"badkey": 1},
            buildings={},
        )


def test_parallel_worker_layouts_are_strictly_disjoint(tmp_path: Path):
    layouts = plan_parallel_workers(tmp_path, 4)
    assert len(layouts) == 4
    assert len({w.root_dir for w in layouts}) == 4
    assert len({w.command_file for w in layouts}) == 4
    assert len({w.eye_file for w in layouts}) == 4
    assert len({w.ucp_config_file for w in layouts}) == 4
    assert len({w.ipc_pipe_name for w in layouts}) == 4
    assert len({w.mutex_bypass_tag for w in layouts}) == 4


def test_fast_ucp_backend_dry_run_and_safety_guard(tmp_path: Path):
    # Live launch without explicit allow_launch=True must fail fast.
    with pytest.raises(ValueError, match="allow_launch=True"):
        FastUcpConfig(
            game_dir=tmp_path / "game",
            worker_root=tmp_path / "workers",
            dry_run=False,
            allow_launch=False,
        )

    cfg = FastUcpConfig(
        game_dir=tmp_path / "game",
        worker_root=tmp_path / "workers",
        worker_id=2,
        target_speed=1100,
        limiter_type="noLimiter",
        vsync=False,
        continue_out_of_focus="continue",
        enable_openshc_headless_dll=True,
        dry_run=True,
    )
    overrides = cfg.to_ucp_extension_overrides()
    assert overrides["timeprovider"]["config"]["limiterType"] == "noLimiter"
    assert overrides["graphicsApiReplacer"]["config"]["window"]["continueOutOfFocus"] == "continue"
    assert overrides["graphicsApiReplacer"]["config"]["graphic"]["vsync"] is False
    assert overrides["OpenSHC-Headless"]["config"]["skipRenderMap"] is True

    yaml_text = cfg.render_ucp_config_yaml()
    assert 'limiterType: "noLimiter"' in yaml_text
    assert "vsync: false" in yaml_text
    assert "skipRenderMap: true" in yaml_text

    with FastUcpSimBackend(cfg) as backend:
        paths = backend.prepare_worker_workspace(write_files=True)
        assert paths["ucp_config"].is_file()
        assert paths["command_file"].read_text(encoding="ascii") == "{}"

        seats = (
            SeatSpec(slot=1, controller="samurai", ai_lord=16, team=1),
            SeatSpec(slot=2, controller="ai", ai_lord=1, team=2),
        )
        assert backend.render_seats_file(seats) == "1:16\n"

        snap = backend.start_match("Cyclades", 2000, seats)
        assert snap.tick == 1
        snap2 = backend.step_ticks(200)
        assert snap2.tick == 201
        assert snap2.week == 1

        packet = backend.build_bridge_packet([{"player": 1, "kosten": {"typ": 3}}], start_id=10)
        assert packet == {"id": 11, "befehle": [{"player": 1, "kosten": {"typ": 3}, "id": 10}]}

        summary = json.loads(format_dry_run_summary(cfg))
        assert summary["capabilities"]["uncapped_tick_rate"] is True
        assert summary["capabilities"]["is_real_engine"] is False
        assert "--openshc-headless" in summary["launch_command"]


@pytest.mark.skipif(not HAS_OPENSHC, reason="Local OpenSHC checkout not present (CI)")
def test_openshc_probe_against_real_checkout(tmp_path: Path):
    report = probe_openshc(DEFAULT_OPENSHC_DIR)
    assert report.total_resolvers > 3000
    assert report.implemented_in_worktree > 3000
    assert 85.0 <= report.coverage_pct_worktree <= 100.0
    assert report.globals_total >= 800
    assert report.data_asm_present is True
    assert len(report.anchors) == len(HEADLESS_HOOK_SPECS)

    by_name = {a.name: a for a in report.anchors}
    # Core simulation + entry anchors must be resolved with exact addresses.
    for required_cpp in (
        "WinMain",
        "processGameTick",
        "processSingleTimeTick",
        "initializeDirectDraw",
        "initMiles",
        "queueCommand",
        "processWaitingCommands",
        "checkSkirmishGameDefeat",
    ):
        anchor = by_name[required_cpp]
        assert anchor.implemented_in_worktree is True, f"{required_cpp} should be implemented"
        assert anchor.cpp_location is not None
        assert anchor.resolver_location is not None

    # WinMain bypass line numbers must be detected accurately.
    for key in (
        "single_instance_mutex",
        "init_miles",
        "determine_ticks",
        "process_game_tick",
        "render_map",
        "render_blt_and_flip",
        "wait_message_stall",
    ):
        assert report.winmain_markers.get(key, 0) > 0, f"missing WinMain marker {key}"

    # Verify non-invasive CMake headless overlay blueprint generation.
    shim_cpp = REPO_ROOT / "tools" / "sim" / "openshc_headless_shim.cpp"
    assert shim_cpp.is_file()
    cmake_text = generate_headless_cmake_overlay(DEFAULT_OPENSHC_DIR, shim_cpp)
    assert "OPENSHC_HEADLESS=1" in cmake_text
    assert "OpenSHC_Headless_DLL" in cmake_text
    assert "OpenSHC_Headless_Kernel" in cmake_text
    assert "MACRO_FUNCTION_RESOLVER_EXT" in cmake_text

    # Also verify UCP3 module detection against S:\Projects\UCP when present.
    ucp_modules = probe_ucp_acceleration_modules(DEFAULT_OPENSHC_DIR.parent)
    assert ucp_modules["timeprovider"]["marker_verified"] is True
    assert ucp_modules["graphicsApiReplacer"]["marker_verified"] is True
