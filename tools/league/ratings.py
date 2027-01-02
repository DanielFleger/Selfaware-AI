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
# Tick-cap timeouts are scored as draws (0.5) so stalling AIs are never rewarded.
VALID_COMPLETION_STATUSES: frozenset[str] = frozenset(
    {"completed", "draw", "stalemate", "tick_cap"}
)
TIMEOUT_STATUSES: frozenset[str] = frozenset({"tick_cap", "hang"})
UNHEALTHY_STATUSES: frozenset[str] = frozenset({"crash", "hang", "invalid"})
ALL_STATUSES: frozenset[str] = VALID_COMPLETION_STATUSES | TIMEOUT_STATUSES | UNHEALTHY_STATUSES

DEFAULT_ANCHOR_AGENT = "Wolf-Vanilla"
DEFAULT_ANCHOR_RATING = 1500.0
DEFAULT_MIN_BALANCE_FLOOR = 0.40
DEFAULT_PL_L2_REG = 0.02
COMPETITIVE_FAIR_AUSGLEICH = 3
DEFAULT_MAX_P95_TICKS = 150.0
DEFAULT_MAX_LOOK_GAP_TICKS = 2500.0
DEFAULT_MAX_BLIND_SHARE = 0.50

# Expected matches per complete fairness subblock by mode (paired corner swaps / Latin square).
EXPECTED_BLOCK_SIZE: Mapping[str, int] = {
    "1v1": 2,
    "2v2": 2,
    "ffa4": 4,
}

# Expected matches per complete competitive parent block by mode
# (1v1 corner swap = 2, 2v2 mirrored = 4, FFA4 3-order = 12).
EXPECTED_PARENT_BLOCK_SIZE: Mapping[str, int] = {
    "1v1": 2,
    "2v2": 4,
    "ffa4": 12,
}


def _is_truthy(val: Any) -> bool:
    """Fail-closed truthiness check for `simulated` / `synthetic` provenance flags.

    Rejects `True`, `1`, non-zero numeric values (including `NaN`), `"true"`, `"yes"`,
    `"1"`, and any non-falsy string/object so spoofed truthy values NEVER bypass live gates.
    """
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return True if math.isnan(val) else val != 0
    if isinstance(val, str):
        low = val.strip().lower()
        return low not in ("", "0", "false", "no", "n", "off", "none", "null")
    return bool(val)


# Canonical 24-cell evaluation grid: 2 balances x 4 start golds x 3 modes.
DEFAULT_SLICE_BALANCES: tuple[str, ...] = ("vanilla", "ascension")
DEFAULT_SLICE_GOLD_TIERS: tuple[int, ...] = (0, 2000, 3000, 10000)
DEFAULT_SLICE_MODES: tuple[str, ...] = ("1v1", "2v2", "ffa4")
DEFAULT_24_SLICE_CELLS: tuple[tuple[str, int, str], ...] = tuple(
    (b, g, m)
    for b in DEFAULT_SLICE_BALANCES
    for g in DEFAULT_SLICE_GOLD_TIERS
    for m in DEFAULT_SLICE_MODES
)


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
    parent_block_id: str | None = None

    @property
    def effective_parent_block_id(self) -> str:
        """Parent block identifier grouping mirrored/rotated subblocks and matched replacements."""
        if self.parent_block_id:
            return self.parent_block_id
        meta_pid = self.metadata.get("parent_block_id")
        if isinstance(meta_pid, str) and meta_pid:
            return meta_pid
        return self.block_id

    @property
    def is_simulated_or_synthetic(self) -> bool:
        """True if ANY truthy `simulated`/`synthetic` flag or simulated/synthetic provenance is present."""
        if _is_truthy(self.metadata.get("simulated")):
            return True
        if _is_truthy(self.metadata.get("synthetic")):
            return True
        raw = self.metadata.get("provenance")
        if isinstance(raw, str) and raw.strip().lower() in ("simulated", "synthetic"):
            return True
        return False

    @property
    def is_unverified(self) -> bool:
        """True if `metadata['unverified']` is truthy, `'verified'` is present with any
        non-True value (e.g. `0`, `False`, `""`, `"true"`, `None`, `1`), or provenance is
        explicitly `'unverified'`."""
        if _is_truthy(self.metadata.get("unverified")):
            return True
        if "verified" in self.metadata and self.metadata["verified"] is not True:
            return True
        raw = self.metadata.get("provenance")
        if isinstance(raw, str) and raw.strip().lower() == "unverified":
            return True
        return False

    @property
    def provenance(self) -> str:
        """Fail-closed provenance classification (`live`, `simulated`, `synthetic`, `unverified`, or `unknown`)."""
        if _is_truthy(self.metadata.get("simulated")):
            return "simulated"
        if _is_truthy(self.metadata.get("synthetic")):
            return "synthetic"
        if self.is_unverified:
            return "unverified"
        raw = self.metadata.get("provenance")
        if isinstance(raw, str) and raw.strip():
            return raw.strip().lower()
        return "unknown"

    @property
    def is_live_provenance(self) -> bool:
        """True ONLY when explicitly tagged `provenance='live'`, verified (not unverified),
        with neither `simulated` nor `synthetic` truthy."""
        raw = self.metadata.get("provenance")
        explicit_live = isinstance(raw, str) and raw.strip().lower() == "live"
        return (
            explicit_live
            and not self.is_unverified
            and not _is_truthy(self.metadata.get("simulated"))
            and not _is_truthy(self.metadata.get("synthetic"))
        )

    @property
    def is_scoreable(self) -> bool:
        """Whether this outcome represents a valid, verified match suitable for skill rating."""
        return (
            not self.is_unverified
            and self.status in VALID_COMPLETION_STATUSES
            and len(self.teams) == len(self.ranks)
            and len(self.teams) >= 2
        )

    @property
    def effective_ranks(self) -> tuple[int, ...]:
        """Ranks used for skill scoring: tick-cap timeouts are always scored as all-tied draws."""
        if self.status == "tick_cap":
            return tuple(1 for _ in self.teams)
        if self.status in ("draw", "stalemate") and len(set(self.ranks)) == len(self.ranks):
            return tuple(1 for _ in self.teams)
        return self.ranks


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
                    if q == i:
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
        self.update(outcome.teams, outcome.effective_ranks)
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
    """Aggregate outcomes into compact weighted Plackett-Luce `(winner_team, active_pool) -> weight`.

    Handles decisive placements, draws (as symmetric `0.5` half-wins each), tick-cap timeouts
    (scored as draws), and partial FFA tie groups cleanly.
    """
    stage_weights: dict[tuple[tuple[int, ...], tuple[tuple[int, ...], ...]], float] = defaultdict(
        float
    )
    for o in outcomes:
        ranks = o.effective_ranks
        team_indices = tuple(tuple(idx_of[a] for a in team) for team in o.teams)
        unique_ranks = sorted(set(ranks))
        for r in unique_ranks:
            tied_winners = [i for i, rk in enumerate(ranks) if rk == r]
            active_pool = tuple(sorted(team_indices[i] for i, rk in enumerate(ranks) if rk >= r))
            if len(active_pool) <= 1:
                continue
            # Include both decisive stages (r < max_rank) and tied groups (including 1v1 draws (1, 1))
            w = 1.0 / float(len(tied_winners))
            for wi in tied_winners:
                stage_weights[(team_indices[wi], active_pool)] += w
            # For a 2-way tie strictly ahead of lower-ranked teams (e.g. FFA (1, 2, 2, 4)),
            # marginalize the second stage so both tied teams also beat the trailing pool.
            if len(tied_winners) == 2 and len(active_pool) > 2:
                trailing = tuple(sorted(team_indices[i] for i, rk in enumerate(ranks) if rk > r))
                for _wi, wj in (
                    (tied_winners[0], tied_winners[1]),
                    (tied_winners[1], tied_winners[0]),
                ):
                    sub_pool = tuple(sorted((team_indices[wj], *trailing)))
                    stage_weights[(team_indices[wj], sub_pool)] += 0.5
    return stage_weights


def _compile_pl_problem(
    n: int,
    stage_items: Sequence[tuple[tuple[int, ...], tuple[tuple[int, ...], ...], float]],
) -> tuple[
    list[float],
    list[tuple[int, int, float]],
    list[tuple[tuple[tuple[int, ...], ...], float]],
    bool,
]:
    """Pre-aggregate stages into `wins[i]`, unique 1v1 pairs, and general multi-team pools."""
    wins = [0.0] * n
    pair_weights: dict[tuple[int, int], float] = defaultdict(float)
    pool_weights: dict[tuple[tuple[int, ...], ...], float] = defaultdict(float)
    has_multi_member = False

    for win_team, pool, weight in stage_items:
        for idx in win_team:
            wins[idx] += weight
        if len(pool) == 2 and len(pool[0]) == 1 and len(pool[1]) == 1:
            a0 = pool[0][0]
            a1 = pool[1][0]
            if a0 < a1:
                pair_weights[(a0, a1)] += weight
            else:
                pair_weights[(a1, a0)] += weight
        else:
            pool_weights[pool] += weight
            if not has_multi_member:
                for t in pool:
                    if len(t) > 1:
                        has_multi_member = True
                        break

    pairs_1v1 = [(a0, a1, w) for (a0, a1), w in pair_weights.items()]
    general_pools = list(pool_weights.items())
    return wins, pairs_1v1, general_pools, has_multi_member


def _pl_log_posterior(
    wins: Sequence[float],
    pairs_1v1: Sequence[tuple[int, int, float]],
    general_pools: Sequence[tuple[tuple[tuple[int, ...], ...], float]],
    theta: Sequence[float],
    l2_reg: float,
) -> float:
    exp = math.exp
    log = math.log
    ll = 0.0
    half_l2 = 0.5 * l2_reg
    for wi, ti in zip(wins, theta, strict=True):
        ll += wi * ti - half_l2 * ti * ti
    for a0, a1, weight in pairs_1v1:
        s0 = theta[a0]
        s1 = theta[a1]
        if s0 >= s1:
            ll -= weight * (s0 + log(1.0 + exp(s1 - s0)))
        else:
            ll -= weight * (s1 + log(1.0 + exp(s0 - s1)))
    for pool, weight in general_pools:
        scores = [sum(theta[idx] for idx in t) for t in pool]
        ms = max(scores)
        ll -= weight * (ms + log(sum(exp(s - ms) for s in scores)))
    return ll


def _mm_pl_step(
    n: int,
    wins: Sequence[float],
    pairs_1v1: Sequence[tuple[int, int, float]],
    general_pools: Sequence[tuple[tuple[tuple[int, ...], ...], float]],
    has_multi_member: bool,
    theta: Sequence[float],
    l2_reg: float,
) -> list[float]:
    """One exact Hunter (2004) Minorization-Maximization step for regularized Plackett-Luce.

    Uses the exact Jensen minorizer for arbitrary team sizes `k = |T|` (1v1, 2v2, 4p FFA),
    yielding a strictly concave 1D separable update per agent guaranteed to monotonically
    increase the regularized Plackett-Luce log-posterior with zero overshooting.
    """
    exp = math.exp
    log = math.log
    c1 = [0.0] * n
    c_multi: list[dict[int, float]] | None = [{} for _ in range(n)] if has_multi_member else None

    for a0, a1, weight in pairs_1v1:
        diff = theta[a0] - theta[a1]
        if diff >= 0.0:
            z = exp(-diff)
            inv = weight / (1.0 + z)
            wp0 = inv
            wp1 = z * inv
        else:
            z = exp(diff)
            inv = weight / (1.0 + z)
            wp0 = z * inv
            wp1 = inv
        c1[a0] += wp0
        c1[a1] += wp1

    for pool, weight in general_pools:
        p_len = len(pool)
        if p_len == 2:
            t0, t1 = pool
            if len(t0) == 2 and len(t1) == 2:
                s0 = theta[t0[0]] + theta[t0[1]]
                s1 = theta[t1[0]] + theta[t1[1]]
                diff = s0 - s1
                if diff >= 0.0:
                    z = exp(-diff)
                    inv = weight / (1.0 + z)
                    wp0 = inv
                    wp1 = z * inv
                else:
                    z = exp(diff)
                    inv = weight / (1.0 + z)
                    wp0 = z * inv
                    wp1 = inv
                assert c_multi is not None
                b = c_multi[t0[0]]
                b[2] = b.get(2, 0.0) + wp0
                b = c_multi[t0[1]]
                b[2] = b.get(2, 0.0) + wp0
                b = c_multi[t1[0]]
                b[2] = b.get(2, 0.0) + wp1
                b = c_multi[t1[1]]
                b[2] = b.get(2, 0.0) + wp1
                continue
        scores = [sum(theta[idx] for idx in t) for t in pool]
        ms = max(scores)
        exps = [exp(s - ms) for s in scores]
        inv_denom = weight / sum(exps)
        for t, e in zip(pool, exps, strict=True):
            wp = e * inv_denom
            kt = len(t)
            if kt == 1:
                c1[t[0]] += wp
            else:
                assert c_multi is not None
                for idx in t:
                    bucket = c_multi[idx]
                    bucket[kt] = bucket.get(kt, 0.0) + wp

    new_theta = [0.0] * n
    for i in range(n):
        ti = theta[i]
        wi = wins[i]
        a1 = c1[i]
        extra = c_multi[i] if c_multi is not None else None

        if not extra:
            if a1 <= 0.0:
                new_theta[i] = 0.0
                continue
            if l2_reg <= 0.0:
                new_theta[i] = ti + (log(wi / a1) if wi > 0.0 else 0.0)
                continue
            # Fast exact 1D Newton for g(d) = wi - a1 * exp(d) - l2_reg * (ti + d) = 0
            lo = -25.0
            hi = 25.0
            # Smart warm start near unregularized Hunter ratio
            if wi > 0.0:
                d = log(wi / a1)
                if d < -10.0:
                    d = -10.0
                elif d > 10.0:
                    d = 10.0
            else:
                d = 0.0
            for _ in range(16):
                ae = a1 * exp(d)
                val = wi - ae - l2_reg * (ti + d)
                if val > 0.0:
                    if d > lo:
                        lo = d
                else:
                    if d < hi:
                        hi = d
                if abs(val) < 1e-12:
                    break
                deriv = -ae - l2_reg
                cand = d - val / deriv
                if cand <= lo or cand >= hi:
                    cand = 0.5 * (lo + hi)
                if abs(cand - d) < 1e-12:
                    d = cand
                    break
                d = cand
            new_theta[i] = ti + d
        else:
            # General multi-team-size separable root: wi - a1*exp(d) - sum_{k>1} ak*exp(k*d) - l2*(ti+d) = 0
            lo = -25.0
            hi = 25.0
            d = 0.0
            for _ in range(24):
                val = wi - l2_reg * (ti + d)
                deriv = -l2_reg
                if a1 > 0.0:
                    ae1 = a1 * exp(max(-40.0, min(40.0, d)))
                    val -= ae1
                    deriv -= ae1
                for k, ak in extra.items():
                    ek = ak * exp(max(-40.0, min(40.0, k * d)))
                    val -= ek
                    deriv -= k * ek
                if val > 0.0:
                    if d > lo:
                        lo = d
                else:
                    if d < hi:
                        hi = d
                if abs(val) < 1e-12:
                    break
                cand = d - val / deriv if abs(deriv) > 1e-18 else 0.5 * (lo + hi)
                if cand <= lo or cand >= hi:
                    cand = 0.5 * (lo + hi)
                if abs(cand - d) < 1e-12:
                    d = cand
                    break
                d = cand
            new_theta[i] = ti + d
    return new_theta


