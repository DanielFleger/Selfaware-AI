# -*- coding: utf-8 -*-
"""One measured run of the food scenario at top speed (#367). Daniel 29.11.2026 20:24: "je mehr runs desto besser ... ich würde
sagen wir messen erstmal einen run und schauen wie lange es braucht auf höchsttempo".

Not the learning AI: a fixed simple plan (granary, market, 10 apple farms, all at tick 0) only to measure how long one run takes.
- Start: castle_builder_start(row) - held before the first tick.
- Speed: tempo 1000. VillageStudio/doku/Wissensstand.md:2805-2808 (measured): tempo 800-1000 all give 825-827 ticks per second,
  the game computes at most 11 ticks per frame.
- End: two year changes of the game's own year counter 0x0117CAB8 (found 29.11.2026 20:27 in the code of RenderScribeFrame
  0x00433260, read 1181 = the year on screen). The game is held by its own tick pause every month (800 ticks per month,
  Wissensstand.md:1170, measured 29.08.); at each hold: tick, year, month, popularity, people, apples; the market sells apples
  above 100 (Daniel 19:37; command 38 [1, ware], market probe 29.11.).
- Clock: wall time from the first unpause to the end, and ticks per second while running.

Plan variants (Daniel 21:01 "Ja, vier Pläne" - the spread of the score between extreme plans):
- order "near" (default, the 20:29 plan) or "far": the 10 farm spots farthest from the granary on the whole map.
- stagger 0 (default): all farms ordered before the first tick; stagger 1: the first farm at tick 0, then one more farm at each
  monthly hold (one calendar month = the game's own unit, 800 ticks measured) - an extreme probe, not a guess at the best plan.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.food_speed_run <folder> [map_row] [order] [stagger]
"""

import io
import json
import os
import sys
import time

from selfaware.game.ucp import shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W
from selfaware.tools.experiments.apple_tree_probe import trees

SP = 1
TEMPO_TOP = 1000
MONTH_TICKS = 800
YEAR, MONTH = 0x0117CAB8, 0x0117CAB4
# finalResults.finalFoodProduced[player] - the score. UpdateAppleFarmer, right after addResourceToStockpile (0x0055422F):
# 'add [ecx*4 + 0x01A2722C], ebp' (bytes 01 2c 8d 2c 72 a2 01, read 29.11.2026 20:40); UpdateDairyFarmer holds the same address.
# Measured: 252 after the 20:29 run (cross-check 252 + 20 start - 120 sold - 116 stock = 36 eaten, consumption rule ~38), 0 again
# right after castle_builder_start.
FOOD_PRODUCED = 0x01A2722C + 4 * SP
APPLES = 13
FOOD_CAP = 100
GRANARY = ("granary", 80, (190, 336), 4)
MARKET = ("market", 77, (200, 336), 5)
FARM = 72
HOVEL = (54, 4)  # mapper, size (food_costs_probe: hovel 5 wood, measured 29.11.)
WOOD, WOOD_BATCH, WOOD_BATCH_GOLD = (
    2,
    5,
    15,
)  # buyAndSalesPriceArray[2] = (15, 5) per 5, read 29.11.2026 23:1x
KEEP_ROOM, HOVEL_ROOM = 10, 8  # measured 29.11. (keep 10, every hovel 8)
# Retry guard, set by me (not a game rule): at most one game month of one-tick retries (800 ticks, measured 29.08.), so a spot
# that stays blocked cannot hold the game at every tick until the end; giving up is written to the journal.
RETRY_LIMIT = MONTH_TICKS  # time: one calendar month, Wissensstand.md:1170 (measured 29.08.)


VORGABEN = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "..", "configs", "nahrung_vorgaben.json"
)
EAT_PER_TICK = 3  # source: Wissensstand 13ac consumption rule (people x 3 per tick), cross-check 38 vs 36 measured 29.11.
EAT_UNIT = 15000  # source: same rule - one apple per 15000 of the counter
FULL_POPULARITY = (
    10000  # source: popularity 100 is 10000 in the status line (measured 29.11., beliebt=10000)
)


