"""Wave 11D regression & governance suite covering Astra P0 #2, #3, #6, P1 #7, #8
and Opus #4, #6, #8, #9:

- Astra P0 #2: Single authoritative competitive eligibility validator shared by ratings,
  hillclimb, and live_batch (rejects stripped verification/freeze, freeze_learning=False
  even when expected_schedule agrees, errors/halts, mixed/dirty revisions, stale/duplicate
  attempts, missing controller/quality evidence, failed-sibling parent-block taint, and
  coordinator-fabricated observation evidence).
- Astra P0 #3: Mandatory competitive install preflight gate BEFORE workspace cleanup or
  game launch (verifies active + fallback logik.lua/eye.lua, ucp-config league flags,
  balance files, built-in/custom packs, map hashes; records worker_artifact_hashes into
  per-attempt manifests, ledger rows, and ratings JSON) + provision_workers canonical Lua.
- Astra P0 #6: Authoritative slot-scoped seat acquisition manifest (`selfaware-seat-manifest.v1`)
  and `seats.txt` enforcement so custom candidates `(slot=2, ai=6)` are acquired cleanly
  without grabbing unrelated native opponents `(slot=4, ai=6)`.
- Astra P1 #7: Unified 24-cell multi-mode schedules for 4/5/6+ entrants (including `"ABCDEF"`
  with `"F"` in 1v1, 2v2, FFA4 across all 4 gold tiers), matching sibling seeds + unique
  `attempt_id`s, zero `validate_parent_block_fairness` errors, and 24-cell hillclimb coverage.
- Astra P1 #8: Fail-closed Vanilla-Retraced 1vMany gauntlet provenance verifier (seat AI IDs,
  coalition teams, controller ownership, starting + pending gold, map/spawn geometry, zero halts)
  and strict exclusion of asymmetric gauntlet records from symmetric Plackett-Luce ratings.
- Opus #4, #6, #8, #9: Creator/modder single-plugin packaging (`--author`, `--version`,
  `--output-dir`, optional character metadata/portrait, missing-runtime-helper warning),
  untouched scaffolds passing `validate --strict` while dead knobs still warn, `shc_kb.py compare`,
  and browser-safe pure-JS SHA-256 + `.d.ts` in `OpenSHC-Tools-AI`.
"""

from __future__ import annotations

import gzip
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time as time_mod
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tools import creator, shc_kb
from tools.league import hillclimb, live_batch
from tools.league.diversity import StrategyFingerprint
from tools.league.provision_workers import provision_worker
from tools.league.ratings import (
    DEFAULT_24_SLICE_CELLS,
    MatchOutcome,
    validate_competitive_outcome_eligibility,
    validate_competitive_panel,
)
from tools.league.schedule import (
    FFA4_THREE_ORDER_PERMS,
    GOLD_TIERS,
    MatchSpec,
    SeatAssignment,
    generate_league_schedule,
    validate_parent_block_fairness,
)
from tools.league.verify_install import (
    BUILTIN_PERSONALITY_IDS,
    CANONICAL_VANILLA_RETRACED_MAP_SHA256,
    run_competitive_preflight,
)
from tools.ucp_series.build_series import (
    DEFAULT_CUSTOM_OUTPUT_DIR,
    build_series,
    validate_single_plugin,
)
from tools.ucp_series.build_series import (
    main as build_series_main,
)
from tools.ucp_series.yaml_codec import dump_yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
OPENSHC_TOOLS_ROOT = REPO_ROOT.parent / "OpenSHC-Tools-AI"


# ---------------------------------------------------------------------------
# Shared test fixtures / builders
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _diverse_fingerprints() -> dict[str, StrategyFingerprint]:
    return {
        "Cand": StrategyFingerprint.from_counts(
            units={"stealth_strike": 80},
            economy_chains={"mercenary_gold": 80},
            fortification={"minimal_keep": 80},
            tempo_posture={"early_raid": 80},
        ),
        "Other": StrategyFingerprint.from_counts(
            units={"siege_breach": 80},
            economy_chains={"weapon_workshops": 80},
            fortification={"towers": 80},
            tempo_posture={"turtle_scale": 80},
        ),
    }


def _build_clean_24_cell_panel(
    *,
    blocks_per_cell: int = 2,
    cand_id: str = "Cand",
    inc_id: str = "Inc",
    freeze_learning: bool = True,
    revision: str = "a" * 40,
) -> tuple[list[MatchOutcome], list[MatchSpec]]:
    base_meta = {
        "provenance": "live",
        "simulated": False,
        "synthetic": False,
        "freeze_learning": freeze_learning,
        "ausgleich": 3,
        "tick1_ok": True,
        "provenance_audit_ok": True,
        "controller_ready": True,
        "seat_ownership_ok": True,
        "ai_entered": True,
        "look_count": 220,
        "p95_ticks_per_look": 70.0,
        "max_look_gap_ticks": 420,
        "max_blind_share": 0.04,
        "ai_errors": 0,
        "ucp_errors": 0,
        "halt_count": 0,
        "code_provenance": {
            "git_head": revision,
            "git_dirty": False,
            "code_hash": revision,
        },
    }
    outcomes: list[MatchOutcome] = []
    schedule: list[MatchSpec] = []
    block_seq = 0
    for bal, gold, mode in DEFAULT_24_SLICE_CELLS:
        for b_rep in range(blocks_per_cell):
            pid = f"w11:{bal}:{gold}:{mode}:{b_rep}:{block_seq:04d}"
            seed = 800_000 + block_seq * 97
            flavor = "split" if (block_seq % 7 == 0 and b_rep == 1) else "cand_win"
            if mode == "1v1":
                r0, r1 = ((1, 2), (2, 1)) if flavor == "cand_win" else ((1, 2), (1, 2))
                for m_idx, (teams, ranks) in enumerate(
                    ((((cand_id,), (inc_id,)), r0), (((inc_id,), (cand_id,)), r1))
                ):
                    mid = f"{pid}:m{m_idx}"
                    seats = (
                        SeatAssignment(slot=1, team=1, agent_id=teams[0][0], corner=0),
                        SeatAssignment(slot=2, team=2, agent_id=teams[1][0], corner=1),
                    )
                    schedule.append(
                        MatchSpec(
                            match_id=mid,
                            block_id=pid,
                            parent_block_id=pid,
                            mode="1v1",
                            balance=bal,
                            start_gold=int(gold),
                            map_name="Great Euphrates.map",
                            split="holdout",
                            seed=seed,
                            seats=seats,
                            freeze_learning=freeze_learning,
                        )
                    )
                    outcomes.append(
                        MatchOutcome(
                            mid,
                            pid,
                            "1v1",
                            bal,
                            gold,
                            "Great Euphrates.map",
                            "holdout",
                            teams,
                            ranks,
                            20000,
                            metadata={**base_meta, "seed": seed, "attempt_uid": f"att:{mid}"},
                            parent_block_id=pid,
                        )
                    )
            elif mode == "2v2":
                r0, r1 = ((1, 2), (2, 1)) if flavor == "cand_win" else ((1, 2), (1, 2))
                for sub_i, (ta, tb) in enumerate(
                    (
                        ((cand_id, "AllyA"), (inc_id, "AllyB")),
                        (("AllyA", cand_id), ("AllyB", inc_id)),
                    )
                ):
                    sbid = f"{pid}:sub{sub_i}"
                    for m_i, (teams, ranks) in enumerate((((ta, tb), r0), ((tb, ta), r1))):
                        mid = f"{pid}:s{sub_i}m{m_i}"
                        seats = (
                            SeatAssignment(slot=1, team=1, agent_id=teams[0][0], corner=0),
                            SeatAssignment(slot=2, team=1, agent_id=teams[0][1], corner=1),
                            SeatAssignment(slot=3, team=2, agent_id=teams[1][0], corner=2),
                            SeatAssignment(slot=4, team=2, agent_id=teams[1][1], corner=3),
                        )
                        schedule.append(
                            MatchSpec(
                                match_id=mid,
                                block_id=sbid,
                                parent_block_id=pid,
                                mode="2v2",
                                balance=bal,
                                start_gold=int(gold),
                                map_name="Flood plains of Jordan.map",
                                split="holdout",
                                seed=seed,
                                seats=seats,
                                freeze_learning=freeze_learning,
                            )
                        )
                        outcomes.append(
                            MatchOutcome(
                                mid,
                                sbid,
                                "2v2",
                                bal,
                                gold,
                                "Flood plains of Jordan.map",
                                "holdout",
                                teams,
                                ranks,
                                22000,
                                metadata={**base_meta, "seed": seed, "attempt_uid": f"att:{mid}"},
                                parent_block_id=pid,
                            )
                        )
            else:
                base_players = (cand_id, inc_id, "Wolf-Vanilla", "Saladin-Vanilla")
                for ord_i, perm in enumerate(FFA4_THREE_ORDER_PERMS):
                    ordered = tuple(base_players[i] for i in perm)
                    sbid = f"{pid}:ord{ord_i}"
                    for rot in range(4):
                        mid = f"{pid}:o{ord_i}:r{rot}"
                        corners = tuple(ordered[(c + rot) % 4] for c in range(4))
                        teams = tuple((agent,) for agent in corners)
                        if flavor == "cand_win" or rot % 2 == 0:
                            rank_map = {
                                cand_id: 1,
                                "Wolf-Vanilla": 2,
                                inc_id: 3,
                                "Saladin-Vanilla": 4,
                            }
                        else:
                            rank_map = {
                                inc_id: 1,
                                "Wolf-Vanilla": 2,
                                cand_id: 3,
                                "Saladin-Vanilla": 4,
                            }
                        ranks = tuple(rank_map[agent] for agent in corners)
                        seats = tuple(
                            SeatAssignment(slot=c + 1, team=c + 1, agent_id=corners[c], corner=c)
                            for c in range(4)
                        )
                        schedule.append(
                            MatchSpec(
                                match_id=mid,
                                block_id=sbid,
                                parent_block_id=pid,
                                mode="ffa4",
                                balance=bal,
                                start_gold=int(gold),
                                map_name="Flood plains of Jordan.map",
                                split="holdout",
                                seed=seed,
                                seats=seats,
                                freeze_learning=freeze_learning,
                            )
                        )
                        outcomes.append(
                            MatchOutcome(
                                mid,
                                sbid,
                                "ffa4",
                                bal,
                                gold,
                                "Flood plains of Jordan.map",
                                "holdout",
                                teams,
                                ranks,
                                26000,
                                metadata={**base_meta, "seed": seed, "attempt_uid": f"att:{mid}"},
                                parent_block_id=pid,
                            )
                        )
            block_seq += 1
    return outcomes, schedule


def _find_canonical_map_file(map_name: str) -> Path | None:
    expected_sha = CANONICAL_VANILLA_RETRACED_MAP_SHA256.get(map_name)
    candidates: list[Path] = []
    env_dir = os.environ.get("SHC_CANONICAL_MAPS_DIR")
    if env_dir:
        candidates.append(Path(env_dir) / map_name)
    candidates.extend(
        (
            REPO_ROOT / "maps" / map_name,
            REPO_ROOT / "data" / "maps" / map_name,
            REPO_ROOT.parent / "Vanilla-Retraced" / "resources" / "maps" / map_name,
            REPO_ROOT.parent / "Hillclimb-Vanilla" / "maps" / map_name,
            REPO_ROOT.parent / "Hillclimb-Ascension" / "maps" / map_name,
        )
    )
    for cand in candidates:
        if cand.is_file():
            if expected_sha is None or _sha256_file(cand) == expected_sha.lower():
                return cand
    return None


def _find_canonical_ascension_balance_file() -> Path | None:
    for cand in (
        REPO_ROOT / "ai" / "corpus" / "presets" / "ascension_1_2_0.json",
        REPO_ROOT.parent
        / "Hillclimb-Ascension"
        / "ucp"
        / "plugins"
        / "Ascension-AI-Balance-1.2.0"
        / "resources"
        / "balance"
        / "ascension_ai.json",
        REPO_ROOT.parent
        / "Ascension-wood-economy"
        / "extension-Ascension-AI-Balance"
        / "resources"
        / "balance"
        / "ascension_ai.json",
        REPO_ROOT.parent
        / "Ascension-automarket-1.1.0"
        / "extension-Ascension-AI-Balance"
        / "resources"
        / "balance"
        / "ascension_ai.json",
    ):
        if cand.is_file():
            return cand
    return None


