"""Wave 10 Lane D verification suite:
1. P0.1: `SAMURAI_REQUIRE_NATIVE=1` process-global env isolation (`tools/league/live_batch.py`).
2. P0.8: OpenSHC exclusive array bounds (`ai/eye/eye.lua` & `bridge/villagestudio/logik.lua`),
   deferred command queue bounds (depth/retries/age), and `samurai-kern` explicit opt-in &
   exact version-181 ABI activation guard + test-export lockdown.
3. P0.9: `tools/league/verify_install.py` fail-closed competitive league readiness (`ready=False`)
   on active bridge drift and structured actionable findings on bundled fallback drift.
4. Opus #9: Balance-aware `tools/creator.py` (`simulate-switches`, dead-knob `validate`, `diff`).
5. Opus #12: OpenSHC-grounded `tools/shc_kb.py` mechanic topics (`forest`, `ring`, `staging`).
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest

from ai import _native
from ai.mind.profile import load_all_personalities, validate_pack
from tools import creator, shc_kb
from tools.league import live_batch
from tools.league.verify_install import (
    FAIR_AUSGLEICH_VALUE,
    audit_bridge_files,
    verify_install,
)

REPO = Path(__file__).resolve().parent.parent
EYE_LUA = REPO / "ai" / "eye" / "eye.lua"
LOGIK_LUA = REPO / "bridge" / "villagestudio" / "logik.lua"


# ---------------------------------------------------------------------------
# 1. P0.1 — League Batch Env & sys.path Isolation (`tools/league/live_batch.py`)
# ---------------------------------------------------------------------------


def test_p01_scoped_live_batch_env_restores_on_normal_return_and_exception(monkeypatch):
    """`_scoped_live_batch_env` never mutates `SAMURAI_REQUIRE_NATIVE` globally and
    unconditionally restores all modified env keys and `sys.path` on return or exception."""
    monkeypatch.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
    monkeypatch.setenv("SAMURAI_DISABLE_NATIVE", "1")
    monkeypatch.setenv("SHC_INSTANZ", "prior-instance")
    monkeypatch.delenv("SELFAWARE_WORKSPACE", raising=False)
    monkeypatch.delenv("SELFAWARE_VILLAGE_STUDIO_PATH", raising=False)
    orig_path = list(sys.path)
    fake_src = REPO / "nonexistent_wave10_src_marker"

    with live_batch._scoped_live_batch_env(
        instance="hillclimb-vanilla",
        vs_path=Path("X:/fake/vs"),
        src_dir=fake_src,
    ):
        assert "SAMURAI_REQUIRE_NATIVE" not in os.environ
        assert os.environ["SHC_INSTANZ"] == "hillclimb-vanilla"
        assert os.environ["SELFAWARE_WORKSPACE"] == str(live_batch.REPO_ROOT)
        assert os.environ["SELFAWARE_VILLAGE_STUDIO_PATH"] == str(Path("X:/fake/vs"))
        assert str(fake_src) in sys.path

    assert "SAMURAI_REQUIRE_NATIVE" not in os.environ
    assert os.environ["SHC_INSTANZ"] == "prior-instance"
    assert "SELFAWARE_WORKSPACE" not in os.environ
    assert "SELFAWARE_VILLAGE_STUDIO_PATH" not in os.environ
    assert sys.path == orig_path

    # Exception path must restore identically
    with pytest.raises(RuntimeError, match="boom"):
        with live_batch._scoped_live_batch_env(
            instance="hillclimb-ascension",
            vs_path=Path("X:/fake/vs2"),
            src_dir=fake_src,
        ):
            assert os.environ["SHC_INSTANZ"] == "hillclimb-ascension"
            assert "SAMURAI_REQUIRE_NATIVE" not in os.environ
            raise RuntimeError("boom")

    assert "SAMURAI_REQUIRE_NATIVE" not in os.environ
    assert os.environ["SHC_INSTANZ"] == "prior-instance"
    assert "SELFAWARE_WORKSPACE" not in os.environ
    assert "SELFAWARE_VILLAGE_STUDIO_PATH" not in os.environ
    assert sys.path == orig_path


def test_p01_league_and_gauntlet_batches_never_leak_require_native_but_pass_to_child(
    tmp_path, monkeypatch
):
    """Both `run_live_league_batch` and `run_live_gauntlet_batch` keep process-global
    `SAMURAI_REQUIRE_NATIVE` clean across normal runs and exceptions while passing
    `SAMURAI_REQUIRE_NATIVE=1` explicitly to child `ai/run.py` subprocesses."""
    import subprocess as sp_mod

    monkeypatch.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
    monkeypatch.setenv("SAMURAI_DISABLE_NATIVE", "1")
    monkeypatch.delenv("SHC_INSTANZ", raising=False)
    monkeypatch.delenv("SELFAWARE_WORKSPACE", raising=False)
    monkeypatch.delenv("SELFAWARE_VILLAGE_STUDIO_PATH", raising=False)
    orig_path = list(sys.path)

    inst_dir = tmp_path / "inst"
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    permit = tmp_path / "permit.json"
    permit.write_text(json.dumps({"remaining": 5, "verbraucht": False}), encoding="utf-8")

    child_envs: list[dict[str, str]] = []

    class _FakeProc:
        def __init__(self, pid: int) -> None:
            self.pid = pid

        def poll(self):
            return None

        def terminate(self):
            pass

        def wait(self, timeout=None):
            return 0

        def kill(self):
            pass

    class _FakeChannel:
        def freigeben(self):
            pass

    fake_shc = ModuleType("selfaware.game.ucp.shc")
    fake_shc.HAUPTMENUE = 1
    fake_shc.share_channel = lambda: _FakeChannel()
    fake_shc.zustand = lambda: {"ansicht": 1}
    fake_shc.menue = lambda: None

    def _fake_popen(cmd, **kwargs):
        cmd_s = [str(x) for x in cmd]
        if any("ai" in p and "run.py" in p for p in cmd_s):
            child_envs.append(dict(kwargs.get("env") or {}))
            raise RuntimeError("stop_after_child_spawn")
        # Game process: create ucp3.log with both ready markers
        (inst_dir / "ucp3.log").write_text(
            "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
        )
        return _FakeProc(1111)

    monkeypatch.setitem(sys.modules, "selfaware.game.ucp.shc", fake_shc)
    if "selfaware.game.ucp" in sys.modules:
        monkeypatch.setattr(sys.modules["selfaware.game.ucp"], "shc", fake_shc, raising=False)
    monkeypatch.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
    monkeypatch.setattr(
        live_batch,
        "run_batch_preflight",
        lambda *_a, **_k: {
            "ok": True,
            "errors": (),
            "warnings": (),
            "observed_ausgleich": 3,
            "observed_freeze_learning": True,
            "observed_balance_mode": "vanilla",
            "artifact_hashes": {"logik.lua": "mock_hash", "eye.lua": "mock_hash"},
        },
    )
    monkeypatch.setattr(live_batch, "verify_existing_permit", lambda _p: None)
    monkeypatch.setattr(live_batch, "_place_pid_window_async", lambda _pid, _i: None)
    monkeypatch.setattr(live_batch, "MENU_SETTLE_MEDIUM_S", 0.0)
    monkeypatch.setattr(live_batch, "MENU_SETTLE_LONG_S", 0.0)
    monkeypatch.setattr(live_batch, "MENU_SETTLE_BRIEF_S", 0.0)
    monkeypatch.setattr(live_batch, "MENU_SETTLE_SHORT_S", 0.0)
    monkeypatch.setattr(sp_mod, "Popen", _fake_popen)

    # 1. League batch raises inside child launch -> child got SAMURAI_REQUIRE_NATIVE=1,
    #    parent env & sys.path stay 100% clean!
    with pytest.raises(RuntimeError, match="stop_after_child_spawn"):
        live_batch.run_live_league_batch(
            instance="test-league-inst",
            out_dir=tmp_path / "league_out",
            vs_path=tmp_path / "vs",
            modes=("1v1",),
            max_matches=2,
            permit_path=permit,
            base_seed=1001,
            allow_dirty=True,
        )
    assert len(child_envs) == 1
    assert child_envs[0].get("SAMURAI_REQUIRE_NATIVE") == "1"
    assert "SAMURAI_REQUIRE_NATIVE" not in os.environ
    assert "SHC_INSTANZ" not in os.environ
    assert "SELFAWARE_WORKSPACE" not in os.environ
    assert "SELFAWARE_VILLAGE_STUDIO_PATH" not in os.environ
    assert sys.path == orig_path

    # 2. Gauntlet batch raises inside child launch -> child got SAMURAI_REQUIRE_NATIVE=1,
    #    parent env & sys.path stay 100% clean!
    with pytest.raises(RuntimeError, match="stop_after_child_spawn"):
        live_batch.run_live_gauntlet_batch(
            instance="test-gauntlet-inst",
            out_dir=tmp_path / "gauntlet_out",
            vs_path=tmp_path / "vs2",
            stages=None,
            max_matches=1,
            permit_path=permit,
            base_seed=2002,
            allow_dirty=True,
        )
    assert len(child_envs) == 2
    assert child_envs[1].get("SAMURAI_REQUIRE_NATIVE") == "1"
    assert "SAMURAI_REQUIRE_NATIVE" not in os.environ
    assert "SHC_INSTANZ" not in os.environ
    assert "SELFAWARE_WORKSPACE" not in os.environ
    assert "SELFAWARE_VILLAGE_STUDIO_PATH" not in os.environ
    assert sys.path == orig_path


def test_p01_intentional_require_native_still_fails_when_native_disabled(monkeypatch):
    """Explicit `SAMURAI_REQUIRE_NATIVE=1` with `SAMURAI_DISABLE_NATIVE=1` MUST still fail."""
    from tests import test_rust_native_equivalence as eq_mod

    monkeypatch.setenv("SAMURAI_DISABLE_NATIVE", "1")
    monkeypatch.setattr(_native, "enabled", lambda: False)

    # Without SAMURAI_REQUIRE_NATIVE -> skips cleanly
    monkeypatch.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
    with pytest.raises(pytest.skip.Exception):
        eq_mod._require_native()

    # With intentional SAMURAI_REQUIRE_NATIVE=1 -> fails closed!
    monkeypatch.setenv("SAMURAI_REQUIRE_NATIVE", "1")
    with pytest.raises(pytest.fail.Exception, match="SAMURAI_REQUIRE_NATIVE=1"):
        eq_mod._require_native()


# ---------------------------------------------------------------------------
# 2. P0.8 — Bridge Exclusive Bounds, Deferred Queue Caps & Kern Guard
# ---------------------------------------------------------------------------


def _load_eye_lua(tmp_path: Path, monkeypatch, mem: dict[int, int]):
    lupa = pytest.importorskip("lupa")
    import test_lua_perf_guards as lua_guards

    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    touched: list[int] = []

    def read_int(addr):
        touched.append(addr)
        return mem.get(addr, 0)

    core = lua.eval("{}")
    core.readInteger = read_int
    core.readSmallInteger = read_int
    core.readByte = read_int
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    env = lua_guards.make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )
    return mod, folder, touched


def test_p08_eye_lua_enforces_openshc_exclusive_bounds_and_never_reads_oob(tmp_path, monkeypatch):
    """OpenSHC `updateUnits.cpp:62-68` (< maxUnitCount, 1..2499) and `countFarms.cpp:14`
    (< maxBuildingsCount, 1..1999): eye.lua excludes index == count AND never reads slot 2500/2000."""
    import test_lua_perf_guards as lua_guards

    mem: dict[int, int] = {
        lua_guards.VIEW: lua_guards.MATCH,
        lua_guards.TICK: 100,
        lua_guards.UNITS_STATE: 5,  # exclusive -> valid slots 1..4 ONLY
        lua_guards.BUILDING_COUNT: 4,  # exclusive -> valid slots 1..3 ONLY
    }
    # Populate unit slots 1..4 (in-bounds) + slot 5 (== maxUnitCount, MUST be excluded!)
    for i in range(1, 6):
        u = lua_guards.UNITS + i * lua_guards.UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x96] = 2
        mem[u + 0x8E] = 22 if i < 5 else 75  # sentinel type 75 at exclusive boundary 5
    # Populate building slots 1..3 (in-bounds) + slot 4 (== maxBuildingsCount, MUST be excluded!)
    for i in range(1, 5):
        b = lua_guards.BUILDINGS + i * lua_guards.BUILDING_SIZE
        mem[b + 208] = 1
        mem[b + 214] = 2
        mem[b + 210] = 10 if i < 4 else 77  # sentinel type 77 at exclusive boundary 4

    mod, folder, _ = _load_eye_lua(tmp_path, monkeypatch, mem)
    mod.tick()
    snap = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap["units"] == {"2:22": 4}, f"slot == maxUnitCount leaked: {snap['units']}"
    assert snap["buildings"] == {"2:10": 3}, (
        f"slot == maxBuildingsCount leaked: {snap['buildings']}"
    )

    # Now test maximum valid counts: 2500 units & 2000 buildings
    # Valid last slots 2499 and 1999 MUST be read; OOB slots 2500 and 2000 MUST NEVER be read!
    mem[lua_guards.TICK] = 101
    mem[lua_guards.UNITS_STATE] = 2500
    mem[lua_guards.BUILDING_COUNT] = 2000
    u2499 = lua_guards.UNITS + 2499 * lua_guards.UNIT_SIZE
    mem[u2499 + 0x8C] = 2
    mem[u2499 + 0x96] = 3
    mem[u2499 + 0x8E] = 73
    u2500 = lua_guards.UNITS + 2500 * lua_guards.UNIT_SIZE
    mem[u2500 + 0x8C] = 2
    mem[u2500 + 0x96] = 3
    mem[u2500 + 0x8E] = 76  # OOB sentinel!
    b1999 = lua_guards.BUILDINGS + 1999 * lua_guards.BUILDING_SIZE
    mem[b1999 + 208] = 1
    mem[b1999 + 214] = 3
    mem[b1999 + 210] = 19
    b2000 = lua_guards.BUILDINGS + 2000 * lua_guards.BUILDING_SIZE
    mem[b2000 + 208] = 1
    mem[b2000 + 214] = 3
    mem[b2000 + 210] = 78  # OOB sentinel!

    mod.tick()
    snap2 = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap2["units"].get("3:73") == 1
    assert "3:76" not in snap2["units"], "OOB unit slot 2500 was read!"
    assert snap2["buildings"].get("3:19") == 1
    assert "3:78" not in snap2["buildings"], "OOB building slot 2000 was read!"

    # Oversized/corrupted counts (> 2500 / > 2000) are safely rejected as 0 and never read OOB!
    mem[lua_guards.TICK] = 102
    mem[lua_guards.UNITS_STATE] = 2999
    mem[lua_guards.BUILDING_COUNT] = 3500
    mod.tick()
    snap3 = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap3["max_units"] == 0 and snap3["building_slots"] == 0
    assert "3:76" not in snap3["units"] and "3:78" not in snap3["buildings"]


def test_p08_logik_exclusive_bounds_and_tausch_building_offset_plus8(tmp_path, monkeypatch):
    """Verify `logik.lua` enforces exclusive OpenSHC bounds (1..2499 / 1..1999) across
    `tausch`, `toeteAlle`, `lagebild`, `angriff`, `snap`, and `status`, and that `tausch`
    reads `maxBuildingsCount` at `0x00F98520 + 8` instead of `structCount` at `+0`."""
    pytest.importorskip("lupa")
    import test_lua_perf_guards as lua_guards

    mem: dict[int, int] = {
        lua_guards.TICK: 50,
        lua_guards.PAUSE: 0,
        lua_guards.SLOT_ICH: 2,
        lua_guards.TEAMS + 2 * 4: 1,
        lua_guards.TEAMS + 3 * 4: 2,
        lua_guards.UNITS_STATE: 2500,  # valid slots 1..2499
        lua_guards.GEBAEUDE: 1,  # structCount at +0 is 1 (would miss buildings if read!)
        lua_guards.BUILDING_COUNT: 5,  # maxBuildingsCount at +8 -> valid slots 1..4
    }
    lua_guards.populate_row_table(mem)

    # Buildings 1..4 (type 32, owner 2) + boundary slot 5 (== maxBuildingsCount) + OOB slot 2000
    for bid in (1, 2, 3, 4, 5, 2000):
        b = lua_guards.GEBAEUDE + bid * lua_guards.BUILDING_SIZE
        mem[b + 0xE4] = 1
        mem[b + 0xE6] = 32
        mem[b + 0xEA] = 2

    # Units: slot 2499 (valid), slot 2500 (OOB!)
    for uid in (10, 2499, 2500):
        u = lua_guards.UNITS + uid * lua_guards.UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x8E] = 22
        mem[u + 0x96] = 2
        mem[u + 0x2A0] = 0
        mem[u + 0x32C] = 0
        mem[u + 0xB6] = 200 * 8
        mem[u + 0xB8] = 200 * 8
        mem[u + 0xC4] = 200
        mem[u + 0xC6] = 200

    # Seat 3 assassin at unit 20 near (205, 200) -> only revealed if seat 2 soldier is in-bounds
    u20 = lua_guards.UNITS + 20 * lua_guards.UNIT_SIZE
    mem[u20 + 0x8C] = 2
    mem[u20 + 0x8E] = 73
    mem[u20 + 0x96] = 3
    mem[u20 + 0xC4] = 205
    mem[u20 + 0xC6] = 200

    lua, mod, counts, folder = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem)

    # 1. `tausche` on buildings MUST read maxBuildingsCount (+8 == 5), converting 1..4 (4 buildings),
    #    NOT structCount (+0 == 1) and NOT boundary slot 5 or OOB slot 2000!
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval('{ tausche = { was = "gebaeude", von = 32, nach = 33, spieler = 2 } }')
    )
    for bid in (1, 2, 3, 4):
        assert mem[lua_guards.GEBAEUDE + bid * lua_guards.BUILDING_SIZE + 0xE6] == 33
    assert mem[lua_guards.GEBAEUDE + 5 * lua_guards.BUILDING_SIZE + 0xE6] == 32
    assert mem[lua_guards.GEBAEUDE + 2000 * lua_guards.BUILDING_SIZE + 0xE6] == 32

    # 2. `lagebild` MUST include unit 2499 and NEVER include OOB unit 2500!
    (folder / "abzug_sp2").mkdir(parents=True, exist_ok=True)
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 2, von = {200, 200} }"))
    u_lines = (folder / "abzug_sp2" / "lagebild.txt").read_text(encoding="utf-8").splitlines()
    u_ids = {int(ln.split()[0]) for ln in u_lines[2:]}
    assert 2499 in u_ids
    assert 2500 not in u_ids

    # 3. `toeteAlle` MUST kill units 10 and 2499, NEVER touch OOB unit 2500!
    mod.handleCommand(lua.eval("{ toeteAlle = { spieler = 2 } }"))
    assert mem[lua_guards.UNITS + 10 * lua_guards.UNIT_SIZE + 0x2A0] == 1
    assert mem[lua_guards.UNITS + 2499 * lua_guards.UNIT_SIZE + 0x2A0] == 1
    assert mem[lua_guards.UNITS + 2500 * lua_guards.UNIT_SIZE + 0x2A0] == 0

    # 4. `snap` `loadOwnSoldiers` MUST respect exclusive maxUnitCount:
    #    set maxUnitCount = 15 with soldier ONLY at slot 15 (== exclusive bound) -> must NOT reveal assassin!
    mem[lua_guards.UNITS_STATE] = 15
    u15 = lua_guards.UNITS + 15 * lua_guards.UNIT_SIZE
    mem[u15 + 0x8C] = 2
    mem[u15 + 0x8E] = 22
    mem[u15 + 0x96] = 2
    mem[u15 + 672] = 0
    mem[u15 + 0xC4] = 204
    mem[u15 + 0xC6] = 200
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, snap = { 20 } }"))
    snap_lines = [m for _, m in counts["logs"] if m.startswith("SNAP ")]
    assert snap_lines == ["SNAP "], f"exclusive boundary slot 15 leaked sight: {snap_lines}"

    # 4b. Astra P0.8: With maxUnitCount=15, explicit `snap = { 14, 15, 16, 2499 }` MUST return
    # ONLY slot 14 and reject slots 15, 16, and 2499 even when populated!
    mem[lua_guards.UNITS_STATE] = 15
    for idx in (14, 15, 16, 2499):
        u_addr = lua_guards.UNITS + idx * lua_guards.UNIT_SIZE
        mem[u_addr + 0x8C] = idx
        mem[u_addr + 0x8E] = 70  # Arab Archer
        mem[u_addr + 0x96] = 2  # own seat 2
        mem[u_addr + 0xC4] = 100 + (idx % 20)
        mem[u_addr + 0xC6] = 100
        mem[u_addr + 0x2A0] = 0
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, snap = { 14, 15, 16, 2499 } }"))
    snap_explicit = [m for _, m in counts["logs"] if m.startswith("SNAP ")]
    assert len(snap_explicit) == 1
    returned_ids = [int(tok.split(",")[0]) for tok in snap_explicit[0][5:].split(";") if tok]
    assert returned_ids == [14], f"expected only [14] under maxUnitCount=15, got {returned_ids}"

    # 5. `angriff` rejects OOB unit id 2500!
    mem[lua_guards.UNITS_STATE] = 2500
    mem[lua_guards.UNITS + 2500 * lua_guards.UNIT_SIZE + 0x2A0] = 0
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = { 2500 }, ziel = 20 } }"))
    mod.everyTick()
    assert any("ANGRIFF abgelehnt: 0 eigene Einheiten" in m for _, m in counts["logs"])


def test_p08_logik_deferred_queue_bounds_depth_retries_and_age(tmp_path, monkeypatch):
    """Deferred `aufgeschoben` queue enforces max depth (64), max tick age (64), and max retries
    (16) while preserving FIFO order, effect reconciliation (`erledigt` NOT marked for dropped
    entries), and `QUITTUNG` liveness."""
    pytest.importorskip("lupa")
    import test_lua_perf_guards as lua_guards

    mem: dict[int, int] = {
        lua_guards.TICK: 1000,
        lua_guards.VIEW: lua_guards.MATCH,
        lua_guards.PAUSE: 0,
        lua_guards.SLOT_ICH: 1,
    }
    dispatched: list[tuple[int, int]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def q_cmd(_this, nr):
                dispatched.append((mem.get(lua_guards.SLOT_ICH, -1), nr))
                return 0

            return q_cmd
        return lambda *a: 0

    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Queue depth cap (64): Seat 2 holds platzFest, then send 70 deferred Seat 3 commands
    mod.handleCommand(lua.eval("{ id = 1, player = 2, werbe = { typ = 70, gebaeude = 0 } }"))
    dispatched.clear()
    counts["logs"].clear()
    batch_items = ", ".join(
        f"{{ id = {100 + i}, player = 3, werbe = {{ typ = 70, gebaeude = 0 }} }}" for i in range(70)
    )
    mod.handleCommand(lua.eval(f"{{ id = 50, befehle = {{ {batch_items} }} }}"))
    warn_overflow = [m for lvl, m in counts["logs"] if lvl == 2 and "AUFGESCHOBEN voll" in m]
    assert len(warn_overflow) == 6, f"expected 6 overflow drops beyond cap 64, got {warn_overflow}"
    assert not any(m == "QUITTUNG 50" for _, m in counts["logs"])

    # Next tick drains the 64 accepted Seat 3 commands and emits QUITTUNG 50; rejected id=169 was NOT marked erledigt!
    mem[lua_guards.TICK] = 1001
    mod.everyTick()
    assert len(dispatched) == 64
    assert any(m == "QUITTUNG 50" for _, m in counts["logs"])

    # Re-sending rejected id=169 executes (NOT falsely deduplicated as erledigt!)
    dispatched.clear()
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 51, befehle = { { id = 169, player = 3, werbe = { typ = 70, gebaeude = 0 } } } }"
        )
    )
    assert len(dispatched) == 1
    assert any(m == "QUITTUNG 51" for _, m in counts["logs"])

    # 2. Max tick age (> 64 ticks): queue a Seat 2 command while Seat 3 holds platzFest, jump +65 ticks
    dispatched.clear()
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 60, befehle = { { id = 201, player = 2, werbe = { typ = 71, gebaeude = 0 } } } }"
        )
    )
    assert not any(m == "QUITTUNG 60" for _, m in counts["logs"])
    mem[lua_guards.TICK] = 1066  # age = 65 > 64
    mod.everyTick()
    assert dispatched == [], "expired deferred command must NOT execute"
    assert any(lvl == 2 and "AUFGESCHOBEN abgelaufen" in m for lvl, m in counts["logs"])
    assert any(m == "QUITTUNG 60" for _, m in counts["logs"])

    # 3. Max retries (16): alternating Seat 2 / Seat 3 commands block tail entry across 16 ticks
    mem[lua_guards.TICK] = 1100
    mod.handleCommand(lua.eval("{ id = 70, player = 2, werbe = { typ = 70, gebaeude = 0 } }"))
    dispatched.clear()
    counts["logs"].clear()
    alt_items = ", ".join(
        f"{{ id = {300 + i}, player = {3 if i % 2 == 0 else 2}, werbe = {{ typ = 70, gebaeude = 0 }} }}"
        for i in range(18)
    )
    mod.handleCommand(lua.eval(f"{{ id = 71, befehle = {{ {alt_items} }} }}"))
    for step in range(1, 20):
        mem[lua_guards.TICK] = 1100 + step
        mod.everyTick()
    assert any(lvl == 2 and "AUFGESCHOBEN Limit" in m for lvl, m in counts["logs"])
    assert any(m == "QUITTUNG 71" for _, m in counts["logs"])
    assert len(dispatched) < 18, "tail entries hitting 16-retry cap must be dropped"


def _load_logik_with_mock_kern(
    tmp_path: Path,
    monkeypatch,
    dll_exports: dict[str, dict[str, tuple[int, object]]],
):
    """Load real `logik.lua` with a controllable mock `core.openLibraryHandle` + `exposeCode`."""
    lupa = pytest.importorskip("lupa")
    import test_lua_perf_guards as lua_guards

    folder = tmp_path / "ucp" / "villagestudio"
    mod_dir = tmp_path / "ucp" / "modules" / "villagestudio-0.1.0"
    (folder / "abzug").mkdir(parents=True, exist_ok=True)
    mod_dir.mkdir(parents=True, exist_ok=True)
    for fname in dll_exports:
        (mod_dir / fname).write_bytes(b"MZ_FAKE_KERN_DLL")
    monkeypatch.chdir(tmp_path)

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    mem: dict[int, int] = {lua_guards.TICK: 10, lua_guards.PAUSE: 0, lua_guards.SLOT_ICH: 1}
    logs: list[tuple[int, str]] = []
    open_calls: list[str] = []
    fn_by_addr: dict[int, object] = {}

    def open_lib(pfad: str):
        open_calls.append(pfad)
        fname = Path(pfad).name
        sym_map = dll_exports.get(fname, {})
        handle = lua.eval("{}")

        def get_proc(_self, sym: str):
            entry = sym_map.get(sym)
            if entry is None:
                return 0
            addr, fn = entry
            fn_by_addr[addr] = fn
            return addr

        handle.getProcAddress = get_proc
        return handle

    def expose(addr, argc, cc):
        if addr in fn_by_addr:
            return fn_by_addr[addr]
        return lambda *a: 0

    core = lua.eval("{}")
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)
    core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    core.writeSmallInteger = lambda a, v: mem.__setitem__(a, v)
    core.writeByte = lambda a, v: mem.__setitem__(a, v)
    core.openLibraryHandle = open_lib
    core.exposeCode = expose

    env = lua_guards.make_strict_env(
        lua,
        {
            "core": core,
            "INFO": 1,
            "WARNING": 2,
            "log": lambda lvl, msg: logs.append((lvl, msg)),
        },
    )
    src = LOGIK_LUA.read_text(encoding="utf-8")
    mod = lua.eval(
        "function(s, e) local c = assert(load(s, 'logik.lua', 't', e)); return c({}) end"
    )(src, env)
    return lua, mod, logs, open_calls, folder


def _valid_kern_exports(
    version: int = 181, *, omit: set[str] = frozenset(), calls: list | None = None
):
    rec = calls if calls is not None else []
    base_syms: dict[str, tuple[int, object]] = {
        "samurai_version": (0x6001, lambda: version),
        "samurai_takt": (0x6002, lambda t, s: rec.append(("takt", t, s)) or 1),
        "samurai_einheiten": (0x6003, lambda sp: rec.append(("einheiten", sp)) or 5),
        "samurai_uebernehmen": (0x6004, lambda nr: rec.append(("uebernehmen", nr)) or 1),
        "samurai_freigeben": (0x6005, lambda nr: rec.append(("freigeben", nr)) or 1),
        "samurai_auftrag": (0x6006, lambda a, n, x, y: rec.append(("auftrag", a, n, x, y)) or 1),
        "samurai_sendetakt": (0x6007, lambda: -1),
        "samurai_test_fehler": (0x6008, lambda code: rec.append(("test_fehler", code)) or -2),
    }
    return {k: v for k, v in base_syms.items() if k not in omit}


def test_p08_kern_requires_explicit_opt_in_exact_v181_full_abi_and_blocks_test_exports(
    tmp_path, monkeypatch
):
    """`samurai-kern` MUST require explicit opt-in, verify version 181 FIRST, validate every
    required takeover/release/command/send-tick export before publishing, apply identical guards
    on reload, and block `samurai_test_fehler` during normal/competitive runs."""
    monkeypatch.delenv("SAMURAI_ENABLE_KERN", raising=False)
    monkeypatch.delenv("SAMURAI_KERN_ALLOW_TEST_EXPORTS", raising=False)
    monkeypatch.delenv("SAMURAI_COMPETITIVE", raising=False)
    monkeypatch.delenv("SAMURAI_LEAGUE", raising=False)

    calls: list = []
    dlls = {
        "samurai_kern.dll": _valid_kern_exports(181, calls=calls),
        "samurai_kern_badver.dll": _valid_kern_exports(180, calls=calls),
        "samurai_kern_nover.dll": _valid_kern_exports(181, omit={"samurai_version"}, calls=calls),
        "samurai_kern_incomplete.dll": _valid_kern_exports(
            181, omit={"samurai_sendetakt", "samurai_auftrag"}, calls=calls
        ),
    }

    # 1. Startup WITHOUT opt-in: NEVER loads DLL even when present on disk!
    lua, mod, logs, open_calls, folder = _load_logik_with_mock_kern(tmp_path, monkeypatch, dlls)
    assert open_calls == [], f"kern must NOT load implicitly without opt-in: {open_calls}"
    assert any("deaktiviert" in m for _, m in logs)
    mod.everyTick()
    assert calls == []

    # Reload command WITHOUT opt-in also rejected
    logs.clear()
    mod.handleCommand(lua.eval('{ kern = { laden = "samurai_kern.dll" } }'))
    assert open_calls == []
    assert any(lvl == 2 and "Opt-in" in m for lvl, m in logs)

    # 2. Explicit opt-in rejects missing-version, wrong-version (180), and incomplete DLLs!
    for bad_dll, expected_msg in (
        ("samurai_kern_nover.dll", "samurai_version fehlt"),
        ("samurai_kern_badver.dll", "erwartet=181"),
        ("samurai_kern_incomplete.dll", "fehlende Exporte"),
    ):
        logs.clear()
        mod.handleCommand(lua.eval(f'{{ kern = {{ laden = "{bad_dll}", aktivieren = true }} }}'))
        assert any(lvl == 2 and expected_msg in m for lvl, m in logs), (bad_dll, logs)
        mod.everyTick()
        assert calls == [], f"partial/bad kern {bad_dll} must NEVER be published!"

    # 3. Valid version 181 DLL with all required exports loads cleanly when explicitly opted in!
    logs.clear()
    mod.handleCommand(lua.eval('{ kern = { laden = "samurai_kern.dll", aktivieren = true } }'))
    assert any(lvl == 1 and "geladen samurai_kern.dll, Version 181" in m for lvl, m in logs)
    mod.everyTick()
    assert ("takt", 10, 1) in calls

    # Takeover/command works
    mod.handleCommand(lua.eval("{ kern = { uebernehmen = { 42 } } }"))
    assert ("uebernehmen", 42) in calls

    # 4. Reload with bad DLL preserves previously valid kern handle!
    logs.clear()
    mod.handleCommand(
        lua.eval('{ kern = { laden = "samurai_kern_badver.dll", aktivieren = true } }')
    )
    assert any(lvl == 2 and "erwartet=181" in m for lvl, m in logs)
    calls.clear()
    mod.everyTick()
    assert ("takt", 10, 1) in calls

    # 5. Fault-injection export `samurai_test_fehler` is INACCESSIBLE in normal/competitive runs!
    logs.clear()
    calls.clear()
    mod.handleCommand(lua.eval("{ kern = { test_fehler = true } }"))
    assert any(lvl == 2 and "gesperrt" in m for lvl, m in logs)
    assert not any(c[0] == "test_fehler" for c in calls)


# ---------------------------------------------------------------------------
# 3. P0.9 — `verify_install.py` Fail-Closed Readiness & Fallback Findings
# ---------------------------------------------------------------------------


def test_p09_verify_install_fail_closed_on_active_drift_and_structured_fallback_findings(tmp_path):
    from tests.test_ucp_series_and_league import _make_synthetic_install

    canon_init = (LOGIK_LUA.parent / "init.lua").read_bytes()
    canon_logik = LOGIK_LUA.read_bytes()
    canon_eye = EYE_LUA.read_bytes()

    # Case 1: Fully synced canonical install -> ok=True AND ready=True, zero findings
    clean_dir = tmp_path / "clean_install"
    _make_synthetic_install(clean_dir, balance_mode="ascension")
    (clean_dir / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (clean_dir / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)
    (clean_dir / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True, exist_ok=True)
    (clean_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (clean_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua").write_bytes(canon_logik)
    (clean_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "eye.lua").write_bytes(canon_eye)

    rep_clean = verify_install(
        clean_dir,
        balance_mode="ascension",
        ausgleich=FAIR_AUSGLEICH_VALUE,
        competitive_league=True,
    )
    assert rep_clean.ok is True
    assert rep_clean.ready is True
    assert rep_clean.readiness_errors == ()
    assert rep_clean.bridge_audit is not None
    assert rep_clean.bridge_audit.ready is True
    assert rep_clean.bridge_audit.findings == ()

    # Case 2: Active bridge digest drift (all capabilities present, 1 comment byte altered)
    # -> MUST surface ready=False AND fail closed under competitive_league=True!
    drift_dir = tmp_path / "active_drift"
    _make_synthetic_install(drift_dir, balance_mode="ascension")
    (drift_dir / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True, exist_ok=True)
    (drift_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (drift_dir / "ucp" / "villagestudio" / "logik.lua").write_bytes(
        canon_logik + b"\n-- local drifted active copy\n"
    )
    (drift_dir / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)

    rep_soft = verify_install(drift_dir, balance_mode="ascension", ausgleich=FAIR_AUSGLEICH_VALUE)
    assert rep_soft.bridge_capabilities_ok is True
    assert rep_soft.ready is False
    assert rep_soft.bridge_audit is not None
    assert rep_soft.bridge_audit.ready is False
    assert any("differs from canonical" in e for e in rep_soft.readiness_errors)
    act_findings = [f for f in rep_soft.bridge_audit.findings if f.scope == "active"]
    assert len(act_findings) == 1
    assert act_findings[0].status == "active_digest_drift"
    assert act_findings[0].severity == "error"

    rep_comp = verify_install(
        drift_dir,
        balance_mode="ascension",
        ausgleich=FAIR_AUSGLEICH_VALUE,
        competitive_league=True,
    )
    assert rep_comp.ok is False
    assert rep_comp.ready is False
    assert any("differs from canonical" in e for e in rep_comp.errors)

    # Case 3: Active protocol-version drift -> status="active_protocol_drift", fail-closed
    proto_dir = tmp_path / "proto_drift"
    _make_synthetic_install(proto_dir, balance_mode="ascension")
    (proto_dir / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True, exist_ok=True)
    (proto_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (proto_dir / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (proto_dir / "ucp" / "villagestudio" / "eye.lua").write_text(
        "-- protocol-version: 0.9\nlocal s = '{\"game_over\":0}'\n",
        encoding="utf-8",
    )
    rep_proto = verify_install(proto_dir, balance_mode="ascension", competitive_league=True)
    assert rep_proto.ok is False
    assert rep_proto.ready is False
    assert rep_proto.bridge_audit is not None
    assert any(
        f.file == "eye.lua" and f.status == "active_protocol_drift"
        for f in rep_proto.bridge_audit.findings
    )

    # Case 4: Bundled fallback lags active (active matches canonical) -> structured finding with action
    fb_dir = tmp_path / "fallback_drift"
    _make_synthetic_install(fb_dir, balance_mode="ascension")
    (fb_dir / "ucp" / "villagestudio" / "logik.lua").write_bytes(canon_logik)
    (fb_dir / "ucp" / "villagestudio" / "eye.lua").write_bytes(canon_eye)
    (fb_dir / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True, exist_ok=True)
    (fb_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").write_bytes(canon_init)
    (fb_dir / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua").write_text(
        "-- stale fallback copy\n", encoding="utf-8"
    )
    fb_audit = audit_bridge_files(fb_dir)
    assert fb_audit.ready is True
    assert fb_audit.any_fallback_lags_active is True
    fb_findings = [f for f in fb_audit.findings if f.scope == "fallback"]
    assert len(fb_findings) == 1
    assert fb_findings[0].file == "logik.lua"
    assert fb_findings[0].status == "fallback_lagging"
    assert fb_findings[0].severity == "warning"
    assert "sync" in fb_findings[0].action


# ---------------------------------------------------------------------------
# 4. Opus #9 — Balance-Aware `creator.py` (`simulate-switches`, `validate`, `diff`)
# ---------------------------------------------------------------------------


def test_opus9_creator_simulate_switches_is_balance_aware_and_shows_all_domains(tmp_path, capsys):
    """`simulate-switches` computes live marginal payback (NOT hardcoded 12.0), emits
    economy + military + castle actions in text & JSON, and produces real Vanilla vs Ascension
    divergence across economy, castle, and military decisions."""
    packs = load_all_personalities()
    # Build a pack with payback_max_months=12 & growth_horizon_ticks=12800 (16m) where
    # Vanilla crossbow payback (~15.0m) fails while Ascension crossbow payback (~10.3m) passes,
    # and balanced castle weights so Ascension's cheaper Tower4 (25 vs 35 stone) shifts castle action!
    custom_dict = copy.deepcopy(packs["sovereign"].to_dict())
    custom_dict["id"] = "balance_probe"
    custom_dict["name"] = "Balance Probe"
    custom_dict["lobby_slot"] = "caliph"
    custom_dict["economy"]["payback_max_months"] = 12
    custom_dict["economy"]["growth_horizon_ticks"] = 12800
    custom_dict["economy"]["weapon_prod_vs_merc_bias"] = 0.70
    custom_dict["castle"]["tower_investment_bias"] = 0.90
    custom_dict["castle"]["moat_roi_multiplier"] = 1.05
    custom_dict["castle"]["enclose_perimeter_max_tiles"] = 220
    pack_path = tmp_path / "balance_probe.json"
    pack_path.write_text(json.dumps(custom_dict, indent=2), encoding="utf-8")

    pack = validate_pack(custom_dict)
    comp = creator.simulate_pack_switches_both_balances(pack)

    v_by = {r["scenario"]: r for r in comp["balances"]["vanilla"]["scenarios"]}
    a_by = {r["scenario"]: r for r in comp["balances"]["ascension"]["scenarios"]}

    # Live marginal payback MUST NOT be hardcoded 12.0 and MUST differ across Vanilla vs Ascension!
    assert v_by["boom"]["candidate_eco_payback_months"] != 12.0
    assert a_by["boom"]["candidate_eco_payback_months"] != 12.0
    assert (
        v_by["boom"]["candidate_eco_payback_months"] > a_by["boom"]["candidate_eco_payback_months"]
    )
    assert v_by["boom"]["payback_approved"] is False
    assert a_by["boom"]["payback_approved"] is True
    assert "boom" in comp["economy_action_divergent_scenarios"]
    assert v_by["boom"]["economy_action"] != a_by["boom"]["economy_action"]

    # Castle action included & balance-aware (Ascension cheaper Tower4 shifts tower_base_value)
    assert all(
        "castle_action" in r and "economy_action" in r
        for r in comp["balances"]["vanilla"]["scenarios"]
    )
    assert a_by["turtle"]["tower_base_value"] > v_by["turtle"]["tower_base_value"]
    assert "turtle" in comp["castle_action_divergent_scenarios"]
    assert v_by["turtle"]["castle_action"] != a_by["turtle"]["castle_action"]

    # Text CLI output includes Economy, Military, and Castle columns + balance divergence lines
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(pack_path), "--both-balances"]) == 0
    txt = capsys.readouterr().out
    assert "Economy" in txt and "Military" in txt and "Castle" in txt
    assert "Divergent economy action scenarios (vanilla vs ascension):" in txt
    assert "Divergent castle action scenarios (vanilla vs ascension):" in txt


def test_opus9_creator_validate_dead_knob_detector_text_json_and_strict(tmp_path, capsys):
    """`creator validate` detects dead/shadowed/contradictory knobs in text & JSON without breaking
    valid packs' exit code unless `--strict` is set."""
    packs = load_all_personalities()

    # 1. Sovereign has enclose_perimeter_max_tiles=80 (shadowed), payback masked by horizon,
    #    AND inherited telemetry-only `economy.relocate_stockpile=True` (honestly flagged!)
    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    capsys.readouterr()
    assert creator.main(["validate", str(sov_path), "--json"]) == 0
    sov_val = json.loads(capsys.readouterr().out)
    assert sov_val["valid"] is True
    knobs = {d["knob"] for d in sov_val["dead_knobs"]}
    codes = {d["code"] for d in sov_val["dead_knobs"]}
    assert "castle.enclose_perimeter_max_tiles" in knobs
    assert "enclose_perimeter_shadowed" in codes
    assert "economy.relocate_stockpile" in knobs
    assert "unimplemented_runtime_knob" in codes

    # Text output prints PASS + WARNING dead-knob lines, exit 0
    capsys.readouterr()
    assert creator.main(["validate", str(sov_path)]) == 0
    sov_txt = capsys.readouterr().out
    assert "PASS validate" in sov_txt
    assert "WARNING dead-knob [castle.enclose_perimeter_max_tiles]" in sov_txt

    # `--strict` fails closed when dead knobs exist
    capsys.readouterr()
    assert creator.main(["validate", str(sov_path), "--strict"]) == 1

    # 2. Pack with unreachable spare_peasant_raid_floor (>24), low lord_sortie (<0.35),
    #    payback_max_months <= 4, and disabled ability contradiction
    bad_knobs = copy.deepcopy(packs["sovereign"].to_dict())
    bad_knobs["id"] = "dead_knobs_pack"
    bad_knobs["lobby_slot"] = "caliph"
    bad_knobs["abilities"] = ["eco.popularity_forecast", "mil.defend"]
    bad_knobs["economy"]["payback_max_months"] = 4
    bad_knobs["economy"]["retool_fletchers"] = True
    bad_knobs["military"]["spare_peasant_raid_floor"] = 36
    bad_knobs["military"]["lord_sortie_min_hp_frac"] = 0.25
    bad_path = tmp_path / "dead_knobs.json"
    bad_path.write_text(json.dumps(bad_knobs, indent=2), encoding="utf-8")

    capsys.readouterr()
    assert creator.main(["validate", str(bad_path), "--json"]) == 0
    bad_val = json.loads(capsys.readouterr().out)
    bad_codes = {d["code"] for d in bad_val["dead_knobs"]}
    assert "raid_floor_exceeds_campfire_cap" in bad_codes
    assert "lord_sortie_below_hard_floor" in bad_codes
    assert "payback_below_realistic_floor" in bad_codes
    assert "ability_disabled_knob" in bad_codes

    # 3. Clean pack with zero dead knobs (including disabling inherited telemetry-only
    #    `relocate_stockpile`) passes BOTH default AND `--strict`!
    clean = copy.deepcopy(packs["sovereign"].to_dict())
    clean["id"] = "clean_knobs_pack"
    clean["lobby_slot"] = "caliph"
    clean["economy"]["growth_horizon_ticks"] = 16000
    clean["economy"]["payback_max_months"] = 16
    clean["economy"]["relocate_stockpile"] = False
    clean["military"]["spare_peasant_raid_floor"] = 14
    clean["military"]["lord_sortie_min_hp_frac"] = 0.60
    clean["castle"]["enclose_perimeter_max_tiles"] = 220
    clean_path = tmp_path / "clean_knobs.json"
    clean_path.write_text(json.dumps(clean, indent=2), encoding="utf-8")

    capsys.readouterr()
    assert creator.main(["validate", str(clean_path), "--strict", "--json"]) == 0
    clean_val = json.loads(capsys.readouterr().out)
    assert clean_val["valid"] is True
    assert clean_val["dead_knobs"] == []


