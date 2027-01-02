"""Wave 12D Runtime Integration & Mind->Hand Contract Tests.

Verifies all Stage 2 runtime wirings in `ai/run.py` and `ai/observe/seat_view.py` across
BOTH Vanilla 1.41 and canonical Ascension 1.2.0 (native-enabled & `SAMURAI_DISABLE_NATIVE=1`):
  1. Mind->Hand contract completeness & disjointness (`HAND_CONSUMED_FIELDS` vs
     `TELEMETRY_ONLY_FIELDS`, `DecisionBundle.hand_directives()`, `tools/creator.py`).
  2. Assault commitment, Lord-finish lock (18% enemy Lord + 3-raider immunity + routine hold
     protection), proportional recall, and observed enemy wall extraction.
  3. Distance-aware `Player.value()` + uncapped iron scaling (6+ mines when close, switches
     to food when distant) + removal of `hold_raw_for_army`.
  4. Unified balance-qualified prior path (`hillclimb-vanilla:8376320`, `steam:8376320`,
     `vanilla:8383664`), Vanilla cold-start physics priors + `YieldMemory`, `frozen_prior`,
     and strict Ascension/Vanilla isolation (worths & storm lessons).
  5. Multi-tower `_wants_bastion` / `bastion()`, early small ring for `mil.raid_race`,
     and 3k vs 10k opening capital deployment on Vanilla & Ascension.
  6. Target-aware siege emplacement (Enemy 3 vs Enemy 4 distinct tiles), multi-engine
     `manage_siege_production()`, and Portable Shield screen orders in `lead()`.
  7. Mind->Hand closure (`fear_target` single source of truth, `raise_tax_harvest`,
     `tribute_surplus_share == 0` sending 0 gold even to wounded ally) + `SeatView`
     strict fairness via `situation.seat_has_fair_presence`.
  8. Astra P1 #8: raid attribution (`raids.marches`/`goals`, unrelated enemy death NOT
     credited, engaged kill credited, own raider loss counted) & pending market settlement
     (no premature sell credit, expiry & retry on unchanged stock, settle on delta).
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import re
from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import pytest

from ai import corpus, facts, run
from ai.brain import army, economy, growth, situation, works
from ai.hands import hands
from ai.mind.decision import (
    HAND_CONSUMED_FIELDS,
    TELEMETRY_ONLY_FIELDS,
    DecisionContext,
    MindEngine,
)
from ai.mind.profile import load_all_personalities, validate_pack
from ai.observe.seat_view import build_seat_view
from ai.record import yield_memory
from tools import creator

REPO = Path(__file__).resolve().parents[1]
ASCENSION_BALANCE_PATH = Path(
    r"S:\Projects\UCP\Hillclimb-Ascension\ucp\plugins\Ascension-AI-Balance-1.2.0\resources\balance\ascension_ai.json"
)

_PACKS_CACHE = None


def _get_pack(pack_id: str, *, overrides: dict | None = None):
    global _PACKS_CACHE
    if _PACKS_CACHE is None:
        _PACKS_CACHE = load_all_personalities()
    pack = _PACKS_CACHE[pack_id]
    if not overrides:
        return pack
    raw = pack.to_dict()
    for path_key, val in overrides.items():
        parts = path_key.split(".")
        cur = raw
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = val
    return validate_pack(raw)


def _ascension_rules():
    if ASCENSION_BALANCE_PATH.is_file():
        return corpus.from_rebalancer_file(ASCENSION_BALANCE_PATH)
    base = corpus.VANILLA
    return dataclasses.replace(
        base,
        name="synthetic_ascension_w12d",
        building_costs=MappingProxyType(
            {
                **dict(base.building_costs),
                corpus.schema.BT_TOWER4: (0, 25, 0, 0, 0),
                corpus.schema.BT_GATEHOUSELARGE: (0, 15, 0, 0, 0),
                corpus.schema.BT_CATAPULT: (0, 10, 0, 0, 150),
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
                facts.ARAB_SWORDSMAN: 100,
                facts.HORSE_ARCHER: 75,
                facts.SLAVE: 12,
                facts.ENGINEER: 60,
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
    table["fallgrube"] = {"mapper": 67, "b": 1, "laufzeit": 67, "name": "fallgrube"}
    return table


class _DummyHands:
    def __init__(self):
        self.tick = 0
        self.stopped = None
        self.orders: list[tuple] = []
        self.sales: list[int] = []
        self.buys: list[tuple[int, int]] = []
        self.builds: list[tuple[dict, tuple[int, int]]] = []
        self.tributes: list[tuple[int, int, int]] = []
        self.levels: list[tuple[int, int]] = []
        self.siege_tents: list[tuple] = []
        self.recruited: list[tuple[int, int]] = []
        self.stances: list[tuple] = []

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

    def stance(self, unit_ids, stance_val):
        self.stances.append((list(unit_ids), stance_val))
        return True

    def sell(self, ware):
        self.sales.append(int(ware))
        return True

    def buy(self, ware, lots=1):
        self.buys.append((int(ware), int(lots)))
        return int(lots)

    def build(self, spec, corner):
        self.builds.append((spec, tuple(corner)))
        return True

    def send_goods(self, receiver_slot, ware, amount, allies=None):
        self.tributes.append((int(receiver_slot), int(ware), int(amount)))
        return True

    def set_level(self, command, level):
        self.levels.append((int(command), int(level)))
        return True

    def recruit(self, unit_type, count):
        self.recruited.append((int(unit_type), int(count)))
        return int(count)

    def siege_tent(self, unit_type, tile, height=None, tower=None):
        self.siege_tents.append((int(unit_type), tuple(tile), height, tower))
        return True

    def weave_march(self, unit_ids, plan):
        return True

    def place(self, spec, around, bad, reach, fits=None, known=None):
        pt = tuple(around)
        if fits is None or fits(pt):
            return pt
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                cand = (pt[0] + dx, pt[1] + dy)
                if cand not in (bad or ()) and (fits is None or fits(cand)):
                    return cand
        return None


def _make_player(
    *,
    slot: int = 1,
    rules=None,
    pack=None,
    pack_id: str | None = None,
    frozen: bool = False,
    frozen_prior: dict | None = None,
    known=None,
    order_ticks: int | None = 30,
    yield_memory_path: str | None = None,
    experience: str | None = None,
    game_key: str | None = None,
    physics_priors: bool | None = True,
):
    rules = rules or corpus.VANILLA
    if pack is None and pack_id is not None:
        pack = _get_pack(pack_id)
    dh = _DummyHands()
    p = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        lambda _msg: None,
        order_ticks=order_ticks,
        slot=slot,
        rules=rules,
        probe_rules=False,
        frozen=frozen,
        frozen_prior=frozen_prior,
        known=known,
        experience=experience,
        game_key=game_key,
        yield_memory_path=yield_memory_path,
        physics_priors=physics_priors,
    )
    p.slot = slot
    p.hands = dh
    p.sat = True
    p.home = (100, 190)
    p.piles = [(104, 190)]
    p.stores = [(96, 190)]
    p.wood_at = [(104, 190)]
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
    p.corners = {}
    if pack is not None:
        p._bind_mind_pack(pack, slot=slot)
    return p, dh


# ---------------------------------------------------------------------------
# 1. Mind -> Hand Contract Verification
# ---------------------------------------------------------------------------


def test_wave12d_mind_to_hand_contract_complete_and_disjoint():
    """Bidirectional Mind->Hand contract enforcement (Opus B6):
    1. Every key in `HAND_CONSUMED_FIELDS` MUST be consumed by `ai/run.py` or `ai/brain/army.py`,
       exposed by `DecisionBundle.hand_directives()`, and strictly disjoint from
       `TELEMETRY_ONLY_FIELDS` and `tools/creator.py:TELEMETRY_ONLY_MIND_OUTPUTS`.
    2. ZERO keys in `TELEMETRY_ONLY_FIELDS` may be read as Mind intent params or directives
       in `ai/run.py` or `ai/brain/army.py`!
    3. `tools/creator.py:TELEMETRY_ONLY_MIND_OUTPUTS` MUST match `TELEMETRY_ONLY_FIELDS` 1:1."""
    run_src = (REPO / "ai" / "run.py").read_text(encoding="utf-8")
    army_src = (REPO / "ai" / "brain" / "army.py").read_text(encoding="utf-8")
    hand_src = run_src + "\n" + army_src

    assert set(HAND_CONSUMED_FIELDS.keys()) == set(TELEMETRY_ONLY_FIELDS.keys())
    consumed_flat: set[str] = set()
    telemetry_flat: set[str] = set()
    for domain in HAND_CONSUMED_FIELDS:
        c_set = set(HAND_CONSUMED_FIELDS[domain])
        t_set = set(TELEMETRY_ONLY_FIELDS[domain])
        assert c_set.isdisjoint(t_set), f"Overlap in domain {domain}: {c_set & t_set}"
        consumed_flat |= c_set
        telemetry_flat |= t_set

    # Verify Opus B6 moved active Hand actuators out of telemetry-only into HAND_CONSUMED_FIELDS
    for actuator_key in ("home_collapse", "uncovered_threat_gold", "effective_recruit_floor"):
        assert actuator_key in HAND_CONSUMED_FIELDS["military"]
        assert actuator_key not in TELEMETRY_ONLY_FIELDS["military"]

    # Direction 1: Every consumed key MUST be actively referenced in `ai/run.py` or `ai/brain/army.py`
    missing_in_hand = [
        key
        for key in sorted(consumed_flat)
        if not re.search(rf'["\']{re.escape(key)}["\']', hand_src)
    ]
    assert missing_in_hand == [], f"HAND_CONSUMED_FIELDS not referenced in Hand: {missing_in_hand}"

    # Direction 2: ZERO keys in `TELEMETRY_ONLY_FIELDS` may be consumed from Mind params/directives!
    # Check both direct dict lookups (`params["k"]`, `params.get("k")`, `directives["k"]`,
    # `directives.get("k")`, `"k" in ...params/directives`) across `ai/run.py` & `ai/brain/army.py`.
    telemetry_read_as_actuator: list[str] = []
    for key in sorted(telemetry_flat):
        qk = re.escape(key)
        actuator_pat = re.compile(
            rf'(?:params|directives|mind_extras)\s*(?:\.get\s*\(\s*|\[\s*)["\']{qk}["\']'
            rf'|["\']{qk}["\']\s+in\s+(?:[A-Za-z0-9_.]*params\b|[A-Za-z0-9_.]*directives\b)'
        )
        if actuator_pat.search(hand_src):
            telemetry_read_as_actuator.append(key)
    assert telemetry_read_as_actuator == [], (
        f"TELEMETRY_ONLY_FIELDS consumed as Hand actuators: {telemetry_read_as_actuator}"
    )

    # Exact 1:1 sync with `tools/creator.py:TELEMETRY_ONLY_MIND_OUTPUTS`
    expected_telemetry_paths = {
        f"{domain}_intent.params.{field_name}"
        for domain, fields in TELEMETRY_ONLY_FIELDS.items()
        for field_name in fields
    }
    assert set(creator.TELEMETRY_ONLY_MIND_OUTPUTS.keys()) == expected_telemetry_paths, (
        f"Mismatch between decision.TELEMETRY_ONLY_FIELDS and creator.TELEMETRY_ONLY_MIND_OUTPUTS: "
        f"missing={sorted(expected_telemetry_paths - set(creator.TELEMETRY_ONLY_MIND_OUTPUTS))}, "
        f"extra={sorted(set(creator.TELEMETRY_ONLY_MIND_OUTPUTS) - expected_telemetry_paths)}"
    )

    # Consumed fields MUST NOT appear in `creator.TELEMETRY_ONLY_MIND_OUTPUTS`
    consumed_paths = {
        f"{domain}_intent.params.{field_name}"
        for domain, fields in HAND_CONSUMED_FIELDS.items()
        for field_name in fields
    }
    wrongly_telemetry = sorted(consumed_paths & set(creator.TELEMETRY_ONLY_MIND_OUTPUTS))
    assert wrongly_telemetry == [], (
        f"Consumed fields erroneously marked telemetry-only in creator.py: {wrongly_telemetry}"
    )

    # Verify live `DecisionBundle.hand_directives()` exposes every consumed field and zero telemetry-only keys
    pack = _get_pack("sovereign")
    engine = MindEngine(pack)
    state = engine.new_state(1)
    view = {
        "tick": 3200,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "gold": 2500,
                "wood": 140,
                "stone": 60,
                "food": 90,
                "population": 52,
                "housing": 64,
                "popularity": 85,
                "tax_level": 4,
                "rations": 2,
                "goods": {works.WOOD: 140, works.STONE: 60, works.FRUIT: 90},
            },
            {"slot": 3, "team": 2},
        ],
        "buildings": {"1:41": 1, "1:18": 1, "1:77": 1, "1:86": 1, "3:41": 1},
    }
    sv = build_seat_view(view, [], {1: (100, 190), 3: (260, 190)}, 1)
    bundle = engine.evaluate(sv, state, context=DecisionContext(lord_max_hp=50000))
    directives = bundle.hand_directives()
    assert consumed_flat <= set(directives.keys())
    allowed_wrappers = {
        "economy_action",
        "military_action",
        "castle_action",
        "team_action",
        "tax_contract",
        "tax_harvest_allowed",
    }
    assert (set(directives.keys()) - consumed_flat) <= allowed_wrappers
    assert (set(directives.keys()) & (telemetry_flat - allowed_wrappers)) == set()


# ---------------------------------------------------------------------------
# 2. Assault Commitment, Lord-Finish Lock, Proportional Recall & Enemy Walls
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave12d_assault_lord_finish_lock_small_raid_immunity_and_enemy_walls(use_ascension):
    """Winning assault at 18% enemy Lord HP + 3-raider threat at home keep MUST stay committed
    through `Player._build_mind_context()` -> `_evaluate_mind()` -> `lead()` -> `Council`,
    protect against routine hold actions, and pass observed enemy walls into `picture`."""
    rules = _rules_for(use_ascension)
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (100, 190)
    full_lord_hp = int(p._live_fight()["health"].get(army.LORD, 50000))
    low_lord_hp = int(round(full_lord_hp * 0.18))

    # 12 home defenders + 18 assault troops already on Enemy 3's keep + 3 enemy raiders at home
    home_defs = list(range(100, 112))
    assault_melee = list(range(200, 210))
    assault_ranged = list(range(210, 218))
    raiders_3 = [901, 902, 903]
    enemy_lord_id = 950

    # Pre-seed active assault campaign on Council
    p.council._campaign_state.mode = "assault"
    p.council._campaign_state.target = 3
    p.council._campaign_state.unit_ids = set(assault_melee + assault_ranged)
    p.council._campaign_state.launch_tick = 3200
    p.council._campaign_state.last_progress_tick = 4200
    p.council.campaign_out = set(assault_melee + assault_ranged)

    visible_units = [
        {
            "nr": 1,
            "owner": 1,
            "type": facts.LORD,
            "x": 100,
            "y": 190,
            "health": full_lord_hp,
            "state": 0,
        },
        *[
            {
                "nr": nr,
                "owner": 1,
                "type": facts.ARAB_SWORDSMAN,
                "x": 103,
                "y": 190,
                "health": 10000,
                "state": 0,
            }
            for nr in home_defs
        ],
        *[
            {
                "nr": nr,
                "owner": 1,
                "type": facts.ARAB_SWORDSMAN,
                "x": 258,
                "y": 190,
                "health": 10000,
                "state": 0,
            }
            for nr in assault_melee
        ],
        *[
            {
                "nr": nr,
                "owner": 1,
                "type": facts.HORSE_ARCHER,
                "x": 252,
                "y": 190,
                "health": 8000,
                "state": 0,
            }
            for nr in assault_ranged
        ],
        *[
            {
                "nr": nr,
                "owner": 3,
                "type": facts.ARAB_SWORDSMAN,
                "x": 112,
                "y": 190,
                "health": 10000,
                "state": 0,
            }
            for nr in raiders_3
        ],
        {
            "nr": enemy_lord_id,
            "owner": 3,
            "type": facts.LORD,
            "x": 260,
            "y": 190,
            "health": low_lord_hp,
            "state": 0,
        },
    ]
    view = {
        "tick": 4400,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "gold": 1200,
                "wood": 120,
                "stone": 40,
                "food": 80,
                "population": 60,
                "housing": 64,
                "popularity": 80,
                "tax_level": 4,
                "rations": 2,
                "goods": {works.WOOD: 120, works.STONE: 40, works.FRUIT: 80},
            },
            {"slot": 3, "team": 2},
        ],
        "buildings": {"1:41": 1, "1:18": 1, "1:77": 1, "1:86": 1, "3:41": 1},
    }
    picture = {
        "me": 1,
        "tick": 4400,
        "blind": False,
        "home": (100, 190),
        "keeps": {1: (100, 190), 3: (260, 190)},
        "enemies": [3],
        "allies": [],
        "gold": 1200,
        "wood": 120,
        "stone": 40,
        "food": 80,
        "population": 60,
        "housing": 64,
        "popularity": 80,
        "weekly_change_without_tax": 0.0,
        "tax_level": 4,
        "rations": 2,
        "goods": {works.WOOD: 120, works.STONE: 40, works.FRUIT: 80},
        "buildings": {41: 1, 18: 1, 77: 1, 86: 1},
        "units": {
            facts.LORD: 1,
            facts.ARAB_SWORDSMAN: len(home_defs) + len(assault_melee),
            facts.HORSE_ARCHER: len(assault_ranged),
        },
        "army": {
            "melee": list(home_defs) + list(assault_melee),
            "ranged": list(assault_ranged),
            "raiders": [],
        },
        "positions": {u["nr"]: (u["x"], u["y"]) for u in visible_units},
        "kinds": {u["nr"]: u["type"] for u in visible_units},
        "health": {u["nr"]: u["health"] for u in visible_units},
        "idle": list(home_defs) + list(assault_melee) + list(assault_ranged),
        "hostile": {
            **{nr: (112, 190) for nr in raiders_3},
            enemy_lord_id: (260, 190),
        },
        "hostile_kinds": {
            **dict.fromkeys(raiders_3, facts.ARAB_SWORDSMAN),
            enemy_lord_id: facts.LORD,
        },
        "hostile_health": {
            **dict.fromkeys(raiders_3, 10000),
            enemy_lord_id: low_lord_hp,
        },
        "hostile_owners": {
            **dict.fromkeys(raiders_3, 3),
            enemy_lord_id: 3,
        },
        "threats": {
            1: [
                {"nr": nr, "type": facts.ARAB_SWORDSMAN, "x": 112, "y": 190, "health": 10000}
                for nr in raiders_3
            ]
        },
        "threat_kinds": {1: {facts.ARAB_SWORDSMAN: 3}},
        "approaching": {},
        "defence": {3: 0},
        "defence_kinds": {3: {}},
        "lords_health": {1: full_lord_hp, 3: low_lord_hp},
        "lords_full": {1: full_lord_hp, 3: full_lord_hp},
        "enemy_lords": {3: enemy_lord_id},
        "lord_tiles": {1: (100, 190), 3: (260, 190)},
        "own_lord": (1, full_lord_hp),
        "lord_health": full_lord_hp,
        "own_mobile_siege": [],
        "mobile_siege_kinds": {},
        "enemy_workers": {},
        "enemy_fortifications": {},
        "blocked": [],
    }

    # Verify enemy wall extraction strictly from terrain wall layer (`roads.ways.WALL`),
    # NEVER classifying keep doors (71/72/73, OpenSHC BuildingType.hpp:87-89) or traps (67/68) as walls!
    from ai.brain import ways

    road_map = ways.Ways()
    road_map.logic[ways.cell((251, 190))] = ways.WALL
    road_map.logic[ways.cell((251, 191))] = ways.WALL
    road_map._rev = 1
    p.roads.map = road_map
    raw_buildings = [
        {"nr": 501, "owner": 3, "type": 72, "x": 250, "y": 190, "health": 1000},  # keep door
        {"nr": 502, "owner": 3, "type": 73, "x": 250, "y": 191, "health": 1000},  # keep door
        {
            "nr": 503,
            "owner": 3,
            "type": 67,
            "x": 248,
            "y": 190,
            "health": 1000,
        },  # trap MUST NOT leak
    ]
    p._extract_enemy_walls(picture, listed=raw_buildings)
    assert (251, 190) in picture["enemy_wall_tiles"][3]
    assert (251, 191) in picture["enemy_wall_tiles"][3]
    assert (250, 190) not in picture["enemy_wall_tiles"][3]
    assert (250, 191) not in picture["enemy_wall_tiles"][3]
    assert (248, 190) not in picture["enemy_wall_tiles"][3]

    # Evaluate Mind context & decision end-to-end
    ctx = p._build_mind_context(picture, view=view)
    assert ctx.campaign_active is True
    assert ctx.lord_finish_active is True
    assert ctx.enemy_lord_hp_ratio is not None and ctx.enemy_lord_hp_ratio <= 0.20
    assert ctx.assault_units_count == len(assault_melee) + len(assault_ranged)

    bundle = p._evaluate_mind(view, picture, visible_units)
    assert bundle is not None
    directives = bundle.hand_directives()
    assert directives["lord_finish_active"] is True
    assert directives["recall_mode"] != "full"
    assert directives["home_crisis_preempted"] is False

    # Run `lead()`: assault MUST stay active against Enemy 3 (NOT aborted by 3 raiders!)
    p.lead(view, picture)
    assert p.council._campaign_state.mode == "assault"
    assert p.council._campaign_state.target == 3
    assert len(p.council._campaign_state.unit_ids) >= 12

    # Even if a routine policy `hold_and_build` arrives while Lord-finish is locked,
    # `lead()` MUST NOT disable `campaign_enabled` or abort the active Lord-finish assault!
    p.mind_decision = SimpleNamespace(
        active_strategy="eco.growth_first",
        active_ace="none",
        military_intent=SimpleNamespace(
            action="hold_and_build",
            params={
                "commit_attack": False,
                "home_crisis_active": False,
                "lord_finish_active": True,
                "assault_active": True,
                "recall_mode": "none",
                "recall_units_needed": 0,
            },
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    dh.orders.clear()
    p.lead(
        {"tick": 4440},
        dict(picture, tick=4440, idle=[], campaign_enabled=False),
    )
    assert p.council._campaign_state.mode == "assault"
    assert p.council._campaign_state.target == 3
    assert len(p.council._campaign_state.unit_ids) >= 12


# ---------------------------------------------------------------------------
# 3. Distance-Aware Valuation, Uncapped Iron Scaling & Removal of hold_raw_for_army
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave12d_distance_aware_valuation_uncapped_iron_and_no_hold_raw(use_ascension):
    """Distance-aware `value()` + uncapped iron scaling past 6 mines when close, switching cleanly
    to food when remaining iron deposits are distant, with `hold_raw_for_army` removed."""
    rules = _rules_for(use_ascension)
    p, _ = _make_player(slot=1, rules=rules, physics_priors=True)
    p.home = (100, 100)
    p.piles = [(104, 100)]
    p.stores = [(96, 100)]
    p.wood_at = [(104, 100)]
    p.fields = [(94, 100), (92, 100), (90, 100)]
    p.trees = [(108, 100), (110, 100)]

    # Distance decay on iron (past Vanilla 48t AND Ascension double-pickup 101t carrier thresholds)
    # and on food/wood (immediate carrier decay from way=10 to way=75)
    v_close_iron = p.value(works.IRON, way=10.0)
    v_far_iron = p.value(works.IRON, way=150.0)
    assert v_close_iron is not None and v_far_iron is not None
    assert v_close_iron > v_far_iron * 1.4
    v_close_fruit = p.value(works.FRUIT, way=10.0)
    v_far_fruit = p.value(works.FRUIT, way=75.0)
    assert v_close_fruit is not None and v_far_fruit is not None
    assert v_close_fruit > v_far_fruit * 1.5

    # Setup: 6 iron mines ALREADY standing, 10 huts, <=8 free campfire peasants, 1200 gold, 1 enemy
    # (previously blocked by BOTH `raw_gatherer_caps[IRON_MINE]=6` AND `hold_raw_for_army`!)
    have = {
        growth.GRANARY: 1,
        growth.MARKET: 1,
        growth.HOVEL: 6,
        growth.HUT: 10,
        growth.APPLE_FARM: 4,
        works.DAIRY_FARM: 4,
        works.IRON_MINE: 6,
    }
    s = {
        "have": dict(have),
        "population": 40,
        "housing": 56,
        "peasants": 6,
        "open_jobs": 0,
        "wood": 80,
    }
    pic = {
        "tick": 3200,
        "gold": 1200,
        "wood": 80,
        "stone": 40,
        "food": 120,
        "population": 40,
        "housing": 56,
        "popularity": 85,
        "rations": 2,
        "tax_level": 4,
        "food_part": 0,
        "weekly_change_without_tax": 0.0,
        "goods": {works.WOOD: 80, works.STONE: 40, works.FRUIT: 120},
        "buildings": {p.types[c]: n for c, n in have.items() if c in p.types},
        "units": {facts.ARAB_SWORDSMAN: 10},
        "enemies": [3],
        "approaching": {},
        "threats": {},
        "means": {"fire": 6},
    }
    p.food_brought = 500  # not hungry

    # Case A: 7th open iron deposit is CLOSE (10 tiles from stockpile) while remaining farm fields
    # and trees are distant (200 tiles) -> scales past 6 iron mines (neither 6-cap nor hold_raw blocks it!)
    p.deposits = {"iron": [(114, 100)], "stone": []}
    p.fields = [(300, 100), (302, 100)]
    p.trees = [(305, 100)]
    p.mines = []
    # Make workshops unavailable so choice compares raw gatherers & farms directly
    p.no_place = {
        works.FLETCHER,
        works.POLETURNER,
        works.BLACKSMITH,
        works.ARMOURER,
        works.TANNER,
        works.ARMOURY,
        works.HUNTER,
        works.WHEAT_FARM,
        works.HOP_FARM,
        works.PITCH_RIG,
    }
    chosen_close = p.choice(pic, s)
    assert chosen_close is not None
    assert chosen_close[0] == works.IRON_MINE, (
        f"Expected uncapped 7th iron mine at close distance (way=10), got {chosen_close}"
    )

    # Case B: Remaining open iron deposit is DISTANT (150 tiles away) while fertile fields are CLOSE
    # (10 tiles from granary) -> marginal distance valuation switches cleanly to apple/dairy!
    p.deposits = {"iron": [(254, 100)], "stone": []}
    p.fields = [(94, 100), (92, 100), (90, 100)]
    p.trees = [(185, 100)]
    chosen_far = p.choice(pic, s)
    assert chosen_far is not None
    assert chosen_far[0] != works.IRON_MINE, (
        f"Expected distant iron mine (way=150) to yield to closer farms, got {chosen_far}"
    )
    assert chosen_far[1] in works.FOOD


# ---------------------------------------------------------------------------
# 4. Unified Prior Path, Vanilla Cold-Start + YieldMemory, Frozen Prior & Isolation
# ---------------------------------------------------------------------------


def test_wave12d_unified_prior_path_vanilla_coldstart_yield_mem_frozen_and_isolation(tmp_path):
    """Verify canonical Vanilla prior unification across install aliases, Ascension isolation,
    Vanilla cold-start physics priors + YieldMemory reads, and immutable `frozen_prior`."""
    asc = _ascension_rules()

    # 1. All Vanilla aliases resolve IDENTICAL non-empty Vanilla priors from `worths.json`
    p_hc = run.told(run.PRIOR, "hillclimb-vanilla:8376320")
    p_steam = run.told(run.PRIOR, "steam:8376320")
    p_orig = run.told(run.PRIOR, "vanilla:8383664")
    assert p_hc and p_hc == p_steam == p_orig

    # Ascension on the exact same 8,376,320 Steam exe is STRICTLY isolated from Vanilla priors
    assert run.told(run.PRIOR, "steam:8376320", rules=asc) == {}
    assert run.told(run.PRIOR, "hillclimb-ascension:8376320") == {}

    # 2. Experience & storm lessons unify Vanilla aliases while strictly isolating Ascension
    exp_file = tmp_path / "worths.jsonl"
    van_fp = corpus.balance_fingerprint(corpus.VANILLA)
    asc_fp = corpus.balance_fingerprint(asc)
    rows = [
        {
            "game": "hillclimb-vanilla:8376320",
            "balance_fingerprint": van_fp,
            "books": run.BOOKS,
            "worth": {"iron": 18.0},
        },
        {
            "game": "vanilla:8383664",
            "balance_fingerprint": van_fp,
            "books": run.BOOKS,
            "worth": {"iron": 22.0},
        },
        {
            "game": f"{corpus.physics_fingerprint(asc)}:{asc_fp}",
            "balance_fingerprint": asc_fp,
            "books": run.BOOKS,
            "worth": {"iron": 99.0},
        },
        {
            "game": "steam:8376320",
            "balance_fingerprint": van_fp,
            "storm": 1.3,
            "reckoning": army.strike.aims.RECKONING,
        },
        {
            "game": f"{corpus.physics_fingerprint(asc)}:{asc_fp}",
            "balance_fingerprint": asc_fp,
            "storm": 2.9,
            "reckoning": army.strike.aims.RECKONING,
        },
    ]
    exp_file.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    exp_van, n_van = run.experience(str(exp_file), "steam:8376320", rules=corpus.VANILLA)
    exp_asc, n_asc = run.experience(str(exp_file), "steam:8376320", rules=asc)
    assert n_van == 2 and abs(exp_van[works.IRON] - 20.0) < 1e-6
    assert n_asc == 1 and abs(exp_asc[works.IRON] - 99.0) < 1e-6

    les_van = run.lessons(str(exp_file), "hillclimb-vanilla:8376320", rules=corpus.VANILLA)
    les_asc = run.lessons(str(exp_file), "steam:8376320", rules=asc)
    assert les_van == [1.3]
    assert les_asc == [2.9]

    # 3. Vanilla cold-start has physics priors AND reads YieldMemory on Vanilla too!
    ym_path = tmp_path / "yield_memory.json"
    ym = yield_memory.YieldMemory()
    for _ in range(5):
        ym.observe(corpus.VANILLA, works.IRON, 10.0, 31.0, workers=2.0)
    ym.save(str(ym_path))

    p_cold, _ = _make_player(slot=1, rules=corpus.VANILLA, known=None, physics_priors=None)
    p_cold.deposits = {"iron": [(114, 190)], "stone": []}
    cold_val = p_cold.value(works.IRON)
    assert cold_val is not None and cold_val > 5.0

    p_ym, _ = _make_player(
        slot=1,
        rules=corpus.VANILLA,
        known=None,
        yield_memory_path=str(ym_path),
        physics_priors=True,
    )
    p_ym.deposits = {"iron": [(114, 190)], "stone": []}
    ym_val = p_ym.value(works.IRON)
    assert ym_val is not None and ym_val > cold_val

    # 4. Frozen prior pinned cleanly via CLI parser + loader + Player without reading mutable disk
    ref, _ = _make_player(slot=1, rules=corpus.VANILLA, pack_id="eco_boomer", frozen=True)
    prior_dict = {
        "balance_fingerprint": van_fp,
        "policy_fingerprint": ref._policy_fingerprint(),
        "known": {works.IRON: 27.5},
        "learnt": [1.45],
        "months": 6,
    }
    prior_path = tmp_path / "pinned_prior.json"
    prior_path.write_text(json.dumps(prior_dict), encoding="utf-8")
    assert run.parse_frozen_prior_path(["--frozen-prior", str(prior_path)]) == str(prior_path)
    loaded = run.load_frozen_prior(str(prior_path))

    p_pinned, _ = _make_player(
        slot=1,
        rules=corpus.VANILLA,
        pack_id="eco_boomer",
        frozen=True,
        frozen_prior=loaded,
        experience=str(exp_file),
        yield_memory_path=str(ym_path),
    )
    p_pinned.learn(100)
    assert p_pinned.known[works.IRON] == 27.5
    assert p_pinned.learnt == [1.45]
    assert p_pinned.yield_memory_path is None


# ---------------------------------------------------------------------------
# 5. Multi-Tower Bastion Scaling, Early Small Ring & 3k/10k Opening Deployment
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave12d_multi_tower_bastion_early_small_ring_and_3k_10k_openings(use_ascension):
    """Rich `siege_fortress` builds 2+ high attached towers; `mil.raid_race` plans small ring
    early before 15-tile moat-lock; 10k vs 3k openings deploy real capital on both balances."""
    rules = _rules_for(use_ascension)

    # A. Multi-tower `_wants_bastion` & `bastion()`
    p_fort, dh_fort = _make_player(slot=1, rules=rules, pack_id="siege_fortress")
    p_fort.home = (100, 190)
    n_cells = 400 * 400
    p_fort.roads.map = SimpleNamespace(
        logic=bytearray(n_cells),
        number=[0] * n_cells,
        height=bytearray([8] * n_cells),
    )
    fort_pic = {
        "tick": 3200,
        "blind": False,
        "home": (100, 190),
        "keeps": {1: (100, 190), 3: (260, 190)},
        "enemies": [3],
        "gold": 2500,
        "wood": 150,
        "stone": 120,
        "goods": {works.WOOD: 150, works.STONE: 120},
        "buildings": {facts.BARRACKS_TYPE: 1, facts.MARKET_TYPE: 1},
        "units": {facts.CROSSBOWMAN: 16},
        "army": {"ranged": list(range(10, 26)), "melee": [], "raiders": []},
        "approaching": {},
        "threats": {},
        "fortress_gates": [{"id": 701, "type": 45, "tile": (110, 190), "health": 1000}],
        "fortress_towers": [
            {"id": 702, "type": 78, "tile": (115, 190), "health": 1000, "attached": True}
        ],
        "fortress_walls": [],
        "blocked": [],
    }
    assert p_fort._bastion_tower_target(fort_pic) >= 2
    assert p_fort._wants_bastion(fort_pic) is True
    p_fort.bastion({"tick": 3200}, fort_pic)
    built_mappers = [spec.get("mapper") for spec, _corner in dh_fort.builds]
    assert built_mappers, "Expected siege_fortress to place a 2nd high attached tower!"

    # B. Early protective small ring for `mil.raid_race` before any enemy enters 15-tile radius
    p_raid, _ = _make_player(slot=1, rules=rules, pack_id="assassin_raider")
    p_raid.settled = False
    early_pic = {
        "tick": 2600,
        "enemies": [3, 4],
        "threats": {},
        "hostile": {},  # NO enemy inside 15-tile moat-lock radius yet!
        "approaching": {},
        "buildings": {
            p_raid.types[growth.GRANARY]: 1,
            p_raid.types[growth.MARKET]: 1,
            p_raid.types[economy.POST]: 1,
            p_raid.types[growth.HUT]: 5,
            p_raid.types[growth.APPLE_FARM]: 3,
        },
        "gold": 600,
        "stone": 40,
    }
    plan_small, build_small = p_raid._small_ring_policy(early_pic)
    assert plan_small is True and build_small is True, (
        f"Expected early small ring for raid_race: {(plan_small, build_small)}"
    )

    # C. 3k vs 10k opening capital deployment on BOTH Vanilla & Ascension
    plan_3k = growth.opening_plan(rules, start_gold=3000)
    plan_10k = growth.opening_plan(rules, start_gold=10000)
    assert plan_3k["wood_deadlock"] is False and plan_10k["wood_deadlock"] is False
    assert plan_10k["gold_deployed"] > plan_3k["gold_deployed"]
    assert plan_10k["gold_deployed"] >= 2000.0, (
        f"10k opening sat on too much idle gold: deployed={plan_10k['gold_deployed']}"
    )
    assert plan_10k["workshops_planned"] > plan_3k["workshops_planned"]
    assert plan_10k["barracks_planned"] >= 1

    # Verify runtime `Player` engages `opening_plan` on 10k start and registers planned codes
    p_10k, _ = _make_player(slot=1, rules=rules)
    p_10k.settled = False
    p_10k.opening = True
    pic_10k = {
        "tick": 50,
        "gold": 10000,
        "wood": 100,
        "stone": 50,
        "food": 60,
        "goods": {works.WOOD: 100, works.STONE: 50, works.BREAD: 60},
    }
    strat = p_10k._ensure_opening_strategy(pic_10k)
    assert strat["gold_deployed"] >= 2000.0
    s_open = {
        "have": {growth.GRANARY: 1, growth.MARKET: 1},
        "population": 8,
        "housing": 24,
        "peasants": 8,
        "open_jobs": 0,
        "wood": 100,
    }
    assert p_10k._uses_opening_plan(s_open, pic_10k) is True
    next_code = p_10k._opening_plan_next(s_open, set(), picture=pic_10k)
    assert next_code is not None and next_code in p_10k.price


# ---------------------------------------------------------------------------
# 6. Target-Aware Siege Emplacement, Multi-Engine Production & Shield Screen
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave12d_target_aware_siege_emplacement_multi_engine_and_shield_screen(use_ascension):
    """Emplacement distinguishes Enemy 3 vs Enemy 4; `manage_siege_production` builds Trebuchet /
    Catapult / Ram / Shield via live `rules`; `lead()` issues Portable Shield screen orders."""
    rules = _rules_for(use_ascension)
    p, dh = _make_player(slot=1, rules=rules, pack_id="siege_fortress")
    p.home = (100, 190)

    def _fort_pic(target_slot: int, existing_engines: dict[int, int] | None = None):
        ex = existing_engines or {}
        return {
            "me": 1,
            "tick": 4200,
            "blind": False,
            "home": (100, 190),
            "keeps": {1: (100, 190), 3: (240, 190), 4: (100, 330)},
            "enemies": [3, 4],
            "allies": [],
            "campaign_target": target_slot,
            "joint_target": target_slot,
            "gold": 4000,
            "wood": 200,
            "stone": 120,
            "goods": {works.WOOD: 200, works.STONE: 120, works.IRON: 40},
            "buildings": {facts.ENGINEERS_GUILD_TYPE: 1, facts.MARKET_TYPE: 1, facts.POST_TYPE: 1},
            "units": {
                facts.ENGINEER: 12,
                facts.CROSSBOWMAN: 20,
                **ex,
            },
            "army": {"ranged": list(range(50, 70)), "melee": [], "raiders": []},
            "positions": {nr: (104, 190) for nr in range(50, 70)},
            "kinds": dict.fromkeys(range(50, 70), facts.CROSSBOWMAN),
            "health": dict.fromkeys(range(50, 70), 10000),
            "idle": list(range(50, 70)),
            "hostile": {801: (238, 190), 802: (100, 328)},
            "hostile_kinds": {801: facts.ARCHER, 802: facts.ARCHER},
            "hostile_health": {801: 10000, 802: 10000},
            "hostile_owners": {801: 3, 802: 4},
            "threats": {},
            "approaching": {},
            "defence": {3: 10, 4: 10},
            "defence_kinds": {3: {facts.ARCHER: 12}, 4: {facts.ARCHER: 12}},
            "enemy_fortifications": {
                3: [
                    {"id": 601, "type": 78, "tile": (235, 190)},
                    {"id": 602, "type": 45, "tile": (232, 192)},
                ],
                4: [
                    {"id": 603, "type": 78, "tile": (100, 325)},
                    {"id": 604, "type": 45, "tile": (102, 322)},
                ],
            },
            "enemy_walls": {
                3: [(234, 188 + i) for i in range(20)],
                4: [(92 + i, 324) for i in range(20)],
            },
            "siege_engines": [],
            "own_mobile_siege": [],
            "mobile_siege_kinds": {},
            "siege_tents": [],
            "own_engineers": {nr: (102, 190) for nr in range(300, 312)},
            "idle_engineers": list(range(300, 312)),
            "blocked": [],
            "means": {"fire": 10},
        }

    # 1. Emplacement distinguishes Enemy 3 (east) vs Enemy 4 (south)!
    pic3 = _fort_pic(3)
    pic4 = _fort_pic(4)
    ek_map = {3: (240, 190), 4: (100, 330)}
    tile3 = p._pick_siege_emplacement(
        pic3, facts.TREBUCHET, p.home, (240, 190), frozenset(), ek_map, target_slot=3
    )
    tile4 = p._pick_siege_emplacement(
        pic4, facts.TREBUCHET, p.home, (100, 330), frozenset(), ek_map, target_slot=4
    )
    assert tile3 is not None and tile4 is not None and tile3 != tile4
    assert tile3[0] > tile4[0] and tile4[1] > tile3[1]

    # 2. Multi-engine production: builds Trebuchet first (towers present), then Shield / Ram
    siege_bundle = SimpleNamespace(
        active_strategy="mil.turtle_then_strike",
        economy_intent=SimpleNamespace(action="consolidate_treasury", params={}),
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": 3}),
    )
    p.mind_decision = siege_bundle
    dh.builds.clear()
    p.manage_siege_production(4200, {"tick": 4200}, pic3, mind_bundle=siege_bundle)
    assert dh.builds, "Expected siege tent placement via hands.build"
    assert dh.builds[0][0]["mapper"] == facts.M_MAPPER_TREBUCHET

    # Once Trebuchet + Catapult stand, builds Portable Shield or Battering Ram (NOT catapult-only!)
    dh.builds.clear()
    p._siege_tents_asked.clear()
    pic3_next = _fort_pic(
        3,
        existing_engines={facts.TREBUCHET: 3, facts.CATAPULT: 2},
    )
    p.manage_siege_production(4300, {"tick": 4300}, pic3_next, mind_bundle=siege_bundle)
    assert dh.builds, "Expected secondary siege engine (Shield or Ram)"
    assert dh.builds[0][0]["mapper"] in (
        facts.M_MAPPER_PORTABLE_SHIELD,
        facts.M_MAPPER_BATTERING_RAM,
    )

    # 3. Portable Shield screen orders in `lead()`
    dh.orders.clear()
    pic_shield = dict(
        pic3,
        tick=4400,
        own_mobile_siege=[401],
        mobile_siege_kinds={401: facts.TREBUCHET, 402: facts.PORTABLE_SHIELD},
        positions={
            **pic3["positions"],
            401: (180, 190),
            402: (165, 190),
        },
        kinds={
            **pic3["kinds"],
            401: facts.TREBUCHET,
            402: facts.PORTABLE_SHIELD,
        },
        health={**pic3["health"], 401: 10000, 402: 10000},
        idle=[*pic3["idle"], 401, 402],
        hostile={801: (220, 190)},
        hostile_kinds={801: facts.CROSSBOWMAN},
        hostile_health={801: 10000},
        hostile_owners={801: 3},
        enemy_workers={},
        lords_health={1: 50000, 3: 50000},
        lords_full={1: 50000, 3: 50000},
        enemy_lords={3: 999},
        lord_tiles={1: (100, 190), 3: (240, 190)},
        own_lord=(1, 50000),
        lord_health=50000,
    )
    p.lead({"tick": 4400}, pic_shield)
    shield_moves = [
        (u_list, aim)
        for u_list, what, aim in dh.orders
        if what in hands.TO_A_TILE and 402 in u_list
    ]
    assert shield_moves, f"Expected Portable Shield screen order in lead(), got {dh.orders}"
    dest = shield_moves[0][1]
    assert 180 < dest[0] < 220, (
        f"Shield should screen between trebuchet (180) and shooter (220): {dest}"
    )


# ---------------------------------------------------------------------------
# 7. Mind -> Hand Closure (fear_target, raise_tax_harvest, tribute=0) & SeatView Fairness
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave12d_mind_hand_closure_fear_tax_tribute_and_seat_view_fairness(use_ascension):
    """Verify Mind `fear_target` single source of truth, `raise_tax_harvest`,
    `tribute_surplus_share == 0` sending 0 gold even to wounded ally, and `SeatView`
    strict fairness without relying on foreign `population`/`housing`."""
    rules = _rules_for(use_ascension)

    # A. `fear_target` single source of truth (Hand does NOT overwrite Mind's fear_target!)
    pack_fear = _get_pack(
        "eco_boomer",
        overrides={
            "economy.fear_factor_eco_target": -4,
            "economy.fear_factor_combat_target": 5,
            "team.tribute_surplus_share": 0.0,
        },
    )
    p, dh = _make_player(slot=1, rules=rules, pack=pack_fear)
    p.growing = False
    p.mind_decision = SimpleNamespace(
        active_strategy="eco.growth_first",
        economy_intent=SimpleNamespace(
            action="set_fear_factor",
            params={
                "fear_target": -3,
                "in_combat_fear_phase": False,
                "tax_mode": "raise_tax_harvest",
                "effective_payback_months": 18.0,
            },
        ),
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True},
        ),
        team_intent=SimpleNamespace(
            action="defend_ally",
            params={"tribute_gold": 0, "joint_target": None},
        ),
    )
    pic_fear = {
        "tick": 3600,
        "gold": 3000,
        "food": 120,
        "population": 50,
        "housing": 50,
        "popularity": 96,
        "weekly_change_without_tax": 1.0,
        "tax_level": 4,
        "rations": 2,
        "fear_level": 0,
        "pop_fear": 0.0,
        "approaching": {3: 5},  # local hostiles >= 3 would previously flip war_target=+5!
        "hostile": {901: (130, 190), 902: (131, 190), 903: (132, 190)},
        "buildings": {facts.MARKET_TYPE: 1, facts.GRANARY_TYPE: 1},
        "allies": [2],
        "threats": {2: {910: (180, 190)}},
        "lords_health": {1: 50000, 2: 20000},
        "lords_full": {1: 50000, 2: 50000},
        "enemies": [3],
        "goods": {works.FRUIT: 120},
    }
    fear_plan = p.evaluate_fear(pic_fear)
    assert fear_plan["mind_target"] == -3
    assert fear_plan["level"] == -3

    # B. `raise_tax_harvest` steps tax UP above baseline when popularity headroom allows
    p.rations = 2
    dh.levels.clear()
    p.provide({"tick": 3600, "buildings": {"1:18": 1}}, pic_fear)
    tax_cmds = [lvl for cmd, lvl in dh.levels if cmd == hands.TAX]
    assert tax_cmds, f"Expected tax step-up command under raise_tax_harvest, got {dh.levels}"
    assert tax_cmds[-1] > 4, f"Expected tax > 4 under raise_tax_harvest, got {tax_cmds}"

    # C. `tribute_surplus_share == 0` -> 0 gold gifted even to wounded/threatened ally
    # AND even when explicit `tribute_requests` is present! (Opus B6 tribute guard)
    dh.tributes.clear()
    p._maybe_send_tribute(3600, pic_fear)
    assert dh.tributes == [], f"Expected 0 gold gifted when tribute_surplus_share==0: {dh.tributes}"

    pic_explicit_tribute = dict(
        pic_fear,
        teams={1: 1, 2: 1, 3: 2},
        team=1,
        tribute_requests=[{"to": 2, "ware": facts.WARE_RT["GOLD"], "amount": 500, "urgency": 3.0}],
    )
    p._maybe_send_tribute(3600, pic_explicit_tribute)
    assert dh.tributes == [], (
        f"Expected 0 gold gifted on explicit tribute_requests when tribute_surplus_share==0: {dh.tributes}"
    )
    _decs, sent_explicit = p.send_allied_tribute(
        3600, pic_explicit_tribute, pic_explicit_tribute["tribute_requests"]
    )
    assert sent_explicit == [] and dh.tributes == []

    # D. `SeatView` strict fairness uses `situation.seat_has_fair_presence` (no foreign pop/housing leak!)
    view_fair = {
        "tick": 1200,
        "players": [
            {"slot": 1, "team": 1, "gold": 1000, "population": 30, "housing": 40},
            # Seat 3: genuinely alive (keep building present), even with 0/missing pop/housing
            {"slot": 3, "team": 2, "population": 0, "housing": 0},
            # Seat 4: NO buildings and NO visible units, ONLY private population/housing numbers!
            {"slot": 4, "team": 2, "population": 45, "housing": 64},
        ],
        "buildings": {"1:41": 1, "3:41": 1},
    }
    buildings_by_owner = {1: {41: 1}, 3: {41: 1}}
    assert (
        situation.seat_has_fair_presence(
            3,
            view_fair["players"][1],
            keeps={1: (100, 190), 3: (260, 190)},
            buildings_by_owner=buildings_by_owner,
            fairness_profile="fair_human_strict",
        )
        is True
    )
    assert (
        situation.seat_has_fair_presence(
            4,
            view_fair["players"][2],
            keeps={1: (100, 190), 3: (260, 190)},
            buildings_by_owner=buildings_by_owner,
            fairness_profile="fair_human_strict",
        )
        is False
    )
    sv = build_seat_view(
        view_fair,
        [],
        {1: (100, 190), 3: (260, 190)},
        1,
        fairness="fair_human_strict",
    )
    assert 3 in sv.enemies
    assert 4 not in sv.enemies


# ---------------------------------------------------------------------------
# 8. Astra P1 #8: Raid Attribution & Pending Market Settlement
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave12d_raid_attribution_and_pending_market_settlement(use_ascension):
    """Verify:
    - Raid attribution reads real `raids.marches`/`goals`, counts own raider losses, credits
      combat-proximate kills, and NEVER credits unrelated enemy deaths across the map.
    - Pending market sales/buys do NOT prematurely settle; unchanged stock expires cleanly past
      `expiry_tick` so the AI retries; actual stock delta settles accurately."""
    rules = _rules_for(use_ascension)
    p, dh = _make_player(slot=1, rules=rules, order_ticks=30)

    # --- Part A: Raid attribution (`_update_takings`) ---
    # Committed raiders 501, 502 marching toward Enemy 3's farm at (210, 190)
    p.council.raids.marches = [SimpleNamespace(enemy=3, units=[501, 502])]
    p.council.raids.goals = {501: 7001, 502: 7001}

    vis_t1 = [
        {
            "nr": 501,
            "owner": 1,
            "type": facts.SLAVE,
            "x": 208,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 502,
            "owner": 1,
            "type": facts.SLAVE,
            "x": 209,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 901,
            "owner": 3,
            "type": facts.PEASANT,
            "x": 212,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 902,
            "owner": 4,
            "type": facts.ARAB_SWORDSMAN,
            "x": 360,
            "y": 360,
            "health": 10000,
            "state": 0,
        },
    ]
    pic_t1 = {
        "tick": 3000,
        "blind": False,
        "home": (100, 190),
        "enemies": [3, 4],
        "keeps": {1: (100, 190), 3: (230, 190), 4: (370, 370)},
        "houses": {7001: {"owner": 3}},
        "army": {"raiders": [501, 502], "melee": [], "ranged": []},
        "positions": {501: (208, 190), 502: (209, 190)},
        "kinds": {501: facts.SLAVE, 502: facts.SLAVE},
        "hostile": {
            901: (212, 190),  # right next to committed raiders (dist=3 -> engaged!)
            902: (360, 360),  # 200+ tiles away across map (unrelated enemy death!)
        },
        "hostile_kinds": {901: facts.PEASANT, 902: facts.ARAB_SWORDSMAN},
        "hostile_owners": {901: 3, 902: 4},
        "enemy_workers": {},
        "dead_units": set(),
    }
    p._update_takings(3000, pic_t1, vis_t1, set())
    snap1 = p.takings.snapshot()
    assert snap1["tick"] == 3000

    # Tick 3040: unrelated enemy 902 dies far away -> MUST NOT credit raid kills!
    vis_t2 = [
        {
            "nr": 501,
            "owner": 1,
            "type": facts.SLAVE,
            "x": 208,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 502,
            "owner": 1,
            "type": facts.SLAVE,
            "x": 209,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 901,
            "owner": 3,
            "type": facts.PEASANT,
            "x": 212,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 902,
            "owner": 4,
            "type": facts.ARAB_SWORDSMAN,
            "x": 360,
            "y": 360,
            "health": 0,
            "state": 111,
            "dying": True,
        },
    ]
    pic_t2 = dict(
        pic_t1,
        tick=3040,
        hostile={901: (212, 190)},
        hostile_kinds={901: facts.PEASANT},
        hostile_owners={901: 3},
        dead_units={902},
    )
    p._update_takings(3040, pic_t2, vis_t2, {902})
    e3_t2 = p.takings.book(3)
    e4_t2 = p.takings.book(4)
    assert e3_t2.ticks > 0
    assert p._observed_enemy_deaths.get(4, 0) >= 1
    assert e4_t2.took == 0.0 and e4_t2.verified_soldier_kills == 0, (
        f"Unrelated far-away enemy death was wrongly credited to raid: {e4_t2}"
    )
    assert e3_t2.took == 0.0 and e3_t2.verified_worker_kills == 0

    # Tick 3080: engaged enemy 901 dies next to raiders AND own raider 502 dies -> BOTH attributed!
    vis_t3 = [
        {
            "nr": 501,
            "owner": 1,
            "type": facts.SLAVE,
            "x": 210,
            "y": 190,
            "health": 1000,
            "state": 0,
        },
        {
            "nr": 502,
            "owner": 1,
            "type": facts.SLAVE,
            "x": 209,
            "y": 190,
            "health": 0,
            "state": 111,
            "dying": True,
        },
        {
            "nr": 901,
            "owner": 3,
            "type": facts.PEASANT,
            "x": 212,
            "y": 190,
            "health": 0,
            "state": 111,
            "dying": True,
        },
    ]
    pic_t3 = dict(
        pic_t2,
        tick=3080,
        army={"raiders": [501], "melee": [], "ranged": []},
        positions={501: (210, 190)},
        kinds={501: facts.SLAVE},
        hostile={},
        hostile_kinds={},
        hostile_owners={},
        dead_units={901, 502},
    )
    p._update_takings(3080, pic_t3, vis_t3, {901, 502})
    e3_t3 = p.takings.book(3)
    assert e3_t3.took > 0.0 and e3_t3.verified_worker_kills >= 1, (
        f"Engaged enemy kill near raiders was NOT credited: {e3_t3}"
    )
    assert e3_t3.lost > 0.0 and e3_t3.verified_own_losses >= 1, (
        f"Own committed raider loss was NOT credited: {e3_t3}"
    )

    # --- Part B: Pending market settlement (sell & buy expiry + retry + real settle) ---
    pic_trade = {
        "tick": 5000,
        "gold": 400,
        "wood": 20,
        "stone": 40,
        "food": 50,
        "population": 10,
        "housing": 24,
        "popularity": 80,
        "rations": 2,
        "tax_level": 4,
        "goods": {works.WOOD: 20, works.STONE: 40, works.IRON: 20, works.FRUIT: 50},
        "buildings": {
            facts.MARKET_TYPE: 1,
            facts.GRANARY_TYPE: 1,
            p.types[growth.APPLE_FARM]: 2,
        },
        "enemies": [],
        "approaching": {},
        "threats": {},
        "siege_engines": [],
        "means": {"fire": 4},
    }
    p.open_needs = []
    p.keep = {}
    p.wood_most = 20

    # Tick 5000: sell IRON queued -> pending ONLY, NOT prematurely credited to `p.sales`!
    p.trade({"tick": 5000}, pic_trade)
    assert works.IRON in dh.sales
    assert p.sales.get(works.IRON, 0) == 0, "Queued sale must NOT immediately credit p.sales!"
    assert (works.IRON, "sell") in p.market_pending

    # Tick 5015 (before expiry 5030), stock unchanged -> NOT retried, still 0 credited
    n_iron_before = dh.sales.count(works.IRON)
    p.trade({"tick": 5015}, dict(pic_trade, tick=5015))
    assert dh.sales.count(works.IRON) == n_iron_before
    assert p.sales.get(works.IRON, 0) == 0

    # Tick 5035 (past expiry 5030), stock STILL unchanged -> expires cleanly & RETRIES!
    p.trade({"tick": 5035}, dict(pic_trade, tick=5035))
    assert dh.sales.count(works.IRON) == n_iron_before + 1, "Expired pending sell must retry!"
    assert p.sales.get(works.IRON, 0) == 0, "Expired unchanged sell must NOT credit phantom sale!"
    assert any(
        op["ware"] == works.IRON and op["direction"] == "sell" for op in p._market_expired_ops
    )

    # Tick 5045: stock ACTUALLY drops (20 -> 15) -> sale settles & credits `p.sales[IRON]`!
    pic_dropped = dict(
        pic_trade,
        tick=5045,
        goods={**pic_trade["goods"], works.IRON: 15},
    )
    p.trade({"tick": 5045}, pic_dropped)
    assert p.sales.get(works.IRON, 0) == 5, f"Settled sale must credit 5 iron: {p.sales}"

    # Buy expiry & rollback: record pending ALE buy at tick 5100, unchanged past expiry -> rolls back!
    p.awaited[works.ALE] = (0, 5100, 5)
    p.bought[works.ALE] = 5
    p._record_pending_market(works.ALE, "buy", 5, 0, 5100)
    p.arrived(5135, {works.ALE: 0})
    assert works.ALE not in p.awaited
    assert (works.ALE, "buy") not in p.market_pending
    assert p.bought.get(works.ALE, 0) == 0


# ---------------------------------------------------------------------------
# 9. Opus B5 — Ascension Live Path `probe_balance()` Re-Applies `frozen_prior`
# ---------------------------------------------------------------------------


def test_opus_b5_probe_balance_reapplies_frozen_prior_and_reports_mismatch(monkeypatch):
    """Opus B5: On the live Ascension path (`make()` starts Vanilla with `probe_rules=True`,
    then Tick-0 `probe_balance()` switches to live Ascension 1.2.0 rules):
    1. Matching `frozen_prior` MUST populate `known`, `told_worth`, `learnt`,
       `council.strikes.aims.learnt`, and `YieldMemory` cells identically to direct construction!
    2. Mismatched `frozen_prior` fingerprint MUST explicitly record `_frozen_prior_mismatch`,
       emit a warning, and refuse to silently apply wrong-balance entries!"""
    asc = _ascension_rules()
    asc_probed = dataclasses.replace(
        asc,
        capabilities=dataclasses.replace(asc.capabilities, building_costs=True),
    )
    asc_fp = corpus.balance_fingerprint(asc_probed)
    van_fp = corpus.balance_fingerprint(corpus.VANILLA)

    # Build a rich YieldMemory + learnt + known prior pinned to Ascension 1.2.0 + eco_boomer
    ym = yield_memory.YieldMemory()
    for _ in range(4):
        ym.observe(asc_probed, works.IRON, 12.0, 29.5, workers=2.0)
        ym.observe(asc_probed, works.WOOD, 10.0, 18.0, workers=1.0)
    ym_dict = ym.to_dict()
    assert len(ym_dict.get("entries") or ()) == 2

    pack_eb = _get_pack("eco_boomer")
    ref_direct, _ = _make_player(slot=1, rules=asc_probed, pack=pack_eb, frozen=True)
    pol_fp = ref_direct._policy_fingerprint()
    asc_prior = {
        "balance_fingerprint": asc_fp,
        "policy_fingerprint": pol_fp,
        "known": {works.IRON: 31.25, works.WOOD: 19.5},
        "learnt": [1.35, 1.42],
        "yield_memory": ym_dict,
        "months": 8,
    }

    # Reference: direct Ascension construction with `frozen_prior`
    p_direct, _ = _make_player(
        slot=1,
        rules=asc_probed,
        pack=pack_eb,
        frozen=True,
        frozen_prior=asc_prior,
    )
    p_direct.learn(100)

    # Live path (`make()` starts Vanilla with `rules=None, probe_rules=True`, then Tick-0 probe!)
    say_log: list[str] = []
    dh_live = _DummyHands()
    p_live = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        say_log.append,
        order_ticks=30,
        slot=1,
        rules=None,
        probe_rules=True,
        frozen=True,
        frozen_prior=asc_prior,
        physics_priors=True,
    )
    p_live.slot = 1
    p_live.hands = dh_live
    p_live._bind_mind_pack(pack_eb, slot=1, explicit=True)

    # Before Tick-0 probe, player is still on Vanilla so Ascension prior has not applied yet
    assert p_live.learnt == []
    assert p_live._frozen_prior_applied is False
    assert p_live._frozen_prior_mismatch is None

    # Stub `corpus.probe_live` to return canonical Ascension 1.2.0 rules with building_costs=True
    monkeypatch.setattr(
        run.corpus,
        "probe_live",
        lambda _peek, player_slot=None, base=None: asc_probed,
    )
    p_live.probe_balance({"tick": 0})
    p_live.learn(100)

    assert p_live._frozen_prior_applied is True
    assert p_live._frozen_prior_mismatch is None
    assert p_live.known == p_direct.known == {works.IRON: 31.25, works.WOOD: 19.5}
    assert p_live.told_worth == p_direct.told_worth
    assert p_live.learnt == p_direct.learnt == [1.35, 1.42]
    assert p_live.council.strikes.aims.learnt == [1.35, 1.42]
    assert p_live.yield_mem.to_dict()["entries"] == p_direct.yield_mem.to_dict()["entries"]
    assert len(p_live.yield_mem.to_dict()["entries"]) == 2

    # Mismatched fingerprint case: Vanilla-pinned prior probed on live Ascension rules!
    mismatch_msgs: list[str] = []
    wrong_prior = {
        "balance_fingerprint": van_fp,
        "policy_fingerprint": pol_fp,
        "known": {works.IRON: 99.0},
        "learnt": [2.5],
        "yield_memory": ym_dict,
        "months": 4,
    }
    p_bad = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        mismatch_msgs.append,
        order_ticks=30,
        slot=2,
        rules=None,
        probe_rules=True,
        frozen=True,
        frozen_prior=wrong_prior,
        physics_priors=True,
    )
    p_bad.slot = 2
    p_bad.hands = _DummyHands()
    p_bad._bind_mind_pack(pack_eb, slot=2, explicit=True)
    p_bad.probe_balance({"tick": 0})
    p_bad.learn(100)

    assert p_bad._frozen_prior_applied is False
    assert p_bad._frozen_prior_mismatch is not None
    assert p_bad._frozen_prior_mismatch["expected_balance_fingerprint"] == asc_fp
    assert p_bad._frozen_prior_mismatch["prior_balance_fingerprint"] == van_fp
    assert p_bad.learnt == []
    assert p_bad.known == {}
    assert len(p_bad.yield_mem.to_dict().get("entries") or ()) == 0
    assert any("mismatch" in m.lower() for m in mismatch_msgs)


# ---------------------------------------------------------------------------
# 10. Opus B4 Runtime Dispatch: `hand_on()` Wall-Breach (`attack_ground` / `mauer`)
# ---------------------------------------------------------------------------


def test_opus_b4_hand_on_dispatches_attack_ground_for_dummy_and_real_hands():
    """Verify `Player.hand_on()` cleanly dispatches `attack_ground` orders for terrain walls
    on BOTH `_DummyHands` and real `hands.Hands` (bridge `angriff.mauer` wire payload)."""
    # 1. DummyHands path
    p_dummy, dh = _make_player(slot=1)
    wall_order = {
        "mode": "strike",
        "verb": "attack_ground",
        "units": [301, 302],
        "to": (265, 200),
        "because": {"reason": "campaign_assault", "place": 3, "role": "siege_breach_wall"},
    }
    p_dummy.hand_on(2000, [wall_order], {301: (220, 200), 302: (215, 204)})
    assert dh.orders == [([301, 302], "attack_ground", (265, 200))]

    # 2. Real `hands.Hands` path -> sends correlated bridge `angriff` with exact `mauer` payload + `ref`
    sent_wire: list[list[dict]] = []

    def _fake_send(cmds):
        sent_wire.append(list(cmds))
        out = ["ANGRIFF eingereiht Tick 2000: 2 Einheiten, Schlange 1"]
        for cmd in cmds:
            ref = (cmd.get("angriff") or {}).get("ref")
            if ref:
                out.append(
                    f"DISPATCH_RESULT ref={ref} status=dispatched reason=ok art=23 commands=2 tick=2000"
                )
        return out

    p_real, _ = _make_player(slot=1)
    p_real.hands = hands.Hands(_fake_send, 1)
    p_real.hand_on(2000, [wall_order], {301: (220, 200), 302: (215, 204)})
    assert len(sent_wire) == 1
    assert len(sent_wire[0]) == 1
    wire_cmd = sent_wire[0][0]
    assert wire_cmd["player"] == 1
    assert wire_cmd["angriff"]["einheiten"] == [301, 302]
    assert wire_cmd["angriff"]["mauer"] == {
        "x": 265,
        "y": 200,
        "owner": 3,
        "exact": True,
        "radius": 0,
    }
    assert wire_cmd["angriff"].get("ref")


# ---------------------------------------------------------------------------
# 11. Opus N1 & N2 — Real Journal Schema Closure (`attack_ground` & `frozen_prior_mismatch`)
# ---------------------------------------------------------------------------


def _attach_real_journal(player, folder: Path, *, seat: int = 1, ident: str = "abcd12340000"):
    """Attach and open a real `record.Journal` on `player` writing to `folder`."""
    when = datetime.datetime(2026, 12, 31, 12, 0, 0, tzinfo=datetime.timezone.utc)
    game = {
        "instance": "vanilla",
        "folder": str(folder),
        "exe_bytes": 8383664,
        "extensions": [{"name": "Selfaware-AI", "version": "0.2.0"}],
    }
    j = run.record.Journal(
        str(folder),
        game,
        lambda: when,
        lambda: ident,
        lambda _msg: None,
        commit="test123",
        seat=seat,
    )
    j.enter(
        {"tick": 0, "map": "Close Encounters", "seed": 1798114976},
        [{"place": seat, "ai_type": 17, "population": 0, "housing": 0}],
    )
    player.journal = j
    return j


def test_opus_n1_attack_ground_and_move_written_to_real_journal_and_booked(tmp_path):
    """Opus N1 regression: attaching a real `record.Journal` to `Player` and calling
    `hand_on(2000, [attack_ground order, move order], ...)` MUST raise ZERO `ValueError`,
    write both orders cleanly to the journal, and book the second move order with `Council`."""
    wall_order = {
        "mode": "strike",
        "verb": "attack_ground",
        "units": [301, 302],
        "to": (265, 200),
        "because": {"reason": "campaign_assault", "place": 3, "role": "siege_breach_wall"},
    }
    move_order = {
        "mode": "strike",
        "verb": "move",
        "units": [401, 402],
        "to": (245, 200),
        "because": {"reason": "campaign_assault", "place": 3},
    }
    positions = {
        301: (220, 200),
        302: (215, 204),
        401: (210, 200),
        402: (212, 202),
    }

    # 1. DummyHands with real record.Journal
    p_dummy, dh = _make_player(slot=1)
    j_dummy = _attach_real_journal(p_dummy, tmp_path / "dummy", seat=1, ident="1111aaaa0000")
    p_dummy.council.told[401] = [0, (0, 0)]
    p_dummy.council.told[402] = [0, (0, 0)]

    p_dummy.hand_on(2000, [wall_order, move_order], positions)
    j_dummy.close()

    assert dh.orders == [
        ([301, 302], "attack_ground", (265, 200)),
        ([401, 402], "walk", (245, 200)),
    ]
    assert p_dummy.council.told[401][1] == (245, 200)
    assert p_dummy.council.told[402][1] == (245, 200)

    orders_dummy = [
        line for line in run.record.read(j_dummy.record.path) if line["kind"] == "order"
    ]
    assert [o["verb"] for o in orders_dummy] == ["attack_ground", "move"]
    assert orders_dummy[0]["tick"] == 2000
    assert orders_dummy[0]["to"] == [265, 200]
    assert orders_dummy[0]["units"] == [301, 302]
    assert orders_dummy[0]["answer"] == "queued"
    assert orders_dummy[1]["tick"] == 2000
    assert orders_dummy[1]["around"] == [245, 200]
    assert orders_dummy[1]["to"] == [245, 200]
    assert orders_dummy[1]["units"] == [401, 402]
    assert orders_dummy[1]["answer"] == "queued"

    # 2. Real hands.Hands mixed dispatch (`angriff.mauer` + `lauf`) with real record.Journal
    def _fake_send(cmds):
        out = []
        for idx, cmd in enumerate(cmds, 1):
            if "angriff" in cmd:
                ang = cmd["angriff"]
                cnt = len(ang.get("einheiten") or ())
                out.append(f"ANGRIFF eingereiht Tick 2000: {cnt} Einheiten, Schlange {idx}")
                ref = ang.get("ref")
                if ref:
                    out.append(
                        f"DISPATCH_RESULT ref={ref} status=dispatched reason=ok art=23 commands={cnt} tick=2000"
                    )
        return out or ["OK"]

    p_real, _ = _make_player(slot=1)
    real_h = hands.Hands(_fake_send, 1)
    real_h.targets = lambda walks: [tuple(aim) for _units, aim in walks]
    real_h.in_the_middle = lambda _goes: []
    real_h.broken_off = lambda whose, go: (whose, go)
    p_real.hands = real_h
    j_real = _attach_real_journal(p_real, tmp_path / "real", seat=1, ident="2222bbbb0000")
    p_real.council.told[401] = [0, (0, 0)]
    p_real.council.told[402] = [0, (0, 0)]

    p_real.hand_on(2000, [wall_order, move_order], positions)
    j_real.close()

    assert p_real.council.told[401][1] == (245, 200)
    assert p_real.council.told[402][1] == (245, 200)
    orders_real = [line for line in run.record.read(j_real.record.path) if line["kind"] == "order"]
    assert [o["verb"] for o in orders_real] == ["attack_ground", "move"]
    assert orders_real[0]["to"] == [265, 200] and orders_real[0]["answer"] == "queued"
    assert orders_real[1]["to"] == [245, 200] and orders_real[1]["answer"] == "queued"


def test_opus_n2_frozen_prior_mismatch_real_journal_probe_balance_and_bind_mind_pack(
    monkeypatch, tmp_path
):
    """Opus N2 regression: attaching a real `record.Journal` to a `Player` with a Vanilla-pinned
    `frozen_prior` and `probe_live` stubbed to Ascension MUST allow BOTH `probe_balance()` AND
    `_bind_mind_pack()` to succeed with ZERO `TypeError`/`ValueError`, emit `frozen_prior_mismatch`
    events into the real journal, speak the warning, and refuse to apply the mismatched prior."""
    asc = _ascension_rules()
    asc_probed = dataclasses.replace(
        asc,
        capabilities=dataclasses.replace(asc.capabilities, building_costs=True),
    )
    asc_fp = corpus.balance_fingerprint(asc_probed)
    van_fp = corpus.balance_fingerprint(corpus.VANILLA)

    pack_eb = _get_pack("eco_boomer")
    pack_sov = _get_pack("sovereign")
    ref_van, _ = _make_player(slot=1, rules=corpus.VANILLA, pack=pack_eb, frozen=True)
    pol_fp_eb = ref_van._policy_fingerprint()

    ym = yield_memory.YieldMemory()
    for _ in range(4):
        ym.observe(corpus.VANILLA, works.IRON, 12.0, 29.5, workers=2.0)

    vanilla_prior = {
        "balance_fingerprint": van_fp,
        "policy_fingerprint": pol_fp_eb,
        "known": {works.IRON: 88.0},
        "learnt": [2.25],
        "yield_memory": ym.to_dict(),
        "months": 5,
    }

    monkeypatch.setattr(
        run.corpus,
        "probe_live",
        lambda _peek, player_slot=None, base=None: asc_probed,
    )

    say_log: list[str] = []
    p = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        say_log.append,
        order_ticks=30,
        slot=2,
        rules=None,
        probe_rules=True,
        frozen=True,
        frozen_prior=vanilla_prior,
        physics_priors=True,
    )
    p.slot = 2
    p.hands = _DummyHands()
    j = _attach_real_journal(p, tmp_path / "probe_and_bind", seat=2, ident="3333cccc0000")

    # Bind pack before Tick-0 probe, then run probe_balance() -> switches Vanilla -> Ascension!
    p._bind_mind_pack(pack_eb, slot=2, explicit=True)
    p.probe_balance({"tick": 0})
    p.learn(100)

    assert p._frozen_prior_applied is False
    assert p._frozen_prior_mismatch is not None
    assert p._frozen_prior_mismatch["expected_balance_fingerprint"] == asc_fp
    assert p._frozen_prior_mismatch["prior_balance_fingerprint"] == van_fp
    assert p._frozen_prior_mismatch["expected_policy_fingerprint"] == pol_fp_eb
    assert p._frozen_prior_mismatch["prior_policy_fingerprint"] == pol_fp_eb
    assert p._frozen_prior_mismatch["rules_name"] == asc_probed.name
    assert p._frozen_prior_mismatch["tick"] == 0
    assert p.learnt == []
    assert p.known == {}
    assert len(p.yield_mem.to_dict().get("entries") or ()) == 0
    assert any("mismatch" in msg.lower() for msg in say_log)

    # Now re-bind another Mind pack AFTER Tick-0 probe (`_rules_probed == True`) ->
    # `_bind_mind_pack()` MUST ALSO log `frozen_prior_mismatch` cleanly without TypeError/ValueError!
    say_count_before_bind = len(say_log)
    p._bind_mind_pack(pack_sov, slot=2, explicit=True)
    pol_fp_sov = p._policy_fingerprint()
    assert pol_fp_sov != pol_fp_eb
    assert p._frozen_prior_applied is False
    assert p._frozen_prior_mismatch["expected_policy_fingerprint"] == pol_fp_sov
    assert p.learnt == []
    assert p.known == {}
    assert len(say_log) > say_count_before_bind
    assert "mismatch" in say_log[-1].lower()

    j.close()
    events = [
        line
        for line in run.record.read(j.record.path)
        if line["kind"] == "event" and line.get("name") == "frozen_prior_mismatch"
    ]
    assert len(events) == 2
    assert events[0]["tick"] == 0
    assert events[0]["expected_balance_fingerprint"] == asc_fp
    assert events[0]["prior_balance_fingerprint"] == van_fp
    assert events[0]["expected_policy_fingerprint"] == pol_fp_eb
    assert events[0]["prior_policy_fingerprint"] == pol_fp_eb
    assert events[0]["rules_name"] == asc_probed.name
    assert events[1]["expected_balance_fingerprint"] == asc_fp
    assert events[1]["prior_balance_fingerprint"] == van_fp
    assert events[1]["expected_policy_fingerprint"] == pol_fp_sov
    assert events[1]["prior_policy_fingerprint"] == pol_fp_eb
    assert events[1]["rules_name"] == asc_probed.name
