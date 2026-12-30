"""Seat-isolated Bayesian OpponentBeliefs built strictly from L0 `SeatView`.

Never accepts raw game memory dicts — every update consumes an immutable L0
`SeatView`. Tracks per enemy seat:
- Posture distribution `P(rush, raid, eco_boom, turtle, siege_mass)` with
  Bayesian likelihood updates, exponential forgetting (`forget_ticks`), and
  Markov transition smoothing (`turn_rate`).
- Smoothed observed unit-role composition over the 6 canonical military roles.
- Interval economy estimate `(low, mid, high)` gold/month inferred solely from
  visible buildings and visible recruitment cadence.
- Post-trigger hazard memory (only triggered killing pits / pitch ditches) and
  observed breach tiles.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from ai import facts
from ai.observe.seat_view import SeatView, VisibleForeignSeat, VisibleForeignUnit

POSTURES: tuple[str, ...] = ("rush", "raid", "eco_boom", "turtle", "siege_mass")
ROLE_NAMES: tuple[str, ...] = (
    "stealth_strike",
    "fire_raider",
    "ranged_dps",
    "heavy_melee",
    "siege_breach",
    "mobile_skirmish",
)

# Uniform prior across postures.
DEFAULT_POSTURE_PRIOR: Mapping[str, float] = MappingProxyType(
    {p: 1.0 / len(POSTURES) for p in POSTURES}
)

# Canonical continuous-time reference step (in ticks) so belief dynamics are
# mathematically invariant to polling cadence (e.g. cadence 4 vs cadence 80).
BELIEF_REF_STEP_TICKS = 40.0
POSTURE_EVIDENCE_GAIN = 2.5

# Map SHC unit runtime IDs -> canonical 6-role taxonomy.
UNIT_TO_ROLE: Mapping[int, str] = MappingProxyType(
    {
        facts.ASSASSIN: "stealth_strike",
        facts.SLAVE: "fire_raider",
        facts.FIRE_THROWER: "fire_raider",
        facts.FIRE_BALLISTA: "fire_raider",
        facts.ARCHER: "ranged_dps",
        facts.ARAB_ARCHER: "ranged_dps",
        facts.CROSSBOWMAN: "ranged_dps",
        facts.SLINGER: "ranged_dps",
        facts.SWORDSMAN: "heavy_melee",
        facts.ARAB_SWORDSMAN: "heavy_melee",
        facts.PIKEMAN: "heavy_melee",
        facts.SPEARMAN: "heavy_melee",
        facts.MACEMAN: "heavy_melee",
        facts.MONK: "heavy_melee",
        facts.CATAPULT: "siege_breach",
        facts.TREBUCHET: "siege_breach",
        facts.MANGONEL: "siege_breach",
        facts.BATTERING_RAM: "siege_breach",
        facts.SIEGE_TOWER: "siege_breach",
        facts.TUNNELER: "siege_breach",
        facts.BALLISTA: "siege_breach",
        facts.PORTABLE_SHIELD: "siege_breach",
        facts.HORSE_ARCHER: "mobile_skirmish",
        facts.KNIGHT: "mobile_skirmish",
    }
)

# Visible economy building types used for interval eco estimation.
ECO_BUILDING_GOLD_RATE: Mapping[int, float] = MappingProxyType(
    {
        facts.HUT_TYPE: 18.0,
        facts.APPLE_FARM_TYPE: 24.0,
        facts.QUARRY_TYPE: 42.0,
        facts.IRON_MINE_TYPE: 36.0,
        facts.PITCH_RIG_TYPE: 32.0,
        facts.INN_TYPE: 28.0,
        facts.HOVEL_TYPE: 14.0,
        facts.MARKET_TYPE: 10.0,
        # Workshops (fletcher=12, blacksmith=13, poleturner=14, armourer=15, tanner=16, bakery=17, brewery=18)
        12: 40.0,
        13: 45.0,
        14: 38.0,
        15: 55.0,
        16: 35.0,
        17: 36.0,
        18: 34.0,
    }
)

FORT_BUILDING_TYPES: frozenset[int] = frozenset((*facts.TOWERS, *facts.GATES, facts.BRIDGE_TYPE))


def _chebyshev(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _normalize(weights: Mapping[str, float], keys: tuple[str, ...]) -> dict[str, float]:
    total = sum(max(0.0, float(weights.get(k, 0.0))) for k in keys)
    if total <= 1e-12:
        uniform = 1.0 / len(keys)
        return {k: uniform for k in keys}
    return {k: max(0.0, float(weights.get(k, 0.0))) / total for k in keys}


@dataclass(frozen=True)
class EcoInterval:
    """Bounded interval estimate of an opponent's monthly gold flow (strictly L0-derived)."""

    low_gold_per_month: float
    mid_gold_per_month: float
    high_gold_per_month: float
    confidence: float
    coverage: float


