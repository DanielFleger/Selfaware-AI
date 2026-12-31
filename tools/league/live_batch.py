"""Committed, versioned Live League & Gauntlet Batch Runner + Governance Suite.

Consolidates live Stronghold Crusader 1.41 + UCP 3.0.8 execution, honest provenance
auditing, distinct per-leg seed derivation, termination classification, governed
complete-block Plackett-Luce ratings (with latency/error quality gates), graceful
stop-file AI shutdown (zero truncated `.jsonl.gz` snapshots), and live siege acceptance
verification.

Usage:
    uv run python -m tools.league.live_batch league --instance hillclimb-vanilla --until-local 15:40
    uv run python -m tools.league.live_batch gauntlet --instance hillclimb-ascension --until-local 15:40
    uv run python -m tools.league.live_batch rate --ledger path/to/outcomes.jsonl
    uv run python -m tools.league.live_batch verify-siege --match-dir path/to/match_records
"""

from __future__ import annotations

import argparse
import ctypes
import datetime
import gzip
import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
import uuid
import zlib
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ai.corpus.schema import (
    BT_BALLISTA,
    BT_DRAWBRIDGE,
    BT_GATEHOUSELARGE,
    BT_GATEHOUSESMALL,
    BT_KEEPFIVE,
    BT_KEEPFOUR,
    BT_MANGONEL,
    BT_MANORHOUSE,
    BT_STONEKEEP,
    BT_STRONGHOLD,
    BT_TOWER1,
    BT_TOWER2,
    BT_TOWER3,
    BT_TOWER4,
    BT_TOWER5,
    BT_WOODGATE1,
    UT_S_BALLISTA,
    UT_S_CATAPULT,
)
from tools.league.ratings import (
    DEFAULT_ANCHOR_AGENT,
    DEFAULT_ANCHOR_RATING,
    MatchOutcome,
    filter_complete_parent_blocks_detailed,
    fit_mle_plackett_luce,
    paired_block_bootstrap_ci,
)
from tools.league.schedule import (
    FFA4_THREE_ORDER_PERMS,
    MatchSpec,
    SeatAssignment,
)
from tools.league.worker_runner import (
    FAIR_AUSGLEICH_VALUE,
    TempoGovernor,
    derive_logik_saat,
    match_outcome_from_live_artifacts,
    normalize_eye_game_over,
    percentile_p95,
    seed_matches_spec,
    verify_tick1_resources,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
UCP_ROOT = REPO_ROOT.parent

# OpenSHC DAT_GameSynchronyState ausgleich address (logik.lua: 0x01A24A4C)
ADDR_AUSGLEICH = 0x01A24A4C
ADDR_SPIELART = 0x01A245A4

TERMINATION_COMPLETED = "completed"
TERMINATION_TICK_CAP = "tick_cap"
TERMINATION_WALL_TIMEOUT = "wall_timeout"
TERMINATION_CRASH = "crash"
ALL_TERMINATIONS: frozenset[str] = frozenset(
    {
        TERMINATION_COMPLETED,
        TERMINATION_TICK_CAP,
        TERMINATION_WALL_TIMEOUT,
        TERMINATION_CRASH,
    }
)

DEFAULT_MAX_P95_TICKS = 150.0
DEFAULT_GRACEFUL_STOP_TIMEOUT_S = 8.0
WINDOW_POLL_INTERVAL_S = 0.05
LOG_POLL_INTERVAL_S = 0.25
SEAT_POLL_INTERVAL_S = 0.1
MENU_SETTLE_BRIEF_S = 0.5
MENU_SETTLE_SHORT_S = 1.0
MENU_SETTLE_MEDIUM_S = 1.5
MENU_SETTLE_LONG_S = 2.0

# Selfaware-AI UCP3 personality AI character IDs (selbstspiel league)
SELFAWARE_AI_NAMES: Mapping[int, str] = {
    4: "SiegeFortress",
    5: "Quartermaster",
    8: "Sovereign",
    12: "EcoBoomer",
    16: "SamurAI",
}

# Built-in SHC / Vanilla-Retraced AI names (1..16)
VR_AI_NAMES: Mapping[int, str] = {
    1: "VR_Rat",
    2: "VR_Snake",
    3: "VR_Pig",
    4: "VR_Wolf",
    5: "VR_Saladin",
    6: "VR_Caliph",
    7: "VR_Sultan",
    8: "VR_Richard",
    9: "VR_Frederick",
    10: "VR_Phillip",
    11: "VR_Wazir",
    12: "VR_Emir",
    13: "VR_Nizar",
    14: "VR_Sheriff",
    15: "VR_Marshal",
    16: "VR_Abbot",
}

PACK_PATHS: Mapping[str, Path] = {
    "SamurAI": REPO_ROOT / "ai" / "personalities" / "assassin_raider" / "ai.json",
    "EcoBoomer": REPO_ROOT / "ai" / "personalities" / "eco_boomer" / "ai.json",
    "SiegeFortress": REPO_ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json",
    "Sovereign": REPO_ROOT / "ai" / "personalities" / "sovereign" / "ai.json",
    "Quartermaster": REPO_ROOT / "ai" / "personalities" / "quartermaster" / "ai.json",
}

GAUNTLET_CORNER_ORDERS: Mapping[int, tuple[int, ...]] = {
    4: (1, 2, 3, 4),
    5: (1, 2, 3, 4, 6),
    6: (1, 2, 3, 4, 6, 8),
    7: (1, 2, 3, 4, 5, 6, 8),
    8: (1, 2, 3, 4, 5, 6, 7, 8),
}

INSTANCE_WINDOW_POS: Mapping[str, tuple[int, int]] = {
    "hillclimb-ascension": (2740, -179),
    "hillclimb-vanilla": (2740, 655),
}

FORTIFICATION_BUILDING_TYPES: frozenset[int] = frozenset(
    {
        BT_MANORHOUSE,
        BT_STONEKEEP,
        BT_STRONGHOLD,
        BT_KEEPFOUR,
        BT_KEEPFIVE,
        BT_GATEHOUSELARGE,
        BT_GATEHOUSESMALL,
        BT_WOODGATE1,
        BT_DRAWBRIDGE,
        BT_TOWER1,
        BT_TOWER2,
        BT_TOWER3,
        BT_TOWER4,
        BT_TOWER5,
        BT_MANGONEL,
        BT_BALLISTA,
    }
)


# ---------------------------------------------------------------------------
# 1. Strict Read-Only Permit Verification & `--until-local HH:MM` Deadline
# ---------------------------------------------------------------------------


def verify_existing_permit(permit_path: Path | None = None) -> dict[str, Any]:
    """Strictly verify an externally authorized start permit (READ-ONLY).

    NEVER writes, creates, or modifies `data/research/partie_freigabe.json`.
    Raises `RuntimeError` if missing, malformed, consumed (`verbraucht=True`),
    or out of remaining starts.
    """
    path = (
        Path(permit_path)
        if permit_path is not None
        else REPO_ROOT / "data" / "research" / "partie_freigabe.json"
    )
    if not path.is_file():
        raise RuntimeError(
            f"Missing external start permit at {path}; live_batch NEVER writes permits!"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Unreadable start permit at {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"Start permit at {path} must be a JSON object")
    if data.get("verbraucht") is True:
        raise RuntimeError(f"Start permit at {path} is already marked verbraucht=True")
    raw_rem = data.get("remaining", 0)
    if isinstance(raw_rem, bool) or not isinstance(raw_rem, int) or raw_rem <= 0:
        raise RuntimeError(
            f"Start permit at {path} has no remaining starts (remaining={raw_rem!r})"
        )
    return data


def parse_local_deadline(
    until_local: str | None,
    *,
    now: datetime.datetime | None = None,
) -> datetime.datetime | None:
    """Parse `--until-local HH:MM` (24-hour local time) into a local `datetime` on today's date."""
    if until_local is None:
        return None
    cleaned = str(until_local).strip()
    if not cleaned:
        return None
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", cleaned)
    if not match:
        raise ValueError(f"Invalid --until-local {until_local!r}; expected HH:MM (24h local time)")
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Invalid --until-local {until_local!r}; hour 0..23, minute 0..59")
    ref = now if now is not None else datetime.datetime.now()
    return ref.replace(hour=hour, minute=minute, second=0, microsecond=0)


def is_past_deadline(
    deadline: datetime.datetime | None,
    *,
    now: datetime.datetime | None = None,
) -> bool:
    """Return True when `now >= deadline`, signaling the batch to stop BEFORE launching a new match."""
    if deadline is None:
        return False
    ref = now if now is not None else datetime.datetime.now()
    return ref >= deadline


# ---------------------------------------------------------------------------
# 2. Honest Observed-vs-Expected Provenance Auditing
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProvenanceAudit:
    """Result of comparing observed snapshot/RAM provenance against expected match metadata."""

    ok: bool
    errors: tuple[str, ...]
    observed_match_uid: str | None = None
    observed_attempt_uid: str | None = None
    observed_ausgleich: int | None = None
    observed_seed: int | None = None
    observed_balance_mode: str | None = None


def audit_observed_provenance(
    observed: Mapping[str, Any],
    *,
    expected_match_uid: str | None = None,
    expected_attempt_uid: str | None = None,
    expected_ausgleich: int | None = None,
    expected_seed: int | None = None,
    expected_balance_mode: str | None = None,
    observed_ausgleich_mem: int | None = None,
) -> ProvenanceAudit:
    """Compare observed values against expected values WITHOUT mutating or overwriting `observed`.

    Any observed field (`match_uid`, `attempt_uid`, `ausgleich`, `seed`, `balance_mode`) that
    disagrees with its expected value records an explicit error so downstream gating fails closed.
    """
    errors: list[str] = []

    obs_muid: str | None = None
    if "match_uid" in observed and observed["match_uid"] is not None:
        obs_muid = str(observed["match_uid"]).strip()
        if expected_match_uid is not None and obs_muid != str(expected_match_uid).strip():
            errors.append(
                f"observed_match_uid_mismatch:{obs_muid!r}!={str(expected_match_uid).strip()!r}"
            )

    obs_att: str | None = None
    if "attempt_uid" in observed and observed["attempt_uid"] is not None:
        obs_att = str(observed["attempt_uid"]).strip()
        if expected_attempt_uid is not None and obs_att != str(expected_attempt_uid).strip():
            errors.append(
                f"observed_attempt_uid_mismatch:{obs_att!r}!={str(expected_attempt_uid).strip()!r}"
            )

    obs_aus: int | None = None
    if "ausgleich" in observed and observed["ausgleich"] is not None:
        raw_aus = observed["ausgleich"]
        if isinstance(raw_aus, bool) or not isinstance(raw_aus, int):
            errors.append(f"invalid_observed_ausgleich:{raw_aus!r}")
        else:
            obs_aus = int(raw_aus)
    if observed_ausgleich_mem is not None:
        if isinstance(observed_ausgleich_mem, bool) or not isinstance(observed_ausgleich_mem, int):
            errors.append(f"invalid_mem_ausgleich:{observed_ausgleich_mem!r}")
        else:
            mem_aus = int(observed_ausgleich_mem)
            if obs_aus is not None and obs_aus != mem_aus:
                errors.append(f"conflicting_ausgleich:eye={obs_aus}!=mem={mem_aus}")
            elif obs_aus is None:
                obs_aus = mem_aus
    if (
        expected_ausgleich is not None
        and obs_aus is not None
        and obs_aus != int(expected_ausgleich)
    ):
        errors.append(f"observed_ausgleich_mismatch:{obs_aus}!={int(expected_ausgleich)}")

    obs_seed: int | None = None
    if "seed" in observed and observed["seed"] is not None:
        raw_seed = observed["seed"]
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            errors.append(f"invalid_observed_seed:{raw_seed!r}")
        else:
            obs_seed = int(raw_seed)
            if expected_seed is not None and not seed_matches_spec(obs_seed, int(expected_seed)):
                errors.append(f"observed_seed_mismatch:{obs_seed}!={int(expected_seed)}")

    obs_bal: str | None = None
    if "balance_mode" in observed and observed["balance_mode"] is not None:
        obs_bal = str(observed["balance_mode"]).strip().lower()
        if (
            expected_balance_mode is not None
            and obs_bal != str(expected_balance_mode).strip().lower()
        ):
            errors.append(f"observed_balance_mode_mismatch:{obs_bal!r}!={expected_balance_mode!r}")

    return ProvenanceAudit(
        ok=not errors,
        errors=tuple(errors),
        observed_match_uid=obs_muid,
        observed_attempt_uid=obs_att,
        observed_ausgleich=obs_aus,
        observed_seed=obs_seed,
        observed_balance_mode=obs_bal,
    )


def build_honest_artifact_snapshot(
    raw_eye: Mapping[str, Any],
    *,
    observed_ausgleich: int | None = None,
    expected_balance_mode: str | None = None,
    freeze_learning: bool | None = None,
    observed_match_uid: str | None = None,
    observed_attempt_uid: str | None = None,
) -> dict[str, Any]:
    """Build an artifact snapshot from `raw_eye` WITHOUT overwriting any observed field.

    Only fills fields that `eye.lua` does not emit natively, using actual observed harness
    readings (`observed_ausgleich` read from RAM `0x01A24A4C`, `observed_match_uid`,
    `observed_attempt_uid`, `freeze_learning`, `balance_mode`). Existing keys in `raw_eye`
    (`match_uid`, `attempt_uid`, `ausgleich`, `seed`, `provenance`, etc.) are NEVER overwritten!
    """
    out = dict(raw_eye)
    if "ausgleich" not in out and observed_ausgleich is not None:
        out["ausgleich"] = int(observed_ausgleich)
    if "balance_mode" not in out and expected_balance_mode is not None:
        out["balance_mode"] = str(expected_balance_mode)
    if "freeze_learning" not in out and freeze_learning is not None:
        out["freeze_learning"] = bool(freeze_learning)
    if "match_uid" not in out and observed_match_uid is not None:
        out["match_uid"] = str(observed_match_uid)
    if "attempt_uid" not in out and observed_attempt_uid is not None:
        out["attempt_uid"] = str(observed_attempt_uid)
    return out


# ---------------------------------------------------------------------------
# 3. Distinct Per-Leg Seeds & Complete-Block Schedules
# ---------------------------------------------------------------------------


def derive_leg_seed(base_seed: int, parent_id: str, leg_index: int) -> int:
    """Derive a distinct deterministic positive 31-bit seed for one `(parent_id, leg_index)`."""
    digest = hashlib.sha256(f"{int(base_seed)}:{parent_id}:{int(leg_index)}".encode()).digest()
    val = int.from_bytes(digest[:4], "little") & 0x7FFFFFFF
    return val if val > 0 else 1


def build_league_schedule(
    balance_mode: str,
    *,
    base_seed: int | None = None,
    modes: Sequence[str] = ("1v1", "2v2", "ffa4"),
    map_name: str = "Green Haven.map",
    split: str = "selection",
    compact_ffa4: bool = False,
) -> list[MatchSpec]:
    """Build a complete-block live `selbstspiel` league schedule with distinct per-leg seeds.

    Generates valid fairness parent blocks matching `validate_parent_block_fairness` and
    `filter_complete_parent_blocks_detailed`:
    - `1v1`: 2-leg corner swaps (`slots [2, 3]`, corners `(0, 1)` <-> `(1, 0)`)
    - `2v2`: 4-leg mirrored blocks (`slots [2, 3, 4, 5]`, full 4-corner coverage)
    - `ffa4`: 12-leg 3-order Latin squares (`slots [2, 3, 4, 5]`, or 4-leg when `compact_ffa4=True`)
    """
    bal = str(balance_mode).strip().lower()
    allowed_modes = {str(m).strip().lower() for m in modes}
    seed_root = int(base_seed) if base_seed is not None else (51000 if bal == "vanilla" else 61000)
    specs: list[MatchSpec] = []
    block_idx = 0

    paired_1v1 = [
        (2000, ("SamurAI", "Sovereign")),
        (0, ("EcoBoomer", "Sovereign")),
        (3000, ("SiegeFortress", "SamurAI")),
        (10000, ("SiegeFortress", "EcoBoomer")),
        (2000, ("Quartermaster", "EcoBoomer")),
        (0, ("SamurAI", "SiegeFortress")),
        (3000, ("Sovereign", "Quartermaster")),
        (10000, ("SamurAI", "Quartermaster")),
    ]
    mirrored_2v2 = [
        (2000, (("SamurAI", "Quartermaster"), ("Sovereign", "EcoBoomer"))),
        (3000, (("SiegeFortress", "Quartermaster"), ("SamurAI", "EcoBoomer"))),
        (10000, (("Sovereign", "SiegeFortress"), ("SamurAI", "Quartermaster"))),
        (0, (("EcoBoomer", "Quartermaster"), ("SamurAI", "Sovereign"))),
    ]
    ffa_quartets = [
        (2000, ("SamurAI", "EcoBoomer", "SiegeFortress", "Sovereign")),
        (3000, ("SamurAI", "EcoBoomer", "SiegeFortress", "Quartermaster")),
        (10000, ("SamurAI", "EcoBoomer", "SiegeFortress", "Sovereign")),
        (0, ("SamurAI", "EcoBoomer", "Sovereign", "Quartermaster")),
    ]

    if "1v1" in allowed_modes:
        for gold, (a, b) in paired_1v1:
            pid = f"live1v1:{split}:{bal}:g{gold}:{block_idx:03d}"
            for leg_idx, (c0_agent, c1_agent) in enumerate(((a, b), (b, a))):
                leg_seed = derive_leg_seed(seed_root, pid, leg_idx)
                specs.append(
                    MatchSpec(
                        match_id=f"{pid}:m{leg_idx}",
                        block_id=pid,
                        parent_block_id=pid,
                        mode="1v1",
                        balance=bal,
                        start_gold=gold,
                        map_name=map_name,
                        split=split,
                        seed=leg_seed,
                        seats=(
                            SeatAssignment(slot=2, team=1, agent_id=c0_agent, corner=0),
                            SeatAssignment(slot=3, team=2, agent_id=c1_agent, corner=1),
                        ),
                        ausgleich=FAIR_AUSGLEICH_VALUE,
                        freeze_learning=True,
                    )
                )
            block_idx += 1

    if "2v2" in allowed_modes:
        for gold, ((a1, a2), (b1, b2)) in mirrored_2v2:
            pid = f"live2v2:{split}:{bal}:g{gold}:{block_idx:03d}"
            seatings = (
                (f"{pid}:sub0", (a1, a2), (b1, b2)),
                (f"{pid}:sub0", (b1, b2), (a1, a2)),
                (f"{pid}:sub1", (a2, a1), (b2, b1)),
                (f"{pid}:sub1", (b2, b1), (a2, a1)),
            )
            for leg_idx, (sub_bid, (t1_c0, t1_c1), (t2_c2, t2_c3)) in enumerate(seatings):
                leg_seed = derive_leg_seed(seed_root, pid, leg_idx)
                specs.append(
                    MatchSpec(
                        match_id=f"{pid}:m{leg_idx}",
                        block_id=sub_bid,
                        parent_block_id=pid,
                        mode="2v2",
                        balance=bal,
                        start_gold=gold,
                        map_name=map_name,
                        split=split,
                        seed=leg_seed,
                        seats=(
                            SeatAssignment(slot=2, team=1, agent_id=t1_c0, corner=0),
                            SeatAssignment(slot=3, team=1, agent_id=t1_c1, corner=1),
                            SeatAssignment(slot=4, team=2, agent_id=t2_c2, corner=2),
                            SeatAssignment(slot=5, team=2, agent_id=t2_c3, corner=3),
                        ),
                        ausgleich=FAIR_AUSGLEICH_VALUE,
                        freeze_learning=True,
                    )
                )
            block_idx += 1

    if "ffa4" in allowed_modes:
        perms = (FFA4_THREE_ORDER_PERMS[0],) if compact_ffa4 else FFA4_THREE_ORDER_PERMS
        for gold, quartet in ffa_quartets:
            pid = f"liveffa4:{split}:{bal}:g{gold}:{block_idx:03d}"
            leg_idx = 0
            for ord_idx, perm in enumerate(perms):
                ordered = tuple(quartet[i] for i in perm)
                sub_bid = f"{pid}:ord{ord_idx}"
                for rot in range(4):
                    corners = tuple(ordered[(c + rot) % 4] for c in range(4))
                    leg_seed = derive_leg_seed(seed_root, pid, leg_idx)
                    specs.append(
                        MatchSpec(
                            match_id=f"{pid}:o{ord_idx}:r{rot}",
                            block_id=sub_bid,
                            parent_block_id=pid,
                            mode="ffa4",
                            balance=bal,
                            start_gold=gold,
                            map_name=map_name,
                            split=split,
                            seed=leg_seed,
                            seats=tuple(
                                SeatAssignment(
                                    slot=2 + c, team=1 + c, agent_id=corners[c], corner=c
                                )
                                for c in range(4)
                            ),
                            ausgleich=FAIR_AUSGLEICH_VALUE,
                            freeze_learning=True,
                        )
                    )
                    leg_idx += 1
            block_idx += 1

    return specs


def build_gauntlet_schedule(
    balance_mode: str,
    *,
    base_seed: int | None = None,
    map_name: str = "Green Haven.map",
    stages: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Build graduated 1v3..1v7 Vanilla-Retraced allied gauntlet schedule with distinct per-leg seeds."""
    bal = str(balance_mode).strip().lower()
    seed_root = int(base_seed) if base_seed is not None else (71000 if bal == "vanilla" else 81000)
    raw_stages = [
        ("S1_1v3_Diverse_2k", "SamurAI", 2000, [6, 2, 3]),
        ("S1_1v3_HeavyTrio_3k", "SamurAI", 3000, [5, 8, 9]),
        ("S1_1v3_WolfMix_3k", "Sovereign", 3000, [4, 13, 14]),
        ("S1_1v3_ZeroGold_0k", "EcoBoomer", 0, [5, 8, 6]),
        ("S2_1v3_3Wolfs_10k_SamurAI", "SamurAI", 10000, [4, 4, 4]),
        ("S2_1v3_3Wolfs_10k_Sovereign", "Sovereign", 10000, [4, 4, 4]),
        ("S2_1v3_3Wolfs_10k_Siege", "SiegeFortress", 10000, [4, 4, 4]),
        ("S2_1v3_HeavyTrio_10k_Eco", "EcoBoomer", 10000, [4, 5, 8]),
        ("S3_1v4_Diverse_3k", "SamurAI", 3000, [4, 5, 8, 6]),
        ("S3_1v4_Diverse_10k", "Sovereign", 10000, [4, 5, 9, 13]),
        ("S4_1v5_Diverse_3k", "SamurAI", 3000, [4, 4, 5, 8, 6]),
        ("S4_1v5_Diverse_10k", "SiegeFortress", 10000, [4, 4, 5, 8, 9]),
        ("S5_1v6_Apex_10k", "SamurAI", 10000, [4, 4, 5, 8, 9, 6]),
        ("S5_1v7_Diverse_10k", "Sovereign", 10000, [4, 4, 4, 5, 8, 9, 13]),
        ("S5_1v7_7Wolfs_10k", "SiegeFortress", 10000, [4, 4, 4, 4, 4, 4, 4]),
    ]
    prefixes = tuple(p.strip() for p in (stages or ()) if p.strip())
    out: list[dict[str, Any]] = []
    for idx, (tag, personality, gold, enemy_kis) in enumerate(raw_stages, 1):
        if prefixes and not tag.startswith(prefixes):
            continue
        parent_id = f"gauntlet:{bal}:{tag}"
        total = 1 + len(enemy_kis)
        out.append(
            {
                "match_id": f"{bal}_{tag}_m{idx:02d}",
                "parent_block_id": parent_id,
                "tag": tag,
                "personality": personality,
                "pack_path": str(PACK_PATHS[personality]),
                "map": map_name,
                "gold": gold,
                "enemy_kis": list(enemy_kis),
                "enemy_names": [VR_AI_NAMES.get(k, f"ai_{k}") for k in enemy_kis],
                "corners": list(GAUNTLET_CORNER_ORDERS[total]),
                "seed": derive_leg_seed(seed_root, parent_id, idx - 1),
            }
        )
    return out


# ---------------------------------------------------------------------------
# 4. Termination Classification (League & Gauntlet)
# ---------------------------------------------------------------------------


def classify_termination(
    *,
    terminal_eye: Mapping[str, Any] | None,
    max_ticks: int,
    wall_timed_out: bool = False,
    process_crashed: bool = False,
    channel_failed: bool = False,
    observation_invalid: bool = False,
    unverified: bool = False,
) -> str:
    """Classify a live match termination into `{completed, tick_cap, wall_timeout, crash}`.

    Used identically across BOTH League and Gauntlet runs:
    - `crash`: process died, channel failed, missing/invalid observation, or unverified provenance.
    - `completed`: native `game_over == 1` (`True`) reached cleanly.
    - `tick_cap`: reached deterministic `tick >= max_ticks` cleanly without native `game_over`.
    - `wall_timeout`: exceeded wall-clock timeout without native `game_over` or `tick_cap`.
    """
    if (
        process_crashed
        or channel_failed
        or observation_invalid
        or unverified
        or terminal_eye is None
    ):
        return TERMINATION_CRASH
    norm_go = normalize_eye_game_over(terminal_eye.get("game_over"))
    if norm_go is None:
        return TERMINATION_CRASH
    raw_tick = terminal_eye.get("tick")
    if isinstance(raw_tick, bool) or not isinstance(raw_tick, int) or raw_tick < 0:
        return TERMINATION_CRASH
    if norm_go is True:
        return TERMINATION_COMPLETED
    if int(raw_tick) >= int(max_ticks) and int(max_ticks) > 0:
        return TERMINATION_TICK_CAP
    if wall_timed_out:
        return TERMINATION_WALL_TIMEOUT
    return TERMINATION_CRASH


# ---------------------------------------------------------------------------
# 5. Quality/Latency Governance & Filtered Complete-Block Plackett-Luce Ratings
# ---------------------------------------------------------------------------


def _extract_nonneg_int(mapping: Mapping[str, Any], *keys: str) -> int:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            raw = mapping[key]
            if not isinstance(raw, bool) and isinstance(raw, (int, float)):
                return max(0, int(raw))
    return 0


def _extract_float(mapping: Mapping[str, Any], *keys: str) -> float | None:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            raw = mapping[key]
            if not isinstance(raw, bool) and isinstance(raw, (int, float)):
                return float(raw)
    return None


def evaluate_match_quality(
    match_id: str,
    metrics: Mapping[str, Any] | None,
    *,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
) -> list[str]:
    """Return list of quality/latency governance violation reasons for one match (empty = clean)."""
    if not metrics:
        return []
    reasons: list[str] = []
    ai_errs = _extract_nonneg_int(metrics, "ai_errors", "new_ai_run_errors", "ai_run_error_count")
    ucp_errs = _extract_nonneg_int(
        metrics, "ucp_errors", "new_ucp3_err_fatl", "ucp3_err_fatl_count"
    )
    p95 = _extract_float(metrics, "p95_ticks_per_look")
    if ai_errs > 0:
        reasons.append(f"ai_errors={ai_errs}")
    if ucp_errs > 0:
        reasons.append(f"ucp_errors={ucp_errs}")
    if p95 is not None and p95 > float(max_p95_ticks):
        reasons.append(f"p95_ticks_per_look={p95:.1f}>{float(max_p95_ticks):.1f}")
    return reasons


def compute_governed_ratings(
    outcomes: Sequence[MatchOutcome],
    *,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
    quality_by_match_id: Mapping[str, Mapping[str, Any]] | None = None,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    n_resamples: int = 1000,
    seed: int = 20260226,
    require_complete_blocks: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
) -> dict[str, Any]:
    """Compute governed Plackett-Luce ratings & 95% paired-block bootstrap CIs.

    Enforces ALL governance gates BEFORE fitting Plackett-Luce:
    1. Flags matches with `ai_errors > 0`, `ucp_errors > 0`, or `p95_ticks_per_look > max_p95_ticks`
       and excludes their entire parent block from competitive ratings.
    2. Runs `filter_complete_parent_blocks_detailed` (with `expected_schedule` validation when
       supplied) so incomplete, crashed, replayed, or schedule-mismatched blocks NEVER enter MLE.
    3. Fits `fit_mle_plackett_luce` + `paired_block_bootstrap_ci` ONLY on complete governed blocks.
    """
    flagged_matches: dict[str, list[str]] = {}
    flagged_parent_ids: set[str] = set()
    governed_outcomes: list[MatchOutcome] = []
    termination_counts: dict[str, int] = defaultdict(int)

    for outcome in outcomes:
        term = str(outcome.metadata.get("termination", "")).strip().lower()
        if term in ALL_TERMINATIONS:
            termination_counts[term] += 1
        elif outcome.status == "completed":
            termination_counts[TERMINATION_COMPLETED] += 1
        elif outcome.status == "tick_cap":
            termination_counts[TERMINATION_TICK_CAP] += 1
        elif outcome.metadata.get("failure_reason") == "wall_timeout":
            termination_counts[TERMINATION_WALL_TIMEOUT] += 1
        else:
            termination_counts[TERMINATION_CRASH] += 1

        merged_metrics: dict[str, Any] = dict(outcome.metadata)
        if quality_by_match_id and outcome.match_id in quality_by_match_id:
            merged_metrics.update(quality_by_match_id[outcome.match_id])
        q_reasons = evaluate_match_quality(
            outcome.match_id, merged_metrics, max_p95_ticks=max_p95_ticks
        )
        if q_reasons:
            flagged_matches[outcome.match_id] = q_reasons
            flagged_parent_ids.add(outcome.effective_parent_block_id)
            if outcome.status != "invalid" and not outcome.is_unverified:
                new_meta = dict(outcome.metadata)
                new_meta["quality_flagged"] = True
                new_meta["quality_reasons"] = tuple(q_reasons)
                new_meta.setdefault("failure_reason", "quality_gate_failed")
                governed_outcomes.append(replace(outcome, status="crash", metadata=new_meta))
                continue
        governed_outcomes.append(outcome)

    complete_map, crash_excluded, corrupted = filter_complete_parent_blocks_detailed(
        governed_outcomes,
        require_complete_blocks=require_complete_blocks,
        require_mirrored_2v2=require_mirrored_2v2,
        require_three_order_ffa4=require_three_order_ffa4,
        expected_schedule=expected_schedule,
    )
    quality_excluded_blocks = sum(1 for pid in flagged_parent_ids if pid not in complete_map)
    complete_outcomes = [o for pid in sorted(complete_map) for o in complete_map[pid]]

    n_complete = len(complete_outcomes)
    tick_cap_complete = sum(1 for o in complete_outcomes if o.status == "tick_cap")
    completed_complete = sum(1 for o in complete_outcomes if o.status == "completed")
    draw_rate = round(tick_cap_complete / n_complete, 4) if n_complete > 0 else 0.0
    completed_rate = round(completed_complete / n_complete, 4) if n_complete > 0 else 0.0

    contestants: dict[str, dict[str, Any]] = {}
    if complete_outcomes:
        point_elo = fit_mle_plackett_luce(
            complete_outcomes,
            anchor_agent=anchor_agent,
            anchor_rating=anchor_rating,
        )
        cis = paired_block_bootstrap_ci(
            complete_outcomes,
            n_resamples=n_resamples,
            seed=seed,
            anchor_agent=anchor_agent,
            anchor_rating=anchor_rating,
            require_complete_blocks=require_complete_blocks,
            group_by_parent_block=True,
            require_mirrored_2v2=require_mirrored_2v2,
            require_three_order_ffa4=require_three_order_ffa4,
            expected_schedule=None,
        )
        ordered_agents = sorted(point_elo.keys(), key=lambda a: (-point_elo[a], a))
        for agent in ordered_agents:
            ci = cis.get(agent)
            contestants[agent] = {
                "rating": round(point_elo[agent], 2),
                "ci_low": round(ci.ci_low_95, 2) if ci is not None else round(point_elo[agent], 2),
                "ci_high": (
                    round(ci.ci_high_95, 2) if ci is not None else round(point_elo[agent], 2)
                ),
                "n_blocks": ci.n_blocks if ci is not None else len(complete_map),
            }

    return {
        "complete_blocks": len(complete_map),
        "excluded_blocks": crash_excluded + corrupted,
        "corrupted_blocks": corrupted,
        "crash_excluded_blocks": crash_excluded,
        "quality_excluded_blocks": quality_excluded_blocks,
        "complete_matches": n_complete,
        "total_matches": len(outcomes),
        "draw_rate": draw_rate,
        "completed_rate": completed_rate,
        "termination_counts": dict(sorted(termination_counts.items())),
        "flagged_matches": flagged_matches,
        "max_p95_ticks": float(max_p95_ticks),
        "anchor_agent": anchor_agent,
        "ratings": contestants,
    }


# ---------------------------------------------------------------------------
# 6. Graceful AI Shutdown (Zero Truncated Snapshots)
# ---------------------------------------------------------------------------


def graceful_stop_ai(
    ai_proc: Any,
    stop_file: Path,
    *,
    timeout_s: float = DEFAULT_GRACEFUL_STOP_TIMEOUT_S,
) -> str:
    """Signal `ai/run.py` to exit cleanly via `--stop-file`, waiting before falling back to terminate.

    Creates `stop_file` so `ai/run.py` flushes and closes all `.jsonl.gz` & `.snapshots-*.jsonl.gz`
    streams cleanly with proper gzip EOF trailers. Only calls `terminate()` (then `kill()`) if the
    process fails to exit within `timeout_s`.
    """
    if ai_proc is None:
        return "not_running"
    if ai_proc.poll() is not None:
        try:
            if stop_file.exists():
                stop_file.unlink()
        except OSError:
            pass
        return "already_exited"

    try:
        stop_file.parent.mkdir(parents=True, exist_ok=True)
        stop_file.write_text("stop\n", encoding="utf-8")
    except OSError:
        pass

    result = "graceful"
    try:
        ai_proc.wait(timeout=max(0.1, float(timeout_s)))
    except subprocess.TimeoutExpired:
        result = "terminated"
        ai_proc.terminate()
        try:
            ai_proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            result = "killed"
            ai_proc.kill()
            try:
                ai_proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                pass
    finally:
        try:
            if stop_file.exists():
                stop_file.unlink()
        except OSError:
            pass
    return result


# ---------------------------------------------------------------------------
# 7. Live Siege Acceptance Verifier (`verify_siege_acceptance`)
# ---------------------------------------------------------------------------


def _check_gzip_jsonl_integrity(path: Path) -> tuple[bool, list[dict[str, Any]], str | None]:
    """Read an entire `.jsonl.gz` archive strictly to gzip EOF; return `(ok, rows, error)`."""
    rows: list[dict[str, Any]] = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, 1):
                stripped = line.strip()
                if not stripped:
                    continue
                obj = json.loads(stripped)
                if not isinstance(obj, dict):
                    return False, rows, f"non-object JSON at line {line_no}"
                rows.append(obj)
        return True, rows, None
    except (EOFError, OSError, zlib.error, ValueError) as exc:
        return False, rows, f"{type(exc).__name__}: {exc}"


def verify_siege_acceptance(
    match_dir: Path,
    *,
    outcomes: Sequence[Mapping[str, Any]] | None = None,
    seat: int | None = None,
    min_catapult_displacement: int = 15,
    min_ballista_persist_ticks: int = 1200,
    ai_log_paths: Sequence[Path] | None = None,
    ucp_log_paths: Sequence[Path] | None = None,
) -> dict[str, Any]:
    """Verify all 6 live siege acceptance criteria from match journals, snapshots, and outcomes:

    (a) Catapult (`UT_S_CATAPULT=39`) changed tile (`displacement >= 15` tiles),
    (b) Catapult spent `stone_ammo`,
    (c) Enemy fortification lost HP or was destroyed,
    (d) Tower Ballista (`UT_S_BALLISTA=61`) persisted `> 1,200` ticks and entered manned (`state != 6`),
    (e) Zero truncated `.jsonl.gz` archives,
    (f) Zero AI/UCP errors.
    """
    base = Path(match_dir)
    archives = sorted(base.rglob("*.jsonl.gz")) if base.is_dir() else []

    truncated_archives: list[dict[str, str]] = []
    snapshots_by_tick: list[tuple[int, dict[str, Any]]] = []
    inferred_seats: set[int] = set()

    for archive in archives:
        ok, rows, err = _check_gzip_jsonl_integrity(archive)
        if not ok:
            truncated_archives.append({"path": str(archive), "error": str(err)})
        for row in rows:
            kind = row.get("kind")
            if kind == "header":
                raw_seat = row.get("seat")
                if isinstance(raw_seat, int) and not isinstance(raw_seat, bool):
                    inferred_seats.add(raw_seat)
            elif kind == "snapshot":
                raw_tick = row.get("tick")
                if isinstance(raw_tick, int) and not isinstance(raw_tick, bool):
                    snapshots_by_tick.append((raw_tick, row))

    snapshots_by_tick.sort(key=lambda item: item[0])

    # Track catapults, ballistas, and fortifications across time-ordered snapshots
    cat_first_pos: dict[tuple[int, int], tuple[int, int]] = {}
    cat_max_disp: dict[tuple[int, int], int] = {}
    cat_max_ammo: dict[tuple[int, int], int] = {}
    cat_ammo_spent: dict[tuple[int, int], int] = {}
    catapult_owners: set[int] = set()

    bal_first_tick: dict[tuple[int, int], int] = {}
    bal_last_tick: dict[tuple[int, int], int] = {}
    bal_manned: dict[tuple[int, int], bool] = {}

    # Track fortification HP per (owner, building_uid_or_nr) across snapshots
    fort_max_hp: dict[tuple[int, int], int] = {}
    fort_last_hp: dict[tuple[int, int], int] = {}
    fort_seen_ticks: dict[tuple[int, int], list[int]] = defaultdict(list)
    all_snapshot_ticks: list[int] = []

    for tick, snap in snapshots_by_tick:
        all_snapshot_ticks.append(tick)
        u_tbl = snap.get("units")
        if isinstance(u_tbl, Mapping):
            cols = u_tbl.get("columns") or []
            rows = u_tbl.get("rows") or []
            idx = {name: i for i, name in enumerate(cols)}
            need_u = ("number", "owner", "type", "x", "y", "state")
            if all(k in idx for k in need_u):
                i_nr = idx["number"]
                i_own = idx["owner"]
                i_typ = idx["type"]
                i_x = idx["x"]
                i_y = idx["y"]
                i_st = idx["state"]
                i_ammo = idx.get("stone_ammo")
                for r in rows:
                    owner = int(r[i_own])
                    if seat is not None and owner != seat:
                        continue
                    utype = int(r[i_typ])
                    nr = int(r[i_nr])
                    key = (owner, nr)
                    if utype == UT_S_CATAPULT:
                        catapult_owners.add(owner)
                        ux, uy = int(r[i_x]), int(r[i_y])
                        if key not in cat_first_pos:
                            cat_first_pos[key] = (ux, uy)
                            cat_max_disp[key] = 0
                        else:
                            x0, y0 = cat_first_pos[key]
                            disp = max(abs(ux - x0), abs(uy - y0))
                            if disp > cat_max_disp[key]:
                                cat_max_disp[key] = disp
                        if i_ammo is not None:
                            ammo = int(r[i_ammo])
                            prev_max = cat_max_ammo.get(key, ammo)
                            if ammo > prev_max:
                                cat_max_ammo[key] = ammo
                            else:
                                cat_max_ammo[key] = prev_max
                                spent = prev_max - ammo
                                if spent > cat_ammo_spent.get(key, 0):
                                    cat_ammo_spent[key] = spent
                    elif utype == UT_S_BALLISTA:
                        st = int(r[i_st])
                        if key not in bal_first_tick:
                            bal_first_tick[key] = tick
                            bal_last_tick[key] = tick
                            bal_manned[key] = st != 6
                        else:
                            if tick > bal_last_tick[key]:
                                bal_last_tick[key] = tick
                            if st != 6:
                                bal_manned[key] = True

        b_tbl = snap.get("buildings")
        if isinstance(b_tbl, Mapping):
            cols = b_tbl.get("columns") or []
            rows = b_tbl.get("rows") or []
            idx = {name: i for i, name in enumerate(cols)}
            if all(k in idx for k in ("owner", "type", "health")) and (
                "uid" in idx or "number" in idx
            ):
                i_own = idx["owner"]
                i_typ = idx["type"]
                i_hp = idx["health"]
                i_id = idx["uid"] if "uid" in idx else idx["number"]
                for r in rows:
                    btype = int(r[i_typ])
                    if btype not in FORTIFICATION_BUILDING_TYPES:
                        continue
                    owner = int(r[i_own])
                    bid = int(r[i_id])
                    hp = int(r[i_hp])
                    fkey = (owner, bid)
                    fort_seen_ticks[fkey].append(tick)
                    if fkey not in fort_max_hp:
                        fort_max_hp[fkey] = hp
                    elif hp > fort_max_hp[fkey]:
                        fort_max_hp[fkey] = hp
                    fort_last_hp[fkey] = hp

    # Determine which owners count as "friendly siege owners" for enemy fortification attribution
    friendly_owners: set[int] = set()
    if seat is not None:
        friendly_owners.add(seat)
    elif catapult_owners:
        friendly_owners.update(catapult_owners)
    elif inferred_seats:
        friendly_owners.update(inferred_seats)

    last_global_tick = max(all_snapshot_ticks) if all_snapshot_ticks else 0
    forts_damaged = 0
    forts_destroyed = 0
    for fkey, max_hp in fort_max_hp.items():
        owner = fkey[0]
        if friendly_owners and owner in friendly_owners:
            continue
        last_hp = fort_last_hp[fkey]
        last_seen = max(fort_seen_ticks[fkey])
        if last_hp < max_hp:
            forts_damaged += 1
        if last_global_tick > 0 and last_seen < last_global_tick:
            forts_destroyed += 1

    max_cat_disp = max(cat_max_disp.values(), default=0)
    total_ammo_spent = sum(cat_ammo_spent.values())
    max_bal_persist = 0
    bal_manned_and_persisted = False
    bal_manned_any = any(bal_manned.values())
    for key, t0 in bal_first_tick.items():
        persist = bal_last_tick[key] - t0
        if persist > max_bal_persist:
            max_bal_persist = persist
        if persist > int(min_ballista_persist_ticks) and bal_manned.get(key, False):
            bal_manned_and_persisted = True

    ai_errors = 0
    ucp_errors = 0
    for rec in outcomes or ():
        ai_errors += _extract_nonneg_int(
            rec, "ai_errors", "new_ai_run_errors", "ai_run_error_count"
        )
        ucp_errors += _extract_nonneg_int(
            rec, "ucp_errors", "new_ucp3_err_fatl", "ucp3_err_fatl_count"
        )
    for lp in ai_log_paths or ():
        if Path(lp).is_file():
            txt = Path(lp).read_text(encoding="utf-8", errors="replace")
            ai_errors += sum(
                1 for line in txt.splitlines() if "Das ging nicht" in line or "Traceback" in line
            )
    for lp in ucp_log_paths or ():
        if Path(lp).is_file():
            txt = Path(lp).read_text(encoding="utf-8", errors="replace")
            ucp_errors += sum(1 for line in txt.splitlines() if "ERR|" in line or "FATL|" in line)

    checks = {
        "catapult_displaced": max_cat_disp >= int(min_catapult_displacement),
        "catapult_spent_ammo": total_ammo_spent > 0,
        "enemy_fortification_damaged": (forts_damaged > 0 or forts_destroyed > 0),
        "tower_ballista_manned_and_persisted": bal_manned_and_persisted,
        "zero_truncated_archives": len(truncated_archives) == 0 and len(archives) > 0,
        "zero_errors": ai_errors == 0 and ucp_errors == 0,
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "metrics": {
            "max_catapult_displacement": max_cat_disp,
            "total_catapult_ammo_spent": total_ammo_spent,
            "fortifications_damaged": forts_damaged,
            "fortifications_destroyed": forts_destroyed,
            "max_ballista_persist_ticks": max_bal_persist,
            "ballista_manned_observed": bal_manned_any,
            "archives_checked": len(archives),
            "truncated_archives": truncated_archives,
            "ai_errors": ai_errors,
            "ucp_errors": ucp_errors,
        },
    }


# ---------------------------------------------------------------------------
# 8. Windows Non-Activating Window Placement & Live Execution Helpers
# ---------------------------------------------------------------------------


def _noactivate_startupinfo() -> subprocess.STARTUPINFO | None:
    if os.name != "nt":
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= 0x00000001  # STARTF_USESHOWWINDOW
    si.wShowWindow = 4  # SW_SHOWNOACTIVATE
    return si


def _find_crusader_hwnd(pid: int) -> int | None:
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found: list[int] = []

    def cb(hwnd: Any, _lparam: Any) -> bool:
        wpid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid and u32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, buf, 256)
            if "Crusader" in buf.value or buf.value == "Stronghold Crusader":
                found.append(int(hwnd))
                return False
        return True

    u32.EnumWindows(enum_proc(cb), 0)
    return found[0] if found else None


def _place_pid_window_async(
    pid: int, instance: str, timeout_s: float = 25.0
) -> threading.Thread | None:
    if os.name != "nt":
        return None
    pos = INSTANCE_WINDOW_POS.get(instance.lower())
    if pos is None:
        return None

    def _worker() -> None:
        x, y = pos
        u32 = ctypes.windll.user32
        prev_fg = u32.GetForegroundWindow()
        deadline = time.monotonic() + timeout_s
        flags = 0x0001 | 0x0004 | 0x0010  # SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
        while time.monotonic() < deadline:
            hwnd = _find_crusader_hwnd(pid)
            if hwnd is not None:
                u32.SetWindowPos(hwnd, 0, x, y, 0, 0, flags)
                for delay in (0.3, 0.9, 1.5):
                    time.sleep(delay)
                    u32.SetWindowPos(hwnd, 0, x, y, 0, 0, flags)
                if prev_fg and prev_fg != hwnd and u32.IsWindow(prev_fg):
                    u32.SetForegroundWindow(prev_fg)
                return
            time.sleep(WINDOW_POLL_INTERVAL_S)

    th = threading.Thread(target=_worker, daemon=True)
    th.start()
    return th


def _wait_for_log(
    log_path: Path, needles: tuple[str, ...], proc: subprocess.Popen[Any], timeout: float = 45.0
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        if log_path.is_file():
            txt = log_path.read_text(encoding="utf-8", errors="replace")
            if all(n in txt for n in needles):
                return True
        time.sleep(LOG_POLL_INTERVAL_S)
    return False


def _read_eye_safe(eye_path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(eye_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _resolve_instance_dir(instance: str) -> tuple[Path, str]:
    key = instance.strip().lower()
    if key == "hillclimb-vanilla":
        return UCP_ROOT / "Hillclimb-Vanilla", "vanilla"
    if key == "hillclimb-ascension":
        return UCP_ROOT / "Hillclimb-Ascension", "ascension"
    raise ValueError(
        f"Unsupported instance {instance!r}; expected hillclimb-vanilla or hillclimb-ascension"
    )


def _agent_to_ai_id(agent_id: str) -> int:
    for ai_id, name in SELFAWARE_AI_NAMES.items():
        if name.lower() == agent_id.strip().lower():
            return ai_id
    raise ValueError(f"Unknown Selfaware-AI league contestant: {agent_id!r}")


def _read_live_ausgleich(shc_mod: Any) -> int | None:
    try:
        vals = shc_mod.lesen([(ADDR_AUSGLEICH, 1)])
        if isinstance(vals, dict) and ADDR_AUSGLEICH in vals:
            raw = vals[ADDR_AUSGLEICH]
            if isinstance(raw, (list, tuple)) and raw:
                return int(raw[0])
            if isinstance(raw, int):
                return int(raw)
        if isinstance(vals, (list, tuple)) and vals:
            first = vals[0]
            if isinstance(first, (list, tuple)) and len(first) >= 2:
                return int(first[1])
            if isinstance(first, int):
                return int(first)
    except Exception:
        return None
    return None


def run_live_league_batch(
    *,
    instance: str,
    out_dir: Path,
    vs_path: Path | None = None,
    modes: Sequence[str] = ("1v1", "2v2", "ffa4"),
    max_matches: int = 40,
    max_ticks: int = 24000,
    match_timeout_s: float = 0.0,
    tempo: int = 240,
    target_p95: float = 75.0,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    until_local: str | None = None,
    permit_path: Path | None = None,
    base_seed: int | None = None,
    compact_ffa4: bool = False,
) -> dict[str, Any]:
    """Execute a live zero-restart governed league batch on Stronghold Crusader 1.41 + UCP3."""
    verify_existing_permit(permit_path)
    deadline = parse_local_deadline(until_local)
    inst_dir, balance_mode = _resolve_instance_dir(instance)
    if match_timeout_s <= 0.0:
        match_timeout_s = max(360.0, max_ticks / 40.0 + 120.0)

    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / "outcomes.jsonl"
    ratings_path = out_dir / "ratings.json"
    ai_log_path = out_dir / "ai_run_persistent.log"
    bridge = inst_dir / "ucp" / "villagestudio"
    log_path = inst_dir / "ucp3.log"
    err_log = inst_dir / "ucp3-error-log.log"
    eye_path = bridge / "eye.json"
    cfg_path = bridge / "selfaware_engine_config.json"
    stop_file = bridge / f"stop_ai_league_{os.getpid()}.flag"

    if vs_path is not None:
        os.environ["SELFAWARE_VILLAGE_STUDIO_PATH"] = str(vs_path)
    os.environ["SELFAWARE_WORKSPACE"] = str(REPO_ROOT)
    os.environ["SHC_INSTANZ"] = instance
    os.environ["SAMURAI_REQUIRE_NATIVE"] = "1"
    if str(REPO_ROOT / "src") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "src"))

    from selfaware.game.ucp import shc

    schedule = build_league_schedule(
        balance_mode,
        base_seed=base_seed,
        modes=modes,
        compact_ffa4=compact_ffa4,
    )[:max_matches]

    for stale in (log_path, err_log, eye_path, cfg_path, bridge / "seats.txt", stop_file):
        if stale.exists():
            try:
                stale.unlink()
            except OSError:
                pass
    (bridge / "befehl.json").write_text("{}", encoding="ascii")

    game_proc: subprocess.Popen[Any] | None = None
    ai_proc: subprocess.Popen[Any] | None = None
    ai_log_fp: Any = None
    channel: Any = None
    outcomes: list[MatchOutcome] = []
    quality_by_match_id: dict[str, dict[str, Any]] = {}
    launched_specs: list[MatchSpec] = []
    stopped_for_deadline = False

    try:
        channel = shc.share_channel()
        game_proc = subprocess.Popen(
            [
                str(inst_dir / "Stronghold Crusader.exe"),
                "--ucp-no-security",
                "--ucp-allow-multiple-instances",
                "--ucp-no-console",
            ],
            cwd=str(inst_dir),
        )
        _place_pid_window_async(game_proc.pid, instance)
        if not _wait_for_log(
            log_path,
            ("villagestudio aktiv", "Applied AI Options"),
            game_proc,
            timeout=45.0,
        ):
            raise RuntimeError(f"Game did not reach menu cleanly (rc={game_proc.poll()})")
        time.sleep(MENU_SETTLE_MEDIUM_S)
        if shc.zustand().get("ansicht") != shc.HAUPTMENUE:
            shc.menue()
        time.sleep(MENU_SETTLE_LONG_S)

        ai_env = dict(os.environ)
        ai_env["SAMURAI_REQUIRE_NATIVE"] = "1"
        ai_env["SAMURAI_LOGS"] = str(out_dir / "samurai_logs")
        (out_dir / "samurai_logs").mkdir(parents=True, exist_ok=True)
        ai_log_fp = ai_log_path.open("w", encoding="utf-8")
        ai_proc = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(REPO_ROOT / "ai" / "run.py"),
                "--attach",
                "--frozen",
                "--stop-file",
                str(stop_file),
                "--instance",
                instance,
                "--match-dir",
                str(out_dir / "match_records"),
            ],
            cwd=str(REPO_ROOT),
            env=ai_env,
            stdout=ai_log_fp,
            stderr=subprocess.STDOUT,
        )
        for _ in range(40):
            if (bridge / "seats.txt").is_file():
                break
            time.sleep(LOG_POLL_INTERVAL_S)

        prev_ucp_errs = 0
        prev_ai_errs = 0
        lb_re = re.compile(r"LAGEBILD Tick (\d+)")

        for spec in schedule:
            if is_past_deadline(deadline):
                stopped_for_deadline = True
                print(
                    f"[LIVE_BATCH:{balance_mode}] Reached --until-local deadline {until_local}; "
                    f"stopping cleanly before launching {spec.match_id}.",
                    flush=True,
                )
                break
            if game_proc.poll() is not None or ai_proc.poll() is not None:
                break

            launched_specs.append(spec)
            ordered_seats = sorted(spec.seats, key=lambda s: int(s.slot))
            seats = [int(s.slot) for s in ordered_seats]
            kis = [_agent_to_ai_id(s.agent_id) for s in ordered_seats]
            teams = [int(s.team) for s in ordered_seats]
            corners = [int(s.corner) + 1 for s in ordered_seats]
            startliste = [246] * 8
            for s_id, c_1b in zip(seats, corners, strict=True):
                startliste[c_1b - 1] = s_id - 1
            saat = derive_logik_saat(spec.seed)
            expected_partie_seed = saat["partie"]
            attempt_uid = f"{spec.match_id}:{uuid.uuid4().hex[:8]}"
            (bridge / "match_uid.txt").write_text(attempt_uid, encoding="utf-8")

            channel_failed = False
            try:
                if shc.zustand().get("ansicht") != shc.HAUPTMENUE:
                    shc.menue()
                shc.senden([{"kreuzzug": 2}])
                shc.until_screen(shc.LOBBY)
                shc.senden([{"knopf": "LobbyMenu_SkirmishTypeAndBalance", "nr": 1}])
                shc.senden(
                    [
                        {
                            "startGold": {
                                "mode": "normal",
                                "balance": "noAdvantage",
                                "gold": spec.start_gold,
                                "human": spec.start_gold,
                                "computer": spec.start_gold,
                                "fair": True,
                                "league": True,
                            },
                            "ausgleich": FAIR_AUSGLEICH_VALUE,
                            "fair": True,
                            "league": True,
                        }
                    ]
                )
                shc.senden([{"tempo": 40}])
                shc.senden(
                    [
                        {
                            "eigenesGefecht": True,
                            "selbstspiel": True,
                            "karte": spec.map_name.removesuffix(".map"),
                            "menschen": 1,
                            "gegner": len(kis),
                            "ki": kis[0],
                            "kis": kis,
                            "teams": teams,
                            "startliste": startliste,
                            "saat": saat,
                            "ausgleich": FAIR_AUSGLEICH_VALUE,
                            "startgueter": 1,
                            "fair": True,
                            "league": True,
                        }
                    ]
                )
            except Exception:
                channel_failed = True

            tick1_snap: dict[str, Any] | None = None
            last_snap: dict[str, Any] | None = None
            observed_ausgleich_mem: int | None = None
            elimination_ticks: dict[int, int] = {}
            cost_max = 0
            cost_samples: list[int] = []
            look_gaps: list[int] = []
            governor = TempoGovernor(
                initial_speed=min(tempo, 120 if len(kis) >= 4 else 180),
                min_speed=40,
                max_speed=tempo,
                target_p95=target_p95,
            )
            applied_tempo = 40
            tempo_set = False
            last_tempo_send = 0.0
            log_offset = log_path.stat().st_size if log_path.is_file() else 0
            prev_lb_tick: int | None = None
            ai_entered = False
            start_wall = time.monotonic()
            process_crashed = False
            wall_timed_out = False

            while not channel_failed:
                if time.monotonic() - start_wall >= match_timeout_s:
                    wall_timed_out = True
                    break
                if game_proc.poll() is not None or ai_proc.poll() is not None:
                    process_crashed = True
                    break
                snap = _read_eye_safe(eye_path)
                if (
                    snap
                    and snap.get("view") == 14
                    and snap.get("seed") == expected_partie_seed
                    and int(snap.get("tick", 0)) >= 1
                ):
                    t = int(snap["tick"])
                    if tick1_snap is None:
                        tick1_snap = snap
                        observed_ausgleich_mem = _read_live_ausgleich(shc)
                    if log_path.is_file():
                        try:
                            sz = log_path.stat().st_size
                            if sz > log_offset:
                                with log_path.open("rb") as lf:
                                    lf.seek(log_offset)
                                    chunk = lf.read(sz - log_offset).decode(
                                        "utf-8", errors="ignore"
                                    )
                                log_offset = sz
                                for m_lb in lb_re.finditer(chunk):
                                    lb_tick = int(m_lb.group(1))
                                    if not ai_entered and lb_tick <= t <= lb_tick + 250:
                                        ai_entered = True
                                    if (
                                        ai_entered
                                        and prev_lb_tick is not None
                                        and lb_tick > prev_lb_tick
                                    ):
                                        gap = lb_tick - prev_lb_tick
                                        look_gaps.append(gap)
                                        desired = governor.observe(gap)
                                        if (
                                            tempo_set
                                            and desired != applied_tempo
                                            and time.monotonic() - last_tempo_send >= 3.0
                                        ):
                                            try:
                                                shc.senden([{"tempo": desired}])
                                                applied_tempo = desired
                                                last_tempo_send = time.monotonic()
                                            except Exception:
                                                pass
                                    if ai_entered:
                                        prev_lb_tick = lb_tick
                        except OSError:
                            pass
                    if not tempo_set and ai_entered and t >= 4:
                        try:
                            shc.senden([{"tempo": governor.current_speed}])
                            applied_tempo = governor.current_speed
                            tempo_set = True
                            last_tempo_send = time.monotonic()
                        except Exception:
                            pass
                    for p in snap.get("players", ()):
                        sl = p.get("slot")
                        if (
                            sl in seats
                            and int(p.get("lord_killed_by", 0)) != 0
                            and sl not in elimination_ticks
                        ):
                            elimination_ticks[sl] = t
                    last_snap = snap
                    c = snap.get("cost") or {}
                    if isinstance(c.get("max"), int):
                        cost_max = max(cost_max, c["max"])
                    if isinstance(c.get("last"), int):
                        cost_samples.append(c["last"])
                    if snap.get("game_over") or t >= max_ticks:
                        break
                time.sleep(0.05 if tick1_snap is None else 0.15)

            elapsed = time.monotonic() - start_wall
            t1_audit = (
                audit_observed_provenance(
                    tick1_snap,
                    expected_match_uid=spec.match_id,
                    expected_attempt_uid=attempt_uid,
                    expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                    expected_seed=spec.seed,
                    expected_balance_mode=balance_mode,
                    observed_ausgleich_mem=observed_ausgleich_mem,
                )
                if tick1_snap is not None
                else ProvenanceAudit(ok=False, errors=("missing_tick1_snapshot",))
            )
            term_audit = (
                audit_observed_provenance(
                    last_snap,
                    expected_match_uid=spec.match_id,
                    expected_attempt_uid=attempt_uid,
                    expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                    expected_seed=spec.seed,
                    expected_balance_mode=balance_mode,
                    observed_ausgleich_mem=observed_ausgleich_mem,
                )
                if last_snap is not None
                else ProvenanceAudit(ok=False, errors=("missing_terminal_snapshot",))
            )
            termination = classify_termination(
                terminal_eye=last_snap,
                max_ticks=max_ticks,
                wall_timed_out=wall_timed_out,
                process_crashed=process_crashed,
                channel_failed=channel_failed,
                observation_invalid=not (t1_audit.ok and term_audit.ok),
            )

            log_txt = (
                log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
            )
            ucp_errs = [ln for ln in log_txt.splitlines() if "ERR|" in ln or "FATL|" in ln]
            new_ucp_errs = len(ucp_errs) - prev_ucp_errs
            prev_ucp_errs = len(ucp_errs)
            ai_log_fp.flush()
            ai_txt = (
                ai_log_path.read_text(encoding="utf-8", errors="replace")
                if ai_log_path.is_file()
                else ""
            )
            ai_errs = [
                ln for ln in ai_txt.splitlines() if "Das ging nicht" in ln or "Traceback" in ln
            ]
            new_ai_errs = len(ai_errs) - prev_ai_errs
            prev_ai_errs = len(ai_errs)
            p95_gap = round(percentile_p95(look_gaps), 1) if look_gaps else 0.0

            quality_by_match_id[spec.match_id] = {
                "ai_errors": new_ai_errs,
                "ucp_errors": new_ucp_errs,
                "p95_ticks_per_look": p95_gap,
            }

            outcome: MatchOutcome | None = None
            t1_res = None
            if tick1_snap is not None and last_snap is not None:
                honest_t1 = build_honest_artifact_snapshot(
                    tick1_snap,
                    observed_ausgleich=observed_ausgleich_mem,
                    expected_balance_mode=balance_mode,
                    freeze_learning=True,
                    observed_match_uid=spec.match_id,
                    observed_attempt_uid=attempt_uid,
                )
                t1_res = verify_tick1_resources(
                    honest_t1,
                    expected_gold=spec.start_gold,
                    active_slots=seats,
                    expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                    require_frozen_learning=True,
                    expected_teams=dict(zip(seats, teams, strict=True)),
                    expected_ai_types=dict(zip(seats, kis, strict=True)),
                    expected_map=spec.map_name,
                    expected_seed=spec.seed,
                    expected_balance_mode=balance_mode,
                    expected_match_id=spec.match_id,
                )
                honest_term = build_honest_artifact_snapshot(
                    last_snap,
                    observed_ausgleich=observed_ausgleich_mem,
                    expected_balance_mode=balance_mode,
                    observed_match_uid=spec.match_id,
                    observed_attempt_uid=attempt_uid,
                )
                outcome = match_outcome_from_live_artifacts(
                    spec,
                    t1_res,
                    honest_term,
                    elimination_ticks=elimination_ticks or None,
                    tick_cap_reached=(termination == TERMINATION_TICK_CAP),
                    timed_out=(termination == TERMINATION_WALL_TIMEOUT),
                    expected_tick_cap=max_ticks,
                )
                extra_meta = {
                    **dict(outcome.metadata),
                    "termination": termination,
                    "provenance_audit_ok": t1_audit.ok and term_audit.ok,
                    "provenance_audit_errors": list(t1_audit.errors + term_audit.errors),
                    "ai_errors": new_ai_errs,
                    "ucp_errors": new_ucp_errs,
                    "p95_ticks_per_look": p95_gap,
                }
                if termination == TERMINATION_CRASH and outcome.status in ("completed", "tick_cap"):
                    outcome = replace(outcome, status="crash", metadata=extra_meta)
                else:
                    outcome = replace(outcome, metadata=extra_meta)
                outcomes.append(outcome)

            row = {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "instance": instance,
                "balance_mode": balance_mode,
                "match_id": spec.match_id,
                "block_id": spec.block_id,
                "parent_block_id": spec.effective_parent_block_id,
                "mode": spec.mode,
                "gold": spec.start_gold,
                "seed": spec.seed,
                "termination": termination,
                "elapsed_s": round(elapsed, 2),
                "final_tick": last_snap.get("tick") if last_snap else 0,
                "game_over": last_snap.get("game_over") if last_snap else 0,
                "eye_cost_max_us": cost_max,
                "eye_cost_median_us": statistics.median(cost_samples) if cost_samples else 0,
                "final_tempo": applied_tempo,
                "p95_ticks_per_look": p95_gap,
                "new_ucp3_err_fatl": new_ucp_errs,
                "new_ai_run_errors": new_ai_errs,
                "provenance_audit_ok": t1_audit.ok and term_audit.ok,
                "provenance_audit_errors": list(t1_audit.errors + term_audit.errors),
                "tick1_ok": t1_res.ok if t1_res is not None else False,
                "status": outcome.status if outcome is not None else TERMINATION_CRASH,
                "teams": [list(t) for t in outcome.teams] if outcome is not None else [],
                "ranks": list(outcome.ranks) if outcome is not None else [],
            }
            with ledger_path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(row) + "\n")

            started_parents = {s.effective_parent_block_id for s in launched_specs}
            started_schedule = [
                s for s in schedule if s.effective_parent_block_id in started_parents
            ]
            governed = compute_governed_ratings(
                outcomes,
                expected_schedule=started_schedule if started_schedule else None,
                quality_by_match_id=quality_by_match_id,
                max_p95_ticks=max_p95_ticks,
                anchor_agent="SamurAI",
                require_three_order_ffa4=not compact_ffa4,
            )
            governed["balance_mode"] = balance_mode
            governed["stopped_for_deadline"] = stopped_for_deadline
            ratings_path.write_text(json.dumps(governed, indent=2), encoding="utf-8")

        started_parents = {s.effective_parent_block_id for s in launched_specs}
        started_schedule = [s for s in schedule if s.effective_parent_block_id in started_parents]
        governed = compute_governed_ratings(
            outcomes,
            expected_schedule=started_schedule if started_schedule else None,
            quality_by_match_id=quality_by_match_id,
            max_p95_ticks=max_p95_ticks,
            anchor_agent="SamurAI",
            require_three_order_ffa4=not compact_ffa4,
        )
        governed["balance_mode"] = balance_mode
        governed["stopped_for_deadline"] = stopped_for_deadline
        ratings_path.write_text(json.dumps(governed, indent=2), encoding="utf-8")
        return governed
    finally:
        if game_proc and game_proc.poll() is None:
            try:
                shc.menue()
                time.sleep(MENU_SETTLE_SHORT_S)
            except Exception:
                pass
        if ai_proc is not None:
            graceful_stop_ai(ai_proc, stop_file, timeout_s=DEFAULT_GRACEFUL_STOP_TIMEOUT_S)
        if channel is not None:
            try:
                channel.freigeben()
            except Exception:
                pass
        if game_proc and game_proc.poll() is None:
            game_proc.terminate()
            try:
                game_proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                game_proc.kill()
        if ai_log_fp is not None:
            try:
                ai_log_fp.close()
            except Exception:
                pass
        for src_log, dst_name in ((log_path, "ucp3.log"), (err_log, "ucp3-error-log.log")):
            if src_log.is_file():
                try:
                    shutil.copy2(src_log, out_dir / dst_name)
                except OSError:
                    pass


def run_live_gauntlet_batch(
    *,
    instance: str,
    out_dir: Path,
    vs_path: Path | None = None,
    stages: Sequence[str] | None = None,
    max_matches: int = 15,
    max_ticks: int = 24000,
    match_timeout_s: float = 0.0,
    tempo: int = 240,
    target_p95: float = 75.0,
    until_local: str | None = None,
    permit_path: Path | None = None,
    base_seed: int | None = None,
) -> dict[str, Any]:
    """Execute a live zero-restart 1vMany Vanilla-Retraced allied gauntlet batch."""
    verify_existing_permit(permit_path)
    deadline = parse_local_deadline(until_local)
    inst_dir, balance_mode = _resolve_instance_dir(instance)
    if match_timeout_s <= 0.0:
        match_timeout_s = max(360.0, max_ticks / 40.0 + 120.0)

    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / "gauntlet_outcomes.jsonl"
    bridge = inst_dir / "ucp" / "villagestudio"
    log_path = inst_dir / "ucp3.log"
    err_log = inst_dir / "ucp3-error-log.log"
    eye_path = bridge / "eye.json"
    cfg_path = bridge / "selfaware_engine_config.json"
    stop_file = bridge / f"stop_ai_gauntlet_{os.getpid()}.flag"

    if vs_path is not None:
        os.environ["SELFAWARE_VILLAGE_STUDIO_PATH"] = str(vs_path)
    os.environ["SELFAWARE_WORKSPACE"] = str(REPO_ROOT)
    os.environ["SHC_INSTANZ"] = instance
    os.environ["SAMURAI_REQUIRE_NATIVE"] = "1"
    if str(REPO_ROOT / "src") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "src"))

    from selfaware.game.ucp import shc

    schedule = build_gauntlet_schedule(balance_mode, base_seed=base_seed, stages=stages)[
        :max_matches
    ]

    for stale in (log_path, err_log, eye_path, cfg_path, bridge / "seats.txt", stop_file):
        if stale.exists():
            try:
                stale.unlink()
            except OSError:
                pass
    (bridge / "befehl.json").write_text("{}", encoding="ascii")

    game_proc: subprocess.Popen[Any] | None = None
    ai_proc: subprocess.Popen[Any] | None = None
    ai_log_fp: Any = None
    channel: Any = None
    active_personality: str | None = None
    rows_written: list[dict[str, Any]] = []
    stopped_for_deadline = False

    def stop_ai() -> None:
        nonlocal ai_proc, ai_log_fp, active_personality
        if ai_proc is not None:
            graceful_stop_ai(ai_proc, stop_file, timeout_s=DEFAULT_GRACEFUL_STOP_TIMEOUT_S)
        ai_proc = None
        active_personality = None
        if ai_log_fp is not None:
            try:
                ai_log_fp.close()
            except Exception:
                pass
        for src_log, dst_name in ((log_path, "ucp3.log"), (err_log, "ucp3-error-log.log")):
            if src_log.is_file():
                try:
                    shutil.copy2(src_log, out_dir / dst_name)
                except OSError:
                    pass
            ai_log_fp = None

    def ensure_ai(personality: str, pack_path: str) -> Path:
        nonlocal ai_proc, ai_log_fp, active_personality
        ai_log_path = out_dir / f"ai_run_{personality}.log"
        if ai_proc is not None and ai_proc.poll() is None and active_personality == personality:
            return ai_log_path
        stop_ai()
        ai_env = dict(os.environ)
        ai_env["SAMURAI_REQUIRE_NATIVE"] = "1"
        ai_env["SAMURAI_LOGS"] = str(out_dir / "samurai_logs")
        (out_dir / "samurai_logs").mkdir(parents=True, exist_ok=True)
        ai_log_fp = ai_log_path.open("a", encoding="utf-8")
        ai_proc = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(REPO_ROOT / "ai" / "run.py"),
                "--attach",
                "--frozen",
                "--stop-file",
                str(stop_file),
                "--instance",
                instance,
                "--slot",
                "1",
                "--seat-profile",
                f"1={pack_path}",
                "--match-dir",
                str(out_dir / "match_records"),
            ],
            cwd=str(REPO_ROOT),
            env=ai_env,
            stdout=ai_log_fp,
            stderr=subprocess.STDOUT,
        )
        for _ in range(50):
            if (bridge / "seats.txt").is_file():
                try:
                    if (bridge / "seats.txt").read_text(encoding="ascii").strip():
                        break
                except OSError:
                    pass
            time.sleep(SEAT_POLL_INTERVAL_S)
        active_personality = personality
        return ai_log_path

    try:
        channel = shc.share_channel()
        game_proc = subprocess.Popen(
            [
                str(inst_dir / "Stronghold Crusader.exe"),
                "--ucp-no-security",
                "--ucp-allow-multiple-instances",
                "--ucp-no-console",
            ],
            cwd=str(inst_dir),
        )
        _place_pid_window_async(game_proc.pid, instance)
        if not _wait_for_log(
            log_path,
            ("villagestudio aktiv", "Applied AI Options"),
            game_proc,
            timeout=45.0,
        ):
            raise RuntimeError(f"Game did not reach menu cleanly (rc={game_proc.poll()})")
        time.sleep(MENU_SETTLE_BRIEF_S)
        if shc.zustand().get("ansicht") != shc.HAUPTMENUE:
            shc.menue()
        time.sleep(MENU_SETTLE_MEDIUM_S)

        prev_ucp_errs = 0
        lb_re = re.compile(r"LAGEBILD Tick (\d+)")

        for spec in schedule:
            if is_past_deadline(deadline):
                stopped_for_deadline = True
                break
            if game_proc.poll() is not None:
                break

            match_id = spec["match_id"]
            personality = spec["personality"]
            gold = int(spec["gold"])
            enemy_kis = list(spec["enemy_kis"])
            n_enemies = len(enemy_kis)
            seats = list(range(1, 2 + n_enemies))
            teams = [1] + [2] * n_enemies
            corners = list(spec["corners"])
            seed = int(spec["seed"])
            ai_log_path = ensure_ai(personality, spec["pack_path"])
            prev_ai_lines = (
                len(ai_log_path.read_text(encoding="utf-8", errors="replace").splitlines())
                if ai_log_path.is_file()
                else 0
            )
            startliste = [246] * 8
            for s_id, c_1b in zip(seats, corners, strict=True):
                startliste[c_1b - 1] = s_id - 1
            saat = derive_logik_saat(seed)
            expected_partie_seed = saat["partie"]
            attempt_uid = f"{match_id}:{uuid.uuid4().hex[:8]}"
            (bridge / "match_uid.txt").write_text(attempt_uid, encoding="utf-8")

            channel_failed = False
            try:
                if shc.zustand().get("ansicht") != shc.HAUPTMENUE:
                    shc.menue()
                shc.senden([{"tempo": 40}])
                shc.senden([{"kreuzzug": 2}])
                shc.until_screen(shc.LOBBY)
                shc.senden([{"knopf": "LobbyMenu_SkirmishTypeAndBalance", "nr": 1}])
                shc.senden(
                    [
                        {
                            "startGold": {
                                "mode": "normal",
                                "balance": "noAdvantage",
                                "gold": gold,
                                "human": gold,
                                "computer": gold,
                                "fair": True,
                                "league": True,
                            },
                            "ausgleich": FAIR_AUSGLEICH_VALUE,
                            "fair": True,
                            "league": True,
                        }
                    ]
                )
                shc.senden(
                    [
                        {
                            "eigenesGefecht": True,
                            "selbstspiel": False,
                            "karte": str(spec["map"]).removesuffix(".map"),
                            "menschen": 1,
                            "gegner": n_enemies,
                            "ki": enemy_kis[0],
                            "kis": enemy_kis,
                            "mensch_teams": teams[:1],
                            "teams": teams[1:],
                            "startliste": startliste,
                            "saat": saat,
                            "ausgleich": FAIR_AUSGLEICH_VALUE,
                            "startgueter": 1,
                            "fair": True,
                            "league": True,
                        }
                    ]
                )
            except Exception:
                channel_failed = True

            tick1_snap: dict[str, Any] | None = None
            last_snap: dict[str, Any] | None = None
            observed_ausgleich_mem: int | None = None
            elim_ticks: dict[int, int] = {}
            peak_pop = 0
            peak_army = 0
            cost_max = 0
            cost_samples: list[int] = []
            look_gaps: list[int] = []
            governor = TempoGovernor(
                initial_speed=min(tempo, 180),
                min_speed=40,
                max_speed=tempo,
                target_p95=target_p95,
            )
            applied_tempo = 40
            tempo_set = False
            last_tempo_send = 0.0
            log_offset = log_path.stat().st_size if log_path.is_file() else 0
            prev_lb_tick: int | None = None
            ai_entered = False
            start_wall = time.monotonic()
            process_crashed = False
            wall_timed_out = False

            while not channel_failed:
                if time.monotonic() - start_wall >= match_timeout_s:
                    wall_timed_out = True
                    break
                if game_proc.poll() is not None or (
                    ai_proc is not None and ai_proc.poll() is not None
                ):
                    process_crashed = True
                    break
                snap = _read_eye_safe(eye_path)
                if (
                    snap
                    and snap.get("view") == 14
                    and snap.get("seed") == expected_partie_seed
                    and int(snap.get("tick", 0)) >= 1
                ):
                    t = int(snap["tick"])
                    if tick1_snap is None:
                        tick1_snap = snap
                        observed_ausgleich_mem = _read_live_ausgleich(shc)
                    if log_path.is_file():
                        try:
                            sz = log_path.stat().st_size
                            if sz > log_offset:
                                with log_path.open("rb") as lf:
                                    lf.seek(log_offset)
                                    chunk = lf.read(sz - log_offset).decode(
                                        "utf-8", errors="ignore"
                                    )
                                log_offset = sz
                                for m_lb in lb_re.finditer(chunk):
                                    lb_tick = int(m_lb.group(1))
                                    if not ai_entered and lb_tick <= t <= lb_tick + 250:
                                        ai_entered = True
                                    if (
                                        ai_entered
                                        and prev_lb_tick is not None
                                        and lb_tick > prev_lb_tick
                                    ):
                                        gap = lb_tick - prev_lb_tick
                                        look_gaps.append(gap)
                                        desired = governor.observe(gap)
                                        if (
                                            tempo_set
                                            and desired != applied_tempo
                                            and time.monotonic() - last_tempo_send >= 3.0
                                        ):
                                            try:
                                                shc.senden([{"tempo": desired}])
                                                applied_tempo = desired
                                                last_tempo_send = time.monotonic()
                                            except Exception:
                                                pass
                                    if ai_entered:
                                        prev_lb_tick = lb_tick
                        except OSError:
                            pass
                    if not tempo_set and ai_entered and t >= 4:
                        try:
                            shc.senden([{"tempo": governor.current_speed}])
                            applied_tempo = governor.current_speed
                            tempo_set = True
                            last_tempo_send = time.monotonic()
                        except Exception:
                            pass
                    last_snap = snap
                    c = snap.get("cost") or {}
                    if isinstance(c.get("max"), int):
                        cost_max = max(cost_max, c["max"])
                    if isinstance(c.get("last"), int):
                        cost_samples.append(c["last"])
                    for p in snap.get("players", ()):
                        sl = p.get("slot")
                        if sl == 1:
                            peak_pop = max(peak_pop, int(p.get("population", 0)))
                            peak_army = max(peak_army, int(p.get("army", 0)))
                        if (
                            sl in seats
                            and int(p.get("lord_killed_by", 0)) != 0
                            and sl not in elim_ticks
                        ):
                            elim_ticks[sl] = t
                    if snap.get("game_over") or t >= max_ticks:
                        break
                time.sleep(0.05 if tick1_snap is None else 0.15)

            elapsed = time.monotonic() - start_wall
            t1_audit = (
                audit_observed_provenance(
                    tick1_snap,
                    expected_match_uid=match_id,
                    expected_attempt_uid=attempt_uid,
                    expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                    expected_seed=seed,
                    expected_balance_mode=balance_mode,
                    observed_ausgleich_mem=observed_ausgleich_mem,
                )
                if tick1_snap is not None
                else ProvenanceAudit(ok=False, errors=("missing_tick1_snapshot",))
            )
            term_audit = (
                audit_observed_provenance(
                    last_snap,
                    expected_match_uid=match_id,
                    expected_attempt_uid=attempt_uid,
                    expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                    expected_seed=seed,
                    expected_balance_mode=balance_mode,
                    observed_ausgleich_mem=observed_ausgleich_mem,
                )
                if last_snap is not None
                else ProvenanceAudit(ok=False, errors=("missing_terminal_snapshot",))
            )
            termination = classify_termination(
                terminal_eye=last_snap,
                max_ticks=max_ticks,
                wall_timed_out=wall_timed_out,
                process_crashed=process_crashed,
                channel_failed=channel_failed,
                observation_invalid=not (t1_audit.ok and term_audit.ok),
            )

            p1_won = False
            enemies_eliminated = 0
            p1_killed = 0
            p1_lost = 0
            result_label = termination.upper()
            if last_snap is not None:
                by_s = {
                    p["slot"]: p for p in last_snap.get("players", ()) if p.get("slot") in seats
                }
                p1 = by_s.get(1, {})
                p1_killed = int(p1.get("troops_killed", 0))
                p1_lost = int(p1.get("troops_lost", 0))
                enemies_eliminated = sum(
                    1 for s in seats[1:] if int(by_s.get(s, {}).get("lord_killed_by", 0)) != 0
                )
                if termination == TERMINATION_COMPLETED:
                    p1_won = int(p1.get("winning_team", 0)) == 1 or (
                        int(p1.get("lord_killed_by", 0)) == 0 and enemies_eliminated == n_enemies
                    )
                    result_label = "WIN" if p1_won else "LOSS"

            log_txt = (
                log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
            )
            ucp_errs = [ln for ln in log_txt.splitlines() if "ERR|" in ln or "FATL|" in ln]
            new_ucp_errs = len(ucp_errs) - prev_ucp_errs
            prev_ucp_errs = len(ucp_errs)
            if ai_log_fp is not None:
                ai_log_fp.flush()
            ai_lines = (
                ai_log_path.read_text(encoding="utf-8", errors="replace").splitlines()[
                    prev_ai_lines:
                ]
                if ai_log_path.is_file()
                else []
            )
            new_ai_errs = sum(1 for ln in ai_lines if "Das ging nicht" in ln or "Traceback" in ln)
            p95_gap = round(percentile_p95(look_gaps), 1) if look_gaps else 0.0

            row = {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "instance": instance,
                "balance_mode": balance_mode,
                "match_id": match_id,
                "tag": spec["tag"],
                "personality": personality,
                "gold": gold,
                "seed": seed,
                "n_enemies": n_enemies,
                "enemy_names": spec["enemy_names"],
                "termination": termination,
                "result": result_label,
                "p1_won": p1_won,
                "enemies_eliminated": enemies_eliminated,
                "elim_ticks": elim_ticks,
                "final_tick": last_snap.get("tick") if last_snap else 0,
                "elapsed_s": round(elapsed, 2),
                "peak_pop": peak_pop,
                "peak_army": peak_army,
                "troops_killed": p1_killed,
                "troops_lost": p1_lost,
                "eye_cost_max_us": cost_max,
                "eye_cost_median_us": statistics.median(cost_samples) if cost_samples else 0,
                "final_tempo": applied_tempo,
                "p95_ticks_per_look": p95_gap,
                "new_ucp3_err_fatl": new_ucp_errs,
                "new_ai_run_errors": new_ai_errs,
                "provenance_audit_ok": t1_audit.ok and term_audit.ok,
                "provenance_audit_errors": list(t1_audit.errors + term_audit.errors),
            }
            rows_written.append(row)
            with ledger_path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(row) + "\n")

        term_counts: dict[str, int] = defaultdict(int)
        for r in rows_written:
            term_counts[r["termination"]] += 1
        return {
            "balance_mode": balance_mode,
            "matches_run": len(rows_written),
            "wins": sum(1 for r in rows_written if r["p1_won"]),
            "termination_counts": dict(sorted(term_counts.items())),
            "stopped_for_deadline": stopped_for_deadline,
        }
    finally:
        if game_proc and game_proc.poll() is None:
            try:
                shc.menue()
                time.sleep(MENU_SETTLE_SHORT_S)
            except Exception:
                pass
        stop_ai()
        if channel is not None:
            try:
                channel.freigeben()
            except Exception:
                pass
        if game_proc and game_proc.poll() is None:
            game_proc.terminate()
            try:
                game_proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                game_proc.kill()
        for src_log, dst_name in ((log_path, "ucp3.log"), (err_log, "ucp3-error-log.log")):
            if src_log.is_file():
                try:
                    shutil.copy2(src_log, out_dir / dst_name)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# 9. CLI Entrypoint
# ---------------------------------------------------------------------------


def _load_outcomes_from_jsonl(
    ledger_path: Path,
) -> tuple[list[MatchOutcome], dict[str, dict[str, Any]]]:
    outcomes: list[MatchOutcome] = []
    quality: dict[str, dict[str, Any]] = {}
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        mid = str(row["match_id"])
        quality[mid] = {
            "ai_errors": row.get("new_ai_run_errors", row.get("ai_errors", 0)),
            "ucp_errors": row.get("new_ucp3_err_fatl", row.get("ucp_errors", 0)),
            "p95_ticks_per_look": row.get("p95_ticks_per_look"),
        }
        teams = tuple(tuple(str(a) for a in t) for t in row.get("teams", ()))
        ranks = tuple(int(r) for r in row.get("ranks", ()))
        if not teams or len(teams) != len(ranks):
            continue
        outcomes.append(
            MatchOutcome(
                match_id=mid,
                block_id=str(row.get("block_id", mid)),
                parent_block_id=str(row.get("parent_block_id", row.get("block_id", mid))),
                mode=str(row.get("mode", "1v1")),
                balance=str(row.get("balance_mode", "vanilla")),
                start_gold=int(row.get("gold", 0)),
                map_name=str(row.get("map", "Green Haven.map")),
                split=str(row.get("split", "selection")),
                teams=teams,
                ranks=ranks,
                duration_ticks=int(row.get("final_tick", 0)),
                status=str(row.get("status", TERMINATION_CRASH)),
                metadata={
                    "provenance": "live",
                    "termination": row.get("termination", row.get("status")),
                    "seed": row.get("seed"),
                },
            )
        )
    return outcomes, quality


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tools.league.live_batch",
        description="Governed live Stronghold Crusader league & gauntlet batch runner.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_league = sub.add_parser("league", help="Run governed live selbstspiel league batch")
    p_league.add_argument(
        "--instance", required=True, choices=("hillclimb-vanilla", "hillclimb-ascension")
    )
    p_league.add_argument("--out-dir", required=True, type=Path)
    p_league.add_argument("--vs-path", type=Path, default=None)
    p_league.add_argument("--modes", default="1v1,2v2,ffa4")
    p_league.add_argument("--max-matches", type=int, default=40)
    p_league.add_argument("--max-ticks", type=int, default=24000)
    p_league.add_argument("--match-timeout-s", type=float, default=0.0)
    p_league.add_argument("--tempo", type=int, default=240)
    p_league.add_argument("--target-p95", type=float, default=75.0)
    p_league.add_argument("--max-p95-ticks", type=float, default=DEFAULT_MAX_P95_TICKS)
    p_league.add_argument(
        "--until-local", default=None, help="Stop cleanly before HH:MM local time"
    )
    p_league.add_argument("--base-seed", type=int, default=None)
    p_league.add_argument("--compact-ffa4", action="store_true")

    p_gauntlet = sub.add_parser("gauntlet", help="Run governed live 1vMany VR gauntlet batch")
    p_gauntlet.add_argument(
        "--instance", required=True, choices=("hillclimb-vanilla", "hillclimb-ascension")
    )
    p_gauntlet.add_argument("--out-dir", required=True, type=Path)
    p_gauntlet.add_argument("--vs-path", type=Path, default=None)
    p_gauntlet.add_argument("--stages", default="")
    p_gauntlet.add_argument("--max-matches", type=int, default=15)
    p_gauntlet.add_argument("--max-ticks", type=int, default=24000)
    p_gauntlet.add_argument("--match-timeout-s", type=float, default=0.0)
    p_gauntlet.add_argument("--tempo", type=int, default=240)
    p_gauntlet.add_argument("--target-p95", type=float, default=75.0)
    p_gauntlet.add_argument(
        "--until-local", default=None, help="Stop cleanly before HH:MM local time"
    )
    p_gauntlet.add_argument("--base-seed", type=int, default=None)

    p_rate = sub.add_parser(
        "rate", help="Compute governed Plackett-Luce ratings from a JSONL ledger"
    )
    p_rate.add_argument("--ledger", required=True, type=Path)
    p_rate.add_argument("--max-p95-ticks", type=float, default=DEFAULT_MAX_P95_TICKS)
    p_rate.add_argument("--anchor", default="SamurAI")
    p_rate.add_argument("--resamples", type=int, default=1000)

    p_siege = sub.add_parser(
        "verify-siege", help="Verify live siege acceptance criteria on match records"
    )
    p_siege.add_argument("--match-dir", required=True, type=Path)
    p_siege.add_argument("--seat", type=int, default=None)
    p_siege.add_argument("--min-catapult-displacement", type=int, default=15)
    p_siege.add_argument("--min-ballista-persist-ticks", type=int, default=1200)

    args = parser.parse_args(argv)
    if args.command == "league":
        modes = [m.strip() for m in args.modes.split(",") if m.strip()]
        summary = run_live_league_batch(
            instance=args.instance,
            out_dir=args.out_dir,
            vs_path=args.vs_path,
            modes=modes,
            max_matches=args.max_matches,
            max_ticks=args.max_ticks,
            match_timeout_s=args.match_timeout_s,
            tempo=args.tempo,
            target_p95=args.target_p95,
            max_p95_ticks=args.max_p95_ticks,
            until_local=args.until_local,
            base_seed=args.base_seed,
            compact_ffa4=args.compact_ffa4,
        )
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "gauntlet":
        stages = [s.strip() for s in args.stages.split(",") if s.strip()]
        summary = run_live_gauntlet_batch(
            instance=args.instance,
            out_dir=args.out_dir,
            vs_path=args.vs_path,
            stages=stages or None,
            max_matches=args.max_matches,
            max_ticks=args.max_ticks,
            match_timeout_s=args.match_timeout_s,
            tempo=args.tempo,
            target_p95=args.target_p95,
            until_local=args.until_local,
            base_seed=args.base_seed,
        )
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "rate":
        outcomes, quality = _load_outcomes_from_jsonl(args.ledger)
        summary = compute_governed_ratings(
            outcomes,
            quality_by_match_id=quality,
            max_p95_ticks=args.max_p95_ticks,
            anchor_agent=args.anchor,
            n_resamples=args.resamples,
        )
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "verify-siege":
        report = verify_siege_acceptance(
            args.match_dir,
            seat=args.seat,
            min_catapult_displacement=args.min_catapult_displacement,
            min_ballista_persist_ticks=args.min_ballista_persist_ticks,
        )
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
