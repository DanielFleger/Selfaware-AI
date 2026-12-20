"""Start castle builder on 'Eine praechtige Oase' (map choice row 0), held at tick 1. Daniel 30.11.2026: "Ja, starten"."""
from selfaware.game.ucp import shc
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    print(shc.castle_builder_start(0))
finally:
    B.freigeben()
