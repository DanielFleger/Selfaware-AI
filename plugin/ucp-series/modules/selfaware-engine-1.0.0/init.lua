-- Selfaware AI Engine UCP 3.0.8 module entry point (strict _ENV safe).
-- Reads, validates, and applies UCP3 options.yml settings, writes the runtime
-- bridge JSON config for the Stage-A helper runtime, and exposes getConfig()
-- and applyDifficultyPlugin(tier) via UCP3 module exports.
local type = type
local pairs = pairs
local ipairs = ipairs
local tostring = tostring
local tonumber = tonumber
local error = error
local pcall = pcall
local math = math
local string = string
local table = table
local io = io

local DEFAULT_BRIDGE_PATH = "ucp/villagestudio/selfaware_engine_config.json"

local VALID_FAIRNESS = {
  fair_human_strict = true,
  fair_vs_shc_ai = true,
  samurai_daniel_legacy = true,
  handicap_human_apm = true,
}

local WITS_TIERS = {
  casual = {
    wits_tier = "casual",
    decision_cadence_ticks = 80,
    lookahead_depth = 1,
    multitask_squad_cap = 2,
    counter_adaptation_scale = 25,
  },
  standard = {
    wits_tier = "standard",
    decision_cadence_ticks = 40,
    lookahead_depth = 2,
    multitask_squad_cap = 4,
    counter_adaptation_scale = 55,
  },
  tactician = {
    wits_tier = "tactician",
    decision_cadence_ticks = 16,
    lookahead_depth = 3,
    multitask_squad_cap = 8,
    counter_adaptation_scale = 85,
  },
  nemesis = {
    wits_tier = "nemesis",
    decision_cadence_ticks = 4,
    lookahead_depth = 4,
    multitask_squad_cap = 16,
    counter_adaptation_scale = 100,
  },
}

local function extractValue(node)
  if type(node) ~= "table" then
    return node
  end
  if type(node.contents) == "table" then
    if node.contents.value ~= nil then
      return node.contents.value
    end
    if node.contents["suggested-value"] ~= nil then
      return node.contents["suggested-value"]
    end
  end
  if node.value ~= nil then
    return node.value
  end
  return node
end

local function deepCopy(val)
  if type(val) ~= "table" then
    return val
  end
  local out = {}
  for k, v in pairs(val) do
    out[k] = deepCopy(v)
  end
  return out
end

local function clampInt(raw, lo, hi, fallback)
  local n = tonumber(raw)
  if n == nil then
    return fallback
  end
  local i = math.floor(n + 0.5)
  if i < lo then return lo end
  if i > hi then return hi end
  return i
end

local function escapeJsonString(s)
  local escaped = string.gsub(s, "\\", "\\\\")
  escaped = string.gsub(escaped, '"', '\\"')
  escaped = string.gsub(escaped, "\n", "\\n")
  escaped = string.gsub(escaped, "\r", "\\r")
  escaped = string.gsub(escaped, "\t", "\\t")
  return '"' .. escaped .. '"'
end

local function isArray(tbl)
  local count = 0
  for k, _ in pairs(tbl) do
    if type(k) ~= "number" or k < 1 or math.floor(k) ~= k then
      return false
    end
    count = count + 1
  end
  return count > 0 and count == #tbl
end

