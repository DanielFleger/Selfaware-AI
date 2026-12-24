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
local MATCH       = 14          -- # source: selfaware.game.ucp.shc IN_PARTIE, the screen of a running match
local FULL_ID     = 0x0191DE10  -- # source: symbols.json DAT_CurrentPlayerFullIDArray (types.json GameSynchronyState +1704, int[9]); ai/hands/hands.py HUMAN_ENTRY
local CURRENT_AI  = 0x0191DE7C  -- # source: types.json GameSynchronyState currentAIArray +1812, int[9]
local SEATS       = "ucp/villagestudio/seats.txt"
local SEED        = 0x01A279C4  -- # source: symbols.json SEC_RNG.seed; measured 24.12.2026 (DD-Berichte/SAI/belege/2026-12-24_bau-mitschreiben/SAI_2026-12-24_probe_partie-kennzeichen.txt)
local COMPUTER_PLAYERS = 16     -- # source: the lobby's computer players, 1 (the Rat, read 24.12.2026) to 16 (the Abbot, whose place is SamurAI's)
local TEAMS       = 0x0117D548  -- # source: symbols.json DAT_GameState.mapAndTime.playerTeams, int[9], index = player; the game's own isSameTeam (0x00401090) compares these numbers
local DENIED      = 13          -- # source: errno.h EACCES - io.open's answer when another program holds a file and does not share that access

-- PlayerData offsets in bytes (types.json PlayerData, Ghidra export)
local P = {
  popularity = 96, peasant_clock = 108, housing = 116, army = 1340, weeks_without_food = 8356,
  pop_ale = 8464, pop_religion = 8468, pop_fear = 8472, fear_level = 8500, pop_tax = 8540, pop_food = 8544,
  pop_crowding = 8548, population = 8576, tax_level = 8584, rations = 8588, pop_fair = 8748, ai_type = 8960,
}
local GOODS = 1232  -- # source: types.json PlayerData currentResources int[25] at +1232 (logik.lua SD_WAREN 0x4D0)

local lastTick, lastView = -1, -1
local kept = 0  -- how often the eye has put a human entry back since the game started; every view shows it
local cost = { n = 0, last = 0, max = 0, sum = 0 }  -- os.clock per write that was swapped in, measured in the game itself

local function int(a) return core.readInteger(a) or 0 end
local function word(a) return core.readSmallInteger(a) or 0 end

