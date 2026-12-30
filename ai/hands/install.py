"""Put the order for slaves to fill in a moat into a game's bridge (logik.lua), once.

    py -3.11 ai/hands/install.py            instance from SHC_INSTANZ, default vanilla

Only the chosen game changes; running it twice changes nothing more. The game has to be closed: the bridge is read at its start.
Without this order she plays as well, only no castle behind water is opened (ai/brain/sappers.py)."""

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


def with_moat(bridge):
    """The bridge's text with the order in it. A bridge that has it already comes back as it is."""
    if KNOWN in bridge:
        return bridge
    if bridge.count(AFTER) != 1:
        raise ValueError("this logik.lua has no order 'angriff' as expected, nothing changed")
    end = "\r\n" if "\r\n" in bridge else "\n"
    return bridge.replace(AFTER, end.join(MOAT) + end + AFTER)


def main(path):
    with io.open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        before = f.read()
    after = with_moat(before)
    if after == before:
        return "the order is already there"
    with io.open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(after)
    return "order added"


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location(
        "samurai_eye_page", os.path.join(HERE, os.pardir, "eye", "eye_page.py")
    )
    eye_page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(eye_page)
    print(main(os.path.join(eye_page.game_folder(), "ucp", "villagestudio", "logik.lua")))
    sys.exit(0)
