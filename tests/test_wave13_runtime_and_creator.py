"""Wave 13D — Runtime Wiring (`ai/run.py`), Creator Mind->Hand Dry-Run (`tools/creator.py`),
and End-to-End Integration Tests (Vanilla 1.41 & Canonical Ascension 1.2.0).

Covers every Stage 2 deliverable:
  1. Astra P0.2 (Runtime): keep doors `71`/`72`/`73` NEVER classified as walls; correlated
     `DispatchOutcome` handling in `Player.hand_on` (`attack_wall`, `attack_building`) and
     `manage_siege_production` (`construct_siege`, `man_siege`) so zero-command rejections
     are NEVER booked with Council or engineer assignment tables.
  2. Astra P0.3 (Runtime): `_iter_unit_rows`/`_iter_building_rows` delegated to
     `ai/observe/snapshot_rows.py`; Portable Shields (`60`) & Siege Towers (`58`) restored
     into `picture["my"]`/`places`/`positions`/`kinds` (exact Astra `(180,200)`->`(192,200)`
     screen order repro); stationary Trebuchet (`191`) final candidate tile reach validation
     (`<= 85` Vanilla / `<= 68` Ascension, refusing distance 88 / 72).
  3. Astra P0.4 (Runtime): strictly read-only announcements (`announce`/`plays`), shared
     strategic replan memoization between `lead()` and `raise_men()`, positive-damage early
     guard in `struck_unseen()`, and fast populated 1v1 (800/400) & FFA8 (1500/800) `Player.step()`.
  4. Astra P1.2 (Runtime): exact tower tile footprint & authoritative tower ID occupancy
     (exact Astra 3-adjacent-towers `(189,164)/(189,170)/(189,176)` repro).
  5. Opus #1, #2, #3, #6 (Runtime):
     - Mind context passes `rules=self.rules` & active `target_slot`; `lead()` & `Council`
       consume `target_slot` cleanly (runtime FFA weak+strong+strong attack).
     - Garrison climbability & unreachable-wall filter (`unit_kinds` + `connected_climbable_walls`).
     - Matchup unit choosers wired into `_maybe_recruit_euro`, `_resolve_role_merc_unit`, and
       defense recruitment (`include_all_mercs=True`, `near_own_wooden`).
     - Distance-aware `comes_back`/`affords`/`pays_back` & neediest-ally tribute sorting.
  6. Opus #4 (Creator): `tools/creator.py simulate-switches` 2v2 (`2v2_ally_crisis`) + FFA
     (`ffa_weak_neighbor`) scenarios + real `hand_dry_run` reporting actual recruited unit/count
     and explicit Hand refusal reasons (`no_merc_post`, `defence_chest_reserve`,
     `army_cap_reached`, `no_peasants`).
"""

from __future__ import annotations

import dataclasses
import json
import os
import random
import sys
import time
from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import pytest

from ai import corpus, facts, run
from ai.brain import army, cover, siege, ways, works
from ai.hands import hands
from ai.mind.decision import DecisionContext, MindEngine
from ai.mind.profile import load_all_personalities
from ai.observe import snapshot_rows
from tools import creator

REPO = Path(__file__).resolve().parents[1]
ASCENSION_BALANCE_PATH = corpus.CANONICAL_ASCENSION_PRESET_PATH


def _ascension_rules():
    if ASCENSION_BALANCE_PATH.is_file():
        return corpus.from_rebalancer_file(str(ASCENSION_BALANCE_PATH))
    base = corpus.VANILLA
    return dataclasses.replace(
        base,
        name="synthetic_ascension_w13d",
        building_costs=MappingProxyType(
            {
                **dict(base.building_costs),
                corpus.schema.BT_TOWER4: (0, 25, 0, 0, 0),
                corpus.schema.BT_GATEHOUSELARGE: (0, 18, 0, 0, 0),
                corpus.schema.BT_CATAPULT: (0, 10, 0, 0, 150),
                corpus.schema.BT_TREBUCHET: (0, 10, 0, 0, 150),
                facts.ENGINEERS_GUILD_TYPE: (10, 0, 0, 0, 50),
            }
        ),
        unit_range=MappingProxyType(
            {
                **dict(base.unit_range),
                facts.ARCHER: 40,
                facts.CROSSBOWMAN: 40,
                facts.ARAB_ARCHER: 40,
                facts.HORSE_ARCHER: 40,
                facts.CATAPULT: 57,
                facts.TREBUCHET: 68,
            }
        ),
        unit_gold_cost=MappingProxyType(
            {
                **dict(base.unit_gold_cost),
                facts.ARAB_SWORDSMAN: 140,
                facts.HORSE_ARCHER: 75,
                facts.SLAVE: 12,
                facts.SLINGER: 12,
                facts.ENGINEER: 100,
                facts.FIRE_THROWER: 125,
                facts.SWORDSMAN: 80,
                facts.MACEMAN: 20,
                facts.PIKEMAN: 40,
            }
        ),
        siege_half_ammo=True,
    )


def _rules_for(use_ascension: bool):
    return _ascension_rules() if use_ascension else corpus.VANILLA


def _build_table():
    table = {}
    for bid, code in corpus.schema.BUILDING_CODE_BY_ID.items():
        table[code] = {"mapper": bid, "b": 4, "laufzeit": bid, "name": code}
    for code, side in (
        ("BT_WOODCUTTERSHUT", 3),
        ("BT_GRANARY", 4),
        ("BT_APPLEFARM", 10),
        ("BT_DAIRYFARM", 10),
        ("BT_HOVEL", 4),
        ("BT_MERCENARYPOST", 5),
        ("BT_MARKETPLACE", 5),
        ("BT_STOCKPILE", 5),
        ("BT_BARRACKS", 5),
        ("BT_ARMORY", 4),
        ("BT_ENGINEERSGUILD", 5),
        ("BT_IRONMINE", 4),
        ("BT_STONEQUARRY", 6),
        ("BT_CHAPEL", 6),
        ("BT_INN", 5),
    ):
        if code in table:
            table[code]["b"] = side
    return table


class _RecordingHands:
    """Test double supporting both standard orders and correlated Wave 13B dispatch methods."""

    def __init__(
        self, *, wall_outcome=None, bldg_outcome=None, construct_outcome=None, man_outcome=None
    ):
        self.tick = 1000
        self.stopped = None
        self.orders: list[tuple] = []
        self.wall_calls: list[dict] = []
        self.bldg_calls: list[dict] = []
        self.construct_calls: list[dict] = []
        self.man_calls: list[dict] = []
        self.builds: list[tuple[dict, tuple[int, int]]] = []
        self.recruits: list[tuple[int, int]] = []
        self.tributes: list[tuple[int, int, int]] = []
        self.siege_tents: list[tuple] = []
        self.stances: list[tuple] = []
        self.place_fn = None
        self._wall_outcome = wall_outcome
        self._bldg_outcome = bldg_outcome
        self._construct_outcome = construct_outcome
        self._man_outcome = man_outcome

    def order(self, batch):
        out = []
        for entry in batch:
            self.orders.append(entry)
            _u, what, aim = entry
            if what in hands.TO_A_TILE:
                out.append(hands.Told("queued", spot=tuple(aim)))
            else:
                out.append(hands.Told("queued", place=1))
        return out

    def attack_wall(self, units, tile=None, owner=None, *, exact=True, **_kw):
        self.wall_calls.append({"units": list(units), "tile": tile, "owner": owner, "exact": exact})
        if self._wall_outcome is not None:
            return self._wall_outcome
        return hands.DispatchOutcome(
            ok=True,
            status="dispatched",
            reason="ok",
            art=23,
            spot=tuple(tile) if tile is not None else None,
            commands=2,
            tick=self.tick,
        )

    def attack_building(self, units, building_id, *, target_uid=None, target_kind=None, **_kw):
        self.bldg_calls.append(
            {
                "units": list(units),
                "building_id": int(building_id),
                "target_uid": target_uid,
                "target_kind": target_kind,
            }
        )
        if self._bldg_outcome is not None:
            return self._bldg_outcome
        return hands.DispatchOutcome(
            ok=True,
            status="dispatched",
            reason="ok",
            art=9,
            target=int(building_id),
            uid=int(target_uid or 0),
            commands=2,
            tick=self.tick,
        )

    def construct_siege(self, units, building_id, *, target_uid=None, target_kind=None, **_kw):
        self.construct_calls.append(
            {
                "units": list(units),
                "building_id": int(building_id),
                "target_uid": target_uid,
                "target_kind": target_kind,
            }
        )
        if self._construct_outcome is not None:
            return self._construct_outcome
        return hands.DispatchOutcome(
            ok=True,
            status="dispatched",
            reason="ok",
            art=15,
            target=int(building_id),
            uid=int(target_uid or 0),
            commands=2,
            tick=self.tick,
        )

    def man_siege(self, units, engine_unit_id, *, target_uid=None, target_kind=None, **_kw):
        self.man_calls.append(
            {
                "units": list(units),
                "engine_unit_id": int(engine_unit_id),
                "target_uid": target_uid,
                "target_kind": target_kind,
            }
        )
        if self._man_outcome is not None:
            return self._man_outcome
        return hands.DispatchOutcome(
            ok=True,
            status="dispatched",
            reason="ok",
            art=16,
            target=int(engine_unit_id),
            uid=int(target_uid or 0),
            commands=2,
            tick=self.tick,
        )

    def build(self, spec, corner):
        self.builds.append((dict(spec), tuple(corner)))
        return True

    def build_all(self, batch):
        return [True for _ in batch]

    def full_cost(self, *_a, **_kw):
        return None

    def tree_kinds(self, _read_file=None):
        return {}

    def lay(self, *_a, **_kw):
        return True

    def wall(self, *_a, **_kw):
        return True

    def mark(self, *_a, **_kw):
        return True

    def place(self, spec, around, bad, reach, fits=None, known=None):
        if self.place_fn is not None:
            return self.place_fn(spec, around, bad, reach, fits, known)
        pt = tuple(around)
        if fits is None or fits(pt):
            return pt
        return None

    def recruit(self, unit_type, count):
        self.recruits.append((int(unit_type), int(count)))
        return int(count)

    def siege_tent(self, unit_type, tile, height=None, tower=None):
        self.siege_tents.append((int(unit_type), tuple(tile), height, tower))
        return True

    def send_goods(self, receiver_slot, ware, amount, allies=None):
        self.tributes.append((int(receiver_slot), int(ware), int(amount)))
        return True

    def stance(self, unit_ids, stance_val):
        self.stances.append((list(unit_ids), stance_val))
        return True

    def sell(self, ware):
        return True

    def buy(self, ware, lots=1):
        return int(lots)

    def set_level(self, command, level):
        return True

    def weave_march(self, unit_ids, plan):
        return False