def _solve_pl_theta(
    n: int,
    stage_items: Sequence[tuple[tuple[int, ...], tuple[tuple[int, ...], ...], float]],
    *,
    init_theta: Sequence[float] | None = None,
    l2_reg: float = DEFAULT_PL_L2_REG,
    max_iter: int = 300,
    tol: float = 1e-9,
) -> list[float]:
    """Exact Hunter (2004) MM solver with monotone SQUAREM acceleration."""
    theta = list(init_theta) if init_theta is not None else [0.0] * n
    if not stage_items or max_iter <= 0:
        return theta

    wins, pairs_1v1, general_pools, has_multi = _compile_pl_problem(n, stage_items)

    for _ in range(max_iter):
        th1 = _mm_pl_step(n, wins, pairs_1v1, general_pools, has_multi, theta, l2_reg)
        if tol > 0.0 and max(abs(th1[i] - theta[i]) for i in range(n)) < tol:
            theta = th1
            break
        th2 = _mm_pl_step(n, wins, pairs_1v1, general_pools, has_multi, th1, l2_reg)
        if tol > 0.0 and max(abs(th2[i] - th1[i]) for i in range(n)) < tol:
            theta = th2
            break
        r = [th1[i] - theta[i] for i in range(n)]
        v = [(th2[i] - th1[i]) - r[i] for i in range(n)]
        r_norm2 = sum(x * x for x in r)
        v_norm2 = sum(x * x for x in v)
        if v_norm2 > 1e-24 and r_norm2 > 1e-24:
            alpha = -math.sqrt(r_norm2 / v_norm2)
            if alpha > -1.0:
                alpha = -1.0
            cand = [theta[i] - 2.0 * alpha * r[i] + alpha * alpha * v[i] for i in range(n)]
            cand = _mm_pl_step(n, wins, pairs_1v1, general_pools, has_multi, cand, l2_reg)
            if (
                _pl_log_posterior(wins, pairs_1v1, general_pools, cand, l2_reg)
                >= _pl_log_posterior(wins, pairs_1v1, general_pools, th2, l2_reg) - 1e-12
            ):
                theta = cand
                if tol > 0.0 and max(abs(theta[i] - th2[i]) for i in range(n)) < tol:
                    break
                continue
        theta = th2
    return theta


def _pl_fisher_diag(
    n: int,
    stage_items: Sequence[tuple[tuple[int, ...], tuple[tuple[int, ...], ...], float]],
    theta: Sequence[float],
    l2_reg: float,
) -> list[float]:
    """Diagonal Fisher information of the regularized Plackett-Luce log-posterior at `theta`."""
    exp = math.exp
    info = [max(1e-6, float(l2_reg)) for _ in range(n)]
    for _win_team, pool, weight in stage_items:
        scores = [sum(theta[idx] for idx in t) for t in pool]
        ms = max(scores)
        exps = [exp(s - ms) for s in scores]
        denom = sum(exps)
        for t, e in zip(pool, exps, strict=True):
            p = e / denom
            w_var = weight * p * (1.0 - p)
            for idx in t:
                info[idx] += w_var
    return info


def fit_mle_plackett_luce(
    outcomes: Sequence[MatchOutcome],
    *,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    scale: float = 400.0,
    l2_reg: float = DEFAULT_PL_L2_REG,
    max_iter: int = 300,
    tol: float = 1e-9,
    mode_filter: str | None = None,
) -> dict[str, float]:
    """Fit exact offline MLE Plackett-Luce ratings anchored at `anchor_agent = 1500.0`.

    Supports 1v1, 2v2 (team log-strength sum `theta_team = sum(theta_i)`), 4p FFA
    ordered rankings, draws (symmetric half-wins), and tick-cap timeouts via exact
    Hunter (2004) Minorization-Maximization (MM) with tiny L2 prior regularization.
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


def filter_complete_blocks(
    outcomes: Sequence[MatchOutcome],
    *,
    mode_filter: str | None = None,
    require_complete_blocks: bool = True,
) -> tuple[dict[str, list[MatchOutcome]], int]:
    """Group outcomes by `block_id` and exclude incomplete, unhealthy, duplicate, or mixed-mode blocks.

    Fail-closed invariants shared by `paired_block_bootstrap_ci` and `report.py`:
    - Duplicate `match_id`s are detected across ALL `outcomes` BEFORE `mode_filter` and taint
      every `block_id` containing any copy of a duplicated `match_id`.
    - Mixed-mode `block_id`s (containing > 1 distinct `mode`) are detected BEFORE `mode_filter`
      and strictly excluded.
    - Any block containing a crash, hang, invalid, or unverified match is strictly excluded
      (both the unhealthy match AND its surviving corner-swap partners).
    - When `require_complete_blocks` is True, every surviving block must match its mode's exact
      `EXPECTED_BLOCK_SIZE` (2 for `1v1`/`2v2`, 4 for `ffa4`).
    """
    by_mid: dict[str, list[MatchOutcome]] = defaultdict(list)
    modes_by_block: dict[str, set[str]] = defaultdict(set)
    for o in outcomes:
        by_mid[o.match_id].append(o)
        modes_by_block[o.block_id].add(o.mode)

    tainted_blocks: set[str] = {bid for bid, mset in modes_by_block.items() if len(mset) != 1}
    for grp in by_mid.values():
        if len(grp) > 1:
            for dup_o in grp:
                tainted_blocks.add(dup_o.block_id)

    raw_by_block: dict[str, list[MatchOutcome]] = defaultdict(list)
    for o in outcomes:
        if mode_filter is not None and o.mode != mode_filter:
            continue
        raw_by_block[o.block_id].append(o)

    complete: dict[str, list[MatchOutcome]] = {}
    excluded = 0
    for bid, items in raw_by_block.items():
        if bid in tainted_blocks:
            excluded += 1
            continue
        if not all(o.is_scoreable for o in items):
            excluded += 1
            continue
        if require_complete_blocks:
            mode = items[0].mode
            expected = EXPECTED_BLOCK_SIZE.get(mode, 2)
            if len(items) != expected:
                excluded += 1
                continue
        complete[bid] = items
    return complete, excluded


_filter_complete_blocks = filter_complete_blocks


def paired_block_bootstrap_ci(
    outcomes: Sequence[MatchOutcome],
    *,
    n_resamples: int = 1000,
    seed: int = 20260226,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    scale: float = 400.0,
    l2_reg: float = DEFAULT_PL_L2_REG,
    mode_filter: str | None = None,
    require_complete_blocks: bool = True,
    group_by_parent_block: bool = False,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> dict[str, RatingCI]:
    """Paired-block bootstrap 95% CIs resampling WHOLE complete `block_id`s (or
    `effective_parent_block_id`s when `group_by_parent_block=True`).

    Excludes incomplete/crashed swap blocks so corner asymmetry never biases CIs.
    Pre-aggregates per-block stages and warm-starts each resample from the full-sample
    Hunter MM `theta`. Applies a Laplace Fisher-information floor if a non-anchor agent
    has a degenerate unanimous record (e.g. 4-0) so CIs never collapse to zero width.
    """
    if group_by_parent_block:
        by_block, _crash_ex, _corr_ex = filter_complete_parent_blocks_detailed(
            outcomes,
            mode_filter=mode_filter,
            require_complete_blocks=require_complete_blocks,
            require_mirrored_2v2=require_mirrored_2v2,
            require_three_order_ffa4=require_three_order_ffa4,
            expected_schedule=expected_schedule,
        )
    else:
        by_block, _excluded = _filter_complete_blocks(
            outcomes,
            mode_filter=mode_filter,
            require_complete_blocks=require_complete_blocks,
        )
    if not by_block:
        return {}

    valid = [o for bid in sorted(by_block) for o in by_block[bid]]
    agents = sorted({a for o in valid for team in o.teams for a in team})
    idx_of = {a: i for i, a in enumerate(agents)}
    n = len(agents)
    anchor_idx = idx_of.get(anchor_agent)

    # Full-sample exact Hunter MM point estimate
    full_agg = _encode_outcome_stages(valid, idx_of)
    full_items = [(k[0], k[1], w) for k, w in full_agg.items()]
    point_theta = _solve_pl_theta(n, full_items, l2_reg=l2_reg, max_iter=300, tol=1e-9)
    fisher_diag = _pl_fisher_diag(n, full_items, point_theta, l2_reg)
    anchor_point_theta = (
        point_theta[anchor_idx] if anchor_idx is not None else (sum(point_theta) / n)
    )
    point = {
        agent: round(
            _pl_elo_scale(point_theta[idx_of[agent]], anchor_point_theta, anchor_rating, scale), 2
        )
        for agent in agents
    }

    # Pre-encode every whole complete block ONCE (paired swaps / 4-match Latin squares stay intact)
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
            n, boot_items, init_theta=point_theta, l2_reg=l2_reg, max_iter=60, tol=1e-4
        )
        a_theta = b_theta[anchor_idx] if anchor_idx is not None else (sum(b_theta) / n)
        for i in range(n):
            samples[i].append(anchor_rating + elo_factor * (b_theta[i] - a_theta))

    out: dict[str, RatingCI] = {}
    for i, agent in enumerate(agents):
        vals = sorted(samples[i] or [point[agent]])
        lo_idx = max(0, int(math.floor(0.025 * (len(vals) - 1))))
        hi_idx = min(len(vals) - 1, int(math.ceil(0.975 * (len(vals) - 1))))
        ci_lo = vals[lo_idx]
        ci_hi = vals[hi_idx]
        # Guard against degenerate 0-width CIs on unanimous small records (e.g. 4-0)
        if i != anchor_idx and (ci_hi - ci_lo) < 1e-6:
            se_theta = 1.0 / math.sqrt(max(1e-4, fisher_diag[i]))
            half_width = min(400.0, 1.96 * elo_factor * se_theta)
            ci_lo = point[agent] - half_width
            ci_hi = point[agent] + half_width
        out[agent] = RatingCI(
            agent_id=agent,
            point_elo=point[agent],
            ci_low_95=round(ci_lo, 2),
            ci_high_95=round(ci_hi, 2),
            n_resamples=n_resamples,
            n_blocks=num_blocks,
        )
    return out


def fit_mode_separated_mle_cis(
    outcomes: Sequence[MatchOutcome],
    *,
    n_resamples: int = 1000,
    seed: int = 20260226,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    scale: float = 400.0,
    l2_reg: float = DEFAULT_PL_L2_REG,
    require_complete_blocks: bool = True,
) -> dict[str, dict[str, RatingCI]]:
    """Compute unified (`overall`) AND per-mode (`1v1`, `2v2`, `ffa4`) MLE Elo + 95% CIs."""
    modes: tuple[tuple[str, str | None, int], ...] = (
        ("overall", None, 0),
        ("1v1", "1v1", 11),
        ("2v2", "2v2", 22),
        ("ffa4", "ffa4", 33),
    )
    return {
        label: paired_block_bootstrap_ci(
            outcomes,
            n_resamples=n_resamples,
            seed=seed + offset,
            anchor_agent=anchor_agent,
            anchor_rating=anchor_rating,
            scale=scale,
            l2_reg=l2_reg,
            mode_filter=m_filter,
            require_complete_blocks=require_complete_blocks,
        )
        for label, m_filter, offset in modes
    }


# ---------------------------------------------------------------------------
# Matched Parent-Block Filtering, Equal-Weighted 24-Slice Fitness & Paired-Difference CI
# ---------------------------------------------------------------------------


def _agent_outcome_score(outcome: MatchOutcome, agent_id: str) -> float | None:
    """Normalized `[0.0, 1.0]` placement score for `agent_id` in one scoreable match."""
    if not outcome.is_scoreable:
        return None
    ranks = outcome.effective_ranks
    k = len(outcome.teams)
    for team, rk in zip(outcome.teams, ranks, strict=True):
        if agent_id in team:
            tied = sum(1 for r in ranks if r == rk)
            worse = sum(1 for r in ranks if r > rk)
            return (worse + 0.5 * (tied - 1)) / max(1.0, float(k - 1))
    return None


def is_live_provenance(outcome: MatchOutcome) -> bool:
    """Fail-closed provenance check: explicit `provenance == 'live'` and neither `simulated` nor `synthetic` truthy."""
    return outcome.is_live_provenance


def _spec_expected_teams(spec: Any) -> tuple[tuple[str, ...], ...] | None:
    """Derive canonical ordered team/corner tuples from a `MatchSpec`'s `SeatAssignment`s."""
    seats = getattr(spec, "seats", None)
    if not seats:
        return None
    ordered_seats = sorted(seats, key=lambda s: int(s.corner))
    mode = str(getattr(spec, "mode", ""))
    if mode == "ffa4":
        return tuple((str(s.agent_id),) for s in ordered_seats)
    team_order: list[int] = []
    by_team: dict[int, list[str]] = {}
    for s in ordered_seats:
        tid = int(s.team)
        if tid not in by_team:
            team_order.append(tid)
            by_team[tid] = []
        by_team[tid].append(str(s.agent_id))
    return tuple(tuple(by_team[tid]) for tid in team_order)


