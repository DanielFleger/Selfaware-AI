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
import contextlib
import ctypes
import datetime
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import zlib
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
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
    UT_LORD,
    UT_S_BALLISTA,
    UT_S_CATAPULT,
    UT_S_TREBUCHET,
    VANILLA,
)
from ai.mind.profile import validate_pack
from tools.league.ratings import (
    DEFAULT_ANCHOR_AGENT,
    DEFAULT_ANCHOR_RATING,
    MatchOutcome,
    filter_complete_parent_blocks_detailed,
    fit_mle_plackett_luce,
    merge_metrics_worst_case,
    paired_block_bootstrap_ci,
    validate_competitive_outcome_eligibility,
)
from tools.league.schedule import (
    BALANCES,
    FFA4_THREE_ORDER_PERMS,
    HOLDOUT_MAPS_1V1,
    MatchSpec,
    SeatAssignment,
    check_promotion_schedule_feasibility,
    validate_modes,
    validate_split,
)
from tools.league.verify_install import (
    resolve_canonical_balance_hashes,
    resolve_canonical_map_hashes,
    run_competitive_preflight,
)
from tools.league.worker_runner import (
    FAIR_AUSGLEICH_VALUE,
    TICK1_MAX_TICK,
    TempoGovernor,
    _extract_slot_gold,
    _validate_unscheduled_player_row,
    derive_logik_saat,
    match_outcome_from_live_artifacts,
    normalize_eye_game_over,
    percentile_p95,
    seed_matches_spec,
    verify_tick1_resources,
)
from tools.ucp_series.yaml_codec import parse_yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
_REAL_POPEN = subprocess.Popen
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
DEFAULT_MAX_LOOK_GAP_TICKS = 2500.0
DEFAULT_MAX_BLIND_SHARE = 0.50
DEFAULT_LEAGUE_MAX_MATCHES = 16
DEFAULT_LEAGUE_MAP = "Green Haven.map"
SEAT_MANIFEST_FILENAME = "seat_acquisition_manifest.json"
SEAT_MANIFEST_SCHEMA = "selfaware-seat-manifest.v1"
ATTEMPT_MANIFEST_SCHEMA = "selfaware-attempt-manifest.v1"
DEFAULT_GRACEFUL_STOP_TIMEOUT_S = 20.0
WINDOW_POLL_INTERVAL_S = 0.05
LOG_POLL_INTERVAL_S = 0.25
SEAT_POLL_INTERVAL_S = 0.1
MENU_SETTLE_BRIEF_S = 0.5
MENU_SETTLE_SHORT_S = 1.0
MENU_SETTLE_MEDIUM_S = 1.5
MENU_SETTLE_LONG_S = 2.0

_AI_ERROR_RE = re.compile(
    r"(?:das\s+ging\s+nicht|ging\s+nicht|\btraceback\b|\b[a-z0-9_]*error\s*:|\bexception\s*:|"
    r"\b(?:key|index|value|type|attribute|runtime|name|zerodivision|assertion|os|io|memory|recursion)error\b)",
    re.IGNORECASE,
)
_AI_HALT_RE = re.compile(r"(?:\bHALT\b|(?i:hält\s+an|haelt\s+an|not_stamped))")


def count_ai_log_errors_and_halts(log_text: str | Sequence[str]) -> tuple[int, int]:
    """Count AI error lines (`ging nicht`, `Traceback`, `*Error:`, `Exception:`) and
    HALT lines (`\\bHALT\\b`, `hält an`, `haelt an`, `not_stamped`) in AI log text."""
    lines = log_text.splitlines() if isinstance(log_text, str) else list(log_text)
    err_count = 0
    halt_count = 0
    for line in lines:
        if _AI_ERROR_RE.search(line):
            err_count += 1
        if _AI_HALT_RE.search(line):
            halt_count += 1
    return err_count, halt_count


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

LOBBY_SLOT_TO_AI_ID: Mapping[str, int] = {
    "rat": 1,
    "snake": 2,
    "pig": 3,
    "wolf": 4,
    "saladin": 5,
    "caliph": 6,
    "sultan": 7,
    "richard": 8,
    "frederick": 9,
    "phillip": 10,
    "wazir": 11,
    "emir": 12,
    "nizar": 13,
    "sheriff": 14,
    "marshal": 15,
    "abbot": 16,
}

# Non-built-in SHC AI IDs available for custom packs in league matches.
_FREE_CUSTOM_AI_IDS: tuple[int, ...] = (6, 7, 3, 9, 10, 11, 13, 14, 15, 1, 2)

PACK_PATHS: Mapping[str, Path] = {
    "SamurAI": REPO_ROOT / "ai" / "personalities" / "assassin_raider" / "ai.json",
    "EcoBoomer": REPO_ROOT / "ai" / "personalities" / "eco_boomer" / "ai.json",
    "SiegeFortress": REPO_ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json",
    "Sovereign": REPO_ROOT / "ai" / "personalities" / "sovereign" / "ai.json",
    "Quartermaster": REPO_ROOT / "ai" / "personalities" / "quartermaster" / "ai.json",
}


