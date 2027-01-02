"""Branch-point A/B decision replayer (#426): compare OLD vs NEW AI at the exact same tick.

Given any recorded match (`lives`, `data/research/matches/`, `eye.json`) and a target tick `T`,
extracts the exact `StateSnapshot` at tick `T`, runs two decision policies (`old` vs `new`) on
that identical state, and places predicted losses, chosen orders, targets, recruitment, siege,
and net gold effects side-by-side in a structured delta table.
"""

from __future__ import annotations

import importlib
import json
import math
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from ai.brain import situation as sit
from ai.brain import units
from ai.proof.faults import (
    ARMOURY_BT,
    ASSASSIN,
    BARRACKS_BT,
    BARRACKS_UNITS,
    GATEHOUSES,
    KEEPS,
    LORD,
    MELEE_UNITS,
    MERC_UNITS,
    OFFENSIVE_SIEGE,
    RANGED_UNITS,
    RECRUIT_BUILDINGS,
    SIEGE_UNITS,
    SLAVE,
    TOWERS,
    apart,
    building_gold_value,
    unit_gold_value,
)
from ai.proof.recording import MatchTrace, StateSnapshot, load_recording

CATAPULT = 39  # source: ai/catalog/units.json UT_S_CATAPULT
EURO_XBOW = 23  # source: ai/catalog/units.json UT_E_XBOW
EURO_ARCHER = 22  # source: ai/catalog/units.json UT_E_ARCHER
ARAB_SWORDSMAN = 75  # source: ai/catalog/units.json UT_A_SWORDSMAN
SAFE_STANDOFF = 58  # source: situation.RANGE max archer range 54 + 4 tile margin
RECRUIT_ORDER_VERBS = frozenset({"recruit"})
SIEGE_ORDER_VERBS = frozenset({"siege", "fill", "breach", "bombard"})


@dataclass(frozen=True, slots=True)
class OrderProposal:
    """One concrete decision emitted by a policy at tick T."""

    verb: str
    units: tuple[int, ...] = ()
    target_seat: int | None = None
    target_tile: tuple[int, int] | None = None
    target_building: int | None = None
    unit_type: int | None = None
    count: int = 0
    reason: str = ""

    def label(self) -> str:
        parts = [self.verb]
        if self.unit_type is not None:
            uname = (
                units.UNITS[self.unit_type].name
                if self.unit_type in units.UNITS
                else str(self.unit_type)
            )
            parts.append(f"{self.count or len(self.units)}x{uname}")
        elif self.units:
            parts.append(f"{len(self.units)}u")
        if self.target_seat is not None:
            parts.append(f"seat={self.target_seat}")
        if self.target_tile is not None:
            parts.append(f"@{self.target_tile}")
        if self.target_building is not None:
            parts.append(f"b#{self.target_building}")
        if self.reason:
            parts.append(f"[{self.reason}]")
        return " ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "verb": self.verb,
            "units": list(self.units),
            "target_seat": self.target_seat,
            "target_tile": list(self.target_tile) if self.target_tile else None,
            "target_building": self.target_building,
            "unit_type": self.unit_type,
            "count": self.count,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    """Complete decision output of one policy variant evaluated at tick T."""

    policy_name: str
    tick: int
    seat: int
    orders: tuple[OrderProposal, ...] = ()
    chosen_targets: tuple[str, ...] = ()
    recruitment: dict[int, int] = field(default_factory=dict)
    siege_orders: tuple[OrderProposal, ...] = ()
    predicted_losses_units: float | None = None
    predicted_losses_gold: float | None = None
    predicted_damage_gold: float | None = None
    predicted_survival_rate: float | None = None
    staging_tile: tuple[int, int] | None = None
    staging_shooters_in_range: int = 0
    notes: tuple[str, ...] = ()

    @property
    def net_gold_effect(self) -> float:
        return round((self.predicted_damage_gold or 0.0) - (self.predicted_losses_gold or 0.0), 1)

    @property
    def recruitment_units(self) -> int:
        return sum(self.recruitment.values())

    @property
    def recruitment_gold(self) -> float:
        return round(
            sum(unit_gold_value(kind) * count for kind, count in self.recruitment.items()), 1
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy_name": self.policy_name,
            "tick": self.tick,
            "seat": self.seat,
            "orders": [o.to_dict() for o in self.orders],
            "chosen_targets": list(self.chosen_targets),
            "recruitment": {str(k): v for k, v in sorted(self.recruitment.items())},
            "recruitment_units": self.recruitment_units,
            "recruitment_gold": self.recruitment_gold,
            "siege_orders": [o.to_dict() for o in self.siege_orders],
            "predicted_losses_units": self.predicted_losses_units,
            "predicted_losses_gold": self.predicted_losses_gold,
            "predicted_damage_gold": self.predicted_damage_gold,
            "predicted_survival_rate": self.predicted_survival_rate,
            "net_gold_effect": self.net_gold_effect,
            "staging_tile": list(self.staging_tile) if self.staging_tile else None,
            "staging_shooters_in_range": self.staging_shooters_in_range,
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class MetricDelta:
    metric: str
    old_value: float | int | str
    new_value: float | int | str
    delta: float | int | str
    verdict: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "old": self.old_value,
            "new": self.new_value,
            "delta": self.delta,
            "verdict": self.verdict,
        }