def _spec_seat_signature(spec: Any) -> tuple[tuple[int, int, int, str], ...] | None:
    """Canonical corner-sorted `(slot, corner, team, agent_id)` seat signature for a `MatchSpec`."""
    seats = getattr(spec, "seats", None)
    if not seats:
        return None
    ordered = sorted(seats, key=lambda s: int(getattr(s, "corner", s.slot)))
    return tuple(
        (int(s.slot), int(getattr(s, "corner", s.slot)), int(s.team), str(s.agent_id))
        for s in ordered
    )


def _outcome_matches_spec(outcome: MatchOutcome, spec: Any) -> bool:
    """Verify full scheduled identity (split, mode, balance, gold, map, blocks, exact seat/team order,
    and recorded seed/ausgleich/freeze_learning/seat_signature metadata)."""
    spec_pid = (
        getattr(spec, "effective_parent_block_id", None)
        or getattr(spec, "parent_block_id", "")
        or getattr(spec, "block_id", "")
    )
    spec_split = getattr(spec, "split", None)
    if spec_split is not None and outcome.split != str(spec_split):
        return False
    if (
        outcome.mode != str(spec.mode)
        or outcome.balance != str(spec.balance)
        or int(outcome.start_gold) != int(spec.start_gold)
        or outcome.map_name != str(spec.map_name)
        or outcome.block_id != str(spec.block_id)
        or outcome.effective_parent_block_id != str(spec_pid)
    ):
        return False
    exp_teams = _spec_expected_teams(spec)
    if exp_teams is not None and outcome.teams != exp_teams:
        return False
    meta = outcome.metadata
    spec_seed = getattr(spec, "seed", None)
    if spec_seed is not None:
        if isinstance(spec_seed, bool) or not isinstance(spec_seed, int):
            return False
        if "seed" not in meta:
            return False
        raw_seed = meta["seed"]
        if (
            isinstance(raw_seed, bool)
            or not isinstance(raw_seed, int)
            or raw_seed != int(spec_seed)
        ):
            return False
    # Competitive fairness invariants are ALWAYS mandatory even if a spoofed spec overrides them!
    spec_aus = getattr(spec, "ausgleich", COMPETITIVE_FAIR_AUSGLEICH)
    if (
        isinstance(spec_aus, bool)
        or not isinstance(spec_aus, int)
        or int(spec_aus) != COMPETITIVE_FAIR_AUSGLEICH
    ):
        return False
    if getattr(spec, "freeze_learning", True) is not True:
        return False
    if "ausgleich" in meta and meta["ausgleich"] is not None:
        raw_aus = meta["ausgleich"]
        if (
            isinstance(raw_aus, bool)
            or not isinstance(raw_aus, int)
            or raw_aus != COMPETITIVE_FAIR_AUSGLEICH
        ):
            return False
    if "freeze_learning" in meta and meta["freeze_learning"] is not None:
        if meta["freeze_learning"] is not True:
            return False
    if "match_uid" in meta and meta["match_uid"] is not None:
        if not isinstance(meta["match_uid"], str) or meta["match_uid"] != str(spec.match_id):
            return False
    exp_sig = _spec_seat_signature(spec)
    if "seat_signature" in meta and meta["seat_signature"] is not None:
        if exp_sig is not None:
            try:
                got_sig = tuple(tuple(row) for row in meta["seat_signature"])
            except TypeError:
                return False
            if got_sig != exp_sig:
                return False
    if "roster_signature" in meta and meta["roster_signature"] is not None:
        if exp_sig is not None:
            exp_roster = tuple(row[3] for row in exp_sig)
            try:
                got_roster = tuple(meta["roster_signature"])
            except TypeError:
                return False
            if got_roster != exp_roster:
                return False
    if "corner_signature" in meta and meta["corner_signature"] is not None:
        if exp_sig is not None:
            exp_corners = tuple((row[0], row[1]) for row in exp_sig)
            try:
                got_corners = tuple(tuple(pair) for pair in meta["corner_signature"])
            except TypeError:
                return False
            if got_corners != exp_corners:
                return False
    if "observed_teams" in meta and meta["observed_teams"] is not None:
        if exp_sig is not None:
            raw_obs_teams = meta["observed_teams"]
            if not isinstance(raw_obs_teams, Mapping):
                return False
            exp_teams_map = {row[0]: row[2] for row in exp_sig}
            if len(raw_obs_teams) != len(exp_teams_map):
                return False
            for slot, want_team in exp_teams_map.items():
                got_t = raw_obs_teams.get(slot)
                if isinstance(got_t, bool) or not isinstance(got_t, int) or got_t != want_team:
                    return False
    return True


# ---------------------------------------------------------------------------
# Single Authoritative Competitive Eligibility Validator (Astra P0 #2)
# Shared by `ratings.py`, `hillclimb.py`, and `live_batch.py`.
# ---------------------------------------------------------------------------


def extract_nonneg_int_max(mapping: Mapping[str, Any], *keys: str) -> tuple[bool, int, bool]:
    """Return `(found, max_nonneg_val, malformed)` across ALL present alias keys.

    Never lets a clean alias (`new_ai_run_errors=0`) hide a dirty alias (`ai_errors=7`).
    """
    found = False
    best = 0
    malformed = False
    for key in keys:
        if key in mapping:
            found = True
            raw = mapping[key]
            if (
                raw is None
                or isinstance(raw, bool)
                or not isinstance(raw, (int, float))
                or not math.isfinite(float(raw))
                or float(raw) < 0
            ):
                malformed = True
            else:
                val = int(raw)
                if val > best:
                    best = val
    return found, best, malformed


