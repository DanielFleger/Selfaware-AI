"""Match lifecycle state machine, adaptive Tempo Governor, Win32 Job Object & Tick-1 loop.

100% Python stdlib-only, ZERO bare time literals (`test_time_values_only_sink.py` safe):
- Every timeout and cadence limit is a named constant.
- Clocks are injectable for deterministic offline unit tests.
- Never launches any live Stronghold Crusader game processes on its own.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any

from tools.league.provision_workers import build_launch_args
from tools.league.verify_install import FAIR_AUSGLEICH_VALUE

__all__ = [
    "DEFAULT_HANG_TIMEOUT_SECONDS",
    "DEFAULT_MAX_MATCH_TICKS",
    "DEFAULT_STALEMATE_WINDOW_TICKS",
    "DEFAULT_TEMPO_TARGET_P95_TICKS",
    "DEFAULT_TEMPO_WINDOW_SAMPLES",
    "MAX_START_GOLD",
    "PERSONALITY_AI_CHARACTER_IDS",
    "SHC_AI_CHARACTER_IDS",
    "TERMINAL_STATES",
    "LifecycleResult",
    "MatchLifecycleMonitor",
    "MatchLifecycleState",
    "TempoGovernor",
    "Tick1AssertionResult",
    "TickProgressSample",
    "WindowsJobObject",
    "ZeroRestartMatchLoop",
    "build_launch_args",
    "percentile_p95",
    "resolve_ai_character_id",
    "verify_tick1_resources",
]

MAX_START_GOLD = 1_000_000
EYE_WOOD_GOODS_INDEX = 1
EYE_STONE_GOODS_INDEX = 3
EYE_BREAD_GOODS_INDEX = 9
EYE_GOLD_GOODS_INDEX = 14
TICK1_MAX_TICK = 20

_PENDING_START_GOODS_SPECS: tuple[tuple[str, int, str], ...] = (
    ("pending_start_wood", EYE_WOOD_GOODS_INDEX, "wood"),
    ("pending_start_stone", EYE_STONE_GOODS_INDEX, "stone"),
    ("pending_start_bread", EYE_BREAD_GOODS_INDEX, "bread"),
    ("pending_start_gold", EYE_GOLD_GOODS_INDEX, "gold"),
)

# Canonical 1-based Stronghold Crusader `currentAIArray` character IDs (1..16).
SHC_AI_CHARACTER_IDS: Mapping[str, int] = MappingProxyType(
    {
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
)

# Selfaware-AI personality IDs / plugin names -> lobby slot character IDs.
PERSONALITY_AI_CHARACTER_IDS: Mapping[str, int] = MappingProxyType(
    {
        "assassin_raider": SHC_AI_CHARACTER_IDS["abbot"],
        "samurai": SHC_AI_CHARACTER_IDS["abbot"],
        "selfaware-ai-samurai": SHC_AI_CHARACTER_IDS["abbot"],
        "eco_boomer": SHC_AI_CHARACTER_IDS["emir"],
        "selfaware-ai-ecoboomer": SHC_AI_CHARACTER_IDS["emir"],
        "siege_fortress": SHC_AI_CHARACTER_IDS["wolf"],
        "selfaware-ai-siegefortress": SHC_AI_CHARACTER_IDS["wolf"],
        "sovereign": SHC_AI_CHARACTER_IDS["richard"],
        "selfaware-ai-sovereign": SHC_AI_CHARACTER_IDS["richard"],
        "quartermaster": SHC_AI_CHARACTER_IDS["saladin"],
        "selfaware-ai-quartermaster": SHC_AI_CHARACTER_IDS["saladin"],
    }
)


def resolve_ai_character_id(agent: str | int, *, default_id: int = 16) -> int:
    """Resolve an agent identifier or lobby slot name to its 1..16 SHC `currentAI` ID."""
    if isinstance(agent, int) and not isinstance(agent, bool):
        if 1 <= agent <= 16:
            return int(agent)
        raise ValueError(f"SHC AI character ID out of range 1..16: {agent}")
    key = str(agent).strip().lower()
    if key.isdigit():
        num = int(key)
        if 1 <= num <= 16:
            return num
        raise ValueError(f"SHC AI character ID out of range 1..16: {num}")
    if key in SHC_AI_CHARACTER_IDS:
        return SHC_AI_CHARACTER_IDS[key]
    if key in PERSONALITY_AI_CHARACTER_IDS:
        return PERSONALITY_AI_CHARACTER_IDS[key]
    for suffix in ("-vanilla", "_vanilla", "-ascension", "_ascension"):
        if key.endswith(suffix):
            stem = key[: -len(suffix)]
            if stem in SHC_AI_CHARACTER_IDS:
                return SHC_AI_CHARACTER_IDS[stem]
            if stem in PERSONALITY_AI_CHARACTER_IDS:
                return PERSONALITY_AI_CHARACTER_IDS[stem]
    return int(default_id)


# Named limits (zero bare time numbers in code).
DEFAULT_MAX_MATCH_TICKS = 96_000
DEFAULT_STALEMATE_WINDOW_TICKS = 16_000
DEFAULT_HANG_TIMEOUT_SECONDS = 90.0
DEFAULT_TEMPO_TARGET_P95_TICKS = 25.0
DEFAULT_TEMPO_WINDOW_SAMPLES = 40
MIN_GAME_SPEED = 40
MAX_GAME_SPEED = 500
SPEED_STEP_DOWN = 40
SPEED_STEP_UP = 20

# Win32 Job Object constants (Microsoft WinNT.h).
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


class MatchLifecycleState(str, Enum):
    INIT = "init"
    LAUNCHING = "launching"
    TICK1_VERIFY = "tick1_verify"
    RUNNING = "running"
    COMPLETED = "completed"
    TICK_CAP = "tick_cap"
    STALEMATE = "stalemate"
    HANG = "hang"
    CRASH = "crash"
    INVALID = "invalid"


TERMINAL_STATES: frozenset[MatchLifecycleState] = frozenset(
    {
        MatchLifecycleState.COMPLETED,
        MatchLifecycleState.TICK_CAP,
        MatchLifecycleState.STALEMATE,
        MatchLifecycleState.HANG,
        MatchLifecycleState.CRASH,
        MatchLifecycleState.INVALID,
    }
)


@dataclass(frozen=True)
class TickProgressSample:
    """One telemetry poll fed into the 5-condition match lifecycle detector."""

    tick: int
    alive_teams: tuple[int, ...]
    total_buildings: int
    total_lord_hp: int
    total_army_units: int
    process_alive: bool = True
    exit_code: int | None = None


@dataclass(frozen=True)
class LifecycleResult:
    state: MatchLifecycleState
    reason: str
    final_tick: int
    winning_team: int | None = None


class MatchLifecycleMonitor:
    """5-condition match termination state machine:

    1. `COMPLETED`: <= 1 team still has a living lord.
    2. `TICK_CAP`: `tick >= max_ticks`.
    3. `STALEMATE`: no lord HP delta, building delta, or army delta for `stalemate_window_ticks`.
    4. `HANG`: wall-clock seconds without tick advancement >= `hang_timeout_seconds`.
    5. `CRASH`: worker process exited before normal match completion.
    """

    def __init__(
        self,
        *,
        max_ticks: int = DEFAULT_MAX_MATCH_TICKS,
        stalemate_window_ticks: int = DEFAULT_STALEMATE_WINDOW_TICKS,
        hang_timeout_seconds: float = DEFAULT_HANG_TIMEOUT_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_ticks = int(max_ticks)
        self.stalemate_window_ticks = int(stalemate_window_ticks)
        self.hang_timeout_seconds = float(hang_timeout_seconds)
        self._clock = clock

        self.state = MatchLifecycleState.INIT
        self._last_tick = -1
        self._last_tick_wall = self._clock()
        self._last_progress_tick = 0
        self._last_progress_sig: tuple[int, int, int] | None = None
        self.history: list[tuple[MatchLifecycleState, str]] = [(self.state, "initialized")]

    def transition(self, new_state: MatchLifecycleState, reason: str) -> None:
        self.state = new_state
        self.history.append((new_state, reason))

    def mark_launching(self) -> None:
        self.transition(MatchLifecycleState.LAUNCHING, "worker starting match")

    def mark_tick1_verified(self, tick: int = 1) -> None:
        self._last_tick = tick
        self._last_tick_wall = self._clock()
        self._last_progress_tick = tick
        self.transition(MatchLifecycleState.RUNNING, f"tick-{tick} resources verified")

    def mark_invalid(self, reason: str) -> LifecycleResult:
        self.transition(MatchLifecycleState.INVALID, reason)
        return LifecycleResult(
            state=MatchLifecycleState.INVALID,
            reason=reason,
            final_tick=max(0, self._last_tick),
        )

    def poll(self, sample: TickProgressSample) -> LifecycleResult | None:
        """Advance state machine by one poll. Returns `LifecycleResult` once terminal."""
        if self.state in TERMINAL_STATES:
            return LifecycleResult(self.state, self.history[-1][1], max(0, self._last_tick))

        if self.state in (
            MatchLifecycleState.INIT,
            MatchLifecycleState.LAUNCHING,
            MatchLifecycleState.TICK1_VERIFY,
        ):
            self.mark_tick1_verified(sample.tick)

        now = self._clock()

        # Condition 5: Crash (process terminated unexpectedly)
        if not sample.process_alive:
            reason = (
                f"worker exited unexpectedly (exit_code={sample.exit_code}) at tick {sample.tick}"
            )
            self.transition(MatchLifecycleState.CRASH, reason)
            return LifecycleResult(MatchLifecycleState.CRASH, reason, sample.tick)

        # Condition 1: Normal completion (<= 1 surviving team)
        unique_alive = tuple(sorted(set(sample.alive_teams)))
        if len(unique_alive) <= 1:
            winner = unique_alive[0] if len(unique_alive) == 1 else None
            reason = f"match completed at tick {sample.tick}, winning_team={winner}"
            self.transition(MatchLifecycleState.COMPLETED, reason)
            return LifecycleResult(MatchLifecycleState.COMPLETED, reason, sample.tick, winner)

        # Track tick advancement vs hang
        if sample.tick > self._last_tick:
            self._last_tick = sample.tick
            self._last_tick_wall = now
        else:
            stalled_sec = now - self._last_tick_wall
            if stalled_sec >= self.hang_timeout_seconds:
                reason = (
                    f"worker hung at tick {self._last_tick} for {stalled_sec:.1f}s "
                    f"(limit {self.hang_timeout_seconds:.1f}s)"
                )
                self.transition(MatchLifecycleState.HANG, reason)
                return LifecycleResult(MatchLifecycleState.HANG, reason, self._last_tick)

        # Condition 2: Tick cap
        if sample.tick >= self.max_ticks:
            reason = f"tick cap reached ({sample.tick} >= {self.max_ticks})"
            self.transition(MatchLifecycleState.TICK_CAP, reason)
            return LifecycleResult(MatchLifecycleState.TICK_CAP, reason, sample.tick)

        # Condition 3: Stalemate (zero observable progress over stalemate window)
        sig = (sample.total_buildings, sample.total_lord_hp, sample.total_army_units)
        if self._last_progress_sig is None or sig != self._last_progress_sig:
            self._last_progress_sig = sig
            self._last_progress_tick = sample.tick
        elif (sample.tick - self._last_progress_tick) >= self.stalemate_window_ticks:
            reason = (
                f"stalemate: no combat/building progress for "
                f"{sample.tick - self._last_progress_tick} ticks (since tick {self._last_progress_tick})"
            )
            self.transition(MatchLifecycleState.STALEMATE, reason)
            return LifecycleResult(MatchLifecycleState.STALEMATE, reason, sample.tick)

        return None


# ---------------------------------------------------------------------------
# Adaptive Tempo Governor (keeps p95(ticks_per_look) <= 25)
# ---------------------------------------------------------------------------


def percentile_p95(values: Sequence[float]) -> float:
    """Exact 95th percentile (nearest-rank) of non-empty values."""
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return ordered[idx]


class TempoGovernor:
    """Adaptively regulates game speed so `p95(ticks_per_look) <= target_p95` (default 25)."""

    def __init__(
        self,
        *,
        initial_speed: int = 240,
        min_speed: int = MIN_GAME_SPEED,
        max_speed: int = MAX_GAME_SPEED,
        target_p95: float = DEFAULT_TEMPO_TARGET_P95_TICKS,
        window_size: int = DEFAULT_TEMPO_WINDOW_SAMPLES,
    ) -> None:
        self.min_speed = int(min_speed)
        self.max_speed = int(max_speed)
        self.target_p95 = float(target_p95)
        self.current_speed = max(self.min_speed, min(self.max_speed, int(initial_speed)))
        self._samples: deque[float] = deque(maxlen=max(5, int(window_size)))
        self._adjustments = 0

    @property
    def p95_ticks_per_look(self) -> float:
        return percentile_p95(tuple(self._samples))

    @property
    def adjustments(self) -> int:
        return self._adjustments

    def observe(self, ticks_per_look: float) -> int:
        """Record one `ticks_per_look` measurement and return updated game speed."""
        self._samples.append(max(0.0, float(ticks_per_look)))
        if len(self._samples) < 5:
            return self.current_speed
        p95 = self.p95_ticks_per_look
        old_speed = self.current_speed
        if p95 > self.target_p95:
            # Proportionally throttle down when exceeding p95 <= 25 budget
            overshoot = p95 / max(1.0, self.target_p95)
            step = max(SPEED_STEP_DOWN, int(round(SPEED_STEP_DOWN * overshoot)))
            self.current_speed = max(self.min_speed, self.current_speed - step)
        elif p95 < self.target_p95 * 0.60 and self.current_speed < self.max_speed:
            self.current_speed = min(self.max_speed, self.current_speed + SPEED_STEP_UP)
        if self.current_speed != old_speed:
            self._adjustments += 1
        return self.current_speed


# ---------------------------------------------------------------------------
# Windows Kill-on-Close Job Object Helper
# ---------------------------------------------------------------------------


class WindowsJobObject:
    """Windows Kill-on-Close Job Object ensuring child processes never orphan on exit.

    Safe context manager: on non-Windows platforms or when `dry_run=True`, acts as a
    clean deterministic mock tracking assigned PIDs without calling kernel32.
    """

    def __init__(self, *, name: str | None = None, dry_run: bool = False) -> None:
        self.name = name
        self.dry_run = dry_run or (sys.platform != "win32")
        self._handle: int | None = None
        self.assigned_pids: list[int] = []
        self.closed = False

    def create(self) -> None:
        if self.dry_run:
            self._handle = 1
            return
        import ctypes
        from ctypes import wintypes

        class _IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class _BASIC_LIMIT(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class _EXTENDED_LIMIT(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _BASIC_LIMIT),
                ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        handle = kernel32.CreateJobObjectW(None, self.name)
        if not handle:
            raise OSError("CreateJobObjectW failed")

        info = _EXTENDED_LIMIT()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = kernel32.SetInformationJobObject(
            handle,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok:
            kernel32.CloseHandle(handle)
            raise OSError("SetInformationJobObject(KILL_ON_JOB_CLOSE) failed")
        self._handle = int(handle)

    def assign_pid(self, pid: int) -> None:
        if self._handle is None:
            self.create()
        if self.dry_run:
            self.assigned_pids.append(int(pid))
            return
        import ctypes
        from ctypes import wintypes

        process_set_quota = 0x0100
        process_terminate = 0x0001
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = wintypes.HANDLE
        proc_handle = kernel32.OpenProcess(process_set_quota | process_terminate, False, int(pid))
        if not proc_handle:
            raise OSError(f"OpenProcess({pid}) failed")
        try:
            if not kernel32.AssignProcessToJobObject(wintypes.HANDLE(self._handle), proc_handle):
                raise OSError(f"AssignProcessToJobObject({pid}) failed")
            self.assigned_pids.append(int(pid))
        finally:
            kernel32.CloseHandle(proc_handle)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        if not self.dry_run and self._handle is not None:
            import ctypes
            from ctypes import wintypes

            ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(self._handle))
        self._handle = None

    def __enter__(self) -> WindowsJobObject:
        self.create()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Zero-Restart `cmd.startGold` Match Loop & Tick-1 Gold/Goods Assertion
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tick1AssertionResult:
    ok: bool
    tick: int
    errors: tuple[str, ...]
    observed_gold: Mapping[int, int] = field(default_factory=dict)
    provenance: str | None = None
    simulated: bool = False
    synthetic: bool = False
    map_name: str | None = None
    seed: int | None = None
    ausgleich: int | None = None
    freeze_learning: bool | None = None
    verified: bool = True
    match_id: str | None = None
    match_uid: str | None = None
    attempt_uid: str | None = None
    observed_teams: Mapping[int, int] = field(default_factory=dict)
    observed_ai_types: Mapping[int, int] = field(default_factory=dict)
    observed_corners: Mapping[int, int] = field(default_factory=dict)
    observed_human_entries: Mapping[int, int] = field(default_factory=dict)
    snapshot_digest: str | None = None
    observation_snapshot_digest: str | None = None
    observed_startliste: tuple[int, ...] | None = None


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_explicitly_unverified_mapping(payload: Mapping[str, Any]) -> bool:
    """True when `unverified` is truthy OR `verified` is present with any non-True value."""
    if _is_truthy_flag(payload.get("unverified")):
        return True
    return "verified" in payload and payload["verified"] is not True


def _is_explicitly_unverified_obj(obj: Any) -> bool:
    """True when `obj.unverified` is truthy OR `obj.verified` is present with any non-True value."""
    if _is_truthy_flag(getattr(obj, "unverified", False)):
        return True
    return hasattr(obj, "verified") and obj.verified is not True


def _canonicalize_for_digest(value: Any) -> Any:
    """Recursively normalize arbitrary artifact structures into deterministic JSON primitives."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else f"__nonfinite_float__:{value!r}"
    if isinstance(value, Mapping):
        return {
            str(k): _canonicalize_for_digest(v)
            for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))
        }
    if isinstance(value, (list, tuple)):
        return [_canonicalize_for_digest(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [_canonicalize_for_digest(v) for v in value]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")))
    return repr(value)


_OBSERVATION_WRAPPER_KEYS: frozenset[str] = frozenset({"match_id", "match_uid", "attempt_uid"})
_OBSERVATION_TELEMETRY_KEYS: frozenset[str] = frozenset(
    {
        "cost",
        "seats_kept",
        "wall_time",
        "wall_time_s",
        "wall_seconds",
        "elapsed_s",
        "look_ms",
        "timestamp",
        "written_at",
        "mtime",
        "pid",
        "p50_ticks_per_look",
        "p95_ticks_per_look",
        "max_look_s",
        "tempo_adjustments",
        "final_tempo",
        "look_samples",
    }
)


def _strip_match_wrapper_keys(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Copy a snapshot mapping excluding outer `match_id` / `match_uid` routing labels."""
    return {str(k): v for k, v in payload.items() if str(k) not in ("match_id", "match_uid")}


def _strip_routing_wrapper_keys(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Copy a snapshot mapping excluding outer `match_id` / `match_uid` / `attempt_uid` routing labels."""
    return {str(k): v for k, v in payload.items() if str(k) not in _OBSERVATION_WRAPPER_KEYS}


def _strip_observation_telemetry(value: Any) -> Any:
    """Recursively strip non-gameplay timing/measurement telemetry keys from observation structures."""
    if isinstance(value, Mapping):
        return {
            str(k): _strip_observation_telemetry(v)
            for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))
            if str(k) not in _OBSERVATION_TELEMETRY_KEYS
        }
    if isinstance(value, (list, tuple)):
        return [_strip_observation_telemetry(v) for v in value]
    return value


def _canonicalize_players_for_digest(raw_players: Any) -> Any:
    """Normalize `players` (list of dicts or slot-keyed dict) into a slot-sorted, telemetry-free list."""
    if isinstance(raw_players, (list, tuple)):
        cleaned = [_strip_observation_telemetry(row) for row in raw_players]
        if all(isinstance(row, Mapping) for row in cleaned):

            def _row_sort_key(row: Mapping[str, Any]) -> tuple[int, int, str]:
                raw_slot = row.get("slot")
                canon = json.dumps(
                    _canonicalize_for_digest(row), sort_keys=True, separators=(",", ":")
                )
                if _is_strict_int(raw_slot):
                    return (0, int(raw_slot), canon)
                return (1, 0, canon)

            return sorted(cleaned, key=_row_sort_key)
        return cleaned
    if isinstance(raw_players, Mapping):
        entries: list[tuple[int, dict[str, Any]]] = []
        all_slot_mappings = True
        for k, v in raw_players.items():
            if isinstance(k, bool) or not isinstance(v, Mapping):
                all_slot_mappings = False
                break
            try:
                slot_int = int(k)
            except (TypeError, ValueError):
                all_slot_mappings = False
                break
            cleaned_row = _strip_observation_telemetry(v)
            if "slot" not in cleaned_row:
                cleaned_row = {"slot": slot_int, **cleaned_row}
            entries.append((slot_int, cleaned_row))
        if all_slot_mappings:
            entries.sort(
                key=lambda pair: (
                    pair[0],
                    json.dumps(
                        _canonicalize_for_digest(pair[1]), sort_keys=True, separators=(",", ":")
                    ),
                )
            )
            return [row for _slot, row in entries]
        return _strip_observation_telemetry(raw_players)
    return _strip_observation_telemetry(raw_players)


def _canonical_observation_for_digest(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Build a slot-normalized, telemetry-free canonical gameplay observation for replay digesting."""
    excluded = _OBSERVATION_WRAPPER_KEYS | _OBSERVATION_TELEMETRY_KEYS
    out: dict[str, Any] = {}
    for k, v in payload.items():
        ks = str(k)
        if ks in excluded:
            continue
        if ks == "players":
            out[ks] = _canonicalize_players_for_digest(v)
        else:
            out[ks] = _strip_observation_telemetry(v)
    return out


def _compute_sha256_digest(obj: Any) -> str:
    encoded = json.dumps(
        _canonicalize_for_digest(obj),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _compute_live_artifact_digest(
    tick1_result: Any,
    terminal_eye: Mapping[str, Any],
    elimination_ticks: Mapping[int, int] | None,
) -> str:
    """Deterministic content digest over raw Tick-1 + terminal artifacts (independent of `spec`)."""
    t1_payload: dict[str, Any] = {
        "tick": getattr(tick1_result, "tick", None),
        "observed_gold": getattr(tick1_result, "observed_gold", None),
        "map_name": getattr(tick1_result, "map_name", None),
        "seed": getattr(tick1_result, "seed", None),
        "ausgleich": getattr(tick1_result, "ausgleich", None),
        "freeze_learning": getattr(tick1_result, "freeze_learning", None),
        "observed_teams": getattr(tick1_result, "observed_teams", None) or None,
        "observed_ai_types": getattr(tick1_result, "observed_ai_types", None) or None,
        "observed_corners": getattr(tick1_result, "observed_corners", None) or None,
        "attempt_uid": getattr(tick1_result, "attempt_uid", None),
        "snapshot_digest": getattr(tick1_result, "snapshot_digest", None),
    }
    return _compute_sha256_digest(
        {
            "tick1": t1_payload,
            "terminal_eye": _strip_match_wrapper_keys(terminal_eye),
            "elimination_ticks": elimination_ticks,
        }
    )


def _compute_live_observation_digest(
    tick1_result: Any,
    terminal_eye: Mapping[str, Any],
) -> str:
    """Deterministic content digest over slot-normalized, telemetry-free gameplay observations ONLY.

    Excludes `elimination_ticks`, outer routing labels (`match_id`, `match_uid`, `attempt_uid`),
    and pure measurement/bridge telemetry (`cost`, `seats_kept`, `wall_time`, `timestamp`, etc.),
    and canonically sorts `players` by `slot` so replaying identical gameplay observations with
    reordered `players`, mutated `cost.last`, relabeled routing IDs, or different `elimination_ticks`
    produces an identical `observation_digest`.
    """
    t1_obs_digest = getattr(tick1_result, "observation_snapshot_digest", None)
    if t1_obs_digest is None and getattr(tick1_result, "attempt_uid", None) is None:
        t1_obs_digest = getattr(tick1_result, "snapshot_digest", None)
    t1_payload: dict[str, Any] = {
        "tick": getattr(tick1_result, "tick", None),
        "observed_gold": getattr(tick1_result, "observed_gold", None),
        "map_name": getattr(tick1_result, "map_name", None),
        "seed": getattr(tick1_result, "seed", None),
        "ausgleich": getattr(tick1_result, "ausgleich", None),
        "freeze_learning": getattr(tick1_result, "freeze_learning", None),
        "observed_teams": getattr(tick1_result, "observed_teams", None) or None,
        "observed_ai_types": getattr(tick1_result, "observed_ai_types", None) or None,
        "observed_corners": getattr(tick1_result, "observed_corners", None) or None,
        "observation_snapshot_digest": t1_obs_digest,
    }
    return _compute_sha256_digest(
        {
            "tick1": t1_payload,
            "terminal_eye": _canonical_observation_for_digest(terminal_eye),
        }
    )


def _allowed_ai_ids_for_seat(seat: Any) -> frozenset[int] | None:
    """Return allowed `current_ai` IDs (`0..16`) for a scheduled seat, or `None` if unknown custom agent."""
    explicit = getattr(seat, "ai_id", None)
    if _is_strict_int(explicit):
        return frozenset({int(explicit)})
    key = str(getattr(seat, "agent_id", "")).strip().lower()
    if not key:
        return None
    if key.isdigit():
        num = int(key)
        if 0 <= num <= 16:
            return frozenset({num})
        return None
    candidates = [key]
    for suffix in ("-vanilla", "_vanilla", "-ascension", "_ascension"):
        if key.endswith(suffix):
            candidates.append(key[: -len(suffix)])
    for stem in candidates:
        if stem in SHC_AI_CHARACTER_IDS:
            return frozenset({SHC_AI_CHARACTER_IDS[stem]})
        if stem in PERSONALITY_AI_CHARACTER_IDS:
            return frozenset({0, PERSONALITY_AI_CHARACTER_IDS[stem]})
    return None


def _extract_provenance_flags(payload: Mapping[str, Any]) -> tuple[str | None, bool, bool, bool]:
    """Return `(normalized_provenance, is_simulated, is_synthetic, malformed)` from a snapshot."""
    raw_prov = payload.get("provenance")
    malformed = False
    prov_norm: str | None = None
    if raw_prov is not None:
        if not isinstance(raw_prov, str) or not raw_prov.strip():
            malformed = True
        else:
            prov_norm = raw_prov.strip().lower()
    is_sim = _is_truthy_flag(payload.get("simulated")) or prov_norm == "simulated"
    is_syn = _is_truthy_flag(payload.get("synthetic")) or prov_norm == "synthetic"
    return prov_norm, is_sim, is_syn, malformed


def normalize_eye_game_over(raw: Any) -> bool | None:
    """Normalize Stronghold Crusader `eye.lua` `game_over` field (`0`/`1` int or strict bool).

    Returns `True` for finished (`True` or integer `1`), `False` for in-progress (`False` or
    integer `0`), and `None` for any invalid/non-boolean representation (e.g. strings, floats, 2).
    """
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int) and raw in (0, 1):
        return raw == 1
    return None


def seed_matches_spec(observed_seed: Any, spec_seed: int) -> bool:
    """Correlate an observed `eye.lua` seed with a scheduled `MatchSpec.seed`.

    Accepts either direct `int(spec_seed)` or the deterministic `derive_logik_saat(spec_seed)['partie']`
    value written to `0x01A279C4` by `bridge/villagestudio/logik.lua:4557`.
    """
    if not _is_strict_int(observed_seed):
        return False
    want_raw = int(spec_seed)
    want_saat = int(derive_logik_saat(want_raw)["partie"])
    return int(observed_seed) in (want_raw, want_saat)


def _has_live_eye_envelope(payload: Mapping[str, Any]) -> bool:
    """True when `payload` carries the genuine `ai/eye/eye.lua` snapshot envelope (`cost`, `view`, `seats_kept`)
    and has NO simulated, synthetic, malformed, unverified, or non-live provenance markers."""
    prov_norm, is_sim, is_syn, malformed = _extract_provenance_flags(payload)
    if is_sim or is_syn or malformed:
        return False
    if prov_norm is not None and prov_norm != "live":
        return False
    if _is_explicitly_unverified_mapping(payload):
        return False
    cost = payload.get("cost")
    return (
        isinstance(cost, Mapping)
        and _is_strict_int(cost.get("n"))
        and int(cost["n"]) >= 0
        and _is_strict_int(payload.get("view"))
        and int(payload["view"]) > 0
        and _is_strict_int(payload.get("seats_kept"))
        and int(payload["seats_kept"]) >= 0
    )


def derive_logik_saat(seed: int) -> dict[str, int]:
    """Deterministically map an integer match seed to the 6-field `cmd.saat` table
    consumed by `bridge/villagestudio/logik.lua:3630` (`karte`, `partie`, `wert1`,
    `wert2`, `zaehler1`, `zaehler2`)."""
    digest = hashlib.sha256(f"shc-logik-saat:{int(seed)}".encode()).digest()
    return {
        "karte": int.from_bytes(digest[0:4], "little") & 0x7FFFFFFF,
        "partie": int.from_bytes(digest[4:8], "little") & 0x7FFFFFFF,
        "wert1": int.from_bytes(digest[8:10], "little") & 0x7FFF,
        "wert2": int.from_bytes(digest[10:12], "little") & 0x7FFF,
        "zaehler1": 0,
        "zaehler2": 0,
    }


def _strip_map_suffix(name: str) -> str:
    """Strip trailing `.map` so `LaunchSkirmishGame` (0x0044134A) does not append `.map` twice."""
    cleaned = str(name).strip()
    if cleaned.lower().endswith(".map"):
        cleaned = cleaned[:-4]
    return cleaned


def _normalize_map_name(name: str) -> str:
    return _strip_map_suffix(name).lower()


def _extract_pending_start_goods(
    player_row: Mapping[str, Any],
) -> tuple[dict[str, int], list[str]]:
    """Strictly validate `pending_start_{wood,stone,bread,gold}` (non-negative strict ints only)."""
    pending: dict[str, int] = {}
    errs: list[str] = []
    for field_name, _idx, canon_name in _PENDING_START_GOODS_SPECS:
        if field_name in player_row:
            raw = player_row[field_name]
            if not _is_strict_int(raw) or int(raw) < 0:
                errs.append(f"invalid {field_name}={raw!r}")
                continue
            pending[canon_name] = int(raw)
        else:
            pending[canon_name] = 0
    return pending, errs


def _extract_slot_gold(player_row: Mapping[str, Any]) -> tuple[int | None, str | None]:
    """Strictly extract integer gold (rejecting bools, floats, strings, and malformed structures).

    On live Stronghold Crusader 1.41 (OpenSHC `UpdateKeepStoneKeep.cpp`, 0x004179B0), starting
    gold is dripped from `PlayerData.startResources[15]` (`pending_start_gold`) into
    `currentResources[15]` (`goods[14]`) every 4th tick in 100/10/1 chunks. When `eye.lua`
    reports `pending_start_gold`, total starting gold equals `current_gold + pending_start_gold`.
    """
    pending = 0
    if "pending_start_gold" in player_row:
        raw_pending = player_row["pending_start_gold"]
        if not _is_strict_int(raw_pending) or int(raw_pending) < 0:
            return None, f"invalid pending_start_gold={raw_pending!r}"
        pending = int(raw_pending)

    if "gold" in player_row and player_row["gold"] is not None:
        raw = player_row["gold"]
        if not _is_strict_int(raw):
            return None, f"non-integer gold={raw!r}"
        return int(raw) + pending, None
    raw_goods = player_row.get("goods")
    if isinstance(raw_goods, (list, tuple)) and len(raw_goods) > EYE_GOLD_GOODS_INDEX:
        raw = raw_goods[EYE_GOLD_GOODS_INDEX]
        if not _is_strict_int(raw):
            return None, f"non-integer goods[gold]={raw!r}"
        return int(raw) + pending, None
    return None, "missing gold"


def _normalize_slot_goods(
    player_row: Mapping[str, Any],
) -> tuple[dict[str, int] | None, dict[str, int] | None, str | None]:
    """Normalize `goods` and fold `pending_start_{wood,stone,bread,gold}` into effective amounts.

    Returns `(effective_goods_map, effective_core_goods, error)`.
    `effective_core_goods` reports effective starting `wood`, `stone`, and `bread` combining
    `goods` with `pending_start_*` (`PlayerData.startResources`).
    """
    pending, pending_errs = _extract_pending_start_goods(player_row)
    if pending_errs:
        return None, None, "; ".join(pending_errs)

    if "goods" not in player_row or player_row["goods"] is None:
        core = {
            "wood": pending["wood"],
            "stone": pending["stone"],
            "bread": pending["bread"],
        }
        return None, core, None

    raw_goods = player_row["goods"]
    if isinstance(raw_goods, Mapping):
        out: dict[str, int] = {}
        for k, v in sorted(raw_goods.items(), key=lambda kv: str(kv[0])):
            if not _is_strict_int(v):
                return None, None, f"non-integer goods[{k!r}]={v!r}"
            out[str(k)] = int(v)
        for _field_name, idx, canon_name in _PENDING_START_GOODS_SPECS:
            p_val = pending[canon_name]
            idx_key = str(idx)
            if canon_name == "gold":
                if canon_name in out:
                    out[canon_name] += p_val
                elif idx_key in out:
                    out[idx_key] += p_val
            elif p_val > 0 or canon_name in out or idx_key in out:
                if canon_name in out:
                    out[canon_name] += p_val
                elif idx_key in out:
                    out[idx_key] += p_val
                else:
                    out[canon_name] = p_val
        core = {
            "wood": out.get("wood", out.get(str(EYE_WOOD_GOODS_INDEX), pending["wood"])),
            "stone": out.get("stone", out.get(str(EYE_STONE_GOODS_INDEX), pending["stone"])),
            "bread": out.get("bread", out.get(str(EYE_BREAD_GOODS_INDEX), pending["bread"])),
        }
        return out, core, None

    if isinstance(raw_goods, (list, tuple)):
        out = {}
        for i, v in enumerate(raw_goods):
            if not _is_strict_int(v):
                return None, None, f"non-integer goods[{i}]={v!r}"
            out[str(i)] = int(v)
        for _field_name, idx, canon_name in _PENDING_START_GOODS_SPECS:
            p_val = pending[canon_name]
            idx_key = str(idx)
            if idx_key in out:
                out[idx_key] += p_val
            elif p_val > 0:
                out[idx_key] = p_val
        core = {
            "wood": out.get(str(EYE_WOOD_GOODS_INDEX), pending["wood"]),
            "stone": out.get(str(EYE_STONE_GOODS_INDEX), pending["stone"]),
            "bread": out.get(str(EYE_BREAD_GOODS_INDEX), pending["bread"]),
        }
        return out, core, None

    return None, None, f"malformed goods container: {type(raw_goods).__name__}"


def _validate_unscheduled_player_row(extra_slot: int, extra_row: Mapping[str, Any]) -> str | None:
    """Validate an unscheduled player row against OpenSHC active-participant rules.

    OpenSHC `checkSkirmishGameDefeat.cpp:71,114-125`:
    Active participation is `(human_entry != -1) || (current_ai != 0)`, in addition to
    `alive != 0 || winning_team != 0 || lord_killed_by != 0`. Returns an error string if
    any flag is malformed or indicates an active participant, or `None` if cleanly idle
    (e.g. unused selbstspiel slot `human_entry=-1, current_ai=0, alive=0, winning_team=0, lord_killed_by=0`).
    """
    raw_extra_alive = extra_row.get("alive", 0)
    if raw_extra_alive is None:
        extra_alive = 0
    elif isinstance(raw_extra_alive, bool):
        extra_alive = 1 if raw_extra_alive else 0
    elif _is_strict_int(raw_extra_alive) and int(raw_extra_alive) in (0, 1):
        extra_alive = int(raw_extra_alive)
    else:
        return f"invalid_unscheduled_alive_slot_{extra_slot}:{raw_extra_alive!r}"

    raw_extra_wt = extra_row.get("winning_team", 0)
    if raw_extra_wt is None:
        extra_wt = 0
    elif isinstance(raw_extra_wt, bool):
        extra_wt = 1 if raw_extra_wt else 0
    elif _is_strict_int(raw_extra_wt) and int(raw_extra_wt) in (0, 1):
        extra_wt = int(raw_extra_wt)
    else:
        return f"invalid_unscheduled_winning_team_slot_{extra_slot}:{raw_extra_wt!r}"

    raw_extra_lk = extra_row.get("lord_killed_by", 0)
    if raw_extra_lk is None:
        extra_lk = 0
    elif _is_strict_int(raw_extra_lk) and int(raw_extra_lk) >= 0:
        extra_lk = int(raw_extra_lk)
    else:
        return f"invalid_unscheduled_lord_killed_by_slot_{extra_slot}:{raw_extra_lk!r}"

    raw_extra_he = extra_row.get("human_entry")
    if raw_extra_he is None:
        extra_he = -1
    elif _is_strict_int(raw_extra_he):
        extra_he = int(raw_extra_he)
    else:
        return f"invalid_unscheduled_human_entry_slot_{extra_slot}:{raw_extra_he!r}"

    raw_extra_ai = extra_row.get("current_ai")
    if raw_extra_ai is None:
        extra_ai = 0
    elif _is_strict_int(raw_extra_ai):
        extra_ai = int(raw_extra_ai)
    else:
        return f"invalid_unscheduled_current_ai_slot_{extra_slot}:{raw_extra_ai!r}"

    if extra_alive != 0 or extra_wt != 0 or extra_lk != 0 or extra_he != -1 or extra_ai != 0:
        return (
            f"unexpected_active_unscheduled_slot_{extra_slot}:"
            f"alive={extra_alive},winning_team={extra_wt},"
            f"lord_killed_by={extra_lk},human_entry={extra_he},current_ai={extra_ai}"
        )
    return None


def _resolve_slot_expectations(
    raw: Mapping[int, Any] | Sequence[Any] | None,
    slots: Sequence[int],
    label: str,
    errors: list[str],
) -> dict[int, Any] | None:
    if raw is None:
        return None
    if isinstance(raw, Mapping):
        return {int(k): v for k, v in raw.items()}
    seq = list(raw)
    if len(seq) != len(slots):
        errors.append(f"{label} length ({len(seq)}) != active_slots length ({len(slots)})")
        return {slot: seq[idx] for idx, slot in enumerate(slots) if idx < len(seq)}
    return dict(zip(slots, seq, strict=True))


def _extract_observed_spawn_geometry(
    tick1_snapshot: Mapping[str, Any],
    slots: Sequence[int],
    by_slot: Mapping[int, Mapping[str, Any]],
    errors: list[str],
    *,
    active_slots_explicit: bool,
) -> tuple[dict[int, int], tuple[int, ...] | None]:
    """Parse and cross-check independent spawn geometry from `startliste`, `spawn_corners`,
    per-player `corner`, and top-level `corners` (OpenSHC `playerPositionsArray` 0x01A275D0).

    Returns `(observed_corners_0based_by_slot, normalized_startliste_or_None)`.
    Rejects duplicate corners, duplicate seats in `startliste`, malformed values, partial
    corner coverage, and cross-representation conflicts."""
    active_set = {int(s) for s in slots}
    sl_corners: dict[int, int] | None = None
    norm_startliste: tuple[int, ...] | None = None

    # 1. Raw 8-byte `startliste` (corner_0b -> slot - 1, or 246 unassigned)
    if "startliste" in tick1_snapshot and tick1_snapshot["startliste"] is not None:
        raw_sl = tick1_snapshot["startliste"]
        if not isinstance(raw_sl, (list, tuple)) or len(raw_sl) != 8:
            errors.append(f"Tick-1 startliste must be an 8-element list, got {raw_sl!r}")
        else:
            parsed_sl: list[int] = []
            sl_map: dict[int, int] = {}
            sl_bad = False
            for c_idx, raw_v in enumerate(raw_sl):
                if not _is_strict_int(raw_v):
                    errors.append(f"Tick-1 startliste[{c_idx}] invalid: {raw_v!r}")
                    sl_bad = True
                    continue
                v = int(raw_v)
                if v == -10:
                    v = 246
                if v != 246 and not (0 <= v <= 7):
                    errors.append(f"Tick-1 startliste[{c_idx}] out of bounds: {raw_v!r}")
                    sl_bad = True
                    continue
                parsed_sl.append(v)
                if v != 246:
                    seat_id = v + 1
                    if seat_id in sl_map:
                        errors.append(
                            f"Tick-1 startliste duplicate assignment for seat {seat_id}: "
                            f"corners {sl_map[seat_id]} and {c_idx}"
                        )
                        sl_bad = True
                    else:
                        sl_map[seat_id] = c_idx
            if not sl_bad:
                norm_startliste = tuple(parsed_sl)
                if active_slots_explicit:
                    extra_sl_seats = sorted(set(sl_map) - active_set)
                    if extra_sl_seats:
                        errors.append(
                            f"Tick-1 startliste contains unscheduled seat(s): {extra_sl_seats}"
                        )
                sl_corners = sl_map

    # 2. Inverted 8-element `spawn_corners` (seat 1..8 -> 1-based corner 1..8, 0 unassigned)
    sc_corners: dict[int, int] | None = None
    if "spawn_corners" in tick1_snapshot and tick1_snapshot["spawn_corners"] is not None:
        raw_sc = tick1_snapshot["spawn_corners"]
        if not isinstance(raw_sc, (list, tuple)) or len(raw_sc) != 8:
            errors.append(f"Tick-1 spawn_corners must be an 8-element list, got {raw_sc!r}")
        else:
            sc_map: dict[int, int] = {}
            seen_c: dict[int, int] = {}
            sc_bad = False
            for idx, raw_c in enumerate(raw_sc):
                seat_id = idx + 1
                if not _is_strict_int(raw_c) or not (0 <= int(raw_c) <= 8):
                    errors.append(f"Tick-1 spawn_corners[{idx}] invalid: {raw_c!r}")
                    sc_bad = True
                    continue
                c_1b = int(raw_c)
                if c_1b > 0:
                    c_0b = c_1b - 1
                    if c_0b in seen_c:
                        errors.append(
                            f"Tick-1 spawn_corners duplicate corner {c_1b} for seats "
                            f"{seen_c[c_0b]} and {seat_id}"
                        )
                        sc_bad = True
                    else:
                        seen_c[c_0b] = seat_id
                        sc_map[seat_id] = c_0b
            if not sc_bad:
                if active_slots_explicit:
                    extra_sc_seats = sorted(set(sc_map) - active_set)
                    if extra_sc_seats:
                        errors.append(
                            f"Tick-1 spawn_corners contains unscheduled seat(s): {extra_sc_seats}"
                        )
                sc_corners = sc_map

    # 3. Top-level `corners` mapping and per-player `corner` fields — parsed & validated SEPARATELY
    # so valid per-player corners can NEVER mask contradictory top-level corners (or vice versa),
    # and empty `{}` / unscheduled-only `{8: 3}` mappings always fail closed!
    raw_top_corners = tick1_snapshot.get("corners")
    top_corners: dict[int, int] | None = None
    if raw_top_corners is not None:
        if not isinstance(raw_top_corners, Mapping):
            errors.append(f"Tick-1 corners must be a mapping, got {raw_top_corners!r}")
        else:
            parsed_top: dict[int, int] = {}
            seen_top_keys: set[int] = set()
            top_bad = False
            if not raw_top_corners:
                errors.append("Tick-1 corners mapping is empty")
                top_bad = True
            for ck, cv in raw_top_corners.items():
                if isinstance(ck, bool) or not isinstance(ck, (int, str)):
                    errors.append(f"Tick-1 corners entry ({ck!r}: {cv!r}) invalid")
                    top_bad = True
                    continue
                try:
                    seat_k = int(str(ck).strip())
                except (TypeError, ValueError):
                    errors.append(f"Tick-1 corners key invalid: {ck!r}")
                    top_bad = True
                    continue
                if seat_k in seen_top_keys:
                    errors.append(
                        f"Tick-1 corners duplicate seat key for seat {seat_k}: ({ck!r}: {cv!r})"
                    )
                    top_bad = True
                    continue
                seen_top_keys.add(seat_k)
                if not _is_strict_int(cv):
                    errors.append(f"Tick-1 corners entry ({ck!r}: {cv!r}) invalid")
                    top_bad = True
                    continue
                c_val = int(cv)
                if not (0 <= c_val <= 7):
                    errors.append(f"Seat {seat_k} Tick-1 invalid corner={c_val!r}")
                    top_bad = True
                    continue
                parsed_top[seat_k] = c_val
            if active_slots_explicit:
                extra_top_seats = sorted(set(parsed_top) - active_set)
                if extra_top_seats:
                    errors.append(f"Tick-1 corners contains unscheduled seat(s): {extra_top_seats}")
                    top_bad = True
            missing_top_seats = [s for s in slots if s not in parsed_top]
            if parsed_top and missing_top_seats:
                errors.append(
                    f"Tick-1 partial top-level corners missing seats: {missing_top_seats}"
                )
                top_bad = True
            if len(parsed_top) >= 2 and len(set(parsed_top.values())) != len(parsed_top):
                errors.append(f"Tick-1 duplicate observed corners in top-level map: {parsed_top}")
                top_bad = True
            if not top_bad:
                top_corners = parsed_top
            elif parsed_top:
                # Keep partial/invalid entries for cross-source contradiction reporting below
                top_corners = parsed_top

    row_corners: dict[int, int] = {}
    saw_row_corner = False
    for slot in slots:
        p = by_slot.get(slot)
        if p is not None and "corner" in p and p["corner"] is not None:
            saw_row_corner = True
            if not _is_strict_int(p["corner"]) or not (0 <= int(p["corner"]) <= 7):
                errors.append(f"Seat {slot} Tick-1 invalid corner={p['corner']!r}")
            else:
                row_corners[slot] = int(p["corner"])

    if saw_row_corner and len(row_corners) != len(slots):
        missing_c = [s for s in slots if s not in row_corners]
        errors.append(f"Tick-1 partial corner geometry missing seats: {missing_c}")
    if len(row_corners) >= 2 and len(set(row_corners.values())) != len(row_corners):
        errors.append(f"Tick-1 duplicate observed corners across seats: {row_corners}")

    # Cross-check ALL present representations against each other (fail closed on ANY contradiction!)
    if sl_corners is not None and sc_corners is not None and sl_corners != sc_corners:
        errors.append(
            f"Tick-1 startliste ({sl_corners}) conflicts with spawn_corners ({sc_corners})"
        )

    if top_corners is not None and saw_row_corner:
        for s in sorted(set(slots) | set(top_corners) | set(row_corners)):
            if s in top_corners and s in row_corners and top_corners[s] != row_corners[s]:
                errors.append(
                    f"Tick-1 seat {s} contradictory corner sources: "
                    f"player_row={row_corners[s]} != corners={top_corners[s]}"
                )

    canonical_geom: dict[int, int] = {}
    if sl_corners is not None:
        canonical_geom = dict(sl_corners)
    elif sc_corners is not None:
        canonical_geom = dict(sc_corners)

    if top_corners is not None and canonical_geom:
        for s in sorted(set(slots) | set(top_corners)):
            if s in top_corners and canonical_geom.get(s) != top_corners[s]:
                errors.append(
                    f"Tick-1 seat {s} corner conflict: corners={top_corners[s]} != "
                    f"startliste/spawn_corners={canonical_geom.get(s)}"
                )

    if row_corners and canonical_geom:
        for s in slots:
            if s in row_corners and canonical_geom.get(s) != row_corners[s]:
                errors.append(
                    f"Tick-1 seat {s} corner conflict: row={row_corners[s]} != "
                    f"startliste/spawn_corners={canonical_geom.get(s)}"
                )

    observed_corners: dict[int, int] = {}
    if canonical_geom:
        observed_corners = dict(canonical_geom)
    elif top_corners is not None and all(s in top_corners for s in slots):
        observed_corners = {s: top_corners[s] for s in slots}
    elif row_corners:
        observed_corners = dict(row_corners)

    if observed_corners and len(set(observed_corners.values())) != len(observed_corners):
        errors.append(f"Tick-1 duplicate observed corners across seats: {observed_corners}")

    return observed_corners, norm_startliste


def verify_tick1_resources(
    tick1_snapshot: Mapping[str, Any],
    *,
    expected_gold: int,
    expected_goods: Mapping[str, int] | None = None,
    active_slots: Sequence[int] | None = None,
    expected_ausgleich: int = FAIR_AUSGLEICH_VALUE,
    require_frozen_learning: bool = True,
    expected_teams: Mapping[int, int] | Sequence[int] | None = None,
    expected_ai_types: Mapping[int, int | None] | Sequence[int | None] | None = None,
    expected_corners: Mapping[int, int] | Sequence[int] | None = None,
    expected_map: str | None = None,
    expected_balance_mode: str | None = None,
    expected_seed: int | None = None,
    expected_match_id: str | None = None,
    require_human_entry: bool = False,
    require_spawn_geometry: bool = False,
) -> Tick1AssertionResult:
    """Assert Tick-1 fair start: symmetric gold & goods (including `pending_start_*` wood,
    stone, bread, gold) across all active seats, strict integer `seed`, `ausgleich == 3`,
    frozen learning, and (when provided) matching teams, AI types, map, balance mode, and
    match identity."""
    errors: list[str] = []
    prov_norm, is_sim, is_syn, prov_malformed = _extract_provenance_flags(tick1_snapshot)
    if prov_malformed:
        errors.append(
            f"Tick-1 snapshot has malformed provenance: {tick1_snapshot.get('provenance')!r}"
        )
    explicitly_unverified = _is_explicitly_unverified_mapping(tick1_snapshot)
    if explicitly_unverified:
        if prov_norm is None or prov_norm == "live":
            prov_norm = "unverified"
        errors.append(
            f"Tick-1 snapshot is unverified "
            f"(verified={tick1_snapshot.get('verified')!r}, "
            f"unverified={tick1_snapshot.get('unverified')!r})"
        )
    if (
        prov_norm is None
        and not is_sim
        and not is_syn
        and not explicitly_unverified
        and _has_live_eye_envelope(tick1_snapshot)
    ):
        prov_norm = "live"

    raw_tick = tick1_snapshot.get("tick")
    if not _is_strict_int(raw_tick):
        errors.append(
            f"Expected strict integer Tick-1 tick in 1..{TICK1_MAX_TICK}, got {raw_tick!r}"
        )
        tick = -1
    else:
        tick = int(raw_tick)
        if tick < 1 or tick > TICK1_MAX_TICK:
            errors.append(
                f"Expected Tick-1 snapshot (tick in 1..{TICK1_MAX_TICK}), got tick={tick}"
            )

    obs_ausgleich: int | None = None
    if "ausgleich" not in tick1_snapshot or tick1_snapshot["ausgleich"] is None:
        errors.append(
            f"Tick-1 snapshot missing required 'ausgleich' field (expected {expected_ausgleich} == noAdvantage)"
        )
    elif not _is_strict_int(tick1_snapshot["ausgleich"]):
        errors.append(f"Tick-1 ausgleich must be strict int, got {tick1_snapshot['ausgleich']!r}")
    else:
        obs_ausgleich = int(tick1_snapshot["ausgleich"])
        if obs_ausgleich != int(expected_ausgleich):
            errors.append(
                f"Tick-1 ausgleich={obs_ausgleich} != expected {expected_ausgleich} (noAdvantage)"
            )

    obs_freeze: bool | None = None
    if "freeze_learning" in tick1_snapshot and isinstance(tick1_snapshot["freeze_learning"], bool):
        obs_freeze = tick1_snapshot["freeze_learning"]
    if require_frozen_learning:
        if "freeze_learning" not in tick1_snapshot or tick1_snapshot["freeze_learning"] is None:
            errors.append(
                "Tick-1 snapshot missing required 'freeze_learning' field (must explicitly be True)"
            )
        elif tick1_snapshot["freeze_learning"] is not True:
            errors.append(
                "Learning is NOT frozen during league evaluation (freeze_learning != True)"
            )

    obs_map_raw = tick1_snapshot.get("map")
    if obs_map_raw is None:
        obs_map_raw = tick1_snapshot.get("karte")
    obs_map = (
        str(obs_map_raw).strip() if isinstance(obs_map_raw, str) and obs_map_raw.strip() else None
    )
    if expected_map is not None:
        if obs_map is None:
            errors.append(
                f"Tick-1 snapshot missing required 'map' field (expected {expected_map!r})"
            )
        elif _normalize_map_name(obs_map) != _normalize_map_name(expected_map):
            errors.append(f"Tick-1 map={obs_map!r} != expected {expected_map!r}")

    obs_seed: int | None = None
    if "seed" not in tick1_snapshot or tick1_snapshot["seed"] is None:
        errors.append("Tick-1 snapshot missing required 'seed' field")
    elif not _is_strict_int(tick1_snapshot["seed"]):
        errors.append(f"Tick-1 seed must be strict int, got {tick1_snapshot['seed']!r}")
    else:
        obs_seed = int(tick1_snapshot["seed"])
        if expected_seed is not None:
            if not _is_strict_int(expected_seed):
                errors.append(f"Invalid expected_seed={expected_seed!r}")
            elif not seed_matches_spec(obs_seed, int(expected_seed)):
                errors.append(f"Tick-1 seed={obs_seed} != expected {expected_seed}")

    obs_match_id: str | None = None
    if "match_id" in tick1_snapshot:
        raw_mid = tick1_snapshot["match_id"]
        if not isinstance(raw_mid, str) or not raw_mid.strip():
            errors.append(f"Tick-1 match_id must be non-empty str, got {raw_mid!r}")
        else:
            obs_match_id = raw_mid.strip()

    obs_match_uid: str | None = None
    if "match_uid" in tick1_snapshot:
        raw_muid = tick1_snapshot["match_uid"]
        if not isinstance(raw_muid, str) or not raw_muid.strip():
            errors.append(f"Tick-1 match_uid must be non-empty str, got {raw_muid!r}")
        else:
            obs_match_uid = raw_muid.strip()

    obs_attempt_uid: str | None = None
    if "attempt_uid" in tick1_snapshot:
        raw_att = tick1_snapshot["attempt_uid"]
        if not isinstance(raw_att, str) or not raw_att.strip():
            errors.append(f"Tick-1 attempt_uid must be non-empty str, got {raw_att!r}")
        else:
            obs_attempt_uid = raw_att.strip()

    if obs_match_id is not None and obs_match_uid is not None and obs_match_id != obs_match_uid:
        errors.append(
            f"Tick-1 conflicting match_id={obs_match_id!r} != match_uid={obs_match_uid!r}"
        )
    if expected_match_id is not None:
        exp_mid = str(expected_match_id)
        if obs_match_id is not None and obs_match_id != exp_mid:
            errors.append(f"Tick-1 match_id={obs_match_id!r} != expected {exp_mid!r}")
        if obs_match_uid is not None and obs_match_uid != exp_mid:
            errors.append(f"Tick-1 match_uid={obs_match_uid!r} != expected {exp_mid!r}")

    if expected_balance_mode is not None:
        obs_bal = tick1_snapshot.get("balance_mode")
        if obs_bal is None or not isinstance(obs_bal, str) or not obs_bal.strip():
            errors.append(
                f"Tick-1 snapshot missing required 'balance_mode' field "
                f"(expected {expected_balance_mode!r})"
            )
        elif obs_bal.strip().lower() != str(expected_balance_mode).strip().lower():
            errors.append(f"Tick-1 balance_mode={obs_bal!r} != expected {expected_balance_mode!r}")

    players = tick1_snapshot.get("players") or {}
    by_slot: dict[int, Mapping[str, Any]] = {}
    if isinstance(players, list):
        for p in players:
            if not isinstance(p, Mapping) or not _is_strict_int(p.get("slot")):
                errors.append(f"Tick-1 player row has invalid slot: {p!r}")
                continue
            s_id = int(p["slot"])
            if s_id in by_slot:
                errors.append(f"Duplicate Tick-1 player slot: {s_id}")
                continue
            by_slot[s_id] = p
    elif isinstance(players, Mapping):
        for k, v in players.items():
            if not isinstance(v, Mapping):
                errors.append(f"Tick-1 player entry for {k!r} is not a mapping")
                continue
            try:
                if isinstance(k, bool):
                    raise ValueError("bool key")
                s_id = int(k)
            except (TypeError, ValueError):
                errors.append(f"Tick-1 player mapping has invalid slot key: {k!r}")
                continue
            if s_id in by_slot:
                errors.append(f"Duplicate Tick-1 player slot: {s_id}")
                continue
            by_slot[s_id] = v
    else:
        errors.append(f"Tick-1 players has invalid type: {type(players).__name__}")

    slots = list(active_slots) if active_slots is not None else sorted(by_slot.keys())
    if not slots:
        errors.append("Tick-1 snapshot has no active player slots")

    if active_slots is not None:
        scheduled_slot_set = {int(s) for s in slots}
        for extra_slot, extra_row in sorted(by_slot.items()):
            if extra_slot in scheduled_slot_set:
                continue
            unsched_err = _validate_unscheduled_player_row(extra_slot, extra_row)
            if unsched_err is not None:
                errors.append(f"Tick-1 {unsched_err}")

    team_map = _resolve_slot_expectations(expected_teams, slots, "expected_teams", errors)
    ai_map = _resolve_slot_expectations(expected_ai_types, slots, "expected_ai_types", errors)
    corner_map = _resolve_slot_expectations(expected_corners, slots, "expected_corners", errors)

    observed_gold: dict[int, int] = {}
    observed_goods: dict[int, dict[str, int] | None] = {}
    observed_core_goods: dict[int, dict[str, int]] = {}
    observed_teams: dict[int, int] = {}
    observed_ai_types: dict[int, int] = {}
    observed_human_entries: dict[int, int] = {}

    observed_corners, observed_startliste = _extract_observed_spawn_geometry(
        tick1_snapshot,
        slots,
        by_slot,
        errors,
        active_slots_explicit=(active_slots is not None),
    )

    if require_spawn_geometry or corner_map is not None:
        if not observed_corners:
            errors.append(
                "Tick-1 missing independent spawn geometry (startliste/spawn_corners/corners)"
            )
        else:
            for slot in slots:
                if slot not in observed_corners:
                    errors.append(f"Seat {slot} missing observed spawn corner in Tick-1 snapshot")
                elif corner_map is not None and slot in corner_map:
                    want_c = int(corner_map[slot])
                    if observed_corners[slot] != want_c:
                        errors.append(
                            f"Seat {slot} Tick-1 corner={observed_corners[slot]} != expected {want_c}"
                        )
            extra_c_slots = sorted(set(observed_corners) - {int(s) for s in slots})
            if extra_c_slots:
                errors.append(
                    f"Tick-1 unexpected spawn corners for unscheduled seats: {extra_c_slots}"
                )

    for slot in slots:
        p = by_slot.get(slot)
        if p is None:
            errors.append(f"Seat {slot} missing from Tick-1 snapshot")
            continue
        gold, gold_err = _extract_slot_gold(p)
        if gold_err is not None or gold is None:
            errors.append(f"Seat {slot} Tick-1 invalid gold: {gold_err}")
        else:
            observed_gold[slot] = gold
            if gold != int(expected_gold):
                errors.append(f"Seat {slot} Tick-1 gold={gold} != expected {expected_gold}")

        norm_goods, core_goods, goods_err = _normalize_slot_goods(p)
        if goods_err is not None:
            errors.append(f"Seat {slot} Tick-1 invalid goods: {goods_err}")
        observed_goods[slot] = norm_goods
        if core_goods is not None:
            observed_core_goods[slot] = core_goods
        if expected_goods:
            p_goods = norm_goods or {}
            for ware, want in expected_goods.items():
                got = p_goods.get(str(ware))
                if got is None or got != int(want):
                    errors.append(f"Seat {slot} Tick-1 good '{ware}'={got} != expected {want}")

        if "team" in p and _is_strict_int(p["team"]):
            observed_teams[slot] = int(p["team"])
        if team_map is not None and slot in team_map:
            want_team = int(team_map[slot])
            if "team" not in p or not _is_strict_int(p["team"]):
                errors.append(f"Seat {slot} missing/invalid 'team' field (expected {want_team})")
            elif int(p["team"]) != want_team:
                errors.append(f"Seat {slot} Tick-1 team={p['team']} != expected {want_team}")

        if "current_ai" in p and _is_strict_int(p["current_ai"]):
            observed_ai_types[slot] = int(p["current_ai"])
        if "human_entry" in p:
            raw_he = p["human_entry"]
            if not _is_strict_int(raw_he):
                errors.append(f"Seat {slot} Tick-1 invalid human_entry={raw_he!r}")
            else:
                observed_human_entries[slot] = int(raw_he)
                if int(raw_he) == -1:
                    errors.append(f"Seat {slot} Tick-1 controlled by native AI (human_entry=-1)")
        elif require_human_entry:
            errors.append(f"Seat {slot} Tick-1 missing required human_entry")
        if ai_map is not None and slot in ai_map and ai_map[slot] is not None:
            want_ai = int(ai_map[slot])
            if "current_ai" not in p or not _is_strict_int(p["current_ai"]):
                errors.append(
                    f"Seat {slot} missing/invalid 'current_ai' field (expected {want_ai})"
                )
            elif int(p["current_ai"]) != want_ai:
                errors.append(
                    f"Seat {slot} Tick-1 current_ai={p['current_ai']} != expected {want_ai}"
                )

    # Symmetry invariant: ALL active seats MUST have identical starting gold, identical effective
    # wood/stone/bread (combining current goods + pending_start_*), and identical starting goods
    # EVEN WHEN `expected_goods` is omitted.
    if len(observed_gold) >= 2:
        gold_values = set(observed_gold.values())
        if len(gold_values) > 1:
            errors.append(f"Asymmetric Tick-1 starting gold across active seats: {observed_gold}")

    if len(observed_core_goods) >= 2:
        core_slots = sorted(observed_core_goods)
        ref_core_slot = core_slots[0]
        ref_core = observed_core_goods[ref_core_slot]
        for other_slot in core_slots[1:]:
            other_core = observed_core_goods[other_slot]
            for res_name in ("wood", "stone", "bread"):
                if other_core[res_name] != ref_core[res_name]:
                    errors.append(
                        f"Asymmetric Tick-1 effective starting {res_name}: "
                        f"seat {other_slot} ({other_core[res_name]}) != "
                        f"seat {ref_core_slot} ({ref_core[res_name]})"
                    )

    if len(observed_goods) >= 2:
        present_slots = [s for s, g in observed_goods.items() if g is not None]
        if not present_slots:
            errors.append(
                f"Missing Tick-1 starting goods across all active seats: {sorted(observed_goods)}"
            )
        elif len(present_slots) != len(observed_goods):
            missing_goods_slots = [s for s, g in observed_goods.items() if g is None]
            errors.append(
                f"Asymmetric Tick-1 starting goods: missing goods on seats {missing_goods_slots}"
            )
        else:
            ref_slot = present_slots[0]
            ref_goods = observed_goods[ref_slot]
            for other_slot in present_slots[1:]:
                if observed_goods[other_slot] != ref_goods:
                    errors.append(
                        f"Asymmetric Tick-1 starting goods: seat {other_slot} "
                        f"({observed_goods[other_slot]}) != seat {ref_slot} ({ref_goods})"
                    )

    snapshot_digest = _compute_sha256_digest(_strip_match_wrapper_keys(tick1_snapshot))
    observation_snapshot_digest = _compute_sha256_digest(
        _canonical_observation_for_digest(tick1_snapshot)
    )

    return Tick1AssertionResult(
        ok=not errors,
        tick=tick,
        errors=tuple(errors),
        observed_gold=observed_gold,
        provenance=prov_norm,
        simulated=is_sim,
        synthetic=is_syn,
        map_name=obs_map,
        seed=obs_seed,
        ausgleich=obs_ausgleich,
        freeze_learning=obs_freeze,
        verified=not explicitly_unverified,
        match_id=obs_match_id,
        match_uid=obs_match_uid,
        attempt_uid=obs_attempt_uid,
        observed_teams=observed_teams,
        observed_ai_types=observed_ai_types,
        observed_corners=observed_corners,
        observed_human_entries=observed_human_entries,
        snapshot_digest=snapshot_digest,
        observation_snapshot_digest=observation_snapshot_digest,
        observed_startliste=observed_startliste,
    )


class ZeroRestartMatchLoop:
    """Issues zero-restart `cmd.startGold` + `cmd.eigenesGefecht` commands matching
    `bridge/villagestudio/logik.lua` to a persistent worker session."""

    def __init__(
        self,
        send_command: Callable[[dict[str, Any]], Mapping[str, Any]],
        *,
        freeze_learning: bool = True,
    ) -> None:
        self._send_command = send_command
        self.freeze_learning = bool(freeze_learning)
        self.commands_sent: list[dict[str, Any]] = []

    def prepare_match(
        self,
        *,
        match_id: str,
        map_name: str,
        start_gold: int,
        seed: int,
        balance_mode: str = "vanilla",
        start_gold_mode: str = "normal",
        human_slots: int = 1,
        seats: Sequence[int] | None = None,
        agents: Sequence[str] | None = None,
        ai_ids: Sequence[int] | None = None,
        teams: Sequence[int] | None = None,
        start_corners: Sequence[int] | None = None,
        expected_goods: Mapping[str, int] | None = None,
        active_slots: Sequence[int] | None = None,
    ) -> Tick1AssertionResult:
        """Emit `bridge/villagestudio/logik.lua`-compatible `startGold` + `eigenesGefecht`
        commands and assert Tick-1 resources, teams, AI types, map, and balance mode.

        Matches `logik.lua` exactly:
        - `startGold`: `{"mode", "balance": "noAdvantage", "gold", "human", "computer", "fair": True, "league": True}`
          (writes `0x00616680 + (mode*5 + 2)*8`, i.e., `0x00616690/94` for normal mode).
        - `eigenesGefecht`: `karte`, `menschen`, `gegner`, `ki`, `kis` (AI slots only),
          `mensch_teams` (human slots `1..menschen`), `teams` (AI slots `menschen+1..`),
          `ausgleich: 3`, `startgueter: 1`, `fair: True`, `league: True`.
        """
        gold_int = int(start_gold)
        if gold_int < 0 or gold_int > MAX_START_GOLD:
            raise ValueError(f"start_gold={gold_int} out of bounds 0..{MAX_START_GOLD}")

        resolved_seats = (
            [int(s) for s in seats]
            if seats is not None
            else ([int(s) for s in active_slots] if active_slots is not None else [1, 2])
        )
        if not resolved_seats:
            raise ValueError("prepare_match requires at least one seat")

        human_count = int(human_slots)
        if human_count < 1 or human_count > min(8, len(resolved_seats)):
            raise ValueError(
                f"human_slots={human_count} must be in 1..{min(8, len(resolved_seats))}"
            )
        ai_count = len(resolved_seats) - human_count

        resolved_agents = (
            [str(a) for a in agents]
            if agents is not None
            else [f"seat_{s}" for s in resolved_seats]
        )
        if len(resolved_agents) != len(resolved_seats):
            raise ValueError(
                f"agents length ({len(resolved_agents)}) != seats length ({len(resolved_seats)})"
            )

        resolved_teams = (
            [int(t) for t in teams]
            if teams is not None
            else list(range(1, len(resolved_seats) + 1))
        )
        if len(resolved_teams) != len(resolved_seats):
            raise ValueError(
                f"teams length ({len(resolved_teams)}) != seats length ({len(resolved_seats)})"
            )

        if ai_ids is not None:
            raw_ai_ids = [int(x) for x in ai_ids]
            if len(raw_ai_ids) == ai_count:
                resolved_ai_ids = [resolve_ai_character_id(x) for x in raw_ai_ids]
            elif len(raw_ai_ids) == len(resolved_seats):
                resolved_ai_ids = [resolve_ai_character_id(x) for x in raw_ai_ids[human_count:]]
            else:
                raise ValueError(
                    f"ai_ids length ({len(raw_ai_ids)}) must equal ai_count ({ai_count}) "
                    f"or seats ({len(resolved_seats)})"
                )
        else:
            resolved_ai_ids = [resolve_ai_character_id(a) for a in resolved_agents[human_count:]]

        human_teams = resolved_teams[:human_count]
        ai_teams = resolved_teams[human_count:]
        default_ai_id = resolved_ai_ids[0] if resolved_ai_ids else 16
        engine_map_name = _strip_map_suffix(map_name)
        saat_payload = derive_logik_saat(int(seed))
        # OpenSHC GetPlayerPosition (0x0042AC60): posArr[corner_0_based] stores (player_id - 1),
        # with 246 (0xF6) marking an unoccupied corner. `start_corners`, when given, maps each
        # seat in `resolved_seats` to its 1-based map corner (1..8).
        startliste = [246] * 8
        if start_corners is not None:
            if len(start_corners) != len(resolved_seats):
                raise ValueError(
                    f"start_corners length ({len(start_corners)}) != seats length ({len(resolved_seats)})"
                )
            for seat, corner in zip(resolved_seats, start_corners, strict=True):
                c_idx = int(corner) - 1
                if c_idx < 0 or c_idx >= 8:
                    raise ValueError(f"start corner {corner} out of bounds 1..8")
                if startliste[c_idx] != 246:
                    raise ValueError(f"duplicate start corner {corner}")
                startliste[c_idx] = int(seat) - 1
        else:
            for c_idx, seat in enumerate(resolved_seats[:8]):
                startliste[c_idx] = int(seat) - 1

        # Separate startGold packet so logik.lua executes cmd.startGold cleanly without
        # short-circuiting cmd.eigenesGefecht.
        start_gold_cmd: dict[str, Any] = {
            "match_id": match_id,
            "startGold": {
                "mode": start_gold_mode,
                "balance": "noAdvantage",
                "gold": gold_int,
                "human": gold_int,
                "computer": gold_int,
                "fair": True,
                "league": True,
            },
            "ausgleich": FAIR_AUSGLEICH_VALUE,
            "fair": True,
            "league": True,
            "balance_mode": balance_mode,
            "freeze_learning": self.freeze_learning,
        }
        skirmish_cmd: dict[str, Any] = {
            "eigenesGefecht": True,
            "match_id": match_id,
            "karte": engine_map_name,
            "menschen": human_count,
            "gegner": ai_count,
            "ki": default_ai_id,
            "kis": resolved_ai_ids,
            "mensch_teams": human_teams,
            "teams": ai_teams,
            "startliste": startliste,
            "saat": saat_payload,
            "ausgleich": FAIR_AUSGLEICH_VALUE,
            "startgueter": 1,
            "fair": True,
            "league": True,
            "balance_mode": balance_mode,
            "seed": int(seed),
            "freeze_learning": self.freeze_learning,
        }

        self.commands_sent.append(start_gold_cmd)
        self._send_command(start_gold_cmd)
        self.commands_sent.append(skirmish_cmd)
        tick1_snapshot = self._send_command(skirmish_cmd)

        slot_teams = dict(zip(resolved_seats, resolved_teams, strict=True))
        slot_ai_types: dict[int, int] = {slot: 0 for slot in resolved_seats[:human_count]}
        for slot, ai_id in zip(resolved_seats[human_count:], resolved_ai_ids, strict=True):
            slot_ai_types[slot] = ai_id
        expected_corners: dict[int, int] = {
            int(val) + 1: c_idx for c_idx, val in enumerate(startliste) if int(val) != 246
        }

        return verify_tick1_resources(
            tick1_snapshot,
            expected_gold=gold_int,
            expected_goods=expected_goods,
            active_slots=active_slots if active_slots is not None else resolved_seats,
            expected_ausgleich=FAIR_AUSGLEICH_VALUE,
            require_frozen_learning=self.freeze_learning,
            expected_teams=slot_teams,
            expected_ai_types=slot_ai_types,
            expected_corners=expected_corners,
            expected_map=map_name,
            expected_balance_mode=balance_mode,
            expected_seed=int(seed),
            expected_match_id=str(match_id),
            require_spawn_geometry=True,
        )


# ---------------------------------------------------------------------------
# Live Match Record -> MatchOutcome -> Competitive Promotion Production Path
# ---------------------------------------------------------------------------


def _is_truthy_flag(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() not in ("", "0", "false", "no", "n", "off", "none", "null")
    return bool(val)


def match_outcome_from_live_artifacts(
    spec: Any,
    tick1_result: Tick1AssertionResult,
    terminal_eye: Mapping[str, Any],
    *,
    elimination_ticks: Mapping[int, int] | None = None,
    require_game_over: bool = True,
    timed_out: bool = False,
    tick_cap_reached: bool = False,
    expected_tick_cap: int | None = None,
    require_human_entry: bool = False,
    require_spawn_geometry: bool = True,
) -> Any:
    """Convert real live match artifacts (`MatchSpec` + Tick-1 audit + terminal `eye.json`)
    into a fail-closed `MatchOutcome`.

    - Preserves canonical corner-ordered `teams` (sorted by `seat.corner` to match
      `ratings.py` schedule verification regardless of `spec.seats` permutation).
    - NEVER launders synthetic/simulated/unverified inputs into `live` provenance (requires
      verified live provenance on BOTH Tick-1 and terminal artifacts, rejecting any non-True
      `verified` value such as `0`, `False`, `""`, `"false"`, or `None`).
    - Strictly correlates Tick-1 (`1 <= tick <= 20`, observed gold == `spec.start_gold`,
      mandatory valid `seed`, matching `match_id`/`match_uid`, and matching `observed_teams`,
      `observed_corners`, `observed_ai_types` when present) and terminal snapshot
      (`tick > tick1.tick`, strict `game_over` in `{0, 1, False, True}`, strict `alive` in
      `{0, 1, False, True}`, complete winning-team flags for EVERY member of the single winning
      team, zero unexpected active winning unscheduled slots, matching `map`/`seed`/`team`,
      zero duplicate slots).
    - Distinguishes deterministic fixed tick horizon (`tick_cap_reached=True` -> `status="tick_cap"`
      draw) from wall-clock timeout (`timed_out=True` without `tick_cap_reached` -> `status="crash"`,
      `failure_reason="wall_timeout"`, NEVER silently scored as a draw).
    - Records artifact identity metadata (`match_uid`, `attempt_uid`, `roster_signature`,
      `corner_signature`, `observed_teams`, `terminal_tick`, `artifact_digest`) for replay detection.
    - Uses `elimination_ticks` (recorded during play) when available so 4p FFA losers retain
      exact elimination order even after OpenSHC overwrites `alive` flags at game over.
    """
    from tools.league.ratings import MatchOutcome

    mode = str(spec.mode)
    # Canonicalize scheduled seats by corner ascending (matches ratings.py:1045)
    seats = tuple(sorted(spec.seats, key=lambda s: int(getattr(s, "corner", s.slot))))

    # Preserve exact corner-ordered teams from canonicalized MatchSpec.seats
    if mode == "2v2":
        team_order: list[int] = []
        by_team: dict[int, list[Any]] = {}
        for s in seats:
            t_id = int(s.team)
            if t_id not in by_team:
                team_order.append(t_id)
                by_team[t_id] = []
            by_team[t_id].append(s)
        team_groups = [tuple(by_team[t_id]) for t_id in team_order]
        teams = tuple(tuple(str(s.agent_id) for s in grp) for grp in team_groups)
    else:
        team_groups = [(s,) for s in seats]
        teams = tuple((str(s.agent_id),) for s in seats)

    # End-to-end provenance preservation across Tick-1 + terminal artifacts.
    # NEVER launder simulated, synthetic, contradictory, malformed, or unverified origin into "live"!
    t1_prov_raw = getattr(tick1_result, "provenance", None)
    t1_prov = (
        t1_prov_raw.strip().lower()
        if isinstance(t1_prov_raw, str) and t1_prov_raw.strip()
        else None
    )
    t1_prov_malformed = t1_prov_raw is not None and t1_prov is None
    t1_sim = _is_truthy_flag(getattr(tick1_result, "simulated", False)) or t1_prov == "simulated"
    t1_syn = _is_truthy_flag(getattr(tick1_result, "synthetic", False)) or t1_prov == "synthetic"
    t1_unverified = _is_explicitly_unverified_obj(tick1_result)

    term_prov, term_sim, term_syn, term_prov_malformed = _extract_provenance_flags(terminal_eye)
    term_unverified = _is_explicitly_unverified_mapping(terminal_eye)
    is_sim = t1_sim or term_sim
    is_syn = t1_syn or term_syn
    is_unverified = t1_unverified or term_unverified
    contradictory_prov = t1_prov is not None and term_prov is not None and t1_prov != term_prov
    t1_is_live = (
        t1_prov == "live"
        and not t1_sim
        and not t1_syn
        and not t1_prov_malformed
        and not t1_unverified
    )
    term_is_live = (
        (term_prov == "live" or (term_prov is None and _has_live_eye_envelope(terminal_eye)))
        and not term_sim
        and not term_syn
        and not term_prov_malformed
        and not term_unverified
    )
    has_verified_live_origin = t1_is_live and term_is_live and not contradictory_prov
    if is_sim:
        eff_prov = "simulated"
    elif is_syn:
        eff_prov = "synthetic"
    elif contradictory_prov or t1_prov_malformed or term_prov_malformed:
        eff_prov = "unknown"
    elif is_unverified:
        eff_prov = "unverified"
    elif has_verified_live_origin:
        eff_prov = "live"
    else:
        non_live = [p for p in (term_prov, t1_prov) if p is not None and p != "live"]
        eff_prov = non_live[0] if non_live else "unknown"

    raw_tick = terminal_eye.get("tick")
    duration_ticks = 0
    tick_valid = False
    if _is_strict_int(raw_tick):
        duration_ticks = int(raw_tick)
        tick_valid = True

    seat_sig = tuple(
        (int(s.slot), int(getattr(s, "corner", s.slot)), int(s.team), str(s.agent_id))
        for s in seats
    )
    roster_sig = tuple(str(s.agent_id) for s in seats)
    corner_sig = tuple((int(s.slot), int(getattr(s, "corner", s.slot))) for s in seats)
    artifact_digest = _compute_live_artifact_digest(tick1_result, terminal_eye, elimination_ticks)
    observation_digest = _compute_live_observation_digest(tick1_result, terminal_eye)

    spec_seed_raw = getattr(spec, "seed", None)
    base_meta: dict[str, Any] = {
        "provenance": eff_prov,
        "simulated": bool(is_sim),
        "synthetic": bool(is_syn),
        "seed": int(spec_seed_raw) if _is_strict_int(spec_seed_raw) else spec_seed_raw,
        "tick1_ok": tick1_result.ok is True,
        "seat_signature": seat_sig,
        "roster_signature": roster_sig,
        "corner_signature": corner_sig,
        "terminal_tick": duration_ticks if tick_valid else None,
        "artifact_digest": artifact_digest,
        "observation_digest": observation_digest,
    }
    t1_aus = getattr(tick1_result, "ausgleich", None)
    if t1_aus is not None:
        base_meta["ausgleich"] = t1_aus
    t1_frz = getattr(tick1_result, "freeze_learning", None)
    if t1_frz is not None:
        base_meta["freeze_learning"] = t1_frz
    parent_bid = getattr(spec, "parent_block_id", None) or str(spec.block_id)

    def _invalid_outcome(
        status: str, reason: str, extra_meta: Mapping[str, Any] | None = None
    ) -> Any:
        meta = dict(base_meta)
        if extra_meta:
            meta.update(extra_meta)
        meta["failure_reason"] = reason
        return MatchOutcome(
            match_id=str(spec.match_id),
            block_id=str(spec.block_id),
            mode=mode,
            balance=str(spec.balance),
            start_gold=int(spec.start_gold),
            map_name=str(spec.map_name),
            split=str(spec.split),
            teams=teams,
            ranks=tuple(1 for _ in teams),
            duration_ticks=max(0, duration_ticks),
            status=status,
            metadata=meta,
            parent_block_id=parent_bid,
        )

    if contradictory_prov or t1_prov_malformed or term_prov_malformed:
        return _invalid_outcome("invalid", f"invalid_provenance:{t1_prov!r}/{term_prov!r}")
    if is_unverified:
        return _invalid_outcome("invalid", "unverified_artifact")

    # 0. Validate optional match_id / match_uid / attempt_uid identity bindings on BOTH artifacts
    spec_mid = str(spec.match_id)
    resolved_match_uid: str | None = None
    for label, raw_val in (
        ("tick1_match_id", getattr(tick1_result, "match_id", None)),
        ("tick1_match_uid", getattr(tick1_result, "match_uid", None)),
    ):
        if raw_val is not None:
            if not isinstance(raw_val, str) or not raw_val.strip():
                return _invalid_outcome("invalid", f"invalid_{label}:{raw_val!r}")
            cleaned = raw_val.strip()
            if cleaned != spec_mid:
                return _invalid_outcome("invalid", f"{label}_mismatch:{cleaned!r}!={spec_mid!r}")
            if label == "tick1_match_uid":
                resolved_match_uid = cleaned

    for key in ("match_id", "match_uid"):
        if key in terminal_eye:
            raw_val = terminal_eye[key]
            if not isinstance(raw_val, str) or not raw_val.strip():
                return _invalid_outcome("invalid", f"invalid_terminal_{key}:{raw_val!r}")
            cleaned = raw_val.strip()
            if cleaned != spec_mid:
                return _invalid_outcome(
                    "invalid", f"terminal_{key}_mismatch:{cleaned!r}!={spec_mid!r}"
                )
            if key == "match_uid":
                resolved_match_uid = cleaned

    t1_attempt_raw = getattr(tick1_result, "attempt_uid", None)
    t1_attempt: str | None = None
    if t1_attempt_raw is not None:
        if not isinstance(t1_attempt_raw, str) or not t1_attempt_raw.strip():
            return _invalid_outcome("invalid", f"invalid_tick1_attempt_uid:{t1_attempt_raw!r}")
        t1_attempt = t1_attempt_raw.strip()

    term_attempt: str | None = None
    if "attempt_uid" in terminal_eye:
        term_attempt_raw = terminal_eye["attempt_uid"]
        if not isinstance(term_attempt_raw, str) or not term_attempt_raw.strip():
            return _invalid_outcome("invalid", f"invalid_terminal_attempt_uid:{term_attempt_raw!r}")
        term_attempt = term_attempt_raw.strip()

    if t1_attempt is not None and term_attempt is not None and t1_attempt != term_attempt:
        return _invalid_outcome("invalid", f"attempt_uid_mismatch:{t1_attempt!r}!={term_attempt!r}")

    if resolved_match_uid is not None:
        base_meta["match_uid"] = resolved_match_uid
    resolved_attempt_uid = term_attempt if term_attempt is not None else t1_attempt
    if resolved_attempt_uid is not None:
        base_meta["attempt_uid"] = resolved_attempt_uid

    # 1. Validate Tick-1 artifact integrity and gold/seed/seat/metadata correlation
    if tick1_result.ok is False:
        return _invalid_outcome("crash", "tick1_verification_failed")
    if tick1_result.ok is not True:
        return _invalid_outcome("invalid", f"nonboolean_tick1_ok:{tick1_result.ok!r}")
    t1_tick = getattr(tick1_result, "tick", None)
    if not _is_strict_int(t1_tick) or not (1 <= int(t1_tick) <= TICK1_MAX_TICK):
        return _invalid_outcome("invalid", f"invalid_tick1_tick:{t1_tick!r}")
    obs_gold = getattr(tick1_result, "observed_gold", None) or {}
    if not isinstance(obs_gold, Mapping) or not obs_gold:
        return _invalid_outcome("invalid", "empty_tick1_observed_gold")
    obs_he = getattr(tick1_result, "observed_human_entries", None) or {}
    for s in seats:
        if int(s.slot) in obs_he:
            he_val = obs_he[int(s.slot)]
            if not _is_strict_int(he_val) or int(he_val) == -1:
                return _invalid_outcome(
                    "invalid",
                    f"tick1_scheduled_seat_native_ai_slot_{s.slot}:{he_val!r}",
                )
        elif require_human_entry:
            return _invalid_outcome(
                "invalid",
                f"tick1_missing_human_entry_slot_{s.slot}",
            )
        got_g = obs_gold.get(int(s.slot))
        if not _is_strict_int(got_g) or int(got_g) != int(spec.start_gold):
            return _invalid_outcome(
                "invalid",
                f"tick1_gold_mismatch_slot_{s.slot}:{got_g!r}!={spec.start_gold}",
            )
    t1_map = getattr(tick1_result, "map_name", None)
    if t1_map is not None and _normalize_map_name(str(t1_map)) != _normalize_map_name(
        str(spec.map_name)
    ):
        return _invalid_outcome("invalid", f"tick1_map_mismatch:{t1_map!r}!={spec.map_name!r}")

    t1_seed = getattr(tick1_result, "seed", None)
    if spec_seed_raw is not None:
        if not _is_strict_int(spec_seed_raw):
            return _invalid_outcome("invalid", f"invalid_spec_seed:{spec_seed_raw!r}")
        if t1_seed is None or not seed_matches_spec(t1_seed, int(spec_seed_raw)):
            return _invalid_outcome(
                "invalid", f"tick1_seed_mismatch:{t1_seed!r}!={spec_seed_raw!r}"
            )
    elif t1_seed is not None and not _is_strict_int(t1_seed):
        return _invalid_outcome("invalid", f"invalid_tick1_seed:{t1_seed!r}")

    if t1_aus is not None and (
        not _is_strict_int(t1_aus)
        or int(t1_aus) != int(getattr(spec, "ausgleich", FAIR_AUSGLEICH_VALUE))
    ):
        return _invalid_outcome("invalid", f"tick1_ausgleich_mismatch:{t1_aus!r}")
    if t1_frz is not None and t1_frz is not bool(getattr(spec, "freeze_learning", True)):
        return _invalid_outcome("invalid", f"tick1_freeze_learning_mismatch:{t1_frz!r}")

    # Seat binding checks on Tick-1 observed_teams / observed_corners / observed_ai_types
    t1_obs_teams = getattr(tick1_result, "observed_teams", None)
    if t1_obs_teams is not None:
        if not isinstance(t1_obs_teams, Mapping):
            return _invalid_outcome("invalid", f"invalid_tick1_observed_teams:{t1_obs_teams!r}")
        if t1_obs_teams:
            for s in seats:
                got_t = t1_obs_teams.get(int(s.slot))
                if not _is_strict_int(got_t) or int(got_t) != int(s.team):
                    return _invalid_outcome(
                        "invalid", f"tick1_team_mismatch_slot_{s.slot}:{got_t!r}!={s.team}"
                    )
            base_meta["observed_teams"] = {
                int(s.slot): int(t1_obs_teams[int(s.slot)]) for s in seats
            }

    # Astra P0 #2: Strict, complete, independently observed spawn geometry validation!
    # Reject empty/missing observed_corners, partial corners, duplicate corners, extra seats,
    # and rotated/mismatched startliste or corners.
    t1_obs_corners = getattr(tick1_result, "observed_corners", None)
    t1_obs_startliste = getattr(tick1_result, "observed_startliste", None)
    if t1_obs_corners is not None and not isinstance(t1_obs_corners, Mapping):
        return _invalid_outcome("invalid", f"invalid_tick1_observed_corners:{t1_obs_corners!r}")

    if t1_obs_startliste is not None:
        if not isinstance(t1_obs_startliste, (list, tuple)) or len(t1_obs_startliste) != 8:
            return _invalid_outcome(
                "invalid", f"invalid_tick1_observed_startliste:{t1_obs_startliste!r}"
            )
        want_sl = [246] * 8
        for s in seats:
            want_c = int(getattr(s, "corner", s.slot))
            if not (0 <= want_c <= 7):
                return _invalid_outcome("invalid", f"invalid_spec_corner_slot_{s.slot}:{want_c}")
            if want_sl[want_c] != 246:
                return _invalid_outcome("invalid", f"duplicate_spec_corner:{want_c}")
            want_sl[want_c] = int(s.slot) - 1
        norm_sl: list[int] = []
        for raw_v in t1_obs_startliste:
            if not _is_strict_int(raw_v):
                return _invalid_outcome("invalid", f"invalid_tick1_startliste_entry:{raw_v!r}")
            norm_sl.append(246 if int(raw_v) == -10 else int(raw_v))
        if norm_sl != want_sl:
            return _invalid_outcome(
                "invalid", f"tick1_startliste_mismatch:{norm_sl!r}!={want_sl!r}"
            )

    if not t1_obs_corners:
        if require_spawn_geometry:
            return _invalid_outcome("invalid", "tick1_missing_spawn_geometry")
    else:
        scheduled_slot_set = {int(s.slot) for s in seats}
        seen_corners: dict[int, int] = {}
        for k_sl, v_c in t1_obs_corners.items():
            if not _is_strict_int(k_sl) or not _is_strict_int(v_c):
                return _invalid_outcome("invalid", f"invalid_tick1_corner_entry:{k_sl!r}:{v_c!r}")
            sl_i, c_i = int(k_sl), int(v_c)
            if sl_i not in scheduled_slot_set:
                return _invalid_outcome("invalid", f"tick1_unexpected_corner_slot_{sl_i}:{c_i}")
            if c_i in seen_corners:
                return _invalid_outcome(
                    "invalid",
                    f"tick1_duplicate_observed_corner:{c_i}_slots_{seen_corners[c_i]}_{sl_i}",
                )
            seen_corners[c_i] = sl_i
        for s in seats:
            want_c = int(getattr(s, "corner", s.slot))
            if int(s.slot) not in t1_obs_corners:
                return _invalid_outcome("invalid", f"tick1_missing_corner_slot_{s.slot}")
            got_c = t1_obs_corners[int(s.slot)]
            if not _is_strict_int(got_c) or int(got_c) != want_c:
                return _invalid_outcome(
                    "invalid", f"tick1_corner_mismatch_slot_{s.slot}:{got_c!r}!={want_c}"
                )
        base_meta["observed_corners"] = {
            int(s.slot): int(t1_obs_corners[int(s.slot)]) for s in seats
        }

    t1_obs_ais = getattr(tick1_result, "observed_ai_types", None)
    if t1_obs_ais is not None:
        if not isinstance(t1_obs_ais, Mapping):
            return _invalid_outcome("invalid", f"invalid_tick1_observed_ai_types:{t1_obs_ais!r}")
        if t1_obs_ais:
            for s in seats:
                got_ai = t1_obs_ais.get(int(s.slot))
                if not _is_strict_int(got_ai) or not (0 <= int(got_ai) <= 16):
                    return _invalid_outcome(
                        "invalid", f"tick1_ai_type_invalid_slot_{s.slot}:{got_ai!r}"
                    )
                allowed_ais = _allowed_ai_ids_for_seat(s)
                if allowed_ais is not None and int(got_ai) not in allowed_ais:
                    return _invalid_outcome(
                        "invalid",
                        f"tick1_ai_type_mismatch_slot_{s.slot}:{got_ai!r}!={sorted(allowed_ais)}",
                    )

    # 2. Validate terminal snapshot chronology, real eye.lua game_over (True or int 1), map, seed, and seats
    if not isinstance(tick_cap_reached, bool):
        return _invalid_outcome("invalid", f"nonboolean_tick_cap_reached:{tick_cap_reached!r}")
    if not isinstance(timed_out, bool):
        return _invalid_outcome("invalid", f"nonboolean_timed_out:{timed_out!r}")

    if not tick_valid or duration_ticks <= int(t1_tick):
        return _invalid_outcome("invalid", f"invalid_terminal_tick:{raw_tick!r}")

    norm_go = normalize_eye_game_over(terminal_eye.get("game_over"))
    if norm_go is None:
        return _invalid_outcome("invalid", f"malformed_game_over:{terminal_eye.get('game_over')!r}")
    is_tick_cap = tick_cap_reached
    is_wall_timeout = timed_out and not is_tick_cap
    if require_game_over and norm_go is not True and not (is_tick_cap or is_wall_timeout):
        return _invalid_outcome("crash", f"nonterminal_game_over:{terminal_eye.get('game_over')!r}")

    eye_map = terminal_eye.get("map")
    if not isinstance(eye_map, str) or not eye_map.strip():
        return _invalid_outcome("invalid", f"missing_or_empty_terminal_map:{eye_map!r}")
    if _normalize_map_name(eye_map) != _normalize_map_name(str(spec.map_name)):
        return _invalid_outcome("invalid", f"map_mismatch:{eye_map!r}!={spec.map_name!r}")

    eye_seed = terminal_eye.get("seed")
    if not _is_strict_int(spec_seed_raw) or not seed_matches_spec(eye_seed, int(spec_seed_raw)):
        return _invalid_outcome("invalid", f"seed_mismatch:{eye_seed!r}!={spec_seed_raw!r}")

    raw_players = terminal_eye.get("players")
    if not isinstance(raw_players, (list, tuple)) or not raw_players:
        return _invalid_outcome("invalid", "missing_or_empty_terminal_players")
    players_by_slot: dict[int, Mapping[str, Any]] = {}
    for row in raw_players:
        if not isinstance(row, Mapping) or "slot" not in row:
            return _invalid_outcome("invalid", f"malformed_player_row:{row!r}")
        raw_slot = row["slot"]
        if not _is_strict_int(raw_slot):
            return _invalid_outcome("invalid", f"invalid_player_slot:{raw_slot!r}")
        if raw_slot in players_by_slot:
            return _invalid_outcome("invalid", f"duplicate_terminal_slot:{raw_slot}")
        players_by_slot[int(raw_slot)] = row

    alive_by_slot: dict[int, int] = {}
    lord_hp_by_slot: dict[int, int] = {}
    score_by_slot: dict[int, int] = {}
    obs_teams_term: dict[int, int] = {}
    for s in seats:
        slot = int(s.slot)
        if slot not in players_by_slot:
            return _invalid_outcome("crash", f"missing_scheduled_seat:{slot}")
        row = players_by_slot[slot]
        if "team" not in row or not _is_strict_int(row["team"]):
            return _invalid_outcome(
                "invalid", f"missing_or_invalid_team_slot_{slot}:{row.get('team')!r}"
            )
        if int(row["team"]) != int(s.team):
            return _invalid_outcome(
                "invalid", f"team_mismatch_slot_{slot}:{row['team']!r}!={s.team}"
            )
        obs_teams_term[slot] = int(row["team"])
        if "current_ai" in row and row["current_ai"] is not None:
            raw_ai = row["current_ai"]
            if not _is_strict_int(raw_ai) or not (0 <= int(raw_ai) <= 16):
                return _invalid_outcome("invalid", f"invalid_terminal_ai_slot_{slot}:{raw_ai!r}")
            allowed_ais = _allowed_ai_ids_for_seat(s)
            if allowed_ais is not None and int(raw_ai) not in allowed_ais:
                return _invalid_outcome(
                    "invalid",
                    f"terminal_ai_type_mismatch_slot_{slot}:{raw_ai!r}!={sorted(allowed_ais)}",
                )
        if "human_entry" in row:
            raw_he = row["human_entry"]
            if not _is_strict_int(raw_he) or int(raw_he) == -1:
                return _invalid_outcome(
                    "invalid",
                    f"terminal_scheduled_seat_native_ai_slot_{slot}:{raw_he!r}",
                )
        elif require_human_entry:
            return _invalid_outcome(
                "invalid",
                f"terminal_missing_human_entry_slot_{slot}",
            )
        if "alive" not in row:
            return _invalid_outcome("invalid", f"missing_alive_slot_{slot}")
        raw_alive = row["alive"]
        if isinstance(raw_alive, bool):
            alive_by_slot[slot] = 1 if raw_alive else 0
        elif _is_strict_int(raw_alive) and int(raw_alive) in (0, 1):
            alive_by_slot[slot] = int(raw_alive)
        else:
            return _invalid_outcome("invalid", f"invalid_alive_slot_{slot}:{raw_alive!r}")
        if "winning_team" in row and row["winning_team"] is not None:
            raw_wt = row["winning_team"]
            if isinstance(raw_wt, bool):
                norm_wt = 1 if raw_wt else 0
            elif _is_strict_int(raw_wt) and int(raw_wt) in (0, 1):
                norm_wt = int(raw_wt)
            else:
                return _invalid_outcome("invalid", f"invalid_winning_team_slot_{slot}:{raw_wt!r}")
            if norm_go is True and norm_wt != alive_by_slot[slot]:
                return _invalid_outcome(
                    "invalid",
                    f"inconsistent_winning_team_slot_{slot}:alive={alive_by_slot[slot]},winning_team={norm_wt}",
                )
        if "lord_killed_by" in row and row["lord_killed_by"] is not None:
            raw_lk = row["lord_killed_by"]
            if not _is_strict_int(raw_lk) or int(raw_lk) < 0:
                return _invalid_outcome("invalid", f"invalid_lord_killed_by_slot_{slot}:{raw_lk!r}")
        raw_hp = row.get("lord_hp")
        if raw_hp is None:
            lord_hp_by_slot[slot] = 0
        elif _is_strict_int(raw_hp) and int(raw_hp) >= 0:
            lord_hp_by_slot[slot] = int(raw_hp)
        else:
            return _invalid_outcome("invalid", f"invalid_lord_hp_slot_{slot}:{raw_hp!r}")
        raw_score = row.get("score") if "score" in row else row.get("gold")
        if raw_score is None:
            score_by_slot[slot] = 0
        elif _is_strict_int(raw_score):
            score_by_slot[slot] = int(raw_score)
        else:
            return _invalid_outcome("invalid", f"invalid_score_slot_{slot}:{raw_score!r}")
        raw_et = row.get("eliminated_tick")
        if raw_et is not None and (
            not _is_strict_int(raw_et) or not (0 <= int(raw_et) <= duration_ticks)
        ):
            return _invalid_outcome(
                "invalid", f"invalid_inline_eliminated_tick_slot_{slot}:{raw_et!r}"
            )

    base_meta["observed_teams"] = obs_teams_term

    elim_map: dict[int, int] = {}
    if elimination_ticks is not None:
        for k, v in elimination_ticks.items():
            if not _is_strict_int(v) or not (int(t1_tick) <= int(v) <= duration_ticks):
                return _invalid_outcome(
                    "invalid",
                    f"invalid_elimination_tick_slot_{k}:{v!r} (valid {int(t1_tick)}..{duration_ticks})",
                )
            elim_map[int(k)] = int(v)

    if norm_go is False and is_wall_timeout:
        # Opus P0-4: wall-clock timeout WITHOUT reaching the deterministic fixed tick cap
        # is a runtime failure (excluded from ratings), NEVER silently converted into a draw!
        return _invalid_outcome(
            "crash",
            "wall_timeout",
            extra_meta={"timed_out": True, "tick_cap_reached": False},
        )

    # OpenSHC checkSkirmishGameDefeat.cpp:71,114-125:
    # Active participation is `(human_entry != -1) || (current_ai != 0)`, in addition to
    # `alive != 0 || winning_team != 0 || lord_killed_by != 0`. Reject ANY active/winning
    # unscheduled slot (or malformed participation flags) on BOTH `tick_cap` (`game_over == 0`)
    # AND normal completion (`game_over == 1`). Unused selbstspiel slots (`human_entry=-1`,
    # `current_ai=0`, `alive=0`, `winning_team=0`, `lord_killed_by=0`) pass cleanly.
    scheduled_slots = {int(s.slot) for s in seats}
    for extra_slot, extra_row in players_by_slot.items():
        if extra_slot in scheduled_slots:
            continue
        unsched_err = _validate_unscheduled_player_row(extra_slot, extra_row)
        if unsched_err is not None:
            return _invalid_outcome("invalid", unsched_err)

    if norm_go is False and is_tick_cap:
        if duration_ticks <= TICK1_MAX_TICK:
            return _invalid_outcome(
                "invalid",
                f"tick_cap_too_early:{duration_ticks}<={TICK1_MAX_TICK}",
            )
        cap_threshold = (
            expected_tick_cap if expected_tick_cap is not None else getattr(spec, "max_ticks", None)
        )
        if cap_threshold is not None:
            if not _is_strict_int(cap_threshold) or int(cap_threshold) <= int(t1_tick):
                return _invalid_outcome("invalid", f"invalid_expected_tick_cap:{cap_threshold!r}")
            if duration_ticks < int(cap_threshold):
                return _invalid_outcome(
                    "invalid",
                    f"tick_cap_not_reached:{duration_ticks}<{int(cap_threshold)}",
                )

        # OpenSHC checkSkirmishGameDefeat.cpp:53,124 zeroes `playerIsAlive[slot]` while
        # `game_over == 0` and only populates winning-team flags once `game_over == 1`.
        # At a deterministic tick cap, check `lord_killed_by == 0` when emitted by live
        # eye.lua, falling back to `alive_by_slot` for fixtures without `lord_killed_by`.
        def _seat_active_at_cap(slot: int) -> bool:
            row = players_by_slot[slot]
            raw_lk = row.get("lord_killed_by")
            if _is_strict_int(raw_lk):
                return int(raw_lk) == 0
            return alive_by_slot[slot] == 1

        active_team_count = sum(
            1 for grp in team_groups if any(_seat_active_at_cap(int(s.slot)) for s in grp)
        )
        if active_team_count == 0:
            return _invalid_outcome("invalid", "no_alive_team_at_tick_cap")
        timeout_meta = dict(base_meta)
        timeout_meta["timed_out"] = timed_out
        timeout_meta["tick_cap_reached"] = True
        return MatchOutcome(
            match_id=str(spec.match_id),
            block_id=str(spec.block_id),
            mode=mode,
            balance=str(spec.balance),
            start_gold=int(spec.start_gold),
            map_name=str(spec.map_name),
            split=str(spec.split),
            teams=teams,
            ranks=tuple(1 for _ in teams),
            duration_ticks=duration_ticks,
            status="tick_cap",
            metadata=timeout_meta,
            parent_block_id=parent_bid,
        )

    winning_groups = [
        grp for grp in team_groups if any(alive_by_slot[int(s.slot)] == 1 for s in grp)
    ]
    if len(winning_groups) != 1:
        return _invalid_outcome(
            "invalid", f"expected_single_winning_team_got:{len(winning_groups)}"
        )
    win_grp = winning_groups[0]
    if not all(alive_by_slot[int(s.slot)] == 1 for s in win_grp):
        flags = {int(s.slot): alive_by_slot[int(s.slot)] for s in win_grp}
        return _invalid_outcome("invalid", f"partial_winning_team_flags:{flags}")

    def _seat_score(slot: int) -> tuple[int, int, int, int]:
        row = players_by_slot[slot]
        alive = alive_by_slot[slot]
        lord_hp = lord_hp_by_slot[slot]
        if alive:
            elim_tick = duration_ticks
        elif slot in elim_map:
            elim_tick = elim_map[slot]
        else:
            raw_et = row.get("eliminated_tick", 0)
            elim_tick = int(raw_et) if _is_strict_int(raw_et) else 0
        return (alive, elim_tick, lord_hp, score_by_slot[slot])

    group_scores = [
        (
            max(_seat_score(int(s.slot))[0] for s in grp),
            max(_seat_score(int(s.slot))[1] for s in grp),
            sum(_seat_score(int(s.slot))[2] for s in grp),
            sum(_seat_score(int(s.slot))[3] for s in grp),
        )
        for grp in team_groups
    ]
    ranks = tuple(1 + sum(1 for other in group_scores if other > sc) for sc in group_scores)
    return MatchOutcome(
        match_id=str(spec.match_id),
        block_id=str(spec.block_id),
        mode=mode,
        balance=str(spec.balance),
        start_gold=int(spec.start_gold),
        map_name=str(spec.map_name),
        split=str(spec.split),
        teams=teams,
        ranks=ranks,
        duration_ticks=duration_ticks,
        status="completed",
        metadata=base_meta,
        parent_block_id=parent_bid,
    )


def evaluate_live_promotion_batch(
    candidate_id: str,
    incumbent_id: str,
    live_records: Sequence[tuple[Any, ...]],
    *,
    expected_schedule: Sequence[Any],
    champion_fingerprints: Mapping[str, Any] | None = None,
    **gate_kwargs: Any,
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    """Production pipeline: convert live match artifact tuples `(spec, tick1, terminal_eye[, elim_ticks])`
    into fail-closed `MatchOutcome` records and evaluate through `evaluate_competitive_promotion`.

    Always enforces strict terminal `game_over is True` and authoritative `expected_schedule`.
    """
    from tools.league.hillclimb import evaluate_competitive_promotion

    sched_by_mid = {str(s.match_id): s for s in expected_schedule}
    outcomes_list = []
    for rec in live_records:
        if len(rec) == 4:
            spec, tick1_res, terminal_eye, elim_ticks = rec
        elif len(rec) == 3:
            spec, tick1_res, terminal_eye = rec
            elim_ticks = None
        else:
            raise ValueError(f"Expected 3- or 4-tuple live record, got len={len(rec)}")
        # Cross-verify FULL canonical record spec against authoritative schedule
        auth = sched_by_mid.get(str(spec.match_id))

        def _canon_seats(sp: Any) -> tuple[tuple[int, int, int, str], ...]:
            ordered = sorted(sp.seats, key=lambda s: int(getattr(s, "corner", s.slot)))
            return tuple(
                (int(s.slot), int(getattr(s, "corner", s.slot)), int(s.team), str(s.agent_id))
                for s in ordered
            )

        spec_mismatch = auth is None or (
            int(spec.seed) != int(auth.seed)
            or _normalize_map_name(str(spec.map_name)) != _normalize_map_name(str(auth.map_name))
            or int(spec.start_gold) != int(auth.start_gold)
            or str(spec.balance) != str(auth.balance)
            or str(spec.mode) != str(auth.mode)
            or str(spec.split) != str(auth.split)
            or str(spec.block_id) != str(auth.block_id)
            or str(getattr(spec, "parent_block_id", "") or spec.block_id)
            != str(getattr(auth, "parent_block_id", "") or auth.block_id)
            or int(getattr(spec, "ausgleich", FAIR_AUSGLEICH_VALUE))
            != int(getattr(auth, "ausgleich", FAIR_AUSGLEICH_VALUE))
            or bool(getattr(spec, "freeze_learning", True))
            != bool(getattr(auth, "freeze_learning", True))
            or _canon_seats(spec) != _canon_seats(auth)
        )
        if spec_mismatch:
            target_spec = auth if auth is not None else spec
            bad_tick1 = Tick1AssertionResult(
                ok=True,
                tick=0,
                errors=("record spec disagrees with authoritative schedule",),
                observed_gold={},
                provenance="live",
            )
            outcomes_list.append(
                match_outcome_from_live_artifacts(
                    target_spec,
                    bad_tick1,
                    terminal_eye,
                    elimination_ticks=elim_ticks,
                    require_game_over=True,
                    require_human_entry=True,
                )
            )
            continue
        outcomes_list.append(
            match_outcome_from_live_artifacts(
                spec,
                tick1_res,
                terminal_eye,
                elimination_ticks=elim_ticks,
                require_game_over=True,
                require_human_entry=True,
            )
        )
    outcomes = tuple(outcomes_list)
    decision = evaluate_competitive_promotion(
        candidate_id=candidate_id,
        incumbent_id=incumbent_id,
        holdout_outcomes=outcomes,
        champion_fingerprints={} if champion_fingerprints is None else champion_fingerprints,
        expected_schedule=expected_schedule,
        require_schedule=True,
        **gate_kwargs,
    )
    return outcomes, decision
