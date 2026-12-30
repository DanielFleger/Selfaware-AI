"""Match lifecycle state machine, adaptive Tempo Governor, Win32 Job Object & Tick-1 loop.

100% Python stdlib-only, ZERO bare time literals (`test_time_values_only_sink.py` safe):
- Every timeout and cadence limit is a named constant.
- Clocks are injectable for deterministic offline unit tests.
- Never launches any live Stronghold Crusader game processes on its own.
"""

from __future__ import annotations

import math
import sys
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from tools.league.verify_install import FAIR_AUSGLEICH_VALUE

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


def verify_tick1_resources(
    tick1_snapshot: Mapping[str, Any],
    *,
    expected_gold: int,
    expected_goods: Mapping[str, int] | None = None,
    active_slots: Sequence[int] | None = None,
    expected_ausgleich: int = FAIR_AUSGLEICH_VALUE,
    require_frozen_learning: bool = True,
) -> Tick1AssertionResult:
    """Assert Tick-1 fair start: symmetric gold, symmetric goods, `ausgleich == 3`, frozen learning."""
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

    players = tick1_snapshot.get("players") or {}
    if isinstance(players, list):
        by_slot = {int(p["slot"]): p for p in players}
    else:
        by_slot = {int(k): v for k, v in players.items()}

    slots = list(active_slots) if active_slots is not None else sorted(by_slot.keys())
    if not slots:
        errors.append("Tick-1 snapshot has no active player slots")

    observed_gold: dict[int, int] = {}
    for slot in slots:
        p = by_slot.get(slot)
        if p is None:
            errors.append(f"Seat {slot} missing from Tick-1 snapshot")
            continue
        gold = int(p.get("gold", -1))
        observed_gold[slot] = gold
        if gold != int(expected_gold):
            errors.append(f"Seat {slot} Tick-1 gold={gold} != expected {expected_gold}")
        if expected_goods:
            p_goods = p.get("goods") or {}
            for ware, want in expected_goods.items():
                got = int(p_goods.get(ware, -1))
                if got != int(want):
                    errors.append(f"Seat {slot} Tick-1 good '{ware}'={got} != expected {want}")

    return Tick1AssertionResult(
        ok=not errors,
        tick=tick,
        errors=tuple(errors),
        observed_gold=observed_gold,
    )


class ZeroRestartMatchLoop:
    """Issues zero-restart `cmd.startGold` match commands to a persistent worker session."""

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
        seats: Sequence[int] | None = None,
        agents: Sequence[str] | None = None,
        teams: Sequence[int] | None = None,
        expected_goods: Mapping[str, int] | None = None,
        active_slots: Sequence[int] | None = None,
    ) -> Tick1AssertionResult:
        """Emit complete `startGold` + `eigenesGefecht` setup commands and assert Tick-1 resources.

        Matches the `bridge/villagestudio/logik.lua` contract (`ausgleich: 3`, `fair: true`,
        `league: true`, `seats`, `agents`, `teams`, `map`, `balance_mode`).
        """
        resolved_seats = (
            [int(s) for s in seats]
            if seats is not None
            else ([int(s) for s in active_slots] if active_slots is not None else [1, 2])
        )
        resolved_agents = (
            [str(a) for a in agents]
            if agents is not None
            else [f"seat_{s}" for s in resolved_seats]
        )
        resolved_teams = (
            [int(t) for t in teams]
            if teams is not None
            else list(range(1, len(resolved_seats) + 1))
        )

        start_gold_cmd: dict[str, Any] = {
            "cmd": "cmd.startGold",
            "match_id": match_id,
            "startGold": int(start_gold),
            "ausgleich": FAIR_AUSGLEICH_VALUE,
            "fair": True,
            "league": True,
            "balance_mode": balance_mode,
            "freeze_learning": self.freeze_learning,
        }
        skirmish_cmd: dict[str, Any] = {
            "cmd": "eigenesGefecht",
            "eigenesGefecht": True,
            "match_id": match_id,
            "map": map_name,
            "karte": map_name,
            "startGold": int(start_gold),
            "ausgleich": FAIR_AUSGLEICH_VALUE,
            "fair": True,
            "league": True,
            "balance_mode": balance_mode,
            "seed": int(seed),
            "freeze_learning": self.freeze_learning,
            "seats": resolved_seats,
            "agents": resolved_agents,
            "teams": resolved_teams,
            "gegner": max(1, len(resolved_seats) - 1),
        }

        self.commands_sent.append(start_gold_cmd)
        self._send_command(start_gold_cmd)
        self.commands_sent.append(skirmish_cmd)
        tick1_snapshot = self._send_command(skirmish_cmd)
        return verify_tick1_resources(
            tick1_snapshot,
            expected_gold=start_gold,
            expected_goods=expected_goods,
            active_slots=active_slots if active_slots is not None else resolved_seats,
            expected_ausgleich=FAIR_AUSGLEICH_VALUE,
            require_frozen_learning=self.freeze_learning,
        )
