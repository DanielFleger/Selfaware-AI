"""Balance-agnostic unit capability taxonomy derived from `LiveRuleset` + `ai/catalog/fight.json`.

Computes normalized [0..1] role vectors (`anti_armor`, `anti_swarm`, `ranged_dps`,
`tank_bulk`, `stealth_strike`, `fire_raider`, `siege_breach`, `mobility`,
`logistic_latency`) for every trainable combat unit. Any balance change (gold cost,
weapon buy price, HP, arrow/xbow/melee damage, range, speed) shifts unit rankings
automatically with zero hardcoded unit picks.

100% Python stdlib-only.
"""

from __future__ import annotations

import json
import os
from types import MappingProxyType
from typing import Iterable, Mapping

from ai.corpus.schema import (
    RT_BOW,
    RT_CROSSBOW,
    RT_IRONARMOR,
    RT_LEATHERARMOR,
    RT_MACE,
    RT_PIKE,
    RT_SPEAR,
    RT_SWORD,
    UT_A_ARCHER,
    UT_A_ASSASSIN,
    UT_A_FIRETHROWER,
    UT_A_HARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_SWORDSMAN,
    UT_E_ARCHER,
    UT_E_KNIGHT,
    UT_E_MACE,
    UT_E_MONK,
    UT_E_PIKE,
    UT_E_SPEAR,
    UT_E_SWORD,
    UT_E_XBOW,
    UT_TUNNELER,
    VANILLA,
    LiveRuleset,
    UnitRoleVector,
)

# Trainable combat units evaluated by the taxonomy
TRAINABLE_COMBAT_UNITS: tuple[int, ...] = (
    UT_E_ARCHER,
    UT_E_XBOW,
    UT_E_SPEAR,
    UT_E_PIKE,
    UT_E_MACE,
    UT_E_SWORD,
    UT_E_KNIGHT,
    UT_E_MONK,
    UT_TUNNELER,
    UT_A_ARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_ASSASSIN,
    UT_A_HARCHER,
    UT_A_SWORDSMAN,
    UT_A_FIRETHROWER,
)

# Equipment required per European barracks recruit (SHC 1.41 engine rules)
UNIT_EQUIPMENT: Mapping[int, tuple[int, ...]] = MappingProxyType(
    {
        UT_E_ARCHER: (RT_BOW,),
        UT_E_XBOW: (RT_CROSSBOW, RT_LEATHERARMOR),
        UT_E_SPEAR: (RT_SPEAR,),
        UT_E_PIKE: (RT_PIKE, RT_IRONARMOR),
        UT_E_MACE: (RT_MACE, RT_LEATHERARMOR),
        UT_E_SWORD: (RT_SWORD, RT_IRONARMOR),
        UT_E_KNIGHT: (RT_SWORD, RT_IRONARMOR),  # + horse from stables
    }
)

# Vanilla base xbow bolt damage taken per unit (OpenSHC DAT_BOLT_DAMAGE / shc-lexicon)
DEFAULT_XBOW_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        UT_E_ARCHER: 10000,
        UT_E_XBOW: 10000,
        UT_E_SPEAR: 10000,
        UT_E_PIKE: 5000,
        UT_E_MACE: 10000,
        UT_E_SWORD: 4500,
        UT_E_KNIGHT: 4500,
        UT_E_MONK: 10000,
        UT_TUNNELER: 10000,
        UT_A_ARCHER: 10000,
        UT_A_SLAVE: 10000,
        UT_A_SLINGER: 10000,
        UT_A_ASSASSIN: 10000,
        UT_A_HARCHER: 10000,
        UT_A_SWORDSMAN: 4500,
        UT_A_FIRETHROWER: 10000,
    }
)