def test_opus9_creator_diff_compares_params_and_vanilla_ascension_behavior(tmp_path, capsys):
    """`creator diff <packA> <packB>` compares parameter deltas and behavioral switch diffs across
    Vanilla 1.41 + Ascension 1.2.0 for both `ai-pack.v2` and `strategy-author.v1` files."""
    raider_path = REPO / "ai" / "personalities" / "assassin_raider" / "ai.json"
    fortress_path = REPO / "ai" / "personalities" / "siege_fortress" / "ai.json"

    # Self-diff -> 0 parameter deltas and 0 behavioral differences
    capsys.readouterr()
    assert creator.main(["diff", str(raider_path), str(raider_path), "--json"]) == 0
    self_diff = json.loads(capsys.readouterr().out)
    assert self_diff["total_parameter_deltas"] == 0
    assert self_diff["behavioral_divergence_count"] == 0

    # Cross-pack diff -> rich parameter deltas + behavioral divergences in BOTH Vanilla & Ascension
    capsys.readouterr()
    assert creator.main(["diff", str(raider_path), str(fortress_path), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["total_parameter_deltas"] >= 15
    assert rep["behavioral_divergence_count"] >= 8
    assert rep["behavioral_diffs"]["vanilla"]["divergent_count"] >= 4
    assert rep["behavioral_diffs"]["ascension"]["divergent_count"] >= 4

    # Human-readable text output
    capsys.readouterr()
    assert creator.main(["diff", str(raider_path), str(fortress_path)]) == 0
    txt = capsys.readouterr().out
    assert "Pack Diff:" in txt
    assert "[VANILLA]" in txt and "[ASCENSION]" in txt
    assert "Summary:" in txt

    # Supports strategy-author.v1 directly alongside ai-pack.v2
    author_path = tmp_path / "custom.author.json"
    assert (
        creator.main(["scaffold", str(author_path), "--name", "Boom Author", "--archetype", "boom"])
        == 0
    )
    capsys.readouterr()
    assert creator.main(["diff", str(author_path), str(raider_path), "--json"]) == 0
    mixed = json.loads(capsys.readouterr().out)
    assert mixed["pack_a"]["id"] == "boom_author"
    assert mixed["total_parameter_deltas"] > 0


# ---------------------------------------------------------------------------
# 5. Opus #12 — `tools/shc_kb.py` New Topics (`forest`, `ring`, `staging`)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("topic", "expected_tokens"),
    [
        ("forest", ("UpdateWoodcutter.cpp", "findTree", "LOGS_A_ROUND", "ComputeGoodsProduced")),
        ("ring", ("UpdateAssassin.cpp", "743", "UIT_FILL_MOAT", "isTribeAllAssassins")),
        (
            "staging",
            ("updateUnits.cpp", "calculateUnitMovementSpeed.cpp", "speed_level", "ticks/tile"),
        ),
    ],
)
def test_opus12_shc_kb_new_mechanics_fast_and_openshc_grounded(capsys, topic, expected_tokens):
    t0 = time.perf_counter()
    rc = shc_kb.main(["mechanic", topic])
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert rc == 0
    out = capsys.readouterr().out
    for tok in expected_tokens:
        assert tok in out, f"missing {tok!r} in `shc_kb mechanic {topic}` output"
    assert elapsed_ms < 200.0, f"`mechanic {topic}` took {elapsed_ms:.1f}ms (>200ms)"

    # JSON output & structured schema
    rc_json = shc_kb.main(["--json", "mechanic", topic])
    assert rc_json == 0
    data = json.loads(capsys.readouterr().out)
    assert data["topic"] == topic
    assert data["mechanic"]["openshc_files"]
    assert data["mechanic"]["formulas"]
    assert data["mechanic"]["wiki_corrections"]


def test_opus12_shc_kb_list_aliases_and_search_cover_new_topics(capsys):
    assert shc_kb.main(["mechanic", "list"]) == 0
    listed = capsys.readouterr().out
    for topic in ("forest", "ring", "staging"):
        assert topic in listed

    for alias, expected_topic in (
        ("woodcutter", "forest"),
        ("castle ring", "ring"),
        ("ticks per tile", "staging"),
    ):
        assert shc_kb.main(["--json", "mechanic", alias]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["topic"] == expected_topic

    assert shc_kb.main(["--json", "search", "assassin", "moat", "743"]) == 0
    hits = json.loads(capsys.readouterr().out)["results"]
    assert any(h["source"] == "mechanic" and h["title"].startswith("ring:") for h in hits)
