




















































local COMMAND_FILE   = "ucp/villagestudio/befehl.json"
local LOGIC_FILE     = "ucp/villagestudio/logik.lua"
local PLAN_FOLDER    = "ucp/villagestudio/aiv/"




local POLL_EVERY     = 1
local SLOT_SIZE      = 0x6D98
local SLOT_PLAYERID  = 0x04
local SLOT_LORDTYPE  = 0x08
local SLOT_ROTATION  = 0x0C
local SLOT_CASTLE    = 0x10
local SLOT_VALID     = 0x14



local function scan(aob, name)
  local a = core.AOBScan(aob, 0x400000)
  if a == nil then
    error(string.format("villagestudio: Signatur '%s' nicht gefunden.", name))
  end
  return a
end


local addrApplyAIV = scan("83 ec 24 8b 44 24 28 69 c0 98 6d 00 00 53", "applyAIV")

local addrTryPlace = scan("53 55 56 8b f1 57 8d 86 58 45 0b 00 50 6a", "tryPlaceAIV")






local addrMenuFrame = scan("81 ec f4 07 00 00 a1 20 42 b9 00 33 c4 89 84 24 f0 07", "renderBltAndFlip")



local addrScreenshot = scan("6a ff 68 b4 9f 59 00 64 a1 00 00 00 00 50 81 ec c0 08", "takeScreenshot")
local WINDOW_DD = 0x00F98338



local addrSetupSkirmish = scan("8b 44 24 04 8b 0d ac 9c fe 01 8d 04 c0 c1 e0 04", "setupSkirmishMode")


local addrGameTick = scan("83 3d 24 e4 91 01 00 56 8b f1 c7 05 5c 29", "processGameTick")



local addrThisRef = scan("8b 03 8b f8 69 ff 98 6d 00 00 83 bf", "aivManagerRef")
local AIV_MANAGER = core.readInteger(addrThisRef + 12) - 0x14


local addrDestroy  = scan("53 8b 5c 24 08 8b c3 69 c0 2c 03 00 00 55 56 8b f1 57", "destroyBuilding")




local BUILDINGS   = 0xF98520
local B_STRIDE    = 0x32C
local B_STATE     = 0xE4
local B_TYPE      = 0xE6
local B_OWNER     = 0xEA
local B_GROUP     = 0x2BC
local RUBBLE_FLAG = 0x1FE7BAC
local TYPE_TABLE  = 0x5B9EA8






local PROTECTED = {
  [10] = "Lager",
  [40] = "Herrenhaus", [41] = "Steinburg", [42] = "Feste",
  [71] = "Bergfriedtuer links", [72] = "Bergfriedtuer rechts", [73] = "Bergfriedtuer",
}

local applyAIV = core.exposeCode(addrApplyAIV, 3, 1)
local tryPlace = core.exposeCode(addrTryPlace, 3, 1)
local destroyBuilding = core.exposeCode(addrDestroy, 2, 1)

local setupSkirmish = core.exposeCode(addrSetupSkirmish, 1, 0)

local takeScreenshot = core.exposeCode(addrScreenshot, 2, 1)



local function slotAddr(slot)
  return AIV_MANAGER + slot * SLOT_SIZE
end







local function findSlotForPlayer(playerID)
  if playerID == nil or playerID == 0 then return nil end
  for slot = 1, 8 do
    if core.readInteger(slotAddr(slot) + SLOT_PLAYERID) == playerID then
      return slot
    end
  end
  return nil
end


local function slotAivIndex(slot)
  return core.readInteger(slotAddr(slot) + SLOT_LORDTYPE) - 2
end


local function dumpSlots()
  for slot = 1, 8 do
    local a = slotAddr(slot)
    local pid  = core.readInteger(a + SLOT_PLAYERID)
    local lord = core.readInteger(a + SLOT_LORDTYPE)
    if pid ~= 0 then
      log(INFO, string.format(
        "  Slot %d: Spieler %d, Lord-Typ %d (aivIndex %d), Burg %d, Zustand %d",
        slot, pid, lord, lord - 2,
        core.readInteger(a + SLOT_CASTLE) + 1,
        core.readInteger(a + SLOT_VALID)))
    end
  end
