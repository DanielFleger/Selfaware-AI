--[[ SamurAI eye (new start, Daniel 21.12.2026: "2. ja bitte" - show live what the AI sees).

Runs inside the game as part of the villagestudio bridge: logik.lua calls tick() every game tick, and every game tick this file
(Daniel 21.12.2026: "Jeden takt") writes ucp/villagestudio/eye.json with what a player of the game state can be read: per player gold, goods, popularity with its
parts, population, housing, peasant clock, taxes, rations, fear factor, army; and every unit and building counted by owner and
type. It reads memory - with two exceptions: the seats SamurAI holds or held (keep_seats below, Daniel 24.12.2026: "ja im auge"),
and what her men do on their own: the step aside before an arrow (sidestep below) out of danger (keep_clear) and together
-- as a group (skirmish, all three 30.12.2026).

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
local BURNS       = 9           -- # source: EntityType.hpp ET_FIRE, one for each tile that burns
local KEEP        = 41          -- # source: VillageStudio/lib/gebaeude.json, "laufzeit" of the keep
-- from how many tiles on one of his is a danger to who stands there: who fights hand to hand, who throws fire (reach 11), slingers (22).
-- source: ai/catalog/fight.json "reach"; the two tiles more and the 8 for hand to hand are my own choice (SAI 30.12.2026), not measured
local DANGER = { [24] = 8, [25] = 8, [26] = 8, [27] = 8, [28] = 8, [37] = 8, [73] = 8, [75] = 8, [76] = 13, [72] = 24 }  -- # source: see above
local THROWS = { [76] = true, [72] = true }  -- # source: UnitType.hpp, fire thrower and slinger
local FAR_SHOT = { [22] = true, [23] = true, [70] = true, [74] = true }  -- # source: fight.json "reach" - 54 tiles, a slinger 22
local PACE = {  -- # source: ai/catalog/fight.json "pace"
  [22] = 12, [23] = 24, [24] = 16, [25] = 24, [26] = 12, [27] = 40, [28] = 10.7, [37] = 24, [70] = 12, [71] = 12, [72] = 12,
  [73] = 16, [74] = 10.7, [75] = 32, [76] = 24 }
local SQUARE      = 16          -- # source: own choice SAI 30.12.2026, tiles - whoever is near is looked up by squares; it changes only what a look costs
local GOES        = 6           -- # source: own choice SAI 30.12.2026, not measured - so many tiles he goes at once
local CLEAR       = 4           -- # source: own choice SAI 30.12.2026, not measured - so many tiles farther a danger has to be before he goes back
local AT_ONCE     = 8           -- # source: own choice SAI 30.12.2026 - so many of her men look for a safe tile in one tick, the others in the next ones
local HOME        = 40          -- # source: ai/brain/army.py HOME_RADIUS - so near to her keep her swordsmen stand their ground
-- how many Arab swordsmen one of them is worth in her own reckoning. source: belege/2026-12-31_strategie-plan, trupp_wert.py - the sums name the
-- same winner as battle.py in 96 of 100 mixed fights in which one side is worth 1.5 times the other, in 75 of the closer ones (SURE)
local WORTH = {  -- # source: trupp_wert.txt
  [22] = 0.23, [23] = 0.38, [24] = 0.31, [25] = 0.68, [26] = 0.73, [27] = 1.52, [28] = 1.25, [37] = 0.59, [70] = 0.36, [71] = 0.12,
  [72] = 0.26, [73] = 0.75, [74] = 0.34, [75] = 0.94, [76] = 2.18 }
local SURE        = 1.5         -- # source: trupp_wert.txt, see above
local SEES        = 25          -- # source: findNearestEnemyAndHeadTowardsIt 0x0054A7B0 - an attacking fighter of a computer player goes after whom he finds within 200 / 8 tiles
local GROUP       = 8           -- # source: own choice SAI 30.12.2026, tiles - who stands that near to one another acts as one
local TOGETHER    = 40          -- # source: own choice SAI 30.12.2026, tiles - how far they fall back on others at most
local SPREAD      = 3           -- # source: own choice SAI 30.12.2026, tiles - a group that is wider than twice this can be told apart by whom he walks at
local RUNS_AT     = 12          -- # source: trupp_abstand.txt - from so many tiles on whom he walks at runs; 5, 8 and 16 left fewer riders alive
local GROUPS      = 2           -- # source: own choice SAI 30.12.2026 - so many groups are weighed in one tick, the others in the next ones
local STEPS = { { 0, -1 }, { 1, -1 }, { 1, 0 }, { 1, 1 }, { 0, 1 }, { -1, 1 }, { -1, 0 }, { -1, -1 } }  -- source: ai/brain/ways.py STEPS, the bits of LINKS

local lastTick, lastView = -1, -1
local hers = {}  -- the places a running starter's order names (keep_seats)
local dodge_failed = 0  -- how often sidestep broke off with an error; every view shows it
local dodged = 0  -- how often one of her men has stepped aside (sidestep) since the game started; every view shows it
local fell_back, split, pushed = 0, 0, 0  -- how often a group fell back on others, parted, went forward again (skirmish)
local cleared = 0  -- how often one of her men has gone out of danger (keep_clear) since the game started; every view shows it
local clear_failed = 0  -- how often keep_clear broke off with an error; every view shows it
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
  return ('"tick":%d,"view":%d,"map":"%s","seed":%d,"max_units":%d,"building_slots":%d,"seats_kept":%d,"dodged":%d,"dodge_failed":%d,"cleared":%d,"clear_failed":%d,"fell_back":%d,"split":%d,"pushed":%d,'
    .. '"players":[%s],"units":%s,"buildings":%s'):format(tick, int(VIEW), map_name(), int(SEED), units, buildings, kept, dodged, dodge_failed, cleared, clear_failed, fell_back, split, pushed,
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
local burning = {}   -- the tiles that burn now, and the tiles beside them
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
    flying, aside, burning = {}, {}, {}
    return
  end
  local many = math.max(0, math.min(int(ENTITY_COUNT), MOST_FLYING))
  local list = many > 0 and core.readString(ENTITIES + ENTITY_SIZE, many * ENTITY_SIZE) or ""
  local teams, new, now = nil, {}, {}
  burning = {}
  for i = 1, many do
    local at = (i - 1) * ENTITY_SIZE + 1
    local state, kind = unpack("<I2I2", list, at + 0x28)
    if state ~= 0 and state ~= 3 and kind == BURNS then
      local x, y = unpack("<i2i2", list, at + 0x38)
      x, y = x // 8, y // 8
      for dx = -1, 1 do for dy = -1, 1 do burning[(y + dy) << 16 | (x + dx)] = true end end
    elseif state ~= 0 and state ~= 3 and FLIES[kind] then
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

-- Her men get out of danger by themselves (30.12.2026: every unit is to know what is coming at it). Until then whoever
-- stood somewhere stood there until her brain had thought to its end (belege/2026-12-30_partie-nizar4).
--   out of a fire          whoever stands in it or beside it
--   away from fire throwers and slingers   whoever stands in their reach; her own slingers and fire throwers stay
--   away from who fights hand to hand      her shooters, when they are faster than he is, also on their way; and those who wait far from
--                                          her keep when no more of hers are with them than of his
-- Not: who has an order to attack or dig, who fights, who stands on a wall; at her keep only her shooters give way. When the danger is
-- gone he goes back to where he stood, or on to where he was going. Only what a player sees is asked: where his men are, and what burns.
local away = {}   -- her unit -> where it goes to now, and where it goes back to
local turn = 0    -- whose turn it was last to look for a safe tile (AT_ONCE)
local seat = {}   -- her place -> the number of its keep in the game's list, and where it stands

local function keep_of(place)
  local function read(i)
    local state, kind, owner = unpack("<I2I2xxI2", core.readString(BUILDINGS + i * BUILDING_SIZE + 208, 8))
    return state ~= 0 and state ~= 3 and kind == KEEP and owner == place
  end
  local known = seat[place]
  if known and read(known.nr) then return known end
  seat[place] = nil
  for i = 1, math.max(0, math.min(int(BUILDING_COUNT), 2000)) do
    if read(i) then
      local x, y = unpack("<i2i2", core.readString(BUILDINGS + i * BUILDING_SIZE + 0xEE, 4))
      seat[place] = { nr = i, x = x, y = y }
      return seat[place]
    end
  end
end

local function square(x, y) return (y // SQUARE) << 16 | (x // SQUARE) end

-- how deep this tile lies in danger for a man of this kind, 0 for not at all, and how many of his who fight hand to hand are near
local function danger(foes, kind, stands, x, y, more)
  local deep, near = 0, 0
  if stands and burning[y << 16 | x] then deep = GOES end
  for _, foe in ipairs(foes[square(x, y)] or {}) do
    local inside = foe.far + more - math.sqrt((foe.x - x) ^ 2 + (foe.y - y) ^ 2)
    if inside > 0 then
      if THROWS[foe.kind] then
        if stands and not THROWS[kind] and (foe.kind ~= 72 or FAR_SHOT[kind]) then deep = deep + inside end
      elseif PACE[kind] < PACE[foe.kind] then
        deep, near = deep + inside, near + 1
      end
    end
  end
  return deep, near
end

-- the tile he comes to who goes up to GOES tiles in this direction (STEPS)
local function walk(x, y, d)
  local step = STEPS[d]
  for _ = 1, GOES do
    local links = core.readString(LINKS + tile_number(x, y), 1):byte() or 0
    if links >> (d - 1) & 1 == 0 or int(LOGIC + tile_number(x + step[1], y + step[2]) * 4) & SHUT ~= 0 then break end
    x, y = x + step[1], y + step[2]
  end
  return x, y
end

-- a tile up to GOES tiles off on which he is in less danger; nil when there is none. The directions are tried by how much each would help on
-- open ground: to ask for the danger on every tile around him was most of what a tick cost (belege/2026-12-31_strategie-plan, reflex_kosten.py)
local function refuge(foes, m)
  local here, ways = danger(foes, m.kind, true, m.x, m.y, 0), {}
  for d, step in ipairs(STEPS) do
    local deep = danger(foes, m.kind, true, m.x + GOES * step[1], m.y + GOES * step[2], 0)
    if deep < here then ways[#ways + 1] = { d = d, deep = deep } end
  end
  table.sort(ways, function(one, other) return one.deep < other.deep or (one.deep == other.deep and one.d < other.d) end)
  for _, way in ipairs(ways) do
    local x, y = walk(m.x, m.y, way.d)
    if (x ~= m.x or y ~= m.y) and danger(foes, m.kind, true, x, y, 0) < here then return { x, y } end
  end
end

-- A group of hers that somebody comes at (30.12.2026: there is always more than to run or to fight).
--   strong enough    it stands; if it had fallen back before, its fighters go at him
--   too weak         it falls back on others of hers with whom it is strong enough, all to ONE tile so that they fight at once, when they get
--                    there before he has them
--   no others near   shooters who are as fast as he is part to two sides. Whom he walks at runs off, the others stand and shoot. Faster ones get away
--                    each for himself (keep_clear), and slower ones only die apart: 10 riders before 6 knights, 5.7 of them left instead of none;
--                    10 crossbowmen before 8 macemen, none left either way (stand-in, belege/2026-12-31_strategie-plan, trupp_abstand.txt)
--   else             they close up on one tile and fight
--   he turns away    they go after him when they are strong enough; else they wait until he is gone, and go back to where they stood
-- What helps here is how his men choose (READ, findNearestEnemyAndHeadTowardsIt 0x0054A7B0): shooters and riders draw them most, three at the
-- most go after the same one, they stay with him, and they walk to where he STOOD. Whom one of them has chosen is not read (docs/FAIRNESS.md):
-- she sees it by the steps he takes. Who is at her keep, has an order to attack or walks to a lord is not touched.
local led = {}     -- her unit -> { uid, why, to, on, band }: where the group sends it, where it stood before, and which group it belongs to
local band = 0     -- the number of the group that is weighed now: the halves of one that has parted stay one
local trail = {}   -- a fighter of his -> where he was seen last, and the step he took last
local band_last = 0
local group_turn = 0

local function distance(ax, ay, bx, by) return math.sqrt((ax - bx) ^ 2 + (ay - by) ^ 2) end

local function put(grid, one)
  local here = square(one.x, one.y)
  grid[here] = grid[here] or {}
  grid[here][#grid[here] + 1] = one
end

local function around(grid, x, y, far)
  local found = {}
  for sx = (x - far) // SQUARE, (x + far) // SQUARE do
    for sy = (y - far) // SQUARE, (y + far) // SQUARE do
      for _, one in ipairs(grid[sy << 16 | sx] or {}) do
        if distance(one.x, one.y, x, y) <= far then found[#found + 1] = one end
      end
    end
  end
  return found
end

local function worth(those)
  local sum = 0
  for _, one in ipairs(those) do sum = sum + WORTH[one.kind] end
  return sum
end

-- the steps his men take, from one tick to the next
local function follow(fighters, tick)
  local now = {}
  for _, foe in ipairs(fighters) do
    local was = trail[foe.nr]
    if not was or was.uid ~= foe.uid then was = { uid = foe.uid, x = foe.x, y = foe.y, hx = 0, hy = 0, at = tick } end
    if was.x ~= foe.x or was.y ~= foe.y then
      was = { uid = foe.uid, x = foe.x, y = foe.y, hx = foe.x - was.x, hy = foe.y - was.y, at = tick }
    end
    now[foe.nr] = was
    local walks = tick - was.at <= 2 * PACE[foe.kind]
    foe.hx, foe.hy = walks and was.hx or 0, walks and was.hy or 0
  end
  trail = now
end

-- how straight he walks at this tile: 1 straight at it, -1 straight away, 0 when he stands
local function towards(foe, x, y)
  local far = distance(foe.x, foe.y, x, y)
  if far == 0 then return 1 end
  if foe.hx == 0 and foe.hy == 0 then return 0 end
  return ((x - foe.x) * foe.hx + (y - foe.y) * foe.hy) / (far * math.sqrt(foe.hx ^ 2 + foe.hy ^ 2))
end

local function settled(m) return not m.walks or (m.step >= 4 and m.tile == tile_number(m.x, m.y)) end

local function lead(m, why, x, y)
  local his = led[m.nr]
  local on = his and his.on or (away[m.nr] or {}).on or { m.x, m.y }
  if his and his.why == why and his.to[1] == x and his.to[2] == y then return false end
  if not settled(m) then return false end
  led[m.nr], away[m.nr] = { uid = m.uid, why = why, to = { x, y }, on = on, band = band }, nil
  if m.x == x and m.y == y and not m.walks then return false end
  core.writeInteger(NO_CLIMBING, 1)
  go(m.nr, x, y)
  return true
end

local function release(m, fighters)
  local his = led[m.nr]
  if not his or not settled(m) or #around(fighters, his.on[1], his.on[2], SEES) > 0 then return end
  led[m.nr] = nil
  if m.x ~= his.on[1] or m.y ~= his.on[2] then go(m.nr, his.on[1], his.on[2]) end
end

local function nearest(those, x, y)
  local best, least
  for _, one in ipairs(those) do
    local far = distance(one.x, one.y, x, y)
    if not least or far < least then best, least = one, far end
  end
  return best, least
end

-- others of hers with whom these are strong enough, and whom they reach before he has them
local function others(hers_all, inside, mid, coming, ours, theirs)
  local slow, fast, gap = 0, math.huge, math.huge
  for _, m in ipairs(inside) do slow = math.max(slow, PACE[m.kind]) end
  for _, foe in ipairs(coming) do
    fast = math.min(fast, PACE[foe.kind])
    for _, m in ipairs(inside) do gap = math.min(gap, distance(foe.x, foe.y, m.x, m.y)) end
  end
  local member, best, least, asked = {}, nil, nil, {}
  for _, m in ipairs(inside) do member[m.nr] = true end
  for _, one in ipairs(around(hers_all, mid.x, mid.y, TOGETHER)) do
    local here = square(one.x, one.y)
    if not member[one.nr] and not asked[here] then
      asked[here] = true
      local there = {}
      for _, mate in ipairs(around(hers_all, one.x, one.y, GROUP)) do
        if not member[mate.nr] then there[#there + 1] = mate end
      end
      local far = distance(mid.x, mid.y, one.x, one.y)
      local _, his = nearest(coming, one.x, one.y)
      if ours + worth(there) >= SURE * theirs and his > far and (slow <= fast or far * slow <= (far + gap) * fast)
        and int(LOGIC + tile_number(one.x, one.y) * 4) & SHUT == 0 and (not least or far < least) then
        best, least = one, far
      end
    end
  end
  return best
end

-- shooters to two sides of the way he comes, every half on one tile
local function part(shooters, mid, coming)
  local hx, hy = 0, 0
  for _, foe in ipairs(coming) do hx, hy = hx + mid.x - foe.x, hy + mid.y - foe.y end
  local ways = {}
  for d, step in ipairs(STEPS) do
    local x, y = walk(mid.x, mid.y, d)
    local side = step[1] * -hy + step[2] * hx
    local back = step[1] * hx + step[2] * hy
    if back >= 0 and distance(x, y, mid.x, mid.y) > SPREAD then
      local reached = math.abs(side) / math.sqrt(step[1] ^ 2 + step[2] ^ 2)
      local k = side > 0 and 1 or 2
      if side ~= 0 and (not ways[k] or reached > ways[k].reached) then ways[k] = { x = x, y = y, reached = reached } end
    end
  end
  if not (ways[1] and ways[2]) then return false end
  local went = false
  for n, m in ipairs(shooters) do
    local way = ways[n % 2 + 1]
    went = lead(m, "parts", way.x, way.y) or went
  end
  return went
end

-- whom of them he walks at: the nearest of those who lie on his way
local function chased(inside, coming)
  local by = {}
  for _, foe in ipairs(coming) do
    local best, least
    for _, m in ipairs(inside) do
      local far = distance(foe.x, foe.y, m.x, m.y)
      if (far <= 2 or towards(foe, m.x, m.y) > 0.9) and (not least or far < least) then best, least = m, far end
    end
    for _, m in ipairs(best and inside or {}) do
      if distance(m.x, m.y, best.x, best.y) <= 1.5 then
        by[m.nr] = by[m.nr] or {}
        by[m.nr][#by[m.nr] + 1] = foe
      end
    end
  end
  return by
end

-- the runner goes to where all of them are farthest from him, and not so far from his mates that they cannot shoot any more
local function runs(m, mid, hands)
  local best, most
  for d in ipairs(STEPS) do
    local x, y = walk(m.x, m.y, d)
    local _, far = nearest(hands, x, y)
    if distance(x, y, mid.x, mid.y) <= SEES and (not most or far > most) then best, most = { x, y }, far end
  end
  local _, now = nearest(hands, m.x, m.y)
  return best and most > now and best or nil
end

local function weigh(inside, mid, foes, hers_all, fighters)
  local hands, coming, turned, was_led = {}, {}, 0, false
  for _, foe in ipairs(foes) do
    if DANGER[foe.kind] and not THROWS[foe.kind] then
      local straight = towards(foe, mid.x, mid.y)
      hands[#hands + 1] = foe
      if straight > 0.7 or distance(foe.x, foe.y, mid.x, mid.y) <= 2 then coming[#coming + 1] = foe end
      if straight < 0 then turned = turned + 1 end
    end
  end
  for _, m in ipairs(inside) do was_led = was_led or led[m.nr] ~= nil end
  local ours, theirs = worth(inside), worth(foes)
  local strong = ours >= SURE * theirs
  if #coming == 0 and not (was_led and (#foes == 0 or turned > 0)) then return end  -- he stands: so do they
  if strong or #coming == 0 then
    if not was_led then return end
    local went = false
    for _, m in ipairs(inside) do
      local foe = strong and not FAR_SHOT[m.kind] and nearest(foes, m.x, m.y)
      local on = led[m.nr] and led[m.nr].on or { m.x, m.y }
      local at = led[m.nr] and led[m.nr].why == "pushes" and led[m.nr].to
      if foe and distance(foe.x, foe.y, on[1], on[2]) <= SEES then
        if not at then went = lead(m, "pushes", foe.x, foe.y) or went
        elseif not m.walks or distance(at[1], at[2], foe.x, foe.y) > SPREAD then lead(m, "pushes", foe.x, foe.y) end
      else
        release(m, fighters)
      end
    end
    if went then pushed = pushed + 1 end
    return
  end
  for _, m in ipairs(inside) do
    if led[m.nr] and led[m.nr].why ~= "runs" and led[m.nr].why ~= "pushes" and m.walks then return end  -- they are on their way
  end
  local rear = others(hers_all, inside, mid, coming, ours, theirs)
  if rear then
    local went = false
    for _, m in ipairs(inside) do went = lead(m, "falls back", rear.x, rear.y) or went end
    if went then fell_back = fell_back + 1 end
    return
  end
  local shooters, wide, fast = {}, 0, math.huge
  for _, foe in ipairs(coming) do fast = math.min(fast, PACE[foe.kind]) end
  for _, m in ipairs(inside) do
    if (FAR_SHOT[m.kind] or m.kind == 72) and PACE[m.kind] == fast then shooters[#shooters + 1] = m end
  end
  for _, m in ipairs(shooters) do wide = math.max(wide, distance(m.x, m.y, shooters[1].x, shooters[1].y)) end
  if #shooters >= 2 then
    if wide < 2 * SPREAD then
      if part(shooters, mid, coming) then split = split + 1 return end
    else
      local by, x, y, still = chased(shooters, coming), 0, 0, 0
      for _, m in ipairs(shooters) do
        if not by[m.nr] then x, y, still = x + m.x, y + m.y, still + 1 end
      end
      local mates = still > 0 and { x = x / still, y = y / still } or mid
      for _, m in ipairs(shooters) do
        local _, far = nearest(hands, m.x, m.y)
        if far <= (by[m.nr] and RUNS_AT or DANGER[27]) then
          local to = settled(m) and not (m.walks and led[m.nr]) and runs(m, mates, hands)
          if to then lead(m, "runs", to[1], to[2]) end
        elseif not m.walks then
          lead(m, "shoots", m.x, m.y)
        end
      end
      return
    end
  end
  for _, m in ipairs(inside) do
    if not (FAR_SHOT[m.kind] and PACE[m.kind] < fast) then lead(m, "closes up", mid.x, mid.y) end
  end
end

local function skirmish(mine, fighters, tick)
  follow(fighters, tick)
  local his, hers_all, known, bands = {}, {}, {}, {}
  for _, foe in ipairs(fighters) do put(his, foe) end
  for _, one in ipairs(mine) do put(hers_all, one) known[one.nr] = one.uid end
  for nr, one in pairs(led) do if known[nr] ~= one.uid then led[nr] = nil end end
  for _, one in ipairs(mine) do
    local his_band = led[one.nr] and led[one.nr].band
    if his_band then
      bands[his_band] = bands[his_band] or {}
      bands[his_band][#bands[his_band] + 1] = one
    end
  end
  local done, weighed, first = {}, 0, group_turn
  for n = 1, #mine do
    local at = (first + n - 1) % #mine + 1
    local seed = mine[at]
    if not done[seed.nr] and (led[seed.nr] or #around(his, seed.x, seed.y, SEES) > 0) then
      local inside, those = {}, around(hers_all, seed.x, seed.y, GROUP)
      local old = led[seed.nr] and led[seed.nr].band
      if not old then band_last = band_last + 1 end
      band = old or band_last
      for _, one in ipairs(old and bands[old] or {}) do those[#those + 1] = one end
      for _, one in ipairs(those) do
        local m = not done[one.nr] and man(one.nr)
        local told = led[one.nr]
        if m and told and m.walks and (m.to_x ~= told.to[1] or m.to_y ~= told.to[2]) then led[one.nr], told = nil, nil end  -- her brain has called him
        if not m and told and not done[one.nr] then led[one.nr] = nil end
        if m and not m.fights and (told or away[one.nr] or not m.walks) and int(LOGIC + m.tile * 4) & SHUT == 0 then
          m.nr = one.nr
          inside[#inside + 1] = m
        end
        done[one.nr] = true
      end
      local mid = inside[1]
      if mid then
        local x, y = 0, 0
        for _, m in ipairs(inside) do x, y = x + m.x / #inside, y + m.y / #inside end
        mid = nearest(inside, x, y)
        local keep = keep_of(mid.owner)
        if not keep or math.max(math.abs(keep.x - mid.x), math.abs(keep.y - mid.y)) > HOME then
          weigh(inside, mid, around(his, mid.x, mid.y, SEES), hers_all, his)
          weighed, group_turn = weighed + 1, at
          if weighed == GROUPS then return end
        else
          for _, m in ipairs(inside) do led[m.nr] = nil end
        end
      end
    end
  end
end

local function keep_clear()
  if int(VIEW) ~= MATCH or not ALONE[int(GAME_MODE)] or next(hers) == nil then
    away, seat, led, trail = {}, {}, {}, {}
    return
  end
  local teams, foes, mine, friends, fighters = places(TEAMS), {}, {}, {}, {}
  local any = next(burning) ~= nil or next(away) ~= nil
  local units = int(UNITS_STATE)
  if units < 0 or units > 2500 then units = 0 end
  for nr = 1, units do
    local at = UNITS + nr * UNIT_SIZE
    local state, kind, owner, uid = unpack("<I2I2xxxxxxI2I4", core.readString(at + 0x8C, 16))
    if state ~= 0 and state ~= 12 and owner >= 1 and owner <= 8 then
      if hers[owner] and STEPS_ASIDE[kind] ~= nil then
        local x, y = unpack("<i2i2", core.readString(at + 0xC4, 4))
        local here = square(x, y)
        mine[#mine + 1] = { nr = nr, x = x, y = y, kind = kind, uid = uid }
        friends[here] = (friends[here] or 0) + 1
      elseif WORTH[kind] then
        local her_foe = false
        for place in pairs(hers) do her_foe = her_foe or teams[place + 1] ~= teams[owner + 1] end
        if her_foe then
          local x, y = unpack("<i2i2", core.readString(at + 0xC4, 4))
          local far, foe = (DANGER[kind] or -CLEAR) + CLEAR, { nr = nr, x = x, y = y, kind = kind, uid = uid, far = DANGER[kind] }
          fighters[#fighters + 1] = foe
          any = true
          for sx = (x - far) // SQUARE, far > 0 and (x + far) // SQUARE or -1 do
            for sy = (y - far) // SQUARE, (y + far) // SQUARE do
              local here = sy << 16 | sx
              foes[here] = foes[here] or {}
              foes[here][#foes[here] + 1] = foe
            end
          end
        end
      end
    end
  end
  if not any then
    led, trail = {}, {}
    return
  end
  skirmish(mine, fighters, int(TICK))
  local looked, first = 0, turn
  for n = 1, #mine do
    local at = (first + n - 1) % #mine + 1
    local nr, x, y = mine[at].nr, mine[at].x, mine[at].y
    if led[nr] and burning[y << 16 | x] then led[nr] = nil end  -- out of a fire everybody goes by himself
    local his = away[nr]
    if not aside[nr] and not led[nr] and (his or burning[y << 16 | x] or foes[square(x, y)]) then
      local m = man(nr)
      if his and (not m or m.uid ~= his.uid or (m.walks and (m.to_x ~= his.to[1] or m.to_y ~= his.to[2]))) then
        away[nr], his = nil, nil  -- he is gone, attacks, or has heard another order
      end
      if m and not m.fights and (not m.walks or (m.step >= 4 and m.tile == tile_number(m.x, m.y))) then
        local shoots, stands = STEPS_ASIDE[m.kind], his ~= nil or not m.walks
        local deep, near = danger(foes, m.kind, stands, m.x, m.y, his and CLEAR or 0)
        local goes = deep > 0 and (shoots or stands)
        if goes and not shoots and near > 0 and not burning[m.y << 16 | m.x] then
          local keep = keep_of(m.owner)
          goes = near >= (friends[square(m.x, m.y)] or 0)
          if keep and math.max(math.abs(keep.x - m.x), math.abs(keep.y - m.y)) <= HOME then goes = false end
        end
        if goes and int(LOGIC + m.tile * 4) & SHUT == 0 then
          local to = nil
          if not (his and m.walks) and looked < AT_ONCE then
            looked, turn = looked + 1, at
            to = refuge(foes, m)
          end
          if to then
            away[nr] = { uid = m.uid, to = to, on = his and his.on or { m.walks and m.to_x or m.x, m.walks and m.to_y or m.y } }
            core.writeInteger(NO_CLIMBING, 1)
            go(nr, to[1], to[2])
            cleared = cleared + 1
          end
        elseif his and not m.walks and danger(foes, m.kind, true, his.on[1], his.on[2], CLEAR) == 0 then
          if m.x ~= his.on[1] or m.y ~= his.on[2] then go(nr, his.on[1], his.on[2]) end
          away[nr] = nil
        end
      end
    end
  end
  for nr, his in pairs(away) do
    if unpack("<I4", core.readString(UNITS + nr * UNIT_SIZE + 0x98, 4)) ~= his.uid then away[nr] = nil end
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
  text = ('{"write":%d,"cost":{"n":%d,"last":%d,"max":%d,"sum":%d,"read":%d,"reflex":%d},%s,"written":%d}')
    :format(number, cost.n, cost.last, cost.max, cost.sum, cost.read, cost.reflex or 0, text, number)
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
    local began = type(os) == "table" and os.clock and os.clock()
    if not pcall(sidestep) then dodge_failed = dodge_failed + 1 end
    if not pcall(keep_clear) then clear_failed = clear_failed + 1 end
    if began then cost.reflex = (cost.reflex or 0) + math.floor((os.clock() - began) * 1000000) end
  end
  -- every game tick, and whenever the screen changes while the tick stands: after a saved game was loaded, the one view
  -- of that tick still said "main menu" and no other followed while the game was held (measured 23.12.2026, shc pruefe)
  if t == lastTick and v == lastView then return end
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  local ok, text = pcall(snapshot, t)
  if not ok then return end
  local t1 = clock and clock() or 0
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
    local us = math.floor((clock() - t0) * 1000000)
    cost.n = cost.n + 1; cost.last = us; cost.sum = cost.sum + us
    cost.read = cost.read + math.floor((t1 - t0) * 1000000)
    if us > cost.max then cost.max = us end
  end
end

return M