# Takt-Bauer in the Kern (#367, docs/plans/Plan_Takt_Bauer.md; Daniel 30.11.2026 18:04 "bitte so bauen", 18:11 "Ja, in den Kern"):
# the Kern reads stock, gold and the arrival clock every tick and builds, buys wood and sells apples itself - no holds in the run.
KERN_DLL = "samurai_kern_190.dll"  # source: VERSION 190 in crates/samurai-kern/src/lib.rs, built 30.11.2026 21:28 (+ Zustandswechsel der Apfelbauern mit Schalter schritte)
END_TICKS = 19200  # time: two year changes, measured 29.11.2026 20:29 (food_model.END)
# kind -> (mapper, BuildingType, size); types from data/research/enums_einheit_gebaeude.txt (farm 32, granary 19, market 26, hovel 1)
KIND = {
    "farm": (FARM, 32, 10),
    "huette": (HOVEL[0], 1, HOVEL[1]),
    "granary": (GRANARY[1], 19, GRANARY[3]),
    "market": (MARKET[1], 26, MARKET[3]),
}
KERN_FILES = ("kern_bauplan.txt", "kern_bauplan.geladen.txt", "kern_bauen.txt")


def kern_plan_text(reihe, sent, schritte=False):
    """The Kern's plan file (bauen.rs Plan::lesen): one line "mapper typ x y size rotation sent ab" per entry of reihe
    [[kind, x, y, ab], ...] in plan order; sent = indices the run script already sent while the game was held at tick 0.
    schritte (plan key "schritte": true, Daniel 30.11.2026 21:03 "gut dann mache schalter dafür"): the line "schritte 1" turns on the
    farmers' step lines in the Kern (about 30,000 per run with 40 farmers) - for measuring runs only."""
    out = ["# Takt-Bauer plan (#367) - food_speed_run.kern_plan_text", "spieler %d" % SP] + (
        ["schritte 1"] if schritte else []
    )
    for i, (kind, x, y, ab) in enumerate(reihe):
        mapper, typ, size = KIND[kind]
        out.append(
            "%d %d %d %d %d %d %d %d"
            % (mapper, typ, x, y, size, drehwert(mapper), 1 if i in sent else 0, ab)
        )
    return "\n".join(out) + "\n"


def kern_dir():
    return os.path.join(W.B.SPIEL, "ucp", "villagestudio")


