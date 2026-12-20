"""Take a menu screenshot over the command channel (read-only), as a partner like shc main."""
from selfaware.game.ucp import shc
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    print(shc.senden([{"bild": "menue"}], 4.0))  # time: cap only, returns on the receipt
finally:
    B.freigeben()
