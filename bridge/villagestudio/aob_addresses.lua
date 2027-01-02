--[[
  Deterministic UCP3 AOB Address Resolver (Single Source of Truth)

  Resolves EVERY native Stronghold Crusader memory address and function entry
  point used by ai/eye/eye.lua, ucp/villagestudio/init.lua, and
  ucp/villagestudio/logik.lua purely from unique, position-independent x86
  byte signatures via UCP 3.0.8's core.AOBScan / core.scanForAOB API.

  Design guarantees:
    1. ZERO hardcoded virtual addresses or silent fallback constants.
    2. Strict uniqueness validation: 0 matches or >1 ambiguous matches raise
       an explicit error naming the exact symbol and pattern.
    3. Resolve-once caching per core binding: zero per-tick runtime overhead.
    4. Offline-verifiable by tools/verify_aob_signatures.py across Vanilla
       1.41 HD and OpenSHC builds.
]]--

local M = {}

local SIGNATURES = {
  -- === Core Game State, Tick, Calendar, Teams & View ===
  PLAYERS = { pattern = "03 D8 89 14 9D ? ? ? ? 83 C0 01", disp_offset = 5, kind = "abs_imm32", addend = -1232, used_by = "eye,logik", note = "DAT_GameState.players (PlayerData[9])" },
  TICK = { pattern = "66 89 90 ? ? ? ? 66 89 96 ? ? ? ? 8B 8E ? ? ? ? 33 0D ? ? ? ? 83 F1 F8", disp_offset = 22, kind = "abs_imm32", used_by = "eye,init,logik", note = "DAT_GameState.mapAndTime.currentTick" },
  WEEK = { pattern = "83 C4 04 85 C0 75 1E 8B 0D ? ? ? ? 69 C9 C8 00 00 00", disp_offset = 9, kind = "abs_imm32", used_by = "eye", note = "DAT_GameState.mapAndTime.week" },
  MONTH = { pattern = "6A 00 83 C0 EC 50 A1 ? ? ? ? 81 C1 24 01 00 00", disp_offset = 7, kind = "abs_imm32", used_by = "eye", note = "DAT_GameState.mapAndTime.month" },
  YEAR = { pattern = "E8 ? ? ? ? 8B 0D ? ? ? ? 8B 15 ? ? ? ? A1 ? ? ? ? 6A 00 6A 01", disp_offset = 18, kind = "abs_imm32", used_by = "eye", note = "DAT_GameState.mapAndTime.year" },
  GAME_OVER_FLAG = { pattern = "80 3D ? ? ? ? 00 74 3C C6 05 ? ? ? ? 00 89 1D ? ? ? ? FF 15 ? ? ? ?", disp_offset = 18, kind = "abs_imm32", used_by = "logik", note = "DAT_GameState.mapAndTime.gameOverFlag" },
  TEAMS = { pattern = "69 C0 2C 03 00 00 0F BF 90 ? ? ? ? 0F BF 46 40 8B 14 95 ? ? ? ? 3B 14 85 ? ? ? ?", disp_offset = 20, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_GameState.mapAndTime.playerTeams" },
  GAME_CORE = { pattern = "0F 84 ? ? ? ? 6A 00 6A 0E B9 ? ? ? ? C7 05 ? ? ? ? 0A 00 00 00", disp_offset = 11, kind = "abs_imm32", used_by = "logik", note = "DAT_GameCore" },
  VIEW = { pattern = "C7 86 ? ? ? ? 01 00 00 00 66 83 BE ? ? ? ? 00 74 40 83 3D ? ? ? ? 10 75 37", disp_offset = 22, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_GameCore.currentMenuViewType" },
  GAME_CORE_MODE = { pattern = "66 0F B6 90 ? ? ? ? 66 89 56 50 E9 ? ? ? ? 83 3D ? ? ? ? 06 75 34", disp_offset = 19, kind = "abs_imm32", used_by = "logik", note = "DAT_GameCore+0x68" },
  GAME_SPEED = { pattern = "56 8B 35 ? ? ? ? 57 8B 3D ? ? ? ? 3B F7", disp_offset = 10, kind = "abs_imm32", used_by = "logik", note = "DAT_GameCore.gameSpeed" },
  CURRENT_TRAIL_TYPE = { pattern = "68 ? ? ? ? B9 ? ? ? ? C7 05 ? ? ? ? 03 00 00 00 89 35 ? ? ? ? 89 35 ? ? ? ?", disp_offset = 22, kind = "abs_imm32", used_by = "init", note = "DAT_GameCore.currentTrailType" },
  GAME_PAUSED = { pattern = "89 35 ? ? ? ? 89 35 ? ? ? ? 89 35 ? ? ? ? 89 35 ? ? ? ? E8 ? ? ? ? 89 3D ? ? ? ?", disp_offset = 20, kind = "abs_imm32", used_by = "logik", note = "DAT_GameCore.isPaused" },

  -- === Units, Buildings, Entities, Tribes, Landscape, AIV & Pathfinding ===
  UNITS_STATE = { pattern = "6A 00 51 57 B9 ? ? ? ? E8 ? ? ? ? 85 C0", disp_offset = 5, kind = "abs_imm32", used_by = "eye,init,logik", note = "DAT_UnitsState (+0 = maxUnitCount)" },
  UNITS = { pattern = "3B 88 ? ? ? ? 75 38 66 83 B8 ? ? ? ? 02 75 2E", disp_offset = 11, kind = "abs_imm32", addend = -140, used_by = "eye,logik", note = "DAT_UnitsState.units (Unit[2500])" },
  BUILDINGS_STATE = { pattern = "6A 00 50 51 B9 ? ? ? ? E8 ? ? ? ? 5B 5F", disp_offset = 5, kind = "abs_imm32", used_by = "init,logik", note = "DAT_BuildingsState" },
  BUILDING_COUNT = { pattern = "39 3D ? ? ? ? 0F 8E ? ? ? ? 33 C0 89 44 24 18", disp_offset = 2, kind = "abs_imm32", used_by = "eye", note = "DAT_BuildingsState.maxBuildingsCount" },
  BUILDINGS = { pattern = "66 C7 80 ? ? ? ? 00 00 0F BF 90 ? ? ? ? 8B 14 95 ? ? ? ? 89 90 ? ? ? ? 66 83 B8 ? ? ? ? FF", disp_offset = 25, kind = "abs_imm32", used_by = "eye", note = "DAT_BuildingsState.buildings (Building[2000])" },
  ENTITY_STATE = { pattern = "66 83 B8 ? ? ? ? 1D 75 11 51 B9 ? ? ? ? E8 ? ? ? ?", disp_offset = 12, kind = "abs_imm32", used_by = "logik", note = "DAT_EntityState" },
  ENTITY_COUNT = { pattern = "68 ? ? ? ? B9 ? ? ? ? E8 ? ? ? ? A1 ? ? ? ? 6A 00 6A 01 6A 12 68 FF 80 00 00 6A 00 55 83 C6 4A", disp_offset = 16, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_EntityState.maxEntityCount" },
  ENTITIES = { pattern = "03 CA 0F BF 90 ? ? ? ? 03 CA 89 88 ? ? ? ? 0F B7 88 ? ? ? ? 66 85 C9 BA 07 00 00 00 74 2E", disp_offset = 13, kind = "abs_imm32", used_by = "eye", note = "DAT_EntityState.entityArray (Entity[3000])" },
  TRIBES_STATE = { pattern = "0F BF 90 ? ? ? ? 0F BF B8 ? ? ? ? 52 B9 ? ? ? ? 89 7C 24 20", disp_offset = 16, kind = "abs_imm32", used_by = "logik", note = "DAT_TribesState" },
  LANDSCAPE_STATE = { pattern = "74 0C 53 56 B9 ? ? ? ? E8 ? ? ? ? 8B 4C 24 20", disp_offset = 5, kind = "abs_imm32", used_by = "logik", note = "DAT_LandscapeState" },
  TREE_COUNT = { pattern = "B9 ? ? ? ? E8 ? ? ? ? 8B 4C 24 10 8B 15 ? ? ? ? 6A 00", disp_offset = 16, kind = "abs_imm32", used_by = "eye", note = "DAT_LandscapeState.maxTreeCount" },
  TREES = { pattern = "69 C9 9C 00 00 00 6A 00 6A 00 81 C1 ? ? ? ? 68 9C 00 00 00", disp_offset = 12, kind = "abs_imm32", used_by = "eye", note = "DAT_LandscapeState.trees (Tree[2000])" },
  ROCKS = { pattern = "A1 ? ? ? ? C1 E0 05 C7 80 ? ? ? ? 11 02 00 00 C3", disp_offset = 10, kind = "abs_imm32", used_by = "eye", note = "DAT_LandscapeState.rocks (Rock[4000])" },
  AIV_MANAGER = { pattern = "0F BF 46 1E 52 50 B9 ? ? ? ? E8 ? ? ? ?", disp_offset = 7, kind = "abs_imm32", used_by = "init,logik", note = "DAT_AIVState" },
  PATHFINDING_STATE = { pattern = "50 52 51 B9 ? ? ? ? E8 ? ? ? ? 85 C0 74 7A", disp_offset = 4, kind = "abs_imm32", used_by = "logik", note = "DAT_PathFindingState" },
  NO_CLIMBING = { pattern = "E8 ? ? ? ? 85 C0 74 0A C7 05 ? ? ? ? 01 00 00 00 0F B7 86 D8 06 00 00", disp_offset = 11, kind = "abs_imm32", used_by = "eye", note = "DAT_PathFindingState.climbIsIllegal" },

  -- === Synchrony, Lobby, Seats & RNG ===
  SYNCHRONY_STATE = { pattern = "66 89 87 ? ? ? ? 0F 84 ? ? ? ? 53 B9 ? ? ? ? E8 ? ? ? ?", disp_offset = 15, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState" },
  GAME_MODE = { pattern = "E8 ? ? ? ? 85 C0 74 7A 83 3D ? ? ? ? 00 74 3E", disp_offset = 11, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_GameSynchronyState.currentGameMode" },
  IS_SKIRMISH_FLAG = { pattern = "68 ? ? ? ? 89 3D ? ? ? ? C7 05 ? ? ? ? 63 00 00 00 89 3D ? ? ? ? C7 05 ? ? ? ? 03 00 00 00 E8 ? ? ? ? 83 C4 0C 53", disp_offset = 23, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState+0x69C" },
  FULL_ID = { pattern = "33 FF 39 3D ? ? ? ? 74 4C 83 3C B5 ? ? ? ? FF 75 42", disp_offset = 13, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_GameSynchronyState.currentPlayerFullIDArray" },
  CURRENT_AI = { pattern = "74 4C 83 3C B5 ? ? ? ? FF 75 42 39 3C B5 ? ? ? ? 74 39", disp_offset = 15, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_GameSynchronyState.currentAIArray" },
  AI_VARIANT_ARRAY = { pattern = "68 18 01 00 00 83 C2 05 52 8B 14 B5 ? ? ? ? 83 C0 14", disp_offset = 12, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.aiVariantArray" },
  IS_MULTIPLAYER_FLAG = { pattern = "99 2B C2 D1 F8 39 1D ? ? ? ? 8B 14 85 ? ? ? ?", disp_offset = 7, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.isMultiplayerFlag" },
  MAP_NAME = { pattern = "68 80 38 01 00 53 68 ? ? ? ? 88 1D ? ? ? ? 88 1D ? ? ? ?", disp_offset = 13, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_GameSynchronyState.mapName" },
  PLAYER_NAMES = { pattern = "83 C1 14 51 69 F6 FA 00 00 00 81 C6 ? ? ? ? 56", disp_offset = 12, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.playerNames" },
  LOBBY_READY_ARRAY = { pattern = "3B 05 ? ? ? ? 74 06 89 2D ? ? ? ? 8B 14 85 ? ? ? ? A1 ? ? ? ?", disp_offset = 17, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.lobbyReadyArray" },
  LOBBY_START_GOODS_MODE = { pattern = "8D 56 01 77 78 FF 24 85 ? ? ? ? 89 15 ? ? ? ? 89 35 ? ? ? ?", disp_offset = 14, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.startGoodsMode" },
  LOBBY_GOLD_BALANCE = { pattern = "C1 F8 05 83 C0 20 50 A1 ? ? ? ? 8B C8", disp_offset = 8, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.goldBalance" },
  LOBBY_TEAMS_ARRAY = { pattern = "74 1B 8B C7 B9 ? ? ? ? A3 ? ? ? ? A3 ? ? ? ? A2 ? ? ? ?", disp_offset = 10, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.lobbyTeamsArray" },
  LOBBY_START_POS_ARRAY = { pattern = "FF 15 ? ? ? ? A3 ? ? ? ? B8 F6 F6 F6 F6 A3 ? ? ? ? A3 ? ? ? ?", disp_offset = 17, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.lobbyStartPosArray" },
  TRIGGER_PLAYER_SLOT = { pattern = "68 ? ? ? ? B9 ? ? ? ? E8 ? ? ? ? A1 ? ? ? ? 8D 48 FF 83 F9 07", disp_offset = 16, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.triggerPlayerSlot" },
  LOCAL_PLAYER_SLOT = { pattern = "68 94 00 00 00 B9 ? ? ? ? E8 ? ? ? ? A1 ? ? ? ? 8B 54 24 20", disp_offset = 16, kind = "abs_imm32", used_by = "logik", note = "DAT_GameSynchronyState.localPlayerSlot" },
  RNG_STATE = { pattern = "0F BF 05 ? ? ? ? 89 86 C0 00 00 00 7C 0A B9 ? ? ? ? E8 ? ? ? ?", disp_offset = 16, kind = "abs_imm32", used_by = "logik", note = "SEC_RNG" },
  RNG_VALUE2 = { pattern = "0F B7 81 ? ? ? ? 66 85 C0 56 66 8B 35 ? ? ? ? 7E 2A", disp_offset = 14, kind = "abs_imm32", used_by = "logik", note = "SEC_RNG+0x02" },
  SEED = { pattern = "03 F3 89 35 ? ? ? ? A1 ? ? ? ? 8B 0D ? ? ? ? 8B 15 ? ? ? ?", disp_offset = 15, kind = "abs_imm32", used_by = "eye,logik", note = "SEC_RNG.seed" },
  RNG_COUNTER2 = { pattern = "0F BF 05 ? ? ? ? 89 86 C0 00 00 00 7C 0A B9 ? ? ? ? E8 ? ? ? ?", disp_offset = 16, kind = "abs_imm32", addend = 40008, used_by = "logik", note = "SEC_RNG+0x9C48" },
  RNG_COUNTER1 = { pattern = "0F BF 05 ? ? ? ? 89 86 C0 00 00 00 7C 0A B9 ? ? ? ? E8 ? ? ? ?", disp_offset = 16, kind = "abs_imm32", addend = 40012, used_by = "logik", note = "SEC_RNG+0x9C4C" },

  -- === TileMap & Layers (each layer scanned directly for bigger-map independence) ===
  ROWS_TABLE = { pattern = "99 83 E2 07 03 D0 8B 04 BD ? ? ? ? C1 FA 03", disp_offset = 9, kind = "abs_imm32", addend = -8, used_by = "eye,logik", note = "tileRowInfo[0] (ROWS - 8)" },
  ROWS = { pattern = "99 83 E2 07 03 D0 8B 04 BD ? ? ? ? C1 FA 03", disp_offset = 9, kind = "abs_imm32", used_by = "eye,logik", note = "tileRowInfo[0].addXgetTile" },
  TILE_MAP = { pattern = "03 C3 6A 01 50 B9 ? ? ? ? E8 ? ? ? ? 3B 44 24 6C", disp_offset = 6, kind = "abs_imm32", used_by = "eye,logik", note = "DAT_TileMapState" },
  TILE_HEIGHT_Y_OFFSET = { pattern = "0F 85 ? ? ? ? A9 00 00 00 10 0F B6 97 ? ? ? ? 8B 1C 95 ? ? ? ? 74 15", disp_offset = 21, kind = "abs_imm32", used_by = "eye", note = "TileMapState.heightBasedScreenYOffset" },
  TILE_GFX = { pattern = "8B F1 8B 0D ? ? ? ? 8D 04 31 0F B7 0C 55 ? ? ? ? 3B C1", disp_offset = 15, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.GfxLayer" },
  TILE_ALPHA_GFX = { pattern = "0F B7 14 75 ? ? ? ? 0F B7 34 75 ? ? ? ? 8B C2", disp_offset = 12, kind = "abs_imm32", used_by = "eye", note = "TileMapState.AlphaGFXLayer" },
  TILE_PILLAR_GFX = { pattern = "0F B7 04 6D ? ? ? ? A3 ? ? ? ? 74 08 0F B7 04 6D ? ? ? ? A3 ? ? ? ?", disp_offset = 19, kind = "abs_imm32", used_by = "eye", note = "TileMapState.PillarGFXLayer" },
  TILE_WALL_GFX = { pattern = "83 F8 0F 75 02 33 C0 66 89 04 7D ? ? ? ? 8B 0D ? ? ? ?", disp_offset = 11, kind = "abs_imm32", used_by = "eye", note = "TileMapState.WallGFXLayer" },
  TILE_RANDOM = { pattern = "39 4C 24 24 89 44 24 18 7C 2D 84 0C 75 ? ? ? ? 75 24", disp_offset = 13, kind = "abs_imm32", used_by = "eye", note = "TileMapState.RandomLayer" },
  LOGIC = { pattern = "8B 04 BD ? ? ? ? C1 FA 03 03 C2 F7 04 85 ? ? ? ? 00 00 00 10 89 74 24 18", disp_offset = 15, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.LogicLayer" },
  TILE_LOGIC2 = { pattern = "0F B6 89 ? ? ? ? FF 24 8D ? ? ? ? F7 04 85 ? ? ? ? B5 25 3E 70 0F BE 88 ? ? ? ? 75 11", disp_offset = 28, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.Logic2Layer" },
  TILE_ORGANISM = { pattern = "66 83 7B FC 20 0F 85 ? ? ? ? 8B 50 FC 0F BF 14 55 ? ? ? ? 69 D2 9C 00 00 00", disp_offset = 18, kind = "abs_imm32", used_by = "eye", note = "TileMapState.OrganismLayer" },
  TILE_BUILDINGS = { pattern = "89 54 24 48 74 05 83 44 24 60 0A 0F B7 04 45 ? ? ? ? 66 85 C0", disp_offset = 15, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.BuildingLayer" },
  HEIGHTS = { pattern = "66 83 F9 04 8B 90 ? ? ? ? 56 0F B6 B2 ? ? ? ? 0F 8D ? ? ? ?", disp_offset = 14, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.HeightLayer" },
  TILE_BASE_HEIGHTS = { pattern = "66 83 F9 20 0F 85 ? ? ? ? 8B 44 24 10 0F B6 88 ? ? ? ? 3B D1", disp_offset = 17, kind = "abs_imm32", used_by = "logik", note = "TileMapState.BaseHeightLayer" },
  TILE_WALL_OWNER = { pattern = "83 7C 24 20 00 74 99 8B 5C 24 10 0F B6 83 ? ? ? ? 0F BF 56 40", disp_offset = 14, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.WallOwnerLayer" },
  TILE_SHOW_HI = { pattern = "85 D2 0F 84 ? ? ? ? 0F B6 90 ? ? ? ? 0F B6 80 ? ? ? ? 8B 14 95 ? ? ? ?", disp_offset = 18, kind = "abs_imm32", used_by = "eye", note = "TileMapState.ShowHiLayer" },
  TILE_MISC_DISPLAY = { pattern = "57 8B 7C 24 08 66 F7 04 7D ? ? ? ? 00 10 74 63", disp_offset = 9, kind = "abs_imm32", used_by = "eye", note = "TileMapState.MiscDisplayLayer" },
  TILE_DAMAGE = { pattern = "8B 0C 85 ? ? ? ? 85 C9 74 58 80 B8 ? ? ? ? 00 0F 84 ? ? ? ?", disp_offset = 13, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.DamageLayer" },
  TILE_PATH_CONN = { pattern = "8B 97 ? ? ? ? 0F BF 14 55 ? ? ? ? 33 C0", disp_offset = 10, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.PathConnectionLayer" },
  LINKS = { pattern = "56 0F 85 ? ? ? ? 8B 54 24 10 8A 8A ? ? ? ? 8B 44 24 18", disp_offset = 13, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.PathLinkageLayer" },
  TILE_MAP_ORIENTATION = { pattern = "0F B6 4A 4C 0F B6 42 4E 56 8B 35 ? ? ? ? 83 E1 07", disp_offset = 11, kind = "abs_imm32", used_by = "eye,logik", note = "TileMapState.mapOrientation" },
  FLAT_VIEW_MODE = { pattern = "0F B6 4A 4C 0F B6 42 4E 56 8B 35 ? ? ? ? 83 E1 07", disp_offset = 11, kind = "abs_imm32", addend = 28, used_by = "logik", note = "TileMapState.mapOrientation+0x1C (flatViewMode)" },
  PLACE_RESULT_CODE = { pattern = "57 52 B9 ? ? ? ? C7 05 ? ? ? ? 00 00 00 00 C7 05 ? ? ? ? 01 00 00 00", disp_offset = 9, kind = "abs_imm32", used_by = "logik", note = "TileMapState.placeResultCode" },
  PLACE_RESULT_REASON = { pattern = "6A 04 51 B9 ? ? ? ? C7 05 ? ? ? ? 00 00 00 00 C7 05 ? ? ? ? 00 00 00 00", disp_offset = 10, kind = "abs_imm32", used_by = "logik", note = "TileMapState.placeResultReason" },
  RUBBLE_FLAG = { pattern = "57 8D 3C 30 66 C7 87 E4 00 00 00 03 00 83 3D ? ? ? ? 00 BD 01 00 00 00", disp_offset = 15, kind = "abs_imm32", used_by = "init", note = "TileMapState.destroyNoRubbleFlag" },
  PLACE_CHECK_FLAG = { pattern = "8B CE E8 ? ? ? ? 8B 4C 24 30 C7 05 ? ? ? ? 00 00 00 00 8B 96 ? ? ? ?", disp_offset = 13, kind = "abs_imm32", used_by = "logik", note = "TileMapState.placeCheckFlag" },

  -- === Static Defined Data, Rendering, Costs & Viewport ===
  BUILDING_DEFINED_DATA = { pattern = "8B E9 E9 ? ? ? ? 0F BF 86 ? ? ? ? 8A 80 ? ? ? ? 3A C3", disp_offset = 16, kind = "abs_imm32", used_by = "logik", note = "DAT_BuildingDefinedData" },
  BUILDING_TYPE_RUBBLE_TABLE = { pattern = "75 21 0F BF 4E FC 33 D2 39 14 8D ? ? ? ? 57", disp_offset = 11, kind = "abs_imm32", used_by = "init", note = "DAT_BuildingDefinedData.rubbleTable" },
  START_GOLD_BASE = { pattern = "A1 ? ? ? ? 8D 14 81 03 D0 8B 04 D5 ? ? ? ? 0F AF C6 50 B9 ? ? ? ? E8 ? ? ? ? A1 ? ? ? ?", disp_offset = 13, kind = "abs_imm32", addend = 48, used_by = "logik", note = "SkirmishStartGoldTable (basePtr+0x30)" },
  PLAYER_COLORS = { pattern = "6A 13 B9 ? ? ? ? E8 ? ? ? ? 8B 15 ? ? ? ? A1 ? ? ? ? 8B 0D ? ? ? ?", disp_offset = 14, kind = "abs_imm32", used_by = "eye", note = "DAT_BlendingDefinedData.PlayerSlotUnitColor" },
  TREE_GROWTH_DATA = { pattern = "03 44 24 30 83 C6 FF 03 C0 0F B7 94 00 ? ? ? ? 66 89 91 96 00 00 00", disp_offset = 13, kind = "abs_imm32", used_by = "eye", note = "DAT_OrganismDefinedData+0xA4" },
  UI_DRAG_DROP_DATA = { pattern = "89 3D ? ? ? ? 89 3D ? ? ? ? 5F C7 05 ? ? ? ? 01 00 00 00 C7 05 ? ? ? ? 01 00 00 00", disp_offset = 15, kind = "abs_imm32", used_by = "logik", note = "DAT_UIDragDropDefinedData" },
  UNIT_PROPERTIES = { pattern = "83 E2 07 03 C2 C1 F8 03 0F BE 90 ? ? ? ? 89 96 5C 06 00 00", disp_offset = 11, kind = "abs_imm32", used_by = "eye", note = "DAT_UnitPropertiesDefinedData" },
  GM_FIRST_PICTURE = { pattern = "2B D0 66 89 91 ? ? ? ? 0F BF 81 ? ? ? ? 8B 04 85 ? ? ? ? 0F BF 91 ? ? ? ?", disp_offset = 19, kind = "abs_imm32", used_by = "eye", note = "GMFirstPictureIndex[240]" },
  DIALOG_PURPOSE = { pattern = "C3 6A 0B B9 ? ? ? ? C7 05 ? ? ? ? 09 00 00 00 E8 ? ? ? ?", disp_offset = 10, kind = "abs_imm32", used_by = "logik", note = "DAT_MenuTextInputState.DAT_MenuOptionsActionParameter" },
  WINDOW_DD = { pattern = "B9 ? ? ? ? E8 ? ? ? ? 55 B9 ? ? ? ? E8 ? ? ? ? 68 ? ? ? ? 6A 0F", disp_offset = 12, kind = "abs_imm32", used_by = "init,logik", note = "DAT_WindowAndDirectDraw" },
  WINDOW_DD_ZOOM_DIRTY = { pattern = "89 3D ? ? ? ? 5F C7 05 ? ? ? ? 01 00 00 00 C7 05 ? ? ? ? 01 00 00 00 5E", disp_offset = 19, kind = "abs_imm32", used_by = "logik", note = "DAT_WindowAndDirectDraw+0xC0" },
  WINDOW_DD_MENU_DESC = { pattern = "A1 ? ? ? ? 8B 08 8B 51 64 68 ? ? ? ? 57 50 FF D2 3D C2 01 76 88 75 2D", disp_offset = 11, kind = "abs_imm32", used_by = "logik", note = "DAT_WindowAndDirectDraw+0x104" },
  WINDOW_DD_MAP_DESC = { pattern = "A1 ? ? ? ? 8B 08 8B 51 64 68 ? ? ? ? 57 50 FF D2 3D C2 01 76 88 75 31", disp_offset = 11, kind = "abs_imm32", used_by = "logik", note = "DAT_WindowAndDirectDraw+0x170" },
  BUILDING_COSTS = { pattern = "03 C0 53 57 8B B8 ? ? ? ? 85 FF", disp_offset = 6, kind = "abs_imm32", used_by = "logik", note = "DAT_BuildingCosts" },
  VIEWPORT_STATE = { pattern = "51 89 4C 24 1C 50 B9 ? ? ? ? 89 44 24 24", disp_offset = 7, kind = "abs_imm32", used_by = "logik", note = "DAT_ViewportRenderState" },
  VIEWPORT_HUD_HIDDEN = { pattern = "57 8B F8 0F AF 79 30 A1 ? ? ? ? 83 C0 FB", disp_offset = 8, kind = "abs_imm32", used_by = "logik", note = "DAT_ViewportRenderState+0x88" },
  VIEWPORT_ZOOMED_OUT = { pattern = "BE 04 00 00 00 3B C6 75 3A 39 2D ? ? ? ? 89 1D ? ? ? ?", disp_offset = 11, kind = "abs_imm32", used_by = "logik", note = "DAT_ViewportRenderState+0x90" },

  -- === Win32 Import Address Table (IAT) Slots ===
  IAT_EXITPROCESS = { pattern = "E8 ? ? ? ? 59 FF 74 24 04 FF 15 ? ? ? ? CC", disp_offset = 12, kind = "abs_imm32", used_by = "logik", note = "KERNEL32!ExitProcess IAT slot" },
  IAT_SETWINDOWPOS = { pattern = "8B 8E AC 00 00 00 6A FE 51 FF 15 ? ? ? ? 8B 96 AC 00 00 00", disp_offset = 11, kind = "abs_imm32", used_by = "init,logik", note = "USER32!SetWindowPos IAT slot" },
  IAT_GETFOREGROUNDWINDOW = { pattern = "75 0F C7 05 ? ? ? ? 01 00 00 00 E9 ? ? ? ? FF 15 ? ? ? ? 3B 86 AC 00 00 00", disp_offset = 19, kind = "abs_imm32", used_by = "init", note = "USER32!GetForegroundWindow IAT slot" },

  -- === Engine Functions & Patch Sites ===
  FN_DESTROY_BUILDING = { pattern = "53 8B 5C 24 08 8B C3 69 C0 2C 03 00 00 55 56 8B F1 57", disp_offset = 0, kind = "fn_start", used_by = "init", note = "BuildingsState::destroyBuilding" },
  FN_MENU_MAIN_CLICK = { pattern = "8B 44 24 04 83 C0 FF 83 F8 08", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MenuItemActionHandler_MainMenu_Main" },
  FN_RESET_AI_VAR = { pattern = "8B 54 24 04 8D 42 FF 83 EC 24", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "Synchrony::resetAiVar" },
  FN_PLACE_RANDOM_START = { pattern = "53 8B 5C 24 08 33 C0 8D 4B FF", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "Synchrony::placeRandomStart" },
  FN_LOBBY_SKIRMISH_TYPE_AND_BALANCE = { pattern = "83 3D ? ? ? ? 00 0F 85 ? ? ? ? 83 3D ? ? ? ? 00 74 7B", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "LobbyMenu_SkirmishTypeAndBalance" },
  FN_LOBBY_MAP_SELECT_TABLE = { pattern = "A1 ? ? ? ? 83 F8 78 74 38 83 F8 76", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "LobbyMenu_MapSelectTable" },
  FN_LOBBY_MAP_SELECT_SCROLLBAR = { pattern = "83 3D ? ? ? ? 00 8B 44 24 08 B9 01 00 00 00", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "LobbyMenu_MapSelectScrollbar" },
  FN_SELECT_CRUSADE_MAIN = { pattern = "8B 44 24 04 83 F8 FF 75 0F", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "SelectCrusade_Main" },
  FN_SP_MAP_CHOICE_BUTTONS = { pattern = "33 D2 39 15 ? ? ? ? 0F 85 ? ? ? ? 8B 44 24 04", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "SingleplayerMapChoice_ButtonsAndHands" },
  FN_NEW_MAP_TYPE_BUTTONS = { pattern = "83 3D ? ? ? ? 00 0F 85 ? ? ? ? 83 3D ? ? ? ? FF 0F 85 ? ? ? ? 8B 44 24 04", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "NewMapMaptype_Buttons" },
  FN_NEW_MAP_SIZE_BUTTONS = { pattern = "83 3D ? ? ? ? 00 0F 85 ? ? ? ? 83 3D ? ? ? ? FF 0F 85 ? ? ? ? 8B 4C 24 04", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "NewMapMapsize_Buttons" },
  FN_EDITOR_LANDSCAPING_CAT = { pattern = "8B 44 24 04 83 F8 FF 75 16", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MapEditorLandscaping_CategoryButtons" },
  FN_EDITOR_LANDSCAPING_GEN = { pattern = "8B 44 24 04 3D 4B 01 00 00 0F 8F ? ? ? ?", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MapEditorLandscaping_GeneralButtons" },
  FN_CUSTOM_SCENARIOS_MAIN = { pattern = "8B 44 24 04 83 C0 FF 83 F8 04 0F 87 ? ? ? ? FF 24 85 ? ? ? ? 6A 09", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "CustomScenarios_Main" },
  FN_LOBBY_MAP_SELECT_HEADER = { pattern = "51 8B 44 24 08 85 C0 89 04 24", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "LobbyMenu_MapSelectHeader" },
  FN_LOBBY_PLAYER_LIST_BUTTONS = { pattern = "83 3D ? ? ? ? 00 0F 85 ? ? ? ? A1 ? ? ? ? 83 F8 78 0F 84 ? ? ? ? 8B 4C 24 04", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "LobbyMenu_PlayerListAndNpcButtons" },
  FN_LAUNCH_SKIRMISH_GAME = { pattern = "55 8B EC 83 E4 F8 81 EC 84 0D 00 00", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "Actions::launchSkirmishGame" },
  FN_LOBBY_START_BUTTON_CLICK = { pattern = "57 33 FF 39 3D ? ? ? ? 75 4B 39 3D ? ? ? ?", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "LobbyMenu_LobbyscreenStartButtonClick" },
  FN_SP_MAP_CHOICE_TABLE = { pattern = "81 EC F4 03 00 00 A1 ? ? ? ? 33 C4 89 84 24 F0 03 00 00 8B 84 24 F8 03 00 00 8B 0D ? ? ? ?", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "SingleplayerMapChoice_MapTable" },
  FN_EDITOR_PROPERTIES_BUTTONS = { pattern = "55 33 ED 39 2D ? ? ? ? 0F 85 ? ? ? ? 56", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MapEditorProperties_MainButtons" },
  FN_PROCESS_GAME_TICK = { pattern = "83 3D ? ? ? ? 00 56 8B F1 C7 05 ? ? ? ? 00 00 00 00", disp_offset = 0, kind = "fn_start", used_by = "init", note = "GameState::processGameTick" },
  FN_INIT_RNG = { pattern = "53 56 8B F1 8B 46 04 57", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "RNG::init" },
  FN_CHANGE_MENU_VIEW = { pattern = "55 8B 6C 24 08 83 FD 17", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "GameCore::changeMenuView" },
  FN_RENDER_BLT_AND_FLIP = { pattern = "81 EC F4 07 00 00 A1 ? ? ? ? 33 C4", disp_offset = 0, kind = "fn_start", used_by = "init", note = "WindowAndDirectDraw::renderBltAndFlip" },
  FN_WINDOW_BLT = { pattern = "83 EC 20 A1 ? ? ? ? 8B 15 ? ? ? ? 89 04 24", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "WindowAndDirectDraw::blt" },
  FN_TOGGLE_HUD_BAR = { pattern = "A1 ? ? ? ? 83 F8 0E 74 09 83 F8 0C 0F 85 ? ? ? ? 83 3D ? ? ? ? 00", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "GameCore::hideOrShowHudBar" },
  FN_TAKE_SCREENSHOT = { pattern = "6A FF 68 ? ? ? ? 64 A1 00 00 00 00 50 81 EC C0 08 00 00", disp_offset = 0, kind = "fn_start", used_by = "init", note = "WindowAndDirectDraw::takeScreenshot" },
  FN_TRANSLATE_SENDER = { pattern = "8B 91 18 06 00 00 33 C0 85 D2", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "GameSynchronyState::translateMultiplayerIDsIntoPlayerIDs" },
  FN_SETUP_LOBBY = { pattern = "83 EC 1C 53 33 DB 55 56", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "GameSynchronyState::setupLobby" },
  FN_QUEUE_COMMAND = { pattern = "E9 ? ? ? ? 6A 04 B9 ? ? ? ? C7 05 ? ? ? ? 00 00 00 00 E8 ? ? ? ? 6A 2C", disp_offset = 23, kind = "rel32_call", used_by = "logik", note = "GameSynchronyState::queueGameCommand" },
  PATCH_COMMAND_DISPATCH_CALL = { pattern = "8B 04 95 ? ? ? ? FF D0 8B 8E ? ? ? ? 69 C9 F8 04 00 00", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "GameSynchronyState command dispatch indirect call site" },
  FN_MENU_OPTIONS_CLICK = { pattern = "8B 44 24 04 83 C0 FC 83 F8 29", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MenuItemActionHandler_OptionsMenu" },
  FN_MENU_SAVELOAD_CLICK = { pattern = "81 EC F4 03 00 00 A1 ? ? ? ? 33 C4 89 84 24 F0 03 00 00 8B 84 24 F8 03 00 00 83 C0 02", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MenuItemActionHandler_SaveLoadMap" },
  FN_MENU_DIALOG_CLICK = { pattern = "8B 44 24 04 83 E8 16 53", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MenuItemActionHandler_General_YesNoDialog" },
  FN_MENU_PAUSE_OPTIONS_CLICK = { pattern = "56 8B 74 24 08 8D 46 FE", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "MenuItemActionHandler_PauseOptions" },
  FN_CAN_PLAYER_NAVIGATE = { pattern = "81 EC 6C 09 00 00 8B 84 24 74 09 00 00 56", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "PathFindingState::calculateCanPlayerUnitsNavigate" },
  FN_CAN_NAVIGATE_TILE = { pattern = "83 EC 08 53 8B 5C 24 18", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "PathFindingState::canNavigateFunction" },
  FN_AI_LORD_SELECT_MAIN = { pattern = "8B 44 24 04 83 F8 64 75 15", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "AiLordSelect_Main" },
  FN_ROUNDTABLE_MAIN = { pattern = "83 3D ? ? ? ? 00 0F 84 ? ? ? ? 8B 44 24 04", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "Roundtable_Main" },
  FN_EDIT_SCENARIO_BUTTONS = { pattern = "83 EC 10 A1 ? ? ? ? 33 C4 89 44 24 0C 83 3D ? ? ? ? FF 0F 85 ? ? ? ? 8B 44 24 14", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "EditScenario_BaseMenuButtons" },
  FN_SETUP_SKIRMISH_MODE = { pattern = "8B 44 24 04 8B 0D ? ? ? ? 8D 04 C0 C1 E0 04", disp_offset = 0, kind = "fn_start", used_by = "init", note = "SetupSkirmishMode" },
  FN_SCENARIO_DESCRIPTION_MAIN = { pattern = "83 EC 68 A1 ? ? ? ? 33 C4 89 44 24 64 56 33 F6", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "ScenarioDescription_Main" },
  FN_SET_VIEWPORT_ZOOM = { pattern = "8B 81 B0 00 00 00 8B 51 7C 56", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "ViewportRenderState::setZoom" },
  FN_CENTER_VIEWPORT = { pattern = "8B 44 24 08 8D 04 40 8B 94 81 ? ? ? ?", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "ViewportRenderState::centerOnTile" },
  FN_APPLY_AIV = { pattern = "83 EC 24 8B 44 24 28 69 C0 98 6D 00 00", disp_offset = 0, kind = "fn_start", used_by = "init", note = "AIVState::applyAIV" },
  FN_TRY_PLACE_AIV = { pattern = "53 55 56 8B F1 57 8D 86 ? ? ? ?", disp_offset = 0, kind = "fn_start", used_by = "init", note = "AIVState::tryPlaceAIVAndReturnFitPercentage" },
  FN_SET_FLAT_VIEW = { pattern = "83 B9 ? ? ? ? 00 B8 02 00 00 00 75 04", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "TileMapState::setFlatView" },
  FN_SET_MAP_OVERLAY = { pattern = "8B 44 24 04 3B 81 ? ? ? ? 74 0C", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "TileMapState::setMapOverlay" },
  FN_ROTATE_MAP = { pattern = "8B 44 24 04 89 81 ? ? ? ? C2 04 00", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "TileMapState::rotateMap" },
  FN_CHECK_BUILDING_PLACEMENT = { pattern = "83 EC 2C 53 55 8B 6C 24 40", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "TileMapState::checkBuildingPlacement" },
  FN_PLACE_BUILDING = { pattern = "83 EC 08 53 55 8B 6C 24 18 56 8B F1", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "TileMapState::placeBuilding" },
  FN_GIVE_TRIBE_MOVE = { pattern = "83 EC 34 33 C0 55 8B 6C 24 44", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "TribesState::giveTribeMoveInstruction" },
  FN_DISBAND_PLAYER_UNITS = { pattern = "0F B6 89 ? ? ? ? FF 24 8D ? ? ? ? 50 B9 ? ? ? ? E8 ? ? ? ? EB 58", disp_offset = 21, kind = "rel32_call", used_by = "logik", note = "UnitsState::disbandPlayerUnits" },
  FN_KILL_ALL_PLAYER_UNITS = { pattern = "56 BE 01 00 00 00 39 31 8B D6", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "UnitsState::killAllPlayerUnits" },
  FN_SET_DESTINATION_FOR_UNIT = { pattern = "83 EC 08 8B 44 24 0C 8B D0", disp_offset = 0, kind = "fn_start", used_by = "eye,logik", note = "UnitsState::setDestinationForUnit" },
  FN_SPAWN_UNIT = { pattern = "53 8B D9 B9 01 00 00 00", disp_offset = 0, kind = "fn_start", used_by = "logik", note = "UnitsState::spawnUnit" },

}

M.SIGNATURES = SIGNATURES

M.GROUPS = {
  eye = { "PLAYERS", "TICK", "WEEK", "MONTH", "YEAR", "TEAMS", "VIEW", "UNITS_STATE", "UNITS", "BUILDING_COUNT", "BUILDINGS", "ENTITY_COUNT", "ENTITIES", "TREE_COUNT", "TREES", "ROCKS", "NO_CLIMBING", "GAME_MODE", "FULL_ID", "CURRENT_AI", "MAP_NAME", "SEED", "ROWS_TABLE", "ROWS", "TILE_MAP", "TILE_HEIGHT_Y_OFFSET", "TILE_GFX", "TILE_ALPHA_GFX", "TILE_PILLAR_GFX", "TILE_WALL_GFX", "TILE_RANDOM", "LOGIC", "TILE_LOGIC2", "TILE_ORGANISM", "TILE_BUILDINGS", "HEIGHTS", "TILE_WALL_OWNER", "TILE_SHOW_HI", "TILE_MISC_DISPLAY", "TILE_DAMAGE", "TILE_PATH_CONN", "LINKS", "TILE_MAP_ORIENTATION", "PLAYER_COLORS", "TREE_GROWTH_DATA", "UNIT_PROPERTIES", "GM_FIRST_PICTURE", "FN_SET_DESTINATION_FOR_UNIT" },
  init = { "TICK", "CURRENT_TRAIL_TYPE", "UNITS_STATE", "BUILDINGS_STATE", "AIV_MANAGER", "RUBBLE_FLAG", "BUILDING_TYPE_RUBBLE_TABLE", "WINDOW_DD", "IAT_SETWINDOWPOS", "IAT_GETFOREGROUNDWINDOW", "FN_DESTROY_BUILDING", "FN_PROCESS_GAME_TICK", "FN_RENDER_BLT_AND_FLIP", "FN_TAKE_SCREENSHOT", "FN_SETUP_SKIRMISH_MODE", "FN_APPLY_AIV", "FN_TRY_PLACE_AIV" },
  logik = { "PLAYERS", "TICK", "GAME_OVER_FLAG", "TEAMS", "GAME_CORE", "VIEW", "GAME_CORE_MODE", "GAME_SPEED", "GAME_PAUSED", "UNITS_STATE", "UNITS", "BUILDINGS_STATE", "ENTITY_STATE", "ENTITY_COUNT", "TRIBES_STATE", "LANDSCAPE_STATE", "AIV_MANAGER", "PATHFINDING_STATE", "SYNCHRONY_STATE", "GAME_MODE", "IS_SKIRMISH_FLAG", "FULL_ID", "CURRENT_AI", "AI_VARIANT_ARRAY", "IS_MULTIPLAYER_FLAG", "MAP_NAME", "PLAYER_NAMES", "LOBBY_READY_ARRAY", "LOBBY_START_GOODS_MODE", "LOBBY_GOLD_BALANCE", "LOBBY_TEAMS_ARRAY", "LOBBY_START_POS_ARRAY", "TRIGGER_PLAYER_SLOT", "LOCAL_PLAYER_SLOT", "RNG_STATE", "RNG_VALUE2", "SEED", "RNG_COUNTER2", "RNG_COUNTER1", "ROWS_TABLE", "ROWS", "TILE_MAP", "TILE_GFX", "LOGIC", "TILE_LOGIC2", "TILE_BUILDINGS", "HEIGHTS", "TILE_BASE_HEIGHTS", "TILE_WALL_OWNER", "TILE_DAMAGE", "TILE_PATH_CONN", "LINKS", "TILE_MAP_ORIENTATION", "FLAT_VIEW_MODE", "PLACE_RESULT_CODE", "PLACE_RESULT_REASON", "PLACE_CHECK_FLAG", "BUILDING_DEFINED_DATA", "START_GOLD_BASE", "UI_DRAG_DROP_DATA", "DIALOG_PURPOSE", "WINDOW_DD", "WINDOW_DD_ZOOM_DIRTY", "WINDOW_DD_MENU_DESC", "WINDOW_DD_MAP_DESC", "BUILDING_COSTS", "VIEWPORT_STATE", "VIEWPORT_HUD_HIDDEN", "VIEWPORT_ZOOMED_OUT", "IAT_EXITPROCESS", "IAT_SETWINDOWPOS", "FN_MENU_MAIN_CLICK", "FN_RESET_AI_VAR", "FN_PLACE_RANDOM_START", "FN_LOBBY_SKIRMISH_TYPE_AND_BALANCE", "FN_LOBBY_MAP_SELECT_TABLE", "FN_LOBBY_MAP_SELECT_SCROLLBAR", "FN_SELECT_CRUSADE_MAIN", "FN_SP_MAP_CHOICE_BUTTONS", "FN_NEW_MAP_TYPE_BUTTONS", "FN_NEW_MAP_SIZE_BUTTONS", "FN_EDITOR_LANDSCAPING_CAT", "FN_EDITOR_LANDSCAPING_GEN", "FN_CUSTOM_SCENARIOS_MAIN", "FN_LOBBY_MAP_SELECT_HEADER", "FN_LOBBY_PLAYER_LIST_BUTTONS", "FN_LAUNCH_SKIRMISH_GAME", "FN_LOBBY_START_BUTTON_CLICK", "FN_SP_MAP_CHOICE_TABLE", "FN_EDITOR_PROPERTIES_BUTTONS", "FN_INIT_RNG", "FN_CHANGE_MENU_VIEW", "FN_WINDOW_BLT", "FN_TOGGLE_HUD_BAR", "FN_TRANSLATE_SENDER", "FN_SETUP_LOBBY", "FN_QUEUE_COMMAND", "PATCH_COMMAND_DISPATCH_CALL", "FN_MENU_OPTIONS_CLICK", "FN_MENU_SAVELOAD_CLICK", "FN_MENU_DIALOG_CLICK", "FN_MENU_PAUSE_OPTIONS_CLICK", "FN_CAN_PLAYER_NAVIGATE", "FN_CAN_NAVIGATE_TILE", "FN_AI_LORD_SELECT_MAIN", "FN_ROUNDTABLE_MAIN", "FN_EDIT_SCENARIO_BUTTONS", "FN_SCENARIO_DESCRIPTION_MAIN", "FN_SET_VIEWPORT_ZOOM", "FN_CENTER_VIEWPORT", "FN_SET_FLAT_VIEW", "FN_SET_MAP_OVERLAY", "FN_ROTATE_MAP", "FN_CHECK_BUILDING_PLACEMENT", "FN_PLACE_BUILDING", "FN_GIVE_TRIBE_MOVE", "FN_DISBAND_PLAYER_UNITS", "FN_KILL_ALL_PLAYER_UNITS", "FN_SET_DESTINATION_FOR_UNIT", "FN_SPAWN_UNIT" },
}

local function u32(v)
  return v & 0xFFFFFFFF
end

local function s32(v)
  v = v & 0xFFFFFFFF
  if v >= 0x80000000 then return v - 0x100000000 end
  return v
end

local function is_callable(v)
  local tv = type(v)
  if tv == "function" then return true end
  if tv == "userdata" or tv == "table" then
    local mt = getmetatable(v)
    return type(mt) == "table" and mt.__call ~= nil
  end
  return false
end

local function get_core(opts)
  local c = (type(opts) == "table" and opts.core) or core
  if type(c) ~= "table" and type(c) ~= "userdata" then
    error("aob_addresses: UCP core table is required (hardcoded address fallbacks are forbidden)", 0)
  end
  if not is_callable(c.AOBScan) and not is_callable(c.scanForAOB) then
    error("aob_addresses: core.AOBScan or core.scanForAOB is required (hardcoded address fallbacks are forbidden)", 0)
  end
  if not is_callable(c.readInteger) then
    error("aob_addresses: core.readInteger is required", 0)
  end
  return c
end

-- Per-core caches (auto-isolated when tests bind a fresh mock core).
local symbol_cache = setmetatable({}, { __mode = "k" })
local pattern_cache = setmetatable({}, { __mode = "k" })

local function cache_for(store, c)
  local bucket = store[c]
  if not bucket then
    bucket = {}
    store[c] = bucket
  end
  return bucket
end

local function scan_unique(c, name, pattern, scan_start, scan_end)
  local pcache = cache_for(pattern_cache, c)
  local cache_key = pattern .. "|" .. tostring(scan_start) .. "|" .. tostring(scan_end)
  local cached = pcache[cache_key]
  if cached ~= nil then return cached end

  local has_aob = is_callable(c.AOBScan)
  local has_scan = is_callable(c.scanForAOB)
  local ok, first
  if scan_start == nil and scan_end == nil and has_aob then
    ok, first = pcall(c.AOBScan, pattern)
  elseif has_scan then
    ok, first = pcall(c.scanForAOB, pattern, scan_start, scan_end)
  else
    ok, first = pcall(c.AOBScan, pattern, scan_start, scan_end)
  end

  if not ok or type(first) ~= "number" or first == 0 then
    error(string.format("aob_addresses: signature '%s' matched 0 sites (pattern: %s)", tostring(name), tostring(pattern)), 0)
  end
  first = u32(first)

  -- Strict uniqueness check: search strictly after the first match.
  local ok2, second
  if has_scan then
    ok2, second = pcall(c.scanForAOB, pattern, first + 1, scan_end)
  else
    ok2, second = pcall(c.AOBScan, pattern, first + 1, scan_end)
  end
  if ok2 and type(second) == "number" and second ~= 0 then
    second = u32(second)
    if second > first then
      error(string.format(
        "aob_addresses: signature '%s' is ambiguous (matched at 0x%08X and 0x%08X; pattern: %s)",
        tostring(name), first, second, tostring(pattern)), 0)
    end
  end

  pcache[cache_key] = first
  return first
end

function M.resolve_spec(name, spec, opts)
  if type(spec) ~= "table" or type(spec.pattern) ~= "string" then
    error(string.format("aob_addresses: invalid signature spec for '%s'", tostring(name)), 0)
  end
  local c = get_core(opts)
  local scan_start = type(opts) == "table" and opts.scan_start or nil
  local scan_end = type(opts) == "table" and opts.scan_end or nil
  local match_va = scan_unique(c, name, spec.pattern, scan_start, scan_end)
  local disp = spec.disp_offset or 0
  local addend = spec.addend or 0
  local kind = spec.kind
  local resolved

  if kind == "fn_start" then
    resolved = u32(match_va + disp + addend)
  elseif kind == "abs_imm32" then
    local raw = c.readInteger(match_va + disp)
    if type(raw) ~= "number" then
      error(string.format("aob_addresses: failed to read abs_imm32 for '%s' at 0x%08X", tostring(name), match_va + disp), 0)
    end
    resolved = u32(u32(raw) + addend)
  elseif kind == "rel32_call" then
    local raw = c.readInteger(match_va + disp)
    if type(raw) ~= "number" then
      error(string.format("aob_addresses: failed to read rel32_call for '%s' at 0x%08X", tostring(name), match_va + disp), 0)
    end
    resolved = u32(match_va + disp + 4 + s32(raw) + addend)
  else
    error(string.format("aob_addresses: unsupported kind '%s' for '%s'", tostring(kind), tostring(name)), 0)
  end

  if resolved == 0 then
    error(string.format("aob_addresses: symbol '%s' resolved to null address 0x00000000", tostring(name)), 0)
  end
  return resolved
end

function M.resolve(name, opts)
  local spec = SIGNATURES[name]
  if not spec then
    error(string.format("aob_addresses: unknown symbol '%s'", tostring(name)), 0)
  end
  local c = get_core(opts)
  local scache = cache_for(symbol_cache, c)
  local cached = scache[name]
  if cached ~= nil then return cached end
  local resolved = M.resolve_spec(name, spec, opts)
  scache[name] = resolved
  return resolved
end

function M.resolve_all(names, opts)
  local c = get_core(opts)
  local list = names
  if list == nil then
    list = {}
    for k in pairs(SIGNATURES) do list[#list + 1] = k end
    table.sort(list)
  end
  local out, errors = {}, {}
  for i = 1, #list do
    local name = list[i]
    local ok, val = pcall(M.resolve, name, opts)
    if ok then
      out[name] = val
    else
      errors[#errors + 1] = tostring(val)
    end
  end
  if #errors > 0 then
    error("aob_addresses: failed to resolve " .. tostring(#errors) .. " symbol(s):\n  - " .. table.concat(errors, "\n  - "), 0)
  end
  return out
end

function M.resolve_group(group_name, opts)
  local list = M.GROUPS[group_name]
  if not list then
    error(string.format("aob_addresses: unknown group '%s'", tostring(group_name)), 0)
  end
  return M.resolve_all(list, opts)
end

function M.reset(opts)
  if type(opts) == "table" and opts.core ~= nil then
    symbol_cache[opts.core] = nil
    pattern_cache[opts.core] = nil
  else
    symbol_cache = setmetatable({}, { __mode = "k" })
    pattern_cache = setmetatable({}, { __mode = "k" })
  end
end

return M