@dataclass(frozen=True, slots=True)
class VariantComparison:
    """Side-by-side OLD vs NEW A/B replay result at exact tick T (#426)."""

    tick: int
    seat: int
    map_name: str | None
    old_name: str
    new_name: str
    old_decision: PolicyDecision
    new_decision: PolicyDecision
    deltas: tuple[MetricDelta, ...]
    order_diff: dict[str, Any]
    net_gold_delta: float
    loss_gold_delta: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "seat": self.seat,
            "map": self.map_name,
            "old_name": self.old_name,
            "new_name": self.new_name,
            "net_gold_delta": self.net_gold_delta,
            "loss_gold_delta": self.loss_gold_delta,
            "old": self.old_decision.to_dict(),
            "new": self.new_decision.to_dict(),
            "deltas": [d.to_dict() for d in self.deltas],
            "order_diff": self.order_diff,
        }


PolicyCallable = Callable[[StateSnapshot], PolicyDecision | Mapping[str, Any]]


def _enemies_of(snap: StateSnapshot) -> set[int]:
    my_team = snap.teams.get(snap.seat)
    return {
        s
        for s in snap.players
        if s > 0 and s != snap.seat and (not my_team or snap.teams.get(s) != my_team)
    }


def _enemy_keeps(snap: StateSnapshot) -> dict[int, tuple[int, int]]:
    enemies = _enemies_of(snap)
    keeps: dict[int, tuple[int, int]] = {}
    for b in snap.buildings:
        if b.owner in enemies and b.kind in KEEPS:
            keeps[b.owner] = (b.x, b.y)
    for u in snap.units:
        if u.owner in enemies and u.kind == LORD and u.owner not in keeps:
            keeps[u.owner] = (u.x, u.y)
    return keeps


def _my_keep(snap: StateSnapshot) -> tuple[int, int]:
    for b in snap.buildings:
        if b.owner == snap.seat and b.kind in KEEPS:
            return (b.x, b.y)
    for u in snap.units:
        if u.owner == snap.seat:
            return (u.x, u.y)
    return (200, 200)


def _shooters_covering(snap: StateSnapshot, tile: tuple[int, int]) -> int:
    enemies = _enemies_of(snap)
    tx, ty = tile
    count = 0
    for u in snap.units:
        if u.owner not in enemies:
            continue
        if u.kind not in RANGED_UNITS and u.kind not in (61, 77):
            continue
        r = sit.RANGE.get(u.kind, 85 if u.kind == 61 else 54)
        dx, dy = u.x - tx, u.y - ty
        if dx * dx + dy * dy <= r * r:
            count += 1
    return count


def _fortress_profile(snap: StateSnapshot, enemy: int, keep_xy: tuple[int, int]) -> dict[str, int]:
    towers = sum(
        1
        for b in snap.buildings
        if b.owner == enemy and b.kind in TOWERS and apart((b.x, b.y), keep_xy) <= 50
    )
    gates = sum(
        1
        for b in snap.buildings
        if b.owner == enemy and b.kind in GATEHOUSES and apart((b.x, b.y), keep_xy) <= 50
    )
    walls = sum(1 for xy in snap.wall_tiles if apart(xy, keep_xy) <= 50)
    moats = sum(1 for xy in snap.moat_tiles if apart(xy, keep_xy) <= 50)
    shooters = sum(
        1
        for u in snap.units
        if u.owner == enemy
        and (u.kind in RANGED_UNITS or u.kind in (61, 77))
        and apart((u.x, u.y), keep_xy) <= 55
    )
    return {
        "towers": towers,
        "gates": gates,
        "walls": walls,
        "moats": moats,
        "shooters": shooters,
    }


def _normalize_order(raw: OrderProposal | Mapping[str, Any]) -> OrderProposal:
    if isinstance(raw, OrderProposal):
        return raw
    tile = raw.get("target_tile")
    return OrderProposal(
        verb=str(raw.get("verb", "move")),
        units=tuple(int(u) for u in raw.get("units", ())),
        target_seat=int(raw["target_seat"]) if raw.get("target_seat") is not None else None,
        target_tile=(int(tile[0]), int(tile[1])) if tile else None,
        target_building=(
            int(raw["target_building"]) if raw.get("target_building") is not None else None
        ),
        unit_type=int(raw["unit_type"]) if raw.get("unit_type") is not None else None,
        count=int(raw.get("count", 0)),
        reason=str(raw.get("reason", "")),
    )