def _run_git_bytes(root: Path, *git_args: str, timeout: float = 15.0) -> tuple[int, bytes]:
    """Run a read-only `git` command using the unpatched `subprocess.Popen`."""
    with _REAL_POPEN(
        ["git", "-C", str(root), *git_args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        out, _err = proc.communicate(timeout=timeout)
        return int(proc.returncode or 0), out or b""


_UNTRACKED_SOURCE_PREFIXES: tuple[str, ...] = ("ai/", "src/", "tools/", "bridge/", "crates/")


def collect_code_provenance(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Collect git HEAD, dirty state, and deterministic code hash for provenance auditing.

    Detects ALL tracked modifications plus any untracked source files under
    `ai/`, `src/`, `tools/`, `bridge/`, or `crates/` (while ignoring untracked scratch/output
    artifacts outside source trees). Fails closed (`git_dirty=True`) if git inspection fails.
    """
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT
    git_head: str | None = None
    dirty_files: list[str] = []
    untracked_source_paths: list[str] = []
    git_dirty = True
    diff_bytes = b""

    try:
        status_rc, status_raw = _run_git_bytes(
            root,
            "-c",
            "core.quotePath=false",
            "status",
            "--porcelain=v2",
            "--branch",
            "--untracked-files=all",
            "-z",
        )
        if status_rc == 0:
            tokens = status_raw.split(b"\x00")
            idx = 0
            while idx < len(tokens):
                raw_tok = tokens[idx]
                idx += 1
                if not raw_tok:
                    continue
                ln = raw_tok.decode("utf-8", errors="replace")
                if ln.startswith("# branch.oid "):
                    oid = ln[len("# branch.oid ") :].strip()
                    if oid and oid != "(initial)":
                        git_head = oid
                elif ln.startswith("#"):
                    continue
                elif ln.startswith("? "):
                    rel_path = ln[2:].replace("\\", "/")
                    if rel_path.startswith(_UNTRACKED_SOURCE_PREFIXES):
                        dirty_files.append(ln)
                        untracked_source_paths.append(rel_path)
                elif ln.startswith("2 "):
                    # Porcelain v2 `-z` rename/copy records emit a second NUL-delimited origPath.
                    orig = ""
                    if idx < len(tokens):
                        orig = tokens[idx].decode("utf-8", errors="replace")
                        idx += 1
                    dirty_files.append(f"{ln}\t{orig}" if orig else ln)
                elif ln.strip():
                    dirty_files.append(ln)
            if git_head is None:
                head_rc, head_raw = _run_git_bytes(root, "rev-parse", "HEAD")
                head_txt = head_raw.decode("utf-8", errors="replace").strip()
                if head_rc == 0 and head_txt:
                    git_head = head_txt
            if git_head is not None:
                git_dirty = bool(dirty_files)
                if git_dirty:
                    diff_rc, diff_raw = _run_git_bytes(root, "diff", "HEAD", "--")
                    if diff_rc == 0:
                        diff_bytes = diff_raw
    except (OSError, subprocess.SubprocessError):
        git_dirty = True

    if not git_dirty and git_head is not None:
        code_hash = git_head
    else:
        h = hashlib.sha256()
        h.update(f"{git_head or 'unknown'}\n".encode())
        for entry in dirty_files:
            h.update((entry + "\n").encode("utf-8", errors="replace"))
        h.update(diff_bytes)
        for rel_path in sorted(untracked_source_paths):
            fpath = root / rel_path
            if fpath.is_file():
                try:
                    h.update(f"\n--- UNTRACKED {rel_path} ---\n".encode("utf-8", errors="replace"))
                    h.update(fpath.read_bytes())
                except OSError:
                    pass
        code_hash = h.hexdigest()

    return {
        "repo_root": str(root),
        "git_head": git_head,
        "git_dirty": bool(git_dirty),
        "code_hash": code_hash,
        "dirty_files": dirty_files,
    }


def _collect_and_enforce_runtime_provenance(
    repo_root: Path | str | None,
    *,
    frozen: bool,
    allow_dirty: bool,
) -> dict[str, Any]:
    """Always inspect and enforce clean-tree provenance on the executing runtime checkout (`REPO_ROOT`),
    plus any explicit `repo_root` when distinct, so a clean decoy `--repo-root` can never bypass a
    dirty executing checkout."""
    runtime_prov = collect_code_provenance(REPO_ROOT)
    enforce_frozen_clean_tree(runtime_prov, frozen=frozen, allow_dirty=allow_dirty)
    if repo_root is not None and Path(repo_root).resolve() != REPO_ROOT.resolve():
        requested_prov = collect_code_provenance(repo_root)
        enforce_frozen_clean_tree(requested_prov, frozen=frozen, allow_dirty=allow_dirty)
    return runtime_prov


def enforce_frozen_clean_tree(
    code_provenance: Mapping[str, Any],
    *,
    frozen: bool = True,
    allow_dirty: bool = False,
) -> None:
    """Fail closed when launching a `--frozen` competitive batch on a dirty tracked git tree."""
    if not frozen or allow_dirty:
        return
    if code_provenance.get("git_dirty", True):
        head = code_provenance.get("git_head") or "unknown"
        dirty = list(code_provenance.get("dirty_files") or ())
        preview = ", ".join(dirty[:5]) + (" ..." if len(dirty) > 5 else "")
        raise ValueError(
            f"Refusing --frozen competitive run on dirty tracked git worktree "
            f"(head={head}, dirty={preview or 'git_unavailable'}); commit/stash tracked changes "
            f"or pass allow_dirty=True / --allow-dirty for offline tests."
        )


def _parse_pack_args(raw_packs: Sequence[str | Path] | None) -> list[str]:
    out: list[str] = []
    for item in raw_packs or ():
        if isinstance(item, Path):
            cleaned = str(item).strip()
            if cleaned:
                out.append(cleaned)
            continue
        raw_str = str(item).strip()
        if not raw_str:
            continue
        # Only split on commas when the raw string itself is not an existing file path.
        if "," in raw_str and not Path(raw_str).is_file():
            for part in raw_str.split(","):
                p_clean = part.strip()
                if p_clean:
                    out.append(p_clean)
        else:
            out.append(raw_str)
    return out


def _normalize_map_name(map_name: str | None) -> str:
    """Normalize a user-supplied map name (`Green Haven` or `Green Haven.map`) to `<Name>.map`."""
    cleaned = str(map_name or "").strip()
    if not cleaned:
        return DEFAULT_LEAGUE_MAP
    if not cleaned.lower().endswith(".map"):
        return f"{cleaned}.map"
    return cleaned


def _materialize_author_pack(
    pack: Any,
    op_policy: Mapping[str, Any] | None = None,
    *,
    cache_dir: Path | None = None,
) -> Path:
    """Write a compiled, validated `ai-pack.v2` JSON (plus sibling `operation_policy.json` when
    present) to a deterministic per-pack directory outside git so `ai/run.py` loads both."""
    pack_dict = pack.to_dict()
    policy_dict = dict(op_policy) if isinstance(op_policy, Mapping) else None
    canonical = json.dumps(
        {"pack": pack_dict, "operation_policy": policy_dict},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()[:16]
    safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(pack.id or "author")).strip("_") or "author"
    root = (
        Path(cache_dir)
        if cache_dir is not None
        else (Path(tempfile.gettempdir()) / "selfaware_compiled_packs")
    )
    pack_dir = (root / f"{safe_id}.{digest}").resolve()
    pack_dir.mkdir(parents=True, exist_ok=True)
    target = pack_dir / "ai.json"
    rendered = json.dumps(pack_dict, indent=2) + "\n"
    if not target.is_file() or target.read_text(encoding="utf-8") != rendered:
        tmp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
        tmp.write_text(rendered, encoding="utf-8")
        tmp.replace(target)
    policy_path = pack_dir / "operation_policy.json"
    if policy_dict is not None:
        pol_rendered = json.dumps(policy_dict, indent=2) + "\n"
        if not policy_path.is_file() or policy_path.read_text(encoding="utf-8") != pol_rendered:
            ptmp = policy_path.with_name(f"{policy_path.name}.{os.getpid()}.tmp")
            ptmp.write_text(pol_rendered, encoding="utf-8")
            ptmp.replace(policy_path)
    elif policy_path.is_file():
        policy_path.unlink()
    return target


def _resolve_league_packs(
    packs: Sequence[str | Path] | None,
    *,
    cache_dir: Path | None = None,
) -> tuple[list[str], dict[str, Path], dict[str, int]]:
    """Resolve optional league `--pack` entries (`ai-pack.v2` or `strategy-author.v1`) into
    `(labels, custom_pack_paths, custom_ai_ids)`."""
    labels: list[str] = []
    seen_paths: dict[str, Path] = {}
    custom_paths: dict[str, Path] = {}
    custom_ai_ids: dict[str, int] = {}
    used_ai_ids: set[int] = set(SELFAWARE_AI_NAMES.keys())
    builtin_resolved = {bp.resolve() for bp in PACK_PATHS.values()}

    for entry in _parse_pack_args(packs):
        label, resolved = resolve_pack_path(entry, cache_dir=cache_dir)
        low_key = label.lower()
        prev = seen_paths.get(low_key)
        if prev is not None:
            if prev.resolve() != resolved.resolve():
                raise ValueError(
                    f"Duplicate league pack label {label!r} pointing to different files: "
                    f"{prev} vs {resolved}"
                )
            continue
        seen_paths[low_key] = resolved
        labels.append(label)
        if resolved.resolve() not in builtin_resolved:
            custom_paths[label] = resolved
            payload = json.loads(resolved.read_text(encoding="utf-8"))
            validated = validate_pack(payload)
            preferred_id = LOBBY_SLOT_TO_AI_ID.get(str(validated.lobby_slot).strip().lower())
            if preferred_id is not None and preferred_id not in used_ai_ids:
                assigned_id = preferred_id
            else:
                assigned_id = next(
                    (aid for aid in _FREE_CUSTOM_AI_IDS if aid not in used_ai_ids), None
                )
                if assigned_id is None:
                    raise ValueError(
                        f"Exhausted free SHC AI character IDs while assigning custom pack {label!r}"
                    )
            used_ai_ids.add(assigned_id)
            custom_ai_ids[label] = assigned_id

    return labels, custom_paths, custom_ai_ids


def resolve_pack_path(
    personality_or_path: str | Path,
    *,
    cache_dir: Path | None = None,
) -> tuple[str, Path]:
    """Resolve a built-in personality name (`PACK_PATHS`) or an explicit `ai-pack.v2` /
    `strategy-author.v1` JSON path.

    Validates explicit files fail-closed via `tools.creator.load_pack_or_author`, compiles
    `strategy-author.v1` inputs into a deterministic validated `ai-pack.v2` cache file (stripping
    and preserving creator-level `lobby_slot`), and rejects custom packs whose label collides
    case-insensitively with a built-in personality name.
    """
    raw = str(personality_or_path).strip()
    if not raw:
        raise ValueError("Empty personality name or ai-pack.v2 / strategy-author.v1 path")
    cand = Path(personality_or_path)
    is_explicit_path = (
        isinstance(personality_or_path, Path)
        or "/" in raw
        or "\\" in raw
        or raw.lower().endswith(".json")
        or cand.is_file()
    )
    if not is_explicit_path:
        if raw in PACK_PATHS:
            return raw, PACK_PATHS[raw]
        low = raw.lower()
        for name, built_in_path in PACK_PATHS.items():
            if name.lower() == low:
                return name, built_in_path
    if not cand.is_file():
        raise ValueError(
            f"Unknown personality {personality_or_path!r} (not in {sorted(PACK_PATHS)} "
            f"and file does not exist)"
        )
    resolved_cand = cand.resolve()
    for name, built_in_path in PACK_PATHS.items():
        if resolved_cand == built_in_path.resolve():
            return name, built_in_path

    from tools.creator import AUTHOR_SCHEMA_VERSION, load_pack_or_author

    try:
        pack, op_policy, src_fmt = load_pack_or_author(resolved_cand)
    except ValueError as exc:
        raise ValueError(f"Invalid ai-pack.v2 / strategy-author.v1 file {cand}: {exc}") from exc

    label = str(pack.name or pack.id or cand.stem).strip() or cand.stem
    builtin_by_lower = {name.lower(): name for name in PACK_PATHS}
    if label.lower() in builtin_by_lower:
        reserved = builtin_by_lower[label.lower()]
        raise ValueError(
            f"Custom pack {cand} uses reserved built-in personality name {label!r} "
            f"(collides with built-in {reserved!r}); rename the custom pack cleanly."
        )
    if src_fmt == AUTHOR_SCHEMA_VERSION:
        compiled_path = _materialize_author_pack(pack, op_policy=op_policy, cache_dir=cache_dir)
        return label, compiled_path
    return label, resolved_cand


_CAP_MARGIN_UNIT_VALUES: Mapping[int, float] = {
    **{int(uid): float(cost) for uid, cost in VANILLA.unit_gold_cost.items()},
    22: 43.0,  # UT_E_ARCHER (12g + bow)
    23: 78.0,  # UT_E_XBOW (20g + xbow + leather)
    24: 28.0,  # UT_E_SPEAR (8g + spear)
    25: 114.0,  # UT_E_PIKE (20g + pike + armor)
    26: 103.0,  # UT_E_MACE (20g + mace + leather)
    27: 156.0,  # UT_E_SWORD (40g + sword + armor)
    28: 196.0,  # UT_E_KNIGHT (40g + sword + armor + horse)
    39: 150.0,  # UT_S_CATAPULT
    40: 150.0,  # UT_S_TREBUCHET
    41: 50.0,  # UT_S_MANGONEL
    58: 150.0,  # UT_S_TOWER
    59: 150.0,  # UT_S_BATTERINGRAM
    60: 25.0,  # UT_S_SHIELD
    61: 50.0,  # UT_S_BALLISTA
    77: 150.0,  # UT_S_FBALLISTA
}
_CAP_MARGIN_COMBAT_UNITS: frozenset[int] = frozenset(
    {
        5,
        22,
        23,
        24,
        25,
        26,
        27,
        28,
        29,
        30,
        37,
        39,
        40,
        41,
        58,
        59,
        60,
        61,
        70,
        71,
        72,
        73,
        74,
        75,
        76,
        77,
    }
)


def compute_cap_margin_diagnostics(
    terminal_snap: Mapping[str, Any] | None,
    seat_assignments: Sequence[Mapping[str, Any]] | Sequence[int],
) -> dict[str, Any]:
    """Compute purely diagnostic non-Elo margin metrics for tick-cap draws.

    NEVER alters official match ranks or Plackett-Luce Elo (official tick-cap ranks remain draw).
    """
    seats: list[int] = []
    label_by_seat: dict[int, str] = {}
    team_by_seat: dict[int, int] = {}
    for item in seat_assignments:
        if isinstance(item, Mapping) and "slot" in item:
            sl = int(item["slot"])
            seats.append(sl)
            label_by_seat[sl] = str(item.get("agent_id", f"seat_{sl}"))
            team_by_seat[sl] = int(item.get("team", sl))
        else:
            sl = int(item)
            seats.append(sl)
            label_by_seat[sl] = f"seat_{sl}"
            team_by_seat[sl] = sl
    seats = sorted(dict.fromkeys(seats))

    lord_hp_by_seat: dict[str, int] = {}
    army_value_by_seat: dict[str, float] = {}
    economy_score_by_seat: dict[str, float] = {}

    if not isinstance(terminal_snap, Mapping) or not seats:
        return {
            "non_elo_diagnostic": True,
            "lord_hp_by_seat": lord_hp_by_seat,
            "army_value_by_seat": army_value_by_seat,
            "economy_score_by_seat": economy_score_by_seat,
            "diagnostic_leader": None,
            "diagnostic_margin": 0.0,
        }

    players_by_slot: dict[int, Mapping[str, Any]] = {}
    raw_players = terminal_snap.get("players")
    if isinstance(raw_players, (list, tuple)):
        for row in raw_players:
            if isinstance(row, Mapping) and isinstance(row.get("slot"), int):
                players_by_slot[int(row["slot"])] = row
    elif isinstance(raw_players, Mapping):
        for k, v in raw_players.items():
            if isinstance(v, Mapping):
                try:
                    players_by_slot[int(k)] = v
                except (TypeError, ValueError):
                    pass

    # Extract army value & exact lord HP from units (supports compact eye.lua dict & tabular rows)
    unit_val_acc: dict[int, float] = {sl: 0.0 for sl in seats}
    saw_unit_data = False
    lord_hp_from_units: dict[int, int] = {}
    raw_units = terminal_snap.get("units")
    if isinstance(raw_units, Mapping):
        if "columns" in raw_units and "rows" in raw_units:
            cols = raw_units.get("columns") or []
            rows = raw_units.get("rows") or []
            idx = {str(c): i for i, c in enumerate(cols)}
            if "owner" in idx and "type" in idx:
                saw_unit_data = True
                i_own, i_typ = idx["owner"], idx["type"]
                i_hp = idx.get("health")
                for r in rows:
                    own = int(r[i_own])
                    if own not in unit_val_acc:
                        continue
                    utype = int(r[i_typ])
                    if utype == UT_LORD and i_hp is not None:
                        lord_hp_from_units[own] = max(0, int(r[i_hp]))
                    elif utype in _CAP_MARGIN_COMBAT_UNITS:
                        unit_val_acc[own] += _CAP_MARGIN_UNIT_VALUES.get(utype, 50.0)
        else:
            for k, raw_cnt in raw_units.items():
                if not isinstance(k, str) or ":" not in k:
                    continue
                s_own, s_typ = k.split(":", 1)
                if not (s_own.isdigit() and s_typ.isdigit()):
                    continue
                own, utype = int(s_own), int(s_typ)
                if own not in unit_val_acc:
                    continue
                saw_unit_data = True
                if utype in _CAP_MARGIN_COMBAT_UNITS:
                    unit_val_acc[own] += int(raw_cnt) * _CAP_MARGIN_UNIT_VALUES.get(utype, 50.0)

    bldg_count_by_seat: dict[int, int] = {sl: 0 for sl in seats}
    raw_bldgs = terminal_snap.get("buildings")
    if isinstance(raw_bldgs, Mapping):
        if "columns" in raw_bldgs and "rows" in raw_bldgs:
            cols = raw_bldgs.get("columns") or []
            rows = raw_bldgs.get("rows") or []
            idx = {str(c): i for i, c in enumerate(cols)}
            if "owner" in idx:
                i_own = idx["owner"]
                for r in rows:
                    own = int(r[i_own])
                    if own in bldg_count_by_seat:
                        bldg_count_by_seat[own] += 1
        else:
            for k, raw_cnt in raw_bldgs.items():
                if not isinstance(k, str) or ":" not in k:
                    continue
                s_own = k.split(":", 1)[0]
                if s_own.isdigit():
                    own = int(s_own)
                    if own in bldg_count_by_seat:
                        bldg_count_by_seat[own] += int(raw_cnt)

    team_scores: dict[int, float] = defaultdict(float)
    team_labels: dict[int, list[str]] = defaultdict(list)
    for sl in seats:
        prow = players_by_slot.get(sl, {})
        dead = int(prow.get("lord_killed_by", 0)) != 0
        if sl in lord_hp_from_units:
            hp = 0 if dead else lord_hp_from_units[sl]
        elif isinstance(prow.get("lord_hp"), int) and not isinstance(prow.get("lord_hp"), bool):
            hp = 0 if dead else max(0, int(prow["lord_hp"]))
        elif isinstance(prow.get("lord_health"), int) and not isinstance(
            prow.get("lord_health"), bool
        ):
            hp = 0 if dead else max(0, int(prow["lord_health"]))
        else:
            hp = 0 if dead else (150000 if int(prow.get("alive", 1)) != 0 else 0)
        lord_hp_by_seat[str(sl)] = int(hp)

        if saw_unit_data:
            army_val = round(unit_val_acc[sl], 2)
        else:
            army_val = round(float(prow.get("army", 0)) * 50.0, 2)
        army_value_by_seat[str(sl)] = army_val

        gold = 0.0
        goods_val = 0.0
        raw_goods = prow.get("goods")
        if isinstance(raw_goods, (list, tuple)) and len(raw_goods) >= 15:
            gold = float(raw_goods[14])  # 1-based RT_GOLD=15 -> 0-based index 14 in eye.lua goods[]
            for g_idx, qty in enumerate(raw_goods, 1):
                if g_idx == 15:
                    continue
                sell_5 = VANILLA.resource_sell.get(g_idx, 0)
                if sell_5 > 0 and int(qty) > 0:
                    goods_val += int(qty) * (sell_5 / 5.0)
        elif isinstance(prow.get("gold"), (int, float)) and not isinstance(prow.get("gold"), bool):
            gold = float(prow["gold"])
        pop = float(prow.get("population", 0))
        housing = float(prow.get("housing", 0))
        popularity = float(prow.get("popularity", 50))
        eco_score = round(
            gold
            + goods_val
            + pop * 15.0
            + housing * 5.0
            + max(0.0, popularity) * 2.0
            + bldg_count_by_seat[sl] * 25.0,
            2,
        )
        economy_score_by_seat[str(sl)] = eco_score

        seat_composite = (
            (0.0 if dead else 10000.0) + (hp / 150000.0) * 5000.0 + army_val + (eco_score * 0.5)
        )
        t_id = team_by_seat[sl]
        team_scores[t_id] += seat_composite
        team_labels[t_id].append(label_by_seat[sl])

    ranked_teams = sorted(
        (
            (round(score, 2), "+".join(team_labels[t_id]), t_id)
            for t_id, score in team_scores.items()
        ),
        key=lambda item: (-item[0], item[1]),
    )
    if len(ranked_teams) >= 2:
        margin = round(ranked_teams[0][0] - ranked_teams[1][0], 2)
        leader = ranked_teams[0][1] if margin > 0.0 else None
    elif len(ranked_teams) == 1:
        margin = 0.0
        leader = ranked_teams[0][1]
    else:
        margin = 0.0
        leader = None

    return {
        "non_elo_diagnostic": True,
        "lord_hp_by_seat": lord_hp_by_seat,
        "army_value_by_seat": army_value_by_seat,
        "economy_score_by_seat": economy_score_by_seat,
        "diagnostic_leader": leader,
        "diagnostic_margin": margin,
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
    seat_ownership_ok: bool | None = None


def verify_league_seat_ownership(
    snapshot: Mapping[str, Any] | None,
    scheduled_slots: Sequence[int],
) -> tuple[bool, tuple[str, ...]]:
    """Verify every scheduled slot in `snapshot["players"]` is bot/human-controlled (`human_entry != -1`).

    In live `selbstspiel` league matches (and human slot 1 in gauntlet), Selfaware-AI controlled
    seats report a non-bool integer `human_entry != -1` (specifically `1` or `0`), whereas native
    Stronghold Crusader engine AI seats report `human_entry == -1`.
    """
    if not isinstance(snapshot, Mapping):
        return False, ("seat_ownership_missing_snapshot",)
    slots = [int(s) for s in scheduled_slots]
    if not slots:
        return False, ("seat_ownership_empty_scheduled_slots",)

    raw_players = snapshot.get("players")
    by_slot: dict[int, Mapping[str, Any]] = {}
    errors: list[str] = []
    if isinstance(raw_players, (list, tuple)):
        for row in raw_players:
            if not isinstance(row, Mapping):
                errors.append(f"seat_ownership_malformed_player_row:{row!r}")
                continue
            raw_slot = row.get("slot")
            if isinstance(raw_slot, bool) or not isinstance(raw_slot, int):
                errors.append(f"seat_ownership_invalid_player_slot:{raw_slot!r}")
                continue
            if raw_slot in by_slot:
                errors.append(f"seat_ownership_duplicate_slot:{raw_slot}")
                continue
            by_slot[int(raw_slot)] = row
    elif isinstance(raw_players, Mapping):
        for k, v in raw_players.items():
            if isinstance(k, bool) or not isinstance(v, Mapping):
                errors.append(f"seat_ownership_invalid_player_entry:{k!r}")
                continue
            try:
                s_id = int(k)
            except (TypeError, ValueError):
                errors.append(f"seat_ownership_invalid_player_slot:{k!r}")
                continue
            if s_id in by_slot:
                errors.append(f"seat_ownership_duplicate_slot:{s_id}")
                continue
            by_slot[s_id] = v
    else:
        return False, (f"seat_ownership_missing_or_invalid_players:{type(raw_players).__name__}",)

    for slot in slots:
        row = by_slot.get(slot)
        if row is None:
            errors.append(f"seat_ownership_missing_slot:{slot}")
            continue
        if "human_entry" not in row or row["human_entry"] is None:
            errors.append(f"seat_ownership_missing_human_entry_slot:{slot}")
            continue
        raw_he = row["human_entry"]
        if isinstance(raw_he, bool) or not isinstance(raw_he, int):
            errors.append(f"seat_ownership_invalid_human_entry_slot:{slot}:{raw_he!r}")
            continue
        if int(raw_he) == -1:
            errors.append(f"seat_ownership_native_ai_slot:{slot}:human_entry=-1")

    return not errors, tuple(errors)


def format_authoritative_seats_txt(slot_ai_pairs: Sequence[tuple[int, int]]) -> str:
    """Render exact slot-scoped `slot:ai_id` tokens for `ai/eye/eye.lua` `seats.txt`.

    Always emits slot-scoped `S:N` entries (e.g. `2:6 3:16`) so custom candidate packs
    assigned to AI IDs like `6` (Caliph) are acquired cleanly on their scheduled slot ONLY,
    NEVER hijacking unrelated native opponents sharing the same AI ID on another slot!
    """
    unique_pairs = sorted({(int(s), int(a)) for s, a in slot_ai_pairs})
    for s, a in unique_pairs:
        if not (1 <= s <= 8 and 1 <= a <= 16):
            raise ValueError(f"Invalid seat/AI pair for seats.txt: ({s}, {a})")
    return " ".join(f"{s}:{a}" for s, a in unique_pairs)


def seat_tokens_acquire_pair(seats_text: str, slot: int, ai_id: int) -> bool:
    """Exact Python mirror of `ai/eye/eye.lua:432` `([*%d]+):([*%d]+)` seat acquisition rules.

    Returns True iff `seats_text` causes `eye.lua` to acquire `(slot, ai_id)`.
    """
    target_slot = int(slot)
    target_ai = int(ai_id)
    if not (1 <= target_slot <= 8 and 1 <= target_ai <= 16):
        return False
    for tok in seats_text.strip().split():
        if ":" not in tok:
            continue
        place_s, kind_s = tok.split(":", 1)
        if place_s == "*" and kind_s.isdigit():
            if int(kind_s) == target_ai:
                return True
        elif place_s.isdigit() and kind_s == "*":
            if int(place_s) == target_slot:
                return True
        elif place_s.isdigit() and kind_s.isdigit():
            if int(place_s) == target_slot and int(kind_s) == target_ai:
                return True
    return False


def build_seat_acquisition_manifest(
    *,
    match_id: str,
    attempt_uid: str,
    instance: str,
    balance_mode: str,
    mode: str,
    ordered_seats: Sequence[SeatAssignment],
    kis: Sequence[int],
    custom_pack_paths: Mapping[str, Path | str] | None = None,
    worker_artifact_hashes: Mapping[str, Any] | None = None,
    freeze_learning: bool = True,
) -> dict[str, Any]:
    """Build the authoritative seat/profile acquisition manifest consumed by Stage 2 (`ai/run.py`).

    Records exact slot-scoped `slot:ai_id` tokens (`seats_txt`) and per-seat pack paths so custom
    candidates (e.g. `(slot=2, ai=6)`) are acquired without ever grabbing unrelated native opponents.
    """
    c_paths = custom_pack_paths or {}
    seat_entries: list[dict[str, Any]] = []
    slot_ai_pairs: list[tuple[int, int]] = []
    custom_ai_ids_used: list[int] = []

    for seat, ai_id in zip(ordered_seats, kis, strict=True):
        sl = int(seat.slot)
        ai = int(ai_id)
        slot_ai_pairs.append((sl, ai))
        is_custom = seat.agent_id in c_paths
        if is_custom:
            custom_ai_ids_used.append(ai)
            p_path = str(Path(c_paths[seat.agent_id]).resolve())
        else:
            builtin_p = PACK_PATHS.get(seat.agent_id)
            p_path = str(builtin_p.resolve()) if builtin_p is not None else None
        seat_entries.append(
            {
                "slot": sl,
                "ai_id": ai,
                "agent_id": str(seat.agent_id),
                "team": int(seat.team),
                "corner": int(getattr(seat, "corner", sl - 1)),
                "is_custom": bool(is_custom),
                "pack_path": p_path,
                "seat_token": f"{sl}:{ai}",
            }
        )

    seats_txt = format_authoritative_seats_txt(slot_ai_pairs)
    return {
        "schema": SEAT_MANIFEST_SCHEMA,
        "match_id": str(match_id),
        "attempt_uid": str(attempt_uid),
        "instance": str(instance),
        "balance_mode": str(balance_mode),
        "mode": str(mode),
        "freeze_learning": bool(freeze_learning),
        "seats_txt": seats_txt,
        "custom_ai_ids": sorted(set(custom_ai_ids_used)),
        "seats": seat_entries,
        "worker_artifact_hashes": dict(worker_artifact_hashes or {}),
    }


def validate_seat_acquisition_manifest(
    manifest_or_path: Mapping[str, Any] | Path | str,
    *,
    expected_slot_ai_pairs: Sequence[tuple[int, int]] | None = None,
) -> tuple[bool, tuple[str, ...]]:
    """Fail-closed validator for `selfaware-seat-manifest.v1` manifests (Astra P0 #5).

    Enforces exact bijective correspondence between `manifest["seats"]` and
    `manifest["seats_txt"]`:
    - `seats` must be a non-empty list of valid `(slot, ai_id)` records (1..8, 1..16, no duplicate slots).
    - `seats_txt` must consist SOLELY of strict slot-scoped `S:AI` tokens (zero wildcards,
      zero malformed tokens, zero duplicate tokens).
    - ANY extra token in `seats_txt` (e.g., `4:6` appended solely to `seats_txt` when `seats`
      only schedules `2:6`) OR any missing scheduled token FAILS CLOSED!
    """
    errors: list[str] = []
    manifest: Any = manifest_or_path
    if isinstance(manifest_or_path, (Path, str)):
        p = Path(manifest_or_path)
        if not p.is_file():
            return False, (f"missing_seat_manifest:{p}",)
        try:
            manifest = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return False, (f"invalid_seat_manifest_json:{exc}",)

    if not isinstance(manifest, Mapping):
        return False, ("seat_manifest_not_object",)
    if manifest.get("schema") != SEAT_MANIFEST_SCHEMA:
        errors.append(
            f"seat_manifest_invalid_schema:{manifest.get('schema')!r}!={SEAT_MANIFEST_SCHEMA!r}"
        )

    raw_seats = manifest.get("seats")
    declared_pairs: dict[int, int] = {}
    custom_declared_ais: set[int] = set()
    if not isinstance(raw_seats, list) or not raw_seats:
        errors.append("seat_manifest_missing_or_empty_seats")
    else:
        for entry in raw_seats:
            if not isinstance(entry, Mapping):
                errors.append(f"seat_manifest_invalid_seat_entry:{entry!r}")
                continue
            raw_sl = entry.get("slot")
            raw_ai = entry.get("ai_id")
            if (
                isinstance(raw_sl, bool)
                or not isinstance(raw_sl, int)
                or isinstance(raw_ai, bool)
                or not isinstance(raw_ai, int)
            ):
                errors.append(f"seat_manifest_nonint_slot_or_ai:{raw_sl!r}:{raw_ai!r}")
                continue
            sl, ai = int(raw_sl), int(raw_ai)
            if not (1 <= sl <= 8 and 1 <= ai <= 16):
                errors.append(f"seat_manifest_out_of_range_seat:{sl}:{ai}")
                continue
            if sl in declared_pairs:
                errors.append(f"seat_manifest_duplicate_slot:{sl}")
                continue
            declared_pairs[sl] = ai
            tok_field = entry.get("seat_token")
            if tok_field is not None and str(tok_field).strip() != f"{sl}:{ai}":
                errors.append(f"seat_manifest_seat_token_mismatch:{tok_field!r}!={sl}:{ai}")
            if entry.get("is_custom") is True:
                custom_declared_ais.add(ai)

    raw_seats_txt = manifest.get("seats_txt")
    parsed_txt_pairs: list[tuple[int, int]] = []
    seen_txt_tokens: set[tuple[int, int]] = set()
    if not isinstance(raw_seats_txt, str) or not raw_seats_txt.strip():
        errors.append("seat_manifest_missing_or_empty_seats_txt")
    else:
        for tok in raw_seats_txt.strip().split():
            if ":" not in tok:
                errors.append(f"manifest_seats_txt_invalid_token:{tok!r}")
                continue
            p_s, k_s = tok.split(":", 1)
            if p_s == "*" or k_s == "*" or not p_s.isdigit() or not k_s.isdigit():
                errors.append(f"manifest_seats_txt_non_slot_scoped_token:{tok!r}")
                continue
            sl_t, ai_t = int(p_s), int(k_s)
            if not (1 <= sl_t <= 8 and 1 <= ai_t <= 16):
                errors.append(f"manifest_seats_txt_out_of_range_token:{tok!r}")
                continue
            pair = (sl_t, ai_t)
            if pair in seen_txt_tokens:
                errors.append(f"manifest_seats_txt_duplicate_token:{sl_t}:{ai_t}")
                continue
            seen_txt_tokens.add(pair)
            parsed_txt_pairs.append(pair)

    declared_set = set(declared_pairs.items())
    txt_set = set(parsed_txt_pairs)
    for sl_t, ai_t in sorted(txt_set - declared_set):
        errors.append(f"manifest_seats_txt_extra_token:{sl_t}:{ai_t}")
    for sl_d, ai_d in sorted(declared_set - txt_set):
        errors.append(f"manifest_seats_txt_missing_token:{sl_d}:{ai_d}")

    if expected_slot_ai_pairs is not None:
        exp_set = {(int(s), int(a)) for s, a in expected_slot_ai_pairs}
        for sl_x, ai_x in sorted(declared_set - exp_set):
            errors.append(f"manifest_unexpected_scheduled_seat:{sl_x}:{ai_x}")
        for sl_m, ai_m in sorted(exp_set - declared_set):
            errors.append(f"manifest_missing_scheduled_seat:{sl_m}:{ai_m}")

    raw_custom = manifest.get("custom_ai_ids")
    if raw_custom is not None:
        if not isinstance(raw_custom, list) or any(
            isinstance(x, bool) or not isinstance(x, int) or not (1 <= int(x) <= 16)
            for x in raw_custom
        ):
            errors.append("seat_manifest_invalid_custom_ai_ids")
        elif custom_declared_ais and set(int(x) for x in raw_custom) != custom_declared_ais:
            errors.append("seat_manifest_custom_ai_ids_mismatch")

    return not errors, tuple(dict.fromkeys(errors))


def write_seat_acquisition_manifest(
    bridge_dir: Path,
    manifest: Mapping[str, Any],
) -> Path:
    """Atomically write `seat_acquisition_manifest.json` into `bridge_dir` after strict validation."""
    ok, errs = validate_seat_acquisition_manifest(manifest)
    if not ok:
        raise ValueError("Refusing to write invalid seat acquisition manifest: " + "; ".join(errs))
    dest = Path(bridge_dir) / SEAT_MANIFEST_FILENAME
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(dict(manifest), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(dest)
    return dest


def write_attempt_manifest(
    out_dir: Path,
    *,
    match_id: str,
    attempt_uid: str,
    instance: str,
    balance_mode: str,
    mode: str,
    map_name: str,
    seed: int,
    start_gold: int,
    worker_artifact_hashes: Mapping[str, Any],
    code_provenance: Mapping[str, Any],
    seat_manifest: Mapping[str, Any] | None = None,
    observed_preflight: Mapping[str, Any] | None = None,
) -> Path:
    """Write a per-attempt provenance manifest recording resolved worker artifact hashes."""
    attempts_dir = Path(out_dir) / "attempts"
    attempts_dir.mkdir(parents=True, exist_ok=True)
    safe_uid = re.sub(r"[^A-Za-z0-9._-]+", "_", str(attempt_uid)).strip("_") or "attempt"
    dest = attempts_dir / f"{safe_uid}.manifest.json"
    payload = {
        "schema": ATTEMPT_MANIFEST_SCHEMA,
        "match_id": str(match_id),
        "attempt_uid": str(attempt_uid),
        "instance": str(instance),
        "balance_mode": str(balance_mode),
        "mode": str(mode),
        "map": str(map_name),
        "seed": int(seed),
        "start_gold": int(start_gold),
        "worker_artifact_hashes": dict(worker_artifact_hashes),
        "code_provenance": dict(code_provenance),
        "seat_manifest": dict(seat_manifest) if seat_manifest is not None else None,
        "observed_preflight": dict(observed_preflight) if observed_preflight is not None else None,
    }
    dest.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return dest


def run_batch_preflight(
    inst_dir: Path | str,
    *,
    balance_mode: str,
    required_maps: Sequence[str],
    custom_pack_paths: Mapping[str, Path | str] | None = None,
    expected_map_hashes: Mapping[str, str] | None = None,
    expected_balance_hashes: Mapping[str, str] | None = None,
    repo_root: Path | str | None = None,
    require_canonical_fallback: bool = True,
    enforce_canonical_content_hashes: bool = True,
) -> dict[str, Any]:
    """Mandatory competitive install preflight executed BEFORE any cleanup or game launch."""
    return run_competitive_preflight(
        inst_dir,
        balance_mode=balance_mode,
        required_maps=required_maps,
        custom_pack_paths=custom_pack_paths,
        expected_map_hashes=expected_map_hashes,
        expected_balance_hashes=expected_balance_hashes,
        repo_root=repo_root,
        require_canonical_fallback=require_canonical_fallback,
        enforce_canonical_content_hashes=enforce_canonical_content_hashes,
    )


def _seats_text_covers_schedule(
    seats_text: str,
    *,
    scheduled_slots: Sequence[int] | None = None,
    scheduled_ai_ids: Sequence[int] | None = None,
    scheduled_slot_ai_pairs: Sequence[tuple[int, int]] | None = None,
    disallowed_slot_ai_pairs: Sequence[tuple[int, int]] | None = None,
    reject_custom_wildcards_for_ai_ids: Sequence[int] | None = None,
    require_exact_schedule: bool = False,
) -> tuple[bool, tuple[str, ...]]:
    """Verify `seats.txt` matches `ai/eye/eye.lua:416` grammar and covers all scheduled seats.

    `eye.lua` parses `([*%d]+):([*%d]+)` and ONLY activates a seat for:
    - `*:N` (all seats with AI id `1 <= N <= 16`)
    - `S:*` (seat `1 <= S <= 8` with any AI id)
    - `S:N` (seat `1 <= S <= 8` with AI id `1 <= N <= 16`)
    Bare `*` and `*:*` are ignored by `eye.lua` (leaving seats at `human_entry=-1`) and MUST be rejected.
    Also fails closed on ANY malformed token, ANY extra/unscheduled slot-scoped token (e.g. `4:6`
    when only `2:6` is scheduled), ANY non-builtin unscheduled wildcard, and ANY wildcard when
    `require_exact_schedule=True`.
    """
    cleaned = seats_text.strip()
    if not cleaned:
        return False, ("seats_txt_empty",)

    covered_any_ai_slots: set[int] = set()
    covered_any_slot_ais: set[int] = set()
    covered_pairs: set[tuple[int, int]] = set()
    valid_tokens = 0
    invalid_tokens: list[str] = []

    for tok in cleaned.split():
        if ":" not in tok:
            invalid_tokens.append(tok)
            continue
        place_s, kind_s = tok.split(":", 1)
        if place_s == "*" and kind_s.isdigit():
            ai_val = int(kind_s)
            if 1 <= ai_val <= 16:
                covered_any_slot_ais.add(ai_val)
                valid_tokens += 1
            else:
                invalid_tokens.append(tok)
        elif place_s.isdigit() and kind_s == "*":
            slot_val = int(place_s)
            if 1 <= slot_val <= 8:
                covered_any_ai_slots.add(slot_val)
                valid_tokens += 1
            else:
                invalid_tokens.append(tok)
        elif place_s.isdigit() and kind_s.isdigit():
            slot_val, ai_val = int(place_s), int(kind_s)
            if 1 <= slot_val <= 8 and 1 <= ai_val <= 16:
                covered_pairs.add((slot_val, ai_val))
                valid_tokens += 1
            else:
                invalid_tokens.append(tok)
        else:
            invalid_tokens.append(tok)

    if valid_tokens == 0:
        return False, (f"seats_txt_unparseable:{cleaned!r}",)

    errors: list[str] = [f"seats_txt_invalid_token:{tok!r}" for tok in invalid_tokens]
    if scheduled_slot_ai_pairs is not None:
        pairs = [(int(s), int(a)) for s, a in scheduled_slot_ai_pairs]
    elif (
        scheduled_slots is not None
        and scheduled_ai_ids is not None
        and len(scheduled_slots) == len(scheduled_ai_ids)
    ):
        pairs = [(int(s), int(a)) for s, a in zip(scheduled_slots, scheduled_ai_ids, strict=True)]
    else:
        pairs = None

    if pairs is not None:
        sched_pair_set = set(pairs)
        sched_slot_set = {s for s, _ in pairs}
        sched_ai_set = {a for _, a in pairs}
        for slot, ai_id in pairs:
            if not (
                slot in covered_any_ai_slots
                or ai_id in covered_any_slot_ais
                or (slot, ai_id) in covered_pairs
            ):
                errors.append(f"seats_txt_uncovered_seat:slot={slot},ai={ai_id}")
        # Fail closed on ANY extra/unscheduled slot-scoped token (e.g. rogue `4:6`)
        for s_tok, a_tok in sorted(covered_pairs):
            if (s_tok, a_tok) not in sched_pair_set:
                errors.append(f"seats_txt_unexpected_token:{s_tok}:{a_tok}")
        for s_tok in sorted(covered_any_ai_slots):
            if s_tok not in sched_slot_set:
                errors.append(f"seats_txt_unexpected_token:{s_tok}:*")
            elif require_exact_schedule:
                errors.append(f"seats_txt_wildcard_forbidden:{s_tok}:*")
        for a_tok in sorted(covered_any_slot_ais):
            if require_exact_schedule:
                errors.append(f"seats_txt_wildcard_forbidden:*:{a_tok}")
            elif a_tok not in sched_ai_set and a_tok not in SELFAWARE_AI_NAMES:
                errors.append(f"seats_txt_unexpected_wildcard:*:{a_tok}")
    else:
        if scheduled_slots is not None:
            sched_slot_set = {int(s) for s in scheduled_slots}
            for slot in [int(s) for s in scheduled_slots]:
                if not (slot in covered_any_ai_slots or any(s == slot for s, _ in covered_pairs)):
                    errors.append(f"seats_txt_uncovered_slot:{slot}")
            for s_tok, a_tok in sorted(covered_pairs):
                if s_tok not in sched_slot_set:
                    errors.append(f"seats_txt_unexpected_token:{s_tok}:{a_tok}")
            for s_tok in sorted(covered_any_ai_slots):
                if s_tok not in sched_slot_set:
                    errors.append(f"seats_txt_unexpected_token:{s_tok}:*")
        if scheduled_ai_ids is not None:
            sched_ai_set = {int(a) for a in scheduled_ai_ids}
            for ai_id in [int(a) for a in scheduled_ai_ids]:
                if not (ai_id in covered_any_slot_ais or any(a == ai_id for _, a in covered_pairs)):
                    errors.append(f"seats_txt_uncovered_ai:{ai_id}")
            for a_tok in sorted(covered_any_slot_ais):
                if a_tok not in sched_ai_set and a_tok not in SELFAWARE_AI_NAMES:
                    errors.append(f"seats_txt_unexpected_wildcard:*:{a_tok}")
        if require_exact_schedule:
            for a_tok in sorted(covered_any_slot_ais):
                errors.append(f"seats_txt_wildcard_forbidden:*:{a_tok}")

    if reject_custom_wildcards_for_ai_ids:
        for c_ai in sorted({int(a) for a in reject_custom_wildcards_for_ai_ids}):
            if c_ai in covered_any_slot_ais:
                errors.append(f"seats_txt_overbroad_custom_wildcard:*:{c_ai}")

    if disallowed_slot_ai_pairs:
        for d_slot, d_ai in disallowed_slot_ai_pairs:
            if seat_tokens_acquire_pair(cleaned, int(d_slot), int(d_ai)):
                errors.append(
                    f"seats_txt_acquires_unrelated_seat:slot={int(d_slot)},ai={int(d_ai)}"
                )

    return not errors, tuple(dict.fromkeys(errors))


def verify_controller_readiness(
    bridge_dir: Path,
    *,
    ai_proc: Any = None,
    scheduled_slots: Sequence[int] | None = None,
    scheduled_ai_ids: Sequence[int] | None = None,
    scheduled_slot_ai_pairs: Sequence[tuple[int, int]] | None = None,
    disallowed_slot_ai_pairs: Sequence[tuple[int, int]] | None = None,
    reject_custom_wildcards_for_ai_ids: Sequence[int] | None = None,
    seat_manifest: Mapping[str, Any] | Path | str | None = None,
    require_exact_seat_tokens: bool = False,
    require_engine_config: bool = True,
) -> tuple[bool, tuple[str, ...]]:
    """Fail-closed controller readiness check before launching a live match.

    Verifies:
    1. `ai_proc` is still running (`poll() is None`) when supplied,
    2. Any present or supplied `seat_acquisition_manifest.json` passes
       `validate_seat_acquisition_manifest` (rejecting extra tokens in `seats_txt`, wildcards,
       or schedule drift),
    3. `seats.txt` exists, is non-empty, covers all scheduled seats / bot AI IDs, has ZERO
       unexpected/extra tokens, and does NOT over-broadly acquire unrelated native opponents,
    4. `selfaware_engine_config.json` exists and parses as a non-empty JSON object
       when `require_engine_config=True`.
    """
    errors: list[str] = []
    if ai_proc is not None and ai_proc.poll() is not None:
        errors.append(f"ai_process_not_running:rc={ai_proc.poll()}")

    eff_pairs: list[tuple[int, int]] | None = None
    if scheduled_slot_ai_pairs is not None:
        eff_pairs = [(int(s), int(a)) for s, a in scheduled_slot_ai_pairs]
    elif (
        scheduled_slots is not None
        and scheduled_ai_ids is not None
        and len(scheduled_slots) == len(scheduled_ai_ids)
    ):
        eff_pairs = [
            (int(s), int(a)) for s, a in zip(scheduled_slots, scheduled_ai_ids, strict=True)
        ]

    eff_exact = bool(require_exact_seat_tokens)
    manifest_src: Mapping[str, Any] | Path | str | None = seat_manifest
    disk_manifest_path = Path(bridge_dir) / SEAT_MANIFEST_FILENAME
    if manifest_src is None and disk_manifest_path.is_file():
        manifest_src = disk_manifest_path

    manifest_doc: Mapping[str, Any] | None = None
    if manifest_src is not None:
        m_ok, m_errs = validate_seat_acquisition_manifest(
            manifest_src, expected_slot_ai_pairs=eff_pairs
        )
        if not m_ok:
            errors.extend(m_errs)
        else:
            if isinstance(manifest_src, Mapping):
                manifest_doc = manifest_src
            else:
                try:
                    manifest_doc = json.loads(Path(manifest_src).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    manifest_doc = None
            if manifest_doc is not None:
                if seat_manifest is not None or bool(manifest_doc.get("custom_ai_ids")):
                    eff_exact = True
                if eff_pairs is None and isinstance(manifest_doc.get("seats"), list):
                    eff_pairs = [(int(e["slot"]), int(e["ai_id"])) for e in manifest_doc["seats"]]

    seats_path = Path(bridge_dir) / "seats.txt"
    if not seats_path.is_file():
        errors.append("missing_seats_txt")
    else:
        try:
            seats_txt = seats_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(f"unreadable_seats_txt:{exc}")
        else:
            ok_seats, seat_errs = _seats_text_covers_schedule(
                seats_txt,
                scheduled_slots=scheduled_slots,
                scheduled_ai_ids=scheduled_ai_ids,
                scheduled_slot_ai_pairs=eff_pairs,
                disallowed_slot_ai_pairs=disallowed_slot_ai_pairs,
                reject_custom_wildcards_for_ai_ids=reject_custom_wildcards_for_ai_ids,
                require_exact_schedule=eff_exact,
            )
            if not ok_seats:
                errors.extend(seat_errs)
            elif eff_exact and manifest_doc is not None:
                got_toks = set(seats_txt.strip().split())
                want_toks = set(str(manifest_doc.get("seats_txt") or "").strip().split())
                if got_toks != want_toks:
                    errors.append(
                        f"seats_txt_manifest_mismatch:{sorted(got_toks)}!={sorted(want_toks)}"
                    )

    if require_engine_config:
        cfg_path = Path(bridge_dir) / "selfaware_engine_config.json"
        if not cfg_path.is_file():
            errors.append("missing_engine_config")
        else:
            try:
                cfg_obj = json.loads(cfg_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                errors.append(f"invalid_engine_config:{exc}")
            else:
                if not isinstance(cfg_obj, dict) or not cfg_obj:
                    errors.append("empty_or_nonobject_engine_config")

    return not errors, tuple(dict.fromkeys(errors))


def audit_observed_provenance(
    observed: Mapping[str, Any],
    *,
    expected_match_uid: str | None = None,
    expected_attempt_uid: str | None = None,
    expected_ausgleich: int | None = None,
    expected_seed: int | None = None,
    expected_balance_mode: str | None = None,
    observed_ausgleich_mem: int | None = None,
    require_human_controlled_slots: Sequence[int] | None = None,
) -> ProvenanceAudit:
    """Compare observed values against expected values WITHOUT mutating or overwriting `observed`.

    Any observed field (`match_uid`, `attempt_uid`, `ausgleich`, `seed`, `balance_mode`) that
    disagrees with its expected value records an explicit error so downstream gating fails closed.
    When `require_human_controlled_slots` is supplied, also enforces `verify_league_seat_ownership`.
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

    seat_own_ok: bool | None = None
    if require_human_controlled_slots is not None:
        seat_own_ok, own_errs = verify_league_seat_ownership(
            observed, require_human_controlled_slots
        )
        errors.extend(own_errs)

    return ProvenanceAudit(
        ok=not errors,
        errors=tuple(errors),
        observed_match_uid=obs_muid,
        observed_attempt_uid=obs_att,
        observed_ausgleich=obs_aus,
        observed_seed=obs_seed,
        observed_balance_mode=obs_bal,
        seat_ownership_ok=seat_own_ok,
    )


def build_honest_artifact_snapshot(
    raw_eye: Mapping[str, Any],
    *,
    observed_ausgleich: int | None = None,
    observed_balance_mode: str | None = None,
    observed_freeze_learning: bool | None = None,
    observed_match_uid: str | None = None,
    observed_attempt_uid: str | None = None,
    expected_balance_mode: str | None = None,
    freeze_learning: bool | None = None,
    evidence_sources: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build an artifact snapshot from `raw_eye` WITHOUT overwriting observed fields OR
    silently fabricating missing independent evidence purely from coordinator inputs (Astra P0 #2).

    Existing keys in `raw_eye` (`match_uid`, `attempt_uid`, `ausgleich`, `seed`, `provenance`,
    `balance_mode`, `freeze_learning`, etc.) are NEVER overwritten.
    Fields absent from `raw_eye` are populated ONLY from independent observations
    (`observed_ausgleich` read from RAM `0x01A24A4C`, `observed_balance_mode` and
    `observed_freeze_learning` read from preflight-verified worker `ucp-config.yml`, and
    `observed_match_uid` / `observed_attempt_uid` read back from bridge tokens).
    When only coordinator hints (`expected_balance_mode`, `freeze_learning`) are provided
    without independent observations, they are explicitly flagged in
    `missing_observation_evidence` instead of being silently fabricated as observed evidence!
    """
    out = dict(raw_eye)
    sources: dict[str, str] = dict(evidence_sources or {})
    missing_obs: list[str] = []
    coord_only: list[str] = []

    if "ausgleich" in out and out["ausgleich"] is not None:
        sources.setdefault("ausgleich", "eye")
    elif observed_ausgleich is not None:
        out["ausgleich"] = int(observed_ausgleich)
        sources.setdefault("ausgleich", "ram:0x01A24A4C")
    else:
        missing_obs.append("ausgleich")

    if "balance_mode" in out and out["balance_mode"] is not None:
        sources.setdefault("balance_mode", "eye")
    elif observed_balance_mode is not None:
        out["balance_mode"] = str(observed_balance_mode)
        sources.setdefault("balance_mode", "worker_preflight_config")
    else:
        missing_obs.append("balance_mode")
        if expected_balance_mode is not None:
            coord_only.append("balance_mode")

    if "freeze_learning" in out and out["freeze_learning"] is not None:
        sources.setdefault("freeze_learning", "eye")
    elif observed_freeze_learning is not None:
        out["freeze_learning"] = bool(observed_freeze_learning)
        sources.setdefault("freeze_learning", "worker_preflight_config")
    else:
        missing_obs.append("freeze_learning")
        if freeze_learning is not None:
            coord_only.append("freeze_learning")

    if "match_uid" in out and out["match_uid"] is not None:
        sources.setdefault("match_uid", "eye")
    elif observed_match_uid is not None:
        out["match_uid"] = str(observed_match_uid)
        sources.setdefault("match_uid", "bridge_token")
    else:
        missing_obs.append("match_uid")

    if "attempt_uid" in out and out["attempt_uid"] is not None:
        sources.setdefault("attempt_uid", "eye")
    elif observed_attempt_uid is not None:
        out["attempt_uid"] = str(observed_attempt_uid)
        sources.setdefault("attempt_uid", "bridge_token")
    else:
        missing_obs.append("attempt_uid")

    out["evidence_sources"] = sources
    if missing_obs:
        out["missing_observation_evidence"] = tuple(dict.fromkeys(missing_obs))
    if coord_only:
        out["coordinator_asserted_fields"] = tuple(dict.fromkeys(coord_only))
    return out


# ---------------------------------------------------------------------------
# 3. Distinct Per-Leg Seeds & Complete-Block Schedules
# ---------------------------------------------------------------------------


def derive_leg_seed(base_seed: int, parent_id: str, leg_index: int) -> int:
    """Derive a distinct deterministic positive 31-bit seed for one `(parent_id, leg_index)`."""
    digest = hashlib.sha256(f"{int(base_seed)}:{parent_id}:{int(leg_index)}".encode()).digest()
    val = int.from_bytes(digest[:4], "little") & 0x7FFFFFFF
    return val if val > 0 else 1


def select_complete_parent_blocks(
    specs: Sequence[MatchSpec],
    max_matches: int,
) -> list[MatchSpec]:
    """Select whole parent blocks from `specs` within `max_matches` without splitting any block."""
    if int(max_matches) <= 0:
        return []
    ordered_blocks: list[list[MatchSpec]] = []
    by_pid: dict[str, list[MatchSpec]] = {}
    for sp in specs:
        pid = sp.effective_parent_block_id
        if pid not in by_pid:
            grp: list[MatchSpec] = []
            by_pid[pid] = grp
            ordered_blocks.append(grp)
        by_pid[pid].append(sp)
    selected: list[MatchSpec] = []
    remaining = int(max_matches)
    for grp in ordered_blocks:
        if len(grp) <= remaining:
            selected.extend(grp)
            remaining -= len(grp)
            if remaining == 0:
                break
    return selected


def build_league_schedule(
    balance_mode: str,
    *,
    balances: Sequence[str] | None = None,
    base_seed: int | None = None,
    modes: Sequence[str] = ("1v1", "2v2", "ffa4"),
    map_name: str = DEFAULT_LEAGUE_MAP,
    split: str = "selection",
    compact_ffa4: bool = False,
    packs: Sequence[str | Path] | None = None,
    replicates: int = 1,
) -> list[MatchSpec]:
    """Build a complete-block live `selbstspiel` league schedule with distinct per-leg seeds.

    Generates valid fairness parent blocks matching `validate_parent_block_fairness` and
    `filter_complete_parent_blocks_detailed`:
    - `1v1`: 2-leg corner swaps (`slots [2, 3]`, corners `(0, 1)` <-> `(1, 0)`)
    - `2v2`: 4-leg mirrored blocks (`slots [2, 3, 4, 5]`, full 4-corner coverage) with
      rotated partnerships so every pair gets opposing 2v2 exposure
    - `ffa4`: 12-leg 3-order Latin squares (`slots [2, 3, 4, 5]`, or 4-leg when `compact_ffa4=True`)

    When `balances` lists multiple balances (e.g. `("vanilla", "ascension")`), builds complete
    parent blocks for every requested balance with distinct per-balance seed offsets and
    interleaves parent blocks across balances.

    Raises `ValueError` on unsupported modes (e.g. `"ffa8"`) or unsupported splits instead of
    silently returning an empty schedule. Supports explicit `replicates >= 1` with independent
    parent seeds per replicate.
    """
    if balances is not None:
        eff_balances = tuple(dict.fromkeys(str(b).strip().lower() for b in balances))
        if not eff_balances:
            raise ValueError("balances must not be empty")
        bad_bals = [b for b in eff_balances if b not in BALANCES]
        if bad_bals:
            raise ValueError(f"Unsupported balances: {bad_bals} (allowed: {BALANCES})")
        if len(eff_balances) > 1:
            per_bal_blocks: list[list[list[MatchSpec]]] = []
            for b_idx, bal_name in enumerate(eff_balances):
                bal_seed = None if base_seed is None else int(base_seed) + b_idx * 100_000
                bal_specs = build_league_schedule(
                    bal_name,
                    base_seed=bal_seed,
                    modes=modes,
                    map_name=map_name,
                    split=split,
                    compact_ffa4=compact_ffa4,
                    packs=packs,
                    replicates=replicates,
                )
                grouped_bal: list[list[MatchSpec]] = []
                by_pid_bal: dict[str, list[MatchSpec]] = {}
                for sp in bal_specs:
                    pid = sp.effective_parent_block_id
                    if pid not in by_pid_bal:
                        grp: list[MatchSpec] = []
                        by_pid_bal[pid] = grp
                        grouped_bal.append(grp)
                    by_pid_bal[pid].append(sp)
                per_bal_blocks.append(grouped_bal)
            combined: list[MatchSpec] = []
            max_len = max((len(b) for b in per_bal_blocks), default=0)
            for idx in range(max_len):
                for b_list in per_bal_blocks:
                    if idx < len(b_list):
                        combined.extend(b_list[idx])
            return combined
        balance_mode = eff_balances[0]

    bal = str(balance_mode).strip().lower()
    if bal not in BALANCES:
        raise ValueError(f"Unsupported balance_mode: {balance_mode!r} (allowed: {BALANCES})")
    split = validate_split(split)
    mode_order = list(validate_modes(modes))
    if int(replicates) < 1:
        raise ValueError(f"replicates must be >= 1, got {replicates}")
    eff_map = _normalize_map_name(map_name)
    allowed_modes = set(mode_order)
    split_seed_offset = 0 if split == "selection" else 500_000
    seed_root = (
        int(base_seed)
        if base_seed is not None
        else ((51000 if bal == "vanilla" else 61000) + split_seed_offset)
    )
    block_idx = 0

    resolved_packs, _custom_paths, _custom_ai_ids = _resolve_league_packs(packs)
    if resolved_packs:
        builtin_anchors = ("SamurAI", "Sovereign", "EcoBoomer", "SiegeFortress", "Quartermaster")
        golds_cycle = (2000, 0, 3000, 10000)
        paired_1v1: list[tuple[int, tuple[str, str]]] = []
        seen_1v1: set[tuple[int, tuple[str, str]]] = set()
        # Head-to-head among provided packs first when multiple packs are passed
        for i, a in enumerate(resolved_packs):
            for b in resolved_packs[i + 1 :]:
                for g in golds_cycle:
                    key = (g, (a, b))
                    if key not in seen_1v1:
                        seen_1v1.add(key)
                        paired_1v1.append(key)
        # Anchor every provided pack against built-in roster so Plackett-Luce graph stays connected
        for p_idx, pack_name in enumerate(resolved_packs):
            opps = [a for a in builtin_anchors if a != pack_name]
            for o_idx, opp in enumerate(opps):
                g = golds_cycle[(p_idx + o_idx) % len(golds_cycle)]
                pair_norm = tuple(sorted((pack_name, opp)))
                if not any(g == eg and tuple(sorted(ep)) == pair_norm for eg, ep in paired_1v1):
                    paired_1v1.append((g, (pack_name, opp)))

        mirrored_2v2: list[tuple[int, tuple[tuple[str, str], tuple[str, str]]]] = []
        ffa_quartets: list[tuple[int, tuple[str, str, str, str]]] = []
        for _p_idx, pack_name in enumerate(resolved_packs):
            others = [a for a in [*resolved_packs, *builtin_anchors] if a != pack_name]
            distinct_others: list[str] = []
            for cand in others:
                if cand not in distinct_others:
                    distinct_others.append(cand)
            if len(distinct_others) >= 3:
                o0, o1, o2 = distinct_others[0], distinct_others[1], distinct_others[2]
                o3 = distinct_others[3] if len(distinct_others) >= 4 else o0
                for g_idx, g_tier in enumerate(golds_cycle):
                    # Rotate partnerships across gold tiers & packs (putting o0 in b2 on opposing
                    # slots so 2/3 of replicates oppose o0 and every gold tier has opposing 2v2
                    # exposure between paired packs even at replicates=1).
                    rot_slot = (g_idx + _p_idx) % 3
                    if rot_slot == 0:
                        mirrored_2v2.append((g_tier, ((pack_name, o1), (o2, o0))))
                        ffa_quartets.append((g_tier, (pack_name, o0, o1, o2)))
                    elif rot_slot == 1:
                        mirrored_2v2.append((g_tier, ((pack_name, o2), (o3, o0))))
                        ffa_quartets.append((g_tier, (pack_name, o0, o1, o3 if o3 != o0 else o2)))
                    else:
                        mirrored_2v2.append((g_tier, ((pack_name, o0), (o1, o2))))
                        ffa_quartets.append((g_tier, (pack_name, o0, o1, o2)))
    else:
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
        # Covers ALL 10 unordered pairs of the 5-agent default roster (including
        # Sovereign vs SiegeFortress) with opposing 2v2 exposure even at replicates=1.
        mirrored_2v2 = [
            (2000, (("SamurAI", "Quartermaster"), ("Sovereign", "EcoBoomer"))),
            (3000, (("SiegeFortress", "Quartermaster"), ("SamurAI", "EcoBoomer"))),
            (10000, (("Sovereign", "Quartermaster"), ("SamurAI", "SiegeFortress"))),
            (0, (("EcoBoomer", "Quartermaster"), ("SamurAI", "Sovereign"))),
        ]
        ffa_quartets = [
            (2000, ("SamurAI", "EcoBoomer", "SiegeFortress", "Sovereign")),
            (3000, ("SamurAI", "EcoBoomer", "SiegeFortress", "Quartermaster")),
            (10000, ("SamurAI", "EcoBoomer", "SiegeFortress", "Sovereign")),
            (0, ("SamurAI", "EcoBoomer", "Sovereign", "Quartermaster")),
        ]

    blocks_by_mode: dict[str, list[list[MatchSpec]]] = {m: [] for m in mode_order}

    def _leg_attempt_id(match_id: str, parent_seed: int, leg_idx: int) -> str:
        tok = hashlib.sha256(f"{match_id}:{parent_seed}:{leg_idx}".encode()).hexdigest()[:8]
        return f"{match_id}:{tok}"

    def _rotate_2v2_pairing(
        pairing: tuple[tuple[str, str], tuple[str, str]], rep: int
    ) -> tuple[tuple[str, str], tuple[str, str]]:
        (a1, a2), (b1, b2) = pairing
        rot_idx = rep % 3
        if rot_idx == 0:
            return ((a1, a2), (b1, b2))
        if rot_idx == 1:
            return ((a1, b1), (a2, b2))
        return ((a1, b2), (a2, b1))

    for rep in range(int(replicates)):
        rep_suffix = "" if rep == 0 else f":rep{rep}"
        if "1v1" in allowed_modes:
            for gold, (a, b) in paired_1v1:
                pid = f"live1v1:{split}:{bal}:g{gold}:{block_idx:03d}{rep_suffix}"
                parent_seed = derive_leg_seed(seed_root, pid, rep)
                blk: list[MatchSpec] = []
                for leg_idx, (c0_agent, c1_agent) in enumerate(((a, b), (b, a))):
                    mid = f"{pid}:m{leg_idx}"
                    blk.append(
                        MatchSpec(
                            match_id=mid,
                            block_id=pid,
                            parent_block_id=pid,
                            mode="1v1",
                            balance=bal,
                            start_gold=gold,
                            map_name=eff_map,
                            split=split,
                            seed=parent_seed,
                            attempt_id=_leg_attempt_id(mid, parent_seed, leg_idx),
                            seats=(
                                SeatAssignment(slot=2, team=1, agent_id=c0_agent, corner=0),
                                SeatAssignment(slot=3, team=2, agent_id=c1_agent, corner=1),
                            ),
                            ausgleich=FAIR_AUSGLEICH_VALUE,
                            freeze_learning=True,
                        )
                    )
                blocks_by_mode["1v1"].append(blk)
                block_idx += 1

        if "2v2" in allowed_modes:
            for gold, base_pairing in mirrored_2v2:
                (a1, a2), (b1, b2) = _rotate_2v2_pairing(base_pairing, rep)
                pid = f"live2v2:{split}:{bal}:g{gold}:{block_idx:03d}{rep_suffix}"
                parent_seed = derive_leg_seed(seed_root, pid, rep)
                seatings = (
                    (f"{pid}:sub0", (a1, a2), (b1, b2)),
                    (f"{pid}:sub0", (b1, b2), (a1, a2)),
                    (f"{pid}:sub1", (a2, a1), (b2, b1)),
                    (f"{pid}:sub1", (b2, b1), (a2, a1)),
                )
                blk = []
                for leg_idx, (sub_bid, (t1_c0, t1_c1), (t2_c2, t2_c3)) in enumerate(seatings):
                    mid = f"{pid}:m{leg_idx}"
                    blk.append(
                        MatchSpec(
                            match_id=mid,
                            block_id=sub_bid,
                            parent_block_id=pid,
                            mode="2v2",
                            balance=bal,
                            start_gold=gold,
                            map_name=eff_map,
                            split=split,
                            seed=parent_seed,
                            attempt_id=_leg_attempt_id(mid, parent_seed, leg_idx),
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
                blocks_by_mode["2v2"].append(blk)
                block_idx += 1

        if "ffa4" in allowed_modes:
            perms = (FFA4_THREE_ORDER_PERMS[0],) if compact_ffa4 else FFA4_THREE_ORDER_PERMS
            for gold, quartet in ffa_quartets:
                pid = f"liveffa4:{split}:{bal}:g{gold}:{block_idx:03d}{rep_suffix}"
                parent_seed = derive_leg_seed(seed_root, pid, rep)
                blk = []
                leg_idx = 0
                for ord_idx, perm in enumerate(perms):
                    ordered = tuple(quartet[i] for i in perm)
                    sub_bid = f"{pid}:ord{ord_idx}"
                    for rot in range(4):
                        corners = tuple(ordered[(c + rot) % 4] for c in range(4))
                        mid = f"{pid}:o{ord_idx}:r{rot}"
                        blk.append(
                            MatchSpec(
                                match_id=mid,
                                block_id=sub_bid,
                                parent_block_id=pid,
                                mode="ffa4",
                                balance=bal,
                                start_gold=gold,
                                map_name=eff_map,
                                split=split,
                                seed=parent_seed,
                                attempt_id=_leg_attempt_id(mid, parent_seed, leg_idx),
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
                blocks_by_mode["ffa4"].append(blk)
                block_idx += 1

    specs: list[MatchSpec] = []
    max_rounds = max((len(blocks_by_mode[m]) for m in mode_order), default=0)
    for round_idx in range(max_rounds):
        for m in mode_order:
            mode_blocks = blocks_by_mode[m]
            if round_idx < len(mode_blocks):
                specs.extend(mode_blocks[round_idx])
    return specs


def build_unified_24_cell_league_schedule(
    *,
    balances: Sequence[str] = BALANCES,
    modes: Sequence[str] = ("1v1", "2v2", "ffa4"),
    map_name: str | None = None,
    split: str = "holdout",
    base_seed: int | None = None,
    packs: Sequence[str | Path] | None = None,
    replicates: int | None = None,
) -> list[MatchSpec]:
    """Build a complete 24-cell (`2 balances x 3 modes x 4 gold tiers`) live schedule with
    matching sibling seeds per parent block, independent per-leg `attempt_id`s, rotated 2v2
    partnerships, and `>= 2` independent parent blocks per cell for holdout promotion coverage."""
    split_norm = validate_split(split)
    eff_modes = validate_modes(modes)
    eff_reps = int(replicates) if replicates is not None else (2 if split_norm == "holdout" else 1)
    eff_map = (
        _normalize_map_name(map_name)
        if map_name is not None
        else (HOLDOUT_MAPS_1V1[0] if split_norm == "holdout" else DEFAULT_LEAGUE_MAP)
    )
    specs: list[MatchSpec] = []
    for b_idx, bal in enumerate(balances):
        bal_seed = None if base_seed is None else int(base_seed) + b_idx * 100_000
        specs.extend(
            build_league_schedule(
                bal,
                base_seed=bal_seed,
                modes=eff_modes,
                map_name=eff_map,
                split=split_norm,
                compact_ffa4=False,
                packs=packs,
                replicates=eff_reps,
            )
        )
    return specs


def build_league_dry_run_report(
    *,
    instance: str,
    modes: Sequence[str] = ("1v1", "2v2", "ffa4"),
    packs: Sequence[str | Path] | None = None,
    max_matches: int = DEFAULT_LEAGUE_MAX_MATCHES,
    map_name: str = DEFAULT_LEAGUE_MAP,
    base_seed: int | None = None,
    compact_ffa4: bool = False,
    split: str = "selection",
    replicates: int = 1,
    for_promotion: bool = False,
    promotion_candidate: str | None = None,
    promotion_incumbent: str | None = None,
    promotion_min_blocks: int | None = None,
    promotion_min_blocks_per_cell: int = 2,
    promotion_required_cells: Sequence[tuple[str, int, str]] | None = None,
    balance_mode: str | None = None,
    balances: Sequence[str] | None = None,
    single_balance_only: bool = False,
) -> dict[str, Any]:
    """Build a complete dry-run schedule report without touching permit files or launching SHC."""
    split_norm = validate_split(split)
    eff_modes = validate_modes(modes)
    if for_promotion and split_norm != "holdout":
        raise ValueError(f"for_promotion=True requires split='holdout', got split={split_norm!r}")
    _inst_dir, resolved_balance = _resolve_instance_dir(instance)
    if balance_mode is not None and str(balance_mode).strip():
        req_bal_mode = str(balance_mode).strip().lower()
        if req_bal_mode not in BALANCES:
            raise ValueError(f"Unsupported balance_mode: {balance_mode!r} (allowed: {BALANCES})")
        if str(instance).strip().lower() in ("hillclimb-vanilla", "hillclimb-ascension"):
            if req_bal_mode != resolved_balance:
                raise ValueError(
                    f"Conflicting instance {instance!r} (balance={resolved_balance!r}) "
                    f"and balance_mode={req_bal_mode!r}"
                )
        else:
            resolved_balance = _infer_install_balance_mode(
                _inst_dir, explicit_balance_mode=req_bal_mode
            )
    if balances is not None:
        eff_balances = tuple(dict.fromkeys(str(b).strip().lower() for b in balances))
        if not eff_balances:
            raise ValueError("balances must not be empty")
        bad_bals = [b for b in eff_balances if b not in BALANCES]
        if bad_bals:
            raise ValueError(f"Unsupported balances: {bad_bals} (allowed: {BALANCES})")
        if resolved_balance not in eff_balances:
            raise ValueError(
                f"Conflicting instance {instance!r} (balance={resolved_balance!r}) "
                f"and requested balances={eff_balances!r}"
            )
    else:
        eff_balances = (resolved_balance,)
    eff_map = _normalize_map_name(map_name)
    _labels, custom_pack_paths, custom_ai_ids = _resolve_league_packs(packs)
    full_schedule = build_league_schedule(
        eff_balances[0],
        balances=eff_balances if len(eff_balances) > 1 else None,
        base_seed=base_seed,
        modes=eff_modes,
        map_name=eff_map,
        split=split_norm,
        compact_ffa4=compact_ffa4,
        packs=packs,
        replicates=replicates,
    )
    selected = select_complete_parent_blocks(full_schedule, max_matches)

    grouped: list[tuple[str, list[MatchSpec]]] = []
    by_pid: dict[str, list[MatchSpec]] = {}
    matches_by_mode: dict[str, int] = defaultdict(int)
    blocks_by_mode: dict[str, int] = defaultdict(int)
    for sp in selected:
        pid = sp.effective_parent_block_id
        if pid not in by_pid:
            blk: list[MatchSpec] = []
            by_pid[pid] = blk
            grouped.append((pid, blk))
            blocks_by_mode[sp.mode] += 1
        by_pid[pid].append(sp)
        matches_by_mode[sp.mode] += 1

    parent_blocks = [
        {
            "parent_block_id": pid,
            "mode": blk[0].mode,
            "start_gold": int(blk[0].start_gold),
            "map": blk[0].map_name,
            "split": blk[0].split,
            "leg_count": len(blk),
            "legs": [
                {
                    "match_id": sp.match_id,
                    "block_id": sp.block_id,
                    "seed": int(sp.seed),
                    "start_gold": int(sp.start_gold),
                    "map": sp.map_name,
                    "split": sp.split,
                    "seats": [
                        {
                            "slot": int(s.slot),
                            "corner": int(s.corner),
                            "team": int(s.team),
                            "agent_id": str(s.agent_id),
                        }
                        for s in sp.seats
                    ],
                }
                for sp in blk
            ],
        }
        for pid, blk in grouped
    ]
    req_modes = list(eff_modes)
    dropped_modes = [m for m in req_modes if blocks_by_mode.get(m, 0) == 0]
    warnings: list[str] = []
    for dm in dropped_modes:
        if dm == "ffa4" and not compact_ffa4:
            warnings.append(
                f"Requested mode 'ffa4' had 0 complete blocks within max_matches={int(max_matches)} "
                f"(a full 3-order ffa4 block needs 12 legs; pass --max-matches >= 18 or --compact-ffa4)."
            )
        else:
            warnings.append(
                f"Requested mode {dm!r} had 0 complete blocks within max_matches={int(max_matches)}."
            )
    promotion_feasibility: dict[str, Any] | None = None
    if split_norm == "holdout" or for_promotion:
        if len(eff_balances) >= 2:
            feas_balances: Sequence[str] = eff_balances
        elif single_balance_only or not for_promotion:
            feas_balances = eff_balances
        else:
            feas_balances = BALANCES
        promotion_feasibility = check_promotion_schedule_feasibility(
            selected,
            candidate_id=promotion_candidate,
            incumbent_id=promotion_incumbent,
            required_cells=promotion_required_cells,
            required_balances=feas_balances,
            min_parent_blocks=promotion_min_blocks,
            min_blocks_per_cell=promotion_min_blocks_per_cell,
            require_holdout=True,
            require_mirrored_2v2=True,
            require_three_order_ffa4=not compact_ffa4,
        )
    return {
        "dry_run": True,
        "instance": instance,
        "balance_mode": resolved_balance,
        "balances": list(eff_balances),
        "single_balance_only": bool(single_balance_only),
        "split": split_norm,
        "replicates": int(replicates),
        "for_promotion": bool(for_promotion),
        "map": eff_map,
        "modes": req_modes,
        "compact_ffa4": bool(compact_ffa4),
        "max_matches": int(max_matches),
        "total_matches": len(selected),
        "total_parent_blocks": len(parent_blocks),
        "matches_by_mode": dict(matches_by_mode),
        "parent_blocks_by_mode": dict(blocks_by_mode),
        "dropped_modes": dropped_modes,
        "warnings": warnings,
        "promotion_feasibility": promotion_feasibility,
        "custom_packs": {k: str(v) for k, v in custom_pack_paths.items()},
        "custom_ai_ids": dict(custom_ai_ids),
        "parent_blocks": parent_blocks,
    }


def verify_gauntlet_match_provenance(
    tick1_snap: Mapping[str, Any] | None,
    terminal_snap: Mapping[str, Any] | None,
    *,
    expected_match_uid: str,
    expected_attempt_uid: str,
    expected_seed: int,
    expected_map: str,
    expected_gold: int,
    expected_enemy_kis: Sequence[int],
    expected_corners: Sequence[int],
    expected_balance_mode: str,
    observed_ausgleich_mem: int | None = None,
    observed_freeze_learning: bool | None = None,
    ai_errors: int = 0,
    ucp_errors: int = 0,
    halt_count: int = 0,
    ai_entered: bool = True,
    controller_ready: bool = True,
) -> dict[str, Any]:
    """Fail-closed Vanilla-Retraced 1vMany gauntlet provenance verifier (Astra P1 #8).

    Validates across BOTH Tick-1 and terminal snapshots:
    1. Every seat's AI identity (slot 1 challenger; slots 2..N exact `expected_enemy_kis`;
       no active unscheduled seats).
    2. Team coalition (slot 1 MUST be team 1; every enemy seat MUST be team 2).
    3. Controller ownership (slot 1 MUST be bot/human `human_entry != -1`; every enemy seat
       MUST remain native SHC AI `human_entry == -1`).
    4. Starting resources including pending deliveries (`goods[14]`/`gold` + `pending_start_gold`
       == `expected_gold` on EVERY active seat, fair `ausgleich == 3`, `freeze_learning is True`).
    5. Map & spawn geometry (normalized map name, seed match, and verified spawn corners/startliste).
    6. Zero controller halts/errors and verified AI entry/readiness.
    """
    errors: list[str] = []
    enemy_kis = [int(k) for k in expected_enemy_kis]
    n_enemies = len(enemy_kis)
    active_slots = list(range(1, 2 + n_enemies))
    active_slot_set = set(active_slots)
    exp_corners = [int(c) for c in expected_corners]
    seat_ownership_ok = True
    team_coalition_ok = True
    opponent_identity_ok = True
    starting_resources_ok = True
    map_and_spawn_ok = True
    controller_health_ok = True
    if len(exp_corners) != len(active_slots):
        map_and_spawn_ok = False
        errors.append(
            f"gauntlet_expected_corners_len_mismatch:{len(exp_corners)}!={len(active_slots)}"
        )
    observed_gold: dict[int, int] = {}
    observed_teams: dict[int, int] = {}
    observed_ai_types: dict[int, int] = {}

    if not controller_ready:
        controller_health_ok = False
        errors.append("gauntlet_controller_not_ready")
    if not ai_entered:
        controller_health_ok = False
        errors.append("gauntlet_ai_not_entered")
    if int(halt_count) > 0:
        controller_health_ok = False
        errors.append(f"gauntlet_controller_halts:{int(halt_count)}")
    if int(ai_errors) > 0:
        controller_health_ok = False
        errors.append(f"gauntlet_ai_errors:{int(ai_errors)}")
    if int(ucp_errors) > 0:
        controller_health_ok = False
        errors.append(f"gauntlet_ucp_errors:{int(ucp_errors)}")

    if observed_freeze_learning is not None and observed_freeze_learning is not True:
        starting_resources_ok = False
        errors.append(f"gauntlet_freeze_learning_not_true:{observed_freeze_learning!r}")

    def _index_players(snap: Mapping[str, Any], label: str) -> dict[int, Mapping[str, Any]]:
        raw_p = snap.get("players")
        by_sl: dict[int, Mapping[str, Any]] = {}
        if isinstance(raw_p, (list, tuple)):
            for row in raw_p:
                if not isinstance(row, Mapping):
                    errors.append(f"{label}_malformed_player_row")
                    continue
                sl = row.get("slot")
                if isinstance(sl, bool) or not isinstance(sl, int):
                    errors.append(f"{label}_invalid_player_slot:{sl!r}")
                    continue
                if sl in by_sl:
                    errors.append(f"{label}_duplicate_slot:{sl}")
                    continue
                by_sl[int(sl)] = row
        elif isinstance(raw_p, Mapping):
            for k, v in raw_p.items():
                if not isinstance(v, Mapping):
                    continue
                try:
                    sl_i = int(k)
                except (TypeError, ValueError):
                    continue
                by_sl[sl_i] = v
        else:
            errors.append(f"{label}_missing_players")
        return by_sl

    def _norm_map(m: str) -> str:
        s = m.strip()
        return (s[:-4] if s.lower().endswith(".map") else s).lower()

    if tick1_snap is None:
        errors.append("missing_tick1_snapshot")
        seat_ownership_ok = False
        team_coalition_ok = False
        opponent_identity_ok = False
        starting_resources_ok = False
        map_and_spawn_ok = False
    if terminal_snap is None:
        errors.append("missing_terminal_snapshot")
        seat_ownership_ok = False
        team_coalition_ok = False
        opponent_identity_ok = False
        map_and_spawn_ok = False

    t1_tick_val: int | None = None
    if tick1_snap is not None:
        raw_t1_tick = tick1_snap.get("tick")
        if (
            isinstance(raw_t1_tick, bool)
            or not isinstance(raw_t1_tick, int)
            or not (1 <= int(raw_t1_tick) <= TICK1_MAX_TICK)
        ):
            map_and_spawn_ok = False
            starting_resources_ok = False
            errors.append(
                f"tick1_invalid_opening_tick:{raw_t1_tick!r} (expected 1..{TICK1_MAX_TICK})"
            )
        else:
            t1_tick_val = int(raw_t1_tick)

    if terminal_snap is not None:
        raw_term_tick = terminal_snap.get("tick")
        if isinstance(raw_term_tick, bool) or not isinstance(raw_term_tick, int):
            map_and_spawn_ok = False
            errors.append(f"terminal_invalid_tick:{raw_term_tick!r}")
        elif t1_tick_val is not None and int(raw_term_tick) <= t1_tick_val:
            map_and_spawn_ok = False
            errors.append(f"terminal_tick_not_after_opening:{int(raw_term_tick)}<={t1_tick_val}")

    for label, snap in (("tick1", tick1_snap), ("terminal", terminal_snap)):
        if snap is None:
            continue
        aud = audit_observed_provenance(
            snap,
            expected_match_uid=expected_match_uid,
            expected_attempt_uid=expected_attempt_uid,
            expected_ausgleich=FAIR_AUSGLEICH_VALUE,
            expected_seed=expected_seed,
            expected_balance_mode=expected_balance_mode,
            observed_ausgleich_mem=observed_ausgleich_mem,
            require_human_controlled_slots=[1],
        )
        if not aud.ok:
            for err in aud.errors:
                errors.append(f"{label}_{err}")
            if aud.seat_ownership_ok is False:
                seat_ownership_ok = False

        # Explicit map & seed verification on BOTH snapshots
        obs_map = snap.get("map") if snap.get("map") is not None else snap.get("karte")
        if not isinstance(obs_map, str) or not obs_map.strip():
            map_and_spawn_ok = False
            errors.append(f"{label}_missing_map")
        elif _norm_map(obs_map) != _norm_map(expected_map):
            map_and_spawn_ok = False
            errors.append(f"{label}_map_mismatch:{obs_map!r}!={expected_map!r}")

        obs_seed = snap.get("seed")
        if isinstance(obs_seed, bool) or not isinstance(obs_seed, int):
            map_and_spawn_ok = False
            errors.append(f"{label}_missing_or_invalid_seed:{obs_seed!r}")
        elif not seed_matches_spec(obs_seed, int(expected_seed)):
            map_and_spawn_ok = False
            errors.append(f"{label}_seed_mismatch:{obs_seed}!={int(expected_seed)}")

        # Fair ausgleich & freeze_learning on Tick-1
        if label == "tick1":
            t1_aus = snap.get("ausgleich", observed_ausgleich_mem)
            if (
                isinstance(t1_aus, bool)
                or not isinstance(t1_aus, int)
                or int(t1_aus) != FAIR_AUSGLEICH_VALUE
            ):
                starting_resources_ok = False
                errors.append(f"tick1_unfair_or_missing_ausgleich:{t1_aus!r}")
            t1_frz = (
                snap.get("freeze_learning")
                if "freeze_learning" in snap
                else observed_freeze_learning
            )
            if t1_frz is not True:
                starting_resources_ok = False
                errors.append(f"tick1_freeze_learning_not_true:{t1_frz!r}")

        by_sl = _index_players(snap, label)

        # Unscheduled seats must be inactive
        for extra_slot, extra_row in sorted(by_sl.items()):
            if extra_slot in active_slot_set:
                continue
            unsched_err = _validate_unscheduled_player_row(extra_slot, extra_row)
            if unsched_err is not None:
                opponent_identity_ok = False
                errors.append(f"{label}_{unsched_err}")

        # Verify slot 1 (human/bot challenger)
        p1 = by_sl.get(1)
        if p1 is None:
            seat_ownership_ok = False
            team_coalition_ok = False
            errors.append(f"{label}_missing_human_slot_1")
        else:
            p1_he = p1.get("human_entry")
            if isinstance(p1_he, bool) or not isinstance(p1_he, int) or int(p1_he) == -1:
                seat_ownership_ok = False
                errors.append(f"{label}_slot1_not_human_controlled:{p1_he!r}")
            p1_team = p1.get("team")
            if isinstance(p1_team, bool) or not isinstance(p1_team, int) or int(p1_team) != 1:
                team_coalition_ok = False
                errors.append(f"{label}_slot1_wrong_team:{p1_team!r}!=1")
            elif label == "tick1":
                observed_teams[1] = int(p1_team)
            if label == "tick1":
                g_val, g_err = _extract_slot_gold(p1)
                if g_err is not None or g_val is None:
                    starting_resources_ok = False
                    errors.append(f"tick1_slot1_gold_invalid:{g_err}")
                else:
                    observed_gold[1] = int(g_val)
                    if int(g_val) != int(expected_gold):
                        starting_resources_ok = False
                        errors.append(
                            f"tick1_slot1_gold_mismatch:{int(g_val)}!={int(expected_gold)}"
                        )

        # Verify every enemy seat 2..1+n_enemies
        for idx, want_ai in enumerate(enemy_kis):
            eslot = 2 + idx
            erow = by_sl.get(eslot)
            if erow is None:
                opponent_identity_ok = False
                team_coalition_ok = False
                seat_ownership_ok = False
                errors.append(f"{label}_missing_opponent_slot:{eslot}")
                continue
            e_ai = erow.get("current_ai")
            if isinstance(e_ai, bool) or not isinstance(e_ai, int) or int(e_ai) != want_ai:
                opponent_identity_ok = False
                errors.append(f"{label}_opponent_ai_mismatch_slot_{eslot}:{e_ai!r}!={want_ai}")
            elif label == "tick1":
                observed_ai_types[eslot] = int(e_ai)
            e_he = erow.get("human_entry")
            if isinstance(e_he, bool) or not isinstance(e_he, int) or int(e_he) != -1:
                seat_ownership_ok = False
                errors.append(f"{label}_opponent_slot_{eslot}_not_native_ai:human_entry={e_he!r}")
            e_team = erow.get("team")
            if isinstance(e_team, bool) or not isinstance(e_team, int) or int(e_team) != 2:
                team_coalition_ok = False
                errors.append(f"{label}_opponent_slot_{eslot}_wrong_team:{e_team!r}!=2")
            elif label == "tick1":
                observed_teams[eslot] = int(e_team)
            if label == "tick1":
                eg_val, eg_err = _extract_slot_gold(erow)
                if eg_err is not None or eg_val is None:
                    starting_resources_ok = False
                    errors.append(f"tick1_slot{eslot}_gold_invalid:{eg_err}")
                else:
                    observed_gold[eslot] = int(eg_val)
                    if int(eg_val) != int(expected_gold):
                        starting_resources_ok = False
                        errors.append(
                            f"tick1_slot{eslot}_gold_mismatch:{int(eg_val)}!={int(expected_gold)}"
                        )

        # Spawn geometry verification on Tick-1: complete, independently observed corner,
        # `spawn_corners`, OR `startliste` evidence is MANDATORY! Validate EVERY present source
        # independently AND cross-check ALL present sources against each other so empty `{}`,
        # partial/unscheduled `{8: 3}`, rotated startliste, duplicate corners, or contradictory
        # top-level vs per-player corners ALWAYS fail closed!
        if label == "tick1" and len(exp_corners) == len(active_slots):
            exp_1b = list(exp_corners)
            exp_0b = [c - 1 for c in exp_corners]
            want_sl = [246] * 8
            want_sc = [0] * 8
            for s_id, c_1b in zip(active_slots, exp_corners, strict=True):
                want_sl[c_1b - 1] = s_id - 1
                want_sc[s_id - 1] = c_1b

            def _to_1b_map(
                raw_map: Mapping[int, int],
                *,
                _exp_1b: list[int] = exp_1b,
                _exp_0b: list[int] = exp_0b,
            ) -> dict[int, int]:
                if set(raw_map.keys()) == active_slot_set:
                    seq = [raw_map[sl] for sl in active_slots]
                    if seq == _exp_1b:
                        return {sl: raw_map[sl] for sl in active_slots}
                    if seq == _exp_0b:
                        return {sl: raw_map[sl] + 1 for sl in active_slots}
                vals = list(raw_map.values())
                if vals and all(1 <= v <= 8 for v in vals):
                    return {k: int(v) for k, v in raw_map.items()}
                if vals and all(0 <= v <= 7 for v in vals):
                    return {k: int(v) + 1 for k, v in raw_map.items()}
                return {k: int(v) for k, v in raw_map.items()}

            valid_complete_sources = 0
            source_maps_1b: dict[str, dict[int, int]] = {}

            # 1. Top-level `corners` mapping (validated independently)
            raw_top_corners = snap.get("corners")
            top_corners_present = raw_top_corners is not None
            if top_corners_present:
                if not isinstance(raw_top_corners, Mapping):
                    map_and_spawn_ok = False
                    errors.append(f"tick1_invalid_corners_map:{raw_top_corners!r}")
                elif not raw_top_corners:
                    map_and_spawn_ok = False
                    errors.append("tick1_empty_corners_map")
                else:
                    top_corners_map: dict[int, int] = {}
                    seen_top_keys: set[int] = set()
                    top_bad = False
                    for ck, cv in raw_top_corners.items():
                        if isinstance(ck, bool) or not isinstance(ck, (int, str)):
                            map_and_spawn_ok = False
                            top_bad = True
                            errors.append(f"tick1_invalid_corner_entry:{ck!r}:{cv!r}")
                            continue
                        try:
                            seat_k = int(str(ck).strip())
                        except (TypeError, ValueError):
                            map_and_spawn_ok = False
                            top_bad = True
                            errors.append(f"tick1_invalid_corner_key:{ck!r}")
                            continue
                        if seat_k in seen_top_keys:
                            map_and_spawn_ok = False
                            top_bad = True
                            errors.append(f"tick1_duplicate_corner_seat_key:{seat_k}:{ck!r}:{cv!r}")
                            continue
                        seen_top_keys.add(seat_k)
                        if isinstance(cv, bool) or not isinstance(cv, int):
                            map_and_spawn_ok = False
                            top_bad = True
                            errors.append(f"tick1_invalid_corner_entry:{ck!r}:{cv!r}")
                            continue
                        top_corners_map[seat_k] = int(cv)
                    extra_top = sorted(set(top_corners_map) - active_slot_set)
                    if extra_top:
                        map_and_spawn_ok = False
                        top_bad = True
                        errors.append(f"tick1_unscheduled_corner_seats:{extra_top}")
                    if len(set(top_corners_map.values())) != len(top_corners_map):
                        map_and_spawn_ok = False
                        top_bad = True
                        errors.append(f"tick1_duplicate_corner_geometry:{top_corners_map}")
                    missing_top = [sl for sl in active_slots if sl not in top_corners_map]
                    if missing_top:
                        map_and_spawn_ok = False
                        top_bad = True
                        errors.append(f"tick1_partial_corner_geometry:{missing_top}")
                    if top_corners_map:
                        source_maps_1b["corners"] = _to_1b_map(top_corners_map)
                    if not top_bad:
                        obs_seq = [top_corners_map[sl] for sl in active_slots]
                        if obs_seq != exp_1b and obs_seq != exp_0b:
                            map_and_spawn_ok = False
                            errors.append(
                                f"tick1_spawn_geometry_mismatch:observed={obs_seq}!=expected={exp_1b}"
                            )
                        else:
                            valid_complete_sources += 1

            # 2. Per-player row `corner` fields (validated independently; NEVER masked by top-level corners!)
            row_corners_map: dict[int, int] = {}
            row_corners_present = False
            row_bad = False
            for sl, row in sorted(by_sl.items()):
                if "corner" not in row or row["corner"] is None:
                    continue
                row_corners_present = True
                rc = row["corner"]
                if isinstance(rc, bool) or not isinstance(rc, int):
                    map_and_spawn_ok = False
                    row_bad = True
                    errors.append(f"tick1_invalid_corner_slot_{sl}:{rc!r}")
                else:
                    row_corners_map[sl] = int(rc)
                    if sl not in active_slot_set:
                        map_and_spawn_ok = False
                        row_bad = True
                        errors.append(f"tick1_unscheduled_row_corner_seat:{sl}")
            if row_corners_present:
                if len(set(row_corners_map.values())) != len(row_corners_map):
                    map_and_spawn_ok = False
                    row_bad = True
                    errors.append(f"tick1_duplicate_corner_geometry:{row_corners_map}")
                missing_row = [sl for sl in active_slots if sl not in row_corners_map]
                if missing_row:
                    map_and_spawn_ok = False
                    row_bad = True
                    errors.append(f"tick1_partial_corner_geometry:{missing_row}")
                if row_corners_map:
                    source_maps_1b["player_row"] = _to_1b_map(row_corners_map)
                if not row_bad:
                    obs_seq = [row_corners_map[sl] for sl in active_slots]
                    if obs_seq != exp_1b and obs_seq != exp_0b:
                        map_and_spawn_ok = False
                        errors.append(
                            f"tick1_spawn_geometry_mismatch:observed={obs_seq}!=expected={exp_1b}"
                        )
                    else:
                        valid_complete_sources += 1

            # 3. Raw 8-byte `startliste`
            raw_sl = snap.get("startliste")
            has_startliste_evidence = raw_sl is not None
            if has_startliste_evidence:
                if not isinstance(raw_sl, (list, tuple)) or len(raw_sl) != 8:
                    map_and_spawn_ok = False
                    errors.append(f"tick1_startliste_mismatch:{raw_sl!r}!={want_sl!r}")
                else:
                    norm_sl: list[int] = []
                    sl_bad = False
                    seen_sl_seats: set[int] = set()
                    sl_map_1b: dict[int, int] = {}
                    for c_idx, raw_v in enumerate(raw_sl):
                        if isinstance(raw_v, bool) or not isinstance(raw_v, int):
                            sl_bad = True
                            break
                        v = 246 if int(raw_v) == -10 else int(raw_v)
                        if v != 246:
                            if not (0 <= v <= 7) or v in seen_sl_seats:
                                sl_bad = True
                                break
                            seen_sl_seats.add(v)
                            sl_map_1b[v + 1] = c_idx + 1
                        norm_sl.append(v)
                    if not sl_bad and sl_map_1b:
                        source_maps_1b["startliste"] = sl_map_1b
                    if sl_bad or norm_sl != want_sl:
                        map_and_spawn_ok = False
                        errors.append(f"tick1_startliste_mismatch:{raw_sl!r}!={want_sl!r}")
                    else:
                        valid_complete_sources += 1

            # 4. Inverted 8-element `spawn_corners`
            raw_sc = snap.get("spawn_corners")
            has_spawn_corners_evidence = raw_sc is not None
            if has_spawn_corners_evidence:
                if not isinstance(raw_sc, (list, tuple)) or len(raw_sc) != 8:
                    map_and_spawn_ok = False
                    errors.append(f"tick1_spawn_corners_mismatch:{raw_sc!r}!={want_sc!r}")
                else:
                    sc_bad = False
                    norm_sc: list[int] = []
                    seen_sc_corners: set[int] = set()
                    sc_map_1b: dict[int, int] = {}
                    for idx_sc, raw_c in enumerate(raw_sc):
                        if isinstance(raw_c, bool) or not isinstance(raw_c, int):
                            sc_bad = True
                            break
                        c_val = int(raw_c)
                        if not (0 <= c_val <= 8):
                            sc_bad = True
                            break
                        if c_val > 0:
                            if c_val in seen_sc_corners:
                                sc_bad = True
                                break
                            seen_sc_corners.add(c_val)
                            sc_map_1b[idx_sc + 1] = c_val
                        norm_sc.append(c_val)
                    if not sc_bad and sc_map_1b:
                        source_maps_1b["spawn_corners"] = sc_map_1b
                    if sc_bad or norm_sc != want_sc:
                        map_and_spawn_ok = False
                        errors.append(f"tick1_spawn_corners_mismatch:{raw_sc!r}!={want_sc!r}")
                    else:
                        valid_complete_sources += 1

            # 5. Cross-source contradiction check across ALL present spawn representations
            src_names = list(source_maps_1b.keys())
            for i_s in range(len(src_names)):
                for j_s in range(i_s + 1, len(src_names)):
                    n_a, n_b = src_names[i_s], src_names[j_s]
                    m_a, m_b = source_maps_1b[n_a], source_maps_1b[n_b]
                    if m_a != m_b:
                        map_and_spawn_ok = False
                        errors.append(
                            f"tick1_contradictory_spawn_geometry:{n_a}={m_a}!={n_b}={m_b}"
                        )

            # 6. Mandatory complete valid evidence check (empty `{}` or unscheduled `{8: 3}` MUST fail!)
            if valid_complete_sources == 0:
                map_and_spawn_ok = False
                if not (
                    top_corners_present
                    or row_corners_present
                    or has_startliste_evidence
                    or has_spawn_corners_evidence
                ):
                    errors.append("tick1_missing_spawn_evidence")
                elif not any("corner" in e or "startliste" in e or "spawn" in e for e in errors):
                    errors.append("tick1_missing_spawn_evidence")

    dedup_errors = tuple(dict.fromkeys(errors))
    return {
        "ok": not dedup_errors,
        "errors": dedup_errors,
        "seat_ownership_ok": seat_ownership_ok,
        "team_coalition_ok": team_coalition_ok,
        "opponent_identity_ok": opponent_identity_ok,
        "starting_resources_ok": starting_resources_ok,
        "map_and_spawn_ok": map_and_spawn_ok,
        "controller_health_ok": controller_health_ok,
        "observed_gold": observed_gold,
        "observed_teams": observed_teams,
        "observed_ai_types": observed_ai_types,
    }


def build_gauntlet_schedule(
    balance_mode: str,
    *,
    base_seed: int | None = None,
    map_name: str = DEFAULT_LEAGUE_MAP,
    stages: Sequence[str] | None = None,
    pack: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Build graduated 1v3..1v7 Vanilla-Retraced allied gauntlet schedule with distinct per-leg seeds.

    When `pack` is supplied (either a built-in personality name or a path to any valid `ai-pack.v2`
    or `strategy-author.v1` JSON file), schedules every selected gauntlet stage using that resolved
    pack cleanly.
    """
    bal = str(balance_mode).strip().lower()
    eff_map = _normalize_map_name(map_name)
    seed_root = int(base_seed) if base_seed is not None else (71000 if bal == "vanilla" else 81000)
    resolved_override = resolve_pack_path(pack) if pack is not None else None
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
        eff_personality, eff_pack_path = (
            resolved_override if resolved_override is not None else resolve_pack_path(personality)
        )
        parent_id = f"gauntlet:{bal}:{tag}"
        total = 1 + len(enemy_kis)
        out.append(
            {
                "match_id": f"{bal}_{tag}_m{idx:02d}",
                "parent_block_id": parent_id,
                "tag": tag,
                "personality": eff_personality,
                "pack_path": str(eff_pack_path),
                "map": eff_map,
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


def _extract_nonneg_int_max(mapping: Mapping[str, Any], *keys: str) -> tuple[bool, int, bool]:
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


def _extract_nonneg_int(mapping: Mapping[str, Any], *keys: str) -> int:
    _found, best, _bad = _extract_nonneg_int_max(mapping, *keys)
    return best


def _extract_float(mapping: Mapping[str, Any], *keys: str) -> float | None:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            raw = mapping[key]
            if not isinstance(raw, bool) and isinstance(raw, (int, float)):
                return float(raw)
    return None


def compute_ledger_row_digest(row: Mapping[str, Any]) -> str:
    """Deterministic SHA-256 binding immutable outcome, rank, identity, and artifact digests."""
    payload = {
        "match_id": row.get("match_id"),
        "block_id": row.get("block_id"),
        "parent_block_id": row.get("parent_block_id"),
        "mode": row.get("mode"),
        "balance_mode": row.get("balance_mode"),
        "map": row.get("map"),
        "split": row.get("split"),
        "gold": row.get("gold"),
        "seed": row.get("seed"),
        "termination": row.get("termination"),
        "status": row.get("status"),
        "game_over": row.get("game_over"),
        "final_tick": row.get("final_tick"),
        "teams": row.get("teams"),
        "ranks": row.get("ranks"),
        "seat_signature": row.get("seat_signature"),
        "corner_signature": row.get("corner_signature"),
        "observation_digest": row.get("observation_digest"),
        "tick1_observation_digest": row.get("tick1_observation_digest"),
        "artifact_digest": row.get("artifact_digest"),
        "attempt_uid": row.get("attempt_uid"),
        "ausgleich": row.get("ausgleich"),
        "freeze_learning": row.get("freeze_learning"),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def evaluate_match_quality(
    match_id: str,
    metrics: Mapping[str, Any] | None,
    *,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    max_look_gap_ticks: float | None = DEFAULT_MAX_LOOK_GAP_TICKS,
    max_blind_share: float | None = DEFAULT_MAX_BLIND_SHARE,
    min_looks: int | None = None,
    require_p95: bool = False,
    require_strict_governance: bool = False,
) -> list[str]:
    """Return list of quality/latency governance violation reasons for one match (empty = clean)."""
    if not metrics:
        if require_strict_governance:
            return [
                "missing_p95",
                "ai_not_entered",
                "controller_not_ready",
                "seat_ownership_failed",
                "missing_look_count",
            ]
        return ["missing_p95"] if require_p95 else []
    reasons: list[str] = []
    if metrics.get("duplicate_match_id") is True:
        reasons.append("duplicate_match_id")
    ai_found, ai_errs, ai_bad = _extract_nonneg_int_max(
        metrics, "ai_errors", "new_ai_run_errors", "ai_run_error_count"
    )
    ucp_found, ucp_errs, ucp_bad = _extract_nonneg_int_max(
        metrics, "ucp_errors", "new_ucp3_err_fatl", "ucp3_err_fatl_count"
    )
    halt_found, halt_cnt, halt_bad = _extract_nonneg_int_max(
        metrics, "halt_count", "new_ai_halts", "ai_halt_count"
    )
    if ai_bad:
        reasons.append("invalid_ai_errors")
    elif ai_errs > 0:
        reasons.append(f"ai_errors={ai_errs}")
    elif require_strict_governance and not ai_found:
        reasons.append("missing_ai_errors")

    if ucp_bad:
        reasons.append("invalid_ucp_errors")
    elif ucp_errs > 0:
        reasons.append(f"ucp_errors={ucp_errs}")
    elif require_strict_governance and not ucp_found:
        reasons.append("missing_ucp_errors")

    if halt_bad:
        reasons.append("invalid_halt_count")
    elif halt_cnt > 0:
        reasons.append(f"halt_count={halt_cnt}")
    elif require_strict_governance and not halt_found:
        reasons.append("missing_halt_count")

    if "ai_entered" in metrics and metrics["ai_entered"] is not None:
        if metrics["ai_entered"] is not True:
            reasons.append("ai_not_entered")
    elif require_strict_governance:
        reasons.append("ai_not_entered")

    if "controller_ready" in metrics and metrics["controller_ready"] is not None:
        if metrics["controller_ready"] is not True:
            reasons.append("controller_not_ready")
    elif require_strict_governance:
        reasons.append("controller_not_ready")

    if "seat_ownership_ok" in metrics and metrics["seat_ownership_ok"] is not None:
        if metrics["seat_ownership_ok"] is not True:
            reasons.append("seat_ownership_failed")
    elif require_strict_governance:
        reasons.append("seat_ownership_failed")

    final_tick: int | None = None
    for tk in ("final_tick", "terminal_tick", "duration_ticks"):
        raw_tk = metrics.get(tk)
        if isinstance(raw_tk, int) and not isinstance(raw_tk, bool):
            final_tick = raw_tk
            break
    effective_min_looks = (
        int(min_looks)
        if min_looks is not None
        else (3 if (final_tick is not None and final_tick >= 600) else 1)
    )
    if "look_count" in metrics and metrics["look_count"] is not None:
        raw_lc = metrics["look_count"]
        if isinstance(raw_lc, bool) or not isinstance(raw_lc, int):
            reasons.append(f"insufficient_looks={raw_lc!r}<{effective_min_looks}")
        elif raw_lc < effective_min_looks:
            reasons.append(f"insufficient_looks={raw_lc}<{effective_min_looks}")
    elif require_strict_governance or ("look_count" in metrics and metrics["look_count"] is None):
        reasons.append("missing_look_count")

    if "p95_ticks_per_look" in metrics:
        raw_p95 = metrics["p95_ticks_per_look"]
        if raw_p95 is None:
            reasons.append("missing_p95")
        elif (
            isinstance(raw_p95, bool)
            or not isinstance(raw_p95, (int, float))
            or not math.isfinite(float(raw_p95))
        ):
            reasons.append(f"invalid_p95={raw_p95!r}")
        else:
            p95 = float(raw_p95)
            if p95 <= 0.0:
                reasons.append("missing_p95")
            elif p95 > float(max_p95_ticks):
                reasons.append(f"p95_ticks_per_look={p95:.1f}>{float(max_p95_ticks):.1f}")
    elif require_p95 or require_strict_governance:
        reasons.append("missing_p95")

    expected_slot_keys: list[str] = []
    raw_exp_slots = metrics.get("expected_slots")
    if isinstance(raw_exp_slots, (list, tuple, set)):
        for item in raw_exp_slots:
            if isinstance(item, int) and not isinstance(item, bool):
                expected_slot_keys.append(str(int(item)))
    raw_seat_sig = metrics.get("seat_signature")
    if isinstance(raw_seat_sig, (list, tuple)):
        for item in raw_seat_sig:
            if (
                isinstance(item, (list, tuple))
                and item
                and isinstance(item[0], int)
                and not isinstance(item[0], bool)
            ):
                expected_slot_keys.append(str(int(item[0])))
    raw_seat_asgn = metrics.get("seat_assignments")
    if isinstance(raw_seat_asgn, (list, tuple)):
        for item in raw_seat_asgn:
            if (
                isinstance(item, Mapping)
                and isinstance(item.get("slot"), int)
                and not isinstance(item.get("slot"), bool)
            ):
                expected_slot_keys.append(str(int(item["slot"])))
    expected_slot_keys = sorted(set(expected_slot_keys))

    per_seat_entered = metrics.get("per_seat_ai_entered")
    if isinstance(per_seat_entered, Mapping) and per_seat_entered:
        for s_key, entered_val in sorted(per_seat_entered.items()):
            if entered_val is not True:
                reasons.append(f"seat_{s_key}_not_entered")
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_entered:
                reasons.append(f"missing_seat_{exp_s}_ai_entered")
    elif require_strict_governance:
        reasons.append("missing_per_seat_ai_entered")

    per_seat_looks = metrics.get("per_seat_looks")
    if isinstance(per_seat_looks, Mapping) and per_seat_looks:
        for s_key, lc_val in sorted(per_seat_looks.items()):
            if isinstance(lc_val, bool) or not isinstance(lc_val, int):
                reasons.append(f"seat_{s_key}_insufficient_looks={lc_val!r}<{effective_min_looks}")
            elif lc_val < effective_min_looks:
                reasons.append(f"seat_{s_key}_insufficient_looks={lc_val}<{effective_min_looks}")
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_looks:
                reasons.append(f"missing_seat_{exp_s}_looks")
    elif require_strict_governance:
        reasons.append("missing_per_seat_looks")

    per_seat_p95 = metrics.get("per_seat_p95")
    if isinstance(per_seat_p95, Mapping) and per_seat_p95:
        for s_key, p_val in sorted(per_seat_p95.items()):
            if p_val is None:
                reasons.append(f"seat_{s_key}_missing_p95")
            elif (
                isinstance(p_val, bool)
                or not isinstance(p_val, (int, float))
                or not math.isfinite(float(p_val))
                or float(p_val) <= 0.0
            ):
                reasons.append(f"seat_{s_key}_invalid_p95={p_val!r}")
            elif float(p_val) > float(max_p95_ticks):
                reasons.append(f"seat_{s_key}_p95={float(p_val):.1f}>{float(max_p95_ticks):.1f}")
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_p95:
                reasons.append(f"missing_seat_{exp_s}_p95")
    elif require_strict_governance:
        reasons.append("missing_per_seat_p95")

    per_seat_max_gap = metrics.get("per_seat_max_gap")
    if isinstance(per_seat_max_gap, Mapping) and per_seat_max_gap:
        for s_key, g_val in sorted(per_seat_max_gap.items()):
            if g_val is None:
                reasons.append(f"seat_{s_key}_missing_max_gap")
            elif (
                isinstance(g_val, bool)
                or not isinstance(g_val, (int, float))
                or not math.isfinite(float(g_val))
                or float(g_val) < 0.0
            ):
                reasons.append(f"seat_{s_key}_invalid_max_gap={g_val!r}")
            elif max_look_gap_ticks is not None and float(g_val) > float(max_look_gap_ticks):
                reasons.append(
                    f"seat_{s_key}_max_gap={float(g_val):.1f}>{float(max_look_gap_ticks):.1f}"
                )
        for exp_s in expected_slot_keys:
            if exp_s not in per_seat_max_gap:
                reasons.append(f"missing_seat_{exp_s}_max_gap")
    elif require_strict_governance:
        reasons.append("missing_per_seat_max_gap")

    if max_look_gap_ticks is not None:
        if "max_look_gap_ticks" in metrics:
            raw_gap = metrics["max_look_gap_ticks"]
            if raw_gap is None:
                reasons.append("missing_max_look_gap")
            elif (
                isinstance(raw_gap, bool)
                or not isinstance(raw_gap, (int, float))
                or not math.isfinite(float(raw_gap))
                or float(raw_gap) < 0.0
            ):
                reasons.append(f"invalid_max_look_gap={raw_gap!r}")
            elif float(raw_gap) > float(max_look_gap_ticks):
                reasons.append(
                    f"max_look_gap_ticks={float(raw_gap):.1f}>{float(max_look_gap_ticks):.1f}"
                )
        elif require_strict_governance:
            reasons.append("missing_max_look_gap")

    if max_blind_share is not None:
        if "max_blind_share" in metrics:
            raw_bs = metrics["max_blind_share"]
            if raw_bs is None:
                reasons.append("missing_blind_share")
            elif (
                isinstance(raw_bs, bool)
                or not isinstance(raw_bs, (int, float))
                or not math.isfinite(float(raw_bs))
                or float(raw_bs) < 0.0
            ):
                reasons.append(f"invalid_blind_share={raw_bs!r}")
            elif float(raw_bs) > float(max_blind_share):
                reasons.append(f"blind_share={float(raw_bs):.3f}>{float(max_blind_share):.3f}")
        elif require_strict_governance:
            reasons.append("missing_blind_share")

    return reasons


def _merge_metrics_worst_case(
    base: Mapping[str, Any],
    supplement: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Delegate worst-case monotonic metric merging to the shared validator in `ratings.py`."""
    return merge_metrics_worst_case(base, supplement)


def compute_governed_ratings(
    outcomes: Sequence[MatchOutcome],
    *,
    expected_schedule: Sequence[Any] | Mapping[str, Any] | None = None,
    quality_by_match_id: Mapping[str, Mapping[str, Any]] | None = None,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    max_look_gap_ticks: float | None = DEFAULT_MAX_LOOK_GAP_TICKS,
    max_blind_share: float | None = DEFAULT_MAX_BLIND_SHARE,
    min_looks: int | None = None,
    require_p95: bool = False,
    require_strict_governance: bool = False,
    anchor_agent: str = DEFAULT_ANCHOR_AGENT,
    anchor_rating: float = DEFAULT_ANCHOR_RATING,
    n_resamples: int = 1000,
    seed: int = 20260226,
    require_complete_blocks: bool = True,
    require_mirrored_2v2: bool = True,
    require_three_order_ffa4: bool = True,
) -> dict[str, Any]:
    """Compute governed Plackett-Luce ratings & 95% paired-block bootstrap CIs.

    Uses the single shared competitive eligibility validator in `tools/league/ratings.py`
    when `require_strict_governance=True` and strictly separates asymmetric gauntlet records
    from symmetric Plackett-Luce ratings.
    """
    flagged_matches: dict[str, list[str]] = {}
    flagged_parent_ids: set[str] = set()
    governed_outcomes: list[MatchOutcome] = []
    termination_counts: dict[str, int] = defaultdict(int)

    sched_slots_by_mid: dict[str, list[int]] = {}
    sched_spec_by_mid: dict[str, Any] = {}
    if expected_schedule is not None:
        sched_items = (
            expected_schedule.values()
            if isinstance(expected_schedule, Mapping)
            else expected_schedule
        )
        for sp in sched_items:
            sp_mid = getattr(sp, "match_id", None)
            sp_seats = getattr(sp, "seats", None)
            if sp_mid is not None:
                sched_spec_by_mid[str(sp_mid)] = sp
            if sp_mid is not None and sp_seats:
                sched_slots_by_mid[str(sp_mid)] = [int(s.slot) for s in sp_seats]

    t1_digest_mids: dict[str, set[str]] = defaultdict(set)
    asymmetric_gauntlet_excluded = 0
    for outcome in outcomes:
        t1_d = outcome.metadata.get("tick1_observation_digest")
        if isinstance(t1_d, str) and t1_d.strip():
            t1_digest_mids[t1_d.strip()].add(outcome.match_id)
    dup_t1_digests = {d for d, mids in t1_digest_mids.items() if len(mids) > 1}

    asymmetric_gauntlet_excluded = 0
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

        # Astra P1 #8: Asymmetric gauntlet results MUST NEVER enter symmetric Plackett-Luce ratings!
        if (
            str(outcome.mode).strip().lower().startswith("gauntlet")
            or outcome.metadata.get("rating_eligible") is False
            or str(outcome.metadata.get("provenance_scope", "")).strip().lower()
            == "asymmetric_gauntlet"
        ):
            asymmetric_gauntlet_excluded += 1
            new_meta = dict(outcome.metadata)
            new_meta["unverified"] = True
            new_meta["failure_reason"] = "asymmetric_gauntlet_excluded_from_ratings"
            flagged_matches[outcome.match_id] = ["asymmetric_gauntlet_not_rating_eligible"]
            flagged_parent_ids.add(outcome.effective_parent_block_id)
            governed_outcomes.append(replace(outcome, status="invalid", metadata=new_meta))
            continue

        base_metrics: dict[str, Any] = {"duration_ticks": outcome.duration_ticks}
        base_metrics.update(outcome.metadata)
        supp_metrics = (
            quality_by_match_id.get(outcome.match_id) if quality_by_match_id is not None else None
        )
        merged_metrics = _merge_metrics_worst_case(base_metrics, supp_metrics)
        if outcome.match_id in sched_slots_by_mid:
            merged_metrics["expected_slots"] = sched_slots_by_mid[outcome.match_id]

        t1_d = outcome.metadata.get("tick1_observation_digest")
        if isinstance(t1_d, str) and t1_d.strip() in dup_t1_digests:
            new_meta = dict(outcome.metadata)
            new_meta["unverified"] = True
            new_meta["failure_reason"] = "duplicate_tick1_observation_digest"
            flagged_matches[outcome.match_id] = ["duplicate_tick1_observation_digest"]
            flagged_parent_ids.add(outcome.effective_parent_block_id)
            governed_outcomes.append(replace(outcome, status="invalid", metadata=new_meta))
            continue

        if merged_metrics.get("duplicate_match_id") is True:
            new_meta = dict(outcome.metadata)
            new_meta["unverified"] = True
            new_meta["failure_reason"] = "duplicate_match_id_in_ledger"
            flagged_matches[outcome.match_id] = ["duplicate_match_id"]
            flagged_parent_ids.add(outcome.effective_parent_block_id)
            governed_outcomes.append(replace(outcome, status="invalid", metadata=new_meta))
            continue

        # Astra P0 #2: Shared competitive eligibility validator (`ratings.py`) used uniformly
        # across `ratings.py`, `hillclimb.py`, and `live_batch.py`!
        if require_strict_governance and outcome.status in (
            "completed",
            "tick_cap",
            "draw",
            "stalemate",
        ):
            elig = validate_competitive_outcome_eligibility(
                outcome,
                expected_spec=sched_spec_by_mid.get(outcome.match_id),
                quality_metrics=supp_metrics,
                max_p95_ticks=max_p95_ticks,
                max_look_gap_ticks=max_look_gap_ticks,
                max_blind_share=max_blind_share,
                min_looks=min_looks,
                require_quality_metrics=True,
                require_controller_evidence=True,
                require_per_seat_metrics=True,
            )
            if not elig.eligible:
                flagged_matches[outcome.match_id] = list(elig.reasons)
                flagged_parent_ids.add(outcome.effective_parent_block_id)
                new_meta = dict(outcome.metadata)
                if elig.category == "corrupted":
                    new_meta["unverified"] = True
                    new_meta["failure_reason"] = elig.reasons[0] if elig.reasons else "ineligible"
                    governed_outcomes.append(replace(outcome, status="invalid", metadata=new_meta))
                else:
                    new_meta["quality_flagged"] = True
                    new_meta["quality_reasons"] = tuple(elig.reasons)
                    new_meta.setdefault("failure_reason", "quality_gate_failed")
                    governed_outcomes.append(replace(outcome, status="crash", metadata=new_meta))
                continue

        q_reasons = evaluate_match_quality(
            outcome.match_id,
            merged_metrics,
            max_p95_ticks=max_p95_ticks,
            max_look_gap_ticks=max_look_gap_ticks,
            max_blind_share=max_blind_share,
            min_looks=min_looks,
            require_p95=require_p95,
            require_strict_governance=require_strict_governance,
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

    if require_strict_governance:
        seen_revs: set[str] = set()
        for o in governed_outcomes:
            if o.status not in ("completed", "tick_cap", "draw", "stalemate"):
                continue
            cp = o.metadata.get("code_provenance")
            rev_val = None
            if isinstance(cp, Mapping):
                for rk in ("code_hash", "git_head", "revision"):
                    rv = cp.get(rk)
                    if isinstance(rv, str) and rv.strip():
                        rev_val = rv.strip()
                        break
            if rev_val is None:
                for rk in ("code_hash", "revision", "git_head"):
                    rv = o.metadata.get(rk)
                    if isinstance(rv, str) and rv.strip():
                        rev_val = rv.strip()
                        break
            if rev_val is not None:
                seen_revs.add(rev_val)
        if len(seen_revs) > 1:
            rewritten: list[MatchOutcome] = []
            for o in governed_outcomes:
                if o.status in ("completed", "tick_cap", "draw", "stalemate"):
                    flagged_matches.setdefault(o.match_id, []).append("mixed_code_revisions")
                    flagged_parent_ids.add(o.effective_parent_block_id)
                    m_rev = dict(o.metadata)
                    m_rev["unverified"] = True
                    m_rev["failure_reason"] = "mixed_code_revisions"
                    rewritten.append(replace(o, status="invalid", metadata=m_rev))
                else:
                    rewritten.append(o)
            governed_outcomes = rewritten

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
        "asymmetric_gauntlet_excluded": asymmetric_gauntlet_excluded,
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


def _archive_match_stem(archive: Path) -> str:
    """Strip `.snapshots-<part>.jsonl.gz` or `.jsonl.gz` to pair header & snapshot files."""
    name = archive.name
    if ".snapshots-" in name:
        return name.split(".snapshots-", 1)[0]
    if name.endswith(".jsonl.gz"):
        return name[: -len(".jsonl.gz")]
    return archive.stem


def _evaluate_single_match_siege(
    snapshots: Sequence[tuple[int, dict[str, Any]]],
    *,
    match_seat: int | None,
    min_catapult_displacement: int,
    min_ballista_persist_ticks: int,
    ammo_starvation_snapshots: int = 10,
    movement_stall_snapshots: int = 10,
    stationary_stall_snapshots: int = 20,
) -> dict[str, Any]:
    """Evaluate aggregate AND strict per-engine siege criteria strictly WITHIN one single match.

    Tracks EVERY own Catapult (`UT_S_CATAPULT=39`) and Trebuchet (`UT_S_TREBUCHET=40`)
    individually (splitting reused unit slots on `uid` or type change) so a healthy engine
    can NEVER mask a stalled engine (`movement_failed`) or an ammo-starved engine (`ammo_starved`).
    """
    ordered = sorted(snapshots, key=lambda item: item[0])
    if match_seat is None:
        empty_any = {
            "catapult_displaced": False,
            "catapult_spent_ammo": False,
            "enemy_fortification_damaged": False,
            "tower_ballista_manned_and_persisted": False,
        }
        return {
            "seat": None,
            "seat_resolved": False,
            "snapshot_count": len(ordered),
            "checks": {
                **empty_any,
                "no_stalled_engines": True,
                "no_ammo_starved_engines": True,
            },
            "any_engine_checks": empty_any,
            "per_engine_all_passed": False,
            "metrics": {
                "max_catapult_displacement": 0,
                "total_catapult_ammo_spent": 0,
                "fortifications_damaged": 0,
                "fortifications_destroyed": 0,
                "max_ballista_persist_ticks": 0,
                "ballista_manned_observed": False,
                "per_engine": {},
                "stalled_engines": [],
                "ammo_starved_engines": [],
            },
            "all_siege_checks_passed": False,
        }

    # Per-engine tracking for own Catapults (39) & Trebuchets (40) with UID/type reuse separation
    last_type_by_nr: dict[int, int] = {}
    gen_by_nr: dict[int, int] = {}
    engines_state: dict[str, dict[str, Any]] = {}

    bal_first_tick: dict[tuple[int, int], int] = {}
    bal_last_tick: dict[tuple[int, int], int] = {}
    bal_manned: dict[tuple[int, int], bool] = {}

    fort_max_hp: dict[tuple[int, int], int] = {}
    fort_last_hp: dict[tuple[int, int], int] = {}
    fort_seen_ticks: dict[tuple[int, int], list[int]] = defaultdict(list)
    match_ticks: list[int] = []

    for tick, snap in ordered:
        match_ticks.append(tick)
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
                i_uid = idx.get("uid")
                for r in rows:
                    owner = int(r[i_own])
                    if owner != match_seat:
                        continue
                    utype = int(r[i_typ])
                    nr = int(r[i_nr])
                    prev_type = last_type_by_nr.get(nr)
                    if prev_type is not None and prev_type != utype:
                        gen_by_nr[nr] = gen_by_nr.get(nr, 0) + 1
                    last_type_by_nr[nr] = utype

                    key = (owner, nr)
                    if utype in (UT_S_CATAPULT, UT_S_TREBUCHET):
                        ux, uy = int(r[i_x]), int(r[i_y])
                        raw_uid = (
                            int(r[i_uid]) if (i_uid is not None and r[i_uid] is not None) else None
                        )
                        if raw_uid is not None and raw_uid > 0:
                            eng_key = f"{nr}:uid{raw_uid}"
                        else:
                            gen = gen_by_nr.get(nr, 0)
                            eng_key = f"{nr}" if gen == 0 else f"{nr}#g{gen}"
                        est = engines_state.get(eng_key)
                        if est is None:
                            est = {
                                "nr": nr,
                                "uid": raw_uid,
                                "type": utype,
                                "first_tick": tick,
                                "last_tick": tick,
                                "snapshots_alive": 0,
                                "first_pos": (ux, uy),
                                "last_pos": (ux, uy),
                                "max_displacement": 0,
                                "prev_ammo": None,
                                "ammo_spent": 0,
                                "reloads_observed": 0,
                                "zero_ammo_snapshots": 0,
                                "cur_zero_streak": 0,
                                "max_zero_streak_after_fire": 0,
                                "stationary_snapshots": 0,
                                "stationary_tile": None,
                                "cur_stationary_streak": 0,
                                "max_stationary_streak": 0,
                            }
                            engines_state[eng_key] = est
                        est["last_tick"] = tick
                        est["snapshots_alive"] += 1
                        est["last_pos"] = (ux, uy)
                        x0, y0 = est["first_pos"]
                        disp = max(abs(ux - x0), abs(uy - y0))
                        if disp > est["max_displacement"]:
                            est["max_displacement"] = disp
                        if disp <= 2:
                            est["stationary_snapshots"] += 1
                        ammo_delta = 0
                        if i_ammo is not None and r[i_ammo] is not None:
                            ammo = max(0, int(r[i_ammo]))
                            prev_a = est["prev_ammo"]
                            if prev_a is not None:
                                ammo_delta = ammo - prev_a
                                if ammo < prev_a:
                                    est["ammo_spent"] += prev_a - ammo
                                elif ammo > prev_a:
                                    est["reloads_observed"] += 1
                            est["prev_ammo"] = ammo
                            if ammo == 0:
                                est["zero_ammo_snapshots"] += 1
                                est["cur_zero_streak"] += 1
                                if (
                                    est["ammo_spent"] > 0
                                    and est["cur_zero_streak"] > est["max_zero_streak_after_fire"]
                                ):
                                    est["max_zero_streak_after_fire"] = est["cur_zero_streak"]
                            else:
                                est["cur_zero_streak"] = 0
                        # Track consecutive stationary streak (even after initial displacement from spawn!)
                        st_tile = est["stationary_tile"]
                        if st_tile is None:
                            est["stationary_tile"] = (ux, uy)
                            est["cur_stationary_streak"] = 1
                        elif (
                            max(abs(ux - st_tile[0]), abs(uy - st_tile[1])) <= 1 and ammo_delta == 0
                        ):
                            est["cur_stationary_streak"] += 1
                        else:
                            est["stationary_tile"] = (ux, uy)
                            est["cur_stationary_streak"] = 1
                        if est["cur_stationary_streak"] > est["max_stationary_streak"]:
                            est["max_stationary_streak"] = est["cur_stationary_streak"]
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
                    if owner == match_seat:
                        continue
                    bid = int(r[i_id])
                    hp = int(r[i_hp])
                    fkey = (owner, bid)
                    fort_seen_ticks[fkey].append(tick)
                    if fkey not in fort_max_hp:
                        fort_max_hp[fkey] = hp
                    elif hp > fort_max_hp[fkey]:
                        fort_max_hp[fkey] = hp
                    fort_last_hp[fkey] = hp

    last_match_tick = max(match_ticks) if match_ticks else 0
    forts_damaged = 0
    forts_destroyed = 0
    for fkey, max_hp in fort_max_hp.items():
        last_hp = fort_last_hp[fkey]
        last_seen = max(fort_seen_ticks[fkey])
        if last_hp < max_hp:
            forts_damaged += 1
        if last_match_tick > 0 and last_seen < last_match_tick:
            forts_destroyed += 1

    per_engine_report: dict[str, dict[str, Any]] = {}
    stalled_engines: list[str] = []
    ammo_starved_engines: list[str] = []
    cat_disps: list[int] = []
    total_ammo_spent = 0

    for eng_key in sorted(engines_state):
        est = engines_state[eng_key]
        is_cat = est["type"] == UT_S_CATAPULT
        if is_cat:
            cat_disps.append(est["max_displacement"])
        total_ammo_spent += est["ammo_spent"]
        # OpenSHC ground truth: Trebuchets (40) are immobile; only Catapults (39) can fail movement!
        # Catch BOTH never-left-spawn stalls AND post-travel stationary stalls (e.g. 297#g2).
        movement_failed = bool(
            is_cat
            and est["ammo_spent"] == 0
            and (
                (
                    est["snapshots_alive"] >= int(movement_stall_snapshots)
                    and est["max_displacement"] < int(min_catapult_displacement)
                )
                or est["max_stationary_streak"] >= int(stationary_stall_snapshots)
            )
        )
        ammo_starved = bool(est["max_zero_streak_after_fire"] >= int(ammo_starvation_snapshots))
        if movement_failed:
            stalled_engines.append(eng_key)
        if ammo_starved:
            ammo_starved_engines.append(eng_key)
        per_engine_report[eng_key] = {
            "nr": est["nr"],
            "uid": est["uid"],
            "type": est["type"],
            "first_tick": est["first_tick"],
            "last_tick": est["last_tick"],
            "snapshots_alive": est["snapshots_alive"],
            "first_pos": list(est["first_pos"]),
            "last_pos": list(est["last_pos"]),
            "max_displacement": est["max_displacement"],
            "ammo_spent": est["ammo_spent"],
            "reloads_observed": est["reloads_observed"],
            "zero_ammo_snapshots": est["zero_ammo_snapshots"],
            "max_consecutive_zero_ammo": est["max_zero_streak_after_fire"],
            "ammo_starved": ammo_starved,
            "stationary_snapshots": est["stationary_snapshots"],
            "max_stationary_streak": est["max_stationary_streak"],
            "movement_failed": movement_failed,
        }

    max_cat_disp = max(cat_disps, default=0)
    max_bal_persist = 0
    bal_manned_and_persisted = False
    bal_manned_any = any(bal_manned.values())
    for key, t0 in bal_first_tick.items():
        persist = bal_last_tick[key] - t0
        if persist > max_bal_persist:
            max_bal_persist = persist
        if persist > int(min_ballista_persist_ticks) and bal_manned.get(key, False):
            bal_manned_and_persisted = True

    any_engine_checks = {
        "catapult_displaced": max_cat_disp >= int(min_catapult_displacement),
        "catapult_spent_ammo": total_ammo_spent > 0,
        "enemy_fortification_damaged": (forts_damaged > 0 or forts_destroyed > 0),
        "tower_ballista_manned_and_persisted": bal_manned_and_persisted,
    }
    no_stalled = len(stalled_engines) == 0
    no_starved = len(ammo_starved_engines) == 0
    per_engine_all_passed = bool(no_stalled and no_starved and len(per_engine_report) > 0)
    m_checks = {
        **any_engine_checks,
        "no_stalled_engines": no_stalled,
        "no_ammo_starved_engines": no_starved,
    }
    return {
        "seat": match_seat,
        "seat_resolved": True,
        "snapshot_count": len(ordered),
        "checks": m_checks,
        "any_engine_checks": any_engine_checks,
        "per_engine_all_passed": per_engine_all_passed,
        "metrics": {
            "max_catapult_displacement": max_cat_disp,
            "total_catapult_ammo_spent": total_ammo_spent,
            "fortifications_damaged": forts_damaged,
            "fortifications_destroyed": forts_destroyed,
            "max_ballista_persist_ticks": max_bal_persist,
            "ballista_manned_observed": bal_manned_any,
            "per_engine": per_engine_report,
            "stalled_engines": stalled_engines,
            "ammo_starved_engines": ammo_starved_engines,
        },
        "all_siege_checks_passed": all(m_checks.values()),
    }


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
    """Verify all 6 live siege acceptance criteria strictly partitioned by match identity:

    (a) Catapult (`UT_S_CATAPULT=39`) changed tile (`displacement >= 15` tiles) within a match,
    (b) Catapult spent `stone_ammo` within a match,
    (c) Enemy fortification lost HP or was destroyed within a match,
    (d) Tower Ballista (`UT_S_BALLISTA=61`) persisted `> 1,200` ticks & manned (`state != 6`) within a match,
    (e) Zero truncated `.jsonl.gz` archives,
    (f) Zero AI/UCP errors or HALTs with mandatory error-evidence verification (auto-discovers
        sibling `ai_run*.log`, `ucp3.log`, `gauntlet_outcomes.jsonl`, `outcomes.jsonl` in
        `match_dir` and `match_dir.parent` when not explicitly supplied; fails closed if no
        error evidence source exists).
    """
    base = Path(match_dir)
    base_resolved = base.resolve() if base.exists() else base
    archives = sorted(base.rglob("*.jsonl.gz")) if base.is_dir() else []

    truncated_archives: list[dict[str, str]] = []
    # Step 1: Pair `<stem>.jsonl.gz` with `<stem>.snapshots-*.jsonl.gz` in the same directory
    file_groups: dict[tuple[Path, str], dict[str, Any]] = {}
    for archive in archives:
        gkey = (archive.parent.resolve(), _archive_match_stem(archive))
        grp = file_groups.setdefault(
            gkey,
            {
                "match_ids": set(),
                "seats": set(),
                "snapshots": [],
                "archives": [],
            },
        )
        grp["archives"].append(archive)
        ok, rows, err = _check_gzip_jsonl_integrity(archive)
        if not ok:
            truncated_archives.append({"path": str(archive), "error": str(err)})
        for row in rows:
            kind = row.get("kind")
            if kind == "header":
                raw_mid = row.get("match") or row.get("match_uid")
                if isinstance(raw_mid, str) and raw_mid.strip():
                    grp["match_ids"].add(raw_mid.strip())
                raw_seat = row.get("seat")
                if isinstance(raw_seat, int) and not isinstance(raw_seat, bool):
                    grp["seats"].add(int(raw_seat))
            elif kind == "snapshot":
                raw_tick = row.get("tick")
                if isinstance(raw_tick, int) and not isinstance(raw_tick, bool):
                    grp["snapshots"].append((int(raw_tick), row))

    # Step 2: Partition strictly by match identity (`header["match"]` when present, else relative stem)
    match_buckets: dict[str, dict[str, Any]] = {}
    for (parent_dir, stem), grp in sorted(
        file_groups.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])
    ):
        try:
            rel_dir = parent_dir.relative_to(base_resolved)
            stem_label = stem if str(rel_dir) == "." else f"{rel_dir.as_posix()}/{stem}"
        except ValueError:
            stem_label = f"{parent_dir.as_posix()}/{stem}"

        if len(grp["match_ids"]) > 1:
            truncated_archives.extend(
                f"{p} (conflicting_match_headers:{sorted(grp['match_ids'])})"
                for p in grp["archives"]
            )
            continue

        if len(grp["match_ids"]) == 1:
            base_mid = next(iter(grp["match_ids"]))
            if len(grp["seats"]) == 1:
                seat_val = next(iter(grp["seats"]))
                # Distinguish different bot seats recorded separately under a shared match_uid
                bucket_id = (
                    f"{base_mid}:seat{seat_val}"
                    if base_mid in match_buckets and match_buckets[base_mid]["seats"] != {seat_val}
                    else base_mid
                )
            else:
                bucket_id = base_mid
        else:
            bucket_id = stem_label

        bucket = match_buckets.setdefault(
            bucket_id,
            {"seats": set(), "snapshots": [], "archives": []},
        )
        bucket["seats"].update(grp["seats"])
        bucket["snapshots"].extend(grp["snapshots"])
        bucket["archives"].extend(grp["archives"])

    # Step 3: Evaluate EVERY match strictly on its own snapshots & own header seat (fail closed if seat unknown!)
    matches_report: dict[str, dict[str, Any]] = {}
    for mid, bucket in sorted(match_buckets.items()):
        if seat is not None:
            resolved_seat: int | None = int(seat)
        elif len(bucket["seats"]) == 1:
            resolved_seat = next(iter(bucket["seats"]))
        else:
            resolved_seat = None
        matches_report[mid] = _evaluate_single_match_siege(
            bucket["snapshots"],
            match_seat=resolved_seat,
            min_catapult_displacement=min_catapult_displacement,
            min_ballista_persist_ticks=min_ballista_persist_ticks,
        )

    cat_displaced_ok = any(m["checks"]["catapult_displaced"] for m in matches_report.values())
    cat_ammo_ok = any(m["checks"]["catapult_spent_ammo"] for m in matches_report.values())
    fort_damaged_ok = any(
        m["checks"]["enemy_fortification_damaged"] for m in matches_report.values()
    )
    bal_ok = any(
        m["checks"]["tower_ballista_manned_and_persisted"] for m in matches_report.values()
    )
    all_stalled_engines = [
        f"{mid}:{ek}"
        for mid, m in sorted(matches_report.items())
        for ek in m["metrics"].get("stalled_engines", ())
    ]
    all_starved_engines = [
        f"{mid}:{ek}"
        for mid, m in sorted(matches_report.items())
        for ek in m["metrics"].get("ammo_starved_engines", ())
    ]
    no_stalled_ok = len(all_stalled_engines) == 0
    no_starved_ok = len(all_starved_engines) == 0
    single_match_all_ok = any(m["all_siege_checks_passed"] for m in matches_report.values())
    per_engine_all_ok = bool(
        matches_report and no_stalled_ok and no_starved_ok and single_match_all_ok
    )

    max_cat_disp = max(
        (m["metrics"]["max_catapult_displacement"] for m in matches_report.values()), default=0
    )
    total_ammo_spent = sum(
        m["metrics"]["total_catapult_ammo_spent"] for m in matches_report.values()
    )
    forts_damaged = sum(m["metrics"]["fortifications_damaged"] for m in matches_report.values())
    forts_destroyed = sum(m["metrics"]["fortifications_destroyed"] for m in matches_report.values())
    max_bal_persist = max(
        (m["metrics"]["max_ballista_persist_ticks"] for m in matches_report.values()), default=0
    )
    bal_manned_any = any(m["metrics"]["ballista_manned_observed"] for m in matches_report.values())

    # Step 4: Auto-discover sibling AI/UCP logs & outcome ledgers when not explicitly passed,
    # and REQUIRE at least one error-evidence source (fail closed on zero evidence!).
    search_dirs: list[Path] = []
    if base.is_dir():
        search_dirs.append(base)
    if base.parent != base and base.parent.is_dir():
        search_dirs.append(base.parent)

    resolved_ai_logs: list[Path]
    if ai_log_paths is not None:
        resolved_ai_logs = [Path(lp) for lp in ai_log_paths]
    else:
        found_ai: set[Path] = set()
        for d in search_dirs:
            for p in d.glob("ai_run*.log"):
                if p.is_file():
                    found_ai.add(p.resolve())
        resolved_ai_logs = sorted(found_ai)

    resolved_ucp_logs: list[Path]
    if ucp_log_paths is not None:
        resolved_ucp_logs = [Path(lp) for lp in ucp_log_paths]
    else:
        found_ucp: set[Path] = set()
        for d in search_dirs:
            p = d / "ucp3.log"
            if p.is_file():
                found_ucp.add(p.resolve())
        resolved_ucp_logs = sorted(found_ucp)

    discovered_outcome_files: list[Path] = []
    if outcomes is None:
        found_out: set[Path] = set()
        for d in search_dirs:
            p_plain = d / "outcomes.jsonl"
            if p_plain.is_file():
                found_out.add(p_plain.resolve())
            for p_glob in d.glob("*_outcomes.jsonl"):
                if p_glob.is_file():
                    found_out.add(p_glob.resolve())
        discovered_outcome_files = sorted(found_out)

    _recognized_outcome_keys = frozenset(
        {
            "ai_errors",
            "new_ai_run_errors",
            "ai_run_error_count",
            "ucp_errors",
            "new_ucp3_err_fatl",
            "ucp3_err_fatl_count",
            "halt_count",
            "new_ai_halts",
            "ai_halt_count",
        }
    )

    ai_errors = 0
    ucp_errors = 0
    halt_count = 0
    error_evidence_sources = 0
    evidence_files: list[str] = []

    def _consume_outcome_evidence_row(rec: Mapping[str, Any]) -> bool:
        nonlocal ai_errors, ucp_errors, halt_count, error_evidence_sources
        if not (set(rec.keys()) & _recognized_outcome_keys):
            return False
        af, av, ab = _extract_nonneg_int_max(
            rec, "ai_errors", "new_ai_run_errors", "ai_run_error_count"
        )
        uf, uv, ub = _extract_nonneg_int_max(
            rec, "ucp_errors", "new_ucp3_err_fatl", "ucp3_err_fatl_count"
        )
        hf, hv, hb = _extract_nonneg_int_max(rec, "halt_count", "new_ai_halts", "ai_halt_count")
        if ab or ub or hb:
            # Explicit null/malformed error counter MUST fail closed (never counts as clean!)
            ai_errors += 1 if ab else av
            ucp_errors += 1 if ub else uv
            halt_count += 1 if hb else hv
            error_evidence_sources += 1
            return True
        if not (af or uf or hf):
            return False
        error_evidence_sources += 1
        ai_errors += av
        ucp_errors += uv
        halt_count += hv
        return True

    if outcomes is not None:
        for rec in outcomes:
            if isinstance(rec, Mapping):
                _consume_outcome_evidence_row(rec)
    else:
        for out_path in discovered_outcome_files:
            try:
                lines = out_path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                ai_errors += 1
                error_evidence_sources += 1
                evidence_files.append(str(out_path))
                continue
            file_had_evidence = False
            for raw_line in lines:
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    rec = json.loads(stripped)
                except ValueError:
                    ai_errors += 1
                    error_evidence_sources += 1
                    file_had_evidence = True
                    continue
                if isinstance(rec, Mapping) and _consume_outcome_evidence_row(rec):
                    file_had_evidence = True
            if file_had_evidence:
                evidence_files.append(str(out_path))

    for lp in resolved_ai_logs:
        if lp.is_file():
            txt = lp.read_text(encoding="utf-8", errors="replace")
            if not txt.strip():
                continue
            error_evidence_sources += 1
            evidence_files.append(str(lp))
            e_cnt, h_cnt = count_ai_log_errors_and_halts(txt)
            ai_errors += e_cnt
            halt_count += h_cnt

    for lp in resolved_ucp_logs:
        if lp.is_file():
            txt = lp.read_text(encoding="utf-8", errors="replace")
            if not txt.strip():
                continue
            error_evidence_sources += 1
            evidence_files.append(str(lp))
            raw_ucp = sum(1 for line in txt.splitlines() if "ERR|" in line or "FATL|" in line)
            pat_errs, pat_halts = count_ai_log_errors_and_halts(txt)
            ucp_errors += raw_ucp + pat_errs
            halt_count += pat_halts

    checks = {
        "catapult_displaced": cat_displaced_ok,
        "catapult_spent_ammo": cat_ammo_ok,
        "enemy_fortification_damaged": fort_damaged_ok,
        "tower_ballista_manned_and_persisted": bal_ok,
        "no_stalled_engines": no_stalled_ok,
        "no_ammo_starved_engines": no_starved_ok,
        "zero_truncated_archives": len(truncated_archives) == 0 and len(archives) > 0,
        "zero_errors": (
            error_evidence_sources > 0 and ai_errors == 0 and ucp_errors == 0 and halt_count == 0
        ),
    }
    return {
        "passed": bool(
            single_match_all_ok
            and no_stalled_ok
            and no_starved_ok
            and checks["zero_truncated_archives"]
            and checks["zero_errors"]
        ),
        "checks": checks,
        "any_engine_checks": {
            "catapult_displaced": cat_displaced_ok,
            "catapult_spent_ammo": cat_ammo_ok,
            "enemy_fortification_damaged": fort_damaged_ok,
            "tower_ballista_manned_and_persisted": bal_ok,
        },
        "per_engine_all_passed": per_engine_all_ok,
        "single_match_all_siege_passed": single_match_all_ok,
        "matches": matches_report,
        "metrics": {
            "max_catapult_displacement": max_cat_disp,
            "total_catapult_ammo_spent": total_ammo_spent,
            "fortifications_damaged": forts_damaged,
            "fortifications_destroyed": forts_destroyed,
            "max_ballista_persist_ticks": max_bal_persist,
            "ballista_manned_observed": bal_manned_any,
            "stalled_engines": all_stalled_engines,
            "ammo_starved_engines": all_starved_engines,
            "matches_evaluated": len(matches_report),
            "archives_checked": len(archives),
            "truncated_archives": truncated_archives,
            "ai_errors": ai_errors,
            "ucp_errors": ucp_errors,
            "halt_count": halt_count,
            "error_evidence_sources": error_evidence_sources,
            "evidence_files": evidence_files,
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


def _infer_install_balance_mode(inst_dir: Path, explicit_balance_mode: str | None = None) -> str:
    if explicit_balance_mode is not None and str(explicit_balance_mode).strip():
        bal = str(explicit_balance_mode).strip().lower()
        if bal not in ("vanilla", "ascension"):
            raise ValueError(f"Unsupported balance_mode {explicit_balance_mode!r}")
        return bal
    for cfg_candidate in (inst_dir / "ucp" / "ucp-config.yml", inst_dir / "ucp-config.yml"):
        if cfg_candidate.is_file():
            try:
                cfg = parse_yaml(cfg_candidate.read_text(encoding="utf-8"))
            except Exception:
                cfg = None
            if isinstance(cfg, Mapping):
                primary = cfg.get("config-full") or cfg.get("config-sparse") or {}
                if isinstance(primary, Mapping):
                    league_sec = primary.get("league") or {}
                    if isinstance(league_sec, Mapping):
                        bm = league_sec.get("balance_mode")
                        if isinstance(bm, str) and bm.strip().lower() in ("vanilla", "ascension"):
                            return bm.strip().lower()
                    load_order = primary.get("load-order") or []
                    exts = {
                        str(e.get("extension", "")) for e in load_order if isinstance(e, Mapping)
                    }
                    if "Ascension-AI-Balance" in exts:
                        return "ascension"
                    return "vanilla"
    low_name = inst_dir.name.lower()
    if "ascension" in low_name:
        return "ascension"
    return "vanilla"


def _lookup_registry_override(raw: str) -> Path | None:
    """Resolve `raw` through `selfaware.game.ucp.instanzen` (honoring `SHC_INSTANZEN_DATEI` dynamically)."""
    try:
        from selfaware.game.ucp import instanzen as _instanzen

        return Path(_instanzen.resolve_root(raw)).resolve()
    except ImportError:
        pass
    except Exception:
        return None
    env_reg = os.environ.get("SHC_INSTANZEN_DATEI", "").strip()
    if env_reg and os.path.isfile(env_reg):
        try:
            reg = json.loads(Path(env_reg).read_text(encoding="utf-8"))
            low = raw.lower()
            stamm = str(reg.get("stamm", ""))
            for entry in reg.get("instanzen", ()):
                if not isinstance(entry, Mapping):
                    continue
                if low == str(entry.get("name", "")).lower() or raw == str(entry.get("nummer", "")):
                    pfad = entry.get("pfad")
                    if pfad:
                        return Path(str(pfad)).resolve()
                    ordner = str(entry.get("ordner", ""))
                    if ordner:
                        p = Path(ordner)
                        return (p if p.is_absolute() else (Path(stamm) / p)).resolve()
        except (OSError, ValueError):
            pass
    return None


def _resolve_instance_dir(
    instance: str | Path,
    *,
    balance_mode: str | None = None,
) -> tuple[Path, str]:
    raw = str(instance).strip()
    key = raw.lower()
    cand = Path(raw)
    if cand.is_dir():
        resolved = cand.resolve()
        return resolved, _infer_install_balance_mode(resolved, explicit_balance_mode=balance_mode)
    if key in ("hillclimb-vanilla", "hillclimb-ascension"):
        default_bal = "vanilla" if key == "hillclimb-vanilla" else "ascension"
        eff_bal = (
            str(balance_mode).strip().lower()
            if (balance_mode is not None and str(balance_mode).strip())
            else default_bal
        )
        reg_override = _lookup_registry_override(raw)
        if reg_override is not None:
            return reg_override, eff_bal
        fallback_name = "Hillclimb-Vanilla" if key == "hillclimb-vanilla" else "Hillclimb-Ascension"
        return (UCP_ROOT / fallback_name).resolve(), eff_bal
    raise ValueError(
        f"Unsupported instance {instance!r}; expected hillclimb-vanilla, hillclimb-ascension, "
        "or an existing worker/install directory path"
    )


def _collect_native_provenance() -> dict[str, Any]:
    try:
        from ai import _native

        return dict(_native.readiness())
    except Exception as exc:
        return {"ready": False, "enabled": False, "error": f"{type(exc).__name__}: {exc}"}


def _agent_to_ai_id(agent_id: str, custom_ai_ids: Mapping[str, int] | None = None) -> int:
    target = agent_id.strip().lower()
    for ai_id, name in SELFAWARE_AI_NAMES.items():
        if name.lower() == target:
            return ai_id
    if custom_ai_ids:
        for name, ai_id in custom_ai_ids.items():
            if name.strip().lower() == target:
                return int(ai_id)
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


def _canonical_teams_from_spec(spec: MatchSpec) -> tuple[tuple[str, ...], ...]:
    """Derive canonical corner-sorted team tuples matching `worker_runner.py` and `ratings.py`."""
    seats = tuple(sorted(spec.seats, key=lambda s: int(getattr(s, "corner", s.slot))))
    if str(spec.mode) == "2v2":
        team_order: list[int] = []
        by_team: dict[int, list[Any]] = {}
        for s in seats:
            t_id = int(s.team)
            if t_id not in by_team:
                team_order.append(t_id)
                by_team[t_id] = []
            by_team[t_id].append(s)
        return tuple(tuple(str(s.agent_id) for s in by_team[t_id]) for t_id in team_order)
    return tuple((str(s.agent_id),) for s in seats)


def _sync_befehl_channel_root(*, ignore_missing: bool = False) -> None:
    """Rebind already-imported `selfaware.game.ucp.befehl` to the active scoped instance root."""
    befehl_mod = sys.modules.get("selfaware.game.ucp.befehl")
    if befehl_mod is not None and hasattr(befehl_mod, "refresh_channel_root"):
        try:
            befehl_mod.refresh_channel_root()
        except RuntimeError:
            if not ignore_missing:
                raise


@contextlib.contextmanager
def _scoped_live_batch_env(
    *,
    instance: str,
    inst_dir: Path | None = None,
    vs_path: Path | None = None,
    src_dir: Path | None = None,
) -> Iterator[None]:
    """Apply temporary process env & `sys.path` settings and restore unconditionally in `finally`.

    When `inst_dir` is supplied, binds `SHC_INSTANZ`, `SHC_SPIELORDNER`, and `START_CHECK_FOLDER`
    to the SINGLE resolved worker/install root and immediately invalidates/rebinds the cached
    `selfaware.game.ucp.befehl` command channel so launcher, controller (`ai/run.py`),
    `shc`/`befehl`, `start_check`, and `verify_install` all target the exact same directory.

    Deliberately does NOT mutate process-global `SAMURAI_REQUIRE_NATIVE` (child AI subprocesses
    pass `SAMURAI_REQUIRE_NATIVE="1"` explicitly in their own `ai_env` dicts). Restores every
    modified environment variable (deleting keys that were previously absent), restores `sys.path`,
    and re-syncs the command channel across normal returns, early exits, and raised exceptions.
    """
    resolved_root_str = str(Path(inst_dir).resolve()) if inst_dir is not None else None
    updates: dict[str, str] = {
        "SELFAWARE_WORKSPACE": str(REPO_ROOT),
        "SHC_INSTANZ": (
            resolved_root_str
            if (resolved_root_str is not None and Path(str(instance)).is_dir())
            else str(instance)
        ),
    }
    if resolved_root_str is not None:
        updates["SHC_SPIELORDNER"] = resolved_root_str
        updates["START_CHECK_FOLDER"] = resolved_root_str
    if vs_path is not None:
        updates["SELFAWARE_VILLAGE_STUDIO_PATH"] = str(vs_path)

    sentinel = object()
    saved_env: dict[str, Any] = {k: os.environ.get(k, sentinel) for k in updates}
    saved_sys_path = list(sys.path)
    try:
        for key, value in updates.items():
            os.environ[key] = value
        if src_dir is not None:
            src_str = str(src_dir)
            if src_str not in sys.path:
                sys.path.insert(0, src_str)
        _sync_befehl_channel_root(
            ignore_missing=(resolved_root_str is None or not os.path.isdir(resolved_root_str))
        )
        yield
    finally:
        for key, prev in saved_env.items():
            if prev is sentinel:
                os.environ.pop(key, None)
            else:
                os.environ[key] = prev
        sys.path[:] = saved_sys_path
        _sync_befehl_channel_root(ignore_missing=True)


_AI_LOG_SEAT_TICK_RE = re.compile(
    r"(?:^|\s)(?:Platz\s+(\d+)\s*:(?:[^\n]*?\b)?Takt\s+(\d+)\b|"
    r"seat\s*[=:]?\s*(\d+)\b[^\n]*?\btick\s*[=:]?\s*(\d+)\b)",
    re.IGNORECASE,
)
_AI_LOG_REFUSAL_RE = re.compile(
    r"(?:ging\s+nicht|\bHALT\b|gebe\s+ich[^\n]*zur(?:ü|ue)ck|spiele\s+in\s+diesem\s+Spiel\s+nicht|"
    r"widersprechen\s+sich|place_refused|place_given_back|eye_mismatch|not_stamped)",
    re.IGNORECASE,
)
_INACTIVE_RECORD_EVENTS: frozenset[str] = frozenset(
    {
        "place_unknown",
        "place_refused",
        "place_given_back",
        "seat_not_kept",
        "no_keep",
        "eye_mismatch",
        "stopped",
        "match_left",
        "game_closed",
    }
)
_DISQUALIFYING_RECORD_EVENTS: frozenset[str] = frozenset(
    {"place_refused", "place_given_back", "seat_not_kept", "eye_mismatch"}
)


def _read_jsonl_any(path: Path) -> list[dict[str, Any]]:
    """Read rows from a `.jsonl.gz` or plain `.jsonl` file (tolerating truncated tail lines)."""
    rows: list[dict[str, Any]] = []
    try:
        if path.name.endswith(".gz"):
            with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        obj = json.loads(s)
                    except ValueError:
                        continue
                    if isinstance(obj, dict):
                        rows.append(obj)
        else:
            with path.open("rt", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        obj = json.loads(s)
                    except ValueError:
                        continue
                    if isinstance(obj, dict):
                        rows.append(obj)
    except (EOFError, OSError, zlib.error):
        pass
    return rows


def _safe_attempt_dirname(attempt_uid: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(attempt_uid)).strip("_") or "attempt"


def attempt_records_dir(match_dir: Path, attempt_uid: str) -> Path:
    """Return the per-attempt partitioned subdirectory under `match_dir` for O(1) archive lookup."""
    return Path(match_dir) / "by_attempt" / _safe_attempt_dirname(attempt_uid)


def _read_jsonl_header_only(path: Path) -> dict[str, Any] | None:
    """Read ONLY the header record (scanning at most the first few lines) of a `.jsonl[.gz]` file."""
    try:
        cm = (
            gzip.open(path, "rt", encoding="utf-8", errors="replace")
            if path.name.endswith(".gz")
            else path.open("rt", encoding="utf-8", errors="replace")
        )
        with cm as fh:
            for idx, line in enumerate(fh):
                if idx >= 8:
                    break
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except ValueError:
                    continue
                if isinstance(obj, dict) and obj.get("kind") == "header":
                    return obj
    except (EOFError, OSError, zlib.error):
        pass
    return None


@dataclass(frozen=True)
class _IndexedArchiveMeta:
    mtime_ns: int
    size: int
    parent_dir: Path
    stem: str
    attempt_token: str | None
    match_uid: str | None
    seat: int | None
    seed: int | None
    map_name: str | None
    has_header: bool = False
    is_companion: bool = False


class AttemptArchiveIndex:
    """Incremental attempt-keyed archive index for O(1) per-match journal collection (Astra P0 #4).

    Reads only the header of each newly discovered or modified `.jsonl[.gz]` file ONCE across
    an entire batch, and indexes files by exact `attempt_token` (`attempt_uid` or `match_uid`)
    so collecting activity ticks for match `k` never re-decompresses historical journals from
    matches `0..k-1`.
    """

    def __init__(self, match_dir: Path) -> None:
        self.match_dir = Path(match_dir).resolve()
        self._by_path: dict[Path, _IndexedArchiveMeta] = {}
        self._by_group_attempt: dict[tuple[Path, str], str] = {}
        self._files_by_token: dict[str, set[Path]] = defaultdict(set)
        self.header_reads: int = 0
        self.full_reads: int = 0

    def _stem_for(self, fp: Path) -> str:
        stem = _archive_match_stem(fp)
        if stem.endswith(".jsonl"):
            stem = stem[: -len(".jsonl")]
        return stem

    def _remove_path(self, rfp: Path) -> None:
        old = self._by_path.pop(rfp, None)
        if old is not None:
            for tok in (old.attempt_token, old.match_uid):
                if tok:
                    bucket = self._files_by_token.get(tok)
                    if bucket is not None:
                        bucket.discard(rfp)
                        if not bucket:
                            del self._files_by_token[tok]

    def _index_file(self, fp: Path) -> None:
        try:
            st = fp.stat()
        except OSError:
            return
        rfp = fp.resolve()
        prev = self._by_path.get(rfp)
        if prev is not None and prev.mtime_ns == st.st_mtime_ns and prev.size == st.st_size:
            return
        self._remove_path(rfp)
        parent_dir = rfp.parent
        stem = self._stem_for(rfp)
        is_companion = ".snapshots-" in rfp.name
        hdr = _read_jsonl_header_only(rfp)
        self.header_reads += 1
        has_header = hdr is not None
        att_tok: str | None = None
        muid: str | None = None
        seat: int | None = None
        seed: int | None = None
        map_name: str | None = None
        if hdr is not None:
            raw_att = hdr.get("attempt_uid")
            raw_muid = hdr.get("match_uid")
            if isinstance(raw_att, str) and raw_att.strip():
                att_tok = raw_att.strip()
            if isinstance(raw_muid, str) and raw_muid.strip():
                muid = raw_muid.strip()
                if att_tok is None:
                    att_tok = muid
            raw_s = hdr.get("seat")
            if not isinstance(raw_s, bool) and isinstance(raw_s, int):
                seat = int(raw_s)
            raw_sd = hdr.get("seed")
            if not isinstance(raw_sd, bool) and isinstance(raw_sd, int):
                seed = int(raw_sd)
            raw_mp = hdr.get("map")
            if isinstance(raw_mp, str) and raw_mp.strip():
                map_name = raw_mp.strip()
            if not is_companion and att_tok:
                self._by_group_attempt[(parent_dir, stem)] = att_tok
        elif is_companion:
            # Headerless companion snapshot stream (`*.snapshots-000.jsonl.gz` written by record.Stream)
            # inherits sibling primary stem's attempt token ONLY when it carries no header of its own.
            att_tok = self._by_group_attempt.get((parent_dir, stem))

        meta = _IndexedArchiveMeta(
            mtime_ns=st.st_mtime_ns,
            size=st.st_size,
            parent_dir=parent_dir,
            stem=stem,
            attempt_token=att_tok,
            match_uid=muid,
            seat=seat,
            seed=seed,
            map_name=map_name,
            has_header=has_header,
            is_companion=is_companion,
        )
        self._by_path[rfp] = meta
        for tok in (att_tok, muid):
            if tok:
                self._files_by_token[tok].add(rfp)

    def _scan_dir(self, root: Path) -> None:
        if not root.is_dir():
            return
        # Index primary journals before companion `.snapshots-` files so stem tokens resolve in 1 pass
        primaries: list[Path] = []
        companions: list[Path] = []
        for pat in ("*.jsonl.gz", "*.jsonl"):
            for fp in sorted(root.rglob(pat)):
                if not fp.is_file():
                    continue
                if ".snapshots-" in fp.name:
                    companions.append(fp)
                else:
                    primaries.append(fp)
        for fp in primaries:
            self._index_file(fp)
        for fp in companions:
            self._index_file(fp)

    def files_for_attempt(
        self,
        *,
        expected_attempt_uid: str | None = None,
        expected_match_uid: str | None = None,
    ) -> list[list[Path]]:
        """Return file groups matching the exact attempt token (or match_uid if attempt_uid is None)
        without re-decompressing unrelated historical journals."""
        if not self.match_dir.is_dir():
            return []

        # Fast O(1) partition path check first (`match_dir/by_attempt/<safe_attempt_uid>` or `match_dir/<safe_attempt_uid>`)
        if expected_attempt_uid:
            safe_dir = _safe_attempt_dirname(expected_attempt_uid)
            for part_dir in (self.match_dir / "by_attempt" / safe_dir, self.match_dir / safe_dir):
                if part_dir.is_dir():
                    groups: dict[tuple[Path, str], list[Path]] = defaultdict(list)
                    for pat in ("*.jsonl.gz", "*.jsonl"):
                        for fp in sorted(part_dir.rglob(pat)):
                            if fp.is_file():
                                groups[(fp.parent.resolve(), self._stem_for(fp))].append(fp)
                    return [
                        files
                        for _k, files in sorted(
                            groups.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])
                        )
                    ]

        # Incremental scan of new/modified files in match_dir (only reads header of unseen files)
        self._scan_dir(self.match_dir)
        lookup_key = (
            expected_attempt_uid.strip()
            if isinstance(expected_attempt_uid, str) and expected_attempt_uid.strip()
            else (
                expected_match_uid.strip()
                if isinstance(expected_match_uid, str) and expected_match_uid.strip()
                else None
            )
        )
        if lookup_key is None:
            return []
        matched_paths = sorted(p for p in self._files_by_token.get(lookup_key, ()) if p.is_file())
        if not matched_paths:
            return []
        # Include ONLY compatible companion snapshot files sharing (parent_dir, stem):
        # NEVER sweep a companion whose own header has a conflicting attempt_uid, bare match_id, or seed-only identity!
        matched_groups: set[tuple[Path, str]] = set()
        for rfp in matched_paths:
            meta = self._by_path.get(rfp)
            if meta is not None:
                matched_groups.add((meta.parent_dir, meta.stem))
        want_exact_attempt = (
            expected_attempt_uid.strip()
            if isinstance(expected_attempt_uid, str) and expected_attempt_uid.strip()
            else None
        )
        groups = defaultdict(list)
        for rfp, meta in self._by_path.items():
            gkey = (meta.parent_dir, meta.stem)
            if gkey not in matched_groups or not rfp.is_file():
                continue
            if meta.has_header:
                if want_exact_attempt is not None:
                    if meta.attempt_token != want_exact_attempt:
                        continue
                elif lookup_key not in (meta.attempt_token, meta.match_uid):
                    continue
            else:
                if not meta.is_companion or meta.attempt_token != lookup_key:
                    continue
            groups[gkey].append(rfp)
        return [
            sorted(files)
            for _k, files in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), kv[0][1]))
        ]


_DEFAULT_ARCHIVE_INDEXES: dict[Path, AttemptArchiveIndex] = {}
_MAX_CACHED_ARCHIVE_INDEXES = 32


def _get_archive_index(match_dir: Path) -> AttemptArchiveIndex:
    resolved = Path(match_dir).resolve()
    idx = _DEFAULT_ARCHIVE_INDEXES.get(resolved)
    if idx is None:
        if len(_DEFAULT_ARCHIVE_INDEXES) >= _MAX_CACHED_ARCHIVE_INDEXES:
            _DEFAULT_ARCHIVE_INDEXES.clear()
        idx = AttemptArchiveIndex(resolved)
        _DEFAULT_ARCHIVE_INDEXES[resolved] = idx
    return idx


def _extract_ai_log_seat_ticks(
    ai_log_chunk: str,
    seat_set: set[int],
    *,
    max_tick: int | None = None,
) -> dict[int, list[int]]:
    """Extract per-seat decision/activity ticks from a match-scoped slice of `ai_run*.log`."""
    out: dict[int, list[int]] = {s: [] for s in seat_set}
    if not ai_log_chunk:
        return out
    upper = int(max_tick) if (max_tick is not None and int(max_tick) > 0) else None
    for line in ai_log_chunk.splitlines():
        if _AI_LOG_REFUSAL_RE.search(line):
            continue
        for m in _AI_LOG_SEAT_TICK_RE.finditer(line):
            raw_s = m.group(1) if m.group(1) is not None else m.group(3)
            raw_t = m.group(2) if m.group(2) is not None else m.group(4)
            if raw_s is None or raw_t is None:
                continue
            sl = int(raw_s)
            tk = int(raw_t)
            if sl in seat_set and tk >= 1 and (upper is None or tk <= upper):
                out[sl].append(tk)
    return out


def _record_identity_matches(
    header_row: Mapping[str, Any],
    *,
    expected_match_uid: str | None = None,
    expected_attempt_uid: str | None = None,
    expected_seed: int | None = None,
    expected_map: str | None = None,
) -> bool:
    """Return True iff a journal/telemetry header strictly matches the current live match attempt.

    Astra P0 #4: When `expected_attempt_uid` is supplied, REQUIRES an exact attempt token match
    (`attempt_uid == expected_attempt_uid`, or if `attempt_uid` is absent then
    `match_uid == expected_attempt_uid`). NEVER falls back to bare `seed` or bare `match_id`
    from a sibling FFA4 leg or prior attempt!
    """
    exp_att = (
        expected_attempt_uid.strip()
        if isinstance(expected_attempt_uid, str) and expected_attempt_uid.strip()
        else None
    )
    exp_mid = (
        expected_match_uid.strip()
        if isinstance(expected_match_uid, str) and expected_match_uid.strip()
        else None
    )

    raw_att = header_row.get("attempt_uid")
    hdr_att = raw_att.strip() if isinstance(raw_att, str) and raw_att.strip() else None
    raw_muid = header_row.get("match_uid")
    hdr_muid = raw_muid.strip() if isinstance(raw_muid, str) and raw_muid.strip() else None

    if exp_att is not None:
        if hdr_att is not None:
            if hdr_att != exp_att:
                return False
            if hdr_muid is not None and hdr_muid not in {exp_att, exp_mid}:
                return False
        else:
            # ai/run.py writes bridge `match_uid.txt` (which carries exact attempt_uid) into `match_uid`
            if hdr_muid is None or hdr_muid != exp_att:
                return False
    elif exp_mid is not None:
        if hdr_muid is None or hdr_muid != exp_mid:
            return False
    else:
        return False

    # Consistency checks when seed / map are also present on the header (never a fallback!)
    raw_seed = header_row.get("seed")
    if raw_seed is not None and expected_seed is not None:
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            return False
        if not seed_matches_spec(int(raw_seed), int(expected_seed)):
            return False

    raw_map = header_row.get("map")
    if isinstance(raw_map, str) and raw_map.strip() and expected_map:
        m_obs = raw_map.strip().removesuffix(".map").lower()
        m_exp = str(expected_map).strip().removesuffix(".map").lower()
        if m_obs != m_exp:
            return False

    return True


def _row_identity_compatible(
    row: Mapping[str, Any],
    *,
    expected_match_uid: str | None = None,
    expected_attempt_uid: str | None = None,
    expected_seed: int | None = None,
    expected_map: str | None = None,
    expected_seat: int | None = None,
) -> bool:
    """Return False if a non-header journal row carries ANY conflicting identity field.

    Checks `attempt_uid`, `attempt_id`, `match_uid`, `match_id`, `seed`, `map`, and `seat`
    whenever present on a row so a valid file header can never admit contaminated rows from
    another attempt or sibling leg.
    """
    exp_att = (
        expected_attempt_uid.strip()
        if isinstance(expected_attempt_uid, str) and expected_attempt_uid.strip()
        else None
    )
    exp_mid = (
        expected_match_uid.strip()
        if isinstance(expected_match_uid, str) and expected_match_uid.strip()
        else None
    )

    for att_key in ("attempt_uid", "attempt_id"):
        if att_key in row and row[att_key] is not None:
            raw_val = row[att_key]
            if not isinstance(raw_val, str) or not raw_val.strip():
                return False
            tok = raw_val.strip()
            if exp_att is not None:
                if tok != exp_att:
                    return False
            elif exp_mid is not None and tok != exp_mid:
                return False

    allowed_mids = {v for v in (exp_att, exp_mid) if v is not None}
    for mid_key in ("match_uid", "match_id"):
        if mid_key in row and row[mid_key] is not None:
            raw_val = row[mid_key]
            if not isinstance(raw_val, str) or not raw_val.strip():
                return False
            tok = raw_val.strip()
            if allowed_mids and tok not in allowed_mids:
                return False

    if "seed" in row and row["seed"] is not None and expected_seed is not None:
        raw_seed = row["seed"]
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            return False
        if not seed_matches_spec(int(raw_seed), int(expected_seed)):
            return False

    if "map" in row and row["map"] is not None and expected_map:
        raw_map = row["map"]
        if not isinstance(raw_map, str) or not raw_map.strip():
            return False
        m_obs = raw_map.strip().removesuffix(".map").lower()
        m_exp = str(expected_map).strip().removesuffix(".map").lower()
        if m_obs != m_exp:
            return False

    if "seat" in row and row["seat"] is not None and expected_seat is not None:
        raw_seat = row["seat"]
        if isinstance(raw_seat, bool) or not isinstance(raw_seat, int):
            return False
        if int(raw_seat) != int(expected_seat):
            return False

    return True


def collect_per_seat_activity_ticks(
    *,
    seats: Sequence[int],
    ucp_lagebild_ticks_by_slot: Mapping[int, Sequence[int]] | None = None,
    match_dir: Path | None = None,
    ai_log_chunk: str = "",
    bridge_dir: Path | None = None,
    expected_match_uid: str | None = None,
    expected_attempt_uid: str | None = None,
    expected_seed: int | None = None,
    expected_map: str | None = None,
    max_tick: int | None = None,
    elimination_ticks: Mapping[int, int] | None = None,
    archive_index: AttemptArchiveIndex | None = None,
) -> dict[int, list[int]]:
    """Collect deduplicated sorted activity/decision ticks per scheduled seat (Astra P0 #4 & P1 #6).

    Uses attempt-bound identity matching (NEVER falling back to bare `seed` or bare `match_id`),
    O(1) partitioned/indexed archive lookup (`AttemptArchiveIndex`), and clean clipping to
    each seat's terminal or elimination tick.
    """
    seat_list = [int(s) for s in seats]
    seat_set = set(seat_list)
    ticks_by_slot: dict[int, set[int]] = {s: set() for s in seat_list}
    elim_map = {int(k): int(v) for k, v in (elimination_ticks or {}).items()}
    base_upper = int(max_tick) if (max_tick is not None and int(max_tick) > 0) else None

    def _seat_upper(sl: int) -> int | None:
        et = elim_map.get(sl)
        if et is not None and base_upper is not None:
            return min(base_upper, et)
        if et is not None:
            return et
        return base_upper

    def _add_tick(sl: int, tk: Any) -> None:
        if sl not in seat_set or isinstance(tk, bool) or not isinstance(tk, int):
            return
        up = _seat_upper(sl)
        if tk >= 1 and (up is None or tk <= up):
            ticks_by_slot[sl].add(int(tk))

    # 1. Raw LAGEBILD ticks from ucp3.log
    if ucp_lagebild_ticks_by_slot:
        for raw_sl, t_seq in ucp_lagebild_ticks_by_slot.items():
            sl = int(raw_sl)
            for tk in t_seq:
                _add_tick(sl, tk)

    # 2. Match-scoped per-seat AI log ticks
    for sl, t_list in _extract_ai_log_seat_ticks(
        ai_log_chunk, seat_set, max_tick=base_upper
    ).items():
        for tk in t_list:
            _add_tick(sl, tk)

    # 3. Attempt-bound per-seat journals & snapshot streams via O(1) partitioned/indexed lookup
    if match_dir is not None and Path(match_dir).is_dir():
        idx = archive_index if archive_index is not None else _get_archive_index(Path(match_dir))
        matched_groups = idx.files_for_attempt(
            expected_attempt_uid=expected_attempt_uid,
            expected_match_uid=expected_match_uid,
        )
        for files in matched_groups:
            # Validate primary journals BEFORE companions, and validate EVERY file independently
            # on its OWN header(s) so a valid primary header can NEVER admit rows from a sibling
            # companion with a conflicting attempt_uid, bare match_id, or seed-only header!
            ordered_files = sorted(files, key=lambda p: (".snapshots-" in p.name, p.name))
            primary_header: dict[str, Any] | None = None
            primary_seat: int | None = None
            admitted_rows: list[dict[str, Any]] = []

            for fp in ordered_files:
                is_comp = ".snapshots-" in fp.name
                rows = _read_jsonl_any(fp)
                idx.full_reads += 1
                file_headers = [r for r in rows if r.get("kind") == "header"]

                if file_headers:
                    if not all(
                        _record_identity_matches(
                            fh,
                            expected_match_uid=expected_match_uid,
                            expected_attempt_uid=expected_attempt_uid,
                            expected_seed=expected_seed,
                            expected_map=expected_map,
                        )
                        for fh in file_headers
                    ):
                        continue
                    fh0 = file_headers[0]
                    raw_fseat = fh0.get("seat")
                    if raw_fseat is not None:
                        if isinstance(raw_fseat, bool) or not isinstance(raw_fseat, int):
                            continue
                        fseat = int(raw_fseat)
                        if fseat not in seat_set:
                            continue
                        if primary_seat is not None and fseat != primary_seat:
                            continue
                        if primary_seat is None:
                            primary_seat = fseat
                    elif not is_comp or primary_seat is None:
                        continue
                    if primary_header is None:
                        primary_header = fh0
                    for r in rows:
                        if r.get("kind") == "header":
                            continue
                        if not _row_identity_compatible(
                            r,
                            expected_match_uid=expected_match_uid,
                            expected_attempt_uid=expected_attempt_uid,
                            expected_seed=expected_seed,
                            expected_map=expected_map,
                            expected_seat=primary_seat,
                        ):
                            continue
                        admitted_rows.append(r)
                else:
                    # Headerless companion snapshot stream (written by record.Stream): allowed ONLY
                    # when paired with an ALREADY-VALIDATED primary journal in the same stem group,
                    # and still rejected if any row carries a conflicting identity field!
                    if not is_comp or primary_header is None or primary_seat is None:
                        continue
                    row_identity_conflict = False
                    for r in rows:
                        if not _row_identity_compatible(
                            r,
                            expected_match_uid=expected_match_uid,
                            expected_attempt_uid=expected_attempt_uid,
                            expected_seed=expected_seed,
                            expected_map=expected_map,
                            expected_seat=primary_seat,
                        ):
                            row_identity_conflict = True
                            break
                    if row_identity_conflict:
                        continue
                    admitted_rows.extend(rows)

            if primary_header is None or primary_seat is None or not admitted_rows:
                continue
            sl = primary_seat
            disqualified = any(
                r.get("kind") == "event" and r.get("name") in _DISQUALIFYING_RECORD_EVENTS
                for r in admitted_rows
            )
            if disqualified:
                continue
            for r in admitted_rows:
                if not _row_identity_compatible(
                    r,
                    expected_match_uid=expected_match_uid,
                    expected_attempt_uid=expected_attempt_uid,
                    expected_seed=expected_seed,
                    expected_map=expected_map,
                    expected_seat=sl,
                ):
                    continue
                kind = r.get("kind")
                if kind in ("snapshot", "decision", "order", "mind", "outcome", "month"):
                    _add_tick(sl, r.get("tick"))
                elif kind == "event" and r.get("name") not in _INACTIVE_RECORD_EVENTS:
                    _add_tick(sl, r.get("tick"))

    # 4. Optional attempt-bound seat telemetry JSON files (bridge_dir / match_dir)
    telemetry_candidates: list[Path] = []
    if bridge_dir is not None and Path(bridge_dir).is_dir():
        telemetry_candidates.extend(sorted(Path(bridge_dir).glob("*seat_telemetry*.json")))
    if match_dir is not None and Path(match_dir).is_dir():
        mdir_p = Path(match_dir)
        telemetry_candidates.extend(sorted(mdir_p.glob("*seat_telemetry*.json")))
        if expected_attempt_uid:
            pdir = attempt_records_dir(mdir_p, expected_attempt_uid)
            if pdir.is_dir():
                telemetry_candidates.extend(sorted(pdir.glob("*seat_telemetry*.json")))

    for tel_path in telemetry_candidates:
        if not tel_path.is_file():
            continue
        try:
            doc = json.loads(tel_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, Mapping):
            continue
        if not _record_identity_matches(
            doc,
            expected_match_uid=expected_match_uid,
            expected_attempt_uid=expected_attempt_uid,
            expected_seed=expected_seed,
            expected_map=expected_map,
        ):
            continue
        raw_per = doc.get("seats") or doc.get("per_seat") or doc.get("per_seat_ticks")
        if isinstance(raw_per, Mapping):
            for k_sl, val in raw_per.items():
                try:
                    sl = int(k_sl)
                except (TypeError, ValueError):
                    continue
                if sl not in seat_set:
                    continue
                if isinstance(val, (list, tuple)):
                    for tk in val:
                        _add_tick(sl, tk)
                elif isinstance(val, Mapping):
                    for list_key in ("decision_ticks", "snapshot_ticks", "ticks", "look_ticks"):
                        seq = val.get(list_key)
                        if isinstance(seq, (list, tuple)):
                            for tk in seq:
                                _add_tick(sl, tk)

    return {s: sorted(ticks_by_slot[s]) for s in seat_list}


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


def run_live_league_batch(
    *,
    instance: str,
    out_dir: Path | None = None,
    vs_path: Path | None = None,
    modes: Sequence[str] = ("1v1", "2v2", "ffa4"),
    packs: Sequence[str | Path] | None = None,
    map_name: str = DEFAULT_LEAGUE_MAP,
    max_matches: int = DEFAULT_LEAGUE_MAX_MATCHES,
    max_ticks: int = 24000,
    match_timeout_s: float = 0.0,
    tempo: int = 240,
    target_p95: float = 75.0,
    max_p95_ticks: float = DEFAULT_MAX_P95_TICKS,
    until_local: str | None = None,
    permit_path: Path | None = None,
    base_seed: int | None = None,
    compact_ffa4: bool = False,
    split: str = "selection",
    replicates: int = 1,
    for_promotion: bool = False,
    promotion_candidate: str | None = None,
    promotion_incumbent: str | None = None,
    promotion_min_blocks: int | None = None,
    promotion_min_blocks_per_cell: int = 2,
    promotion_required_cells: Sequence[tuple[str, int, str]] | None = None,
    balance_mode: str | None = None,
    balances: Sequence[str] | None = None,
    single_balance_only: bool = False,
    dry_run: bool = False,
    frozen: bool = False,
    allow_dirty: bool = False,
    repo_root: Path | None = None,
    expected_map_hashes: Mapping[str, str] | None = None,
    expected_balance_hashes: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Execute a live zero-restart governed league batch on Stronghold Crusader 1.41 + UCP3."""
    split_norm = validate_split(split)
    eff_modes = validate_modes(modes)
    if for_promotion and split_norm != "holdout":
        raise ValueError(f"for_promotion=True requires split='holdout', got split={split_norm!r}")
    if dry_run:
        return build_league_dry_run_report(
            instance=instance,
            modes=eff_modes,
            packs=packs,
            max_matches=max_matches,
            map_name=map_name,
            base_seed=base_seed,
            compact_ffa4=compact_ffa4,
            split=split_norm,
            replicates=replicates,
            for_promotion=for_promotion,
            promotion_candidate=promotion_candidate,
            promotion_incumbent=promotion_incumbent,
            promotion_min_blocks=promotion_min_blocks,
            promotion_min_blocks_per_cell=promotion_min_blocks_per_cell,
            promotion_required_cells=promotion_required_cells,
            balance_mode=balance_mode,
            balances=balances,
            single_balance_only=single_balance_only,
        )
    eff_live_balances: tuple[str, ...] | None = None
    if balances is not None:
        eff_live_balances = tuple(dict.fromkeys(str(b).strip().lower() for b in balances))
        if not eff_live_balances:
            raise ValueError("balances must not be empty")
        bad_bals = [b for b in eff_live_balances if b not in BALANCES]
        if bad_bals:
            raise ValueError(f"Unsupported balances: {bad_bals} (allowed: {BALANCES})")
        if len(eff_live_balances) > 1:
            raise ValueError(
                "Combined multi-balance schedules require dry_run=True / --dry-run "
                "(live execution must run one instance per balance: hillclimb-vanilla and "
                "hillclimb-ascension separately)"
            )
    inst_dir, resolved_balance = _resolve_instance_dir(instance)
    if balance_mode is not None and str(balance_mode).strip():
        req_bal_mode = str(balance_mode).strip().lower()
        if req_bal_mode not in BALANCES:
            raise ValueError(f"Unsupported balance_mode: {balance_mode!r} (allowed: {BALANCES})")
        if str(instance).strip().lower() in ("hillclimb-vanilla", "hillclimb-ascension"):
            if req_bal_mode != resolved_balance:
                raise ValueError(
                    f"Conflicting instance {instance!r} (balance={resolved_balance!r}) "
                    f"and balance_mode={req_bal_mode!r}"
                )
        else:
            resolved_balance = _infer_install_balance_mode(
                inst_dir, explicit_balance_mode=req_bal_mode
            )
    if eff_live_balances is not None and eff_live_balances[0] != resolved_balance:
        raise ValueError(
            f"Conflicting instance {instance!r} (balance={resolved_balance!r}) "
            f"and requested balances={eff_live_balances!r}"
        )
    if out_dir is None:
        raise ValueError("out_dir is required unless dry_run=True")
    code_provenance = _collect_and_enforce_runtime_provenance(
        repo_root, frozen=frozen, allow_dirty=allow_dirty
    )
    native_provenance = _collect_native_provenance()
    verify_existing_permit(permit_path)
    deadline = parse_local_deadline(until_local)
    balance_mode = resolved_balance
    if match_timeout_s <= 0.0:
        match_timeout_s = max(360.0, max_ticks / 40.0 + 120.0)

    eff_map = _normalize_map_name(map_name)
    _resolved_labels, custom_pack_paths, custom_ai_ids = _resolve_league_packs(packs)
    schedule = select_complete_parent_blocks(
        build_league_schedule(
            balance_mode,
            base_seed=base_seed,
            modes=eff_modes,
            map_name=eff_map,
            split=split_norm,
            compact_ffa4=compact_ffa4,
            packs=packs,
            replicates=replicates,
        ),
        max_matches,
    )
    # Astra P0 #3: Fail fast BEFORE preflight/cleanup/launch if a holdout or promotion schedule
    # cannot satisfy promotion coverage requirements! A single-instance live holdout batch
    # evaluates against its own balance's 12 cells (unless cross-balance `for_promotion=True`
    # without `single_balance_only=True` is explicitly demanded).
    if split_norm == "holdout" or for_promotion:
        if single_balance_only or not for_promotion:
            feas_balances: Sequence[str] = (balance_mode,)
        else:
            feas_balances = BALANCES
        feasibility = check_promotion_schedule_feasibility(
            schedule,
            candidate_id=promotion_candidate,
            incumbent_id=promotion_incumbent,
            required_cells=promotion_required_cells,
            required_balances=feas_balances,
            min_parent_blocks=promotion_min_blocks,
            min_blocks_per_cell=promotion_min_blocks_per_cell,
            require_holdout=True,
            require_mirrored_2v2=True,
            require_three_order_ffa4=not compact_ffa4,
        )
        if not feasibility["feasible"]:
            raise ValueError(
                "Holdout/promotion schedule failed pre-execution promotion-coverage feasibility check: "
                + "; ".join(feasibility["errors"])
            )

    required_maps = tuple(dict.fromkeys([eff_map, *(sp.map_name for sp in schedule)]))

    eff_expected_map_hashes = (
        expected_map_hashes
        if expected_map_hashes is not None
        else resolve_canonical_map_hashes(required_maps, repo_root=repo_root)
    )
    eff_expected_balance_hashes = (
        expected_balance_hashes
        if expected_balance_hashes is not None
        else resolve_canonical_balance_hashes(balance_mode, repo_root=repo_root)
    )

    # Astra P0 #3: Mandatory competitive install preflight BEFORE ANY workspace cleanup or launch!
    preflight = run_batch_preflight(
        inst_dir,
        balance_mode=balance_mode,
        required_maps=required_maps,
        custom_pack_paths=custom_pack_paths or None,
        expected_map_hashes=eff_expected_map_hashes or None,
        expected_balance_hashes=eff_expected_balance_hashes or None,
        repo_root=repo_root,
        require_canonical_fallback=True,
    )
    if not preflight.get("ok"):
        raise RuntimeError(
            "Competitive install preflight failed before cleanup/launch: "
            + "; ".join(preflight.get("errors") or ("unknown_preflight_failure",))
        )
    worker_artifact_hashes = dict(preflight.get("artifact_hashes") or {})
    worker_artifact_hashes["native_core"] = native_provenance
    observed_preflight_balance = preflight.get("observed_balance_mode")
    observed_preflight_freeze = preflight.get("observed_freeze_learning")

    out_dir.mkdir(parents=True, exist_ok=True)
    batch_archive_index = AttemptArchiveIndex(out_dir / "match_records")
    with _scoped_live_batch_env(
        instance=instance,
        inst_dir=inst_dir,
        vs_path=vs_path,
        src_dir=REPO_ROOT / "src",
    ):
        ledger_path = out_dir / "outcomes.jsonl"
        ratings_path = out_dir / "ratings.json"
        ai_log_path = out_dir / "ai_run_persistent.log"
        bridge = inst_dir / "ucp" / "villagestudio"
        log_path = inst_dir / "ucp3.log"
        err_log = inst_dir / "ucp3-error-log.log"
        eye_path = bridge / "eye.json"
        cfg_path = bridge / "selfaware_engine_config.json"
        stop_file = bridge / f"stop_ai_league_{os.getpid()}.flag"

        from selfaware.game.ucp import shc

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
            ai_env["SHC_SPIELORDNER"] = str(inst_dir.resolve())
            ai_env["START_CHECK_FOLDER"] = str(inst_dir.resolve())
            (out_dir / "samurai_logs").mkdir(parents=True, exist_ok=True)
            ai_log_fp = ai_log_path.open("w", encoding="utf-8")
            active_seat_profiles: tuple[tuple[int, str], ...] | None = None

            def _launch_league_ai(
                seat_profiles: tuple[tuple[int, str], ...],
                ready_pairs: list[tuple[int, int]],
                seat_manifest_path: Path | None = None,
                custom_ais_in_match: Sequence[int] = (),
                attempt_uid_for_dir: str | None = None,
            ) -> None:
                nonlocal ai_proc, active_seat_profiles
                if (
                    ai_proc is not None
                    and ai_proc.poll() is None
                    and active_seat_profiles == seat_profiles
                    and seat_manifest_path is None
                ):
                    return
                if ai_proc is not None:
                    graceful_stop_ai(ai_proc, stop_file, timeout_s=DEFAULT_GRACEFUL_STOP_TIMEOUT_S)
                    ai_proc = None
                launch_env = dict(ai_env)
                eff_match_dir = (
                    attempt_records_dir(out_dir / "match_records", attempt_uid_for_dir)
                    if attempt_uid_for_dir
                    else (out_dir / "match_records")
                )
                eff_match_dir.mkdir(parents=True, exist_ok=True)
                ai_cmd = [
                    sys.executable,
                    "-u",
                    str(REPO_ROOT / "ai" / "run.py"),
                    "--attach",
                    "--frozen",
                    "--stop-file",
                    str(stop_file),
                    "--instance",
                    str(inst_dir.resolve()) if Path(str(instance)).is_dir() else instance,
                    "--match-dir",
                    str(eff_match_dir),
                ]
                if seat_manifest_path is not None:
                    ai_cmd.extend(["--seat-manifest", str(seat_manifest_path)])
                    launch_env["SELFAWARE_SEAT_MANIFEST"] = str(seat_manifest_path)
                for sp_slot, sp_path in seat_profiles:
                    ai_cmd.extend(["--seat-profile", f"{sp_slot}={sp_path}"])
                ai_proc = subprocess.Popen(
                    ai_cmd,
                    cwd=str(REPO_ROOT),
                    env=launch_env,
                    stdout=ai_log_fp,
                    stderr=subprocess.STDOUT,
                )
                active_seat_profiles = seat_profiles
                for _ in range(40):
                    if ai_proc.poll() is not None:
                        break
                    startup_ready, _ = verify_controller_readiness(
                        bridge,
                        ai_proc=ai_proc,
                        scheduled_slot_ai_pairs=ready_pairs,
                        reject_custom_wildcards_for_ai_ids=custom_ais_in_match or None,
                        require_engine_config=True,
                    )
                    if startup_ready:
                        break
                    time.sleep(LOG_POLL_INTERVAL_S)

            all_sched_pairs = sorted(
                {
                    (int(s.slot), _agent_to_ai_id(s.agent_id, custom_ai_ids))
                    for sp in schedule
                    for s in sp.seats
                }
            )
            if not custom_pack_paths:
                _launch_league_ai((), all_sched_pairs)

            prev_ucp_errs = 0
            prev_ucp_halts = 0
            prev_ai_errs = 0
            prev_ai_halts = 0
            lb_re = re.compile(r"LAGEBILD Tick (\d+)(?::\s*Spieler (\d+))?")
            prior_ledger_lines = (
                ledger_path.read_text(encoding="utf-8").splitlines(keepends=True)
                if ledger_path.is_file()
                else []
            )
            if prior_ledger_lines and not prior_ledger_lines[-1].endswith("\n"):
                prior_ledger_lines[-1] = prior_ledger_lines[-1] + "\n"
                with ledger_path.open("a", encoding="utf-8") as fp:
                    fp.write("\n")
            persisted_rows: list[dict[str, Any]] = []

            for spec in schedule:
                if is_past_deadline(deadline):
                    stopped_for_deadline = True
                    print(
                        f"[LIVE_BATCH:{balance_mode}] Reached --until-local deadline {until_local}; "
                        f"stopping cleanly before launching {spec.match_id}.",
                        flush=True,
                    )
                    break
                if game_proc.poll() is not None:
                    break

                ordered_seats = sorted(spec.seats, key=lambda s: int(s.slot))
                corner_seats = sorted(spec.seats, key=lambda s: int(getattr(s, "corner", s.slot)))
                seats = [int(s.slot) for s in ordered_seats]
                kis = [_agent_to_ai_id(s.agent_id, custom_ai_ids) for s in ordered_seats]
                attempt_uid = f"{spec.match_id}:{uuid.uuid4().hex[:8]}"
                seat_manifest = build_seat_acquisition_manifest(
                    match_id=spec.match_id,
                    attempt_uid=attempt_uid,
                    instance=instance,
                    balance_mode=balance_mode,
                    mode=spec.mode,
                    ordered_seats=ordered_seats,
                    kis=kis,
                    custom_pack_paths=custom_pack_paths,
                    worker_artifact_hashes=worker_artifact_hashes,
                    freeze_learning=bool(
                        observed_preflight_freeze if observed_preflight_freeze is not None else True
                    ),
                )
                seat_manifest_path = write_seat_acquisition_manifest(bridge, seat_manifest)
                match_custom_ais = list(seat_manifest["custom_ai_ids"])
                if custom_pack_paths:
                    spec_profiles = tuple(
                        (int(s.slot), str(custom_pack_paths[s.agent_id]))
                        for s in ordered_seats
                        if s.agent_id in custom_pack_paths
                    )
                    _launch_league_ai(
                        spec_profiles,
                        list(zip(seats, kis, strict=True)),
                        seat_manifest_path=seat_manifest_path,
                        custom_ais_in_match=match_custom_ais,
                        attempt_uid_for_dir=attempt_uid,
                    )
                if ai_proc is None or ai_proc.poll() is not None:
                    break

                launched_specs.append(replace(spec, attempt_id=attempt_uid))
                teams = [int(s.team) for s in ordered_seats]
                corners = [int(s.corner) + 1 for s in ordered_seats]
                seat_assignments_payload = [
                    {
                        "slot": int(s.slot),
                        "corner": int(getattr(s, "corner", s.slot)),
                        "team": int(s.team),
                        "agent_id": str(s.agent_id),
                    }
                    for s in corner_seats
                ]
                canonical_teams = _canonical_teams_from_spec(spec)
                startliste = [246] * 8
                for s_id, c_1b in zip(seats, corners, strict=True):
                    startliste[c_1b - 1] = s_id - 1
                saat = derive_logik_saat(spec.seed)
                expected_partie_seed = saat["partie"]
                (bridge / "match_uid.txt").write_text(attempt_uid, encoding="utf-8")
                write_attempt_manifest(
                    out_dir,
                    match_id=spec.match_id,
                    attempt_uid=attempt_uid,
                    instance=instance,
                    balance_mode=balance_mode,
                    mode=spec.mode,
                    map_name=spec.map_name,
                    seed=spec.seed,
                    start_gold=spec.start_gold,
                    worker_artifact_hashes=worker_artifact_hashes,
                    code_provenance=code_provenance,
                    seat_manifest=seat_manifest,
                    observed_preflight={
                        "observed_ausgleich": preflight.get("observed_ausgleich"),
                        "observed_freeze_learning": observed_preflight_freeze,
                        "observed_balance_mode": observed_preflight_balance,
                    },
                )

                controller_ready, controller_errors = verify_controller_readiness(
                    bridge,
                    ai_proc=ai_proc,
                    scheduled_slots=seats,
                    scheduled_ai_ids=kis,
                    scheduled_slot_ai_pairs=list(zip(seats, kis, strict=True)),
                    reject_custom_wildcards_for_ai_ids=match_custom_ais or None,
                    require_exact_seat_tokens=bool(custom_pack_paths),
                    require_engine_config=True,
                )

                channel_failed = not controller_ready
                if controller_ready:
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
                lb_ticks_by_slot: dict[int, list[int]] = {s: [] for s in seats}
                look_gaps_by_slot: dict[int, list[int]] = {s: [] for s in seats}
                first_lb_tick_by_slot: dict[int, int] = {}
                prev_lb_tick_by_slot: dict[int, int] = {}
                ai_entered_by_slot: dict[int, bool] = {s: False for s in seats}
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
                ai_log_fp.flush()
                ai_log_match_offset = ai_log_path.stat().st_size if ai_log_path.is_file() else 0
                ai_log_poll_offset = ai_log_match_offset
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
                                        if m_lb.group(2) is not None:
                                            lb_slot: int | None = int(m_lb.group(2))
                                        elif len(seats) == 1:
                                            lb_slot = seats[0]
                                        else:
                                            lb_slot = None
                                        if lb_slot is None or lb_slot not in look_gaps_by_slot:
                                            continue
                                        if (
                                            not ai_entered_by_slot[lb_slot]
                                            and lb_tick <= t <= lb_tick + 250
                                        ):
                                            ai_entered_by_slot[lb_slot] = True
                                        if (
                                            ai_entered_by_slot[lb_slot]
                                            and lb_slot in prev_lb_tick_by_slot
                                            and lb_tick > prev_lb_tick_by_slot[lb_slot]
                                        ):
                                            gap = lb_tick - prev_lb_tick_by_slot[lb_slot]
                                            look_gaps_by_slot[lb_slot].append(gap)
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
                                        if ai_entered_by_slot[lb_slot]:
                                            lb_ticks_by_slot[lb_slot].append(lb_tick)
                                            if lb_slot not in first_lb_tick_by_slot:
                                                first_lb_tick_by_slot[lb_slot] = lb_tick
                                            prev_lb_tick_by_slot[lb_slot] = lb_tick
                            except OSError:
                                pass
                        if ai_log_path.is_file():
                            try:
                                ai_sz = ai_log_path.stat().st_size
                                if ai_sz > ai_log_poll_offset:
                                    with ai_log_path.open("rb") as af:
                                        af.seek(ai_log_poll_offset)
                                        ai_chunk_live = af.read(ai_sz - ai_log_poll_offset).decode(
                                            "utf-8", errors="ignore"
                                        )
                                    ai_log_poll_offset = ai_sz
                                    for sl_k, t_list in _extract_ai_log_seat_ticks(
                                        ai_chunk_live, set(seats), max_tick=t
                                    ).items():
                                        if t_list:
                                            ai_entered_by_slot[sl_k] = True
                            except OSError:
                                pass
                        ai_entered = bool(seats) and all(ai_entered_by_slot[s] for s in seats)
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
                        require_human_controlled_slots=seats,
                    )
                    if tick1_snap is not None
                    else ProvenanceAudit(
                        ok=False,
                        errors=("missing_tick1_snapshot",),
                        seat_ownership_ok=False,
                    )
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
                        require_human_controlled_slots=seats,
                    )
                    if last_snap is not None
                    else ProvenanceAudit(
                        ok=False,
                        errors=("missing_terminal_snapshot",),
                        seat_ownership_ok=False,
                    )
                )
                seat_ownership_ok = bool(
                    t1_audit.seat_ownership_ok is True and term_audit.seat_ownership_ok is True
                )
                provenance_audit_errors = list(
                    dict.fromkeys([*controller_errors, *t1_audit.errors, *term_audit.errors])
                )
                provenance_audit_ok = bool(
                    controller_ready and t1_audit.ok and term_audit.ok and seat_ownership_ok
                )
                termination = classify_termination(
                    terminal_eye=last_snap,
                    max_ticks=max_ticks,
                    wall_timed_out=wall_timed_out,
                    process_crashed=process_crashed or not controller_ready,
                    channel_failed=channel_failed,
                    observation_invalid=not provenance_audit_ok,
                )

                log_txt = (
                    log_path.read_text(encoding="utf-8", errors="replace")
                    if log_path.is_file()
                    else ""
                )
                ucp_raw_errs = sum(
                    1 for ln in log_txt.splitlines() if "ERR|" in ln or "FATL|" in ln
                )
                ucp_pat_errs, ucp_pat_halts = count_ai_log_errors_and_halts(log_txt)
                total_ucp_errs = ucp_raw_errs + ucp_pat_errs
                new_ucp_errs = max(0, total_ucp_errs - prev_ucp_errs)
                new_ucp_halts = max(0, ucp_pat_halts - prev_ucp_halts)
                prev_ucp_errs = total_ucp_errs
                prev_ucp_halts = ucp_pat_halts
                ai_log_fp.flush()
                ai_txt = (
                    ai_log_path.read_text(encoding="utf-8", errors="replace")
                    if ai_log_path.is_file()
                    else ""
                )
                ai_log_match_chunk = ""
                if ai_log_path.is_file():
                    try:
                        with ai_log_path.open("rb") as af:
                            af.seek(ai_log_match_offset)
                            ai_log_match_chunk = af.read().decode("utf-8", errors="replace")
                    except OSError:
                        ai_log_match_chunk = ""
                total_ai_errs, total_ai_halts = count_ai_log_errors_and_halts(ai_txt)
                new_ai_errs = max(0, total_ai_errs - prev_ai_errs)
                new_ai_halts = max(0, total_ai_halts - prev_ai_halts) + new_ucp_halts
                prev_ai_errs = total_ai_errs
                prev_ai_halts = total_ai_halts
                final_tick_val = int(last_snap.get("tick", 0)) if last_snap else 0

                # Astra P0 #4 & P1 #6: Incorporate attempt-bound per-seat journals via O(1)
                # indexed/partitioned lookup, clipped cleanly to elimination/terminal ticks.
                activity_ticks_by_slot = collect_per_seat_activity_ticks(
                    seats=seats,
                    ucp_lagebild_ticks_by_slot=lb_ticks_by_slot,
                    match_dir=out_dir / "match_records",
                    ai_log_chunk=ai_log_match_chunk,
                    bridge_dir=bridge,
                    expected_match_uid=spec.match_id,
                    expected_attempt_uid=attempt_uid,
                    expected_seed=spec.seed,
                    expected_map=spec.map_name,
                    max_tick=final_tick_val,
                    elimination_ticks=elimination_ticks,
                    archive_index=batch_archive_index,
                )
                seat_metrics = compute_per_seat_look_metrics(
                    seats,
                    activity_ticks_by_slot,
                    final_tick=final_tick_val,
                    elimination_ticks=elimination_ticks,
                    max_p95_ticks=max_p95_ticks,
                )
                ai_entered = bool(seat_metrics["ai_entered"])
                per_seat_ai_entered = dict(seat_metrics["per_seat_ai_entered"])
                per_seat_looks = dict(seat_metrics["per_seat_looks"])
                per_seat_p95 = dict(seat_metrics["per_seat_p95"])
                per_seat_max_gap = dict(seat_metrics["per_seat_max_gap"])
                look_count = int(seat_metrics["look_count"])
                p95_gap = seat_metrics["p95_ticks_per_look"]
                max_look_gap_val = seat_metrics["max_look_gap_ticks"]
                max_blind_share_val = float(seat_metrics["max_blind_share"])

                quality_by_match_id[spec.match_id] = {
                    "ai_errors": new_ai_errs,
                    "ucp_errors": new_ucp_errs,
                    "halt_count": new_ai_halts,
                    "p95_ticks_per_look": p95_gap,
                    "look_count": look_count,
                    "ai_entered": bool(ai_entered),
                    "controller_ready": bool(controller_ready),
                    "seat_ownership_ok": bool(seat_ownership_ok),
                    "per_seat_ai_entered": per_seat_ai_entered,
                    "per_seat_looks": per_seat_looks,
                    "per_seat_p95": per_seat_p95,
                    "per_seat_max_gap": per_seat_max_gap,
                    "max_look_gap_ticks": max_look_gap_val,
                    "max_blind_share": max_blind_share_val,
                    "final_tick": final_tick_val,
                }

                # Astra P0 #2: Independently read back & verify the bridge attempt token and seat
                # manifest attempt token against the launched `attempt_uid` during reconciliation!
                obs_bridge_attempt: str | None = None
                obs_bridge_match_uid: str | None = None
                muid_file = bridge / "match_uid.txt"
                if muid_file.is_file():
                    try:
                        tok = muid_file.read_text(encoding="utf-8").strip()
                        if tok:
                            obs_bridge_attempt = tok
                            if ":" in tok:
                                obs_bridge_match_uid = tok.rsplit(":", 1)[0]
                    except OSError:
                        pass
                if obs_bridge_attempt is None:
                    provenance_audit_ok = False
                    provenance_audit_errors = list(
                        dict.fromkeys([*provenance_audit_errors, "missing_bridge_attempt_uid"])
                    )
                elif obs_bridge_attempt != attempt_uid:
                    provenance_audit_ok = False
                    provenance_audit_errors = list(
                        dict.fromkeys(
                            [
                                *provenance_audit_errors,
                                f"bridge_attempt_uid_mismatch:{obs_bridge_attempt!r}!={attempt_uid!r}",
                            ]
                        )
                    )
                if obs_bridge_match_uid is not None and obs_bridge_match_uid != spec.match_id:
                    provenance_audit_ok = False
                    provenance_audit_errors = list(
                        dict.fromkeys(
                            [
                                *provenance_audit_errors,
                                f"bridge_match_uid_mismatch:{obs_bridge_match_uid!r}!={spec.match_id!r}",
                            ]
                        )
                    )
                manifest_check_path = bridge / SEAT_MANIFEST_FILENAME
                if manifest_check_path.is_file():
                    try:
                        m_obs = json.loads(manifest_check_path.read_text(encoding="utf-8"))
                        m_att = m_obs.get("attempt_uid") if isinstance(m_obs, Mapping) else None
                        if (
                            isinstance(m_att, str)
                            and m_att.strip()
                            and m_att.strip() != attempt_uid
                        ):
                            provenance_audit_ok = False
                            provenance_audit_errors = list(
                                dict.fromkeys(
                                    [
                                        *provenance_audit_errors,
                                        f"seat_manifest_attempt_uid_mismatch:{m_att.strip()!r}!={attempt_uid!r}",
                                    ]
                                )
                            )
                    except (OSError, ValueError):
                        provenance_audit_ok = False
                        provenance_audit_errors = list(
                            dict.fromkeys(
                                [*provenance_audit_errors, "unreadable_seat_manifest_at_reconcile"]
                            )
                        )

                outcome: MatchOutcome | None = None
                t1_res = None
                if tick1_snap is not None and last_snap is not None and controller_ready:
                    honest_t1 = build_honest_artifact_snapshot(
                        tick1_snap,
                        observed_ausgleich=observed_ausgleich_mem,
                        observed_balance_mode=observed_preflight_balance,
                        observed_freeze_learning=observed_preflight_freeze,
                        observed_match_uid=obs_bridge_match_uid,
                        observed_attempt_uid=obs_bridge_attempt,
                    )
                    honest_term = build_honest_artifact_snapshot(
                        last_snap,
                        observed_ausgleich=observed_ausgleich_mem,
                        observed_balance_mode=observed_preflight_balance,
                        observed_freeze_learning=observed_preflight_freeze,
                        observed_match_uid=obs_bridge_match_uid,
                        observed_attempt_uid=obs_bridge_attempt,
                    )
                    for h_snap in (honest_t1, honest_term):
                        h_aud = audit_observed_provenance(
                            h_snap,
                            expected_match_uid=spec.match_id,
                            expected_attempt_uid=attempt_uid,
                            expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                            expected_seed=spec.seed,
                            expected_balance_mode=balance_mode,
                            observed_ausgleich_mem=observed_ausgleich_mem,
                            require_human_controlled_slots=seats,
                        )
                        if not h_aud.ok:
                            provenance_audit_ok = False
                            provenance_audit_errors = list(
                                dict.fromkeys([*provenance_audit_errors, *h_aud.errors])
                            )
                    missing_obs_ev = tuple(
                        dict.fromkeys(
                            [
                                *(honest_t1.get("missing_observation_evidence") or ()),
                                *(honest_term.get("missing_observation_evidence") or ()),
                            ]
                        )
                    )
                    if missing_obs_ev:
                        provenance_audit_ok = False
                        provenance_audit_errors = list(
                            dict.fromkeys(
                                [
                                    *provenance_audit_errors,
                                    "missing_observation_evidence:" + ",".join(missing_obs_ev),
                                ]
                            )
                        )
                    termination = classify_termination(
                        terminal_eye=last_snap,
                        max_ticks=max_ticks,
                        wall_timed_out=wall_timed_out,
                        process_crashed=process_crashed or not controller_ready,
                        channel_failed=channel_failed,
                        observation_invalid=not provenance_audit_ok,
                    )
                    t1_res = verify_tick1_resources(
                        honest_t1,
                        expected_gold=spec.start_gold,
                        active_slots=seats,
                        expected_ausgleich=FAIR_AUSGLEICH_VALUE,
                        require_frozen_learning=True,
                        expected_teams=dict(zip(seats, teams, strict=True)),
                        expected_ai_types=dict(zip(seats, kis, strict=True)),
                        expected_corners={int(s.slot): int(s.corner) for s in ordered_seats},
                        expected_map=spec.map_name,
                        expected_seed=spec.seed,
                        expected_balance_mode=balance_mode,
                        expected_match_id=spec.match_id,
                        require_human_entry=True,
                        require_spawn_geometry=True,
                    )
                    outcome = match_outcome_from_live_artifacts(
                        spec,
                        t1_res,
                        honest_term,
                        elimination_ticks=elimination_ticks or None,
                        tick_cap_reached=(termination == TERMINATION_TICK_CAP),
                        timed_out=(termination == TERMINATION_WALL_TIMEOUT),
                        expected_tick_cap=max_ticks,
                        require_human_entry=True,
                    )
                    extra_meta: dict[str, Any] = {
                        **dict(outcome.metadata),
                        "expected_attempt_uid": attempt_uid,
                        "code_provenance": code_provenance,
                        "termination": termination,
                        "provenance_audit_ok": provenance_audit_ok,
                        "provenance_audit_errors": provenance_audit_errors,
                        "evidence_sources": dict(honest_t1.get("evidence_sources") or {}),
                        "missing_observation_evidence": missing_obs_ev,
                        "worker_artifact_hashes": worker_artifact_hashes,
                        "tick1_observation_digest": t1_res.observation_snapshot_digest,
                        "seat_assignments": seat_assignments_payload,
                        "ai_entered": bool(ai_entered),
                        "controller_ready": bool(controller_ready),
                        "seat_ownership_ok": bool(seat_ownership_ok),
                        "look_count": look_count,
                        "halt_count": new_ai_halts,
                        "ai_errors": new_ai_errs,
                        "ucp_errors": new_ucp_errs,
                        "p95_ticks_per_look": p95_gap,
                    }
                    if not seat_ownership_ok or not provenance_audit_ok:
                        if extra_meta.get("provenance") == "live":
                            extra_meta["provenance"] = "unverified"
                        extra_meta["unverified"] = True
                        extra_meta.setdefault(
                            "failure_reason",
                            "seat_ownership_failed"
                            if not seat_ownership_ok
                            else "provenance_audit_failed",
                        )
                        outcome = replace(outcome, status="invalid", metadata=extra_meta)
                    elif termination == TERMINATION_CRASH and outcome.status in (
                        "completed",
                        "tick_cap",
                    ):
                        extra_meta.setdefault("failure_reason", "match_crashed")
                        outcome = replace(outcome, status="crash", metadata=extra_meta)
                    else:
                        outcome = replace(outcome, metadata=extra_meta)
                    outcomes.append(outcome)
                else:
                    fail_reason = (
                        "controller_not_ready"
                        if not controller_ready
                        else ("wall_timeout" if wall_timed_out else "missing_match_snapshots")
                    )
                    crash_meta: dict[str, Any] = {
                        "provenance": "unverified",
                        "unverified": True,
                        "seed": spec.seed,
                        "match_uid": spec.match_id,
                        "attempt_uid": obs_bridge_attempt or attempt_uid,
                        "expected_attempt_uid": attempt_uid,
                        "code_provenance": code_provenance,
                        "seat_assignments": seat_assignments_payload,
                        "roster_signature": tuple(str(s.agent_id) for s in corner_seats),
                        "termination": TERMINATION_CRASH if not controller_ready else termination,
                        "provenance_audit_ok": False,
                        "provenance_audit_errors": provenance_audit_errors,
                        "tick1_ok": False,
                        "ai_entered": bool(ai_entered),
                        "controller_ready": bool(controller_ready),
                        "seat_ownership_ok": bool(seat_ownership_ok),
                        "look_count": look_count,
                        "halt_count": new_ai_halts,
                        "ai_errors": new_ai_errs,
                        "ucp_errors": new_ucp_errs,
                        "p95_ticks_per_look": p95_gap,
                        "failure_reason": fail_reason,
                    }
                    outcome = MatchOutcome(
                        match_id=spec.match_id,
                        block_id=spec.block_id,
                        parent_block_id=spec.effective_parent_block_id,
                        mode=spec.mode,
                        balance=spec.balance,
                        start_gold=spec.start_gold,
                        map_name=spec.map_name,
                        split=spec.split,
                        teams=canonical_teams,
                        ranks=tuple(1 for _ in canonical_teams),
                        duration_ticks=final_tick_val,
                        status=TERMINATION_CRASH,
                        metadata=crash_meta,
                    )
                    outcomes.append(outcome)

                out_meta = outcome.metadata
                tick1_ok_val = bool(t1_res.ok) if t1_res is not None else False
                row_unverified = bool(
                    outcome.is_unverified
                    or not provenance_audit_ok
                    or not tick1_ok_val
                    or not seat_ownership_ok
                    or not controller_ready
                )
                cap_margin = (
                    compute_cap_margin_diagnostics(last_snap, seat_assignments_payload)
                    if (termination == TERMINATION_TICK_CAP and last_snap is not None)
                    else None
                )
                if cap_margin is not None:
                    outcome = replace(
                        outcome, metadata={**dict(outcome.metadata), "cap_margin": cap_margin}
                    )
                    outcomes[-1] = outcome
                row = {
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "instance": instance,
                    "balance_mode": balance_mode,
                    "match_id": spec.match_id,
                    "block_id": spec.block_id,
                    "parent_block_id": spec.effective_parent_block_id,
                    "mode": spec.mode,
                    "map": spec.map_name,
                    "split": spec.split,
                    "gold": spec.start_gold,
                    "seed": spec.seed,
                    "termination": termination,
                    "elapsed_s": round(elapsed, 2),
                    "final_tick": final_tick_val,
                    "game_over": last_snap.get("game_over") if last_snap else 0,
                    "eye_cost_max_us": cost_max,
                    "eye_cost_median_us": statistics.median(cost_samples) if cost_samples else 0,
                    "final_tempo": applied_tempo,
                    "p95_ticks_per_look": p95_gap,
                    "look_count": look_count,
                    "per_seat_ai_entered": per_seat_ai_entered,
                    "per_seat_looks": per_seat_looks,
                    "per_seat_p95": per_seat_p95,
                    "per_seat_max_gap": per_seat_max_gap,
                    "max_look_gap_ticks": max_look_gap_val,
                    "max_blind_share": max_blind_share_val,
                    "ai_entered": bool(ai_entered),
                    "controller_ready": bool(controller_ready),
                    "seat_ownership_ok": bool(seat_ownership_ok),
                    "new_ucp3_err_fatl": new_ucp_errs,
                    "new_ai_run_errors": new_ai_errs,
                    "halt_count": new_ai_halts,
                    "new_ai_halts": new_ai_halts,
                    "provenance": out_meta.get("provenance"),
                    "provenance_audit_ok": provenance_audit_ok,
                    "provenance_audit_errors": provenance_audit_errors,
                    "tick1_ok": tick1_ok_val,
                    "unverified": row_unverified,
                    "synthetic": False,
                    "observation_digest": out_meta.get("observation_digest"),
                    "tick1_observation_digest": out_meta.get("tick1_observation_digest"),
                    "artifact_digest": out_meta.get("artifact_digest"),
                    "match_uid": out_meta.get("match_uid", spec.match_id),
                    "attempt_uid": out_meta.get("attempt_uid", attempt_uid),
                    "roster_signature": (
                        list(out_meta["roster_signature"])
                        if out_meta.get("roster_signature") is not None
                        else None
                    ),
                    "seat_signature": (
                        [list(item) for item in out_meta["seat_signature"]]
                        if out_meta.get("seat_signature") is not None
                        else None
                    ),
                    "corner_signature": (
                        [list(item) for item in out_meta["corner_signature"]]
                        if out_meta.get("corner_signature") is not None
                        else None
                    ),
                    "seat_assignments": seat_assignments_payload,
                    "observed_teams": out_meta.get("observed_teams"),
                    "ausgleich": out_meta.get("ausgleich"),
                    "freeze_learning": out_meta.get("freeze_learning"),
                    "failure_reason": out_meta.get("failure_reason"),
                    "status": outcome.status,
                    "teams": [list(t) for t in outcome.teams],
                    "ranks": list(outcome.ranks),
                    "cap_margin": cap_margin,
                    "code_provenance": code_provenance,
                    "worker_artifact_hashes": worker_artifact_hashes,
                    "evidence_sources": out_meta.get("evidence_sources"),
                    "missing_observation_evidence": list(
                        out_meta.get("missing_observation_evidence") or ()
                    ),
                }
                if custom_pack_paths:
                    row["custom_packs"] = {k: str(v) for k, v in custom_pack_paths.items()}
                row["row_digest"] = compute_ledger_row_digest(row)
                persisted_rows.append(row)
                with ledger_path.open("a", encoding="utf-8") as fp:
                    fp.write(json.dumps(row) + "\n")

                started_parents = {s.effective_parent_block_id for s in launched_specs}
                launched_by_mid = {ls.match_id: ls for ls in launched_specs}
                started_schedule = [
                    launched_by_mid.get(s.match_id, s)
                    for s in schedule
                    if s.effective_parent_block_id in started_parents
                ]
                governed = compute_governed_ratings(
                    outcomes,
                    expected_schedule=started_schedule if started_schedule else None,
                    quality_by_match_id=quality_by_match_id,
                    max_p95_ticks=max_p95_ticks,
                    require_p95=True,
                    require_strict_governance=True,
                    anchor_agent="SamurAI",
                    require_three_order_ffa4=not compact_ffa4,
                )
                governed["balance_mode"] = balance_mode
                governed["stopped_for_deadline"] = stopped_for_deadline
                governed["code_provenance"] = code_provenance
                governed["worker_artifact_hashes"] = worker_artifact_hashes
                if custom_pack_paths:
                    governed["custom_packs"] = {k: str(v) for k, v in custom_pack_paths.items()}
                ratings_path.write_text(json.dumps(governed, indent=2), encoding="utf-8")

            # Astra P1 #5: Stop ai_proc and collect shutdown-phase errors/halts BEFORE finalizing ratings!
            if ai_proc is not None:
                graceful_stop_ai(ai_proc, stop_file, timeout_s=DEFAULT_GRACEFUL_STOP_TIMEOUT_S)
                ai_proc = None
            if ai_log_fp is not None:
                try:
                    ai_log_fp.flush()
                except Exception:
                    pass
            if persisted_rows and launched_specs:
                post_ai_txt = (
                    ai_log_path.read_text(encoding="utf-8", errors="replace")
                    if ai_log_path.is_file()
                    else ""
                )
                post_total_ai_errs, post_total_ai_halts = count_ai_log_errors_and_halts(post_ai_txt)
                post_ai_errs = max(0, post_total_ai_errs - prev_ai_errs)
                post_ai_halts = max(0, post_total_ai_halts - prev_ai_halts)
                post_ucp_txt = (
                    log_path.read_text(encoding="utf-8", errors="replace")
                    if log_path.is_file()
                    else ""
                )
                post_ucp_raw = sum(
                    1 for ln in post_ucp_txt.splitlines() if "ERR|" in ln or "FATL|" in ln
                )
                post_ucp_pat_errs, post_ucp_pat_halts = count_ai_log_errors_and_halts(post_ucp_txt)
                post_ucp_errs = max(0, (post_ucp_raw + post_ucp_pat_errs) - prev_ucp_errs)
                post_ucp_halts = max(0, post_ucp_pat_halts - prev_ucp_halts)
                post_total_halts = post_ai_halts + post_ucp_halts
                if post_ai_errs > 0 or post_total_halts > 0 or post_ucp_errs > 0:
                    last_mid = launched_specs[-1].match_id
                    last_q = dict(quality_by_match_id.get(last_mid, {}))
                    last_q["ai_errors"] = int(last_q.get("ai_errors", 0)) + post_ai_errs
                    last_q["halt_count"] = int(last_q.get("halt_count", 0)) + post_total_halts
                    last_q["ucp_errors"] = int(last_q.get("ucp_errors", 0)) + post_ucp_errs
                    quality_by_match_id[last_mid] = last_q
                    last_row = persisted_rows[-1]
                    last_row["new_ai_run_errors"] = (
                        int(last_row.get("new_ai_run_errors", 0)) + post_ai_errs
                    )
                    last_row["halt_count"] = int(last_row.get("halt_count", 0)) + post_total_halts
                    last_row["new_ai_halts"] = (
                        int(last_row.get("new_ai_halts", 0)) + post_total_halts
                    )
                    last_row["new_ucp3_err_fatl"] = (
                        int(last_row.get("new_ucp3_err_fatl", 0)) + post_ucp_errs
                    )
                    ledger_path.write_text(
                        "".join(prior_ledger_lines)
                        + "".join(json.dumps(r) + "\n" for r in persisted_rows),
                        encoding="utf-8",
                    )

            started_parents = {s.effective_parent_block_id for s in launched_specs}
            launched_by_mid = {ls.match_id: ls for ls in launched_specs}
            started_schedule = [
                launched_by_mid.get(s.match_id, s)
                for s in schedule
                if s.effective_parent_block_id in started_parents
            ]
            governed = compute_governed_ratings(
                outcomes,
                expected_schedule=started_schedule if started_schedule else None,
                quality_by_match_id=quality_by_match_id,
                max_p95_ticks=max_p95_ticks,
                require_p95=True,
                require_strict_governance=True,
                anchor_agent="SamurAI",
                require_three_order_ffa4=not compact_ffa4,
            )
            governed["balance_mode"] = balance_mode
            governed["split"] = split_norm
            governed["stopped_for_deadline"] = stopped_for_deadline
            governed["code_provenance"] = code_provenance
            governed["native_provenance"] = native_provenance
            governed["worker_artifact_hashes"] = worker_artifact_hashes
            if custom_pack_paths:
                governed["custom_packs"] = {k: str(v) for k, v in custom_pack_paths.items()}
            ratings_path.write_text(json.dumps(governed, indent=2), encoding="utf-8")
            return governed
        finally:
            if ai_proc is not None:
                graceful_stop_ai(ai_proc, stop_file, timeout_s=DEFAULT_GRACEFUL_STOP_TIMEOUT_S)
            if game_proc and game_proc.poll() is None:
                try:
                    shc.menue()
                    time.sleep(MENU_SETTLE_SHORT_S)
                except Exception:
                    pass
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
    pack: str | Path | None = None,
    map_name: str = DEFAULT_LEAGUE_MAP,
    max_matches: int = 15,
    max_ticks: int = 24000,
    match_timeout_s: float = 0.0,
    tempo: int = 240,
    target_p95: float = 75.0,
    until_local: str | None = None,
    permit_path: Path | None = None,
    base_seed: int | None = None,
    frozen: bool = False,
    allow_dirty: bool = False,
    repo_root: Path | None = None,
    expected_map_hashes: Mapping[str, str] | None = None,
    expected_balance_hashes: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Execute a live zero-restart 1vMany Vanilla-Retraced allied gauntlet batch."""
    code_provenance = _collect_and_enforce_runtime_provenance(
        repo_root, frozen=frozen, allow_dirty=allow_dirty
    )
    native_provenance = _collect_native_provenance()
    verify_existing_permit(permit_path)
    deadline = parse_local_deadline(until_local)
    inst_dir, balance_mode = _resolve_instance_dir(instance)
    if match_timeout_s <= 0.0:
        match_timeout_s = max(360.0, max_ticks / 40.0 + 120.0)

    eff_map = _normalize_map_name(map_name)
    schedule = build_gauntlet_schedule(
        balance_mode,
        base_seed=base_seed,
        map_name=eff_map,
        stages=stages,
        pack=pack,
    )[:max_matches]
    required_maps = tuple(dict.fromkeys([eff_map, *(str(sp["map"]) for sp in schedule)]))
    custom_g_packs: dict[str, Path] = {}
    for sp in schedule:
        pp = Path(sp["pack_path"]).resolve()
        if pp not in {bp.resolve() for bp in PACK_PATHS.values()}:
            custom_g_packs[str(sp["personality"])] = pp

    eff_expected_map_hashes = (
        expected_map_hashes
        if expected_map_hashes is not None
        else resolve_canonical_map_hashes(required_maps, repo_root=repo_root)
    )
    eff_expected_balance_hashes = (
        expected_balance_hashes
        if expected_balance_hashes is not None
        else resolve_canonical_balance_hashes(balance_mode, repo_root=repo_root)
    )

    # Astra P0 #3: Mandatory competitive install preflight BEFORE ANY cleanup or game launch!
    preflight = run_batch_preflight(
        inst_dir,
        balance_mode=balance_mode,
        required_maps=required_maps,
        custom_pack_paths=custom_g_packs or None,
        expected_map_hashes=eff_expected_map_hashes or None,
        expected_balance_hashes=eff_expected_balance_hashes or None,
        repo_root=repo_root,
        require_canonical_fallback=True,
    )
    if not preflight.get("ok"):
        raise RuntimeError(
            "Competitive gauntlet preflight failed before cleanup/launch: "
            + "; ".join(preflight.get("errors") or ("unknown_preflight_failure",))
        )
    worker_artifact_hashes = dict(preflight.get("artifact_hashes") or {})
    worker_artifact_hashes["native_core"] = native_provenance
    observed_preflight_freeze = preflight.get("observed_freeze_learning")

    out_dir.mkdir(parents=True, exist_ok=True)
    with _scoped_live_batch_env(
        instance=instance,
        inst_dir=inst_dir,
        vs_path=vs_path,
        src_dir=REPO_ROOT / "src",
    ):
        ledger_path = out_dir / "gauntlet_outcomes.jsonl"
        bridge = inst_dir / "ucp" / "villagestudio"
        log_path = inst_dir / "ucp3.log"
        err_log = inst_dir / "ucp3-error-log.log"
        eye_path = bridge / "eye.json"
        cfg_path = bridge / "selfaware_engine_config.json"
        stop_file = bridge / f"stop_ai_gauntlet_{os.getpid()}.flag"

        from selfaware.game.ucp import shc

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
            safe_tag = re.sub(r"[^A-Za-z0-9._-]+", "_", str(personality)).strip("_") or "custom"
            ai_log_path = out_dir / f"ai_run_{safe_tag}.log"
            if ai_proc is not None and ai_proc.poll() is None and active_personality == personality:
                return ai_log_path
            stop_ai()
            ai_env = dict(os.environ)
            ai_env["SAMURAI_REQUIRE_NATIVE"] = "1"
            ai_env["SAMURAI_LOGS"] = str(out_dir / "samurai_logs")
            ai_env["SHC_SPIELORDNER"] = str(inst_dir.resolve())
            ai_env["START_CHECK_FOLDER"] = str(inst_dir.resolve())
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
                    str(inst_dir.resolve()) if Path(str(instance)).is_dir() else instance,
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
                write_attempt_manifest(
                    out_dir,
                    match_id=match_id,
                    attempt_uid=attempt_uid,
                    instance=instance,
                    balance_mode=balance_mode,
                    mode="gauntlet_1vmany",
                    map_name=str(spec["map"]),
                    seed=seed,
                    start_gold=gold,
                    worker_artifact_hashes=worker_artifact_hashes,
                    code_provenance=code_provenance,
                    observed_preflight={
                        "observed_ausgleich": preflight.get("observed_ausgleich"),
                        "observed_freeze_learning": observed_preflight_freeze,
                        "observed_balance_mode": preflight.get("observed_balance_mode"),
                    },
                )
                controller_ready, controller_errors = verify_controller_readiness(
                    bridge,
                    ai_proc=ai_proc,
                    scheduled_slots=[1],
                    disallowed_slot_ai_pairs=[
                        (2 + idx, int(ek)) for idx, ek in enumerate(enemy_kis)
                    ],
                    require_engine_config=True,
                )

                channel_failed = not controller_ready
                if controller_ready:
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
                log_txt = (
                    log_path.read_text(encoding="utf-8", errors="replace")
                    if log_path.is_file()
                    else ""
                )
                ucp_errs = [ln for ln in log_txt.splitlines() if "ERR|" in ln or "FATL|" in ln]
                new_ucp_errs = max(0, len(ucp_errs) - prev_ucp_errs)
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
                new_ai_errs, new_ai_halts = count_ai_log_errors_and_halts(ai_lines)

                obs_g_attempt: str | None = None
                obs_g_match_uid: str | None = None
                g_muid_file = bridge / "match_uid.txt"
                if g_muid_file.is_file():
                    try:
                        g_tok = g_muid_file.read_text(encoding="utf-8").strip()
                        if g_tok:
                            obs_g_attempt = g_tok
                            if ":" in g_tok:
                                obs_g_match_uid = g_tok.rsplit(":", 1)[0]
                    except OSError:
                        pass
                g_bridge_errors: list[str] = []
                if obs_g_attempt is None:
                    g_bridge_errors.append("missing_bridge_attempt_uid")
                elif obs_g_attempt != attempt_uid:
                    g_bridge_errors.append(
                        f"bridge_attempt_uid_mismatch:{obs_g_attempt!r}!={attempt_uid!r}"
                    )
                if obs_g_match_uid is not None and obs_g_match_uid != match_id:
                    g_bridge_errors.append(
                        f"bridge_match_uid_mismatch:{obs_g_match_uid!r}!={match_id!r}"
                    )

                g_t1_snap = (
                    build_honest_artifact_snapshot(
                        tick1_snap,
                        observed_ausgleich=observed_ausgleich_mem,
                        observed_balance_mode=preflight.get("observed_balance_mode"),
                        observed_freeze_learning=observed_preflight_freeze,
                        observed_match_uid=obs_g_match_uid,
                        observed_attempt_uid=obs_g_attempt,
                    )
                    if tick1_snap is not None
                    else None
                )
                g_term_snap = (
                    build_honest_artifact_snapshot(
                        last_snap,
                        observed_ausgleich=observed_ausgleich_mem,
                        observed_balance_mode=preflight.get("observed_balance_mode"),
                        observed_freeze_learning=observed_preflight_freeze,
                        observed_match_uid=obs_g_match_uid,
                        observed_attempt_uid=obs_g_attempt,
                    )
                    if last_snap is not None
                    else None
                )
                gauntlet_prov = verify_gauntlet_match_provenance(
                    g_t1_snap,
                    g_term_snap,
                    expected_match_uid=match_id,
                    expected_attempt_uid=attempt_uid,
                    expected_seed=seed,
                    expected_map=str(spec["map"]),
                    expected_gold=gold,
                    expected_enemy_kis=enemy_kis,
                    expected_corners=corners,
                    expected_balance_mode=balance_mode,
                    observed_ausgleich_mem=observed_ausgleich_mem,
                    observed_freeze_learning=observed_preflight_freeze,
                    ai_errors=new_ai_errs,
                    ucp_errors=new_ucp_errs,
                    halt_count=new_ai_halts,
                    ai_entered=bool(ai_entered),
                    controller_ready=bool(controller_ready),
                )
                seat_ownership_ok = bool(gauntlet_prov["seat_ownership_ok"])
                gauntlet_prov_errors = list(
                    dict.fromkeys([*controller_errors, *g_bridge_errors, *gauntlet_prov["errors"]])
                )
                gauntlet_prov_ok = bool(
                    gauntlet_prov["ok"] and controller_ready and not g_bridge_errors
                )
                termination = classify_termination(
                    terminal_eye=last_snap,
                    max_ticks=max_ticks,
                    wall_timed_out=wall_timed_out,
                    process_crashed=process_crashed or not controller_ready,
                    channel_failed=channel_failed,
                    observation_invalid=not gauntlet_prov_ok,
                )

                p1_won = False
                enemies_eliminated = 0
                p1_killed = 0
                p1_lost = 0
                result_label = "INVALID" if not gauntlet_prov_ok else termination.upper()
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
                    if termination == TERMINATION_COMPLETED and gauntlet_prov_ok:
                        p1_won = int(p1.get("winning_team", 0)) == 1 or (
                            int(p1.get("lord_killed_by", 0)) == 0
                            and enemies_eliminated == n_enemies
                        )
                        result_label = "WIN" if p1_won else "LOSS"

                look_count = len(look_gaps)
                p95_gap = round(percentile_p95(look_gaps), 1) if look_gaps else None

                row = {
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "instance": instance,
                    "balance_mode": balance_mode,
                    "mode": "gauntlet_1vmany",
                    "rating_eligible": False,
                    "provenance_scope": "asymmetric_gauntlet",
                    "match_id": match_id,
                    "attempt_uid": attempt_uid,
                    "tag": spec["tag"],
                    "personality": personality,
                    "map": str(spec["map"]),
                    "gold": gold,
                    "seed": seed,
                    "n_enemies": n_enemies,
                    "enemy_kis": list(enemy_kis),
                    "enemy_names": spec["enemy_names"],
                    "corners": list(corners),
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
                    "look_count": look_count,
                    "ai_entered": bool(ai_entered),
                    "controller_ready": bool(controller_ready),
                    "seat_ownership_ok": seat_ownership_ok,
                    "new_ucp3_err_fatl": new_ucp_errs,
                    "new_ai_run_errors": new_ai_errs,
                    "halt_count": new_ai_halts,
                    "new_ai_halts": new_ai_halts,
                    "provenance_audit_ok": gauntlet_prov_ok,
                    "provenance_audit_errors": gauntlet_prov_errors,
                    "gauntlet_provenance": {
                        "seat_ownership_ok": gauntlet_prov["seat_ownership_ok"],
                        "team_coalition_ok": gauntlet_prov["team_coalition_ok"],
                        "opponent_identity_ok": gauntlet_prov["opponent_identity_ok"],
                        "starting_resources_ok": gauntlet_prov["starting_resources_ok"],
                        "map_and_spawn_ok": gauntlet_prov["map_and_spawn_ok"],
                        "controller_health_ok": gauntlet_prov["controller_health_ok"],
                    },
                    "worker_artifact_hashes": worker_artifact_hashes,
                    "code_provenance": code_provenance,
                }
                rows_written.append(row)
                with ledger_path.open("a", encoding="utf-8") as fp:
                    fp.write(json.dumps(row) + "\n")

            term_counts: dict[str, int] = defaultdict(int)
            for r in rows_written:
                term_counts[r["termination"]] += 1
            return {
                "balance_mode": balance_mode,
                "mode": "gauntlet_1vmany",
                "rating_eligible": False,
                "matches_run": len(rows_written),
                "verified_matches": sum(1 for r in rows_written if r.get("provenance_audit_ok")),
                "wins": sum(1 for r in rows_written if r["p1_won"]),
                "termination_counts": dict(sorted(term_counts.items())),
                "stopped_for_deadline": stopped_for_deadline,
                "worker_artifact_hashes": worker_artifact_hashes,
                "code_provenance": code_provenance,
            }
        finally:
            stop_ai()
            if game_proc and game_proc.poll() is None:
                try:
                    shc.menue()
                    time.sleep(MENU_SETTLE_SHORT_S)
                except Exception:
                    pass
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


def _row_is_truthy(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return True if math.isnan(float(val)) else val != 0
    if isinstance(val, str):
        return val.strip().lower() not in ("", "0", "false", "no", "n", "off", "none", "null")
    return bool(val)


def _load_outcomes_from_jsonl(
    ledger_path: Path,
) -> tuple[list[MatchOutcome], dict[str, dict[str, Any]]]:
    """Fail-closed deserialization of persisted `outcomes.jsonl` ledger rows.

    NEVER fabricates `provenance="live"`. Restores all provenance, digest, identity, seat,
    and telemetry metadata, and forces any unverified / failed-audit / missing-governance /
    tampered-outcome / duplicate-match-id / duplicate-tick1-digest scoreable row to
    `status="invalid"` + `metadata["unverified"]=True`.
    """
    outcomes: list[MatchOutcome] = []
    quality: dict[str, dict[str, Any]] = {}
    outcome_idx_by_mid: dict[str, int] = {}
    seen_mids: set[str] = set()

    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        if not isinstance(row, Mapping) or "match_id" not in row:
            continue
        mid = str(row["match_id"])
        ai_found, ai_errs, ai_bad = _extract_nonneg_int_max(
            row, "new_ai_run_errors", "ai_errors", "ai_run_error_count"
        )
        ucp_found, ucp_errs, ucp_bad = _extract_nonneg_int_max(
            row, "new_ucp3_err_fatl", "ucp_errors", "ucp3_err_fatl_count"
        )
        halt_found, halt_cnt, halt_bad = _extract_nonneg_int_max(
            row, "halt_count", "new_ai_halts", "ai_halt_count"
        )
        q_entry: dict[str, Any] = {
            "p95_ticks_per_look": row.get("p95_ticks_per_look"),
            "final_tick": row.get("final_tick"),
        }
        if ai_found:
            q_entry["ai_errors"] = None if ai_bad else ai_errs
        if ucp_found:
            q_entry["ucp_errors"] = None if ucp_bad else ucp_errs
        if halt_found:
            q_entry["halt_count"] = None if halt_bad else halt_cnt
        for opt_key in (
            "look_count",
            "ai_entered",
            "controller_ready",
            "seat_ownership_ok",
            "seat_assignments",
            "seat_signature",
            "per_seat_ai_entered",
            "per_seat_looks",
            "per_seat_p95",
            "per_seat_max_gap",
            "max_look_gap_ticks",
            "max_blind_share",
        ):
            if opt_key in row:
                q_entry[opt_key] = row[opt_key]

        # Astra P0 #2: NEVER let a duplicate/malformed row overwrite earlier quality evidence!
        if mid in seen_mids:
            prev_q = dict(quality.get(mid, {}))
            prev_q["duplicate_match_id"] = True
            prev_q["ai_errors"] = max(
                _extract_nonneg_int(prev_q, "ai_errors"),
                _extract_nonneg_int(q_entry, "ai_errors"),
            )
            prev_q["ucp_errors"] = max(
                _extract_nonneg_int(prev_q, "ucp_errors"),
                _extract_nonneg_int(q_entry, "ucp_errors"),
            )
            prev_q["halt_count"] = max(
                _extract_nonneg_int(prev_q, "halt_count"),
                _extract_nonneg_int(q_entry, "halt_count"),
            )
            prev_p95 = _extract_float(prev_q, "p95_ticks_per_look")
            new_p95 = _extract_float(q_entry, "p95_ticks_per_look")
            if prev_p95 is None or new_p95 is None:
                prev_q["p95_ticks_per_look"] = None
            else:
                prev_q["p95_ticks_per_look"] = max(prev_p95, new_p95)
            quality[mid] = prev_q
            if mid in outcome_idx_by_mid:
                idx = outcome_idx_by_mid[mid]
                old_out = outcomes[idx]
                dup_meta = dict(old_out.metadata)
                dup_meta["unverified"] = True
                dup_meta["duplicate_match_id"] = True
                dup_meta["failure_reason"] = "duplicate_match_id_in_ledger"
                outcomes[idx] = replace(old_out, status="invalid", metadata=dup_meta)
            continue

        seen_mids.add(mid)
        quality[mid] = q_entry

        # Reject asymmetric gauntlet rows before restoring into rating outcomes
        if (
            str(row.get("mode", "")).strip().lower().startswith("gauntlet")
            or row.get("rating_eligible") is False
            or str(row.get("provenance_scope", "")).strip().lower() == "asymmetric_gauntlet"
        ):
            continue

        raw_teams = row.get("teams")
        raw_ranks = row.get("ranks")
        if (
            not isinstance(raw_teams, (list, tuple))
            or not isinstance(raw_ranks, (list, tuple))
            or not raw_teams
            or len(raw_teams) != len(raw_ranks)
        ):
            continue
        teams = tuple(tuple(str(a) for a in t) for t in raw_teams)
        if any(isinstance(r, bool) or not isinstance(r, int) for r in raw_ranks):
            continue
        ranks = tuple(int(r) for r in raw_ranks)

        raw_status = str(row.get("status", TERMINATION_CRASH))
        raw_term = str(row.get("termination", "")).strip().lower()
        raw_go = row.get("game_over")
        raw_prov = row.get("provenance")
        prov_is_live = isinstance(raw_prov, str) and raw_prov.strip().lower() == "live"
        prov_audit_ok = row.get("provenance_audit_ok") is True
        tick1_ok = row.get("tick1_ok") is True
        explicit_unverified = (
            _row_is_truthy(row.get("unverified"))
            or _row_is_truthy(row.get("synthetic"))
            or _row_is_truthy(row.get("simulated"))
            or ("verified" in row and row["verified"] is not True)
        )
        # Astra P0 #1 & Opus P1 #3: Missing mandatory governance fields MUST fail closed!
        seat_own_ok = row.get("seat_ownership_ok") is True
        ctrl_ok = row.get("controller_ready") is True
        ai_ent_ok = row.get("ai_entered") is True
        freeze_ok = row.get("freeze_learning") is True
        raw_lc = row.get("look_count")
        look_count_ok = isinstance(raw_lc, int) and not isinstance(raw_lc, bool)

        obs_digest = row.get("observation_digest")
        t1_obs_digest = row.get("tick1_observation_digest")
        art_digest = row.get("artifact_digest")
        att_uid = row.get("attempt_uid")
        has_obs_digest = isinstance(obs_digest, str) and bool(obs_digest.strip())
        has_t1_digest = isinstance(t1_obs_digest, str) and bool(t1_obs_digest.strip())
        has_art_digest = isinstance(art_digest, str) and bool(art_digest.strip())
        has_att_uid = isinstance(att_uid, str) and bool(att_uid.strip())
        distinct_t1_obs = (
            has_obs_digest and has_t1_digest and obs_digest.strip() != t1_obs_digest.strip()
        )
        missing_required_digests = not (
            has_obs_digest and has_t1_digest and distinct_t1_obs and has_art_digest and has_att_uid
        )

        # Astra P0 #3: Cross-field status / termination / game_over / ranks consistency & row_digest
        outcome_tampered = False
        go_is_true = (isinstance(raw_go, bool) and raw_go is True) or (
            isinstance(raw_go, int) and not isinstance(raw_go, bool) and raw_go == 1
        )
        go_is_false = (isinstance(raw_go, bool) and raw_go is False) or (
            isinstance(raw_go, int) and not isinstance(raw_go, bool) and raw_go == 0
        )
        if raw_status == "completed":
            if raw_term != TERMINATION_COMPLETED or not go_is_true:
                outcome_tampered = True
            elif len(ranks) >= 2 and len(set(ranks)) < 2:
                outcome_tampered = True
        elif raw_status == "tick_cap" or raw_term == TERMINATION_TICK_CAP:
            if raw_status != "tick_cap" or raw_term != TERMINATION_TICK_CAP or not go_is_false:
                outcome_tampered = True
            elif not all(r == 1 for r in ranks):
                outcome_tampered = True
        elif raw_status in ("draw", "stalemate"):
            if raw_term in (TERMINATION_WALL_TIMEOUT, TERMINATION_CRASH, "invalid"):
                outcome_tampered = True
        if raw_term in (TERMINATION_WALL_TIMEOUT, TERMINATION_CRASH, "invalid") and raw_status in (
            "completed",
            "tick_cap",
            "draw",
            "stalemate",
        ):
            outcome_tampered = True

        # Astra P0 #1: row_digest is MANDATORY (never optional!)
        raw_rd = row.get("row_digest")
        if not isinstance(raw_rd, str) or raw_rd != compute_ledger_row_digest(row):
            outcome_tampered = True

        meta: dict[str, Any] = {
            "termination": row.get("termination", raw_status),
            "seed": row.get("seed"),
            "p95_ticks_per_look": row.get("p95_ticks_per_look"),
        }
        if ai_found:
            meta["ai_errors"] = None if ai_bad else ai_errs
        if ucp_found:
            meta["ucp_errors"] = None if ucp_bad else ucp_errs
        if halt_found:
            meta["halt_count"] = None if halt_bad else halt_cnt
        if _row_is_truthy(row.get("simulated")):
            meta["simulated"] = True
        if _row_is_truthy(row.get("synthetic")):
            meta["synthetic"] = True
        if raw_prov is not None:
            meta["provenance"] = raw_prov
        for copy_key in (
            "observation_digest",
            "tick1_observation_digest",
            "artifact_digest",
            "match_uid",
            "attempt_uid",
            "seat_assignments",
            "failure_reason",
            "ai_entered",
            "controller_ready",
            "seat_ownership_ok",
            "look_count",
            "per_seat_ai_entered",
            "per_seat_looks",
            "per_seat_p95",
            "per_seat_max_gap",
            "max_look_gap_ticks",
            "max_blind_share",
            "provenance_audit_ok",
            "provenance_audit_errors",
            "tick1_ok",
            "ausgleich",
            "freeze_learning",
            "game_over",
            "row_digest",
            "cap_margin",
            "code_provenance",
            "worker_artifact_hashes",
            "evidence_sources",
            "missing_observation_evidence",
        ):
            if copy_key in row and row[copy_key] is not None:
                meta[copy_key] = row[copy_key]
        if isinstance(row.get("roster_signature"), (list, tuple)):
            meta["roster_signature"] = tuple(str(x) for x in row["roster_signature"])
        if isinstance(row.get("seat_signature"), (list, tuple)):
            meta["seat_signature"] = tuple(tuple(x) for x in row["seat_signature"])
        if isinstance(row.get("corner_signature"), (list, tuple)):
            meta["corner_signature"] = tuple(tuple(x) for x in row["corner_signature"])
        if isinstance(row.get("observed_teams"), Mapping):
            restored_teams: dict[int, int] = {}
            for k, v in row["observed_teams"].items():
                if not isinstance(k, bool) and not isinstance(v, bool) and isinstance(v, int):
                    try:
                        restored_teams[int(k)] = int(v)
                    except (TypeError, ValueError):
                        pass
            if restored_teams:
                meta["observed_teams"] = restored_teams

        integrity_failed = (
            not prov_is_live
            or not prov_audit_ok
            or not tick1_ok
            or explicit_unverified
            or not seat_own_ok
            or not ctrl_ok
            or not ai_ent_ok
            or not freeze_ok
            or not look_count_ok
            or outcome_tampered
        )
        if raw_status in ("completed", "tick_cap", "draw", "stalemate") and (
            integrity_failed or missing_required_digests
        ):
            status = "invalid"
            meta["unverified"] = True
            if outcome_tampered:
                meta["failure_reason"] = "ledger_outcome_tampered"
        else:
            status = raw_status
            if explicit_unverified or not prov_is_live or not seat_own_ok or outcome_tampered:
                meta["unverified"] = True

        outcome_idx_by_mid[mid] = len(outcomes)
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
                status=status,
                metadata=meta,
            )
        )

    # Reject duplicate tick1_observation_digest across distinct match_ids
    t1_to_indices: dict[str, list[int]] = defaultdict(list)
    for idx, out in enumerate(outcomes):
        t1_d = out.metadata.get("tick1_observation_digest")
        if isinstance(t1_d, str) and t1_d.strip():
            t1_to_indices[t1_d.strip()].append(idx)
    for indices in t1_to_indices.values():
        if len(indices) > 1:
            for idx in indices:
                old_out = outcomes[idx]
                dup_meta = dict(old_out.metadata)
                dup_meta["unverified"] = True
                dup_meta["failure_reason"] = "duplicate_tick1_observation_digest"
                outcomes[idx] = replace(old_out, status="invalid", metadata=dup_meta)

    return outcomes, quality


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tools.league.live_batch",
        description="Governed live Stronghold Crusader league & gauntlet batch runner.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_league = sub.add_parser("league", help="Run governed live selbstspiel league batch")
    p_league.add_argument(
        "--instance",
        required=True,
        help="hillclimb-vanilla, hillclimb-ascension, or an explicit isolated worker directory path",
    )
    p_league.add_argument("--out-dir", type=Path, default=None)
    p_league.add_argument("--vs-path", type=Path, default=None)
    p_league.add_argument("--modes", default="1v1,2v2,ffa4")
    p_league.add_argument(
        "--split",
        default="selection",
        choices=("selection", "holdout"),
        help="Schedule split: 'selection' or 'holdout' (default: selection).",
    )
    p_league.add_argument(
        "--replicates",
        type=int,
        default=1,
        help="Number of independent parent-seed replicates per matchup (default: 1).",
    )
    p_league.add_argument(
        "--for-promotion",
        action="store_true",
        default=False,
        help="Enforce pre-execution 24-cell promotion coverage feasibility check (requires --split holdout).",
    )
    p_league.add_argument("--promotion-candidate", default=None)
    p_league.add_argument("--promotion-incumbent", default=None)
    p_league.add_argument("--balance-mode", default=None, choices=("vanilla", "ascension"))
    p_league.add_argument(
        "--both-balances",
        action="store_true",
        default=False,
        help="Build combined two-balance ('vanilla', 'ascension') 24-cell holdout schedule (for --dry-run).",
    )
    p_league.add_argument(
        "--single-balance-only",
        action="store_true",
        default=False,
        help="Evaluate single-instance holdout feasibility against this balance's 12 cells.",
    )
    p_league.add_argument(
        "--map",
        dest="map_name",
        default=DEFAULT_LEAGUE_MAP,
        help=f"SHC skirmish map name (default: {DEFAULT_LEAGUE_MAP!r}).",
    )
    p_league.add_argument(
        "--pack",
        dest="packs",
        action="append",
        default=None,
        help=(
            "Optional personality name or explicit ai-pack.v2 / strategy-author.v1 JSON path "
            "to schedule in governed league blocks (repeatable or comma-separated)."
        ),
    )
    p_league.add_argument("--max-matches", type=int, default=DEFAULT_LEAGUE_MAX_MATCHES)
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
    p_league.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help=(
            "Build and print the exact complete parent-block schedule and exit 0 without "
            "touching partie_freigabe.json or launching Stronghold Crusader."
        ),
    )
    p_league.add_argument(
        "--frozen",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Require clean tracked git worktree for frozen competitive runs (default: --frozen).",
    )
    p_league.add_argument(
        "--allow-dirty",
        action="store_true",
        default=False,
        help="Override clean-tree gate on dirty git worktree (recorded in code_provenance).",
    )
    p_league.add_argument("--repo-root", type=Path, default=None)

    p_gauntlet = sub.add_parser("gauntlet", help="Run governed live 1vMany VR gauntlet batch")
    p_gauntlet.add_argument(
        "--instance",
        required=True,
        help="hillclimb-vanilla, hillclimb-ascension, or an explicit isolated worker directory path",
    )
    p_gauntlet.add_argument("--out-dir", required=True, type=Path)
    p_gauntlet.add_argument("--vs-path", type=Path, default=None)
    p_gauntlet.add_argument("--stages", default="")
    p_gauntlet.add_argument(
        "--map",
        dest="map_name",
        default=DEFAULT_LEAGUE_MAP,
        help=f"SHC skirmish map name (default: {DEFAULT_LEAGUE_MAP!r}).",
    )
    p_gauntlet.add_argument(
        "--pack",
        default=None,
        help=(
            "Optional personality name or explicit ai-pack.v2 / strategy-author.v1 JSON path "
            "for all gauntlet stages"
        ),
    )
    p_gauntlet.add_argument("--max-matches", type=int, default=15)
    p_gauntlet.add_argument("--max-ticks", type=int, default=24000)
    p_gauntlet.add_argument("--match-timeout-s", type=float, default=0.0)
    p_gauntlet.add_argument("--tempo", type=int, default=240)
    p_gauntlet.add_argument("--target-p95", type=float, default=75.0)
    p_gauntlet.add_argument(
        "--until-local", default=None, help="Stop cleanly before HH:MM local time"
    )
    p_gauntlet.add_argument("--base-seed", type=int, default=None)
    p_gauntlet.add_argument(
        "--frozen",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Require clean tracked git worktree for frozen competitive runs (default: --frozen).",
    )
    p_gauntlet.add_argument(
        "--allow-dirty",
        action="store_true",
        default=False,
        help="Override clean-tree gate on dirty git worktree (recorded in code_provenance).",
    )
    p_gauntlet.add_argument("--repo-root", type=Path, default=None)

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
        if not args.dry_run and args.out_dir is None:
            parser.error("--out-dir is required unless --dry-run is set")
        modes = [m.strip() for m in args.modes.split(",") if m.strip()]
        packs = _parse_pack_args(args.packs)
        summary = run_live_league_batch(
            instance=args.instance,
            out_dir=args.out_dir,
            vs_path=args.vs_path,
            modes=modes,
            packs=packs or None,
            map_name=args.map_name,
            max_matches=args.max_matches,
            max_ticks=args.max_ticks,
            match_timeout_s=args.match_timeout_s,
            tempo=args.tempo,
            target_p95=args.target_p95,
            max_p95_ticks=args.max_p95_ticks,
            until_local=args.until_local,
            base_seed=args.base_seed,
            compact_ffa4=args.compact_ffa4,
            split=args.split,
            replicates=args.replicates,
            for_promotion=args.for_promotion,
            promotion_candidate=args.promotion_candidate,
            promotion_incumbent=args.promotion_incumbent,
            balance_mode=args.balance_mode,
            balances=BALANCES if args.both_balances else None,
            single_balance_only=args.single_balance_only,
            dry_run=args.dry_run,
            frozen=args.frozen,
            allow_dirty=args.allow_dirty,
            repo_root=args.repo_root,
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
            pack=args.pack,
            map_name=args.map_name,
            max_matches=args.max_matches,
            max_ticks=args.max_ticks,
            match_timeout_s=args.match_timeout_s,
            tempo=args.tempo,
            target_p95=args.target_p95,
            until_local=args.until_local,
            base_seed=args.base_seed,
            frozen=args.frozen,
            allow_dirty=args.allow_dirty,
            repo_root=args.repo_root,
        )
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "rate":
        outcomes, quality = _load_outcomes_from_jsonl(args.ledger)
        summary = compute_governed_ratings(
            outcomes,
            quality_by_match_id=quality,
            max_p95_ticks=args.max_p95_ticks,
            require_p95=True,
            require_strict_governance=True,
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
