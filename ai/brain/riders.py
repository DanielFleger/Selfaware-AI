"""Balance-agnostic, OpenSHC-grounded, L0-fair Horse Archer harassment controller (Wave 11A + upstream Riders).

Supports BOTH:
- Upstream 4-arg `Riders.decide(s, men, holds, busy)` and 2-arg `Riders.wants(have, works)` using
  `escort`, `takings.Takings`, `Spot`, and `Plan` (with live `rules`/`fight` balance resolution).
- Unified Wave 11A `Riders.decide(picture, riders, *, rules=..., fight=..., takings_book=..., home_crisis=..., tick=..., allowed_enemies=...)`
  and `Riders.wants(picture, *, rules=..., takings_book=..., max_riders=24)` with `RiderBalance`,
  `resolve_rider_balance`, shot-cycle persistence, and strict `--frozen` neutrality.
"""

import collections
import collections.abc
import dataclasses
import importlib.util
import math
import os
import sys
import typing
from collections.abc import Collection, Mapping


def _load_loader():
    mod = sys.modules.get("samurai__loader") or sys.modules.get("ai._loader")
    if mod is not None:
        sys.modules.setdefault("samurai__loader", mod)
        return mod
    path = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_loader.py")
    )
    spec = importlib.util.spec_from_file_location("samurai__loader", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["samurai__loader"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        if sys.modules.get("samurai__loader") is mod:
            del sys.modules["samurai__loader"]
        raise
    return mod


def _load_corpus_schema():
    existing = getattr(facts, "_CORPUS_SCHEMA", None)
    if existing is not None:
        return existing
    mod = sys.modules.get("ai.corpus.schema") or sys.modules.get("samurai_corpus_schema")
    if mod is not None:
        return mod
    path = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "corpus", "schema.py")
    )
    return _LOADER.load_file("samurai_corpus_schema", path)


_LOADER = _load_loader()
facts = _LOADER.load_facts()
escort = _LOADER.beside(__file__, "escort")
fortress = _LOADER.beside(__file__, "fortress")
tactics = _LOADER.beside(__file__, "tactics")
takings = _LOADER.beside(__file__, "takings")
volley = _LOADER.beside(__file__, "volley")
watch, battle, FIGHT, units = escort.watch, escort.battle, escort.FIGHT, takings.units
_SCHEMA = _load_corpus_schema()

# ---------------------------------------------------------------------------
# Public Constants
# ---------------------------------------------------------------------------

RIDER: int = facts.HORSE_ARCHER  # 74 (UT_A_HARCHER)
LORD: int = facts.LORD  # 55 (UT_LORD)
MARGIN: int = 6  # Stand-off buffer inside active firing range (48 Vanilla, 34 Ascension)
PRICE = units.price(RIDER)
REACH = FIGHT["reach"][RIDER] - escort.MARGIN
PACE = FIGHT["pace"][RIDER]
TAKES = (126 * takings.FALLS + 1270) / 110272
FALL = 10 * PRICE / 110272
PLACES = 4
SIDES = 8
CROWD = 16
LOOKS = escort.strike.WAVES

_LORD: int = LORD
_MIN_REACH: float = 12.0
_KEEP_MIN_STANDOFF: float = 18.0
_CLUSTER_CLUSTERS_MAX: int = 4
_RING_DIRECTIONS: int = 8
_SHOT_CYCLE_FALLBACK: int = int(_SCHEMA.BASE_UNIT_SHOT_CYCLES.get(RIDER, 78))
_SHOT_RELEASE_TICKS: int = 54  # `mil.horse_archer_kite`: arrow leaves bow ~54 ticks into cycle
_EMERGENCY_KITE_COOLDOWN: int = 8  # tiny anti-jitter guard when dodging same tile
_SOFT_PREY_MAX_SHOTS: int = 12  # focus workers & soft/unarmored troops, never heavy tanks
_ENGAGEMENT_WINDOW_TICKS: float = 900.0
_PAYBACK_WINDOW_TICKS: float = 4800.0
_RETREAT_STEP_TILES: int = 10
_KILL_EFFICIENCY: float = 0.45  # sustained hit/acquisition efficiency against moving workers

# OpenSHC `updateUnits.cpp:558` Vanilla speed levels for proportional pace scaling under mods
_VANILLA_SPEED_LEVEL: Mapping[int, int] = _SCHEMA.VANILLA_COMBAT.unit_speed_level
_BASE_SHOT_CYCLES: Mapping[int, int] = _SCHEMA.BASE_UNIT_SHOT_CYCLES

# Baseline Vanilla projectile damage vs UT_A_ASSASSIN (73), matching `volley.py` calibration
_VOLLEY_BASE_ARROW = 1500.0
_VOLLEY_BASE_BOLT = 8000.0
_VOLLEY_BASE_STONE = 500.0


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class RiderBalance:
    """Resolved active balance profile for Horse Archers and hostile threats."""

    raw_range: float
    reach: float
    rider_hp: int
    rider_price: float
    rider_pace: float
    shot_cycle: int
    ranges: Mapping[int, float]
    paces: Mapping[int, float]
    prices: Mapping[int, float]
    snapshot: tactics.CombatSnapshot


@dataclasses.dataclass(frozen=True)
class _Prey:
    unit_id: int
    owner: int
    kind: int
    pos: tuple[int, int]
    is_worker: bool
    value: float
    shots_to_kill: int
    gold_per_tick: float


@dataclasses.dataclass(frozen=True)
class _ShooterThreat:
    unit_id: int
    pos: tuple[int, int]
    kind: int
    reach: float


@dataclasses.dataclass(frozen=True)
class _MeleeThreat:
    unit_id: int
    pos: tuple[int, int]
    kind: int
    danger_radius: float


@dataclasses.dataclass
class RiderPlan:
    """Active harassment plan targeting one enemy economy/soft cluster from a safe standoff tile."""

    enemy: int
    spot: tuple[int, int]
    reach: float
    net_rate: float
    prey_ids: tuple[int, ...]


class Spot(typing.NamedTuple):
    """What there is to shoot at from a tile: `prey` {unit: the gold his owner loses with him}, how many of his shooters `hit` the tile, what
    they take from her there in a tick, in gold (`fire`), and his fighters who are `near` it."""

    enemy: int
    tile: tuple
    prey: dict
    workers: int
    hit: int
    fire: float
    near: tuple = ()


class Plan:
    def __init__(self, spot, riders):
        self.spot, self.riders = spot, riders


# ---------------------------------------------------------------------------
# Balance & Combat Physics Helpers
# ---------------------------------------------------------------------------


