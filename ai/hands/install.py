"""Put the orders she needs and a game's bridge (logik.lua) does not know into it, once: to fill in a moat, all for siege engines, a
recruit's first walk as the game's own move command, and to save the match. Let it forget the orders of long ago, and answer many questions in one line.

    py -3.11 ai/hands/install.py            instance from SHC_INSTANZ, default vanilla

Only the chosen game changes; running it twice changes nothing more. The game has to be closed: the bridge is read at its start.
Without these orders she plays as well, only no castle behind water is opened (ai/brain/sappers.py) and no siege engine is built
(engines.py). Each of them is a click of a human player: the game's command 36 for the men named in "angriff", with the kind of
order and what it goes at.

Without the walk no archer she raises stays where she sends him: the bridge's direct walk only writes his destination and leaves him a
recruit, and the game leads a recruit home from every tile (UpdateArabianArcher, US_RALLYING). The laptop's bridge lacked it until
01.01.2027: 71 archers walked to her towers and back again for 24,000 ticks, 729 orders, and 4 to 12 stood up there
(belege/2026-12-31_augen/probe3_samurai.txt).

The bridge remembers the number of every order, so that one it reads twice is carried out once, and until 02.01.2027 it forgot none. Two
of her in one match had asked it 8,388,605 times by tick 106190; its table had no place left, and for one twice as big the game has no
memory. From then on it carried orders out and acknowledged none, and she thought only every 13,000 ticks
(belege/2027-01-02_partie-samurai-gegen-samurai/bruecke_speicher.txt)."""

import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AFTER = '    elseif type(a.mauer) == "table" then'  # the branch before which ours goes, inside the order "angriff"
KNOWN = 'type(a.zuschuetten) == "table"'
FILL = 7  # source: OpenSHC, UnitInstructionType.hpp line 21: UIT_FILL_MOAT; it takes the tile as x and y (giveTribeAnInstruction)
MOAT = (
    '    elseif type(a.zuschuetten) == "table" then',
    "      -- SamurAI (ai/hands/install.py): slaves fill in a foreign moat - command 36, UIT_FILL_MOAT, tile x, y of the moat",
    "      art, zielNr, zielUid = %d, tonumber(a.zuschuetten[1]) or 0, tonumber(a.zuschuetten[2]) or 0"
    % FILL,
)
# The orders for siege engines: the word in "angriff", the game's kind of order, and what the word names - a building, a unit, a tile
# as x and y, or a tile as its number in the game's list of tiles. source: OpenSHC, UnitInstructionType.hpp, and what each of them
# takes in TribesState::giveTribeAnInstruction (0x00527C80)
ENGINES = (
    (
        "zelt",
        15,
        "building",
    ),  # source: UIT_ASSIGN_ENGINEERS_TO_BUILDING - engineers go into a siege tent and build
    (
        "bemannen",
        16,
        "unit",
    ),  # source: UIT_MAN_SIEGE_EQUIPMENT - engineers man an engine that stands empty
    (
        "verlassen",
        17,
        "unit",
    ),  # source: UIT_EXIT_SIEGE_EQUIPMENT - the crew gets out; it is told to the engine itself
    ("boden", 5, "tile"),  # source: UIT_ATTACK_LAND - shoot at a tile, whatever stands there
    (
        "mauerfeld",
        23,
        "number",
    ),  # source: UIT_ATTACK_WALL - shoot at this tile of a wall, not at one the bridge picks ("mauer")
)
# How the bridge finds what the word names. source: logik.lua, the branches "ziel" and "gebaeude" of the same order, and "feld" in
# its "lagebild"
NAMED = {
    "building": "tonumber(a.{0}) or 0\n      zielUid = core.readInteger(GEBAEUDE + zielNr * G_SCHRITT + 0xEC) or 0",
    "unit": "tonumber(a.{0}) or 0\n      zielUid = core.readInteger(0x0138854C + zielNr * 1168 + 0x98) or 0",
    "tile": "tonumber(a.{0}[1]) or 0\n      zielUid = tonumber(a.{0}[2]) or 0",
    "number": "(core.readInteger(0x023372F8 + (tonumber(a.{0}[2]) or 0) * 12 + 8) or 0) + (tonumber(a.{0}[1]) or 0)",
}


DIRECT = (
    'if laufDirekt and type(a.lauf) == "table"'  # where the bridge takes a walk as a direct one
)
CLICK = (
    'if laufDirekt and not a.wieKlick and type(a.lauf) == "table"'  # source: hands.py, AS_A_CLICK
)