def _populate_clean_competitive_install(
    inst_dir: Path,
    *,
    balance_mode: str = "vanilla",
    map_names: tuple[str, ...] = ("Green Haven.map",),
    include_packaged_packs: bool = False,
) -> dict[str, Path]:
    """Create a complete synthetic game install passing `run_competitive_preflight`."""
    inst_dir.mkdir(parents=True, exist_ok=True)
    (inst_dir / "Stronghold Crusader.exe").write_bytes(b"MZ-stub")
    (inst_dir / "cr.tex").write_bytes(b"TEX-stub")
    ucp_root = inst_dir / "ucp"
    ucp_root.mkdir(parents=True, exist_ok=True)
    for boot_f in ("code.zip", "extension-store.yml", "extension-store.yml.sig", "ucp-version.yml"):
        (ucp_root / boot_f).write_bytes(b"boot-stub\n")

    active_vs = ucp_root / "villagestudio"
    fallback_vs = ucp_root / "modules" / "villagestudio-0.1.0"
    active_vs.mkdir(parents=True, exist_ok=True)
    fallback_vs.mkdir(parents=True, exist_ok=True)
    canon_init = REPO_ROOT / "bridge" / "villagestudio" / "init.lua"
    canon_logik = REPO_ROOT / "bridge" / "villagestudio" / "logik.lua"
    canon_eye = REPO_ROOT / "ai" / "eye" / "eye.lua"
    shutil.copy2(canon_init, fallback_vs / "init.lua")
    for dst in (active_vs, fallback_vs):
        shutil.copy2(canon_logik, dst / "logik.lua")
        shutil.copy2(canon_eye, dst / "eye.lua")

    # Minimal extension definition for villagestudio (and Ascension balance when requested)
    (fallback_vs / "definition.yml").write_text(
        dump_yaml({"name": "villagestudio", "version": "0.1.0", "type": "module"}),
        encoding="utf-8",
    )
    load_order = [{"extension": "villagestudio", "version": "0.1.0"}]
    fair_gold = {
        "noAdvantage": {
            "human": {"contents": {"suggested-value": 2000}},
            "computer": {"contents": {"suggested-value": 2000}},
        }
    }
    modules_cfg: dict[str, Any] = {
        "startResources": {
            "config": {
                "startGold": {
                    "normal": fair_gold,
                    "crusader": fair_gold,
                    "deathmatch": fair_gold,
                }
            }
        }
    }
    bal_json_path: Path | None = None
    if balance_mode == "ascension":
        asc_mod = inst_dir / "ucp" / "plugins" / "Ascension-AI-Balance-1.2.0"
        asc_mod.mkdir(parents=True, exist_ok=True)
        (asc_mod / "definition.yml").write_text(
            dump_yaml({"name": "Ascension-AI-Balance", "version": "1.2.0", "type": "plugin"}),
            encoding="utf-8",
        )
        canon_asc = _find_canonical_ascension_balance_file()
        if canon_asc is not None:
            bal_json_path = asc_mod / "resources" / "balance" / "ascension_ai.json"
            bal_json_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(canon_asc, bal_json_path)
            selector_rel = (
                "ucp/plugins/Ascension-AI-Balance-1.2.0/resources/balance/ascension_ai.json"
            )
        else:
            bal_json_path = asc_mod / "balance.json"
            bal_json_path.write_text(
                json.dumps({"units": {"archer": {"gold": 12}}, "buildings": {}}),
                encoding="utf-8",
            )
            selector_rel = "ucp/plugins/Ascension-AI-Balance-1.2.0/balance.json"
        load_order.append({"extension": "Ascension-AI-Balance", "version": "1.2.0"})
        modules_cfg["rebalancer"] = {
            "config": {
                "balance_config_file_selector": {"contents": {"suggested-value": selector_rel}}
            }
        }

    if include_packaged_packs:
        series_tmp = inst_dir / "_series_stage"
        build_series(series_tmp)
        plugins_dest = inst_dir / "ucp" / "plugins"
        plugins_dest.mkdir(parents=True, exist_ok=True)
        for pdir in sorted((series_tmp / "plugins").glob("Selfaware-AI-*")):
            if pdir.is_dir():
                dst_p = plugins_dest / pdir.name
                if dst_p.exists():
                    shutil.rmtree(dst_p)
                shutil.copytree(pdir, dst_p)
        shutil.rmtree(series_tmp, ignore_errors=True)

    cfg_body = {
        "load-order": load_order,
        "modules": modules_cfg,
        "league": {
            "ausgleich": 3,
            "freeze_learning": True,
            "balance_mode": balance_mode,
        },
    }
    cfg_doc = {
        "meta": {"version": "1.0.0"},
        "config-sparse": cfg_body,
        "config-full": cfg_body,
    }
    cfg_txt = dump_yaml(cfg_doc)
    (inst_dir / "ucp-config.yml").write_text(cfg_txt, encoding="utf-8")
    (inst_dir / "ucp" / "ucp-config.yml").write_text(cfg_txt, encoding="utf-8")

    maps_dir = inst_dir / "maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    map_paths: dict[str, Path] = {}
    synthetic_maps = False
    for m_name in map_names:
        mp = maps_dir / m_name
        canon_map = _find_canonical_map_file(m_name)
        if canon_map is not None:
            shutil.copy2(canon_map, mp)
        else:
            mp.write_bytes(f"SHC-MAP-HEADER:{m_name}\n".encode("ascii"))
            synthetic_maps = True
        map_paths[m_name] = mp

    return {
        "active_logik": active_vs / "logik.lua",
        "active_eye": active_vs / "eye.lua",
        "fallback_logik": fallback_vs / "logik.lua",
        "fallback_eye": fallback_vs / "eye.lua",
        "config": inst_dir / "ucp-config.yml",
        "ucp_config": inst_dir / "ucp" / "ucp-config.yml",
        "map_first": map_paths[map_names[0]],
        "expected_map_hashes": {m: _sha256_file(p) for m, p in map_paths.items()},
        "synthetic_maps": synthetic_maps,
        **({"balance_json": bal_json_path} if bal_json_path is not None else {}),
    }


def _patch_synthetic_map_hashes(monkeypatch: Any, files: dict[str, Any]) -> None:
    """When running offline without the external Vanilla-Retraced binary `.map` file on disk,
    bind the synthetic test fixture's map digest for this test only without weakening production
    `verify_install.py` map-hash enforcement. No-op whenever the real canonical map is present."""
    if not files.get("synthetic_maps"):
        return
    exp_maps = files.get("expected_map_hashes") or {}
    if not exp_maps:
        return
    vi_mod = importlib.import_module("tools.league.verify_install")
    monkeypatch.setattr(
        vi_mod,
        "CANONICAL_VANILLA_RETRACED_MAP_SHA256",
        {**vi_mod.CANONICAL_VANILLA_RETRACED_MAP_SHA256, **exp_maps},
    )


# ---------------------------------------------------------------------------
# 1. Astra P0 #2 — Single Shared Competitive Eligibility Validator
# ---------------------------------------------------------------------------


def test_astra_p0_2_shared_competitive_eligibility_validator():
    """Reproduce both Astra P0 #2 promotion bypasses and verify fail-closed rejection
    while keeping clean 24-cell verified/frozen panels passing."""
    fps = _diverse_fingerprints()
    clean_panel, clean_sched = _build_clean_24_cell_panel(blocks_per_cell=2)
    assert validate_parent_block_fairness(clean_sched)[0] is True

    # Positive control: clean verified & frozen 24-cell panel promotes via canonical API & aliases
    v_ok = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=clean_panel,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=80,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert v_ok["promoted"] is True, v_ok["rejection_reasons"]
    assert v_ok["eligibility_ok"] is True
    assert v_ok["freeze_learning_ok"] is True
    assert v_ok["verification_ok"] is True
    assert v_ok["quality_ok"] is True
    assert v_ok["revision_consistency_ok"] is True
    assert v_ok["attempt_uniqueness_ok"] is True
    assert hillclimb.evaluate_promotion is hillclimb.evaluate_competitive_promotion
    assert hillclimb.evaluate_candidate_promotion is hillclimb.evaluate_competitive_promotion

    # Astra P0 #2 Bypass A: strip verification/freeze metadata + add errors/halts while keeping provenance='live'
    mut_a: list[MatchOutcome] = []
    for o in clean_panel:
        m = dict(o.metadata)
        for k in ("tick1_ok", "provenance_audit_ok", "freeze_learning", "ausgleich"):
            m.pop(k, None)
        m["provenance"] = "live"
        m["ai_errors"] = 2
        m["ucp_errors"] = 1
        m["halts"] = 1
        mut_a.append(MatchOutcome(**{**o.__dict__, "metadata": m}))
    v_a = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=mut_a,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert v_a["promoted"] is False
    assert v_a["eligibility_ok"] is False
    assert v_a["freeze_learning_ok"] is False
    assert v_a["verification_ok"] is False
    assert v_a["quality_ok"] is False
    assert any("freeze_learning" in r for r in v_a["rejection_reasons"])
    assert any("verification" in r for r in v_a["rejection_reasons"])

    # Astra P0 #2 Bypass B: BOTH outcomes AND expected_schedule set freeze_learning=False!
    unfrozen_panel, unfrozen_sched = _build_clean_24_cell_panel(
        blocks_per_cell=2, freeze_learning=False
    )
    v_b = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=unfrozen_panel,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=unfrozen_sched,
    )
    assert v_b["promoted"] is False
    assert v_b["eligibility_ok"] is False
    assert v_b["freeze_learning_ok"] is False
    assert any("freeze_learning" in r for r in v_b["rejection_reasons"])

    # Mixed revisions -> rejected
    mixed_rev = list(clean_panel)
    m0 = dict(mixed_rev[0].metadata)
    m0["code_provenance"] = {"git_head": "b" * 40, "git_dirty": False, "code_hash": "b" * 40}
    mixed_rev[0] = MatchOutcome(**{**mixed_rev[0].__dict__, "metadata": m0})
    v_rev = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=mixed_rev,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert v_rev["promoted"] is False
    assert v_rev["revision_consistency_ok"] is False

    # Dirty revision -> rejected
    dirty_rev = list(clean_panel)
    md = dict(dirty_rev[0].metadata)
    md["code_provenance"] = {"git_head": "a" * 40, "git_dirty": True, "code_hash": "a" * 40}
    dirty_rev[0] = MatchOutcome(**{**dirty_rev[0].__dict__, "metadata": md})
    p_dirty = validate_competitive_panel(dirty_rev, expected_schedule=clean_sched)
    assert p_dirty.ok is False and p_dirty.revision_consistency_ok is False

    # Duplicate/stale attempt_uid -> rejected
    dup_att = list(clean_panel)
    ma = dict(dup_att[1].metadata)
    ma["attempt_uid"] = dup_att[0].metadata["attempt_uid"]
    dup_att[1] = MatchOutcome(**{**dup_att[1].__dict__, "metadata": ma})
    p_att = validate_competitive_panel(dup_att, expected_schedule=clean_sched)
    assert p_att.ok is False and p_att.attempt_uniqueness_ok is False

    # Single failed sibling taints the ENTIRE parent block!
    tainted_one = list(clean_panel)
    mt = dict(tainted_one[0].metadata)
    mt["halt_count"] = 1
    tainted_one[0] = MatchOutcome(**{**tainted_one[0].__dict__, "metadata": mt})
    p_taint = validate_competitive_panel(tainted_one, expected_schedule=clean_sched)
    assert p_taint.ok is False
    assert tainted_one[0].effective_parent_block_id in p_taint.tainted_parent_block_ids
    assert all(
        o.effective_parent_block_id != tainted_one[0].effective_parent_block_id
        for o in p_taint.eligible_outcomes
    )

    # Honest artifact snapshot MUST NOT fabricate missing independent freeze/balance evidence
    snap = live_batch.build_honest_artifact_snapshot(
        {"tick": 1, "seed": 42, "map": "Green Haven"},
        expected_balance_mode="ascension",
        freeze_learning=True,
    )
    assert snap.get("freeze_learning") is not True
    assert "balance_mode" not in snap or snap["balance_mode"] != "ascension"
    assert "freeze_learning" in snap["coordinator_asserted_fields"]
    assert "balance_mode" in snap["coordinator_asserted_fields"]
    assert "freeze_learning" in snap["missing_observation_evidence"]
    assert "balance_mode" in snap["missing_observation_evidence"]
    assert "ausgleich" in snap["missing_observation_evidence"]

    # Validator rejects any outcome flagged with missing_observation_evidence
    fab_out = MatchOutcome(
        **{
            **clean_panel[0].__dict__,
            "metadata": {
                **clean_panel[0].metadata,
                "missing_observation_evidence": ["freeze_learning", "balance_mode"],
            },
        }
    )
    res_fab = validate_competitive_outcome_eligibility(fab_out, expected_spec=clean_sched[0])
    assert res_fab.eligible is False
    assert any("missing_observation_evidence" in r for r in res_fab.reasons)


# ---------------------------------------------------------------------------
# 2. Astra P0 #3 — Competitive Install Preflight & Private Worker Canonical Lua
# ---------------------------------------------------------------------------