# Vanilla building damage per swing (rebalancer-1.1.9 / OpenSHC)
DEFAULT_BUILDING_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        UT_E_ARCHER: 4,
        UT_E_XBOW: 2,
        UT_E_SPEAR: 8,
        UT_E_PIKE: 20,
        UT_E_MACE: 35,
        UT_E_SWORD: 70,
        UT_E_KNIGHT: 70,
        UT_E_MONK: 20,
        UT_TUNNELER: 20,
        UT_A_ARCHER: 4,
        UT_A_SLAVE: 8,
        UT_A_SLINGER: 4,
        UT_A_ASSASSIN: 70,
        UT_A_HARCHER: 4,
        UT_A_SWORDSMAN: 70,
        UT_A_FIRETHROWER: 4,
    }
)

# Base ranged fire cadence factor (relative shots per minute from volley.py HARDER / SHC)
RANGED_CADENCE: Mapping[int, float] = MappingProxyType(
    {
        UT_E_ARCHER: 1.0,
        UT_E_XBOW: 0.72,
        UT_A_ARCHER: 1.05,
        UT_A_SLINGER: 0.85,
        UT_A_HARCHER: 0.95,
        UT_A_FIRETHROWER: 1.45,
    }
)

HEAVY_TARGETS: tuple[int, ...] = (UT_E_SWORD, UT_E_KNIGHT, UT_A_SWORDSMAN, UT_E_PIKE)
SWARM_TARGETS: tuple[int, ...] = (UT_A_SLAVE, UT_A_SLINGER, UT_E_ARCHER)

# Supply chain latency by unit class (0 = instant mercenary/monk; 1 = sword + armor + stables)
BASE_LOGISTIC_LATENCY: Mapping[int, float] = MappingProxyType(
    {
        UT_A_ARCHER: 0.05,
        UT_A_SLAVE: 0.00,
        UT_A_SLINGER: 0.02,
        UT_A_ASSASSIN: 0.05,
        UT_A_HARCHER: 0.05,
        UT_A_SWORDSMAN: 0.05,
        UT_A_FIRETHROWER: 0.08,
        UT_E_MONK: 0.20,  # requires Cathedral
        UT_TUNNELER: 0.25,  # requires Tunnelers Guild
        UT_E_SPEAR: 0.40,
        UT_E_ARCHER: 0.45,
        UT_E_MACE: 0.65,
        UT_E_XBOW: 0.70,
        UT_E_PIKE: 0.75,
        UT_E_SWORD: 0.85,
        UT_E_KNIGHT: 1.00,
    }
)

ROLE_FIELDS: tuple[str, ...] = (
    "anti_armor",
    "anti_swarm",
    "ranged_dps",
    "tank_bulk",
    "stealth_strike",
    "fire_raider",
    "siege_breach",
    "mobility",
    "logistic_latency",
)

_FIGHT_JSON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "catalog", "fight.json"
)
_FIGHT_RAW_CACHE: dict[str, dict] = {}


def _load_fight_raw(path: str | None = None) -> dict:
    resolved = os.path.abspath(path or _FIGHT_JSON_PATH)
    cached = _FIGHT_RAW_CACHE.get(resolved)
    if cached is not None:
        return cached
    with open(resolved, encoding="utf-8") as handle:
        data = json.load(handle)
    _FIGHT_RAW_CACHE[resolved] = data
    return data


def _normalize(raw: Mapping[int, float], floor: float = 0.0) -> dict[int, float]:
    peak = max(max(raw.values(), default=0.0), floor)
    if peak <= 0.0:
        return {k: 0.0 for k in raw}
    return {k: max(0.0, min(1.0, v / peak)) for k, v in raw.items()}


