"""Phase 4 comprehensive deterministic offline tests:
- OpenSHC Lua bridge handlers (`reloadSiege`, `workshopSwitch`, `siegeTent`, `rallyExtend`,
  `sendGoods` F3 ally-only guard) under strict UCP3 `_ENV` in `lupa` + `hands.py` helpers.
- Fortification perpendicular stairs (`M_MAPPER_STAIR = 27`), attached-tower climbability
  invariant (`placeTower.cpp`), stand-ground garrison (`USE_STAND_GROUND = 0`), anti-assassin
  gatehouse guard (`updateGateDrawBridgeOpenCloseLogic.cpp`), Lord-HP-scaled `lordschutz`,
  and OpenSHC elevation advantage (`prepareProjectileTarget.cpp` + `processEntityDamageToUnit.cpp`).
- Siege pipeline (Tower Ballistas, boulder-reload stone gate, Battering Rams & Portable Shields),
  balance-agnostic European Barracks F2 gate (`euroRecruit.cpp`), and workshop switching (`GCT=33`).
- Tactical micro (focus-fire + overkill spill, horse-archer kiting, anti-xbow/ballista weave).
- 2v2 team coordination (proactive ETA relief, Hammer & Anvil sync, F3 allied-only transfers)
  and 4-corner FFA strategy (boomer vs bunker scoring, sandwich castle-first lock, wounded-lord snipe).
"""

from __future__ import annotations

import ast
import math
import sys
from pathlib import Path

import pytest
import test_lua_perf_guards as lua_guards

lupa = pytest.importorskip("lupa")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai import _loader, facts  # noqa: E402

hands = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
fortress = _loader.load_file("samurai_fortress", str(ROOT / "ai" / "brain" / "fortress.py"))
siege = _loader.load_file("samurai_siege", str(ROOT / "ai" / "brain" / "siege.py"))
tactics = _loader.load_file("samurai_tactics", str(ROOT / "ai" / "brain" / "tactics.py"))
diplomacy = _loader.load_file("samurai_diplomacy", str(ROOT / "ai" / "brain" / "diplomacy.py"))

TICK = lua_guards.TICK
PLAYERS = lua_guards.PLAYERS
PLAYER_SIZE = lua_guards.PLAYER_SIZE
GOODS = lua_guards.GOODS
UNITS = lua_guards.UNITS
UNIT_SIZE = lua_guards.UNIT_SIZE
GEBAEUDE = lua_guards.GEBAEUDE
SLOT_ICH = lua_guards.SLOT_ICH
TEAMS = lua_guards.TEAMS
PARAM_BASE = 0x0191D768 + 0x7A850
TR_BASE = 0x01667F78 + 40
BUILDING_LAYER = 0x01C95BB8
HEIGHT_LAYER = 0x01D32C38


def _command_recorder(mem: dict[int, int]):
    queued: list[tuple[int, list[int]]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                params = [mem.get(PARAM_BASE + i * 4, 0) for i in range(6)]
                queued.append((nr, params))
                return 1

            return queue_cmd
        return lambda *a: 1

    return queued, expose


# ---------------------------------------------------------------------------
# 1. Lua Bridge Handlers under strict _ENV in lupa + hands.py helpers
# ---------------------------------------------------------------------------


def test_lua_reload_siege_enforces_stone_budget_and_ownership(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 400,
        SLOT_ICH: 2,
        # Start with only 9 stone -> MUST refuse reload!
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 4 * 4: 9,
        # Unit 10: own Catapult (39)
        UNITS + 10 * UNIT_SIZE + 0x8C: 2,
        UNITS + 10 * UNIT_SIZE + 0x8E: 39,
        UNITS + 10 * UNIT_SIZE + 0x96: 2,
        UNITS + 10 * UNIT_SIZE + 672: 0,
        # Unit 11: own Trebuchet (40)
        UNITS + 11 * UNIT_SIZE + 0x8C: 2,
        UNITS + 11 * UNIT_SIZE + 0x8E: 40,
        UNITS + 11 * UNIT_SIZE + 0x96: 2,
        UNITS + 11 * UNIT_SIZE + 672: 0,
        # Unit 12: foreign Catapult (owner 3) -> MUST refuse!
        UNITS + 12 * UNIT_SIZE + 0x8C: 2,
        UNITS + 12 * UNIT_SIZE + 0x8E: 39,
        UNITS + 12 * UNIT_SIZE + 0x96: 3,
        # Unit 13: own Archer (22, not catapult/trebuchet) -> MUST refuse!
        UNITS + 13 * UNIT_SIZE + 0x8C: 2,
        UNITS + 13 * UNIT_SIZE + 0x8E: 22,
        UNITS + 13 * UNIT_SIZE + 0x96: 2,
        # Tribe 5 owned by seat 2, Tribe 6 owned by seat 3
        TR_BASE + 5 * 0x334 + 4: 2,
        TR_BASE + 6 * 0x334 + 4: 3,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 9 stone -> refused
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { unit = 10 } }"))
    assert queued == []
    assert any("Stein 9 < 10" in m for _, m in counts["logs"])

    # Give 15 stone -> single Catapult (Param1=0), single Trebuchet (Param1=0), own Tribe 5 (Param1=1) succeed;
    # foreign Catapult, Archer, and foreign Tribe 6 rejected!
    mem[PLAYERS + 2 * PLAYER_SIZE + GOODS + 4 * 4] = 15
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { unit = 10 } }"))
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { unit = 11 } }"))
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { unit = 12 } }"))
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { unit = 13 } }"))
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { tribe = 5 } }"))
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { tribe = 6 } }"))

    assert queued == [
        (86, [10, 0, 0, 0, 0, 0]),
        (86, [11, 0, 0, 0, 0, 0]),
        (86, [5, 1, 0, 0, 0, 0]),
    ]


def test_lua_workshop_switch_validates_building_type_and_ownership(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 500,
        SLOT_ICH: 2,
        # Building 20: own Fletcher (12), uid 4001
        GEBAEUDE + 20 * 0x32C + 0xE4: 1,
        GEBAEUDE + 20 * 0x32C + 0xE6: 12,
        GEBAEUDE + 20 * 0x32C + 0xEA: 2,
        GEBAEUDE + 20 * 0x32C + 0xEC: 4001,
        # Building 21: own Blacksmith (13), uid 4002
        GEBAEUDE + 21 * 0x32C + 0xE4: 1,
        GEBAEUDE + 21 * 0x32C + 0xE6: 13,
        GEBAEUDE + 21 * 0x32C + 0xEA: 2,
        GEBAEUDE + 21 * 0x32C + 0xEC: 4002,
        # Building 22: foreign Fletcher (owner 3)
        GEBAEUDE + 22 * 0x32C + 0xE4: 1,
        GEBAEUDE + 22 * 0x32C + 0xE6: 12,
        GEBAEUDE + 22 * 0x32C + 0xEA: 3,
        GEBAEUDE + 22 * 0x32C + 0xEC: 4003,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, _, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Valid switches
    mod.handleCommand(lua.eval("{ player = 2, workshopSwitch = { nr = 20, ware = 'crossbow' } }"))
    mod.handleCommand(lua.eval("{ player = 2, workshopSwitch = { nr = 21, ware = 22 } }"))
    # Invalid: sword on fletcher, foreign building
    mod.handleCommand(lua.eval("{ player = 2, workshopSwitch = { nr = 20, ware = 'sword' } }"))
    mod.handleCommand(lua.eval("{ player = 2, workshopSwitch = { nr = 22, ware = 'bow' } }"))

    assert queued == [
        (33, [20, 18, 4001, 0, 0, 0]),
        (33, [21, 22, 4002, 0, 0, 0]),
    ]


def test_lua_siege_tent_and_rally_extend_dispatch_verified_openshc_params(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 600,
        SLOT_ICH: 2,
        # Own unoccupied active Round Tower #40 at (200, 200) (BLS_NORMAL == 2)
        GEBAEUDE + 40 * 0x32C + 0xE4: 2,
        GEBAEUDE + 40 * 0x32C + 0xE6: 78,
        GEBAEUDE + 40 * 0x32C + 0xEA: 2,
        GEBAEUDE + 40 * 0x32C + 0x102: 200,
        GEBAEUDE + 40 * 0x32C + 0x104: 200,
        GEBAEUDE + 40 * 0x32C + 0x2A9: 0,  # defensiveTowerEngineType == 0
        # Own already-occupied Tower #41 -> MUST reject!
        GEBAEUDE + 41 * 0x32C + 0xE4: 2,
        GEBAEUDE + 41 * 0x32C + 0xE6: 78,
        GEBAEUDE + 41 * 0x32C + 0xEA: 2,
        GEBAEUDE + 41 * 0x32C + 0x2A9: 1,
        # Units for rallyExtend
        UNITS + 30 * UNIT_SIZE + 0x8C: 2,
        UNITS + 30 * UNIT_SIZE + 0x96: 2,
        UNITS + 30 * UNIT_SIZE + 728: 9,
        UNITS + 31 * UNIT_SIZE + 0x8C: 2,
        UNITS + 31 * UNIT_SIZE + 0x96: 3,  # foreign unit -> ignored!
        UNITS + 31 * UNIT_SIZE + 728: 12,
        # Tribe 9 active and owned by seat 2
        TR_BASE + 9 * 0x334 + 4: 2,
        TR_BASE + 9 * 0x334 + 0x18: 1,
    }
    lua_guards.populate_row_table(mem)
    k = lua_guards.tile_index(mem, 200, 200)
    mem[BUILDING_LAYER + k * 2] = 40
    mem[HEIGHT_LAYER + k] = 8  # terrain height from tower tile (placeTower.cpp:36)

    queued, expose = _command_recorder(mem)
    lua, mod, _, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Mount Tower Ballista (61) on tower 40 -> GCT_SIEGE_TENT=42 [200*8, 200*8, 8, 61]
    # (exact tile*8 because spawnUnit.cpp:46 adds +4 before dividing by 8!)
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'ballista', tower = 40 } }"))
    # Occupied tower 41 rejected
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'ballista', tower = 41 } }"))
    # Rally waypoints via unit list -> only own tribe 9 gets GCT_UNIT_EXTEND_RALLY_POINT=71
    mod.handleCommand(
        lua.eval(
            "{ player = 2, rallyExtend = { einheiten = {30, 31}, "
            "waypoints = {{202, 200}, {204, 202}}, start_step = 1 } }"
        )
    )
    # Out-of-bounds step >= 10 ignored cleanly
    mod.handleCommand(
        lua.eval("{ player = 2, rallyExtend = { tribe = 9, x = 205, y = 205, step = 10 } }")
    )

    assert queued == [
        (42, [1600, 1600, 8, 61, 0, 0]),
        (71, [9, 202, 200, 1, 0, 0]),
        (71, [9, 204, 202, 2, 0, 0]),
    ]


def test_lua_siege_tent_rejects_non_tower_units_empty_ground_and_off_footprint(
    tmp_path, monkeypatch
):
    mem: dict[int, int] = {
        TICK: 650,
        SLOT_ICH: 2,
        # Tower 40: valid own BT_TOWER4 (77) at (200, 200), BLS_NORMAL == 2, empty engine slot
        GEBAEUDE + 40 * 0x32C + 0xE4: 2,
        GEBAEUDE + 40 * 0x32C + 0xE6: 77,
        GEBAEUDE + 40 * 0x32C + 0xEA: 2,
        GEBAEUDE + 40 * 0x32C + 0x102: 200,
        GEBAEUDE + 40 * 0x32C + 0x104: 200,
        GEBAEUDE + 40 * 0x32C + 0x2A9: 0,
        # Tower 42: own BT_TOWER1 (74, Lookout Tower) -> CANNOT mount engines!
        GEBAEUDE + 42 * 0x32C + 0xE4: 2,
        GEBAEUDE + 42 * 0x32C + 0xE6: 74,
        GEBAEUDE + 42 * 0x32C + 0xEA: 2,
        GEBAEUDE + 42 * 0x32C + 0x102: 210,
        GEBAEUDE + 42 * 0x32C + 0x104: 210,
        GEBAEUDE + 42 * 0x32C + 0x2A9: 0,
        # Tower 43: enemy BT_TOWER5 (78, owner 3) -> MUST refuse!
        GEBAEUDE + 43 * 0x32C + 0xE4: 2,
        GEBAEUDE + 43 * 0x32C + 0xE6: 78,
        GEBAEUDE + 43 * 0x32C + 0xEA: 3,
        GEBAEUDE + 43 * 0x32C + 0x102: 220,
        GEBAEUDE + 43 * 0x32C + 0x104: 220,
        GEBAEUDE + 43 * 0x32C + 0x2A9: 0,
        # Tower 44: own BT_TOWER5 (78) in BLS_REMOVE (state 3) -> MUST refuse!
        GEBAEUDE + 44 * 0x32C + 0xE4: 3,
        GEBAEUDE + 44 * 0x32C + 0xE6: 78,
        GEBAEUDE + 44 * 0x32C + 0xEA: 2,
        GEBAEUDE + 44 * 0x32C + 0x102: 204,
        GEBAEUDE + 44 * 0x32C + 0x104: 204,
        GEBAEUDE + 44 * 0x32C + 0x2A9: 0,
        # Tower 45: own BT_TOWER5 (78) in BLS_INITIAL (state 1) -> MUST refuse!
        GEBAEUDE + 45 * 0x32C + 0xE4: 1,
        GEBAEUDE + 45 * 0x32C + 0xE6: 78,
        GEBAEUDE + 45 * 0x32C + 0xEA: 2,
        GEBAEUDE + 45 * 0x32C + 0x102: 206,
        GEBAEUDE + 45 * 0x32C + 0x104: 206,
        GEBAEUDE + 45 * 0x32C + 0x2A9: 0,
    }
    lua_guards.populate_row_table(mem)
    k40 = lua_guards.tile_index(mem, 200, 200)
    k42 = lua_guards.tile_index(mem, 210, 210)
    k43 = lua_guards.tile_index(mem, 220, 220)
    k44 = lua_guards.tile_index(mem, 204, 204)
    k45 = lua_guards.tile_index(mem, 206, 206)
    mem[BUILDING_LAYER + k40 * 2] = 40
    mem[HEIGHT_LAYER + k40] = 16
    mem[BUILDING_LAYER + k42 * 2] = 42
    mem[BUILDING_LAYER + k43 * 2] = 43
    mem[BUILDING_LAYER + k44 * 2] = 44
    mem[HEIGHT_LAYER + k44] = 8
    mem[BUILDING_LAYER + k45 * 2] = 45
    mem[HEIGHT_LAYER + k45] = 8

    queued, expose = _command_recorder(mem)
    lua, mod, _, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Archers (22), Rams (59), Catapults (39) strictly refused by cmd.siegeTent!
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 22, tower = 40 } }"))
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 59, tower = 40 } }"))
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 39, x = 200, y = 200 } }"))
    # 2. Empty ground (no building on BuildingLayer at (205, 205)) strictly refused!
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, x = 205, y = 205 } }"))
    # 3. Target tile outside validated tower 40 footprint strictly refused!
    mod.handleCommand(
        lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 40, x = 205, y = 205 } }")
    )
    # 4. Non-mountable Lookout Tower (74), enemy tower (43), BLS_REMOVE (44), BLS_INITIAL (45) refused!
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 42 } }"))
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 43 } }"))
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 44 } }"))
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 45 } }"))
    # 5. Raw spielbefehl nr=42 bypasses:
    #    - Archer (22), empty ground, non-canonical micro coords (1604,1604), bogus height=999,
    #      removal-pending tower (state=3), and initial tower (state=1) ALL strictly refused!
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1600, 1600, 16, 22} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1640, 1640, 8, 61} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1604, 1604, 16, 61} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1600, 1600, 999, 61} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1632, 1632, 8, 61} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1648, 1648, 8, 61} } }")
    )
    # Also reject non-canonical microX / bogus height passed to cmd.siegeTent!
    mod.handleCommand(
        lua.eval(
            "{ player = 2, siegeTent = { typ = 61, tower = 40, microX = 1604, microY = 1604 } }"
        )
    )
    mod.handleCommand(
        lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 40, height = 999 } }")
    )
    assert queued == []

    # 6. Valid Mangonel (41) via cmd.siegeTent AND valid Ballista (61) via canonical raw nr=42 -> accepted!
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'mangonel', tower = 40 } }"))
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1600, 1600, 16, 61} } }")
    )
    assert queued == [
        (42, [1600, 1600, 16, 41, 0, 0]),
        (42, [1600, 1600, 16, 61, 0, 0]),
    ]


def test_lua_f3_centralized_spielbefehl_guard_and_recipient_capacity(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 720,
        SLOT_ICH: 2,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 2,
        TEAMS + 4 * 4: 0,
        # Seat 2 has 500 gold and 40 stone
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 15 * 4: 500,
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 4 * 4: 40,
        # BuildingsState.maxBuildingsCount = 6
        GEBAEUDE + 8: 6,
        # Building 1: Ally (seat 1) active stockpile (BLS_NORMAL == 2, type 10), holding 38/48 stone (10 free!)
        GEBAEUDE + 1 * 0x32C + 0xE4: 2,
        GEBAEUDE + 1 * 0x32C + 0xE6: 10,
        GEBAEUDE + 1 * 0x32C + 0xEA: 1,
        GEBAEUDE + 1 * 0x32C + 0x198: 38,
        GEBAEUDE + 1 * 0x32C + 0x134 + 4 * 4: 38,
        # Building 2: Ally (seat 1) full wood stockpile (BLS_NORMAL == 2, cannot take stone!)
        GEBAEUDE + 2 * 0x32C + 0xE4: 2,
        GEBAEUDE + 2 * 0x32C + 0xE6: 10,
        GEBAEUDE + 2 * 0x32C + 0xEA: 1,
        GEBAEUDE + 2 * 0x32C + 0x198: 48,
        GEBAEUDE + 2 * 0x32C + 0x134 + 2 * 4: 48,
        # Building 3: Ally (seat 1) empty stockpile in BLS_INITIAL (state 1) -> MUST NOT count as capacity!
        GEBAEUDE + 3 * 0x32C + 0xE4: 1,
        GEBAEUDE + 3 * 0x32C + 0xE6: 10,
        GEBAEUDE + 3 * 0x32C + 0xEA: 1,
        GEBAEUDE + 3 * 0x32C + 0x198: 0,
        # Building 4: Ally (seat 1) empty stockpile in BLS_REMOVE (state 3) -> MUST NOT count as capacity!
        GEBAEUDE + 4 * 0x32C + 0xE4: 3,
        GEBAEUDE + 4 * 0x32C + 0xE6: 10,
        GEBAEUDE + 4 * 0x32C + 0xEA: 1,
        GEBAEUDE + 4 * 0x32C + 0x198: 0,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Raw spielbefehl nr=113 to enemy (seat 3), solo (seat 4), or spoofed sender -> REFUSED!
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = {2, 3, 15, 100, 2} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = {2, 4, 15, 100, 2} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = {2, 1, 15, 100, 3} } }")
    )
    assert queued == []
    assert any("FAIRNESS F3 blockiert Befehl 113" in m for _, m in counts["logs"])

    # Send 20 stone when ally only has 10 capacity (BLS_NORMAL == 2) -> REFUSED on BOTH sendGoods AND raw nr=113!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 20 } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = {2, 1, 4, 20, 2} } }")
    )
    assert queued == []

    # With clamp=true -> clamps cleanly to exact remaining 10 capacity!
    mod.handleCommand(
        lua.eval(
            "{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 20, clamp = true } }"
        )
    )
    assert queued == [(113, [2, 1, 4, 10, 2, 0])]

    # Exact fit (10 stone) -> ALLOWED on BOTH cmd.sendGoods AND raw spielbefehl nr=113!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 10 } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = {2, 1, 4, 10, 2} } }")
    )
    assert queued == [
        (113, [2, 1, 4, 10, 2, 0]),
        (113, [2, 1, 4, 10, 2, 0]),
        (113, [2, 1, 4, 10, 2, 0]),
    ]

    # Fill ally stockpile to 48/48 -> 0 capacity -> REFUSED on BOTH sendGoods (even clamp=true) AND raw nr=113!
    mem[GEBAEUDE + 1 * 0x32C + 0x198] = 48
    mem[GEBAEUDE + 1 * 0x32C + 0x134 + 4 * 4] = 48
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 5, clamp = true } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = {2, 1, 4, 5, 2} } }")
    )
    assert len(queued) == 3


def test_lua_rally_extend_validates_unit_derived_tribes_strictly(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 760,
        SLOT_ICH: 2,
        # Unit 40: own unit pointing to inactive tribe 10 (tribeState == 0, owner == 2) -> REJECT!
        UNITS + 40 * UNIT_SIZE + 0x8C: 2,
        UNITS + 40 * UNIT_SIZE + 0x96: 2,
        UNITS + 40 * UNIT_SIZE + 728: 10,
        TR_BASE + 10 * 0x334 + 4: 2,
        TR_BASE + 10 * 0x334 + 0x18: 0,
        # Unit 41: own unit pointing to owner-0 tribe 11 (tribeState == 1, owner == 0) -> REJECT!
        UNITS + 41 * UNIT_SIZE + 0x8C: 2,
        UNITS + 41 * UNIT_SIZE + 0x96: 2,
        UNITS + 41 * UNIT_SIZE + 728: 11,
        TR_BASE + 11 * 0x334 + 4: 0,
        TR_BASE + 11 * 0x334 + 0x18: 1,
        # Unit 42: own unit pointing to foreign tribe 12 (tribeState == 1, owner == 3) -> REJECT!
        UNITS + 42 * UNIT_SIZE + 0x8C: 2,
        UNITS + 42 * UNIT_SIZE + 0x96: 2,
        UNITS + 42 * UNIT_SIZE + 728: 12,
        TR_BASE + 12 * 0x334 + 4: 3,
        TR_BASE + 12 * 0x334 + 0x18: 1,
        # Unit 43: own unit pointing to OOB tribe 1250 -> REJECT!
        UNITS + 43 * UNIT_SIZE + 0x8C: 2,
        UNITS + 43 * UNIT_SIZE + 0x96: 2,
        UNITS + 43 * UNIT_SIZE + 728: 1250,
        # Unit 44: own unit pointing to own ACTIVE tribe 13 (tribeState == 1, owner == 2) -> ACCEPT!
        UNITS + 44 * UNIT_SIZE + 0x8C: 2,
        UNITS + 44 * UNIT_SIZE + 0x96: 2,
        UNITS + 44 * UNIT_SIZE + 728: 13,
        TR_BASE + 13 * 0x334 + 4: 2,
        TR_BASE + 13 * 0x334 + 0x18: 1,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, _, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # All invalid derived tribes (inactive, owner-0, foreign, OOB) rejected!
    mod.handleCommand(
        lua.eval(
            "{ player = 2, rallyExtend = { einheiten = {40, 41, 42, 43}, x = 202, y = 202, step = 1 } }"
        )
    )
    # Direct inactive tribe 10 also rejected!
    mod.handleCommand(
        lua.eval("{ player = 2, rallyExtend = { tribe = 10, x = 202, y = 202, step = 1 } }")
    )
    assert queued == []

    # Mixed list including unit 44 (own active tribe 13) -> ONLY tribe 13 is queued!
    mod.handleCommand(
        lua.eval(
            "{ player = 2, rallyExtend = { einheiten = {40, 41, 42, 43, 44}, "
            "waypoints = {{202, 200}, {204, 202}}, start_step = 1 } }"
        )
    )
    assert queued == [
        (71, [13, 202, 200, 1, 0, 0]),
        (71, [13, 204, 202, 2, 0, 0]),
    ]


def test_lua_native_bounds_and_owner_zero_tribe_rejections(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 800,
        SLOT_ICH: 2,
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 4 * 4: 50,
        # Out-of-bounds unit 2500 (UnitsState.units has 2500 entries: 0..2499!)
        UNITS + 2500 * UNIT_SIZE + 0x8C: 2,
        UNITS + 2500 * UNIT_SIZE + 0x8E: 39,
        UNITS + 2500 * UNIT_SIZE + 0x96: 2,
        UNITS + 2500 * UNIT_SIZE + 728: 7,
        # Tribe 7 owned by 0 (unused/unowned tribe) -> MUST be refused!
        TR_BASE + 7 * 0x334 + 4: 0,
        # Building 2000 out of bounds (BuildingsState.buildings has 2000 entries: 0..1999!)
        GEBAEUDE + 2000 * 0x32C + 0xE4: 1,
        GEBAEUDE + 2000 * 0x32C + 0xE6: 12,
        GEBAEUDE + 2000 * 0x32C + 0xEA: 2,
        GEBAEUDE + 2000 * 0x32C + 0xEC: 555,
        # Building 25 with uid == 0 -> workshopSwitch MUST refuse!
        GEBAEUDE + 25 * 0x32C + 0xE4: 1,
        GEBAEUDE + 25 * 0x32C + 0xE6: 12,
        GEBAEUDE + 25 * 0x32C + 0xEA: 2,
        GEBAEUDE + 25 * 0x32C + 0xEC: 0,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Track exact out-of-bounds address reads (unit 2500+ or building 2000+) via wrapped core!
    oob_addrs: list[int] = []
    unit_oob_lo = UNITS + 2500 * UNIT_SIZE
    unit_oob_hi = UNITS + 2501 * UNIT_SIZE
    bldg_oob_lo = GEBAEUDE + 2000 * 0x32C
    bldg_oob_hi = GEBAEUDE + 2001 * 0x32C

    def checked_read(addr):
        if (unit_oob_lo <= addr < unit_oob_hi) or (bldg_oob_lo <= addr < bldg_oob_hi):
            oob_addrs.append(addr)
        return mem.get(addr, 0)

    # Reload with exact OOB read spy in strict _ENV
    folder = tmp_path / "ucp" / "villagestudio"
    (folder / "abzug").mkdir(parents=True, exist_ok=True)
    core = lua.eval("{}")
    core.readInteger = checked_read
    core.readSmallInteger = checked_read
    core.readByte = checked_read
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    core.writeSmallInteger = lambda a, v: mem.__setitem__(a, v)
    core.writeByte = lambda a, v: mem.__setitem__(a, v)
    core.exposeCode = expose
    env = lua_guards.make_strict_env(
        lua,
        {
            "core": core,
            "INFO": 1,
            "WARNING": 2,
            "log": lambda lvl, msg: counts["logs"].append((lvl, msg)),
        },
    )
    mod = lua.eval(
        "function(src, env) local chunk = assert(load(src, 'logik.lua', 't', env)); return chunk({}) end"
    )(lua_guards.LOGIK_LUA_REPO.read_text(encoding="utf-8"), env)

    # Unit ID 2500 rejected by reloadSiege, rallyExtend, stance, snap with ZERO OOB reads!
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { unit = 2500 } }"))
    mod.handleCommand(
        lua.eval("{ player = 2, rallyExtend = { einheiten = {2500}, x = 200, y = 200, step = 1 } }")
    )
    mod.handleCommand(lua.eval("{ player = 2, stance = { einheiten = {2500}, stance = 0 } }"))
    mod.handleCommand(lua.eval("{ player = 2, snap = {2500} }"))

    # Owner-0 tribe rejected by BOTH reloadSiege AND rallyExtend!
    mod.handleCommand(lua.eval("{ player = 2, reloadSiege = { tribe = 7 } }"))
    mod.handleCommand(
        lua.eval("{ player = 2, rallyExtend = { tribe = 7, x = 200, y = 200, step = 1 } }")
    )

    # Building ID 2000 rejected BEFORE reading building memory (ZERO OOB reads)!
    for cmd_str in (
        "{ player = 2, gate = { nr = 2000, zustand = 'close' } }",
        "{ player = 2, drawbridge = { nr = 2000, zustand = 'open' } }",
        "{ player = 2, workshopSwitch = { nr = 2000, ware = 'bow' } }",
        "{ player = 2, siegeTent = { typ = 'ballista', tower = 2000 } }",
        "{ player = 2, abreissen = { nr = 2000 } }",
    ):
        mod.handleCommand(lua.eval(cmd_str))
    assert oob_addrs == [], f"out-of-bounds memory read occurred: {[hex(a) for a in oob_addrs]}"

    # Workshop with uid == 0 rejected
    mod.handleCommand(lua.eval("{ player = 2, workshopSwitch = { nr = 25, ware = 'crossbow' } }"))

    assert queued == []


def test_lua_send_goods_enforces_f3_ally_only_guard_and_stock(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 700,
        SLOT_ICH: 2,
        # Seat 1 & Seat 2 are Team 1 (allies); Seat 3 is Team 2 (enemy); Seat 4 is Team 0 (solo/FFA)
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 2,
        TEAMS + 4 * 4: 0,
        # Seat 2 has 500 gold (RT_GOLD = 15) and 20 stone (RT_STONE = 4)
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 15 * 4: 500,
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 4 * 4: 20,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Enemy (seat 3) -> MUST be refused (F3)!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 3, ware = 'gold', amount = 100 } }")
    )
    # Solo/neutral (team 0, seat 4) -> MUST be refused (F3)!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 4, ware = 'gold', amount = 100 } }")
    )
    # Self (seat 2) -> MUST be refused!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 2, ware = 'gold', amount = 100 } }")
    )
    # Ally (seat 1) but insufficient stone (25 > 20) -> refused!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 25 } }")
    )
    # Ally (seat 1) with sufficient gold -> ALLOWED, GCT=113 [2, 1, 15, 200, 2, 0]!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'gold', amount = 200 } }")
    )

    assert queued == [(113, [2, 1, 15, 200, 2, 0])]
    assert any("kein Verbuendeter" in m and "F3" in m for _, m in counts["logs"])


def test_hands_phase4_helpers_and_f3_python_guard():
    sent: list[list[dict]] = []

    def send(commands):
        sent.append(commands)
        cmd = commands[0]
        if "reloadSiege" in cmd:
            return ["RELOADSIEGE Tick 50: Ziel 10 Modus 0 (Stein 20) - abgesetzt=true"]
        if "workshopSwitch" in cmd:
            return ["WORKSHOPSWITCH Tick 51: Gebaeude 20 (Typ 12, uid 99) Ware 18 - abgesetzt=true"]
        if "siegeTent" in cmd:
            return [
                "SIEGETENT Tick 52: Typ 61 bei (200,200) Mikro (1604,1604) Hoehe 192 - abgesetzt=true"
            ]
        if "rallyExtend" in cmd:
            return ["RALLYEXTEND Tick 53: 2 Wegpunkt(e) fuer 1 Trupp(s) - abgesetzt=true"]
        if "sendGoods" in cmd:
            return [
                "SENDGOODS Tick 54: Spieler 2 -> Verbuendeter 1 Ware 15 Menge 250 - abgesetzt=true"
            ]
        if "spielbefehl" in cmd:
            return ["SPIELBEFEHL Tick 55: Nr 25 Werte [200,201,200,205,27,5] - abgesetzt=true"]
        return []

    h = hands.Hands(send, 2)
    assert h.reload_siege(10) is True
    assert h.reload_siege(5, by_tribe=True) is True
    assert h.workshop_switch(20, facts.WARE_RT["CROSSBOWS"], uid=99) is True
    assert h.siege_tent(facts.BALLISTA, (200, 200), height=192, tower=40) is True
    assert h.rally_extend(9, [(202, 200), (204, 202)], start_step=1) is True
    # Python-side F3 guard refuses enemy slot 3 WITHOUT calling bridge!
    assert h.send_goods(3, facts.WARE_RT["GOLD"], 250, allies={1}) is False
    assert h.send_goods(2, facts.WARE_RT["GOLD"], 250, allies={1, 2}) is False
    assert h.send_goods(1, facts.WARE_RT["GOLD"], 250, allies={1}) is True
    assert h.stairs((200, 201), (200, 205), 5) is True

    assert len(sent) == 7
    assert sent[0] == [{"player": 2, "reloadSiege": {"unit": 10}}]
    assert sent[1] == [{"player": 2, "reloadSiege": {"tribe": 5}}]
    assert sent[2] == [{"player": 2, "workshopSwitch": {"nr": 20, "ware": 18, "uid": 99}}]
    assert sent[3] == [
        {"player": 2, "siegeTent": {"typ": 61, "x": 200, "y": 200, "height": 192, "tower": 40}}
    ]
    assert sent[4] == [
        {
            "player": 2,
            "rallyExtend": {"waypoints": [[202, 200], [204, 202]], "start_step": 1, "tribe": 9},
        }
    ]
    assert sent[5] == [{"player": 2, "sendGoods": {"to": 1, "ware": 15, "amount": 250}}]
    assert sent[6] == [
        {"player": 2, "spielbefehl": {"nr": 25, "werte": [200, 201, 200, 205, 27, 5]}}
    ]


# ---------------------------------------------------------------------------
# 2. Fortification Stairs, Attached Towers, Garrison, Lord Safety & Elevation
# ---------------------------------------------------------------------------


def test_perpendicular_inward_stairs_geometry_and_rejections():
    # Horizontal high wall along y=200 from x=195..205; interior keep sits south at (200, 220)
    wall = {(x, 200) for x in range(195, 206)}
    assert fortress.stair_length_for_height(90) == 5
    assert fortress.stair_length_for_height(60) == 3
    assert fortress.stair_length_for_height(16) == 0

    plan = fortress.plan_perpendicular_stairs(wall, interior=(200, 220), wall_height=90)
    assert plan is not None
    assert plan.mapper == 27
    assert plan.length == 5
    assert plan.inward_dir == (0, 1)  # perpendicular inward toward south keep!
    assert plan.start == (plan.anchor[0], 201)  # starts 1 tile inside the wall
    assert plan.end == (plan.anchor[0], 205)  # 5 tiles perpendicularly inward
    assert len(plan.tiles) == 5
    assert plan.stone_cost == 3  # ceil(5 * 2 / 4) = 3

    # Parallel drag beside the wall MUST be rejected!
    ok, reason = fortress.validate_stair_drag((196, 201), (200, 201), wall)
    assert ok is False and reason == "not_perpendicular_to_wall"

    # Parallel extension off a wall endpoint MUST be rejected (even when inward direction is blocked)!
    ok, reason = fortress.validate_stair_drag((206, 200), (210, 200), wall)
    assert ok is False and reason == "parallel_to_wall_endpoint"
    blocked_inward = {(x, 201) for x in range(195, 206)}
    assert (
        fortress.plan_perpendicular_stairs(
            wall, interior=(210, 220), blocked=blocked_inward, wall_height=90
        )
        is None
    )

    # Crenellated anchor MUST be rejected (`isTileEnclosedByWallsOrGates.cpp:18-35`)!
    ok, reason = fortress.validate_stair_drag(
        (200, 201), (200, 205), wall, crenellated={(200, 200)}
    )
    assert ok is False and reason == "anchor_crenellated"

    # Blocked landing tile at y=206 MUST be rejected!
    ok, reason = fortress.validate_stair_drag((200, 201), (200, 205), wall, blocked={(200, 206)})
    assert ok is False and reason == "landing_blocked"


