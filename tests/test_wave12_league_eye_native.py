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
from selfaware.game.ucp import instanzen, shc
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
    _assert_private_worker_target,
    _is_junction_or_symlink,
    _is_reparse_or_symlink,
    create_directory_junction,
    provision_worker,
    provision_workers,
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
    ZeroRestartMatchLoop,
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

    _PAGE = 1 << 16

    def __init__(self) -> None:
        self._pages: dict[int, bytearray] = {}
        self.calls: dict[str, int] = {
            "readString": 0,
            "readInteger": 0,
            "readSmallInteger": 0,
            "readByte": 0,
        }

    def write_bytes(self, addr: int, data: bytes) -> None:
        page_sz = self._PAGE
        pos = 0
        rem = len(data)
        cur = addr
        while rem > 0:
            pidx, off = divmod(cur, page_sz)
            take = min(rem, page_sz - off)
            page = self._pages.get(pidx)
            if page is None:
                page = self._pages[pidx] = bytearray(page_sz)
            page[off : off + take] = data[pos : pos + take]
            cur += take
            pos += take
            rem -= take

    def write_i32(self, addr: int, val: int) -> None:
        self.write_bytes(addr, struct.pack("<i", int(val)))

    def write_i16(self, addr: int, val: int) -> None:
        self.write_bytes(addr, struct.pack("<h", int(val)))

    def write_u8(self, addr: int, val: int) -> None:
        pidx, off = divmod(addr, self._PAGE)
        page = self._pages.get(pidx)
        if page is None:
            page = self._pages[pidx] = bytearray(self._PAGE)
        page[off] = int(val) & 0xFF

    def write_cstring(self, addr: int, text: str) -> None:
        self.write_bytes(addr, text.encode("latin-1") + b"\x00")

    def read_bytes(self, addr: int, length: int) -> bytes:
        page_sz = self._PAGE
        out = bytearray(length)
        pos = 0
        rem = length
        cur = addr
        while rem > 0:
            pidx, off = divmod(cur, page_sz)
            take = min(rem, page_sz - off)
            page = self._pages.get(pidx)
            if page is not None:
                out[pos : pos + take] = page[off : off + take]
            cur += take
            pos += take
            rem -= take
        return bytes(out)

    def read_string(self, addr: int, length: int | None = None) -> bytes | str:
        self.calls["readString"] += 1
        if length is None:
            out = bytearray()
            cur = addr
            while len(out) < 1024:
                pidx, off = divmod(cur, self._PAGE)
                page = self._pages.get(pidx)
                b = page[off] if page is not None else 0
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
        pidx, off = divmod(addr, self._PAGE)
        page = self._pages.get(pidx)
        return page[off] if page is not None else 0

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
    snap_bulk.pop("whole", None)
    snap_scalar.pop("whole", None)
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


@pytest.mark.parametrize("fail_stage", ["open", "seek", "write", "flush"])
def test_p15_eye_lua_checked_write_preserves_dedup_and_retries_terminal_game_over(
    tmp_path, monkeypatch, fail_stage
):
    """If ANY stage of writing `eye.json` fails on a same-tick `game_over=1` transition,
    `eye.lua` MUST restore/preserve the prior `eye.json` intact, NOT advance dedup state,
    and cleanly retry & persist `game_over=1` on the very next tick!"""
    mem = _SparseMemory()
    _populate_full_match_ram(mem)
    TICK = 0x0117CADC
    GAME_OVER = 0x0117D500
    SEED = 0x01A279C4
    mem.write_i32(TICK, 100)
    mem.write_i32(GAME_OVER, 0)

    monkeypatch.chdir(tmp_path)
    lua, mod, out_path = _load_eye_lua(tmp_path, mem, allow_bulk=True)

    # Wrap `io.open` before first healthy tick so the persistent single open handle (`w+b`)
    # can inject a one-shot failure at `fail_stage` on the same-tick `game_over=1` transition.
    lua.execute(
        f"""
_G._fail_stage = "{fail_stage}"
_G._fail_armed = false
local _real_open = io.open
io.open = function(path, mode)
  if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    if _G._fail_armed and _G._fail_stage == "open" then
      _G._fail_armed = false
      return nil, "EACCES", 13
    end
    local f, err, code = _real_open(path, mode)
    if not f then return f, err, code end
    local proxy = {{}}
    function proxy:setvbuf(...)
      return f:setvbuf(...)
    end
    function proxy:seek(...)
      if _G._fail_armed and _G._fail_stage == "seek" then
        _G._fail_armed = false
        return nil, "EIO"
      end
      return f:seek(...)
    end
    function proxy:write(...)
      if _G._fail_armed and _G._fail_stage == "write" then
        _G._fail_armed = false
        f:write("{{")
        return nil, "ENOSPC"
      end
      return f:write(...)
    end
    function proxy:flush()
      if _G._fail_armed and _G._fail_stage == "flush" then
        _G._fail_armed = false
        return nil, "EIO"
      end
      return f:flush()
    end
    function proxy:close()
      return f:close()
    end
    return proxy
  end
  return _real_open(path, mode)
end
"""
    )

    # First healthy tick writes game_over=0 (and seeds lastGoodBytes in eye.lua)
    mod.tick()
    first = json.loads(out_path.read_text(encoding="utf-8"))
    assert first["tick"] == 100 and first["game_over"] == 0
    assert first["write"] == first["written"]

    if fail_stage == "open":
        # Fresh eye instance encountering EACCES on initial `io.open(OUT, "w+b")` preserves prior file
        lua, mod, out_path = _load_eye_lua(tmp_path, mem, allow_bulk=True)
        lua.execute(
            """
_G._fail_open_once = true
local _real_open = io.open
io.open = function(path, mode)
  if _G._fail_open_once and type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    _G._fail_open_once = false
    return nil, "EACCES", 13
  end
  return _real_open(path, mode)
end
"""
        )
    else:
        lua.execute("_G._fail_armed = true")

    mem.write_i32(GAME_OVER, 1)  # SAME tick=100, SAME view=14!
    mod.tick()

    # Prior eye.json MUST remain intact (never torn or overwritten with partial JSON)
    after_fail = json.loads(out_path.read_text(encoding="utf-8"))
    assert after_fail["tick"] == 100 and after_fail["game_over"] == 0

    # Very next tick (STILL tick=100, view=14, game_over=1!) MUST retry and succeed!
    mod.tick()
    after_retry = json.loads(out_path.read_text(encoding="utf-8"))
    assert after_retry["tick"] == 100 and after_retry["game_over"] == 1
    assert after_retry["write"] == after_retry["written"]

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


# ---------------------------------------------------------------------------
# 7. Wave 12.1B — Astra Sign-Off Blockers #1–#6 Adversarial Regressions
# ---------------------------------------------------------------------------


