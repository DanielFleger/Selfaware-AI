"""Performance and correctness guards for the Lua game-side bridge (eye.lua, init.lua, logik.lua).

Runs the real Lua scripts in lupa under a strict UCP3-like _ENV metatable that forbids any global
assignment, verifying zero regressions in correctness alongside hard upper bounds on syscalls,
exposeCode thunk creations, memory reads, and algorithmic complexity.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa")

ROOT = Path(__file__).resolve().parent.parent
UCP_ROOT = ROOT.parent
EYE_LUA = ROOT / "ai" / "eye" / "eye.lua"
INIT_LUA_REPO = ROOT / "bridge" / "villagestudio" / "init.lua"
LOGIK_LUA_REPO = ROOT / "bridge" / "villagestudio" / "logik.lua"
INIT_LUA_GAME = (
    INIT_LUA_REPO
    if INIT_LUA_REPO.is_file()
    else UCP_ROOT / "SamurAI-Game" / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
)
INIT_LUA_MIRROR = (
    UCP_ROOT / "SamurAI" / "game" / "ucp" / "modules" / "villagestudio-0.1.0" / "init.lua"
)
LOGIK_LUA_GAME = (
    LOGIK_LUA_REPO
    if LOGIK_LUA_REPO.is_file()
    else UCP_ROOT / "SamurAI-Game" / "ucp" / "villagestudio" / "logik.lua"
)
LOGIK_LUA_MIRROR = UCP_ROOT / "SamurAI" / "game" / "ucp" / "villagestudio" / "logik.lua"

# Memory addresses matching eye.lua and logik.lua
TICK = 0x0117CADC
VIEW = 0x01FE7D1C
SEED = 0x01A279C4
MAP_NAME = 0x01A22F9C
FULL_ID = 0x0191DE10
CURRENT_AI = 0x0191DE7C
TEAMS = 0x0117D548
GAME_OVER = 0x0117D500
PLAYER_ALIVE = 0x0117EF40
PLAYERS = 0x0115BDF8
PLAYER_SIZE = 0x39F4
GOODS = 1232
UNITS_STATE = 0x01387F38
UNITS = 0x0138854C
UNIT_SIZE = 0x490
BUILDINGS = 0x00F98534
BUILDING_COUNT = 0x00F98528
BUILDING_SIZE = 0x32C
GEBAEUDE = 0x00F98520
SLOT_ICH = 0x01A275DC
PAUSE = 0x01FEA054
AUSWAHL_BITS = UNITS_STATE + 116
WEGNETZ = 0x01DF70D8
ROW_TABLE = 0x023372F8
LS_TREES = 0x00F2CC38
MATCH = 14
DENIED = 13


def auf_karte(x: int, y: int) -> bool:
    if y < 0 or y >= 400:
        return False
    first = (199 - y) if y < 200 else (y - 200)
    return first <= x < (400 - first)


def make_strict_env(lua, extra_globals: dict):
    """Build a strict UCP3-like module _ENV table: reads fall back to _G, any global write errors."""
    builder = lua.eval(
        """
        function(extra)
          local env = {}
          for k, v in pairs(extra) do env[k] = v end
          return setmetatable(env, {
            __index = _G,
            __newindex = function(_, k, _)
              error("global assignment not permitted in module: " .. tostring(k), 2)
            end,
          })
        end
        """
    )
    tbl = lua.eval("{}")
    for k, v in extra_globals.items():
        tbl[k] = v
    return builder(tbl)


def populate_row_table(mem: dict[int, int]) -> None:
    """Populate Stronghold Crusader's 400-row diamond tile lookup table at 0x023372F8."""
    start = 0
    for y in range(400):
        first = (199 - y) if y < 200 else (y - 200)
        width = 400 - 2 * first
        mem[ROW_TABLE + y * 12] = first
        mem[ROW_TABLE + y * 12 + 4] = start
        mem[ROW_TABLE + y * 12 + 8] = start - first
        start += width
    assert start == 80400


def tile_index(mem: dict[int, int], x: int, y: int) -> int:
    return mem[ROW_TABLE + y * 12 + 8] + x


def load_logik_strict(tmp_path: Path, monkeypatch, mem: dict[int, int], expose_fn=None):
    """Load real logik.lua under a strict no-global-assignment _ENV with instrumented core."""
    assert LOGIK_LUA_REPO.is_file(), f"tracked bridge file missing: {LOGIK_LUA_REPO}"
    folder = tmp_path / "ucp" / "villagestudio"
    (folder / "abzug").mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    counts = {
        "reads": 0,
        "writes": 0,
        "expose": 0,
        "auswahl_touches": 0,
        "auswahl_writes": 0,
        "logs": [],
    }

    def read_any(addr):
        counts["reads"] += 1
        if AUSWAHL_BITS <= addr < AUSWAHL_BITS + 400:
            counts["auswahl_touches"] += 1
        return mem.get(addr, 0)

    def write_any(addr, val):
        counts["writes"] += 1
        if AUSWAHL_BITS <= addr < AUSWAHL_BITS + 400:
            counts["auswahl_touches"] += 1
            counts["auswahl_writes"] += 1
        mem[addr] = val

    def expose(addr, argc, cc):
        counts["expose"] += 1
        if expose_fn is not None:
            return expose_fn(addr, argc, cc)
        return lambda *a: 0

    core = lua.eval("{}")
    core.readInteger = read_any
    core.readSmallInteger = read_any
    core.readByte = read_any
    core.writeInteger = write_any
    core.writeSmallInteger = write_any
    core.writeByte = write_any
    core.exposeCode = expose

    env = make_strict_env(
        lua,
        {
            "core": core,
            "INFO": 1,
            "WARNING": 2,
            "log": lambda lvl, msg: counts["logs"].append((lvl, msg)),
        },
    )
    src = LOGIK_LUA_REPO.read_text(encoding="utf-8")
    loader = lua.eval(
        "function(src, env) local chunk = assert(load(src, 'logik.lua', 't', env)); return chunk({}) end"
    )
    mod = loader(src, env)
    return lua, mod, counts, folder


# ---------------------------------------------------------------------------
# 1. Syntax, strict _ENV global-assignment trap, mirror parity, path hygiene
# ---------------------------------------------------------------------------


def test_lua_files_load_cleanly_under_strict_ucp3_env_and_have_no_user_paths(tmp_path, monkeypatch):
    for path in (EYE_LUA, INIT_LUA_REPO, LOGIK_LUA_REPO):
        assert path.is_file(), f"tracked Lua file missing: {path}"
        text = path.read_text(encoding="utf-8")
        assert "C:\\Users\\" not in text and "C:/Users/" not in text, f"user path leaked in {path}"

    # eye.lua under strict _ENV
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    mem = {VIEW: MATCH, TICK: 1}
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )
    mod.tick()
    assert (folder / "eye.json").exists()

    # logik.lua under strict _ENV
    _, logik_mod, _, _ = load_logik_strict(tmp_path, monkeypatch, {TICK: 10, PAUSE: 0})
    logik_mod.everyTick()


# ---------------------------------------------------------------------------
# 2. init.lua: throttled checkLogic (400 ticks), 1-tick command latency,
#    explicit cmd.reload, cached SetWindowPos exposeCode
# ---------------------------------------------------------------------------


def test_init_lua_throttles_logik_reads_keeps_1tick_commands_and_caches_setwindowpos(
    tmp_path, monkeypatch
):
    assert INIT_LUA_REPO.is_file(), f"tracked bridge file missing: {INIT_LUA_REPO}"
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    (folder / "logik.lua").write_text(
        "local n = 0; return { everyTick = function() n = n + 1 end, handleCommand = function(c) _G._last_cmd = c end }",
        encoding="utf-8",
    )

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    hooks = {}
    expose_calls: dict[int, int] = {}
    mem = {
        0x00F98338 + 0xAC: 0x1234,  # WINDOWSTRUKTUR_HWND
        0x0059E208: 0x770001,  # IAT_GETFOREGROUNDWND
        0x0059E1F4: 0x770002,  # IAT_SETWINDOWPOS
    }

    def expose(addr, argc, cc):
        expose_calls[addr] = expose_calls.get(addr, 0) + 1
        if addr == 0x770001:
            return lambda: 0x1234
        return lambda *a: 1

    def hook_code(fn, addr, *rest):
        hooks[addr] = fn
        return lambda *a: 0

    core = lua.eval("{}")
    core.AOBScan = lambda aob, base: abs(hash(aob)) & 0xFFFFFF
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    core.exposeCode = expose
    core.hookCode = hook_code

    json_mod = lua.eval("{}")
    json_mod.decode = lambda self, raw: lua.table_from(json.loads(raw))

    # Track io.open calls on logik.lua vs befehl.json
    lua.execute(
        """
        local real_open = io.open
        _logik_opens = 0
        _befehl_opens = 0
        io.open = function(path, mode)
          if path:find("logik.lua", 1, true) then _logik_opens = _logik_opens + 1 end
          if path:find("befehl.json", 1, true) then _befehl_opens = _befehl_opens + 1 end
          return real_open(path, mode)
        end
        """
    )

    env = make_strict_env(
        lua,
        {
            "core": core,
            "json": json_mod,
            "modules": lua.eval("{}"),
            "INFO": 1,
            "WARNING": 2,
            "log": lambda lvl, msg: None,
        },
    )
    init_mod = lua.eval("function(s, e) return assert(load(s, 'init.lua', 't', e))() end")(
        INIT_LUA_REPO.read_text(encoding="utf-8"), env
    )
    init_mod.enable(init_mod, None)

    # Identify the 2 hooked callbacks (processGameTick takes 1 arg, renderBltAndFlip takes 2)
    # Hook registration order in enable(): first processGameTick, second renderBltAndFlip
    hook_list = list(hooks.values())
    game_tick_hook, menu_frame_hook = hook_list[0], hook_list[1]

    # Run 1,000 game ticks: logik.lua should only be opened every 400 ticks (+1 initial in enable)
    lua.globals()._logik_opens = 0
    lua.globals()._befehl_opens = 0
    for _ in range(1000):
        game_tick_hook(0)

    assert lua.globals()._logik_opens == 2, (
        f"expected 2 periodic logik.lua checks in 1000 ticks (at 400 & 800), got {lua.globals()._logik_opens}"
    )
    assert lua.globals()._befehl_opens == 1000, "befehl.json must remain polled every single tick"

    # 1-tick command latency check
    (folder / "befehl.json").write_text('{"ping": 42}', encoding="utf-8")
    game_tick_hook(0)
    assert lua.globals()._last_cmd["ping"] == 42

    # Explicit cmd.reload == true triggers immediate reload without waiting 400 ticks
    opens_before = lua.globals()._logik_opens
    (folder / "logik.lua").write_text(
        "return { everyTick = function() end, handleCommand = function(c) _G._reloaded = c.tag end }",
        encoding="utf-8",
    )
    (folder / "befehl.json").write_text('{"reload": true, "tag": 99}', encoding="utf-8")
    game_tick_hook(0)
    assert lua.globals()._logik_opens == opens_before + 1
    assert lua.globals()._reloaded == 99

    # fensterNachHinten caches exposeCode(SetWindowPos) across 60 consecutive menu frames
    expose_calls[0x770002] = 0
    for _ in range(60):
        menu_frame_hook(0, 0)
    assert expose_calls[0x770002] == 1, (
        f"SetWindowPos must be exposed once, got {expose_calls[0x770002]}"
    )

    # Error-recovery regression (Opus P1): after a runtime error, init.lua MUST still throttle
    # disk reads (not spin every tick) AND clear logicRaw so explicit cmd.reload recovers cleanly!
    (folder / "logik.lua").write_text(
        "return { everyTick = function() error('boom') end }", encoding="utf-8"
    )
    (folder / "befehl.json").write_text('{"reload": true, "tag": 100}', encoding="utf-8")
    game_tick_hook(0)  # reloads broken logik
    game_tick_hook(0)  # everyTick errors -> custom=nil, logicRaw=nil
    opens_after_err = lua.globals()._logik_opens
    for _ in range(50):
        game_tick_hook(0)
    assert lua.globals()._logik_opens == opens_after_err, "broken logik.lua must remain throttled"
    (folder / "logik.lua").write_text(
        "return { everyTick = function() end, handleCommand = function(c) _G._recovered = c.tag end }",
        encoding="utf-8",
    )
    (folder / "befehl.json").write_text('{"reload": true, "tag": 101}', encoding="utf-8")
    game_tick_hook(0)
    assert lua.globals()._recovered == 101


# ---------------------------------------------------------------------------
# 3. eye.lua: JSON equivalence, at_fire field, map cache, keep_seats fast path
# ---------------------------------------------------------------------------


