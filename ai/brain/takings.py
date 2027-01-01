"""Balance-agnostic, strictly L0-fair observed raid/harass yield ledger (Wave 10).

Tracks verified combat/harassment returns per enemy using live `rules` prices, live delivery
rates, and live `ticks_per_peasant` — with ZERO hardcoded Vanilla constants (`12.8`, `945`),
ZERO fog-of-war kill inference, and strict `frozen=True` policy neutrality.

Hard L0 fairness guarantees:
  - Accepts ONLY verified observable death/raze events (`record_verified_kill`,
    `record_verified_loss`, `record_verified_building_razed`).
  - NEVER infers kills from fog disappearance, owner change, lord elimination, or slot reuse.
  - When `frozen=True`, records diagnostic telemetry only and ALWAYS returns neutral policy
    valuation (`yield_multiplier() == 1.0`, `paid(enemy, expected_rate) == expected_rate`).

Pure evaluator only — ZERO game I/O, ZERO command dispatch.
"""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from dataclasses import dataclass
from typing import Mapping


def _load_corpus():
    """Load `ai.corpus.schema` and `ai.corpus.openshc_physics` cleanly even under standalone import."""
    schema = sys.modules.get("ai.corpus.schema")
    phys = sys.modules.get("ai.corpus.openshc_physics")
    if schema is not None and phys is not None:
        return schema, phys
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    from ai.corpus import openshc_physics as phys_mod
    from ai.corpus import schema as schema_mod

    return schema_mod, phys_mod


