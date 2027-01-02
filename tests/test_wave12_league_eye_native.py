"""Wave 12B — League Integrity, Eye Transport/Spawn, Provisioning & Native/Kern Contract.

Covers Astra's P0 #1–#4, P1 #5, and P1 #9 offline engineering fixes:
- P0 #1: Private `ucp/modules` & `villagestudio-0.1.0` in provisioned workers (never writing through
  a shared junction into `base_install`), `init.lua` hashing in `verify_install.py`, and single
  resolved root binding across `instanzen.py`, `start_check.py`, and `live_batch.py`.
- P0 #2: `playerPositionsArray` (OpenSHC `0x01A275D0`, `-10`/`246` sentinel) spawn geometry capture
  in `ai/eye/eye.lua` and strict opening tick (`1..20`) + spawn geometry validation in BOTH
  `tools/league/worker_runner.py` AND `tools/league/live_batch.py`.
- P1 #5: Chunked bulk memory reads (`core.readString` + `string.unpack`) in `ai/eye/eye.lua` with
  bit-for-bit scalar equivalence, >50x FFI read reduction, and checked atomic write/flush/close/
  rename error recovery preserving dedup state on failed terminal `game_over=1` writes.
- P0 #3: 2v2 partnership rotation (zero permanent-teammate locks), unsupported mode rejection,
  explicit selection vs holdout schedule splits with 48-block / 24-cell promotion coverage,
  opposing-only 2v2 exposure in `hillclimb.py`, and pre-execution holdout feasibility check in
  `live_batch.py`.
- P0 #4: Exact attempt-bound journal identity matching (never falling back to bare `seed` or
  `match_id`), O(1) partitioned/indexed archive collection (`AttemptArchiveIndex`), and
  elimination-tick clipping of per-seat activity telemetry.
- P1 #9: Strict `SAMURAI_REQUIRE_NATIVE=1` enforcement + structured `readiness()`/`provenance()`
  in `ai/_native.py` and fail-closed required `samurai_core.dll` / opt-in `samurai_kern.dll`
  bundling in `tools/windows/play_package/build.py`.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import struct
from pathlib import Path
from typing import Any

import pytest

from ai import _native
from selfaware.game.ucp import instanzen
from tools.league.diversity import StrategyFingerprint
from tools.league.hillclimb import evaluate_competitive_promotion
from tools.league.live_batch import (
    AttemptArchiveIndex,
    _collect_native_provenance,
    _record_identity_matches,
    _resolve_instance_dir,
    _scoped_live_batch_env,
    attempt_records_dir,
    build_league_dry_run_report,
    build_league_schedule,
    collect_per_seat_activity_ticks,
    compute_per_seat_look_metrics,
    run_live_league_batch,
    verify_gauntlet_match_provenance,
)
from tools.league.provision_workers import (
    _is_junction_or_symlink,
    provision_worker,
    teardown_worker,
)
from tools.league.schedule import (
    HOLDOUT_MAPS_1V1,
    HOLDOUT_MAPS_4P,
    SELECTION_MAPS_1V1,
    SELECTION_MAPS_4P,
    check_promotion_schedule_feasibility,
    generate_1v1_paired_swaps,
    generate_2v2_mirrored_blocks,
    generate_ffa4_three_order_latin_squares,
    generate_holdout_schedule,
    generate_league_schedule,
    generate_selection_schedule,
    spec_has_opposing_pair,
    validate_modes,
    validate_split,
)
from tools.league.verify_install import (
    FAIR_AUSGLEICH_VALUE,
    audit_bridge_files,
    run_competitive_preflight,
    verify_install,
)
from tools.league.worker_runner import (
    Tick1AssertionResult,
    match_outcome_from_live_artifacts,
    verify_tick1_resources,
)
from tools.windows import start_check
from tools.windows.play_package import build as play_build

REPO_ROOT = Path(__file__).resolve().parent.parent
EYE_LUA = REPO_ROOT / "ai" / "eye" / "eye.lua"
LOGIK_LUA = REPO_ROOT / "bridge" / "villagestudio" / "logik.lua"
INIT_LUA = REPO_ROOT / "bridge" / "villagestudio" / "init.lua"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _eye_24_goods(gold: int = 2000) -> list[int]:
    g = [0] * 24
    g[14] = int(gold)
    return g


def _make_base_install_with_stale_bridge(root: Path, *, balance_mode: str = "vanilla") -> None:
    """Create a realistic base install whose villagestudio active & bundled files are stale."""
    from tests.test_ucp_series_and_league import _make_synthetic_install

    _make_synthetic_install(root, balance_mode=balance_mode)
    # Add an explicit stale villagestudio module alongside sibling modules
    vs_mod = root / "ucp" / "modules" / "villagestudio-0.1.0"
    vs_mod.mkdir(parents=True, exist_ok=True)
    (vs_mod / "definition.yml").write_text(
        "name: villagestudio\nversion: 0.1.0\ntype: module\n", encoding="utf-8"
    )
    (vs_mod / "init.lua").write_text("-- STALE BASE INIT\n", encoding="utf-8")
    (vs_mod / "logik.lua").write_text("-- STALE BASE LOGIK\n", encoding="utf-8")
    (vs_mod / "eye.lua").write_text("-- STALE BASE EYE\n", encoding="utf-8")
    (root / "ucp" / "villagestudio" / "logik.lua").write_text(
        "-- STALE ACTIVE LOGIK\n", encoding="utf-8"
    )
    (root / "ucp" / "villagestudio" / "eye.lua").write_text(
        "-- STALE ACTIVE EYE\n", encoding="utf-8"
    )

    # Add a sibling module directory to verify sibling modules ARE junctioned (not copied)
    sib = root / "ucp" / "modules" / "framework-3.0.8"
    sib.mkdir(parents=True, exist_ok=True)
    (sib / "sentinel.txt").write_text("base-framework-sentinel\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Astra P0 #1 — Private Worker Modules, init.lua Hashing & Unified Root Binding
# ---------------------------------------------------------------------------


def test_p01_provision_worker_private_modules_and_base_immutability(tmp_path):
    base = tmp_path / "base_vanilla"
    _make_base_install_with_stale_bridge(base, balance_mode="vanilla")

    base_init_before = (base / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua").read_bytes()
    base_logik_before = (
        base / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua"
    ).read_bytes()
    base_eye_before = (base / "ucp" / "modules" / "villagestudio-0.1.0" / "eye.lua").read_bytes()
    base_active_logik_before = (base / "ucp" / "villagestudio" / "logik.lua").read_bytes()

    workers_root = tmp_path / "workers"
    layout = provision_worker(
        base_install=base,
        worker_dir=workers_root / "worker_00",
        worker_id="worker_00",
        balance_mode="vanilla",
        start_gold=2000,
    )

    w_mods = layout.worker_dir / "ucp" / "modules"
    w_vs_mod = w_mods / "villagestudio-0.1.0"
    w_sib = w_mods / "framework-3.0.8"
    w_active = layout.worker_dir / "ucp" / "villagestudio"

    # 1. `ucp/modules` MUST be a real private directory (NOT a shared junction!),
    #    `villagestudio-0.1.0` MUST be a real private copy (NOT a junction!),
    #    and sibling module directories SHOULD be junctioned to base_install.
    assert w_mods.is_dir() and not _is_junction_or_symlink(w_mods)
    assert w_vs_mod.is_dir() and not _is_junction_or_symlink(w_vs_mod)
    assert (
        w_sib.is_dir()
        and (w_sib / "sentinel.txt").read_text(encoding="utf-8").strip()
        == "base-framework-sentinel"
    )
    if os.name == "nt":
        assert _is_junction_or_symlink(w_sib)

    # 2. Both active `ucp/villagestudio/` AND private `ucp/modules/villagestudio-0.1.0/`
    #    match canonical repo `{init,logik,eye}.lua` byte-for-byte!
    assert (w_vs_mod / "init.lua").read_bytes() == INIT_LUA.read_bytes()
    assert (w_vs_mod / "logik.lua").read_bytes() == LOGIK_LUA.read_bytes()
    assert (w_vs_mod / "eye.lua").read_bytes() == EYE_LUA.read_bytes()
    assert (w_active / "logik.lua").read_bytes() == LOGIK_LUA.read_bytes()
    assert (w_active / "eye.lua").read_bytes() == EYE_LUA.read_bytes()
    assert (w_vs_mod / "definition.yml").is_file()

    # 3. `base_install` was NEVER mutated through any junction!
    assert (
        base / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
    ).read_bytes() == base_init_before
    assert (
        base / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua"
    ).read_bytes() == base_logik_before
    assert (
        base / "ucp" / "modules" / "villagestudio-0.1.0" / "eye.lua"
    ).read_bytes() == base_eye_before
    assert (base / "ucp" / "villagestudio" / "logik.lua").read_bytes() == base_active_logik_before

    # 4. Provisioned worker passes strict `verify_install` + `run_competitive_preflight`!
    rep = verify_install(
        layout.worker_dir,
        balance_mode="vanilla",
        ausgleich=FAIR_AUSGLEICH_VALUE,
        competitive_league=True,
        require_canonical_fallback=True,
    )
    assert rep.ok is True, f"Provisioned worker failed verify_install: {rep.errors}"
    assert rep.ready is True
    assert rep.bridge_audit is not None
    by_name = {f.name: f for f in rep.bridge_audit.files}
    assert by_name["init.lua"].active_sha256 == hashlib.sha256(INIT_LUA.read_bytes()).hexdigest()
    assert by_name["init.lua"].fallback_matches_canonical is True

    # 5. Teardown removes worker cleanly while leaving base_install & sibling sentinel intact!
    teardown_worker(layout)
    assert not layout.worker_dir.exists()
    assert (base / "ucp" / "modules" / "framework-3.0.8" / "sentinel.txt").is_file()
    assert (
        base / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
    ).read_bytes() == base_init_before


def test_p01_verify_install_and_preflight_hash_init_lua_fail_closed(tmp_path):
    from tests.test_wave11_league_governance_creator_toolkit import (
        _populate_clean_competitive_install,
    )

    inst = tmp_path / "inst_init_check"
    _populate_clean_competitive_install(inst, balance_mode="vanilla")

    # Clean install hashes init.lua in both audit and competitive preflight
    pref_ok = run_competitive_preflight(
        inst,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        require_canonical_fallback=True,
    )
    assert pref_ok["ok"] is True, f"Unexpected preflight failure: {pref_ok['errors']}"
    ah = pref_ok["artifact_hashes"]
    assert ah["canonical_init_sha256"] == hashlib.sha256(INIT_LUA.read_bytes()).hexdigest()
    assert ah["active_init_sha256"] == ah["canonical_init_sha256"]
    assert ah["effective_runtime_bridge"]["init.lua"]["matches_canonical"] is True

    # Drift init.lua by 1 byte -> fail-closed in audit, verify_install, and competitive preflight!
    init_path = inst / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
    init_path.write_bytes(INIT_LUA.read_bytes() + b"\n-- tampered init\n")

    aud_drift = audit_bridge_files(inst)
    assert aud_drift.ready is False
    assert aud_drift.all_active_match_canonical is False
    assert any(
        f.file == "init.lua" and f.status == "active_digest_drift" for f in aud_drift.findings
    )

    rep_drift = verify_install(
        inst, balance_mode="vanilla", ausgleich=FAIR_AUSGLEICH_VALUE, competitive_league=True
    )
    assert rep_drift.ok is False and rep_drift.ready is False
    assert any("init.lua" in e for e in rep_drift.errors)

    pref_drift = run_competitive_preflight(
        inst, balance_mode="vanilla", required_maps=("Green Haven.map",)
    )
    assert pref_drift["ok"] is False

    # Missing init.lua -> fail-closed as active_missing!
    init_path.unlink()
    aud_miss = audit_bridge_files(inst)
    assert aud_miss.ready is False
    assert any(f.file == "init.lua" and f.status == "active_missing" for f in aud_miss.findings)


def test_p01_single_resolved_root_binding_hillclimb_and_explicit_dir(tmp_path, monkeypatch):
    # Clear any ambient SHC_* env overrides from conftest so alias lookup is exercised cleanly
    monkeypatch.delenv("SHC_INSTANZ", raising=False)
    monkeypatch.delenv("SHC_SPIELORDNER", raising=False)
    monkeypatch.delenv("START_CHECK_FOLDER", raising=False)

    # 1. Hillclimb aliases resolve identically across instanzen, start_check, and live_batch
    for alias, expected_bal in (
        ("hillclimb-vanilla", "vanilla"),
        ("hillclimb-ascension", "ascension"),
    ):
        lb_dir, lb_bal = _resolve_instance_dir(alias)
        inst_dir = Path(instanzen.resolve_root(alias)).resolve()
        sc_dir = Path(start_check.folder(alias)).resolve()
        assert lb_bal == expected_bal
        assert os.path.normcase(str(lb_dir)) == os.path.normcase(str(inst_dir))
        assert os.path.normcase(str(lb_dir)) == os.path.normcase(str(sc_dir))

    # 2. Explicit isolated worker directory resolves identically even when instanzen.json is absent!
    worker_dir = tmp_path / "worker_ascension_01"
    worker_dir.mkdir()
    monkeypatch.setattr(instanzen, "LISTE", str(tmp_path / "nonexistent_instanzen.json"))
    monkeypatch.setattr(start_check, "INSTANCES", str(tmp_path / "nonexistent_instanzen.json"))

    lb_wdir, lb_wbal = _resolve_instance_dir(str(worker_dir))
    assert lb_wbal == "ascension"
    assert lb_wdir == worker_dir.resolve()
    assert Path(instanzen.resolve_root(str(worker_dir))).resolve() == worker_dir.resolve()
    assert Path(instanzen.spielordner(str(worker_dir))).resolve() == worker_dir.resolve()
    assert Path(start_check.folder(str(worker_dir))).resolve() == worker_dir.resolve()

    # 3. Inside `_scoped_live_batch_env`, default calls (with no args) bind to the SAME worker root
    with _scoped_live_batch_env(instance="hillclimb-vanilla", inst_dir=worker_dir):
        expected_norm = os.path.normcase(str(worker_dir.resolve()))
        assert os.path.normcase(instanzen.resolve_root()) == expected_norm
        assert os.path.normcase(instanzen.spielordner()) == expected_norm
        assert os.path.normcase(start_check.folder()) == expected_norm


# ---------------------------------------------------------------------------
# 2 & 3. Astra P0 #2 & P1 #5 — `ai/eye/eye.lua` Chunked Reads, Spawn Geometry & Checked Writes
# ---------------------------------------------------------------------------


class _SparseMemory:
    """Byte-addressed sparse RAM stand-in supporting BOTH bulk `readString(addr, len)` and scalars."""

    def __init__(self) -> None:
        self._bytes: dict[int, int] = {}
        self.calls: dict[str, int] = {
            "readString": 0,
            "readInteger": 0,
            "readSmallInteger": 0,
            "readByte": 0,
        }

    def write_bytes(self, addr: int, data: bytes) -> None:
        for i, b in enumerate(data):
            self._bytes[addr + i] = b

    def write_i32(self, addr: int, val: int) -> None:
        self.write_bytes(addr, struct.pack("<i", int(val)))

    def write_i16(self, addr: int, val: int) -> None:
        self.write_bytes(addr, struct.pack("<h", int(val)))

    def write_u8(self, addr: int, val: int) -> None:
        self._bytes[addr] = int(val) & 0xFF

    def write_cstring(self, addr: int, text: str) -> None:
        self.write_bytes(addr, text.encode("latin-1") + b"\x00")

    def read_bytes(self, addr: int, length: int) -> bytes:
        buf = bytearray(length)
        get = self._bytes.get
        for i in range(length):
            v = get(addr + i)
            if v:
                buf[i] = v
        return bytes(buf)

    def read_string(self, addr: int, length: int | None = None) -> bytes | str:
        self.calls["readString"] += 1
        if length is None:
            out = bytearray()
            cur = addr
            while len(out) < 1024:
                b = self._bytes.get(cur, 0)
                if b == 0:
                    break
                out.append(b)
                cur += 1
            return out.decode("latin-1")
        return self.read_bytes(addr, int(length))

    def read_i32(self, addr: int) -> int:
        self.calls["readInteger"] += 1
        return struct.unpack("<i", self.read_bytes(addr, 4))[0]

    def read_i16(self, addr: int) -> int:
        self.calls["readSmallInteger"] += 1
        return struct.unpack("<h", self.read_bytes(addr, 2))[0]

    def read_u8(self, addr: int) -> int:
        self.calls["readByte"] += 1
        return self._bytes.get(addr, 0)

    def total_reads(self) -> int:
        return sum(self.calls.values())

    def reset_counts(self) -> None:
        for k in self.calls:
            self.calls[k] = 0


def _populate_full_match_ram(mem: _SparseMemory) -> None:
    """Populate realistic full-scale SHC 1.41 RAM (2500 unit slots, 2000 bld slots, 8 players)."""
    PLAYERS = 0x0115BDF8
    PLAYER_SIZE = 0x39F4
    UNITS_STATE = 0x01387F38
    UNITS = 0x0138854C
    UNIT_SIZE = 0x490
    BUILDINGS = 0x00F98534
    BUILDING_SIZE = 0x32C
    BUILDING_COUNT = 0x00F98528
    TICK = 0x0117CADC
    MAP_NAME = 0x01A22F9C
    VIEW = 0x01FE7D1C
    FULL_ID = 0x0191DE10
    CURRENT_AI = 0x0191DE7C
    SEED = 0x01A279C4
    TEAMS = 0x0117D548
    GAME_OVER = 0x0117D500
    PLAYER_ALIVE = 0x0117EF40
    KILL_MATRIX = 0x01A270C4
    PLAYER_POSITIONS = 0x01A275D0

    mem.write_i32(VIEW, 14)
    mem.write_i32(TICK, 12)
    mem.write_i32(SEED, 777123)
    mem.write_i32(GAME_OVER, 0)
    mem.write_cstring(MAP_NAME, "Green Haven")
    mem.write_i32(UNITS_STATE, 2500)
    mem.write_i32(BUILDING_COUNT, 2000)

    # Spawn positions: corner 1 -> seat 1 (0), corner 3 -> seat 2 (1), corner 5 -> seat 4 (3), corner 6 -> seat 3 (2)
    raw_positions = [0, 246, 1, 246, 3, 2, 246, 246]
    mem.write_bytes(PLAYER_POSITIONS, bytes(raw_positions))

    for sp in range(1, 9):
        base = PLAYERS + sp * PLAYER_SIZE
        mem.write_i32(FULL_ID + sp * 4, 1 if sp <= 4 else -1)
        mem.write_i32(CURRENT_AI + sp * 4, 16 if sp <= 4 else 0)
        mem.write_i32(TEAMS + sp * 4, 1 if sp in (1, 2) else 2)
        mem.write_i16(PLAYER_ALIVE + sp * 2, 1 if sp <= 4 else 0)
        mem.write_i32(base + 96, 55 + sp)  # popularity
        mem.write_i32(base + 108, 20 + sp)  # peasant_clock
        mem.write_i32(base + 116, 16 + sp)  # housing
        mem.write_i32(base + 136, sp % 2)  # at_fire
        mem.write_i32(base + 1140, 100 + sp)  # pending_start_wood
        mem.write_i32(base + 1148, 50 + sp)  # pending_start_stone
        mem.write_i32(base + 1172, 30 + sp)  # pending_start_bread
        mem.write_i32(base + 1192, 1000 * sp)  # pending_start_gold
        for gi in range(1, 25):
            mem.write_i32(base + 1232 + gi * 4, (2000 if gi == 15 else gi * 3) + sp)
        mem.write_i32(base + 1340, 10 * sp)  # army
        mem.write_i32(base + 8356, sp % 3)  # weeks_without_food
        mem.write_i32(base + 8464, 4)  # pop_ale
        mem.write_i32(base + 8468, 2)  # pop_religion
        mem.write_i32(base + 8472, -1)  # pop_fear
        mem.write_i32(base + 8500, 3)  # fear_level
        mem.write_i32(base + 8532, 120 * sp)  # last_month_tax
        mem.write_i32(base + 8540, -2)  # pop_tax
        mem.write_i32(base + 8544, 4)  # pop_food
        mem.write_i32(base + 8548, 0)  # pop_crowding
        mem.write_i32(base + 8576, 12 + sp)  # population
        mem.write_i32(base + 8584, 5)  # tax_level
        mem.write_i32(base + 8588, 2)  # rations
        mem.write_i32(base + 8720, 0)  # lord_killed_by
        mem.write_i32(base + 8748, 1)  # pop_fair
        mem.write_i32(base + 8752, sp * 2)  # troops_lost
        mem.write_i32(base + 8756, sp * 5)  # troops_killed
        mem.write_i32(base + 8960, 17 if sp <= 4 else 0)  # ai_type
        if sp <= 4:
            mem.write_i32(KILL_MATRIX + sp * 36 + (5 - sp) * 4, sp * 7)

    # Populate 2000 live units (plus boundary slot 2499, exclusive < 2500!) at OpenSHC offsets:
    # +0x8C logicalState (i16), +0x8E unitType (i16), +0x96 owner (i16).
    for uid in range(1, 2001):
        uaddr = UNITS + uid * UNIT_SIZE
        mem.write_i16(uaddr + 0x8C, 1)
        mem.write_i16(uaddr + 0x8E, 22 if (uid % 2 == 1) else 27)
        mem.write_i16(uaddr + 0x96, 1 if (uid % 2 == 1) else 2)
    # Dead unit at 2001 -> must be ignored; live boundary unit at 2499 -> must be counted!
    for uid, utype, owner, alive in ((2001, 27, 2, 0), (2499, 30, 3, 1)):
        uaddr = UNITS + uid * UNIT_SIZE
        mem.write_i16(uaddr + 0x8C, alive)
        mem.write_i16(uaddr + 0x8E, utype)
        mem.write_i16(uaddr + 0x96, owner)

    # Populate 1500 live buildings (plus boundary slot 1999, exclusive < 2000!) at OpenSHC offsets:
    # +208 state (i16, !=0 and !=3), +210 kind (i16), +214 owner (i16).
    for bid in range(1, 1501):
        baddr = BUILDINGS + bid * BUILDING_SIZE
        mem.write_i16(baddr + 208, 1)
        mem.write_i16(baddr + 210, 26 if (bid % 2 == 1) else 13)
        mem.write_i16(baddr + 214, 1 if (bid % 2 == 1) else 2)
    for bid, btype, owner, state in ((1501, 13, 2, 3), (1999, 45, 4, 1)):
        baddr = BUILDINGS + bid * BUILDING_SIZE
        mem.write_i16(baddr + 208, state)
        mem.write_i16(baddr + 210, btype)
        mem.write_i16(baddr + 214, owner)


def _load_eye_lua(tmp_path: Path, mem: _SparseMemory, *, allow_bulk: bool = True):
    lupa = pytest.importorskip("lupa")
    vs_dir = tmp_path / "ucp" / "villagestudio"
    vs_dir.mkdir(parents=True, exist_ok=True)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = mem.read_i32
    core.readSmallInteger = mem.read_i16
    core.readByte = mem.read_u8
    if allow_bulk:
        core.readString = mem.read_string
    else:
        # Legacy 1-arg mock forces automatic scalar fallback path
        core.readString = lambda addr: mem.read_string(addr, None)
    core.writeInteger = lambda addr, val: mem.write_i32(addr, val)
    lua.globals().core = core
    mod = lua.execute(EYE_LUA.read_text(encoding="utf-8"))
    return lua, mod, vs_dir / "eye.json"


def test_p15_and_p02_eye_lua_chunked_reads_equivalence_and_spawn_geometry(tmp_path, monkeypatch):
    mem = _SparseMemory()
    _populate_full_match_ram(mem)

    # 1. Run bulk chunked path
    bulk_dir = tmp_path / "bulk"
    bulk_dir.mkdir()
    monkeypatch.chdir(bulk_dir)
    _lua_b, mod_b, out_b = _load_eye_lua(bulk_dir, mem, allow_bulk=True)
    mem.reset_counts()
    mod_b.tick()
    bulk_reads = mem.total_reads()
    snap_bulk = json.loads(out_b.read_text(encoding="utf-8"))

    # 2. Run scalar fallback path on the EXACT same RAM
    scalar_dir = tmp_path / "scalar"
    scalar_dir.mkdir()
    monkeypatch.chdir(scalar_dir)
    _lua_s, mod_s, out_s = _load_eye_lua(scalar_dir, mem, allow_bulk=False)
    mem.reset_counts()
    mod_s.tick()
    scalar_reads = mem.total_reads()
    snap_scalar = json.loads(out_s.read_text(encoding="utf-8"))

    # Bulk reads cut ~14,000 scalar calls down to < 200 bulk reads (>50x reduction)!
    assert scalar_reads > 10_000, f"Expected >10,000 scalar reads, got {scalar_reads}"
    assert bulk_reads < 200, f"Expected <200 bulk reads, got {bulk_reads}"

    # Strip non-deterministic os.clock timing metadata before asserting bit-for-bit parity
    snap_bulk.pop("cost", None)
    snap_scalar.pop("cost", None)
    assert snap_bulk == snap_scalar

    # Verify spawn geometry (`startliste` + inverted `spawn_corners`, 246 sentinel handled!)
    assert snap_bulk["startliste"] == [0, 246, 1, 246, 3, 2, 246, 246]
    assert snap_bulk["spawn_corners"] == [1, 3, 6, 5, 0, 0, 0, 0]

    # Verify boundary slots 2499 (units) and 1999 (buildings) were captured accurately
    assert snap_bulk["units"] == {"1:22": 1000, "2:27": 1000, "3:30": 1}
    assert snap_bulk["buildings"] == {"1:26": 750, "2:13": 750, "4:45": 1}

    # Verify signed -10 byte returned by scalar readByte also normalizes cleanly to 246 -> corner 0
    neg_dir = tmp_path / "neg_sentinel"
    neg_dir.mkdir()
    monkeypatch.chdir(neg_dir)
    lupa = pytest.importorskip("lupa")
    (neg_dir / "ucp" / "villagestudio").mkdir(parents=True)
    lua_n = lupa.LuaRuntime(unpack_returned_tuples=True)
    core_n = lua_n.eval("{}")
    core_n.readInteger = mem.read_i32
    core_n.readSmallInteger = mem.read_i16
    core_n.readByte = lambda addr: -10 if mem.read_u8(addr) == 246 else mem.read_u8(addr)
    core_n.readString = lambda addr: mem.read_string(addr, None)
    core_n.writeInteger = lambda addr, val: mem.write_i32(addr, val)
    lua_n.globals().core = core_n
    mod_n = lua_n.execute(EYE_LUA.read_text(encoding="utf-8"))
    mod_n.tick()
    snap_neg = json.loads(
        (neg_dir / "ucp" / "villagestudio" / "eye.json").read_text(encoding="utf-8")
    )
    assert snap_neg["startliste"] == [0, 246, 1, 246, 3, 2, 246, 246]
    assert snap_neg["spawn_corners"] == [1, 3, 6, 5, 0, 0, 0, 0]


@pytest.mark.parametrize("fail_stage", ["open", "write", "flush", "close", "rename"])
def test_p15_eye_lua_checked_write_preserves_dedup_and_retries_terminal_game_over(
    tmp_path, monkeypatch, fail_stage
):
    """If ANY stage of writing `eye.json` fails on a same-tick `game_over=1` transition,
    `eye.lua` MUST leave the prior `eye.json` intact, NOT advance dedup state, and cleanly
    retry & persist `game_over=1` on the very next tick!"""
    mem = _SparseMemory()
    _populate_full_match_ram(mem)
    TICK = 0x0117CADC
    GAME_OVER = 0x0117D500
    SEED = 0x01A279C4
    mem.write_i32(TICK, 100)
    mem.write_i32(GAME_OVER, 0)

    monkeypatch.chdir(tmp_path)
    lua, mod, out_path = _load_eye_lua(tmp_path, mem, allow_bulk=True)

    # First healthy tick writes game_over=0
    mod.tick()
    first = json.loads(out_path.read_text(encoding="utf-8"))
    assert first["tick"] == 100 and first["game_over"] == 0

    # Inject a one-shot failure at `fail_stage` on the SAME-TICK terminal `game_over=1` transition
    lua.execute(
        f"""