def test_eye_json_equivalence_at_fire_and_empty_objects(tmp_path, monkeypatch):
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {
        VIEW: MATCH,
        TICK: 250,
        GAME_OVER: 1,
        SEED: 987654321,
        UNITS_STATE: 0,
        BUILDING_COUNT: 0,
    }
    # Map name with CP1252 umlaut + stripped quote/backslash/control chars
    raw_map = 'Dicht "gedrängt"\\\x07!'.encode("cp1252") + b"\0"
    for i, b in enumerate(raw_map):
        mem[MAP_NAME + i] = b

    # Populate player 2 fields including at_fire (+136) and goods 1..24
    p2 = PLAYERS + 2 * PLAYER_SIZE
    mem[p2 + 96] = 7500  # popularity
    mem[p2 + 108] = 1234  # peasant_clock
    mem[p2 + 116] = 48  # housing
    mem[p2 + 136] = 6  # at_fire
    mem[p2 + 1340] = 19  # army
    mem[p2 + 8356] = 1  # weeks_without_food
    mem[p2 + 8464] = 400  # pop_ale
    mem[p2 + 8468] = 200  # pop_religion
    mem[p2 + 8472] = -300  # pop_fear
    mem[p2 + 8500] = -3  # fear_level
    mem[p2 + 8540] = -400  # pop_tax
    mem[p2 + 8544] = 800  # pop_food
    mem[p2 + 8548] = 0  # pop_crowding
    mem[p2 + 8576] = 37  # population
    mem[p2 + 8584] = 5  # tax_level
    mem[p2 + 8588] = 3  # rations
    mem[p2 + 8748] = 100  # pop_fair
    mem[p2 + 0x2154] = 420  # last_month_tax
    mem[p2 + 0x2210] = 3  # lord_killed_by
    mem[p2 + 0x2230] = 17  # troops_lost
    mem[p2 + 0x2234] = 29  # troops_killed
    mem[p2 + 8960] = 17  # ai_type
    mem[FULL_ID + 2 * 4] = 1
    mem[CURRENT_AI + 2 * 4] = 16
    mem[TEAMS + 2 * 4] = 2
    mem[PLAYER_ALIVE + 2 * 2] = 1
    for rt in range(1, 25):
        mem[p2 + GOODS + rt * 4] = rt * 10

    map_byte_reads = [0]
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)

    def read_byte(a):
        if MAP_NAME <= a < MAP_NAME + 64:
            map_byte_reads[0] += 1
        return mem.get(a, 0)

    core.readByte = read_byte
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    # Tick 250 with 0 units / 0 buildings -> units & buildings MUST be JSON objects {}, NOT []
    mod.tick()
    snap = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap["units"] == {} and isinstance(snap["units"], dict)
    assert snap["buildings"] == {} and isinstance(snap["buildings"], dict)
    assert snap["map"] == "Dicht gedrängt!"
    assert snap["tick"] == 250 and snap["view"] == MATCH and snap["seed"] == 987654321
    assert snap["game_over"] == 1
    assert set(snap["cost"].keys()) == {"n", "last", "max", "sum", "read"}
    assert len(snap["players"]) == 8

    pl2 = snap["players"][1]
    assert pl2["slot"] == 2
    assert pl2["at_fire"] == 6
    assert pl2["popularity"] == 7500
    assert pl2["housing"] == 48
    assert pl2["army"] == 19
    assert pl2["pop_fear"] == -300
    assert pl2["team"] == 2
    assert pl2["alive"] == 1
    assert pl2["winning_team"] == 1
    assert pl2["lord_killed_by"] == 3
    assert pl2["troops_lost"] == 17
    assert pl2["troops_killed"] == 29
    assert pl2["last_month_tax"] == 420
    assert pl2["human_entry"] == 1
    assert pl2["current_ai"] == 16
    assert pl2["goods"] == [rt * 10 for rt in range(1, 25)]

    # Add units & buildings and verify counts + map cache hit across 50 ticks
    # OpenSHC exclusive upper bounds: maxUnitsCount=6 scans slots 1..5; maxBuildingsCount=5 scans 1..4.
    mem[UNITS_STATE] = 6
    for i, (st, owner, kind) in enumerate(
        [(2, 2, 22), (2, 2, 22), (0, 2, 22), (2, 1, 55), (2, 2, 24)], start=1
    ):
        u = UNITS + i * UNIT_SIZE
        mem[u + 0x8C] = st
        mem[u + 0x96] = owner
        mem[u + 0x8E] = kind
    mem[BUILDING_COUNT] = 5
    for i, (st, owner, kind) in enumerate(
        [(1, 2, 40), (3, 2, 40), (1, 2, 10), (1, 1, 10)], start=1
    ):
        b = BUILDINGS + i * BUILDING_SIZE
        mem[b + 208] = st
        mem[b + 214] = owner
        mem[b + 210] = kind

    reads_after_first = map_byte_reads[0]
    for t in range(251, 301):
        mem[TICK] = t
        mod.tick()
    assert map_byte_reads[0] == reads_after_first, (
        "MAP_NAME must stay cached while seed/view unchanged"
    )

    snap2 = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap2["units"] == {"2:22": 2, "1:55": 1, "2:24": 1}
    assert snap2["buildings"] == {"2:40": 1, "2:10": 1, "1:10": 1}

    # Changing SEED invalidates MAP_NAME cache
    for i, b in enumerate(b"New Map\0"):
        mem[MAP_NAME + i] = b
    mem[SEED] = 111222333
    mem[TICK] = 301
    mod.tick()
    snap3 = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap3["map"] == "New Map"
    assert map_byte_reads[0] > reads_after_first


def test_eye_keep_seats_zero_syscall_fast_path_and_crash_recovery(tmp_path, monkeypatch):
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    (folder / "seats.txt").write_text("*:16", encoding="ascii")

    mem = {
        VIEW: MATCH,
        TICK: 100,
        # Slot 2: SamurAI held (entry=1, ai=16, kind=0)
        CURRENT_AI + 2 * 4: 16,
        FULL_ID + 2 * 4: 1,
        PLAYERS + 2 * PLAYER_SIZE + 8960: 0,
        # Slot 3: Rat playing normally (entry=-1, ai=1, kind=2)
        CURRENT_AI + 3 * 4: 1,
        FULL_ID + 3 * 4: -1,
        PLAYERS + 3 * PLAYER_SIZE + 8960: 2,
    }
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        f"""
        local real_open = io.open
        _seat_opens = 0
        _seat_held = true
        io.open = function(path, mode)
          if path:find("seats.txt", 1, true) then
            _seat_opens = _seat_opens + 1
            if _seat_held and mode == "r+" then return nil, "denied", {DENIED} end
          end
          return real_open(path, mode)
        end
        """
    )
    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    # 200 running ticks -> only probed every 50 ticks (4 probes x 2 opens = 8 instead of 400 = 98% cut)
    for t in range(100, 300):
        mem[TICK] = t
        mod.tick()
    assert lua.globals()._seat_opens <= 10

    # 100 paused calls (same tick) -> 0 additional syscalls
    opens_before_pause = lua.globals()._seat_opens
    for _ in range(100):
        mod.tick()
    assert lua.globals()._seat_opens == opens_before_pause

    # Save load takes entry away while tick stands still -> immediate same-tick recovery!
    mem[FULL_ID + 2 * 4] = -1
    mod.tick()
    assert mem[FULL_ID + 2 * 4] == 1

    # Starter crashes (file unlocked): periodic re-probe within 50 ticks restores built-in AI
    lua.globals()._seat_held = False
    for t in range(300, 355):
        mem[TICK] = t
        mod.tick()
    assert mem[PLAYERS + 2 * PLAYER_SIZE + 8960] == 17
    assert mem[FULL_ID + 2 * 4] == -1


# ---------------------------------------------------------------------------
# 4. logik.lua: platzsuche O(r^2) + diamond bounds, platzkarte/wegkarte skip,
#    wegtest early exit, lagebild caching & fire binary search, rohstoffkarte,
#    angriff laufDirekt & queue safeguards, bounded erledigt, idle everyTick
# ---------------------------------------------------------------------------


def test_logik_platzsuche_exact_order_and_diamond_tile_bound(tmp_path, monkeypatch):
    mem: dict[int, int] = {TICK: 10}
    visited: list[tuple[int, int]] = []
    platz_calls = [0]

    def expose(addr, argc, cc):
        if addr == 0x005037B0:

            def platz_fn(this, sp, x, y, m, g):
                platz_calls[0] += 1
                visited.append((x, y))
                mem[0x01FE7B3C] = 1  # not free
                mem[0x01FE7B40] = 3
                return 0

            return platz_fn
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Verify exact visit order against original O(r^3) loop filtered by auf_karte
    cx, cy, r = 200, 200, 12
    mod.handleCommand(
        lua.eval(
            f"{{ platzsuche = {{ spieler = 1, mapper = 10, groesse = 3, x = {cx}, y = {cy}, r = {r}, max = 1 }} }}"
        )
    )
    expected = []
    for ring in range(0, r + 1):
        for dx in range(-ring, ring + 1):
            for dy in range(-ring, ring + 1):
                if max(abs(dx), abs(dy)) == ring and auf_karte(cx + dx, cy + dy):
                    expected.append((cx + dx, cy + dy))
    assert visited == expected
    assert counts["expose"] == 1

    # Corner completely off-diamond -> 0 platzFn calls
    visited.clear()
    platz_calls[0] = 0
    mod.handleCommand(
        lua.eval(
            "{ platzsuche = { spieler = 1, mapper = 10, groesse = 3, x = 5, y = 5, r = 30, max = 1 } }"
        )
    )
    assert platz_calls[0] == 0

    # Full-map worst-case search (r=250 from center): strictly <= 80,400 tiles and 0 extra exposeCode
    visited.clear()
    platz_calls[0] = 0
    expose_before = counts["expose"]
    mod.handleCommand(
        lua.eval(
            "{ platzsuche = { spieler = 1, mapper = 10, groesse = 3, x = 200, y = 200, r = 250, max = 1 } }"
        )
    )
    assert platz_calls[0] == 80400
    assert counts["expose"] == expose_before


def test_logik_platzkarte_and_wegkarte_skip_off_diamond_tiles(tmp_path, monkeypatch):
    mem: dict[int, int] = {TICK: 42}
    populate_row_table(mem)
    platz_calls = [0]

    def expose(addr, argc, cc):
        if addr == 0x005037B0:

            def platz_fn(this, sp, x, y, m, g):
                platz_calls[0] += 1
                mem[0x01FE7B3C] = 0  # free
                return 0

            return platz_fn
        return lambda *a: 0

    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # Box (0,0)-(19,19) is 100% off-diamond (first=199..180)
    mod.handleCommand(
        lua.eval(
            "{ platzkarte = { spieler = 1, mapper = 10, groesse = 3, x0 = 0, y0 = 0, x1 = 19, y1 = 19 } }"
        )
    )
    assert platz_calls[0] == 0
    lines = (folder / "abzug" / "platzkarte.txt").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 21
    assert all(line == "0" * 20 for line in lines[1:])

    # wegkarte on off-diamond box: 0 tile reads beyond row basis, emits "0:0:0:0:0:0"
    counts["reads"] = 0
    mod.handleCommand(lua.eval("{ wegkarte = { x0 = 0, y0 = 0, x1 = 9, y1 = 9 } }"))
    wlines = (folder / "abzug" / "wegkarte.txt").read_text(encoding="utf-8").splitlines()
    assert len(wlines) == 11
    assert all(line == " ".join(["0:0:0:0:0:0"] * 10) for line in wlines[1:])
    # Only tick() + SLOT_ICH + 10 row bases (<= 15 reads total vs 600+ unoptimized)
    assert counts["reads"] <= 20


def test_logik_wegtest_erster_early_exit_and_backward_compat(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 50,
        SLOT_ICH: 1,
        UNITS + 1 * 1168 + 0x96: 1,
        UNITS + 1 * 1168 + 0x8E: 22,
        UNITS + 1 * 1168 + 0xC8: 200,
        UNITS + 1 * 1168 + 0xCA: 200,
    }
    calls: list[tuple[int, int]] = []
    good_points = {(200, 200), (202, 200), (205, 200)}

    def expose(addr, argc, cc):
        if addr == 0x0053D3D0:

            def set_dest(this, nr, x, y, reuse):
                calls.append((x, y))
                return 1 if (x, y) in good_points else 0

            return set_dest
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. erster=true, first point succeeds -> 1 test call + 1 restore call = 2 total (vs 50!)
    pts49 = "{" + ",".join(f"{{{200 + i},200}}" for i in range(49)) + "}"
    mod.handleCommand(lua.eval(f"{{ wegtest = {{ nr = 1, erster = true, punkte = {pts49} }} }}"))
    assert len(calls) == 2
    assert any("WEGTEST 1: 1 " in msg for _, msg in counts["logs"])

    # 2. erster=true, first 2 fail, 3rd succeeds -> 3 test calls + 1 restore = 4, bits "001"
    calls.clear()
    counts["logs"].clear()
    pts5 = "{{201,200},{203,200},{202,200},{205,200},{200,200}}"
    mod.handleCommand(lua.eval(f"{{ wegtest = {{ nr = 1, erster = true, punkte = {pts5} }} }}"))
    assert len(calls) == 4
    assert any("WEGTEST 1: 001 " in msg for _, msg in counts["logs"])

    # 3. erster omitted -> tests all 5 points + restore = 6, bits "00111"
    calls.clear()
    counts["logs"].clear()
    mod.handleCommand(lua.eval(f"{{ wegtest = {{ nr = 1, punkte = {pts5} }} }}"))
    assert len(calls) == 6
    assert any("WEGTEST 1: 00111 " in msg for _, msg in counts["logs"])