def _load_units():
    key = "samurai_units"
    mod = sys.modules.get(key)
    if mod is not None:
        return mod
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "units.py")
    spec = importlib.util.spec_from_file_location(key, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(key, None)
        raise
    return mod


# OpenSHC worker UnitType IDs (UnitType.hpp): peasants, gatherers, farmers, artisans, monks/healers.
WORKERS: frozenset[int] = frozenset({1, 3, 4, *range(6, 9), *range(10, 22), *range(31, 37)})

DEFAULT_DECAY_TICKS: float = 9600.0
DEFAULT_MONTH_TICKS: float = 800.0
DEFAULT_TICKS_PER_PEASANT: float = 154.0
DEFAULT_REPLACEMENT_CYCLES: float = 6.0
_MARKET_LOT_SIZE: float = 5.0

# Primary gathering work-cycle ticks used ONLY to translate live `rules.resource_delivery` and
# `rules.resource_sell` into a balance-agnostic gold/tick worker output estimate when no explicit
# `worker_value_per_tick` is supplied by the economy planner.
_GATHER_CYCLES: tuple[tuple[str, float], ...] = (
    ("RT_APPLE", 1125.0),
    ("RT_WOOD", 2300.0),
    ("RT_CHEESE", 1800.0),
    ("RT_MEAT", 3600.0),
)

# Causes explicitly forbidden under strict L0 fairness: none of these verify an enemy kill.
_FORBIDDEN_UNVERIFIED_CAUSES: frozenset[str] = frozenset(
    {
        "fog",
        "fog_disappearance",
        "disappeared",
        "owner_change",
        "elimination",
        "lord_eliminated",
        "slot_reuse",
        "inferred",
        "unverified",
    }
)

_MAX_SEEN_EVENTS = 4096


def marginal_worker_value_per_tick(
    rules=None,
    *,
    fear_level: int = 0,
    skirmish: bool = True,
    worker_value_per_tick: float | None = None,
) -> float:
    """Derive a worker's marginal gold/tick value from live `rules` (or explicit economy override).

    Uses `openshc_physics.effective_delivery(rules, res_id, fear_level, skirmish)` priced at
    `rules.resource_sell[res_id] / 5.0` across primary gathering resources so modded delivery
    rates, market sell prices, fear curves, and skirmish bonuses propagate automatically."""
    if worker_value_per_tick is not None:
        val = float(worker_value_per_tick)
        if not math.isfinite(val) or val < 0.0:
            return 0.0
        return val
    schema, phys = _load_corpus()
    active_rules = schema.VANILLA if rules is None else rules
    best_rate = 0.0
    for res_attr, cycle_ticks in _GATHER_CYCLES:
        res_id = getattr(schema, res_attr, None)
        if res_id is None:
            continue
        sell_lot = active_rules.resource_sell.get(res_id, 0)
        if sell_lot <= 0:
            continue
        delivery = float(phys.effective_delivery(active_rules, res_id, fear_level, skirmish))
        if delivery <= 0.0:
            continue
        rate = (delivery * (float(sell_lot) / _MARKET_LOT_SIZE)) / cycle_ticks
        if rate > best_rate:
            best_rate = rate
    return best_rate


def worker_kill_value(
    *,
    rules=None,
    ticks_per_peasant: float | None = None,
    worker_value_per_tick: float | None = None,
    replacement_cycles: float = DEFAULT_REPLACEMENT_CYCLES,
    fear_level: int = 0,
    skirmish: bool = True,
    max_downtime_ticks: float = DEFAULT_DECAY_TICKS,
) -> float:
    """Balance-agnostic replacement downtime gold lost by an enemy when one worker dies.

    Scales linearly with BOTH rules-derived marginal worker output (`marginal_worker_value_per_tick`)
    and live `ticks_per_peasant * replacement_cycles` (capped at `max_downtime_ticks`)."""
    rate = marginal_worker_value_per_tick(
        rules=rules,
        fear_level=fear_level,
        skirmish=skirmish,
        worker_value_per_tick=worker_value_per_tick,
    )
    if rate <= 0.0:
        return 0.0
    tpp = DEFAULT_TICKS_PER_PEASANT if ticks_per_peasant is None else float(ticks_per_peasant)
    if math.isnan(tpp) or tpp <= 0.0:
        return 0.0
    cycles = max(0.0, float(replacement_cycles))
    downtime = (
        float(max_downtime_ticks)
        if math.isinf(tpp)
        else min(float(max_downtime_ticks), tpp * cycles)
    )
    return rate * downtime


def unit_replacement_cost(
    kind: int,
    *,
    rules=None,
    unit_prices: Mapping[int, float] | None = None,
    ticks_per_peasant: float | None = None,
    worker_value_per_tick: float | None = None,
    replacement_cycles: float = DEFAULT_REPLACEMENT_CYCLES,
    fear_level: int = 0,
    skirmish: bool = True,
) -> float:
    """Balance-agnostic replacement gold value of unit type `kind`."""
    uid = int(kind)
    if uid in WORKERS:
        return worker_kill_value(
            rules=rules,
            ticks_per_peasant=ticks_per_peasant,
            worker_value_per_tick=worker_value_per_tick,
            replacement_cycles=replacement_cycles,
            fear_level=fear_level,
            skirmish=skirmish,
        )
    if unit_prices is not None and uid in unit_prices and unit_prices[uid] is not None:
        return max(0.0, float(unit_prices[uid]))
    if rules is not None:
        costs = getattr(rules, "unit_gold_cost", None) or getattr(rules, "unit_prices", None)
        if costs and uid in costs and costs[uid] is not None:
            return max(0.0, float(costs[uid]))
    units_mod = _load_units()
    if uid in units_mod.UNITS:
        return max(0.0, float(units_mod.price(uid)))
    return 0.0


@dataclass
class EnemyTakings:
    """Faded observed raid/harass yield counters for one enemy seat."""

    took: float = 0.0
    lost: float = 0.0
    ticks: float = 0.0
    hoped: float = 0.0
    verified_worker_kills: int = 0
    verified_soldier_kills: int = 0
    verified_buildings_razed: int = 0
    verified_own_losses: int = 0


class TakingsBook:
    """Balance-agnostic, strictly L0-fair observed raid/harass yield ledger.

    Only ingests explicitly verified death/raze events (`record_verified_kill`,
    `record_verified_loss`, `record_verified_building_razed`). Strictly neutral when `frozen=True`.
    """

    def __init__(
        self,
        *,
        rules=None,
        unit_prices: Mapping[int, float] | None = None,
        decay_ticks: float = DEFAULT_DECAY_TICKS,
        frozen: bool = False,
        ticks_per_peasant: float | None = None,
        worker_value_per_tick: float | None = None,
        replacement_cycles: float = DEFAULT_REPLACEMENT_CYCLES,
        fear_level: int = 0,
        skirmish: bool = True,
    ) -> None:
        self.rules = rules
        self.unit_prices = dict(unit_prices) if unit_prices is not None else None
        self.decay_ticks = max(1.0, float(decay_ticks))
        self.frozen = bool(frozen)
        self.ticks_per_peasant = ticks_per_peasant
        self.worker_value_per_tick = worker_value_per_tick
        self.replacement_cycles = float(replacement_cycles)
        self.fear_level = int(fear_level)
        self.skirmish = bool(skirmish)
        self.books: dict[int, EnemyTakings] = {}
        self.tick: int | None = None
        self._seen_events: dict[tuple, None] = {}
        self.telemetry: dict[str, int] = {
            "worker_kills": 0,
            "soldier_kills": 0,
            "buildings_razed": 0,
            "own_losses": 0,
            "rejected_unverified": 0,
        }

    def reset(self, tick: int | None = None) -> None:
        """Reset faded books and seen-event deduplication (e.g. on match switch or tick rewind)."""
        self.books.clear()
        self._seen_events.clear()
        self.tick = tick

    def book(self, enemy: int) -> EnemyTakings:
        entry = self.books.get(enemy)
        if entry is None:
            entry = EnemyTakings()
            self.books[enemy] = entry
        return entry

    def _fade_to(self, tick: int | None) -> int:
        if tick is None:
            return 0
        now = int(tick)
        if self.tick is not None and now < self.tick:
            self.reset(tick=now)
            return 0
        gone = max(0, now - self.tick) if self.tick is not None else 0
        if gone > 0:
            left = math.exp(-gone / self.decay_ticks)
            for entry in self.books.values():
                entry.took *= left
                entry.lost *= left
                entry.ticks *= left
                entry.hoped *= left
        self.tick = now
        return gone

    def _accept_event(
        self, kind_tag: str, event_id: str | int | None, verified: bool, cause: str
    ) -> bool:
        norm_cause = str(cause or "").strip().lower()
        if not verified or norm_cause in _FORBIDDEN_UNVERIFIED_CAUSES:
            self.telemetry["rejected_unverified"] += 1
            return False
        if event_id is not None:
            key = (kind_tag, event_id)
            if key in self._seen_events:
                return False
            self._seen_events[key] = None
            if len(self._seen_events) > _MAX_SEEN_EVENTS:
                oldest = next(iter(self._seen_events))
                del self._seen_events[oldest]
        return True

    def advance(
        self,
        tick: int,
        *,
        committed_by_enemy: Mapping[int, int] | None = None,
        hoped_rate_by_enemy: Mapping[int, float] | None = None,
    ) -> None:
        """Advance book time to `tick`, applying exponential fade and accumulating committed unit-ticks."""
        gone = self._fade_to(tick)
        if gone <= 0:
            return
        if committed_by_enemy:
            for enemy, count in committed_by_enemy.items():
                if count > 0:
                    self.book(enemy).ticks += gone * float(count)
        if hoped_rate_by_enemy:
            for enemy, rate in hoped_rate_by_enemy.items():
                if rate > 0.0:
                    self.book(enemy).hoped += gone * float(rate)

    def record_verified_kill(
        self,
        enemy: int,
        *,
        unit_kind: int | None = None,
        gold_value: float | None = None,
        tick: int | None = None,
        event_id: str | int | None = None,
        verified_death: bool = True,
        cause: str = "observed_death",
        rules=None,
        ticks_per_peasant: float | None = None,
        worker_value_per_tick: float | None = None,
    ) -> float:
        """Record a strictly verified enemy unit death (e.g. observed corpse/death state).

        Rejects fog disappearances, owner changes, lord eliminations, and slot reuse."""
        if not self._accept_event("kill", event_id, verified_death, cause):
            return 0.0
        self._fade_to(tick)
        if gold_value is not None:
            value = max(0.0, float(gold_value)) if math.isfinite(float(gold_value)) else 0.0
        elif unit_kind is not None:
            value = unit_replacement_cost(
                unit_kind,
                rules=self.rules if rules is None else rules,
                unit_prices=self.unit_prices,
                ticks_per_peasant=(
                    self.ticks_per_peasant if ticks_per_peasant is None else ticks_per_peasant
                ),
                worker_value_per_tick=(
                    self.worker_value_per_tick
                    if worker_value_per_tick is None
                    else worker_value_per_tick
                ),
                replacement_cycles=self.replacement_cycles,
                fear_level=self.fear_level,
                skirmish=self.skirmish,
            )
        else:
            value = 0.0
        if value <= 0.0:
            return 0.0
        entry = self.book(enemy)
        entry.took += value
        if unit_kind is not None and int(unit_kind) in WORKERS:
            entry.verified_worker_kills += 1
            self.telemetry["worker_kills"] += 1
        else:
            entry.verified_soldier_kills += 1
            self.telemetry["soldier_kills"] += 1
        return value

    def record_verified_building_razed(
        self,
        enemy: int,
        gold_value: float,
        *,
        tick: int | None = None,
        event_id: str | int | None = None,
        verified_razed: bool = True,
        cause: str = "observed_raze",
    ) -> float:
        """Record a strictly verified enemy building razed by our raiders (never lord elimination)."""
        if not self._accept_event("raze", event_id, verified_razed, cause):
            return 0.0
        self._fade_to(tick)
        value = max(0.0, float(gold_value)) if math.isfinite(float(gold_value)) else 0.0
        if value <= 0.0:
            return 0.0
        entry = self.book(enemy)
        entry.took += value
        entry.verified_buildings_razed += 1
        self.telemetry["buildings_razed"] += 1
        return value

    def record_verified_loss(
        self,
        enemy: int,
        *,
        unit_kind: int | None = None,
        gold_value: float | None = None,
        tick: int | None = None,
        event_id: str | int | None = None,
        verified_death: bool = True,
        cause: str = "observed_death",
        rules=None,
    ) -> float:
        """Record a strictly verified own raider/harasser loss at `enemy`."""
        if not self._accept_event("loss", event_id, verified_death, cause):
            return 0.0
        self._fade_to(tick)
        if gold_value is not None:
            value = max(0.0, float(gold_value)) if math.isfinite(float(gold_value)) else 0.0
        elif unit_kind is not None:
            value = unit_replacement_cost(
                unit_kind,
                rules=self.rules if rules is None else rules,
                unit_prices=self.unit_prices,
                ticks_per_peasant=self.ticks_per_peasant,
                worker_value_per_tick=self.worker_value_per_tick,
                replacement_cycles=self.replacement_cycles,
                fear_level=self.fear_level,
                skirmish=self.skirmish,
            )
        else:
            value = 0.0
        if value <= 0.0:
            return 0.0
        entry = self.book(enemy)
        entry.lost += value
        entry.verified_own_losses += 1
        self.telemetry["own_losses"] += 1
        return value

    def yield_multiplier(
        self,
        enemy: int,
        *,
        min_mult: float = 0.25,
        max_mult: float = 2.0,
    ) -> float:
        """Empirical-Bayes yield multiplier for raids/harass against `enemy`.

        Strictly returns `1.0` when `self.frozen=True` (diagnostic-only mode)."""
        if self.frozen:
            return 1.0
        entry = self.books.get(enemy)
        if entry is None or entry.ticks <= 0.0:
            return 1.0
        weight = entry.ticks / (self.decay_ticks + entry.ticks)
        net = entry.took - entry.lost
        if entry.hoped > 0.0:
            ratio = max(0.0, net / entry.hoped)
            mult = (1.0 - weight) * 1.0 + weight * ratio
        else:
            baseline = max(
                1.0,
                self.decay_ticks
                * marginal_worker_value_per_tick(
                    rules=self.rules,
                    fear_level=self.fear_level,
                    skirmish=self.skirmish,
                    worker_value_per_tick=self.worker_value_per_tick,
                ),
            )
            mult = 1.0 + weight * (net / baseline)
        return max(float(min_mult), min(float(max_mult), mult))

    def paid(self, enemy: int, expected_rate: float) -> float:
        """Shrunk expected gold/tick for one more raider/harasser at `enemy`.

        Strictly returns `float(expected_rate)` unchanged when `self.frozen=True`."""
        rate = float(expected_rate)
        if self.frozen:
            return rate
        entry = self.books.get(enemy)
        if entry is None:
            return rate
        return rate + (entry.took - entry.lost - entry.hoped) / (self.decay_ticks + entry.ticks)

    def snapshot(self) -> dict:
        """Pure diagnostic telemetry snapshot (identical schema in frozen and live modes)."""
        return {
            "tick": self.tick,
            "frozen": self.frozen,
            "telemetry": dict(self.telemetry),
            "enemies": {
                enemy: {
                    "took": round(entry.took, 4),
                    "lost": round(entry.lost, 4),
                    "ticks": round(entry.ticks, 2),
                    "hoped": round(entry.hoped, 4),
                    "verified_worker_kills": entry.verified_worker_kills,
                    "verified_soldier_kills": entry.verified_soldier_kills,
                    "verified_buildings_razed": entry.verified_buildings_razed,
                    "verified_own_losses": entry.verified_own_losses,
                    "multiplier": round(self.yield_multiplier(enemy), 4),
                }
                for enemy, entry in sorted(self.books.items())
            },
        }
