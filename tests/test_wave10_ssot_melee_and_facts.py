"""Wave 10 Lane A Regression Suite: OpenSHC SSOT Extractor (P0.5) & Full 80x80 Melee Parity (P0.6).

Verifies:
  1. P0.5 OpenSHC SSOT automated extraction (zero hardcoded addresses/offsets), `GameState_mapTimeInTicks`
     alias vs canonical `MapAndTimeState_totalGameTicksUnk` (0x0117CADC) & `GameCore_mapTimeInTicks`
     (0x01FE7DA8), and CLI fail-closed behavior.
  2. P0.6 Full 80x80 canonical melee matrix (`openshc-tools-ai.melee.v1`):
     - Exact Vanilla raw SHA-256 `2b87aec0d5d5783d4dcf59cfa73106e9bc8a34e9e797f4bfc704694fd6eb3510`
     - Exact Ascension 1.2.0 raw SHA-256 `cc305ff663193061917504cdef79f7732a615e6fce94b3c208d9dd59663064bd`
     - Triple parity: Unified Python (`LiveRuleset` & `CombatRules`) == Toolkit Python == Toolkit JS ESM
     - 100% invariance of v1 (`1e6df98709df4955`, `2052e47d49a613ea`, `09b6730a34a3b8c9`, `98ccdfaddcd3c3e0`),
       combat.v2 (`77a8d9ffafb8e60e`, `31e6e6fdc3ca2443`), and internal Vanilla (`f7d6a2efac68572e`)
     - Broader `balance_fingerprint()` reflects ANY 80x80 melee cell change cleanly
  3. Zero discrepancies in `vanilla_combat_rules()` across all 6,400 cells + exact `1..77` base-row
     replacement semantics preserving indices `0, 78, 79`.
  4. Full 80-row probe support, complete 77-unit rebalancer name map, and explicit completeness metadata.
  5. `ai/facts.py` canonical 80x80 tactical derivation with `UNIT_CAN_MELEE` separated from raw damage.
  6. `ai/brain/battle.py` immutable table association and exact `LiveRuleset` <-> `CombatRules` parity.
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType

import pytest

from ai import facts
from ai.brain import army, battle
from ai.corpus import (
    VANILLA,
    build_tick0_probe,
    decode_ram_snapshot,
    from_rebalancer_file,
    from_rebalancer_json,
    probe,
)
from ai.corpus.fingerprint import (
    TOOLKIT_COMBAT_PROJECTION_VERSION,
    TOOLKIT_MELEE_PROJECTION_VERSION,
    TOOLKIT_PROJECTION_VERSION,
    balance_fingerprint,
    melee_matrix_raw_sha256,
    physics_fingerprint,
    toolkit_balance_fingerprint,
    toolkit_combat_fingerprint,
    toolkit_melee_fingerprint,
    toolkit_melee_payload,
    toolkit_physics_fingerprint,
)
from ai.corpus.schema import (
    MELEE_MATRIX_DIM,
    UT_A_ARCHER,
    UT_A_ASSASSIN,
    UT_A_SLAVE,
    UT_A_SWORDSMAN,
    UT_BURNING_ANIMAL_BIG,
    UT_BURNING_ANIMAL_SMALL,
    UT_CAGEDOG,
    UT_E_ARCHER,
    UT_E_ARCHER_DEBUG,
    UT_E_KNIGHT,
    UT_E_LADDER,
    UT_E_PIKE,
    UT_E_SPEAR,
    UT_E_SWORD,
    UT_HUNTER,
    UT_HUNTERDOG,
    UT_LORD,
    UT_QUARRYMASON,
    UT_QUARRYWORKER,
    UT_S_CATAPULT,
    UT_S_FBALLISTA,
    UT_S_MANGONEL,
    UT_S_SIEGETENT,
    UT_S_TREBUCHET,
    UT_SMITH,
    UT_TUNNELER,
    UT_WOODCUTTER,
    VANILLA_COMBAT,
    VANILLA_MELEE_MATRIX,
    VANILLA_MELEE_MATRIX_SHA256,
    CombatRules,
    combat_rules_from_ruleset,
    vanilla_combat_rules,
)

REPO = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO.parent
TOOLKIT_ROOT = WORKSPACE_ROOT / "OpenSHC-Tools-AI"
OPENSHC_ROOT = WORKSPACE_ROOT / "OpenSHC"
VANILLA_EXE = WORKSPACE_ROOT / "Hillclimb-Vanilla" / "Stronghold Crusader.exe"
ASCENSION_JSON = (
    WORKSPACE_ROOT
    / "Hillclimb-Ascension"
    / "ucp"
    / "plugins"
    / "Ascension-AI-Balance-1.2.0"
    / "resources"
    / "balance"
    / "ascension_ai.json"
)
CALENDAR_JSON = (
    WORKSPACE_ROOT
    / "Calendar"
    / "ucp"
    / "plugins"
    / "ChristmasCalendar-Balance-1.0.1"
    / "resources"
    / "balance"
    / "calendar.json"
)

# Pinned ground-truth SHA-256 digests
EXPECTED_VANILLA_RAW_MELEE_SHA256 = (
    "2b87aec0d5d5783d4dcf59cfa73106e9bc8a34e9e797f4bfc704694fd6eb3510"
)
EXPECTED_ASCENSION_RAW_MELEE_SHA256 = (
    "cc305ff663193061917504cdef79f7732a615e6fce94b3c208d9dd59663064bd"
)
EXPECTED_V1_VANILLA_BALANCE_FP = "1e6df98709df4955"
EXPECTED_V1_VANILLA_PHYSICS_FP = "2052e47d49a613ea"
EXPECTED_V1_ASCENSION_BALANCE_FP = "09b6730a34a3b8c9"
EXPECTED_V1_ASCENSION_PHYSICS_FP = "98ccdfaddcd3c3e0"
EXPECTED_V2_VANILLA_COMBAT_FP = "77a8d9ffafb8e60e"
EXPECTED_V2_ASCENSION_COMBAT_FP = "31e6e6fdc3ca2443"
EXPECTED_INTERNAL_VANILLA_BALANCE_FP = "f7d6a2efac68572e"
EXPECTED_INTERNAL_VANILLA_PHYSICS_FP = "5e9b798da9759b5d"
EXPECTED_MELEE_V1_VANILLA_FP = "5e7f510c5a6df471"
EXPECTED_MELEE_V1_ASCENSION_FP = "37882f06805f7249"


def _load_toolkit():
    py_dir = TOOLKIT_ROOT / "python"
    if not (py_dir / "openshc_facts" / "balance.py").is_file():
        pytest.skip(f"Sibling OpenSHC-Tools-AI checkout not found at {TOOLKIT_ROOT}")
    py_str = str(py_dir)
    if py_str not in sys.path:
        sys.path.insert(0, py_str)
    return importlib.import_module("openshc_facts"), importlib.import_module(
        "openshc_facts.balance"
    )


def _node_toolkit_all_digests(overlay_cfg: dict | None = None, name: str = "overlay") -> dict:
    mjs = TOOLKIT_ROOT / "js" / "openshc-balance.mjs"
    if not mjs.is_file() or shutil.which("node") is None:
        return {}
    cfg_json = json.dumps(overlay_cfg)
    node_code = f"""
