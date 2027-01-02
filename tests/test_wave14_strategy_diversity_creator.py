"""Wave 14C comprehensive regression suite:

1. Astra P0.2 — League Diversity Gate clone bypass (exact 288-game / 24-cell probe,
   99.9999% none sparse clone rejection, 50% none normalized-behavior JSD=0.0 rejection,
   legitimate diverse controls promotion, malformed int/str IDs & 10**400 overflow handling).
2. Astra P1 + Opus PR #6 — Canonical offline Ascension 1.2.0 preset (`e20b0f382b0a7742`),
   clean-checkout portability without sibling `Hillclimb-Ascension` / `Hillclimb-Vanilla`,
   and plain-English `docs/CREATOR.md`.
3. Opus Wave 14 #1 — Unified live-stats combat+fortification win estimate, smooth
   arrival-time home-risk curve (zero 85-vs-86 cliff), and bounded late-game escalation.
4. Opus Wave 14 #2 — Decoupled raid permission (`allow_raid`) from full-assault veto
   (Mind -> Council -> Riders wiring + safety vetoes).
5. Opus Wave 14 #3 — Live-range siege-camp alarm (~91t Vanilla / ~74t Ascension) across
   Mind (`anti_siege_sortie` + recall), `army.siege_camp_bands`, `Council._sortie`, and `army.needs`.
6. Opus Wave 14 #5 — Distance + Lord-HP + hysteresis target selection & active-ally
   weighting in 2v2 (`MindEngine` + `diplomacy`).
7. Opus Wave 14 #6 — Deposit-aware openings (Quarries+Oxen, Iron Mines, Pitch Rigs) and
   productive 10k gold spending while preserving safe military reserves (`growth` + `economy` + `run`).
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from ai import corpus, facts
from ai.brain import army, diplomacy, economy, growth
from ai.mind.decision import (
    DecisionContext,
    MindEngine,
    arrival_time_risk_weight,
    estimate_combat_win_prob,
    live_siege_alarm_radius,
)
from ai.mind.profile import load_pack
from ai.observe.seat_view import build_seat_view
from tests.test_wave11_league_governance_creator_toolkit import _build_clean_24_cell_panel
from tools import creator
from tools.league import diversity, hillclimb

verify_install_mod = importlib.import_module("tools.league.verify_install")

ROOT = Path(__file__).resolve().parent.parent
PERSONALITIES = ROOT / "ai" / "personalities"
ALL_PACK_NAMES = ("assassin_raider", "eco_boomer", "quartermaster", "siege_fortress", "sovereign")


@pytest.fixture(scope="module")
def vanilla_rules():
    return corpus.VANILLA


@pytest.fixture(scope="module")
def ascension_rules():
    return corpus.load_canonical_ascension_rules()


def _rules_pair(vanilla_rules, ascension_rules):
    return [("vanilla_141", vanilla_rules), ("ascension_120", ascension_rules)]


def _unit_hp(rules, unit_type: int) -> int:
    hp_map = getattr(rules, "unit_health", None) or {}
    val = hp_map.get(unit_type)
    if val is not None and int(val) > 0:
        return int(val)
    return int(facts.HEALTH.get(unit_type, 10000))


def _make_seat_view(
    *,
    own_units: list[tuple[int, int, int, int]],
    enemies_spec: dict[int, tuple[tuple[int, int], int, list[tuple[int, int, int, int]]]],
    allies_spec: dict[int, tuple[tuple[int, int], int, list[tuple[int, int, int, int, bool]]]]
    | None = None,
    enemy_lords_hp: dict[int, int] | None = None,
    enemy_buildings: dict[int, dict[int, int]] | None = None,
    home_pos: tuple[int, int] = (80, 200),
    gold: int = 2500,
    wood: int = 150,
    stone: int = 80,
    pop: int = 60,
    housing: int = 72,
    popularity: int = 6500,
    idle_peasants: int = 10,
    tick: int = 5000,
    own_team: int = 0,
):
    """Build a strict L0 `SeatView` supporting enemies, allies, buildings, workers, and Lord HP."""
    lord_max = facts.HEALTH[facts.LORD]
    enemy_lords_hp = enemy_lords_hp or {}
    enemy_buildings = enemy_buildings or {}
    allies_spec = allies_spec or {}

    goods_me = [0] * 25
    goods_me[1] = wood
    goods_me[3] = stone
    goods_me[13] = 80
    goods_me[14] = gold

    players = [
        {
            "slot": 1,
            "team": own_team,
            "goods": goods_me,
            "popularity": popularity,
            "population": pop,
            "housing": housing,
            "peasants": idle_peasants,
            "alive": True,
        }
    ]
    keeps: dict[int, tuple[int, int]] = {1: home_pos}
    raw_units = [
        {
            "nr": 1,
            "owner": 1,
            "type": facts.LORD,
            "x": home_pos[0],
            "y": home_pos[1],
            "health": lord_max,
            "state": 0,
        }
    ]
    nr = 10
    for ut, x, y, hp in own_units:
        raw_units.append(
            {"nr": nr, "owner": 1, "type": ut, "x": x, "y": y, "health": hp, "state": 0}
        )
        nr += 1

    buildings_table: dict[str, int] = {}
    for eslot, (ek, eteam, eunits) in sorted(enemies_spec.items()):
        keeps[eslot] = ek
        players.append(
            {
                "slot": eslot,
                "team": eteam,
                "goods": [0] * 25,
                "popularity": 5000,
                "population": 50,
                "housing": 60,
                "peasants": 0,
                "alive": True,
            }
        )
        elhp = int(enemy_lords_hp.get(eslot, lord_max))
        raw_units.append(
            {
                "nr": nr,
                "owner": eslot,
                "type": facts.LORD,
                "x": ek[0],
                "y": ek[1],
                "health": elhp,
                "state": 0,
            }
        )
        nr += 1
        for ut, x, y, hp in eunits:
            raw_units.append(
                {"nr": nr, "owner": eslot, "type": ut, "x": x, "y": y, "health": hp, "state": 0}
            )
            nr += 1
        for bt, cnt in (enemy_buildings.get(eslot) or {}).items():
            buildings_table[f"{eslot}:{bt}"] = int(cnt)

    for aslot, (ak, ateam, aunits) in sorted(allies_spec.items()):
        keeps[aslot] = ak
        players.append(
            {
                "slot": aslot,
                "team": ateam,
                "goods": [0] * 25,
                "popularity": 6000,
                "population": 50,
                "housing": 60,
                "peasants": 0,
                "alive": True,
            }
        )
        raw_units.append(
            {
                "nr": nr,
                "owner": aslot,
                "type": facts.LORD,
                "x": ak[0],
                "y": ak[1],
                "health": lord_max,
                "state": 0,
            }
        )
        nr += 1
        for ut, x, y, hp, fighting in aunits:
            raw_units.append(
                {
                    "nr": nr,
                    "owner": aslot,
                    "type": ut,
                    "x": x,
                    "y": y,
                    "health": hp,
                    "state": 106 if fighting else 0,
                    "fights": 999 if fighting else None,
                }
            )
            nr += 1

    view = {"tick": tick, "players": players, "buildings": buildings_table}
    return build_seat_view(view, raw_units, keeps, 1, load_epoch=1)


# =============================================================================
# 1. Astra P0.2 — League Diversity Gate Clone Bypass & Malformed Input Hardening
# =============================================================================


def _make_24_cell_eval_summary(
    *,
    win_rate: float = 0.72,
    mean_duration_ticks: float = 9500.0,
    total_games: int = 288,
) -> dict:
    """Build a valid 24-cell / 288-game (12 games per cell) evaluation summary."""
    cells = []
    for idx in range(24):
        cells.append(
            {
                "cell_id": f"cell_{idx:02d}",
                "games": 12,
                "wins": int(round(12 * win_rate)),
                "win_rate": win_rate,
                "mean_duration_ticks": mean_duration_ticks,
            }
        )
    return {
        "total_games": total_games,
        "overall_win_rate": win_rate,
        "mean_duration_ticks": mean_duration_ticks,
        "cells": cells,
    }


def _make_dense_fp(
    unit_weights: dict[str, float],
    eco_weights: dict[str, float],
    fort_weights: dict[str, float],
    tempo_weights: dict[str, float],
    *,
    none_padding: float = 0.0,
) -> diversity.StrategyFingerprint:
    """Build a valid 4-track `StrategyFingerprint` with optional synthetic trailing `none` mass."""
    obs_scale = max(0.0, 1.0 - float(none_padding))

    def _track(keys: tuple[str, ...], weights: dict[str, float]) -> tuple[float, ...]:
        raw = [max(0.0, float(weights.get(k, 0.0))) for k in keys]
        tot = sum(raw)
        if tot > 0.0:
            obs = [v / tot * obs_scale for v in raw]
        else:
            obs = [0.0 for _ in keys]
        return tuple(obs + [float(none_padding)])

    return diversity.StrategyFingerprint(
        units=_track(diversity.UNIT_TRACK_KEYS, unit_weights),
        economy_chains=_track(diversity.ECO_TRACK_KEYS, eco_weights),
        fortification=_track(diversity.FORT_TRACK_KEYS, fort_weights),
        tempo_posture=_track(diversity.TEMPO_TRACK_KEYS, tempo_weights),
    )


def test_astra_p02_diversity_gate_blocks_99_9999_none_clone_and_50pct_none_clone():
    """Astra's exact 288-game 24-cell probe:
    - Identical raider clone padded with 99.9999% synthetic `none` (`observed_mass=0.000004`)
      MUST be rejected (`insufficient_observed_mass:<track>`, `promoted=False`).
    - Identical raider clone padded with 50% `none` (valid coverage >= 0.25) MUST score
      normalized-behavior `composite_jsd == 0.0` and fail the inter-clone gate!
    - Legitimate diverse controls (raider vs fortress vs eco-boomer) MUST STILL promote!"""
    clean_panel, clean_sched = _build_clean_24_cell_panel(blocks_per_cell=2)
    assert len(clean_panel) >= 144  # full 24-cell competitive panel

    raider_fp = _make_dense_fp(
        {
            diversity.UNIT_TRACK_KEYS[0]: 0.55,
            diversity.UNIT_TRACK_KEYS[1]: 0.35,
            diversity.UNIT_TRACK_KEYS[2]: 0.10,
        },
        {diversity.ECO_TRACK_KEYS[0]: 0.80, diversity.ECO_TRACK_KEYS[1]: 0.20},
        {diversity.FORT_TRACK_KEYS[0]: 0.85, diversity.FORT_TRACK_KEYS[1]: 0.15},
        {diversity.TEMPO_TRACK_KEYS[0]: 0.70, diversity.TEMPO_TRACK_KEYS[1]: 0.30},
    )
    fortress_fp = _make_dense_fp(
        {
            diversity.UNIT_TRACK_KEYS[3]: 0.40,
            diversity.UNIT_TRACK_KEYS[4]: 0.35,
            diversity.UNIT_TRACK_KEYS[-1]: 0.25,
        },
        {diversity.ECO_TRACK_KEYS[2]: 0.65, diversity.ECO_TRACK_KEYS[-1]: 0.35},
        {diversity.FORT_TRACK_KEYS[-1]: 0.60, diversity.FORT_TRACK_KEYS[-2]: 0.40},
        {diversity.TEMPO_TRACK_KEYS[-1]: 0.75, diversity.TEMPO_TRACK_KEYS[-2]: 0.25},
    )
    boomer_fp = _make_dense_fp(
        {
            diversity.UNIT_TRACK_KEYS[2]: 0.50,
            diversity.UNIT_TRACK_KEYS[5]: 0.30,
            diversity.UNIT_TRACK_KEYS[-2]: 0.20,
        },
        {diversity.ECO_TRACK_KEYS[1]: 0.50, diversity.ECO_TRACK_KEYS[-2]: 0.50},
        {diversity.FORT_TRACK_KEYS[1]: 0.60, diversity.FORT_TRACK_KEYS[2]: 0.40},
        {diversity.TEMPO_TRACK_KEYS[1]: 0.65, diversity.TEMPO_TRACK_KEYS[2]: 0.35},
    )

    # 1. Sparse 99.9999% `none` clone (`observed_mass = 0.000004`)
    sparse_clone_fp = _make_dense_fp(
        {
            diversity.UNIT_TRACK_KEYS[0]: 0.55,
            diversity.UNIT_TRACK_KEYS[1]: 0.35,
            diversity.UNIT_TRACK_KEYS[2]: 0.10,
        },
        {diversity.ECO_TRACK_KEYS[0]: 0.80, diversity.ECO_TRACK_KEYS[1]: 0.20},
        {diversity.FORT_TRACK_KEYS[0]: 0.85, diversity.FORT_TRACK_KEYS[1]: 0.15},
        {diversity.TEMPO_TRACK_KEYS[0]: 0.70, diversity.TEMPO_TRACK_KEYS[1]: 0.30},
        none_padding=0.999996,
    )
    res_sparse = diversity.validate_fingerprint(sparse_clone_fp)
    assert res_sparse.valid is False
    assert any(r.startswith("insufficient_observed_mass:") for r in res_sparse.reasons)

    # Promotion gate MUST reject the 99.9999% `none` clone even on a dominant 24-cell run!
    gate_sparse = hillclimb.evaluate_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=clean_panel,
        champion_fingerprints={"Inc": raider_fp, "Cand": sparse_clone_fp},
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert gate_sparse["promoted"] is False
    assert gate_sparse["diversity_ok"] is False

    # 2. Same raider behavior padded with 50% `none` (passes coverage, but IDENTICAL observed behavior!)
    half_none_clone_fp = _make_dense_fp(
        {
            diversity.UNIT_TRACK_KEYS[0]: 0.55,
            diversity.UNIT_TRACK_KEYS[1]: 0.35,
            diversity.UNIT_TRACK_KEYS[2]: 0.10,
        },
        {diversity.ECO_TRACK_KEYS[0]: 0.80, diversity.ECO_TRACK_KEYS[1]: 0.20},
        {diversity.FORT_TRACK_KEYS[0]: 0.85, diversity.FORT_TRACK_KEYS[1]: 0.15},
        {diversity.TEMPO_TRACK_KEYS[0]: 0.70, diversity.TEMPO_TRACK_KEYS[1]: 0.30},
        none_padding=0.50,
    )
    res_half = diversity.validate_fingerprint(half_none_clone_fp)
    assert res_half.valid is True, res_half.reasons
    assert diversity.composite_jsd(raider_fp, half_none_clone_fp).composite == pytest.approx(
        0.0, abs=1e-9
    )

    gate_half = diversity.evaluate_inter_clone_gate(half_none_clone_fp, {"Inc": [raider_fp]})
    assert gate_half.status == "HARD_REJECT"
    assert gate_half.min_jsd == pytest.approx(0.0, abs=1e-9)

    promo_half = hillclimb.evaluate_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=clean_panel,
        champion_fingerprints={"Inc": raider_fp, "Cand": half_none_clone_fp},
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert promo_half["promoted"] is False
    assert promo_half["diversity_ok"] is False

    # 3. Legitimate diverse controls STILL pass inter-clone gate & promote cleanly!
    gate_diverse = hillclimb.evaluate_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=clean_panel,
        champion_fingerprints={
            "Inc": raider_fp,
            "Cand": fortress_fp,
            "Boomer": boomer_fp,
        },
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert gate_diverse["promoted"] is True, gate_diverse.get("rejection_reasons")
    assert gate_diverse["diversity_ok"] is True
    assert gate_diverse["min_inter_personality_jsd"] >= 0.14
    assert gate_diverse["candidate_min_peer_jsd"] >= 0.14


def test_astra_p02_diversity_gate_handles_mixed_ids_and_overflow_weights_deterministically():
    """Mixed int/str champion IDs and oversized numeric weights (`10**400`) MUST return
    structured rejection (`promoted=False` / `valid=False`), NEVER uncaught TypeError/OverflowError."""
    clean_panel, clean_sched = _build_clean_24_cell_panel(blocks_per_cell=2)
    valid_fp = _make_dense_fp(
        {diversity.UNIT_TRACK_KEYS[0]: 1.0},
        {diversity.ECO_TRACK_KEYS[0]: 1.0},
        {diversity.FORT_TRACK_KEYS[0]: 1.0},
        {diversity.TEMPO_TRACK_KEYS[0]: 1.0},
    )
    overflow_fp = diversity.StrategyFingerprint(
        units=tuple([10**400] + [0.0] * len(diversity.UNIT_TRACK_KEYS)),
        economy_chains=valid_fp.economy_chains,
        fortification=valid_fp.fortification,
        tempo_posture=valid_fp.tempo_posture,
    )

    res_ov = diversity.validate_fingerprint(overflow_fp)
    assert res_ov.valid is False
    assert any("non_finite_value" in r for r in res_ov.reasons)

    # Overflow weight in `evaluate_inter_clone_gate` -> structured INVALID_FINGERPRINT
    ov_gate = diversity.evaluate_inter_clone_gate(overflow_fp, {"Inc": [valid_fp]})
    assert ov_gate.status == "INVALID_FINGERPRINT"

    # Mixed int/str champion IDs in `evaluate_inter_clone_gate` & `evaluate_promotion`
    mixed_gate = diversity.evaluate_inter_clone_gate(valid_fp, {1: [valid_fp], "Inc": [valid_fp]})
    assert mixed_gate.status == "INVALID_FINGERPRINT"

    promo_mixed = hillclimb.evaluate_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=clean_panel,
        champion_fingerprints={1: valid_fp, "Cand": overflow_fp},
        min_parent_blocks=40,
        n_resamples=60,
        seed=42,
        expected_schedule=clean_sched,
    )
    assert promo_mixed["promoted"] is False
    assert promo_mixed["diversity_ok"] is False
    assert any("invalid_champion_id_type" in r for r in promo_mixed["rejection_reasons"])


# =============================================================================
# 2. Astra P1 + Opus PR #6 — Canonical Offline Ascension 1.2.0 & Clean Checkout
# =============================================================================


def test_canonical_offline_ascension_120_preset_without_sibling_repo(monkeypatch):
    """Even with external `Hillclimb-Ascension` absent, offline Ascension loads the embedded
    canonical 1.2.0 preset with exact fingerprint `e20b0f382b0a7742` and exact balance stats."""
    monkeypatch.setattr(
        creator,
        "_ASCENSION_CONFIG_CANDIDATES",
        (Path("nonexistent_sibling_hillclimb_ascension_xyz/ascension_ai.json"),),
    )

    rules = creator._balance_ruleset("ascension")
    assert corpus.balance_fingerprint(rules) == "e20b0f382b0a7742"
    assert rules.unit_range.get(facts.ARCHER) == 40
    assert rules.siege_half_ammo is True
    assert rules.building_cost(corpus.schema.BT_BLACKSMITH) == (20, 6, 2, 0, 0)

    # Verify `creator.simulate_pack_switches_both_balances` offline for quartermaster
    pack = load_pack(PERSONALITIES / "quartermaster" / "ai.json")
    out = creator.simulate_pack_switches_both_balances(pack)
    asc_panel = out["balances"]["ascension"]
    assert asc_panel["balance_fingerprint"] == "e20b0f382b0a7742"
    boom_sc = next(sc for sc in asc_panel["scenarios"] if sc.get("scenario") == "boom")
    assert boom_sc["candidate_eco_payback_months"] == pytest.approx(8.12, abs=0.05)


def test_verify_install_canonical_hashes_include_embedded_preset_and_plain_english_creator_doc():
    """1. `verify_install.resolve_canonical_balance_hashes('ascension')` resolves embedded preset cleanly.
    2. `docs/CREATOR.md` uses friendly plain English without internal jargon regressions."""
    hashes = verify_install_mod.resolve_canonical_balance_hashes("ascension")
    assert hashes, "Canonical Ascension balance hash must resolve from embedded preset"
    assert corpus.CANONICAL_ASCENSION_PRESET_PATH.is_file()

    doc_text = (ROOT / "docs" / "CREATOR.md").read_text(encoding="utf-8")
    for banned in ("dead-knob", "L0 zero-peeking", "Mind->Hand dry-run", "SSOT"):
        assert banned.lower() not in doc_text.lower(), f"Jargon leaked in docs/CREATOR.md: {banned}"
    for required_cmd in ("simulate-switches", "--both-balances", "validate", "scaffold"):
        assert required_cmd in doc_text


# =============================================================================
# 3. Opus Wave 14 #1 — Unified Win Estimate, Smooth Home Risk, Bounded Late Escalation
# =============================================================================


def test_opus_w14_1_unified_live_stats_win_prob_and_fortifications(vanilla_rules, ascension_rules):
    """1. 20 Archers vs 10 Knights scores well below 0.50 (NOT raw-HP 0.50!) on both balances.
    2. Walls/towers reduce win prob, while bringing siege engines reduces the fort penalty."""
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        p_arch_vs_kn = estimate_combat_win_prob({facts.ARCHER: 20}, {facts.KNIGHT: 10}, rules=rules)
        p_kn_vs_arch = estimate_combat_win_prob({facts.KNIGHT: 10}, {facts.ARCHER: 20}, rules=rules)
        assert p_arch_vs_kn < 0.35, (label, p_arch_vs_kn)
        assert p_kn_vs_arch > 0.65, (label, p_kn_vs_arch)

        p_open = estimate_combat_win_prob(
            {facts.SWORDSMAN: 24}, {facts.SWORDSMAN: 18}, rules=rules, fort_index=0.0
        )
        p_fort = estimate_combat_win_prob(
            {facts.SWORDSMAN: 24}, {facts.SWORDSMAN: 18}, rules=rules, fort_index=6.0
        )
        p_fort_siege = estimate_combat_win_prob(
            {facts.SWORDSMAN: 24},
            {facts.SWORDSMAN: 18},
            rules=rules,
            fort_index=6.0,
            own_siege_count=2,
        )
        assert p_fort < p_open - 0.08, (label, p_open, p_fort)
        assert p_fort_siege > p_fort + 0.05, (label, p_fort, p_fort_siege)


def test_opus_w14_1_smooth_arrival_time_home_risk_no_85_vs_86_cliff(vanilla_rules, ascension_rules):
    """Zero 85-vs-86-tile binary cliff; monotonically decreasing across 40..300 tiles;
    faster cavalry carries strictly higher risk than slow swordsmen at identical distance."""
    # Direct function checks
    for pace in (10.7, 12.0, 24.0, 40.0):
        curve = [arrival_time_risk_weight(d, pace) for d in (40, 60, 85, 86, 120, 200, 300)]
        assert all(curve[i] > curve[i + 1] for i in range(len(curve) - 1)), (pace, curve)
        assert abs(arrival_time_risk_weight(85, pace) - arrival_time_risk_weight(86, pace)) < 0.01
    for dist in (40, 85, 150):
        assert arrival_time_risk_weight(dist, 10.7) > arrival_time_risk_weight(dist, 40.0)

    # End-to-end MindEngine evaluation at 85 vs 86 tiles on BOTH Vanilla and Ascension
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        kn_hp = _unit_hp(rules, facts.KNIGHT)
        sw_hp = _unit_hp(rules, facts.SWORDSMAN)
        ar_hp = _unit_hp(rules, facts.ARCHER)

        def _eval_at(
            dist: int,
            ut: int,
            hp: int,
            _sw_hp: int = sw_hp,
            _ar_hp: int = ar_hp,
            _rules: object = rules,
        ):
            sv = _make_seat_view(
                own_units=[(facts.SWORDSMAN, 84, 200, _sw_hp)] * 20,
                enemies_spec={
                    2: ((260, 120), 0, [(facts.ARCHER, 262, 120, _ar_hp)] * 5),
                    3: ((350, 200), 0, [(ut, 80 + dist, 200, hp)] * 16),
                },
                home_pos=(80, 200),
            )
            return MindEngine(pack).evaluate(sv, context=DecisionContext(rules=_rules))

        b85_kn = _eval_at(85, facts.KNIGHT, kn_hp)
        b86_kn = _eval_at(86, facts.KNIGHT, kn_hp)
        r85 = b85_kn.military_intent.params["home_risk_score"]
        r86 = b86_kn.military_intent.params["home_risk_score"]
        assert r85 > r86 > 0.0, (label, r85, r86)
        assert (r85 - r86) / max(1e-6, r85) < 0.02, (label, r85, r86)

        b85_sw = _eval_at(85, facts.SWORDSMAN, sw_hp)
        # Fast cavalry has strictly higher home-risk weight per unit than slow swordsmen at 85t
        assert (
            b85_kn.military_intent.params["home_risk_score"]
            > (b85_sw.military_intent.params["home_risk_score"])
        ), label


def test_opus_w14_1_bounded_late_escalation_no_suicide_into_25_defenders_behind_walls(
    vanilla_rules, ascension_rules
):
    """At tick=28,000+, 20 Swordsmen vs 25 Swordsmen behind walls MUST NOT suicide across
    ANY of the 5 built-in packs on Vanilla or Ascension (`parity_escalation_bonus == 0.0`)."""
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        sw_hp = _unit_hp(rules, facts.SWORDSMAN)
        sv_walled = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 20,
            enemies_spec={2: ((280, 200), 0, [(facts.SWORDSMAN, 282, 200, sw_hp)] * 25)},
            enemy_buildings={
                2: {
                    facts.GATEHOUSE_LARGE_TYPE: 1,
                    facts.TOWER_DEFENSE_TYPE: 2,
                    facts.TOWER_SQUARE_TYPE: 1,
                }
            },
            tick=28000,
        )
        for pack_name in ALL_PACK_NAMES:
            pack = load_pack(PERSONALITIES / pack_name / "ai.json")
            b = MindEngine(pack).evaluate(
                sv_walled,
                context=DecisionContext(rules=rules, enemy_fortification_scores={2: 36.0}),
            )
            mp = b.military_intent.params
            assert mp["parity_escalation_bonus"] == 0.0, (label, pack_name, mp)
            assert mp["commit_attack"] is False, (label, pack_name, mp)


# =============================================================================
# 4. Opus Wave 14 #2 — Decoupled Raid Permission (`allow_raid`)
# =============================================================================


def test_opus_w14_2_decoupled_allow_raid_12_horse_archers_vs_12_archers_and_hand_wiring(
    vanilla_rules, ascension_rules
):
    """Opus exact scenario: 12 Horse Archers vs 12 Archers + exposed workers:
    - Full castle assault is rightly held back (`commit_attack == False`) across all 5 packs.
    - Active raiding personalities STILL get `allow_raid == True` (NOT vetoed into idleness!).
    - `Council._campaign` respects `allow_raid=True` to dispatch Horse-Archer harassment while
      keeping full assault held, and `allow_raid=False`/omitted preserves exact Wave 11-13 veto!"""
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        ha_hp = _unit_hp(rules, facts.HORSE_ARCHER)
        ar_hp = _unit_hp(rules, facts.ARCHER)
        sv = _make_seat_view(
            own_units=[(facts.HORSE_ARCHER, 84, 200, ha_hp)] * 12,
            enemies_spec={
                2: (
                    (260, 200),
                    0,
                    [(facts.ARCHER, 260, 200, ar_hp)] * 12
                    + [(1, 225, 220 + i, 1000) for i in range(5)],
                )
            },
            tick=4000,
        )
        for pack_name in ("assassin_raider", "sovereign", "eco_boomer"):
            pack = load_pack(PERSONALITIES / pack_name / "ai.json")
            b = MindEngine(pack).evaluate(sv, context=DecisionContext(rules=rules))
            mp = b.military_intent.params
            assert mp["commit_attack"] is False, (label, pack_name, mp["lcb_win_prob"])
            assert mp["allow_raid"] is True, (label, pack_name, mp["raid_reason"])
            assert b.hand_directives()["allow_raid"] is True

        # Home crisis strictly vetoes `allow_raid`
        sv_crisis = _make_seat_view(
            own_units=[(facts.HORSE_ARCHER, 84, 200, ha_hp)] * 12,
            enemies_spec={
                2: (
                    (260, 200),
                    0,
                    [(facts.SWORDSMAN, 84, 202, _unit_hp(rules, facts.SWORDSMAN))] * 18
                    + [(1, 225, 220 + i, 1000) for i in range(5)],
                )
            },
            tick=4000,
        )
        b_crisis = MindEngine(load_pack(PERSONALITIES / "sovereign" / "ai.json")).evaluate(
            sv_crisis, context=DecisionContext(rules=rules)
        )
        assert b_crisis.military_intent.params["allow_raid"] is False
        assert b_crisis.military_intent.params["raid_reason"] == "veto_home_crisis"

    # Council._campaign wiring: `commit_attack=False, allow_raid=True` dispatches harass ONLY;
    # `commit_attack=False` WITHOUT `allow_raid` still strictly vetoes!
    ha_ids = list(range(100, 112))
    base_pic = {
        "me": 1,
        "tick": 4000,
        "home": (80, 200),
        "enemies": [2],
        "keeps": {1: (80, 200), 2: (260, 200)},
        "defence": {2: 12},
        "army": {"melee": [], "ranged": ha_ids, "raiders": []},
        "kinds": {nr: facts.HORSE_ARCHER for nr in ha_ids},
        "positions": {nr: (84, 200) for nr in ha_ids},
        "hostile": {200 + i: (260, 200) for i in range(12)},
        "hostile_kinds": {200 + i: facts.ARCHER for i in range(12)},
        "enemy_lords": {2: 999},
        "lords_health": {2: 150000},
        "approaching": {},
        "threats": {},
        "campaign_enabled": True,
        "military_action": "hold_and_prepare:mobile_skirmish",
        "commit_attack": False,
        "rules": vanilla_rules,
    }
    c_vetoed = army.Council()
    assert c_vetoed._campaign(dict(base_pic, allow_raid=False), [], ha_ids) == []

    c_raiding = army.Council()
    orders = c_raiding._campaign(dict(base_pic, allow_raid=True), [], ha_ids)
    assert orders, "Expected Horse-Archer raid wing when allow_raid=True"
    assert c_raiding._campaign_state.mode == "harass"


# =============================================================================
# 5. Opus Wave 14 #3 — Live-Range Siege-Camp Alarm
# =============================================================================


def test_opus_w14_3_live_range_siege_camp_alarm_mind_and_council(vanilla_rules, ascension_rules):
    """Live siege-camp alarm radius matches Vanilla (91t) vs Ascension (74t), catches siege
    engines staging at 41..80t (Vanilla) / 41..65t (Ascension), emits `anti_siege_sortie`,
    and wires into `army.siege_camp_bands`, `Council._sortie`, and `army.needs`."""
    assert live_siege_alarm_radius(vanilla_rules) == 91
    assert live_siege_alarm_radius(ascension_rules) == 74
    assert army.siege_alarm_radius(rules=vanilla_rules) == 91
    assert army.siege_alarm_radius(rules=ascension_rules) == 74

    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")

    def _eval_siege_at(rules, dist: int, eng_type: int = facts.CATAPULT):
        sw_hp = _unit_hp(rules, facts.SWORDSMAN)
        eng_hp = _unit_hp(rules, eng_type)
        sv = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 82, 200, sw_hp)] * 16,
            enemies_spec={
                2: (
                    (280, 200),
                    0,
                    [
                        (eng_type, 80 + dist, 200, eng_hp),
                        (facts.ARCHER, 80 + dist + 3, 202, _unit_hp(rules, facts.ARCHER)),
                        (facts.SWORDSMAN, 80 + dist + 2, 198, sw_hp),
                    ],
                )
            },
            home_pos=(80, 200),
        )
        return MindEngine(pack).evaluate(sv, context=DecisionContext(rules=rules))

    # Vanilla: detected at 41, 60, 80 tiles; clear at 95 tiles
    for d in (41, 60, 80):
        b = _eval_siege_at(vanilla_rules, d)
        mp = b.military_intent.params
        assert mp["siege_camp_detected"] is True, d
        assert mp["siege_camp_threat"] > 0.0, d
        assert mp["siege_camp_engines"] == 1
        assert mp["siege_camp_escorts"] == 2
        assert b.military_intent.action == "anti_siege_sortie", d
        assert mp["allow_raid"] is False
    b_far_v = _eval_siege_at(vanilla_rules, 95)
    assert b_far_v.military_intent.params["siege_camp_detected"] is False

    # Ascension: detected at 41, 65 tiles; NOT false-alarmed at 80 tiles (> 74!)
    for d in (41, 65):
        b = _eval_siege_at(ascension_rules, d)
        assert b.military_intent.params["siege_camp_detected"] is True, d
        assert b.military_intent.action == "anti_siege_sortie", d
    b_far_a = _eval_siege_at(ascension_rules, 80)
    assert b_far_a.military_intent.params["siege_camp_detected"] is False

    # Army-layer `siege_camp_bands` + `needs` detection at 60 tiles (outside 40t blind spot!)
    band_60 = {
        "owner": 2,
        "units": [501, 502],
        "kinds": {facts.CATAPULT: 1, facts.SWORDSMAN: 1},
        "tiles": {501: (140, 200), 502: (142, 200)},
        "centre": (141, 200),
        "at_her_keep": False,
        "reaches_her": False,
        "heads_for": None,
        "far": {},
    }
    pic_s = {
        "me": 1,
        "home": (80, 200),
        "enemies": [2],
        "keeps": {1: (80, 200), 2: (280, 200)},
        "bands": [band_60],
        "estate": [(82, 200)],
        "units": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "kinds": {},
        "positions": {},
        "gold": 1000,
        "idle_peasants": 10,
        "rules": vanilla_rules,
    }
    assert len(army.siege_camp_bands(pic_s)) == 1
    needed = army.needs(pic_s)
    assert any(n["purpose"] == "defence" and n["missing"] > 0 for n in needed)


# =============================================================================
# 6. Opus Wave 14 #5 — Target Selection (Distance + Lord-HP + Hysteresis) & Active Ally
# =============================================================================


def test_opus_w14_5_distance_lord_hp_hysteresis_target_selection_and_active_ally(
    vanilla_rules, ascension_rules
):
    """1. 6 archers at 60 tiles beats 5 archers at 300 tiles (Mind & diplomacy).
    2. Wounded enemy Lord (25% HP) beats healthy equal opponent.
    3. Switching hysteresis prevents 1-archer ping-pong flipping.
    4. 2v2 idle ally at home gets 0.0 weight vs active advancing/fighting ally."""
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        ar_hp = _unit_hp(rules, facts.ARCHER)
        sw_hp = _unit_hp(rules, facts.SWORDSMAN)
        kn_hp = _unit_hp(rules, facts.KNIGHT)

        # 1. Distance: 6 archers @ 60t (slot 2) vs 5 archers @ 300t (slot 3) -> picks slot 2!
        sv_dist = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 16,
            enemies_spec={
                2: ((140, 200), 0, [(facts.ARCHER, 142, 200, ar_hp)] * 6),
                3: ((380, 200), 0, [(facts.ARCHER, 382, 200, ar_hp)] * 5),
            },
            home_pos=(80, 200),
        )
        b_dist = MindEngine(pack).evaluate(sv_dist, context=DecisionContext(rules=rules))
        assert b_dist.military_intent.params["target_slot"] == 2, label

        # 2. Wounded enemy Lord (25% HP on slot 3) beats healthy equal opponent (slot 2)
        sv_lord = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 20,
            enemies_spec={
                2: ((200, 140), 0, [(facts.ARCHER, 202, 140, ar_hp)] * 10),
                3: ((200, 260), 0, [(facts.ARCHER, 202, 260, ar_hp)] * 10),
            },
            enemy_lords_hp={2: 150000, 3: 37500},
            home_pos=(80, 200),
        )
        b_lord = MindEngine(pack).evaluate(sv_lord, context=DecisionContext(rules=rules))
        assert b_lord.military_intent.params["target_slot"] == 3, label

        # 3. Hysteresis: lock onto slot 2 (10 archers), then slot 3 drops to 9 archers -> NO flip!
        eng = MindEngine(pack)
        st = eng.new_state(1, load_epoch=1)
        sv_h1 = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 20,
            enemies_spec={
                2: ((200, 140), 0, [(facts.ARCHER, 202, 140, ar_hp)] * 10),
                3: ((200, 260), 0, [(facts.ARCHER, 202, 260, ar_hp)] * 10),
            },
            home_pos=(80, 200),
            tick=4000,
        )
        b_h1 = eng.evaluate(sv_h1, state=st, context=DecisionContext(rules=rules))
        locked_target = b_h1.military_intent.params["target_slot"]
        other_slot = 3 if locked_target == 2 else 2
        sv_h2 = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 20,
            enemies_spec={
                locked_target: ((200, 140), 0, [(facts.ARCHER, 202, 140, ar_hp)] * 10),
                other_slot: ((200, 260), 0, [(facts.ARCHER, 202, 260, ar_hp)] * 9),
            },
            home_pos=(80, 200),
            tick=4200,
        )
        b_h2 = eng.evaluate(sv_h2, state=st, context=DecisionContext(rules=rules))
        assert b_h2.military_intent.params["target_slot"] == locked_target, (
            f"{label}: 1-archer fluctuation flipped target!"
        )

        # 4. 2v2 Active-Ally Weighting: idle ally at keep = 0.0 vs active fighting ally near front!
        sv_idle_ally = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 12,
            enemies_spec={
                3: ((300, 200), 2, [(facts.SWORDSMAN, 302, 200, sw_hp)] * 20),
            },
            allies_spec={
                2: ((80, 80), 1, [(facts.KNIGHT, 82, 82, kn_hp, False)] * 20),
            },
            own_team=1,
            home_pos=(80, 200),
        )
        b_idle = MindEngine(pack).evaluate(sv_idle_ally, context=DecisionContext(rules=rules))
        mp_idle = b_idle.military_intent.params
        assert mp_idle["ally_active_units"] == 0, label
        assert mp_idle["ally_idle_units"] == 20, label
        assert mp_idle["ally_effective_weight"] == 0.0, label

        sv_active_ally = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 12,
            enemies_spec={
                3: ((300, 200), 2, [(facts.SWORDSMAN, 302, 200, sw_hp)] * 20),
            },
            allies_spec={
                2: ((80, 80), 1, [(facts.KNIGHT, 260, 200, kn_hp, True)] * 20),
            },
            own_team=1,
            home_pos=(80, 200),
        )
        b_active = MindEngine(pack).evaluate(sv_active_ally, context=DecisionContext(rules=rules))
        mp_active = b_active.military_intent.params
        assert mp_active["ally_active_units"] == 20, label
        assert mp_active["ally_effective_weight"] >= 0.65, label
        assert mp_active["lcb_win_prob"] > mp_idle["lcb_win_prob"] + 0.15, label

    # Direct `diplomacy` module checks
    ranked_dist = diplomacy.score_ffa_targets(
        my_keep=(80, 200),
        opponents=[
            diplomacy.FfaOpponentState(
                slot=2,
                keep=(140, 200),
                visible_army=6,
                fortification_score=0.0,
                visible_economy=0,
                lord_hp=150000,
                lord_max_hp=150000,
            ),
            diplomacy.FfaOpponentState(
                slot=3,
                keep=(380, 200),
                visible_army=5,
                fortification_score=0.0,
                visible_economy=0,
                lord_hp=150000,
                lord_max_hp=150000,
            ),
        ],
        our_army_power=16.0,
    )
    assert ranked_dist[0].slot == 2

    ranked_hyst = diplomacy.score_ffa_targets(
        my_keep=(80, 200),
        opponents=[
            diplomacy.FfaOpponentState(
                slot=2,
                keep=(200, 140),
                visible_army=10,
                fortification_score=0.0,
                visible_economy=0,
                lord_hp=150000,
                lord_max_hp=150000,
            ),
            diplomacy.FfaOpponentState(
                slot=3,
                keep=(200, 260),
                visible_army=9,
                fortification_score=0.0,
                visible_economy=0,
                lord_hp=150000,
                lord_max_hp=150000,
            ),
        ],
        our_army_power=20.0,
        current_target=2,
    )
    assert ranked_hyst[0].slot == 2

    w_idle = diplomacy.compute_active_ally_weight(
        [{"nr": i, "owner": 2, "x": 82, "y": 82, "is_fighting": False} for i in range(10)],
        ally_keeps={2: (80, 80)},
        enemy_keeps={3: (300, 200)},
    )
    w_act = diplomacy.compute_active_ally_weight(
        [{"nr": i, "owner": 2, "x": 260, "y": 200, "is_fighting": True} for i in range(10)],
        ally_keeps={2: (80, 80)},
        enemy_keeps={3: (300, 200)},
    )
    assert w_idle["effective_ratio"] == 0.0 and w_idle["active_units"] == 0.0
    assert w_act["effective_ratio"] >= 0.65 and w_act["active_units"] == 10.0


# =============================================================================
# 7. Opus Wave 14 #6 — Deposit-Aware Openings & Productive 10k Gold Spending
# =============================================================================


def test_opus_w14_6_deposit_aware_openings_and_productive_10k_gold_spending(
    vanilla_rules, ascension_rules
):
    """1. Passing `deposits` schedules Quarries+Ox Tethers, Iron Mines, and Pitch Rigs under
    live Vanilla & Ascension rules, while `deposits=None` schedules zero extraction.
    2. 10k openings deploy >= 5,200g and <= 6,000g (leaving ~4,000-4,800g safe military
    reserve instead of 5,595-6,330g idle!) with zero wood deadlock."""
    assert economy.purpose(growth.STABLES) == "recruiting"

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        p10_none = growth.opening_plan(
            rules, start_gold=10000, start_goods={"wood": 150, "stone": 100}
        )
        assert p10_none["extraction_planned"] == {
            "quarries": 0,
            "ox_tethers": 0,
            "iron_mines": 0,
            "pitch_rigs": 0,
        }, label
        assert 5200.0 <= p10_none["gold_deployed"] <= 6000.0, (label, p10_none["gold_deployed"])
        assert p10_none["final_gold"] >= 4000.0, (label, p10_none["final_gold"])
        assert p10_none["wood_deadlock"] is False
        assert p10_none["peasant_ramp_ready"] is True

        p10_dep = growth.opening_plan(
            rules,
            start_gold=10000,
            start_goods={"wood": 150, "stone": 100},
            deposits={"stone": 2, "iron": 3, "pitch": 2},
        )
        ext = p10_dep["extraction_planned"]
        assert ext["quarries"] >= 1 and ext["ox_tethers"] >= 1, (label, ext)
        assert ext["iron_mines"] >= 1, (label, ext)
        assert ext["pitch_rigs"] >= 1, (label, ext)
        assert 5200.0 <= p10_dep["gold_deployed"] <= 6000.0, (label, p10_dep["gold_deployed"])
        assert p10_dep["wood_deadlock"] is False
        assert p10_dep["peasant_ramp_ready"] is True


def test_clean_checkout_verify_install_and_player_opening_deposits_wiring(tmp_path, monkeypatch):
    """1. Clean-checkout portability: with sibling map repo missing, fixture-injected expected
    map digests pass while tampered map bytes STILL fail closed in production `verify_install`.
    2. `Player._ensure_opening_strategy` wires `self.deposits` into `growth.opening_plan` and
    replans cleanly when deposits are discovered early (`tick < 400`)."""
    import tests.test_wave11_league_governance_creator_toolkit as w11
    from tests.test_wave11_league_governance_creator_toolkit import (
        _patch_synthetic_map_hashes,
        _populate_clean_competitive_install,
    )

    monkeypatch.setattr(w11, "_find_canonical_map_file", lambda _name: None)
    inst = tmp_path / "clean_install"
    files = _populate_clean_competitive_install(inst, balance_mode="ascension")
    assert files["synthetic_maps"] is True
    _patch_synthetic_map_hashes(monkeypatch, files)

    res_ok = verify_install_mod.run_competitive_preflight(
        inst, balance_mode="ascension", required_maps=("Green Haven.map",), repo_root=ROOT
    )
    assert res_ok["ok"] is True, res_ok

    # Tampering map bytes MUST still fail closed (production validation NOT weakened!)
    files["map_first"].write_bytes(b"TAMPERED-MAP-BYTES")
    res_bad = verify_install_mod.run_competitive_preflight(
        inst, balance_mode="ascension", required_maps=("Green Haven.map",), repo_root=ROOT
    )
    assert res_bad["ok"] is False

    # Verify Player._ensure_opening_strategy forwards `self.deposits` & replans <400t
    from ai import run as run_mod

    p = run_mod.Player.__new__(run_mod.Player)
    p.rules = corpus.load_canonical_ascension_rules()
    p._is_non_vanilla = lambda: True
    p._sync_opening_plan_buildings = lambda: None
    p.deposits = {}
    pic = {
        "tick": 100,
        "gold": 10000,
        "goods": {corpus.schema.RT_WOOD: 150, corpus.schema.RT_STONE: 100},
        "population": 8,
    }
    plan0 = p._ensure_opening_strategy(pic)
    assert plan0["extraction_planned"]["quarries"] == 0

    p.deposits = {"stone": [(10, 10)] * 25, "iron": [(20, 20)] * 20, "pitch": [(30, 30)] * 15}
    plan1 = p._ensure_opening_strategy(dict(pic, tick=180))
    assert plan1["extraction_planned"]["quarries"] >= 1
    assert plan1["extraction_planned"]["iron_mines"] >= 1
    assert plan1["extraction_planned"]["pitch_rigs"] >= 1


# =============================================================================
# 8. Live Cold-Launch Hot-Reload of selfaware_engine_config.json (Fix 1)
# =============================================================================


def _write_four_ai_bridge_config(cfg_file: Path, *, wits_tier: str = "standard") -> None:
    cfg_file.write_text(
        json.dumps(
            {
                "enabled": True,
                "fairness_profile": "fair_vs_shc_ai",
                "wits_tier": wits_tier,
                "personalities": {
                    "wolf": {
                        "id": "siege_fortress",
                        "pack_path": str(PERSONALITIES / "siege_fortress" / "ai.json"),
                    },
                    "richard": {
                        "id": "sovereign",
                        "pack_path": str(PERSONALITIES / "sovereign" / "ai.json"),
                    },
                    "emir": {
                        "id": "eco_boomer",
                        "pack_path": str(PERSONALITIES / "eco_boomer" / "ai.json"),
                    },
                    "abbot": {
                        "id": "assassin_raider",
                        "pack_path": str(PERSONALITIES / "assassin_raider" / "ai.json"),
                    },
                },
            }
        ),
        encoding="utf-8",
    )


def test_cold_launch_bridge_config_hot_reload_refreshes_seats_and_claims_all_ais(
    tmp_path, monkeypatch
):
    """Cold-launch race regression: when `selfaware_engine_config.json` is written AFTER
    `shc.start()` returns (once UCP3 finishes loading Lua plugins), `ai/run.py` hot-reloads
    it on the bridge notification, refreshes `seats.txt` from `*:16` to `*:4 *:8 *:12 *:16`,
    updates `Seats.places(view)` to claim all 4 seats, and passes the loaded `engine_config`
    to every newly created `Player` via `make()`."""
    import ctypes
    import os

    from ai import run as run_mod
    from selfaware.game.ucp import shc

    game_dir = tmp_path / "game"
    bridge = game_dir / "ucp" / "villagestudio"
    bridge.mkdir(parents=True)
    cfg_file = bridge / run_mod.ENGINE_CONFIG_NAME
    seats_file = bridge / run_mod.SEATS
    stop_file = tmp_path / "stop.flag"

    # Match view with all 4 custom AIs: Wolf(4), Richard(8), Emir(12), Abbot(16)
    match_view = {
        "view": run_mod.MATCH_VIEW,
        "tick": 12,
        "map": "Green Haven",
        "seed": 424242,
        "write": 2,
        "written": 2,
        "players": [
            {"slot": 1, "team": 1, "current_ai": 4, "alive": True},
            {"slot": 2, "team": 1, "current_ai": 8, "alive": True},
            {"slot": 3, "team": 2, "current_ai": 12, "alive": True},
            {"slot": 4, "team": 2, "current_ai": 16, "alive": True},
        ],
        "units": {},
        "buildings": {},
    }

    wake_step = {"n": 0}
    seats_snapshots: list[str] = []
    created_players: list[tuple[int | None, object]] = []
    stepped_slots: list[int | None] = []
    proc_calls = {"n": 0}

    class _FakeK32:
        @staticmethod
        def FindFirstChangeNotificationW(_path, _sub, _mask):
            return 101

        @staticmethod
        def FindNextChangeNotification(_h):
            return True

        @staticmethod
        def FindCloseChangeNotification(_h):
            return True

        @staticmethod
        def CloseHandle(_h):
            return True

        @staticmethod
        def WaitForSingleObject(_h, _ms):
            return run_mod.WAIT_TIMEOUT

    class _FakeU32:
        @staticmethod
        def MsgWaitForMultipleObjects(_n, _arr, _all, _ms, _mask):
            wake_step["n"] += 1
            if wake_step["n"] == 1:
                # Before UCP3 writes selfaware_engine_config.json, seats.txt is SamurAI-only
                seats_snapshots.append(seats_file.read_text(encoding="ascii"))
                _write_four_ai_bridge_config(cfg_file)
                return 0  # bridge notification wakes main loop
            if wake_step["n"] == 2:
                # Immediately after hot-reload, seats.txt MUST already hold all 4 AI IDs
                seats_snapshots.append(seats_file.read_text(encoding="ascii"))
                return 0  # next wakeup delivers the match eye.json view
            stop_file.write_text("stop", encoding="ascii")
            return run_mod.WAIT_TIMEOUT

    class _FakeCheck:
        k32 = _FakeK32
        u32 = _FakeU32
        H = ctypes.c_void_p
        FILE_NOTIFY = 0x19
        BAD_HANDLE = -1
        INFINITE = 0xFFFFFFFF

        @staticmethod
        def folder():
            return str(game_dir)

        @staticmethod
        def game_process(_base):
            proc_calls["n"] += 1
            if proc_calls["n"] == 1:
                return None, None  # triggers cold_launch=True
            return 9999, 202

    class _FakeChannel:
        OUT = None

        @staticmethod
        def freigeben():
            pass

    class _FakePlayer:
        def __init__(self, *_a, **kw):
            self.slot = _a[6] if len(_a) > 6 else kw.get("slot")
            self.engine_config = kw.get("engine_config")
            self.probe_rules = kw.get("probe_rules")
            self.learnt = []
            self.stopped = False
            self.sat = False
            self.taking = False
            self.hands = None
            created_players.append((self.slot, self.engine_config))

        def step(self, _view):
            self.sat = True
            stepped_slots.append(self.slot)

        def leave(self):
            pass

        def closing(self, **_kw):
            pass

    def _fake_look(_self):
        if wake_step["n"] < 2:
            return None, None
        return match_view, 987654321

    def _fake_hold_seats(bridge_dir, slot, also=(), **kw):
        path = os.path.join(bridge_dir, run_mod.SEATS)
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_TRUNC)
        data = run_mod.seat_order(slot, also, **kw).encode("ascii")
        os.write(fd, data)
        return [fd]

    def _fake_release_seats(held, _bridge_dir):
        while held:
            os.close(held.pop())

    monkeypatch.setattr(run_mod, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(run_mod, "load", lambda *_a, **_kw: _FakeCheck)
    monkeypatch.setattr(run_mod, "game_trouble", lambda _b: [])
    monkeypatch.setattr(run_mod, "fills_moats", lambda _b: False)
    monkeypatch.setattr(run_mod, "refresh_eye", lambda _b: False)
    monkeypatch.setattr(run_mod, "say", lambda _m: None)
    monkeypatch.setattr(run_mod, "only_one", lambda _name: 303)
    monkeypatch.setattr(run_mod, "building_table", lambda: {})
    monkeypatch.setattr(run_mod, "building_names", lambda _s: {})
    monkeypatch.setattr(run_mod.Eye, "look", _fake_look)
    monkeypatch.setattr(run_mod, "Player", _FakePlayer)
    monkeypatch.setattr(
        run_mod,
        "game_description",
        lambda base: {"instance": "test", "folder": base, "exe_bytes": 1, "extensions": []},
    )
    monkeypatch.setattr(run_mod, "commit", lambda: "deadbeef")
    monkeypatch.setattr(run_mod, "hold_seats", _fake_hold_seats)
    monkeypatch.setattr(run_mod, "release_seats", _fake_release_seats)
    monkeypatch.setattr(run_mod.atexit, "register", lambda *_a: None)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-hotreload-test")
    monkeypatch.setattr(shc, "start", lambda: "gestartet")
    monkeypatch.setattr(shc, "share_channel", lambda: _FakeChannel)
    monkeypatch.setattr(shc, "empty_command_file", lambda: None)

    rc = run_mod.main(["--match-dir", str(tmp_path / "matches"), "--stop-file", str(stop_file)])
    assert rc == 0
    assert seats_snapshots == ["*:16", "*:4 *:8 *:12 *:16"]
    assert sorted(s for s in stepped_slots if s is not None) == [1, 2, 3, 4]
    by_slot = {sl: cfg for sl, cfg in created_players if sl is not None}
    assert set(by_slot.keys()) == {1, 2, 3, 4}
    for sl in (1, 2, 3, 4):
        assert by_slot[sl] is not None and by_slot[sl].enabled is True


def test_sync_bridge_engine_config_stale_guard_partial_write_and_active_match_safety(tmp_path):
    """Verify `_sync_bridge_engine_config` edge cases:
    1. Post-uninstall stale file (`mtime_ns <= prev_mtime_ns`) is ignored until freshly rewritten.
    2. Partial/corrupt mid-write JSON does not crash or poison `cfg_state['stat']` and retries cleanly.
    3. Active mid-match `Player` is NOT reset, and a halted/dropped seat prevents `seats.txt` overwrite.
    """
    import os
    from types import SimpleNamespace

    from ai import run as run_mod

    bridge = tmp_path / "ucp" / "villagestudio"
    bridge.mkdir(parents=True)
    cfg_file = bridge / run_mod.ENGINE_CONFIG_NAME
    seats_file = bridge / run_mod.SEATS

    # Pre-existing stale config from before cold launch
    _write_four_ai_bridge_config(cfg_file, wits_tier="casual")
    stale_mtime_ns = os.stat(cfg_file).st_mtime_ns

    fd = os.open(str(seats_file), os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    os.write(fd, b"*:16")
    try:
        active_seat = SimpleNamespace(
            sat=True,
            taking=False,
            hands=object(),
            stopped=False,
            engine_config=None,
            apply_called=0,
        )
        idle_seat = SimpleNamespace(
            sat=False,
            taking=False,
            hands=None,
            stopped=False,
            engine_config=None,
        )
        seats_obj = run_mod.Seats(
            lambda place, how, speak: idle_seat,
            lambda _m: None,
            engine_config=None,
        )
        seats_obj.players[1] = active_seat

        cfg_state = {
            "path": str(cfg_file),
            "prev_mtime_ns": stale_mtime_ns,
            "stat": None,
            "config": None,
        }

        # 1. Stale file MUST stay ignored
        assert (
            run_mod._sync_bridge_engine_config(str(bridge), cfg_state, player=seats_obj, held=[fd])
            is False
        )
        assert seats_obj.engine_config is None
        assert seats_file.read_text(encoding="ascii") == "*:16"

        # 2. Simulate partial mid-write JSON with newer mtime -> gracefully ignored, stat NOT poisoned
        cfg_file.write_text('{"enabled": true, "personalities": {', encoding="utf-8")
        newer_ns = stale_mtime_ns + 2_000_000_000
        os.utime(cfg_file, ns=(newer_ns, newer_ns))
        assert (
            run_mod._sync_bridge_engine_config(str(bridge), cfg_state, player=seats_obj, held=[fd])
            is False
        )
        assert cfg_state["stat"] is None
        assert seats_file.read_text(encoding="ascii") == "*:16"

        # 3. Complete valid write -> hot-reloads, refreshes seats.txt & idle seat, leaves active seat untouched
        _write_four_ai_bridge_config(cfg_file, wits_tier="tactician")
        newer_ns2 = stale_mtime_ns + 4_000_000_000
        os.utime(cfg_file, ns=(newer_ns2, newer_ns2))
        assert (
            run_mod._sync_bridge_engine_config(str(bridge), cfg_state, player=seats_obj, held=[fd])
            is True
        )
        assert seats_obj.engine_config is not None
        assert seats_obj.engine_config.wits_tier == "tactician"
        assert idle_seat.engine_config is seats_obj.engine_config
        assert active_seat.engine_config is None  # running match NOT disrupted!
        assert seats_file.read_text(encoding="ascii") == "*:4 *:8 *:12 *:16"

        # Verify Seats.places(view) immediately claims all 4 configured AIs
        view = {
            "players": [
                {"slot": 1, "current_ai": 4},
                {"slot": 2, "current_ai": 8},
                {"slot": 3, "current_ai": 12},
                {"slot": 4, "current_ai": 16},
            ]
        }
        assert seats_obj.places(view) == [1, 2, 3, 4]

        # Unchanged file on subsequent notification -> fast no-op
        assert (
            run_mod._sync_bridge_engine_config(str(bridge), cfg_state, player=seats_obj, held=[fd])
            is False
        )

        # 4. If a seat has halted/dropped, subsequent config update MUST NOT overwrite seats.txt
        active_seat.stopped = True
        run_mod.drop_seat([fd], str(bridge), [2, 3])
        assert seats_file.read_text(encoding="ascii") == "2:* 3:*"
        _write_four_ai_bridge_config(cfg_file, wits_tier="nemesis")
        newer_ns3 = stale_mtime_ns + 6_000_000_000
        os.utime(cfg_file, ns=(newer_ns3, newer_ns3))
        assert (
            run_mod._sync_bridge_engine_config(str(bridge), cfg_state, player=seats_obj, held=[fd])
            is True
        )
        assert seats_file.read_text(encoding="ascii") == "2:* 3:*"
    finally:
        os.close(fd)