def test_logik_lagebild_area_cache_and_fire_binary_search(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 77,
        SLOT_ICH: 1,
        UNITS_STATE: 121,
        BUILDING_COUNT: 61,
        0x02350304: 7,  # 6 fire slots
    }
    populate_row_table(mem)

    def set_area(x: int, y: int, area: int):
        mem[WEGNETZ + tile_index(mem, x, y) * 2] = area

    set_area(200, 200, 7)

    # 120 enemy units across 6 areas (odd areas reachable, even unreachable)
    for i in range(1, 121):
        u = UNITS + i * 1168
        mem[u + 0x8C] = 2
        mem[u + 0x8E] = 22
        mem[u + 0x96] = 2
        mem[u + 672] = 0
        ux, uy = 190 + (i % 20), 190 + (i // 20)
        mem[u + 0xB6] = ux * 8
        mem[u + 0xB8] = uy * 8
        set_area(ux, uy, 1 + (i % 6))

    # 60 enemy buildings across the same 6 areas
    for i in range(1, 61):
        b = GEBAEUDE + i * 0x32C
        mem[b + 0xE4] = 1
        mem[b + 0xE6] = 20
        mem[b + 0xEA] = 2
        bx, by = 150 + (i % 10) * 6, 150 + (i // 10) * 6
        mem[b + 0x102] = bx
        mem[b + 0x104] = by
        mem[b + 0x10C] = 3
        area = 1 + (i % 6)
        for d in range(-1, 4):
            for px, py in ((bx + d, by - 1), (bx + d, by + 3), (bx - 1, by + d), (bx + 3, by + d)):
                set_area(px, py, area)

    # 6 fires covering boundary tiles: k=0 (199,0), k=1 (200,0), k=40199 (399,199),
    # k=40200 (0,200), k=80399 (200,399), plus mid-map tile (200,200)
    fire_expected = [
        (199, 0),
        (200, 0),
        (399, 199),
        (0, 200),
        (200, 399),
        (200, 200),
    ]
    for idx, (fx, fy) in enumerate(fire_expected, start=1):
        e = 0x02350300 + idx * 0xE8
        mem[e + 0x3C] = 2
        mem[e + 0x3E] = 9
        mem[e + 0x60] = tile_index(mem, fx, fy)

    kann_hin_calls = [0]

    def expose(addr, argc, cc):
        if addr == 0x004A5320:

            def kann_hin(this, sp, a1, a2, flag):
                kann_hin_calls[0] += 1
                return 1 if (a2 % 2 == 1) else 0

            return kann_hin
        return lambda *a: 0

    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))

    # Only 6 distinct areas exist -> kannHin called at most 6 times (instead of 700+!)
    assert kann_hin_calls[0] <= 6
    assert counts["expose"] == 1

    # Verify exact reachability for every unit and every building
    u_lines = (folder / "abzug" / "lagebild.txt").read_text(encoding="utf-8").splitlines()
    assert u_lines[0] == "tick 77"
    assert len(u_lines) == 2 + 120
    for i, line in enumerate(u_lines[2:], start=1):
        cols = line.split()
        expected_reach = 1 if ((1 + (i % 6)) % 2 == 1) else 0
        assert int(cols[22]) == expected_reach

    g_lines = (folder / "abzug" / "gebaeude.txt").read_text(encoding="utf-8").splitlines()
    assert len(g_lines) == 1 + 60
    for i, line in enumerate(g_lines[1:], start=1):
        cols = line.split()
        expected_reach = 1 if ((1 + (i % 6)) % 2 == 1) else 0
        assert int(cols[7]) == expected_reach

    # Verify binary search produced exact coordinates for all 6 fires including boundaries
    f_lines = (folder / "abzug" / "feuer.txt").read_text(encoding="utf-8").splitlines()
    assert f_lines == ["x y"] + [f"{x} {y}" for x, y in fire_expected]

    # Second lagebild reuses hoisted _kannHin (no extra exposeCode!)
    expose_before = counts["expose"]
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    assert counts["expose"] == expose_before


def test_logik_rohstoffkarte_nur_baeume_skips_rohstoffe_scan(tmp_path, monkeypatch):
    mem: dict[int, int] = {TICK: 10, LS_TREES + 16: 3}
    for i in (1, 3):
        t = LS_TREES + 28 + i * 156
        mem[t + 68] = 2
        mem[t + 70] = 5
        mem[t + 98] = 150 + i
        mem[t + 100] = 160 + i
        mem[t + 128] = 3
        mem[t + 120] = 40
        mem[t + 122] = 40
        mem[t + 108] = 2

    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem)
    counts["reads"] = 0
    mod.handleCommand(lua.eval("{ rohstoffkarte = { nurBaeume = true } }"))

    assert not (folder / "abzug" / "rohstoffe.txt").exists()
    b_lines = (folder / "abzug" / "baeume.txt").read_text(encoding="utf-8").splitlines()
    assert b_lines == [
        "nr art zustand x y stufe rest voll groesse",
        "1 5 2 151 161 3 40 40 2",
        "3 5 2 153 163 3 40 40 2",
    ]
    assert counts["reads"] < 50  # did NOT scan 160,000 resource tiles


def test_logik_angriff_lauf_direkt_fast_path_and_queue_safeguards(tmp_path, monkeypatch):
    mem: dict[int, int] = {
        TICK: 500,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 500,
    }
    # Unit 10 (player 2 alive), unit 11 (player 2 dying), unit 12 (player 1 alive)
    mem[UNITS + 10 * 1168 + 0x96] = 2
    mem[UNITS + 10 * 1168 + 672] = 0
    mem[UNITS + 11 * 1168 + 0x96] = 2
    mem[UNITS + 11 * 1168 + 672] = 1
    mem[UNITS + 12 * 1168 + 0x96] = 1
    mem[UNITS + 12 * 1168 + 672] = 0

    dest_calls: list[tuple[int, int, int]] = []

    def expose(addr, argc, cc):
        if addr == 0x0053D3D0:

            def set_dest(this, nr, x, y, reuse):
                dest_calls.append((nr, x, y))
                return 1

            return set_dest
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)
    mod.handleCommand(lua.eval("{ laufDirekt = true }"))

    # Enqueue 2 commands for player 2 unit {10, 11}: second replaces first!
    mod.handleCommand(
        lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, lauf = {210, 210} } }")
    )
    mod.handleCommand(
        lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, lauf = {220, 225} } }")
    )
    assert any("1 aeltere Befehle fuer dieselben Einheiten ersetzt" in m for _, m in counts["logs"])

    # Execute queued command via everyTick: laufDirekt fast-path must NOT touch AUSWAHL_BITS or scan 500 units!
    counts["reads"] = 0
    counts["auswahl_touches"] = 0
    mod.everyTick()
    assert dest_calls == [(10, 220, 225)], (
        "only alive unit 10 of player 2 should move to new target"
    )
    assert counts["auswahl_touches"] == 0, "laufDirekt fast path must skip AUSWAHL_BITS"
    assert counts["reads"] < 40, (
        f"laufDirekt fast path must skip 500-unit scan (got {counts['reads']})"
    )

    # Queue is now empty: idle tick resets schlangeTakt to nil and performs 0 reads
    counts["reads"] = 0
    mod.everyTick()
    assert counts["reads"] == 0

    # Tick-reset safeguard: enqueue at tick 500 while paused, then drop tick to 5 -> stale command cleared!
    mem[PAUSE] = 1
    dest_calls.clear()
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10}, lauf = {230, 230} } }"))
    mem[TICK] = 5
    mem[PAUSE] = 0
    mod.everyTick()
    assert dest_calls == [], "stale attack from tick 500 must be discarded after tick reset to 5"
    assert any("neue Partie" in m for _, m in counts["logs"])

    # Fresh match at tick 6: newly enqueued command MUST execute normally!
    mem[TICK] = 6
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10}, lauf = {240, 245} } }"))
    mod.everyTick()
    assert dest_calls == [(10, 240, 245)]


def test_logik_erledigt_bounded_ring_buffer_after_20000_ids(tmp_path, monkeypatch):
    mem: dict[int, int] = {TICK: 10}
    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem)

    # Send 20,000 distinct lightweight commands with sequential IDs 1..20000
    run_batch = lua.eval(
        """
        function(hc)
          for id = 1, 20000 do
            hc({ id = id, laufDirekt = false })
          end
        end
        """
    )
    run_batch(mod.handleCommand)

    # Recent ID 20000 and 11809 (within last 8192) MUST be skipped as already done
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ befehle = { { id = 20000, laufDirekt = true }, { id = 11809, laufDirekt = true } } }"
        )
    )
    assert any("2 schon erledigt" in m for _, m in counts["logs"])

    # Evicted ID 1 (beyond ring size 8192) is no longer retained -> executes again
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ befehle = { { id = 1, laufDirekt = true } } }"))
    assert any("LAUFDIREKT: true" in m for _, m in counts["logs"])


def test_logik_idle_everytick_performs_zero_memory_reads(tmp_path, monkeypatch):
    mem: dict[int, int] = {TICK: 100, PAUSE: 0, BUILDING_COUNT: 500}
    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem)
    counts["reads"] = 0
    for _ in range(200):
        mod.everyTick()
    assert counts["reads"] == 0, f"idle everyTick must do 0 memory reads, got {counts['reads']}"


def test_logik_queue_coalescing_preserves_broken_off_retreat_sequence(tmp_path, monkeypatch):
    """Astra P0 #4: Python broken_off() sends wieKlick disengage followed by direct move.
    Lua queue coalescing must preserve both commands in order instead of erasing the disengage click."""
    mem: dict[int, int] = {TICK: 200, PAUSE: 0, 0x01A275DC: 2}
    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem)
    mod.handleCommand(lua.eval("{ laufDirekt = true }"))
    counts["logs"].clear()

    # Exact retreat sequence generated by ai/hands/hands.py broken_off():
    # 1) click-style move to disengage from melee (wieKlick = true)
    # 2) direct path follow-up move (no wieKlick)
    mod.handleCommand(
        lua.eval(
            "{ player = 2, angriff = { einheiten = {10, 11}, lauf = {180, 190}, wieKlick = true } }"
        )
    )
    mod.handleCommand(
        lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, lauf = {180, 190} } }")
    )
    assert not any("ersetzt" in m for _, m in counts["logs"]), (
        f"wieKlick disengage move must NOT be coalesced away: {counts['logs']}"
    )
    assert any("Schlange 2" in m for _, m in counts["logs"])

    # A subsequent duplicate direct move replaces ONLY the earlier direct move (queue stays length 2!)
    mod.handleCommand(
        lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, lauf = {175, 185} } }")
    )
    assert any("1 aeltere Befehle" in m for _, m in counts["logs"])
    assert any("Schlange 2" in m for _, m in counts["logs"])

    # Opus P1 #3: Repeated wieKlick retreats replace older orders (never piling up 13 entries!)
    counts["logs"].clear()
    for step in range(12):
        mod.handleCommand(
            lua.eval(
                f"{{ player = 2, angriff = {{ einheiten = {{10, 11}}, lauf = {{{170 - step}, 185}}, wieKlick = true }} }}"
            )
        )
    assert any(m.endswith("Schlange 1") for _, m in counts["logs"][-2:]), counts["logs"][-2:]

    # Opus P1 #3: A vorrang retreat after an attack drops the older attack so it cannot undo the retreat!
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, ziel = 55 } }"))
    mod.handleCommand(
        lua.eval(
            "{ player = 2, angriff = { einheiten = {10, 11}, lauf = {150, 150}, vorrang = true } }"
        )
    )
    assert any("Schlange 1 (VORRANG)" in m for _, m in counts["logs"])


