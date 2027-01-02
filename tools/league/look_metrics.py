"""Pure per-seat look metrics and percentile calculations for league telemetry.

Zero I/O, zero subprocess/ctypes dependencies — 100% Python stdlib so live batch runners,
offline evaluators, and tests can compute deterministic look-latency and blindness metrics
directly from per-seat activity tick sequences.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

DEFAULT_MAX_P95_TICKS: float = 150.0


def percentile_p95(values: Sequence[float]) -> float:
    """Exact 95th percentile (nearest-rank) of non-empty values."""
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return ordered[idx]


def compute_per_seat_look_metrics(
    seats: Sequence[int],
    activity_ticks_by_slot: Mapping[int, Sequence[int]],
    *,
    final_tick: int,
    elimination_ticks: Mapping[int, int] | None = None,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
) -> dict[str, Any]:
    """Compute per-seat entry, look count, p95 latency, max gap, and blind share clipped cleanly
    to each seat's terminal or elimination tick (Astra P0 #4)."""
    seat_list = [int(s) for s in seats]
    elim_map = {int(k): int(v) for k, v in (elimination_ticks or {}).items()}
    per_seat_ai_entered: dict[str, bool] = {}
    per_seat_looks: dict[str, int] = {}
    per_seat_p95: dict[str, float | None] = {}
    per_seat_max_gap: dict[str, int | None] = {}
    per_seat_blind_share: dict[str, float] = {}

    for s in seat_list:
        raw_ticks = activity_ticks_by_slot.get(s, ())
        seat_end_tick = max(0, min(int(final_tick), int(elim_map.get(s, final_tick))))
        # Clip cleanly to `1 <= tk <= seat_end_tick` so post-elimination ghost looks never
        # inflate look_count, max_gap, p95, or blind_share, and post-elimination silence never
        # corrupts an eliminated seat's telemetry!
        ticks = sorted(
            {
                int(tk)
                for tk in raw_ticks
                if not isinstance(tk, bool)
                and isinstance(tk, int)
                and 1 <= int(tk) <= seat_end_tick
            }
        )
        entered_s = len(ticks) > 0
        per_seat_ai_entered[str(s)] = entered_s
        per_seat_looks[str(s)] = len(ticks)
        if len(ticks) >= 2:
            gaps_s = [ticks[i] - ticks[i - 1] for i in range(1, len(ticks))]
            per_seat_p95[str(s)] = round(percentile_p95(gaps_s), 1)
            initial_gap_s = max(0, ticks[0] - 1)
            trailing_s = max(0, seat_end_tick - ticks[-1])
            all_gaps_s = list(gaps_s)
            if initial_gap_s > 0:
                all_gaps_s.append(initial_gap_s)
            if trailing_s > 0:
                all_gaps_s.append(trailing_s)
            per_seat_max_gap[str(s)] = int(max(all_gaps_s))
            blind_ticks_s = min(seat_end_tick, sum(g for g in all_gaps_s if g > max_p95_ticks))
            per_seat_blind_share[str(s)] = round(min(1.0, blind_ticks_s / max(1, seat_end_tick)), 4)
        else:
            per_seat_p95[str(s)] = None
            per_seat_max_gap[str(s)] = None
            per_seat_blind_share[str(s)] = 1.0

    ai_entered = bool(seat_list) and all(per_seat_ai_entered[str(s)] for s in seat_list)
    look_count = min(per_seat_looks.values()) if per_seat_looks else 0
    p95_gap: float | None = (
        None
        if (not per_seat_p95 or any(v is None for v in per_seat_p95.values()))
        else max(float(v) for v in per_seat_p95.values() if v is not None)
    )
    max_look_gap_val: int | None = (
        None
        if (not per_seat_max_gap or any(v is None for v in per_seat_max_gap.values()))
        else max(int(v) for v in per_seat_max_gap.values() if v is not None)
    )
    max_blind_share_val: float = max(per_seat_blind_share.values()) if per_seat_blind_share else 1.0
    return {
        "ai_entered": ai_entered,
        "look_count": look_count,
        "p95_ticks_per_look": p95_gap,
        "max_look_gap_ticks": max_look_gap_val,
        "max_blind_share": max_blind_share_val,
        "per_seat_ai_entered": per_seat_ai_entered,
        "per_seat_looks": per_seat_looks,
        "per_seat_p95": per_seat_p95,
        "per_seat_max_gap": per_seat_max_gap,
        "per_seat_blind_share": per_seat_blind_share,
    }


__all__ = (
    "DEFAULT_MAX_P95_TICKS",
    "compute_per_seat_look_metrics",
    "percentile_p95",
)
