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
local TRACK       = "ucp/villagestudio/track.txt"  -- what everybody on the map did, tick by tick (track); for the record only
local WAKE        = "ucp/villagestudio/eye.wake"  -- an empty file, eye.wake0 or eye.wake1 in turn
local RING      = 32            -- how many files eye.all has (everything), eye.json says it too.  # source: measured 02.01.2027 with the biggest saved match (981 units): no tick of 1,700 missing at twice the game's pace
local ROOM        = 1 << 16     -- # source: bytes, more than any view: the last one of the match of 30.12.2026 (392 unit places, 259 building places) has 3,644
local MAP_NAME    = 0x01A22F9C  -- # source: symbols.json DAT_MapName (GameSynchronyState.mapName, char[1000]); read "The Valley" 21.12.2026
local VIEW        = 0x01FE7D1C  -- # source: logik.lua "GameCore liegt bei 0x01FE7D10 ... +0x0C currentMenuViewType"; the bridge's state answer reads the same address
-- the screens of a running match: the build menu, and the menu of a building or of the reports, which is there as long as somebody has
-- clicked on one; the game goes on behind it.  # source: OpenSHC GameCore::getAreWeInAInGameMenu 0x0046BB60 (without 12, the map editor)
local MATCH       = 14          -- # source: MenuViewType.hpp MVT_BUILD_MENU
local MATCHES     = { [MATCH] = true, [16] = true }  -- # source: MenuViewType.hpp MVT_BUILDING_AND_STATUS_MENU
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
local STRIKER     = 0x436       -- # source: Unit.hpp lastAttackerUnitID - whose arrow or blow hit him last; 0 after a flame of another player's (processEntityDamageToUnit, processUnitAttackOtherUnit, processFireDamageToUnit)
local FOE         = 0x400       -- # source: Unit.hpp lastEncounteredEnemyPlayerID - whose man, arrow or flame that was
local BURNT       = 0x442       -- # source: Unit.hpp killedByFire - 1 when a flame took his last health
local PLAN        = 0xFA        -- # source: Unit.hpp currentIndexInPathPlan, totalSizeOfPathPlan (short each), then the steps, two to a byte (traceAndCommitPathPlan)
local LONGEST     = 800         -- # source: ai/brain/ways.py LONGEST - a planned way has no more steps
local HEIGHTS     = 0x01D32C38  -- # source: logik.lua HOEHE, a byte per tile; on a wall what it still withstands
local TILES       = 80400       -- # source: the game's map, 400 rows in a diamond (ai/brain/ways.py row)
local PIECE       = 1005        -- # source: own choice SAI 31.12.2026, tiles - so much of the map is looked over in one tick: all of it in 80 ticks
local PLAIN       = ~(0x4 | 0x40 | 0x2000 | 0x8000 | 0x40000)  -- # source: Logic1.hpp - every bit of a tile but those for its look (plain ground, tree variation, texture, pebbles) and an unnamed one
local HOUSES      = 32          -- # source: own choice SAI 31.12.2026 - so many buildings are looked over in one tick
local TURNS       = 4           -- # source: own choice SAI 31.12.2026, ticks - what a fighter does is looked at once in so many; his health at every one
local OTHERS      = 8           -- # source: own choice SAI 31.12.2026, ticks - the health of who does not fight is looked at once in so many
local HEALTH      = 0x3C8       -- # source: logik.lua E_LEBEN, int
local SHEET       = 200         -- # source: own choice SAI 31.12.2026, lines - so many go into the file at once
-- who fights, and whose state and order are followed: soldiers, siege engines and lords. source: UnitType.hpp
local FIGHTS = { [22] = true, [23] = true, [24] = true, [25] = true, [26] = true, [27] = true, [28] = true, [29] = true, [30] = true,
  [37] = true, [39] = true, [40] = true, [41] = true, [55] = true, [58] = true, [59] = true, [60] = true, [61] = true, [70] = true,
  [71] = true, [72] = true, [73] = true, [74] = true, [75] = true, [76] = true, [77] = true }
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
local track_failed = 0  -- how often track broke off with an error; every view shows it
local clear_failed = 0  -- how often keep_clear broke off with an error; every view shows it
local kept = 0  -- how often the eye has put a human entry back since the game started; every view shows it
-- what the eye costs the game, by os.clock in the game itself: all of a view, and of that the reading alone
local cost = { n = 0, last = 0, max = 0, sum = 0, read = 0 }

