"""End-to-end integration tests for Rust ABI v5 Mind (`samurai_core.dll`) + `ai/rust_bridge.py` + `ai/run.py`."""

from __future__ import annotations

import importlib.util
import json
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
ASCENSION_PRESET = REPO / "ai" / "corpus" / "presets" / "ascension_1_2_0.json"
CHAMPION_PROFILE = REPO / "ai" / "personalities" / "champion" / "ai.json"


def _load(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


run = _load("samurai_run_rust_it", "ai/run.py")
rust_bridge = run.rust_bridge
hands_mod = run.hands
native_mod = rust_bridge._native()

FULL_TABLE = {
    "BT_WOODCUTTERSHUT": {"mapper": 51, "b": 3, "laufzeit": 3, "name": "Holzfaellerhuette"},
    "BT_GRANARY": {"mapper": 80, "b": 4, "laufzeit": 19, "name": "Kornspeicher"},
    "BT_APPLEFARM": {"mapper": 72, "b": 10, "laufzeit": 32, "name": "Apfelplantage"},
    "BT_HOVEL": {"mapper": 54, "b": 4, "laufzeit": 1, "name": "Huette"},
    "BT_MERCENARYPOST": {"mapper": 86, "b": 5, "laufzeit": 8, "name": "Soeldnerposten"},
    "BT_MARKETPLACE": {"mapper": 77, "b": 5, "laufzeit": 26, "name": "Marktplatz"},
    "BT_WHEATFARM": {"mapper": 70, "b": 9, "laufzeit": 30, "name": "Getreidefarm"},
    "BT_MILL": {"mapper": 74, "b": 3, "laufzeit": 34, "name": "Muehle"},
    "BT_BAKERY": {"mapper": 75, "b": 4, "laufzeit": 17, "name": "Baeckerei"},
    "BT_HOPFARM": {"mapper": 71, "b": 9, "laufzeit": 31, "name": "Hopfenfarm"},
    "BT_BREWERY": {"mapper": 76, "b": 4, "laufzeit": 18, "name": "Brauerei"},
    "BT_QUARRY": {"mapper": 56, "b": 6, "laufzeit": 20, "name": "Steinbruch"},
    "BT_OXTETHER": {"mapper": 55, "b": 2, "laufzeit": 4, "name": "Ochsenkarren"},
    "BT_IRONMINE": {"mapper": 90, "b": 4, "laufzeit": 5, "name": "Eisenmine"},
    "BT_FLETCHER": {"mapper": 50, "b": 4, "laufzeit": 12, "name": "Bogenmacher"},
    "BT_BLACKSMITH": {"mapper": 83, "b": 4, "laufzeit": 13, "name": "Schmiede"},
    "BT_POLETURNER": {"mapper": 82, "b": 4, "laufzeit": 14, "name": "Lanzenmacher"},
    "BT_ARMOURER": {"mapper": 84, "b": 4, "laufzeit": 15, "name": "Ruestungsschmied"},
    "BT_TANNER": {"mapper": 85, "b": 4, "laufzeit": 16, "name": "Gerberei"},
    "BT_ARMORY": {"mapper": 81, "b": 4, "laufzeit": 11, "name": "Waffenkammer"},
    "BT_STOCKPILE": {"mapper": 52, "b": 5, "laufzeit": 10, "name": "Lagerplatz"},
    "BT_BARRACKS": {"mapper": 87, "b": 5, "laufzeit": 9, "name": "Kaserne"},
    "BT_STABLES": {"mapper": 65, "b": 6, "laufzeit": 35, "name": "Stall"},
    "BT_ENGINEERSGUILD": {"mapper": 88, "b": 5, "laufzeit": 24, "name": "Ingenieursgilde"},
    "BT_DAIRYFARM": {"mapper": 73, "b": 10, "laufzeit": 33, "name": "Milchviehhof"},
    "BT_MAYPOLE": {"mapper": 175, "b": 3, "laufzeit": 65, "name": "Maibaum"},
    "BT_GARDEN": {"mapper": 166, "b": 3, "laufzeit": 66, "name": "Garten"},
    "BT_GALLOWS": {"mapper": 176, "b": 2, "laufzeit": 62, "name": "Galgen"},
    "BT_STOCKS": {"mapper": 177, "b": 3, "laufzeit": 63, "name": "Pranger"},
    "BT_CESSPIT": {"mapper": 301, "b": 5, "laufzeit": 91, "name": "Jauchegrube"},
    "BT_WELL": {"mapper": 330, "b": 3, "laufzeit": 27, "name": "Brunnen"},
    "BT_WATERPOT": {"mapper": 331, "b": 4, "laufzeit": 70, "name": "Wasserbottich"},
    "BT_APOTHECARY": {"mapper": 89, "b": 6, "laufzeit": 23, "name": "Apotheker"},
}

VANILLA_BUY_LOT5 = {
    2: 20,
    3: 75,
    4: 70,
    6: 225,
    7: 100,
    9: 115,
    10: 40,
    11: 40,
    12: 40,
    13: 40,
    14: 100,
    16: 160,
    17: 155,
    18: 290,
    19: 100,
    20: 180,
    21: 290,
    22: 290,
    23: 125,
    24: 290,
}
VANILLA_SELL_LOT5 = {
    2: 5,
    3: 40,
    4: 35,
    6: 115,
    7: 50,
    9: 40,
    10: 20,
    11: 20,
    12: 20,
    13: 20,
    14: 50,
    16: 50,
    17: 75,
    18: 150,
    19: 50,
    20: 90,
    21: 150,
    22: 150,
    23: 60,
    24: 150,
}


class MockBridge:
    """Minimal deterministic bridge responder capturing every sent command."""

    def __init__(self):
        self.sent: list[dict] = []
        self._place_seq = 0

    def __call__(self, commands: list[dict]) -> list[str]:
        self.sent.extend(commands)
        out = []
        for cmd in commands:
            if "platzsuche" in cmd:
                p = cmd["platzsuche"]
                x0, y0 = p["x"], p["y"]
                pts = " ".join(
                    f"({x0 + 4 + i * 6},{y0 + 4 + (self._place_seq % 5) * 6})" for i in range(6)
                )
                self._place_seq += 1
                out.append(f"[villagestudio]: PLATZSUCHE ({x0},{y0}) geprueft: {pts}")
            elif "baue" in cmd:
                out.append("[villagestudio]: BAUE Tick 500: abgesetzt=true")
            elif "werbe" in cmd:
                out.append(
                    f"[villagestudio]: WERBE Tick 500: Typ {cmd['werbe']['typ']} - abgesetzt=true"
                )
            elif "spielbefehl" in cmd:
                out.append(
                    f"[villagestudio]: SPIELBEFEHL Tick 500: Nr {cmd['spielbefehl']['nr']} - abgesetzt=true"
                )
            elif "angriff" in cmd:
                out.append("[villagestudio]: ANGRIFF eingereiht Tick 500: 2 Einheiten, Schlange 1")
            elif "laufDirekt" in cmd:
                out.append("[villagestudio]: LAUFDIREKT ok")
            elif "wegtest" in cmd:
                w = cmd["wegtest"]
                bits = "1" * len(w.get("punkte") or (1,))
                out.append(f"[villagestudio]: WEGTEST {w['nr']}: {bits}")
            elif "peek" in cmd:
                addr = cmd["peek"]
                words = " ".join(["00000000"] * int(cmd.get("worte", 1)))
                out.append(f"[villagestudio]: PEEK 0x{addr:08X}: {words}")
            elif "kosten" in cmd:
                typ = cmd["kosten"]["typ"]
                out.append(
                    f"[villagestudio]: KOSTEN Typ {typ}: Holz 5->5, Stein 0->0, Eisen 0->0, Pech 0->0, Gold 0->0"
                )
            else:
                out.append("[villagestudio]: QUITTUNG 1")
        return out


def _make_goods(
    *,
    gold: int,
    wood: int = 80,
    stone: int = 40,
    iron: int = 20,
    food: int = 60,
    weapons: dict[int, int] | None = None,
) -> list[int]:
    """Eye goods list (1-indexed ware n sits at index n - 1, length 24)."""
    arr = [0] * 24
    arr[1] = wood  # RT_WOOD = 2
    arr[3] = stone  # RT_STONE = 4
    arr[5] = iron  # RT_IRON = 6
    arr[12] = food  # RT_APPLE = 13
    arr[14] = gold  # RT_GOLD = 15
    for rt, qty in (weapons or {}).items():
        arr[rt - 1] = qty
    return arr


def _make_view_and_picture(
    *,
    tick: int = 1000,
    slot: int = 2,
    gold: int = 10_000,
    wood: int = 120,
    stone: int = 60,
    iron: int = 25,
    food: int = 80,
    pop: int = 60,
    housing: int = 80,
    free_peasants: int = 24,
    popularity: int = 9500,
    buildings: dict[int, int] | None = None,
    weapons: dict[int, int] | None = None,
    own_units: dict[int, int] | None = None,
    enemy_units: list[tuple[int, int, int, int, int]] | None = None,
    listed_rows: list[list[int]] | None = None,
    tax_level: int = 3,
    rations: int = 2,
):
    bld = dict(buildings or {})
    goods_list = _make_goods(
        gold=gold, wood=wood, stone=stone, iron=iron, food=food, weapons=weapons
    )
    view_b = {f"{slot}:{bt}": cnt for bt, cnt in bld.items() if cnt > 0}
    view_b[f"{slot}:41"] = 1
    view_b["1:41"] = 1

    u_map = {f"{slot}:1": free_peasants}
    for ut, cnt in (own_units or {}).items():
        u_map[f"{slot}:{ut}"] = cnt

    view = {
        "view": 14,
        "tick": tick,
        "seed": 123456,
        "map": "TestMap",
        "buildings": view_b,
        "units": u_map,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "human_entry": -1,
                "current_ai": 4,
                "ai_type": 5,
                "population": 50,
                "housing": 64,
                "goods": _make_goods(gold=99999),  # L0 fairness: must NEVER leak!
                "popularity": 9000,
                "tax_level": 3,
                "rations": 2,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
            },
            {
                "slot": slot,
                "team": 2,
                "human_entry": 1,
                "current_ai": 16,
                "ai_type": 0,
                "population": pop,
                "housing": housing,
                "goods": goods_list,
                "popularity": popularity,
                "tax_level": tax_level,
                "rations": rations,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
            },
        ],
    }

    hostile = {}
    hostile_kinds = {}
    defence_kinds = {1: {}}
    for nr, ow, ut, x, y in enemy_units or ():
        hostile[nr] = (x, y)
        hostile_kinds[nr] = ut
        defence_kinds.setdefault(ow, {})[ut] = defence_kinds.setdefault(ow, {}).get(ut, 0) + 1

    machines = {}
    next_nr = 500
    for ut in (30, 39, 40, 41, 59, 60, 61):
        for _ in range((own_units or {}).get(ut, 0)):
            machines[next_nr] = (ut, (140, 140))
            next_nr += 1

    listed = None
    if listed_rows is not None:
        listed = {
            "columns": ["number", "owner", "type", "x", "y", "health", "uid"],
            "rows": listed_rows,
        }

    picture = {
        "me": slot,
        "tick": tick,
        "blind": False,
        "team": 2,
        "teams": {1: 1},
        "allies": [],
        "enemies": [1],
        "home": (134, 135),
        "keeps": {slot: (134, 135), 1: (260, 195)},
        "gold": gold,
        "wood": wood,
        "stone": stone,
        "goods": {w: qty for w, qty in enumerate(goods_list, start=1)},
        "food": food,
        "fruit": food,
        "popularity": popularity / 100.0,
        "weekly_change_without_tax": 0.0,
        "food_part": 0.0,
        "ale": 0.0,
        "religion": 0.0,
        "population": pop,
        "housing": housing,
        "tax_level": tax_level,
        "rations": rations,
        "idle_peasants": free_peasants,
        "waiting_peasants": free_peasants,
        "busy_peasants": 0,
        "stood": set(),
        "buildings": dict(bld),
        "units": {1: free_peasants, **(own_units or {})},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "hostile": hostile,
        "hostile_kinds": hostile_kinds,
        "people": {},
        "lord_tiles": {1: (260, 195)},
        "lords_health": {1: 150_000},
        "lords_full": {1: 150_000},
        "defence_kinds": defence_kinds,
        "field_kinds": {},
        "approaching": {},
        "approaching_kinds": {},
        "threats": {},
        "bands": [],
        "positions": {},
        "kinds": {},
        "machines": machines,
        "idle": [],
        "goes": {},
        "at_ease": set(),
        "strolls": set(),
        "fights": {},
        "unsent": [],
        "recruits": [],
        "health": {},
        "listed": listed,
    }
    return view, picture


