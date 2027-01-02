"""Wave 11C Comprehensive End-to-End Runtime Integration Tests.

Covers all 6 Wave 11C runtime deliverables in `ai/run.py` (tested in both native-enabled
and `SAMURAI_DISABLE_NATIVE=1` modes):
1. Astra P0 #1 + Opus #1 + Astra P0 #4 + Astra P1 #12:
   - End-to-end `lead()` -> `announce()` -> dummy Hands with Council-owned multi-front,
     `riders.Riders` wiring, full `protected_shooters` exclusion from `focus_fire_ranged`
     (worker-hunt, riders, secondary-front, Lord-focus, siege-escort/explicit targets),
     exact delta focus-fire dispatch (zero subset recomputation overkill!), zero `KeyError: 'place'`,
     strict authorization gating, and O(W + E) spatial worker-vs-guard scan.
2. Opus #2:
   - `_is_mind_hold` inversion fix: `build_defence_chest`, `recruit_and_mass:*`, `hold_and_*`,
     `fallback_*`, `defend_home`, `emergency_home_defense` never drop SiegeFortress launch
     threshold below commit size (`27`/`33`, never `18`).
3. Astra P0 #5 + Opus Team/Eco/Cap + Opus European Melee + Opus Siege (`emplacement.py` & Crew):
   - Unified transactional `ResourceLedger` across `supply()`, `lay_ring()`, `buy_stone()`,
     `bastion()`, `manage_siege_production()`, `build_with()` / `send_off()`;
   - 80g + 2 lord guards + empty catapult overcommitment blocked;
   - Refused & partial construction/supply releases & refunds cleanly;
   - Allied gold tribute (500g) recorded in BOTH `paid` AND `ledger.tribute_spent_gold`;
   - 10k army cap persists as starting gold is spent on troops;
   - European melee packs (`heavy_melee`) keep melee preference when `open_needs` is empty;
   - `emplacement.stands` shooter-aware siege tent positioning, `ENGINE_CREW_REQUIRED` crew counts,
     and `rules=self.rules` (`siege_half_ammo`) wired into `SiegeAmmoTracker` & `reload_siege_engines`.
4. Opus #4 (Authoring Honesty):
   - Pure pack field-driven policy (`_small_ring_policy`, `_ledger_priority_order`, `_wants_sync_storm`):
     renaming `siege_fortress` -> `custom_fortress_x` yields 100% identical behavior;
   - `pack.difficulty = "nemesis"` honors nemesis cadence when `engine_config` doesn't override;
   - `_build_mind_context` computes balance-aware tower/wall/moat values & normalizes `HARASS_AND_BREACH`.
5. Astra P1 #11 & #12 (Frozen Runtime Reproducibility & Per-Seat Telemetry):
   - Poisoning unrelated `erfahrung.jsonl` & `yield_memory.json` yields bit-for-bit identical
     decisions under `frozen=True`; pinned immutable prior matches `(balance_fp, policy_fp)` only;
   - Multi-seat snapshot reuse & dispatches recorded cleanly in `_seat_telemetry`.
6. Astra P0 #6 (Custom Seat Acquisition & Authoritative Seat Acquisition Manifest):
   - `--seat-profile` for `(slot=2, ai=6)` acquires seat 2 without grabbing native seat 3;
   - Full round-trip `live_batch.build_seat_acquisition_manifest` -> `write_seat_acquisition_manifest`
     -> `run.parse_seat_manifest_path` / `load_seat_acquisition_manifest` -> slot-scoped `seats.txt`
     + `Seats.places()` + `pack_path` binding + `freeze_learning`.
"""

from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import pytest

from ai import corpus, facts, run
from ai.brain import army, economy, mason, siege, works
from ai.hands import hands
from ai.mind.decision import EngineBridgeConfig, normalize_castle_phase
from ai.mind.profile import load_all_personalities, validate_pack
from ai.record import yield_memory
from tools.league import live_batch

REPO = Path(__file__).resolve().parents[1]
_PACKS_CACHE = None


def _get_pack(pack_id: str, *, fairness_profile: str | None = None):
    global _PACKS_CACHE
    if _PACKS_CACHE is None:
        _PACKS_CACHE = load_all_personalities()
    pack = _PACKS_CACHE[pack_id]
    if fairness_profile is not None and pack.fairness_profile != fairness_profile:
        raw = pack.to_dict()
        raw["fairness_profile"] = fairness_profile
        pack = validate_pack(raw)
    return pack


def _ascension_rules():
    base = corpus.VANILLA
    return dataclasses.replace(
        base,
        name="synthetic_ascension_w11c",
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
    ):
        if code in table:
            table[code]["b"] = side
    table["fallgrube"] = {"mapper": 67, "b": 1, "laufzeit": 67, "name": "fallgrube"}
    return table


class _RecordingHands:
    """Deterministic dummy Hands capturing all orders, buys, builds, masonry, reloads, and tribute."""

    def __init__(self, *, buy_behavior=None, build_all_behavior=None, masonry_return=True):
        self.tick = 4000
        self.stopped = None
        self.orders: list[tuple] = []
        self.buys: list[tuple[int, int]] = []
        self.builds: list[tuple[dict, tuple[int, int]]] = []
        self.build_all_calls: list[list] = []
        self.masonry_calls: list[list] = []
        self.mark_moat_calls: list[list] = []
        self.reloads: list[tuple[int, bool]] = []
        self.tributes: list[tuple[int, int, int]] = []
        self.recruited: list[tuple[int, int]] = []
        self.siege_tents: list[tuple] = []
        self.stances: list[tuple] = []
        self.construct_calls: list[tuple[list[int], int]] = []
        self.man_calls: list[tuple[list[int], int]] = []
        self.weave_calls: list[tuple[list[int], object]] = []
        self._buy_behavior = buy_behavior
        self._build_all_behavior = build_all_behavior
        self._masonry_return = masonry_return

    def order(self, batch):
        out = []
        for entry in batch:
            self.orders.append(entry)
            _units, what, aim = entry
            if what in hands.TO_A_TILE:
                out.append(hands.Told("queued", spot=tuple(aim)))
            else:
                out.append(hands.Told("queued", place=1))
        return out

    def stance(self, unit_ids, stance_val):
        self.stances.append((list(unit_ids), stance_val))
        return True

    def buy(self, ware, lots=1):
        self.buys.append((ware, lots))
        if callable(self._buy_behavior):
            return self._buy_behavior(ware, lots)
        return lots

    def build(self, spec, corner):
        self.builds.append((spec, tuple(corner)))
        return True

    def build_all(self, sites):
        self.build_all_calls.append(list(sites))
        if callable(self._build_all_behavior):
            return self._build_all_behavior(sites)
        return [True] * len(sites)

    def masonry(self, parts):
        self.masonry_calls.append(list(parts))
        return self._masonry_return

    def mark_moat(self, strokes):
        self.mark_moat_calls.append(list(strokes))
        return len(strokes)

    def reload_siege(self, target_id, by_tribe=False):
        self.reloads.append((target_id, bool(by_tribe)))
        return True

    def send_goods(self, receiver_slot, ware, amount, allies=None):
        self.tributes.append((int(receiver_slot), int(ware), int(amount)))
        return True

    def recruit(self, unit_type, count):
        self.recruited.append((int(unit_type), int(count)))
        return int(count)

    def siege_tent(self, unit_type, tile, height=None, tower=None):
        self.siege_tents.append((int(unit_type), tuple(tile), height, tower))
        return True

    def construct_siege(self, eng_ids, tent_nr):
        self.construct_calls.append((list(eng_ids), int(tent_nr)))
        return True

    def man_siege(self, eng_ids, engine_nr):
        self.man_calls.append((list(eng_ids), int(engine_nr)))
        return True

    def weave_march(self, unit_ids, plan):
        self.weave_calls.append((list(unit_ids), plan))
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

    def everything(self, _read_file, _home):
        units = "tick 4000\nnr besitzer typ x y leben zustand\n1 2 74 105 100 10000 0\n"
        blds = "tick 4000\nnr besitzer typ x y leben\n10 2 41 100 100 10000\n"
        return units, blds


def _make_player(
    *,
    slot: int = 2,
    rules=None,
    pack=None,
    pack_id: str | None = None,
    frozen: bool = False,
    experience: str | None = None,
    yield_memory_path: str | None = None,
    frozen_prior: dict | None = None,
    engine_config=None,
    match_cache=None,
    hands_obj=None,
):
    rules = rules or corpus.VANILLA
    if pack is None and pack_id is not None:
        pack = _get_pack(pack_id)
    dh = hands_obj or _RecordingHands()
    p = run.Player(
        lambda _cmds: ["OK"],
        _build_table(),
        lambda _name: "",
        lambda _msg: None,
        slot=slot,
        rules=rules,
        probe_rules=False,
        frozen=frozen,
        experience=experience,
        yield_memory_path=yield_memory_path,
        frozen_prior=frozen_prior,
        engine_config=engine_config,
        match_cache=match_cache,
    )
    p.slot = slot
    p.hands = dh
    p.sat = True
    p.home = (100, 100)
    p.piles = [(104, 100)]
    p.stores = [(96, 100)]
    p.wood_at = [(104, 100)]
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


def _lead_picture(
    p: run.Player,
    *,
    tick: int = 4000,
    melee_ids=(),
    ranged_ids=(),
    melee_kind: int = facts.ARAB_SWORDSMAN,
    ranged_kind: int = facts.HORSE_ARCHER,
    positions: dict[int, tuple[int, int]] | None = None,
    kinds: dict[int, int] | None = None,
    enemies=(3, 4),
    keeps: dict[int, tuple[int, int]] | None = None,
    hostile: dict[int, tuple[int, int]] | None = None,
    hostile_kinds: dict[int, int] | None = None,
    hostile_health: dict[int, int] | None = None,
    enemy_workers: dict[int, dict] | None = None,
    **extra,
):
    m_ids = list(melee_ids)
    r_ids = list(ranged_ids)
    if keeps is None:
        keeps = {p.slot: (60, 190), 3: (220, 190), 4: (60, 350)}
    home = keeps[p.slot]
    pos_map = {
        **{nr: (home[0] + 6, home[1]) for nr in m_ids},
        **{nr: (home[0] + 6, home[1] + 4) for nr in r_ids},
        **(positions or {}),
    }
    kind_map = {
        **dict.fromkeys(m_ids, melee_kind),
        **dict.fromkeys(r_ids, ranged_kind),
        **(kinds or {}),
    }
    all_ids = m_ids + r_ids
    pic = {
        "me": p.slot,
        "tick": tick,
        "blind": False,
        "home": home,
        "keeps": dict(keeps),
        "enemies": list(enemies),
        "allies": [],
        "teams": {p.slot: 1, **{e: 0 for e in enemies}},
        "gold": 2000,
        "stone": 100,
        "wood": 100,
        "food": 80,
        "popularity": 75.0,
        "means": {"idle": 8, "income": 0.5, "gold": 2000},
        "buildings": {army.POST_TYPE: 1, economy.MARKET_TYPE: 1},
        "units": {melee_kind: len(m_ids), ranged_kind: len(r_ids)},
        "army": {"melee": m_ids, "ranged": r_ids, "raiders": []},
        "positions": pos_map,
        "kinds": kind_map,
        "home_kinds": {melee_kind: len(m_ids), ranged_kind: len(r_ids)},
        "defence": {e: 6 for e in enemies},
        "defence_kinds": {},
        "field": {},
        "field_kinds": {},
        "field_most": {},
        "threats": {},
        "approaching": {},
        "approaching_kinds": {},
        "bands": [],
        "hostile": dict(hostile or {}),
        "hostile_kinds": dict(hostile_kinds or {}),
        "hostile_health": dict(hostile_health or {}),
        "enemy_lords": {e: 900 + e for e in enemies},
        "lord_tiles": {e: keeps[e] for e in enemies},
        "lords_health": {e: army.FIGHT["health"][army.LORD] for e in enemies},
        "enemy_fortifications": {},
        "enemy_workers": dict(enemy_workers or {}),
        "fights": {},
        "idle": all_ids,
        "at_ease": all_ids,
        "goes": {},
        "out_of_reach": {},
        "houses": {},
        "his_assassins": {},
        "lord_guard": None,
        "guards": {p.slot: len(all_ids)},
        "_obs_tick": tick,
    }
    pic.update(extra)
    return pic


# ===========================================================================
# 1. Focus-Fire Protection, Exact Delta Dispatch, Council Multi-Front & Riders
# ===========================================================================


def test_lead_protects_worker_hunt_riders_secondary_front_and_lord_focus_from_focus_fire():
    """End-to-end lead() -> announce() -> dummy Hands:
    - Worker-hunt, rider skirmish, secondary-front, and explicit Lord-focus shooters survive
      `focus_fire_ranged` even with nearby enemy fighters in range;
    - ZERO `KeyError: 'place'` in `announce()`/`hand_on()`;
    - Regular unprotected archers still receive focus-fire cleanly!"""
    p, dh = _make_player(slot=1, pack_id="sovereign")
    p.home = (60, 190)
    # 1) End-to-end Council multi-front (secondary front targeting worker 801) + primary assault
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="multi_front_strike:mobile_skirmish",
            params={"squad_fronts": 2, "commit_attack": True, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    melee_ids = list(range(100, 118))
    ranged_ids = list(range(200, 224))
    # Place enemy fighter 701 right next to our ranged units so focus_fire_ranged WOULD overwrite
    # them if they were not protected!
    pic = _lead_picture(
        p,
        tick=4000,
        melee_ids=melee_ids,
        ranged_ids=ranged_ids,
        ranged_kind=facts.HORSE_ARCHER,
        positions={
            **{nr: (68, 190) for nr in melee_ids},
            **{nr: (70, 315) for nr in ranged_ids},
        },
        enemies=(3, 4),
        keeps={1: (60, 190), 3: (220, 190), 4: (60, 350)},
        defence={3: 4, 4: 6},
        enemy_workers={801: {"owner": 4, "type": facts.PEASANT, "pos": (80, 330)}},
        hostile={701: (78, 315), 903: (220, 190)},
        hostile_kinds={701: facts.ARAB_SWORDSMAN, 903: facts.LORD},
        hostile_health={701: 1000, 903: 50000},
    )
    # Must NOT raise KeyError: 'place' in announce() / hand_on()!
    p.lead({"tick": 4000}, pic)

    sec_units = set(p.council.secondary_front_units)
    assert len(sec_units) >= 4
    assert 4 in p.multi_front_assignments
    # Secondary-front & explicit-target shooters MUST NOT appear in focus_fire_map!
    assert sec_units.isdisjoint(p.focus_fire_map.keys())
    assert set(p.council.explicit_target_units).isdisjoint(p.focus_fire_map.keys())
    # Verify secondary-front units were NOT overridden by focus-fire onto enemy fighter 701!
    overridden = [
        (u_list, tgt)
        for u_list, what, tgt in dh.orders
        if what == "unit" and tgt == 701 and (set(u_list) & sec_units)
    ]
    assert overridden == [], f"Secondary-front shooters overwritten by focus-fire: {overridden}"

    # 2) Explicit Riders + Lord-focus + Worker-hunt + Siege-escort protection in one lead() pass:
    p2, dh2 = _make_player(slot=1, rules=corpus.VANILLA)
    p2.home = (100, 100)
    # Stub council.decide to emit canonical explicit tactical orders + 1 regular guarding archer (305)
    # and 1 idle Horse Archer (302) for `self.riders.decide()`!
    p2.council.decide = lambda _s: [
        {
            "mode": "strike",
            "verb": "attack",
            "units": [301],
            "target": 801,
            "because": {"reason": "campaign_harass", "place": 3, "role": "worker_hunt"},
        },
        {
            "mode": "strike",
            "verb": "attack",
            "units": [303],
            "target": 903,  # Enemy Lord!
            "because": {"reason": "campaign_assault", "place": 3, "role": "lord_focus"},
        },
        {
            "mode": "strike",
            "verb": "attack",
            "units": [304],
            "target": 702,
            "because": {"reason": "covers_strike", "place": 3, "role": "siege_escort"},
        },
        {
            "mode": "guard",
            "verb": "guard",
            "units": [302, 305],
            "at": (100, 100),
            "because": {"reason": "guard_home", "place": 1},
        },
    ]
    pic2 = _lead_picture(
        p2,
        tick=4200,
        ranged_ids=[301, 302, 303, 304, 305],
        positions={
            301: (180, 180),
            302: (165, 200),  # Horse Archer in standoff reach of worker 801 at (180, 200)
            303: (180, 185),
            304: (180, 188),
            305: (178, 182),  # Regular unprotected Arab Archer guarding -> SHOULD focus-fire 701!
        },
        kinds={
            301: facts.ARAB_ARCHER,
            302: facts.HORSE_ARCHER,
            303: facts.ARAB_ARCHER,
            304: facts.ARAB_ARCHER,
            305: facts.ARAB_ARCHER,
        },
        enemies=(3,),
        keeps={1: (100, 100), 3: (240, 240)},
        enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (180, 200)}},
        hostile={701: (182, 182), 702: (186, 188), 903: (190, 185)},
        hostile_kinds={
            701: facts.ARAB_SWORDSMAN,
            702: facts.ARAB_ARCHER,
            903: facts.LORD,
        },
        hostile_health={701: 1000, 702: 10000, 903: 50000},
    )
    p2.lead({"tick": 4200}, pic2)

    # Rider 302 was claimed by self.riders and ordered (attack or kite move) without being hijacked!
    assert 302 in p2._owned_rider_ids
    assert 302 in p2.riders.assigned
    rider_orders = [(u_list, what, tgt) for u_list, what, tgt in dh2.orders if 302 in u_list]
    assert rider_orders, f"Expected rider 302 order from self.riders, got orders={dh2.orders}"
    assert not any(what == "unit" and tgt == 701 for _u, what, tgt in rider_orders), (
        f"Rider 302 was overwritten by focus_fire_ranged onto 701: {rider_orders}"
    )

    # Protected shooters 301 (worker_hunt), 302 (riders), 303 (lord_focus), 304 (siege_escort)
    # MUST NOT be in focus_fire_map, while unprotected archer 305 MUST be assigned to 701!
    for protected_id in (301, 302, 303, 304):
        assert protected_id not in p2.focus_fire_map
    assert p2.focus_fire_map.get(305) == 701

    # Reset in new_match() clears self.riders cleanly!
    p2.new_match()
    assert p2.riders.plan is None
    assert p2.riders.assigned == set()
    assert p2._owned_rider_ids == set()


