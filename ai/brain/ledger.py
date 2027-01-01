"""Unified seat-local per-look resource reservation ledger (Wave 10).

Eliminates the two classic multi-subsystem budget bugs:
  1. Using `max()` across independent demands (e.g. stone for siege reload + barracks + bastion +
     blacksmith MUST SUM rather than take `max()`, otherwise the castle overspends!).
  2. Double-charging mutated observed balance + unsettled pending spending, or double-reserving
     overlapping defense coverage (e.g. `watch_chest` + `lord_guard` sharing the same defenders
     via a common `shared_claim_id` take `max()` within that group!).

Exact availability invariant:
    raw_available(r) = observed(r)
                     - unsettled_accepted_spending(r)
                     - sum(independent_active_reservations(r))
                     - sum(max(group(r)) for each shared_claim_id group)
    available(r)     = max(0.0, raw_available(r))

Pure, seat-local, balance-agnostic, immutable-snapshot-friendly — ZERO game I/O, ZERO global state.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Mapping, Sequence

RESOURCES: tuple[str, ...] = ("gold", "stone", "wood", "peasants")
DEFAULT_PRIORITY_ORDER: tuple[str, ...] = (
    "defense",
    "lord_guard",
    "economy",
    "siege",
    "fortification",
    "ring",
    "offense",
    "reserve",
)
_VALID_STATUSES = frozenset({"active", "settled", "cancelled", "expired"})


def _check_nonneg_finite(name: str, value: float | int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} must be non-negative, got {value!r}")
    return float(value)


def _check_nonneg_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite integer, got {value!r}")
    ival = int(value)
    if ival < 0 or ival != value:
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return ival


@dataclass(frozen=True)
class Reservation:
    """Immutable resource reservation record for one subsystem or shared claim group."""

    purpose: str
    priority: int | float = 0
    gold: float = 0.0
    stone: float = 0.0
    wood: float = 0.0
    peasants: int = 0
    shared_claim_id: str | None = None
    pending_command_id: str | None = None
    expires_at: int | None = None
    status: str = "active"
    reservation_id: str = ""

    def __post_init__(self) -> None:
        if not self.purpose:
            raise ValueError("Reservation.purpose must be a non-empty string")
        if self.status not in _VALID_STATUSES:
            raise ValueError(f"Reservation.status must be one of {sorted(_VALID_STATUSES)}")
        object.__setattr__(self, "gold", _check_nonneg_finite("gold", self.gold))
        object.__setattr__(self, "stone", _check_nonneg_finite("stone", self.stone))
        object.__setattr__(self, "wood", _check_nonneg_finite("wood", self.wood))
        object.__setattr__(self, "peasants", _check_nonneg_int("peasants", self.peasants))

    def amount(self, resource: str) -> float:
        if resource == "gold":
            return self.gold
        if resource == "stone":
            return self.stone
        if resource == "wood":
            return self.wood
        if resource == "peasants":
            return float(self.peasants)
        raise KeyError(f"Unknown resource {resource!r}; expected one of {RESOURCES}")


@dataclass(frozen=True)
class PendingSpend:
    """Accepted-but-unsettled command spending tracked idempotently by `command_id`."""

    command_id: str
    purpose: str = ""
    gold: float = 0.0
    stone: float = 0.0
    wood: float = 0.0
    peasants: int = 0
    issued_at: int = 0
    expires_at: int | None = None
    status: str = "pending"

    def __post_init__(self) -> None:
        if not self.command_id:
            raise ValueError("PendingSpend.command_id must be non-empty")
        object.__setattr__(self, "gold", _check_nonneg_finite("gold", self.gold))
        object.__setattr__(self, "stone", _check_nonneg_finite("stone", self.stone))
        object.__setattr__(self, "wood", _check_nonneg_finite("wood", self.wood))
        object.__setattr__(self, "peasants", _check_nonneg_int("peasants", self.peasants))

    def amount(self, resource: str) -> float:
        if resource == "gold":
            return self.gold
        if resource == "stone":
            return self.stone
        if resource == "wood":
            return self.wood
        if resource == "peasants":
            return float(self.peasants)
        raise KeyError(f"Unknown resource {resource!r}; expected one of {RESOURCES}")


@dataclass(frozen=True)
class LedgerSnapshot:
    """Completely immutable snapshot of a `ResourceLedger` at one observation tick."""

    tick: int
    observed: Mapping[str, float]
    unsettled_spending: Mapping[str, float]
    reserved: Mapping[str, float]
    available: Mapping[str, float]
    raw_available: Mapping[str, float]
    reservations: tuple[Reservation, ...]
    pending_spends: tuple[PendingSpend, ...]


class ResourceLedger:
    """Seat-local per-look resource reservation & unsettled-spend ledger.

    Distinguishes independent demands (SUMMED) from overlapping shared claims (`shared_claim_id`,
    taking `max()` per group), tracks accepted spending idempotently by `command_id` so mutated
    balances are never double-charged, includes `lord_guard` as a first-class reservation, and
    supports personality-ordered priority allocation via `allocate_in_order()`.
    """

    def __init__(
        self,
        *,
        gold: float = 0.0,
        stone: float = 0.0,
        wood: float = 0.0,
        peasants: int = 0,
        tick: int = 0,
    ) -> None:
        self.tick: int = int(tick)
        self._observed: dict[str, float] = {
            "gold": float(gold),
            "stone": float(stone),
            "wood": float(wood),
            "peasants": float(peasants),
        }
        self._reservations: list[Reservation] = []
        self._pending: dict[str, PendingSpend] = {}
        self._finalized_commands: dict[str, str] = {}
        self._next_res_seq: int = 1

    def begin_look(
        self,
        tick: int,
        *,
        gold: float,
        stone: float,
        wood: float,
        peasants: int,
        clear_ephemeral: bool = True,
    ) -> None:
        """Refresh observed balances for a new look tick.

        Handles tick rewinds cleanly (clearing stale state), expires past-deadline reservations and
        pending spends, and clears look-scoped (`pending_command_id is None`) reservations when
        `clear_ephemeral=True` while preserving unsettled pending command records."""
        new_tick = int(tick)
        if new_tick < self.tick:
            self._reservations.clear()
            self._pending.clear()
            self._finalized_commands.clear()
        self.tick = new_tick
        self._observed = {
            "gold": float(gold),
            "stone": float(stone),
            "wood": float(wood),
            "peasants": float(peasants),
        }
        self.expire(new_tick)
        if clear_ephemeral:
            self._reservations = [
                r
                for r in self._reservations
                if r.status == "active" and r.pending_command_id is not None
            ]

    def reserve(
        self,
        reservation: Reservation | None = None,
        *,
        purpose: str = "",
        priority: int | float = 0,
        gold: float = 0.0,
        stone: float = 0.0,
        wood: float = 0.0,
        peasants: int = 0,
        shared_claim_id: str | None = None,
        pending_command_id: str | None = None,
        expires_at: int | None = None,
        status: str = "active",
        reservation_id: str = "",
    ) -> Reservation:
        """Add a `Reservation` (passed directly or constructed from keyword arguments)."""
        if reservation is None:
            reservation = Reservation(
                purpose=purpose,
                priority=priority,
                gold=gold,
                stone=stone,
                wood=wood,
                peasants=peasants,
                shared_claim_id=shared_claim_id,
                pending_command_id=pending_command_id,
                expires_at=expires_at,
                status=status,
                reservation_id=reservation_id,
            )
        if not reservation.reservation_id:
            rid = f"res_{self._next_res_seq}"
            self._next_res_seq += 1
            reservation = replace(reservation, reservation_id=rid)

        cmd_id = reservation.pending_command_id
        if cmd_id is not None and cmd_id in self._finalized_commands:
            final_status = self._finalized_commands[cmd_id]
            return replace(reservation, status=final_status)
        if reservation.expires_at is not None and self.tick >= reservation.expires_at:
            reservation = replace(reservation, status="expired")
        self._reservations.append(reservation)
        return reservation

    def record_spend(
        self,
        command_id: str,
        *,
        purpose: str = "",
        gold: float = 0.0,
        stone: float = 0.0,
        wood: float = 0.0,
        peasants: int = 0,
        expires_at: int | None = None,
        balance_already_deducted: bool = False,
    ) -> PendingSpend:
        """Record accepted spending for `command_id` idempotently.

        - Repeated calls with the same `command_id` are strict no-ops (never double-charge!).
        - If `balance_already_deducted=True` (caller already decremented the observed balance
          in-place during this look), marks `command_id` settled immediately without ALSO charging
          `unsettled_spending` (prevents balance-mutation + `_tick_spent` double-deduction!)."""
        if command_id in self._pending:
            return self._pending[command_id]
        if command_id in self._finalized_commands:
            return PendingSpend(
                command_id=command_id,
                purpose=purpose,
                gold=gold,
                stone=stone,
                wood=wood,
                peasants=peasants,
                issued_at=self.tick,
                expires_at=expires_at,
                status=self._finalized_commands[command_id],
            )
        if balance_already_deducted:
            spend = PendingSpend(
                command_id=command_id,
                purpose=purpose,
                gold=gold,
                stone=stone,
                wood=wood,
                peasants=peasants,
                issued_at=self.tick,
                expires_at=expires_at,
                status="settled",
            )
            self._finalized_commands[command_id] = "settled"
            self._transition_command_reservations(command_id, "settled")
            return spend
        status = "expired" if (expires_at is not None and self.tick >= expires_at) else "pending"
        spend = PendingSpend(
            command_id=command_id,
            purpose=purpose,
            gold=gold,
            stone=stone,
            wood=wood,
            peasants=peasants,
            issued_at=self.tick,
            expires_at=expires_at,
            status=status,
        )
        if status == "pending":
            self._pending[command_id] = spend
        else:
            self._finalized_commands[command_id] = "expired"
        return spend

    def _transition_command_reservations(self, command_id: str, new_status: str) -> int:
        changed = 0
        updated: list[Reservation] = []
        for res in self._reservations:
            if res.pending_command_id == command_id and res.status == "active":
                updated.append(replace(res, status=new_status))
                changed += 1
            else:
                updated.append(res)
        self._reservations = updated
        return changed

    def settle(self, command_id: str) -> bool:
        """Idempotently settle `command_id` once reflected in observed balances.

        Returns True iff an active pending spend or reservation transitioned to `"settled"`."""
        changed = False
        if command_id in self._pending:
            del self._pending[command_id]
            changed = True
        if self._transition_command_reservations(command_id, "settled") > 0:
            changed = True
        self._finalized_commands[command_id] = "settled"
        return changed

    def cancel(self, command_id: str) -> bool:
        """Idempotently cancel `command_id`, immediately releasing its pending spend & reservation."""
        changed = False
        if command_id in self._pending:
            del self._pending[command_id]
            changed = True
        if self._transition_command_reservations(command_id, "cancelled") > 0:
            changed = True
        self._finalized_commands[command_id] = "cancelled"
        return changed

    def expire(self, tick: int) -> int:
        """Expire all active reservations and pending spends with `expires_at <= tick`."""
        now = int(tick)
        expired = 0
        updated: list[Reservation] = []
        for res in self._reservations:
            if res.status == "active" and res.expires_at is not None and now >= res.expires_at:
                updated.append(replace(res, status="expired"))
                if res.pending_command_id is not None:
                    self._finalized_commands.setdefault(res.pending_command_id, "expired")
                expired += 1
            else:
                updated.append(res)
        self._reservations = updated

        for cmd_id in list(self._pending):
            sp = self._pending[cmd_id]
            if sp.expires_at is not None and now >= sp.expires_at:
                del self._pending[cmd_id]
                self._finalized_commands.setdefault(cmd_id, "expired")
                expired += 1
        return expired

    def _active_reservations(
        self,
        *,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
    ) -> list[Reservation]:
        active: list[Reservation] = []
        for res in self._reservations:
            if res.status != "active":
                continue
            if res.expires_at is not None and self.tick >= res.expires_at:
                continue
            # Never double-charge a command already accounted for in `self._pending`!
            if res.pending_command_id is not None and res.pending_command_id in self._pending:
                continue
            if exclude_purpose is not None and res.purpose == exclude_purpose:
                continue
            if (
                exclude_shared_claim_id is not None
                and res.shared_claim_id == exclude_shared_claim_id
            ):
                continue
            active.append(res)
        return active

    def observed(self, resource: str) -> float:
        if resource not in self._observed:
            raise KeyError(f"Unknown resource {resource!r}; expected one of {RESOURCES}")
        return self._observed[resource]

    def unsettled(self, resource: str) -> float:
        if resource not in self._observed:
            raise KeyError(f"Unknown resource {resource!r}; expected one of {RESOURCES}")
        return sum(
            sp.amount(resource)
            for sp in self._pending.values()
            if sp.status == "pending" and (sp.expires_at is None or self.tick < sp.expires_at)
        )

    def reserved(
        self,
        resource: str,
        *,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
    ) -> float:
        """Total active reservations for `resource`:
        independent claims (`shared_claim_id is None`) SUM, while overlapping shared claims
        sharing a `shared_claim_id` contribute `max(group)` per group."""
        if resource not in self._observed:
            raise KeyError(f"Unknown resource {resource!r}; expected one of {RESOURCES}")
        indep = 0.0
        shared_max: dict[str, float] = {}
        for res in self._active_reservations(
            exclude_purpose=exclude_purpose,
            exclude_shared_claim_id=exclude_shared_claim_id,
        ):
            amt = res.amount(resource)
            if res.shared_claim_id is None:
                indep += amt
            else:
                gid = res.shared_claim_id
                prev = shared_max.get(gid, 0.0)
                if amt > prev:
                    shared_max[gid] = amt
        return indep + sum(shared_max.values())

    def raw_available(
        self,
        resource: str,
        *,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
    ) -> float:
        """Signed (unclamped) available balance: `observed - unsettled - reserved`."""
        return (
            self.observed(resource)
            - self.unsettled(resource)
            - self.reserved(
                resource,
                exclude_purpose=exclude_purpose,
                exclude_shared_claim_id=exclude_shared_claim_id,
            )
        )

    def available(
        self,
        resource: str,
        *,
        clamp: bool = True,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
    ) -> float:
        """Available balance for `resource` (clamped >= 0 by default; set `clamp=False` for raw signed)."""
        raw = self.raw_available(
            resource,
            exclude_purpose=exclude_purpose,
            exclude_shared_claim_id=exclude_shared_claim_id,
        )
        return max(0.0, raw) if clamp else raw

    def can_afford(
        self,
        *,
        gold: float = 0.0,
        stone: float = 0.0,
        wood: float = 0.0,
        peasants: int = 0,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
    ) -> bool:
        """True iff available balances cover the requested cost across all four resources."""
        need = {
            "gold": float(gold),
            "stone": float(stone),
            "wood": float(wood),
            "peasants": float(peasants),
        }
        return all(
            self.raw_available(
                r,
                exclude_purpose=exclude_purpose,
                exclude_shared_claim_id=exclude_shared_claim_id,
            )
            >= amt
            for r, amt in need.items()
            if amt > 0.0
        )

    def allocate_in_order(
        self,
        requests: Sequence[Reservation],
        priority_order: Sequence[str] | None = None,
        *,
        commit: bool = False,
    ) -> tuple[list[Reservation], list[Reservation]]:
        """Allocate `requests` in personality-defined `priority_order` (then descending `priority`,
        then original request order).

        Accounts cleanly for both independent demands (SUM) and shared-claim incremental deltas
        (`max(existing_group, req) - existing_group`). Returns `(granted, denied)`. When
        `commit=True`, commits all `granted` reservations into this ledger."""
        order = tuple(priority_order) if priority_order is not None else DEFAULT_PRIORITY_ORDER
        rank_map = {purpose: idx for idx, purpose in enumerate(order)}
        fallback_rank = len(order)

        indexed = list(enumerate(requests))
        indexed.sort(
            key=lambda pair: (
                rank_map.get(pair[1].purpose, fallback_rank),
                -float(pair[1].priority),
                pair[0],
            )
        )

        # Track remaining raw availability & current shared-claim group peaks incrementally.
        rem = {r: self.raw_available(r) for r in RESOURCES}
        shared_peaks: dict[str, dict[str, float]] = {}
        for res in self._active_reservations():
            if res.shared_claim_id is not None:
                grp = shared_peaks.setdefault(res.shared_claim_id, {r: 0.0 for r in RESOURCES})
                for r in RESOURCES:
                    amt = res.amount(r)
                    if amt > grp[r]:
                        grp[r] = amt

        granted: list[Reservation] = []
        denied: list[Reservation] = []

        for _idx, req in indexed:
            if req.status != "active" or (
                req.expires_at is not None and self.tick >= req.expires_at
            ):
                denied.append(req)
                continue
            deltas = {}
            for r in RESOURCES:
                amt = req.amount(r)
                if req.shared_claim_id is None:
                    deltas[r] = amt
                else:
                    prev = shared_peaks.get(req.shared_claim_id, {}).get(r, 0.0)
                    deltas[r] = max(0.0, amt - prev)
            if all(rem[r] >= deltas[r] for r in RESOURCES if deltas[r] > 0.0):
                for r in RESOURCES:
                    rem[r] -= deltas[r]
                if req.shared_claim_id is not None:
                    grp = shared_peaks.setdefault(req.shared_claim_id, {r: 0.0 for r in RESOURCES})
                    for r in RESOURCES:
                        amt = req.amount(r)
                        if amt > grp[r]:
                            grp[r] = amt
                if commit:
                    granted.append(self.reserve(req))
                else:
                    granted.append(req)
            else:
                denied.append(req)

        return granted, denied

    def snapshot(self) -> LedgerSnapshot:
        """Return an immutable `LedgerSnapshot` safe for telemetry, debugging, or downstream reads."""
        obs = MappingProxyType(dict(self._observed))
        unsettled_map = MappingProxyType({r: self.unsettled(r) for r in RESOURCES})
        reserved_map = MappingProxyType({r: self.reserved(r) for r in RESOURCES})
        raw_map = MappingProxyType(
            {r: obs[r] - unsettled_map[r] - reserved_map[r] for r in RESOURCES}
        )
        avail_map = MappingProxyType({r: max(0.0, raw_map[r]) for r in RESOURCES})
        return LedgerSnapshot(
            tick=self.tick,
            observed=obs,
            unsettled_spending=unsettled_map,
            reserved=reserved_map,
            available=avail_map,
            raw_available=raw_map,
            reservations=tuple(self._reservations),
            pending_spends=tuple(self._pending.values()),
        )