def _complete_physics(snap: StateSnapshot, decision: PolicyDecision) -> PolicyDecision:
    """Fill missing predicted losses/damage/survival from exact snapshot physics."""
    staging_shooters = (
        _shooters_covering(snap, decision.staging_tile) if decision.staging_tile is not None else 0
    )
    if (
        decision.predicted_losses_units is not None
        and decision.predicted_losses_gold is not None
        and decision.predicted_damage_gold is not None
        and decision.predicted_survival_rate is not None
    ):
        return PolicyDecision(
            policy_name=decision.policy_name,
            tick=decision.tick,
            seat=decision.seat,
            orders=decision.orders,
            chosen_targets=decision.chosen_targets,
            recruitment=dict(decision.recruitment),
            siege_orders=decision.siege_orders,
            predicted_losses_units=round(decision.predicted_losses_units, 2),
            predicted_losses_gold=round(decision.predicted_losses_gold, 1),
            predicted_damage_gold=round(decision.predicted_damage_gold, 1),
            predicted_survival_rate=round(decision.predicted_survival_rate, 3),
            staging_tile=decision.staging_tile,
            staging_shooters_in_range=staging_shooters,
            notes=decision.notes,
        )

    unit_by_nr = {u.number: u for u in snap.units if u.owner == snap.seat}
    bldg_by_nr = {b.number: b for b in snap.buildings}
    keeps = _enemy_keeps(snap)

    has_siege = bool(decision.siege_orders) or any(
        u.kind in OFFENSIVE_SIEGE for u in snap.units if u.owner == snap.seat
    )
    has_fillers = any(o.verb == "fill" for o in (*decision.orders, *decision.siege_orders))

    total_sent = 0
    pred_losses_u = 0.0
    pred_losses_g = 0.0
    pred_dmg_g = 0.0

    for order in (*decision.orders, *decision.siege_orders):
        if order.verb in RECRUIT_ORDER_VERBS or order.verb in ("build", "buy", "sell", "guard"):
            continue
        squad = [unit_by_nr[nr] for nr in order.units if nr in unit_by_nr]
        if not squad:
            continue
        sent = len(squad)
        total_sent += sent
        avg_val = sum(unit_gold_value(u.kind) for u in squad) / sent
        target_xy = order.target_tile
        target_seat = order.target_seat
        if target_xy is None and order.target_building in bldg_by_nr:
            tb = bldg_by_nr[order.target_building]
            target_xy = (tb.x, tb.y)
            target_seat = tb.owner
        if target_xy is None and target_seat in keeps:
            target_xy = keeps[target_seat]
        if target_xy is None:
            continue

        shooters = _shooters_covering(snap, target_xy)
        fort = (
            _fortress_profile(snap, target_seat, keeps[target_seat])
            if target_seat in keeps
            else {"towers": 0, "gates": 0, "walls": 0, "moats": 0, "shooters": shooters}
        )
        # Deterministic casualty rate from exposed shooter volleys & unbreached defenses
        loss_frac = min(0.95, 0.04 * max(shooters, staging_shooters))
        if fort["moats"] >= 5 and not has_fillers and order.verb == "attack":
            loss_frac = min(0.95, loss_frac + 0.45)
        elif (
            (fort["walls"] >= 5 or fort["towers"] >= 1) and not has_siege and order.verb == "attack"
        ):
            loss_frac = min(0.95, loss_frac + 0.25)
        if order.verb in SIEGE_ORDER_VERBS:
            loss_frac = min(0.35, 0.02 * shooters)

        est_lost = sent * loss_frac
        pred_losses_u += est_lost
        pred_losses_g += est_lost * avg_val

        # Expected gold damage against chosen target
        if order.target_building in bldg_by_nr:
            tb = bldg_by_nr[order.target_building]
            pred_dmg_g += building_gold_value(tb.kind) * (1.0 - 0.5 * loss_frac)
        elif order.verb in SIEGE_ORDER_VERBS:
            pred_dmg_g += 250.0 * max(1, fort["towers"] + (1 if fort["walls"] >= 5 else 0))
        elif order.verb == "attack" and target_seat in keeps:
            enemy_value = sum(
                building_gold_value(b.kind)
                for b in snap.buildings
                if b.owner == target_seat and b.kind not in KEEPS
            )
            win_prob = max(0.0, 1.0 - loss_frac * 1.15)
            pred_dmg_g += min(enemy_value + 1000.0, 1500.0) * win_prob

    # Also penalize staging directly inside enemy fire even if only a move/stage order was issued
    if staging_shooters > 0 and total_sent == 0:
        my_fighters = [u for u in snap.units if u.owner == snap.seat and u.kind in MELEE_UNITS]
        if my_fighters:
            total_sent = len(my_fighters)
            est_lost = min(float(total_sent), staging_shooters * 0.6)
            pred_losses_u += est_lost
            pred_losses_g += est_lost * (
                sum(unit_gold_value(u.kind) for u in my_fighters) / total_sent
            )

    losses_u = (
        decision.predicted_losses_units
        if decision.predicted_losses_units is not None
        else pred_losses_u
    )
    losses_g = (
        decision.predicted_losses_gold
        if decision.predicted_losses_gold is not None
        else pred_losses_g
    )
    dmg_g = (
        decision.predicted_damage_gold if decision.predicted_damage_gold is not None else pred_dmg_g
    )
    survival = (
        decision.predicted_survival_rate
        if decision.predicted_survival_rate is not None
        else (max(0.0, 1.0 - losses_u / total_sent) if total_sent > 0 else 1.0)
    )
    return PolicyDecision(
        policy_name=decision.policy_name,
        tick=decision.tick,
        seat=decision.seat,
        orders=decision.orders,
        chosen_targets=decision.chosen_targets,
        recruitment=dict(decision.recruitment),
        siege_orders=decision.siege_orders,
        predicted_losses_units=round(losses_u, 2),
        predicted_losses_gold=round(losses_g, 1),
        predicted_damage_gold=round(dmg_g, 1),
        predicted_survival_rate=round(survival, 3),
        staging_tile=decision.staging_tile,
        staging_shooters_in_range=staging_shooters,
        notes=decision.notes,
    )