def test_attached_tower_climbability_invariant_rejects_unattached_and_crenel_blocked():
    # Wall along y=200 (x=190..210), stair anchor at (200, 200), Square Tower (77, size 6x6)
    wall = {(x, 200) for x in range(190, 211)}
    gate = fortress.building_footprint((185, 198), facts.GATEHOUSE_SMALL_TYPE)

    # 1. Standalone unattached tower far from walls/gate -> REJECTED!
    res_unattached = fortress.validate_attached_tower(
        corner=(220, 220),
        tower_type=facts.TOWER_SQUARE_TYPE,
        wall_tiles=wall,
        gatehouse_tiles=gate,
        stair_anchors={(200, 200)},
    )
    assert res_unattached.valid is False
    assert res_unattached.attached is False
    assert res_unattached.reason == "unattached_tower"

    # 2. Tower attached to isolated wall with NO stairs and NO gate -> REJECTED!
    res_no_climb = fortress.validate_attached_tower(
        corner=(195, 201),
        tower_type=facts.TOWER_SQUARE_TYPE,
        wall_tiles=wall,
        gatehouse_tiles=set(),
        stair_anchors=set(),
    )
    assert res_no_climb.valid is False
    assert res_no_climb.reason == "wall_has_no_climb_access"

    # 3. Tower attached to stair-connected wall -> ACCEPTED!
    res_stair = fortress.validate_attached_tower(
        corner=(195, 201),
        tower_type=facts.TOWER_SQUARE_TYPE,
        wall_tiles=wall,
        gatehouse_tiles=set(),
        stair_anchors={(200, 200)},
    )
    assert res_stair.valid is True
    assert res_stair.attached is True
    assert res_stair.support_kind == "stair_wall"

    # 4. Crenellations covering every wall tile touching the tower door -> REJECTED!
    crenels = {(x, 200) for x in range(195, 201)}
    res_crenel = fortress.validate_attached_tower(
        corner=(195, 201),
        tower_type=facts.TOWER_SQUARE_TYPE,
        wall_tiles=wall,
        gatehouse_tiles=set(),
        stair_anchors={(205, 200)},
        crenellated=crenels,
    )
    assert res_crenel.valid is False
    assert res_crenel.reason == "crenellation_blocks_door"

    # 5. Tower attached directly to a gatehouse (no stairs needed!) -> ACCEPTED!
    res_gate = fortress.validate_attached_tower(
        corner=(179, 198),
        tower_type=facts.TOWER_ROUND_TYPE,
        wall_tiles=set(),
        gatehouse_tiles=gate,
        stair_anchors=set(),
    )
    assert res_gate.valid is True
    assert res_gate.support_kind == "gatehouse"

    # 6. Automated planner finds a valid attached Round Tower facing north threat (200, 150)
    planned = fortress.plan_attached_tower(
        facts.TOWER_ROUND_TYPE,
        wall_tiles=wall,
        gatehouse_tiles=set(),
        stair_anchors={(200, 200)},
        threat_origin=(200, 150),
    )
    assert planned is not None and planned.valid and planned.attached


def test_stand_ground_garrison_anti_assassin_gate_guard_and_lord_hp_scaling():
    gatehouses = [{"id": 10, "tile": (200, 195)}]
    towers = [
        {"id": 20, "tile": (195, 195), "type": facts.TOWER_ROUND_TYPE, "attached": True},
        {"id": 21, "tile": (230, 230), "type": facts.TOWER_SQUARE_TYPE, "attached": False},
    ]
    # F14 seen-only: enemy_lords=(5,) alone MUST NOT leak AI-lord assassin caps!
    orders_no_leak = fortress.plan_garrison_assignments(
        ranged_units=[101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        melee_units=[201, 202, 203],
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        wall_positions=[(205, 195)],
        enemy_lords=(5,),
    )
    no_leak_gates = [o for o in orders_no_leak if o.role == "gatehouse_guard"]
    assert len(no_leak_gates) == 1 and no_leak_gates[0].unit_ids == (201,)

    # Observed assassin threat -> requires 2 melee gatehouse guards!
    orders = fortress.plan_garrison_assignments(
        ranged_units=[101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        melee_units=[201, 202, 203],
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        wall_positions=[(205, 195)],
        assassin_threat=True,
    )
    assert all(o.stance == facts.USE_STAND_GROUND for o in orders)
    assert all(o.stance_command_code == facts.GCT_UNIT_STANCE for o in orders)
    gate_orders = [o for o in orders if o.role == "gatehouse_guard"]
    assert len(gate_orders) == 1
    assert gate_orders[0].unit_ids == (201, 202)
    assert gate_orders[0].destination == (200, 195)
    # Unattached tower 21 AND towers with omitted `attached` metadata MUST NOT receive garrison!
    towers_missing_meta = [
        {"id": 20, "tile": (195, 195), "type": facts.TOWER_ROUND_TYPE, "attached": True},
        {"id": 21, "tile": (230, 230), "type": facts.TOWER_SQUARE_TYPE, "attached": False},
        {"id": 22, "tile": (225, 195), "type": facts.TOWER_ROUND_TYPE},  # missing `attached`!
    ]
    orders_meta = fortress.plan_garrison_assignments(
        ranged_units=[101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        melee_units=[201, 202],
        gatehouses=[{"id": 10, "tile": (200, 195)}, {"id": 11, "tile": (210, 195)}],
        towers=towers_missing_meta,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        assassin_threat=True,  # quota 2 per gate, but only 2 melee -> 1 guard per gate round-robin!
    )
    meta_gates = {o.building_id: o.unit_ids for o in orders_meta if o.role == "gatehouse_guard"}
    # Round-robin: each gate receives 1 melee FIRST before any gate gets a 2nd defender!
    assert meta_gates[10][0] == 201 and meta_gates[11][0] == 202
    assert {o.building_id for o in orders_meta if o.role == "tower_garrison"} == {20}

    tower_ids = {o.building_id for o in orders if o.role == "tower_garrison"}
    assert tower_ids == {20}
    assert fortress.recommended_garrison_size((5,), tick=4000) >= 6

    # Lord-HP-scaled lordschutz thresholds
    healthy = fortress.lord_may_engage(150000, 150000, expected_damage=30000, active_enemies=1)
    assert healthy.allowed is True and healthy.required_hp_ratio == pytest.approx(0.50)

    wounded = fortress.lord_may_engage(90000, 150000, expected_damage=15000, active_enemies=3)
    assert wounded.required_hp_ratio > healthy.required_hp_ratio
    assert wounded.allowed is False

    critical = fortress.lord_may_engage(45000, 150000, expected_damage=1000)
    assert critical.allowed is False and critical.reason == "lord_hp_critical"


def test_elevation_advantage_matches_openshc_scatter_and_damage_formulas():
    # Level ground: 0% scatter, 1.0 hit rate, 1.0 damage, 1.0x exchange
    level = fortress.evaluate_elevation_advantage(8, 8)
    assert level.defender_scatter == 0.0
    assert level.attacker_scatter == 0.0
    assert level.defender_hit_rate == pytest.approx(1.0)
    assert level.exchange_multiplier == pytest.approx(1.0)

    # High wall (+90 terrain height above ground): downhill 0% scatter & 1.0 dmg;
    # uphill scatter = 135/300=45% & 1/3 dmg; scattered shots have honest residual hit rate > 0!
    high_wall = fortress.evaluate_elevation_advantage(98, 8)
    assert high_wall.defender_scatter == 0.0
    assert high_wall.attacker_scatter == pytest.approx(135 / 300)
    assert high_wall.attacker_unscattered_rate == pytest.approx(165 / 300)
    assert high_wall.attacker_hit_rate > high_wall.attacker_unscattered_rate
    assert high_wall.attacker_damage_mult == pytest.approx(1.0 / 3.0)
    assert high_wall.exchange_multiplier == pytest.approx(
        1.0 / (high_wall.attacker_hit_rate * (1 / 3))
    )

    # Round Tower on flat ground (`terrain=8, building=192`, total=200) vs attacker on ground (`8`):
    # Uphill scatter hits 280/300 cap, damage is 1/3, and honest residual hit keeps exchange realistic (< 45x)
    round_tower = fortress.evaluate_elevation_advantage(8, 8, defender_building_height=192)
    assert round_tower.defender_height == 200
    assert round_tower.defender_terrain_height == 8
    assert round_tower.defender_building_height == 192
    assert round_tower.defender_scatter == 0.0
    assert round_tower.attacker_scatter == pytest.approx(280 / 300)
    assert round_tower.attacker_unscattered_rate == pytest.approx(20 / 300)
    assert round_tower.attacker_hit_rate > round_tower.attacker_unscattered_rate
    assert 10.0 < round_tower.exchange_multiplier < 45.0

    # OpenSHC `prepareProjectileTarget.cpp:25,94` quirk: tower unit has `terrainOrClimbHeight=8`,
    # shooting at attacker on hill (`terrain=24, building=0`): defender sees scatter=(24-8)/300!
    tower_vs_hill = fortress.evaluate_elevation_advantage(8, 24, defender_building_height=192)
    assert tower_vs_hill.defender_scatter == pytest.approx(16 / 300)
    assert tower_vs_hill.defender_damage_mult == pytest.approx(1.0)
    assert tower_vs_hill.attacker_damage_mult == pytest.approx(1.0 / 3.0)

    # Ballista uphill damage penalty is 1/2, oil-carrying engineer is 1/20 (`processEntityDamageToUnit.cpp:328-337`)
    assert fortress.elevation_damage_multiplier(
        8, 100, shooter_unit=facts.BALLISTA
    ) == pytest.approx(0.5)
    assert fortress.elevation_damage_multiplier(
        8, 100, shooter_unit=facts.ARCHER, target_is_oil_engineer=True
    ) == pytest.approx(0.05)


# ---------------------------------------------------------------------------
# 3. Siege Pipeline, Boulder Reload, Euro F2 Gate & Workshop Balancing
# ---------------------------------------------------------------------------


def test_siege_ballistas_boulder_reload_and_shield_screening():
    # Tower ballistas only mount on attached unoccupied Square/Round/Defense towers
    towers = [
        {
            "id": 1,
            "tile": (200, 190),
            "type": facts.TOWER_ROUND_TYPE,
            "attached": True,
            "engine_type": 0,
        },
        {
            "id": 2,
            "tile": (210, 190),
            "type": facts.TOWER_ROUND_TYPE,
            "attached": False,
            "engine_type": 0,
        },
        {
            "id": 3,
            "tile": (190, 190),
            "type": facts.TOWER_SQUARE_TYPE,
            "attached": True,
            "engine_type": 1,
        },
    ]
    ballistas = siege.plan_tower_ballistas(towers, gold=120, threat_origin=(200, 120))
    assert [b.tower_id for b in ballistas] == [1]
    assert ballistas[0].tile == fortress.walkable_roof_tile((200, 190), facts.TOWER_ROUND_TYPE)
    assert ballistas[0].command_code == facts.GCT_SIEGE_TENT

    # Anti-siege target priority: Battering Ram (20k dmg) beats Archer, Shield (500 dmg), and Lord (50 dmg)!
    enemies = [
        {"nr": 1, "type": facts.LORD, "x": 200, "y": 170, "hp": 150000},
        {"nr": 2, "type": facts.PORTABLE_SHIELD, "x": 200, "y": 175, "hp": 10000},
        {"nr": 3, "type": facts.ARCHER, "x": 200, "y": 178, "hp": 10000},
        {"nr": 4, "type": facts.BATTERING_RAM, "x": 200, "y": 165, "hp": 150000},
        {"nr": 5, "type": facts.CATAPULT, "x": 200, "y": 150, "hp": 10000},
    ]
    best = siege.prioritize_ballista_target((200, 190), enemies, own_keep=(200, 210))
    assert best is not None and best.unit_id == 4 and best.bolt_damage == 20000

    # Boulder-reload tracking: < 10 stone refused; 10 stone reloads only 1 engine; 20 reloads both
    tracker = siege.SiegeAmmoTracker(reload_threshold=4)
    tracker.sync(
        [
            {"nr": 50, "type": facts.CATAPULT, "stone_ammo": 2},
            {"nr": 51, "type": facts.TREBUCHET, "stone_ammo": 0},
            {"nr": 52, "type": facts.CATAPULT, "stone_ammo": 18},
        ]
    )
    assert tracker.plan_reloads(stone_stock=9) == []
    one = tracker.plan_reloads(stone_stock=10)
    assert len(one) == 1 and one[0].target_id == 51 and one[0].command_code == 86
    two = tracker.plan_reloads(stone_stock=20)
    assert [o.target_id for o in two] == [51, 50]
    # Reserve pending reload stone cost until observed by sync()
    reserved = tracker.plan_reloads(stone_stock=15, reserve=True)
    assert [o.target_id for o in reserved] == [51]
    assert tracker.pending_stone_reserved == 10
    assert tracker.plan_reloads(stone_stock=15) == []  # 15 - 10 reserved = 5 < 10
    # Once sync() observes ammo increase on 51, reservation clears automatically!
    tracker.sync(
        [
            {"nr": 50, "type": facts.CATAPULT, "stone_ammo": 2},
            {"nr": 51, "type": facts.TREBUCHET, "stone_ammo": 20},
        ]
    )
    assert tracker.pending_stone_reserved == 0
    # Stale confirm_reload for an engine already removed by sync() MUST NOT raise KeyError!
    tracker.sync([{"nr": 50, "type": facts.CATAPULT, "stone_ammo": 2}])
    assert tracker.confirm_reload(51) == 0
    assert 51 not in tracker.ammo
    assert [o.target_id for o in tracker.plan_reloads(stone_stock=20)] == [50]

    # Missing `attached` metadata on tower is skipped by plan_tower_ballistas!
    assert (
        siege.plan_tower_ballistas(
            [{"id": 9, "tile": (200, 190), "type": facts.TOWER_ROUND_TYPE, "engine_type": 0}],
            gold=200,
            threat_origin=(200, 120),
        )
        == []
    )

    # Portable shield screening places shields between catapults and enemy towers
    screens = siege.plan_shield_screen(
        shield_ids=[70, 71],
        protected_tiles=[(200, 160), (206, 160)],
        enemy_shooters=[(200, 190)],
        lead_distance=2,
    )
    assert len(screens) == 2
    assert screens[0].destination == (200, 162)  # 2 tiles closer to shooter at y=190


def test_euro_f2_fairness_gate_and_workshop_switch_balancing():
    # Missing Stables / Armoury / Swords / Iron Armor MUST refuse Knight (28)!
    base_buildings = {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1, facts.STABLES_TYPE: 1}
    base_goods = {facts.WARE_RT["SWORDS"]: 4, facts.WARE_RT["IRON_ARMOR"]: 3}

    no_stables = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings={facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        goods=base_goods,
        gold=500,
        idle_peasants=5,
        available_horses=4,
    )
    assert no_stables.allowed is False and "stables" in no_stables.missing

    no_armoury = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings={facts.BARRACKS_TYPE: 1, facts.STABLES_TYPE: 1},
        goods=base_goods,
        gold=500,
        idle_peasants=5,
        available_horses=4,
    )
    assert no_armoury.allowed is False and "armoury" in no_armoury.missing

    no_swords = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods={facts.WARE_RT["IRON_ARMOR"]: 3},
        gold=500,
        idle_peasants=5,
        available_horses=4,
    )
    assert no_swords.allowed is False and f"weapon_{facts.WARE_RT['SWORDS']}" in no_swords.missing

    no_armor = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods={facts.WARE_RT["SWORDS"]: 3},
        gold=500,
        idle_peasants=5,
        available_horses=4,
    )
    assert no_armor.allowed is False and f"armor_{facts.WARE_RT['IRON_ARMOR']}" in no_armor.missing

    # Valid Knight with custom balance gold cost (60g instead of Vanilla 40g) -> max_trainable = min(4,3,2,150//60=2,5) = 2
    valid_knight = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods=base_goods,
        gold=150,
        idle_peasants=5,
        available_horses=2,
        gold_costs={facts.KNIGHT: 60},
    )
    assert valid_knight.allowed is True
    assert valid_knight.max_trainable == 2
    assert valid_knight.gold_cost == 60

    # Dynamic workshop weapon switching (`GCT_UNKNOWN_33 = 33`)
    workshops = [
        {"id": 1, "type": facts.FLETCHER_TYPE, "uid": 101, "producing": facts.WARE_RT["BOWS"]},
        {"id": 2, "type": facts.FLETCHER_TYPE, "uid": 102, "producing": facts.WARE_RT["BOWS"]},
        {"id": 3, "type": facts.BLACKSMITH_TYPE, "uid": 103, "producing": facts.WARE_RT["MACES"]},
        {"id": 4, "type": facts.BLACKSMITH_TYPE, "uid": 104, "producing": facts.WARE_RT["MACES"]},
    ]
    goods = {
        facts.WARE_RT["BOWS"]: 12,
        facts.WARE_RT["CROSSBOWS"]: 0,
        facts.WARE_RT["MACES"]: 10,
        facts.WARE_RT["SWORDS"]: 0,
        facts.WARE_RT["LEATHER_ARMOR"]: 6,
        facts.WARE_RT["IRON_ARMOR"]: 0,
    }
    target = {
        facts.WARE_RT["BOWS"]: 10,
        facts.WARE_RT["CROSSBOWS"]: 12,
        facts.WARE_RT["MACES"]: 10,
        facts.WARE_RT["SWORDS"]: 10,
        facts.WARE_RT["IRON_ARMOR"]: 8,
    }
    balance = siege.plan_workshop_switches(workshops, goods, target)
    switched_wares = {(sw.building_id, sw.to_ware, sw.command_code) for sw in balance.switches}
    assert (1, facts.WARE_RT["CROSSBOWS"], 33) in switched_wares
    assert (2, facts.WARE_RT["CROSSBOWS"], 33) in switched_wares
    assert (3, facts.WARE_RT["SWORDS"], 33) in switched_wares
    assert facts.WARE_RT["IRON_ARMOR"] in balance.armor_bottlenecks

    # Euro recruitable flag, pending recruitment subtraction, and scenario free-gold rules
    blocked_flag = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods=base_goods,
        gold=500,
        idle_peasants=5,
        available_horses=4,
        euro_recruitable={facts.KNIGHT: False},
    )
    assert blocked_flag.allowed is False and "euro_not_recruitable" in blocked_flag.missing

    # Subtract pending recruits from weapons, armor, gold, horses, peasants
    after_pending = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods=base_goods,  # 4 swords, 3 armor
        gold=150,
        idle_peasants=5,
        available_horses=3,
        pending_recruits={facts.KNIGHT: 2},  # reserves 2 swords, 2 armor, 80g, 2 horses, 2 peasants
    )
    assert after_pending.allowed is True and after_pending.max_trainable == 1
    exhausted_pending = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods=base_goods,
        gold=150,
        idle_peasants=5,
        available_horses=2,
        pending_recruits={facts.KNIGHT: 2},
    )
    assert exhausted_pending.allowed is False and "horses" in exhausted_pending.missing

    # Scenario gold rule (`IsEuroUnitRecruitableUnk.cpp:21`): non-solitary with skirmish_troops_cost_gold=False -> 0 gold!
    free_gold_scenario = siege.check_euro_recruit_gate(
        facts.KNIGHT,
        buildings=base_buildings,
        goods=base_goods,
        gold=0,
        idle_peasants=5,
        available_horses=2,
        skirmish_troops_cost_gold=False,
        solitary_mode=False,
    )
    assert free_gold_scenario.allowed is True and free_gold_scenario.gold_cost == 0

    # Workshop permission flags + non-zero UID requirement (`uid == 0` refused!)
    ws_zero_uid = [
        {"id": 1, "type": facts.FLETCHER_TYPE, "uid": 0, "producing": facts.WARE_RT["BOWS"]},
        {"id": 2, "type": facts.FLETCHER_TYPE, "uid": 202, "producing": facts.WARE_RT["BOWS"]},
    ]
    no_xbow_perm = siege.plan_workshop_switches(
        ws_zero_uid,
        goods={facts.WARE_RT["BOWS"]: 12, facts.WARE_RT["CROSSBOWS"]: 0},
        target_stock={facts.WARE_RT["BOWS"]: 10, facts.WARE_RT["CROSSBOWS"]: 12},
        producible_weapons={facts.WARE_RT["CROSSBOWS"]: False},
    )
    assert no_xbow_perm.switches == ()
    with_xbow_perm = siege.plan_workshop_switches(
        ws_zero_uid,
        goods={facts.WARE_RT["BOWS"]: 12, facts.WARE_RT["CROSSBOWS"]: 0},
        target_stock={facts.WARE_RT["BOWS"]: 10, facts.WARE_RT["CROSSBOWS"]: 12},
    )
    # Only workshop #2 (uid 202 > 0) is switched; workshop #1 (uid == 0) is refused!
    assert [sw.building_id for sw in with_xbow_perm.switches] == [2]
    assert all(sw.uid > 0 for sw in with_xbow_perm.switches)


# ---------------------------------------------------------------------------
# 4. Tactical Micro: Focus-Fire, Horse-Archer Kiting & Anti-Projectile Weave
# ---------------------------------------------------------------------------


def test_focus_fire_finishes_wounded_and_prevents_overkill():
    enemies = [
        {"nr": 1, "type": facts.SLAVE, "x": 200, "y": 190, "hp": 6000},
        {"nr": 2, "type": facts.CROSSBOWMAN, "x": 200, "y": 185, "hp": 15000},
        {
            "nr": 3,
            "type": facts.CROSSBOWMAN,
            "x": 200,
            "y": 184,
            "hp": 1200,
        },  # wounded 1-shot kill!
    ]
    best = tactics.select_focus_fire_target((200, 200), facts.ARAB_ARCHER, enemies)
    assert best is not None and best.unit_id == 3

    # 3 archers: 1st kills wounded #3 (1500 dmg >= 1200 hp), remaining 2 spill onto healthy crossbowman #2!
    shooters = [
        {"nr": 10, "type": facts.ARAB_ARCHER, "x": 200, "y": 200},
        {"nr": 11, "type": facts.ARAB_ARCHER, "x": 201, "y": 200},
        {"nr": 12, "type": facts.ARAB_ARCHER, "x": 202, "y": 200},
    ]
    assigned = tactics.assign_focus_fire(shooters, enemies)
    assert assigned[10] == 3
    assert assigned[11] == 2 and assigned[12] == 2

    # Excess shooters MUST NOT be reallocated onto an already-overkilled sole target!
    only_wounded = [{"nr": 3, "type": facts.CROSSBOWMAN, "x": 200, "y": 184, "hp": 1200}]
    no_overkill = tactics.assign_focus_fire(shooters, only_wounded)
    assert no_overkill == {10: 3}


def test_horse_archer_kiting_and_anti_projectile_zigzag_weave():
    # Pursuer at 8 tiles (< min_safe_range=16): MUST kite directly away!
    kite_close = tactics.horse_archer_kite_step(
        unit_id=40,
        unit_pos=(200, 200),
        enemies=[{"nr": 9, "type": facts.SWORDSMAN, "x": 200, "y": 192, "hp": 25000}],
    )
    assert kite_close.action == "kite_back"
    assert kite_close.destination[1] > 200  # moved south, away from north swordsman!

    # Optimal range (30 tiles): circle-strafe sideways while maintaining standoff
    kite_mid = tactics.horse_archer_kite_step(
        unit_id=40,
        unit_pos=(200, 200),
        enemies=[{"nr": 9, "type": facts.SWORDSMAN, "x": 200, "y": 170, "hp": 25000}],
    )
    assert kite_mid.action == "circle_strafe"
    assert kite_mid.destination[0] != 200

    # Far enemy (80 tiles > max_fire_range=50): advance into firing band
    kite_far = tactics.horse_archer_kite_step(
        unit_id=40,
        unit_pos=(200, 200),
        enemies=[{"nr": 9, "type": facts.SWORDSMAN, "x": 200, "y": 120, "hp": 25000}],
    )
    assert kite_far.action == "advance_to_range"
    assert kite_far.destination[1] < 200

    # Anti-Crossbow & Tower-Ballista zig-zag weave
    threats = [
        {"type": facts.CROSSBOWMAN, "x": 200, "y": 175},
        {"type": facts.BALLISTA, "x": 205, "y": 165},
    ]
    weave_plan = tactics.plan_anti_projectile_weave(
        start=(200, 210),
        goal=(200, 180),
        threats=threats,
        leg_tiles=2,
        max_waypoints=10,
    )
    assert weave_plan.rally_command_code == facts.GCT_UNIT_EXTEND_RALLY_POINT
    assert 3 <= len(weave_plan.waypoints) <= facts.MAX_RALLY_POINTS
    assert facts.BALLISTA in weave_plan.active_threats
    assert facts.CROSSBOWMAN in weave_plan.active_threats
    # Verify alternating lateral oscillation across the x=200 line (defeating linear lead-aim)
    xs = [pt[0] for pt in weave_plan.waypoints[:-1]]
    assert any(x > 200 for x in xs) and any(x < 200 for x in xs)
    # Verify initial move + rally slots match addRallyPoint.cpp:8 (slot 0 + slots 1..9 <= 10!)
    assert weave_plan.initial_move == weave_plan.waypoints[0]
    assert weave_plan.rally_extensions == weave_plan.waypoints[1:]
    assert weave_plan.rally_start_step == 1
    assert weave_plan.rally_start_step + len(weave_plan.rally_extensions) <= facts.MAX_RALLY_POINTS

    # Occupied rally slots (e.g. 4 already queued) cap remaining extensions at 6 starting at step 4
    appended = tactics.plan_anti_projectile_weave(
        start=(200, 210),
        goal=(200, 180),
        threats=threats,
        leg_tiles=2,
        occupied_rally_slots=4,
    )
    assert appended.initial_move is None
    assert appended.rally_start_step == 4
    assert len(appended.waypoints) == len(appended.rally_extensions) <= 6
    assert appended.rally_start_step + len(appended.rally_extensions) <= facts.MAX_RALLY_POINTS

    # Blocked final destination MUST be rejected (empty waypoints)!
    blocked_goal = tactics.plan_anti_projectile_weave(
        start=(200, 210),
        goal=(200, 180),
        threats=threats,
        blocked={(200, 180)},
    )
    assert blocked_goal.waypoints == ()

    # Starting OUTSIDE firing arc on a straight route entering the arc MUST weave, not walk straight!
    entering_arc = tactics.plan_anti_projectile_weave(
        start=(200, 270),  # 95 tiles from xbow at (200, 175) -> outside 54-tile range!
        goal=(200, 190),  # 15 tiles from xbow -> inside firing arc!
        threats=[{"type": facts.CROSSBOWMAN, "x": 200, "y": 175}],
        leg_tiles=2,
    )
    assert facts.CROSSBOWMAN in entering_arc.active_threats
    assert len(entering_arc.waypoints) >= 3
    assert any(pt[0] != 200 for pt in entering_arc.waypoints)


# ---------------------------------------------------------------------------
# 5. 2v2 Team Coordination & 4-Corner FFA Strategy
# ---------------------------------------------------------------------------


def test_2v2_eta_relief_hammer_anvil_and_f3_tribute():
    teams = {1: 1, 2: 1, 3: 2, 4: 2}
    keeps = {1: (120, 200), 2: (200, 280), 3: (280, 200), 4: (200, 120)}
    my_units = [
        {"nr": 10, "type": facts.KNIGHT, "x": 195, "y": 270},
        {"nr": 11, "type": facts.HORSE_ARCHER, "x": 198, "y": 272},
        {"nr": 12, "type": facts.ARAB_ARCHER, "x": 200, "y": 275},
        {"nr": 13, "type": facts.ARAB_SWORDSMAN, "x": 202, "y": 276},
        {"nr": 14, "type": facts.ARAB_SWORDSMAN, "x": 204, "y": 276},
    ]
    enemy_bands = [
        {
            "centre": (155, 195),
            "heads_for": 1,
            "kinds": {facts.ARAB_SWORDSMAN: 8},
            "pace": 16.0,
        }
    ]
    # Proactive relief: includes fast cavalry & ranged interceptors!
    relief = diplomacy.plan_ally_relief(
        me=2,
        my_keep=keeps[2],
        teams=teams,
        keeps=keeps,
        my_units=my_units,
        enemy_bands=enemy_bands,
        ally_defense_power={1: 2.0},
    )
    assert len(relief) == 1
    assert relief[0].ally_slot == 1
    assert relief[0].includes_cavalry is True
    assert relief[0].includes_ranged is True
    assert relief[0].our_eta < 2500.0
    # Own lord in lethal danger suppresses outbound ally relief
    assert (
        diplomacy.plan_ally_relief(
            me=2,
            my_keep=keeps[2],
            teams=teams,
            keeps=keeps,
            my_units=my_units,
            enemy_bands=enemy_bands,
            ally_defense_power={1: 2.0},
            own_lord_in_danger=True,
        )
        == []
    )

    # Hammer & Anvil pinning: ally pins from west -> our flank hits opposite/off-axis (>= 90 deg)
    pin = diplomacy.plan_hammer_and_anvil(
        our_force_pos=(260, 240),
        target_enemy=3,
        enemy_keep=(280, 200),
        ally_slot=1,
        ally_force_pos=(230, 200),
        ally_engaged=True,
    )
    assert pin.launch_now is True and pin.wait_ticks == 0
    angle_diff = abs(pin.hammer_angle_deg - pin.anvil_angle_deg) % 360.0
    assert min(angle_diff, 360.0 - angle_diff) >= 90.0

    # Sync hold when our fast hammer would arrive much earlier than ally's anvil
    hold = diplomacy.plan_hammer_and_anvil(
        our_force_pos=(290, 220),
        target_enemy=3,
        enemy_keep=(280, 200),
        ally_slot=1,
        ally_force_pos=(150, 200),
        ally_engaged=False,
        our_pace=10.0,
        ally_pace=16.0,
    )
    assert hold.launch_now is False and hold.wait_ticks > 0

    # F3 resource transfers: allow verified ally (slot 1), REFUSE enemy (slot 3) & FFA solo!
    tribute = diplomacy.plan_allied_tribute(
        sender_slot=2,
        teams=teams,
        sender_goods={facts.WARE_RT["GOLD"]: 800},
        requests=[
            {"to": 3, "ware": facts.WARE_RT["GOLD"], "amount": 200, "urgency": 5.0},
            {"to": 1, "ware": facts.WARE_RT["GOLD"], "amount": 300, "urgency": 2.0},
        ],
        reserves={facts.WARE_RT["GOLD"]: 400},
    )
    by_target = {d.receiver_slot: d for d in tribute}
    assert by_target[3].allowed is False and "f3" in by_target[3].reason
    assert (
        by_target[1].allowed is True
        and by_target[1].amount == 300
        and by_target[1].command_code == 113
    )

    ffa_refusal = diplomacy.validate_f3_allied_transfer(
        sender_slot=1,
        receiver_slot=2,
        teams={1: 0, 2: 0},
        ware=facts.WARE_RT["GOLD"],
        amount=100,
        sender_stock=500,
    )
    assert ffa_refusal.allowed is False and "f3" in ffa_refusal.reason

    # situation.py:399 omits acting seat from `teams` dict -> works via `my_team` or `allies`!
    sit_teams = {1: 1, 3: 2, 4: 2}  # seat 2 omitted!
    assert diplomacy.is_verified_ally(2, 1, sit_teams, my_team=1) is True
    assert diplomacy.is_verified_ally(2, 1, sit_teams, allies=[1]) is True
    assert diplomacy.is_verified_ally(2, 3, sit_teams, my_team=1) is False
    # Solo team 0 is STILL rejected even if passed in `allies`!
    assert diplomacy.is_verified_ally(2, 1, {1: 0, 3: 0}, allies=[1]) is False

    # Observed enemy band `ticks` is used verbatim, AND friendly ETA is to the SELECTED INTERCEPT POINT!
    knight_at_ally_keep = [{"nr": 50, "type": facts.KNIGHT, "x": 120, "y": 200}]
    band_with_ticks = [
        {
            "centre": (
                180,
                200,
            ),  # intercept = round(120*0.65 + 180*0.35) = (141, 200) -> 21 tiles from knight!
            "heads_for": 1,
            "ticks": 315,
            "kinds": {facts.ARAB_SWORDSMAN: 6},
        }
    ]
    sit_relief = diplomacy.plan_ally_relief(
        me=2,
        my_keep=keeps[2],
        teams=sit_teams,
        my_team=1,
        keeps=keeps,
        my_units=knight_at_ally_keep,
        enemy_bands=band_with_ticks,
        ally_defense_power={1: 0.0},
    )
    assert len(sit_relief) == 1
    assert sit_relief[0].enemy_eta == pytest.approx(315.0)
    assert sit_relief[0].intercept_tile == (141, 200)
    # Knight is 21 tiles from intercept (141, 200) -> ETA must be > 0 (never 0.0!)
    assert sit_relief[0].our_eta == pytest.approx(21.0 * facts.PACE[facts.KNIGHT])
    assert sit_relief[0].our_eta > 0.0