def test_wave12_1b_astra1_reprovisioning_legacy_shared_junction_never_mutates_base(tmp_path):
    """Astra #1: Reprovisioning a synthetic legacy worker whose `ucp/modules` (or `ucp`,
    `ucp/villagestudio`, `ucp/modules/villagestudio-0.1.0`) is NTFS-junctioned to `base_install`
    MUST detach ONLY the reparse point and NEVER mutate `base/ucp/modules/villagestudio-0.1.0/init.lua`
    (6 bytes stays 6 bytes) or create extra Lua files or sibling junctions inside `base`!"""
    base = tmp_path / "base_legacy"
    vs_mod_base = base / "ucp" / "modules" / "villagestudio-0.1.0"
    vs_mod_base.mkdir(parents=True)
    (vs_mod_base / "definition.yml").write_text(
        "name: villagestudio\nversion: 0.1.0\ntype: module\n", encoding="utf-8"
    )
    init_sentinel = b"OLD123"
    assert len(init_sentinel) == 6
    (vs_mod_base / "init.lua").write_bytes(init_sentinel)

    sib_base = base / "ucp" / "modules" / "framework-3.0.8"
    sib_base.mkdir(parents=True)
    (sib_base / "sentinel.txt").write_text("keep-me\n", encoding="utf-8")

    (base / "ucp" / "villagestudio").mkdir(parents=True)
    (base / "ucp" / "villagestudio" / "helper.lua").write_text("-- base helper\n", encoding="utf-8")
    (base / "Stronghold Crusader.exe").write_bytes(b"MZ-base")

    base_modules_entries_before = sorted(p.name for p in (base / "ucp" / "modules").iterdir())
    base_vs_mod_entries_before = sorted(p.name for p in vs_mod_base.iterdir())
    base_vs_entries_before = sorted(p.name for p in (base / "ucp" / "villagestudio").iterdir())

    # Exact Astra #1 repro: legacy worker with `worker/ucp/modules` junctioned to `base/ucp/modules`
    # AND `worker/ucp/villagestudio` junctioned to `base/ucp/villagestudio`
    worker_a = tmp_path / "workers" / "legacy_worker_modules_junc"
    (worker_a / "ucp").mkdir(parents=True)
    create_directory_junction(worker_a / "ucp" / "modules", base / "ucp" / "modules")
    create_directory_junction(worker_a / "ucp" / "villagestudio", base / "ucp" / "villagestudio")
    assert _is_junction_or_symlink(worker_a / "ucp" / "modules")
    assert _is_junction_or_symlink(worker_a / "ucp" / "villagestudio")

    layout_a = provision_worker(base_install=base, worker_dir=worker_a, worker_id="legacy_a")

    # Base install MUST be 100% immutable: 6-byte init.lua stays 6 bytes, ZERO extra Lua files!
    assert (vs_mod_base / "init.lua").read_bytes() == init_sentinel
    assert len((vs_mod_base / "init.lua").read_bytes()) == 6
    assert sorted(p.name for p in vs_mod_base.iterdir()) == base_vs_mod_entries_before
    assert not (vs_mod_base / "logik.lua").exists()
    assert not (vs_mod_base / "eye.lua").exists()
    assert (
        sorted(p.name for p in (base / "ucp" / "modules").iterdir()) == base_modules_entries_before
    )
    assert (
        sorted(p.name for p in (base / "ucp" / "villagestudio").iterdir()) == base_vs_entries_before
    )
    assert (sib_base / "sentinel.txt").read_text(encoding="utf-8").strip() == "keep-me"

    # Worker has REAL private directories with canonical repo Lua files
    assert not _is_junction_or_symlink(worker_a / "ucp")
    assert not _is_junction_or_symlink(worker_a / "ucp" / "modules")
    assert not _is_junction_or_symlink(worker_a / "ucp" / "modules" / "villagestudio-0.1.0")
    assert not _is_junction_or_symlink(worker_a / "ucp" / "villagestudio")
    assert (
        worker_a / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
    ).read_bytes() == INIT_LUA.read_bytes()
    assert (
        worker_a / "ucp" / "modules" / "villagestudio-0.1.0" / "logik.lua"
    ).read_bytes() == LOGIK_LUA.read_bytes()
    assert (
        worker_a / "ucp" / "modules" / "villagestudio-0.1.0" / "eye.lua"
    ).read_bytes() == EYE_LUA.read_bytes()
    assert (worker_a / "ucp" / "villagestudio" / "logik.lua").read_bytes() == LOGIK_LUA.read_bytes()
    assert (worker_a / "ucp" / "villagestudio" / "eye.lua").read_bytes() == EYE_LUA.read_bytes()

    # Also test legacy junction on `worker/ucp` itself AND on `villagestudio-0.1.0` directly!
    worker_b = tmp_path / "workers" / "legacy_worker_ucp_junc"
    worker_b.mkdir(parents=True)
    create_directory_junction(worker_b / "ucp", base / "ucp")
    assert _is_junction_or_symlink(worker_b / "ucp")
    layout_b = provision_worker(base_install=base, worker_dir=worker_b, worker_id="legacy_b")
    assert (vs_mod_base / "init.lua").read_bytes() == init_sentinel
    assert sorted(p.name for p in vs_mod_base.iterdir()) == base_vs_mod_entries_before
    assert not _is_junction_or_symlink(worker_b / "ucp")
    assert not _is_junction_or_symlink(worker_b / "ucp" / "modules")

    # Fail-closed guard `_assert_private_worker_target` rejects writing through ANY junction ancestor!
    worker_c = tmp_path / "workers" / "guard_probe"
    (worker_c / "ucp").mkdir(parents=True)
    create_directory_junction(worker_c / "ucp" / "modules", base / "ucp" / "modules")
    with pytest.raises(RuntimeError, match="junction/symlink"):
        _assert_private_worker_target(
            worker_c, base, worker_c / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
        )

    teardown_worker(layout_a)
    teardown_worker(layout_b)
    teardown_worker(worker_c)
    assert (vs_mod_base / "init.lua").read_bytes() == init_sentinel


