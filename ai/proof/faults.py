"""Automated post-match fault detector (#441) and report exporter (#366).

Scans any unified `MatchTrace` (tick-by-tick `lives`, `data/research/matches/` JSONL,
`eye.json`, or `ucp3.log`) in a single event-driven pass (< 1s for 30,000 ticks) and
ranks the most expensive mistakes by estimated gold cost descending.

All eight backlog fault categories are detected:
  1. `assault_stalled_before_lord`   (#393)
  2. `bad_staging_under_fire`        (#421 / #441 / #397)
  3. `fire_or_plague_losses`         (#430)
  4. `idle_treasury_and_workers`
  5. `stockpile_or_eco_mistake`      (#395)
  6. `army_cap_or_merc_only_trap`
  7. `unanswered_siege_or_fortress`  (#414 / #419)
  8. `forecast_vs_outcome_mismatch`  (#426 / ai/eye/foretold.py)
"""

from __future__ import annotations

import collections
import json
import statistics
from bisect import bisect_right
from dataclasses import dataclass, field
from typing import Any, Sequence

from ai.brain import ground, raid, units
from ai.brain import situation as sit
from ai.eye import foretold
from ai.eye import lives as lived
from ai.eye import scene as scenes
from ai.proof.recording import GOLD_WARE, MAP_SIZE, MatchTrace, build_foretold_seen

FAULT_CATEGORIES = (
    "assault_stalled_before_lord",
    "bad_staging_under_fire",
    "fire_or_plague_losses",
    "idle_treasury_and_workers",
    "stockpile_or_eco_mistake",
    "army_cap_or_merc_only_trap",
    "unanswered_siege_or_fortress",
    "forecast_vs_outcome_mismatch",
)

# Unit classifications from ai/brain/units.py and ai/brain/situation.py (zero duplication)
BARRACKS_UNITS = frozenset(k for k, u in units.UNITS.items() if u.raised == "barracks")
MERC_UNITS = frozenset(k for k, u in units.UNITS.items() if u.raised == "mercenary_post")
SIEGE_UNITS = frozenset(k for k, u in units.UNITS.items() if u.raised == "siege")
OFFENSIVE_SIEGE = frozenset({5, 29, 39, 40, 41, 58, 59, 60, 77})  # source: ai/catalog/units.json
MOAT_FILLERS = frozenset(k for k, u in units.UNITS.items() if u.fills_moats)
RANGED_UNITS = frozenset(sit.RANGED)
MELEE_UNITS = frozenset(sit.MELEE)
FIGHTER_UNITS = RANGED_UNITS | MELEE_UNITS | SIEGE_UNITS | {5, 29, 30}
PEASANT = sit.PEASANT  # source: ai/brain/situation.py PEASANT (1)
LORD = sit.LORD  # source: ai/brain/situation.py LORD (55)
ASSASSIN = sit.ASSASSIN  # source: ai/brain/situation.py ASSASSIN (73)
SLAVE = sit.RAIDERS[0]  # source: ai/brain/situation.py RAIDERS (71)
FIREFIGHTER = 53  # source: ai/eye/harm.py FIREFIGHTER (53)

# Building classifications from ai/eye/scene.py & ai/catalog/names_de.json
KEEPS = frozenset(scenes.KEEPS)  # source: ai/eye/scene.py KEEPS (40..44)
GATEHOUSES = frozenset(scenes.GATEHOUSES)  # source: ai/eye/scene.py GATEHOUSES (45, 46)
TOWERS = frozenset({74, 75, 76, 77, 78})  # source: ai/catalog/names_de.json towers
WORKSHOPS = frozenset({12, 13, 14, 15, 16})  # source: ai/brain/raid.py WORTH weapon workshops
RECRUIT_BUILDINGS = frozenset({8, 9, 11})  # merc post, barracks, armoury
BARRACKS_BT, MERC_POST_BT, ARMOURY_BT = 9, 8, 11  # source: ai/brain/raid.py WORTH
STOCKPILE_BT, MARKET_BT, WELL_BT, INN_BT = 10, 26, 27, 22  # source: ai/catalog/names_de.json
ENGINEERS_GUILD_BT = 24  # source: ai/brain/battery.py GUILD
QUARRY_BT, IRON_MINE_BT, HUT_BT = 20, 5, 3  # source: ai/brain/raid.py WORTH
BREW_CHAIN_BTS = frozenset({18, 31})  # brewery, hop farm (works.BOUGHT)
BREAD_CHAIN_BTS = frozenset({17, 30, 34})  # bakery, wheat farm, mill (works.BOUGHT)
WALL_BT = 90  # source: ai/catalog/names_de.json wall

# Harm & reason vocabularies from ai/catalog/status.json
RANGED_HARMS = frozenset({"arrow", "bolt", "stone", "engine"})  # source: ai/eye/foretold.py SHOTS
FIRE_HARMS = frozenset({"fire", "flames"})  # source: ai/catalog/status.json harm
PLAGUE_HARMS = frozenset({"plague", "cow"})  # source: OpenSHC cow biological warfare
# OpenSHC cow cloud damages (400/200/150) scaled by 0..3+ Apothecaries (100/80/60/40%)
PLAGUE_TICK_DAMAGES = frozenset({60, 80, 90, 120, 150, 160, 200, 240, 300, 320, 400})
STAGING_REASONS = frozenset(
    {
        "strike_gathers",
        "strike_waits",
        "raid_gathers",
        "host_gathers",
        "gather_for_strike",
        "strike_sappers",
    }
)  # source: ai/brain/army.py REASONS
ASSAULT_REASONS = frozenset(
    {"strike_lord", "host_storms", "strike_gathers", "strike_waits", "strike_leaves"}
)
HOME_GUARD_REASONS = frozenset({"mans_tower", "rings_home", "guard_home", "guards_lord"})

# Fault detector thresholds (all cited to issue specs or engine constants)
IDLE_GOLD_MIN = 1500  # source: #441 spec ("High idle gold >= 1,500g")
IDLE_PEASANTS_MIN = 4  # source: own choice #441 - 4+ campfire peasants waiting idle
STALL_CLOSE_TILES = 3  # source: ai/brain/strike.py STRUCK_FROM (melee reach to lord)
ASSAULT_ZONE_TILES = 45  # source: ai/brain/situation.py THREAT_RADIUS + margin
FORTRESS_ZONE_TILES = 50  # source: ai/brain/strike.py CASTLE
SCATTER_TICKS = 120  # source: #397 / own choice #441 - piecemeal arrival spread
SCATTER_TILES = 18  # source: #397 / own choice #441 - spatial spread under fire
FAR_STAGING_TILES = 68  # source: max archer range 54 (situation.RANGE) + 14 buffer
FORECAST_HIGH_SURVIVAL = 0.80  # source: #426 / #441 spec (>= 80% predicted survival)
FORECAST_SEVERE_LOSS = 0.50  # source: #426 / #441 spec (>= 50% actual losses)
WORKER_REPLACEMENT_GOLD = 15.0  # source: own choice #441 - opportunity cost of a lost worker
ALE_WARE = 14  # source: ai/brain/works.py ALE
ALE_LOT_GOLD = 100.0  # source: shc-lexicon goods.json ale buy lot (5 pieces)
MERC_PREMIUM_GOLD = 25.0  # source: ai/catalog/units.json Arab vs barracks gold delta


@dataclass(frozen=True, slots=True)
class FaultFinding:
    """Single ranked post-match mistake detected by the #441 fault analyzer."""

    tick: int
    tile: tuple[int, int]
    seat: int
    category: str
    gold_cost: float
    summary: str
    code_ref: str
    severity: str = "medium"
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "tile": [self.tile[0], self.tile[1]],
            "seat": self.seat,
            "category": self.category,
            "gold_cost": self.gold_cost,
            "severity": self.severity,
            "summary": self.summary,
            "code_ref": self.code_ref,
            "details": self.details,
        }


def _severity(gold_cost: float) -> str:
    if gold_cost >= 1000.0:
        return "critical"
    if gold_cost >= 400.0:
        return "high"
    if gold_cost >= 150.0:
        return "medium"
    return "low"


