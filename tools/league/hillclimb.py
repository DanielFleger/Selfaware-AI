"""Unattended Multi-Balance `(mu + lambda)` Quality-Diversity Hillclimber.

Implements the 3-stage promotion funnel across `0k / 2k / 3k / 10k` gold and
`Vanilla / Ascension` balances:
- **Stage 0 (`stage0_offline_gate`)**: strict `ai.json` v2 validation, fairness
  conflict check, and deterministic offline smoke + knob-bite evaluation using
  `MindEngine` on L0 `SeatView` fixtures.
- **Stage 1 (`stage1_paired_pruning`)**: fast paired corner-swap evaluation on the
  `selection` split across Vanilla + Ascension, inter-personality JSD anti-clone
  gate (`INTER_JSD_HARD = 0.14`, `INTER_JSD_SOFT = 0.22`), Balance-Agnostic
  Composite Fitness + per-balance floor check, greedy `(mu + lambda)` QD archive
  selection (`INTRA_JSD_MIN = 0.015`), and entropy-collapse `1.75x` mutation surge.
- **Stage 2 (`stage2_holdout_gauntlet`)**: promotes top candidate ONLY after
  passing `N >= 40` held-out paired matches across Vanilla + Ascension, beating
  incumbent Balance-Agnostic Composite Fitness, clearing the per-balance floor on
  both Vanilla and Ascension, and passing paired-block bootstrap 95% CI review.

Includes a fast deterministic pure-Python simulation backend (`--simulate`) so the
entire multi-generation QD loop + `league_report.md` pipeline completes end-to-end
in `< 5 s` in CI with zero live Stronghold Crusader processes!
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai.mind.decision import DecisionContext, MindEngine
from ai.mind.profile import (
    ROLE_AFFINITY_KEYS,
    SCHEMA_LEAF_SPECS,
    AIPackV2,
    check_pack_fairness_conflicts,
    get_pack_leaf,
    load_all_personalities,
    set_pack_leaf,
    validate_pack,
)
from ai.observe.seat_view import build_seat_view
from tools.league.diversity import (
    INTER_JSD_HARD,
    INTRA_JSD_MIN,
    MUTATION_SURGE_MULTIPLIER,
    ArchiveCandidate,
    StrategyFingerprint,
    average_fingerprints,
    compute_mutation_sigma,
    evaluate_inter_clone_gate,
    jsd_matrix,
    multi_fingerprint_entropy_bits,
    select_intra_lineage_archive,
    validate_fingerprint,
)
from tools.league.ratings import (
    DEFAULT_24_SLICE_CELLS,
    DEFAULT_ANCHOR_AGENT,
    DEFAULT_MAX_BLIND_SHARE,
    DEFAULT_MAX_LOOK_GAP_TICKS,
    DEFAULT_MAX_P95_TICKS,
    DEFAULT_MIN_BALANCE_FLOOR,
    MatchOutcome,
    MultiModeRatings,
    RatingCI,
    balance_agnostic_fitness,
    check_balance_floor,
    compute_balanced_slice_fitness,
    filter_complete_parent_blocks_detailed,
    fit_mode_separated_mle_cis,
    is_live_provenance,
    paired_difference_bootstrap_ci,
    validate_competitive_panel,
)
from tools.league.report import (
    SIMULATED_MODE_LABEL,
    GenerationSummary,
    LossAutopsy,
    generate_league_report,
)
from tools.league.schedule import (
    BALANCES,
    GOLD_TIERS,
    HOLDOUT_MAPS_1V1,
    HOLDOUT_MAPS_4P,
    SELECTION_MAPS_1V1,
    MatchSpec,
    generate_1v1_paired_swaps,
    generate_2v2_mirrored_blocks,
    generate_ffa4_three_order_latin_squares,
)

EVOLVABLE_SPECS = tuple(spec for spec in SCHEMA_LEAF_SPECS if spec.evolvable)
ANCHOR_OPPONENTS: tuple[str, ...] = ("Wolf-Vanilla", "Saladin-Vanilla")

# Reference archetype packs for baseline anchor opponents in offline simulation.
_ANCHOR_PROFILES: dict[str, dict[str, Any]] = {
    "Wolf-Vanilla": {
        "power_vanilla": 0.56,
        "power_ascension": 0.54,
        "gold_curve": {0: 0.52, 2000: 0.56, 3000: 0.58, 10000: 0.60},
        "dominant_role": "heavy_melee",
    },
    "Saladin-Vanilla": {
        "power_vanilla": 0.54,
        "power_ascension": 0.55,
        "gold_curve": {0: 0.55, 2000: 0.54, 3000: 0.55, 10000: 0.56},
        "dominant_role": "ranged_dps",
    },
}


# ---------------------------------------------------------------------------
# Pack Genotype Vector, Mutation & Fingerprint Projection
# ---------------------------------------------------------------------------


def pack_to_vector(pack: AIPackV2) -> tuple[float, ...]:
    """Encode evolvable leaf parameters of an `AIPackV2` into normalized `[0, 1]` coordinates."""
    raw = pack.to_dict()
    vec: list[float] = []
    for spec in EVOLVABLE_SPECS:
        val = get_pack_leaf(raw, spec.path)
        if spec.kind == "bool":
            vec.append(1.0 if val else 0.0)
        else:
            lo = float(spec.low)
            hi = float(spec.high)
            vec.append((float(val) - lo) / max(1e-9, hi - lo))
    return tuple(vec)


def mutate_pack(
    pack: AIPackV2,
    rng: random.Random,
    *,
    sigma: float = 0.14,
    mutation_prob: float = 0.35,
    candidate_suffix: str = "",
) -> AIPackV2:
    """Apply bounded Gaussian / flip mutation to evolvable leaf parameters."""
    raw = copy.deepcopy(pack.to_dict())
    mutated_any = False
    for spec in EVOLVABLE_SPECS:
        if rng.random() > mutation_prob:
            continue
        mutated_any = True
        cur = get_pack_leaf(raw, spec.path)
        if spec.kind == "bool":
            raw = set_pack_leaf(raw, spec.path, not bool(cur))
        elif spec.kind == "int":
            lo, hi = int(spec.low), int(spec.high)
            delta = rng.gauss(0.0, sigma * (hi - lo))
            nxt = max(lo, min(hi, int(round(int(cur) + delta))))
            raw = set_pack_leaf(raw, spec.path, nxt)
        elif spec.kind == "float":
            lo, hi = float(spec.low), float(spec.high)
            delta = rng.gauss(0.0, sigma * (hi - lo))
            nxt = round(max(lo, min(hi, float(cur) + delta)), 4)
            raw = set_pack_leaf(raw, spec.path, nxt)

    if not mutated_any:
        # Guarantee offspring differs from parent on at least one parameter
        spec = EVOLVABLE_SPECS[rng.randrange(len(EVOLVABLE_SPECS))]
        cur = get_pack_leaf(raw, spec.path)
        if spec.kind == "bool":
            raw = set_pack_leaf(raw, spec.path, not bool(cur))
        elif spec.kind == "int":
            lo, hi = int(spec.low), int(spec.high)
            step = max(1, int(round(0.08 * (hi - lo))))
            nxt = cur + step if cur + step <= hi else max(lo, cur - step)
            raw = set_pack_leaf(raw, spec.path, int(nxt))
        else:
            lo, hi = float(spec.low), float(spec.high)
            step = 0.08 * (hi - lo)
            nxt = cur + step if cur + step <= hi else max(lo, cur - step)
            raw = set_pack_leaf(raw, spec.path, round(float(nxt), 4))

    if candidate_suffix:
        # Keep id schema-valid (`^[a-z][a-z0-9_-]{1,31}$`)
        base_id = pack.id[:22]
        raw["id"] = f"{base_id}_{candidate_suffix}"[:32]
    return validate_pack(raw)


def fingerprint_from_pack(
    pack: AIPackV2,
    *,
    balance: str = "vanilla",
    start_gold: int = 3000,
) -> StrategyFingerprint:
    """Derive a deterministic 4-track visible `StrategyFingerprint` from a pack & match setting."""
    aff = pack.military.role_affinity.as_mapping()
    gold_factor = 1.15 if start_gold >= 3000 else 0.85
    bal_siege = 1.12 if balance == "ascension" else 1.0
    units = {
        "stealth_strike": aff["stealth_strike"] ** 1.4,
        "fire_raider": aff["fire_raider"] ** 1.4 * (1.15 if start_gold <= 2000 else 0.90),
        "ranged_dps": aff["ranged_dps"] ** 1.4,
        "heavy_melee": aff["heavy_melee"] ** 1.4 * gold_factor,
        "siege_breach": aff["siege_breach"] ** 1.4 * bal_siege,
        "mobile_skirmish": aff["mobile_skirmish"] ** 1.4,
    }
    eco = pack.economy
    economy_chains = {
        "apple_orchards": max(0.05, eco.food_reserve_units / 80.0),
        "bread_chain": max(0.05, (eco.growth_horizon_ticks / 38400.0) * 1.4),
        "ale_inns": max(0.05, (eco.pop_buffer - 45) / 50.0),
        "weapon_workshops": max(
            0.05, eco.weapon_prod_vs_merc_bias * (1.3 if eco.retool_fletchers else 0.8)
        ),
        "mercenary_gold": max(0.05, (1.0 - eco.weapon_prod_vs_merc_bias) * 1.4),
        "resource_extraction": max(
            0.05, eco.wood_reserve_months * 0.55 + (0.35 if eco.relocate_stockpile else 0.0)
        ),
    }
    castle = pack.castle
    phase_weight = {
        "PROTECT_VITALS": 0.2,
        "SECURE_FRONT": 0.5,
        "ENCLOSE": 0.9,
        "GARRISON": 1.15,
        "EXTEND": 1.5,
    }[castle.target_phase]
    fortification = {
        "granary_ring": max(0.02, castle.granary_ring_priority * 1.2),
        "moat": max(0.02, castle.moat_roi_multiplier * 0.8),
        "towers": max(0.02, castle.tower_investment_bias * 0.9),
        "full_enclosure": max(0.02, (castle.enclose_perimeter_max_tiles / 360.0) * phase_weight),
        "front_wall": max(0.02, (1.0 - castle.enclose_perimeter_max_tiles / 420.0) * 0.9),
        "minimal_keep": max(0.02, (1.8 - phase_weight) * 0.7),
    }
    strat = pack.portfolio.primary_strategy
    tempo_posture = {
        "early_raid": (1.6 if strat == "mil.raid_race" else 0.25)
        + (1.0 - pack.military.risk_quantile),
        "eco_boom": (1.6 if strat == "eco.growth_first" else 0.25)
        + eco.growth_horizon_ticks / 38400.0,
        "turtle_scale": (1.6 if strat == "mil.turtle_then_strike" else 0.25)
        + pack.military.defence_chest_coverage * 0.45,
        "siege_push": aff["siege_breach"] * 0.75 + pack.military.risk_quantile * 0.5,
        "multi_front": pack.military.multi_front_split_bias * 1.4,
        "ally_support": (
            pack.team.ally_defense_priority
            + pack.team.tribute_surplus_share * 2.0
            + pack.team.joint_strike_bias
        )
        * 0.4,
    }
    return StrategyFingerprint.from_counts(
        units=units,
        economy_chains=economy_chains,
        fortification=fortification,
        tempo_posture=tempo_posture,
    )


# ---------------------------------------------------------------------------
# Stage 0 Offline Smoke & Knob-Bite Gate
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Stage0Result:
    passed: bool
    errors: tuple[str, ...]
    unique_actions: int


def _smoke_seat_view(*, combat: bool = False) -> Any:
    goods = [0] * 24
    goods[1] = 80
    goods[3] = 40
    goods[12] = 60
    goods[14] = 900
    raw_view = {
        "tick": 1600,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "popularity": 7200,
                "population": 28,
                "housing": 32,
                "tax_level": 4,
                "rations": 2,
                "goods": goods,
            },
            {"slot": 2, "team": 2, "seat_kind": "shc_ai", "goods": [0] * 24},
        ],
        "units": {"1:1": 18, "1:55": 1, "2:55": 1},
        "buildings": {"1:8": 1, "1:12": 2, "1:26": 1, "2:8": 1},
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": 55, "x": 100, "y": 100, "health": 120000},
        {
            "nr": 10,
            "owner": 1,
            "type": 70,
            "x": 104,
            "y": 100,
            "health": 600,
            "state": 106 if combat else 1,
        },
        {
            "nr": 11,
            "owner": 1,
            "type": 75,
            "x": 105,
            "y": 101,
            "health": 800,
            "state": 106 if combat else 1,
        },
        {"nr": 2, "owner": 2, "type": 55, "x": 280, "y": 280, "health": 150000},
        {
            "nr": 3,
            "owner": 2,
            "type": 75,
            "x": 125,
            "y": 105,
            "health": 400,
            "state": 106 if combat else 1,
        },
    ]
    return build_seat_view(
        raw_view,
        raw_units,
        {1: (100, 100), 2: (280, 280)},
        1,
        fairness="fair_vs_shc_ai",
        seat_kinds={2: "shc_ai"},
    )


def stage0_offline_gate(pack: AIPackV2) -> Stage0Result:
    """Stage 0: schema validation + fairness conflict check + deterministic MindEngine smoke."""
    errors: list[str] = []
    try:
        validate_pack(pack.to_dict())
    except Exception as exc:
        return Stage0Result(False, (str(exc),), 0)

    conflicts = check_pack_fairness_conflicts(pack)
    if conflicts:
        errors.extend(conflicts)

    engine = MindEngine(pack)
    sv_peace = _smoke_seat_view(combat=False)
    sv_combat = _smoke_seat_view(combat=True)
    state = engine.new_state(1)
    bundle_peace = engine.evaluate(sv_peace, state, context=DecisionContext(open_front_targets=3))
    bundle_combat = engine.evaluate(sv_combat, state, context=DecisionContext(open_front_targets=3))
    actions = {
        bundle_peace.economy_intent.action,
        bundle_peace.military_intent.action,
        bundle_peace.castle_intent.action,
        bundle_combat.economy_intent.action,
        bundle_combat.military_intent.action,
    }
    if not bundle_peace.audit_trace or len(actions) < 2:
        errors.append("Stage 0 smoke failed: degenerate MindEngine output")

    return Stage0Result(not errors, tuple(errors), len(actions))


# ---------------------------------------------------------------------------
# Pure-Python Offline Dry-Run Match Simulator (`--simulate`)
# ---------------------------------------------------------------------------


def _pack_strength_score(
    pack: AIPackV2,
    *,
    balance: str,
    start_gold: int,
    mode: str,
) -> float:
    """Analytical match-strength model grounded in `AIPackV2` traits, gold tier & balance."""
    eco = pack.economy
    mil = pack.military
    castle = pack.castle
    team = pack.team
    aff = mil.role_affinity

    # Balance-sensitive role synergies (Ascension buffs siege & heavy melee; Vanilla favors ranged & stealth)
    if balance == "ascension":
        role_score = (
            0.22 * aff.heavy_melee
            + 0.24 * aff.siege_breach
            + 0.20 * aff.ranged_dps
            + 0.14 * aff.mobile_skirmish
            + 0.10 * aff.stealth_strike
            + 0.10 * aff.fire_raider
        )
    else:
        role_score = (
            0.24 * aff.ranged_dps
            + 0.20 * aff.stealth_strike
            + 0.16 * aff.fire_raider
            + 0.16 * aff.mobile_skirmish
            + 0.14 * aff.heavy_melee
            + 0.10 * aff.siege_breach
        )

    # Gold-tier eco fit (0k rewards eco discipline & relocation; 10k rewards fast army & workshops)
    if start_gold == 0:
        eco_fit = (
            0.28 * (1.0 if eco.relocate_stockpile else 0.4)
            + 0.22 * (eco.growth_horizon_ticks / 38400.0)
            + 0.25 * (1.0 - abs(eco.fear_factor_eco_target + 4) / 5.0)
            + 0.25 * (1.0 - abs(eco.pop_buffer - 78) / 45.0)
        )
    elif start_gold <= 3000:
        eco_fit = (
            0.25 * (1.0 if eco.retool_fletchers else 0.55)
            + 0.25 * (1.0 - abs(eco.payback_max_months - 16) / 32.0)
            + 0.25 * (1.0 - abs(eco.wood_reserve_months - 1.1) / 2.5)
            + 0.25 * (1.0 - abs(eco.food_reserve_units - 55) / 110.0)
        )
    else:  # 10k
        eco_fit = (
            0.35 * (1.0 - abs(eco.weapon_prod_vs_merc_bias - 0.55))
            + 0.35 * (1.0 - abs(eco.fear_factor_combat_target - 3) / 10.0)
            + 0.30 * (1.0 - abs(mil.risk_quantile - 0.55) / 0.65)
        )

    micro_fit = (
        0.35 * mil.counter_adaptation_weight
        + 0.25 * mil.multi_front_split_bias
        + 0.20 * (1.0 - abs(mil.defence_chest_coverage - 1.2) / 1.5)
        + 0.20 * (1.0 - abs(mil.lord_sortie_min_hp_frac - 0.60) / 0.70)
    )
    castle_fit = (
        0.30 * (castle.granary_ring_priority / 1.5)
        + 0.35 * (castle.moat_roi_multiplier / 2.5)
        + 0.35 * (castle.tower_investment_bias / 2.0)
    )
    team_fit = (
        0.40 * (team.ally_defense_priority / 2.0)
        + 0.30 * (team.tribute_surplus_share / 0.6)
        + 0.30 * (team.joint_strike_bias / 2.0)
    )

    if mode == "2v2":
        raw = (
            0.32 * role_score
            + 0.24 * eco_fit
            + 0.16 * micro_fit
            + 0.10 * castle_fit
            + 0.18 * team_fit
        )
    elif mode == "ffa4":
        raw = 0.30 * role_score + 0.26 * eco_fit + 0.18 * micro_fit + 0.26 * castle_fit
    else:
        raw = 0.38 * role_score + 0.28 * eco_fit + 0.22 * micro_fit + 0.12 * castle_fit

    # Map cleanly to ~[0.35, 0.85] strength scale
    return 0.30 + 0.42 * raw


def _deterministic_match_seed(spec_seed: int, match_id: str) -> int:
    """Stable SHA-256 seed immune to Python's randomized `PYTHONHASHSEED`."""
    digest = hashlib.sha256(f"{spec_seed}:{match_id}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def simulate_match(
    spec: MatchSpec,
    packs_by_id: Mapping[str, AIPackV2],
) -> tuple[MatchOutcome, dict[str, StrategyFingerprint], list[LossAutopsy]]:
    """Deterministic pure-Python simulator for 1v1, 2v2, and 4p FFA matches."""
    rng = random.Random(_deterministic_match_seed(spec.seed, spec.match_id))
    team_seats: dict[int, list[Any]] = defaultdict(list)
    for s in spec.seats:
        team_seats[s.team].append(s)

    ordered_team_ids = sorted(team_seats.keys())
    teams_tuple: list[tuple[str, ...]] = []
    team_scores: list[float] = []
    fps: dict[str, StrategyFingerprint] = {}

    for tid in ordered_team_ids:
        members = tuple(s.agent_id for s in team_seats[tid])
        teams_tuple.append(members)
        score_sum = 0.0
        for s in team_seats[tid]:
            aid = s.agent_id
            if aid in packs_by_id:
                p = packs_by_id[aid]
                base = _pack_strength_score(
                    p, balance=spec.balance, start_gold=spec.start_gold, mode=spec.mode
                )
                fps[aid] = fingerprint_from_pack(
                    p, balance=spec.balance, start_gold=spec.start_gold
                )
            elif aid in _ANCHOR_PROFILES:
                prof = _ANCHOR_PROFILES[aid]
                bal_key = "power_ascension" if spec.balance == "ascension" else "power_vanilla"
                base = 0.5 * prof[bal_key] + 0.5 * prof["gold_curve"].get(spec.start_gold, 0.55)
            else:
                base = 0.52
            # Small reproducible corner effect (neutralized across paired swaps / Latin squares!)
            corner_bias = 0.025 if s.corner in (0, 2) else -0.025
            noise = rng.gauss(0.0, 0.075)
            score_sum += base + corner_bias + noise
        team_scores.append(score_sum)

    # Convert noisy team scores into 1-based placement ranks
    indexed = sorted(range(len(team_scores)), key=lambda i: -team_scores[i])
    ranks = [0] * len(team_scores)
    for pos, idx in enumerate(indexed):
        ranks[idx] = pos + 1

    # Detect rare close draws in 1v1/2v2
    status = "completed"
    if len(team_scores) == 2 and abs(team_scores[0] - team_scores[1]) < 0.008:
        ranks = [1, 1]
        status = "draw"

    duration_ticks = int(
        max(
            6400,
            min(
                72_000,
                round(28_000 - spec.start_gold * 0.9 + rng.gauss(0.0, 4200.0)),
            ),
        )
    )
    action_counts = {
        f"t{i}_orders": int(max(10, round(40 + team_scores[i] * 80 + rng.randint(0, 15))))
        for i in range(len(teams_tuple))
    }

    outcome = MatchOutcome(
        match_id=spec.match_id,
        block_id=spec.block_id,
        mode=spec.mode,
        balance=spec.balance,
        start_gold=spec.start_gold,
        map_name=spec.map_name,
        split=spec.split,
        teams=tuple(teams_tuple),
        ranks=tuple(ranks),
        duration_ticks=duration_ticks,
        status=status,
        action_counts=action_counts,
        metadata={"simulated": True, "freeze_learning": spec.freeze_learning},
    )

    autopsies: list[LossAutopsy] = []
    if status == "completed":
        winner_idx = indexed[0]
        winner_agent = teams_tuple[winner_idx][0]
        if winner_agent in packs_by_id:
            aff = packs_by_id[winner_agent].military.role_affinity.as_mapping()
            dom_role = max(ROLE_AFFINITY_KEYS, key=lambda r: aff[r])
        elif winner_agent in _ANCHOR_PROFILES:
            dom_role = _ANCHOR_PROFILES[winner_agent]["dominant_role"]
        else:
            dom_role = "ranged_dps"
        for idx, rk in enumerate(ranks):
            if rk > 1:
                for loser in teams_tuple[idx]:
                    if loser in packs_by_id:
                        autopsies.append(
                            LossAutopsy(
                                agent_id=loser,
                                opponent_id=winner_agent,
                                mode=spec.mode,
                                balance=spec.balance,
                                start_gold=spec.start_gold,
                                map_name=spec.map_name,
                                duration_ticks=duration_ticks,
                                enemy_dominant_role=dom_role,
                                diagnosis=(
                                    f"Lost {spec.balance} {spec.start_gold}g {spec.mode} vs "
                                    f"{winner_agent} ({dom_role} pressure)"
                                ),
                            )
                        )
    return outcome, fps, autopsies


