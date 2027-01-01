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
local WAKE        = "ucp/villagestudio/eye.wake"  -- an empty file, eye.wake0 or eye.wake1 in turn
local ROOM        = 1 << 16     -- # source: bytes, more than any view: the last one of the match of 30.12.2026 (392 unit places, 259 building places) has 3,644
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
local DENIED      = 13          -- # source: errno.h EACCES - io.open's answer when another program holds a file and does not share that access

-- PlayerData offsets in bytes (types.json PlayerData, Ghidra export)
local P = {
  popularity = 96, peasant_clock = 108, housing = 116, army = 1340, weeks_without_food = 8356,
  pop_ale = 8464, pop_religion = 8468, pop_fear = 8472, fear_level = 8500, pop_tax = 8540, pop_food = 8544,
  pop_crowding = 8548, population = 8576, tax_level = 8584, rations = 8588, pop_fair = 8748, ai_type = 8960,
}
local GOODS = 1232  -- # source: types.json PlayerData currentResources int[25] at +1232 (logik.lua SD_WAREN 0x4D0)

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

local lastTick, lastView = -1, -1
local hers = {}  -- the places a running starter's order names (keep_seats)
local dodge_failed = 0  -- how often sidestep broke off with an error; every view shows it
local dodged = 0  -- how often one of her men has stepped aside (sidestep) since the game started; every view shows it
local kept = 0  -- how often the eye has put a human entry back since the game started; every view shows it
-- what the eye costs the game, by os.clock in the game itself: all of a view, and of that the reading alone
local cost = { n = 0, last = 0, max = 0, sum = 0, read = 0 }

local function int(a) return core.readInteger(a) or 0 end
local unpack = string.unpack