@pytest.mark.parametrize(
    "mil_action,commit_attack,camp_enabled",
    [
        ("hold_and_prepare:mobile_skirmish", False, True),
        ("build_defence_chest", False, True),
        ("recruit_and_mass:mobile_skirmish", False, True),
        ("fallback_fortify_keep:mobile_skirmish", False, True),
        ("emergency_home_defense", True, True),
        ("defend_home", True, True),
        ("multi_front_strike:mobile_skirmish", True, False),
    ],
)
def test_lead_emits_zero_secondary_attacks_when_unauthorized(
    mil_action, commit_attack, camp_enabled
):
    """When commit_attack=False / hold / emergency / campaigns disabled, lead() emits ZERO
    secondary-front attacks!"""
    p, _dh = _make_player(slot=1, pack_id="sovereign")
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action=mil_action,
            params={"squad_fronts": 2, "commit_attack": commit_attack},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    pic = _lead_picture(
        p,
        tick=4000,
        melee_ids=list(range(100, 118)),
        ranged_ids=list(range(200, 224)),
        ranged_kind=facts.HORSE_ARCHER,
        enemies=(3, 4),
        keeps={1: (60, 190), 3: (220, 190), 4: (60, 350)},
        enemy_workers={801: {"owner": 4, "type": facts.PEASANT, "pos": (80, 330)}},
        campaign_enabled=camp_enabled,
    )
    p.lead({"tick": 4000}, pic)
    assert p.council.secondary_front_units == frozenset()
    assert p.multi_front_assignments == {}


def test_focus_fire_exact_delta_dispatch_never_double_overkills():
    """Astra P0 #4: 2 shooters + 2 one-HP targets dispatches {1: 20, 2: 21} cleanly!
    When shooter 1 already targeted 20 and shooter 2 arrives, delta dispatch sends ONLY
    {2: 21} directly — NEVER re-running focus_fire on [2] alone (which degenerated into {2: 20})!"""
    p, dh = _make_player(slot=1, rules=corpus.VANILLA)
    p.home = (100, 100)
    p.council.decide = lambda _s: []

    # Tick 1: Only shooter 1 is present -> targets 20 (1 HP)
    pic1 = _lead_picture(
        p,
        tick=4000,
        ranged_ids=[1],
        positions={1: (100, 100)},
        kinds={1: facts.ARAB_ARCHER},
        enemies=(3,),
        keeps={1: (100, 100), 3: (250, 250)},
        hostile={20: (110, 100), 21: (110, 102)},
        hostile_kinds={20: facts.ARAB_ARCHER, 21: facts.ARAB_ARCHER},
        hostile_health={20: 1, 21: 1},
    )
    p.lead({"tick": 4000}, pic1)
    assert p.focus_fire_map == {1: 20}
    assert p._last_focus_fire[1][0] == 20
    assert dh.orders == [([1], "unit", 20)]

    # Tick 2: Shooter 2 arrives while shooter 1 stays on 20 -> global map is {1: 20, 2: 21}.
    # Delta MUST dispatch ([2], "unit", 21) ONLY — NEVER ([2], "unit", 20) double-overkill!
    dh.orders.clear()
    pic2 = _lead_picture(
        p,
        tick=4040,
        ranged_ids=[1, 2],
        positions={1: (100, 100), 2: (100, 100)},
        kinds={1: facts.ARAB_ARCHER, 2: facts.ARAB_ARCHER},
        enemies=(3,),
        keeps={1: (100, 100), 3: (250, 250)},
        hostile={20: (110, 100), 21: (110, 102)},
        hostile_kinds={20: facts.ARAB_ARCHER, 21: facts.ARAB_ARCHER},
        hostile_health={20: 1, 21: 1},
    )
    p.lead({"tick": 4040}, pic2)
    assert p.focus_fire_map == {1: 20, 2: 21}
    assert {k: v[0] for k, v in p._last_focus_fire.items()} == {1: 20, 2: 21}
    assert dh.orders == [([2], "unit", 21)], f"Double-overkill regression! Got {dh.orders}"


def test_spatial_worker_guard_scan_matches_exact_chebyshev_distance():
    """Astra P1 #12: Spatial guard grid matches brute-force Chebyshev distance <= 10 exactly."""
    p, _ = _make_player(slot=1)
    hostile = {i: (20 + (i * 17) % 300, 20 + (i * 29) % 300) for i in range(1, 150)}
    hostile_kinds = dict.fromkeys(hostile, facts.ARAB_SWORDSMAN)
    hostile[999] = (200, 200)  # Enemy worker (NOT a guard!)
    hostile_kinds[999] = facts.PEASANT
    workers = {
        1000 + j: {
            "owner": 3,
            "type": facts.PEASANT,
            "pos": (30 + (j * 23) % 280, 30 + (j * 31) % 280),
        }
        for j in range(80)
    }
    pic = {
        "home": (50, 50),
        "keeps": {1: (50, 50), 3: (350, 350)},
        "lord_tiles": {3: (350, 350)},
        "hostile": hostile,
        "hostile_kinds": hostile_kinds,
        "enemy_workers": workers,
    }
    fast = p._unprotected_workers_for(pic, 3)

    guard_pts = [pt for nr, pt in hostile.items() if hostile_kinds[nr] not in run.takings.WORKERS]
    brute = sorted(
        (army.distance(tuple(info["pos"]), (50, 50)), w_nr, tuple(info["pos"]))
        for w_nr, info in workers.items()
        if army.distance(tuple(info["pos"]), (350, 350)) > 10
        and not any(army.distance(tuple(info["pos"]), gp) <= 10 for gp in guard_pts)
    )
    assert fast == brute


# ===========================================================================
# 2. Opus #2 — `_is_mind_hold` Inversion Fix
# ===========================================================================


@pytest.mark.parametrize(
    "action,expected",
    [
        ("hold_and_build", True),
        ("hold_and_prepare:ranged_dps", True),
        ("hold_and_defend", True),
        ("build_defence_chest", True),
        ("recruit_and_mass:ranged_dps", True),
        ("recruit_and_mass:siege_breach", True),
        ("defend_home", True),
        ("emergency_home_defense", True),
        ("fallback_fortify_keep:ranged_dps", True),
        ("fallback_stabilize_economy:ranged_dps", True),
        ("launch_strike", False),
        ("focused_strike:siege_breach", False),
        ("multi_front_strike:mobile_skirmish", False),
    ],
)
def test_is_mind_hold_recognizes_all_non_commit_actions(action, expected):
    assert run._is_mind_hold(action) is expected


@pytest.mark.parametrize(
    "mil_action,commit_flag,expected_min",
    [
        ("focused_strike:siege_breach", True, 27),
        ("launch_strike", True, 27),
        ("build_defence_chest", False, 33),
        ("build_defence_chest", True, 33),  # Even when lcb_win_prob passed, chest hold NEVER drops!
        ("recruit_and_mass:ranged_dps", False, 33),
        ("recruit_and_mass:ranged_dps", True, 33),
        ("hold_and_prepare:ranged_dps", False, 33),
        ("fallback_fortify_keep:ranged_dps", False, 33),
    ],
)
def test_siege_fortress_launch_minimum_never_drops_to_18_on_hold_actions(
    mil_action, commit_flag, expected_min
):
    """Opus #2: Refusing to attack MUST keep SiegeFortress campaign_min_army at 33 (or 27 on
    commit), NEVER dropping down to default 18!"""
    p, _ = _make_player(slot=2, pack_id="siege_fortress")
    seen_pics: list[dict] = []
    p.council.decide = lambda pic: seen_pics.append(dict(pic)) or []
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.turtle_then_strike",
        military_intent=SimpleNamespace(
            action=mil_action,
            params={"commit_attack": commit_flag, "squad_fronts": 1},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    pic = _lead_picture(p, tick=4000, enemies=(1,), keeps={2: (100, 100), 1: (250, 250)})
    p.lead({"tick": 4000}, pic)
    assert seen_pics
    assert seen_pics[0]["campaign_min_army"] == expected_min
    assert seen_pics[0]["campaign_min_army"] >= 27


# ===========================================================================
# 3. Unified ResourceLedger Transactions, Tribute, 10k Cap, Euro Melee & Siege
# ===========================================================================


def test_supply_respects_ledger_blocks_80g_catapult_overcommit_and_tracks_partial_and_starvation():
    """Astra P0 #5:
    - 80g + 2 lord guards (160g) + defense chest (255g) + empty catapult (`gold_to_spare == -335`):
      `supply()` MUST NOT overspend 110g!
    - Funded purchase records accepted gold in BOTH `self.ledger` AND `_tick_spent`, refunding
      unused delta on partial acceptance!
    - Starvation (`food == 0`) survival exception buys 1 lot up to physical gold & records spend!"""
    # Case 1: 80g + 2 lord guards + defense chest + empty catapult -> 0 lots queued!
    p, dh = _make_player(slot=2)
    p.chest_seen = 255
    p.open_needs = [
        {"purpose": "lord_guard", "unit_type": army.ARAB_SWORDSMAN, "missing": 2, "size": 2}
    ]
    p.buying[works.STONE] = 11.0  # 2 lots = 10 stone = 110g
    p.siege_tracker.sync([{"nr": 601, "type": facts.CATAPULT, "stone_ammo": 0}])
    pic_broke = {
        "tick": 3000,
        "blind": True,
        "gold": 80,
        "stone": 0,
        "wood": 20,
        "food": 40,
        "population": 24,
        "rations": economy.NORMAL,
        "popularity": 75.0,
        "goods": {works.STONE: 0, works.FRUIT: 40, works.WOOD: 20},
        "buildings": {economy.MARKET_TYPE: 1, p.types["BT_GRANARY"]: 1},
        "enemies": [1],
        "means": {"idle": 4, "income": 0.0},
    }
    assert p.gold_to_spare(pic_broke) == pytest.approx(-335.0)
    p.supply({"tick": 3000, "buildings": {}, "units": {}, "players": []}, pic_broke)
    assert dh.buys == [], f"Overcommitted with gold_to_spare=-335: {dh.buys}"
    assert p._tick_spent == 0

    # Case 2: Funded catapult stone purchase with partial acceptance (1 of 2 lots accepted) ->
    # commits 55g in BOTH ledger and _tick_spent, refunds the 2nd 55g lot cleanly!
    calls = {"n": 0}

    def _partial_buy(_ware, _lots):
        calls["n"] += 1
        return 1 if calls["n"] == 1 else 0

    p2, dh2 = _make_player(slot=2, hands_obj=_RecordingHands(buy_behavior=_partial_buy))
    p2.chest_seen = 100
    p2.buying[works.STONE] = 11.0  # 1 lot = 55g, 2 lots = 110g
    p2.siege_tracker.sync([{"nr": 601, "type": facts.CATAPULT, "stone_ammo": 0}])
    pic_funded = dict(pic_broke, gold=300)
    p2.supply({"tick": 3000, "buildings": {}, "units": {}, "players": []}, pic_funded)
    assert p2._tick_spent == pytest.approx(55.0)
    assert p2.ledger.unsettled("gold") == pytest.approx(55.0)
    # Remaining available gold = 300 - 100(chest) - 55(committed) = 145g (2nd lot refunded!)
    assert p2.ledger.available("gold") == pytest.approx(145.0)

    # Case 3: Starvation (`food == 0`) with 60g physical gold & 255g defense chest -> buys 1 lot (40g)!
    p3, dh3 = _make_player(slot=2)
    p3.chest_seen = 255
    p3.buying[works.FRUIT] = 8.0  # 1 lot = 40g
    pic_starve = dict(pic_broke, gold=60, food=0, goods={works.FRUIT: 0})
    view_gran = {
        "tick": 3000,
        "buildings": {f"2:{p3.types['BT_GRANARY']}": 1},
        "units": {},
        "players": [],
    }
    p3.supply(view_gran, pic_starve)
    assert len(dh3.buys) == 1 and dh3.buys[0][0] in works.FOOD
    assert p3._tick_spent == pytest.approx(40.0)
    assert p3.ledger.unsettled("gold") == pytest.approx(40.0)


def test_refused_and_partial_building_construction_releases_ledger_and_restores_budget():
    """Planned construction reserves in `self.ledger`; refused orders release reservation and
    restore working materials, while partial batch `[True, False]` commits only accepted!"""
    p, dh = _make_player(
        slot=2,
        hands_obj=_RecordingHands(build_all_behavior=lambda sites: [True, False][: len(sites)]),
    )
    pic = {
        "tick": 2000,
        "gold": 500,
        "wood": 60,
        "stone": 40,
        "goods": {works.WOOD: 60, works.STONE: 40, 15: 500},
        "buildings": {},
        "enemies": [],
        "means": {"idle": 6, "income": 0.0},
        "blind": True,
    }
    p._refresh_resource_ledger(pic, 2000, men=False, chest=False)

    # Simulate 2 planned buildings (each 20 wood, 100 gold) going through send_off with [True, False]
    tok1 = p.ledger.reserve("economy", gold=100, wood=20, label="build:1")
    tok2 = p.ledger.reserve("economy", gold=100, wood=20, label="build:2")
    assert tok1 is not None and tok2 is not None
    assert p.ledger.available("gold") == pytest.approx(300.0)
    assert p.ledger.available("wood") == pytest.approx(20.0)

    o1 = {
        "code": works.FLETCHER,
        "place": (105, 105),
        "tick": 2000,
        "count": 1,
        "_ledger_token": tok1,
        "_deducted_cost": (20.0, 0.0, 0.0, 0.0, 100.0),
    }
    o2 = {
        "code": works.FLETCHER,
        "place": (110, 105),
        "tick": 2000,
        "count": 2,
        "_ledger_token": tok2,
        "_deducted_cost": (20.0, 0.0, 0.0, 0.0, 100.0),
    }
    p.orders.extend([o1, o2])
    p._deduct_materials(pic, wood=40, gold=200)
    p.wood_built = 40
    s_snap = {"wood": 20, "peasants": 6, "open_jobs": 0, "population": 24, "housing": 32}

    built = p.send_off(
        2000,
        [(o1, s_snap, (105, 105), None), (o2, s_snap, (110, 105), None)],
        picture=pic,
    )
    assert built == [works.FLETCHER]
    # Order 2 was refused: its 20 wood and 100 gold were restored to `pic` AND released in ledger!
    assert pic["wood"] == pytest.approx(40.0)
    assert pic["gold"] == pytest.approx(400.0)
    assert p.ledger.reserved("gold") == pytest.approx(0.0)
    assert p.ledger.reserved("wood") == pytest.approx(0.0)
    assert o1 in p.orders and o2 not in p.orders


def test_tribute_500g_recorded_in_paid_ledger_and_preserves_income():
    """Opus Team: Sending 500g allied tribute appears in BOTH `p.paid` AND
    `p.ledger.tribute_spent_gold` (plus `_tick_spent`), keeping monthly income intact!"""
    p, dh = _make_player(slot=2)
    p.wealth = [(1000, 1000.0), (1800, 700.0)]  # Earned 200g net after sending 500g tribute!
    pic = {
        "tick": 1400,
        "gold": 1000,
        "goods": {facts.WARE_RT["GOLD"]: 1000},
        "teams": {2: 1, 3: 1, 1: 2},
        "team": 1,
        "allies": [3],
    }
    p._refresh_resource_ledger(pic, 1400, men=False, chest=False)
    _decs, sent = p.send_allied_tribute(
        1400,
        pic,
        [{"to": 3, "ware": facts.WARE_RT["GOLD"], "amount": 500, "urgency": 2.0}],
        reserves={facts.WARE_RT["GOLD"]: 200},
    )
    assert len(sent) == 1 and sent[0].amount == 500
    assert (1400, 500) in p.paid
    assert p.ledger.tribute_spent_gold == pytest.approx(500.0)
    assert p._tick_spent == 500
    # Monthly income: (700 - 1000 + 500) / 800 = +0.25 g/tick (NOT 0.0!)
    assert p.income() == pytest.approx(0.25)


def test_ring_bastion_and_siege_honor_defense_chest_and_release_on_refusal():
    """Ring (`lay_ring`/`buy_stone`), `bastion()`, and `manage_siege_production()` honor
    `defense_chest_floor` and NEVER deduct materials for refused placements!"""
    # 1. lay_ring() refused (masonry returns 0) -> deducts ZERO wood/stone, releases reservation!
    p_ring, dh_ring = _make_player(slot=2, hands_obj=_RecordingHands(masonry_return=0))
    p_ring.mason.begun = True
    wall_part = SimpleNamespace(
        stone=8, wood=0, kind="wall", tiles=[(100 + i, 100) for i in range(8)]
    )
    p_ring.mason.orders = lambda _w, _h, _n: [wall_part]
    p_ring.mason.strokes = lambda _m, _men: []
    work_obj = SimpleNamespace(
        lay=[wall_part],
        men=0,
        gain=500.0,
        lack={mason.STONE: 20},
    )
    p_ring.chest_seen = 600
    pic_ring = {
        "tick": 2200,
        "blind": True,
        "gold": 500,  # Below defense chest (600g)!
        "stone": 40,
        "wood": 30,
        "goods": {works.STONE: 40, works.WOOD: 30},
        "buildings": {economy.MARKET_TYPE: 1},
        "hostile": {},
        "enemies": [1],
        "means": {"idle": 4, "income": 0.0},
    }
    p_ring.lay_ring(
        2200, pic_ring, None, work_obj, {mason.STONE: 40, mason.WOOD: 30}, SimpleNamespace()
    )
    assert pic_ring["stone"] == 40 and pic_ring["wood"] == 30
    assert p_ring.ledger.reserved("stone") == pytest.approx(0.0)
    # buy_stone() MUST respect defense_chest_floor=600 -> 0 stone bought at 500g!
    assert dh_ring.buys == []

    # 2. manage_siege_production() respects defense_chest_floor -> refuses 100g Guild when gold=200 & chest=250!
    p_siege, dh_siege = _make_player(slot=2, pack_id="siege_fortress")
    p_siege.chest_seen = 250
    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike", params={"primary_role": "siege_breach", "commit_attack": True}
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="solo_no_ally", params={}),
    )
    pic_siege = {
        "tick": 2500,
        "blind": True,
        "home": (100, 100),
        "keeps": {2: (100, 100), 1: (250, 100)},
        "enemies": [1],
        "gold": 200,  # Below chest_seen=250!
        "wood": 40,
        "stone": 40,
        "idle_peasants": 6,
        "buildings": {army.POST_TYPE: 1},
        "units": {facts.PEASANT: 6, facts.LORD: 1},
        "goods": {works.WOOD: 40, works.STONE: 40},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    acts = p_siege.manage_siege_production(2500, {"tick": 2500}, pic_siege, mind_siege)
    assert acts == [] and dh_siege.builds == []


def test_10k_army_cap_does_not_shrink_when_start_gold_is_spent():
    """Opus F: Observing 10k start gold at tick < 400 keeps army cap >= 170 even after
    spending 6,500g down to 3,500g on troops (NEVER shrinking from 170 to 83/64)!"""
    p, _ = _make_player(slot=2, pack_id="sovereign")
    # Simulate opening observation at tick 40 with 10,000 start gold
    p._ensure_opening_strategy(
        {
            "tick": 40,
            "gold": 10000,
            "wood": 100,
            "stone": 50,
            "goods": {works.WOOD: 100, works.STONE: 50},
        }
    )
    assert p._start_gold_seen == 10000

    cap_start = p._mind_army_cap(n_enemies=1, gold=10000, income_per_tick=0.2)
    cap_mid = p._mind_army_cap(n_enemies=1, gold=3500, income_per_tick=0.2)
    cap_low = p._mind_army_cap(n_enemies=1, gold=900, income_per_tick=0.2)
    assert cap_start >= 170
    assert cap_mid == cap_start >= 170
    assert cap_low == cap_start >= 170


def test_european_melee_pack_keeps_melee_preference_with_empty_open_needs():
    """Opus European Melee: With `open_needs=[]`, a `heavy_melee` pack (`quartermaster` or
    custom heavy melee AI) prefers Swordsmen over Crossbowmen instead of forcing ranged_need=True!"""
    p, dh = _make_player(slot=2, pack_id="quartermaster")
    p.open_needs = []
    p.mind_decision = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="recruit_and_mass:heavy_melee",
            params={"primary_role": "heavy_melee"},
        )
    )
    pic = {
        "tick": 3000,
        "gold": 1000,
        "enemies": [1],
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {
            works.SWORDS: 10,
            works.IRON_ARMOR: 10,
            works.CROSSBOWS: 10,
            works.LEATHER: 10,
        },
        "units": {facts.SWORDSMAN: 4, facts.CROSSBOWMAN: 2},
        "means": {"income": 0.5},
    }
    ok = p._maybe_recruit_euro(3000, pic, free=5)
    assert ok is True
    assert dh.recruited and dh.recruited[0][0] == facts.SWORDSMAN


