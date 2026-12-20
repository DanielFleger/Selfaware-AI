"""Let the held game run to tick N (argument) and hold there again; then print the status line."""
import sys
from selfaware.game.ucp import shc
n = int(sys.argv[1])
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    a = shc.senden([{"tickpause": {"bei": n}}, {"pause": False}], 60.0, bis="TICKPAUSE: angehalten")  # time: cap only, returns on the hold line
    print([x for x in a if "TICKPAUSE" in x][-1:])
    print([x for x in shc.senden([{"player": 1, "status": 1}], 3.0, bis="STATUS") if "STATUS" in x][-1])  # time: cap only
finally:
    B.freigeben()