def test_4_corner_ffa_boomer_scoring_sandwich_lock_and_wounded_lord_snipe():
    my_keep = (120, 200)
    # Slot 2: heavy bunker neighbor; Slot 3: unchecked passive boomer; Slot 4: active neighbor
    opponents = [
        diplomacy.FfaOpponentState(
            slot=2,
            keep=(200, 120),
            visible_army=45.0,
            fortification_score=65.0,
            visible_economy=20.0,
            lord_hp=150000,
            lord_max_hp=150000,
            ticks_since_combat=200,
            approaching_us=True,
        ),
        diplomacy.FfaOpponentState(
            slot=3,
            keep=(280, 200),
            visible_army=12.0,
            fortification_score=4.0,
            visible_economy=55.0,
            lord_hp=150000,
            lord_max_hp=150000,
            ticks_since_combat=4000,
            approaching_us=False,
        ),
        diplomacy.FfaOpponentState(
            slot=4,
            keep=(200, 280),
            visible_army=22.0,
            fortification_score=18.0,
            visible_economy=25.0,
            lord_hp=145000,
            lord_max_hp=150000,
            ticks_since_combat=300,
            approaching_us=True,
        ),
    ]

    # Boomer (slot 3) MUST outscore the heavily fortified bunker (slot 2)!
    scored = diplomacy.score_ffa_targets(my_keep, opponents, our_army_power=25.0)
    assert scored[0].slot == 3
    assert scored[0].boomer_urgency > scored[-1].boomer_urgency
    assert scored[-1].slot == 2 and scored[-1].bunker_penalty > 20.0

    # Sandwiched between active north (slot 2) & south (slot 4) neighbors -> castle-first lock!
    sandwich = diplomacy.evaluate_ffa_sandwich(my_keep, opponents)
    assert sandwich.sandwiched is True
    assert sandwich.castle_first_lock is True
    assert sandwich.suppress_offense is True
    assert set(sandwich.active_neighbors) == {2, 4}

    # Only 1 active neighbor -> no sandwich lock
    calm = [opponents[0], opponents[1]]
    assert diplomacy.evaluate_ffa_sandwich(my_keep, calm).sandwiched is False

    # Opportunistic wounded-lord snipe: slot 4 lord dropped to 28% HP after a fight!
    wounded_opponents = [
        opponents[0],
        opponents[1],
        diplomacy.FfaOpponentState(
            slot=4,
            keep=(200, 280),
            visible_army=4.0,
            fortification_score=5.0,
            visible_economy=25.0,
            lord_hp=42000,
            lord_max_hp=150000,
            ticks_since_combat=50,
            approaching_us=False,
        ),
    ]
    snipe = diplomacy.detect_wounded_lord_snipe(
        strike_origin=my_keep,
        available_strike_power=16.0,
        opponents=wounded_opponents,
    )
    assert snipe is not None
    assert snipe.target_slot == 4
    assert snipe.execute is True
    assert snipe.lord_hp_ratio == pytest.approx(0.28)
    # Insufficient force refuses suicide snipe
    weak_snipe = diplomacy.detect_wounded_lord_snipe(
        strike_origin=my_keep,
        available_strike_power=2.0,
        opponents=wounded_opponents,
    )
    assert weak_snipe is not None and weak_snipe.execute is False


# ---------------------------------------------------------------------------
# 6. Architecture & Hygiene: 100% stdlib, singleton facts, no C:\Users, no poke
# ---------------------------------------------------------------------------


def test_phase4_modules_are_stdlib_only_clean_and_share_singleton_facts():
    assert fortress.facts is siege.facts is tactics.facts is diplomacy.facts is facts
    stdlib = sys.stdlib_module_names
    for name in ("fortress.py", "siege.py", "tactics.py", "diplomacy.py"):
        path = ROOT / "ai" / "brain" / name
        src = path.read_text(encoding="utf-8")
        assert "C:\\Users\\" not in src and "C:/Users/" not in src
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] in stdlib, (
                        f"non-stdlib import in {name}: {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] in stdlib, (
                    f"non-stdlib import in {name}: {node.module}"
                )
            elif isinstance(node, ast.Dict):
                for k in node.keys:
                    assert not (isinstance(k, ast.Constant) and k.value == "poke")
    assert math.isfinite(fortress.evaluate_elevation_advantage(192, 0).exchange_multiplier)


# ---------------------------------------------------------------------------
# 7. P0 #3 Production Integration: army.py & run.py End-to-End Planner Wiring
# ---------------------------------------------------------------------------


def test_production_integration_army_and_run_invoke_phase4_planners_end_to_end():
    army = _loader.load_file("samurai_army", str(ROOT / "ai" / "brain" / "army.py"))
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))

    # --- A. army.Council: Lord safety threshold, FFA scoring/sandwich, 2v2 proactive relief ---
    council = army.Council()
    full_lord = army.FIGHT["health"][army.LORD]
    base_keeps = {1: (120, 200), 2: (200, 280), 3: (280, 200), 4: (200, 120)}

    # 1. Wounded Lord (60% HP) with 2 enemies -> fortress.lord_may_engage refuses risky fight!
    wounded_pic = {
        "me": 2,
        "tick": 1200,
        "blind": False,
        "team": 1,
        "teams": {1: 1, 3: 2, 4: 3},  # seat 2 omitted as in situation.py:399!
        "allies": [1],
        "enemies": [3, 4],
        "home": base_keeps[2],
        "keeps": base_keeps,
        "army": {"melee": [101, 102], "ranged": [201, 202], "raiders": []},
        "positions": {101: (200, 278), 102: (202, 278), 201: (200, 280), 202: (201, 280)},
        "kinds": {
            101: army.ARAB_SWORDSMAN,
            102: army.ARAB_SWORDSMAN,
            201: army.ARAB_ARCHER,
            202: army.ARAB_ARCHER,
        },
        "idle": [101, 102, 201, 202],
        "at_ease": [101, 102, 201, 202],
        "threats": {
            2: [{"nr": 900, "owner": 3, "type": army.LORD, "x": 200, "y": 276}],
        },
        "hostile": {900: (200, 276)},
        "hostile_kinds": {900: army.LORD},
        "lord_unit": {
            "nr": 1,
            "owner": 2,
            "type": army.LORD,
            "x": 200,
            "y": 280,
            "health": int(full_lord * 0.60),
        },
        "lords_health": {2: int(full_lord * 0.60), 3: int(full_lord * 0.15)},
        "bands": [],
        "defence": {3: 45, 4: 5},
        "field": {3: 10, 4: 2},
        "approaching": {3: 10, 4: 0},
        "ffa_meta": {
            3: {
                "visible_army": 45.0,
                "fortification_score": 60.0,
                "visible_economy": 18.0,
                "ticks_since_combat": 100,
                "approaching_us": True,
            },
            4: {
                "visible_army": 8.0,
                "fortification_score": 2.0,
                "visible_economy": 55.0,
                "ticks_since_combat": 3600,
                "approaching_us": False,
            },
        },
    }
    council.decide(wounded_pic)
    assert council.lord_safety is not None
    assert council.lord_safety.required_hp_ratio > army.LORD_KEEPS
    assert council.lord_safety.allowed is False
    # Multi-enemy decide() populated ffa_ranking: passive boomer (slot 4) outranks bunker (slot 3)!
    assert [r.slot for r in council.ffa_ranking] == [4, 3]
    assert council.sandwich is not None

    # 2. Critically wounded Lord (< 35% HP) triggers _lord_in_danger even against a single foe!
    crit_pic = dict(
        wounded_pic,
        lord_unit={
            "nr": 1,
            "owner": 2,
            "type": army.LORD,
            "x": 200,
            "y": 280,
            "health": int(full_lord * 0.25),
        },
        threats={2: [{"nr": 901, "owner": 3, "type": army.SLAVE, "x": 200, "y": 276}]},
        hostile={901: (200, 276)},
        hostile_kinds={901: army.SLAVE},
    )
    assert council._lord_in_danger(crit_pic) is True

    # 3. 2v2 proactive relief hook invokes diplomacy.plan_ally_relief and dispatches to intercept tile!
    relief_council = army.Council()
    relief_pic = {
        "me": 2,
        "tick": 1400,
        "blind": False,
        "team": 1,
        "teams": {1: 1, 3: 2, 4: 2},  # seat 2 omitted!
        "allies": [1],
        "enemies": [3, 4],
        "home": base_keeps[2],
        "keeps": base_keeps,
        "army": {"melee": [101, 102, 103], "ranged": [201], "raiders": []},
        "positions": {101: (198, 278), 102: (200, 278), 103: (202, 278), 201: (200, 280)},
        "kinds": {
            101: facts.KNIGHT,
            102: army.ARAB_SWORDSMAN,
            103: army.ARAB_SWORDSMAN,
            201: army.ARAB_ARCHER,
        },
        "idle": [101, 102, 103, 201],
        "at_ease": [101, 102, 103, 201],
        "threats": {1: [], 2: []},
        "hostile": {},
        "hostile_kinds": {},
        "guards": {1: 0},
        "guard_kinds": {1: {}},
        "bands": [
            {
                "owner": 3,
                "units": [701, 702, 703, 704, 705, 706],
                "kinds": {army.ARAB_SWORDSMAN: 6},
                "centre": (170, 200),
                "tiles": {701: (170, 200)},
                "walks": True,
                "heads_for": 1,
                "ticks": 280,
                "at_her_keep": False,
                "reaches_her": False,
                "comes": False,
            }
        ],
    }
    relief_orders = relief_council.decide(relief_pic)
    assert len(relief_council.relief_plans) == 1
    assert relief_council.relief_plans[0].ally_slot == 1
    assert relief_council.relief_plans[0].enemy_eta == pytest.approx(280.0)
    help_orders = [o for o in relief_orders if o["mode"] == "help"]
    assert len(help_orders) == 1
    assert help_orders[0]["to"] == relief_council.relief_plans[0].intercept_tile

    # --- B. run.Player: Euro gate, siege reload, fortress garrison, focus-fire, F3 tribute ---
    sent_cmds: list[list[dict]] = []

    def fake_send(cmds):
        sent_cmds.append(cmds)
        out = []
        for cmd in cmds:
            if "werbe" in cmd:
                out.append("WERBE Tick 1500: Typ 28 in Gebaeude 0 - abgesetzt=true")
            elif "reloadSiege" in cmd:
                out.append("RELOADSIEGE Tick 1500: Ziel 50 Modus 0 (Stein 25) - abgesetzt=true")
            elif "stance" in cmd:
                out.append("STANCE Tick 1500: Haltung 0 fuer 1 Trupp(s) [1] - abgesetzt=true")
            elif "sendGoods" in cmd:
                out.append(
                    "SENDGOODS Tick 1500: Spieler 2 -> Verbuendeter 1 Ware 15 Menge 200 - abgesetzt=true"
                )
            elif "wegtest" in cmd:
                nr = cmd["wegtest"]["nr"]
                out.append(f"WEGTEST {nr}: 1")
            elif "peek" in cmd:
                out.append(f"PEEK 0x{cmd['peek']:08X}: 00000000")
            elif "angriff" in cmd:
                out.append("ANGRIFF eingereiht Tick 1500: 1 Einheiten, Schlange 1")
        return out

    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate(
            (
                *run.PLAN,
                *run.COMFORTS,
                *run.SAFETY,
                *run.STORES,
            )
        )
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)
    player._allies = (1,)

    rt_pic = {
        "me": 2,
        "tick": 1500,
        "team": 1,
        "teams": {1: 1, 3: 2},
        "allies": [1],
        "enemies": [3],
        "home": (200, 215),
        "keeps": {1: (120, 200), 2: (200, 215), 3: (200, 140)},
        "gold": 500,
        "stone": 25,
        "idle_peasants": 5,
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {
            facts.WARE_RT["GOLD"]: 500,
            facts.WARE_RT["SWORDS"]: 4,
            facts.WARE_RT["IRON_ARMOR"]: 4,
        },
        "units": {facts.ARAB_ARCHER: 3},
        "army": {"melee": [201, 202], "ranged": [101, 102, 103], "raiders": []},
        "positions": {
            101: (200, 200),
            102: (201, 200),
            103: (202, 200),
            201: (200, 205),
            202: (201, 205),
        },
        "kinds": {
            101: facts.ARAB_ARCHER,
            102: facts.ARAB_ARCHER,
            103: facts.ARAB_ARCHER,
            201: facts.ARAB_SWORDSMAN,
            202: facts.ARAB_SWORDSMAN,
        },
        "hostile": {801: (200, 185), 802: (200, 184)},
        "hostile_kinds": {801: facts.CROSSBOWMAN, 802: facts.CROSSBOWMAN},
        "hostile_health": {801: 15000, 802: 1200},
        "siege_engines": [
            {"nr": 50, "type": facts.CATAPULT, "stone_ammo": 1},
            {"nr": 51, "type": facts.TREBUCHET, "stone_ammo": 18},
        ],
    }

    # 1. Euro recruit gate: missing Stables refuses Knight without calling bridge!
    taken_blocked, gate_blocked = player.recruit_euro(
        1500, rt_pic, facts.KNIGHT, count=2, available_horses=2
    )
    assert (
        taken_blocked == 0 and gate_blocked.allowed is False and "stables" in gate_blocked.missing
    )
    assert sent_cmds == []

    # Add Stables -> Knight allowed, werbe queued, pending count recorded!
    rt_pic["buildings"][facts.STABLES_TYPE] = 1
    taken_ok, gate_ok = player.recruit_euro(1500, rt_pic, facts.KNIGHT, count=2, available_horses=2)
    assert taken_ok == 2 and gate_ok.allowed is True
    assert player.euro_pending[facts.KNIGHT] == 2
    assert any("werbe" in c for batch in sent_cmds for c in batch)

    # 2. Siege reload: low-ammo catapult 50 gets reloadSiege and reserves 10 stone!
    reloaded = player.reload_siege_engines(1500, rt_pic)
    assert [o.target_id for o in reloaded] == [50]
    assert player.siege_tracker.pending_stone_reserved == 10
    assert any(c.get("reloadSiege") == {"unit": 50} for batch in sent_cmds for c in batch)
    # Second call before ammo increases does NOT double-reload engine 50!
    assert player.reload_siege_engines(1501, rt_pic) == []

    # 3. Fortress garrison: emits stand-ground stance + moves for gates & attached towers only!
    g_orders = player.garrison_fortifications(
        1500,
        rt_pic,
        gatehouses=[{"id": 10, "tile": (200, 195)}],
        towers=[
            {"id": 20, "tile": (195, 195), "type": facts.TOWER_ROUND_TYPE, "attached": True},
            {"id": 21, "tile": (220, 195), "type": facts.TOWER_ROUND_TYPE},  # missing attached!
        ],
    )
    assert any(o.role == "gatehouse_guard" for o in g_orders)
    assert {o.building_id for o in g_orders if o.role == "tower_garrison"} == {20}
    assert any("stance" in c for batch in sent_cmds for c in batch)

    # 4. Ranged focus-fire: 1 archer finishes wounded #802 (1200 HP), 2 spill onto healthy #801!
    ff_map = player.focus_fire_ranged(1500, rt_pic)
    assert ff_map == {101: 802, 102: 801, 103: 801}
    attack_targets = {
        c["angriff"]["ziel"]
        for batch in sent_cmds
        for c in batch
        if "angriff" in c and "ziel" in c["angriff"]
    }
    assert attack_targets == {801, 802}

    # 5. Allied F3 tribute: refuses enemy seat 3, sends gold ONLY to verified ally seat 1!
    decisions, sent_tribute = player.send_allied_tribute(
        1500,
        rt_pic,
        requests=[
            {"to": 3, "ware": facts.WARE_RT["GOLD"], "amount": 200, "urgency": 9.0},
            {"to": 1, "ware": facts.WARE_RT["GOLD"], "amount": 200, "urgency": 1.0},
        ],
        reserves={facts.WARE_RT["GOLD"]: 200},
    )
    assert len(decisions) == 2
    assert [d.receiver_slot for d in sent_tribute] == [1]
    send_goods_cmds = [c["sendGoods"] for batch in sent_cmds for c in batch if "sendGoods" in c]
    assert send_goods_cmds == [{"to": 1, "ware": facts.WARE_RT["GOLD"], "amount": 200}]


def test_euro_pending_reservations_clear_on_observed_recruitment():
    """P1 #2: After an Euro archer is recruited and observed (armory weapon drops OR unit spawns),
    a second affordable archer MUST NOT be falsely refused."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sent: list[list[dict]] = []

    def fake_send(cmds):
        sent.append(cmds)
        return ["WERBE Tick 1500: Typ 22 in Gebaeude 0 - abgesetzt=true" for _ in cmds]

    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)

    pic_t0 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {facts.WARE_RT["BOWS"]: 2, facts.WARE_RT["GOLD"]: 200},
        "gold": 200,
        "idle_peasants": 5,
        "units": {facts.ARCHER: 0},
    }
    # 1st archer at tick 1500 succeeds -> reserves 1 bow while tick stays 1500
    taken1, gate1 = player.recruit_euro(1500, pic_t0, facts.ARCHER, count=1)
    assert taken1 == 1 and gate1.allowed is True
    assert player.euro_pending == {facts.ARCHER: 1}

    # Same tick (unobserved): requesting 2 only allows 1 because 1 bow is still reserved!
    taken_same, gate_same = player.recruit_euro(1500, pic_t0, facts.ARCHER, count=2)
    assert taken_same == 1 and gate_same.max_trainable == 1
    assert player.euro_pending == {facts.ARCHER: 2}

    # Next tick 1505: armory bows dropped 2 -> 0 (both consumed by game) AND fletcher made 1 fresh bow -> wait:
    # Start fresh player for crisp 2-bow -> 1-bow -> 2nd archer proof:
    player2 = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player2.slot = 2
    player2.hands = hands.Hands(fake_send, 2)
    t1, _ = player2.recruit_euro(1500, pic_t0, facts.ARCHER, count=1)
    assert t1 == 1 and player2.euro_pending == {facts.ARCHER: 1}
    # Tick 1505: game deducted 1 bow from armory -> 1 bow left, 0 archers visible yet -> 2nd archer MUST succeed!
    pic_t5 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {facts.WARE_RT["BOWS"]: 1, facts.WARE_RT["GOLD"]: 188},
        "gold": 188,
        "idle_peasants": 4,
        "units": {facts.ARCHER: 0},
    }
    t2, g2 = player2.recruit_euro(1505, pic_t5, facts.ARCHER, count=1)
    assert t2 == 1 and g2.allowed is True and g2.max_trainable == 1
    # Tick 1545: archer spawned (units[ARCHER] rose 0 -> 1) and fletcher made another bow -> 3rd archer MUST succeed!
    pic_t45 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {facts.WARE_RT["BOWS"]: 1, facts.WARE_RT["GOLD"]: 176},
        "gold": 176,
        "idle_peasants": 3,
        "units": {facts.ARCHER: 1},
    }
    t3, g3 = player2.recruit_euro(1545, pic_t45, facts.ARCHER, count=1)
    assert t3 == 1 and g3.allowed is True
    # Tick 1545 + RECRUIT_SHOWN_WITHIN: expired reservation clears even if counts never changed!
    pic_late = dict(pic_t45)
    t4, g4 = player2.recruit_euro(1545 + run.RECRUIT_SHOWN_WITHIN, pic_late, facts.ARCHER, count=1)
    assert t4 == 1 and g4.allowed is True


def test_weave_march_dispatches_initial_move_and_all_rally_extensions():
    """P1 #3: Hands.weave_march sends initial_move FIRST (slot 0) followed by rally_extensions
    via rally_extend starting at rally_start_step so ALL 10 planned waypoints execute cleanly."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sent: list[list[dict]] = []

    def fake_send(cmds):
        sent.append(cmds)
        out = []
        for cmd in cmds:
            if "wegtest" in cmd:
                out.append(f"WEGTEST {cmd['wegtest']['nr']}: 1")
            elif "angriff" in cmd:
                out.append("ANGRIFF eingereiht Tick 200: 2 Einheiten, Schlange 1")
            elif "rallyExtend" in cmd:
                out.append("RALLYEXTEND Tick 200: Wegpunkte - abgesetzt=true")
        return out

    h = hands.Hands(fake_send, 2)
    threats = [{"type": facts.CROSSBOWMAN, "x": 200, "y": 170}]

    # 1. Full 10-waypoint weave with occupied_rally_slots == 0: ALL 10 points must be dispatched!
    plan10 = tactics.plan_kiting_weave(
        start=(200, 210),
        goal=(200, 175),
        threats=threats,
        leg_tiles=2,
        max_waypoints=10,
        occupied_rally_slots=0,
    )
    assert len(plan10.waypoints) == 10
    assert plan10.initial_move == plan10.waypoints[0]
    assert len(plan10.rally_extensions) == 9
    assert plan10.rally_start_step == 1

    assert h.weave_march([101, 102], plan10) is True
    move_cmds = [c["angriff"] for batch in sent for c in batch if "angriff" in c]
    rally_cmds = [c["rallyExtend"] for batch in sent for c in batch if "rallyExtend" in c]
    assert len(move_cmds) == 1
    assert move_cmds[0]["einheiten"] == [101, 102]
    assert move_cmds[0]["lauf"] == list(plan10.initial_move)
    assert move_cmds[0].get("wieKlick") is True
    assert len(rally_cmds) == 1
    assert rally_cmds[0]["start_step"] == 1
    assert rally_cmds[0]["waypoints"] == [list(pt) for pt in plan10.rally_extensions]
    # Total executed waypoints == 1 (initial_move slot 0) + 9 (rally_extensions slots 1..9) == 10!
    assert [move_cmds[0]["lauf"], *rally_cmds[0]["waypoints"]] == [
        list(pt) for pt in plan10.waypoints
    ]
    # Verify initial move was dispatched BEFORE rally_extend!
    first_move_idx = next(i for i, batch in enumerate(sent) if any("angriff" in c for c in batch))
    first_rally_idx = next(
        i for i, batch in enumerate(sent) if any("rallyExtend" in c for c in batch)
    )
    assert first_move_idx < first_rally_idx

    # 2. Appending with occupied_rally_slots == 4: NO initial move, sends 6 rally points at start_step=4!
    sent.clear()
    plan_append = tactics.plan_kiting_weave(
        start=(200, 210),
        goal=(200, 175),
        threats=threats,
        leg_tiles=2,
        occupied_rally_slots=4,
    )
    assert plan_append.initial_move is None
    assert len(plan_append.rally_extensions) == 6
    assert plan_append.rally_start_step == 4
    assert h.weave_march(9, plan_append) is True
    assert not any("angriff" in c for batch in sent for c in batch)
    rally_cmds2 = [c["rallyExtend"] for batch in sent for c in batch if "rallyExtend" in c]
    assert rally_cmds2 == [
        {
            "waypoints": [list(pt) for pt in plan_append.rally_extensions],
            "start_step": 4,
            "tribe": 9,
        }
    ]

    # 3. Player.dispatch_weave executes end-to-end from a picture!
    sent.clear()
    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)
    pic = {
        "positions": {101: (200, 210), 102: (200, 210)},
        "hostile": {901: (200, 170)},
        "hostile_kinds": {901: facts.CROSSBOWMAN},
    }
    ok, planned = player.dispatch_weave(250, pic, [101, 102], (200, 175))
    assert ok is True and planned is not None and len(planned.waypoints) == 10
    assert any("angriff" in c for batch in sent for c in batch)
    assert any("rallyExtend" in c for batch in sent for c in batch)


