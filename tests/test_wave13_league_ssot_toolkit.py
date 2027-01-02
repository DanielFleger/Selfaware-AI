"""Wave 13A Regression Suite: Promotion Fingerprint Governance, Toolkit Flour/Bool SSOT,
Profile Integer Parity, Unified League Bootstrap/Reporting Populations & Pure `look_metrics.py`.

Covers:
  1. Astra P0.1 — Candidate-bound, non-empty, finite, positive-mass promotion fingerprint
     validation in `diversity.py`, `hillclimb.py`, and `worker_runner.py`.
  2. Astra P1.3 — OpenSHC `UpdateMiller.cpp:336` flour delivery (`1.0` at Fear -5) triple parity
     (Unified == Toolkit Python == Toolkit JS), strict boolean overlay parsing (rejecting
     `"false"`, `"true"`, integers, `null`), and `ai/mind/profile.py` vs `ai-pack.v2.schema.json`
     integer parity (accepting integral floats like `300.0`, rejecting `300.5`/bool/NaN/Inf).
  3. Astra P2 — Hardened legacy bootstrap in `ratings.py` (duplicate `match_id` & mixed-mode
     rejection), unified eligible population across `paired_block_bootstrap_ci` and `report.py`,
     metadata-free draw/stalemate pair accounting in `live_batch.py` & `report.py`, and pure
     `tools/league/look_metrics.py` extraction with zero-import-breakage golden equivalence.
"""

from __future__ import annotations