def _make_player(
    *,
    slot: int = 1,
    rules=None,
    pack_id: str | None = None,
    hands_obj=None,
    physics_priors: bool = True,
):
    rules = rules or corpus.VANILLA
    notes: list[dict] = []
    said: list[str] = []
    p = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        said.append,
        order_ticks=30,
        slot=slot,
        rules=rules,
        probe_rules=False,
        physics_priors=physics_priors,
    )
    p.slot = slot
    p.hands = hands_obj if hands_obj is not None else _RecordingHands()
    p.sat = True
    p.home = (100, 200)
    p.piles = [(104, 200)]
    p.stores = [(96, 200)]
    p.wood_at = [(104, 200)]
    p.prices = {w: float(rules.sell_unit_price(w)) for w in range(1, 25)}
    p.buying = {w: float(rules.buy_unit_price(w)) for w in range(1, 25)}
    p.types.update(corpus.schema.BUILDING_ID_BY_CODE)
    for code, bid in p.types.items():
        if bid in rules.building_costs:
            w, st, ir, pi, g = rules.building_cost(bid)
            p.cost[code] = w
            p.price[code] = {"wood": w, "stone": st, "iron": ir, "pitch": pi, "gold": g}
    p.settled = True
    p.opening = False
    p.note = lambda kind, tick, **kw: notes.append({"kind": kind, "tick": tick, **kw})
    if pack_id is not None:
        pack = load_all_personalities()[pack_id]
        p._bind_mind_pack(pack, slot=slot)
    return p, p.hands, notes, said


# ---------------------------------------------------------------------------
# 1. Astra P0.2 — Keep Doors 71/72/73 NOT Walls & Correlated Bridge Dispatch
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_p02_keep_doors_72_73_excluded_from_enemy_walls_and_terrain_walls_kept(use_ascension):
    """OpenSHC BuildingType.hpp:87-89 identifies 71/72/73 as keep doors, NOT walls.
    Injecting building types 71/72/73 (or traps 67/68) MUST NOT select them as walls,
    while real terrain wall tiles (`roads.ways.WALL`) ARE cleanly extracted."""
    p, _, _, _ = _make_player(rules=_rules_for(use_ascension))
    road_map = ways.Ways()
    road_map.logic[ways.cell((245, 200))] = ways.WALL
    road_map.logic[ways.cell((245, 201))] = ways.WALL | ways.MERLON
    road_map._rev = 1
    p.roads.map = road_map

    picture = {
        "enemies": [2],
        "keeps": {1: (100, 200), 2: (260, 200)},
    }
    listed_tbl = {
        "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
        "rows": [
            [101, 2, 71, 258, 200, 1000, 2, 9001],  # BT_KEEPDOOR_LEFT
            [102, 2, 72, 259, 200, 1000, 2, 9002],  # BT_KEEPDOOR_RIGHT
            [103, 2, 73, 260, 201, 1000, 2, 9003],  # BT_KEEPDOOR
            [104, 2, 67, 252, 200, 1000, 2, 9004],  # trap
            [105, 2, 68, 253, 200, 1000, 2, 9005],  # trap
        ],
    }
    p._extract_enemy_walls(picture, listed=listed_tbl)
    assert (245, 200) in picture["enemy_wall_tiles"][2]
    assert (245, 201) in picture["enemy_wall_tiles"][2]
    for forbidden in ((258, 200), (259, 200), (260, 201), (252, 200), (253, 200)):
        assert forbidden not in picture["enemy_wall_tiles"][2]
    assert all(w["type"] != 73 for w in picture["enemy_walls"][2])

    # Also verify with list-of-dicts format and NO terrain walls -> zero false walls!
    p.roads.map = None
    p._enemy_walls_cache = None
    p._extract_enemy_walls(
        picture,
        listed=[
            {"nr": 102, "owner": 2, "type": 72, "x": 259, "y": 200, "health": 1000},
            {"nr": 103, "owner": 2, "type": 73, "x": 260, "y": 201, "health": 1000},
        ],
    )
    assert picture["enemy_wall_tiles"][2] == []
    assert picture["enemy_walls"][2] == []


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_p02_correlated_dispatch_rejections_never_booked_in_hand_on_or_siege(use_ascension):
    """When Lua/Hands rejects wall (`attack_ground`), building (`attack_building`),
    `construct_siege`, or `man_siege` with `commands == 0` / `ok == False`, runtime MUST NOT
    book the order with Council or engineer assignment tables."""
    rules = _rules_for(use_ascension)
    rej_wall = hands.DispatchOutcome(
        ok=False, status="rejected", reason="missing_wall", art=23, commands=0, tick=1000
    )
    rej_bldg = hands.DispatchOutcome(
        ok=False, status="rejected", reason="uid_mismatch", art=9, target=55, commands=0, tick=1000
    )
    rej_construct = hands.DispatchOutcome(
        ok=False,
        status="rejected",
        reason="target_replaced",
        art=15,
        target=50,
        commands=0,
        tick=1000,
    )
    rej_man = hands.DispatchOutcome(
        ok=False, status="rejected", reason="uid_mismatch", art=16, target=80, commands=0, tick=1000
    )

    h = _RecordingHands(
        wall_outcome=rej_wall,
        bldg_outcome=rej_bldg,
        construct_outcome=rej_construct,
        man_outcome=rej_man,
    )
    p, _, notes, _ = _make_player(rules=rules, pack_id="siege_fortress", hands_obj=h)
    p._building_meta = {55: {"uid": 901, "type": 45, "owner": 2}}

    # Seed Council given entries to verify `council.forget(units)` fires on rejected dispatches!
    p.council.given[10] = ("attack_ground", (200, 300))
    p.council.given[11] = ("attack_building", 55)
    p._seat_telemetry["dispatches"] = 0

    wall_order = {
        "verb": "attack_ground",
        "mode": "strike",
        "units": [10],
        "to": (200, 300),
        "because": {"reason": "campaign_assault", "place": 2},
    }
    bldg_order = {
        "verb": "attack_building",
        "mode": "strike",
        "units": [11],
        "building": 55,
        "because": {"reason": "campaign_assault", "place": 2},
    }
    p.hand_on(1000, [wall_order, bldg_order], {10: (190, 290), 11: (191, 290)})

    assert len(h.wall_calls) == 1 and h.wall_calls[0]["exact"] is True
    assert len(h.bldg_calls) == 1
    assert h.bldg_calls[0]["target_uid"] == 901 and h.bldg_calls[0]["target_kind"] == 45
    assert 10 not in p.council.given and 11 not in p.council.given
    assert p._seat_telemetry["dispatches"] == 0
    order_notes = [n for n in notes if n["kind"] == "order"]
    assert all(n["answer"] == "refused" for n in order_notes)
    assert len(p._last_dispatch_outcomes) == 2
    assert all(o["commands"] == 0 and o["answer"] == "refused" for o in p._last_dispatch_outcomes)
    assert {o["reason"] for o in p._last_dispatch_outcomes} == {"missing_wall", "uid_mismatch"}

    # Siege engineer construct & man rejections MUST NOT book `_engineer_assigned` / `_engine_manned_assigned`!
    seen = {
        "units": {
            "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
            "rows": [
                [301, 1, facts.ENGINEER, 102, 200, 5000, 0, 7001],
                [302, 1, facts.ENGINEER, 103, 200, 5000, 0, 7002],
                [303, 1, facts.ENGINEER, 104, 200, 5000, 0, 7003],
                [304, 1, facts.ENGINEER, 105, 200, 5000, 0, 7004],
                [80, 1, facts.BALLISTA, 110, 200, 5000, 6, 901],
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
            "rows": [
                [50, 1, corpus.schema.BT_CATAPULT, 108, 200, 500, 1, 901],
            ],
        },
    }
    pic = {
        "tick": 3000,
        "home": (100, 200),
        "keeps": {1: (100, 200), 2: (260, 200)},
        "enemies": [2],
        "gold": 2000,
        "wood": 200,
        "stone": 100,
        "idle_peasants": 10,
        "buildings": {
            facts.POST_TYPE: 1,
            facts.ENGINEERS_GUILD_TYPE: 1,
            corpus.schema.BT_CATAPULT: 1,
        },
        "units": {facts.ENGINEER: 4, facts.BALLISTA: 1},
        "goods": {works.WOOD: 200, works.STONE: 100, works.IRON: 20},
        "fortress_towers": [],
        "enemy_walls": {2: [{"x": 250, "y": 200}]},
    }
    mind_b = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike", params={"primary_role": "siege_breach"}
        )
    )
    actions = p.manage_siege_production(3000, {"tick": 3000, "players": []}, pic, mind_b, seen=seen)
    assert "construct_siege" not in actions
    assert "man_siege" not in actions
    assert len(h.construct_calls) == 1
    assert h.construct_calls[0]["target_uid"] == 901
    assert h.construct_calls[0]["target_kind"] == corpus.schema.BT_CATAPULT
    assert len(h.man_calls) == 1
    assert h.man_calls[0]["target_uid"] == 901
    assert h.man_calls[0]["target_kind"] == facts.BALLISTA
    assert p._engineer_assigned == {}
    assert p._engine_manned_assigned == {}


