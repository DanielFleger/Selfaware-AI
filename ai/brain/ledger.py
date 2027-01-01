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
from collections import OrderedDict
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Mapping, Sequence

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
MAX_FINALIZED_HISTORY: int = 512
_VALID_STATUSES = frozenset({"active", "settled", "cancelled", "expired"})
_DEFENSE_SHARED_CLAIM_ID = "defense_coverage"
_CASTLE_PHASE_SCORE: Mapping[str, float] = MappingProxyType(
    {
        "PROTECT_VITALS": 0.0,
        "SECURE_FRONT": 0.25,
        "ENCLOSE": 0.55,
        "GARRISON": 0.85,
        "EXTEND": 1.0,
    }
)


def priority_order_for_pack(pack: Any | None) -> tuple[str, ...]:
    """Derive resource allocation priority order purely from an `AIPackV2` field profile.

    Never checks hardcoded shipped pack IDs — any custom or authored pack with equivalent
    economic, castle, military, and team parameters receives the exact same ordering.
    Survival categories (`defense`, `lord_guard`) always stay first; `reserve` stays last.
    """
    if pack is None:
        return DEFAULT_PRIORITY_ORDER

    portfolio = getattr(pack, "portfolio", None)
    econ = getattr(pack, "economy", None)
    mil = getattr(pack, "military", None)
    castle = getattr(pack, "castle", None)
    team = getattr(pack, "team", None)
    if econ is None or mil is None or castle is None:
        return DEFAULT_PRIORITY_ORDER

    primary = str(getattr(portfolio, "primary_strategy", "") or "")
    ra = getattr(mil, "role_affinity", None)
    siege_aff = float(getattr(ra, "siege_breach", 0.5)) if ra is not None else 0.5
    offense_aff = (
        max(
            float(getattr(ra, "stealth_strike", 0.3)),
            float(getattr(ra, "fire_raider", 0.3)),
            float(getattr(ra, "mobile_skirmish", 0.3)),
        )
        if ra is not None
        else 0.5
    )

    payback = float(getattr(econ, "payback_max_months", 12.0))
    horizon_m = float(getattr(econ, "growth_horizon_ticks", 9600.0)) / 800.0
    weapon_bias = float(getattr(econ, "weapon_prod_vs_merc_bias", 0.5))
    pop_buf = float(getattr(econ, "pop_buffer", 60.0))
    risk_q = float(getattr(mil, "risk_quantile", 0.5))
    split_bias = float(getattr(mil, "multi_front_split_bias", 0.3))
    def_cov = float(getattr(mil, "defence_chest_coverage", 1.0))

    tower_bias = float(getattr(castle, "tower_investment_bias", 0.5))
    moat_mult = float(getattr(castle, "moat_roi_multiplier", 0.5))
    ring_prio = float(getattr(castle, "granary_ring_priority", 0.5))
    phase_sc = _CASTLE_PHASE_SCORE.get(str(getattr(castle, "target_phase", "")), 0.25)
    tribute_share = float(getattr(team, "tribute_surplus_share", 0.0)) if team is not None else 0.0

    # Pure continuous field scores (0..~3) for the 5 competing discretionary categories.
    scores = {
        "economy": (
            (1.10 if primary == "eco.growth_first" else 0.0)
            + 0.70 * min(1.0, payback / 24.0)
            + 0.45 * min(1.0, horizon_m / 36.0)
            + 0.20 * weapon_bias
            + 0.25 * max(0.0, (pop_buf - 50.0) / 45.0)
            + 0.35 * tribute_share
        ),
        "fortification": (
            (0.45 if primary == "mil.turtle_then_strike" else 0.0)
            + 0.90 * min(1.0, tower_bias / 2.0)
            + 0.75 * min(1.0, moat_mult / 2.5)
            + 0.35 * phase_sc
            + 0.35 * min(1.0, def_cov / 2.0)
        ),
        "siege": (
            0.95 * min(1.0, siege_aff / 2.0)
            + 0.45 * min(1.0, tower_bias / 2.0)
            + 0.25 * weapon_bias
            + 0.20 * min(1.0, def_cov / 2.0)
        ),
        "ring": (
            0.95 * min(1.0, ring_prio / 1.5)
            + 0.45 * min(1.0, moat_mult / 2.5)
            + 0.35 * min(1.0, def_cov / 2.0)
            + 0.30 * tribute_share
            + 0.20 * phase_sc
        ),
        "offense": (
            (1.15 if primary == "mil.raid_race" else 0.0)
            + 0.95 * max(0.0, 1.0 - risk_q)
            + 0.55 * split_bias
            + 0.65 * min(1.0, offense_aff / 2.0)
        ),
    }
    tie_rank = {name: idx for idx, name in enumerate(DEFAULT_PRIORITY_ORDER)}
    ordered_mid = sorted(scores, key=lambda cat: (-scores[cat], tie_rank.get(cat, 99)))
    return ("defense", "lord_guard", *ordered_mid, "reserve")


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
class ReservationToken:
    """Opaque handle returned by transactional `ResourceLedger.reserve(category, ...)`."""

    token_id: str
    category: str
    gold: float = 0.0
    stone: float = 0.0
    wood: float = 0.0
    peasants: int = 0
    allow_below_defense_chest: bool = False
    label: str = ""
    tick: int = 0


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
    defense_chest_floor: float = 0.0
    tribute_spent_gold: float = 0.0