def test_astra_p0_3_competitive_preflight_blocks_drift_before_cleanup_or_launch(
    tmp_path, monkeypatch
):
    """Preflight MUST fail closed on stale active/fallback Lua, missing league config,
    balance/pack/map drift BEFORE any cleanup or game launch, and record worker artifact
    hashes into attempt manifests on clean runs."""
    inst_dir = tmp_path / "clean_inst"
    files = _populate_clean_competitive_install(inst_dir, balance_mode="vanilla")

    # 0. Canonical Green Haven map check is strictly preserved: any alternate map version
    #    (different bytes/SHA-256 != canonical Vanilla-Retraced d0549d068d59...) MUST fail closed!
    d_alt_map = tmp_path / "alt_green_haven_version"
    f_alt_map = _populate_clean_competitive_install(d_alt_map, balance_mode="vanilla")
    f_alt_map["map_first"].write_bytes(b"SHC-ALT-VANILLA-141-GREEN-HAVEN-VERSION\n")
    r_alt_map = run_competitive_preflight(
        d_alt_map,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        repo_root=REPO_ROOT,
        require_canonical_fallback=True,
    )
    assert r_alt_map["ok"] is False
    assert any("map hash drift" in e.lower() and "d0549d068d59" in e for e in r_alt_map["errors"])

    _patch_synthetic_map_hashes(monkeypatch, files)

    # 1. Clean vanilla install passes preflight and reports canonical hashes
    ok_res = run_competitive_preflight(
        inst_dir,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        repo_root=REPO_ROOT,
        require_canonical_fallback=True,
    )
    assert ok_res["ok"] is True, ok_res["errors"]
    hashes = ok_res["artifact_hashes"]
    assert hashes["active_logik_sha256"] == _sha256_file(
        REPO_ROOT / "bridge" / "villagestudio" / "logik.lua"
    )
    assert hashes["active_eye_sha256"] == _sha256_file(REPO_ROOT / "ai" / "eye" / "eye.lua")
    assert hashes["fallback_logik_sha256"] == hashes["active_logik_sha256"]
    assert hashes["fallback_eye_sha256"] == hashes["active_eye_sha256"]
    assert "Green Haven.map" in hashes["maps"]
    assert len(hashes["builtin_packs"]) == len(BUILTIN_PERSONALITY_IDS)

    # 2. Drift matrix: every single tamper fails preflight cleanly
    def _clone_inst(name: str, *, balance_mode: str = "vanilla") -> tuple[Path, dict[str, Path]]:
        d = tmp_path / name
        return d, _populate_clean_competitive_install(d, balance_mode=balance_mode)

    # 2a. Stale active logik.lua
    d_act, f_act = _clone_inst("drift_active_lua")
    f_act["active_logik"].write_text("-- stale active logik\n", encoding="utf-8")
    r_act = run_competitive_preflight(
        d_act, balance_mode="vanilla", required_maps=("Green Haven.map",), repo_root=REPO_ROOT
    )
    assert r_act["ok"] is False
    assert any("logik.lua" in e for e in r_act["errors"])

    # 2b. Stale fallback eye.lua
    d_fb, f_fb = _clone_inst("drift_fallback_lua")
    f_fb["fallback_eye"].write_text("-- stale fallback eye\n", encoding="utf-8")
    r_fb = run_competitive_preflight(
        d_fb, balance_mode="vanilla", required_maps=("Green Haven.map",), repo_root=REPO_ROOT
    )
    assert r_fb["ok"] is False
    assert any("fallback" in e.lower() or "eye.lua" in e for e in r_fb["errors"])

    # 2c. Missing league config / freeze_learning=False
    d_cfg, f_cfg = _clone_inst("drift_cfg")
    bad_cfg = dump_yaml(
        {
            "meta": {"version": "1.0.0"},
            "config-sparse": {"load-order": [{"extension": "villagestudio", "version": "0.1.0"}]},
            "config-full": {"load-order": [{"extension": "villagestudio", "version": "0.1.0"}]},
        }
    )
    f_cfg["config"].write_text(bad_cfg, encoding="utf-8")
    f_cfg["ucp_config"].write_text(bad_cfg, encoding="utf-8")
    r_cfg = run_competitive_preflight(
        d_cfg, balance_mode="vanilla", required_maps=("Green Haven.map",), repo_root=REPO_ROOT
    )
    assert r_cfg["ok"] is False
    assert any("league" in e.lower() for e in r_cfg["errors"])

    # 2d. Map hash drift
    r_map = run_competitive_preflight(
        inst_dir,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        expected_map_hashes={"Green Haven.map": "0" * 64},
        repo_root=REPO_ROOT,
    )
    assert r_map["ok"] is False
    assert any("map" in e.lower() and "hash" in e.lower() for e in r_map["errors"])

    # 2e. Ascension balance file hash drift
    d_asc, f_asc = _clone_inst("drift_asc_balance", balance_mode="ascension")
    r_asc_ok = run_competitive_preflight(
        d_asc, balance_mode="ascension", required_maps=("Green Haven.map",), repo_root=REPO_ROOT
    )
    assert r_asc_ok["ok"] is True, r_asc_ok["errors"]
    r_asc_drift = run_competitive_preflight(
        d_asc,
        balance_mode="ascension",
        required_maps=("Green Haven.map",),
        expected_balance_hashes={"ascension_ai.json": "f" * 64, "balance.json": "f" * 64},
        repo_root=REPO_ROOT,
    )
    assert r_asc_drift["ok"] is False
    assert any("balance" in e.lower() for e in r_asc_drift["errors"])

    # 2f. Missing custom pack fails preflight
    r_pack = run_competitive_preflight(
        inst_dir,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        custom_pack_paths={"GhostBot": tmp_path / "does_not_exist.pack.json"},
        repo_root=REPO_ROOT,
    )
    assert r_pack["ok"] is False
    assert any("GhostBot" in e or "pack" in e.lower() for e in r_pack["errors"])

    # 3. Preflight blocks `run_live_league_batch` BEFORE ANY cleanup or Popen call!
    sentinel_log = d_act / "ucp3.log"
    sentinel_eye = d_act / "ucp" / "villagestudio" / "eye.json"
    sentinel_log.write_text("PRE-EXISTING-LOG-MUST-NOT-BE-DELETED", encoding="utf-8")
    sentinel_eye.write_text('{"sentinel": true}', encoding="utf-8")
    permit = tmp_path / "permit_preflight.json"
    permit.write_text(json.dumps({"remaining": 3, "verbraucht": False}), encoding="utf-8")
    popen_called = False

    def _forbidden_popen(*_a, **_k):
        nonlocal popen_called
        popen_called = True
        raise AssertionError("Popen must NEVER be called when preflight fails!")

    with monkeypatch.context() as mp:
        mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (d_act, "vanilla"))
        mp.setattr(subprocess, "Popen", _forbidden_popen)
        with pytest.raises(RuntimeError, match="Competitive install preflight failed"):
            live_batch.run_live_league_batch(
                instance="hillclimb-vanilla",
                out_dir=tmp_path / "aborted_out",
                modes=("1v1",),
                max_matches=2,
                permit_path=permit,
                allow_dirty=True,
            )
    assert popen_called is False
    assert sentinel_log.is_file() and "PRE-EXISTING-LOG" in sentinel_log.read_text(encoding="utf-8")
    assert sentinel_eye.is_file() and "sentinel" in sentinel_eye.read_text(encoding="utf-8")

    # 4. provision_workers copies canonical repo logik.lua & eye.lua over stale base-install Lua!
    base_inst = tmp_path / "base_stale_inst"
    (base_inst / "ucp" / "villagestudio").mkdir(parents=True)
    (base_inst / "Stronghold Crusader.exe").write_bytes(b"MZ-stub")
    (base_inst / "ucp" / "villagestudio" / "logik.lua").write_text(
        "-- STALE BASE LOGIK\n", encoding="utf-8"
    )
    (base_inst / "ucp" / "villagestudio" / "eye.lua").write_text(
        "-- STALE BASE EYE\n", encoding="utf-8"
    )
    (base_inst / "ucp-config.yml").write_text(
        files["config"].read_text(encoding="utf-8"), encoding="utf-8"
    )

    worker_root = tmp_path / "workers" / "w0"
    layout = provision_worker(
        base_install=base_inst,
        worker_dir=worker_root,
        worker_id="w0",
        repo_root=REPO_ROOT,
    )
    w_logik = layout.ucp_dir / "villagestudio" / "logik.lua"
    w_eye = layout.ucp_dir / "villagestudio" / "eye.lua"
    assert _sha256_file(w_logik) == _sha256_file(
        REPO_ROOT / "bridge" / "villagestudio" / "logik.lua"
    )
    assert _sha256_file(w_eye) == _sha256_file(REPO_ROOT / "ai" / "eye" / "eye.lua")
    # Base install itself was not mutated
    assert "STALE BASE LOGIK" in (base_inst / "ucp" / "villagestudio" / "logik.lua").read_text(
        encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# 3. Astra P0 #6 — Authoritative Custom Candidate Seat Acquisition
# ---------------------------------------------------------------------------


def test_astra_p0_6_custom_candidate_seat_manifest_and_slot_scoped_acquisition(
    tmp_path, monkeypatch
):
    """Custom candidate `(slot=2, ai=6)` is acquired via slot-scoped `seats.txt` &
    `seat_acquisition_manifest.json` WITHOUT acquiring unrelated native opponent `(slot=4, ai=6)`,
    AND clean mocked live batch records `worker_artifact_hashes` in attempt manifests."""
    author_path = tmp_path / "caliph_cand.author.json"
    pack_path = tmp_path / "caliph_cand.pack.json"
    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                "Caliph Cand",
                "--archetype",
                "rush",
                "--slot",
                "caliph",
            ]
        )
        == 0
    )
    assert creator.main(["compile", str(author_path), "--out", str(pack_path)]) == 0

    seats = (
        SeatAssignment(slot=2, team=1, agent_id="Caliph Cand", corner=0),
        SeatAssignment(slot=3, team=2, agent_id="SamurAI", corner=1),
    )
    manifest = live_batch.build_seat_acquisition_manifest(
        match_id="m:custom:0",
        attempt_uid="m:custom:0:abc12345",
        instance="hillclimb-vanilla",
        balance_mode="vanilla",
        mode="1v1",
        ordered_seats=seats,
        kis=[6, 16],
        custom_pack_paths={"Caliph Cand": pack_path},
        worker_artifact_hashes={"active_logik_lua": "deadbeef"},
        freeze_learning=True,
    )
    assert manifest["schema"] == live_batch.SEAT_MANIFEST_SCHEMA
    assert manifest["seats_txt"] == "2:6 3:16"
    assert manifest["custom_ai_ids"] == [6]
    assert manifest["seats"][0]["seat_token"] == "2:6"
    assert manifest["seats"][0]["is_custom"] is True
    assert manifest["seats"][0]["pack_path"] == str(pack_path.resolve())

    # Slot-scoped token acquires (2, 6) and (3, 16) while NEVER acquiring unrelated (4, 6)!
    assert live_batch.seat_tokens_acquire_pair(manifest["seats_txt"], 2, 6) is True
    assert live_batch.seat_tokens_acquire_pair(manifest["seats_txt"], 3, 16) is True
    assert live_batch.seat_tokens_acquire_pair(manifest["seats_txt"], 4, 6) is False
    assert live_batch.seat_tokens_acquire_pair("*:6 *:16", 4, 6) is True

    # verify_controller_readiness accepts exact slot-scoped seats.txt and rejects wildcards/disallowed pairs
    bridge = tmp_path / "bridge_test"
    bridge.mkdir()
    (bridge / "selfaware_engine_config.json").write_text(
        json.dumps({"fairness_mode": "fair_human_strict"}), encoding="utf-8"
    )
    (bridge / "seats.txt").write_text(manifest["seats_txt"] + "\n", encoding="ascii")
    ok_r, errs_r = live_batch.verify_controller_readiness(
        bridge,
        scheduled_slots=[2, 3],
        scheduled_ai_ids=[6, 16],
        scheduled_slot_ai_pairs=[(2, 6), (3, 16)],
        disallowed_slot_ai_pairs=[(4, 6)],
        reject_custom_wildcards_for_ai_ids=[6],
    )
    assert ok_r is True, errs_r

    # Overbroad `*:6 *:16` MUST fail closed!
    (bridge / "seats.txt").write_text("*:6 *:16\n", encoding="ascii")
    ok_wild, errs_wild = live_batch.verify_controller_readiness(
        bridge,
        scheduled_slots=[2, 3],
        scheduled_ai_ids=[6, 16],
        scheduled_slot_ai_pairs=[(2, 6), (3, 16)],
        disallowed_slot_ai_pairs=[(4, 6)],
        reject_custom_wildcards_for_ai_ids=[6],
    )
    assert ok_wild is False
    assert any("wildcard" in e or "disallowed" in e for e in errs_wild)

    # Full mocked `run_live_league_batch` on a REAL preflight-clean synthetic install (NO preflight stub!)
    inst_dir = tmp_path / "live_custom_inst"
    live_files = _populate_clean_competitive_install(inst_dir, balance_mode="vanilla")
    _patch_synthetic_map_hashes(monkeypatch, live_files)
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    out_dir = tmp_path / "live_custom_out"
    permit = tmp_path / "permit_custom.json"
    permit.write_text(json.dumps({"remaining": 4, "verbraucht": False}), encoding="utf-8")

    head_sha = "d" * 40
    clean_prov = {
        "git_head": head_sha,
        "git_dirty": False,
        "code_hash": head_sha,
        "dirty_files": [],
    }
    launched_cmds: list[list[str]] = []
    launched_envs: list[dict[str, str]] = []
    seen_manifests: list[dict[str, Any]] = []
    match_state: dict[str, Any] = {"snaps": [], "idx": 0, "leg_no": 0}

    class _Chan:
        def freigeben(self):
            pass

    fake_shc = ModuleType("selfaware.game.ucp.shc")
    fake_shc.HAUPTMENUE = 1
    fake_shc.LOBBY = 2
    fake_shc.share_channel = lambda: _Chan()
    fake_shc.zustand = lambda: {"ansicht": 1}
    fake_shc.menue = lambda: None
    fake_shc.until_screen = lambda _s: None
    fake_shc.lesen = lambda _a: {live_batch.ADDR_AUSGLEICH: 3}

    def _goods24(gold: int) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    def _fake_senden(cmds):
        for cmd in cmds:
            if isinstance(cmd, dict) and cmd.get("eigenesGefecht"):
                p_seed = int(cmd["saat"]["partie"])
                kis = list(cmd["kis"])
                teams = list(cmd["teams"])
                gold = int(cmd.get("startGold", 2000))
                leg_no = int(match_state["leg_no"])
                match_state["leg_no"] = leg_no + 1
                t1 = {
                    "tick": 1,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 0,
                    "cost": {"n": 2, "last": 180, "max": 220, "sum": 360},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "goods": _goods24(gold),
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "goods": _goods24(gold),
                        },
                    ],
                }
                term = {
                    "tick": 12000 + leg_no * 300,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 1,
                    "cost": {"n": 500, "last": 190, "max": 320, "sum": 85000},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "alive": 1 if leg_no == 0 else 0,
                            "winning_team": 1 if leg_no == 0 else 0,
                            "lord_killed_by": 0 if leg_no == 0 else 3,
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "alive": 0 if leg_no == 0 else 1,
                            "winning_team": 0 if leg_no == 0 else 1,
                            "lord_killed_by": 2 if leg_no == 0 else 0,
                        },
                    ],
                }
                match_state["snaps"] = [t1, term]
                match_state["idx"] = 0
                match_state["looks_written"] = False
                (bridge_dir / "eye.json").write_text(json.dumps(t1), encoding="utf-8")

    fake_shc.senden = _fake_senden

    class _Proc:
        def __init__(self, pid: int):
            self.pid = pid
            self._rc: int | None = None

        def poll(self):
            return self._rc

        def wait(self, timeout=None):
            self._rc = 0
            return 0

        def terminate(self):
            self._rc = 0

        def kill(self):
            self._rc = -9

    def _fake_popen(cmd, **kw):
        cl = [str(x) for x in cmd]
        if any("Stronghold Crusader.exe" in x for x in cl):
            (inst_dir / "ucp3.log").write_text(
                "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
            )
            (bridge_dir / "selfaware_engine_config.json").write_text(
                json.dumps({"fairness_mode": "fair_human_strict"}), encoding="utf-8"
            )
            return _Proc(5001)
        launched_cmds.append(cl)
        launched_envs.append(dict(kw.get("env") or {}))
        m_path = bridge_dir / live_batch.SEAT_MANIFEST_FILENAME
        doc = json.loads(m_path.read_text(encoding="utf-8"))
        seen_manifests.append(doc)
        (bridge_dir / "seats.txt").write_text(str(doc["seats_txt"]) + "\n", encoding="ascii")
        return _Proc(5002)

    def _step_eye(_path: Path):
        snaps = match_state["snaps"]
        idx = int(match_state["idx"])
        if snaps and idx < len(snaps):
            if not match_state.get("looks_written"):
                match_state["looks_written"] = True
                lines = []
                for tv in range(1, 13001, 100):
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n")
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 3, 10 Einheiten\n")
                with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                    lf.writelines(lines)
            match_state["idx"] = idx + 1
            return snaps[idx]
        return None

    with monkeypatch.context() as mp:
        mp.setattr(live_batch, "collect_code_provenance", lambda _r=None: clean_prov)
        mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
        mp.setattr(live_batch, "_place_pid_window_async", lambda *_a, **_k: None)
        mp.setattr(live_batch, "_read_eye_safe", _step_eye)
        mp.setattr(live_batch, "graceful_stop_ai", lambda *_a, **_k: "graceful")
        mp.setattr(subprocess, "Popen", _fake_popen)
        mp.setattr(time_mod, "sleep", lambda _s: None)
        pkg_ucp = sys.modules.get("selfaware.game.ucp")
        mp.setitem(sys.modules, "selfaware.game.ucp.shc", fake_shc)
        if pkg_ucp is not None:
            mp.setattr(pkg_ucp, "shc", fake_shc, raising=False)
        summary = live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=out_dir,
            modes=("1v1",),
            packs=[pack_path],
            max_matches=2,
            max_ticks=24000,
            permit_path=permit,
            frozen=True,
        )

    assert summary["complete_blocks"] == 1, summary
    assert len(launched_cmds) == 2
    assert "--seat-manifest" in launched_cmds[0]
    assert launched_envs[0].get("SELFAWARE_SEAT_MANIFEST") == str(
        bridge_dir / live_batch.SEAT_MANIFEST_FILENAME
    )
    # Leg 0 assigns custom Caliph Cand (ai=6) to slot 2; leg 1 swaps it to slot 3!
    assert seen_manifests[0]["seats_txt"].startswith("2:6 ")
    assert " 3:6" in seen_manifests[1]["seats_txt"]
    # Per-attempt manifests & ratings JSON record worker_artifact_hashes!
    attempt_manifests = sorted((out_dir / "attempts").glob("*.manifest.json"))
    assert len(attempt_manifests) == 2
    am0 = json.loads(attempt_manifests[0].read_text(encoding="utf-8"))
    assert am0["schema"] == live_batch.ATTEMPT_MANIFEST_SCHEMA
    assert am0["worker_artifact_hashes"]["active_logik_sha256"] == _sha256_file(
        REPO_ROOT / "bridge" / "villagestudio" / "logik.lua"
    )
    assert "worker_artifact_hashes" in summary
    assert summary["worker_artifact_hashes"]["active_eye_sha256"] == _sha256_file(
        REPO_ROOT / "ai" / "eye" / "eye.lua"
    )