# ---------------------------------------------------------------------------
# 2. Astra P0.3 — Portable Shields Restored & Stationary Trebuchet Reach Check
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_p03_portable_shield_restored_in_snapshot_produces_screen_order_192_200(use_ascension):
    """Exact Astra P0.3 repro:
    Snapshot with Portable Shield #1 (`type=60`) at `(180,200)`, Catapult #2 (`type=39`) at
    `(190,200)`, and hostile Archer #3 (`type=22`) at `(205,200)` populates `picture['my']`,
    `picture['places']`, `picture['positions']`, `picture['kinds']` and emits shield screen
    order for shield #1 to `(192,200)`! Siege Tower (`58`) is also preserved."""
    rules = _rules_for(use_ascension)
    p, h, _, _ = _make_player(slot=1, rules=rules, pack_id="siege_fortress")

    units_table = {
        "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
        "rows": [
            [1, 1, facts.PORTABLE_SHIELD, 180, 200, 10000, 0, 5001],
            [2, 1, facts.CATAPULT, 190, 200, 10000, 0, 5002],
            [4, 1, facts.SIEGE_TOWER, 184, 200, 15000, 0, 5004],
            [3, 2, facts.ARCHER, 205, 200, 5000, 0, 5003],
        ],
    }
    # Verify delegation to pure `snapshot_rows`
    assert list(p._iter_unit_rows(units_table)) == list(snapshot_rows.iter_unit_rows(units_table))

    picture = {
        "me": 1,
        "tick": 5000,
        "blind": False,
        "home": (100, 200),
        "keeps": {1: (100, 200), 2: (220, 200)},
        "enemies": [2],
        "allies": [],
        "gold": 1000,
        "wood": 100,
        "stone": 50,
        "army": {"melee": [], "ranged": [], "raiders": []},
        "positions": {},
        "kinds": {},
        "idle": [],
        "hostile": {3: (205, 200)},
        "hostile_kinds": {3: facts.ARCHER},
        "hostile_owners": {3: 2},
        "threats": {},
        "approaching": {},
        "defence": {2: 1},
        "defence_kinds": {2: {facts.ARCHER: 1}},
        "lords_health": {1: 50000, 2: 50000},
        "enemy_lords": {},
        "lord_tiles": {2: (220, 200)},
        "blocked": [],
    }
    p._extract_own_siege(picture, units_table)

    # Portable Shield (60) & Siege Tower (58) restored cleanly into my / places / positions / kinds!
    assert picture["positions"][1] == (180, 200)
    assert picture["places"][1] == (180, 200)
    assert picture["kinds"][1] == facts.PORTABLE_SHIELD
    assert 1 in picture["my"] and picture["my"][1]["type"] == facts.PORTABLE_SHIELD
    assert picture["positions"][4] == (184, 200)
    assert picture["kinds"][4] == facts.SIEGE_TOWER
    assert picture["positions"][2] == (190, 200)
    assert picture["kinds"][2] == facts.CATAPULT

    # Direct `plan_live_shield_orders` AND full `Player.lead()` produce exact screen order (192, 200)!
    plans = siege.plan_live_shield_orders(
        picture, rules=rules, fight=p._live_fight(), target_slot=2
    )
    assert len(plans) == 1
    assert plans[0].shield_id == 1
    assert plans[0].destination == (192, 200)

    p.lead({"tick": 5000}, picture)
    shield_moves = [entry for entry in h.orders if entry[0] == [1] and entry[1] in hands.TO_A_TILE]
    assert len(shield_moves) == 1
    assert tuple(shield_moves[0][2]) == (192, 200)


@pytest.mark.parametrize(
    ("use_ascension", "out_of_range_tile", "in_range_tile"),
    [
        (False, (238, 200), (232, 200)),  # Vanilla max=85: dist 88 refused, dist 82 accepted!
        (True, (222, 200), (214, 200)),  # Ascension max=68: dist 72 refused, dist 64 accepted!
    ],
)
def test_w13d_p03_stationary_trebuchet_refuses_out_of_range_site_and_accepts_in_range(
    use_ascension, out_of_range_tile, in_range_tile
):
    """Exact Astra P0.3 stationary Trebuchet repro:
    Target `(150,200)`, 10 unavailable sites forcing placement search to distance 88 (Vanilla)
    or distance 72 (Ascension) -> MUST REFUSE placement of mapper 191 (`BT_TREBUCHET`), while
    an in-range site (82 Vanilla / 64 Ascension) IS placed cleanly."""
    rules = _rules_for(use_ascension)
    h = _RecordingHands()
    p, _, _, _ = _make_player(slot=1, rules=rules, pack_id="siege_fortress", hands_obj=h)
    p.home = (260, 200)

    # Case 1: 10 unavailable sites force `hands.place` to propose out-of-range site (e.g. (238,200), dist=88)
    def _place_returns_oob(_spec, _around, _bad, _reach, fits, _known):
        # Even if a bridge/place returns an out-of-range tile ignoring `fits`, final revalidation refuses!
        return out_of_range_tile

    h.place_fn = _place_returns_oob
    pic_base = {
        "tick": 4000,
        "home": (260, 200),
        "keeps": {1: (260, 200), 2: (150, 200)},
        "enemies": [2],
        "gold": 2500,
        "wood": 200,
        "stone": 120,
        "idle_peasants": 12,
        "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
        "units": {facts.ENGINEER: 6, facts.CATAPULT: 2, facts.PORTABLE_SHIELD: 2},
        "goods": {works.WOOD: 200, works.STONE: 120, works.IRON: 40},
        "fortress_towers": [],
        "enemy_fortifications": {
            2: [
                {"nr": 1, "type": facts.TOWER_SQUARE_TYPE, "x": 150, "y": 200, "hp": 1600},
                {"nr": 2, "type": facts.TOWER_ROUND_TYPE, "x": 150, "y": 200, "hp": 2000},
            ]
        },
        "enemy_walls": {2: [{"x": 150, "y": 200}]},
    }
    mind_b = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike", params={"primary_role": "siege_breach"}
        )
    )
    actions_oob = p.manage_siege_production(
        4000, {"tick": 4000, "players": []}, dict(pic_base), mind_b
    )
    assert "trebuchet_tent" not in actions_oob
    assert not any(spec.get("mapper") == facts.M_MAPPER_TREBUCHET for spec, _ in h.builds)
    assert p._last_siege_refusal is not None
    assert p._last_siege_refusal["reason"] == "trebuchet_out_of_range"
    assert p._last_siege_refusal["place"] == out_of_range_tile

    # Also verify `_find_siege_site` `fits` callback itself rejects `out_of_range_tile` and accepts `in_range_tile`!
    seen_fits = {}

    def _place_checks_fits(_spec, _around, _bad, _reach, fits, _known):
        seen_fits["oob"] = fits(out_of_range_tile)
        seen_fits["ok"] = fits(in_range_tile)
        return in_range_tile if seen_fits["ok"] else None

    h.place_fn = _place_checks_fits
    h.builds.clear()
    actions_ok = p.manage_siege_production(
        4040, {"tick": 4040, "players": []}, dict(pic_base, tick=4040), mind_b
    )
    assert seen_fits == {"oob": False, "ok": True}
    assert "trebuchet_tent" in actions_ok
    assert any(
        spec.get("mapper") == facts.M_MAPPER_TREBUCHET and corner == in_range_tile
        for spec, corner in h.builds
    )


# ---------------------------------------------------------------------------
# 3. Astra P0.4 — Read-Only Announcements, Shared Replan & Populated Latency
# ---------------------------------------------------------------------------


