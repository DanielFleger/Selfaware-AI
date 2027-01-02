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
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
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
EARLY_MATCH_CUTOFF_TICKS = 4800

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

FORT_BUILDING_TYPES: frozenset[int] = frozenset(
    (
        *facts.TOWERS,
        *facts.GATES,
        facts.BRIDGE_TYPE,
        facts.MANGONEL_BUILDING_TYPE,
        facts.BALLISTA_BUILDING_TYPE,
    )
)

# Fortification structural weights distinguishing heavy stone bunkers (Square/Round towers +
# tower engines) from basic 1-gatehouse / 1-tower balanced openings.
FORT_BUILDING_WEIGHTS: Mapping[int, float] = MappingProxyType(
    {
        facts.TOWER_LOOKOUT_TYPE: 1.0,
        facts.TOWER_PERIMETER_TYPE: 1.0,
        facts.TOWER_DEFENSE_TYPE: 1.5,
        facts.TOWER_SQUARE_TYPE: 2.0,
        facts.TOWER_ROUND_TYPE: 2.0,
        facts.GATEHOUSE_LARGE_TYPE: 1.0,
        facts.GATEHOUSE_SMALL_TYPE: 1.0,
        facts.BRIDGE_TYPE: 0.5,
        facts.MANGONEL_BUILDING_TYPE: 1.5,
        facts.BALLISTA_BUILDING_TYPE: 1.5,
    }
)


