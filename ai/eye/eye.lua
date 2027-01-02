--[[ SamurAI eye (new start, Daniel 21.12.2026: "2. ja bitte" - show live what the AI sees).

Runs inside the game as part of the villagestudio bridge: logik.lua calls tick() every game tick, and every game tick this file
(Daniel 21.12.2026: "Jeden takt") writes ucp/villagestudio/eye.json with what a player of the game state can be read: per player gold, goods, popularity with its
parts, population, housing, peasant clock, taxes, rations, fear factor, army; and every unit and building counted by owner and
type. It reads memory - with two exceptions: the seats SamurAI holds or held (keep_seats below, Daniel 24.12.2026: "ja im auge"),
and the step aside of her men before an arrow (sidestep below, 30.12.2026).

Each view also carries the mark of the match (seed): the game's random start value, which the lobby's start button sets
from the clock (game code 00442640) and which a saved game keeps. Measured 24.12.2026 in two matches and four saves: the
second the match was started, the same after every load. SamurAI finds the record of a loaded match by it; it is no
knowledge about the match and her brain does not get it.

Each view also says which screen the game shows (view; 14 is a running match, selfaware.game.ucp.shc IN_PARTIE). The tick
counter moves outside a match too: on 23.12.2026 a view with tick 419798 was written while the lobby was open, and the
starter took it for a match. Whoever acts on a view looks at this field first.

Addresses: the same as the bridge's logik.lua (SPIELERDATEN, EINHEITEN, GEBAEUDE, TICKZAEHLER) and the field offsets of the
Ghidra export types.json (PlayerData, Unit, Building) and OpenSHC headers, checked 21.12.2026.
]]

local M = {}

local PLAYERS     = 0x0115BDF8  -- # source: logik.lua SPIELERDATEN; types.json PlayerData (populationCap at +116 = 0x115BE6C, disassembly 004cb5c6)
local PLAYER_SIZE = 0x39F4      -- # source: types.json PlayerData length 14836
local UNITS_STATE = 0x01387F38  -- # source: symbols.json DAT_UnitsState; word at +0 = maxUnitCount (logik.lua E_MAX)
local UNITS       = 0x0138854C  -- # source: UnitsState + 1556 (types.json units), logik.lua EINHEITEN
local UNIT_SIZE   = 0x490       -- # source: types.json Unit length 1168
local UNIT_GONE   = 12          -- # source: ai/eye/scene.py GONE_UNIT: a place whose unit is being cleared counts as little as an empty one
local MAX_UNIT_ID = 2499        -- # source: OpenSHC UnitsState.hpp:64 units[2500] / updateUnits.cpp:62-68 (< maxUnitCount, valid IDs 1..2499)
local BUILDINGS   = 0x00F98534  -- # source: symbols.json DAT_BuildingsState 0xF98520 + 20 (types.json buildings)
local BUILDING_SIZE = 0x32C     -- # source: types.json Building length 812
local BUILDING_COUNT = 0x00F98528  -- # source: logik.lua gebaeudeAnzahl reads GEBAEUDE + 8 (maxBuildingsCount)
local MAX_BUILDING_ID = 1999    -- # source: OpenSHC BuildingsState.hpp:45 buildings[2000] / countFarms.cpp:14 (< maxBuildingsCount, valid IDs 1..1999)
local TICK        = 0x0117CADC  -- # source: logik.lua TICKZAEHLER
local OUT         = "ucp/villagestudio/eye.json"
local WAKE        = "ucp/villagestudio/eye.wake"  -- an empty file, eye.wake0 or eye.wake1 in turn, renamed to wake folder watchers
local ROOM        = 1 << 16     -- # source: bytes, more than any view so setvbuf("full", ROOM) flushes in one write
local MAP_NAME    = 0x01A22F9C  -- # source: symbols.json DAT_MapName (GameSynchronyState.mapName, char[1000]); read "The Valley" 21.12.2026
local VIEW        = 0x01FE7D1C  -- # source: logik.lua "GameCore liegt bei 0x01FE7D10 ... +0x0C currentMenuViewType"; the bridge's state answer reads the same address
local MATCH       = 14          -- # source: selfaware.game.ucp.shc IN_PARTIE, the screen of a running match
local FULL_ID     = 0x0191DE10  -- # source: symbols.json DAT_CurrentPlayerFullIDArray (types.json GameSynchronyState +1704, int[9]); ai/hands/hands.py HUMAN_ENTRY
local CURRENT_AI  = 0x0191DE7C  -- # source: types.json GameSynchronyState currentAIArray +1812, int[9]
local SEATS       = "ucp/villagestudio/seats.txt"
local SEED        = 0x01A279C4  -- # source: symbols.json SEC_RNG.seed; measured 24.12.2026 (DD-Berichte/SAI/belege/2026-12-24_bau-mitschreiben/SAI_2026-12-24_probe_partie-kennzeichen.txt)
local COMPUTER_PLAYERS = 16     -- # source: the lobby's computer players, 1 (the Rat, read 24.12.2026) to 16 (the Abbot, whose place is SamurAI's)
local TEAMS       = 0x0117D548  -- # source: symbols.json DAT_GameState.mapAndTime.playerTeams, int[9], index = player; the game's own isSameTeam (0x00401090) compares these numbers
-- the game's calendar: mapAndTime 0x0117C78C (DAT_GameState 0x0112B0B8 + 0x516D4), in it week (0-3), month (0-11) and year
local WEEK, MONTH, YEAR = 0x0117CAB0, 0x0117CAB4, 0x0117CAB8  -- # source: MapAndTimeState.hpp +0x324, +0x328, +0x32C; TICK is +0x350 of it
local GAME_OVER   = 0x0117D500  -- # source: OpenSHC DAT_GameState (0x0112B0B8) + mapAndTime (0x516D4) + gameOver (0xD74), BOOLEnum int
-- # source: OpenSHC DAT_GameState (0x0112B0B8) + mapAndTime (0x516D4) + playerIsAlive[9] (0x27B4), short[9].
-- NOTE (OpenSHC checkSkirmishGameDefeat.cpp:124): once gameOver becomes non-zero, the engine overwrites
-- playerIsAlive[player] with (short)won[player] (1 for every player on the winning team, even if that player's
-- own lord died earlier with lord_killed_by ~= 0). `alive` exposes the raw engine short while `winning_team`
-- explicitly flags post-game_over team victory (1 iff game_over ~= 0 and playerIsAlive[sp] ~= 0, else 0).
local PLAYER_ALIVE = 0x0117EF40
-- # source: OpenSHC DAT_GameSynchronyState (0x0191D768) + finalResults (0x001095C4) + finalKillMatrix[9][9] (0x00000398).
-- processUnitLossStatistic.cpp:70 increments finalKillMatrix[enemyPlayerID][victimPlayerID] live during skirmish,
-- whereas PlayerData.troopsKilled (+8756) stays 0 in skirmish.
local KILL_MATRIX = 0x01A270C4
-- # source: OpenSHC DAT_GameSynchronyState.hpp:13 (0x0191D768) + GameSynchronyState.hpp:312 playerPositionsArray[8]
-- (+0x00109E68) = 0x01A275D0; InitSkirmishLobbyData.cpp:45 initializes unassigned corners to -10 (unsigned byte 246 / 0xF6);
-- GetPlayerPosition.cpp:8-15 maps playerPositionsArray[pos] + 1 == playerID -> corner (pos + 1), else 0.
-- Cross-checked with bridge/villagestudio/logik.lua (local posArr = 0x01A275D0).
local PLAYER_POSITIONS = 0x01A275D0
local UNASSIGNED_POS   = 246
local DENIED      = 13          -- # source: errno.h EACCES - io.open's answer when another program holds a file and does not share that access

-- What flies and who may step aside from it (sidestep)
local ENTITY_COUNT = 0x02350304 -- # source: symbols.json DAT_EntityState 0x02350300, maxEntityCount after totalEntityCount
local ENTITIES    = 0x02350314  -- # source: DAT_EntityState + 20, entityArray; the first record is never used (getting one begins at 1)
local ENTITY_SIZE = 232         -- # source: types.json Entity length 232
local MOST_FLYING = 2999        -- # source: entityArray has 3000 records, the first one unused
local ROWS        = 0x02337300  -- # source: the game's table of rows 0x023372F8 (ai/hands/install.py), 12 bytes each, addXgetTile at +8
local LOGIC       = 0x01BF8368  -- # source: symbols.json SEC_LogicalTileMap1, int per tile
local LINKS       = 0x01E1E4F8  -- # source: DAT_TileMapState 0x01A93208 + 0x38B2F0 PathLinkageLayer, a bit for each of the eight steps from a tile
local SHUT        = 0x40000530  -- # source: Logic1.hpp border 16 and 32, wall or gatehouse 256, building 1024, moat 0x40000000
local SET_GOAL    = 0x0053D3D0  -- # source: setDestinationForUnit, logik.lua ADR_SETDEST: (UNITS_STATE, unit, x, y, 0)
local NO_CLIMBING = 0x012BB94C  -- # source: DAT_PathFindingState 0x012BB8C8 + 0x84 climbIsIllegal, for the next call of SET_GOAL only
local GAME_MODE   = 0x0191DD80  -- # source: symbols.json DAT_CurrentGameMode; GameMode.hpp
local ALONE       = { [0] = true, [99] = true }  -- source: GameMode.hpp - every mode but a match over the network
-- arrows, bolts, stones and what slingers and fire throwers throw. source: EntityType.hpp
local FLIES = { [1] = true, [2] = true, [3] = true, [4] = true, [7] = true, [20] = true, [24] = true, [25] = true, [33] = true, [34] = true,
  [35] = true, [36] = true, [37] = true }