import ast
import copy
import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ai.corpus import VANILLA, from_rebalancer_file
from ai.corpus import openshc_physics as shc_physics
from ai.corpus.schema import RT_BREAD, RT_FLOUR, RT_WHEAT
from ai.mind.profile import PackValidationError, load_all_personalities, validate_pack
from tools.league import live_batch, look_metrics, worker_runner
from tools.league.diversity import (
    StrategyFingerprint,
    composite_jsd,
    evaluate_inter_clone_gate,
    jsd_matrix,
    jsd_pair_bits,
    normalize_distribution,
    validate_fingerprint,
)
from tools.league.hillclimb import evaluate_competitive_promotion, evaluate_stage2_promotion
from tools.league.ratings import (
    DEFAULT_ANCHOR_AGENT,
    MatchOutcome,
    MultiModeRatings,
    filter_complete_blocks,
    fit_mode_separated_mle_cis,
    paired_block_bootstrap_ci,
)
from tools.league.report import _agent_win_stats, generate_league_report
from tools.league.worker_runner import (
    Tick1AssertionResult,
    evaluate_live_promotion_batch,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO_ROOT.parent
TOOLKIT_ROOT = WORKSPACE_ROOT / "OpenSHC-Tools-AI"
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
AI_PACK_SCHEMA_PATH = TOOLKIT_ROOT / "schemas" / "ai-pack.v2.schema.json"


def _load_toolkit():
    py_dir = TOOLKIT_ROOT / "python"
    if not (py_dir / "openshc_facts" / "balance.py").is_file():
        pytest.skip(f"Sibling OpenSHC-Tools-AI checkout missing at {TOOLKIT_ROOT}")
    py_str = str(py_dir)
    if py_str not in sys.path:
        sys.path.insert(0, py_str)
    return (
        importlib.import_module("openshc_facts"),
        importlib.import_module("openshc_facts.balance"),
    )


def _fp_raider() -> StrategyFingerprint:
    return StrategyFingerprint.from_counts(
        units={"stealth_strike": 70.0, "fire_raider": 20.0, "ranged_dps": 10.0},
        economy_chains={"apple_orchards": 60.0, "mercenary_gold": 40.0},
        fortification={"minimal_keep": 85.0, "granary_ring": 15.0},
        tempo_posture={"early_raid": 80.0, "multi_front": 20.0},
    )


def _fp_fortress() -> StrategyFingerprint:
    return StrategyFingerprint.from_counts(
        units={"siege_breach": 55.0, "heavy_melee": 35.0, "ranged_dps": 10.0},
        economy_chains={"weapon_workshops": 55.0, "bread_chain": 30.0, "ale_inns": 15.0},
        fortification={"towers": 50.0, "full_enclosure": 50.0},
        tempo_posture={"turtle_scale": 65.0, "siege_push": 35.0},
    )


def _fp_empty_from_counts() -> StrategyFingerprint:
    return StrategyFingerprint.from_counts(
        units={},
        economy_chains={},
        fortification={},
        tempo_posture={},
    )


# ---------------------------------------------------------------------------
# 1. Astra P0.1 — Fingerprint Validation & Candidate-Bound Promotion Governance
# ---------------------------------------------------------------------------


def test_p01_validate_fingerprint_and_jsd_reject_empty_zero_negative_and_non_finite():
    fp_ok = _fp_raider()
    fp_peer = _fp_fortress()
    res_ok = validate_fingerprint(fp_ok)
    assert res_ok.valid is True
    assert bool(res_ok) is True
    assert res_ok.reasons == ()
    assert res_ok.total_observed_mass == pytest.approx(4.0)

    # Empty from_counts ({} / all zeros) puts 1.0 in synthetic none-slot -> MUST be rejected!
    fp_empty = _fp_empty_from_counts()
    res_empty = validate_fingerprint(fp_empty)
    assert res_empty.valid is False
    assert "empty_fingerprint_no_evidence" in res_empty.reasons
    assert any(r.startswith("empty_evidence_track:") for r in res_empty.reasons)
    with pytest.raises(ValueError, match="Invalid StrategyFingerprint"):
        composite_jsd(fp_empty, fp_peer)
    with pytest.raises(ValueError, match="Invalid StrategyFingerprint"):
        jsd_matrix({"Cand": fp_empty, "Peer": fp_peer})

    # Clone bypass where 3 tracks match peer and 1 track is omitted ({}) MUST be rejected!
    fp_one_empty = StrategyFingerprint.from_counts(
        units={"siege_breach": 55.0, "heavy_melee": 35.0, "ranged_dps": 10.0},
        economy_chains={"weapon_workshops": 55.0, "bread_chain": 30.0, "ale_inns": 15.0},
        fortification={},
        tempo_posture={"turtle_scale": 65.0, "siege_push": 35.0},
    )
    res_one = validate_fingerprint(fp_one_empty)
    assert res_one.valid is False
    assert "empty_evidence_track:fortification" in res_one.reasons
    with pytest.raises(ValueError, match="empty_evidence_track:fortification"):
        composite_jsd(fp_one_empty, fp_peer)

    # All-zeros, empty tuples, NaN, Inf, negative, unnormalized, and non-StrategyFingerprint
    bad_fps: list[tuple[str, Any, str]] = [
        (
            "all_zero_vec",
            StrategyFingerprint((0.0,) * 7, (0.0,) * 7, (0.0,) * 7, (0.0,) * 7),
            "zero_mass_track",
        ),
        ("empty_tuples", StrategyFingerprint((), (), (), ()), "empty_track"),
        (
            "nan_entry",
            StrategyFingerprint(
                (float("nan"), 0.5, 0.5, 0.0, 0.0, 0.0, 0.0),
                fp_ok.economy_chains,
                fp_ok.fortification,
                fp_ok.tempo_posture,
            ),
            "non_finite_value",
        ),
        (
            "inf_entry",
            StrategyFingerprint(
                (float("inf"), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
                fp_ok.economy_chains,
                fp_ok.fortification,
                fp_ok.tempo_posture,
            ),
            "non_finite_value",
        ),
        (
            "negative_entry",
            StrategyFingerprint(
                (-0.2, 1.2, 0.0, 0.0, 0.0, 0.0, 0.0),
                fp_ok.economy_chains,
                fp_ok.fortification,
                fp_ok.tempo_posture,
            ),
            "negative_value",
        ),
        (
            "unnormalized",
            StrategyFingerprint(
                (2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
                fp_ok.economy_chains,
                fp_ok.fortification,
                fp_ok.tempo_posture,
            ),
            "unnormalized_track",
        ),
        ("raw_empty_dict", {}, "not_strategy_fingerprint"),
        ("none_val", None, "not_strategy_fingerprint"),
    ]
    for label, bad_fp, expected_tag in bad_fps:
        vres = validate_fingerprint(bad_fp)
        assert vres.valid is False, label
        assert any(expected_tag in r for r in vres.reasons), (label, vres.reasons)
        with pytest.raises(ValueError):
            composite_jsd(bad_fp, fp_peer)
        gate_dec = evaluate_inter_clone_gate(bad_fp, {"peer": [fp_peer]})
        assert gate_dec.rejected is True, label
        assert gate_dec.status == "INVALID_FINGERPRINT", label
        assert gate_dec.min_jsd == 0.0, label

    # Direct distribution helpers reject negative, NaN, Inf, and zero-mass vectors
    for bad_counts in ([float("nan"), 1.0], [float("inf"), 1.0], [-1.0, 2.0], [True, 1.0]):
        with pytest.raises(ValueError):
            normalize_distribution(bad_counts)
    with pytest.raises(ValueError):
        jsd_pair_bits((0.0, 0.0), (0.5, 0.5))
    with pytest.raises(ValueError):
        jsd_pair_bits((float("nan"), 1.0), (0.5, 0.5))


def test_p01_competitive_promotion_288_game_fixture_binds_candidate_and_rejects_bad_fingerprints():
    """On the strict 24-cell / 48-block / 288-game holdout fixture:
    - Valid diverse control promotes cleanly (`promoted=True`).
    - Omitting candidate (passing unrelated diverse pair) rejects (`missing_candidate_fingerprint`).
    - Empty candidate fingerprint (`from_counts({})`, all-zeros, raw `{}`) rejects (never JSD=1.0!).
    - Non-finite (`NaN`/`Inf`) and negative candidate fingerprints reject.
    - Empty/invalid peer fingerprint rejects.
    - Identical candidate fingerprint rejects.
    """
    from tests.test_ucp_series_and_league import _build_strict_24_cell_live_panel

    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    assert len(panel) == 288
    assert len({o.effective_parent_block_id for o in panel}) == 48

    fp_cand = _fp_raider()
    fp_other = _fp_fortress()

    # 1. Valid diverse 288-game / 48-block control passes cleanly!
    ok = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints={"Cand": fp_cand, "Other": fp_other},
        min_parent_blocks=40,
        min_blocks_per_cell=2,
        n_resamples=100,
        seed=42,
        expected_schedule=sched,
    )
    assert ok["promoted"] is True, ok["rejection_reasons"]
    assert ok["competitive_promoted"] is True
    assert ok["diversity_ok"] is True
    assert ok["candidate_fingerprint_ok"] is True
    assert ok["candidate_min_peer_jsd"] >= 0.14
    assert ok["fingerprint_validation_errors"] == {}

    # 2. Unrelated diverse pair while OMITTING candidate -> MUST REJECT!
    unrelated = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints={"UnrelatedA": fp_cand, "UnrelatedB": fp_other},
        min_parent_blocks=40,
        min_blocks_per_cell=2,
        n_resamples=40,
        seed=42,
        expected_schedule=sched,
    )
    assert unrelated["promoted"] is False
    assert unrelated["competitive_promoted"] is False
    assert unrelated["diversity_ok"] is False
    assert unrelated["candidate_fingerprint_ok"] is False
    assert unrelated["min_inter_personality_jsd"] == 0.0
    assert any("missing_candidate_fingerprint" in r for r in unrelated["rejection_reasons"])

    # 3. Empty candidate fingerprint ({} from_counts, all zeros, raw {}) -> MUST REJECT!
    for label, bad_cand_fp in (
        ("empty_from_counts", _fp_empty_from_counts()),
        ("all_zero_tracks", StrategyFingerprint((0.0,) * 7, (0.0,) * 7, (0.0,) * 7, (0.0,) * 7)),
        ("raw_empty_dict", {}),
        (
            "nan_candidate",
            StrategyFingerprint(
                (float("nan"), 0.5, 0.5, 0.0, 0.0, 0.0, 0.0),
                fp_cand.economy_chains,
                fp_cand.fortification,
                fp_cand.tempo_posture,
            ),
        ),
        (
            "inf_candidate",
            StrategyFingerprint(
                (float("inf"), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
                fp_cand.economy_chains,
                fp_cand.fortification,
                fp_cand.tempo_posture,
            ),
        ),
        (
            "negative_candidate",
            StrategyFingerprint(
                (-0.1, 1.1, 0.0, 0.0, 0.0, 0.0, 0.0),
                fp_cand.economy_chains,
                fp_cand.fortification,
                fp_cand.tempo_posture,
            ),
        ),
    ):
        v = evaluate_competitive_promotion(
            candidate_id="Cand",
            incumbent_id="Inc",
            holdout_outcomes=panel,
            champion_fingerprints={"Cand": bad_cand_fp, "Other": fp_other},
            min_parent_blocks=40,
            min_blocks_per_cell=2,
            n_resamples=40,
            seed=42,
            expected_schedule=sched,
        )
        assert v["promoted"] is False, label
        assert v["diversity_ok"] is False, label
        assert v["candidate_fingerprint_ok"] is False, label
        assert v["min_inter_personality_jsd"] == 0.0, label
        assert any("empty_or_invalid_fingerprint:Cand" in r for r in v["rejection_reasons"]), (
            label,
            v["rejection_reasons"],
        )

    # 4. Empty/invalid incumbent/peer fingerprint alongside valid candidate -> MUST REJECT!
    bad_peer = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints={"Cand": fp_cand, "Inc": _fp_empty_from_counts()},
        min_parent_blocks=40,
        min_blocks_per_cell=2,
        n_resamples=40,
        seed=42,
        expected_schedule=sched,
    )
    assert bad_peer["promoted"] is False
    assert bad_peer["diversity_ok"] is False
    assert bad_peer["min_inter_personality_jsd"] == 0.0
    assert any("empty_or_invalid_fingerprint:Inc" in r for r in bad_peer["rejection_reasons"])

    # 5. Identical candidate & peer -> MUST REJECT!
    clone = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints={"Cand": fp_cand, "Inc": fp_cand},
        min_parent_blocks=40,
        min_blocks_per_cell=2,
        n_resamples=40,
        seed=42,
        expected_schedule=sched,
    )
    assert clone["promoted"] is False
    assert clone["diversity_ok"] is False

    # 6. Mixed / truncated track length (`candidate.units[:-1]`, 6 elements vs canonical 7) ->
    #    MUST fail closed with structured rejection (`promoted=False`, zero uncaught `ValueError`)!
    truncated_cand = StrategyFingerprint(
        units=fp_cand.units[:-1],
        economy_chains=fp_cand.economy_chains,
        fortification=fp_cand.fortification,
        tempo_posture=fp_cand.tempo_posture,
    )
    vres_trunc = validate_fingerprint(truncated_cand)
    assert vres_trunc.valid is False
    assert any(r.startswith("invalid_track_length:units") for r in vres_trunc.reasons)
    gate_trunc = evaluate_inter_clone_gate(truncated_cand, {"Other": [fp_other]})
    assert gate_trunc.rejected is True and gate_trunc.status == "INVALID_FINGERPRINT"
    with pytest.raises(ValueError, match="invalid_track_length"):
        composite_jsd(truncated_cand, fp_other)

    mixed_promo = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints={"Cand": truncated_cand, "Other": fp_other},
        min_parent_blocks=40,
        min_blocks_per_cell=2,
        n_resamples=40,
        seed=42,
        expected_schedule=sched,
    )
    assert mixed_promo["promoted"] is False
    assert mixed_promo["competitive_promoted"] is False
    assert mixed_promo["diversity_ok"] is False
    assert mixed_promo["candidate_fingerprint_ok"] is False
    assert any("invalid_track_length" in r for r in mixed_promo["rejection_reasons"])
    assert clone["candidate_min_peer_jsd"] == 0.0


