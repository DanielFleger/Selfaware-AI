"""4-tier human-skill `WitsProfile` scaling decision depth with ZERO cheats.

Tiers (`casual < standard < tactician < nemesis`) scale ONLY cognitive/planning
and multitasking capability — NEVER gold, damage, build discounts, or hidden
information access (F5 & F6 remain unconditionally enforced at every tier).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

WITS_TIER_ORDER: tuple[str, ...] = ("casual", "standard", "tactician", "nemesis")


@dataclass(frozen=True)
class WitsProfile:
    """Immutable difficulty profile scaling thinking depth without cheating."""

    tier: str
    tier_rank: int
    decision_cadence_ticks: int
    lookahead_depth: int
    multitask_squad_cap: int
    counter_adaptation_scale: float
    eco_chain_depth: int
    castle_planning_depth: int
    micro_precision: float
    allow_cheats: bool = False

    def __post_init__(self) -> None:
        if self.allow_cheats:
            raise ValueError("WitsProfile MUST NEVER enable cheats (allow_cheats must be False)")
        if self.decision_cadence_ticks < 1:
            raise ValueError("decision_cadence_ticks must be >= 1")
        if self.lookahead_depth < 1:
            raise ValueError("lookahead_depth must be >= 1")
        if self.multitask_squad_cap < 1:
            raise ValueError("multitask_squad_cap must be >= 1")
        if not (0.0 <= self.counter_adaptation_scale <= 1.0):
            raise ValueError("counter_adaptation_scale must be in [0, 1]")


WITS_PROFILES: Mapping[str, WitsProfile] = MappingProxyType(
    {
        "casual": WitsProfile(
            tier="casual",
            tier_rank=0,
            decision_cadence_ticks=80,
            lookahead_depth=1,
            multitask_squad_cap=2,
            counter_adaptation_scale=0.25,
            eco_chain_depth=1,
            castle_planning_depth=1,
            micro_precision=0.35,
            allow_cheats=False,
        ),
        "standard": WitsProfile(
            tier="standard",
            tier_rank=1,
            decision_cadence_ticks=40,
            lookahead_depth=2,
            multitask_squad_cap=4,
            counter_adaptation_scale=0.55,
            eco_chain_depth=2,
            castle_planning_depth=2,
            micro_precision=0.65,
            allow_cheats=False,
        ),
        "tactician": WitsProfile(
            tier="tactician",
            tier_rank=2,
            decision_cadence_ticks=16,
            lookahead_depth=3,
            multitask_squad_cap=8,
            counter_adaptation_scale=0.85,
            eco_chain_depth=3,
            castle_planning_depth=3,
            micro_precision=0.88,
            allow_cheats=False,
        ),
        "nemesis": WitsProfile(
            tier="nemesis",
            tier_rank=3,
            decision_cadence_ticks=4,
            lookahead_depth=4,
            multitask_squad_cap=16,
            counter_adaptation_scale=1.00,
            eco_chain_depth=4,
            castle_planning_depth=4,
            micro_precision=1.00,
            allow_cheats=False,
        ),
    }
)


def get_wits_profile(tier: str) -> WitsProfile:
    """Look up a `WitsProfile` by difficulty tier name."""
    try:
        return WITS_PROFILES[tier]
    except KeyError as exc:
        raise ValueError(
            f"Unknown difficulty tier '{tier}'; expected one of {list(WITS_TIER_ORDER)}"
        ) from exc