def test_w13d_p04_readonly_announcements_shared_replan_and_early_damage_guard():
    """Verify:
    1. `plays()` / `announce()` is strictly read-only (`read_only=True` or cached plan).
    2. `lead()` + `raise_men()` on the same tick share the memoized strategic calculation.
    3. `struck_unseen()` skips hostile scans when zero houses took damage."""
    p, _, _, _ = _make_player(slot=1, rules=corpus.VANILLA, pack_id="assassin_raider")

    # 1. Read-only announcements:
    # 1a. Real `Strikes.offer` with `planned=None` & `_plan_memo=None` triggers ZERO fresh replans!
    choose_replan_calls = [0]
    orig_choose_0 = p.council.strikes.aims.choose

    def _fail_replan(*a, **kw):
        choose_replan_calls[0] += 1
        return orig_choose_0(*a, **kw)

    p.council.strikes.aims.choose = _fail_replan
    p.council.strikes.planned = None
    p.council.strikes._plan_memo = None
    pic = {
        "tick": 3000,
        "me": 1,
        "home": (100, 200),
        "keeps": {1: (100, 200), 2: (260, 200)},
        "enemies": [2],
        "army": {"melee": [10], "ranged": [11], "raiders": []},
        "positions": {10: (102, 200), 11: (103, 200)},
        "kinds": {10: facts.ASSASSIN, 11: facts.ARCHER},
        "hostile": {},
    }
    guard_order = {
        "verb": "move",
        "mode": "guard",
        "units": [10],
        "to": (100, 200),
        "because": {"reason": "guard_home", "place": 1},
    }
    line0 = p.plays(3000, "guard", guard_order, pic)
    assert "stehen Wache am Bergfried" in line0
    assert choose_replan_calls[0] == 0
    p.council.strikes.aims.choose = orig_choose_0

    # 1b. When `planned` IS cached, `plays()` reads it directly with ZERO `offer()` calls!
    offer_calls: list[dict] = []
    orig_offer = p.council.strikes.offer

    def _spy_offer(s, *, read_only=False):
        offer_calls.append({"read_only": read_only})
        return (2, 12, "lord")

    p.council.strikes.offer = _spy_offer
    fake_plan = SimpleNamespace(men=12, more=SimpleNamespace(enemy=2, what="lord"))
    p.council.strikes.planned = (3000, 0, fake_plan)
    line2 = p.plays(3000, "guard", guard_order, pic)
    assert "Meuchelmörder" in line2
    assert offer_calls == []

    # 1c. Custom monkeypatched `offer` (e.g. `test_run.py:waits_for`) is called with `read_only=True`!
    p.council.strikes.planned = None
    p.council.strikes._plan_memo = None
    line = p.plays(3000, "guard", guard_order, pic)
    assert "Meuchelmörder" in line
    assert offer_calls == [{"read_only": True}]
    p.council.strikes.offer = orig_offer

    # 2. Shared strategic replan between `lead()` and `raise_men()` on the same tick
    road = ways.Ways()
    for y in range(85, 220):
        base = (y + 2) * ways.WIDE + 2
        for x in range(85, 275):
            c = base + x
            road.logic[c] = 0x8000
            road.height[c] = 8
    for y in range(86, 219):
        base = (y + 2) * ways.WIDE + 2
        for x in range(86, 274):
            road.link[base + x] = 0xFF
    road._rev = 1
    lines = cover.Lines(road)
    scene_obj = cover.Scene(lines, {}, {}, (), [(260, 200)], place=1)
    choose_calls = [0]
    orig_choose = p.council.strikes.aims.choose

    def _count_choose(*a, **kw):
        choose_calls[0] += 1
        return orig_choose(*a, **kw)

    p.council.strikes.aims.choose = _count_choose
    p.council.strikes.planned = None
    p.council.strikes._plan_memo = None

    s_full = {
        "me": 1,
        "tick": 3200,
        "blind": False,
        "home": (100, 200),
        "keeps": {1: (100, 200), 2: (260, 200)},
        "enemies": [2],
        "allies": [],
        "teams": {1: 1, 2: 2},
        "gold": 2000,
        "wood": 150,
        "stone": 60,
        "food": 100,
        "population": 40,
        "housing": 48,
        "popularity": 80,
        "tax_level": 4,
        "rations": 2,
        "goods": {works.WOOD: 150, works.STONE: 60, works.FRUIT: 100},
        "buildings": {facts.POST_TYPE: 1, facts.MARKET_TYPE: 1, facts.GRANARY_TYPE: 1},
        "units": {facts.LORD: 1, facts.ASSASSIN: 4, facts.PEASANT: 12},
        "army": {"melee": [10, 11, 12, 13], "ranged": [], "raiders": []},
        "positions": {10: (102, 200), 11: (103, 200), 12: (104, 200), 13: (105, 200)},
        "kinds": {10: facts.ASSASSIN, 11: facts.ASSASSIN, 12: facts.ASSASSIN, 13: facts.ASSASSIN},
        "health": {10: 15000, 11: 15000, 12: 15000, 13: 15000},
        "idle": [10, 11, 12, 13],
        "fights": {},
        "goes": {},
        "at_ease": set(),
        "strolls": set(),
        "unsent": [],
        "recruits": [],
        "busy_peasants": 0,
        "waiting_peasants": 12,
        "idle_peasants": 12,
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "approaching": {},
        "approaching_kinds": {},
        "defence": {2: 0},
        "defence_kinds": {2: {}},
        "field": {2: 0},
        "field_kinds": {2: {}},
        "bands": [],
        "houses": {},
        "claimed": {},
        "estate": [],
        "mine": {},
        "doors": {},
        "struck_lately": [],
        "posted": (),
        "lords_health": {1: 50000, 2: 50000},
        "lords_full": {1: 50000, 2: 50000},
        "enemy_lords": {2: 900},
        "lord_tiles": {2: (260, 200)},
        "own_lord": ((100, 200), 50000),
        "lord_unit": {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 200, "health": 50000},
        "means": {"gold": 2000, "income": 0.5, "fire": 12, "arrivals": 50, "open": 0, "jobs": 0.0},
        "his_assassins": {},
        "opens": set(),
        "spades": [],
        "fills": False,
        "stake": 3000,
        "homes": {},
        "camps": {},
        "scene": lambda: scene_obj,
    }
    goods_3200 = [0] * 24
    goods_3200[1] = 150
    goods_3200[3] = 60
    goods_3200[12] = 100
    goods_3200[14] = 2000
    view_3200 = {
        "tick": 3200,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "population": 40,
                "housing": 48,
                "popularity": 8000,
                "tax_level": 4,
                "rations": 2,
                "goods": goods_3200,
            }
        ],
        "units": {"1:55": 1, "1:73": 4, "1:1": 12},
        "buildings": {"1:8": 1, "1:19": 1, "1:26": 1},
        "workers": {},
    }
    p.lead(view_3200, s_full)
    calls_after_lead = choose_calls[0]
    p.raise_men(view_3200, s_full)
    assert choose_calls[0] == calls_after_lead, (
        f"raise_men() redundantly recomputed aims.choose() ({calls_after_lead} -> {choose_calls[0]})!"
    )

    # 3. Positive-damage early guard in `struck_unseen` (zero hostile distance scans on undamaged houses!)
    rng = random.Random(7)
    b_rows = [
        [i + 1, 1, 32, 100 + (i % 10) * 4, 200 + (i // 10) * 4, 500, 2, 1000 + i]
        for i in range(100)
    ]
    listed = {
        "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
        "rows": b_rows,
    }

    class _CountingHostiles(dict):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.value_reads = 0

        def values(self):
            self.value_reads += 1
            return super().values()

    hostiles = _CountingHostiles(
        {1000 + i: (250 + rng.randint(-40, 40), 200 + rng.randint(-40, 40)) for i in range(742)}
    )
    pic_su = {"home": (100, 200), "hostile": hostiles}
    p.struck_unseen(1000, pic_su, listed)
    hostiles.value_reads = 0
    assert p.struck_unseen(1040, pic_su, listed) is None
    assert hostiles.value_reads == 0, "Undamaged houses must NEVER scan picture['hostile']!"

    # When 1 house actually takes assassin blow damage, hostile check runs once and detects it!
    b_rows_dmg = [list(r) for r in b_rows]
    b_rows_dmg[0][5] = 500 - army.strike.assassin.BLOW
    listed_dmg = {"columns": listed["columns"], "rows": b_rows_dmg}
    res_su = p.struck_unseen(1080, pic_su, listed_dmg)
    assert res_su is not None and res_su[0] == (100, 200)
    assert hostiles.value_reads == 1


@pytest.mark.timeout(120)
@pytest.mark.parametrize("use_ascension", [False, True])
@pytest.mark.parametrize(
    ("label", "n_units", "n_buildings", "n_enemies"),
    [
        ("1v1_800u_400b", 800, 400, 1),
        ("FFA8_1500u_800b", 1500, 800, 7),
    ],
)
def test_w13d_p04_populated_1v1_and_ffa8_player_step_fast(
    label, n_units, n_buildings, n_enemies, use_ascension
):
    """Populated late-game 1v1 (800u/400b) and FFA8 (1500u/800b) `Player.step()` finish fast
    across an extended 10-step window crossing tick 12,400+ (both Vanilla & Ascension) with
    zero multi-second raid-wave stalls."""
    road = ways.Ways()
    for y in range(60, 340):
        base = (y + 2) * ways.WIDE + 2
        for x in range(60, 340):
            c = base + x
            road.logic[c] = 0x8000
            road.height[c] = 8
    for y in range(61, 339):
        base = (y + 2) * ways.WIDE + 2
        for x in range(61, 339):
            road.link[base + x] = 0xFF
    road._rev = 1

    rng = random.Random(1337)
    keeps = {1: (100, 200)}
    for e in range(2, 2 + n_enemies):
        keeps[e] = (
            max(80, min(320, 140 + (e * 37) % 180)),
            max(80, min(320, 90 + (e * 47) % 210)),
        )
    unit_cols = [
        "number",
        "owner",
        "type",
        "x",
        "y",
        "state",
        "walk_x",
        "walk_y",
        "health",
        "melee_target",
        "uid",
    ]
    u_rows = []
    nr = 1
    for sl, (kx, ky) in keeps.items():
        u_rows.append([nr, sl, facts.LORD, kx, ky, 0, kx, ky, 50000, 0, 10000 + nr])
        nr += 1
    per_seat = max(1, (n_units - len(keeps)) // len(keeps))
    utypes = [
        facts.ARAB_SWORDSMAN,
        facts.ARAB_ARCHER,
        facts.HORSE_ARCHER,
        facts.CROSSBOWMAN,
        facts.SWORDSMAN,
    ]
    for sl, (kx, ky) in keeps.items():
        for i in range(per_seat):
            ut = facts.ASSASSIN if (sl == 1 and i < 6) else utypes[i % len(utypes)]
            ux = max(70, min(330, kx + rng.randint(-28, 28)))
            uy = max(70, min(330, ky + rng.randint(-28, 28)))
            u_rows.append([nr, sl, ut, ux, uy, 0, ux, uy, 10000, 0, 10000 + nr])
            nr += 1
    b_cols = ["number", "owner", "type", "x", "y", "health", "state", "uid"]
    b_rows = []
    bnr = 1
    btypes = [3, 32, 33, 1, 12, 20, 5, 77, 46]
    per_seat_b = max(1, n_buildings // len(keeps))
    for sl, (kx, ky) in keeps.items():
        b_rows.append([bnr, sl, 41, kx, ky, 2000, 2, 50000 + bnr])
        bnr += 1
        b_rows.append([bnr, sl, 8, kx + 6, ky, 500, 2, 50000 + bnr])
        bnr += 1
        b_rows.append([bnr, sl, 26, kx - 6, ky, 500, 2, 50000 + bnr])
        bnr += 1
        for i in range(per_seat_b):
            bt = btypes[i % len(btypes)]
            bx = max(70, min(330, kx + rng.randint(-30, 30)))
            by = max(70, min(330, ky + rng.randint(-30, 30)))
            b_rows.append([bnr, sl, bt, bx, by, 500, 2, 50000 + bnr])
            bnr += 1
    players = []
    for sl in keeps:
        goods = [0] * 24
        goods[14] = 3000
        goods[1] = 150
        goods[3] = 80
        goods[12] = 100
        players.append(
            {
                "slot": sl,
                "team": 0 if n_enemies > 1 else sl,
                "human_entry": 1 if sl == 1 else -1,
                "current_ai": 0 if sl == 1 else sl,
                "ai_type": 0 if sl == 1 else sl + 1,
                "popularity": 8000,
                "pop_food": 400,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fear": 0,
                "pop_crowding": 0,
                "pop_fair": 0,
                "pop_tax": 0,
                "population": 80,
                "housing": 96,
                "tax_level": 4,
                "rations": 2,
                "goods": goods,
            }
        )
    u_counts: dict[str, int] = {}
    for r in u_rows:
        k = f"{r[1]}:{r[2]}"
        u_counts[k] = u_counts.get(k, 0) + 1
    b_counts: dict[str, int] = {}
    for r in b_rows:
        k = f"{r[1]}:{r[2]}"
        b_counts[k] = b_counts.get(k, 0) + 1
    view = {
        "view": 14,
        "tick": 12000,
        "seed": 42,
        "map": "Bench",
        "players": players,
        "units": u_counts,
        "buildings": b_counts,
    }
    seen = {
        "tick": 12000,
        "due": False,
        "units": {"columns": unit_cols, "rows": u_rows},
        "buildings": {"columns": b_cols, "rows": b_rows},
    }
    rules = _rules_for(use_ascension)
    p, _, _, _ = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.castles = dict(keeps)
    p.roads.map = road
    p.roads.lines = cover.Lines(road)
    p.roads.read_at = {None: 12000, **{tuple(k): 12000 for k in keeps.values()}}
    p.look = lambda v, _s=seen: (dict(_s, tick=v["tick"]), None)
    p.located = lambda _v: True
    p.supplied = lambda _v: True
    p.seated = lambda _v: True
    p.fits = lambda _v: True
    p.came_in = lambda _v: False
    p.last = dict(view, tick=11960)
    # Warm up cold replan and initial route table population before timing 10 steady ticks
    # (ticks 12,120..12,480, explicitly crossing the tick 12,400 periodic replan!).
    try:
        for w_idx in range(3):
            p.step(dict(view, tick=12000 + w_idx * 40))
        times = []
        for idx in range(3, 13):
            t0 = time.perf_counter()
            p.step(dict(view, tick=12000 + idx * 40))
            times.append((time.perf_counter() - t0) * 1000.0)
    finally:
        p.mason.cancel()
    tag = f"{label}_{'Ascension' if use_ascension else 'Vanilla'}"
    budget_ms = 4000.0 if os.environ.get("SAMURAI_DISABLE_NATIVE") == "1" else 1000.0
    assert sorted(times)[len(times) // 2] < budget_ms, (
        f"{tag} median Player.step() too slow: {times} ms"
    )
    assert max(times) < budget_ms, f"{tag} worst-case Player.step() stall: {times} ms"


# ---------------------------------------------------------------------------
# 4. Astra P1.2 — Exact Tower Footprint / Authoritative ID Occupancy
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_p12_adjacent_towers_independently_mountable_with_exact_footprint(use_ascension):
    """Exact Astra P1.2 repro:
    Three adjacent 6x6 Square Towers at `(189,164)`, `(189,170)`, `(189,176)` with a Ballista
    at `(192,167)` on Tower `(189,164)` MUST NOT mark `(189,170)` or `(189,176)` occupied!"""
    rules = _rules_for(use_ascension)
    h = _RecordingHands()
    p, _, _, _ = _make_player(slot=1, rules=rules, pack_id="siege_fortress", hands_obj=h)

    t1 = {
        "id": 10,
        "tile": (189, 164),
        "type": facts.TOWER_SQUARE_TYPE,
        "attached": True,
        "state": 2,
    }
    t2 = {
        "id": 11,
        "tile": (189, 170),
        "type": facts.TOWER_SQUARE_TYPE,
        "attached": True,
        "state": 2,
    }
    t3 = {
        "id": 12,
        "tile": (189, 176),
        "type": facts.TOWER_SQUARE_TYPE,
        "attached": True,
        "state": 2,
    }

    seen = {
        "units": {
            "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
            "rows": [
                [80, 1, facts.BALLISTA, 192, 167, 5000, 0, 9100],
            ],
        }
    }
    assert p._tower_has_mounted_engine(t1, seen) is True
    assert p._tower_has_mounted_engine(t2, seen) is False
    assert p._tower_has_mounted_engine(t3, seen) is False

    # Authoritative tower_id takes precedence cleanly over coordinates
    pic_auth = {
        "own_tower_engines": [
            {"nr": 81, "type": facts.BALLISTA, "x": 192, "y": 167, "tower_id": 11}
        ]
    }
    assert p._tower_has_mounted_engine(t1, None, pic_auth) is False
    assert p._tower_has_mounted_engine(t2, None, pic_auth) is True
    assert p._tower_has_mounted_engine(t3, None, pic_auth) is False

    # End-to-end `manage_siege_production`: mounts ballistas on BOTH Tower 11 and Tower 12!
    pic = {
        "tick": 5000,
        "home": (180, 170),
        "keeps": {1: (180, 170), 2: (280, 170)},
        "enemies": [2],
        "gold": 2000,
        "wood": 200,
        "stone": 120,
        "idle_peasants": 12,
        "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
        "units": {facts.ENGINEER: 6, facts.BALLISTA: 1},
        "goods": {works.WOOD: 200, works.STONE: 120, works.IRON: 40},
        "fortress_towers": [t1, t2, t3],
        "enemy_walls": {},
    }
    mind_b = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="hold_and_build", params={"primary_role": "siege_breach"}
        )
    )
    act1 = p.manage_siege_production(
        5000, {"tick": 5000, "players": []}, dict(pic), mind_b, seen=seen
    )
    assert "tower_ballista" in act1
    act2 = p.manage_siege_production(
        5040, {"tick": 5040, "players": []}, dict(pic, tick=5040), mind_b, seen=seen
    )
    assert "tower_ballista" in act2
    mounted_tower_ids = {t_id for _ut, _tile, _h, t_id in h.siege_tents}
    assert mounted_tower_ids == {11, 12}


# ---------------------------------------------------------------------------
# 5. Opus #1, #2, #3, #6 Runtime Wiring (Vanilla 1.41 & Ascension 1.2.0)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_opus1_runtime_ffa_weak_plus_strong_commits_target_slot_and_passes_rules(
    use_ascension,
):
    """Runtime FFA weak+strong+strong: `_build_mind_context` passes `rules=self.rules`,
    Mind commits against weak neighbor `target_slot=2`, and `lead()` -> `Council` targets seat 2!"""
    rules = _rules_for(use_ascension)
    p, _, _, _ = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (80, 200)
    sw_hp = int((rules.unit_health or {}).get(facts.SWORDSMAN, 18000))
    ar_hp = int((rules.unit_health or {}).get(facts.ARCHER, 5000))
    full_lord = int(p._live_fight()["health"].get(army.LORD, 50000))

    own_sw = list(range(100, 122))
    own_ar = list(range(130, 148))
    e2_ar = list(range(200, 205))
    e3_sw = list(range(300, 380))
    e4_sw = list(range(400, 480))

    visible_units = [
        {
            "nr": 1,
            "owner": 1,
            "type": facts.LORD,
            "x": 80,
            "y": 200,
            "health": full_lord,
            "state": 0,
        },
        {
            "nr": 2,
            "owner": 2,
            "type": facts.LORD,
            "x": 200,
            "y": 120,
            "health": full_lord,
            "state": 0,
        },
        {
            "nr": 3,
            "owner": 3,
            "type": facts.LORD,
            "x": 310,
            "y": 120,
            "health": full_lord,
            "state": 0,
        },
        {
            "nr": 4,
            "owner": 4,
            "type": facts.LORD,
            "x": 310,
            "y": 300,
            "health": full_lord,
            "state": 0,
        },
        *[
            {
                "nr": nr,
                "owner": 1,
                "type": facts.SWORDSMAN,
                "x": 84,
                "y": 200,
                "health": sw_hp,
                "state": 0,
            }
            for nr in own_sw
        ],
        *[
            {
                "nr": nr,
                "owner": 1,
                "type": facts.ARCHER,
                "x": 82,
                "y": 200,
                "health": ar_hp,
                "state": 0,
            }
            for nr in own_ar
        ],
        *[
            {
                "nr": nr,
                "owner": 2,
                "type": facts.ARCHER,
                "x": 202,
                "y": 120,
                "health": ar_hp,
                "state": 0,
            }
            for nr in e2_ar
        ],
        *[
            {
                "nr": nr,
                "owner": 3,
                "type": facts.SWORDSMAN,
                "x": 312,
                "y": 120,
                "health": sw_hp,
                "state": 0,
            }
            for nr in e3_sw
        ],
        *[
            {
                "nr": nr,
                "owner": 4,
                "type": facts.SWORDSMAN,
                "x": 312,
                "y": 300,
                "health": sw_hp,
                "state": 0,
            }
            for nr in e4_sw
        ],
    ]
    view = {
        "tick": 5000,
        "players": [
            {
                "slot": 1,
                "team": 0,
                "gold": 2500,
                "wood": 150,
                "stone": 80,
                "food": 100,
                "population": 60,
                "housing": 72,
                "popularity": 80,
                "tax_level": 4,
                "rations": 2,
                "goods": {works.WOOD: 150, works.STONE: 80, works.FRUIT: 100},
            },
            {"slot": 2, "team": 0},
            {"slot": 3, "team": 0},
            {"slot": 4, "team": 0},
        ],
        "buildings": {"1:41": 1, "1:8": 1, "2:41": 1, "3:41": 1, "4:41": 1},
    }
    picture = {
        "me": 1,
        "tick": 5000,
        "blind": False,
        "home": (80, 200),
        "keeps": {1: (80, 200), 2: (200, 120), 3: (310, 120), 4: (310, 300)},
        "enemies": [2, 3, 4],
        "allies": [],
        "teams": {1: 0, 2: 0, 3: 0, 4: 0},
        "gold": 2500,
        "wood": 150,
        "stone": 80,
        "food": 100,
        "population": 60,
        "housing": 72,
        "popularity": 80,
        "weekly_change_without_tax": 0.0,
        "tax_level": 4,
        "rations": 2,
        "goods": {works.WOOD: 150, works.STONE: 80, works.FRUIT: 100},
        "buildings": {41: 1, 8: 1},
        "units": {facts.LORD: 1, facts.SWORDSMAN: len(own_sw), facts.ARCHER: len(own_ar)},
        "army": {"melee": list(own_sw), "ranged": list(own_ar), "raiders": []},
        "positions": {u["nr"]: (u["x"], u["y"]) for u in visible_units},
        "kinds": {u["nr"]: u["type"] for u in visible_units},
        "health": {u["nr"]: u["health"] for u in visible_units},
        "idle": list(own_sw) + list(own_ar),
        "hostile": {u["nr"]: (u["x"], u["y"]) for u in visible_units if u["owner"] != 1},
        "hostile_kinds": {u["nr"]: u["type"] for u in visible_units if u["owner"] != 1},
        "hostile_owners": {u["nr"]: u["owner"] for u in visible_units if u["owner"] != 1},
        "threats": {},
        "approaching": {},
        "defence": {2: len(e2_ar), 3: len(e3_sw), 4: len(e4_sw)},
        "defence_kinds": {
            2: {facts.ARCHER: len(e2_ar)},
            3: {facts.SWORDSMAN: len(e3_sw)},
            4: {facts.SWORDSMAN: len(e4_sw)},
        },
        "field": {2: 0, 3: 0, 4: 0},
        "field_kinds": {2: {}, 3: {}, 4: {}},
        "lords_health": {1: full_lord, 2: full_lord, 3: full_lord, 4: full_lord},
        "lords_full": {1: full_lord, 2: full_lord, 3: full_lord, 4: full_lord},
        "enemy_lords": {2: 2, 3: 3, 4: 4},
        "lord_tiles": {1: (80, 200), 2: (200, 120), 3: (310, 120), 4: (310, 300)},
        "own_lord": ((80, 200), full_lord),
        "blocked": [],
    }
    ctx = p._build_mind_context(picture, view=view)
    assert ctx.rules is rules
    bundle = p._evaluate_mind(view, picture, visible_units)
    assert bundle is not None
    assert bundle.military_intent.params["commit_attack"] is True
    assert bundle.military_intent.params["target_slot"] == 2

    p.lead(view, picture)
    assert p.council.trouble == []
    assert p.pictured.get("target_slot") == 2
    assert p.council._campaign_target == 2


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_opus2_runtime_garrison_filters_cavalry_and_unreachable_walls(use_ascension):
    """`Player.garrison_fortifications` passes `unit_kinds` & reachable `climbable_walls` so
    Horse Archers (`74`) and Knights (`28`) NEVER climb towers/walls and isolated wall islands
    are NEVER garrisoned."""
    p, _, _, _ = _make_player(slot=1, rules=_rules_for(use_ascension))
    gates = [{"id": 10, "tile": (200, 195), "type": facts.GATEHOUSE_SMALL_TYPE}]
    towers = [
        {
            "id": 20,
            "tile": (194, 195),
            "type": facts.TOWER_SQUARE_TYPE,
            "attached": True,
            "capacity": 4,
        }
    ]
    all_walls = [(205, 195), (206, 195), (230, 195), (231, 195)]
    pic = {
        "home": (200, 215),
        "keeps": {1: (200, 215), 2: (260, 195)},
        "enemies": [2],
        "army": {
            "ranged": [101, 102, 103, 104, 105, 106, 107, 108],
            "melee": [201, 202, 203, 204],
            "raiders": [],
        },
        "kinds": {
            101: facts.HORSE_ARCHER,
            102: facts.HORSE_ARCHER,
            103: facts.ARAB_ARCHER,
            104: facts.ARAB_ARCHER,
            105: facts.CROSSBOWMAN,
            106: facts.CROSSBOWMAN,
            107: facts.SLINGER,
            108: facts.ARCHER,
            201: facts.KNIGHT,
            202: facts.KNIGHT,
            203: facts.SWORDSMAN,
            204: facts.ARAB_SWORDSMAN,
        },
        "positions": {nr: (200, 215) for nr in (*range(101, 109), *range(201, 205))},
        "fortress_walls": all_walls,
    }
    orders = p.garrison_fortifications(
        2000,
        pic,
        gatehouses=gates,
        towers=towers,
        wall_positions=all_walls,
        assassin_threat=True,
        dispatch=False,
    )
    assigned = {uid for o in orders for uid in o.unit_ids}
    assert not ({101, 102, 201, 202} & assigned), "Cavalry must NEVER be garrisoned!"
    wall_dests = {o.destination for o in orders if o.role == "wall_garrison"}
    assert (230, 195) not in wall_dests and (231, 195) not in wall_dests
    assert wall_dests <= {(205, 195), (206, 195)}


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_opus3_runtime_barracks_role_and_defense_matchup_choosers(use_ascension):
    """Opus #3 runtime wiring:
    1. `_maybe_recruit_euro` vs 30 Macemen with all weapons stocked picks Swordsmen (27), NOT Crossbowmen (23)!
    2. `_resolve_role_merc_unit("heavy_melee", ..., allow_barracks=True)` under Ascension 1.2.0
       adapts to 140g Arab Swordsman by picking European Barracks heavy melee when stocked!
    3. Defense recruitment (`raise_men` -> `army.needs` -> `army.cheapest`) uses `include_all_mercs=True`
       and `near_own_wooden` so Slingers (72) counter Slaves while Fire Throwers stay safe."""
    rules = _rules_for(use_ascension)
    p, h, _, _ = _make_player(slot=1, rules=rules, pack_id="sovereign")
    all_weapons = {
        facts.WARE_RT["BOWS"]: 30,
        facts.WARE_RT["CROSSBOWS"]: 30,
        facts.WARE_RT["SPEARS"]: 30,
        facts.WARE_RT["PIKES"]: 30,
        facts.WARE_RT["MACES"]: 30,
        facts.WARE_RT["SWORDS"]: 30,
        facts.WARE_RT["LEATHER_ARMOR"]: 30,
        facts.WARE_RT["IRON_ARMOR"]: 30,
    }
    full_buildings = {
        facts.POST_TYPE: 1,
        facts.BARRACKS_TYPE: 1,
        facts.ARMOURY_TYPE: 1,
        facts.STABLES_TYPE: 1,
        facts.MARKET_TYPE: 1,
        facts.GRANARY_TYPE: 1,
    }
    pic_mace = {
        "tick": 3500,
        "home": (100, 200),
        "enemies": [2],
        "gold": 2000,
        "buildings": full_buildings,
        "goods": all_weapons,
        "units": {facts.LORD: 1},
        "available_horses": 10,
        "approaching_kinds": {2: {facts.MACEMAN: 30}},
        "defence_kinds": {2: {}},
        "field_kinds": {2: {facts.MACEMAN: 30}},
        "means": {"income": 1.0},
    }
    assert p._maybe_recruit_euro(3500, pic_mace, free=15) is True
    assert h.recruits and h.recruits[0][0] == facts.SWORDSMAN

    # Role chooser under Ascension 1.2.0 adapts away from 140g Arab Swordsman to Euro Barracks
    if use_ascension:
        chosen_heavy = p._resolve_role_merc_unit(
            "heavy_melee",
            p._live_unit_prices(),
            p._live_fight(),
            enemy_kinds={facts.MACEMAN: 20},
            picture=pic_mace,
            gold=1500,
            idle_peasants=15,
            allow_barracks=True,
        )
        assert chosen_heavy in (facts.SWORDSMAN, facts.PIKEMAN, facts.MACEMAN, facts.KNIGHT)

    # Defense recruitment with `include_all_mercs=True` selects Slingers against 30 Slaves!
    h.recruits.clear()
    p_def, h_def, _, _ = _make_player(slot=1, rules=rules)
    p_def.pictured = {
        "me": 1,
        "tick": 3600,
        "blind": False,
        "home": (100, 200),
        "keeps": {1: (100, 200), 2: (260, 200)},
        "enemies": [2],
        "allies": [],
        "gold": 400,
        "wood": 80,
        "stone": 40,
        "food": 80,
        "population": 40,
        "housing": 48,
        "popularity": 80,
        "buildings": {facts.POST_TYPE: 1, facts.MARKET_TYPE: 1, facts.GRANARY_TYPE: 1},
        "units": {facts.LORD: 1, facts.PEASANT: 16},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "positions": {},
        "kinds": {},
        "health": {},
        "hostile": {},
        "hostile_kinds": {},
        "approaching": {2: 30},
        "approaching_kinds": {2: {facts.SLAVE: 30}},
        "field": {2: 30},
        "field_kinds": {2: {facts.SLAVE: 30}},
        "defence": {2: 0},
        "defence_kinds": {2: {}},
        "bands": [],
        "houses": None,
        "claimed": {},
        "posted": (),
        "busy_peasants": 0,
        "waiting_peasants": 16,
        "idle_peasants": 16,
        "means": {"gold": 400, "income": 0.2, "fire": 16, "arrivals": 50, "open": 0, "jobs": 0.0},
    }
    goods_def = [0] * 24
    goods_def[1] = 80
    goods_def[3] = 40
    goods_def[12] = 80
    goods_def[14] = 400
    v_def = {
        "tick": 3600,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "population": 40,
                "housing": 48,
                "popularity": 8000,
                "tax_level": 4,
                "rations": 2,
                "goods": goods_def,
            }
        ],
        "units": {"1:55": 1, "1:1": 16},
        "buildings": {"1:8": 1, "1:19": 1, "1:26": 1},
        "workers": {},
    }
    p_def.raise_men(v_def, p_def.pictured)
    def_needs = [n for n in p_def.open_needs if n["purpose"] == "defence"]
    assert def_needs and def_needs[0]["unit_type"] == facts.SLINGER
    assert h_def.recruits and h_def.recruits[0][0] == facts.SLINGER