def test_production_e2e_real_situation_read_without_test_flags(tmp_path, monkeypatch):
    """P0 #3: Full end-to-end production test using REAL `logik.lua` `lagebild` output ->
    REAL `tables.table()` -> REAL `situation.read()` pictures -> REAL `Player.play()` /
    `Player.lead()` / `Council.decide()` with ZERO test-only flags and ZERO injected keys."""
    situation = _loader.load_file("samurai_situation", str(ROOT / "ai" / "brain" / "situation.py"))
    army = _loader.load_file("samurai_army", str(ROOT / "ai" / "brain" / "army.py"))
    watch = _loader.load_file("samurai_watch", str(ROOT / "ai" / "brain" / "watch.py"))
    tables = _loader.load_file("samurai_tables", str(ROOT / "ai" / "record" / "tables.py"))
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))

    def make_goods(**overrides):
        arr = [0] * 24
        for name, val in overrides.items():
            arr[facts.EYE_GOODS_INDEX[name]] = val
        return arr

    def make_view(tick, players_spec, units_map, buildings_map):
        players = []
        for spec in players_spec:
            players.append(
                {
                    "slot": spec["slot"],
                    "team": spec["team"],
                    "human_entry": spec.get("human_entry", 1),
                    "current_ai": spec.get("current_ai", 0),
                    "ai_type": spec.get("ai_type", 0),
                    "goods": spec.get("goods", make_goods(GOLD=1200, STONE=40)),
                    "popularity": 5000,
                    "pop_food": 0,
                    "pop_crowding": 0,
                    "pop_fear": 0,
                    "pop_ale": 0,
                    "pop_religion": 0,
                    "pop_fair": 0,
                    "population": 16,
                    "housing": 24,
                    "tax_level": 3,
                    "rations": 2,
                }
            )
        return {
            "view": facts.MATCH_VIEW,
            "tick": tick,
            "seed": 42,
            "map": "GreenHaven",
            "players": players,
            "units": units_map,
            "buildings": buildings_map,
        }

    # --- (a) Real situation.read() -> Council.decide() proactive 2v2 relief WITHOUT proactive_relief flag! ---
    keeps_2v2 = {1: (120, 200), 2: (200, 280), 3: (280, 200), 4: (200, 120)}
    players_2v2 = [
        {"slot": 1, "team": 1},
        {"slot": 2, "team": 1, "goods": make_goods(GOLD=1500, STONE=30)},
        {"slot": 3, "team": 2},
        {"slot": 4, "team": 2},
    ]
    w = watch.Watch()
    # Two ticks of movement so watch.Watch computes genuine band velocity heading toward ally keep 1!
    units_t1 = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 120, "y": 200, "health": 150000},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 200, "y": 280, "health": 150000},
        {"nr": 3, "owner": 3, "type": facts.LORD, "x": 280, "y": 200, "health": 150000},
        {"nr": 4, "owner": 4, "type": facts.LORD, "x": 200, "y": 120, "health": 150000},
        {"nr": 101, "owner": 2, "type": facts.KNIGHT, "x": 198, "y": 278, "idle": True},
        {"nr": 102, "owner": 2, "type": facts.ARAB_SWORDSMAN, "x": 200, "y": 278, "idle": True},
        {"nr": 103, "owner": 2, "type": facts.ARAB_SWORDSMAN, "x": 202, "y": 278, "idle": True},
        {"nr": 201, "owner": 2, "type": facts.ARAB_ARCHER, "x": 200, "y": 280, "idle": True},
        # Enemy band marching west toward ally keep 1 (currently at x=190 -> moves to x=175, outside 40-tile keep radius!)
        *[
            {"nr": 701 + i, "owner": 3, "type": facts.ARAB_SWORDSMAN, "x": 190 + (i % 3), "y": 200}
            for i in range(6)
        ],
    ]
    units_t2 = [dict(u, x=u["x"] - 15) if 701 <= u["nr"] <= 706 else dict(u) for u in units_t1]
    w.look(1000, units_t1)
    moves = w.look(1240, units_t2)
    view_2v2 = make_view(
        1240,
        players_2v2,
        {"2:28": 1, "2:75": 2, "2:70": 1, "3:75": 6},
        {"1:41": 1, "2:41": 1, "3:41": 1, "4:41": 1},
    )
    real_pic_2v2 = situation.read(view_2v2, units_t2, keeps_2v2, me=2, moves=moves)
    assert "proactive_relief" not in real_pic_2v2
    assert 1 not in real_pic_2v2["threats"]  # enemy band is STILL > 40 tiles from ally keep 1!
    council_2v2 = army.Council()
    orders_2v2 = council_2v2.decide(real_pic_2v2)
    help_orders = [o for o in orders_2v2 if o["mode"] == "help"]
    assert len(help_orders) == 1
    assert help_orders[0]["verb"] == "move"
    assert help_orders[0]["to"] == council_2v2.relief_plans[0].intercept_tile
    assert council_2v2.relief_plans[0].ally_slot == 1

    # --- (b) Real situation.read() in 4-corner FFA: FFA ranking & sandwich alter real strike choice! ---
    keeps_ffa = {1: (120, 200), 2: (200, 120), 3: (280, 200), 4: (200, 280)}
    # Team 0 (FFA): Seat 1 (us), Seat 2 (heavily fortified bunker), Seat 3 (passive high-eco boomer)
    players_ffa = [
        {"slot": 1, "team": 0, "goods": make_goods(GOLD=1000)},
        {"slot": 2, "team": 0},
        {"slot": 3, "team": 0},
    ]
    ffa_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 120, "y": 200, "health": 150000},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 200, "y": 120, "health": 150000},
        {"nr": 3, "owner": 3, "type": facts.LORD, "x": 280, "y": 200, "health": 150000},
        *[
            {
                "nr": 100 + i,
                "owner": 1,
                "type": facts.ASSASSIN,
                "x": 122 + (i % 3),
                "y": 200,
                "idle": True,
            }
            for i in range(6)
        ],
        # Seat 2 (bunker): 18 swordsmen/crossbowmen at keep
        *[
            {"nr": 200 + i, "owner": 2, "type": facts.CROSSBOWMAN, "x": 200 + (i % 4), "y": 122}
            for i in range(18)
        ],
        # Seat 3 (passive boomer): 2 spearmen at keep
        {"nr": 300, "owner": 3, "type": facts.SPEARMAN, "x": 280, "y": 202},
        {"nr": 301, "owner": 3, "type": facts.SPEARMAN, "x": 281, "y": 202},
    ]
    # Seat 2 has 4 Round Towers + 2 Gatehouses (heavy fortress); Seat 3 has 12 Apple Farms + 4 Quarries (boomer!)
    ffa_buildings = {
        "1:41": 1,
        "2:41": 1,
        "3:41": 1,
        "2:78": 4,
        "2:45": 2,
        "3:32": 12,
        "3:20": 4,
    }
    view_ffa = make_view(3600, players_ffa, {"1:73": 6, "2:23": 18, "3:24": 2}, ffa_buildings)
    real_pic_ffa = situation.read(
        view_ffa, ffa_units, {1: keeps_ffa[1], 2: keeps_ffa[2], 3: keeps_ffa[3]}, me=1
    )
    assert "ffa_meta" not in real_pic_ffa
    assert real_pic_ffa["enemy_fortifications"][2] > real_pic_ffa["enemy_fortifications"][3]
    assert real_pic_ffa["enemy_economy"][3] > real_pic_ffa["enemy_economy"][2]

    council_ffa = army.Council()
    ranking, sandwich = council_ffa.evaluate_ffa(real_pic_ffa)
    assert [r.slot for r in ranking] == [3, 2]  # boomer (3) outranks bunker (2) from REAL picture!
    assert sandwich.sandwiched is False
    # Prove Aims.choose() honors ffa_weights from Council.strike_context() to pick boomer (3) over equal-rate bunker (2)!
    ctx = council_ffa.strike_context(real_pic_ffa)
    assert ctx["ffa_weights"][3] > ctx["ffa_weights"][2]
    aims_mod = army.strike.aims
    aim_obj = aims_mod.Aims()
    # Mock identical raw offers for both enemies so ONLY ffa_weights breaks selection
    aim_obj.offers = lambda s, enemy, start, have, others=aims_mod.NOBODY: [
        aims_mod.Aim(enemy, "houses", 4, 2000.0, 500.0)
    ]
    chosen = aim_obj.choose(ctx, have=6)
    assert chosen.now is not None and chosen.now.enemy == 3

    # Sandwich scenario: BOTH seat 2 (north) and seat 4 (south) field >= 8 active units within neighbor radius!
    players_sand = [
        {"slot": 1, "team": 0, "goods": make_goods(GOLD=1000)},
        {"slot": 2, "team": 0},
        {"slot": 4, "team": 0},
    ]
    sand_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 120, "y": 200, "health": 150000},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 200, "y": 120, "health": 150000},
        {"nr": 4, "owner": 4, "type": facts.LORD, "x": 200, "y": 280, "health": 150000},
        *[
            {"nr": 100 + i, "owner": 1, "type": facts.ASSASSIN, "x": 122, "y": 200, "idle": True}
            for i in range(6)
        ],
        # Both seat 2 and seat 4 actively marching in the field (recent combat/activity)!
        *[
            {"nr": 200 + i, "owner": 2, "type": facts.ARAB_SWORDSMAN, "x": 160, "y": 160}
            for i in range(10)
        ],
        *[
            {"nr": 400 + i, "owner": 4, "type": facts.ARAB_SWORDSMAN, "x": 160, "y": 240}
            for i in range(10)
        ],
    ]
    view_sand = make_view(
        3600,
        players_sand,
        {"1:73": 6, "2:75": 10, "4:75": 10},
        {"1:41": 1, "2:41": 1, "4:41": 1},
    )
    real_pic_sand = situation.read(
        view_sand, sand_units, {1: keeps_ffa[1], 2: keeps_ffa[2], 4: keeps_ffa[4]}, me=1
    )
    council_sand = army.Council()
    council_sand.evaluate_ffa(real_pic_sand)
    assert council_sand.sandwich is not None and council_sand.sandwich.suppress_offense is True
    assert council_sand.strike_context(real_pic_sand)["held_at_home"] is True

    # --- (c) Real Player.play() / Player.lead() with real view + seen tables (NO fake keys!) ---
    sent_all: list[list[dict]] = []

    def full_bridge(cmds):
        sent_all.append(cmds)
        out = []
        for cmd in cmds:
            if "werbe" in cmd:
                out.append(
                    f"WERBE Tick 1800: Typ {cmd['werbe']['typ']} in Gebaeude 0 - abgesetzt=true"
                )
            elif "reloadSiege" in cmd:
                t = cmd["reloadSiege"].get("unit", cmd["reloadSiege"].get("tribe", 0))
                out.append(f"RELOADSIEGE Tick 1800: Ziel {t} Modus 0 (Stein 40) - abgesetzt=true")
            elif "stance" in cmd:
                out.append("STANCE Tick 1800: Haltung 0 fuer 1 Trupp(s) [1] - abgesetzt=true")
            elif "sendGoods" in cmd:
                sg = cmd["sendGoods"]
                out.append(
                    f"SENDGOODS Tick 1800: Spieler 2 -> Verbuendeter {sg['to']} Ware {sg['ware']} Menge {sg['amount']} - abgesetzt=true"
                )
            elif "rallyExtend" in cmd:
                out.append("RALLYEXTEND Tick 1800: Wegpunkte - abgesetzt=true")
            elif "wegtest" in cmd:
                nr = cmd["wegtest"]["nr"]
                bits = "1" * len(cmd["wegtest"].get("punkte", [1]))
                out.append(f"WEGTEST {nr}: {bits}")
            elif "peek" in cmd:
                out.append(f"PEEK 0x{cmd['peek']:08X}: 00000000")
            elif "angriff" in cmd:
                out.append("ANGRIFF eingereiht Tick 1800: 1 Einheiten, Schlange 1")
            elif "spielbefehl" in cmd:
                out.append(f"SPIELBEFEHL Tick 1800: Nr {cmd['spielbefehl']['nr']} - abgesetzt=true")
            elif "laufDirekt" in cmd:
                out.append("LAUFDIREKT: true")
            elif "kosten" in cmd:
                out.append(
                    f"KOSTEN Typ {cmd['kosten']['typ']}: Holz 5->5, Stein 0->0, Eisen 0->0, Pech 0->0, Gold 0->0"
                )
            elif "platzsuche" in cmd:
                out.append("PLATZSUCHE Mapper 1 Groesse 3 um (200,280): 0 frei von 1 geprueft:")
            elif "rohstoffkarte" in cmd:
                out.append("ROHSTOFFKARTE (0,0)-(0,0): .=1; Baeume 0 von maxTreeCount 0")
            elif "wegkarte" in cmd:
                out.append("WEGKARTE Tick 1800 (0,0)-(0,0): 1 Felder, 1 mit Weg")
        return out

    table = {
        "BT_WOODCUTTERSHUT": {"mapper": 51, "b": 3, "laufzeit": 3},
        "BT_GRANARY": {"mapper": 80, "b": 4, "laufzeit": 19},
        "BT_APPLEFARM": {"mapper": 72, "b": 10, "laufzeit": 32},
        "BT_HOVEL": {"mapper": 54, "b": 4, "laufzeit": 1},
        "BT_MERCENARYPOST": {"mapper": 86, "b": 5, "laufzeit": 8},
        "BT_MARKETPLACE": {"mapper": 77, "b": 5, "laufzeit": 26},
        "BT_WHEATFARM": {"mapper": 70, "b": 9, "laufzeit": 30},
        "BT_MILL": {"mapper": 74, "b": 3, "laufzeit": 34},
        "BT_BAKERY": {"mapper": 75, "b": 4, "laufzeit": 17},
        "BT_HOPFARM": {"mapper": 71, "b": 9, "laufzeit": 31},
        "BT_BREWERY": {"mapper": 76, "b": 4, "laufzeit": 18},
        "BT_QUARRY": {"mapper": 56, "b": 6, "laufzeit": 20},
        "BT_OXTETHER": {"mapper": 55, "b": 2, "laufzeit": 4},
        "BT_IRONMINE": {"mapper": 90, "b": 4, "laufzeit": 5},
        "BT_FLETCHER": {"mapper": 50, "b": 4, "laufzeit": 12},
        "BT_POLETURNER": {"mapper": 82, "b": 4, "laufzeit": 14},
        "BT_ARMORY": {"mapper": 81, "b": 4, "laufzeit": 11},
        "BT_STOCKPILE": {"mapper": 52, "b": 5, "laufzeit": 10},
    }
    player = run.Player(full_bridge, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(full_bridge, 2)
    player.home = keeps_2v2[2]
    player.castles = dict(keeps_2v2)
    player._allies = (1,)
    player.divided = True  # skip opening stockpile relocation in this tactical test
    player.settled = True
    player.prices = {}
    player.buying = {}
    player.cost = {code: 5 for code in table}
    player.price = {
        code: {"wood": 5, "stone": 0, "iron": 0, "pitch": 0, "gold": 0} for code in table
    }

    # Generate REAL abzug/lagebild.txt + abzug/gebaeude.txt via bridge/villagestudio/logik.lua in lupa!
    # Seat 2 has:
    # - Barracks (9) + Armoury (11) with Bows & Crossbows + Leather Armor -> Euro recruit!
    # - Own low-ammo Catapult #50 (Unit+0x362 = 1) + Foreign Catapult #51 (Unit+0x362 = 19, masked to 0!)
    # - Own Small Gatehouse #10 at (200, 265) + Round Tower #20 at (194, 265) attached on west edge!
    # - Standing Keep Archers #201, #204, #205, #206 at (200, 280) -> focus-fire #801 without cancelling garrison!
    # - Idle Archers #202, #203, #207 at (200..202, 275..276) -> assigned to garrison Round Tower #20 (NOT overwritten!)
    # - Enemy Crossbowman #801 at (200, 240) (40 tiles <= 54 range), #802 at (160, 240) on relief route -> weave!
    # - Enemy melee #810, #811 attacking Ally 1's keep (120, 200) -> ally relief + weave + F3 tribute!
    mem_e2e: dict[int, int] = {
        TICK: 1800,
        SLOT_ICH: 2,
        lua_guards.UNITS_STATE: 815,
        lua_guards.BUILDING_COUNT: 32,
        0x02350304: 0,
    }
    lua_guards.populate_row_table(mem_e2e)

    def put_unit(nr, owner, utype, x, y, state, health, tribe, ammo=0):
        u = UNITS + nr * UNIT_SIZE
        mem_e2e[u + 0x8C] = 2
        mem_e2e[u + 0x8E] = utype
        mem_e2e[u + 0x96] = owner
        mem_e2e[u + 0xB6] = x * 8
        mem_e2e[u + 0xB8] = y * 8
        mem_e2e[u + 0xC8] = x
        mem_e2e[u + 0xCA] = y
        mem_e2e[u + 672] = 0
        mem_e2e[u + 704] = state
        mem_e2e[u + 728] = tribe
        mem_e2e[u + 968] = health
        mem_e2e[u + 0x362] = ammo

    def put_bldg(nr, owner, btype, x, y, health, uid, size=3):
        b = GEBAEUDE + nr * 0x32C
        mem_e2e[b + 0xE4] = 2  # BLS_NORMAL
        mem_e2e[b + 0xE6] = btype
        mem_e2e[b + 0xEA] = owner
        mem_e2e[b + 0xEC] = uid
        mem_e2e[b + 0x102] = x
        mem_e2e[b + 0x104] = y
        mem_e2e[b + 0x10C] = size
        mem_e2e[b + 0x120] = health

    put_unit(1, 1, facts.LORD, 120, 200, 1, 90000, 1)
    put_unit(2, 2, facts.LORD, 200, 280, 1, 150000, 2)
    put_unit(3, 3, facts.LORD, 280, 200, 1, 150000, 3)
    put_unit(4, 4, facts.LORD, 200, 120, 1, 150000, 4)
    for pnr in (10, 11, 12, 13):
        put_unit(pnr, 2, facts.PEASANT, 203, 290, 7, 1000, 0)
    # Own Catapult #50 (ammo=1 in Unit+0x362!) + Foreign Catapult #51 (ammo=19 -> MUST mask to 0!)
    put_unit(50, 2, facts.CATAPULT, 198, 276, 1, 10000, 5, ammo=1)
    put_unit(51, 3, facts.CATAPULT, 278, 200, 1, 10000, 15, ammo=19)
    for idx, knr in enumerate((101, 102, 103, 104)):
        put_unit(knr, 2, facts.KNIGHT, 198 + idx * 2, 278, 1, 30000, 6)
    for idx, snr in enumerate((105, 106, 107, 108)):
        put_unit(snr, 2, facts.ARAB_SWORDSMAN, 199 + idx * 2, 279, 1, 25000, 6)
    # Archer #204 is already stationed atop Round Tower #20 at (194,265) -> focus-fires #801 immediately!
    put_unit(204, 2, facts.ARAB_ARCHER, 194, 265, 1, 10000, 7)
    # Archers #205, #206 on ground at (200..201, 275) -> newly ordered to climb Tower #20 (MUST NOT be overwritten!)
    put_unit(205, 2, facts.ARAB_ARCHER, 200, 275, 1, 10000, 7)
    put_unit(206, 2, facts.ARAB_ARCHER, 201, 275, 1, 10000, 7)
    # 4 relief archers (#201, #202, #203, #207) on west flank (185,260) -> march to aid Ally 1 via anti-bolt weave!
    for anr in (201, 202, 203, 207):
        put_unit(anr, 2, facts.ARAB_ARCHER, 185, 260, 1, 10000, 7)
    # Enemies: #801 within 54 tiles of keep, #802 on relief route, #810/#811 at ally keep 1
    put_unit(801, 3, facts.CROSSBOWMAN, 200, 240, 1, 15000, 8)
    put_unit(802, 3, facts.CROSSBOWMAN, 160, 240, 1, 15000, 8)
    put_unit(810, 3, facts.SPEARMAN, 124, 200, 1, 10000, 9)
    put_unit(811, 3, facts.SPEARMAN, 125, 200, 1, 10000, 9)

    put_bldg(1, 1, 41, 120, 200, 5000, 1001, size=7)
    put_bldg(2, 2, 41, 200, 280, 5000, 1002, size=7)
    put_bldg(3, 3, 41, 280, 200, 5000, 1003, size=7)
    put_bldg(4, 4, 41, 200, 120, 5000, 1004, size=7)
    put_bldg(10, 2, facts.GATEHOUSE_SMALL_TYPE, 200, 265, 3000, 2010, size=5)
    put_bldg(20, 2, facts.TOWER_ROUND_TYPE, 194, 265, 4000, 2020, size=6)
    put_bldg(30, 2, facts.BARRACKS_TYPE, 210, 280, 2000, 2030, size=5)
    put_bldg(31, 2, facts.ARMOURY_TYPE, 216, 280, 2000, 2031, size=4)

    lua_e2e, mod_e2e, _, folder_e2e = lua_guards.load_logik_strict(
        tmp_path, monkeypatch, mem_e2e, expose_fn=lambda *a: lambda *b: 1
    )
    (folder_e2e / "abzug_sp2").mkdir(parents=True, exist_ok=True)
    mod_e2e.handleCommand(lua_e2e.eval("{ lagebild = true, fuer = 2, von = {200, 280} }"))
    u_text = (folder_e2e / "abzug_sp2" / "lagebild.txt").read_text(encoding="utf-8")
    b_text = (folder_e2e / "abzug_sp2" / "gebaeude.txt").read_text(encoding="utf-8")
    u_tick, u_table = tables.table(u_text, tables.UNIT_COLUMNS)
    _, b_table = tables.table(b_text, tables.BUILDING_COLUMNS)
    assert u_tick == 1800
    assert "stone_ammo" in u_table["columns"]
    ammo_idx = u_table["columns"].index("stone_ammo")
    nr_idx = u_table["columns"].index("number")
    by_nr_ammo = {row[nr_idx]: row[ammo_idx] for row in u_table["rows"]}
    assert by_nr_ammo[50] == 1
    assert by_nr_ammo[51] == -1  # foreign catapult ammo masked to unknown (-1) by logik.lua (F6)!

    seen_real = {"tick": u_tick, "units": u_table, "buildings": b_table}
    view_real = make_view(
        1800,
        [
            {"slot": 1, "team": 1},
            {
                "slot": 2,
                "team": 1,
                "goods": make_goods(
                    GOLD=2200,
                    STONE=40,
                    WOOD=50,
                    BOWS=5,
                    CROSSBOWS=4,
                    LEATHER_ARMOR=4,
                ),
            },
            {"slot": 3, "team": 2, "current_ai": 5, "human_entry": -1, "ai_type": 6},
            {"slot": 4, "team": 2},
        ],
        {
            "2:1": 4,
            "2:39": 1,
            "3:39": 1,
            "2:28": 4,
            "2:75": 4,
            "2:70": 7,
            "3:23": 2,
            "3:24": 2,
        },
        {
            "1:41": 1,
            "2:41": 1,
            "3:41": 1,
            "4:41": 1,
            "2:46": 1,
            "2:78": 1,
            "2:9": 1,
            "2:11": 1,
        },
    )

    player.play(view_real, seen=seen_real)

    flat_cmds = [c for batch in sent_all for c in batch]
    # 1. Euro recruitment invoked automatically from real Barracks+Armoury+Crossbows+Leather Armor!
    werbe_types = [c["werbe"]["typ"] for c in flat_cmds if "werbe" in c]
    assert facts.CROSSBOWMAN in werbe_types
    # 2. Siege reload invoked automatically from REAL logik.lua Unit+0x362 -> lagebild.txt -> tables.py!
    assert any(c.get("reloadSiege") == {"unit": 50} for c in flat_cmds)
    # 3. Fortress garrison invoked automatically from real gebaeude.txt gatehouse + attached tower!
    assert any("stance" in c for c in flat_cmds)
    assert any(o.role == "gatehouse_guard" and o.building_id == 10 for o in player.garrison_orders)
    tower_orders = [
        o for o in player.garrison_orders if o.role == "tower_garrison" and o.building_id == 20
    ]
    assert tower_orders
    # 4. Focus-fire invoked automatically onto #801 for stationed tower archer #204 — and MUST NOT
    #    overwrite newly assigned ground archers walking to climb Tower #20 at (194, 265)!
    assert player.focus_fire_map
    focus_cmds = [c["angriff"] for c in flat_cmds if c.get("angriff", {}).get("ziel") == 801]
    assert focus_cmds
    focus_units = {nr for cmd in focus_cmds for nr in cmd["einheiten"]}
    fortress_mod = _loader.load_file("samurai_fortress", str(ROOT / "ai" / "brain" / "fortress.py"))
    expected_roof = list(fortress_mod.walkable_roof_tile((194, 265), facts.TOWER_ROUND_TYPE))
    assert expected_roof == [197, 268]
    tower_walking = {
        nr
        for c in flat_cmds
        if c.get("angriff", {}).get("lauf") == expected_roof
        for nr in c["angriff"]["einheiten"]
    }
    assert tower_walking
    assert not any(c.get("angriff", {}).get("lauf") == [194, 265] for c in flat_cmds)
    assert focus_units.isdisjoint(tower_walking)
    # 5. Anti-projectile weave invoked automatically for relief march crossing crossbowman #802's arc!
    assert player.last_weave_plan is not None and len(player.last_weave_plan.waypoints) >= 2
    assert any("rallyExtend" in c for c in flat_cmds)
    # 6. F3 allied tribute invoked automatically from real ally distress + gold surplus (ONLY to ally 1)!
    tribute_cmds = [c["sendGoods"] for c in flat_cmds if "sendGoods" in c]
    assert len(tribute_cmds) == 1
    assert tribute_cmds[0]["to"] == 1 and tribute_cmds[0]["ware"] == facts.WARE_RT["GOLD"]


def test_lua_lagebild_exports_own_stone_ammo_only_and_triggers_reload(tmp_path, monkeypatch):
    """P0 #3: `logik.lua` exports `munition` (`Unit + 0x362`) ONLY for own units (0 for foreign),
    `ai/record/tables.py` parses it to `stone_ammo`, `situation.units_seen()` keeps it ONLY on own
    reloadable siege engines, and `Player.play()` issues `reloadSiege` without Python injection."""
    tables = _loader.load_file("samurai_tables", str(ROOT / "ai" / "record" / "tables.py"))
    situation = _loader.load_file("samurai_situation", str(ROOT / "ai" / "brain" / "situation.py"))
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))

    mem: dict[int, int] = {
        TICK: 900,
        SLOT_ICH: 2,
        lua_guards.UNITS_STATE: 55,
        lua_guards.BUILDING_COUNT: 5,
        0x02350304: 0,
    }
    lua_guards.populate_row_table(mem)

    def put_unit(nr, owner, utype, x, y, ammo=0):
        u = UNITS + nr * UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x8E] = utype
        mem[u + 0x96] = owner
        mem[u + 0xB6] = x * 8
        mem[u + 0xB8] = y * 8
        mem[u + 0xC8] = x
        mem[u + 0xCA] = y
        mem[u + 672] = 0
        mem[u + 704] = 1
        mem[u + 968] = 10000
        mem[u + 0x362] = ammo

    put_unit(1, 1, facts.LORD, 120, 200)
    put_unit(2, 2, facts.LORD, 200, 280)
    put_unit(50, 2, facts.CATAPULT, 198, 276, ammo=1)
    put_unit(51, 3, facts.CATAPULT, 280, 200, ammo=19)
    put_unit(52, 2, facts.TREBUCHET, 196, 276, ammo=16)

    lua, mod, _, folder = lua_guards.load_logik_strict(
        tmp_path, monkeypatch, mem, expose_fn=lambda *a: lambda *b: 1
    )
    (folder / "abzug_sp2").mkdir(parents=True, exist_ok=True)
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 2, von = {200, 280} }"))

    raw_text = (folder / "abzug_sp2" / "lagebild.txt").read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    assert lines[1].split()[-2:] == ["munition", "uid"]
    parsed_tick, parsed_table = tables.table(raw_text, tables.UNIT_COLUMNS)
    assert parsed_tick == 900
    assert "stone_ammo" in parsed_table["columns"]
    assert "uid" in parsed_table["columns"]

    seen_units = {u["nr"]: u for u in situation.units_seen(parsed_table, me=2)}
    assert seen_units[50]["stone_ammo"] == 1
    assert seen_units[52]["stone_ammo"] == 16
    assert "stone_ammo" not in seen_units[51]

    # Backward compatibility: legacy lagebild text without `munition` / `uid` still parses cleanly
    legacy_text = "\n".join([lines[0]] + [" ".join(line.split()[:-2]) for line in lines[1:]])
    _, legacy_table = tables.table(legacy_text, tables.UNIT_COLUMNS)
    assert "stone_ammo" not in legacy_table["columns"]
    assert "uid" not in legacy_table["columns"]

    # Feed parsed real table directly into Player.reload_siege_engines via situation.read()
    sent: list[list[dict]] = []

    def fake_send(cmds):
        sent.append(cmds)
        return [
            f"RELOADSIEGE Tick 900: Ziel {c['reloadSiege'].get('unit', 0)} Modus 0 - abgesetzt=true"
            for c in cmds
            if "reloadSiege" in c
        ]

    goods_arr = [0] * 24
    goods_arr[facts.EYE_GOODS_INDEX["STONE"]] = 30
    goods_arr[facts.EYE_GOODS_INDEX["GOLD"]] = 500
    view = {
        "view": facts.MATCH_VIEW,
        "tick": 900,
        "players": [
            {
                "slot": 1,
                "team": 2,
                "goods": [0] * 24,
                "population": 8,
                "housing": 16,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "tax_level": 3,
                "rations": 2,
            },
            {
                "slot": 2,
                "team": 1,
                "goods": goods_arr,
                "population": 8,
                "housing": 16,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "tax_level": 3,
                "rations": 2,
            },
        ],
        "units": {"2:39": 1, "2:60": 1, "3:39": 1},
        "buildings": {"1:41": 1, "2:41": 1},
    }
    pic = situation.read(
        view, situation.units_seen(parsed_table, me=2), {1: (120, 200), 2: (200, 280)}, me=2
    )
    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)
    reloaded = player.reload_siege_engines(900, pic)
    assert [o.target_id for o in reloaded] == [50]
    assert any(c.get("reloadSiege") == {"unit": 50} for batch in sent for c in batch)

    # P0 #3 multi-seat MatchCache isolation: Seat 2 fetches first (masking Seat 3's Catapult #51
    # to -1), then Seat 3 sharing the SAME MatchCache fetches its OWN unmasked stone_ammo=19 and
    # MUST NOT issue a false reload!
    (folder / "abzug_sp3").mkdir(parents=True, exist_ok=True)
    mod.handleCommand(lua.eval("{ player = 3, fuer = 3, lagebild = { 120, 200 } }"))
    raw_text_s3 = (folder / "abzug_sp3" / "lagebild.txt").read_text(encoding="utf-8")
    bldg_text = (folder / "abzug_sp2" / "gebaeude.txt").read_text(encoding="utf-8")
    shared_cache = run.MatchCache()

    def make_reader(seat_text):
        def _rf(fname):
            if fname == "lagebild.txt":
                return seat_text
            if fname == "gebaeude.txt":
                return bldg_text
            return ""

        return _rf

    p2 = run.Player(
        lambda _c: ["LAGEBILD Tick 900: 3 Einheiten"],
        table,
        make_reader(raw_text),
        lambda _m: None,
        slot=2,
        match_cache=shared_cache,
    )
    p2.slot, p2.home = 2, (200, 280)
    p2.hands = hands.Hands(lambda _c: ["LAGEBILD Tick 900: 3 Einheiten"], 2)
    seen2 = p2.lists(900)
    u2 = {u["nr"]: u for u in situation.units_seen(seen2["units"], me=2)}
    assert u2[50]["stone_ammo"] == 1 and "stone_ammo" not in u2[51]

    sent_s3: list[list[dict]] = []

    def send_s3(cmds):
        sent_s3.append(cmds)
        return ["LAGEBILD Tick 900: 3 Einheiten"]

    p3 = run.Player(
        send_s3,
        table,
        make_reader(raw_text_s3),
        lambda _m: None,
        slot=3,
        match_cache=shared_cache,
    )
    p3.slot, p3.home = 3, (120, 200)
    p3.hands = hands.Hands(send_s3, 3)
    seen3 = p3.lists(900)
    u3 = {u["nr"]: u for u in situation.units_seen(seen3["units"], me=3)}
    assert u3[51]["stone_ammo"] == 19 and "stone_ammo" not in u3[50]

    view_s3 = dict(
        view,
        players=[
            *view["players"],
            {
                "slot": 3,
                "team": 2,
                "goods": goods_arr,
                "population": 8,
                "housing": 16,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "tax_level": 3,
                "rations": 2,
            },
        ],
    )
    pic3 = situation.read(
        view_s3,
        situation.units_seen(seen3["units"], me=3),
        {1: (120, 200), 2: (200, 280), 3: (120, 200)},
        me=3,
    )
    assert p3.reload_siege_engines(900, pic3) == []
    assert not any("reloadSiege" in c for batch in sent_s3 for c in batch)


def test_lua_raw_tribute_113_sender_normalization_and_foreign_rejection(tmp_path, monkeypatch):
    """P0 #4: Raw `spielbefehl nr=113` MUST NEVER serialize sender=0 when p[5] is omitted or 0,
    and MUST reject any foreign or invalid non-zero sender (`p[5] ~= ich`)."""
    mem: dict[int, int] = {
        TICK: 760,
        SLOT_ICH: 2,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 2,
        PLAYERS + 2 * PLAYER_SIZE + GOODS + 4 * 4: 25,  # seat 2 has 25 stone
        lua_guards.BUILDING_COUNT: 5,
        # Ally seat 1 stockpile (BLS_NORMAL == 2, type 10) with 10 free stone capacity
        GEBAEUDE + 1 * 0x32C + 0xE4: 2,
        GEBAEUDE + 1 * 0x32C + 0xE6: 10,
        GEBAEUDE + 1 * 0x32C + 0xEA: 1,
        GEBAEUDE + 1 * 0x32C + 0x198: 38,
        GEBAEUDE + 1 * 0x32C + 0x134 + 4 * 4: 38,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, _, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Omitted p[5] -> serialized 6-int array MUST write validated sender=2 (NEVER 0!)
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = { 2, 1, 4, 10 } } }")
    )
    # 2. Explicit p[5]=0 -> serialized 6-int array MUST write validated sender=2 (NEVER 0!)
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = { 2, 1, 4, 10, 0 } } }")
    )
    # 3. Foreign p[5]=3 (when ich=2) -> REJECTED!
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = { 2, 1, 4, 10, 3, 0 } } }")
    )
    # 4. Non-numeric bogus p[5] -> REJECTED!
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 113, werte = { 2, 1, 4, 10, 'bad', 0 } } }")
    )

    assert queued == [
        (113, [2, 1, 4, 10, 2, 0]),
        (113, [2, 1, 4, 10, 2, 0]),
    ]


def test_euro_reservations_do_not_double_clear_on_spawn_and_weapon_drop():
    """P1 #2: Observing 1 new archer AND 1 consumed bow in the same view represents ONE completed
    recruit — NOT two! With 2 archers reserved and 2 bows initially, observing 1 archer + 1 bow
    leaves 1 pending reservation and blocks a 3rd recruit while only 1 bow remains."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))

    def fake_send(cmds):
        return [
            f"WERBE Tick 1500: Typ {c['werbe']['typ']} in Gebaeude 0 - abgesetzt=true"
            for c in cmds
            if "werbe" in c
        ]

    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)

    # Tick 1500: 2 bows, 0 archers -> reserve 2 archers!
    pic_t0 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {facts.WARE_RT["BOWS"]: 2, facts.WARE_RT["GOLD"]: 300},
        "gold": 300,
        "idle_peasants": 5,
        "units": {facts.ARCHER: 0},
    }
    t_init, g_init = player.recruit_euro(1500, pic_t0, facts.ARCHER, count=2)
    assert t_init == 2 and g_init.allowed is True
    assert player.euro_pending == {facts.ARCHER: 2}

    # Tick 1505: 1st archer spawned (0 -> 1) AND 1st bow consumed (2 -> 1) in the SAME view!
    # MUST clear EXACTLY 1 reservation (leaving 1 pending) and BLOCK a 3rd archer!
    pic_t5 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {facts.WARE_RT["BOWS"]: 1, facts.WARE_RT["GOLD"]: 276},
        "gold": 276,
        "idle_peasants": 4,
        "units": {facts.ARCHER: 1},
    }
    t_third, g_third = player.recruit_euro(1505, pic_t5, facts.ARCHER, count=1)
    assert player.euro_pending == {facts.ARCHER: 1}
    assert t_third == 0 and g_third.allowed is False

    # Tick 1510: 2nd archer completes (units 1 -> 2) and fletcher replaces 1 bow -> reservation clears!
    pic_t10 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {facts.WARE_RT["BOWS"]: 1, facts.WARE_RT["GOLD"]: 264},
        "gold": 264,
        "idle_peasants": 3,
        "units": {facts.ARCHER: 2},
    }
    t_next, g_next = player.recruit_euro(1510, pic_t10, facts.ARCHER, count=1)
    assert t_next == 1 and g_next.allowed is True
    assert player.euro_pending == {facts.ARCHER: 1}

    # Crossbowman (requires Crossbow + Leather Armor): 2 reserved -> 1 spawned + 1 xbow + 1 leather leaves 1!
    player2 = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player2.slot = 2
    player2.hands = hands.Hands(fake_send, 2)
    xb_t0 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {
            facts.WARE_RT["CROSSBOWS"]: 2,
            facts.WARE_RT["LEATHER_ARMOR"]: 2,
            facts.WARE_RT["GOLD"]: 400,
        },
        "gold": 400,
        "idle_peasants": 5,
        "units": {facts.CROSSBOWMAN: 0},
    }
    t_xb, _ = player2.recruit_euro(1600, xb_t0, facts.CROSSBOWMAN, count=2)
    assert t_xb == 2 and player2.euro_pending == {facts.CROSSBOWMAN: 2}
    # Only Leather Armor drops (e.g. Maceman recruited) while Crossbows & Crossbowmen unchanged -> 0 cleared!
    xb_t2 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {
            facts.WARE_RT["CROSSBOWS"]: 2,
            facts.WARE_RT["LEATHER_ARMOR"]: 1,
            facts.WARE_RT["GOLD"]: 380,
        },
        "gold": 380,
        "idle_peasants": 4,
        "units": {facts.CROSSBOWMAN: 0},
    }
    player2._sync_euro_pending(1602, xb_t2)
    assert player2.euro_pending == {facts.CROSSBOWMAN: 2}
    # Now 1 Crossbowman spawns + 1 Crossbow drops + 1 Leather drops -> clears EXACTLY 1!
    xb_t5 = {
        "buildings": {facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {
            facts.WARE_RT["CROSSBOWS"]: 1,
            facts.WARE_RT["LEATHER_ARMOR"]: 1,
            facts.WARE_RT["GOLD"]: 360,
        },
        "gold": 360,
        "idle_peasants": 3,
        "units": {facts.CROSSBOWMAN: 1},
    }
    t_xb3, g_xb3 = player2.recruit_euro(1605, xb_t5, facts.CROSSBOWMAN, count=1)
    assert player2.euro_pending == {facts.CROSSBOWMAN: 1}
    assert t_xb3 == 0 and g_xb3.allowed is False


def test_lua_weave_rally_extend_defers_until_move_creates_new_tribe(tmp_path, monkeypatch):
    """P1 #3: When a `wieKlick` move is queued followed immediately by `rallyExtend` for the same
    units, `logik.lua` MUST defer command 71 until command 17 executes and moves the units from
    old tribe 7 to new tribe 1248 — ZERO command 71s may target old tribe 7!"""
    PAUSE = 0x1FEA054
    mem: dict[int, int] = {
        TICK: 500,
        PAUSE: 0,
        SLOT_ICH: 2,
        lua_guards.UNITS_STATE: 110,
        # Units 101 & 102 start in OLD active tribe 7
        UNITS + 101 * UNIT_SIZE + 0x8C: 2,
        UNITS + 101 * UNIT_SIZE + 0x8E: facts.KNIGHT,
        UNITS + 101 * UNIT_SIZE + 0x96: 2,
        UNITS + 101 * UNIT_SIZE + 672: 0,
        UNITS + 101 * UNIT_SIZE + 728: 7,
        UNITS + 102 * UNIT_SIZE + 0x8C: 2,
        UNITS + 102 * UNIT_SIZE + 0x8E: facts.KNIGHT,
        UNITS + 102 * UNIT_SIZE + 0x96: 2,
        UNITS + 102 * UNIT_SIZE + 672: 0,
        UNITS + 102 * UNIT_SIZE + 728: 7,
        # Old tribe 7 is active & owned by seat 2
        TR_BASE + 7 * 0x334 + 4: 2,
        TR_BASE + 7 * 0x334 + 0x18: 1,
        # Mark tribe 1249 occupied so command 16/17 allocates NEW tribe 1248!
        TR_BASE + 1249 * 0x334 + 4: 2,
        TR_BASE + 1249 * 0x334 + 0x18: 1,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, _, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Tick 500: issue wieKlick initial move followed immediately by 9 rallyExtend waypoints
    mod.handleCommand(
        lua.eval(
            "{ player = 2, angriff = { einheiten = {101, 102}, lauf = {201, 273}, wieKlick = true } }"
        )
    )
    waypoints_lua = ", ".join(f"{{{202 + i}, {271 - i}}}" for i in range(9))
    mod.handleCommand(
        lua.eval(
            "{ player = 2, rallyExtend = { einheiten = {101, 102}, "
            f"waypoints = {{ {waypoints_lua} }}, start_step = 1, nachBewegung = true }} }}"
        )
    )
    # Immediately after handleCommand: NOTHING dispatched to old tribe 7!
    assert queued == []

    # Tick 501: everyTick pops the wieKlick move -> queues command 16 & command 17 for tribe 1248!
    mem[TICK] = 501
    mod.everyTick()
    assert queued == [
        (16, [1248, 0, 0, 0, 0, 0]),
        (17, [1248, 201, 273, 0, 0, 0]),
    ]

    # Tick 502: BEFORE Stronghold Crusader processes command 17 (u+728 is still 7!),
    # angriffWarten MUST keep holding -> STILL zero command 71s!
    mem[TICK] = 502
    mod.everyTick()
    assert len(queued) == 2

    # Simulate Stronghold Crusader executing command 17: tribe 1248 becomes active, units move 7 -> 1248!
    mem[TR_BASE + 1248 * 0x334 + 4] = 2
    mem[TR_BASE + 1248 * 0x334 + 0x18] = 1
    mem[UNITS + 101 * UNIT_SIZE + 728] = 1248
    mem[UNITS + 102 * UNIT_SIZE + 728] = 1248

    # Tick 503: everyTick sees tribe 1248 live -> fires ALL 9 command 71s to tribe 1248!
    mem[TICK] = 503
    mod.everyTick()
    cmd71s = [params for nr, params in queued if nr == 71]
    assert len(cmd71s) == 9
    assert all(p[0] == 1248 for p in cmd71s)
    assert [p[3] for p in cmd71s] == list(range(1, 10))
    assert not any(p[0] == 7 for p in cmd71s)

    # Also verify 9 SEPARATE single-waypoint rallyExtend commands coalesce behind a second move!
    queued.clear()
    mem[TICK] = 510
    mod.handleCommand(
        lua.eval(
            "{ player = 2, angriff = { einheiten = {101, 102}, lauf = {210, 260}, wieKlick = true } }"
        )
    )
    for step in range(1, 10):
        mod.handleCommand(
            lua.eval(
                f"{{ player = 2, rallyExtend = {{ einheiten = {{101, 102}}, "
                f"x = {210 + step}, y = {260 - step}, step = {step} }} }}"
            )
        )
    assert queued == []  # ZERO sent to old tribe 1248 before new move executes!
    mem[TICK] = 511
    mod.everyTick()
    assert queued == [
        (16, [1247, 0, 0, 0, 0, 0]),
        (17, [1247, 210, 260, 0, 0, 0]),
    ]
    mem[TR_BASE + 1247 * 0x334 + 4] = 2
    mem[TR_BASE + 1247 * 0x334 + 0x18] = 1
    mem[UNITS + 101 * UNIT_SIZE + 728] = 1247
    mem[UNITS + 102 * UNIT_SIZE + 728] = 1247
    mem[TICK] = 512
    mod.everyTick()
    cmd71s_2 = [params for nr, params in queued if nr == 71]
    assert len(cmd71s_2) == 9
    assert all(p[0] == 1247 for p in cmd71s_2)
    assert not any(p[0] == 1248 for p in cmd71s_2)

    # P1 #3 timeout safety: if angriffWarten times out after 20 ticks while units remain in old
    # tribe 1247 (never moving to new tribe 1246), deferred rallyExtend MUST be dropped rather
    # than dispatching 9 command 71s to the stale old tribe!
    queued.clear()
    mem[TICK] = 520
    mod.handleCommand(
        lua.eval(
            "{ player = 2, angriff = { einheiten = { 101, 102 }, lauf = { 130, 130 }, wieKlick = true } }"
        )
    )
    mod.handleCommand(
        lua.eval(
            "{ player = 2, rallyExtend = { einheiten = { 101, 102 }, nachBewegung = true, "
            "waypoints = { {132,130},{134,130},{136,130},{138,130},{140,130},"
            "{142,130},{144,130},{146,130},{148,130} } } }"
        )
    )
    # Tick 521 dispatches cmd 17 -> angriffWarten waits for tribe 1246; units stay in 1247
    mem[TICK] = 521
    mod.everyTick()
    assert any(nr == 17 for nr, _ in queued)
    # Advance past 20-tick wait timeout while units NEVER switch off old tribe 1247
    for step_t in range(522, 550):
        mem[TICK] = step_t
        mod.everyTick()
    assert [params for nr, params in queued if nr == 71] == []


def test_focus_fire_does_not_overwrite_newly_assigned_tower_garrison():
    """P1 #4: Archers newly ordered to garrison an attached tower (e.g., 202/203/207 -> (194,265))
    MUST NOT receive an overwriting focus-fire attack order (`ziel: 801`) in the same `lead()`
    pass or while still en route — and DO focus-fire once they arrive on the tower."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sent: list[list[dict]] = []

    def fake_send(cmds):
        sent.append(cmds)
        out = []
        for cmd in cmds:
            if "stance" in cmd:
                out.append("STANCE Tick 1800: Haltung 0 fuer 1 Trupp(s) [1] - abgesetzt=true")
            elif "angriff" in cmd:
                out.append("ANGRIFF eingereiht Tick 1800: 3 Einheiten, Schlange 1")
            elif "wegtest" in cmd:
                out.append(f"WEGTEST {cmd['wegtest']['nr']}: 1")
            elif "peek" in cmd:
                out.append(f"PEEK 0x{cmd['peek']:08X}: 00000000")
            elif "laufDirekt" in cmd:
                out.append("LAUFDIREKT: true")
        return out

    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)
    player.home = (200, 280)
    player.castles = {1: (120, 200), 2: (200, 280), 3: (280, 200)}
    player._allies = (1,)

    def make_pic(tick, pos_map):
        return {
            "me": 2,
            "tick": tick,
            "blind": False,
            "team": 1,
            "teams": {1: 1, 2: 1, 3: 2},
            "allies": [1],
            "enemies": [3],
            "home": (200, 280),
            "keeps": {1: (120, 200), 2: (200, 280), 3: (280, 200)},
            "rulers": {3: (280, 200)},
            "lord_pos": (200, 280),
            "lords_health": {2: 150000, 3: 150000},
            "gold": 500,
            "stone": 10,
            "wood": 20,
            "food": 20,
            "idle_peasants": 0,
            "buildings": {facts.TOWER_ROUND_TYPE: 1, facts.GATEHOUSE_SMALL_TYPE: 1},
            "goods": {},
            "units": {facts.ARAB_SWORDSMAN: 1, facts.ARAB_ARCHER: 3},
            "army": {"melee": [105], "ranged": [202, 203, 207], "raiders": []},
            "idle": [105, 202, 203, 207],
            "halts": [],
            "strolls": [],
            "at_ease": [],
            "unsent": [],
            "fighting": {},
            "goes": {105: (200, 265), **pos_map},
            "positions": {105: (200, 265), **pos_map},
            "kinds": {
                105: facts.ARAB_SWORDSMAN,
                202: facts.ARAB_ARCHER,
                203: facts.ARAB_ARCHER,
                207: facts.ARAB_ARCHER,
            },
            "hostile": {801: (200, 240)},
            "hostile_kinds": {801: facts.CROSSBOWMAN},
            "hostile_health": {801: 15000},
            "hostile_owners": {801: 3},
            "threats": [],
            "near_allies": {},
            "bands": [],
            "reach": 54,
            "estate": [],
            "struck_unseen": None,
            "mine": {},
            "doors": {},
            "struck_lately": [],
            "posted": (),
            "enemy_fighters": {3: 1},
            "enemy_fortifications": {3: 0.0},
            "enemy_economy": {3: 0.0},
            "enemy_threat_at_home": {},
            "siege_engines": [],
            "fortress_gates": [{"id": 10, "tile": (200, 265), "type": facts.GATEHOUSE_SMALL_TYPE}],
            "fortress_towers": [
                {
                    "id": 20,
                    "tile": (194, 265),
                    "type": facts.TOWER_ROUND_TYPE,
                    "attached": True,
                }
            ],
            "fortress_walls": [],
            "allies_under_attack": [],
            "defending_allies": {},
        }

    # Prevent Council from grabbing 202/203/207 into keep/lord guard so garrison assigns them to tower #20
    player.council.decide = lambda pic: []

    # Pass 1 (tick 1800): archers at (201, 275) are ordered to garrison tower (194, 265).
    # MUST send garrison move to (194, 265) and ZERO focus-fire attack order on 801!
    pic1 = make_pic(1800, {202: (201, 275), 203: (202, 275), 207: (200, 276)})
    player.lead({"tick": 1800}, pic1)
    flat1 = [c for batch in sent for c in batch]
    assert any(
        c.get("angriff", {}).get("lauf") == [194, 265]
        and set(c["angriff"]["einheiten"]) == {202, 203, 207}
        for c in flat1
    )
    assert not any(c.get("angriff", {}).get("ziel") == 801 for c in flat1)
    assert player.focus_fire_map == {}

    # Pass 1.5 (tick 1802): blind observation (positions={}) MUST NOT wipe marching garrison!
    sent.clear()
    pic_blind = dict(
        make_pic(1802, {}),
        blind=True,
        positions={},
        goes={},
        army={"melee": [], "ranged": [], "raiders": []},
        idle=[],
        hostile={},
    )
    player.lead({"tick": 1802}, pic_blind)
    assert {202, 203, 207}.issubset(player._garrison_targets.keys())

    # Pass 2 (tick 1805): archers still walking en route at (198, 270) (distance 5 > 2) -> STILL protected!
    sent.clear()
    pic2 = make_pic(1805, {202: (198, 270), 203: (198, 271), 207: (199, 270)})
    player.lead({"tick": 1805}, pic2)
    flat2 = [c for batch in sent for c in batch]
    assert not any(c.get("angriff", {}).get("ziel") == 801 for c in flat2)

    # Pass 3 (tick 1815): archers arrived on tower (194, 265) -> NOW eligible to focus-fire #801!
    sent.clear()
    pic3 = make_pic(1815, {202: (194, 265), 203: (195, 265), 207: (194, 266)})
    player.lead({"tick": 1815}, pic3)
    flat3 = [c for batch in sent for c in batch]
    assert any(
        c.get("angriff", {}).get("ziel") == 801
        and set(c["angriff"]["einheiten"]) == {202, 203, 207}
        for c in flat3
    )


