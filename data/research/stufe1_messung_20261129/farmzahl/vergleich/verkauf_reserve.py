import json

from selfaware.tools.analysis import food_economy as E

D = "data/research/stufe1_messung_20261129/"
E.START_DELAY = 360  # time: measured 30.11.2026 17:32 - first apple farmer at tick 560 in the game, the model had 200
for keep in (100, 40, 20, 10):
    E.SELL_ABOVE = keep
    got = []
    for f in ("farmzahl/plan20.json", "farmzahl/plan40.json"):
        p = json.load(open(D + f))
        got.append(E.simulate(p, 110, walk=16)[0])
    print("sell everything above", keep, "-> model 20 / 40 farms:", got)