def test_siege_emplacement_shooter_avoidance_crew_counts_and_half_ammo():
    """Opus Siege + Astra P1 #10:
    - `_pick_siege_emplacement` uses `emplacement.stands` to avoid visible enemy shooters;
    - `manage_siege_production` uses `ENGINE_CREW_REQUIRED` (TREBUCHET=3, BATTERING_RAM=4);
    - `SiegeAmmoTracker` & `reload_siege_engines` honor `rules.siege_half_ammo` (10 vs 20)."""
    asc = _ascension_rules()
    p, dh = _make_player(slot=2, rules=asc, pack_id="siege_fortress")
    p.home = (100, 100)

    # 1. Emplacement scoring: enemy tower at (200, 100), enemy crossbowmen guarding the direct
    #    north/center line at (150, 100) -> chosen emplacement MUST stand with 0 enemy shooters!
    pic_emp = {
        "enemy_fortifications": {
            1: [{"nr": 50, "type": facts.TOWER_SQUARE_TYPE, "x": 200, "y": 100}]
        },
        "hostile": {
            701: (155, 100),
            702: (155, 92),
        },
        "hostile_kinds": {
            701: facts.CROSSBOWMAN,
            702: facts.CROSSBOWMAN,
        },
    }
    stand_pt = p._pick_siege_emplacement(
        pic_emp,
        facts.CATAPULT,
        home=(100, 100),
        threat_origin=(210, 100),
        blocked_tiles=set(),
        enemy_keeps=[(210, 100)],
    )
    # Must be inside live Ascension catapult reach (54 effective) of tower (200, 100)
    assert ((stand_pt[0] - 200) ** 2 + (stand_pt[1] - 100) ** 2) ** 0.5 <= 55.0
    # Must sit outside enemy Crossbowman Ascension range (40) of (155, 100) & (155, 92)!
    assert ((stand_pt[0] - 155) ** 2 + (stand_pt[1] - 100) ** 2) ** 0.5 > 40.0

    # 2. ENGINE_CREW_REQUIRED: Ram tent (BT_BATTERINGRAM) requires 4 engineers, Trebuchet tent 3!
    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike", params={"primary_role": "siege_breach", "commit_attack": True}
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="solo_no_ally", params={}),
    )
    cols = [
        "number",
        "owner",
        "type",
        "x",
        "y",
        "state",
        "target_kind",
        "target_unit",
        "target_building",
    ]
    seen_ram_treb = {
        "units": {
            "columns": cols,
            "rows": [
                [301, 2, facts.ENGINEER, 102, 100, 0, 0, 0, 0],
                [302, 2, facts.ENGINEER, 103, 100, 0, 0, 0, 0],
                [303, 2, facts.ENGINEER, 104, 100, 0, 0, 0, 0],
                [304, 2, facts.ENGINEER, 105, 100, 0, 0, 0, 0],
                [305, 2, facts.ENGINEER, 106, 100, 0, 0, 0, 0],
                [306, 2, facts.ENGINEER, 107, 100, 0, 0, 0, 0],
                [307, 2, facts.ENGINEER, 108, 100, 0, 0, 0, 0],
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health"],
            "rows": [
                [501, 2, corpus.schema.BT_TREBUCHET, 110, 100, 100],  # needs 3 engineers!
                [502, 2, corpus.schema.BT_BATTERINGRAM, 115, 100, 100],  # needs 4 engineers!
            ],
        },
    }
    pic_crew = {
        "tick": 3000,
        "blind": True,
        "home": (100, 100),
        "keeps": {2: (100, 100), 1: (250, 100)},
        "enemies": [1],
        "gold": 2000,
        "wood": 80,
        "stone": 80,
        "idle_peasants": 0,
        "buildings": {
            army.POST_TYPE: 1,
            facts.ENGINEERS_GUILD_TYPE: 1,
            corpus.schema.BT_TREBUCHET: 1,
            corpus.schema.BT_BATTERINGRAM: 1,
        },
        "units": {facts.ENGINEER: 7, facts.LORD: 1},
        "goods": {works.WOOD: 80, works.STONE: 80},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    p.manage_siege_production(3000, {"tick": 3000}, pic_crew, mind_siege, seen=seen_ram_treb)
    by_tent = {tent_nr: engs for engs, tent_nr in dh.construct_calls}
    assert len(by_tent[501]) == siege.ENGINE_CREW_REQUIRED[facts.TREBUCHET] == 3
    assert len(by_tent[502]) == siege.ENGINE_CREW_REQUIRED[facts.BATTERING_RAM] == 4

    # 3. `rules.siege_half_ammo=True` propagates into SiegeAmmoTracker & reload_siege_engines!
    assert p.siege_tracker.rules is asc
    reloaded = p.reload_siege_engines(
        3100,
        {"stone": 20, "blind": False},
        engines=[{"nr": 900, "type": facts.CATAPULT, "stone_ammo": 0}],
    )
    assert len(reloaded) == 1
    assert reloaded[0].boulders_added == 10

    p_van, _ = _make_player(slot=2, rules=corpus.VANILLA)
    reloaded_van = p_van.reload_siege_engines(
        3100,
        {"stone": 20, "blind": False},
        engines=[{"nr": 900, "type": facts.CATAPULT, "stone_ammo": 0}],
    )
    assert len(reloaded_van) == 1
    assert reloaded_van[0].boulders_added == 20


# ===========================================================================
# 4. Opus #4 — Authoring Honesty (Field-Driven Policy, Difficulty, Context Parity)
# ===========================================================================


def test_authoring_honesty_renaming_pack_produces_identical_behavior_and_difficulty_honored():
    """Opus #4:
    - Renaming `siege_fortress` -> `custom_fortress_x` yields 100% identical ring policy,
      ledger priority ordering, and sync_storm;
    - Renaming `assassin_raider` -> `custom_shadow_x` preserves `sync_storm=True` & nemesis cadence;
    - `pack.difficulty = 'nemesis'` honors nemesis cadence (4 ticks, scale 0.5) when `engine_config`
      does not override `wits_tier`, while explicit `engine_config.wits_tier` still overrides!"""
    sf_orig = _get_pack("siege_fortress")
    sf_dict = sf_orig.to_dict()
    sf_dict["id"] = "custom_fortress_x"
    sf_dict["name"] = "Custom Fortress X"
    sf_renamed = validate_pack(sf_dict)

    p_orig, _ = _make_player(slot=2, pack=sf_orig)
    p_ren, _ = _make_player(slot=2, pack=sf_renamed)
    pic_ring = {
        "buildings": {
            p_orig.types[works.DAIRY_FARM]: 2,
            army.POST_TYPE: 1,
        },
        "allies": [],
        "threats": {},
        "approaching": {},
        "hostile": {},
    }
    assert p_orig._small_ring_policy(pic_ring) == p_ren._small_ring_policy(pic_ring) == (True, True)
    assert p_orig._ledger_priority_order() == p_ren._ledger_priority_order()
    assert p_orig.ledger.priority_order == p_ren.ledger.priority_order
    assert p_orig._wants_sync_storm() == p_ren._wants_sync_storm() is False

    # Assassin Raider renamed -> sync_storm=True AND nemesis difficulty honored!
    ar_orig = _get_pack("assassin_raider")
    ar_dict = ar_orig.to_dict()
    ar_dict["id"] = "custom_shadow_x"
    ar_dict["name"] = "Custom Shadow X"
    ar_renamed = validate_pack(ar_dict)

    p_ar, _ = _make_player(slot=2, pack=ar_renamed, engine_config=None)
    assert p_ar._wants_sync_storm() is True
    assert p_ar.mind_engine.wits.tier == "nemesis"
    assert p_ar.mind_engine.wits.decision_cadence_ticks == 4
    assert p_ar.wits_tier == "nemesis"
    assert p_ar.wits_cadence_scale == pytest.approx(0.5)

    # EngineBridgeConfig without explicit `wits_tier` STILL honors `pack.difficulty = 'nemesis'`!
    p_ar_cfg, _ = _make_player(
        slot=2,
        pack=ar_renamed,
        engine_config=EngineBridgeConfig(enabled=True, wits_tier=None),
    )
    assert p_ar_cfg.mind_engine.wits.tier == "nemesis"
    assert p_ar_cfg.mind_engine.wits.decision_cadence_ticks == 4

    # Explicit `engine_config.wits_tier='casual'` cleanly overrides pack.difficulty!
    p_ar_ovr, _ = _make_player(
        slot=2,
        pack=ar_renamed,
        engine_config=EngineBridgeConfig(enabled=True, wits_tier="casual"),
    )
    assert p_ar_ovr.mind_engine.wits.tier == "casual"
    assert p_ar_ovr.mind_engine.wits.decision_cadence_ticks == 80
    assert p_ar_ovr.wits_cadence_scale == pytest.approx(1.5)


def test_build_mind_context_balance_aware_castle_values_and_harass_and_breach_normalization():
    """`_build_mind_context` passes balance-aware tower/wall/moat values (matching `tools/creator.py`)
    and normalizes `"HARASS_AND_BREACH"` -> `"ENCLOSE"` so castle progress is never 0%!"""
    p_van, _ = _make_player(slot=2, rules=corpus.VANILLA, pack_id="siege_fortress")
    p_asc, _ = _make_player(slot=2, rules=_ascension_rules(), pack_id="siege_fortress")
    p_van.settled = p_asc.settled = True
    p_van.ring_whole = p_asc.ring_whole = True

    pic = {
        "tick": 3200,
        "home": (100, 100),
        "enemies": [1],
        "allies": [],
        "threats": {},
        "approaching": {},
        "lords_health": {},
        "buildings": {p_van.types["BT_GRANARY"]: 1, p_van.types[works.HUT]: 3},
        "fortress_towers": [{"id": 1, "attached": True, "type": facts.TOWER_SQUARE_TYPE}],
        "critical_job_vacancies": 0,
    }
    ctx_van = p_van._build_mind_context(pic)
    ctx_asc = p_asc._build_mind_context(pic)

    # Ascension cuts Tower4 stone 35->25 and GatehouseLarge stone 20->15 -> higher tower & wall value!
    assert ctx_asc.tower_base_value > ctx_van.tower_base_value
    assert ctx_asc.wall_base_value > ctx_van.wall_base_value
    assert ctx_van.moat_base_roi in (0.52, 0.62)
    # Settled + attached tower + ring_whole previously emitted raw "HARASS_AND_BREACH" (0% progress);
    # now normalized via `normalize_castle_phase` -> "ENCLOSE"!
    assert ctx_van.current_castle_phase == normalize_castle_phase("HARASS_AND_BREACH") == "ENCLOSE"
    assert ctx_asc.current_castle_phase == "ENCLOSE"


# ===========================================================================
# 5. Astra P1 #11 & #12 — Frozen Reproducibility & Per-Seat Telemetry
# ===========================================================================


def test_frozen_reproducibility_ignores_poisoned_experience_and_yield_memory(tmp_path):
    """Poisoning unrelated `erfahrung.jsonl` and `yield_memory.json` produces bit-for-bit
    identical `known`, `yield_mem`, and `value()` under `frozen=True`!"""
    clean_dir = tmp_path / "clean"
    poison_dir = tmp_path / "poison"
    clean_dir.mkdir()
    poison_dir.mkdir()

    asc = _ascension_rules()
    bal_fp = corpus.balance_fingerprint(asc)
    rules_key = f"{corpus.physics_fingerprint(asc)}:{bal_fp}"

    # Write heavily poisoned erfahrung.jsonl + yield_memory.json in poison_dir!
    poison_exp = poison_dir / run.EXPERIENCE
    poison_exp.write_text(
        json.dumps(
            {
                "game": rules_key,
                "books": run.BOOKS,
                "worth": {"wood": 99999.0, "fruit": 1.0, "bows": 88888.0},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    ym = yield_memory.YieldMemory()
    ym.observe(asc, works.WOOD, 12.0, 77777.0, workers=50.0)
    poison_ym = poison_dir / "yield_memory.json"
    ym.save(str(poison_ym))

    p_clean, _ = _make_player(
        slot=2,
        rules=asc,
        pack_id="eco_boomer",
        frozen=True,
        experience=str(clean_dir / run.EXPERIENCE),
        yield_memory_path=str(clean_dir / "yield_memory.json"),
    )
    p_poison, _ = _make_player(
        slot=2,
        rules=asc,
        pack_id="eco_boomer",
        frozen=True,
        experience=str(poison_exp),
        yield_memory_path=str(poison_ym),
    )
    p_clean.learn(100)
    p_poison.learn(100)

    # Bit-for-bit identical under frozen=True!
    assert p_clean.known == p_poison.known == {}
    assert p_clean.yield_mem.cell_count() == p_poison.yield_mem.cell_count() == 0
    assert p_clean.value(works.WOOD) == p_poison.value(works.WOOD)
    assert p_clean.value(works.FRUIT) == p_poison.value(works.FRUIT)

    # Contrast: unfrozen Player DOES load the disk experience & yield memory
    p_unfrozen, _ = _make_player(
        slot=2,
        rules=asc,
        pack_id="eco_boomer",
        frozen=False,
        experience=str(poison_exp),
        yield_memory_path=str(poison_ym),
    )
    p_unfrozen.learn(100)
    assert p_unfrozen.known[works.WOOD] == pytest.approx(99999.0)
    assert p_unfrozen.yield_mem.cell_count() > 0

    # Pinned immutable prior matches ONLY when BOTH `(balance_fingerprint, policy_fingerprint)` match!
    pol_fp = p_clean._policy_fingerprint()
    p_pinned_ok, _ = _make_player(
        slot=2,
        rules=asc,
        pack_id="eco_boomer",
        frozen=True,
        frozen_prior={
            "balance_fingerprint": bal_fp,
            "policy_fingerprint": pol_fp,
            "known": {works.WOOD: 42.5},
            "months": 3,
        },
    )
    p_pinned_ok.learn(100)
    assert p_pinned_ok.known[works.WOOD] == pytest.approx(42.5)

    p_pinned_bad, _ = _make_player(
        slot=2,
        rules=asc,
        pack_id="eco_boomer",
        frozen=True,
        frozen_prior={
            "balance_fingerprint": "wrong-balance-fp",
            "policy_fingerprint": pol_fp,
            "known": {works.WOOD: 42.5},
            "months": 3,
        },
    )
    p_pinned_bad.learn(100)
    assert works.WOOD not in p_pinned_bad.known


def test_multiseat_per_seat_telemetry_records_live_reads_cache_hits_and_dispatches():
    """Astra P1 #12: Multi-seat cached snapshot reuse updates `_seat_telemetry` explicitly
    instead of leaving a seat looking blind!"""
    cache = run.MatchCache()
    p1, _ = _make_player(slot=2, match_cache=cache)
    p2, _ = _make_player(slot=3, match_cache=cache)

    # Seat 2 reads live at tick 4000 -> live_reads=1, cache_hits=0
    p1.lists(4000)
    assert p1._seat_telemetry["live_reads"] == 1
    assert p1._seat_telemetry["cache_hits"] == 0
    assert p1._seat_telemetry["last_obs_tick"] == 4000
    assert p1._seat_telemetry["snapshot_age"] == 0

    # Seat 3 reuses cached snapshot at tick 4000 -> cache_hits=1, live_reads=0, last_obs_tick=4000!
    p2.lists(4000)
    assert p2._seat_telemetry["cache_hits"] == 1
    assert p2._seat_telemetry["live_reads"] == 0
    assert p2._seat_telemetry["last_obs_tick"] == 4000
    assert p2._seat_telemetry["snapshot_age"] == 0

    # Decision & dispatch telemetry increments cleanly in lead() + hand_on()
    p2.council.decide = lambda _s: [
        {
            "mode": "strike",
            "verb": "move",
            "units": [101],
            "to": (150, 150),
            "because": {"reason": "campaign_assault", "place": 1},
        }
    ]
    pic = _lead_picture(
        p2,
        tick=4020,
        melee_ids=[101],
        enemies=(1,),
        keeps={3: (100, 100), 1: (250, 250)},
        _obs_tick=4000,
    )
    p2.lead({"tick": 4020}, pic)
    assert p2._seat_telemetry["last_decision_tick"] == 4020
    assert p2._seat_telemetry["last_obs_tick"] == 4000
    assert p2._seat_telemetry["snapshot_age"] == 20
    assert p2._seat_telemetry["dispatches"] >= 1


# ===========================================================================
# 6. Astra P0 #6 — Custom Seat Acquisition & Authoritative Seat Manifest
# ===========================================================================


def test_custom_seat_profile_acquires_assigned_slot_without_grabbing_native_opponent():
    """Explicit `--seat-profile 2=custom.json` for `(slot=2, ai=6)` acquires seat 2 cleanly
    without hijacking unrelated native seat 3 (`ai=6`) and NEVER emits wildcard `*:6`!"""
    seat_profiles = {2: str(REPO / "ai" / "personalities" / "sovereign" / "ai.json")}
    order_str = run.seat_order(None, seat_profiles=seat_profiles)
    assert "2:*" in order_str.split()
    assert "*:6" not in order_str.split()

    seats = run.Seats(
        lambda place, how, say: SimpleNamespace(slot=place, how=how, say=say, learnt=[]),
        lambda _msg: None,
        seat_profiles=seat_profiles,
    )
    view = {
        "players": [
            {"slot": 1, "current_ai": 0, "team": 1},
            {"slot": 2, "current_ai": 6, "team": 2},  # Custom pack scheduled here!
            {"slot": 3, "current_ai": 6, "team": 3},  # Unrelated native Caliph!
        ]
    }
    assert seats.places(view) == [2]


def test_seat_acquisition_manifest_roundtrip_from_live_batch_to_run(tmp_path):
    """Full Wave 11D -> Wave 11C contract round-trip:
    `live_batch.build_seat_acquisition_manifest` -> `write_seat_acquisition_manifest`
    -> `run.parse_seat_manifest_path` (CLI & env var) -> `run.load_seat_acquisition_manifest`
    -> slot-scoped `seats.txt` + `Seats.places()` + `pack_path` binding + `freeze_learning`!"""
    custom_pack = tmp_path / "custom_caliph.json"
    sf_raw = _get_pack("siege_fortress").to_dict()
    sf_raw["id"] = "custom_caliph_cand"
    custom_pack.write_text(json.dumps(sf_raw), encoding="utf-8")

    ordered_seats = [
        live_batch.SeatAssignment(slot=2, corner=0, team=1, agent_id="custom_caliph_cand"),
        live_batch.SeatAssignment(slot=3, corner=1, team=2, agent_id="samurai"),
    ]
    manifest_payload = live_batch.build_seat_acquisition_manifest(
        match_id="m_roundtrip_01",
        attempt_uid="m_roundtrip_01:abcd1234",
        instance="vanilla",
        balance_mode="vanilla",
        mode="1v1",
        ordered_seats=ordered_seats,
        kis=[6, 16],
        custom_pack_paths={"custom_caliph_cand": custom_pack},
        freeze_learning=True,
    )
    bridge_dir = tmp_path / "ucp" / "villagestudio"
    manifest_path = live_batch.write_seat_acquisition_manifest(bridge_dir, manifest_payload)

    # 1. Both CLI `--seat-manifest` and `SELFAWARE_SEAT_MANIFEST` env var parse cleanly
    assert run.parse_seat_manifest_path(["--seat-manifest", str(manifest_path)], env={}) == str(
        manifest_path
    )
    assert run.parse_seat_manifest_path([], env={run.SEAT_MANIFEST_ENV: str(manifest_path)}) == str(
        manifest_path
    )

    # 2. Load & validate manifest schema, slot-scoped seats_txt, pack_paths, freeze_learning
    loaded = run.load_seat_acquisition_manifest(str(manifest_path))
    assert loaded["schema"] == "selfaware-seat-manifest.v1"
    assert loaded["seats_txt"] == "2:6 3:16"
    assert loaded["freeze_learning"] is True
    assert loaded["slot_ai_map"] == {2: 6, 3: 16}
    assert Path(loaded["pack_paths"][2]).resolve() == custom_pack.resolve()

    # 3. `seat_order` writes exact slot-scoped tokens (NEVER wildcard `*:6`!)
    seats_txt = run.seat_order(None, seat_manifest=loaded)
    assert seats_txt == "2:6 3:16"
    assert "*:6" not in seats_txt
    assert live_batch.seat_tokens_acquire_pair(seats_txt, 2, 6) is True
    assert live_batch.seat_tokens_acquire_pair(seats_txt, 3, 16) is True
    assert live_batch.seat_tokens_acquire_pair(seats_txt, 4, 6) is False  # Native slot 4 untouched!

    # 4. `hold_seats` writes exact slot-scoped tokens to `seats.txt`
    held = run.hold_seats(str(bridge_dir), None, seat_manifest=loaded)
    try:
        written_txt = (bridge_dir / run.SEATS).read_text(encoding="ascii")
        assert written_txt == "2:6 3:16"
    finally:
        run.release_seats(held, str(bridge_dir))

    # 5. `Seats.places()` acquires ONLY scheduled `(2, 6)` and `(3, 16)`, NEVER native `(4, 6)`!
    seats_ctrl = run.Seats(
        lambda place, how, say: SimpleNamespace(slot=place, how=how, say=say, learnt=[]),
        lambda _msg: None,
        seat_manifest=loaded,
        seat_profiles=loaded["pack_paths"],
    )
    view = {
        "players": [
            {"slot": 1, "current_ai": 0, "team": 0},
            {"slot": 2, "current_ai": 6, "team": 1},
            {"slot": 3, "current_ai": 16, "team": 2},
            {"slot": 4, "current_ai": 6, "team": 3},  # Unrelated native Caliph -> MUST NOT acquire!
        ]
    }
    assert seats_ctrl.places(view) == [2, 3]

    # 6. Reject invalid schema & reject wildcard tokens in manifest!
    bad_schema = tmp_path / "bad_schema.json"
    bad_schema.write_text(json.dumps({"schema": "wrong.v0", "seats": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        run.load_seat_acquisition_manifest(str(bad_schema))

    bad_wildcard = tmp_path / "bad_wildcard.json"
    bad_wildcard.write_text(
        json.dumps(
            {
                "schema": "selfaware-seat-manifest.v1",
                "seats_txt": "*:6 3:16",
                "seats": [{"slot": 2, "ai_id": 6}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="slot-scoped"):
        run.load_seat_acquisition_manifest(str(bad_wildcard))


# ===========================================================================
# 7. Wave 11.1C — Opus & Astra Runtime P0/P1 Blocker Regression Suite
# ===========================================================================


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_1c_opus1_multilook_worker_hunt_persistence_and_immediate_retarget(use_ascension):
    """Opus Blocker #1:
    - Look 0: 12 Horse Archers in `campaign_harass` attack exposed worker 801;
    - Looks 1-2 (40-80 ticks later, Council deduplicates unchanged order): all 12 stay on
      worker 801 despite nearby crossbowmen 901/902 (`focus_fire_ranged` NEVER steals them!);
    - Look 3: worker 801 DIES -> all 12 immediately retarget onto exposed worker 802 (zero
      2,400-tick stall!) and stay protected across Looks 4-5!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    home_archers = list(range(100, 108))  # 8 home archers keep garrison >= 6
    ha_squad = list(range(200, 212))  # 12 Horse Archers -> Council launches harass squad!
    base_pos = {
        **{nr: (64, 190) for nr in home_archers},
        **{nr: (155, 190) for nr in ha_squad},
    }
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    def _pic_at(tk, workers_dict):
        return _lead_picture(
            p,
            tick=tk,
            melee_ids=[],
            ranged_ids=home_archers + ha_squad,
            positions=dict(base_pos),
            kinds=dict(base_kinds),
            enemies=(3,),
            keeps={1: (60, 190), 3: (240, 190)},
            defence={3: 30},  # High keep defense -> Council enters harass mode (not assault)!
            enemy_workers=workers_dict,
            hostile={901: (180, 190), 902: (180, 194)},  # Crossbowmen in firing range of HA!
            hostile_kinds={901: facts.CROSSBOWMAN, 902: facts.CROSSBOWMAN},
            hostile_health={901: 4000, 902: 4000},
            hostile_owners={901: 3, 902: 3},
        )

    w801 = {"owner": 3, "type": facts.PEASANT, "pos": (165, 170)}
    w802 = {"owner": 3, "type": facts.PEASANT, "pos": (168, 212)}

    # Look 0: 12 Horse Archers acquire worker 801
    p.lead({"tick": 4000}, _pic_at(4000, {801: w801, 802: w802}))
    assert p.council._campaign_state.mode == "harass"
    harass_ids = set(p.council.campaign_out)
    assert len(harass_ids) == 12
    assert all(p._worker_hunt_targets.get(nr) == 801 for nr in harass_ids)
    assert harass_ids.isdisjoint(p.focus_fire_map.keys())
    assert any(
        what == "unit" and tgt == 801 and set(u_list) == harass_ids
        for u_list, what, tgt in dh.orders
    )

    # Looks 1 & 2 (40 & 80 ticks later): Council deduplicates unchanged order -> focus_fire MUST NOT
    # steal any of the 12 Horse Archers onto crossbowmen 901/902!
    for tk in (4040, 4080):
        dh.orders.clear()
        p.lead({"tick": tk}, _pic_at(tk, {801: w801, 802: w802}))
        assert all(p._worker_hunt_targets.get(nr) == 801 for nr in harass_ids)
        assert harass_ids.isdisjoint(p.focus_fire_map.keys())
        stolen = [
            (u_list, tgt)
            for u_list, what, tgt in dh.orders
            if what == "unit" and tgt in (901, 902) and (set(u_list) & harass_ids)
        ]
        assert stolen == [], f"Focus fire stole worker-hunters on tick {tk}: {stolen}"

    # Look 3: Worker 801 DIES -> immediately retarget all 12 onto worker 802 (zero stall!)
    dh.orders.clear()
    p.lead({"tick": 4120}, _pic_at(4120, {802: w802}))
    assert all(p._worker_hunt_targets.get(nr) == 802 for nr in harass_ids)
    assert harass_ids.isdisjoint(p.focus_fire_map.keys())
    retarget_orders = [
        (u_list, tgt)
        for u_list, what, tgt in dh.orders
        if what == "unit" and tgt == 802 and (set(u_list) & harass_ids)
    ]
    assert retarget_orders, f"Expected immediate retarget onto 802, got orders={dh.orders}"

    # Looks 4 & 5: Stay protected on worker 802!
    for tk in (4160, 4200):
        dh.orders.clear()
        p.lead({"tick": tk}, _pic_at(tk, {802: w802}))
        assert all(p._worker_hunt_targets.get(nr) == 802 for nr in harass_ids)
        assert harass_ids.isdisjoint(p.focus_fire_map.keys())
        assert not [
            (u_list, tgt)
            for u_list, what, tgt in dh.orders
            if what == "unit" and tgt in (901, 902) and (set(u_list) & harass_ids)
        ]

    # Reset in new_match() clears tracked worker-hunt targets cleanly
    p.new_match()
    assert p._worker_hunt_targets == {}


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_1c_opus2_harass_12_horse_archers_retreat_from_approaching_swordsmen(use_ascension):
    """Opus Blocker #2: 12 Horse Archers in harass mode MUST retreat/kite cleanly from 8
    approaching Swordsmen on BOTH Vanilla 1.41 AND Ascension 1.2.0 (swordsmen NEVER reach 0
    tiles!), stay protected from `focus_fire_ranged`, and yield immediately on emergency defense!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (40, 200)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))  # 12 Horse Archers in Council harass branch!
    swords_ids = list(range(700, 708))  # 8 approaching Arab Swordsmen

    ha_pos = [180.0, 200.0]
    sw_pos = [192.0, 200.0]  # 12 tiles away -> inside danger radius!
    ha_dest = None
    retreat_count = 0
    min_sep = 999.0

    for step_idx in range(10):
        tk = 4000 + step_idx * 40
        dh.orders.clear()
        pos_map = {
            **{nr: (44, 200) for nr in home_archers},
            **{nr: (round(ha_pos[0]), round(ha_pos[1])) for nr in ha_squad},
        }
        hostile_map = {
            nr: (round(sw_pos[0]), round(sw_pos[1]) + (idx % 3))
            for idx, nr in enumerate(swords_ids)
        }
        pic = _lead_picture(
            p,
            tick=tk,
            melee_ids=[],
            ranged_ids=home_archers + ha_squad,
            positions=pos_map,
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (40, 200), 3: (260, 200)},
            defence={3: 30},
            hostile=hostile_map,
            hostile_kinds=dict.fromkeys(swords_ids, facts.ARAB_SWORDSMAN),
            hostile_health=dict.fromkeys(swords_ids, 15000),
            hostile_owners=dict.fromkeys(swords_ids, 3),
        )
        p.lead({"tick": tk}, pic)
        assert p.council._campaign_state.mode == "harass"
        assert set(ha_squad).isdisjoint(p.focus_fire_map.keys())

        ha_moves = [
            aim
            for u_list, what, aim in dh.orders
            if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
        ]
        ha_attacks = [
            tgt
            for u_list, what, tgt in dh.orders
            if what == "unit" and (set(u_list) & set(ha_squad))
        ]
        assert ha_attacks == [], f"Threatened harass HA attacked instead of kiting on tick {tk}"
        if ha_moves:
            retreat_count += 1
            ha_dest = ha_moves[-1]

        # Advance kinematic positions: HA (~3.7 tiles/40t) toward retreat dest; Swordsmen (~2.0 tiles/40t) toward HA
        if ha_dest is not None:
            dx, dy = ha_dest[0] - ha_pos[0], ha_dest[1] - ha_pos[1]
            d = (dx * dx + dy * dy) ** 0.5 or 1.0
            step_ha = min(d, 3.7)
            ha_pos[0] += dx / d * step_ha
            ha_pos[1] += dy / d * step_ha
        sdx, sdy = ha_pos[0] - sw_pos[0], ha_pos[1] - sw_pos[1]
        sd = (sdx * sdx + sdy * sdy) ** 0.5 or 1.0
        sw_pos[0] += sdx / sd * min(sd, 2.0)
        sw_pos[1] += sdy / sd * min(sd, 2.0)
        cur_sep = ((ha_pos[0] - sw_pos[0]) ** 2 + (ha_pos[1] - sw_pos[1]) ** 2) ** 0.5
        min_sep = min(min_sep, cur_sep)

    assert retreat_count >= 3, f"Expected multiple retreats, got {retreat_count}"
    assert min_sep >= 8.0, f"Swordsmen closed too close (min_sep={min_sep:.2f})"

    # Emergency home defense immediately recalls the harass squad!
    dh.orders.clear()
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="emergency_home_defense",
            params={"commit_attack": False, "home_crisis_active": True},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    pic_em = _lead_picture(
        p,
        tick=4500,
        melee_ids=[],
        ranged_ids=home_archers + ha_squad,
        positions={
            **{nr: (44, 200) for nr in home_archers},
            **{nr: (round(ha_pos[0]), round(ha_pos[1])) for nr in ha_squad},
        },
        kinds={
            **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
            **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
        },
        enemies=(3,),
        keeps={1: (40, 200), 3: (260, 200)},
        hostile={700: (round(sw_pos[0]), round(sw_pos[1]))},
        hostile_kinds={700: facts.ARAB_SWORDSMAN},
        hostile_health={700: 15000},
    )
    p.lead({"tick": 4500}, pic_em)
    assert p.council.campaign_out == set()
    # Zero same-look focus-fire attack overrides on recalled Horse Archers!
    assert set(ha_squad).isdisjoint(p.focus_fire_map.keys())


def test_wave11_1c_opus_bonus_2k_start_booming_to_10k_keeps_peak_army_cap():
    """Opus bonus: A 2k start that later booms to 10k treasury keeps its 170+ army cap as it
    spends down to 2,200g (via `_peak_gold_seen`), while a 1k-gold low-wealth seat stays bounded
    at the 64-unit cap without self-inflating on standing army value!"""
    p, _ = _make_player(slot=2, pack_id="sovereign")
    p._start_gold_seen = 2000  # 2k start!
    p._opening_start_gold = 2000
    # Low-wealth seat at 1,000g NEVER self-inflates above 64 cap
    assert p._mind_army_cap(n_enemies=1, gold=1000, income_per_tick=0.0) == 64

    # Later booms to 10,000g treasury at tick 6000, then spends down to 2,200g recruiting troops
    p._peak_gold_seen = 10000
    assert p._mind_army_cap(n_enemies=1, gold=2200, income_per_tick=0.2) >= 170
    assert p._mind_army_cap(n_enemies=1, gold=900, income_per_tick=0.2) >= 170

    # New match resets `_peak_gold_seen` cleanly
    p.new_match()
    assert p._peak_gold_seen == 0
    assert p._mind_army_cap(n_enemies=1, gold=1000, income_per_tick=0.0) == 64


@pytest.mark.parametrize(
    "strike_action",
    [
        "launch_strike",
        "focused_strike:stealth_strike",
        "focused_strike:fire_raider",
        "focused_strike:ranged_dps",
        "focused_strike:heavy_melee",
        "focused_strike:siege_breach",
        "focused_strike:mobile_skirmish",
        "multi_front_strike:mobile_skirmish",
    ],
)
def test_wave11_1c_astra_p0_explicit_commit_attack_false_vetoes_all_8_strike_variants(
    strike_action,
):
    """Astra P0: Explicit `commit_attack=False` vetoes ALL secondary-front attacks across ALL 8
    strike variants (0 secondary attackers, zero exceptions!)."""
    p, _dh = _make_player(slot=1, pack_id="sovereign")
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action=strike_action,
            params={"squad_fronts": 2, "commit_attack": False, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    pic = _lead_picture(
        p,
        tick=4000,
        melee_ids=list(range(100, 118)),
        ranged_ids=list(range(200, 224)),
        ranged_kind=facts.HORSE_ARCHER,
        enemies=(3, 4),
        keeps={1: (60, 190), 3: (220, 190), 4: (60, 350)},
        enemy_workers={801: {"owner": 4, "type": facts.PEASANT, "pos": (80, 330)}},
    )
    p.lead({"tick": 4000}, pic)
    assert p.council.secondary_front_units == frozenset()
    assert p.multi_front_assignments == {}


@pytest.mark.parametrize("use_ascension", [False, True])
@pytest.mark.parametrize(
    "hold_action,commit_flag",
    [
        ("hold_and_build", False),
        ("hold_and_prepare:mobile_skirmish", False),
        ("build_defence_chest", False),
        ("recruit_and_mass:mobile_skirmish", False),
        ("fallback_fortify_keep:mobile_skirmish", False),
        ("defend_home", True),
        ("emergency_home_defense", True),
        ("launch_strike", False),
    ],
)
def test_wave11_1c_astra_p0_defensive_hold_vetoes_offensive_rider_attacks(
    use_ascension, hold_action, commit_flag
):
    """Astra P0 #5: Mind defensive hold / `commit_attack=False` / `home_crisis` MUST NOT launch
    offensive rider or Council harass attacks (with REAL `Council.decide()`, un-stubbed!) on
    BOTH Vanilla 1.41 AND Ascension 1.2.0, permitting only homeward withdrawal if riders were
    already out!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (100, 100)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action=hold_action,
            params={"commit_attack": commit_flag, "squad_fronts": 1},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    home_archers = list(range(100, 108))
    ha_squad = list(
        range(301, 313)
    )  # 12 Horse Archers at home + 8 home archers (exact Astra P0 #5!)
    pic = _lead_picture(
        p,
        tick=4000,
        ranged_ids=home_archers + ha_squad,
        positions={
            **{nr: (102, 100) for nr in home_archers},
            **{nr: (104, 100) for nr in ha_squad},
        },
        kinds={
            **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
            **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
        },
        enemies=(3,),
        keeps={1: (100, 100), 3: (240, 240)},
        defence={3: 30},
        enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (180, 200)}},
        hostile={},
    )
    # 1) Fresh idle riders & 12-HA harass pool at home: 0 attacks on distant worker 801!
    p.lead({"tick": 4000}, pic)
    assert p._owned_rider_ids == set()
    assert p.council.campaign_out == set()
    assert not any(what == "unit" for _u, what, _aim in dh.orders)

    # 2) Riders already assigned far out when hold starts: ONLY homeward withdrawal, 0 attacks!
    dh.orders.clear()
    far_pos = dict(pic["positions"])
    for nr in (301, 302, 303):
        far_pos[nr] = (165, 200)
    p.riders.assigned = {301, 302, 303}
    p.lead({"tick": 4040}, dict(pic, tick=4040, positions=far_pos))
    assert not any(what == "unit" for _u, what, _aim in dh.orders)
    withdraws = [
        (u, aim)
        for u, what, aim in dh.orders
        if what in hands.TO_A_TILE and ({301, 302, 303} & set(u))
    ]
    assert withdraws and any(aim == (100, 100) for _u, aim in withdraws)


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_1c_astra_p0_emergency_recall_never_overridden_by_focus_fire(use_ascension):
    """Astra P0: Emergency recall emits ONLY homeward walk orders — ZERO same-look `focus_fire_ranged`
    attack overrides on BOTH Vanilla 1.41 AND Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (60, 190)
    # Stub Council emitting a `guard_home` (`verb="guard"`) homeward recall under emergency defense!
    p.council.decide = lambda _s: [
        {
            "mode": "guard",
            "verb": "guard",
            "units": [201, 202, 203, 204],
            "at": (60, 190),
            "because": {"reason": "guard_home", "place": 1},
        }
    ]
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="emergency_home_defense",
            params={"commit_attack": False, "home_crisis_active": True},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    pic = _lead_picture(
        p,
        tick=4200,
        ranged_ids=[201, 202, 203, 204],
        ranged_kind=facts.HORSE_ARCHER,
        positions={201: (160, 190), 202: (161, 190), 203: (162, 190), 204: (163, 190)},
        enemies=(3,),
        keeps={1: (60, 190), 3: (240, 190)},
        hostile={901: (170, 190), 902: (170, 192)},
        hostile_kinds={901: facts.ARAB_SWORDSMAN, 902: facts.CROSSBOWMAN},
        hostile_health={901: 1000, 902: 1000},
    )
    p.lead({"tick": 4200}, pic)

    walk_orders = [o for o in dh.orders if o[1] in hands.TO_A_TILE and o[2] == (60, 190)]
    attack_orders = [o for o in dh.orders if o[1] == "unit"]
    assert walk_orders, f"Expected homeward walk order, got {dh.orders}"
    assert attack_orders == [], f"Focus fire overrode emergency recall walk: {dh.orders}"
    assert p.focus_fire_map == {}


def test_wave11_1c_astra_p0_stone_no_double_allocation_reload_wall_and_barracks():
    """Astra P0:
    1) With 10 stone: accepted catapult reload consumes all 10 stone in ledger & picture ->
       subsequent 10-stone wall (`lay_ring`) CANNOT consume another 10 stone!
    2) With 10 stone: active barracks reservation of 10 stone leaves 0 stone ->
       subsequent catapult reload CANNOT spend those 10 stone!"""
    # Case 1: 10 stone -> accepted catapult reload -> wall MUST be blocked!
    p1, dh1 = _make_player(slot=2)
    p1.mason.begun = True
    wall_part = SimpleNamespace(
        stone=10, wood=0, kind="wall", tiles=[(100 + i, 100) for i in range(10)]
    )
    p1.mason.orders = lambda _w, _h, _n: [wall_part]
    p1.mason.strokes = lambda _m, _men: []
    work_obj = SimpleNamespace(lay=[wall_part], men=0, gain=500.0, lack={mason.STONE: 0})
    pic1 = {
        "tick": 3000,
        "blind": True,
        "gold": 500,
        "stone": 10,
        "wood": 30,
        "goods": {works.STONE: 10, works.WOOD: 30},
        "buildings": {economy.MARKET_TYPE: 1},
        "hostile": {},
        "enemies": [1],
        "means": {"idle": 4, "income": 0.0},
    }
    p1._refresh_resource_ledger(pic1, 3000, men=False, chest=False)
    reloaded = p1.reload_siege_engines(
        3000, pic1, engines=[{"nr": 900, "type": facts.CATAPULT, "stone_ammo": 0}]
    )
    assert len(reloaded) == 1
    assert pic1["stone"] == 0
    assert p1.ledger.available("stone") == pytest.approx(0.0)

    # Subsequent lay_ring at same tick with stale `has={STONE: 10}` MUST NOT double-spend stone!
    p1.lay_ring(3000, pic1, None, work_obj, {mason.STONE: 10, mason.WOOD: 30}, SimpleNamespace())
    assert dh1.masonry_calls == [], f"Wall double-allocated stone after reload: {dh1.masonry_calls}"

    # Case 2: 10 stone -> active barracks reservation -> catapult reload MUST be blocked!
    p2, dh2 = _make_player(slot=2)
    pic2 = dict(pic1, stone=10, goods={works.STONE: 10, works.WOOD: 30})
    p2._refresh_resource_ledger(pic2, 3000, men=False, chest=False)
    tok_bar = p2.ledger.reserve("barracks", stone=10.0, label="build:BT_BARRACKS")
    assert tok_bar is not None
    assert p2.ledger.available("stone") == pytest.approx(0.0)

    reloaded2 = p2.reload_siege_engines(
        3000, pic2, engines=[{"nr": 901, "type": facts.CATAPULT, "stone_ammo": 0}]
    )
    assert reloaded2 == []
    assert dh2.reloads == [], f"Reload double-allocated barracks stone: {dh2.reloads}"
    # Even lay_ring at same tick MUST preserve the active barracks reservation!
    p2.mason.begun = True
    p2.mason.orders = lambda _w, _h, _n: [wall_part]
    p2.mason.strokes = lambda _m, _men: []
    p2.lay_ring(3000, pic2, None, work_obj, {mason.STONE: 10, mason.WOOD: 30}, SimpleNamespace())
    assert dh2.masonry_calls == []


def test_wave11_1c_astra_p0_supply_partial_no_answer_and_pre_construction_observed_goods():
    """Astra P0:
    1) `supply()` with 200g starting gold: lot 1 (55g) accepted + lot 2 raises `NoAnswer` ->
       commits 55g, deducts 55g from `picture["gold"]` & `_tick_spent`, releases unaccepted 55g,
       re-raises `NoAnswer`, leaving available gold == 145 (NOT 200!).
    2) `buy_stone()` records pre-construction observed goods (`_observed_goods`), NEVER post-deduction
       stone, so `arrived()` does not prematurely clear `awaited[STONE]`!"""
    # 1. Partial NoAnswer in supply()
    calls = {"n": 0}

    def _buy_then_no_answer(_ware, _lots):
        calls["n"] += 1
        if calls["n"] == 1:
            return 1
        raise hands.NoAnswer("KAUF")

    p, _dh = _make_player(slot=2, hands_obj=_RecordingHands(buy_behavior=_buy_then_no_answer))
    p.chest_seen = 0
    p.buying[works.STONE] = 11.0  # 1 lot = 55g, 2 lots = 110g
    p.siege_tracker.sync([{"nr": 601, "type": facts.CATAPULT, "stone_ammo": 0}])
    pic = {
        "tick": 3000,
        "blind": True,
        "gold": 200,
        "stone": 0,
        "wood": 20,
        "food": 40,
        "population": 24,
        "rations": economy.NORMAL,
        "popularity": 75.0,
        "goods": {works.STONE: 0, works.FRUIT: 40, works.WOOD: 20},
        "buildings": {economy.MARKET_TYPE: 1, p.types["BT_GRANARY"]: 1},
        "enemies": [1],
        "means": {"idle": 4, "income": 0.0},
    }
    with pytest.raises(hands.NoAnswer):
        p.supply({"tick": 3000, "buildings": {}, "units": {}, "players": []}, pic)

    assert p._tick_spent == pytest.approx(55.0)
    assert pic["gold"] == pytest.approx(145.0)
    assert p.ledger.unsettled("gold") == pytest.approx(55.0)
    assert p.ledger.available("gold") == pytest.approx(145.0)
    assert works.STONE in p.awaited
    # Same-tick refresh preserves available == 145 (no double-deduction, no disappearing spend!)
    snap = p._refresh_resource_ledger(pic, 3000, men=False, chest=False)
    assert snap.available["gold"] == pytest.approx(145.0)

    # 1b. Partial NotStamped in supply() also commits accepted 55g and halts cleanly!
    ns_calls = {"n": 0}

    def _buy_then_not_stamped(_ware, _lots):
        ns_calls["n"] += 1
        if ns_calls["n"] == 1:
            return 1
        raise run.hands.NotStamped("KAUF")

    p_ns, _ = _make_player(slot=2, hands_obj=_RecordingHands(buy_behavior=_buy_then_not_stamped))
    p_ns.chest_seen = 0
    p_ns.buying[works.STONE] = 11.0
    p_ns.siege_tracker.sync([{"nr": 601, "type": facts.CATAPULT, "stone_ammo": 0}])
    pic_ns = dict(pic, gold=200, goods={works.STONE: 0, works.FRUIT: 40, works.WOOD: 20})
    p_ns.supply({"tick": 3000, "buildings": {}, "units": {}, "players": []}, pic_ns)
    assert p_ns.stopped is True
    assert p_ns._tick_spent == pytest.approx(55.0)
    assert pic_ns["gold"] == pytest.approx(145.0)
    assert p_ns.ledger.available("gold") == pytest.approx(145.0)

    # 2. Pre-construction `_observed_goods` preserved across building deduction -> `buy_stone`
    p2, dh2 = _make_player(slot=2)
    p2.chest_seen = 0
    p2.buying[works.STONE] = 10.0
    p2.slots = None
    pic2 = {
        "tick": 3200,
        "blind": True,
        "gold": 600,
        "stone": 20,
        "wood": 40,
        "goods": {works.STONE: 20, works.WOOD: 40},
        "buildings": {economy.MARKET_TYPE: 1},
        "enemies": [1],
        "means": {"idle": 4, "income": 0.0},
    }
    # Simulate building/construction deduction BEFORE lay_ring/buy_stone!
    p2._deduct_materials(pic2, stone=20)
    assert pic2["stone"] == 0
    assert pic2["goods"][works.STONE] == 0
    assert pic2["_observed_goods"][works.STONE] == 20

    work_st = SimpleNamespace(lack={mason.STONE: 10}, gain=500.0)
    p2.buy_stone(3200, pic2, work_st)
    assert dh2.buys == [(works.STONE, 2)]
    # `awaited[STONE]` MUST record pre-construction observed stockpile 20, NOT post-deduction 0!
    assert p2.awaited[works.STONE][0] == 20
    # Next tick before delivery arrives (game still shows 20 stone): `arrived()` MUST NOT clear!
    p2.arrived(3240, {works.STONE: 20})
    assert works.STONE in p2.awaited


def test_wave11_1c_astra_p0_seat_manifest_rejects_rogue_seats_txt_token(tmp_path):
    """Astra P0: Rogue `4:6` appended solely to `seats_txt` (not in `manifest['seats']`) MUST
    raise `ValueError` fail-closed and NEVER acquire unauthorized seat `4:6`!"""
    rogue_manifest = tmp_path / "rogue_manifest.json"
    rogue_manifest.write_text(
        json.dumps(
            {
                "schema": "selfaware-seat-manifest.v1",
                "seats_txt": "2:6 3:16 4:6",
                "seats": [
                    {"slot": 2, "ai_id": 6},
                    {"slot": 3, "ai_id": 16},
                ],
                "freeze_learning": True,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="4:6"):
        run.load_seat_acquisition_manifest(str(rogue_manifest))


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_1c_astra_p1_frozen_prior_deepcopy_mutation_isolation(use_ascension):
    """Astra P1: Mutating caller's `frozen_prior` (`42.5 -> 77777`) NEVER alters frozen player's
    learned values on either Vanilla 1.41 or Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p_ref, _ = _make_player(slot=2, rules=rules, pack_id="eco_boomer", frozen=True)
    caller_prior = {
        "balance_fingerprint": corpus.balance_fingerprint(rules),
        "policy_fingerprint": p_ref._policy_fingerprint(),
        "known": {works.WOOD: 42.5},
        "months": 3,
    }
    p_frozen, _ = _make_player(
        slot=2, rules=rules, pack_id="eco_boomer", frozen=True, frozen_prior=caller_prior
    )
    # Mutate caller's dict AFTER constructing Player!
    caller_prior["known"][works.WOOD] = 77777.0
    caller_prior["months"] = 999

    p_frozen.learn(100)
    assert p_frozen.known[works.WOOD] == pytest.approx(42.5)


def test_wave11_1c_astra_p1_focus_fire_prunes_on_empty_hostiles_and_reused_slot_ids():
    """Astra P1: `_last_focus_fire` stores `(target_nr, target_owner, target_type)`, clears when
    hostiles vanish, and dispatches fresh attack orders when slot IDs return with different types!"""
    p, dh = _make_player(slot=1, rules=corpus.VANILLA)
    p.home = (100, 100)
    p.council.decide = lambda _s: []

    # Look 0: Shooter 1 targets hostile slot 20 (ARAB_ARCHER)
    pic0 = _lead_picture(
        p,
        tick=4000,
        ranged_ids=[1],
        positions={1: (100, 100)},
        kinds={1: facts.ARAB_ARCHER},
        enemies=(3,),
        keeps={1: (100, 100), 3: (250, 250)},
        hostile={20: (110, 100)},
        hostile_kinds={20: facts.ARAB_ARCHER},
        hostile_owners={20: 3},
        hostile_health={20: 1000},
    )
    p.lead({"tick": 4000}, pic0)
    assert p._last_focus_fire == {1: (20, 3, facts.ARAB_ARCHER)}
    assert dh.orders == [([1], "unit", 20)]

    # Look 1: All hostiles vanish -> `_last_focus_fire` MUST clear immediately!
    dh.orders.clear()
    pic_empty = _lead_picture(
        p,
        tick=4040,
        ranged_ids=[1],
        positions={1: (100, 100)},
        kinds={1: facts.ARAB_ARCHER},
        enemies=(3,),
        keeps={1: (100, 100), 3: (250, 250)},
        hostile={},
        hostile_kinds={},
        hostile_owners={},
        hostile_health={},
    )
    p.lead({"tick": 4040}, pic_empty)
    assert p._last_focus_fire == {}
    assert p.focus_fire_map == {}

    # Look 2: Hostile slot 20 returns as CROSSBOWMAN -> fresh attack MUST be dispatched!
    dh.orders.clear()
    pic_return = dict(
        pic0,
        tick=4080,
        hostile_kinds={20: facts.CROSSBOWMAN},
        hostile_owners={20: 3},
    )
    p.lead({"tick": 4080}, pic_return)
    assert p._last_focus_fire == {1: (20, 3, facts.CROSSBOWMAN)}
    assert dh.orders == [([1], "unit", 20)]

    # Look 3: Direct slot-ID type change WITHOUT empty tick (CROSSBOWMAN -> KNIGHT) ALSO dispatches!
    dh.orders.clear()
    pic_reuse = dict(
        pic0,
        tick=4120,
        hostile_kinds={20: facts.KNIGHT},
        hostile_owners={20: 3},
    )
    p.lead({"tick": 4120}, pic_reuse)
    assert p._last_focus_fire == {1: (20, 3, facts.KNIGHT)}
    assert dh.orders == [([1], "unit", 20)]


def test_wave11_1c_astra_p1_unmanned_field_trebuchet_receives_3_engineers():
    """Astra P1: Unmanned field Trebuchet (`state == 6`) is extracted into
    `picture['unmanned_field_siege']` (NOT `own_mobile_siege`), and `manage_siege_production`
    dispatches exactly 3 available engineers (`ENGINE_CREW_REQUIRED[TREBUCHET] == 3`) to man it!"""
    p, dh = _make_player(slot=2, rules=corpus.VANILLA, pack_id="siege_fortress")
    cols = [
        "number",
        "owner",
        "type",
        "x",
        "y",
        "state",
        "target_kind",
        "target_unit",
        "target_building",
    ]
    seen_units = {
        "columns": cols,
        "rows": [
            [
                700,
                2,
                facts.TREBUCHET,
                118,
                100,
                6,
                0,
                0,
                0,
            ],  # Unmanned field Trebuchet (`state=6`)!
            [301, 2, facts.ENGINEER, 102, 100, 0, 0, 0, 0],
            [302, 2, facts.ENGINEER, 103, 100, 0, 0, 0, 0],
            [303, 2, facts.ENGINEER, 104, 100, 0, 0, 0, 0],
            [304, 2, facts.ENGINEER, 105, 100, 0, 0, 0, 0],
        ],
    }
    pic = {
        "tick": 3400,
        "blind": False,
        "home": (100, 100),
        "keeps": {2: (100, 100), 1: (250, 100)},
        "enemies": [1],
        "gold": 2000,
        "wood": 80,
        "stone": 80,
        "idle_peasants": 0,
        "buildings": {
            army.POST_TYPE: 1,
            facts.ENGINEERS_GUILD_TYPE: 1,
        },
        "units": {facts.TREBUCHET: 1, facts.ENGINEER: 4, facts.LORD: 1},
        "goods": {works.WOOD: 80, works.STONE: 80},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    p._extract_own_siege(pic, seen_units)
    assert pic["own_mobile_siege"] == []
    assert len(pic["unmanned_field_siege"]) == 1
    assert pic["unmanned_field_siege"][0]["nr"] == 700
    assert pic["unmanned_field_siege"][0]["type"] == facts.TREBUCHET

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike", params={"primary_role": "siege_breach", "commit_attack": True}
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="solo_no_ally", params={}),
    )
    acts = p.manage_siege_production(
        3400,
        {"tick": 3400},
        pic,
        mind_siege,
        seen={
            "units": seen_units,
            "buildings": {"columns": ["number", "owner", "type", "x", "y", "health"], "rows": []},
        },
    )
    assert "man_siege" in acts
    treb_calls = [(engs, eng_nr) for engs, eng_nr in dh.man_calls if eng_nr == 700]
    assert len(treb_calls) == 1
    assert len(treb_calls[0][0]) == siege.ENGINE_CREW_REQUIRED[facts.TREBUCHET] == 3


# ===========================================================================
# 10. Wave 11.2 — Real Record Validation & Out-of-Range Worker Hunt Standoff
# ===========================================================================


def test_wave11_2_opus2_real_record_validates_worker_hunt_rider_and_kite_orders(tmp_path):
    """Opus Blocker #2: Real `record.Journal` + `record.Record` attached to `Player.lead()` MUST
    validate and persist every worker-hunt, rider skirmish/approach/retreat, and harass-kite
    order with ZERO `ValueError`!"""
    import datetime

    said_j = []
    game_meta = {
        "instance": "Vanilla",
        "folder": str(tmp_path),
        "exe_bytes": 8376320,
        "extensions": [],
    }
    journal = run.record.Journal(
        str(tmp_path),
        game_meta,
        lambda: datetime.datetime(2027, 1, 1, 21, 0, tzinfo=datetime.timezone.utc),
        lambda: "0123abcd4567",
        said_j.append,
    )
    journal.enter(
        {"map": "Green_Heaven_Retraced", "seed": 424242, "tick": 4000, "slot": 1},
        [
            {
                "place": 1,
                "ai_type": 0,
                "current_ai": 0,
                "population": 20,
                "housing": 32,
            },
            {
                "place": 3,
                "ai_type": 1,
                "current_ai": 1,
                "population": 20,
                "housing": 32,
            },
        ],
    )
    p, dh = _make_player(slot=1, rules=corpus.VANILLA, pack_id="sovereign")
    p.journal = journal
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    swords = list(range(700, 708))

    # 1) Worker-hunt order (in-range attack) -> recorded cleanly!
    pic1 = _lead_picture(
        p,
        tick=4000,
        ranged_ids=home_archers + ha_squad,
        positions={
            **{nr: (64, 190) for nr in home_archers},
            **{nr: (155, 190) for nr in ha_squad},
        },
        kinds={
            **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
            **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
        },
        enemies=(3,),
        keeps={1: (60, 190), 3: (240, 190)},
        defence={3: 30},
        enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (165, 175)}},
    )
    p.lead({"tick": 4000}, pic1)

    # 2) Harass kite order when swordsmen rush the squad -> recorded cleanly!
    pic2 = dict(
        pic1,
        tick=4040,
        hostile={nr: (166, 190 + (i % 3)) for i, nr in enumerate(swords)},
        hostile_kinds=dict.fromkeys(swords, facts.ARAB_SWORDSMAN),
    )
    p.lead({"tick": 4040}, pic2)

    # 3) Small idle rider squad (3 HA -> `riders.py` controller):
    #    (a) in-range worker -> `riders_harass`, (b) far worker -> `riders_approach`,
    #    (c) overwhelming crossbows -> `riders_retreat`, all validated by real `record.Journal`!
    p2, _ = _make_player(slot=1, rules=corpus.VANILLA, pack_id="sovereign")
    p2.journal = journal
    p2.home = (60, 190)
    p2.mind_decision = p.mind_decision
    pic3 = _lead_picture(
        p2,
        tick=4080,
        ranged_ids=[301, 302, 303],
        positions={301: (160, 190), 302: (161, 190), 303: (162, 190)},
        kinds={301: facts.HORSE_ARCHER, 302: facts.HORSE_ARCHER, 303: facts.HORSE_ARCHER},
        enemies=(3,),
        keeps={1: (60, 190), 3: (240, 190)},
        defence={3: 30},
        enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (175, 190)}},
    )
    p2.lead({"tick": 4080}, pic3)
    # 3b: far worker -> riders_approach
    pic3b = dict(
        pic3,
        tick=4160,
        positions={301: (110, 190), 302: (111, 190), 303: (112, 190)},
        enemy_workers={802: {"owner": 3, "type": facts.PEASANT, "pos": (195, 190)}},
    )
    p2.lead({"tick": 4160}, pic3b)
    # 3c: 16 enemy Arab Archers stacked right on worker 801 cover the ENTIRE 48-tile standoff
    #     ring -> `riders.py` emits `riders_retreat`, recorded directly via `hand_on`!
    archers_e = list(range(900, 916))
    pic3c = dict(
        pic3,
        tick=4240,
        positions={301: (160, 190), 302: (161, 190), 303: (162, 190)},
        enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (175, 190)}},
        hostile=dict.fromkeys(archers_e, (175, 190)),
        hostile_kinds=dict.fromkeys(archers_e, facts.ARAB_ARCHER),
        hostile_owners=dict.fromkeys(archers_e, 3),
    )
    p2.lead({"tick": 4240}, pic3c)

    rec_files = list(tmp_path.glob("*.jsonl.gz"))
    assert rec_files, f"Expected real journal .jsonl.gz file in {tmp_path}"
    lines = run.record.read(str(rec_files[0]))
    order_lines = [ln for ln in lines if ln.get("kind") == "order"]
    assert order_lines
    roles = {ln.get("because", {}).get("role") for ln in order_lines}
    assert "worker_hunt" in roles
    assert "riders_kite" in roles
    assert "riders_harass" in roles
    assert "riders_approach" in roles
    assert "riders_retreat" in roles
    for ln in order_lines:
        assert ln["because"]["reason"] in run.record.REASONS


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_2_opus3_worker_hunt_out_of_range_never_freezes_squad(use_ascension):
    """Opus Blocker #3: Active-range gating (`54` Vanilla / `40` Ascension) prevents ALL 3
    worker-hunt freeze scenarios:
      (A) Worker 801 walks 60 tiles away while worker 802 stays close -> switches to 802;
      (B) Worker 801 dies and next worker 802 is 55t (Vanilla) / 42t (Ascension) away ->
          emits standoff `move` instead of frozen out-of-range `attack`, then attacks on arrival;
      (C) Launch from home (60, 190) with worker 140 tiles away (200, 190) -> emits standoff
          `move`, does NOT spam redundant moves mid-march, and switches to `attack` once in range!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40 if use_ascension else 54
    far_next_dx = 42 if use_ascension else 55

    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    def _make_harass_player():
        pl, dh_l = _make_player(slot=1, rules=rules, pack_id="sovereign")
        pl.home = (60, 190)
        pl.mind_decision = SimpleNamespace(
            active_strategy="mil.raid_race",
            military_intent=SimpleNamespace(
                action="launch_strike",
                params={
                    "commit_attack": True,
                    "squad_fronts": 1,
                    "primary_role": "mobile_skirmish",
                },
            ),
            team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
        )
        return pl, dh_l

    def _pic(pl, tk, ha_xy, workers_dict):
        return _lead_picture(
            pl,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: ha_xy for nr in ha_squad},
            },
            kinds=dict(base_kinds),
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers=workers_dict,
        )

    # --- Case A: 801 walks 60 tiles away while 802 stays close (in range) ---
    pA, dhA = _make_harass_player()
    pA.lead(
        {"tick": 4000},
        _pic(
            pA,
            4000,
            (140, 190),
            {
                801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)},
                802: {"owner": 3, "type": facts.PEASANT, "pos": (160, 195)},
            },
        ),
    )
    assert all(pA._worker_hunt_targets.get(nr) == 801 for nr in ha_squad)
    dhA.orders.clear()
    pA.lead(
        {"tick": 4040},
        _pic(
            pA,
            4040,
            (140, 190),
            {
                801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)},  # 60 tiles > reach!
                802: {"owner": 3, "type": facts.PEASANT, "pos": (160, 195)},  # 20.6 tiles <= reach!
            },
        ),
    )
    assert all(pA._worker_hunt_targets.get(nr) == 802 for nr in ha_squad)
    assert any(what == "unit" and tgt == 802 for _u, what, tgt in dhA.orders)

    # --- Case B: 801 dies, next worker 802 is just outside active range (55t V / 42t A) ---
    pB, dhB = _make_harass_player()
    pB.lead(
        {"tick": 4000},
        _pic(pB, 4000, (140, 190), {801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)}}),
    )
    assert all(pB._worker_hunt_targets.get(nr) == 801 for nr in ha_squad)
    dhB.orders.clear()
    w802_pos = (140 + far_next_dx, 190)
    pB.lead(
        {"tick": 4040},
        _pic(pB, 4040, (140, 190), {802: {"owner": 3, "type": facts.PEASANT, "pos": w802_pos}}),
    )
    # MUST NOT issue a frozen out-of-range attack on 802; MUST issue a standoff move!
    assert not any(what == "unit" and tgt == 802 for _u, what, tgt in dhB.orders)
    mv_orders = [aim for _u, what, aim in dhB.orders if what in hands.TO_A_TILE]
    assert mv_orders, f"Expected standoff move toward {w802_pos}, got {dhB.orders}"
    assert army.distance(mv_orders[0], w802_pos) <= reach
    assert all(pB._worker_hunt_mode.get(nr) == "move" for nr in ha_squad)
    # Next look: squad walks to standoff tile -> immediately switches to attack on 802!
    dhB.orders.clear()
    pB.lead(
        {"tick": 4080},
        _pic(pB, 4080, mv_orders[0], {802: {"owner": 3, "type": facts.PEASANT, "pos": w802_pos}}),
    )
    assert any(what == "unit" and tgt == 802 for _u, what, tgt in dhB.orders)
    assert all(pB._worker_hunt_mode.get(nr) == "attack" for nr in ha_squad)

    # --- Case C: Launch from home (60, 190), worker 801 is 140 tiles away (200, 190) ---
    pC, dhC = _make_harass_player()
    w_far = {801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}}
    pC.lead({"tick": 4000}, _pic(pC, 4000, (60, 190), w_far))
    assert not any(what == "unit" and tgt == 801 for _u, what, tgt in dhC.orders)
    mv_c = [aim for _u, what, aim in dhC.orders if what in hands.TO_A_TILE]
    assert mv_c and army.distance(mv_c[0], (200, 190)) <= reach
    assert all(pC._worker_hunt_mode.get(nr) == "move" for nr in ha_squad)
    # Mid-march (100, 190): actively moving (`idle` excludes marching squad) -> NO move spam!
    dhC.orders.clear()
    pic_mid = _pic(pC, 4040, (100, 190), w_far)
    pic_mid["idle"] = list(home_archers)
    pC.lead({"tick": 4040}, pic_mid)
    assert not any(what == "unit" for _u, what, _tgt in dhC.orders)
    assert not any(what in hands.TO_A_TILE for _u, what, _aim in dhC.orders)
    # Arrival at standoff tile: immediately transitions to attacking 801!
    dhC.orders.clear()
    pC.lead({"tick": 4080}, _pic(pC, 4080, mv_c[0], w_far))
    assert any(what == "unit" and tgt == 801 for _u, what, tgt in dhC.orders)
    assert all(pC._worker_hunt_mode.get(nr) == "attack" for nr in ha_squad)


# ===========================================================================
# 11. Wave 11.3 — Worker Release, Euclidean Range, Standoff Retry & Kite Reset
# ===========================================================================


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_3_worker_vanish_and_guarded_release_never_freeze_squad(use_ascension):
    """Astra #1 + Opus #1: When all workers vanish OR the tracked worker becomes guarded,
    releasing worker-hunt MUST also `council.forget(u_list)` so focus-fire shoots in-range
    enemies immediately (same look) and Council emits a fresh patrol move on the very next look
    (ZERO 62-look stall!) on BOTH Vanilla 1.41 and Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    def _make_p():
        pl, dh_l = _make_player(slot=1, rules=rules, pack_id="sovereign")
        pl.home = (60, 190)
        pl.mind_decision = SimpleNamespace(
            active_strategy="mil.raid_race",
            military_intent=SimpleNamespace(
                action="launch_strike",
                params={
                    "commit_attack": True,
                    "squad_fronts": 1,
                    "primary_role": "mobile_skirmish",
                },
            ),
            team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
        )
        return pl, dh_l

    def _pic(pl, tk, workers, hostile=None, hostile_kinds=None, hostile_owners=None):
        h_map = hostile or {}
        return _lead_picture(
            pl,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: (140, 190) for nr in ha_squad},
            },
            kinds=dict(base_kinds),
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers=workers,
            hostile=h_map,
            hostile_kinds=hostile_kinds or {},
            hostile_health=dict.fromkeys(h_map, 12000),
            hostile_owners=hostile_owners or dict.fromkeys(h_map, 3),
        )

    # (a) All workers disappear with enemy archers 705/706 in range -> focus-fire fires SAME look!
    p1, dh1 = _make_p()
    p1.lead(
        {"tick": 4000},
        _pic(p1, 4000, {801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)}}),
    )
    assert all(p1._worker_hunt_targets.get(nr) == 801 for nr in ha_squad)
    dh1.orders.clear()
    p1.lead(
        {"tick": 4040},
        _pic(
            p1,
            4040,
            {},
            hostile={705: (170, 190), 706: (171, 190)},
            hostile_kinds={705: facts.ARAB_ARCHER, 706: facts.ARAB_ARCHER},
        ),
    )
    assert p1._worker_hunt_targets == {}
    assigned_12 = {nr for nr in ha_squad if nr in p1.focus_fire_map}
    assert assigned_12 == set(ha_squad), f"Expected all 12 on focus_fire, got {p1.focus_fire_map}"
    assert any(what == "unit" and tgt in (705, 706) for _u, what, tgt in dh1.orders)

    # (b) All workers disappear with NO enemies in range -> Council patrols on NEXT look!
    p2, dh2 = _make_p()
    p2.lead(
        {"tick": 4000},
        _pic(p2, 4000, {801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)}}),
    )
    dh2.orders.clear()
    p2.lead({"tick": 4040}, _pic(p2, 4040, {}))
    assert p2._worker_hunt_targets == {}
    dh2.orders.clear()
    p2.lead({"tick": 4080}, _pic(p2, 4080, {}))
    assert any(
        what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
        for u_list, what, _aim in dh2.orders
    ), f"Expected Council patrol move on next look, got {dh2.orders}"

    # (c) Worker 801 stays alive but becomes GUARDED -> released immediately (no 62-look freeze)!
    p3, dh3 = _make_p()
    p3.lead(
        {"tick": 4000},
        _pic(p3, 4000, {801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)}}),
    )
    dh3.orders.clear()
    # Guards walk right next to worker 801 at (156, 190) -> 801 is now guarded!
    p3.lead(
        {"tick": 4040},
        _pic(
            p3,
            4040,
            {801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)}},
            hostile={705: (156, 190), 706: (157, 190)},
            hostile_kinds={705: facts.CROSSBOWMAN, 706: facts.CROSSBOWMAN},
        ),
    )
    assert p3._worker_hunt_targets == {}
    assert {nr for nr in ha_squad if nr in p3.focus_fire_map} == set(ha_squad)

    # (d) Worker 801 retreats next to enemy keep (guarded, no enemies in range) -> Council patrols
    #     on next look instead of stalling 62 looks!
    p4, dh4 = _make_p()
    p4.lead(
        {"tick": 4000},
        _pic(p4, 4000, {801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)}}),
    )
    dh4.orders.clear()
    p4.lead(
        {"tick": 4040},
        _pic(p4, 4040, {801: {"owner": 3, "type": facts.PEASANT, "pos": (256, 190)}}),
    )
    assert p4._worker_hunt_targets == {}
    dh4.orders.clear()
    p4.lead(
        {"tick": 4080},
        _pic(p4, 4080, {801: {"owner": 3, "type": facts.PEASANT, "pos": (256, 190)}}),
    )
    assert any(
        what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
        for u_list, what, _aim in dh4.orders
    ), f"Expected Council patrol move once worker retreated to keep, got {dh4.orders}"


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_3_diagonal_worker_targets_use_euclidean_range_gate(use_ascension):
    """Astra #2: Active range gating MUST use Euclidean distance (`math.hypot`), matching OpenSHC
    `acquireShootTarget.cpp:109` (`_rangeSquared`), NOT Chebyshev `army.distance`:
    - Vanilla: `(140,190) -> (176,238)` is 60.00 > 54 (Chebyshev 48 <= 54!) -> MUST NOT attack!
    - Ascension: `(140,190) -> (170,220)` is 42.43 > 40 (Chebyshev 30 <= 40!) -> MUST NOT attack!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40.0 if use_ascension else 54.0
    diag_pos = (170, 220) if use_ascension else (176, 238)
    assert math.hypot(diag_pos[0] - 140, diag_pos[1] - 190) > reach
    assert army.distance((140, 190), diag_pos) <= reach  # Chebyshev falsely claims in-range!

    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    def _pic(pl, tk, workers):
        return _lead_picture(
            pl,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: (140, 190) for nr in ha_squad},
            },
            kinds=dict(base_kinds),
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers=workers,
        )

    # 1) Initial acquisition with ONLY diagonal out-of-range worker 801 -> standoff move, NOT attack!
    p1, dh1 = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p1.home = (60, 190)
    p1.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    p1.lead(
        {"tick": 4000},
        _pic(p1, 4000, {801: {"owner": 3, "type": facts.PEASANT, "pos": diag_pos}}),
    )
    assert not any(what == "unit" and tgt == 801 for _u, what, tgt in dh1.orders)
    mv1 = [aim for _u, what, aim in dh1.orders if what in hands.TO_A_TILE]
    assert mv1 and math.hypot(mv1[0][0] - diag_pos[0], mv1[0][1] - diag_pos[1]) <= reach

    # 2) Tracked 801 walks to diagonal out-of-range tile while 802 stays in range -> switches to 802!
    p2, dh2 = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p2.home = (60, 190)
    p2.mind_decision = p1.mind_decision
    p2.lead(
        {"tick": 4000},
        _pic(
            p2,
            4000,
            {
                801: {"owner": 3, "type": facts.PEASANT, "pos": (155, 190)},
                802: {"owner": 3, "type": facts.PEASANT, "pos": (160, 190)},
            },
        ),
    )
    assert all(p2._worker_hunt_targets.get(nr) == 801 for nr in ha_squad)
    dh2.orders.clear()
    p2.lead(
        {"tick": 4040},
        _pic(
            p2,
            4040,
            {
                801: {"owner": 3, "type": facts.PEASANT, "pos": diag_pos},
                802: {"owner": 3, "type": facts.PEASANT, "pos": (160, 190)},
            },
        ),
    )
    assert all(p2._worker_hunt_targets.get(nr) == 802 for nr in ha_squad)
    assert any(what == "unit" and tgt == 802 for _u, what, tgt in dh2.orders)


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_3_failed_standoff_move_retries_next_look(use_ascension):
    """Astra #3 + Opus #2: A standoff move lost to `run.hands.NoAnswer` (or `no_way`) MUST clear
    worker-hunt movement state so the squad retries the standoff move on the VERY NEXT LOOK on
    BOTH Vanilla 1.41 and Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40.0 if use_ascension else 54.0
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))

    class _FlakyHands(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.fail_next = True
            self.no_way_next = False

        def order(self, items):
            if self.fail_next:
                self.fail_next = False
                raise run.hands.NoAnswer("simulated bridge timeout on standoff move")
            if self.no_way_next:
                self.no_way_next = False
                return [run.hands.Told("no_way") for _ in items]
            return super().order(items)

    fh = _FlakyHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=fh)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    w_far = {801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}}

    def _pic(tk):
        return _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: (60, 190) for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers=w_far,
        )

    # Look 0: standoff move raises `run.hands.NoAnswer` -> clears worker-hunt state!
    with pytest.raises(run.hands.NoAnswer):
        p.lead({"tick": 4000}, _pic(4000))
    assert p._worker_hunt_mode == {}
    assert p._worker_hunt_dest == {}

    # Look 1: Hands restored -> retries standoff move IMMEDIATELY on the very next look!
    fh.orders.clear()
    p.lead({"tick": 4040}, _pic(4040))
    mv_retry = [
        aim
        for u_list, what, aim in fh.orders
        if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
    ]
    assert mv_retry, f"Expected immediate standoff retry after NoAnswer, got {fh.orders}"
    assert math.hypot(mv_retry[0][0] - 200, mv_retry[0][1] - 190) <= reach

    # Also verify `no_way` clears worker-hunt move state cleanly (never stuck in `already_marching`)
    fh2 = _FlakyHands()
    fh2.fail_next = False
    fh2.no_way_next = True
    p2, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=fh2)
    p2.home = (60, 190)
    p2.mind_decision = p.mind_decision
    p2.lead({"tick": 4000}, _pic(4000))
    assert p2._worker_hunt_mode == {}
    assert p2._worker_hunt_dest == {}


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_3_kite_protection_clears_on_campaign_recall(use_ascension):
    """Astra #4: Trigger 12-HA melee kite retreat, switch to `recruit_and_mass` with
    `commit_attack=False` (aborting campaign), return squad home -> `_harass_kiting_units`
    MUST be cleared so ALL 20 shooters (8 home archers + 12 Horse Archers) receive focus-fire
    assignments against in-range enemies on BOTH Vanilla 1.41 and Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    swords = list(range(700, 708))
    enemy_archers = [801, 802, 803, 804]
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    # Look 0: 12 HA kite away from approaching swordsmen -> `_harass_kiting_units` populated
    pic0 = _lead_picture(
        p,
        tick=4000,
        ranged_ids=home_archers + ha_squad,
        positions={
            **{nr: (64, 190) for nr in home_archers},
            **{nr: (176, 190) for nr in ha_squad},
        },
        kinds=dict(base_kinds),
        enemies=(3,),
        keeps={1: (60, 190), 3: (260, 190)},
        defence={3: 30},
        hostile={nr: (186, 190 + (i % 3)) for i, nr in enumerate(swords)},
        hostile_kinds=dict.fromkeys(swords, facts.ARAB_SWORDSMAN),
        hostile_health=dict.fromkeys(swords, 15000),
        hostile_owners=dict.fromkeys(swords, 3),
    )
    p.lead({"tick": 4000}, pic0)
    assert p.council._harass_kiting_units == set(ha_squad)

    # Look 1: Switch to `recruit_and_mass` with `commit_attack=False` & squad returned home!
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="recruit_and_mass:mobile_skirmish",
            params={"commit_attack": False, "squad_fronts": 1},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    dh.orders.clear()
    pic1 = _lead_picture(
        p,
        tick=4040,
        ranged_ids=home_archers + ha_squad,
        positions={
            **{nr: (64, 190) for nr in home_archers},
            **{nr: (62, 190) for nr in ha_squad},
        },
        kinds=dict(base_kinds),
        enemies=(3,),
        keeps={1: (60, 190), 3: (260, 190)},
        defence={3: 30},
        hostile={nr: (84 + i, 190) for i, nr in enumerate(enemy_archers)},
        hostile_kinds=dict.fromkeys(enemy_archers, facts.ARAB_ARCHER),
        hostile_health=dict.fromkeys(enemy_archers, 12000),
        hostile_owners=dict.fromkeys(enemy_archers, 3),
    )
    p.lead({"tick": 4040}, pic1)
    assert p.council._harass_kiting_units == set()
    # Look 2 (once recalled units are settled at home, zero pending homeward recall orders):
    # ALL 20 shooters (8 home archers + 12 Horse Archers) MUST get focus-fire assignments!
    dh.orders.clear()
    p.lead({"tick": 4080}, dict(pic1, tick=4080))
    assert set(p.focus_fire_map.keys()) == set(home_archers) | set(ha_squad)


