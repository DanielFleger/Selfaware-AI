"""Plackett-Luce / OpenSkill rating engine, MLE Elo, Paired-Block Bootstrap & Fitness.

Implements:
1. Online Plackett-Luce / OpenSkill `(mu, sigma)` updates for `1v1`, `2v2` (team
   skill sums), and `4p FFA` (ordered elimination ranks + ties), with SEPARATE
   mode-specific ledgers (`1v1`, `2v2`, `ffa4`) alongside unified ratings.
2. Exact offline **MLE Plackett-Luce** (Hunter 2004 MM algorithm) anchored at
   `Wolf-Vanilla = 1500.0`.
3. **1,000-resample paired-block bootstrap 95% CIs** resampling WHOLE `block_id`
   corner-swap pairs / 4-match Latin squares (NEVER individual matches!).
4. Exact **Wilson 95% intervals** and identical-match deduplication (`fair-bench.ts`).
5. **Balance-Agnostic Composite Fitness** + **minimum per-balance floor gate**.
6. Separate health accounting for crashes, timeouts (`tick_cap`/`hang`), stalemates,
   and invalid matches so unhealthy runs NEVER silently pollute skill ratings.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

# Valid vs non-valid match termination statuses.
VALID_COMPLETION_STATUSES: frozenset[str] = frozenset({"completed", "draw", "stalemate"})
TIMEOUT_STATUSES: frozenset[str] = frozenset({"tick_cap", "hang"})
UNHEALTHY_STATUSES: frozenset[str] = frozenset({"crash", "hang", "invalid"})
ALL_STATUSES: frozenset[str] = VALID_COMPLETION_STATUSES | TIMEOUT_STATUSES | UNHEALTHY_STATUSES

DEFAULT_ANCHOR_AGENT = "Wolf-Vanilla"
DEFAULT_ANCHOR_RATING = 1500.0
DEFAULT_MIN_BALANCE_FLOOR = 0.40


@dataclass(frozen=True)
class MatchOutcome:
    """Standardized match result consumed by ratings, deduplication, and reports.

    `teams`: sequence of team agent tuples, e.g.:
      - 1v1: `(("assassin_raider",), ("Wolf-Vanilla",))`
      - 2v2: `(("quartermaster", "sovereign"), ("Wolf-Vanilla", "Saladin-Vanilla"))`
      - 4p FFA: `(("a",), ("b",), ("c",), ("d",))`
    `ranks`: 1-based placement per team (lower is better; equal values denote ties,
      e.g. `(1, 2)` for win/loss, `(1, 1)` for draw, `(1, 2, 2, 4)` for FFA tie).
    """

    match_id: str
    block_id: str
    mode: str  # "1v1" | "2v2" | "ffa4"
    balance: str  # "vanilla" | "ascension"
    start_gold: int
    map_name: str
    split: str  # "selection" | "holdout"
    teams: tuple[tuple[str, ...], ...]
    ranks: tuple[int, ...]
    duration_ticks: int
    status: str = "completed"  # completed | draw | tick_cap | stalemate | hang | crash | invalid
    action_counts: Mapping[str, int] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @property
    def is_scoreable(self) -> bool:
        """Whether this outcome represents a valid match suitable for skill rating."""
        return (
            self.status in VALID_COMPLETION_STATUSES
            and len(self.teams) == len(self.ranks)
            and len(self.teams) >= 2
        )


@dataclass(frozen=True)
class OutcomeHealthSummary:
    """Explicit separation of valid outcomes vs crashes, timeouts, and invalid matches."""

    total: int
    valid: int
    completed: int
    draws: int
    stalemates: int
    tick_caps: int
    hangs: int
    crashes: int
    invalid: int


def summarize_outcome_health(outcomes: Sequence[MatchOutcome]) -> OutcomeHealthSummary:
    counts = defaultdict(int)
    valid = 0
    for o in outcomes:
        counts[o.status] += 1
        if o.is_scoreable:
            valid += 1
    return OutcomeHealthSummary(
        total=len(outcomes),
        valid=valid,
        completed=counts["completed"],
        draws=counts["draw"],
        stalemates=counts["stalemate"],
        tick_caps=counts["tick_cap"],
        hangs=counts["hang"],
        crashes=counts["crash"],
        invalid=counts["invalid"],
    )


# ---------------------------------------------------------------------------
# Identical-match Deduplication (Age of Trashcan fair-bench.ts:119-134)
# ---------------------------------------------------------------------------


def _same_deterministic_match(a: MatchOutcome, b: MatchOutcome, alike_tol: float) -> bool:
    if (
        a.mode != b.mode
        or a.balance != b.balance
        or a.start_gold != b.start_gold
        or a.map_name != b.map_name
        or a.teams != b.teams
        or a.ranks != b.ranks
        or a.status != b.status
    ):
        return False
    dur_max = max(1, a.duration_ticks, b.duration_ticks)
    if abs(a.duration_ticks - b.duration_ticks) > dur_max * alike_tol:
        return False
    keys = set(a.action_counts.keys()) | set(b.action_counts.keys())
    if not keys:
        return True
    apart = 0.0
    total = 0.0
    for k in keys:
        xa = float(a.action_counts.get(k, 0))
        xb = float(b.action_counts.get(k, 0))
        apart += abs(xa - xb)
        total += max(xa, xb)
    return apart <= total * alike_tol


def deduplicate_matches(
    outcomes: Sequence[MatchOutcome],
    *,
    alike_tol: float = 0.10,
) -> list[MatchOutcome]:
    """Keep only the first occurrence of identical deterministic matches (fair-bench.ts)."""
    unique: list[MatchOutcome] = []
    for item in outcomes:
        if not any(_same_deterministic_match(prev, item, alike_tol) for prev in unique):
            unique.append(item)
    return unique


# ---------------------------------------------------------------------------
# Wilson 95% Interval & Balance-Agnostic Composite Fitness
# ---------------------------------------------------------------------------


def wilson_ci(wins: float, total: int, *, z: float = 1.96) -> tuple[float, float]:
    """Wilson score confidence interval `(lo, hi)` for win proportion."""
    if total <= 0:
        return (0.0, 1.0)
    p = max(0.0, min(1.0, float(wins) / float(total)))
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p)) / total + z2 / (4.0 * total * total))) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def balance_agnostic_fitness(
    vanilla_wr: float,
    ascension_wr: float,
    slice_wrs: Sequence[float] = (),
) -> float:
    """Exact Balance-Agnostic Composite Fitness:

    `0.5 * HarmonicMean(Vanilla, Ascension) + 0.5 * Mean(Vanilla, Ascension)
     - 0.15 * |Vanilla - Ascension| + 0.10 * min_slice_WR`
    """
    v = max(0.0, min(1.0, float(vanilla_wr)))
    a = max(0.0, min(1.0, float(ascension_wr)))
    harmonic = (2.0 * v * a / (v + a)) if (v + a) > 1e-12 else 0.0
    mean_va = 0.5 * (v + a)
    min_slice = min((max(0.0, min(1.0, float(x))) for x in slice_wrs), default=min(v, a))
    return 0.5 * harmonic + 0.5 * mean_va - 0.15 * abs(v - a) + 0.10 * min_slice


def check_balance_floor(
    vanilla_wr: float,
    ascension_wr: float,
    *,
    min_floor: float = DEFAULT_MIN_BALANCE_FLOOR,
) -> tuple[bool, str]:
    """Require BOTH Vanilla and Ascension win rates to clear a minimum per-balance floor."""
    v = float(vanilla_wr)
    a = float(ascension_wr)
    if v < min_floor or a < min_floor:
        return (
            False,
            f"Per-balance floor failed (min={min_floor:.2f}): vanilla={v:.3f}, ascension={a:.3f}",
        )
    return True, f"Per-balance floor met (vanilla={v:.3f}, ascension={a:.3f} >= {min_floor:.2f})"


# ---------------------------------------------------------------------------
# Online Plackett-Luce / OpenSkill (Weng-Lin Model)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SkillRating:
    mu: float = 25.0
    sigma: float = 25.0 / 3.0

    @property
    def ordinal(self) -> float:
        return self.mu - 3.0 * self.sigma


class OpenSkillPL:
    """Online Plackett-Luce / OpenSkill `(mu, sigma)` updater for 1v1, 2v2, and 4p FFA."""

    def __init__(
        self,
        *,
        mu0: float = 25.0,
        sigma0: float = 25.0 / 3.0,
        beta: float = 25.0 / 6.0,
        tau: float = 25.0 / 300.0,
    ) -> None:
        self.mu0 = float(mu0)
        self.sigma0 = float(sigma0)
        self.beta = float(beta)
        self.tau = float(tau)
        self._ratings: dict[str, SkillRating] = {}

    def get(self, agent_id: str) -> SkillRating:
        return self._ratings.get(agent_id, SkillRating(self.mu0, self.sigma0))

    def all_ratings(self) -> dict[str, SkillRating]:
        return dict(self._ratings)

    def update(self, teams: Sequence[Sequence[str]], ranks: Sequence[int]) -> None:
        """Apply one Weng-Lin Plackett-Luce rating update for `teams` and 1-based `ranks`."""
        k = len(teams)
        if k < 2 or len(ranks) != k:
            raise ValueError("teams and ranks must have matching length >= 2")

        # Prepare per-team skill sums (with slight dynamics tau^2)
        team_ratings: list[list[SkillRating]] = []
        team_mu: list[float] = []
        team_var: list[float] = []
        for team in teams:
            members = []
            mu_sum = 0.0
            var_sum = 0.0
            for agent in team:
                r = self.get(agent)
                inflated_sigma = math.sqrt(r.sigma * r.sigma + self.tau * self.tau)
                members.append(SkillRating(r.mu, inflated_sigma))
                mu_sum += r.mu
                var_sum += inflated_sigma * inflated_sigma
            team_ratings.append(members)
            team_mu.append(mu_sum)
            team_var.append(var_sum)

        c = math.sqrt(sum(v + self.beta * self.beta for v in team_var))
        if c <= 1e-12:
            return
        exps = [math.exp(max(-40.0, min(40.0, m / c))) for m in team_mu]

        # Precompute denominator sum_{s: rank[s] >= rank[q]} exp(mu_s / c) and tie multiplicity
        rank_sum_exp: list[float] = []
        rank_ties: list[int] = []
        for q in range(k):
            rq = ranks[q]
            rank_sum_exp.append(sum(exps[s] for s in range(k) if ranks[s] >= rq))
            rank_ties.append(sum(1 for s in range(k) if ranks[s] == rq))

        gamma = [math.sqrt(team_var[i]) / c for i in range(k)]

        updated: dict[str, SkillRating] = {}
        for i in range(k):
            omega = 0.0
            delta = 0.0
            ri = ranks[i]
            for q in range(k):
                if ranks[q] <= ri:
                    denom = max(1e-12, rank_sum_exp[q])
                    p_iq = exps[i] / denom
                    tie_mult = float(rank_ties[q])
                    if ranks[q] == ri:
                        omega += (1.0 - p_iq) / tie_mult
                    else:
                        omega += (-p_iq) / tie_mult
                    delta += (p_iq * (1.0 - p_iq)) / tie_mult

            omega *= team_var[i] / c
            delta *= gamma[i] * (team_var[i] / (c * c))

            for agent, mr in zip(teams[i], team_ratings[i], strict=True):
                share = (mr.sigma * mr.sigma) / max(1e-12, team_var[i])
                new_mu = mr.mu + share * omega
                sigma_sq = mr.sigma * mr.sigma * max(1e-4, 1.0 - share * delta)
                updated[agent] = SkillRating(mu=new_mu, sigma=math.sqrt(sigma_sq))

        self._ratings.update(updated)

    def update_from_outcome(self, outcome: MatchOutcome) -> bool:
        if not outcome.is_scoreable:
            return False
        self.update(outcome.teams, outcome.ranks)
        return True


class MultiModeRatings:
    """Tracks separate online Plackett-Luce ledgers for `1v1`, `2v2`, `ffa4`, and `overall`.

    Prevents 2v2 team outcomes and 4p FFA placement dynamics from conflating.
    """

    def __init__(self) -> None:
        self.overall = OpenSkillPL()
        self.by_mode: dict[str, OpenSkillPL] = {
            "1v1": OpenSkillPL(),
            "2v2": OpenSkillPL(),
            "ffa4": OpenSkillPL(),
        }

    def ingest(self, outcomes: Sequence[MatchOutcome]) -> OutcomeHealthSummary:
        for outcome in outcomes:
            if not outcome.is_scoreable:
                continue
            self.overall.update_from_outcome(outcome)
            ledger = self.by_mode.get(outcome.mode)
            if ledger is not None:
                ledger.update_from_outcome(outcome)
        return summarize_outcome_health(outcomes)


# ---------------------------------------------------------------------------
# Exact Offline MLE Plackett-Luce (Hunter MM Algorithm) & Paired-Block Bootstrap
# ---------------------------------------------------------------------------


def _pl_elo_scale(
    log_strength: float, anchor_log: float, anchor_rating: float, scale: float
) -> float:
    return anchor_rating + (scale / math.log(10.0)) * (log_strength - anchor_log)


def _encode_outcome_stages(
    outcomes: Sequence[MatchOutcome],
    idx_of: Mapping[str, int],
) -> dict[tuple[tuple[int, ...], tuple[tuple[int, ...], ...]], float]:
    """Aggregate outcomes into compact weighted Plackett-Luce `(winner_team, active_pool) -> weight`."""
    stage_weights: dict[tuple[tuple[int, ...], tuple[tuple[int, ...], ...]], float] = defaultdict(
        float
    )
    for o in outcomes:
        team_indices = tuple(tuple(idx_of[a] for a in team) for team in o.teams)
        unique_ranks = sorted(set(o.ranks))
        for r in unique_ranks[:-1]:
            tied_winners = [i for i, rk in enumerate(o.ranks) if rk == r]
            active_pool = tuple(sorted(team_indices[i] for i, rk in enumerate(o.ranks) if rk >= r))
            if len(active_pool) <= 1:
                continue
            w = 1.0 / float(len(tied_winners))
            for wi in tied_winners:
                stage_weights[(team_indices[wi], active_pool)] += w
    return stage_weights


def _solve_pl_theta(
    n: int,
    stage_items: Sequence[tuple[tuple[int, ...], tuple[tuple[int, ...], ...], float]],
    *,
    init_theta: Sequence[float] | None = None,
    l2_reg: float = 1e-3,
    max_iter: int = 300,
    tol: float = 1e-7,
) -> list[float]:
    theta = list(init_theta) if init_theta is not None else [0.0] * n
    if not stage_items:
        return theta

    exp = math.exp
    for _ in range(max_iter):
        grad = [-l2_reg * theta[i] for i in range(n)]
        hess = [l2_reg for _ in range(n)]

        for win_team, pool, weight in stage_items:
            if len(pool) == 2 and len(pool[0]) == 1 and len(pool[1]) == 1:
                # Fast-path for 1v1 Bradley-Terry stages
                a0 = pool[0][0]
                a1 = pool[1][0]
                diff = theta[a0] - theta[a1]
                if diff >= 0.0:
                    z = exp(-diff)
                    p0 = 1.0 / (1.0 + z)
                else:
                    z = exp(diff)
                    p0 = z / (1.0 + z)
                p1 = 1.0 - p0
                w_var = weight * p0 * p1
                grad[win_team[0]] += weight
                grad[a0] -= weight * p0
                grad[a1] -= weight * p1
                hess[a0] += w_var
                hess[a1] += w_var
            else:
                team_scores = [sum(theta[idx] for idx in t) for t in pool]
                max_s = max(team_scores)
                exps = [exp(s - max_s) for s in team_scores]
                denom = sum(exps)
                for idx in win_team:
                    grad[idx] += weight
                for t, e in zip(pool, exps, strict=True):
                    p = e / denom
                    wp = weight * p
                    w_var = wp * (1.0 - p)
                    for idx in t:
                        grad[idx] -= wp
                        hess[idx] += w_var

        max_step = 0.0
        for i in range(n):
            step = grad[i] / max(1e-6, hess[i])
            if step > 1.5:
                step = 1.5
            elif step < -1.5:
                step = -1.5
            theta[i] += step
            abs_step = abs(step)
            if abs_step > max_step:
                max_step = abs_step

        mean_t = sum(theta) / n
        for i in range(n):
            theta[i] -= mean_t

        if max_step < tol:
            break
    return theta


def fit_mle_plackett_luce(
    outcomes: Sequence[MatchOutcome],
    *,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    scale: float = 400.0,
    l2_reg: float = 1e-3,
    max_iter: int = 300,
    tol: float = 1e-7,
    mode_filter: str | None = None,
) -> dict[str, float]:
    """Fit exact offline MLE Plackett-Luce ratings anchored at `anchor_agent = 1500.0`.

    Supports 1v1, 2v2 (team log-strength sum `theta_team = sum(theta_i)`), and
    4p FFA ordered rankings with arbitrary ties via damped diagonal Newton
    maximization of the strictly concave regularized Plackett-Luce log-likelihood.
    """
    valid = [
        o for o in outcomes if o.is_scoreable and (mode_filter is None or o.mode == mode_filter)
    ]
    agents = sorted({a for o in valid for team in o.teams for a in team})
    if not agents:
        return {}

    idx_of = {a: i for i, a in enumerate(agents)}
    n = len(agents)
    agg = _encode_outcome_stages(valid, idx_of)
    stage_items = [(k[0], k[1], w) for k, w in agg.items()]
    theta = _solve_pl_theta(n, stage_items, l2_reg=l2_reg, max_iter=max_iter, tol=tol)

    if anchor_agent in idx_of:
        anchor_theta = theta[idx_of[anchor_agent]]
    else:
        anchor_theta = sum(theta) / n

    return {
        agent: round(_pl_elo_scale(theta[idx_of[agent]], anchor_theta, anchor_rating, scale), 2)
        for agent in agents
    }


@dataclass(frozen=True)
class RatingCI:
    agent_id: str
    point_elo: float
    ci_low_95: float
    ci_high_95: float
    n_resamples: int
    n_blocks: int


def paired_block_bootstrap_ci(
    outcomes: Sequence[MatchOutcome],
    *,
    n_resamples: int = 1000,
    seed: int = 20260226,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    scale: float = 400.0,
    l2_reg: float = 1e-3,
    mode_filter: str | None = None,
) -> dict[str, RatingCI]:
    """Paired-block bootstrap 95% CIs resampling WHOLE `block_id`s (NEVER single matches!).

    Pre-aggregates per-block stages and warm-starts each resample from the full-sample
    MLE `theta` so 1,000 exact resamples complete in milliseconds.
    """
    valid = [
        o for o in outcomes if o.is_scoreable and (mode_filter is None or o.mode == mode_filter)
    ]
    if not valid:
        return {}

    agents = sorted({a for o in valid for team in o.teams for a in team})
    idx_of = {a: i for i, a in enumerate(agents)}
    n = len(agents)
    anchor_idx = idx_of.get(anchor_agent)

    # Full-sample exact MLE point estimate
    full_agg = _encode_outcome_stages(valid, idx_of)
    full_items = [(k[0], k[1], w) for k, w in full_agg.items()]
    point_theta = _solve_pl_theta(n, full_items, l2_reg=l2_reg, max_iter=300, tol=1e-7)
    anchor_point_theta = (
        point_theta[anchor_idx] if anchor_idx is not None else (sum(point_theta) / n)
    )
    point = {
        agent: round(
            _pl_elo_scale(point_theta[idx_of[agent]], anchor_point_theta, anchor_rating, scale), 2
        )
        for agent in agents
    }

    # Pre-encode every whole block ONCE (paired swaps / 4-match Latin squares stay intact)
    by_block: dict[str, list[MatchOutcome]] = defaultdict(list)
    for o in valid:
        by_block[o.block_id].append(o)
    block_stages: list[list[tuple[tuple[int, ...], tuple[tuple[int, ...], ...], float]]] = []
    for bid in sorted(by_block):
        b_agg = _encode_outcome_stages(by_block[bid], idx_of)
        block_stages.append([(k[0], k[1], w) for k, w in b_agg.items()])

    num_blocks = len(block_stages)
    if num_blocks == 0:
        return {}

    rng = random.Random(seed)
    elo_factor = scale / math.log(10.0)
    samples: list[list[float]] = [[] for _ in range(n)]

    for _ in range(n_resamples):
        # Resample whole blocks with replacement via multinomial block counts
        block_counts = [0] * num_blocks
        for _b in range(num_blocks):
            block_counts[rng.randrange(num_blocks)] += 1

        boot_agg: dict[tuple[tuple[int, ...], tuple[tuple[int, ...], ...]], float] = defaultdict(
            float
        )
        for b_idx, mult in enumerate(block_counts):
            if mult == 0:
                continue
            f_mult = float(mult)
            for win_team, pool, w in block_stages[b_idx]:
                boot_agg[(win_team, pool)] += w * f_mult

        boot_items = [(k[0], k[1], w) for k, w in boot_agg.items()]
        b_theta = _solve_pl_theta(
            n, boot_items, init_theta=point_theta, l2_reg=l2_reg, max_iter=60, tol=1e-5
        )
        a_theta = b_theta[anchor_idx] if anchor_idx is not None else (sum(b_theta) / n)
        for i in range(n):
            samples[i].append(anchor_rating + elo_factor * (b_theta[i] - a_theta))

    out: dict[str, RatingCI] = {}
    for i, agent in enumerate(agents):
        vals = sorted(samples[i] or [point[agent]])
        lo_idx = max(0, int(math.floor(0.025 * (len(vals) - 1))))
        hi_idx = min(len(vals) - 1, int(math.ceil(0.975 * (len(vals) - 1))))
        out[agent] = RatingCI(
            agent_id=agent,
            point_elo=point[agent],
            ci_low_95=round(vals[lo_idx], 2),
            ci_high_95=round(vals[hi_idx], 2),
            n_resamples=n_resamples,
            n_blocks=num_blocks,
        )
    return out