# What the bridge remembers of the orders it has carried out: those of the last two files that came. The same file may be written again and
# again, and one that has grown by an order, too; no file of long ago comes back.
FORGETS = (
    (
        "local erledigt = {}",
        "local erledigt, davor = {}, {}  -- SamurAI (ai/hands/install.py): the last two files, not the whole match",
    ),
    (
        "local ok, fehler, uebersprungen = 0, 0, 0",
        "local ok, fehler, uebersprungen = 0, 0, 0\n  local neu, nummern = {}, false",
    ),
    (
        "c.id ~= nil and erledigt[c.id] then",
        "c.id ~= nil and (erledigt[c.id] or davor[c.id] or neu[c.id]) then\n      neu[c.id], nummern = true, true",
    ),
    (
        "c.id ~= nil then erledigt[c.id] = true end",
        "c.id ~= nil then neu[c.id], nummern = true, true end",
    ),
    (
        "  if ok + fehler > 1 or uebersprungen > 0 then",
        "  if nummern then erledigt, davor = neu, erledigt end\n  if ok + fehler > 1 or uebersprungen > 0 then",
    ),
)

# Everything a list asks for with "kurz" comes back in one line. A line of the log has over a hundred signs before its first word, and in
# the match of 02.01.2027 these questions were 94 of 100 bytes of a log of 1,165 MB (belege/2027-01-02_partie-samurai-gegen-samurai).
LONGEST = 40000  # source: signs in a line; the longest the log of that match holds whole has 41,233
TOGETHER = (
    (
        "local function einzelbefehl(cmd)",
        """-- SamurAI (ai/hands/install.py): what a list asks for with "kurz" is told in one line
local gelesen, zeichen = {}, 0
local function zusammen()
  if #gelesen > 0 then log(INFO, table.concat(gelesen, " ")) end
  gelesen, zeichen = {}, 0
end
local function kurzGelesen(text)
  if zeichen + #text > %d then zusammen() end
  gelesen[#gelesen + 1], zeichen = text, zeichen + #text + 1
end

local function einzelbefehl(cmd)"""
        % LONGEST,
    ),
    (
        '    log(INFO, string.format("PEEK 0x%08X: %s", a, table.concat(zeile, " ")))',
        """    local text = string.format("PEEK 0x%08X: %s", a, table.concat(zeile, " "))
    if cmd.kurz then kurzGelesen(text) else log(INFO, text) end""",
    ),
    (
        "  local ok, fehler, uebersprungen = 0, 0, 0",
        """  local carryOut = einzelbefehl
  local function einzelbefehl(c)
    if not c.kurz then zusammen() end
    return carryOut(c)
  end
  local ok, fehler, uebersprungen = 0, 0, 0""",
    ),
    (
        '  if cmd.id ~= nil then log(INFO, "QUITTUNG "',
        '  zusammen()\n  if cmd.id ~= nil then log(INFO, "QUITTUNG "',
    ),
)


# To save the match under a name, as the button of the save dialog does it (0x004950B0), without the dialog, its voice and its text field:
# whoever plays notices nothing but the moment the game needs for it. Only in a match, and in none over the network - there all
# players save together.
SAVES = "  if cmd.sichern ~= nil then"
BEFORE_SAVES = "  if cmd.dialogJa ~= nil then"  # the branch before which ours goes
SAVE = (
    SAVES + "  -- SamurAI (ai/hands/install.py): save the match, without the dialog",
    '    local name = tostring(cmd.sichern):match("^[%w%.%- ]+$")',
    "    local view, mode = core.readInteger(0x01FE7D1C), core.readInteger(0x0191DD80)",
    '    local ok, err = false, "keine Partie am eigenen Rechner"',
    "    if not name or #name > 32 then  -- source: the text field of the save dialog takes 32 signs",
    '      err = "kein Name"',
    "    elseif (view == 14 or view == 16) and (mode == 0 or mode == 99) then  -- source: eye.lua MATCHES, ALONE",
    '      local file = name .. ".sav"',
    '      file = file .. ("\\0"):rep(4 - #file % 4)',
    "      local at = core.allocate(#file)",
    '      for n = 1, #file, 4 do core.writeInteger(at + n - 1, (("<i4"):unpack(file, n))) end',
    "      ok, err = pcall(function()",
    "        -- source: OpenSHC ResourceManager::resolveResourceFileName(FRT_SAVES, file), FilePackager::writeMapOrSaveFile(sections)",
    "        core.exposeCode(0x00478360, 3, 1)(0x011BF130, 1, at)",
    "        core.exposeCode(0x00474480, 2, 1)(0x00F2B3D0, 0x00B92A58)",
    "      end)",
    "    end",
    '    log(INFO, "GESICHERT " .. tostring(cmd.sichern) .. ": ok=" .. tostring(ok) .. (ok and "" or " - " .. tostring(err)))',
    "    return true",
    "  end",
    "",
)