def test_plan_bastion_site_places_gatehouse_then_attached_square_tower():
    """OpenSHC Compact Citadel Bastion: places self-climbable `BT_GATEHOUSESMALL` first with
    guaranteed adjacent room, then attaches a Height-192 `BT_TOWER4` (`mapper=113`) orthogonally."""
    home = (200, 200)
    threat = (260, 205)  # East-facing threat -> E-W passage gatehouse (145, 0x50)
    blocked = {(200 + dx, 200 + dy) for dx in range(-2, 9) for dy in range(-2, 9)}

    # Step 1: no gatehouse yet -> plans Small Stone Gatehouse with paired attached Square Tower room
    step1 = fortress.plan_bastion_site(
        home=home,
        threat_origin=threat,
        existing_gates=[],
        existing_towers=[],
        blocked=blocked,
    )
    assert step1 is not None
    assert step1.kind == "gatehouse"
    assert step1.building_type == facts.GATEHOUSE_SMALL_TYPE
    assert step1.mapper == 145 and step1.variation == 0x50 and step1.size == 5
    assert step1.paired_tower_corner is not None

    gate_fp = fortress.building_footprint(step1.corner, facts.GATEHOUSE_SMALL_TYPE)
    assert gate_fp.isdisjoint(blocked)
    val_paired = fortress.validate_attached_tower(
        step1.paired_tower_corner,
        facts.TOWER_SQUARE_TYPE,
        wall_tiles=frozenset(),
        gatehouse_tiles=gate_fp,
        blocked=blocked,
    )
    assert val_paired.valid and val_paired.attached and val_paired.support_kind == "gatehouse"

    # Unattached existing tower MUST NOT satisfy the bastion invariant!
    step_unattached = fortress.plan_bastion_site(
        home=home,
        threat_origin=threat,
        existing_gates=[],
        existing_towers=[
            {"id": 9, "tile": (230, 230), "type": facts.TOWER_SQUARE_TYPE, "attached": False}
        ],
        blocked=blocked,
    )
    assert step_unattached is not None and step_unattached.kind == "gatehouse"

    # Step 2: gatehouse now stands -> plans orthogonally attached Height-192 Square Tower
    gates_now = [{"id": 10, "tile": step1.corner, "type": facts.GATEHOUSE_SMALL_TYPE}]
    step2 = fortress.plan_bastion_site(
        home=home,
        threat_origin=threat,
        existing_gates=gates_now,
        existing_towers=[],
        blocked=blocked,
    )
    assert step2 is not None
    assert step2.kind == "tower"
    assert step2.building_type == facts.TOWER_SQUARE_TYPE
    assert step2.mapper == 113 and step2.variation == 0 and step2.size == 6
    assert step2.support_kind == "gatehouse"
    val_step2 = fortress.validate_attached_tower(
        step2.corner,
        facts.TOWER_SQUARE_TYPE,
        wall_tiles=frozenset(),
        gatehouse_tiles=gate_fp,
        blocked=blocked,
    )
    assert val_step2.valid and val_step2.attached

    # Step 3: attached Square Tower now stands -> bastion complete (no redundant placement!)
    towers_now = [
        {"id": 20, "tile": step2.corner, "type": facts.TOWER_SQUARE_TYPE, "attached": True}
    ]
    assert (
        fortress.plan_bastion_site(
            home=home,
            threat_origin=threat,
            existing_gates=gates_now,
            existing_towers=towers_now,
            blocked=blocked,
        )
        is None
    )


def test_player_bastion_end_to_end_gatehouse_tower_and_garrison():
    """Live `Player.bastion()` honors Barracks stone priority, balance-agnostic Ascension/Vanilla
    stone costs, OpenSHC variation `0x50`/`0x51`, attached `BT_TOWER4`, and automatic garrison."""
    import dataclasses
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sent: list[list[dict]] = []

    def fake_send(cmds):
        sent.append(cmds)
        out = []
        for c in cmds:
            if "baue" in c:
                out.append("BAUE Tick 5000: abgesetzt=true")
            elif "stance" in c:
                out.append("STANCE Tick 5000: Haltung 0 fuer 1 Trupp(s) [1] - abgesetzt=true")
            elif "wegtest" in c:
                out.append(f"WEGTEST {c['wegtest']['nr']}: 1")
            elif "peek" in c:
                out.append(f"PEEK 0x{c['peek']:08X}: 00000000")
            elif "laufDirekt" in c:
                out.append("LAUFDIREKT: true")
            elif "angriff" in c:
                out.append("ANGRIFF eingereiht Tick 5000: 3 Einheiten, Schlange 1")
            else:
                out.append("OK")
        return out

    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    player = run.Player(fake_send, table, lambda _f: "", lambda _m: None, slot=2)
    player.slot = 2
    player.hands = hands.Hands(fake_send, 2)
    player.settled = True
    player.order_ticks = 80
    player.quarries = [(190, 190)]

    # Minimal clean flat Ways-compatible map (400x400, zero obstacles, flat height 8)
    cells = run.roads.ways.CELLS
    player.roads.map = SimpleNamespace(
        logic=[0] * cells,
        number=[0] * cells,
        height=[8] * cells,
    )

    def make_pic(tick, stone, buildings, gates=(), towers=()):
        return {
            "tick": tick,
            "blind": False,
            "home": (200, 200),
            "keeps": {2: (200, 200), 3: (260, 205), 4: (200, 265)},
            "enemies": [3, 4],
            "allies": [],
            "stone": stone,
            "wood": 80,
            "gold": 600,
            "goods": {run.works.STONE: stone, run.works.WOOD: 80},
            "buildings": dict(buildings),
            "fortress_gates": list(gates),
            "fortress_towers": list(towers),
            "fortress_walls": [],
            "army": {"melee": [101, 102], "ranged": [201, 202, 203], "raiders": []},
            "positions": {
                101: (202, 205),
                102: (203, 205),
                201: (204, 205),
                202: (204, 206),
                203: (205, 205),
            },
            "kinds": {
                101: facts.ARAB_SWORDSMAN,
                102: facts.ARAB_SWORDSMAN,
                201: facts.CROSSBOWMAN,
                202: facts.CROSSBOWMAN,
                203: facts.CROSSBOWMAN,
            },
            "hostile": {},
        }

    # 1. Without Barracks and only 15 stone -> MUST reserve stone for Barracks, emit zero bastion BAUE!
    pic_no_barracks = make_pic(5000, stone=15, buildings={})
    player.bastion({"tick": 5000}, pic_no_barracks)
    assert sent == []

    # 2. With Barracks + 45 stone (Vanilla: 10 gate + 35 tower) -> queues Gatehouse first (`richtung=0x50`)!
    pic1 = make_pic(5000, stone=45, buildings={facts.BARRACKS_TYPE: 1})
    player.bastion({"tick": 5000}, pic1)
    flat1 = [c for batch in sent for c in batch]
    gate_cmds = [c["baue"] for c in flat1 if "baue" in c]
    assert len(gate_cmds) == 1
    assert gate_cmds[0]["mapper"] == 145
    assert gate_cmds[0]["groesse"] == 5
    assert gate_cmds[0]["richtung"] == 0x50
    assert pic1["stone"] == 35  # 45 - 10 deducted immediately
    gate_corner = (gate_cmds[0]["x"], gate_cmds[0]["y"])

    # 3. Once Gatehouse stands in `fortress_gates`, `bastion()` attaches Height-192 `BT_TOWER4`!
    sent.clear()
    gates_standing = [{"id": 10, "tile": gate_corner, "type": facts.GATEHOUSE_SMALL_TYPE}]
    pic2 = make_pic(5050, stone=35, buildings={facts.BARRACKS_TYPE: 1}, gates=gates_standing)
    player.bastion({"tick": 5050}, pic2)
    flat2 = [c for batch in sent for c in batch]
    tower_cmds = [c["baue"] for c in flat2 if "baue" in c]
    assert len(tower_cmds) == 1
    assert tower_cmds[0]["mapper"] == 113
    assert tower_cmds[0]["groesse"] == 6
    assert tower_cmds[0]["richtung"] == 0
    assert pic2["stone"] == 0  # 35 - 35 deducted immediately
    tower_corner = (tower_cmds[0]["x"], tower_cmds[0]["y"])

    # Verify OpenSHC attachment invariant on placed coordinates!
    val = fortress.validate_attached_tower(
        tower_corner,
        facts.TOWER_SQUARE_TYPE,
        wall_tiles=frozenset(),
        gatehouse_tiles=fortress.building_footprint(gate_corner, facts.GATEHOUSE_SMALL_TYPE),
    )
    assert val.valid and val.attached and val.support_kind == "gatehouse"

    # 4. Once both stand, `garrison_fortifications()` automatically garrisons Gatehouse + Square Tower!
    sent.clear()
    towers_standing = [
        {"id": 20, "tile": tower_corner, "type": facts.TOWER_SQUARE_TYPE, "attached": True}
    ]
    pic3 = make_pic(
        5100,
        stone=50,
        buildings={facts.BARRACKS_TYPE: 1},
        gates=gates_standing,
        towers=towers_standing,
    )
    orders = player.garrison_fortifications(
        5100, pic3, gatehouses=gates_standing, towers=towers_standing, dispatch=True
    )
    assert any(o.role == "gatehouse_guard" and o.building_id == 10 for o in orders)
    assert any(o.role == "tower_garrison" and o.building_id == 20 for o in orders)

    # 5. Balance-agnostic Ascension stone cost (25 stone for BT_TOWER4 instead of 35!)
    asc_costs = dict(player.rules.building_costs)
    asc_costs[facts.TOWER_SQUARE_TYPE] = (0, 25, 0, 0, 0)
    asc_rules = dataclasses.replace(player.rules, building_costs=asc_costs)
    player._set_rules(asc_rules)
    assert player._bastion_stone_costs() == (10, 25)
    player._bastion_asked = None
    player._bastion_tick = None
    sent.clear()
    pic_asc = make_pic(5400, stone=25, buildings={facts.BARRACKS_TYPE: 1}, gates=gates_standing)
    player.bastion({"tick": 5400}, pic_asc)
    assert any("baue" in c and c["baue"]["mapper"] == 113 for batch in sent for c in batch)
    assert pic_asc["stone"] == 0


def test_plan_bastion_site_benchmark_blocked_corners_and_garrison_overrides():
    """P1-Perf & P1-#1 & P0-2:
    1. `plan_bastion_site()` on a flat 400x400 map runs in < 50 ms (integral-image O(W^2)).
    2. OpenSHC `placeTower.cpp:36-44` marks the 4 corner tiles of a 6x6 tower `L_BUILDING`
       (indices 0, 5, 30, 35); corner-only contact MUST be rejected by `validate_attached_tower`.
    3. `walkable_roof_tile()` returns an interior walkable roof tile, and `plan_garrison_assignments`
       supports explicit `assassin_threat` override + optional `garrison_tile` without breaking `tile`.
    """
    import time

    home = (200, 200)
    threat = (260, 205)
    blocked = {(200 + dx, 200 + dy) for dx in range(-2, 9) for dy in range(-2, 9)}

    # 1. Flat 400x400 map benchmark (both plain and with realistic tile-scanning `can_place`)
    t0 = time.perf_counter()
    step_plain = fortress.plan_bastion_site(home=home, threat_origin=threat, blocked=blocked)
    plain_ms = (time.perf_counter() - t0) * 1000.0
    assert step_plain is not None and step_plain.kind == "gatehouse"
    assert step_plain.paired_tower_corner is not None
    assert plain_ms < 50.0, f"plan_bastion_site (plain) took {plain_ms:.2f} ms (limit 50 ms)"

    def flat_can_place(corner, size):
        gx, gy = corner
        for dy in range(size):
            for dx in range(size):
                if not fortress.on_map((gx + dx, gy + dy)) or (gx + dx, gy + dy) in blocked:
                    return False
        return True

    t1 = time.perf_counter()
    step_cb = fortress.plan_bastion_site(
        home=home, threat_origin=threat, blocked=blocked, can_place=flat_can_place
    )
    cb_ms = (time.perf_counter() - t1) * 1000.0
    assert step_cb == step_plain
    assert cb_ms < 50.0, f"plan_bastion_site (with can_place) took {cb_ms:.2f} ms (limit 50 ms)"

    # 2. OpenSHC `placeTower.cpp:36` blocked parapet corners `(0,0), (5,0), (0,5), (5,5)`
    assert fortress.tower_corner_offsets(facts.TOWER_SQUARE_TYPE) == frozenset(
        {(0, 0), (5, 0), (0, 5), (5, 5)}
    )
    gate_fp = fortress.building_footprint(
        (200, 200), facts.GATEHOUSE_SMALL_TYPE
    )  # x=200..204, y=200..204
    # Every corner-only placement touching the 5x5 gatehouse ONLY via one of the 4 blocked corners:
    for bad_tower_corner in ((205, 195), (205, 204), (194, 195), (194, 204)):
        res = fortress.validate_attached_tower(
            bad_tower_corner,
            facts.TOWER_SQUARE_TYPE,
            wall_tiles=frozenset(),
            gatehouse_tiles=gate_fp,
        )
        assert res.valid is False and res.attached is False
        assert res.reason == "corner_only_contact"

    # Single climbable wall tile touching ONLY NW corner (0,0) of tower (200, 200) -> rejected!
    res_wall_corner = fortress.validate_attached_tower(
        (200, 200),
        facts.TOWER_SQUARE_TYPE,
        wall_tiles={(199, 200)},
        stair_anchors={(199, 200)},
    )
    assert res_wall_corner.valid is False and res_wall_corner.reason == "corner_only_contact"

    # Shifting 1 tile so gatehouse touches non-corner edge offset `(0, 4)` -> accepted!
    res_edge = fortress.validate_attached_tower(
        (205, 196),
        facts.TOWER_SQUARE_TYPE,
        wall_tiles=frozenset(),
        gatehouse_tiles=gate_fp,
    )
    assert (
        res_edge.valid is True
        and res_edge.attached is True
        and res_edge.support_kind == "gatehouse"
    )

    # 3. `walkable_roof_tile()` & `plan_garrison_assignments()` overrides
    gate_roof = fortress.walkable_roof_tile((200, 200), facts.GATEHOUSE_SMALL_TYPE)
    tower_roof = fortress.walkable_roof_tile((205, 196), facts.TOWER_SQUARE_TYPE)
    assert gate_roof == (202, 202)
    assert tower_roof == (208, 199)
    assert (tower_roof[0] - 205, tower_roof[1] - 196) not in fortress.tower_corner_offsets(
        facts.TOWER_SQUARE_TYPE
    )

    # Explicit `assassin_threat=False` overrides `enemy_lords=(5,)` (fair_human_strict!)
    orders_no_assassin = fortress.plan_garrison_assignments(
        ranged_units=[101, 102],
        melee_units=[201, 202, 203],
        gatehouses=[{"id": 10, "tile": (200, 200), "garrison_tile": gate_roof}],
        towers=[
            {
                "id": 20,
                "tile": (205, 196),
                "garrison_tile": tower_roof,
                "type": facts.TOWER_SQUARE_TYPE,
                "attached": True,
            }
        ],
        keep_tile=(190, 210),
        threat_origin=(260, 205),
        enemy_lords=(5,),  # Saladin — MUST be ignored when assassin_threat=False!
        assassin_threat=False,
    )
    gate_o = next(o for o in orders_no_assassin if o.role == "gatehouse_guard")
    tower_o = next(o for o in orders_no_assassin if o.role == "tower_garrison")
    assert gate_o.unit_ids == (201,)  # quota 1, NOT 2!
    assert gate_o.destination == gate_roof
    assert tower_o.destination == tower_roof

    # Explicit `assassin_threat=True` sets quota 2 even when `enemy_lords=()`
    orders_seen_assassin = fortress.plan_garrison_assignments(
        ranged_units=[101],
        melee_units=[201, 202, 203],
        gatehouses=[{"id": 10, "tile": (200, 200)}],
        towers=[],
        keep_tile=(190, 210),
        threat_origin=(260, 205),
        enemy_lords=(),
        assassin_threat=True,
    )
    assert orders_seen_assassin[0].unit_ids == (201, 202)
    assert orders_seen_assassin[0].destination == (200, 200)  # default `tile` preserved!