def _chebyshev(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _normalize(weights: Mapping[str, float], keys: tuple[str, ...]) -> dict[str, float]:
    total = sum(max(0.0, float(weights.get(k, 0.0))) for k in keys)
    if total <= 1e-12:
        uniform = 1.0 / len(keys)
        return {k: uniform for k in keys}
    return {k: max(0.0, float(weights.get(k, 0.0))) / total for k in keys}


def _shannon_entropy_bits(probs: Mapping[str, float]) -> float:
    h = 0.0
    for p in probs.values():
        fp = float(p)
        if fp > 1e-15:
            h -= fp * math.log2(fp)
    return max(0.0, h)


def exposure_log_likelihood(
    count: int | float,
    rate: float,
    exposure_ticks: float,
    *,
    rate_period_ticks: float = 1.0,
) -> float:
    """Poisson count log-likelihood `n * log(lam) - lam * tau` over observed exposure `tau`.

    Implements Doctrine Section 8.2: zero (or non-positive) exposure contributes strictly
    `0.0` — never negative evidence for unobserved intervals.
    """
    tau = float(exposure_ticks) / max(1e-9, float(rate_period_ticks))
    if tau <= 0.0:
        return 0.0
    n = max(0.0, float(count))
    lam = float(rate)
    if lam <= 0.0:
        if n <= 0.0:
            return 0.0
        raise ValueError(f"Positive count={n} cannot occur under non-positive rate={lam}")
    if n <= 0.0:
        return -lam * tau
    return n * math.log(lam) - lam * tau


@dataclass(frozen=True)
class ObservationEvent:
    """One-time timestamped L0 evidence event deduplicated by `event_id` per epoch."""

    event_id: str
    enemy_slot: int
    tick: int
    posture_likelihoods: Mapping[str, float] = field(default_factory=lambda: MappingProxyType({}))
    weight: float = 1.0
    role_delta: Mapping[str, float] = field(default_factory=lambda: MappingProxyType({}))
    hazard: tuple[int, int, str] | None = None
    breach_tile: tuple[int, int] | None = None
    note: str = ""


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
    posture_entropy_bits: float = 0.0
    censored_ticks: int = 0
    seen_event_count: int = 0
    duplicate_frames_dropped: int = 0
    out_of_order_frames_dropped: int = 0
    future_events_dropped: int = 0


def _compute_posture_target(
    *,
    approaching_count: int,
    field_count: int,
    raider_count: int,
    eco_building_count: int,
    fort_building_count: int,
    fort_index: float = 0.0,
    home_defenders: int,
    siege_count: int,
    heavy_count: int,
    ranged_count: int,
    early_match: bool,
) -> tuple[dict[str, float], list[str]]:
    """Compute target state log-odds for a fixed cue set in early (`<= 4800`) or late regime.

    Recalibrated (Opus E) so an ordinary balanced castle garrison (10-20 archers/guards +
    keep/basic gatehouse or 1-2 towers) keeps `P(turtle)` moderate (< 0.45) and preserves
    distinct pack strategies, while a genuinely heavy fortification + dense static defender
    turtle (multiple towers/high fortification index + low afield mobility) strongly raises
    `P(turtle)`.
    """
    likelihoods: dict[str, float] = {p: 1.0 for p in POSTURES}
    notes: list[str] = []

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

    eff_fort = fort_index if fort_index > 0.0 else float(fort_building_count)
    heavy_fort_turtle = field_count <= 2 and (
        (eff_fort >= 7.0 and (home_defenders >= 10 or eff_fort >= 10.0))
        or (fort_building_count >= 4 and home_defenders >= 14)
        or (eff_fort >= 6.0 and home_defenders >= 18)
    )
    moderate_fort = field_count <= 2 and (
        (fort_building_count >= 3 and eff_fort >= 4.0) or (eff_fort >= 4.0 and home_defenders >= 12)
    )
    ordinary_garrison = field_count <= 2 and home_defenders >= 10

    if heavy_fort_turtle:
        likelihoods["turtle"] *= 2.5
        likelihoods["rush"] *= 0.45
        likelihoods["raid"] *= 0.65
        notes.append(
            f"heavy_turtle:forts={fort_building_count},idx={eff_fort:.1f},home_def={home_defenders}"
        )
    elif moderate_fort:
        likelihoods["turtle"] *= 1.40
        likelihoods["rush"] *= 0.78
        likelihoods["raid"] *= 0.88
        notes.append(
            f"mod_fort:forts={fort_building_count},idx={eff_fort:.1f},home_def={home_defenders}"
        )
    elif ordinary_garrison:
        # Normal balanced castle garrison (10-20 guards without a heavy tower bunker):
        # keeps steady-state P(turtle) ~ 0.35 (< 0.45) so packs never collapse to eco.growth_first.
        likelihoods["turtle"] *= 1.28
        likelihoods["rush"] *= 0.82
        likelihoods["raid"] *= 0.90
        notes.append(f"garrison:forts={fort_building_count},home_def={home_defenders}")

    if siege_count >= 2 or (siege_count >= 1 and (heavy_count + ranged_count) >= 6):
        likelihoods["siege_mass"] *= 3.1
        likelihoods["raid"] *= 0.6
        notes.append(f"siege={siege_count},heavy={heavy_count}")

    target = {p: POSTURE_EVIDENCE_GAIN * math.log(max(1e-6, likelihoods[p])) for p in POSTURES}
    return target, notes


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
        reset_on_rewind: bool = False,
    ) -> None:
        self.observer = int(observer)
        self.enemy_slot = int(enemy_slot)
        self.load_epoch = int(load_epoch)
        self.forget_ticks = max(200, int(forget_ticks))
        self.turn_rate = max(0.0, min(0.35, float(turn_rate)))
        self.role_prior_strength = max(0.1, float(role_prior_strength))
        self.reset_on_rewind = bool(reset_on_rewind)

        # Continuous-time decay rates guaranteeing exact semigroup invariance across cadences
        self._k_posture: float = (
            math.log(2.0) / float(self.forget_ticks)
            - math.log(max(1e-6, 1.0 - self.turn_rate)) / BELIEF_REF_STEP_TICKS
        )
        self._k_role: float = math.log(2.0) / (2.0 * float(self.forget_ticks))

        self._last_tick = 0
        self._initialized = False
        self._state_log_odds: dict[str, float] = {p: 0.0 for p in POSTURES}
        self._event_log_odds: dict[str, float] = {p: 0.0 for p in POSTURES}
        self._prev_state_target_early: dict[str, float] | None = None
        self._prev_state_target_late: dict[str, float] | None = None
        self._posture_probs: dict[str, float] = dict(DEFAULT_POSTURE_PRIOR)
        self._role_counts: dict[str, float] = {r: self.role_prior_strength for r in ROLE_NAMES}
        self._event_role_counts: dict[str, float] = {r: 0.0 for r in ROLE_NAMES}
        self._prev_role_target: dict[str, float] | None = None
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
        self._seen_event_ids: set[str] = set()
        self._censored_ticks: int = 0
        self._duplicate_frames_dropped: int = 0
        self._out_of_order_frames_dropped: int = 0
        self._future_events_dropped: int = 0

    def reset(self, load_epoch: int) -> None:
        self.load_epoch = int(load_epoch)
        self._last_tick = 0
        self._initialized = False
        self._state_log_odds = {p: 0.0 for p in POSTURES}
        self._event_log_odds = {p: 0.0 for p in POSTURES}
        self._prev_state_target_early = None
        self._prev_state_target_late = None
        self._posture_probs = dict(DEFAULT_POSTURE_PRIOR)
        self._role_counts = {r: self.role_prior_strength for r in ROLE_NAMES}
        self._event_role_counts = {r: 0.0 for r in ROLE_NAMES}
        self._prev_role_target = None
        self._eco_interval = EcoInterval(40.0, 100.0, 180.0, 0.1, 0.0)
        self._remembered_hazards.clear()
        self._remembered_breaches.clear()
        self._evidence_notes.clear()
        self._seen_event_ids.clear()
        self._censored_ticks = 0
        self._duplicate_frames_dropped = 0
        self._out_of_order_frames_dropped = 0
        self._future_events_dropped = 0

    def _refresh_posture_probs(self) -> None:
        combined = {p: self._state_log_odds[p] + self._event_log_odds[p] for p in POSTURES}
        max_lo = max(combined.values())
        unnorm = {p: math.exp(combined[p] - max_lo) for p in POSTURES}
        self._posture_probs = _normalize(unnorm, POSTURES)

    def _apply_one_time_events(
        self,
        events: Sequence[ObservationEvent],
        current_tick: int,
        notes: list[str],
    ) -> int:
        applied = 0
        cur_t = int(current_tick)
        for ev in events:
            if ev.enemy_slot != self.enemy_slot:
                continue
            ev_t = int(ev.tick)
            # Fail-closed: NEVER apply events timestamped in the future (or negative ticks)
            # and never poison `_seen_event_ids` with rejected future IDs.
            if ev_t > cur_t or ev_t < 0:
                self._future_events_dropped += 1
                continue
            if ev.event_id in self._seen_event_ids:
                continue
            self._seen_event_ids.add(ev.event_id)
            applied += 1
            age_ticks = cur_t - ev_t
            ev_posture_decay = math.exp(-self._k_posture * float(age_ticks))
            ev_role_decay = math.exp(-self._k_role * float(age_ticks))
            weight = max(0.0, float(ev.weight))
            if ev.posture_likelihoods and weight > 0.0:
                for p in POSTURES:
                    lik = float(ev.posture_likelihoods.get(p, 1.0))
                    self._event_log_odds[p] += ev_posture_decay * weight * math.log(max(1e-6, lik))
            if ev.role_delta:
                for r in ROLE_NAMES:
                    delta = max(0.0, float(ev.role_delta.get(r, 0.0)))
                    if delta > 0.0:
                        self._event_role_counts[r] += ev_role_decay * delta
            if ev.hazard is not None:
                hx, hy, hkind = ev.hazard
                self._remembered_hazards[(int(hx), int(hy))] = str(hkind)
            if ev.breach_tile is not None:
                self._remembered_breaches.add((int(ev.breach_tile[0]), int(ev.breach_tile[1])))
            if ev.note:
                notes.append(f"event:{ev.event_id}={ev.note}")
        return applied

    def record_visibility_gap(
        self,
        missing_ticks: int,
        *,
        current_tick: int | None = None,
    ) -> OpponentBeliefSnapshot:
        """Treat a visibility gap as censored evidence: inflate entropy & widen intervals.

        Never fabricates enemy spawns, deaths, hazards, or repeated confirmations during
        missing ticks.
        """
        gap = max(0, int(missing_ticks))
        if gap == 0:
            return self.snapshot()

        self._censored_ticks += gap
        posture_decay = math.exp(-self._k_posture * float(gap))
        role_decay = math.exp(-self._k_role * float(gap))
        for p in POSTURES:
            self._state_log_odds[p] *= posture_decay
            self._event_log_odds[p] *= posture_decay
        for r in ROLE_NAMES:
            # Decay smoothly toward prior without inventing deaths or new spawns
            self._role_counts[r] = self.role_prior_strength + role_decay * (
                self._role_counts[r] - self.role_prior_strength
            )
            self._event_role_counts[r] *= role_decay
        self._refresh_posture_probs()

        # Widen economy uncertainty interval while preserving midpoint (no fabricated collapse/boom)
        gap_atten = math.exp(-float(gap) / float(self.forget_ticks))
        prev = self._eco_interval
        new_cov = round(max(0.0, prev.coverage * gap_atten), 3)
        new_conf = round(max(0.05, prev.confidence * gap_atten), 3)
        mid = prev.mid_gold_per_month
        prev_half = max(0.0, 0.5 * (prev.high_gold_per_month - prev.low_gold_per_month))
        prev_rel = prev_half / max(1.0, mid)
        widened_rel = min(0.90, prev_rel + 0.35 * (1.0 - gap_atten))
        self._eco_interval = EcoInterval(
            low_gold_per_month=round(max(5.0, mid * (1.0 - widened_rel)), 2),
            mid_gold_per_month=mid,
            high_gold_per_month=round(mid * (1.0 + widened_rel), 2),
            confidence=new_conf,
            coverage=new_cov,
        )

        if current_tick is not None and int(current_tick) > self._last_tick:
            self._last_tick = int(current_tick)
        else:
            self._last_tick += gap
        self._evidence_notes = [*self._evidence_notes, f"visibility_gap={gap}"][-8:]
        return self.snapshot()

    def update(
        self,
        seat_view: SeatView,
        *,
        breach_tiles: tuple[tuple[int, int], ...] = (),
        events: Sequence[ObservationEvent] = (),
        missing_ticks: int = 0,
        reset_on_rewind: bool | None = None,
    ) -> OpponentBeliefSnapshot:
        """Apply one canonical `(observer, epoch, enemy, tick)` L0 observation step."""
        if not isinstance(seat_view, SeatView):
            raise TypeError("OpponentBelief.update requires an immutable L0 SeatView")
        if seat_view.me != self.observer:
            raise ValueError(
                f"Seat isolation violation: belief observer={self.observer} got SeatView.me={seat_view.me}"
            )
        if seat_view.load_epoch != self.load_epoch:
            self.reset(seat_view.load_epoch)

        tick = int(seat_view.tick)
        eff_reset_on_rewind = (
            self.reset_on_rewind if reset_on_rewind is None else bool(reset_on_rewind)
        )
        # Canonical frame check: cleanly handle rewind (`tick < last_tick`) and duplicate
        # (`tick == last_tick`) frames without corrupting state. Duplicate-tick distinct
        # one-time `event_id`s are still accepted while duplicate state frames are dropped.
        if self._initialized and tick < self._last_tick:
            if eff_reset_on_rewind:
                self.reset(seat_view.load_epoch)
            else:
                self._out_of_order_frames_dropped += 1
                return self.snapshot()
        elif self._initialized and tick == self._last_tick:
            self._duplicate_frames_dropped += 1
            if events:
                ev_notes: list[str] = []
                applied = self._apply_one_time_events(events, tick, ev_notes)
                if applied > 0:
                    self._refresh_posture_probs()
                    if ev_notes:
                        self._evidence_notes = [*self._evidence_notes, *ev_notes][-8:]
            return self.snapshot()

        if missing_ticks > 0:
            self.record_visibility_gap(missing_ticks)

        prev_tick = self._last_tick
        dt = max(0, tick - prev_tick)
        eff_dt = float(dt) if dt > 0 else (BELIEF_REF_STEP_TICKS if not self._initialized else 0.0)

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

        curr_role_target = {r: self.role_prior_strength + float(role_obs[r]) for r in ROLE_NAMES}

        vis_buildings = enemy_seat.visible_buildings if enemy_seat is not None else {}
        eco_building_count = sum(
            cnt for bt, cnt in vis_buildings.items() if bt in ECO_BUILDING_GOLD_RATE
        )
        fort_building_count = sum(
            cnt for bt, cnt in vis_buildings.items() if bt in FORT_BUILDING_TYPES
        )
        fort_index = sum(
            cnt * FORT_BUILDING_WEIGHTS.get(bt, 1.0)
            for bt, cnt in vis_buildings.items()
            if bt in FORT_BUILDING_TYPES
        )
        siege_count = role_obs["siege_breach"]
        raider_count = role_obs["fire_raider"] + role_obs["stealth_strike"]
        heavy_count = role_obs["heavy_melee"]
        ranged_count = role_obs["ranged_dps"]

        # 2. Compute persistent-state posture targets for BOTH early (<= 4800) and late (> 4800)
        # regimes so the continuous-time ODE integral over `[prev_tick, tick]` splits analytically
        # at `EARLY_MATCH_CUTOFF_TICKS = 4800` with exact semigroup invariance across any cadence.
        curr_target_early, notes_early = _compute_posture_target(
            approaching_count=approaching_count,
            field_count=field_count,
            raider_count=raider_count,
            eco_building_count=eco_building_count,
            fort_building_count=fort_building_count,
            fort_index=fort_index,
            home_defenders=home_defenders,
            siege_count=siege_count,
            heavy_count=heavy_count,
            ranged_count=ranged_count,
            early_match=True,
        )
        curr_target_late, notes_late = _compute_posture_target(
            approaching_count=approaching_count,
            field_count=field_count,
            raider_count=raider_count,
            eco_building_count=eco_building_count,
            fort_building_count=fort_building_count,
            fort_index=fort_index,
            home_defenders=home_defenders,
            siege_count=siege_count,
            heavy_count=heavy_count,
            ranged_count=ranged_count,
            early_match=False,
        )
        notes.extend(notes_early if tick <= EARLY_MATCH_CUTOFF_TICKS else notes_late)

        # 3. Persistent-state exact continuous-time semigroup integral over `[t0, t1]`:
        # apply PREVIOUS observed cues over elapsed interval, splitting analytically at
        # `EARLY_MATCH_CUTOFF_TICKS` so 4-tick vs 80-tick (or unaligned) cadences agree to < 1e-14.
        if eff_dt > 0.0:
            role_keep = math.exp(-self._k_role * eff_dt)
            role_alpha = 1.0 - role_keep
            applied_role = (
                self._prev_role_target
                if (self._initialized and self._prev_role_target is not None)
                else curr_role_target
            )
            for r in ROLE_NAMES:
                self._role_counts[r] = (
                    role_keep * self._role_counts[r] + role_alpha * applied_role[r]
                )
                self._event_role_counts[r] *= role_keep

            posture_keep = math.exp(-self._k_posture * eff_dt)
            applied_early = (
                self._prev_state_target_early
                if (self._initialized and self._prev_state_target_early is not None)
                else curr_target_early
            )
            applied_late = (
                self._prev_state_target_late
                if (self._initialized and self._prev_state_target_late is not None)
                else curr_target_late
            )
            if dt > 0:
                t0 = float(prev_tick)
                t1 = float(tick)
            else:
                # First observation at tick == 0 integrates purely in early regime over `eff_dt`.
                t0 = 0.0
                t1 = eff_dt
            cutoff = float(EARLY_MATCH_CUTOFF_TICKS)
            if t1 <= cutoff:
                alpha_early = 1.0 - posture_keep
                alpha_late = 0.0
            elif t0 >= cutoff:
                alpha_early = 0.0
                alpha_late = 1.0 - posture_keep
            else:
                keep_after_cutoff = math.exp(-self._k_posture * (t1 - cutoff))
                alpha_early = keep_after_cutoff - posture_keep
                alpha_late = 1.0 - keep_after_cutoff

            for p in POSTURES:
                self._state_log_odds[p] = (
                    posture_keep * self._state_log_odds[p]
                    + alpha_early * applied_early[p]
                    + alpha_late * applied_late[p]
                )
                self._event_log_odds[p] *= posture_keep

        self._prev_role_target = curr_role_target
        self._prev_state_target_early = curr_target_early
        self._prev_state_target_late = curr_target_late
        self._last_tick = tick
        self._initialized = True

        # 4. Apply deduplicated one-time timestamped events (decayed from each event's own tick!)
        if events:
            self._apply_one_time_events(events, tick, notes)

        self._refresh_posture_probs()

        # 5. Interval economy estimate strictly from visible buildings & visible military volume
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

        # 6. Post-trigger hazard memory (only triggered foreign hazards enter L0 SeatView)
        for h in seat_view.visible_hazards:
            if h.owner == self.enemy_slot and h.triggered:
                self._remembered_hazards[(h.x, h.y)] = h.kind
                notes.append(f"hazard_triggered={h.kind}@{h.x},{h.y}")

        for tile in breach_tiles:
            self._remembered_breaches.add((int(tile[0]), int(tile[1])))

        self._evidence_notes = notes[-8:]
        return self.snapshot()

    def snapshot(self) -> OpponentBeliefSnapshot:
        combined_roles = {r: self._role_counts[r] + self._event_role_counts[r] for r in ROLE_NAMES}
        role_comp = _normalize(combined_roles, ROLE_NAMES)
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
            posture_entropy_bits=round(_shannon_entropy_bits(self._posture_probs), 6),
            censored_ticks=self._censored_ticks,
            seen_event_count=len(self._seen_event_ids),
            duplicate_frames_dropped=self._duplicate_frames_dropped,
            out_of_order_frames_dropped=self._out_of_order_frames_dropped,
            future_events_dropped=self._future_events_dropped,
        )