# Zero-console fast IPC reply channel (#417 / #429): route machine-to-machine replies to ONE persistent open
# file handle (ucp/villagestudio/antwort.log) with one flush per command batch, bypassing Win32 UCP Console stalls
# unless opt-in file ucp/villagestudio/console_ipc.txt exists.
FAST_IPC_MARK = "ucp/villagestudio/antwort.log"
FAST_IPC_HELPER = """-- SamurAI (ai/hands/install.py): zero-console fast IPC reply channel (antwort.log)
local IPC = {
  replyPath = "ucp/villagestudio/antwort.log",
  consoleOptIn = "ucp/villagestudio/console_ipc.txt",
  bufSize = 1 << 16,
  file = nil,
  pending = {},
  pendingN = 0,
  batchDepth = 0,
  mirror = nil,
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
  local payload = table.concat(rawLines, "\\n", 1, count) .. "\\n"
  IPC.pending, IPC.pendingN = {}, 0
  local f = IPC.open()
  if not f then
    if not IPC.consoleEnabled() then
      for i = 1, count do log(INFO, (rawLines[i]:gsub("^%[villagestudio%]: ", "", 1))) end
    end
    return false
  end
  local okW = f:write(payload)
  local okF = okW and (f.flush == nil or f:flush())
  if not (okW and okF) then
    pcall(f.close, f); IPC.file = nil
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
  if IPC.consoleEnabled() then log(INFO, text) end
  local n = IPC.pendingN + 1
  IPC.pendingN, IPC.pending[n] = n, "[villagestudio]: " .. text
  if IPC.batchDepth <= 0 then IPC.flush() end
end
function IPC.warn(line)
  local text = tostring(line)
  log(WARNING, text)
  local n = IPC.pendingN + 1
  IPC.pendingN, IPC.pending[n] = n, "[villagestudio]: " .. text
  if IPC.batchDepth <= 0 then IPC.flush() end
end
function IPC.beginBatch() IPC.batchDepth = IPC.batchDepth + 1 end
function IPC.endBatch()
  if IPC.batchDepth > 0 then IPC.batchDepth = IPC.batchDepth - 1 end
  if IPC.batchDepth <= 0 then IPC.batchDepth = 0; IPC.flush() end
end"""

FAST_IPC_WARN_PREFIXES = (
    '"ABSENDER:',
    '"logik:',
    '"FAIRNESS',
    '"KNOPF:',
)

FAST_IPC_PREFIXES = (
    '"PEEK',
    '"SNAP',
    '"QUITTUNG',
    '"ANGRIFF',
    '"WEGTEST',
    '"PLATZSUCHE',
    '"LAGEBILD',
    '"DISPATCH_RESULT',
    '"LAUFDIREKT',
    '"BAUE',
    '"SPIELBEFEHL',
    '"HALTEN',
    '"KOSTEN',
    '"GEBAEUDE',
    '"GESICHERT',
    '"ROHSTOFFKARTE',
    '"WEGKARTE',
    '"PLATZKARTE',
    '"ABREISSEN',
    '"POKE',
    '"WERBE',
    '"AUFLOESEN',
    '"logik: %d von %d',
    'table.concat(gelesen, " ")',
    "text)",
    "ANGRIFF_DISPATCH.format(",
)


def fast_ipc(bridge):
    """Route machine-to-machine IPC replies in logik.lua to antwort.log with single-flush batching."""
    if FAST_IPC_MARK in bridge:
        return bridge.replace('log(INFO, "GESICHERT ', 'IPC.reply("GESICHERT ')
    anchor = "local function einzelbefehl(cmd)"
    hc = "local function handleCommand(cmd)"
    if bridge.count(anchor) != 1 or bridge.count(hc) != 1:
        raise ValueError("this logik.lua does not handle commands as expected, nothing changed")
    end = "\r\n" if "\r\n" in bridge else "\n"
    helper = FAST_IPC_HELPER.replace("\n", end)
    if "local gelesen, zeichen = {}, 0" in bridge:
        bridge = bridge.replace(
            "local gelesen, zeichen = {}, 0",
            helper + end + "local gelesen, zeichen = {}, 0",
            1,
        )
    else:
        bridge = bridge.replace(anchor, helper + end + end + anchor, 1)
    lines = bridge.split(end)
    updated = []
    for idx, line in enumerate(lines):
        if "log(INFO, " in line and "IPC.consoleEnabled" not in line and "rawLines[i]" not in line:
            nxt = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
            probe = line + " " + nxt
            if any(prefix in probe for prefix in FAST_IPC_PREFIXES):
                line = line.replace("log(INFO, ", "IPC.reply(", 1)
        elif "log(WARNING, " in line and "IPC.warn" not in line:
            nxt = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
            probe = line + " " + nxt
            if any(prefix in probe for prefix in FAST_IPC_WARN_PREFIXES):
                line = line.replace("log(WARNING, ", "IPC.warn(", 1)
        updated.append(line)
    bridge = end.join(updated)
    hc_guard = hc + end + '  if type(cmd) ~= "table" then return end'
    if hc_guard in bridge:
        bridge = bridge.replace(hc_guard, hc_guard + end + "  IPC.beginBatch()", 1)
    else:
        bridge = bridge.replace(hc, hc + end + "  IPC.beginBatch()", 1)
    receipt = '  if cmd.id ~= nil then IPC.reply("QUITTUNG " .. tostring(cmd.id)) end'
    if receipt in bridge:
        bridge = bridge.replace(receipt, receipt + end + "  IPC.endBatch()", 1)
    else:
        bridge = bridge.replace("  zusammen()", "  zusammen()" + end + "  IPC.endBatch()", 1)
    return bridge