class ResourceLedger:
    """Seat-local per-look resource reservation, transaction & unsettled-spend ledger.

    Distinguishes independent demands (SUMMED) from overlapping shared claims (`shared_claim_id`,
    taking `max()` per group), tracks accepted spending idempotently by `command_id` so mutated
    balances are never double-charged, enforces atomic transactional `reserve(category, ...)` /
    `commit(token, ...)` / `release(token)` with `defense_chest_floor` protection and bounded
    FIFO history (`MAX_FINALIZED_HISTORY = 512`), tracks tribute gold via `record_tribute(gold)`,
    and derives priority ordering purely from pack field profiles (`priority_order_for_pack`).
    """

    def __init__(
        self,
        *,
        gold: float = 0.0,
        stone: float = 0.0,
        wood: float = 0.0,
        peasants: int = 0,
        tick: int = 0,
        defense_chest_floor: float = 0.0,
        max_finalized_history: int = MAX_FINALIZED_HISTORY,
        pack: Any | None = None,
        priority_order: Sequence[str] | None = None,
    ) -> None:
        self.tick: int = int(tick)
        self._observed: dict[str, float] = {
            "gold": float(gold),
            "stone": float(stone),
            "wood": float(wood),
            "peasants": float(peasants),
        }
        self._defense_chest_floor: float = _check_nonneg_finite(
            "defense_chest_floor", defense_chest_floor
        )
        self._max_finalized_history: int = max(1, int(max_finalized_history))
        self._priority_order: tuple[str, ...] = (
            tuple(priority_order) if priority_order is not None else priority_order_for_pack(pack)
        )
        self._reservations: list[Reservation] = []
        self._pending: dict[str, PendingSpend] = {}
        self._finalized_commands: OrderedDict[str, str] = OrderedDict()
        self._active_tokens: dict[str, ReservationToken] = {}
        self._tribute_spent_gold: float = 0.0
        self._look_tribute_gold: float = 0.0
        self._next_res_seq: int = 1
        self._next_tx_seq: int = 1

    @property
    def defense_chest_floor(self) -> float:
        """Gold floor reserved for home defense unless `allow_below_defense_chest=True`."""
        return self._defense_chest_floor

    def set_defense_chest_floor(self, amount: float) -> None:
        """Update the protected defense chest gold floor."""
        self._defense_chest_floor = _check_nonneg_finite("defense_chest_floor", amount)

    @property
    def priority_order(self) -> tuple[str, ...]:
        """Active category priority ordering for `allocate_in_order()`."""
        return self._priority_order

    def set_priority_order_for_pack(self, pack: Any | None) -> tuple[str, ...]:
        """Recompute and store category priority ordering purely from `pack` fields."""
        self._priority_order = priority_order_for_pack(pack)
        return self._priority_order

    @staticmethod
    def priority_order_for_pack(pack: Any | None) -> tuple[str, ...]:
        """Return field-derived priority ordering for `pack` (without hardcoded pack IDs)."""
        return priority_order_for_pack(pack)

    @property
    def tribute_spent_gold(self) -> float:
        """Cumulative tribute gold recorded in the current match epoch."""
        return self._tribute_spent_gold

    @property
    def look_tribute_gold(self) -> float:
        """Tribute gold recorded during the current observation look."""
        return self._look_tribute_gold

    @property
    def finalized_history_size(self) -> int:
        """Current count of finalized command IDs retained in bounded FIFO history."""
        return len(self._finalized_commands)

    def _record_finalized(self, command_id: str, status: str) -> None:
        if command_id in self._finalized_commands:
            self._finalized_commands.move_to_end(command_id)
        self._finalized_commands[command_id] = status
        while len(self._finalized_commands) > self._max_finalized_history:
            self._finalized_commands.popitem(last=False)

    def _prune_inactive_reservations(self) -> None:
        inactive_count = sum(1 for r in self._reservations if r.status != "active")
        if inactive_count <= self._max_finalized_history:
            return
        active = [r for r in self._reservations if r.status == "active"]
        inactive = [r for r in self._reservations if r.status != "active"][
            -self._max_finalized_history :
        ]
        self._reservations = active + inactive

    def begin_look(
        self,
        tick: int,
        *,
        gold: float,
        stone: float,
        wood: float,
        peasants: int,
        clear_ephemeral: bool = True,
        defense_chest_floor: float | None = None,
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
            self._active_tokens.clear()
            self._tribute_spent_gold = 0.0
        self.tick = new_tick
        self._look_tribute_gold = 0.0
        if defense_chest_floor is not None:
            self._defense_chest_floor = _check_nonneg_finite(
                "defense_chest_floor", defense_chest_floor
            )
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
            live_res_ids = {r.reservation_id for r in self._reservations}
            self._active_tokens = {
                tid: tok for tid, tok in self._active_tokens.items() if tid in live_res_ids
            }

    def reserve(
        self,
        reservation: Reservation | str | None = None,
        *,
        category: str | None = None,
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
        allow_below_defense_chest: bool = False,
        label: str = "",
    ) -> Reservation | ReservationToken | None:
        """Reserve resources via either transactional mode or legacy `Reservation` record mode.

        Transactional mode (when positional `category: str` or keyword `category=` is given):
          - Atomically checks projected available `(gold, stone, wood, peasants)` respecting
            `defense_chest_floor` unless `allow_below_defense_chest=True`.
          - Deducts projected amounts immediately and returns a `ReservationToken`, or returns
            `None` if insufficient (never double-spending or over-committing!).

        Legacy mode (`Reservation` instance or keyword `purpose=`):
          - Adds a `Reservation` record unconditionally and returns it (100% backward compatible).
        """
        if isinstance(reservation, str) or category is not None:
            cat = reservation if isinstance(reservation, str) else str(category)
            return self._reserve_transaction(
                cat,
                gold=gold,
                wood=wood,
                stone=stone,
                peasants=peasants,
                allow_below_defense_chest=allow_below_defense_chest,
                label=label,
                priority=priority,
                expires_at=expires_at,
            )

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

    def _reserve_transaction(
        self,
        category: str,
        *,
        gold: float = 0.0,
        wood: float = 0.0,
        stone: float = 0.0,
        peasants: int = 0,
        allow_below_defense_chest: bool = False,
        label: str = "",
        priority: int | float = 0,
        expires_at: int | None = None,
    ) -> ReservationToken | None:
        if not category or not isinstance(category, str):
            raise ValueError("Transaction category must be a non-empty string")
        req_gold = _check_nonneg_finite("gold", gold)
        req_wood = _check_nonneg_finite("wood", wood)
        req_stone = _check_nonneg_finite("stone", stone)
        req_peasants = _check_nonneg_int("peasants", peasants)

        # Check projected availability across all four resources atomically.
        # Normal transactions respect `defense_chest_floor` + `defense_coverage` + `lord_guard`
        # reservations; documented survival/emergency exceptions (`allow_below_defense_chest=True`)
        # may dip below the defense chest floor while STILL respecting physical spendable funds
        # (`observed - unsettled - active non-defense holds`) so double-spending is impossible.
        if req_gold > 0.0:
            if allow_below_defense_chest:
                avail_gold = (
                    self.observed("gold")
                    - self.unsettled("gold")
                    - self.reserved(
                        "gold",
                        exclude_shared_claim_id=_DEFENSE_SHARED_CLAIM_ID,
                        include_defense_floor=False,
                    )
                )
            else:
                avail_gold = self.raw_available("gold", include_defense_floor=True)
            if avail_gold + 1e-9 < req_gold:
                return None
        if req_stone > 0.0 and self.raw_available("stone") + 1e-9 < req_stone:
            return None
        if req_wood > 0.0 and self.raw_available("wood") + 1e-9 < req_wood:
            return None
        if req_peasants > 0 and self.raw_available("peasants") + 1e-9 < float(req_peasants):
            return None

        tok_id = f"tx_{self._next_tx_seq}"
        self._next_tx_seq += 1
        token = ReservationToken(
            token_id=tok_id,
            category=category,
            gold=req_gold,
            stone=req_stone,
            wood=req_wood,
            peasants=req_peasants,
            allow_below_defense_chest=bool(allow_below_defense_chest),
            label=str(label),
            tick=self.tick,
        )
        res = Reservation(
            purpose=category,
            priority=priority,
            gold=req_gold,
            stone=req_stone,
            wood=req_wood,
            peasants=req_peasants,
            shared_claim_id=None,
            pending_command_id=None,
            expires_at=expires_at,
            status="active",
            reservation_id=tok_id,
        )
        self._reservations.append(res)
        self._active_tokens[tok_id] = token
        return token

    def commit(
        self,
        token: ReservationToken,
        *,
        actual_gold: float | None = None,
        actual_wood: float | None = None,
        actual_stone: float | None = None,
        actual_peasants: int | None = None,
        balance_already_deducted: bool = False,
        expires_at: int | None = None,
    ) -> bool:
        """Commit an active transactional `ReservationToken`, settling accepted spend in bounded history.

        When partial batch acceptance uses less than reserved (`actual_* < token.*`), the unused
        delta is immediately refunded back into projected available resources. Idempotent on
        already-committed or already-released tokens (returns `False`).
        """
        if not isinstance(token, ReservationToken):
            raise TypeError("commit() requires a ReservationToken returned by reserve()")
        active_tok = self._active_tokens.pop(token.token_id, None)
        if active_tok is None:
            return False

        spent_gold = (
            active_tok.gold
            if actual_gold is None
            else _check_nonneg_finite("actual_gold", actual_gold)
        )
        spent_wood = (
            active_tok.wood
            if actual_wood is None
            else _check_nonneg_finite("actual_wood", actual_wood)
        )
        spent_stone = (
            active_tok.stone
            if actual_stone is None
            else _check_nonneg_finite("actual_stone", actual_stone)
        )
        spent_peasants = (
            active_tok.peasants
            if actual_peasants is None
            else _check_nonneg_int("actual_peasants", actual_peasants)
        )

        # Close the reservation hold so any unused delta is immediately released.
        self._reservations = [
            replace(r, status="settled") if r.reservation_id == active_tok.token_id else r
            for r in self._reservations
        ]
        self._prune_inactive_reservations()

        # Record the actual accepted spend in unsettled pending spends (or immediately settled if
        # observed balance was already mutated), and track `token_id` in bounded finalized history.
        has_actual_spend = (
            spent_gold > 0.0 or spent_wood > 0.0 or spent_stone > 0.0 or spent_peasants > 0
        )
        if has_actual_spend and not balance_already_deducted:
            self._pending[active_tok.token_id] = PendingSpend(
                command_id=active_tok.token_id,
                purpose=active_tok.category,
                gold=spent_gold,
                stone=spent_stone,
                wood=spent_wood,
                peasants=spent_peasants,
                issued_at=self.tick,
                expires_at=expires_at,
                status="pending",
            )
        self._record_finalized(active_tok.token_id, "settled")
        return True

    def release(self, token: ReservationToken) -> bool:
        """Roll back a rejected/failed transactional `ReservationToken`, restoring working budget."""
        if not isinstance(token, ReservationToken):
            raise TypeError("release() requires a ReservationToken returned by reserve()")
        active_tok = self._active_tokens.pop(token.token_id, None)
        if active_tok is None:
            return False
        self._reservations = [
            replace(r, status="cancelled") if r.reservation_id == active_tok.token_id else r
            for r in self._reservations
        ]
        self._prune_inactive_reservations()
        self._record_finalized(active_tok.token_id, "cancelled")
        return True

    def record_tribute(
        self,
        gold: float,
        *,
        command_id: str | None = None,
        balance_already_deducted: bool = False,
        expires_at: int | None = None,
    ) -> PendingSpend:
        """Track sent allied tribute as spent gold so income & ledger projections never lose it."""
        amt = _check_nonneg_finite("gold", gold)
        if command_id is None:
            cmd_id = f"tribute_{self._next_tx_seq}"
            self._next_tx_seq += 1
        else:
            cmd_id = str(command_id)
        already_recorded = cmd_id in self._pending or cmd_id in self._finalized_commands
        spend = self.record_spend(
            cmd_id,
            purpose="tribute",
            gold=amt,
            expires_at=expires_at,
            balance_already_deducted=balance_already_deducted,
        )
        if not already_recorded and amt > 0.0:
            self._tribute_spent_gold += amt
            self._look_tribute_gold += amt
        return spend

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
            self._record_finalized(command_id, "settled")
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
            self._record_finalized(command_id, "expired")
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
        self._prune_inactive_reservations()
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
        self._record_finalized(command_id, "settled")
        return changed

    def cancel(self, command_id: str) -> bool:
        """Idempotently cancel `command_id`, immediately releasing its pending spend & reservation."""
        changed = False
        if command_id in self._pending:
            del self._pending[command_id]
            changed = True
        if self._transition_command_reservations(command_id, "cancelled") > 0:
            changed = True
        self._record_finalized(command_id, "cancelled")
        return changed

    def expire(self, tick: int) -> int:
        """Expire all active reservations and pending spends with `expires_at <= tick`."""
        now = int(tick)
        expired = 0
        updated: list[Reservation] = []
        for res in self._reservations:
            if res.status == "active" and res.expires_at is not None and now >= res.expires_at:
                updated.append(replace(res, status="expired"))
                if res.reservation_id in self._active_tokens:
                    del self._active_tokens[res.reservation_id]
                    self._record_finalized(res.reservation_id, "expired")
                if (
                    res.pending_command_id is not None
                    and res.pending_command_id not in self._finalized_commands
                ):
                    self._record_finalized(res.pending_command_id, "expired")
                expired += 1
            else:
                updated.append(res)
        self._reservations = updated
        self._prune_inactive_reservations()

        for cmd_id in list(self._pending):
            sp = self._pending[cmd_id]
            if sp.expires_at is not None and now >= sp.expires_at:
                del self._pending[cmd_id]
                if cmd_id not in self._finalized_commands:
                    self._record_finalized(cmd_id, "expired")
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
        include_defense_floor: bool = True,
    ) -> float:
        """Total active reservations for `resource`:
        independent claims (`shared_claim_id is None`) SUM, while overlapping shared claims
        sharing a `shared_claim_id` contribute `max(group)` per group. When `resource == "gold"`
        and `include_defense_floor=True`, `defense_chest_floor` participates in the shared
        `defense_coverage` group so it is never double-counted with defense chest claims."""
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
        if (
            resource == "gold"
            and include_defense_floor
            and self._defense_chest_floor > 0.0
            and exclude_shared_claim_id != _DEFENSE_SHARED_CLAIM_ID
        ):
            prev_def = shared_max.get(_DEFENSE_SHARED_CLAIM_ID, 0.0)
            if self._defense_chest_floor > prev_def:
                shared_max[_DEFENSE_SHARED_CLAIM_ID] = self._defense_chest_floor
        return indep + sum(shared_max.values())

    def raw_available(
        self,
        resource: str,
        *,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
        include_defense_floor: bool = True,
    ) -> float:
        """Signed (unclamped) available balance: `observed - unsettled - reserved`."""
        return (
            self.observed(resource)
            - self.unsettled(resource)
            - self.reserved(
                resource,
                exclude_purpose=exclude_purpose,
                exclude_shared_claim_id=exclude_shared_claim_id,
                include_defense_floor=include_defense_floor,
            )
        )

    def available(
        self,
        resource: str,
        *,
        clamp: bool = True,
        exclude_purpose: str | None = None,
        exclude_shared_claim_id: str | None = None,
        include_defense_floor: bool = True,
    ) -> float:
        """Available balance for `resource` (clamped >= 0 by default; set `clamp=False` for raw signed)."""
        raw = self.raw_available(
            resource,
            exclude_purpose=exclude_purpose,
            exclude_shared_claim_id=exclude_shared_claim_id,
            include_defense_floor=include_defense_floor,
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
        allow_below_defense_chest: bool = False,
    ) -> bool:
        """True iff available balances cover the requested cost across all four resources."""
        need = {
            "gold": float(gold),
            "stone": float(stone),
            "wood": float(wood),
            "peasants": float(peasants),
        }
        for r, amt in need.items():
            if amt <= 0.0:
                continue
            if r == "gold" and allow_below_defense_chest:
                avail = self.raw_available(
                    "gold",
                    exclude_purpose=exclude_purpose,
                    exclude_shared_claim_id=_DEFENSE_SHARED_CLAIM_ID,
                    include_defense_floor=False,
                )
            else:
                avail = self.raw_available(
                    r,
                    exclude_purpose=exclude_purpose,
                    exclude_shared_claim_id=exclude_shared_claim_id,
                    include_defense_floor=True,
                )
            if avail < amt:
                return False
        return True

    def allocate_in_order(
        self,
        requests: Sequence[Reservation],
        priority_order: Sequence[str] | None = None,
        *,
        pack: Any | None = None,
        commit: bool = False,
    ) -> tuple[list[Reservation], list[Reservation]]:
        """Allocate `requests` in personality-defined `priority_order` (then descending `priority`,
        then original request order). When `pack` is provided and `priority_order` is None,
        derives ordering purely from `pack` fields via `priority_order_for_pack(pack)`.

        Accounts cleanly for both independent demands (SUM) and shared-claim incremental deltas
        (`max(existing_group, req) - existing_group`). Returns `(granted, denied)`. When
        `commit=True`, commits all `granted` reservations into this ledger."""
        if priority_order is not None:
            order = tuple(priority_order)
        elif pack is not None:
            order = priority_order_for_pack(pack)
        else:
            order = self._priority_order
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
        if self._defense_chest_floor > 0.0:
            grp = shared_peaks.setdefault(_DEFENSE_SHARED_CLAIM_ID, {r: 0.0 for r in RESOURCES})
            if self._defense_chest_floor > grp["gold"]:
                grp["gold"] = self._defense_chest_floor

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
                    granted.append(self.reserve(req))  # type: ignore[arg-type]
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
            defense_chest_floor=self._defense_chest_floor,
            tribute_spent_gold=self._tribute_spent_gold,
        )