def run_kern(folder, row, plan_doc, note):
    """One run with the Takt-Bauer: start, load Kern 182, send the tick-0 entries while held (builds at tick 0 cost no wood, measured
    29.11.), write the plan file, run to the end with ONE hold, read the score and move the Kern's journal into the run folder."""
    reihe = [list(e) for e in plan_doc["reihe"]]
    for (
        name
    ) in KERN_FILES:  # a file of an earlier run must not steer this one: moved into the run folder
        old = os.path.join(kern_dir(), name)
        if os.path.exists(old):
            os.replace(old, os.path.join(folder, "vorher_" + name))
            note(step="moved_old_kern_file", name=name)
    note(step="start", state=shc.castle_builder_start(int(row)))
    answer = W.B.sende(
        {"kern": {"laden": KERN_DLL}}, 3.0, "KERN"
    )  # time: cap only, returns on the KERN line
    note(step="kern", answer=answer)
    if KERN_DLL.split("_")[-1].split(".")[0] not in str(answer):
        note(step="abort", reason="Kern %s not loaded" % KERN_DLL)
        return 2
    note(step="tempo", answer=shc.tempo_setzen(TEMPO_TOP))
    start = [
        i for i, e in enumerate(reihe) if e[3] == 0
    ]  # ab 0 = sent while held at tick 0, like every run before
    for i in start:
        kind, x, y, _ = reihe[i]
        mapper, _, size = KIND[kind]
        shc.senden(
            [
                {
                    "player": SP,
                    "baue": {
                        "mapper": mapper,
                        "x": x,
                        "y": y,
                        "groesse": size,
                        "richtung": drehwert(mapper),
                    },
                }
            ],
            2.0,
        )  # time: cap only, returns on the receipt
    io.open(
        os.path.join(kern_dir(), "kern_bauplan.txt"), "w", encoding="utf-8", newline="\n"
    ).write(kern_plan_text(reihe, set(start), bool(plan_doc.get("schritte"))))
    note(step="plan", entries=len(reihe), sent_at_start=len(start))
    year0 = shc.lesen([(YEAR, 1)])[YEAR][0]
    tick0 = shc.zustand()["tick"]
    t0 = time.time()
    shc.senden(
        [{"tickpause": {"bei": tick0 + END_TICKS}}], 2.0
    )  # time: cap only, returns on the receipt
    size = os.path.getsize(W.B.LOG)
    shc.senden([{"pause": False}], 2.0)  # time: cap only, returns on the receipt
    wait_for_hold(size)
    shc.senden(
        [{"tickpause": "aus"}, {"pause": True}], 2.0
    )  # time: cap only, returns on the receipt
    r = shc.lesen([(YEAR, 1), (FOOD_PRODUCED, 1)])
    tick = shc.zustand()["tick"]
    for name in KERN_FILES[1:]:
        src = os.path.join(kern_dir(), name)
        if os.path.exists(src):
            os.replace(src, os.path.join(folder, name))
    journal = os.path.join(folder, "kern_bauen.txt")
    lines = (
        io.open(journal, encoding="utf-8").read().splitlines() if os.path.exists(journal) else []
    )
    count = {
        k: sum(1 for z in lines if z.startswith(k + " "))
        for k in (
            "bau",
            "steht",
            "abgelehnt",
            "kauf",
            "verkauf",
            "zuzug",
            "uhr_voll",
            "fehler",
            "halt",
        )
    }
    note(
        step="result",
        ticks=tick - tick0,
        wall_s=round(time.time() - t0, 1),
        year0=year0,
        year=r[YEAR][0],
        two_years=r[YEAR][0] == year0 + 2,
        food_produced=r[FOOD_PRODUCED][0],
        journal_lines=len(lines),
        journal=count,
    )
    io.open(os.path.join(folder, "trees_end.json"), "w", encoding="utf-8").write(
        json.dumps(trees(), indent=1)
    )
    return 0


def farm_spots():
    """10x10 farms on a grid north of the keep (keep 175/345), nearest to the granary first; every spot stays inside the map
    (row y holds x from |y-199| to 399-|y-200|, measured 29.11.2026 for the 400x400 map) with a margin."""
    spots = []
    for y in range(250, 330, 12):
        for x in range(150, 262, 12):
            lo, hi = abs(y + 9 - 199) + 6, 399 - abs(y - 200) - 16
            if lo <= x <= hi:
                spots.append((x, y))
    return sorted(spots, key=lambda p: abs(p[0] - 190) + abs(p[1] - 336))


def far_farm_spots():
    """Grid spots over the whole map (same step and margins as farm_spots), farthest from the granary first."""
    spots = []
    for y in range(10, 390, 12):
        for x in range(0, 400, 12):
            lo, hi = abs(y + 9 - 199) + 6, 399 - abs(y - 200) - 16
            if lo <= x <= hi:
                spots.append((x, y))
    return sorted(spots, key=lambda p: -(abs(p[0] - 190) + abs(p[1] - 336)))


def sell_amount(stock):
    """One sell click (getSellResourceAmount 0x00458940, measured 82/82 at 16:58): 0-4 all, 5-49 -> 5, 50-99 -> 10,
    100-199 -> 20, 200+ -> 50."""
    if stock < 5:
        return stock
    return 5 if stock < 50 else 10 if stock < 100 else 20 if stock < 200 else 50


def status():
    z = [x for x in shc.senden([{"player": SP, "status": SP}], 3.0, bis="STATUS") if "STATUS" in x][
        -1
    ]  # time: cap only, returns on the STATUS line
    return dict(kv.split("=", 1) for kv in z.split("STATUS ", 1)[1].split() if "=" in kv)


