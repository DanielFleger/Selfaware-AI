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

-- Deterministic AOB resolution (ZERO hardcoded virtual addresses or silent fallbacks).
-- Prefers the single-source-of-truth bridge/villagestudio/aob_addresses.lua module when
-- present beside the bridge; falls back to an exact mirrored AOB signature table when
-- eye.lua is deployed standalone (parity verified by tests/test_aob_addresses.py).
local ADDR
do
  local EYE_SIGNATURES = {
    PLAYERS = { pattern = "03 D8 89 14 9D ? ? ? ? 83 C0 01", disp_offset = 5, kind = "abs_imm32", addend = -1232 },
    TICK = { pattern = "66 89 90 ? ? ? ? 66 89 96 ? ? ? ? 8B 8E ? ? ? ? 33 0D ? ? ? ? 83 F1 F8", disp_offset = 22, kind = "abs_imm32" },
    WEEK = { pattern = "83 C4 04 85 C0 75 1E 8B 0D ? ? ? ? 69 C9 C8 00 00 00", disp_offset = 9, kind = "abs_imm32" },
    MONTH = { pattern = "6A 00 83 C0 EC 50 A1 ? ? ? ? 81 C1 24 01 00 00", disp_offset = 7, kind = "abs_imm32" },
    YEAR = { pattern = "E8 ? ? ? ? 8B 0D ? ? ? ? 8B 15 ? ? ? ? A1 ? ? ? ? 6A 00 6A 01", disp_offset = 18, kind = "abs_imm32" },
    TEAMS = { pattern = "69 C0 2C 03 00 00 0F BF 90 ? ? ? ? 0F BF 46 40 8B 14 95 ? ? ? ? 3B 14 85 ? ? ? ?", disp_offset = 20, kind = "abs_imm32" },
    VIEW = { pattern = "C7 86 ? ? ? ? 01 00 00 00 66 83 BE ? ? ? ? 00 74 40 83 3D ? ? ? ? 10 75 37", disp_offset = 22, kind = "abs_imm32" },
    UNITS_STATE = { pattern = "6A 00 51 57 B9 ? ? ? ? E8 ? ? ? ? 85 C0", disp_offset = 5, kind = "abs_imm32" },
    UNITS = { pattern = "3B 88 ? ? ? ? 75 38 66 83 B8 ? ? ? ? 02 75 2E", disp_offset = 11, kind = "abs_imm32", addend = -140 },
    BUILDING_COUNT = { pattern = "39 3D ? ? ? ? 0F 8E ? ? ? ? 33 C0 89 44 24 18", disp_offset = 2, kind = "abs_imm32" },
    BUILDINGS = { pattern = "66 C7 80 ? ? ? ? 00 00 0F BF 90 ? ? ? ? 8B 14 95 ? ? ? ? 89 90 ? ? ? ? 66 83 B8 ? ? ? ? FF", disp_offset = 25, kind = "abs_imm32" },
    ENTITY_COUNT = { pattern = "68 ? ? ? ? B9 ? ? ? ? E8 ? ? ? ? A1 ? ? ? ? 6A 00 6A 01 6A 12 68 FF 80 00 00 6A 00 55 83 C6 4A", disp_offset = 16, kind = "abs_imm32" },
    ENTITIES = { pattern = "03 CA 0F BF 90 ? ? ? ? 03 CA 89 88 ? ? ? ? 0F B7 88 ? ? ? ? 66 85 C9 BA 07 00 00 00 74 2E", disp_offset = 13, kind = "abs_imm32" },
    TREE_COUNT = { pattern = "B9 ? ? ? ? E8 ? ? ? ? 8B 4C 24 10 8B 15 ? ? ? ? 6A 00", disp_offset = 16, kind = "abs_imm32" },
    TREES = { pattern = "69 C9 9C 00 00 00 6A 00 6A 00 81 C1 ? ? ? ? 68 9C 00 00 00", disp_offset = 12, kind = "abs_imm32" },
    ROCKS = { pattern = "A1 ? ? ? ? C1 E0 05 C7 80 ? ? ? ? 11 02 00 00 C3", disp_offset = 10, kind = "abs_imm32" },
    NO_CLIMBING = { pattern = "E8 ? ? ? ? 85 C0 74 0A C7 05 ? ? ? ? 01 00 00 00 0F B7 86 D8 06 00 00", disp_offset = 11, kind = "abs_imm32" },
    GAME_MODE = { pattern = "E8 ? ? ? ? 85 C0 74 7A 83 3D ? ? ? ? 00 74 3E", disp_offset = 11, kind = "abs_imm32" },
    FULL_ID = { pattern = "33 FF 39 3D ? ? ? ? 74 4C 83 3C B5 ? ? ? ? FF 75 42", disp_offset = 13, kind = "abs_imm32" },
    CURRENT_AI = { pattern = "74 4C 83 3C B5 ? ? ? ? FF 75 42 39 3C B5 ? ? ? ? 74 39", disp_offset = 15, kind = "abs_imm32" },
    MAP_NAME = { pattern = "68 80 38 01 00 53 68 ? ? ? ? 88 1D ? ? ? ? 88 1D ? ? ? ?", disp_offset = 13, kind = "abs_imm32" },
    SEED = { pattern = "03 F3 89 35 ? ? ? ? A1 ? ? ? ? 8B 0D ? ? ? ? 8B 15 ? ? ? ?", disp_offset = 15, kind = "abs_imm32" },
    ROWS_TABLE = { pattern = "99 83 E2 07 03 D0 8B 04 BD ? ? ? ? C1 FA 03", disp_offset = 9, kind = "abs_imm32", addend = -8 },
    ROWS = { pattern = "99 83 E2 07 03 D0 8B 04 BD ? ? ? ? C1 FA 03", disp_offset = 9, kind = "abs_imm32" },
    TILE_MAP = { pattern = "03 C3 6A 01 50 B9 ? ? ? ? E8 ? ? ? ? 3B 44 24 6C", disp_offset = 6, kind = "abs_imm32" },
    TILE_HEIGHT_Y_OFFSET = { pattern = "0F 85 ? ? ? ? A9 00 00 00 10 0F B6 97 ? ? ? ? 8B 1C 95 ? ? ? ? 74 15", disp_offset = 21, kind = "abs_imm32" },
    TILE_GFX = { pattern = "8B F1 8B 0D ? ? ? ? 8D 04 31 0F B7 0C 55 ? ? ? ? 3B C1", disp_offset = 15, kind = "abs_imm32" },
    TILE_ALPHA_GFX = { pattern = "0F B7 14 75 ? ? ? ? 0F B7 34 75 ? ? ? ? 8B C2", disp_offset = 12, kind = "abs_imm32" },
    TILE_PILLAR_GFX = { pattern = "0F B7 04 6D ? ? ? ? A3 ? ? ? ? 74 08 0F B7 04 6D ? ? ? ? A3 ? ? ? ?", disp_offset = 19, kind = "abs_imm32" },
    TILE_WALL_GFX = { pattern = "83 F8 0F 75 02 33 C0 66 89 04 7D ? ? ? ? 8B 0D ? ? ? ?", disp_offset = 11, kind = "abs_imm32" },
    TILE_RANDOM = { pattern = "39 4C 24 24 89 44 24 18 7C 2D 84 0C 75 ? ? ? ? 75 24", disp_offset = 13, kind = "abs_imm32" },
    LOGIC = { pattern = "8B 04 BD ? ? ? ? C1 FA 03 03 C2 F7 04 85 ? ? ? ? 00 00 00 10 89 74 24 18", disp_offset = 15, kind = "abs_imm32" },
    TILE_LOGIC2 = { pattern = "0F B6 89 ? ? ? ? FF 24 8D ? ? ? ? F7 04 85 ? ? ? ? B5 25 3E 70 0F BE 88 ? ? ? ? 75 11", disp_offset = 28, kind = "abs_imm32" },
    TILE_ORGANISM = { pattern = "66 83 7B FC 20 0F 85 ? ? ? ? 8B 50 FC 0F BF 14 55 ? ? ? ? 69 D2 9C 00 00 00", disp_offset = 18, kind = "abs_imm32" },
    TILE_BUILDINGS = { pattern = "89 54 24 48 74 05 83 44 24 60 0A 0F B7 04 45 ? ? ? ? 66 85 C0", disp_offset = 15, kind = "abs_imm32" },
    HEIGHTS = { pattern = "66 83 F9 04 8B 90 ? ? ? ? 56 0F B6 B2 ? ? ? ? 0F 8D ? ? ? ?", disp_offset = 14, kind = "abs_imm32" },
    TILE_WALL_OWNER = { pattern = "83 7C 24 20 00 74 99 8B 5C 24 10 0F B6 83 ? ? ? ? 0F BF 56 40", disp_offset = 14, kind = "abs_imm32" },
    TILE_SHOW_HI = { pattern = "85 D2 0F 84 ? ? ? ? 0F B6 90 ? ? ? ? 0F B6 80 ? ? ? ? 8B 14 95 ? ? ? ?", disp_offset = 18, kind = "abs_imm32" },
    TILE_MISC_DISPLAY = { pattern = "57 8B 7C 24 08 66 F7 04 7D ? ? ? ? 00 10 74 63", disp_offset = 9, kind = "abs_imm32" },
    TILE_DAMAGE = { pattern = "8B 0C 85 ? ? ? ? 85 C9 74 58 80 B8 ? ? ? ? 00 0F 84 ? ? ? ?", disp_offset = 13, kind = "abs_imm32" },
    TILE_PATH_CONN = { pattern = "8B 97 ? ? ? ? 0F BF 14 55 ? ? ? ? 33 C0", disp_offset = 10, kind = "abs_imm32" },
    LINKS = { pattern = "56 0F 85 ? ? ? ? 8B 54 24 10 8A 8A ? ? ? ? 8B 44 24 18", disp_offset = 13, kind = "abs_imm32" },
    TILE_MAP_ORIENTATION = { pattern = "0F B6 4A 4C 0F B6 42 4E 56 8B 35 ? ? ? ? 83 E1 07", disp_offset = 11, kind = "abs_imm32" },
    PLAYER_COLORS = { pattern = "6A 13 B9 ? ? ? ? E8 ? ? ? ? 8B 15 ? ? ? ? A1 ? ? ? ? 8B 0D ? ? ? ?", disp_offset = 14, kind = "abs_imm32" },
    TREE_GROWTH_DATA = { pattern = "03 44 24 30 83 C6 FF 03 C0 0F B7 94 00 ? ? ? ? 66 89 91 96 00 00 00", disp_offset = 13, kind = "abs_imm32" },
    UNIT_PROPERTIES = { pattern = "83 E2 07 03 C2 C1 F8 03 0F BE 90 ? ? ? ? 89 96 5C 06 00 00", disp_offset = 11, kind = "abs_imm32" },
    GM_FIRST_PICTURE = { pattern = "2B D0 66 89 91 ? ? ? ? 0F BF 81 ? ? ? ? 8B 04 85 ? ? ? ? 0F BF 91 ? ? ? ?", disp_offset = 19, kind = "abs_imm32" },
    FN_SET_DESTINATION_FOR_UNIT = { pattern = "83 EC 08 8B 44 24 0C 8B D0", disp_offset = 0, kind = "fn_start" },
  }
  M.SIGNATURES = EYE_SIGNATURES

  local function is_callable(v)
    local tv = type(v)
    if tv == "function" then return true end
    if tv == "userdata" or tv == "table" then
      local mt = getmetatable(v)
      return type(mt) == "table" and mt.__call ~= nil
    end
    return false
  end

  local function load_external_resolver()
    if type(AOB_ADDRESSES) == "table" and is_callable(AOB_ADDRESSES.resolve_group) then
      return AOB_ADDRESSES
    end
    for _, path in ipairs({ "ucp/villagestudio/aob_addresses.lua", "bridge/villagestudio/aob_addresses.lua" }) do
      local f = io.open(path, "r")
      if f then
        local src = f:read("*a")
        f:close()
        local chunk, err = load(src, path, "t", _ENV)
        if not chunk then error("eye.lua: failed to load " .. path .. ": " .. tostring(err), 0) end
        local mod = chunk()
        if type(mod) == "table" and is_callable(mod.resolve_group) then return mod end
      end
    end
    local ok, mod = pcall(require, "aob_addresses")
    if ok and type(mod) == "table" and is_callable(mod.resolve_group) then
      return mod
    end
    return nil
  end

  local function resolve_standalone()
    if type(core) ~= "table" and type(core) ~= "userdata" then
      error("eye.lua: UCP core table is required for AOB resolution", 0)
    end
    local has_aob, has_scan = is_callable(core.AOBScan), is_callable(core.scanForAOB)
    if not has_aob and not has_scan then
      error("eye.lua: core.AOBScan or core.scanForAOB is required (hardcoded fallbacks are forbidden)", 0)
    end
    if not is_callable(core.readInteger) then
      error("eye.lua: core.readInteger is required for AOB resolution", 0)
    end
    local pcache, out, errs = {}, {}, {}
    local function scan_unique(name, pattern)
      local cached = pcache[pattern]
      if cached ~= nil then return cached end
      local ok, first = pcall(has_aob and core.AOBScan or core.scanForAOB, pattern)
      if not ok or type(first) ~= "number" or first == 0 then
        error(string.format("eye.lua: AOB signature '%s' matched 0 sites (pattern: %s)", name, pattern), 0)
      end
      first = first & 0xFFFFFFFF
      local ok2, second = pcall(has_scan and core.scanForAOB or core.AOBScan, pattern, first + 1)
      if ok2 and type(second) == "number" and second ~= 0 and (second & 0xFFFFFFFF) > first then
        error(string.format("eye.lua: AOB signature '%s' is ambiguous (0x%08X and 0x%08X)", name, first, second & 0xFFFFFFFF), 0)
      end
      pcache[pattern] = first
      return first
    end
    for name, spec in pairs(EYE_SIGNATURES) do
      local ok, val = pcall(function()
        local hit = scan_unique(name, spec.pattern)
        local disp, addend = spec.disp_offset or 0, spec.addend or 0
        if spec.kind == "fn_start" then
          return (hit + disp + addend) & 0xFFFFFFFF
        elseif spec.kind == "abs_imm32" then
          local raw = core.readInteger(hit + disp)
          if type(raw) ~= "number" then error("eye.lua: failed to read imm32 for " .. name, 0) end
          return ((raw & 0xFFFFFFFF) + addend) & 0xFFFFFFFF
        elseif spec.kind == "rel32_call" then
          local raw = core.readInteger(hit + disp)
          if type(raw) ~= "number" then error("eye.lua: failed to read rel32 for " .. name, 0) end
          local rel = raw & 0xFFFFFFFF
          if rel >= 0x80000000 then rel = rel - 0x100000000 end
          return (hit + disp + 4 + rel + addend) & 0xFFFFFFFF
        end
        error("eye.lua: unsupported kind " .. tostring(spec.kind) .. " for " .. name, 0)
      end)
      if ok and type(val) == "number" and val ~= 0 then
        out[name] = val
      else
        errs[#errs + 1] = tostring(val)
      end
    end
    if #errs > 0 then
      table.sort(errs)
      error("eye.lua: AOB resolution failed for " .. tostring(#errs) .. " symbol(s):\n  - " .. table.concat(errs, "\n  - "), 0)
    end
    return out
  end

  local resolver = load_external_resolver()
  ADDR = resolver and resolver.resolve_group("eye") or resolve_standalone()
  M.addresses = ADDR
end

local PLAYERS     = ADDR.PLAYERS     -- # source: aob_addresses.lua PLAYERS (DAT_GameState.players)
local PLAYER_SIZE = 0x39F4           -- # source: types.json PlayerData length 14836
local UNITS_STATE = ADDR.UNITS_STATE -- # source: aob_addresses.lua UNITS_STATE (DAT_UnitsState, +0 = maxUnitCount)
local UNITS       = ADDR.UNITS       -- # source: aob_addresses.lua UNITS (DAT_UnitsState.units)
local UNIT_SIZE   = 0x490            -- # source: types.json Unit length 1168
local BUILDINGS   = ADDR.BUILDINGS   -- # source: aob_addresses.lua BUILDINGS (DAT_BuildingsState.buildings)
local BUILDING_SIZE = 0x32C          -- # source: types.json Building length 812
local BUILDING_COUNT = ADDR.BUILDING_COUNT -- # source: aob_addresses.lua BUILDING_COUNT (DAT_BuildingsState.maxBuildingsCount)
local TICK        = ADDR.TICK        -- # source: aob_addresses.lua TICK (DAT_GameState.mapAndTime.currentTick)
local OUT         = "ucp/villagestudio/eye.json"
local TRACK       = "ucp/villagestudio/track.txt"  -- what everybody on the map did, tick by tick (track); for the record only
local WAKE        = "ucp/villagestudio/eye.wake"  -- an empty file, eye.wake0 or eye.wake1 in turn
local RING      = 32            -- how many files eye.all has (everything), eye.json says it too.  # source: measured 02.01.2027 with the biggest saved match (981 units): no tick of 1,700 missing at twice the game's pace
local ROOM        = 1 << 16     -- # source: bytes, more than any view: the last one of the match of 30.12.2026 (392 unit places, 259 building places) has 3,644
local MAP_NAME    = ADDR.MAP_NAME    -- # source: aob_addresses.lua MAP_NAME (GameSynchronyState.mapName, char[1000])
local VIEW        = ADDR.VIEW        -- # source: aob_addresses.lua VIEW (GameCore.currentMenuViewType)
-- the screens of a running match: the build menu, and the menu of a building or of the reports, which is there as long as somebody has
-- clicked on one; the game goes on behind it.  # source: OpenSHC GameCore::getAreWeInAInGameMenu 0x0046BB60 (without 12, the map editor)
local MATCH       = 14               -- # source: MenuViewType.hpp MVT_BUILD_MENU
local MATCHES     = { [MATCH] = true, [16] = true }  -- # source: MenuViewType.hpp MVT_BUILDING_AND_STATUS_MENU
local FULL_ID     = ADDR.FULL_ID     -- # source: aob_addresses.lua FULL_ID (GameSynchronyState.currentPlayerFullIDArray, int[9])
local CURRENT_AI  = ADDR.CURRENT_AI  -- # source: aob_addresses.lua CURRENT_AI (GameSynchronyState.currentAIArray, int[9])
local SEATS       = "ucp/villagestudio/seats.txt"
local SEED        = ADDR.SEED        -- # source: aob_addresses.lua SEED (SEC_RNG.seed)
local COMPUTER_PLAYERS = 16          -- # source: the lobby's computer players, 1 (the Rat, read 24.12.2026) to 16 (the Abbot, whose place is SamurAI's)
local TEAMS       = ADDR.TEAMS       -- # source: aob_addresses.lua TEAMS (DAT_GameState.mapAndTime.playerTeams, int[9])
-- the game's calendar: week (0-3), month (0-11) and year inside MapAndTimeState
local WEEK, MONTH, YEAR = ADDR.WEEK, ADDR.MONTH, ADDR.YEAR
local DENIED      = 13          -- # source: errno.h EACCES - io.open's answer when another program holds a file and does not share that access

-- PlayerData offsets in bytes (types.json PlayerData, Ghidra export)
local P = {
  popularity = 96, peasant_clock = 108, housing = 116, army = 1340, weeks_without_food = 8356,
  pop_ale = 8464, pop_religion = 8468, pop_fear = 8472, fear_level = 8500, pop_tax = 8540, pop_food = 8544,
  pop_crowding = 8548, population = 8576, tax_level = 8584, rations = 8588, pop_fair = 8748, ai_type = 8960,
}
local GOODS = 1232  -- # source: types.json PlayerData currentResources int[25] at +1232 (logik.lua SD_WAREN 0x4D0)

-- What flies and who may step aside from it (sidestep)
local ENTITY_COUNT = ADDR.ENTITY_COUNT -- # source: aob_addresses.lua ENTITY_COUNT (DAT_EntityState.maxEntityCount)
local ENTITIES    = ADDR.ENTITIES      -- # source: aob_addresses.lua ENTITIES (DAT_EntityState.entityArray)
local ENTITY_SIZE = 232                -- # source: types.json Entity length 232
local MOST_FLYING = 2999               -- # source: entityArray has 3000 records, the first one unused
local ROWS        = ADDR.ROWS          -- # source: aob_addresses.lua ROWS (tileRowInfo[0].addXgetTile)
local LOGIC       = ADDR.LOGIC         -- # source: aob_addresses.lua LOGIC (TileMapState.LogicLayer)
local LINKS       = ADDR.LINKS         -- # source: aob_addresses.lua LINKS (TileMapState.PathLinkageLayer)
local SHUT        = 0x40000530         -- # source: Logic1.hpp border 16 and 32, wall or gatehouse 256, building 1024, moat 0x40000000
local SET_GOAL    = ADDR.FN_SET_DESTINATION_FOR_UNIT -- # source: aob_addresses.lua FN_SET_DESTINATION_FOR_UNIT
local NO_CLIMBING = ADDR.NO_CLIMBING   -- # source: aob_addresses.lua NO_CLIMBING (DAT_PathFindingState.climbIsIllegal)
local GAME_MODE   = ADDR.GAME_MODE     -- # source: aob_addresses.lua GAME_MODE (DAT_GameSynchronyState.currentGameMode)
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
local HEIGHTS     = ADDR.HEIGHTS -- # source: aob_addresses.lua HEIGHTS (TileMapState.HeightLayer)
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

local function player(sp, entries, computers, teams)
  local base = PLAYERS + sp * PLAYER_SIZE
  local living, mood = core.readString(base + LIVING.from, LIVING.size), core.readString(base + MOOD.from, MOOD.size)
  return PLACE:format(sp, entries[sp + 1], computers[sp + 1], teams[sp + 1], unpack(LIVING.form, living))
    .. MOOD.text:format(unpack(MOOD.form, mood)) .. "}"
end

local function places(address) return { unpack(PLACES, core.readString(address, 9 * 4)) } end

-- how many buildings of each owner and type there are, as text: "owner:type": number. A state of 0 is an empty place, 3 one whose
-- building is destroyed (logik.lua G_ZUSTAND).
local function counted(last)
  local count, text = {}, {}
  for i = 1, last do
    local is, kind, owner = unpack("<I2I2xxI2", core.readString(BUILDINGS + i * BUILDING_SIZE + 208, 8))
    if is ~= 0 and is ~= 3 then
      local key = owner << 16 | kind
      count[key] = (count[key] or 0) + 1
    end
  end
  for key, n in pairs(count) do text[#text + 1] = ('"%d:%d":%d'):format(key >> 16, key & 0xFFFF, n) end
  return "{" .. table.concat(text, ",") .. "}"
end

-- Everybody on the map, read once a tick for all who ask (31.12.2026): how many there are for the view, who gives way to whom (keep_clear),
-- and the track. Until then each of the three read the whole list by itself.
local folk = {}         -- the place in the game's list -> who is there: { nr, uid, kind, owner, x, y, to_x, to_y }
local folk_last = 0     -- how far the list goes
local folk_count = "{}" -- how many of each owner and kind, as the view writes it

local function look_over()
  local units, count, text = int(UNITS_STATE), {}, {}
  if units < 0 or units > 2500 then units = 0 end
  for nr = 1, units do
    local is, kind, owner, uid, x, y, to_x, to_y = unpack(WHO.form, core.readString(UNITS + nr * UNIT_SIZE + WHO.from, WHO.size))
    local one = folk[nr]
    if is ~= 0 and is ~= 12 then
      local key = owner << 16 | kind
      count[key] = (count[key] or 0) + 1
      if not one then
        one = { nr = nr }
        folk[nr] = one
      end
      one.uid, one.kind, one.owner, one.x, one.y, one.to_x, one.to_y = uid, kind, owner, x, y, to_x, to_y
    elseif one then
      folk[nr] = nil
    end
  end
  for nr = units + 1, folk_last do folk[nr] = nil end
  folk_last = units
  for key, n in pairs(count) do text[#text + 1] = ('"%d:%d":%d'):format(key >> 16, key & 0xFFFF, n) end
  folk_count = "{" .. table.concat(text, ",") .. "}"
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
  local buildings = int(BUILDING_COUNT)
  if buildings < 0 or buildings > 2000 then buildings = 0 end
  return ('"tick":%d,"view":%d,"map":"%s","seed":%d,"week":%d,"month":%d,"year":%d,"max_units":%d,"building_slots":%d,"seats_kept":%d,"dodged":%d,"dodge_failed":%d,"cleared":%d,"clear_failed":%d,"fell_back":%d,"split":%d,"pushed":%d,"track_failed":%d,'
    .. '"players":[%s],"units":%s,"buildings":%s'):format(tick, int(VIEW), map_name(), int(SEED), int(WEEK), int(MONTH), int(YEAR), folk_last, buildings, kept, dodged, dodge_failed, cleared, clear_failed, fell_back, split, pushed, track_failed,
      table.concat(players, ","), folk_count, counted(buildings))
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
  if not MATCHES[int(VIEW)] then return end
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
  core.writeInteger(NO_CLIMBING, 0)  -- the game does so itself on every way out of it that was read
  return taken
end

local function sidestep()
  if not MATCHES[int(VIEW)] or not ALONE[int(GAME_MODE)] or next(hers) == nil then
    flying, aside, burning, ablaze = {}, {}, {}, {}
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

local function keep_clear()
  if not MATCHES[int(VIEW)] or not ALONE[int(GAME_MODE)] or next(hers) == nil then
    away, seat, led, trail = {}, {}, {}, {}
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

function track(tick)
  if not MATCHES[int(VIEW)] or next(hers) == nil then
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
local TREES     = ADDR.TREES        -- # source: aob_addresses.lua TREES (DAT_LandscapeState.trees)
local TREE_COUNT = ADDR.TREE_COUNT  -- # source: aob_addresses.lua TREE_COUNT (DAT_LandscapeState.maxTreeCount)
local TREE_SIZE = 0x9C              -- # source: Tree.hpp
local PIECES = {                    -- where each piece of the map lies, and how many bytes it has
  { ADDR.ROWS_TABLE, 400 * 12 },    -- the table of rows (tileRowInfo)
  { ADDR.LOGIC, 80400 * 4 },        -- what a tile is (TileMapState.LogicLayer)
  { ADDR.TILE_LOGIC2, 80400 },      -- what grows there (TileMapState.Logic2Layer)
  { ADDR.TILE_BUILDINGS, 80400 * 2 }, -- the building on it (TileMapState.BuildingLayer)
  { ADDR.HEIGHTS, 80400 },          -- how high it is (TileMapState.HeightLayer)
  { ADDR.TILE_WALL_OWNER, 80400 },  -- whose wall (TileMapState.WallOwnerLayer)
  { ADDR.TILE_DAMAGE, 80400 },      -- the damage of a wall (TileMapState.DamageLayer)
  { ADDR.TILE_PATH_CONN, 80400 * 2 }, -- which part of the map one can walk about in (TileMapState.PathConnectionLayer)
  { ADDR.LINKS, 80400 },            -- the steps off a tile (TileMapState.PathLinkageLayer)
  { ADDR.UNIT_PROPERTIES, 0x1226C }, -- the game's tables of the kinds of units (DAT_UnitPropertiesDefinedData)
  { ADDR.TREE_GROWTH_DATA, 0x690 }, -- how trees grow (DAT_OrganismDefinedData+0xA4)
}
local PICS      = "ucp/villagestudio/eye.pics"
local WISH      = "ucp/villagestudio/eye.wish"
local DRAWN = {                     -- the pieces of eye.pics (each layer resolved directly via AOB)
  { ADDR.GM_FIRST_PICTURE, 240 * 4 },       -- GMFirstPictureIndex[240]
  { ADDR.TILE_HEIGHT_Y_OFFSET, 256 * 4 },   -- TileMapState.heightBasedScreenYOffset
  { ADDR.TILE_MAP_ORIENTATION, 0x40 },      -- TileMapState.mapOrientation and the next 15 dwords
  { ADDR.TILE_GFX, 80400 * 2 },             -- TileMapState.GfxLayer
  { ADDR.TILE_ALPHA_GFX, 80400 * 2 },       -- TileMapState.AlphaGFXLayer
  { ADDR.TILE_PILLAR_GFX, 80400 * 2 },      -- TileMapState.PillarGFXLayer
  { ADDR.TILE_WALL_GFX, 80400 * 2 },        -- TileMapState.WallGFXLayer
  { ADDR.TILE_RANDOM, 80400 * 2 },          -- TileMapState.RandomLayer
  { ADDR.TILE_ORGANISM, 80400 * 2 },        -- TileMapState.OrganismLayer
  { ADDR.TILE_SHOW_HI, 80400 },             -- TileMapState.ShowHiLayer
  { ADDR.TILE_MISC_DISPLAY, 80400 * 2 },    -- TileMapState.MiscDisplayLayer
  { ADDR.ROCKS, 4000 * 32 },                -- DAT_LandscapeState.rocks
  { ADDR.PLAYER_COLORS, 9 * 4 },            -- DAT_BlendingDefinedData.PlayerSlotUnitColor
}
local HEAD = "<c4" .. ("I4"):rep(15)
local MASK = 0xFFFFFFFF  -- a number of four bytes, whether the bridge hands it over with a sign or without
local all_files = {}  -- the number of a file in the ring -> the file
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
  if MATCHES[view] then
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
  local place = number % RING
  local all_file = all_files[place] or open_over(place == 0 and ALL or ALL .. place)
  all_files[place] = all_file
  local head = { "EYE1", tick & MASK, view & MASK, int(SEED) & MASK, units, UNIT_SIZE, buildings, BUILDING_SIZE, land_of.number,
    born, trees, TREE_SIZE, things, ENTITY_SIZE, pictures }
  if not write_over(all_file, number, head, units > 0 and core.readString(UNITS + UNIT_SIZE, units * UNIT_SIZE) or "",
      buildings > 0 and core.readString(BUILDINGS + BUILDING_SIZE, buildings * BUILDING_SIZE) or "",
      trees > 0 and core.readString(TREES + TREE_SIZE, trees * TREE_SIZE) or "",
      things > 0 and core.readString(ENTITIES + ENTITY_SIZE, things * ENTITY_SIZE) or "", ("<i4"):pack(number)) then
    error("eye.all")
  end
end

function tell_everything(tick, view, number)
  local clock = type(os) == "table" and os.clock or nil
  local t0 = clock and clock() or 0
  if not pcall(everything, tick, view, number) then
    whole.failed = whole.failed + 1
    for _, f in pairs(all_files) do pcall(f.close, f) end
    for _, f in pairs({ land_of.file, pics_of.file }) do pcall(f.close, f) end
    all_files = {}
    for _, its in ipairs({ land_of, pics_of }) do its.file, its.held = nil, {} end
  end
  if clock then
    local us = math.floor((clock() - t0) * 1000000)
    whole.n, whole.last, whole.max, whole.sum = whole.n + 1, us, math.max(whole.max, us), whole.sum + us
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
  text = ('{"write":%d,"ring":%d,"cost":{"n":%d,"last":%d,"max":%d,"sum":%d,"read":%d,"reflex":%d,"track":%d},'
    .. '"whole":{"n":%d,"last":%d,"max":%d,"sum":%d,"failed":%d},%s,"written":%d}')
    :format(number, RING, cost.n, cost.last, cost.max, cost.sum, cost.read, cost.reflex or 0, cost.track or 0, whole.n, whole.last, whole.max,
      whole.sum, whole.failed, text, number)
  longest = math.max(longest, #text)
  if not (file:seek("set", 0) and file:write(text, (" "):rep(longest - #text)) and file:flush()) then return false end
  if os.rename(asleep, awake) then asleep, awake = awake, asleep end
  return true
end

local lastStep = -1

function M.tick()
  pcall(keep_seats)  -- first, and at every call: also while tick and screen stand
  local t, v = int(TICK), int(VIEW)
  if t ~= lastTick or v ~= lastView then
    -- when even that breaks off nobody is there, and no view tells of them: the last whole one stays
    if not pcall(look_over) then folk, folk_count = {}, nil end
  end
  if t ~= lastStep then
    lastStep, now_at = t, t
    local began = type(os) == "table" and os.clock and os.clock()
    if not pcall(sidestep) then dodge_failed = dodge_failed + 1 end
    if not pcall(keep_clear) then clear_failed = clear_failed + 1 end
    if began then cost.reflex = (cost.reflex or 0) + math.floor((os.clock() - began) * 1000000) end
    began = type(os) == "table" and os.clock and os.clock()
    if not pcall(track, t) then track_failed, on = track_failed + 1, false end
    if began then cost.track = (cost.track or 0) + math.floor((os.clock() - began) * 1000000) end
  elseif not MATCHES[v] and on then
    pcall(track, t)  -- the match is over: what is left of it goes into the file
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
