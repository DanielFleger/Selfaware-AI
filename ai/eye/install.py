"""Install the eye into a game instance: copy eye.lua next to the bridge and hook it into that instance's logik.lua once.

    py -3 ai/eye/install.py            instance from SHC_INSTANZ, default vanilla

Only the chosen instance changes; running it twice changes nothing more."""

import io
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eye_page import game_folder  # noqa: E402

V = os.path.join(game_folder(), "ucp", "villagestudio") + os.sep
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eye.lua")
AOB_SRC = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    os.pardir,
    os.pardir,
    "bridge",
    "villagestudio",
    "aob_addresses.lua",
)

shutil.copy2(SRC, V + "eye.lua")
if os.path.isfile(AOB_SRC):
    shutil.copy2(AOB_SRC, V + "aob_addresses.lua")
p = V + "logik.lua"
s = io.open(p, encoding="utf-8", errors="surrogateescape", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "eyeTick" in s:
    print("hook already there")
else:
    hook = nl.join(
        [
            "-- 21.12.2026 SamurAI eye (Daniel: '2. ja bitte'): ucp/villagestudio/eye.lua, loaded once, writes eye.json every game tick",
            "local eyeModule = nil",
            "local function eyeTick()",
            "  if eyeModule == nil then",
            "    eyeModule = false",
            '    local f = io.open("ucp/villagestudio/eye.lua", "r")',
            "    if not f then return end",
            '    local src = f:read("*a"); f:close()',
            '    local chunk, err = load(src, "eye.lua", "t", _ENV)',
            '    if not chunk then log(WARNING, "eye.lua: " .. tostring(err)); return end',
            "    local ok, mod = pcall(chunk)",
            '    if ok and type(mod) == "table" then eyeModule = mod; log(INFO, "eye.lua loaded") else log(WARNING, "eye.lua: " .. tostring(mod)) end',
            "  end",
            "  if eyeModule then eyeModule.tick() end",
            "end",
            "",
            "local function everyTick()",
            "  pcall(eyeTick)",
        ]
    )
    a = "local function everyTick()"
    assert s.count(a) == 1
    s = s.replace(a, hook, 1)
    io.open(p, "w", encoding="utf-8", errors="surrogateescape", newline="").write(s)
    print("hook added")