def _dist(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def resolve_rider_balance(
    *,
    rules=None,
    fight: Mapping | None = None,
    picture: Mapping | None = None,
) -> RiderBalance:
    """Resolve active Horse Archer range, HP, price, pace, shot cycle, and threat tables."""
    eff_rules = rules if rules is not None else (picture.get("rules") if picture else None)
    eff_fight = fight if fight is not None else (picture.get("fight") if picture else None)
    snap = tactics.resolve_combat_snapshot(rules=eff_rules, fight=eff_fight)

    ranges = dict(snap.unit_range)
    raw_range = float(ranges.get(RIDER, facts.RANGE.get(RIDER, 54)))
    reach = max(_MIN_REACH, raw_range - float(MARGIN))
    rider_hp = max(1, int(snap.unit_health.get(RIDER, 10000)))

    # Resolve unit prices: modded rules > fight["prices"] > Vanilla
    rules_is_vanilla = eff_rules is None or (
        getattr(eff_rules, "is_modded", None) is False
        or getattr(eff_rules, "provenance", None) == "openshc_141_base"
    )
    prices: dict[int, float] = {int(k): float(v) for k, v in _SCHEMA.VANILLA.unit_gold_cost.items()}
    if isinstance(eff_fight, collections.abc.Mapping) and isinstance(
        eff_fight.get("prices"), collections.abc.Mapping
    ):
        for k, v in eff_fight["prices"].items():
            if v is not None:
                prices[int(k)] = float(v)
    if eff_rules is not None and not rules_is_vanilla:
        r_costs = getattr(eff_rules, "unit_gold_cost", None) or getattr(
            eff_rules, "unit_prices", None
        )
        if isinstance(r_costs, collections.abc.Mapping):
            for k, v in r_costs.items():
                if v is not None:
                    prices[int(k)] = float(v)
    rider_price = max(1.0, float(prices.get(RIDER, 80.0)))

    # Resolve movement paces (ticks/tile; lower = faster) using OpenSHC `(speed + 1)` scaling
    paces: dict[int, float] = {int(k): float(v) for k, v in facts.PACE.items()}
    if isinstance(eff_fight, collections.abc.Mapping) and isinstance(
        eff_fight.get("pace"), collections.abc.Mapping
    ):
        for k, v in eff_fight["pace"].items():
            if v is not None and float(v) > 0:
                paces[int(k)] = float(v)
    if eff_rules is not None and not rules_is_vanilla:
        r_spd = getattr(eff_rules, "unit_speed_level", None)
        if isinstance(r_spd, collections.abc.Mapping):
            for k, spd in r_spd.items():
                if spd is None:
                    continue
                ki = int(k)
                new_spd = max(0, int(spd))
                van_spd = max(0, int(_VANILLA_SPEED_LEVEL.get(ki, 1) or 1))
                base_pace = float(facts.PACE.get(ki, (van_spd + 1) * 8.0))
                paces[ki] = round(base_pace * (new_spd + 1) / (van_spd + 1), 2)
    rider_pace = max(1.0, float(paces.get(RIDER, 10.7)))

    shot_cycle = _SHOT_CYCLE_FALLBACK
    if eff_rules is not None:
        cycles = getattr(eff_rules, "unit_shot_cycle_ticks", None)
        if isinstance(cycles, collections.abc.Mapping) and cycles.get(RIDER):
            shot_cycle = max(1, int(cycles[RIDER]))

    return RiderBalance(
        raw_range=raw_range,
        reach=reach,
        rider_hp=rider_hp,
        rider_price=rider_price,
        rider_pace=rider_pace,
        shot_cycle=shot_cycle,
        ranges=ranges,
        paces=paces,
        prices=prices,
        snapshot=snap,
    )


def _melee_danger_radius(kind: int, bal: RiderBalance) -> float:
    """Danger buffer around a closing melee / short-range threat scaled by active speed ratio."""
    enemy_pace = max(1.0, float(bal.paces.get(kind, 24.0)))
    speed_ratio = bal.rider_pace / enemy_pace
    base = 8.0 + 14.0 * speed_ratio
    if kind == facts.FIRE_THROWER:
        ft_reach = float(bal.ranges.get(facts.FIRE_THROWER, 11.0))
        base = max(base, ft_reach + 5.0)
    elif kind == _LORD:
        base = max(base, 14.0)
    return min(bal.reach * 0.75, max(8.0, base))


def _shooter_hp_dps_to_rider(
    shooter_kind: int,
    distance: float,
    bal: RiderBalance,
) -> float:
    """Estimate HP/tick dealt by one enemy shooter of `shooter_kind` to a Horse Archer."""
    s_reach = float(bal.ranges.get(shooter_kind, 0.0))
    if s_reach <= 0.0 or distance > s_reach:
        return 0.0

    dmg_to_rider = tactics.shot_damage(shooter_kind, RIDER, snapshot=bal.snapshot)
    rel = min(1.0, max(0.0, distance / max(1.0, s_reach)))
    hit_prob = 0.55 - 0.30 * rel  # 0.55 point-blank down to 0.25 at max range

    # Siege engines (Tower Ballista / Fire Ballista) use direct OpenSHC bolt lethality
    if shooter_kind in (facts.BALLISTA, facts.FIRE_BALLISTA):
        return (dmg_to_rider / 220.0) * max(0.35, hit_prob)

    enemy_cycle = float(_BASE_SHOT_CYCLES.get(shooter_kind, 120))
    direct_dps = (dmg_to_rider / max(1.0, enemy_cycle)) * hit_prob

    base_rate = float(volley.rate(shooter_kind, distance, ranges=bal.ranges))
    if base_rate <= 0.0:
        return max(0.0, direct_dps)
    if shooter_kind == facts.CROSSBOWMAN:
        scale = dmg_to_rider / _VOLLEY_BASE_BOLT
    elif shooter_kind == facts.SLINGER:
        scale = dmg_to_rider / _VOLLEY_BASE_STONE
    elif shooter_kind == facts.FIRE_THROWER:
        scale = 1.0
    else:
        scale = dmg_to_rider / _VOLLEY_BASE_ARROW
    volley_dps = max(0.0, base_rate * scale)
    return max(direct_dps, volley_dps)


def _incoming_shooter_threat(
    tile: tuple[int, int],
    shooters: list[_ShooterThreat],
    n_riders: int,
    bal: RiderBalance,
) -> tuple[float, float, int]:
    """Return `(gold_loss_per_tick_per_rider, hp_loss_per_tick_per_rider, in_range_count)`."""
    if not shooters:
        return 0.0, 0.0, 0
    total_hp_dps = 0.0
    in_range = 0
    for s in shooters:
        d = _dist(tile, s.pos)
        if d <= s.reach:
            dps = _shooter_hp_dps_to_rider(s.kind, d, bal)
            if dps > 0.0:
                total_hp_dps += dps
                in_range += 1
    if in_range == 0:
        return 0.0, 0.0, 0
    # Spread concentration factor from `volley.py` (FEWER = 0.4) averaged per rider
    riders_n = max(1, int(n_riders))
    conc = max(1.0, in_range / riders_n) ** -volley.FEWER
    hp_per_rider = (total_hp_dps * conc) / riders_n
    gold_per_rider = (hp_per_rider / max(1, bal.rider_hp)) * bal.rider_price
    return gold_per_rider, hp_per_rider, in_range


# ---------------------------------------------------------------------------
# L0-Fair Picture Parsing Helpers
# ---------------------------------------------------------------------------


def _extract_rider_positions(
    picture: Mapping,
    riders: Collection,
) -> dict[int, tuple[int, int]]:
    """Extract `{nr: (x, y)}` for living owned Horse Archers from `riders` and `picture`."""
    positions = picture.get("positions") or {}
    kinds = picture.get("kinds") or {}
    out: dict[int, tuple[int, int]] = {}
    for item in riders:
        if isinstance(item, collections.abc.Mapping):
            nr_raw = item.get("nr")
            if nr_raw is None:
                continue
            nr = int(nr_raw)
            utype = item.get("type", kinds.get(nr, RIDER))
            if utype is not None and int(utype) != RIDER:
                continue
            if item.get("x") is not None and item.get("y") is not None:
                out[nr] = (int(item["x"]), int(item["y"]))
            elif nr in positions:
                pos = positions[nr]
                out[nr] = (int(pos[0]), int(pos[1]))
        else:
            nr = int(item)
            if nr not in positions:
                continue
            if nr in kinds and int(kinds[nr]) != RIDER:
                continue
            pos = positions[nr]
            out[nr] = (int(pos[0]), int(pos[1]))
    return out


def _extract_allowed_enemies(
    picture: Mapping,
    allowed_enemies: Collection[int] | None,
) -> set[int]:
    keeps = picture.get("keeps") or {}
    raw_enemies = picture.get("enemies")
    if allowed_enemies is not None:
        slots = {int(e) for e in allowed_enemies}
    elif raw_enemies is not None:
        slots = {int(e) for e in raw_enemies}
    else:
        slots = set()
        for info in (picture.get("enemy_workers") or {}).values():
            if isinstance(info, collections.abc.Mapping) and info.get("owner") is not None:
                slots.add(int(info["owner"]))
    if keeps and raw_enemies is not None:
        standing = {int(e) for e in slots if int(e) in keeps}
        if standing or not (picture.get("enemy_workers") or {}):
            slots = standing
    return slots


def _infer_hostile_owner(
    pos: tuple[int, int],
    enemy_slots: set[int],
    keeps: Mapping,
) -> int | None:
    if not enemy_slots:
        return None
    if len(enemy_slots) == 1:
        return next(iter(enemy_slots))
    best_slot = None
    best_d = math.inf
    for slot in sorted(enemy_slots):
        kpos = keeps.get(slot)
        if kpos is None:
            continue
        d = _dist(pos, (int(kpos[0]), int(kpos[1])))
        if d < best_d:
            best_d = d
            best_slot = slot
    return best_slot if best_slot is not None else min(enemy_slots)


def _collect_prey_and_threats(
    picture: Mapping,
    enemy_slots: set[int],
    bal: RiderBalance,
    *,
    rules=None,
) -> tuple[dict[int, list[_Prey]], list[_ShooterThreat], list[_MeleeThreat]]:
    """Collect L0-fair living visible prey and visible non-hidden hostile threats."""
    eff_rules = rules if rules is not None else picture.get("rules")
    keeps = picture.get("keeps") or {}
    tpp = picture.get("ticks_per_peasant")
    worker_val = takings.worker_kill_value(rules=eff_rules, ticks_per_peasant=tpp)

    prey_by_enemy: dict[int, list[_Prey]] = collections.defaultdict(list)
    seen_prey_ids: set[int] = set()
    shooters: list[_ShooterThreat] = []
    melee_threats: list[_MeleeThreat] = []

    # 1. Living visible enemy workers (already L0-filtered from `living_visible` in `ai/run.py`)
    enemy_workers = picture.get("enemy_workers") or {}
    for w_nr_raw, w_info in enemy_workers.items():
        if not isinstance(w_info, collections.abc.Mapping):
            continue
        owner_raw = w_info.get("owner")
        pos_raw = w_info.get("pos")
        if owner_raw is None or pos_raw is None:
            continue
        owner = int(owner_raw)
        if owner not in enemy_slots:
            continue
        wtype = int(w_info.get("type", facts.PEASANT))
        if wtype not in takings.WORKERS:
            continue
        w_nr = int(w_nr_raw)
        w_pos = (int(pos_raw[0]), int(pos_raw[1]))
        dmg = tactics.shot_damage(RIDER, wtype, snapshot=bal.snapshot)
        w_hp = int(bal.snapshot.unit_health.get(wtype, 2500))
        shots = max(1, math.ceil(w_hp / max(1.0, dmg)))
        gpt = (worker_val * _KILL_EFFICIENCY) / max(1.0, float(shots * bal.shot_cycle))
        prey_by_enemy[owner].append(
            _Prey(
                unit_id=w_nr,
                owner=owner,
                kind=wtype,
                pos=w_pos,
                is_worker=True,
                value=worker_val,
                shots_to_kill=shots,
                gold_per_tick=gpt,
            )
        )
        seen_prey_ids.add(w_nr)

    # 2. Visible non-hidden hostile units from `picture["hostile"]` / `picture["hostiles"]`
    raw_hostiles = picture.get("hostile")
    if not raw_hostiles:
        raw_hostiles = picture.get("hostiles") or {}
    hostile_kinds = picture.get("hostile_kinds") or {}
    hostile_owners = picture.get("hostile_owners") or {}

    for h_nr_raw, h_val in raw_hostiles.items():
        h_nr = int(h_nr_raw)
        if isinstance(h_val, collections.abc.Mapping):
            # Strict L0 fairness: NEVER target or react to hidden/unrevealed units
            if h_val.get("hidden") is True or h_val.get("revealed") is False:
                continue
            if h_val.get("dying") is True:
                continue
            if "pos" in h_val and h_val["pos"] is not None:
                h_pos = (int(h_val["pos"][0]), int(h_val["pos"][1]))
            elif h_val.get("x") is not None and h_val.get("y") is not None:
                h_pos = (int(h_val["x"]), int(h_val["y"]))
            else:
                continue
            h_kind = int(h_val.get("type", hostile_kinds.get(h_nr, facts.ARAB_SWORDSMAN)))
            h_owner_raw = h_val.get("owner", hostile_owners.get(h_nr))
        else:
            h_pos = (int(h_val[0]), int(h_val[1]))
            h_kind = int(hostile_kinds.get(h_nr, facts.ARAB_SWORDSMAN))
            h_owner_raw = hostile_owners.get(h_nr)

        h_reach = float(bal.ranges.get(h_kind, 0.0))
        if h_reach > 0.0:
            shooters.append(_ShooterThreat(h_nr, h_pos, h_kind, h_reach))
        if h_kind in facts.MELEE_UNITS or h_kind in (facts.FIRE_THROWER, _LORD):
            melee_threats.append(
                _MeleeThreat(h_nr, h_pos, h_kind, _melee_danger_radius(h_kind, bal))
            )

        # Exposed soft/unarmored non-Lord hostile units as secondary prey
        if h_nr in seen_prey_ids or h_kind == _LORD:
            continue
        owner = (
            int(h_owner_raw)
            if h_owner_raw is not None
            else _infer_hostile_owner(h_pos, enemy_slots, keeps)
        )
        if owner is None or owner not in enemy_slots:
            continue
        dmg = tactics.shot_damage(RIDER, h_kind, snapshot=bal.snapshot)
        h_hp = int(bal.snapshot.unit_health.get(h_kind, 10000))
        shots = max(1, math.ceil(h_hp / max(1.0, dmg)))
        if shots > _SOFT_PREY_MAX_SHOTS:
            continue
        unit_val = takings.unit_replacement_cost(
            h_kind,
            rules=eff_rules,
            unit_prices=bal.prices,
            ticks_per_peasant=tpp,
        )
        if unit_val <= 0.0:
            continue
        gpt = (unit_val * _KILL_EFFICIENCY) / max(1.0, float(shots * bal.shot_cycle))
        prey_by_enemy[owner].append(
            _Prey(
                unit_id=h_nr,
                owner=owner,
                kind=h_kind,
                pos=h_pos,
                is_worker=False,
                value=unit_val,
                shots_to_kill=shots,
                gold_per_tick=gpt,
            )
        )
        seen_prey_ids.add(h_nr)

    return prey_by_enemy, shooters, melee_threats


def _enemy_yield_factors(
    enemy: int,
    raw_gain_per_tick: float,
    takings_book,
) -> tuple[float, float]:
    """Return `(effective_gain_per_tick, multiplier)` honoring `frozen=True` neutrality."""
    if takings_book is None:
        return raw_gain_per_tick, 1.0
    mult = (
        float(takings_book.yield_multiplier(enemy))
        if hasattr(takings_book, "yield_multiplier")
        else 1.0
    )
    if mult <= 0.0:
        return 0.0, 0.0
    adj = raw_gain_per_tick * mult
    if hasattr(takings_book, "paid"):
        paid_rate = float(takings_book.paid(enemy, raw_gain_per_tick))
        if paid_rate <= 0.0:
            return 0.0, 0.0
        # Reflect negative observed drag while keeping frozen=True strictly identical to raw_gain
        if paid_rate < adj:
            adj = paid_rate
    return adj, mult


def _tile_walkable(
    tile: tuple[int, int],
    blocked: frozenset[tuple[int, int]],
) -> bool:
    return fortress.on_map(tile) and tile not in blocked


def _keep_safe(
    tile: tuple[int, int],
    enemy_keep: tuple[int, int] | None,
    bal: RiderBalance,
) -> bool:
    if enemy_keep is None:
        return True
    min_keep_dist = max(_KEEP_MIN_STANDOFF, min(22.0, bal.reach * 0.6))
    return _dist(tile, enemy_keep) >= min_keep_dist


def _evaluate_spot(
    enemy: int,
    tile: tuple[int, int],
    enemy_prey: list[_Prey],
    shooters: list[_ShooterThreat],
    melee_threats: list[_MeleeThreat],
    n_riders: int,
    bal: RiderBalance,
    takings_book,
    enemy_keep: tuple[int, int] | None,
    blocked: frozenset[tuple[int, int]],
) -> tuple[float, float, list[_Prey]] | None:
    """Evaluate a candidate standoff tile: returns `(net_rate_per_rider, raw_gain, in_reach_prey)`."""
    if not _tile_walkable(tile, blocked) or not _keep_safe(tile, enemy_keep, bal):
        return None
    # Reject if any melee/close threat stands within its closing danger buffer
    for m in melee_threats:
        if _dist(tile, m.pos) <= m.danger_radius:
            return None

    in_reach = [p for p in enemy_prey if _dist(tile, p.pos) <= bal.reach]
    if not in_reach:
        return None

    # Best harvestable gold/tick per rider at this tile (workers first, capped by available prey)
    sorted_prey = sorted(
        in_reach,
        key=lambda p: (0 if p.is_worker else 1, -p.gold_per_tick, _dist(tile, p.pos), p.unit_id),
    )
    top_k = sorted_prey[: max(1, min(len(sorted_prey), n_riders))]
    raw_gain = sum(p.gold_per_tick for p in top_k) / max(1, len(top_k))
    eff_gain, _ = _enemy_yield_factors(enemy, raw_gain, takings_book)
    if eff_gain <= 0.0:
        return None

    loss_gold, loss_hp, _in_rng = _incoming_shooter_threat(tile, shooters, n_riders, bal)
    # Never stand under overwhelming shooter fire
    if loss_gold >= eff_gain * 0.85 or (loss_hp > 0.0 and loss_hp >= bal.rider_hp / 400.0):
        return None

    net_rate = eff_gain - loss_gold
    if net_rate <= 0.0:
        return None
    return net_rate, eff_gain, sorted_prey


def _candidate_spots_for_enemy(
    enemy_prey: list[_Prey],
    bal: RiderBalance,
    blocked: frozenset[tuple[int, int]],
    ground_fn=None,
) -> list[tuple[int, int]]:
    """Generate candidate standoff tiles around the top prey clusters within active `bal.reach`."""
    cell = max(8, int(bal.reach // 3))
    clusters: dict[tuple[int, int], list[_Prey]] = collections.defaultdict(list)
    for p in enemy_prey:
        clusters[(p.pos[0] // cell, p.pos[1] // cell)].append(p)

    ranked_clusters = sorted(
        clusters.values(),
        key=lambda grp: (
            -sum(1 for p in grp if p.is_worker),
            -sum(p.value for p in grp),
            min(p.unit_id for p in grp),
        ),
    )[:_CLUSTER_CLUSTERS_MAX]

    standoff_outer = max(_MIN_REACH, bal.reach - 4.0)
    standoff_inner = max(_MIN_REACH, bal.reach - 8.0)
    raw_tiles: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for grp in ranked_clusters:
        cx = sum(p.pos[0] for p in grp) / len(grp)
        cy = sum(p.pos[1] for p in grp) / len(grp)
        for radius in (standoff_outer, standoff_inner):
            for idx in range(_RING_DIRECTIONS):
                angle = (2.0 * math.pi * idx) / _RING_DIRECTIONS
                cand = (round(cx + radius * math.cos(angle)), round(cy + radius * math.sin(angle)))
                if cand not in seen and _tile_walkable(cand, blocked):
                    seen.add(cand)
                    raw_tiles.append(cand)

    if ground_fn is not None and raw_tiles:
        snapped = ground_fn(raw_tiles)
        valid: list[tuple[int, int]] = []
        seen_snap: set[tuple[int, int]] = set()
        for t in snapped:
            if t is not None:
                tt = (int(t[0]), int(t[1]))
                if tt not in seen_snap and _tile_walkable(tt, blocked):
                    seen_snap.add(tt)
                    valid.append(tt)
        return valid
    return raw_tiles


def _pick_retreat_tile(
    rpos: tuple[int, int],
    shooters: list[_ShooterThreat],
    melee_threats: list[_MeleeThreat],
    home: tuple[int, int] | None,
    enemy_keep: tuple[int, int] | None,
    bal: RiderBalance,
    blocked: frozenset[tuple[int, int]],
    ground_fn=None,
) -> tuple[int, int]:
    """Compute a safe on-map retreat/kite tile moving away from lethal threats."""
    rx, ry = 0.0, 0.0
    for m in melee_threats:
        d = _dist(rpos, m.pos)
        if d <= m.danger_radius + 8.0:
            w = 3.0 / max(1.0, d * d)
            dx = rpos[0] - m.pos[0]
            dy = rpos[1] - m.pos[1]
            norm = max(1e-6, math.hypot(dx, dy))
            rx += (dx / norm) * w
            ry += (dy / norm) * w
    for s in shooters:
        d = _dist(rpos, s.pos)
        if d <= s.reach + 4.0:
            w = 1.5 / max(1.0, d * d)
            dx = rpos[0] - s.pos[0]
            dy = rpos[1] - s.pos[1]
            norm = max(1e-6, math.hypot(dx, dy))
            rx += (dx / norm) * w
            ry += (dy / norm) * w
    if home is not None:
        hx = home[0] - rpos[0]
        hy = home[1] - rpos[1]
        hnorm = math.hypot(hx, hy)
        if hnorm > 1e-6:
            rx += (hx / hnorm) * 0.25
            ry += (hy / hnorm) * 0.25
    norm = math.hypot(rx, ry)
    if norm < 1e-6:
        if enemy_keep is not None:
            rx = float(rpos[0] - enemy_keep[0])
            ry = float(rpos[1] - enemy_keep[1])
            norm = max(1e-6, math.hypot(rx, ry))
        else:
            rx, ry, norm = 1.0, 0.0, 1.0
    ux, uy = rx / norm, ry / norm

    candidates: list[tuple[int, int]] = []
    for angle_deg in (0, 30, -30, 60, -60, 90, -90, 135, -135):
        rad = math.radians(angle_deg)
        vx = ux * math.cos(rad) - uy * math.sin(rad)
        vy = ux * math.sin(rad) + uy * math.cos(rad)
        for step in (_RETREAT_STEP_TILES, 6, 3):
            cand = (round(rpos[0] + vx * step), round(rpos[1] + vy * step))
            if cand != rpos and _tile_walkable(cand, blocked):
                candidates.append(cand)
    if ground_fn is not None and candidates:
        snapped = [
            (int(t[0]), int(t[1]))
            for t in ground_fn(candidates[:8])
            if t is not None and _tile_walkable((int(t[0]), int(t[1])), blocked)
        ]
        if snapped:
            candidates = snapped + candidates
    for cand in candidates:
        if _keep_safe(cand, enemy_keep, bal):
            return cand
    if candidates:
        return candidates[0]
    if home is not None and _tile_walkable(home, blocked):
        return home
    return rpos


# ---------------------------------------------------------------------------
# Riders Controller
# ---------------------------------------------------------------------------


class Riders:
    """Balance-agnostic, L0-fair Horse Archer economy-harassment & kiting controller.

    Supports both upstream 4-arg `decide(s, men, holds, busy)` / 2-arg `wants(have, works)` and
    Wave 11A `decide(picture, riders, *, rules=..., takings_book=..., ...)` / `wants(picture, ...)`.
    """

    def __init__(self) -> None:
        self.plan: RiderPlan | Plan | None = None
        self.rules = None
        self.targets: dict[int, int] = {}
        self.assigned: set[int] = set()
        self.last_order_tick: dict[int, int] = {}
        self._last_move_dest: dict[int, tuple[int, int]] = {}
        self._last_tick: int = -1
        # Upstream spot/takings tracking state
        self.next: int = 0
        self.spots: list[Spot] = []
        self.takings = takings.Takings()
        self.fallen: int = 0
        self.after: dict[int, int] = {}

    def set_rules(self, rules) -> None:
        """Bind active `LiveRuleset` for live-balance standoff/cost resolution."""
        self.rules = rules

    @property
    def out(self) -> set[int]:
        if isinstance(self.plan, Plan):
            return set(self.plan.riders)
        return set(self.assigned)

    def reset(self) -> None:
        """Clear all active harassment plans, ownership, and shot-cycle timers."""
        self.plan = None
        self.targets.clear()
        self.assigned.clear()
        self.last_order_tick.clear()
        self._last_move_dest.clear()
        self.after.clear()

    def decide(
        self,
        picture: Mapping,
        riders: Collection,
        holds=None,
        busy: bool = False,
        *,
        rules=None,
        fight: Mapping | None = None,
        takings_book=None,
        home_crisis: bool = False,
        tick: int = 0,
        allowed_enemies: Collection[int] | None = None,
    ):
        """Plan harassment / kite / retreat orders for `riders`.

        When `holds` is callable (upstream 4-arg signature `decide(s, men, holds, busy)`):
            Returns `[(units, verb, aim, reason, enemy)]`.
        Otherwise (Wave 11A keyword signature):
            Returns `(orders, owned_rider_ids)` with canonical 4-tuple orders.
        """
        if callable(holds):
            return self._decide_upstream(picture, riders, holds, busy)
        return self._decide_wave11(
            picture,
            riders,
            rules=rules,
            fight=fight,
            takings_book=takings_book,
            home_crisis=home_crisis,
            tick=tick,
            allowed_enemies=allowed_enemies,
        )

    # --- upstream spot/takings mode (live-rules aware) ---

    @staticmethod
    def _live_profile(s: Mapping):
        """Resolve `(table, reach, raw_reach, pace, price)` for upstream mode, honoring live `rules`/`fight`."""
        table = escort._resolve_table(s)
        rules = s.get("rules")
        raw_reach = float(table["reach"].get(RIDER, FIGHT["reach"][RIDER]))
        if table is FIGHT and rules is None:
            return table, REACH, raw_reach, PACE, PRICE
        reach = max(12.0, raw_reach - escort.MARGIN)
        pace = float(table["pace"].get(RIDER, PACE))
        price = float(PRICE)
        if rules is not None:
            r_costs = getattr(rules, "unit_gold_cost", None) or getattr(rules, "unit_prices", None)
            if isinstance(r_costs, collections.abc.Mapping) and r_costs.get(RIDER) is not None:
                price = max(1.0, float(r_costs[RIDER]))
        elif isinstance(table.get("prices"), collections.abc.Mapping) and table["prices"].get(
            RIDER
        ):
            price = max(1.0, float(table["prices"][RIDER]))
        return table, reach, raw_reach, pace, price

    def _decide_upstream(self, s, men, holds, busy):
        tick, positions = s["tick"], s["positions"]
        plan = self.plan if isinstance(self.plan, Plan) else None
        self._count(s)
        men = [nr for nr in men if nr in positions]
        if busy or s.get("ground") is None or not holds(men):
            self.plan, self.targets = None, {}
            self.assigned.clear()
            return []
        here = None
        if plan:
            plan.riders = [nr for nr in plan.riders if nr in men]
            stands = plan.spot.enemy in s["enemies"] and plan.spot.enemy in s["keeps"]
            if plan.riders and stands:
                here = self._spot(s, plan.spot.enemy, plan.spot.tile)
                if not self._stays(s, here):
                    self.after.update((nr, s["hostile_kinds"][nr]) for nr in here.near)
                    here = None
            self.plan = plan if here else None
        look = tick >= self.next
        if look:
            self.next, self.after = tick + LOOKS, {}
            self.spots = self._spots(s)
        if isinstance(self.plan, Plan):
            self.plan.riders = men
        elif (
            men and (plan or look)
        ):  # to the next tile at once: of those she knows, a look at the ground takes the game's time
            self.plan = self._best(s, men)
            here = self.plan and self.plan.spot
        if not isinstance(self.plan, Plan):
            self.plan = None
            self.targets = {}
            self.assigned.clear()
            return []
        self.assigned = set(self.plan.riders)
        return self._told(s, here)

    def _stays(self, s, here):
        """Whether they go on shooting from their tile: there is somebody, no more of his shooters reach it than they came for, and whoever
        of his fighters is near falls for less than he is worth."""
        plan = self.plan
        if not here.prey or here.hit > plan.spot.hit:
            return False
        if not here.near:
            return True
        table, _reach, _raw, _pace, price = self._live_profile(s)
        there = self._there(s, plan)
        his = collections.Counter(s["hostile_kinds"][nr] for nr in here.near)
        far = min(math.dist(s["hostile"][nr], plan.spot.tile) for nr in here.near)
        left, theirs = battle.fight({RIDER: len(there)}, his, table, far)
        lost = (len(there) - left.get(RIDER, 0)) * price
        return bool(there) and not theirs and lost < sum(here.prey.get(nr, 0.0) for nr in here.near)

    @staticmethod
    def _there(s, plan):
        return [
            nr
            for nr in plan.riders
            if escort.apart(s["positions"][nr], plan.spot.tile) <= escort.ARRIVED
        ]

    def _count(self, s):
        """What came of it since the look before. Who rides shoots by himself, nobody knows at whom: one of that enemy's people who has gone
        while a rider on his way had him in reach counts as his."""
        plan = self.plan if isinstance(self.plan, Plan) else None
        positions, people = s["positions"], s.get("people") or {}
        _table, _reach, raw_reach, _pace, price = self._live_profile(s)
        out = {nr: plan.spot.enemy for nr in self.out if nr in positions} if plan else {}
        aimed, hopes = set(self.targets.values()), {}
        if out and plan:
            each = self._brings(plan.spot, len(out)) / len(out)
            hopes = dict.fromkeys(out, each)
            way = [positions[nr] for nr in out if nr not in self.targets]
            for nr, (owner, _kind, at) in self.takings.people.items():
                if nr not in people and owner == plan.spot.enemy:
                    if any(math.dist(at, mine) <= raw_reach for mine in way):
                        aimed.add(nr)
        self.takings.look(
            s["tick"], out, positions, people, s["keeps"], aimed, hopes, rules=s.get("rules")
        )
        fallen = len(self.out) - len(out) if plan else 0
        if fallen and plan:
            self.takings.lost(plan.spot.enemy, fallen * price)
            self.fallen += fallen

    def _told(self, s, here):
        """Who is there shoots, everybody else rides there."""
        spot, positions = self.plan.spot, s["positions"]
        there = self._there(s, self.plan)
        way = [nr for nr in self.plan.riders if nr not in there]
        told = [(way, "move", spot.tile, "harries", spot.enemy)] if way else []
        first = [nr for nr in here.near if nr in here.prey]
        prey = first or list(here.prey)
        self.targets = {nr: foe for nr, foe in self.targets.items() if nr in there and foe in prey}
        shot = collections.Counter(self.targets.values())
        at = {foe: s["people"][foe][2] for foe in prey}
        for nr in there:
            if nr not in self.targets:
                foe = min(at, key=lambda foe: (shot[foe], math.dist(positions[nr], at[foe]), foe))
                self.targets[nr] = foe
                shot[foe] += 1
        whose = collections.defaultdict(list)
        for nr, foe in sorted(self.targets.items()):
            whose[foe].append(nr)
        return told + [
            (who, "attack", foe, "harries", spot.enemy) for foe, who in sorted(whose.items())
        ]

    def _spot(self, s, enemy, tile):
        """What there is at this tile."""
        table, live_reach, _raw, _pace, _price = self._live_profile(s)
        kinds, reach, rules = s["hostile_kinds"], table["reach"], s.get("rules")
        prey, workers, shooters, near = {}, 0, [], []
        for nr, at in s["hostile"].items():
            kind, far = kinds.get(nr), math.dist(at, tile)
            if kind in reach:
                if far <= reach[kind]:
                    shooters.append(kind)
            elif kind in table["health"] and escort.apart(at, tile) <= escort.CLASH:
                near.append(nr)
        for nr, (owner, kind, at) in (s.get("people") or {}).items():
            if owner != enemy or kind == LORD or kind in reach or math.dist(at, tile) > live_reach:
                continue
            if kind not in takings.WORKERS and nr not in s["hostile"]:
                continue  # an assassin whom nobody of hers sees
            gold = takings.worth(kind, rules=rules)
            if gold:
                prey[nr] = gold
                workers += kind in takings.WORKERS
        fire = len(shooters) * escort.Escort._under_fire({RIDER: 1}, set(shooters), table)
        return Spot(enemy, tile, prey, workers, len(shooters), fire, tuple(sorted(near)))

    def _spots(self, s):
        """[Spot] around the biggest crowds of each enemy's workers, where she can stand and nobody is at her."""
        _table, live_reach, _raw, _pace, _price = self._live_profile(s)
        around = []
        for enemy in s["enemies"]:
            if enemy not in s["keeps"]:
                continue
            crowds = collections.defaultdict(list)
            for owner, kind, at in (s.get("people") or {}).values():
                if owner == enemy and kind in takings.WORKERS:
                    crowds[at[0] // CROWD, at[1] // CROWD].append(at)
            for crowd in sorted(crowds.values(), key=lambda one: (-len(one), one[0]))[:PLACES]:
                x, y = (sum(at[axis] for at in crowd) / len(crowd) for axis in (0, 1))
                for n in range(SIDES):
                    turn = 2 * math.pi * n / SIDES
                    far = max(12.0, live_reach - CROWD / 2)  # so that all of the crowd is in reach
                    around.append(
                        (enemy, (round(x + far * math.cos(turn)), round(y + far * math.sin(turn))))
                    )
        stand = s["ground"]([tile for _enemy, tile in around]) if around else []
        tiles = {(enemy, tile) for (enemy, _), tile in zip(around, stand, strict=True) if tile}
        found = [self._spot(s, enemy, tile) for enemy, tile in sorted(tiles)]
        return [spot for spot in found if spot.prey and not spot.near]

    def _best(self, s, men):
        """The Plan for these riders that brings most for a tick with the ride there, None when nothing does. Whoever is after them comes
        after them there, too: until then they shoot."""
        table, _reach, _raw, live_pace, _price = self._live_profile(s)
        middle = escort.raid.middle_of(men, s["positions"])
        start = s["positions"][middle]
        shooters = [
            (at, table["reach"][s["hostile_kinds"].get(nr)])
            for nr, at in s["hostile"].items()
            if s["hostile_kinds"].get(nr) in table["reach"]
        ]
        best, brings = None, 0.0
        after = [
            (s["hostile"][nr], table["pace"].get(kind, live_pace))
            for nr, kind in self.after.items()
            if nr in s["hostile"]
        ]
        for spot in self.spots:
            if spot.enemy not in s["enemies"] or spot.enemy not in s["keeps"]:
                continue
            spot = self._spot(s, spot.enemy, spot.tile)  # as it is now
            if spot.near or not spot.prey:
                continue
            ride = escort.apart(start, spot.tile) * live_pace
            tiles, _, most = watch.exposed(start, spot.tile, shooters)
            each = (
                spot.fire / spot.hit
                if spot.hit
                else escort.Escort._under_fire({RIDER: 1}, set(table["reach"]), table)
            )
            shoots = sum(spot.prey.values()) / (len(men) * TAKES)
            for at, pace in after:
                shoots = min(shoots, (escort.apart(at, spot.tile) - escort.CLASH) * pace - ride)
            if shoots <= 0:
                continue
            gold = (
                shoots * (len(men) * (TAKES - FALL) - spot.fire) - tiles * live_pace * most * each
            )
            if gold / (shoots + ride) > brings:
                best, brings = spot, gold / (shoots + ride)
        return Plan(best, men) if best else None

    @staticmethod
    def _there_is(spot):
        """The gold there is to take there for a tick, as long as a man has to pay himself back: whom they shoot does not come back, only
        another worker for him (takings.FALLS)."""
        whole = takings.PAYS_BACK
        again = 1 + whole * takings.BRINGS / takings.FALLS
        return (
            sum(gold * (again if gold == takings.FALLS else 1) for gold in spot.prey.values())
            / whole
        )

    @classmethod
    def _brings(cls, spot, number):
        """The gold so many riders bring for a tick there."""
        return (
            min(number * TAKES, cls._there_is(spot))
            - number * FALL
            - (spot.fire if number else 0.0)
        )

    def _wants_upstream(self, have, works):
        """(enemy, how many riders she wants to have, the gold for a tick each of those brings who are missing), None while one more would
        bring more at work (`works`)."""
        best = None
        for spot in self.spots:
            now = max(0.0, self._brings(spot, have))
            # however well those before them did: for more than that there is nobody left to shoot at
            for number in range(have + 1, math.ceil(self._there_is(spot) / TAKES) + 1):
                missing = number - have
                each = self.takings.paid(spot.enemy, (self._brings(spot, number) - now) / missing)
                gain = missing * (each - works)
                if gain > (best[0] if best else 0.0):
                    best = gain, spot.enemy, number, each
        return best[1:] if best else None

    # --- Wave 11A balance-agnostic controller mode ---

    def _decide_wave11(
        self,
        picture: Mapping,
        riders: Collection,
        *,
        rules=None,
        fight: Mapping | None = None,
        takings_book=None,
        home_crisis: bool = False,
        tick: int = 0,
        allowed_enemies: Collection[int] | None = None,
    ) -> tuple[list[tuple], set[int]]:
        now = int(tick) if tick else int(picture.get("tick", 0) or 0)
        if now < self._last_tick:
            self.reset()
        self._last_tick = now

        # 1. Home-defense veto: immediately release all riders to defend the keep
        if home_crisis:
            self.reset()
            return [], set()

        # 2. Extract living riders and prune stale state
        rider_pos = _extract_rider_positions(picture, riders)
        if not rider_pos:
            self.reset()
            return [], set()

        living_ids = set(rider_pos)
        self.assigned &= living_ids
        self.targets = {nr: tgt for nr, tgt in self.targets.items() if nr in living_ids}
        self.last_order_tick = {nr: t for nr, t in self.last_order_tick.items() if nr in living_ids}
        self._last_move_dest = {
            nr: dst for nr, dst in self._last_move_dest.items() if nr in living_ids
        }

        # 3. Resolve active balance (ranges, HP, price, paces, shot cycle, damage snapshot)
        bal = resolve_rider_balance(rules=rules, fight=fight, picture=picture)

        # 4. Collect L0-fair prey & visible non-hidden hostile threats
        enemy_slots = _extract_allowed_enemies(picture, allowed_enemies)
        if not enemy_slots:
            self.reset()
            return [], set()

        prey_by_enemy, shooters, melee_threats = _collect_prey_and_threats(
            picture, enemy_slots, bal, rules=rules
        )
        if not prey_by_enemy:
            self.reset()
            return [], set()

        keeps = picture.get("keeps") or {}
        home_raw = picture.get("home")
        home = (int(home_raw[0]), int(home_raw[1])) if home_raw is not None else None
        raw_blocked = picture.get("blocked") or ()
        blocked = frozenset((int(t[0]), int(t[1])) for t in raw_blocked)
        ground_fn = picture.get("ground")
        n_riders = len(rider_pos)

        centroid = (
            sum(p[0] for p in rider_pos.values()) / n_riders,
            sum(p[1] for p in rider_pos.values()) / n_riders,
        )

        # 5. Select or retain best profitable standoff plan
        best_plan: RiderPlan | None = None
        best_score = 0.0

        # Check current plan continuity first (small hysteresis avoids needless spot flip-flop)
        if self.plan is not None and self.plan.enemy in prey_by_enemy:
            cur_keep_raw = keeps.get(self.plan.enemy)
            cur_keep = (
                (int(cur_keep_raw[0]), int(cur_keep_raw[1])) if cur_keep_raw is not None else None
            )
            cur_eval = _evaluate_spot(
                self.plan.enemy,
                self.plan.spot,
                prey_by_enemy[self.plan.enemy],
                shooters,
                melee_threats,
                n_riders,
                bal,
                takings_book,
                cur_keep,
                blocked,
            )
            if cur_eval is not None:
                net_rate, _eff_gain, in_reach_prey = cur_eval
                ride_ticks = _dist(centroid, self.plan.spot) * bal.rider_pace
                amort = (net_rate * _ENGAGEMENT_WINDOW_TICKS) / (
                    _ENGAGEMENT_WINDOW_TICKS + ride_ticks
                )
                best_score = amort * 1.15
                best_plan = RiderPlan(
                    enemy=self.plan.enemy,
                    spot=self.plan.spot,
                    reach=bal.reach,
                    net_rate=net_rate,
                    prey_ids=tuple(p.unit_id for p in in_reach_prey),
                )

        for enemy in sorted(prey_by_enemy):
            enemy_prey = prey_by_enemy[enemy]
            if not enemy_prey:
                continue
            e_keep_raw = keeps.get(enemy)
            e_keep = (int(e_keep_raw[0]), int(e_keep_raw[1])) if e_keep_raw is not None else None
            cand_tiles = _candidate_spots_for_enemy(enemy_prey, bal, blocked, ground_fn=ground_fn)
            for tile in cand_tiles:
                ev = _evaluate_spot(
                    enemy,
                    tile,
                    enemy_prey,
                    shooters,
                    melee_threats,
                    n_riders,
                    bal,
                    takings_book,
                    e_keep,
                    blocked,
                )
                if ev is None:
                    continue
                net_rate, _eff_gain, in_reach_prey = ev
                ride_ticks = _dist(centroid, tile) * bal.rider_pace
                amort = (net_rate * _ENGAGEMENT_WINDOW_TICKS) / (
                    _ENGAGEMENT_WINDOW_TICKS + ride_ticks
                )
                if amort > best_score:
                    best_score = amort
                    best_plan = RiderPlan(
                        enemy=enemy,
                        spot=tile,
                        reach=bal.reach,
                        net_rate=net_rate,
                        prey_ids=tuple(p.unit_id for p in in_reach_prey),
                    )

        # If no safe profitable standoff spot exists, check if riders need an emergency retreat
        if best_plan is None:
            retreat_orders: list[tuple] = []
            fallback_enemy = (
                self.plan.enemy
                if (self.plan is not None and self.plan.enemy in enemy_slots)
                else min(prey_by_enemy)
            )
            fb_keep_raw = keeps.get(fallback_enemy)
            fb_keep = (
                (int(fb_keep_raw[0]), int(fb_keep_raw[1])) if fb_keep_raw is not None else None
            )
            retreating: dict[tuple[int, int], list[int]] = collections.defaultdict(list)
            for nr in sorted(rider_pos):
                rpos = rider_pos[nr]
                melee_close = any(_dist(rpos, m.pos) <= m.danger_radius for m in melee_threats)
                loss_g, loss_hp, in_rng = _incoming_shooter_threat(rpos, shooters, n_riders, bal)
                if melee_close or in_rng > 0:
                    safe_tile = _pick_retreat_tile(
                        rpos, shooters, melee_threats, home, fb_keep, bal, blocked, ground_fn
                    )
                    if safe_tile != rpos:
                        retreating[safe_tile].append(nr)
                        self.last_order_tick[nr] = now
                        self._last_move_dest[nr] = safe_tile
            if retreating:
                self.plan = None
                self.targets.clear()
                owned_retreat = {nr for grp in retreating.values() for nr in grp}
                self.assigned = set(owned_retreat)
                for dest, unit_ids in sorted(retreating.items()):
                    because = {
                        "place": int(fallback_enemy),
                        "role": "riders",
                        "reason": "riders_retreat",
                        "tick": now,
                        "reach": round(bal.reach, 1),
                    }
                    retreat_orders.append((sorted(unit_ids), "move", dest, because))
                return retreat_orders, set(self.assigned)
            self.reset()
            return [], set()

        self.plan = best_plan
        self.assigned = set(living_ids)

        enemy_slot = best_plan.enemy
        e_keep_raw = keeps.get(enemy_slot)
        e_keep = (int(e_keep_raw[0]), int(e_keep_raw[1])) if e_keep_raw is not None else None
        all_prey_by_id: dict[int, _Prey] = {
            p.unit_id: p for grp in prey_by_enemy.values() for p in grp
        }
        enemy_prey = prey_by_enemy[enemy_slot]

        # Track how many riders currently aim at each prey to spread volleys cleanly.
        # Keep existing targets while still inside actual weapon range (`bal.raw_range`)
        # so a rider mid-shot cycle doesn't abort an arrow just because prey stepped 1 tile
        # past the standoff buffer!
        live_targets: dict[int, int] = {}
        prey_load: collections.Counter[int] = collections.Counter()
        for nr, tgt_id in self.targets.items():
            if nr in rider_pos and tgt_id in all_prey_by_id:
                p = all_prey_by_id[tgt_id]
                if _dist(rider_pos[nr], p.pos) <= bal.raw_range:
                    live_targets[nr] = tgt_id
                    prey_load[tgt_id] += 1
        self.targets = live_targets

        grouped_moves: dict[tuple[str, tuple[int, int]], list[int]] = collections.defaultdict(list)
        grouped_attacks: dict[int, list[int]] = collections.defaultdict(list)

        for nr in sorted(rider_pos):
            rpos = rider_pos[nr]
            last_t = self.last_order_tick.get(nr)

            # A. Local lethal melee or overwhelming shooter threat check
            melee_danger = any(_dist(rpos, m.pos) <= m.danger_radius for m in melee_threats)
            loss_g, loss_hp, in_rng = _incoming_shooter_threat(rpos, shooters, n_riders, bal)
            local_in_reach = [p for p in enemy_prey if _dist(rpos, p.pos) <= bal.reach]
            local_raw_gain = (
                max((p.gold_per_tick for p in local_in_reach), default=0.0)
                if local_in_reach
                else best_plan.net_rate
            )
            local_eff_gain, _ = _enemy_yield_factors(enemy_slot, local_raw_gain, takings_book)
            shooter_overwhelm = in_rng > 0 and (
                loss_g >= local_eff_gain * 0.85 or loss_hp >= bal.rider_hp / 400.0
            )

            if melee_danger or shooter_overwhelm:
                # Emergency kite/retreat overrides shot-cycle persistence (`mil.horse_archer_kite`)
                safe_tile = _pick_retreat_tile(
                    rpos, shooters, melee_threats, home, e_keep, bal, blocked, ground_fn
                )
                if safe_tile != rpos and not (
                    self._last_move_dest.get(nr) == safe_tile
                    and last_t is not None
                    and (now - last_t) < _EMERGENCY_KITE_COOLDOWN
                ):
                    grouped_moves[("riders_kite", safe_tile)].append(nr)
                    self.last_order_tick[nr] = now
                    self._last_move_dest[nr] = safe_tile
                    old_tgt = self.targets.pop(nr, None)
                    if old_tgt is not None and prey_load[old_tgt] > 0:
                        prey_load[old_tgt] -= 1
                continue

            # B. Safely inside active firing reach of prey -> shoot & enforce shot-cycle persistence!
            if (local_in_reach or nr in self.targets) and _keep_safe(rpos, e_keep, bal):
                if nr in self.targets:
                    # Already firing on a living in-range prey -> do NOT spam redundant orders!
                    continue
                # Pick best uncovered / least-overkilled in-reach prey (workers & nearest first)
                chosen = min(
                    local_in_reach,
                    key=lambda p: (
                        prey_load[p.unit_id] // max(1, p.shots_to_kill),
                        0 if p.is_worker else 1,
                        -p.gold_per_tick,
                        _dist(rpos, p.pos),
                        p.unit_id,
                    ),
                )
                self.targets[nr] = chosen.unit_id
                prey_load[chosen.unit_id] += 1
                grouped_attacks[chosen.unit_id].append(nr)
                self.last_order_tick[nr] = now
                self._last_move_dest.pop(nr, None)
                continue

            # C. Outside active reach (or too close to keep) -> ride to safe standoff spot
            dest = best_plan.spot
            if dest == rpos:
                continue
            # Shot-cycle persistence (`mil.horse_archer_kite`): never issue a non-emergency
            # move order mid-shot cycle after a prior order so we never cancel an arrow in flight.
            if last_t is not None and (now - last_t) < _SHOT_RELEASE_TICKS:
                continue
            grouped_moves[("riders_approach", dest)].append(nr)
            self.last_order_tick[nr] = now
            self._last_move_dest[nr] = dest

        orders: list[tuple] = []
        for (reason, dest), unit_ids in sorted(grouped_moves.items()):
            because = {
                "place": int(enemy_slot),
                "role": "riders",
                "reason": reason,
                "tick": now,
                "reach": round(bal.reach, 1),
            }
            orders.append((sorted(unit_ids), "move", dest, because))

        for tgt_id, unit_ids in sorted(grouped_attacks.items()):
            prey_obj = all_prey_by_id.get(tgt_id)
            place_slot = prey_obj.owner if prey_obj is not None else enemy_slot
            because = {
                "place": int(place_slot),
                "role": "riders",
                "reason": "riders_harass",
                "tick": now,
                "reach": round(bal.reach, 1),
            }
            orders.append((sorted(unit_ids), "attack", int(tgt_id), because))

        return orders, set(self.assigned)

    def wants(
        self,
        have_or_picture,
        works: float | None = None,
        *,
        rules=None,
        takings_book=None,
        max_riders: int = 24,
    ):
        """Dual-signature desired Horse Archer count:
        - Upstream `wants(have: int, works: float) -> (enemy, number, each) | None`.
        - Wave 11A `wants(picture: Mapping, *, rules=..., takings_book=..., max_riders=24) -> int`.
        """
        if not isinstance(have_or_picture, collections.abc.Mapping):
            return self._wants_upstream(int(have_or_picture), float(works or 0.0))
        picture = have_or_picture
        cap = int(max_riders)
        if cap <= 0 or not picture or picture.get("blind"):
            return 0

        bal = resolve_rider_balance(rules=rules, picture=picture)
        enemy_slots = _extract_allowed_enemies(picture, None)
        if not enemy_slots:
            return 0

        prey_by_enemy, shooters, melee_threats = _collect_prey_and_threats(
            picture, enemy_slots, bal, rules=rules
        )
        if not prey_by_enemy:
            return 0

        keeps = picture.get("keeps") or {}
        raw_blocked = picture.get("blocked") or ()
        blocked = frozenset((int(t[0]), int(t[1])) for t in raw_blocked)
        ground_fn = picture.get("ground")

        total_wanted = 0
        for enemy in sorted(prey_by_enemy):
            enemy_prey = prey_by_enemy[enemy]
            if not enemy_prey:
                continue
            e_keep_raw = keeps.get(enemy)
            e_keep = (int(e_keep_raw[0]), int(e_keep_raw[1])) if e_keep_raw is not None else None
            cand_tiles = _candidate_spots_for_enemy(enemy_prey, bal, blocked, ground_fn=ground_fn)
            best_net = 0.0
            best_prey_count = 0
            best_prey_value = 0.0
            for tile in cand_tiles:
                ev = _evaluate_spot(
                    enemy,
                    tile,
                    enemy_prey,
                    shooters,
                    melee_threats,
                    n_riders=4,
                    bal=bal,
                    takings_book=takings_book,
                    enemy_keep=e_keep,
                    blocked=blocked,
                )
                if ev is None:
                    continue
                net_rate, _eff_gain, in_reach = ev
                if net_rate > best_net:
                    best_net = net_rate
                    best_prey_count = len(in_reach)
                    best_prey_value = sum(p.value for p in in_reach)

            if best_net <= 0.0 or best_prey_count <= 0:
                continue

            # Balance-agnostic payback sizing: how many riders pay back their active `rider_price`
            # within `_PAYBACK_WINDOW_TICKS` from harvestable prey at this enemy.
            payback_ratio = (best_net * _PAYBACK_WINDOW_TICKS) / max(1.0, bal.rider_price)
            if payback_ratio < 1.0:
                continue
            # Scale desired riders by available prey density and relative cost efficiency
            value_backed = max(1, math.ceil((best_prey_value * 3.0) / max(1.0, bal.rider_price)))
            enemy_want = min(best_prey_count, value_backed)
            total_wanted += enemy_want

        return min(cap, max(0, total_wanted))


if __name__ in sys.modules:
    sys.modules.setdefault("samurai_riders", sys.modules[__name__])