-- who steps aside, and for whom it is true he shoots himself: he goes on shooting where he stands and steps aside on the way. source: UnitType.hpp
local STEPS_ASIDE = { [22] = true, [23] = true, [24] = false, [25] = false, [26] = false, [27] = false, [28] = false, [37] = false,
  [70] = true, [71] = false, [72] = true, [73] = false, [74] = true, [75] = false, [76] = true }
local STEPS = { { 0, -1 }, { 1, -1 }, { 1, 0 }, { 1, 1 }, { 0, 1 }, { -1, 1 }, { -1, 0 }, { -1, -1 } }  -- source: ai/brain/ways.py STEPS, the bits of LINKS

-- PlayerData offsets in bytes (types.json PlayerData, Ghidra export, OpenSHC PlayerData.hpp)
local P = {
  popularity = 96, peasant_clock = 108, housing = 116, at_fire = 136, army = 1340, weeks_without_food = 8356,
  pop_ale = 8464, pop_religion = 8468, pop_fear = 8472, fear_level = 8500, last_month_tax = 8532,
  pop_tax = 8540, pop_food = 8544, pop_crowding = 8548, population = 8576, tax_level = 8584, rations = 8588,
  lord_killed_by = 8720, pop_fair = 8748, troops_lost = 8752, troops_killed = 8756, ai_type = 8960,
}
local P_POP, P_CLOCK, P_HOUSING, P_AT_FIRE = P.popularity, P.peasant_clock, P.housing, P.at_fire
local P_ARMY, P_WEEKS_NO_FOOD, P_ALE, P_REL = P.army, P.weeks_without_food, P.pop_ale, P.pop_religion
local P_FEAR, P_FEAR_LVL, P_LAST_TAX, P_TAX = P.pop_fear, P.fear_level, P.last_month_tax, P.pop_tax
local P_FOOD, P_CROWD, P_POPN, P_TAX_LVL = P.pop_food, P.pop_crowding, P.population, P.tax_level
local P_RATIONS, P_LORD_KILLER, P_FAIR = P.rations, P.lord_killed_by, P.pop_fair
local P_TROOPS_LOST, P_TROOPS_KILLED, P_AI_TYPE = P.troops_lost, P.troops_killed, P.ai_type
local GOODS = 1232  -- # source: types.json PlayerData currentResources int[25] at +1232 (logik.lua SD_WAREN 0x4D0)
-- # source: OpenSHC PlayerData.hpp:99 startResources[25] at +0x46C (1132) + RT_* * 4.
-- UpdateKeepStoneKeep (0x004179B0) transfers startResources into currentResources every 4th tick;
-- exposing pending_start_* lets Tick-1 checks and opening solvers see true starting gold/wood/stone/bread immediately.
local P_PENDING_START_WOOD  = 1140  -- 0x46C + RT_WOOD(2)*4
local P_PENDING_START_STONE = 1148  -- 0x46C + RT_STONE(4)*4
local P_PENDING_START_BREAD = 1172  -- 0x46C + RT_BREAD(10)*4 (OpenSHC ResourceType.hpp: RT_BREAD=10, RT_CHEESE=11)
local P_PENDING_START_GOLD  = 1192  -- 0x46C + RT_GOLD(15)*4
local SEAT_PROBE_EVERY = 50  -- periodic re-probe interval in ticks (~1s) to detect starter exit/crash when seat memory is unchanged
local SEAT_PROBE_SECONDS = 2.0  -- wall-clock fallback so paused games still detect starter exit/crash
local UNIT_SLAB = 64  -- bulk chunk slab size for unit scanning (64 * 1168 = ~73 KB per readString call)
local BLD_SLAB  = 64  -- bulk chunk slab size for building scanning (64 * 812 = ~51 KB per readString call)

local sfmt, tconcat, schar, sbyte, mfloor = string.format, table.concat, string.char, string.byte, math.floor
local sunpack = string.unpack

