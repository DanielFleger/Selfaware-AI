--[[ SamurAI eye (new start, Daniel 21.12.2026: "2. ja bitte" - show live what the AI sees).

Runs inside the game as part of the villagestudio bridge: logik.lua calls tick() every game tick, and every game tick this file
(Daniel 21.12.2026: "Jeden takt") writes ucp/villagestudio/eye.json with what a player of the game state can be read: per player gold, goods, popularity with its
parts, population, housing, peasant clock, taxes, rations, fear factor, army; and every unit and building counted by owner and
type. It only reads memory, it never writes into the game.

Each view also says which screen the game shows (view; 14 is a running match, selfaware.game.ucp.shc IN_PARTIE). The tick
counter moves outside a match too: on 23.12.2026 a view with tick 419798 was written while the lobby was open, and the
starter took it for a match. Whoever acts on a view looks at this field first.

Addresses: the same as the bridge's logik.lua (SPIELERDATEN, EINHEITEN, GEBAEUDE, TICKZAEHLER) and the field offsets of the
Ghidra export types.json (PlayerData, Unit, Building), checked 21.12.2026.
]]

local M = {}

local PLAYERS     = 0x0115BDF8  -- # source: logik.lua SPIELERDATEN; types.json PlayerData (populationCap at +116 = 0x115BE6C, disassembly 004cb5c6)
local PLAYER_SIZE = 0x39F4      -- # source: types.json PlayerData length 14836
local UNITS_STATE = 0x01387F38  -- # source: symbols.json DAT_UnitsState; word at +0 = maxUnitCount (logik.lua E_MAX)
local UNITS       = 0x0138854C  -- # source: UnitsState + 1556 (types.json units), logik.lua EINHEITEN
local UNIT_SIZE   = 0x490       -- # source: types.json Unit length 1168
local BUILDINGS   = 0x00F98534  -- # source: symbols.json DAT_BuildingsState 0xF98520 + 20 (types.json buildings)
local BUILDING_SIZE = 0x32C     -- # source: types.json Building length 812
local BUILDING_COUNT = 0x00F98528  -- # source: logik.lua gebaeudeAnzahl reads GEBAEUDE + 8
local TICK        = 0x0117CADC  -- # source: logik.lua TICKZAEHLER
local OUT         = "ucp/villagestudio/eye.json"
local MAP_NAME    = 0x01A22F9C  -- # source: symbols.json DAT_MapName (GameSynchronyState.mapName, char[1000]); read "The Valley" 21.12.2026
local VIEW        = 0x01FE7D1C  -- # source: logik.lua "GameCore liegt bei 0x01FE7D10 ... +0x0C currentMenuViewType"; the bridge's state answer reads the same address

-- PlayerData offsets in bytes (types.json PlayerData, Ghidra export)
local P = {
  popularity = 96, peasant_clock = 108, housing = 116, army = 1340, weeks_without_food = 8356,
  pop_ale = 8464, pop_religion = 8468, pop_fear = 8472, fear_level = 8500, pop_tax = 8540, pop_food = 8544,
  pop_crowding = 8548, population = 8576, tax_level = 8584, rations = 8588, pop_fair = 8748, ai_type = 8960,
}
local GOODS = 1232  -- # source: types.json PlayerData currentResources int[25] at +1232 (logik.lua SD_WAREN 0x4D0)

local lastTick, lastView = -1, -1
local cost = { n = 0, last = 0, max = 0, sum = 0 }  -- os.clock per write that was swapped in, measured in the game itself

local function int(a) return core.readInteger(a) or 0 end
local function word(a) return core.readSmallInteger(a) or 0 end

local function json(v)
  local t = type(v)
  if t == "number" then return tostring(math.floor(v)) end
  if t == "string" then return '"' .. v:gsub('[%c"\\]', "") .. '"' end
  if t == "table" then
    if #v > 0 or next(v) == nil then
      local parts = {}
      for _, x in ipairs(v) do parts[#parts + 1] = json(x) end
      return "[" .. table.concat(parts, ",") .. "]"
    end
    local parts = {}
    for k, x in pairs(v) do parts[#parts + 1] = '"' .. tostring(k) .. '":' .. json(x) end
    return "{" .. table.concat(parts, ",") .. "}"
  end
  return "null"
end

local function snapshot(tick)
  local players = {}
  for sp = 1, 8 do
    local base = PLAYERS + sp * PLAYER_SIZE
    local p = { slot = sp }
    for name, off in pairs(P) do p[name] = int(base + off) end
    local goods = {}
    for rt = 1, 24 do goods[#goods + 1] = int(base + GOODS + rt * 4) end
    p.goods = goods
    players[#players + 1] = p
  end
  local units = {}
  local maxUnits = int(UNITS_STATE)
  if maxUnits < 0 or maxUnits > 2500 then maxUnits = 0 end
  for i = 1, maxUnits do
    local u = UNITS + i * UNIT_SIZE
    if word(u + 0x8C) ~= 0 then                       -- logicalState, 0 = free slot
      local key = word(u + 0x96) .. ":" .. word(u + 0x8E)  -- owner:unitType
      units[key] = (units[key] or 0) + 1
    end
  end
  local buildings = {}
  local nb = int(BUILDING_COUNT)
  if nb < 0 or nb > 2000 then nb = 0 end
  for i = 1, nb do
    local b = BUILDINGS + i * BUILDING_SIZE
    local state = word(b + 208)
    if state ~= 0 and state ~= 3 then                 -- 0 = no building, 3 = destroyed (logik.lua G_ZUSTAND)
      local key = word(b + 214) .. ":" .. word(b + 210)  -- owner:buildingType
      buildings[key] = (buildings[key] or 0) + 1
    end
  end
  local chars = {}
  for i = 0, 63 do
    local c = core.readByte(MAP_NAME + i) or 0
    if c == 0 then break end
    chars[#chars + 1] = string.char(c)
  end
  return { cost = cost, tick = tick, view = int(VIEW), map = table.concat(chars), players = players, units = units, buildings = buildings, max_units = maxUnits, building_slots = nb }
end

function M.tick()
  local t, v = int(TICK), int(VIEW)
  -- every game tick, and whenever the screen changes while the tick stands: after a saved game was loaded, the one view
  -- of that tick still said "main menu" and no other followed while the game was held (measured 23.12.2026, shc pruefe)
  if t == lastTick and v == lastView then return end
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  local ok, data = pcall(snapshot, t)
  if not ok then return end
  -- write to a side file and swap it in, so the page never reads half a file; without os.rename write directly
  local swap = type(os) == "table" and os.rename ~= nil
  local f = io.open(swap and (OUT .. ".tmp") or OUT, "w")
  if not f then return end
  f:write(json(data))
  f:close()
  if swap then
    pcall(os.remove, OUT)
    local called, renamed = pcall(os.rename, OUT .. ".tmp", OUT)
    -- a reader that has the file open at this moment makes the swap fail (measured 23.12.2026: a side file was left
    -- over). The view is then NOT counted as written, and neither is the one before it: the next call writes,
    -- whatever tick and screen it finds - also when that is the first call of the next match at the same tick.
    if not (called and renamed) then lastTick, lastView = -1, -1; return end
  end
  lastTick, lastView = t, v
  if clock then  -- cost of this write in microseconds, shown with the next one
    local us = math.floor((clock() - t0) * 1000000)
    cost.n = cost.n + 1; cost.last = us; cost.sum = cost.sum + us
    if us > cost.max then cost.max = us end
  end
end

return M