end



local function reportBuildings(player)
  local count = core.readInteger(BUILDINGS + 8)
  if count == nil or count < 2 or count > 4000 then
    log(WARNING, string.format("villagestudio: Gebaeudeanzahl unplausibel (%s).", tostring(count)))
    return
  end

  local byType, total = {}, 0
  for i = 1, count - 1 do
    local b = BUILDINGS + i * B_STRIDE
    local state = core.readSmallInteger(b + B_STATE)
    if state ~= 0 and state ~= 3 and core.readSmallInteger(b + B_OWNER) == player then
      local t = core.readSmallInteger(b + B_TYPE)
      byType[t] = (byType[t] or 0) + 1
      total = total + 1
    end
  end

  log(INFO, string.format("villagestudio: Bestand Spieler %d - %d Gebaeude:", player, total))
  for t = 0, 109 do
    if byType[t] then
      log(INFO, string.format("   Typ %3d : %3d Stueck%s", t, byType[t],
        PROTECTED[t] and ("  <- geschuetzt (" .. PROTECTED[t] .. ")") or ""))
    end
  end
end



local function razeVillage(player, protect)
  protect = protect or PROTECTED
  local count = core.readInteger(BUILDINGS + 8)
  if count == nil or count < 2 or count > 4000 then
    log(WARNING, string.format("villagestudio: Gebaeudeanzahl unplausibel (%s) - Abriss abgebrochen.", tostring(count)))
    return 0
  end






  local safeGroup = {}
  for i = 1, count - 1 do
    local b = BUILDINGS + i * B_STRIDE
    if core.readSmallInteger(b + B_STATE) ~= 0
       and core.readSmallInteger(b + B_OWNER) == player
       and protect[core.readSmallInteger(b + B_TYPE)] then
      local grp = core.readInteger(b + B_GROUP)
      if grp ~= 0 then safeGroup[grp] = true end
    end
  end



  local torn, spared = 0, 0
  for i = 1, count - 1 do
    local b = BUILDINGS + i * B_STRIDE
    if core.readSmallInteger(b + B_STATE) ~= 0
       and core.readSmallInteger(b + B_OWNER) == player then
      local t   = core.readSmallInteger(b + B_TYPE)
      local grp = core.readInteger(b + B_GROUP)
      if protect[t] or (grp ~= 0 and safeGroup[grp]) then
        spared = spared + 1
      else

        local noRubble = 0
        if core.readInteger(TYPE_TABLE + t * 4) == 0 then noRubble = 1 end
        core.writeInteger(RUBBLE_FLAG, noRubble)
        destroyBuilding(BUILDINGS, i)
        torn = torn + 1
      end
    end
  end

  log(INFO, string.format(
    "villagestudio: Abriss bei Spieler %d - %d Gebaeude weg, %d verschont (Bergfried/Lager und deren Gruppen).",
    player, torn, spared))
  return torn
end