# ---------------------------------------------------------------------------
# 4. Astra P1 #7 — Unified 24-Cell Multi-Mode Schedule & Hillclimb Coverage
# ---------------------------------------------------------------------------


def test_astra_p1_7_unified_24_cell_schedule_and_hillclimb_coverage():
    """`generate_league_schedule("ABCDEF")`, 4/5-entrant schedules, `build_unified_24_cell_league_schedule`,
    and `hillclimb.run_qd_hillclimb` produce zero fairness errors, matching sibling seeds + unique
    attempt IDs, complete 24-cell coverage, and full inclusion of entrant `"F"` across all modes/tiers."""
    for entrants in (list("ABCD"), list("ABCDE"), list("ABCDEF")):
        sched_by_split = generate_league_schedule(entrants)
        assert set(sched_by_split.keys()) == {"selection", "holdout"}
        all_specs = [*sched_by_split["selection"], *sched_by_split["holdout"]]
        assert len({sp.attempt_id for sp in all_specs}) == len(all_specs)

        for split_name, sched in sched_by_split.items():
            ok, errs = validate_parent_block_fairness(sched, require_three_order_ffa4=True)
            assert ok is True, f"entrants={entrants} split={split_name} errors={errs}"

            # Matching sibling seeds per parent block + globally unique attempt_id per leg
            by_pid: dict[str, list[MatchSpec]] = {}
            for sp in sched:
                by_pid.setdefault(sp.effective_parent_block_id, []).append(sp)
            for pid, blk in by_pid.items():
                assert len({sp.seed for sp in blk}) == 1, f"mismatched sibling seeds in {pid}"
                assert len({sp.attempt_id for sp in blk}) == len(blk)

            # All 24 cells covered (2 balances x 3 modes x 4 gold tiers)
            cells = {(sp.balance, int(sp.start_gold), sp.mode) for sp in sched}
            assert cells == set(DEFAULT_24_SLICE_CELLS)

            # Every entrant (specifically including 6th entrant "F"!) appears in 1v1, 2v2, and ffa4
            # across ALL 4 gold tiers and BOTH balances!
            for agent in entrants:
                agent_cells = {
                    (sp.balance, int(sp.start_gold), sp.mode)
                    for sp in sched
                    if any(s.agent_id == agent for s in sp.seats)
                }
                assert agent_cells == set(DEFAULT_24_SLICE_CELLS), (
                    f"agent {agent!r} split={split_name} missing cells: "
                    f"{set(DEFAULT_24_SLICE_CELLS) - agent_cells}"
                )

    # Unified 24-cell live schedule
    live_24 = live_batch.build_unified_24_cell_league_schedule(base_seed=20260401)
    ok_l24, errs_l24 = validate_parent_block_fairness(live_24, require_three_order_ffa4=True)
    assert ok_l24 is True, errs_l24
    assert {(sp.balance, int(sp.start_gold), sp.mode) for sp in live_24} == set(
        DEFAULT_24_SLICE_CELLS
    )
    assert len({sp.attempt_id for sp in live_24}) == len(live_24)

    # Hillclimb simulated holdout schedule ALSO covers all 24 cells (both balances x 3 modes x 4 golds)
    hc_res = hillclimb.run_qd_hillclimb(
        generations=1, mu=1, lam=1, seed=1337, bootstrap_resamples=60
    )
    holdout_cells = {(o.balance, int(o.start_gold), o.mode) for o in hc_res.holdout_outcomes}
    assert holdout_cells == set(DEFAULT_24_SLICE_CELLS), (
        f"hillclimb missing cells: {set(DEFAULT_24_SLICE_CELLS) - holdout_cells}"
    )
    assert {int(o.start_gold) for o in hc_res.holdout_outcomes} == set(GOLD_TIERS)


# ---------------------------------------------------------------------------
# 5. Astra P1 #8 — Verifiable Vanilla-Retraced Gauntlet Provenance & Rating Isolation
# ---------------------------------------------------------------------------