_G._fail_stage = "{fail_stage}"
_G._fail_armed = true
local _real_open = io.open
local _real_rename = os.rename
io.open = function(path, mode)
  if _G._fail_armed and path:find("eye.json.tmp", 1, true) then
    if _G._fail_stage == "open" then
      _G._fail_armed = false
      return nil, "EACCES", 13
    end
    local f, err, code = _real_open(path, mode)
    if not f then return f, err, code end
    local proxy = {{}}
    function proxy:write(s)
      if _G._fail_armed and _G._fail_stage == "write" then
        _G._fail_armed = false
        return nil, "ENOSPC"
      end
      return f:write(s)
    end
    function proxy:flush()
      if _G._fail_armed and _G._fail_stage == "flush" then
        _G._fail_armed = false
        return nil, "EIO"
      end
      return f:flush()
    end
    function proxy:close()
      if _G._fail_armed and _G._fail_stage == "close" then
        _G._fail_armed = false
        f:close()
        return nil, "EIO"
      end
      return f:close()
    end
    return proxy
  end
  return _real_open(path, mode)
end
os.rename = function(src, dst)
  if _G._fail_armed and _G._fail_stage == "rename" and src:find("eye.json.tmp", 1, true) and dst:find("eye.json", 1, true) then
    _G._fail_armed = false
    return nil, "EACCES"
  end
  return _real_rename(src, dst)
