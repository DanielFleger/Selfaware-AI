"""L0 observation boundary and executable fairness profiles for Selfaware-AI.

Everything under `ai/observe/` is 100% Python stdlib-only and enforces the
structural information boundary between raw game memory (`eye.json`) and the
seat-scoped `SeatView` consumed by the L2-L3 Mind.
"""

from ai.observe.fairness import (
    ALL_RULE_IDS,
    COMPUTER_AI_GATED_ABILITIES,
    COMPUTER_AI_GATED_TACTICS,
    FAIRNESS_PROFILES,
    RNG_GATED_ABILITIES,
    RNG_GATED_TACTICS,
    FairnessProfile,
    get_fairness_profile,
    load_fairness_catalog,
)
from ai.observe.seat_view import (
    VISIBLE_HAZARD_KINDS,
    FairnessGate,
    OwnEconomyView,
    OwnUnitView,
    SeatView,
    VisibleForeignSeat,
    VisibleForeignUnit,
    VisibleHazard,
    build_seat_view,
)

__all__ = [
    "ALL_RULE_IDS",
    "COMPUTER_AI_GATED_ABILITIES",
    "COMPUTER_AI_GATED_TACTICS",
    "FAIRNESS_PROFILES",
    "RNG_GATED_ABILITIES",
    "RNG_GATED_TACTICS",
    "VISIBLE_HAZARD_KINDS",
    "FairnessGate",
    "FairnessProfile",
    "OwnEconomyView",
    "OwnUnitView",
    "SeatView",
    "VisibleForeignSeat",
    "VisibleForeignUnit",
    "VisibleHazard",
    "build_seat_view",
    "get_fairness_profile",
    "load_fairness_catalog",
]
