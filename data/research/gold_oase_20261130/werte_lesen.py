"""Read-only: status line, building cost table and price list from the running game (Wissensstand 13ae addresses)."""
import json
from selfaware.game.ucp import shc
COSTS = 0x011249F4   # source: Wissensstand 13ae, buildingCosts[110], 20 bytes each
PRICES = 0x0117CFD4  # source: Wissensstand 13ae, buyAndSalesPriceArray, (buy, sell) i32 per good
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    z = [x for x in shc.senden([{"player": 1, "status": 1}], 3.0, bis="STATUS") if "STATUS" in x][-1]  # time: cap only
    st = dict(kv.split("=", 1) for kv in z.split("STATUS ", 1)[1].split() if "=" in kv)
    costs = []
    for k in range(0, 110 * 5, 100):
        n = min(100, 110 * 5 - k)
        costs += shc.lesen([(COSTS + 4 * k, n)])[COSTS + 4 * k]
    prices = shc.lesen([(PRICES, 2 * 26)])[PRICES]
finally:
    B.freigeben()
s32 = lambda v: v - (1 << 32) if v >= 1 << 31 else v
out = {"status": st,
       "costs": {t: [s32(v) for v in costs[5 * t:5 * t + 5]] for t in range(110) if any(costs[5 * t:5 * t + 5])},
       "prices": {g: [s32(prices[2 * g]), s32(prices[2 * g + 1])] for g in range(26)}}
json.dump(out, open("data/research/gold_oase_20261130/werte_takt0.json", "w"), indent=1)
print(z)
print("prices", out["prices"])
print("costs", out["costs"])