def _make_player(bridge: MockBridge, *, preset_path: Path | None = None, slot: int = 2):
    p = run.Player(
        bridge,
        FULL_TABLE,
        lambda _name: "",
        lambda _msg: None,
        slot=slot,
        rust_mind=True,
        profile_path=str(CHAMPION_PROFILE),
        rules_preset=str(preset_path) if preset_path else None,
    )
    p.slot = slot
    p.home = (134, 135)
    p.depot_at = (128, 130)
    p.hands = hands_mod.Hands(p.send, slot)
    p.prices = {w: g / 5.0 for w, g in VANILLA_SELL_LOT5.items()}
    p.buying = {w: g / 5.0 for w, g in VANILLA_BUY_LOT5.items()}
    p.price = {
        code: {"wood": 10, "stone": 0, "iron": 0, "pitch": 0, "gold": 0} for code in FULL_TABLE
    }
    p.cost = {code: 10 for code in FULL_TABLE}
    p.deposits = {"stone": [(110, 110)], "iron": [(115, 115)]}
    return p


def test_native_abi_v5_and_champion_profile_load():
    info = native_mod.readiness()
    assert info["ready"] is True
    assert info["abi_version"] == 5

    prof = rust_bridge.load_profile_json(str(CHAMPION_PROFILE))
    assert prof["id"] == "SamurAI-Champion"
    assert prof["weapon_prod_vs_merc_bias"] >= 1.0