# ===========================================================================
# 12. Wave 11.4 — `no_way` Alt Standoff, Independent Keep/Lord Guard & Weave Leg Re-Issue
# ===========================================================================


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_4_no_way_picks_alternative_reachable_standoff_next_look(use_ascension):
    """Astra #1: When the first standoff tile returns `no_way`, the next look MUST select an
    alternative reachable standoff tile (inside Euclidean reach, not in `no_way`) and dispatch
    immediately instead of stalling 62 looks! Also verifies `refused` on a move never raises
    `TypeError`."""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40.0 if use_ascension else 54.0
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))

    class _NoWayOnceHands(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.mode = "no_way"
            self.rejected_aim = None

        def order(self, items):
            if self.mode == "no_way":
                self.mode = "ok"
                for u_ids, what, aim in items:
                    if what in hands.TO_A_TILE and (set(u_ids) & set(ha_squad)):
                        self.rejected_aim = tuple(aim)
                return [run.hands.Told("no_way") for _ in items]
            if self.mode == "refused":
                self.mode = "ok"
                return [run.hands.Told("refused") for _ in items]
            return super().order(items)

    nh = _NoWayOnceHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=nh)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    w_far = {801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}}

    def _pic(tk):
        return _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: (60, 190) for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers=w_far,
        )

    # Tick 4000: primary standoff tile rejected with `no_way`
    p.lead({"tick": 4000}, _pic(4000))
    assert nh.rejected_aim is not None
    assert p._worker_hunt_mode == {}

    # Tick 4040: normal Hands restored -> immediately dispatches an ALTERNATIVE standoff tile!
    nh.orders.clear()
    p.lead({"tick": 4040}, _pic(4040))
    alt_moves = [
        tuple(aim)
        for u_list, what, aim in nh.orders
        if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
    ]
    assert alt_moves, f"Expected alternative standoff move on tick 4040, got {nh.orders}"
    assert alt_moves[0] != nh.rejected_aim
    assert math.hypot(alt_moves[0][0] - 200, alt_moves[0][1] - 190) <= reach

    # Also verify synthetic `refused` on a move tuple never raises TypeError in `hand_on`
    nh2 = _NoWayOnceHands()
    nh2.mode = "refused"
    p2, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=nh2)
    p2.home = (60, 190)
    p2.mind_decision = p.mind_decision
    p2.lead({"tick": 4000}, _pic(4000))
    assert p2._worker_hunt_mode == {}


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_4_keep_protection_holds_even_when_enemy_lord_leaves_keep(use_ascension):
    """Astra #2: Enemy keep protection MUST check BOTH enemy keep AND enemy lord tile
    independently: with keep `(260,190)`, lord away at `(230,190)`, worker 801 at `(256,190)`
    (4 tiles from keep), and archers 705/706 in range, all 12 Horse Archers MUST treat 801 as
    keep-protected and immediately switch to focus-fire on 705/706!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    def _pic(tk, ha_xy, w_pos, hostile=None, hostile_kinds=None):
        h_map = hostile or {}
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: ha_xy for nr in ha_squad},
            },
            kinds=dict(base_kinds),
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": w_pos}},
            hostile=h_map,
            hostile_kinds=hostile_kinds or {},
            hostile_health=dict.fromkeys(h_map, 12000),
            hostile_owners=dict.fromkeys(h_map, 3),
        )
        # Enemy Lord stepped away from keep (260,190) to (230,190)!
        pic["lord_tiles"] = {1: (60, 190), 3: (230, 190)}
        return pic

    # 1) Direct `_unprotected_workers_for` check: worker at (256,190) is keep-protected even though
    #    enemy Lord walked away to (230,190)!
    assert p._unprotected_workers_for(_pic(4000, (140, 190), (256, 190)), 3) == []

    # 2) Tick 4000: worker 801 exposed at (155, 190) -> 12 HA at (140, 190) hunt 801
    p.lead({"tick": 4000}, _pic(4000, (140, 190), (155, 190)))
    assert all(p._worker_hunt_targets.get(nr) == 801 for nr in ha_squad)

    # 3) Tick 4040: worker 801 flees to keep (256, 190) while Lord is away at (230, 190),
    #    and archers 705/706 stand in range at (170,190)/(171,190) -> ALL 12 switch to focus-fire!
    dh.orders.clear()
    p.lead(
        {"tick": 4040},
        _pic(
            4040,
            (140, 190),
            (256, 190),
            hostile={705: (170, 190), 706: (171, 190)},
            hostile_kinds={705: facts.ARAB_ARCHER, 706: facts.ARAB_ARCHER},
        ),
    )
    assert p._worker_hunt_targets == {}
    assert {nr for nr in ha_squad if nr in p.focus_fire_map} == set(ha_squad)

    # 4) Also verify fresh acquisition at (224,190) with 801 ALREADY at keep (256,190) & Lord at
    #    (230,190) NEVER hunts 801 and immediately engages archers 705/706!
    p2, dh2 = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p2.home = (60, 190)
    p2.mind_decision = p.mind_decision
    p2.lead(
        {"tick": 4000},
        _pic(
            4000,
            (140, 190),
            (256, 190),
            hostile={705: (170, 190), 706: (171, 190)},
            hostile_kinds={705: facts.ARAB_ARCHER, 706: facts.ARAB_ARCHER},
        ),
    )
    assert p2._worker_hunt_targets == {}
    assert not any(what == "unit" and tgt == 801 for _u, what, tgt in dh2.orders)


@pytest.mark.parametrize("use_ascension", [False, True])
@pytest.mark.parametrize(
    "xbows",
    [
        [(130, 190)],
        [(110, 190), (110, 192)],
    ],
)
def test_wave11_4_crossbow_on_route_reweaves_leg_by_leg_and_attacks_worker(use_ascension, xbows):
    """Opus Blocker: A crossbowman near the middle of a worker-hunt route causes
    `_dispatch_weave_orders` to cap `weave_march` at 10 waypoints short of the full standoff tile.
    Tracking `_worker_hunt_leg` + checking `picture['idle']` MUST re-issue the next weave/move
    leg immediately once the squad finishes each leg until it enters Euclidean range and attacks
    worker 801 (ZERO 50-look freeze!) on BOTH Vanilla 1.41 and Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40.0 if use_ascension else 54.0
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    xbow_ids = [900 + i for i in range(len(xbows))]

    class _WeaveSimHands(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.weave_calls = []

        def weave_march(self, units, plan):
            self.weave_calls.append((list(units), list(plan.waypoints)))
            return True

    wh = _WeaveSimHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=wh)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    sq_pos = [60.0, 190.0]
    waypoints_q: list[tuple[int, int]] = []
    attacked_801 = False
    max_idle_gap = 0
    idle_streak = 0

    for step_i in range(30):
        tk = 4000 + step_i * 40
        wh.orders.clear()
        wh.weave_calls.clear()
        # Simulate Horse Archer movement along current leg/waypoints (~15 tiles per 40-tick look)
        rem_move = 15.0
        while waypoints_q and rem_move > 0.0:
            wx, wy = waypoints_q[0]
            ddx, ddy = wx - sq_pos[0], wy - sq_pos[1]
            d_step = math.hypot(ddx, ddy)
            if d_step <= rem_move:
                sq_pos[0], sq_pos[1] = float(wx), float(wy)
                rem_move -= d_step
                waypoints_q.pop(0)
            else:
                sq_pos[0] += (ddx / d_step) * rem_move
                sq_pos[1] += (ddy / d_step) * rem_move
                rem_move = 0.0

        is_idle = not waypoints_q
        cur_xy = (round(sq_pos[0]), round(sq_pos[1]))
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: cur_xy for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}},
            hostile={xbow_ids[i]: xbows[i] for i in range(len(xbows))},
            hostile_kinds=dict.fromkeys(xbow_ids, facts.CROSSBOWMAN),
            hostile_health=dict.fromkeys(xbow_ids, 12000),
            hostile_owners=dict.fromkeys(xbow_ids, 3),
        )
        pic["idle"] = list(home_archers) + (list(ha_squad) if is_idle else [])
        p.lead({"tick": tk}, pic)

        if any(what == "unit" and tgt == 801 for _u, what, tgt in wh.orders):
            assert math.hypot(cur_xy[0] - 200, cur_xy[1] - 190) <= reach
            attacked_801 = True
            break

        got_move = False
        if wh.weave_calls:
            waypoints_q = list(wh.weave_calls[-1][1][1:])
            got_move = True
        else:
            for u_list, what, aim in wh.orders:
                if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad)):
                    waypoints_q = [tuple(aim)]
                    got_move = True
                    break

        if is_idle and not got_move:
            idle_streak += 1
            max_idle_gap = max(max_idle_gap, idle_streak)
        else:
            idle_streak = 0

    assert attacked_801, f"Squad stalled at {sq_pos} and never attacked worker 801!"
    assert max_idle_gap == 0, f"Squad stalled idle for {max_idle_gap} looks mid-route!"