local function encodeJson(val)
  local t = type(val)
  if val == nil then return "null" end
  if t == "boolean" then return val and "true" or "false" end
  if t == "number" then return tostring(val) end
  if t == "string" then return escapeJsonString(val) end
  if t == "table" then
    if isArray(val) then
      local parts = {}
      for i = 1, #val do
        parts[i] = encodeJson(val[i])
      end
      return "[" .. table.concat(parts, ",") .. "]"
    end
    local keys = {}
    for k, _ in pairs(val) do
      keys[#keys + 1] = tostring(k)
    end
    table.sort(keys)
    local parts = {}
    for i = 1, #keys do
      local k = keys[i]
      local v = val[k]
      if v == nil then v = val[tonumber(k)] end
      parts[#parts + 1] = escapeJsonString(k) .. ":" .. encodeJson(v)
    end
    return "{" .. table.concat(parts, ",") .. "}"
  end
  return escapeJsonString(tostring(val))
end

local function logWarning(msg)
  local okLog, logFn = pcall(function() return log end)
  if okLog and logFn ~= nil then
    local okLvl, warnLvl = pcall(function() return WARNING end)
    local lvl = (okLvl and warnLvl ~= nil) and warnLvl or 2
    pcall(logFn, lvl, msg)
  end
end

local function writeBridgeFile(path, payload)
  if not io or not io.open or not path then
    local err = "io unavailable"
    logWarning("selfaware-engine: cannot write bridge config '" .. tostring(path) .. "': " .. err)
    return false, err
  end
  local ok, fh, openErr = pcall(io.open, path, "wb")
  if not ok or not fh then
    local err = tostring(openErr or fh or "open failed")
    logWarning("selfaware-engine: failed to open bridge config '" .. tostring(path) .. "' (missing directory or permission denied): " .. err)
    return false, err
  end
  fh:write(encodeJson(payload) .. "\n")
  fh:close()
  return true, nil
end

local M = {
  enabled = false,
  bridgeConfigPath = DEFAULT_BRIDGE_PATH,
  activeConfig = {},
  lastWriteOk = false,
  lastWriteError = nil,
}

local function resolveSelf(arg1, arg2, arg3)
  if arg1 == M then
    return arg2, arg3
  end
  return arg1, arg2
end

local function firstNonNil(a, b)
  if a ~= nil then return a end
  return b
end

local function parseBool(raw, fallback)
  if raw == nil then return fallback end
  if type(raw) == "boolean" then return raw end
  if raw == "true" or raw == 1 then return true end
  if raw == "false" or raw == 0 then return false end
  return fallback
end

local function extractPersonalities(raw)
  local out = {}
  if type(raw) ~= "table" then return out end
  for slot, entry in pairs(raw) do
    if type(entry) == "table" then
      out[tostring(slot)] = {
        id = extractValue(entry.id),
        pack_path = extractValue(entry.packPath or entry.pack_path),
        fairness_profile = extractValue(entry.fairnessProfile or entry.fairness_profile),
      }
    end
  end
  return out
end

function M.enable(self, config)
  local cfg = (type(config) == "table") and config or {}
  local fairnessTbl = (type(cfg.fairness) == "table") and cfg.fairness or {}
  local diffTbl = (type(cfg.difficulty) == "table") and cfg.difficulty or {}
  local teleTbl = (type(cfg.telemetry) == "table") and cfg.telemetry or {}
  local balTbl = (type(cfg.balance) == "table") and cfg.balance or {}

  local fairnessProfile = extractValue(cfg.fairness_profile)
  if fairnessProfile == nil then
    fairnessProfile = extractValue(fairnessTbl.profile)
  end
  if fairnessProfile == nil then
    fairnessProfile = "fair_vs_shc_ai"
  end
  if type(fairnessProfile) ~= "string" or not VALID_FAIRNESS[fairnessProfile] then
    error("Invalid fairness_profile: " .. tostring(fairnessProfile))
  end

  local witsTier = extractValue(cfg.wits_tier)
  if witsTier == nil then
    witsTier = extractValue(diffTbl.tier)
  end
  if witsTier == nil then
    witsTier = "standard"
  end
  if type(witsTier) ~= "string" or WITS_TIERS[witsTier] == nil then
    error("Invalid wits_tier: " .. tostring(witsTier))
  end
  local tierDefaults = WITS_TIERS[witsTier]

  local telemetryEnabled = parseBool(
    firstNonNil(extractValue(cfg.telemetry_enabled), extractValue(teleTbl.enabled)),
    true
  )
  local decisionTrace = parseBool(
    firstNonNil(extractValue(cfg.decision_trace), extractValue(teleTbl.decisionTrace)),
    false
  )
  local snapshotInterval = clampInt(
    firstNonNil(extractValue(cfg.snapshot_interval_ticks), extractValue(teleTbl.snapshotIntervalTicks)),
    1, 800, 50
  )
  local balanceAutoProbe = parseBool(
    firstNonNil(extractValue(cfg.balance_auto_probe), extractValue(balTbl.autoProbe)),
    true
  )

  local bridgePath = extractValue(cfg.bridge_config_path)
  if type(bridgePath) == "string" and #bridgePath > 0 then
    M.bridgeConfigPath = bridgePath
  end

  M.activeConfig = {
    enabled = true,
    schema_version = "selfaware-engine-bridge.v1",
    fairness_profile = fairnessProfile,
    wits_tier = witsTier,
    decision_cadence_ticks = clampInt(
      extractValue(diffTbl.decisionCadenceTicks),
      1, 120, tierDefaults.decision_cadence_ticks
    ),
    lookahead_depth = clampInt(
      extractValue(diffTbl.lookaheadDepth),
      1, 4, tierDefaults.lookahead_depth
    ),
    multitask_squad_cap = clampInt(
      extractValue(diffTbl.multitaskSquadCap),
      1, 16, tierDefaults.multitask_squad_cap
    ),
    counter_adaptation_scale = clampInt(
      extractValue(diffTbl.counterAdaptationScale),
      0, 100, tierDefaults.counter_adaptation_scale
    ),
    telemetry_enabled = telemetryEnabled,
    decision_trace = decisionTrace,
    snapshot_interval_ticks = snapshotInterval,
    balance_auto_probe = balanceAutoProbe,
    personalities = extractPersonalities(cfg.personalities),
  }
  M.enabled = true
  local ok, err = writeBridgeFile(M.bridgeConfigPath, M.activeConfig)
  M.lastWriteOk = ok
  M.lastWriteError = err
  local seatsProbe = io and io.open and io.open("ucp/villagestudio/seats.txt", "r") or nil
  if seatsProbe then
    seatsProbe:close()
    M.runtimeHelperAttached = true
  else
    M.runtimeHelperAttached = false
    logWarning("selfaware-engine: Python Selfaware runtime helper is NOT attached " ..
      "(ucp/villagestudio/seats.txt missing). Start `python ai/run.py --attach` " ..
      "for Selfaware-AI personalities to actively control their seats.")
  end
  return deepCopy(M.activeConfig)
end

function M.applyDifficultyPlugin(arg1, arg2, arg3)
  local tier, overrides = resolveSelf(arg1, arg2, arg3)
  if type(tier) ~= "string" or WITS_TIERS[tier] == nil then
    error("Unknown difficulty tier: " .. tostring(tier))
  end
  if not M.enabled then
    M.enable(M, {})
  end
  local defaults = WITS_TIERS[tier]
  local ov = (type(overrides) == "table") and overrides or {}
  M.activeConfig.wits_tier = defaults.wits_tier
  M.activeConfig.decision_cadence_ticks = clampInt(
    extractValue(ov.decisionCadenceTicks or ov.decision_cadence_ticks),
    1, 120, defaults.decision_cadence_ticks
  )
  M.activeConfig.lookahead_depth = clampInt(
    extractValue(ov.lookaheadDepth or ov.lookahead_depth),
    1, 4, defaults.lookahead_depth
  )
  M.activeConfig.multitask_squad_cap = clampInt(
    extractValue(ov.multitaskSquadCap or ov.multitask_squad_cap),
    1, 16, defaults.multitask_squad_cap
  )
  M.activeConfig.counter_adaptation_scale = clampInt(
    extractValue(ov.counterAdaptationScale or ov.counter_adaptation_scale),
    0, 100, defaults.counter_adaptation_scale
  )
  local ok, err = writeBridgeFile(M.bridgeConfigPath, M.activeConfig)
  M.lastWriteOk = ok
  M.lastWriteError = err
  local seatsProbe = io and io.open and io.open("ucp/villagestudio/seats.txt", "r") or nil
  if seatsProbe then
    seatsProbe:close()
    M.runtimeHelperAttached = true
  else
    M.runtimeHelperAttached = false
    logWarning("selfaware-engine: Python Selfaware runtime helper is NOT attached " ..
      "(ucp/villagestudio/seats.txt missing). Start `python ai/run.py --attach` " ..
      "for Selfaware-AI personalities to actively control their seats.")
  end
  return deepCopy(M.activeConfig)
end

function M.getConfig()
  return deepCopy(M.activeConfig)
end

function M.disable(self, config)
  M.enabled = false
  M.activeConfig = {}
  local ok, err = writeBridgeFile(M.bridgeConfigPath, { enabled = false })
  M.lastWriteOk = ok
  M.lastWriteError = err
end

return M
