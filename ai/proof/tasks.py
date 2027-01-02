"""Task-Score Benchmark Evaluator (#367): deterministic 0-100 scoring across 5 skill tasks.

Evaluates any unified `MatchTrace` (tick-by-tick `lives`, `data/research/matches/` JSONL,
or single/multi-tick `eye.json`) against repeatable Stronghold Crusader skill benchmarks:
  1. `seasoning_apples`       — apple harvest rate & uptime per farm (Seasoning / 40-Farm)
  2. `eco_growth_curve`       — population, woodcutters, workshops, zero-idle-gold (10k-Eco)
  3. `castle_fortification`   — manned turrets, heavy towers, ballistas/mangonels, walls/moat
  4. `combined_arms_and_siege`— European barracks share, field siege engines, counter mix
  5. `assault_efficiency`     — enemy damage per unit/gold spent, zero stalled storms
"""

from __future__ import annotations

import json
import math
import os
import statistics
from dataclasses import dataclass, field
from typing import Any

from ai.brain import battery, ground, works
from ai.proof.faults import (
    ARMOURY_BT,
    BARRACKS_BT,
    BARRACKS_UNITS,
    FIGHTER_UNITS,
    GATEHOUSES,
    HUT_BT,
    IDLE_GOLD_MIN,
    IRON_MINE_BT,
    KEEPS,
    LORD,
    MARKET_BT,
    MERC_UNITS,
    PEASANT,
    QUARRY_BT,
    RANGED_UNITS,
    RECRUIT_BUILDINGS,
    TOWERS,
    WELL_BT,
    WORKSHOPS,
    apart,
    building_gold_value,
    detect_faults,
    unit_gold_value,
)
from ai.proof.recording import MAP_SIZE, MatchTrace, load_recording

TASK_NAMES: tuple[str, ...] = (
    "seasoning_apples",
    "eco_growth_curve",
    "castle_fortification",
    "combined_arms_and_siege",
    "assault_efficiency",
)

# Grounded SHC unit / building constants (reused from ai/brain/* & ai/catalog/units.json)
APPLE_FARM_BT = 32  # BT_APPLEFARM
GRANARY_BT = 19  # BT_GRANARY
APPLE_FARMER_UT = works.WORKS[works.APPLE_FARM]["worker"]  # 13
FRUIT_WARE = works.FRUIT  # 13
MONTH_TICKS = ground.MONTH_TICKS  # 800
TARGET_APPLES_PER_FARM_MONTH = 3.0  # source: ground.py APPLES_NEAR=3.55, near 5-9t=3.2

HEAVY_TOWERS = frozenset({77, 78})  # Square Tower (77), Round Tower (78)
DEFENSE_TOWER = 76  # Defense Turret (76)
LIGHT_TOWERS = frozenset({74, 75})  # Lookout (74), Perimeter (75)
TOWER_ENGINES = frozenset({battery.BALLISTA, 41})  # Ballista (61), Mangonel (41)
ENGINEER_UT = 30  # UT_E_ENGINEER
WALL_BT = 90
CASTLE_RADIUS = 55  # tiles around own keep counted as own perimeter fortification

FIELD_SIEGE_UNITS = frozenset(
    {39, 40, 58, 59, 60, 77}
)  # Catapult, Treb, Tower, Ram, Shield, FireBallista
BREACH_SUPPORT_UNITS = frozenset({5, 29, 30})  # Tunneler, Ladderman, Engineer
RANGED_ARM = frozenset({22, 23, 70, 72, 74})
HEAVY_MELEE_ARM = frozenset({25, 26, 27, 28, 75})
SKIRMISH_ARM = frozenset({24, 71, 73, 76})
COUNTER_SPECIALISTS = frozenset({23, 25, 26, 60, 74})  # Xbow, Pike, Mace, Shield, HArcher

# Apple farmer (UT_APPLE_FARMER=13) idle/blocked states from ai/catalog/states.json:
# 1 = RESTING (work="rests"), 6 = AWAITING_STORE_SPACE (work="stuck")
_IDLE_WORKER_STATES = frozenset({"1", "6"})
_IDLE_WORK_TAGS = frozenset({"rests", "stuck", "waits", "idle"})


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def _grade(score: float) -> str:
    if score >= 90.0:
        return "S"
    if score >= 80.0:
        return "A"
    if score >= 70.0:
        return "B"
    if score >= 55.0:
        return "C"
    if score >= 40.0:
        return "D"
    return "F"


def _normalize_popularity(raw: int | float) -> float:
    val = float(raw)
    return val / 100.0 if val > 100.0 else val


@dataclass(frozen=True, slots=True)
class TaskScore:
    """Deterministic 0-100 benchmark result for one skill task (#367)."""

    task_id: str
    title: str
    score: float
    grade: str
    weight: float
    subscores: dict[str, float] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "score": self.score,
            "grade": self.grade,
            "weight": self.weight,
            "subscores": dict(self.subscores),
            "metrics": dict(self.metrics),
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class TaskScoreReport:
    """Composite #367 Task-Score Benchmark Report across all 5 skill tasks."""

    source_path: str
    source_kind: str
    map_name: str | None
    seat: int
    first_tick: int
    last_tick: int
    composite_score: float
    composite_grade: str
    tasks: tuple[TaskScore, ...]

    @property
    def by_id(self) -> dict[str, TaskScore]:
        return {t.task_id: t for t in self.tasks}

    def get(self, task_id: str) -> TaskScore:
        return self.by_id[task_id]

    def to_dict(self) -> dict[str, Any]:
        return {
            "meta": {
                "source": self.source_path,
                "source_kind": self.source_kind,
                "map": self.map_name,
                "seat": self.seat,
                "first_tick": self.first_tick,
                "last_tick": self.last_tick,
                "composite_score": self.composite_score,
                "composite_grade": self.composite_grade,
            },
            "tasks": [t.to_dict() for t in self.tasks],
            "scores": {t.task_id: t.score for t in self.tasks},
        }

    def to_markdown(self) -> str:
        return format_tasks_markdown(self)

    def to_json(self) -> str:
        return format_tasks_json(self)


