"""Read-only: all buildings (any owner) and the unit count of the held game."""
import collections
from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    alle = []
    for sp in range(1, 2):
        g = W.buildings(sp) or []
        alle += g
finally:
    B.freigeben()
print(len(alle), collections.Counter((g.get("besitzer"), g.get("typ")) for g in alle))
for g in alle:
    if g.get("typ") in (35, 36, 37, 38, 55, 19, 26, 21, 48, 50, 51, 52, 53):
        print(g)
