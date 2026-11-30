import json
import sys

from selfaware.tools.analysis import food_economy as E
from selfaware.tools.analysis import food_model as M

D = "data/research/stufe1_messung_20261129/farmzahl/"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
E.START_DELAY = 360  # time: measured 30.11.2026 17:32 - first apple farmer at tick 560 in the game, the model had 200
plan = json.load(open(D + "plan%d.json" % n))
food, built, hov, log = E.simulate(plan, 110, walk=16)
g = tuple(plan["granary"])
entry = (g[0] + 2, g[1] + 4)
farms = [tuple(f) for f in plan["farms"]]
ready = [b if b is not None else M.END for b in built]
order = sorted(range(len(farms)), key=lambda i: (ready[i], i))
br = E.arrivals(len(farms), hov)
arr = [0] * len(farms)
for r, i in enumerate(order):
    arr[i] = br[r]
dl = []
M.run_farmers(farms, 110, 16, M.END, entry, ready, arrivals=arr, deliveries=dl)
L = [json.loads(x) for x in open(D + "lauf%d/speed_run.jsonl" % n, encoding="utf-8")]
mo = [x for x in L if x["step"] == "month"]
print("tick | GAME food apples gold farms people | MODEL food apples(after sale) gold farms people")
for m in mo:
    t = m["tick"]
    row = next(x for x in log if x["tick"] == t)
    mf = 3 * sum(1 for d in dl if d <= t)
    people = sum(1 for a in br if a <= t)
    print(t, "|", m["food_produced"], m["apples"], m["gold"], m["farms"], m["people"], "|", mf, row["apples"], row["gold"], row["farms"], people)
print("model total", food, "game", [x for x in L if x["step"] == "result"][0]["food_produced"], "hovels model", hov,
      "game hovels", [(x["at"], x["tick"]) for x in L if x["step"] == "hovel"])
