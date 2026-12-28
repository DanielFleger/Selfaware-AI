"""Teach the bridge of a game instance the one thing SamurAI's hands need beyond what it brings along: a walk that goes to the game
as its own move command, like a click, although the bridge leads walks of other places directly (its "laufDirekt").

    py -3 ai/hands/install.py            instance from SHC_INSTANZ, default vanilla

Why. The game puts a man it has raised into its recruit state and leads him home from whatever tile he comes to. The bridge's direct
walk only writes his destination and leaves him a recruit; the game's own move command ends that state, and he stays where he was
sent. Tried in the game on 29.12.2026, an assassin each with her place as the game's own player and on a computer's seat
(DD-Berichte/SAI/belege/2026-12-29_probe-rekrut/BEFUND.txt). So a recruit's walk goes as that command (hands.order, "first").

Only the chosen instance changes; running it twice changes nothing more. The game reads its bridge at its start, so nothing is
written while the game of that folder runs: her starter would take the file for what the game knows. The bridge as it was is kept
beside it once (BEFORE)."""

import io
import os
import sys

MARK = "a.wieKlick"  # what hands.clicks looks for in a bridge
BEFORE = (
    ".before-wieKlick"  # the bridge as it was lies beside it under its name with this behind it
)
ANCHOR = 'if laufDirekt and type(a.lauf) == "table" and heimPlatz ~= nil and ich ~= heimPlatz then'
PIECE = (
    '-- SamurAI (ai/hands/install.py): "wieKlick" in an order to walk - it goes as the game\'s own move command (16 and 17), also'
    " while laufDirekt is on",
    'if laufDirekt and not a.wieKlick and type(a.lauf) == "table" and heimPlatz ~= nil and ich ~= heimPlatz then',
)


def taught(text):
    """The text of a bridge that knows the walk like a click, or None when it knows it already. ValueError when the place it
    belongs to is not there exactly once: then this is another bridge than the one it was written for, and nothing is changed."""
    if MARK in text:
        return None
    if text.count(ANCHOR) != 1:
        raise ValueError(
            "the line of the direct walk stands %d times in this bridge" % text.count(ANCHOR)
        )
    at = text.index(ANCHOR)
    indent = text[text.rfind("\n", 0, at) + 1 : at]
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.replace(ANCHOR, (newline + indent).join(PIECE), 1)


def install(path, runs):
    """Teach the bridge in this file: (exit code, the line for whoever ran it). `runs()` says whether the game of that folder runs."""
    with io.open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        text = f.read()
    try:
        new = taught(text)
    except ValueError as error:
        return (
            1,
            "not changed - this is another bridge than the one the piece was written for (%s): %s"
            % (error, path),
        )
    if new is None:
        return 0, "the bridge knows the walk like a click already: %s" % path
    if runs():
        return (
            1,
            "not changed - close the game first, it reads its bridge only at its start: %s" % path,
        )
    before = path + BEFORE
    if not os.path.exists(before):
        with io.open(before, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(text)
    with io.open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(new)
    return 0, "the bridge was taught the walk like a click: %s (as it was: %s)" % (path, before)


def main():
    repo = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir)
    sys.path.insert(0, os.path.join(repo, "src"))
    from selfaware.game.ucp import shc

    path = os.path.join(shc.game_folder(), "ucp", "villagestudio", "logik.lua")
    code, line = install(path, lambda: shc.game_process_id() is not None)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