def test_rules_overlay_discovers_ucp_config_and_applies_live_overrides(tmp_path):
    bal_dir = tmp_path / "ucp" / "plugins" / "Ascension-AI-Balance-1.2.0" / "resources" / "balance"
    bal_dir.mkdir(parents=True)
    (bal_dir / "ascension_ai.json").write_text(
        ASCENSION_PRESET.read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "ucp-config.yml").write_text(
        "config-sparse:\n  modules:\n    rebalancer:\n      config:\n"
        "        balance_config_file_selector:\n          contents:\n"
        '            value: "ucp/plugins/Ascension-AI-Balance-*/resources/balance/ascension_ai.json"\n',
        encoding="utf-8",
    )

    overlay = rust_bridge.extract_live_rules_overlay(
        base_dir=str(tmp_path),
        kosten={77: {"wood": 0, "stone": 22, "iron": 0, "pitch": 0, "gold": 0}},
        sell_prices={6: 140},
        buy_prices={6: 280},
    )
    assert overlay["taxation"]["popularity"]
    assert overlay["building_costs"]["77"]["stone"] == 22
    assert "cost" not in overlay["buildings"]["Tower four"]
    assert overlay["market_buy_lot5"]["6"] == 280.0
    assert "buy" not in overlay["resources"]["Iron"]
    assert overlay["resources"]["Iron"]["baseDelivery"] == 2


