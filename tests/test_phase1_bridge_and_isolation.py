"""Phase 1 verification suite: bridge tactical/telemetry commands, strict seat/team isolation,
frozen eval & CLI hooks, league_batch startsperre permits, and shc multi-instance / o_onlyai fixes.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import test_lua_perf_guards as lua_guards
import test_run as stand_in

from selfaware.execution import startsperre as SS
from selfaware.game.ucp import shc

lupa = pytest.importorskip("lupa")

ROOT = Path(__file__).resolve().parent.parent
UCP_ROOT = ROOT.parent
EYE_LUA = ROOT / "ai" / "eye" / "eye.lua"
LOGIK_LUA_REPO = ROOT / "bridge" / "villagestudio" / "logik.lua"
BLUEPRINT = ROOT / "docs" / "plans" / "UNIFIED_AI_FRAMEWORK_AND_LEAGUE_PLAN.md"

run = stand_in.run
hands = stand_in.hands

TICK = lua_guards.TICK
VIEW = lua_guards.VIEW
PLAYERS = lua_guards.PLAYERS
PLAYER_SIZE = lua_guards.PLAYER_SIZE
UNITS_STATE = lua_guards.UNITS_STATE
UNITS = lua_guards.UNITS
UNIT_SIZE = lua_guards.UNIT_SIZE
GEBAEUDE = lua_guards.GEBAEUDE
SLOT_ICH = lua_guards.SLOT_ICH
PAUSE = lua_guards.PAUSE
TEAMS = lua_guards.TEAMS
AUSWAHL_BITS = lua_guards.AUSWAHL_BITS
GAME_OVER = 0x0117D500
PLAYER_ALIVE = 0x0117EF40
PARAM_BASE = 0x0191D768 + 0x7A850
TR_BASE = 0x01667F78 + 40
START_GOLD_NORMAL_HUMAN = 0x00616690
START_GOLD_NORMAL_AI = 0x00616694


# ---------------------------------------------------------------------------
# 1. Blueprint hygiene & Lua mirror parity
# ---------------------------------------------------------------------------


def test_blueprint_committed_without_user_paths_and_mirrors_match():
    assert BLUEPRINT.is_file()
    text = BLUEPRINT.read_text(encoding="utf-8")
    assert "C:\\Users\\" not in text and "C:/Users/" not in text
    assert "Unified AI Framework" in text

    assert LOGIK_LUA_REPO.is_file()
    assert (ROOT / "bridge" / "villagestudio" / "init.lua").is_file()
    assert EYE_LUA.is_file()
    logik_text = LOGIK_LUA_REPO.read_text(encoding="utf-8")
    eye_text = EYE_LUA.read_text(encoding="utf-8")
    assert "C:\\Users\\" not in logik_text and "C:/Users/" not in logik_text
    assert "C:\\Users\\" not in eye_text and "C:/Users/" not in eye_text
    assert hands.fills_moats(logik_text)


# ---------------------------------------------------------------------------
# 2. eye.lua: 6 new OpenSHC fields + strict _ENV
# ---------------------------------------------------------------------------


def test_eye_lua_six_new_fields_under_strict_ucp3_env(tmp_path, monkeypatch):
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {
        VIEW: 14,
        TICK: 1200,
        GAME_OVER: 1,
        PLAYER_ALIVE + 1 * 2: 1,
        PLAYER_ALIVE + 2 * 2: 0,
    }
    p1 = PLAYERS + 1 * PLAYER_SIZE
    p2 = PLAYERS + 2 * PLAYER_SIZE
    mem[p1 + 0x2154] = 540
    mem[p1 + 0x2210] = 0
    mem[p1 + 0x2230] = 22
    mem[p1 + 0x2234] = 88
    mem[p2 + 0x2154] = 210
    mem[p2 + 0x2210] = 1
    mem[p2 + 0x2230] = 88
    mem[p2 + 0x2234] = 22

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)
    core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    env = lua_guards.make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )
    mod.tick()
    snap = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap["game_over"] == 1
    assert snap["players"][0]["alive"] == 1
    assert snap["players"][0]["winning_team"] == 1
    assert snap["players"][0]["lord_killed_by"] == 0
    assert snap["players"][0]["troops_lost"] == 22
    assert snap["players"][0]["troops_killed"] == 88
    assert snap["players"][0]["last_month_tax"] == 540
    assert snap["players"][1]["alive"] == 0
    assert snap["players"][1]["winning_team"] == 0
    assert snap["players"][1]["lord_killed_by"] == 1
    assert snap["players"][1]["troops_lost"] == 88
    assert snap["players"][1]["troops_killed"] == 22
    assert snap["players"][1]["last_month_tax"] == 210


# ---------------------------------------------------------------------------
# 3. logik.lua in lupa: zuschuetten, O(k) selection clear, coalescing safety,
#    startGold, fairness-filtered snap, stance, gate, drawbridge, fair self-play
# ---------------------------------------------------------------------------


def _command_recorder(mem: dict[int, int]):
    """Expose stub recording every queued SHC command (0x00489100) and its 6 PARAM integers."""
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


def test_logik_zuschuetten_dispatches_uit_fill_moat_7(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 50,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 20,
        UNITS + 5 * UNIT_SIZE + 0x96: 2,
        UNITS + 5 * UNIT_SIZE + 672: 0,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    mod.handleCommand(
        lua.eval("{ player = 2, angriff = { einheiten = {5}, zuschuetten = {142, 188} } }")
    )
    mod.everyTick()

    assert len(queued) == 2
    assert queued[0][0] == 16  # GCT_UNITS_SELECT
    tribe = queued[0][1][0]
    assert queued[1] == (36, [tribe, 7, 142, 188, 0, 0])  # GCT_DISBAND_AND_ATTACK_UNITS + UIT=7


def test_logik_ok_selection_clear_avoids_full_3000_unit_scan_and_keeps_fallback(
    tmp_path, monkeypatch
):
    mem: dict[int, int] = {
        TICK: 100,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 2500,
        UNITS_STATE + 0x20: 0,  # totalUnitsInSelection == 0
    }
    for uid in (10, 11, 12):
        mem[UNITS + uid * UNIT_SIZE + 0x96] = 2
        mem[UNITS + uid * UNIT_SIZE + 672] = 0
        mem[UNITS + uid * UNIT_SIZE + 178] = 2  # stale selection flag before first attack
        mem[UNITS + uid * UNIT_SIZE + 180] = 1

    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # First attack for seat 2 performs fallback full scan to guarantee clean state
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, ziel = 99 } }"))
    mod.everyTick()
    assert mem[UNITS + 12 * UNIT_SIZE + 178] == 0

    # Mark units 10 & 11 as selected by playerMakeUnitSelection and finish wait group
    mem[UNITS + 10 * UNIT_SIZE + 178] = 2
    mem[UNITS + 10 * UNIT_SIZE + 728] = queued[0][1][0]
    mem[UNITS + 11 * UNIT_SIZE + 178] = 2
    mem[UNITS + 11 * UNIT_SIZE + 728] = queued[0][1][0]
    mem[TICK] = 105

    # Second attack with totalUnitsInSelection == 0 MUST skip the 2,500-unit struct scan
    # and perform zero writes on already-zero selection dwords!
    counts["reads"] = 0
    counts["auswahl_writes"] = 0
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, ziel = 99 } }"))
    mod.everyTick()

    assert mem[UNITS + 10 * UNIT_SIZE + 178] == 0
    assert mem[UNITS + 11 * UNIT_SIZE + 178] == 0
    assert counts["reads"] < 150, (
        f"expected O(k) unit scan reads, got {counts['reads']} with maxN=2500"
    )
    assert counts["auswahl_writes"] <= 4, (
        f"expected zero writes on zero dwords, got {counts['auswahl_writes']} AUSWAHL_BITS writes"
    )

    # Foreign selection present (totalUnitsInSelection > 0): falls back to full save/restore!
    mem[TICK] = 110
    mem[UNITS_STATE + 0x20] = 3
    mem[AUSWAHL_BITS + 20] = 0x12345678
    mem[UNITS + 10 * UNIT_SIZE + 728] = queued[-2][1][0]
    mem[UNITS + 11 * UNIT_SIZE + 728] = queued[-2][1][0]
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10}, ziel = 99 } }"))
    mod.everyTick()
    assert mem[AUSWAHL_BITS + 20] == 0x12345678


def test_logik_selection_clear_prevents_stale_dword_leakage_across_400_bytes(tmp_path, monkeypatch):
    """Astra P0 #1: MakeUnitSelection serializes all 400 bytes (100 dwords) of selectedUnitsBitFlags.
    If unit 10 (dword 0) has a stale bit set when an order for unit 65 (dword 2) executes,
    dword 0 MUST be 0 at MakeUnitSelection time (zero leakage across all 100 dwords)."""
    mem: dict[int, int] = {
        TICK: 200,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
        UNITS_STATE + 0x20: 0,  # totalUnitsInSelection == 0
    }
    for uid in (10, 65):
        mem[UNITS + uid * UNIT_SIZE + 0x96] = 2
        mem[UNITS + uid * UNIT_SIZE + 672] = 0

    serialized_dwords: list[list[int]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                if nr == 16:  # GCT_UNITS_SELECT -> MakeUnitSelection serializes all 100 dwords
                    serialized_dwords.append([mem.get(AUSWAHL_BITS + k * 4, 0) for k in range(100)])
                return 1

            return queue_cmd
        return lambda *a: 1

    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # First order warms auswahlGeklaert[2] = true for unit 10
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10}, ziel = 99 } }"))
    mod.everyTick()

    # Simulate stale bit left for unit 10 in dword 0 (and another stale bit in dword 99)
    # while totalUnitsInSelection == 0 (e.g. after deselectAllUnitsOneByOne)
    mem[TICK] = 225
    mem[AUSWAHL_BITS + 0] = 1 << 10
    mem[AUSWAHL_BITS + 99 * 4] = 1 << 3
    counts["auswahl_writes"] = 0

    # Order for unit 65 (dword 2, bit 1) on the fast path
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {65}, ziel = 99 } }"))
    mod.everyTick()

    snap = serialized_dwords[-1]
    assert snap[0] == 0, f"stale unit 10 leaked in dword 0: 0x{snap[0]:X}"
    assert snap[99] == 0, f"stale bit leaked in dword 99: 0x{snap[99]:X}"
    assert snap[2] == (1 << (65 % 32))
    assert all(snap[k] == 0 for k in range(100) if k != 2)
    # After order with totalSel == 0, dirty dwords are left cleanly zeroed
    assert mem[AUSWAHL_BITS + 0] == 0
    assert mem[AUSWAHL_BITS + 8] == 0
    assert mem[AUSWAHL_BITS + 99 * 4] == 0
    # Zero writes on the 97 untouched zero dwords (only dwords 0, 2, 99 written)
    assert counts["auswahl_writes"] <= 6

    # Also verify with live human selection (totalUnitsInSelection > 0):
    # dword 0 MUST still be 0 during MakeUnitSelection, then restored afterward!
    mem[TICK] = 250
    mem[UNITS_STATE + 0x20] = 1
    mem[AUSWAHL_BITS + 0] = 1 << 10
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {65}, ziel = 99 } }"))
    mod.everyTick()

    snap_live = serialized_dwords[-1]
    assert snap_live[0] == 0
    assert snap_live[2] == (1 << (65 % 32))
    assert mem[AUSWAHL_BITS + 0] == (1 << 10)
    assert mem[AUSWAHL_BITS + 8] == 0


def test_logik_coalescing_never_deletes_click_disengage_before_direct_move(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 200,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 20,
        UNITS + 10 * UNIT_SIZE + 0x96: 2,
        UNITS + 10 * UNIT_SIZE + 672: 0,
    }
    events: list[str] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                events.append(f"cmd:{nr}")
                return 1

            return queue_cmd
        if addr == 0x0053D3D0:

            def set_dest(this, nr, x, y, reuse):
                events.append(f"direct:{nr}:{x},{y}")
                return 1

            return set_dest
        return lambda *a: 1

    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)
    mod.handleCommand(lua.eval("{ laufDirekt = true }"))

    # broken_off() sends wieKlick=true FIRST, then direct move SECOND for the same unit
    mod.handleCommand(
        lua.eval(
            "{ befehle = {"
            "  { player = 2, angriff = { einheiten = {10}, lauf = {150, 150}, wieKlick = true } },"
            "  { player = 2, angriff = { einheiten = {10}, lauf = {150, 150} } }"
            "} }"
        )
    )
    assert not any("ersetzt" in msg for _, msg in counts["logs"])

    # Tick 1 executes click-move (16 + 17); once tribe settles, tick 2 executes direct move
    mod.everyTick()
    assert events == ["cmd:16", "cmd:17"]
    mem[TICK] = 225  # past 20-tick wait timeout
    mod.everyTick()
    assert events == ["cmd:16", "cmd:17", "direct:10:150,150"]


def test_logik_start_gold_writes_normal_no_advantage_human_and_computer(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 10,
        START_GOLD_NORMAL_HUMAN: 2000,
        START_GOLD_NORMAL_AI: 2000,
    }
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem)

    mod.handleCommand(lua.eval("{ startGold = 3000 }"))
    assert mem[START_GOLD_NORMAL_HUMAN] == 3000
    assert mem[START_GOLD_NORMAL_AI] == 3000
    assert any(
        "STARTGOLD mode=0 balance=2: human 2000->3000, computer 2000->3000" in m
        for _, m in counts["logs"]
    )

    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ startGold = { human = 0, computer = 10000, mode = 'normal', balance = 'noAdvantage' } }"
        )
    )
    assert mem[START_GOLD_NORMAL_HUMAN] == 0
    assert mem[START_GOLD_NORMAL_AI] == 10000
    assert any(
        "STARTGOLD mode=0 balance=2: human 3000->0, computer 3000->10000" in m
        for _, m in counts["logs"]
    )

    # Reject out-of-range gold cleanly without mutating memory
    mod.handleCommand(lua.eval("{ startGold = -5 }"))
    assert mem[START_GOLD_NORMAL_HUMAN] == 0


def test_logik_snap_batches_units_and_enforces_fairness_masking(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 300,
        SLOT_ICH: 2,
        UNITS_STATE: 50,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 2,
    }
    # Unit 10: own unit (slot 2) at (120, 130) -> full fields exposed & acts as own soldier
    u10 = UNITS + 10 * UNIT_SIZE
    mem[u10 + 0x8C] = 2
    mem[u10 + 0x96] = 2
    mem[u10 + 0x8E] = 73  # assassin (in MELEE_UNITS)
    mem[u10 + 672] = 0
    mem[u10 + 704] = 2
    mem[u10 + 0xC4] = 120
    mem[u10 + 0xC6] = 130
    mem[u10 + 0xC8] = 210  # own gx
    mem[u10 + 0xCA] = 220  # own gy
    mem[u10 + 246] = 1
    mem[u10 + 924] = 4  # sent_at
    mem[u10 + 728] = 15  # tribe
    mem[u10 + 968] = 12000

    # Unit 20: visible enemy swordsman (slot 3) -> destinations, sent_at & tribe MUST be masked (-1)!
    u20 = UNITS + 20 * UNIT_SIZE
    mem[u20 + 0x8C] = 2
    mem[u20 + 0x96] = 3
    mem[u20 + 0x8E] = 75
    mem[u20 + 672] = 0
    mem[u20 + 704] = 106
    mem[u20 + 0xC4] = 150
    mem[u20 + 0xC6] = 160
    mem[u20 + 0xC8] = 99  # SECRET enemy destination!
    mem[u20 + 0xCA] = 88
    mem[u20 + 246] = 1
    mem[u20 + 924] = 4  # SECRET enemy targetingType!
    mem[u20 + 728] = 77  # SECRET enemy tribeID!
    mem[u20 + 968] = 15000

    # Unit 30: hidden enemy assassin at (200, 200) (> 20 tiles from seat 2's soldiers) -> MUST be omitted!
    u30 = UNITS + 30 * UNIT_SIZE
    mem[u30 + 0x8C] = 2
    mem[u30 + 0x96] = 3
    mem[u30 + 0x8E] = 73
    mem[u30 + 704] = 2
    mem[u30 + 0xC4] = 200
    mem[u30 + 0xC6] = 200
    mem[u30 + 0x438] = 16  # small engine +0x438 must NOT be trusted

    # Unit 31: revealed enemy assassin at (125, 135) (Chebyshev dist 5 <= 20 from unit 10) -> included, masked!
    u31 = UNITS + 31 * UNIT_SIZE
    mem[u31 + 0x8C] = 2
    mem[u31 + 0x96] = 3
    mem[u31 + 0x8E] = 73
    mem[u31 + 704] = 2
    mem[u31 + 0xC4] = 125
    mem[u31 + 0xC6] = 135
    mem[u31 + 0xC8] = 55
    mem[u31 + 0xCA] = 66
    mem[u31 + 924] = 4
    mem[u31 + 728] = 91
    mem[u31 + 968] = 10000
    mem[u31 + 0x438] = (
        240  # large +0x438 irrelevant: Chebyshev distance to own soldier governs visibility
    )

    # Unit 40: freed slot (logicalState == 0) -> omitted
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem)
    mod.handleCommand(lua.eval("{ player = 2, snap = {10, 20, 30, 31, 40} }"))

    snap_lines = [msg for _, msg in counts["logs"] if msg.startswith("SNAP ")]
    assert len(snap_lines) == 1
    parsed = hands.parse_unit_snap(snap_lines)
    assert set(parsed.keys()) == {10, 20, 31}
    assert 30 not in parsed and 40 not in parsed

    assert parsed[10] == {
        "id": 10,
        "owner": 2,
        "type": 73,
        "dying": 0,
        "state": 2,
        "x": 120,
        "y": 130,
        "gx": 210,
        "gy": 220,
        "walks": 1,
        "sent_at": 4,
        "tribe": 15,
        "hp": 12000,
    }
    assert parsed[20]["gx"] == -1
    assert parsed[20]["gy"] == -1
    assert parsed[20]["sent_at"] == -1
    assert parsed[20]["tribe"] == -1
    assert (parsed[20]["x"], parsed[20]["y"], parsed[20]["hp"]) == (150, 160, 15000)

    assert parsed[31]["gx"] == -1
    assert parsed[31]["gy"] == -1
    assert parsed[31]["sent_at"] == -1
    assert parsed[31]["tribe"] == -1


def test_logik_snap_ffa_assassin_visibility_never_leaks_via_third_party(tmp_path, monkeypatch):
    """Astra P0 #4: In 3-seat FFA, seat 3 standing next to seat 4's assassin sets engine +0x438 small,
    but seat 2 (distant) MUST NOT see seat 4's assassin in cmd.snap; seat 3 MUST see it."""
    mem: dict[int, int] = {
        TICK: 350,
        SLOT_ICH: 2,
        UNITS_STATE: 60,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 2,
        TEAMS + 4 * 4: 3,
    }

    def put_unit(uid, owner, utype, x, y, *, dying=0, state=2, micro_dist=999):
        u = UNITS + uid * UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x96] = owner
        mem[u + 0x8E] = utype
        mem[u + 672] = dying
        mem[u + 704] = state
        mem[u + 0xC4] = x
        mem[u + 0xC6] = y
        mem[u + 0xC8] = 99
        mem[u + 0xCA] = 88
        mem[u + 924] = 4
        mem[u + 728] = 42
        mem[u + 968] = 10000
        mem[u + 0x438] = micro_dist

    # Seat 2 distant living soldier (50, 50), plus a nearby peasant (non-soldier) & dying soldier!
    put_unit(10, owner=2, utype=70, x=50, y=50)
    put_unit(11, owner=2, utype=1, x=252, y=253)  # peasant - NOT a soldier
    put_unit(12, owner=2, utype=75, x=251, y=251, dying=1)  # dying soldier - ignored
    # Seat 3 soldier right next to seat 4's assassin
    put_unit(20, owner=3, utype=27, x=250, y=250)
    # Seat 4 assassin: tiny engine +0x438 (from seat 3) AND fighting state=106!
    put_unit(30, owner=4, utype=73, x=252, y=252, state=106, micro_dist=16)

    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem)

    # Seat 2 MUST NOT see seat 4's assassin (even though +0x438=16 and state=106!)
    mod.handleCommand(lua.eval("{ player = 2, snap = {10, 20, 30} }"))
    snap_s2 = hands.parse_unit_snap([m for _, m in counts["logs"] if m.startswith("SNAP ")])
    assert set(snap_s2.keys()) == {10, 20}
    assert 30 not in snap_s2

    # Seat 3 IS within 20 tiles (Chebyshev distance 2) -> MUST see seat 4's assassin (masked!)
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 3, snap = {20, 30} }"))
    snap_s3 = hands.parse_unit_snap([m for _, m in counts["logs"] if m.startswith("SNAP ")])
    assert set(snap_s3.keys()) == {20, 30}
    assert snap_s3[30]["gx"] == -1 and snap_s3[30]["tribe"] == -1

    # Exact Chebyshev boundary (20 visible, 21 hidden) for seat 2
    put_unit(13, owner=2, utype=22, x=232, y=252)  # distance 20
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, snap = {30} }"))
    assert 30 in hands.parse_unit_snap([m for _, m in counts["logs"] if m.startswith("SNAP ")])

    mem[UNITS + 13 * UNIT_SIZE + 0xC4] = 231  # distance 21 -> hidden again
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, snap = {30} }"))
    assert 30 not in hands.parse_unit_snap([m for _, m in counts["logs"] if m.startswith("SNAP ")])


