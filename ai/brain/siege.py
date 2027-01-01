"""Full Siege Pipeline, Balance-Agnostic Euro Barracks Gate & Workshop Switching Controller.

Grounded directly in OpenSHC (SHC 1.41 C++):
- Tower Ballistas (`GCT_SIEGE_TENT = 42`, `ClickPlaceSiegeTent.cpp:28-134`, range 85):
  Anti-siege priority using exact `ET_BALLISTA` damage from
  `processEntityDamageToUnit.cpp:280-317` (`20,000` vs Battering Rams & Siege Towers,
  `4,000` vs Trebuchets, `2,500` vs Catapults, `2,000` vs Ballistas/Mangonels).
- Catapult / Trebuchet boulder reload (`GCT_UNKNOWN_86 = 86`):
  `MenuItemActionHandler_General_ToolbarButtonPressed.cpp:348-373`,
  `CommandSelectionReplenishAmmo.cpp:15-50`,
  `TryAcquireAmmunitionOrPlanToBuyStone.cpp:14-27`: requires `>= 10` stone for `+20` boulders.
- Battering Rams (`UT_S_BATTERINGRAM = 59`) & Portable Shields (`UT_S_SHIELD = 60`,
  hitbox height 90 in `processEntityDamageToUnit.cpp:150`) screening siege & ranged pushes.
- European Barracks F2 Fairness Gate (`FAIRNESS.md` F2, `euroRecruit.cpp:27-140`,
  `IsEuroUnitRecruitableUnk.cpp:17-58`): requires `BT_BARRACKS`, `BT_ARMORY`, weapon & armor
  stock, gold (balance-agnostic), idle peasant, and `BT_STABLES` + horse for Knights.
- Workshop weapon-switching controller (`GCT_UNKNOWN_33 = 33`,
  `MenuItemActionHandler_BuildingAndStatusMenu_WorkshopWeaponSelection.cpp:19-56`,
  `SetBuildingProductionType.cpp:9-14`).
"""

from __future__ import annotations

import dataclasses
import importlib.util
import math
import os
import sys
from types import MappingProxyType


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


_LOADER = _load_loader()
facts = _LOADER.load_facts()
fortress = _LOADER.beside(__file__, "fortress")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BALLISTA_RANGE = facts.ENGINES[facts.BALLISTA]["reach"]  # 85 tiles
BALLISTA_MOUNT_TOWERS = (
    facts.TOWER_DEFENSE_TYPE,
    facts.TOWER_SQUARE_TYPE,
    facts.TOWER_ROUND_TYPE,
)
DEFAULT_SIEGE_COSTS = {
    facts.BALLISTA: 50,
    facts.MANGONEL: 50,
    facts.CATAPULT: 150,
    facts.TREBUCHET: 150,
    facts.BATTERING_RAM: 150,
    facts.SIEGE_TOWER: 150,
    facts.PORTABLE_SHIELD: 5,
    facts.FIRE_BALLISTA: 150,
}
# OpenSHC `UnitsState::getRemainingRequiredEngineers` (`0x005334A0`, lines 15-50):
# exact engineer crew count required to man each siege engine type.
ENGINE_CREW_REQUIRED = MappingProxyType(
    {
        facts.CATAPULT: 2,
        facts.TREBUCHET: 3,
        facts.SIEGE_TOWER: 4,
        facts.BATTERING_RAM: 4,
        facts.PORTABLE_SHIELD: 1,
        facts.FIRE_BALLISTA: 2,
        facts.BALLISTA: 2,
        facts.MANGONEL: 2,
    }
)
ENGINEER_CREW = dict(ENGINE_CREW_REQUIRED)
DEFAULT_INITIAL_BOULDERS = 20  # OpenSHC spawnUnit.cpp:77-89 (Vanilla 1.41)
HALF_AMMO_BOULDERS = 10  # Ascension / rebalancer `siege_half_ammo=True`


def default_boulders_for_rules(rules=None, *, siege_half_ammo: bool | None = None) -> int:
    """Return default initial/reload stone boulders (`10` under `siege_half_ammo`, else `20`)."""
    half = (
        bool(siege_half_ammo)
        if siege_half_ammo is not None
        else bool(getattr(rules, "siege_half_ammo", False))
    )
    return HALF_AMMO_BOULDERS if half else DEFAULT_INITIAL_BOULDERS


# Switchable weapon workshops -> pair of 1-based ResourceType IDs
WORKSHOP_PAIR = {
    facts.FLETCHER_TYPE: (facts.WARE_RT["BOWS"], facts.WARE_RT["CROSSBOWS"]),
    facts.POLETURNER_TYPE: (facts.WARE_RT["SPEARS"], facts.WARE_RT["PIKES"]),
    facts.BLACKSMITH_TYPE: (facts.WARE_RT["MACES"], facts.WARE_RT["SWORDS"]),
}
# Companion armor resource for weapons whose European units require armor
WEAPON_ARMOR_LINK = {
    facts.WARE_RT["CROSSBOWS"]: facts.WARE_RT["LEATHER_ARMOR"],
    facts.WARE_RT["MACES"]: facts.WARE_RT["LEATHER_ARMOR"],
    facts.WARE_RT["PIKES"]: facts.WARE_RT["IRON_ARMOR"],
    facts.WARE_RT["SWORDS"]: facts.WARE_RT["IRON_ARMOR"],
}
ANTI_SIEGE_PRIORITY_TYPES = frozenset(
    {
        facts.BATTERING_RAM,
        facts.SIEGE_TOWER,
        facts.TREBUCHET,
        facts.CATAPULT,
        facts.FIRE_BALLISTA,
        facts.BALLISTA,
        facts.MANGONEL,
    }
)