def wait_for_hold(log_size):
    """The game holds itself (tick pause); this only reads the log for the hold line - the read rate changes no tick."""
    while True:
        with io.open(W.B.LOG, encoding="utf-8", errors="replace") as f:
            f.seek(log_size)
            text = f.read()
        if "TICKPAUSE: angehalten" in text:
            return
        time.sleep(
            0.05
        )  # time: log read rate only; the game holds itself, so this value changes no tick (rule 29.11. 19:53)


def schedule(order="near", stagger="0"):
    """Farm schedule [(tick, (x, y))] for the named variants; "stagger 1" = one more farm at each month hold (tick 800 * k)."""
    if order.endswith(".json"):
        plan = json.load(io.open(order, encoding="utf-8"))
        # by tick only, ties keep the plan order (29.11.2026 23:2x: sorting by x/y built extra farms before the outer half)
        return sorted(((int(t), (int(x), int(y))) for x, y, t in plan["farms"]), key=lambda e: e[0])
    spots = (far_farm_spots() if order == "far" else farm_spots())[:10]
    return [(MONTH_TICKS * k if int(stagger) else 0, xy) for k, xy in enumerate(spots)]


def stores(order):
    """Granary and market for a run: from the plan file ("granary": [x, y], "market": [x, y], Daniel 22:12 "mit allem
    einberechnet"), else the places of every earlier run."""
    g, m = GRANARY, MARKET
    if order.endswith(".json"):
        plan = json.load(io.open(order, encoding="utf-8"))
        if "granary" in plan:
            g = (g[0], g[1], tuple(plan["granary"]), g[3])
        if "market" in plan:
            m = (m[0], m[1], tuple(plan["market"]), m[3])
    return g, m


def standing(buildings, typ, xy):
    """Is a building of type typ of player SP standing at xy (granary 19, market 26, apple farm 32)?"""
    return any(
        g.get("typ") == typ and g.get("besitzer") == SP and (g.get("x"), g.get("y")) == tuple(xy)
        for g in buildings
    )


def farm_standing(buildings, xy):
    """Is an apple farm (type 32) of player SP standing at xy? 'abgesetzt=true' in the log only means the command was sent - on
    29.11.2026 21:42 two of ten farms were sent and never built (lauf_r3)."""
    return any(
        g.get("typ") == 32 and g.get("besitzer") == SP and (g.get("x"), g.get("y")) == tuple(xy)
        for g in buildings
    )


def units_on(units, xy, size=10):
    """Units standing on the footprint of a building at xy (tiles x..x+size-1, y..y+size-1). isBuildingPlacementAllowedAtTile
    0x004F9A60 (spiel_096.txt:1) refuses a human player's building on any tile with a unit that is not a chicken."""
    x0, y0 = xy
    return [u for u in units if x0 <= u["x"] < x0 + size and y0 <= u["y"] < y0 + size]


def lagebild_units():
    """All units of the last lagebild (abzug/lagebild.txt: line 1 'tick N', line 2 the header)."""
    z = io.open(os.path.join(W.B.ABZUG, "lagebild.txt"), encoding="utf-8").read().splitlines()
    head = z[1].split()
    return [dict(zip(head, map(int, r.split()), strict=False)) for r in z[2:] if r.strip()]


def place_check(xy):
    """The game's own placement check for one apple farm spot (logik platzkarte, builds nothing): '+' = allowed."""
    size0 = os.path.getsize(W.B.LOG)
    shc.senden(
        [
            {
                "player": SP,
                "platzkarte": {
                    "spieler": SP,
                    "mapper": FARM,
                    "groesse": 10,
                    "x0": xy[0],
                    "y0": xy[1],
                    "x1": xy[0],
                    "y1": xy[1],
                },
            }
        ],
        2.0,
    )  # time: cap only
    while True:
        with io.open(W.B.LOG, encoding="utf-8", errors="replace") as f:
            f.seek(size0)
            if "PLATZKARTE" in f.read():
                break
        time.sleep(
            0.05
        )  # time: log read rate only, the game is held, so this value changes no tick (rule 29.11. 19:53)
    return (
        io.open(os.path.join(W.B.ABZUG, "platzkarte.txt"), encoding="utf-8").read().splitlines()[1]
    )