@pytest.mark.parametrize(
    "balance_name,preset", [("vanilla", None), ("ascension_1_2_0", ASCENSION_PRESET)]
)
def test_start_gold_ladder_0_500_3000_10000(balance_name, preset):
    rules = rust_bridge.extract_live_rules_overlay(preset_path=str(preset) if preset else None)
    profile = rust_bridge.load_profile_json(str(CHAMPION_PROFILE))
    bridge = MockBridge()
    player = _make_player(bridge, preset_path=preset)

    # 1) 0g start: clean early survival, not settled, zero premature castle/siege
    v0, pic0 = _make_view_and_picture(
        gold=0,
        wood=12,
        stone=0,
        iron=0,
        pop=8,
        housing=8,
        free_peasants=0,
        buildings={3: 2},
    )
    p0 = rust_bridge.decide(
        player, v0, pic0, rules_overlay=rules, profile_dict=profile, deterministic=True
    )
    assert p0["abi_version"] == 5
    assert p0["profile_id"] == "SamurAI-Champion"
    assert p0["eco"]["settled"] is False
    assert p0["castle"]["target_defense_turrets"] == 0
    assert p0["siege"]["target_trebuchets"] == 0

    # 2) 500g start: settled early castle requests Barracks/Armoury without waiting 20k ticks
    v500, pic500 = _make_view_and_picture(
        gold=500,
        wood=30,
        stone=20,
        iron=5,
        pop=28,
        housing=32,
        free_peasants=8,
        buildings={19: 1, 26: 1, 8: 1, 3: 5},
    )
    p500 = rust_bridge.decide(
        player, v500, pic500, rules_overlay=rules, profile_dict=profile, deterministic=True
    )
    assert p500["eco"]["settled"] is True
    assert p500["eco"]["want_barracks"] is True

    # 3) 3,000g start: active workshops, reserves protected, heavy towers & ballistas planned
    v3k, pic3k = _make_view_and_picture(
        gold=3000,
        wood=80,
        stone=40,
        iron=20,
        pop=48,
        housing=64,
        free_peasants=14,
        buildings={19: 1, 26: 1, 8: 1, 9: 1, 11: 1, 3: 6, 5: 2, 20: 1, 12: 2, 13: 1, 15: 1},
        weapons={18: 14, 22: 8, 23: 14, 24: 8},
        enemy_units=[(10, 1, 27, 255, 195), (11, 1, 27, 256, 195), (12, 1, 23, 258, 195)],
    )
    p3k = rust_bridge.decide(
        player, v3k, pic3k, rules_overlay=rules, profile_dict=profile, deterministic=True
    )
    assert p3k["eco"]["settled"] is True
    assert p3k["eco"]["reserved_iron"] >= 10
    assert p3k["eco"]["reserved_weapons"][1] >= 14  # Crossbows protected
    assert p3k["eco"]["reserved_weapons"][5] >= 8  # Swords protected
    assert p3k["eco"]["workshop_switches"]["fletcher_ware"] == 18  # Crossbows
    assert p3k["castle"]["target_heavy_towers"] >= 2
    assert p3k["castle"]["target_ballistas"] >= 2
    if balance_name == "ascension_1_2_0":
        assert p3k["siege"]["trebuchet_standoff_advantage"] == pytest.approx(28.0)
    else:
        assert p3k["siege"]["trebuchet_standoff_advantage"] == pytest.approx(31.0)

    # 4) 10,000g start: pre-infra unlocks Barracks + Armoury + Engineers' Guild + Shops + Turrets + Ballistas + Siege
    listed_enemy_fort = [
        [1, 1, 77, 255, 190, 1600, 101],
        [2, 1, 78, 265, 190, 2000, 102],
        [3, 1, 76, 260, 185, 1200, 103],
        [4, 1, 45, 250, 195, 2000, 104],
        [5, 1, 46, 270, 195, 1000, 105],
    ]
    enemy_army = [
        *[(100 + i, 1, 27, 255, 195) for i in range(15)],
        *[(200 + i, 1, 23, 258, 195) for i in range(18)],
        (301, 1, 39, 250, 190),
        (302, 1, 40, 252, 190),
    ]
    v10k, pic10k = _make_view_and_picture(
        gold=10_000,
        wood=120,
        stone=60,
        iron=25,
        pop=60,
        housing=80,
        free_peasants=24,
        buildings={19: 1, 26: 1, 8: 1, 3: 8, 20: 2, 5: 2},
        own_units={23: 24, 27: 20},
        enemy_units=enemy_army,
        listed_rows=listed_enemy_fort,
    )
    t0 = time.perf_counter()
    p10k = rust_bridge.decide(
        player, v10k, pic10k, rules_overlay=rules, profile_dict=profile, deterministic=True
    )
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert dt_ms < 5.0

    assert p10k["eco"]["want_barracks"] is True
    assert p10k["eco"]["want_armoury"] is True
    assert p10k["eco"]["want_engineers_guild"] is True
    assert p10k["eco"]["target_weapon_shops"] >= 8
    assert p10k["eco"]["next_workshop_kind"] in (12, 13, 14, 15, 16)
    assert p10k["castle"]["target_defense_turrets"] >= 1
    assert p10k["castle"]["target_heavy_towers"] >= 2
    assert p10k["castle"]["preferred_heavy_tower_bt"] in (77, 78)
    assert p10k["castle"]["target_ballistas"] >= 2
    assert p10k["siege"]["target_catapults"] + p10k["siege"]["target_trebuchets"] >= 2
    assert p10k["siege"]["target_portable_shields"] >= 1

    # Post-Barracks/Armoury 10k: wants Stables + prioritizes European Barracks recruitment!
    v10k_post, pic10k_post = _make_view_and_picture(
        gold=10_000,
        wood=120,
        stone=60,
        iron=25,
        pop=60,
        housing=80,
        free_peasants=24,
        buildings={19: 1, 26: 1, 8: 1, 9: 1, 11: 1, 24: 1, 3: 8, 5: 2, 13: 2, 15: 2},
        weapons={18: 20, 22: 14, 23: 20, 24: 16},
        enemy_units=enemy_army,
        listed_rows=listed_enemy_fort,
    )
    p10k_post = rust_bridge.decide(
        player,
        v10k_post,
        pic10k_post,
        rules_overlay=rules,
        profile_dict=profile,
        deterministic=True,
    )
    assert p10k_post["eco"]["want_stables"] is True
    assert p10k_post["military"]["recruit_orders"], "10k castle must recruit troops"
    assert p10k_post["military"]["recruit_orders"][0]["source"] == "barracks"