-- The game's thread stands still while the eye reads and writes. Until 30.12.2026 it asked for every number by itself, and
-- that was about as dear as the file (belege/2026-12-30_ruckeln). Now one call takes a whole piece of the game's memory as
-- text (UCP's readString with a length, lua_pushlstring), and one more takes the numbers out of it.

-- the numbers of a place in one piece of PlayerData: how to take them out, and how to write them down
local function piece(names)
  local order = {}
  for _, name in ipairs(names) do
    local goods = name == "goods"
    order[#order + 1] = { name = name, from = goods and GOODS + 4 or P[name], n = goods and 24 or 1 }
  end
  table.sort(order, function(a, b) return a.from < b.from end)
  local at, form, text = order[1].from, { "<" }, {}
  for _, f in ipairs(order) do
    form[#form + 1] = ("x"):rep(f.from - at) .. ("i4"):rep(f.n)
    at = f.from + 4 * f.n
    text[#text + 1] = '"' .. f.name .. '":' .. (f.n == 1 and "%d" or "[" .. ("%d,"):rep(f.n - 1) .. "%d]")
  end
  return { from = order[1].from, size = at - order[1].from, form = table.concat(form), text = table.concat(text, ",") }
end

local LIVING = piece({ "popularity", "peasant_clock", "housing", "goods", "army" })
local MOOD = piece({ "weeks_without_food", "pop_ale", "pop_religion", "pop_fear", "fear_level", "pop_tax", "pop_food",
  "pop_crowding", "population", "tax_level", "rations", "pop_fair", "ai_type" })
-- human_entry 1: a human steers the place (or SamurAI from outside), -1: nobody does; current_ai: the computer player the
-- lobby put there, 0 for none; team: players with the same number are allies; every player sees the teams in the lobby
local PLACE = '{"slot":%d,"human_entry":%d,"current_ai":%d,"team":%d,' .. LIVING.text .. ","
local PLACES = "<" .. ("i4"):rep(9)

local function player(sp, entries, computers, teams)
  local base = PLAYERS + sp * PLAYER_SIZE
  local living, mood = core.readString(base + LIVING.from, LIVING.size), core.readString(base + MOOD.from, MOOD.size)
  return PLACE:format(sp, entries[sp + 1], computers[sp + 1], teams[sp + 1], unpack(LIVING.form, living))
    .. MOOD.text:format(unpack(MOOD.form, mood)) .. "}"
end

local function places(address) return { unpack(PLACES, core.readString(address, 9 * 4)) } end

-- how many units or buildings of each owner and type there are, as text: "owner:type": number. `state` is where the state
-- stands in the record; `form` takes the state, the type and the owner out of `size` bytes from there on. A state of 0 is
-- an empty place, and `gone` is another one that does not count.
local function counted(list, record, last, state, form, size, gone)
  local count, text = {}, {}
  for i = 1, last do
    local is, kind, owner = unpack(form, core.readString(list + i * record + state, size))
    if is ~= 0 and is ~= gone then
      local key = owner << 16 | kind
      count[key] = (count[key] or 0) + 1
    end
  end
  for key, n in pairs(count) do text[#text + 1] = ('"%d:%d":%d'):format(key >> 16, key & 0xFFFF, n) end
  return "{" .. table.concat(text, ",") .. "}"
end

-- the map's name for the file. The game holds text with one byte per letter (Windows-1252), a zero at its end. A byte above
-- 127 is written as the letter of that number, so the file stays valid JSON whatever a map is called; control letters,
-- quotes and backslashes are left out
local function map_name()
  local name = core.readString(MAP_NAME, 64):match("^%Z*")
  return (name:gsub('[%c"\\\127-\255]', function(c) return c:byte() >= 128 and ("\\u%04x"):format(c:byte()) or "" end))
end

local function snapshot(tick)
  local players, entries, computers, teams = {}, places(FULL_ID), places(CURRENT_AI), places(TEAMS)
  for sp = 1, 8 do players[sp] = player(sp, entries, computers, teams) end
  local units = int(UNITS_STATE)
  if units < 0 or units > 2500 then units = 0 end
  local buildings = int(BUILDING_COUNT)
  if buildings < 0 or buildings > 2000 then buildings = 0 end
  return ('"tick":%d,"view":%d,"map":"%s","seed":%d,"week":%d,"month":%d,"year":%d,"max_units":%d,"building_slots":%d,"seats_kept":%d,"dodged":%d,"dodge_failed":%d,'
    .. '"players":[%s],"units":%s,"buildings":%s'):format(tick, int(VIEW), map_name(), int(SEED), int(WEEK), int(MONTH), int(YEAR), units, buildings, kept, dodged, dodge_failed,
      table.concat(players, ","),
      -- logicalState at +0x8C, 0 = free slot; unitType after it, owner at +0x96
      counted(UNITS, UNIT_SIZE, units, 0x8C, "<I2I2xxxxxxI2", 12),
      -- state at +208, 0 = no building, 3 = destroyed (logik.lua G_ZUSTAND); buildingType after it, owner at +214
      counted(BUILDINGS, BUILDING_SIZE, buildings, 208, "<I2I2xxI2", 8, 3))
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
  hers = {}
  if not look then return end
  local text = order() or ""
  local named_by_her = hers  -- the computer places a running starter's order names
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

local function man(nr)
  local at = UNITS + nr * UNIT_SIZE
  local m = {}
  m.state, m.kind, m.owner, m.uid = unpack("<I2I2xxxxxxI2I4", core.readString(at + 0x8C, 16))
  if m.state == 0 or m.state == 12 then return nil end
  m.x, m.y, m.tile = unpack("<i2i2xxxxxxxxxxxxi4", core.readString(at + 0xC4, 20))
  m.to_x, m.to_y, m.walks, m.step = unpack("<i2i2xxxxxxi2i2", core.readString(at + 0xEC, 14))
  m.climbs, m.dying = unpack("<i2xxxxxxxxxxi2", core.readString(at + 0x294, 14))
  m.faces = unpack("<i2", core.readString(at + 0x2B4, 2))
  m.hidden = unpack("<i2", core.readString(at + 0x358, 2))
  m.told = unpack("<i2", core.readString(at + 0x39C, 2))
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
local function beside(m, shot)
  local here = tile_number(m.x, m.y)
  if here ~= m.tile or int(LOGIC + here * 4) & SHUT ~= 0 then return nil end
  local links, best, least = core.readString(LINKS + here, 1):byte() or 0, nil, nil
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
  if int(VIEW) ~= MATCH or not ALONE[int(GAME_MODE)] or next(hers) == nil then
    flying, aside = {}, {}
    return
  end
  local many = math.max(0, math.min(int(ENTITY_COUNT), MOST_FLYING))
  local list = many > 0 and core.readString(ENTITIES + ENTITY_SIZE, many * ENTITY_SIZE) or ""
  local teams, new, now = nil, {}, {}
  for i = 1, many do
    local at = (i - 1) * ENTITY_SIZE + 1
    local state, kind = unpack("<I2I2", list, at + 0x28)
    if state ~= 0 and state ~= 3 and FLIES[kind] then
      local owner, uid = unpack("<I2xxI4", list, at + 0x2C)
      now[i] = uid
      if flying[i] ~= uid then
        teams = teams or places(TEAMS)
        local x, y, tx, ty = unpack("<i2i2xxi2i2", list, at + 0x38)
        new[#new + 1] = { nr = i, uid = uid, team = teams[owner + 1], x = x / 8 - 0.5, y = y / 8 - 0.5, tx = tx // 8, ty = ty // 8 }
      end
    end
  end
  flying = now
  if #new > 0 then
    local units = int(UNITS_STATE)
    if units < 0 or units > 2500 then units = 0 end
    for nr = 1, units do
      local kind, owner = unpack("<I2xxxxxxI2", core.readString(UNITS + nr * UNIT_SIZE + 0x8E, 10))
      if hers[owner] and STEPS_ASIDE[kind] ~= nil and not aside[nr] then
        local m = man(nr)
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
    local m = man(nr)
    local settled = m and not m.fights and (not m.walks or (m.step >= 4 and m.tile == tile_number(m.x, m.y)))
    if not m or m.uid ~= his.uid then
      aside[nr] = nil
    elseif not his.to then
      if flying[his.shot.nr] ~= his.shot.uid then
        aside[nr] = nil  -- it has come down
      elseif settled then
        his.to = beside(m, his.shot)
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
-- what this part costs the game, by os.clock, and how often it broke off with an error; every view shows both
local whole = { n = 0, last = 0, max = 0, sum = 0, failed = 0 }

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
    units = math.max(0, math.min(int(UNITS_STATE), 2499))  -- source: UnitsState.hpp units[2500], place 0 is never used
    buildings = math.max(0, math.min(int(BUILDING_COUNT), 1999))  -- source: BuildingsState.hpp buildings[2000]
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
local file, longest, number = nil, 0, 0
local asleep, awake = WAKE .. "0", WAKE .. "1"

local function write(text)
  if not file then
    file = io.open(OUT, "w+b")
    if not file then return false end
    file:setvbuf("full", ROOM)  -- the view goes out in one piece
    longest = 0
    local bell = io.open(asleep, "w")
    if bell then bell:close() end
    os.remove(awake)
  end
  number = number + 1
  text = ('{"write":%d,"cost":{"n":%d,"last":%d,"max":%d,"sum":%d,"read":%d},'
    .. '"whole":{"n":%d,"last":%d,"max":%d,"sum":%d,"failed":%d},%s,"written":%d}')
    :format(number, cost.n, cost.last, cost.max, cost.sum, cost.read, whole.n, whole.last, whole.max, whole.sum, whole.failed,
      text, number)
  longest = math.max(longest, #text)
  if not (file:seek("set", 0) and file:write(text, (" "):rep(longest - #text)) and file:flush()) then return false end
  if os.rename(asleep, awake) then asleep, awake = awake, asleep end
  return true
end

local lastStep = -1

function M.tick()
  pcall(keep_seats)  -- first, and at every call: also while tick and screen stand
  local t, v = int(TICK), int(VIEW)
  if t ~= lastStep then
    lastStep = t
    if not pcall(sidestep) then dodge_failed = dodge_failed + 1 end
  end
  -- every game tick, and whenever the screen changes while the tick stands: after a saved game was loaded, the one view
  -- of that tick still said "main menu" and no other followed while the game was held (measured 23.12.2026, shc pruefe)
  if t == lastTick and v == lastView then return end
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  local ok, text = pcall(snapshot, t)
  if not ok then return end
  local t1 = clock and clock() or 0
  tell_everything(t, v, number + 1)  -- before eye.json, whose bell wakes who waits for both; it has a cost of its own
  local t2 = clock and clock() or 0
  local called, written = pcall(write, text)
  -- a view that could not be written is NOT counted as written, and neither is the one before it: the next call writes,
  -- whatever tick and screen it finds - also when that is the first call of the next match at the same tick
  if not (called and written) then
    if file then pcall(file.close, file) end
    file, lastTick, lastView = nil, -1, -1
    return
  end
  lastTick, lastView = t, v
  if clock then  -- cost of this view in microseconds, shown with the next one
    local us = math.floor((clock() - t0 - (t2 - t1)) * 1000000)
    cost.n = cost.n + 1; cost.last = us; cost.sum = cost.sum + us
    cost.read = cost.read + math.floor((t1 - t0) * 1000000)
    if us > cost.max then cost.max = us end
  end
end

return M