def test_wave2_bastion_real_journal_notstamped_fairness_and_runtime_fixes(tmp_path):
    """Comprehensive Wave 2 verification of P0-1, P0-2, P0-5, P1-Perf, P1-#2, P1-#5/#6 & Mind wiring."""
    import datetime
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    record = _loader.load_file("samurai_record", str(ROOT / "ai" / "record" / "record.py"))
    hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    roads_mod = _loader.load_file("samurai_roads", str(ROOT / "ai" / "brain" / "roads.py"))
    works_mod = _loader.load_file("samurai_works", str(ROOT / "ai" / "brain" / "works.py"))

    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }
    game_meta = {
        "instance": "vanilla",
        "folder": "c:/game",
        "exe_bytes": 8383664,
        "extensions": [],
    }

    def now_fn():
        return datetime.datetime(2026, 12, 31, 3, 0, 0, tzinfo=datetime.timezone.utc)

    uid_counter = iter(f"uid{i:04d}" for i in range(1, 50))

    def id_fn():
        return next(uid_counter)

    # --- 1. P0-1: Real record.Journal in Player.bastion() + NotStamped halt on BOTH build & buy ---
    jdir = tmp_path / "bastion_journals"
    journal = record.Journal(
        str(jdir), game_meta, now_fn, id_fn, lambda _m: None, "abcdef1", seat=2
    )
    fake_view = {
        "view": facts.MATCH_VIEW,
        "tick": 1000,
        "seed": 7777,
        "map": "Green Haven",
        "players": [
            {
                "slot": 1,
                "team": 2,
                "ai_type": 2,
                "current_ai": 1,
                "human_entry": -1,
                "population": 8,
                "housing": 16,
            },
            {
                "slot": 2,
                "team": 1,
                "ai_type": 0,
                "current_ai": 16,
                "human_entry": 1,
                "population": 12,
                "housing": 24,
            },
        ],
        "buildings": {"1:41": 1, "2:41": 1},
    }
    journal.enter(
        fake_view,
        [
            {"place": 1, "ai_type": 2, "current_ai": 1, "population": 0, "housing": 0},
            {"place": 2, "ai_type": 0, "current_ai": 16, "population": 12, "housing": 24},
        ],
    )

    p = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2, journal=journal)
    p.slot = 2
    p.settled = True
    p.buying = {works_mod.STONE: 14}
    p.slots = None
    flat_map = SimpleNamespace(
        logic=[0] * (400 * 400),
        number=[0] * (400 * 400),
        height=[8] * (400 * 400),
    )
    p.roads = roads_mod.Roads()
    p.roads.map = flat_map

    class _StubHands:
        def __init__(self, *, build_exc=None, buy_exc=None, build_ret=True, buy_ret=2):
            self.tick = 5000
            self.build_exc = build_exc
            self.buy_exc = buy_exc
            self.build_ret = build_ret
            self.buy_ret = buy_ret
            self.built = []
            self.bought = []

        def build(self, spec, corner):
            if self.build_exc is not None:
                raise self.build_exc
            self.built.append((spec, corner))
            return self.build_ret

        def buy(self, ware, lots):
            if self.buy_exc is not None:
                raise self.buy_exc
            self.bought.append((ware, lots))
            return self.buy_ret

    p.hands = _StubHands()
    pic_bastion = {
        "tick": 5000,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "buildings": {facts.BARRACKS_TYPE: 1, facts.MARKET_TYPE: 1},
        "stone": 50,
        "gold": 2500,
        "goods": {works_mod.STONE: 50, 15: 2500},
        "fortress_gates": [],
        "fortress_towers": [],
        "fortress_walls": [],
    }
    p.bastion({"tick": 5000}, pic_bastion)
    assert p._bastion_asked is not None and p._bastion_asked[0] == "gatehouse"
    assert pic_bastion["stone"] < 50
    journal.close()
    # Every line written to real record.Journal must pass strict record.check()!
    jfiles = list(jdir.rglob("*.jsonl*"))
    assert len(jfiles) == 1
    lines = record.read(str(jfiles[0]))
    assert any(
        ln.get("kind") == "decision" and ln.get("wanted") == "BT_SMALL_GATEHOUSE" for ln in lines
    )
    for ln in lines:
        record.check(ln)

    # NotStamped on Bastion build MUST halt unconditionally
    p_halt_b = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_halt_b.slot = 2
    p_halt_b.settled = True
    p_halt_b.roads = roads_mod.Roads()
    p_halt_b.roads.map = flat_map
    p_halt_b.hands = _StubHands(build_exc=hands_mod.NotStamped("unstamped"))
    p_halt_b.bastion(
        {"tick": 5000}, dict(pic_bastion, stone=50, goods={works_mod.STONE: 50, 15: 2500})
    )
    assert p_halt_b.stopped is True

    # NotStamped on Bastion stone buy MUST halt unconditionally (never swallowed!)
    p_halt_buy = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_halt_buy.slot = 2
    p_halt_buy.settled = True
    p_halt_buy.buying = {works_mod.STONE: 14}
    p_halt_buy.mind_pack = SimpleNamespace(castle=SimpleNamespace(tower_investment_bias=1.2))
    p_halt_buy.roads = roads_mod.Roads()
    p_halt_buy.roads.map = flat_map
    p_halt_buy.hands = _StubHands(buy_exc=hands_mod.NotStamped("unstamped"))
    p_halt_buy.bastion(
        {"tick": 5000}, dict(pic_bastion, stone=0, goods={works_mod.STONE: 0, 15: 2500})
    )
    assert p_halt_buy.stopped is True

    # Bastion stone buy deducts gold ONCE (never double-debited via _tick_spent!)
    p_buy_ok = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_buy_ok.slot = 2
    p_buy_ok.settled = True
    p_buy_ok.buying = {works_mod.STONE: 14}
    p_buy_ok.mind_pack = SimpleNamespace(castle=SimpleNamespace(tower_investment_bias=1.2))
    p_buy_ok.roads = roads_mod.Roads()
    p_buy_ok.roads.map = flat_map
    p_buy_ok.hands = _StubHands(buy_ret=2)
    pic_buy = dict(pic_bastion, stone=0, gold=2500, goods={works_mod.STONE: 0, 15: 2500})
    p_buy_ok._tick_spent = 0
    p_buy_ok.bastion({"tick": 5000}, pic_buy)
    assert pic_buy["gold"] == 2500 - 10 * 14
    assert p_buy_ok._tick_spent == 0  # already deducted from picture["gold"]!

    # --- 2. P0-2: Strict L0 projection allowlist + hidden unit counts + fair garrison ---
    p_fair = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_fair.slot = 2
    raw_v = {
        "view": facts.MATCH_VIEW,
        "tick": 100,
        "players": [
            {
                "slot": 1,
                "team": 2,
                "ai_type": 6,
                "current_ai": 5,
                "human_entry": -1,
                "alive": 1,
                "gold": 9999,
                "goods": [99] * 24,
                "pending_start_gold": 5000,
                "pending_start_wood": 100,
                "pending_start_stone": 50,
                "pending_start_bread": 40,
                "last_month_tax": 320,
                "population": 45,
                "housing": 60,
                "army": 30,
            },
            {
                "slot": 2,
                "team": 1,
                "ai_type": 0,
                "current_ai": 16,
                "human_entry": 1,
                "alive": 1,
                "gold": 1200,
                "goods": [0] * 24,
                "pending_start_gold": 800,
                "population": 12,
                "housing": 24,
            },
        ],
        "buildings": {"1:67": 5, "1:68": 4, "1:41": 1, "2:67": 2},
        "units": {"1:73": 12, "1:5": 4, "1:70": 8, "2:73": 3},
    }
    clean_v = p_fair.enforce_fairness_view(raw_v)
    enemy_p = next(x for x in clean_v["players"] if x["slot"] == 1)
    for forbidden in (
        "gold",
        "goods",
        "pending_start_gold",
        "pending_start_wood",
        "pending_start_stone",
        "pending_start_bread",
        "last_month_tax",
        "population",
        "housing",
        "army",
    ):
        assert forbidden not in enemy_p
    assert "1:73" not in clean_v["units"] and "1:5" not in clean_v["units"]
    assert clean_v["units"]["1:70"] == 8 and clean_v["units"]["2:73"] == 3

    # --- 3. P0-5: Frozen Player.enter() isolates mirrored same-seed journals ---
    jdir_f = tmp_path / "frozen_journals"
    jf = record.Journal(str(jdir_f), game_meta, now_fn, id_fn, lambda _m: None, "abcdef1", seat=2)
    pf = run.Player(
        lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2, journal=jf, frozen=True
    )
    pf.enter(fake_view, loaded=False)
    uid1 = pf._active_match_uid
    pf.enter(fake_view, loaded=False)
    uid2 = pf._active_match_uid
    jf.close()
    assert uid1 and uid2 and uid1 != uid2
    frozen_files = sorted(jdir_f.rglob("*.jsonl*"))
    assert len(frozen_files) == 2
    headers = [record.read(str(f))[0] for f in frozen_files]
    assert {h["match_uid"] for h in headers} == {uid1, uid2}
    assert all(h["frozen_runtime"] is True for h in headers)

    # --- 4. P1-Perf: Seats.places() caches configured_ai_ids ---
    calls = {"n": 0}

    class _CfgSpy:
        source_path = "spy.json"
        personalities = ()

        def configured_ai_ids(self, repo_root=None):
            calls["n"] += 1
            return {4, 5, 8, 12, 16}

    seats_tbl = run.Seats(
        lambda place, how, speak: run.Player(
            lambda _c: [], table, lambda _f: "", speak, slot=place
        ),
        lambda _m: None,
        engine_config=_CfgSpy(),
    )
    for _ in range(25):
        assert seats_tbl.places(fake_view) == [2]
    assert calls["n"] == 1

    # --- 5. Astra P1: Structured hands.Told garrison receipts (`no_way`/`refused`/redirected `queued`) ---
    class _ToldWalkHands:
        def __init__(self, reply):
            self.reply = reply

        def stance(self, units, st):
            return True

        def order(self, orders):
            return [self.reply for _ in orders]

    g_pic = {
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "army": {"ranged": [101], "melee": [201, 202]},
        "positions": {101: (180, 180), 201: (180, 180), 202: (180, 180)},
    }
    g_gates = [
        {
            "id": 10,
            "tile": (190, 180),
            "type": facts.GATEHOUSE_SMALL_TYPE,
            "garrison_tile": (192, 182),
        }
    ]
    for bad_answer in ("no_way", "refused"):
        p_gar = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
        p_gar.slot = 2
        p_gar.hands = _ToldWalkHands(hands_mod.Told(bad_answer, (192, 182)))
        p_gar.garrison_fortifications(
            500, g_pic, gatehouses=g_gates, towers=[], assassin_threat=False, dispatch=True
        )
        assert p_gar._last_garrison_walk_ok is False
        assert p_gar._garrison_targets == {}

    p_gar_redir = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_gar_redir.slot = 2
    p_gar_redir.hands = _ToldWalkHands(hands_mod.Told("queued", (193, 183)))
    p_gar_redir.garrison_fortifications(
        500, g_pic, gatehouses=g_gates, towers=[], assassin_threat=False, dispatch=True
    )
    assert p_gar_redir._last_garrison_walk_ok is True
    assert p_gar_redir._garrison_targets[201] == ((193, 183), 500)

    # --- 6. P1-#5/#6 + Ascension 0k food protection (`BT_HUNTERSHUT` & full starter food) ---
    from dataclasses import replace

    asc_rules = replace(
        run.corpus.VANILLA,
        unit_gold_cost={**run.corpus.VANILLA.unit_gold_cost, facts.CROSSBOWMAN: 30},
    )
    p_asc = run.Player(
        lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2, rules=asc_rules
    )
    prices_asc = p_asc._live_unit_prices()
    assert facts.CROSSBOWMAN in prices_asc and prices_asc[facts.CROSSBOWMAN] == 30
    assert p_asc._combat_unit_count({facts.PEASANT: 80, facts.LORD: 1, facts.CROSSBOWMAN: 5}) == 5

    # Starter food (48 bread > 40) MUST NOT be sold when 0 food producers stand (Opus P0-5)
    sold_wares = []

    class _SellSpyHands:
        def sell(self, ware):
            sold_wares.append(ware)
            return True

    p_food = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_food.slot = 2
    p_food.hands = _SellSpyHands()
    p_food.cost = {code: 5 for code in p_food.types}
    p_food.wood_most = 20
    p_food.price = {
        code: {"gold": 0, "wood": 5, "stone": 0, "iron": 0, "pitch": 0} for code in p_food.types
    }
    pic_food = {
        "tick": 200,
        "gold": 0,
        "wood": 20,
        "stone": 0,
        "food": 48,
        "population": 10,
        "rations": 2,
        "goods": {works_mod.WOOD: 20, works_mod.BREAD: 48},
        "buildings": {facts.MARKET_TYPE: 1},
        "enemies": [1],
        "keeps": {1: (80, 80), 2: (180, 180)},
        "hostile": {},
        "threats": {},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
    }
    p_food.trade({"tick": 200}, pic_food)
    assert works_mod.BREAD not in sold_wares

    # --- 7. Real AIPackV2 (`ai/personalities/siege_fortress/ai.json`) ForcePlan Gate A & Gate B ---
    from ai.mind.decision import MindEngine

    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    assert sf_pack_path.is_file(), f"Missing real personality pack: {sf_pack_path}"

    real_table = run.building_table()

    def _make_sf_case(*, fire_peasants: int, open_jobs: int, gold: int, enemy_field=None):
        p_sf = run.Player(
            lambda _c: [],
            real_table,
            lambda _f: "",
            lambda _m: None,
            slot=2,
            profile=str(sf_pack_path),
        )
        assert p_sf.mind_pack is not None and isinstance(p_sf.mind_engine, MindEngine)
        p_sf.slot = 2
        sent_recruits = []

        class _RecruitHands:
            tick = 2000

            def recruit(self, kind, number):
                sent_recruits.append((kind, number))
                return number

        p_sf.hands = _RecruitHands()
        p_sf.council.strikes.offer = lambda _pic: (1, 12, "lord")
        p_sf.council.strikes.waits = lambda _pic: []
        p_sf.council.strikes.first = lambda _pic: True
        p_sf.council.strikes.wants_slaves = lambda _pic: False
        p_sf.council.strikes.claims = lambda: {}
        p_sf.council.wants_shooters = lambda _pic: 0
        p_sf.council.raids.waits = lambda _pic: 0
        p_sf.council.raids.offer = lambda _pic: None
        mil_params = {
            "primary_role": "siege_breach",
            "defence_chest_met": True,
            "commit_attack": True,
        }
        if enemy_field:
            # Explicit uncovered threat gold matching live MindEngine semantics for Gate B refusal
            threat_g = sum(
                int(cnt) * int(run.army.PRICE.get(k, 80)) for k, cnt in enemy_field.items()
            )
            standing_g = 6 * int(run.army.PRICE.get(facts.ARAB_ARCHER, 75))
            mil_params["uncovered_threat_gold"] = float(max(0, threat_g - standing_g))
        p_sf.mind_decision = SimpleNamespace(
            military_intent=SimpleNamespace(
                action="launch_strike",
                params=mil_params,
            ),
            castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
            team_intent=SimpleNamespace(action="coordinate_passive", params={}),
        )
        hut_type = p_sf.types[run.growth.HUT]
        pic_sf = {
            "tick": 2000,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (260, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": gold,
            "stone": 40,
            "wood": 80,
            "food": 60,
            "population": 24,
            "housing": 32,
            "idle_peasants": fire_peasants,
            "waiting_peasants": fire_peasants,
            "busy_peasants": 0,
            "units": {facts.PEASANT: fire_peasants, facts.LORD: 1, facts.ARAB_ARCHER: 6},
            "buildings": {facts.POST_TYPE: 1, hut_type: open_jobs},
            "goods": {15: gold},
            "army": {
                "melee": [],
                "ranged": [11, 12, 13, 14, 15, 16],
                "raiders": [],
                "assassins": [],
            },
            "positions": {i: (180, 180) for i in range(11, 17)},
            "kinds": {i: facts.ARAB_ARCHER for i in range(11, 17)},
            "hostile": {},
            "hostile_kinds": {},
            "threats": {},
            "guards": {},
            "claimed": {},
            "houses": {},
            "health": {},
            "field_most": {1: dict(enemy_field)} if enemy_field else {},
            "his_assassins": {},
            "lord_guard": None,
            "moat": None,
            "means": {"income": 100.0},
            "fills": False,
            "spades": 0,
            "ditch": 0,
            "moat_men": 0,
            "raiders_waiting": 0,
            "diggers": 0,
            "escort": 0,
            "opening": False,
            "strike": None,
            "strikers_waiting": 0,
            "strike_peasants": fire_peasants,
            "raid": None,
            "lord_tiles": {},
            "lords_health": {},
            "lords_full": {},
            "rulers": {},
            "out": {},
            "stake": {},
            "approaching": {},
            "approaching_kinds": {},
            "defence_kinds": {},
            "field_kinds": {},
            "struck": {},
        }
        view_sf = {
            "view": facts.MATCH_VIEW,
            "tick": 2000,
            "players": [
                {
                    "slot": 2,
                    "team": 1,
                    "population": 24,
                    "housing": 32,
                    "goods": [0] * 24,
                }
            ],
            "buildings": {"2:8": 1, f"2:{hut_type}": open_jobs},
            "units": {"2:1": fire_peasants},
        }
        p_sf.pictured = pic_sf
        p_sf.raise_men(view_sf, pic_sf)
        return p_sf, sent_recruits

    # Normal case: 6 peasants, 0 open jobs, 9600g -> doctrinal unit (ZERO assassins)
    _, rec_normal = _make_sf_case(fire_peasants=6, open_jobs=0, gold=9600)
    assert rec_normal and all(k != facts.ASSASSIN for k, _ in rec_normal)

    # Gate A (Opus P0-1): 2 peasants at fire, 16 open jobs (free=0!), 7729g -> doctrinal unit, ZERO assassins!
    _, rec_gate_a = _make_sf_case(fire_peasants=2, open_jobs=16, gold=7729)
    assert rec_gate_a and all(k != facts.ASSASSIN for k, _ in rec_gate_a)

    # Gate B (Opus P0-1): 7 peasants, 1358g, high chest reserve -> FAILS CLOSED (0 recruited, ZERO assassins!)
    p_gate_b, rec_gate_b = _make_sf_case(
        fire_peasants=7,
        open_jobs=0,
        gold=1358,
        enemy_field={facts.ARAB_SWORDSMAN: 30},
    )
    assert rec_gate_b == []
    assert getattr(p_gate_b, "last_mind_force_refusal", {}).get("reason") == "defence_chest_reserve"

    # --- 8. Astra P0-1: NotStamped in probe_balance & recruit_euro halts with zero subsequent recruits ---
    class _UnstampedPeekHands:
        def send(self, _cmds):
            raise hands_mod.NotStamped("unstamped peek")

    p_probe = run.Player(
        lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2, probe_rules=True
    )
    p_probe.slot = 2
    p_probe.hands = _UnstampedPeekHands()
    p_probe.probe_balance({"tick": 1})
    assert p_probe.stopped is True

    # recruit_euro NotStamped inside raise_men MUST halt and emit ZERO fallback Arabian Archers or quick levies
    class _EuroUnstampedHands:
        tick = 2000

        def __init__(self):
            self.calls = []

        def recruit(self, kind, number):
            self.calls.append((kind, number))
            raise hands_mod.NotStamped("unstamped euro")

    class _QuickSpy:
        works = True
        epoch = 1

        def __init__(self):
            self.enlisted = []

        def recruits(self, _slot):
            return [], 0

        def send_out(self, _slot, _goals):
            return None

        def stay(self, _slot, _stays):
            return None

        def weave(self, _slot, _weaves):
            return None

        def enlist(self, slot, levy, epoch=None, tick=None):
            self.enlisted.append((slot, levy, epoch))
            return True

    p_euro_halt = run.Player(lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2)
    p_euro_halt.slot = 2
    p_euro_halt.hands = _EuroUnstampedHands()
    q_spy = _QuickSpy()
    p_euro_halt.press = q_spy
    p_euro_halt._press_epoch = 1
    pic_euro = {
        "tick": 2000,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 2000,
        "stone": 0,
        "wood": 0,
        "food": 50,
        "population": 16,
        "housing": 24,
        "idle_peasants": 6,
        "waiting_peasants": 6,
        "busy_peasants": 0,
        "units": {facts.PEASANT: 6, facts.LORD: 1},
        "buildings": {facts.POST_TYPE: 1, facts.BARRACKS_TYPE: 1, facts.ARMOURY_TYPE: 1},
        "goods": {15: 2000, works_mod.CROSSBOWS: 5, works_mod.LEATHER: 5},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
        "positions": {},
        "kinds": {},
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "guards": {},
        "claimed": {},
        "houses": {},
        "health": {},
        "field_most": {},
        "his_assassins": {},
        "lord_guard": None,
        "moat": None,
        "means": {"income": 100.0},
        "fills": False,
        "spades": 0,
        "ditch": 0,
        "moat_men": 0,
        "raiders_waiting": 0,
        "diggers": 0,
        "escort": 0,
        "opening": False,
        "strike": None,
        "strikers_waiting": 0,
        "strike_peasants": 6,
        "raid": None,
        "lord_tiles": {},
        "lords_health": {},
        "lords_full": {},
        "rulers": {},
        "out": {},
        "stake": {},
        "approaching": {},
        "approaching_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "struck": {},
    }
    view_euro = {
        "view": facts.MATCH_VIEW,
        "tick": 2000,
        "players": [{"slot": 2, "team": 1, "population": 16, "housing": 24, "goods": [0] * 24}],
        "buildings": {"2:8": 1, "2:9": 1, "2:11": 1},
        "units": {"2:1": 6},
    }
    p_euro_halt.pictured = pic_euro
    p_euro_halt.raise_men(view_euro, pic_euro)
    assert p_euro_halt.stopped is True
    assert len(p_euro_halt.hands.calls) == 1  # ZERO subsequent Arab Archer recruit!
    assert all(levy is None for _, levy, _ in q_spy.enlisted)  # ZERO reinstated quick levy!

    # --- 9. Astra P1: Euro + quick `mustered` accumulates (2 + 5 == 7) & clears stale levy on exhaustion ---
    class _EuroOkHands:
        tick = 2000

        def recruit(self, kind, number):
            return min(2, number)

    p_acc = run.Player(lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2)
    p_acc.slot = 2
    p_acc.hands = _EuroOkHands()
    q_acc = _QuickSpy()
    p_acc.press = q_acc
    p_acc._press_epoch = 1
    p_acc.council.strikes.offer = lambda _pic: (1, 12, "lord")
    p_acc.council.strikes.waits = lambda _pic: []
    p_acc.council.strikes.first = lambda _pic: True
    p_acc.council.strikes.wants_slaves = lambda _pic: False
    p_acc.council.strikes.claims = lambda: {}
    p_acc.council.wants_shooters = lambda _pic: 0
    p_acc.council.raids.waits = lambda _pic: 0
    p_acc.council.raids.offer = lambda _pic: None
    p_acc.pictured = dict(pic_euro, goods={15: 2000, works_mod.CROSSBOWS: 2, works_mod.LEATHER: 2})
    p_acc.raise_men(
        dict(view_euro, units={"2:1": 7}),
        dict(
            pic_euro,
            idle_peasants=7,
            waiting_peasants=7,
            strike_peasants=7,
            units={facts.PEASANT: 7, facts.LORD: 1},
            goods={15: 2000, works_mod.CROSSBOWS: 2, works_mod.LEATHER: 2},
        ),
    )
    assert p_acc.mustered == 7  # 2 Euro + 5 quick!

    # Exhausting both free peasants via Euro clears any stale levy on quick hand
    p_exh = run.Player(lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2)
    p_exh.slot = 2
    p_exh.hands = _EuroOkHands()
    q_exh = _QuickSpy()
    p_exh.press = q_exh
    p_exh._press_epoch = 1
    p_exh.pictured = dict(pic_euro, idle_peasants=2, waiting_peasants=2, strike_peasants=2)
    p_exh.raise_men(
        dict(view_euro, units={"2:1": 2}),
        dict(
            pic_euro,
            idle_peasants=2,
            waiting_peasants=2,
            strike_peasants=2,
            units={facts.PEASANT: 2, facts.LORD: 1},
        ),
    )
    assert q_exh.enlisted and q_exh.enlisted[-1][1] is None

    # --- 10. Astra P0-5: Frozen leave + same-seed tick-1 restart rotates UID & does NOT inherit halt ---
    jdir_r = tmp_path / "frozen_restart_journals"
    jr = record.Journal(str(jdir_r), game_meta, now_fn, id_fn, lambda _m: None, "abcdef1", seat=2)
    pr = run.Player(
        lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2, journal=jr, frozen=True
    )
    v_run = dict(fake_view, tick=500)
    try:
        pr.step(v_run)
    except hands_mod.NoAnswer:
        pass
    assert pr.last is not None and pr.last["tick"] == 500 and pr.last["seed"] == fake_view["seed"]
    uid_first = pr._active_match_uid
    pr.halt(500, "test halt")
    assert pr.stopped is True
    # Leave match to lobby/menu, then start a fresh match with SAME (seed, map) at tick 1
    pr.step(dict(fake_view, view=3, tick=505))
    assert pr.outside is True
    try:
        pr.step(dict(fake_view, tick=1))
    except hands_mod.NoAnswer:
        pass
    uid_second = pr._active_match_uid
    jr.close()
    assert uid_first and uid_second and uid_first != uid_second
    assert pr.stopped is False  # MUST NOT inherit halt from previous match!
    assert len(list(jdir_r.rglob("*.jsonl*"))) == 2

    # --- 11. Astra Raid IndexError (`ai/brain/raid.py:440`) regression ---
    raid_mod = _loader.load_file("samurai_raid", str(ROOT / "ai" / "brain" / "raid.py"))
    ways_mod = _loader.load_file("samurai_ways", str(ROOT / "ai" / "brain" / "ways.py"))
    fear_obj = object.__new__(raid_mod.Fear)
    fear_obj.falls = [0] * (400 * 400)
    fear_obj.falls[ways_mod.cell((101, 100))] = 100
    fear_obj.plain = SimpleNamespace(lost=lambda tiles, _pace: [0.0, 1.0][: len(tiles)])
    fear_obj._way = lambda _a, _b: SimpleNamespace(tiles=[(100, 100), (101, 100)])
    fear_obj.stations = lambda tiles, _stage: [] if len(tiles) <= 1 else [tiles[-1]]
    assert fear_obj.meet(([(100, 100), (101, 100)], [0, 12]), starts=[(100, 100), (100, 101)]) == 0


# ---------------------------------------------------------------------------
# 11. Wave 4 Subagent 3 Regressions: Halt Safety, Fail-Closed Mind Pack,
#     Strict Garrison Receipts, Deficit Military Budget & Live Siege Pipeline
# ---------------------------------------------------------------------------


def test_wave4_astra_p0_1_halt_after_probe_balance_not_stamped_and_transport_fence():
    """Astra P0-1: `probe_balance()` hitting `NotStamped` inside `supplied()` halts IMMEDIATELY,
    returns `False` with ZERO follow-up `rohstoffkarte`/`costs`/`prices` queries, refuses entry
    into `play()`/`work()`/`fortify()`/`bastion()`/`build()`, and fences `watched()` transport."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    real_table = run.building_table()

    raw_calls: list[list[dict]] = []

    def raw_send(cmds):
        raw_calls.append(list(cmds))
        # First probe_balance peek triggers bridge UNSTAMPED warning!
        return [f"PEEK 0x00100000: 00000000 {hands_mod.UNSTAMPED}"]

    p = run.Player(
        raw_send,
        real_table,
        lambda _f: "",
        lambda _m: None,
        slot=2,
        probe_rules=True,
    )
    p.slot = 2
    p.home = (180, 180)
    p.hands = hands_mod.Hands(p.send, 2)

    view = {
        "view": facts.MATCH_VIEW,
        "tick": 10,
        "seed": 123,
        "map": "GreenHaven",
        "players": [
            {
                "slot": 2,
                "team": 1,
                "population": 12,
                "housing": 24,
                "goods": [0] * 24,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
            }
        ],
        "buildings": {"2:41": 1},
        "units": {"2:1": 6},
    }

    assert p.supplied(view) is False
    assert p.stopped is True
    # ONLY the single probe_balance peek batch went out — ZERO rohstoffkarte / costs / prices!
    assert len(raw_calls) == 1
    assert all("peek" in cmd for cmd in raw_calls[0])
    assert not any(
        k in cmd
        for batch in raw_calls
        for cmd in batch
        for k in ("rohstoffkarte", "baukosten", "baue", "werbe")
    )

    # Post-halt entry guards refuse play/work/fortify/bastion/build/siege with ZERO commands!
    pic = {
        "tick": 10,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 2000,
        "wood": 200,
        "stone": 100,
        "buildings": {facts.POST_TYPE: 1},
        "units": {facts.PEASANT: 6, facts.LORD: 1},
        "goods": {15: 2000},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
        "positions": {},
        "kinds": {},
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
    }
    assert p.play(view, None) is None
    assert p.work(view, pic, None) is None
    p.fortify(view, pic, False)
    p.bastion(view, pic)
    assert p.build(view, pic) == []
    assert p.manage_siege_production(10, view, pic, None) == []
    assert len(raw_calls) == 1

    # Direct post-halt send through watched() transport MUST raise NotStamped WITHOUT calling raw_send!
    with pytest.raises(hands_mod.NotStamped):
        p.hands.send([{"peek": 0x00100000}])
    assert len(raw_calls) == 1


def test_wave4_opus_p0_1_bound_mind_pack_fail_closed_when_mind_bundle_none():
    """Opus P0-1 gap: Bound non-stealth `SiegeFortress` with `mind_decision=None` MUST fail closed
    (ZERO legacy Assassin strike recruitment), while still allowing genuine survival defense."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    recruited: list[tuple[int, int]] = []

    class _RecruitSpy:
        tick = 1500

        def recruit(self, kind, number):
            recruited.append((kind, number))
            return number

    p = run.Player(
        lambda _c: [],
        real_table,
        lambda _f: "",
        lambda _m: None,
        slot=2,
        profile=str(sf_pack_path),
    )
    assert p.mind_pack is not None and p.mind_decision is None
    p.slot = 2
    p.hands = _RecruitSpy()
    p.council.strikes.offer = lambda _pic: (1, 12, "lord")
    p.council.strikes.waits = lambda _pic: []
    p.council.strikes.first = lambda _pic: True
    p.council.strikes.wants_slaves = lambda _pic: False
    p.council.strikes.claims = lambda: {}
    p.council.wants_shooters = lambda _pic: 0
    p.council.raids.waits = lambda _pic: 0
    p.council.raids.offer = lambda _pic: None

    base_pic = {
        "tick": 1500,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 2500,
        "stone": 40,
        "wood": 80,
        "food": 60,
        "population": 20,
        "housing": 32,
        "idle_peasants": 8,
        "waiting_peasants": 8,
        "busy_peasants": 0,
        "units": {facts.PEASANT: 8, facts.LORD: 1, facts.ARAB_ARCHER: 6},
        "buildings": {facts.POST_TYPE: 1},
        "goods": {15: 2500},
        "army": {
            "melee": [],
            "ranged": [11, 12, 13, 14, 15, 16],
            "raiders": [],
            "assassins": [],
        },
        "positions": {i: (180, 180) for i in range(11, 17)},
        "kinds": {i: facts.ARAB_ARCHER for i in range(11, 17)},
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "guards": {},
        "claimed": {},
        "houses": {},
        "health": {},
        "field_most": {},
        "his_assassins": {},
        "lord_guard": None,
        "moat": None,
        "means": {"income": 100.0},
        "fills": False,
        "spades": 0,
        "ditch": 0,
        "moat_men": 0,
        "raiders_waiting": 0,
        "diggers": 0,
        "escort": 0,
        "opening": False,
        "strike": None,
        "strikers_waiting": 0,
        "strike_peasants": 8,
        "raid": None,
        "lord_tiles": {},
        "lords_health": {},
        "lords_full": {},
        "rulers": {},
        "out": {},
        "stake": {},
        "approaching": {},
        "approaching_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "struck": {},
    }
    view = {
        "view": facts.MATCH_VIEW,
        "tick": 1500,
        "players": [{"slot": 2, "team": 1, "population": 20, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1},
        "units": {"2:1": 8},
    }

    # Case 1: Only legacy strike open while mind_decision is None -> MUST fail closed (NO Assassins!)
    p.pictured = base_pic
    p.raise_men(view, base_pic)
    assert recruited == []
    assert p.last_mind_force_refusal["reason"] == "mind_bundle_missing"

    # Case 2: Genuine survival home-defence threat while mind_decision is None -> STILL recruits defense!
    def_pic = dict(
        base_pic,
        me=2,
        units={facts.PEASANT: 8, facts.LORD: 1},
        army={"melee": [], "ranged": [], "raiders": [], "assassins": []},
        positions={},
        kinds={},
        approaching={1: 6},
        approaching_kinds={1: {facts.ARAB_SWORDSMAN: 6}},
        threats={
            2: [
                {"nr": 900 + i, "owner": 1, "type": facts.ARAB_SWORDSMAN, "x": 182, "y": 180}
                for i in range(6)
            ]
        },
        hostile={900 + i: (182, 180) for i in range(6)},
        hostile_kinds={900 + i: facts.ARAB_SWORDSMAN for i in range(6)},
    )
    p.pictured = def_pic
    p.raise_men(view, def_pic)
    assert recruited and all(k != facts.ASSASSIN for k, _ in recruited)


def test_wave4_astra_p1_garrison_none_and_truncated_results_never_cache_unconfirmed():
    """Astra P1: `garrison_fortifications()` with `None`, empty, or truncated `results` (e.g.
    1 refused or 1 queued for 2 walk orders) MUST NEVER cache unconfirmed assignments."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }

    g_pic = {
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "army": {"ranged": [101, 102], "melee": [201, 202]},
        "positions": {101: (180, 180), 102: (180, 180), 201: (180, 180), 202: (180, 180)},
    }
    g_gates = [
        {
            "id": 10,
            "tile": (190, 180),
            "type": facts.GATEHOUSE_SMALL_TYPE,
            "garrison_tile": (192, 182),
        }
    ]
    g_towers = [
        {
            "id": 20,
            "tile": (195, 180),
            "type": facts.TOWER_ROUND_TYPE,
            "attached": True,
            "garrison_tile": (197, 182),
        }
    ]

    class _ScriptedOrderHands:
        def __init__(self, reply):
            self.reply = reply
            self.seen_walks = []

        def stance(self, units, st):
            return True

        def order(self, orders):
            self.seen_walks.append(list(orders))
            return self.reply

    # Cases A, B, C: None, empty [], and truncated [Told("refused")] for 2 orders -> ZERO cached!
    for reply in (None, [], [hands_mod.Told("refused", (192, 182))]):
        p = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
        p.slot = 2
        spy = _ScriptedOrderHands(reply)
        p.hands = spy
        orders = p.garrison_fortifications(
            600, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
        )
        assert len(orders) == 2 and len(spy.seen_walks[0]) == 2
        assert p._last_garrison_walk_ok is False
        assert p._garrison_targets == {}

    # Case D: Truncated partial [Told("queued", (192, 182))] for 2 orders -> ONLY index 0 cached!
    p_part = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_part.slot = 2
    spy_part = _ScriptedOrderHands([hands_mod.Told("queued", (192, 182))])
    p_part.hands = spy_part
    orders_part = p_part.garrison_fortifications(
        600, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert len(orders_part) == 2
    assert p_part._last_garrison_walk_ok is False
    order0_units = set(orders_part[0].unit_ids)
    order1_units = set(orders_part[1].unit_ids)
    assert set(p_part._garrison_targets.keys()) == order0_units
    assert not (set(p_part._garrison_targets.keys()) & order1_units)

    # Case E: Complete confirmed [Told("queued"), Told("queued")] -> ALL cached & walk_ok == True!
    p_ok = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_ok.slot = 2
    p_ok.hands = _ScriptedOrderHands(
        [hands_mod.Told("queued", (192, 182)), hands_mod.Told("queued", (197, 182))]
    )
    orders_ok = p_ok.garrison_fortifications(
        600, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert p_ok._last_garrison_walk_ok is True
    assert set(p_ok._garrison_targets.keys()) == {nr for o in orders_ok for nr in o.unit_ids}


def test_wave4_priority2_deficit_military_budget_context_and_joint_target():
    """Priority 2: Deficit-based military budget credits live standing combat defenders (excluding
    civilians/lord), unblocks Ascension EcoBoomer (561g, 24 peasants, tick 17713), raises 1v3 cap,
    populates real `critical_job_vacancies`/`ready_combat_units`/`teams`, and wires `joint_target`."""
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    eco_pack = ROOT / "ai" / "personalities" / "eco_boomer" / "ai.json"
    real_table = run.building_table()

    sent_recruits: list[tuple[int, int]] = []

    class _RecruitSpy:
        tick = 17713

        def recruit(self, kind, number):
            sent_recruits.append((kind, number))
            return number

    p = run.Player(
        lambda _c: [],
        real_table,
        lambda _f: "",
        lambda _m: None,
        slot=2,
        profile=str(eco_pack),
    )
    p.slot = 2
    p.hands = _RecruitSpy()
    p.council.strikes.offer = lambda _pic: None
    p.council.strikes.waits = lambda _pic: []
    p.council.strikes.first = lambda _pic: False
    p.council.strikes.wants_slaves = lambda _pic: False
    p.council.strikes.claims = lambda: {}
    p.council.wants_shooters = lambda _pic: 0
    p.council.raids.waits = lambda _pic: 0
    p.council.raids.offer = lambda _pic: None

    # Verify civilians (PEASANT) & LORD contribute ZERO to standing_defense_value!
    live_prices = p._live_unit_prices()
    assert (
        p._standing_defense_value({facts.PEASANT: 80, facts.LORD: 1}, live_prices, p._live_fight())
        == 0.0
    )
    assert (
        p._standing_defense_value({facts.ARAB_ARCHER: 12}, live_prices, p._live_fight()) >= 12 * 75
    )

    # Exact v5 Ascension EcoBoomer scenario: tick 17713, gold=561, 24 free peasants,
    # historical enemy peak of 10 Arab Swordsmen (~800g) COVERED by 12 standing Arab Archers (900g)!
    p.mind_decision = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="build_defence_chest",
            params={
                "primary_role": "ranged_dps",
                "defence_chest_met": False,
                "commit_attack": False,
            },
        ),
        castle_intent=SimpleNamespace(action="expand_economy", params={}),
        team_intent=SimpleNamespace(action="coordinate_joint_target", params={"joint_target": 3}),
    )
    pic_v5 = {
        "tick": 17713,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 561,
        "stone": 30,
        "wood": 80,
        "food": 90,
        "population": 40,
        "housing": 60,
        "idle_peasants": 24,
        "waiting_peasants": 24,
        "busy_peasants": 0,
        "units": {facts.PEASANT: 24, facts.LORD: 1, facts.ARAB_ARCHER: 12},
        "buildings": {facts.POST_TYPE: 1},
        "goods": {15: 561},
        "army": {
            "melee": [],
            "ranged": list(range(101, 113)),
            "raiders": [],
            "assassins": [],
        },
        "positions": {i: (180, 180) for i in range(101, 113)},
        "kinds": {i: facts.ARAB_ARCHER for i in range(101, 113)},
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "guards": {},
        "claimed": {},
        "houses": {},
        "health": {},
        "field_most": {1: {facts.ARAB_SWORDSMAN: 10}},
        "his_assassins": {},
        "lord_guard": None,
        "moat": None,
        "means": {"income": 120.0},
        "fills": False,
        "spades": 0,
        "ditch": 0,
        "moat_men": 0,
        "raiders_waiting": 0,
        "diggers": 0,
        "escort": 0,
        "opening": False,
        "strike": None,
        "strikers_waiting": 0,
        "strike_peasants": 24,
        "raid": None,
        "lord_tiles": {},
        "lords_health": {},
        "lords_full": {},
        "rulers": {},
        "out": {},
        "stake": {},
        "approaching": {},
        "approaching_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "struck": {},
    }
    view_v5 = {
        "view": facts.MATCH_VIEW,
        "tick": 17713,
        "players": [{"slot": 2, "team": 1, "population": 40, "housing": 60, "goods": [0] * 24}],
        "buildings": {"2:8": 1},
        "units": {"2:1": 24},
    }
    p.pictured = pic_v5
    p.raise_men(view_v5, pic_v5)
    assert sent_recruits, (
        "EcoBoomer (561g, 24 peasants, covered defense) MUST recruit instead of refusing!"
    )
    assert sent_recruits[0][0] == facts.ARAB_ARCHER

    # Raised 1v3 coalition cap: 50 standing archers in 1v3 MUST NOT stall at legacy 36 cap!
    sent_recruits.clear()
    pic_1v3 = dict(
        pic_v5,
        enemies=[1, 3, 4],
        keeps={1: (260, 180), 2: (180, 180), 3: (260, 260), 4: (180, 260)},
        gold=5000,
        units={facts.PEASANT: 24, facts.LORD: 1, facts.ARAB_ARCHER: 50},
        field_most={},
    )
    p.mind_decision = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "ranged_dps", "defence_chest_met": True, "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="expand_economy", params={}),
        team_intent=SimpleNamespace(action="coordinate_joint_target", params={"joint_target": 3}),
    )
    p.pictured = pic_1v3
    p.asked = None
    p.raise_men(view_v5, pic_1v3)
    assert sent_recruits and sent_recruits[0][1] >= 1

    # Verify sight() populates real `critical_job_vacancies`, `ready_combat_units`, and full `teams`
    # (including `self.slot`), and `_build_mind_context()` forwards `critical_job_vacancies`!
    hut_bt = p.types[run.growth.HUT]
    apple_bt = p.types[run.growth.APPLE_FARM]
    view_ctx = {
        "view": facts.MATCH_VIEW,
        "tick": 1800,
        "seed": 7,
        "map": "GreenHaven",
        "players": [
            {
                "slot": 1,
                "team": 1,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 16,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
            },
            {
                "slot": 2,
                "team": 1,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 16,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
            },
            {
                "slot": 3,
                "team": 2,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 16,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
            },
        ],
        # 2 woodcutters + 2 apple farms built, 0 workers staffed -> 4 critical job vacancies!
        "buildings": {
            "1:41": 1,
            "2:41": 1,
            "3:41": 1,
            f"2:{hut_bt}": 2,
            f"2:{apple_bt}": 2,
            "2:8": 1,
        },
        "units": {"2:1": 6, f"2:{facts.LORD}": 1, f"2:{facts.ARAB_ARCHER}": 7},
    }
    p.castles = {1: (120, 180), 2: (180, 180), 3: (260, 180)}
    p.home = (180, 180)
    pic_ctx = p.sight(view_ctx, None)
    assert pic_ctx["teams"][2] == 1 and pic_ctx["teams"][1] == 1 and pic_ctx["teams"][3] == 2
    assert pic_ctx["ready_combat_units"] == 7
    assert pic_ctx["critical_job_vacancies"] == 4
    ctx = p._build_mind_context(pic_ctx, view=view_ctx)
    assert ctx.critical_job_vacancies == 4

    # Verify lead() wires `Mind.team_intent.joint_target` -> `picture["joint_target"]` for Council!
    seen_pics = []
    orig_decide = p.council.decide
    p.council.decide = lambda pic: (seen_pics.append(pic), [])[1]
    try:
        p.mind_decision = SimpleNamespace(
            military_intent=SimpleNamespace(action="launch_strike", params={"commit_attack": True}),
            castle_intent=SimpleNamespace(action="expand_economy", params={}),
            team_intent=SimpleNamespace(
                action="coordinate_joint_target", params={"joint_target": 3}
            ),
        )
        p.lead(view_ctx, pic_ctx)
    finally:
        p.council.decide = orig_decide
    assert seen_pics and seen_pics[-1].get("joint_target") == 3


def test_wave4_priority3_live_siege_production_pipeline_end_to_end(tmp_path):
    """Priority 3: Real `manage_siege_production()` pipeline builds Engineers' Guild (BT=24, mapper 88)
    -> recruits Engineers (UT=30) -> mounts Tower Ballista (UT=61, command 42 via `hands.siege_tent()`)
    -> places Field Catapult Siege Tent (mapper 190, BT=80, 3x3 via command 28), with balance-agnostic
    costs, strict `record.check()` journal validation, stone reload reserve, and combined-arms plan."""
    from dataclasses import replace
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    record = _loader.load_file("samurai_record", str(ROOT / "ai" / "record" / "record.py"))
    works_mod = _loader.load_file("samurai_works", str(ROOT / "ai" / "brain" / "works.py"))

    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    # Use Ascension-like balance costs: (wood, stone, iron, pitch, gold)
    # Engineers' Guild 10w+50g, Engineer 100g, Ballista 80g, Catapult 10s+150g
    asc_rules = replace(
        run.corpus.VANILLA,
        building_costs={
            **run.corpus.VANILLA.building_costs,
            facts.ENGINEERS_GUILD_TYPE: (10, 0, 0, 0, 50),
            facts.BALLISTA_BUILDING_TYPE: (0, 0, 0, 0, 80),
            run.corpus.schema.BT_CATAPULT: (0, 10, 0, 0, 150),
        },
        unit_gold_cost={
            **run.corpus.VANILLA.unit_gold_cost,
            facts.ENGINEER: 100,
        },
    )

    sent_cmds: list[dict] = []

    def fake_send(cmds):
        out = []
        for cmd in cmds:
            sent_cmds.append(cmd)
            if "platzsuche" in cmd:
                ps = cmd["platzsuche"]
                if ps["mapper"] == 88:  # Engineers' Guild 5x5
                    out.append("PLATZSUCHE um (180,180) geprueft: (162,180) (156,180)")
                elif ps["mapper"] == facts.M_MAPPER_CATAPULT:  # Catapult tent 3x3
                    out.append("PLATZSUCHE um (196,180) geprueft: (196,184) (200,184)")
                else:
                    out.append("PLATZSUCHE um (180,180) geprueft: (170,170)")
            elif "baue" in cmd:
                out.append("BAUE Tick 2500: abgesetzt=true")
            elif "werbe" in cmd:
                out.append("WERBE Tick 2500: Typ 30 in Gebaeude 0 - abgesetzt=true")
            elif "siegeTent" in cmd:
                out.append("SIEGETENT Tick 2500: abgesetzt=true")
            elif "reloadSiege" in cmd:
                out.append("RELOADSIEGE Tick 2500: abgesetzt=true")
        return out

    import datetime

    jdir = tmp_path / "siege_journal"
    journal = record.Journal(
        str(jdir),
        {"instance": "test", "folder": "c:/game", "exe_bytes": 8383664, "extensions": []},
        lambda: datetime.datetime(2026, 12, 31, 4, 0, 0, tzinfo=datetime.timezone.utc),
        lambda: "siege-uid-001",
        lambda _m: None,
        "abcdef1",
        seat=2,
    )
    journal.enter(
        {
            "map": "GreenHaven",
            "seed": 42,
            "tick": 2500,
            "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32}],
            "buildings": {"2:41": 1},
            "units": {"2:1": 8},
        },
        [{"place": 2, "ai_type": 0, "current_ai": 16, "population": 24, "housing": 32}],
    )
    p = run.Player(
        fake_send,
        real_table,
        lambda _f: "",
        lambda _m: None,
        slot=2,
        journal=journal,
        profile=str(sf_pack_path),
        rules=asc_rules,
    )
    p.slot = 2
    p.home = (180, 180)
    p.quarter_at = (176, 180)
    p.hands = hands_mod.Hands(p.send, 2)

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={
                "primary_role": "siege_breach",
                "defence_chest_met": True,
                "commit_attack": True,
            },
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )

    base_view = {
        "view": facts.MATCH_VIEW,
        "tick": 2500,
        "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1},
        "units": {"2:1": 8},
    }

    # --- Step A: No Engineers' Guild -> builds BT_ENGINEERSGUILD (24, mapper 88, 5x5) using Ascension 50g cost! ---
    pic_a = {
        "tick": 2500,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 65,  # Affordable under Ascension (50g + 10 reserve), would FAIL under Vanilla 100g!
        "wood": 25,
        "stone": 30,
        "idle_peasants": 8,
        "buildings": {facts.POST_TYPE: 1},
        "units": {facts.PEASANT: 8, facts.LORD: 1},
        "goods": {works_mod.WOOD: 25, works_mod.STONE: 30, 15: 65},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    act_a = p.manage_siege_production(2500, base_view, pic_a, mind_siege)
    assert act_a == ["engineers_guild"]
    baue_a = [c["baue"] for c in sent_cmds if "baue" in c]
    assert len(baue_a) == 1
    assert (
        baue_a[0]["mapper"] == 88
        and baue_a[0]["groesse"] == 5
        and (baue_a[0]["x"], baue_a[0]["y"]) == (162, 180)
    )
    assert pic_a["gold"] == 15 and pic_a["wood"] == 15  # deducted Ascension 50g + 10w!

    # --- Step B: Engineers' Guild stands -> recruits Engineers (UT_E_ENGINEER = 30) ---
    sent_cmds.clear()
    pic_b = dict(
        pic_a,
        tick=2600,
        gold=500,
        wood=40,
        stone=40,
        buildings={facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
        units={facts.PEASANT: 8, facts.LORD: 1},
    )
    act_b = p.manage_siege_production(2600, dict(base_view, tick=2600), pic_b, mind_siege)
    assert "recruit_engineers" in act_b
    werbe_b = [c["werbe"] for c in sent_cmds if "werbe" in c]
    assert werbe_b == [{"typ": facts.ENGINEER, "gebaeude": 0}] * 2
    assert pic_b["gold"] == 300  # 2 * 100g Ascension cost deducted!

    # --- Step C & D: Engineers ready -> mounts Tower Ballista (UT_S_BALLISTA = 61, cmd 42)
    #     on active unoccupied attached Square Tower AND places Field Catapult Tent (mapper 190, cmd 28)! ---
    sent_cmds.clear()
    p.coming.clear()
    p._engineer_recruit_tick = 2600  # cooldown active so Step B does not interfere
    pic_cd = dict(
        pic_b,
        tick=2700,
        gold=800,
        stone=40,
        units={facts.PEASANT: 8, facts.LORD: 1, facts.ENGINEER: 6},
        fortress_towers=[
            # Unattached tower -> MUST be skipped!
            {
                "id": 19,
                "tile": (205, 180),
                "type": facts.TOWER_SQUARE_TYPE,
                "attached": False,
                "state": 2,
                "observed_height": 192,
            },
            # Already occupied tower -> MUST be skipped!
            {
                "id": 20,
                "tile": (200, 180),
                "type": facts.TOWER_SQUARE_TYPE,
                "attached": True,
                "state": 2,
                "engine_type": facts.BALLISTA,
                "observed_height": 192,
            },
            # Active, attached, unoccupied Square Tower -> MUST receive Tower Ballista!
            {
                "id": 21,
                "tile": (195, 180),
                "type": facts.TOWER_SQUARE_TYPE,
                "attached": True,
                "state": 2,
                "observed_height": 192,
            },
        ],
    )
    act_cd = p.manage_siege_production(2700, dict(base_view, tick=2700), pic_cd, mind_siege)
    assert "tower_ballista" in act_cd and "catapult_tent" in act_cd

    siege_tents = [c["siegeTent"] for c in sent_cmds if "siegeTent" in c]
    expected_roof = fortress.walkable_roof_tile((195, 180), facts.TOWER_SQUARE_TYPE)
    assert siege_tents == [
        {
            "typ": facts.BALLISTA,
            "x": expected_roof[0],
            "y": expected_roof[1],
            "height": 192,
            "tower": 21,
        }
    ]
    assert facts.BALLISTA == 61  # OpenSHC UT_S_BALLISTA (NOT 39 which is Catapult!)

    cat_builds = [c["baue"] for c in sent_cmds if "baue" in c]
    assert len(cat_builds) == 1
    assert cat_builds[0]["mapper"] == facts.M_MAPPER_CATAPULT == 190
    assert cat_builds[0]["groesse"] == 3
    assert (cat_builds[0]["x"], cat_builds[0]["y"]) == (196, 184)

    # Every emitted journal record MUST pass strict `record.check()` schema validation!
    journal.close()
    files = list(jdir.rglob("*.jsonl*"))
    assert len(files) == 1
    entries = record.read(str(files[0]))
    for row in entries:
        record.check(row)

    # Verify trade() preserves boulder reload stone (10 stone per active siege engine)
    sold_wares: list[int] = []

    class _SellSpy:
        def sell(self, ware):
            sold_wares.append(ware)
            return True

    p_tr = run.Player(lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2)
    p_tr.slot = 2
    p_tr.hands = _SellSpy()
    p_tr.cost = {code: 5 for code in p_tr.types}
    p_tr.wood_most = 20
    p_tr.price = {
        code: {"gold": 0, "wood": 5, "stone": 0, "iron": 0, "pitch": 0} for code in p_tr.types
    }
    pic_tr = {
        "tick": 3000,
        "gold": 500,
        "wood": 20,
        "stone": 20,
        "food": 40,
        "population": 16,
        "rations": 2,
        "goods": {works_mod.WOOD: 20, works_mod.STONE: 20, works_mod.BREAD: 40},
        "buildings": {
            facts.MARKET_TYPE: 1,
            facts.BARRACKS_TYPE: 1,
            p_tr.types[run.growth.APPLE_FARM]: 2,
        },
        "enemies": [1],
        "keeps": {1: (80, 80), 2: (180, 180)},
        "hostile": {},
        "threats": {},
        "army": {"melee": [], "ranged": [], "raiders": [], "assassins": []},
        "siege_engines": [
            {"nr": 50, "type": facts.CATAPULT, "stone_ammo": 3},
            {"nr": 51, "type": facts.CATAPULT, "stone_ammo": 18},
        ],
    }
    p_tr.trade({"tick": 3000}, pic_tr)
    assert works_mod.STONE not in sold_wares

    # Verify SiegeFortress combined-arms force plan does NOT double-count Arab Swordsmen as siege_breach!
    rec_sf: list[tuple[int, int]] = []

    class _SfHands:
        tick = 3100

        def recruit(self, kind, number):
            rec_sf.append((kind, number))
            return number

    p_sf = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p_sf.slot = 2
    p_sf.hands = _SfHands()
    p_sf.council.strikes.offer = lambda _pic: None
    p_sf.council.strikes.waits = lambda _pic: []
    p_sf.council.strikes.first = lambda _pic: False
    p_sf.council.strikes.wants_slaves = lambda _pic: False
    p_sf.council.strikes.claims = lambda: {}
    p_sf.council.wants_shooters = lambda _pic: 0
    p_sf.council.raids.waits = lambda _pic: 0
    p_sf.council.raids.offer = lambda _pic: None
    p_sf.mind_decision = mind_siege
    pic_ca = {
        "tick": 3100,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 4000,
        "stone": 40,
        "wood": 80,
        "food": 80,
        "population": 30,
        "housing": 40,
        "idle_peasants": 8,
        "waiting_peasants": 8,
        "busy_peasants": 0,
        # 12 Arab Swordsmen + 2 Catapults, but ONLY 2 Arab Archers -> needs ranged cover (NOT more swordsmen!)
        "units": {
            facts.PEASANT: 8,
            facts.LORD: 1,
            facts.ARAB_SWORDSMAN: 12,
            facts.ARAB_ARCHER: 2,
            facts.CATAPULT: 2,
        },
        "buildings": {facts.POST_TYPE: 1},
        "goods": {15: 4000},
        "army": {
            "melee": list(range(201, 213)),
            "ranged": [101, 102],
            "raiders": [],
            "assassins": [],
        },
        "positions": {i: (180, 180) for i in (*range(201, 213), 101, 102)},
        "kinds": {
            **{i: facts.ARAB_SWORDSMAN for i in range(201, 213)},
            101: facts.ARAB_ARCHER,
            102: facts.ARAB_ARCHER,
        },
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "guards": {},
        "claimed": {},
        "houses": {},
        "health": {},
        "field_most": {},
        "his_assassins": {},
        "lord_guard": None,
        "moat": None,
        "means": {"income": 150.0},
        "fills": False,
        "spades": 0,
        "ditch": 0,
        "moat_men": 0,
        "raiders_waiting": 0,
        "diggers": 0,
        "escort": 0,
        "opening": False,
        "strike": None,
        "strikers_waiting": 0,
        "strike_peasants": 8,
        "raid": None,
        "lord_tiles": {},
        "lords_health": {},
        "lords_full": {},
        "rulers": {},
        "out": {},
        "stake": {},
        "approaching": {},
        "approaching_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "struck": {},
    }
    p_sf.pictured = pic_ca
    p_sf.raise_men(
        {
            "view": facts.MATCH_VIEW,
            "tick": 3100,
            "players": [{"slot": 2, "team": 1, "population": 30, "housing": 40, "goods": [0] * 24}],
            "buildings": {"2:8": 1},
            "units": {"2:1": 8},
        },
        pic_ca,
    )
    assert rec_sf and rec_sf[0][0] == facts.ARAB_ARCHER


# ---------------------------------------------------------------------------
# Wave 5: Ballista Occupancy Fix, Live Engineer Construction/Manning & Sight/Lead Siege Wiring
# ---------------------------------------------------------------------------


def test_wave5_tower_ballista_occupancy_blocks_duplicate_mounts_across_ticks():
    """Wave 5: Tower Ballista occupancy checks live own UT_S_BALLISTA (61) / UT_S_MANGONEL (41)
    within Chebyshev distance <= 4 of the tower plus >= 400-tick spawn cooldown, emitting ZERO
    duplicate `siege_tent()` calls across repeated ticks."""
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    siege_tent_calls: list[tuple[int, tuple[int, int], int | None]] = []

    class _SpyHands:
        tick = 3000

        def siege_tent(self, unit_type, tile, height=None, tower=None):
            siege_tent_calls.append((unit_type, tuple(tile), tower))
            return True

        def recruit(self, _kind, _num):
            return 0

        def build(self, _spec, _place):
            return False

        def place(self, *_a, **_kw):
            return None

    p = run.Player(
        lambda _c: [],
        real_table,
        lambda _f: "",
        lambda _m: None,
        slot=2,
        order_ticks=120,
        profile=str(sf_pack_path),
    )
    p.slot = 2
    p.home = (180, 180)
    p.hands = _SpyHands()
    p._engineer_recruit_tick = 3000

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )

    def _pic(tick):
        return {
            "tick": tick,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (260, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": 2000,
            "wood": 80,
            "stone": 80,
            "idle_peasants": 0,
            "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
            "units": {facts.LORD: 1, facts.ENGINEER: 6},
            "goods": {15: 2000},
            "hostile": {},
            "fortress_towers": [
                {
                    "id": 21,
                    "tile": (195, 180),
                    "type": facts.TOWER_SQUARE_TYPE,
                    "attached": True,
                    "state": 2,
                    "observed_height": 192,
                }
            ],
            "enemy_fortifications": {1: 12.0},
        }

    base_view = {
        "view": facts.MATCH_VIEW,
        "tick": 3000,
        "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1, "2:24": 1},
        "units": {"2:30": 6},
    }

    # 1. Tick 3000: unoccupied tower 21 mounts ONE Tower Ballista (UT=61)
    p.manage_siege_production(
        3000,
        base_view,
        _pic(3000),
        mind_siege,
        seen={
            "units": {"columns": ["number", "owner", "type", "x", "y", "state"], "rows": []},
            "buildings": {"columns": ["number", "owner", "type", "x", "y"], "rows": []},
        },
    )
    assert len(siege_tent_calls) == 1
    assert siege_tent_calls[0] == (
        facts.BALLISTA,
        fortress.walkable_roof_tile((195, 180), facts.TOWER_SQUARE_TYPE),
        21,
    )

    # 2. Ticks 3100, 3250, 3350 (< 400-tick cooldown, before Ballista shows up): ZERO duplicates!
    for t in (3100, 3250, 3350):
        p.hands.tick = t
        p.manage_siege_production(
            t,
            dict(base_view, tick=t),
            _pic(t),
            mind_siege,
            seen={
                "units": {"columns": ["number", "owner", "type", "x", "y", "state"], "rows": []},
                "buildings": {"columns": ["number", "owner", "type", "x", "y"], "rows": []},
            },
        )
    assert len(siege_tent_calls) == 1

    # 3. Past cooldown (ticks 3500, 4000, 5000): live own UT_S_BALLISTA (61) exists near tower
    #    (at (198, 183) — Chebyshev dist 3 from (195, 180), on tower footprint) -> ZERO duplicates!
    seen_occupied = {
        "units": {
            "columns": ["number", "owner", "type", "x", "y", "state"],
            "rows": [
                [401, 2, facts.BALLISTA, 198, 183, 6],
            ],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y"], "rows": []},
    }
    for t in (3500, 4000, 5000):
        p.hands.tick = t
        p.manage_siege_production(
            t, dict(base_view, tick=t), _pic(t), mind_siege, seen=seen_occupied
        )
    assert len(siege_tent_calls) == 1

    # 4. Also verify UT_S_MANGONEL (41) inside the tower footprint [195..199, 180..184] marks tower
    #    occupied, while an adjacent/outside mangonel (192, 182) and enemy/far ballistas do NOT!
    assert (
        p._tower_has_mounted_engine(
            {"id": 21, "tile": (195, 180), "type": facts.TOWER_SQUARE_TYPE},
            {
                "units": {
                    "columns": ["number", "owner", "type", "x", "y"],
                    "rows": [[402, 2, facts.MANGONEL, 197, 182]],
                }
            },
        )
        is True
    )
    assert (
        p._tower_has_mounted_engine(
            {"id": 21, "tile": (195, 180), "type": facts.TOWER_SQUARE_TYPE},
            {
                "units": {
                    "columns": ["number", "owner", "type", "x", "y"],
                    "rows": [
                        [402, 2, facts.MANGONEL, 192, 182],  # outside tower footprint (x < 195)
                        [403, 1, facts.BALLISTA, 195, 180],  # enemy ballista
                        [404, 2, facts.BALLISTA, 215, 215],  # far own ballista
                    ],
                }
            },
        )
        is False
    )


def test_wave5_engineer_construct_siege_tent_and_man_ballista_without_spam(tmp_path):
    """Wave 5: `manage_siege_production()` dispatches `construct_siege` (art=15) for own
    BT_CATAPULT (80) tents AND `man_siege` (art=16) for unmanned UT_S_BALLISTA (61) units
    using distinct idle Engineers without double-booking or spamming, and passes `record.check()`."""
    import datetime
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    record = _loader.load_file("samurai_record", str(ROOT / "ai" / "record" / "record.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    construct_calls: list[tuple[list[int], int]] = []
    man_calls: list[tuple[list[int], int]] = []
    said: list[str] = []

    class _EngHands:
        tick = 4000

        def construct_siege(self, unit_ids, building_id):
            construct_calls.append((list(unit_ids), int(building_id)))
            return True

        def man_siege(self, unit_ids, engine_unit_id):
            man_calls.append((list(unit_ids), int(engine_unit_id)))
            return True

        def siege_tent(self, *_a, **_kw):
            return False

        def recruit(self, *_a, **_kw):
            return 0

        def build(self, *_a, **_kw):
            return False

        def place(self, *_a, **_kw):
            return None

    jdir = tmp_path / "eng_journal"
    journal = record.Journal(
        str(jdir),
        {"instance": "test", "folder": "c:/game", "exe_bytes": 8383664, "extensions": []},
        lambda: datetime.datetime(2026, 12, 31, 5, 0, 0, tzinfo=datetime.timezone.utc),
        lambda: "eng-uid-001",
        lambda _m: None,
        "abcdef2",
        seat=2,
    )
    journal.enter(
        {
            "map": "GreenHaven",
            "seed": 99,
            "tick": 4000,
            "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32}],
            "buildings": {"2:41": 1},
            "units": {"2:30": 6},
        },
        [{"place": 2, "ai_type": 0, "current_ai": 16, "population": 24, "housing": 32}],
    )

    p = run.Player(
        lambda _c: [],
        real_table,
        lambda _f: "",
        said.append,
        slot=2,
        journal=journal,
        profile=str(sf_pack_path),
    )
    p.slot = 2
    p.home = (180, 180)
    p.hands = _EngHands()
    p._engineer_recruit_tick = 4000

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )

    # 6 idle engineers at guild (170,180), 1 Catapult Tent #700 (BT=80) at (196,184),
    # 1 unmanned Tower Ballista #800 (UT=61, state=6) at (195,180)
    seen = {
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "state",
                "target_kind",
                "target_unit",
                "target_building",
            ],
            "rows": [
                [301, 2, facts.ENGINEER, 170, 180, 1, 0, 0, 0],
                [302, 2, facts.ENGINEER, 171, 180, 1, 0, 0, 0],
                [303, 2, facts.ENGINEER, 172, 180, 1, 0, 0, 0],
                [304, 2, facts.ENGINEER, 173, 180, 1, 0, 0, 0],
                [305, 2, facts.ENGINEER, 174, 180, 1, 0, 0, 0],
                [306, 2, facts.ENGINEER, 175, 180, 1, 0, 0, 0],
                [800, 2, facts.BALLISTA, 195, 180, 6, 0, 0, 0],
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health"],
            "rows": [
                [700, 2, run.corpus.schema.BT_CATAPULT, 196, 184, 500],
            ],
        },
    }
    pic = {
        "tick": 4000,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 200,  # too low for new tent/ballista so Step E runs in isolation
        "wood": 20,
        "stone": 20,
        "idle_peasants": 0,
        "buildings": {
            facts.POST_TYPE: 1,
            facts.ENGINEERS_GUILD_TYPE: 1,
            run.corpus.schema.BT_CATAPULT: 1,
        },
        "units": {facts.LORD: 1, facts.ENGINEER: 6, facts.BALLISTA: 1},
        "goods": {15: 200},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    view = {
        "view": facts.MATCH_VIEW,
        "tick": 4000,
        "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1, "2:24": 1, "2:80": 1},
        "units": {"2:30": 6, "2:61": 1},
    }

    acts = p.manage_siege_production(4000, view, dict(pic), mind_siege, seen=seen)
    assert "construct_siege" in acts and "man_siege" in acts
    assert len(construct_calls) == 1 and construct_calls[0][1] == 700
    assert len(construct_calls[0][0]) == 2
    assert len(man_calls) == 1 and man_calls[0][1] == 800
    assert len(man_calls[0][0]) == 2
    # Distinct engineer pairs (zero double-booking!)
    assert set(construct_calls[0][0]).isdisjoint(set(man_calls[0][0]))
    assert any("Katapult-Belagerungszelt 700" in line for line in said)
    assert any("Turmballiste 800" in line for line in said)

    # Repeated ticks (4050, 4150, 4250) MUST NOT spam already-assigned pairs!
    for t in (4050, 4150, 4250):
        acts_rep = p.manage_siege_production(
            t, dict(view, tick=t), dict(pic, tick=t), mind_siege, seen=seen
        )
        assert "construct_siege" not in acts_rep
        assert "man_siege" not in acts_rep
    assert len(construct_calls) == 1 and len(man_calls) == 1

    # Once 2 engineers stand within distance <= 2 of Ballista #800, even after > 600 ticks -> NO re-man!
    seen_manned = {
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "state",
                "target_kind",
                "target_unit",
                "target_building",
            ],
            "rows": [
                [301, 2, facts.ENGINEER, 170, 180, 1, 0, 0, 0],
                [302, 2, facts.ENGINEER, 171, 180, 1, 0, 0, 0],
                [303, 2, facts.ENGINEER, 195, 180, 5, 0, 0, 0],  # manning Ballista #800!
                [304, 2, facts.ENGINEER, 196, 180, 5, 0, 0, 0],  # manning Ballista #800!
                [800, 2, facts.BALLISTA, 195, 180, 8, 0, 0, 0],  # manned & aiming!
            ],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y", "health"], "rows": []},
    }
    p.manage_siege_production(
        4800, dict(view, tick=4800), dict(pic, tick=4800), mind_siege, seen=seen_manned
    )
    assert len(man_calls) == 1

    # Verify strict journal validation on all recorded construct_siege / man_siege orders!
    journal.close()
    files = list(jdir.rglob("*.jsonl*"))
    assert len(files) == 1
    for row in record.read(str(files[0])):
        record.check(row)

    # Also verify raw `hands.send` fallback when `construct_siege` / `man_siege` aren't on `hands`!
    raw_sent: list[dict] = []

    class _RawSendHands:
        tick = 5000

        def send(self, cmds):
            raw_sent.extend(cmds)
            return ["ANGRIFF eingereiht Tick 5000: 2 Einheiten, Schlange 1"] * len(cmds)

        def stamped(self, lines):
            return " ".join(lines)

    p_raw = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p_raw.slot = 2
    p_raw.home = (180, 180)
    p_raw.hands = _RawSendHands()
    p_raw._engineer_recruit_tick = 5000
    acts_raw = p_raw.manage_siege_production(
        5000, dict(view, tick=5000), dict(pic, tick=5000), mind_siege, seen=seen
    )
    assert "construct_siege" in acts_raw and "man_siege" in acts_raw
    assert any(c.get("angriff", {}).get("zelt") == 700 for c in raw_sent)
    assert any(c.get("angriff", {}).get("besetzen") == 800 for c in raw_sent)

    # Verify `sight()` populates `own_mobile_siege` (excluding stationary Ballista 61 & Trader 42)
    # and `enemy_fortifications` (public Gatehouses 45/46 & Towers 74..78, NEVER hidden traps 67/68),
    # and `hand_on()` dispatches `raze` building attacks as `angriff.gebaeude`!
    p_sight = run.Player(lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2)
    p_sight.slot = 2
    p_sight.home = (100, 100)
    p_sight.castles = {2: (100, 100), 3: (260, 260)}
    dispatched_orders: list[list[tuple]] = []

    class _OrderSpy:
        stopped = None

        def ground(self, _read, _lo, _hi):
            raise hands.NoAnswer("wegkarte")

        def order(self, batch):
            dispatched_orders.append(list(batch))
            return [hands.Told("queued", None, 1) for _ in batch]

    p_sight.hands = _OrderSpy()
    view_s = {
        "view": facts.MATCH_VIEW,
        "tick": 5200,
        "seed": 77,
        "map": "GreenHaven",
        "players": [
            {
                "slot": 2,
                "team": 1,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 20,
                "housing": 32,
                "tax_level": 3,
                "rations": 2,
            },
            {
                "slot": 3,
                "team": 2,
                "human_entry": -1,
                "current_ai": 8,
                "ai_type": 9,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 20,
                "housing": 32,
                "tax_level": 3,
                "rations": 2,
            },
        ],
        "buildings": {"2:41": 1, "2:8": 1, "3:41": 1, "3:45": 1, "3:78": 1, "3:67": 2},
        "units": {"2:55": 1, "2:39": 2, "2:59": 1, "2:61": 1, "3:55": 1},
    }
    seen_s = {
        "tick": 5200,
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "health",
                "state",
                "walk_x",
                "walk_y",
                "melee_target",
            ],
            "rows": [
                [1, 2, facts.LORD, 100, 100, 150000, 1, 100, 100, 0],
                [2, 3, facts.LORD, 260, 260, 150000, 1, 260, 260, 0],
                [401, 2, facts.CATAPULT, 140, 140, 10000, 0, 140, 140, 0],
                [402, 2, facts.CATAPULT, 142, 140, 10000, 6, 142, 140, 0],  # unmanned -> excluded!
                [403, 2, facts.BATTERING_RAM, 144, 140, 150000, 1, 144, 140, 0],
                [
                    404,
                    2,
                    facts.BALLISTA,
                    110,
                    110,
                    10000,
                    0,
                    110,
                    110,
                    0,
                ],  # stationary -> excluded!
                [405, 2, 42, 112, 110, 5000, 1, 112, 110, 0],  # UT_TRADER=42 -> excluded!
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health", "uid"],
            "rows": [
                [10, 2, 41, 100, 100, 5000, 1],
                [20, 3, 41, 260, 260, 5000, 2],
                [501, 3, facts.GATEHOUSE_LARGE_TYPE, 248, 250, 2000, 3],
                [502, 3, facts.TOWER_ROUND_TYPE, 252, 246, 2000, 4],
                [
                    503,
                    3,
                    facts.KILLING_PIT,
                    245,
                    245,
                    100,
                    5,
                ],  # hidden trap 67 -> MUST be excluded!
                [
                    504,
                    3,
                    facts.PITCH_DITCH,
                    246,
                    245,
                    100,
                    6,
                ],  # hidden trap 68 -> MUST be excluded!
            ],
        },
    }
    pic_s = p_sight.sight(view_s, seen_s)
    assert pic_s["own_mobile_siege"] == [401, 403]
    assert pic_s["positions"][401] == (140, 140)
    assert pic_s["positions"][403] == (144, 140)
    assert 404 not in pic_s["own_mobile_siege"] and 405 not in pic_s["own_mobile_siege"]
    enemy_forts_3 = pic_s["enemy_fortifications"][3]
    assert {f["nr"] for f in enemy_forts_3} == {501, 502}
    assert all(f["type"] not in (67, 68) for f in enemy_forts_3)

    # Verify hand_on() dispatches `raze` building attack orders cleanly to `hands.order(..., "building", ...)`
    p_sight.hand_on(
        5200,
        [
            {
                "mode": "strike",
                "verb": "raze",
                "building": 502,
                "units": [401],
                "because": {"reason": "campaign_assault", "tick": 5200, "place": 3},
            },
            {
                "mode": "strike",
                "verb": "raze",
                "building": 501,
                "units": [101, 102],
                "because": {"reason": "campaign_assault", "tick": 5200, "place": 3},
            },
        ],
        {401: (140, 140), 101: (240, 250), 102: (241, 250)},
    )
    assert dispatched_orders == [[([401], "building", 502), ([101, 102], "building", 501)]]


# ---------------------------------------------------------------------------
# Wave 6: Garrison Ownership, Fail-Closed Siege, Real Ballista Crew (`state==6`),
#         Engineer & Tower Ballista Backoff, Roof-Tile Height, Live `catapult_range`
# ---------------------------------------------------------------------------


def test_wave6_astra_p1_garrison_orders_match_confirmed_receipts_and_combat_availability():
    """Astra P1: `garrison_orders` ONLY persists confirmed `'queued'` receipts (1:1 with
    `_garrison_targets`), so refused/None/empty/truncated garrison walk orders NEVER exclude
    unconfirmed soldiers from combat in `lead()`."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }

    g_gates = [
        {
            "id": 10,
            "tile": (190, 180),
            "type": facts.GATEHOUSE_SMALL_TYPE,
            "garrison_tile": (192, 182),
        }
    ]
    g_towers = [
        {
            "id": 20,
            "tile": (195, 180),
            "type": facts.TOWER_ROUND_TYPE,
            "attached": True,
            "garrison_tile": (197, 182),
        }
    ]
    g_pic = {
        "me": 2,
        "tick": 700,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "army": {"ranged": [101, 102], "melee": [201, 202], "raiders": []},
        "positions": {101: (180, 180), 102: (180, 180), 201: (180, 180), 202: (180, 180)},
        "kinds": {
            101: facts.ARAB_ARCHER,
            102: facts.ARAB_ARCHER,
            201: facts.ARAB_SWORDSMAN,
            202: facts.ARAB_SWORDSMAN,
        },
        "hostile": {},
        "hostile_kinds": {},
        "threats": {},
        "guards": {},
        "fortress_gates": g_gates,
        "fortress_towers": g_towers,
    }
    view = {"tick": 700}

    class _ScriptedHands:
        def __init__(self, reply):
            self.reply = reply
            self.stopped = None

        def stance(self, units, st):
            return True

        def order(self, orders):
            return self.reply

    # 1. dispatch=False planning pass MUST NOT mutate garrison_orders!
    p_plan = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_plan.slot = 2
    p_plan.hands = _ScriptedHands(None)
    planned = p_plan.garrison_fortifications(
        700, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=False
    )
    assert len(planned) == 2
    assert p_plan.garrison_orders == []

    # 2. None, [], or refused receipts -> garrison_orders == [] & lead() leaves ALL soldiers free for combat!
    for reply in (
        None,
        [],
        [hands_mod.Told("refused", (192, 182)), hands_mod.Told("refused", (197, 182))],
    ):
        p = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
        p.slot = 2
        p.hands = _ScriptedHands(reply)
        p.garrison_fortifications(
            700, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
        )
        assert p.garrison_orders == []
        assert p._garrison_targets == {}
        captured = []
        p.council.decide = lambda pic, out=captured: (out.append(pic), [])[1]
        p.lead(view, g_pic)
        assert captured and captured[-1]["garrisoned_units"] == frozenset()

    # 3. Partial confirmation (order 0 queued, order 1 refused) -> ONLY order 0 persisted in garrison_orders!
    p_part = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_part.slot = 2
    p_part.hands = _ScriptedHands(
        [hands_mod.Told("queued", (192, 182)), hands_mod.Told("refused", (197, 182))]
    )
    all_orders = p_part.garrison_fortifications(
        700, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert len(p_part.garrison_orders) == 1
    assert p_part.garrison_orders[0] == all_orders[0]
    assert set(p_part._garrison_targets) == set(all_orders[0].unit_ids)
    captured_part = []
    p_part.council.decide = lambda pic: (captured_part.append(pic), [])[1]
    p_part.lead(view, g_pic)
    assert captured_part[-1]["garrisoned_units"] == frozenset(all_orders[0].unit_ids)
    assert set(all_orders[1].unit_ids).isdisjoint(captured_part[-1]["garrisoned_units"])

    # 4. Full confirmation -> BOTH orders persisted in garrison_orders & excluded from field combat!
    p_ok = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p_ok.slot = 2
    p_ok.hands = _ScriptedHands(
        [hands_mod.Told("queued", (192, 182)), hands_mod.Told("queued", (197, 182))]
    )
    ok_orders = p_ok.garrison_fortifications(
        700, g_pic, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert p_ok.garrison_orders == ok_orders
    captured_ok = []
    p_ok.council.decide = lambda pic: (captured_ok.append(pic), [])[1]
    p_ok.lead(view, g_pic)
    assert captured_ok[-1]["garrisoned_units"] == frozenset(
        nr for o in ok_orders for nr in o.unit_ids
    )


def test_wave6_astra_p1_fail_closed_siege_production_when_mind_bundle_none():
    """Astra P1: When `mind_pack` is bound and `mind_bundle is None`, `manage_siege_production()`
    MUST fail closed (return `[]` and send zero guild/engineer/ballista/catapult/man_siege commands)."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()
    calls: list[tuple] = []

    class _FailIfCalledHands:
        tick = 2500

        def build(self, *a, **kw):
            calls.append(("build", a, kw))
            return True

        def recruit(self, *a, **kw):
            calls.append(("recruit", a, kw))
            return 2

        def siege_tent(self, *a, **kw):
            calls.append(("siege_tent", a, kw))
            return True

        def construct_siege(self, *a, **kw):
            calls.append(("construct_siege", a, kw))
            return True

        def man_siege(self, *a, **kw):
            calls.append(("man_siege", a, kw))
            return True

        def place(self, *a, **kw):
            calls.append(("place", a, kw))
            return (170, 180)

    p = run.Player(
        lambda _c: [],
        real_table,
        lambda _f: "",
        lambda _m: None,
        slot=2,
        profile=str(sf_pack_path),
    )
    assert p.mind_pack is not None
    p.slot = 2
    p.home = (180, 180)
    p.hands = _FailIfCalledHands()

    view = {
        "view": facts.MATCH_VIEW,
        "tick": 2500,
        "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1, "2:24": 1},
        "units": {"2:1": 8, "2:30": 6, "2:61": 1},
    }
    pic = {
        "tick": 2500,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 2500,
        "wood": 80,
        "stone": 80,
        "idle_peasants": 8,
        "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
        "units": {facts.PEASANT: 8, facts.LORD: 1, facts.ENGINEER: 6, facts.BALLISTA: 1},
        "goods": {15: 2500},
        "hostile": {},
        "fortress_towers": [
            {
                "id": 21,
                "tile": (195, 180),
                "type": facts.TOWER_SQUARE_TYPE,
                "attached": True,
                "state": 2,
            }
        ],
        "enemy_fortifications": {1: 12.0},
    }
    seen = {
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "state",
                "target_kind",
                "target_unit",
                "target_building",
            ],
            "rows": [
                [301, 2, facts.ENGINEER, 170, 180, 1, 0, 0, 0],
                [302, 2, facts.ENGINEER, 171, 180, 1, 0, 0, 0],
                [800, 2, facts.BALLISTA, 198, 183, 6, 0, 0, 0],
            ],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y"], "rows": []},
    }

    assert p.manage_siege_production(2500, view, pic, mind_bundle=None, seen=seen) == []
    assert calls == []


def test_wave6_real_ballista_crew_detection_uses_state_6_not_proximity():
    """Astra P1 (`OpenSHC UpdateBallista.cpp:47-54,108-255`):
    - Unmanned Ballista (`state == 6`) WITH 2 idle engineers 1 tile away MUST dispatch `man_siege`!
    - Already-manned Ballista (`state == 0` / `7` / `2` / `8`) MUST NOT dispatch `man_siege`!
    - Disappearing Ballista (`state == 110`) MUST NOT dispatch `man_siege`!
    - Idle engineers near a manned Ballista remain available for `construct_siege`!"""
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    man_calls: list[tuple[list[int], int]] = []
    construct_calls: list[tuple[list[int], int]] = []

    class _CrewSpyHands:
        tick = 4000

        def man_siege(self, unit_ids, engine_unit_id):
            man_calls.append((list(unit_ids), int(engine_unit_id)))
            return True

        def construct_siege(self, unit_ids, building_id):
            construct_calls.append((list(unit_ids), int(building_id)))
            return True

        def siege_tent(self, *_a, **_kw):
            return False

        def recruit(self, *_a, **_kw):
            return 0

        def build(self, *_a, **_kw):
            return False

        def place(self, *_a, **_kw):
            return None

    p = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p.slot = 2
    p.home = (180, 180)
    p.hands = _CrewSpyHands()
    p._engineer_recruit_tick = 4000

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )
    base_pic = {
        "tick": 4000,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 200,
        "wood": 20,
        "stone": 20,
        "idle_peasants": 0,
        "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
        "units": {facts.LORD: 1, facts.ENGINEER: 4, facts.BALLISTA: 3},
        "goods": {15: 200},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    view = {
        "view": facts.MATCH_VIEW,
        "tick": 4000,
        "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1, "2:24": 1},
        "units": {"2:30": 4, "2:61": 3},
    }

    # Case 1: Ballista #801 is state==6 (UNMANNED) with 2 IDLE engineers standing ONLY 1 tile away!
    # Ballista #802 is state==0 (ALREADY MANNED, 0 engineers nearby); Ballista #803 is state==110 (DISAPPEAR).
    seen_case1 = {
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "state",
                "target_kind",
                "target_unit",
                "target_building",
            ],
            "rows": [
                [301, 2, facts.ENGINEER, 198, 184, 1, 0, 0, 0],  # idle, 1 tile from #801!
                [302, 2, facts.ENGINEER, 199, 183, 1, 0, 0, 0],  # idle, 1 tile from #801!
                [801, 2, facts.BALLISTA, 198, 183, 6, 0, 0, 0],  # state 6 -> UNMANNED!
                [802, 2, facts.BALLISTA, 210, 183, 0, 0, 0, 0],  # state 0 -> ALREADY MANNED!
                [803, 2, facts.BALLISTA, 220, 183, 110, 0, 0, 0],  # state 110 -> DISAPPEAR!
            ],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y"], "rows": []},
    }
    acts1 = p.manage_siege_production(4000, view, dict(base_pic), mind_siege, seen=seen_case1)
    assert "man_siege" in acts1
    assert man_calls == [([301, 302], 801)]

    # Case 2: Ballista #801 transitions to state==0 (manned) -> engineers standing 1 tile away near #802
    # (state==0) are NOT trapped in proximity exclusion and are dispatched to build Catapult Tent #700!
    man_calls.clear()
    seen_case2 = {
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "state",
                "target_kind",
                "target_unit",
                "target_building",
            ],
            "rows": [
                [
                    301,
                    2,
                    facts.ENGINEER,
                    198,
                    183,
                    109,
                    0,
                    0,
                    0,
                ],  # manning #801 (US_JESTER_ROAM_TO)
                [302, 2, facts.ENGINEER, 198, 183, 109, 0, 0, 0],  # manning #801
                [303, 2, facts.ENGINEER, 210, 184, 1, 0, 0, 0],  # idle, 1 tile from manned #802!
                [304, 2, facts.ENGINEER, 211, 183, 1, 0, 0, 0],  # idle, 1 tile from manned #802!
                [801, 2, facts.BALLISTA, 198, 183, 0, 0, 0, 0],  # manned
                [802, 2, facts.BALLISTA, 210, 183, 7, 0, 0, 0],  # manned (US_LOOK_AROUNDUnk)
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health"],
            "rows": [[700, 2, run.corpus.schema.BT_CATAPULT, 196, 184, 500]],
        },
    }
    acts2 = p.manage_siege_production(
        4050, dict(view, tick=4050), dict(base_pic, tick=4050), mind_siege, seen=seen_case2
    )
    assert "man_siege" not in acts2 and man_calls == []
    assert "construct_siege" in acts2
    assert construct_calls == [([303, 304], 700)]


def test_wave6_opus_p1_engineer_recruit_confirmation_and_exponential_backoff():
    """Opus P1-1: Step B MUST confirm engineer recruitment from snapshots, clear phantom
    `coming`/`mustered` reservations after 80 ticks of silent failure, back off exponentially
    (160 -> 320 -> 640 -> 1200 ticks), and reset streak on confirmed arrival."""
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    recruited_at: list[int] = []

    class _EngRecruitSpy:
        tick = 1000

        def recruit(self, kind, num):
            assert kind == facts.ENGINEER
            recruited_at.append(self.tick)
            return num

        def siege_tent(self, *_a, **_kw):
            return False

        def build(self, *_a, **_kw):
            return False

        def place(self, *_a, **_kw):
            return None

    p = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p.slot = 2
    p.home = (180, 180)
    spy = _EngRecruitSpy()
    p.hands = spy

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )

    def _step(tick, own_eng=0):
        spy.tick = tick
        pic = {
            "tick": tick,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (260, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": 2000,
            "wood": 80,
            "stone": 80,
            "idle_peasants": 10,
            "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
            "units": {facts.LORD: 1, facts.PEASANT: 10, facts.ENGINEER: own_eng},
            "goods": {15: 2000},
            "hostile": {},
            "fortress_towers": [],
            "enemy_fortifications": {1: 12.0},
        }
        view = {
            "view": facts.MATCH_VIEW,
            "tick": tick,
            "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
            "buildings": {"2:8": 1, "2:24": 1},
            "units": {"2:1": 10, "2:30": own_eng},
        }
        return p.manage_siege_production(tick, view, pic, mind_siege)

    # 1. Tick 1000: orders 2 engineers -> pending active
    assert "recruit_engineers" in _step(1000, own_eng=0)
    assert recruited_at == [1000]
    assert p._engineer_pending == (1000, 0, 2)
    assert p.coming.get(facts.ENGINEER) == 2 and p.mustered == 2

    # 2. Ticks 1040, 1079 (< 80 ticks elapsed): MUST NOT stack another order!
    assert "recruit_engineers" not in _step(1040, own_eng=0)
    assert "recruit_engineers" not in _step(1079, own_eng=0)
    assert recruited_at == [1000]

    # 3. Tick 1080 (>= 80 ticks, still 0 engineers): clears phantom coming/mustered & backs off 160 ticks!
    assert "recruit_engineers" not in _step(1080, own_eng=0)
    assert p._engineer_pending is None
    assert p.coming.get(facts.ENGINEER, 0) == 0
    assert p.mustered == 0
    assert p._engineer_fail_streak == 1
    assert p._engineer_backoff_until == (1080, 1240)

    # 4. During backoff (tick 1239): NO recruit; at tick 1240: retries -> fails at 1320 -> backoff 320 ticks!
    assert "recruit_engineers" not in _step(1239, own_eng=0)
    assert "recruit_engineers" in _step(1240, own_eng=0)
    assert recruited_at == [1000, 1240]
    assert "recruit_engineers" not in _step(1320, own_eng=0)
    assert p._engineer_fail_streak == 2
    assert p._engineer_backoff_until == (1320, 1640)  # 320 ticks!

    # 5. Fail #3 -> 640 ticks; Fail #4 -> capped at 1200 ticks!
    assert "recruit_engineers" in _step(1640, own_eng=0)
    _step(1720, own_eng=0)
    assert p._engineer_fail_streak == 3 and p._engineer_backoff_until == (1720, 2360)  # 640 ticks
    assert "recruit_engineers" in _step(2360, own_eng=0)
    _step(2440, own_eng=0)
    assert p._engineer_fail_streak == 4 and p._engineer_backoff_until == (2440, 3640)  # 1200 cap!

    # 6. Confirmed arrival resets fail streak & backoff cleanly, allowing normal recruitment again!
    assert "recruit_engineers" in _step(3640, own_eng=0)
    assert p._engineer_pending == (3640, 0, 2)
    _step(3660, own_eng=2)  # Engineers materialized within 40-tick normal cooldown!
    assert p._engineer_pending is None
    assert p._engineer_fail_streak == 0
    assert p._engineer_backoff_until is None
    assert p.coming.get(facts.ENGINEER, 0) == 0
    # Once 40-tick normal cooldown passes, immediately recruits next pair without backoff delay!
    assert "recruit_engineers" in _step(3680, own_eng=2)
    assert p._engineer_pending == (3680, 2, 2)


def test_wave6_opus_p1_tower_ballista_roof_height_and_backoff_plus_catapult_range():
    """Opus P1-2 + Task 5:
    1. `_observed_tower_height(tower, tile=order.tile)` reads road_map height at `order.tile` (roof tile).
    2. Silent Ballista mount failures (>=120 ticks) and repeated losses (>=2) back off that tower
       (`min(3000, 600 * 2**(fails-1))`) instead of infinite rebuys.
    3. `sight()` and `lead()` populate live `picture["catapult_range"]` from `self.rules.unit_range`."""
    from dataclasses import replace
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    # 1. `_observed_tower_height(tower, tile=order.tile)` prefers `tile` over `tower["tile"]`
    p_h = run.Player(lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2)
    heights = [0] * (facts.MAP_TILES * facts.MAP_TILES)
    corner = (195, 180)
    roof = fortress.walkable_roof_tile(corner, facts.TOWER_SQUARE_TYPE)
    heights[run.roads.ways.cell(corner)] = 8
    heights[run.roads.ways.cell(roof)] = 16
    p_h.roads.map = SimpleNamespace(height=heights)
    assert p_h._observed_tower_height({"tile": corner}, tile=roof) == 16
    assert p_h._observed_tower_height({"tile": corner}) == 8

    # 2. Tower Ballista silent failure & repeated-loss backoff
    mounts: list[tuple[int, int, tuple[int, int]]] = []

    class _MountSpy:
        tick = 1000

        def siege_tent(self, unit_type, tile, height=None, tower=None):
            mounts.append((self.tick, int(tower), tuple(tile)))
            return True

        def recruit(self, *_a, **_kw):
            return 0

        def build(self, *_a, **_kw):
            return False

        def place(self, *_a, **_kw):
            return None

    p = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p.slot = 2
    p.home = (180, 180)
    spy = _MountSpy()
    p.hands = spy
    p._engineer_recruit_tick = 1000

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )

    def _run_mount_tick(tick, has_ballista=False):
        spy.tick = tick
        p._engineer_recruit_tick = tick
        pic = {
            "tick": tick,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (260, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "gold": 5000,
            "wood": 80,
            "stone": 80,
            "idle_peasants": 0,
            "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
            "units": {facts.LORD: 1, facts.ENGINEER: 6, facts.BALLISTA: 1 if has_ballista else 0},
            "goods": {15: 5000},
            "hostile": {},
            "fortress_towers": [
                {
                    "id": 21,
                    "tile": corner,
                    "type": facts.TOWER_SQUARE_TYPE,
                    "attached": True,
                    "state": 2,
                    "observed_height": 16,
                }
            ],
            "enemy_fortifications": {1: 12.0},
        }
        view = {
            "view": facts.MATCH_VIEW,
            "tick": tick,
            "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
            "buildings": {"2:8": 1, "2:24": 1},
            "units": {"2:30": 6},
        }
        seen = {
            "units": {
                "columns": ["number", "owner", "type", "x", "y", "state"],
                "rows": [[901, 2, facts.BALLISTA, roof[0], roof[1], 0]] if has_ballista else [],
            },
            "buildings": {"columns": ["number", "owner", "type", "x", "y"], "rows": []},
        }
        return p.manage_siege_production(tick, view, pic, mind_siege, seen=seen)

    # 2A. Repeated loss/despawn scenario:
    # Mount #1 (tick 1000) -> observed (1050) -> vanishes (2050, loss #1 -> allowed 1 remount) ->
    # observed (2100) -> vanishes AGAIN (3100, loss #2 >= 2 -> backed off 600 ticks until 3700!)
    assert "tower_ballista" in _run_mount_tick(1000, has_ballista=False)
    assert mounts[-1] == (1000, 21, roof)
    _run_mount_tick(1050, has_ballista=True)
    assert "tower_ballista" in _run_mount_tick(2050, has_ballista=False)
    assert len(mounts) == 2
    _run_mount_tick(2100, has_ballista=True)
    assert "tower_ballista" not in _run_mount_tick(3100, has_ballista=False)
    assert p._tower_mount_failures[21] == 1
    assert p._tower_mount_cooldown_until[21] == (3100, 3700)
    assert "tower_ballista" not in _run_mount_tick(3699, has_ballista=False)
    assert len(mounts) == 2  # Never blindly rebuys during 600-tick backoff!

    # 2B. Silent mount failure at tick 3700 (never appears by tick 3820 >= 120 ticks) -> fails=2, 1200-tick backoff!
    assert "tower_ballista" in _run_mount_tick(3700, has_ballista=False)
    assert len(mounts) == 3
    assert "tower_ballista" not in _run_mount_tick(3820, has_ballista=False)
    assert p._tower_mount_failures[21] == 2
    assert p._tower_mount_cooldown_until[21] == (3820, 5020)  # 1200 ticks!
    assert "tower_ballista" not in _run_mount_tick(5019, has_ballista=False)
    assert len(mounts) == 3

    # 3. Live `catapult_range` forwarded in BOTH `sight()` AND `lead()` from `self.rules.unit_range`!
    custom_rules = replace(
        run.corpus.VANILLA,
        unit_range={**run.corpus.VANILLA.unit_range, facts.CATAPULT: 60},
    )
    p_rng = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, rules=custom_rules
    )
    p_rng.slot = 2
    p_rng.home = (100, 100)
    p_rng.castles = {2: (100, 100), 3: (260, 260)}
    view_r = {
        "view": facts.MATCH_VIEW,
        "tick": 1200,
        "seed": 55,
        "map": "GreenHaven",
        "players": [
            {
                "slot": 2,
                "team": 1,
                "human_entry": 1,
                "current_ai": 0,
                "ai_type": 0,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 16,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
            },
            {
                "slot": 3,
                "team": 2,
                "human_entry": -1,
                "current_ai": 8,
                "ai_type": 9,
                "goods": [0] * 24,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 16,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
            },
        ],
        "buildings": {"2:41": 1, "3:41": 1},
        "units": {"2:55": 1, "3:55": 1},
    }
    pic_r = p_rng.sight(view_r, None)
    assert pic_r["catapult_range"] == 60
    seen_in_lead: list[dict] = []
    p_rng.council.decide = lambda pic: (seen_in_lead.append(pic), [])[1]
    pic_without_key = dict(pic_r)
    pic_without_key.pop("catapult_range", None)
    p_rng.lead(view_r, pic_without_key)
    assert seen_in_lead and seen_in_lead[-1]["catapult_range"] == 60


def test_wave6_ascension_catapult_buys_missing_stone_at_market():
    """Wave 6.1: Under Ascension (`BT_CATAPULT` costs 10 stone + 150 gold), when `have_stone < 10`
    and the player has a marketplace + sufficient spare gold, Step D buys the missing stone."""
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    bought_calls: list[tuple[int, int]] = []

    class _MarketSpy:
        def buy(self, ware, lots):
            bought_calls.append((ware, lots))
            return lots

        def recruit(self, *_a, **_kw):
            return 0

        def siege_tent(self, *_a, **_kw):
            return False

        def build(self, *_a, **_kw):
            return False

        def place(self, *_a, **_kw):
            return None

    p = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p.slot = 2
    p.home = (180, 180)
    p.hands = _MarketSpy()
    p.buying = {run.works.STONE: 14}
    p.prices = {run.works.STONE: 7}
    p._siege_building_cost = lambda btype: (
        {"wood": 0, "stone": 10, "iron": 0, "pitch": 0, "gold": 150}
        if btype == run.corpus.schema.BT_CATAPULT
        else {"wood": 0, "stone": 0, "iron": 0, "pitch": 0, "gold": 80}
    )

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
    )
    pic = {
        "tick": 5000,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (280, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 2500,
        "wood": 80,
        "stone": 0,
        "goods": {run.works.STONE: 0},
        "idle_peasants": 6,
        "buildings": {
            facts.POST_TYPE: 1,
            facts.ENGINEERS_GUILD_TYPE: 1,
            run.economy.MARKET_TYPE: 1,
        },
        "units": {facts.ENGINEER: 4},
        "fortress_towers": [],
        "enemy_fortifications": {1: {facts.TOWER_SQUARE_TYPE: 2}},
    }
    acts = p.manage_siege_production(5000, {"tick": 5000, "players": []}, pic, mind_siege, seen={})
    assert "buy_catapult_stone" in acts
    assert bought_calls == [(run.works.STONE, 2)]
    assert pic["gold"] == 2500 - 10 * 14


def test_wave6_2_stale_engineer_target_kind_15_16_deadlock_recovery():
    """Wave 6.2 Opus Blocker #1 + Astra P1 (`OpenSHC UpdateEngineer.cpp` / `UnitState.hpp`):
    - Engineers that aborted back to `state == 105` (`US_RALLYING`) while retaining stale
      `target_kind == 15` or `16` MUST NOT deadlock `idle_engineers` or `already`!
    - Within the 60-tick start grace period, newly assigned `state == 105` engineers are NOT
      double-dispatched; once `tick - assigned_tick >= 60`, stalled `state == 105` assignments
      are pruned immediately from BOTH `_engineer_assigned` and `_engine_manned_assigned`!
    - Actively walking (`state == 101`) engineers with `target_kind in (15, 16)` remain busy
      and counted in `already`.
    - Astra exact probe: 2 stalled engineers (`state=105, target_kind=16`) + 2 idle engineers
      (`state=1`) cleanly emit replacement `man_siege` AND `construct_siege` orders."""
    from types import SimpleNamespace

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    sf_pack_path = ROOT / "ai" / "personalities" / "siege_fortress" / "ai.json"
    real_table = run.building_table()

    man_calls: list[tuple[list[int], int]] = []
    construct_calls: list[tuple[list[int], int]] = []

    class _SpyHands:
        tick = 4000

        def man_siege(self, unit_ids, engine_unit_id):
            man_calls.append((list(unit_ids), int(engine_unit_id)))
            return True

        def construct_siege(self, unit_ids, building_id):
            construct_calls.append((list(unit_ids), int(building_id)))
            return True

        def siege_tent(self, *_a, **_kw):
            return False

        def recruit(self, *_a, **_kw):
            return 0

        def build(self, *_a, **_kw):
            return False

        def place(self, *_a, **_kw):
            return None

    mind_siege = SimpleNamespace(
        military_intent=SimpleNamespace(
            action="launch_strike",
            params={"primary_role": "siege_breach", "commit_attack": True},
        ),
        castle_intent=SimpleNamespace(action="build_and_man_tower", params={}),
        team_intent=SimpleNamespace(action="coordinate_passive", params={}),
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
    base_pic = {
        "tick": 4000,
        "blind": False,
        "home": (180, 180),
        "keeps": {1: (260, 180), 2: (180, 180)},
        "enemies": [1],
        "allies": [],
        "gold": 200,
        "wood": 20,
        "stone": 20,
        "idle_peasants": 0,
        "buildings": {facts.POST_TYPE: 1, facts.ENGINEERS_GUILD_TYPE: 1},
        "units": {facts.LORD: 1, facts.ENGINEER: 2, facts.BALLISTA: 1},
        "goods": {15: 200},
        "hostile": {},
        "fortress_towers": [],
        "enemy_fortifications": {1: 12.0},
    }
    base_view = {
        "view": facts.MATCH_VIEW,
        "tick": 4000,
        "players": [{"slot": 2, "team": 1, "population": 24, "housing": 32, "goods": [0] * 24}],
        "buildings": {"2:8": 1, "2:24": 1},
        "units": {"2:30": 2, "2:61": 1},
    }

    # --- 1. Opus staggered-arrival deadlock & immediate >= 60 tick pruning ---
    p = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p.slot = 2
    p.home = (180, 180)
    p.hands = _SpyHands()
    p._engineer_recruit_tick = 4000

    # Two engineers sitting in state=105 (US_RALLYING) with stale target_kind=16 pointing at Ballista #800
    seen_stalled = {
        "units": {
            "columns": cols,
            "rows": [
                [301, 2, facts.ENGINEER, 178, 180, 105, 16, 800, 0],
                [302, 2, facts.ENGINEER, 179, 180, 105, 16, 800, 0],
                [800, 2, facts.BALLISTA, 195, 180, 6, 0, 0, 0],  # unmanned!
            ],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y", "health"], "rows": []},
    }
    # Fresh dispatch (simulates post-expiry stale state=105 + target_kind=16): MUST dispatch immediately!
    acts0 = p.manage_siege_production(
        4000, base_view, dict(base_pic), mind_siege, seen=seen_stalled
    )
    assert "man_siege" in acts0
    assert man_calls == [([302, 301], 800)]

    # Within 60-tick start grace (tick 4030): MUST NOT double-spam while order is in flight!
    acts_grace = p.manage_siege_production(
        4030, dict(base_view, tick=4030), dict(base_pic, tick=4030), mind_siege, seen=seen_stalled
    )
    assert "man_siege" not in acts_grace
    assert len(man_calls) == 1

    # At tick 4065 (>= 60 ticks later), still in state=105 -> stalled assignments pruned immediately and retried!
    acts_retry = p.manage_siege_production(
        4065, dict(base_view, tick=4065), dict(base_pic, tick=4065), mind_siege, seen=seen_stalled
    )
    assert "man_siege" in acts_retry
    assert man_calls == [([302, 301], 800), ([302, 301], 800)]

    # Actively walking (state=101, target_kind=16) after assignment expiry -> MUST count as active (no spam!)
    p._engineer_assigned.clear()
    p._engine_manned_assigned.clear()
    seen_walking = {
        "units": {
            "columns": cols,
            "rows": [
                [301, 2, facts.ENGINEER, 185, 180, 101, 16, 800, 0],
                [302, 2, facts.ENGINEER, 186, 180, 101, 16, 800, 0],
                [800, 2, facts.BALLISTA, 195, 180, 6, 0, 0, 0],
            ],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y", "health"], "rows": []},
    }
    acts_walk = p.manage_siege_production(
        4700, dict(base_view, tick=4700), dict(base_pic, tick=4700), mind_siege, seen=seen_walking
    )
    assert "man_siege" not in acts_walk
    assert len(man_calls) == 2

    # Once Ballista #800 is manned (state=0) OR a Catapult Tent #700 needs builders,
    # stalled engineers with stale target_kind=16 (and stale target_kind=15) ARE free to build Tent #700!
    seen_tent = {
        "units": {
            "columns": cols,
            "rows": [
                [301, 2, facts.ENGINEER, 178, 180, 105, 16, 800, 0],
                [302, 2, facts.ENGINEER, 179, 180, 105, 15, 0, 700],
                [800, 2, facts.BALLISTA, 195, 180, 0, 0, 0, 0],  # already manned!
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health"],
            "rows": [[700, 2, run.corpus.schema.BT_CATAPULT, 196, 184, 500]],
        },
    }
    acts_tent = p.manage_siege_production(
        4750, dict(base_view, tick=4750), dict(base_pic, tick=4750), mind_siege, seen=seen_tent
    )
    assert "construct_siege" in acts_tent
    assert construct_calls == [([302, 301], 700)] or construct_calls == [([301, 302], 700)]

    # --- 2. Astra exact probe: 2 stalled (state=105, target_kind=16) + 2 idle (state=1) ---
    man_calls.clear()
    construct_calls.clear()
    p2 = run.Player(
        lambda _c: [], real_table, lambda _f: "", lambda _m: None, slot=2, profile=str(sf_pack_path)
    )
    p2.slot = 2
    p2.home = (180, 180)
    p2.hands = _SpyHands()
    p2._engineer_recruit_tick = 5000
    seen_astra = {
        "units": {
            "columns": cols,
            "rows": [
                [301, 2, facts.ENGINEER, 175, 180, 105, 16, 800, 0],  # stalled at keep
                [302, 2, facts.ENGINEER, 176, 180, 105, 16, 800, 0],  # stalled at keep
                [303, 2, facts.ENGINEER, 193, 180, 1, 0, 0, 0],  # idle near Ballista
                [304, 2, facts.ENGINEER, 194, 180, 1, 0, 0, 0],  # idle near Ballista
                [800, 2, facts.BALLISTA, 195, 180, 6, 0, 0, 0],  # unmanned Ballista
            ],
        },
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health"],
            "rows": [[701, 2, run.corpus.schema.BT_CATAPULT, 178, 182, 500]],
        },
    }
    pic_astra = dict(
        base_pic, tick=5000, units={facts.LORD: 1, facts.ENGINEER: 4, facts.BALLISTA: 1}
    )
    view_astra = dict(base_view, tick=5000, units={"2:30": 4, "2:61": 1})
    acts_astra = p2.manage_siege_production(
        5000, view_astra, pic_astra, mind_siege, seen=seen_astra
    )
    assert "construct_siege" in acts_astra
    assert "man_siege" in acts_astra
    assert (
        len(construct_calls) == 1
        and construct_calls[0][1] == 701
        and len(construct_calls[0][0]) == 2
    )
    assert len(man_calls) == 1 and man_calls[0][1] == 800 and len(man_calls[0][0]) == 2
    assert set(construct_calls[0][0]).isdisjoint(set(man_calls[0][0]))


def test_wave6_2_garrison_orders_cleared_when_fortifications_destroyed():
    """Wave 6.2 Astra P1: Destroying garrisoned fortifications MUST immediately clear stale
    `garrison_orders` and `_garrison_targets` so previously garrisoned soldiers (101, 102, 201)
    are released back to combat in `lead()`, while intact occupied fortifications retain them."""
    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    table = {
        name: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, name in enumerate((*run.PLAN, *run.COMFORTS, *run.SAFETY, *run.STORES))
    }

    g_gates = [
        {
            "id": 10,
            "tile": (190, 180),
            "type": facts.GATEHOUSE_SMALL_TYPE,
            "garrison_tile": (192, 182),
        }
    ]
    g_towers = [
        {
            "id": 20,
            "tile": (195, 180),
            "type": facts.TOWER_ROUND_TYPE,
            "attached": True,
            "garrison_tile": (197, 182),
        }
    ]

    def make_pic(tick, gates, towers, positions=None):
        pos = (
            {101: (180, 180), 102: (180, 180), 201: (180, 180), 202: (180, 180)}
            if positions is None
            else dict(positions)
        )
        return {
            "me": 2,
            "tick": tick,
            "blind": False,
            "home": (180, 180),
            "keeps": {1: (260, 180), 2: (180, 180)},
            "enemies": [1],
            "allies": [],
            "army": {"ranged": [101, 102], "melee": [201, 202], "raiders": []},
            "positions": pos,
            "kinds": {
                101: facts.ARAB_ARCHER,
                102: facts.ARAB_ARCHER,
                201: facts.ARAB_SWORDSMAN,
                202: facts.ARAB_SWORDSMAN,
            },
            "hostile": {},
            "hostile_kinds": {},
            "threats": {},
            "guards": {},
            "fortress_gates": list(gates),
            "fortress_towers": list(towers),
        }

    class _OkHands:
        stopped = None

        def stance(self, units, st):
            return True

        def order(self, walks):
            return [hands_mod.Told("queued", dest) for _u, _v, dest in walks]

    # 1. Astra's exact probe: garrison 101, 102, 201 on both forts at tick 700, then destroy both forts!
    p = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p.slot = 2
    p.hands = _OkHands()
    captured: list[dict] = []
    p.council.decide = lambda pic: (captured.append(pic), [])[1]

    pic_700 = make_pic(700, g_gates, g_towers)
    p.garrison_fortifications(
        700, pic_700, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert {nr for o in p.garrison_orders for nr in o.unit_ids} == {101, 102, 201}
    assert set(p._garrison_targets) == {101, 102, 201}

    # While both fortifications stand and soldiers arrive on site (tick 750), _garrison_targets empties
    # upon arrival, but standing fortifications KEEP 101/102/201 garrisoned on their posts!
    arrived_pos = {101: (197, 182), 102: (197, 182), 201: (192, 182), 202: (180, 180)}
    p.lead({"tick": 750}, make_pic(750, g_gates, g_towers, arrived_pos))
    assert p._garrison_targets == {}
    assert {nr for o in p.garrison_orders for nr in o.unit_ids} == {101, 102, 201}
    assert captured[-1]["garrisoned_units"] == frozenset({101, 102, 201})

    # Partial destruction (Tower #20 destroyed, Gatehouse #10 still standing):
    # 101 & 102 are freed immediately while 201 remains garrisoned on Gatehouse #10!
    p.lead({"tick": 800}, make_pic(800, g_gates, [], arrived_pos))
    assert captured[-1]["garrisoned_units"] == frozenset({201})

    # Full destruction at tick 1,700 (both fortifications destroyed -> Astra's exact tick 1,700 probe!):
    p.lead({"tick": 1700}, make_pic(1700, [], [], arrived_pos))
    assert p._garrison_targets == {}
    assert p.garrison_orders == []
    assert p.last_garrison_sig is None
    assert captured[-1]["garrisoned_units"] == frozenset()

    # 2. Immediate destruction BEFORE MONTH_TICKS expiry (tick 720 while still marching):
    p2 = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p2.slot = 2
    p2.hands = _OkHands()
    captured2: list[dict] = []
    p2.council.decide = lambda pic: (captured2.append(pic), [])[1]
    p2.garrison_fortifications(
        700, pic_700, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert set(p2._garrison_targets) == {101, 102, 201}
    p2.lead({"tick": 720}, make_pic(720, [], []))
    assert p2._garrison_targets == {}
    assert p2.garrison_orders == []
    assert captured2[-1]["garrisoned_units"] == frozenset()

    # 3. Direct garrison_fortifications(..., gatehouses=[], towers=[], dispatch=True) also clears state!
    p3 = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
    p3.slot = 2
    p3.hands = _OkHands()
    p3.garrison_fortifications(
        700, pic_700, gatehouses=g_gates, towers=g_towers, assassin_threat=False, dispatch=True
    )
    assert p3.garrison_orders and p3._garrison_targets
    res = p3.garrison_fortifications(
        730, make_pic(730, [], []), gatehouses=[], towers=[], dispatch=True
    )
    assert res == []
    assert p3.garrison_orders == []
    assert p3._garrison_targets == {}
    assert p3.last_garrison_sig is None