local function swapLive(ai, castle, file, player, strict, raze, protect)


  if raze then razeVillage(player, protect) end


  modules.aivloader:setAIVFileForAI(ai, castle, file)


  local slot = findSlotForPlayer(player)
  if slot == nil then
    log(WARNING, string.format(
      "villagestudio: kein AIV-Slot fuer Spieler %s. Belegte Slots:", tostring(player)))
    dumpSlots()
    return false
  end





  local fit = tryPlace(AIV_MANAGER, slot, castle - 1)
  if fit == nil then
    log(WARNING, "villagestudio: tryPlace lieferte nichts.")
    return false
  end
  if fit > 0x7FFFFFFF then fit = fit - 0x100000000 end

  if fit == -3 then
    log(WARNING, string.format("villagestudio: Datei nicht ladbar: %s", tostring(file)))
    return false
  end






  if fit <= 0 and strict then
    log(WARNING, string.format(
      "villagestudio: Burg %d passt nicht (Code %d) - abgebrochen, weil strict gesetzt ist.", castle, fit))
    return false
  end


  applyAIV(AIV_MANAGER, slot, player)

  if fit > 0 then
    log(INFO, string.format(
      "villagestudio: AIV live getauscht - Spieler %d, Slot %d, KI %s, Burg %d, Passung %d%%.",
      player, slot, tostring(ai), castle, fit))
  else
    log(INFO, string.format(
      "villagestudio: AIV live getauscht - Spieler %d, Slot %d, KI %s, Burg %d (Boden bereits bebaut, Passung %d - trotzdem angewandt).",
      player, slot, tostring(ai), castle, fit))
  end
  return true
end



local lastRaw = nil

local function readCommandFile()
  local f = io.open(COMMAND_FILE, "rb")
  if not f then return nil end
  local raw = f:read("*all")
  f:close()
  return raw
end




local function resolveFile(file)
  if file == nil or file == "" then return file end
  if file:find("/") or file:find("\\") then return file end
  return PLAN_FOLDER .. file
end


local function handleOne(cmd)
  if type(cmd) ~= "table" then
    log(WARNING, "villagestudio: Befehl ist kein Objekt.")
    return false
  end

  local player = cmd.player
  local castle = cmd.castle or 1
  local ai     = cmd.ai
  local file   = resolveFile(cmd.file)

  if player == nil then
    log(WARNING, "villagestudio: 'player' fehlt im Befehl.")
    return false
  end


  if cmd.bericht == true then
    reportBuildings(player)
    return true
  end

  if ai == nil then
    local slot = findSlotForPlayer(player)
    if slot == nil then
      log(WARNING, string.format(
        "villagestudio: Spieler %s hat keinen AIV-Slot. Belegte Slots:", tostring(player)))
      dumpSlots()
      return false
    end
    ai = slotAivIndex(slot)
  end

  local protect = nil
  if type(cmd.schuetze) == "table" then
    protect = {}
    for _, t in ipairs(cmd.schuetze) do protect[t] = "vom Befehl geschuetzt" end
  end

  local ok, err = pcall(swapLive, ai, castle, file, player, cmd.strict == true, cmd.abriss == true, protect)
  if not ok then
    log(WARNING, "villagestudio: " .. tostring(err))
    return false
  end
  return err == true
end