def _coerce_decision(
    raw: PolicyDecision | Mapping[str, Any],
    name: str,
    snap: StateSnapshot,
) -> PolicyDecision:
    if isinstance(raw, PolicyDecision):
        return _complete_physics(snap, raw)
    orders = tuple(_normalize_order(o) for o in raw.get("orders", ()))
    siege = tuple(_normalize_order(o) for o in raw.get("siege_orders", ()))
    recruitment = {int(k): int(v) for k, v in (raw.get("recruitment") or {}).items() if int(v) > 0}
    for o in orders:
        if o.verb in RECRUIT_ORDER_VERBS and o.unit_type is not None and o.count > 0:
            recruitment[o.unit_type] = recruitment.get(o.unit_type, 0) + o.count
    targets = tuple(str(t) for t in raw.get("chosen_targets", ()))
    st_raw = raw.get("staging_tile")
    staging = (int(st_raw[0]), int(st_raw[1])) if st_raw else None
    decision = PolicyDecision(
        policy_name=str(raw.get("policy_name") or name),
        tick=snap.tick,
        seat=snap.seat,
        orders=orders,
        chosen_targets=targets,
        recruitment=recruitment,
        siege_orders=siege,
        predicted_losses_units=(
            float(raw["predicted_losses_units"])
            if raw.get("predicted_losses_units") is not None
            else None
        ),
        predicted_losses_gold=(
            float(raw["predicted_losses_gold"])
            if raw.get("predicted_losses_gold") is not None
            else None
        ),
        predicted_damage_gold=(
            float(raw["predicted_damage_gold"])
            if raw.get("predicted_damage_gold") is not None
            else None
        ),
        predicted_survival_rate=(
            float(raw["predicted_survival_rate"])
            if raw.get("predicted_survival_rate") is not None
            else None
        ),
        staging_tile=staging,
        notes=tuple(str(n) for n in raw.get("notes", ())),
    )
    return _complete_physics(snap, decision)


# ---- Built-in reference policies for #426 CLI & A/B testing ----


def _make_recorded_policy(trace: MatchTrace | None) -> PolicyCallable:
    """Reconstruct what was actually ordered/active at tick T in the recording."""

    def recorded(snap: StateSnapshot) -> PolicyDecision:
        orders: list[OrderProposal] = []
        siege_orders: list[OrderProposal] = []
        recruitment: dict[int, int] = {}
        targets: list[str] = []
        staging_tile: tuple[int, int] | None = None

        if trace is not None:
            for o in trace.orders:
                if abs(int(o.get("tick", -9999)) - snap.tick) <= 50:
                    verb = str(o.get("verb", "move"))
                    prop = OrderProposal(
                        verb=verb,
                        units=tuple(int(u) for u in o.get("units", ())),
                        target_tile=tuple(o["to"]) if o.get("to") else None,
                        target_building=o.get("building"),
                        unit_type=o.get("unit_type"),
                        count=int(o.get("number", 0)),
                        reason=str(
                            (o.get("because") or {}).get("reason") or o.get("purpose") or ""
                        ),
                    )
                    if verb == "recruit" and prop.unit_type is not None:
                        recruitment[prop.unit_type] = (
                            recruitment.get(prop.unit_type, 0) + prop.count
                        )
                    elif verb in SIEGE_ORDER_VERBS:
                        siege_orders.append(prop)
                    orders.append(prop)

        if not orders:
            # Infer active unit intents directly from snapshot `lives` state
            by_reason: dict[str, list[int]] = {}
            stagers: list[tuple[int, int]] = []
            for u in snap.units:
                if u.owner != snap.seat:
                    continue
                if u.reason:
                    by_reason.setdefault(u.reason, []).append(u.number)
                    if "gather" in u.reason or "wait" in u.reason:
                        stagers.append((u.x, u.y))
            keeps = _enemy_keeps(snap)
            primary_enemy = sorted(keeps)[0] if keeps else None
            for reason, nrs in sorted(by_reason.items()):
                verb = (
                    "fill"
                    if "fill" in reason
                    else "attack"
                    if ("lord" in reason or "storm" in reason or "fight" in reason)
                    else "move"
                )
                prop = OrderProposal(
                    verb=verb,
                    units=tuple(nrs),
                    target_seat=primary_enemy if verb == "attack" else None,
                    target_tile=keeps[primary_enemy]
                    if (verb == "attack" and primary_enemy)
                    else None,
                    reason=reason,
                )
                if verb in SIEGE_ORDER_VERBS:
                    siege_orders.append(prop)
                else:
                    orders.append(prop)
                targets.append(f"{reason} ({len(nrs)}u)")
            if stagers:
                staging_tile = (
                    round(sum(x for x, _ in stagers) / len(stagers)),
                    round(sum(y for _, y in stagers) / len(stagers)),
                )

        return PolicyDecision(
            policy_name="recorded",
            tick=snap.tick,
            seat=snap.seat,
            orders=tuple(orders),
            chosen_targets=tuple(targets) or ("recorded_state",),
            recruitment=recruitment,
            siege_orders=tuple(siege_orders),
            staging_tile=staging_tile,
            notes=("Reconstructed from recorded orders/unit intents at tick T",),
        )

    return recorded