def test_p01_worker_runner_live_promotion_batch_enforces_candidate_fingerprint_binding():
    """Production wrapper `evaluate_live_promotion_batch` enforces the exact same candidate-bound
    fingerprint contract (promotes valid diverse control; rejects omitted/empty/NaN candidate)."""
    from tools.league.schedule import (
        BALANCES,
        GOLD_TIERS,
        generate_1v1_paired_swaps,
        generate_2v2_mirrored_blocks,
        generate_ffa4_three_order_latin_squares,
    )

    cand = "cand_v2"
    inc = "inc_v1"
    schedule = [
        *generate_1v1_paired_swaps(
            [(cand, inc)],
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
        ),
        *generate_2v2_mirrored_blocks(
            [((cand, "opp_a"), (inc, "opp_b"))],
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
        ),
        *generate_ffa4_three_order_latin_squares(
            [(cand, inc, "opp_a", "opp_b")],
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
        ),
    ]
    assert len(schedule) == 288

    def _ok_tick1(sp: Any) -> Tick1AssertionResult:
        return Tick1AssertionResult(
            ok=True,
            tick=1,
            errors=(),
            observed_gold={int(s.slot): int(sp.start_gold) for s in sp.seats},
            observed_corners={int(s.slot): int(s.corner) for s in sp.seats},
            provenance="live",
            map_name=sp.map_name,
            seed=sp.seed,
            ausgleich=getattr(sp, "ausgleich", 3),
            freeze_learning=getattr(sp, "freeze_learning", True),
            observed_human_entries={int(s.slot): 1 for s in sp.seats},
        )

    def _term_eye(sp: Any) -> dict[str, Any]:
        end_tick = 9000 + (sum((i + 1) * ord(ch) for i, ch in enumerate(str(sp.match_id))) % 4000)
        cand_teams = {int(s.team) for s in sp.seats if s.agent_id == cand}
        rows = []
        for idx, s in enumerate(sp.seats):
            if sp.mode == "2v2":
                won = int(s.team) in cand_teams
            else:
                won = s.agent_id == cand
            rows.append(
                {
                    "slot": int(s.slot),
                    "team": int(s.team),
                    "human_entry": 1,
                    "alive": 1 if won else 0,
                    "lord_hp": 150000 if won else 0,
                    "eliminated_tick": end_tick if won else 4000 + idx * 100,
                    "score": 10000 if won else 1000,
                }
            )
        return {
            "tick": end_tick,
            "map": sp.map_name,
            "seed": sp.seed,
            "game_over": 1,
            "attempt_uid": sp.attempt_id,
            "provenance": "live",
            "players": rows,
        }

    records = [(sp, _ok_tick1(sp), _term_eye(sp)) for sp in schedule]
    quality = {
        sp.match_id: {
            "provenance_audit_ok": True,
            "controller_ready": True,
            "seat_ownership_ok": True,
            "ai_entered": True,
            "look_count": 180,
            "p95_ticks_per_look": 70.0,
            "max_look_gap_ticks": 400,
            "max_blind_share": 0.05,
            "ai_errors": 0,
            "ucp_errors": 0,
            "halt_count": 0,
            "code_provenance": {"git_head": "b" * 40, "git_dirty": False, "code_hash": "b" * 40},
        }
        for sp in schedule
    }
    fp_c = _fp_raider()
    fp_i = _fp_fortress()

    # Valid control promotes
    outcomes, ok_dec = evaluate_live_promotion_batch(
        cand,
        inc,
        records,
        expected_schedule=schedule,
        champion_fingerprints={cand: fp_c, inc: fp_i},
        quality_by_match_id=quality,
        min_blocks_per_cell=2,
        n_resamples=40,
        seed=42,
    )
    assert ok_dec["promoted"] is True, ok_dec["rejection_reasons"]

    # Unrelated pair omitting candidate -> rejected
    _, omit_dec = evaluate_live_promotion_batch(
        cand,
        inc,
        records,
        expected_schedule=schedule,
        champion_fingerprints={"other_a": fp_c, "other_b": fp_i},
        quality_by_match_id=quality,
        min_blocks_per_cell=2,
        n_resamples=20,
        seed=42,
    )
    assert omit_dec["promoted"] is False
    assert omit_dec["diversity_ok"] is False
    assert any("missing_candidate_fingerprint" in r for r in omit_dec["rejection_reasons"])

    # Empty candidate fingerprint -> rejected
    _, empty_dec = evaluate_live_promotion_batch(
        cand,
        inc,
        records,
        expected_schedule=schedule,
        champion_fingerprints={cand: _fp_empty_from_counts(), inc: fp_i},
        quality_by_match_id=quality,
        min_blocks_per_cell=2,
        n_resamples=20,
        seed=42,
    )
    assert empty_dec["promoted"] is False
    assert empty_dec["diversity_ok"] is False
    assert any(f"empty_or_invalid_fingerprint:{cand}" in r for r in empty_dec["rejection_reasons"])

    # Legacy evaluate_stage2_promotion also enforces candidate binding & non-empty fingerprints
    cis = paired_block_bootstrap_ci(outcomes, n_resamples=40, seed=42, anchor_agent=inc)
    s2_omit = evaluate_stage2_promotion(
        candidate_id=cand,
        incumbent_id=inc,
        holdout_outcomes=outcomes,
        mle_cis=cis,
        champion_fingerprints={"other_a": fp_c, "other_b": fp_i},
        min_matches=40,
        simulated=False,
    )
    assert s2_omit["promoted"] is False
    assert s2_omit["diversity_ok"] is False
    assert any("missing_candidate_fingerprint" in r for r in s2_omit["rejection_reasons"])


