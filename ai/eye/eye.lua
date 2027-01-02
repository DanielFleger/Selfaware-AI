--[[ SamurAI eye (new start, Daniel 21.12.2026: "2. ja bitte" - show live what the AI sees).

Runs inside the game as part of the villagestudio bridge: logik.lua calls tick() every game tick, and every game tick this file
(Daniel 21.12.2026: "Jeden takt") writes ucp/villagestudio/eye.json with what a player of the game state can be read: per player gold, goods, popularity with its
parts, population, housing, peasant clock, taxes, rations, fear factor, army; and every unit and building counted by owner and
type. It reads memory - with one exception, the seats SamurAI holds or held (keep_seats below, Daniel 24.12.2026: "ja im auge").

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
local MAX_UNIT_ID = 2499        -- # source: OpenSHC UnitsState.hpp:64 units[2500] / updateUnits.cpp:62-68 (< maxUnitCount, valid IDs 1..2499)
local BUILDINGS   = 0x00F98534  -- # source: symbols.json DAT_BuildingsState 0xF98520 + 20 (types.json buildings)
local BUILDING_SIZE = 0x32C     -- # source: types.json Building length 812
local BUILDING_COUNT = 0x00F98528  -- # source: logik.lua gebaeudeAnzahl reads GEBAEUDE + 8 (maxBuildingsCount)
local MAX_BUILDING_ID = 1999    -- # source: OpenSHC BuildingsState.hpp:45 buildings[2000] / countFarms.cpp:14 (< maxBuildingsCount, valid IDs 1..1999)
local TICK        = 0x0117CADC  -- # source: logik.lua TICKZAEHLER
local OUT         = "ucp/villagestudio/eye.json"
local MAP_NAME    = 0x01A22F9C  -- # source: symbols.json DAT_MapName (GameSynchronyState.mapName, char[1000]); read "The Valley" 21.12.2026
local VIEW        = 0x01FE7D1C  -- # source: logik.lua "GameCore liegt bei 0x01FE7D10 ... +0x0C currentMenuViewType"; the bridge's state answer reads the same address
local MATCH       = 14          -- # source: selfaware.game.ucp.shc IN_PARTIE, the screen of a running match
local FULL_ID     = 0x0191DE10  -- # source: symbols.json DAT_CurrentPlayerFullIDArray (types.json GameSynchronyState +1704, int[9]); ai/hands/hands.py HUMAN_ENTRY
local CURRENT_AI  = 0x0191DE7C  -- # source: types.json GameSynchronyState currentAIArray +1812, int[9]
local SEATS       = "ucp/villagestudio/seats.txt"
local SEED        = 0x01A279C4  -- # source: symbols.json SEC_RNG.seed; measured 24.12.2026 (DD-Berichte/SAI/belege/2026-12-24_bau-mitschreiben/SAI_2026-12-24_probe_partie-kennzeichen.txt)
local COMPUTER_PLAYERS = 16     -- # source: the lobby's computer players, 1 (the Rat, read 24.12.2026) to 16 (the Abbot, whose place is SamurAI's)
local TEAMS       = 0x0117D548  -- # source: symbols.json DAT_GameState.mapAndTime.playerTeams, int[9], index = player; the game's own isSameTeam (0x00401090) compares these numbers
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
-- Cross-checked with bridge/villagestudio/logik.lua:4745 (local posArr = 0x01A275D0).
local PLAYER_POSITIONS = 0x01A275D0
local UNASSIGNED_POS   = 246
local DENIED      = 13          -- # source: errno.h EACCES - io.open's answer when another program holds a file and does not share that access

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
local kept = 0  -- how often the eye has put a human entry back since the game started; every view shows it
local cost = { n = 0, last = 0, max = 0, sum = 0 }  -- per-match os.clock latency per write that was swapped in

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
  if ok and type(blob) == "string" and #blob == len then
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
local namedByHer = { false, false, false, false, false, false, false, false }
local seatInMatch    = false
local seatProbed     = false
local seatProbeTick  = -1
local seatProbeClock = -1

-- Cached JSON-escaped map name (invalidated on seed/view change, tick reset, or failed swap)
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
local startListeBuf   = { 246, 246, 246, 246, 246, 246, 246, 246 }
local spawnCornersBuf = { 0, 0, 0, 0, 0, 0, 0, 0 }

local HEAD_FMT =
  '{"cost":{"n":%d,"last":%d,"max":%d,"sum":%d},"tick":%d,"view":%d,"game_over":%d,"seed":%d,"max_units":%d,"building_slots":%d,"seats_kept":%d,"map":'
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
      local b = readByte(PLAYER_POSITIONS + pos - 1) or 0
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
          if st ~= 0 then
            record_unit(owner, kind)
          end
        end
      else
        local readWord = core.readSmallInteger
        for i = start, stop do
          local u = UNITS + i * UNIT_SIZE
          if (readWord(u + 0x8C) or 0) ~= 0 then
            record_unit(readWord(u + 0x96) or 0, readWord(u + 0x8E) or 0)
          end
        end
      end
      start = stop + 1
    end
    return
  end
  local readWord = core.readSmallInteger
  for i = 1, unitHi do
    local u = UNITS + i * UNIT_SIZE
    if (readWord(u + 0x8C) or 0) ~= 0 then                -- logicalState, 0 = free slot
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
        for i = start, stop do
          local b = BUILDINGS + i * BUILDING_SIZE
          local state = readWord(b + 208) or 0
          if state ~= 0 and state ~= 3 then
            record_building(readWord(b + 214) or 0, readWord(b + 210) or 0)
          end
        end
      end
      start = stop + 1
    end
    return
  end
  local readWord = core.readSmallInteger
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
    out[i + 1] = readWord(addr + i * 2) or 0
  end
  return out
end

local function snapshot_json(tick, view, gameOver, seed)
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
  if not mapCacheValid or seed ~= cachedMapSeed or view ~= cachedMapView or tick < lastTick or lastTick < 0 then
    cachedMapJson = read_map_json()
    cachedMapSeed = seed
    cachedMapView = view
    mapCacheValid = true
  end

  read_spawn_geometry()

  local rawMaxUnits = readInt(UNITS_STATE) or 0
  local maxUnits = (rawMaxUnits >= 0 and rawMaxUnits <= (MAX_UNIT_ID + 1)) and rawMaxUnits or 0
  scan_units(unit_scan_upper(rawMaxUnits))

  local rawNb = readInt(BUILDING_COUNT) or 0
  local nb = (rawNb >= 0 and rawNb <= (MAX_BUILDING_ID + 1)) and rawNb or 0
  scan_buildings(building_scan_upper(rawNb))

  if gameOver == nil then gameOver = readInt(GAME_OVER) or 0 end
  local fullIds   = read_i4_array9(FULL_ID)
  local currentAi = read_i4_array9(CURRENT_AI)
  local teamsArr  = read_i4_array9(TEAMS)
  local aliveArr  = read_i2_array9(PLAYER_ALIVE)
  local killBlob  = read_chunk(KILL_MATRIX, 324)

  local n = 0
  n = n + 1; buf[n] = sfmt(HEAD_FMT, cost.n, cost.last, cost.max, cost.sum, tick, view, gameOver, seed, maxUnits, nb, kept)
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

  n = n + 1; buf[n] = "}}"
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
    return
  end
  seatProbed = true
  seatProbeTick = t
  seatProbeClock = nowClock
  local text = order() or ""
  for sp = 1, 8 do namedByHer[sp] = false end
  for place, kind in text:gmatch("([%*%d]+):([%*%d]+)") do
    local named, wanted = tonumber(place), tonumber(kind)
    local first, last = named, named
    if place == "*" and wanted then first, last = 1, 8 end   -- every place of that kind
    if first and first >= 1 and last <= 8 and (wanted or kind == "*") then
      for sp = first, last do
        local ai = curAi[sp]
        local k = curKind[sp]
        if ai >= 1 and ai <= COMPUTER_PLAYERS and (k == ai + 1 or k == 0) and (ai == wanted or (named and kind == "*")) then
          namedByHer[sp] = true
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
    if ai >= 1 and ai <= COMPUTER_PLAYERS and not namedByHer[sp] and k == 0 and (entry == -1 or entry == 1) then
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

function M.tick()
  local t = int(TICK)
  local view = int(VIEW)
  local gameOver = int(GAME_OVER)
  local seed = int(SEED)
  pcall(keep_seats, t, view)  -- first, and at every call: also while tick and screen stand
  -- every game tick, whenever the screen changes while the tick stands, whenever game_over flips
  -- (checkSkirmishGameDefeat can flip gameOver 0 -> 1 at unchanged tick and view), and whenever
  -- the match seed changes (e.g. a new match starting at identical tick/view/game_over)
  if t == lastTick and view == lastView and gameOver == lastGameOver and seed == lastSeed then return end
  -- Reset per-match latency stats whenever match seed changes or tick rewinds so cost.max
  -- reflects the current match rather than keeping an old spike across subsequent matches.
  if costSeed ~= nil and (seed ~= costSeed or t < costLastTick) then
    cost.n, cost.last, cost.max, cost.sum = 0, 0, 0, 0
    costSeed, costLastTick = seed, t
  elseif costSeed == nil then
    costSeed, costLastTick = seed, t
  end
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  local ok, encoded = pcall(snapshot_json, t, view, gameOver, seed)
  if not ok then return end
  -- Checked atomic temp-write + flush + close + rename: NEVER advance dedup state if ANY step fails,
  -- NEVER clobber OUT with a partially written temp file, NEVER delete a surviving OUT.prev before a
  -- replacement write succeeds, and when os.rename is unavailable restore prior bytes on partial write!
  local swap = type(os) == "table" and type(os.rename) == "function"
  local remove_fn = type(os) == "table" and type(os.remove) == "function" and os.remove or nil
  local prev = OUT .. ".prev"
  if swap then
    local target = OUT .. ".tmp"
    local f = io.open(target, "wb")
    if not f then
      reset_dedup()
      return
    end
    local w_ok = f:write(encoded)
    local fl_ok = w_ok and (f.flush == nil or f:flush())
    local c_ok = f:close()
    if not (w_ok and fl_ok and c_ok) then
      if remove_fn then pcall(remove_fn, target) end
      reset_dedup()
      return
    end
    -- Only back up OUT -> prev when OUT actually exists on disk! If OUT is missing (e.g. a prior
    -- tick moved OUT -> prev and both target -> OUT and rollback prev -> OUT failed), keep the
    -- surviving prev untouched until target -> OUT actually succeeds!
    local probe, _, pcode = io.open(OUT, "rb")
    if probe then
      probe:close()
      if remove_fn then pcall(remove_fn, prev) end
      local mCalled, mOk = pcall(os.rename, OUT, prev)
      if not (mCalled and mOk) then
        if remove_fn then pcall(remove_fn, target) end
        reset_dedup()
        return
      end
    elseif pcode == DENIED then
      if remove_fn then pcall(remove_fn, target) end
      reset_dedup()
      return
    end
    local called, renamed = pcall(os.rename, target, OUT)
    -- a reader that has the file open at this moment makes the swap fail (measured 23.12.2026: a side file was left
    -- over). Attempt rollback prev -> OUT WITHOUT deleting prev, clean up target, and NEVER advance dedup state:
    -- the next call writes, whatever tick and screen it finds - also when that is the first call of the next match.
    if not (called and renamed) then
      local prevProbe = io.open(prev, "rb")
      if prevProbe then
        prevProbe:close()
        pcall(os.rename, prev, OUT)
      end
      if remove_fn then pcall(remove_fn, target) end
      reset_dedup()
      return
    end
    outDirty = false
    lastGoodBytes = encoded
    if remove_fn then pcall(remove_fn, prev) end
  else
    -- No os.rename available: preserve the last known-good snapshot across ANY number of
    -- consecutive write/restore failures, while still preferring a newer valid OUT over a
    -- stale OUT.prev from an earlier tick where os.remove failed!
    local prior_bytes = nil
    if not outDirty then
      local old_f, _, old_code = io.open(OUT, "rb")
      if old_f then
        local raw = old_f:read("*a")
        old_f:close()
        if raw and #raw >= 2 and raw:sub(1, 1) == "{" and raw:sub(-1) == "}" then
          prior_bytes = raw
          lastGoodBytes = raw
        end
      elseif old_code == DENIED then
        reset_dedup()
        return
      end
    end
    local restore_bytes = prior_bytes
    if restore_bytes == nil then
      restore_bytes = lastGoodBytes
    end
    if restore_bytes == nil then
      local existing_prev = io.open(prev, "rb")
      if existing_prev then
        local raw_prev = existing_prev:read("*a")
        existing_prev:close()
        if raw_prev and #raw_prev >= 2 and raw_prev:sub(1, 1) == "{" and raw_prev:sub(-1) == "}" then
          restore_bytes = raw_prev
          lastGoodBytes = raw_prev
        end
      end
    end
    -- Only overwrite OUT.prev when OUT itself was verified clean (prior_bytes ~= nil),
    -- NEVER clobbering a surviving OUT.prev with a truncated/dirty OUT!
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
    if not f then
      reset_dedup()
      return
    end
    outDirty = true
    local w_ok = f:write(encoded)
    local fl_ok = w_ok and (f.flush == nil or f:flush())
    local c_ok = f:close()
    if not (w_ok and fl_ok and c_ok) then
      local backup = restore_bytes
      if backup == nil then
        local fb = io.open(prev, "rb")
        if fb then
          local raw_fb = fb:read("*a")
          fb:close()
          if raw_fb and #raw_fb >= 2 and raw_fb:sub(1, 1) == "{" and raw_fb:sub(-1) == "}" then
            backup = raw_fb
          end
        end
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
      reset_dedup()
      return
    end
    outDirty = false
    lastGoodBytes = encoded
    if remove_fn then pcall(remove_fn, prev) end
  end
  lastTick, lastView, lastGameOver, lastSeed = t, view, gameOver, seed
  costSeed, costLastTick = seed, t
  if clock then  -- cost of this write in microseconds, shown with the next one
    local us = mfloor((clock() - t0) * 1000000)
    if us < 0 then us = 0 end
    cost.n = cost.n + 1; cost.last = us; cost.sum = cost.sum + us
    if us > cost.max then cost.max = us end
  end
end

return M