def missing_vorgaben(laufart, keys, path=VORGABEN):
    """Whitelist (Daniel 30.11.2026 17:45): every rule a run uses must be marked as allowed for this kind of run in
    configs/nahrung_vorgaben.json; a key without that mark is missing and the run does not start."""
    d = json.load(io.open(path, encoding="utf-8"))["vorgaben"]
    return [k for k in keys if laufart not in d.get(k, {}).get("gilt_fuer", [])]


def keep_for_popularity(people):
    """Daniel 30.11.2026 17:40 "so viel äpfel [verkaufen] dass deine beliebheit bei 100 bleibt": keep what the people eat until the
    next month hold (consumption rule people x 3 per tick, one apple per 15000), sell the rest."""
    return -(-people * EAT_PER_TICK * MONTH_TICKS // EAT_UNIT)


def next_hold(tick, pending, verify=False):
    """The next tick the game holds itself at: the next month end, or an earlier build of the plan; with verify (a build was
    just sent and retry is on) the very next tick, so a refused build is seen and sent again one tick later."""
    month = (tick // MONTH_TICKS + 1) * MONTH_TICKS
    later = [t for t, _ in pending if t > tick]
    return min([month] + later + ([tick + 1] if verify else []))


def main(folder, row="7", order="near", stagger="0", probe="0", retry="0"):
    """order: near | far | a plan file {"farms": [[x, y, tick], ...]} (Daniel 21:11: test groups, intervals, random, two farms).
    probe 1 (Daniel 21:51 "ja klären"): before every later build, the game's placement check and the units on the footprint.
    retry 1 (Daniel 22:00 "ja nachklicken dann nochmal versuchen"): a refused build is sent again on the next tick, like a human
    clicking again, until the farm stands; every attempt and the tick it finally stood go into the journal."""
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "speed_run.jsonl")

    def note(**k):
        k["time"] = time.strftime("%H:%M:%S")
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    plan_doc = json.load(io.open(order, encoding="utf-8")) if order.endswith(".json") else {}
    laufart = plan_doc.get("laufart", "zehn_farmen")
    used = ["karte", "startgueter", "wertung", "dauer", "farmzahl", "verkauf"] + (
        ["nachklicken"] if int(retry) else []
    )
    used += (["holzkauf_abriss"] if plan_doc.get("economy") else []) + (
        ["huetten"] if plan_doc.get("hovels") else []
    )
    kern = bool(plan_doc.get("takt_bauer"))
    if kern:  # the Kern retries, buys wood, places huts and reads every tick
        used += [
            k for k in ("nachklicken", "holzkauf_abriss", "huetten", "lesetakt") if k not in used
        ]
    gaps = missing_vorgaben(laufart, used)
    if gaps:
        note(
            step="abort",
            reason="Vorgabe nicht fuer diesen Lauf erlaubt - Daniel fragen",
            laufart=laufart,
            missing=gaps,
        )
        return 3
    by_popularity = laufart == "farmzahl_frei"
    note(step="vorgaben", laufart=laufart, used=used)
    if kern:
        return run_kern(folder, row, plan_doc, note)
    note(step="start", state=shc.castle_builder_start(int(row)))
    note(step="tempo", answer=shc.tempo_setzen(TEMPO_TOP))
    built = []

    def build(name, mapper, at, size):
        soll = drehwert(mapper)  # B-144
        job = {"mapper": mapper, "x": at[0], "y": at[1], "groesse": size, "richtung": soll}
        shc.senden([{"player": SP, "baue": job}], 2.0)  # time: cap only, returns on the receipt
        built.append((name, at))

    pending = schedule(order, stagger)
    refused = []
    econ = order.endswith(".json") and bool(
        json.load(io.open(order, encoding="utf-8")).get("economy")
    )
    hovel_spots = (
        [tuple(h) for h in json.load(io.open(order, encoding="utf-8")).get("hovels", [])]
        if econ
        else []
    )
    farms_ordered, hovels_ordered = 0, []
    note(step="plan", order=order, stagger=stagger, farms=pending)
    granary, market = stores(order)
    for name, mapper, at, size in (granary, market):
        build(name, mapper, at, size)
    stores_unchecked = [(19, granary[2]), (26, market[2])]
    for _, xy in [e for e in pending if e[0] <= 0]:
        build("apple_farm", FARM, xy, 10)
        farms_ordered += 1
    pending = [e for e in pending if e[0] > 0]
    # A build command runs on the next game tick, so every order is checked at the NEXT hold, never in the tick it was sent
    unchecked = [(0, a, 0) for n, a in built if n == "apple_farm"]

    attempts = {}
    placed = []
    nonlocal_counts = {"farms": 0}

    def check(now):
        standing = W.buildings(SP)
        for t, xy, sent in unchecked:
            n = attempts.get(tuple(xy), 1)
            if not farm_standing(standing, xy):
                nonlocal_counts["farms"] -= 1
                refused.append({"at": xy, "planned": t, "sent": sent, "checked": now, "attempt": n})
                note(step="refused", at=xy, planned=t, sent=sent, checked=now, attempt=n)
                if int(retry) and n < RETRY_LIMIT:
                    attempts[tuple(xy)] = n + 1
                    pending.append((now, xy))  # due at once: sent again in this hold
                    planned_of[tuple(xy)] = planned_of.get(tuple(xy), t)
                elif int(retry):
                    note(
                        step="gave_up",
                        at=xy,
                        planned=planned_of.get(tuple(xy), t),
                        attempts=n,
                        tick=now,
                    )
            elif n > 1:
                placed.append(
                    {
                        "at": xy,
                        "planned": planned_of.get(tuple(xy), t),
                        "stood_by": now,
                        "attempts": n,
                    }
                )
                note(
                    step="placed_after_retry",
                    at=xy,
                    planned=planned_of.get(tuple(xy), t),
                    stood_by=now,
                    attempts=n,
                )
        unchecked.clear()

    planned_of = {}

    def econ_build(now):
        """Daniel 23:10 "Farmzahl frei": build the due farms in plan order while gold and wood (status line) pay for them, buying
        wood (command 38 [0, 2]) and setting a hovel when the next farm needs a worker beyond the room."""
        nonlocal pending
        st = status()
        gold, wood = int(st.get("gold", 0)), int(st.get("holz", 0))
        for t, xy in [e for e in pending if e[0] <= now]:
            n_farms = farms_ordered + nonlocal_counts["farms"]
            need_hovel = n_farms >= KEEP_ROOM + HOVEL_ROOM * len(hovels_ordered)
            w = 3 + (5 if need_hovel else 0)
            batches = max(0, -(-(w - wood) // WOOD_BATCH))
            cost = 15 + batches * WOOD_BATCH_GOLD
            if gold < cost or (need_hovel and not hovel_spots):
                break
            if batches:
                shc.senden(
                    [
                        {"player": SP, "spielbefehl": {"nr": 38, "werte": [0, WOOD]}}
                        for _ in range(batches)
                    ],
                    2.0,
                )  # time: cap only
                note(step="buy_wood", batches=batches, tick=now)
            wood += batches * WOOD_BATCH
            gold -= batches * WOOD_BATCH_GOLD
            if need_hovel:
                h = hovel_spots.pop(0)
                build("hovel", HOVEL[0], h, HOVEL[1])
                hovels_ordered.append((h, now))
                wood -= 5
                note(step="hovel", at=h, tick=now)
            build("apple_farm", FARM, xy, 10)
            wood -= 3
            gold -= 15
            nonlocal_counts["farms"] += 1
            note(step="build_econ", at=xy, planned=t, tick=now, gold_left=gold, wood_left=wood)
            unchecked.append((t, xy, now))
            pending.remove((t, xy))

    note(step="ordered", buildings=built, later=pending)
    year0 = shc.lesen([(YEAR, 1)])[YEAR][0]
    t0, tick = time.time(), shc.zustand()["tick"]
    tick0 = tick
    running = 0.0
    while True:
        hold = next_hold(tick, pending, verify=bool(unchecked) and bool(int(retry)))
        shc.senden([{"tickpause": {"bei": hold}}], 2.0)  # time: cap only, returns on the receipt
        size = os.path.getsize(W.B.LOG)
        t_run = time.time()
        shc.senden([{"pause": False}], 2.0)  # time: cap only, returns on the receipt
        wait_for_hold(size)
        running += time.time() - t_run
        tick = shc.zustand()["tick"]
        if stores_unchecked:
            present = W.buildings(SP)
            missing = [xy for typ, xy in stores_unchecked if not standing(present, typ, xy)]
            stores_unchecked = []
            if missing:
                note(step="abort", reason="granary or market not built", missing=missing, tick=tick)
                shc.senden(
                    [{"tickpause": "aus"}, {"pause": True}], 2.0
                )  # time: cap only, returns on the receipt
                return 2
        if unchecked:
            check(tick)
            pending.sort(key=lambda e: e[0])
        due = [e for e in pending if e[0] <= tick]
        if due and int(probe):
            W.buildings(SP)  # writes lagebild.txt (units) as well
            units = lagebild_units()
            for _, xy in due:
                on = units_on(units, xy)
                note(
                    step="probe",
                    at=xy,
                    tick=tick,
                    check=place_check(xy),
                    units=[{k: u[k] for k in ("nr", "typ", "x", "y", "zustand")} for u in on],
                )
        if not econ:
            for t, xy in due:
                build("apple_farm", FARM, xy, 10)
                note(step="build_later", at=xy, planned=t, tick=tick)
                unchecked.append((t, xy, tick))
            pending = [e for e in pending if e[0] > tick]
        if tick % MONTH_TICKS:
            if econ:
                econ_build(tick)
            continue
        r = shc.lesen([(YEAR, 1), (MONTH, 1), (FOOD_PRODUCED, 1)])
        s = status()
        own = [g["typ"] for g in W.buildings(SP) if g.get("besitzer") == SP]
        note(
            step="month",
            tick=tick,
            year=r[YEAR][0],
            month=r[MONTH][0],
            food_produced=r[FOOD_PRODUCED][0],
            popularity=s.get("beliebt"),
            people=s.get("leute"),
            apples=s.get("apfel"),
            gold=s.get("gold"),
            farms=own.count(32),
            granaries=own.count(19),
            markets=own.count(26),
        )
        apples = int(s.get("apfel", 0))
        if int(s.get("beliebt", FULL_POPULARITY)) < FULL_POPULARITY:
            note(
                step="popularity_below_100",
                tick=tick,
                popularity=s.get("beliebt"),
                apples=apples,
                people=s.get("leute"),
            )
        keep = keep_for_popularity(int(s.get("leute", 0))) if by_popularity else FOOD_CAP
        clicks, stock = 0, apples
        while stock > keep and stock - sell_amount(stock) >= keep:
            stock -= sell_amount(stock)
            clicks += 1
        if clicks:
            shc.senden(
                [
                    {"player": SP, "spielbefehl": {"nr": 38, "werte": [1, APPLES]}}
                    for _ in range(clicks)
                ],
                2.0,
            )  # time: cap only
            note(step="sell", apples=apples, clicks=clicks, expected_after=stock)
        if r[YEAR][0] >= year0 + 2:
            break
        if econ:
            econ_build(tick)  # after the sale: the gold of this hold is there
    shc.senden(
        [{"tickpause": "aus"}, {"pause": True}], 2.0
    )  # time: cap only, returns on the receipt
    if unchecked:
        check(shc.zustand()["tick"])
    total = time.time() - t0
    ticks = shc.zustand()["tick"] - tick0
    note(
        step="result",
        ticks=ticks,
        wall_s=round(total, 1),
        running_s=round(running, 1),
        ticks_per_s_running=round(ticks / running, 1) if running else None,
        year0=year0,
        food_produced=shc.lesen([(FOOD_PRODUCED, 1)])[FOOD_PRODUCED][0],
        refused=refused,
        placed_after_retry=placed,
    )
    # Plan step 1 (Daniel 20:55): every living tree at the end - rng1 is fixed at planting, so two runs of the same plan can be
    # compared tree by tree (same rng1 = same random draw).
    io.open(os.path.join(folder, "trees_end.json"), "w", encoding="utf-8").write(
        json.dumps(trees(), indent=1)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
