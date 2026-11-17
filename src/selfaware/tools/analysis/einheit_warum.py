"""Why did a unit do that? One timeline per own unit from everything a game records (docs/plans/Plan_Befehlsbuch.md).

Daniel 17.11.2026 17:52: "ja bauen solange du damit sicher so etwas sagen kannst sodass wenn mir sowas auffällt ich dir sofort bescheid
geben kann und du genau weißt warum bzw. warum nicht".

Sources of one game, all found from its Lageprotokoll:
  lage_<stamp>.jsonl.gz      state of every unit per lenker round, and the intent of every own unit (module, action, target, reason)
  befehle_<stamp>.jsonl      command book: every command over the channel and every order to the core (telemetry/befehlsbuch.py)
  samurai_kern.log           what the core did with a unit (from the offset the book's header names, until the next core session)

Every change of a unit's walk target or game target between two rounds is classified: explained by a command/order/core action in
between, a reaction of the game itself (the unit was in melee), or UNERKLAERT - then the records do not know why.

Usage (from Tools/Selfaware-AI, PYTHONPATH=src):
  python -m selfaware.tools.analysis.einheit_warum data/research/lage_<stamp>_i2_sp2.jsonl.gz --einheit 215,216
  python -m selfaware.tools.analysis.einheit_warum <lage> --typ 24 --von 8000 --bis 10200
  python -m selfaware.tools.analysis.einheit_warum <lage> --pruefen      (share of unexplained changes over all own units)
"""

import argparse
import gzip
import io
import json
import os
import re
import sys

from selfaware.telemetry import befehlsbuch
from selfaware.telemetry.lageprotokoll import _tabelle, intents_lesen

LAUF_SPRUNG = 3  # a walk target moving by at most this many fields is the game walking on, not a new command (start value)
FERN_R, NAH_R = (
    44,
    10,
)  # enemies in range at a death: shooters up to 44 fields (bow range), melee up to 10 (start values)
FERN_TYPEN = {22, 23, 70, 72, 74, 76}
KERN_ZEILE = re.compile(r"^(\w+) tick (\d+):(.*)$")
KERN_EINHEITEN = re.compile(r"Einheiten \[([\d, ]*)\]")
KERN_EINHEIT = re.compile(r"Einheit (\d+)")