local function json(v)
  local t = type(v)
  if t == "number" then return tostring(math.floor(v)) end
  if t == "string" then
    -- the game holds text with one byte per letter (Windows-1252). A byte above 127 is written as the letter of that
    -- number, so the file stays valid JSON whatever a map is called; control letters, quotes and backslashes are left out
    local parts = {}
    for i = 1, #v do
      local c = v:byte(i)
      if c >= 128 then parts[#parts + 1] = string.format("\\u%04x", c)
      elseif c >= 32 and c ~= 34 and c ~= 92 and c ~= 127 then parts[#parts + 1] = string.char(c) end
    end
    return '"' .. table.concat(parts) .. '"'
  end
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
    p.human_entry = int(FULL_ID + sp * 4)  -- 1: a human steers the place (or SamurAI from outside); -1: nobody does
    p.current_ai = int(CURRENT_AI + sp * 4)  -- the computer player the lobby put there, 0 for none
    p.team = int(TEAMS + sp * 4)  -- players with the same number are allies; every player sees the teams in the lobby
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
  return { cost = cost, tick = tick, view = int(VIEW), map = table.concat(chars), seed = int(SEED), players = players, units = units, buildings = buildings, max_units = maxUnits, building_slots = nb, seats_kept = kept }
end

-- The one thing the eye writes into the game: the seats SamurAI holds or held.
-- She makes a computer place hers by two writes, its human entry to 1 and its AI type to 0 (ai/hands/hands.py, where
-- what each does is written down). With the entry at 1 the game no longer runs the built-in computer player there
-- (isAIPlayer = entry -1 and currentAI not 0), and currentAI keeps the place in the match (checkSkirmishGameDefeat
-- counts a place whose entry is not -1 or whose currentAI is not 0). Loading a saved game takes the entry away. So the
-- eye puts the entry back in the very tick it finds it gone - for the seats her starter names.
-- A place she held that no running starter names any more would stand there with nobody playing it. After a load it
-- reads entry -1, AI type 0 (measured 24.12.2026, team probe 3, step 7: a save of such a place loaded without her - 9
-- buildings and not one more in 1000 ticks); when her program was closed or died in the middle of a match it reads
-- entry 1, AI type 0. The eye writes its AI type back, one above its computer player, and takes the entry away: the
-- built-in computer player plays the place again (step 8, and probe 6 for the load). So a save made while she played
-- loads as an ordinary match when she is not there, and a match she drops out of goes on with the game's own players.
-- (The second case, entry 1, was built on the checker's finding R4 of that evening and is not yet seen in the game.)
--
-- Which seats: her starter says it in seats.txt, as place:computer player; several orders may stand in the file.
--   "*:16"  her own kind - EVERY place the computer player 16 sits on (Daniel 24.12.2026: he and SamurAI against a
--           team that "hat auch eine samurai" - her program plays each of them)
--   "3:*"   the place Daniel named when he started her - whichever computer player sits there
--   "*:*"   is no order: it would silence every computer player of the match
-- Three things keep this from doing harm:
-- - The order counts only while her starter runs. The starter holds the file open and lets others only read it; an
--   order nobody holds is left over from a starter that was closed or died, and is not followed. Else a built-in
--   computer player silenced by an old file would be an opponent that does nothing.
-- - Only a place whose three fields read as a computer player's place is written: human entry -1, a computer player
--   from 1 to 16, and the place's AI type one above it (measured: the Rat 1 and 2) or 0 (her second write). In a game
--   these addresses do not fit, that does not come together by chance.
-- - A place without a computer player is never written: the eye makes no place take part that the game does not count.

-- the computer player of a place whose fields agree, else nil
local function computer(sp)
  local ai = int(CURRENT_AI + sp * 4)
  if ai < 1 or ai > COMPUTER_PLAYERS then return nil end
  local kind = int(PLAYERS + sp * PLAYER_SIZE + P.ai_type)
  if kind ~= ai + 1 and kind ~= 0 then return nil end
  return ai
end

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

local function keep_seats()
  if int(VIEW) ~= MATCH then return end
  -- is there a computer place at all that may need a write - its entry gone, or held by her? Else the file is not
  -- even looked at
  local look = false
  for sp = 1, 8 do
    if computer(sp) and (int(FULL_ID + sp * 4) == -1 or int(PLAYERS + sp * PLAYER_SIZE + P.ai_type) == 0) then
      look = true
      break
    end
  end
  if not look then return end
  local text = order() or ""
  local named_by_her = {}  -- the computer places a running starter's order names
  for place, kind in text:gmatch("([%*%d]+):([%*%d]+)") do
    local named, wanted = tonumber(place), tonumber(kind)
    local first, last = named, named
    if place == "*" and wanted then first, last = 1, 8 end   -- every place of that kind
    if first and first >= 1 and last <= 8 and (wanted or kind == "*") then
      for sp = first, last do
        local ai = computer(sp)
        if ai and (ai == wanted or (named and kind == "*")) then
          named_by_her[sp] = true
          if int(FULL_ID + sp * 4) == -1 then
            core.writeInteger(FULL_ID + sp * 4, 1)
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
    local ai = computer(sp)
    local kind = PLAYERS + sp * PLAYER_SIZE + P.ai_type
    local entry = int(FULL_ID + sp * 4)
    if ai and not named_by_her[sp] and int(kind) == 0 and (entry == -1 or entry == 1) then
      core.writeInteger(kind, ai + 1)
      if entry == 1 then core.writeInteger(FULL_ID + sp * 4, -1) end
    end
  end
end

function M.tick()
  pcall(keep_seats)  -- first, and at every call: also while tick and screen stand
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
