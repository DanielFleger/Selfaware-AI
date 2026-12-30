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
        # Own unoccupied Round Tower #40 at (200, 200)
        GEBAEUDE + 40 * 0x32C + 0xE4: 1,
        GEBAEUDE + 40 * 0x32C + 0xE6: 78,
        GEBAEUDE + 40 * 0x32C + 0xEA: 2,
        GEBAEUDE + 40 * 0x32C + 0x102: 200,
        GEBAEUDE + 40 * 0x32C + 0x104: 200,
        GEBAEUDE + 40 * 0x32C + 0x2A9: 0,  # defensiveTowerEngineType == 0
        # Own already-occupied Tower #41 -> MUST reject!
        GEBAEUDE + 41 * 0x32C + 0xE4: 1,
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
        # Tribe 9 owned by seat 2
        TR_BASE + 9 * 0x334 + 4: 2,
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
        # Tower 40: valid own BT_TOWER4 (77) at (200, 200), empty engine slot
        GEBAEUDE + 40 * 0x32C + 0xE4: 1,
        GEBAEUDE + 40 * 0x32C + 0xE6: 77,
        GEBAEUDE + 40 * 0x32C + 0xEA: 2,
        GEBAEUDE + 40 * 0x32C + 0x102: 200,
        GEBAEUDE + 40 * 0x32C + 0x104: 200,
        GEBAEUDE + 40 * 0x32C + 0x2A9: 0,
        # Tower 42: own BT_TOWER1 (74, Lookout Tower) -> CANNOT mount engines!
        GEBAEUDE + 42 * 0x32C + 0xE4: 1,
        GEBAEUDE + 42 * 0x32C + 0xE6: 74,
        GEBAEUDE + 42 * 0x32C + 0xEA: 2,
        GEBAEUDE + 42 * 0x32C + 0x102: 210,
        GEBAEUDE + 42 * 0x32C + 0x104: 210,
        GEBAEUDE + 42 * 0x32C + 0x2A9: 0,
        # Tower 43: enemy BT_TOWER5 (78, owner 3) -> MUST refuse!
        GEBAEUDE + 43 * 0x32C + 0xE4: 1,
        GEBAEUDE + 43 * 0x32C + 0xE6: 78,
        GEBAEUDE + 43 * 0x32C + 0xEA: 3,
        GEBAEUDE + 43 * 0x32C + 0x102: 220,
        GEBAEUDE + 43 * 0x32C + 0x104: 220,
        GEBAEUDE + 43 * 0x32C + 0x2A9: 0,
    }
    lua_guards.populate_row_table(mem)
    k40 = lua_guards.tile_index(mem, 200, 200)
    k42 = lua_guards.tile_index(mem, 210, 210)
    k43 = lua_guards.tile_index(mem, 220, 220)
    mem[BUILDING_LAYER + k40 * 2] = 40
    mem[HEIGHT_LAYER + k40] = 16
    mem[BUILDING_LAYER + k42 * 2] = 42
    mem[BUILDING_LAYER + k43 * 2] = 43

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
    # 4. Non-mountable Lookout Tower (74) and enemy tower (43) strictly refused!
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 42 } }"))
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 61, tower = 43 } }"))
    # 5. Raw spielbefehl bypass with nr=42 for Archer (22) or empty ground strictly refused!
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1600, 1600, 16, 22} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, spielbefehl = { nr = 42, werte = {1640, 1640, 8, 61} } }")
    )
    assert queued == []

    # 6. Valid Mangonel (41) on tower 40 -> accepted with exact tile*8 and tower tile terrain height 16!
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'mangonel', tower = 40 } }"))
    assert queued == [(42, [1600, 1600, 16, 41, 0, 0])]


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
        # BuildingsState.maxBuildingsCount = 4
        GEBAEUDE + 8: 4,
        # Building 1: Ally (seat 1) stockpile (type 10), currently holding 38 stone (10 free space out of 48)
        GEBAEUDE + 1 * 0x32C + 0xE4: 1,
        GEBAEUDE + 1 * 0x32C + 0xE6: 10,
        GEBAEUDE + 1 * 0x32C + 0xEA: 1,
        GEBAEUDE + 1 * 0x32C + 0x198: 38,
        GEBAEUDE + 1 * 0x32C + 0x134 + 4 * 4: 38,
        # Building 2: Ally (seat 1) full wood stockpile (cannot take stone!)
        GEBAEUDE + 2 * 0x32C + 0xE4: 1,
        GEBAEUDE + 2 * 0x32C + 0xE6: 10,
        GEBAEUDE + 2 * 0x32C + 0xEA: 1,
        GEBAEUDE + 2 * 0x32C + 0x198: 48,
        GEBAEUDE + 2 * 0x32C + 0x134 + 2 * 4: 48,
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

    # Send 20 stone when ally only has 10 capacity -> REFUSED (no silent loss per processResourceGain.cpp:24!)
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 20 } }")
    )
    assert queued == []

    # With clamp=true -> clamps cleanly to exact remaining 10 capacity!
    mod.handleCommand(
        lua.eval(
            "{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 20, clamp = true } }"
        )
    )
    assert queued == [(113, [2, 1, 4, 10, 2, 0])]

    # Exact fit (10 stone) without clamp -> ALLOWED!
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 10 } }")
    )
    assert queued == [(113, [2, 1, 4, 10, 2, 0]), (113, [2, 1, 4, 10, 2, 0])]

    # Fill ally stockpile to 48/48 -> 0 capacity -> REFUSED even with clamp=true!
    mem[GEBAEUDE + 1 * 0x32C + 0x198] = 48
    mem[GEBAEUDE + 1 * 0x32C + 0x134 + 4 * 4] = 48
    mod.handleCommand(
        lua.eval("{ player = 2, sendGoods = { to = 1, ware = 'stone', amount = 5, clamp = true } }")
    )
    assert len(queued) == 2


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
    # Enemy Saladin (5, assassin lord in facts.ASSASSINS) -> requires 2 melee gatehouse guards!
    orders = fortress.plan_garrison_assignments(
        ranged_units=[101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        melee_units=[201, 202, 203],
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(200, 140),
        wall_positions=[(205, 195)],
        enemy_lords=(5,),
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
        enemy_lords=(5,),  # quota 2 per gate, but only 2 melee -> 1 guard per gate round-robin!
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
        "proactive_relief": True,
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
