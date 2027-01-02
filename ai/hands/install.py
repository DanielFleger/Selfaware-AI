"""Put the orders she needs and a game's bridge (logik.lua) does not know into it, once: to fill in a moat, all for siege engines, and
a recruit's first walk as the game's own move command.

    py -3.11 ai/hands/install.py            instance from SHC_INSTANZ, default vanilla

Only the chosen game changes; running it twice changes nothing more. The game has to be closed: the bridge is read at its start.
Without these orders she plays as well, only no castle behind water is opened (ai/brain/sappers.py) and no siege engine is built
(engines.py). Each of them is a click of a human player: the game's command 36 for the men named in "angriff", with the kind of
order and what it goes at.

Without the walk no archer she raises stays where she sends him: the bridge's direct walk only writes his destination and leaves him a
recruit, and the game leads a recruit home from every tile (UpdateArabianArcher, US_RALLYING). The laptop's bridge lacked it until
01.01.2027: 71 archers walked to her towers and back again for 24,000 ticks, 729 orders, and 4 to 12 stood up there
(belege/2026-12-31_augen/probe3_samurai.txt)."""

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


def with_click(bridge):
    """The bridge's text with the walk that goes as the game's own move command, also while walks go directly."""
    if CLICK in bridge:
        return bridge
    if bridge.count(DIRECT) != 1:
        raise ValueError("this logik.lua has no direct walk as expected, nothing changed")
    return bridge.replace(DIRECT, CLICK)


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
    after = with_orders(before)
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