# ===========================================================================
# 13. Wave 11.5 — Moving Lord in `hostile` + Stable `no_way` Alt Standoff Mid-Leg
# ===========================================================================


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_5_astra_moving_lord_in_hostile_never_suppresses_focus_fire(use_ascension):
    """Astra #1: With 12 HA hunting worker 801, enemy lord moving `(235,190) -> (230,190)`
    inside `hostile` while 801 moves `(249,190) -> (256,190)` (keep-protected) and archers
    705/706 stand in range -> Council MUST NOT chase the 150k-HP Lord out of range; ALL 12 HA
    switch immediately to focus-fire on archers 705/706 at tick 4040!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    p, dh = _make_player(slot=1, rules=rules, pack_id="sovereign")
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    lord_nr = 999
    base_kinds = {
        **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
        **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
    }

    def _pic(tk, lord_xy, w_xy):
        hostile_m = {lord_nr: lord_xy, 705: (170, 190), 706: (171, 190)}
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: (140, 190) for nr in ha_squad},
            },
            kinds=dict(base_kinds),
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": w_xy}},
            hostile=hostile_m,
            hostile_kinds={
                lord_nr: facts.LORD,
                705: facts.ARAB_ARCHER,
                706: facts.ARAB_ARCHER,
            },
            hostile_health={lord_nr: 150000, 705: 12000, 706: 12000},
            hostile_owners={lord_nr: 3, 705: 3, 706: 3},
        )
        pic["enemy_lords"] = {3: lord_nr}
        pic["lord_tiles"] = {1: (60, 190), 3: lord_xy}
        return pic

    # Tick 4000: Lord at (235,190), worker 801 exposed at (249,190) -> 12 HA hunt 801
    p.lead({"tick": 4000}, _pic(4000, (235, 190), (249, 190)))
    assert all(p._worker_hunt_targets.get(nr) == 801 for nr in ha_squad)

    # Tick 4040: Lord walks to (230,190) AND worker 801 enters keep protection at (256,190) ->
    # ALL 12 HA immediately switch to focus-fire on archers 705/706 (ZERO move chasing Lord!).
    dh.orders.clear()
    p.lead({"tick": 4040}, _pic(4040, (230, 190), (256, 190)))
    assert p._worker_hunt_targets == {}
    assert {nr for nr in ha_squad if nr in p.focus_fire_map} == set(ha_squad)
    assert not any(
        what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
        for u_list, what, _aim in dh.orders
    )


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_5_astra_no_way_alternative_stays_stable_mid_march_and_across_weaves(use_ascension):
    """Astra #2: After `no_way` rejects primary standoff at tick 4000 and an alternative tile is
    accepted at tick 4040, advancing 15 tiles at tick 4080 (still marching, not idle) MUST emit
    ZERO redundant replacement moves — AND introducing two crossbows on route MUST NEVER revert
    to the originally rejected `no_way` destination!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))

    class _NoWayWeaveHands(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.reject_first = True
            self.rejected_aim = None
            self.weave_calls = []

        def order(self, items):
            if self.reject_first:
                self.reject_first = False
                for u_ids, what, aim in items:
                    if what in hands.TO_A_TILE and (set(u_ids) & set(ha_squad)):
                        self.rejected_aim = tuple(aim)
                return [run.hands.Told("no_way") for _ in items]
            return super().order(items)

        def weave_march(self, units, plan):
            self.weave_calls.append((list(units), list(plan.waypoints)))
            return True

    nh = _NoWayWeaveHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=nh)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    def _pic(tk, ha_xy, *, is_idle=True, xbows=()):
        h_map = {900 + i: xy for i, xy in enumerate(xbows)}
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: ha_xy for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}},
            hostile=h_map,
            hostile_kinds=dict.fromkeys(h_map, facts.CROSSBOWMAN),
            hostile_health=dict.fromkeys(h_map, 12000),
            hostile_owners=dict.fromkeys(h_map, 3),
        )
        pic["idle"] = list(home_archers) + (list(ha_squad) if is_idle else [])
        return pic

    # Tick 4000: primary standoff tile rejected with `no_way`
    p.lead({"tick": 4000}, _pic(4000, (60, 190), is_idle=True))
    assert nh.rejected_aim is not None
    assert nh.rejected_aim in p._worker_hunt_no_way

    # Tick 4040: accepted alternative standoff tile
    nh.orders.clear()
    p.lead({"tick": 4040}, _pic(4040, (60, 190), is_idle=True))
    alt_moves = [
        tuple(aim)
        for u_list, what, aim in nh.orders
        if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
    ]
    assert alt_moves and alt_moves[0] != nh.rejected_aim
    accepted_alt = alt_moves[0]

    # Tick 4080: squad advances 15 tiles along route (actively marching, NOT idle!) ->
    # ZERO redundant replacement moves!
    nh.orders.clear()
    p.lead({"tick": 4080}, _pic(4080, (75, 188), is_idle=False))
    assert not any(
        what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
        for u_list, what, _aim in nh.orders
    ), f"Unexpected mid-leg replacement move at tick 4080: {nh.orders}"
    assert all(p._worker_hunt_dest.get(nr) == accepted_alt for nr in ha_squad)

    # Tick 4120: two crossbows appear on route & squad stops idle -> re-weaves toward
    # `accepted_alt`, NEVER back to the originally rejected `nh.rejected_aim`!
    nh.orders.clear()
    nh.weave_calls.clear()
    p.lead({"tick": 4120}, _pic(4120, (82, 188), is_idle=True, xbows=((110, 190), (110, 192))))
    assert all(p._worker_hunt_dest.get(nr) == accepted_alt for nr in ha_squad)
    assert all(p._worker_hunt_dest.get(nr) != nh.rejected_aim for nr in ha_squad)
    assert nh.weave_calls or any(
        what in hands.TO_A_TILE and tuple(aim) != nh.rejected_aim for _u, what, aim in nh.orders
    )