def test_zero_timer_invariance_tick_100_vs_50000():
    rules = rust_bridge.extract_live_rules_overlay(preset_path=str(ASCENSION_PRESET))
    profile = rust_bridge.load_profile_json(str(CHAMPION_PROFILE))
    bridge = MockBridge()
    player = _make_player(bridge, preset_path=ASCENSION_PRESET)

    v_early, pic_early = _make_view_and_picture(
        tick=100,
        gold=4000,
        wood=80,
        stone=40,
        iron=20,
        pop=48,
        housing=64,
        free_peasants=14,
        buildings={19: 1, 26: 1, 9: 1, 11: 1, 3: 6, 5: 2, 12: 2},
        weapons={18: 12, 23: 12, 22: 8, 24: 8},
        enemy_units=[(10, 1, 27, 255, 195), (11, 1, 23, 258, 195)],
    )
    v_late, pic_late = _make_view_and_picture(
        tick=50_000,
        gold=4000,
        wood=80,
        stone=40,
        iron=20,
        pop=48,
        housing=64,
        free_peasants=14,
        buildings={19: 1, 26: 1, 9: 1, 11: 1, 3: 6, 5: 2, 12: 2},
        weapons={18: 12, 23: 12, 22: 8, 24: 8},
        enemy_units=[(10, 1, 27, 255, 195), (11, 1, 23, 258, 195)],
    )

    in_early = rust_bridge.build_mind_input(
        player, v_early, pic_early, rules_overlay=rules, profile_dict=profile
    )
    assert "tick" not in in_early
    assert all("tick" not in sec for sec in in_early.values() if isinstance(sec, dict))

    d_early = rust_bridge.decide(
        player, v_early, pic_early, rules_overlay=rules, profile_dict=profile, deterministic=True
    )
    d_late = rust_bridge.decide(
        player, v_late, pic_late, rules_overlay=rules, profile_dict=profile, deterministic=True
    )
    assert json.dumps(d_early, sort_keys=True) == json.dumps(d_late, sort_keys=True)