@pytest.mark.parametrize("use_ascension", [False, True])
def test_w13d_opus6_distance_aware_payback_and_neediest_ally_tribute(use_ascension):
    """Opus #6 runtime wiring:
    1. `comes_back`, `affords`, and `pays_back` use candidate tile distance `way` (accepting
       close deposits and rejecting far uneconomic ones; falling back when no tile exists).
    2. `_maybe_send_tribute` sorts multiple allies by neediest first (wounded Lord / outnumbered
       under attack / lowest gold) instead of arbitrary slot list order."""
    rules = _rules_for(use_ascension)
    p, h, _, _ = _make_player(slot=1, rules=rules, pack_id="quartermaster")
    p.home = (100, 100)
    p.piles = [(104, 100)]
    p.stores = [(96, 100)]

    # 1. Distance-aware comes_back / pays_back / affords
    p.price[works.IRON_MINE] = {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 120}
    p.cost[works.IRON_MINE] = 20
    # Close iron deposit (way=10) pays back; ultra-distant iron deposit (way=220) does NOT!
    p.deposits = {"iron": [(114, 100)], "stone": []}
    assert p.comes_back(works.IRON_MINE, works.IRON) is True
    p.deposits = {"iron": [(324, 100)], "stone": []}
    v_close = p.value(works.IRON, way=10.0)
    v_far = p.value(works.IRON, way=220.0)
    assert v_close > v_far * 2.0
    # Set price calibrated between far and close payback so close passes & far fails in all three!
    crew = works.ALL_WORKS[works.IRON_MINE]["crew"]
    mid_gold = int((v_close + v_far) * 0.5 * crew * p._effective_payback_months())
    p.price[works.IRON_MINE] = {"wood": 10, "stone": 0, "iron": 0, "pitch": 0, "gold": mid_gold}
    p.cost[works.IRON_MINE] = 10
    p.deposits = {"iron": [(114, 100)], "stone": []}
    assert p.comes_back(works.IRON_MINE, works.IRON) is True
    p.deposits = {"iron": [(324, 100)], "stone": []}
    assert p.comes_back(works.IRON_MINE, works.IRON) is False

    # pays_back with wood cost calibrated between far and close yield
    early_pic = {"popularity": 80, "tick": 2000, "wood": 0, "gold": 5000, "blind": True}
    months = p.months_left(early_pic)
    wood_p = p.buying[works.WOOD]
    mid_wood = int(((v_close + v_far) * 0.5 * crew * months) // wood_p)
    p.cost[works.IRON_MINE] = max(1, mid_wood)
    chosen = (works.IRON_MINE, works.IRON, "worth")
    p.deposits = {"iron": [(114, 100)], "stone": []}
    assert p.pays_back(works.IRON_MINE, chosen, early_pic) == months
    p.deposits = {"iron": [(324, 100)], "stone": []}
    assert p.pays_back(works.IRON_MINE, chosen, early_pic) is None

    # affords with strike gold competition calibrated between far and close
    p.open_needs = [{"purpose": "strike", "unit_type": army.ASSASSIN, "missing": 20}]
    p.strike_first = True
    means = {"gold": 0, "income": 0.1, "fire": 10, "arrivals": 50}
    strike_pic = dict(early_pic, gold=1000, means=means)
    m_strike = p.months_left(strike_pic, beside=False)
    mid_aff_gold = int((v_close + v_far) * 0.5 * crew * m_strike)
    p.price[works.IRON_MINE] = {"wood": 0, "stone": 0, "iron": 0, "pitch": 0, "gold": mid_aff_gold}
    p.cost[works.IRON_MINE] = 0
    strike_pic["gold"] = mid_aff_gold + 200  # enough with men=False, blocked with men=True
    p.chest_seen = 0
    p.deposits = {"iron": [(114, 100)], "stone": []}
    assert p.affords(works.IRON_MINE, works.IRON, strike_pic) is True
    p.deposits = {"iron": [(324, 100)], "stone": []}
    assert p.affords(works.IRON_MINE, works.IRON, strike_pic) is False

    # 2. Neediest-ally tribute order: allies=[2, 3, 4], limited surplus -> wounded/threatened slot 4 FIRST!
    h.tributes.clear()
    full_lord = int(p._live_fight()["health"].get(army.LORD, 50000))
    p.open_needs = []
    p.chest_seen = 0
    p.mind_decision = SimpleNamespace(
        team_intent=SimpleNamespace(action="send_tribute", params={"tribute_gold": 250}),
        portfolio_intent=SimpleNamespace(params={}),
        economy_intent=SimpleNamespace(params={}),
        military_intent=SimpleNamespace(params={}),
        castle_intent=SimpleNamespace(params={}),
    )
    trib_pic = {
        "tick": 5000,
        "blind": False,
        "allies": [2, 3, 4],  # slot 2 listed first, but slot 4 is wounded & slot 3 is outnumbered!
        "enemies": [5],
        "gold": 850,  # reserve ~450 -> surplus ~400 -> can only send 1st gift of 250g + 2nd of 150g!
        "army": {"melee": [], "ranged": [], "raiders": []},
        "goods": {facts.WARE_RT["GOLD"]: 850},
        "lords_health": {
            1: full_lord,
            2: full_lord,
            3: full_lord,
            4: int(full_lord * 0.45),  # wounded Lord!
        },
        "threats": {
            3: [{"nr": 900 + i} for i in range(8)],  # heavily threatened
            4: [{"nr": 950 + i} for i in range(5)],
        },
        "guards": {2: 10, 3: 1, 4: 0},
        "ally_gold": {2: 2000, 3: 100, 4: 50},
    }
    p._maybe_send_tribute(5000, trib_pic)
    assert h.tributes, "Expected tribute to be sent to distressed allies!"
    assert h.tributes[0][0] == 4, f"Expected wounded/neediest ally 4 first, got {h.tributes}"
    if len(h.tributes) >= 2:
        assert h.tributes[1][0] == 3, f"Expected outnumbered ally 3 second, got {h.tributes}"


# ---------------------------------------------------------------------------
# 6. Opus #4 — Creator 2v2 + FFA Scenarios & Real Mind->Hand Dry-Run
# ---------------------------------------------------------------------------


def test_w13d_opus4_creator_2v2_ffa_and_hand_dry_run_recruits_and_refusals(capsys):
    """`tools/creator.py simulate-switches`:
    1. Includes `2v2_ally_crisis` (visible team knob divergence across `quartermaster` vs
       `assassin_raider`) and `ffa_weak_neighbor` (`commit_attack=True`, `target_slot == 2`)
       across BOTH Vanilla 1.41 and Ascension 1.2.0.
    2. Includes real `hand_dry_run` reporting actual recruited unit + count AND explicit Hand
       refusal reasons (`no_merc_post`, `defence_chest_reserve`, `army_cap_reached`, `no_peasants`)."""
    packs = load_all_personalities()
    qm = packs["quartermaster"]
    raider = packs["assassin_raider"]

    for bal in ("vanilla", "ascension"):
        qm_rep = creator.simulate_pack_switches(qm, balance=bal)
        raider_rep = creator.simulate_pack_switches(raider, balance=bal)
        qm_by = {r["scenario"]: r for r in qm_rep["scenarios"]}
        raider_by = {r["scenario"]: r for r in raider_rep["scenarios"]}

        # Both 2v2 and FFA scenarios present
        assert "2v2_ally_crisis" in qm_by
        assert "ffa_weak_neighbor" in qm_by
        assert len(qm_rep["scenarios"]) == 10

        # 2v2 makes team knobs visibly active!
        assert qm_by["2v2_ally_crisis"]["hand_dry_run"]["tribute_gold"] > 0
        assert raider_by["2v2_ally_crisis"]["hand_dry_run"]["tribute_gold"] == 0
        assert (
            raider_by["2v2_ally_crisis"]["hand_dry_run"]["tribute_refusal_reason"]
            == "tribute_disabled"
        )

        # FFA weak neighbor commits against slot 2!
        assert qm_by["ffa_weak_neighbor"]["commit_attack"] is True
        assert qm_by["ffa_weak_neighbor"]["target_slot"] == 2
        assert raider_by["ffa_weak_neighbor"]["commit_attack"] is True
        assert raider_by["ffa_weak_neighbor"]["target_slot"] == 2

        # Every scenario carries a complete `hand_dry_run` block; healthy budget recruits real units
        for row in qm_rep["scenarios"]:
            hd = row["hand_dry_run"]
            assert hd["status"] in ("recruit", "refused")
            assert "chest_floor_gold" in hd and "army_cap" in hd
        assert qm_by["boom"]["hand_dry_run"]["status"] == "recruit"
        assert qm_by["boom"]["hand_dry_run"]["count"] >= 1
        assert qm_by["boom"]["hand_dry_run"]["unit_type"] is not None

        # Direct Hand dry-run refusal diagnostics: no_merc_post, defence_chest_reserve,
        # army_cap_reached, no_peasants!
        rules = creator._balance_ruleset(bal)
        sv = creator._make_switch_sv(
            tick=2000,
            gold=1500,
            wood=100,
            food=100,
            own_units=[
                {
                    "nr": 10 + i,
                    "owner": 1,
                    "type": facts.ARCHER,
                    "x": 110 + i,
                    "y": 100,
                    "health": 5000,
                }
                for i in range(6)
            ],
            enemy_units=[
                {
                    "nr": 50 + i,
                    "owner": 2,
                    "type": facts.SWORDSMAN,
                    "x": 270 + i,
                    "y": 270,
                    "health": 15000,
                }
                for i in range(6)
            ],
        )
        bundle = MindEngine(qm).evaluate(sv, context=DecisionContext(rules=rules))

        ref_no_post = creator.evaluate_hand_dry_run(
            qm, bundle, rules, gold=1500, idle_peasants=10, buildings={}
        )
        assert ref_no_post["status"] == "refused"
        assert ref_no_post["refusal_reason"] == "no_merc_post"

        ref_chest = creator.evaluate_hand_dry_run(
            qm,
            bundle,
            rules,
            gold=120,  # below GOLD_RESERVE + unit cost
            idle_peasants=10,
            buildings={facts.POST_TYPE: 1},
        )
        assert ref_chest["status"] == "refused"
        assert ref_chest["refusal_reason"] == "defence_chest_reserve"

        ref_cap = creator.evaluate_hand_dry_run(
            qm,
            bundle,
            rules,
            gold=1500,
            idle_peasants=10,
            own_units=[
                {"nr": i, "owner": 1, "type": facts.ARCHER, "x": 100, "y": 100, "health": 5000}
                for i in range(64)
            ],
            buildings={facts.POST_TYPE: 1},
            army_cap_override=64,
        )
        assert ref_cap["status"] == "refused"
        assert ref_cap["refusal_reason"] == "army_cap_reached"

        ref_peasants = creator.evaluate_hand_dry_run(
            qm, bundle, rules, gold=1500, idle_peasants=0, buildings={facts.POST_TYPE: 1}
        )
        assert ref_peasants["status"] == "refused"
        assert ref_peasants["refusal_reason"] == "no_peasants"

    # CLI output verification (text & JSON)
    qm_path = REPO / "ai" / "personalities" / "quartermaster" / "ai.json"
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(qm_path), "--both-balances"]) == 0
    txt = capsys.readouterr().out
    assert "Hand Dry-Run" in txt
    assert "2v2_ally_crisis" in txt
    assert "ffa_weak_neighbor" in txt

    assert creator.main(["simulate-switches", str(qm_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert all("hand_dry_run" in r for r in payload["scenarios"])


def test_w13d_offline_ascension_fallback_without_hillclimb_repo(tmp_path, monkeypatch, capsys):
    """Offline Ascension preset in `tools/creator.py` MUST load the embedded canonical Ascension
    1.2.0 preset (`e20b0f382b0a7742`) when external `Hillclimb-Ascension` is absent, and the
    synthetic fallback helper must still succeed cleanly if the preset path is redirected."""
    missing_path = tmp_path / "does_not_exist" / "ascension_ai.json"
    monkeypatch.setattr(creator, "_ASCENSION_CONFIG_CANDIDATES", (missing_path,))

    rules = creator._balance_ruleset("ascension")
    assert corpus.balance_fingerprint(rules) == "e20b0f382b0a7742"
    assert rules.is_modded is True
    assert rules.unit_range[facts.ARCHER] == 40
    assert rules.siege_half_ammo is True
    assert rules.building_cost(facts.BLACKSMITH_TYPE) == (20, 6, 2, 0, 0)

    monkeypatch.setattr(sys.modules[__name__], "ASCENSION_BALANCE_PATH", missing_path)
    test_rules = _ascension_rules()
    assert test_rules.name == "synthetic_ascension_w13d"
    assert test_rules.is_modded is True

    sov_path = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    capsys.readouterr()
    rc = creator.main(["simulate-switches", str(sov_path), "--both-balances"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "VANILLA" in out.upper() and "ASCENSION" in out.upper()
    assert "Hand Dry-Run" in out

    capsys.readouterr()
    rc_json = creator.main(["simulate-switches", str(sov_path), "--both-balances", "--json"])
    assert rc_json == 0
    rep = json.loads(capsys.readouterr().out)
    assert set(rep["balances"].keys()) == {"vanilla", "ascension"}
    assert len(rep["balances"]["ascension"]["scenarios"]) == 10