def test_astra_p1_8_gauntlet_provenance_verification_and_rating_isolation():
    """Gauntlet provenance verifies seat identities, team coalitions, controller ownership,
    starting + pending gold, map/spawn geometry, and zero halts; asymmetric gauntlet outcomes
    are NEVER mixed into symmetric Plackett-Luce ratings."""
    saat_seed = live_batch.derive_logik_saat(77777)["partie"]

    def _mk_snaps(*, pending_gold: int = 1000, gold_in_goods: int = 2000):
        def _g(val: int) -> list[int]:
            arr = [0] * 24
            arr[14] = val
            return arr

        t1 = {
            "tick": 1,
            "map": "Green Haven Retraced",
            "seed": saat_seed,
            "match_uid": "gauntlet:stage1:000",
            "attempt_uid": "gauntlet:stage1:000:abcd1234",
            "ausgleich": 3,
            "freeze_learning": True,
            "balance_mode": "vanilla",
            "pending_start_gold": pending_gold,
            "players": [
                {
                    "slot": 1,
                    "team": 1,
                    "corner": 0,
                    "human_entry": 0,
                    "current_ai": 0,
                    "goods": _g(gold_in_goods),
                    "pending_start_gold": pending_gold,
                    "alive": 1,
                },
                {
                    "slot": 2,
                    "team": 2,
                    "corner": 1,
                    "human_entry": -1,
                    "current_ai": 8,
                    "goods": _g(gold_in_goods),
                    "pending_start_gold": pending_gold,
                    "alive": 1,
                },
                {
                    "slot": 3,
                    "team": 2,
                    "corner": 2,
                    "human_entry": -1,
                    "current_ai": 4,
                    "goods": _g(gold_in_goods),
                    "pending_start_gold": pending_gold,
                    "alive": 1,
                },
                {
                    "slot": 4,
                    "team": 2,
                    "corner": 3,
                    "human_entry": -1,
                    "current_ai": 5,
                    "goods": _g(gold_in_goods),
                    "pending_start_gold": pending_gold,
                    "alive": 1,
                },
            ],
        }
        term = {
            "tick": 14500,
            "map": "Green Haven Retraced",
            "seed": saat_seed,
            "game_over": 1,
            "match_uid": "gauntlet:stage1:000",
            "attempt_uid": "gauntlet:stage1:000:abcd1234",
            "players": [
                {"slot": 1, "team": 1, "corner": 0, "human_entry": 0, "current_ai": 0, "alive": 1},
                {"slot": 2, "team": 2, "corner": 1, "human_entry": -1, "current_ai": 8, "alive": 0},
                {"slot": 3, "team": 2, "corner": 2, "human_entry": -1, "current_ai": 4, "alive": 0},
                {"slot": 4, "team": 2, "corner": 3, "human_entry": -1, "current_ai": 5, "alive": 0},
            ],
        }
        return t1, term

    common = {
        "expected_match_uid": "gauntlet:stage1:000",
        "expected_attempt_uid": "gauntlet:stage1:000:abcd1234",
        "expected_seed": 77777,
        "expected_map": "Green Haven Retraced.map",
        "expected_gold": 3000,
        "expected_enemy_kis": (8, 4, 5),
        "expected_corners": (1, 2, 3, 4),
        "expected_balance_mode": "vanilla",
        "observed_ausgleich_mem": 3,
        "observed_freeze_learning": True,
    }

    # Clean 1v3 VR gauntlet with pending gold drip passes!
    t1_ok, term_ok = _mk_snaps(pending_gold=1000, gold_in_goods=2000)
    v_ok = live_batch.verify_gauntlet_match_provenance(t1_ok, term_ok, **common)
    assert v_ok["ok"] is True, v_ok["errors"]
    assert v_ok["team_coalition_ok"] is True
    assert v_ok["opponent_identity_ok"] is True
    assert v_ok["starting_resources_ok"] is True
    assert v_ok["seat_ownership_ok"] is True

    # 1. Wrong human team (slot 1 on team 2) -> rejected
    t1_wt, term_wt = _mk_snaps()
    t1_wt["players"][0]["team"] = 2
    v_wt = live_batch.verify_gauntlet_match_provenance(t1_wt, term_wt, **common)
    assert v_wt["ok"] is False and v_wt["team_coalition_ok"] is False

    # 2. Absent opponent (slot 4 dropped) -> rejected
    t1_ao, term_ao = _mk_snaps()
    t1_ao["players"] = t1_ao["players"][:3]
    v_ao = live_batch.verify_gauntlet_match_provenance(t1_ao, term_ao, **common)
    assert v_ao["ok"] is False and v_ao["opponent_identity_ok"] is False

    # 3. Wrong opponent AI ID (slot 2 is 9 instead of 8) -> rejected
    t1_ai, term_ai = _mk_snaps()
    t1_ai["players"][1]["current_ai"] = 9
    v_ai = live_batch.verify_gauntlet_match_provenance(t1_ai, term_ai, **common)
    assert v_ai["ok"] is False and v_ai["opponent_identity_ok"] is False

    # 4. Wrong pending gold (2000 + 500 != 3000) -> rejected
    t1_pg, term_pg = _mk_snaps(pending_gold=500, gold_in_goods=2000)
    v_pg = live_batch.verify_gauntlet_match_provenance(t1_pg, term_pg, **common)
    assert v_pg["ok"] is False and v_pg["starting_resources_ok"] is False

    # 5. Bot hijacking enemy seat (slot 2 human_entry=1) -> rejected
    t1_hj, term_hj = _mk_snaps()
    t1_hj["players"][1]["human_entry"] = 1
    v_hj = live_batch.verify_gauntlet_match_provenance(t1_hj, term_hj, **common)
    assert v_hj["ok"] is False and v_hj["seat_ownership_ok"] is False

    # 6. Controller halts -> rejected
    v_halt = live_batch.verify_gauntlet_match_provenance(t1_ok, term_ok, halt_count=1, **common)
    assert v_halt["ok"] is False and v_halt["controller_health_ok"] is False

    # 7. Asymmetric gauntlet outcome is STRICTLY excluded from symmetric Plackett-Luce ratings!
    gauntlet_outcome = MatchOutcome(
        match_id="gauntlet:stage1:000",
        block_id="gauntlet:stage1",
        parent_block_id="gauntlet:stage1",
        mode="gauntlet_1vmany",
        balance="vanilla",
        start_gold=3000,
        map_name="Green Haven Retraced.map",
        split="holdout",
        teams=(("SamurAI",), ("Wolf", "Saladin", "Richard")),
        ranks=(1, 2),
        duration_ticks=14500,
        status="completed",
        metadata={
            "provenance": "live",
            "rating_eligible": False,
            "provenance_scope": "asymmetric_gauntlet",
            "freeze_learning": True,
            "ausgleich": 3,
            "tick1_ok": True,
            "provenance_audit_ok": True,
            "attempt_uid": "gauntlet:stage1:000:abcd1234",
            "controller_ready": True,
            "seat_ownership_ok": True,
            "ai_entered": True,
            "look_count": 200,
            "p95_ticks_per_look": 65.0,
            "ai_errors": 0,
            "ucp_errors": 0,
            "halt_count": 0,
        },
    )
    elig_g = validate_competitive_outcome_eligibility(gauntlet_outcome)
    assert elig_g.eligible is False
    assert any("asymmetric_gauntlet" in r for r in elig_g.reasons)

    rated_g = live_batch.compute_governed_ratings(
        [gauntlet_outcome], require_strict_governance=False, anchor_agent="SamurAI"
    )
    assert rated_g["ratings"] == {}
    assert rated_g["complete_blocks"] == 0
    assert rated_g["asymmetric_gauntlet_excluded"] == 1


# ---------------------------------------------------------------------------
# 6. Opus #4, #6, #8, #9 — Creator Packaging, Strict Scaffolds, shc_kb compare, Browser JS
# ---------------------------------------------------------------------------


def test_opus_4_6_creator_packaging_and_strict_scaffold_validation(tmp_path, capsys):
    """Untouched scaffolds pass `validate --strict`, real dead knobs still warn,
    `simulate-switches` emits balance-aware fingerprints, and custom modder packaging
    supports `--author`/`--version`/`--output-dir`/portrait/metadata + runtime-helper warnings."""
    # 1. All 5 untouched scaffolds pass `creator validate --strict` cleanly!
    compiled_packs: dict[str, Path] = {}
    for arch in ("rush", "boom", "siege", "turtle", "team"):
        a_path = tmp_path / f"scaff_{arch}.author.json"
        p_path = tmp_path / f"scaff_{arch}.pack.json"
        assert (
            creator.main(
                ["scaffold", str(a_path), "--name", f"Mod {arch.title()}", "--archetype", arch]
            )
            == 0
        )
        assert creator.main(["compile", str(a_path), "--out", str(p_path)]) == 0
        rc = creator.main(["validate", str(p_path), "--strict"])
        out_txt = capsys.readouterr().out
        assert rc == 0, f"Untouched scaffold {arch} failed --strict:\n{out_txt}"
        compiled_packs[arch] = p_path

    # 2. Real dead knobs STILL trigger clear warnings!
    # 2a. Explicit override of economy.relocate_stockpile warns (unused in runtime)
    bad_reloc = json.loads((tmp_path / "scaff_boom.author.json").read_text(encoding="utf-8"))
    bad_reloc["overrides"] = {"economy.relocate_stockpile": True}
    bad_reloc_path = tmp_path / "bad_reloc.author.json"
    bad_reloc_path.write_text(json.dumps(bad_reloc), encoding="utf-8")
    assert creator.main(["validate", str(bad_reloc_path), "--strict"]) == 1
    reloc_out = capsys.readouterr().out
    assert "relocate_stockpile" in reloc_out

    # 2b. lookahead_depth in --engine-config warns as unused runtime knob
    eng_cfg_path = tmp_path / "engine_cfg.json"
    eng_cfg_path.write_text(json.dumps({"lookahead_depth": 4}), encoding="utf-8")
    assert (
        creator.main(
            [
                "validate",
                str(compiled_packs["boom"]),
                "--engine-config",
                str(eng_cfg_path),
                "--strict",
            ]
        )
        == 1
    )
    look_out = capsys.readouterr().out
    assert "lookahead_depth" in look_out

    # 3. `simulate-switches` shares exact balance-aware context semantics (distinct Vanilla vs Ascension fingerprints)
    assert (
        creator.main(
            ["simulate-switches", str(compiled_packs["boom"]), "--balance", "vanilla", "--json"]
        )
        == 0
    )
    sim_van = json.loads(capsys.readouterr().out)
    assert (
        creator.main(
            ["simulate-switches", str(compiled_packs["boom"]), "--balance", "ascension", "--json"]
        )
        == 0
    )
    sim_asc = json.loads(capsys.readouterr().out)
    assert sim_van["balance_fingerprint"] != sim_asc["balance_fingerprint"]
    assert sim_van["balance"] == "vanilla" and sim_asc["balance"] == "ascension"

    # 4. Single-plugin modder packaging via BOTH `creator package` and `build_series.py --single-plugin`
    portrait = tmp_path / "hero_portrait.png"
    portrait.write_bytes(b"\x89PNG\r\n\x1a\nSTUB")
    custom_out = tmp_path / "my_custom_mod_plugins"

    rc_pkg = creator.main(
        [
            "package",
            str(compiled_packs["rush"]),
            "--author",
            "ModderAlice",
            "--version",
            "1.4.2",
            "--output-dir",
            str(custom_out),
            "--plugin-name",
            "Alice-Desert-Raider",
            "--display-name",
            "Alice's Desert Raider",
            "--description",
            "Fast camel-and-assassin pressure lord.",
            "--title",
            "Scourge of the Dunes",
            "--taunt",
            "Your granaries burn before noon!",
            "--portrait",
            str(portrait),
        ]
    )
    assert rc_pkg == 0, capsys.readouterr().out
    plug_dir = custom_out / "plugins" / "Alice-Desert-Raider-1.4.2"
    assert plug_dir.is_dir()
    val_rep = validate_single_plugin(plug_dir)
    assert val_rep.ok is True, val_rep.errors

    meta = json.loads(
        next((plug_dir / "resources" / "ai").glob("*/meta.json")).read_text(encoding="utf-8")
    )
    lines = json.loads(
        next((plug_dir / "resources" / "ai").glob("*/lines.json")).read_text(encoding="utf-8")
    )
    assert meta["author"] == "ModderAlice"
    assert meta["version"] == "1.4.2"
    assert meta["switched"]["portrait"] is True
    assert lines["title_1"] == "Scourge of the Dunes"
    assert lines["taunt_1"] == "Your granaries burn before noon!"
    readme_txt = (plug_dir / "README.md").read_text(encoding="utf-8")
    desc_txt = (plug_dir / "locale" / "description-en.md").read_text(encoding="utf-8")
    assert "ai/run.py --attach" in readme_txt and "seats.txt" in readme_txt
    assert "Runtime Helper Required" in desc_txt

    # `build_series.py --single-plugin` CLI & missing-runtime-helper warning in `selfaware-engine/init.lua`
    cli_out = tmp_path / "cli_single_out"
    assert (
        build_series_main(
            [
                "--single-plugin",
                str(compiled_packs["siege"]),
                "--author",
                "ModderBob",
                "--version",
                "2.0.0",
                "--output-dir",
                str(cli_out),
            ]
        )
        == 0
    )
    assert any((cli_out / "plugins").glob("*-2.0.0"))

    series_out = tmp_path / "series_check"
    build_series(series_out)
    init_lua = next((series_out / "modules").glob("selfaware-engine-*/init.lua")).read_text(
        encoding="utf-8"
    )
    assert "runtimeHelperAttached" in init_lua
    assert "seats.txt" in init_lua
    assert "ai/run.py --attach" in init_lua
    assert DEFAULT_CUSTOM_OUTPUT_DIR == Path("dist") / "custom-plugins"