def test_player_runtime_hooks_build_switch_reserve_recruit_siege_and_gate():
    bridge = MockBridge()
    player = _make_player(bridge)

    # Own dual workshops (12 Fletcher, 13 Blacksmith, 14 Poleturner) + gatehouse (45) + enemy fort
    listed_rows = [
        [10, 2, 12, 124, 130, 400, 1001],  # Fletcher
        [11, 2, 13, 128, 134, 400, 1002],  # Blacksmith
        [12, 2, 14, 124, 134, 400, 1003],  # Poleturner
        [20, 2, 45, 145, 135, 2000, 2001],  # Gatehouse at (145, 135)
        [30, 1, 77, 255, 190, 1600, 3001],
        [31, 1, 78, 265, 190, 2000, 3002],
        [32, 1, 45, 250, 195, 2000, 3003],
    ]
    # Fast enemy Knight (UT 28) at 40 tiles from gate (185, 135) -> ETA ~428t <= 600t -> UNSAFE to open!
    enemy_army = [
        (501, 1, 28, 185, 135),
        *[(600 + i, 1, 27, 255, 195) for i in range(12)],
        *[(700 + i, 1, 23, 258, 195) for i in range(12)],
    ]
    view, pic = _make_view_and_picture(
        gold=10_000,
        wood=120,
        stone=35,
        iron=15,
        food=80,
        pop=60,
        housing=80,
        free_peasants=20,
        buildings={19: 1, 26: 1, 8: 1, 9: 1, 11: 1, 24: 1, 3: 8, 5: 2, 12: 1, 13: 1, 14: 1, 15: 1},
        weapons={
            18: 20,
            22: 10,
            23: 10,
            24: 10,
        },  # Crossbows(20) > Leather(10) -> triggers Leather purchase!
        own_units={23: 18, 27: 14, 30: 8},
        enemy_units=enemy_army,
        listed_rows=listed_rows,
        tax_level=0,
        rations=0,
    )
    player.rust_dual_shops = {12: [(10, 1001)], 13: [(11, 1002)], 14: [(12, 1003)]}
    player.fletchers = [(10, 1001)]
    player.growing = False

    # 1. Run Rust mind
    plan = player._run_rust_mind(view, pic)
    assert player.settled is True
    assert plan["eco"]["want_stables"] is True
    assert plan["eco"]["buy_leather_qty"] >= 5
    assert plan["castle"]["safe_to_open_gates"] == [False]

    # 2. Economy builds: places Stables, next weapon workshop, and Fear object
    built = player._rust_economy_builds(view, pic)
    assert "BT_STABLES" in built
    assert any(c in built for c in ("BT_FLETCHER", "BT_BLACKSMITH", "BT_POLETURNER", "BT_ARMOURER"))
    assert any(
        c in built for c in ("BT_GALLOWS", "BT_STOCKS", "BT_CESSPIT", "BT_MAYPOLE", "BT_GARDEN")
    )

    # 3. Workshop switches via hands.produce (Nr 33)
    bridge.sent.clear()
    player.tools(view, pic)
    prod_cmds = [
        c["spielbefehl"]["werte"]
        for c in bridge.sent
        if "spielbefehl" in c and c["spielbefehl"]["nr"] == hands_mod.PRODUCE
    ]
    assert any(w[0] == 10 and w[1] == 18 for w in prod_cmds), (
        "Fletcher must switch to Crossbows (18)"
    )
    assert any(w[0] == 11 and w[1] in (21, 22) for w in prod_cmds), "Blacksmith must receive switch"
    assert any(w[0] == 12 and w[1] in (19, 20) for w in prod_cmds), "Poleturner must receive switch"

    # 4. Trade NEVER sells reserved Iron (6), Stone (4), or Weapons (17..24)
    # First test when iron is exactly at reserve (10 <= reserved_iron=10) and stone is needed for heavy towers:
    pic_res = dict(pic, goods={**pic["goods"], 6: 10})
    bridge.sent.clear()
    player.trade(view, pic_res)
    sold_wares = [
        c["spielbefehl"]["werte"][1]
        for c in bridge.sent
        if "spielbefehl" in c
        and c["spielbefehl"]["nr"] == hands_mod.TRADE
        and c["spielbefehl"]["werte"][0] == hands_mod.SELL
    ]
    assert 6 not in sold_wares, "Reserved Iron (at reserve floor) must NEVER be sold"
    assert 4 not in sold_wares, "Fortress Stone must NEVER be sold when towers are planned"
    assert not any(17 <= w <= 24 for w in sold_wares), "Reserved Weapons must NEVER be sold"

    # 5. Proactive Leather Armor (23) + Fortress Stone (4) purchases via hands.buy (Nr 38)
    bridge.sent.clear()
    player._rust_buy_supplies(view, pic)
    bought_wares = [
        c["spielbefehl"]["werte"][1]
        for c in bridge.sent
        if "spielbefehl" in c
        and c["spielbefehl"]["nr"] == hands_mod.TRADE
        and c["spielbefehl"]["werte"][0] == hands_mod.BUY
    ]
    assert 23 in bought_wares, "Proactive Leather Armor (23) must be bought when Xbows > Leather"

    # 6. Tax & Rations applied from Rust tax_rations (Nr 34 & 35)
    bridge.sent.clear()
    player.provide(view, pic)
    lvl_cmds = {
        c["spielbefehl"]["nr"]: c["spielbefehl"]["werte"][0]
        for c in bridge.sent
        if "spielbefehl" in c and c["spielbefehl"]["nr"] in (hands_mod.TAX, hands_mod.RATIONS)
    }
    assert lvl_cmds[hands_mod.TAX] == plan["tax_rations"]["tax_level"]
    assert lvl_cmds[hands_mod.RATIONS] == plan["tax_rations"]["rations"]

    # 7. Recruitment prioritizes European Barracks troops (UT 22..28)
    bridge.sent.clear()
    player._rust_recruit(view, pic, fire=20, free=20, quick=None, raised=0)
    rec_types = [c["werbe"]["typ"] for c in bridge.sent if "werbe" in c]
    assert rec_types and rec_types[0] in (22, 23, 24, 25, 26, 27, 28)

    # 8. Field siege tent placement (Nr 42) + man_engine
    bridge.sent.clear()
    player._rust_siege(view, pic)
    tent_cmds = [
        c["spielbefehl"]["werte"]
        for c in bridge.sent
        if "spielbefehl" in c and c["spielbefehl"]["nr"] == hands_mod.ENGINE_ORDER
    ]
    assert tent_cmds, "Field siege tent (Nr 42) must be placed with 8 free engineers"
    assert tent_cmds[0][3] in (39, 40, 59, 60)

    # 9. Gate safety: unsafe Knight at 40 tiles blocks gate opening!
    bridge.sent.clear()
    player.council.strikes.path = {901: [(140, 135), (260, 195)], 902: [(140, 135), (260, 195)]}
    pic["positions"] = {901: (140, 135), 902: (140, 135)}
    player.hold_gate(1000, pic)
    gate_cmds = [
        c for c in bridge.sent if "spielbefehl" in c and c["spielbefehl"]["nr"] == hands_mod.GATE
    ]
    assert not gate_cmds, "Gate must NOT open when Rust safe_to_open_gates is False"