class SeatBeliefTracker:
    """Seat-isolated manager holding independent `OpponentBelief` instances per enemy slot."""

    def __init__(
        self,
        observer: int,
        *,
        load_epoch: int = 0,
        reset_on_rewind: bool = False,
    ) -> None:
        self.observer = int(observer)
        self._load_epoch = int(load_epoch)
        self.reset_on_rewind = bool(reset_on_rewind)
        self._by_enemy: dict[int, OpponentBelief] = {}

    @property
    def load_epoch(self) -> int:
        return self._load_epoch

    def reset(self, load_epoch: int) -> None:
        self._load_epoch = int(load_epoch)
        self._by_enemy.clear()

    def record_visibility_gap(
        self,
        missing_ticks: int,
        *,
        enemy_slot: int | None = None,
        current_tick: int | None = None,
    ) -> Mapping[int, OpponentBeliefSnapshot]:
        """Apply a censored visibility gap to one enemy or all tracked enemies.

        When `enemy_slot` is specified for an unknown/untracked slot, returns an empty
        mapping WITHOUT mutating any other tracked enemy.
        """
        if enemy_slot is not None:
            slot_i = int(enemy_slot)
            belief = self._by_enemy.get(slot_i)
            if belief is None:
                return MappingProxyType({})
            return MappingProxyType(
                {slot_i: belief.record_visibility_gap(missing_ticks, current_tick=current_tick)}
            )
        snapshots: dict[int, OpponentBeliefSnapshot] = {}
        for slot in sorted(self._by_enemy):
            snapshots[slot] = self._by_enemy[slot].record_visibility_gap(
                missing_ticks, current_tick=current_tick
            )
        return MappingProxyType(snapshots)

    def observe(
        self,
        seat_view: SeatView,
        *,
        breaches_by_enemy: Mapping[int, tuple[tuple[int, int], ...]] | None = None,
        events: Sequence[ObservationEvent] = (),
        missing_ticks: int = 0,
        reset_on_rewind: bool | None = None,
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

        eff_reset_on_rewind = (
            self.reset_on_rewind if reset_on_rewind is None else bool(reset_on_rewind)
        )
        tick = int(seat_view.tick)
        if eff_reset_on_rewind and any(
            b._initialized and tick < b._last_tick for b in self._by_enemy.values()
        ):
            self.reset(seat_view.load_epoch)

        snapshots: dict[int, OpponentBeliefSnapshot] = {}
        for slot in sorted(seat_view.enemies):
            belief = self._by_enemy.get(slot)
            if belief is None:
                belief = OpponentBelief(
                    self.observer,
                    slot,
                    load_epoch=self._load_epoch,
                    reset_on_rewind=self.reset_on_rewind,
                )
                self._by_enemy[slot] = belief
            breaches = () if breaches_by_enemy is None else breaches_by_enemy.get(slot, ())
            slot_events = tuple(ev for ev in events if ev.enemy_slot == slot)
            snapshots[slot] = belief.update(
                seat_view,
                breach_tiles=breaches,
                events=slot_events,
                missing_ticks=missing_ticks,
                reset_on_rewind=eff_reset_on_rewind,
            )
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