class UnitTaxonomy:
    """Computes normalized capability vectors directly from `LiveRuleset` + `fight.json`."""

    def __init__(
        self,
        rules: LiveRuleset = VANILLA,
        fight_table: Mapping | None = None,
        weapon_price_mode: str = "buy",
    ) -> None:
        self.rules = rules
        self.weapon_price_mode = weapon_price_mode
        raw = _load_fight_raw() if fight_table is None else fight_table
        self._vectors: Mapping[int, UnitRoleVector] = self._build_vectors(raw)

    def _effective_cost(self, uid: int) -> float:
        gold = float(self.rules.unit_gold_cost.get(uid, 50))
        equip_cost = 0.0
        for ware in UNIT_EQUIPMENT.get(uid, ()):
            if self.weapon_price_mode == "sell":
                equip_cost += self.rules.sell_unit_price(ware)
            else:
                equip_cost += self.rules.buy_unit_price(ware)
        if uid == UT_E_KNIGHT:
            # Stables amortizes 1/4 of building cost per horse
            stables_gold = self.rules.building_cost(35)[4]
            equip_cost += stables_gold / 16.0
        return max(1.0, gold + equip_cost)

    def _build_vectors(self, fight: Mapping) -> Mapping[int, UnitRoleVector]:
        names = {int(k): str(v) for k, v in (fight.get("names") or {}).items()}
        names.setdefault(UT_TUNNELER, "UT_TUNNELER")
        base_hp = {int(k): int(v) for k, v in (fight.get("health") or {}).items()}
        for k, eng in (fight.get("engines") or {}).items():
            base_hp.setdefault(int(k), int(eng["health"]))
        base_arrow = {int(k): int(v) for k, v in (fight.get("arrow") or {}).items()}
        base_reach = {int(k): int(v) for k, v in (fight.get("reach") or {}).items()}
        base_pace = {int(k): int(v) for k, v in (fight.get("pace") or {}).items()}
        base_melee = {
            int(k): {int(d): int(v) for d, v in row.items()}
            for k, row in (fight.get("melee") or {}).items()
        }
        if UT_TUNNELER not in base_melee and "5" in (fight.get("engines") or {}):
            base_melee[UT_TUNNELER] = {
                int(d): int(v) for d, v in fight["engines"]["5"]["takes"].items()
            }

        def hp_of(uid: int) -> float:
            return float(self.rules.unit_health.get(uid, base_hp.get(uid, 10000)))

        def arrow_dmg_on(uid: int) -> float:
            return float(self.rules.unit_arrow_damage.get(uid, base_arrow.get(uid, 2000)))

        def xbow_dmg_on(uid: int) -> float:
            return float(
                self.rules.unit_xbow_damage.get(uid, DEFAULT_XBOW_DAMAGE.get(uid, 8000))
            )

        def stone_dmg_on(uid: int) -> float:
            return float(self.rules.unit_stone_damage.get(uid, 2000))

        def range_of(uid: int) -> float:
            return float(self.rules.unit_range.get(uid, base_reach.get(uid, 0)))

        def melee_dmg(att: int, defender: int) -> float:
            over_row = self.rules.unit_melee_vs.get(att)
            if over_row is not None and defender in over_row:
                return float(over_row[defender])
            if att in self.rules.unit_base_melee:
                return float(self.rules.unit_base_melee[att])
            return float(base_melee.get(att, {}).get(defender, 15))

        def speed_of(uid: int) -> float:
            if uid in self.rules.unit_speed_level:
                # SHC speedLevel: 1 = fastest, 4 = slowest
                return 1.0 / max(1.0, float(self.rules.unit_speed_level[uid]))
            pace = float(base_pace.get(uid, 20))
            return 16.0 / max(8.0, pace)

        def ranged_damage_vs(att: int, target: int) -> float:
            if att not in RANGED_CADENCE:
                return 0.0
            cadence = RANGED_CADENCE[att]
            if att == UT_E_XBOW:
                return xbow_dmg_on(target) * cadence
            if att == UT_A_SLINGER:
                return stone_dmg_on(target) * cadence
            if att == UT_A_FIRETHROWER:
                # Splash fire deals high armor-ignoring damage
                return 6000.0 * cadence
            return arrow_dmg_on(target) * cadence

        costs = {uid: self._effective_cost(uid) for uid in TRAINABLE_COMBAT_UNITS}
        raw_anti_armor: dict[int, float] = {}
        raw_anti_swarm: dict[int, float] = {}
        raw_ranged: dict[int, float] = {}
        raw_tank: dict[int, float] = {}
        raw_stealth: dict[int, float] = {}
        raw_fire: dict[int, float] = {}
        raw_siege: dict[int, float] = {}
        raw_mob: dict[int, float] = {}

        for uid in TRAINABLE_COMBAT_UNITS:
            cost = costs[uid]
            hp = hp_of(uid)
            rng = range_of(uid)

            # Anti-armor: kills-per-second vs heavy targets divided by cost
            aa_ranged = (
                sum(ranged_damage_vs(uid, t) / hp_of(t) for t in HEAVY_TARGETS)
                / len(HEAVY_TARGETS)
                * (1.0 + rng / 40.0)
            )
            aa_melee = (
                sum((melee_dmg(uid, t) * 40.0) / hp_of(t) for t in HEAVY_TARGETS)
                / len(HEAVY_TARGETS)
                * (hp / 15000.0) ** 0.35
            )
            raw_anti_armor[uid] = max(aa_ranged, aa_melee) / cost

            # Anti-swarm: throughput against light massed targets divided by cost
            as_ranged = (
                sum(ranged_damage_vs(uid, t) / hp_of(t) for t in SWARM_TARGETS)
                / len(SWARM_TARGETS)
                * (1.0 + rng / 50.0)
            )
            as_melee = (
                sum((melee_dmg(uid, t) * 40.0) / hp_of(t) for t in SWARM_TARGETS)
                / len(SWARM_TARGETS)
            )
            raw_anti_swarm[uid] = max(as_ranged, as_melee) / cost

            # Ranged DPS: range-weighted projectile efficiency per cost
            if rng > 0 and uid in RANGED_CADENCE:
                avg_hit = (
                    sum(ranged_damage_vs(uid, t) for t in (*HEAVY_TARGETS, *SWARM_TARGETS))
                    / (len(HEAVY_TARGETS) + len(SWARM_TARGETS))
                )
                raw_ranged[uid] = (avg_hit * (rng ** 0.5)) / cost
            else:
                raw_ranged[uid] = 0.0

            # Tank bulk: harmonic survivability vs arrows, xbows, and melee per cost
            shots_arrow = hp / max(50.0, arrow_dmg_on(uid))
            shots_xbow = hp / max(200.0, xbow_dmg_on(uid))
            melee_hits = hp / max(20.0, melee_dmg(UT_E_SWORD, uid) * 10.0)
            raw_tank[uid] = ((shots_arrow * 0.4 + shots_xbow * 0.35 + melee_hits * 0.25)) / cost

            # Stealth strike: scales directly with assassin burst/HP and inversely with cost
            if uid == UT_A_ASSASSIN:
                lord_dps = melee_dmg(uid, UT_E_SWORD) + melee_dmg(uid, UT_A_ARCHER)
                raw_stealth[uid] = (lord_dps * (hp / 10000.0) * speed_of(uid)) / cost
            elif uid in (UT_E_MACE, UT_TUNNELER):
                raw_stealth[uid] = 0.15 * (melee_dmg(uid, UT_E_ARCHER) * speed_of(uid)) / cost
            else:
                raw_stealth[uid] = 0.0

            # Fire raider: torch ignition & building burn capability per cost
            if uid == UT_A_SLAVE:
                raw_fire[uid] = (2.5 * speed_of(uid) * (hp / 6000.0) ** 0.3) / cost
            elif uid == UT_A_FIRETHROWER:
                raw_fire[uid] = (3.5 * (rng / 11.0) * speed_of(uid)) / cost
            else:
                raw_fire[uid] = 0.0

            # Siege breach: building/fortification damage per cost
            bldg_dmg = float(
                self.rules.unit_building_damage.get(uid, DEFAULT_BUILDING_DAMAGE.get(uid, 5))
            )
            raw_siege[uid] = (bldg_dmg * (hp / 10000.0) ** 0.3) / cost

            # Mobility
            raw_mob[uid] = speed_of(uid)

        # Scale-invariant reference floors for specialty axes (prevents a sole stealth/fire
        # unit from staying pinned at 1.0 when a balance mod makes it wildly overpriced).
        sorted_costs = sorted(costs.values())
        median_cost = sorted_costs[len(sorted_costs) // 2] if sorted_costs else 60.0
        stealth_floor = 250.0 / max(1.0, median_cost)
        fire_floor = 2.5 / max(1.0, median_cost)

        n_aa = _normalize(raw_anti_armor)
        n_as = _normalize(raw_anti_swarm)
        n_rng = _normalize(raw_ranged)
        n_tank = _normalize(raw_tank)
        n_stealth = _normalize(raw_stealth, floor=stealth_floor)
        n_fire = _normalize(raw_fire, floor=fire_floor)
        n_siege = _normalize(raw_siege)
        n_mob = _normalize(raw_mob)

        vectors: dict[int, UnitRoleVector] = {}
        for uid in TRAINABLE_COMBAT_UNITS:
            vectors[uid] = UnitRoleVector(
                unit_type=uid,
                name=names.get(uid, f"UT_{uid}"),
                gold_cost=int(self.rules.unit_gold_cost.get(uid, 50)),
                effective_cost=round(costs[uid], 2),
                anti_armor=round(n_aa[uid], 4),
                anti_swarm=round(n_as[uid], 4),
                ranged_dps=round(n_rng[uid], 4),
                tank_bulk=round(n_tank[uid], 4),
                stealth_strike=round(n_stealth[uid], 4),
                fire_raider=round(n_fire[uid], 4),
                siege_breach=round(n_siege[uid], 4),
                mobility=round(n_mob[uid], 4),
                logistic_latency=round(BASE_LOGISTIC_LATENCY.get(uid, 0.5), 4),
            )
        return MappingProxyType(vectors)

    def vector(self, unit_type: int) -> UnitRoleVector:
        return self._vectors[unit_type]

    def all_vectors(self) -> Mapping[int, UnitRoleVector]:
        return self._vectors

    def rank_for_role(
        self,
        role: str,
        *,
        include_units: Iterable[int] | None = None,
        latency_penalty: float = 0.0,
    ) -> list[tuple[int, float]]:
        """Rank units descending by a single capability axis (optionally penalizing latency)."""
        if role not in ROLE_FIELDS:
            raise ValueError(f"Unknown role {role!r}; expected one of {ROLE_FIELDS}")
        pool = TRAINABLE_COMBAT_UNITS if include_units is None else tuple(include_units)
        scored = []
        for uid in pool:
            if uid not in self._vectors:
                continue
            vec = self._vectors[uid]
            score = getattr(vec, role) - latency_penalty * vec.logistic_latency
            scored.append((uid, round(score, 6)))
        return sorted(scored, key=lambda item: (-item[1], self._vectors[item[0]].effective_cost, item[0]))

    def rank_weighted(
        self,
        weights: Mapping[str, float],
        *,
        include_units: Iterable[int] | None = None,
    ) -> list[tuple[int, float]]:
        """Rank units descending by arbitrary linear weights over `UnitRoleVector` fields.

        Positive weights reward capability; negative weights (e.g. `logistic_latency: -0.2`)
        penalize that axis.
        """
        for key in weights:
            if key not in ROLE_FIELDS:
                raise ValueError(f"Unknown role weight {key!r}")
        pool = TRAINABLE_COMBAT_UNITS if include_units is None else tuple(include_units)
        scored = []
        for uid in pool:
            if uid not in self._vectors:
                continue
            vec = self._vectors[uid]
            score = sum(getattr(vec, k) * w for k, w in weights.items())
            scored.append((uid, round(score, 6)))
        return sorted(scored, key=lambda item: (-item[1], self._vectors[item[0]].effective_cost, item[0]))

    def top_pick(
        self,
        role_or_weights: str | Mapping[str, float],
        *,
        include_units: Iterable[int] | None = None,
        latency_penalty: float = 0.0,
    ) -> int:
        """Return the highest-ranked unit type ID for a role or weighted profile."""
        if isinstance(role_or_weights, str):
            ranked = self.rank_for_role(
                role_or_weights, include_units=include_units, latency_penalty=latency_penalty
            )
        else:
            ranked = self.rank_weighted(role_or_weights, include_units=include_units)
        if not ranked:
            raise ValueError("No eligible units to rank")
        return ranked[0][0]