def apart(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def unit_gold_value(kind: int) -> float:
    if kind in units.UNITS:
        return float(units.price(kind))
    if kind == LORD:
        return 1000.0
    if scenes.GROUP.get(kind) == "worker" or kind == PEASANT:
        return WORKER_REPLACEMENT_GOLD
    return 20.0


def building_gold_value(kind: int) -> float:
    if kind in raid.WORTH:
        return float(raid.WORTH[kind])
    if kind in TOWERS:
        return 250.0
    if kind in GATEHOUSES:
        return 200.0
    return 60.0


def health_loss_gold(kind: int, loss: int, max_health: int) -> float:
    return unit_gold_value(kind) * min(1.0, max(0, loss) / max(1, max_health))


def _building_xy(b: dict[str, Any]) -> tuple[int, int]:
    tile_int = b["is"][2]
    return tile_int % MAP_SIZE, tile_int // MAP_SIZE


def _unit_reason_at(life: lived.Life, tick: int) -> tuple[str | None, str | None, str | None]:
    """Return `(reason, state_code, full_key)` at `tick` in O(log N)."""
    if not life.did:
        return None, None, None
    idx = bisect_right(life.did, tick, key=lambda entry: entry[0]) - 1
    if idx < 0:
        return None, None, None
    key = life.did[idx][1]
    parts = key.split("|")
    state = parts[1] if len(parts) >= 2 else None
    reason = parts[3] if len(parts) >= 4 and parts[3] else None
    return reason, state, key


def _stationary_at(life: lived.Life, tick: int, min_ticks: int = 15, radius: int = 2) -> bool:
    """True when `life` remained within `radius` tiles around `tick` for at least `min_ticks`."""
    idx = bisect_right(life.ticks, tick) - 1
    if idx < 0:
        return False
    cur_int = life.tiles[idx]
    cx, cy = cur_int % MAP_SIZE, cur_int // MAP_SIZE
    first_t = life.ticks[idx]
    i = idx - 1
    while i >= 0:
        tx, ty = life.tiles[i] % MAP_SIZE, life.tiles[i] // MAP_SIZE
        if max(abs(tx - cx), abs(ty - cy)) > radius:
            break
        first_t = life.ticks[i]
        i -= 1
    last_t = tick
    j = idx + 1
    while j < len(life.ticks):
        tx, ty = life.tiles[j] % MAP_SIZE, life.tiles[j] // MAP_SIZE
        if max(abs(tx - cx), abs(ty - cy)) > radius:
            last_t = max(last_t, life.ticks[j] - 1)
            break
        last_t = life.ticks[j]
        j += 1
    else:
        end_t = life.gone if life.gone is not None else tick + min_ticks
        last_t = max(last_t, end_t)
    return (last_t - first_t) >= min_ticks


def _median_tile(tiles: Sequence[tuple[int, int]]) -> tuple[int, int]:
    if not tiles:
        return (0, 0)
    xs = [t[0] for t in tiles]
    ys = [t[1] for t in tiles]
    return int(round(statistics.median(xs))), int(round(statistics.median(ys)))


def _cluster_events(
    items: list[dict[str, Any]],
    *,
    tick_gap: int = 400,
    tile_radius: int = 16,
) -> list[list[dict[str, Any]]]:
    """Greedy spatiotemporal clustering of `(tick, tile)` incident records."""
    ordered = sorted(items, key=lambda it: (it["tick"], it["tile"]))
    clusters: list[list[dict[str, Any]]] = []
    for item in ordered:
        placed = False
        for cluster in reversed(clusters):
            last = cluster[-1]
            if item["tick"] - last["tick"] > tick_gap:
                break
            if apart(item["tile"], last["tile"]) <= tile_radius:
                cluster.append(item)
                placed = True
                break
        if not placed:
            clusters.append([item])
    return clusters


class _MatchIndex:
    """Pre-indexed unit/building views computed once in O(N) for all 8 fault detectors."""

    def __init__(self, trace: MatchTrace, seat: int):
        self.trace = trace
        self.seat = seat
        self.allies = trace.allies_of(seat)
        self.enemies = trace.enemies_of(seat)

        self.my_units: list[lived.Life] = []
        self.my_fighters: list[lived.Life] = []
        self.my_melee: list[lived.Life] = []
        self.my_peasants: list[lived.Life] = []
        self.enemy_units: list[lived.Life] = []
        self.enemy_lords: dict[int, lived.Life] = {}
        self.enemy_ranged: list[lived.Life] = []
        self.by_number: dict[int, list[lived.Life]] = collections.defaultdict(list)

        for life in trace.lives.units.values():
            self.by_number[life.number].append(life)
            if life.owner == seat:
                self.my_units.append(life)
                if life.kind in FIGHTER_UNITS:
                    self.my_fighters.append(life)
                if life.kind in MELEE_UNITS:
                    self.my_melee.append(life)
                if life.kind == PEASANT or any(k == PEASANT for _, _, k, _ in life.been):
                    self.my_peasants.append(life)
            elif life.owner in self.enemies:
                self.enemy_units.append(life)
                if life.kind == LORD:
                    self.enemy_lords[life.owner] = life
                if life.kind in RANGED_UNITS or life.kind in (61, 77):
                    self.enemy_ranged.append(life)

        self.my_buildings: list[dict[str, Any]] = []
        self.enemy_buildings: list[dict[str, Any]] = []
        self.keeps: dict[int, tuple[int, int]] = {}
        self.my_stockpiles: list[dict[str, Any]] = []
        self.my_workshops: list[dict[str, Any]] = []
        self.my_towers: list[dict[str, Any]] = []
        self.my_wells: list[dict[str, Any]] = []

        for b in trace.lives.buildings.values():
            owner, kind = b["is"][0], b["is"][1]
            xy = _building_xy(b)
            if kind in KEEPS:
                self.keeps[owner] = xy
            if owner == seat:
                self.my_buildings.append(b)
                if kind == STOCKPILE_BT:
                    self.my_stockpiles.append(b)
                elif kind in WORKSHOPS:
                    self.my_workshops.append(b)
                elif kind in TOWERS:
                    self.my_towers.append(b)
                elif kind == WELL_BT:
                    self.my_wells.append(b)
            elif owner in self.enemies:
                self.enemy_buildings.append(b)

        # Fallback enemy keep position from enemy lord birth position
        for enemy_seat, lord_life in self.enemy_lords.items():
            self.keeps.setdefault(enemy_seat, lord_life.tile(lord_life.born))

        self.my_keep = self.keeps.get(seat) or self._fallback_home()

    def _fallback_home(self) -> tuple[int, int]:
        if self.my_buildings:
            return _building_xy(self.my_buildings[0])
        if self.my_units:
            return self.my_units[0].tile(self.my_units[0].born)
        return (200, 200)

    def unit_by_number(self, number: int, tick: int) -> lived.Life | None:
        candidates = self.by_number.get(number, ())
        for life in candidates:
            if life.born <= tick and (life.gone is None or tick <= life.gone):
                return life
        for life in candidates:
            if life.born <= tick:
                return life
        return candidates[0] if candidates else None

    def enemy_shooters_covering(self, tile: tuple[int, int], tick: int) -> int:
        tx, ty = tile
        count = 0
        for shooter in self.enemy_ranged:
            if tick < shooter.born or (shooter.gone is not None and tick >= shooter.gone):
                continue
            r = sit.RANGE.get(shooter.kind, 85 if shooter.kind == 61 else 54)
            sx, sy = shooter.tile(tick)
            dx, dy = sx - tx, sy - ty
            if dx * dx + dy * dy <= r * r:
                count += 1
        return count

    def enemy_ranged_near(self, tile: tuple[int, int], tick: int, radius: int) -> int:
        count = 0
        for shooter in self.enemy_ranged:
            if tick < shooter.born or (shooter.gone is not None and tick >= shooter.gone):
                continue
            if apart(shooter.tile(tick), tile) <= radius:
                count += 1
        return count


# ---- Detector 1: assault_stalled_before_lord (#393) ----


def _blockers_for_stall(
    idx: _MatchIndex,
    stall_tile: tuple[int, int],
    lord_tile: tuple[int, int],
    harm_by_kind: collections.Counter[str],
    broke_wall: bool,
    stall_tick: int,
) -> list[str]:
    blockers: list[str] = []
    total_harm = sum(harm_by_kind.values()) or 1
    ranged_dmg = sum(harm_by_kind[h] for h in RANGED_HARMS)
    if ranged_dmg / total_harm >= 0.20 or idx.enemy_shooters_covering(stall_tile, stall_tick) >= 2:
        blockers.append("archer_fire")

    min_x, max_x = min(stall_tile[0], lord_tile[0]) - 6, max(stall_tile[0], lord_tile[0]) + 6
    min_y, max_y = min(stall_tile[1], lord_tile[1]) - 6, max(stall_tile[1], lord_tile[1]) + 6

    has_moat = any(min_x <= mx <= max_x and min_y <= my <= max_y for mx, my in idx.trace.moat_tiles)
    if has_moat:
        blockers.append("moat")

    has_wall = broke_wall or any(
        min_x <= wx <= max_x and min_y <= wy <= max_y for wx, wy in idx.trace.wall_tiles
    )
    if not has_wall:
        has_wall = any(
            b["is"][1] in GATEHOUSES or b["is"][1] == WALL_BT
            for b in idx.enemy_buildings
            if apart(_building_xy(b), stall_tile) <= 12
        )
    if has_wall:
        blockers.append("wall")

    if harm_by_kind["fire"] / total_harm >= 0.20:
        blockers.append("fire")
    if harm_by_kind["blow"] / total_harm >= 0.25:
        blockers.append("melee_guards")
    return blockers or ["unknown_obstruction"]


def _detect_assault_stalled(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    covered_windows: list[tuple[int, int, int]] = []  # (enemy_seat, start_t, end_t)

    # Path A: explicit storm_begins / storm_foretold events
    events = idx.trace.events
    for i, ev in enumerate(events):
        if ev.get("name") not in ("storm_begins", "storm_foretold"):
            continue
        start_t = int(ev.get("tick", 0))
        enemy = int(ev.get("against", 0))
        if enemy not in idx.enemies and enemy <= 0:
            continue
        unit_nrs = [int(n) for n in ev.get("units", ())]
        if not unit_nrs:
            continue
        end_t = start_t + max(int(ev.get("ticks", 800)) * 2, 1200)
        outcome_name = None
        for later in events[i + 1 :]:
            lname = later.get("name")
            ltick = int(later.get("tick", 0))
            if ltick > end_t + 600:
                break
            if lname in ("storm_wins", "storm_breaks_off", "storm_fails"):
                outcome_name = lname
                end_t = ltick
                break
        if outcome_name == "storm_wins":
            continue
        lord = idx.enemy_lords.get(enemy)
        if lord is not None and lord.gone is not None and start_t <= lord.gone <= end_t + 200:
            continue
        lord_tile = (
            lord.tile(min(end_t, lord.gone - 1) if lord.gone else end_t)
            if lord is not None
            else idx.keeps.get(enemy, (0, 0))
        )
        squad_lives = [
            life for nr in unit_nrs if (life := idx.unit_by_number(nr, start_t)) is not None
        ]
        if not squad_lives:
            continue
        min_dist = 999
        dead = 0
        gold_lost = 0.0
        stall_tiles: list[tuple[int, int]] = []
        stall_ticks: list[int] = []
        harm_counts: collections.Counter[str] = collections.Counter()
        broke_wall = False
        for life in squad_lives:
            best_d = min(
                (apart((t % MAP_SIZE, t // MAP_SIZE), lord_tile) for t in life.tiles),
                default=999,
            )
            min_dist = min(min_dist, best_d)
            for _, ht, loss, h in life.harms:
                if start_t <= ht <= end_t:
                    harm_counts[h.how] += loss
            if any(k.split("|")[1] == "107" for _, k, _, _ in life.did if "|" in k):
                broke_wall = True
            if life.gone is not None and start_t <= life.gone <= end_t + 200:
                dead += 1
                gold_lost += unit_gold_value(life.kind)
                stall_tiles.append(life.tile(life.gone))
                stall_ticks.append(life.gone)
            else:
                hp_start = life.health(start_t)
                hp_end = life.health(end_t)
                if hp_end < hp_start:
                    gold_lost += health_loss_gold(life.kind, hp_start - hp_end, life.most)
                stall_tiles.append(life.tile(end_t))
        if min_dist <= STALL_CLOSE_TILES and outcome_name not in (
            "storm_breaks_off",
            "storm_fails",
        ):
            continue
        if dead == 0 and outcome_name not in ("storm_breaks_off", "storm_fails"):
            continue
        stall_tile = _median_tile(stall_tiles)
        stall_tick = int(round(statistics.median(stall_ticks))) if stall_ticks else end_t
        blockers = _blockers_for_stall(
            idx, stall_tile, lord_tile, harm_counts, broke_wall, stall_tick
        )
        code_ref = (
            "ai/brain/sappers.py:Sappers.lead"
            if "moat" in blockers and "archer_fire" not in blockers
            else "ai/brain/strike.py:Strikes._press"
        )
        findings.append(
            FaultFinding(
                tick=stall_tick,
                tile=stall_tile,
                seat=idx.seat,
                category="assault_stalled_before_lord",
                gold_cost=round(max(gold_lost, 1.0), 1),
                severity=_severity(gold_lost),
                summary=(
                    f"Assault squad ({len(squad_lives)} units) stalled at {stall_tile} "
                    f"({min_dist} tiles short of enemy seat {enemy}'s Lord at {lord_tile}); "
                    f"lost {dead}/{len(squad_lives)} units ({gold_lost:.0f}g), "
                    f"stopped by {', '.join(blockers)}"
                ),
                code_ref=code_ref,
                details={
                    "enemy_seat": enemy,
                    "squad_size": len(squad_lives),
                    "units_lost": dead,
                    "closest_dist_to_lord": min_dist,
                    "lord_tile": list(lord_tile),
                    "blockers": blockers,
                    "outcome": outcome_name or "stalled",
                },
            )
        )
        covered_windows.append((enemy, start_t - 200, end_t + 300))

    # Path B: pure lives trajectories (works even without match events)
    for enemy, lord in idx.enemy_lords.items():
        lord_home = lord.tile(lord.born)
        entries: list[tuple[int, lived.Life, int, tuple[int, int]]] = []
        for life in idx.my_melee:
            if life.kind == SLAVE:
                # Slaves alone are economy raiders unless explicitly part of a storm
                r0, _, _ = _unit_reason_at(life, life.born)
                if r0 not in ASSAULT_REASONS:
                    continue
            best_d = 999
            best_tile = life.tile(life.born)
            enter_tick = None
            start_tile = life.tile(life.born)
            start_d = apart(start_tile, lord_home)
            for t, tile_int in zip(life.ticks, life.tiles, strict=True):
                xy = (tile_int % MAP_SIZE, tile_int // MAP_SIZE)
                lt = lord.tile(t)
                d = apart(xy, lt)
                if d <= ASSAULT_ZONE_TILES and enter_tick is None:
                    enter_tick = t
                if d < best_d:
                    best_d = d
                    best_tile = xy
            if enter_tick is None:
                continue
            has_assault_reason = any(
                (k.split("|")[3] if len(k.split("|")) >= 4 else "") in ASSAULT_REASONS
                for _, k, _, _ in life.did
            )
            if not has_assault_reason and start_d - best_d < 10 and life.kind != ASSASSIN:
                continue
            entries.append((enter_tick, life, best_d, best_tile))

        if not entries:
            continue
        entries.sort(key=lambda item: item[0])
        episodes: list[list[tuple[int, lived.Life, int, tuple[int, int]]]] = []
        for entry in entries:
            if not episodes or entry[0] - episodes[-1][-1][0] > 800:
                episodes.append([entry])
            else:
                episodes[-1].append(entry)

        for ep in episodes:
            if len(ep) < 4:
                continue
            ep_start = ep[0][0]
            ep_end = max(
                (
                    life.gone if life.gone is not None else int(life.ticks[-1])
                    for _, life, _, _ in ep
                ),
                default=ep_start,
            )
            if any(
                e_seat == enemy and not (ep_end < w_start or ep_start > w_end)
                for e_seat, w_start, w_end in covered_windows
            ):
                continue
            if lord.gone is not None and ep_start <= lord.gone <= ep_end + 300:
                continue

            min_dist = min(item[2] for item in ep)
            if min_dist <= STALL_CLOSE_TILES:
                continue

            dead = 0
            gold_lost = 0.0
            stall_tiles: list[tuple[int, int]] = []
            stall_ticks: list[int] = []
            harm_counts: collections.Counter[str] = collections.Counter()
            broke_wall = False
            aborted = False
            assassin_count = 0

            for enter_t, life, _, best_tile in ep:
                if life.kind == ASSASSIN:
                    assassin_count += 1
                for _, ht, loss, h in life.harms:
                    if enter_t - 100 <= ht <= ep_end + 100:
                        harm_counts[h.how] += loss
                for _, k, _, _ in life.did:
                    parts = k.split("|")
                    if len(parts) >= 2 and parts[1] == "107":
                        broke_wall = True
                    if len(parts) >= 4 and parts[3] == "strike_leaves":
                        aborted = True
                if life.gone is not None and enter_t - 50 <= life.gone <= ep_end + 200:
                    dead += 1
                    gold_lost += unit_gold_value(life.kind)
                    stall_tiles.append(life.tile(life.gone))
                    stall_ticks.append(life.gone)
                else:
                    hp0 = life.health(enter_t)
                    hp1 = life.health(ep_end)
                    if hp1 < hp0:
                        gold_lost += health_loss_gold(life.kind, hp0 - hp1, life.most)
                    stall_tiles.append(best_tile)

            if dead < 2 and dead / len(ep) < 0.20 and not aborted:
                continue
            stall_tile = _median_tile(stall_tiles)
            stall_tick = int(round(statistics.median(stall_ticks))) if stall_ticks else ep_end
            lord_tile = lord.tile(stall_tick)
            blockers = _blockers_for_stall(
                idx, stall_tile, lord_tile, harm_counts, broke_wall, stall_tick
            )
            if assassin_count >= len(ep) / 2:
                code_ref = (
                    "ai/brain/sappers.py:Sappers.lead"
                    if "moat" in blockers and "archer_fire" not in blockers
                    else "ai/brain/strike.py:Strikes._press"
                )
            else:
                code_ref = "ai/brain/host.py:Host._goals"

            findings.append(
                FaultFinding(
                    tick=stall_tick,
                    tile=stall_tile,
                    seat=idx.seat,
                    category="assault_stalled_before_lord",
                    gold_cost=round(max(gold_lost, 1.0), 1),
                    severity=_severity(gold_lost),
                    summary=(
                        f"Assault squad ({len(ep)} units) stalled at {stall_tile} "
                        f"({min_dist} tiles short of enemy seat {enemy}'s Lord at {lord_tile}); "
                        f"lost {dead}/{len(ep)} units ({gold_lost:.0f}g), "
                        f"stopped by {', '.join(blockers)}"
                    ),
                    code_ref=code_ref,
                    details={
                        "enemy_seat": enemy,
                        "squad_size": len(ep),
                        "units_lost": dead,
                        "closest_dist_to_lord": min_dist,
                        "lord_tile": list(lord_tile),
                        "blockers": blockers,
                        "aborted": aborted,
                    },
                )
            )

    return findings


# ---- Detector 2: bad_staging_under_fire (#421 / #441 / #397) ----


def _detect_bad_staging(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    meanings = idx.trace.lives.meanings
    under_fire_hits: list[dict[str, Any]] = []

    for life in idx.my_fighters:
        if life.kind in SIEGE_UNITS:
            continue
        unit_dmg = 0
        first_tick = None
        hit_tile = None
        is_staging_reason = False

        for _, ht, loss, h in life.harms:
            if h.how not in RANGED_HARMS or loss <= 0:
                continue
            reason, _, key = _unit_reason_at(life, ht)
            info = meanings.get(key) if key else None
            body = str(info.get("body") or "") if info else ""
            task = info.get("task") if info else None
            if body in ("fights", "breaks", "climbs", "fills", "shoots", "loads"):
                continue
            xy = life.tile(ht)
            if reason in HOME_GUARD_REASONS and apart(xy, idx.my_keep) <= 35:
                continue
            staging = reason in STAGING_REASONS or task in ("gathers", "waits")
            if not staging and not _stationary_at(life, ht, min_ticks=20, radius=2):
                continue
            if apart(xy, idx.my_keep) <= 20 and not staging:
                continue
            unit_dmg += loss
            if first_tick is None:
                first_tick = ht
                hit_tile = xy
            if staging:
                is_staging_reason = True

        if unit_dmg > 0 and first_tick is not None and hit_tile is not None:
            died = life.gone is not None and life.gone <= first_tick + 300
            cost = (
                unit_gold_value(life.kind)
                if died
                else health_loss_gold(life.kind, unit_dmg, life.most)
            )
            under_fire_hits.append(
                {
                    "tick": first_tick,
                    "tile": hit_tile,
                    "uid": life.uid,
                    "kind": life.kind,
                    "gold": cost,
                    "died": died,
                    "staging_reason": is_staging_reason,
                }
            )

    for cluster in _cluster_events(under_fire_hits, tick_gap=400, tile_radius=16):
        total_gold = sum(item["gold"] for item in cluster)
        if len(cluster) < 2 and total_gold < 100.0:
            continue
        tile = _median_tile([item["tile"] for item in cluster])
        tick = min(item["tick"] for item in cluster)
        dead = sum(1 for item in cluster if item["died"])
        slaves = sum(1 for item in cluster if item["kind"] == SLAVE)
        code_ref = (
            "ai/brain/raid.py:Fear.meet"
            if slaves > len(cluster) / 2
            else "ai/brain/strike.py:Strikes._meeting"
        )
        findings.append(
            FaultFinding(
                tick=tick,
                tile=tile,
                seat=idx.seat,
                category="bad_staging_under_fire",
                gold_cost=round(total_gold, 1),
                severity=_severity(total_gold),
                summary=(
                    f"{len(cluster)} units staged/waited under enemy ranged fire at {tile} "
                    f"({dead} killed, {total_gold:.0f}g avoidable damage)"
                ),
                code_ref=code_ref,
                details={
                    "subtype": "staging_under_fire",
                    "affected_units": len(cluster),
                    "units_killed": dead,
                },
            )
        )

    # Sub-case B: Scattered / piecemeal trickle arrival (#397)
    for enemy, ekeep in idx.keeps.items():
        if enemy not in idx.enemies:
            continue
        arrivals: list[tuple[int, lived.Life, tuple[int, int]]] = []
        for life in idx.my_melee:
            for t, tile_int in zip(life.ticks, life.tiles, strict=True):
                xy = (tile_int % MAP_SIZE, tile_int // MAP_SIZE)
                if apart(xy, ekeep) <= 35:
                    arrivals.append((t, life, xy))
                    break
        if len(arrivals) < 4:
            continue
        arrivals.sort(key=lambda item: item[0])
        waves: list[list[tuple[int, lived.Life, tuple[int, int]]]] = []
        for arr in arrivals:
            if not waves or arr[0] - waves[-1][-1][0] > 450:
                waves.append([arr])
            else:
                waves[-1].append(arr)
        for wave in waves:
            if len(wave) < 4:
                continue
            first_t, last_t = wave[0][0], wave[-1][0]
            time_spread = last_t - first_t
            # Measure spatial spread when the vanguard arrives
            positions_at_vanguard = [
                life.tile(first_t)
                for _, life, _ in wave
                if life.born <= first_t and (life.gone is None or first_t < life.gone)
            ]
            spatial_spread = 0
            if len(positions_at_vanguard) >= 2:
                xs = [p[0] for p in positions_at_vanguard]
                ys = [p[1] for p in positions_at_vanguard]
                spatial_spread = max(max(xs) - min(xs), max(ys) - min(ys))
            dead = sum(
                1
                for t_arr, life, _ in wave
                if life.gone is not None and t_arr - 50 <= life.gone <= last_t + 300
            )
            lost_gold = sum(
                unit_gold_value(life.kind)
                for t_arr, life, _ in wave
                if life.gone is not None and t_arr - 50 <= life.gone <= last_t + 300
            )
            if (time_spread >= SCATTER_TICKS or spatial_spread >= SCATTER_TILES) and (
                dead >= 2 or lost_gold >= 100.0
            ):
                tile = _median_tile([p for _, _, p in wave])
                findings.append(
                    FaultFinding(
                        tick=first_t,
                        tile=tile,
                        seat=idx.seat,
                        category="bad_staging_under_fire",
                        gold_cost=round(lost_gold, 1),
                        severity=_severity(lost_gold),
                        summary=(
                            f"Scattered piecemeal arrival against enemy seat {enemy}: "
                            f"{len(wave)} units trickled in over {time_spread} ticks "
                            f"(spread {spatial_spread} tiles), losing {dead} units ({lost_gold:.0f}g)"
                        ),
                        code_ref="ai/brain/march.py:March.gathered",
                        details={
                            "subtype": "scattered_arrival",
                            "enemy_seat": enemy,
                            "squad_size": len(wave),
                            "arrival_spread_ticks": time_spread,
                            "spatial_spread_tiles": spatial_spread,
                            "units_killed": dead,
                        },
                    )
                )

    # Sub-case C: Staging unnecessarily far from enemy keep when safe closer
    far_stagers: list[dict[str, Any]] = []
    for life in idx.my_fighters:
        for i, (t, key, _, _) in enumerate(life.did):
            parts = key.split("|")
            reason = parts[3] if len(parts) >= 4 else ""
            if reason not in STAGING_REASONS:
                continue
            end_t = (
                life.did[i + 1][0] if i + 1 < len(life.did) else (life.gone or idx.trace.last_tick)
            )
            if end_t - t < 150:
                continue
            xy = life.tile(t)
            if apart(xy, idx.my_keep) <= 25:
                continue
            enemy_dists = [(apart(xy, ek), es) for es, ek in idx.keeps.items() if es in idx.enemies]
            if not enemy_dists:
                continue
            nearest_d, nearest_enemy = min(enemy_dists)
            if nearest_d > FAR_STAGING_TILES and idx.enemy_ranged_near(xy, t, 56) == 0:
                far_stagers.append(
                    {
                        "tick": t,
                        "tile": xy,
                        "wait_ticks": end_t - t,
                        "dist": nearest_d,
                        "enemy": nearest_enemy,
                        "kind": life.kind,
                    }
                )
    for cluster in _cluster_events(far_stagers, tick_gap=500, tile_radius=12):
        if len(cluster) < 6:
            continue
        tile = _median_tile([c["tile"] for c in cluster])
        tick = min(c["tick"] for c in cluster)
        avg_dist = round(statistics.mean(c["dist"] for c in cluster), 1)
        extra_tiles = max(1.0, avg_dist - 58.0)
        # Opportunity cost: wasted unit-ticks from staging extra_tiles beyond archer standoff
        gold_cost = round(len(cluster) * extra_tiles * 0.5, 1)
        findings.append(
            FaultFinding(
                tick=tick,
                tile=tile,
                seat=idx.seat,
                category="bad_staging_under_fire",
                gold_cost=gold_cost,
                severity=_severity(gold_cost),
                summary=(
                    f"{len(cluster)} units staged unnecessarily far at {tile} "
                    f"({avg_dist:.0f} tiles from enemy seat {cluster[0]['enemy']} keep with no "
                    f"nearby enemy shooters)"
                ),
                code_ref="ai/brain/cover.py:Scene.quiet",
                details={
                    "subtype": "staging_too_far",
                    "squad_size": len(cluster),
                    "distance_to_enemy_keep": avg_dist,
                },
            )
        )

    return findings


# ---- Detector 3: fire_or_plague_losses (#430) ----


def _detect_fire_or_plague(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    unit_incidents: list[dict[str, Any]] = []

    for life in idx.my_units:
        fire_dmg = 0
        fire_tick = None
        fire_tile = None
        plague_dmg = 0
        plague_tick = None
        plague_tile = None
        unexplained_plague_hits: list[tuple[int, int, tuple[int, int]]] = []

        for _, ht, loss, h in life.harms:
            if loss <= 0:
                continue
            xy = life.tile(ht)
            if h.how in FIRE_HARMS:
                if _stationary_at(life, ht, min_ticks=10, radius=2):
                    fire_dmg += loss
                    if fire_tick is None:
                        fire_tick, fire_tile = ht, xy
            elif h.how in PLAGUE_HARMS:
                if _stationary_at(life, ht, min_ticks=10, radius=2):
                    plague_dmg += loss
                    if plague_tick is None:
                        plague_tick, plague_tile = ht, xy
            elif h.how == "unknown" and loss in PLAGUE_TICK_DAMAGES:
                if _stationary_at(life, ht, min_ticks=10, radius=2):
                    unexplained_plague_hits.append((ht, loss, xy))

        if len(unexplained_plague_hits) >= 3 and plague_dmg == 0:
            plague_tick = unexplained_plague_hits[0][0]
            plague_tile = unexplained_plague_hits[0][2]
            plague_dmg = sum(h[1] for h in unexplained_plague_hits)

        if fire_dmg >= 400 and fire_tick is not None and fire_tile is not None:
            died = life.gone is not None and life.gone <= fire_tick + 300
            cost = (
                unit_gold_value(life.kind)
                if died
                else health_loss_gold(life.kind, fire_dmg, life.most)
            )
            unit_incidents.append(
                {
                    "tick": fire_tick,
                    "tile": fire_tile,
                    "hazard": "fire",
                    "gold": cost,
                    "died": died,
                    "hp_lost": fire_dmg,
                }
            )
        if plague_dmg >= 400 and plague_tick is not None and plague_tile is not None:
            died = life.gone is not None and life.gone <= plague_tick + 400
            cost = (
                unit_gold_value(life.kind)
                if died
                else health_loss_gold(life.kind, plague_dmg, life.most)
            )
            unit_incidents.append(
                {
                    "tick": plague_tick,
                    "tile": plague_tile,
                    "hazard": "plague",
                    "gold": cost,
                    "died": died,
                    "hp_lost": plague_dmg,
                }
            )

    for hazard in ("fire", "plague"):
        subset = [it for it in unit_incidents if it["hazard"] == hazard]
        for cluster in _cluster_events(subset, tick_gap=400, tile_radius=15):
            total_gold = sum(c["gold"] for c in cluster)
            if total_gold < 20.0:
                continue
            tile = _median_tile([c["tile"] for c in cluster])
            tick = min(c["tick"] for c in cluster)
            dead = sum(1 for c in cluster if c["died"])
            findings.append(
                FaultFinding(
                    tick=tick,
                    tile=tile,
                    seat=idx.seat,
                    category="fire_or_plague_losses",
                    gold_cost=round(total_gold, 1),
                    severity=_severity(total_gold),
                    summary=(
                        f"{len(cluster)} stationary units took avoidable {hazard} losses at {tile} "
                        f"({dead} killed, {total_gold:.0f}g lost)"
                    ),
                    code_ref="ai/brain/cover.py:Scene.takes_fire",
                    details={
                        "hazard": hazard,
                        "subject": "units",
                        "affected_units": len(cluster),
                        "units_killed": dead,
                    },
                )
            )

    # Avoidable building fire losses
    burnt_buildings: list[dict[str, Any]] = []
    for b in idx.my_buildings:
        kind, most = b["is"][1], max(1, b["is"][5])
        xy = _building_xy(b)
        flame_dmg = 0
        first_t = None
        for _, ht, loss, h in b["harms"]:
            if h.how in FIRE_HARMS and loss > 0:
                flame_dmg += loss
                if first_t is None:
                    first_t = ht
        if first_t is None:
            for row in b["fared"]:
                if len(row) >= 2 and row[1] == "burns":
                    first_t = int(row[0])
                    if len(row) >= 3:
                        flame_dmg = max(flame_dmg, most - int(row[2]))
                    break
        if first_t is None:
            continue
        destroyed = b["gone"] is not None
        loss_ratio = 1.0 if destroyed else min(1.0, flame_dmg / most)
        if loss_ratio < 0.35 and not destroyed:
            continue
        has_well = any(
            w["born"] <= first_t and (w["gone"] is None or w["gone"] > first_t)
            for w in idx.my_wells
        )
        cost = building_gold_value(kind) * loss_ratio
        burnt_buildings.append(
            {
                "tick": first_t,
                "tile": xy,
                "kind": kind,
                "gold": cost,
                "destroyed": destroyed,
                "has_well": has_well,
            }
        )

    for cluster in _cluster_events(burnt_buildings, tick_gap=600, tile_radius=25):
        total_gold = sum(c["gold"] for c in cluster)
        tile = _median_tile([c["tile"] for c in cluster])
        tick = min(c["tick"] for c in cluster)
        destroyed = sum(1 for c in cluster if c["destroyed"])
        no_well = not any(c["has_well"] for c in cluster)
        well_note = " with no Well/fire watch built" if no_well else ""
        findings.append(
            FaultFinding(
                tick=tick,
                tile=tile,
                seat=idx.seat,
                category="fire_or_plague_losses",
                gold_cost=round(total_gold, 1),
                severity=_severity(total_gold),
                summary=(
                    f"{len(cluster)} own buildings suffered fire damage at {tile} "
                    f"({destroyed} destroyed, {total_gold:.0f}g lost{well_note})"
                ),
                code_ref="ai/brain/economy.py:next_build",
                details={
                    "hazard": "building_fire",
                    "subject": "buildings",
                    "buildings_affected": len(cluster),
                    "buildings_destroyed": destroyed,
                    "missing_well": no_well,
                },
            )
        )

    # Supplement from ucp3.log notes if fire/plague noted outside recorded lives
    covered_ticks = {(f.tick // 200, f.details.get("hazard")) for f in findings}
    for note in idx.trace.log_notes:
        if note.tag not in ("fire", "plague"):
            continue
        if note.seat is not None and note.seat != idx.seat:
            continue
        if (note.tick // 200, note.tag) in covered_ticks:
            continue
        covered_ticks.add((note.tick // 200, note.tag))
        findings.append(
            FaultFinding(
                tick=note.tick,
                tile=note.tile or idx.my_keep,
                seat=idx.seat,
                category="fire_or_plague_losses",
                gold_cost=120.0,
                severity="low",
                summary=f"Avoidable {note.tag} incident logged in ucp3.log: {note.text[:100]}",
                code_ref="ai/brain/cover.py:Scene.takes_fire",
                details={"hazard": note.tag, "source": "ucp3.log"},
            )
        )

    return findings


# ---- Detector 4: idle_treasury_and_workers ----


def _detect_idle_treasury(idx: _MatchIndex) -> list[FaultFinding]:
    ticks, states = idx.trace.player_timeline(idx.seat)
    if not ticks:
        return []

    # Check whether enemies exist / grow
    enemy_present = bool(idx.enemy_units or idx.enemy_buildings) or any(
        owner in idx.enemies for _, counts in idx.trace.aggregate_units for owner, _ in counts
    )
    if not enemy_present:
        return []

    # Sample player timeline whenever gold >= IDLE_GOLD_MIN (coarsened to >= 200 ticks for speed)
    samples: list[tuple[int, int, int, bool, bool, bool]] = []
    last_sampled = -10_000
    single_frame = len(ticks) == 1

    for t, st in zip(ticks, states, strict=True):
        gold = int(st.get(f"g{GOLD_WARE}", st.get("gold", 0)))
        if gold < IDLE_GOLD_MIN:
            continue
        if not single_frame and t - last_sampled < 200 and t != ticks[-1]:
            continue
        last_sampled = t

        # Count free peasants, workshops, towers, siege at tick t
        if idx.trace.lives.units or idx.trace.lives.buildings:
            free_peasants = 0
            for p in idx.my_peasants:
                if p.born <= t and (p.gone is None or t < p.gone):
                    _, kind_now, _ = p.was(t)
                    if kind_now != PEASANT:
                        continue
                    _, state_s, key = _unit_reason_at(p, t)
                    info = idx.trace.lives.meanings.get(key) if key else None
                    if (
                        state_s in ("7", "8")
                        or (info and info.get("work") == "jobless")
                        or not p.did
                    ):
                        free_peasants += 1
            has_workshop = any(
                b["born"] <= t and (b["gone"] is None or t < b["gone"]) for b in idx.my_workshops
            )
            has_tower = any(
                b["born"] <= t and (b["gone"] is None or t < b["gone"]) for b in idx.my_towers
            )
            has_siege = any(
                u.born <= t and (u.gone is None or t < u.gone) and u.kind in SIEGE_UNITS
                for u in idx.my_fighters
            ) or any(
                b["is"][1] == ENGINEERS_GUILD_BT
                and b["born"] <= t
                and (b["gone"] is None or t < b["gone"])
                for b in idx.my_buildings
            )
        else:
            # Aggregate eye.json mode
            u_idx = bisect_right(idx.trace.aggregate_units, t, key=lambda x: x[0]) - 1
            b_idx = bisect_right(idx.trace.aggregate_buildings, t, key=lambda x: x[0]) - 1
            u_cnt = idx.trace.aggregate_units[max(0, u_idx)][1] if idx.trace.aggregate_units else {}
            b_cnt = (
                idx.trace.aggregate_buildings[max(0, b_idx)][1]
                if idx.trace.aggregate_buildings
                else {}
            )
            free_peasants = u_cnt.get((idx.seat, PEASANT), 0)
            has_workshop = any(b_cnt.get((idx.seat, bt), 0) > 0 for bt in WORKSHOPS)
            has_tower = any(b_cnt.get((idx.seat, bt), 0) > 0 for bt in TOWERS)
            has_siege = (
                any(u_cnt.get((idx.seat, ut), 0) > 0 for ut in SIEGE_UNITS)
                or b_cnt.get((idx.seat, ENGINEERS_GUILD_BT), 0) > 0
            )

        missing_count = int(not has_workshop) + int(not has_tower) + int(not has_siege)
        if free_peasants >= IDLE_PEASANTS_MIN or (missing_count >= 2 and gold >= IDLE_GOLD_MIN):
            samples.append((t, gold, free_peasants, has_workshop, has_tower, has_siege))

    if not samples:
        return []

    duration = samples[-1][0] - samples[0][0]
    if not single_frame and duration < 400 and max(s[1] for s in samples) < 2500:
        return []

    peak = max(samples, key=lambda s: (s[1], s[2]))
    peak_tick, peak_gold, peak_peasants, has_w, has_t, has_s = peak
    missing_parts = [
        label
        for label, present in (
            ("weapon workshops", has_w),
            ("towers", has_t),
            ("siege", has_s),
        )
        if not present
    ]
    eff_duration = max(duration, 800 if single_frame else 400)
    gold_cost = peak_gold * min(0.5, eff_duration / 4000.0) + peak_peasants * eff_duration * 0.015
    code_ref = (
        "ai/brain/economy.py:next_build"
        if not has_w or peak_peasants >= IDLE_PEASANTS_MIN
        else "ai/brain/army.py:needs"
    )
    return [
        FaultFinding(
            tick=peak_tick,
            tile=idx.my_keep,
            seat=idx.seat,
            category="idle_treasury_and_workers",
            gold_cost=round(gold_cost, 1),
            severity=_severity(gold_cost),
            summary=(
                f"Idle treasury peaked at {peak_gold}g over {duration} ticks with "
                f"{peak_peasants} free campfire peasants and zero "
                f"{', '.join(missing_parts) or 'investment'}"
            ),
            code_ref=code_ref,
            details={
                "peak_gold": peak_gold,
                "duration_ticks": duration,
                "free_peasants": peak_peasants,
                "missing": missing_parts,
            },
        )
    ]


# ---- Detector 5: stockpile_or_eco_mistake (#395) ----


def _detect_stockpile_or_eco(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    match_months = max(1.0, (idx.trace.last_tick - idx.trace.first_tick) / ground.MONTH_TICKS)

    # 5a: Stockpile not relocated / far from wood + stone + iron deposits
    stockpile_stays_ev = next(
        (ev for ev in idx.trace.events if ev.get("name") == "stockpile_stays"),
        None,
    )
    ground_div_ev = next(
        (ev for ev in idx.trace.events if ev.get("name") == "ground_divided"),
        None,
    )
    if stockpile_stays_ev is not None:
        gain = 0.0
        if ground_div_ev and "worth" in ground_div_ev and "before" in ground_div_ev:
            gain = max(0.0, float(ground_div_ev["worth"]) - float(ground_div_ev["before"]))
        gold_cost = max(150.0, gain * match_months)
        tile = tuple(stockpile_stays_ev.get("stockpile") or idx.my_keep)
        findings.append(
            FaultFinding(
                tick=int(stockpile_stays_ev.get("tick", idx.trace.first_tick)),
                tile=(int(tile[0]), int(tile[1])),
                seat=idx.seat,
                category="stockpile_or_eco_mistake",
                gold_cost=round(gold_cost, 1),
                severity=_severity(gold_cost),
                summary=(
                    f"Stockpile was not relocated from {tile} despite better deposit proximity "
                    f"(~{gold_cost:.0f}g cumulative hauling loss)"
                ),
                code_ref="ai/brain/ground.py:stockpile",
                details={"subtype": "stockpile_not_relocated", "monthly_gain_missed": gain},
            )
        )
    elif idx.my_stockpiles:
        sp = idx.my_stockpiles[0]
        sp_xy = _building_xy(sp)
        if apart(sp_xy, idx.my_keep) <= 12:
            resource_points: list[tuple[str, tuple[int, int]]] = []
            for dep_kind in ("stone", "iron"):
                pts = sorted(
                    idx.trace.deposit_tiles.get(dep_kind, ()),
                    key=lambda p: apart(p, idx.my_keep),
                )
                if pts and apart(pts[0], idx.my_keep) <= 80:
                    resource_points.append((dep_kind, pts[0]))
            for b in idx.my_buildings:
                if b["is"][1] in (QUARRY_BT, IRON_MINE_BT, HUT_BT):
                    resource_points.append(("extractor", _building_xy(b)))
            tree_pts = sorted(
                (
                    (t["is"][1] % MAP_SIZE, t["is"][1] // MAP_SIZE)
                    for t in idx.trace.lives.trees.values()
                ),
                key=lambda p: apart(p, idx.my_keep),
            )
            if tree_pts and apart(tree_pts[0], idx.my_keep) <= 80:
                resource_points.append(("wood", tree_pts[0]))
            if resource_points:
                avg_dist = statistics.mean(apart(sp_xy, pt) for _, pt in resource_points)
                if avg_dist >= 24.0:
                    # Estimate wood/iron hauling penalty via ai/brain/ground.py formulas
                    lost_wood_mo = max(0.0, ground.wood(10) - ground.wood(avg_dist)) * 6.0 * 4.0
                    lost_iron_mo = max(0.0, ground.iron(10) - ground.iron(avg_dist)) * 2.0 * 18.0
                    gold_cost = max(160.0, (lost_wood_mo + lost_iron_mo) * match_months)
                    findings.append(
                        FaultFinding(
                            tick=sp["born"],
                            tile=sp_xy,
                            seat=idx.seat,
                            category="stockpile_or_eco_mistake",
                            gold_cost=round(gold_cost, 1),
                            severity=_severity(gold_cost),
                            summary=(
                                f"Stockpile stayed next to Keep at {sp_xy} instead of relocating "
                                f"toward wood/stone/iron (avg resource distance {avg_dist:.1f} tiles)"
                            ),
                            code_ref="ai/brain/ground.py:stockpile",
                            details={
                                "subtype": "stockpile_far_from_deposits",
                                "avg_resource_distance": round(avg_dist, 1),
                            },
                        )
                    )

    # 5b: Building hops + wheat + brewery while buying ale (#395 / #413)
    brew_bts = [b for b in idx.my_buildings if b["is"][1] in BREW_CHAIN_BTS]
    bread_bts = [b for b in idx.my_buildings if b["is"][1] in BREAD_CHAIN_BTS]
    if not idx.my_buildings and idx.trace.aggregate_buildings:
        # Aggregate eye.json fallback
        last_t, b_cnt = idx.trace.aggregate_buildings[-1]
        for bt in BREW_CHAIN_BTS:
            for _ in range(b_cnt.get((idx.seat, bt), 0)):
                brew_bts.append(
                    {
                        "is": [idx.seat, bt, idx.my_keep[1] * MAP_SIZE + idx.my_keep[0]],
                        "born": last_t,
                    }
                )
        for bt in BREAD_CHAIN_BTS:
            for _ in range(b_cnt.get((idx.seat, bt), 0)):
                bread_bts.append(
                    {
                        "is": [idx.seat, bt, idx.my_keep[1] * MAP_SIZE + idx.my_keep[0]],
                        "born": last_t,
                    }
                )

    ale_buy_orders = [
        o for o in idx.trace.orders if o.get("verb") == "buy" and int(o.get("ware", 0)) == ALE_WARE
    ]
    ale_buy_lots = len(ale_buy_orders)
    if ale_buy_lots == 0:
        # Detect market ale buys (+5 lots with gold drop) in lives player timeline
        p_ticks, p_states = idx.trace.player_timeline(idx.seat)
        for prev_st, cur_st in zip(p_states, p_states[1:], strict=False):
            d_ale = cur_st.get(f"g{ALE_WARE}", 0) - prev_st.get(f"g{ALE_WARE}", 0)
            d_gold = cur_st.get(f"g{GOLD_WARE}", 0) - prev_st.get(f"g{GOLD_WARE}", 0)
            if d_ale >= 5 and d_gold <= -50:
                ale_buy_lots += d_ale // 5

    redundant_eco = brew_bts + bread_bts
    if (brew_bts and (ale_buy_lots > 0 or bool(bread_bts))) or len(redundant_eco) >= 3:
        b_cost = sum(building_gold_value(b["is"][1]) for b in redundant_eco)
        buy_cost = ale_buy_lots * ALE_LOT_GOLD
        total_cost = b_cost + buy_cost
        first_b = min(redundant_eco, key=lambda b: b["born"])
        findings.append(
            FaultFinding(
                tick=int(first_b["born"]),
                tile=_building_xy(first_b),
                seat=idx.seat,
                category="stockpile_or_eco_mistake",
                gold_cost=round(total_cost, 1),
                severity=_severity(total_cost),
                summary=(
                    f"Redundant hops/wheat/brewery eco ({len(brew_bts)} ale-chain, "
                    f"{len(bread_bts)} bread-chain buildings) built while buying {ale_buy_lots * 5} "
                    f"ale at market ({total_cost:.0f}g wasted)"
                ),
                code_ref="ai/brain/works.py:choose",
                details={
                    "subtype": "redundant_ale_wheat_chain",
                    "brew_buildings": len(brew_bts),
                    "bread_buildings": len(bread_bts),
                    "ale_lots_bought": ale_buy_lots,
                },
            )
        )

    # 5c: Failing to prioritize enemy recruitment buildings during raids/strikes
    for enemy in idx.enemies:
        e_recruit = [
            b
            for b in idx.enemy_buildings
            if b["is"][0] == enemy and b["is"][1] in RECRUIT_BUILDINGS
        ]
        if not e_recruit:
            continue
        untouched_recruit = [b for b in e_recruit if b["gone"] is None and not b["harms"]]
        if not untouched_recruit:
            continue
        low_prio_hit = [
            b
            for b in idx.enemy_buildings
            if b["is"][0] == enemy
            and b["is"][1] not in RECRUIT_BUILDINGS
            and b["is"][1] not in KEEPS
            and b["is"][1] != 19  # granary is high priority
            and (b["gone"] is not None or bool(b["harms"]))
            and any(apart(_building_xy(b), _building_xy(rb)) <= 35 for rb in untouched_recruit)
        ]
        if len(low_prio_hit) >= 3:
            target_rb = untouched_recruit[0]
            rb_xy = _building_xy(target_rb)
            first_hit_t = min(
                (
                    b["harms"][0][1] if b["harms"] else int(b["gone"])
                    for b in low_prio_hit
                    if b["harms"] or b["gone"] is not None
                ),
                default=idx.trace.first_tick,
            )
            # Value of enemy recruitment allowed while barracks/post stood untouched
            missed_value = sum(building_gold_value(rb["is"][1]) for rb in untouched_recruit)
            findings.append(
                FaultFinding(
                    tick=first_hit_t,
                    tile=rb_xy,
                    seat=idx.seat,
                    category="stockpile_or_eco_mistake",
                    gold_cost=round(missed_value, 1),
                    severity=_severity(missed_value),
                    summary=(
                        f"Raiders attacked {len(low_prio_hit)} low-priority buildings of seat "
                        f"{enemy} while leaving {len(untouched_recruit)} recruitment building(s) "
                        f"untouched nearby at {rb_xy}"
                    ),
                    code_ref="ai/brain/raid.py:House.worth",
                    details={
                        "subtype": "ignored_enemy_recruitment_buildings",
                        "enemy_seat": enemy,
                        "low_priority_buildings_hit": len(low_prio_hit),
                        "untouched_recruitment_buildings": len(untouched_recruit),
                    },
                )
            )

    return findings


# ---- Detector 6: army_cap_or_merc_only_trap ----


def _detect_army_cap_or_merc_only(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    p_ticks, p_states = idx.trace.player_timeline(idx.seat)
    peak_gold = max(
        (int(st.get(f"g{GOLD_WARE}", st.get("gold", 0))) for st in p_states),
        default=0,
    )

    if idx.my_fighters:
        barracks_recruits = [u for u in idx.my_fighters if u.kind in BARRACKS_UNITS]
        merc_recruits = [
            u
            for u in idx.my_fighters
            if u.kind in MERC_UNITS
            and not (u.kind == SLAVE and u.born <= idx.trace.first_tick + 50)
        ]
        has_barracks = any(b["is"][1] == BARRACKS_BT for b in idx.my_buildings)
        has_armoury = any(b["is"][1] == ARMOURY_BT for b in idx.my_buildings)
        merc_onset_tick = merc_recruits[0].born if merc_recruits else idx.trace.first_tick
    else:
        # Aggregate eye.json fallback
        u_cnt = idx.trace.aggregate_units[-1][1] if idx.trace.aggregate_units else {}
        b_cnt = idx.trace.aggregate_buildings[-1][1] if idx.trace.aggregate_buildings else {}
        barracks_recruits = [None] * sum(u_cnt.get((idx.seat, k), 0) for k in BARRACKS_UNITS)
        merc_recruits = [None] * sum(u_cnt.get((idx.seat, k), 0) for k in MERC_UNITS)
        has_barracks = b_cnt.get((idx.seat, BARRACKS_BT), 0) > 0
        has_armoury = b_cnt.get((idx.seat, ARMOURY_BT), 0) > 0
        merc_onset_tick = idx.trace.last_tick

    # 6a: 100% Mercenary-only trap despite standing Barracks/Armoury or high gold
    if (
        not barracks_recruits
        and len(merc_recruits) >= 10
        and (has_barracks or has_armoury or peak_gold >= IDLE_GOLD_MIN)
    ):
        unused_weapons_gold = 0.0
        if p_states:
            last_st = p_states[-1]
            for ware, price in units.PIECE.items():
                unused_weapons_gold += last_st.get(f"g{ware}", 0) * price
        infra_sunk = (290.0 if has_barracks else 0.0) + (200.0 if has_armoury else 0.0)
        gold_cost = len(merc_recruits) * MERC_PREMIUM_GOLD + unused_weapons_gold + infra_sunk
        findings.append(
            FaultFinding(
                tick=merc_onset_tick,
                tile=idx.my_keep,
                seat=idx.seat,
                category="army_cap_or_merc_only_trap",
                gold_cost=round(gold_cost, 1),
                severity=_severity(gold_cost),
                summary=(
                    f"100% mercenary-only army ({len(merc_recruits)} mercs, 0 Barracks troops) "
                    f"despite {'standing Barracks/Armoury' if (has_barracks or has_armoury) else f'{peak_gold}g treasury'}"
                ),
                code_ref="ai/brain/host.py:mix",
                details={
                    "subtype": "merc_only_trap",
                    "merc_count": len(merc_recruits),
                    "barracks_count": 0,
                    "has_barracks": has_barracks,
                    "has_armoury": has_armoury,
                    "unused_weapons_gold": round(unused_weapons_gold, 1),
                    "peak_gold": peak_gold,
                },
            )
        )

    # 6b: Stalled recruitment with huge idle treasury (>= 2000g for >= 1200 ticks)
    if p_ticks and idx.my_fighters:
        recruit_ticks = sorted(u.born for u in idx.my_fighters if u.born > idx.trace.first_tick)
        has_recruiter = any(b["is"][1] in (BARRACKS_BT, MERC_POST_BT) for b in idx.my_buildings)
        if has_recruiter:
            # Find continuous high-gold segments and the longest recruit-free gap within them
            best_window = (0, 0, 0)  # (duration, start_tick, peak_gold)
            seg_start: int | None = None
            seg_peak = 0
            seg_end = 0
            high_segments: list[tuple[int, int, int]] = []
            for t, st in zip(p_ticks, p_states, strict=True):
                gold = int(st.get(f"g{GOLD_WARE}", st.get("gold", 0)))
                if gold >= 2000:
                    if seg_start is None:
                        seg_start = t
                        seg_peak = gold
                    else:
                        seg_peak = max(seg_peak, gold)
                    seg_end = t
                elif seg_start is not None:
                    high_segments.append((seg_start, seg_end, seg_peak))
                    seg_start = None
                    seg_peak = 0
            if seg_start is not None:
                high_segments.append((seg_start, max(seg_end, idx.trace.last_tick), seg_peak))

            for start_t, end_t, g_peak in high_segments:
                inside = [rt for rt in recruit_ticks if start_t < rt < end_t]
                points = [start_t, *inside, end_t]
                for a, b in zip(points, points[1:], strict=False):
                    if b - a > best_window[0]:
                        best_window = (b - a, a, g_peak)

            if best_window[0] >= 1200:
                dur, start_t, g_peak = best_window
                gold_cost = round(g_peak * 0.35, 1)
                findings.append(
                    FaultFinding(
                        tick=start_t,
                        tile=idx.my_keep,
                        seat=idx.seat,
                        category="army_cap_or_merc_only_trap",
                        gold_cost=gold_cost,
                        severity=_severity(gold_cost),
                        summary=(
                            f"Recruitment stalled for {dur} ticks (zero fighters raised) despite "
                            f"{g_peak}g idle treasury and standing recruitment buildings"
                        ),
                        code_ref="ai/brain/army.py:needs",
                        details={
                            "subtype": "stalled_recruitment",
                            "stall_duration_ticks": dur,
                            "peak_gold": g_peak,
                        },
                    )
                )

    return findings


# ---- Detector 7: unanswered_siege_or_fortress (#414 / #419) ----


def _detect_unanswered_fortress(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    deployed_siege = sum(1 for u in idx.my_fighters if u.kind in OFFENSIVE_SIEGE)
    sappers_used = any(
        ev.get("name") in ("sappers_begin", "sappers_open") for ev in idx.trace.events
    ) or any(
        any(
            (k.split("|")[3] if len(k.split("|")) >= 4 else "") == "strike_fills"
            for _, k, _, _ in u.did
        )
        for u in idx.my_fighters
    )

    for enemy, ekeep in idx.keeps.items():
        if enemy not in idx.enemies:
            continue
        towers = [
            b
            for b in idx.enemy_buildings
            if b["is"][0] == enemy
            and b["is"][1] in TOWERS
            and apart(_building_xy(b), ekeep) <= FORTRESS_ZONE_TILES
        ]
        gates = [
            b
            for b in idx.enemy_buildings
            if b["is"][0] == enemy
            and b["is"][1] in GATEHOUSES
            and apart(_building_xy(b), ekeep) <= FORTRESS_ZONE_TILES
        ]
        walls_near = sum(
            1 for wx, wy in idx.trace.wall_tiles if apart((wx, wy), ekeep) <= FORTRESS_ZONE_TILES
        )
        moats_near = sum(
            1 for mx, my in idx.trace.moat_tiles if apart((mx, my), ekeep) <= FORTRESS_ZONE_TILES
        )
        is_fortress = len(towers) >= 1 or len(gates) >= 1 or walls_near >= 5 or moats_near >= 5
        if not is_fortress:
            continue

        # Did we bring the right counter?
        if deployed_siege > 0 and (moats_near < 5 or sappers_used):
            continue

        fallen_melee: list[tuple[int, lived.Life, tuple[int, int]]] = []
        for u in idx.my_melee:
            if u.gone is None:
                continue
            xy = u.tile(u.gone)
            if apart(xy, ekeep) <= FORTRESS_ZONE_TILES:
                fallen_melee.append((u.gone, u, xy))

        if len(fallen_melee) < 6:
            continue
        fallen_melee.sort(key=lambda item: item[0])
        waves: list[list[tuple[int, lived.Life, tuple[int, int]]]] = []
        for item in fallen_melee:
            if not waves or item[0] - waves[-1][-1][0] > 400:
                waves.append([item])
            else:
                waves[-1].append(item)

        if len(waves) < 2 and len(fallen_melee) < 10:
            continue

        gold_cost = sum(unit_gold_value(u.kind) for _, u, _ in fallen_melee)
        tile = _median_tile([xy for _, _, xy in fallen_melee])
        tick = fallen_melee[0][0]
        fortress_features = [
            label
            for label, present in (
                (f"{len(towers)} tower(s)", len(towers) >= 1),
                (f"{len(gates)} gatehouse(s)", len(gates) >= 1),
                (f"{walls_near} wall tiles", walls_near >= 5),
                (f"{moats_near} moat tiles", moats_near >= 5),
            )
            if present
        ]
        needs_sappers = moats_near >= 5 and not sappers_used
        code_ref = (
            "ai/brain/sappers.py:opening" if needs_sappers else "ai/brain/aims.py:Siege.from_site"
        )
        missing_counter = (
            "moat-filling sappers or siege engines"
            if needs_sappers and deployed_siege == 0
            else "moat-filling sappers"
            if needs_sappers
            else "siege engines"
        )
        findings.append(
            FaultFinding(
                tick=tick,
                tile=tile,
                seat=idx.seat,
                category="unanswered_siege_or_fortress",
                gold_cost=round(gold_cost, 1),
                severity=_severity(gold_cost),
                summary=(
                    f"Threw {len(fallen_melee)} melee units across {len(waves)} wave(s) into "
                    f"fortified enemy seat {enemy} ({', '.join(fortress_features)}) with zero "
                    f"{missing_counter} ({gold_cost:.0f}g lost)"
                ),
                code_ref=code_ref,
                details={
                    "enemy_seat": enemy,
                    "melee_lost": len(fallen_melee),
                    "waves": len(waves),
                    "fortress_features": fortress_features,
                    "siege_deployed": deployed_siege,
                    "sappers_used": sappers_used,
                },
            )
        )

    return findings


# ---- Detector 8: forecast_vs_outcome_mismatch (#426 / foretold.py) ----


def _detect_forecast_mismatch(idx: _MatchIndex) -> list[FaultFinding]:
    findings: list[FaultFinding] = []
    seen_storms: set[tuple[int, int]] = set()

    # Path A: reuse ai/eye/foretold.py directly on storm_foretold records
    has_foretold = any(ev.get("name") == "storm_foretold" for ev in idx.trace.events)
    if has_foretold:
        seen_table = build_foretold_seen(idx.trace)
        for st in foretold.storms(idx.trace.events, seen_table, idx.trace.lives):
            start_t = int(st["tick"])
            unit_nrs = st.get("units", ())
            sent = len(unit_nrs)
            if sent == 0:
                continue
            pred_fall = float(st.get("fall", 0.0))
            pred_survival = max(0.0, 1.0 - pred_fall / sent)
            if st.get("rows"):
                actual_alive = int(st["rows"][-1][2][0])
                harm_breakdown = st["rows"][-1][2][2:]
            else:
                end_t = st["ends"][0] if "ends" in st else start_t + int(st.get("ticks", 800))
                actual_alive = sum(
                    1
                    for nr in unit_nrs
                    if (life := idx.unit_by_number(int(nr), start_t)) is not None
                    and (life.gone is None or life.gone > end_t)
                )
                harm_breakdown = [None] * len(foretold.BY)
            actual_lost = max(0, sent - actual_alive)
            actual_loss_rate = actual_lost / sent
            if pred_survival >= FORECAST_HIGH_SURVIVAL and actual_loss_rate >= FORECAST_SEVERE_LOSS:
                excess_lost = max(0.0, actual_lost - pred_fall)
                gold_cost = excess_lost * unit_gold_value(ASSASSIN)
                lord_nr = int(st.get("lord", 0))
                lord_life = idx.unit_by_number(lord_nr, start_t)
                tile = lord_life.tile(start_t) if lord_life else idx.my_keep
                enemy = lord_life.owner if lord_life else 0
                seen_storms.add((start_t, enemy))
                breakdown = {
                    name: val
                    for name, val in zip(foretold.BY, harm_breakdown, strict=True)
                    if val is not None
                }
                findings.append(
                    FaultFinding(
                        tick=start_t,
                        tile=tile,
                        seat=idx.seat,
                        category="forecast_vs_outcome_mismatch",
                        gold_cost=round(gold_cost, 1),
                        severity=_severity(gold_cost),
                        summary=(
                            f"Storm forecast predicted {pred_survival * 100:.0f}% survival "
                            f"({pred_fall:.1f}/{sent} fall), but actual losses were "
                            f"{actual_loss_rate * 100:.0f}% ({actual_lost}/{sent} lost, "
                            f"+{excess_lost:.1f} excess = {gold_cost:.0f}g drift)"
                        ),
                        code_ref="ai/brain/storm.py:Storm._played",
                        details={
                            "source": "storm_foretold",
                            "sent": sent,
                            "predicted_fall": pred_fall,
                            "predicted_survival": round(pred_survival, 3),
                            "actual_lost": actual_lost,
                            "actual_loss_rate": round(actual_loss_rate, 3),
                            "harm_breakdown": breakdown,
                        },
                    )
                )

    # Path B: storm_begins / strike_sent / raid_sent events
    events = idx.trace.events
    for i, ev in enumerate(events):
        name = ev.get("name")
        if name not in ("storm_begins", "raid_sent"):
            continue
        start_t = int(ev.get("tick", 0))
        enemy = int(ev.get("against", 0))
        if (start_t, enemy) in seen_storms:
            continue
        unit_nrs = [int(n) for n in ev.get("units", ())]
        sent = len(unit_nrs)
        if sent == 0:
            continue
        pred_fall = float(ev.get("fall" if name == "storm_begins" else "lost", 0.0))
        pred_survival = max(0.0, 1.0 - pred_fall / sent)
        if pred_survival < FORECAST_HIGH_SURVIVAL:
            continue
        end_t = start_t + max(int(ev.get("ticks", 600)) * 2, 800)
        if name == "storm_begins":
            for later in events[i + 1 :]:
                if later.get("name") in ("storm_wins", "storm_breaks_off", "storm_fails"):
                    end_t = int(later.get("tick", end_t))
                    break
        matched_lives = [
            life for nr in unit_nrs if (life := idx.unit_by_number(nr, start_t)) is not None
        ]
        if not matched_lives:
            continue
        actual_lost = sum(
            1 for life in matched_lives if life.gone is not None and start_t <= life.gone <= end_t
        )
        actual_loss_rate = actual_lost / sent
        if actual_loss_rate < FORECAST_SEVERE_LOSS:
            continue
        unit_kind = matched_lives[0].kind
        excess_lost = max(0.0, actual_lost - pred_fall)
        gold_cost = excess_lost * unit_gold_value(unit_kind)
        gather = ev.get("gather")
        tile = (
            (int(gather[0]), int(gather[1]))
            if isinstance(gather, (list, tuple)) and len(gather) == 2
            else idx.keeps.get(enemy, idx.my_keep)
        )
        code_ref = (
            "ai/brain/raid.py:Fear.losses"
            if name == "raid_sent"
            else "ai/brain/storm.py:Storm._played"
        )
        findings.append(
            FaultFinding(
                tick=start_t,
                tile=tile,
                seat=idx.seat,
                category="forecast_vs_outcome_mismatch",
                gold_cost=round(gold_cost, 1),
                severity=_severity(gold_cost),
                summary=(
                    f"{'Raid' if name == 'raid_sent' else 'Storm'} forecast predicted "
                    f"{pred_survival * 100:.0f}% survival ({pred_fall:.1f}/{sent} lost), "
                    f"but actual losses were {actual_loss_rate * 100:.0f}% "
                    f"({actual_lost}/{sent}, +{excess_lost:.1f} excess = {gold_cost:.0f}g drift)"
                ),
                code_ref=code_ref,
                details={
                    "source": name,
                    "enemy_seat": enemy,
                    "sent": sent,
                    "predicted_fall": pred_fall,
                    "predicted_survival": round(pred_survival, 3),
                    "actual_lost": actual_lost,
                    "actual_loss_rate": round(actual_loss_rate, 3),
                },
            )
        )

    return findings


def detect_faults(
    trace: MatchTrace,
    *,
    seat: int | None = None,
    top: int | None = None,
) -> list[FaultFinding]:
    """Run all 8 post-match fault detectors and return findings ranked by gold cost descending."""
    resolved_seat = trace.resolve_seat(seat)
    idx = _MatchIndex(trace, resolved_seat)
    findings: list[FaultFinding] = []
    findings.extend(_detect_assault_stalled(idx))
    findings.extend(_detect_bad_staging(idx))
    findings.extend(_detect_fire_or_plague(idx))
    findings.extend(_detect_idle_treasury(idx))
    findings.extend(_detect_stockpile_or_eco(idx))
    findings.extend(_detect_army_cap_or_merc_only(idx))
    findings.extend(_detect_unanswered_fortress(idx))
    findings.extend(_detect_forecast_mismatch(idx))
    findings.sort(key=lambda item: (-item.gold_cost, item.tick, item.category))
    return findings[:top] if top is not None else findings


def format_markdown(
    findings: Sequence[FaultFinding],
    trace: MatchTrace | None = None,
    seat: int | None = None,
) -> str:
    """Export ranked post-match fault report as crisp Markdown (#366 / #441)."""
    total_gold = sum(f.gold_cost for f in findings)
    lines = ["# Post-Match Fault Report (#441)", ""]
    if trace is not None:
        resolved = trace.resolve_seat(seat)
        lines.append(
            f"- **Source:** `{trace.source_path}` ({trace.source_kind})"
            f" | **Map:** {trace.map_name or 'unknown'}"
            f" | **Seat:** {resolved}"
            f" | **Ticks:** {trace.first_tick}..{trace.last_tick}"
        )
    lines.append(
        f"- **Findings:** {len(findings)} | **Estimated Total Mistake Cost:** {total_gold:,.1f}g"
    )
    lines.append("")
    if not findings:
        lines.append("No high-cost faults detected in this recording.")
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "| # | Gold Cost | Category | Tick | Tile | Code Location | Summary |",
            "|---:|---:|---|---:|---|---|---|",
        ]
    )
    for rank, f in enumerate(findings, 1):
        lines.append(
            f"| {rank} | {f.gold_cost:,.1f}g | `{f.category}` | {f.tick} "
            f"| `({f.tile[0]}, {f.tile[1]})` | `{f.code_ref}` | {f.summary} |"
        )
    return "\n".join(lines) + "\n"


def format_json(
    findings: Sequence[FaultFinding],
    trace: MatchTrace | None = None,
    seat: int | None = None,
) -> str:
    """Export ranked post-match fault report as structured JSON (#366 / #441)."""
    payload: dict[str, Any] = {
        "meta": {
            "source": trace.source_path if trace else None,
            "source_kind": trace.source_kind if trace else None,
            "map": trace.map_name if trace else None,
            "seat": trace.resolve_seat(seat) if trace else seat,
            "first_tick": trace.first_tick if trace else None,
            "last_tick": trace.last_tick if trace else None,
            "finding_count": len(findings),
            "total_gold_cost": round(sum(f.gold_cost for f in findings), 1),
        },
        "findings": [f.to_dict() for f in findings],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


__all__ = [
    "FAULT_CATEGORIES",
    "FaultFinding",
    "building_gold_value",
    "detect_faults",
    "format_json",
    "format_markdown",
    "unit_gold_value",
]