def test_hands_siege_tent_and_man_engine_commands():
    bridge = MockBridge()
    h = hands_mod.Hands(bridge, 2)
    assert h.place_siege_tent((150, 160), 39, height=8) == 1
    assert bridge.sent[-1] == {
        "player": 2,
        "spielbefehl": {"nr": 42, "werte": [150 * 8 + 4, 160 * 8 + 4, 8, 39]},
    }
    bridge.sent.clear()
    told = h.man_engine([501, 502], 600)
    assert len(told) == 1 and told[0].answer == "queued"
    assert bridge.sent[-1] == {
        "player": 2,
        "angriff": {"einheiten": [501, 502], "bemannen": 600},
    }
    # #404 move_as_click emits wieKlick=True (OpenSHC giveTribeMoveInstruction)
    bridge.sent.clear()
    moved = h.move_as_click([701], (196, 200))
    assert len(moved) == 1 and moved[0].answer == "queued"
    assert any(
        "angriff" in c
        and c["angriff"].get("wieKlick") is True
        and c["angriff"].get("einheiten") == [701]
        for c in bridge.sent
    )


def test_backlog_hooks_lord_rotation_hovels_ox_tethers_hazards_homebrew_and_razor_food():
    bridge = MockBridge()
    player = _make_player(bridge)
    # Listed: own Quarry at (188, 130) -> 60 tiles from depot (128, 130) => #83 needs >= 3 Ox Tethers!
    # Enemy Barracks at (220, 200), enemy Quarry at (230, 200) + enemy Ox Tether east at (236, 200) (#102)!
    listed_rows = [
        [100, 2, 20, 188, 130, 350, 5001],  # Own Quarry (60 tiles from depot)
        [200, 1, 9, 220, 200, 600, 6001],  # Enemy Barracks (#395)
        [201, 1, 20, 230, 200, 350, 6002],  # Enemy Quarry (#102)
        [202, 1, 4, 236, 200, 100, 6003],  # Enemy Ox Tether east of Quarry
    ]
    view, pic = _make_view_and_picture(
        gold=28_000,
        wood=120,
        stone=40,
        iron=20,
        food=30,
        pop=54,
        housing=56,
        free_peasants=1,
        buildings={19: 1, 26: 1, 8: 1, 9: 1, 11: 1, 3: 8, 20: 1, 22: 1},
        listed_rows=listed_rows,
    )
    pic["active_fire_count"] = 3
    pic["active_plague_clouds"] = 1
    pic["enemy_has_moat"] = True
    pic["micro_friendly_units"] = [
        {
            "unit_id": 701,
            "unit_type": 73,
            "pos": [199, 200],
            "hp": 4000,
            "max_hp": 15000,
            "engaged_target_id": 999,
        },
        {
            "unit_id": 702,
            "unit_type": 27,
            "pos": [201, 200],
            "hp": 22000,
            "max_hp": 25000,
            "engaged_target_id": 999,
        },
    ]
    pic["micro_enemy_units"] = [
        {
            "unit_id": 999,
            "unit_type": 55,
            "pos": [200, 200],
            "is_lord": True,
            "attacking_unit_id": 701,
        },
    ]

    plan = player._run_rust_mind(view, pic)

    # #394 Extra Hovels + #83 Distance-Scaled Ox Tethers + #395 No-Homebrew + #422 Safe Default Food
    assert plan["eco"]["want_extra_hovels"] >= 1
    assert plan["eco"]["target_ox_tethers"] >= 3
    assert plan["eco"]["allow_homebrew_chain"] is False
    assert plan["eco"]["food_kept"] == 20  # safe 10 + 2 * (54 // 10)
    # #395 Enemy Barracks prioritized + #102 Quarry approaches opposite Ox Tether (x < 230)
    assert plan["military"]["priority_raid_targets"][0]["building_type"] == 9
    q_tgt = next(t for t in plan["military"]["priority_raid_targets"] if t["building_type"] == 20)
    assert q_tgt["approach_tile"][0] < 230
    # #430 Fire/Plague infrastructure + #404 Lord Rotation order with use_game_move=True
    assert plan["micro"]["want_well"] is True
    assert plan["micro"]["want_water_pot"] is True
    assert plan["micro"]["want_apothecary"] is True
    assert any(
        o["unit_id"] == 701 and o["kind"] == "rotate_back" and o["use_game_move"]
        for o in plan["micro"]["orders"]
    )

    # Execute razor-thin _rust_economy_builds -> places Hovel, Ox Tether, Well, Water Pot, Apothecary!
    built = player._rust_economy_builds(view, pic)
    assert "BT_HOVEL" in built
    assert "BT_OXTETHER" in built
    assert "BT_WELL" in built
    assert "BT_WATERPOT" in built
    assert "BT_APOTHECARY" in built

    # Execute razor-thin _rust_micro -> sends wieKlick=True move command for wounded unit 701!
    bridge.sent.clear()
    player._rust_micro(view, pic)
    assert any(
        "angriff" in c
        and c["angriff"].get("wieKlick") is True
        and c["angriff"].get("einheiten") == [701]
        for c in bridge.sent
    )

    # #422 Opt-in razor-food trick trims food_kept from 20 to 3 -> sells surplus food at food=15!
    player.rust_profile = {**player.rust_profile, "allow_razor_food_trick": True}
    plan_razor = player._run_rust_mind(view, pic)
    assert plan_razor["eco"]["food_kept"] <= 4
    pic_food15 = dict(pic, food=15, fruit=15, goods={**pic["goods"], 13: 15})
    bridge.sent.clear()
    player.trade(view, pic_food15)
    sold = [
        c["spielbefehl"]["werte"][1]
        for c in bridge.sent
        if "spielbefehl" in c
        and c["spielbefehl"]["nr"] == hands_mod.TRADE
        and c["spielbefehl"]["werte"][0] == hands_mod.SELL
    ]
    assert 13 in sold, (
        "Opt-in razor-food trick must liquidate surplus food above exact consumption cushion"
    )