# ---------------------------------------------------------------------------
# 2. Astra P1.3 — Flour Delivery Triple Parity, Strict Bools & Profile Integer Parity
# ---------------------------------------------------------------------------


def test_p13_flour_delivery_triple_parity_and_toolkit_strict_booleans():
    tf, tb = _load_toolkit()
    if not ASCENSION_JSON.is_file():
        pytest.skip(f"Ascension JSON missing at {ASCENSION_JSON}")
    asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
    u_asc = from_rebalancer_file(str(ASCENSION_JSON), name="ascension_1.2.0")
    t_asc = tb.apply_rebalancer_overlay(tb.VANILLA, asc_cfg, name="ascension_1.2.0", strict=True)

    # Exact Unified == Toolkit Python parity across Wheat, Flour, Bread at Fear -5..+5
    for u_rules, t_rules in ((VANILLA, tb.VANILLA), (u_asc, t_asc)):
        for ware in (RT_WHEAT, RT_FLOUR, RT_BREAD):
            for fear in (-5, -3, 0, 5):
                for sk in (True, False):
                    u_val = shc_physics.effective_delivery(
                        u_rules, ware, fear_level=fear, skirmish=sk
                    )
                    t_val = tb.effective_delivery(t_rules, ware, fear_level=fear, skirmish=sk)
                    assert t_val == pytest.approx(u_val), (u_rules.name, ware, fear, sk)
                    if ware == RT_FLOUR:
                        assert u_val == 1.0 and t_val == 1.0

    # Strict boolean parsing in Toolkit Python rejects string "false" / "true" / ints / None
    for bad in ("false", "true", 0, 1, None):
        with pytest.raises((ValueError, TypeError)):
            tb.apply_rebalancer_overlay(
                tb.VANILLA, {"siege": {"enable_half_siege_ammo": bad}}, strict=True
            )
        with pytest.raises((ValueError, TypeError)):
            tb.apply_rebalancer_overlay(
                tb.VANILLA, {"resources": {"Stone": {"skirmishBonus": bad}}}, strict=True
            )
        with pytest.raises((ValueError, TypeError)):
            tb.apply_rebalancer_overlay(tb.VANILLA, {"enable_iron_double_pickup": bad}, strict=True)

    # Verify Toolkit JS matches Python bit-for-bit when Node is present
    mjs = TOOLKIT_ROOT / "js" / "openshc-balance.mjs"
    facts_mjs = TOOLKIT_ROOT / "js" / "openshc-facts.mjs"
    if mjs.is_file() and shutil.which("node"):
        node_code = f"""
import fs from "node:fs";
import assert from "node:assert/strict";
import {{ ResourceType as RT }} from {json.dumps(facts_mjs.as_uri())};
import {{ VANILLA, applyRebalancerOverlay, effectiveDelivery }} from {json.dumps(mjs.as_uri())};

const asc = applyRebalancerOverlay(
  VANILLA,
  JSON.parse(fs.readFileSync({json.dumps(str(ASCENSION_JSON))}, "utf8")),
  "ascension_1.2.0",
  {{ strict: true }},
);
assert.equal(effectiveDelivery(VANILLA, RT.RT_FLOUR, -5, true), 1);
assert.equal(effectiveDelivery(asc, RT.RT_FLOUR, -5, true), 1);
assert.equal(effectiveDelivery(VANILLA, RT.RT_WHEAT, -5, true), 3);
assert.equal(effectiveDelivery(VANILLA, RT.RT_BREAD, -5, true), 12);
assert.throws(
  () => applyRebalancerOverlay(VANILLA, {{ siege: {{ enable_half_siege_ammo: "false" }} }}, "bad", {{ strict: true }}),
  TypeError,
);
console.log("WAVE13_UNIFIED_TOOLKIT_JS_OK");
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_code],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "WAVE13_UNIFIED_TOOLKIT_JS_OK" in proc.stdout


def test_p13_profile_integer_parity_with_ai_pack_v2_schema():
    """`ai/mind/profile.py` matches JSON Schema Draft 2020-12 integer semantics:
    accepts integral floats (`300.0`, `2.0`, `-5.0`) normalized to Python `int`, while rejecting
    fractional floats (`300.5`), booleans (`True`/`False`), strings, and non-finite `NaN`/`Inf`."""
    base_raw = load_all_personalities()["eco_boomer"].to_dict()

    # 1. Integral floats on integer schema fields MUST pass and coerce cleanly to `int`
    integral_raw = copy.deepcopy(base_raw)
    integral_raw["schema_version"] = 2.0
    integral_raw["portfolio"]["min_phase_dwell_ticks"] = 300.0
    integral_raw["economy"]["growth_horizon_ticks"] = 2400.0
    integral_raw["economy"]["payback_max_months"] = 12.0
    integral_raw["economy"]["food_reserve_units"] = 40.0
    integral_raw["economy"]["fear_factor_eco_target"] = -5.0
    integral_raw["economy"]["fear_factor_combat_target"] = 0.0
    integral_raw["economy"]["pop_buffer"] = 70.0
    integral_raw["military"]["spare_peasant_raid_floor"] = 12.0
    integral_raw["castle"]["enclose_perimeter_max_tiles"] = 180.0

    pack = validate_pack(integral_raw)
    assert type(pack.portfolio.min_phase_dwell_ticks) is int
    assert pack.portfolio.min_phase_dwell_ticks == 300
    assert type(pack.economy.growth_horizon_ticks) is int
    assert pack.economy.growth_horizon_ticks == 2400
    assert type(pack.economy.fear_factor_eco_target) is int
    assert pack.economy.fear_factor_eco_target == -5
    assert type(pack.military.spare_peasant_raid_floor) is int
    assert pack.military.spare_peasant_raid_floor == 12
    assert type(pack.castle.enclose_perimeter_max_tiles) is int
    assert pack.castle.enclose_perimeter_max_tiles == 180

    # Cross-check directly against jsonschema Draft202012Validator when available
    try:
        import jsonschema  # type: ignore[import-not-found]
    except ImportError:
        jsonschema = None
    if jsonschema is not None and AI_PACK_SCHEMA_PATH.is_file():
        schema = json.loads(AI_PACK_SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        assert list(validator.iter_errors(integral_raw)) == []

    # 2. Fractional floats, booleans, strings, NaN, Inf MUST be rejected!
    for bad_int in (300.5, True, False, "300", float("nan"), float("inf"), float("-inf")):
        bad = copy.deepcopy(base_raw)
        bad["portfolio"]["min_phase_dwell_ticks"] = bad_int
        with pytest.raises(PackValidationError):
            validate_pack(bad)
        if (
            jsonschema is not None
            and AI_PACK_SCHEMA_PATH.is_file()
            and not (
                isinstance(bad_int, float) and (bad_int != bad_int or abs(bad_int) == float("inf"))
            )
        ):
            assert list(validator.iter_errors(bad)) != []

    for bad_sv in (2.5, True, float("nan"), "2"):
        bad = copy.deepcopy(base_raw)
        bad["schema_version"] = bad_sv
        with pytest.raises(PackValidationError):
            validate_pack(bad)

    for bad_num in (float("nan"), float("inf"), float("-inf"), True, False):
        bad = copy.deepcopy(base_raw)
        bad["portfolio"]["switch_hysteresis"] = bad_num
        with pytest.raises(PackValidationError):
            validate_pack(bad)


# ---------------------------------------------------------------------------
# 3. Astra P2 — Unified Bootstrap/Report Populations, Draw Pairs & Pure `look_metrics.py`
# ---------------------------------------------------------------------------


def test_p2_legacy_bootstrap_and_report_share_exact_eligible_population():
    """`filter_complete_blocks`, `paired_block_bootstrap_ci`, `fit_mode_separated_mle_cis`,
    and `report.py` (`_agent_win_stats` / `generate_league_report`) reject duplicate match IDs,
    mixed-mode blocks, and crashed/incomplete blocks identically."""

    def _m(
        mid: str,
        bid: str,
        mode: str,
        teams: tuple[tuple[str, ...], ...],
        ranks: tuple[int, ...],
        status: str = "completed",
    ) -> MatchOutcome:
        return MatchOutcome(
            match_id=mid,
            block_id=bid,
            mode=mode,
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=teams,
            ranks=ranks,
            duration_ticks=20000,
            status=status,
        )

    # Clean 1v1 block: A and Wolf-Vanilla split 1-1 (50% WR, 1500.0 Elo)
    clean_blk = [
        _m("clean_0", "blk_clean", "1v1", (("A",), (DEFAULT_ANCHOR_AGENT,)), (1, 2)),
        _m("clean_1", "blk_clean", "1v1", ((DEFAULT_ANCHOR_AGENT,), ("A",)), (1, 2)),
    ]
    # Duplicate match_id block: same match_id repeated twice (A wins both!) -> MUST be rejected!
    dup_blk = [
        _m("dup_id", "blk_dup", "1v1", (("A",), (DEFAULT_ANCHOR_AGENT,)), (1, 2)),
        _m("dup_id", "blk_dup", "1v1", ((DEFAULT_ANCHOR_AGENT,), ("A",)), (2, 1)),
    ]
    # Mixed-mode block: 1v1 + 2v2 sharing block_id (A wins both!) -> MUST be rejected even with mode_filter="1v1"!
    mixed_blk = [
        _m("mix_0", "blk_mixed", "1v1", (("A",), (DEFAULT_ANCHOR_AGENT,)), (1, 2)),
        _m("mix_1", "blk_mixed", "2v2", (("A", "Ally"), (DEFAULT_ANCHOR_AGENT, "Opp")), (1, 2)),
    ]
    # Crashed block: surviving partner has A winning -> ENTIRE block MUST be excluded!
    crashed_blk = [
        _m("cr_0", "blk_crash", "1v1", (("A",), (DEFAULT_ANCHOR_AGENT,)), (1, 2)),
        _m("cr_1", "blk_crash", "1v1", ((DEFAULT_ANCHOR_AGENT,), ("A",)), (2, 1), status="crash"),
    ]
    # Incomplete orphan 1v1 match: A wins -> MUST be excluded!
    orphan_blk = [
        _m("orph_0", "blk_orphan", "1v1", (("A",), (DEFAULT_ANCHOR_AGENT,)), (1, 2)),
    ]

    all_outcomes = [*clean_blk, *dup_blk, *mixed_blk, *crashed_blk, *orphan_blk]

    # 1. filter_complete_blocks keeps ONLY blk_clean (2 matches), both overall and mode_filter="1v1"
    comp_all, excl_all = filter_complete_blocks(all_outcomes)
    assert list(comp_all.keys()) == ["blk_clean"]
    assert excl_all == 4

    comp_1v1, _ = filter_complete_blocks(all_outcomes, mode_filter="1v1")
    assert list(comp_1v1.keys()) == ["blk_clean"]

    # 2. paired_block_bootstrap_ci & fit_mode_separated_mle_cis see ONLY blk_clean -> 1500.0 Elo
    cis = paired_block_bootstrap_ci(all_outcomes, n_resamples=100, seed=7)
    assert cis["A"].n_blocks == 1
    assert cis["A"].point_elo == pytest.approx(1500.0, abs=1e-6)
    by_mode = fit_mode_separated_mle_cis(all_outcomes, n_resamples=50, seed=7)
    assert by_mode["1v1"]["A"].n_blocks == 1
    assert by_mode["1v1"]["A"].point_elo == pytest.approx(1500.0, abs=1e-6)
    assert by_mode["2v2"] == {}

    # 3. report.py evaluates the EXACT SAME 2-match population (A has 2 matches, 50.0% WR, NOT 5 wins!)
    win_stats = _agent_win_stats(all_outcomes)
    assert win_stats["A"]["matches"] == 2
    assert win_stats["A"]["score"] == pytest.approx(1.0)
    mm = MultiModeRatings()
    mm.ingest([o for blk in comp_all.values() for o in blk])
    md = generate_league_report(
        outcomes=all_outcomes,
        mle_cis=cis,
        multi_mode=mm,
        fingerprints={"A": _fp_raider(), DEFAULT_ANCHOR_AGENT: _fp_fortress()},
        mode_mle_cis=by_mode,
        simulated=False,
    )
    assert "`A` | 1500.0" in md
    assert "50.0%" in md
    assert "2` eligible complete-block matches" in md


def test_p2_metadata_free_draw_and_stalemate_pairs_report_accurately_not_crashes():
    """Metadata-free draw/stalemate pairs MUST report draw_rate=1.0 and 0 crashes (never 0% draw
    rate and 2 crashes!) in both `live_batch.compute_governed_ratings` and `report.py`."""
    draw_pair = [
        MatchOutcome(
            match_id="d0",
            block_id="blk_draw",
            mode="1v1",
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=(("Alpha",), (DEFAULT_ANCHOR_AGENT,)),
            ranks=(1, 1),
            duration_ticks=24000,
            status="draw",
        ),
        MatchOutcome(
            match_id="d1",
            block_id="blk_draw",
            mode="1v1",
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=((DEFAULT_ANCHOR_AGENT,), ("Alpha",)),
            ranks=(1, 1),
            duration_ticks=24000,
            status="draw",
        ),
    ]

    gov_draw = live_batch.compute_governed_ratings(
        draw_pair,
        require_strict_governance=False,
        n_resamples=60,
        seed=42,
    )
    assert gov_draw["complete_blocks"] == 1
    assert gov_draw["complete_matches"] == 2
    assert gov_draw["draw_rate"] == pytest.approx(1.0)
    assert gov_draw["completed_rate"] == pytest.approx(0.0)
    assert gov_draw["termination_counts"] == {"draw": 2}
    assert gov_draw["termination_counts"].get("crash", 0) == 0
    assert gov_draw["ratings"]["Alpha"]["rating"] == pytest.approx(1500.0, abs=1e-6)

    # Stalemate metadata-free pair also reports 100% draw rate and 0 crashes!
    stale_pair = [
        MatchOutcome(**{**o.__dict__, "match_id": f"s{i}", "status": "stalemate"})
        for i, o in enumerate(draw_pair)
    ]
    gov_stale = live_batch.compute_governed_ratings(
        stale_pair,
        require_strict_governance=False,
        n_resamples=60,
        seed=42,
    )
    assert gov_stale["draw_rate"] == pytest.approx(1.0)
    assert gov_stale["completed_rate"] == pytest.approx(0.0)
    assert gov_stale["termination_counts"] == {"stalemate": 2}
    assert gov_stale["termination_counts"].get("crash", 0) == 0

    # Report renders Draw (valid) | 2 | 100.0% and Crash (excluded) | 0 | 0.0%
    cis = paired_block_bootstrap_ci(draw_pair, n_resamples=60, seed=42)
    mm = MultiModeRatings()
    mm.ingest(draw_pair)
    md = generate_league_report(
        outcomes=draw_pair,
        mle_cis=cis,
        multi_mode=mm,
        fingerprints={"Alpha": _fp_raider(), DEFAULT_ANCHOR_AGENT: _fp_fortress()},
        simulated=False,
    )
    assert "| Draw (valid) | 2 | 100.0% |" in md
    assert "| Crash (excluded) | 0 | 0.0% |" in md
    assert "50.0%" in md


def test_p2_pure_look_metrics_extraction_isolation_and_golden_equivalence():
    """`tools/league/look_metrics.py` is 100% pure stdlib (no live_batch/ctypes/subprocess)
    and matches `live_batch` & `worker_runner` wrappers bit-for-bit across golden fixtures."""
    lm_path = REPO_ROOT / "tools" / "league" / "look_metrics.py"
    tree = ast.parse(lm_path.read_text(encoding="utf-8"), filename=str(lm_path))
    imported_modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.add(node.module.split(".")[0])
    assert imported_modules <= {"__future__", "math", "collections", "typing"}, imported_modules

    # 1. Verify standalone file execution in an isolated fresh Python subprocess
    probe = (
        "import importlib.util, sys; "
        f"spec = importlib.util.spec_from_file_location('look_metrics_pure', {str(lm_path)!r}); "
        "mod = importlib.util.module_from_spec(spec); "
        "spec.loader.exec_module(mod); "
        "assert 'tools.league.live_batch' not in sys.modules; "
        "assert 'tools.league.worker_runner' not in sys.modules; "
        "assert 'subprocess' not in sys.modules; "
        "assert 'ctypes' not in sys.modules; "
        "assert mod.percentile_p95([10, 20, 30]) == 30.0; "
        "print('PURE_LOOK_METRICS_OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "PURE_LOOK_METRICS_OK" in proc.stdout

    # 2. Re-export identity & golden equivalence across edge cases
    assert live_batch.percentile_p95 is look_metrics.percentile_p95
    assert worker_runner.percentile_p95 is look_metrics.percentile_p95

    for vals, expected_p95 in (
        ([], 0.0),
        ([42.0], 42.0),
        ([10, 20, 30, 40, 50, 60, 70, 80, 90, 100], 100.0),
        ([50] * 19 + [300], 50.0),
    ):
        assert look_metrics.percentile_p95(vals) == expected_p95
        assert live_batch.percentile_p95(vals) == expected_p95
        assert worker_runner.percentile_p95(vals) == expected_p95

    fixtures: list[dict[str, Any]] = [
        # Normal 2-seat steady cadence
        {
            "seats": [1, 2],
            "activity_ticks_by_slot": {
                1: [1, 50, 100, 150, 200, 250, 300],
                2: [1, 60, 120, 180, 240, 300],
            },
            "final_tick": 300,
            "elimination_ticks": None,
            "max_p95_ticks": 150.0,
        },
        # Eliminated seat with post-elimination ghost ticks clipped cleanly
        {
            "seats": [1, 2, 3, 4],
            "activity_ticks_by_slot": {
                1: [1, 100, 200, 300, 400, 500, 900, 1500, 2000],  # eliminated at 500
                2: [1, 80, 160, 240, 320, 1200, 1800, 2000],  # big blind gap
                3: [1, 100, 200, 300, 400, 500, 600, 800, 1000, 1200, 1400, 1600, 1800, 2000],
                4: [1, 120, 240, 360, 480, 600, 720, 840, 960, 1080, 1200, 1400, 1600, 2000],
            },
            "final_tick": 2000,
            "elimination_ticks": {1: 500},
            "max_p95_ticks": 150.0,
        },
        # Seat with <2 looks and empty seats
        {
            "seats": [1, 2],
            "activity_ticks_by_slot": {1: [10], 2: []},
            "final_tick": 500,
            "elimination_ticks": None,
            "max_p95_ticks": 150.0,
        },
        # Empty seat list
        {
            "seats": [],
            "activity_ticks_by_slot": {},
            "final_tick": 1000,
            "elimination_ticks": None,
            "max_p95_ticks": 150.0,
        },
    ]
    for fx in fixtures:
        direct = look_metrics.compute_per_seat_look_metrics(
            fx["seats"],
            fx["activity_ticks_by_slot"],
            final_tick=fx["final_tick"],
            elimination_ticks=fx["elimination_ticks"],
            max_p95_ticks=fx["max_p95_ticks"],
        )
        wrapped = live_batch.compute_per_seat_look_metrics(
            fx["seats"],
            fx["activity_ticks_by_slot"],
            final_tick=fx["final_tick"],
            elimination_ticks=fx["elimination_ticks"],
            max_p95_ticks=fx["max_p95_ticks"],
        )
        assert direct == wrapped
    # Explicitly verify ghost-tick clipping on fixture[1] seat 1
    clipped = look_metrics.compute_per_seat_look_metrics(
        fixtures[1]["seats"],
        fixtures[1]["activity_ticks_by_slot"],
        final_tick=fixtures[1]["final_tick"],
        elimination_ticks=fixtures[1]["elimination_ticks"],
        max_p95_ticks=fixtures[1]["max_p95_ticks"],
    )
    assert clipped["per_seat_looks"]["1"] == 6
    assert clipped["per_seat_max_gap"]["1"] == 100
    assert clipped["per_seat_blind_share"]["1"] == 0.0
