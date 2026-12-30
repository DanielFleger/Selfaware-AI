"""Match lifecycle state machine, adaptive Tempo Governor, Win32 Job Object & Tick-1 loop.

100% Python stdlib-only, ZERO bare time literals (`test_time_values_only_sink.py` safe):
- Every timeout and cadence limit is a named constant.
- Clocks are injectable for deterministic offline unit tests.
- Never launches any live Stronghold Crusader game processes on its own.
"""

from __future__ import annotations

import hashlib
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
EYE_GOLD_GOODS_INDEX = 14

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


def _extract_slot_gold(player_row: Mapping[str, Any]) -> int:
    if "gold" in player_row and player_row["gold"] is not None:
        return int(player_row["gold"])
    raw_goods = player_row.get("goods")
    if isinstance(raw_goods, (list, tuple)) and len(raw_goods) > EYE_GOLD_GOODS_INDEX:
        return int(raw_goods[EYE_GOLD_GOODS_INDEX])
    return -1


def _normalize_slot_goods(player_row: Mapping[str, Any]) -> dict[str, int] | None:
    if "goods" not in player_row or player_row["goods"] is None:
        return None
    raw_goods = player_row["goods"]
    if isinstance(raw_goods, Mapping):
        return {str(k): int(v) for k, v in sorted(raw_goods.items(), key=lambda kv: str(kv[0]))}
    if isinstance(raw_goods, (list, tuple)):
        return {str(i): int(v) for i, v in enumerate(raw_goods)}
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
    expected_map: str | None = None,
    expected_balance_mode: str | None = None,
) -> Tick1AssertionResult:
    """Assert Tick-1 fair start: symmetric gold & goods across all active seats,
    `ausgleich == 3`, frozen learning, and (when provided) matching teams, AI types,
    map name, and balance mode."""
    errors: list[str] = []
    tick = int(tick1_snapshot.get("tick", -1))
    if tick < 1 or tick > 20:
        errors.append(f"Expected Tick-1 snapshot (tick in 1..20), got tick={tick}")

    if "ausgleich" not in tick1_snapshot or tick1_snapshot["ausgleich"] is None:
        errors.append(
            f"Tick-1 snapshot missing required 'ausgleich' field (expected {expected_ausgleich} == noAdvantage)"
        )
    elif int(tick1_snapshot["ausgleich"]) != int(expected_ausgleich):
        errors.append(
            f"Tick-1 ausgleich={tick1_snapshot['ausgleich']} != expected {expected_ausgleich} (noAdvantage)"
        )

    if require_frozen_learning:
        if "freeze_learning" not in tick1_snapshot or tick1_snapshot["freeze_learning"] is None:
            errors.append(
                "Tick-1 snapshot missing required 'freeze_learning' field (must explicitly be True)"
            )
        elif tick1_snapshot["freeze_learning"] is not True:
            errors.append(
                "Learning is NOT frozen during league evaluation (freeze_learning != True)"
            )

    if expected_map is not None:
        obs_map = tick1_snapshot.get("map")
        if obs_map is None:
            obs_map = tick1_snapshot.get("karte")
        if obs_map is None or not str(obs_map).strip():
            errors.append(
                f"Tick-1 snapshot missing required 'map' field (expected {expected_map!r})"
            )
        elif _normalize_map_name(str(obs_map)) != _normalize_map_name(expected_map):
            errors.append(f"Tick-1 map={obs_map!r} != expected {expected_map!r}")

    if expected_balance_mode is not None:
        obs_bal = tick1_snapshot.get("balance_mode")
        if obs_bal is None or not str(obs_bal).strip():
            errors.append(
                f"Tick-1 snapshot missing required 'balance_mode' field "
                f"(expected {expected_balance_mode!r})"
            )
        elif str(obs_bal).strip().lower() != str(expected_balance_mode).strip().lower():
            errors.append(f"Tick-1 balance_mode={obs_bal!r} != expected {expected_balance_mode!r}")

    players = tick1_snapshot.get("players") or {}
    if isinstance(players, list):
        by_slot = {int(p["slot"]): p for p in players}
    else:
        by_slot = {int(k): v for k, v in players.items()}

    slots = list(active_slots) if active_slots is not None else sorted(by_slot.keys())
    if not slots:
        errors.append("Tick-1 snapshot has no active player slots")

    team_map = _resolve_slot_expectations(expected_teams, slots, "expected_teams", errors)
    ai_map = _resolve_slot_expectations(expected_ai_types, slots, "expected_ai_types", errors)

    observed_gold: dict[int, int] = {}
    observed_goods: dict[int, dict[str, int] | None] = {}
    for slot in slots:
        p = by_slot.get(slot)
        if p is None:
            errors.append(f"Seat {slot} missing from Tick-1 snapshot")
            continue
        gold = _extract_slot_gold(p)
        observed_gold[slot] = gold
        if gold != int(expected_gold):
            errors.append(f"Seat {slot} Tick-1 gold={gold} != expected {expected_gold}")

        norm_goods = _normalize_slot_goods(p)
        observed_goods[slot] = norm_goods
        if expected_goods:
            p_goods = norm_goods or {}
            for ware, want in expected_goods.items():
                got = int(p_goods.get(str(ware), -1))
                if got != int(want):
                    errors.append(f"Seat {slot} Tick-1 good '{ware}'={got} != expected {want}")

        if team_map is not None and slot in team_map:
            want_team = int(team_map[slot])
            if "team" not in p or p["team"] is None:
                errors.append(f"Seat {slot} missing 'team' field (expected {want_team})")
            elif int(p["team"]) != want_team:
                errors.append(f"Seat {slot} Tick-1 team={p['team']} != expected {want_team}")

        if ai_map is not None and slot in ai_map and ai_map[slot] is not None:
            want_ai = int(ai_map[slot])
            if "current_ai" not in p or p["current_ai"] is None:
                errors.append(f"Seat {slot} missing 'current_ai' field (expected {want_ai})")
            elif int(p["current_ai"]) != want_ai:
                errors.append(
                    f"Seat {slot} Tick-1 current_ai={p['current_ai']} != expected {want_ai}"
                )

    # Symmetry invariant: ALL active seats MUST have identical starting gold and identical
    # starting goods EVEN WHEN `expected_goods` is omitted.
    if len(observed_gold) >= 2:
        gold_values = set(observed_gold.values())
        if len(gold_values) > 1:
            errors.append(f"Asymmetric Tick-1 starting gold across active seats: {observed_gold}")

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

    return Tick1AssertionResult(
        ok=not errors,
        tick=tick,
        errors=tuple(errors),
        observed_gold=observed_gold,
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

        return verify_tick1_resources(
            tick1_snapshot,
            expected_gold=gold_int,
            expected_goods=expected_goods,
            active_slots=active_slots if active_slots is not None else resolved_seats,
            expected_ausgleich=FAIR_AUSGLEICH_VALUE,
            require_frozen_learning=self.freeze_learning,
            expected_teams=slot_teams,
            expected_ai_types=slot_ai_types,
            expected_map=map_name,
            expected_balance_mode=balance_mode,
        )


# ---------------------------------------------------------------------------
# Live Match Record -> MatchOutcome -> Competitive Promotion Production Path
# ---------------------------------------------------------------------------


def match_outcome_from_live_artifacts(
    spec: Any,
    tick1_result: Tick1AssertionResult,
    terminal_eye: Mapping[str, Any],
    *,
    require_game_over: bool = True,
) -> Any:
    """Convert real live match artifacts (`MatchSpec` + Tick-1 audit + terminal `eye.json`)
    into a fail-closed `MatchOutcome` (`metadata={'provenance': 'live', 'simulated': False, 'synthetic': False}`).

    - Preserves scheduled corner ordering in `teams` so `evaluate_competitive_promotion`
      can verify paired corner swaps, mirrored 2v2 blocks, and 3-order FFA4 Latin squares.
    - Refuses failed Tick-1 verification (returns `status='crash'` rather than a valid win).
    - Refuses terminal views missing `game_over=True` when `require_game_over=True`.
    - Computes deterministic 1-based `ranks` for `1v1`, `2v2`, and `ffa4` from surviving lords
      (winner = alive lord(s); eliminated seats ranked by elimination tick / lord HP / score).
    """
    from tools.league.ratings import MatchOutcome

    mode = str(spec.mode)
    seats = tuple(spec.seats)
    players_by_slot: dict[int, Mapping[str, Any]] = {}
    for row in terminal_eye.get("players", ()) or ():
        if isinstance(row, Mapping) and "slot" in row:
            players_by_slot[int(row["slot"])] = row
    duration_ticks = int(terminal_eye.get("tick", 0) or 0)

    # Preserve exact scheduled team/corner ordering from MatchSpec.seats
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

    base_meta: dict[str, Any] = {
        "provenance": "live",
        "simulated": False,
        "synthetic": False,
        "seed": int(spec.seed),
        "tick1_ok": bool(tick1_result.ok),
    }
    parent_bid = getattr(spec, "parent_block_id", None) or str(spec.block_id)

    def _crashed_outcome(reason: str) -> Any:
        meta = dict(base_meta)
        meta["crash_reason"] = reason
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
            status="crash",
            metadata=meta,
            parent_block_id=parent_bid,
        )

    if not tick1_result.ok:
        return _crashed_outcome("tick1_verification_failed")
    if require_game_over and not bool(terminal_eye.get("game_over", False)):
        return _crashed_outcome("missing_game_over")
    if any(int(s.slot) not in players_by_slot for s in seats):
        return _crashed_outcome("missing_scheduled_seat_in_terminal_eye")

    def _seat_score(slot: int) -> tuple[int, int, int, int]:
        row = players_by_slot[slot]
        alive = 1 if bool(row.get("alive", row.get("lord_hp", 0) > 0)) else 0
        lord_hp = int(row.get("lord_hp", 0) or 0)
        elim_tick = int(row.get("eliminated_tick", duration_ticks if alive else 0) or 0)
        score = int(row.get("score", row.get("gold", 0)) or 0)
        return (alive, elim_tick, lord_hp, score)

    group_scores = [
        (
            max(_seat_score(int(s.slot))[0] for s in grp),
            max(_seat_score(int(s.slot))[1] for s in grp),
            sum(_seat_score(int(s.slot))[2] for s in grp),
            sum(_seat_score(int(s.slot))[3] for s in grp),
        )
        for grp in team_groups
    ]
    # Competition ranking (1, 1, 3 on tie; strictly higher score tuple gets rank 1)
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
    live_records: Sequence[tuple[Any, Tick1AssertionResult, Mapping[str, Any]]],
    *,
    expected_schedule: Sequence[Any],
    champion_fingerprints: Mapping[str, Any] | None = None,
    require_game_over: bool = True,
    **gate_kwargs: Any,
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    """Production pipeline: convert live match artifact tuples into `MatchOutcome` records
    and evaluate them through the fail-closed `evaluate_competitive_promotion` gate."""
    from tools.league.hillclimb import evaluate_competitive_promotion

    outcomes = tuple(
        match_outcome_from_live_artifacts(
            spec,
            tick1_res,
            terminal_eye,
            require_game_over=require_game_over,
        )
        for spec, tick1_res, terminal_eye in live_records
    )
    decision = evaluate_competitive_promotion(
        candidate_id=candidate_id,
        incumbent_id=incumbent_id,
        holdout_outcomes=outcomes,
        champion_fingerprints={} if champion_fingerprints is None else champion_fingerprints,
        expected_schedule=expected_schedule,
        **gate_kwargs,
    )
    return outcomes, decision
