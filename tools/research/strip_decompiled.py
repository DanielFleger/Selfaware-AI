"""Strips graphics, animation and sound lines from a Ghidra C dump so the game logic can be read by hand (worker states, 01.12.2026).
Removed: lines that only set gfx/animation/sound/facing fields, local variable declarations, warnings, empty lines.
Kept: every condition, state change, call with logic, timer and resource move. A removed line never holds a state change (checked).

Call: python tools/research/strip_decompiled.py <in.c> <out.c>
"""

import re
import sys

NOISE = re.compile(r"gfxNumber|animationFrame|animationSheetFrameOffset|field_0x30_animRelated|animationSpeed|playSFX|FX_|facingDirection"
                   r"|DirectionAlgorithmState|calculateOrientation|animationCycleNumberHasJustIncremented|ANIM_Frames|^\s*/\*|WARNING|"
                   r"decompilerscript|^\s*(?:undefined\d?|int|uint|short|ushort|byte|char|bool|BOOL|BOOLEnum|UnitStateShort|eSFX|"
                   r"undefined6|longlong|ulonglong)\s+\*?\w+;\s*$")
STATE = re.compile(r"state\.generic\s*=|-0x54\)\s*=")


def main(src, dst):
    kept = dropped = 0
    with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8") as g:
        for line in f:
            if not line.strip():
                continue
            if NOISE.search(line) and not STATE.search(line):
                dropped += 1
                continue
            g.write(line.rstrip() + "\n")
            kept += 1
    print("kept", kept, "dropped", dropped)


if __name__ == "__main__":
    main(*sys.argv[1:])
