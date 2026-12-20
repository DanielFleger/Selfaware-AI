"""Read-only: building cost table, 5 words per building, one peek per 10 buildings; checks the word count of every answer."""
import json
from selfaware.game.ucp import shc
COSTS = 0x00F98520 + 0x18C7D4  # source: bauen.rs KOSTEN (DAT_BuildingsState + 0x18C7D4); Wissensstand 13ae has a typo 0x011249F4
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    stellen = [(COSTS + 20 * t, 50) for t in range(0, 110, 10)]
    r = shc.lesen(stellen)
finally:
    B.freigeben()
s32 = lambda v: v - (1 << 32) if v >= 1 << 31 else v
words = []
for a, n in stellen:
    assert len(r[a]) == n, (hex(a), len(r[a]))
    words += r[a]
costs = {t: [s32(v) for v in words[5 * t:5 * t + 5]] for t in range(110) if any(words[5 * t:5 * t + 5])}
d = json.load(open("data/research/gold_oase_20261130/werte_takt0.json"))
d["costs"] = costs
json.dump(d, open("data/research/gold_oase_20261130/werte_takt0.json", "w"), indent=1)
print(costs)