# ---------------------------------------------------------------------------
# Stage 1 & Stage 2 (mu + lambda) QD Hillclimbing Driver
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HillclimbResult:
    generations: tuple[GenerationSummary, ...]
    champions: Mapping[str, AIPackV2]
    all_outcomes: tuple[MatchOutcome, ...]
    holdout_outcomes: tuple[MatchOutcome, ...]
    mle_cis: Mapping[str, RatingCI]
    multi_mode: MultiModeRatings
    fingerprints: Mapping[str, StrategyFingerprint]
    promotion_summary: Mapping[str, Any]
    report_markdown: str
    report_path: Path | None
    mode_mle_cis: Mapping[str, Mapping[str, RatingCI]] = ()  # type: ignore[assignment]


def _compute_agent_fitness(
    agent_id: str,
    outcomes: Sequence[MatchOutcome],
) -> tuple[float, float, float, list[float]]:
    by_bal: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    by_slice: dict[tuple[str, int], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for o in outcomes:
        if not o.is_scoreable:
            continue
        ranks = o.effective_ranks
        k = len(o.teams)
        for team, rk in zip(o.teams, ranks, strict=True):
            if agent_id not in team:
                continue
            tied = sum(1 for r in ranks if r == rk)
            worse = sum(1 for r in ranks if r > rk)
            frac = (worse + 0.5 * (tied - 1)) / max(1.0, float(k - 1))
            by_bal[o.balance][0] += frac
            by_bal[o.balance][1] += 1.0
            by_slice[(o.balance, o.start_gold)][0] += frac
            by_slice[(o.balance, o.start_gold)][1] += 1.0

    v_wr = by_bal["vanilla"][0] / max(1.0, by_bal["vanilla"][1])
    a_wr = by_bal["ascension"][0] / max(1.0, by_bal["ascension"][1])
    slice_wrs = [sc / cnt for sc, cnt in by_slice.values() if cnt > 0]
    fit = balance_agnostic_fitness(v_wr, a_wr, slice_wrs)
    return fit, v_wr, a_wr, slice_wrs


def _evaluate_champion_diversity_gate(
    candidate_id: str,
    champion_fingerprints: Mapping[str, StrategyFingerprint],
    *,
    inter_jsd_hard: float = INTER_JSD_HARD,
) -> tuple[bool, float, float, list[str], dict[str, tuple[str, ...]]]:
    """Bind promotion diversity strictly to `candidate_id` with valid non-empty evidence.

    Returns `(diversity_ok, min_pair_jsd, candidate_min_peer_jsd, jsd_violations, fp_errors)`.

    Enforces (Astra P0.1 + P0.2):
    - `champion_fingerprints` must be a mapping with string champion IDs containing
      `candidate_id` plus >= 1 peer/incumbent (mixed `int`/`str` keys fail closed cleanly,
      never raising `TypeError`).
    - `candidate_id` AND every incumbent/peer fingerprint MUST pass `validate_fingerprint(...)`
      (non-empty, finite, non-negative, normalized, sufficient per-track observed mass
      `>= MIN_TRACK_OBSERVED_MASS`, and safe against overflowing numeric weights).
    - Evaluates candidate vs every incumbent/peer (and all roster pairs) over re-normalized
      observed behavior (excluding synthetic `none` padding) against `inter_jsd_hard`.
    """
    jsd_violations: list[str] = []
    fp_errors: dict[str, tuple[str, ...]] = {}
    if not isinstance(candidate_id, str) or not candidate_id:
        jsd_violations.append(f"invalid_candidate_id ({candidate_id!r})")
        return False, 0.0, 0.0, jsd_violations, fp_errors
    if not isinstance(champion_fingerprints, Mapping):
        jsd_violations.append("missing_candidate_fingerprint")
        jsd_violations.append("invalid_champion_fingerprints_mapping")
        return False, 0.0, 0.0, jsd_violations, fp_errors

    raw_keys = list(champion_fingerprints.keys())
    bad_keys = [k for k in raw_keys if not isinstance(k, str) or not k]
    if bad_keys:
        for bk in bad_keys:
            label = repr(bk)
            fp_errors[label] = (f"invalid_champion_id_type:{type(bk).__name__}",)
            jsd_violations.append(
                f"empty_or_invalid_fingerprint:{label} (invalid_champion_id_type:{type(bk).__name__})"
            )
        return False, 0.0, 0.0, jsd_violations, fp_errors

    names = sorted(raw_keys)
    if candidate_id not in champion_fingerprints:
        jsd_violations.append(
            f"missing_candidate_fingerprint ({candidate_id!r} absent from champion_fingerprints)"
        )

    peers = [n for n in names if n != candidate_id]
    if len(peers) < 1:
        jsd_violations.append(
            f"insufficient_champion_fingerprints ({len(names)} < 2; need candidate "
            f"{candidate_id!r} plus >= 1 peer/incumbent)"
        )

    for name in names:
        try:
            vres = validate_fingerprint(champion_fingerprints[name])
        except (TypeError, ValueError, OverflowError) as exc:
            fp_errors[name] = (f"fingerprint_exception:{type(exc).__name__}",)
            jsd_violations.append(f"empty_or_invalid_fingerprint:{name} ({exc})")
            continue
        if not vres.valid:
            fp_errors[name] = vres.reasons
            jsd_violations.append(
                f"empty_or_invalid_fingerprint:{name} ({', '.join(vres.reasons)})"
            )

    if jsd_violations:
        return False, 0.0, 0.0, jsd_violations, fp_errors

    try:
        mat = jsd_matrix(champion_fingerprints)
    except (TypeError, ValueError, OverflowError) as exc:
        jsd_violations.append(f"invalid_fingerprint_jsd ({exc})")
        return False, 0.0, 0.0, jsd_violations, fp_errors
    candidate_min_peer_jsd = 1.0
    for peer in peers:
        d = mat[candidate_id][peer].composite
        if d < candidate_min_peer_jsd:
            candidate_min_peer_jsd = d
        if d < inter_jsd_hard:
            jsd_violations.append(f"{candidate_id} vs {peer} ({d:.4f} < {inter_jsd_hard:.2f})")

    min_pair_jsd = candidate_min_peer_jsd
    for i in range(len(peers)):
        for j in range(i + 1, len(peers)):
            a, b = peers[i], peers[j]
            d = mat[a][b].composite
            if d < min_pair_jsd:
                min_pair_jsd = d
            if d < inter_jsd_hard:
                jsd_violations.append(f"{a} vs {b} ({d:.4f} < {inter_jsd_hard:.2f})")

    diversity_ok = len(jsd_violations) == 0
    return diversity_ok, min_pair_jsd, candidate_min_peer_jsd, jsd_violations, fp_errors


def evaluate_stage2_promotion(
    *,
    candidate_id: str,
    incumbent_id: str,
    holdout_outcomes: Sequence[MatchOutcome],
    mle_cis: Mapping[str, RatingCI],
    champion_fingerprints: Mapping[str, StrategyFingerprint],
    min_matches: int = 40,
    min_balance_floor: float = DEFAULT_MIN_BALANCE_FLOOR,
    inter_jsd_hard: float = INTER_JSD_HARD,
    simulated: bool = True,
) -> dict[str, Any]:
    """Enforce ALL 4 stated Stage 2 promotion criteria with zero shortcuts.

    A candidate is promoted (`promoted=True`) ONLY if EVERY criterion holds:
    1. Unique, valid scoreable `split == "holdout"` matches for candidate >= `min_matches`
       (selection matches, duplicate `match_id` rows, and crashes/hangs/invalid excluded).
    2. Per-balance floor met on BOTH Vanilla and Ascension (`>= min_balance_floor`).
    3. Candidate strictly beats incumbent on BOTH Balance-Agnostic Composite Fitness AND
       paired-block bootstrap Elo 95% lower bound (`candidate.ci_low_95 > incumbent.point_elo`).
    4. At least 2 champion fingerprints are evaluated AND hard inter-personality JSD
       diversity floor is satisfied across ALL champion pairs (ZERO pairs below
       `inter_jsd_hard = 0.14`).
    """
    raw_holdout: list[MatchOutcome] = []
    seen_match_ids: set[str] = set()
    unique_holdout: list[MatchOutcome] = []
    non_holdout_excluded = 0
    duplicate_match_ids_excluded = 0
    for o in holdout_outcomes:
        if o.split != "holdout":
            non_holdout_excluded += 1
            continue
        raw_holdout.append(o)
        if o.match_id in seen_match_ids:
            duplicate_match_ids_excluded += 1
            continue
        seen_match_ids.add(o.match_id)
        unique_holdout.append(o)

    # When `simulated=False`, NEVER allow simulated/synthetic/non-live outcomes to pass as LIVE!
    simulated_outcomes_rejected = 0
    non_live_outcomes_rejected = 0
    provenance_ok = True
    if not simulated:
        for o in raw_holdout:
            if o.is_simulated_or_synthetic:
                simulated_outcomes_rejected += 1
            elif not is_live_provenance(o):
                non_live_outcomes_rejected += 1
        provenance_ok = (
            len(raw_holdout) > 0
            and simulated_outcomes_rejected == 0
            and non_live_outcomes_rejected == 0
        )

    valid_matches = sum(
        1
        for o in unique_holdout
        if o.is_scoreable and any(candidate_id in team for team in o.teams)
    )
    matches_ok = valid_matches >= int(min_matches)

    cand_fit, cand_v_wr, cand_a_wr, _ = _compute_agent_fitness(candidate_id, unique_holdout)
    inc_fit, _inc_v_wr, _inc_a_wr, _ = _compute_agent_fitness(incumbent_id, unique_holdout)
    floor_ok, floor_msg = check_balance_floor(cand_v_wr, cand_a_wr, min_floor=min_balance_floor)

    cand_ci = mle_cis.get(candidate_id)
    inc_ci = mle_cis.get(incumbent_id)
    fitness_beats_incumbent = cand_fit > inc_fit
    elo_ci_beats_incumbent = (
        cand_ci is not None and inc_ci is not None and cand_ci.ci_low_95 > inc_ci.point_elo
    )
    incumbent_ok = fitness_beats_incumbent and elo_ci_beats_incumbent

    # Hard JSD diversity floor bound strictly to `candidate_id` + valid non-empty peers
    (
        diversity_ok,
        min_pair_jsd,
        candidate_min_peer_jsd,
        jsd_violations,
        fp_validation_errors,
    ) = _evaluate_champion_diversity_gate(
        candidate_id,
        champion_fingerprints,
        inter_jsd_hard=inter_jsd_hard,
    )
    candidate_fingerprint_ok = (
        isinstance(champion_fingerprints, Mapping)
        and candidate_id in champion_fingerprints
        and candidate_id not in fp_validation_errors
    )

    rejection_reasons: list[str] = []
    if not provenance_ok:
        rejection_reasons.append(
            f"live_provenance_required (simulated={simulated_outcomes_rejected}, "
            f"non_live={non_live_outcomes_rejected}, total_holdout={len(raw_holdout)})"
        )
    if not matches_ok:
        rejection_reasons.append(f"valid_holdout_matches={valid_matches} < {min_matches}")
    if not floor_ok:
        rejection_reasons.append(floor_msg)
    if not fitness_beats_incumbent:
        rejection_reasons.append(
            f"candidate_fitness={cand_fit:.4f} <= incumbent_fitness={inc_fit:.4f}"
        )
    if not elo_ci_beats_incumbent:
        c_lo = cand_ci.ci_low_95 if cand_ci is not None else float("nan")
        i_elo = inc_ci.point_elo if inc_ci is not None else float("nan")
        rejection_reasons.append(f"candidate_elo_ci_low={c_lo:.2f} <= incumbent_elo={i_elo:.2f}")
    if not diversity_ok:
        for v in jsd_violations:
            if v.startswith(("missing_candidate_fingerprint", "empty_or_invalid_fingerprint")):
                rejection_reasons.append(v)
        rejection_reasons.append(f"inter_jsd_hard_violations={jsd_violations}")

    promoted = provenance_ok and matches_ok and floor_ok and incumbent_ok and diversity_ok
    return {
        "mode": SIMULATED_MODE_LABEL if simulated else "LIVE",
        "simulated": bool(simulated),
        "simulated_smoke_passed": bool(promoted) if simulated else False,
        "competitive_promoted": False,
        "provenance_ok": provenance_ok,
        "simulated_outcomes_rejected": simulated_outcomes_rejected,
        "non_live_outcomes_rejected": non_live_outcomes_rejected,
        "lead_champion": candidate_id,
        "incumbent_id": incumbent_id,
        "holdout_matches_for_lead": valid_matches,
        "required_min_holdout_matches": int(min_matches),
        "non_holdout_excluded": non_holdout_excluded,
        "duplicate_match_ids_excluded": duplicate_match_ids_excluded,
        "matches_ok": matches_ok,
        "lead_composite_fitness": round(cand_fit, 4),
        "incumbent_composite_fitness": round(inc_fit, 4),
        "fitness_beats_incumbent": fitness_beats_incumbent,
        "lead_elo": cand_ci.point_elo if cand_ci is not None else None,
        "lead_elo_ci_low": cand_ci.ci_low_95 if cand_ci is not None else None,
        "incumbent_elo": inc_ci.point_elo if inc_ci is not None else None,
        "elo_ci_beats_incumbent": elo_ci_beats_incumbent,
        "lead_balance_floor": floor_msg,
        "floor_ok": floor_ok,
        "candidate_fingerprint_ok": candidate_fingerprint_ok,
        "candidate_min_peer_jsd": round(candidate_min_peer_jsd, 4),
        "fingerprint_validation_errors": dict(fp_validation_errors),
        "min_inter_personality_jsd": round(min_pair_jsd, 4),
        "jsd_violations": jsd_violations,
        "diversity_ok": diversity_ok,
        "rejection_reasons": rejection_reasons,
        "promoted": promoted,
    }


def evaluate_competitive_promotion(
    *,
    candidate_id: str,
    incumbent_id: str,
    holdout_outcomes: Sequence[MatchOutcome],
    champion_fingerprints: Mapping[str, StrategyFingerprint],
    min_parent_blocks: int = 40,
    min_blocks_per_cell: int = 2,
    required_cells: Sequence[tuple[str, int, str]] | None = None,
    min_balance_floor: float = DEFAULT_MIN_BALANCE_FLOOR,
    max_mode_regression: float = -0.03,
    inter_jsd_hard: float = INTER_JSD_HARD,
    n_resamples: int = 400,
    seed: int = 20260226,
    primary_mode: str | None = None,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[MatchSpec] | Mapping[str, Any] | None = None,
    require_schedule: bool = True,
    max_crash_exclusion_rate: float = 0.05,
    quality_by_match_id: Mapping[str, Mapping[str, Any]] | None = None,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    max_look_gap_ticks: float | None = DEFAULT_MAX_LOOK_GAP_TICKS,
    max_blind_share: float | None = DEFAULT_MAX_BLIND_SHARE,
    require_quality_metrics: bool = True,
    require_controller_evidence: bool = True,
    require_single_revision: bool = True,
) -> dict[str, Any]:
    """Enforce Doctrine Section 10.2 competitive promotion gate with ZERO synthetic loopholes.

    Hard requirements for `promoted=True`:
    1. Real-match provenance ONLY: EVERY raw holdout outcome MUST carry explicit
       `provenance='live'` with neither `simulated` nor `synthetic` truthy. ANY
       synthetic/simulated/untagged outcome OR ANY duplicate `match_id` HARD-REJECTS!
    2. Complete matched parent blocks: crashes/hangs/invalids/incomplete subblocks or
       truncated parent blocks (`1v1 != 2`, `2v2 < 4` mirrored, `ffa4 < 12` 3-order) exclude
       their entire parent block; requires `>= min_parent_blocks` complete matched blocks.
    3. Equal-weighted 24-slice coverage & per-balance floors: BOTH `candidate` AND
       `incumbent` matched-pair coverage present in EVERY required `(balance, start_gold, mode)`
       cell with `>= min_blocks_per_cell` (default 2) complete blocks AND in EVERY required
       mode (`1v1`, `2v2`, `ffa4`), AND BOTH Vanilla and Ascension balanced means
       `>= min_balance_floor`.
    4. Paired-difference bootstrap one-sided 95% lower bounds on whole matched parent blocks:
       `ΔF_low > 0.0`, `Δrating_low > 0.0` (and primary-mode `Δrating_low > 0.0` if specified),
       and NO mode lower bound `< max_mode_regression` (default `-0.03`).
    5. Inter-personality JSD diversity gate: `>= 2` champion fingerprints and ZERO pairs
       below `inter_jsd_hard = 0.14`.
    """
    raw_holdout: list[MatchOutcome] = []
    non_holdout_excluded = 0
    for o in holdout_outcomes:
        if o.split != "holdout":
            non_holdout_excluded += 1
            continue
        raw_holdout.append(o)

    # 1. Hard real-match provenance & duplicate match_id check across ALL raw holdout rows
    #    BEFORE any deduplication so an appended simulated duplicate NEVER passes!
    simulated_outcomes_rejected = 0
    non_live_outcomes_rejected = 0
    raw_by_mid: dict[str, list[MatchOutcome]] = defaultdict(list)
    for o in raw_holdout:
        raw_by_mid[o.match_id].append(o)
        if o.is_simulated_or_synthetic:
            simulated_outcomes_rejected += 1
        elif not is_live_provenance(o):
            non_live_outcomes_rejected += 1

    duplicate_match_ids = sorted(mid for mid, grp in raw_by_mid.items() if len(grp) > 1)
    duplicate_match_ids_excluded = sum(len(grp) - 1 for grp in raw_by_mid.values() if len(grp) > 1)
    no_duplicate_match_ids_ok = len(duplicate_match_ids) == 0

    # 1b. Single authoritative competitive eligibility validator (Astra P0 #2):
    #     Enforces verified live provenance, unconditional freeze_learning=True, fair ausgleich==3,
    #     zero errors/halts, controller & quality evidence, single clean code revision,
    #     unique non-stale attempt IDs, and parent-block sibling tainting.
    panel_elig = validate_competitive_panel(
        raw_holdout,
        expected_schedule=expected_schedule,
        quality_by_match_id=quality_by_match_id,
        max_p95_ticks=max_p95_ticks,
        max_look_gap_ticks=max_look_gap_ticks,
        max_blind_share=max_blind_share,
        require_quality_metrics=require_quality_metrics,
        require_controller_evidence=require_controller_evidence,
        require_single_revision=require_single_revision,
        split_filter="holdout",
    )
    eligibility_ok = panel_elig.ok

    provenance_ok = (
        len(raw_holdout) > 0
        and simulated_outcomes_rejected == 0
        and non_live_outcomes_rejected == 0
        and panel_elig.provenance_ok
    )

    # Exclude non-live rows, duplicate match_ids, and any corrupted/quality-failed parent blocks
    # while keeping genuine runtime crash rows so `filter_complete_parent_blocks_detailed`
    # classifies them accurately under `crash_excluded_blocks` vs `corrupted_blocks`.
    dup_mid_set = set(duplicate_match_ids)
    corrupted_elig_pids = panel_elig.corrupted_tainted_parent_block_ids
    live_outcomes = [
        o
        for o in raw_holdout
        if is_live_provenance(o)
        and o.match_id not in dup_mid_set
        and o.effective_parent_block_id not in corrupted_elig_pids
    ]

    # 2. Complete matched parent blocks (only from verified eligible live holdout outcomes!)
    complete_blocks, crash_excluded_blocks, sched_corrupted_blocks = (
        filter_complete_parent_blocks_detailed(
            live_outcomes,
            split_filter="holdout",
            require_complete_blocks=True,
            require_mirrored_2v2=require_mirrored_2v2,
            require_three_order_ffa4=require_three_order_ffa4,
            expected_schedule=expected_schedule,
        )
    )
    if expected_schedule is not None:
        corrupted_blocks = max(sched_corrupted_blocks, len(corrupted_elig_pids))
    else:
        corrupted_blocks = sched_corrupted_blocks + len(corrupted_elig_pids)
    excluded_tainted_blocks = crash_excluded_blocks + corrupted_blocks
    total_considered_blocks = len(complete_blocks) + excluded_tainted_blocks
    crash_exclusion_rate = (
        float(crash_excluded_blocks) / float(total_considered_blocks)
        if total_considered_blocks > 0
        else 0.0
    )
    crash_rate_ok = crash_exclusion_rate <= float(max_crash_exclusion_rate)
    schedule_supplied_ok = (expected_schedule is not None) or (not require_schedule)
    schedule_integrity_ok = (
        schedule_supplied_ok and (corrupted_blocks == 0) and crash_rate_ok and eligibility_ok
    )
    complete_live_outcomes = [o for pid in sorted(complete_blocks) for o in complete_blocks[pid]]

    req_cells = (
        DEFAULT_24_SLICE_CELLS
        if required_cells is None
        else tuple((str(b), int(g), str(m)) for b, g, m in required_cells)
    )
    required_modes = tuple(sorted({m for _b, _g, m in req_cells}))
    min_per_cell = max(1, int(min_blocks_per_cell))

    # 3. Equal-weighted 24-slice fitness, candidate + incumbent + matched-pair cell/mode coverage
    cand_slice = compute_balanced_slice_fitness(
        complete_live_outcomes,
        candidate_id,
        required_cells=req_cells,
        min_blocks_per_cell=min_per_cell,
        require_complete_blocks=True,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    inc_slice = compute_balanced_slice_fitness(
        complete_live_outcomes,
        incumbent_id,
        required_cells=req_cells,
        min_blocks_per_cell=min_per_cell,
        require_complete_blocks=True,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )

    # Astra P0 #3: Count ONLY opposing/non-teammate matched exposure!
    # In 2v2, teammates share identical scores (`ratings.py:_agent_outcome_score`), so a 2v2
    # block where candidate and incumbent only appear as teammates has ZERO opposing signal
    # and MUST NOT count toward matched cell/mode/block coverage.
    def _block_has_opposing_exposure(items: Sequence[MatchOutcome]) -> bool:
        has_cand_non_mate = any(
            o.is_scoreable
            and any(candidate_id in team and incumbent_id not in team for team in o.teams)
            for o in items
        )
        has_inc_non_mate = any(
            o.is_scoreable
            and any(incumbent_id in team and candidate_id not in team for team in o.teams)
            for o in items
        )
        return has_cand_non_mate and has_inc_non_mate

    matched_cell_counts: dict[tuple[str, int, str], int] = defaultdict(int)
    matched_mode_counts: dict[str, int] = defaultdict(int)
    matched_opposing_pids: set[str] = set()
    for pid, items in complete_blocks.items():
        if not _block_has_opposing_exposure(items):
            continue
        matched_opposing_pids.add(pid)
        for cell in {(o.balance, int(o.start_gold), o.mode) for o in items}:
            matched_cell_counts[cell] += 1
        for m in {o.mode for o in items}:
            matched_mode_counts[m] += 1

    matched_missing_cells = tuple(c for c in req_cells if matched_cell_counts.get(c, 0) == 0)
    matched_underexposed_cells = tuple(
        c for c in req_cells if matched_cell_counts.get(c, 0) < min_per_cell
    )
    candidate_coverage_ok = cand_slice.coverage_ok
    matched_cell_coverage_ok = (len(matched_missing_cells) == 0) and (
        len(matched_underexposed_cells) == 0
    )
    incumbent_coverage_ok = inc_slice.coverage_ok and matched_cell_coverage_ok

    floor_ok, floor_msg = check_balance_floor(
        cand_slice.vanilla_mean, cand_slice.ascension_mean, min_floor=min_balance_floor
    )

    # 4. Paired-difference bootstrap CI directly on candidate - incumbent.
    #    When a hard pre-bootstrap gate already rejected promotion (provenance, duplicate IDs,
    #    corrupted/truncated schedule blocks, or missing cell/incumbent coverage), keep the
    #    point/mode diagnostics populated using a minimal resample budget so rejected verdicts
    #    return promptly without burning full bootstrap compute.
    pre_gates_ok = (
        provenance_ok
        and eligibility_ok
        and no_duplicate_match_ids_ok
        and schedule_integrity_ok
        and candidate_coverage_ok
        and incumbent_coverage_ok
        and matched_cell_coverage_ok
    )
    eff_resamples = int(n_resamples) if pre_gates_ok else min(int(n_resamples), 10)
    paired_ci = paired_difference_bootstrap_ci(
        complete_live_outcomes,
        candidate_id,
        incumbent_id,
        n_resamples=eff_resamples,
        seed=seed,
        required_cells=req_cells,
        require_complete_blocks=True,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    matched_parent_blocks = min(paired_ci.n_parent_blocks, len(matched_opposing_pids))
    blocks_ok = matched_parent_blocks >= int(min_parent_blocks)
    delta_fitness_ok = paired_ci.delta_fitness_low_95 > 0.0
    delta_rating_ok = paired_ci.delta_rating_low_95 > 0.0

    missing_matched_modes = tuple(
        m
        for m in required_modes
        if matched_mode_counts.get(m, 0) == 0 or m not in paired_ci.mode_delta_score_low_95
    )
    matched_mode_coverage_ok = (len(required_modes) > 0) and (len(missing_matched_modes) == 0)
    coverage_ok = (
        candidate_coverage_ok
        and incumbent_coverage_ok
        and matched_cell_coverage_ok
        and matched_mode_coverage_ok
    )

    mode_regressions = [
        f"{m} ({lo:.4f} < {max_mode_regression:.4f})"
        for m, lo in sorted(paired_ci.mode_delta_score_low_95.items())
        if lo < max_mode_regression
    ]
    mode_regression_ok = (
        matched_mode_coverage_ok
        and (len(paired_ci.mode_delta_score_low_95) > 0)
        and (len(mode_regressions) == 0)
    )

    primary_mode_rating_low: float | None = None
    primary_mode_ok = True
    if primary_mode is not None:
        pm_ci = paired_difference_bootstrap_ci(
            complete_live_outcomes,
            candidate_id,
            incumbent_id,
            n_resamples=eff_resamples,
            seed=seed + 17,
            mode_filter=primary_mode,
            require_complete_blocks=True,
            require_mirrored_2v2=require_mirrored_2v2,
            require_three_order_ffa4=require_three_order_ffa4,
            expected_schedule=expected_schedule,
        )
        primary_mode_rating_low = pm_ci.delta_rating_low_95
        primary_mode_ok = pm_ci.n_parent_blocks > 0 and pm_ci.delta_rating_low_95 > 0.0

    # 5. Inter-personality JSD diversity gate bound strictly to `candidate_id` + valid peers
    (
        diversity_ok,
        min_pair_jsd,
        candidate_min_peer_jsd,
        jsd_violations,
        fp_validation_errors,
    ) = _evaluate_champion_diversity_gate(
        candidate_id,
        champion_fingerprints,
        inter_jsd_hard=inter_jsd_hard,
    )
    candidate_fingerprint_ok = (
        isinstance(champion_fingerprints, Mapping)
        and candidate_id in champion_fingerprints
        and candidate_id not in fp_validation_errors
    )

    union_missing_cells = tuple(
        sorted(
            set(cand_slice.missing_cells)
            | set(inc_slice.missing_cells)
            | set(matched_missing_cells)
        )
    )
    union_underexposed_cells = tuple(
        sorted(
            set(cand_slice.underexposed_cells)
            | set(inc_slice.underexposed_cells)
            | set(matched_underexposed_cells)
        )
    )

    rejection_reasons: list[str] = []
    if not provenance_ok:
        rejection_reasons.append(
            f"live_provenance_required (simulated={simulated_outcomes_rejected}, "
            f"non_live={non_live_outcomes_rejected}, total_holdout={len(raw_holdout)})"
        )
    if not eligibility_ok:
        for reason in panel_elig.rejection_reasons:
            if reason not in rejection_reasons:
                rejection_reasons.append(f"competitive_eligibility:{reason}")
    if not no_duplicate_match_ids_ok:
        rejection_reasons.append(
            f"duplicate_match_ids_detected (count={duplicate_match_ids_excluded}, "
            f"ids={duplicate_match_ids[:5]})"
        )
    if not schedule_integrity_ok:
        if not schedule_supplied_ok:
            rejection_reasons.append(
                "expected_schedule_required (competitive promotion requires authoritative schedule)"
            )
        else:
            if corrupted_blocks > 0:
                rejection_reasons.append(
                    f"corrupted_or_truncated_parent_blocks={corrupted_blocks} (must be 0)"
                )
            if not crash_rate_ok:
                rejection_reasons.append(
                    f"crash_exclusion_rate={crash_exclusion_rate:.3f} > "
                    f"{float(max_crash_exclusion_rate):.3f} "
                    f"({crash_excluded_blocks}/{total_considered_blocks} blocks)"
                )
    if not blocks_ok:
        rejection_reasons.append(
            f"matched_parent_blocks={matched_parent_blocks} < {min_parent_blocks}"
        )
    if not candidate_coverage_ok:
        rejection_reasons.append(
            f"incomplete_candidate_slice_coverage (missing={len(cand_slice.missing_cells)}, "
            f"underexposed={len(cand_slice.underexposed_cells)})"
        )
    if not incumbent_coverage_ok:
        rejection_reasons.append(
            f"incomplete_incumbent_or_matched_coverage "
            f"(inc_missing={len(inc_slice.missing_cells)}, "
            f"matched_missing={len(matched_missing_cells)}, "
            f"matched_underexposed={len(matched_underexposed_cells)})"
        )
    if not matched_mode_coverage_ok:
        rejection_reasons.append(f"missing_matched_modes={list(missing_matched_modes)}")
    if not floor_ok:
        rejection_reasons.append(floor_msg)
    if not delta_fitness_ok:
        rejection_reasons.append(
            f"delta_fitness_low_95={paired_ci.delta_fitness_low_95:.4f} <= 0.0"
        )
    if not delta_rating_ok:
        rejection_reasons.append(f"delta_rating_low_95={paired_ci.delta_rating_low_95:.2f} <= 0.0")
    if not primary_mode_ok:
        rejection_reasons.append(
            f"primary_mode({primary_mode})_delta_rating_low_95={primary_mode_rating_low} <= 0.0"
        )
    if not mode_regression_ok:
        rejection_reasons.append(f"mode_regression_violations={mode_regressions}")
    if not diversity_ok:
        for v in jsd_violations:
            if v.startswith(("missing_candidate_fingerprint", "empty_or_invalid_fingerprint")):
                rejection_reasons.append(v)
        rejection_reasons.append(f"inter_jsd_hard_violations={jsd_violations}")

    promoted = (
        provenance_ok
        and eligibility_ok
        and no_duplicate_match_ids_ok
        and schedule_integrity_ok
        and blocks_ok
        and coverage_ok
        and incumbent_coverage_ok
        and matched_mode_coverage_ok
        and floor_ok
        and delta_fitness_ok
        and delta_rating_ok
        and primary_mode_ok
        and mode_regression_ok
        and diversity_ok
    )
    return {
        "mode": "LIVE_COMPETITIVE",
        "simulated": False,
        "competitive_promoted": promoted,
        "lead_champion": candidate_id,
        "incumbent_id": incumbent_id,
        "provenance_ok": provenance_ok,
        "eligibility_ok": eligibility_ok,
        "freeze_learning_ok": panel_elig.freeze_learning_ok,
        "verification_ok": panel_elig.verification_ok,
        "quality_ok": panel_elig.quality_ok,
        "revision_consistency_ok": panel_elig.revision_consistency_ok,
        "attempt_uniqueness_ok": panel_elig.attempt_uniqueness_ok,
        "eligibility_rejections": panel_elig.rejection_reasons,
        "rejected_by_match_id": dict(panel_elig.rejected_by_match_id),
        "no_duplicate_match_ids_ok": no_duplicate_match_ids_ok,
        "schedule_integrity_ok": schedule_integrity_ok,
        "simulated_outcomes_rejected": simulated_outcomes_rejected,
        "non_live_outcomes_rejected": non_live_outcomes_rejected,
        "non_holdout_excluded": non_holdout_excluded,
        "duplicate_match_ids_excluded": duplicate_match_ids_excluded,
        "duplicate_match_ids": tuple(duplicate_match_ids),
        "excluded_tainted_blocks": excluded_tainted_blocks,
        "crash_excluded_blocks": crash_excluded_blocks,
        "corrupted_blocks": corrupted_blocks,
        "matched_parent_blocks": matched_parent_blocks,
        "required_min_parent_blocks": int(min_parent_blocks),
        "required_min_blocks_per_cell": min_per_cell,
        "blocks_ok": blocks_ok,
        "coverage_ok": coverage_ok,
        "candidate_coverage_ok": candidate_coverage_ok,
        "incumbent_coverage_ok": incumbent_coverage_ok,
        "matched_cell_coverage_ok": matched_cell_coverage_ok,
        "matched_mode_coverage_ok": matched_mode_coverage_ok,
        "missing_cells": union_missing_cells,
        "underexposed_cells": union_underexposed_cells,
        "incumbent_missing_cells": inc_slice.missing_cells,
        "incumbent_underexposed_cells": inc_slice.underexposed_cells,
        "matched_missing_cells": matched_missing_cells,
        "matched_underexposed_cells": matched_underexposed_cells,
        "missing_matched_modes": missing_matched_modes,
        "candidate_vanilla_mean": cand_slice.vanilla_mean,
        "candidate_ascension_mean": cand_slice.ascension_mean,
        "candidate_balanced_fitness": cand_slice.fitness,
        "incumbent_balanced_fitness": inc_slice.fitness,
        "lead_balance_floor": floor_msg,
        "floor_ok": floor_ok,
        "delta_score_point": paired_ci.delta_score_point,
        "delta_score_low_95": paired_ci.delta_score_low_95,
        "delta_fitness_point": paired_ci.delta_fitness_point,
        "delta_fitness_low_95": paired_ci.delta_fitness_low_95,
        "delta_fitness_ok": delta_fitness_ok,
        "delta_rating_point": paired_ci.delta_rating_point,
        "delta_rating_low_95": paired_ci.delta_rating_low_95,
        "delta_rating_ok": delta_rating_ok,
        "primary_mode": primary_mode,
        "primary_mode_rating_low_95": primary_mode_rating_low,
        "primary_mode_ok": primary_mode_ok,
        "mode_delta_score_point": dict(paired_ci.mode_delta_score_point),
        "mode_delta_score_low_95": dict(paired_ci.mode_delta_score_low_95),
        "mode_regressions": mode_regressions,
        "mode_regression_ok": mode_regression_ok,
        "candidate_fingerprint_ok": candidate_fingerprint_ok,
        "candidate_min_peer_jsd": round(candidate_min_peer_jsd, 4),
        "fingerprint_validation_errors": dict(fp_validation_errors),
        "min_inter_personality_jsd": round(min_pair_jsd, 4),
        "jsd_violations": jsd_violations,
        "diversity_ok": diversity_ok,
        "rejection_reasons": rejection_reasons,
        "promoted": promoted,
    }


evaluate_promotion = evaluate_competitive_promotion
evaluate_candidate_promotion = evaluate_competitive_promotion


def run_qd_hillclimb(
    *,
    personalities: Mapping[str, AIPackV2] | None = None,
    generations: int = 3,
    mu: int = 2,
    lam: int = 3,
    seed: int = 20260226,
    base_sigma: float = 0.14,
    holdout_min_matches: int = 40,
    bootstrap_resamples: int = 1000,
    min_balance_floor: float = DEFAULT_MIN_BALANCE_FLOOR,
    out_dir: Path | str | None = None,
) -> HillclimbResult:
    """Run the complete 3-stage `(mu + lambda)` QD Hillclimber in offline simulation mode."""
    rng = random.Random(seed)
    base_packs = dict(personalities if personalities is not None else load_all_personalities())
    p_ids = sorted(base_packs.keys())
    if not p_ids:
        raise ValueError("No personality packs provided for hillclimbing")

    # Initialize archives with mu seeds per personality (incumbent + mutated variants)
    archives: dict[str, list[AIPackV2]] = {}
    for pid in p_ids:
        inc = base_packs[pid]
        seeds_list = [inc]
        for s_idx in range(1, mu):
            seeds_list.append(
                mutate_pack(inc, rng, sigma=base_sigma * 1.2, candidate_suffix=f"s{s_idx}")
            )
        archives[pid] = seeds_list

    # Maintain running champion fingerprint per personality for inter-personality JSD gate
    elite_fps: dict[str, list[StrategyFingerprint]] = {
        pid: [fingerprint_from_pack(p) for p in archives[pid]] for pid in p_ids
    }

    all_outcomes: list[MatchOutcome] = []
    all_autopsies: list[LossAutopsy] = []
    gen_summaries: list[GenerationSummary] = []
    clone_surge_next: dict[str, bool] = {pid: False for pid in p_ids}

    for gen in range(1, generations + 1):
        stage0_total = 0
        stage0_passed = 0
        clones_rejected = 0
        surge_pids: list[str] = []
        within_entropies: list[float] = []
        best_fits: list[float] = []
        mean_fits: list[float] = []

        for pid in p_ids:
            parents = archives[pid]
            within_h = multi_fingerprint_entropy_bits(elite_fps[pid])
            within_entropies.append(within_h)
            eff_sigma, surged = compute_mutation_sigma(base_sigma, within_h)
            if clone_surge_next[pid] and not surged:
                eff_sigma = round(base_sigma * MUTATION_SURGE_MULTIPLIER, 6)
                surged = True
            clone_surge_next[pid] = False
            if surged:
                surge_pids.append(pid)

            # Produce (mu + lambda) pool
            pool_packs: list[tuple[str, AIPackV2]] = [
                (f"{pid}:g{gen}:p{i}", p) for i, p in enumerate(parents)
            ]
            for child_idx in range(lam):
                parent = parents[child_idx % len(parents)]
                child = mutate_pack(
                    parent,
                    rng,
                    sigma=eff_sigma,
                    candidate_suffix=f"g{gen}c{child_idx}",
                )
                pool_packs.append((f"{pid}:g{gen}:c{child_idx}", child))

            # Stage 0: offline validation + smoke gate
            surviving_stage0: list[tuple[str, AIPackV2]] = []
            for cid, cand_pack in pool_packs:
                stage0_total += 1
                s0 = stage0_offline_gate(cand_pack)
                if s0.passed:
                    stage0_passed += 1
                    surviving_stage0.append((cid, cand_pack))

            # Stage 1: fast paired selection evaluation across Vanilla + Ascension & 0k/2k/3k/10k
            other_elites = {oid: elite_fps[oid] for oid in p_ids if oid != pid}
            scored_candidates: list[ArchiveCandidate] = []

            for cid, cand_pack in surviving_stage0:
                eval_packs = {cid: cand_pack}
                specs = generate_1v1_paired_swaps(
                    [(cid, ANCHOR_OPPONENTS[0]), (cid, ANCHOR_OPPONENTS[1])],
                    maps=(SELECTION_MAPS_1V1[0],),
                    gold_tiers=GOLD_TIERS,
                    balances=BALANCES,
                    split="selection",
                    block_prefix=f"s1_g{gen}_{pid}",
                )
                cand_outcomes: list[MatchOutcome] = []
                cand_fps: list[StrategyFingerprint] = []
                for sp in specs:
                    outcome, fp_map, losses = simulate_match(sp, eval_packs)
                    cand_outcomes.append(outcome)
                    if cid in fp_map:
                        cand_fps.append(fp_map[cid])
                    all_autopsies.extend(losses)

                raw_fit, v_wr, a_wr, _ = _compute_agent_fitness(cid, cand_outcomes)
                floor_ok, _ = check_balance_floor(v_wr, a_wr, min_floor=min_balance_floor)
                avg_fp = (
                    average_fingerprints(cand_fps) if cand_fps else fingerprint_from_pack(cand_pack)
                )
                clone_dec = evaluate_inter_clone_gate(avg_fp, other_elites)
                if clone_dec.rejected:
                    clones_rejected += 1
                floor_pen = 0.0 if floor_ok else 0.12
                adj_fit = raw_fit - clone_dec.penalty - floor_pen
                scored_candidates.append(
                    ArchiveCandidate(
                        candidate_id=cid,
                        fitness=adj_fit,
                        fingerprint=avg_fp,
                        genome_vector=pack_to_vector(cand_pack),
                        inter_clone_rejected=clone_dec.rejected,
                        payload=cand_pack,
                    )
                )

            selected = select_intra_lineage_archive(
                scored_candidates,
                mu=mu,
                intra_jsd_min=INTRA_JSD_MIN,
            )
            if len(selected) < mu:
                clone_surge_next[pid] = True
            if selected:
                archives[pid] = [c.payload for c in selected]
                elite_fps[pid] = [c.fingerprint for c in selected]
                best_fits.append(max(c.fitness for c in selected))
                mean_fits.append(sum(c.fitness for c in selected) / len(selected))

        cross_h = multi_fingerprint_entropy_bits([elite_fps[pid][0] for pid in p_ids])
        gen_summaries.append(
            GenerationSummary(
                generation=gen,
                best_fitness=round(max(best_fits, default=0.0), 4),
                mean_fitness=round(sum(mean_fits) / max(1, len(mean_fits)), 4),
                within_entropy_bits=round(sum(within_entropies) / max(1, len(within_entropies)), 4),
                cross_entropy_bits=round(cross_h, 4),
                surge_personalities=tuple(surge_pids),
                stage0_passed=stage0_passed,
                stage0_total=stage0_total,
                stage1_clones_rejected=clones_rejected,
            )
        )

    # Stage 2: Held-out N >= 40 paired gauntlet across Vanilla + Ascension (1v1, 2v2, 4p FFA)
    # Include baseline incumbents (`<pid>__incumbent`) alongside evolved champions for honest comparison!
    champions: dict[str, AIPackV2] = {}
    champ_eval_packs: dict[str, AIPackV2] = {}
    incumbent_ids: dict[str, str] = {}
    for pid in p_ids:
        raw_c = copy.deepcopy(archives[pid][0].to_dict())
        raw_c["id"] = pid
        champ = validate_pack(raw_c)
        champions[pid] = champ
        champ_eval_packs[pid] = champ
        inc_id = f"{pid}__incumbent"
        incumbent_ids[pid] = inc_id
        champ_eval_packs[inc_id] = base_packs[pid]

    # Build held-out schedule guaranteeing >= holdout_min_matches per champion + incumbent head-to-head + 2v2 + FFA4
    matchups_1v1: list[tuple[str, str]] = []
    for pid in p_ids:
        inc_id = incumbent_ids[pid]
        matchups_1v1.append((pid, inc_id))
        for opp in ANCHOR_OPPONENTS:
            matchups_1v1.append((pid, opp))
            matchups_1v1.append((inc_id, opp))
    for i in range(len(p_ids)):
        for j in range(i + 1, len(p_ids)):
            matchups_1v1.append((p_ids[i], p_ids[j]))

    holdout_specs: list[MatchSpec] = []
    holdout_specs.extend(
        generate_1v1_paired_swaps(
            matchups_1v1,
            maps=HOLDOUT_MAPS_1V1,
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
            block_prefix="s2_1v1",
        )
    )
    if len(p_ids) >= 4:
        holdout_specs.extend(
            generate_2v2_mirrored_blocks(
                [
                    ((p_ids[0], p_ids[1]), (p_ids[2], p_ids[3])),
                    ((p_ids[0], p_ids[2]), (p_ids[1], p_ids[3])),
                    ((p_ids[0], p_ids[3]), (p_ids[1], p_ids[2])),
                ],
                maps=(HOLDOUT_MAPS_4P[0],),
                gold_tiers=GOLD_TIERS,
                balances=BALANCES,
                split="holdout",
                block_prefix="s2_2v2",
            )
        )
        holdout_specs.extend(
            generate_ffa4_three_order_latin_squares(
                [(p_ids[0], p_ids[1], p_ids[2], p_ids[3])],
                maps=(HOLDOUT_MAPS_4P[0],),
                gold_tiers=GOLD_TIERS,
                balances=BALANCES,
                split="holdout",
                block_prefix="s2_ffa4",
            )
        )

    holdout_outcomes: list[MatchOutcome] = []
    champ_fps_accum: dict[str, list[StrategyFingerprint]] = defaultdict(list)
    holdout_autopsies: list[LossAutopsy] = []
    for sp in holdout_specs:
        outcome, fp_map, losses = simulate_match(sp, champ_eval_packs)
        holdout_outcomes.append(outcome)
        all_outcomes.append(outcome)
        for aid, fp in fp_map.items():
            champ_fps_accum[aid].append(fp)
        holdout_autopsies.extend(losses)

    # Fit online MultiModeRatings + exact offline Hunter MM MLE Plackett-Luce + Paired-Block Bootstrap 95% CIs
    multi_mode = MultiModeRatings()
    multi_mode.ingest(holdout_outcomes)
    mode_mle_cis = fit_mode_separated_mle_cis(
        holdout_outcomes,
        n_resamples=bootstrap_resamples,
        seed=seed + 101,
        anchor_agent=DEFAULT_ANCHOR_AGENT,
    )
    mle_cis = mode_mle_cis["overall"]
    final_fps = {
        pid: (
            average_fingerprints(champ_fps_accum[pid])
            if champ_fps_accum[pid]
            else fingerprint_from_pack(champions[pid])
        )
        for pid in p_ids
    }

    # Evaluate Stage 2 promotion verdict enforcing ALL 4 stated criteria against baseline incumbent
    top_pid = max(p_ids, key=lambda pid: mle_cis[pid].point_elo if pid in mle_cis else 0.0)
    promotion_summary = evaluate_stage2_promotion(
        candidate_id=top_pid,
        incumbent_id=incumbent_ids[top_pid],
        holdout_outcomes=holdout_outcomes,
        mle_cis=mle_cis,
        champion_fingerprints=final_fps,
        min_matches=holdout_min_matches,
        min_balance_floor=min_balance_floor,
        simulated=True,
    )

    report_md = generate_league_report(
        outcomes=holdout_outcomes,
        mle_cis=mle_cis,
        multi_mode=multi_mode,
        fingerprints=final_fps,
        generations=gen_summaries,
        autopsies=holdout_autopsies[:10],
        promotion_summary=promotion_summary,
        mode_mle_cis=mode_mle_cis,
        simulated=True,
        anchor_agent=DEFAULT_ANCHOR_AGENT,
        min_balance_floor=min_balance_floor,
    )

    report_path: Path | None = None
    if out_dir is not None:
        out_path = Path(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        report_path = out_path / "league_report.md"
        report_path.write_text(report_md, encoding="utf-8", newline="\n")
        (out_path / "champions.json").write_text(
            json.dumps({pid: c.to_dict() for pid, c in champions.items()}, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        (out_path / "league_summary.json").write_text(
            json.dumps(
                {
                    "mode": SIMULATED_MODE_LABEL,
                    "simulated": True,
                    "simulated_smoke_passed": bool(promotion_summary["simulated_smoke_passed"]),
                    "competitive_promoted": False,
                    "promotion_summary": promotion_summary,
                    "mle_elo": {
                        aid: {
                            "point_elo": ci.point_elo,
                            "ci_low_95": ci.ci_low_95,
                            "ci_high_95": ci.ci_high_95,
                            "n_blocks": ci.n_blocks,
                        }
                        for aid, ci in sorted(mle_cis.items())
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )

    return HillclimbResult(
        generations=tuple(gen_summaries),
        champions=champions,
        all_outcomes=tuple(all_outcomes),
        holdout_outcomes=tuple(holdout_outcomes),
        mle_cis=mle_cis,
        multi_mode=multi_mode,
        fingerprints=final_fps,
        promotion_summary=promotion_summary,
        report_markdown=report_md,
        report_path=report_path,
        mode_mle_cis=mode_mle_cis,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Selfaware-AI Multi-Balance QD Hillclimber")
    parser.add_argument(
        "--simulate", action="store_true", help="Run pure-Python offline simulation backend"
    )
    parser.add_argument("--generations", type=int, default=3, help="Number of QD generations")
    parser.add_argument("--mu", type=int, default=2, help="Elite archive size per personality")
    parser.add_argument(
        "--lambda", dest="lam", type=int, default=3, help="Offspring per personality"
    )
    parser.add_argument("--seed", type=int, default=20260226, help="PRNG seed")
    parser.add_argument("--bootstrap", type=int, default=200, help="Bootstrap resamples for CLI")
    parser.add_argument("--out-dir", default=None, help="Output directory for league_report.md")
    args = parser.parse_args(argv)

    if not args.simulate:
        print("Live game execution is disabled by default; pass --simulate for offline dry-run.")
        return 2

    res = run_qd_hillclimb(
        generations=args.generations,
        mu=args.mu,
        lam=args.lam,
        seed=args.seed,
        bootstrap_resamples=args.bootstrap,
        out_dir=args.out_dir,
    )
    print(
        f"Completed {len(res.generations)} generations, "
        f"{len(res.holdout_outcomes)} held-out matches; "
        f"lead={res.promotion_summary['lead_champion']} "
        f"promoted={res.promotion_summary['promoted']}"
    )
    if res.report_path:
        print(f"Report written to {res.report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
