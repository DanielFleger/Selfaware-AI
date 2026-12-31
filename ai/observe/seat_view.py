"""Immutable seat-scoped L0 `SeatView` builder with structural fairness filtering.

Models the Marjapussi `observation` / `SeatView` pattern and Age-of-Trashcan's
strict leak boundary: raw `eye.json` memory snapshots are filtered ONCE here into
an immutable `SeatView` whose types structurally omit every forbidden field:

- Foreign gold, goods, taxes, rations, popularity, population, housing (F6)
- Foreign unit destinations (`walk_x`, `walk_y`, `goes`), `melee_target`, `target`, `state` (F6)
- Enemy assassins strictly > 20 tiles from all own soldiers/lord and not fighting (F9)
- Un-triggered enemy killing pits (`BT_KILLINGPIT = 67`) and un-triggered pitch ditches (`BT_PITCHDITCH = 68`) (F6/F12)
- F8 computer-AI rules intel whenever the profile forbids F8 OR the target seat is
  `human` or `samurai` (F8)
- RNG pointer whenever the profile forbids F10 (F10)
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from operator import attrgetter
from types import MappingProxyType
from typing import Any

from ai import facts
from ai.observe.fairness import (
    SEAT_KIND_HUMAN,
    SEAT_KIND_SHC_AI,
    VALID_SEAT_KINDS,
    FairnessProfile,
    get_fairness_profile,
)

# Building runtime IDs for hidden traps (OpenSHC BuildingType.hpp, via ai/facts.py).
BT_KILLING_PIT = facts.KILLING_PIT
BT_PITCH_DITCH = facts.PITCH_DITCH
HIDDEN_TRAP_BUILDING_TYPES: frozenset[int] = frozenset({BT_KILLING_PIT, BT_PITCH_DITCH})

# Explicit fail-closed allowlist of map hazard kinds that are always visually observable.
# Any non-owned, non-allied hazard whose normalized kind is NOT in this allowlist is
# structurally stripped from L0 unless `triggered=True` (so aliases like "killingpit",
# "pitch_ditch", or "pit_trap" can never leak past the fairness boundary).
VISIBLE_HAZARD_KINDS: frozenset[str] = frozenset(
    {"fire", "flame", "burning_oil", "oil_fire", "burning_building"}
)

_UNSET_FAIRNESS: Any = object()

# Unit states corresponding to active combat (matching ai/brain/situation.py FIGHTING).
FIGHTING_STATES: frozenset[int] = frozenset({106, 107})
# OpenSHC `UnitState_Tunneler` underground states (UpdateTunneler.cpp / UpdateTunnel.cpp):
# UST_WORKING_3 (3 = tunneling underground), UST_WAITING_4 (4 = collapsing tunnel under target),
# UST_WORKING_9 (9 = going underground).
TUNNELER_UNDERGROUND_STATES: frozenset[int] = frozenset({3, 4, 9})
STANDING_STATE = 1
RALLYING_STATE = 105
AT_EASE_STATES: frozenset[int] = frozenset({1, 2, RALLYING_STATE})
AT_THE_FIRE_STATES: frozenset[int] = frozenset({7, 8})
AT_THE_KEEP_STATES: frozenset[int] = frozenset({4, 5})

SOLDIER_TYPES: frozenset[int] = frozenset(facts.MELEE_UNITS + facts.RANGED_UNITS + (facts.LORD,))
POP_PARTS: tuple[str, ...] = (
    "pop_food",
    "pop_crowding",
    "pop_fear",
    "pop_ale",
    "pop_religion",
    "pop_fair",
)


def _chebyshev(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _owned_counts(table: Any, slot: int) -> dict[int, int]:
    if not isinstance(table, Mapping):
        return {}
    out: dict[int, int] = {}
    for key, count in table.items():
        if not isinstance(key, str) or ":" not in key:
            continue
        owner_s, kind_s = key.split(":", 1)
        if int(owner_s) == slot:
            out[int(kind_s)] = int(count)
    return out


def _bucket_owned_counts(table: Any) -> dict[int, dict[int, int]]:
    """Bucket `"owner:kind" -> count` tables by owner in a single O(N) pass."""
    if not isinstance(table, Mapping):
        return {}
    buckets: dict[int, dict[int, int]] = {}
    for key, count in table.items():
        if not isinstance(key, str) or ":" not in key:
            continue
        owner_s, kind_s = key.split(":", 1)
        owner = int(owner_s)
        slot_map = buckets.get(owner)
        if slot_map is None:
            slot_map = {}
            buckets[owner] = slot_map
        slot_map[int(kind_s)] = int(count)
    return buckets


_BY_NR = attrgetter("nr")
_AT_FIRE_OR_KEEP_STATES: frozenset[int] = AT_THE_FIRE_STATES | AT_THE_KEEP_STATES


def _freeze_dict(data: Mapping[Any, Any]) -> Mapping[Any, Any]:
    out: dict[Any, Any] = {}
    for k, v in data.items():
        if isinstance(v, Mapping):
            out[k] = _freeze_dict(v)
        elif isinstance(v, list):
            out[k] = tuple(_freeze_dict(item) if isinstance(item, Mapping) else item for item in v)
        else:
            out[k] = v
    return MappingProxyType(out)


@dataclass(frozen=True, slots=True)
class OwnEconomyView:
    """Everything the owning player sees about their own castle & economy."""

    gold: int
    wood: int
    stone: int
    food: int
    fruit: int
    goods: Mapping[int, int]
    popularity: float
    weekly_change_without_tax: float
    food_part: float
    ale_part: float
    religion_part: float
    population: int
    housing: int
    tax_level: int
    rations: int
    fear_factor: int
    idle_peasants: int
    waiting_peasants: int
    busy_peasants: int
    buildings: Mapping[int, int]


@dataclass(frozen=True, slots=True)
class OwnUnitView:
    """Full owner-visible snapshot of one of our own units."""

    nr: int
    owner: int
    unit_type: int
    x: int
    y: int
    health: int
    goes: tuple[int, int]
    state: int
    idle: bool
    fights: int | None
    at_ease: bool
    unsent: bool


@dataclass(frozen=True, slots=True)
class VisibleForeignUnit:
    """Structurally filtered view of a non-owned unit.

    Intentionally omits `walk_x`, `walk_y`, `goes`, `melee_target`, `target`,
    and raw internal `state` so hidden enemy intent cannot exist in L0.
    Retains visible unit `health` (allowed by docs/FAIRNESS.md: visible health bar)
    and F12 `lord_health` when enabled by the fairness profile.
    """

    nr: int
    owner: int
    unit_type: int
    x: int
    y: int
    is_fighting: bool
    health: int = 0
    lord_health: int | None = None


@dataclass(frozen=True, slots=True)
class VisibleForeignSeat:
    """Structurally filtered view of another player's seat.

    Intentionally omits foreign gold, goods, taxes, rations, popularity,
    population, housing, and un-triggered trap counts.
    """

    slot: int
    team: int
    seat_kind: str
    keep: tuple[int, int] | None
    lord_health: int | None
    lord_tile: tuple[int, int] | None
    visible_buildings: Mapping[int, int]
    computer_rules_allowed: bool


@dataclass(frozen=True, slots=True)
class VisibleHazard:
    """A map hazard visible to the seat (only triggered foreign traps enter L0)."""

    x: int
    y: int
    kind: str
    owner: int
    triggered: bool


@dataclass(frozen=True, slots=True)
class SeatView:
    """Immutable L0 observation snapshot for a single seat `me`."""

    me: int
    tick: int
    load_epoch: int
    team: int
    fairness: FairnessProfile
    home: tuple[int, int] | None
    own_economy: OwnEconomyView
    own_units: tuple[OwnUnitView, ...]
    own_lord: OwnUnitView | None
    allies: Mapping[int, VisibleForeignSeat]
    enemies: Mapping[int, VisibleForeignSeat]
    visible_foreign_units: tuple[VisibleForeignUnit, ...]
    visible_hazards: tuple[VisibleHazard, ...]
    keeps: Mapping[int, tuple[int, int]]
    rng_pointer: int | None
    computer_ai_intel: Mapping[int, Mapping[str, Any]]

    def enemy_units_of(self, slot: int) -> tuple[VisibleForeignUnit, ...]:
        """Return visible enemy units belonging to `slot`."""
        return tuple(u for u in self.visible_foreign_units if u.owner == slot)

    def visible_enemy_units(self) -> tuple[VisibleForeignUnit, ...]:
        """Return all visible units owned by enemy seats."""
        enemy_slots = self.enemies
        return tuple(u for u in self.visible_foreign_units if u.owner in enemy_slots)

    def visible_ally_units(self) -> tuple[VisibleForeignUnit, ...]:
        """Return all visible units owned by allied seats."""
        ally_slots = self.allies
        return tuple(u for u in self.visible_foreign_units if u.owner in ally_slots)

    def to_domain_snapshot(
        self,
        *,
        instance: int = 1,
        snapshot_id: str | None = None,
    ) -> Any:
        """Project this fairness-filtered L0 `SeatView` into `selfaware.domain.models.Snapshot`.

        Reuses `Session`, `Resources`, `EntityRef`, `Entity`, and `Snapshot` from
        `src/selfaware/domain/models.py` while guaranteeing zero hidden enemy state
        enters the domain snapshot.
        """
        from selfaware.domain.models import Entity, EntityRef, Resources, Session, Snapshot

        sid = snapshot_id or f"seat{self.me}-ep{self.load_epoch}-t{self.tick}"
        session = Session(instance=int(instance), player=self.me, epoch=str(self.load_epoch))
        resources = Resources(
            {
                "gold": max(0, self.own_economy.gold),
                "wood": max(0, self.own_economy.wood),
                "stone": max(0, self.own_economy.stone),
                "food": max(0, self.own_economy.food),
                "fruit": max(0, self.own_economy.fruit),
            }
        )
        entities: list[Entity] = []
        seen_slots: set[int] = set()
        for u in self.own_units:
            if u.nr in seen_slots or u.nr < 0:
                continue
            seen_slots.add(u.nr)
            entities.append(
                Entity(
                    ref=EntityRef(kind="unit", slot=u.nr, uid=u.nr),
                    owner=u.owner,
                    type_id=u.unit_type,
                    x=u.x,
                    y=u.y,
                    health=max(0, u.health),
                )
            )
        for fu in self.visible_foreign_units:
            if fu.nr in seen_slots or fu.nr < 0:
                continue
            seen_slots.add(fu.nr)
            # Visible foreign soldier health is allowed by docs/FAIRNESS.md;
            # foreign lords carry their F12-visible health when enabled (else 0).
            if fu.unit_type == facts.LORD:
                vis_hp = max(0, fu.lord_health) if fu.lord_health is not None else 0
            else:
                vis_hp = max(0, fu.health)
            entities.append(
                Entity(
                    ref=EntityRef(kind="unit", slot=fu.nr, uid=fu.nr),
                    owner=fu.owner,
                    type_id=fu.unit_type,
                    x=fu.x,
                    y=fu.y,
                    health=vis_hp,
                )
            )
        domain_facts = {
            "population": max(0, self.own_economy.population),
            "housing": max(0, self.own_economy.housing),
            "popularity_hundredths": int(round(self.own_economy.popularity * facts.HUNDREDTHS)),
            "idle_peasants": max(0, self.own_economy.idle_peasants),
            "visible_enemy_count": len(self.visible_enemy_units()),
        }
        return Snapshot(
            session=session,
            snapshot_id=sid,
            tick=max(0, self.tick),
            resources=resources,
            entities=tuple(entities),
            facts=domain_facts,
        )


def _are_allies(
    own_slot: int,
    own_team: int | None,
    other_slot: int,
    other_team: int | None,
) -> bool:
    """Return True iff two distinct seats share a positive team ID (`team == 0` is FFA/solo)."""
    return (
        other_slot != own_slot
        and own_team is not None
        and other_team is not None
        and own_team > 0
        and other_team == own_team
    )


def _is_unit_fighting(raw_unit: Mapping[str, Any]) -> bool:
    if raw_unit.get("is_fighting") is True:
        return True
    state = raw_unit.get("state")
    if isinstance(state, int) and state in FIGHTING_STATES:
        return True
    return False


def _is_tunneler_underground(raw_unit: Mapping[str, Any]) -> bool:
    """Return True when a raw tunneler unit snapshot indicates underground/unrevealed tunneling."""
    if (
        raw_unit.get("underground") is True
        or raw_unit.get("is_underground") is True
        or raw_unit.get("digging_underground") is True
        or raw_unit.get("tunneler_underground") is True
    ):
        return True
    if (
        raw_unit.get("tunneler_finished_digging") == 2
        or raw_unit.get("tunnelerFinishedDigging") == 2
    ):
        return True
    state = raw_unit.get("state")
    if isinstance(state, int) and state in TUNNELER_UNDERGROUND_STATES:
        return True
    return False


def _infer_seat_kind(
    player_row: Mapping[str, Any],
    override: Mapping[int, str] | None,
    slot: int,
) -> str:
    if override and slot in override:
        kind = override[slot]
        if kind not in VALID_SEAT_KINDS:
            raise ValueError(f"Invalid seat_kind '{kind}' for slot {slot}")
        return kind
    explicit = player_row.get("seat_kind")
    if isinstance(explicit, str) and explicit in VALID_SEAT_KINDS:
        return explicit
    # If raw row specifies ai_type == 0 or is_human == True, treat as human; default conservative human.
    if player_row.get("is_human") is True:
        return SEAT_KIND_HUMAN
    ai_type = player_row.get("ai_type")
    if isinstance(ai_type, int) and ai_type > 0:
        return SEAT_KIND_SHC_AI
    return SEAT_KIND_HUMAN


def _unit_visible_to_seat(
    raw_unit: Mapping[str, Any],
    *,
    is_enemy: bool,
    own_soldier_tiles: Sequence[tuple[int, int]],
    fairness: FairnessProfile,
) -> bool:
    if not is_enemy:
        return True
    unit_type = int(raw_unit["type"])
    if unit_type == facts.TUNNELER:
        if not fairness.forbid_hidden_opponent_state:
            return True
        if _is_tunneler_underground(raw_unit):
            return raw_unit.get("revealed") is True or _is_unit_fighting(raw_unit)
        return True
    if unit_type != facts.ASSASSIN:
        return True
    if not fairness.enforce_assassin_sight_rule:
        return True
    # F9: an enemy assassin is visible ONLY within 20 tiles of an own soldier/lord OR while fighting.
    if _is_unit_fighting(raw_unit):
        return True
    pos = (int(raw_unit["x"]), int(raw_unit["y"]))
    return any(_chebyshev(pos, tile) <= facts.ASSASSIN_SEEN for tile in own_soldier_tiles)


def _resolve_fairness_from_engine_config(engine_config: Any) -> FairnessProfile | None:
    """Resolve an optional `FairnessProfile` from an `EngineBridgeConfig`, dict, or JSON path."""
    if engine_config is None:
        return None
    if isinstance(engine_config, (str, os.PathLike)):
        cfg_path = os.fspath(engine_config)
        if not os.path.isfile(cfg_path):
            return None
        with open(cfg_path, encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, Mapping) or data.get("enabled") is False:
            return None
        profile_name = data.get("fairness_profile")
        return get_fairness_profile(str(profile_name)) if profile_name else None
    if isinstance(engine_config, Mapping):
        if engine_config.get("enabled") is False:
            return None
        profile_name = engine_config.get("fairness_profile")
        return get_fairness_profile(str(profile_name)) if profile_name else None
    if getattr(engine_config, "enabled", True) is False:
        return None
    profile_name = getattr(engine_config, "fairness_profile", None)
    return get_fairness_profile(str(profile_name)) if profile_name else None


@dataclass(frozen=True)
class FairnessGate:
    """Executable L0 fairness gate compiling raw snapshots into seat-scoped `SeatView`s."""

    profile: FairnessProfile
    telemetry_enabled: bool = True
    balance_auto_probe: bool = True

    @classmethod
    def from_engine_config(
        cls,
        engine_config: Any = None,
        *,
        fallback_profile: str = "fair_human_strict",
    ) -> FairnessGate:
        resolved = _resolve_fairness_from_engine_config(engine_config)
        profile = resolved if resolved is not None else get_fairness_profile(fallback_profile)
        telemetry = True
        auto_probe = True
        if isinstance(engine_config, Mapping) and engine_config.get("enabled", True) is not False:
            telemetry = bool(engine_config.get("telemetry_enabled", True))
            auto_probe = bool(engine_config.get("balance_auto_probe", True))
        elif isinstance(engine_config, (str, os.PathLike)):
            cfg_path = os.fspath(engine_config)
            if os.path.isfile(cfg_path):
                with open(cfg_path, encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, Mapping) and data.get("enabled", True) is not False:
                    telemetry = bool(data.get("telemetry_enabled", True))
                    auto_probe = bool(data.get("balance_auto_probe", True))
        elif engine_config is not None and getattr(engine_config, "enabled", True) is not False:
            telemetry = bool(getattr(engine_config, "telemetry_enabled", True))
            auto_probe = bool(getattr(engine_config, "balance_auto_probe", True))
        return cls(
            profile=profile,
            telemetry_enabled=telemetry,
            balance_auto_probe=auto_probe,
        )

    def filter(
        self,
        raw_view: Mapping[str, Any],
        raw_units: Sequence[Mapping[str, Any]] | None,
        keeps: Mapping[int, tuple[int, int]],
        me: int,
        *,
        load_epoch: int = 0,
        seat_kinds: Mapping[int, str] | None = None,
        raw_hazards: Sequence[Mapping[str, Any]] | None = None,
        raw_computer_intel: Mapping[int, Mapping[str, Any]] | None = None,
        raw_rng_pointer: int | None = None,
    ) -> SeatView:
        return build_seat_view(
            raw_view,
            raw_units,
            keeps,
            me,
            fairness=self.profile,
            load_epoch=load_epoch,
            seat_kinds=seat_kinds,
            raw_hazards=raw_hazards,
            raw_computer_intel=raw_computer_intel,
            raw_rng_pointer=raw_rng_pointer,
        )


def build_seat_view(
    raw_view: Mapping[str, Any],
    raw_units: Sequence[Mapping[str, Any]] | None,
    keeps: Mapping[int, tuple[int, int]],
    me: int,
    *,
    fairness: FairnessProfile | str | None = _UNSET_FAIRNESS,
    load_epoch: int = 0,
    seat_kinds: Mapping[int, str] | None = None,
    raw_hazards: Sequence[Mapping[str, Any]] | None = None,
    raw_computer_intel: Mapping[int, Mapping[str, Any]] | None = None,
    raw_rng_pointer: int | None = None,
    engine_config: Any | None = None,
) -> SeatView:
    """Compile an immutable L0 `SeatView` from raw game data under `fairness`.

    Structurally enforces F5, F6, F8, F9, F10, and F12. When `fairness` is omitted
    and `engine_config` is supplied (an `EngineBridgeConfig`, mapping, or path to
    `ucp/villagestudio/selfaware_engine_config.json`), the active bridge fairness
    profile is applied automatically.
    """
    if fairness is _UNSET_FAIRNESS or fairness is None:
        cfg_profile = _resolve_fairness_from_engine_config(engine_config)
        profile = (
            cfg_profile if cfg_profile is not None else get_fairness_profile("fair_human_strict")
        )
    elif isinstance(fairness, str):
        profile = get_fairness_profile(fairness)
    else:
        profile = fairness
    players_by_slot: dict[int, Mapping[str, Any]] = {
        int(p["slot"]): p for p in raw_view.get("players", ())
    }
    if me not in players_by_slot:
        raise KeyError(f"Seat {me} missing from raw_view['players']")

    her = players_by_slot[me]
    my_team = int(her["team"])
    tick = int(raw_view.get("tick", 0))
    raw_goods = list(her.get("goods", ()))
    if len(raw_goods) < 24:
        raw_goods.extend([0] * (24 - len(raw_goods)))

    goods_by_rt = MappingProxyType(
        {ware_idx: int(pieces) for ware_idx, pieces in enumerate(raw_goods, start=1)}
    )
    buildings_by_owner = _bucket_owned_counts(raw_view.get("buildings"))
    own_buildings = MappingProxyType(buildings_by_owner.get(me, {}))
    own_unit_counts = _owned_counts(raw_view.get("units"), me)

    own_units_list: list[OwnUnitView] = []
    foreign_raw: list[tuple[int, Mapping[str, Any]]] = []
    own_lord: OwnUnitView | None = None
    own_soldier_tiles: list[tuple[int, int]] = []
    waiting_peasants = 0
    busy_peasants = 0

    health_table = facts.HEALTH
    peasant_type = facts.PEASANT
    lord_type = facts.LORD
    soldier_types = SOLDIER_TYPES
    fighting_states = FIGHTING_STATES
    at_ease_states = AT_EASE_STATES
    at_fire_states = AT_THE_FIRE_STATES
    at_fire_or_keep = _AT_FIRE_OR_KEEP_STATES

    for u in raw_units or ():
        owner = int(u["owner"])
        if owner != me:
            if owner in players_by_slot:
                foreign_raw.append((owner, u))
            continue
        nr = int(u["nr"])
        unit_type = int(u["type"])
        x = int(u["x"])
        y = int(u["y"])
        state = int(u.get("state", STANDING_STATE))
        raw_goes = u.get("goes")
        walk_x = (
            int(u["walk_x"]) if "walk_x" in u else (int(raw_goes[0]) if raw_goes is not None else x)
        )
        walk_y = (
            int(u["walk_y"]) if "walk_y" in u else (int(raw_goes[1]) if raw_goes is not None else y)
        )
        goes = (walk_x, walk_y)
        health = int(u.get("health", health_table.get(unit_type, 100)))
        melee_target = u.get("melee_target")
        if melee_target is None:
            melee_target = u.get("fights")
        fights = int(melee_target) if state == 106 and melee_target is not None else None
        idle = (
            bool(u["idle"])
            if "idle" in u
            else (walk_x == x and walk_y == y and state not in fighting_states)
        )
        at_ease = bool(u["at_ease"]) if "at_ease" in u else (state in at_ease_states)
        unsent = bool(u["unsent"]) if "unsent" in u else (state == RALLYING_STATE)

        if unit_type == peasant_type:
            if u.get("waits") or state in at_fire_states:
                waiting_peasants += 1
            elif u.get("busy") or state not in at_fire_or_keep:
                busy_peasants += 1

        if unit_type in soldier_types:
            own_soldier_tiles.append((x, y))

        view_unit = OwnUnitView(
            nr=nr,
            owner=owner,
            unit_type=unit_type,
            x=x,
            y=y,
            health=health,
            goes=goes,
            state=state,
            idle=idle,
            fights=fights,
            at_ease=at_ease,
            unsent=unsent,
        )
        own_units_list.append(view_unit)
        if unit_type == lord_type:
            own_lord = view_unit

    own_economy = OwnEconomyView(
        gold=int(raw_goods[facts.EYE_GOODS_INDEX["GOLD"]]),
        wood=int(raw_goods[facts.EYE_GOODS_INDEX["WOOD"]]),
        stone=int(raw_goods[facts.EYE_GOODS_INDEX["STONE"]]),
        food=sum(int(raw_goods[idx]) for idx in facts.EYE_GOODS_INDEX["FOOD"]),
        fruit=int(raw_goods[facts.EYE_GOODS_INDEX["FRUIT"]]),
        goods=goods_by_rt,
        popularity=float(her.get("popularity", 5000)) / facts.HUNDREDTHS,
        weekly_change_without_tax=(
            sum(float(her.get(part, 0)) for part in POP_PARTS) / facts.HUNDREDTHS
        ),
        food_part=float(her.get("pop_food", 0)) / facts.HUNDREDTHS,
        ale_part=float(her.get("pop_ale", 0)) / facts.HUNDREDTHS,
        religion_part=float(her.get("pop_religion", 0)) / facts.HUNDREDTHS,
        population=int(her.get("population", 0)),
        housing=int(her.get("housing", 0)),
        tax_level=int(her.get("tax_level", 3)),
        rations=int(her.get("rations", 2)),
        fear_factor=int(her.get("fear_factor", her.get("fear_level", 0))),
        idle_peasants=int(own_unit_counts.get(peasant_type, 0)),
        waiting_peasants=waiting_peasants,
        busy_peasants=busy_peasants,
        buildings=own_buildings,
    )

    # Identify other active seats (allies vs enemies); filter out inactive empty slots from eye.lua
    # which always emits all 8 player rows even in 1v1 matches.
    # Reuse already-bucketed `buildings_by_owner` (avoids re-parsing raw_view["buildings"] keys)
    # and derive presence strictly from public/visible evidence (never hidden enemy traps or unseen
    # assassins/tunnelers).
    assassin_type = facts.ASSASSIN
    tunneler_type = facts.TUNNELER
    visible_unit_slots: set[int] = set()
    for owner, u in foreign_raw:
        p_row = players_by_slot.get(owner)
        is_enemy = (
            True
            if p_row is None
            else not _are_allies(me, my_team, owner, int(p_row.get("team") or 0))
        )
        ut = int(u["type"])
        if (
            is_enemy
            and (ut == assassin_type or ut == tunneler_type)
            and not _unit_visible_to_seat(
                u,
                is_enemy=True,
                own_soldier_tiles=own_soldier_tiles,
                fairness=profile,
            )
        ):
            continue
        visible_unit_slots.add(owner)

    other_slots = sorted(
        slot for slot in set(keeps.keys()) | set(players_by_slot.keys()) if slot != me
    )
    ally_slots: set[int] = set()
    enemy_slots: set[int] = set()
    slot_kinds: dict[int, str] = {}
    for slot in other_slots:
        if slot not in players_by_slot:
            continue
        p_row = players_by_slot[slot]
        other_team = int(p_row.get("team") or 0)
        is_ally = _are_allies(me, my_team, slot, other_team)
        b_map = buildings_by_owner.get(slot)
        if b_map:
            if is_ally:
                has_visible_building = any(cnt > 0 for cnt in b_map.values())
            else:
                has_visible_building = any(
                    cnt > 0 and bt not in HIDDEN_TRAP_BUILDING_TYPES for bt, cnt in b_map.items()
                )
        else:
            has_visible_building = False
        has_presence = (
            slot in keeps
            or slot in visible_unit_slots
            or has_visible_building
            or int(p_row.get("population", 0) or 0) > 0
            or int(p_row.get("housing", 0) or 0) > 0
            or int(p_row.get("current_ai", 0) or 0) > 0
            or int(p_row.get("ai_type", 0) or 0) > 0
            or str(p_row.get("kind", "")).lower() == "human"
            or bool(p_row.get("alive", False))
        )
        if not has_presence:
            continue
        slot_kinds[slot] = _infer_seat_kind(p_row, seat_kinds, slot)
        if is_ally:
            ally_slots.add(slot)
        else:
            enemy_slots.add(slot)

    # Filter foreign units (F6: strip destinations/targets/health; F9: strip hidden enemy assassins; F12: lord HP)
    foreign_units_list: list[VisibleForeignUnit] = []
    foreign_lord_health: dict[int, int] = {}
    foreign_lord_tile: dict[int, tuple[int, int]] = {}
    allow_enemy_lord_hp = profile.allow_enemy_lord_health
    for owner, u in foreign_raw:
        unit_type = int(u["type"])
        if (
            owner != me
            and owner not in ally_slots
            and (unit_type == assassin_type or unit_type == tunneler_type)
            and not _unit_visible_to_seat(
                u,
                is_enemy=True,
                own_soldier_tiles=own_soldier_tiles,
                fairness=profile,
            )
        ):
            continue
        fx = int(u["x"])
        fy = int(u["y"])
        lord_hp: int | None = None
        if unit_type == lord_type:
            foreign_lord_tile[owner] = (fx, fy)
            if allow_enemy_lord_hp and "health" in u:
                lord_hp = int(u["health"])
                foreign_lord_health[owner] = lord_hp
            vis_unit_hp = lord_hp if (lord_hp is not None and lord_hp > 0) else 0
        else:
            raw_hp = int(u.get("health", health_table.get(unit_type, 0)))
            vis_unit_hp = raw_hp if raw_hp > 0 else 0
        foreign_units_list.append(
            VisibleForeignUnit(
                nr=int(u["nr"]),
                owner=owner,
                unit_type=unit_type,
                x=fx,
                y=fy,
                is_fighting=_is_unit_fighting(u),
                health=vis_unit_hp,
                lord_health=lord_hp,
            )
        )

    # Filter hazards fail-closed via explicit allowlist (`VISIBLE_HAZARD_KINDS`):
    # own and allied hazards remain visible; ANY foreign/unattributed hazard whose
    # normalized kind is not in `VISIBLE_HAZARD_KINDS` is structurally stripped
    # unless `triggered=True` (blocking trap aliases such as "killingpit" or "pit_trap").
    visible_hazards_list: list[VisibleHazard] = []
    for hazard in raw_hazards or ():
        h_owner = int(hazard.get("owner", 0))
        h_kind = str(hazard.get("kind", "unknown"))
        h_kind_norm = h_kind.strip().lower()
        triggered = bool(hazard.get("triggered", False))
        always_visible = h_kind_norm in VISIBLE_HAZARD_KINDS
        is_friendly = h_owner == me or h_owner in ally_slots
        if not is_friendly and not always_visible and not triggered:
            continue
        visible_hazards_list.append(
            VisibleHazard(
                x=int(hazard["x"]),
                y=int(hazard["y"]),
                kind=h_kind,
                owner=h_owner,
                triggered=triggered or always_visible,
            )
        )

    # Build VisibleForeignSeat objects (structurally stripping all foreign eco/stock/tax/pop fields
    # AND stripping un-triggered killing pit / pitch ditch building counts for enemy seats!)
    allies_map: dict[int, VisibleForeignSeat] = {}
    enemies_map: dict[int, VisibleForeignSeat] = {}
    for slot in other_slots:
        if slot not in players_by_slot or slot not in slot_kinds:
            continue
        p_row = players_by_slot[slot]
        b_counts = dict(buildings_by_owner.get(slot, ()))
        if slot in enemy_slots:
            for trap_bt in HIDDEN_TRAP_BUILDING_TYPES:
                b_counts.pop(trap_bt, None)
        s_kind = slot_kinds[slot]
        seat_obj = VisibleForeignSeat(
            slot=slot,
            team=int(p_row["team"]),
            seat_kind=s_kind,
            keep=tuple(keeps[slot]) if slot in keeps else None,
            lord_health=foreign_lord_health.get(slot),
            lord_tile=foreign_lord_tile.get(slot),
            visible_buildings=MappingProxyType(b_counts),
            computer_rules_allowed=profile.allows_computer_rules_against(s_kind),
        )
        if slot in ally_slots:
            allies_map[slot] = seat_obj
        else:
            enemies_map[slot] = seat_obj

    # F8: computer-AI rules intel is exposed ONLY for enemy seats where `computer_rules_allowed` is True.
    filtered_computer_intel: dict[int, Mapping[str, Any]] = {}
    if raw_computer_intel:
        for slot, payload in raw_computer_intel.items():
            slot_i = int(slot)
            enemy_seat = enemies_map.get(slot_i)
            if enemy_seat is not None and enemy_seat.computer_rules_allowed:
                filtered_computer_intel[slot_i] = _freeze_dict(payload)

    # F10: RNG pointer exposed ONLY when profile allows F10.
    visible_rng = (
        int(raw_rng_pointer)
        if (profile.allow_rng_pointer_read and raw_rng_pointer is not None)
        else None
    )

    frozen_keeps = MappingProxyType(
        {int(slot): (int(pos[0]), int(pos[1])) for slot, pos in keeps.items()}
    )

    own_units_list.sort(key=_BY_NR)
    foreign_units_list.sort(key=_BY_NR)

    return SeatView(
        me=me,
        tick=tick,
        load_epoch=int(load_epoch),
        team=my_team,
        fairness=profile,
        home=frozen_keeps.get(me),
        own_economy=own_economy,
        own_units=tuple(own_units_list),
        own_lord=own_lord,
        allies=MappingProxyType(allies_map),
        enemies=MappingProxyType(enemies_map),
        visible_foreign_units=tuple(foreign_units_list),
        visible_hazards=tuple(
            sorted(visible_hazards_list, key=lambda h: (h.owner, h.kind, h.x, h.y))
        ),
        keeps=frozen_keeps,
        rng_pointer=visible_rng,
        computer_ai_intel=MappingProxyType(filtered_computer_intel),
    )