def test_wave12_1b_astra2_direct_verify_install_bundled_drift_registry_override_and_befehl_kanal(
    tmp_path, monkeypatch
):
    """Astra #2a, #2b, #2c:
    - 2a: Direct `verify_install(..., competitive_league=True)` fails closed (`ok=False, ready=False`)
      on bundled `logik.lua`, `eye.lua`, or `init.lua` drift even without passing `require_canonical_fallback`.
    - 2b: `_resolve_instance_dir()` honors `instanzen.py` / `instanzen.json` / `SHC_INSTANZEN_DATEI`
      registry overrides for `hillclimb-vanilla` / `hillclimb-ascension` identically to `instanzen.py`
      and `start_check.py`.
    - 2c: Consecutive `_scoped_live_batch_env` contexts for `alpha` then `beta` invalidate/rebind
      `befehl.py` so `shc._kanal().BEFEHL` points to `alpha/.../befehl.json` then `beta/.../befehl.json`!"""
    from tests.test_wave11_league_governance_creator_toolkit import (
        _populate_clean_competitive_install,
    )

    # --- 2a: Direct verify_install(..., competitive_league=True) rejects bundled logik/eye/init drift ---
    for target_lua in ("logik.lua", "eye.lua", "init.lua"):
        inst = tmp_path / f"inst_bundled_{target_lua.replace('.', '_')}"
        _populate_clean_competitive_install(inst, balance_mode="vanilla")
        # Baseline clean install passes direct verify_install(competitive_league=True)
        rep_ok = verify_install(
            inst,
            balance_mode="vanilla",
            required_maps=("Green Haven.map",),
            ausgleich=FAIR_AUSGLEICH_VALUE,
            competitive_league=True,
        )
        assert rep_ok.ok is True and rep_ok.ready is True, rep_ok.errors

        # Drift ONLY the bundled module copy under ucp/modules/villagestudio-0.1.0/<target_lua>
        bundled_file = inst / "ucp" / "modules" / "villagestudio-0.1.0" / target_lua
        bundled_file.write_bytes(bundled_file.read_bytes() + b"\n-- drifted bundled copy\n")
        rep_bad = verify_install(
            inst,
            balance_mode="vanilla",
            required_maps=("Green Haven.map",),
            ausgleich=FAIR_AUSGLEICH_VALUE,
            competitive_league=True,
        )
        assert rep_bad.ok is False, (
            f"Expected direct verify_install to reject bundled {target_lua} drift"
        )
        assert rep_bad.ready is False
        assert any(target_lua in e for e in rep_bad.errors), rep_bad.errors

    # --- 2b: Registry override agreement across live_batch, instanzen, and start_check ---
    monkeypatch.delenv("SHC_INSTANZ", raising=False)
    monkeypatch.delenv("SHC_SPIELORDNER", raising=False)
    monkeypatch.delenv("START_CHECK_FOLDER", raising=False)
    monkeypatch.delenv("SHC_INSTANZEN_DATEI", raising=False)

    custom_stamm = tmp_path / "custom_ucp_root"
    ov_van = custom_stamm / "Custom-HV-Override"
    ov_asc = custom_stamm / "Custom-HA-Override"
    ov_van.mkdir(parents=True)
    ov_asc.mkdir(parents=True)
    reg_file = tmp_path / "instanzen_override.json"
    reg_file.write_text(
        json.dumps(
            {
                "stamm": str(custom_stamm),
                "vorgabe": "hillclimb-vanilla",
                "instanzen": [
                    {"nummer": 201, "name": "hillclimb-vanilla", "ordner": "Custom-HV-Override"},
                    {"nummer": 202, "name": "hillclimb-ascension", "ordner": "Custom-HA-Override"},
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(instanzen, "LISTE", str(reg_file))
    monkeypatch.setattr(start_check, "INSTANCES", str(reg_file))

    for alias, expected_dir, expected_bal in (
        ("hillclimb-vanilla", ov_van, "vanilla"),
        ("hillclimb-ascension", ov_asc, "ascension"),
    ):
        lb_dir, lb_bal = _resolve_instance_dir(alias)
        inst_dir = Path(instanzen.resolve_root(alias)).resolve()
        sc_dir = Path(start_check.folder(alias)).resolve()
        assert lb_bal == expected_bal
        assert os.path.normcase(str(lb_dir)) == os.path.normcase(str(expected_dir.resolve()))
        assert os.path.normcase(str(lb_dir)) == os.path.normcase(str(inst_dir))
        assert os.path.normcase(str(lb_dir)) == os.path.normcase(str(sc_dir))

    # Also honor explicit SHC_INSTANZEN_DATEI env override
    env_reg_dir = tmp_path / "env_reg_hv"
    env_reg_dir.mkdir(parents=True)
    env_reg_file = tmp_path / "env_instanzen.json"
    env_reg_file.write_text(
        json.dumps(
            {
                "stamm": str(tmp_path),
                "vorgabe": "hillclimb-vanilla",
                "instanzen": [{"nummer": 203, "name": "hillclimb-vanilla", "ordner": "env_reg_hv"}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SHC_INSTANZEN_DATEI", str(env_reg_file))
    lb_env_dir, lb_env_bal = _resolve_instance_dir("hillclimb-vanilla")
    assert lb_env_bal == "vanilla"
    assert os.path.normcase(str(lb_env_dir)) == os.path.normcase(str(env_reg_dir.resolve()))

    # --- 2c: Consecutive `_scoped_live_batch_env` contexts rebind `shc._kanal().BEFEHL` ---
    alpha = tmp_path / "worker_alpha"
    beta = tmp_path / "worker_beta"
    (alpha / "ucp" / "villagestudio").mkdir(parents=True)
    (beta / "ucp" / "villagestudio").mkdir(parents=True)

    with _scoped_live_batch_env(instance="hillclimb-vanilla", inst_dir=alpha):
        chan_a = shc._kanal()
        assert os.path.normcase(os.path.abspath(chan_a.BEFEHL)) == os.path.normcase(
            str((alpha / "ucp" / "villagestudio" / "befehl.json").resolve())
        )
        assert os.path.normcase(os.path.abspath(chan_a.SPIEL)) == os.path.normcase(
            str(alpha.resolve())
        )

    with _scoped_live_batch_env(instance="hillclimb-vanilla", inst_dir=beta):
        chan_b = shc._kanal()
        assert os.path.normcase(os.path.abspath(chan_b.BEFEHL)) == os.path.normcase(
            str((beta / "ucp" / "villagestudio" / "befehl.json").resolve())
        )
        assert os.path.normcase(os.path.abspath(chan_b.SPIEL)) == os.path.normcase(
            str(beta.resolve())
        )


def test_wave12_1b_astra3_spawn_validators_reject_empty_partial_rotated_and_contradictory():
    """Astra #3a, #3b, #3c:
    - 3a: `verify_gauntlet_match_provenance` rejects `corners={}` and `corners={8: 3}` when
      `startliste`/`spawn_corners` are absent.
    - 3b: `ZeroRestartMatchLoop.prepare_match()` rejects missing spawn geometry and rotated
      `startliste=[1,0,246,246,246,246,246,246]`.
    - 3c: Contradictory top-level (`corners`/`startliste`/`spawn_corners`) vs per-player `corner`
      fields fail closed in BOTH `live_batch.py` AND `worker_runner.py`."""
    exp_corners_g = (1, 3, 5, 7)

    def _mk_g_t1(
        *, players_override: list[dict[str, Any]] | None = None, **extra: Any
    ) -> dict[str, Any]:
        snap: dict[str, Any] = {
            "tick": 1,
            "map": "Green Haven",
            "seed": 71001,
            "ausgleich": 3,
            "freeze_learning": True,
            "balance_mode": "vanilla",
            "match_uid": "g-match-3",
            "attempt_uid": "g-att-3",
            "players": players_override
            if players_override is not None
            else [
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
        snap.update(extra)
        return snap

    term_g = {
        "tick": 8500,
        "game_over": 1,
        "map": "Green Haven",
        "seed": 71001,
        "ausgleich": 3,
        "balance_mode": "vanilla",
        "match_uid": "g-match-3",
        "attempt_uid": "g-att-3",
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
            expected_match_uid="g-match-3",
            expected_attempt_uid="g-att-3",
            expected_balance_mode="vanilla",
            observed_ausgleich_mem=3,
            observed_freeze_learning=True,
            ai_entered=True,
        )

    # 3a: corners={} and corners={8: 3} (without startliste/spawn_corners) MUST fail closed!
    res_empty = _chk_g(_mk_g_t1(corners={}))
    assert res_empty["ok"] is False and res_empty["map_and_spawn_ok"] is False
    res_unsched = _chk_g(_mk_g_t1(corners={8: 3}))
    assert res_unsched["ok"] is False and res_unsched["map_and_spawn_ok"] is False

    # 3c (live_batch): valid player-row corners MUST NOT mask contradictory top-level corners!
    valid_row_players = [
        {
            "slot": 1,
            "team": 1,
            "human_entry": 1,
            "current_ai": 16,
            "corner": 1,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 2,
            "team": 2,
            "human_entry": -1,
            "current_ai": 6,
            "corner": 3,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 3,
            "team": 2,
            "human_entry": -1,
            "current_ai": 2,
            "corner": 5,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 4,
            "team": 2,
            "human_entry": -1,
            "current_ai": 3,
            "corner": 7,
            "goods": _eye_24_goods(2000),
        },
    ]
    res_contra_g1 = _chk_g(
        _mk_g_t1(players_override=valid_row_players, corners={1: 7, 2: 5, 3: 3, 4: 1})
    )
    assert res_contra_g1["ok"] is False and res_contra_g1["map_and_spawn_ok"] is False
    assert any("contradictory" in e for e in res_contra_g1["errors"]), res_contra_g1["errors"]

    # Vice versa: valid top-level corners MUST NOT mask contradictory player-row corners!
    bad_row_players = [
        {
            "slot": 1,
            "team": 1,
            "human_entry": 1,
            "current_ai": 16,
            "corner": 7,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 2,
            "team": 2,
            "human_entry": -1,
            "current_ai": 6,
            "corner": 5,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 3,
            "team": 2,
            "human_entry": -1,
            "current_ai": 2,
            "corner": 3,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 4,
            "team": 2,
            "human_entry": -1,
            "current_ai": 3,
            "corner": 1,
            "goods": _eye_24_goods(2000),
        },
    ]
    res_contra_g2 = _chk_g(
        _mk_g_t1(players_override=bad_row_players, corners={1: 1, 2: 3, 3: 5, 4: 7})
    )
    assert res_contra_g2["ok"] is False and res_contra_g2["map_and_spawn_ok"] is False
    assert any("contradictory" in e for e in res_contra_g2["errors"]), res_contra_g2["errors"]

    # 3b: ZeroRestartMatchLoop.prepare_match() fails closed on missing or rotated startliste!
    def _run_prepare(snap_extra: dict[str, Any]) -> Tick1AssertionResult:
        def _send(cmd: dict[str, Any]) -> dict[str, Any]:
            if "startGold" in cmd:
                return {"ok": True}
            base_snap: dict[str, Any] = {
                "tick": 1,
                "map": cmd["karte"],
                "seed": cmd["seed"],
                "balance_mode": cmd["balance_mode"],
                "ausgleich": cmd["ausgleich"],
                "freeze_learning": cmd["freeze_learning"],
                "players": {
                    1: {"gold": 2000, "team": 1, "current_ai": 0, "goods": _eye_24_goods(2000)},
                    2: {"gold": 2000, "team": 2, "current_ai": 4, "goods": _eye_24_goods(2000)},
                },
            }
            base_snap.update(snap_extra)
            return base_snap

        loop = ZeroRestartMatchLoop(_send, freeze_learning=True)
        return loop.prepare_match(
            match_id="m_geom_3b",
            map_name="Green Haven.map",
            start_gold=2000,
            seed=4242,
            balance_mode="vanilla",
            seats=[1, 2],
            agents=["assassin_raider", "Wolf-Vanilla"],
            teams=[1, 2],
        )

    assert _run_prepare({"startliste": [0, 1, 246, 246, 246, 246, 246, 246]}).ok is True
    res_miss_pm = _run_prepare({})
    assert res_miss_pm.ok is False
    assert any("spawn geometry" in e for e in res_miss_pm.errors), res_miss_pm.errors
    res_rot_pm = _run_prepare({"startliste": [1, 0, 246, 246, 246, 246, 246, 246]})
    assert res_rot_pm.ok is False
    assert any("corner=" in e for e in res_rot_pm.errors), res_rot_pm.errors

    # 3c (worker_runner): valid player-row corners MUST NOT mask contradictory top-level corners!
    wr_contra = verify_tick1_resources(
        {
            "tick": 1,
            "map": "Green Haven.map",
            "seed": 4242,
            "ausgleich": 3,
            "freeze_learning": True,
            "corners": {1: 1, 2: 0},
            "players": [
                {"slot": 1, "team": 1, "corner": 0, "goods": _eye_24_goods(2000)},
                {"slot": 2, "team": 2, "corner": 1, "goods": _eye_24_goods(2000)},
            ],
        },
        expected_gold=2000,
        active_slots=[1, 2],
        expected_corners={1: 0, 2: 1},
        require_spawn_geometry=True,
    )
    assert wr_contra.ok is False
    assert any("contradictory" in e for e in wr_contra.errors), wr_contra.errors

    # Empty corners={} and unscheduled corners={8: 3} fail closed in worker_runner too!
    for bad_corners in ({}, {8: 3}):
        wr_bad = verify_tick1_resources(
            {
                "tick": 1,
                "map": "Green Haven.map",
                "seed": 4242,
                "ausgleich": 3,
                "freeze_learning": True,
                "corners": bad_corners,
                "players": [
                    {"slot": 1, "team": 1, "goods": _eye_24_goods(2000)},
                    {"slot": 2, "team": 2, "goods": _eye_24_goods(2000)},
                ],
            },
            expected_gold=2000,
            active_slots=[1, 2],
            expected_corners={1: 0, 2: 1},
            require_spawn_geometry=True,
        )
        assert wr_bad.ok is False


def test_wave12_1b_astra4_holdout_feasibility_and_1rep_2v2_opposing_exposure():
    """Astra #4a & #4b:
    - 4a: Live runner can build and dry-run BOTH a feasible 24-cell combined two-balance holdout
      panel (`balances=('vanilla', 'ascension')`, `for_promotion=True`) AND a feasible single-balance
      12-cell holdout panel without deadlocking, while keeping the strict 24-cell rule for
      cross-balance promotion.
    - 4b: Default 1-replicate live 2v2 schedule gives EVERY unordered pair in the 5-agent default
      roster (specifically including `SiegeFortress` and `Sovereign`!) opposing 2v2 exposure."""
    # --- 4a-1: Combined 24-cell two-balance holdout dry-run is feasible & promotion-ready ---
    rep_24 = run_live_league_batch(
        instance="hillclimb-vanilla",
        modes=("1v1", "2v2", "ffa4"),
        packs=["SamurAI", "Sovereign"],
        split="holdout",
        replicates=2,
        max_matches=2000,
        balances=("vanilla", "ascension"),
        for_promotion=True,
        promotion_candidate="SamurAI",
        promotion_incumbent="Sovereign",
        dry_run=True,
    )
    feas_24 = rep_24["promotion_feasibility"]
    assert rep_24["balances"] == ["vanilla", "ascension"]
    assert feas_24["feasible"] is True, feas_24["errors"]
    assert feas_24["cross_balance_promotion_ready"] is True
    assert feas_24["required_cell_count"] == 24
    assert feas_24["missing_cells"] == ()
    assert feas_24["underexposed_cells"] == ()
    assert feas_24["matched_parent_blocks"] >= 48

    # --- 4a-2: Single-balance Vanilla holdout dry-run evaluates against Vanilla's 12 cells ---
    rep_12 = build_league_dry_run_report(
        instance="hillclimb-vanilla",
        modes=("1v1", "2v2", "ffa4"),
        packs=["SamurAI", "Sovereign"],
        split="holdout",
        replicates=4,
        max_matches=2000,
        promotion_candidate="SamurAI",
        promotion_incumbent="Sovereign",
    )
    feas_12 = rep_12["promotion_feasibility"]
    assert feas_12["feasible"] is True, feas_12["errors"]
    assert feas_12["scope"] == "single_balance"
    assert feas_12["required_cell_count"] == 12
    assert feas_12["cross_balance_promotion_ready"] is False
    assert feas_12["missing_cells"] == ()
    assert feas_12["underexposed_cells"] == ()

    # --- 4a-3: Cross-balance `for_promotion=True` on single balance STILL fails closed ---
    rep_strict_fail = build_league_dry_run_report(
        instance="hillclimb-vanilla",
        modes=("1v1", "2v2", "ffa4"),
        packs=["SamurAI", "Sovereign"],
        split="holdout",
        replicates=4,
        max_matches=2000,
        for_promotion=True,
        promotion_candidate="SamurAI",
        promotion_incumbent="Sovereign",
    )
    assert rep_strict_fail["promotion_feasibility"]["feasible"] is False
    assert len(rep_strict_fail["promotion_feasibility"]["missing_cells"]) == 12

    # --- 4b: Default 1-replicate live 2v2 schedule gives ALL 10 unordered pairs opposing exposure ---
    sched_2v2_1rep = build_league_schedule("vanilla", modes=("2v2",), replicates=1)
    default_roster = ("SamurAI", "Sovereign", "EcoBoomer", "SiegeFortress", "Quartermaster")
    for i in range(len(default_roster)):
        for j in range(i + 1, len(default_roster)):
            a, b = default_roster[i], default_roster[j]
            opp_specs = [sp for sp in sched_2v2_1rep if spec_has_opposing_pair(sp, a, b)]
            assert len(opp_specs) >= 4, (
                f"Default 1-rep 2v2 schedule missing opposing exposure for ({a}, {b})!"
            )


def test_wave12_1b_astra5_companion_journal_header_isolation_and_flat_jsonl(tmp_path):
    """Astra #5a & #5b:
    - 5a: A valid primary journal header MUST NEVER admit rows from a same-stem companion
      `*.snapshots-*.jsonl.gz` whose own header carries a conflicting `attempt_uid`, bare
      `match_id`, or seed-only identity (in BOTH flat and partitioned directories).
    - 5b: Ordinary uncompressed flat `.jsonl` journals read cleanly without `TypeError`."""
    # --- 5a: Flat directory with valid primary + 3 poisoned same-stem companions ---
    flat_dir = tmp_path / "flat_companions"
    _write_gzip_journal(
        flat_dir / "seat2.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "m5:att-current",
                "match_uid": "m5",
                "seed": 55555,
                "map": "Green Haven",
            },
            {"kind": "decision", "tick": 120},
        ],
    )
    # Poisoned companion 1: conflicting attempt_uid
    _write_gzip_journal(
        flat_dir / "seat2.snapshots-000.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "m5:att-OTHER",
                "match_uid": "m5",
                "seed": 55555,
                "map": "Green Haven",
            },
            {"kind": "snapshot", "tick": 901},
        ],
    )
    # Poisoned companion 2: bare match_uid without attempt_uid
    _write_gzip_journal(
        flat_dir / "seat2.snapshots-001.jsonl.gz",
        [
            {"kind": "header", "seat": 2, "match_uid": "m5", "seed": 55555, "map": "Green Haven"},
            {"kind": "snapshot", "tick": 902},
        ],
    )
    # Poisoned companion 3: seed-only header
    _write_gzip_journal(
        flat_dir / "seat2.snapshots-002.jsonl.gz",
        [
            {"kind": "header", "seat": 2, "seed": 55555, "map": "Green Haven"},
            {"kind": "snapshot", "tick": 903},
        ],
    )
    # Valid companion 4: matching attempt_uid header -> SHOULD be admitted
    _write_gzip_journal(
        flat_dir / "seat2.snapshots-003.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "m5:att-current",
                "match_uid": "m5",
                "seed": 55555,
                "map": "Green Haven",
            },
            {"kind": "snapshot", "tick": 240},
        ],
    )

    ticks_flat = collect_per_seat_activity_ticks(
        seats=[2],
        match_dir=flat_dir,
        expected_match_uid="m5",
        expected_attempt_uid="m5:att-current",
        expected_seed=55555,
        expected_map="Green Haven.map",
    )
    assert ticks_flat == {2: [120, 240]}

    # Also test inside partitioned `by_attempt/<safe_attempt_uid>` directory!
    part_root = tmp_path / "part_companions"
    pdir = attempt_records_dir(part_root, "m5p:att-current")
    _write_gzip_journal(
        pdir / "seat2.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "m5p:att-current",
                "match_uid": "m5p",
                "seed": 55556,
            },
            {"kind": "decision", "tick": 150},
        ],
    )
    _write_gzip_journal(
        pdir / "seat2.snapshots-000.jsonl.gz",
        [
            {
                "kind": "header",
                "seat": 2,
                "attempt_uid": "m5p:att-CONFLICT",
                "match_uid": "m5p",
                "seed": 55556,
            },
            {"kind": "snapshot", "tick": 999},
        ],
    )
    ticks_part = collect_per_seat_activity_ticks(
        seats=[2],
        match_dir=part_root,
        expected_match_uid="m5p",
        expected_attempt_uid="m5p:att-current",
        expected_seed=55556,
    )
    assert ticks_part == {2: [150]}

    # --- 5b: Ordinary uncompressed flat `.jsonl` journal reads cleanly without TypeError ---
    plain_dir = tmp_path / "plain_jsonl"
    plain_dir.mkdir(parents=True)
    (plain_dir / "seat3.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "kind": "header",
                        "seat": 3,
                        "attempt_uid": "plain:att-1",
                        "match_uid": "plain",
                        "seed": 66601,
                    }
                ),
                json.dumps({"kind": "decision", "tick": 310}),
                json.dumps({"kind": "decision", "tick": 420}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    idx_plain = AttemptArchiveIndex(plain_dir)
    ticks_plain = collect_per_seat_activity_ticks(
        seats=[3],
        match_dir=plain_dir,
        expected_match_uid="plain",
        expected_attempt_uid="plain:att-1",
        expected_seed=66601,
        archive_index=idx_plain,
    )
    assert ticks_plain == {3: [310, 420]}


def test_wave12_1b_astra6_eye_lua_persistent_double_rename_preserves_prev_and_no_rename_no_truncation(
    tmp_path, monkeypatch
):
    """Astra #6a & #6b under single-handle in-place writer:
    - 6a: When `eye.json` writes fail persistently across multiple ticks (EACCES/ENOSPC),
      prior valid snapshot survives untouched and commits `game_over=1` cleanly once I/O recovers.
    - 6b: When `os.rename` is unavailable (`os.rename = nil`) and a write/seek/flush fails
      partway (writing only 7 bytes), `eye.lua` MUST immediately restore the full prior valid
      snapshot bytes to `OUT` and reset dedup state."""
    TICK = 0x0117CADC
    GAME_OVER = 0x0117D500

    # --- 6a: Persistent I/O failure across multiple ticks preserves prior valid snapshot ---
    dir_6a = tmp_path / "eye_6a"
    dir_6a.mkdir()
    monkeypatch.chdir(dir_6a)
    mem_a = _SparseMemory()
    _populate_full_match_ram(mem_a)
    mem_a.write_i32(TICK, 100)
    mem_a.write_i32(GAME_OVER, 0)
    lua_a, mod_a, out_a = _load_eye_lua(dir_6a, mem_a, allow_bulk=True)
    lua_a.execute(
        """
_G._block_out = false
local _real_open = io.open
io.open = function(path, mode)
  if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    if _G._block_out then
      return nil, "EACCES", 13
    end
    local f, err, code = _real_open(path, mode)
    if not f then return f, err, code end
    local proxy = {}
    function proxy:setvbuf(...) return f:setvbuf(...) end
    function proxy:seek(...)
      if _G._block_out then return nil, "EACCES" end
      return f:seek(...)
    end
    function proxy:write(...)
      if _G._block_out then return nil, "EACCES" end
      return f:write(...)
    end
    function proxy:flush()
      if _G._block_out then return nil, "EACCES" end
      return f:flush()
    end
    function proxy:close() return f:close() end
    return proxy
  end
  return _real_open(path, mode)
end
"""
    )

    mod_a.tick()
    prior_bytes_a = out_a.read_bytes()
    assert json.loads(prior_bytes_a.decode("utf-8"))["game_over"] == 0

    lua_a.execute("_G._block_out = true")
    mem_a.write_i32(GAME_OVER, 1)
    # Ticks 1..4 (persistent failure): prior valid snapshot MUST survive untouched!
    for _ in range(4):
        mod_a.tick()
        assert out_a.is_file() and out_a.read_bytes() == prior_bytes_a

    # Tick 5 (I/O recovers): OUT commits game_over=1 cleanly!
    lua_a.execute("_G._block_out = false")
    mod_a.tick()
    assert out_a.is_file()
    assert json.loads(out_a.read_text(encoding="utf-8"))["game_over"] == 1

    # --- 6b: No-rename (`os.rename = nil`) partial write/seek/flush restores full prior JSON ---
    for fail_mode in ("write", "flush", "seek"):
        dir_6b = tmp_path / f"eye_6b_{fail_mode}"
        dir_6b.mkdir()
        monkeypatch.chdir(dir_6b)
        mem_b = _SparseMemory()
        _populate_full_match_ram(mem_b)
        mem_b.write_i32(TICK, 200)
        mem_b.write_i32(GAME_OVER, 0)
        lua_b, mod_b, out_b = _load_eye_lua(dir_6b, mem_b, allow_bulk=True)
        lua_b.execute(
            f"""
os.rename = nil
_G._fail_mode = "{fail_mode}"
_G._fail_armed = false
local _real_open = io.open
io.open = function(path, mode)
  if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    local f, err, code = _real_open(path, mode)
    if not f then return f, err, code end
    local proxy = {{}}
    function proxy:setvbuf(...) return f:setvbuf(...) end
    function proxy:seek(...)
      if _G._fail_armed and _G._fail_mode == "seek" then
        _G._fail_armed = false
        return nil, "EIO"
      end
      return f:seek(...)
    end
    function proxy:write(s, ...)
      if _G._fail_armed and _G._fail_mode == "write" then
        _G._fail_armed = false
        f:write("CORRUPT")
        return nil, "ENOSPC"
      end
      return f:write(s, ...)
    end
    function proxy:flush()
      if _G._fail_armed and _G._fail_mode == "flush" then
        _G._fail_armed = false
        return nil, "EIO"
      end
      return f:flush()
    end
    function proxy:close() return f:close() end
    return proxy
  end
  return _real_open(path, mode)
end
"""
        )

        mod_b.tick()
        prior_bytes_b = out_b.read_bytes()
        assert len(prior_bytes_b) > 1000
        assert json.loads(prior_bytes_b.decode("utf-8"))["game_over"] == 0

        lua_b.execute("_G._fail_armed = true")
        mem_b.write_i32(GAME_OVER, 1)
        mod_b.tick()
        # OUT MUST NOT be truncated to 7 bytes; full prior valid JSON MUST be restored!
        assert out_b.read_bytes() == prior_bytes_b
        assert json.loads(out_b.read_text(encoding="utf-8"))["game_over"] == 0

        # Very next tick (same tick=200, game_over=1) retries and writes game_over=1!
        mod_b.tick()
        assert json.loads(out_b.read_text(encoding="utf-8"))["game_over"] == 1
        assert not (out_b.parent / "eye.json.prev").exists()


# ---------------------------------------------------------------------------
# Wave 12.2B — Astra #1–#6 Remaining Edge-Case Repros
# ---------------------------------------------------------------------------


def test_wave12_2b_astra1_worker_root_junction_raises_value_error_without_overwriting_target(
    tmp_path,
):
    """Astra #1: Creating `worker-alias -> existing_other_worker` with a 6-byte config inside
    `existing_other_worker` and calling `provision_worker(base, worker_alias)` MUST immediately
    raise `ValueError` BEFORE `.resolve()` / directory creation / file writes, leaving the
    6-byte config in `existing_other_worker` completely untouched!"""
    base = tmp_path / "base_install"
    _make_base_install_with_stale_bridge(base, balance_mode="vanilla")

    existing_other = tmp_path / "existing_other_worker"
    (existing_other / "ucp").mkdir(parents=True)
    sentinel_cfg = b"sixbyt"
    assert len(sentinel_cfg) == 6
    target_ucp_cfg = existing_other / "ucp" / "ucp-config.yml"
    target_root_cfg = existing_other / "ucp-config.yml"
    target_ucp_cfg.write_bytes(sentinel_cfg)
    target_root_cfg.write_bytes(sentinel_cfg)

    worker_alias = tmp_path / "worker-alias"
    create_directory_junction(worker_alias, existing_other)
    assert _is_reparse_or_symlink(worker_alias)

    try:
        with pytest.raises(ValueError, match="junction/symlink"):
            provision_worker(base, worker_alias)

        # Target worker's 6-byte configs MUST remain untouched at 6 bytes!
        assert target_ucp_cfg.read_bytes() == sentinel_cfg
        assert len(target_ucp_cfg.read_bytes()) == 6
        assert target_root_cfg.read_bytes() == sentinel_cfg
        assert len(target_root_cfg.read_bytes()) == 6
        assert not (existing_other / "Stronghold Crusader.exe").exists()

        # Also reject nested child under a junctioned parent AND junctioned workers_root!
        with pytest.raises(ValueError, match="junction/symlink"):
            provision_worker(base, worker_alias / "nested_worker")
        with pytest.raises(ValueError, match="junction/symlink"):
            provision_workers(base, worker_alias, 2)
        assert target_ucp_cfg.read_bytes() == sentinel_cfg
    finally:
        from tools.league.provision_workers import remove_junction_safe

        remove_junction_safe(worker_alias)
    assert target_ucp_cfg.read_bytes() == sentinel_cfg


def test_wave12_2b_astra2_shc_instanzen_datei_override_agreement_across_all_three(
    tmp_path, monkeypatch
):
    """Astra #2: When `SHC_INSTANZEN_DATEI` maps `hillclimb-vanilla -> Override` while the normal
    registry maps `hillclimb-vanilla -> Listed`, ALL THREE (`live_batch`, `instanzen`, and
    `start_check`) MUST resolve to `Override`."""
    monkeypatch.delenv("SHC_INSTANZ", raising=False)
    monkeypatch.delenv("SHC_SPIELORDNER", raising=False)
    monkeypatch.delenv("START_CHECK_FOLDER", raising=False)
    monkeypatch.delenv("SHC_INSTANZEN_DATEI", raising=False)

    listed_dir = tmp_path / "Listed"
    override_dir = tmp_path / "Override"
    listed_dir.mkdir(parents=True)
    override_dir.mkdir(parents=True)

    normal_reg = tmp_path / "normal_instanzen.json"
    normal_reg.write_text(
        json.dumps(
            {
                "stamm": str(tmp_path),
                "vorgabe": "hillclimb-vanilla",
                "instanzen": [
                    {"nummer": 301, "name": "hillclimb-vanilla", "ordner": "Listed"},
                ],
            }
        ),
        encoding="utf-8",
    )
    override_reg = tmp_path / "override_instanzen.json"
    override_reg.write_text(
        json.dumps(
            {
                "stamm": str(tmp_path),
                "vorgabe": "hillclimb-vanilla",
                "instanzen": [
                    {"nummer": 301, "name": "hillclimb-vanilla", "ordner": "Override"},
                ],
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(instanzen, "LISTE", str(normal_reg))
    monkeypatch.setattr(start_check, "INSTANCES", str(normal_reg))

    # Baseline without SHC_INSTANZEN_DATEI -> all three agree on Listed
    listed_norm = os.path.normcase(str(listed_dir.resolve()))
    lb_base, lb_base_bal = _resolve_instance_dir("hillclimb-vanilla")
    assert lb_base_bal == "vanilla"
    assert os.path.normcase(str(lb_base)) == listed_norm
    assert os.path.normcase(str(Path(instanzen.resolve_root("hillclimb-vanilla")).resolve())) == (
        listed_norm
    )
    assert os.path.normcase(str(Path(start_check.folder("hillclimb-vanilla")).resolve())) == (
        listed_norm
    )

    # With SHC_INSTANZEN_DATEI set -> ALL THREE MUST agree on Override!
    monkeypatch.setenv("SHC_INSTANZEN_DATEI", str(override_reg))
    override_norm = os.path.normcase(str(override_dir.resolve()))
    lb_ov, lb_ov_bal = _resolve_instance_dir("hillclimb-vanilla")
    inst_ov = Path(instanzen.resolve_root("hillclimb-vanilla")).resolve()
    sc_ov = Path(start_check.folder("hillclimb-vanilla")).resolve()

    assert lb_ov_bal == "vanilla"
    assert os.path.normcase(str(lb_ov)) == override_norm
    assert os.path.normcase(str(inst_ov)) == override_norm
    assert os.path.normcase(str(sc_ov)) == override_norm
    assert os.path.normcase(str(Path(instanzen.spielordner("hillclimb-vanilla")).resolve())) == (
        override_norm
    )


def test_wave12_2b_astra3_spawn_validation_key_order_independent_duplicate_seat_keys():
    """Astra #3: Duplicate normalized seat keys in `corners` (e.g. `'01'` and `'1'`) MUST fail
    closed in BOTH key orders in BOTH gauntlet (`live_batch.py`) AND worker validation
    (`worker_runner.py`), even when valid per-player `corner` rows are present!"""
    # --- 3a: Gauntlet provenance (`live_batch.py`) ---
    valid_players_g = [
        {
            "slot": 1,
            "team": 1,
            "human_entry": 1,
            "current_ai": 16,
            "corner": 1,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 2,
            "team": 2,
            "human_entry": -1,
            "current_ai": 6,
            "corner": 3,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 3,
            "team": 2,
            "human_entry": -1,
            "current_ai": 2,
            "corner": 5,
            "goods": _eye_24_goods(2000),
        },
        {
            "slot": 4,
            "team": 2,
            "human_entry": -1,
            "current_ai": 3,
            "corner": 7,
            "goods": _eye_24_goods(2000),
        },
    ]
    term_g = {
        "tick": 8500,
        "game_over": 1,
        "map": "Green Haven",
        "seed": 72001,
        "ausgleich": 3,
        "balance_mode": "vanilla",
        "match_uid": "g-dup-key",
        "attempt_uid": "g-dup-key:att1",
        "players": [
            {"slot": 1, "team": 1, "human_entry": 1, "current_ai": 16, "alive": 1},
            {"slot": 2, "team": 2, "human_entry": -1, "current_ai": 6, "alive": 0},
            {"slot": 3, "team": 2, "human_entry": -1, "current_ai": 2, "alive": 0},
            {"slot": 4, "team": 2, "human_entry": -1, "current_ai": 3, "alive": 0},
        ],
    }

    for dup_corners_g in (
        {"01": 7, "1": 1, "2": 3, "3": 5, "4": 7},
        {"1": 1, "01": 7, "2": 3, "3": 5, "4": 7},
    ):
        t1_g = {
            "tick": 1,
            "map": "Green Haven",
            "seed": 72001,
            "ausgleich": 3,
            "freeze_learning": True,
            "balance_mode": "vanilla",
            "match_uid": "g-dup-key",
            "attempt_uid": "g-dup-key:att1",
            "corners": dup_corners_g,
            "players": valid_players_g,
        }
        res_g = verify_gauntlet_match_provenance(
            t1_g,
            term_g,
            expected_enemy_kis=[6, 2, 3],
            expected_gold=2000,
            expected_map="Green Haven.map",
            expected_seed=72001,
            expected_corners=(1, 3, 5, 7),
            expected_match_uid="g-dup-key",
            expected_attempt_uid="g-dup-key:att1",
            expected_balance_mode="vanilla",
            observed_ausgleich_mem=3,
            observed_freeze_learning=True,
            ai_entered=True,
        )
        assert res_g["ok"] is False, f"Gauntlet accepted duplicate keys: {dup_corners_g}"
        assert res_g["map_and_spawn_ok"] is False
        assert any("duplicate_corner_seat_key" in e for e in res_g["errors"]), res_g["errors"]

    # --- 3b: Worker Tick-1 validation (`worker_runner.py`) ---
    for dup_corners_w in (
        {"01": 1, "1": 0, "2": 1},
        {"1": 0, "01": 1, "2": 1},
    ):
        res_w = verify_tick1_resources(
            {
                "tick": 1,
                "map": "Green Haven.map",
                "seed": 4242,
                "ausgleich": 3,
                "freeze_learning": True,
                "corners": dup_corners_w,
                "players": [
                    {"slot": 1, "team": 1, "corner": 0, "goods": _eye_24_goods(2000)},
                    {"slot": 2, "team": 2, "corner": 1, "goods": _eye_24_goods(2000)},
                ],
            },
            expected_gold=2000,
            active_slots=[1, 2],
            expected_corners={1: 0, 2: 1},
            require_spawn_geometry=True,
        )
        assert res_w.ok is False, f"Worker validation accepted duplicate keys: {dup_corners_w}"
        assert any("duplicate seat key" in e for e in res_w.errors), res_w.errors


def test_wave12_2b_astra4_duplicate_required_cells_and_conflicting_instance_balances(tmp_path):
    """Astra #4a & #4b:
    - 4a: Duplicate `promotion_required_cells` (`[("vanilla", 2000, "1v1"), ("ascension", 2000, "1v1")] * 12`)
      with `modes=("1v1",)` and `replicates=6` MUST return `feasible=False` and
      `cross_balance_promotion_ready=False` (reporting 8 distinct observed cells, NOT 24!).
    - 4b: Conflicting `instance` and `balances` (`hillclimb-vanilla` + `balances=("ascension",)` or
      `hillclimb-ascension` + `balances=("vanilla",)`) MUST raise `ValueError` in BOTH live and
      dry-run paths, and combined two-balance live execution outside dry-run raises a clear
      `ValueError`."""
    # --- 4a: Exact Astra repro for duplicate promotion_required_cells ---
    dup_cells = [("vanilla", 2000, "1v1"), ("ascension", 2000, "1v1")] * 12
    rep_dup = run_live_league_batch(
        instance="hillclimb-vanilla",
        modes=("1v1",),
        packs=["SamurAI", "Sovereign"],
        split="holdout",
        replicates=6,
        max_matches=2000,
        balances=("vanilla", "ascension"),
        for_promotion=True,
        promotion_candidate="SamurAI",
        promotion_incumbent="Sovereign",
        promotion_required_cells=dup_cells,
        dry_run=True,
    )
    feas_dup = rep_dup["promotion_feasibility"]
    assert feas_dup["feasible"] is False
    assert feas_dup["cross_balance_promotion_ready"] is False
    assert feas_dup["required_cell_count"] == 2
    assert feas_dup["observed_distinct_cell_count"] == 8
    assert any("duplicate_required_cells" in e for e in feas_dup["errors"]), feas_dup["errors"]
    assert any("insufficient_distinct_required_cells" in e for e in feas_dup["errors"]), feas_dup[
        "errors"
    ]

    # Also test deduplicated 2-cell list directly against check_promotion_schedule_feasibility
    sched_1v1 = build_league_schedule(
        "vanilla",
        balances=("vanilla", "ascension"),
        modes=("1v1",),
        packs=["SamurAI", "Sovereign"],
        split="holdout",
        replicates=6,
    )
    feas_short = check_promotion_schedule_feasibility(
        sched_1v1,
        candidate_id="SamurAI",
        incumbent_id="Sovereign",
        required_cells=[("vanilla", 2000, "1v1"), ("ascension", 2000, "1v1")],
        require_holdout=True,
    )
    assert feas_short["feasible"] is False
    assert feas_short["cross_balance_promotion_ready"] is False
    assert feas_short["observed_distinct_cell_count"] == 8

    # --- 4b: Conflicting instance & balances MUST raise ValueError (live & dry-run) ---
    for inst_name, bad_bals in (
        ("hillclimb-vanilla", ("ascension",)),
        ("hillclimb-ascension", ("vanilla",)),
    ):
        with pytest.raises(ValueError, match="Conflicting instance"):
            run_live_league_batch(
                instance=inst_name,
                out_dir=tmp_path / f"live_conflict_{inst_name}",
                modes=("1v1",),
                balances=bad_bals,
                dry_run=False,
            )
        with pytest.raises(ValueError, match="Conflicting instance"):
            build_league_dry_run_report(
                instance=inst_name,
                modes=("1v1",),
                balances=bad_bals,
            )

    # Combined two-balance execution outside dry-run raises a clear ValueError
    with pytest.raises(ValueError, match="dry_run"):
        run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=tmp_path / "live_two_bal",
            modes=("1v1",),
            balances=("vanilla", "ascension"),
            dry_run=False,
        )


def test_wave12_2b_astra5_journal_row_level_identity_contamination_flat_and_partitioned(tmp_path):
    """Astra #5: Companion `match.snapshots-1.jsonl.gz` with a matching `ffa:leg1:y` header
    followed by a contaminated row `{"kind": "snapshot", "tick": 313, "attempt_uid": "ffa:leg0:x"}`
    MUST return `[101]` ONLY (never `313`) in BOTH flat and partitioned layouts!"""
    for layout_name in ("flat", "partitioned"):
        root = tmp_path / f"astra5_{layout_name}"
        target_dir = root if layout_name == "flat" else attempt_records_dir(root, "ffa:leg1:y")
        _write_gzip_journal(
            target_dir / "match.jsonl.gz",
            [
                {
                    "kind": "header",
                    "seat": 2,
                    "attempt_uid": "ffa:leg1:y",
                    "match_uid": "ffa:leg1",
                    "seed": 77701,
                    "map": "Green Haven",
                },
                {"kind": "decision", "tick": 101},
            ],
        )
        _write_gzip_journal(
            target_dir / "match.snapshots-1.jsonl.gz",
            [
                {
                    "kind": "header",
                    "seat": 2,
                    "attempt_uid": "ffa:leg1:y",
                    "match_uid": "ffa:leg1",
                    "seed": 77701,
                    "map": "Green Haven",
                },
                {"kind": "snapshot", "tick": 313, "attempt_uid": "ffa:leg0:x"},
                {"kind": "snapshot", "tick": 314, "attempt_id": "ffa:leg0:x"},
                {"kind": "snapshot", "tick": 315, "match_id": "ffa:leg0"},
                {"kind": "snapshot", "tick": 316, "seed": 99999},
            ],
        )
        ticks = collect_per_seat_activity_ticks(
            seats=[2],
            match_dir=root,
            expected_match_uid="ffa:leg1",
            expected_attempt_uid="ffa:leg1:y",
            expected_seed=77701,
            expected_map="Green Haven.map",
        )
        assert ticks == {2: [101]}, f"{layout_name} layout admitted contaminated row(s): {ticks}"


def test_wave12_2b_astra6_lua_no_rename_stale_prev_rollback_preserves_tick_101(
    tmp_path, monkeypatch
):
    """Astra #6: With `os.rename = nil`, write tick 100, succeed tick 101 while failing `.prev`
    removal once (so `.prev` still holds tick 100 while `OUT` holds tick 101), then inject a
    7-byte partial write at tick 102 -> restored `OUT` MUST contain tick 101 (NOT stale tick 100)!"""
    TICK = 0x0117CADC
    GAME_OVER = 0x0117D500

    run_dir = tmp_path / "eye_astra6_stale_prev"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    mem = _SparseMemory()
    _populate_full_match_ram(mem)
    mem.write_i32(TICK, 100)
    mem.write_i32(GAME_OVER, 0)
    lua, mod, out_path = _load_eye_lua(run_dir, mem, allow_bulk=True)
    prev_path = out_path.parent / "eye.json.prev"

    lua.execute(
        """
os.rename = nil
_G._fail_remove_once = false
_G._fail_write_once = false
local _real_remove = os.remove
os.remove = function(path)
  if _G._fail_remove_once and path:sub(-13) == "eye.json.prev" then
    _G._fail_remove_once = false
    return nil, "EACCES"
  end
  return _real_remove(path)
end
local _real_open = io.open
io.open = function(path, mode)
  if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    local f, err, code = _real_open(path, mode)
    if not f then return f, err, code end
    local proxy = {}
    function proxy:setvbuf(...) return f:setvbuf(...) end
    function proxy:seek(...) return f:seek(...) end
    function proxy:write(s, ...)
      if _G._fail_write_once then
        _G._fail_write_once = false
        f:write("CORRUPT")
        return nil, "ENOSPC"
      end
      return f:write(s, ...)
    end
    function proxy:flush()
      return f:flush()
    end
    function proxy:close()
      return f:close()
    end
    return proxy
  end
  return _real_open(path, mode)
end
"""
    )

    # 1. Tick 100 succeeds; simulate a stale `.prev` holding tick 100 left behind on disk
    mod.tick()
    bytes_100 = out_path.read_bytes()
    assert json.loads(bytes_100.decode("utf-8"))["tick"] == 100
    prev_path.write_bytes(bytes_100)

    # 2. Tick 101 succeeds, but `.prev` removal fails once -> `.prev` still holds tick 100!
    mem.write_i32(TICK, 101)
    lua.execute("_G._fail_remove_once = true")
    mod.tick()
    bytes_101 = out_path.read_bytes().rstrip(b" ")
    assert json.loads(bytes_101.decode("utf-8"))["tick"] == 101
    assert prev_path.is_file()
    assert json.loads(prev_path.read_text(encoding="utf-8"))["tick"] == 100

    # 3. Tick 102 hits a 7-byte partial write -> OUT MUST be restored to tick 101 (NOT tick 100!)
    mem.write_i32(TICK, 102)
    lua.execute("_G._fail_write_once = true")
    mod.tick()
    restored_bytes = out_path.read_bytes().rstrip(b" ")
    assert restored_bytes == bytes_101
    assert json.loads(restored_bytes.decode("utf-8"))["tick"] == 101

    # 4. Next tick retries tick 102 cleanly (dedup state was reset on failure) and removes stale `.prev`
    mod.tick()
    assert json.loads(out_path.read_text(encoding="utf-8"))["tick"] == 102
    assert not prev_path.exists()


def test_wave12_3_astra_lua_consecutive_enospc_rollback_preserves_tick_100(tmp_path, monkeypatch):
    """Astra 12.2 #1: With `os.rename=nil`, tick 100 succeeds, then at tick 101 the next THREE
    writes targeting `eye.json` write 7 bytes and return `nil, 'ENOSPC'`. Calling `mod.tick()`
    twice MUST restore the original full tick-100 snapshot from `lastGoodBytes` and NEVER lose it!"""
    TICK = 0x0117CADC
    GAME_OVER = 0x0117D500

    run_dir = tmp_path / "eye_astra12_2_enospc"
    run_dir.mkdir()
    monkeypatch.chdir(run_dir)
    mem = _SparseMemory()
    _populate_full_match_ram(mem)
    mem.write_i32(TICK, 100)
    mem.write_i32(GAME_OVER, 0)
    lua, mod, out_path = _load_eye_lua(run_dir, mem, allow_bulk=True)

    lua.execute(
        """
os.rename = nil
_G._fail_remaining = 0
local _real_open = io.open
io.open = function(path, mode)
  if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    local f, err, code = _real_open(path, mode)
    if not f then return f, err, code end
    local proxy = {}
    function proxy:setvbuf(...) return f:setvbuf(...) end
    function proxy:seek(...) return f:seek(...) end
    function proxy:write(s, ...)
      if _G._fail_remaining > 0 then
        _G._fail_remaining = _G._fail_remaining - 1
        f:write("CORRUPT")
        return nil, "ENOSPC"
      end
      return f:write(s, ...)
    end
    function proxy:flush()
      return f:flush()
    end
    function proxy:close()
      return f:close()
    end
    return proxy
  end
  return _real_open(path, mode)
end
"""
    )

    # 1. Tick 100 succeeds cleanly
    mod.tick()
    bytes_100 = out_path.read_bytes()
    assert len(bytes_100) > 1000
    assert json.loads(bytes_100.decode("utf-8"))["tick"] == 100

    # 2. Tick 101: next 3 writes to eye.json fail with 7-byte ENOSPC (write 1 + rollback 2 + write 3)
    mem.write_i32(TICK, 101)
    lua.execute("_G._fail_remaining = 3")
    mod.tick()
    assert lua.globals()._fail_remaining == 1

    # Call 2 without advancing tick: write #3 fails, rollback #4 succeeds -> tick 100 restored!
    mod.tick()
    restored = out_path.read_bytes()
    assert restored == bytes_100
    assert json.loads(restored.decode("utf-8"))["tick"] == 100

    # Call 3 (all writes now unrestricted): tick 101 commits cleanly!
    mod.tick()
    assert json.loads(out_path.read_text(encoding="utf-8"))["tick"] == 101


def test_wave12_3_astra_explicit_single_balance_required_cells_feasible():
    """Astra 12.2 #2: Passing explicit 12-cell single-balance `required_cells` without
    `required_balances` MUST honor the documented `required_cells` scoping contract and return
    `feasible=True`, while keeping `cross_balance_promotion_ready=False` (and still rejecting
    both duplicate required cells and undersized 2-cell subsets)."""
    from tools.league.schedule import GOLD_TIERS, SUPPORTED_MODES

    specs = build_league_schedule(
        "vanilla",
        modes=("1v1", "2v2", "ffa4"),
        packs=["SamurAI", "Sovereign"],
        split="holdout",
        replicates=4,
    )
    cells = [("vanilla", g, m) for g in GOLD_TIERS for m in SUPPORTED_MODES]
    feas = check_promotion_schedule_feasibility(
        specs,
        candidate_id="SamurAI",
        incumbent_id="Sovereign",
        required_cells=cells,
    )
    assert feas["feasible"] is True, f"Single-balance scoped cells failed: {feas['errors']}"
    assert feas["errors"] == ()
    assert feas["scope"] == "single_balance"
    assert feas["required_cell_count"] == 12
    assert feas["cross_balance_promotion_ready"] is False
    assert feas["matched_parent_blocks"] >= 24

    # Explicit two-balance required_balances with only 12 Vanilla cells still fails closed
    feas_mismatch = check_promotion_schedule_feasibility(
        specs,
        candidate_id="SamurAI",
        incumbent_id="Sovereign",
        required_cells=cells,
        required_balances=("vanilla", "ascension"),
    )
    assert feas_mismatch["feasible"] is False
    assert any("insufficient_distinct_required_cells:12<24" in e for e in feas_mismatch["errors"])

    # Undersized 2-cell Vanilla subset still fails closed
    feas_subset = check_promotion_schedule_feasibility(
        specs,
        candidate_id="SamurAI",
        incumbent_id="Sovereign",
        required_cells=[("vanilla", 2000, "1v1"), ("vanilla", 3000, "1v1")],
    )
    assert feas_subset["feasible"] is False
    assert any("insufficient_distinct_required_cells:2<12" in e for e in feas_subset["errors"])