def _dist(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ---------------------------------------------------------------------------
# 1. Tower Ballistas & Anti-Siege Target Priority (`GCT_SIEGE_TENT = 42`)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class TowerBallistaOrder:
    """Order to mount a Tower Ballista (`UT_S_BALLISTA = 61`) via `GCT_SIEGE_TENT = 42`."""

    tower_id: int
    tile: tuple[int, int]
    height: int
    unit_type: int = facts.BALLISTA
    command_code: int = facts.GCT_SIEGE_TENT
    gold_cost: int = 50


def plan_tower_ballistas(
    towers: list[dict],
    gold: int,
    threat_origin: tuple[int, int],
    ballista_cost: int = DEFAULT_SIEGE_COSTS[facts.BALLISTA],
    max_new: int = 4,
) -> list[TowerBallistaOrder]:
    """Select attached, unoccupied Square/Round/Defense towers to mount Tower Ballistas."""
    if gold < ballista_cost or max_new <= 0:
        return []
    eligible = [
        t
        for t in towers
        if t.get("attached") is True
        and t.get("engine_type", 0) == 0
        and t.get("type", facts.TOWER_SQUARE_TYPE) in BALLISTA_MOUNT_TOWERS
    ]
    eligible.sort(
        key=lambda t: (
            fortress.chessboard(tuple(t["tile"]), threat_origin),
            -facts.STRUCTURE_HEIGHT.get(t.get("type", facts.TOWER_SQUARE_TYPE), 180),
            t.get("id", 0),
        )
    )
    orders: list[TowerBallistaOrder] = []
    remaining_gold = gold
    for tower in eligible:
        if len(orders) >= max_new or remaining_gold < ballista_cost:
            break
        # ClickPlaceSiegeTent.cpp / placeTower.cpp expect ground terrain height (e.g. 8), not
        # structure height (192); recomputeUnitStandingHeight sets buildingHeight automatically.
        # OpenSHC placeTower.cpp:36-44 marks NW parapet corner (0, 0) as L_BUILDING
        # (PathConnectionLayer == 0), causing updateUnits to auto-despawn any unit there after
        # 1,000 ticks (state 110 US_DISAPPEAR); always place on an interior walkable roof tile!
        base_h = int(tower.get("terrain_height", tower.get("height", 8)))
        tower_type = int(tower.get("type", facts.TOWER_SQUARE_TYPE))
        if tower.get("mount_tile") is not None:
            raw_mount = tower["mount_tile"]
            mount_tile = (int(raw_mount[0]), int(raw_mount[1]))
        else:
            mount_tile = fortress.walkable_roof_tile(tuple(tower["tile"]), tower_type)
        orders.append(
            TowerBallistaOrder(
                tower_id=int(tower["id"]),
                tile=mount_tile,
                height=base_h,
                unit_type=facts.BALLISTA,
                command_code=facts.GCT_SIEGE_TENT,
                gold_cost=ballista_cost,
            )
        )
        remaining_gold -= ballista_cost
    return orders


@dataclasses.dataclass(frozen=True)
class BallistaTargetScore:
    """Scored enemy target for a Tower Ballista."""

    unit_id: int
    unit_type: int
    score: float
    bolt_damage: int
    shots_to_kill: int
    distance: float


def rank_ballista_targets(
    ballista_tile: tuple[int, int],
    enemies: list[dict],
    own_keep: tuple[int, int],
    max_range: float = BALLISTA_RANGE,
) -> list[BallistaTargetScore]:
    """Rank enemy targets in range for Tower Ballistas (anti-siege priority!).

    Uses exact OpenSHC `ET_BALLISTA` damage (`processEntityDamageToUnit.cpp:280-317`):
    rams (20k), siege towers (20k), trebuchets (4k), catapults (2.5k) heavily outrank
    infantry, lords (50 dmg), and shields (500 dmg).
    """
    ranked: list[BallistaTargetScore] = []
    for unit in enemies:
        pos = (int(unit["x"]), int(unit["y"]))
        d = _dist(ballista_tile, pos)
        if d > max_range:
            continue
        utype = int(unit["type"])
        hp = int(unit.get("hp", facts.HEALTH.get(utype, 10000)))
        if hp <= 0:
            continue
        dmg = facts.BALLISTA_DAMAGE.get(utype, facts.BALLISTA_DEFAULT_DAMAGE)
        shots = max(1, math.ceil(hp / max(1, dmg)))
        keep_dist = max(1.0, _dist(pos, own_keep))
        proximity_mult = 1.0 + 40.0 / keep_dist

        if utype in (facts.BATTERING_RAM, facts.SIEGE_TOWER):
            class_weight = 12.0
        elif utype in (facts.TREBUCHET, facts.CATAPULT):
            class_weight = 10.0
        elif utype in (facts.FIRE_BALLISTA, facts.BALLISTA, facts.MANGONEL):
            class_weight = 7.5
        elif utype == facts.PORTABLE_SHIELD:
            class_weight = 0.25  # 500 dmg vs 10k HP = 20 shots: waste of bolts
        elif utype == facts.LORD:
            class_weight = 0.05  # 50 dmg vs 150k HP = 3000 shots: never focus lord!
        else:
            class_weight = 1.0

        # Favor faster kills (wounded siege engines die in 1-2 bolts) and high damage efficiency
        score = class_weight * (dmg / 1000.0) * proximity_mult / math.sqrt(shots)
        ranked.append(
            BallistaTargetScore(
                unit_id=int(unit["nr"]),
                unit_type=utype,
                score=score,
                bolt_damage=dmg,
                shots_to_kill=shots,
                distance=d,
            )
        )
    ranked.sort(key=lambda item: (-item.score, item.distance, item.unit_id))
    return ranked


def prioritize_ballista_target(
    ballista_tile: tuple[int, int],
    enemies: list[dict],
    own_keep: tuple[int, int],
    max_range: float = BALLISTA_RANGE,
) -> BallistaTargetScore | None:
    """Return the highest-priority target for a Tower Ballista, or None if none in range."""
    ranked = rank_ballista_targets(ballista_tile, enemies, own_keep, max_range=max_range)
    return ranked[0] if ranked else None


# ---------------------------------------------------------------------------
# 2. Catapult & Trebuchet Boulder-Reload Tracking (`GCT_UNKNOWN_86 = 86`)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class SiegeReloadOrder:
    """Mandatory stone-reload order (`GCT_UNKNOWN_86 = 86`, 10 stone -> +20 boulders)."""

    target_id: int
    by_tribe: bool = False
    command_code: int = facts.GCT_RELOAD_SIEGE
    stone_cost: int = facts.SIEGE_RELOAD_STONE
    boulders_added: int = facts.SIEGE_RELOAD_BOULDERS


def plan_siege_reloads(
    engines: list[dict],
    stone_stock: int,
    reload_threshold: int = 4,
    prefer_tribe_mode: bool = False,
    boulders_added: int | None = None,
    *,
    rules=None,
    siege_half_ammo: bool | None = None,
) -> list[SiegeReloadOrder]:
    """Queue boulder reloads (`GCT_UNKNOWN_86 = 86`) for low-ammo Catapults & Trebuchets.

    Enforces OpenSHC `TryAcquireAmmunitionOrPlanToBuyStone.cpp:14-27`:
    - Refuses any reload when available stone < 10.
    - Reserves 10 stone per queued engine so multiple engines never double-spend stone.
    - Prioritizes completely empty engines (0 boulders) first.
    - Respects `rules.siege_half_ammo` (`10` vs `20` boulders) when `boulders_added` is omitted.
    """
    if stone_stock < facts.SIEGE_RELOAD_STONE:
        return []

    needing = [
        e
        for e in engines
        if int(e["type"]) in facts.SIEGE_RELOADABLE
        and int(e.get("stone_ammo", 0)) <= reload_threshold
    ]
    needing.sort(key=lambda e: (int(e.get("stone_ammo", 0)), int(e["nr"])))

    orders: list[SiegeReloadOrder] = []
    remaining_stone = int(stone_stock)
    seen_tribes: set[int] = set()
    refill_boulders = max(
        1,
        int(
            default_boulders_for_rules(rules, siege_half_ammo=siege_half_ammo)
            if boulders_added is None
            else boulders_added
        ),
    )

    for engine in needing:
        if remaining_stone < facts.SIEGE_RELOAD_STONE:
            break
        tribe_id = int(engine.get("tribe", 0))
        if prefer_tribe_mode and tribe_id > 0:
            if tribe_id in seen_tribes:
                continue
            seen_tribes.add(tribe_id)
            orders.append(
                SiegeReloadOrder(target_id=tribe_id, by_tribe=True, boulders_added=refill_boulders)
            )
        else:
            orders.append(
                SiegeReloadOrder(
                    target_id=int(engine["nr"]), by_tribe=False, boulders_added=refill_boulders
                )
            )
        remaining_stone -= facts.SIEGE_RELOAD_STONE
    return orders


class SiegeAmmoTracker:
    """Stateful tracker for own Catapult/Trebuchet stone ammunition and reload queueing.

    Handles:
    - Unconditional ammo sync (`sync(engines, tick=...)`), clearing pending reservations as
      soon as observed ammo increases (works for Vanilla `+20` and Ascension `+10`).
    - Stale reservation expiry (`reload_timeout_ticks`, default `400` ticks) so an
      unacknowledged or dropped reload order never deadlocks an engine at `0` ammo forever.
    - Unit slot UID & type reuse detection (`engine_uids`, `engine_types`) so a recycled
      slot resets its `ammo`, `pending_reloads`, and `pending_since` cleanly.
    """

    def __init__(
        self,
        reload_threshold: int = 4,
        reload_timeout_ticks: int = 400,
        *,
        rules=None,
        siege_half_ammo: bool | None = None,
    ) -> None:
        self.reload_threshold = reload_threshold
        self.reload_timeout_ticks: int = max(1, int(reload_timeout_ticks))
        self.rules = rules
        self.siege_half_ammo: bool | None = (
            None if siege_half_ammo is None else bool(siege_half_ammo)
        )
        self.ammo: dict[int, int] = {}
        self.engine_types: dict[int, int] = {}
        self.engine_uids: dict[int, int | None] = {}
        self.pending_reloads: dict[int, int] = {}  # unit_id -> ammo level when reload was queued
        self.pending_since: dict[int, int] = {}  # unit_id -> dispatch tick of pending reload

    def _default_boulders(self, *, rules=None, siege_half_ammo: bool | None = None) -> int:
        eff_half = self.siege_half_ammo if siege_half_ammo is None else bool(siege_half_ammo)
        eff_rules = self.rules if rules is None else rules
        return default_boulders_for_rules(eff_rules, siege_half_ammo=eff_half)

    @property
    def pending_stone_reserved(self) -> int:
        """Total stone committed to in-flight reload commands not yet observed by `sync()`."""
        return len(self.pending_reloads) * facts.SIEGE_RELOAD_STONE

    def sync(
        self,
        engines: list[dict],
        *,
        tick: int | None = None,
        rules=None,
        siege_half_ammo: bool | None = None,
    ) -> None:
        """Update tracked engine IDs, sync observed `stone_ammo`, reset reused slots, and expire stale reloads."""
        if rules is not None:
            self.rules = rules
        if siege_half_ammo is not None:
            self.siege_half_ammo = bool(siege_half_ammo)
        default_stones = self._default_boulders(rules=rules, siege_half_ammo=siege_half_ammo)
        live: set[int] = set()
        now_tick = int(tick) if tick is not None else None
        for eng in engines:
            utype = int(eng["type"])
            if utype not in facts.SIEGE_RELOADABLE:
                continue
            uid = int(eng["nr"])
            raw_entity_uid = eng.get("uid")
            entity_uid = int(raw_entity_uid) if raw_entity_uid is not None else None
            live.add(uid)

            # Reset slot state immediately on UID or type reuse (e.g. recycled slot from dead engine/unit)
            if uid in self.engine_types:
                prev_type = self.engine_types[uid]
                prev_entity_uid = self.engine_uids.get(uid)
                uid_reused = (
                    prev_entity_uid is not None
                    and entity_uid is not None
                    and prev_entity_uid != entity_uid
                )
                if prev_type != utype or uid_reused:
                    self.ammo.pop(uid, None)
                    self.pending_reloads.pop(uid, None)
                    self.pending_since.pop(uid, None)

            self.engine_types[uid] = utype
            self.engine_uids[uid] = entity_uid

            if "stone_ammo" in eng and eng["stone_ammo"] is not None:
                obs = max(0, int(eng["stone_ammo"]))
                self.ammo[uid] = obs
                if uid in self.pending_reloads and obs > self.pending_reloads[uid]:
                    del self.pending_reloads[uid]
                    self.pending_since.pop(uid, None)
            elif uid not in self.ammo:
                self.ammo[uid] = default_stones

            if uid in self.pending_reloads and now_tick is not None:
                if uid not in self.pending_since:
                    self.pending_since[uid] = now_tick
                else:
                    since = self.pending_since[uid]
                    if now_tick < since or (now_tick - since) >= self.reload_timeout_ticks:
                        del self.pending_reloads[uid]
                        self.pending_since.pop(uid, None)

        for dead in list(self.ammo):
            if dead not in live:
                del self.ammo[dead]
                self.engine_types.pop(dead, None)
                self.engine_uids.pop(dead, None)
                self.pending_reloads.pop(dead, None)
                self.pending_since.pop(dead, None)
        for stale in list(self.pending_reloads):
            if stale not in live:
                del self.pending_reloads[stale]
                self.pending_since.pop(stale, None)
        for stale_t in list(self.pending_since):
            if stale_t not in self.pending_reloads:
                del self.pending_since[stale_t]

    def record_shot(
        self,
        unit_id: int,
        shots: int = 1,
        *,
        rules=None,
        siege_half_ammo: bool | None = None,
    ) -> int:
        if unit_id not in self.engine_types:
            return 0
        cur = self.ammo.get(
            unit_id, self._default_boulders(rules=rules, siege_half_ammo=siege_half_ammo)
        )
        updated = max(0, cur - max(0, shots))
        self.ammo[unit_id] = updated
        return updated

    def reserve_reload(self, unit_id: int, *, tick: int | None = None) -> bool:
        """Reserve 10 stone for an in-flight reload on a live tracked engine until observed or expired."""
        if unit_id not in self.engine_types:
            return False
        self.pending_reloads[unit_id] = self.ammo.get(unit_id, 0)
        if tick is not None:
            self.pending_since[unit_id] = int(tick)
        else:
            self.pending_since.pop(unit_id, None)
        return True

    def cancel_pending(self, unit_id: int) -> None:
        """Release a pending reload reservation (e.g. if the command failed or timed out)."""
        self.pending_reloads.pop(unit_id, None)
        self.pending_since.pop(unit_id, None)

    def confirm_reload(
        self,
        unit_id: int,
        *,
        boulders: int | None = None,
        rules=None,
        siege_half_ammo: bool | None = None,
    ) -> int:
        """Confirm reload for a live tracked engine (supports Vanilla +20 and Ascension +10)."""
        self.pending_reloads.pop(unit_id, None)
        self.pending_since.pop(unit_id, None)
        if unit_id not in self.engine_types:
            return 0
        added = (
            self._default_boulders(rules=rules, siege_half_ammo=siege_half_ammo)
            if boulders is None
            else max(0, int(boulders))
        )
        updated = self.ammo.get(unit_id, 0) + added
        self.ammo[unit_id] = updated
        return updated

    def needs_stone_procurement(self, stone_stock: int) -> bool:
        """True when a live non-pending tracked engine is at/below reload_threshold and stone < 10."""
        effective_stone = max(0, int(stone_stock) - self.pending_stone_reserved)
        if effective_stone >= facts.SIEGE_RELOAD_STONE:
            return False
        return any(
            uid in self.engine_types
            and uid not in self.pending_reloads
            and ammo <= self.reload_threshold
            for uid, ammo in self.ammo.items()
        )

    def plan_reloads(
        self,
        stone_stock: int,
        reserve: bool = False,
        *,
        tick: int | None = None,
        boulders_per_reload: int | None = None,
        rules=None,
        siege_half_ammo: bool | None = None,
    ) -> list[SiegeReloadOrder]:
        effective_stone = max(0, int(stone_stock) - self.pending_stone_reserved)
        engines = [
            {"nr": uid, "type": self.engine_types[uid], "stone_ammo": ammo}
            for uid, ammo in self.ammo.items()
            if uid in self.engine_types and uid not in self.pending_reloads
        ]
        added = (
            self._default_boulders(rules=rules, siege_half_ammo=siege_half_ammo)
            if boulders_per_reload is None
            else max(1, int(boulders_per_reload))
        )
        orders = plan_siege_reloads(
            engines,
            effective_stone,
            reload_threshold=self.reload_threshold,
            boulders_added=added,
        )
        if reserve:
            for order in orders:
                if not order.by_tribe:
                    self.reserve_reload(order.target_id, tick=tick)
        return orders


# ---------------------------------------------------------------------------
# 3. Battering Rams & Portable Shields Screening Siege/Ranged Advances
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class SiegeForcePlan:
    """Balanced offensive siege composition and required boulder-reload stone budget."""

    catapults: int
    trebuchets: int
    battering_rams: int
    portable_shields: int
    engineers_needed: int
    stone_reload_reserve: int


def plan_siege_force(
    target_towers: int,
    target_walls: int,
    target_ranged: int,
    gold: int,
    stone: int,
    engineers_available: int,
    has_gatehouse: bool = True,
    costs: dict[int, int] | None = None,
) -> SiegeForcePlan:
    """Plan a combined siege package (Trebuchet/Catapult + Ram + Portable Shields).

    Always allocates engineers & gold to the minimum viable breaching engine(s)
    (Trebuchet / Catapult / Battering Ram) FIRST before spending engineers on
    optional Portable Shields so limited engineer pools (e.g. 3 engineers) never
    produce 3 shields and 0 breachers.
    """
    price = {**DEFAULT_SIEGE_COSTS, **(costs or {})}
    rem_gold = max(0, int(gold))
    rem_eng = max(0, int(engineers_available))
    cats = trebs = rams = shields = 0

    wanted_trebs = min(3, max(1 if target_towers > 0 else 0, target_towers))
    wanted_cats = min(4, max(1 if target_walls > 0 else 0, (target_walls + 19) // 20))
    wants_ram = has_gatehouse or target_towers >= 2
    wanted_shields = min(8, max(2, target_ranged // 5)) if target_ranged > 0 else 0
    needs_breach = target_towers > 0 or target_walls > 0 or has_gatehouse

    def _buy_treb() -> bool:
        nonlocal trebs, rem_gold, rem_eng
        if rem_gold >= price[facts.TREBUCHET] and rem_eng >= ENGINEER_CREW[facts.TREBUCHET]:
            trebs += 1
            rem_gold -= price[facts.TREBUCHET]
            rem_eng -= ENGINEER_CREW[facts.TREBUCHET]
            return True
        return False

    def _buy_cat() -> bool:
        nonlocal cats, rem_gold, rem_eng
        if rem_gold >= price[facts.CATAPULT] and rem_eng >= ENGINEER_CREW[facts.CATAPULT]:
            cats += 1
            rem_gold -= price[facts.CATAPULT]
            rem_eng -= ENGINEER_CREW[facts.CATAPULT]
            return True
        return False

    def _buy_ram() -> bool:
        nonlocal rams, rem_gold, rem_eng
        if rem_gold >= price[facts.BATTERING_RAM] and rem_eng >= ENGINEER_CREW[facts.BATTERING_RAM]:
            rams += 1
            rem_gold -= price[facts.BATTERING_RAM]
            rem_eng -= ENGINEER_CREW[facts.BATTERING_RAM]
            return True
        return False

    def _buy_shield() -> bool:
        nonlocal shields, rem_gold, rem_eng
        if (
            rem_gold >= price[facts.PORTABLE_SHIELD]
            and rem_eng >= ENGINEER_CREW[facts.PORTABLE_SHIELD]
        ):
            shields += 1
            rem_gold -= price[facts.PORTABLE_SHIELD]
            rem_eng -= ENGINEER_CREW[facts.PORTABLE_SHIELD]
            return True
        return False

    # 1. Minimum viable breaching engine FIRST before any optional Portable Shields
    if needs_breach:
        if target_towers > 0:
            if not _buy_treb():
                _buy_cat()
        elif target_walls > 0:
            _buy_cat()
        elif has_gatehouse:
            if not _buy_ram():
                _buy_cat()

        # Secondary wall breacher if towers took a trebuchet and walls also need breaching
        if target_walls > 0 and cats == 0:
            _buy_cat()

    # 2. Core Portable Shield screen (up to 2) once minimum breaching capability is secured
    core_shields = min(2, wanted_shields)
    while shields < core_shields and _buy_shield():
        pass

    # 3. Scale up remaining breaching engines (Trebuchets -> Catapults -> Battering Ram)
    while trebs < wanted_trebs and _buy_treb():
        pass

    while cats < wanted_cats and _buy_cat():
        pass

    if wants_ram and rams == 0:
        _buy_ram()

    # 4. Spend surplus engineers/gold on additional optional Portable Shields
    while shields < wanted_shields and _buy_shield():
        pass

    used_eng = (
        shields * ENGINEER_CREW[facts.PORTABLE_SHIELD]
        + trebs * ENGINEER_CREW[facts.TREBUCHET]
        + cats * ENGINEER_CREW[facts.CATAPULT]
        + rams * ENGINEER_CREW[facts.BATTERING_RAM]
    )
    stone_reserve = (cats + trebs) * facts.SIEGE_RELOAD_STONE
    return SiegeForcePlan(
        catapults=cats,
        trebuchets=trebs,
        battering_rams=rams,
        portable_shields=shields,
        engineers_needed=used_eng,
        stone_reload_reserve=max(0, stone_reserve - max(0, stone)),
    )


@dataclasses.dataclass(frozen=True)
class ShieldScreenOrder:
    """Position a Portable Shield directly between advancing units and enemy ranged fire."""

    shield_id: int
    destination: tuple[int, int]
    protected_tile: tuple[int, int]
    threat_tile: tuple[int, int]


def plan_shield_screen(
    shield_ids: list[int] | tuple[int, ...],
    protected_tiles: list[tuple[int, int]],
    enemy_shooters: list[tuple[int, int]],
    blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] = frozenset(),
    lead_distance: int = 2,
) -> list[ShieldScreenOrder]:
    """Place each Portable Shield `lead_distance` tiles ahead of siege/ranged advances toward fire."""
    if not shield_ids or not protected_tiles or not enemy_shooters:
        return []
    obst = frozenset(blocked)
    orders: list[ShieldScreenOrder] = []
    for idx, shield_id in enumerate(shield_ids):
        anchor = tuple(protected_tiles[idx % len(protected_tiles)])
        nearest_shooter = min(enemy_shooters, key=lambda s: (_dist(anchor, s), s))
        dx = nearest_shooter[0] - anchor[0]
        dy = nearest_shooter[1] - anchor[1]
        norm = math.hypot(dx, dy)
        if norm < 1e-6:
            dest = anchor
        else:
            step_x = round((dx / norm) * lead_distance)
            step_y = round((dy / norm) * lead_distance)
            candidate = (anchor[0] + step_x, anchor[1] + step_y)
            if fortress.on_map(candidate) and candidate not in obst:
                dest = candidate
            else:
                # Fallback to 1-tile step along threat axis
                alt = (
                    anchor[0] + (1 if dx > 0 else (-1 if dx < 0 else 0)),
                    anchor[1] + (1 if dy > 0 else (-1 if dy < 0 else 0)),
                )
                dest = alt if fortress.on_map(alt) and alt not in obst else anchor
        orders.append(
            ShieldScreenOrder(
                shield_id=int(shield_id),
                destination=dest,
                protected_tile=anchor,
                threat_tile=tuple(nearest_shooter),
            )
        )
    return orders


# ---------------------------------------------------------------------------
# 4. Balance-Agnostic European Barracks F2 Recruiting Gate
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class EuroGateResult:
    """Result of the `FAIRNESS.md` F2 European barracks recruiting gate."""

    allowed: bool
    unit_type: int
    max_trainable: int
    gold_cost: int
    missing: tuple[str, ...]


def check_euro_recruit_gate(
    unit_type: int,
    buildings: dict[int, int],
    goods: dict[int, int],
    gold: int,
    idle_peasants: int,
    available_horses: int = 0,
    army_size: int = 0,
    army_cap: int = 500,
    gold_costs: dict[int, int] | None = None,
    euro_recruitable: dict[int, bool] | bool | None = None,
    pending_recruits: dict[int, int] | None = None,
    skirmish_troops_cost_gold: bool = True,
    solitary_mode: bool = False,
) -> EuroGateResult:
    """Enforce OpenSHC `euroRecruit.cpp`, `IsEuroUnitRecruitableUnk.cpp`, & `FAIRNESS.md` F2.

    Checks (all balance-agnostic via optional `gold_costs`):
    - `euroRecruitable[unitType - UT_E_ARCHER] != 0` (`euro_recruitable`, default True when unknown)
    - scenario gold rules (`IsEuroUnitRecruitableUnk.cpp:21-24`: 0 gold cost when non-solitary and
      `skirmish_troops_cost_gold` is False)
    - subtracts `pending_recruits` (`{unit_type: count}`) from available weapons, armor, gold,
      horses, idle peasants, and remaining army cap
    - `BT_BARRACKS (9) >= 1`, `BT_ARMORY (11) >= 1`
    - required weapon (`RT_BOW..RT_SWORD`) & armor (`RT_LEATHERARMOR`/`RT_IRONARMOR`) in stock
    - for Knights (`UT_E_KNIGHT = 28`): `BT_STABLES (35) >= 1` AND remaining `available_horses >= 1`
    - remaining `gold >= unit_gold_cost`, `idle_peasants >= 1`, `army_size + pending < army_cap`.
    """
    req = facts.EURO_UNIT_REQUIREMENTS.get(unit_type)
    if req is None:
        return EuroGateResult(False, unit_type, 0, 0, ("not_euro_barracks_unit",))

    def _effective_cost(utype: int, unit_req) -> int:
        if not solitary_mode and not skirmish_troops_cost_gold:
            return 0
        return int((gold_costs or {}).get(utype, unit_req["gold"]))

    cost = _effective_cost(unit_type, req)
    missing: list[str] = []

    if isinstance(euro_recruitable, bool):
        recruitable = euro_recruitable
    elif euro_recruitable is not None:
        recruitable = bool(euro_recruitable.get(unit_type, True))
    else:
        recruitable = True
    if not recruitable:
        missing.append("euro_not_recruitable")

    if buildings.get(facts.BARRACKS_TYPE, 0) < 1:
        missing.append("barracks")
    if buildings.get(facts.ARMOURY_TYPE, 0) < 1:
        missing.append("armoury")

    # Subtract in-flight/pending recruitment reservations from weapons, armor, gold, horses, peasants, army cap
    pending_goods: dict[int, int] = {}
    pending_gold = 0
    pending_horses = 0
    pending_total = 0
    for p_type, raw_count in (pending_recruits or {}).items():
        p_count = max(0, int(raw_count))
        if p_count <= 0:
            continue
        pending_total += p_count
        p_req = facts.EURO_UNIT_REQUIREMENTS.get(int(p_type))
        if p_req is not None:
            pending_gold += p_count * _effective_cost(int(p_type), p_req)
            w_rt = p_req["weapon"]
            pending_goods[w_rt] = pending_goods.get(w_rt, 0) + p_count
            a_rt = p_req["armor"]
            if a_rt is not None:
                pending_goods[a_rt] = pending_goods.get(a_rt, 0) + p_count
            if p_req["horse"]:
                pending_horses += p_count

    weapon_rt = req["weapon"]
    weapon_stock = max(0, int(goods.get(weapon_rt, 0)) - pending_goods.get(weapon_rt, 0))
    if weapon_stock < 1:
        missing.append(f"weapon_{weapon_rt}")

    armor_rt = req["armor"]
    armor_stock = math.inf
    if armor_rt is not None:
        armor_stock = max(0, int(goods.get(armor_rt, 0)) - pending_goods.get(armor_rt, 0))
        if armor_stock < 1:
            missing.append(f"armor_{armor_rt}")

    horse_cap = math.inf
    if req["horse"]:
        if buildings.get(facts.STABLES_TYPE, 0) < 1:
            missing.append("stables")
        avail_horses = max(0, int(available_horses) - pending_horses)
        if avail_horses < 1:
            missing.append("horses")
        horse_cap = avail_horses

    avail_gold = max(0, int(gold) - pending_gold)
    if avail_gold < cost:
        missing.append("gold")
    avail_peasants = max(0, int(idle_peasants) - pending_total)
    if avail_peasants < 1:
        missing.append("peasants")
    cap_room = max(0, int(army_cap) - (int(army_size) + pending_total))
    if cap_room < 1:
        missing.append("army_cap")

    if missing:
        return EuroGateResult(False, unit_type, 0, cost, tuple(missing))

    gold_cap = int(avail_gold // cost) if cost > 0 else avail_peasants
    trainable = int(min(weapon_stock, armor_stock, horse_cap, gold_cap, avail_peasants, cap_room))
    return EuroGateResult(trainable > 0, unit_type, max(0, trainable), cost, ())


# ---------------------------------------------------------------------------
# 5. Dynamic Workshop Weapon-Switching Controller (`GCT_UNKNOWN_33 = 33`)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class WorkshopSwitchOrder:
    """Order to switch a weapon workshop's production via `GCT_UNKNOWN_33 = 33`."""

    building_id: int
    building_type: int
    uid: int
    from_ware: int
    to_ware: int
    command_code: int = facts.GCT_WORKSHOP_SWITCH
    reason: str = ""


@dataclasses.dataclass(frozen=True)
class WorkshopBalancePlan:
    """Switch orders plus non-switchable armor bottlenecks (Tanner / Armourer)."""

    switches: tuple[WorkshopSwitchOrder, ...]
    armor_bottlenecks: tuple[int, ...]  # e.g. RT_LEATHERARMOR (23), RT_IRONARMOR (24)


def plan_workshop_switches(
    workshops: list[dict],
    goods: dict[int, int],
    target_stock: dict[int, int],
    hysteresis: int = 1,
    producible_weapons: dict[int, bool] | set[int] | frozenset[int] | None = None,
) -> WorkshopBalancePlan:
    """Dynamically balance Fletcher/Poleturner/Blacksmith production via `GCT_UNKNOWN_33 = 33`.

    Enforces OpenSHC `MenuItemActionHandler_BuildingAndStatusMenu_WorkshopWeaponSelection.cpp`
    and `SetBuildingProductionType.cpp`:
    - Respects `producible_weapons` flags (e.g. `xbowProducible_logic`, `swordProducible_logic`).
    - Requires a verified non-zero `uid` (`uid > 0`); workshops with missing or `uid == 0` are
      NEVER emitted as switch orders because `SetBuildingProductionType` requires exact UID match.
    - Discounts armor-dependent weapons slightly when companion armor stock is zero.
    """

    def _weapon_producible(ware: int) -> bool:
        if producible_weapons is None:
            return True
        if isinstance(producible_weapons, dict):
            return bool(producible_weapons.get(ware, True))
        return ware in producible_weapons

    by_type: dict[int, list[dict]] = {btype: [] for btype in WORKSHOP_PAIR}
    for ws in workshops:
        btype = int(ws["type"])
        if btype in by_type:
            by_type[btype].append(ws)

    switches: list[WorkshopSwitchOrder] = []
    for btype, (ware_a, ware_b) in WORKSHOP_PAIR.items():
        group = sorted(by_type[btype], key=lambda w: int(w["id"]))
        if not group:
            continue
        allow_a = _weapon_producible(ware_a)
        allow_b = _weapon_producible(ware_b)
        if not allow_a and not allow_b:
            continue
        def_a = max(0, int(target_stock.get(ware_a, 0)) - int(goods.get(ware_a, 0)))
        def_b = max(0, int(target_stock.get(ware_b, 0)) - int(goods.get(ware_b, 0)))

        # Weight down armor-dependent weapon slightly if its companion armor stock is zero
        # (unless the other weapon has zero deficit too).
        def effective_weight(ware: int, deficit: int, allowed: bool) -> float:
            if not allowed or deficit <= 0:
                return 0.0
            armor_rt = WEAPON_ARMOR_LINK.get(ware)
            if (
                armor_rt is not None
                and int(goods.get(armor_rt, 0)) == 0
                and target_stock.get(armor_rt, 0) > 0
            ):
                return deficit * 0.5
            return float(deficit)

        w_a = effective_weight(ware_a, def_a, allow_a)
        w_b = effective_weight(ware_b, def_b, allow_b)
        if w_a == 0.0 and w_b == 0.0:
            continue

        total_n = len(group)
        if w_a > 0.0 and w_b == 0.0:
            want_a = total_n
        elif w_b > 0.0 and w_a == 0.0:
            want_a = 0
        else:
            want_a = (
                max(1, min(total_n - 1, round(total_n * (w_a / (w_a + w_b)))))
                if total_n > 1
                else (1 if w_a >= w_b else 0)
            )
        want_b = total_n - want_a

        cur_a = [ws for ws in group if int(ws.get("producing", ware_a)) == ware_a]
        cur_b = [ws for ws in group if int(ws.get("producing", ware_a)) == ware_b]
        other = [ws for ws in group if int(ws.get("producing", ware_a)) not in (ware_a, ware_b)]

        # Apply hysteresis only when switching between two active weapons that both have deficit
        if not other and abs(len(cur_a) - want_a) <= hysteresis and (w_a > 0 and w_b > 0):
            continue

        # Assign unassigned workshops first, then flip minimal surplus from over-allocated side.
        # Strictly require non-zero building `uid` (refuse `uid == 0`).
        if len(cur_a) < want_a and allow_a:
            need = want_a - len(cur_a)
            pool = [ws for ws in (other + cur_b) if int(ws.get("uid", 0)) > 0]
            for ws in pool[:need]:
                switches.append(
                    WorkshopSwitchOrder(
                        building_id=int(ws["id"]),
                        building_type=btype,
                        uid=int(ws["uid"]),
                        from_ware=int(ws.get("producing", 0)),
                        to_ware=ware_a,
                        reason=f"deficit_{ware_a}={def_a}_vs_{ware_b}={def_b}",
                    )
                )
        elif len(cur_b) < want_b and allow_b:
            need = want_b - len(cur_b)
            pool = [ws for ws in (other + cur_a) if int(ws.get("uid", 0)) > 0]
            for ws in pool[:need]:
                switches.append(
                    WorkshopSwitchOrder(
                        building_id=int(ws["id"]),
                        building_type=btype,
                        uid=int(ws["uid"]),
                        from_ware=int(ws.get("producing", 0)),
                        to_ware=ware_b,
                        reason=f"deficit_{ware_b}={def_b}_vs_{ware_a}={def_a}",
                    )
                )

    armor_bottlenecks = tuple(
        rt
        for rt in (facts.WARE_RT["LEATHER_ARMOR"], facts.WARE_RT["IRON_ARMOR"])
        if int(target_stock.get(rt, 0)) > int(goods.get(rt, 0))
    )
    return WorkshopBalancePlan(switches=tuple(switches), armor_bottlenecks=armor_bottlenecks)


if __name__ in sys.modules:
    sys.modules.setdefault("samurai_siege", sys.modules[__name__])