def test_eye_lua_exposes_live_kill_matrix_and_pending_start_resources(tmp_path, monkeypatch):
    """Verify eye.lua sums OpenSHC finalKillMatrix[sp][victim] (0x01A270C4) for live troops_killed
    and exposes PlayerData.startResources wood/stone/bread/gold pending drip fields."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    kill_matrix = 0x01A270C4
    p1_base = PLAYERS + 1 * PLAYER_SIZE
    p2_base = PLAYERS + 2 * PLAYER_SIZE
    mem: dict[int, int] = {
        VIEW: MATCH,
        TICK: 3,
        # Seat 1 killed 12 of seat 2, 7 of seat 3, and 5 self-kills (must ignore self-kills)
        kill_matrix + (1 * 9 + 2) * 4: 12,
        kill_matrix + (1 * 9 + 3) * 4: 7,
        kill_matrix + (1 * 9 + 1) * 4: 5,
        # Seat 2 has 0 in matrix -> falls back to PlayerData.troopsKilled (+8756)
        p2_base + 8756: 4,
        # Seat 1 pending start resources still inside Keep at Tick 3
        p1_base + 1140: 99,  # RT_WOOD (2): 0x46C + 2*4
        p1_base + 1148: 50,  # RT_STONE (4): 0x46C + 4*4
        p1_base + 1172: 48,  # RT_BREAD (10): 0x46C + 10*4
        p1_base + 1176: 3,  # RT_CHEESE (11): 0x46C + 11*4 (must NOT be read as bread!)
        p1_base + 1192: 2900,  # RT_GOLD (15): 0x46C + 15*4
    }
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )
    mod.tick()
    snap = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    by_slot = {p["slot"]: p for p in snap["players"]}
    assert by_slot[1]["troops_killed"] == 19
    assert by_slot[2]["troops_killed"] == 4
    assert by_slot[1]["pending_start_wood"] == 99
    assert by_slot[1]["pending_start_stone"] == 50
    assert by_slot[1]["pending_start_bread"] == 48
    assert by_slot[1]["pending_start_gold"] == 2900


def test_eye_lua_resets_cost_max_on_seed_change_and_tick_rewind(tmp_path, monkeypatch):
    """P1-#7: eye.lua must reset per-match cost.max when match seed changes or tick rewinds,
    so a latency spike in an earlier match does not persist forever across subsequent matches."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {VIEW: MATCH, TICK: 10, SEED: 1001}
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    # Deterministic mock os.clock so each tick() measures a controlled latency in microseconds
    clock_state = {"now": 1.0, "step": 0.080}  # 80,000 us spike on first write
    call_parity = {"odd": False}

    def fake_clock():
        if call_parity["odd"]:
            clock_state["now"] += clock_state["step"]
        call_parity["odd"] = not call_parity["odd"]
        return clock_state["now"]

    fake_os = lua.eval(
        "function(clk) return { clock = clk, rename = os.rename, remove = os.remove } end"
    )(fake_clock)
    env = make_strict_env(lua, {"core": core, "os": fake_os})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    def read_cost():
        return json.loads((folder / "eye.json").read_text(encoding="utf-8"))["cost"]

    # Match 1 (seed 1001): tick 10 spikes at 80,000 us, tick 11 & 12 run at 200 us -> max stays 80,000
    mod.tick()
    clock_state["step"] = 0.0002
    mem[TICK] = 11
    mod.tick()
    assert 79999 <= read_cost()["max"] <= 80000
    mem[TICK] = 12
    mod.tick()
    assert 79999 <= read_cost()["max"] <= 80000

    # Match 2 (seed changes 1001 -> 2002): cost.max resets BEFORE serializing first tick of Match 2!
    clock_state["step"] = 0.0003
    mem[SEED] = 2002
    mem[TICK] = 13
    mod.tick()
    assert read_cost()["max"] == 0
    clock_state["step"] = 0.0001
    mem[TICK] = 14
    mod.tick()
    assert 299 <= read_cost()["max"] <= 300

    # Inject a 50,000 us spike on tick 15, verify tick 16 reports ~50,000
    clock_state["step"] = 0.050
    mem[TICK] = 15
    mod.tick()
    clock_state["step"] = 0.0002
    mem[TICK] = 16
    mod.tick()
    assert 49999 <= read_cost()["max"] <= 50000

    # Match 3 (same seed 2002, tick rewinds 16 -> 1): cost.max MUST reset cleanly!
    clock_state["step"] = 0.00025
    mem[TICK] = 1
    mod.tick()
    assert read_cost()["max"] == 0
    clock_state["step"] = 0.0001
    mem[TICK] = 2
    mod.tick()
    assert 249 <= read_cost()["max"] <= 250