def test_opus_8_shc_kb_unit_compare_subcommand(capsys):
    """`shc_kb.py compare <unit_a> <unit_b>` shows side-by-side Vanilla 1.41 vs Ascension 1.2.0
    stats, cost-efficiency (HP/gold, DPS/gold), and head-to-head melee/ranged matchup."""
    rc_txt = shc_kb.main(["compare", "xbow", "arab swordsman"])
    txt = capsys.readouterr().out
    assert rc_txt == 0
    assert "Vanilla 1.41" in txt and "Ascension 1.2.0" in txt
    assert "HP / Gold" in txt
    assert "Ranged DPS / Gold" in txt
    assert "Melee Matchup Edge" in txt

    rc_json = shc_kb.main(["compare", "horse archer", "arab archer", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert rc_json == 0
    assert data["unit_a"]["code_name"] == "UT_A_HARCHER"
    assert data["unit_b"]["code_name"] == "UT_A_ARCHER"
    for bal in ("vanilla", "ascension"):
        sec = data[bal]
        assert sec["efficiency"]["unit_a"]["hp_per_gold"] > 0
        assert sec["efficiency"]["unit_b"]["hp_per_gold"] > 0
        assert sec["efficiency"]["unit_a"]["ranged_dps_vs_b_per_gold"] > 0
        assert sec["matchup"]["melee"]["a_to_b_dmg"] > 0
        assert sec["matchup"]["ranged"]["a_shots_to_kill_b"] >= 1


def test_opus_9_openshc_tools_ai_browser_safe_js_and_dts():
    """Verify `OpenSHC-Tools-AI` JS balance module has zero Node-only imports/globals,
    ships complete `js/openshc-balance.d.ts`, and produces bit-identical SHA-256 hashes."""
    if not OPENSHC_TOOLS_ROOT.is_dir():
        pytest.skip("OpenSHC-Tools-AI sibling repo not present")

    js_path = OPENSHC_TOOLS_ROOT / "js" / "openshc-balance.mjs"
    dts_path = OPENSHC_TOOLS_ROOT / "js" / "openshc-balance.d.ts"
    pkg_path = OPENSHC_TOOLS_ROOT / "package.json"
    assert js_path.is_file() and dts_path.is_file()

    js_src = js_path.read_text(encoding="utf-8")
    dts_src = dts_path.read_text(encoding="utf-8")
    assert "node:crypto" not in js_src
    assert not re.search(r"""from\s+['"]node:""", js_src)
    assert "Buffer." not in js_src

    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    assert pkg["exports"]["./balance"]["types"] == "./js/openshc-balance.d.ts"

    # Every named export in JS appears in .d.ts
    exported_names = set(
        re.findall(r"^export\s+(?:const|let|var|function|class)\s+([A-Za-z0-9_$]+)", js_src, re.M)
    )
    assert exported_names
    for name in exported_names:
        assert re.search(rf"\b{re.escape(name)}\b", dts_src), f"Missing TS declaration for {name}"

    # Verify zero .venv or uv.lock created inside OpenSHC-Tools-AI
    assert not (OPENSHC_TOOLS_ROOT / ".venv").exists()
    assert not (OPENSHC_TOOLS_ROOT / "uv.lock").exists()


# ---------------------------------------------------------------------------
# 7. Wave 11.1B — Astra Blockers 1-7 End-to-End Regression Suite
# ---------------------------------------------------------------------------


def test_wave11_1b_astra_p0_1_stale_attempt_and_missing_revision_rejected():
    """Astra P0 #1:
    - Outcome `match_id:old` when `expected_spec` expects `match_id:current` MUST be rejected
      (`promoted=False`, `attempt_uniqueness_ok=False`).
    - Removing revision provenance from EVERY outcome in a competitive panel MUST be rejected
      (`promoted=False`, `revision_consistency_ok=False`)."""
    fps = _diverse_fingerprints()
    base_panel, base_sched = _build_clean_24_cell_panel(blocks_per_cell=2)

    # Bind explicit `attempt_id = f"{mid}:current"` on every MatchSpec and matching `attempt_uid`
    sched_current = [replace(sp, attempt_id=f"{sp.match_id}:current") for sp in base_sched]
    panel_current = [
        replace(o, metadata={**dict(o.metadata), "attempt_uid": f"{o.match_id}:current"})
        for o in base_panel
    ]

    # Positive control passes promotion cleanly
    v_ok = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel_current,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=sched_current,
    )
    assert v_ok["promoted"] is True, v_ok["rejection_reasons"]

    # 1a. Stale `match_id:old` when expected_spec expects `match_id:current` -> REJECTED!
    stale_panel = list(panel_current)
    stale_mid = stale_panel[0].match_id
    stale_panel[0] = replace(
        stale_panel[0],
        metadata={**dict(stale_panel[0].metadata), "attempt_uid": f"{stale_mid}:old"},
    )
    single_res = validate_competitive_outcome_eligibility(
        stale_panel[0], expected_spec=sched_current[0]
    )
    assert single_res.eligible is False
    assert any("stale_attempt_uid" in r for r in single_res.reasons)

    panel_res = validate_competitive_panel(stale_panel, expected_schedule=sched_current)
    assert panel_res.ok is False
    assert panel_res.attempt_uniqueness_ok is False

    v_stale = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=stale_panel,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=40,
        seed=42,
        expected_schedule=sched_current,
    )
    assert v_stale["promoted"] is False
    assert v_stale["attempt_uniqueness_ok"] is False
    assert v_stale["eligibility_ok"] is False

    # 1b. Strip ALL revision provenance from EVERY outcome in the panel -> REJECTED!
    no_rev_panel: list[MatchOutcome] = []
    for o in panel_current:
        m = dict(o.metadata)
        for rev_key in ("code_provenance", "git_head", "code_hash", "revision"):
            m.pop(rev_key, None)
        no_rev_panel.append(replace(o, metadata=m))

    res_no_rev_one = validate_competitive_outcome_eligibility(
        no_rev_panel[0], expected_spec=sched_current[0]
    )
    assert res_no_rev_one.eligible is False
    assert "missing_code_revision" in res_no_rev_one.reasons

    panel_no_rev = validate_competitive_panel(no_rev_panel, expected_schedule=sched_current)
    assert panel_no_rev.ok is False
    assert panel_no_rev.revision_consistency_ok is False
    assert any("missing_code_revision" in r for r in panel_no_rev.rejection_reasons)

    v_no_rev = hillclimb.evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=no_rev_panel,
        champion_fingerprints=fps,
        min_parent_blocks=40,
        n_resamples=40,
        seed=42,
        expected_schedule=sched_current,
    )
    assert v_no_rev["promoted"] is False
    assert v_no_rev["revision_consistency_ok"] is False
    assert v_no_rev["eligibility_ok"] is False


def test_wave11_1b_astra_p0_2_live_reconciliation_rejects_stale_bridge_token(tmp_path, monkeypatch):
    """Astra P0 #2: Injecting a stale `:deadbeef` attempt token into `bridge/match_uid.txt`
    between match launch and reconciliation MUST reject the match (0 completed provenance-approved
    outcomes, 0 rated blocks) in BOTH `run_live_league_batch` AND `run_live_gauntlet_batch`."""
    inst_dir = tmp_path / "inst_reconcile"
    rec_files = _populate_clean_competitive_install(
        inst_dir, balance_mode="vanilla", include_packaged_packs=True
    )
    _patch_synthetic_map_hashes(monkeypatch, rec_files)
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    out_league = tmp_path / "out_league_stale_tok"
    permit = tmp_path / "permit_reconcile.json"
    permit.write_text(json.dumps({"remaining": 4, "verbraucht": False}), encoding="utf-8")

    head_sha = "f" * 40
    clean_prov = {
        "git_head": head_sha,
        "git_dirty": False,
        "code_hash": head_sha,
        "dirty_files": [],
    }
    match_state: dict[str, Any] = {"snaps": [], "idx": 0, "leg_no": 0}

    class _Chan:
        def freigeben(self):
            pass

    fake_shc = ModuleType("selfaware.game.ucp.shc")
    fake_shc.HAUPTMENUE = 1
    fake_shc.LOBBY = 2
    fake_shc.share_channel = lambda: _Chan()
    fake_shc.zustand = lambda: {"ansicht": 1}
    fake_shc.menue = lambda: None
    fake_shc.until_screen = lambda _s: None
    fake_shc.lesen = lambda _a: {live_batch.ADDR_AUSGLEICH: 3}

    def _goods24(gold: int) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    def _fake_senden(cmds):
        for cmd in cmds:
            if isinstance(cmd, dict) and cmd.get("eigenesGefecht"):
                p_seed = int(cmd["saat"]["partie"])
                kis = list(cmd["kis"])
                teams = list(cmd["teams"])
                gold = int(cmd.get("startGold", 2000))
                leg_no = int(match_state["leg_no"])
                match_state["leg_no"] = leg_no + 1
                t1 = {
                    "tick": 1,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 0,
                    "cost": {"n": 2, "last": 160, "max": 200, "sum": 320},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "goods": _goods24(gold),
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "goods": _goods24(gold),
                        },
                    ],
                }
                term = {
                    "tick": 12000 + leg_no * 200,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 1,
                    "cost": {"n": 400, "last": 170, "max": 280, "sum": 70000},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "alive": 1 if leg_no == 0 else 0,
                            "winning_team": 1 if leg_no == 0 else 0,
                            "lord_killed_by": 0 if leg_no == 0 else 3,
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "alive": 0 if leg_no == 0 else 1,
                            "winning_team": 0 if leg_no == 0 else 1,
                            "lord_killed_by": 2 if leg_no == 0 else 0,
                        },
                    ],
                }
                match_state["snaps"] = [t1, term]
                match_state["idx"] = 0
                match_state["looks_written"] = False
                (bridge_dir / "eye.json").write_text(json.dumps(t1), encoding="utf-8")

    fake_shc.senden = _fake_senden

    class _Proc:
        def __init__(self, pid: int):
            self.pid = pid
            self._rc: int | None = None

        def poll(self):
            return self._rc

        def wait(self, timeout=None):
            self._rc = 0
            return 0

        def terminate(self):
            self._rc = 0

        def kill(self):
            self._rc = -9

    def _fake_popen(cmd, **_kw):
        cl = [str(x) for x in cmd]
        if any("Stronghold Crusader.exe" in x for x in cl):
            (inst_dir / "ucp3.log").write_text(
                "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
            )
            (bridge_dir / "selfaware_engine_config.json").write_text(
                json.dumps({"fairness_mode": "fair_human_strict"}), encoding="utf-8"
            )
            return _Proc(6101)
        (bridge_dir / "seats.txt").write_text("*:4 *:5 *:8 *:12 *:16\n", encoding="ascii")
        return _Proc(6102)

    def _step_eye_tamper_token(_path: Path):
        snaps = match_state["snaps"]
        idx = int(match_state["idx"])
        if snaps and idx < len(snaps):
            if not match_state.get("looks_written"):
                match_state["looks_written"] = True
                lines = []
                for tv in range(1, 13001, 100):
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n")
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 3, 10 Einheiten\n")
                with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                    lf.writelines(lines)
                # Inject stale `:deadbeef` token into bridge between launch and reconciliation!
                cur_tok = (bridge_dir / "match_uid.txt").read_text(encoding="utf-8").strip()
                base_mid = cur_tok.rsplit(":", 1)[0]
                (bridge_dir / "match_uid.txt").write_text(f"{base_mid}:deadbeef", encoding="utf-8")
            match_state["idx"] = idx + 1
            return snaps[idx]
        return None

    with monkeypatch.context() as mp:
        mp.setattr(live_batch, "collect_code_provenance", lambda _r=None: clean_prov)
        mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
        mp.setattr(live_batch, "_place_pid_window_async", lambda *_a, **_k: None)
        mp.setattr(live_batch, "_read_eye_safe", _step_eye_tamper_token)
        mp.setattr(live_batch, "graceful_stop_ai", lambda *_a, **_k: "graceful")
        mp.setattr(subprocess, "Popen", _fake_popen)
        mp.setattr(time_mod, "sleep", lambda _s: None)
        pkg_ucp = sys.modules.get("selfaware.game.ucp")
        mp.setitem(sys.modules, "selfaware.game.ucp.shc", fake_shc)
        if pkg_ucp is not None:
            mp.setattr(pkg_ucp, "shc", fake_shc, raising=False)
        summary = live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=out_league,
            modes=("1v1",),
            max_matches=2,
            max_ticks=24000,
            permit_path=permit,
            frozen=True,
        )

    assert summary["complete_blocks"] == 0, summary
    assert summary["ratings"] == {}
    assert summary["corrupted_blocks"] == 1
    rows = [
        json.loads(ln)
        for ln in (out_league / "outcomes.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert len(rows) == 2
    assert all(r["status"] == "invalid" for r in rows)
    assert all(r["termination"] == "crash" for r in rows)
    assert all(r["provenance_audit_ok"] is False for r in rows)
    assert all(r["unverified"] is True for r in rows)
    assert all(
        any("bridge_attempt_uid_mismatch" in e for e in r["provenance_audit_errors"]) for r in rows
    )


def test_wave11_1b_astra_p0_3_preflight_blocks_map_balance_and_pack_drift_league_and_gauntlet(
    tmp_path, monkeypatch
):
    """Astra P0 #3: Modified map bytes, Ascension archer cost `12 -> 991` (and canonical `10 -> 991`),
    and Sovereign swapped with another valid built-in pack MUST ALL fail preflight in BOTH
    `run_live_league_batch` AND `run_live_gauntlet_batch` BEFORE any cleanup or launch."""
    permit = tmp_path / "permit_drift.json"
    permit.write_text(json.dumps({"remaining": 10, "verbraucht": False}), encoding="utf-8")

    popen_calls = 0

    def _forbidden_popen(*_a, **_k):
        nonlocal popen_calls
        popen_calls += 1
        raise AssertionError("Popen must NEVER be called when preflight detects content drift!")

    def _assert_both_runners_blocked(inst_dir: Path, balance_mode: str, expected_substr: str):
        sentinel_log = inst_dir / "ucp3.log"
        sentinel_eye = inst_dir / "ucp" / "villagestudio" / "eye.json"
        sentinel_log.write_text("SENTINEL-LOG-INTACT", encoding="utf-8")
        sentinel_eye.write_text('{"sentinel": "intact"}', encoding="utf-8")
        inst_name = "hillclimb-ascension" if balance_mode == "ascension" else "hillclimb-vanilla"
        with monkeypatch.context() as mp:
            mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, balance_mode))
            mp.setattr(subprocess, "Popen", _forbidden_popen)
            with pytest.raises(RuntimeError, match="preflight failed") as exc_l:
                live_batch.run_live_league_batch(
                    instance=inst_name,
                    out_dir=tmp_path / f"out_l_{inst_dir.name}",
                    modes=("1v1",),
                    max_matches=2,
                    permit_path=permit,
                    allow_dirty=True,
                )
            assert expected_substr.lower() in str(exc_l.value).lower(), str(exc_l.value)
            with pytest.raises(RuntimeError, match="preflight failed") as exc_g:
                live_batch.run_live_gauntlet_batch(
                    instance=inst_name,
                    out_dir=tmp_path / f"out_g_{inst_dir.name}",
                    max_matches=1,
                    permit_path=permit,
                    allow_dirty=True,
                )
            assert expected_substr.lower() in str(exc_g.value).lower(), str(exc_g.value)
        assert popen_calls == 0
        assert sentinel_log.read_text(encoding="utf-8") == "SENTINEL-LOG-INTACT"
        assert "intact" in sentinel_eye.read_text(encoding="utf-8")

    # 1. Modified map bytes (Green Haven.map tampered by appending bytes)
    d_map = tmp_path / "drift_map_bytes"
    f_map = _populate_clean_competitive_install(
        d_map, balance_mode="vanilla", include_packaged_packs=True
    )
    _patch_synthetic_map_hashes(monkeypatch, f_map)
    f_map["map_first"].write_bytes(f_map["map_first"].read_bytes() + b"\x00TAMPER")
    _assert_both_runners_blocked(d_map, "vanilla", "map hash drift")

    # 2a. Ascension balance archer cost mutated on canonical ascension_ai.json (`10 -> 991`)
    d_asc_real = tmp_path / "drift_asc_real_archer"
    f_asc_real = _populate_clean_competitive_install(
        d_asc_real, balance_mode="ascension", include_packaged_packs=True
    )
    _patch_synthetic_map_hashes(monkeypatch, f_asc_real)
    asc_doc = json.loads(f_asc_real["balance_json"].read_text(encoding="utf-8"))
    if "European archer" in (asc_doc.get("units") or {}):
        asc_doc["units"]["European archer"]["goldCost"] = 991
    else:
        asc_doc["units"]["archer"]["gold"] = 991
    f_asc_real["balance_json"].write_text(json.dumps(asc_doc, indent=2), encoding="utf-8")
    _assert_both_runners_blocked(d_asc_real, "ascension", "balance file hash drift")

    # 2b. Synthetic Ascension balance JSON mutated from archer gold `12 -> 991`
    d_asc_syn = tmp_path / "drift_asc_syn_12_to_991"
    f_asc_syn = _populate_clean_competitive_install(
        d_asc_syn, balance_mode="ascension", include_packaged_packs=True
    )
    _patch_synthetic_map_hashes(monkeypatch, f_asc_syn)
    f_asc_syn["balance_json"].write_text(
        json.dumps({"units": {"archer": {"gold": 991}}, "buildings": {}}),
        encoding="utf-8",
    )
    _assert_both_runners_blocked(d_asc_syn, "ascension", "balance file hash drift")

    # 3. Sovereign swapped with another valid built-in pack (`EcoBoomer/ai.json`)
    d_swap = tmp_path / "drift_sovereign_swapped"
    f_swap = _populate_clean_competitive_install(
        d_swap, balance_mode="vanilla", include_packaged_packs=True
    )
    _patch_synthetic_map_hashes(monkeypatch, f_swap)
    sov_json = (
        d_swap
        / "ucp"
        / "plugins"
        / "Selfaware-AI-Sovereign-1.0.0"
        / "resources"
        / "ai"
        / "Sovereign"
        / "ai.json"
    )
    eco_json = (
        d_swap
        / "ucp"
        / "plugins"
        / "Selfaware-AI-EcoBoomer-1.0.0"
        / "resources"
        / "ai"
        / "EcoBoomer"
        / "ai.json"
    )
    assert sov_json.is_file() and eco_json.is_file()
    shutil.copy2(eco_json, sov_json)
    _assert_both_runners_blocked(d_swap, "vanilla", "sovereign")