def engine_order(word, kind, names):
    """The lines of the bridge for one of ENGINES."""
    return (
        "    elseif a.%s ~= nil then  -- SamurAI (ai/hands/install.py): siege engines" % word,
        *("      art, zielNr = %d, %s" % (kind, NAMED[names].format(word))).split("\n"),
    )


def with_orders(bridge):
    """The bridge's text with every order in it that it did not know."""
    after = with_moat(bridge)
    for word, kind, names in ENGINES:
        if "elseif a.%s ~= nil then" % word not in after:
            after = put(after, engine_order(word, kind, names))
    return with_click(after)


def forgetful(bridge):
    """The bridge's text with a memory for the orders of its last files only."""
    if FORGETS[0][1] in bridge:
        return bridge
    if any(bridge.count(before) != 1 for before, _after in FORGETS):
        raise ValueError("this logik.lua does not remember its orders as expected, nothing changed")
    end = "\r\n" if "\r\n" in bridge else "\n"
    for before, after in FORGETS:
        bridge = bridge.replace(before, after.replace("\n", end))
    return bridge


def in_one_line(bridge):
    """The bridge's text with one line for everything a list asks for with "kurz"."""
    if TOGETHER[0][1].split("\n")[1] in bridge:
        return bridge
    if any(bridge.count(before) != 1 for before, _after in TOGETHER):
        raise ValueError("this logik.lua does not answer questions as expected, nothing changed")
    end = "\r\n" if "\r\n" in bridge else "\n"
    for before, after in TOGETHER:
        bridge = bridge.replace(before, after.replace("\n", end))
    return bridge


def with_click(bridge):
    """The bridge's text with the walk that goes as the game's own move command, also while walks go directly."""
    if CLICK in bridge:
        return bridge
    if bridge.count(DIRECT) != 1:
        raise ValueError("this logik.lua has no direct walk as expected, nothing changed")
    return bridge.replace(DIRECT, CLICK)


def with_save(bridge):
    """The bridge's text with the order to save the match."""
    if SAVES in bridge:
        return bridge
    if bridge.count(BEFORE_SAVES) != 1:
        raise ValueError("this logik.lua has no dialog button as expected, nothing changed")
    end = "\r\n" if "\r\n" in bridge else "\n"
    return bridge.replace(BEFORE_SAVES, end.join(SAVE) + end + BEFORE_SAVES)


def with_moat(bridge):
    """The bridge's text with the order to fill in a moat. A bridge that has it already comes back as it is."""
    return bridge if KNOWN in bridge else put(bridge, MOAT)


def put(bridge, lines):
    """The bridge's text with these lines in the order "angriff"."""
    if bridge.count(AFTER) != 1:
        raise ValueError("this logik.lua has no order 'angriff' as expected, nothing changed")
    end = "\r\n" if "\r\n" in bridge else "\n"
    return bridge.replace(AFTER, end.join(lines) + end + AFTER)


def main(path):
    with io.open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        before = f.read()
    after = fast_ipc(with_save(in_one_line(forgetful(with_orders(before)))))
    if after == before:
        return "the orders are already there"
    with io.open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(after)
    return "orders added"


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location(
        "samurai_eye_page", os.path.join(HERE, os.pardir, "eye", "eye_page.py")
    )
    eye_page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(eye_page)
    print(main(os.path.join(eye_page.game_folder(), "ucp", "villagestudio", "logik.lua")))
    sys.exit(0)
