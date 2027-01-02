"""Headless fast-simulation harness for Stronghold Crusader (Issue #439).

Provides:
- ``contract``: Single-source-of-truth ``SimBackend`` protocol, SamurAI ``eye.json``
  snapshot schema (``ViewSnapshot``, ``PlayerSnapshot``), ``hands.py`` bridge command
  validation, and parallel worker layout abstractions.
- ``openshc_probe``: Read-only technical probe of ``OpenSHC`` sources, toolchains,
  exact C++ hook/bypass coordinates, and non-invasive CMake headless blueprint generator.
- ``fast_ucp_backend``: Phase 1 accelerated UCP3 backend configuration & dry-run harness
  (``extension-timeprovider`` ``noLimiter`` + ``ucp_graphicsApiReplacer`` out-of-focus
  zero-vsync + isolated multi-worker folders + optional ``OpenSHC_Headless.dll`` bridge).
"""

from tools.sim.contract import (
    BRIDGE_COMMANDS,
    EYE_GOODS_COUNT,
    EYE_PLAYER_SLOTS,
    IN_MATCH_VIEW,
    BackendCapabilities,
    DryRunSimBackend,
    EyeCost,
    EyeWhole,
    MatchConfig,
    MatchRules,
    ParallelWorkerLayout,
    PlayerSnapshot,
    SeatSpec,
    SimBackend,
    ViewSnapshot,
    plan_parallel_workers,
    validate_bridge_commands,
)

__all__ = [
    "BRIDGE_COMMANDS",
    "EYE_GOODS_COUNT",
    "EYE_PLAYER_SLOTS",
    "IN_MATCH_VIEW",
    "BackendCapabilities",
    "DryRunSimBackend",
    "EyeCost",
    "EyeWhole",
    "MatchConfig",
    "MatchRules",
    "ParallelWorkerLayout",
    "PlayerSnapshot",
    "SeatSpec",
    "SimBackend",
    "ViewSnapshot",
    "plan_parallel_workers",
    "validate_bridge_commands",
]