def test_wave11_1b_astra_p0_4_canonical_packaged_personalities_pass_preflight(tmp_path):
    """Astra P0 #4: All 5 canonical `build_series.py`-packaged personality packs (and real
    read-only `Hillclimb-Vanilla` packaged JSON format) PASS `run_competitive_preflight`,
    while mutating any single knob or swapping Sovereign with EcoBoomer IMMEDIATELY fails."""
    # 1. Freshly built via `build_series.py` (uses `json.dumps(pack.to_dict(), indent=2) + "\n"`)
    d_pkg = tmp_path / "pkg_clean"
    f_pkg = _populate_clean_competitive_install(
        d_pkg, balance_mode="vanilla", include_packaged_packs=True
    )
    exp_maps = f_pkg["expected_map_hashes"] if f_pkg.get("synthetic_maps") else None
    res_pkg = run_competitive_preflight(
        d_pkg,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        expected_map_hashes=exp_maps,
        repo_root=REPO_ROOT,
        require_canonical_fallback=True,
    )
    assert res_pkg["ok"] is True, res_pkg["errors"]

    # 2. Real read-only `Hillclimb-Vanilla` packaged personality JSONs (when present on disk)
    hv_plugins = REPO_ROOT.parent / "Hillclimb-Vanilla" / "ucp" / "plugins"
    if hv_plugins.is_dir():
        d_hv_fmt = tmp_path / "hv_packaged_fmt"
        f_hv = _populate_clean_competitive_install(d_hv_fmt, balance_mode="vanilla")
        exp_hv_maps = f_hv["expected_map_hashes"] if f_hv.get("synthetic_maps") else None
        copied = 0
        for pdir in sorted(hv_plugins.glob("Selfaware-AI-*")):
            if not pdir.is_dir() or not list(pdir.glob("resources/ai/*/ai.json")):
                continue
            shutil.copytree(pdir, d_hv_fmt / "ucp" / "plugins" / pdir.name)
            copied += 1
        assert copied == 5
        res_hv = run_competitive_preflight(
            d_hv_fmt,
            balance_mode="vanilla",
            required_maps=("Green Haven.map",),
            expected_map_hashes=exp_hv_maps,
            repo_root=REPO_ROOT,
            require_canonical_fallback=True,
        )
        assert res_hv["ok"] is True, res_hv["errors"]

    # 3. Mutating a single parameter in Sovereign's packaged pack FAILS preflight
    sov_ai = (
        d_pkg
        / "ucp"
        / "plugins"
        / "Selfaware-AI-Sovereign-1.0.0"
        / "resources"
        / "ai"
        / "Sovereign"
        / "ai.json"
    )
    mut_doc = json.loads(sov_ai.read_text(encoding="utf-8"))
    mut_doc["military"]["risk_quantile"] = 0.77
    sov_ai.write_text(json.dumps(mut_doc, indent=2) + "\n", encoding="utf-8")
    res_mut = run_competitive_preflight(
        d_pkg,
        balance_mode="vanilla",
        required_maps=("Green Haven.map",),
        expected_map_hashes=exp_maps,
        repo_root=REPO_ROOT,
    )
    assert res_mut["ok"] is False
    assert any("sovereign" in e.lower() for e in res_mut["errors"])