@dataclass(frozen=True)
class OpponentBeliefSnapshot:
    """Immutable snapshot of beliefs held by seat `observer` about enemy `enemy_slot`."""

    observer: int
    enemy_slot: int
    tick: int
    load_epoch: int
    posture_probs: Mapping[str, float]
    dominant_posture: str
    role_comp: Mapping[str, float]
    eco_estimate: EcoInterval
    remembered_hazards: Mapping[tuple[int, int], str]
    remembered_breaches: tuple[tuple[int, int], ...]
    evidence_notes: tuple[str, ...]


class OpponentBelief:
    """Mutable per-(observer, enemy) Bayesian belief state fed strictly by `SeatView`."""

    def __init__(
        self,
        observer: int,
        enemy_slot: int,
        *,
        load_epoch: int = 0,
        forget_ticks: int = 2400,
        turn_rate: float = 0.04,
        role_prior_strength: float = 1.5,
    ) -> None:
        self.observer = int(observer)
        self.enemy_slot = int(enemy_slot)
        self.load_epoch = int(load_epoch)
        self.forget_ticks = max(200, int(forget_ticks))
        self.turn_rate = max(0.0, min(0.35, float(turn_rate)))
        self.role_prior_strength = max(0.1, float(role_prior_strength))

        self._last_tick = 0
        self._initialized = False
        self._posture_log_odds: dict[str, float] = {p: 0.0 for p in POSTURES}
        self._posture_probs: dict[str, float] = dict(DEFAULT_POSTURE_PRIOR)
        self._role_counts: dict[str, float] = {r: self.role_prior_strength for r in ROLE_NAMES}
        self._eco_interval = EcoInterval(
            low_gold_per_month=40.0,
            mid_gold_per_month=100.0,
            high_gold_per_month=180.0,
            confidence=0.1,
            coverage=0.0,
        )
        self._remembered_hazards: dict[tuple[int, int], str] = {}
        self._remembered_breaches: set[tuple[int, int]] = set()
        self._evidence_notes: list[str] = []

    def reset(self, load_epoch: int) -> None:
        self.load_epoch = int(load_epoch)
        self._last_tick = 0
        self._initialized = False
        self._posture_log_odds = {p: 0.0 for p in POSTURES}
        self._posture_probs = dict(DEFAULT_POSTURE_PRIOR)
        self._role_counts = {r: self.role_prior_strength for r in ROLE_NAMES}
        self._eco_interval = EcoInterval(40.0, 100.0, 180.0, 0.1, 0.0)
        self._remembered_hazards.clear()
        self._remembered_breaches.clear()
        self._evidence_notes.clear()

    def update(
        self,
        seat_view: SeatView,
        *,
        breach_tiles: tuple[tuple[int, int], ...] = (),
    ) -> OpponentBeliefSnapshot:
        """Apply one L0 observation step for `self.enemy_slot`."""
        if not isinstance(seat_view, SeatView):
            raise TypeError("OpponentBelief.update requires an immutable L0 SeatView")
        if seat_view.me != self.observer:
            raise ValueError(
                f"Seat isolation violation: belief observer={self.observer} got SeatView.me={seat_view.me}"
            )
        if seat_view.load_epoch != self.load_epoch:
            self.reset(seat_view.load_epoch)

        tick = seat_view.tick
        dt = max(0, tick - self._last_tick)
        eff_dt = float(dt) if dt > 0 else (BELIEF_REF_STEP_TICKS if not self._initialized else 0.0)
        self._last_tick = tick
        self._initialized = True

        enemy_seat: VisibleForeignSeat | None = seat_view.enemies.get(self.enemy_slot)
        enemy_units: tuple[VisibleForeignUnit, ...] = seat_view.enemy_units_of(self.enemy_slot)

        # 1. Extract strictly L0 visible cues
        notes: list[str] = []
        role_obs = {r: 0 for r in ROLE_NAMES}
        field_count = 0
        home_defenders = 0
        enemy_keep = enemy_seat.keep if enemy_seat is not None else None
        my_home = seat_view.home

        approaching_count = 0
        for u in enemy_units:
            role = UNIT_TO_ROLE.get(u.unit_type)
            if role is not None:
                role_obs[role] += 1
                if (
                    enemy_keep is not None
                    and _chebyshev((u.x, u.y), enemy_keep) <= facts.THREAT_RADIUS
                ):
                    home_defenders += 1
                else:
                    field_count += 1
                    if (
                        my_home is not None
                        and _chebyshev((u.x, u.y), my_home) <= facts.THREAT_RADIUS * 2
                    ):
                        approaching_count += 1

        # 2. Continuous-time tick-based role EMA (invariant to polling cadence!)
        if eff_dt > 0.0:
            role_keep = math.pow(0.5, eff_dt / (2.0 * self.forget_ticks))
            role_alpha = 1.0 - role_keep
            for r in ROLE_NAMES:
                target_count = self.role_prior_strength + float(role_obs[r])
                self._role_counts[r] = role_keep * self._role_counts[r] + role_alpha * target_count

        vis_buildings = enemy_seat.visible_buildings if enemy_seat is not None else {}
        eco_building_count = sum(
            cnt for bt, cnt in vis_buildings.items() if bt in ECO_BUILDING_GOLD_RATE
        )
        fort_building_count = sum(
            cnt for bt, cnt in vis_buildings.items() if bt in FORT_BUILDING_TYPES
        )
        siege_count = role_obs["siege_breach"]
        raider_count = role_obs["fire_raider"] + role_obs["stealth_strike"]
        heavy_count = role_obs["heavy_melee"]
        ranged_count = role_obs["ranged_dps"]

        # 3. Continuous-time Bayesian log-odds filter (semi-group invariant across cadences!)
        likelihoods: dict[str, float] = {p: 1.0 for p in POSTURES}
        early_match = tick <= 4800

        if approaching_count >= 4 or (early_match and field_count >= 5):
            likelihoods["rush"] *= 2.8 if early_match else 1.8
            likelihoods["raid"] *= 1.9
            likelihoods["eco_boom"] *= 0.45
            likelihoods["turtle"] *= 0.4
            notes.append(f"field_pressure={field_count},approaching={approaching_count}")

        if raider_count >= 2:
            likelihoods["raid"] *= 2.6
            likelihoods["rush"] *= 1.4
            likelihoods["turtle"] *= 0.55
            notes.append(f"raiders={raider_count}")

        if eco_building_count >= 6 and field_count <= 3:
            likelihoods["eco_boom"] *= 2.5
            likelihoods["rush"] *= 0.45
            notes.append(f"eco_buildings={eco_building_count}")

        if fort_building_count >= 3 or (home_defenders >= 8 and field_count <= 2):
            likelihoods["turtle"] *= 2.5
            likelihoods["rush"] *= 0.45
            likelihoods["raid"] *= 0.65
            notes.append(f"forts={fort_building_count},home_def={home_defenders}")

        if siege_count >= 2 or (siege_count >= 1 and (heavy_count + ranged_count) >= 6):
            likelihoods["siege_mass"] *= 3.1
            likelihoods["raid"] *= 0.6
            notes.append(f"siege={siege_count},heavy={heavy_count}")

        if eff_dt > 0.0:
            forget_keep = math.pow(0.5, eff_dt / self.forget_ticks)
            markov_keep = math.pow(1.0 - self.turn_rate, eff_dt / BELIEF_REF_STEP_TICKS)
            posture_keep = forget_keep * markov_keep
            posture_alpha = 1.0 - posture_keep
            for p in POSTURES:
                target_log_odds = POSTURE_EVIDENCE_GAIN * math.log(max(1e-6, likelihoods[p]))
                self._posture_log_odds[p] = (
                    posture_keep * self._posture_log_odds[p] + posture_alpha * target_log_odds
                )
            max_lo = max(self._posture_log_odds.values())
            unnorm = {p: math.exp(self._posture_log_odds[p] - max_lo) for p in POSTURES}
            self._posture_probs = _normalize(unnorm, POSTURES)

        # 4. Interval economy estimate strictly from visible buildings & visible military volume
        base_rate = 30.0  # keep baseline + starting peasants
        building_rate = sum(
            cnt * ECO_BUILDING_GOLD_RATE[bt]
            for bt, cnt in vis_buildings.items()
            if bt in ECO_BUILDING_GOLD_RATE
        )
        total_visible_mil = sum(role_obs.values())
        army_activity_rate = total_visible_mil * 4.5
        mid = max(30.0, base_rate + building_rate + 0.35 * army_activity_rate)
        coverage = min(1.0, (len(vis_buildings) + total_visible_mil) / 20.0)
        uncertainty_band = 0.55 - 0.35 * coverage  # narrower interval as visible coverage rises
        low = max(15.0, mid * (1.0 - uncertainty_band))
        high = mid * (1.0 + uncertainty_band)
        self._eco_interval = EcoInterval(
            low_gold_per_month=round(low, 2),
            mid_gold_per_month=round(mid, 2),
            high_gold_per_month=round(high, 2),
            confidence=round(0.25 + 0.70 * coverage, 3),
            coverage=round(coverage, 3),
        )

        # 5. Post-trigger hazard memory (only triggered foreign hazards enter L0 SeatView)
        for h in seat_view.visible_hazards:
            if h.owner == self.enemy_slot and h.triggered:
                self._remembered_hazards[(h.x, h.y)] = h.kind
                notes.append(f"hazard_triggered={h.kind}@{h.x},{h.y}")

        for tile in breach_tiles:
            self._remembered_breaches.add((int(tile[0]), int(tile[1])))

        self._evidence_notes = notes[-8:]
        return self.snapshot()

    def snapshot(self) -> OpponentBeliefSnapshot:
        role_comp = _normalize(self._role_counts, ROLE_NAMES)
        dominant = max(POSTURES, key=lambda p: (self._posture_probs[p], -POSTURES.index(p)))
        return OpponentBeliefSnapshot(
            observer=self.observer,
            enemy_slot=self.enemy_slot,
            tick=self._last_tick,
            load_epoch=self.load_epoch,
            posture_probs=MappingProxyType(dict(self._posture_probs)),
            dominant_posture=dominant,
            role_comp=MappingProxyType(role_comp),
            eco_estimate=self._eco_interval,
            remembered_hazards=MappingProxyType(dict(self._remembered_hazards)),
            remembered_breaches=tuple(sorted(self._remembered_breaches)),
            evidence_notes=tuple(self._evidence_notes),
        )