def schach(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def buch_pfad(lage):
    return lage.replace("lage_", "befehle_").replace(".jsonl.gz", ".jsonl")


def lage_lesen(lage, sp=2):
    """[(t, {nr: row} of player sp, all rows)], {t_of_round: {nr: intent}} - intents belong to the previous round (first line)."""
    runden, absichten = [], {}
    with gzip.open(lage, "rt", encoding="utf-8") as f:
        for z in f:
            r = json.loads(z)
            alle = _tabelle(r["einheiten"], 1)
            runden.append((r["t"], {d["nr"]: d for d in alle if d.get("besitzer") == sp}, alle))
            t_i, tab = intents_lesen(r)
            if t_i is not None and tab:
                absichten[t_i] = tab
    return runden, absichten


def kern_lesen(pfad, ab, einheiten=None):
    """[(tick, nr, line)] of the core log from byte ab until the next core session ("leitung tick" after ticks > 100)."""
    out = []
    if not pfad or ab is None or not os.path.exists(pfad):
        return out
    hoechst = 0
    with io.open(pfad, encoding="utf-8", errors="replace") as f:
        f.seek(ab)
        for zeile in f:
            m = KERN_ZEILE.match(zeile.strip())
            if not m:
                continue
            art, tick, rest = m.group(1), int(m.group(2)), m.group(3)
            if art == "leitung" and hoechst > 100 and tick < 100:
                break  # the next game's core session begins
            hoechst = max(hoechst, tick)
            nummern = []
            mm = KERN_EINHEITEN.search(rest)
            if mm:
                nummern = [int(x) for x in mm.group(1).replace(" ", "").split(",") if x]
            else:
                nummern = [int(x) for x in KERN_EINHEIT.findall(rest)[:1]]
            for nr in nummern:
                if einheiten is None or nr in einheiten:
                    out.append((tick, nr, "%s: %s" % (art, rest.strip())))
    return out


def spur_lesen(pfad, ab, einheiten=None):
    """[(tick, nr, text)] of the core's unit track (samurai_spur.log, core 40) from byte ab until the next game ("spur epoche" after data).
    Only observation: it shows what a unit did tick by tick and who hit it - it never explains a change by itself."""
    out = []
    if not pfad or ab is None or not os.path.exists(pfad):
        return out
    daten = False
    with io.open(pfad, encoding="utf-8", errors="replace") as f:
        f.seek(ab)
        for zeile in f:
            w = zeile.split()
            if not w:
                continue
            if w[0] == "spur":
                if daten:
                    break  # the next game begins
                continue
            if not (w[0].isdigit() and len(w) > 2):
                continue
            daten = True
            nr = int(w[1])
            if einheiten is not None and nr not in einheiten:
                continue
            if w[2] == "weg":
                out.append((int(w[0]), nr, "weg (gestorben oder verschwunden)"))
                continue
            treffer = zeile.split("|", 1)[1].strip() if "|" in zeile else ""
            out.append(
                (
                    int(w[0]),
                    nr,
                    "(%s,%s) Zustand %s Spielziel (%s,%s,%s) Lauf (%s,%s) Ladung %s Arbeitsplatz %s Leben %s%s"
                    % (
                        w[4],
                        w[5],
                        w[6],
                        w[7],
                        w[8],
                        w[9],
                        w[10],
                        w[11],
                        w[12],
                        w[13],
                        w[14],
                        (" " + treffer) if treffer else "",
                    ),
                )
            )
    return out


def buch_ereignisse(eintraege, einheiten=None):
    """[(tick or None, nr, kind, text)] from command book lines."""
    out = []
    for e in eintraege:
        if e.get("art") == "kanal":
            t = int(e["t"]) if str(e.get("t", "?")).isdigit() else None
            for nr in e.get("einheiten", []):
                if einheiten is None or nr in einheiten:
                    out.append(
                        (
                            t,
                            nr,
                            "KANAL",
                            "%s %s (von %s)"
                            % (e["befehl"], json.dumps(e["ziel"]), e.get("quelle")),
                        )
                    )
        elif e.get("art") == "ring":
            nr = e.get("nr")
            if einheiten is None or nr in einheiten:
                out.append(
                    (
                        e.get("t"),
                        nr,
                        "RING",
                        "Auftrag %s a=%s b=%s Vorrang %s Auftraggeber %s (von %s)"
                        % (
                            e["auftrag"],
                            e["a"],
                            e["b"],
                            e["vorrang"],
                            e["auftraggeber"],
                            e.get("quelle"),
                        ),
                    )
                )
    return out


def _ziel(d):
    return (d.get("zielart", 0), d.get("zieleinheit", 0), d.get("zielgebaeude", 0))


def gefuehrt(absichten, ereignisse):
    """Units SamurAI leads: any intent of a module or any command/order/core action. Workers walk where the game sends them - their walks
    are not ours to explain."""
    nummern = {nr for tab in absichten.values() for nr in tab}
    return nummern | {nr for _t, nr, _a, _x in ereignisse}


def aenderungen(runden, ereignisse):
    """Every walk-target jump or new game target of an own unit between two rounds, classified. ereignisse: [(tick, nr, kind, text)]
    from book and core (ticks None never explain - they are not placed in time)."""
    je_einheit = {}
    for t, nr, art, text in ereignisse:
        if t is not None:
            je_einheit.setdefault(nr, []).append((t, art, text))
    out = []
    for (t0, a, _), (t1, b, alle1) in zip(runden, runden[1:], strict=False):
        lebend1 = {e["nr"] for e in alle1 if e.get("leben", 1) > 0}
        for nr, neu in b.items():
            alt = a.get(nr)
            if alt is None:
                continue
            was = []
            l0, l1 = (
                (alt.get("laufx", 0), alt.get("laufy", 0)),
                (neu.get("laufx", 0), neu.get("laufy", 0)),
            )
            ort = (neu["x"], neu["y"])
            if schach(l0, l1) > LAUF_SPRUNG and schach(l1, ort) > LAUF_SPRUNG:
                was.append("Laufziel %s -> %s" % (l0, l1))
            if _ziel(neu) != _ziel(alt) and neu.get("zielart", 0):
                was.append("Spielziel %s -> %s" % (_ziel(alt), _ziel(neu)))
            if not was:
                continue
            grund = [(t, art, text) for t, art, text in je_einheit.get(nr, ()) if t0 < t <= t1]
            frueher = [(t, art, text) for t, art, text in je_einheit.get(nr, ()) if t <= t0]
            if grund:
                klasse = "erklaert"
            elif neu.get("nahangreifer", -1) not in (-1, 0) or neu.get("nahziel", -1) not in (
                -1,
                0,
            ):
                klasse = "SPIEL (Nahkampf)"
            elif (
                alt.get("zieleinheit", 0)
                and not neu.get("zieleinheit", 0)
                and alt["zieleinheit"] not in lebend1
            ):
                # the unit's target is gone (dead) - the game clears the target by itself
                klasse = "SPIEL (Ziel tot)"
            elif (
                _ziel(neu) != _ziel(alt)
                and neu.get("zieleinheit", 0)
                and not neu.get("zielgebaeude", 0)
            ):
                # the game picks a shot/attack target by itself (a shooter fires at what comes into range)
                klasse = "SPIEL (eigenes Ziel)"
            elif frueher and _ziel(neu) == _ziel(alt) and neu.get("zielart", 0):
                # same game target as before: the game walks on with an earlier, still running command and re-paths
                klasse = "laufender Befehl"
                grund = frueher[-1:]
            else:
                klasse = "UNERKLAERT"
            out.append(
                {
                    "t0": t0,
                    "t1": t1,
                    "nr": nr,
                    "typ": neu.get("typ"),
                    "was": was,
                    "klasse": klasse,
                    "grund": grund,
                }
            )
    return out


def tod(runden, nr):
    """(round tick of last sight, row, ranged enemies within FERN_R, melee within NAH_R) or None while alive."""
    letzt = None
    for i, (t, eigene, _alle) in enumerate(runden):
        if nr in eigene:
            letzt = (i, t, eigene[nr])
    if letzt is None or letzt[0] == len(runden) - 1:
        return None
    i, t, d = letzt
    ort = (d["x"], d["y"])
    feinde = [
        e
        for e in runden[i][2]
        if e.get("besitzer") not in (0, d.get("besitzer")) and e.get("leben", 1) > 0
    ]
    fern = sum(
        1 for e in feinde if e["typ"] in FERN_TYPEN and schach((e["x"], e["y"]), ort) <= FERN_R
    )
    nah = sum(
        1 for e in feinde if e["typ"] not in FERN_TYPEN and schach((e["x"], e["y"]), ort) <= NAH_R
    )
    return t, d, fern, nah


def zeitleiste(runden, absichten, ereignisse, nr, von=None, bis=None):
    """Text lines: state changes, intents, commands, core actions of unit nr in time order."""
    zeilen = []
    alt = None
    for t, eigene, _ in runden:
        d = eigene.get(nr)
        if d is None or (von is not None and t < von) or (bis is not None and t > bis):
            continue
        stand = (
            d["x"],
            d["y"],
            d.get("leben"),
            d.get("zustand"),
            _ziel(d),
            (d.get("laufx"), d.get("laufy")),
        )
        if stand != alt:
            zeilen.append((t, 0, "LAGE   (%d,%d) Leben %s Zustand %s Spielziel %s Lauf %s" % stand))
            alt = stand
    vorige = None
    for t in sorted(absichten):
        a = absichten[t].get(nr)
        if a is None or (von is not None and t < von) or (bis is not None and t > bis):
            continue
        k = (a.get("owner"), a.get("action"), a.get("target"), a.get("reason"))
        if k != vorige:
            zeilen.append(
                (
                    t,
                    1,
                    "ABSICHT %s %s %s (%s) %s"
                    % (
                        a.get("owner"),
                        a.get("action"),
                        a.get("target"),
                        a.get("reason"),
                        a.get("params", ""),
                    ),
                )
            )
            vorige = k
    for t, n, art, text in ereignisse:
        if n == nr and t is not None and (von is None or t >= von) and (bis is None or t <= bis):
            zeilen.append((t, 2, "%-6s %s" % (art, text)))
    zeilen.sort(key=lambda z: (z[0], z[1]))
    return ["%6d  %s" % (t, text) for t, _k, text in zeilen]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lage")
    ap.add_argument("--einheit", default="")
    ap.add_argument("--typ", type=int)
    ap.add_argument("--von", type=int)
    ap.add_argument("--bis", type=int)
    ap.add_argument("--pruefen", action="store_true")
    a = ap.parse_args(argv)
    buch = buch_pfad(a.lage)
    eintraege = befehlsbuch.read_book(buch) if os.path.exists(buch) else []
    # the first header (lenker start) names the core log offset; a later one (phase 2) only adds the Lageprotokoll
    kopf = {}
    for e in eintraege:
        if e.get("art") == "kopf":
            kopf.update(
                {k: v for k, v in e.items() if v is not None and (k not in kopf or k in ("lage",))}
            )
    if not eintraege:
        print(
            "KEIN Befehlsbuch (%s) - diese Partie lief vor dem 17.11.2026 oder ohne Buch: Befehle je Einheit fehlen"
            % buch
        )
    sp = int(kopf.get("spieler", 2))
    runden, absichten = lage_lesen(a.lage, sp)
    nummern = {int(x) for x in a.einheit.split(",") if x.strip()}
    if a.typ is not None:
        nummern |= {
            nr
            for t, eigene, _ in runden
            for nr, d in eigene.items()
            if d.get("typ") == a.typ
            and (a.von is None or t >= a.von)
            and (a.bis is None or t <= a.bis)
        }
    filt = None if a.pruefen else nummern
    ereignisse = buch_ereignisse(eintraege, filt) + [
        (t, n, "KERN", text)
        for t, n, text in kern_lesen(kopf.get("kern_log"), kopf.get("kern_ab"), filt)
    ]
    alle = aenderungen(runden, ereignisse)
    spur = [] if a.pruefen else spur_lesen(kopf.get("spur_log"), kopf.get("spur_ab"), nummern)
    if not a.pruefen and not spur:
        print("KEINE Spur je Takt (samurai_spur.log, ab Kern 40) - nur ein Bild je Lenker-Runde")
    if a.pruefen:
        unsere = gefuehrt(absichten, ereignisse)
        alle = [c for c in alle if c["nr"] in unsere]
        zahl = {}
        for c in alle:
            zahl[c["klasse"]] = zahl.get(c["klasse"], 0) + 1
        print("Aenderungen von Laufziel/Spielziel eigener Einheiten: %d - %s" % (len(alle), zahl))
        for c in [c for c in alle if c["klasse"] == "UNERKLAERT"][:30]:
            print(
                "  UNERKLAERT Takt %d-%d Einheit %d (Typ %s): %s"
                % (c["t0"], c["t1"], c["nr"], c["typ"], "; ".join(c["was"]))
            )
        return 0
    for nr in sorted(nummern):
        print("== Einheit %d" % nr)
        eigene_spur = [(t, n, "SPUR", text) for t, n, text in spur if n == nr]
        for z in zeitleiste(runden, absichten, ereignisse + eigene_spur, nr, a.von, a.bis):
            print(z)
        for c in alle:
            if (
                c["nr"] == nr
                and (a.von is None or c["t1"] >= a.von)
                and (a.bis is None or c["t0"] <= a.bis)
            ):
                print(
                    "  -> Takt %d-%d %s: %s" % (c["t0"], c["t1"], c["klasse"], "; ".join(c["was"]))
                )
        d = tod(runden, nr)
        if d:
            t, row, fern, nah = d
            print(
                "  TOT nach Takt %d bei (%d,%d), Leben zuletzt %s, Zustand %s; Feinde: %d Schuetzen bis %d Felder, %d Nahkaempfer bis %d"
                % (
                    t,
                    row["x"],
                    row["y"],
                    row.get("leben"),
                    row.get("zustand"),
                    fern,
                    FERN_R,
                    nah,
                    NAH_R,
                )
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