def test_wave11_1b_astra_p0_5_seat_manifest_seats_txt_tampering_fails_closed(tmp_path):
    """Astra P0 #5: Appending rogue `4:6` solely to `seats_txt` when `seats` only schedules
    `2:6` MUST fail closed in `validate_seat_acquisition_manifest`, `write_seat_acquisition_manifest`,
    `_seats_text_covers_schedule`, and `verify_controller_readiness`."""
    seats_only_2 = (SeatAssignment(slot=2, team=1, agent_id="Caliph Cand", corner=0),)
    valid_manifest = live_batch.build_seat_acquisition_manifest(
        match_id="m:tamper:0",
        attempt_uid="m:tamper:0:12345678",
        instance="hillclimb-vanilla",
        balance_mode="vanilla",
        mode="1v1",
        ordered_seats=seats_only_2,
        kis=[6],
        custom_pack_paths={
            "Caliph Cand": REPO_ROOT / "ai" / "personalities" / "sovereign" / "ai.json"
        },
        freeze_learning=True,
    )
    ok_m, errs_m = live_batch.validate_seat_acquisition_manifest(valid_manifest)
    assert ok_m is True and errs_m == ()

    # Tamper: append rogue `4:6` solely to `seats_txt`!
    tampered_manifest = dict(valid_manifest)
    tampered_manifest["seats_txt"] = "2:6 4:6"

    ok_t, errs_t = live_batch.validate_seat_acquisition_manifest(tampered_manifest)
    assert ok_t is False
    assert any("manifest_seats_txt_extra_token:4:6" in e for e in errs_t), errs_t

    bridge = tmp_path / "bridge_tamper"
    bridge.mkdir()
    (bridge / "selfaware_engine_config.json").write_text(
        json.dumps({"fairness_mode": "fair_human_strict"}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="manifest_seats_txt_extra_token:4:6"):
        live_batch.write_seat_acquisition_manifest(bridge, tampered_manifest)

    # Even if written directly to disk bypassing `write_seat_acquisition_manifest`, readiness FAILS!
    (bridge / live_batch.SEAT_MANIFEST_FILENAME).write_text(
        json.dumps(tampered_manifest, indent=2), encoding="utf-8"
    )
    (bridge / "seats.txt").write_text("2:6\n", encoding="ascii")
    r_ok, r_errs = live_batch.verify_controller_readiness(
        bridge,
        scheduled_slot_ai_pairs=[(2, 6)],
        require_engine_config=True,
    )
    assert r_ok is False
    assert any("manifest_seats_txt_extra_token:4:6" in e for e in r_errs), r_errs

    # Direct rogue `4:6` in `seats.txt` also fails `_seats_text_covers_schedule` & readiness!
    (bridge / live_batch.SEAT_MANIFEST_FILENAME).unlink()
    cov_ok, cov_errs = live_batch._seats_text_covers_schedule(
        "2:6 4:6", scheduled_slot_ai_pairs=[(2, 6)]
    )
    assert cov_ok is False
    assert any("seats_txt_unexpected_token:4:6" in e for e in cov_errs), cov_errs

    (bridge / "seats.txt").write_text("2:6 4:6\n", encoding="ascii")
    r_tok_ok, r_tok_errs = live_batch.verify_controller_readiness(
        bridge,
        scheduled_slots=[2],
        scheduled_ai_ids=[6],
        require_engine_config=True,
    )
    assert r_tok_ok is False
    assert any("seats_txt_unexpected_token:4:6" in e for e in r_tok_errs), r_tok_errs


def test_wave11_1b_astra_p1_6_cached_seat3_decisions_preserve_competitive_eligibility(
    tmp_path, monkeypatch
):
    """Astra P1 #6: Seat 3 running on cached multi-seat snapshots (130 cached decisions in its
    per-seat journal with ZERO raw `LAGEBILD` lines in `ucp3.log`) MUST preserve full competitive
    eligibility (`entered=True`, `look_count >= 130`, accurate max gap, low `blind_share`), while
    a truly inactive or stale-attempt seat still fails closed."""
    inst_dir = tmp_path / "inst_cached_seat3"
    cached_files = _populate_clean_competitive_install(
        inst_dir, balance_mode="vanilla", include_packaged_packs=True
    )
    _patch_synthetic_map_hashes(monkeypatch, cached_files)
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    out_dir = tmp_path / "out_cached_seat3"
    permit = tmp_path / "permit_cached.json"
    permit.write_text(json.dumps({"remaining": 4, "verbraucht": False}), encoding="utf-8")

    head_sha = "c" * 40
    clean_prov = {
        "git_head": head_sha,
        "git_dirty": False,
        "code_hash": head_sha,
        "dirty_files": [],
    }
    match_state: dict[str, Any] = {"snaps": [], "idx": 0, "leg_no": 0, "p_seed": 0}

    class _Chan:
        def freigeben(self):
            pass

    fake_shc = ModuleType("selfaware.game.ucp.shc")
    fake_shc.HAUPTMENUE = 1
    fake_shc.LOBBY = 2
    fake_shc.share_channel = lambda: _Chan()
    fake_shc.zustand = lambda: {"ansicht": 1}
    fake_shc.menue = lambda: None
    fake_shc.until_screen = lambda _s: None
    fake_shc.lesen = lambda _a: {live_batch.ADDR_AUSGLEICH: 3}

    def _goods24(gold: int) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    def _write_seat3_cached_journal(
        match_records_dir: Path, leg_no: int, p_seed: int, attempt_tok: str
    ) -> None:
        match_records_dir.mkdir(parents=True, exist_ok=True)
        rec_path = match_records_dir / f"match_cached_leg{leg_no}_seat3.jsonl.gz"
        with gzip.open(rec_path, "wt", encoding="utf-8") as gz:
            gz.write(
                json.dumps(
                    {
                        "kind": "header",
                        "format": 1,
                        "language": "en",
                        "match": f"rec_leg{leg_no}",
                        "match_uid": attempt_tok,
                        "frozen_runtime": True,
                        "map": "Green Haven",
                        "seed": p_seed,
                        "seat": 3,
                        "tick": 1,
                        "places": [2, 3],
                    }
                )
                + "\n"
            )
            # 130 cached decisions across ticks 1..12901 (zero raw LAGEBILD lines for seat 3!)
            for tv in range(1, 13001, 100):
                gz.write(
                    json.dumps(
                        {
                            "kind": "decision",
                            "tick": tv,
                            "wanted": "BT_WOODCUTTERSHUT",
                            "purpose": "wood",
                            "answer": "queued",
                        }
                    )
                    + "\n"
                )

    def _fake_senden(cmds):
        for cmd in cmds:
            if isinstance(cmd, dict) and cmd.get("eigenesGefecht"):
                p_seed = int(cmd["saat"]["partie"])
                kis = list(cmd["kis"])
                teams = list(cmd["teams"])
                gold = int(cmd.get("startGold", 2000))
                leg_no = int(match_state["leg_no"])
                match_state["leg_no"] = leg_no + 1
                match_state["p_seed"] = p_seed
                t1 = {
                    "tick": 1,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 0,
                    "cost": {"n": 2, "last": 160, "max": 200, "sum": 320},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "goods": _goods24(gold),
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "goods": _goods24(gold),
                        },
                    ],
                }
                term = {
                    "tick": 12950 + leg_no * 20,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 1,
                    "cost": {"n": 400, "last": 170, "max": 280, "sum": 70000},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "alive": 1 if leg_no == 0 else 0,
                            "winning_team": 1 if leg_no == 0 else 0,
                            "lord_killed_by": 0 if leg_no == 0 else 3,
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "alive": 0 if leg_no == 0 else 1,
                            "winning_team": 0 if leg_no == 0 else 1,
                            "lord_killed_by": 2 if leg_no == 0 else 0,
                        },
                    ],
                }
                match_state["snaps"] = [t1, term]
                match_state["idx"] = 0
                match_state["looks_written"] = False
                (bridge_dir / "eye.json").write_text(json.dumps(t1), encoding="utf-8")

    fake_shc.senden = _fake_senden

    class _Proc:
        def __init__(self, pid: int):
            self.pid = pid
            self._rc: int | None = None

        def poll(self):
            return self._rc

        def wait(self, timeout=None):
            self._rc = 0
            return 0

        def terminate(self):
            self._rc = 0

        def kill(self):
            self._rc = -9

    def _fake_popen(cmd, **_kw):
        cl = [str(x) for x in cmd]
        if any("Stronghold Crusader.exe" in x for x in cl):
            (inst_dir / "ucp3.log").write_text(
                "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
            )
            (bridge_dir / "selfaware_engine_config.json").write_text(
                json.dumps({"fairness_mode": "fair_human_strict"}), encoding="utf-8"
            )
            return _Proc(7101)
        (bridge_dir / "seats.txt").write_text("*:4 *:5 *:8 *:12 *:16\n", encoding="ascii")
        return _Proc(7102)

    def _step_eye_seat3_cached(_path: Path):
        snaps = match_state["snaps"]
        idx = int(match_state["idx"])
        if snaps and idx < len(snaps):
            if not match_state.get("looks_written"):
                match_state["looks_written"] = True
                # ONLY seat 2 emits raw LAGEBILD lines in ucp3.log!
                lines = [
                    f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n" for tv in range(1, 13001, 100)
                ]
                with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                    lf.writelines(lines)
                # Seat 3 records 130 cached decisions in its per-seat match record journal!
                att_tok = (bridge_dir / "match_uid.txt").read_text(encoding="utf-8").strip()
                _write_seat3_cached_journal(
                    out_dir / "match_records",
                    int(match_state["leg_no"]) - 1,
                    int(match_state["p_seed"]),
                    att_tok,
                )
            match_state["idx"] = idx + 1
            return snaps[idx]
        return None

    with monkeypatch.context() as mp:
        mp.setattr(live_batch, "collect_code_provenance", lambda _r=None: clean_prov)
        mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
        mp.setattr(live_batch, "_place_pid_window_async", lambda *_a, **_k: None)
        mp.setattr(live_batch, "_read_eye_safe", _step_eye_seat3_cached)
        mp.setattr(live_batch, "graceful_stop_ai", lambda *_a, **_k: "graceful")
        mp.setattr(subprocess, "Popen", _fake_popen)
        mp.setattr(time_mod, "sleep", lambda _s: None)
        pkg_ucp = sys.modules.get("selfaware.game.ucp")
        mp.setitem(sys.modules, "selfaware.game.ucp.shc", fake_shc)
        if pkg_ucp is not None:
            mp.setattr(pkg_ucp, "shc", fake_shc, raising=False)
        summary = live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=out_dir,
            modes=("1v1",),
            max_matches=2,
            max_ticks=24000,
            permit_path=permit,
            frozen=True,
        )

    assert summary["complete_blocks"] == 1, summary
    assert summary["quality_excluded_blocks"] == 0
    rows = [
        json.loads(ln)
        for ln in (out_dir / "outcomes.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert len(rows) == 2
    for row in rows:
        assert row["ai_entered"] is True
        assert row["per_seat_ai_entered"] == {"2": True, "3": True}
        assert row["per_seat_looks"]["3"] >= 130
        assert row["look_count"] >= 130
        assert row["per_seat_max_gap"]["3"] <= 200
        assert row["max_blind_share"] < 0.05

    # Negative control: stale-attempt journal MUST NOT credit seat 3!
    stale_ticks = live_batch.collect_per_seat_activity_ticks(
        seats=[2, 3],
        ucp_lagebild_ticks_by_slot={2: list(range(1, 13001, 100)), 3: []},
        match_dir=out_dir / "match_records",
        expected_match_uid="other_match_id",
        expected_attempt_uid="other_match_id:99999999",
        expected_seed=999999,
        expected_map="Green Haven.map",
        max_tick=13000,
    )
    stale_m = live_batch.compute_per_seat_look_metrics(
        [2, 3], stale_ticks, final_tick=13000, max_p95_ticks=150.0
    )
    assert stale_m["per_seat_ai_entered"]["3"] is False
    assert stale_m["per_seat_looks"]["3"] == 0
    assert stale_m["per_seat_blind_share"]["3"] == 1.0

    # Also verify cached seat 3 ticks recorded via match-scoped AI log lines (`Platz 3: Takt ...`)
    ai_log_lines = "\n".join(
        f"Platz 3: Takt {tv}: cached decision ok" for tv in range(1, 13001, 100)
    )
    log_ticks = live_batch.collect_per_seat_activity_ticks(
        seats=[2, 3],
        ucp_lagebild_ticks_by_slot={2: list(range(1, 13001, 100)), 3: []},
        ai_log_chunk=ai_log_lines,
        expected_match_uid="m_log",
        expected_attempt_uid="m_log:11112222",
        max_tick=13000,
    )
    log_m = live_batch.compute_per_seat_look_metrics(
        [2, 3], log_ticks, final_tick=13000, max_p95_ticks=150.0
    )
    assert log_m["per_seat_ai_entered"] == {"2": True, "3": True}
    assert log_m["per_seat_looks"]["3"] == 130
    assert log_m["max_blind_share"] < 0.05


def test_wave11_1b_astra_p1_7_gauntlet_missing_spawn_evidence_fails_all_40_combos():
    """Astra P1 #7: Observed spawn/corner/startliste evidence is MANDATORY in
    `verify_gauntlet_match_provenance`; stripping every corner and start-list observation
    MUST fail across ALL 40 `(balance x gold_tier x enemy_count)` combinations."""
    enemy_rosters: dict[int, tuple[int, ...]] = {
        3: (4, 5, 8),
        4: (4, 5, 8, 6),
        5: (4, 4, 5, 8, 6),
        6: (4, 4, 5, 8, 9, 6),
        7: (4, 4, 4, 5, 8, 9, 13),
    }
    combos_checked = 0
    for bal in ("vanilla", "ascension"):
        for gold in (0, 2000, 3000, 10000):
            for n_enemies, enemy_kis in enemy_rosters.items():
                combos_checked += 1
                total = 1 + n_enemies
                corners = live_batch.GAUNTLET_CORNER_ORDERS[total]
                seed = 88000 + combos_checked
                saat_seed = live_batch.derive_logik_saat(seed)["partie"]
                mid = f"g:{bal}:{gold}:1v{n_enemies}"
                att = f"{mid}:a{combos_checked:02d}"

                def _mk_players(
                    include_corners: bool,
                    alive_enemies: bool,
                    *,
                    _gold: int = gold,
                    _total: int = total,
                    _enemy_kis: tuple[int, ...] = enemy_kis,
                    _corners: tuple[int, ...] = corners,
                ) -> list[dict[str, Any]]:
                    goods = [0] * 24
                    goods[14] = _gold
                    rows: list[dict[str, Any]] = []
                    for idx, sl in enumerate(range(1, _total + 1)):
                        p: dict[str, Any] = {
                            "slot": sl,
                            "team": 1 if sl == 1 else 2,
                            "human_entry": 0 if sl == 1 else -1,
                            "current_ai": 0 if sl == 1 else _enemy_kis[sl - 2],
                            "goods": list(goods),
                            "alive": 1 if (sl == 1 or alive_enemies) else 0,
                        }
                        if include_corners:
                            p["corner"] = _corners[idx]
                        rows.append(p)
                    return rows

                base_t1 = {
                    "tick": 1,
                    "map": "Green Haven",
                    "seed": saat_seed,
                    "match_uid": mid,
                    "attempt_uid": att,
                    "ausgleich": 3,
                    "freeze_learning": True,
                    "balance_mode": bal,
                    "players": _mk_players(include_corners=True, alive_enemies=True),
                }
                term = {
                    "tick": 15000,
                    "map": "Green Haven",
                    "seed": saat_seed,
                    "game_over": 1,
                    "match_uid": mid,
                    "attempt_uid": att,
                    "players": _mk_players(include_corners=True, alive_enemies=False),
                }
                kwargs = {
                    "expected_match_uid": mid,
                    "expected_attempt_uid": att,
                    "expected_seed": seed,
                    "expected_map": "Green Haven.map",
                    "expected_gold": gold,
                    "expected_enemy_kis": enemy_kis,
                    "expected_corners": corners,
                    "expected_balance_mode": bal,
                    "observed_ausgleich_mem": 3,
                    "observed_freeze_learning": True,
                }

                # With corner evidence -> PASSES
                v_corners = live_batch.verify_gauntlet_match_provenance(base_t1, term, **kwargs)
                assert v_corners["ok"] is True, (mid, v_corners["errors"])

                # With startliste evidence alone (no per-player corners) -> PASSES
                want_sl = [246] * 8
                for s_id, c_1b in zip(range(1, total + 1), corners, strict=True):
                    want_sl[c_1b - 1] = s_id - 1
                t1_sl_only = {
                    **base_t1,
                    "players": _mk_players(include_corners=False, alive_enemies=True),
                    "startliste": want_sl,
                }
                v_sl = live_batch.verify_gauntlet_match_provenance(t1_sl_only, term, **kwargs)
                assert v_sl["ok"] is True, (mid, v_sl["errors"])

                # With EVERY corner AND startliste observation removed -> MUST FAIL!
                t1_no_spawn = {
                    **base_t1,
                    "players": _mk_players(include_corners=False, alive_enemies=True),
                }
                v_miss = live_batch.verify_gauntlet_match_provenance(t1_no_spawn, term, **kwargs)
                assert v_miss["ok"] is False, f"Combination {mid} passed without spawn evidence!"
                assert v_miss["map_and_spawn_ok"] is False
                assert "tick1_missing_spawn_evidence" in v_miss["errors"]

    assert combos_checked == 40
