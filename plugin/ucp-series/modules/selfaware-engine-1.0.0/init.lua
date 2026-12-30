-- Selfaware AI Engine UCP 3.0.8 module entry point.
-- Exposes runtime configuration selected by declarative difficulty and personality plugins.
local M = {
  activeConfig = {},
}

function M.enable(self, config)
  M.activeConfig = config or {}
end

function M.disable(self, config)
  M.activeConfig = {}
end

return M
