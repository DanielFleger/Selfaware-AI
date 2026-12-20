"""Wait until the game holds itself (TICKPAUSE: angehalten in the game log after the given log size or now), then print STATUS.
The read rate changes no tick: the game holds itself (rule 29.11. 19:53)."""
import io
import os
import sys
import time

from selfaware.game.ucp import shc

B = shc._kanal()


def warte(ab=None, frist=600.0):  # time: cap only; a 200-tick hold took under 20 s at normal speed (STATUS t=15 -> t=39 in about 2 s)
    ab = os.path.getsize(B.LOG) if ab is None else ab
    t0 = time.time()
    while time.time() - t0 < frist:
        with io.open(B.LOG, encoding="utf-8", errors="replace") as f:
            f.seek(ab)
            if "TICKPAUSE: angehalten" in f.read():
                return True
        time.sleep(0.2)  # time: log read rate only, changes no tick
    return False


if __name__ == "__main__":
    B.PARTNER = True
    B.belege()
    try:
        ok = warte(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
        print("angehalten" if ok else "KEIN HALT", [x for x in shc.senden([{"player": 1, "status": 1}], 3.0, bis="STATUS") if "STATUS" in x][-1])  # time: cap only
    finally:
        B.freigeben()