def merge_metrics_worst_case(
    base: Mapping[str, Any],
    supplement: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Monotonically merge outcome metadata with supplemental quality metrics.

    NEVER lets clean supplemental entries overwrite dirty outcome counters, unfrozen flags,
    false governance booleans, higher latency/gap values, or lower look counts.
    """
    merged = dict(base)
    if not supplement:
        return merged

    for k, v in supplement.items():
        if k not in merged:
            merged[k] = v

    for canon_key, aliases in (
        ("ai_errors", ("ai_errors", "new_ai_run_errors", "ai_run_error_count")),
        ("ucp_errors", ("ucp_errors", "new_ucp3_err_fatl", "ucp3_err_fatl_count")),
        ("halt_count", ("halt_count", "new_ai_halts", "ai_halt_count", "halts")),
    ):
        b_found, b_val, b_bad = extract_nonneg_int_max(base, *aliases)
        s_found, s_val, s_bad = extract_nonneg_int_max(supplement, *aliases)
        if b_found or s_found:
            for ak in aliases:
                merged.pop(ak, None)
            if b_bad or s_bad:
                merged[canon_key] = None
            else:
                merged[canon_key] = max(b_val if b_found else 0, s_val if s_found else 0)

    for bool_key in (
        "freeze_learning",
        "ai_entered",
        "controller_ready",
        "seat_ownership_ok",
        "tick1_ok",
        "provenance_audit_ok",
        "verified",
    ):
        in_b = bool_key in base
        in_s = bool_key in supplement
        if in_b and in_s:
            merged[bool_key] = (
                base[bool_key] if base[bool_key] is not True else supplement[bool_key]
            )
        elif in_b:
            merged[bool_key] = base[bool_key]
        elif in_s:
            merged[bool_key] = supplement[bool_key]

    for flag_key in ("simulated", "synthetic", "unverified", "duplicate_match_id", "git_dirty"):
        if _is_truthy(base.get(flag_key)) or _is_truthy(supplement.get(flag_key)):
            merged[flag_key] = True

    base_cp = base.get("code_provenance")
    supp_cp = supplement.get("code_provenance")
    if isinstance(base_cp, Mapping) and isinstance(supp_cp, Mapping):
        merged_cp = dict(base_cp)
        for ck, cv in supp_cp.items():
            if ck not in merged_cp or merged_cp[ck] in (None, ""):
                merged_cp[ck] = cv
        if _is_truthy(base_cp.get("git_dirty")) or _is_truthy(supp_cp.get("git_dirty")):
            merged_cp["git_dirty"] = True
        merged["code_provenance"] = merged_cp

    if "missing_observation_evidence" in base or "missing_observation_evidence" in supplement:
        comb_miss: list[str] = []
        for src in (
            base.get("missing_observation_evidence"),
            supplement.get("missing_observation_evidence"),
        ):
            if isinstance(src, (list, tuple, set)):
                for item in src:
                    s_item = str(item).strip()
                    if s_item and s_item not in comb_miss:
                        comb_miss.append(s_item)
        if comb_miss:
            merged["missing_observation_evidence"] = tuple(comb_miss)

    for max_key in ("p95_ticks_per_look", "max_look_gap_ticks", "max_blind_share"):
        if max_key in base and max_key in supplement:
            bv, sv = base[max_key], supplement[max_key]
            b_ok = (
                not isinstance(bv, bool)
                and isinstance(bv, (int, float))
                and math.isfinite(float(bv))
            )
            s_ok = (
                not isinstance(sv, bool)
                and isinstance(sv, (int, float))
                and math.isfinite(float(sv))
            )
            if not b_ok:
                merged[max_key] = bv
            elif not s_ok:
                merged[max_key] = sv
            else:
                merged[max_key] = max(float(bv), float(sv))

    if "look_count" in base and "look_count" in supplement:
        bv, sv = base["look_count"], supplement["look_count"]
        b_ok = isinstance(bv, int) and not isinstance(bv, bool)
        s_ok = isinstance(sv, int) and not isinstance(sv, bool)
        if not b_ok:
            merged["look_count"] = bv
        elif not s_ok:
            merged["look_count"] = sv
        else:
            merged["look_count"] = min(bv, sv)

    for map_key, mode in (
        ("per_seat_ai_entered", "and"),
        ("per_seat_looks", "min"),
        ("per_seat_p95", "max"),
        ("per_seat_max_gap", "max"),
    ):
        bm = base.get(map_key)
        sm = supplement.get(map_key)
        if isinstance(bm, Mapping) and isinstance(sm, Mapping):
            out_m: dict[str, Any] = {}
            for sk in set(bm.keys()) | set(sm.keys()):
                if sk in bm and sk not in sm:
                    out_m[sk] = bm[sk]
                elif sk in sm and sk not in bm:
                    out_m[sk] = sm[sk]
                else:
                    bv, sv = bm[sk], sm[sk]
                    if mode == "and":
                        out_m[sk] = bv if bv is not True else sv
                    elif mode == "min":
                        b_ok = isinstance(bv, int) and not isinstance(bv, bool)
                        s_ok = isinstance(sv, int) and not isinstance(sv, bool)
                        out_m[sk] = min(bv, sv) if (b_ok and s_ok) else (bv if not b_ok else sv)
                    else:
                        b_ok = (
                            not isinstance(bv, bool)
                            and isinstance(bv, (int, float))
                            and math.isfinite(float(bv))
                        )
                        s_ok = (
                            not isinstance(sv, bool)
                            and isinstance(sv, (int, float))
                            and math.isfinite(float(sv))
                        )
                        out_m[sk] = (
                            max(float(bv), float(sv))
                            if (b_ok and s_ok)
                            else (bv if not b_ok else sv)
                        )
            merged[map_key] = out_m

    return merged


def _extract_outcome_revision(meta: Mapping[str, Any]) -> tuple[str | None, bool]:
    """Extract `(revision_hash, is_dirty)` from outcome metadata."""
    cp = meta.get("code_provenance")
    is_dirty = _is_truthy(meta.get("git_dirty")) or (
        isinstance(cp, Mapping) and _is_truthy(cp.get("git_dirty"))
    )
    if isinstance(cp, Mapping):
        for k in ("code_hash", "git_head", "revision"):
            raw = cp.get(k)
            if isinstance(raw, str) and raw.strip():
                return raw.strip(), is_dirty
    for k in ("code_hash", "revision", "git_head"):
        raw = meta.get(k)
        if isinstance(raw, str) and raw.strip():
            return raw.strip(), is_dirty
    return None, is_dirty


@dataclass(frozen=True)
class OutcomeEligibilityResult:
    """Single-outcome competitive eligibility verdict from the shared validator."""

    match_id: str
    parent_block_id: str
    eligible: bool
    reasons: tuple[str, ...]
    category: str  # "ok" | "crash" | "corrupted" | "quality"


@dataclass(frozen=True)
class PanelEligibilityResult:
    """Panel-level competitive eligibility verdict shared by ratings, hillclimb & live_batch."""

    ok: bool
    eligible_outcomes: tuple[MatchOutcome, ...]
    outcome_results: Mapping[str, OutcomeEligibilityResult]
    rejected_by_match_id: Mapping[str, tuple[str, ...]]
    tainted_parent_block_ids: frozenset[str]
    crash_tainted_parent_block_ids: frozenset[str]
    corrupted_tainted_parent_block_ids: frozenset[str]
    rejection_reasons: tuple[str, ...]
    provenance_ok: bool
    freeze_learning_ok: bool
    verification_ok: bool
    quality_ok: bool
    revision_consistency_ok: bool
    attempt_uniqueness_ok: bool
    no_duplicate_match_ids_ok: bool
    observed_revisions: tuple[str, ...]


def validate_competitive_outcome_eligibility(
    outcome: MatchOutcome,
    *,
    expected_spec: Any = None,
    quality_metrics: Mapping[str, Any] | None = None,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    max_look_gap_ticks: float | None = DEFAULT_MAX_LOOK_GAP_TICKS,
    max_blind_share: float | None = DEFAULT_MAX_BLIND_SHARE,
    min_looks: int | None = None,
    require_quality_metrics: bool = True,
    require_controller_evidence: bool = True,
    require_per_seat_metrics: bool = False,
    require_revision_provenance: bool = True,
) -> OutcomeEligibilityResult:
    """Authoritative per-outcome competitive eligibility validator (Astra P0 #2).

    Enforces fail-closed:
    - Symmetric competitive mode only (rejects asymmetric gauntlet outcomes).
    - Verified live provenance (never simulated, synthetic, unverified, or untagged).
    - Independent verification metadata (`tick1_ok is True` and `provenance_audit_ok` / `verified`).
    - Unconditional `freeze_learning is True` (even if both outcome and `expected_spec` set False!).
    - Unconditional fair `ausgleich == 3` (`noAdvantage`).
    - Non-empty, non-stale `attempt_uid` and matching `match_uid`.
    - Zero `ai_errors`, `ucp_errors`, and `halts` / `halt_count`.
    - Controller ownership (`controller_ready`, `seat_ownership_ok`, `ai_entered`) and quality metrics
      (`look_count`, `p95_ticks_per_look`, optional gap/blind-share and per-seat completeness).
    """
    pid = outcome.effective_parent_block_id
    base_metrics: dict[str, Any] = {"duration_ticks": outcome.duration_ticks}
    base_metrics.update(outcome.metadata)
    merged = merge_metrics_worst_case(base_metrics, quality_metrics)
    if expected_spec is not None and getattr(expected_spec, "seats", None):
        merged["expected_slots"] = [int(s.slot) for s in expected_spec.seats]

    corrupted_reasons: list[str] = []
    quality_reasons: list[str] = []

    # 0. Asymmetric gauntlet results MUST NEVER enter symmetric Plackett-Luce ratings or promotion
    if (
        str(outcome.mode).strip().lower().startswith("gauntlet")
        or merged.get("rating_eligible") is False
        or str(merged.get("provenance_scope", "")).strip().lower() == "asymmetric_gauntlet"
    ):
        corrupted_reasons.append("asymmetric_gauntlet_not_rating_eligible")

    # 1. Live provenance
    if (
        outcome.is_simulated_or_synthetic
        or _is_truthy(merged.get("simulated"))
        or _is_truthy(merged.get("synthetic"))
    ):
        corrupted_reasons.append("simulated_or_synthetic_outcome")
    elif not outcome.is_live_provenance:
        corrupted_reasons.append(f"non_live_provenance:{outcome.provenance!r}")

    if _is_truthy(merged.get("duplicate_match_id")):
        corrupted_reasons.append("duplicate_match_id")

    # 2. Unconditional freeze_learning == True & fair ausgleich == 3 (even if expected_spec disagrees!)
    if expected_spec is not None:
        if getattr(expected_spec, "freeze_learning", True) is not True:
            corrupted_reasons.append("expected_spec_freeze_learning_not_true")
        spec_aus = getattr(expected_spec, "ausgleich", COMPETITIVE_FAIR_AUSGLEICH)
        if (
            isinstance(spec_aus, bool)
            or not isinstance(spec_aus, int)
            or int(spec_aus) != COMPETITIVE_FAIR_AUSGLEICH
        ):
            corrupted_reasons.append(f"expected_spec_unfair_ausgleich:{spec_aus!r}")

    if merged.get("freeze_learning") is not True:
        corrupted_reasons.append(f"freeze_learning_not_true:{merged.get('freeze_learning')!r}")

    raw_aus = merged.get("ausgleich")
    if (
        isinstance(raw_aus, bool)
        or not isinstance(raw_aus, int)
        or int(raw_aus) != COMPETITIVE_FAIR_AUSGLEICH
    ):
        corrupted_reasons.append(f"invalid_or_missing_ausgleich:{raw_aus!r}")

    # 3. Attempt ID & match identity binding
    raw_att_uid = merged.get("attempt_uid")
    raw_att_id = merged.get("attempt_id")
    att_uid_clean = (
        raw_att_uid.strip() if isinstance(raw_att_uid, str) and raw_att_uid.strip() else None
    )
    att_id_clean = (
        raw_att_id.strip() if isinstance(raw_att_id, str) and raw_att_id.strip() else None
    )
    if att_uid_clean and att_id_clean and att_uid_clean != att_id_clean:
        corrupted_reasons.append(f"conflicting_attempt_uid:{att_uid_clean!r}!={att_id_clean!r}")
    att_clean = att_uid_clean or att_id_clean
    if att_clean is None:
        corrupted_reasons.append("missing_attempt_uid")
    else:
        for exp_key in ("expected_attempt_uid", "expected_attempt_id"):
            exp_att = merged.get(exp_key)
            if exp_att is not None and str(exp_att).strip() != att_clean:
                corrupted_reasons.append(
                    f"stale_attempt_uid:{att_clean!r}!={str(exp_att).strip()!r}"
                )
        if expected_spec is not None:
            for spec_att_key in ("attempt_uid", "attempt_id"):
                raw_spec_att = (
                    expected_spec.get(spec_att_key)
                    if isinstance(expected_spec, Mapping)
                    else getattr(expected_spec, spec_att_key, None)
                )
                if isinstance(raw_spec_att, str) and raw_spec_att.strip():
                    want_att = raw_spec_att.strip()
                    if att_clean != want_att:
                        corrupted_reasons.append(f"stale_attempt_uid:{att_clean!r}!={want_att!r}")
        if _is_truthy(merged.get("stale_attempt_uid")):
            corrupted_reasons.append("stale_attempt_uid")

    raw_muid = merged.get("match_uid")
    if raw_muid is not None and (
        not isinstance(raw_muid, str) or raw_muid.strip() != outcome.match_id
    ):
        corrupted_reasons.append(f"match_uid_mismatch:{raw_muid!r}!={outcome.match_id!r}")

    # 3b. Mandatory non-empty clean code revision provenance (Astra P0)
    if require_revision_provenance:
        rev_hash, rev_dirty = _extract_outcome_revision(merged)
        if rev_dirty:
            corrupted_reasons.append("dirty_code_revision")
        if rev_hash is None:
            corrupted_reasons.append("missing_code_revision")

    # Missing independent observation evidence (coordinator-fabricated without observation)
    miss_obs = merged.get("missing_observation_evidence")
    if isinstance(miss_obs, (list, tuple, set)) and len(miss_obs) > 0:
        corrupted_reasons.append(
            "missing_observation_evidence:" + ",".join(sorted(str(x) for x in miss_obs))
        )

    # Genuine runtime crash / hang: exclude entire parent block as crash exclusion when
    # structural/provenance/freeze invariants are intact; never treat invalid/corrupted as crash!
    if outcome.status == "invalid" or outcome.is_unverified:
        corrupted_reasons.append(
            "outcome_invalid_or_unverified" if outcome.status == "invalid" else "outcome_unverified"
        )
    elif outcome.status in ("crash", "hang"):
        if corrupted_reasons:
            return OutcomeEligibilityResult(
                match_id=outcome.match_id,
                parent_block_id=pid,
                eligible=False,
                reasons=tuple(dict.fromkeys(corrupted_reasons)),
                category="corrupted",
            )
        return OutcomeEligibilityResult(
            match_id=outcome.match_id,
            parent_block_id=pid,
            eligible=False,
            reasons=(f"runtime_{outcome.status}",),
            category="crash",
        )

    # 4. Verification metadata required on scoreable competitive outcomes
    if merged.get("tick1_ok") is not True:
        corrupted_reasons.append("missing_or_failed_tick1_verification")
    has_prov_audit = "provenance_audit_ok" in merged
    has_verified = "verified" in merged
    if has_prov_audit and merged.get("provenance_audit_ok") is not True:
        corrupted_reasons.append("provenance_audit_failed")
    if has_verified and merged.get("verified") is not True:
        corrupted_reasons.append("verification_flag_not_true")
    if not (merged.get("provenance_audit_ok") is True or merged.get("verified") is True):
        corrupted_reasons.append("missing_verification_metadata")

    # 5. Error & halt counters (zero tolerance across ALL alias keys)
    ai_found, ai_errs, ai_bad = extract_nonneg_int_max(
        merged, "ai_errors", "new_ai_run_errors", "ai_run_error_count"
    )
    ucp_found, ucp_errs, ucp_bad = extract_nonneg_int_max(
        merged, "ucp_errors", "new_ucp3_err_fatl", "ucp3_err_fatl_count"
    )
    halt_found, halt_cnt, halt_bad = extract_nonneg_int_max(
        merged, "halt_count", "new_ai_halts", "ai_halt_count", "halts"
    )
    if ai_bad:
        quality_reasons.append("invalid_ai_errors")
    elif ai_errs > 0:
        quality_reasons.append(f"ai_errors={ai_errs}")
    elif require_quality_metrics and not ai_found:
        quality_reasons.append("missing_ai_errors")

    if ucp_bad:
        quality_reasons.append("invalid_ucp_errors")
    elif ucp_errs > 0:
        quality_reasons.append(f"ucp_errors={ucp_errs}")
    elif require_quality_metrics and not ucp_found:
        quality_reasons.append("missing_ucp_errors")

    if halt_bad:
        quality_reasons.append("invalid_halt_count")
    elif halt_cnt > 0:
        quality_reasons.append(f"halt_count={halt_cnt}")
    elif require_quality_metrics and not halt_found:
        quality_reasons.append("missing_halt_count")

    # 6. Controller ownership & activity evidence
    if "ai_entered" in merged and merged["ai_entered"] is not None:
        if merged["ai_entered"] is not True:
            quality_reasons.append("ai_not_entered")
    elif require_controller_evidence:
        quality_reasons.append("ai_not_entered")

    if "controller_ready" in merged and merged["controller_ready"] is not None:
        if merged["controller_ready"] is not True:
            quality_reasons.append("controller_not_ready")
    elif require_controller_evidence:
        quality_reasons.append("controller_not_ready")

    if "seat_ownership_ok" in merged and merged["seat_ownership_ok"] is not None:
        if merged["seat_ownership_ok"] is not True:
            quality_reasons.append("seat_ownership_failed")
    elif require_controller_evidence:
        quality_reasons.append("seat_ownership_failed")

    # 7. Look count, p95 latency, gap, blind share & per-seat completeness
    final_tick: int | None = None
    for tk in ("final_tick", "terminal_tick", "duration_ticks"):
        raw_tk = merged.get(tk)
        if isinstance(raw_tk, int) and not isinstance(raw_tk, bool):
            final_tick = raw_tk
            break
    effective_min_looks = (
        int(min_looks)
        if min_looks is not None
        else (3 if (final_tick is not None and final_tick >= 600) else 1)
    )

    if "look_count" in merged and merged["look_count"] is not None:
        raw_lc = merged["look_count"]
        if isinstance(raw_lc, bool) or not isinstance(raw_lc, int):
            quality_reasons.append(f"insufficient_looks={raw_lc!r}<{effective_min_looks}")
        elif raw_lc < effective_min_looks:
            quality_reasons.append(f"insufficient_looks={raw_lc}<{effective_min_looks}")
    elif require_quality_metrics or ("look_count" in merged and merged["look_count"] is None):
        quality_reasons.append("missing_look_count")

    if "p95_ticks_per_look" in merged:
        raw_p95 = merged["p95_ticks_per_look"]
        if raw_p95 is None:
            quality_reasons.append("missing_p95")
        elif (
            isinstance(raw_p95, bool)
            or not isinstance(raw_p95, (int, float))
            or not math.isfinite(float(raw_p95))
        ):
            quality_reasons.append(f"invalid_p95={raw_p95!r}")
        else:
            p95 = float(raw_p95)
            if p95 <= 0.0:
                quality_reasons.append("missing_p95")
            elif p95 > float(max_p95_ticks):
                quality_reasons.append(f"p95_ticks_per_look={p95:.1f}>{float(max_p95_ticks):.1f}")
    elif require_quality_metrics:
        quality_reasons.append("missing_p95")

    expected_slot_keys: list[str] = []
    raw_exp_slots = merged.get("expected_slots")
    if isinstance(raw_exp_slots, (list, tuple, set)):
        for item in raw_exp_slots:
            if isinstance(item, int) and not isinstance(item, bool):
                expected_slot_keys.append(str(int(item)))
    raw_seat_sig = merged.get("seat_signature")
    if isinstance(raw_seat_sig, (list, tuple)):
        for item in raw_seat_sig:
            if (
                isinstance(item, (list, tuple))
                and item
                and isinstance(item[0], int)
                and not isinstance(item[0], bool)
            ):
                expected_slot_keys.append(str(int(item[0])))
    raw_seat_asgn = merged.get("seat_assignments")
    if isinstance(raw_seat_asgn, (list, tuple)):
        for item in raw_seat_asgn:
            if (
                isinstance(item, Mapping)
                and isinstance(item.get("slot"), int)
                and not isinstance(item.get("slot"), bool)
            ):
                expected_slot_keys.append(str(int(item["slot"])))
    expected_slot_keys = sorted(set(expected_slot_keys))

    per_seat_entered = merged.get("per_seat_ai_entered")
    if isinstance(per_seat_entered, Mapping) and per_seat_entered:
        for s_key, entered_val in sorted(per_seat_entered.items()):
            if entered_val is not True:
                quality_reasons.append(f"seat_{s_key}_not_entered")
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_entered:
                quality_reasons.append(f"missing_seat_{exp_s}_ai_entered")
    elif require_per_seat_metrics:
        quality_reasons.append("missing_per_seat_ai_entered")

    per_seat_looks = merged.get("per_seat_looks")
    if isinstance(per_seat_looks, Mapping) and per_seat_looks:
        for s_key, lc_val in sorted(per_seat_looks.items()):
            if isinstance(lc_val, bool) or not isinstance(lc_val, int):
                quality_reasons.append(
                    f"seat_{s_key}_insufficient_looks={lc_val!r}<{effective_min_looks}"
                )
            elif lc_val < effective_min_looks:
                quality_reasons.append(
                    f"seat_{s_key}_insufficient_looks={lc_val}<{effective_min_looks}"
                )
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_looks:
                quality_reasons.append(f"missing_seat_{exp_s}_looks")
    elif require_per_seat_metrics:
        quality_reasons.append("missing_per_seat_looks")

    per_seat_p95 = merged.get("per_seat_p95")
    if isinstance(per_seat_p95, Mapping) and per_seat_p95:
        for s_key, p_val in sorted(per_seat_p95.items()):
            if p_val is None:
                quality_reasons.append(f"seat_{s_key}_missing_p95")
            elif (
                isinstance(p_val, bool)
                or not isinstance(p_val, (int, float))
                or not math.isfinite(float(p_val))
                or float(p_val) <= 0.0
            ):
                quality_reasons.append(f"seat_{s_key}_invalid_p95={p_val!r}")
            elif float(p_val) > float(max_p95_ticks):
                quality_reasons.append(
                    f"seat_{s_key}_p95={float(p_val):.1f}>{float(max_p95_ticks):.1f}"
                )
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_p95:
                quality_reasons.append(f"missing_seat_{exp_s}_p95")
    elif require_per_seat_metrics:
        quality_reasons.append("missing_per_seat_p95")

    per_seat_max_gap = merged.get("per_seat_max_gap")
    if isinstance(per_seat_max_gap, Mapping) and per_seat_max_gap:
        for s_key, g_val in sorted(per_seat_max_gap.items()):
            if g_val is None:
                quality_reasons.append(f"seat_{s_key}_missing_max_gap")
            elif (
                isinstance(g_val, bool)
                or not isinstance(g_val, (int, float))
                or not math.isfinite(float(g_val))
                or float(g_val) < 0.0
            ):
                quality_reasons.append(f"seat_{s_key}_invalid_max_gap={g_val!r}")
            elif max_look_gap_ticks is not None and float(g_val) > float(max_look_gap_ticks):
                quality_reasons.append(
                    f"seat_{s_key}_max_gap={float(g_val):.1f}>{float(max_look_gap_ticks):.1f}"
                )
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_max_gap:
                quality_reasons.append(f"missing_seat_{exp_s}_max_gap")
    elif require_per_seat_metrics:
        quality_reasons.append("missing_per_seat_max_gap")

    if max_look_gap_ticks is not None:
        if "max_look_gap_ticks" in merged:
            raw_gap = merged["max_look_gap_ticks"]
            if raw_gap is None:
                quality_reasons.append("missing_max_look_gap")
            elif (
                isinstance(raw_gap, bool)
                or not isinstance(raw_gap, (int, float))
                or not math.isfinite(float(raw_gap))
                or float(raw_gap) < 0.0
            ):
                quality_reasons.append(f"invalid_max_look_gap={raw_gap!r}")
            elif float(raw_gap) > float(max_look_gap_ticks):
                quality_reasons.append(
                    f"max_look_gap_ticks={float(raw_gap):.1f}>{float(max_look_gap_ticks):.1f}"
                )
        elif require_per_seat_metrics:
            quality_reasons.append("missing_max_look_gap")

    if max_blind_share is not None:
        if "max_blind_share" in merged:
            raw_bs = merged["max_blind_share"]
            if raw_bs is None:
                quality_reasons.append("missing_blind_share")
            elif (
                isinstance(raw_bs, bool)
                or not isinstance(raw_bs, (int, float))
                or not math.isfinite(float(raw_bs))
                or float(raw_bs) < 0.0
            ):
                quality_reasons.append(f"invalid_blind_share={raw_bs!r}")
            elif float(raw_bs) > float(max_blind_share):
                quality_reasons.append(
                    f"blind_share={float(raw_bs):.3f}>{float(max_blind_share):.3f}"
                )
        elif require_per_seat_metrics:
            quality_reasons.append("missing_blind_share")

    all_reasons = tuple(dict.fromkeys([*corrupted_reasons, *quality_reasons]))
    if corrupted_reasons:
        return OutcomeEligibilityResult(
            match_id=outcome.match_id,
            parent_block_id=pid,
            eligible=False,
            reasons=all_reasons,
            category="corrupted",
        )
    if quality_reasons:
        return OutcomeEligibilityResult(
            match_id=outcome.match_id,
            parent_block_id=pid,
            eligible=False,
            reasons=all_reasons,
            category="quality",
        )
    return OutcomeEligibilityResult(
        match_id=outcome.match_id,
        parent_block_id=pid,
        eligible=True,
        reasons=(),
        category="ok",
    )


def validate_competitive_panel(
    outcomes: Sequence[MatchOutcome],
    *,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
    quality_by_match_id: Mapping[str, Mapping[str, Any]] | None = None,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    max_look_gap_ticks: float | None = DEFAULT_MAX_LOOK_GAP_TICKS,
    max_blind_share: float | None = DEFAULT_MAX_BLIND_SHARE,
    min_looks: int | None = None,
    require_quality_metrics: bool = True,
    require_controller_evidence: bool = True,
    require_per_seat_metrics: bool = False,
    require_single_revision: bool = True,
    split_filter: str | None = None,
) -> PanelEligibilityResult:
    """Authoritative panel-level competitive eligibility validator (Astra P0 #2).

    Validates EVERY outcome via `validate_competitive_outcome_eligibility`, enforces:
    - zero duplicate `match_id`s,
    - unique, non-stale `attempt_uid`s and non-replayed artifact/observation digests,
    - single clean code revision across the panel (rejecting mixed or dirty revisions),
    - unconditional parent-block sibling tainting (if ANY sibling fails, the ENTIRE parent
      block is excluded from `eligible_outcomes`).
    """
    filtered = [o for o in outcomes if split_filter is None or o.split == split_filter]
    _exp_by_pid, specs_by_mid, _check_missing = _expected_schedule_index(
        expected_schedule, split_filter=split_filter
    )

    by_mid: dict[str, list[MatchOutcome]] = defaultdict(list)
    for o in filtered:
        by_mid[o.match_id].append(o)
    dup_mids = {mid for mid, grp in by_mid.items() if len(grp) > 1}
    all_panel_mids = set(by_mid.keys())

    # Cross-outcome attempt_uid / digest replay & stale-prefix detection
    att_to_mids: dict[str, set[str]] = defaultdict(set)
    art_to_mids: dict[str, set[str]] = defaultdict(set)
    obs_to_mids: dict[str, set[str]] = defaultdict(set)
    t1_to_mids: dict[str, set[str]] = defaultdict(set)
    revisions_seen: set[str] = set()
    missing_rev_mids: set[str] = set()
    dirty_rev_mids: set[str] = set()

    for o in filtered:
        q_sup = quality_by_match_id.get(o.match_id) if quality_by_match_id else None
        merged = merge_metrics_worst_case(o.metadata, q_sup)
        raw_att = merged.get("attempt_uid") or merged.get("attempt_id")
        if isinstance(raw_att, str) and raw_att.strip():
            att_to_mids[raw_att.strip()].add(o.match_id)
        for key, bucket in (
            ("artifact_digest", art_to_mids),
            ("observation_digest", obs_to_mids),
            ("tick1_observation_digest", t1_to_mids),
        ):
            raw_d = merged.get(key)
            if isinstance(raw_d, str) and raw_d.strip():
                bucket[raw_d.strip()].add(o.match_id)
        rev, is_dirty = _extract_outcome_revision(merged)
        if is_dirty:
            dirty_rev_mids.add(o.match_id)
        if rev is not None:
            revisions_seen.add(rev)
        else:
            missing_rev_mids.add(o.match_id)

    dup_att_mids = {mid for mids in att_to_mids.values() if len(mids) > 1 for mid in mids}
    dup_dig_mids = {
        mid
        for bucket in (art_to_mids, obs_to_mids, t1_to_mids)
        for mids in bucket.values()
        if len(mids) > 1
        for mid in mids
    }

    mixed_revisions = require_single_revision and len(revisions_seen) > 1
    missing_revisions = require_single_revision and bool(missing_rev_mids)
    inconsistent_revisions = (
        require_single_revision and len(revisions_seen) >= 1 and bool(missing_rev_mids)
    )
    dirty_revisions = require_single_revision and bool(dirty_rev_mids)

    outcome_results: dict[str, OutcomeEligibilityResult] = {}
    rejected_by_match_id: dict[str, tuple[str, ...]] = {}
    crash_tainted_pids: set[str] = set()
    corrupted_tainted_pids: set[str] = set()

    provenance_ok = len(filtered) > 0
    freeze_learning_ok = len(filtered) > 0
    verification_ok = len(filtered) > 0
    quality_ok = len(filtered) > 0
    attempt_uniqueness_ok = len(dup_att_mids) == 0
    no_duplicate_match_ids_ok = len(dup_mids) == 0

    for o in filtered:
        spec = specs_by_mid.get(o.match_id) if specs_by_mid else None
        q_sup = quality_by_match_id.get(o.match_id) if quality_by_match_id else None
        res = validate_competitive_outcome_eligibility(
            o,
            expected_spec=spec,
            quality_metrics=q_sup,
            max_p95_ticks=max_p95_ticks,
            max_look_gap_ticks=max_look_gap_ticks,
            max_blind_share=max_blind_share,
            min_looks=min_looks,
            require_quality_metrics=require_quality_metrics,
            require_controller_evidence=require_controller_evidence,
            require_per_seat_metrics=require_per_seat_metrics,
            require_revision_provenance=require_single_revision,
        )
        extra_reasons: list[str] = list(res.reasons)
        category = res.category

        if o.match_id in dup_mids:
            extra_reasons.append("duplicate_match_id")
            category = "corrupted"
        if o.match_id in dup_att_mids:
            extra_reasons.append("duplicate_attempt_uid")
            category = "corrupted"
        if o.match_id in dup_dig_mids:
            extra_reasons.append("replayed_artifact_or_observation_digest")
            category = "corrupted"

        # Detect stale attempt_uid referencing a different match_id in the same panel
        raw_att = o.metadata.get("attempt_uid") or o.metadata.get("attempt_id")
        if isinstance(raw_att, str) and raw_att.strip():
            att_s = raw_att.strip()
            if ":" in att_s and o.match_id not in att_s:
                prefix = att_s.rsplit(":", 1)[0]
                if prefix in all_panel_mids and prefix != o.match_id:
                    extra_reasons.append(f"stale_attempt_uid_for_other_match:{prefix}")
                    attempt_uniqueness_ok = False
                    category = "corrupted"

        if o.match_id in dirty_rev_mids and require_single_revision:
            extra_reasons.append("dirty_code_revision")
            category = "corrupted"
        if mixed_revisions:
            extra_reasons.append("mixed_code_revisions")
            category = "corrupted"
        if missing_revisions and o.match_id in missing_rev_mids:
            extra_reasons.append("missing_code_revision")
            if inconsistent_revisions:
                extra_reasons.append("inconsistent_missing_code_revision")
            category = "corrupted"

        dedup_reasons = tuple(dict.fromkeys(extra_reasons))
        eligible = (category == "ok") and not dedup_reasons
        final_res = OutcomeEligibilityResult(
            match_id=o.match_id,
            parent_block_id=o.effective_parent_block_id,
            eligible=eligible,
            reasons=dedup_reasons,
            category=category,
        )
        outcome_results[o.match_id] = final_res

        if not eligible:
            rejected_by_match_id[o.match_id] = dedup_reasons
            if category == "crash":
                crash_tainted_pids.add(o.effective_parent_block_id)
            else:
                corrupted_tainted_pids.add(o.effective_parent_block_id)

            for r in dedup_reasons:
                if "simulated" in r or "non_live_provenance" in r:
                    provenance_ok = False
                if "freeze_learning" in r:
                    freeze_learning_ok = False
                if (
                    "verification" in r
                    or "provenance_audit" in r
                    or "tick1" in r
                    or "unverified" in r
                    or "ausgleich" in r
                    or "missing_observation_evidence" in r
                ):
                    verification_ok = False
                if "attempt_uid" in r or "attempt_id" in r:
                    attempt_uniqueness_ok = False
                if (
                    r.startswith(("ai_errors", "ucp_errors", "halt_count", "missing_ai_errors"))
                    or r.startswith(("missing_ucp_errors", "missing_halt_count", "invalid_ai_"))
                    or r.startswith(("invalid_ucp_", "invalid_halt_", "controller_", "seat_"))
                    or r.startswith(("ai_not_entered", "missing_p95", "invalid_p95", "p95_"))
                    or r.startswith(("missing_look", "insufficient_looks", "max_look_gap"))
                    or r.startswith(("blind_share", "missing_blind", "missing_per_seat"))
                ):
                    quality_ok = False

    # A parent block tainted by BOTH crash and corruption counts as corrupted!
    crash_only_pids = frozenset(crash_tainted_pids - corrupted_tainted_pids)
    corrupted_pids = frozenset(corrupted_tainted_pids)
    all_tainted_pids = crash_only_pids | corrupted_pids

    # Exclude ALL outcomes belonging to ANY tainted parent block (sibling tainting!)
    eligible_outcomes = tuple(
        o
        for o in filtered
        if o.effective_parent_block_id not in all_tainted_pids and o.match_id not in dup_mids
    )

    revision_consistency_ok = (
        True
        if not require_single_revision
        else (
            bool(filtered)
            and not mixed_revisions
            and not missing_revisions
            and not dirty_revisions
            and len(revisions_seen) == 1
        )
    )

    panel_reasons: list[str] = []
    if not filtered:
        panel_reasons.append("empty_competitive_panel")
    if not provenance_ok:
        panel_reasons.append("live_provenance_validation_failed")
    if not freeze_learning_ok:
        panel_reasons.append("freeze_learning_must_be_true")
    if not verification_ok:
        panel_reasons.append("verification_metadata_failed_or_missing")
    if not quality_ok:
        panel_reasons.append("quality_or_controller_gate_failed")
    if not no_duplicate_match_ids_ok:
        panel_reasons.append(f"duplicate_match_ids:{sorted(dup_mids)[:5]}")
    if not attempt_uniqueness_ok:
        panel_reasons.append("missing_stale_or_duplicate_attempt_uid")
    if mixed_revisions:
        panel_reasons.append(f"mixed_code_revisions:{sorted(revisions_seen)}")
    if missing_revisions:
        panel_reasons.append(f"missing_code_revision:{len(missing_rev_mids)}")
    if inconsistent_revisions:
        panel_reasons.append("inconsistent_missing_code_revision")
    if dirty_revisions:
        panel_reasons.append("dirty_code_revision_rejected")
    if corrupted_pids:
        panel_reasons.append(f"corrupted_or_ineligible_parent_blocks:{len(corrupted_pids)}")

    panel_ok = (
        bool(filtered)
        and provenance_ok
        and freeze_learning_ok
        and verification_ok
        and quality_ok
        and revision_consistency_ok
        and attempt_uniqueness_ok
        and no_duplicate_match_ids_ok
        and not corrupted_pids
    )

    return PanelEligibilityResult(
        ok=panel_ok,
        eligible_outcomes=eligible_outcomes,
        outcome_results=outcome_results,
        rejected_by_match_id=rejected_by_match_id,
        tainted_parent_block_ids=all_tainted_pids,
        crash_tainted_parent_block_ids=crash_only_pids,
        corrupted_tainted_parent_block_ids=corrupted_pids,
        rejection_reasons=tuple(dict.fromkeys(panel_reasons)),
        provenance_ok=provenance_ok,
        freeze_learning_ok=freeze_learning_ok,
        verification_ok=verification_ok,
        quality_ok=quality_ok,
        revision_consistency_ok=revision_consistency_ok,
        attempt_uniqueness_ok=attempt_uniqueness_ok,
        no_duplicate_match_ids_ok=no_duplicate_match_ids_ok,
        observed_revisions=tuple(sorted(revisions_seen)),
    )


def _expected_schedule_index(
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None,
    *,
    mode_filter: str | None = None,
    split_filter: str | None = None,
) -> tuple[dict[str, frozenset[str]] | None, dict[str, Any] | None, bool]:
    """Index scheduled parent blocks and `MatchSpec`s respecting optional `mode_filter`/`split_filter`.

    Returns `(expected_by_parent, specs_by_mid, check_missing_parents)`.
    """
    if expected_schedule is None:
        return None, None, False
    if isinstance(expected_schedule, Mapping):
        by_pid = {
            str(pid): frozenset(str(mid) for mid in mids) for pid, mids in expected_schedule.items()
        }
        return by_pid, None, (mode_filter is None)
    grouped: dict[str, set[str]] = defaultdict(set)
    specs_by_mid: dict[str, Any] = {}
    for item in expected_schedule:
        item_mode = getattr(item, "mode", None)
        item_split = getattr(item, "split", None)
        if mode_filter is not None and item_mode is not None and str(item_mode) != mode_filter:
            continue
        if split_filter is not None and item_split is not None and str(item_split) != split_filter:
            continue
        pid = getattr(item, "effective_parent_block_id", None)
        if not pid:
            pid = getattr(item, "parent_block_id", "") or getattr(item, "block_id", "")
        mid = str(item.match_id)
        grouped[str(pid)].add(mid)
        if hasattr(item, "seats"):
            specs_by_mid[mid] = item
    return (
        {pid: frozenset(mids) for pid, mids in grouped.items()},
        specs_by_mid if specs_by_mid else None,
        True,
    )


def _parent_block_contents_valid(
    mode: str,
    items: Sequence[MatchOutcome],
    subblocks: Mapping[str, Sequence[MatchOutcome]],
    *,
    require_mirrored_2v2: bool,
    require_three_order_ffa4: bool,
) -> bool:
    """Verify internal fairness & content consistency within one parent block.

    Enforces:
    - Uniform `(mode, balance, start_gold, map_name)` across all outcomes in the parent block.
    - Uniform distinct participant roster across every game in the parent block.
    - 1v1: paired corner swap (`g0.teams == (g1.teams[1], g1.teams[0])`) per 2-game subblock.
    - 2v2 (`require_mirrored_2v2=True`): 2-game side swaps per subblock AND balanced 4-corner
      occupancy across all 4 players (each player occupies every corner `{0, 1, 2, 3}` equally,
      rejecting unmirrored duplicate seatings, pinned corners, and swapped-out participants).
    - FFA4 (`require_three_order_ffa4=True`): 4-game Latin-square corner balance per subblock
      AND 3 distinct cyclic opposite-corner pairings across the 3 subblocks (rejecting repeated
      order 0).
    """
    if not items:
        return False
    first = items[0]
    ref_cell = (first.mode, first.balance, int(first.start_gold), first.map_name)
    for o in items[1:]:
        if (o.mode, o.balance, int(o.start_gold), o.map_name) != ref_cell:
            return False

    if mode == "1v1":
        # Each 2-game subblock must be a valid paired corner swap of 2 distinct agents.
        # Multiple 1v1 subblocks may share one `parent_block_id` for matched-panel shared-seed
        # comparisons (e.g. Cand vs Wolf paired with Inc vs Wolf on the same seed).
        for sub_items in subblocks.values():
            if len(sub_items) != 2:
                return False
            g0, g1 = sub_items[0].teams, sub_items[1].teams
            if (
                len(g0) != 2
                or len(g1) != 2
                or len(g0[0]) != 1
                or len(g0[1]) != 1
                or g0[0][0] == g0[1][0]
                or g0 != (g1[1], g1[0])
            ):
                return False
        return True

    ref_roster: frozenset[str] | None = None
    for o in items:
        flat = [a for t in o.teams for a in t]
        roster = frozenset(flat)
        if len(flat) != len(roster):
            return False
        if ref_roster is None:
            ref_roster = roster
        elif roster != ref_roster:
            return False
    assert ref_roster is not None

    if mode == "2v2":
        if len(ref_roster) != 4:
            return False
        for o in items:
            if len(o.teams) != 2 or len(o.teams[0]) != 2 or len(o.teams[1]) != 2:
                return False
        for sub_items in subblocks.values():
            if len(sub_items) != 2:
                return False
            g0, g1 = sub_items[0].teams, sub_items[1].teams
            if g0 != (g1[1], g1[0]):
                return False
        if require_mirrored_2v2:
            expected_per_corner = len(items) // 4
            corner_counts: dict[str, list[int]] = {a: [0, 0, 0, 0] for a in ref_roster}
            for o in items:
                corners = (o.teams[0][0], o.teams[0][1], o.teams[1][0], o.teams[1][1])
                for c_idx, agent in enumerate(corners):
                    corner_counts[agent][c_idx] += 1
            for counts in corner_counts.values():
                if any(cnt != expected_per_corner for cnt in counts):
                    return False
        return True

    if mode == "ffa4":
        if len(ref_roster) != 4:
            return False
        for o in items:
            if len(o.teams) != 4 or any(len(t) != 1 for t in o.teams):
                return False
        anchor = min(ref_roster)
        opposite_counts: dict[str, int] = defaultdict(int)
        for sub_items in subblocks.values():
            if len(sub_items) != 4:
                return False
            sub_corner_counts: dict[str, list[int]] = {a: [0, 0, 0, 0] for a in ref_roster}
            sub_cyclic_orders: set[tuple[str, str, str, str]] = set()
            for o in sub_items:
                corners = (o.teams[0][0], o.teams[1][0], o.teams[2][0], o.teams[3][0])
                for c_idx, agent in enumerate(corners):
                    sub_corner_counts[agent][c_idx] += 1
                a_pos = corners.index(anchor)
                canonical = tuple(corners[(a_pos + k) % 4] for k in range(4))
                sub_cyclic_orders.add(canonical)
            if any(cnt != 1 for counts in sub_corner_counts.values() for cnt in counts):
                return False
            if len(sub_cyclic_orders) != 1:
                return False
            canon = next(iter(sub_cyclic_orders))
            opposite_counts[canon[2]] += 1
        if require_three_order_ffa4:
            expected_per_opp = len(subblocks) // 3
            other_three = ref_roster - {anchor}
            if set(opposite_counts.keys()) != other_three:
                return False
            if any(opposite_counts[opp] != expected_per_opp for opp in other_three):
                return False
        return True

    return True


def filter_complete_parent_blocks_detailed(
    outcomes: Sequence[MatchOutcome],
    *,
    mode_filter: str | None = None,
    split_filter: str | None = None,
    require_complete_blocks: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> tuple[dict[str, list[MatchOutcome]], int, int]:
    """Group outcomes by `effective_parent_block_id`, returning `(complete, crash_excluded, corrupted)`.

    Separates genuine runtime crash/hang/invalid parent exclusions (`crash_excluded`) from
    structural/schedule/seating/truncation/duplicate/missing-parent integrity failures (`corrupted`).
    """
    expected_by_parent, specs_by_mid, check_missing_parents = _expected_schedule_index(
        expected_schedule,
        mode_filter=mode_filter,
        split_filter=split_filter,
    )

    # Scan duplicate match_ids and mixed-mode parent blocks BEFORE `mode_filter` so
    # per-mode filtering can never unmask a duplicate- or mixed-mode-tainted parent block.
    all_by_mid: dict[str, list[MatchOutcome]] = defaultdict(list)
    modes_by_parent: dict[str, set[str]] = defaultdict(set)
    for o in outcomes:
        if split_filter is not None and o.split != split_filter:
            continue
        all_by_mid[o.match_id].append(o)
        modes_by_parent[o.effective_parent_block_id].add(o.mode)

    tainted_pids: set[str] = {pid for pid, mset in modes_by_parent.items() if len(mset) != 1}
    for group in all_by_mid.values():
        if len(group) > 1:
            for dup_o in group:
                tainted_pids.add(dup_o.effective_parent_block_id)

    by_mid: dict[str, list[MatchOutcome]] = defaultdict(list)
    for o in outcomes:
        if mode_filter is not None and o.mode != mode_filter:
            continue
        if split_filter is not None and o.split != split_filter:
            continue
        by_mid[o.match_id].append(o)

    by_parent: dict[str, list[MatchOutcome]] = defaultdict(list)
    for group in by_mid.values():
        if len(group) > 1:
            for dup_o in group:
                tainted_pids.add(dup_o.effective_parent_block_id)
            continue
        o = group[0]
        by_parent[o.effective_parent_block_id].append(o)

    # Reject identical replayed Tick-1 + terminal artifacts (`artifact_digest`,
    # `observation_digest`, or `attempt_uid`) reused across distinct `match_id`s
    # in the same panel (e.g. replayed reversed 1v1 legs or `elimination_ticks=None` vs `{}`).
    by_artifact_digest: dict[str, list[MatchOutcome]] = defaultdict(list)
    by_observation_digest: dict[str, list[MatchOutcome]] = defaultdict(list)
    by_attempt_uid: dict[str, list[MatchOutcome]] = defaultdict(list)
    for items in by_parent.values():
        for o in items:
            raw_dig = o.metadata.get("artifact_digest")
            if isinstance(raw_dig, str) and raw_dig.strip():
                by_artifact_digest[raw_dig.strip()].append(o)
            raw_obs = o.metadata.get("observation_digest")
            if isinstance(raw_obs, str) and raw_obs.strip():
                by_observation_digest[raw_obs.strip()].append(o)
            raw_att = o.metadata.get("attempt_uid")
            if isinstance(raw_att, str) and raw_att.strip():
                by_attempt_uid[raw_att.strip()].append(o)
    for dup_group in (
        *by_artifact_digest.values(),
        *by_observation_digest.values(),
        *by_attempt_uid.values(),
    ):
        if len({o.match_id for o in dup_group}) > 1:
            for dup_o in dup_group:
                tainted_pids.add(dup_o.effective_parent_block_id)

    complete: dict[str, list[MatchOutcome]] = {}
    crash_excluded = 0
    corrupted = len(tainted_pids - set(by_parent))
    if expected_by_parent is not None and check_missing_parents:
        missing_expected_pids = set(expected_by_parent) - set(by_parent) - tainted_pids
        corrupted += len(missing_expected_pids)

    for pid, items in by_parent.items():
        if pid in tainted_pids:
            corrupted += 1
            continue
        if not items:
            corrupted += 1
            continue

        modes = {o.mode for o in items}
        if len(modes) != 1:
            corrupted += 1
            continue
        mode = next(iter(modes))

        if expected_by_parent is not None:
            exp_ids = expected_by_parent.get(pid)
            if exp_ids is None or frozenset(o.match_id for o in items) != exp_ids:
                corrupted += 1
                continue
            if specs_by_mid is not None:
                if any(
                    o.match_id not in specs_by_mid
                    or not _outcome_matches_spec(o, specs_by_mid[o.match_id])
                    for o in items
                ):
                    corrupted += 1
                    continue

        if require_complete_blocks:
            subblocks: dict[str, list[MatchOutcome]] = defaultdict(list)
            for o in items:
                subblocks[o.block_id].append(o)
            expected_sub = EXPECTED_BLOCK_SIZE.get(mode, 2)
            if any(len(sub_items) != expected_sub for sub_items in subblocks.values()):
                corrupted += 1
                continue
            if mode == "1v1":
                if len(items) < 2 or len(items) % 2 != 0:
                    corrupted += 1
                    continue
            elif mode == "2v2":
                min_parent = 4 if require_mirrored_2v2 else 2
                min_subs = 2 if require_mirrored_2v2 else 1
                if (
                    len(items) < min_parent
                    or len(items) % min_parent != 0
                    or len(subblocks) < min_subs
                ):
                    corrupted += 1
                    continue
            elif mode == "ffa4":
                min_parent = 12 if require_three_order_ffa4 else 4
                min_subs = 3 if require_three_order_ffa4 else 1
                if (
                    len(items) < min_parent
                    or len(items) % min_parent != 0
                    or len(subblocks) < min_subs
                ):
                    corrupted += 1
                    continue
            else:
                if len(items) < 2:
                    corrupted += 1
                    continue

            if not _parent_block_contents_valid(
                mode,
                items,
                subblocks,
                require_mirrored_2v2=require_mirrored_2v2,
                require_three_order_ffa4=require_three_order_ffa4,
            ):
                corrupted += 1
                continue

        # Integrity failures (`status == "invalid"` or unverified metadata) are NEVER tolerated
        # as runtime crashes: they unconditionally increment `corrupted` and fail
        # `schedule_integrity_ok`.
        if any(o.status == "invalid" or o.is_unverified for o in items):
            corrupted += 1
            continue

        if not all(o.is_scoreable for o in items):
            crash_excluded += 1
            continue

        complete[pid] = items
    return complete, crash_excluded, corrupted


def filter_complete_parent_blocks(
    outcomes: Sequence[MatchOutcome],
    *,
    mode_filter: str | None = None,
    split_filter: str | None = None,
    require_complete_blocks: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> tuple[dict[str, list[MatchOutcome]], int]:
    """Group outcomes by `effective_parent_block_id` and exclude tainted/incomplete parent blocks.

    Fail-closed invariants:
    1. Duplicate `match_id`s are detected BEFORE filtering and taint/exclude every parent block
       referenced by any conflicting copy (preventing simulated duplicates from sneaking past).
    2. Any unhealthy outcome (`crash`, `hang`, `invalid`) or mixed mode/cell/map/roster inside
       a parent block excludes the ENTIRE parent block.
    3. When `require_complete_blocks=True`, enforces exact subblock & parent sizes AND mode
       seating fairness (1v1 corner swaps, 2v2 mirrored 4-corner balance, FFA4 3-order Latin
       squares with 3 distinct opposite-corner pairings).
    4. When `expected_schedule` is passed, verifies complete parent-block membership (zero
       missing scheduled parents), exact `match_id` equality, and for `MatchSpec` schedules,
       exact split/mode/balance/start_gold/map/block/seat-team identity.
    """
    complete, crash_excluded, corrupted = filter_complete_parent_blocks_detailed(
        outcomes,
        mode_filter=mode_filter,
        split_filter=split_filter,
        require_complete_blocks=require_complete_blocks,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    return complete, crash_excluded + corrupted


@dataclass(frozen=True)
class BalancedSliceFitness:
    """Equal-weighted `(balance, start_gold, mode)` fitness with explicit cell-coverage check."""

    agent_id: str
    fitness: float
    vanilla_mean: float
    ascension_mean: float
    min_slice_score: float
    cell_scores: Mapping[tuple[str, int, str], float]
    cell_block_counts: Mapping[tuple[str, int, str], int]
    cell_match_counts: Mapping[tuple[str, int, str], int]
    mode_means: Mapping[str, float]
    missing_cells: tuple[tuple[str, int, str], ...]
    underexposed_cells: tuple[tuple[str, int, str], ...]
    coverage_ok: bool
    min_blocks_per_cell: int


def _balanced_slice_fitness_from_parent_blocks(
    parent_blocks: Mapping[str, Sequence[MatchOutcome]],
    agent_id: str,
    *,
    required_cells: Sequence[tuple[str, int, str]] | None = None,
    min_blocks_per_cell: int = 1,
    block_multipliers: Mapping[str, int] | None = None,
) -> BalancedSliceFitness:
    req_cells = tuple(
        (str(b), int(g), str(m))
        for b, g, m in (DEFAULT_24_SLICE_CELLS if required_cells is None else required_cells)
    )
    cell_block_weighted_sum: dict[tuple[str, int, str], float] = defaultdict(float)
    cell_block_weight_total: dict[tuple[str, int, str], int] = defaultdict(int)
    cell_match_counts: dict[tuple[str, int, str], int] = defaultdict(int)

    for pid, items in parent_blocks.items():
        mult = 1 if block_multipliers is None else int(block_multipliers.get(pid, 0))
        if mult <= 0:
            continue
        # Within one parent block, aggregate per (balance, start_gold, mode) cell first so
        # a 12-game FFA4 parent block counts as 1 block, never 6x a 2-game 1v1 pair!
        per_cell_scores: dict[tuple[str, int, str], list[float]] = defaultdict(list)
        for o in items:
            sc = _agent_outcome_score(o, agent_id)
            if sc is None:
                continue
            per_cell_scores[(o.balance, int(o.start_gold), o.mode)].append(sc)
        for cell, scores in per_cell_scores.items():
            block_mean = sum(scores) / float(len(scores))
            cell_block_weighted_sum[cell] += block_mean * mult
            cell_block_weight_total[cell] += mult
            cell_match_counts[cell] += len(scores) * mult

    cell_scores: dict[tuple[str, int, str], float] = {
        cell: cell_block_weighted_sum[cell] / float(cell_block_weight_total[cell])
        for cell in sorted(cell_block_weight_total)
        if cell_block_weight_total[cell] > 0
    }
    missing_cells = tuple(c for c in req_cells if c not in cell_scores)
    underexposed_cells = tuple(
        c for c in req_cells if cell_block_weight_total.get(c, 0) < max(1, int(min_blocks_per_cell))
    )
    coverage_ok = (len(missing_cells) == 0) and (len(underexposed_cells) == 0)

    # Equal-weight every observed cell within each balance & mode!
    # Missing cells are NEVER silently ignored as automatic success.
    req_set = set(req_cells)
    active_cells = [c for c in req_cells if c in cell_scores] if req_cells else sorted(cell_scores)
    if not req_cells:
        extra_cells = active_cells
    else:
        extra_cells = [c for c in sorted(cell_scores) if c not in req_set]
    eval_cells = active_cells if active_cells else extra_cells

    v_vals = [cell_scores[c] for c in eval_cells if c[0] == "vanilla"]
    a_vals = [cell_scores[c] for c in eval_cells if c[0] == "ascension"]
    v_mean = (sum(v_vals) / float(len(v_vals))) if v_vals else 0.0
    a_mean = (sum(a_vals) / float(len(a_vals))) if a_vals else 0.0

    mode_means: dict[str, float] = {}
    for mode in sorted({c[2] for c in eval_cells}):
        m_vals = [cell_scores[c] for c in eval_cells if c[2] == mode]
        if m_vals:
            mode_means[mode] = round(sum(m_vals) / float(len(m_vals)), 6)

    if missing_cells:
        # Missing required cells denote insufficient evidence, never automatic success.
        min_slice = 0.0
        slice_list = [0.0, *(cell_scores[c] for c in eval_cells)]
    elif eval_cells:
        min_slice = min(cell_scores[c] for c in eval_cells)
        slice_list = [cell_scores[c] for c in eval_cells]
    else:
        min_slice = 0.0
        slice_list = [0.0]

    fit = balance_agnostic_fitness(v_mean, a_mean, slice_list)
    return BalancedSliceFitness(
        agent_id=agent_id,
        fitness=round(fit, 6),
        vanilla_mean=round(v_mean, 6),
        ascension_mean=round(a_mean, 6),
        min_slice_score=round(min_slice, 6),
        cell_scores={c: round(v, 6) for c, v in cell_scores.items()},
        cell_block_counts=dict(cell_block_weight_total),
        cell_match_counts=dict(cell_match_counts),
        mode_means=mode_means,
        missing_cells=missing_cells,
        underexposed_cells=underexposed_cells,
        coverage_ok=coverage_ok,
        min_blocks_per_cell=max(1, int(min_blocks_per_cell)),
    )


def compute_balanced_slice_fitness(
    outcomes: Sequence[MatchOutcome],
    agent_id: str,
    *,
    required_cells: Sequence[tuple[str, int, str]] | None = None,
    min_blocks_per_cell: int = 1,
    require_complete_blocks: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> BalancedSliceFitness:
    """Compute equal-weighted `(balance, start_gold, mode)` slice fitness.

    Averages outcomes within each complete parent block first, then equal-weights all
    `(balance, start_gold, mode)` cells so 4- or 12-game FFA blocks NEVER outweigh
    2-game 1v1 pairs. Any missing or underexposed required cell sets `coverage_ok=False`
    and `min_slice_score=0.0` (insufficient evidence, never automatic success).
    """
    parent_blocks, _excluded = filter_complete_parent_blocks(
        outcomes,
        require_complete_blocks=require_complete_blocks,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    return _balanced_slice_fitness_from_parent_blocks(
        parent_blocks,
        agent_id,
        required_cells=required_cells,
        min_blocks_per_cell=min_blocks_per_cell,
    )


@dataclass(frozen=True)
class PairedDifferenceCI:
    """Paired parent-block bootstrap one-sided 95% lower bounds directly on `candidate - incumbent`."""

    candidate_id: str
    incumbent_id: str
    n_parent_blocks: int
    n_resamples: int
    delta_score_point: float
    delta_score_low_95: float
    delta_score_high_95: float
    delta_rating_point: float
    delta_rating_low_95: float
    delta_rating_high_95: float
    delta_fitness_point: float
    delta_fitness_low_95: float
    delta_fitness_high_95: float
    mode_delta_score_point: Mapping[str, float]
    mode_delta_score_low_95: Mapping[str, float]
    excluded_blocks: int


def paired_difference_bootstrap_ci(
    outcomes: Sequence[MatchOutcome],
    candidate_id: str,
    incumbent_id: str,
    *,
    n_resamples: int = 400,
    seed: int = 0,
    scale: float = 400.0,
    l2_reg: float = DEFAULT_PL_L2_REG,
    mode_filter: str | None = None,
    required_cells: Sequence[tuple[str, int, str]] | None = None,
    require_complete_blocks: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> PairedDifferenceCI:
    """Bootstrap whole complete matched parent blocks and compute one-sided 95% lower bounds
    directly on `Δscore`, `Δrating`, and `ΔF` (candidate minus incumbent).

    Preserves seat, teammate, map, and shared-seed correlation inside each parent block
    and refits Plackett-Luce ratings on every resample instead of comparing one player's
    lower bound against the other's point estimate.
    """
    parent_blocks, excluded_blocks = filter_complete_parent_blocks(
        outcomes,
        mode_filter=mode_filter,
        require_complete_blocks=require_complete_blocks,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )

    # Identify complete parent blocks containing BOTH candidate_id and incumbent_id
    # (either head-to-head or matched against common opponents under the same parent_block_id).
    matched_pids: list[str] = []
    block_cand_score: dict[str, float] = {}
    block_inc_score: dict[str, float] = {}
    block_mode: dict[str, str] = {}
    block_stratum_fine: dict[str, tuple[str, str, int]] = {}
    block_stratum_coarse: dict[str, tuple[str, str]] = {}

    for pid in sorted(parent_blocks):
        items = parent_blocks[pid]
        c_scores = [s for o in items if (s := _agent_outcome_score(o, candidate_id)) is not None]
        i_scores = [s for o in items if (s := _agent_outcome_score(o, incumbent_id)) is not None]
        if not c_scores or not i_scores:
            continue
        matched_pids.append(pid)
        block_cand_score[pid] = sum(c_scores) / float(len(c_scores))
        block_inc_score[pid] = sum(i_scores) / float(len(i_scores))
        first = items[0]
        block_mode[pid] = first.mode
        block_stratum_fine[pid] = (first.mode, first.balance, int(first.start_gold))
        block_stratum_coarse[pid] = (first.mode, first.balance)

    n_matched = len(matched_pids)
    if n_matched == 0:
        return PairedDifferenceCI(
            candidate_id=candidate_id,
            incumbent_id=incumbent_id,
            n_parent_blocks=0,
            n_resamples=n_resamples,
            delta_score_point=0.0,
            delta_score_low_95=-1.0,
            delta_score_high_95=1.0,
            delta_rating_point=0.0,
            delta_rating_low_95=-400.0,
            delta_rating_high_95=400.0,
            delta_fitness_point=0.0,
            delta_fitness_low_95=-1.0,
            delta_fitness_high_95=1.0,
            mode_delta_score_point={},
            mode_delta_score_low_95={},
            excluded_blocks=excluded_blocks,
        )

    matched_blocks_map = {pid: parent_blocks[pid] for pid in matched_pids}
    all_pids = sorted(parent_blocks)
    all_valid = [o for pid in all_pids for o in parent_blocks[pid]]
    agents = sorted({a for o in all_valid for team in o.teams for a in team})
    idx_of = {a: i for i, a in enumerate(agents)}
    n_agents = len(agents)
    cand_idx = idx_of[candidate_id]
    inc_idx = idx_of[incumbent_id]
    elo_factor = scale / math.log(10.0)

    # Full-sample exact Hunter MM point estimate for Δrating
    full_agg = _encode_outcome_stages(all_valid, idx_of)
    full_items = [(k[0], k[1], w) for k, w in full_agg.items()]
    point_theta = _solve_pl_theta(n_agents, full_items, l2_reg=l2_reg, max_iter=300, tol=1e-9)
    fisher_diag = _pl_fisher_diag(n_agents, full_items, point_theta, l2_reg)
    delta_rating_point = elo_factor * (point_theta[cand_idx] - point_theta[inc_idx])

    # Equal-weighted point estimates for Δscore (across observed cells) and ΔF
    observed_cells = tuple(
        sorted(
            {
                (o.balance, int(o.start_gold), o.mode)
                for pid in matched_pids
                for o in parent_blocks[pid]
            }
        )
    )
    eval_req_cells = observed_cells if required_cells is None else tuple(required_cells)
    cand_fit_pt = _balanced_slice_fitness_from_parent_blocks(
        matched_blocks_map, candidate_id, required_cells=eval_req_cells
    )
    inc_fit_pt = _balanced_slice_fitness_from_parent_blocks(
        matched_blocks_map, incumbent_id, required_cells=eval_req_cells
    )
    delta_fitness_point = cand_fit_pt.fitness - inc_fit_pt.fitness

    def _equal_weighted_delta_score(
        cand_sf: BalancedSliceFitness,
        inc_sf: BalancedSliceFitness,
        multipliers: Mapping[str, int],
    ) -> tuple[float, dict[str, float]]:
        common_cells = sorted(set(cand_sf.cell_scores) & set(inc_sf.cell_scores))
        if common_cells:
            cell_diffs = [cand_sf.cell_scores[c] - inc_sf.cell_scores[c] for c in common_cells]
            overall_d = sum(cell_diffs) / float(len(cell_diffs))
            by_m: dict[str, list[float]] = defaultdict(list)
            for c in common_cells:
                by_m[c[2]].append(cand_sf.cell_scores[c] - inc_sf.cell_scores[c])
            mode_d = {m: sum(vs) / float(len(vs)) for m, vs in by_m.items()}
            return overall_d, mode_d
        # Fallback if cells differ: weight matched parent blocks directly
        w_sum = 0.0
        w_tot = 0
        by_m_sum: dict[str, float] = defaultdict(float)
        by_m_tot: dict[str, int] = defaultdict(int)
        for pid, mult in multipliers.items():
            if mult <= 0 or pid not in block_cand_score:
                continue
            d = block_cand_score[pid] - block_inc_score[pid]
            w_sum += d * mult
            w_tot += mult
            m = block_mode[pid]
            by_m_sum[m] += d * mult
            by_m_tot[m] += mult
        return (
            w_sum / max(1, w_tot),
            {m: by_m_sum[m] / max(1, by_m_tot[m]) for m in sorted(by_m_tot)},
        )

    unit_mults = {pid: 1 for pid in matched_pids}
    delta_score_point, mode_delta_point = _equal_weighted_delta_score(
        cand_fit_pt, inc_fit_pt, unit_mults
    )

    # Pre-encode PL stages per parent block ONCE
    stages_by_pid: dict[str, list[tuple[tuple[int, ...], tuple[tuple[int, ...], ...], float]]] = {}
    for pid in all_pids:
        b_agg = _encode_outcome_stages(parent_blocks[pid], idx_of)
        stages_by_pid[pid] = [(k[0], k[1], w) for k, w in b_agg.items()]

    # Choose stratification preserving variance (avoid 1-block strata that freeze all resamples!)
    fine_strata: dict[tuple[str, str, int], list[str]] = defaultdict(list)
    coarse_strata: dict[tuple[str, str], list[str]] = defaultdict(list)
    for pid in matched_pids:
        fine_strata[block_stratum_fine[pid]].append(pid)
        coarse_strata[block_stratum_coarse[pid]].append(pid)

    if all(len(v) >= 2 for v in fine_strata.values()):
        strata_groups = [fine_strata[k] for k in sorted(fine_strata)]
    elif all(len(v) >= 2 for v in coarse_strata.values()):
        strata_groups = [coarse_strata[k] for k in sorted(coarse_strata)]
    else:
        strata_groups = [list(matched_pids)]

    # Background non-matched complete blocks (if any, e.g. anchor calibration games)
    bg_pids = [pid for pid in all_pids if pid not in matched_blocks_map]

    rng = random.Random(seed)
    score_samples: list[float] = []
    rating_samples: list[float] = []
    fitness_samples: list[float] = []
    mode_samples: dict[str, list[float]] = {m: [] for m in mode_delta_point}

    for _ in range(max(1, int(n_resamples))):
        mults: dict[str, int] = defaultdict(int)
        for grp in strata_groups:
            g_len = len(grp)
            for _j in range(g_len):
                mults[grp[rng.randrange(g_len)]] += 1
        if bg_pids:
            bg_len = len(bg_pids)
            for _j in range(bg_len):
                mults[bg_pids[rng.randrange(bg_len)]] += 1

        # Refit Plackett-Luce on the resampled parent blocks
        boot_agg: dict[tuple[tuple[int, ...], tuple[tuple[int, ...], ...]], float] = defaultdict(
            float
        )
        for pid, mult in mults.items():
            f_mult = float(mult)
            for win_team, pool, w in stages_by_pid[pid]:
                boot_agg[(win_team, pool)] += w * f_mult
        boot_items = [(k[0], k[1], w) for k, w in boot_agg.items()]
        b_theta = _solve_pl_theta(
            n_agents, boot_items, init_theta=point_theta, l2_reg=l2_reg, max_iter=60, tol=1e-4
        )
        rating_samples.append(elo_factor * (b_theta[cand_idx] - b_theta[inc_idx]))

        # Recompute Δscore and ΔF on the exact same resampled matched parent blocks
        c_sf = _balanced_slice_fitness_from_parent_blocks(
            matched_blocks_map,
            candidate_id,
            required_cells=eval_req_cells,
            block_multipliers=mults,
        )
        i_sf = _balanced_slice_fitness_from_parent_blocks(
            matched_blocks_map,
            incumbent_id,
            required_cells=eval_req_cells,
            block_multipliers=mults,
        )
        fitness_samples.append(c_sf.fitness - i_sf.fitness)
        d_sc, m_sc = _equal_weighted_delta_score(c_sf, i_sf, mults)
        score_samples.append(d_sc)
        for m in mode_samples:
            if m in m_sc:
                mode_samples[m].append(m_sc[m])

    def _one_sided_bounds(
        vals: list[float], point_val: float, fallback_se: float
    ) -> tuple[float, float]:
        sv = sorted(vals)
        lo_i = max(0, int(math.floor(0.05 * (len(sv) - 1))))
        hi_i = min(len(sv) - 1, int(math.ceil(0.95 * (len(sv) - 1))))
        lo_v = sv[lo_i]
        hi_v = sv[hi_i]
        if (hi_v - lo_v) < 1e-6:
            # Degenerate unanimous sample: apply conservative normal/Fisher one-sided floor
            half = 1.645 * fallback_se
            lo_v = point_val - half
            hi_v = point_val + half
        return lo_v, hi_v

    se_score = 0.5 / math.sqrt(max(1, n_matched))
    se_rating = elo_factor * math.sqrt(
        1.0 / max(1e-4, fisher_diag[cand_idx]) + 1.0 / max(1e-4, fisher_diag[inc_idx])
    )
    ds_lo, ds_hi = _one_sided_bounds(score_samples, delta_score_point, se_score)
    dr_lo, dr_hi = _one_sided_bounds(rating_samples, delta_rating_point, se_rating)
    df_lo, df_hi = _one_sided_bounds(fitness_samples, delta_fitness_point, se_score)

    mode_low_95: dict[str, float] = {}
    for m, m_vals in sorted(mode_samples.items()):
        m_blocks = sum(1 for pid in matched_pids if block_mode[pid] == m)
        m_se = 0.5 / math.sqrt(max(1, m_blocks))
        mlo, _mhi = _one_sided_bounds(m_vals or [mode_delta_point[m]], mode_delta_point[m], m_se)
        mode_low_95[m] = round(mlo, 6)

    return PairedDifferenceCI(
        candidate_id=candidate_id,
        incumbent_id=incumbent_id,
        n_parent_blocks=n_matched,
        n_resamples=max(1, int(n_resamples)),
        delta_score_point=round(delta_score_point, 6),
        delta_score_low_95=round(ds_lo, 6),
        delta_score_high_95=round(ds_hi, 6),
        delta_rating_point=round(delta_rating_point, 2),
        delta_rating_low_95=round(dr_lo, 2),
        delta_rating_high_95=round(dr_hi, 2),
        delta_fitness_point=round(delta_fitness_point, 6),
        delta_fitness_low_95=round(df_lo, 6),
        delta_fitness_high_95=round(df_hi, 6),
        mode_delta_score_point={m: round(v, 6) for m, v in sorted(mode_delta_point.items())},
        mode_delta_score_low_95=mode_low_95,
        excluded_blocks=excluded_blocks,
    )