end
"""
    )

    mem.write_i32(GAME_OVER, 1)  # SAME tick=100, SAME view=14!
    mod.tick()

    # Prior eye.json MUST remain intact (never torn or overwritten with partial JSON)
    after_fail = json.loads(out_path.read_text(encoding="utf-8"))
    assert after_fail["tick"] == 100 and after_fail["game_over"] == 0
    assert not (out_path.parent / "eye.json.tmp").exists()

    # Very next tick (STILL tick=100, view=14, game_over=1!) MUST retry and succeed!
    mod.tick()
    after_retry = json.loads(out_path.read_text(encoding="utf-8"))
    assert after_retry["tick"] == 100 and after_retry["game_over"] == 1

    # Verify tick rewind AND seed change at same tick both trigger fresh writes
    mem.write_i32(GAME_OVER, 0)
    mem.write_i32(TICK, 10)  # rewind from 100 -> 10
    mod.tick()
    rewound = json.loads(out_path.read_text(encoding="utf-8"))
    assert rewound["tick"] == 10 and rewound["game_over"] == 0

    mem.write_i32(SEED, 999888)  # seed change at same tick=10
    mod.tick()
    reseeded = json.loads(out_path.read_text(encoding="utf-8"))
    assert reseeded["tick"] == 10 and reseeded["seed"] == 999888


def test_p02_strict_opening_tick_and_spawn_geometry_validation_in_both_validators():
    """Both `worker_runner.py` AND `live_batch.py` accept valid eye.lua opening geometry at
    ticks 1..20 and strictly reject tick 1999, rotated startliste, duplicate corners, partial
    corners, and missing spawn geometry."""
    spec = generate_1v1_paired_swaps(
        [("Cand", "Inc")],
        maps=("Green Haven.map",),
        gold_tiers=(2000,),
        balances=("vanilla",),
        split="holdout",
    )[0]
    # spec.seats: slot 1 corner 0 (1-based corner 1), slot 2 corner 1 (1-based corner 2)
    valid_startliste_1v1 = [0, 1, 246, 246, 246, 246, 246, 246]
    valid_spawn_corners_1v1 = [1, 2, 0, 0, 0, 0, 0, 0]

    def _mk_wr_t1(tick: int = 1, **overrides: Any) -> dict[str, Any]:
        snap: dict[str, Any] = {
            "tick": tick,
            "view": 14,
            "seats_kept": 0,
            "cost": {"n": 1, "last": 0.001, "max": 0.001, "sum": 0.001},
            "map": spec.map_name,
            "seed": spec.seed,
            "ausgleich": 3,
            "freeze_learning": True,
            "startliste": list(valid_startliste_1v1),
            "spawn_corners": list(valid_spawn_corners_1v1),
            "players": [
                {"slot": 1, "team": 1, "human_entry": 1, "goods": _eye_24_goods(2000)},
                {"slot": 2, "team": 2, "human_entry": 1, "goods": _eye_24_goods(2000)},
            ],
        }
        snap.update(overrides)
        return snap

    term_wr = {
        "tick": 9000,
        "view": 14,
        "seats_kept": 0,
        "cost": {"n": 100},
        "map": spec.map_name,
        "seed": spec.seed,
        "game_over": 1,
        "players": [
            {"slot": 1, "team": 1, "human_entry": 1, "alive": 1, "winning_team": 1},
            {"slot": 2, "team": 2, "human_entry": 1, "alive": 0, "winning_team": 0},
        ],
    }

    # --- A. worker_runner.py validator ---
    for good_tick in (1, 20):
        t1_ok = verify_tick1_resources(
            _mk_wr_t1(tick=good_tick),
            expected_gold=2000,
            active_slots=[1, 2],
            expected_teams={1: 1, 2: 2},
            expected_corners={1: 0, 2: 1},
            expected_map=spec.map_name,
            expected_seed=spec.seed,
        )
        assert t1_ok.ok is True, f"tick={good_tick} failed: {t1_ok.errors}"
        assert t1_ok.observed_corners == {1: 0, 2: 1}
        out_ok = match_outcome_from_live_artifacts(spec, t1_ok, term_wr)
        assert out_ok.status == "completed"

    # Reject tick 1999, tick 21, tick 0
    for bad_tick in (0, 21, 1999):
        t1_bad = verify_tick1_resources(
            _mk_wr_t1(tick=bad_tick),
            expected_gold=2000,
            active_slots=[1, 2],
            expected_corners={1: 0, 2: 1},
        )
        assert t1_bad.ok is False

    # Reject rotated startliste, duplicate corners, partial corners, and missing spawn geometry
    t1_rot = verify_tick1_resources(
        _mk_wr_t1(
            startliste=[1, 0, 246, 246, 246, 246, 246, 246], spawn_corners=[2, 1, 0, 0, 0, 0, 0, 0]
        ),
        expected_gold=2000,
        active_slots=[1, 2],
        expected_corners={1: 0, 2: 1},
    )
    assert t1_rot.ok is False

    t1_dup = verify_tick1_resources(
        {
            **{k: v for k, v in _mk_wr_t1().items() if k not in ("startliste", "spawn_corners")},
            "players": [
                {"slot": 1, "team": 1, "corner": 0, "goods": _eye_24_goods(2000)},
                {"slot": 2, "team": 2, "corner": 0, "goods": _eye_24_goods(2000)},
            ],
        },
        expected_gold=2000,
        active_slots=[1, 2],
        expected_corners={1: 0, 2: 1},
    )
    assert t1_dup.ok is False

    t1_part = verify_tick1_resources(
        {
            **{k: v for k, v in _mk_wr_t1().items() if k not in ("startliste", "spawn_corners")},
            "players": [
                {"slot": 1, "team": 1, "corner": 0, "goods": _eye_24_goods(2000)},
                {"slot": 2, "team": 2, "goods": _eye_24_goods(2000)},
            ],
        },
        expected_gold=2000,
        active_slots=[1, 2],
        expected_corners={1: 0, 2: 1},
    )
    assert t1_part.ok is False

    t1_empty_geom = verify_tick1_resources(
        {k: v for k, v in _mk_wr_t1().items() if k not in ("startliste", "spawn_corners")},
        expected_gold=2000,
        active_slots=[1, 2],
    )
    assert t1_empty_geom.observed_corners == {}
    out_empty_geom = match_outcome_from_live_artifacts(spec, t1_empty_geom, term_wr)
    assert out_empty_geom.status == "invalid"
    assert "spawn" in str(out_empty_geom.metadata.get("failure_reason", ""))

    # Even a forged Tick1AssertionResult with tick=1999 is rejected by match_outcome_from_live_artifacts!
    forged_late = Tick1AssertionResult(
        ok=True,
        tick=1999,
        errors=(),
        observed_gold={1: 2000, 2: 2000},
        observed_corners={1: 0, 2: 1},
        provenance="live",
        map_name=spec.map_name,
        seed=spec.seed,
        ausgleich=3,
        freeze_learning=True,
    )
    assert match_outcome_from_live_artifacts(spec, forged_late, term_wr).status == "invalid"

    # --- B. live_batch.py gauntlet provenance validator ---
    # 1v3 gauntlet: slots [1, 2, 3, 4], expected corners (1, 3, 5, 7)
    exp_corners_g = (1, 3, 5, 7)
    want_sl_g = [0, 246, 1, 246, 2, 246, 3, 246]
    want_sc_g = [1, 3, 5, 7, 0, 0, 0, 0]

    def _mk_g_t1(tick: int = 1, **overrides: Any) -> dict[str, Any]:
        snap: dict[str, Any] = {
            "tick": tick,
            "map": "Green Haven",
            "seed": 71001,
            "ausgleich": 3,
            "freeze_learning": True,
            "balance_mode": "vanilla",
            "match_uid": "g-match-1",
            "attempt_uid": "g-att-1",
            "startliste": list(want_sl_g),
            "spawn_corners": list(want_sc_g),
            "players": [
                {
                    "slot": 1,
                    "team": 1,
                    "human_entry": 1,
                    "current_ai": 16,
                    "goods": _eye_24_goods(2000),
                },
                {
                    "slot": 2,
                    "team": 2,
                    "human_entry": -1,
                    "current_ai": 6,
                    "goods": _eye_24_goods(2000),
                },
                {
                    "slot": 3,
                    "team": 2,
                    "human_entry": -1,
                    "current_ai": 2,
                    "goods": _eye_24_goods(2000),
                },
                {
                    "slot": 4,
                    "team": 2,
                    "human_entry": -1,
                    "current_ai": 3,
                    "goods": _eye_24_goods(2000),
                },
            ],
        }
        snap.update(overrides)
        return snap

    term_g = {
        "tick": 8500,
        "game_over": 1,
        "map": "Green Haven",
        "seed": 71001,
        "ausgleich": 3,
        "balance_mode": "vanilla",
        "match_uid": "g-match-1",
        "attempt_uid": "g-att-1",
        "players": [
            {"slot": 1, "team": 1, "human_entry": 1, "current_ai": 16, "alive": 1},
            {"slot": 2, "team": 2, "human_entry": -1, "current_ai": 6, "alive": 0},
            {"slot": 3, "team": 2, "human_entry": -1, "current_ai": 2, "alive": 0},
            {"slot": 4, "team": 2, "human_entry": -1, "current_ai": 3, "alive": 0},
        ],
    }

    def _chk_g(t1_snap: dict[str, Any]) -> dict[str, Any]:
        return verify_gauntlet_match_provenance(
            t1_snap,
            term_g,
            expected_enemy_kis=[6, 2, 3],
            expected_gold=2000,
            expected_map="Green Haven.map",
            expected_seed=71001,
            expected_corners=exp_corners_g,
            expected_match_uid="g-match-1",
            expected_attempt_uid="g-att-1",
            expected_balance_mode="vanilla",
            observed_ausgleich_mem=3,
            observed_freeze_learning=True,
            ai_entered=True,
        )

    assert _chk_g(_mk_g_t1(tick=1))["ok"] is True
    assert _chk_g(_mk_g_t1(tick=20))["ok"] is True

    # Tick 1999 (and 21, 0) MUST fail!
    for bad_tick in (0, 21, 1999):
        res_t = _chk_g(_mk_g_t1(tick=bad_tick))
        assert res_t["ok"] is False and res_t["map_and_spawn_ok"] is False

    # Rotated startliste MUST fail!
    res_rot = _chk_g(_mk_g_t1(startliste=[1, 246, 2, 246, 3, 246, 0, 246]))
    assert res_rot["ok"] is False and res_rot["map_and_spawn_ok"] is False

    # Duplicate corners MUST fail!
    res_dup = _chk_g(
        {
            **{k: v for k, v in _mk_g_t1().items() if k not in ("startliste", "spawn_corners")},
            "corners": {1: 1, 2: 1, 3: 5, 4: 7},
        }
    )
    assert res_dup["ok"] is False and res_dup["map_and_spawn_ok"] is False

    # Partial corners MUST fail!
    res_part = _chk_g(
        {
            **{k: v for k, v in _mk_g_t1().items() if k not in ("startliste", "spawn_corners")},
            "corners": {1: 1, 2: 3, 3: 5},
        }
    )
    assert res_part["ok"] is False and res_part["map_and_spawn_ok"] is False

    # Missing spawn evidence MUST fail!
    res_none = _chk_g(
        {k: v for k, v in _mk_g_t1().items() if k not in ("startliste", "spawn_corners")}
    )
    assert res_none["ok"] is False and res_none["map_and_spawn_ok"] is False
    assert "tick1_missing_spawn_evidence" in res_none["errors"]


# ---------------------------------------------------------------------------
# 4. Astra P0 #3 — Holdout/Selection Splits, 2v2 Partnership Rotation & Opposing Exposure
# ---------------------------------------------------------------------------


def test_p03_schedule_rejects_unsupported_modes_and_rotates_2v2_partnerships():
    # Unsupported modes MUST raise ValueError (never silently return [])
    for bad_modes in (("ffa8",), ("1v1", "ffa8"), ("3v3",), ()):
        with pytest.raises(ValueError):
            validate_modes(bad_modes)
        with pytest.raises(ValueError):
            generate_league_schedule(["A", "B", "C", "D"], modes=bad_modes)
        with pytest.raises(ValueError):
            build_league_schedule("vanilla", modes=bad_modes)

    with pytest.raises(ValueError):
        validate_split("invalid_split")

    # 2v2 partnership rotation for N=4, 5, 6, 7: EVERY unordered pair gets opposing 2v2 exposure!
    for n_agents in (4, 5, 6, 7):
        agents = [f"A{i}" for i in range(n_agents)]
        sched_map = generate_league_schedule(
            agents,
            modes=("2v2",),
            gold_tiers=(2000,),
            balances=("vanilla",),
        )
        for split_name in ("selection", "holdout"):
            sched = sched_map[split_name]
            assert len(sched) > 0
            for i in range(n_agents):
                for j in range(i + 1, n_agents):
                    a, b = agents[i], agents[j]
                    opposing = [sp for sp in sched if spec_has_opposing_pair(sp, a, b)]
                    assert len(opposing) >= 4, (
                        f"N={n_agents} ({split_name}): pair ({a}, {b}) lacks opposing 2v2 mirrored block!"
                    )


def test_p03_holdout_schedule_coverage_and_disjoint_from_selection():
    agents = ["Cand", "Inc", "Wolf", "Saladin"]
    sel = generate_selection_schedule(agents)
    hold_2map = generate_holdout_schedule(agents)
    hold_1map = generate_holdout_schedule(
        agents,
        maps_1v1=(HOLDOUT_MAPS_1V1[0],),
        maps_4p=(HOLDOUT_MAPS_4P[0],),
    )

    assert all(sp.split == "selection" for sp in sel)
    assert all(sp.split == "holdout" for sp in hold_2map)
    assert all(sp.split == "holdout" for sp in hold_1map)
    assert set(SELECTION_MAPS_1V1 + SELECTION_MAPS_4P).isdisjoint(
        set(HOLDOUT_MAPS_1V1 + HOLDOUT_MAPS_4P)
    )
    assert {sp.seed for sp in sel}.isdisjoint({sp.seed for sp in hold_2map})

    for hold in (hold_2map, hold_1map):
        feas = check_promotion_schedule_feasibility(
            hold,
            candidate_id="Cand",
            incumbent_id="Inc",
            min_parent_blocks=48,
            min_blocks_per_cell=2,
            require_holdout=True,
        )
        assert feas["feasible"] is True, f"Holdout failed feasibility: {feas['errors']}"
        assert feas["matched_parent_blocks"] >= 48
        assert feas["missing_cells"] == ()
        assert feas["underexposed_cells"] == ()


def test_p03_hillclimb_excludes_2v2_teammate_only_blocks_from_matched_exposure():
    """In 2v2, teammates share identical scores in `ratings.py`. `evaluate_competitive_promotion`
    MUST NOT count 2v2 blocks where Cand and Inc are teammates toward matched exposure!"""
    gold_tiers = (0, 2000, 3000, 10000)
    balances = ("vanilla", "ascension")
    maps_1v1 = HOLDOUT_MAPS_1V1[:2]
    maps_4p = HOLDOUT_MAPS_4P[:2]

    def _build_outcomes(teammate_only_2v2: bool):
        sched = [
            *generate_1v1_paired_swaps(
                [("Cand", "Inc")],
                maps=maps_1v1,
                gold_tiers=gold_tiers,
                balances=balances,
                split="holdout",
            ),
            *generate_2v2_mirrored_blocks(
                [(("Cand", "Inc"), ("Wolf", "Saladin"))]
                if teammate_only_2v2
                else [(("Cand", "Wolf"), ("Inc", "Saladin"))],
                maps=maps_4p,
                gold_tiers=gold_tiers,
                balances=balances,
                split="holdout",
            ),
            *generate_ffa4_three_order_latin_squares(
                [("Cand", "Inc", "Wolf", "Saladin")],
                maps=maps_4p,
                gold_tiers=gold_tiers,
                balances=balances,
                split="holdout",
            ),
        ]
        outcomes = []
        for idx, sp in enumerate(sched):
            t1 = Tick1AssertionResult(
                ok=True,
                tick=1,
                errors=(),
                observed_gold={int(s.slot): int(sp.start_gold) for s in sp.seats},
                observed_corners={int(s.slot): int(s.corner) for s in sp.seats},
                observed_human_entries={int(s.slot): 1 for s in sp.seats},
                provenance="live",
                map_name=sp.map_name,
                seed=sp.seed,
                ausgleich=3,
                freeze_learning=True,
            )
            cand_teams = {int(s.team) for s in sp.seats if s.agent_id == "Cand"}
            end_tick = 9000 + (idx % 300) * 17
            players = []
            for s_i, s in enumerate(sp.seats):
                is_win = int(s.team) in cand_teams
                players.append(
                    {
                        "slot": int(s.slot),
                        "team": int(s.team),
                        "human_entry": 1,
                        "alive": 1 if is_win else 0,
                        "lord_hp": 150000 if is_win else 0,
                        "eliminated_tick": end_tick if is_win else 4000 + s_i * 100 + idx,
                        "score": 10000 + idx if is_win else 1000 + s_i,
                    }
                )
            term = {
                "tick": end_tick,
                "map": sp.map_name,
                "seed": sp.seed,
                "game_over": 1,
                "provenance": "live",
                "attempt_uid": sp.attempt_id,
                "players": players,
            }
            outcomes.append(match_outcome_from_live_artifacts(sp, t1, term))
        quality = {
            sp.match_id: {
                "provenance_audit_ok": True,
                "controller_ready": True,
                "seat_ownership_ok": True,
                "ai_entered": True,
                "look_count": 200,
                "p95_ticks_per_look": 70.0,
                "max_look_gap_ticks": 400,
                "max_blind_share": 0.04,
                "ai_errors": 0,
                "ucp_errors": 0,
                "halt_count": 0,
                "code_provenance": {
                    "git_head": "b" * 40,
                    "git_dirty": False,
                    "code_hash": "b" * 40,
                },
            }
            for sp in sched
        }
        return sched, outcomes, quality

    fps = {
        "Cand": StrategyFingerprint.from_counts(
            units={"stealth_strike": 60, "fire_raider": 30, "ranged_dps": 10},
            economy_chains={"apple_orchards": 70, "mercenary_gold": 30},
            fortification={"minimal_keep": 80, "front_wall": 20},
            tempo_posture={"early_raid": 85, "multi_front": 15},
        ),
        "Inc": StrategyFingerprint.from_counts(
            units={"heavy_melee": 50, "siege_breach": 40, "ranged_dps": 10},
            economy_chains={"bread_chain": 60, "weapon_workshops": 40},
            fortification={"full_enclosure": 60, "moat": 40},
            tempo_posture={"turtle_scale": 60, "siege_push": 40},
        ),
    }

    sched_tm, out_tm, qual_tm = _build_outcomes(teammate_only_2v2=True)
    dec_tm = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=out_tm,
        champion_fingerprints=fps,
        expected_schedule=sched_tm,
        quality_by_match_id=qual_tm,
        n_resamples=30,
        seed=42,
    )
    assert dec_tm["competitive_promoted"] is False
    assert dec_tm["matched_mode_coverage_ok"] is False
    assert dec_tm["missing_matched_modes"] == ("2v2",)
    assert len([c for c in dec_tm["matched_missing_cells"] if c[2] == "2v2"]) == 8
    assert dec_tm["matched_parent_blocks"] == 32

    sched_opp, out_opp, qual_opp = _build_outcomes(teammate_only_2v2=False)
    dec_opp = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=out_opp,
        champion_fingerprints=fps,
        expected_schedule=sched_opp,
        quality_by_match_id=qual_opp,
        n_resamples=40,
        seed=42,
    )
    assert dec_opp["matched_mode_coverage_ok"] is True
    assert dec_opp["missing_matched_modes"] == ()
    assert dec_opp["matched_missing_cells"] == ()
    assert dec_opp["matched_parent_blocks"] == 48
    assert dec_opp["competitive_promoted"] is True, f"Rejection: {dec_opp['rejection_reasons']}"


def test_p03_live_batch_explicit_holdout_split_and_fail_fast_feasibility(tmp_path):
    # 1. Dry-run honors explicit split="holdout" (never silently coerces to "selection")
    rep_hold = build_league_dry_run_report(
        instance="hillclimb-vanilla",
        modes=("1v1", "2v2", "ffa4"),
        split="holdout",
        replicates=2,
        max_matches=500,
    )
    assert rep_hold["split"] == "holdout"
    assert rep_hold["promotion_feasibility"] is not None
    assert rep_hold["total_matches"] > 0

    # 2. for_promotion=True with split="selection" raises ValueError immediately
    with pytest.raises(ValueError, match="split='holdout'"):
        run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=tmp_path / "out_sel_promo",
            split="selection",
            for_promotion=True,
        )

    # 3. Unpromotable holdout schedule (only 2 matches -> << 48 blocks / 24 cells) fails fast
    #    BEFORE preflight or launching any process!
    permit = tmp_path / "permit.json"
    permit.write_text(json.dumps({"verbraucht": False, "remaining": 10}), encoding="utf-8")
    with pytest.raises(ValueError, match="feasibility"):
        run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=tmp_path / "out_unpromotable",
            split="holdout",
            max_matches=2,
            permit_path=permit,
            allow_dirty=True,
        )


# ---------------------------------------------------------------------------
# 5. Astra P0 #4 — Attempt-Bound Journals, O(1) Partitioned Archives & Elimination Clipping
# ---------------------------------------------------------------------------


def _write_gzip_journal(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def test_p04_attempt_bound_journal_rejects_sibling_seed_and_bare_match_id(tmp_path):
    # Sibling FFA4 leg with SAME seed & map, DIFFERENT attempt_uid -> REJECTED!
    assert (
        _record_identity_matches(
            {
                "kind": "header",
                "attempt_uid": "m1:attempt-sibling",
                "match_uid": "m1",
                "seed": 51001,
                "map": "Green Haven",
            },
            expected_match_uid="m1",
            expected_attempt_uid="m1:attempt-current",
            expected_seed=51001,
            expected_map="Green Haven.map",
        )
        is False
    )
    # Missing attempt_uid with only bare match_id + matching seed -> REJECTED!
    assert (
        _record_identity_matches(
            {
                "kind": "header",
                "match_uid": "m1",
                "seed": 51001,
                "map": "Green Haven",
            },
            expected_match_uid="m1",
            expected_attempt_uid="m1:attempt-current",
            expected_seed=51001,
            expected_map="Green Haven.map",
        )
        is False
    )
    # Exact attempt_uid match -> ACCEPTED!
    assert (
        _record_identity_matches(
            {
                "kind": "header",
                "attempt_uid": "m1:attempt-current",
                "match_uid": "m1",
                "seed": 51001,
                "map": "Green Haven",
            },
            expected_match_uid="m1",
            expected_attempt_uid="m1:attempt-current",
            expected_seed=51001,
            expected_map="Green Haven.map",
        )
        is True
    )
    # ai/run.py bridge format (writes exact attempt_uid into match_uid when attempt_uid absent) -> ACCEPTED!
    assert (
        _record_identity_matches(
            {
                "kind": "header",
                "match_uid": "m1:attempt-current",
                "seed": 51001,
                "map": "Green Haven",
            },
            expected_match_uid="m1",
            expected_attempt_uid="m1:attempt-current",
            expected_seed=51001,
            expected_map="Green Haven.map",
        )
        is True
    )

    # End-to-end check: sibling FFA4 journal with identical seed MUST NOT leak ticks into current attempt!
    match_dir = tmp_path / "records"
    _write_gzip_journal(
        match_dir / "sibling_seat2.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "ffa:leg0:att0",
                "match_uid": "ffa:leg0",
                "seed": 55555,
                "map": "Green Haven",
            },
            {"kind": "decision", "tick": 100},
            {"kind": "decision", "tick": 200},
        ],
    )
    _write_gzip_journal(
        match_dir / "bare_matchid_seat2.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "match_uid": "ffa:leg1",
                "seed": 55555,
                "map": "Green Haven",
            },
            {"kind": "decision", "tick": 300},
        ],
    )
    _write_gzip_journal(
        match_dir / "current_seat2.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "ffa:leg1:att7",
                "match_uid": "ffa:leg1",
                "seed": 55555,
                "map": "Green Haven",
            },
            {"kind": "decision", "tick": 450},
        ],
    )
    ticks = collect_per_seat_activity_ticks(
        seats=[2],
        match_dir=match_dir,
        expected_match_uid="ffa:leg1",
        expected_attempt_uid="ffa:leg1:att7",
        expected_seed=55555,
        expected_map="Green Haven.map",
    )
    assert ticks == {2: [450]}


def test_p04_o1_partitioned_and_indexed_archive_collection(tmp_path):
    # 1. Partitioned `by_attempt/<attempt>` directory: ZERO historical files scanned!
    part_root = tmp_path / "partitioned"
    for m_i in range(25):
        att = f"match-{m_i:02d}:att-0"
        pdir = attempt_records_dir(part_root, att)
        for sl in (1, 2, 3, 4):
            _write_gzip_journal(
                pdir / f"seat_{sl}.jsonl.gz",
                [
                    {
                        "kind": "header",
                        "seat": sl,
                        "attempt_uid": att,
                        "match_uid": f"match-{m_i:02d}",
                        "seed": 60000 + m_i,
                    },
                    {"kind": "decision", "tick": 50 + sl},
                ],
            )
    idx_part = AttemptArchiveIndex(part_root)
    ticks_24 = collect_per_seat_activity_ticks(
        seats=[1, 2, 3, 4],
        match_dir=part_root,
        expected_match_uid="match-24",
        expected_attempt_uid="match-24:att-0",
        expected_seed=60024,
        archive_index=idx_part,
    )
    assert ticks_24 == {1: [51], 2: [52], 3: [53], 4: [54]}
    # Partitioned lookup reads ONLY the 4 files for match-24 and ZERO historical headers!
    assert idx_part.full_reads == 4
    assert idx_part.header_reads == 0

    # 2. Flat directory with `AttemptArchiveIndex`: O(1) incremental work per new match!
    flat_root = tmp_path / "flat"
    idx_flat = AttemptArchiveIndex(flat_root)
    for m_i in range(15):
        att = f"flat-{m_i:02d}:att-0"
        for sl in (1, 2):
            _write_gzip_journal(
                flat_root / f"m{m_i:02d}_s{sl}.jsonl.gz",
                [
                    {
                        "kind": "header",
                        "seat": sl,
                        "attempt_uid": att,
                        "match_uid": f"flat-{m_i:02d}",
                        "seed": 70000 + m_i,
                    },
                    {"kind": "decision", "tick": 100 + m_i},
                ],
            )
        prev_full = idx_flat.full_reads
        prev_hdr = idx_flat.header_reads
        got = collect_per_seat_activity_ticks(
            seats=[1, 2],
            match_dir=flat_root,
            expected_match_uid=f"flat-{m_i:02d}",
            expected_attempt_uid=att,
            expected_seed=70000 + m_i,
            archive_index=idx_flat,
        )
        assert got == {1: [100 + m_i], 2: [100 + m_i]}
        # Every new match reads ONLY its own 2 files (full) and ONLY its own 2 new headers!
        assert idx_flat.full_reads - prev_full == 2
        assert idx_flat.header_reads - prev_hdr == 2


def test_p04_elimination_tick_clipping_removes_post_death_ghost_looks_and_silence():
    # 20,000-tick match; seat 1 survives to 20,000; seat 2 eliminated at tick 4,000!
    # Seat 2 has healthy looks every 50 ticks up to 3951 PLUS post-elimination ghost looks at 11000 & 18500.
    s1_ticks = list(range(1, 20001, 50))
    s2_ticks = [*range(1, 4000, 50), 11000, 18500]
    metrics = compute_per_seat_look_metrics(
        seats=[1, 2],
        activity_ticks_by_slot={1: s1_ticks, 2: s2_ticks},
        final_tick=20000,
        elimination_ticks={2: 4000},
        max_p95_ticks=150.0,
    )
    assert metrics["ai_entered"] is True
    # Ghost looks at 11000 and 18500 MUST NOT inflate seat 2's look_count, max_gap, p95, or blind_share!
    assert metrics["per_seat_looks"]["2"] == len(range(1, 4000, 50))
    assert metrics["per_seat_max_gap"]["2"] <= 50
    assert metrics["per_seat_p95"]["2"] <= 50.0
    assert metrics["per_seat_blind_share"]["2"] == 0.0
    assert metrics["max_look_gap_ticks"] <= 50


# ---------------------------------------------------------------------------
# 6. Astra P1 #9 — Native Readiness Contract & `play_package/build.py`
# ---------------------------------------------------------------------------


def test_p19_native_require_strict_enforcement_and_readiness_metadata(monkeypatch):
    # 1. Structured readiness() never raises and exposes complete provenance metadata
    monkeypatch.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
    monkeypatch.delenv("SAMURAI_DISABLE_NATIVE", raising=False)
    info = _native.readiness()
    assert set(info.keys()) >= {
        "ready",
        "enabled",
        "required",
        "disabled",
        "arch",
        "expected_abi_version",
        "abi_version",
        "dll_path",
        "sha256",
        "error",
    }
    if info["ready"]:
        assert info["abi_version"] == _native.ABI_VERSION
        assert info["dll_path"] and Path(info["dll_path"]).is_file()
        assert info["sha256"] and len(info["sha256"]) == 64

    # 2. SAMURAI_REQUIRE_NATIVE=1 + SAMURAI_DISABLE_NATIVE=1 MUST raise RuntimeError!
    monkeypatch.setenv("SAMURAI_REQUIRE_NATIVE", "1")
    monkeypatch.setenv("SAMURAI_DISABLE_NATIVE", "1")
    conflict_info = _native.readiness()
    assert conflict_info["ready"] is False
    assert conflict_info["required"] is True and conflict_info["disabled"] is True
    with pytest.raises(RuntimeError, match="SAMURAI_REQUIRE_NATIVE"):
        _native.enabled()
    with pytest.raises(RuntimeError, match="SAMURAI_REQUIRE_NATIVE"):
        _native.require_native()

    # 3. SAMURAI_REQUIRE_NATIVE=1 + unavailable library MUST raise RuntimeError!
    monkeypatch.delenv("SAMURAI_DISABLE_NATIVE", raising=False)
    monkeypatch.setattr(_native, "_LIB", None)
    monkeypatch.setattr(_native, "_LIB_PATH", None)
    monkeypatch.setattr(_native, "_LIB_SHA256", None)
    monkeypatch.setattr(_native, "_LIB_ABI_VERSION", None)
    monkeypatch.setattr(_native, "_LOAD_ERROR", "simulated missing dll")
    monkeypatch.setattr(_native, "_LOAD_TRIED", True)
    with pytest.raises(RuntimeError, match="simulated missing dll"):
        _native.enabled()
    with pytest.raises(RuntimeError, match="simulated missing dll"):
        _native.raw_library()

    # live_batch._collect_native_provenance surfaces readiness cleanly without crashing
    prov = _collect_native_provenance()
    assert prov["ready"] is False
    assert "simulated missing dll" in str(prov.get("error", ""))


def test_p19_play_package_build_requires_core_dll_and_supports_opt_out_and_kern(
    tmp_path, monkeypatch
):
    fake_game = tmp_path / "fake_game"
    (fake_game / "ucp" / "modules" / "villagestudio-0.1.0").mkdir(parents=True)
    for fname in ("definition.yml", "init.lua", "logik.lua", "eye.lua"):
        (fake_game / "ucp" / "modules" / "villagestudio-0.1.0" / fname).write_text(
            "-- stub\n", encoding="utf-8"
        )
    (fake_game / "ucp-config.yml").write_text("config-full: {}\n", encoding="utf-8")

    # 1. Missing required samurai_core.dll -> FileNotFoundError by default!
    monkeypatch.setattr(
        play_build,
        "CORE_DLL_CANDIDATES",
        (("x86_64", "crates/samurai-core/target/nonexistent/samurai_core.dll"),),
    )
    with pytest.raises(FileNotFoundError, match="samurai_core.dll"):
        play_build.contents(str(fake_game))

    # 2. Explicit allow_missing_native=True succeeds and records status in native_manifest.json
    files_opt_out = play_build.contents(str(fake_game), allow_missing_native=True)
    manifest_out = json.loads(files_opt_out["Selfaware-AI/native_manifest.json"].decode("utf-8"))
    assert manifest_out["allow_missing_native"] is True
    assert manifest_out["core"] == []

    # 3. Missing optional samurai_kern.dll when include_kern=True -> FileNotFoundError!
    monkeypatch.setattr(
        play_build,
        "KERN_DLL_CANDIDATES",
        (("i686", "crates/samurai-kern/target/nonexistent/samurai_kern.dll"),),
    )
    with pytest.raises(FileNotFoundError, match="samurai_kern.dll"):
        play_build.contents(str(fake_game), allow_missing_native=True, include_kern=True)

    # 4. With real core DLL (if built in repo), manifest includes SHA-256 and bundled binary!
    real_core = REPO_ROOT / "crates" / "samurai-core" / "target" / "release" / "samurai_core.dll"
    if real_core.is_file():
        monkeypatch.setattr(
            play_build,
            "CORE_DLL_CANDIDATES",
            (("x86_64", "crates/samurai-core/target/release/samurai_core.dll"),),
        )
        files_ok = play_build.contents(str(fake_game))
        key = "Selfaware-AI/crates/samurai-core/target/release/samurai_core.dll"
        assert key in files_ok
        m_ok = json.loads(files_ok["Selfaware-AI/native_manifest.json"].decode("utf-8"))
        assert m_ok["allow_missing_native"] is False
        assert m_ok["core"][0]["sha256"] == hashlib.sha256(real_core.read_bytes()).hexdigest()