def test_logik_stance_gate_and_drawbridge_dispatch_verified_openshc_opcodes(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 75,
        SLOT_ICH: 2,
        lua_guards.BUILDING_COUNT: 50,
        # Active tribes owned by seat 2 (tribes 4, 5, 12) and foreign tribe 9 (seat 3)
        TR_BASE + 4 * 0x334 + 0x04: 2,
        TR_BASE + 4 * 0x334 + 0x18: 2,
        TR_BASE + 5 * 0x334 + 0x04: 2,
        TR_BASE + 5 * 0x334 + 0x18: 2,
        TR_BASE + 12 * 0x334 + 0x04: 2,
        TR_BASE + 12 * 0x334 + 0x18: 2,
        TR_BASE + 9 * 0x334 + 0x04: 3,
        TR_BASE + 9 * 0x334 + 0x18: 2,
        # Units 10 & 11 belong to seat 2 (tribes 4 and 5); unit 12 belongs to seat 3 (ignored!)
        UNITS + 10 * UNIT_SIZE + 0x8C: 2,
        UNITS + 10 * UNIT_SIZE + 0x96: 2,
        UNITS + 10 * UNIT_SIZE + 728: 4,
        UNITS + 11 * UNIT_SIZE + 0x8C: 2,
        UNITS + 11 * UNIT_SIZE + 0x96: 2,
        UNITS + 11 * UNIT_SIZE + 728: 5,
        UNITS + 12 * UNIT_SIZE + 0x8C: 2,
        UNITS + 12 * UNIT_SIZE + 0x96: 3,
        UNITS + 12 * UNIT_SIZE + 728: 9,
        # Gatehouse building #30 owned by seat 2 (BT_GATEHOUSELARGE=45, uid 777)
        GEBAEUDE + 30 * 0x32C + 0xE4: 1,
        GEBAEUDE + 30 * 0x32C + 0xE6: 45,
        GEBAEUDE + 30 * 0x32C + 0xEA: 2,
        GEBAEUDE + 30 * 0x32C + 0xEC: 777,
        # Drawbridge building #31 owned by seat 2 (BT_DRAWBRIDGE=49, uid 888)
        GEBAEUDE + 31 * 0x32C + 0xE4: 1,
        GEBAEUDE + 31 * 0x32C + 0xE6: 49,
        GEBAEUDE + 31 * 0x32C + 0xEA: 2,
        GEBAEUDE + 31 * 0x32C + 0xEC: 888,
        # Foreign gatehouse #32 owned by seat 3 -> MUST be rejected
        GEBAEUDE + 32 * 0x32C + 0xE4: 1,
        GEBAEUDE + 32 * 0x32C + 0xE6: 45,
        GEBAEUDE + 32 * 0x32C + 0xEA: 3,
        GEBAEUDE + 32 * 0x32C + 0xEC: 999,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Stance by unit list -> GCT_UNIT_STANCE = 70 for tribes 4 & 5 only (not foreign tribe 9)
    mod.handleCommand(
        lua.eval("{ player = 2, stance = { einheiten = {10, 11, 12}, stance = 'stand_ground' } }")
    )
    # Stance by direct own active tribe ID
    mod.handleCommand(lua.eval("{ player = 2, stance = { tribe = 12, stance = 2 } }"))
    # Gate close (10) & rejected foreign gate open (11) -> GCT_OPEN_OR_CLOSE_GATE = 45
    mod.handleCommand(lua.eval("{ player = 2, gate = { nr = 30, zustand = 'close' } }"))
    mod.handleCommand(lua.eval("{ player = 2, gate = { nr = 32, zustand = 'open' } }"))
    # Drawbridge open (11) -> GCT_UNKNOWN_37 = 37
    mod.handleCommand(lua.eval("{ player = 2, drawbridge = { nr = 31, zustand = 'open' } }"))

    assert queued == [
        (70, [4, 0, 0, 0, 0, 0]),
        (70, [5, 0, 0, 0, 0, 0]),
        (70, [12, 2, 0, 0, 0, 0]),
        (45, [30, 10, 777, 0, 0, 0]),
        (37, [31, 11, 888, 0, 0, 0]),
    ]


def test_logik_stance_refuses_foreign_inactive_and_out_of_bounds_tribes(tmp_path, monkeypatch):
    """Astra P0 #2: TribesState::setUnitStance has no engine ownership check.
    cmd.stance MUST refuse foreign, inactive, and out-of-bounds tribes."""
    mem: dict[int, int] = {
        TICK: 80,
        SLOT_ICH: 2,
        # Active tribe 9 owned by seat 3 (foreign!)
        TR_BASE + 9 * 0x334 + 0x04: 3,
        TR_BASE + 9 * 0x334 + 0x18: 2,
        # Inactive tribe 10 owned by seat 2 (tribeState == 0)
        TR_BASE + 10 * 0x334 + 0x04: 2,
        TR_BASE + 10 * 0x334 + 0x18: 0,
        # Active tribe 11 owned by seat 2 (valid)
        TR_BASE + 11 * 0x334 + 0x04: 2,
        TR_BASE + 11 * 0x334 + 0x18: 2,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Seat 2 MUST NOT change stance of seat 3's tribe 9, inactive tribe 10, or OOB tribes (0, 1250, -5)
    for expr in (
        "{ player = 2, stance = { tribe = 9, stance = 0 } }",
        "{ player = 2, stance = { tribe = 10, stance = 1 } }",
        "{ player = 2, stance = { tribe = 0, stance = 2 } }",
        "{ player = 2, stance = { tribe = 1250, stance = 2 } }",
        "{ player = 2, stance = { tribe = -5, stance = 2 } }",
    ):
        counts["logs"].clear()
        mod.handleCommand(lua.eval(expr))
        assert queued == [], f"unexpected command queued for {expr}: {queued}"
        assert any(lvl == 2 and "abgelehnt" in msg for lvl, msg in counts["logs"])

    # Own active tribe 11 succeeds
    mod.handleCommand(lua.eval("{ player = 2, stance = { tribe = 11, stance = 1 } }"))
    assert queued == [(70, [11, 1, 0, 0, 0, 0])]


def test_logik_gate_and_drawbridge_boolean_false_and_strict_validation(tmp_path, monkeypatch):
    """Astra P1 #1: open=false / lower=false / zustand=false must NOT be discarded by Lua `a and b or c`,
    and building bounds, active state (~=0 and ~=3), owner, and building type must be validated."""
    mem: dict[int, int] = {
        TICK: 90,
        SLOT_ICH: 2,
        lua_guards.BUILDING_COUNT: 40,
        # #10: own large gatehouse (45), active (1)
        GEBAEUDE + 10 * 0x32C + 0xE4: 1,
        GEBAEUDE + 10 * 0x32C + 0xE6: 45,
        GEBAEUDE + 10 * 0x32C + 0xEA: 2,
        GEBAEUDE + 10 * 0x32C + 0xEC: 1010,
        # #11: own small gatehouse (46), active (2)
        GEBAEUDE + 11 * 0x32C + 0xE4: 2,
        GEBAEUDE + 11 * 0x32C + 0xE6: 46,
        GEBAEUDE + 11 * 0x32C + 0xEA: 2,
        GEBAEUDE + 11 * 0x32C + 0xEC: 1011,
        # #12: own drawbridge (49), active (2)
        GEBAEUDE + 12 * 0x32C + 0xE4: 2,
        GEBAEUDE + 12 * 0x32C + 0xE6: 49,
        GEBAEUDE + 12 * 0x32C + 0xEA: 2,
        GEBAEUDE + 12 * 0x32C + 0xEC: 1012,
        # #13: own granary (19) -> wrong type for both gate & drawbridge!
        GEBAEUDE + 13 * 0x32C + 0xE4: 2,
        GEBAEUDE + 13 * 0x32C + 0xE6: 19,
        GEBAEUDE + 13 * 0x32C + 0xEA: 2,
        GEBAEUDE + 13 * 0x32C + 0xEC: 1013,
        # #14: own destroyed gatehouse (logicalState=3 -> BLS_REMOVE!)
        GEBAEUDE + 14 * 0x32C + 0xE4: 3,
        GEBAEUDE + 14 * 0x32C + 0xE6: 45,
        GEBAEUDE + 14 * 0x32C + 0xEA: 2,
        GEBAEUDE + 14 * 0x32C + 0xEC: 1014,
        # #15: foreign drawbridge (owner=3)
        GEBAEUDE + 15 * 0x32C + 0xE4: 2,
        GEBAEUDE + 15 * 0x32C + 0xE6: 49,
        GEBAEUDE + 15 * 0x32C + 0xEA: 3,
        GEBAEUDE + 15 * 0x32C + 0xEC: 1015,
    }
    queued, expose = _command_recorder(mem)
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Boolean true AND false on gate (open/zustand/state) and drawbridge (open/lower/zustand/state)
    mod.handleCommand(lua.eval("{ player = 2, gate = { nr = 10, open = true } }"))
    mod.handleCommand(lua.eval("{ player = 2, gate = { nr = 10, open = false } }"))
    mod.handleCommand(lua.eval("{ player = 2, gate = { nr = 11, zustand = false } }"))
    mod.handleCommand(lua.eval("{ player = 2, drawbridge = { nr = 12, lower = true } }"))
    mod.handleCommand(lua.eval("{ player = 2, drawbridge = { nr = 12, lower = false } }"))
    mod.handleCommand(lua.eval("{ player = 2, drawbridge = { nr = 12, open = false } }"))

    assert queued == [
        (45, [10, 11, 1010, 0, 0, 0]),
        (45, [10, 10, 1010, 0, 0, 0]),
        (45, [11, 10, 1011, 0, 0, 0]),
        (37, [12, 11, 1012, 0, 0, 0]),
        (37, [12, 10, 1012, 0, 0, 0]),
        (37, [12, 10, 1012, 0, 0, 0]),
    ]

    # Reject wrong type, destroyed (state=3), foreign owner, and OOB IDs without queuing
    queued.clear()
    for expr in (
        "{ player = 2, gate = { nr = 13, open = false } }",  # granary
        "{ player = 2, gate = { nr = 12, open = false } }",  # drawbridge != gatehouse
        "{ player = 2, gate = { nr = 14, open = true } }",  # destroyed state=3
        "{ player = 2, gate = { nr = 0, open = true } }",  # OOB low
        "{ player = 2, gate = { nr = 40, open = true } }",  # OOB == maxBuildingsCount
        "{ player = 2, drawbridge = { nr = 10, lower = false } }",  # gatehouse != drawbridge
        "{ player = 2, drawbridge = { nr = 13, lower = true } }",  # granary
        "{ player = 2, drawbridge = { nr = 15, lower = false } }",  # foreign owner
        "{ player = 2, drawbridge = { nr = 2500, lower = false } }",  # OOB > MAX_BUILDINGS
    ):
        mod.handleCommand(lua.eval(expr))
        assert queued == [], f"unexpected command queued for {expr}: {queued}"


def test_logik_eigenes_gefecht_defaults_fair_ausgleich_3_and_preserves_selfplay_teams(
    tmp_path, monkeypatch
):
    mem: dict[int, int] = {TICK: 1}
    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem)

    # Fair mode rejects ausgleich != 3 BEFORE any lobby mutations (zero writes!)
    counts["writes"] = 0
    mod.handleCommand(
        lua.eval("{ eigenesGefecht = true, fair = true, ausgleich = 2, karte = 'Test' }")
    )
    assert any("fair/league verlangt ausgleich=3" in m for _, m in counts["logs"])
    assert counts["writes"] == 0, (
        f"fair guard must reject before mutating lobby (writes={counts['writes']})"
    )

    # Default ausgleich is 3 (noAdvantage) and selbstspiel preserves teams!
    mod.handleCommand(
        lua.eval(
            "{ eigenesGefecht = true, selbstspiel = true, gegner = 4, teams = {1, 1, 2, 2}, karte = 'Test' }"
        )
    )
    assert mem[0x01A24A4C] == 3
    assert [mem[0x01A275B5 + i] for i in (2, 3, 4, 5)] == [1, 1, 2, 2]


# ---------------------------------------------------------------------------
# 4. hands.py new helpers
# ---------------------------------------------------------------------------


def test_hands_new_tactical_and_telemetry_helpers():
    sent: list[list[dict]] = []

    def send(commands):
        sent.append(commands)
        cmd = commands[0]
        if "stance" in cmd:
            return ["STANCE Tick 12: Haltung 0 fuer 1 Trupp(s) [7] - abgesetzt=true"]
        if "gate" in cmd:
            return ["GATE Tick 13: Nr 30 (uid 777) Zustand 10 - abgesetzt=true"]
        if "drawbridge" in cmd:
            return ["DRAWBRIDGE Tick 14: Nr 31 (uid 888) Zustand 11 - abgesetzt=true"]
        if "startGold" in cmd:
            return [
                "STARTGOLD mode=0 balance=2: human 2000->3000, computer 2000->3000 (0x00616690)"
            ]
        if "snap" in cmd:
            return [
                "SNAP 10,2,73,0,2,120,130,210,220,1,4,15,12000;20,3,75,0,106,150,160,-1,-1,1,-1,-1,15000"
            ]
        return []

    h = hands.Hands(send, 2)
    assert h.stance(7, hands.STAND_GROUND) is True
    assert h.stance([10, 11], hands.DEFENSIVE) is True
    assert h.gate_open_close(30, hands.GATE_CLOSE, uid=777) is True
    assert h.drawbridge(31, hands.DRAWBRIDGE_OPEN) is True
    assert h.start_gold(3000) == (3000, 3000)
    snapped = h.unit_snap([10, 20])
    assert snapped[10]["gx"] == 210 and snapped[20]["gx"] == -1
    assert h.unit_snap([]) == {}

    assert sent[0] == [{"player": 2, "stance": {"stance": 0, "tribe": 7}}]
    assert sent[1] == [{"player": 2, "stance": {"stance": 1, "einheiten": [10, 11]}}]
    assert sent[2] == [{"player": 2, "gate": {"nr": 30, "zustand": 10, "uid": 777}}]
    assert sent[3] == [{"player": 2, "drawbridge": {"nr": 31, "zustand": 11}}]
    assert sent[4] == [
        {
            "startGold": {
                "human": 3000,
                "computer": 3000,
                "mode": "normal",
                "balance": "noAdvantage",
            }
        }
    ]
    assert sent[5] == [{"player": 2, "snap": [10, 20]}]


# ---------------------------------------------------------------------------
# 5. Seats cross-team isolation (1v1 mirror, 2v2, 4p FFA) + isolated learnt + --frozen + CLI
# ---------------------------------------------------------------------------


def _mirror_view(tick, teams_by_slot):
    players = []
    buildings = {}
    units = {}
    for slot, team in sorted(teams_by_slot.items()):
        players.append(
            {
                "slot": slot,
                "ai_type": 0,
                "current_ai": run.HER_COMPUTER,
                "human_entry": 1,
                "team": team,
                "goods": [0, 0] + [0] * 22,
                "population": 4,
                "housing": 10,
                "tax_level": 3,
                "rations": 2,
                "popularity": 6000,
                **dict.fromkeys(run.situation.PARTS + ("pop_tax",), 0),
            }
        )
        buildings[f"{slot}:41"] = 1
        units[f"{slot}:1"] = 4
    return {
        "tick": tick,
        "view": 14,
        "map": "Drawn and Quartered",
        "seed": 424242,
        "seats_kept": 0,
        "game_over": 0,
        "players": players,
        "units": units,
        "buildings": buildings,
    }


def test_seats_isolate_boards_fronts_and_learnt_across_teams_in_1v1_2v2_and_4p_ffa():
    shared_learnt = [1.1]
    world = stand_in.World()
    keeps = {1: (60, 200), 2: (130, 260), 3: (270, 140), 4: (320, 200)}
    bridge = stand_in.Bridge(keeps=keeps)

    def make(place, how, speak):
        return run.Player(
            bridge,
            stand_in.TABLE,
            world,
            speak,
            slot=place,
            how=how,
            learnt=shared_learnt,
            known=stand_in.KNOWN,
        )

    # 1v1 Mirror: Team 1 vs Team 2
    seats_1v1 = run.Seats(make, lambda _s: None)
    seats_1v1.step(_mirror_view(1, {1: 1, 2: 2}))
    p1, p2 = seats_1v1.players[1], seats_1v1.players[2]
    assert p1.board is seats_1v1.team_boards[1]
    assert p2.board is seats_1v1.team_boards[2]
    assert p1.board is not p2.board
    assert p1.fronts is not p2.fronts
    # Per-seat isolated learnt copy: mutating p1 never leaks to p2 or shared_learnt!
    assert p1.learnt is not p2.learnt
    assert p1.learnt is not shared_learnt
    assert p1.council.strikes.aims.learnt is p1.learnt
    p1.council.strikes.aims.learnt.append(2.5)
    assert p2.council.strikes.aims.learnt == [1.1]
    assert shared_learnt == [1.1]

    # 2v2: Team 1 = {1, 2} share board/fronts; Team 2 = {3, 4} share board/fronts; cross-team isolated!
    seats_2v2 = run.Seats(make, lambda _s: None)
    seats_2v2.step(_mirror_view(1, {1: 1, 2: 1, 3: 2, 4: 2}))
    q1, q2, q3, q4 = (seats_2v2.players[s] for s in (1, 2, 3, 4))
    assert q1.board is q2.board is seats_2v2.team_boards[1]
    assert q3.board is q4.board is seats_2v2.team_boards[2]
    assert q1.board is not q3.board
    assert q1.fronts is q2.fronts and q3.fronts is q4.fronts and q1.fronts is not q3.fronts

    # 4p FFA: 4 completely distinct boards & fronts (also works when team==0 solo)
    seats_ffa = run.Seats(make, lambda _s: None)
    seats_ffa.step(_mirror_view(1, {1: 1, 2: 2, 3: 3, 4: 4}))
    boards = [seats_ffa.players[s].board for s in (1, 2, 3, 4)]
    fronts = [seats_ffa.players[s].fronts for s in (1, 2, 3, 4)]
    assert len({id(b) for b in boards}) == 4
    assert len({id(f) for f in fronts}) == 4

    seats_solo0 = run.Seats(make, lambda _s: None)
    seats_solo0.step(_mirror_view(1, {1: 0, 2: 0}))
    assert seats_solo0.players[1].board is not seats_solo0.players[2].board


def test_frozen_mode_never_writes_worths_jsonl_or_mutates_lessons(tmp_path):
    exp_path = tmp_path / "worths.jsonl"
    exp_path.write_text("", encoding="utf-8")
    learnt = [1.2]
    p, said, notes, bridge, world, locked = stand_in.seated(
        experience=str(exp_path), game_key="vanilla:1", learnt=learnt, frozen=True
    )
    assert p.frozen is True
    assert p.council.strikes.aims.frozen is True

    # Trigger storm lesson in frozen mode -> must NOT write worths.jsonl or mutate learnt
    storm = stand_in.a_storm(luck=1.75)
    p.storms_out(500, [(1, "wins", [1, 2], storm)])
    assert exp_path.read_text(encoding="utf-8") == ""
    assert learnt == [1.2]

    # Direct Aims.learn in frozen mode must NOT mutate learnt
    class DummyCastle:
        @staticmethod
        def played(men, fear):
            return (0.0, 0.0, 100.0 * fear)

    got = p.council.strikes.aims.learn(DummyCastle(), [(1, 100.0)], 0.0, 100.0)
    assert got is not None
    assert learnt == [1.2]

    # Trigger month end in frozen mode -> must NOT write worths.jsonl
    p.prices = {run.works.FRUIT: 4.0, run.works.WOOD: 1.0}
    p.buying = {run.works.WOOD: 4.0}
    p.staff = {**dict.fromkeys(run.works.CHAINS, 0), run.works.FRUIT: 2}
    p.made = {run.works.FRUIT: 20}
    p.bought = {}
    p.month_goods = {}
    month_view = stand_in.view(800, wood=0)
    month_view["units"] = {"2:13": 2}
    month_view["buildings"] = {"2:32": 2}
    p.close_month(
        month_view,
        {"goods": {run.works.FRUIT: 20}, "buildings": {}, "workers": {}},
        True,
    )
    assert exp_path.read_text(encoding="utf-8") == ""

    # Counter-check: unfrozen Player writes worths.jsonl on the exact same month end!
    p.frozen = False
    p.staff = {**dict.fromkeys(run.works.CHAINS, 0), run.works.FRUIT: 2}
    p.made = {run.works.FRUIT: 20}
    p.close_month(
        month_view,
        {"goods": {run.works.FRUIT: 20}, "buildings": {}, "workers": {}},
        True,
    )
    assert exp_path.read_text(encoding="utf-8").strip() != ""


def test_cli_flags_parse_and_wire_frozen_profiles_snapshots_match_dir_and_gameover(
    monkeypatch, tmp_path
):
    prof2 = tmp_path / "seat2.json"
    prof2.write_text(json.dumps({"retool_fletchers": True}), encoding="utf-8")
    prof3 = tmp_path / "seat3.json"
    prof3.write_text(json.dumps({"retool_fletchers": False}), encoding="utf-8")
    match_dir = tmp_path / "custom_matches"

    assert run.parse_seat_profiles(
        ["--seat-profile", f"2={prof2}", "--seat-profile", f"3={prof3}"]
    ) == {2: str(prof2), 3: str(prof3)}

    v0 = stand_in.view(0, screen=41)
    v1 = stand_in.view(10, screen=14)
    v2 = dict(stand_in.view(20, screen=14), game_over=1)
    v3 = stand_in.view(30, screen=14)
    happened = stand_in.starter_run(
        monkeypatch,
        tmp_path,
        [(v0, 0), (v1, 1), (v2, 2), (v3, 3)],
        argv=[
            "--slot",
            "2",
            "--frozen",
            "--seat-profile",
            f"2={prof2}",
            "--snapshot-ticks",
            "0",
            "--match-dir",
            str(match_dir),
            "--stop-on-gameover",
        ],
    )
    assert happened["code"] == 0
    # Stopped right after v2 (game_over=1), never stepped v3!
    assert happened["stepped"] == [(10, "A", 14), (20, "A", 14)]
    assert any("game_over" in line for line in happened["said"])


# ---------------------------------------------------------------------------
# 6. startsperre: league_batch permit mode (allow + decrement + exhaust + reject)
# ---------------------------------------------------------------------------


def test_startsperre_league_batch_allow_decrement_exhaust_and_scope_rejects(tmp_path, monkeypatch):
    permit_file = tmp_path / "partie_freigabe.json"
    permit_file.write_text(
        json.dumps(
            {
                "mode": "league_batch",
                "remaining": 2,
                "allowed_instances": ["hillclimb-vanilla", "hillclimb-ascension"],
                "allowed_maps": ["Drawn and Quartered", "Green Haven"],
                "authorized_by": "Daniel",
                "weg": "menue",
            }
        ),
        encoding="utf-8",
    )
    lobby_start = {
        "befehle": [{"id": 1, "knopf": "LobbyMenu_LobbyscreenStartButtonClick", "nr": 4}]
    }
    script_start = {"befehle": [{"id": 2, "eigenesGefecht": True, "karte": "Green Haven"}]}

    monkeypatch.setenv("SHC_INSTANZ", "hillclimb-vanilla")
    monkeypatch.setenv("SHC_LEAGUE_MAP", "Drawn and Quartered")

    # (b) Lobby start WITHOUT explicit verified map_name MUST be rejected even if SHC_LEAGUE_MAP is set!
    pkt, msgs = SS.filtern(lobby_start, pfad=str(permit_file))
    assert pkt is None and "allowed_maps" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # Decoy sibling command carrying an authorized map MUST NOT authorize a lobby start!
    decoy_lobby = {
        "befehle": [
            {"id": 0, "karte": "Drawn and Quartered"},
            {"id": 1, "knopf": "LobbyMenu_LobbyscreenStartButtonClick", "nr": 4},
        ]
    }
    pkt, msgs = SS.filtern(decoy_lobby, pfad=str(permit_file))
    assert pkt is None and "allowed_maps" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # Wrong way (befehl vs menue) rejected without decrementing
    pkt, msgs = SS.filtern(script_start, pfad=str(permit_file))
    assert pkt is None and "weg='menue'" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # Wrong instance rejected without decrementing
    pkt, msgs = SS.filtern(
        lobby_start,
        pfad=str(permit_file),
        instance="team-liga",
        map_name="Drawn and Quartered",
    )
    assert pkt is None and "allowed_instances" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # Wrong map rejected without decrementing
    pkt, msgs = SS.filtern(lobby_start, pfad=str(permit_file), map_name="Unknown Map")
    assert pkt is None and "allowed_maps" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # 1st valid start (explicit verified map_name) -> allowed, remaining becomes 1
    pkt, msgs = SS.filtern(lobby_start, pfad=str(permit_file), map_name="Drawn and Quartered")
    assert pkt is lobby_start and "league_batch allowed" in msgs[0] and "remaining=1" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 1

    # 2nd valid start (different allowed instance/map, case-insensitive) -> allowed, remaining becomes 0
    pkt, msgs = SS.filtern(
        lobby_start,
        pfad=str(permit_file),
        instance="Hillclimb-Ascension",
        map_name="green haven",
    )
    assert pkt is lobby_start and "remaining=0" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 0

    # 3rd start -> exhausted, rejected!
    pkt, msgs = SS.filtern(lobby_start, pfad=str(permit_file), map_name="Green Haven")
    assert pkt is None and "exhausted" in msgs[0]


def test_startsperre_rejects_multi_start_packet_and_unverified_befehl_maps(tmp_path, monkeypatch):
    """Astra P0 #3: Multi-start packets (especially with an unauthorized map) and eigenesGefecht
    without explicit authorized `karte` MUST be rejected without consuming any permit."""
    permit_file = tmp_path / "league_befehl.json"
    permit_file.write_text(
        json.dumps(
            {
                "mode": "league_batch",
                "remaining": 3,
                "allowed_instances": ["hillclimb-vanilla"],
                "allowed_maps": ["Green Haven"],
                "authorized_by": "Daniel",
                "weg": "befehl",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SHC_INSTANZ", "hillclimb-vanilla")

    # (a) 2 starts in 1 packet with 1 unauthorized map -> REJECTED without consuming permit
    two_starts = {
        "befehle": [
            {"id": 1, "eigenesGefecht": True, "karte": "Green Haven"},
            {"id": 2, "eigenesGefecht": True, "karte": "Unauthorized Map"},
        ]
    }
    pkt, msgs = SS.filtern(two_starts, pfad=str(permit_file))
    assert pkt is None and "multiple start" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 3

    # Even 2 starts BOTH on authorized maps in one packet -> REJECTED without consuming permit
    two_ok = {
        "befehle": [
            {"id": 1, "eigenesGefecht": True, "karte": "Green Haven"},
            {"id": 2, "eigenesGefecht": True, "karte": "Green Haven"},
        ]
    }
    pkt, msgs = SS.filtern(two_ok, pfad=str(permit_file))
    assert pkt is None and "multiple start" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 3

    # eigenesGefecht with only `map` (no `karte`, so logik.lua would fall back to default map) -> REJECTED
    missing_karte = {"befehle": [{"id": 3, "eigenesGefecht": True, "map": "Green Haven"}]}
    pkt, msgs = SS.filtern(missing_karte, pfad=str(permit_file), map_name="Green Haven")
    assert pkt is None and "karte" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 3

    # eigenesGefecht with unauthorized `karte` even when map_name is authorized -> REJECTED
    bad_karte = {"befehle": [{"id": 4, "eigenesGefecht": True, "karte": "Unauthorized Map"}]}
    pkt, msgs = SS.filtern(bad_karte, pfad=str(permit_file), map_name="Green Haven")
    assert pkt is None
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 3

    # Valid single eigenesGefecht with explicit authorized `karte` -> ALLOWED and decrements once
    good = {"befehle": [{"id": 5, "eigenesGefecht": True, "karte": "Green Haven"}]}
    pkt, msgs = SS.filtern(good, pfad=str(permit_file))
    assert pkt is good and "remaining=2" in msgs[0]
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2


# ---------------------------------------------------------------------------
# 7. shc.py: start_process extra_args / multi-instance, o_onlyai team slicing, start_gold
# ---------------------------------------------------------------------------


def test_shc_start_process_multi_instance_and_game_data_path(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(shc, "empty_command_file", lambda: calls.append("empty"))
    monkeypatch.setattr(shc, "game_folder", lambda: str(tmp_path))
    monkeypatch.setattr(
        os,
        "startfile",
        lambda exe, arguments="", cwd=None: calls.append((exe, arguments, cwd)),
        raising=False,
    )

    shc.start_process(
        extra_args=["--ucp-verbosity=info"],
        allow_multiple=True,
        game_data_path=str(tmp_path / "userdata"),
    )
    assert calls[0] == "empty"
    exe, arguments, cwd = calls[1]
    assert exe.endswith("Stronghold Crusader.exe")
    assert "--ucp-no-security" in arguments
    assert "--ucp-allow-multiple-instances" in arguments
    assert "--ucp-game-data-path" in arguments
    assert "--ucp-verbosity=info" in arguments
    assert cwd == str(tmp_path)


def test_shc_aufstellen_o_onlyai_team_slicing_and_start_gold(monkeypatch):
    sent = []

    def fake_senden(commands, warte=None, bis=None):
        sent.append(commands)
        if any("startGold" in c for c in commands):
            return [
                "[villagestudio]: STARTGOLD mode=0 balance=2: human 2000->3000, computer 2000->3000 (0x00616690)"
            ]
        return []

    first = {
        shc.KARTEN_INDEX + 4 * 0: [10],
        shc.SPIELART: [1],
        shc.VORTEIL: [3],
        shc.MAP_SCROLL: [0],
        shc.MAP_ROW: [0],
        shc.MAP_READ: [0],
        shc.SCHILDER: [10, 10, 20, 20, 30, 30, 40, 40] + [shc.NO_CHANGE] * 8,
    }
    monkeypatch.setattr(shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.HAUPTMENUE})
    monkeypatch.setattr(shc, "until_screen", lambda wanted: {"ansicht": wanted})
    monkeypatch.setattr(shc, "lobby_ready", lambda: None)
    monkeypatch.setattr(shc, "kartenliste", lambda neu=False: (["Drawn and Quartered"], [10]))
    monkeypatch.setattr(shc, "senden", fake_senden)
    monkeypatch.setattr(shc, "lesen_nach", lambda commands, warte=None: dict(first))
    # o_onlyai: 4 KIs occupy ONLY slots 1..4 (no human on slot 1 -> len(belegung) == 4 == len(ki)),
    # and slot 5 has garbage 255 which old [1 : 2 + len(ki)] erroneously included!
    monkeypatch.setattr(
        shc,
        "lobby",
        lambda: {
            "belegung": {1: 0, 2: 1, 3: 2, 4: 3},
            "schilder": {1: (10, 10), 2: (20, 20), 3: (30, 30), 4: (40, 40)},
            "rand": (0, 0),
            "teams": [0, 1, 1, 2, 2, 255, 255, 255, 255],
        },
    )

    msg = shc.aufstellen("Drawn and Quartered", "16,16,2,8", teams="1,1,2,2", start_gold=3000)
    assert "Teams [1, 1, 2, 2]" in msg
    assert "255" not in msg
    assert any(
        c.get("startGold")
        == {"human": 3000, "computer": 3000, "mode": "normal", "balance": "noAdvantage"}
        for batch in sent
        for c in batch
    )


def test_shc_aufstellen_fairness_guard_before_mutations_and_start_gold_readback(monkeypatch):
    """Astra P1 #3: aufstellen() must run fairness/start_gold guards BEFORE any lobby mutations
    and verify explicit STARTGOLD readback (raising Fehler if unconfirmed or mismatched)."""
    touched: list[str] = []
    monkeypatch.setattr(
        shc, "zustand", lambda: touched.append("zustand") or {"ansicht": shc.HAUPTMENUE}
    )
    monkeypatch.setattr(shc, "menue", lambda: touched.append("menue"))
    monkeypatch.setattr(shc, "senden", lambda *a, **k: touched.append("senden") or [])

    # 1. fair=True with gold != 3 rejects BEFORE any lobby call
    with pytest.raises(shc.Fehler, match="gold=3"):
        shc.aufstellen("Drawn and Quartered", "16,2", gold="2", fair=True)
    assert touched == []

    # 2. fair=True with asymmetric start_gold rejects BEFORE any lobby call
    with pytest.raises(shc.Fehler, match="gleiches Startgold"):
        shc.aufstellen(
            "Drawn and Quartered",
            "16,2",
            start_gold={"human": 5000, "computer": 1000},
            fair=True,
        )
    assert touched == []

    # 3. Unconfirmed or mismatched STARTGOLD readback raises shc.Fehler
    first = {
        shc.KARTEN_INDEX + 4 * 0: [10],
        shc.SPIELART: [1],
        shc.VORTEIL: [3],
        shc.MAP_SCROLL: [0],
        shc.MAP_ROW: [0],
        shc.MAP_READ: [0],
        shc.SCHILDER: [10, 10, 20, 20] + [shc.NO_CHANGE] * 12,
    }
    monkeypatch.setattr(shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.HAUPTMENUE})
    monkeypatch.setattr(shc, "until_screen", lambda wanted: {"ansicht": wanted})
    monkeypatch.setattr(shc, "lobby_ready", lambda: None)
    monkeypatch.setattr(shc, "kartenliste", lambda neu=False: (["Drawn and Quartered"], [10]))
    monkeypatch.setattr(shc, "lesen_nach", lambda commands, warte=None: dict(first))

    # Empty response -> raises Fehler
    monkeypatch.setattr(shc, "senden", lambda commands, warte=None, bis=None: [])
    with pytest.raises(shc.Fehler, match="startGold nicht bestaetigt"):
        shc.aufstellen("Drawn and Quartered", "16", start_gold=3000, fair=True)

    # Mismatched readback -> raises Fehler
    monkeypatch.setattr(
        shc,
        "senden",
        lambda commands, warte=None, bis=None: (
            ["STARTGOLD mode=0 balance=2: human 2000->2000, computer 2000->3000 (0x00616690)"]
            if any("startGold" in c for c in commands)
            else []
        ),
    )
    with pytest.raises(shc.Fehler, match="stimmt nach Ruecklesen nicht"):
        shc.aufstellen("Drawn and Quartered", "16", start_gold=3000, fair=True)

    # Astra Re-Review P1 #3: fair=True rejects human-only partial override AND mismatched mode/balance row readback
    with pytest.raises(shc.Fehler, match="ausdruecklich beide Startgold-Werte"):
        shc.aufstellen("Drawn and Quartered", "16", start_gold={"human": 5000}, fair=True)

    monkeypatch.setattr(
        shc,
        "senden",
        lambda commands, warte=None, bis=None: (
            ["STARTGOLD mode=1 balance=2: human 2000->3000, computer 2000->3000 (0x006166B8)"]
            if any("startGold" in c for c in commands)
            else []
        ),
    )
    with pytest.raises(shc.Fehler, match="Zeile stimmt nach Ruecklesen nicht"):
        shc.aufstellen("Drawn and Quartered", "16", start_gold=3000, fair=True)


def test_astra_rereview_pr2_start_false_dispatch_map_name_and_unit_2500_bound(
    tmp_path, monkeypatch
):
    """Regression tests for all 4 Astra Re-Review findings on PR #2:
    - P0: eigenesGefecht=False is treated as a start in startsperre AND never dispatches in Lua
    - P1: befehl.sende + shc.starten forward verified map_name into startsperre.filtern
    - P1: Lua cmd.startGold rejects fair partial override
    - P1: Lua cmd.snap / cmd.stance enforce OpenSHC's exclusive 2500-entry unit array bound (1..2499)
    """
    from selfaware.execution import startsperre
    from selfaware.game.ucp import befehl

    # 1. P0: Packet with eigenesGefecht=True + eigenesGefecht=False is rejected as multi-start (permit untouched)
    permit_file = tmp_path / "permit.json"
    permit_file.write_text(
        json.dumps(
            {
                "mode": "league_batch",
                "authorized_by": "test",
                "weg": "befehl",
                "remaining": 2,
                "allowed_instances": ["Hillclimb-Vanilla"],
                "allowed_maps": ["Map A"],
            }
        ),
        encoding="utf-8",
    )
    mixed_pkt = {
        "befehle": [
            {"eigenesGefecht": True, "karte": "Map A"},
            {"eigenesGefecht": False, "karte": "Map B"},
        ]
    }
    pkt, msgs = startsperre.filtern(mixed_pkt, pfad=str(permit_file), instance="Hillclimb-Vanilla")
    assert pkt is None and any("multiple start commands (2)" in m for m in msgs)
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # 2. P1: shc.starten(map_name=...) -> shc.senden -> befehl.sende -> startsperre.filtern(map_name=...)
    seen_filter_kwargs: list[dict] = []

    class _DummyGuard:
        @staticmethod
        def filtern(b, **kw):
            seen_filter_kwargs.append(dict(kw))
            return None, ["STARTSPERRE: league_batch allowed (remaining=1)"]

    monkeypatch.setattr(befehl, "_kanal_frei", lambda: None)
    monkeypatch.setattr(
        befehl,
        "_guards",
        lambda: (
            type("L", (), {"filtern": staticmethod(lambda b: (b, []))})(),
            type("K", (), {"filtern": staticmethod(lambda b: (b, []))})(),
            _DummyGuard,
            None,
        ),
    )
    monkeypatch.setattr(befehl, "new_ids", lambda n: list(range(1, n + 1)))
    monkeypatch.setattr(shc, "until_screen", lambda _s: {"ansicht": shc.IN_PARTIE})
    monkeypatch.setattr(shc, "held", lambda _s: {"tick": 1, "text": "ok"})
    monkeypatch.setattr(shc, "disarm_tick_pause", lambda: None)
    shc.starten(map_name="Drawn and Quartered")
    assert seen_filter_kwargs == [{"map_name": "Drawn and Quartered"}]

    # 3 & 4. Lua: eigenesGefecht=false never dispatches; unit index 2500 rejected in snap & stance; fair startGold rejects human-only
    mem: dict[int, int] = {
        TICK: 50,
        PAUSE: 0,
        SLOT_ICH: 2,
        TEAMS + 2 * 4: 1,  # team 1
        TEAMS + 3 * 4: 2,  # team 2
        UNITS_STATE: 2505,  # maxUnits >= 2500
    }
    # Unit 2500 (OUT OF BOUNDS of units[2500]!) as seat 2 soldier right next to seat 3 assassin at unit 5
    u2500 = UNITS + 2500 * UNIT_SIZE
    mem[u2500 + 0x8C] = 1
    mem[u2500 + 0x8E] = 22  # archer
    mem[u2500 + 0x96] = 2  # seat 2
    mem[u2500 + 0xC4] = 200
    mem[u2500 + 0xC6] = 200
    mem[u2500 + 728] = 5  # tribe 5
    # Active tribe 5 owned by seat 2
    tr5 = TR_BASE + 5 * 0x334
    mem[tr5 + 0x18] = 1
    mem[tr5 + 0x04] = 2
    # Seat 3 hidden assassin at unit 5 on (205, 200)
    u5 = UNITS + 5 * UNIT_SIZE
    mem[u5 + 0x8C] = 1
    mem[u5 + 0x8E] = 73  # assassin
    mem[u5 + 0x96] = 3  # seat 3
    mem[u5 + 0xC4] = 205
    mem[u5 + 0xC6] = 200

    exposed: list[int] = []
    queued, base_expose = _command_recorder(mem)

    def expose(addr, argc, cc):
        exposed.append(addr)
        return base_expose(addr, argc, cc)

    lua, mod, counts, _ = lua_guards.load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # eigenesGefecht=false must NOT call exposeCode(setupLobby) or dispatch
    mod.handleCommand(lua.eval('{ eigenesGefecht = false, karte = "Map B" }'))
    assert 0x00487650 not in exposed

    # fair startGold with human-only must be refused (zero writes, warning logged)
    counts["logs"].clear()
    mem[START_GOLD_NORMAL_HUMAN] = 2000
    mem[START_GOLD_NORMAL_AI] = 2000
    mod.handleCommand(lua.eval("{ startGold = { human = 5000, fair = true } }"))
    assert any("STARTGOLD abgelehnt" in m for _, m in counts["logs"])
    assert mem[START_GOLD_NORMAL_HUMAN] == 2000 and mem[START_GOLD_NORMAL_AI] == 2000

    # Unit 2500 must NEVER reveal unit 5's assassin OR appear in SNAP OR trigger STANCE!
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, snap = { 5, 2500 } }"))
    snap_lines = [m for _, m in counts["logs"] if m.startswith("SNAP ")]
    assert snap_lines == ["SNAP "], f"OOB unit 2500 leaked into SNAP: {snap_lines}"

    counts["logs"].clear()
    queued.clear()
    mod.handleCommand(lua.eval("{ player = 2, stance = { einheiten = { 2500 }, stance = 0 } }"))
    assert queued == [] and any("STANCE" in m and "abgelehnt" in m for _, m in counts["logs"])

    # Astra Final Verify P0: button nr=4.0 / "04" / "0x4" / "0x1p2" and combined eigenesGefecht + start button
    for nr_val in (4.0, "04", " 4.0 ", "0x4", "0x1p2"):
        pkt, msgs = startsperre.filtern(
            {"knopf": startsperre.START_KNOPF[0], "nr": nr_val},
            pfad=str(permit_file),
            instance="Hillclimb-Vanilla",
        )
        assert pkt is None, f"nr={nr_val!r} bypassed startsperre!"
    combined = {
        "eigenesGefecht": True,
        "karte": "Map A",
        "knopf": startsperre.START_KNOPF[0],
        "nr": 4,
    }
    pkt, msgs = startsperre.filtern(combined, pfad=str(permit_file), instance="Hillclimb-Vanilla")
    assert pkt is None and any("multiple start commands (2)" in m for m in msgs)
    assert json.loads(permit_file.read_text(encoding="utf-8"))["remaining"] == 2

    # Lua KNOPF rejects fractional nr (4.5), hex/hex-float strings, and 64-bit decimal overflow ("18446744073709551620")
    for bad_lua_nr in ("4.5", '"0x4"', '"0x1p2"', '"18446744073709551620"', "2147483648"):
        exposed.clear()
        mod.handleCommand(
            lua.eval(f'{{ knopf = "LobbyMenu_LobbyscreenStartButtonClick", nr = {bad_lua_nr} }}')
        )
        assert exposed == [], f"Lua KNOPF dispatched invalid/overflow nr={bad_lua_nr}"

    # Very large Python ints must not raise OverflowError in startsperre
    pkt_huge, _ = startsperre.filtern(
        {"knopf": startsperre.START_KNOPF[0], "nr": 10**400},
        pfad=str(permit_file),
        instance="Hillclimb-Vanilla",
    )
    assert pkt_huge is not None

    # Astra Final Verify P1 #2: failed aufstellen() clears _LAST_LOBBY_MAP so stale Map A cannot be reused
    shc._LAST_LOBBY_MAP = "Map A"
    with pytest.raises(shc.Fehler):
        shc.aufstellen("Map B", "", fair=True)
    assert shc._LAST_LOBBY_MAP is None

    # Astra Final Verify P1 #3: Lua cmd.startGold rejects fractional mode=0.1 and mismatched lobby mode in fair mode
    mem[0x01A245A4] = 1  # lobby mode = 1 (normal -> idx 0)
    mem[START_GOLD_NORMAL_HUMAN] = 2000
    mem[START_GOLD_NORMAL_AI] = 2000
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval("{ startGold = { mode = 0.1, balance = 2, human = 4500, computer = 4500 } }")
    )
    assert mem[START_GOLD_NORMAL_HUMAN] == 2000 and mem[START_GOLD_NORMAL_AI] == 2000
    assert any("ganzzahliger Modus" in m for _, m in counts["logs"])

    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            '{ startGold = { mode = "crusader", balance = "noAdvantage", human = 4500, computer = 4500, fair = true } }'
        )
    )
    assert any("passt nicht zur Lobby-Spielart" in m for _, m in counts["logs"])

    # Unknown lobby modes (0 and 4) must also reject fair startGold before writing
    for bad_lobby_mode in (0, 4):
        mem[0x01A245A4] = bad_lobby_mode
        mem[START_GOLD_NORMAL_HUMAN] = 2000
        mem[START_GOLD_NORMAL_AI] = 2000
        counts["logs"].clear()
        mod.handleCommand(
            lua.eval(
                '{ startGold = { mode = "normal", balance = "noAdvantage", human = 4500, computer = 4500, fair = true } }'
            )
        )
        assert mem[START_GOLD_NORMAL_HUMAN] == 2000 and mem[START_GOLD_NORMAL_AI] == 2000
        assert any("passt nicht zur Lobby-Spielart" in m for _, m in counts["logs"])