def test_eye_lua_refreshes_snapshot_and_resets_cost_on_seed_only_change(tmp_path, monkeypatch):
    """Astra P2: A seed-only change at identical (tick, view, game_over) MUST immediately
    refresh eye.json (and map cache) and reset per-match cost stats instead of early-returning."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {VIEW: MATCH, TICK: 100, GAME_OVER: 0, SEED: 1111}
    for i, b in enumerate(b"Map Alpha\0"):
        mem[MAP_NAME + i] = b

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    clock_state = {"now": 1.0, "step": 0.080}
    call_parity = {"odd": False}

    def fake_clock():
        if call_parity["odd"]:
            clock_state["now"] += clock_state["step"]
        call_parity["odd"] = not call_parity["odd"]
        return clock_state["now"]

    fake_os = lua.eval(
        "function(clk) return { clock = clk, rename = os.rename, remove = os.remove } end"
    )(fake_clock)
    env = make_strict_env(lua, {"core": core, "os": fake_os})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    def read_snap():
        return json.loads((folder / "eye.json").read_text(encoding="utf-8"))

    # Match 1: spike 80,000 us on tick 100, then tick 101 persists cost.max ~ 80,000
    mod.tick()
    clock_state["step"] = 0.0002
    mem[TICK] = 101
    mod.tick()
    snap1 = read_snap()
    assert snap1["seed"] == 1111
    assert snap1["map"] == "Map Alpha"
    assert 79999 <= snap1["cost"]["max"] <= 80000
    assert snap1["cost"]["n"] == 1

    # Seed-only change at IDENTICAL (tick=101, view=MATCH, game_over=0)
    for i, b in enumerate(b"Map Beta\0\0"):
        mem[MAP_NAME + i] = b
    mem[SEED] = 2222
    clock_state["step"] = 0.0003
    mod.tick()

    snap2 = read_snap()
    assert snap2["tick"] == 101
    assert snap2["view"] == MATCH
    assert snap2["game_over"] == 0
    assert snap2["seed"] == 2222
    assert snap2["map"] == "Map Beta"
    assert snap2["cost"] == {"n": 0, "last": 0, "max": 0, "sum": 0, "read": 0}

    # Next tick records only Match 2's 300 us write, not Match 1's 80,000 us spike
    mem[TICK] = 102
    clock_state["step"] = 0.0001
    mod.tick()
    snap3 = read_snap()
    assert snap3["seed"] == 2222
    assert 299 <= snap3["cost"]["max"] <= 300
    assert snap3["cost"]["n"] == 1


def test_logik_atomic_dump_write_handles_io_open_failure_without_nil_deref(tmp_path, monkeypatch):
    """Astra Live Smoking Gun: failed io.open during lagebild MUST NOT dereference nil,
    MUST log the OS error cleanly at WARNING, MUST NOT emit a false LAGEBILD success line,
    and successful dumps MUST write atomically leaving zero leftover .tmp files."""
    mem: dict[int, int] = {
        TICK: 88,
        SLOT_ICH: 1,
        UNITS_STATE: 2,
        BUILDING_COUNT: 2,
        0x02350304: 1,
    }
    populate_row_table(mem)
    u = UNITS + 1 * 1168
    mem[u + 0x8C] = 2
    mem[u + 0x8E] = 22
    mem[u + 0x96] = 1
    mem[u + 0xB6] = 200 * 8
    mem[u + 0xB8] = 200 * 8

    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem)

    # 1. Simulate Windows EACCES (nil, "Permission denied", 13) on lagebild.txt(.tmp)
    lua.execute(
        """
        _orig_io_open = io.open
        _fail_lagebild = true
        io.open = function(path, mode)
          if _fail_lagebild and type(path) == "string" and path:find("lagebild.txt", 1, true) then
            return nil, "Permission denied", 13
          end
          return _orig_io_open(path, mode)
        end
        """
    )
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))

    warn_msgs = [msg for lvl, msg in counts["logs"] if lvl == 2]
    info_msgs = [msg for lvl, msg in counts["logs"] if lvl == 1]
    assert any("Permission denied" in msg for msg in warn_msgs), (
        f"expected OS error in WARNING logs, got: {counts['logs']}"
    )
    assert not any("attempt to index" in msg or "nil value" in msg for _, msg in counts["logs"]), (
        f"nil dereference must never happen: {counts['logs']}"
    )
    assert not any("LAGEBILD" in msg for msg in info_msgs + warn_msgs), (
        f"failed lagebild must not emit LAGEBILD answer keyword: {counts['logs']}"
    )

    # 2. Restore io.open -> atomic dump succeeds and leaves zero leftover .tmp files
    lua.execute("_fail_lagebild = false; io.open = _orig_io_open")
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    assert any("LAGEBILD Tick 88:" in msg for lvl, msg in counts["logs"] if lvl == 1)
    assert (folder / "abzug" / "lagebild.txt").is_file()
    assert (folder / "abzug" / "gebaeude.txt").is_file()
    assert (folder / "abzug" / "feuer.txt").is_file()
    assert not list((folder / "abzug").glob("*.tmp"))

    # 3. Simulated persistent os.rename failure cleans up .tmp and logs exact OS error
    lua.execute(
        """
        _orig_os_rename = os.rename
        os.rename = function(src, dst)
          if type(dst) == "string" and dst:find("lagebild.txt", 1, true) then
            return nil, "Sharing violation", 32
          end
          return _orig_os_rename(src, dst)
        end
        """
    )
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("os.rename = _orig_os_rename")
    warn_msgs2 = [msg for lvl, msg in counts["logs"] if lvl == 2]
    assert any("Sharing violation" in msg for msg in warn_msgs2), counts["logs"]
    assert not any("LAGEBILD" in msg for _, msg in counts["logs"]), counts["logs"]
    assert not (folder / "abzug" / "lagebild.txt.tmp").exists()


def test_logik_b1_abzug_pfad_separates_dump_folder_from_borrowed_platz_fest(tmp_path, monkeypatch):
    """Wave 4 B1: When `platzFest` borrows `SLOT_ICH = 2..5` (e.g. protocol-1.1.10 hooked
    0x489387 so absenderAktiv() is false), dump commands with `cmd.player == nil` MUST still
    write into `ucp/villagestudio/abzug/` (using `platzFest.alt = 1`), NEVER nonexistent
    `abzug_sp2..5/`, while explicit `cmd.player = 2` (SHC_SPIELER=2) preserves `abzug_sp2/`."""
    mem: dict[int, int] = {
        TICK: 120,
        VIEW: MATCH,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 2,
        BUILDING_COUNT: 2,
        0x02350304: 1,
        LS_TREES + 16: 0,
    }
    populate_row_table(mem)
    u = UNITS + 1 * 1168
    mem[u + 0x8C] = 2
    mem[u + 0x8E] = 22
    mem[u + 0x96] = 2
    mem[u + 0xB6] = 200 * 8
    mem[u + 0xB8] = 200 * 8

    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem)
    # Intentionally do NOT create abzug_sp2..abzug_sp8!
    assert not (folder / "abzug_sp2").exists()
    assert not (folder / "abzug_sp3").exists()

    # Trigger `platzFest` for player 2 (absenderAktiv() is false -> SLOT_ICH held at 2, alt=1)
    mod.handleCommand(lua.eval("{ id = 10, player = 2, werbe = { typ = 70, gebaeude = 0 } }"))
    assert mem[SLOT_ICH] == 2

    # Issue all dump commands with cmd.player == nil (even with cmd.fuer = 2 perspective!)
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ id = 11, lagebild = true, fuer = 2, von = {200, 200} }"))
    mod.handleCommand(lua.eval("{ id = 12, wegkarte = { x0 = 0, y0 = 0, x1 = 3, y1 = 3 } }"))
    mod.handleCommand(lua.eval("{ id = 13, rohstoffkarte = { x0 = 0, y0 = 0, x1 = 3, y1 = 3 } }"))
    mod.handleCommand(
        lua.eval(
            "{ id = 14, platzkarte = { spieler = 2, mapper = 10, groesse = 3, x0 = 0, y0 = 0, x1 = 3, y1 = 3 } }"
        )
    )
    mod.handleCommand(lua.eval("{ id = 15, gruenland = { x0 = 0, y0 = 0, x1 = 3, y1 = 3 } }"))

    # All dumps succeeded into `abzug/` with zero errors even though `SLOT_ICH == 2`!
    warn_msgs = [msg for lvl, msg in counts["logs"] if lvl == 2]
    assert warn_msgs == [], f"unexpected warnings during borrowed-slot dumps: {warn_msgs}"
    for fname in (
        "lagebild.txt",
        "gebaeude.txt",
        "feuer.txt",
        "wegkarte.txt",
        "rohstoffe.txt",
        "baeume.txt",
        "platzkarte.txt",
        "gruenland.txt",
    ):
        assert (folder / "abzug" / fname).is_file(), f"missing dump in abzug/: {fname}"
    assert not (folder / "abzug_sp2").exists()
    # Verify `fuer = 2` observation perspective was preserved (unit 1 owned by seat 2 -> own ammo >= 0, reach = -1)
    u_row = (folder / "abzug" / "lagebild.txt").read_text(encoding="utf-8").splitlines()[2].split()
    assert int(u_row[1]) == 2 and int(u_row[22]) == -1 and int(u_row[25]) == 0

    # Multi-process SHC_SPIELER=2 explicit cmd.player=2 STILL writes to abzug_sp2/
    (folder / "abzug_sp2").mkdir(parents=True, exist_ok=True)
    mod.handleCommand(
        lua.eval("{ id = 16, player = 2, wegkarte = { x0 = 0, y0 = 0, x1 = 2, y1 = 2 } }")
    )
    assert (folder / "abzug_sp2" / "wegkarte.txt").is_file()


def test_logik_b2_deferred_aufgeschoben_quittung_and_match_exit_cancellation(tmp_path, monkeypatch):
    """Wave 4 B2:
    1. Deferred `aufgeschoben` commands withhold `QUITTUNG <cmd.id>` and `erledigt[c.id]`
       until ALL deferred commands in that packet have actually executed!
    2. Multi-player deferred packets span multiple ticks and emit `QUITTUNG` only after
       the LAST deferred command runs.
    3. On match exit (`VIEW != 14` / `menuTick` / `eigenesGefecht` / tick rewind), remaining
       stale deferred commands are cancelled cleanly (WARNING logged, never executed, SLOT_ICH
       restored) AND pending `QUITTUNG <id>` is emitted so Python callers never hang!"""
    mem: dict[int, int] = {
        TICK: 300,
        VIEW: MATCH,
        PAUSE: 0,
        SLOT_ICH: 1,
    }
    dispatched: list[tuple[int, int]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                dispatched.append((mem.get(SLOT_ICH, -1), nr))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Single deferred command: player 2 acquires platzFest, then player 3 baue is deferred
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ id = 100, player = 2, werbe = { typ = 70, gebaeude = 0 } }"))
    assert any(m == "QUITTUNG 100" for _, m in counts["logs"])
    assert mem[SLOT_ICH] == 2

    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 200, befehle = { { id = 201, player = 3, baue = { mapper = 10, x = 200, y = 200, groesse = 3, drehung = 0 } } } }"
        )
    )
    info_now = [m for _, m in counts["logs"]]
    assert any("aufgeschoben" in m for m in info_now)
    assert not any("QUITTUNG 200" in m for m in info_now), (
        f"QUITTUNG must NOT fire before deferred BAUE runs: {info_now}"
    )
    assert not any("BAUE Tick" in m for m in info_now)

    # Next tick: platzFest (sp=2) clears, deferred BAUE (sp=3) executes FIRST, then QUITTUNG 200!
    mem[TICK] = 301
    mod.everyTick()
    after_t1 = [m for _, m in counts["logs"]]
    baue_idx = next((i for i, m in enumerate(after_t1) if m.startswith("BAUE Tick")), None)
    q200_idx = next((i for i, m in enumerate(after_t1) if m == "QUITTUNG 200"), None)
    assert baue_idx is not None and q200_idx is not None and baue_idx < q200_idx, after_t1
    assert (3, 28) in dispatched  # command 28 = baue executed under SLOT_ICH=3

    # Re-sending already-executed c.id=201 is now deduplicated properly
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 202, befehle = { { id = 201, player = 3, werbe = { typ = 70, gebaeude = 0 } } } }"
        )
    )
    assert any("1 schon erledigt" in m for _, m in counts["logs"])
    assert any(m == "QUITTUNG 202" for _, m in counts["logs"])

    # 2. Multi-player deferred packet (player 4 + player 5 while platzFest holds player 3):
    #    QUITTUNG 300 must wait until BOTH player 4 (tick 302) AND player 5 (tick 303) run!
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 300, befehle = { "
            "{ id = 301, player = 4, werbe = { typ = 70, gebaeude = 0 } }, "
            "{ id = 302, player = 5, werbe = { typ = 71, gebaeude = 0 } } } }"
        )
    )
    assert not any("QUITTUNG 300" in m for _, m in counts["logs"])

    mem[TICK] = 302
    mod.everyTick()
    assert any("WERBE Tick 302: Typ 70" in m for _, m in counts["logs"])
    assert not any("QUITTUNG 300" in m for _, m in counts["logs"]), (
        "QUITTUNG 300 must wait until second deferred command (player 5) executes!"
    )

    mem[TICK] = 303
    mod.everyTick()
    msgs_303 = [m for _, m in counts["logs"]]
    w71_idx = next((i for i, m in enumerate(msgs_303) if "WERBE Tick 303: Typ 71" in m), None)
    q300_idx = next((i for i, m in enumerate(msgs_303) if m == "QUITTUNG 300"), None)
    assert w71_idx is not None and q300_idx is not None and w71_idx < q300_idx, msgs_303

    # 3. Match exit (screen != 14 / HAUPTMENUE=41): cancels stale deferred command & emits QUITTUNG!
    dispatched.clear()
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 400, befehle = { { id = 401, player = 2, werbe = { typ = 72, gebaeude = 0 } } } }"
        )
    )
    assert not any("QUITTUNG 400" in m for _, m in counts["logs"])
    mem[VIEW] = 41  # HAUPTMENUE
    mod.menuTick()
    assert dispatched == [], "cancelled deferred command must NEVER execute after leaving match"
    assert mem[SLOT_ICH] == 1, "SLOT_ICH must be restored to platzFest.alt on cancellation"
    assert any(lvl == 2 and "AUFGESCHOBEN verworfen" in m for lvl, m in counts["logs"])
    assert any(m == "QUITTUNG 400" for _, m in counts["logs"])

    # 4. Tick rewind also cancels stale deferred commands & emits pending QUITTUNG!
    mem[VIEW] = MATCH
    mem[TICK] = 500
    mod.handleCommand(lua.eval("{ id = 500, player = 2, werbe = { typ = 70, gebaeude = 0 } }"))
    counts["logs"].clear()
    dispatched.clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 501, befehle = { { id = 502, player = 3, werbe = { typ = 73, gebaeude = 0 } } } }"
        )
    )
    mem[TICK] = 2  # new match tick rewind
    mod.everyTick()
    assert dispatched == []
    assert mem[SLOT_ICH] == 1
    assert any(lvl == 2 and "AUFGESCHOBEN verworfen" in m for lvl, m in counts["logs"])
    assert any(m == "QUITTUNG 501" for _, m in counts["logs"])


def test_logik_b2_absender_aktiv_validates_target_address_and_reload(tmp_path, monkeypatch):
    """Wave 4 B2: `absenderAktiv()` verifies our trampoline address when `ABSENDER_ZUSTAND.code`
    is set (rejecting foreign 0xE8 CALL hooks) while still supporting pre-installed reload."""
    stelle = 0x00489387
    code_addr = 0x30000000
    sicher_addr = 0x20000000
    original = [0x8B, 0x04, 0x95, 0x10, 0x8E, 0xB3, 0x00, 0xFF, 0xD0]

    folder = tmp_path / "ucp" / "villagestudio"
    (folder / "abzug").mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)

    def _run_logik_with_bytes(init_bytes: list[int], extra_mem: dict[int, int] | None = None):
        byte_mem = {stelle + i: b for i, b in enumerate(init_bytes)}
        if extra_mem:
            byte_mem.update(extra_mem)
        logs: list[tuple[int, str]] = []
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)

        def read_byte(a):
            return byte_mem.get(a, 0)

        def read_int(a):
            return (
                byte_mem.get(a, 0)
                | (byte_mem.get(a + 1, 0) << 8)
                | (byte_mem.get(a + 2, 0) << 16)
                | (byte_mem.get(a + 3, 0) << 24)
            )

        def write_code(a, tbl):
            for idx in range(1, len(tbl) + 1):
                byte_mem[a + idx - 1] = tbl[idx]

        def allocate_code(tbl):
            for idx in range(1, len(tbl) + 1):
                byte_mem[code_addr + idx - 1] = tbl[idx]
            return code_addr

        core = lua.eval("{}")
        core.readByte = read_byte
        core.readInteger = read_int
        core.readSmallInteger = read_byte
        core.writeInteger = lambda a, v: None
        core.writeSmallInteger = lambda a, v: None
        core.writeByte = lambda a, v: byte_mem.__setitem__(a, v & 0xFF)
        core.writeCode = write_code
        core.allocateCode = allocate_code
        core.allocate = lambda n: sicher_addr
        core.exposeCode = lambda a, argc, cc: lambda *args: 0

        env = make_strict_env(
            lua,
            {
                "core": core,
                "INFO": 1,
                "WARNING": 2,
                "log": lambda lvl, msg: logs.append((lvl, msg)),
            },
        )
        src = LOGIK_LUA_REPO.read_text(encoding="utf-8")
        mod = lua.eval("function(s, e) return assert(load(s, 'logik.lua', 't', e))({}) end")(
            src, env
        )
        return lua, mod, byte_mem, logs

    # 1. Clean original bytes -> absenderEinbauen installs CALL to code_addr + 4 NOPs
    lua, mod, byte_mem, logs = _run_logik_with_bytes(original)
    assert any("ABSENDER beim Laden: eingebaut" in m for _, m in logs), logs
    logs.clear()
    mod.handleCommand(lua.eval("{ absender = 'status' }"))
    assert any("ABSENDER status: ok - eingebaut" in m for _, m in logs), logs
    installed_stub = {addr: val for addr, val in byte_mem.items() if addr >= code_addr}

    # 2. Foreign mod overwrites 0x00489387 with a CALL (0xE8) to a DIFFERENT address -> NOT aktiv!
    foreign_rel = (0x31111111 - (stelle + 5)) & 0xFFFFFFFF
    byte_mem[stelle] = 0xE8
    for shift_i in range(4):
        byte_mem[stelle + 1 + shift_i] = (foreign_rel >> (8 * shift_i)) & 0xFF
    logs.clear()
    mod.handleCommand(lua.eval("{ absender = 'status' }"))
    assert any("ABSENDER status: ok - nicht eingebaut" in m for _, m in logs), logs

    # 3. Lua reload with our patch (0xE8 + rel32 + 4 NOPs) AND our real stub prefix at code_addr -> recognized
    own_rel = (code_addr - (stelle + 5)) & 0xFFFFFFFF
    preinstalled = [
        0xE8,
        own_rel & 0xFF,
        (own_rel >> 8) & 0xFF,
        (own_rel >> 16) & 0xFF,
        (own_rel >> 24) & 0xFF,
        0x90,
        0x90,
        0x90,
        0x90,
    ]
    _, _, _, logs_reload = _run_logik_with_bytes(preinstalled, extra_mem=installed_stub)
    assert any("ABSENDER beim Laden: schon eingebaut" in m for _, m in logs_reload), logs_reload

    # 4. Pre-existing foreign 0xE8 WITHOUT our 4 trailing NOPs -> NOT treated as our patch!
    foreign_no_nops = [0xE8, 0x11, 0x22, 0x33, 0x44, 0x89, 0xEC, 0x5D, 0xC3]
    _, _, _, logs_foreign = _run_logik_with_bytes(foreign_no_nops)
    assert any("unerwartetes Byte" in m for _, m in logs_foreign), logs_foreign

    # 5. Wave 6 Astra P1: Pre-existing hijacked 0xE8 + rel32 + 4 NOPs whose target does NOT contain
    #    our ABSENDER stub prefix -> MUST be rejected (NOT treated as schon eingebaut)!
    hijacked_stub = {code_addr + i: 0xCC for i in range(40)}
    _, _, _, logs_hijacked = _run_logik_with_bytes(preinstalled, extra_mem=hijacked_stub)
    assert not any("schon eingebaut" in m for _, m in logs_hijacked), logs_hijacked
    assert any("unerwartetes Byte" in m for _, m in logs_hijacked), logs_hijacked


def test_logik_b4_atomic_swap_preserves_valid_destination_on_failed_rename(tmp_path, monkeypatch):
    """Wave 4 B4: `schreibeDateiAtomar` uses a `.bak` swap and NEVER deletes a valid destination
    file if replacement fails (both when moving `pfad -> .bak` fails AND when `tmp -> pfad`
    fails after moving `pfad -> .bak`, restoring `.bak -> pfad` cleanly)."""
    mem: dict[int, int] = {
        TICK: 90,
        VIEW: MATCH,
        SLOT_ICH: 1,
        UNITS_STATE: 1,
        BUILDING_COUNT: 1,
        0x02350304: 1,
    }
    populate_row_table(mem)
    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem)

    # First write succeeds -> valid baseline `lagebild.txt`
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    dst = folder / "abzug" / "lagebild.txt"
    original_content = dst.read_text(encoding="utf-8")
    assert original_content.startswith("tick 90\n")

    # Failure mode 1: destination cannot be swapped (`pfad -> .bak` also fails) -> original intact!
    mem[TICK] = 91
    lua.execute(
        """
        _orig_rename = os.rename
        os.rename = function(src, target)
          if type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Sharing violation", 32
          end
          return _orig_rename(src, target)
        end
        """
    )
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("os.rename = _orig_rename")
    assert dst.is_file(), "valid destination must NEVER be deleted on failed swap"
    assert dst.read_text(encoding="utf-8") == original_content
    assert not (folder / "abzug" / "lagebild.txt.tmp").exists()
    assert not (folder / "abzug" / "lagebild.txt.bak").exists()

    # Failure mode 2: `pfad -> .bak` SUCCEEDS, then `.tmp -> pfad` FAILS -> MUST restore `.bak -> pfad`!
    mem[TICK] = 92
    lua.execute(
        """
        _orig_rename = os.rename
        os.rename = function(src, target)
          if type(src) == "string" and src:sub(-4) == ".tmp" and target:find("lagebild.txt", 1, true) then
            return nil, "Locked tmp", 32
          end
          return _orig_rename(src, target)
        end
        """
    )
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("os.rename = _orig_rename")
    assert dst.is_file(), "valid destination must be restored from .bak when tmp->dst fails"
    assert dst.read_text(encoding="utf-8") == original_content
    assert not (folder / "abzug" / "lagebild.txt.tmp").exists()
    assert not (folder / "abzug" / "lagebild.txt.bak").exists()
    assert any(lvl == 2 and "Locked tmp" in m for lvl, m in counts["logs"])

    # Subsequent healthy write overwrites cleanly via `.bak` swap leaving zero leftover files
    mem[TICK] = 93
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    assert dst.read_text(encoding="utf-8").startswith("tick 93\n")
    assert not (folder / "abzug" / "lagebild.txt.tmp").exists()
    assert not (folder / "abzug" / "lagebild.txt.bak").exists()


# ---------------------------------------------------------------------------
# 5. Wave 5: Engineer siege tent (a.zelt, art=15), siege engine manning
#    (a.besetzen, art=16), and extended own-only SNAP fields (strikes_at, who)
# ---------------------------------------------------------------------------


def test_logik_angriff_zelt_construct_siege_validates_own_building_and_dispatches_art15(
    tmp_path, monkeypatch
):
    """Wave 5: `a.zelt` validates own active building in 1..MAX_BUILDING_ID, queues command 16 +
    command 36 (`GCT_DISBAND_AND_ATTACK_UNITS`) with `(gruppe, 15, building_id, building_uid, 0)`,
    and rejects foreign/inactive/destroyed/out-of-bounds buildings while restoring selection."""
    param_base = 0x0191D768 + 0x7A850
    mem: dict[int, int] = {
        TICK: 400,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
        UNITS_STATE + 0x20: 1,  # human selection active -> must be restored!
        AUSWAHL_BITS: 0x00000004,  # unit 2 selected by human
    }
    # Engineers 10 & 11 owned by seat 2, alive
    for nr in (10, 11):
        u = UNITS + nr * UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x96] = 2
        mem[u + 672] = 0

    # Building 50: own active siege tent (BLS_INITIAL=1, owner=2, uid=7777)
    b50 = GEBAEUDE + 50 * BUILDING_SIZE
    mem[b50 + 0xE4] = 1
    mem[b50 + 0xEA] = 2
    mem[b50 + 0xEC] = 7777
    # Building 51: foreign active building (owner=3)
    b51 = GEBAEUDE + 51 * BUILDING_SIZE
    mem[b51 + 0xE4] = 2
    mem[b51 + 0xEA] = 3
    mem[b51 + 0xEC] = 7778
    # Building 52: inactive slot (state=0, owner=2)
    b52 = GEBAEUDE + 52 * BUILDING_SIZE
    mem[b52 + 0xE4] = 0
    mem[b52 + 0xEA] = 2
    # Building 53: destroyed/removing building (BLS_REMOVE=3, owner=2)
    b53 = GEBAEUDE + 53 * BUILDING_SIZE
    mem[b53 + 0xE4] = 3
    mem[b53 + 0xEA] = 2

    queued: list[tuple[int, list[int]]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                params = [mem.get(param_base + i * 4, 0) for i in range(5)]
                queued.append((nr, params))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Queue two zelt orders for same units -> angriffArt("zelt") coalesces older one
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, zelt = 51 } }"))
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, zelt = 50 } }"))
    assert any("1 aeltere Befehle fuer dieselben Einheiten ersetzt" in m for _, m in counts["logs"])

    # Execute queued valid order -> command 16 (select tribe 1249) + command 36 (art=15, 50, 7777, 0)
    mod.everyTick()
    assert queued == [
        (16, [1249, 0, 0, 0, 0]),
        (36, [1249, 15, 50, 7777, 0]),
    ]
    assert mem[AUSWAHL_BITS] == 0x00000004, "human selection must be restored after dispatch"

    # Simulate game applying command 16 (tribe assignment -> +728 = 1249) so angriffWarten clears
    for nr in (10, 11):
        mem[UNITS + nr * UNIT_SIZE + 728] = 1249

    # 2. Invalid targets: foreign, inactive, destroyed, and out-of-bounds/non-integer
    for bad_id in (51, 52, 53, 0, -5, 2000, 1.5):
        queued.clear()
        counts["logs"].clear()
        mem[TICK] += 1
        mod.handleCommand(
            lua.eval(f"{{ player = 2, angriff = {{ einheiten = {{10, 11}}, zelt = {bad_id} }} }}")
        )
        mod.everyTick()
        assert queued == [], f"invalid zelt={bad_id} must NOT queue any game command"
        assert any("ANGRIFF abgelehnt: Zelt-Gebaeude" in m for _, m in counts["logs"]), (
            f"expected refusal log for zelt={bad_id}, got {counts['logs']}"
        )
        assert mem[AUSWAHL_BITS] == 0x00000004, (
            f"human selection must be restored after rejecting zelt={bad_id}"
        )


def test_logik_angriff_besetzen_man_siege_validates_own_living_unit_and_dispatches_art16(
    tmp_path, monkeypatch
):
    """Wave 5: `a.besetzen` validates own active living unit in 1..MAX_UNIT_ID, queues command 16 +
    command 36 (`GCT_DISBAND_AND_ATTACK_UNITS`) with `(gruppe, 16, unit_id, unit_uid, 0)`, and
    rejects foreign/dying/inactive/out-of-bounds units while restoring selection."""
    param_base = 0x0191D768 + 0x7A850
    mem: dict[int, int] = {
        TICK: 500,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
        UNITS_STATE + 0x20: 1,
        AUSWAHL_BITS: 0x00000008,  # unit 3 selected by human
    }
    for nr in (10, 11):
        u = UNITS + nr * UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x96] = 2
        mem[u + 672] = 0

    # Unit 80: own active living catapult (owner=2, uid=8888)
    u80 = UNITS + 80 * UNIT_SIZE
    mem[u80 + 0x8C] = 2
    mem[u80 + 0x96] = 2
    mem[u80 + 672] = 0
    mem[u80 + 0x98] = 8888
    # Unit 81: foreign active living catapult (owner=3)
    u81 = UNITS + 81 * UNIT_SIZE
    mem[u81 + 0x8C] = 2
    mem[u81 + 0x96] = 3
    mem[u81 + 672] = 0
    mem[u81 + 0x98] = 8889
    # Unit 82: own dying catapult (dying=1)
    u82 = UNITS + 82 * UNIT_SIZE
    mem[u82 + 0x8C] = 2
    mem[u82 + 0x96] = 2
    mem[u82 + 672] = 1
    mem[u82 + 0x98] = 8890
    # Unit 83: inactive unit slot (+0x8C=0)
    u83 = UNITS + 83 * UNIT_SIZE
    mem[u83 + 0x8C] = 0
    mem[u83 + 0x96] = 2
    mem[u83 + 672] = 0

    queued: list[tuple[int, list[int]]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                params = [mem.get(param_base + i * 4, 0) for i in range(5)]
                queued.append((nr, params))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Queue two besetzen orders -> angriffArt("besetzen") coalesces older one
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, besetzen = 81 } }"))
    mod.handleCommand(lua.eval("{ player = 2, angriff = { einheiten = {10, 11}, besetzen = 80 } }"))
    assert any("1 aeltere Befehle fuer dieselben Einheiten ersetzt" in m for _, m in counts["logs"])

    mod.everyTick()
    assert queued == [
        (16, [1249, 0, 0, 0, 0]),
        (36, [1249, 16, 80, 8888, 0]),
    ]
    assert mem[AUSWAHL_BITS] == 0x00000008, "human selection must be restored after dispatch"

    # Simulate game applying command 16 (tribe assignment -> +728 = 1249) so angriffWarten clears
    for nr in (10, 11):
        mem[UNITS + nr * UNIT_SIZE + 728] = 1249

    # 2. Invalid targets: foreign, dying, inactive, out-of-bounds/non-integer
    for bad_id in (81, 82, 83, 0, -1, 2500, 3.25):
        queued.clear()
        counts["logs"].clear()
        mem[TICK] += 1
        mod.handleCommand(
            lua.eval(
                f"{{ player = 2, angriff = {{ einheiten = {{10, 11}}, besetzen = {bad_id} }} }}"
            )
        )
        mod.everyTick()
        assert queued == [], f"invalid besetzen={bad_id} must NOT queue any game command"
        assert any("ANGRIFF abgelehnt: Besetzen-Einheit" in m for _, m in counts["logs"]), (
            f"expected refusal log for besetzen={bad_id}, got {counts['logs']}"
        )
        assert mem[AUSWAHL_BITS] == 0x00000008, (
            f"human selection must be restored after rejecting besetzen={bad_id}"
        )


def test_logik_snap_emits_strikes_at_and_who_own_only_and_masks_foreign(tmp_path, monkeypatch):
    """Wave 5: `cmd.snap` appends own-only `strikes_at` (+830) and `who` (+0x8C), strictly masking
    both to `-1` for ANY `owner ~= ich` (including allies!), omitting inactive units, and remaining
    100% backwards-compatible with 13-, 14-, and 15-field `parse_unit_snap` parsing."""
    from ai.hands import hands

    mem: dict[int, int] = {
        TICK: 600,
        SLOT_ICH: 2,
        UNITS_STATE: 50,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 1,  # ally of seat 2!
        TEAMS + 4 * 4: 2,  # enemy of seat 2!
    }

    def put(uid, owner, utype, *, who=2, dying=0, state=106, x=150, y=150, strikes_at=0):
        u = UNITS + uid * UNIT_SIZE
        mem[u + 0x8C] = who
        mem[u + 0x96] = owner
        mem[u + 0x8E] = utype
        mem[u + 672] = dying
        mem[u + 704] = state
        mem[u + 0xC4] = x
        mem[u + 0xC6] = y
        mem[u + 0xC8] = 190
        mem[u + 0xCA] = 195
        mem[u + 246] = 1
        mem[u + 924] = 4
        mem[u + 728] = 12
        mem[u + 968] = 12000
        mem[u + 830] = strikes_at

    put(10, owner=2, utype=73, who=2, strikes_at=113)
    put(20, owner=3, utype=75, who=2, strikes_at=222)  # ally -> MUST still mask to -1!
    put(30, owner=4, utype=75, who=2, strikes_at=333)  # enemy -> MUST mask to -1!
    put(40, owner=2, utype=73, who=0, strikes_at=113)  # inactive -> MUST be omitted!

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem)
    mod.handleCommand(lua.eval("{ player = 2, snap = {10, 20, 30, 40} }"))

    snap_lines = [msg for _, msg in counts["logs"] if msg.startswith("SNAP ")]
    assert len(snap_lines) == 1
    records = [item.split(",") for item in snap_lines[0][5:].split(";")]
    assert len(records) == 3
    assert all(len(rec) == 15 for rec in records)

    # Default parse_unit_snap keeps exact 13-key backwards-compatibility
    compat = hands.parse_unit_snap(snap_lines)
    assert set(compat.keys()) == {10, 20, 30}
    assert set(compat[10].keys()) == set(hands.SNAP_FIELDS)

    # Extended parse_unit_snap exposes strikes_at & who (own-only, -1 for ally & enemy)
    ext = hands.parse_unit_snap(snap_lines, extended=True)
    assert ext[10]["strikes_at"] == 113 and ext[10]["who"] == 2
    assert ext[20]["strikes_at"] == -1 and ext[20]["who"] == -1
    assert ext[30]["strikes_at"] == -1 and ext[30]["who"] == -1
    assert 40 not in ext

    # Backwards-compat with legacy 13-field and 14-field SNAP lines
    legacy13 = ["SNAP 10,2,73,0,2,120,130,210,220,1,4,15,12000"]
    assert set(hands.parse_unit_snap(legacy13).keys()) == {10}
    assert "strikes_at" not in hands.parse_unit_snap(legacy13, extended=True)[10]
    line14 = ["SNAP 10,2,73,0,2,120,130,210,220,1,4,15,12000,77"]
    assert hands.parse_unit_snap(line14, extended=True)[10]["strikes_at"] == 77
    assert "who" not in hands.parse_unit_snap(line14, extended=True)[10]


# ---------------------------------------------------------------------------
# 6. Wave 6: SNAP underground tunneler hiding, .bak preservation on failed
#    rollback, and Tower Ballista walkable roof-center default
# ---------------------------------------------------------------------------


def test_logik_wave6_snap_hides_foreign_underground_tunnelers_only(tmp_path, monkeypatch):
    """Wave 6 Astra P1 Fairness: `cmd.snap` hides non-allied underground tunnelers (UT_TUNNELER=5,
    states {3, 4, 9}) including FFA (team=0), while keeping own, allied, and surface enemy tunnelers visible."""
    from ai.hands import hands

    mem: dict[int, int] = {
        TICK: 650,
        SLOT_ICH: 2,
        UNITS_STATE: 60,
        TEAMS + 2 * 4: 1,  # requester: team 1
        TEAMS + 3 * 4: 1,  # ally: team 1
        TEAMS + 4 * 4: 2,  # enemy: team 2
        TEAMS + 5 * 4: 0,  # FFA opponent: team 0
    }

    def put_tunneler(uid: int, owner: int, state: int) -> None:
        u = UNITS + uid * UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x96] = owner
        mem[u + 0x8E] = 5  # UT_TUNNELER
        mem[u + 672] = 0
        mem[u + 704] = state
        mem[u + 0xC4] = 160
        mem[u + 0xC6] = 160
        mem[u + 968] = 10000

    # Enemy underground states 3, 4, 9 -> MUST BE HIDDEN!
    put_tunneler(10, owner=4, state=3)
    put_tunneler(11, owner=4, state=4)
    put_tunneler(12, owner=4, state=9)
    # FFA (team 0) underground tunneler -> MUST BE HIDDEN!
    put_tunneler(13, owner=5, state=3)
    # Enemy surface tunnelers (states 1, 101, 106) -> VISIBLE!
    put_tunneler(14, owner=4, state=1)
    put_tunneler(15, owner=4, state=101)
    put_tunneler(16, owner=4, state=106)
    # Allied underground tunnelers (states 3, 4, 9) -> VISIBLE!
    put_tunneler(17, owner=3, state=3)
    put_tunneler(18, owner=3, state=4)
    put_tunneler(19, owner=3, state=9)
    # Own underground tunneler (state 3) -> VISIBLE!
    put_tunneler(20, owner=2, state=3)

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem)
    ids_lua = "{" + ",".join(str(i) for i in range(10, 21)) + "}"
    mod.handleCommand(lua.eval(f"{{ player = 2, snap = {ids_lua} }}"))

    snap_lines = [msg for _, msg in counts["logs"] if msg.startswith("SNAP ")]
    assert len(snap_lines) == 1
    parsed = hands.parse_unit_snap(snap_lines, extended=True)
    for hidden_id in (10, 11, 12, 13):
        assert hidden_id not in parsed, f"underground foreign tunneler {hidden_id} leaked in SNAP"
    for visible_id in (14, 15, 16, 17, 18, 19, 20):
        assert visible_id in parsed, f"expected tunneler {visible_id} to be visible in SNAP"

    # Also verify FFA requester (myTeam == 0) hides team-0 opponent underground tunnelers!
    mem[TEAMS + 2 * 4] = 0
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ player = 2, snap = {13, 20} }"))
    snap_ffa = [msg for _, msg in counts["logs"] if msg.startswith("SNAP ")]
    parsed_ffa = hands.parse_unit_snap(snap_ffa, extended=True)
    assert 13 not in parsed_ffa and 20 in parsed_ffa


def test_logik_wave6_atomic_swap_preserves_bak_on_failed_rollback(tmp_path, monkeypatch):
    """Wave 6 Astra P1: If `pfad -> .bak` succeeds, `.tmp -> pfad` fails, AND rollback `.bak -> pfad`
    fails, subsequent retries MUST NEVER delete `.bak` via `os.remove(bak)`! `.bak` survives on disk
    with the original content if all retries fail, and is removed ONLY after `.tmp -> pfad` succeeds."""
    mem: dict[int, int] = {
        TICK: 100,
        VIEW: MATCH,
        SLOT_ICH: 1,
        UNITS_STATE: 1,
        BUILDING_COUNT: 1,
        0x02350304: 1,
    }
    populate_row_table(mem)
    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem)

    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    dst = folder / "abzug" / "lagebild.txt"
    bak = folder / "abzug" / "lagebild.txt.bak"
    original_content = dst.read_text(encoding="utf-8")
    assert original_content.startswith("tick 100\n")

    # 1. Persistent failure of BOTH `.tmp -> pfad` AND rollback `.bak -> pfad`:
    #    `.bak` MUST NEVER be removed and MUST still contain exact original_content!
    mem[TICK] = 101
    lua.execute(
        """
        _orig_rename = os.rename
        _orig_remove = os.remove
        _bak_removes = 0
        os.remove = function(p)
          if type(p) == "string" and p:find("lagebild.txt.bak", 1, true) then
            _bak_removes = _bak_removes + 1
          end
          return _orig_remove(p)
        end
        os.rename = function(src, target)
          if type(src) == "string" and src:find("lagebild.txt.tmp", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Tmp locked", 32
          end
          if type(src) == "string" and src:find("lagebild.txt.bak", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Rollback locked", 32
          end
          return _orig_rename(src, target)
        end
        """
    )
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("os.rename = _orig_rename; os.remove = _orig_remove")
    assert bak.is_file(), "sole surviving .bak backup must remain intact on failed rollback!"
    assert bak.read_text(encoding="utf-8") == original_content
    assert not (folder / "abzug" / "lagebild.txt.tmp").exists()
    # os.remove(bak) was called at most once BEFORE pfad->bak moved the original (never after!)
    assert lua.globals()._bak_removes <= 1

    # 2. Next call while `pfad` is missing and `.bak` holds the surviving original:
    #    if `.tmp -> pfad` STILL fails, `.bak` MUST STILL survive; once `.tmp -> pfad` succeeds,
    #    `.bak` is cleaned up AFTER `pfad` is safely in place!
    mem[TICK] = 102
    lua.execute(
        """
        _orig_rename = os.rename
        _tmp_attempts = 0
        os.rename = function(src, target)
          if type(src) == "string" and src:find("lagebild.txt.tmp", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            _tmp_attempts = _tmp_attempts + 1
            if _tmp_attempts == 1 then
              return nil, "Transient lock", 32
            end
          end
          return _orig_rename(src, target)
        end
        """
    )
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("os.rename = _orig_rename")
    assert dst.is_file() and dst.read_text(encoding="utf-8").startswith("tick 102\n")
    assert not bak.exists()


def test_logik_wave6_siege_tent_defaults_to_walkable_roof_center(tmp_path, monkeypatch):
    """Wave 6: `cmd.siegeTent` with `tower` and omitted `x/y` offsets from the unwalkable NW
    parapet corner `(bx, by)` to the interior walkable roof center `(bx + side//2, by + side//2)`
    when `BuildingLayer` at that center tile belongs to the tower, falling back cleanly to `(bx, by)`
    otherwise, and keeping explicit `x/y` untouched."""
    param_base = 0x0191D768 + 0x7A850
    building_layer = 0x01C95BB8
    height_layer = 0x01D32C38

    mem: dict[int, int] = {
        TICK: 700,
        SLOT_ICH: 2,
        # Tower 40: BT_TOWER4 (77, side=5 -> +2 -> (202, 202))
        GEBAEUDE + 40 * 0x32C + 0xE4: 2,
        GEBAEUDE + 40 * 0x32C + 0xE6: 77,
        GEBAEUDE + 40 * 0x32C + 0xEA: 2,
        GEBAEUDE + 40 * 0x32C + 0x102: 200,
        GEBAEUDE + 40 * 0x32C + 0x104: 200,
        GEBAEUDE + 40 * 0x32C + 0x10C: 5,
        GEBAEUDE + 40 * 0x32C + 0x2A9: 0,
        # Tower 41: BT_TOWER5 (78, side=0 fallback -> +3 -> (213, 213))
        GEBAEUDE + 41 * 0x32C + 0xE4: 2,
        GEBAEUDE + 41 * 0x32C + 0xE6: 78,
        GEBAEUDE + 41 * 0x32C + 0xEA: 2,
        GEBAEUDE + 41 * 0x32C + 0x102: 210,
        GEBAEUDE + 41 * 0x32C + 0x104: 210,
        GEBAEUDE + 41 * 0x32C + 0x10C: 0,
        GEBAEUDE + 41 * 0x32C + 0x2A9: 0,
        # Tower 42: BT_TOWER4 (77) with ONLY NW corner populated -> falls back to (220, 220)
        GEBAEUDE + 42 * 0x32C + 0xE4: 2,
        GEBAEUDE + 42 * 0x32C + 0xE6: 77,
        GEBAEUDE + 42 * 0x32C + 0xEA: 2,
        GEBAEUDE + 42 * 0x32C + 0x102: 220,
        GEBAEUDE + 42 * 0x32C + 0x104: 220,
        GEBAEUDE + 42 * 0x32C + 0x10C: 5,
        GEBAEUDE + 42 * 0x32C + 0x2A9: 0,
    }
    populate_row_table(mem)
    for dx in range(5):
        for dy in range(5):
            idx40 = tile_index(mem, 200 + dx, 200 + dy)
            mem[building_layer + idx40 * 2] = 40
            mem[height_layer + idx40] = 16
    for dx in range(6):
        for dy in range(6):
            idx41 = tile_index(mem, 210 + dx, 210 + dy)
            mem[building_layer + idx41 * 2] = 41
            mem[height_layer + idx41] = 20
    idx42 = tile_index(mem, 220, 220)
    mem[building_layer + idx42 * 2] = 42
    mem[height_layer + idx42] = 12

    queued: list[tuple[int, list[int]]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                params = [mem.get(param_base + i * 4, 0) for i in range(4)]
                queued.append((nr, params))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, _, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)
    # 1. Tower 40 (5x5, full footprint) -> center (202, 202) => micro (1616, 1616)
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'ballista', tower = 40 } }"))
    # 2. Tower 41 (BT_TOWER5, side=0 -> default +3) -> center (213, 213) => micro (1704, 1704)
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'ballista', tower = 41 } }"))
    # 3. Tower 42 (only NW corner populated on BuildingLayer) -> fallback (220, 220) => micro (1760, 1760)
    mod.handleCommand(lua.eval("{ player = 2, siegeTent = { typ = 'ballista', tower = 42 } }"))
    # 4. Explicit x/y on Tower 40 -> honored verbatim (201, 203) => micro (1608, 1624)
    mod.handleCommand(
        lua.eval("{ player = 2, siegeTent = { typ = 'ballista', tower = 40, x = 201, y = 203 } }")
    )

    assert queued == [
        (42, [202 * 8, 202 * 8, 16, 61]),
        (42, [213 * 8, 213 * 8, 20, 61]),
        (42, [220 * 8, 220 * 8, 12, 61]),
        (42, [201 * 8, 203 * 8, 16, 61]),
    ]


def test_logik_wave6_catapult_raze_sets_aggressive_stance_70(tmp_path, monkeypatch):
    """Wave 6.1: `cmd.angriff` with `gebaeude` (`art=9`) on Catapult (39) / Trebuchet (40)
    queues normal Game Command 70 (`Aggressive` stance = 2) on the newly created tribe so
    `improved-siegeengines` `templates.humanSiege` invokes `acquireShootTarget` and fires."""
    unit_base = 0x0138854C
    stride = 1168
    param_base = 0x0191D768 + 0x7A850

    mem: dict[int, int] = {
        TICK: 500,
        VIEW: MATCH,
        SLOT_ICH: 1,
        UNITS_STATE: 1,
        BUILDING_COUNT: 120,
    }
    # Catapult #10 owned by seat 1 (type=39) and Swordsman #11 owned by seat 1 (type=26)
    for nr, utype in ((10, 39), (11, 26)):
        u = unit_base + nr * stride
        mem[u + 0x8C] = 1
        mem[u + 0x8E] = utype
        mem[u + 0x96] = 1
        mem[u + 672] = 0
    # Enemy Gatehouse #55 with uid=98765
    mem[GEBAEUDE + 55 * 0x32C + 0xEC] = 98765

    queued: list[tuple[int, list[int]]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                params = [mem.get(param_base + i * 4, 0) for i in range(4)]
                queued.append((nr, params))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, _, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)
    # 1. Catapult raze -> queues Selection (16), GiveTribeInstruction (36, art=9), and Aggressive Stance (70, st=2)
    mod.handleCommand(
        lua.eval(
            "{ player = 1, ausSchlange = true, angriff = { einheiten = {10}, gebaeude = 55 } }"
        )
    )
    assert [nr for nr, _ in queued] == [16, 36, 70]
    grp = queued[0][1][0]
    assert queued[1][1][:4] == [grp, 9, 55, 98765]
    assert queued[2][1][:2] == [grp, 2]

    # 2. Swordsman raze -> does NOT emit extra Command 70 unless `haltung` explicitly specified
    queued.clear()
    mod.handleCommand(
        lua.eval(
            "{ player = 1, ausSchlange = true, angriff = { einheiten = {11}, gebaeude = 55 } }"
        )
    )
    assert [nr for nr, _ in queued] == [16, 36]


def test_logik_wave6_2_atomic_swap_preserves_bak_when_bak_open_fails(tmp_path, monkeypatch):
    """Wave 6.2 Astra P1: When destination was moved to `.bak` and rollback failed, a subsequent
    retry where `io.open(bak, 'rb')` transiently fails (cannot prove absence!) while
    `os.remove(bak)` WOULD succeed MUST NEVER call `os.remove(bak)` — `.bak` MUST survive on disk
    until `os.rename(ziel, pfad)` actually succeeds."""
    mem: dict[int, int] = {
        TICK: 200,
        VIEW: MATCH,
        SLOT_ICH: 1,
        UNITS_STATE: 1,
        BUILDING_COUNT: 1,
        0x02350304: 1,
    }
    populate_row_table(mem)
    lua, mod, counts, folder = load_logik_strict(tmp_path, monkeypatch, mem)

    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    dst = folder / "abzug" / "lagebild.txt"
    bak = folder / "abzug" / "lagebild.txt.bak"
    original_content = dst.read_text(encoding="utf-8")
    assert original_content.startswith("tick 200\n")

    # Step 1: Replacement `.tmp -> pfad` fails AND rollback `.bak -> pfad` fails ->
    # `pfad` is moved to `.bak`, leaving `.bak` as the sole surviving copy on disk.
    mem[TICK] = 201
    lua.execute(
        """
        _orig_rename = os.rename
        os.rename = function(src, target)
          if type(src) == "string" and src:find("lagebild.txt.tmp", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Tmp locked", 32
          end
          if type(src) == "string" and src:find("lagebild.txt.bak", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Rollback locked", 32
          end
          return _orig_rename(src, target)
        end
        """
    )
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("os.rename = _orig_rename")
    assert not dst.exists()
    assert bak.is_file() and bak.read_text(encoding="utf-8") == original_content

    # Step 2 (Astra's exact probe): On retry, `io.open(bak, "rb")` returns `nil` (transient read
    # failure / lock!), `os.remove(bak)` WOULD succeed if called, and renames still fail.
    # `os.remove(bak)` MUST NOT be called and `.bak` MUST survive intact on disk!
    mem[TICK] = 202
    lua.execute(
        """
        _orig_open = io.open
        _orig_rename = os.rename
        _orig_remove = os.remove
        _bak_remove_calls = 0
        io.open = function(p, mode)
          if type(p) == "string" and p:find("lagebild.txt.bak", 1, true) then
            return nil, "Transient read lock", 13
          end
          return _orig_open(p, mode)
        end
        os.remove = function(p)
          if type(p) == "string" and p:find("lagebild.txt.bak", 1, true) then
            _bak_remove_calls = _bak_remove_calls + 1
          end
          return _orig_remove(p)
        end
        os.rename = function(src, target)
          if type(src) == "string" and src:find("lagebild.txt.tmp", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Tmp locked", 32
          end
          if type(src) == "string" and src:find("lagebild.txt.bak", 1, true)
             and type(target) == "string" and target:find("lagebild.txt", 1, true) then
            return nil, "Rollback locked", 32
          end
          return _orig_rename(src, target)
        end
        """
    )
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("io.open = _orig_open; os.rename = _orig_rename; os.remove = _orig_remove")
    assert lua.globals()._bak_remove_calls == 0, (
        "os.remove(bak) MUST NEVER be called when pfad is absent and io.open(bak) fails!"
    )
    assert bak.is_file(), ".bak must survive on disk when io.open(bak) fails transiently!"
    assert bak.read_text(encoding="utf-8") == original_content
    assert not (folder / "abzug" / "lagebild.txt.tmp").exists()

    # Step 3: Once `.tmp -> pfad` succeeds (even while `io.open(bak, "rb")` still returns nil),
    # `pfad` has the new tick 203 content and `.bak` is cleaned up ONLY AFTER replacement succeeds!
    mem[TICK] = 203
    lua.execute(
        """
        _orig_open = io.open
        io.open = function(p, mode)
          if type(p) == "string" and p:find("lagebild.txt.bak", 1, true) then
            return nil, "Transient read lock", 13
          end
          return _orig_open(p, mode)
        end
        """
    )
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 1, von = {200, 200} }"))
    lua.execute("io.open = _orig_open")
    assert dst.is_file() and dst.read_text(encoding="utf-8").startswith("tick 203\n")
    assert not bak.exists()


def test_logik_wave6_3_deferred_fifo_preserves_wire_break_and_rider_order(tmp_path, monkeypatch):
    """Wave 6.3 live multi-seat regression:
    When `platzFest` holds another seat (e.g. seat 3) and a piggybacked `wire.Line` batch arrives
    with `[Seat2 spielbefehl, BREAK (PEEK 0x00400000), SNAP Seat2, SNAP Seat3]`, ALL trailing
    commands in that batch MUST defer in strict FIFO order behind Seat 2's `spielbefehl`!
    Previously, `PEEK 0x00400000` and `SNAP` executed immediately on tick T while `SPIELBEFEHL`
    logged on tick T+1, causing `wire.parted()` to misroute Seat 2's `SPIELBEFEHL` receipt into
    the rider's slice and raise `NoAnswer("SPIELBEFEHL")`!
    Also verifies:
    1. Multi-seat alternating batches (`[Seat2 spielbefehl, BREAK, Seat3 spielbefehl, BREAK, SNAP]`)
       preserve exact 3-part `wire.parted()` alignment across two ticks before emitting `QUITTUNG`.
    2. Abort/menu-exit commands (`menue ~= 14` / `eigenesGefecht`) still execute immediately and
       cancel pending `aufgeschoben` entries rather than waiting behind stale commands."""
    from ai.hands import wire

    mem: dict[int, int] = {
        TICK: 1150,
        VIEW: MATCH,
        PAUSE: 0,
        SLOT_ICH: 1,
        0x00400000: 0x00905A4D,  # MZ header returned by wire.BREAK
        UNITS_STATE: 20,
    }
    # Put one unit for seat 2 (id 10) and seat 3 (id 11) so SNAP logs clean lines
    for uid, owner in ((10, 2), (11, 3)):
        u = UNITS + uid * UNIT_SIZE
        mem[u + 0x8C] = owner
        mem[u + 0x96] = owner
        mem[u + 0x8E] = 71
        mem[u + 672] = 0
        mem[u + 704] = 101
        mem[u + 0xC4] = 100 + uid
        mem[u + 0xC6] = 100 + uid
        mem[u + 968] = 6000

    dispatched: list[tuple[int, int]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                dispatched.append((mem.get(SLOT_ICH, -1), nr))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Seat 3 acquires platzFest on tick 1150
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval("{ id = 1000, player = 3, spielbefehl = { nr = 38, werte = {1, 6} } }")
    )
    assert any(m == "QUITTUNG 1000" for _, m in counts["logs"])
    assert mem[SLOT_ICH] == 3

    # 2. Piggybacked wire.Line batch: Seat 2 buy + wire.BREAK + Press SNAP rider
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 1001, befehle = { "
            "{ player = 2, spielbefehl = { nr = 38, werte = {0, 2} } }, "
            "{ peek = 0x00400000, worte = 1 }, "
            "{ player = 2, snap = {10} }, "
            "{ player = 3, snap = {11} } "
            "} }"
        )
    )
    tick0_msgs = [m for _, m in counts["logs"]]
    assert any("SPIELER 2: Befehl aufgeschoben" in m for m in tick0_msgs)
    assert not any("PEEK 0x00400000" in m for m in tick0_msgs), (
        f"wire.BREAK must NOT run before deferred SPIELBEFEHL: {tick0_msgs}"
    )
    assert not any(m.startswith("SNAP ") for m in tick0_msgs), (
        f"Rider SNAP must NOT run before deferred SPIELBEFEHL: {tick0_msgs}"
    )
    assert not any(m == "QUITTUNG 1001" for m in tick0_msgs)

    # Next tick: platzFest clears -> Seat 2 SPIELBEFEHL runs FIRST, then BREAK, then SNAP, then QUITTUNG!
    mem[TICK] = 1151
    mod.everyTick()
    all_msgs = [m for _, m in counts["logs"]]
    assert any(m == "QUITTUNG 1001" for m in all_msgs), all_msgs
    parts = wire.parted(all_msgs, 2)
    assert any(
        "SPIELBEFEHL Tick 1151: Nr 38 Werte [0,2] - abgesetzt=true" in m for m in parts[0]
    ), f"Seat 2 SPIELBEFEHL MUST land in part 0 before wire.BREAK! parts={parts}"
    assert not any(m.startswith("SNAP ") for m in parts[0]), parts
    assert sum(1 for m in parts[1] if m.startswith("SNAP ")) == 2, parts
    assert not any("SPIELBEFEHL" in m for m in parts[1]), parts
    # SLOT_ICH remains cleanly at 2 (platzFest.sp) after read-only SNAP for seat 3 restored alt=2
    assert mem[SLOT_ICH] == 2

    # 3. Multi-seat 2-tick alternating batch while platzFest holds seat 2:
    #    [Seat 3 spielbefehl, BREAK, Seat 2 spielbefehl, BREAK, SNAP]
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 1002, befehle = { "
            "{ player = 3, spielbefehl = { nr = 38, werte = {1, 6} } }, "
            "{ peek = 0x00400000, worte = 1 }, "
            "{ player = 2, spielbefehl = { nr = 38, werte = {0, 2} } }, "
            "{ peek = 0x00400000, worte = 1 }, "
            "{ player = 2, snap = {10} } "
            "} }"
        )
    )
    assert not any("PEEK 0x00400000" in m for _, m in counts["logs"])
    assert not any(m == "QUITTUNG 1002" for _, m in counts["logs"])

    # Tick 1152: Seat 3 SPIELBEFEHL + first BREAK run; Seat 2 SPIELBEFEHL + second BREAK + SNAP wait!
    mem[TICK] = 1152
    mod.everyTick()
    msgs_1152 = [m for _, m in counts["logs"]]
    assert any("SPIELBEFEHL Tick 1152: Nr 38 Werte [1,6]" in m for m in msgs_1152)
    assert sum(1 for m in msgs_1152 if "PEEK 0x00400000" in m) == 1, msgs_1152
    assert not any(m.startswith("SNAP ") for m in msgs_1152), msgs_1152
    assert not any(m == "QUITTUNG 1002" for m in msgs_1152), msgs_1152

    # Tick 1153: Seat 2 SPIELBEFEHL + second BREAK + SNAP + QUITTUNG 1002 complete in exact order!
    mem[TICK] = 1153
    mod.everyTick()
    msgs_1153 = [m for _, m in counts["logs"]]
    assert any(m == "QUITTUNG 1002" for m in msgs_1153), msgs_1153
    parts3 = wire.parted(msgs_1153, 3)
    assert any("SPIELBEFEHL Tick 1152: Nr 38 Werte [1,6]" in m for m in parts3[0]), parts3
    assert any("SPIELBEFEHL Tick 1153: Nr 38 Werte [0,2]" in m for m in parts3[1]), parts3
    assert any(m.startswith("SNAP ") for m in parts3[2]), parts3

    # 4. Abort/menu-exit command executes immediately even when aufgeschoben is non-empty!
    counts["logs"].clear()
    mod.handleCommand(
        lua.eval(
            "{ id = 1003, befehle = { "
            "{ player = 3, spielbefehl = { nr = 38, werte = {0, 2} } }, "
            "{ peek = 0x00400000, worte = 1 } "
            "} }"
        )
    )
    assert not any(m == "QUITTUNG 1003" for _, m in counts["logs"])
    mod.handleCommand(lua.eval("{ id = 1004, menue = 1 }"))
    abort_msgs = [m for _, m in counts["logs"]]
    assert any("AUFGESCHOBEN verworfen" in m for m in abort_msgs), abort_msgs
    assert any(m == "QUITTUNG 1003" for m in abort_msgs), abort_msgs
    assert any(m == "QUITTUNG 1004" for m in abort_msgs), abort_msgs


def test_logik_wave6_4_lagebild_logs_seat_and_all_cancellations_bypass_deferred_queue(
    tmp_path, monkeypatch
):
    """Wave 6.4 (Opus P1 + Astra P2):
    1. `cmd.lagebild` logs `LAGEBILD Tick <t>: Spieler <ich>, ...` with the exact requesting seat
       (`fuer` / `ich`) so multi-seat telemetry tracks per-seat look frequency and p95.
    2. ALL bridge cancellation commands (`hauptmenue`, `laden`, `eigenerPlatz`, `menue ~= 14`,
       `eigenesGefecht`) execute immediately and discard pending `aufgeschoben` entries rather
       than queuing behind them."""
    mem: dict[int, int] = {
        TICK: 700,
        VIEW: MATCH,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 5,
    }
    dispatched: list[tuple[int, int]] = []

    def expose(addr, argc, cc):
        if addr == 0x00489100:

            def queue_cmd(this, nr):
                dispatched.append((mem.get(SLOT_ICH, -1), nr))
                return 0

            return queue_cmd
        return lambda *a: 0

    lua, mod, counts, _ = load_logik_strict(tmp_path, monkeypatch, mem, expose_fn=expose)

    # 1. Per-seat LAGEBILD logging
    counts["logs"].clear()
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 2, von = {200, 200} }"))
    mod.handleCommand(lua.eval("{ lagebild = true, fuer = 3, von = {200, 200} }"))
    lb_lines = [m for _, m in counts["logs"] if m.startswith("LAGEBILD Tick 700:")]
    assert any("LAGEBILD Tick 700: Spieler 2," in m for m in lb_lines), lb_lines
    assert any("LAGEBILD Tick 700: Spieler 3," in m for m in lb_lines), lb_lines

    # 2. Every cancellation command discards pending aufgeschoben IMMEDIATELY without running them
    for idx, cancel_lua in enumerate(
        (
            "{ id = 2100, hauptmenue = 2 }",
            "{ id = 2101, laden = 1 }",
            "{ id = 2102, eigenerPlatz = 1 }",
            "{ id = 2103, menue = 1 }",
        )
    ):
        dispatched.clear()
        counts["logs"].clear()
        mem[TICK] = 710 + idx * 5
        # Seat 2 grabs platzFest
        mod.handleCommand(lua.eval("{ player = 2, spielbefehl = { nr = 38, werte = {0, 2} } }"))
        dispatched.clear()
        counts["logs"].clear()
        # Queue 3 deferred Seat 3 commands
        mod.handleCommand(
            lua.eval(
                f"{{ id = {2000 + idx}, befehle = {{ "
                "{ player = 3, spielbefehl = { nr = 38, werte = {0, 2} } }, "
                "{ player = 3, spielbefehl = { nr = 38, werte = {0, 2} } }, "
                "{ player = 3, spielbefehl = { nr = 38, werte = {0, 2} } } "
                "} }"
            )
        )
        assert dispatched == []
        # Send cancellation command: MUST discard pending commands immediately!
        mod.handleCommand(lua.eval(cancel_lua))
        msgs = [m for _, m in counts["logs"]]
        assert any("AUFGESCHOBEN verworfen" in m for m in msgs), (cancel_lua, msgs)
        assert any(m == f"QUITTUNG {2000 + idx}" for m in msgs), (cancel_lua, msgs)
        # Advancing ticks MUST execute zero discarded Seat 3 commands!
        mem[TICK] += 1
        mod.everyTick()
        assert dispatched == [], (cancel_lua, dispatched)