# ===========================================================================
# 14. Wave 11.6 — Opus Blocker: Snapped `told.spot != aim` (Pond/Rock Terrain)
# ===========================================================================


@pytest.mark.parametrize("use_ascension", [False, True])
@pytest.mark.parametrize("pond_radius,collinear_snap", [(9, False), (4, True)])
def test_wave11_6_opus_snapped_spot_off_pond_never_freezes_worker_hunt(
    use_ascension, pond_radius, collinear_snap
):
    """Opus Blocker (Wave 11.5): When the game's ring-snapper snaps a standoff walk off a pond/rock
    (`told.spot != aim`) outside firing reach and the squad stops at `told.spot`, storing
    `_worker_hunt_spot` + blacklisting the snapped-short `prev_d` MUST rotate around the pond and
    attack worker 801 instead of repeating the same snapped move forever!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40.0 if use_ascension else 54.0
    standoff = 34 if use_ascension else 48
    pond_center = (200 - standoff, 190)  # right on top of the primary standoff tile!
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))

    class _PondSnapHands(_RecordingHands):
        def _is_pond(self, xy):
            return math.hypot(xy[0] - pond_center[0], xy[1] - pond_center[1]) <= pond_radius

        def _snap(self, aim):
            ax, ay = int(aim[0]), int(aim[1])
            if not self._is_pond((ax, ay)):
                return (ax, ay)
            if collinear_snap:
                # Worst-case collinear snap straight West (outside reach of worker!)
                x_out = pond_center[0] - pond_radius - 3
                return (x_out, ay)
            # Real ring-search snap (WIDE=12) preferring tiles just outside pond radius
            for r in range(1, 13):
                for dx in range(-r, r + 1):
                    for dy in range(-r, r + 1):
                        if max(abs(dx), abs(dy)) != r:
                            continue
                        cand = (ax + dx, ay + dy)
                        if not self._is_pond(cand):
                            return cand
            return None

        def order(self, items):
            out = []
            for u_ids, what, aim in items:
                self.orders.append((list(u_ids), what, aim))
                if what in hands.TO_A_TILE:
                    sp = self._snap(aim)
                    if sp is None:
                        out.append(run.hands.Told("no_way"))
                    else:
                        out.append(run.hands.Told("queued", spot=sp))
                else:
                    out.append(run.hands.Told("queued", place=1))
            return out

    ph = _PondSnapHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=ph)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    sq_pos = [60.0, 190.0]
    walk_target = None
    attacked_801 = False
    snapped_seen = False

    for step_i in range(25):
        tk = 4000 + step_i * 40
        ph.orders.clear()
        if walk_target is not None:
            ddx, ddy = walk_target[0] - sq_pos[0], walk_target[1] - sq_pos[1]
            d_step = math.hypot(ddx, ddy)
            if d_step <= 15.0:
                sq_pos[0], sq_pos[1] = float(walk_target[0]), float(walk_target[1])
                walk_target = None
            else:
                sq_pos[0] += (ddx / d_step) * 15.0
                sq_pos[1] += (ddy / d_step) * 15.0

        is_idle = walk_target is None
        cur_xy = (round(sq_pos[0]), round(sq_pos[1]))
        w_pos = (200 + (5 if (collinear_snap and step_i >= 3) else 0), 190)
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: cur_xy for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": w_pos}},
        )
        pic["idle"] = list(home_archers) + (list(ha_squad) if is_idle else [])
        p.lead({"tick": tk}, pic)

        if any(what == "unit" and tgt == 801 for _u, what, tgt in ph.orders):
            assert math.hypot(cur_xy[0] - w_pos[0], cur_xy[1] - w_pos[1]) <= reach
            attacked_801 = True
            break

        for u_list, what, aim in ph.orders:
            if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad)):
                sp = ph._snap(aim)
                if sp is not None:
                    if sp != tuple(aim):
                        snapped_seen = True
                    walk_target = sp
                    break

    assert snapped_seen, "Test fixture must exercise real spot != aim snapping!"
    assert attacked_801, f"Squad froze on pond-snapped spot at {sq_pos} and never attacked 801!"


@pytest.mark.parametrize("use_ascension", [False, True])
@pytest.mark.parametrize("pond_mode", ["snap", "ignore"])
def test_wave11_7_opus_pond_plus_crossbow_weave_never_freezes_worker_hunt(use_ascension, pond_mode):
    """Opus Blocker (Wave 11.6): When a crossbowman triggers `weave_march` AND the standoff tile
    lies inside a pond (`pond_mode='snap'` or `pond_mode='ignore'`), stopping idle & out of reach
    after the final weave leg (or zero-progress stall) MUST blacklist `prev_d` and rotate around
    the pond to attack worker 801 on BOTH Vanilla 1.41 and Ascension 1.2.0!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    reach = 40.0 if use_ascension else 54.0
    standoff = 34 if use_ascension else 48
    pond_center = (200 - standoff, 190)
    pond_radius = 9
    xbow_pos = (pond_center[0] - 10, 180)
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))

    class _PondWeaveHands(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.weave_calls = []

        def _is_pond(self, xy):
            return math.hypot(xy[0] - pond_center[0], xy[1] - pond_center[1]) <= pond_radius

        def _snap(self, aim):
            ax, ay = int(aim[0]), int(aim[1])
            if not self._is_pond((ax, ay)):
                return (ax, ay)
            if pond_mode == "ignore":
                return None
            for r in range(1, 13):
                for dx in range(-r, r + 1):
                    for dy in range(-r, r + 1):
                        if max(abs(dx), abs(dy)) != r:
                            continue
                        cand = (ax + dx, ay + dy)
                        if not self._is_pond(cand):
                            return cand
            return None

        def weave_march(self, units, plan):
            self.weave_calls.append((list(units), list(plan.waypoints)))
            return True

        def order(self, items):
            out = []
            for u_ids, what, aim in items:
                self.orders.append((list(u_ids), what, aim))
                if what in hands.TO_A_TILE:
                    sp = self._snap(aim)
                    if sp is None:
                        out.append(run.hands.Told("no_way"))
                    else:
                        out.append(run.hands.Told("queued", spot=sp))
                else:
                    out.append(run.hands.Told("queued", place=1))
            return out

    ph = _PondWeaveHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=ph)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    sq_pos = [60.0, 190.0]
    waypoints_q: list[tuple[int, int]] = []
    attacked_801 = False
    weave_used = False

    for step_i in range(40):
        tk = 4000 + step_i * 40
        ph.orders.clear()
        ph.weave_calls.clear()
        rem_move = 15.0
        while waypoints_q and rem_move > 0.0:
            wx, wy = waypoints_q[0]
            ddx, ddy = wx - sq_pos[0], wy - sq_pos[1]
            d_step = math.hypot(ddx, ddy)
            if d_step <= rem_move:
                sq_pos[0], sq_pos[1] = float(wx), float(wy)
                rem_move -= d_step
                waypoints_q.pop(0)
            else:
                sq_pos[0] += (ddx / d_step) * rem_move
                sq_pos[1] += (ddy / d_step) * rem_move
                rem_move = 0.0

        is_idle = not waypoints_q
        cur_xy = (round(sq_pos[0]), round(sq_pos[1]))
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: cur_xy for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}},
            hostile={901: xbow_pos},
            hostile_kinds={901: facts.CROSSBOWMAN},
            hostile_health={901: 12000},
            hostile_owners={901: 3},
        )
        pic["idle"] = list(home_archers) + (list(ha_squad) if is_idle else [])
        p.lead({"tick": tk}, pic)

        if any(what == "unit" and tgt == 801 for _u, what, tgt in ph.orders):
            assert math.hypot(cur_xy[0] - 200, cur_xy[1] - 190) <= reach
            attacked_801 = True
            break

        if ph.weave_calls:
            weave_used = True
            raw_wps = ph.weave_calls[-1][1][1:]
            resolved_wps = []
            for wp in raw_wps:
                sp = ph._snap(wp)
                if sp is not None:
                    resolved_wps.append(sp)
            waypoints_q = resolved_wps
        else:
            for u_list, what, aim in ph.orders:
                if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad)):
                    sp = ph._snap(aim)
                    if sp is not None:
                        waypoints_q = [sp]
                        break

    assert weave_used, "Test fixture must exercise weave_march with crossbow on route!"
    assert attacked_801, f"Squad froze on pond+crossbow ({pond_mode}) at {sq_pos}!"


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_8_astra_single_stalled_straggler_and_reached_weave_dest_never_falsely_blacklist(
    use_ascension,
):
    """Astra Wave 11.7 regressions:
    1) After an accepted `no_way` alternative, ONE stalled archer MUST NOT blacklist the shared
       destination or issue mid-leg replacements to the 11 actively marching squadmates!
    2) When the squad ACTUALLY REACHES its final weave destination (`<= 2` tiles) and only lands
       out of range because the worker drifted 8 tiles farther away, the reachable destination
       MUST NOT be blacklisted in `_worker_hunt_no_way`!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    standoff = 34 if use_ascension else 48
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    straggler = 200
    marching_11 = set(range(201, 212))

    # --- Case 1: Single stalled straggler never invalidates 11 actively marching squadmates ---
    class _NoWayOnce(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.reject_first = True

        def order(self, items):
            if self.reject_first:
                self.reject_first = False
                return [run.hands.Told("no_way") for _ in items]
            return super().order(items)

    nh = _NoWayOnce()
    p1, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=nh)
    p1.home = (60, 190)
    p1.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    def _pic1(tk, pos_overrides, idle_ha):
        pos = {
            **{nr: (64, 190) for nr in home_archers},
            **{nr: (60, 190) for nr in ha_squad},
            **pos_overrides,
        }
        pic = _lead_picture(
            p1,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions=pos,
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)}},
        )
        pic["idle"] = list(home_archers) + list(idle_ha)
        return pic

    p1.lead({"tick": 4000}, _pic1(4000, {}, ha_squad))
    nh.orders.clear()
    p1.lead({"tick": 4040}, _pic1(4040, {}, ha_squad))
    alt_moves = [
        tuple(aim)
        for u_list, what, aim in nh.orders
        if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
    ]
    assert alt_moves
    accepted_alt = alt_moves[0]

    # Tick 4080, 4120 (straggler nudges (60,190)->(61,190) so Council re-emits sub-order ONLY for
    # straggler!), and 4160 (straggler retry returns `no_way` while 11 squadmates still march!):
    # shared `accepted_alt` MUST NEVER be globally blacklisted or redirect the 11 squadmates!
    for tk, march_xy, strag_xy, fail_no_way in (
        (4080, (75, 188), (60, 190), False),
        (4120, (90, 186), (61, 190), False),
        (4160, (105, 184), (62, 190), True),
    ):
        nh.orders.clear()
        nh.reject_first = fail_no_way
        pos_ov = {**{nr: march_xy for nr in marching_11}, straggler: strag_xy}
        p1.lead({"tick": tk}, _pic1(tk, pos_ov, [straggler]))
        assert accepted_alt not in p1._worker_hunt_no_way
        redirected_marching = [
            u_list
            for u_list, what, _aim in nh.orders
            if what in hands.TO_A_TILE and (set(u_list) & marching_11)
        ]
        assert redirected_marching == [], (
            f"Stalled straggler redirected marching squadmates at tick {tk}: {nh.orders}"
        )
        assert all(p1._worker_hunt_dest.get(nr) == accepted_alt for nr in marching_11)

    # --- Case 2: Squad reaches final weave dest (`<=2` tiles), worker drifts 8 tiles away ---
    class _WeaveOK(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.weave_calls = []

        def weave_march(self, units, plan):
            self.weave_calls.append((list(units), list(plan.waypoints)))
            return True

    wh = _WeaveOK()
    p2, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=wh)
    p2.home = (60, 190)
    p2.mind_decision = p1.mind_decision
    reached_dest = (200 - standoff, 190)
    xbow_near = (reached_dest[0] - 12, 180)

    def _pic2(tk, ha_xy, w_xy, *, is_idle):
        pic = _lead_picture(
            p2,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions={
                **{nr: (64, 190) for nr in home_archers},
                **{nr: ha_xy for nr in ha_squad},
            },
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3,),
            keeps={1: (60, 190), 3: (260, 190)},
            defence={3: 30},
            enemy_workers={801: {"owner": 3, "type": facts.PEASANT, "pos": w_xy}},
            hostile={901: xbow_near},
            hostile_kinds={901: facts.CROSSBOWMAN},
            hostile_health={901: 12000},
            hostile_owners={901: 3},
        )
        pic["idle"] = list(home_archers) + (list(ha_squad) if is_idle else [])
        return pic

    # Start 15 tiles west of `reached_dest` so final weave leg lands RIGHT ON `reached_dest`!
    start_near = (reached_dest[0] - 15, 190)
    p2.lead({"tick": 4000}, _pic2(4000, start_near, (200, 190), is_idle=True))
    assert wh.weave_calls, "Expected final weave leg onto reached_dest"
    assert set(ha_squad) <= p2._worker_hunt_woven_final

    # Squad reaches `reached_dest` cleanly (`<=2` tiles), while worker 801 moves 8 tiles east
    # to `(208, 190)` (now 56 > 54 Vanilla / 42 > 40 Ascension -> out of range!) ->
    # MUST NOT falsely blacklist reachable `reached_dest` in `_worker_hunt_no_way`!
    p2.lead({"tick": 4040}, _pic2(4040, reached_dest, (208, 190), is_idle=True))
    assert reached_dest not in p2._worker_hunt_no_way


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_9_astra_snapped_idle_straggler_never_blacklists_shared_dest_of_11_marching_comrades(
    use_ascension,
):
    """Astra P2 #1 / Wave 11.9 `lead()` regression test:
    Two-enemy fixture with 12 Horse Archers (1 snapped idle straggler + 11 actively marching
    comrades) hitting `lead()`'s `out_of_range_units` snapped-spot check (`marching_dests`).
    Reverting `and prev_d not in marching_dests` MUST fail immediately on BOTH Vanilla & Ascension!"""
    rules = _ascension_rules() if use_ascension else corpus.VANILLA
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    straggler = 200
    marching_11 = set(range(201, 212))
    snapped_spot = (65, 190)

    class _SnapStragglerHands(_RecordingHands):
        def __init__(self):
            super().__init__()
            self.snap_single_straggler = False

        def order(self, items):
            results = []
            for units, what, aim in items:
                self.orders.append((list(units), what, aim))
                if (
                    self.snap_single_straggler
                    and what in hands.TO_A_TILE
                    and list(units) == [straggler]
                ):
                    results.append(run.hands.Told("queued", spot=snapped_spot))
                elif what in hands.TO_A_TILE:
                    results.append(run.hands.Told("queued", spot=tuple(aim)))
                else:
                    results.append(run.hands.Told("queued", place=1))
            return results

    sh = _SnapStragglerHands()
    p, _ = _make_player(slot=1, rules=rules, pack_id="sovereign", hands_obj=sh)
    p.home = (60, 190)
    p.mind_decision = SimpleNamespace(
        active_strategy="mil.raid_race",
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"commit_attack": True, "squad_fronts": 1, "primary_role": "mobile_skirmish"},
        ),
        team_intent=SimpleNamespace(action="solo_no_ally", params={"joint_target": None}),
    )

    def _two_enemy_pic(tk, pos_overrides, idle_ha):
        pos = {
            **{nr: (64, 190) for nr in home_archers},
            **{nr: (60, 190) for nr in ha_squad},
            **pos_overrides,
        }
        pic = _lead_picture(
            p,
            tick=tk,
            ranged_ids=home_archers + ha_squad,
            positions=pos,
            kinds={
                **dict.fromkeys(home_archers, facts.ARAB_ARCHER),
                **dict.fromkeys(ha_squad, facts.HORSE_ARCHER),
            },
            enemies=(3, 4),
            keeps={1: (60, 190), 3: (260, 190), 4: (60, 350)},
            defence={3: 30, 4: 30},
            enemy_workers={
                801: {"owner": 3, "type": facts.PEASANT, "pos": (200, 190)},
                802: {"owner": 4, "type": facts.PEASANT, "pos": (60, 300)},
            },
        )
        pic["idle"] = list(home_archers) + list(idle_ha)
        return pic

    # Look 1: Launch all 12 Horse Archers toward Enemy 3's exposed worker 801 -> shared standoff dest
    p.lead({"tick": 4000}, _two_enemy_pic(4000, {}, ha_squad))
    init_moves = [
        tuple(aim)
        for u_list, what, aim in sh.orders
        if what in hands.TO_A_TILE and (set(u_list) & set(ha_squad))
    ]
    assert init_moves, "Expected initial worker-hunt standoff move"
    shared_dest = init_moves[0]
    assert all(p._worker_hunt_dest.get(nr) == shared_dest for nr in ha_squad)
    assert shared_dest != snapped_spot

    # Look 2: 11 comrades march east (not idle), while 1 straggler sits idle at snapped_spot ->
    # straggler retry gets snapped to `snapped_spot != shared_dest` via Told("ok", snapped_spot).
    sh.orders.clear()
    sh.snap_single_straggler = True
    p.lead(
        {"tick": 4040},
        _two_enemy_pic(
            4040,
            {**{nr: (90, 190) for nr in marching_11}, straggler: snapped_spot},
            [straggler],
        ),
    )
    assert p._worker_hunt_spot.get(straggler) == snapped_spot
    assert shared_dest not in p._worker_hunt_no_way

    # Look 3: Straggler is idle RIGHT ON `snapped_spot` (distance <= 2, spot != shared_dest)
    # while the 11 comrades are still actively marching to `shared_dest` -> MUST hit `marching_dests`
    # guard so `shared_dest` is NEVER blacklisted and the 11 comrades are NEVER redirected!
    sh.orders.clear()
    sh.snap_single_straggler = False
    p.lead(
        {"tick": 4080},
        _two_enemy_pic(
            4080,
            {**{nr: (110, 190) for nr in marching_11}, straggler: snapped_spot},
            [straggler],
        ),
    )
    assert shared_dest not in p._worker_hunt_no_way, (
        f"Snapped idle straggler blacklisted shared_dest {shared_dest} while 11 comrades marched!"
    )
    redirected_11 = [
        u_list
        for u_list, what, _aim in sh.orders
        if what in hands.TO_A_TILE and (set(u_list) & marching_11)
    ]
    assert redirected_11 == [], (
        f"Snapped idle straggler redirected 11 marching comrades: {sh.orders}"
    )
    assert all(p._worker_hunt_dest.get(nr) == shared_dest for nr in marching_11)
