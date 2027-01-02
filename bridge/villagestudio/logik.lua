












local VS = ...

-- Zero-console fast IPC reply channel (#417 / #429):
-- Machine-to-machine replies go to ONE persistent open handle (ucp/villagestudio/antwort.log)
-- with a single buffered flush() per command batch, avoiding synchronous Win32 UCP Console
-- main-thread stalls (0.2-2 ms per log(INFO) line). Opt-in console mirror: create
-- ucp/villagestudio/console_ipc.txt to also mirror IPC lines to log(INFO).
local IPC = {
  replyPath    = "ucp/villagestudio/antwort.log",
  consoleOptIn = "ucp/villagestudio/console_ipc.txt",
  bufSize      = 1 << 16,
  kurzLongest  = 40000,
  file         = nil,
  pending      = {},
  pendingN     = 0,
  batchDepth   = 0,
  mirror       = nil,
  kurz         = {},
  kurzLen      = 0,
}

function IPC.consoleEnabled()
  if IPC.mirror == nil then
    local f = io.open(IPC.consoleOptIn, "r")
    if f then f:close(); IPC.mirror = true else IPC.mirror = false end
  end
  return IPC.mirror
end

function IPC.open()
  if IPC.file ~= nil then return IPC.file end
  local f = io.open(IPC.replyPath, "wb")
  if not f then return nil end
  if f.setvbuf then pcall(f.setvbuf, f, "full", IPC.bufSize) end
  IPC.file = f
  return f
end

function IPC.flush()
  local count = IPC.pendingN
  if count == 0 then return true end
  local rawLines = IPC.pending
  local payload = table.concat(rawLines, "\n", 1, count) .. "\n"
  IPC.pending = {}
  IPC.pendingN = 0
  local f = IPC.open()
  if not f then
    if not IPC.consoleEnabled() then
      for i = 1, count do
        log(INFO, (rawLines[i]:gsub("^%[villagestudio%]: ", "", 1)))
      end
    end
    return false
  end
  local okW = f:write(payload)
  local okF = okW and (f.flush == nil or f:flush())
  if not (okW and okF) then
    pcall(f.close, f)
    IPC.file = nil
    f = io.open(IPC.replyPath, "ab")
    if not f then return false end
    if f.setvbuf then pcall(f.setvbuf, f, "full", IPC.bufSize) end
    IPC.file = f
    okW = f:write(payload)
    okF = okW and (f.flush == nil or f:flush())
    return not not (okW and okF)
  end
  return true
end

function IPC.reply(line)
  local text = tostring(line)
  if IPC.consoleEnabled() then
    log(INFO, text)
  end
  local n = IPC.pendingN + 1
  IPC.pendingN = n
  IPC.pending[n] = "[villagestudio]: " .. text
  if IPC.batchDepth <= 0 then
    IPC.flush()
  end
end

function IPC.warn(line)
  local text = tostring(line)
  log(WARNING, text)
  local n = IPC.pendingN + 1
  IPC.pendingN = n
  IPC.pending[n] = "[villagestudio]: " .. text
  if IPC.batchDepth <= 0 then
    IPC.flush()
  end
end

function IPC.beginBatch()
  IPC.batchDepth = IPC.batchDepth + 1
end

function IPC.endBatch()
  if IPC.batchDepth > 0 then
    IPC.batchDepth = IPC.batchDepth - 1
  end
  if IPC.batchDepth <= 0 then
    IPC.batchDepth = 0
    IPC.flush()
  end
end

function IPC.flushKurz()
  if #IPC.kurz > 0 then
    IPC.reply(table.concat(IPC.kurz, " "))
    IPC.kurz = {}
    IPC.kurzLen = 0
  end
end

function IPC.kurzPeek(text)
  if IPC.kurzLen + #text > IPC.kurzLongest then IPC.flushKurz() end
  IPC.kurz[#IPC.kurz + 1] = text
  IPC.kurzLen = IPC.kurzLen + #text + 1
end








local LOGIK        = 0x01BF8368
local HOEHE        = 0x01D32C38
local GRUNDHOEHE   = 0x01D46648
local BESITZER     = 0x01D5A058
local SCHADEN      = 0x01DBC2A8
local KACHELGRENZE = 80400



local MAUERBIT = 0x100 | 0x200 | 0x800 | 0x10000 | 0x400000









local GEBAEUDE     = 0xF98520
local G_SCHRITT    = 0x32C
local G_ZUSTAND    = 0xE4
local G_TYP        = 0xE6
local G_BESITZER   = 0xEA

local G_LEBEN      = 0x120
local G_MAXLEBEN   = 0x122


local SPIELERDATEN = 0x0115BDF8
local SD_SCHRITT   = 0x39F4
local SD_WAREN     = 0x4D0




local KOSTEN       = 0x01124CF4
local KOSTENFELD   = { holz = 0, stein = 4, eisen = 8, pech = 12, gold = 16 }



local TICKZAEHLER  = 0x0117CADC
local TEMPO        = 0x1FE7DD8
local PAUSE        = 0x1FEA054


local tickPause    = nil


local ladePause    = nil

local lordWacht    = nil

local einheitWacht = nil
local tickLog      = nil

local festhalten   = {}
local angriffReserve = nil
local angriffSchlange = {}
local angriffWarten = nil
local schlangeTakt = nil
local auswahlZuletzt = {}
local auswahlGeklaert = {}
local letzteAuswahlDwords = {}
local auswahlTakt = nil

local TRIBES_BASE = 0x01667F78 + 40
local TRIBE_SIZE  = 0x334
local MAX_TRIBES  = 1249
local TRIBE_OWNER = 0x04
local TRIBE_STATE = 0x18
local MAX_UNIT_ID     = 2499
local MAX_BUILDING_ID = 1999
local MAX_BUILDINGS   = MAX_BUILDING_ID

-- OpenSHC exclusive array upper-bound helpers:
--   updateUnits.cpp:62-68 (< maxUnitCount, units[2500] valid IDs 1..2499)
--   countFarms.cpp:14 (< maxBuildingsCount, buildings[2000] valid IDs 1..1999)
local function einheitObergrenze(rawMax)
  local n = rawMax
  if n == nil then n = core.readInteger(0x01387F38) or 0 end
  if type(n) ~= "number" or n < 2 then return 0 end
  local hi = math.floor(n) - 1
  if hi > MAX_UNIT_ID then hi = MAX_UNIT_ID end
  return hi
end

local function gebaeudeObergrenze(rawMax)
  local n = rawMax
  if n == nil then n = core.readInteger(GEBAEUDE + 8) or 0 end
  if type(n) ~= "number" or n < 2 then return 0 end
  local hi = math.floor(n) - 1
  if hi > MAX_BUILDING_ID then hi = MAX_BUILDING_ID end
  return hi
end
local GATE_BUILDING_TYPES = { [45] = true, [46] = true, [47] = true }
local DRAWBRIDGE_BUILDING_TYPE = 49
-- OpenSHC Command-28 / placeBuilding orientation defense-in-depth (#443):
--   15 (MO_NONE): normal buildings render without sprite corruption across all 4 map rotations.
--    8 (CD_UPPER_LIMIT): the 7 wall-hugging workshops (aiPlaceAIVBuilding.cpp:201-206:
--       50 Fletcher, 75 Baker, 76 Brewer, 82 Poleturner, 83 Blacksmith, 84 Armourer, 85 Tanner).
--   Explicit orientations for stone/wood gates (101, 102, 140..147) and drawbridges (105).
local baueDrehung
do
  local NORMAL = 15
  local WERKSTATT = 8
  local WERKSTAETTEN = {
    [50] = true, [75] = true, [76] = true, [82] = true, [83] = true, [84] = true, [85] = true,
  }
  local EIGEN = {
    [101] = 0x50, [102] = 0x50, [105] = 0,
    [140] = 0, [141] = 2, [142] = 4, [143] = 6,
    [144] = 0x51, [145] = 0x50, [146] = 0x51, [147] = 0x50,
  }
  baueDrehung = function(mapper, rawRichtung)
    local mp = tonumber(mapper)
    local r = tonumber(rawRichtung)
    if mp == 101 or mp == 102 then
      if r == 0x50 or r == 0x51 then return r end
      return EIGEN[mp]
    end
    if mp == 105 then
      if r == 0 or r == 2 or r == 4 or r == 6 then return r end
      return 0
    end
    if mp ~= nil then
      local eigen = EIGEN[mp]
      if eigen ~= nil then return eigen end
      if WERKSTAETTEN[mp] then return WERKSTATT end
    end
    return NORMAL
  end
end
local SNAP_SOLDIER_TYPES = {
  [22] = true, [23] = true, [24] = true, [25] = true, [26] = true, [27] = true, [28] = true,
  [37] = true, [55] = true, [70] = true, [71] = true, [72] = true, [73] = true, [74] = true,
  [75] = true, [76] = true,
}
local ASSASSIN_SEEN_TILES = 20
local SNAP_TUNNELER_TYPE = 5
local SNAP_TUNNELER_UNDERGROUND_STATES = { [3] = true, [4] = true, [9] = true }
local TOWER_DEFAULT_CENTER_OFFSET = { [76] = 2, [77] = 2, [78] = 3 }

local START_GOLD_BASE = 0x00616680
local _startGoldBase = nil
local START_GOLD_MODES = { normal = 0, crusader = 1, deathmatch = 2 }
local START_GOLD_BALANCES = {
  majorHumanAdvantage = 0, minorHumanAdvantage = 1, noAdvantage = 2,
  minorComputerAdvantage = 3, majorComputerAdvantage = 4,
}
local STANCE_NAMES = {
  stand = 0, stand_ground = 0, halten = 0,
  defensive = 1, defend = 1, defensiv = 1,
  aggressive = 2, attack = 2, aggressiv = 2,
}
local GATE_NAMES = {
  close = 10, zu = 10,
  open = 11, auf = 11,
  auto = 12, none = 12,
}
local DRAWBRIDGE_NAMES = {
  close = 10, raise = 10, zu = 10,
  open = 11, lower = 11, auf = 11,
}
local TACTICAL_MAPS = {
  weapons = {
    bow = 17, bows = 17, bogen = 17,
    crossbow = 18, crossbows = 18, armbrust = 18,
    spear = 19, spears = 19, speer = 19,
    pike = 20, pikes = 20,
    mace = 21, maces = 21, keule = 21,
    sword = 22, swords = 22, schwert = 22,
  },
  workshopAllowed = {
    [12] = { [17] = true, [18] = true },
    [13] = { [21] = true, [22] = true },
    [14] = { [19] = true, [20] = true },
  },
  siegeUnits = {
    mangonel = 41,
    ballista = 61, tower_ballista = 61,
  },
  storageBuilding = {
    [2] = 10, [3] = 10, [4] = 10, [6] = 10, [7] = 10, [9] = 10,
    [10] = 19, [11] = 19, [12] = 19, [13] = 19,
    [14] = 10, [15] = 40, [16] = 10,
    [17] = 11, [18] = 11, [19] = 11, [20] = 11, [21] = 11, [22] = 11, [23] = 11, [24] = 11,
  },
  storageLimit = {
    [2] = 48, [3] = 16, [4] = 48, [6] = 48, [7] = 16, [9] = 32, [14] = 16, [16] = 32,
  },
  goods = {
    wood = 2, hops = 3, stone = 4, iron = 6, pitch = 7,
    wheat = 9, bread = 10, cheese = 11, meat = 12, fruit = 13, apple = 13,
    ale = 14, gold = 15, flour = 16, bow = 17, bows = 17,
    crossbow = 18, crossbows = 18, spear = 19, spears = 19,
    pike = 20, pikes = 20, mace = 21, maces = 21, sword = 22, swords = 22,
    leather = 23, leather_armor = 23, armor = 24, iron_armor = 24,
  },
}

local function resolveStartGoldBase()
  if _startGoldBase ~= nil then return _startGoldBase end
  local resolved = START_GOLD_BASE
  if type(core.AOBScan) == "function" then
    local ok, site = pcall(core.AOBScan,
      "8B 04 D5 ? ? ? ? EB 20 39 3C 9D ? ? ? ? 74 20 A1 ? ? ? ? 8B 15 ? ? ? ? 8D 14 82 03 D0 8B 04 D5 ? ? ? ? 0F AF C1")
    if ok and type(site) == "number" and site > 0 then
      local basePtr = core.readInteger(site + 3)
      local checkPtr = core.readInteger(site + 37)
      if type(basePtr) == "number" and basePtr > 0 then
        local candidate = basePtr + 48
        if checkPtr == candidate - 44 then
          resolved = candidate
        end
      end
    end
  end
  _startGoldBase = resolved
  return resolved
end

local zickzack     = nil





local UNITS_STATE  = 0x01387F38
local ADR_SETDEST  = 0x0053D3D0
local _setDest     = nil
local _platzFn     = nil
local _befehlFn    = nil
local _kannHin     = nil

local function aufKarte(x, y)
  if y < 0 or y >= 400 then return false end
  local first = y < 200 and (199 - y) or (y - 200)
  return x >= first and x < (400 - first)
end





local function ware(spieler, art)
  return core.readInteger(SPIELERDATEN + spieler * SD_SCHRITT + SD_WAREN + art * 4)
end

local function wareSetzen(spieler, art, menge)
  core.writeInteger(SPIELERDATEN + spieler * SD_SCHRITT + SD_WAREN + art * 4, menge)
end





local leereKI = {}
local function leereKITick()
  for sp, _ in pairs(leereKI) do
    for w = 2, 24 do wareSetzen(sp, w, 0) end
  end
end

local function tick()
  return core.readInteger(TICKZAEHLER) or 0
end

local ANGRIFF_DISPATCH = {
  wallAttackBit = 0x100,
  wallDecorBits = 0x200 | 0x800 | 0x10000 | 0x400000,
  rangedWallSiege = { [39] = true, [40] = true, [41] = true },
  seq = 0,
  max = 256,
  byRef = {},
  ring = {},
  pos = 0,
}

function ANGRIFF_DISPATCH.sanitizeRef(raw)
  if raw == nil then return nil end
  local s = tostring(raw):gsub("%s+", "_")
  if s == "" then return nil end
  return s
end

function ANGRIFF_DISPATCH.assignRef(a, cmdId)
  local raw = a.ref
  if raw == nil then raw = a.order_id end
  if raw == nil then raw = a.auftrags_id end
  if raw == nil then raw = a.token end
  local explicit = (raw ~= nil)
  if raw == nil then raw = cmdId end
  local ref = ANGRIFF_DISPATCH.sanitizeRef(raw)
  if ref == nil then
    ANGRIFF_DISPATCH.seq = ANGRIFF_DISPATCH.seq + 1
    ref = "q" .. tostring(ANGRIFF_DISPATCH.seq)
  end
  a._ref = ref
  a._explicitRef = explicit
  return ref
end

function ANGRIFF_DISPATCH.intVal(v, fallback)
  local n = tonumber(v)
  if n == nil or n ~= n or n == math.huge or n == -math.huge then
    return fallback
  end
  return math.floor(n)
end

function ANGRIFF_DISPATCH.format(rec)
  local iv = ANGRIFF_DISPATCH.intVal
  return string.format(
    "DISPATCH_RESULT ref=%s status=%s reason=%s art=%d target=%d uid=%d tile=%d x=%d y=%d adjusted=%s tribe=%d commands=%d tick=%d",
    tostring(rec.ref or ""),
    tostring(rec.status or "unknown"),
    tostring(rec.reason or "unknown"),
    iv(rec.art, 0),
    iv(rec.target, 0),
    iv(rec.uid, 0),
    iv(rec.tile, -1),
    iv(rec.x, -1),
    iv(rec.y, -1),
    rec.adjusted and "true" or "false",
    iv(rec.tribe, 0),
    iv(rec.commands, 0),
    iv(rec.tick, 0)
  )
end

function ANGRIFF_DISPATCH.store(rec)
  local ref = rec.ref
  if ref == nil or ref == "" then return end
  if ANGRIFF_DISPATCH.byRef[ref] == nil then
    ANGRIFF_DISPATCH.pos = (ANGRIFF_DISPATCH.pos % ANGRIFF_DISPATCH.max) + 1
    local evicted = ANGRIFF_DISPATCH.ring[ANGRIFF_DISPATCH.pos]
    if evicted ~= nil then ANGRIFF_DISPATCH.byRef[evicted] = nil end
    ANGRIFF_DISPATCH.ring[ANGRIFF_DISPATCH.pos] = ref
  end
  ANGRIFF_DISPATCH.byRef[ref] = rec
end

function ANGRIFF_DISPATCH.record(a, player, status, reason, info, emitLog)
  local ref = (type(a) == "table" and a._ref) or nil
  if ref == nil then
    if type(a) == "table" then
      ref = ANGRIFF_DISPATCH.assignRef(a, nil)
    else
      ANGRIFF_DISPATCH.seq = ANGRIFF_DISPATCH.seq + 1
      ref = "q" .. tostring(ANGRIFF_DISPATCH.seq)
    end
  end
  info = info or {}
  local rec = {
    ref = ref,
    player = tonumber(player) or (type(a) == "table" and tonumber(a._als)) or nil,
    status = status,
    reason = reason or "unknown",
    art = tonumber(info.art) or 0,
    target = tonumber(info.target) or 0,
    uid = tonumber(info.uid) or 0,
    tile = (info.tile ~= nil) and tonumber(info.tile) or -1,
    x = (info.x ~= nil) and tonumber(info.x) or -1,
    y = (info.y ~= nil) and tonumber(info.y) or -1,
    adjusted = info.adjusted == true,
    tribe = tonumber(info.tribe) or 0,
    commands = tonumber(info.commands) or 0,
    tick = (info.tick ~= nil) and tonumber(info.tick) or tick(),
  }
  ANGRIFF_DISPATCH.store(rec)
  if emitLog then
    IPC.reply(ANGRIFF_DISPATCH.format(rec))
  end
  return rec
end

function ANGRIFF_DISPATCH.readExpected(a)
  local rawUid = a.ziel_uid
  if rawUid == nil then rawUid = a.ziel_kennung end
  if rawUid == nil then rawUid = a.kennung end
  if rawUid == nil then rawUid = a.target_uid end
  if rawUid == nil then rawUid = a.uid end
  local rawKind = a.ziel_art
  if rawKind == nil then rawKind = a.target_kind end
  if rawKind == nil then rawKind = a.target_type end
  local expUid = (rawUid ~= nil) and tonumber(rawUid) or a._enqueuedUid
  local expKind = (rawKind ~= nil) and tonumber(rawKind) or a._enqueuedKind
  return expUid, expKind, (rawUid ~= nil or rawKind ~= nil)
end

function ANGRIFF_DISPATCH.snapshotAtEnqueue(a)
  local rawUid = a.ziel_uid
  if rawUid == nil then rawUid = a.ziel_kennung end
  if rawUid == nil then rawUid = a.kennung end
  if rawUid == nil then rawUid = a.target_uid end
  if rawUid == nil then rawUid = a.uid end
  local rawKind = a.ziel_art
  if rawKind == nil then rawKind = a.target_kind end
  if rawKind == nil then rawKind = a.target_type end
  if a.zelt ~= nil or a.gebaeude ~= nil then
    local bNr = tonumber(a.zelt ~= nil and a.zelt or a.gebaeude)
    if bNr ~= nil and bNr == math.floor(bNr) and bNr >= 1 and bNr <= MAX_BUILDING_ID then
      local b = GEBAEUDE + bNr * G_SCHRITT
      local st = core.readSmallInteger(b + G_ZUSTAND) or 0
      local uid = core.readInteger(b + 0xEC) or 0
      local kind = core.readSmallInteger(b + G_TYP) or 0
      if st ~= 0 and st ~= 3 then
        a._enqueuedActive = true
        if rawUid == nil and uid > 0 then a._enqueuedUid = uid end
        if rawKind == nil and kind > 0 then a._enqueuedKind = kind end
      end
    end
  elseif a.besetzen ~= nil or a.bemannen ~= nil or a.verlassen ~= nil or a.ziel ~= nil then
    local rawUnit = a.besetzen
    if rawUnit == nil then rawUnit = a.bemannen end
    if rawUnit == nil then rawUnit = a.verlassen end
    if rawUnit == nil then rawUnit = a.ziel end
    local eNr = tonumber(rawUnit)
    if eNr ~= nil and eNr == math.floor(eNr) and eNr >= 1 and eNr <= MAX_UNIT_ID then
      local eu = 0x0138854C + eNr * 1168
      local st = core.readSmallInteger(eu + 0x8C) or 0
      local dying = core.readSmallInteger(eu + 672) or 0
      local uid = core.readInteger(eu + 0x98) or 0
      local kind = core.readSmallInteger(eu + 0x8E) or 0
      if st ~= 0 and dying == 0 then
        a._enqueuedActive = true
        if rawUid == nil and uid > 0 then a._enqueuedUid = uid end
        if rawKind == nil and kind > 0 then a._enqueuedKind = kind end
      end
    end
  end
end

function ANGRIFF_DISPATCH.resolveOwnUnit(rawTarget, ich, expUid, expKind)
  local eNr = tonumber(rawTarget)
  if eNr == nil or eNr ~= math.floor(eNr) or eNr < 1 or eNr > MAX_UNIT_ID then
    return nil, 0, "target_gone", string.format("Einheit %s ausserhalb 1..%d", tostring(rawTarget), MAX_UNIT_ID)
  end
  local eu = 0x0138854C + eNr * 1168
  local eZustand = core.readSmallInteger(eu + 0x8C) or 0
  local eStirbt = core.readSmallInteger(eu + 672) or 0
  local eBesitzer = core.readSmallInteger(eu + 0x96) or -1
  local liveUid = core.readInteger(eu + 0x98) or 0
  local liveKind = core.readSmallInteger(eu + 0x8E) or 0
  if eZustand == 0 or eStirbt ~= 0 then
    return nil, liveUid, "target_gone", string.format(
      "Einheit %d ungueltig/sterbend (Zustand %d, stirbt %d, Besitzer %d, ich %d)",
      eNr, eZustand, eStirbt, eBesitzer, ich)
  end
  local idOk, idReason = ANGRIFF_DISPATCH.verifyTargetIdentity(liveUid, liveKind, expUid, expKind)
  if not idOk then
    return nil, liveUid, idReason, string.format(
      "Einheit %d Identitaet (%s: live uid %d typ %d, erwartet uid %s typ %s)",
      eNr, idReason, liveUid, liveKind, tostring(expUid), tostring(expKind))
  end
  if eBesitzer ~= ich then
    return nil, liveUid, "wrong_owner", string.format(
      "Einheit %d fremd (Zustand %d, stirbt %d, Besitzer %d, ich %d)",
      eNr, eZustand, eStirbt, eBesitzer, ich)
  end
  return eNr, liveUid, "ok", nil
end

function ANGRIFF_DISPATCH.verifyTargetIdentity(liveUid, liveKind, expUid, expKind)
  if expUid ~= nil and liveUid ~= expUid then
    if liveUid == 0 then
      return false, "target_gone"
    end
    if expKind ~= nil and liveKind ~= expKind then
      return false, "target_replaced"
    end
    return false, "uid_mismatch"
  end
  if expKind ~= nil and liveKind ~= expKind then
    return false, "target_replaced"
  end
  return true, "ok"
end

function ANGRIFF_DISPATCH.tileToXY(k)
  if type(k) ~= "number" or k ~= math.floor(k) or k < 0 or k >= KACHELGRENZE then
    return nil, nil
  end
  local lo, hi = 0, 399
  while lo <= hi do
    local mid = (lo + hi) // 2
    local start = core.readInteger(0x023372F8 + mid * 12 + 4) or 0
    local ende = (mid < 399) and (core.readInteger(0x023372F8 + (mid + 1) * 12 + 4) or KACHELGRENZE) or KACHELGRENZE
    if k < start then
      hi = mid - 1
    elseif k >= ende then
      lo = mid + 1
    else
      local x0 = core.readInteger(0x023372F8 + mid * 12) or 0
      local tx = x0 + (k - start)
      if tx >= x0 and aufKarte(tx, mid) then
        return tx, mid
      end
      return nil, nil
    end
  end
  return nil, nil
end

function ANGRIFF_DISPATCH.dropQueue(reason, t)
  for _, item in ipairs(angriffSchlange) do
    if not item._rallyExtend and item._ref ~= nil then
      ANGRIFF_DISPATCH.record(item, item._als, "superseded", reason, { commands = 0, tick = t }, item._explicitRef)
    end
  end
  angriffSchlange = {}
  angriffWarten = nil
end

local function gebaeudeAnzahl()
  local n = core.readInteger(GEBAEUDE + 8)
  if n == nil or n < 2 or n > (MAX_BUILDING_ID + 1) then return nil, n end
  return n
end




















local mauerwacht = {}

local function mauerwachtStart(schluessel, besitzer, zielHoehe, modus)
  local roh, hoechstJeArt, gefunden = {}, {}, 0
  for k = 0, KACHELGRENZE - 1 do
    if core.readByte(BESITZER + k) == besitzer then
      local lg = core.readInteger(LOGIK + k * 4)
      if (lg & MAUERBIT) ~= 0 then
        local h = core.readByte(HOEHE + k)
        roh[k] = { lg, h }
        local art = lg & MAUERBIT
        if hoechstJeArt[art] == nil or h > hoechstJeArt[art] then
          hoechstJeArt[art] = h
        end
        gefunden = gefunden + 1
      end
    end
  end

  local kacheln, genommen, zuNiedrig = {}, 0, 0
  for k, v in pairs(roh) do
    local gesund = hoechstJeArt[v[1] & MAUERBIT]
    local eigene = v[2]
    local ziel = zielHoehe or math.floor((gesund or eigene) / 2)
    if ziel < 1 then ziel = 1 end








    if eigene > ziel then
      kacheln[k] = { ziel, eigene }
      genommen = genommen + 1
    else
      zuNiedrig = zuNiedrig + 1
    end
  end

  mauerwacht[schluessel] = { kacheln = kacheln, anzahl = genommen,
                             wieder = 0, modus = modus or "halten" }
  log(INFO, string.format(
    "MAUERWACHT %s: %d von %d Kacheln uebernommen, %d zu niedrig (Lager, Torhaeuser, Baufelder - werden NIE angehoben). Zielhoehe %s, Modus %s.",
    tostring(schluessel), genommen, gefunden, zuNiedrig, tostring(zielHoehe or "halb"), modus or "halten"))
  return true
end

local function mauerwachtTick()
  for schluessel, w in pairs(mauerwacht) do
    for k, v in pairs(w.kacheln) do
      local h = core.readByte(HOEHE + k)
      if h < v[2] then
        if w.modus == "melden" then
          core.writeInteger(PAUSE, 1)
          log(INFO, string.format("TREFFER Tick %d | Kachel %d: Hoehe %d -> %d. SPIEL PAUSIERT.",
            tick(), k, v[2], h))
          mauerwacht[schluessel] = nil
          return
        elseif h ~= v[1] then
          core.writeByte(HOEHE + k, v[1])
          core.writeByte(SCHADEN + k, 0)
          w.wieder = w.wieder + 1
          if w.wieder <= 3 or w.wieder % 1000 == 0 then
            IPC.reply(string.format("MAUER Tick %d | Kachel %d auf %d gehalten (insgesamt %d).",
              tick(), k, v[1], w.wieder))
          end
        end
      end
    end
  end
end
















local gebaeudewacht = {}

local function gebaeudewachtTick()
  if next(gebaeudewacht) == nil then return end
  local maxB = gebaeudeObergrenze()
  if maxB < 1 then return end
  for spieler, w in pairs(gebaeudewacht) do
    for i = 1, maxB do
      local b = GEBAEUDE + i * G_SCHRITT
      local zustand = core.readSmallInteger(b + G_ZUSTAND)
      if zustand ~= 0 and core.readSmallInteger(b + G_BESITZER) == spieler then
        local leben = core.readSmallInteger(b + G_LEBEN)
        local maxLeben = core.readSmallInteger(b + G_MAXLEBEN)
        if leben ~= nil and maxLeben ~= nil and maxLeben > 0 then




          if zustand == 3 then
            core.writeSmallInteger(b + G_ZUSTAND, 1)
            core.writeSmallInteger(b + G_LEBEN, w.ziel)
            w.wieder = w.wieder + 1
            if w.wieder <= 5 or w.wieder % 200 == 0 then
              IPC.reply(string.format("GEBAEUDE Tick %d | Spieler %d Eintrag %d ZURUECKGEHOLT (war zerstoert), Leben %d.",
                tick(), spieler, i, w.ziel))
            end
          elseif leben < maxLeben and leben ~= w.ziel then
            core.writeSmallInteger(b + G_LEBEN, w.ziel)
            w.wieder = w.wieder + 1
            if w.wieder <= 3 or w.wieder % 500 == 0 then
              IPC.reply(string.format("GEBAEUDE Tick %d | Spieler %d Eintrag %d (Typ %d): Leben %d/%d -> %d (insgesamt %d).",
                tick(), spieler, i, core.readSmallInteger(b + G_TYP),
                leben, maxLeben, w.ziel, w.wieder))
            end
          end
        end
      end
    end
  end
end


























local EINHEITEN   = 0x0138854C
local E_SCHRITT   = 1168
local E_MAX       = 0x01387F38
local E_ZUSTAND   = 0x08C
local E_TYP       = 0x08E
local E_BESITZER  = 0x096
local E_UID       = 0x098
local E_X         = 0x0C4
local E_Y         = 0x0C6
local E_ZIEL_X    = 0x0C8
local E_ZIEL_Y    = 0x0CA
local E_ZIEL_KACHEL = 0x0D8
local E_LEBEN     = 0x3C8
local UT_LORD     = 55


local function eBelegt(i)
  return (core.readSmallInteger(EINHEITEN + i * E_SCHRITT + E_ZUSTAND) or 0) ~= 0
end














local function einheitenBericht()
  local rot = 0
  local function pruefe(nr, was, ok, gemessen)
    if not ok then rot = rot + 1 end
    log(INFO, string.format("  %d %s  %s   (%s)", nr, ok and "GRUEN" or "ROT  ", was, gemessen))
  end
  log(INFO, "=== TOTSCHLAGTEST Einheiten-Array ===")









  local n = core.readInteger(E_MAX)
  local nOk = n ~= nil and n >= 1 and n <= 2500
  pruefe(2, "maxUnitCount in 1..2500", nOk, "maxUnitCount = " .. tostring(n))
  if not nOk then n = 2500 end


  local jeBesitzer, jeTyp, lords = {}, {}, {}
  local belegt, schlechtTyp, schlechtOwner, letzter = 0, 0, 0, -1
  for i = 1, einheitObergrenze(n) do
    if eBelegt(i) then
      local b = EINHEITEN + i * E_SCHRITT
      local t = core.readSmallInteger(b + E_TYP) or -1
      local o = core.readSmallInteger(b + E_BESITZER) or -1
      belegt = belegt + 1
      jeBesitzer[o] = (jeBesitzer[o] or 0) + 1
      jeTyp[t] = (jeTyp[t] or 0) + 1
      if t == UT_LORD then lords[o] = (lords[o] or 0) + 1 end
      if t < 1 or t > 78 then schlechtTyp = schlechtTyp + 1; letzter = i end
      if o < 0 or o > 8 then schlechtOwner = schlechtOwner + 1; letzter = i end
    end
  end
  pruefe(1, "belegte Plaetze passen zu maxUnitCount (prueft die Basis)",
         belegt > 0 and belegt <= n and (n - belegt) <= 2,
         string.format("%d belegt, maxUnitCount %d", belegt, n))
  pruefe(3, "kein belegter Platz mit unsinnigem Typ/Besitzer (prueft die Schrittweite)",
         schlechtTyp == 0 and schlechtOwner == 0,
         string.format("%d belegt, %d Typ-, %d Besitzer-Ausreisser, zuletzt bei %d",
                       belegt, schlechtTyp, schlechtOwner, letzter))


  local fehler, txt, geprueft = 0, {}, 0
  for o = 1, 8 do
    if jeBesitzer[o] and jeBesitzer[o] > 5 then
      geprueft = geprueft + 1
      local k = lords[o] or 0
      txt[#txt+1] = string.format("S%d:%d", o, k)
      if k ~= 1 then fehler = fehler + 1 end
    end
  end
  pruefe(4, "jeder Spieler ab 1 hat genau einen Lord (Besitzer 0 = neutral, ausgenommen)",
         fehler == 0 and geprueft > 0,
         string.format("%d Spieler geprueft, Lords %s", geprueft,
                       #txt > 0 and table.concat(txt, " ") or "keine"))


  local ges = 0
  for _, k in pairs(lords) do ges = ges + k end
  pruefe(5, "hoechstens 9 Lords insgesamt", ges <= 9, "Lords gesamt = " .. ges)


  log(INFO, "--- belegte Einheiten je Besitzer ---")
  for o = 0, 8 do
    if jeBesitzer[o] then
      log(INFO, string.format("   Besitzer %d : %4d Einheiten, Lords: %d%s",
        o, jeBesitzer[o], lords[o] or 0, o == 0 and "   (neutral)" or ""))
    end
  end
  local liste = {}
  for t, k in pairs(jeTyp) do liste[#liste+1] = {t, k} end
  table.sort(liste, function(a, b) return a[2] > b[2] end)
  log(INFO, "--- haeufigste Typen ---")
  for i = 1, math.min(8, #liste) do
    log(INFO, string.format("   Typ %3d : %d", liste[i][1], liste[i][2]))
  end

  log(INFO, rot == 0
    and "=== ALLE GRUEN - Einheiten-Array im Spiel BESTAETIGT ==="
    or string.format("=== %d ROT - Array bleibt unbestaetigt ===", rot))
  return true
end


local function einheitenRoh(wieviele)
  wieviele = wieviele or 12
  local n = core.readInteger(E_MAX) or 2500
  IPC.reply(string.format("ROH: maxUnitCount = %s, Platz 0 logicalState = %s",
    tostring(n), tostring(core.readSmallInteger(EINHEITEN + E_ZUSTAND))))
  local gezeigt = 0
  for i = 1, einheitObergrenze(n) do
    if eBelegt(i) then
      local b = EINHEITEN + i * E_SCHRITT
      IPC.reply(string.format("   [%4d] zustand=%s typ=%s owner=%s uid=%s leben=%s", i,
        tostring(core.readSmallInteger(b + E_ZUSTAND)),
        tostring(core.readSmallInteger(b + E_TYP)),
        tostring(core.readSmallInteger(b + E_BESITZER)),
        tostring(core.readInteger(b + E_UID)),
        tostring(core.readInteger(b + E_LEBEN))))
      gezeigt = gezeigt + 1
      if gezeigt >= wieviele then break end
    end
  end
  return true
end





local function mauerDiagnose(bis)
  bis = math.min(bis or KACHELGRENZE, KACHELGRENZE)
  local mitBit, jeBesitzer = 0, {}
  for k = 0, bis - 1 do
    local lg = core.readInteger(LOGIK + k * 4)
    if lg ~= nil and (lg & MAUERBIT) ~= 0 then
      mitBit = mitBit + 1
      local b = core.readByte(BESITZER + k)
      jeBesitzer[b] = (jeBesitzer[b] or 0) + 1
    end
  end
  log(INFO, string.format("DIAGNOSE: %d Kacheln mit Mauerwerk.", mitBit))
  for b = 0, 16 do
    if jeBesitzer[b] then
      log(INFO, string.format("   Besitzerwert %2d : %5d Kacheln", b, jeBesitzer[b]))
    end
  end
  return true
end

local function gebaeudeBericht(spieler)
  local n, roh = gebaeudeAnzahl()
  if n == nil then
    IPC.warn(string.format("logik: Gebaeudeanzahl unplausibel (%s).", tostring(roh)))
    return false
  end
  local jeTyp, gesamt, verletzt = {}, 0, 0
  for i = 1, gebaeudeObergrenze(n) do
    local b = GEBAEUDE + i * G_SCHRITT
    local z = core.readSmallInteger(b + G_ZUSTAND)
    if z ~= 0 and z ~= 3 and core.readSmallInteger(b + G_BESITZER) == spieler then
      local t = core.readSmallInteger(b + G_TYP)
      jeTyp[t] = (jeTyp[t] or 0) + 1
      gesamt = gesamt + 1
      if core.readSmallInteger(b + G_LEBEN) < core.readSmallInteger(b + G_MAXLEBEN) then
        verletzt = verletzt + 1
      end
    end
  end
  IPC.reply(string.format("BESTAND Spieler %d: %d Gebaeude, davon %d beschaedigt.",
    spieler, gesamt, verletzt))
  for t = 0, 109 do
    if jeTyp[t] then
      IPC.reply(string.format("   Typ %3d : %3d Stueck", t, jeTyp[t]))
    end
  end
  return true
end

local function kostenBefehl(cmd)
  local typ = cmd.typ
  if type(typ) ~= "number" or typ < 0 or typ > 109 then
    IPC.warn("logik: 'typ' fehlt oder liegt ausserhalb 0-109.")
    return false
  end
  local basis = KOSTEN + typ * 20
  local vorher = {}
  for name, off in pairs(KOSTENFELD) do vorher[name] = core.readInteger(basis + off) end
  for name, off in pairs(KOSTENFELD) do
    if type(cmd[name]) == "number" then core.writeInteger(basis + off, cmd[name]) end
  end
  IPC.reply(string.format(
    "KOSTEN Typ %d: Holz %d->%d, Stein %d->%d, Eisen %d->%d, Pech %d->%d, Gold %d->%d",
    typ,
    vorher.holz,  core.readInteger(basis + 0),
    vorher.stein, core.readInteger(basis + 4),
    vorher.eisen, core.readInteger(basis + 8),
    vorher.pech,  core.readInteger(basis + 12),
    vorher.gold,  core.readInteger(basis + 16)))
  return true
end





local knopfZahlen = nil
local function bildSchreiben(wunsch)
    local W = 0x00F98338
    local welche = (wunsch.bild == "karte") and "karte" or "menue"
    local ptr = core.readInteger(W + (welche == "karte" and 0xD8 or 0xD4)) or 0











    local beschreibung = (welche == "karte") and 0x00F984A8 or 0x00F9843C
    local resY   = core.readInteger(beschreibung + 0x08) or 0
    local resX   = core.readInteger(beschreibung + 0x0C) or 0
    local zeile  = core.readInteger(beschreibung + 0x10) or (resX * 2)

    if resX < 1 or resY < 1 then
      resX = core.readInteger(W + 0x38) or 0
      resY = core.readInteger(W + 0x3C) or 0
      zeile = resX * 2
    end

    local ax, ay = 0, 0
    if type(wunsch.aus) == "table" and #wunsch.aus == 4 then
      ax, ay = wunsch.aus[1], wunsch.aus[2]
      resX, resY = wunsch.aus[3], wunsch.aus[4]
    end
    local ziel = type(wunsch.datei) == "string" and wunsch.datei
      or ("ucp/villagestudio/vs_" .. welche .. ".bmp")




    log(INFO, string.format("BILD %s: %d x %d ab (%d,%d), Zeile %d Byte, Flaeche 0x%08X -> %s",
      welche, resX, resY, ax, ay, zeile, ptr, ziel))

    if resX < 1 or resX > 4096 or resY < 1 or resY > 4096
       or ptr < 0x10000 or ptr > 0x7FFFFFFF then
      log(WARNING, "BILD: Aufloesung oder Flaechenzeiger unplausibel - nichts geschrieben.")
      return false
    end







    if wunsch.blt == true then
      local okB, blt = pcall(core.exposeCode, 0x00470610, 1, 1)
      if not okB then
        log(WARNING, "BILD: Blt nicht erreichbar: " .. tostring(blt))
      else
        local okB2, errB = pcall(blt, W)
        log(okB2 and INFO or WARNING, okB2
          and "BILD: Karte in die Menueflaeche kopiert."
          or ("BILD: Blt fehlgeschlagen: " .. tostring(errB)))
      end
    end

    local probe = {}
    for i = 0, 7 do
      probe[#probe + 1] = string.format("%04X", (core.readSmallInteger(ptr + i * 2) or 0) & 0xFFFF)
    end
    log(INFO, "BILD: erste acht Pixel " .. table.concat(probe, " "))

    local f, err = io.open(ziel, "wb")
    if not f then
      log(WARNING, string.format("BILD: Datei nicht schreibbar (%s): %s", tostring(ziel), tostring(err)))
      return false
    end

    local function le32(n)
      return string.char(n & 0xFF, (n >> 8) & 0xFF, (n >> 16) & 0xFF, (n >> 24) & 0xFF)
    end
    local function le16(n) return string.char(n & 0xFF, (n >> 8) & 0xFF) end

    local zeilenBytes = resX * 3
    local rand = (4 - zeilenBytes % 4) % 4
    local fuell = string.rep("\0", rand)
    local daten = (zeilenBytes + rand) * resY

    f:write("BM", le32(54 + daten), le16(0), le16(0), le32(54))
    f:write(le32(40), le32(resX), le32(resY), le16(1), le16(24), le32(0),
            le32(daten), le32(0), le32(0), le32(0), le32(0))






    local f555 = tonumber(wunsch.format) ~= 565
    local char, concat, lies = string.char, table.concat, core.readSmallInteger
    for y = resY - 1, 0, -1 do
      local basis = ptr + (ay + y) * zeile + ax * 2
      local zeile = {}
      for x = 0, resX - 1 do
        local v = lies(basis + x * 2) or 0
        if v < 0 then v = v + 65536 end
        if f555 then
          zeile[x + 1] = char((v & 0x1F) << 3, ((v >> 5) & 0x1F) << 3, ((v >> 10) & 0x1F) << 3)
        else
          zeile[x + 1] = char((v & 0x1F) << 3, ((v >> 5) & 0x3F) << 2, ((v >> 11) & 0x1F) << 3)
        end
      end
      f:write(concat(zeile))
      if rand > 0 then f:write(fuell) end
    end
    f:close()
    log(INFO, string.format("BILD %s: fertig, %d Byte -> %s", welche, 54 + daten, ziel))
    return true
end














local IAT_SETWINDOWPOS = 0x0059E1F4
local HWND_BOTTOM      = 1

local SWP_NOSIZE       = 0x0001
local SWP_NOMOVE       = 0x0002
local SWP_NOACTIVATE   = 0x0010

local fensterWacht = nil

local function fensterSetzen(hwnd, x, y)
  local adr = core.readInteger(IAT_SETWINDOWPOS)
  if adr == nil or adr == 0 then return false, "kein Import bei 0x59E1F4" end













  log(WARNING, string.format(
    "FENSTER: Verschieben von 0x%X abgelehnt - SetWindowPos ueber exposeCode " ..
    "toetet den Prozess (dreimal gemessen 01.09.). Fensterlage bitte ueber " ..
    "window.pos in der ucp-config.yml stellen.", hwnd))
  return false
end

local function fensterWachtTick()
  if fensterWacht == nil then return end
  fensterWacht.zaehler = fensterWacht.zaehler + 1
  if fensterWacht.zaehler % fensterWacht.alle ~= 0 then return end
  pcall(fensterSetzen, fensterWacht.hwnd, fensterWacht.x, fensterWacht.y)
end





local bauwachtStart, autobildStart



local kette = nil













local regeln = {}





local function goldVon(spieler)
  return core.readInteger(0x0115BDF8 + spieler * 0x39F4 + 0x4D0 + 15 * 4) or 0
end












local SLOT_ICH = 0x01A275DC
local BLS_NORMAL = 2

local function validOwnTribe(ich, tid)
  if ich == nil or ich < 1 or ich > 8 then
    return false, -1, 0
  end
  if type(tid) ~= "number" or tid ~= math.floor(tid) or tid < 1 or tid > MAX_TRIBES then
    return false, -1, 0
  end
  local tr = TRIBES_BASE + tid * TRIBE_SIZE
  local trState = core.readSmallInteger(tr + TRIBE_STATE) or 0
  local trOwner = core.readInteger(tr + TRIBE_OWNER) or -1
  return (trState ~= 0 and trOwner == ich), trOwner, trState
end

local function istVerbuendeter(spA, spB)
  if spA == nil or spB == nil or spA < 1 or spA > 8 or spB < 1 or spB > 8 or spA == spB then
    return false, 0, 0
  end
  local teamA = core.readInteger(0x0117D548 + spA * 4) or 0
  local teamB = core.readInteger(0x0117D548 + spB * 4) or 0
  return (teamA > 0 and teamB == teamA), teamA, teamB
end

local function beobachteteTurmHoehe(tileIdx, b)
  local tileH = core.readByte(HOEHE + tileIdx) or 0
  if tileH > 0 then return tileH end
  return core.readSmallInteger(b + 0x100) or 0
end

local FIELD_SIEGE_TYPES = {
  [39] = true, -- Catapult
  [40] = true, -- Trebuchet
  [58] = true, -- Siege Tower
  [59] = true, -- Battering Ram
  [60] = true, -- Portable Shield
  [77] = true, -- Fire Ballista
}

local function istKanonischeMikrokoordinate(v)
  if type(v) ~= "number" or v ~= math.floor(v) or v < 0 then return false end
  local rem = v % 8
  return rem == 0 or rem == 4
end

local function pruefeTurmGeraet(p1, p2, p3, p4, ich, expectedTower)
  if ich == nil or ich ~= math.floor(ich) or ich < 1 or ich > 8 then
    return nil, "ungueltiger Spieler-Slot"
  end
  local istTurm = (p4 == 41 or p4 == 61)
  local istFeld = (expectedTower == nil and FIELD_SIEGE_TYPES[p4] == true)
  if type(p4) ~= "number" or p4 ~= math.floor(p4) or (not istTurm and not istFeld) then
    return nil, string.format("nur Belagerungsgeraete (39,40,41,58,59,60,61,77) erlaubt, nicht Typ %s", tostring(p4))
  end
  if not istKanonischeMikrokoordinate(p1) or not istKanonischeMikrokoordinate(p2) then
    return nil, string.format("nicht-kanonische Mikrokoordinaten (%s,%s) (Kachel-Ursprung oder -Mitte erforderlich)", tostring(p1), tostring(p2))
  end
  local tx, ty = p1 // 8, p2 // 8
  if not aufKarte(tx, ty) then
    return nil, "ungueltige Kartenkoordinaten"
  end
  local rowBase = core.readInteger(0x023372F8 + ty * 12 + 8) or 0
  local tileIdx = rowBase + tx
  if tileIdx < 0 or tileIdx >= KACHELGRENZE then
    return nil, "Kachel ausserhalb Kachelgrenze"
  end
  if istFeld then
    if type(p3) ~= "number" or p3 ~= math.floor(p3) or p3 < 0 or p3 > 255 then
      return nil, string.format("ungueltige Feldhoehe %s", tostring(p3))
    end
    return { bId = 0, tileIdx = tileIdx, b = 0, tx = tx, ty = ty, height = p3, field = true }, nil
  end
  local bId = core.readSmallInteger(0x01C95BB8 + tileIdx * 2) or 0
  if bId < 1 or bId > MAX_BUILDING_ID then
    return nil, string.format("kein Turm an (%d,%d) (Gebaeude %d)", tx, ty, bId)
  end
  if expectedTower ~= nil and bId ~= expectedTower then
    return nil, string.format("Kachel (%d,%d) gehoert zu Gebaeude %d, nicht Turm %d", tx, ty, bId, expectedTower)
  end
  local b = GEBAEUDE + bId * G_SCHRITT
  local zustand = core.readSmallInteger(b + G_ZUSTAND) or 0
  local typ = core.readSmallInteger(b + G_TYP) or 0
  local besitzer = core.readSmallInteger(b + G_BESITZER) or -1
  local eng = core.readByte(b + 0x2A9) or 0
  if zustand ~= BLS_NORMAL or besitzer ~= ich then
    return nil, string.format("Turm %d nicht aktiv/eigen (Zustand %d, erwartet %d, Besitzer %d, ich %d)", bId, zustand, BLS_NORMAL, besitzer, ich)
  end
  if typ ~= 76 and typ ~= 77 and typ ~= 78 then
    return nil, string.format("Gebaeude %d Typ %d ist kein ausruestbarer Turm (76..78)", bId, typ)
  end
  if eng ~= 0 then
    return nil, string.format("Turm %d traegt bereits Geraet %d", bId, eng)
  end
  local observedH = beobachteteTurmHoehe(tileIdx, b)
  if type(p3) ~= "number" or p3 ~= math.floor(p3) or p3 ~= observedH then
    return nil, string.format("Hoehe %s stimmt nicht mit beobachteter Turmhoehe %d ueberein", tostring(p3), observedH)
  end
  return { bId = bId, tileIdx = tileIdx, b = b, tx = tx, ty = ty, height = observedH }, nil
end

local function empfaengerKapazitaet(target, res)
  if res == 8 then res = 7 end
  if res == 15 then return 1000000 end
  local storageType = core.readInteger(0x005B7974 + 0x2A5C + res * 4) or 0
  if storageType == 0 then storageType = TACTICAL_MAPS.storageBuilding[res] or 0 end
  if storageType == 40 then return 1000000 end
  if storageType ~= 10 and storageType ~= 11 and storageType ~= 19 then return 0 end
  local limitN = gebaeudeObergrenze()
  if limitN < 1 then return 0 end
  local stockpileLimit = 0
  if storageType == 10 then
    stockpileLimit = core.readInteger(0x005B7974 + 0x139C + res * 4) or 0
    if stockpileLimit <= 0 then stockpileLimit = TACTICAL_MAPS.storageLimit[res] or 0 end
  end
  local space = 0
  for i = 1, limitN do
    local b = GEBAEUDE + i * G_SCHRITT
    if (core.readSmallInteger(b + G_ZUSTAND) or 0) == BLS_NORMAL
       and (core.readSmallInteger(b + G_BESITZER) or -1) == target
       and (core.readSmallInteger(b + G_TYP) or 0) == storageType then
      if storageType == 11 then
        local cap = 50
        for rt = 0, 24 do
          cap = cap - (core.readInteger(b + 0x134 + rt * 4) or 0)
        end
        if cap > 0 then space = space + cap end
      elseif storageType == 19 then
        local cur = core.readInteger(b + 0x198) or 0
        if cur < 250 then space = space + (250 - cur) end
      else
        local curTotal = core.readInteger(b + 0x198) or 0
        local curRes = core.readInteger(b + 0x134 + res * 4) or 0
        if curTotal == 0 then
          space = space + stockpileLimit
        elseif curRes > 0 and curRes < stockpileLimit then
          space = space + (stockpileLimit - curRes)
        end
      end
    end
  end
  return space
end
local SPIELBEFEHL_ART = {
  abreissen = true, baue = true, spielbefehl = true, werbe = true,
  stance = true, gate = true, drawbridge = true,
  reloadSiege = true, workshopSwitch = true, siegeTent = true,
  rallyExtend = true, sendGoods = true,
}
local platzFest = nil
local aufgeschoben = {}
local aufgeschobeneQuittungen = {}
local aufgeschobenTakt = nil
local AUFGESCHOBEN_LIMITS = { maxTiefe = 64, maxVersuche = 16, maxAlterTakte = 64 }
local abgesetzt = false
local PLATZ_TAKTE = 1
local heimPlatz = nil
local laufDirekt = false















local ABSENDER_STELLE = 0x00489387
local ABSENDER_ORIGINAL = { 0x8B, 0x04, 0x95, 0x10, 0x8E, 0xB3, 0x00, 0xFF, 0xD0 }
local ABSENDER_KENNUNG = 0x53414D00
local AUSWAHL_BITS = 0x01387F38 + 116
local stempel = nil


local ABSENDER_ZUSTAND = { gestempelt = 0 }

local function le32(x)
  x = x % 0x100000000
  return { x & 0xFF, (x >> 8) & 0xFF, (x >> 16) & 0xFF, (x >> 24) & 0xFF }
end

local ABSENDER_STUB_PRAEFIX = {
  0x8B, 0x04, 0x95, 0x10, 0x8E, 0xB3, 0x00,
  0x53,
  0x8B, 0x9C, 0x31, 0x80, 0xC6, 0x03, 0x00,
  0x53,
  0x81, 0xE3, 0x00, 0xFF, 0xFF, 0xFF,
  0x81, 0xFB,
  ABSENDER_KENNUNG & 0xFF,
  (ABSENDER_KENNUNG >> 8) & 0xFF,
  (ABSENDER_KENNUNG >> 16) & 0xFF,
  (ABSENDER_KENNUNG >> 24) & 0xFF,
}

ABSENDER_ZUSTAND.nachProtocolStelle = ABSENDER_STELLE + 7
ABSENDER_ZUSTAND.nachProtocolOriginal = { 0xFF, 0xD0, 0x8B, 0x8E, 0x24, 0xD8, 0x02, 0x00 }
ABSENDER_ZUSTAND.nachProtocolPraefix = {
  0x53,
  0x8B, 0x9C, 0x31, 0x80, 0xC6, 0x03, 0x00,
  0x53,
  0x81, 0xE3, 0x00, 0xFF, 0xFF, 0xFF,
  0x81, 0xFB,
  ABSENDER_KENNUNG & 0xFF,
  (ABSENDER_KENNUNG >> 8) & 0xFF,
  (ABSENDER_KENNUNG >> 16) & 0xFF,
  (ABSENDER_KENNUNG >> 24) & 0xFF,
}
ABSENDER_ZUSTAND.translateStelle = 0x0047EAF0
ABSENDER_ZUSTAND.translateOriginal = { 0x8B, 0x91, 0x18, 0x06, 0x00, 0x00 }
ABSENDER_ZUSTAND.translatePraefix = {
  0x8B, 0x44, 0x24, 0x04,
  0x89, 0xC2,
  0x81, 0xE2, 0x00, 0xFF, 0xFF, 0xFF,
  0x81, 0xFA,
  ABSENDER_KENNUNG & 0xFF,
  (ABSENDER_KENNUNG >> 8) & 0xFF,
  (ABSENDER_KENNUNG >> 16) & 0xFF,
  (ABSENDER_KENNUNG >> 24) & 0xFF,
}

function ABSENDER_ZUSTAND.aktivBei(stelle, nopEnde, praefix)
  if core.readByte(stelle) ~= 0xE8 then return false end
  local r = core.readInteger(stelle + 1)
  if r == nil then return false end
  local ziel = (stelle + 5 + r) % 0x100000000
  if ABSENDER_ZUSTAND.code ~= nil and ABSENDER_ZUSTAND.stelle == stelle then
    return ziel == (ABSENDER_ZUSTAND.code % 0x100000000)
  end
  for i = 5, nopEnde do
    if core.readByte(stelle + i) ~= 0x90 then return false end
  end
  if ziel < 0x10000 then return false end
  for i, v in ipairs(praefix) do
    if core.readByte(ziel + i - 1) ~= v then return false end
  end
  return true
end

function ABSENDER_ZUSTAND.translateAktiv()
  local st = ABSENDER_ZUSTAND.translateStelle
  if core.readByte(st) ~= 0xE9 then return false end
  if core.readByte(st + 5) ~= 0x90 then return false end
  local r = core.readInteger(st + 1)
  if r == nil then return false end
  local ziel = (st + 5 + r) % 0x100000000
  if ziel < 0x10000 then return false end
  for i, v in ipairs(ABSENDER_ZUSTAND.translatePraefix) do
    if core.readByte(ziel + i - 1) ~= v then return false end
  end
  return true
end

function ABSENDER_ZUSTAND.translateEinbauen()
  local z = ABSENDER_ZUSTAND
  local st = z.translateStelle
  if z.translateAktiv() then
    return true, "translate schon eingebaut"
  end
  for i, v in ipairs(z.translateOriginal) do
    if core.readByte(st + i - 1) ~= v then
      return false, string.format("translate unerwartetes Byte bei 0x%X", st + i - 1)
    end
  end
  if z.translateCode == nil then
    local tc = {}
    local function b(...) for _, v in ipairs({ ... }) do tc[#tc + 1] = v end end
    local function d(x) for _, v in ipairs(le32(x)) do tc[#tc + 1] = v end end
    b(0x8B, 0x44, 0x24, 0x04)
    b(0x89, 0xC2)
    b(0x81, 0xE2) d(0xFFFFFF00)
    b(0x81, 0xFA) d(ABSENDER_KENNUNG)
    b(0x75, 0x08)
    b(0x25, 0xFF, 0x00, 0x00, 0x00)
    b(0xC2, 0x04, 0x00)
    b(0x8B, 0x91, 0x18, 0x06, 0x00, 0x00)
    local jmpAt = #tc
    b(0xE9, 0, 0, 0, 0)
    z.translateCode = core.allocateCode(tc)
    local back = le32((st + 6) - (z.translateCode + jmpAt + 5))
    core.writeCode(z.translateCode + jmpAt + 1, back)
  end
  local rel = le32(z.translateCode - (st + 5))
  core.writeCode(st, { 0xE9, rel[1], rel[2], rel[3], rel[4], 0x90 })
  return z.translateAktiv(), string.format("translate 0x%X -> 0x%X", st, z.translateCode)
end

local function absenderAktiv()
  return ABSENDER_ZUSTAND.aktivBei(ABSENDER_STELLE, 8, ABSENDER_STUB_PRAEFIX)
    or ABSENDER_ZUSTAND.aktivBei(
      ABSENDER_ZUSTAND.nachProtocolStelle,
      7,
      ABSENDER_ZUSTAND.nachProtocolPraefix
    )
end

local function absenderEinbauen()
  if absenderAktiv() then
    local tok, tmsg = ABSENDER_ZUSTAND.translateEinbauen()
    local st = ABSENDER_ZUSTAND.stelle or ABSENDER_STELLE
    local r = core.readInteger(st + 1) or 0
    return tok, string.format("schon eingebaut (Code 0x%X, %s)", (st + 5 + r) % 0x100000000, tmsg)
  end
  local origOk = true
  local badAt = ABSENDER_STELLE
  for i, v in ipairs(ABSENDER_ORIGINAL) do
    if core.readByte(ABSENDER_STELLE + i - 1) ~= v then
      origOk = false
      badAt = ABSENDER_STELLE + i - 1
      break
    end
  end
  local afterProtoOk = false
  if not origOk then
    afterProtoOk = true
    for i, v in ipairs(ABSENDER_ZUSTAND.nachProtocolOriginal) do
      if core.readByte(ABSENDER_ZUSTAND.nachProtocolStelle + i - 1) ~= v then
        afterProtoOk = false
        break
      end
    end
  end
  if not origOk and not afterProtoOk then
    return false, string.format("unerwartetes Byte bei 0x%X - nichts geaendert", badAt)
  end
  local stelle = origOk and ABSENDER_STELLE or ABSENDER_ZUSTAND.nachProtocolStelle
  local z = ABSENDER_ZUSTAND
  if z.code == nil or z.stelle ~= stelle then
    z.sicher = z.sicher or core.allocate(400)
    z.stelle = stelle
    local c = {}
    local function b(...) for _, v in ipairs({ ... }) do c[#c + 1] = v end end
    local function d(x) for _, v in ipairs(le32(x)) do c[#c + 1] = v end end
    if origOk then
      b(0x8B, 0x04, 0x95, 0x10, 0x8E, 0xB3, 0x00)
    end
    b(0x53)
    b(0x8B, 0x9C, 0x31, 0x80, 0xC6, 0x03, 0x00)
    b(0x53)
    b(0x81, 0xE3) d(0xFFFFFF00)
    b(0x81, 0xFB) d(ABSENDER_KENNUNG)
    b(0x5B)
    local sprung = #c
    b(0x0F, 0x85, 0, 0, 0, 0)
    b(0x0F, 0xB6, 0xDB)
    b(0x56, 0x57, 0x50, 0x51)
    b(0xBE) d(AUSWAHL_BITS)
    b(0xBF) d(z.sicher)
    b(0xB9) d(100)
    b(0xF3, 0xA5)
    b(0x59, 0x58, 0x5F, 0x5E)
    b(0x89, 0x9E) d(0x109E70)
    b(0xFF, 0xB6) d(0x109E74)
    b(0x89, 0x9E) d(0x109E74)
    b(0xFF, 0xD0)
    b(0x8F, 0x86) d(0x109E74)
    b(0x56, 0x57)
    b(0xBE) d(z.sicher)
    b(0xBF) d(AUSWAHL_BITS)
    b(0xB9) d(100)
    b(0xF3, 0xA5)
    b(0x5F, 0x5E)
    if afterProtoOk then
      b(0x5B, 0x8B, 0x8E, 0x24, 0xD8, 0x02, 0x00, 0xC3)
    else
      b(0x5B, 0xC3)
    end
    local weit = le32(#c - (sprung + 6))
    for i = 1, 4 do c[sprung + 2 + i] = weit[i] end
    if afterProtoOk then
      b(0x5B, 0xFF, 0xD0, 0x8B, 0x8E, 0x24, 0xD8, 0x02, 0x00, 0xC3)
    else
      b(0x5B, 0xFF, 0xD0, 0xC3)
    end
    z.code = core.allocateCode(c)
    z.laenge = #c
  end
  local r = le32(z.code - (stelle + 5))
  if origOk then
    core.writeCode(stelle, { 0xE8, r[1], r[2], r[3], r[4], 0x90, 0x90, 0x90, 0x90 })
  else
    core.writeCode(stelle, { 0xE8, r[1], r[2], r[3], r[4], 0x90, 0x90, 0x90 })
  end
  local tok, tmsg = ABSENDER_ZUSTAND.translateEinbauen()
  return (absenderAktiv() and tok), string.format("eingebaut: Sprung bei 0x%X -> Code 0x%X (%d Bytes), Auswahl-Sicherung 0x%X, %s",
    stelle, z.code, z.laenge, z.sicher, tmsg)
end






local KERN_DATEI = "ucp/modules/villagestudio-0.1.0/samurai_kern.dll"
local kern = nil

local KERN_ORDNER = "ucp/modules/villagestudio-0.1.0/"

local KERN_GUARD = {
  version = 181,
  flagDatei = "ucp/villagestudio/kern_aktiv.flag",
  testFlagDatei = "ucp/villagestudio/kern_test_erlaubt.flag",
  pflichtExporte = {
    { feld = "takt",        name = "samurai_takt",        args = 2 },
    { feld = "einheiten",   name = "samurai_einheiten",   args = 1 },
    { feld = "uebernehmen", name = "samurai_uebernehmen", args = 1 },
    { feld = "freigeben",   name = "samurai_freigeben",   args = 1 },
    { feld = "auftrag",     name = "samurai_auftrag",     args = 4 },
    { feld = "sendetakt",   name = "samurai_sendetakt",   args = 0 },
  },
}

function KERN_GUARD.istAufrufbar(v)
  return v ~= nil and (type(v) == "function" or type(v) == "userdata")
end

function KERN_GUARD.istWahrText(v)
  if type(v) ~= "string" then return false end
  local s = (v:match("^%s*(.-)%s*$") or ""):lower()
  return s == "1" or s == "true" or s == "yes" or s == "on"
end

function KERN_GUARD.leseFlagDatei(pfad, leerIstWahr)
  local f = io.open(pfad, "r")
  if not f then return false end
  local zeile = f:read("*l") or ""
  f:close()
  local s = (zeile:match("^%s*(.-)%s*$") or ""):lower()
  if s == "" then return leerIstWahr == true end
  return s == "1" or s == "true" or s == "yes" or s == "on"
end

function KERN_GUARD.optInAktiv(opts)
  if type(opts) == "table" and opts.opt_in == true then return true end
  if type(os) == "table" and type(os.getenv) == "function" then
    if KERN_GUARD.istWahrText(os.getenv("SAMURAI_ENABLE_KERN")) then return true end
  end
  return KERN_GUARD.leseFlagDatei(KERN_GUARD.flagDatei, true)
end

function KERN_GUARD.testModusAktiv()
  if type(os) == "table" and type(os.getenv) == "function" then
    if KERN_GUARD.istWahrText(os.getenv("SAMURAI_COMPETITIVE"))
       or KERN_GUARD.istWahrText(os.getenv("SAMURAI_LEAGUE")) then
      return false
    end
    if KERN_GUARD.istWahrText(os.getenv("SAMURAI_KERN_ALLOW_TEST_EXPORTS")) then
      return true
    end
  end
  return KERN_GUARD.leseFlagDatei(KERN_GUARD.testFlagDatei, false)
end

local function kernLaden(datei, opts)
  if not KERN_GUARD.optInAktiv(opts) then
    return false, "deaktiviert (kein explizites Opt-in gesetzt)"
  end
  if datei == true then datei = nil end
  if kern ~= nil and datei == nil and not (type(opts) == "table" and opts.reload == true) then
    return true, "schon geladen (" .. kern.datei .. ", Version " .. tostring(kern.version) .. ")"
  end
  datei = datei or "samurai_kern.dll"
  if type(datei) ~= "string" or not datei:match("^samurai_kern[%w_]*%.dll$") then
    return false, "Dateiname nicht erlaubt: " .. tostring(datei)
  end
  if kern ~= nil and kern.datei == datei and not (type(opts) == "table" and opts.reload == true) then
    return true, "schon geladen (" .. datei .. ", Version " .. tostring(kern.version) .. ")"
  end
  local pfad = KERN_ORDNER .. datei
  local f = io.open(pfad, "rb")
  if not f then return false, "keine " .. pfad end
  f:close()
  local okH, h = pcall(core.openLibraryHandle, pfad)
  if not okH or h == nil then
    return false, "openLibraryHandle fehlgeschlagen (" .. datei .. "): " .. tostring(h)
  end
  local function adresse(name)
    local ok, a = pcall(function() return h:getProcAddress(name) end)
    if ok and type(a) == "number" and a ~= 0 then return a end
    return nil
  end
  -- 1. Resolve nonzero no-arg version export FIRST and require exact approved release version 181.
  local aVer = adresse("samurai_version")
  if not aVer then
    return false, "ungueltige Kern-DLL (" .. datei .. "): Export samurai_version fehlt"
  end
  local okExpVer, fnVer = pcall(core.exposeCode, aVer, 0, 0)
  if not okExpVer or not KERN_GUARD.istAufrufbar(fnVer) then
    return false, "ungueltige Kern-DLL (" .. datei .. "): samurai_version nicht aufrufbar"
  end
  local okCallVer, ver = pcall(fnVer)
  if not okCallVer or type(ver) ~= "number" or ver ~= KERN_GUARD.version then
    return false, string.format(
      "ungueltige Kern-Version (%s): erhalten=%s, erwartet=%d",
      datei, tostring(okCallVer and ver or "Fehler"), KERN_GUARD.version)
  end
  -- 2. Validate EVERY required takeover/release/command/send-tick export BEFORE publishing `kern`.
  local k = { datei = datei, version = ver }
  local fehlend = {}
  local adressen = {}
  for _, spec in ipairs(KERN_GUARD.pflichtExporte) do
    local adr = adresse(spec.name)
    if not adr then
      fehlend[#fehlend + 1] = spec.name
    else
      adressen[spec.feld] = { adr = adr, args = spec.args, name = spec.name }
    end
  end
  if #fehlend > 0 then
    return false, "unvollstaendige Kern-DLL (" .. datei .. "): fehlende Exporte: " .. table.concat(fehlend, ", ")
  end
  for _, spec in ipairs(KERN_GUARD.pflichtExporte) do
    local entry = adressen[spec.feld]
    local okExp, fn = pcall(core.exposeCode, entry.adr, entry.args, 0)
    if not okExp or not KERN_GUARD.istAufrufbar(fn) then
      return false, "ungueltige Kern-DLL (" .. datei .. "): Export " .. entry.name .. " nicht bindbar"
    end
    k[spec.feld] = fn
  end
  local aw = adresse("samurai_welt_schreiben")
  if aw then
    local okW, fnW = pcall(core.exposeCode, aw, 1, 0)
    if okW and KERN_GUARD.istAufrufbar(fnW) then k.welt = fnW end
  end
  -- Test/fault-injection exports remain inaccessible during normal/competitive runs.
  if KERN_GUARD.testModusAktiv() then
    local af = adresse("samurai_test_fehler")
    if af then
      local okF, fnF = pcall(core.exposeCode, af, 1, 0)
      if okF and KERN_GUARD.istAufrufbar(fnF) then k.test_fehler = fnF end
    end
  end
  local alt = kern and (kern.datei .. " Version " .. tostring(kern.version)) or "keine"
  kern = k
  return true, "geladen " .. datei .. ", Version " .. tostring(k.version) .. " (vorher: " .. alt .. ")"
end









local function kernBefehl(cmd)
  local c = cmd.kern
  if type(c) ~= "table" then
    log(WARNING, "KERN: Tabelle erwartet")
    return false
  end
  if c.laden ~= nil then
    local ok, gut, text = pcall(kernLaden, c.laden, {
      opt_in = (c.aktivieren == true or c.opt_in == true),
      reload = true,
    })
    log((ok and gut) and INFO or WARNING, "KERN laden: " .. tostring(ok and text or gut))
    return ok and gut
  end
  if c.welt ~= nil then
    if kern == nil or kern.welt == nil then
      log(INFO, "KERN welt: diese Fassung kann das Weltbild nicht schreiben")
      return true
    end
    local ok, n = pcall(kern.welt, tick())
    log(INFO, string.format("KERN welt: Tick %d, Rueckgabe %s (ok=%s) -> kern_lagebild.txt, kern_gebaeude.txt", tick(),
      tostring(n), tostring(ok)))
    return true
  end
  if c.uebernehmen ~= nil or c.freigeben ~= nil or c.lauf ~= nil or c.angriff ~= nil then
    if kern == nil or kern.auftrag == nil then
      log(INFO, "KERN haende: diese Fassung hat keine Haende")
      return true
    end
    local function zahl(v) v = tonumber(v) or 0; if v >= 0x80000000 then v = v - 0x100000000 end; return v end
    local was, ergebnis = "", {}
    if type(c.uebernehmen) == "table" then
      for _, nr in ipairs(c.uebernehmen) do kern.uebernehmen(tonumber(nr) or 0) end
      was = string.format("uebernommen %d", #c.uebernehmen)
    elseif type(c.freigeben) == "table" then
      for _, nr in ipairs(c.freigeben) do kern.freigeben(tonumber(nr) or 0) end
      was = string.format("freigegeben %d", #c.freigeben)
    else
      local a = c.lauf or c.angriff
      local art, wa, wb = 17, tonumber(a.x) or 0, tonumber(a.y) or 0
      if c.angriff ~= nil then
        if a.gebaeude ~= nil then art, wa, wb = 9, tonumber(a.gebaeude) or 0, 0 else art, wa, wb = 4, tonumber(a.ziel) or 0, 0 end
      end
      for _, nr in ipairs(a.einheiten or {}) do
        local r = zahl(kern.auftrag(art, tonumber(nr) or 0, wa, wb))
        ergebnis[#ergebnis + 1] = tostring(r)
      end
      was = string.format("Auftrag Art %d (%d,%d) fuer %d Einheiten -> %s (1 angenommen, 0 doppelt, -4 nicht uebergeben)",
        art, wa, wb, #ergebnis, table.concat(ergebnis, " "))
    end
    log(INFO, string.format("KERN haende Tick %d: %s", tick(), was))
    return true
  end
  if c.test_fehler ~= nil then
    if not KERN_GUARD.testModusAktiv() or kern == nil or kern.test_fehler == nil then
      log(WARNING, "KERN test_fehler: im Normal-/Wettkampfbetrieb gesperrt")
      return false
    end
    local ok, r = pcall(kern.test_fehler, 0x5A4D)
    local ok2, n = pcall(kern.einheiten, 1)
    log(INFO, string.format("KERN test_fehler: Rueckgabe %s (ok=%s), danach einheiten(1) -> %s", tostring(r), tostring(ok),
      tostring(ok2 and n or n)))
    return true
  end
  log(INFO, "KERN stand: " .. (kern and (kern.datei .. " Version " .. tostring(kern.version)) or "keiner geladen"))
  return true
end

local function absenderAusbauen()
  if not absenderAktiv() then return true, "war nicht eingebaut" end
  core.writeCode(ABSENDER_STELLE, ABSENDER_ORIGINAL)
  return not absenderAktiv(), "ausgebaut: 9 Original-Bytes zurueck, es gilt wieder das Umschalten von 'ich'"
end



local function abzugPfad(name, cmdPlayer)
  local sp
  if cmdPlayer ~= nil then
    sp = tonumber(cmdPlayer) or 1
  elseif platzFest ~= nil then
    sp = tonumber(platzFest.alt) or 1
  else
    sp = core.readInteger(SLOT_ICH) or 1
  end
  if sp == 1 or sp < 1 or sp > 8 then return "ucp/villagestudio/abzug/" .. name end
  return string.format("ucp/villagestudio/abzug_sp%d/%s", sp, name)
end

local function quittungFortschritt(paket)
  if paket == nil then return end
  paket.pending = (paket.pending or 1) - 1
  if paket.pending <= 0 and not paket.quittiert then
    paket.quittiert = true
    if paket.id ~= nil then
      IPC.reply("QUITTUNG " .. tostring(paket.id))
    end
    for i = #aufgeschobeneQuittungen, 1, -1 do
      if aufgeschobeneQuittungen[i] == paket then
        table.remove(aufgeschobeneQuittungen, i)
        break
      end
    end
  end
end

local function verwerfeAufgeschoben(grund)
  if platzFest ~= nil then
    core.writeInteger(SLOT_ICH, platzFest.alt)
    platzFest = nil
  end
  local nCmd = #aufgeschoben
  local qListe = aufgeschobeneQuittungen
  aufgeschoben = {}
  aufgeschobeneQuittungen = {}
  aufgeschobenTakt = nil
  if nCmd > 0 then
    IPC.warn(string.format("AUFGESCHOBEN verworfen (%s): %d ausstehende Befehle abgebrochen.",
      tostring(grund or "Abbruch"), nCmd))
  end
  for _, paket in ipairs(qListe) do
    if not paket.quittiert and paket.id ~= nil then
      paket.quittiert = true
      IPC.reply("QUITTUNG " .. tostring(paket.id))
    end
  end
end

local function schreibeDateiAtomar(pfad, teile)
  local text = type(teile) == "table" and (table.concat(teile, "\n") .. "\n") or tostring(teile or "")
  local kannSwap = type(os) == "table" and type(os.rename) == "function"
  local ziel = kannSwap and (pfad .. ".tmp") or pfad
  local f, err = io.open(ziel, "wb")
  if not f then
    log(WARNING, string.format("DATEI: oeffnen fehlgeschlagen (%s): %s", tostring(ziel), tostring(err)))
    return false, err
  end
  local wok, werr = f:write(text)
  local cok, cerr = f:close()
  if not wok then
    if kannSwap and type(os.remove) == "function" then pcall(os.remove, ziel) end
    log(WARNING, string.format("DATEI: schreiben fehlgeschlagen (%s): %s", tostring(ziel), tostring(werr)))
    return false, werr
  end
  if not cok then
    if kannSwap and type(os.remove) == "function" then pcall(os.remove, ziel) end
    log(WARNING, string.format("DATEI: schliessen fehlgeschlagen (%s): %s", tostring(ziel), tostring(cerr)))
    return false, cerr
  end
  if not kannSwap then return true end
  local function dateiExistiert(p)
    local h = io.open(p, "rb")
    if h then
      h:close()
      return true
    end
    return false
  end
  local bak = pfad .. ".bak"
  local pfadDa = dateiExistiert(pfad)
  local bakHasOriginal = (not pfadDa) and dateiExistiert(bak)
  local renErr = nil
  for _ = 1, 3 do
    local ok, rerr = os.rename(ziel, pfad)
    if ok then
      if (bakHasOriginal or not pfadDa) and type(os.remove) == "function" then
        pcall(os.remove, bak)
      end
      return true
    end
    renErr = rerr
    if not bakHasOriginal then
      if not dateiExistiert(pfad) then
        pfadDa = false
        if dateiExistiert(bak) then bakHasOriginal = true end
      else
        local bakOk, bakErr = os.rename(pfad, bak)
        if not bakOk and dateiExistiert(pfad) and type(os.remove) == "function" then
          pcall(os.remove, bak)
          bakOk, bakErr = os.rename(pfad, bak)
        end
        if bakOk then
          pfadDa = false
          bakHasOriginal = true
          local ok2, rerr2 = os.rename(ziel, pfad)
          if ok2 then
            bakHasOriginal = false
            if type(os.remove) == "function" then pcall(os.remove, bak) end
            return true
          end
          renErr = rerr2 or renErr
          local restOk, restErr = os.rename(bak, pfad)
          if restOk then
            pfadDa = true
            bakHasOriginal = false
          else
            log(WARNING, string.format("DATEI: Ruecksicherung fehlgeschlagen (%s -> %s): %s",
              tostring(bak), tostring(pfad), tostring(restErr)))
          end
        else
          renErr = rerr or bakErr
        end
      end
    end
  end
  if bakHasOriginal or not pfadDa then
    local restOk, restErr = os.rename(bak, pfad)
    if not restOk and bakHasOriginal then
      log(WARNING, string.format("DATEI: Ruecksicherung fehlgeschlagen (%s -> %s, Backup erhalten): %s",
        tostring(bak), tostring(pfad), tostring(restErr)))
    end
  end
  if type(os.remove) == "function" then pcall(os.remove, ziel) end
  log(WARNING, string.format("DATEI: ersetzen fehlgeschlagen (%s -> %s): %s",
    tostring(ziel), tostring(pfad), tostring(renErr)))
  return false, renErr
end

local function istSpielbefehl(c)
  for k in pairs(SPIELBEFEHL_ART) do if c[k] ~= nil then return true end end
  return false
end

local function alsSpieler(sp, f, arg)
  sp = tonumber(sp)
  if sp == nil or sp < 1 or sp > 8 then return f(arg) end
  if platzFest == nil and absenderAktiv() then

    local alt = core.readInteger(SLOT_ICH)
    heimPlatz = alt
    if sp ~= alt then core.writeInteger(SLOT_ICH, sp) end
    stempel = sp
    local gut, erg = pcall(f, arg)
    stempel = nil
    if sp ~= alt then core.writeInteger(SLOT_ICH, alt) end
    if not gut then error(erg, 0) end
    return erg
  end
  local alt = core.readInteger(SLOT_ICH)
  if platzFest == nil then heimPlatz = alt end
  if sp ~= alt then core.writeInteger(SLOT_ICH, sp) end
  abgesetzt = false
  local gut, erg = pcall(f, arg)
  if abgesetzt then
    if platzFest == nil then platzFest = { sp = sp, alt = alt, rest = PLATZ_TAKTE }
    else platzFest.rest = PLATZ_TAKTE end
  elseif sp ~= alt then
    core.writeInteger(SLOT_ICH, alt)
  end
  if not gut then error(erg, 0) end
  return erg
end

local function einzelbefehl(cmd)
  if type(cmd) ~= "table" then return false end
  local spieler = cmd.player


  if cmd.absender ~= nil then
    local was, ok, text = tostring(cmd.absender), true, ""
    if was == "aus" then ok, text = absenderAusbauen()
    elseif was == "an" then ok, text = absenderEinbauen()
    else text = absenderAktiv() and "eingebaut" or "nicht eingebaut" end
    log(INFO, string.format("ABSENDER %s: %s - %s; gestempelt bisher %d, ich %s, Ausloeser %s", was, ok and "ok" or "FEHLER",
      text, ABSENDER_ZUSTAND.gestempelt or 0, tostring(core.readInteger(SLOT_ICH)), tostring(core.readInteger(0x01A275D8))))
    return true
  end



  if cmd.kern ~= nil then
    if type(cmd.kern) == "table" then return kernBefehl(cmd) end
    local okL, gutL, textL = pcall(kernLaden)
    local je = {}
    if kern ~= nil then
      for sp = 0, 8 do je[#je + 1] = tostring(kern.einheiten(sp)) end
    end
    log(INFO, string.format("KERN %s: %s - %s; Einheiten je Spieler 0-8 aus der DLL: %s", tostring(cmd.kern),
      (okL and gutL) and "ok" or "FEHLER", tostring(okL and textL or gutL), table.concat(je, " ")))
    return true
  end




  if cmd.tickpause ~= nil then
    local tp = cmd.tickpause
    if tp == "aus" or tp == false then
      tickPause = nil
      log(INFO, "TICKPAUSE: aus.")
      return true
    end
    if type(tp) ~= "table" or tonumber(tp.bei) == nil then
      log(WARNING, "TICKPAUSE: 'bei' fehlt.")
      return false
    end
    tickPause = { naechster = tonumber(tp.bei), alle = tonumber(tp.alle), bis = tonumber(tp.bis), anzahl = 0 }
    log(INFO, string.format("TICKPAUSE: scharf - Pause bei Tick %d%s (jetzt Tick %d).",
      tickPause.naechster, tickPause.alle and (", danach alle " .. tickPause.alle) or "", tick()))
    return true
  end











  if cmd.ladepause ~= nil then
    if cmd.ladepause == "aus" or cmd.ladepause == false then
      ladePause = nil
      log(INFO, "LADEPAUSE: aus.")
      return true
    end
    ladePause = { letzter = tick(), nachlauf = 0, pausiert = (core.readInteger(PAUSE) or 0) ~= 0,
                  platz = tonumber(cmd.platz) }
    log(INFO, string.format("LADEPAUSE: scharf (jetzt Tick %d, %s).", ladePause.letzter,
      ladePause.pausiert and "pausiert" or "NICHT pausiert - nur der Zeitsprung zaehlt"))
    return true
  end

  if cmd.pause ~= nil then
    core.writeInteger(PAUSE, cmd.pause == true and 1 or 0)
    IPC.reply("logik: Spiel " .. (cmd.pause == true and "pausiert" or "fortgesetzt") .. ".")
    return true
  end

  if cmd.tempo ~= nil then
    local alt = core.readInteger(TEMPO)
    if type(cmd.tempo) == "number" then core.writeInteger(TEMPO, cmd.tempo) end
    IPC.reply(string.format("TEMPO: %s -> %s (Ticks je Sekunde = Tempowert).",
      tostring(alt), tostring(core.readInteger(TEMPO))))
    return true
  end

  if cmd.zeit == true then
    local t = tick()
    IPC.reply(string.format("ZEIT: Tick %d | Tag %d/50 | Woche %d/200 | Monat %d/800 | Jahr = 9600",
      t, t % 50, t % 200, t % 800))
    return true
  end






















  if cmd.autobild ~= nil then return autobildStart(cmd) end
  if cmd.bild ~= nil then return bildSchreiben(cmd) end









  if cmd.menue ~= nil then
    local ziel = tonumber(cmd.menue)
    if ziel == nil then IPC.warn("MENUE: Nummer fehlt.") return false end
    if ziel ~= 14 then verwerfeAufgeschoben("menue->" .. tostring(ziel)) end
    local GC = 0x01FE7D10
    IPC.reply(string.format("MENUE: aktuell %s, Ziel %d, Wechselfrist %s",
      tostring(core.readInteger(GC + 0x0C)), ziel, tostring(core.readInteger(GC + 0x04))))
    local ok, wechsel = pcall(core.exposeCode, 0x0046B340, 3, 1)
    if not ok then
      IPC.warn("MENUE: switchToMenuView nicht erreichbar: " .. tostring(wechsel))
      return false
    end
    local ok2, err = pcall(wechsel, GC, ziel, 0)
    if not ok2 then
      IPC.warn("MENUE: Wechsel fehlgeschlagen: " .. tostring(err))
      return false
    end
    IPC.reply(string.format("MENUE: Wechsel nach %d angefordert.", ziel))
    return true
  end


  if cmd.peek ~= nil then
    local a = tonumber(cmd.peek)
    if a == nil then IPC.warn("PEEK: Adresse nicht lesbar.") return false end
    local n = type(cmd.worte) == "number" and cmd.worte or 16
    local zeile = {}
    for k = 0, n - 1 do
      zeile[#zeile + 1] = string.format("%08X", core.readInteger(a + k * 4) or 0)
    end
    local text = string.format("PEEK 0x%08X: %s", a, table.concat(zeile, " "))
    if cmd.kurz then IPC.kurzPeek(text) else IPC.reply(text) end
    return true
  end

  if cmd.kosten ~= nil then return kostenBefehl(cmd.kosten) end
  if cmd.mauerDiagnose ~= nil then
    return mauerDiagnose(type(cmd.mauerDiagnose) == "number" and cmd.mauerDiagnose or nil)
  end














  if cmd.beenden == true then
    local adr = core.readInteger(0x0059E110)
    if adr == nil or adr == 0 then
      log(WARNING, "BEENDEN: kein Eintrag fuer ExitProcess bei 0x0059E110.")
      return true
    end
    log(INFO, "BEENDEN: Spiel wird jetzt beendet (ExitProcess).")
    core.exposeCode(adr, 1, 0)(0)
    return true
  end


  if cmd.wo ~= nil then
    local ansicht = core.readInteger(0x01FE7D1C)
    local t = tick()
    IPC.reply(string.format(
      "WO: Fenster %s | Spielzeit %d Ticks | Kette %s | Fenster-Wacht %s",
      tostring(ansicht), t,
      kette and string.format("Schritt %d von %d", kette.index, #kette.schritte)
             or "keine",
      fensterWacht and "an" or "aus"))
    return true
  end











  if cmd.tausche ~= nil then
    local t = cmd.tausche
    local von, nach = tonumber(t.von), tonumber(t.nach)
    local nurSpieler = tonumber(t.spieler)
    if von == nil or nach == nil then
      log(WARNING, "TAUSCH: 'von' und 'nach' werden gebraucht.")
      return false
    end
    local was = (t.was == "gebaeude") and "gebaeude" or "einheit"
    local getroffen, geprueft = 0, 0

    if was == "einheit" then



      for i = 1, einheitObergrenze() do
        local b = 0x0138854C + i * 1168
        if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 then
          geprueft = geprueft + 1
          local besitzer = core.readSmallInteger(b + 0x96) or -1
          if (core.readSmallInteger(b + 0x8E) or -1) == von
             and (nurSpieler == nil or besitzer == nurSpieler) then
            core.writeSmallInteger(b + 0x8E, nach)
            getroffen = getroffen + 1
          end
        end
      end
    else


      for i = 1, gebaeudeObergrenze() do
        local b = 0x00F98520 + 0x14 + i * 812
        local zustand = core.readSmallInteger(b + 0xD0) or 0
        if zustand ~= 0 then
          geprueft = geprueft + 1
          local besitzer = core.readSmallInteger(b + 0xD6) or -1
          if (core.readSmallInteger(b + 0xD2) or -1) == von
             and (nurSpieler == nil or besitzer == nurSpieler) then
            core.writeSmallInteger(b + 0xD2, nach)
            getroffen = getroffen + 1
          end
        end
      end
    end

    log(INFO, string.format("TAUSCH %s: Typ %d -> %d%s | %d von %d geaendert",
      was, von, nach,
      nurSpieler and (" bei Spieler " .. nurSpieler) or " (alle Spieler)",
      getroffen, geprueft))
    return true
  end

















  if cmd.hinten ~= nil then
    local hwnd = core.readInteger(0x00F98338 + 0xAC)
    if hwnd == nil or hwnd == 0 then
      log(WARNING, "HINTEN: kein Fensterhandle in der Grafikstruktur.")
      return true
    end
    local adr = core.readInteger(0x0059E1F4)
    if adr == nil or adr == 0 then
      log(WARNING, "HINTEN: kein Import-Eintrag bei 0x0059E1F4.")
      return true
    end
    local art = tonumber(cmd.art) or 0
    log(INFO, string.format("HINTEN: Fenster 0x%X, SetWindowPos 0x%X, Aufrufart %d",
      hwnd, adr, art))

    local ok, err = pcall(function()
      core.exposeCode(adr, 7, art)(hwnd, 1, 0, 0, 0, 0, 0x13)
    end)
    log(INFO, "HINTEN: Aufruf zurueck, ok=" .. tostring(ok) ..
      (ok and "" or (" - " .. tostring(err))))
    return true
  end
































  if cmd.setzeEinheit ~= nil then
    local e = cmd.setzeEinheit
    local sp, typ = tonumber(e.spieler), tonumber(e.typ)
    local x, y = tonumber(e.x), tonumber(e.y)
    local n = tonumber(e.anzahl) or 1
    if not (sp and typ and x and y) then IPC.warn("SETZE EINHEIT: spieler/typ/x/y fehlt") return false end
    local zeile = core.readInteger(0x023372F8 + y * 12 + 8) or 0
    local hoehe = core.readByte(GRUNDHOEHE + zeile + x) or 0
    local spawn = core.exposeCode(0x0053E440, 7, 1)
    local nummern = {}
    for i = 1, n do
      local ok, nr = pcall(spawn, UNITS_STATE, sp, tonumber(e.farbe) or sp, x * 8 + 4, y * 8 + 4, hoehe, typ)
      nummern[#nummern + 1] = ok and tostring(nr) or ("Fehler " .. tostring(nr))
    end
    IPC.reply(string.format("SETZE EINHEIT: Spieler %d Typ %d bei (%d,%d) Hoehe %d x%d -> Nummern %s",
      sp, typ, x, y, hoehe, n, table.concat(nummern, ",")))
    return true
  end
  if cmd.setzeGebaeude ~= nil then
    local g = cmd.setzeGebaeude
    local sp, x, y, mp = tonumber(g.spieler), tonumber(g.x), tonumber(g.y), tonumber(g.mapper)
    if not (sp and x and y and mp) then log(WARNING, "SETZE GEBAEUDE: spieler/x/y/mapper fehlt") return false end
    local drehung = baueDrehung(mp, g.drehung)
    local ok, err = pcall(core.exposeCode(0x005162D0, 7, 1), 0x01A93208, sp, x, y, mp, tonumber(g.groesse) or 3, drehung)
    IPC.reply(string.format("SETZE GEBAEUDE: Spieler %d Mapper %d bei (%d,%d), ok=%s%s", sp, mp, x, y,
      tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.tickProtokoll ~= nil then
    local p = cmd.tickProtokoll
    local nr = {}
    for _, n in ipairs(p.nr or {}) do nr[#nr + 1] = tonumber(n) end
    tickLog = {nr = nr, bis = tick() + (tonumber(p.ticks) or 600), datei = p.datei or "ucp/villagestudio/tick_protokoll.txt",
               zeilen = {}, letzt = -1}
    log(INFO, string.format("TICKPROTOKOLL: %d Einheiten bis Tick %d -> %s", #nr, tickLog.bis, tickLog.datei))
    return true
  end
  if cmd.toeteAlle ~= nil then




    if type(cmd.toeteAlle) == "table" then
      local t = cmd.toeteAlle
      local sp, n, lords = tonumber(t.spieler) or -1, 0, 0

      local nurTyp = nil
      if type(t.typen) == "table" then
        nurTyp = {}
        for _, ty in ipairs(t.typen) do nurTyp[tonumber(ty)] = true end
      end
      for i = 1, einheitObergrenze() do
        local u = 0x0138854C + i * 1168
        if (core.readSmallInteger(u + 0x8C) or 0) == 2 and (core.readSmallInteger(u + 0x2A0) or 1) == 0
            and (core.readByte(u + 0x32C) or 1) == 0 and (core.readSmallInteger(u + 0x96) or -1) == sp then
          local ty = core.readSmallInteger(u + 0x8E) or 0
          if t.ohneLord and ty == 55 then
            lords = lords + 1
          elseif nurTyp ~= nil and not nurTyp[ty] then

          else
            core.writeSmallInteger(u + 0x2C0, 0x72)
            core.writeInteger(u + 0x2B0, 0)
            core.writeSmallInteger(u + 0x2A0, 1)
            core.writeSmallInteger(u + 0x3F0, 1)
            n = n + 1
          end
        end
      end
      log(INFO, string.format("TOETE ALLE: Spieler %d, %d Einheiten, Lord verschont: %d", sp, n, lords))
      return true
    end
    local sp = tonumber(cmd.toeteAlle)
    if sp == nil then return false end
    local ok, err = pcall(core.exposeCode(0x00530390, 2, 1), UNITS_STATE, sp)
    log(INFO, string.format("TOETE ALLE: Spieler %d, ok=%s%s", sp, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.knopf ~= nil then
    local HANDLER = {




      SelectCrusade_Main = 0x0042BF00,
      LobbyMenu_PlayerListAndNpcButtons = 0x00440E50,
      LobbyMenu_MapSelectTable = 0x0042B470,
      LobbyMenu_MapSelectScrollbar = 0x0042B7B0,
      LobbyMenu_MapSelectHeader = 0x00440A50,
      LobbyMenu_SkirmishTypeAndBalance = 0x0042A840,
      LobbyMenu_LobbyscreenStartButtonClick = 0x00442640,
      AiLordSelect_Main = 0x004AE7D0,
      Roundtable_Main = 0x004AEA50,
      CustomScenarios_Main = 0x00440770,
      NewMapMaptype_Buttons = 0x0042F2B0,
      NewMapMapsize_Buttons = 0x0042F940,
      MapEditorProperties_MainButtons = 0x00443070,
      MapEditorLandscaping_CategoryButtons = 0x00431460,
      MapEditorLandscaping_GeneralButtons = 0x004314E0,
      ScenarioDescription_Main = 0x004D8570,
      EditScenario_BaseMenuButtons = 0x004B8220,


      SingleplayerMapChoice_MapTable = 0x00442C30,
      SingleplayerMapChoice_ButtonsAndHands = 0x0042D640,
    }
    local adr = HANDLER[tostring(cmd.knopf)]
    local rawNr = cmd.nr
    local nr = nil
    if type(rawNr) == "number" then
      nr = rawNr
    elseif type(rawNr) == "string" and rawNr:match("^%s*[+-]?%d+%s*$") then
      local digits = rawNr:match("%d+"):gsub("^0+", "")
      if #digits <= 10 then
        nr = tonumber(rawNr)
      end
    end
    if nr ~= nil and (nr ~= math.floor(nr) or nr ~= nr or nr < -2147483648 or nr > 2147483647) then
      nr = nil
    end
    if adr == nil or nr == nil then
      IPC.warn("KNOPF: unbekannter Handler oder ungueltige 32-Bit-Ganzzahl-Nummer: " .. tostring(cmd.knopf))
      return false
    end
    local vorher = core.readInteger(0x01FE7D1C)



    if cmd.art ~= nil then
      knopfZahlen = knopfZahlen or core.allocate(12)
      core.writeInteger(knopfZahlen, 0)
      core.writeInteger(knopfZahlen + 4, 0)
      core.writeInteger(knopfZahlen + 8, tonumber(cmd.wert) or 0)
      local ok5, err5 = pcall(function()
        core.exposeCode(adr, 5, 0)(nr, tonumber(cmd.art), knopfZahlen, knopfZahlen + 4, knopfZahlen + 8)
      end)
      IPC.reply(string.format("KNOPF: %s Nr %d Art %d Wert %s -> min %s max %s wert %s, ok=%s%s", tostring(cmd.knopf), nr,
        tonumber(cmd.art), tostring(cmd.wert), tostring(core.readInteger(knopfZahlen)), tostring(core.readInteger(knopfZahlen + 4)),
        tostring(core.readInteger(knopfZahlen + 8)), tostring(ok5), ok5 and "" or (" - " .. tostring(err5))))
      return true
    end
    local ok, err = pcall(function() core.exposeCode(adr, 1, 0)(nr) end)
    IPC.reply(string.format("KNOPF: %s Nr %d gedrueckt (Ansicht vorher %s), ok=%s%s",
      tostring(cmd.knopf), nr, tostring(vorher), tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.hauptmenue ~= nil then
    local nr = tonumber(cmd.hauptmenue)
    if nr == nil then
      IPC.warn("HAUPTMENUE: Nummer fehlt.")
      return false
    end
    verwerfeAufgeschoben("hauptmenue")
    local vorher = core.readInteger(0x01FE7D1C)
    local ok, err = pcall(function()
      core.exposeCode(0x004251A0, 1, 0)(nr)
    end)
    IPC.reply(string.format("HAUPTMENUE: Knopf %d gedrueckt (Ansicht vorher %s), ok=%s%s",
      nr, tostring(vorher), tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

















  if cmd.sichern ~= nil then  -- SamurAI (#439): save the match without the dialog
    local name = tostring(cmd.sichern):match("^[%w%.%- ]+$")
    local view, mode = core.readInteger(0x01FE7D1C), core.readInteger(0x0191DD80)
    local ok, err = false, "keine Partie am eigenen Rechner"
    if not name or #name > 32 then  -- source: the text field of the save dialog takes 32 signs
      err = "kein Name"
    elseif (view == 14 or view == 16) and (mode == 0 or mode == 99) then  -- source: eye.lua MATCHES, ALONE
      local file = name .. ".sav"
      file = file .. ("\0"):rep(4 - #file % 4)
      local at = core.allocate(#file)
      for n = 1, #file, 4 do core.writeInteger(at + n - 1, (("<i4"):unpack(file, n))) end
      ok, err = pcall(function()
        -- source: OpenSHC ResourceManager::resolveResourceFileName(FRT_SAVES, file), FilePackager::writeMapOrSaveFile(sections)
        core.exposeCode(0x00478360, 3, 1)(0x011BF130, 1, at)
        core.exposeCode(0x00474480, 2, 1)(0x00F2B3D0, 0x00B92A58)
      end)
    end
    IPC.reply("GESICHERT " .. tostring(cmd.sichern) .. ": ok=" .. tostring(ok) .. (ok and "" or " - " .. tostring(err)))
    return true
  end

  if cmd.dialogJa ~= nil then
    local knopf = (cmd.dialogJa == false) and 23 or 22
    local zweck = core.readInteger(0x00F02D24)
    IPC.reply(string.format("DIALOG: Knopf %d (%s), hinterlegter Zweck %s",
      knopf, knopf == 22 and "Ja" or "Nein", tostring(zweck)))
    local ok, err = pcall(function()
      core.exposeCode(0x00494950, 1, 0)(knopf)
    end)
    IPC.reply("DIALOG: zurueck, ok=" .. tostring(ok) ..
      (ok and "" or (" - " .. tostring(err))))
    return true
  end










  if cmd.optionen ~= nil then
    local nr = tonumber(cmd.optionen)
    if nr == nil then
      IPC.warn("OPTIONEN: Nummer fehlt.")
      return false
    end
    local ok, err = pcall(function()
      core.exposeCode(0x00496B80, 1, 0)(nr)
    end)
    IPC.reply(string.format("OPTIONEN: Knopf %d gedrueckt, ok=%s%s",
      nr, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end










  if cmd.laden ~= nil then
    local nr = tonumber(cmd.laden)
    if nr == nil then
      IPC.warn("LADEN: Nummer fehlt.")
      return false
    end
    verwerfeAufgeschoben("laden")
    local ok, err = pcall(function()
      core.exposeCode(0x004943B0, 1, 0)(nr)
    end)
    IPC.reply(string.format("LADEN: Knopf %d gedrueckt, ok=%s%s",
      nr, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end






  if cmd.unteropt ~= nil then
    local nr = tonumber(cmd.unteropt)
    if nr == nil then return false end
    local ok, err = pcall(function()
      core.exposeCode(0x00493BD0, 1, 0)(nr)
    end)
    IPC.reply(string.format("UNTEROPT: Knopf %d, ok=%s%s", nr, tostring(ok),
      ok and "" or (" - " .. tostring(err))))
    return true
  end





  if cmd.poke ~= nil then
    local adr = tonumber(cmd.poke)
    local wert = tonumber(cmd.wert)
    if adr == nil or wert == nil then
      IPC.warn("POKE: Adresse oder Wert fehlt.")
      return false
    end
    local alt = core.readInteger(adr)
    core.writeInteger(adr, wert)
    IPC.reply(string.format("POKE 0x%08X: %s -> %d", adr, tostring(alt), wert))
    return true
  end












  local function lordListe()
    local liste = {}
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 and (core.readSmallInteger(b + 0x8E) or -1) == 55 then


        table.insert(liste, { nr = i, sp = core.readSmallInteger(b + 0x96) or -1,
          x = math.floor((core.readSmallInteger(b + 0xB6) or 0) / 8), y = math.floor((core.readSmallInteger(b + 0xB8) or 0) / 8),
          hp = core.readInteger(b + 0x3C8) or 0, max = core.readInteger(b + 0x3CC) or 0 })
      end
    end
    return liste
  end

  if cmd.lords ~= nil then
    local liste = lordListe()
    for _, l in ipairs(liste) do
      IPC.reply(string.format("LORD %d: Spieler %d bei (%d,%d), Leben %d von %d", l.nr, l.sp, l.x, l.y, l.hp, l.max))
    end
    IPC.reply(string.format("LORDS: %d gefunden (Tick %d).", #liste, tick()))
    return true
  end

  if cmd.lordwacht ~= nil then
    if cmd.lordwacht == false then
      lordWacht = nil
      log(INFO, "LORDWACHT: aus.")
      return true
    end
    local halt = {}
    if type(cmd.halt) == "table" then for _, h in ipairs(cmd.halt) do halt[h] = true end
    elseif type(cmd.halt) == "string" then halt[cmd.halt] = true end



    local ziel = (type(cmd.ziel) == "table" and #cmd.ziel == 2) and { tonumber(cmd.ziel[1]), tonumber(cmd.ziel[2]) } or nil
    lordWacht = { lords = {}, haltTreffer = halt.treffer, haltTod = halt.tod, ziel = ziel, start = tick(),
                  alle = tonumber(cmd.alle) or 50, naechste = tick(), getroffen = false, getroffenWo = false }
    local n = 0
    for _, l in ipairs(lordListe()) do
      local spaeter = (type(cmd.spaeter) == "table" and tonumber(cmd.spaeter[tostring(l.nr)])) or 0
      lordWacht.lords[l.nr] = { sp = l.sp, hp = l.hp, max = l.max, stufe = 10, tot = false,
                                abTick = tick() + spaeter, gesetzt = 0, angekommen = false }
      n = n + 1
    end
    log(INFO, string.format("LORDWACHT: scharf fuer %d Lords (Tick %d), halt bei%s%s%s.", n, tick(),
      halt.treffer and " Treffer" or "", halt.tod and " Tod" or (halt.treffer and "" or " nichts"),
      ziel and string.format(", Ziel (%d,%d) wird gehalten", ziel[1], ziel[2]) or ""))
    return true
  end












  local function gebaeudeVon(sp, typ)
    local liste = {}
    for i = 1, gebaeudeObergrenze() do
      local b = GEBAEUDE + i * G_SCHRITT
      if (core.readSmallInteger(b + G_ZUSTAND) or 0) ~= 0 and core.readSmallInteger(b + G_TYP) == typ
         and (sp == nil or core.readSmallInteger(b + G_BESITZER) == sp) then
        table.insert(liste, { nr = i, sp = core.readSmallInteger(b + G_BESITZER),
          x = core.readSmallInteger(b + 0x102) or -1, y = core.readSmallInteger(b + 0x104) or -1,
          ex = core.readSmallInteger(b + 0x112) or -1, ey = core.readSmallInteger(b + 0x114) or -1 })
      end
    end
    return liste
  end

  if cmd.gebaeude ~= nil and type(cmd.gebaeude) == "table" then
    local g = cmd.gebaeude
    local liste = gebaeudeVon(tonumber(g.spieler), tonumber(g.typ))
    for _, e in ipairs(liste) do
      IPC.reply(string.format("GEBAEUDE %d: Typ %d, Spieler %d, Ort (%d,%d), Eingang (%d,%d)",
        e.nr, tonumber(g.typ), e.sp, e.x, e.y, e.ex, e.ey))
    end
    IPC.reply(string.format("GEBAEUDE: %d gefunden.", #liste))
    return true
  end

  if cmd.gruppe ~= nil and type(cmd.gruppe) == "table" then
    local g = cmd.gruppe
    local sp, typ = tonumber(g.spieler), tonumber(g.typ)
    local nummern = {}
    if type(g.nr) == "table" then
      for _, n in ipairs(g.nr) do table.insert(nummern, tonumber(n)) end
    else
      for i = 1, einheitObergrenze() do
        local b = 0x0138854C + i * 1168
        if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
           and (typ == nil or core.readSmallInteger(b + 0x8E) == typ)
           and (sp == nil or core.readSmallInteger(b + 0x96) == sp) then
          table.insert(nummern, i)
        end
      end
    end
    local zx, zy = tonumber(g.x), tonumber(g.y)
    if g.zu ~= nil then
      local geb = gebaeudeVon(sp, tonumber(g.zu))[1]
      if geb == nil then IPC.warn("GRUPPE: kein Gebaeude Typ " .. tostring(g.zu)) return false end
      zx, zy = geb.ex, geb.ey
      IPC.reply(string.format("GRUPPE: Ziel = Eingang Gebaeude %d (Typ %d) bei (%d,%d).", geb.nr, g.zu, zx, zy))
    end
    _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
    local ok, teile = 0, {}
    for _, nr in ipairs(nummern) do
      local b = 0x0138854C + nr * 1168
      local x = math.floor((core.readSmallInteger(b + 0xB6) or 0) / 8)
      local y = math.floor((core.readSmallInteger(b + 0xB8) or 0) / 8)
      local tx, ty = zx, zy
      if g.halt == true then tx, ty = x, y end
      local rv = "-"
      if tx ~= nil and ty ~= nil then
        local gut, r = pcall(_setDest, UNITS_STATE, nr, tx, ty, 0)
        rv = gut and tostring(r) or "Fehler"
        if gut and r == 1 then ok = ok + 1 end
      end
      if #teile < 30 then
        table.insert(teile, string.format("%d:T%d@(%d,%d)%s", nr, core.readSmallInteger(b + 0x8E) or -1, x, y,
          rv ~= "-" and ("=" .. rv) or ""))
      end
    end
    IPC.reply(string.format("GRUPPE Tick %d: %d Einheiten%s%s, angenommen %d: %s", tick(), #nummern,
      typ and (" Typ " .. typ) or "", sp and (" Spieler " .. sp) or "", ok, table.concat(teile, " ")))
    return true
  end








  if cmd.einheitwacht ~= nil then
    if cmd.einheitwacht == false then
      einheitWacht = nil
      IPC.reply("EINHEITWACHT: aus.")
      return true
    end
    local w = cmd.einheitwacht
    einheitWacht = { e = {}, alle = tonumber(w.alle) or 10, naechste = tick() }
    local n = 0
    for _, nr in ipairs(w.nr or {}) do einheitWacht.e[tonumber(nr)] = {}; n = n + 1 end
    IPC.reply(string.format("EINHEITWACHT: scharf fuer %d Einheiten (Tick %d), Orte alle %d Ticks.", n, tick(), einheitWacht.alle))
    return true
  end










  if cmd.halten ~= nil then
    local h = cmd.halten
    if h == false then
      local n = 0
      for _ in pairs(festhalten) do n = n + 1 end
      festhalten = {}
      IPC.reply(string.format("HALTEN: alle %d losgelassen (Tick %d).", n, tick()))
      return true
    end
    if h.zurueck == true or h.zurueck == "arbeit" then




      _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
      local n, ok, arbeit = 0, 0, 0
      for nr, f in pairs(festhalten) do
        n = n + 1
        local tx, ty = f.altx, f.alty
        if h.zurueck == "arbeit" then
          local w = core.readSmallInteger(0x0138854C + nr * 1168 + 0x338) or 0
          if w > 0 and w < 2000 then
            local g = GEBAEUDE + w * G_SCHRITT
            if (core.readSmallInteger(g + G_ZUSTAND) or 0) ~= 0 then
              tx, ty = core.readSmallInteger(g + 0x112), core.readSmallInteger(g + 0x114)
              arbeit = arbeit + 1
            end
          end
        end
        if tx and tx > 0 then
          local gut, r = pcall(_setDest, UNITS_STATE, nr, tx, ty, 0)
          if gut and r == 1 then ok = ok + 1 end
        end
      end
      if h.zurueck == "arbeit" then
        festhalten = {}
        IPC.reply(string.format("HALTEN: alle %d losgelassen, %d zum Arbeitsgebaeude, angenommen %d (Tick %d).", n, arbeit, ok, tick()))
        return true
      end
      festhalten = {}
      IPC.reply(string.format("HALTEN: alle %d losgelassen, altes Ziel bei %d wiederhergestellt (Tick %d).", n, ok, tick()))
      return true
    end
    if type(h.los) == "table" then
      for _, nr in ipairs(h.los) do festhalten[tonumber(nr)] = nil end
      IPC.reply(string.format("HALTEN: %d losgelassen (Tick %d).", #h.los, tick()))
      return true
    end
    local sp, typ = tonumber(h.spieler), tonumber(h.typ)
    local nummern = {}
    if type(h.nr) == "table" then
      for _, n in ipairs(h.nr) do table.insert(nummern, tonumber(n)) end
    else
      for i = 1, einheitObergrenze() do
        local b = 0x0138854C + i * 1168
        if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 and (typ == nil or core.readSmallInteger(b + 0x8E) == typ)
           and (sp == nil or core.readSmallInteger(b + 0x96) == sp) then
          table.insert(nummern, i)
        end
      end
    end
    local zx, zy = tonumber(h.x), tonumber(h.y)
    if h.zu ~= nil then
      local geb = gebaeudeVon(sp, tonumber(h.zu))[1]
      if geb == nil then IPC.warn("HALTEN: kein Gebaeude Typ " .. tostring(h.zu)) return false end
      zx, zy = geb.ex, geb.ey
    end
    _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
    local ok = 0
    for _, nr in ipairs(nummern) do
      local b = 0x0138854C + nr * 1168
      local tx, ty = zx, zy
      if h.hier == true then
        tx = math.floor((core.readSmallInteger(b + 0xB6) or 0) / 8)
        ty = math.floor((core.readSmallInteger(b + 0xB8) or 0) / 8)
      end
      if tx ~= nil and ty ~= nil then


        local vorher = festhalten[nr]
        local ax = vorher and vorher.altx or core.readSmallInteger(b + 0xC8)
        local ay = vorher and vorher.alty or core.readSmallInteger(b + 0xCA)
        local gut, r = pcall(_setDest, UNITS_STATE, nr, tx, ty, 0)
        if gut and r == 1 then ok = ok + 1 end
        festhalten[nr] = { x = tx, y = ty, gesetzt = 0, letzter = -100, uid = core.readInteger(b + 0x98),
          altx = ax, alty = ay }
      end
    end
    IPC.reply(string.format("HALTEN Tick %d: %d Einheiten festgehalten%s, Befehl angenommen %d.", tick(), #nummern,
      (zx and not h.hier) and string.format(" bei (%d,%d)", zx, zy) or (h.hier and " auf der Stelle" or ""), ok))
    return true
  end




  if cmd.arbeitsplatz ~= nil and type(cmd.arbeitsplatz) == "table" then
    local sp, typ = tonumber(cmd.arbeitsplatz.spieler), tonumber(cmd.arbeitsplatz.typ)
    local teile = {}
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 and (typ == nil or core.readSmallInteger(b + 0x8E) == typ)
         and (sp == nil or core.readSmallInteger(b + 0x96) == sp) then
        local w = core.readSmallInteger(b + 0x338) or -1
        local gt, ex, ey = -1, -1, -1
        if w > 0 and w < 2000 then
          local g = GEBAEUDE + w * G_SCHRITT
          gt, ex, ey = core.readSmallInteger(g + G_TYP) or -1, core.readSmallInteger(g + 0x112) or -1, core.readSmallInteger(g + 0x114) or -1
        end
        table.insert(teile, string.format("%d:Z%d/U%d/W%d/G%d(T%d@%d,%d)", i, core.readSmallInteger(b + 0x2C0) or -1,
          core.readSmallInteger(b + 0x380) or -1, core.readSmallInteger(b + 0x388) or -1, w, gt, ex, ey))
      end
    end
    IPC.reply(string.format("ARBEITSPLATZ Tick %d (%d): %s", tick(), #teile, table.concat(teile, " ")))
    return true
  end





  if cmd.aufloesen ~= nil and type(cmd.aufloesen) == "table" then
    local a = cmd.aufloesen
    local sp, typ, anzahl = tonumber(a.spieler), tonumber(a.typ), tonumber(a.anzahl) or 9999
    local nummern = {}
    if type(a.nr) == "table" then
      for _, n in ipairs(a.nr) do table.insert(nummern, tonumber(n)) end
    else
      for i = 1, einheitObergrenze() do
        if #nummern >= anzahl then break end
        local b = 0x0138854C + i * 1168
        if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 and core.readSmallInteger(b + 0x8E) == typ
           and (sp == nil or core.readSmallInteger(b + 0x96) == sp) then
          table.insert(nummern, i)
        end
      end
    end
    local auf = core.exposeCode(0x0052EDC0, 2, 1)
    local teile = {}
    for _, nr in ipairs(nummern) do
      local ok, r = pcall(auf, UNITS_STATE, nr)
      table.insert(teile, string.format("%d=%s", nr, ok and tostring(r) or "Fehler"))
    end
    IPC.reply(string.format("AUFLOESEN Tick %d: %d Einheiten (Rueckgabe 1 = mit Lagerfeuer zum Bauern): %s",
      tick(), #nummern, table.concat(teile, " ")))
    return true
  end






  if cmd.zickzack ~= nil then
    if cmd.zickzack == false then zickzack = nil; log(INFO, "ZICKZACK: aus.") return true end
    local z = cmd.zickzack
    zickzack = { nr = tonumber(z.nr), a = z.a, b = z.b, alle = math.max(1, tonumber(z.alle) or 10),
                 ticks = tonumber(z.ticks) or 200, t0 = nil, n = 0 }
    log(INFO, string.format("ZICKZACK: Einheit %d zwischen (%d,%d) und (%d,%d), Wechsel alle %d Ticks, %d Ticks lang.",
      zickzack.nr, z.a[1], z.a[2], z.b[1], z.b[2], zickzack.alle, zickzack.ticks))
    return true
  end














  local PARAM = 0x0191D768 + 0x7A850
  local function befehlAbsetzen(nr, werte)
    local pWerte = werte
    if nr == 113 then
      local ich = core.readInteger(SLOT_ICH) or -1
      local p2pKind = tonumber(werte[1]) or -1
      local target = tonumber(werte[2]) or 0
      local rawSenderVal = werte[5]
      local rawSender = tonumber(rawSenderVal)
      if rawSenderVal ~= nil and rawSender == nil then
        log(WARNING, string.format(
          "FAIRNESS F3 blockiert Befehl 113 (Art %d): ungueltiger Absender %s",
          p2pKind, tostring(rawSenderVal)))
        return false, "F3_non_ally_refused"
      end
      local sender = (rawSender == nil or rawSender == 0) and ich or rawSender
      local allied, myTeam, targetTeam = istVerbuendeter(ich, target)
      if ich < 1 or ich > 8 or not allied or sender ~= ich then
        log(WARNING, string.format(
          "FAIRNESS F3 blockiert Befehl 113 (Art %d): Absender %d (ich %d) -> Spieler %d ist kein Verbuendeter (Team %d vs %d)",
          p2pKind, sender, ich, target, myTeam, targetTeam))
        return false, "F3_non_ally_refused"
      end
      local normRes = tonumber(werte[3]) or 0
      if p2pKind == 2 then
        local res = tonumber(werte[3])
        if res == 8 then res = 7 end
        local amount = tonumber(werte[4])
        if res == nil or res ~= math.floor(res) or res < 2 or res > 24 or res == 5 then
          IPC.warn(string.format("FAIRNESS blockiert Befehl 113: ungueltige Ware %s", tostring(werte[3])))
          return false, "invalid_ware"
        end
        if amount == nil or amount <= 0 or amount ~= math.floor(amount) then
          IPC.warn(string.format("FAIRNESS blockiert Befehl 113: ungueltige Menge %s", tostring(werte[4])))
          return false, "invalid_amount"
        end
        local stock = ware(ich, res) or 0
        if stock < amount then
          IPC.warn(string.format(
            "FAIRNESS blockiert Befehl 113: Vorrat Ware %d (%d < %d)",
            res, stock, amount))
          return false, "insufficient_stock"
        end
        if res ~= 15 then
          local space = empfaengerKapazitaet(target, res)
          if space < amount then
            IPC.warn(string.format(
              "FAIRNESS blockiert Befehl 113: Empfaenger %d Lagerkapazitaet fuer Ware %d (%d < %d)",
              target, res, space, amount))
            return false, "insufficient_recipient_capacity"
          end
        end
        normRes = res
      end
      pWerte = {
        tonumber(werte[1]) or 0,
        tonumber(werte[2]) or 0,
        normRes,
        tonumber(werte[4]) or 0,
        sender,
        tonumber(werte[6]) or 0,
      }
    elseif nr == 42 then
      local ich = core.readInteger(SLOT_ICH) or -1
      local p1 = tonumber(werte[1])
      local p2 = tonumber(werte[2])
      local p3 = tonumber(werte[3])
      local p4 = tonumber(werte[4])
      local info, err = pruefeTurmGeraet(p1, p2, p3, p4, ich, nil)
      if info == nil then
        IPC.warn("FAIRNESS blockiert Befehl 42: " .. tostring(err))
        return false, err
      end
    end
    for i = 0, 5 do core.writeInteger(PARAM + i * 4, tonumber(pWerte[i + 1]) or 0) end
    _befehlFn = _befehlFn or core.exposeCode(0x00489100, 2, 1)
    local ok, err = pcall(_befehlFn, 0x0191D768, nr)
    if ok then abgesetzt = true end


    if ok and stempel ~= nil and absenderAktiv() then
      local idx = core.readInteger(0x0191D768 + 0x2D824) or -1
      local e = 0x0191D768 + 0x3C67C + idx * 0x4F8
      if idx >= 0 and idx < 200 and core.readByte(e + 8) == (nr & 0xFF) and core.readByte(e + 9) == 1 then
        core.writeInteger(e + 4, ABSENDER_KENNUNG + stempel)
        ABSENDER_ZUSTAND.gestempelt = (ABSENDER_ZUSTAND.gestempelt or 0) + 1
      else
        IPC.warn(string.format("ABSENDER: Eintrag %d passt nicht (Art %s, Zustand %s) - Befehl %d nicht gestempelt",
          idx, tostring(core.readByte(e + 8)), tostring(core.readByte(e + 9)), nr))
      end
    end
    return ok, err
  end









  if cmd.eigenerPlatz ~= nil then
    if platzFest ~= nil or #aufgeschoben > 0 or #aufgeschobeneQuittungen > 0 then
      verwerfeAufgeschoben("eigenerPlatz")
    end
    local sp = tonumber(cmd.eigenerPlatz) or 1
    local alt = core.readInteger(0x0191D768 + 0x109E74)
    core.writeInteger(0x0191D768 + 0x109E74, sp)
    local fullAlt = core.readInteger(0x0191DE10 + sp * 4)
    if sp >= 1 and sp <= 8 and (core.readInteger(0x0191DE7C + sp * 4) or 0) == 0 then
      core.writeInteger(0x0191DE10 + sp * 4, 1)
    end
    IPC.reply(string.format("EIGENER PLATZ: %s -> %s; Mensch-Eintrag Platz %d: %s -> %s; gameOver %s",
      tostring(alt), tostring(core.readInteger(0x0191D768 + 0x109E74)), sp, tostring(fullAlt),
      tostring(core.readInteger(0x0191DE10 + sp * 4)), tostring(core.readInteger(0x0117D500))))
    return true
  end







  local function platzGeht(sp, mapper, groesse, x, y)
    core.writeInteger(0x01FE7BBC, 0)
    _platzFn = _platzFn or core.exposeCode(0x005037B0, 6, 1)
    local ok = pcall(_platzFn, 0x01A93208, sp, x, y, mapper, groesse)
    return ok and (core.readInteger(0x01FE7B3C) or 1) == 0, core.readInteger(0x01FE7B3C), core.readInteger(0x01FE7B40)
  end

  if cmd.platz ~= nil and type(cmd.platz) == "table" then
    local p = cmd.platz
    local geht, f, grund = platzGeht(tonumber(p.spieler) or 1, tonumber(p.mapper), tonumber(p.groesse), tonumber(p.x), tonumber(p.y))
    IPC.reply(string.format("PLATZ (%d,%d) Mapper %d Groesse %d: %s (Fehler %s, Grund %s)", p.x, p.y, p.mapper,
      p.groesse, geht and "GEHT" or "geht nicht", tostring(f), tostring(grund)))
    return true
  end

  if cmd.platzsuche ~= nil and type(cmd.platzsuche) == "table" then
    local p = cmd.platzsuche
    local sp, m, g = tonumber(p.spieler) or 1, tonumber(p.mapper), tonumber(p.groesse)
    local cx, cy, r, max = tonumber(p.x), tonumber(p.y), tonumber(p.r) or 15, tonumber(p.max) or 8
    local frei, geprueft = {}, 0
    local function pruefeTile(x, y)
      if #frei >= max then return true end
      if not aufKarte(x, y) then return false end
      geprueft = geprueft + 1
      if platzGeht(sp, m, g, x, y) then
        frei[#frei + 1] = string.format("(%d,%d)", x, y)
        if #frei >= max then return true end
      end
      return false
    end
    if max > 0 then
      if r >= 0 then pruefeTile(cx, cy) end
      for ring = 1, r do
        if #frei >= max then break end
        local xLeft = cx - ring
        if xLeft >= 0 and xLeft < 400 then
          local dyMin = math.max(-ring, -cy)
          local dyMax = math.min(ring, 399 - cy)
          for dy = dyMin, dyMax do
            if pruefeTile(xLeft, cy + dy) then break end
          end
        end
        if #frei >= max then break end
        local yTop, yBot = cy - ring, cy + ring
        local topIn = yTop >= 0 and yTop < 400
        local botIn = yBot >= 0 and yBot < 400
        if topIn or botIn then
          local dxMin = math.max(-ring + 1, -cx)
          local dxMax = math.min(ring - 1, 399 - cx)
          for dx = dxMin, dxMax do
            local x = cx + dx
            if topIn and pruefeTile(x, yTop) then break end
            if botIn and pruefeTile(x, yBot) then break end
          end
        end
        if #frei >= max then break end
        local xRight = cx + ring
        if xRight >= 0 and xRight < 400 then
          local dyMin = math.max(-ring, -cy)
          local dyMax = math.min(ring, 399 - cy)
          for dy = dyMin, dyMax do
            if pruefeTile(xRight, cy + dy) then break end
          end
        end
      end
    end
    IPC.reply(string.format("PLATZSUCHE Mapper %d Groesse %d um (%d,%d): %d frei von %d geprueft: %s", m, g, cx, cy,
      #frei, geprueft, table.concat(frei, " ")))
    return true
  end





  if cmd.platzkarte ~= nil and type(cmd.platzkarte) == "table" then
    local p = cmd.platzkarte
    local sp, m, g = tonumber(p.spieler) or 1, tonumber(p.mapper), tonumber(p.groesse)
    local x0, y0, x1, y1 = tonumber(p.x0), tonumber(p.y0), tonumber(p.x1), tonumber(p.y1)
    local zeichen = "0123456789abcdefghijklmnopqrstuvwxyz"
    local outP = { string.format("mapper=%d groesse=%d x0=%d y0=%d x1=%d y1=%d", m, g, x0, y0, x1, y1) }
    local gut, alle = 0, 0
    for y = y0, y1 do
      local zeile = {}
      for x = x0, x1 do
        alle = alle + 1
        if not aufKarte(x, y) then
          zeile[#zeile + 1] = "0"
        else
          local geht, _, grund = platzGeht(sp, m, g, x, y)
          if geht then gut = gut + 1; zeile[#zeile + 1] = "+"
          else
            local gr = tonumber(grund) or -1
            zeile[#zeile + 1] = (gr >= 0 and gr < 36) and zeichen:sub(gr + 1, gr + 1) or "?"
          end
        end
      end
      outP[#outP + 1] = table.concat(zeile)
    end
    if not schreibeDateiAtomar(abzugPfad("platzkarte.txt", cmd.player), outP) then return false end
    IPC.reply(string.format("PLATZKARTE Mapper %d Groesse %d (%d,%d)-(%d,%d): %d von %d gehen -> abzug/platzkarte.txt",
      m, g, x0, y0, x1, y1, gut, alle))
    return true
  end







  if cmd.rohstoffkarte ~= nil and type(cmd.rohstoffkarte) == "table" then
    local g = cmd.rohstoffkarte
    local x0, y0, x1, y1 = tonumber(g.x0) or 0, tonumber(g.y0) or 0, tonumber(g.x1) or 399, tonumber(g.y1) or 399
    local n = {}
    if g.nurBaeume ~= true then
      local readInt, readWord, readByte = core.readInteger, core.readSmallInteger, core.readByte
      local outR = { string.format("x0=%d y0=%d x1=%d y1=%d", x0, y0, x1, y1) }
      for y = y0, y1 do
        local zeile = {}
        local basis = readInt(0x023372F8 + y * 12 + 8) or 0
        for x = x0, x1 do
          local k = basis + x
          local l = readInt(0x01BF8368 + k * 4) or 0
          local l2 = readByte(0x01C471E8 + k) or 0
          local geb = readWord(0x01C95BB8 + k * 2) or 0
          local c = "."
          if g.mauern and (l & MAUERBIT) ~= 0 then
            c = (geb ~= 0) and "T" or tostring(math.min(readByte(BESITZER + k) or 9, 9))
          elseif (l & 0x30) ~= 0 then c = "#"
          elseif geb ~= 0 then c = "B"
          elseif (l & 0x20000) ~= 0 then c = "b"
          elseif (l & 0x80000) ~= 0 then c = "i"
          elseif l < 0 or (l & 0x80000000) ~= 0 then c = "o"
          elseif (l & 0x100000) ~= 0 then c = "x"
          elseif (l & 0x01) ~= 0 then c = "w"
          elseif (l2 & 0x90) ~= 0 then c = "G"
          elseif (l2 & 0x01) ~= 0 then c = "s" end
          n[c] = (n[c] or 0) + 1
          zeile[#zeile + 1] = c
        end
        outR[#outR + 1] = table.concat(zeile)
      end
      if not schreibeDateiAtomar(abzugPfad("rohstoffe.txt", cmd.player), outR) then return false end
    end
    local LS = 0x00F2CC38
    local anzahl = core.readInteger(LS + 16) or 0
    local outB = { "nr art zustand x y stufe rest voll groesse" }
    local lebend = 0
    local readInt, readWord, sfmt = core.readInteger, core.readSmallInteger, string.format
    for i = 1, math.min(anzahl, 1999) do
      local t = LS + 28 + i * 156
      local zust = readWord(t + 68) or 0
      if zust ~= 0 then
        lebend = lebend + 1
        outB[#outB + 1] = sfmt("%d %d %d %d %d %d %d %d %d", i, readWord(t + 70) or -1, zust,
          readWord(t + 98) or -1, readWord(t + 100) or -1, readInt(t + 128) or -1,
          readWord(t + 120) or -1, readWord(t + 122) or -1, readWord(t + 108) or -1)
      end
    end
    if not schreibeDateiAtomar(abzugPfad("baeume.txt", cmd.player), outB) then return false end
    local teile = {}
    for c, z in pairs(n) do teile[#teile + 1] = c .. "=" .. z end
    IPC.reply(string.format("ROHSTOFFKARTE (%d,%d)-(%d,%d): %s; Baeume %d von maxTreeCount %d -> abzug/rohstoffe.txt, baeume.txt",
      x0, y0, x1, y1, table.concat(teile, " "), lebend, anzahl))
    return true
  end







  if cmd.lagebild ~= nil then
    local E = 0x0138854C
    local readInt, readWord = core.readInteger, core.readSmallInteger
    local sfmt = string.format
    local WEGNETZ = 0x01DF70D8
    _kannHin = _kannHin or core.exposeCode(0x004A5320, 5, 1)
    local function feld(x, y) return (readInt(0x023372F8 + y * 12 + 8) or 0) + x end

    local von = (type(cmd.von) == "table" and cmd.von) or {}
    local ex, ey = tonumber(von[1]) or 165, tonumber(von[2]) or 111
    local vonGebiet = readWord(WEGNETZ + feld(ex, ey) * 2) or 0

    for r = 1, 4 do
      if vonGebiet > 0 then break end
      for dx = -r, r do
        for dy = -r, r do
          if vonGebiet == 0 then
            vonGebiet = readWord(WEGNETZ + feld(ex + dx, ey + dy) * 2) or 0
          end
        end
      end
    end
    local ich = tonumber(cmd.fuer) or readInt(0x01A275DC) or 1
    local gebietErreichbar = {}
    local function areaErreichbar(a)
      if a <= 0 then return 0 end
      local cached = gebietErreichbar[a]
      if cached ~= nil then return cached end
      local ok, r = pcall(_kannHin, 0x012BB8C8, ich, vonGebiet, a, 0)
      local val = (ok and r ~= 0) and 1 or 0
      gebietErreichbar[a] = val
      return val
    end
    local function pruefe(px, py)
      if px >= 0 and px < 400 and py >= 0 and py < 400 then
        local a = readWord(WEGNETZ + feld(px, py) * 2) or 0
        if a > 0 and areaErreichbar(a) == 1 then return true end
      end
      return false
    end

    local outL = {
      sfmt("tick %d", tick()),
      "nr besitzer typ x y leben zustand zielart zieleinheit zieluid zielgebaeude ziel zielx ziely laufx laufy auswahlvon auswahlmarke gruppe gruppenuid ladung arbeitsplatz erreichbar nahziel nahangreifer",
    }
    local n, maxN = 0, einheitObergrenze(readInt(0x01387F38) or 0)
    for i = 1, maxN do
      local u = E + i * 1168
      local typ = readWord(u + 0x8E) or 0
      if typ > 0 and (readWord(u + 0x8C) or 0) ~= 0 and (readWord(u + 672) or 0) == 0 then
        n = n + 1
        local erreichbarE = -1
        local besE = readWord(u + 0x96) or -1
        local ux, uy = (readWord(u + 0xB6) or 0) // 8, (readWord(u + 0xB8) or 0) // 8
        if besE ~= ich and besE > 0 and vonGebiet > 0 then
          erreichbarE = 0
          if ux >= 0 and ux < 400 and uy >= 0 and uy < 400 then
            local a = readWord(WEGNETZ + feld(ux, uy) * 2) or 0
            if a > 0 then erreichbarE = areaErreichbar(a) end
          end
        end
        outL[#outL + 1] = sfmt("%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",
          i, besE, typ, ux, uy,
          readInt(u + 968) or -1, readWord(u + 704) or -1, readWord(u + 924) or -1,
          readWord(u + 926) or -1, readInt(u + 928) or -1, readWord(u + 822) or -1,
          readWord(u + 782) or -1, readWord(u + 784) or -1, readWord(u + 786) or -1,
          readWord(u + 0xC8) or -1, readWord(u + 0xCA) or -1,
          readWord(u + 178) or -1, readWord(u + 180) or -1,
          readWord(u + 728) or -1, readInt(u + 740) or -1,
          readWord(u + 904) or -1, readWord(u + 824) or -1, erreichbarE,
          readWord(u + 830) or -1, readWord(u + 942) or -1)
      end
    end
    if not schreibeDateiAtomar(abzugPfad("lagebild.txt", cmd.player), outL) then return false end

    local outG = { "nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer ex ey" }
    local ng, maxG = 0, gebaeudeObergrenze(readInt(GEBAEUDE + 8) or 0)
    for i = 1, maxG do
      local b = GEBAEUDE + i * G_SCHRITT
      local st = readWord(b + G_ZUSTAND) or 0
      if st ~= 0 and st ~= 3 then
        ng = ng + 1
        local bx, by = readWord(b + 0x102) or -1, readWord(b + 0x104) or -1
        local gr = readInt(b + 0x10C) or 1
        if gr < 1 or gr > 12 then gr = 3 end
        local erreichbar = 0
        if vonGebiet > 0 and bx >= 1 and by >= 1 then
          for d = -1, gr do
            if pruefe(bx + d, by - 1) or pruefe(bx + d, by + gr)
               or pruefe(bx - 1, by + d) or pruefe(bx + gr, by + d) then
              erreichbar = 1
              break
            end
          end
        end
        outG[#outG + 1] = sfmt("%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",
          i, readWord(b + G_BESITZER) or -1,
          readWord(b + G_TYP) or -1, bx, by, readWord(b + G_LEBEN) or -1,
          readInt(b + 0xEC) or 0, erreichbar, readInt(b + 0x198) or -1, readInt(b + 0x19C) or -1,
          readWord(b + 0x1A6) or -1, readInt(b + 0x1A0) or -1, readWord(b + 0x2D2) or 0,
          readWord(b + 0x112) or -1, readWord(b + 0x114) or -1)
      end
    end
    if not schreibeDateiAtomar(abzugPfad("gebaeude.txt", cmd.player), outG) then return false end

    local nf = 0
    local outF = { "x y" }
    local anzE = readInt(0x02350304) or 0
    if anzE > 3000 then anzE = 3000 end
    for i = 1, anzE - 1 do
      local e = 0x02350300 + i * 0xE8
      if (readWord(e + 0x3C) or 0) == 2 and (readWord(e + 0x3E) or 0) == 9 then
        local k = readInt(e + 0x60) or -1
        if k >= 0 and k < 80400 then
          local lo, hi = 0, 399
          while lo <= hi do
            local mid = (lo + hi) // 2
            local start = readInt(0x023372F8 + mid * 12 + 4) or 0
            local ende = mid < 399 and (readInt(0x023372F8 + (mid + 1) * 12 + 4) or 80400) or 80400
            if k < start then
              hi = mid - 1
            elseif k >= ende then
              lo = mid + 1
            else
              local x0 = readInt(0x023372F8 + mid * 12) or 0
              outF[#outF + 1] = sfmt("%d %d", x0 + k - start, mid)
              nf = nf + 1
              break
            end
          end
        end
      end
    end
    if not schreibeDateiAtomar(abzugPfad("feuer.txt", cmd.player), outF) then return false end
    IPC.reply(sfmt("LAGEBILD Tick %d: Spieler %d, %d Einheiten, %d Gebaeude, %d Bodenfeuer -> abzug/lagebild.txt, gebaeude.txt, feuer.txt",
      tick(), ich, n, ng, nf))
    return true
  end








  if cmd.wegkarte ~= nil and type(cmd.wegkarte) == "table" then
    local g = cmd.wegkarte
    local x0, y0 = tonumber(g.x0) or 0, tonumber(g.y0) or 0
    local x1, y1 = tonumber(g.x1) or 399, tonumber(g.y1) or 399
    local readInt, readWord, readByte = core.readInteger, core.readSmallInteger, core.readByte
    local sfmt, tconcat = string.format, table.concat
    local outW = { sfmt("tick %d x0=%d y0=%d x1=%d y1=%d", tick(), x0, y0, x1, y1) }
    local n, offen = 0, 0
    for y = y0, y1 do
      local basis = (y >= 0 and y < 400) and (readInt(0x023372F8 + y * 12 + 8) or 0) or 0
      local zeile = {}
      for x = x0, x1 do
        if not aufKarte(x, y) then
          zeile[#zeile + 1] = "0:0:0:0:0:0"
          n = n + 1
        else
          local k = basis + x
          local link = readByte(0x01E1E4F8 + k) or 0
          local geb = readWord(0x01C95BB8 + k * 2) or 0
          local gtyp = (geb > 0) and (readWord(GEBAEUDE + geb * G_SCHRITT + G_TYP) or -1) or 0
          zeile[#zeile + 1] = sfmt("%x:%d:%d:%x:%d:%d", link, geb,
            readWord(0x01DF70D8 + k * 2) or 0, (readInt(0x01BF8368 + k * 4) or 0) & 0xFFFFFFFF,
            readByte(0x01D32C38 + k) or 0, gtyp)
          n = n + 1
          if link ~= 0 then offen = offen + 1 end
        end
      end
      outW[#outW + 1] = tconcat(zeile, " ")
    end
    if not schreibeDateiAtomar(abzugPfad("wegkarte.txt", cmd.player), outW) then return false end
    IPC.reply(sfmt("WEGKARTE Tick %d (%d,%d)-(%d,%d): %d Felder, %d mit Weg -> abzug/wegkarte.txt", tick(),
      x0, y0, x1, y1, n, offen))
    return true
  end






  if cmd.gruenland ~= nil and type(cmd.gruenland) == "table" then
    local g = cmd.gruenland
    local x0, y0, x1, y1 = tonumber(g.x0), tonumber(g.y0), tonumber(g.x1), tonumber(g.y1)
    local n = { G = 0, s = 0, ["#"] = 0, x = 0, ["."] = 0 }
    local outGr = { string.format("x0=%d y0=%d x1=%d y1=%d", x0, y0, x1, y1) }
    for y = y0, y1 do
      local zeile = {}
      local basis = core.readInteger(0x023372F8 + y * 12 + 8) or 0
      for x = x0, x1 do
        local k = basis + x
        local l = core.readInteger(0x01BF8368 + k * 4) or 0
        local l2 = core.readByte(0x01C471E8 + k) or 0
        local c = "."
        if (l & 0x30) ~= 0 then c = "#"
        elseif (l & 0x100000) ~= 0 then c = "x"
        elseif (l2 & 0x90) ~= 0 then c = "G"
        elseif (l2 & 0x01) ~= 0 then c = "s" end
        n[c] = n[c] + 1
        zeile[#zeile + 1] = c
      end
      outGr[#outGr + 1] = table.concat(zeile)
    end
    if not schreibeDateiAtomar(abzugPfad("gruenland.txt", cmd.player), outGr) then return false end
    log(INFO, string.format("GRUENLAND (%d,%d)-(%d,%d): G=%d s=%d #=%d x=%d .=%d -> abzug/gruenland.txt",
      x0, y0, x1, y1, n.G, n.s, n["#"], n.x, n["."]))
    return true
  end










  if cmd.laufDirekt ~= nil then
    laufDirekt = cmd.laufDirekt == true
    IPC.reply("LAUFDIREKT: " .. tostring(laufDirekt))
    return true
  end

  if cmd.zugpruefung ~= nil and type(cmd.zugpruefung) == "table" then
    local z = cmd.zugpruefung
    local nr, x, y = tonumber(z.nr) or 0, tonumber(z.x) or 0, tonumber(z.y) or 0
    local u = 0x0138854C + nr * 1168
    local tribe = core.readSmallInteger(u + 728) or -1
    local owner = core.readSmallInteger(u + 0x96) or -1
    local ux, uy = math.floor((core.readSmallInteger(u + 0xB6) or 0) / 8), math.floor((core.readSmallInteger(u + 0xB8) or 0) / 8)
    local function feld(fx, fy) return (core.readInteger(0x023372F8 + fy * 12 + 8) or 0) + fx end
    local von = core.readSmallInteger(0x01DF70D8 + feld(ux, uy) * 2) or -1
    local zu = core.readSmallInteger(0x01DF70D8 + feld(x, y) * 2) or -1
    _kannHin = _kannHin or core.exposeCode(0x004A5320, 5, 1)
    local kannNav = core.exposeCode(0x004A6DF0, 5, 1)
    local aus = {}
    for _, sp in ipairs({ owner, 1 }) do
      local ok1, r1 = pcall(_kannHin, 0x012BB8C8, sp, von, zu, 0)
      local ok2, r2 = pcall(kannNav, 0x012BB8C8, sp, zu, ux, uy)
      table.insert(aus, string.format("Spieler %d: kannHin=%s kannNav=%s", sp, ok1 and tostring(r1) or "Fehler", ok2 and tostring(r2) or "Fehler"))
    end
    local ok3, r3 = false, "nicht gerufen"
    if z.ziehen == true and tribe > 0 then
      ok3, r3 = pcall(core.exposeCode(0x005263A0, 7, 1), 0x01667F78, tribe, x, y, 0, 1, 0)
    end
    IPC.reply(string.format("ZUGPRUEFUNG %d: Gruppe %d, Besitzer %d, bei (%d,%d) Gebiet %d -> (%d,%d) Gebiet %d | %s | giveTribeMoveInstruction=%s",
      nr, tribe, owner, ux, uy, von, x, y, zu, table.concat(aus, "; "), ok3 and tostring(r3) or tostring(r3)))
    return true
  end

  if cmd.abreissen ~= nil and type(cmd.abreissen) == "table" then
    local nr = tonumber(cmd.abreissen.nr) or 0
    if nr < 1 or nr > MAX_BUILDING_ID or nr ~= math.floor(nr) then
      IPC.reply(string.format("ABREISSEN Nr %s abgelehnt: ausserhalb 1..%d", tostring(cmd.abreissen.nr), MAX_BUILDING_ID))
      return true
    end
    local b = GEBAEUDE + nr * G_SCHRITT
    local ich = core.readInteger(0x01A275DC) or -1
    local zustand = core.readSmallInteger(b + G_ZUSTAND) or 0
    local besitzer = core.readSmallInteger(b + G_BESITZER) or -1
    local typ = core.readSmallInteger(b + G_TYP) or -1
    local uid = core.readInteger(b + 0xEC) or 0
    if zustand == 0 or besitzer ~= ich then
      IPC.reply(string.format("ABREISSEN Nr %d abgelehnt: Besitzer %d, ich %d, Zustand %d", nr, besitzer, ich, zustand))
      return true
    end
    local ok = befehlAbsetzen(29, { nr, math.max(0, math.min(50, tonumber(cmd.abreissen.rueckgabe) or 50)), uid })
    IPC.reply(string.format("ABREISSEN Tick %d: Nr %d (Typ %d, uid %d) - abgesetzt=%s", tick(), nr, typ, uid, tostring(ok)))
    return true
  end

















  if cmd.wegtest ~= nil and type(cmd.wegtest) == "table" then
    local w = cmd.wegtest
    local nr = tonumber(w.nr) or 0
    local u = 0x0138854C + nr * 1168
    local ich = core.readInteger(0x01A275DC) or -1
    if nr <= 0 or core.readSmallInteger(u + 0x96) ~= ich then
      IPC.reply(string.format("WEGTEST %d: keine eigene Einheit", nr))
      return true
    end
    _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
    local altX, altY = core.readSmallInteger(u + 0xC8) or -1, core.readSmallInteger(u + 0xCA) or -1
    local aus = {}
    local erster = w.erster == true
    for _, p in ipairs(w.punkte or {}) do
      local ok, r = pcall(_setDest, UNITS_STATE, nr, tonumber(p[1]) or 0, tonumber(p[2]) or 0, 0)
      local gut = ok and r ~= 0 and r ~= false
      aus[#aus + 1] = gut and "1" or "0"
      if erster and gut then break end
    end
    if altX >= 0 then pcall(_setDest, UNITS_STATE, nr, altX, altY, 0) end
    IPC.reply(string.format("WEGTEST %d: %s (Typ %d, altes Laufziel (%d,%d) zurueck)", nr, table.concat(aus, ""),
      core.readSmallInteger(u + 0x8E) or -1, altX, altY))
    return true
  end

  if cmd.angriff ~= nil and type(cmd.angriff) == "table" then
    local a = cmd.angriff
    if not cmd.ausSchlange then
      a._als = core.readInteger(SLOT_ICH)
      local t = tick()
      if schlangeTakt ~= nil and t < schlangeTakt then
        IPC.reply(string.format("ANGRIFF-Schlange: neue Partie (Tick %d nach %d) - %d alte Befehle verworfen", t, schlangeTakt, #angriffSchlange))
        ANGRIFF_DISPATCH.dropQueue("new_match", t)
      end
      schlangeTakt = t
      ANGRIFF_DISPATCH.assignRef(a, cmd.id)
      ANGRIFF_DISPATCH.snapshotAtEnqueue(a)
      local function angriffArt(x)
        if x._rallyExtend then return "rally_extend"
        elseif type(x.lauf) == "table" then
          return x.wieKlick and "lauf_klick" or "lauf_direkt"
        elseif x.ziel ~= nil then return "ziel"
        elseif x.gebaeude ~= nil then return "gebaeude"
        elseif x.zelt ~= nil then return "zelt"
        elseif x.besetzen ~= nil or x.bemannen ~= nil then return "besetzen"
        elseif x.verlassen ~= nil then return "verlassen"
        elseif type(x.graben) == "table" then return "graben"
        elseif type(x.zuschuetten) == "table" then return "zuschuetten"
        elseif type(x.boden) == "table" then return "boden"
        elseif type(x.mauerfeld) == "table" then return "mauerfeld"
        elseif type(x.mauer) == "table" then return "mauer"
        elseif x.halt then return "halt"
        end
        return "sonst"
      end
      local artA = angriffArt(a)
      local neueNr, ersetzt = {}, 0
      for _, nr in ipairs(a.einheiten or {}) do neueNr[tonumber(nr) or 0] = true end
      local klickBehalten = false
      for i = #angriffSchlange, 1, -1 do
        local alt = angriffSchlange[i]
        local nur = alt._als == a._als and type(alt.einheiten) == "table" and #alt.einheiten > 0
        if nur then
          for _, nr in ipairs(alt.einheiten) do
            if not neueNr[tonumber(nr) or 0] then nur = false; break end
          end
        end
        if nur then
          local altArt = angriffArt(alt)
          -- A vorrang order or new click drops ALL older orders for the same units.
          -- A direct move preserves only the immediately preceding wieKlick disengage click (hands.broken_off()).
          if not a.vorrang and artA == "lauf_direkt" and altArt == "lauf_klick" and not klickBehalten then
            klickBehalten = true
          elseif not a.vorrang and altArt == "halt" and artA ~= "halt" then
            -- preserve explicit halt barrier unless preempted by vorrang
          else
            if not alt._rallyExtend and alt._ref ~= nil then
              ANGRIFF_DISPATCH.record(alt, alt._als, "superseded", "replaced", { commands = 0, tick = t }, alt._explicitRef)
            end
            table.remove(angriffSchlange, i)
            ersetzt = ersetzt + 1
          end
        end
      end
      if ersetzt > 0 then
        IPC.reply(string.format("ANGRIFF Tick %d: %d aeltere Befehle fuer dieselben Einheiten ersetzt", t, ersetzt))
      end
      if a.vorrang then
        table.insert(angriffSchlange, 1, a)
      else
        table.insert(angriffSchlange, a)
      end
      ANGRIFF_DISPATCH.record(a, a._als, "queued", "pending", { commands = 0, tick = t }, false)
      local refSuffix = a._explicitRef and (" ref=" .. a._ref) or ""
      IPC.reply(string.format("ANGRIFF eingereiht Tick %d: %d Einheiten, Schlange %d%s%s", t, #(a.einheiten or {}),
        #angriffSchlange, a.vorrang and " (VORRANG)" or "", refSuffix))
      return true
    end
    if a._ref == nil then ANGRIFF_DISPATCH.assignRef(a, cmd.id) end
    local ich = core.readInteger(0x01A275DC) or -1
    if laufDirekt and not a.wieKlick and type(a.lauf) == "table" and heimPlatz ~= nil and ich ~= heimPlatz then
      _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
      local lx, ly, n, gut = tonumber(a.lauf[1]) or 0, tonumber(a.lauf[2]) or 0, 0, 0
      for _, nr in ipairs(a.einheiten or {}) do
        nr = tonumber(nr) or 0
        local u = 0x0138854C + nr * 1168
        if nr > 0 and core.readSmallInteger(u + 0x96) == ich and (core.readSmallInteger(u + 672) or 0) == 0 then
          festhalten[nr] = nil
          n = n + 1
          local ok, r = pcall(_setDest, UNITS_STATE, nr, lx, ly, 0)
          if ok and r ~= 0 and r ~= false then gut = gut + 1 end
        end
      end
      local nowT = tick()
      local dStatus = (gut > 0) and "dispatched" or "rejected"
      local dReason = (gut > 0) and "ok" or ((n == 0) and "no_valid_units" or "command_failed")
      ANGRIFF_DISPATCH.record(a, ich, dStatus, dReason, {
        art = 17, target = 0, uid = 0, tile = -1, x = lx, y = ly,
        adjusted = false, tribe = 0, commands = gut, tick = nowT,
      }, a._explicitRef)
      IPC.reply(string.format("ANGRIFF Tick %d: %d Einheiten von Spieler %d laufen direkt nach (%d,%d), %d angenommen",
        nowT, n, ich, lx, ly, gut))
      return true
    end
    local BITS = 0x01387F38 + 116
    local curT = tick()
    if auswahlTakt ~= nil and curT < auswahlTakt then
      auswahlZuletzt = {}
      auswahlGeklaert = {}
      letzteAuswahlDwords = {}
    end
    auswahlTakt = curT
    local totalSel = core.readInteger(0x01387F38 + 0x20) or 0
    local ownSelCount = core.readInteger(0x01387F38 + 0x24 + ich * 4) or 0
    local prevIds = auswahlZuletzt[ich]
    local fullClear = (not auswahlGeklaert[ich]) or totalSel > 0 or (prevIds ~= nil and ownSelCount > #prevIds) or (prevIds == nil and ownSelCount > 0)
    -- OpenSHC MakeUnitSelection.cpp serializes all 400 bytes (100 dwords) of selectedUnitsBitFlags.
    -- Snapshot all 100 dwords and zero every non-zero dword (zero writes on already-zero dwords)
    -- plus any previously dirty dword so stale bits in other dwords can never leak across orders.
    local alteAuswahl = {}
    local geaenderteDwords = {}
    for k = 0, 99 do
      local addr = BITS + k * 4
      local v = (core.readInteger(addr) or 0) & 0xFFFFFFFF
      alteAuswahl[k] = v
      if v ~= 0 then
        core.writeInteger(addr, 0)
        geaenderteDwords[k] = true
      end
    end
    for k, _ in pairs(letzteAuswahlDwords) do
      if not geaenderteDwords[k] and alteAuswahl[k] ~= 0 then
        core.writeInteger(BITS + k * 4, 0)
        geaenderteDwords[k] = true
      end
    end
    letzteAuswahlDwords = {}
    local function auswahlZurueck()
      if totalSel > 0 then
        for k, _ in pairs(geaenderteDwords) do
          core.writeInteger(BITS + k * 4, alteAuswahl[k])
        end
      else
        for k, _ in pairs(geaenderteDwords) do
          core.writeInteger(BITS + k * 4, 0)
        end
      end
    end
    if fullClear then
      for i = 1, einheitObergrenze() do
        local u = 0x0138854C + i * 1168
        if core.readSmallInteger(u + 0x96) == ich and (core.readSmallInteger(u + 178) or 0) ~= 0 then
          core.writeSmallInteger(u + 178, 0)
          core.writeSmallInteger(u + 180, 0)
        end
      end
      auswahlGeklaert[ich] = true
    else
      if prevIds ~= nil then
        for _, pnr in ipairs(prevIds) do
          local u = 0x0138854C + pnr * 1168
          if core.readSmallInteger(u + 0x96) == ich and (core.readSmallInteger(u + 178) or 0) ~= 0 then
            core.writeSmallInteger(u + 178, 0)
            core.writeSmallInteger(u + 180, 0)
          end
        end
      end
    end
    local neueDwords = {}
    local n, gewaehlt = 0, {}
    for _, nr in ipairs(a.einheiten or {}) do
      nr = tonumber(nr) or 0
      local u = 0x0138854C + nr * 1168
      if nr >= 1 and nr <= MAX_UNIT_ID and nr == math.floor(nr)
         and core.readSmallInteger(u + 0x96) == ich and (core.readSmallInteger(u + 672) or 0) == 0 then
        festhalten[nr] = nil
        local k = nr // 32
        neueDwords[k] = ((neueDwords[k] or 0) | (1 << (nr % 32))) & 0xFFFFFFFF
        geaenderteDwords[k] = true
        letzteAuswahlDwords[k] = true
        n = n + 1
        gewaehlt[n] = nr
      end
    end
    for k, val in pairs(neueDwords) do
      core.writeInteger(BITS + k * 4, val)
    end
    auswahlZuletzt[ich] = gewaehlt
    local TR = 0x01667F78 + 40
    local gruppe = nil



    if angriffReserve == nil or angriffReserve.tick ~= tick() then angriffReserve = { tick = tick(), vergeben = {} } end
    for g = 1249, 1, -1 do
      if not angriffReserve.vergeben[g] and (core.readSmallInteger(TR + g * 0x334 + 24) or 1) == 0 then gruppe = g; break end
    end
    if gruppe then angriffReserve.vergeben[gruppe] = true end
    if n == 0 or gruppe == nil then
      local reason = (n == 0) and "no_valid_units" or "no_free_tribe"
      ANGRIFF_DISPATCH.record(a, ich, "rejected", reason, { commands = 0, tick = curT }, true)
      IPC.reply(string.format("ANGRIFF abgelehnt: %d eigene Einheiten, Gruppe %s", n, tostring(gruppe)))
      auswahlZurueck()
      return true
    end
    local art, zielNr, zielUid = 31, 0, 0
    local wallTile, wallX, wallY, wallAdjusted = -1, -1, -1, false
    local expUid, expKind, hasExplicitTargetCheck = ANGRIFF_DISPATCH.readExpected(a)
    if a.ziel then
      local eNr = tonumber(a.ziel)
      if eNr == nil or eNr ~= math.floor(eNr) or eNr < 1 or eNr > MAX_UNIT_ID then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "target_gone", { art = 4, target = tonumber(a.ziel) or 0, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Ziel-Einheit %s ausserhalb 1..%d", tostring(a.ziel), MAX_UNIT_ID))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local eu = 0x0138854C + eNr * 1168
      local eZustand = core.readSmallInteger(eu + 0x8C) or 0
      local eStirbt = core.readSmallInteger(eu + 672) or 0
      local liveUid = core.readInteger(eu + 0x98) or 0
      local liveKind = core.readSmallInteger(eu + 0x8E) or 0
      if (hasExplicitTargetCheck or a._enqueuedActive) and (eZustand == 0 or eStirbt ~= 0) then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "target_gone", { art = 4, target = eNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Ziel-Einheit %d nicht mehr aktiv (Zustand %d, stirbt %d)", eNr, eZustand, eStirbt))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local idOk, idReason = ANGRIFF_DISPATCH.verifyTargetIdentity(liveUid, liveKind, expUid, expKind)
      if not idOk then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", idReason, { art = 4, target = eNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Ziel-Einheit %d Identitaet (%s: live uid %d typ %d, erwartet uid %s typ %s)",
          eNr, idReason, liveUid, liveKind, tostring(expUid), tostring(expKind)))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      art, zielNr, zielUid = 4, eNr, liveUid
    elseif a.gebaeude then
      local bNr = tonumber(a.gebaeude)
      if bNr == nil or bNr ~= math.floor(bNr) or bNr < 1 or bNr > MAX_BUILDING_ID then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "target_gone", { art = 9, target = tonumber(a.gebaeude) or 0, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Ziel-Gebaeude %s ausserhalb 1..%d", tostring(a.gebaeude), MAX_BUILDING_ID))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local b = GEBAEUDE + bNr * G_SCHRITT
      local bZustand = core.readSmallInteger(b + G_ZUSTAND) or 0
      local liveUid = core.readInteger(b + 0xEC) or 0
      local liveKind = core.readSmallInteger(b + G_TYP) or 0
      if bZustand == 3 or ((hasExplicitTargetCheck or a._enqueuedActive) and bZustand == 0) then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "target_gone", { art = 9, target = bNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Ziel-Gebaeude %d ungueltig/zerstoert (Zustand %d, uid %d)", bNr, bZustand, liveUid))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local idOk, idReason = ANGRIFF_DISPATCH.verifyTargetIdentity(liveUid, liveKind, expUid, expKind)
      if not idOk then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", idReason, { art = 9, target = bNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Ziel-Gebaeude %d Identitaet (%s: live uid %d typ %d, erwartet uid %s typ %s)",
          bNr, idReason, liveUid, liveKind, tostring(expUid), tostring(expKind)))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      art, zielNr, zielUid = 9, bNr, liveUid
    elseif a.zelt ~= nil then
      local bNr = tonumber(a.zelt)
      if bNr == nil or bNr ~= math.floor(bNr) or bNr < 1 or bNr > MAX_BUILDING_ID then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "target_gone", { art = 15, target = tonumber(a.zelt) or 0, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Zelt-Gebaeude %s ausserhalb 1..%d", tostring(a.zelt), MAX_BUILDING_ID))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local b = GEBAEUDE + bNr * G_SCHRITT
      local bZustand = core.readSmallInteger(b + G_ZUSTAND) or 0
      local bBesitzer = core.readSmallInteger(b + G_BESITZER) or -1
      local liveUid = core.readInteger(b + 0xEC) or 0
      local liveKind = core.readSmallInteger(b + G_TYP) or 0
      if bZustand == 0 or bZustand == 3 then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "target_gone", { art = 15, target = bNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Zelt-Gebaeude %d ungueltig/fremd (Zustand %d, Besitzer %d, ich %d)",
          bNr, bZustand, bBesitzer, ich))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local idOk, idReason = ANGRIFF_DISPATCH.verifyTargetIdentity(liveUid, liveKind, expUid, expKind)
      if not idOk then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", idReason, { art = 15, target = bNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Zelt-Gebaeude %d Identitaet (%s: live uid %d typ %d, erwartet uid %s typ %s)",
          bNr, idReason, liveUid, liveKind, tostring(expUid), tostring(expKind)))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      if bBesitzer ~= ich then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "wrong_owner", { art = 15, target = bNr, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Zelt-Gebaeude %d ungueltig/fremd (Zustand %d, Besitzer %d, ich %d)",
          bNr, bZustand, bBesitzer, ich))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      art, zielNr, zielUid = 15, bNr, liveUid
    elseif a.besetzen ~= nil then
      local eNr, liveUid, failReason, failDetail = ANGRIFF_DISPATCH.resolveOwnUnit(a.besetzen, ich, expUid, expKind)
      if eNr == nil then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", failReason, { art = 16, target = tonumber(a.besetzen) or 0, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply("ANGRIFF abgelehnt: Besetzen-" .. tostring(failDetail))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      art, zielNr, zielUid = 16, eNr, liveUid
    elseif a.bemannen ~= nil then
      local eNr, liveUid, failReason, failDetail = ANGRIFF_DISPATCH.resolveOwnUnit(a.bemannen, ich, expUid, expKind)
      if eNr == nil then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", failReason, { art = 16, target = tonumber(a.bemannen) or 0, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply("ANGRIFF abgelehnt: Bemannen-" .. tostring(failDetail))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      art, zielNr, zielUid = 16, eNr, liveUid
    elseif a.verlassen ~= nil then
      local eNr, liveUid, failReason, failDetail = ANGRIFF_DISPATCH.resolveOwnUnit(a.verlassen, ich, expUid, expKind)
      if eNr == nil then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", failReason, { art = 17, target = tonumber(a.verlassen) or 0, uid = liveUid, commands = 0, tick = curT }, true)
        IPC.reply("ANGRIFF abgelehnt: Verlassen-" .. tostring(failDetail))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      art, zielNr, zielUid = 17, eNr, liveUid
    elseif type(a.graben) == "table" then



      art, zielNr, zielUid = 6, tonumber(a.graben[1]) or 0, tonumber(a.graben[2]) or 0
    elseif type(a.zuschuetten) == "table" then
      art, zielNr, zielUid = 7, tonumber(a.zuschuetten[1]) or 0, tonumber(a.zuschuetten[2]) or 0
    elseif a.boden ~= nil then
      art, zielNr, zielUid = 5, tonumber(a.boden[1]) or 0, tonumber(a.boden[2]) or 0
    elseif a.mauerfeld ~= nil then
      local mx, my = tonumber(a.mauerfeld[1]), tonumber(a.mauerfeld[2])
      if mx == nil or my == nil or mx ~= math.floor(mx) or my ~= math.floor(my) or my < 0 or my >= 400 then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "missing_wall", { art = 23, commands = 0, tick = curT }, true)
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      local x0, start = core.readInteger(0x023372F8 + my * 12) or 0, core.readInteger(0x023372F8 + my * 12 + 4) or 0
      local ende = my < 399 and (core.readInteger(0x023372F8 + (my + 1) * 12 + 4) or KACHELGRENZE) or KACHELGRENZE
      local k = start + mx - x0
      if mx < x0 or k >= ende or k < 0 or k >= KACHELGRENZE then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", "missing_wall", { art = 23, x = mx, y = my, commands = 0, tick = curT }, true)
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      wallTile, wallX, wallY = k, mx, my
      art, zielNr, zielUid = 23, k, 0
    elseif type(a.mauer) == "table" then
      local m = a.mauer
      local rawTile = m.tile
      local rawX = (m.x ~= nil) and m.x or m[1]
      local rawY = (m.y ~= nil) and m.y or m[2]
      local rawOwner = m.owner
      if rawOwner == nil then rawOwner = m.besitzer end
      if rawOwner == nil then rawOwner = m[3] end
      local rawRadius = m.radius
      if rawRadius == nil then rawRadius = m.r end
      if rawRadius == nil then rawRadius = m[4] end
      local hasExplicitRadius = (rawRadius ~= nil) and ((tonumber(rawRadius) or 0) > 0)
      local exactMode
      if m.exact ~= nil then
        exactMode = (m.exact == true)
      elseif a.exact ~= nil then
        exactMode = (a.exact == true)
      elseif rawTile ~= nil then
        exactMode = true
      else
        exactMode = not hasExplicitRadius
      end
      local r = exactMode and 0 or math.max(0, math.floor(tonumber(rawRadius) or 0))
      local ownerNum = tonumber(rawOwner)
      local besitzer0 = (ownerNum ~= nil and ownerNum == math.floor(ownerNum) and ownerNum >= 1 and ownerNum <= 8)
        and (ownerNum - 1) or -1
      local u0 = 0x0138854C + gewaehlt[1] * 1168
      local ux, uy = (core.readSmallInteger(u0 + 0xB6) or 0) // 8, (core.readSmallInteger(u0 + 0xB8) or 0) // 8
      local function feldM(x, y)
        if y == nil or x == nil or y < 0 or y >= 400 then return nil end
        local x0, start = core.readInteger(0x023372F8 + y * 12) or 0, core.readInteger(0x023372F8 + y * 12 + 4) or 0
        local ende = y < 399 and (core.readInteger(0x023372F8 + (y + 1) * 12 + 4) or KACHELGRENZE) or KACHELGRENZE
        local k = start + x - x0
        if x < x0 or k >= ende or k < 0 or k >= KACHELGRENZE then return nil end
        return k
      end
      local function gebiet(x, y)
        local k = feldM(x, y)
        return k and (core.readSmallInteger(0x01DF70D8 + k * 2) or 0) or 0
      end
      local lx, ly, reqK = nil, nil, nil
      if rawTile ~= nil then
        local tk = tonumber(rawTile)
        local tx, ty = nil, nil
        if tk ~= nil then
          tx, ty = ANGRIFF_DISPATCH.tileToXY(tk)
        end
        if tx == nil then
          ANGRIFF_DISPATCH.record(a, ich, "rejected", "missing_wall", {
            art = 23, tile = tonumber(rawTile) or -1, x = tonumber(rawX) or -1, y = tonumber(rawY) or -1,
            commands = 0, tick = curT,
          }, true)
          IPC.reply(string.format("ANGRIFF abgelehnt: Mauerkachel %s ungueltig (missing_wall)", tostring(rawTile)))
          angriffReserve.vergeben[gruppe] = nil
          auswahlZurueck()
          return true
        end
        if rawX ~= nil and rawY ~= nil then
          local rx, ry = tonumber(rawX), tonumber(rawY)
          if rx ~= tx or ry ~= ty then
            ANGRIFF_DISPATCH.record(a, ich, "rejected", "missing_wall", {
              art = 23, tile = tk, x = tx, y = ty, commands = 0, tick = curT,
            }, true)
            IPC.reply(string.format("ANGRIFF abgelehnt: Mauerkachel %d (%d,%d) passt nicht zu (%s,%s)",
              tk, tx, ty, tostring(rawX), tostring(rawY)))
            angriffReserve.vergeben[gruppe] = nil
            auswahlZurueck()
            return true
          end
        end
        lx, ly, reqK = tx, ty, tk
      else
        lx, ly = tonumber(rawX), tonumber(rawY)
        if lx == nil or ly == nil or lx ~= math.floor(lx) or ly ~= math.floor(ly) then
          ANGRIFF_DISPATCH.record(a, ich, "rejected", "missing_wall", { art = 23, commands = 0, tick = curT }, true)
          IPC.reply(string.format("ANGRIFF abgelehnt: ungueltige Mauerkoordinaten (%s,%s)", tostring(rawX), tostring(rawY)))
          angriffReserve.vergeben[gruppe] = nil
          auswahlZurueck()
          return true
        end
        reqK = feldM(lx, ly)
      end
      local allRangedArtillery = (#gewaehlt > 0)
      for _, nr in ipairs(gewaehlt) do
        local ut = core.readSmallInteger(0x0138854C + nr * 1168 + 0x8E) or 0
        if not ANGRIFF_DISPATCH.rangedWallSiege[ut] then
          allRangedArtillery = false
          break
        end
      end
      local meinGebiet, raus = 0, 0
      if not allRangedArtillery then
        local zaehl, meinZahl = {}, 0
        for _, nr in ipairs(gewaehlt) do
          local ue = 0x0138854C + nr * 1168
          local ex, ey = (core.readSmallInteger(ue + 0xB6) or 0) // 8, (core.readSmallInteger(ue + 0xB8) or 0) // 8
          local g = gebiet(ex, ey)
          if g == 0 then
            for dy = -1, 1 do
              for dx = -1, 1 do
                if g == 0 then g = gebiet(ex + dx, ey + dy) end
              end
            end
          end
          if g ~= 0 then
            zaehl[g] = (zaehl[g] or 0) + 1
            if zaehl[g] > meinZahl then meinGebiet, meinZahl = g, zaehl[g] end
          end
        end
        for i = #gewaehlt, 1, -1 do
          local nr = gewaehlt[i]
          local ue = 0x0138854C + nr * 1168
          if gebiet((core.readSmallInteger(ue + 0xB6) or 0) // 8, (core.readSmallInteger(ue + 0xB8) or 0) // 8) ~= meinGebiet then
            local wAddr = BITS + (nr // 32) * 4
            core.writeInteger(wAddr, ((core.readInteger(wAddr) or 0) & ~(1 << (nr % 32))) & 0xFFFFFFFF)
            table.remove(gewaehlt, i)
            raus = raus + 1
          end
        end
        n = #gewaehlt
        if n == 0 or meinGebiet == 0 then
          ANGRIFF_DISPATCH.record(a, ich, "rejected", "unreachable_wall", {
            art = 23, tile = reqK or -1, x = lx, y = ly, commands = 0, tick = curT,
          }, true)
          IPC.reply(string.format("ANGRIFF abgelehnt: keine der Einheiten steht im Gebiet %d (Mauerbefehl)", meinGebiet))
          angriffReserve.vergeben[gruppe] = nil
          auswahlZurueck()
          return true
        end
      end
      local function pruefeMauerKachel(k, x, y)
        if k == nil or k < 0 or k >= KACHELGRENZE then
          return false, "missing_wall"
        end
        local lg = core.readInteger(0x01BF8368 + k * 4) or 0
        if (lg & ANGRIFF_DISPATCH.wallAttackBit) == 0 then
          if (lg & ANGRIFF_DISPATCH.wallDecorBits) ~= 0 then
            return false, "unsupported_wall_mask"
          end
          return false, "missing_wall"
        end
        local h = core.readByte(0x01D32C38 + k) or 0
        local gh = core.readByte(0x01D46648 + k) or 0
        if h <= gh then
          return false, "missing_wall"
        end
        local rawOw = core.readByte(0x01D5A058 + k)
        local tileOwner0 = (rawOw ~= nil and rawOw ~= 255) and (rawOw & 7) or -1
        if tileOwner0 < 0 then
          return false, "wrong_owner_wall"
        end
        if besitzer0 >= 0 and tileOwner0 ~= besitzer0 then
          return false, "wrong_owner_wall"
        end
        local tileOwnerSeat = tileOwner0 + 1
        if tileOwnerSeat == ich or istVerbuendeter(ich, tileOwnerSeat) then
          return false, "wrong_owner_wall"
        end
        if not allRangedArtillery then
          local frei = false
          for dy = -1, 1 do
            for dx = -1, 1 do
              if (dx ~= 0 or dy ~= 0) and meinGebiet ~= 0 and gebiet(x + dx, y + dy) == meinGebiet then
                frei = true
                break
              end
            end
            if frei then break end
          end
          if not frei then
            return false, "unreachable_wall"
          end
        end
        return true, "ok"
      end
      local beste, besteWert, zahl = nil, nil, 0
      local failReason = "missing_wall"
      if exactMode then
        local okW, rsn = pruefeMauerKachel(reqK, lx, ly)
        if okW then
          beste, zahl = { lx, ly, reqK }, 1
        else
          failReason = rsn
        end
      else
        local sawUnreachable, sawWrongOwner, sawUnsupported = false, false, false
        for y = ly - r, ly + r do
          for x = lx - r, lx + r do
            local k = feldM(x, y)
            if k ~= nil then
              local okW, rsn = pruefeMauerKachel(k, x, y)
              if okW then
                zahl = zahl + 1
                local w = math.max(math.abs(x - lx), math.abs(y - ly)) * 1000 + math.max(math.abs(x - ux), math.abs(y - uy))
                if besteWert == nil or w < besteWert then beste, besteWert = { x, y, k }, w end
              elseif rsn == "unreachable_wall" then
                zahl = zahl + 1
                sawUnreachable = true
              elseif rsn == "wrong_owner_wall" then
                sawWrongOwner = true
              elseif rsn == "unsupported_wall_mask" then
                sawUnsupported = true
              end
            end
          end
        end
        if beste == nil then
          if sawUnreachable then failReason = "unreachable_wall"
          elseif sawWrongOwner then failReason = "wrong_owner_wall"
          elseif sawUnsupported then failReason = "unsupported_wall_mask"
          else failReason = "missing_wall" end
        end
      end
      if beste == nil then
        ANGRIFF_DISPATCH.record(a, ich, "rejected", failReason, {
          art = 23, tile = reqK or -1, x = lx, y = ly, adjusted = false, commands = 0, tick = curT,
        }, true)
        IPC.reply(string.format("ANGRIFF abgelehnt: Mauer (%s) Spieler %d Radius %d um (%d,%d) - %d Mauerkacheln, Gebiet %d",
          failReason, besitzer0 + 1, r, lx, ly, zahl, meinGebiet))
        angriffReserve.vergeben[gruppe] = nil
        auswahlZurueck()
        return true
      end
      wallTile, wallX, wallY = beste[3], beste[1], beste[2]
      wallAdjusted = (beste[1] ~= lx or beste[2] ~= ly)
      IPC.reply(string.format("MAUER Tick %d: Kachel (%d,%d) Feld %d Hoehe %d gewaehlt - %d Mauerkacheln von Spieler %d bis %d Felder um (%d,%d); Gebiet %d, %d Einheiten, %d ausserhalb abgewaehlt",
        curT, beste[1], beste[2], beste[3], core.readByte(0x01D32C38 + beste[3]) or -1, zahl, besitzer0 + 1, r, lx, ly, meinGebiet, n, raus))
      art, zielNr, zielUid = 23, beste[3], 0
    end
    local ok1 = befehlAbsetzen(16, { gruppe })
    auswahlZurueck()
    local ok2
    if type(a.lauf) == "table" then
      art, zielNr, zielUid = 17, tonumber(a.lauf[1]) or 0, tonumber(a.lauf[2]) or 0
      ok2 = befehlAbsetzen(17, { gruppe, zielNr, zielUid, 0, 0 })
    else
      ok2 = befehlAbsetzen(36, { gruppe, art, zielNr, zielUid, 0 })
    end
    local emitted = (ok1 and 1 or 0) + (ok2 and 1 or 0)
    local gewuenschteHaltung = nil
    if a.haltung ~= nil then
      local st = type(a.haltung) == "number" and a.haltung or STANCE_NAMES[tostring(a.haltung):lower()]
      if st == 0 or st == 1 or st == 2 then gewuenschteHaltung = st end
    elseif art == 9 then
      for _, gnr in ipairs(gewaehlt) do
        local gt = core.readSmallInteger(0x0138854C + gnr * 1168 + 0x8E) or 0
        if gt == 39 or gt == 40 or gt == 77 then
          gewuenschteHaltung = 2
          break
        end
      end
    end
    if gewuenschteHaltung ~= nil then
      if befehlAbsetzen(70, { gruppe, gewuenschteHaltung }) then
        emitted = emitted + 1
      end
    end
    local dStatus = (ok1 and ok2) and "dispatched" or "rejected"
    local dReason = (ok1 and ok2) and "ok" or "command_failed"
    ANGRIFF_DISPATCH.record(a, ich, dStatus, dReason, {
      art = art, target = zielNr, uid = zielUid,
      tile = wallTile, x = wallX, y = wallY, adjusted = wallAdjusted,
      tribe = gruppe, commands = emitted, tick = curT,
    }, true)
    angriffWarten = { gruppe = gruppe, einheiten = gewaehlt, tick = curT, _als = ich }
    IPC.reply(string.format("ANGRIFF Tick %d: %d Einheiten, Gruppe %d, Art %d, Ziel %d (uid %d) - Auswahl=%s Befehl=%s%s",
      curT, n, gruppe, art, zielNr, zielUid, tostring(ok1), tostring(ok2),
      gewuenschteHaltung ~= nil and (" Haltung=" .. tostring(gewuenschteHaltung)) or ""))
    return true
  end

  if cmd.dispatchStatus ~= nil then
    local q = cmd.dispatchStatus
    local ich = tonumber(cmd.player) or core.readInteger(SLOT_ICH) or 1
    local refs = {}
    if type(q) == "table" then
      if type(q.refs) == "table" then
        for _, r in ipairs(q.refs) do refs[#refs + 1] = ANGRIFF_DISPATCH.sanitizeRef(r) end
      elseif q.ref ~= nil then
        refs[1] = ANGRIFF_DISPATCH.sanitizeRef(q.ref)
      end
    else
      refs[1] = ANGRIFF_DISPATCH.sanitizeRef(q)
    end
    local nowT = tick()
    for _, ref in ipairs(refs) do
      local rec = ANGRIFF_DISPATCH.byRef[ref]
      if rec ~= nil and (rec.player == nil or rec.player == ich) then
        IPC.reply(ANGRIFF_DISPATCH.format(rec))
      else
        IPC.reply(ANGRIFF_DISPATCH.format({
          ref = ref, status = "unknown", reason = "not_found",
          art = 0, target = 0, uid = 0, tile = -1, x = -1, y = -1,
          adjusted = false, tribe = 0, commands = 0, tick = nowT,
        }))
      end
    end
    return true
  end

  if cmd.baue ~= nil and type(cmd.baue) == "table" then
    local b = cmd.baue
    local drehung = baueDrehung(b.mapper, b.richtung)
    if tonumber(b.mapper) == 105 then
      local ich = core.readInteger(SLOT_ICH) or -1
      local bx, by = tonumber(b.x) or -1, tonumber(b.y) or -1
      local hatTor = false
      if ich >= 1 and ich <= 8 and bx >= 1 and by >= 1 and bx <= 394 and by <= 394 then
        for dy = -1, 5 do
          local ry = by + dy
          if ry >= 0 and ry < 400 then
            local rowBase = core.readInteger(0x02337300 + ry * 12) or -1
            if rowBase >= 0 then
              for dx = -1, 5 do
                local rx = bx + dx
                if rx >= 0 and rx < 400 then
                  local ti = rowBase + rx
                  if ti >= 0 and ti < KACHELGRENZE then
                    local bId = core.readSmallInteger(0x01C95BB8 + ti * 2) or 0
                    if bId >= 1 and bId <= MAX_BUILDING_ID then
                      local gb = GEBAEUDE + bId * G_SCHRITT
                      local gz = core.readSmallInteger(gb + G_ZUSTAND) or 0
                      local gt = core.readSmallInteger(gb + G_TYP) or 0
                      local go = core.readSmallInteger(gb + G_BESITZER) or -1
                      if gz == BLS_NORMAL and go == ich and (gt == 45 or gt == 46 or gt == 47 or gt == 48) then
                        hatTor = true
                        break
                      end
                    end
                  end
                end
              end
            end
          end
          if hatTor then break end
        end
      end
      if not hatTor then
        IPC.reply(string.format("BAUE Tick %d: Mapper 105 bei (%s,%s), Groesse %s, Drehung %s - abgesetzt=false - Zugbruecke ohne eigenes Torhaus",
          tick(), tostring(b.x), tostring(b.y), tostring(b.groesse), tostring(drehung)))
        return true
      end
    end
    local ok, err = befehlAbsetzen(28, { b.x, b.y, b.mapper, b.groesse, drehung, b.trupp or 0 })
    IPC.reply(string.format("BAUE Tick %d: Mapper %s bei (%s,%s), Groesse %s, Drehung %s - abgesetzt=%s%s",
      tick(), tostring(b.mapper), tostring(b.x), tostring(b.y), tostring(b.groesse), tostring(drehung),
      tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end




  if cmd.spielbefehl ~= nil and type(cmd.spielbefehl) == "table" then
    local s = cmd.spielbefehl
    local ok, err = befehlAbsetzen(tonumber(s.nr), s.werte or {})
    IPC.reply(string.format("SPIELBEFEHL Tick %d: Nr %s Werte [%s] - abgesetzt=%s%s", tick(), tostring(s.nr),
      table.concat(s.werte or {}, ","), tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.werbe ~= nil and type(cmd.werbe) == "table" then
    local w = cmd.werbe
    local ok, err = befehlAbsetzen(31, { w.typ, w.gebaeude })
    IPC.reply(string.format("WERBE Tick %d: Typ %s in Gebaeude %s - abgesetzt=%s%s", tick(), tostring(w.typ),
      tostring(w.gebaeude), tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.startGold ~= nil then
    local sg = cmd.startGold
    local modeIdx, balIdx, hum, comp = 0, 2, nil, nil
    if type(sg) == "number" then
      hum, comp = sg, sg
    elseif type(sg) == "table" then
      if sg.mode ~= nil then
        modeIdx = type(sg.mode) == "number" and sg.mode or START_GOLD_MODES[tostring(sg.mode)]
      end
      if sg.balance ~= nil then
        balIdx = type(sg.balance) == "number" and sg.balance or START_GOLD_BALANCES[tostring(sg.balance)]
      end
      if sg.gold ~= nil then
        hum, comp = tonumber(sg.gold), tonumber(sg.gold)
      end
      if sg.human ~= nil then hum = tonumber(sg.human) end
      if sg.computer ~= nil then comp = tonumber(sg.computer) end
    else
      IPC.warn("STARTGOLD: Zahl oder Tabelle erwartet.")
      return false
    end
    if modeIdx == nil or modeIdx ~= math.floor(modeIdx) or modeIdx < 0 or modeIdx > 2
       or balIdx == nil or balIdx ~= math.floor(balIdx) or balIdx < 0 or balIdx > 4 then
      IPC.warn("STARTGOLD: ungueltiger ganzzahliger Modus (0..2) oder Ausgleich (0..4).")
      return false
    end
    local function validGold(v)
      return type(v) == "number" and v == math.floor(v) and v >= 0 and v <= 1000000
    end
    if (hum ~= nil and not validGold(hum)) or (comp ~= nil and not validGold(comp)) then
      IPC.warn("STARTGOLD: Goldwert ausserhalb 0..1000000.")
      return false
    end
    if type(sg) == "table" and (sg.fair == true or sg.league == true) then
      local lobbyMode = core.readInteger(0x01A245A4) or 0
      if lobbyMode < 1 or lobbyMode > 3 or modeIdx ~= (lobbyMode - 1) then
        IPC.warn(string.format("STARTGOLD abgelehnt: fair/league mode=%d passt nicht zur Lobby-Spielart %d.",
          modeIdx, lobbyMode))
        return false
      end
      if balIdx ~= 2 or hum == nil or comp == nil or hum ~= comp then
        IPC.warn("STARTGOLD abgelehnt: fair/league verlangt noAdvantage und gleiches human/computer Gold.")
        return false
      end
    end
    local base = resolveStartGoldBase()
    local row = base + (modeIdx * 5 + balIdx) * 8
    local oldH = core.readInteger(row) or 0
    local oldC = core.readInteger(row + 4) or 0
    if hum ~= nil then core.writeInteger(row, hum) end
    if comp ~= nil then core.writeInteger(row + 4, comp) end
    local newH = core.readInteger(row) or 0
    local newC = core.readInteger(row + 4) or 0
    IPC.reply(string.format("STARTGOLD mode=%d balance=%d: human %d->%d, computer %d->%d (0x%08X)",
      modeIdx, balIdx, oldH, newH, oldC, newC, row))
    return true
  end

  if cmd.snap ~= nil and type(cmd.snap) == "table" then
    local ids = type(cmd.snap.ids) == "table" and cmd.snap.ids or cmd.snap
    local ich = tonumber(cmd.player) or core.readInteger(SLOT_ICH) or 1
    local readInt, readWord = core.readInteger, core.readSmallInteger
    local sfmt, mabs = string.format, math.abs
    local myTeam = (ich >= 1 and ich <= 8) and (readInt(0x0117D548 + ich * 4) or 0) or 0
    local ownSoldiersLoaded = false
    local ownSoldiersX, ownSoldiersY, ownSoldierCount = {}, {}, 0
    local function loadOwnSoldiers()
      if ownSoldiersLoaded then return end
      ownSoldiersLoaded = true
      local maxU = einheitObergrenze(readInt(0x01387F38) or 0)
      for i = 1, maxU do
        local su = 0x0138854C + i * 1168
        if (readWord(su + 0x8C) or 0) ~= 0
           and (readWord(su + 672) or 0) == 0
           and (readWord(su + 0x96) or 0) == ich
           and SNAP_SOLDIER_TYPES[readWord(su + 0x8E) or 0] then
          ownSoldierCount = ownSoldierCount + 1
          ownSoldiersX[ownSoldierCount] = readWord(su + 0xC4) or 0
          ownSoldiersY[ownSoldierCount] = readWord(su + 0xC6) or 0
        end
      end
    end
    local maxSnapU = einheitObergrenze(readInt(0x01387F38) or 0)
    local parts = {}
    for _, rawId in ipairs(ids) do
      local nr = tonumber(rawId) or 0
      if nr >= 1 and nr <= maxSnapU and nr == math.floor(nr) then
        local u = 0x0138854C + nr * 1168
        local who = readWord(u + 0x8C) or 0
        if who ~= 0 then
          local owner = readWord(u + 0x96) or 0
          local utype = readWord(u + 0x8E) or 0
          local ux = readWord(u + 0xC4) or 0
          local uy = readWord(u + 0xC6) or 0
          local visible = true
          if owner ~= ich and (utype == 73 or utype == SNAP_TUNNELER_TYPE) then
            local hisTeam = (owner >= 1 and owner <= 8) and (readInt(0x0117D548 + owner * 4) or 0) or 0
            local allied = myTeam > 0 and hisTeam == myTeam
            if not allied then
              if utype == 73 then
                -- OpenSHC updateUnits.cpp:367 tracks +0x438 to ANY enemy (FFA leak).
                -- Match ai/brain/situation.py:shows() 1:1: visible only within 20 tiles
                -- (Chebyshev) of requesting seat `ich`'s own living soldiers (MELEE+RANGED+LORD).
                loadOwnSoldiers()
                visible = false
                for si = 1, ownSoldierCount do
                  local dx = mabs(ux - ownSoldiersX[si])
                  local dy = mabs(uy - ownSoldiersY[si])
                  if dx <= ASSASSIN_SEEN_TILES and dy <= ASSASSIN_SEEN_TILES then
                    visible = true
                    break
                  end
                end
              else
                -- OpenSHC UnitType.hpp: UT_TUNNELER = 5; UpdateTunneler.cpp / seat_view.py:
                -- underground states {3, 4, 9} are hidden from non-allied opponents.
                local ustate = readWord(u + 704) or 0
                if SNAP_TUNNELER_UNDERGROUND_STATES[ustate] then
                  visible = false
                end
              end
            end
          end
          if visible then
            local dying = readWord(u + 672) or 0
            local state = readWord(u + 704) or 0
            local walks = readWord(u + 246) or 0
            local hp = readInt(u + 968) or 0
            local gx, gy, sentAt, tribe, strikesAt, whoVal = -1, -1, -1, -1, -1, -1
            if owner == ich then
              gx = readWord(u + 0xC8) or 0
              gy = readWord(u + 0xCA) or 0
              sentAt = readWord(u + 924) or 0
              tribe = readWord(u + 728) or 0
              strikesAt = readWord(u + 830) or 0
              whoVal = who
            end
            parts[#parts + 1] = sfmt("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
              nr, owner, utype, dying, state, ux, uy, gx, gy, walks, sentAt, tribe, hp, strikesAt, whoVal)
          end
        end
      end
    end
    IPC.reply("SNAP " .. table.concat(parts, ";"))
    return true
  end

  if cmd.stance ~= nil and type(cmd.stance) == "table" then
    local s = cmd.stance
    local rawSt
    if s.stance ~= nil then rawSt = s.stance
    elseif s.haltung ~= nil then rawSt = s.haltung end
    local st = type(rawSt) == "number" and rawSt or STANCE_NAMES[tostring(rawSt or ""):lower()]
    if st == nil or st ~= math.floor(st) or st < 0 or st > 2 then
      IPC.warn("STANCE: Haltung 0..2 erwartet.")
      return false
    end
    local ich = core.readInteger(SLOT_ICH) or -1
    -- OpenSHC TribesState/setUnitStance.cpp:16 has no ownership or bounds check;
    -- validate 1..1249 bounds, active tribeState (~= 0), and Tribe.owner == ich via validOwnTribe.
    local tribes, seen = {}, {}
    if s.tribe ~= nil then
      local tid = tonumber(s.tribe)
      local okTr, trOwner, trState = validOwnTribe(ich, tid)
      if not okTr then
        IPC.warn(string.format("STANCE Tick %d abgelehnt: Trupp %s ungueltig/fremd/inaktiv (Besitzer %d, Zustand %d, ich %d)",
          tick(), tostring(s.tribe), trOwner, trState, ich))
        return false
      end
      tribes[1] = tid
      seen[tid] = true
    elseif type(s.einheiten) == "table" then
      for _, rawNr in ipairs(s.einheiten) do
        local nr = tonumber(rawNr) or 0
        if nr >= 1 and nr <= MAX_UNIT_ID and nr == math.floor(nr) then
          local u = 0x0138854C + nr * 1168
          if (core.readSmallInteger(u + 0x8C) or 0) ~= 0
             and (core.readSmallInteger(u + 672) or 0) == 0
             and core.readSmallInteger(u + 0x96) == ich then
            local tid = core.readSmallInteger(u + 728) or 0
            if not seen[tid] then
              local okTr = validOwnTribe(ich, tid)
              if okTr then
                seen[tid] = true
                tribes[#tribes + 1] = tid
              end
            end
          end
        end
      end
    end
    if #tribes == 0 then
      IPC.warn(string.format("STANCE Tick %d abgelehnt: kein gueltiger eigener aktiver Trupp (Haltung %d, ich %d)",
        tick(), st, ich))
      return false
    end
    local allOk, labels = true, {}
    for _, tid in ipairs(tribes) do
      local ok = befehlAbsetzen(70, { tid, st })
      if not ok then allOk = false end
      labels[#labels + 1] = tostring(tid)
    end
    IPC.reply(string.format("STANCE Tick %d: Haltung %d fuer %d Trupp(s) [%s] - abgesetzt=%s",
      tick(), st, #tribes, table.concat(labels, ","), tostring(allOk)))
    return true
  end

  if cmd.gate ~= nil and type(cmd.gate) == "table" then
    local g = cmd.gate
    local rawSt
    if g.zustand ~= nil then rawSt = g.zustand
    elseif g.state ~= nil then rawSt = g.state
    elseif g.open ~= nil then rawSt = g.open end
    local st
    if rawSt == true then st = 11
    elseif rawSt == false then st = 10
    elseif type(rawSt) == "number" then st = rawSt
    elseif type(rawSt) == "string" then st = GATE_NAMES[rawSt:lower()] end
    if st ~= 10 and st ~= 11 and st ~= 12 then
      IPC.warn("GATE: Zustand 10 (zu), 11 (auf) oder 12 (auto) erwartet.")
      return false
    end
    local nr = tonumber(g.nr)
    local maxValidB = gebaeudeObergrenze()
    if nr == nil or nr ~= math.floor(nr) or nr < 1 or nr > maxValidB then
      IPC.warn(string.format("GATE Nr %s abgelehnt: ausserhalb 1..%d", tostring(g.nr), maxValidB))
      return false
    end
    local b = GEBAEUDE + nr * G_SCHRITT
    local ich = core.readInteger(SLOT_ICH) or -1
    local zustand = core.readSmallInteger(b + G_ZUSTAND) or 0
    local btyp = core.readSmallInteger(b + G_TYP) or 0
    local besitzer = core.readSmallInteger(b + G_BESITZER) or -1
    if zustand == 0 or zustand == 3 or besitzer ~= ich or not GATE_BUILDING_TYPES[btyp] then
      IPC.warn(string.format("GATE Nr %d abgelehnt: Typ %d, Besitzer %d, ich %d, Zustand %d",
        nr, btyp, besitzer, ich, zustand))
      return false
    end
    local uid = tonumber(g.uid) or (core.readInteger(b + 0xEC) or 0)
    local ok, err = befehlAbsetzen(45, { nr, st, uid })
    IPC.reply(string.format("GATE Tick %d: Nr %d (uid %d) Zustand %d - abgesetzt=%s%s",
      tick(), nr, uid, st, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.drawbridge ~= nil and type(cmd.drawbridge) == "table" then
    local d = cmd.drawbridge
    local rawSt
    if d.zustand ~= nil then rawSt = d.zustand
    elseif d.state ~= nil then rawSt = d.state
    elseif d.open ~= nil then rawSt = d.open
    elseif d.lower ~= nil then rawSt = d.lower end
    local st
    if rawSt == true then st = 11
    elseif rawSt == false then st = 10
    elseif type(rawSt) == "number" then st = rawSt
    elseif type(rawSt) == "string" then st = DRAWBRIDGE_NAMES[rawSt:lower()] end
    if st ~= 10 and st ~= 11 then
      IPC.warn("DRAWBRIDGE: Zustand 10 (zu) oder 11 (auf) erwartet.")
      return false
    end
    local nr = tonumber(d.nr)
    local maxValidB = gebaeudeObergrenze()
    if nr == nil or nr ~= math.floor(nr) or nr < 1 or nr > maxValidB then
      IPC.warn(string.format("DRAWBRIDGE Nr %s abgelehnt: ausserhalb 1..%d", tostring(d.nr), maxValidB))
      return false
    end
    local b = GEBAEUDE + nr * G_SCHRITT
    local ich = core.readInteger(SLOT_ICH) or -1
    local zustand = core.readSmallInteger(b + G_ZUSTAND) or 0
    local btyp = core.readSmallInteger(b + G_TYP) or 0
    local besitzer = core.readSmallInteger(b + G_BESITZER) or -1
    if zustand == 0 or zustand == 3 or besitzer ~= ich or btyp ~= DRAWBRIDGE_BUILDING_TYPE then
      IPC.warn(string.format("DRAWBRIDGE Nr %d abgelehnt: Typ %d, Besitzer %d, ich %d, Zustand %d",
        nr, btyp, besitzer, ich, zustand))
      return false
    end
    local uid = tonumber(d.uid) or (core.readInteger(b + 0xEC) or 0)
    local ok, err = befehlAbsetzen(37, { nr, st, uid })
    IPC.reply(string.format("DRAWBRIDGE Tick %d: Nr %d (uid %d) Zustand %d - abgesetzt=%s%s",
      tick(), nr, uid, st, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.reloadSiege ~= nil and type(cmd.reloadSiege) == "table" then
    local r = cmd.reloadSiege
    local ich = core.readInteger(SLOT_ICH) or -1
    if ich < 1 or ich > 8 then
      IPC.warn("RELOADSIEGE: ungueltiger Spieler-Slot.")
      return false
    end
    local stone = ware(ich, 4) or 0
    if stone < 10 then
      IPC.reply(string.format("RELOADSIEGE Tick %d abgelehnt: Stein %d < 10", tick(), stone))
      return true
    end
    local mode, targetId = 0, nil
    if r.tribe ~= nil then
      mode = 1
      targetId = tonumber(r.tribe) or 0
      if targetId < 1 or targetId >= 1250 or targetId ~= math.floor(targetId) then
        IPC.reply(string.format("RELOADSIEGE Tick %d abgelehnt: ungueltiger Trupp %s", tick(), tostring(r.tribe)))
        return true
      end
      local tr = 0x01667F78 + 40 + targetId * 0x334
      local trOwner = core.readInteger(tr + 4) or 0
      if trOwner ~= ich then
        IPC.reply(string.format("RELOADSIEGE Tick %d abgelehnt: fremder/unbesetzter Trupp %d (Besitzer %d, ich %d)",
          tick(), targetId, trOwner, ich))
        return true
      end
    else
      targetId = tonumber(r.unit ~= nil and r.unit or r.nr) or 0
      if targetId < 1 or targetId > MAX_UNIT_ID or targetId ~= math.floor(targetId) then
        IPC.reply(string.format("RELOADSIEGE Tick %d abgelehnt: ungueltige Einheit %d", tick(), targetId))
        return true
      end
      local u = EINHEITEN + targetId * E_SCHRITT
      local uState = core.readSmallInteger(u + E_ZUSTAND) or 0
      local uDying = core.readSmallInteger(u + 672) or 0
      local uOwner = core.readSmallInteger(u + E_BESITZER) or -1
      local uType = core.readSmallInteger(u + E_TYP) or -1
      if uState == 0 or uDying ~= 0 or uOwner ~= ich or (uType ~= 39 and uType ~= 40) then
        IPC.reply(string.format("RELOADSIEGE Tick %d abgelehnt: Einheit %d (Besitzer %d, ich %d, Typ %d, Zustand %d)",
          tick(), targetId, uOwner, ich, uType, uState))
        return true
      end
    end
    local ok, err = befehlAbsetzen(86, { targetId, mode })
    IPC.reply(string.format("RELOADSIEGE Tick %d: Ziel %d Modus %d (Stein %d) - abgesetzt=%s%s",
      tick(), targetId, mode, stone, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.workshopSwitch ~= nil and type(cmd.workshopSwitch) == "table" then
    local w = cmd.workshopSwitch
    local nr = tonumber(w.nr ~= nil and w.nr or w.building) or 0
    local rawWare = w.ware ~= nil and w.ware or (w.weapon ~= nil and w.weapon or w.typ)
    local res = type(rawWare) == "number" and rawWare or TACTICAL_MAPS.weapons[tostring(rawWare or ""):lower()]
    if res == nil or res < 17 or res > 22 then
      IPC.warn("WORKSHOPSWITCH: gueltige Waffe 17..22 erwartet.")
      return false
    end
    if nr < 1 or nr > MAX_BUILDING_ID or nr ~= math.floor(nr) then
      IPC.reply(string.format("WORKSHOPSWITCH Nr %s abgelehnt: ausserhalb 1..%d", tostring(nr), MAX_BUILDING_ID))
      return true
    end
    local b = GEBAEUDE + nr * G_SCHRITT
    local ich = core.readInteger(SLOT_ICH) or -1
    local zustand = core.readSmallInteger(b + G_ZUSTAND) or 0
    local besitzer = core.readSmallInteger(b + G_BESITZER) or -1
    local bTyp = core.readSmallInteger(b + G_TYP) or 0
    if zustand == 0 or besitzer ~= ich then
      IPC.reply(string.format("WORKSHOPSWITCH Nr %d abgelehnt: Besitzer %d, ich %d, Zustand %d",
        nr, besitzer, ich, zustand))
      return true
    end
    local allowed = TACTICAL_MAPS.workshopAllowed[bTyp]
    if allowed == nil or not allowed[res] then
      IPC.reply(string.format("WORKSHOPSWITCH Nr %d abgelehnt: Gebaeudetyp %d produziert keine Ware %d",
        nr, bTyp, res))
      return true
    end
    local uid = tonumber(w.uid) or (core.readInteger(b + 0xEC) or 0)
    if uid <= 0 then
      IPC.reply(string.format("WORKSHOPSWITCH Nr %d abgelehnt: ungueltige Gebaeude-UID %d", nr, uid))
      return true
    end
    local ok, err = befehlAbsetzen(33, { nr, res, uid })
    IPC.reply(string.format("WORKSHOPSWITCH Tick %d: Gebaeude %d (Typ %d, uid %d) Ware %d - abgesetzt=%s%s",
      tick(), nr, bTyp, uid, res, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.siegeTent ~= nil and type(cmd.siegeTent) == "table" then
    local s = cmd.siegeTent
    local ich = core.readInteger(SLOT_ICH) or -1
    if ich < 1 or ich > 8 then
      IPC.warn("SIEGETENT: ungueltiger Spieler-Slot.")
      return false
    end
    local rawTyp = s.typ ~= nil and s.typ or (s.unitType ~= nil and s.unitType or s.engine)
    local utype = type(rawTyp) == "number" and rawTyp or TACTICAL_MAPS.siegeUnits[tostring(rawTyp or ""):lower()]
    if utype ~= 41 and utype ~= 61 then
      IPC.warn(string.format("SIEGETENT abgelehnt: nur Turm-Balliste (61) oder Mange (41) erlaubt, nicht %s.",
        tostring(rawTyp)))
      return false
    end
    local tx, ty = tonumber(s.x), tonumber(s.y)
    local towerNr = tonumber(s.tower)
    if s.tower ~= nil then
      if towerNr == nil or towerNr < 1 or towerNr > MAX_BUILDING_ID or towerNr ~= math.floor(towerNr) then
        IPC.reply(string.format("SIEGETENT Turm %s abgelehnt: ausserhalb 1..%d", tostring(s.tower), MAX_BUILDING_ID))
        return true
      end
      local tb = GEBAEUDE + towerNr * G_SCHRITT
      local tz = core.readSmallInteger(tb + G_ZUSTAND) or 0
      local tTyp = core.readSmallInteger(tb + G_TYP) or 0
      local to = core.readSmallInteger(tb + G_BESITZER) or -1
      local eng = core.readByte(tb + 0x2A9) or 0
      if tz ~= BLS_NORMAL or to ~= ich or (tTyp ~= 76 and tTyp ~= 77 and tTyp ~= 78) or eng ~= 0 then
        IPC.reply(string.format("SIEGETENT Turm %d abgelehnt: Typ %d, Besitzer %d, ich %d, Zustand %d, Geraet %d",
          towerNr, tTyp, to, ich, tz, eng))
        return true
      end
      if tx == nil and s.microX == nil and ty == nil and s.microY == nil then
        local bx = core.readSmallInteger(tb + 0x102)
        local by = core.readSmallInteger(tb + 0x104)
        tx, ty = bx, by
        if bx ~= nil and by ~= nil then
          local side = core.readInteger(tb + 0x10C) or 0
          local off
          if side >= 2 and side <= 16 then
            off = side // 2
          else
            off = TOWER_DEFAULT_CENTER_OFFSET[tTyp] or 0
          end
          if off > 0 and aufKarte(bx + off, by + off) then
            local rBase = core.readInteger(0x023372F8 + (by + off) * 12 + 8) or 0
            local cIdx = rBase + (bx + off)
            if cIdx >= 0 and cIdx < KACHELGRENZE
               and (core.readSmallInteger(0x01C95BB8 + cIdx * 2) or 0) == towerNr then
              tx, ty = bx + off, by + off
            end
          end
        end
      else
        if tx == nil and s.microX == nil then tx = core.readSmallInteger(tb + 0x102) end
        if ty == nil and s.microY == nil then ty = core.readSmallInteger(tb + 0x104) end
      end
    end
    local mx = (s.microX ~= nil) and tonumber(s.microX) or ((tx ~= nil and tx == math.floor(tx)) and (tx * 8) or nil)
    local my = (s.microY ~= nil) and tonumber(s.microY) or ((ty ~= nil and ty == math.floor(ty)) and (ty * 8) or nil)
    local rawH
    if s.height ~= nil then rawH = tonumber(s.height)
    elseif s.hoehe ~= nil then rawH = tonumber(s.hoehe)
    elseif s.z ~= nil then rawH = tonumber(s.z) end
    local h = rawH
    if h == nil and type(mx) == "number" and type(my) == "number"
       and mx == math.floor(mx) and my == math.floor(my)
       and mx >= 0 and my >= 0 and (mx % 8) == 0 and (my % 8) == 0 then
      local cTx, cTy = mx // 8, my // 8
      if aufKarte(cTx, cTy) then
        local rowBase = core.readInteger(0x023372F8 + cTy * 12 + 8) or 0
        local tIdx = rowBase + cTx
        if tIdx >= 0 and tIdx < KACHELGRENZE then
          local cBid = core.readSmallInteger(0x01C95BB8 + tIdx * 2) or 0
          if cBid >= 1 and cBid <= MAX_BUILDING_ID then
            h = beobachteteTurmHoehe(tIdx, GEBAEUDE + cBid * G_SCHRITT)
          end
        end
      end
    end
    local info, verr = pruefeTurmGeraet(mx, my, h, utype, ich, towerNr)
    if info == nil then
      IPC.reply(string.format("SIEGETENT abgelehnt: %s", tostring(verr)))
      return true
    end
    local ok, err = befehlAbsetzen(42, { mx, my, info.height, utype })
    IPC.reply(string.format("SIEGETENT Tick %d: Typ %d auf Turm %d bei (%d,%d) Mikro (%d,%d) Hoehe %d - abgesetzt=%s%s",
      tick(), utype, info.bId, info.tx, info.ty, mx, my, info.height, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.rallyExtend ~= nil and type(cmd.rallyExtend) == "table" then
    local r = cmd.rallyExtend
    local ich = core.readInteger(SLOT_ICH) or -1
    if ich < 1 or ich > 8 then
      IPC.warn("RALLYEXTEND: ungueltiger Spieler-Slot.")
      return false
    end
    local pts = {}
    if cmd.ausSchlange and type(r.pts) == "table" then
      pts = r.pts
    elseif type(r.waypoints) == "table" then
      local startStep = tonumber(r.start_step ~= nil and r.start_step or r.step) or 1
      for idx, pt in ipairs(r.waypoints) do
        local step = startStep + idx - 1
        local px, py = tonumber(pt[1]), tonumber(pt[2])
        if px ~= nil and py ~= nil and aufKarte(px, py) and step >= 0 and step < 10 then
          pts[#pts + 1] = { px, py, step }
        end
      end
    elseif r.x ~= nil and r.y ~= nil then
      local px, py = tonumber(r.x), tonumber(r.y)
      local step = tonumber(r.step) or 1
      if px ~= nil and py ~= nil and aufKarte(px, py) and step >= 0 and step < 10 then
        pts[1] = { px, py, step }
      end
    end
    if not cmd.ausSchlange and r.tribe == nil and type(r.einheiten) == "table" and #pts > 0 then
      local eList, eSet = {}, {}
      for _, rawNr in ipairs(r.einheiten) do
        local nr = tonumber(rawNr) or 0
        if nr >= 1 and nr <= MAX_UNIT_ID and nr == math.floor(nr) and not eSet[nr] then
          local u = EINHEITEN + nr * E_SCHRITT
          if (core.readSmallInteger(u + E_ZUSTAND) or 0) ~= 0
             and (core.readSmallInteger(u + 672) or 0) == 0
             and core.readSmallInteger(u + E_BESITZER) == ich then
            eSet[nr] = true
            eList[#eList + 1] = nr
          end
        end
      end
      if #eList > 0 then
        local t = tick()
        if schlangeTakt ~= nil and t < schlangeTakt then
          angriffSchlange = {}
          angriffWarten = nil
        end
        local hasPendingMove = false
        if angriffWarten ~= nil and (angriffWarten._als == nil or angriffWarten._als == ich) then
          for _, nr in ipairs(angriffWarten.einheiten or {}) do
            if eSet[tonumber(nr) or 0] then hasPendingMove = true; break end
          end
        end
        if not hasPendingMove then
          for _, item in ipairs(angriffSchlange) do
            if not item._rallyExtend and item._als == ich and type(item.einheiten) == "table" then
              for _, nr in ipairs(item.einheiten) do
                if eSet[tonumber(nr) or 0] then hasPendingMove = true; break end
              end
              if hasPendingMove then break end
            end
          end
        end
        if hasPendingMove then
          schlangeTakt = t
          local tail = angriffSchlange[#angriffSchlange]
          local merged = false
          if tail ~= nil and tail._rallyExtend and tail._als == ich and #tail.einheiten == #eList then
            local sameUnits = true
            for i = 1, #eList do
              if tail.einheiten[i] ~= eList[i] then sameUnits = false; break end
            end
            if sameUnits then
              for _, pt in ipairs(pts) do tail.pts[#tail.pts + 1] = pt end
              merged = true
            end
          end
          if not merged then
            table.insert(angriffSchlange, {
              _als = ich,
              _rallyExtend = true,
              einheiten = eList,
              pts = pts,
            })
          end
          IPC.reply(string.format("RALLYEXTEND eingereiht Tick %d: %d Wegpunkt(e) fuer %d Einheiten - abgesetzt=true",
            t, #pts, #eList))
          return true
        end
      end
    end
    local tribes, seen = {}, {}
    if r.tribe ~= nil then
      local tid = tonumber(r.tribe)
      if validOwnTribe(ich, tid) then
        tribes[1] = tid
        seen[tid] = true
      end
    elseif type(r.einheiten) == "table" then
      for _, rawNr in ipairs(r.einheiten) do
        local nr = tonumber(rawNr) or 0
        if nr >= 1 and nr <= MAX_UNIT_ID and nr == math.floor(nr) then
          local u = EINHEITEN + nr * E_SCHRITT
          if (core.readSmallInteger(u + E_ZUSTAND) or 0) ~= 0
             and (core.readSmallInteger(u + 672) or 0) == 0
             and core.readSmallInteger(u + E_BESITZER) == ich then
            local tid = core.readSmallInteger(u + 728) or 0
            if not seen[tid] and validOwnTribe(ich, tid) then
              seen[tid] = true
              tribes[#tribes + 1] = tid
            end
          end
        end
      end
    end
    if #tribes == 0 or #pts == 0 then
      IPC.reply(string.format("RALLYEXTEND Tick %d abgelehnt: %d Trupp(s), %d gueltige Wegpunkte",
        tick(), #tribes, #pts))
      return true
    end
    local allOk = true
    for _, tid in ipairs(tribes) do
      for _, pt in ipairs(pts) do
        local ok = befehlAbsetzen(71, { tid, pt[1], pt[2], pt[3] })
        if not ok then allOk = false end
      end
    end
    IPC.reply(string.format("RALLYEXTEND Tick %d: %d Wegpunkt(e) fuer %d Trupp(s) - abgesetzt=%s",
      tick(), #pts, #tribes, tostring(allOk)))
    return true
  end

  if cmd.sendGoods ~= nil and type(cmd.sendGoods) == "table" then
    local g = cmd.sendGoods
    local ich = core.readInteger(SLOT_ICH) or -1
    local target = tonumber(g.to ~= nil and g.to or (g.an ~= nil and g.an or g.empfaenger)) or 0
    local allied, myTeam, targetTeam = istVerbuendeter(ich, target)
    if ich < 1 or ich > 8 or target < 1 or target > 8 or target == ich then
      IPC.reply(string.format("SENDGOODS Tick %d abgelehnt: ungueltiger Absender %d oder Empfaenger %d",
        tick(), ich, target))
      return true
    end
    if not allied then
      IPC.reply(string.format("SENDGOODS Tick %d abgelehnt: Spieler %d ist kein Verbuendeter (Team %d vs %d, F3)",
        tick(), target, myTeam, targetTeam))
      return true
    end
    local rawWare = g.ware ~= nil and g.ware or (g.resource ~= nil and g.resource or g.typ)
    local res = type(rawWare) == "number" and rawWare or TACTICAL_MAPS.goods[tostring(rawWare or ""):lower()]
    if res == 8 then res = 7 end
    if res == nil or res < 2 or res > 24 or res == 5 then
      IPC.warn("SENDGOODS: gueltige Ware 2..24 erwartet.")
      return false
    end
    local amount = tonumber(g.amount ~= nil and g.amount or g.menge) or 0
    if amount <= 0 or amount ~= math.floor(amount) then
      IPC.reply(string.format("SENDGOODS Tick %d abgelehnt: ungueltige Menge %s", tick(), tostring(amount)))
      return true
    end
    local stock = ware(ich, res) or 0
    if stock < amount then
      IPC.reply(string.format("SENDGOODS Tick %d abgelehnt: Vorrat Ware %d (%d < %d)",
        tick(), res, stock, amount))
      return true
    end
    if res ~= 15 then
      local space = empfaengerKapazitaet(target, res)
      if space <= 0 then
        IPC.reply(string.format("SENDGOODS Tick %d abgelehnt: Empfaenger %d hat keine Lagerkapazitaet fuer Ware %d",
          tick(), target, res))
        return true
      end
      if space < amount then
        if g.clamp == true then
          amount = space
        else
          IPC.reply(string.format("SENDGOODS Tick %d abgelehnt: Empfaenger %d Lagerkapazitaet fuer Ware %d (%d < %d)",
            tick(), target, res, space, amount))
          return true
        end
      end
    end
    local ok, err = befehlAbsetzen(113, { 2, target, res, amount, ich })
    IPC.reply(string.format("SENDGOODS Tick %d: Spieler %d -> Verbuendeter %d Ware %d Menge %d - abgesetzt=%s%s",
      tick(), ich, target, res, amount, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.vorrat ~= nil then
    local sp = tonumber(cmd.vorrat) or 1
    local namen = { [2] = "Holz", [3] = "Hopfen", [4] = "Stein", [6] = "Eisen", [7] = "Pech", [9] = "Weizen",
      [10] = "Brot", [11] = "Kaese", [12] = "Fleisch", [13] = "Apfel", [14] = "Bier", [15] = "Gold", [16] = "Mehl",
      [17] = "Bogen", [18] = "Armbrust", [19] = "Speer", [20] = "Pike", [21] = "Keule", [22] = "Schwert",
      [23] = "Leder", [24] = "Ruestung" }
    local teile = {}
    for w = 2, 24 do
      if namen[w] then table.insert(teile, string.format("%s=%d", namen[w], ware(sp, w) or -1)) end
    end
    IPC.reply(string.format("VORRAT Spieler %d Tick %d: %s", sp, tick(), table.concat(teile, " ")))
    return true
  end




  if cmd.status ~= nil then
    local sp = tonumber(cmd.status) or 1
    local PDs = 0x0115BDF8 + sp * 0x39F4
    local function s32(v) v = v or 0; if v > 0x7FFFFFFF then return v - 0x100000000 end return v end
    local teile = { string.format("t=%d ansicht=%d pause=%d over=%d mensch=%d beliebt=%d leute=%d platz=%d feuer=%d",
      tick(), core.readInteger(0x01FE7D1C) or -1, core.readInteger(0x01FEA054) or -1, core.readInteger(0x0117D500) or -1,
      s32(core.readInteger(0x0191DE10 + sp * 4)), s32(core.readInteger(PDs + 0x60)), s32(core.readInteger(PDs + 8576)),
      s32(core.readInteger(PDs + 116)), s32(core.readInteger(PDs + 136))) }
    local namen = { [2] = "holz", [3] = "hopfen", [4] = "stein", [6] = "eisen", [7] = "pech", [9] = "weizen",
      [10] = "brot", [11] = "kaese", [12] = "fleisch", [13] = "apfel", [14] = "bier", [15] = "gold", [16] = "mehl" }
    for w = 2, 16 do
      if namen[w] then table.insert(teile, string.format("%s=%d", namen[w], ware(sp, w) or -1)) end
    end
    local gz, ez = {}, {}
    for i = 1, gebaeudeObergrenze() do
      local b = GEBAEUDE + i * G_SCHRITT
      if (core.readSmallInteger(b + G_ZUSTAND) or 0) ~= 0 and core.readSmallInteger(b + G_BESITZER) == sp then
        local t = core.readSmallInteger(b + G_TYP) or -1
        gz[t] = (gz[t] or 0) + 1
      end
    end
    for i = 1, einheitObergrenze() do
      local u = 0x0138854C + i * 1168
      if (core.readSmallInteger(u + 0x8C) or 0) ~= 0 and core.readSmallInteger(u + 0x96) == sp then
        local t = core.readSmallInteger(u + 0x8E) or -1
        ez[t] = (ez[t] or 0) + 1
      end
    end
    for t, z in pairs(gz) do table.insert(teile, string.format("G%d=%d", t, z)) end
    for t, z in pairs(ez) do table.insert(teile, string.format("T%d=%d", t, z)) end
    IPC.reply("STATUS " .. table.concat(teile, " "))
    return true
  end

  if cmd.typen ~= nil and type(cmd.typen) == "table" then
    local sp = tonumber(cmd.typen.spieler)
    local zaehl, schluessel = {}, {}
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 then
        local bes = core.readSmallInteger(b + 0x96) or -1
        if sp == nil or bes == sp then
          local k = string.format("S%d:T%d", bes, core.readSmallInteger(b + 0x8E) or -1)
          if zaehl[k] == nil then table.insert(schluessel, k) end
          zaehl[k] = (zaehl[k] or 0) + 1
        end
      end
    end
    table.sort(schluessel)
    local teile = {}
    for _, k in ipairs(schluessel) do table.insert(teile, k .. "=" .. zaehl[k]) end
    IPC.reply("TYPEN: " .. table.concat(teile, " "))
    return true
  end




  if cmd.zielsuche ~= nil then
    local z = cmd.zielsuche
    local nr, x0, y0, r = tonumber(z.nr), tonumber(z.x), tonumber(z.y), tonumber(z.r) or 25
    _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
    for ring = 0, r do
      for dx = -ring, ring do
        for dy = -ring, ring do
          if math.max(math.abs(dx), math.abs(dy)) == ring then
            local ok, rv = pcall(_setDest, UNITS_STATE, nr, x0 + dx, y0 + dy, 0)
            if ok and rv == 1 then
              IPC.reply(string.format("ZIELSUCHE: (%d,%d) gueltig, Ring %d um (%d,%d).", x0 + dx, y0 + dy, ring, x0, y0))
              return true
            end
          end
        end
      end
    end
    IPC.reply(string.format("ZIELSUCHE: kein gueltiges Feld bis Ring %d um (%d,%d).", r, x0, y0))
    return true
  end

  if cmd.einheit_ziel ~= nil then
    local z = cmd.einheit_ziel
    local nr, x, y = tonumber(z.nr), tonumber(z.x), tonumber(z.y)
    if nr == nil or x == nil or y == nil then
      IPC.warn("EINHEIT: nr/x/y fehlt.") return false
    end
    _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
    local ok, r = pcall(_setDest, UNITS_STATE, nr, x, y, 0)
    if not ok then IPC.warn("EINHEIT: Aufruf fehlgeschlagen: " .. tostring(r)) return false end
    if type(r) == "number" and r > 0x7FFFFFFF then r = r - 0x100000000 end
    IPC.reply(string.format("EINHEIT %d -> (%d,%d): Rueckgabe %s", nr, x, y, tostring(r)))
    return true
  end












  if cmd.woSind ~= nil then
    local typ = tonumber(cmd.woSind)
    local nurSpieler = tonumber(cmd.spieler)
    if typ == nil then return false end
    local n, sx, sy = 0, 0, 0
    local minx, maxx, miny, maxy = 9999, -1, 9999, -1
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
         and (core.readSmallInteger(b + 0x8E) or -1) == typ
         and (nurSpieler == nil or (core.readSmallInteger(b + 0x96) or -1) == nurSpieler) then
        local k = core.readInteger(b + 0xD4) or 0
        local x, y = k % 400, math.floor(k / 400)
        n = n + 1; sx = sx + x; sy = sy + y
        if x < minx then minx = x end
        if x > maxx then maxx = x end
        if y < miny then miny = y end
        if y > maxy then maxy = y end
      end
    end
    if n == 0 then
      IPC.reply(string.format("WOSIND Typ %d: keine gefunden.", typ))
    else
      IPC.reply(string.format(
        "WOSIND Typ %d%s: %d Stueck, Schwerpunkt (%d,%d), Bereich x %d-%d y %d-%d",
        typ, nurSpieler and (" Spieler " .. nurSpieler) or "",
        n, math.floor(sx/n), math.floor(sy/n), minx, maxx, miny, maxy))
    end
    return true
  end






  if cmd.dortSind ~= nil then
    local r = cmd.dortSind
    if type(r) ~= "table" or #r ~= 4 then return false end
    local x1, y1, x2, y2 = r[1], r[2], r[3], r[4]
    local zaehler = {}
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0 then
        local k = core.readInteger(b + 0xD4) or 0
        local x, y = k % 400, math.floor(k / 400)
        if x >= x1 and x <= x2 and y >= y1 and y <= y2 then
          local typ = core.readSmallInteger(b + 0x8E) or -1
          local bes = core.readSmallInteger(b + 0x96) or -1
          local schl = string.format("Typ %d / Spieler %d", typ, bes)
          zaehler[schl] = (zaehler[schl] or 0) + 1
        end
      end
    end
    local liste = {}
    for k, v in pairs(zaehler) do table.insert(liste, {k, v}) end
    table.sort(liste, function(a, b) return a[2] > b[2] end)
    IPC.reply(string.format("DORTSIND x %d-%d y %d-%d:", x1, x2, y1, y2))
    for i = 1, math.min(#liste, 8) do
      IPC.reply(string.format("   %-24s %d", liste[i][1], liste[i][2]))
    end
    if #liste == 0 then IPC.reply("   nichts gefunden") end
    return true
  end














  if cmd.kamera ~= nil then
    local k = cmd.kamera
    if type(k) ~= "table" or #k ~= 2 then
      log(WARNING, "KAMERA: [x, y] erwartet.")
      return false
    end
    local ok, err = pcall(function()
      core.exposeCode(0x004E8CA0, 3, 1)(0x021AEBD8, k[1], k[2])
    end)
    IPC.reply(string.format("KAMERA: auf (%d,%d), ok=%s%s", k[1], k[2],
      tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.grundriss ~= nil then
    local an = (cmd.grundriss == true) and 1 or 0
    local ok, err = pcall(function()
      core.exposeCode(0x004F70B0, 2, 1)(0x01A93208, an)
    end)
    IPC.reply(string.format("GRUNDRISS: %d, ok=%s%s", an, tostring(ok),
      ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.drehen ~= nil then
    local vorher = core.readInteger(0x01FE7AA4)


    local w = tonumber(cmd.drehen)
    if cmd.drehen == "links" then w = ((vorher or 0) + 2) % 8
    elseif cmd.drehen == "rechts" then w = ((vorher or 0) + 6) % 8 end
    if w == nil then return false end
    local ok, err = pcall(function()
      core.exposeCode(0x004F70E0, 2, 1)(0x01A93208, w)
    end)
    IPC.reply(string.format("DREHEN: %s -> Auftrag %d, ok=%s%s",
      tostring(vorher), w, tostring(ok), ok and "" or (" - " .. tostring(err))))
    return true
  end












  if cmd.leiste ~= nil then
    local h0 = core.readInteger(0x021AEC60)
    local ok, err = pcall(function()
      core.exposeCode(0x00471AA0, 1, 1)(0x01FE7D10)
    end)
    IPC.reply(string.format("LEISTE: umgeschaltet, ok=%s%s (Ansichtshoehe vorher %s)", tostring(ok),
      ok and "" or (" - " .. tostring(err)), tostring(h0)))
    return true
  end

  if cmd.zoom ~= nil then
    local soll = (cmd.zoom == "raus" or cmd.zoom == 1 or cmd.zoom == true) and 1 or 0
    local vorher = core.readInteger(0x021AEC68)
    local ok, err = pcall(function()
      core.exposeCode(0x004E7770, 2, 1)(0x021AEBD8, soll)
      core.writeInteger(0x00F983F8, 2)
      core.writeInteger(0x00B48EE4, 1)
    end)
    IPC.reply(string.format("ZOOM: %s -> %d, ok=%s%s", tostring(vorher), soll, tostring(ok),
      ok and "" or (" - " .. tostring(err))))
    return true
  end

  if cmd.absenken ~= nil then
    local w = (cmd.absenken == true) and 3 or 4
    local ok, err = pcall(function()
      core.exposeCode(0x004F6FD0, 2, 1)(0x01A93208, w)
    end)
    IPC.reply(string.format("ABSENKEN: %d, ok=%s%s (Modus jetzt %s)", w, tostring(ok),
      ok and "" or (" - " .. tostring(err)), tostring(core.readInteger(0x01FE7AC0))))
    return true
  end






  if cmd.dichteste ~= nil then
    local sp = tonumber(cmd.dichteste)
    if sp == nil then return false end
    local feld = {}
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
         and (core.readSmallInteger(b + 0x96) or -1) == sp then
        local k = core.readInteger(b + 0xD4) or 0
        local fx = math.floor((k % 400) / 20)
        local fy = math.floor(math.floor(k / 400) / 20)
        local schl = fx * 100 + fy
        feld[schl] = (feld[schl] or 0) + 1
      end
    end
    local besteSchl, besteZahl = nil, 0
    for k, v in pairs(feld) do
      if v > besteZahl then besteSchl, besteZahl = k, v end
    end
    if besteSchl == nil then
      log(INFO, string.format("DICHTESTE Spieler %d: keine Einheiten.", sp))
    else
      local fx, fy = math.floor(besteSchl / 100), besteSchl % 100
      log(INFO, string.format(
        "DICHTESTE Spieler %d: %d Einheiten im Feld x %d-%d y %d-%d, Mitte (%d,%d)",
        sp, besteZahl, fx*20, fx*20+19, fy*20, fy*20+19, fx*20+10, fy*20+10))
    end
    return true
  end






  if cmd.kacheln ~= nil then
    local sp = tonumber(cmd.kacheln)
    local liste, n = {}, 0
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
         and (sp == nil or (core.readSmallInteger(b + 0x96) or -1) == sp) then
        n = n + 1
        if n <= 20 then
          table.insert(liste, string.format("%d:Typ%d", core.readInteger(b + 0xD4) or -1,
            core.readSmallInteger(b + 0x8E) or -1))
        end
      end
    end
    log(INFO, string.format("KACHELN Spieler %s: %d Einheiten, erste 20:",
      tostring(sp), n))
    IPC.reply("   " .. table.concat(liste, "  "))
    return true
  end











  if cmd.vergleiche ~= nil then
    local typ = tonumber(cmd.vergleiche)
    local spA, spB = tonumber(cmd.a), tonumber(cmd.b)
    if typ == nil or spA == nil or spB == nil then return false end

    local function finde(sp)
      for i = 1, einheitObergrenze() do
        local b = 0x0138854C + i * 1168
        if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
           and (core.readSmallInteger(b + 0x8E) or -1) == typ
           and (core.readSmallInteger(b + 0x96) or -1) == sp then
          return i, b
        end
      end
      return nil, nil
    end

    local iA, bA = finde(spA)
    local iB, bB = finde(spB)
    if bA == nil or bB == nil then
      log(WARNING, string.format("VERGLEICHE: Typ %d nicht bei beiden gefunden (A=%s B=%s)",
        typ, tostring(iA), tostring(iB)))
      return true
    end

    IPC.reply(string.format("VERGLEICHE Typ %d: Einheit %d (Spieler %d) gegen %d (Spieler %d)",
      typ, iA, spA, iB, spB))
    local anders = {}


    for off = 0, 0x11C, 4 do
      local va = core.readInteger(bA + off) or 0
      local vb = core.readInteger(bB + off) or 0
      if va ~= vb then
        table.insert(anders, string.format("+0x%03X: %08X / %08X", off, va, vb))
      end
    end
    IPC.reply(string.format("   %d Felder unterscheiden sich:", #anders))
    for i = 1, math.min(#anders, 14) do
      IPC.reply("   " .. anders[i])
    end
    return true
  end





  if cmd.einzelTausch ~= nil then
    local von = tonumber(cmd.einzelTausch)
    local nach = tonumber(cmd.nach)
    local sp = tonumber(cmd.spieler)
    if von == nil or nach == nil then return false end
    local gefunden = nil
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
         and (core.readSmallInteger(b + 0x8E) or -1) == von
         and (sp == nil or (core.readSmallInteger(b + 0x96) or -1) == sp) then
        gefunden = b
        break
      end
    end
    if gefunden == nil then
      log(WARNING, string.format("EINZELTAUSCH: keine Einheit vom Typ %d.", von))
      return true
    end



    local vorher = {}
    for off = 0, 0x48C, 4 do vorher[off] = core.readInteger(gefunden + off) or 0 end
    core.writeSmallInteger(gefunden + 0x8E, nach)
    local geaendert = {}
    for off = 0, 0x48C, 4 do
      local jetzt = core.readInteger(gefunden + off) or 0
      if jetzt ~= vorher[off] then
        table.insert(geaendert, string.format("+0x%03X", off))
      end
    end
    log(INFO, string.format("EINZELTAUSCH Typ %d -> %d: %d Feld(er) haben sich geaendert: %s",
      von, nach, #geaendert, table.concat(geaendert, " ")))
    return true
  end























  if cmd.wandle ~= nil then
    local w = cmd.wandle
    local von, nach = tonumber(w.von), tonumber(w.nach)
    local sp = tonumber(w.spieler)
    if von == nil or nach == nil then
      log(WARNING, "WANDLE: 'von' und 'nach' werden gebraucht.")
      return false
    end
    local getroffen = 0
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
         and (core.readSmallInteger(b + 0x8E) or -1) == von
         and (sp == nil or (core.readSmallInteger(b + 0x96) or -1) == sp) then
        core.writeSmallInteger(b + 0x2CC, 0)
        core.writeSmallInteger(b + 0x2CA, nach)
        core.writeSmallInteger(b + 0x8C, 4)
        getroffen = getroffen + 1
      end
    end
    log(INFO, string.format("WANDLE: Typ %d -> %d%s | %d Einheiten angestossen",
      von, nach, sp and (" bei Spieler " .. sp) or " (alle)", getroffen))
    return true
  end








  if cmd.kreuzzug ~= nil then
    local nr = tonumber(cmd.kreuzzug)
    if nr == nil then return false end
    local ok, err = pcall(function()
      core.exposeCode(0x0042BF00, 1, 0)(nr)
    end)
    IPC.reply(string.format("KREUZZUG: Knopf %d, ok=%s%s", nr, tostring(ok),
      ok and "" or (" - " .. tostring(err))))
    return true
  end




  if cmd.regeln ~= nil then
    regeln = {}
    log(INFO, "REGELN: alle geloescht.")
    return true
  end
  if cmd.regel ~= nil then
    local r = cmd.regel
    if type(r) ~= "table" or type(r.wenn) ~= "table" then
      log(WARNING, "REGEL: 'wenn' fehlt.")
      return false
    end
    r.dann = (type(r.dann) == "table") and r.dann or {}
    r.einmal = (r.einmal ~= false)
    r.gefeuert = false
    r.name = r.name or ("Regel " .. tostring(#regeln + 1))
    table.insert(regeln, r)
    log(INFO, string.format("REGEL '%s' scharf: %d Regel(n) aktiv.", r.name, #regeln))
    return true
  end


  if cmd.kette ~= nil then
    if type(cmd.kette) ~= "table" then return false end
    kette = { schritte = cmd.kette, index = 1, wartetBis = nil }
    log(INFO, string.format("KETTE: %d Schritte angenommen.", #cmd.kette))
    return true
  end





  if cmd.fenster ~= nil then
    local f = type(cmd.fenster) == "table" and cmd.fenster or {}
    local hwnd = tonumber(f.hwnd) or (fensterWacht and fensterWacht.hwnd)
    if hwnd == nil then
      log(WARNING, "FENSTER: kein Handle - bitte hwnd mitgeben.")
      return true
    end
    if f.aus == true then
      fensterWacht = nil
      log(INFO, "FENSTER: Wacht abgeschaltet.")
      return true
    end
    local x, y = tonumber(f.x), tonumber(f.y)
    local ok, ergebnis = pcall(fensterSetzen, hwnd, x, y)
    fensterWacht = { hwnd = hwnd, x = x, y = y,
                     alle = tonumber(f.alle) or 300, zaehler = 0 }
    log(INFO, string.format("FENSTER: 0x%X nach hinten%s - Rueckgabe %s, Wacht alle %d Takte",
      hwnd, x and string.format(" auf (%d,%d)", x, y or 0) or "",
      tostring(ok and ergebnis or "Fehler"), fensterWacht.alle))
    return true
  end













  if cmd.eigenesGefecht then
    local ausgleich = tonumber(cmd.ausgleich) or 3
    if (cmd.fair == true or cmd.league == true) and ausgleich ~= 3 then
      log(WARNING, string.format("GEFECHT abgelehnt: fair/league verlangt ausgleich=3 (noAdvantage), bekommen %d", ausgleich))
      return false
    end
    verwerfeAufgeschoben("eigenesGefecht")
    local GSS  = 0x0191D768
    local CORE = 0x01FE7D10

    local fullID   = 0x0191DE10
    local aiArr    = 0x0191DE7C
    local aiVar    = 0x0191DEA0
    local bereit   = 0x01A24518
    local gruppe   = 0x01A275B5
    local posArr   = 0x01A275D0
    local kartName = 0x01A22F9C
    local namen    = 0x01A23384

    local setupLobby    = core.exposeCode(0x00487650, 1, 1)
    local queueBefehl   = core.exposeCode(0x00489100, 2, 1)
    local resetAiVar    = core.exposeCode(0x00428050, 1, 0)
    local platziereZuf  = core.exposeCode(0x00428480, 1, 0)
    local starteGefecht = core.exposeCode(0x00441270, 1, 0)
    local zeigeMenue    = core.exposeCode(0x0046B340, 3, 1)

    local karte = cmd.karte or "!KOphase Map 1"


    local ki    = tonumber(cmd.ki) or 1
    local anzKI = tonumber(cmd.gegner) or 2




    local menschen = math.max(1, math.min(8, tonumber(cmd.menschen) or 1))

    setupLobby(GSS)
    core.writeInteger(0x0191DEF8, 1)
    core.writeInteger(0x0191DD80, 99)
    core.writeInteger(0x0191DE04, 1)
    core.writeInteger(0x01FE7D78, 3)
    core.writeInteger(CORE + 0x152C, 0)
    core.writeInteger(CORE + 0x1F94, 0)

    for i = 0, 8 do
      core.writeInteger(fullID + i*4, 0xFFFFFFFF)
      core.writeInteger(aiArr  + i*4, 0)
      core.writeInteger(aiVar  + i*4, 0xFFFFFFFF)
      core.writeByte(namen + i*250, 0)
    end
    for i, c in ipairs({68, 97, 110, 105, 101, 108, 0}) do
      core.writeByte(namen + 250 + (i-1), c)
    end

    queueBefehl(GSS, 4)











    core.writeInteger(fullID + 4, 1)
    for slot = 2, menschen do
      core.writeInteger(fullID + slot * 4, 1)
      for i, c in ipairs({83, 101, 108, 102, 97, 119, 97, 114, 101, 48 + slot, 0}) do
        core.writeByte(namen + slot * 250 + (i - 1), c)
      end
    end
    core.writeInteger(0x01A275DC, 1)
    log(INFO, string.format("GEFECHT: Mensch in Slot 1 (steht jetzt: %s)",
      tostring(core.readInteger(fullID + 4))))

    for i = 0, 8 do core.writeInteger(bereit + i*4, 1) end



    local kis = (type(cmd.kis) == "table") and cmd.kis or nil
    for slot = 1 + menschen, menschen + anzKI do
      core.writeInteger(aiArr + slot*4, kis and (tonumber(kis[slot - menschen]) or ki) or ki)
      resetAiVar(slot)
    end

    for i = 0, 7 do core.writeByte(posArr + i, 0xF6) end



    local teams = (type(cmd.teams) == "table") and cmd.teams or nil

    local mteams = (type(cmd.mensch_teams) == "table") and cmd.mensch_teams or nil
    for i = 0, 8 do
      local wert = 0xFF
      if i == 1 then
        wert = mteams and (tonumber(mteams[1]) or 0) or 0
      elseif i >= 2 and i <= menschen then
        wert = mteams and (tonumber(mteams[i]) or (i - 1)) or (i - 1)
      elseif i > menschen and i <= menschen + anzKI then
        wert = teams and (tonumber(teams[i - menschen]) or (i - 1)) or (i - 1)
      end
      core.writeByte(gruppe + i, wert)
    end
    if teams then
      log(INFO, "GEFECHT: Mannschaften " .. table.concat(teams, ", "))
    end





    core.writeInteger(0x01A24A4C, ausgleich)
    core.writeInteger(0x01A245A4, tonumber(cmd.startgueter) or 1)

    for i = 1, #karte do core.writeByte(kartName + i - 1, karte:byte(i)) end
    core.writeByte(kartName + #karte, 0)






    if cmd.selbstspiel == true then
      core.writeInteger(fullID + 4, 0xFFFFFFFF)
      for i = 0, 8 do
        if i >= 2 and i <= 1 + anzKI then
          local teamVal = teams and tonumber(teams[i - 1])
          core.writeByte(gruppe + i, teamVal ~= nil and teamVal or 0)
        else
          core.writeByte(gruppe + i, 0xFF)
        end
        core.writeInteger(aiVar + i * 4, 0)
      end
      local liste = (type(cmd.startliste) == "table") and cmd.startliste
                    or { 246, 2, 1, 246, 246, 246, 246, 246 }
      for i = 0, 7 do core.writeByte(posArr + i, tonumber(liste[i + 1]) or 246) end
      local var = (type(cmd.varianten) == "table") and cmd.varianten or { 0, 1 }
      for slot = 2, 1 + anzKI do core.writeInteger(aiVar + slot * 4, tonumber(var[slot - 1]) or 0) end
      log(INFO, "GEFECHT: Selbstspiel-Aufbau (kein Mensch, feste Startplaetze) nach Lobby-Messung 30.09.")
    else
      for slot = 1, menschen + anzKI do platziereZuf(slot) end


      if type(cmd.startliste) == "table" then
        for i = 0, 7 do core.writeByte(posArr + i, tonumber(cmd.startliste[i + 1]) or 246) end
        log(INFO, "GEFECHT: feste Startplaetze " .. table.concat(cmd.startliste, ","))
      end
    end

    log(INFO, string.format("GEFECHT: Karte '%s', %d Gegner vom Typ %d", karte, anzKI, ki))



    if tonumber(cmd.startpause) then
      tickPause = { naechster = tonumber(cmd.startpause), alle = tonumber(cmd.startpauseAlle), anzahl = 0 }
      log(INFO, "GEFECHT: Startpause scharf bei Tick " .. tickPause.naechster)
    end
    starteGefecht(0)




    if type(cmd.saat) == "table" then
      local s = cmd.saat
      core.writeInteger(0x01A279C4, tonumber(s.karte))
      pcall(core.exposeCode(0x0046A760, 1, 1), 0x01A279C0)
      core.writeInteger(0x01A279C4, tonumber(s.partie))
      core.writeInteger(0x01A3160C, tonumber(s.zaehler1))
      core.writeInteger(0x01A31608, tonumber(s.zaehler2))
      core.writeSmallInteger(0x01A279C0, tonumber(s.wert1))
      core.writeSmallInteger(0x01A279C2, tonumber(s.wert2))
      log(INFO, "GEFECHT: feste Saat gesetzt")
    end
    log(INFO, string.format("SAAT karte=%d partie=%d wert1=%d wert2=%d zaehler1=%d zaehler2=%d",
      tonumber(cmd.saat and cmd.saat.karte) or -1, core.readInteger(0x01A279C4) or -1, core.readSmallInteger(0x01A279C0) or -1,
      core.readSmallInteger(0x01A279C2) or -1, core.readInteger(0x01A3160C) or -1, core.readInteger(0x01A31608) or -1))
    zeigeMenue(CORE, 14, 0)
    log(INFO, "GEFECHT: LaunchSkirmishGame zurueck")
    return true
  end

  if spieler == nil then
    IPC.warn("logik: 'player' fehlt im Befehl.")
    return false
  end

  if cmd.ware ~= nil then
    local art = cmd.ware.typ or 4
    local alt = ware(spieler, art)
    if type(cmd.ware.menge) == "number" then wareSetzen(spieler, art, cmd.ware.menge) end
    IPC.reply(string.format("WARE %d bei Spieler %d: %s -> %s",
      art, spieler, tostring(alt), tostring(ware(spieler, art))))
    return true
  end


  if cmd.leereKI ~= nil then
    if cmd.leereKI == false then
      leereKI = {}
      IPC.reply("LEERE KI: aus")
      return true
    end
    local liste = {}
    for _, sp in ipairs(cmd.leereKI) do
      sp = tonumber(sp)
      if sp ~= nil and sp >= 1 and sp <= 8 then leereKI[sp] = true; table.insert(liste, tostring(sp)) end
    end
    leereKITick()
    IPC.reply("LEERE KI: Spieler " .. table.concat(liste, ", ") .. " ohne Waren und Gold (jede Runde)")
    return true
  end

  if cmd.gold ~= nil then
    local alt = ware(spieler, 15)
    if type(cmd.gold) == "number" then wareSetzen(spieler, 15, cmd.gold) end
    IPC.reply(string.format("GOLD Spieler %d: %s -> %s",
      spieler, tostring(alt), tostring(ware(spieler, 15))))
    return true
  end

  if cmd.bestand == true then return gebaeudeBericht(spieler) end
  if cmd.einheiten == true then return einheitenBericht() end





  if cmd.abzug ~= nil then
    local name, t0, t = tostring(cmd.abzug), os.clock(), tick()
    local nE = core.readInteger(E_MAX) or 2500
    if nE < 1 or nE > 2500 then nE = 2500 end
    local bereiche = {
      { "spieler",     0x0115BDF8, 9 * 0x39F4 },
      { "einheiten",   0x0138854C, nE * 1168 },
      { "gebaeude",    0x00F98520, 0x14 + 2000 * 812 },
      { "aiv",         0x01866AB0, 4 + 9 * 0x6D98 },
      { "sync",        0x0191D768, 0x800 },
      { "kern",        0x01FE7D10, 0x2000 },
      { "k_logik",     0x01BF8368, 80400 * 4 },
      { "k_gebaeude",  0x01C95BB8, 80400 * 2 },
      { "k_hoehe",     0x01D32C38, 80400 },
      { "k_schaden",   0x01DBC2A8, 80400 },
      { "k_gfx",       0x01AE5688, 80400 * 2 },
    }
    local lies, char, concat = core.readInteger, string.char, table.concat
    local summe = 0
    for _, b in ipairs(bereiche) do
      local pfad = abzugPfad(string.format("%s_t%d_%s.bin", name, t, b[1]), cmd.player)
      local f, err = io.open(pfad, "wb")
      if not f then
        log(WARNING, string.format("ABZUG: nicht schreibbar (%s): %s", tostring(pfad), tostring(err)))
        return false
      end
      for start = 0, b[3] - 1, 4096 do
        local teil, ende = {}, math.min(start + 4096, b[3])
        for o = start, ende - 1, 4 do
          local v = lies(b[2] + o) or 0
          teil[#teil + 1] = char(v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF, (v >> 24) & 0xFF)
        end
        f:write(concat(teil))
      end
      f:close()
      summe = summe + b[3]
    end
    log(INFO, string.format("ABZUG '%s' bei Tick %d: %d Bereiche, %d Byte, %d Einheitenplaetze, %.2f s",
      name, t, #bereiche, summe, nE, os.clock() - t0))
    return true
  end






  if cmd.foto ~= nil then
    local nr = type(cmd.foto) == "number" and cmd.foto or 1
    if VS ~= nil and VS.takeScreenshot ~= nil then
      log(INFO, string.format("FOTO: fordere screen_capture_%03d.bmp an ...", nr))
      local ok, err = pcall(VS.takeScreenshot, VS.WINDOW_DD or 0x00F98338, nr)
      if not ok then log(WARNING, "FOTO fehlgeschlagen: " .. tostring(err)) end
      return true
    end
    log(WARNING, "FOTO: takeScreenshot fehlt in der Werkzeugkiste.")
    return false
  end

  if cmd.bauwacht ~= nil then
    if cmd.bauwacht == false then return bauwachtStart(nil) end
    return bauwachtStart(spieler, type(cmd.bauwacht) == "number" and cmd.bauwacht or nil)
  end

  if cmd.einheitenroh ~= nil then
    return einheitenRoh(type(cmd.einheitenroh) == "number" and cmd.einheitenroh or nil)
  end

  if cmd.mauerwacht ~= nil then
    if cmd.mauerwacht == false then
      mauerwacht[spieler] = nil
      log(INFO, string.format("MAUERWACHT %d aus.", spieler))
      return true
    end



    return mauerwachtStart(spieler, cmd.besitzer or (spieler - 1), cmd.hoehe,
      type(cmd.mauerwacht) == "string" and cmd.mauerwacht or nil)
  end

  if cmd.gebaeudewacht ~= nil then
    if cmd.gebaeudewacht == false then
      gebaeudewacht[spieler] = nil
      log(INFO, string.format("GEBAEUDEWACHT %d aus.", spieler))
      return true
    end
    gebaeudewacht[spieler] = { ziel = cmd.leben or 1, wieder = 0 }
    log(INFO, string.format(
      "GEBAEUDEWACHT Spieler %d an: beschaedigte Gebaeude fallen sofort auf %d Leben und bleiben dort.",
      spieler, gebaeudewacht[spieler].ziel))
    return true
  end




  if VS ~= nil and type(VS.handleCommand) == "function" then
    VS.handleCommand(cmd)
    return true
  end
  IPC.warn("logik: unbekannter Befehl.")
  return false
end




local ERLEDIGT_MAX = 8192
local erledigt = {}
local erledigtRing = {}
local erledigtPos = 0

local function merkeErledigt(id)
  if erledigt[id] then return end
  erledigtPos = (erledigtPos % ERLEDIGT_MAX) + 1
  local alt = erledigtRing[erledigtPos]
  if alt ~= nil then erledigt[alt] = nil end
  erledigtRing[erledigtPos] = id
  erledigt[id] = true
end

local function istAbbruchBefehl(cmd)
  if type(cmd) ~= "table" then return false end
  if cmd.eigenesGefecht ~= nil then return true end
  if cmd.menue ~= nil and tonumber(cmd.menue) ~= 14 then return true end
  if cmd.hauptmenue ~= nil then return true end
  if cmd.laden ~= nil then return true end
  if cmd.eigenerPlatz ~= nil then return true end
  return false
end

local function handleCommand(cmd)
  if type(cmd) ~= "table" then return end
  IPC.beginBatch()
  local _okCmd, _errCmd = pcall(function()
  local liste = cmd
  if type(cmd.befehle) == "table" then liste = cmd.befehle
  elseif cmd[1] == nil then liste = { cmd } end

  local paket = nil
  local ok, fehler, uebersprungen, aufgeschobenNeu = 0, 0, 0, 0
  for i = 1, #liste do
    local c = liste[i]
    if type(c) == "table" and c.id ~= nil and erledigt[c.id] then
      uebersprungen = uebersprungen + 1
    else
      local gut, err
      local istAufgeschoben = false
      local konflikt = type(c) == "table" and c.player ~= nil and platzFest ~= nil
        and tonumber(c.player) ~= platzFest.sp and istSpielbefehl(c)
      local folgeWartet = not istAbbruchBefehl(c) and (aufgeschobenNeu > 0 or #aufgeschoben > 0)
      if konflikt or folgeWartet then
        if #aufgeschoben >= AUFGESCHOBEN_LIMITS.maxTiefe then
          IPC.warn(string.format(
            "AUFGESCHOBEN voll (max %d): Befehl verworfen (Spieler %s).",
            AUFGESCHOBEN_LIMITS.maxTiefe, tostring(type(c) == "table" and c.player or "-")))
          istAufgeschoben = true
          fehler = fehler + 1
          gut, err = false, "aufgeschoben_voll"
        else
          if paket == nil then
            paket = { id = cmd.id, pending = 0, quittiert = false }
            table.insert(aufgeschobeneQuittungen, paket)
          end
          local jetzt = tick()
          paket.pending = paket.pending + 1
          aufgeschobenNeu = aufgeschobenNeu + 1
          aufgeschobenTakt = jetzt
          table.insert(aufgeschoben, { cmd = c, paket = paket, erstellt = jetzt, versuche = 0 })
          if konflikt then
            IPC.reply(string.format("SPIELER %s: Befehl aufgeschoben (Platz haelt Spieler %d bis zum naechsten Takt)",
              tostring(c.player), platzFest.sp))
          end
          istAufgeschoben = true
          gut, err = true, true
        end
      elseif type(c) == "table" and c.player ~= nil and c.eigenerPlatz == nil and c.eigenesGefecht == nil then
        if not c.kurz then IPC.flushKurz() end
        gut, err = pcall(alsSpieler, c.player, einzelbefehl, c)
      else
        if type(c) ~= "table" or not c.kurz then IPC.flushKurz() end
        gut, err = pcall(einzelbefehl, c)
      end
      if not istAufgeschoben then
        if gut and err then ok = ok + 1 else
          fehler = fehler + 1
          if not gut then IPC.warn("logik: " .. tostring(err)) end
        end
        if type(c) == "table" and c.id ~= nil then merkeErledigt(c.id) end
      end
    end
  end
  if ok + fehler > 1 or uebersprungen > 0 then
    IPC.reply(string.format("logik: %d von %d Befehlen ausgefuehrt, %d schon erledigt.",
      ok, ok + fehler, uebersprungen))
  end

  IPC.flushKurz()
  if aufgeschobenNeu == 0 and cmd.id ~= nil then
    IPC.reply("QUITTUNG " .. tostring(cmd.id))
  end
  end)
  IPC.flushKurz()
  IPC.endBatch()
  if not _okCmd then error(_errCmd) end
end
















local bauwacht = nil

local function mauernZaehlen(besitzerWert)
  local n = 0
  for k = 0, KACHELGRENZE - 1 do
    local lg = core.readInteger(LOGIK + k * 4)
    if lg ~= nil and (lg & MAUERBIT) ~= 0 then
      if besitzerWert == nil or core.readByte(BESITZER + k) == besitzerWert then
        n = n + 1
      end
    end
  end
  return n
end

bauwachtStart = function(spieler, abstand)
  if spieler == nil then
    bauwacht = nil
    log(INFO, "BAUWACHT: aus.")
    return true
  end
  local bw = spieler - 1
  local t = tick()
  bauwacht = {
    besitzer = bw,
    abstand  = abstand or 10,
    zahl     = mauernZaehlen(bw),
    naechste = t,
    start    = t,
    stufen   = 0,
  }
  log(INFO, string.format(
    "BAUWACHT: an fuer Spieler %d (Besitzerwert %d), Startbestand %d Mauern bei Tick %d, Pruefabstand %d.",
    spieler, bw, bauwacht.zahl, t, bauwacht.abstand))
  return true
end

local function bauwachtTick()
  if bauwacht == nil then return end
  local t = tick()
  if t < bauwacht.naechste then return end
  bauwacht.naechste = t + bauwacht.abstand

  local neu = mauernZaehlen(bauwacht.besitzer)
  if neu == bauwacht.zahl then return end

  bauwacht.stufen = bauwacht.stufen + 1
  local seitStart = t - bauwacht.start

  IPC.reply(string.format(
    "BAU Tick %d (+%d seit Start) | Mauern %d -> %d (%+d) | Stufe %d | rechnerisch Schritt %.1f",
    t, seitStart, bauwacht.zahl, neu, neu - bauwacht.zahl, bauwacht.stufen, seitStart / 50.0))
  bauwacht.zahl = neu
end


















local autobild = nil

autobildStart = function(cmd)
  if cmd.autobild == false then
    autobild = nil
    log(INFO, "AUTOBILD: aus.")
    return true
  end
  autobild = {
    tempo    = tonumber(cmd.tempo2) or 10,
    beiTick  = tonumber(cmd.beiTick) or 150,
    datei    = type(cmd.datei) == "string" and cmd.datei or "ucp/villagestudio/vs_auto.bmp",
    gedrosselt = false,
  }
  log(INFO, string.format(
    "AUTOBILD: scharf. Sobald ein frisches Gefecht laeuft: Tempo %d, Bild bei Tick %d -> %s",
    autobild.tempo, autobild.beiTick, autobild.datei))
  return true
end

local function autobildTick()
  if autobild == nil then return end
  local t = tick()
  if t == nil or t <= 0 then return end


  if not autobild.gedrosselt then
    if t > 600 then return end
    core.writeInteger(TEMPO, autobild.tempo)
    autobild.gedrosselt = true
    log(INFO, string.format("AUTOBILD: frisches Gefecht bei Tick %d - Tempo auf %d gedrosselt.",
      t, core.readInteger(TEMPO)))
    return
  end
  if t < autobild.beiTick then return end
  local ziel = autobild.datei
  autobild = nil
  log(INFO, string.format("AUTOBILD: Tick %d erreicht - Bild wird geschrieben.", t))
  bildSchreiben({ bild = "menue", blt = true, datei = ziel })
end














local function ketteTick()
  if kette == nil then return end
  local t = tick()

  if kette.wartetBis ~= nil then
    if t < kette.wartetBis then return end
    kette.wartetBis = nil
  end

  local schritt = kette.schritte[kette.index]
  if schritt == nil then
    log(INFO, string.format("KETTE: alle %d Schritte erledigt.", kette.index - 1))
    kette = nil
    return
  end
  local nr = kette.index





  if schritt.erwarte ~= nil then
    local jetzt = core.readInteger(0x01FE7D1C)
    local ziel  = tonumber(schritt.erwarte)
    if jetzt ~= ziel then
      kette.versuche = (kette.versuche or 0) + 1
      if kette.versuche > 40 then
        log(WARNING, string.format(
          "KETTE %d: stehe in Fenster %s, brauche %d - komme nicht hin, Abbruch.",
          nr, tostring(jetzt), ziel))
        kette = nil
        return
      end

      if kette.versuche % 8 == 1 then
        log(INFO, string.format("KETTE %d: bin in Fenster %s, gehe nach %d",
          nr, tostring(jetzt), ziel))
        pcall(einzelbefehl, { menue = ziel })
      end
      return
    end
    kette.versuche = 0
  end

  kette.index = kette.index + 1

  if schritt.warte ~= nil then
    local w = schritt.warte
    local dauer = (tonumber(w.ticks) or 0)
                + (tonumber(w.tage)  or 0) * 50
                + (tonumber(w.jahre) or 0) * 9600
    kette.wartetBis = t + dauer
    log(INFO, string.format("KETTE %d/%d: warte %d Ticks (bis %d)",
      nr, #kette.schritte, dauer, kette.wartetBis))
    return
  end

  log(INFO, string.format("KETTE %d/%d: %s",
    nr, #kette.schritte, schritt.name or "Schritt"))
  local gut, err = pcall(einzelbefehl, schritt)
  if not gut then
    log(WARNING, string.format("KETTE %d: abgebrochen - %s", nr, tostring(err)))
    kette = nil
  end
end





local function bedingungErfuellt(w)
  local sp = tonumber(w.spieler)

  if w.gold ~= nil and sp ~= nil then
    return goldVon(sp) >= tonumber(w.gold)
  end
  if w.tick ~= nil then
    return tick() >= tonumber(w.tick)
  end
  if w.jahr ~= nil then
    return tick() >= tonumber(w.jahr) * 9600
  end

  if w.einheiten ~= nil and sp ~= nil then
    if tick() % 25 ~= 0 then return false end
    local n = 0
    for i = 1, einheitObergrenze() do
      local b = 0x0138854C + i * 1168
      if (core.readSmallInteger(b + 0x8C) or 0) ~= 0
         and (core.readSmallInteger(b + 0x96) or -1) == sp then
        n = n + 1
      end
    end
    return n >= tonumber(w.einheiten)
  end
  return false
end

local function regelwachtTick()
  if #regeln == 0 then return end
  for _, r in ipairs(regeln) do
    if not (r.einmal and r.gefeuert) then
      local gut, erfuellt = pcall(bedingungErfuellt, r.wenn)
      if gut and erfuellt then
        r.gefeuert = true
        log(INFO, string.format("REGEL '%s' hat ausgeloest (Tick %d).", r.name, tick()))
        for _, aktion in ipairs(r.dann) do
          local ok, err = pcall(einzelbefehl, aktion)
          if not ok then
            log(WARNING, string.format("REGEL '%s': %s", r.name, tostring(err)))
          end
        end
      end
    end
  end
end





local function tickPauseTick()
  if tickPause == nil then return end
  local t = tick()


  if t > tickPause.naechster + 200000 then return end
  if t >= tickPause.naechster then
    core.writeInteger(PAUSE, 1)
    tickPause.anzahl = tickPause.anzahl + 1
    log(INFO, string.format("TICKPAUSE: angehalten bei Tick %d (Ziel %d, Nr. %d).",
      t, tickPause.naechster, tickPause.anzahl))
    local weiter = tickPause.alle and tickPause.naechster + tickPause.alle
    if weiter and (tickPause.bis == nil or weiter <= tickPause.bis) then
      tickPause.naechster = weiter
    else
      tickPause = nil
    end
  end
end

local function ladePauseTick()
  if ladePause == nil then return end
  local t = tick()
  if ladePause.nachlauf > 0 then


    core.writeInteger(PAUSE, 1)
    ladePause.nachlauf = ladePause.nachlauf - 1
    log(INFO, string.format("LADEPAUSE: nachgehalten bei Tick %d.", t))
    if ladePause.nachlauf == 0 then ladePause = nil end
    return
  end
  local d = t - ladePause.letzter
  ladePause.letzter = t
  local aufgehoben = ladePause.pausiert and (core.readInteger(PAUSE) or 0) == 0
  if (d == 0 or d == 1) and not aufgehoben then return end
  core.writeInteger(PAUSE, 1)
  ladePause.nachlauf = 3
  log(INFO, string.format("LADEPAUSE: Laden erkannt (%s) bei Tick %d - angehalten.",
    (d ~= 0 and d ~= 1) and ("Spielzeit sprang um " .. d) or "Pause aufgehoben", t))




  local sp = ladePause.platz
  if sp and sp >= 1 and sp <= 8 then
    core.writeInteger(0x0191D768 + 0x109E74, sp)
    if (core.readInteger(0x0191DE7C + sp * 4) or 0) == 0 then core.writeInteger(0x0191DE10 + sp * 4, 1) end
    local vorbei = core.readInteger(0x0117D500) or 0
    if vorbei ~= 0 and (core.readInteger(0x01FE7D1C) or 0) == 14 then core.writeInteger(0x0117D500, 0) end
    log(INFO, string.format("LADEPAUSE: Platz %d eingetragen, Mensch %s, gameOver %d -> %d", sp,
      tostring(core.readInteger(0x0191DE10 + sp * 4)), vorbei, core.readInteger(0x0117D500) or -1))
  end
end

local function lordWachtTick()
  if lordWacht == nil then return end
  local t = tick()
  local orte = {}
  for nr, l in pairs(lordWacht.lords) do
    local b = 0x0138854C + nr * 1168
    local zust = core.readSmallInteger(b + 0x8C) or 0
    local typ = core.readSmallInteger(b + 0x8E) or -1
    local hp = core.readInteger(b + 0x3C8) or 0
    local x = math.floor((core.readSmallInteger(b + 0xB6) or 0) / 8)
    local y = math.floor((core.readSmallInteger(b + 0xB8) or 0) / 8)
    if not l.tot then table.insert(orte, { nr = nr, sp = l.sp, x = x, y = y, hp = hp }) end

    local z = lordWacht.ziel
    if z and not lordWacht.getroffenWo and not l.tot and t >= l.abTick then
      local zx, zy = core.readSmallInteger(b + 0xC8) or -1, core.readSmallInteger(b + 0xCA) or -1



      local laeuft = (core.readInteger(PAUSE) or 1) == 0
      if laeuft and (zx ~= z[1] or zy ~= z[2]) and t - (l.letzterSatz or -100) >= 10 then
        l.letzterSatz = t
        _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
        pcall(_setDest, UNITS_STATE, nr, z[1], z[2], 0)
        l.gesetzt = l.gesetzt + 1
        if l.gesetzt <= 3 or l.gesetzt % 100 == 0 then
          log(INFO, string.format("LORDWACHT: Tick %d - Ziel fuer Lord %d gesetzt (Nr. %d, KI-Ziel war (%d,%d)).",
            t, nr, l.gesetzt, zx, zy))
        end
      end
      if not l.angekommen and math.max(math.abs(x - z[1]), math.abs(y - z[2])) <= 1 then
        l.angekommen = true
        log(INFO, string.format("LORDWACHT: ANKUNFT Tick %d - Lord %d (Spieler %d) bei (%d,%d), %d Ticks nach Start.",
          t, nr, l.sp, x, y, t - lordWacht.start))
      end
    end
    if hp ~= l.hp and not l.tot then
      if not lordWacht.getroffen then
        lordWacht.getroffen = true
        log(INFO, string.format("LORDWACHT: ERSTER TREFFER Tick %d - Lord %d (Spieler %d) %d -> %d bei (%d,%d), Angreifer Einheit %d.",
          t, nr, l.sp, l.hp, hp, x, y, core.readSmallInteger(b + 0x3AE) or -1))
        if lordWacht.haltTreffer then core.writeInteger(PAUSE, 1) end
      end
      local stufe = (l.max > 0) and math.floor(hp * 10 / l.max) or 0
      if stufe ~= l.stufe then
        log(INFO, string.format("LORDWACHT: Tick %d - Lord %d (Spieler %d) Leben %d (%d Prozent).",
          t, nr, l.sp, hp, (l.max > 0) and math.floor(hp * 100 / l.max) or 0))
        l.stufe = stufe
      end
      l.hp = hp
    end
    if not l.tot and (hp <= 0 or zust == 0 or typ ~= 55) then
      l.tot = true
      log(INFO, string.format("LORDWACHT: LORD TOT Tick %d - Lord %d (Spieler %d), Leben %d, Zustand %d, Typ %d, bei (%d,%d).",
        t, nr, l.sp, hp, zust, typ, x, y))
      if lordWacht.haltTod then core.writeInteger(PAUSE, 1) end
    end
  end
  if #orte == 2 then
    local d = math.max(math.abs(orte[1].x - orte[2].x), math.abs(orte[1].y - orte[2].y))
    if d <= 3 and not lordWacht.getroffenWo then
      lordWacht.getroffenWo = true
      log(INFO, string.format("LORDWACHT: TREFFEN Tick %d - Lord %d bei (%d,%d), Lord %d bei (%d,%d), Abstand %d.",
        t, orte[1].nr, orte[1].x, orte[1].y, orte[2].nr, orte[2].x, orte[2].y, d))
    end
    if t >= lordWacht.naechste then
      lordWacht.naechste = t + lordWacht.alle
      log(INFO, string.format("LORDWACHT Tick %d: Lord %d (%d,%d) %d | Lord %d (%d,%d) %d | Abstand %d",
        t, orte[1].nr, orte[1].x, orte[1].y, orte[1].hp, orte[2].nr, orte[2].x, orte[2].y, orte[2].hp, d))
    end
  end
end

local function einheitWachtTick()
  if einheitWacht == nil then return end
  if (core.readInteger(PAUSE) or 1) ~= 0 then return end
  local t = tick()
  local alle = t >= einheitWacht.naechste
  if alle then einheitWacht.naechste = t + einheitWacht.alle end
  local teile = {}
  for nr, e in pairs(einheitWacht.e) do
    local b = 0x0138854C + nr * 1168
    local zx, zy = core.readSmallInteger(b + 0xC8) or -1, core.readSmallInteger(b + 0xCA) or -1
    local x = math.floor((core.readSmallInteger(b + 0xB6) or 0) / 8)
    local y = math.floor((core.readSmallInteger(b + 0xB8) or 0) / 8)


    local uid = core.readInteger(b + 0x98) or 0
    local leer = (core.readSmallInteger(b + 0x8C) or 0) == 0
    if e.uid ~= nil and (uid ~= e.uid or leer) and not e.weg then
      e.weg = true
      log(INFO, string.format("EW Tick %d: %d WEG (Kennung %d -> %d, Platz %s)", t, nr, e.uid, uid,
        leer and "frei" or "neu belegt"))
    end
    e.uid = e.uid or uid
    if (zx ~= e.zx or zy ~= e.zy) and not e.weg then
      log(INFO, string.format("EW Tick %d: %d Ziel (%s,%s)->(%d,%d) bei (%d,%d)",
        t, nr, tostring(e.zx), tostring(e.zy), zx, zy, x, y))
      e.zx, e.zy = zx, zy
    end
    if alle then table.insert(teile, string.format("%d@(%d,%d)", nr, x, y)) end
  end
  if alle then log(INFO, "EW Orte Tick " .. t .. ": " .. table.concat(teile, " ")) end
end

local function festhaltenTick()
  if next(festhalten) == nil then return end
  if (core.readInteger(PAUSE) or 1) ~= 0 then return end
  local t = tick()
  for nr, f in pairs(festhalten) do
    local b = 0x0138854C + nr * 1168
    if (core.readSmallInteger(b + 0x8C) or 0) == 0 or core.readInteger(b + 0x98) ~= f.uid then
      festhalten[nr] = nil
      IPC.reply(string.format("HALTEN Tick %d: %d ist weg - losgelassen.", t, nr))
    else
      local zx, zy = core.readSmallInteger(b + 0xC8) or -1, core.readSmallInteger(b + 0xCA) or -1
      if (core.readSmallInteger(b + 924) or 0) ~= 0 then


        festhalten[nr] = nil
      elseif (zx ~= f.x or zy ~= f.y) and t - f.letzter >= 10 then
        f.letzter = t
        _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
        pcall(_setDest, UNITS_STATE, nr, f.x, f.y, 0)
        f.gesetzt = f.gesetzt + 1
        if f.gesetzt <= 2 then
          IPC.reply(string.format("HALTEN Tick %d: %d nachgesetzt (Nr. %d, fremdes Ziel war (%d,%d)).", t, nr, f.gesetzt, zx, zy))
        end
      end
    end
  end
end

local function angriffSchlangeTick()
  if #angriffSchlange == 0 and angriffWarten == nil then
    schlangeTakt = nil
    return
  end
  local t = tick()
  if schlangeTakt ~= nil and t < schlangeTakt then
    IPC.reply(string.format("ANGRIFF-Schlange: neue Partie (Tick %d nach %d) - %d alte Befehle verworfen", t, schlangeTakt, #angriffSchlange))
    ANGRIFF_DISPATCH.dropQueue("new_match", t)
    schlangeTakt = nil
    return
  end
  schlangeTakt = t
  if (core.readInteger(PAUSE) or 1) ~= 0 then return end
  if kern ~= nil and kern.sendetakt ~= nil and kern.sendetakt() == t then return end
  local w = angriffWarten
  if w ~= nil then
    local fertig = true
    for _, nr in ipairs(w.einheiten) do
      local u = 0x0138854C + nr * 1168
      if (core.readSmallInteger(u + 0x8C) or 0) ~= 0 and (core.readSmallInteger(u + 672) or 0) == 0
         and core.readSmallInteger(u + 728) ~= w.gruppe then fertig = false; break end
    end
    if not fertig and t - w.tick < 20 then return end
    if not fertig then
      IPC.warn(string.format("ANGRIFF Tick %d: Gruppe %d stand nach 20 Ticks nicht - naechster Befehl trotzdem.", t, w.gruppe))
      local wSet = {}
      for _, nr in ipairs(w.einheiten) do wSet[nr] = true end
      for i = #angriffSchlange, 1, -1 do
        local e = angriffSchlange[i]
        if e._rallyExtend and type(e.einheiten) == "table" then
          local hit = false
          for _, nr in ipairs(e.einheiten) do
            if wSet[nr] then hit = true; break end
          end
          if hit then
            table.remove(angriffSchlange, i)
            IPC.warn(string.format("RALLY_EXTEND Tick %d verworfen: Gruppe %d nach 20 Ticks nicht bestaetigt.", t, w.gruppe))
          end
        end
      end
    end
    angriffWarten = nil
  end
  if #angriffSchlange == 0 then return end
  if platzFest ~= nil and angriffSchlange[1]._als ~= nil and angriffSchlange[1]._als ~= platzFest.sp then
    return
  end
  local a = table.remove(angriffSchlange, 1)
  local gut, err
  if a._rallyExtend then
    gut, err = pcall(alsSpieler, a._als, einzelbefehl, { rallyExtend = a, ausSchlange = true })
  else
    gut, err = pcall(alsSpieler, a._als, einzelbefehl, { angriff = a, ausSchlange = true })
  end
  if not gut then IPC.warn("logik: " .. tostring(err)) end
end

local function zickzackTick()
  local z = zickzack
  if z == nil then return end
  if (core.readInteger(PAUSE) or 1) ~= 0 then return end
  local t = tick()
  if z.letzterTick == t then return end
  z.letzterTick = t
  z.t0 = z.t0 or t
  local i = t - z.t0
  local b = 0x0138854C + z.nr * 1168
  local befohlen = ""
  if i < z.ticks and i % z.alle == 0 then
    local ziel = (math.floor(i / z.alle) % 2 == 0) and z.b or z.a
    _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)
    local ok, r = pcall(_setDest, UNITS_STATE, z.nr, ziel[1], ziel[2], 0)
    befohlen = string.format(" BEFEHL->(%d,%d)=%s", ziel[1], ziel[2], ok and tostring(r) or "Fehler")
  end
  log(INFO, string.format("ZZ %d %d %d %d %d%s", t, core.readSmallInteger(b + 0xB6) or -1,
    core.readSmallInteger(b + 0xB8) or -1, core.readSmallInteger(b + 0xC8) or -1,
    core.readSmallInteger(b + 0xCA) or -1, befohlen))
  if i >= z.ticks then zickzack = nil; log(INFO, "ZICKZACK: fertig.") end
end





local function tickProtokollTick()
  if tickLog == nil then return end
  local t = tick()
  if t == tickLog.letzt then return end
  tickLog.letzt = t
  for _, nr in ipairs(tickLog.nr) do
    local b = 0x0138854C + nr * 1168
    tickLog.zeilen[#tickLog.zeilen + 1] = string.format("%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",
      t, nr, core.readSmallInteger(b + 0x8C) or -1, core.readSmallInteger(b + 704) or -1,
      core.readInteger(b + 688) or -1, core.readInteger(b + 72) or -1, core.readSmallInteger(b + 830) or -1,
      core.readSmallInteger(b + 838) or -1, core.readSmallInteger(b + 924) or -1, core.readSmallInteger(b + 940) or -1,
      core.readInteger(b + 968) or -1, core.readByte(b + 1026) or -1, core.readSmallInteger(b + 1048) or -1,
      math.floor((core.readSmallInteger(b + 0xB6) or 0) / 8), math.floor((core.readSmallInteger(b + 0xB8) or 0) / 8))
  end
  if t >= tickLog.bis then
    local kopf = "tick nr logisch state animzyklus animframe angegriffen ziel zielart suche leben countdown402 f418 x y\n"
    local text = kopf .. table.concat(tickLog.zeilen, "\n")
    if schreibeDateiAtomar(tickLog.datei, text) then
      log(INFO, string.format("TICKPROTOKOLL fertig: %d Zeilen -> %s", #tickLog.zeilen, tickLog.datei))
    end
    tickLog = nil
  end
end


local function platzTick()
  if platzFest == nil and #aufgeschoben == 0 and #aufgeschobeneQuittungen == 0 then
    aufgeschobenTakt = nil
    return
  end
  local ansicht = core.readInteger(0x01FE7D1C)
  if ansicht ~= nil and ansicht ~= 0 and ansicht ~= 14 then
    verwerfeAufgeschoben("Fenster " .. tostring(ansicht))
    return
  end
  local t = tick()
  if aufgeschobenTakt ~= nil and t < aufgeschobenTakt then
    verwerfeAufgeschoben(string.format("neue Partie (Tick %d nach %d)", t, aufgeschobenTakt))
    return
  end
  if platzFest ~= nil then
    platzFest.rest = (platzFest.rest or 1) - 1
    if platzFest.rest > 0 then
      if #aufgeschoben > 0 then
        local behalten = {}
        for _, eintrag in ipairs(aufgeschoben) do
          local alter = (eintrag.erstellt ~= nil) and (t - eintrag.erstellt) or 0
          if alter > AUFGESCHOBEN_LIMITS.maxAlterTakte then
            IPC.warn(string.format(
              "AUFGESCHOBEN abgelaufen (Alter %d > %d Takte): Befehl verworfen.",
              alter, AUFGESCHOBEN_LIMITS.maxAlterTakte))
            quittungFortschritt(eintrag.paket)
          else
            table.insert(behalten, eintrag)
          end
        end
        aufgeschoben = behalten
        if #aufgeschoben == 0 then
          if #aufgeschobeneQuittungen > 0 then
            verwerfeAufgeschoben("abgelaufene Warteschlange")
          end
          aufgeschobenTakt = nil
        end
      end
      return
    end
    core.writeInteger(SLOT_ICH, platzFest.alt)
    platzFest = nil
  end
  if #aufgeschoben == 0 then
    if #aufgeschobeneQuittungen > 0 then
      verwerfeAufgeschoben("leere Warteschlange")
    end
    aufgeschobenTakt = nil
    return
  end
  aufgeschobenTakt = t
  local liste = aufgeschoben
  aufgeschoben = {}
  local blockiert = false
  for _, eintrag in ipairs(liste) do
    local c = eintrag.cmd
    local alter = (eintrag.erstellt ~= nil) and (t - eintrag.erstellt) or 0
    if alter > AUFGESCHOBEN_LIMITS.maxAlterTakte then
      IPC.warn(string.format(
        "AUFGESCHOBEN abgelaufen (Alter %d > %d Takte): Befehl verworfen.",
        alter, AUFGESCHOBEN_LIMITS.maxAlterTakte))
      quittungFortschritt(eintrag.paket)
    else
      local konflikt = type(c) == "table" and c.player ~= nil and platzFest ~= nil
        and tonumber(c.player) ~= platzFest.sp and istSpielbefehl(c)
      if blockiert or konflikt then
        eintrag.versuche = (eintrag.versuche or 0) + 1
        if eintrag.versuche >= AUFGESCHOBEN_LIMITS.maxVersuche then
          IPC.warn(string.format(
            "AUFGESCHOBEN Limit (%d Versuche): Befehl verworfen.",
            eintrag.versuche))
          quittungFortschritt(eintrag.paket)
        elseif #aufgeschoben >= AUFGESCHOBEN_LIMITS.maxTiefe then
          IPC.warn(string.format(
            "AUFGESCHOBEN voll (max %d): Befehl verworfen.",
            AUFGESCHOBEN_LIMITS.maxTiefe))
          quittungFortschritt(eintrag.paket)
        else
          blockiert = true
          table.insert(aufgeschoben, eintrag)
        end
      else
        if type(c) == "table" and c.id ~= nil and erledigt[c.id] then
          quittungFortschritt(eintrag.paket)
        else
          local gut, err
          if type(c) == "table" and c.player ~= nil and c.eigenerPlatz == nil and c.eigenesGefecht == nil then
            gut, err = pcall(alsSpieler, c.player, einzelbefehl, c)
          else
            gut, err = pcall(einzelbefehl, c)
          end
          if not gut then IPC.warn("logik (aufgeschoben): " .. tostring(err)) end
          if type(c) == "table" and c.id ~= nil then merkeErledigt(c.id) end
          quittungFortschritt(eintrag.paket)
        end
      end
    end
  end
  if #aufgeschoben == 0 then aufgeschobenTakt = nil end
end


local eyeModule = nil
local function eyeTick()
  if eyeModule == nil then
    eyeModule = false
    local f = io.open("ucp/villagestudio/eye.lua", "r")
    if not f then return end
    local src = f:read("*a"); f:close()
    local chunk, err = load(src, "eye.lua", "t", _ENV)
    if not chunk then log(WARNING, "eye.lua: " .. tostring(err)); return end
    local ok, mod = pcall(chunk)
    if ok and type(mod) == "table" then eyeModule = mod; log(INFO, "eye.lua loaded") else log(WARNING, "eye.lua: " .. tostring(mod)) end
  end
  if eyeModule then eyeModule.tick() end
end

local function everyTick()
  pcall(eyeTick)
  if kern ~= nil then pcall(kern.takt, tick(), core.readInteger(SLOT_ICH) or 1) end
  IPC.beginBatch()
  pcall(platzTick)
  pcall(ladePauseTick)
  pcall(leereKITick)
  pcall(zickzackTick)
  pcall(tickPauseTick)
  pcall(lordWachtTick)
  pcall(einheitWachtTick)
  pcall(tickProtokollTick)
  pcall(festhaltenTick)
  pcall(angriffSchlangeTick)
  pcall(mauerwachtTick)
  pcall(gebaeudewachtTick)
  pcall(bauwachtTick)
  pcall(autobildTick)
  pcall(fensterWachtTick)
  pcall(ketteTick)
  pcall(regelwachtTick)
  IPC.endBatch()
end

log(INFO, "logik.lua (31.08.2026): + Bauwacht, + Durchreichen an init.lua.")
pcall(IPC.open)

do
  local okA, gutA, textA = pcall(absenderEinbauen)
  log(okA and gutA and INFO or WARNING, "ABSENDER beim Laden: " .. tostring(okA and textA or gutA))


  if KERN_GUARD.optInAktiv() then
    local aktuell = nil
    local fa = io.open("ucp/villagestudio/kern_aktuell.txt", "r")
    if fa then aktuell = (fa:read("*l") or ""):match("^%s*(samurai_kern[%w_]*%.dll)%s*$"); fa:close() end
    local okK, gutK, textK = pcall(kernLaden, aktuell)
    log((okK and gutK) and INFO or WARNING,
      "KERN beim Laden: " .. tostring(okK and textK or gutK) .. (aktuell and " (aus kern_aktuell.txt)" or ""))
  else
    log(INFO, "KERN beim Laden: deaktiviert (kein explizites Opt-in gesetzt)")
  end
end




local function menuTick()
  if platzFest ~= nil or #aufgeschoben > 0 or #aufgeschobeneQuittungen > 0 then
    local ansicht = core.readInteger(0x01FE7D1C)
    if ansicht ~= 14 then
      pcall(verwerfeAufgeschoben, "Menue " .. tostring(ansicht))
    end
  end
  pcall(fensterWachtTick)
  pcall(ketteTick)
end

return {
  menuTick        = menuTick,
  handleCommand   = handleCommand,
  bauwachtStart   = bauwachtStart,
  mauernZaehlen   = mauernZaehlen,
  everyTick       = everyTick,
  mauerwachtStart = mauerwachtStart,
  gebaeudeBericht = gebaeudeBericht,
  mauerDiagnose   = mauerDiagnose,
  ipcFlush        = IPC.flush,
  ipcReply        = IPC.reply,
  baueDrehung     = baueDrehung,
}