local function activePlayers()
  local out = {}
  for slot = 1, 8 do
    local pid = core.readInteger(slotAddr(slot) + SLOT_PLAYERID)
    if pid ~= 0 then out[#out + 1] = pid end
  end
  return out
end






local function handleCommand(cmd)
  if type(cmd) ~= "table" then return end

  local list = cmd
  if type(cmd.befehle) == "table" then
    list = cmd.befehle
  elseif cmd[1] == nil then
    list = { cmd }
  end

  local done, failed = 0, 0
  for i = 1, #list do
    local c = list[i]
    if type(c) == "table" and (c.player == "alle" or c.player == "all") then
      for _, pid in ipairs(activePlayers()) do
        local copy = {}
        for k, v in pairs(c) do copy[k] = v end
        copy.player = pid
        if handleOne(copy) then done = done + 1 else failed = failed + 1 end
      end
    else
      if handleOne(c) then done = done + 1 else failed = failed + 1 end
    end
  end

  if done + failed > 1 then
    log(INFO, string.format("villagestudio: %d von %d Befehlen ausgefuehrt.", done, done + failed))
  end
end








local VS = {
  core           = core,
  applyAIV       = applyAIV,
  tryPlace       = tryPlace,
  destroyBuilding= destroyBuilding,
  AIV_MANAGER    = AIV_MANAGER,
  BUILDINGS      = BUILDINGS,
  B_STRIDE       = B_STRIDE,
  B_STATE        = B_STATE,
  B_TYPE         = B_TYPE,
  B_OWNER        = B_OWNER,
  B_GROUP        = B_GROUP,
  RUBBLE_FLAG    = RUBBLE_FLAG,
  TYPE_TABLE     = TYPE_TABLE,
  PROTECTED      = PROTECTED,
  SLOT_SIZE      = SLOT_SIZE,
  slotAddr       = slotAddr,
  findSlotForPlayer = findSlotForPlayer,
  slotAivIndex   = slotAivIndex,
  dumpSlots      = dumpSlots,
  razeVillage    = razeVillage,
  reportBuildings= reportBuildings,
  swapLive       = swapLive,
  handleCommand  = handleCommand,
  takeScreenshot = takeScreenshot,
  WINDOW_DD      = WINDOW_DD,
  log            = log,
  setPollEvery   = function(n)
    if type(n) == "number" and n >= 1 then POLL_EVERY = n end
    return POLL_EVERY
  end,
}

local logicRaw, custom = nil, nil

local function checkLogic()
  local f = io.open(LOGIC_FILE, "rb")
  if not f then
    if custom ~= nil then
      custom, logicRaw = nil, nil
      log(INFO, "villagestudio: logik.lua ist weg - wieder eingebaute Fassung.")
    end
    return
  end
  local raw = f:read("*all")
  f:close()
  if raw == logicRaw then return end
  logicRaw = raw

  local chunk, err = load(raw, "logik.lua", "t", _ENV)
  if not chunk then
    logicRaw = nil
    log(WARNING, "villagestudio: logik.lua hat einen Syntaxfehler: " .. tostring(err))
    return
  end
  local ok, res = pcall(chunk, VS)
  if not ok then
    logicRaw = nil
    log(WARNING, "villagestudio: logik.lua lief auf einen Fehler: " .. tostring(res))
    return
  end
  custom = (type(res) == "table") and res or nil
  if custom == nil then logicRaw = nil end
  log(INFO, "villagestudio: logik.lua neu geladen - Aenderung ist sofort aktiv.")
end

local tickCounter = 0
local LOGIC_CHECK_EVERY = 400
local logicCheckCounter = 0

local function onTick()



  if custom ~= nil and type(custom.everyTick) == "function" then
    local ok, err = pcall(custom.everyTick)
    if not ok then
      log(WARNING, "villagestudio: logik.lua everyTick: " .. tostring(err))
      custom = nil
      logicRaw = nil
    end
  end

  tickCounter = tickCounter + 1
  if tickCounter < POLL_EVERY then return end
  tickCounter = 0

  logicCheckCounter = logicCheckCounter + 1
  if logicCheckCounter >= LOGIC_CHECK_EVERY then
    logicCheckCounter = 0
    pcall(checkLogic)
  end

  local raw = readCommandFile()
  if raw == nil or raw == lastRaw then return end
  lastRaw = raw

  local ok, cmd = pcall(json.decode, json, raw)
  if not ok then
    log(WARNING, "villagestudio: befehl.json nicht lesbar: " .. tostring(cmd))
    return
  end

  if type(cmd) == "table" and cmd.reload == true then
    logicCheckCounter = 0
    logicRaw = nil
    pcall(checkLogic)
  end

  if custom ~= nil and type(custom.handleCommand) == "function" then
    local ok2, err2 = pcall(custom.handleCommand, cmd)
    if not ok2 then
      log(WARNING, "villagestudio: logik.lua: " .. tostring(err2))
    end
    return
  end

  handleCommand(cmd)
end



























local IAT_SETWINDOWPOS      = 0x0059E1F4
local IAT_GETFOREGROUNDWND  = 0x0059E208
local ZIEL_X, ZIEL_Y        = 2560, 0

local eigenesFenster = nil
local fensterWachtAn   = true
local fensterWachtAlle = 300
local _setWindowPos    = nil
local _setWindowPosAddr = nil




local WINDOWSTRUKTUR_HWND = 0x00F98338 + 0xAC

local function fensterNachHinten(x, y)
  if eigenesFenster == nil then
    local ausStruktur = core.readInteger(WINDOWSTRUKTUR_HWND)
    local adrGet = core.readInteger(IAT_GETFOREGROUNDWND)
    local imVordergrund = nil
    if adrGet ~= nil and adrGet ~= 0 then
      imVordergrund = core.exposeCode(adrGet, 0, 0)()
    end




    if ausStruktur ~= nil and ausStruktur ~= 0 and ausStruktur == imVordergrund then
      eigenesFenster = ausStruktur
      log(INFO, string.format(
        "FENSTER: Handle 0x%X (Struktur und Vordergrund stimmen ueberein)",
        eigenesFenster))
    else
      log(WARNING, string.format(
        "FENSTER: kein sicheres Handle - Struktur sagt %s, Vordergrund %s. " ..
        "Es wird nichts verschoben; Handle bitte mit { \"fenster\": { \"hwnd\": N } } setzen.",
        tostring(ausStruktur), tostring(imVordergrund)))
      fensterWachtAn = false
      return false
    end
  end











  local adrSet = core.readInteger(IAT_SETWINDOWPOS)
  if adrSet == nil or adrSet == 0 then return false end

  if _setWindowPos == nil or _setWindowPosAddr ~= adrSet then
    _setWindowPos = core.exposeCode(adrSet, 7, 2)
    _setWindowPosAddr = adrSet
  end
  _setWindowPos(eigenesFenster, 1, 0, 0, 0, 0, 0x13)
  return true
end

local function _unbenutzt_alt()
  fensterWachtAn = false
  return true
end

local menuCounter = 0



local fotoWunsch = nil

local function onMenuFrame()

  menuCounter = menuCounter + 1



  if menuCounter == 1 or menuCounter % 600 == 0 then
    local ticks = core.readInteger(0x0117CADC) or -1
    local einh  = core.readInteger(0x01387F38) or -1
    log(INFO, string.format(
      "ZUSTAND (Bild %d): Spielzeit %d Ticks, maxUnitCount %d -> %s",
      menuCounter, ticks, einh,
      ticks > 0 and "Gefecht laeuft" or "KEIN Gefecht"))
  end






















  if menuCounter == 1 then
    local f = io.open("ucp/villagestudio/vorn.txt", "r")
    if f ~= nil then
      f:close()
      fensterWachtAn = false
      log(INFO, "FENSTER: vorn.txt gefunden - das Fenster bleibt, wo es ist.")
    end
  end
  if fensterWachtAn and (menuCounter <= 60 or menuCounter % 300 == 0) then
    pcall(fensterNachHinten)
  end




  if custom ~= nil and type(custom.menuTick) == "function" then
    pcall(custom.menuTick)
  end

  if menuCounter % 20 ~= 0 then return end

  local raw = readCommandFile()
  if raw == nil or raw == lastRaw then return end
  local ok, cmd = pcall(json.decode, json, raw)
  if not ok or type(cmd) ~= "table" then return end


  if cmd.foto ~= nil then
    lastRaw = raw
    fotoWunsch = type(cmd.foto) == "number" and cmd.foto or 1
    log(INFO, string.format("FOTO: vorgemerkt (Nummer %d).", fotoWunsch))
    return
  end









  if cmd.poke ~= nil or cmd.befehle ~= nil
     or cmd.startGold ~= nil or cmd.eigenesGefecht ~= nil or cmd.fenster ~= nil
     or cmd.kette ~= nil or cmd.wo ~= nil or cmd.menue ~= nil
     or cmd.peek ~= nil or cmd.bild ~= nil or cmd.beenden ~= nil
     or cmd.hinten ~= nil or cmd.regel ~= nil or cmd.tausche ~= nil
     or cmd.reload == true then
    lastRaw = raw
    checkLogic()
    if custom ~= nil and type(custom.handleCommand) == "function" then
      local ok3, err3 = pcall(custom.handleCommand, cmd)
      if not ok3 then
        log(WARNING, "MENUE: Befehl lief auf einen Fehler: " .. tostring(err3))
      end
    else
      log(WARNING, "MENUE: logik.lua ist nicht geladen - Befehl verworfen.")
    end
    return
  end

  if type(cmd.gefecht) ~= "number" then return end




  local ticks = core.readInteger(0x0117CADC) or 0
  if ticks > 0 and cmd.trotzdem ~= true then
    log(WARNING, string.format(
      "MENUE: es laeuft bereits ein Gefecht (Tick %d) - Startbefehl ignoriert. " ..
      "Mit \"trotzdem\": true erzwingen.", ticks))
    lastRaw = raw
    return
  end

  lastRaw = raw
  log(INFO, string.format("MENUE: starte Gefechtspfad-Mission %d (Pfadart %s).",
    cmd.gefecht, tostring(core.readInteger(0x01FE9CAC))))
  local ok2, err = pcall(setupSkirmish, cmd.gefecht)
  if not ok2 then
    log(WARNING, "MENUE: Gefechtsstart fehlgeschlagen: " .. tostring(err))
  end
end



local originalGameTick = nil
local originalMenuFrame = nil

return {
  enable = function(self, config)
    if config ~= nil and config.commandFile ~= nil then
      COMMAND_FILE = config.commandFile
    end


    originalGameTick = core.hookCode(function(this)
      local r = originalGameTick(this)
      local ok, err = pcall(onTick)
      if not ok then log(WARNING, "villagestudio: " .. tostring(err)) end
      return r
    end, addrGameTick, 1, 1, 7)




    local okHook, resHook = pcall(function()
      return core.hookCode(function(this, a1)

        if fotoWunsch ~= nil then
          local nr = fotoWunsch
          fotoWunsch = nil
          local okf, errf = pcall(takeScreenshot, WINDOW_DD, nr)
          log(okf and INFO or WARNING, okf
            and string.format("FOTO: takeScreenshot(%d) ausgefuehrt.", nr)
            or ("FOTO fehlgeschlagen: " .. tostring(errf)))
        end
        local r
        if originalMenuFrame ~= nil then r = originalMenuFrame(this, a1) end
        local ok, err = pcall(onMenuFrame)
        if not ok then log(WARNING, "villagestudio Menue: " .. tostring(err)) end
        return r
      end, addrMenuFrame, 2, 1, 6)
    end)
    if okHook then
      originalMenuFrame = resHook
      log(INFO, string.format("Bild-Haken gesetzt auf 0x%X (Gefechtsstart per Datei moeglich).",
        addrMenuFrame))
    else
      log(WARNING, "Menue-Haken konnte NICHT gesetzt werden: " .. tostring(resHook))
    end



    pcall(checkLogic)
    local raw = readCommandFile()
    if raw ~= nil then
      lastRaw = raw
      local ok, cmd = pcall(json.decode, json, raw)
      if ok then
        if custom ~= nil and type(custom.handleCommand) == "function" then
          pcall(custom.handleCommand, cmd)
        else
          pcall(handleCommand, cmd)
        end
      end
    end

    log(INFO, string.format("villagestudio aktiv. AIV-Manager 0x%X, Befehlsdatei '%s'.",
      AIV_MANAGER, COMMAND_FILE))
  end,

  disable = function(self, config)
    log(WARNING, "villagestudio: Abschalten zur Laufzeit nicht unterstuetzt.")
  end,


  swapLive = function(self, ai, castle, file, player, strict, raze)
    return swapLive(ai, castle, file, player, strict, raze)
  end,
  findSlotForPlayer = function(self, player) return findSlotForPlayer(player) end,
  dumpSlots = function(self) return dumpSlots() end,
  razeVillage = function(self, player, protect) return razeVillage(player, protect) end,
  reportBuildings = function(self, player) return reportBuildings(player) end,
}

