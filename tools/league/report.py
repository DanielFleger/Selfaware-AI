"""Automated `league_report.md` generator for multi-balance QD league runs.

Emits:
1. Executive Summary & Generation Progression (fitness, H_within, H_cross, surges)
2. Plackett-Luce Leaderboard (anchored at `Wolf-Vanilla = 1500.0`, MLE Elo,
   1,000-resample Paired-Block Bootstrap 95% CI, Online OpenSkill `(mu, sigma)`,
   Wilson 95% WR, Balance-Agnostic Composite Fitness, Per-Balance Floor check)
3. Separate Mode Ratings (`1v1`, `2v2` team outcomes, `4p FFA` placements)
4. Match Health Breakdown (valid completed/draws/stalemates vs tick-caps/hangs/crashes/invalid)
5. Per-Gold (`0k / 2k / 3k / 10k`) & Per-Balance (`Vanilla / Ascension`) X-Ray
6. Bottleneck Alerts
7. Pairwise Personality JSD Matrix (`HARD=0.14`, `SOFT=0.22`)
8. Top-5 Loss Autopsies
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from tools.league.diversity import (
    INTER_JSD_HARD,
    INTER_JSD_SOFT,
    StrategyFingerprint,
    jsd_matrix,
)
from tools.league.ratings import (
    DEFAULT_ANCHOR_AGENT,
    DEFAULT_MIN_BALANCE_FLOOR,
    MatchOutcome,
    MultiModeRatings,
    OutcomeHealthSummary,
    RatingCI,
    balance_agnostic_fitness,
    check_balance_floor,
    filter_complete_blocks,
    filter_complete_parent_blocks_detailed,
    summarize_outcome_health,
    wilson_ci,
)
from tools.league.schedule import BALANCES, GOLD_TIERS


@dataclass(frozen=True)
class GenerationSummary:
    generation: int
    best_fitness: float
    mean_fitness: float
    within_entropy_bits: float
    cross_entropy_bits: float
    surge_personalities: tuple[str, ...]
    stage0_passed: int
    stage0_total: int
    stage1_clones_rejected: int


@dataclass(frozen=True)
class LossAutopsy:
    agent_id: str
    opponent_id: str
    mode: str
    balance: str
    start_gold: int
    map_name: str
    duration_ticks: int
    enemy_dominant_role: str
    diagnosis: str


SIMULATED_MODE_LABEL = "SIMULATED (offline surrogate — NOT live Stronghold Crusader measurements)"
LIVE_MODE_LABEL = "LIVE (Stronghold Crusader match measurements)"


def _eligible_report_outcomes(
    outcomes: Sequence[MatchOutcome],
    *,
    require_complete_blocks: bool = True,
    group_by_parent_block: bool = False,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> tuple[list[MatchOutcome], int]:
    """Select the exact same eligible block population evaluated by `paired_block_bootstrap_ci`."""
    if group_by_parent_block:
        by_block, crash_ex, corr_ex = filter_complete_parent_blocks_detailed(
            outcomes,
            require_complete_blocks=require_complete_blocks,
            require_mirrored_2v2=require_mirrored_2v2,
            require_three_order_ffa4=require_three_order_ffa4,
            expected_schedule=expected_schedule,
        )
        excluded = crash_ex + corr_ex
    else:
        by_block, excluded = filter_complete_blocks(
            outcomes,
            require_complete_blocks=require_complete_blocks,
        )
    eligible = [o for bid in sorted(by_block) for o in by_block[bid]]
    return eligible, excluded


def _agent_win_stats(
    outcomes: Sequence[MatchOutcome],
    *,
    require_complete_blocks: bool = True,
    group_by_parent_block: bool = False,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = {}

    def _bucket(agent: str) -> dict[str, Any]:
        if agent not in stats:
            stats[agent] = {
                "matches": 0,
                "score": 0.0,
                "by_balance": defaultdict(lambda: [0.0, 0]),
                "by_slice": defaultdict(lambda: [0.0, 0]),
            }
        return stats[agent]

    eligible, _excluded = _eligible_report_outcomes(
        outcomes,
        require_complete_blocks=require_complete_blocks,
        group_by_parent_block=group_by_parent_block,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    for o in eligible:
        if not o.is_scoreable:
            continue
        ranks = o.effective_ranks
        k = len(o.teams)
        for team, rk in zip(o.teams, ranks, strict=True):
            # Convert placement to [0, 1] score: 1st = 1.0, last = 0.0, ties averaged
            tied = sum(1 for r in ranks if r == rk)
            worse = sum(1 for r in ranks if r > rk)
            frac = (worse + 0.5 * (tied - 1)) / max(1.0, float(k - 1))
            for agent in team:
                b = _bucket(agent)
                b["matches"] += 1
                b["score"] += frac
                b["by_balance"][o.balance][0] += frac
                b["by_balance"][o.balance][1] += 1
                b["by_slice"][(o.balance, o.start_gold)][0] += frac
                b["by_slice"][(o.balance, o.start_gold)][1] += 1
    return stats


def generate_league_report(
    *,
    outcomes: Sequence[MatchOutcome],
    mle_cis: Mapping[str, RatingCI],
    multi_mode: MultiModeRatings,
    fingerprints: Mapping[str, StrategyFingerprint],
    generations: Sequence[GenerationSummary] = (),
    autopsies: Sequence[LossAutopsy] = (),
    promotion_summary: Mapping[str, Any] | None = None,
    mode_mle_cis: Mapping[str, Mapping[str, RatingCI]] | None = None,
    simulated: bool | None = None,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    min_balance_floor: float = DEFAULT_MIN_BALANCE_FLOOR,
    require_complete_blocks: bool = True,
    group_by_parent_block: bool = False,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
) -> str:
    """Render the complete Markdown `league_report.md` document."""
    health: OutcomeHealthSummary = summarize_outcome_health(outcomes)
    eligible_outcomes, excluded_blocks = _eligible_report_outcomes(
        outcomes,
        require_complete_blocks=require_complete_blocks,
        group_by_parent_block=group_by_parent_block,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    win_stats = _agent_win_stats(
        outcomes,
        require_complete_blocks=require_complete_blocks,
        group_by_parent_block=group_by_parent_block,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    is_simulated = (
        bool(simulated)
        if simulated is not None
        else any(bool(o.metadata.get("simulated")) for o in outcomes)
    )
    mode_banner = SIMULATED_MODE_LABEL if is_simulated else LIVE_MODE_LABEL
    lines: list[str] = []

    lines.append("# Selfaware-AI Multi-Balance League & QD Hillclimber Report\n")
    lines.append(
        f"- **Mode**: {mode_banner}\n"
        f"- **Anchor Rating**: `{anchor_agent} = 1500.0` (Offline MLE Plackett-Luce + Paired-Block Bootstrap 95% CI)\n"
        f"- **Total Matches Recorded**: `{health.total}` (`{health.valid}` valid scoreable incl. "
        f"`{health.draws}` draws, `{health.stalemates}` stalemates, `{health.tick_caps}` tick-cap draws; "
        f"`{len(eligible_outcomes)}` eligible complete-block matches, `{excluded_blocks}` tainted/incomplete blocks excluded; "
        f"`{health.hangs}` hangs; `{health.crashes}` crashes; `{health.invalid}` invalid)\n"
        f"- **Minimum Per-Balance Floor**: `{min_balance_floor:.0%}` on both Vanilla and Ascension\n"
    )

    if promotion_summary:
        lines.append("## Stage 2 Held-Out Promotion Summary\n")
        for key, val in promotion_summary.items():
            lines.append(f"- **{key}**: `{val}`")
        lines.append("")

    # 1. Generation Progression
    if generations:
        lines.append("## Generation Progression\n")
        lines.append(
            "| Gen | Best Fitness | Mean Fitness | H_within (bits) | H_cross (bits) | Stage 0 Pass | Clones Rejected | Mutation Surge |"
        )
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---|")
        for g in generations:
            surges = ", ".join(g.surge_personalities) if g.surge_personalities else "none"
            lines.append(
                f"| {g.generation} | {g.best_fitness:.4f} | {g.mean_fitness:.4f} | "
                f"{g.within_entropy_bits:.4f} | {g.cross_entropy_bits:.4f} | "
                f"{g.stage0_passed}/{g.stage0_total} | {g.stage1_clones_rejected} | {surges} |"
            )
        lines.append("")

    # 2. Plackett-Luce Leaderboard
    lines.append("## Plackett-Luce Leaderboard (Unified)\n")
    lines.append(
        "| Rank | Agent | MLE Elo | 95% Block-Bootstrap CI | OpenSkill (mu / sigma) | WR (Wilson 95%) | Vanilla WR | Ascension WR | Composite Fitness | Balance Floor |"
    )
    lines.append("|---:|---|---:|---|---|---|---:|---:|---:|---|")
    ranked_agents = sorted(
        mle_cis.keys(),
        key=lambda a: (-mle_cis[a].point_elo, a),
    )
    for rank, agent in enumerate(ranked_agents, start=1):
        ci = mle_cis[agent]
        os_r = multi_mode.overall.get(agent)
        st = win_stats.get(agent, {"matches": 0, "score": 0.0, "by_balance": {}, "by_slice": {}})
        n_m = st["matches"]
        wr = st["score"] / n_m if n_m > 0 else 0.0
        w_lo, w_hi = wilson_ci(st["score"], n_m)
        v_s, v_n = st["by_balance"].get("vanilla", [0.0, 0])
        a_s, a_n = st["by_balance"].get("ascension", [0.0, 0])
        v_wr = v_s / v_n if v_n > 0 else 0.0
        a_wr = a_s / a_n if a_n > 0 else 0.0
        slice_wrs = [sc / cnt for sc, cnt in st["by_slice"].values() if cnt > 0]
        comp_fit = balance_agnostic_fitness(v_wr, a_wr, slice_wrs)
        floor_ok, _ = check_balance_floor(v_wr, a_wr, min_floor=min_balance_floor)
        floor_badge = "PASS" if floor_ok else "BELOW_FLOOR"
        lines.append(
            f"| {rank} | `{agent}` | {ci.point_elo:.1f} | "
            f"[{ci.ci_low_95:.1f}, {ci.ci_high_95:.1f}] | "
            f"{os_r.mu:.2f} / {os_r.sigma:.2f} | "
            f"{wr:.1%} [{w_lo:.1%}, {w_hi:.1%}] | "
            f"{v_wr:.1%} | {a_wr:.1%} | {comp_fit:.4f} | {floor_badge} |"
        )
    lines.append("")

    # 3. Separate Mode Ratings (1v1 vs 2v2 Team vs 4p FFA Placements) — OpenSkill + per-mode MLE Elo
    def _fmt_mode_ci(mode_key: str, agent_id: str) -> str:
        if not mode_mle_cis or mode_key not in mode_mle_cis:
            return "n/a"
        c = mode_mle_cis[mode_key].get(agent_id)
        if c is None:
            return "n/a"
        return f"{c.point_elo:.1f} [{c.ci_low_95:.1f}, {c.ci_high_95:.1f}]"

    lines.append("## Mode-Separated Skill Ledgers (1v1 / 2v2 Team / 4p FFA)\n")
    lines.append(
        "| Agent | 1v1 MLE Elo (95% CI) | 2v2 MLE Elo (95% CI) | 4p FFA MLE Elo (95% CI) | "
        "1v1 mu (sigma) | 2v2 Team mu (sigma) | 4p FFA mu (sigma) |"
    )
    lines.append("|---|---|---|---|---:|---:|---:|")
    for agent in ranked_agents:
        r1 = multi_mode.by_mode["1v1"].get(agent)
        r2 = multi_mode.by_mode["2v2"].get(agent)
        r4 = multi_mode.by_mode["ffa4"].get(agent)
        lines.append(
            f"| `{agent}` | {_fmt_mode_ci('1v1', agent)} | {_fmt_mode_ci('2v2', agent)} | "
            f"{_fmt_mode_ci('ffa4', agent)} | "
            f"{r1.mu:.2f} ({r1.sigma:.2f}) | "
            f"{r2.mu:.2f} ({r2.sigma:.2f}) | {r4.mu:.2f} ({r4.sigma:.2f}) |"
        )
    lines.append("")

    # 4. Match Health & Unhealthy Run Audit
    lines.append("## Match Health Audit (Separate from Skill Ratings)\n")
    lines.append("| Category | Count | Share |")
    lines.append("|---|---:|---:|")
    denom = max(1, health.total)
    for label, cnt in (
        ("Completed (valid)", health.completed),
        ("Draw (valid)", health.draws),
        ("Stalemate (valid)", health.stalemates),
        ("Tick-Cap Timeout (scored as draw)", health.tick_caps),
        ("Hang Timeout (excluded)", health.hangs),
        ("Crash (excluded)", health.crashes),
        ("Invalid / Tick-1 Failed (excluded)", health.invalid),
    ):
        lines.append(f"| {label} | {cnt} | {cnt / denom:.1%} |")
    lines.append("")

    # 5. Per-Gold & Per-Balance X-Ray
    lines.append("## Per-Gold & Per-Balance X-Ray\n")
    lines.append("| Agent | Balance | 0k Gold | 2k Gold | 3k Gold | 10k Gold | Min Slice |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    bottlenecks: list[str] = []
    for agent in ranked_agents:
        st = win_stats.get(agent)
        if not st:
            continue
        v_s, v_n = st["by_balance"].get("vanilla", [0.0, 0])
        a_s, a_n = st["by_balance"].get("ascension", [0.0, 0])
        v_wr = v_s / v_n if v_n > 0 else 0.0
        a_wr = a_s / a_n if a_n > 0 else 0.0
        if v_n > 0 and a_n > 0 and abs(v_wr - a_wr) >= 0.15:
            bottlenecks.append(
                f"**Balance Skew (`{agent}`)**: Vanilla={v_wr:.1%} vs Ascension={a_wr:.1%} (gap {abs(v_wr - a_wr):.1%})"
            )
        for bal in BALANCES:
            cells: list[str] = []
            slice_vals: list[float] = []
            for gold in GOLD_TIERS:
                sc, cnt = st["by_slice"].get((bal, gold), [0.0, 0])
                if cnt > 0:
                    val = sc / cnt
                    slice_vals.append(val)
                    cells.append(f"{val:.0%} ({cnt})")
                    if val < min_balance_floor:
                        bottlenecks.append(
                            f"**Weak Slice (`{agent}` / {bal} / {gold}g)**: WR={val:.1%} < {min_balance_floor:.0%} floor"
                        )
                else:
                    cells.append("n/a")
            min_s = f"{min(slice_vals):.0%}" if slice_vals else "n/a"
            lines.append(f"| `{agent}` | {bal} | {' | '.join(cells)} | {min_s} |")
    lines.append("")

    # 6. Bottleneck Alerts
    lines.append("## Bottleneck Alerts\n")
    if health.crashes + health.hangs + health.invalid > 0:
        bottlenecks.insert(
            0,
            f"**Runtime Health**: {health.crashes} crashes, {health.hangs} hangs, {health.invalid} invalid matches excluded from ratings",
        )
    if bottlenecks:
        for alert in bottlenecks[:12]:
            lines.append(f"- {alert}")
    else:
        lines.append("- No balance-skew, floor-breach, or runtime-health alerts detected.")
    lines.append("")

    # 7. Pairwise Personality JSD Matrix
    lines.append("## Pairwise Personality JSD Matrix (bits)\n")
    if fingerprints:
        mat = jsd_matrix(fingerprints)
        names = sorted(fingerprints.keys())
        lines.append("| Personality | " + " | ".join(f"`{n}`" for n in names) + " |")
        lines.append("|---|" + "|".join("---:" for _ in names) + "|")
        for a in names:
            row_cells = []
            for b in names:
                if a == b:
                    row_cells.append("--")
                else:
                    d = mat[a][b].composite
                    flag = "!" if d < INTER_JSD_HARD else ("~" if d < INTER_JSD_SOFT else "")
                    row_cells.append(f"{d:.3f}{flag}")
            lines.append(f"| `{a}` | " + " | ".join(row_cells) + " |")
        lines.append(
            f"\n_Thresholds: `HARD < {INTER_JSD_HARD:.2f}` (`!`), `SOFT < {INTER_JSD_SOFT:.2f}` (`~`)._\n"
        )
    else:
        lines.append("_No strategy fingerprints recorded._\n")

    # 8. Top-5 Loss Autopsies
    lines.append("## Top-5 Loss Autopsies\n")
    top_losses = list(autopsies)[:5]
    if top_losses:
        lines.append(
            "| # | Agent | Opponent | Mode | Balance | Gold | Map | Ticks | Enemy Role | Diagnosis |"
        )
        lines.append("|---:|---|---|---|---|---:|---|---:|---|---|")
        for idx, loss in enumerate(top_losses, start=1):
            lines.append(
                f"| {idx} | `{loss.agent_id}` | `{loss.opponent_id}` | {loss.mode} | "
                f"{loss.balance} | {loss.start_gold} | {loss.map_name} | {loss.duration_ticks} | "
                f"{loss.enemy_dominant_role} | {loss.diagnosis} |"
            )
    else:
        lines.append("_No decisive losses recorded._")
    lines.append("")

    return "\n".join(lines)