local function int(a) return core.readInteger(a) or 0 end
local unpack = string.unpack
-- Single perf/cache table (1 local slot out of Lua's 200-local limit):
-- pre-localized stdlib helpers, reusable flat buffers, bulk-read blob sharing between look_over()/counted()/tell_everything(),
-- zero-syscall seat-memory signature cache, map-name escape cache, and optional eye_quiet/eye_cadence knobs.
local PERF = {
  sfmt = string.format,
  srep = string.rep,
  sbyte = string.byte,
  tconcat = table.concat,
  mfloor = math.floor,
  mmax = math.max,
  mmin = math.min,
  goodsFmt = "<" .. ("i4"):rep(24),
  livingHeadFmt = "<i4xxxxxxxxi4xxxxi4",
  moodTailFmt = "<i4xxxxi4i4",
  mood3Fmt = "<i4i4i4",
  pairKey = {},
  uCounts = {},
  uKeys = {},
  uText = {},
  bCounts = {},
  bKeys = {},
  bText = {},
  unitBlob = nil,
  unitBlobCount = 0,
  unitsDirty = false,
  bldBlob = nil,
  bldBlobCount = 0,
  mapRaw = nil,
  mapEscaped = "",
  seatAi = { 0, 0, 0, 0, 0, 0, 0, 0 },
  seatEntry = { 0, 0, 0, 0, 0, 0, 0, 0 },
  seatKind = { 0, 0, 0, 0, 0, 0, 0, 0 },
  curAi = { 0, 0, 0, 0, 0, 0, 0, 0 },
  curEntry = { 0, 0, 0, 0, 0, 0, 0, 0 },
  curKind = { 0, 0, 0, 0, 0, 0, 0, 0 },
  seatInMatch = false,
  seatProbed = false,
  seatProbeTick = -1,
  seatProbeClock = -1,
  seatProbeEvery = 50,
  seatProbeSeconds = 2.0,
  seatSnapEntries = nil,
  seatSnapComputers = nil,
  seatSnapValid = false,
  knobsChecked = false,
  quietNoScene = false,
  quietNoWake = false,
  cadence = 1,
  lastSeed = nil,
  lastKept = 0,
  allRoom = 1 << 21,
  emptyPlayerTail = nil,
}

-- The game's thread stands still while the eye reads and writes. Until 30.12.2026 it asked for every number by itself, and
-- that was about as dear as the file (belege/2026-12-30_ruckeln). Now one call takes a whole piece of the game's memory as
-- text (UCP's readString with a length, lua_pushlstring), and one more takes the numbers out of it.

-- the numbers of a place in one piece of PlayerData: how to take them out, and how to write them down
local function piece(names)
  local order, all = {}, {}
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
    for n = 1, f.n do all[#all + 1] = f.n == 1 and f.name or f.name .. n end
  end
  return { from = order[1].from, size = at - order[1].from, form = table.concat(form), text = table.concat(text, ","), names = all }
end

-- the same for a record of the game's lists: where in it which numbers stand
local function cut(fields)
  local at, form = fields[1][1], { "<" }
  for _, f in ipairs(fields) do
    form[#form + 1] = ("x"):rep(f[1] - at) .. f[2]
    at = f[1] + string.packsize("<" .. f[2])
  end
  return { from = fields[1][1], size = at - fields[1][1], form = table.concat(form) }
end

local LIVING = piece({ "popularity", "peasant_clock", "housing", "goods", "army" })
local MOOD = piece({ "weeks_without_food", "pop_ale", "pop_religion", "pop_fear", "fear_level", "pop_tax", "pop_food",
  "pop_crowding", "population", "tax_level", "rations", "pop_fair", "ai_type" })
-- human_entry 1: a human steers the place (or SamurAI from outside), -1: nobody does; current_ai: the computer player the
-- lobby put there, 0 for none; team: players with the same number are allies; every player sees the teams in the lobby
local PLACE = '{"slot":%d,"human_entry":%d,"current_ai":%d,"team":%d,' .. LIVING.text .. ","
local PLACES = "<" .. ("i4"):rep(9)
-- of a unit: whether it is there, its kind; its owner, its mark; its tile; the tile it walks to
local WHO = cut({ { 0x8C, "I2I2" }, { 0x96, "I2I4" }, { 0xC4, "i2i2" }, { 0xEC, "i2i2" } })  -- # source: Unit.hpp
-- of a unit: whether it dies; its state; the building it is sent at; whom it strikes; its order, the unit it is sent at and that one's
-- mark; how many strike at it; its health
local DEED = cut({ { 0x2A0, "i2" }, { 0x2C0, "i2" }, { 0x336, "i2" }, { 0x33E, "i2" }, { 0x39C, "i2i2i4" }, { 0x3AE, "i2" }, { 0x3C8, "i4" } })  -- # source: Unit.hpp; logik.lua, the list of units
-- of a building: whether it stands, its kind; its owner, its mark; its corner; its health
local HOUSE = cut({ { 208, "I2I2" }, { 214, "I2I4" }, { 0xEE, "i2i2" }, { 0x10C, "i2" } })  -- # source: logik.lua G_ZUSTAND, G_LEBEN and the list of buildings, less the 20 bytes its base lies before BUILDINGS
local ON_FIRE = 0x2BE  -- # source: logik.lua, the list of buildings ("feuer"), less the same 20 bytes

-- Precompute exact empty-slot JSON tail from LIVING + MOOD specs (DRY, 100% schema-identical).
do
  local zLiving, zMood = {}, {}
  for i = 1, #LIVING.names do zLiving[i] = 0 end
  for i = 1, #MOOD.names do zMood[i] = 0 end
  PERF.emptyPlayerTail = LIVING.text:format(table.unpack(zLiving)) .. "," .. MOOD.text:format(table.unpack(zMood))
end

local function places(address) return { unpack(PLACES, core.readString(address, 9 * 4)) } end

-- Direct-offset unpack for LIVING and MOOD (avoids Lua 5.4 string.unpack scanning ~1,650 "x" padding chars per player).
-- Offsets match P and GOODS definitions above (LIVING.from = 96, MOOD.from = 8356).
local function unpack_living(blob)
  local pop, clk, house = unpack(PERF.livingHeadFmt, blob, 1)
  local g1, g2, g3, g4, g5, g6, g7, g8, g9, g10, g11, g12, g13, g14, g15, g16, g17, g18, g19, g20, g21, g22, g23, g24 =
    unpack(PERF.goodsFmt, blob, (GOODS + 4) - LIVING.from + 1)
  local army = unpack("<i4", blob, P.army - LIVING.from + 1)
  return pop, clk, house, g1, g2, g3, g4, g5, g6, g7, g8, g9, g10, g11, g12, g13, g14, g15, g16, g17, g18, g19, g20, g21, g22, g23, g24, army
end

local function unpack_mood(blob)
  local wnf = unpack("<i4", blob, 1)
  local ale, rel, pfear = unpack(PERF.mood3Fmt, blob, P.pop_ale - MOOD.from + 1)
  local flvl = unpack("<i4", blob, P.fear_level - MOOD.from + 1)
  local ptax, pfood, pcrowd = unpack(PERF.mood3Fmt, blob, P.pop_tax - MOOD.from + 1)
  local popn, taxl, rat = unpack(PERF.moodTailFmt, blob, P.population - MOOD.from + 1)
  local pfair = unpack("<i4", blob, P.pop_fair - MOOD.from + 1)
  local aitype = unpack("<i4", blob, P.ai_type - MOOD.from + 1)
  return wnf, ale, rel, pfear, flvl, ptax, pfood, pcrowd, popn, taxl, rat, pfair, aitype
end

local function player(sp, entries, computers, teams, rs)
  local entry, comp = entries[sp + 1], computers[sp + 1]
  if entry == -1 and comp == 0 then
    local kind = PERF.seatSnapValid and PERF.curKind[sp] or int(PLAYERS + sp * PLAYER_SIZE + P.ai_type)
    if kind == 0 then
      return PERF.sfmt('{"slot":%d,"human_entry":-1,"current_ai":0,"team":%d,%s}', sp, teams[sp + 1], PERF.emptyPlayerTail)
    end
  end
  local base = PLAYERS + sp * PLAYER_SIZE
  local living, mood = rs(base + LIVING.from, LIVING.size), rs(base + MOOD.from, MOOD.size)
  return PLACE:format(sp, entry, comp, teams[sp + 1], unpack_living(living))
    .. MOOD.text:format(unpack_mood(mood)) .. "}"
end

local function pair_label(key)
  local label = PERF.pairKey[key]
  if not label then
    label = PERF.sfmt('"%d:%d":', key >> 16, key & 0xFFFF)
    PERF.pairKey[key] = label
  end
  return label
end

-- how many buildings of each owner and type there are, as text: "owner:type": number. A state of 0 is an empty place, 3 one whose
-- building is destroyed (logik.lua G_ZUSTAND). Reads the building array in ONE contiguous bulk read and shares it with tell_everything().
local function counted(last, rs)
  if last <= 0 then
    PERF.bldBlob, PERF.bldBlobCount = "", 0
    return "{}"
  end
  local blob = rs(BUILDINGS + BUILDING_SIZE, last * BUILDING_SIZE)
  PERF.bldBlob, PERF.bldBlobCount = blob, last
  local counts, keys, text, kCount = PERF.bCounts, PERF.bKeys, PERF.bText, 0
  local sbyte = PERF.sbyte
  local off = 208 + 1
  for _ = 1, last do
    local b0, b1, b2, b3, _, _, o0, o1 = sbyte(blob, off, off + 7)
    off = off + BUILDING_SIZE
    local is = b0 | (b1 << 8)
    if is ~= 0 and is ~= 3 then
      local key = ((o0 | (o1 << 8)) << 16) | (b2 | (b3 << 8))
      local prev = counts[key]
      if prev then
        counts[key] = prev + 1
      else
        kCount = kCount + 1
        keys[kCount] = key
        counts[key] = 1
      end
    end
  end
  if kCount == 0 then return "{}" end
  local tLen = 0
  for i = 1, kCount do
    local key = keys[i]
    local n = counts[key]
    counts[key] = nil
    if i > 1 then tLen = tLen + 1; text[tLen] = "," end
    tLen = tLen + 1; text[tLen] = pair_label(key)
    tLen = tLen + 1; text[tLen] = n
  end
  return "{" .. PERF.tconcat(text, "", 1, tLen) .. "}"
end

-- Everybody on the map, read once a tick in ONE contiguous bulk read for all who ask:
-- the view (folk_count), reflexes (keep_clear / sidestep), the track, and tell_everything() (unitBlob).
local folk = {}         -- the place in the game's list -> who is there: { nr, uid, kind, owner, x, y, to_x, to_y }
local folk_last = 0     -- how far the list goes
local folk_count = "{}" -- how many of each owner and kind, as the view writes it

local function look_over()
  local units = int(UNITS_STATE)
  if units < 0 or units > 2500 then units = 0 end
  PERF.unitsDirty = false
  if units == 0 then
    for nr = 1, folk_last do folk[nr] = nil end
    folk_last = 0
    folk_count = "{}"
    PERF.unitBlob, PERF.unitBlobCount = "", 0
    return
  end
  local rs = core.readString
  local blob = rs(UNITS + UNIT_SIZE, units * UNIT_SIZE)
  PERF.unitBlob, PERF.unitBlobCount = blob, units
  local counts, keys, text, kCount = PERF.uCounts, PERF.uKeys, PERF.uText, 0
  local sbyte = PERF.sbyte
  local needFolk = next(hers) ~= nil
  local off = WHO.from + 1
  if needFolk then
    for nr = 1, units do
      local b0, b1, b2, b3 = sbyte(blob, off, off + 3)
      local is = b0 | (b1 << 8)
      local one = folk[nr]
      if is ~= 0 and is ~= 12 then
        local kind = b2 | (b3 << 8)
        local owner, uid = unpack("<I2I4", blob, off + 10)
        local x, y = unpack("<i2i2", blob, off + 56)
        local to_x, to_y = unpack("<i2i2", blob, off + 96)
        local key = (owner << 16) | kind
        local prev = counts[key]
        if prev then
          counts[key] = prev + 1
        else
          kCount = kCount + 1
          keys[kCount] = key
          counts[key] = 1
        end
        if not one then
          one = { nr = nr }
          folk[nr] = one
        end
        one.uid, one.kind, one.owner, one.x, one.y, one.to_x, one.to_y = uid, kind, owner, x, y, to_x, to_y
      elseif one then
        folk[nr] = nil
      end
      off = off + UNIT_SIZE
    end
    for nr = units + 1, folk_last do folk[nr] = nil end
  else
    if next(folk) ~= nil then folk = {} end
    for _ = 1, units do
      local b0, b1, b2, b3 = sbyte(blob, off, off + 3)
      local is = b0 | (b1 << 8)
      if is ~= 0 and is ~= 12 then
        local o0, o1 = sbyte(blob, off + 10, off + 11)
        local key = ((o0 | (o1 << 8)) << 16) | (b2 | (b3 << 8))
        local prev = counts[key]
        if prev then
          counts[key] = prev + 1
        else
          kCount = kCount + 1
          keys[kCount] = key
          counts[key] = 1
        end
      end
      off = off + UNIT_SIZE
    end
  end
  folk_last = units
  if kCount == 0 then
    folk_count = "{}"
    return
  end
  local tLen = 0
  for i = 1, kCount do
    local key = keys[i]
    local n = counts[key]
    counts[key] = nil
    if i > 1 then tLen = tLen + 1; text[tLen] = "," end
    tLen = tLen + 1; text[tLen] = pair_label(key)
    tLen = tLen + 1; text[tLen] = n
  end
  folk_count = "{" .. PERF.tconcat(text, "", 1, tLen) .. "}"
end

-- the map's name for the file. The game holds text with one byte per letter (Windows-1252), a zero at its end. A byte above
-- 127 is written as the letter of that number, so the file stays valid JSON whatever a map is called; control letters,
-- quotes and backslashes are left out
local function map_name(rs)
  local raw = rs(MAP_NAME, 64)
  if raw == PERF.mapRaw then return PERF.mapEscaped end
  local name = raw:match("^%Z*")
  local escaped = (name:gsub('[%c"\\\127-\255]', function(c) return c:byte() >= 128 and ("\\u%04x"):format(c:byte()) or "" end))
  PERF.mapRaw, PERF.mapEscaped = raw, escaped
  return escaped
end

local function snapshot(tick, view, seed)
  local rs = core.readString
  local entries = PERF.seatSnapValid and PERF.seatSnapEntries or places(FULL_ID)
  local computers = PERF.seatSnapValid and PERF.seatSnapComputers or places(CURRENT_AI)
  local teams = places(TEAMS)
  local players = {}
  for sp = 1, 8 do players[sp] = player(sp, entries, computers, teams, rs) end
  local buildings = int(BUILDING_COUNT)
  if buildings < 0 or buildings > 2000 then buildings = 0 end
  local week, month, year = unpack(PERF.mood3Fmt, rs(WEEK, 12))
  return ('"tick":%d,"view":%d,"map":"%s","seed":%d,"week":%d,"month":%d,"year":%d,"max_units":%d,"building_slots":%d,"seats_kept":%d,"dodged":%d,"dodge_failed":%d,"cleared":%d,"clear_failed":%d,"fell_back":%d,"split":%d,"pushed":%d,"track_failed":%d,'
    .. '"players":[%s],"units":%s,"buildings":%s'):format(tick, view or int(VIEW), map_name(rs), seed or int(SEED), week, month, year, folk_last, buildings, kept, dodged, dodge_failed, cleared, clear_failed, fell_back, split, pushed, track_failed,
      PERF.tconcat(players, ","), folk_count, counted(buildings, rs))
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

local function keep_seats(t, view)
  PERF.seatSnapValid = false
  if not MATCHES[view or int(VIEW)] then
    PERF.seatInMatch = false
    PERF.seatProbed = false
    return
  end
  local computers, entries = places(CURRENT_AI), places(FULL_ID)
  local curAi, curEntry, curKind = PERF.curAi, PERF.curEntry, PERF.curKind
  local seatAi, seatEntry, seatKind = PERF.seatAi, PERF.seatEntry, PERF.seatKind
  local look, changed = false, false
  for sp = 1, 8 do
    local ai, entry = computers[sp + 1] or 0, entries[sp + 1] or 0
    local kind = int(PLAYERS + sp * PLAYER_SIZE + P.ai_type)
    curAi[sp], curEntry[sp], curKind[sp] = ai, entry, kind
    if ai ~= seatAi[sp] or entry ~= seatEntry[sp] or kind ~= seatKind[sp] then
      changed = true
    end
    if ai >= 1 and ai <= COMPUTER_PLAYERS and (kind == ai + 1 or kind == 0) and (entry == -1 or kind == 0) then
      look = true
    end
  end
  PERF.seatSnapEntries, PERF.seatSnapComputers, PERF.seatSnapValid = entries, computers, true
  local entered = not PERF.seatInMatch
  PERF.seatInMatch = true
  local prevHers = hers
  hers = {}
  if not look then
    if changed then
      for sp = 1, 8 do seatAi[sp], seatEntry[sp], seatKind[sp] = curAi[sp], curEntry[sp], curKind[sp] end
    end
    PERF.seatProbed = false
    return
  end
  -- Zero-syscall fast path: skip probing seats.txt when seat memory is unchanged within both tick and wall-clock windows
  local nowTick = t or int(TICK)
  local clockFn = type(os) == "table" and os.clock or nil
  local nowClock = clockFn and clockFn() or 0
  local wallDue = clockFn ~= nil
    and (PERF.seatProbeClock < 0 or nowClock < PERF.seatProbeClock or (nowClock - PERF.seatProbeClock) >= PERF.seatProbeSeconds)
  if not entered and PERF.seatProbed and not changed and not wallDue
    and nowTick >= PERF.seatProbeTick and (nowTick - PERF.seatProbeTick) < PERF.seatProbeEvery then
    hers = prevHers
    return
  end
  PERF.seatProbed = true
  PERF.seatProbeTick = nowTick
  PERF.seatProbeClock = nowClock
  local text = order() or ""
  local named_by_her = hers  -- the computer places a running starter's order names
  for place, kind in text:gmatch("([%*%d]+):([%*%d]+)") do
    local named, wanted = tonumber(place), tonumber(kind)
    local first, last = named, named
    if place == "*" and wanted then first, last = 1, 8 end   -- every place of that kind
    if first and first >= 1 and last <= 8 and (wanted or kind == "*") then
      for sp = first, last do
        local ai, k = curAi[sp], curKind[sp]
        if ai >= 1 and ai <= COMPUTER_PLAYERS and (k == ai + 1 or k == 0) and (ai == wanted or (named and kind == "*")) then
          named_by_her[sp] = true
          if curEntry[sp] == -1 then
            core.writeInteger(FULL_ID + sp * 4, 1)
            curEntry[sp] = 1
            entries[sp + 1] = 1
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
    local ai, k, entry = curAi[sp], curKind[sp], curEntry[sp]
    if ai >= 1 and ai <= COMPUTER_PLAYERS and not named_by_her[sp] and k == 0 and (entry == -1 or entry == 1) then
      core.writeInteger(PLAYERS + sp * PLAYER_SIZE + P.ai_type, ai + 1)
      curKind[sp] = ai + 1
      if entry == 1 then
        core.writeInteger(FULL_ID + sp * 4, -1)
        curEntry[sp] = -1
        entries[sp + 1] = -1
      end
    end
    seatAi[sp], seatEntry[sp], seatKind[sp] = curAi[sp], curEntry[sp], curKind[sp]
  end
end

-- The track (31.12.2026): what everybody on the map did, tick by tick, so that a match can be put together again from it and nobody
-- falls without a cause that is known. Until then a match told of its men by lists of all units, and in a fight those lay hundreds of ticks
-- apart: of 499 who fell against a Saladin the cause was proven for 170 (belege/2026-12-31_stufe1). For the record alone: nothing of it
-- goes to her brain, for it holds what no player sees. Only what changes is written, a line for each, numbers divided by blanks:
--   begin seed tick names     from here on, with everybody and everything that is there; names: the numbers of a place (c), in their order
--   t tick                    all lines after it belong to this tick
--   n nr uid owner kind x y health   somebody new, or somebody who has become somebody else
--   x nr                      he is gone
--   s nr*8+d ...              everybody who came to the next tile, d the direction (STEPS from 0)
--   j nr x y                  he came to a tile that is not beside the last one
--   g nr x y                  he walks to another tile now
--   r nr at steps plan        the way the game has planned for a fighter of hers: at which step he is, how many it has, and all of them, two
--                             directions to a byte, the low half first
--   w nr why x y              the eye has sent him there by itself (sidestep, keep_clear, skirmish), and why
--   a nr state                a fighter's state (UnitState.hpp)
--   o nr order unit uid house victim   a fighter's order: at whom or what he is sent, and whom he strikes
--   h nr health striker place by fire  his health; who struck him last and whose man that is (0 a flame), how many strike at him; fire 1 his
--                             tile burns, 2 a flame killed him
--   p nr uid owner kind shooter x y tx ty   something flies from here to there (tiles)      q nr   it has come down
--   f x y                     this tile burns now                                           e x y  it burns no more
--   b nr uid owner kind x y health     a building      d nr health   its health      u nr 0|1   it burns      v nr   it is gone
--   c place n:number ...      the gold, goods, popularity ... of a place, whatever is another number than before
--   k tile steps what high    a piece of the map as it was first: the steps off each tile, what it is, how high it lies
--   m tile steps what high    a tile that has changed
local on = false     -- whether it is written
local sheet = {}     -- lines that are not in the file yet
local pad = io.open(TRACK, "wb")  -- the file, emptied as the game starts: whoever reads on in it never meets what an earlier run left
local now_at, said_at = 0, nil  -- the tick that runs, and the one the last line belongs to

local function say(line)
  if not on then return end
  if said_at ~= now_at then
    sheet[#sheet + 1] = "t " .. now_at
    said_at = now_at
  end
  sheet[#sheet + 1] = line
end

local function hand_in()
  if #sheet == 0 then return end
  pad = pad or io.open(TRACK, "wb")
  if pad then
    pad:write(table.concat(sheet, "\n"), "\n")
    pad:flush()
  end
  sheet = {}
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
local ablaze = {}    -- the tiles that burn now, alone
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

local function go(nr, x, y, why)
  say(("w %d %s %d %d"):format(nr, why, x, y))
  set_goal = set_goal or core.exposeCode(SET_GOAL, 5, 1)
  local taken = set_goal(UNITS_STATE, nr, x, y, 0)
  PERF.unitsDirty = true
  core.writeInteger(NO_CLIMBING, 0)  -- the game does so itself on every way out of it that was read
  return taken
end

local function sidestep(view)
  if next(hers) == nil or not MATCHES[view or int(VIEW)] or not ALONE[int(GAME_MODE)] then
    if next(flying) ~= nil then flying = {} end
    if next(aside) ~= nil then aside = {} end
    if next(burning) ~= nil then burning = {} end
    if next(ablaze) ~= nil then ablaze = {} end
    return
  end
  local many = math.max(0, math.min(int(ENTITY_COUNT), MOST_FLYING))
  local list = many > 0 and core.readString(ENTITIES + ENTITY_SIZE, many * ENTITY_SIZE) or ""
  local teams, new, now = nil, {}, {}
  burning, ablaze = {}, {}
  for i = 1, many do
    local at = (i - 1) * ENTITY_SIZE + 1
    local state, kind = unpack("<I2I2", list, at + 0x28)
    if state ~= 0 and state ~= 3 and kind == BURNS then
      local x, y = unpack("<i2i2", list, at + 0x38)
      x, y = x // 8, y // 8
      ablaze[y << 16 | x] = true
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
    for nr = 1, folk_last do
      local one = folk[nr]
      if one and hers[one.owner] and STEPS_ASIDE[one.kind] ~= nil and not aside[nr] then
        local m = man(nr)
        if m and not m.fights and (m.walks or not STEPS_ASIDE[one.kind]) then
          for _, shot in ipairs(new) do
            if shot.team ~= teams[one.owner + 1] and meets(shot, m) then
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
          go(nr, his.to[1], his.to[2], "aside")
          dodged = dodged + 1
        end
        if not his.on then aside[nr] = nil end
      end
    elseif m.walks and (m.to_x ~= his.to[1] or m.to_y ~= his.to[2]) then
      aside[nr] = nil  -- he has heard another order
    elseif settled and (not m.walks or (m.x == his.to[1] and m.y == his.to[2])) then
      go(nr, his.on[1], his.on[2], "on")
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
  if m.x == x and m.y == y and not m.walks then
    say(("w %d %s %d %d"):format(m.nr, why:gsub(" ", "_"), x, y))
    return false
  end
  core.writeInteger(NO_CLIMBING, 1)
  go(m.nr, x, y, (why:gsub(" ", "_")))
  return true
end

local function release(m, fighters)
  local his = led[m.nr]
  if not his or not settled(m) or #around(fighters, his.on[1], his.on[2], SEES) > 0 then return end
  led[m.nr] = nil
  if m.x ~= his.on[1] or m.y ~= his.on[2] then go(m.nr, his.on[1], his.on[2], "back") end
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

local function keep_clear(t, view)
  if next(hers) == nil or not MATCHES[view or int(VIEW)] or not ALONE[int(GAME_MODE)] then
    if next(away) ~= nil then away = {} end
    if next(seat) ~= nil then seat = {} end
    if next(led) ~= nil then led = {} end
    if next(trail) ~= nil then trail = {} end
    return
  end
  local teams, foes, mine, friends, fighters, asked = places(TEAMS), {}, {}, {}, {}, {}
  -- the squares somebody of hers stands in, comes to in one go or goes back to: nobody asks for another one
  local function ask(x, y)
    if asked[square(x, y)] then return end
    for sx = x // SQUARE - 1, x // SQUARE + 1 do
      for sy = y // SQUARE - 1, y // SQUARE + 1 do asked[sy << 16 | sx] = asked[sy << 16 | sx] or false end
    end
    asked[square(x, y)] = true
  end
  local any = next(burning) ~= nil or next(away) ~= nil
  for nr = 1, folk_last do
    local one = folk[nr]
    local kind, owner = one and one.kind, one and one.owner or 0
    if owner >= 1 and owner <= 8 then
      if hers[owner] and STEPS_ASIDE[kind] ~= nil then
        local here = square(one.x, one.y)
        mine[#mine + 1] = one
        friends[here] = (friends[here] or 0) + 1
        ask(one.x, one.y)
      elseif WORTH[kind] then
        local her_foe = false
        for place in pairs(hers) do her_foe = her_foe or teams[place + 1] ~= teams[owner + 1] end
        if her_foe then
          one.far = DANGER[kind]
          fighters[#fighters + 1] = one
          any = true
        end
      end
    end
  end
  if not any then
    led, trail = {}, {}
    return
  end
  for _, his in pairs(away) do ask(his.on[1], his.on[2]) end
  for _, foe in ipairs(fighters) do
    local x, y, far = foe.x, foe.y, (foe.far or -CLEAR) + CLEAR
    for sx = (x - far) // SQUARE, far > 0 and (x + far) // SQUARE or -1 do
      for sy = (y - far) // SQUARE, (y + far) // SQUARE do
        local here = sy << 16 | sx
        if asked[here] ~= nil then
          foes[here] = foes[here] or {}
          foes[here][#foes[here] + 1] = foe
        end
      end
    end
  end
  skirmish(mine, fighters, t or int(TICK))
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
            go(nr, to[1], to[2], burning[m.y << 16 | m.x] and "out_of_fire" or "clear")
            cleared = cleared + 1
          end
        elseif his and not m.walks and danger(foes, m.kind, true, his.on[1], his.on[2], CLEAR) == 0 then
          if m.x ~= his.on[1] or m.y ~= his.on[2] then go(nr, his.on[1], his.on[2], "back") end
          away[nr] = nil
        end
      end
    end
  end
  for nr, his in pairs(away) do
    if unpack("<I4", core.readString(UNITS + nr * UNIT_SIZE + 0x98, 4)) ~= his.uid then away[nr] = nil end
  end
end

-- What the track says of the world by now: whatever is another now is written, and nothing else (say above lists the lines).
-- In a block of its own, as the next part is: Lua takes no more than 200 locals in one piece, and both parts together had 218.
local track
do
local was = {}       -- a unit's place -> what the track says of whoever is there
local stands = {}    -- a building's place -> what the track says of it
local fires = {}     -- the tiles that burn, as the track says
local shots = {}     -- what flies, as the track says: its place -> its mark
local coffers = {}   -- a place -> its numbers, as the track says
local land = {}      -- where a piece of the map begins -> its steps, what its tiles are, how high they lie; `match`: the match it is of
local land_at, house_at, track_at = 0, 0, 0
local BLOCK = 67  -- # source: own choice SAI 31.12.2026, tiles - a piece that has changed is looked through in 15 blocks of so many
local ALL_OF_IT = "<" .. ("i4"):rep(PIECE)
local DIRECTION = {}  -- where the next tile lies -> the number of the direction, from 0
for d, step in ipairs(STEPS) do DIRECTION[step[2] * 3 + step[1]] = d - 1 end
local NAMES = {}
for _, part in ipairs({ LIVING, MOOD }) do for _, name in ipairs(part.names) do NAMES[#NAMES + 1] = name end end

local function hex(bytes) return ("%02x"):rep(#bytes):format(bytes:byte(1, #bytes)) end

local function begin(tick)
  local match = int(SEED)
  if land.match ~= match then land, land_at = { match = match }, 0 end
  was, stands, fires, shots, coffers, on, said_at = {}, {}, {}, {}, {}, true, nil
  sheet[#sheet + 1] = ("begin %d %d %s"):format(match, tick, table.concat(NAMES, " "))
end

-- a fighter, or whoever's turn it is: what he does, and what it has cost him
local function deeds(one, old, at, fights)
  local dying, state, house, victim, order, unit, uid, struck, has = unpack(DEED.form, core.readString(at + DEED.from, DEED.size))
  local health = dying == 0 and has > 0 and has or 0
  if not old then return health end
  old.has = has
  if health < old.health then
    local fire = ablaze[one.y << 16 | one.x] and 1 or 0
    if health == 0 and unpack("<i2", core.readString(at + BURNT, 2)) ~= 0 then fire = 2 end
    local place, striker = unpack("<i2", core.readString(at + FOE, 2)), unpack("<i2", core.readString(at + STRIKER, 2))
    say(("h %d %d %d %d %d %d"):format(one.nr, health, striker, place, struck, fire))
  elseif health > old.health then
    say(("h %d %d 0 0 0 0"):format(one.nr, health))
  end
  old.health = health
  if not fights then
    old.state = state
    return
  end
  if state ~= old.state then
    say(("a %d %d"):format(one.nr, state))
    old.state = state
  end
  if order ~= old.order or unit ~= old.unit or house ~= old.house or victim ~= old.victim then
    say(("o %d %d %d %d %d %d"):format(one.nr, order, unit, uid, house, victim))
    old.order, old.unit, old.house, old.victim = order, unit, house, victim
  end
end

local function people(tick)
  local steps = {}
  for nr = 1, math.max(folk_last, was.last or 0) do
    local one, old = folk[nr], was[nr]
    if old and (not one or one.uid ~= old.uid) then
      say("x " .. nr)
      was[nr], old = nil, nil
    end
    if one then
      local at, fights = UNITS + nr * UNIT_SIZE, FIGHTS[one.kind]
      if not old or one.kind ~= old.kind or one.owner ~= old.owner then
        local health = deeds(one, nil, at)
        say(("n %d %d %d %d %d %d %d"):format(nr, one.uid, one.owner, one.kind, one.x, one.y, health))
        old = { uid = one.uid, kind = one.kind, owner = one.owner, x = one.x, y = one.y, to_x = one.x, to_y = one.y, health = health }
        was[nr] = old
      elseif one.x ~= old.x or one.y ~= old.y then
        local dx, dy = one.x - old.x, one.y - old.y
        if dx >= -1 and dx <= 1 and dy >= -1 and dy <= 1 then
          steps[#steps + 1] = nr * 8 + DIRECTION[dy * 3 + dx]
        else
          say(("j %d %d %d"):format(nr, one.x, one.y))
        end
        old.x, old.y = one.x, one.y
      end
      -- as it is now, not as it was at the beginning of the tick: the eye may have sent him somewhere since
      local to_x, to_y = one.to_x, one.to_y
      if fights and hers[one.owner] then to_x, to_y = unpack("<i2i2", core.readString(at + 0xEC, 4)) end
      if to_x ~= old.to_x or to_y ~= old.to_y then
        say(("g %d %d %d"):format(nr, to_x, to_y))
        old.to_x, old.to_y = to_x, to_y
        if fights and hers[one.owner] then
          local first, all = unpack("<i2i2", core.readString(at + PLAN, 4))
          if all > first and first >= 0 and all <= LONGEST then
            say(("r %d %d %d %s"):format(nr, first, all, hex(core.readString(at + PLAN + 4, (all + 1) // 2))))
          end
        end
      end
      if (nr + tick) % (fights and TURNS or OTHERS) == 0 or old.state == nil or (fights and int(at + HEALTH) ~= old.has) then
        deeds(one, old, at, fights)
      end
    end
  end
  was.last = folk_last
  if #steps > 0 then say("s " .. table.concat(steps, " ")) end
end

local function flames()
  if next(ablaze) == nil and next(fires) == nil then return end
  for tile in pairs(ablaze) do
    if not fires[tile] then say(("f %d %d"):format(tile & 0xFFFF, tile >> 16)) end
  end
  for tile in pairs(fires) do
    if not ablaze[tile] then say(("e %d %d"):format(tile & 0xFFFF, tile >> 16)) end
  end
  fires = ablaze  -- sidestep makes a new list every tick
end

local function flights()
  for nr, uid in pairs(shots) do
    if flying[nr] ~= uid then
      say("q " .. nr)
      shots[nr] = nil
    end
  end
  for nr, uid in pairs(flying) do
    if not shots[nr] then
      local it = core.readString(ENTITIES + nr * ENTITY_SIZE, ENTITY_SIZE)
      local kind, owner = unpack("<I2i2", it, 0x2A + 1)
      local x, y, tx, ty = unpack("<i2i2xxi2i2", it, 0x38 + 1)
      say(("p %d %d %d %d %d %d %d %d %d"):format(nr, uid, owner, kind, unpack("<i2", it, 0xA2 + 1), x // 8, y // 8, tx // 8, ty // 8))
      shots[nr] = uid
    end
  end
end

local function houses()
  local last = math.max(0, math.min(int(BUILDING_COUNT), 2000))
  for _ = 1, math.min(HOUSES, last) do
    house_at = house_at % last + 1
    local nr, at = house_at, BUILDINGS + house_at * BUILDING_SIZE
    local is, kind, owner, uid, x, y, health = unpack(HOUSE.form, core.readString(at + HOUSE.from, HOUSE.size))
    local old, there = stands[nr], is ~= 0 and is ~= 3
    if old and (not there or old.uid ~= uid or old.kind ~= kind or old.owner ~= owner) then
      say("v " .. nr)
      stands[nr], old = nil, nil
    end
    if there then
      local burns = unpack("<i2", core.readString(at + ON_FIRE, 2)) > 0 and 1 or 0
      if not old then
        say(("b %d %d %d %d %d %d %d"):format(nr, uid, owner, kind, x, y, health))
        old = { uid = uid, kind = kind, owner = owner, health = health, burns = 0 }
        stands[nr] = old
      elseif health ~= old.health then
        say(("d %d %d"):format(nr, health))
        old.health = health
      end
      if burns ~= old.burns then
        say(("u %d %d"):format(nr, burns))
        old.burns = burns
      end
    end
  end
end

local function coffer(place)
  local base, old, text = PLAYERS + place * PLAYER_SIZE, coffers[place] or {}, {}
  local now = { unpack(LIVING.form, core.readString(base + LIVING.from, LIVING.size)) }
  local more = { unpack(MOOD.form, core.readString(base + MOOD.from, MOOD.size)) }
  for n = 1, #MOOD.names do now[#LIVING.names + n] = more[n] end
  for n, name in ipairs(NAMES) do
    if now[n] ~= (old[n] or 0) and name ~= "peasant_clock" then text[#text + 1] = n .. ":" .. now[n] end
  end
  if #text > 0 then say("c " .. place .. " " .. table.concat(text, " ")) end
  coffers[place] = now
end

local function ground()
  local from = land_at
  local steps, what, high = core.readString(LINKS + from, PIECE), core.readString(LOGIC + from * 4, PIECE * 4), core.readString(HEIGHTS + from, PIECE)
  local old = land[from]
  if not old then
    local seen = { unpack(ALL_OF_IT, what) }
    for n = 1, PIECE do seen[n] = seen[n] & PLAIN & 0xFFFFFFFF end
    seen[PIECE + 1] = nil
    say(("k %d %s %s %s"):format(from, hex(steps), (("%x,"):rep(PIECE):format(table.unpack(seen))), hex(high)))
  elseif steps ~= old[1] or what ~= old[2] or high ~= old[3] then
    for a = 1, PIECE, BLOCK do
      local z = a + BLOCK - 1
      if steps:sub(a, z) ~= old[1]:sub(a, z) or what:sub(a * 4 - 3, z * 4) ~= old[2]:sub(a * 4 - 3, z * 4) or high:sub(a, z) ~= old[3]:sub(a, z) then
        for n = a, z do
          local s, h = steps:byte(n), high:byte(n)
          local w, before = unpack("<i4", what, n * 4 - 3) & PLAIN, unpack("<i4", old[2], n * 4 - 3) & PLAIN
          if s ~= old[1]:byte(n) or w ~= before or h ~= old[3]:byte(n) then
            say(("m %d %x %x %x"):format(from + n - 1, s, w & 0xFFFFFFFF, h))
          end
        end
      end
    end
  end
  land[from] = { steps, what, high }
  land_at = (from + PIECE) % TILES
end

function track(tick, view)
  if next(hers) == nil or not MATCHES[view or int(VIEW)] then
    if on then
      hand_in()
      on = false
    end
    return
  end
  if not on or tick < track_at or int(SEED) ~= land.match then begin(tick) end  -- a loaded game goes back, another match has another mark
  track_at = tick
  people(tick)
  flames()
  flights()
  houses()
  coffer(tick % 8 + 1)
  ground()
  if #sheet >= SHEET then hand_in() end
end
end  -- of the track

-- Everything about everybody (31.12.2026). The view above tells how many there are of each kind; this tells who each of them is:
-- the game's whole record of every unit, every building and every tree goes out as it lies in memory, and the layers of the map with it.
-- What the bytes mean stands in ai/catalog/memory.json and is read by ai/eye/scene.py: here nothing is taken apart, because
-- that would cost the game's thread time for every single number, while a whole piece of memory is one call.
--   eye.all   at every view: 16 numbers (magic, number of the view, tick, screen, seed, last unit place, size of a unit's record,
--             last building place, size of a building's record, number of the map in eye.land, when the eye was loaded, last tree place,
--             size of a tree's record, last place of a thing, size of a thing's record, number of the pictures in eye.pics), the records
--             from place 1 on, and the number of the view once more. Outside a match there are no records in it.
--             Since 02.01.2027 one view does not lie on top of the last: they go round through RING files, eye.all, eye.all1, eye.all2 ...,
--             each into the one of its number (scene.py, following). The game does several ticks in one go, and who reads is not
--             woken between them: of all but the last nothing was left, and nobody could write them down.
--   eye.land  whenever a tile of the map has changed: 16 numbers (magic, number of the map, tick, how many pieces, when the eye was loaded),
--             the size of each piece, the pieces, and the number once more.
--   eye.pics  the same for what the game draws: which picture each tile shows, and what it takes to put it on the screen. Only while
--             somebody looks at the game's pictures on the eye's page, and so are the records of the things (arrows, fire, smoke, flags):
--             the page's server writes into eye.wish up to which view it wants them (ai/eye/pictures.py), and without it nothing is read.
-- They stay open and are written over like eye.json. While one is being written its first number is 0, and the right one is
-- put there last. Who reads takes the beginning once more afterwards: the same number, not 0, means nobody wrote in between.
-- what this part costs the game, by os.clock, and how often it broke off with an error; every view shows both
local whole = { n = 0, last = 0, max = 0, sum = 0, failed = 0 }
local tell_everything
do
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
local all_files = {}  -- the number of a file in the ring -> the file
local land_of = { path = LAND, magic = "LND1", pieces = PIECES, number = 0, held = {} }
local pics_of = { path = PICS, magic = "PIC1", pieces = DRAWN, number = 0, held = {} }
local born = (type(os) == "table" and os.time and os.time() or 0) & MASK  -- when this game loaded the eye: the numbers begin anew with every start of the game

local function open_over(path)
  local f = io.open(path, "w+b")
  if f then f:setvbuf("full", PERF.allRoom) end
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
  local rs = core.readString
  local changed = false
  for i, piece in ipairs(its.pieces) do
    local now = rs(piece[1], piece[2])
    if now ~= its.held[i] then its.held[i], changed = now, true end
  end
  if not changed then return end
  its.file = its.file or open_over(its.path)
  local sizes = {}
  for i, piece in ipairs(its.pieces) do sizes[i] = piece[2] end
  its.number = its.number + 1
  local head = { its.magic, tick & MASK, #sizes, born, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 }
  if not write_over(its.file, its.number, head, ("<" .. ("i4"):rep(#sizes)):pack(table.unpack(sizes)), PERF.tconcat(its.held),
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

local function everything(tick, view, number, seed)
  local rs = core.readString
  local units, buildings, trees, things, pictures = 0, 0, 0, 0, 0
  if MATCHES[view] then
    units = PERF.mmax(0, PERF.mmin(int(UNITS_STATE), 2499))  -- source: UnitsState.hpp units[2500], place 0 is never used
    buildings = PERF.mmax(0, PERF.mmin(int(BUILDING_COUNT), 1999))  -- source: BuildingsState.hpp buildings[2000]
    trees = PERF.mmax(0, PERF.mmin(int(TREE_COUNT) - 1, 1999))
    pieces(land_of, tick)
    if wished(number) then
      things = PERF.mmax(0, PERF.mmin(int(ENTITY_COUNT) - 1, 2999))  -- source: EntityState.hpp entityArray[3000], the last used place + 1
      pieces(pics_of, tick)
      pictures = pics_of.number
    else
      pics_of.held = {}
    end
  end
  local place = number % RING
  local all_file = all_files[place] or open_over(place == 0 and ALL or ALL .. place)
  all_files[place] = all_file
  local head = { "EYE1", tick & MASK, view & MASK, (seed or int(SEED)) & MASK, units, UNIT_SIZE, buildings, BUILDING_SIZE, land_of.number,
    born, trees, TREE_SIZE, things, ENTITY_SIZE, pictures }
  local unitBytes = ""
  if units > 0 then
    if not PERF.unitsDirty and PERF.unitBlob ~= nil and units <= PERF.unitBlobCount then
      unitBytes = units == PERF.unitBlobCount and PERF.unitBlob or PERF.unitBlob:sub(1, units * UNIT_SIZE)
    else
      unitBytes = rs(UNITS + UNIT_SIZE, units * UNIT_SIZE)
    end
  end
  local bldBytes = ""
  if buildings > 0 then
    if PERF.bldBlob ~= nil and buildings <= PERF.bldBlobCount then
      bldBytes = buildings == PERF.bldBlobCount and PERF.bldBlob or PERF.bldBlob:sub(1, buildings * BUILDING_SIZE)
    else
      bldBytes = rs(BUILDINGS + BUILDING_SIZE, buildings * BUILDING_SIZE)
    end
  end
  if not write_over(all_file, number, head, unitBytes, bldBytes,
      trees > 0 and rs(TREES + TREE_SIZE, trees * TREE_SIZE) or "",
      things > 0 and rs(ENTITIES + ENTITY_SIZE, things * ENTITY_SIZE) or "", ("<i4"):pack(number)) then
    error("eye.all")
  end
end

function tell_everything(tick, view, number, seed)
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  if not pcall(everything, tick, view, number, seed) then
    whole.failed = whole.failed + 1
    for _, f in pairs(all_files) do pcall(f.close, f) end
    for _, f in pairs({ land_of.file, pics_of.file }) do pcall(f.close, f) end
    all_files = {}
    for _, its in ipairs({ land_of, pics_of }) do its.file, its.held = nil, {} end
  end
  if clock then
    local us = PERF.mmax(0, PERF.mfloor((clock() - t0) * 1000000))
    whole.n, whole.last, whole.max, whole.sum = whole.n + 1, us, PERF.mmax(whole.max, us), whole.sum + us
  end
end
end  -- of everything about everybody

-- The view goes into a file that stays open and is written over, and an empty file beside it is renamed to wake whoever
-- waits for the next view: Windows tells of a change in a folder when a name in it changes, but not when a file that stays
-- open is written over (0 of 20). Until 30.12.2026 every view was a new file, swapped in for the last one; that cost about
-- twice as much, and every reader had to open it anew (belege/2026-12-30_ruckeln, belege/2026-12-26_raubzug).
-- A reader could meet a view half written over the last one. So each view has a number, at its beginning and at its end;
-- they are the same when the view is whole. Blanks behind a view cover what is left of a longer one before it.
local file, longest, number = nil, 0, 0
local asleep, awake = WAKE .. "0", WAKE .. "1"

local function load_tuning_knobs()
  if PERF.knobsChecked then return end
  PERF.knobsChecked = true
  local qf = io.open("ucp/villagestudio/eye_quiet.txt", "r")
  if qf then
    local raw = (qf:read("*a") or ""):lower()
    qf:close()
    PERF.quietNoScene = true
    if raw:find("no_wake", 1, true) or raw:find("zero_rename", 1, true) then
      PERF.quietNoWake = true
    end
  end
  local cf = io.open("ucp/villagestudio/eye_cadence.txt", "r")
  if cf then
    local raw = cf:read("*a") or ""
    cf:close()
    local n = tonumber(raw:match("%d+"))
    if n and n >= 1 and n <= 50 then PERF.cadence = PERF.mfloor(n) end
  end
end

local function write(text)
  if not file then
    file = io.open(OUT, "w+b")
    if not file then return false end
    file:setvbuf("full", ROOM)  -- the view goes out in one piece
    longest = 0
    if not PERF.quietNoWake then
      local bell = io.open(asleep, "w")
      if bell then bell:close() end
      os.remove(awake)
    end
  end
  number = number + 1
  text = ('{"write":%d,"ring":%d,"cost":{"n":%d,"last":%d,"max":%d,"sum":%d,"read":%d,"reflex":%d,"track":%d},'
    .. '"whole":{"n":%d,"last":%d,"max":%d,"sum":%d,"failed":%d},%s,"written":%d}')
    :format(number, RING, cost.n, cost.last, cost.max, cost.sum, cost.read, cost.reflex or 0, cost.track or 0, whole.n, whole.last, whole.max,
      whole.sum, whole.failed, text, number)
  local pad = longest - #text
  if pad < 0 then longest, pad = #text, 0 end
  local okWrite = file:seek("set", 0) and (pad > 0 and file:write(text, PERF.srep(" ", pad)) or file:write(text)) and file:flush()
  if not okWrite then return false end
  if not PERF.quietNoWake then
    if os.rename(asleep, awake) then asleep, awake = awake, asleep end
  end
  return true
end

local lastStep = -1

function M.tick()
  load_tuning_knobs()
  local t, v = int(TICK), int(VIEW)
  pcall(keep_seats, t, v)  -- first, and at every call: also while tick and screen stand
  local seed = int(SEED)
  local changed = (v ~= lastView) or (seed ~= PERF.lastSeed) or (kept ~= PERF.lastKept) or (t < lastTick) or (lastTick < 0)
  local dueWrite = changed or (t ~= lastTick and (PERF.cadence <= 1 or not MATCHES[v] or t <= 20 or (t - lastTick) >= PERF.cadence))
  if dueWrite or t ~= lastStep then
    -- when even that breaks off nobody is there, and no view tells of them: the last whole one stays
    if not pcall(look_over) then folk, folk_count, PERF.unitBlob, PERF.unitBlobCount = {}, nil, nil, 0 end
  end
  if t ~= lastStep then
    lastStep, now_at = t, t
    local began = type(os) == "table" and os.clock and os.clock()
    if not pcall(sidestep, v) then dodge_failed = dodge_failed + 1 end
    if not pcall(keep_clear, t, v) then clear_failed = clear_failed + 1 end
    if began then cost.reflex = (cost.reflex or 0) + PERF.mfloor((os.clock() - began) * 1000000) end
    began = type(os) == "table" and os.clock and os.clock()
    if not pcall(track, t, v) then track_failed, on = track_failed + 1, false end
    if began then cost.track = (cost.track or 0) + PERF.mfloor((os.clock() - began) * 1000000) end
  elseif not MATCHES[v] and on then
    pcall(track, t, v)  -- the match is over: what is left of it goes into the file
  end
  -- every game tick (default cadence = 1, 0 dropped ticks for Recorder), and whenever screen/seed/seat changes while tick stands
  if not dueWrite then return end
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  local ok, text = pcall(snapshot, t, v, seed)
  if not ok then return end
  local t1 = clock and clock() or 0
  if not PERF.quietNoScene then
    tell_everything(t, v, number + 1, seed)  -- before eye.json, whose bell wakes who waits for both; it has a cost of its own
  end
  local t2 = clock and clock() or 0
  local called, written = pcall(write, text)
  -- a view that could not be written is NOT counted as written, and neither is the one before it: the next call writes,
  -- whatever tick and screen it finds - also when that is the first call of the next match at the same tick
  if not (called and written) then
    if file then pcall(file.close, file) end
    file, lastTick, lastView, PERF.lastSeed = nil, -1, -1, nil
    return
  end
  lastTick, lastView, PERF.lastSeed, PERF.lastKept = t, v, seed, kept
  if clock then  -- cost of this view in microseconds, shown with the next one
    local read_us = PERF.mmax(0, PERF.mfloor((t1 - t0) * 1000000))
    local us = PERF.mmax(read_us, PERF.mfloor((clock() - t0 - (t2 - t1)) * 1000000))
    cost.n = cost.n + 1; cost.last = us; cost.sum = cost.sum + us
    cost.read = cost.read + read_us
    if us > cost.max then cost.max = us end
  end
end

return M