-- Programmatic contiguous chunk unpack specs for PlayerData (zero hand-counted padding drift)
local function build_chunk_spec(fields)
  local ordered = {}
  for i = 1, #fields do ordered[i] = fields[i] end
  table.sort(ordered, function(a, b) return a.off < b.off end)
  local from = ordered[1].off
  local at = from
  local parts = { "<" }
  for i = 1, #ordered do
    local f = ordered[i]
    local gap = f.off - at
    if gap > 0 then parts[#parts + 1] = ("x"):rep(gap) end
    local count = f.n or 1
    parts[#parts + 1] = ("i4"):rep(count)
    at = f.off + 4 * count
  end
  return { from = from, size = at - from, form = tconcat(parts) }
end

local LIVING_CHUNK = build_chunk_spec({
  { off = P_POP },
  { off = P_CLOCK },
  { off = P_HOUSING },
  { off = P_AT_FIRE },
  { off = P_PENDING_START_WOOD },
  { off = P_PENDING_START_STONE },
  { off = P_PENDING_START_BREAD },
  { off = P_PENDING_START_GOLD },
  { off = GOODS + 4, n = 24 },
  { off = P_ARMY },
})

local MOOD_CHUNK = build_chunk_spec({
  { off = P_WEEKS_NO_FOOD },
  { off = P_ALE },
  { off = P_REL },
  { off = P_FEAR },
  { off = P_FEAR_LVL },
  { off = P_LAST_TAX },
  { off = P_TAX },
  { off = P_FOOD },
  { off = P_CROWD },
  { off = P_POPN },
  { off = P_TAX_LVL },
  { off = P_RATIONS },
  { off = P_LORD_KILLER },
  { off = P_FAIR },
  { off = P_TROOPS_LOST },
  { off = P_TROOPS_KILLED },
  { off = P_AI_TYPE },
})

local ARR9_I4_FMT = "<" .. ("i4"):rep(9)
local ARR9_I2_FMT = "<" .. ("i2"):rep(9)
local UNIT_ENTRY_FMT = "<i2i2xxxxxxi2"
local BLD_ENTRY_FMT  = "<i2i2xxi2"

local lastTick, lastView, lastGameOver, lastSeed = -1, -1, -1, nil
local costSeed, costLastTick = nil, -1
local lastStep = -1
local hers = {}          -- the places a running starter's order names (keep_seats & sidestep)
local dodge_failed = 0   -- how often sidestep broke off with an error; every view shows it
local dodged = 0         -- how often one of her men has stepped aside (sidestep) since the game started; every view shows it
local kept = 0           -- how often the eye has put a human entry back since the game started; every view shows it
local writeSeq = 0       -- monotonic write sequence number, written at both start ("write") and end ("written") of each view
local cost = { n = 0, last = 0, max = 0, sum = 0, read = 0 }  -- per-match os.clock latency per view written
local outFile, outLongest = nil, 0
local wakeAsleep, wakeAwake = WAKE .. "0", WAKE .. "1"

-- Lazy 1-time capability probe for UCP3's 2-argument bulk `core.readString(addr, len)` (lua_pushlstring).
-- Falls back cleanly to scalar reads under older test mocks without 2-arg readString.
local bulkProbed, bulkReader = false, nil

local function get_bulk_reader()
  if bulkProbed then return bulkReader end
  bulkProbed = true
  if sunpack == nil or type(core) ~= "table" then return nil end
  local rs = core.readString
  if rs ~= nil then
    local ok, blob = pcall(rs, TICK, 4)
    if ok and type(blob) == "string" and #blob == 4 then
      local ok2, v = pcall(sunpack, "<i4", blob)
      if ok2 and v == (core.readInteger(TICK) or 0) then
        bulkReader = rs
        return bulkReader
      end
    end
  end
  return nil
end

local function read_chunk(addr, len)
  local rs = get_bulk_reader()
  if rs == nil then return nil end
  local ok, blob = pcall(rs, addr, len)
  if ok and type(blob) == "string" and #blob >= len then
    return blob
  end
  return nil
end

-- Cached seat memory signature for zero-syscall keep_seats() fast path
local seatAi    = { 0, 0, 0, 0, 0, 0, 0, 0 }
local seatEntry = { 0, 0, 0, 0, 0, 0, 0, 0 }
local seatKind  = { 0, 0, 0, 0, 0, 0, 0, 0 }
local curAi     = { 0, 0, 0, 0, 0, 0, 0, 0 }
local curEntry  = { 0, 0, 0, 0, 0, 0, 0, 0 }
local curKind   = { 0, 0, 0, 0, 0, 0, 0, 0 }
local seatInMatch    = false
local seatProbed     = false
local seatProbeTick  = -1
local seatProbeClock = -1

-- Cached JSON-escaped map name (invalidated on seed/view change, tick reset, or failed write/swap)
local mapCacheValid = false
local cachedMapSeed = nil
local cachedMapView = nil
local cachedMapJson = '""'
local mapParts      = {}
local outDirty      = false
local lastGoodBytes = nil

-- Reused flat buffers for zero-alloc snapshot serialization
local unitCounts, unitKeys, unitKeyCount = {}, {}, 0
local bldCounts, bldKeys, bldKeyCount    = {}, {}, 0
local pairKeyCache = {}
local buf, prevBufLen = {}, 0
-- what telling everything costs the game (tell_everything), by os.clock, and how often it broke off with an error; every view shows both
local whole = { n = 0, last = 0, max = 0, sum = 0, failed = 0 }
local startListeBuf   = { 246, 246, 246, 246, 246, 246, 246, 246 }
local spawnCornersBuf = { 0, 0, 0, 0, 0, 0, 0, 0 }

local HEAD_FMT =
  '{"write":%d,"cost":{"n":%d,"last":%d,"max":%d,"sum":%d,"read":%d},"whole":{"n":%d,"last":%d,"max":%d,"sum":%d,"failed":%d},"tick":%d,"view":%d,"game_over":%d,"seed":%d,"week":%d,"month":%d,"year":%d,"max_units":%d,"building_slots":%d,"seats_kept":%d,"dodged":%d,"dodge_failed":%d,"map":'
local SPAWN_FMT =
  ',"startliste":[%d,%d,%d,%d,%d,%d,%d,%d],"spawn_corners":[%d,%d,%d,%d,%d,%d,%d,%d],"players":['
local PLAYER_FMT =
  '{"slot":%d,"popularity":%d,"peasant_clock":%d,"housing":%d,"at_fire":%d,"army":%d,"weeks_without_food":%d,' ..
  '"pop_ale":%d,"pop_religion":%d,"pop_fear":%d,"fear_level":%d,"pop_tax":%d,"pop_food":%d,"pop_crowding":%d,' ..
  '"population":%d,"tax_level":%d,"rations":%d,"pop_fair":%d,"ai_type":%d,"human_entry":%d,"current_ai":%d,"team":%d,' ..
  '"alive":%d,"winning_team":%d,"lord_killed_by":%d,"troops_lost":%d,"troops_killed":%d,"last_month_tax":%d,' ..
  '"pending_start_gold":%d,"pending_start_wood":%d,"pending_start_stone":%d,"pending_start_bread":%d,"goods":['
local GOODS12_FMT = "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d"

local function int(a) return core.readInteger(a) or 0 end

local function reset_dedup()
  lastTick, lastView, lastGameOver, lastSeed = -1, -1, -1, nil
  mapCacheValid = false
end

-- OpenSHC exclusive upper-bound helpers:
--   updateUnits.cpp:62-68 sets maxUnitCount = highestActiveSlot + 1 (valid IDs 1..2499)
--   countFarms.cpp:14 loops buildingID = 1; buildingID < maxBuildingsCount (valid IDs 1..1999)
local function unit_scan_upper(rawMax)
  if type(rawMax) ~= "number" or rawMax < 2 then return 0 end
  local hi = mfloor(rawMax) - 1
  if hi > MAX_UNIT_ID then hi = MAX_UNIT_ID end
  return hi
end

local function building_scan_upper(rawMax)
  if type(rawMax) ~= "number" or rawMax < 2 then return 0 end
  local hi = mfloor(rawMax) - 1
  if hi > MAX_BUILDING_ID then hi = MAX_BUILDING_ID end
  return hi
end

-- Read 8-byte DAT_GameSynchronyState::instance.playerPositionsArray (0x01A275D0),
-- normalize signed -10 to unsigned 246 sentinel, and invert into seat-to-corner `spawn_corners`
-- (seat 1..8 -> 1-based corner 1..8, 0 if unassigned; matches OpenSHC GetPlayerPosition.cpp:8-15).
local function read_spawn_geometry()
  local blob = read_chunk(PLAYER_POSITIONS, 8)
  if blob ~= nil then
    for pos = 1, 8 do
      startListeBuf[pos] = sbyte(blob, pos)
    end
  else
    local readByte = core.readByte
    for pos = 1, 8 do
      local b = readByte and (readByte(PLAYER_POSITIONS + pos - 1) or 0) or UNASSIGNED_POS
      if b < 0 then b = b + 256 end
      startListeBuf[pos] = b & 0xFF
    end
  end
  for seat = 1, 8 do
    spawnCornersBuf[seat] = 0
  end
  for pos = 1, 8 do
    local v = startListeBuf[pos]
    if v ~= UNASSIGNED_POS and v >= 0 and v <= 7 then
      local seat = v + 1
      if spawnCornersBuf[seat] == 0 then
        spawnCornersBuf[seat] = pos
      end
    end
  end
end

-- the game holds text with one byte per letter (Windows-1252). A byte above 127 is written as the letter of that
-- number, so the file stays valid JSON whatever a map is called; control letters, quotes and backslashes are left out
local function read_map_json()
  local blob = read_chunk(MAP_NAME, 64)
  local m = 0
  if blob ~= nil then
    for i = 1, 64 do
      local c = sbyte(blob, i)
      if c == 0 then break end
      if c >= 128 then
        m = m + 1; mapParts[m] = sfmt("\\u%04x", c)
      elseif c >= 32 and c ~= 34 and c ~= 92 and c ~= 127 then
        m = m + 1; mapParts[m] = schar(c)
      end
    end
  else
    local readByte = core.readByte
    if readByte ~= nil then
      for i = 0, 63 do
        local c = readByte(MAP_NAME + i) or 0
        if c == 0 then break end
        if c < 0 then c = c + 256 end
        if c >= 128 then
          m = m + 1; mapParts[m] = sfmt("\\u%04x", c)
        elseif c >= 32 and c ~= 34 and c ~= 92 and c ~= 127 then
          m = m + 1; mapParts[m] = schar(c)
        end
      end
    end
  end
  return '"' .. tconcat(mapParts, "", 1, m) .. '"'
end

local function record_unit(owner, kind)
  local id
  if owner >= 0 and owner <= 31 and kind >= 0 and kind < 256 then
    id = owner * 256 + kind
  else
    id = owner .. ":" .. kind
  end
  local prev = unitCounts[id]
  if prev == nil then
    unitKeyCount = unitKeyCount + 1
    unitKeys[unitKeyCount] = id
    unitCounts[id] = 1
  else
    unitCounts[id] = prev + 1
  end
end

local function record_building(owner, kind)
  local id
  if owner >= 0 and owner <= 31 and kind >= 0 and kind < 256 then
    id = owner * 256 + kind
  else
    id = owner .. ":" .. kind
  end
  local prev = bldCounts[id]
  if prev == nil then
    bldKeyCount = bldKeyCount + 1
    bldKeys[bldKeyCount] = id
    bldCounts[id] = 1
  else
    bldCounts[id] = prev + 1
  end
end

local function scan_units(unitHi)
  if unitHi <= 0 then return end
  if get_bulk_reader() ~= nil then
    local start = 1
    while start <= unitHi do
      local stop = start + UNIT_SLAB - 1
      if stop > unitHi then stop = unitHi end
      local batch = stop - start + 1
      local span = (batch - 1) * UNIT_SIZE + 12
      local blob = read_chunk(UNITS + start * UNIT_SIZE + 0x8C, span)
      if blob ~= nil then
        for k = 0, batch - 1 do
          local st, kind, owner = sunpack(UNIT_ENTRY_FMT, blob, k * UNIT_SIZE + 1)
          if st ~= 0 and st ~= UNIT_GONE then
            record_unit(owner, kind)
          end
        end
      else
        local readWord = core.readSmallInteger
        if readWord ~= nil then
          for i = start, stop do
            local u = UNITS + i * UNIT_SIZE
            local st = readWord(u + 0x8C) or 0
            if st ~= 0 and st ~= UNIT_GONE then
              record_unit(readWord(u + 0x96) or 0, readWord(u + 0x8E) or 0)
            end
          end
        end
      end
      start = stop + 1
    end
    return
  end
  local readWord = core.readSmallInteger
  if readWord == nil then return end
  for i = 1, unitHi do
    local u = UNITS + i * UNIT_SIZE
    local st = readWord(u + 0x8C) or 0
    if st ~= 0 and st ~= UNIT_GONE then                   -- logicalState, 0 = free slot
      record_unit(readWord(u + 0x96) or 0, readWord(u + 0x8E) or 0)
    end
  end
end

local function scan_buildings(bldHi)
  if bldHi <= 0 then return end
  if get_bulk_reader() ~= nil then
    local start = 1
    while start <= bldHi do
      local stop = start + BLD_SLAB - 1
      if stop > bldHi then stop = bldHi end
      local batch = stop - start + 1
      local span = (batch - 1) * BUILDING_SIZE + 8
      local blob = read_chunk(BUILDINGS + start * BUILDING_SIZE + 208, span)
      if blob ~= nil then
        for k = 0, batch - 1 do
          local state, kind, owner = sunpack(BLD_ENTRY_FMT, blob, k * BUILDING_SIZE + 1)
          if state ~= 0 and state ~= 3 then
            record_building(owner, kind)
          end
        end
      else
        local readWord = core.readSmallInteger
        if readWord ~= nil then
          for i = start, stop do
            local b = BUILDINGS + i * BUILDING_SIZE
            local state = readWord(b + 208) or 0
            if state ~= 0 and state ~= 3 then
              record_building(readWord(b + 214) or 0, readWord(b + 210) or 0)
            end
          end
        end
      end
      start = stop + 1
    end
    return
  end
  local readWord = core.readSmallInteger
  if readWord == nil then return end
  for i = 1, bldHi do
    local b = BUILDINGS + i * BUILDING_SIZE
    local state = readWord(b + 208) or 0
    if state ~= 0 and state ~= 3 then                     -- 0 = no building, 3 = destroyed (logik.lua G_ZUSTAND)
      record_building(readWord(b + 214) or 0, readWord(b + 210) or 0)
    end
  end
end

local function read_i4_array9(addr)
  local blob = read_chunk(addr, 36)
  if blob ~= nil then
    return { sunpack(ARR9_I4_FMT, blob) }
  end
  local readInt = core.readInteger
  local out = {}
  for i = 0, 8 do
    out[i + 1] = readInt(addr + i * 4) or 0
  end
  return out
end

local function read_i2_array9(addr)
  local blob = read_chunk(addr, 18)
  if blob ~= nil then
    return { sunpack(ARR9_I2_FMT, blob) }
  end
  local readWord = core.readSmallInteger
  local out = {}
  for i = 0, 8 do
    out[i + 1] = readWord and (readWord(addr + i * 2) or 0) or 0
  end
  return out
end

local function snapshot_json(tick, view, gameOver, seed, writeNum)
  local readInt = core.readInteger

  -- Clear any stale counts left over from a previously aborted pcall
  if unitKeyCount > 0 then
    for i = 1, unitKeyCount do unitCounts[unitKeys[i]] = nil end
    unitKeyCount = 0
  end
  if bldKeyCount > 0 then
    for i = 1, bldKeyCount do bldCounts[bldKeys[i]] = nil end
    bldKeyCount = 0
  end

  if seed == nil then seed = readInt(SEED) or 0 end
  if get_bulk_reader() ~= nil or not mapCacheValid or seed ~= cachedMapSeed or view ~= cachedMapView or tick < lastTick or lastTick < 0 then
    cachedMapJson = read_map_json()
    cachedMapSeed = seed
    cachedMapView = view
    mapCacheValid = true
  end

  read_spawn_geometry()

  local rawMaxUnits = readInt(UNITS_STATE) or 0
  local maxUnits = (rawMaxUnits >= 0 and rawMaxUnits <= (MAX_UNIT_ID + 1)) and rawMaxUnits or 0
  scan_units(unit_scan_upper(maxUnits))

  local rawNb = readInt(BUILDING_COUNT) or 0
  local nb = (rawNb >= 0 and rawNb <= (MAX_BUILDING_ID + 1)) and rawNb or 0
  scan_buildings(building_scan_upper(nb))

  if gameOver == nil then gameOver = readInt(GAME_OVER) or 0 end
  local fullIds   = read_i4_array9(FULL_ID)
  local currentAi = read_i4_array9(CURRENT_AI)
  local teamsArr  = read_i4_array9(TEAMS)
  local aliveArr  = read_i2_array9(PLAYER_ALIVE)
  local killBlob  = read_chunk(KILL_MATRIX, 324)

  local n = 0
  n = n + 1; buf[n] = sfmt(
    HEAD_FMT,
    writeNum, cost.n, cost.last, cost.max, cost.sum, cost.read,
    whole.n, whole.last, whole.max, whole.sum, whole.failed,
    tick, view, gameOver, seed, int(WEEK), int(MONTH), int(YEAR), maxUnits, nb, kept, dodged, dodge_failed
  )
  n = n + 1; buf[n] = cachedMapJson
  n = n + 1; buf[n] = sfmt(
    SPAWN_FMT,
    startListeBuf[1], startListeBuf[2], startListeBuf[3], startListeBuf[4],
    startListeBuf[5], startListeBuf[6], startListeBuf[7], startListeBuf[8],
    spawnCornersBuf[1], spawnCornersBuf[2], spawnCornersBuf[3], spawnCornersBuf[4],
    spawnCornersBuf[5], spawnCornersBuf[6], spawnCornersBuf[7], spawnCornersBuf[8]
  )

  local livingFrom, livingSize, livingForm = LIVING_CHUNK.from, LIVING_CHUNK.size, LIVING_CHUNK.form
  local moodFrom, moodSize, moodForm       = MOOD_CHUNK.from, MOOD_CHUNK.size, MOOD_CHUNK.form

  for sp = 1, 8 do
    if sp > 1 then n = n + 1; buf[n] = "," end
    local base = PLAYERS + sp * PLAYER_SIZE
    local rawAlive = aliveArr[sp + 1] or 0
    local winningTeam = (gameOver ~= 0 and rawAlive ~= 0) and 1 or 0
    local matrixKills = 0
    if killBlob ~= nil then
      local rowOff = sp * 36
      for victim = 1, 8 do
        if victim ~= sp then
          local kv = sunpack("<i4", killBlob, rowOff + victim * 4 + 1)
          if kv > 0 then matrixKills = matrixKills + kv end
        end
      end
    else
      local killRow = KILL_MATRIX + sp * 36
      for victim = 1, 8 do
        if victim ~= sp then
          local kv = readInt(killRow + victim * 4) or 0
          if kv > 0 then matrixKills = matrixKills + kv end
        end
      end
    end

    local livingBlob = read_chunk(base + livingFrom, livingSize)
    local moodBlob   = read_chunk(base + moodFrom, moodSize)

    local pop, clockVal, housing, atFire, pWood, pStone, pBread, pGold
    local g1, g2, g3, g4, g5, g6, g7, g8, g9, g10, g11, g12
    local g13, g14, g15, g16, g17, g18, g19, g20, g21, g22, g23, g24
    local army
    if livingBlob ~= nil then
      pop, clockVal, housing, atFire, pWood, pStone, pBread, pGold,
        g1, g2, g3, g4, g5, g6, g7, g8, g9, g10, g11, g12,
        g13, g14, g15, g16, g17, g18, g19, g20, g21, g22, g23, g24,
        army = sunpack(livingForm, livingBlob)
    else
      pop      = readInt(base + P_POP) or 0
      clockVal = readInt(base + P_CLOCK) or 0
      housing  = readInt(base + P_HOUSING) or 0
      atFire   = readInt(base + P_AT_FIRE) or 0
      pWood    = readInt(base + P_PENDING_START_WOOD) or 0
      pStone   = readInt(base + P_PENDING_START_STONE) or 0
      pBread   = readInt(base + P_PENDING_START_BREAD) or 0
      pGold    = readInt(base + P_PENDING_START_GOLD) or 0
      army     = readInt(base + P_ARMY) or 0
      local gb = base + GOODS
      g1,  g2,  g3,  g4  = readInt(gb + 4) or 0,  readInt(gb + 8) or 0,  readInt(gb + 12) or 0, readInt(gb + 16) or 0
      g5,  g6,  g7,  g8  = readInt(gb + 20) or 0, readInt(gb + 24) or 0, readInt(gb + 28) or 0, readInt(gb + 32) or 0
      g9,  g10, g11, g12 = readInt(gb + 36) or 0, readInt(gb + 40) or 0, readInt(gb + 44) or 0, readInt(gb + 48) or 0
      g13, g14, g15, g16 = readInt(gb + 52) or 0, readInt(gb + 56) or 0, readInt(gb + 60) or 0, readInt(gb + 64) or 0
      g17, g18, g19, g20 = readInt(gb + 68) or 0, readInt(gb + 72) or 0, readInt(gb + 76) or 0, readInt(gb + 80) or 0
      g21, g22, g23, g24 = readInt(gb + 84) or 0, readInt(gb + 88) or 0, readInt(gb + 92) or 0, readInt(gb + 96) or 0
    end

    local weeksNoFood, pAle, pRel, pFear, fearLvl, lastTax, pTax, pFood, pCrowd
    local popn, taxLvl, rations, lordKiller, pFair, troopsLost, troopsKilled, aiType
    if moodBlob ~= nil then
      weeksNoFood, pAle, pRel, pFear, fearLvl, lastTax, pTax, pFood, pCrowd,
        popn, taxLvl, rations, lordKiller, pFair, troopsLost, troopsKilled, aiType =
        sunpack(moodForm, moodBlob)
    else
      weeksNoFood  = readInt(base + P_WEEKS_NO_FOOD) or 0
      pAle         = readInt(base + P_ALE) or 0
      pRel         = readInt(base + P_REL) or 0
      pFear        = readInt(base + P_FEAR) or 0
      fearLvl      = readInt(base + P_FEAR_LVL) or 0
      lastTax      = readInt(base + P_LAST_TAX) or 0
      pTax         = readInt(base + P_TAX) or 0
      pFood        = readInt(base + P_FOOD) or 0
      pCrowd       = readInt(base + P_CROWD) or 0
      popn         = readInt(base + P_POPN) or 0
      taxLvl       = readInt(base + P_TAX_LVL) or 0
      rations      = readInt(base + P_RATIONS) or 0
      lordKiller   = readInt(base + P_LORD_KILLER) or 0
      pFair        = readInt(base + P_FAIR) or 0
      troopsLost   = readInt(base + P_TROOPS_LOST) or 0
      troopsKilled = readInt(base + P_TROOPS_KILLED) or 0
      aiType       = readInt(base + P_AI_TYPE) or 0
    end

    local killed = matrixKills > 0 and matrixKills or troopsKilled
    n = n + 1; buf[n] = sfmt(
      PLAYER_FMT,
      sp,
      pop, clockVal, housing, atFire, army, weeksNoFood,
      pAle, pRel, pFear, fearLvl, pTax, pFood, pCrowd,
      popn, taxLvl, rations, pFair, aiType,
      fullIds[sp + 1] or 0,
      currentAi[sp + 1] or 0,
      teamsArr[sp + 1] or 0,
      rawAlive, winningTeam, lordKiller, troopsLost, killed, lastTax,
      pGold, pWood, pStone, pBread
    )
    n = n + 1; buf[n] = sfmt(GOODS12_FMT, g1, g2, g3, g4, g5, g6, g7, g8, g9, g10, g11, g12)
    n = n + 1; buf[n] = ","
    n = n + 1; buf[n] = sfmt(GOODS12_FMT, g13, g14, g15, g16, g17, g18, g19, g20, g21, g22, g23, g24)
    n = n + 1; buf[n] = "]}"
  end

  n = n + 1; buf[n] = '],"units":{'
  for i = 1, unitKeyCount do
    local id = unitKeys[i]
    local count = unitCounts[id]
    unitCounts[id] = nil
    local label = pairKeyCache[id]
    if label == nil then
      if type(id) == "number" then
        label = '"' .. (id // 256) .. ':' .. (id % 256) .. '":'
      else
        label = '"' .. id .. '":'
      end
      pairKeyCache[id] = label
    end
    if i > 1 then n = n + 1; buf[n] = "," end
    n = n + 1; buf[n] = label
    n = n + 1; buf[n] = count
  end
  unitKeyCount = 0

  n = n + 1; buf[n] = '},"buildings":{'
  for i = 1, bldKeyCount do
    local id = bldKeys[i]
    local count = bldCounts[id]
    bldCounts[id] = nil
    local label = pairKeyCache[id]
    if label == nil then
      if type(id) == "number" then
        label = '"' .. (id // 256) .. ':' .. (id % 256) .. '":'
      else
        label = '"' .. id .. '":'
      end
      pairKeyCache[id] = label
    end
    if i > 1 then n = n + 1; buf[n] = "," end
    n = n + 1; buf[n] = label
    n = n + 1; buf[n] = count
  end
  bldKeyCount = 0

  n = n + 1; buf[n] = '},"written":'
  n = n + 1; buf[n] = writeNum
  n = n + 1; buf[n] = "}"
  for i = n + 1, prevBufLen do buf[i] = nil end
  prevBufLen = n
  return tconcat(buf, "", 1, n)
end

-- The one thing the eye writes into the game: the seats SamurAI holds or held.
-- the text of the order her starter holds, or nil
local function order()
  local free, _, code = io.open(SEATS, "r+")
  if free then free:close() return nil end   -- it can be opened for writing: nobody holds it
  if code ~= DENIED then return nil end      -- there is no such file
  local f = io.open(SEATS, "r")
  if not f then return nil end
  local text = f:read("*a") or ""
  f:close()
  return text
end

local function keep_seats(t, view)
  if view ~= MATCH then
    hers = {}
    seatInMatch = false
    seatProbed = false
    return
  end
  local readInt = core.readInteger
  local aiArr = read_i4_array9(CURRENT_AI)
  local fullArr = read_i4_array9(FULL_ID)
  local look = false
  local changed = false
  for sp = 1, 8 do
    local ai = aiArr[sp + 1] or 0
    local entry = fullArr[sp + 1] or 0
    local kind = readInt(PLAYERS + sp * PLAYER_SIZE + P.ai_type) or 0
    curAi[sp], curEntry[sp], curKind[sp] = ai, entry, kind
    if ai ~= seatAi[sp] or entry ~= seatEntry[sp] or kind ~= seatKind[sp] then
      changed = true
    end
    if ai >= 1 and ai <= COMPUTER_PLAYERS and (kind == ai + 1 or kind == 0) and (entry == -1 or kind == 0) then
      look = true
    end
  end
  local entered = not seatInMatch
  seatInMatch = true
  local prevHers = hers
  hers = {}
  if not look then
    if changed then
      for sp = 1, 8 do seatAi[sp], seatEntry[sp], seatKind[sp] = curAi[sp], curEntry[sp], curKind[sp] end
    end
    seatProbed = false
    return
  end
  -- Zero-syscall fast path: skip probing seats.txt when seat memory is unchanged within both tick and wall-clock windows
  local clockFn = type(os) == "table" and os.clock or nil
  local nowClock = clockFn and clockFn() or 0
  local wallDue = clockFn ~= nil and (seatProbeClock < 0 or nowClock < seatProbeClock or (nowClock - seatProbeClock) >= SEAT_PROBE_SECONDS)
  if not entered and seatProbed and not changed and not wallDue and t >= seatProbeTick and (t - seatProbeTick) < SEAT_PROBE_EVERY then
    hers = prevHers
    return
  end
  seatProbed = true
  seatProbeTick = t
  seatProbeClock = nowClock
  local text = order() or ""
  local named_by_her = hers
  for place, kind in text:gmatch("([%*%d]+):([%*%d]+)") do
    local named, wanted = tonumber(place), tonumber(kind)
    local first, last = named, named
    if place == "*" and wanted then first, last = 1, 8 end   -- every place of that kind
    if first and first >= 1 and last <= 8 and (wanted or kind == "*") then
      for sp = first, last do
        local ai = curAi[sp]
        local k = curKind[sp]
        if ai >= 1 and ai <= COMPUTER_PLAYERS and (k == ai + 1 or k == 0) and (ai == wanted or (named and kind == "*")) then
          named_by_her[sp] = true
          if curEntry[sp] == -1 then
            core.writeInteger(FULL_ID + sp * 4, 1)
            curEntry[sp] = 1
            kept = kept + 1
          end
        end
      end
    end
  end
  -- a place with AI type 0 that no running starter names is one she held and has left - after a load (entry -1), or
  -- because her program was closed or died in the middle of a match (entry still 1). Its computer player comes back:
  -- the AI type one above it, and the entry gone.
  for sp = 1, 8 do
    local ai = curAi[sp]
    local k = curKind[sp]
    local entry = curEntry[sp]
    if ai >= 1 and ai <= COMPUTER_PLAYERS and not named_by_her[sp] and k == 0 and (entry == -1 or entry == 1) then
      core.writeInteger(PLAYERS + sp * PLAYER_SIZE + P.ai_type, ai + 1)
      curKind[sp] = ai + 1
      if entry == 1 then
        core.writeInteger(FULL_ID + sp * 4, -1)
        curEntry[sp] = -1
      end
    end
    seatAi[sp], seatEntry[sp], seatKind[sp] = curAi[sp], curEntry[sp], curKind[sp]
  end
end

-- Her men step aside from what flies at them (30.12.2026, Daniel's wish). From the moment an arrow has left its shooter everybody who watches sees where
-- it comes down. Until then they turned at every other tile, whether anybody shot or not, and never while they stood.
-- Reckoned with the flight as checked against 1,284 arrows (shc-lexicon, streuung_20261104/flug_modell.py): an arrow needs 24
-- ticks for 16 tiles and 36 for 24; a man needs 8 to 16 ticks for a tile. Her brain hears of an arrow too late, so it is done here.
-- Only what a player sees too is asked: where it flies, not at whom its shooter aims.
-- A man goes one tile out of the line of flight and then on to where he was going. The game reads a new goal between two
-- steps only; one it gets before the fourth of the eight parts of a step is reckoned from the tile he has left, and he walks beside his way
-- (READ, processUnitMove, teleportUnitToUnitXAndY). So he hears it late in the step he is in, and loses nothing by it.
-- Not in a match over the network: what is told here only this computer hears, and the two games would drift apart.
-- Who has an order to attack, dig or climb goes on with it, and so does whoever stands on a wall.
local flying = {}    -- the number of a projectile in the game's list -> the number it was born with
local aside = {}     -- her unit -> what it steps aside from, and where it goes on to
local set_goal = nil

local function tile_number(x, y) return int(ROWS + y * 12) + x end

local function man(nr, rs)
  local at = UNITS + nr * UNIT_SIZE
  local m = {}
  m.state, m.kind, m.owner, m.uid = sunpack("<I2I2xxxxxxI2I4", rs(at + 0x8C, 16))
  if m.state == 0 or m.state == 12 then return nil end
  m.x, m.y, m.tile = sunpack("<i2i2xxxxxxxxxxxxi4", rs(at + 0xC4, 20))
  m.to_x, m.to_y, m.walks, m.step = sunpack("<i2i2xxxxxxi2i2", rs(at + 0xEC, 14))
  m.climbs, m.dying = sunpack("<i2xxxxxxxxxxi2", rs(at + 0x294, 14))
  m.faces = sunpack("<i2", rs(at + 0x2B4, 2))
  m.hidden = sunpack("<i2", rs(at + 0x358, 2))
  m.told = sunpack("<i2", rs(at + 0x39C, 2))
  if m.climbs ~= 0 or m.dying ~= 0 or m.hidden ~= 0 or m.told ~= 0 then return nil end
  -- 2 he walks, 0 he stands; 5 somebody has stopped him on his way and he fights: until that is over the goal in his record is the
  -- one he will walk on to, and nobody may put another in its place (READ, saveUnitStateBeforeInterruption, resumeMovementAfterInterruption)
  m.fights = m.walks == 5
  if m.walks ~= 0 and m.walks ~= 2 and not m.fights then return nil end
  m.walks = m.walks == 2
  return m
end

-- how far a tile lies from the line on which this flies, in tiles
local function off_line(shot, x, y)
  local dx, dy = shot.tx - shot.x, shot.ty - shot.y
  local long = math.sqrt(dx * dx + dy * dy)
  if long == 0 then return math.max(math.abs(x - shot.tx), math.abs(y - shot.ty)) end
  return math.abs(dx * (y - shot.y) - dy * (x - shot.x)) / long
end

local function apart(x, y, shot) return math.max(math.abs(x - shot.tx), math.abs(y - shot.ty)) end

-- whether this comes down where he is, or where he will be when he walks on: shooters aim ahead of him
local function meets(shot, m)
  if not m.walks then return apart(m.x, m.y, shot) <= 1 and off_line(shot, m.x, m.y) < 0.75 end
  local step = STEPS[m.faces + 1]
  if not step then return false end
  for n = 0, 6 do
    if apart(m.x + n * step[1], m.y + n * step[2], shot) <= 1 then return true end
  end
  return false
end

-- the tile beside him that lies out of the line of flight, of these the one nearest to where he goes; nil where there is none
local function beside(m, shot, rs)
  local here = tile_number(m.x, m.y)
  if here ~= m.tile or int(LOGIC + here * 4) & SHUT ~= 0 then return nil end
  local links, best, least = sbyte(rs(LINKS + here, 1), 1) or 0, nil, nil
  for d, step in ipairs(STEPS) do
    if links >> (d - 1) & 1 == 1 then
      local x, y = m.x + step[1], m.y + step[2]
      local off = off_line(shot, x, y)
      if off >= 0.9 and int(LOGIC + tile_number(x, y) * 4) & SHUT == 0 then
        local far = m.walks and math.max(math.abs(m.to_x - x), math.abs(m.to_y - y)) or 0
        if best == nil or far - off / 10 < least then best, least = { x, y }, far - off / 10 end
      end
    end
  end
  return best
end

local function go(nr, x, y)
  set_goal = set_goal or core.exposeCode(SET_GOAL, 5, 1)
  local taken = set_goal(UNITS_STATE, nr, x, y, 0)
  core.writeInteger(NO_CLIMBING, 0)  -- the game does so itself on every way out of it that was read
  return taken
end

local function sidestep()
  local rs = get_bulk_reader()
  if rs == nil or int(VIEW) ~= MATCH or not ALONE[int(GAME_MODE)] or next(hers) == nil then
    flying, aside = {}, {}
    return
  end
  local many = math.max(0, math.min(int(ENTITY_COUNT), MOST_FLYING))
  local list = many > 0 and rs(ENTITIES + ENTITY_SIZE, many * ENTITY_SIZE) or ""
  local teams, new, now = nil, {}, {}
  for i = 1, many do
    local at = (i - 1) * ENTITY_SIZE + 1
    local state, kind = sunpack("<I2I2", list, at + 0x28)
    if state ~= 0 and state ~= 3 and FLIES[kind] then
      local owner, uid = sunpack("<I2xxI4", list, at + 0x2C)
      now[i] = uid
      if flying[i] ~= uid then
        teams = teams or read_i4_array9(TEAMS)
        local x, y, tx, ty = sunpack("<i2i2xxi2i2", list, at + 0x38)
        new[#new + 1] = { nr = i, uid = uid, team = teams[owner + 1], x = x / 8 - 0.5, y = y / 8 - 0.5, tx = tx // 8, ty = ty // 8 }
      end
    end
  end
  flying = now
  if #new > 0 then
    local unitHi = unit_scan_upper(int(UNITS_STATE))
    for nr = 1, unitHi do
      local kind, owner = sunpack("<I2xxxxxxI2", rs(UNITS + nr * UNIT_SIZE + 0x8E, 10))
      if hers[owner] and STEPS_ASIDE[kind] ~= nil and not aside[nr] then
        local m = man(nr, rs)
        if m and not m.fights and (m.walks or not STEPS_ASIDE[kind]) then
          for _, shot in ipairs(new) do
            if shot.team ~= teams[owner + 1] and meets(shot, m) then
              aside[nr] = { uid = m.uid, shot = shot }
              break
            end
          end
        end
      end
    end
  end
  for nr, his in pairs(aside) do
    local m = man(nr, rs)
    local settled = m and not m.fights and (not m.walks or (m.step >= 4 and m.tile == tile_number(m.x, m.y)))
    if not m or m.uid ~= his.uid then
      aside[nr] = nil
    elseif not his.to then
      if flying[his.shot.nr] ~= his.shot.uid then
        aside[nr] = nil  -- it has come down
      elseif settled then
        his.to = beside(m, his.shot, rs)
        if his.to then
          his.on = m.walks and { m.to_x, m.to_y } or nil
          core.writeInteger(NO_CLIMBING, 1)
          go(nr, his.to[1], his.to[2])
          dodged = dodged + 1
        end
        if not his.on then aside[nr] = nil end
      end
    elseif m.walks and (m.to_x ~= his.to[1] or m.to_y ~= his.to[2]) then
      aside[nr] = nil  -- he has heard another order
    elseif settled and (not m.walks or (m.x == his.to[1] and m.y == his.to[2])) then
      go(nr, his.on[1], his.on[2])
      aside[nr] = nil
    end
  end
end

-- Everything about everybody (31.12.2026). The view above tells how many there are of each kind; this tells who each of them is:
-- the game's whole record of every unit, every building and every tree goes out as it lies in memory, and the layers of the map with it.
-- What the bytes mean stands in ai/catalog/memory.json and is read by ai/eye/scene.py: here nothing is taken apart, because
-- that would cost the game's thread time for every single number, while a whole piece of memory is one call.
--   eye.all   at every view: 16 numbers (magic, number of the view, tick, screen, seed, last unit place, size of a unit's record,
--             last building place, size of a building's record, number of the map in eye.land, when the eye was loaded, last tree place,
--             size of a tree's record, last place of a thing, size of a thing's record, number of the pictures in eye.pics), the records
--             from place 1 on, and the number of the view once more. Outside a match there are no records in it.
--   eye.land  whenever a tile of the map has changed: 16 numbers (magic, number of the map, tick, how many pieces, when the eye was loaded),
--             the size of each piece, the pieces, and the number once more.
--   eye.pics  the same for what the game draws: which picture each tile shows, and what it takes to put it on the screen. Only while
--             somebody looks at the game's pictures on the eye's page, and so are the records of the things (arrows, fire, smoke, flags):
--             the page's server writes into eye.wish up to which view it wants them (ai/eye/pictures.py), and without it nothing is read.
-- They stay open and are written over like eye.json. While one is being written its first number is 0, and the right one is
-- put there last. Who reads takes the beginning once more afterwards: the same number, not 0, means nobody wrote in between.
local ALL       = "ucp/villagestudio/eye.all"
local LAND      = "ucp/villagestudio/eye.land"
local TILE_MAP  = 0x01A93208    -- # source: symbols.json DAT_TileMapState
local TREES     = 0x00F2CC54    -- # source: symbols.json DAT_LandscapeState 0x00F2CC38 + 0x1C, trees[2000], place 0 is never used
local TREE_COUNT = 0x00F2CC48   -- # source: LandscapeState.hpp maxTreeCount at +0x10, the last used place + 1
local TREE_SIZE = 0x9C          -- # source: Tree.hpp
local PIECES = {                -- where each piece of the map lies, and how many bytes it has
  { ROWS - 8, 400 * 12 },       -- the table of rows. source: ROWS above, three numbers for each of the 400 rows
  { TILE_MAP + 0x165160, 80400 * 4 },  -- what a tile is. source: TileMapState.hpp LogicLayer (Logic1.hpp)
  { TILE_MAP + 0x1B3FE0, 80400 },      -- what grows there. source: TileMapState.hpp Logic2Layer (Logic2.hpp)
  { TILE_MAP + 0x2029B0, 80400 * 2 },  -- the building on it. source: TileMapState.hpp BuildingLayer
  { TILE_MAP + 0x29FA30, 80400 },      -- how high it is. source: TileMapState.hpp HeightLayer
  { TILE_MAP + 0x2C6E50, 80400 },      -- whose wall. source: TileMapState.hpp WallOwnerLayer
  { TILE_MAP + 0x3290A0, 80400 },      -- the damage of a wall. source: TileMapState.hpp DamageLayer
  { TILE_MAP + 0x363ED0, 80400 * 2 },  -- which part of the map one can walk about in. source: TileMapState.hpp PathConnectionLayer
  { TILE_MAP + 0x38B2F0, 80400 },      -- the steps off a tile. source: TileMapState.hpp PathLinkageLayer, LINKS above
  { 0x00B4DF4C, 0x1226C },             -- the game's tables of the kinds of units. source: symbols.json DAT_UnitPropertiesDefinedData
  { 0x00B47EB8, 0x690 },               -- how trees grow: logs, health, steps for each kind and stage. source: symbols.json DAT_OrganismDefinedData 0x00B47E14 + 0xA4
}
local PICS      = "ucp/villagestudio/eye.pics"
local WISH      = "ucp/villagestudio/eye.wish"
local DRAWN = {                 -- the pieces of eye.pics. The layers: source: TileMapState.hpp, two bytes a tile but for one
  { 0x00D7CE90, 240 * 4 },             -- the number of the first picture of each of the game's files. source: GMFirstPictureIndex[240]
  { TILE_MAP + 0x3840, 256 * 4 },      -- how far up a height is drawn. source: heightBasedScreenYOffset
  { TILE_MAP + 0x55489C, 0x40 },       -- which way the map is turned, whether it is shown raised or flat. source: mapOrientation and the next 15
  { TILE_MAP + 0x52480, 80400 * 2 },   -- the picture of a tile. source: GfxLayer
  { TILE_MAP + 0x798A0, 80400 * 2 },   -- the edge of a wall on it. source: AlphaGFXLayer
  { TILE_MAP + 0xC80E0, 80400 * 2 },   -- its side, where it stands higher than the next one. source: PillarGFXLayer
  { TILE_MAP + 0xEF500, 80400 * 2 },   -- the side of a wall, and how far a wave is. source: WallGFXLayer
  { TILE_MAP + 0x13DD40, 80400 * 2 },  -- a number drawn by lot for each tile. source: RandomLayer
  { TILE_MAP + 0x1DB590, 80400 * 2 },  -- the tree or rock on it. source: OrganismLayer
  { TILE_MAP + 0x2EE270, 80400 },      -- how much of its side can be seen. source: ShowHiLayer
  { TILE_MAP + 0x301C80, 80400 * 2 },  -- what else belongs on it. source: MiscDisplayLayer
  { TREES - 0x1C + 0x4C2F8, 4000 * 32 },  -- the rocks. source: LandscapeState.hpp rocks[4000]
  { 0x00AB7E30, 9 * 4 },               -- the colour of each place. source: DAT_BlendingDefinedData PlayerSlotUnitColor
}
local HEAD = "<c4" .. ("I4"):rep(15)
local MASK = 0xFFFFFFFF  -- a number of four bytes, whether the bridge hands it over with a sign or without
local all_file = nil
local land_of = { path = LAND, magic = "LND1", pieces = PIECES, number = 0, held = {} }
local pics_of = { path = PICS, magic = "PIC1", pieces = DRAWN, number = 0, held = {} }
local born = (type(os) == "table" and os.time and os.time() or 0) & MASK  -- when this game loaded the eye: the numbers begin anew with every start of the game

local function open_over(path)
  local f = io.open(path, "w+b")
  if f then f:setvbuf("full", ROOM) end
  return f
end

-- Writes a file over: closed to readers with the number 0, then what it says, then open again with its number.
local function write_over(f, number, head, ...)
  return f:seek("set", 0) and f:write(HEAD:pack(head[1], 0, table.unpack(head, 2))) and f:flush()
    and f:write(...) and f:flush()
    and f:seek("set", 0) and f:write(HEAD:pack(head[1], number, table.unpack(head, 2))) and f:flush()
end

-- Writes the pieces of `its` file when one of them is another than the last time.
local function pieces(its, tick)
  local changed = false
  for i, piece in ipairs(its.pieces) do
    local now = core.readString(piece[1], piece[2])
    if now ~= its.held[i] then its.held[i], changed = now, true end
  end
  if not changed then return end
  its.file = its.file or open_over(its.path)
  local sizes = {}
  for i, piece in ipairs(its.pieces) do sizes[i] = piece[2] end
  its.number = its.number + 1
  local head = { its.magic, tick & MASK, #sizes, born, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 }
  if not write_over(its.file, its.number, head, ("<" .. ("i4"):rep(#sizes)):pack(table.unpack(sizes)), table.concat(its.held),
      ("<i4"):pack(its.number)) then
    its.held = {}  -- the next view writes it again
    error(its.path)
  end
end

-- Whether somebody wants the pictures of this view: "born number", up to which view of which start of the game.
local function wished(number)
  local f = io.open(WISH, "r")
  if not f then return false end
  local text = f:read(40)
  f:close()
  local of, last = (text or ""):match("^(%d+) (%d+)$")
  return of ~= nil and tonumber(of) == born and number <= tonumber(last)
end

local function everything(tick, view, number)
  local units, buildings, trees, things, pictures = 0, 0, 0, 0, 0
  if view == MATCH then
    units = unit_scan_upper(int(UNITS_STATE))  -- the same places as in eye.json: both counts are the last used place + 1
    buildings = building_scan_upper(int(BUILDING_COUNT))
    trees = math.max(0, math.min(int(TREE_COUNT) - 1, 1999))
    pieces(land_of, tick)
    if wished(number) then
      things = math.max(0, math.min(int(ENTITY_COUNT) - 1, 2999))  -- source: EntityState.hpp entityArray[3000], the last used place + 1
      pieces(pics_of, tick)
      pictures = pics_of.number
    else
      pics_of.held = {}
    end
  end
  all_file = all_file or open_over(ALL)
  local head = { "EYE1", tick & MASK, view & MASK, int(SEED) & MASK, units, UNIT_SIZE, buildings, BUILDING_SIZE, land_of.number,
    born, trees, TREE_SIZE, things, ENTITY_SIZE, pictures }
  if not write_over(all_file, number, head, units > 0 and core.readString(UNITS + UNIT_SIZE, units * UNIT_SIZE) or "",
      buildings > 0 and core.readString(BUILDINGS + BUILDING_SIZE, buildings * BUILDING_SIZE) or "",
      trees > 0 and core.readString(TREES + TREE_SIZE, trees * TREE_SIZE) or "",
      things > 0 and core.readString(ENTITIES + ENTITY_SIZE, things * ENTITY_SIZE) or "", ("<i4"):pack(number)) then
    error("eye.all")
  end
end

local function tell_everything(tick, view, number)
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  if not pcall(everything, tick, view, number) then
    whole.failed = whole.failed + 1
    for _, f in pairs({ all_file, land_of.file, pics_of.file }) do pcall(f.close, f) end
    all_file = nil
    for _, its in ipairs({ land_of, pics_of }) do its.file, its.held = nil, {} end
  end
  if clock then
    local us = math.floor((clock() - t0) * 1000000)
    whole.n, whole.last, whole.max, whole.sum = whole.n + 1, us, math.max(whole.max, us), whole.sum + us
  end
end

-- The view goes into a file that stays open and is written over, and an empty file beside it is renamed to wake whoever
-- waits for the next view: Windows tells of a change in a folder when a name in it changes, but not when a file that stays
-- open is written over (0 of 20). Until 30.12.2026 every view was a new file, swapped in for the last one; that cost about
-- twice as much, and every reader had to open it anew (belege/2026-12-30_ruckeln, belege/2026-12-26_raubzug).
-- A reader could meet a view half written over the last one. So each view has a number, at its beginning and at its end;
-- they are the same when the view is whole. Blanks behind a view cover what is left of a longer one before it.
-- Checked persistence with fast single-handle in-place writing (so readers keep one open handle
-- via Rewritten and Windows directory watchers wake via eye.wake0 <-> eye.wake1), atomic .tmp/.prev
-- rollback whenever a write corrupts or truncates OUT, and full os.rename=nil outDirty/lastGoodBytes
-- recovery across consecutive write failures.
local function is_valid_json_blob(raw)
  if type(raw) ~= "string" then return false end
  local trimmed = raw:gsub("%s+$", "")
  if trimmed == "{}" then return true end
  if #trimmed < 2 or trimmed:sub(1, 2) ~= '{"' or trimmed:sub(-1) ~= "}" then
    return false
  end
  local w1 = trimmed:match('^%{"write":(%d+),')
  local w2 = trimmed:match('"written":(%d+)%}$')
  if (w1 ~= nil or w2 ~= nil) and w1 ~= w2 then
    return false
  end
  return true
end

local function atomic_replace_out(bytes, remove_fn)
  local prev = OUT .. ".prev"
  local target = OUT .. ".tmp"
  local f = io.open(target, "wb")
  if not f then return false end
  local w_ok = f:write(bytes)
  local fl_ok = w_ok and (f.flush == nil or f:flush())
  local c_ok = f:close()
  if not (w_ok and fl_ok and c_ok) then
    if remove_fn then pcall(remove_fn, target) end
    return false
  end
  local probe, _, pcode = io.open(OUT, "rb")
  if probe then
    probe:close()
    if remove_fn then pcall(remove_fn, prev) end
    local mCalled, mOk = pcall(os.rename, OUT, prev)
    if not (mCalled and mOk) then
      if remove_fn then pcall(remove_fn, target) end
      return false
    end
  elseif pcode == DENIED then
    if remove_fn then pcall(remove_fn, target) end
    return false
  end
  local called, renamed = pcall(os.rename, target, OUT)
  if not (called and renamed) then
    local prevProbe = io.open(prev, "rb")
    if prevProbe then
      prevProbe:close()
      pcall(os.rename, prev, OUT)
    end
    if remove_fn then pcall(remove_fn, target) end
    return false
  end
  if remove_fn then pcall(remove_fn, prev) end
  return true
end

local function read_valid_file(path)
  local f, _, code = io.open(path, "rb")
  if not f then return nil, code end
  local raw = f:read("*a")
  f:close()
  if is_valid_json_blob(raw) then
    return raw, nil
  end
  return nil, nil
end

local function persist_snapshot(encoded)
  local swap = type(os) == "table" and type(os.rename) == "function"
  local remove_fn = type(os) == "table" and type(os.remove) == "function" and os.remove or nil
  local prev = OUT .. ".prev"
  if swap then
    -- Fast single-handle in-place path: keeps OUT's inode stable so readers never re-open per tick,
    -- while guarding against partial/truncated writes with lastGoodBytes + atomic .tmp/.prev rollback.
    if not outFile then
      if not outDirty and lastGoodBytes == nil then
        local prior = read_valid_file(OUT)
        if prior ~= nil then
          lastGoodBytes = prior
        else
          local priorPrev = read_valid_file(prev)
          if priorPrev ~= nil then lastGoodBytes = priorPrev end
        end
      end
      -- Open existing file without truncating first ("r+b"); only create with "w+b" if missing.
      outFile = io.open(OUT, "r+b")
      if outFile then
        local curSize = outFile:seek("end") or 0
        if curSize > outLongest then outLongest = curSize end
      else
        outFile = io.open(OUT, "w+b")
        if not outFile then return false end
        outLongest = 0
      end
      if outFile.setvbuf then pcall(outFile.setvbuf, outFile, "full", ROOM) end
      local bell = io.open(wakeAsleep, "w")
      if bell then bell:close() end
      if remove_fn then pcall(remove_fn, wakeAwake) end
    end
    local padLen = outLongest - #encoded
    if padLen < 0 then
      outLongest = #encoded
      padLen = 0
    end
    local ok_seek = outFile:seek("set", 0)
    local ok_write = false
    if ok_seek then
      if padLen > 0 then
        ok_write = outFile:write(encoded, (" "):rep(padLen))
      else
        ok_write = outFile:write(encoded)
      end
    end
    local ok_flush = ok_write and (outFile.flush == nil or outFile:flush())
    if not (ok_seek and ok_write and ok_flush) then
      pcall(outFile.close, outFile)
      outFile = nil
      outDirty = true
      -- Only touch disk for rollback if OUT was actually modified/corrupted by the failed write.
      local stillValid = read_valid_file(OUT)
      local untouched = stillValid ~= nil
        and (lastGoodBytes == nil or stillValid:gsub("%s+$", "") == lastGoodBytes:gsub("%s+$", ""))
      if untouched then
        outDirty = false
        lastGoodBytes = stillValid
      elseif lastGoodBytes ~= nil then
        if atomic_replace_out(lastGoodBytes, remove_fn) then
          outDirty = false
          outLongest = #lastGoodBytes
        end
      end
      return false
    end
    outDirty = false
    lastGoodBytes = encoded
    if remove_fn then pcall(remove_fn, prev) end
    local rCalled, renamed = pcall(os.rename, wakeAsleep, wakeAwake)
    if rCalled and renamed then
      wakeAsleep, wakeAwake = wakeAwake, wakeAsleep
    end
    return true
  end

  -- No os.rename available: preserve the last known-good snapshot across any number of
  -- consecutive write/restore failures, preferring a newer valid OUT over a stale OUT.prev.
  local prior_bytes = nil
  if not outDirty then
    local raw, old_code = read_valid_file(OUT)
    if old_code == DENIED then return false end
    if raw ~= nil then
      prior_bytes = raw
      lastGoodBytes = raw
    end
  end
  local restore_bytes = prior_bytes
  if restore_bytes == nil then
    restore_bytes = lastGoodBytes
  end
  if restore_bytes == nil then
    local raw_prev = read_valid_file(prev)
    if raw_prev ~= nil then
      restore_bytes = raw_prev
      lastGoodBytes = raw_prev
    end
  end
  -- Only overwrite OUT.prev when OUT itself was verified clean, never clobbering a surviving
  -- OUT.prev with a truncated/dirty OUT.
  if prior_bytes ~= nil then
    local pf = io.open(prev, "wb")
    if pf then
      local pw_ok = pf:write(prior_bytes)
      local pfl_ok = pw_ok and (pf.flush == nil or pf:flush())
      local pc_ok = pf:close()
      if not (pw_ok and pfl_ok and pc_ok) and remove_fn then
        pcall(remove_fn, prev)
      end
    end
  end
  local f = io.open(OUT, "wb")
  if not f then return false end
  outDirty = true
  local w_ok = f:write(encoded)
  local fl_ok = w_ok and (f.flush == nil or f:flush())
  local c_ok = f:close()
  if not (w_ok and fl_ok and c_ok) then
    local backup = restore_bytes
    if backup == nil then
      backup = read_valid_file(prev)
    end
    if backup ~= nil then
      local rf = io.open(OUT, "wb")
      if rf then
        local rw_ok = rf:write(backup)
        local rfl_ok = rw_ok and (rf.flush == nil or rf:flush())
        local rc_ok = rf:close()
        if rw_ok and rfl_ok and rc_ok then
          outDirty = false
          lastGoodBytes = backup
          if remove_fn then pcall(remove_fn, prev) end
        end
      end
    end
    return false
  end
  outDirty = false
  lastGoodBytes = encoded
  if remove_fn then pcall(remove_fn, prev) end
  return true
end

function M.tick()
  local t = int(TICK)
  local view = int(VIEW)
  local gameOver = int(GAME_OVER)
  local seed = int(SEED)
  pcall(keep_seats, t, view)  -- first, and at every call: also while tick and screen stand
  if t ~= lastStep then
    lastStep = t
    if not pcall(sidestep) then dodge_failed = dodge_failed + 1 end
  end
  -- every game tick, whenever the screen changes while the tick stands, whenever game_over flips
  -- (checkSkirmishGameDefeat can flip gameOver 0 -> 1 at unchanged tick and view), and whenever
  -- the match seed changes (e.g. a new match starting at identical tick/view/game_over)
  if t == lastTick and view == lastView and gameOver == lastGameOver and seed == lastSeed then return end
  -- Reset per-match latency stats whenever match seed changes or tick rewinds so cost.max
  -- reflects the current match rather than keeping an old spike across subsequent matches.
  if costSeed ~= nil and (seed ~= costSeed or t < costLastTick) then
    cost.n, cost.last, cost.max, cost.sum, cost.read = 0, 0, 0, 0, 0
    costSeed, costLastTick = seed, t
  elseif costSeed == nil then
    costSeed, costLastTick = seed, t
  end
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  -- Every attempt has a number of its own, also one that fails: eye.all has gone out with it by then, and who has read that one would
  -- take the next one of the same number for the same view and leave it out (ai/eye/eye_page.py, Newest.look)
  local nextWrite = writeSeq + 1
  writeSeq = nextWrite
  local ok, encoded = pcall(snapshot_json, t, view, gameOver, seed, nextWrite)
  if not ok then return end
  local t1 = clock and clock() or 0
  tell_everything(t, view, nextWrite)  -- before eye.json, whose bell wakes who waits for both; it has a cost of its own
  local t2 = clock and clock() or 0
  local called, written = pcall(persist_snapshot, encoded)
  -- a view that could not be written is NOT counted as written, and neither is the one before it: the next call writes,
  -- whatever tick and screen it finds - also when that is the first call of the next match at the same tick
  if not (called and written) then
    reset_dedup()
    return
  end
  lastTick, lastView, lastGameOver, lastSeed = t, view, gameOver, seed
  costSeed, costLastTick = seed, t
  if clock then  -- cost of this write in microseconds, shown with the next one
    local us = mfloor((clock() - t0 - (t2 - t1)) * 1000000)
    local rd = mfloor((t1 - t0) * 1000000)
    if us < 0 then us = 0 end
    if rd < 0 then rd = 0 end
    cost.n = cost.n + 1; cost.last = us; cost.sum = cost.sum + us; cost.read = cost.read + rd
    if us > cost.max then cost.max = us end
  end
end

return M