import {{
  VANILLA, applyRebalancerOverlay,
  balanceFingerprint, physicsFingerprint, combatFingerprint,
  meleeFingerprint, meleeMatrixRawSha256
}} from {json.dumps(mjs.as_uri())};
const cfg = {cfg_json};
const r = cfg === null ? VANILLA : applyRebalancerOverlay(VANILLA, cfg, {json.dumps(name)}, {{ strict: true }});
console.log(JSON.stringify({{
  balance: balanceFingerprint(r),
  physics: physicsFingerprint(r),
  combat: combatFingerprint(r),
  melee: meleeFingerprint(r),
  raw_melee_sha256: meleeMatrixRawSha256(r.melee_matrix),
}}));
"""
    out = subprocess.check_output(["node", "--input-type=module", "-e", node_code], text=True)
    return json.loads(out)


# ---------------------------------------------------------------------------
# 1. P0.5 — Automated OpenSHC SSOT Extraction & Tick Discrepancy Resolution
# ---------------------------------------------------------------------------


def test_p05_openshc_facts_automated_extraction_and_tick_alias_semantics(tmp_path):
    """Canonical tick addresses distinguish MapAndTimeState vs GameCore while preserving alias."""
    assert facts.TICK == 0x0117CADC
    assert facts.GAMECORE_MAP_TIME_IN_TICKS == 0x01FE7DA8

    tf, _tb = _load_toolkit()
    assert tf.ADDRESSES_SHC_3BB0A8C1["MapAndTimeState_totalGameTicksUnk"] == 0x0117CADC
    assert tf.ADDRESSES_SHC_3BB0A8C1["GameCore_mapTimeInTicks"] == 0x01FE7DA8
    assert tf.ADDRESSES_SHC_3BB0A8C1["GameState_mapTimeInTicks"] == 0x0117CADC
    assert tf.ADDRESSES_SHC_3BB0A8C1["UnitPropertiesDefinedData_base"] == 0x00B4DF4C
    assert tf.ADDRESSES_SHC_3BB0A8C1["UnitPropertiesDefinedData_MELEE_DAMAGE"] == 0x00B4EE60
    assert tf.ADDRESSES_SHC_3BB0A8C1["UnitPropertiesDefinedData_UNIT_CAN_MELEE"] == 0x00B55A80

    # Canonical JSON provenance explicitly documents the alias & target binary prefix 3BB0A8C1
    canon = json.loads(
        (TOOLKIT_ROOT / "canonical" / "openshc-facts.v1.json").read_text(encoding="utf-8")
    )
    assert canon["provenance"]["target_binary_prefix"] == "3BB0A8C1"
    alias_meta = canon["provenance"]["addresses_shc_3bb0a8c1"]["GameState_mapTimeInTicks"]
    assert alias_meta["alias_of"] == "MapAndTimeState_totalGameTicksUnk"
    assert alias_meta["global"] == "DAT_GameState"
    assert alias_meta["member_path"] == "mapAndTime.totalGameTicksUnk"

    if OPENSHC_ROOT.is_dir():
        # Offline --check MUST pass cleanly with exit code 0
        ok = subprocess.run(
            [
                sys.executable,
                str(TOOLKIT_ROOT / "scripts" / "extract_facts.py"),
                "--openshc",
                str(OPENSHC_ROOT),
                "--check",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert ok.returncode == 0, ok.stdout + ok.stderr

        # Pointing --openshc at an empty/corrupted directory MUST fail closed (non-zero exit)
        bad = subprocess.run(
            [
                sys.executable,
                str(TOOLKIT_ROOT / "scripts" / "extract_facts.py"),
                "--openshc",
                str(tmp_path),
                "--check",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert bad.returncode != 0


# ---------------------------------------------------------------------------
# 2. P0.6 — Full 80x80 Canonical Melee Matrix, SHA-256 Ground Truth & Triple Parity
# ---------------------------------------------------------------------------


def test_p06_canonical_80x80_vanilla_and_ascension_sha256_and_triple_parity():
    """Exact 80x80 raw SHA-256 ground truth + triple parity (Unified == Toolkit Py == JS ESM)
    while keeping v1, combat.v2, and internal Vanilla digests 100% bit-for-bit unchanged."""
    assert TOOLKIT_PROJECTION_VERSION == "openshc-tools-ai.v1"
    assert TOOLKIT_COMBAT_PROJECTION_VERSION == "openshc-tools-ai.combat.v2"
    assert TOOLKIT_MELEE_PROJECTION_VERSION == "openshc-tools-ai.melee.v1"

    # Vanilla raw 25,600-byte LE int32 SHA-256 & pinned digests
    assert VANILLA_MELEE_MATRIX_SHA256 == EXPECTED_VANILLA_RAW_MELEE_SHA256
    assert melee_matrix_raw_sha256(VANILLA_MELEE_MATRIX) == EXPECTED_VANILLA_RAW_MELEE_SHA256
    assert melee_matrix_raw_sha256(VANILLA.melee_matrix) == EXPECTED_VANILLA_RAW_MELEE_SHA256
    assert (
        melee_matrix_raw_sha256(VANILLA_COMBAT.unit_melee_matrix)
        == EXPECTED_VANILLA_RAW_MELEE_SHA256
    )

    assert toolkit_balance_fingerprint(VANILLA) == EXPECTED_V1_VANILLA_BALANCE_FP
    assert toolkit_physics_fingerprint(VANILLA) == EXPECTED_V1_VANILLA_PHYSICS_FP
    assert toolkit_combat_fingerprint(VANILLA) == EXPECTED_V2_VANILLA_COMBAT_FP
    assert balance_fingerprint(VANILLA) == EXPECTED_INTERNAL_VANILLA_BALANCE_FP
    assert physics_fingerprint(VANILLA) == EXPECTED_INTERNAL_VANILLA_PHYSICS_FP

    v_melee_fp = toolkit_melee_fingerprint(VANILLA)
    assert v_melee_fp == EXPECTED_MELEE_V1_VANILLA_FP
    assert VANILLA.melee_fingerprint == v_melee_fp
    assert toolkit_melee_fingerprint(VANILLA_COMBAT) == v_melee_fp
    assert toolkit_melee_payload(VANILLA) == {
        "version": "openshc-tools-ai.melee.v1",
        "rows": 80,
        "cols": 80,
        "raw_sha256": EXPECTED_VANILLA_RAW_MELEE_SHA256,
    }

    # Verify directly against local SHC 1.41 HD EXE via PE section headers when present
    if VANILLA_EXE.is_file():
        pe = VANILLA_EXE.read_bytes()
        assert hashlib.sha256(pe).hexdigest().upper().startswith("3BB0A8C1")
        pe_off = struct.unpack_from("<I", pe, 0x3C)[0]
        num_sec = struct.unpack_from("<H", pe, pe_off + 6)[0]
        opt_sz = struct.unpack_from("<H", pe, pe_off + 20)[0]
        img_base = struct.unpack_from("<I", pe, pe_off + 24 + 28)[0]
        rva = 0x00B4EE60 - img_base
        raw_off = None
        for i in range(num_sec):
            off = pe_off + 24 + opt_sz + i * 40
            _vsz, vaddr, rsz, rptr = struct.unpack_from("<4I", pe, off + 8)
            if vaddr <= rva and rva + 25600 <= vaddr + rsz:
                raw_off = rptr + (rva - vaddr)
                break
        assert raw_off is not None
        exe_matrix_bytes = pe[raw_off : raw_off + 25600]
        assert hashlib.sha256(exe_matrix_bytes).hexdigest() == EXPECTED_VANILLA_RAW_MELEE_SHA256

    # Melee-only delta leaves v1 and combat.v2 100% UNCHANGED, while perturbing melee.v1 & balance_fingerprint
    melee_delta_cfg = {
        "units": {
            "Woodcutter": {"meleeDamageVs": {"Arabian assassin": 10}},
            "European swordsman": {
                "baseMeleeDamage": 180,
                "meleeDamageVs": {"European swordsman": 90, "unknown1": 111},
            },
        }
    }
    u_delta = from_rebalancer_json(melee_delta_cfg, name="melee_delta", strict=True)
    assert toolkit_balance_fingerprint(u_delta) == EXPECTED_V1_VANILLA_BALANCE_FP
    assert toolkit_physics_fingerprint(u_delta) == EXPECTED_V1_VANILLA_PHYSICS_FP
    assert toolkit_combat_fingerprint(u_delta) == EXPECTED_V2_VANILLA_COMBAT_FP
    assert toolkit_melee_fingerprint(u_delta) != v_melee_fp
    assert balance_fingerprint(u_delta) != EXPECTED_INTERNAL_VANILLA_BALANCE_FP
    assert u_delta.is_modded is True

    # Mutating a single hidden edge cell (e.g. col 79) ALSO perturbs both melee.v1 and balance_fingerprint!
    mut_rows = [list(r) for r in VANILLA_MELEE_MATRIX]
    mut_rows[0][79] = 99
    edge_mod = dataclasses.replace(VANILLA, unit_melee_matrix=tuple(tuple(r) for r in mut_rows))
    assert toolkit_melee_fingerprint(edge_mod) != v_melee_fp
    assert balance_fingerprint(edge_mod) != EXPECTED_INTERNAL_VANILLA_BALANCE_FP
    assert toolkit_balance_fingerprint(edge_mod) == EXPECTED_V1_VANILLA_BALANCE_FP
    assert toolkit_combat_fingerprint(edge_mod) == EXPECTED_V2_VANILLA_COMBAT_FP

    # Sibling OpenSHC-Tools-AI Python + Node ESM triple parity
    _tf, tb = _load_toolkit()
    assert tb.VANILLA_MELEE_MATRIX == VANILLA_MELEE_MATRIX
    assert tb.VANILLA.melee_fingerprint == v_melee_fp
    t_delta = tb.apply_rebalancer_overlay(
        tb.VANILLA, melee_delta_cfg, name="melee_delta", strict=True
    )
    assert t_delta.melee_fingerprint == toolkit_melee_fingerprint(u_delta)
    assert (
        dataclasses.replace(t_delta, name="renamed").melee_fingerprint == t_delta.melee_fingerprint
    )

    js_v = _node_toolkit_all_digests(None)
    if js_v:
        assert js_v == {
            "balance": EXPECTED_V1_VANILLA_BALANCE_FP,
            "physics": EXPECTED_V1_VANILLA_PHYSICS_FP,
            "combat": EXPECTED_V2_VANILLA_COMBAT_FP,
            "melee": EXPECTED_MELEE_V1_VANILLA_FP,
            "raw_melee_sha256": EXPECTED_VANILLA_RAW_MELEE_SHA256,
        }
    js_d = _node_toolkit_all_digests(melee_delta_cfg, name="melee_delta")
    if js_d:
        assert js_d["balance"] == EXPECTED_V1_VANILLA_BALANCE_FP
        assert js_d["combat"] == EXPECTED_V2_VANILLA_COMBAT_FP
        assert js_d["melee"] == toolkit_melee_fingerprint(u_delta)

    # Real Ascension 1.2.0 triple parity & exact ground-truth SHA-256!
    if ASCENSION_JSON.is_file():
        asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
        u_asc = from_rebalancer_file(str(ASCENSION_JSON), name="ascension_1.2.0")
        u_asc_cbt = combat_rules_from_ruleset(
            u_asc, rebalancer_cfg=asc_cfg, provenance="rebalancer_overlay"
        )
        t_asc = tb.apply_rebalancer_overlay(
            tb.VANILLA, asc_cfg, name="ascension_1.2.0", strict=True
        )

        assert u_asc.melee_matrix_complete is True
        assert u_asc.melee_rows_probed == 80
        assert melee_matrix_raw_sha256(u_asc.melee_matrix) == EXPECTED_ASCENSION_RAW_MELEE_SHA256
        assert (
            melee_matrix_raw_sha256(u_asc_cbt.unit_melee_matrix)
            == EXPECTED_ASCENSION_RAW_MELEE_SHA256
        )
        assert tb.melee_matrix_raw_sha256(t_asc.melee_matrix) == EXPECTED_ASCENSION_RAW_MELEE_SHA256

        assert toolkit_balance_fingerprint(u_asc) == EXPECTED_V1_ASCENSION_BALANCE_FP
        assert toolkit_physics_fingerprint(u_asc) == EXPECTED_V1_ASCENSION_PHYSICS_FP
        assert toolkit_combat_fingerprint(u_asc) == EXPECTED_V2_ASCENSION_COMBAT_FP
        assert toolkit_melee_fingerprint(u_asc) == EXPECTED_MELEE_V1_ASCENSION_FP
        assert toolkit_melee_fingerprint(u_asc_cbt) == EXPECTED_MELEE_V1_ASCENSION_FP
        assert t_asc.melee_fingerprint == EXPECTED_MELEE_V1_ASCENSION_FP

        js_asc = _node_toolkit_all_digests(asc_cfg, name="ascension_1.2.0")
        if js_asc:
            assert js_asc == {
                "balance": EXPECTED_V1_ASCENSION_BALANCE_FP,
                "physics": EXPECTED_V1_ASCENSION_PHYSICS_FP,
                "combat": EXPECTED_V2_ASCENSION_COMBAT_FP,
                "melee": EXPECTED_MELEE_V1_ASCENSION_FP,
                "raw_melee_sha256": EXPECTED_ASCENSION_RAW_MELEE_SHA256,
            }

    # Real ChristmasCalendar 1.0.1 triple parity
    if CALENDAR_JSON.is_file():
        cal_cfg = json.loads(CALENDAR_JSON.read_text(encoding="utf-8"))
        u_cal = from_rebalancer_file(str(CALENDAR_JSON), name="christmas_calendar_1.0.1")
        t_cal = tb.apply_rebalancer_overlay(
            tb.VANILLA, cal_cfg, name="christmas_calendar_1.0.1", strict=True
        )
        assert toolkit_melee_fingerprint(u_cal) == t_cal.melee_fingerprint
        js_cal = _node_toolkit_all_digests(cal_cfg, name="christmas_calendar_1.0.1")
        if js_cal:
            assert js_cal["melee"] == toolkit_melee_fingerprint(u_cal)


# ---------------------------------------------------------------------------
# 3. `vanilla_combat_rules()` Zero Discrepancies & `1..77` Base-Row Semantics
# ---------------------------------------------------------------------------


def test_p06_vanilla_combat_rules_zero_discrepancies_and_base_row_replacement_semantics():
    """Every single one of the 6,400 cells in `vanilla_combat_rules()` matches EXE ground truth,
    and `baseMeleeDamage` overwrites 1..77 (preserving 0, 78, 79) before `meleeDamageVs`."""
    vc = vanilla_combat_rules()
    assert vc.unit_melee_matrix == VANILLA_MELEE_MATRIX
    for att in range(MELEE_MATRIX_DIM):
        for vic in range(MELEE_MATRIX_DIM):
            assert vc.melee_damage(att, vic) == VANILLA_MELEE_MATRIX[att][vic], (att, vic)

    # Specifically assert Astra's called-out discrepancy witnesses
    assert vc.melee_damage(UT_A_ARCHER, UT_E_ARCHER) == 15  # (70, 22) == 15
    assert vc.melee_damage(UT_E_SPEAR, UT_E_LADDER) == 100  # (24, 29) == 100
    assert vc.melee_damage(UT_E_PIKE, UT_E_LADDER) == 100  # (25, 29) == 100
    assert vc.melee_damage(UT_TUNNELER, UT_TUNNELER) == 25  # (5, 5) == 25
    assert vc.melee_damage(UT_WOODCUTTER, UT_A_SLAVE) == 40  # (3, 71) == 40
    assert vc.melee_damage(UT_A_ARCHER, UT_A_SLAVE) == 30  # (70, 71) == 30
    assert vc.melee_damage(UT_E_SWORD, UT_S_TREBUCHET) == 40  # (27, 40) == 40
    assert vc.melee_damage(UT_E_SWORD, UT_S_SIEGETENT) == 0  # (27, 50) == 0
    assert vc.bolt_damage_to(UT_S_MANGONEL) == 1500

    # Chained overlays: second baseMeleeDamage clears prior 1..77 overrides while preserving 0, 78, 79
    step1 = from_rebalancer_json(
        {"units": {"European swordsman": {"meleeDamageVs": {"European archer": 77}}}},
        name="step1",
    )
    assert step1.melee_damage_for(UT_E_SWORD, UT_E_ARCHER) == 77
    step2 = from_rebalancer_json(
        {
            "units": {
                "European swordsman": {
                    "baseMeleeDamage": 180,
                    "meleeDamageVs": {"European knight": 95},
                }
            }
        },
        base=step1,
        name="step2",
    )
    assert step2.melee_damage_for(UT_E_SWORD, 0) == 20  # index 0 preserved!
    assert step2.melee_damage_for(UT_E_SWORD, 78) == 2  # index 78 preserved!
    assert step2.melee_damage_for(UT_E_SWORD, 79) == 2  # index 79 preserved!
    assert step2.melee_damage_for(UT_E_SWORD, UT_E_ARCHER) == 180  # step1 override cleared!
    assert step2.melee_damage_for(UT_E_SWORD, UT_S_TREBUCHET) == 180  # Vanilla exc overwritten!
    assert step2.melee_damage_for(UT_E_SWORD, UT_S_SIEGETENT) == 180  # index 50 is in 1..77!
    assert step2.melee_damage_for(UT_E_SWORD, UT_E_KNIGHT) == 95  # step2 override applied!

    cbt2 = combat_rules_from_ruleset(step2)
    assert cbt2.melee_damage(UT_E_SWORD, 0) == 20
    assert cbt2.melee_damage(UT_E_SWORD, 78) == 2
    assert cbt2.melee_damage(UT_E_SWORD, 79) == 2
    assert cbt2.melee_damage(UT_E_SWORD, UT_E_ARCHER) == 180
    assert cbt2.melee_damage(UT_E_SWORD, UT_E_KNIGHT) == 95

    # Synthetic CombatRules without unit_melee_matrix also preserves indices outside 1..77
    synth = CombatRules(
        name="synth",
        provenance="synthetic",
        field_provenance=MappingProxyType({}),
        unit_health=MappingProxyType({UT_E_SWORD: 25000}),
        unit_arrow_damage=MappingProxyType({}),
        unit_bolt_damage=MappingProxyType({}),
        unit_sling_damage=MappingProxyType({}),
        unit_base_melee=MappingProxyType({UT_E_SWORD: 100}),
        unit_melee_vs=MappingProxyType({UT_E_SWORD: MappingProxyType({0: 20, 22: 55, 78: 2})}),
        unit_shot_cycle_ticks=MappingProxyType({}),
        unit_nominal_range=MappingProxyType({}),
    )
    ov = combat_rules_from_ruleset(
        dataclasses.replace(VANILLA, unit_base_melee=MappingProxyType({UT_E_SWORD: 160})),
        base=synth,
    )
    assert ov.melee_damage(UT_E_SWORD, 0) == 20
    assert ov.melee_damage(UT_E_SWORD, 78) == 2
    assert ov.melee_damage(UT_E_SWORD, 22) == 160


# ---------------------------------------------------------------------------
# 4. Probe 80x80 Rows, Complete 77-Unit Name Map & Completeness Metadata
# ---------------------------------------------------------------------------


def test_p06_probe_all_80_rows_complete_unit_names_and_completeness_metadata():
    """`probe.py` maps all 77 rebalancer units, probes all 80 melee rows, decodes both per-row
    and contiguous 25,600-byte RAM reads, and tracks explicit completeness metadata."""
    assert len(probe.REBALANCER_UNIT_IDS) == 77
    assert sorted(probe.REBALANCER_UNIT_IDS.values()) == list(range(1, 78))
    for name, expected_id in (
        ("Woodcutter", UT_WOODCUTTER),
        ("Hunter dog", UT_HUNTERDOG),
        ("Dog", UT_CAGEDOG),
        ("Hunter", UT_HUNTER),
        ("Quarry mason", UT_QUARRYMASON),
        ("Quarry grunt", UT_QUARRYWORKER),
        ("Blacksmith", UT_SMITH),
        ("unknown1", UT_E_ARCHER_DEBUG),
        ("unknown2", UT_BURNING_ANIMAL_BIG),
        ("unknown3", UT_BURNING_ANIMAL_SMALL),
    ):
        assert probe.REBALANCER_UNIT_IDS[name] == expected_id

    # Tick-0 batch includes ALL 80 melee rows (0..79)
    batch = build_tick0_probe(player_slot=1, include_hooks=False)
    by_addr = {cmd["peek"]: cmd["worte"] for cmd in batch}
    for uid in range(MELEE_MATRIX_DIM):
        assert by_addr[probe.unit_melee_row_address(uid)] == 80

    # Full 80x80 RAM read (both contiguous 25,600 B and 80 per-row chunks) -> exact Ascension SHA-256!
    if ASCENSION_JSON.is_file():
        asc_json = from_rebalancer_file(str(ASCENSION_JSON), name="asc_json")
        flat_asc = [c for row in asc_json.melee_matrix for c in row]
        raw_25600 = struct.pack("<6400i", *flat_asc)

        # (a) Contiguous 25,600-byte buffer at ADDR_UNIT_MELEE_DAMAGE
        dec_contig = decode_ram_snapshot(
            {probe.ADDR_UNIT_MELEE_DAMAGE: raw_25600}, name="asc_contig"
        )
        assert dec_contig.melee_matrix_complete is True
        assert dec_contig.melee_rows_probed == 80
        assert dec_contig.field_provenance["melee_matrix"] == "live_ram_full_80x80"
        assert (
            melee_matrix_raw_sha256(dec_contig.melee_matrix) == EXPECTED_ASCENSION_RAW_MELEE_SHA256
        )
        assert toolkit_melee_fingerprint(dec_contig) == EXPECTED_MELEE_V1_ASCENSION_FP

        # (b) 80 separate 320-byte per-row buffers
        ram_rows = {
            probe.unit_melee_row_address(r): struct.pack("<80i", *asc_json.melee_matrix[r])
            for r in range(80)
        }
        dec_rows = decode_ram_snapshot(ram_rows, name="asc_rows")
        assert dec_rows.melee_matrix_complete is True
        assert dec_rows.melee_rows_probed == 80
        assert melee_matrix_raw_sha256(dec_rows.melee_matrix) == EXPECTED_ASCENSION_RAW_MELEE_SHA256
        assert toolkit_melee_fingerprint(dec_rows) == EXPECTED_MELEE_V1_ASCENSION_FP

    # Partial RAM (19 rows) & empty RAM (0 rows) explicitly report incomplete metadata
    partial_ram = {
        probe.unit_melee_row_address(att): struct.pack("<80i", *VANILLA_MELEE_MATRIX[att])
        for att in probe.COMBAT_MELEE_ATTACKER_IDS
    }
    dec_partial = decode_ram_snapshot(partial_ram, name="partial_19")
    assert dec_partial.melee_matrix_complete is False
    assert dec_partial.melee_rows_probed == len(probe.COMBAT_MELEE_ATTACKER_IDS)
    assert dec_partial.field_provenance["melee_matrix"] == "live_ram_partial"

    dec_empty = decode_ram_snapshot({}, name="empty_0")
    assert dec_empty.melee_matrix_complete is False
    assert dec_empty.melee_rows_probed == 0
    assert dec_empty.field_provenance["melee_matrix"] == "missing_ram_fallback"

    # Unmapped JSON melee defender: strict=False marks incomplete metadata; strict=True raises
    bad_cfg = {"units": {"European swordsman": {"meleeDamageVs": {"GhostWolf": 42}}}}
    unmapped = from_rebalancer_json(bad_cfg, name="unmapped")
    assert unmapped.melee_matrix_complete is False
    assert "GhostWolf" in unmapped.field_provenance["melee_unmapped_keys"]
    with pytest.raises(ValueError, match="GhostWolf"):
        from_rebalancer_json(bad_cfg, name="unmapped_strict", strict=True)


# ---------------------------------------------------------------------------
# 5. `ai/facts.py` Tactical Melee Matrix & `UNIT_CAN_MELEE` Separation
# ---------------------------------------------------------------------------


def test_p06_facts_tactical_melee_and_unit_can_melee_separation():
    """`ai/facts.py` derives tactical melee from canonical 80x80 matrix while keeping
    `UNIT_CAN_MELEE` (attack eligibility) strictly separate from raw damage values."""
    assert facts.MELEE_MATRIX_80X80 == VANILLA_MELEE_MATRIX
    assert len(facts.UNIT_CAN_MELEE) == 80

    # Every cell in facts.MELEE matches canonical 80x80 VANILLA_MELEE_MATRIX (fixes (5,5)=25!)
    for att, row in facts.MELEE.items():
        for vic, dmg in row.items():
            assert dmg == VANILLA_MELEE_MATRIX[att][vic], (att, vic)
    assert facts.MELEE[UT_TUNNELER][UT_TUNNELER] == 25
    assert facts.MELEE[UT_TUNNELER][UT_S_CATAPULT] == 25
    assert facts.MELEE[UT_A_ARCHER][UT_E_ARCHER] == 15

    # Eligibility (`UNIT_CAN_MELEE`) is separate from non-zero raw melee damage table rows!
    assert facts.can_unit_melee(UT_S_CATAPULT) is False
    assert facts.MELEE_MATRIX_80X80[UT_S_CATAPULT][UT_E_ARCHER] == 2
    assert facts.can_unit_melee(UT_S_FBALLISTA) is False
    assert facts.MELEE_MATRIX_80X80[UT_S_FBALLISTA][UT_A_SLAVE] == 20
    assert facts.can_unit_melee(UT_E_LADDER) is False
    assert facts.can_unit_melee(UT_S_SIEGETENT) is False

    for eligible in (
        UT_WOODCUTTER,
        UT_TUNNELER,
        UT_E_ARCHER,
        UT_E_SWORD,
        UT_E_KNIGHT,
        UT_LORD,
        UT_CAGEDOG,
        UT_A_ASSASSIN,
        UT_A_SWORDSMAN,
    ):
        assert facts.can_unit_melee(eligible) is True
        assert eligible in facts.MELEE_ELIGIBLE_UNITS

    # UNIT_CAN_MELEE is immutable
    with pytest.raises(TypeError):
        facts.UNIT_CAN_MELEE[UT_S_CATAPULT] = True  # type: ignore[index]


# ---------------------------------------------------------------------------
# 6. `ai/brain/battle.py` Immutable Table Association & LiveRuleset <-> CombatRules Parity
# ---------------------------------------------------------------------------


def test_p06_battle_immutable_table_association_and_live_vs_combat_rules_parity():
    """`battle.table_for_rules()` produces deeply immutable tables identical for `LiveRuleset`
    and `CombatRules`, matching `army.fight_for_rules()` across every tactical unit and fight."""
    bt_van_live = battle.table_for_rules(VANILLA)
    bt_van_cbt = battle.table_for_rules(VANILLA_COMBAT)
    assert bt_van_live is bt_van_cbt
    assert battle.is_immutable_table(bt_van_live) is True

    # Deep immutability guarantees FOUGHT cache entries can never be silently corrupted
    with pytest.raises(TypeError):
        bt_van_live["health"] = {}  # type: ignore[index]
    with pytest.raises(TypeError):
        bt_van_live["health"][UT_A_SWORDSMAN] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        bt_van_live["melee"][UT_A_SWORDSMAN][UT_E_SWORD] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        bt_van_live["shots"][UT_E_ARCHER][UT_A_SWORDSMAN] = 1.0  # type: ignore[index]
    with pytest.raises(TypeError):
        bt_van_live["reach"][UT_E_ARCHER] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        bt_van_live["pace"][UT_A_SWORDSMAN] = 1.0  # type: ignore[index]

    if not ASCENSION_JSON.is_file():
        pytest.skip(f"Ascension balance JSON missing at {ASCENSION_JSON}")
    asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
    asc_live = from_rebalancer_file(str(ASCENSION_JSON), name="ascension_1.2.0")
    asc_cbt = combat_rules_from_ruleset(
        asc_live, rebalancer_cfg=asc_cfg, provenance="rebalancer_overlay"
    )

    bt_asc_live = battle.table_for_rules(asc_live)
    bt_asc_cbt = battle.table_for_rules(asc_cbt)
    assert bt_asc_live is bt_asc_cbt
    assert bt_asc_live is not bt_van_live
    assert battle.is_immutable_table(bt_asc_live) is True

    # Exact parity against army.fight_for_rules() for both LiveRuleset and CombatRules
    af_live = army.fight_for_rules(asc_live)
    af_cbt = army.fight_for_rules(asc_cbt)
    tactical_ids = sorted(battle.numbers()["health"])
    for uid in tactical_ids:
        assert bt_asc_live["health"][uid] == af_live["health"][uid] == af_cbt["health"][uid]
        if uid in bt_asc_live["reach"]:
            assert bt_asc_live["reach"][uid] == af_live["reach"][uid] == af_cbt["reach"][uid]
        if uid in bt_asc_live["pace"]:
            assert bt_asc_live["pace"][uid] == af_live["pace"][uid] == af_cbt["pace"][uid]
        for vic in tactical_ids:
            assert (
                bt_asc_live["melee"][uid][vic]
                == af_live["melee"][uid][vic]
                == af_cbt["melee"][uid][vic]
                == asc_live.melee_matrix[uid][vic]
            )

    # Identical battle simulation results whether called with LiveRuleset, CombatRules, or tables
    matchups = (
        ({UT_A_SWORDSMAN: 10}, {UT_E_SWORD: 10}, 0),
        ({UT_A_SWORDSMAN: 12, UT_A_ARCHER: 10}, {UT_E_PIKE: 10, UT_E_ARCHER: 15}, 45),
        ({UT_A_ASSASSIN: 8}, {UT_LORD: 1, UT_E_ARCHER: 6}, 20),
        ({UT_TUNNELER: 10}, {UT_TUNNELER: 8}, 0),
    )
    for mine, his, far in matchups:
        r_live = battle.fight(mine, his, asc_live, far)
        r_cbt = battle.fight(mine, his, asc_cbt, far)
        r_tbl = battle.fight(mine, his, bt_asc_live, far)
        r_army = battle.fight(mine, his, af_live, far)
        assert r_live == r_cbt == r_tbl == r_army

    assert battle.needed({UT_E_SWORD: 10}, UT_A_SWORDSMAN, asc_live) == battle.needed(
        {UT_E_SWORD: 10}, UT_A_SWORDSMAN, asc_cbt
    )
    assert battle.lord_left(150000, {UT_A_ASSASSIN: 5}, asc_live, far=10) == pytest.approx(
        battle.lord_left(150000, {UT_A_ASSASSIN: 5}, asc_cbt, far=10)
    )
    # No cross-balance cache leakage between Vanilla and Ascension!
    assert battle.fight({UT_A_SWORDSMAN: 10}, {UT_E_SWORD: 10}, VANILLA, 0) != battle.fight(
        {UT_A_SWORDSMAN: 10}, {UT_E_SWORD: 10}, asc_live, 0
    )


def test_wave10_1_unified_facts_addresses_match_automated_toolkit_ssot():
    """Verify Unified `ai/facts.py` memory addresses & player offsets match the automated
    OpenSHC-Tools-AI `canonical/openshc-facts.v1.json` SSOT with zero drift."""
    facts_json = (
        Path(__file__).resolve().parents[2]
        / "OpenSHC-Tools-AI"
        / "canonical"
        / "openshc-facts.v1.json"
    )
    if not facts_json.is_file():
        pytest.skip("OpenSHC-Tools-AI sibling repo not present")
    data = json.loads(facts_json.read_text(encoding="utf-8"))
    addrs = data["addresses_shc_3bb0a8c1"]
    poff = data["player_data_offsets"]
    assert facts.PLAYERS == int(addrs["GameState_playerDataArray"])
    assert facts.UNITS_STATE == int(addrs["UnitsState_base"])
    assert facts.UNITS == int(addrs["UnitsState_unitsArray"])
    assert facts.BUILDINGS == int(addrs["DAT_BuildingsState"]) + 0x14
    assert facts.BUILDING_COUNT == int(addrs["DAT_BuildingsState"]) + 0x08
    assert facts.TICK == int(addrs["MapAndTimeState_totalGameTicksUnk"])
    assert facts.GAMECORE_MAP_TIME_IN_TICKS == int(addrs["GameCore_mapTimeInTicks"])
    assert facts.VIEW == int(addrs["currentMenuViewType"])
    assert facts.FULL_ID == int(addrs["currentPlayerFullIDArray"])
    assert facts.CURRENT_AI == int(addrs["currentAIArray"])
    assert facts.TEAMS == int(addrs["GameState_playerTeams"])
    assert facts.GAME_OVER == int(addrs["GameState_gameOver"])
    assert facts.PLAYER_ALIVE == int(addrs["GameState_playerIsAlive"])
    assert facts.SALE_PRICES == int(addrs["RenderingDefinedData_SalesPrices"])
    assert facts.BUY_PRICES == int(addrs["RenderingDefinedData_BuyPrices"])
    assert facts.START_GOLD_BASE == int(addrs["RenderingDefinedData_StartGoldTable"])
    assert facts.AI_TYPE_OFFSET == int(poff["aiType"])
    assert facts.AT_FIRE_OFFSET == int(poff["peasantsAtCampfire"])
    assert facts.GOODS_OFFSET == int(poff["currentResources"])
    assert facts.LAST_MONTH_TAX_OFFSET == int(poff["lastMonthsIncomeTax"])
    assert facts.LORD_KILLED_BY_OFFSET == int(poff["lordKilledByPlayerID"])
    assert facts.TROOPS_LOST_OFFSET == int(poff["troopsLost"])
    assert facts.TROOPS_KILLED_OFFSET == int(poff["troopsKilled"])