class SeatBeliefTracker:
    """Seat-isolated manager holding independent `OpponentBelief` instances per enemy slot."""

    def __init__(self, observer: int, *, load_epoch: int = 0) -> None:
        self.observer = int(observer)
        self._load_epoch = int(load_epoch)
        self._by_enemy: dict[int, OpponentBelief] = {}

    @property
    def load_epoch(self) -> int:
        return self._load_epoch

    def reset(self, load_epoch: int) -> None:
        self._load_epoch = int(load_epoch)
        self._by_enemy.clear()

    def observe(
        self,
        seat_view: SeatView,
        *,
        breaches_by_enemy: Mapping[int, tuple[tuple[int, int], ...]] | None = None,
    ) -> Mapping[int, OpponentBeliefSnapshot]:
        """Update beliefs for every enemy present in `seat_view`."""
        if not isinstance(seat_view, SeatView):
            raise TypeError("SeatBeliefTracker.observe requires an immutable L0 SeatView")
        if seat_view.me != self.observer:
            raise ValueError(
                f"Seat isolation violation: tracker observer={self.observer} != SeatView.me={seat_view.me}"
            )
        if seat_view.load_epoch != self._load_epoch:
            self.reset(seat_view.load_epoch)

        snapshots: dict[int, OpponentBeliefSnapshot] = {}
        for slot in sorted(seat_view.enemies):
            belief = self._by_enemy.get(slot)
            if belief is None:
                belief = OpponentBelief(self.observer, slot, load_epoch=self._load_epoch)
                self._by_enemy[slot] = belief
            breaches = () if breaches_by_enemy is None else breaches_by_enemy.get(slot, ())
            snapshots[slot] = belief.update(seat_view, breach_tiles=breaches)
        return MappingProxyType(snapshots)

    def get(self, enemy_slot: int) -> OpponentBeliefSnapshot | None:
        belief = self._by_enemy.get(int(enemy_slot))
        return None if belief is None else belief.snapshot()

    def all_snapshots(self) -> Mapping[int, OpponentBeliefSnapshot]:
        return MappingProxyType(
            {slot: belief.snapshot() for slot, belief in sorted(self._by_enemy.items())}
        )

    def summary(self) -> dict[str, Any]:
        return {
            "observer": self.observer,
            "load_epoch": self._load_epoch,
            "enemies": {
                slot: {
                    "dominant_posture": snap.dominant_posture,
                    "posture_probs": dict(snap.posture_probs),
                    "role_comp": dict(snap.role_comp),
                    "eco_mid": snap.eco_estimate.mid_gold_per_month,
                    "hazards": len(snap.remembered_hazards),
                }
                for slot, snap in self.all_snapshots().items()
            },
        }