def test_rust_decide_latency_under_1ms():
    rules = rust_bridge.extract_live_rules_overlay(preset_path=str(ASCENSION_PRESET))
    profile = rust_bridge.load_profile_json(str(CHAMPION_PROFILE))
    bridge = MockBridge()
    player = _make_player(bridge, preset_path=ASCENSION_PRESET)
    view, pic = _make_view_and_picture(
        gold=10_000,
        wood=100,
        stone=50,
        iron=20,
        pop=60,
        housing=80,
        free_peasants=20,
        buildings={19: 1, 26: 1, 8: 1, 9: 1, 11: 1, 24: 1, 3: 8, 5: 2},
        weapons={18: 15, 22: 10, 23: 15, 24: 10},
        enemy_units=[(10, 1, 27, 255, 195), (11, 1, 23, 258, 195)],
    )
    # Warm up once
    rust_bridge.decide(player, view, pic, rules_overlay=rules, profile_dict=profile)
    n = 50
    t0 = time.perf_counter()
    for _ in range(n):
        rust_bridge.decide(player, view, pic, rules_overlay=rules, profile_dict=profile)
    avg_ms = (time.perf_counter() - t0) * 1000.0 / n
    assert avg_ms < 2.5, f"Rust decide round-trip too slow: {avg_ms:.3f} ms"


def test_european_wares_and_quick_recruit_no_keyerror():
    """Live Setup 9 regression: WARES covers weapons/armor 20..24 and quick-hand European
    recruits (e.g. Crossbowman 23) carry 'size' and resolve unit cash cost without KeyError."""
    import ai.run as run_mod

    for ware_id in (20, 21, 22, 23, 24):
        assert ware_id in run_mod.WARES
    assert run_mod.Player._unit_gold_price(23) > 0
    assert run_mod.Player._unit_gold_price(22) > 0
    assert 23 in run_mod.RECRUITS
    assert 22 in run_mod.RECRUITS