class _TraceView:
    """Pre-indexed view of a `MatchTrace` (works across `lives`, `match`, and `eye.json`)."""

    def __init__(self, trace: MatchTrace, seat: int):
        self.trace = trace
        self.seat = seat
        self.enemies = trace.enemies_of(seat)
        self.first_tick = trace.first_tick
        self.last_tick = max(trace.last_tick, trace.first_tick)
        self.span_ticks = max(0, self.last_tick - self.first_tick)
        self.has_lives_entities = bool(trace.lives.units or trace.lives.buildings)

        self.my_units = [u for u in trace.lives.units.values() if u.owner == seat]
        self.enemy_units = [u for u in trace.lives.units.values() if u.owner in self.enemies]
        self.my_buildings = [b for b in trace.lives.buildings.values() if b["is"][0] == seat]
        self.enemy_buildings = [
            b for b in trace.lives.buildings.values() if b["is"][0] in self.enemies
        ]

        # Own keep location (if spatial data exists)
        self.my_keep: tuple[int, int] | None = None
        for b in self.my_buildings:
            if b["is"][1] in KEEPS:
                ti = b["is"][2]
                self.my_keep = (ti % MAP_SIZE, ti // MAP_SIZE)
                break

        # Sorted aggregate frames for eye.json fallback
        self.agg_units = sorted(trace.aggregate_units, key=lambda pair: pair[0])
        self.agg_buildings = sorted(trace.aggregate_buildings, key=lambda pair: pair[0])

        # Player timeline
        self.p_ticks, self.p_states = trace.player_timeline(seat)
        # Fault findings reused cleanly from ai/proof/faults.py
        self.faults = detect_faults(trace, seat=seat)

    def peak_building_count(self, kinds: set[int] | frozenset[int]) -> int:
        if self.my_buildings:
            events: list[tuple[int, int]] = []
            for b in self.my_buildings:
                if b["is"][1] in kinds:
                    events.append((int(b["born"]), 1))
                    if b["gone"] is not None:
                        events.append((int(b["gone"]), -1))
            events.sort(key=lambda pair: (pair[0], pair[1]))
            cur, best = 0, 0
            for _, delta in events:
                cur += delta
                if cur > best:
                    best = cur
            return best
        if self.agg_buildings:
            return max(
                (
                    sum(
                        cnt
                        for (owner, k), cnt in frame.items()
                        if owner == self.seat and k in kinds
                    )
                    for _, frame in self.agg_buildings
                ),
                default=0,
            )
        return 0

    def distinct_unit_counts(self, seat: int | None = None) -> dict[int, int]:
        """Count distinct units raised per kind in `lives`, or peak per kind in `eye.json`."""
        target = self.seat if seat is None else seat
        counts: dict[int, int] = {}
        if self.trace.lives.units:
            for life in self.trace.lives.units.values():
                if life.owner == target:
                    counts[life.kind] = counts.get(life.kind, 0) + 1
            return counts
        if self.agg_units:
            for _, frame in self.agg_units:
                for (owner, kind), cnt in frame.items():
                    if owner == target:
                        counts[kind] = max(counts.get(kind, 0), cnt)
        return counts


# ---- Task 1: seasoning_apples ----


def _score_seasoning_apples(view: _TraceView) -> TaskScore:
    farms = [b for b in view.my_buildings if b["is"][1] == APPLE_FARM_BT]
    granaries = [b for b in view.my_buildings if b["is"][1] == GRANARY_BT]
    peak_farms = view.peak_building_count({APPLE_FARM_BT})
    peak_granaries = view.peak_building_count({GRANARY_BT})

    if peak_farms == 0:
        return TaskScore(
            task_id="seasoning_apples",
            title="Seasoning & Apple Harvest",
            score=0.0,
            grade="F",
            weight=0.20,
            subscores={"harvest_rate": 0.0, "farmer_uptime": 0.0, "layout_and_granary": 0.0},
            metrics={
                "peak_farms": 0,
                "peak_granaries": peak_granaries,
                "apples_harvested": 0,
                "farm_months": 0.0,
                "apples_per_farm_month": 0.0,
                "farmer_uptime": 0.0,
            },
            notes=("No apple farms built.",),
        )

    # 1. Compute active farm-months
    if farms:
        total_farm_ticks = 0
        for b in farms:
            born = int(b["born"])
            end = int(b["gone"]) if b["gone"] is not None else view.last_tick
            total_farm_ticks += max(1, end - born)
        farm_months = max(total_farm_ticks / MONTH_TICKS, peak_farms * 0.25)
    else:
        span_months = max(1.0, view.span_ticks / MONTH_TICKS) if view.span_ticks > 0 else 1.0
        farm_months = peak_farms * span_months

    # 2. Measure gross apples delivered via positive increments in g13 (plus trace.months if higher)
    ware_key = f"g{FRUIT_WARE}"
    apple_series = [int(st.get(ware_key, 0)) for st in view.p_states if ware_key in st]
    gross_from_goods = 0
    if len(apple_series) >= 2:
        for prev, nxt in zip(apple_series, apple_series[1:], strict=False):
            if nxt > prev:
                gross_from_goods += nxt - prev
    elif len(apple_series) == 1 and view.span_ticks == 0:
        # Single-tick eye.json snapshot: use current apple stock as proxy for 1 active month
        gross_from_goods = apple_series[0]

    gross_from_months = 0
    for m in view.trace.months:
        made = m.get("made")
        if isinstance(made, dict):
            gross_from_months += int(made.get("fruit", made.get(str(FRUIT_WARE), 0)) or 0)

    apples_harvested = max(gross_from_goods, gross_from_months)
    apples_per_farm_month = apples_harvested / max(0.25, farm_months)
    harvest_rate_score = _clamp(100.0 * (apples_per_farm_month / TARGET_APPLES_PER_FARM_MONTH))

    # 3. Farmer uptime / working share
    farmers = [u for u in view.my_units if u.kind == APPLE_FARMER_UT]
    meanings = view.trace.lives.meanings
    if farmers:
        total_active = 0
        total_tracked = 0
        for life in farmers:
            end_t = life.gone if life.gone is not None else view.last_tick
            if life.did:
                for idx_d, entry in enumerate(life.did):
                    t0 = entry[0]
                    t1 = life.did[idx_d + 1][0] if idx_d + 1 < len(life.did) else end_t
                    dt = max(1, t1 - t0)
                    key = entry[1]
                    parts = key.split("|")
                    state_code = parts[1] if len(parts) >= 2 else ""
                    info = meanings.get(key) or {}
                    is_idle = (
                        bool(info.get("waits"))
                        or info.get("work") in _IDLE_WORK_TAGS
                        or state_code in _IDLE_WORKER_STATES
                    )
                    total_tracked += dt
                    if not is_idle:
                        total_active += dt
            else:
                dt = max(1, end_t - life.born)
                # Without state changes, infer activity from movement ticks
                moved = len(life.ticks) > 1
                total_tracked += dt
                if moved:
                    total_active += dt
        staffing_ratio = min(1.0, len(farmers) / max(1, peak_farms))
        working_ratio = total_active / max(1, total_tracked)
        farmer_uptime = 0.65 * working_ratio + 0.35 * staffing_ratio
    elif farms:
        # Check building staffing logs (`fared`) when unit lives are absent
        staffed = sum(1 for b in farms if b["fared"] and b["fared"][-1][3] > 0)
        farmer_uptime = staffed / len(farms) if any(b["fared"] for b in farms) else 0.5
    else:
        u_counts = view.distinct_unit_counts()
        farmer_cnt = u_counts.get(APPLE_FARMER_UT, 0)
        farmer_uptime = min(1.0, farmer_cnt / max(1, peak_farms))
        if farmer_cnt == 0 and apples_harvested > 0:
            farmer_uptime = 0.6

    uptime_score = _clamp(100.0 * farmer_uptime)

    # 4. Granary proximity & seasoning stagger coverage
    median_dist: float | None = None
    stagger_groups = 1
    if peak_granaries == 0:
        layout_score = 0.0
    elif farms and granaries:
        g_coords = [(g["is"][2] % MAP_SIZE, g["is"][2] // MAP_SIZE) for g in granaries]
        dists = [
            min(apart((f["is"][2] % MAP_SIZE, f["is"][2] // MAP_SIZE), gc) for gc in g_coords)
            for f in farms
        ]
        median_dist = round(float(statistics.median(dists)), 1)
        # <= 12 tiles optimal (80 pts), degrades to 15 pts at 45+ tiles
        prox = _clamp(80.0 - max(0.0, median_dist - 12.0) * 2.0, 15.0, 80.0)
        # Staggering check: multiple distinct build waves (>= 200 ticks apart) earn +20 seasoning bonus
        born_ticks = sorted(int(f["born"]) for f in farms)
        if len(born_ticks) >= 2:
            groups = 1
            last_g = born_ticks[0]
            for bt in born_ticks[1:]:
                if bt - last_g >= 200:
                    groups += 1
                    last_g = bt
            stagger_groups = groups
            stagger_bonus = 20.0 if groups >= 2 else 8.0
        else:
            stagger_bonus = 10.0
        layout_score = _clamp(prox + stagger_bonus)
    else:
        layout_score = 80.0

    raw_score = 0.50 * harvest_rate_score + 0.30 * uptime_score + 0.20 * layout_score
    if peak_granaries == 0:
        raw_score = min(raw_score, 20.0)
    score = round(_clamp(raw_score), 1)

    notes: list[str] = []
    if peak_granaries == 0:
        notes.append("Missing granary caps apple score.")
    if apples_per_farm_month < 1.5:
        notes.append(f"Low apple yield ({apples_per_farm_month:.2f}/farm-month).")
    if farmer_uptime < 0.65:
        notes.append(f"High apple-farmer idle share (uptime {farmer_uptime * 100:.0f}%).")
    if not notes:
        notes.append(
            f"Strong apple yield ({apples_per_farm_month:.2f}/farm-month across {peak_farms} farms)."
        )

    return TaskScore(
        task_id="seasoning_apples",
        title="Seasoning & Apple Harvest",
        score=score,
        grade=_grade(score),
        weight=0.20,
        subscores={
            "harvest_rate": round(harvest_rate_score, 1),
            "farmer_uptime": round(uptime_score, 1),
            "layout_and_granary": round(layout_score, 1),
        },
        metrics={
            "peak_farms": peak_farms,
            "peak_granaries": peak_granaries,
            "apples_harvested": apples_harvested,
            "farm_months": round(farm_months, 2),
            "apples_per_farm_month": round(apples_per_farm_month, 2),
            "farmer_uptime": round(farmer_uptime, 3),
            "median_granary_dist": median_dist,
            "stagger_groups": stagger_groups,
        },
        notes=tuple(notes),
    )


# ---- Task 2: eco_growth_curve ----


def _score_eco_growth_curve(view: _TraceView) -> TaskScore:
    pops = [int(st.get("population", 0)) for st in view.p_states if "population" in st]
    housings = [int(st.get("housing", 0)) for st in view.p_states if "housing" in st]
    pop_ratings = [
        _normalize_popularity(st["popularity"]) for st in view.p_states if "popularity" in st
    ]
    golds = [
        int(st.get("g15", st.get("gold", 0))) for st in view.p_states if "g15" in st or "gold" in st
    ]

    peak_pop = max(pops, default=0)
    peak_housing = max(housings, default=0)
    avg_popularity = round(sum(pop_ratings) / len(pop_ratings), 1) if pop_ratings else 50.0
    peak_gold = max(golds, default=0)

    peak_woodcutters = view.peak_building_count({HUT_BT})
    peak_workshops = view.peak_building_count(WORKSHOPS)
    has_armory = view.peak_building_count({ARMOURY_BT}) > 0
    has_market = view.peak_building_count({MARKET_BT}) > 0
    extractors = view.peak_building_count({QUARRY_BT, IRON_MINE_BT})

    # 1. Population & popularity health (target: 48+ pop, popularity >= 75)
    pop_base = min(1.0, peak_pop / 48.0) * 80.0
    pop_bonus = _clamp((avg_popularity - 40.0) / 55.0 * 20.0, 0.0, 20.0) if peak_pop > 0 else 0.0
    population_score = _clamp(pop_base + pop_bonus)

    # 2. Woodcutter & resource backbone (target: >= 8 woodcutters + market/quarry/mines)
    wood_part = min(1.0, peak_woodcutters / 8.0) * 70.0
    res_part = min(1.0, ((1 if has_market else 0) + min(2, extractors)) / 3.0) * 30.0
    woodcutters_score = _clamp(wood_part + res_part)

    # 3. Workshops & Armory (target: >= 6 weapon workshops + armory)
    workshops_score = _clamp(min(1.0, peak_workshops / 6.0) * 80.0 + (20.0 if has_armory else 0.0))

    # 4. Zero-idle-gold score (penalizes sitting on >= 1500g without workshops/army)
    idle_faults = [f for f in view.faults if f.category == "idle_treasury_and_workers"]
    u_counts = view.distinct_unit_counts()
    total_fighters = sum(cnt for k, cnt in u_counts.items() if k in FIGHTER_UNITS)
    idle_peasants = u_counts.get(PEASANT, 0)

    activity_gate = min(
        1.0,
        (
            min(2, peak_woodcutters)
            + min(2, peak_workshops)
            + (1 if peak_pop >= 16 else 0)
            + (1 if total_fighters >= 6 else 0)
        )
        / 3.0,
    )

    idle_ticks = 0
    tracked_ticks = 0
    peak_idle_gold = 0
    if view.p_ticks:
        for i, t in enumerate(view.p_ticks):
            st = view.p_states[i]
            g = int(st.get("g15", st.get("gold", 0)))
            dt = (
                max(1, view.p_ticks[i + 1] - t)
                if i + 1 < len(view.p_ticks)
                else max(1, view.last_tick - t)
            )
            tracked_ticks += dt
            under_invested = peak_workshops < 3 or total_fighters < 12 or bool(idle_faults)
            if g >= IDLE_GOLD_MIN and under_invested:
                idle_ticks += dt
                peak_idle_gold = max(peak_idle_gold, g)
    idle_gold_fraction = idle_ticks / max(1, tracked_ticks)

    if activity_gate == 0.0:
        zero_idle_gold_score = 0.0
    else:
        penalty = idle_gold_fraction * 70.0
        if peak_idle_gold >= IDLE_GOLD_MIN:
            penalty += min(30.0, (peak_idle_gold - IDLE_GOLD_MIN) / 100.0)
        if idle_faults:
            penalty = max(penalty, 45.0 + min(40.0, len(idle_faults) * 15.0))
        zero_idle_gold_score = _clamp((100.0 - penalty) * activity_gate)

    score = round(
        _clamp(
            0.30 * population_score
            + 0.20 * woodcutters_score
            + 0.25 * workshops_score
            + 0.25 * zero_idle_gold_score
        ),
        1,
    )

    notes: list[str] = []
    if idle_faults or idle_gold_fraction > 0.25:
        notes.append(
            f"Idle treasury detected (peak {peak_idle_gold}g, {idle_gold_fraction * 100:.0f}% idle)."
        )
    if peak_workshops < 3:
        notes.append(f"Only {peak_workshops} weapon workshops built.")
    if peak_woodcutters < 4:
        notes.append(f"Only {peak_woodcutters} woodcutter huts built.")
    if not notes:
        notes.append(
            f"Healthy macro curve: pop {peak_pop}, {peak_woodcutters} woodcutters, "
            f"{peak_workshops} workshops, low idle gold."
        )

    return TaskScore(
        task_id="eco_growth_curve",
        title="Economy Growth Curve",
        score=score,
        grade=_grade(score),
        weight=0.20,
        subscores={
            "population": round(population_score, 1),
            "woodcutters": round(woodcutters_score, 1),
            "workshops": round(workshops_score, 1),
            "zero_idle_gold": round(zero_idle_gold_score, 1),
        },
        metrics={
            "peak_population": peak_pop,
            "peak_housing": peak_housing,
            "avg_popularity": avg_popularity,
            "peak_gold": peak_gold,
            "peak_woodcutters": peak_woodcutters,
            "peak_workshops": peak_workshops,
            "has_armory": has_armory,
            "has_market": has_market,
            "extractors": extractors,
            "idle_peasants": idle_peasants,
            "idle_gold_fraction": round(idle_gold_fraction, 3),
            "idle_treasury_faults": len(idle_faults),
        },
        notes=tuple(notes),
    )


# ---- Task 3: castle_fortification ----


def _score_castle_fortification(view: _TraceView) -> TaskScore:
    heavy_towers = view.peak_building_count(HEAVY_TOWERS)
    defense_towers = view.peak_building_count({DEFENSE_TOWER})
    light_towers = view.peak_building_count(LIGHT_TOWERS)
    total_towers = heavy_towers + defense_towers + light_towers

    # 1. Heavy towers (target: 3+ heavy towers; square/round=1.0, defense=0.7, light=0.35)
    weighted_towers = heavy_towers * 1.0 + defense_towers * 0.7 + light_towers * 0.35
    heavy_towers_score = _clamp(100.0 * (weighted_towers / 3.0))

    # 2. Manned turrets
    u_counts = view.distinct_unit_counts()
    ranged_total = sum(u_counts.get(k, 0) for k in RANGED_UNITS)
    manned_towers = 0
    manned_shooters = 0
    if total_towers > 0 and view.my_buildings and view.my_units:
        tower_boxes = []
        for b in view.my_buildings:
            if b["is"][1] in TOWERS:
                ti = b["is"][2]
                bx, by = ti % MAP_SIZE, ti // MAP_SIZE
                bw, bd = int(b["is"][3]), int(b["is"][4])
                tower_boxes.append((bx - 1, by - 1, bx + bw, by + bd, int(b["born"]), b["gone"]))
        tower_hit: set[int] = set()
        for life in view.my_units:
            if life.kind not in RANGED_UNITS:
                continue
            on_any = False
            # Check reason `mans_tower` OR spatial overlap with any own tower
            if any("|mans_tower|" in entry[1] for entry in life.did):
                on_any = True
                if tower_boxes:
                    tower_hit.add(0)
            for idx_t, (x0, y0, x1, y1, tb, tg) in enumerate(tower_boxes):
                sample_t = max(life.born, tb)
                if tg is not None and sample_t >= tg:
                    continue
                if life.gone is not None and sample_t >= life.gone:
                    continue
                # Check start and end tile of the shooter
                for check_t in (sample_t, (life.gone - 1) if life.gone else view.last_tick):
                    ux, uy = life.tile(check_t)
                    if x0 <= ux <= x1 and y0 <= uy <= y1:
                        on_any = True
                        tower_hit.add(idx_t)
                        break
                if idx_t in tower_hit and on_any:
                    break
            if on_any:
                manned_shooters += 1
        manned_towers = len(tower_hit)
        target_garrison = max(4, total_towers * 4)
        manned_turrets_score = _clamp(
            55.0 * (manned_towers / max(1, total_towers))
            + 45.0 * min(1.0, manned_shooters / target_garrison)
        )
    elif total_towers > 0:
        # Aggregate eye.json fallback: credit ranged units manning standing towers
        target_garrison = max(4, total_towers * 4)
        manned_shooters = min(ranged_total, target_garrison)
        manned_towers = min(total_towers, ranged_total // 2)
        manned_turrets_score = _clamp(100.0 * min(1.0, ranged_total / target_garrison))
    else:
        manned_turrets_score = 0.0

    # 3. Ballistas & Mangonels (target: >= 2 turret engines with engineers/crews)
    ballistas = u_counts.get(battery.BALLISTA, 0)
    mangonels = u_counts.get(41, 0)
    engine_events = sum(
        1 for ev in view.trace.events if ev.get("name") in ("ballista_manned", "ballista_ordered")
    )
    total_engines = max(ballistas + mangonels, engine_events)
    engineers = u_counts.get(ENGINEER_UT, 0)
    manned_events = sum(1 for ev in view.trace.events if ev.get("name") == "ballista_manned")
    has_crew = engineers >= 2 or manned_events > 0
    if total_engines == 0:
        engines_score = 0.0
    else:
        base_eng = min(1.0, total_engines / float(battery.NUMBER)) * 100.0
        engines_score = _clamp(base_eng if has_crew else base_eng * 0.65)

    # 4. Walls, Gatehouses & Moat perimeter
    if view.my_keep is not None:
        wall_tiles = sum(
            1 for xy in view.trace.wall_tiles if apart(xy, view.my_keep) <= CASTLE_RADIUS
        )
        moat_tiles = sum(
            1 for xy in view.trace.moat_tiles if apart(xy, view.my_keep) <= CASTLE_RADIUS
        )
    else:
        wall_tiles = len(view.trace.wall_tiles)
        moat_tiles = len(view.trace.moat_tiles)
    wall_buildings = view.peak_building_count({WALL_BT})
    effective_walls = max(wall_tiles, wall_buildings)
    gatehouses = view.peak_building_count(GATEHOUSES)
    wells_and_traps = view.peak_building_count({WELL_BT, 67, 68})
    ring_closed = any(ev.get("name") == "ring_closed" for ev in view.trace.events)

    wall_pts = 45.0 if ring_closed else min(1.0, effective_walls / 40.0) * 45.0
    moat_pts = min(1.0, moat_tiles / 30.0) * 35.0
    aux_pts = min(20.0, (12.0 if gatehouses > 0 else 0.0) + min(8.0, wells_and_traps * 4.0))
    perimeter_score = _clamp(wall_pts + moat_pts + aux_pts)

    score = round(
        _clamp(
            0.25 * heavy_towers_score
            + 0.25 * manned_turrets_score
            + 0.25 * engines_score
            + 0.25 * perimeter_score
        ),
        1,
    )

    notes: list[str] = []
    if total_towers == 0:
        notes.append("No defensive towers built.")
    elif manned_shooters == 0:
        notes.append("Towers are unmanned by ranged troops.")
    if total_engines == 0:
        notes.append("No tower ballistas or mangonels deployed.")
    if effective_walls == 0 and moat_tiles == 0:
        notes.append("No wall or moat perimeter detected around keep.")
    if not notes:
        notes.append(
            f"Fortified castle: {heavy_towers} heavy towers, {manned_shooters} garrison shooters, "
            f"{total_engines} turret engines, {effective_walls} wall / {moat_tiles} moat tiles."
        )

    return TaskScore(
        task_id="castle_fortification",
        title="Castle Fortification & Defense",
        score=score,
        grade=_grade(score),
        weight=0.20,
        subscores={
            "heavy_towers": round(heavy_towers_score, 1),
            "manned_turrets": round(manned_turrets_score, 1),
            "turret_engines": round(engines_score, 1),
            "walls_and_moat": round(perimeter_score, 1),
        },
        metrics={
            "heavy_towers": heavy_towers,
            "total_towers": total_towers,
            "manned_towers": manned_towers,
            "manned_shooters": manned_shooters,
            "ballistas": ballistas,
            "mangonels": mangonels,
            "engineers": engineers,
            "wall_tiles": effective_walls,
            "moat_tiles": moat_tiles,
            "gatehouses": gatehouses,
            "ring_closed": ring_closed,
        },
        notes=tuple(notes),
    )


# ---- Task 4: combined_arms_and_siege ----


def _score_combined_arms_and_siege(view: _TraceView) -> TaskScore:
    u_counts = view.distinct_unit_counts()
    barracks_cnt = sum(u_counts.get(k, 0) for k in BARRACKS_UNITS)
    merc_cnt = sum(u_counts.get(k, 0) for k in MERC_UNITS)
    trained_total = barracks_cnt + merc_cnt

    field_siege_cnt = sum(u_counts.get(k, 0) for k in FIELD_SIEGE_UNITS)
    shield_cnt = u_counts.get(60, 0)
    heavy_siege_cnt = field_siege_cnt - shield_cnt
    breach_support_cnt = sum(u_counts.get(k, 0) for k in BREACH_SUPPORT_UNITS)

    # 1. European barracks share (target: >= 50% of trained troops from Barracks)
    if trained_total == 0:
        barracks_share = 0.0
        barracks_share_score = 0.0
    else:
        barracks_share = barracks_cnt / trained_total
        barracks_share_score = _clamp(100.0 * min(1.0, barracks_share / 0.50))

    # 2. Field siege engines & breach tools (target: >= 3 weighted siege points)
    siege_points = heavy_siege_cnt * 1.0 + shield_cnt * 0.4 + breach_support_cnt * 0.35
    siege_score = _clamp(100.0 * min(1.0, siege_points / 3.0))

    # 3. Counter mix diversity (ranged + heavy melee + skirmish + siege + specialist counters)
    ranged_cnt = sum(u_counts.get(k, 0) for k in RANGED_ARM)
    heavy_melee_cnt = sum(u_counts.get(k, 0) for k in HEAVY_MELEE_ARM)
    skirmish_cnt = sum(u_counts.get(k, 0) for k in SKIRMISH_ARM)
    siege_arm_cnt = field_siege_cnt + breach_support_cnt
    counter_specialists = sum(u_counts.get(k, 0) for k in COUNTER_SPECIALISTS)

    arms_present = [
        cnt for cnt in (ranged_cnt, heavy_melee_cnt, skirmish_cnt, siege_arm_cnt) if cnt > 0
    ]
    total_comb = sum(arms_present)
    if total_comb == 0:
        counter_mix_score = 0.0
        distinct_arms = 0
    else:
        distinct_arms = sum(1 for c in arms_present if c >= 2 or (c / total_comb) >= 0.08)
        # Normalized Shannon entropy over the 4 combat arms
        entropy = 0.0
        for c in arms_present:
            p = c / total_comb
            entropy -= p * math.log2(p)
        norm_entropy = entropy / 2.0  # log2(4) = 2.0
        arm_breadth = min(1.0, distinct_arms / 3.0) * 50.0
        balance_pts = norm_entropy * 35.0
        specialist_pts = min(15.0, counter_specialists * 2.5)
        counter_mix_score = _clamp(arm_breadth + balance_pts + specialist_pts)

    score = round(
        _clamp(0.35 * barracks_share_score + 0.35 * siege_score + 0.30 * counter_mix_score),
        1,
    )

    notes: list[str] = []
    has_barracks = view.peak_building_count({BARRACKS_BT}) > 0
    if trained_total > 0 and barracks_cnt == 0:
        notes.append(
            "Merc-only army trap: 0% European barracks units"
            + (" despite standing Barracks." if has_barracks else ".")
        )
    if field_siege_cnt == 0:
        notes.append("Zero field siege engines deployed.")
    if distinct_arms <= 1 and total_comb > 0:
        notes.append("Single-arm monoculture lacking counter mix.")
    if not notes:
        notes.append(
            f"Balanced combined arms: {barracks_share * 100:.0f}% barracks, "
            f"{field_siege_cnt} field siege engines, {distinct_arms} combat arms."
        )

    return TaskScore(
        task_id="combined_arms_and_siege",
        title="Combined Arms & Field Siege",
        score=score,
        grade=_grade(score),
        weight=0.20,
        subscores={
            "barracks_share": round(barracks_share_score, 1),
            "field_siege": round(siege_score, 1),
            "counter_mix": round(counter_mix_score, 1),
        },
        metrics={
            "barracks_units": barracks_cnt,
            "merc_units": merc_cnt,
            "barracks_share": round(barracks_share, 3),
            "field_siege_engines": field_siege_cnt,
            "breach_support_units": breach_support_cnt,
            "ranged_units": ranged_cnt,
            "heavy_melee_units": heavy_melee_cnt,
            "counter_specialists": counter_specialists,
            "distinct_arms": distinct_arms,
        },
        notes=tuple(notes),
    )


# ---- Task 5: assault_efficiency ----


def _score_assault_efficiency(view: _TraceView) -> TaskScore:
    enemy_damage_gold = 0.0
    own_loss_gold = 0.0
    enemy_units_killed = 0
    enemy_buildings_razed = 0
    enemy_recruit_razed = 0
    enemy_lord_killed = False
    enemy_lord_dmg_frac = 0.0
    estimated_single_snapshot = False

    my_uids = {u.uid for u in view.my_units}

    if view.has_lives_entities:
        # 1. Damage dealt to enemy units (from harms or kill attribution)
        for u in view.enemy_units:
            credited_dmg = 0
            for _, _, loss, h in u.harms:
                if loss > 0 and (h.owner == view.seat or h.uid in my_uids):
                    credited_dmg += loss
            killed_by_us = u.gone is not None and (u.killer in my_uids or credited_dmg > 0)
            if u.kind == LORD:
                enemy_lord_dmg_frac = max(
                    enemy_lord_dmg_frac,
                    1.0 if killed_by_us else min(1.0, credited_dmg / max(1, u.most)),
                )
                if killed_by_us:
                    enemy_lord_killed = True
                    enemy_damage_gold += 1000.0
                    enemy_units_killed += 1
                    continue
            if killed_by_us:
                enemy_damage_gold += unit_gold_value(u.kind)
                enemy_units_killed += 1
            elif credited_dmg > 0:
                enemy_damage_gold += unit_gold_value(u.kind) * min(
                    1.0, credited_dmg / max(1, u.most)
                )

        # 2. Damage dealt to enemy buildings
        for b in view.enemy_buildings:
            b_kind = int(b["is"][1])
            b_max = max(1, int(b["is"][5]))
            credited = sum(
                loss
                for _, _, loss, h in b["harms"]
                if loss > 0 and (h.owner == view.seat or h.uid in my_uids)
            )
            if b["gone"] is not None and credited > 0:
                enemy_damage_gold += building_gold_value(b_kind)
                enemy_buildings_razed += 1
                if b_kind in RECRUIT_BUILDINGS:
                    enemy_recruit_razed += 1
            elif credited > 0:
                enemy_damage_gold += building_gold_value(b_kind) * min(1.0, credited / b_max)

        # 3. Own losses (dead + damaged combat units)
        for u in view.my_units:
            if u.kind not in FIGHTER_UNITS:
                continue
            if u.gone is not None:
                own_loss_gold += unit_gold_value(u.kind)
            else:
                lost_hp = max(0, u.most - u.health(view.last_tick))
                if lost_hp > 0:
                    own_loss_gold += unit_gold_value(u.kind) * min(1.0, lost_hp / max(1, u.most))
    elif len(view.agg_units) >= 2 or len(view.agg_buildings) >= 2:
        # Multi-tick eye.json aggregate fallback: measure gold value destroyed between first & last
        if len(view.agg_units) >= 2:
            first_u, last_u = view.agg_units[0][1], view.agg_units[-1][1]
            for (owner, kind), cnt0 in first_u.items():
                delta = cnt0 - last_u.get((owner, kind), 0)
                if delta <= 0:
                    continue
                if owner in view.enemies:
                    enemy_damage_gold += delta * unit_gold_value(kind)
                    enemy_units_killed += delta
                    if kind == LORD:
                        enemy_lord_killed = True
                        enemy_lord_dmg_frac = 1.0
                elif owner == view.seat and kind in FIGHTER_UNITS:
                    own_loss_gold += delta * unit_gold_value(kind)
        if len(view.agg_buildings) >= 2:
            first_b, last_b = view.agg_buildings[0][1], view.agg_buildings[-1][1]
            for (owner, kind), cnt0 in first_b.items():
                delta = cnt0 - last_b.get((owner, kind), 0)
                if delta > 0 and owner in view.enemies:
                    enemy_damage_gold += delta * building_gold_value(kind)
                    enemy_buildings_razed += delta
                    if kind in RECRUIT_BUILDINGS:
                        enemy_recruit_razed += delta
    else:
        # Single-tick eye.json snapshot fallback
        estimated_single_snapshot = True
        my_army_gold = sum(
            cnt * unit_gold_value(k)
            for k, cnt in view.distinct_unit_counts(view.seat).items()
            if k in FIGHTER_UNITS
        )
        foe_army_gold = sum(
            cnt * unit_gold_value(k)
            for foe in view.enemies
            for k, cnt in view.distinct_unit_counts(foe).items()
            if k in FIGHTER_UNITS
        )
        if my_army_gold > 0:
            enemy_damage_gold = my_army_gold
            own_loss_gold = max(60.0, foe_army_gold)

    # Storm/assault faults from ai/proof/faults.py (DRY reuse!)
    stalled_faults = [f for f in view.faults if f.category == "assault_stalled_before_lord"]
    staging_faults = [f for f in view.faults if f.category == "bad_staging_under_fire"]
    fortress_faults = [f for f in view.faults if f.category == "unanswered_siege_or_fortress"]
    storm_fail_events = sum(
        1 for ev in view.trace.events if ev.get("name") in ("storm_fails", "storm_breaks_off")
    )
    storm_win_events = sum(1 for ev in view.trace.events if ev.get("name") == "storm_wins")
    if storm_win_events > 0:
        enemy_lord_killed = True
        enemy_lord_dmg_frac = 1.0

    # 1. Gold exchange efficiency
    if enemy_damage_gold > 0.0:
        gold_ratio = enemy_damage_gold / max(60.0, own_loss_gold)
        exchange_score = _clamp(100.0 * (1.0 - math.exp(-0.95 * gold_ratio)))
    else:
        gold_ratio = 0.0
        exchange_score = 0.0

    # 2. Zero stalled storms score
    assault_occurred = (
        enemy_damage_gold > 0.0
        or own_loss_gold > 0.0
        or bool(stalled_faults)
        or bool(staging_faults)
        or bool(fortress_faults)
        or storm_fail_events > 0
        or storm_win_events > 0
    )
    if not assault_occurred:
        zero_stalls_score = 0.0
    else:
        stall_penalty = (
            len(stalled_faults) * 45.0
            + len(staging_faults) * 20.0
            + len(fortress_faults) * 25.0
            + storm_fail_events * 15.0
        )
        zero_stalls_score = _clamp(100.0 - stall_penalty)

    # 3. Objective impact (lord kill / razed buildings / lord pressure)
    if enemy_lord_killed:
        objective_score = 100.0
    else:
        bldg_pts = min(80.0, enemy_buildings_razed * 15.0 + enemy_recruit_razed * 25.0)
        lord_pts = enemy_lord_dmg_frac * 80.0
        kill_pts = min(50.0, enemy_units_killed * 4.0)
        objective_score = _clamp(max(bldg_pts, lord_pts, kill_pts))

    score = round(
        _clamp(0.45 * exchange_score + 0.35 * zero_stalls_score + 0.20 * objective_score),
        1,
    )

    notes: list[str] = []
    if not assault_occurred:
        notes.append("No offensive combat or enemy damage recorded.")
    if stalled_faults:
        notes.append(f"{len(stalled_faults)} stalled storm(s) detected before enemy Lord.")
    if staging_faults:
        notes.append(f"{len(staging_faults)} bad staging / scattered arrival incident(s).")
    if fortress_faults:
        notes.append(f"{len(fortress_faults)} unanswered fortress melee bleed(s).")
    if enemy_lord_killed:
        notes.append("Enemy Lord eliminated.")
    if not notes:
        notes.append(
            f"Clean assault efficiency: {enemy_damage_gold:.0f}g enemy damage vs "
            f"{own_loss_gold:.0f}g own losses (ratio {gold_ratio:.2f}x), 0 stalled storms."
        )

    return TaskScore(
        task_id="assault_efficiency",
        title="Assault & Siege Efficiency",
        score=score,
        grade=_grade(score),
        weight=0.20,
        subscores={
            "exchange_efficiency": round(exchange_score, 1),
            "zero_stalled_storms": round(zero_stalls_score, 1),
            "objective_impact": round(objective_score, 1),
        },
        metrics={
            "enemy_damage_gold": round(enemy_damage_gold, 1),
            "own_loss_gold": round(own_loss_gold, 1),
            "gold_exchange_ratio": round(gold_ratio, 3),
            "enemy_units_killed": enemy_units_killed,
            "enemy_buildings_razed": enemy_buildings_razed,
            "enemy_lord_killed": enemy_lord_killed,
            "stalled_storm_faults": len(stalled_faults),
            "staging_faults": len(staging_faults),
            "unanswered_fortress_faults": len(fortress_faults),
            "storm_fail_events": storm_fail_events,
            "estimated_from_single_snapshot": estimated_single_snapshot,
        },
        notes=tuple(notes),
    )


def score_tasks(
    trace: MatchTrace | str | os.PathLike[str],
    seat: int | None = None,
    *,
    record_path: str | os.PathLike[str] | None = None,
    log_path: str | os.PathLike[str] | None = None,
) -> TaskScoreReport:
    """Evaluate all 5 repeatable skill tasks on a recording and return a 0-100 report (#367)."""
    resolved_trace = (
        trace
        if isinstance(trace, MatchTrace)
        else load_recording(trace, record_path=record_path, log_path=log_path)
    )
    resolved_seat = resolved_trace.resolve_seat(seat)
    view = _TraceView(resolved_trace, resolved_seat)

    tasks = (
        _score_seasoning_apples(view),
        _score_eco_growth_curve(view),
        _score_castle_fortification(view),
        _score_combined_arms_and_siege(view),
        _score_assault_efficiency(view),
    )
    total_weight = sum(t.weight for t in tasks)
    composite = round(
        sum(t.score * t.weight for t in tasks) / max(1e-9, total_weight),
        1,
    )

    return TaskScoreReport(
        source_path=resolved_trace.source_path,
        source_kind=resolved_trace.source_kind,
        map_name=resolved_trace.map_name,
        seat=resolved_seat,
        first_tick=resolved_trace.first_tick,
        last_tick=resolved_trace.last_tick,
        composite_score=composite,
        composite_grade=_grade(composite),
        tasks=tasks,
    )


def format_tasks_markdown(report: TaskScoreReport) -> str:
    """Render #367 Task-Score Benchmark Report as crisp Markdown."""
    lines = [
        "# Task-Score Benchmark Report (#367)",
        "",
        f"- **Source:** `{report.source_path}` ({report.source_kind})"
        f" | **Map:** {report.map_name or 'unknown'}"
        f" | **Seat:** {report.seat}"
        f" | **Ticks:** {report.first_tick}..{report.last_tick}",
        f"- **Composite Score:** **{report.composite_score:.1f} / 100** "
        f"(Grade **{report.composite_grade}**)",
        "",
        "| Task | Score | Grade | Subscores | Notes |",
        "|---|---:|:---:|---|---|",
    ]
    for task in report.tasks:
        subs = ", ".join(f"{k}={v:.0f}" for k, v in task.subscores.items())
        note = " ".join(task.notes)
        lines.append(
            f"| `{task.task_id}` | {task.score:.1f} | **{task.grade}** | {subs} | {note} |"
        )
    return "\n".join(lines) + "\n"


def format_tasks_json(report: TaskScoreReport) -> str:
    """Render #367 Task-Score Benchmark Report as structured JSON."""
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"


__all__ = [
    "TASK_NAMES",
    "TaskScore",
    "TaskScoreReport",
    "format_tasks_json",
    "format_tasks_markdown",
    "score_tasks",
]