def baseline_merc_rush_policy(snap: StateSnapshot) -> PolicyDecision:
    """Legacy mercenary-only direct rush policy (models pre-fix behavior at tick T)."""
    my_keep = _my_keep(snap)
    keeps = _enemy_keeps(snap)
    me = snap.players.get(snap.seat)
    gold = me.gold if me else 0
    fighters = [
        u for u in snap.units if u.owner == snap.seat and u.kind in (MELEE_UNITS | RANGED_UNITS)
    ]

    orders: list[OrderProposal] = []
    targets: list[str] = []
    recruitment: dict[int, int] = {}
    staging_tile: tuple[int, int] | None = None

    if keeps:
        enemy, ekeep = min(keeps.items(), key=lambda kv: apart(my_keep, kv[1]))
        dx, dy = my_keep[0] - ekeep[0], my_keep[1] - ekeep[1]
        dist = max(1.0, math.hypot(dx, dy))
        # Stages too close (30 tiles -> inside 54-tile archer range) and rushes Lord directly
        staging_tile = (
            int(round(ekeep[0] + dx / dist * 30.0)),
            int(round(ekeep[1] + dy / dist * 30.0)),
        )
        melee_nrs = tuple(u.number for u in fighters if u.kind in MELEE_UNITS)
        if melee_nrs:
            orders.append(
                OrderProposal(
                    verb="attack",
                    units=melee_nrs,
                    target_seat=enemy,
                    target_tile=ekeep,
                    reason="strike_lord",
                )
            )
            targets.append(f"enemy_{enemy}_lord")

    if gold >= 60:
        buy_n = min(10, gold // 60)
        recruitment[ASSASSIN] = buy_n
        orders.append(
            OrderProposal(verb="recruit", unit_type=ASSASSIN, count=buy_n, reason="strike")
        )

    return PolicyDecision(
        policy_name="baseline_merc_rush",
        tick=snap.tick,
        seat=snap.seat,
        orders=tuple(orders),
        chosen_targets=tuple(targets),
        recruitment=recruitment,
        siege_orders=(),
        staging_tile=staging_tile,
        notes=("Merc-only direct Lord rush with 30-tile staging and zero siege/sappers",),
    )


def combined_arms_siege_policy(snap: StateSnapshot) -> PolicyDecision:
    """Modern combined-arms policy: standoff staging, siege/sappers vs fortresses, barracks use."""
    my_keep = _my_keep(snap)
    keeps = _enemy_keeps(snap)
    me = snap.players.get(snap.seat)
    gold = me.gold if me else 0
    my_fighters = [
        u for u in snap.units if u.owner == snap.seat and u.kind in (MELEE_UNITS | RANGED_UNITS)
    ]
    my_buildings = [b for b in snap.buildings if b.owner == snap.seat]
    has_barracks = any(b.kind == BARRACKS_BT for b in my_buildings)
    has_armoury = any(b.kind == ARMOURY_BT for b in my_buildings)

    orders: list[OrderProposal] = []
    siege_orders: list[OrderProposal] = []
    targets: list[str] = []
    recruitment: dict[int, int] = {}
    staging_tile: tuple[int, int] | None = None
    notes: list[str] = []

    if keeps:
        enemy, ekeep = min(keeps.items(), key=lambda kv: apart(my_keep, kv[1]))
        fort = _fortress_profile(snap, enemy, ekeep)
        dx, dy = my_keep[0] - ekeep[0], my_keep[1] - ekeep[1]
        dist = max(1.0, math.hypot(dx, dy))
        # Step back along the approach vector until zero enemy shooters cover the staging tile
        staging_tile = my_keep
        for standoff in range(SAFE_STANDOFF, int(dist) + 4, 4):
            clamped = min(float(standoff), dist)
            cand = (
                int(round(ekeep[0] + dx / dist * clamped)),
                int(round(ekeep[1] + dy / dist * clamped)),
            )
            if _shooters_covering(snap, cand) == 0:
                staging_tile = cand
                break
        melee_nrs = tuple(u.number for u in my_fighters if u.kind in MELEE_UNITS)

        # Prioritize enemy recruitment buildings first (#395)
        e_recruit = [b for b in snap.buildings if b.owner == enemy and b.kind in RECRUIT_BUILDINGS]
        if fort["moats"] >= 5:
            slaves = tuple(u.number for u in my_fighters if u.kind == SLAVE)
            if slaves:
                siege_orders.append(
                    OrderProposal(
                        verb="fill",
                        units=slaves,
                        target_seat=enemy,
                        target_tile=ekeep,
                        reason="strike_fills",
                    )
                )
            else:
                recruitment[SLAVE] = recruitment.get(SLAVE, 0) + 12
                siege_orders.append(
                    OrderProposal(
                        verb="fill",
                        unit_type=SLAVE,
                        count=12,
                        target_seat=enemy,
                        target_tile=ekeep,
                        reason="strike_sappers",
                    )
                )
            targets.append(f"enemy_{enemy}_moat_breach")
            notes.append("Moated castle detected: ordering moat-filling sappers first")

        if fort["walls"] >= 5 or fort["towers"] >= 1:
            siege_orders.append(
                OrderProposal(
                    verb="siege",
                    unit_type=CATAPULT,
                    count=2,
                    target_seat=enemy,
                    target_tile=ekeep,
                    reason="breach_fortress",
                )
            )
            if gold >= 300:
                recruitment[CATAPULT] = recruitment.get(CATAPULT, 0) + 2
                gold -= 300
            targets.append(f"enemy_{enemy}_fortifications")
            notes.append("Fortified walls/towers detected: ordering catapult breach before melee")

        if e_recruit:
            rb = min(e_recruit, key=lambda b: apart((b.x, b.y), staging_tile))
            if melee_nrs:
                orders.append(
                    OrderProposal(
                        verb="raze",
                        units=melee_nrs,
                        target_seat=enemy,
                        target_tile=(rb.x, rb.y),
                        target_building=rb.number,
                        reason="strike_house",
                    )
                )
            targets.append(f"enemy_{enemy}_recruit_bldg#{rb.number}")
        elif melee_nrs and not siege_orders:
            orders.append(
                OrderProposal(
                    verb="move",
                    units=melee_nrs,
                    target_seat=enemy,
                    target_tile=staging_tile,
                    reason="strike_gathers",
                )
            )
            targets.append(f"stage_outside_fire_{staging_tile}")

    if gold >= 200:
        if has_barracks or has_armoury:
            n_xbow = min(8, gold // int(unit_gold_value(EURO_XBOW)))
            if n_xbow > 0:
                recruitment[EURO_XBOW] = recruitment.get(EURO_XBOW, 0) + n_xbow
                orders.append(
                    OrderProposal(verb="recruit", unit_type=EURO_XBOW, count=n_xbow, reason="host")
                )
                notes.append("Using standing Barracks/Armoury for European Crossbowmen")
        else:
            n_sw = min(8, gold // int(unit_gold_value(ARAB_SWORDSMAN)))
            if n_sw > 0:
                recruitment[ARAB_SWORDSMAN] = recruitment.get(ARAB_SWORDSMAN, 0) + n_sw
                orders.append(
                    OrderProposal(
                        verb="recruit", unit_type=ARAB_SWORDSMAN, count=n_sw, reason="host"
                    )
                )

    return PolicyDecision(
        policy_name="combined_arms_siege",
        tick=snap.tick,
        seat=snap.seat,
        orders=tuple(orders),
        chosen_targets=tuple(targets),
        recruitment=recruitment,
        siege_orders=tuple(siege_orders),
        staging_tile=staging_tile,
        notes=tuple(notes),
    )


def economy_aware_policy(snap: StateSnapshot) -> PolicyDecision:
    """Treasury-spending policy that converts idle gold into balanced Barracks + siege troops."""
    base = combined_arms_siege_policy(snap)
    me = snap.players.get(snap.seat)
    gold = me.gold if me else 0
    recruitment = dict(base.recruitment)
    orders = list(base.orders)
    notes = list(base.notes)
    if gold >= 1500:
        extra_archers = min(10, (gold - 500) // int(unit_gold_value(EURO_ARCHER)))
        if extra_archers > 0:
            recruitment[EURO_ARCHER] = recruitment.get(EURO_ARCHER, 0) + extra_archers
            orders.append(
                OrderProposal(
                    verb="recruit", unit_type=EURO_ARCHER, count=extra_archers, reason="defence"
                )
            )
            notes.append(f"Deploying idle treasury ({gold}g) into garrison/army")
    return PolicyDecision(
        policy_name="economy_aware",
        tick=snap.tick,
        seat=snap.seat,
        orders=tuple(orders),
        chosen_targets=base.chosen_targets,
        recruitment=recruitment,
        siege_orders=base.siege_orders,
        staging_tile=base.staging_tile,
        notes=tuple(notes),
    )


BUILTIN_POLICIES: dict[str, PolicyCallable] = {
    "baseline_merc_rush": baseline_merc_rush_policy,
    "combined_arms_siege": combined_arms_siege_policy,
    "economy_aware": economy_aware_policy,
}


def resolve_policy(
    spec: str | PolicyCallable,
    *,
    trace: MatchTrace | None = None,
) -> tuple[str, PolicyCallable]:
    """Resolve a callable, built-in preset name, or `module.path:callable` string."""
    if callable(spec):
        return getattr(spec, "__name__", "policy"), spec
    name = spec.strip()
    if name == "recorded":
        return "recorded", _make_recorded_policy(trace)
    if name in BUILTIN_POLICIES:
        return name, BUILTIN_POLICIES[name]
    if ":" not in name:
        known = ", ".join(sorted(("recorded", *BUILTIN_POLICIES)))
        raise ValueError(f"Unknown policy {name!r}; expected built-in ({known}) or 'module:func'")
    mod_name, attr_name = name.split(":", 1)
    module = importlib.import_module(mod_name)
    fn = getattr(module, attr_name)
    if not callable(fn):
        raise TypeError(f"{name!r} is not callable")
    return name, fn


def _verdict(delta: float, *, lower_is_better: bool) -> str:
    if abs(delta) < 1e-9:
        return "same"
    improved = delta < 0 if lower_is_better else delta > 0
    return "improved" if improved else "regressed"


def compare_at_tick(
    source: str | os.PathLike[str] | MatchTrace | StateSnapshot,
    tick: int,
    old_policy: str | PolicyCallable,
    new_policy: str | PolicyCallable,
    *,
    seat: int | None = None,
    old_name: str | None = None,
    new_name: str | None = None,
) -> VariantComparison:
    """Run OLD and NEW policies on the exact same tick `T` snapshot and compute their A/B delta."""
    trace: MatchTrace | None = None
    if isinstance(source, StateSnapshot):
        snap = source
    elif isinstance(source, MatchTrace):
        trace = source
        snap = source.snapshot_at(tick, seat=seat)
    else:
        trace = load_recording(source)
        snap = trace.snapshot_at(tick, seat=seat)

    resolved_old_name, old_fn = resolve_policy(old_policy, trace=trace)
    resolved_new_name, new_fn = resolve_policy(new_policy, trace=trace)
    label_old = old_name or resolved_old_name
    label_new = new_name or resolved_new_name

    old_dec = _coerce_decision(old_fn(snap), label_old, snap)
    new_dec = _coerce_decision(new_fn(snap), label_new, snap)

    loss_gold_delta = round(
        (new_dec.predicted_losses_gold or 0.0) - (old_dec.predicted_losses_gold or 0.0), 1
    )
    loss_units_delta = round(
        (new_dec.predicted_losses_units or 0.0) - (old_dec.predicted_losses_units or 0.0), 2
    )
    dmg_gold_delta = round(
        (new_dec.predicted_damage_gold or 0.0) - (old_dec.predicted_damage_gold or 0.0), 1
    )
    net_gold_delta = round(new_dec.net_gold_effect - old_dec.net_gold_effect, 1)
    surv_delta = round(
        (new_dec.predicted_survival_rate or 0.0) - (old_dec.predicted_survival_rate or 0.0), 3
    )
    shooters_delta = new_dec.staging_shooters_in_range - old_dec.staging_shooters_in_range

    deltas = (
        MetricDelta(
            "predicted_losses_gold",
            old_dec.predicted_losses_gold or 0.0,
            new_dec.predicted_losses_gold or 0.0,
            loss_gold_delta,
            _verdict(loss_gold_delta, lower_is_better=True),
        ),
        MetricDelta(
            "predicted_losses_units",
            old_dec.predicted_losses_units or 0.0,
            new_dec.predicted_losses_units or 0.0,
            loss_units_delta,
            _verdict(loss_units_delta, lower_is_better=True),
        ),
        MetricDelta(
            "predicted_survival_rate",
            old_dec.predicted_survival_rate or 0.0,
            new_dec.predicted_survival_rate or 0.0,
            surv_delta,
            _verdict(surv_delta, lower_is_better=False),
        ),
        MetricDelta(
            "predicted_damage_gold",
            old_dec.predicted_damage_gold or 0.0,
            new_dec.predicted_damage_gold or 0.0,
            dmg_gold_delta,
            _verdict(dmg_gold_delta, lower_is_better=False),
        ),
        MetricDelta(
            "net_gold_effect",
            old_dec.net_gold_effect,
            new_dec.net_gold_effect,
            net_gold_delta,
            _verdict(net_gold_delta, lower_is_better=False),
        ),
        MetricDelta(
            "staging_shooters_in_range",
            old_dec.staging_shooters_in_range,
            new_dec.staging_shooters_in_range,
            shooters_delta,
            _verdict(float(shooters_delta), lower_is_better=True),
        ),
        MetricDelta(
            "order_count",
            len(old_dec.orders),
            len(new_dec.orders),
            len(new_dec.orders) - len(old_dec.orders),
            "same" if len(old_dec.orders) == len(new_dec.orders) else "changed",
        ),
        MetricDelta(
            "recruitment_units",
            old_dec.recruitment_units,
            new_dec.recruitment_units,
            new_dec.recruitment_units - old_dec.recruitment_units,
            "same" if old_dec.recruitment_units == new_dec.recruitment_units else "changed",
        ),
        MetricDelta(
            "recruitment_gold",
            old_dec.recruitment_gold,
            new_dec.recruitment_gold,
            round(new_dec.recruitment_gold - old_dec.recruitment_gold, 1),
            "same" if old_dec.recruitment_gold == new_dec.recruitment_gold else "changed",
        ),
        MetricDelta(
            "siege_orders",
            len(old_dec.siege_orders),
            len(new_dec.siege_orders),
            len(new_dec.siege_orders) - len(old_dec.siege_orders),
            "same" if len(old_dec.siege_orders) == len(new_dec.siege_orders) else "changed",
        ),
    )

    old_labels = [o.label() for o in (*old_dec.orders, *old_dec.siege_orders)]
    new_labels = [o.label() for o in (*new_dec.orders, *new_dec.siege_orders)]
    old_set, new_set = set(old_labels), set(new_labels)
    all_kinds = sorted(set(old_dec.recruitment) | set(new_dec.recruitment))
    recruit_delta = {
        units.UNITS[k].name if k in units.UNITS else str(k): new_dec.recruitment.get(k, 0)
        - old_dec.recruitment.get(k, 0)
        for k in all_kinds
        if new_dec.recruitment.get(k, 0) != old_dec.recruitment.get(k, 0)
    }
    order_diff = {
        "added_orders": [lbl for lbl in new_labels if lbl not in old_set],
        "removed_orders": [lbl for lbl in old_labels if lbl not in new_set],
        "shared_orders": [lbl for lbl in new_labels if lbl in old_set],
        "old_targets": list(old_dec.chosen_targets),
        "new_targets": list(new_dec.chosen_targets),
        "recruitment_delta": recruit_delta,
        "barracks_vs_merc": {
            "old_barracks": sum(v for k, v in old_dec.recruitment.items() if k in BARRACKS_UNITS),
            "new_barracks": sum(v for k, v in new_dec.recruitment.items() if k in BARRACKS_UNITS),
            "old_merc": sum(v for k, v in old_dec.recruitment.items() if k in MERC_UNITS),
            "new_merc": sum(v for k, v in new_dec.recruitment.items() if k in MERC_UNITS),
            "old_siege": sum(v for k, v in old_dec.recruitment.items() if k in SIEGE_UNITS),
            "new_siege": sum(v for k, v in new_dec.recruitment.items() if k in SIEGE_UNITS),
        },
    }

    return VariantComparison(
        tick=snap.tick,
        seat=snap.seat,
        map_name=snap.map_name,
        old_name=label_old,
        new_name=label_new,
        old_decision=old_dec,
        new_decision=new_dec,
        deltas=deltas,
        order_diff=order_diff,
        net_gold_delta=net_gold_delta,
        loss_gold_delta=loss_gold_delta,
    )


def format_comparison_markdown(comp: VariantComparison) -> str:
    """Render side-by-side OLD vs NEW branch-point comparison as crisp Markdown (#426)."""
    lines = [
        f"# Branch-Point A/B Comparison at Tick {comp.tick} (#426)",
        "",
        f"- **Map:** {comp.map_name or 'unknown'} | **Seat:** {comp.seat}"
        f" | **OLD:** `{comp.old_name}` vs **NEW:** `{comp.new_name}`",
        f"- **Net Gold Delta:** {comp.net_gold_delta:+,.1f}g"
        f" | **Predicted Loss Delta:** {comp.loss_gold_delta:+,.1f}g",
        "",
        f"| Metric | OLD (`{comp.old_name}`) | NEW (`{comp.new_name}`) | Delta | Verdict |",
        "|---|---:|---:|---:|---|",
    ]
    for d in comp.deltas:
        delta_s = (
            f"{d.delta:+.3g}"
            if isinstance(d.delta, float)
            else f"{d.delta:+d}"
            if isinstance(d.delta, int)
            else str(d.delta)
        )
        lines.append(f"| `{d.metric}` | {d.old_value} | {d.new_value} | {delta_s} | {d.verdict} |")

    lines.extend(
        [
            "",
            "## Targets & Orders",
            f"- **OLD targets:** {', '.join(comp.old_decision.chosen_targets) or 'none'}",
            f"- **NEW targets:** {', '.join(comp.new_decision.chosen_targets) or 'none'}",
            f"- **OLD staging:** `{comp.old_decision.staging_tile}` "
            f"(shooters in range: {comp.old_decision.staging_shooters_in_range})",
            f"- **NEW staging:** `{comp.new_decision.staging_tile}` "
            f"(shooters in range: {comp.new_decision.staging_shooters_in_range})",
        ]
    )
    if comp.order_diff["added_orders"]:
        lines.append(f"- **Added orders (NEW):** {', '.join(comp.order_diff['added_orders'])}")
    if comp.order_diff["removed_orders"]:
        lines.append(f"- **Removed orders (OLD):** {', '.join(comp.order_diff['removed_orders'])}")
    if comp.order_diff["recruitment_delta"]:
        rec_s = ", ".join(f"{k}: {v:+d}" for k, v in comp.order_diff["recruitment_delta"].items())
        lines.append(f"- **Recruitment delta:** {rec_s}")
    return "\n".join(lines) + "\n"


def format_comparison_json(comp: VariantComparison) -> str:
    return json.dumps(comp.to_dict(), indent=2, ensure_ascii=False) + "\n"


__all__ = [
    "BUILTIN_POLICIES",
    "MetricDelta",
    "OrderProposal",
    "PolicyCallable",
    "PolicyDecision",
    "VariantComparison",
    "baseline_merc_rush_policy",
    "combined_arms_siege_policy",
    "compare_at_tick",
    "economy_aware_policy",
    "format_comparison_json",
    "format_comparison_markdown",
    "resolve_policy",
]
