"""Fehler-Auge: what a spectator sees, as numbers after every game (docs/plans/Plan_Fehler_Auge.md).

Daniel 22.11.2026 15:30 "du musst einfach noch mehr sehen ... Einheiten stehen rum, abschaetzung was guter trade ist ist immer noch zu
schlecht"; 15:33 "1. schreib einfach die komplette wartezeit auf ohne besteimmte zahl, dann gehe ich ueber alle zahlen und schaue was
normale ist und dann ziehe nwir erst die linie ... Aber dafuer ja die begruendungen die stehen sollten 2. ja 3. ja".

Three parts, read only from records that every game already writes:
  1. wartezeiten  - every stretch an own fighter stood (or walked without changing its field), with no minimum length, and the reason
                    the core gave (its group's line at the start of the stretch, and the last one up to its end)
  2. truppen      - per troop from "verteilt" to its end: members, life lost, dead and their gold price, target fell, prediction vs measured
  3. fehlerarten  - counts over 1 and 2 for the report (fehler_auge_bericht.py)

Inputs: the game's section of samurai_spur.log (from the last "spur epoche" line on), the core log section, optionally the game's
Lageprotokoll (building type per number) and a values file gruppe_werte_<art>.txt (gold prices, building plan values).

Call (PYTHONPATH=src):
  python -m selfaware.tools.analysis.fehler_auge <spur> <kernlog> [lage=<lage.jsonl.gz>] [werte=<gruppe_werte_24.txt>]
         [aus=<ordner>] [name=<lauf88>] [spieler=2] [bis=<takt des spielendes>]
"""

import bisect
import collections
import csv
import gzip
import json
import os
import re
import sys

# Own fighters whose standing we judge (unit types, enums_einheit_gebaeude.txt): bows, crossbow, melee, slave, sling, assassin, horse
# archer, swords, fire thrower - workers and the lord are not fighters
KAEMPFER = {22, 23, 24, 25, 26, 27, 28, 70, 71, 72, 73, 74, 75, 76}
# Ranged fighters shoot from where they stand: a target without a fight state means shooting, not waiting. A melee unit with a target
# that does not walk or fight stands - it counts as waiting (Lauf 88: assassins in state 1 with a target, 64 lines)
FERN = {22, 23, 70, 72, 74, 76}
# Game states (crates/samurai-kern/src/haende.rs): 101 walks, 106 fights a unit, 107 attacks a building
LAEUFT, KAMPF_EINHEIT, KAMPF_GEBAEUDE = 101, 106, 107

RX_KERN = re.compile(r"^(\w+) tick (\d+):\s*(.*)$")
RX_TAG = re.compile(r"\[(Art \d+(?: Truppe -?\d+)?)\]\s*$")  # Kern 120: Abwehr-Truppen negativ
RX_EINHEIT = re.compile(r"Einheit (\d+)")
RX_LISTE = re.compile(r"(?:Einheiten|Mitglieder) \[([\d, ]*)\]")
RX_AUFTRAG = re.compile(r"Einheit (\d+) -> Auftrag \{ art: (\d+), a: (-?\d+), b: (-?\d+) \}")
RX_VERTEILT = re.compile(
    r"^verteilt: Ziel (-?\d+) \(Schutz (\d+) Schuetzen\) - (\d+) Mitglieder \[([\d, ]*)\]: (.*) \[Art (\d+)\]$"
)
RX_FAELLT = re.compile(r"faellt (?:nach (\d+) Takten|NIE \(Gruppe tot\)), Rest-Leben (-?\d+)")
RX_SCHADEN = re.compile(r"Schaden (\d+), danach")


# ---------------------------------------------------------------------------------------------------------------- reading the records


def spur_lesen(zeilen, spieler=2):
    """Rows of the game section (after the last epoch line): {uid: [row]} for own fighters, {uid: weg_takt}, {nr: [(takt, uid)]}, end tick.
    A row: dict t, nr, typ, x, y, zustand, zieleinheit, zielgebaeude, leben, nahziel."""
    start = 0
    for i, z in enumerate(zeilen):
        if z.startswith("spur epoche"):
            start = i + 1
    reihen, weg, nummern, ende = collections.defaultdict(list), {}, collections.defaultdict(list), 0
    uid_von_nr = {}
    for z in zeilen[start:]:
        t = z.split("|")[0].split()
        if len(t) < 3 or not t[0].isdigit():
            continue
        takt = int(t[0])
        ende = max(ende, takt)
        if t[2] == "weg":
            # "T nr weg seit S uid U (...)": the core writes it spur::WEG_NACH ticks after the unit left the list - it is gone since S
            m = re.search(r"uid (-?\d+)", z)
            u = int(m.group(1)) if m else uid_von_nr.get(t[1])
            s = re.search(r"weg seit (\d+)", z)
            if u is not None and u not in weg:
                weg[u] = int(s.group(1)) if s else takt
            continue
        if len(t) < 18:
            continue
        try:
            w = [int(x) for x in t[:18]]
        except ValueError:
            continue
        nr, besitzer, typ, uid = w[1], w[2], w[3], w[17]
        uid_von_nr[t[1]] = uid
        if besitzer != spieler or typ not in KAEMPFER:
            continue
        if not nummern[nr] or nummern[nr][-1][1] != uid:
            nummern[nr].append((takt, uid))
        reihen[uid].append(
            {
                "t": takt,
                "nr": nr,
                "typ": typ,
                "x": w[4],
                "y": w[5],
                "zustand": w[6],
                "zieleinheit": w[8],
                "zielgebaeude": w[9],
                "leben": w[14],
                "nahziel": w[15],
            }
        )
    return reihen, weg, nummern, ende


class KernProtokoll:
    """Core log lines indexed per unit number and per group tag ("Art 24" or "Art 24 Truppe 53")."""

    def __init__(self, zeilen):
        self.je_einheit = collections.defaultdict(list)  # nr -> [(takt, tag, text)]
        self.auftraege = collections.defaultdict(list)  # nr -> [(takt, text)]
        self.je_gruppe = collections.defaultdict(
            list
        )  # tag -> [(takt, text, named units)] without order lines
        self.zeilen = []  # [(takt, quelle, text)] of the group module
        kontext = (None, None)  # (tick, tag) of the last tagged group line
        for z in zeilen:
            m = RX_KERN.match(z.rstrip("\n"))
            if not m:
                continue
            quelle, takt, text = m.group(1), int(m.group(2)), m.group(3)
            tm = RX_TAG.search(text)
            tag = tm.group(1) if tm else None
            if quelle == "gruppe":
                if tag:
                    kontext = (takt, tag)
                elif kontext[0] == takt:
                    # the core writes a group's lines together: "Plan neu ... [Art 24]" and right after it, untagged, the orders
                    # "Einheit N -> Auftrag" of that plan - they belong to the group of the tagged line in the same tick
                    tag = kontext[1]
            nummern = {int(n) for n in RX_EINHEIT.findall(text)}
            for liste in RX_LISTE.findall(text):
                nummern |= {int(n) for n in liste.replace(" ", "").split(",") if n}
            for nr in nummern:
                self.je_einheit[nr].append((takt, tag, text))
            a = RX_AUFTRAG.search(text)
            if a:
                self.auftraege[int(a.group(1))].append((takt, text))
            elif tag and quelle == "gruppe":
                self.je_gruppe[tag].append((takt, text, frozenset(nummern)))
            if quelle == "gruppe":
                self.zeilen.append((takt, quelle, text))
        for d in (self.je_einheit, self.auftraege, self.je_gruppe):
            for v in d.values():
                v.sort(key=lambda x: x[0])

    @staticmethod
    def _letzte(liste, bis):
        i = bisect.bisect_right([x[0] for x in liste], bis)
        return liste[i - 1] if i else None

    def gruppe(self, nr, bis):
        """Tag of the last line naming unit nr up to tick bis that carries a group tag."""
        for takt, tag, _ in reversed(self.je_einheit.get(nr, [])):
            if takt <= bis and tag:
                return tag
        return None

    def befehl(self, nr, bis):
        x = self._letzte(self.auftraege.get(nr, []), bis)
        return (x[0], x[1]) if x else None

    def grund(self, tag, von, bis, nr=None):
        """Why the unit waited: the group's line at the start (last one up to von, else the first during the wait), the last line up to
        bis, and how many lines the group wrote during [von, bis]. None when the group never wrote a line up to bis."""
        # a line that names other units (a troop formed from others, another member stuck) is not this unit's reason
        liste = [x[:2] for x in self.je_gruppe.get(tag, []) if not x[2] or nr in x[2]]
        beginn = self._letzte(liste, von) or next((x for x in liste if von <= x[0] <= bis), None)
        if not beginn:
            return None
        zuletzt = self._letzte(liste, bis)
        waehrend = sum(1 for x in liste if von <= x[0] <= bis)
        return beginn, zuletzt, waehrend


def werte_lesen(pfad):
    """Gold price per unit type and plan value per building type from a gruppe_werte_<art>.txt."""
    gold, wert = {}, {}
    if pfad and os.path.exists(pfad):
        for z in open(pfad, encoding="utf-8"):
            t = z.split()
            if len(t) == 3 and t[0] == "gold":
                gold[int(t[1])] = float(t[2])
            elif len(t) == 3 and t[0] == "wert_gebaeude":
                wert[int(t[1])] = float(t[2])
    return gold, wert


def gebaeude_arten(lage):
    """[(takt, {nr: typ})] per round of the Lageprotokoll (numbers are reused, so the round nearest before a tick counts)."""
    runden = []
    if lage and os.path.exists(lage):
        with gzip.open(lage, "rt", encoding="utf-8") as f:
            for z in f:
                r = json.loads(z)
                zeilen = r["gebaeude"].splitlines()
                kopf = zeilen[0].split()
                i_nr, i_typ = kopf.index("nr"), kopf.index("typ")
                runden.append(
                    (
                        r["t"],
                        {
                            int(w[i_nr]): int(w[i_typ])
                            for w in (x.split() for x in zeilen[1:])
                            if len(w) == len(kopf)
                        },
                    )
                )
    return runden


def art_bei(runden, nr, takt):
    best = None
    for t, tab in runden:
        if t > takt:
            break
        if nr in tab:
            best = tab[nr]
    return best


# ---------------------------------------------------------------------------------------------------------------- 1. waiting times


def _klasse(r):
    if r["zustand"] in (KAMPF_EINHEIT, KAMPF_GEBAEUDE) or r["nahziel"]:
        return "kaempft"
    if r["zustand"] == LAEUFT:
        return "laeuft"
    if r["typ"] in FERN and (r["zieleinheit"] or r["zielgebaeude"]):
        return "zielt"
    return "steht"


def wartezeiten(reihen, weg, ende, kern):
    """Every stretch an own fighter stood ("steht"), walked over several lines without leaving its field ("laeuft_auf_der_stelle") or
    took one step ("laeuft_ein_feld": one line, the next is on another field) - no minimum length.
    A row holds until the next row of the same unit, its "weg" tick or the end of the record."""
    aus = []
    for uid, rs in reihen.items():
        schluss = min(weg.get(uid, ende), ende)
        lauf = None
        for i, r in enumerate(rs):
            bis = rs[i + 1]["t"] if i + 1 < len(rs) else schluss
            if bis <= r["t"]:
                continue
            k = _klasse(r)
            sorte = {"steht": "steht", "laeuft": "laeuft_auf_der_stelle"}.get(k)
            if lauf and sorte == lauf["sorte"] and (r["x"], r["y"]) == (lauf["x"], lauf["y"]):
                lauf["bis"] = bis
                lauf["zustaende"].add(r["zustand"])
                lauf["zeilen"] += 1
                continue
            if lauf:
                aus.append(lauf)
            lauf = None
            if sorte:
                lauf = {
                    "uid": uid,
                    "nr": r["nr"],
                    "typ": r["typ"],
                    "x": r["x"],
                    "y": r["y"],
                    "von": r["t"],
                    "bis": bis,
                    "sorte": sorte,
                    "zustaende": {r["zustand"]},
                    "zeilen": 1,
                }
        if lauf:
            aus.append(lauf)
    for w in aus:
        # a walking unit gets one line per field it reaches: a single line that ends on another field is a step, not standing
        # (its length still goes into the distribution - the normal time per field and the stuck ones above it show there)
        if w["sorte"] == "laeuft_auf_der_stelle" and w["zeilen"] == 1:
            w["sorte"] = "laeuft_ein_feld"
        w["dauer"] = w["bis"] - w["von"]
        w["zustaende"] = ",".join(str(z) for z in sorted(w["zustaende"]))
        tag = kern.gruppe(w["nr"], w["bis"])
        w["gruppe"] = tag or ""
        b = kern.befehl(w["nr"], w["bis"])
        w["letzter_befehl"] = "Takt %d: %s" % b if b else ""
        g = kern.grund(tag, w["von"], w["bis"], w["nr"]) if tag else None
        if g:
            # the line at the start says why the unit began to wait; the last one what the group thought at its end
            (t0, z0), (t1, z1), n = g
            w["grund"] = "beim Beginn Takt %d (%d Takte vorher): %s" % (t0, w["von"] - t0, z0)
            if (t1, z1) != (t0, z0):
                w["grund"] += " || zuletzt Takt %d: %s" % (t1, z1)
            w["zeilen_waehrend"] = n
            w["grund_art"] = grund_art(z0)
        else:
            w["grund"] = "Kern nennt keinen Grund" if tag else "nicht vom Kern gefuehrt"
            w["zeilen_waehrend"] = 0
            w["grund_art"] = w["grund"]
    aus.sort(key=lambda w: -w["dauer"])
    return aus


def grund_art(text):
    """The kind of a reason line: the text before the first number or colon, numbers replaced - so equal reasons count together."""
    t = re.sub(r"\[Art[^\]]*\]\s*$", "", text)
    vorher = None
    while vorher != t:  # nested brackets "Some((1, 2))" go from the inside out
        vorher, t = t, re.sub(r"\([^()]*\)", "", t)
    t = re.split(r":|->|\|", t)[0]
    t = re.sub(r"-?\d+", "#", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------------------------------------------------------- 2. troops


def truppen(kern_zeilen, reihen, weg, nummern, gold, wert, runden):
    """Per troop of the distributor: from its "verteilt" line to "Truppe fertig", "Truppe gibt auf" or its dissolution."""
    zeilen = []
    for z in kern_zeilen:
        m = RX_KERN.match(z.rstrip("\n"))
        if m and m.group(1) == "gruppe":
            zeilen.append((int(m.group(2)), m.group(3)))

    def uid_bei(nr, takt):
        x = [u for t, u in nummern.get(nr, []) if t <= takt]
        return x[-1] if x else (nummern[nr][0][1] if nummern.get(nr) else None)

    def stand(uid, takt):
        """(typ, life) of unit uid at tick takt; life 0 when it is gone by then."""
        rs = [r for r in reihen.get(uid, []) if r["t"] <= takt]
        if not rs:
            rs = reihen.get(uid, [])[:1]
        if not rs:
            return None, None
        if uid in weg and weg[uid] <= takt:
            return rs[-1]["typ"], 0
        return rs[-1]["typ"], rs[-1]["leben"]

    aus = []
    for i, (t0, text) in enumerate(zeilen):
        m = RX_VERTEILT.match(text)
        if not m:
            continue
        ziel, schutz, art = int(m.group(1)), int(m.group(2)), int(m.group(6))
        mitglieder = [int(n) for n in m.group(4).replace(" ", "").split(",") if n]
        plan = m.group(5)
        f = RX_FAELLT.search(plan)
        takte_vor = int(f.group(1)) if f and f.group(1) else None
        schaden_vor = sum(int(x) for x in RX_SCHADEN.findall(plan))
        tag = "Art %d Truppe %d" % (art, ziel)
        t1, wie, gefallen = None, "offen bis zum Ende", False
        for t, x in zeilen[i + 1 :]:
            if x.endswith("[%s]" % tag) and x.startswith("Hauptziel %d gefallen" % ziel):
                gefallen = True
            if x.endswith("[%s]" % tag) and (
                x.startswith("Truppe fertig") or x.startswith("Truppe gibt auf")
            ):
                t1, wie = t, ("fertig" if x.startswith("Truppe fertig") else "gibt auf")
                break
            if x.startswith("Truppe fuer Ziel %d aufgeloest" % ziel) and x.endswith(
                "[Art %d]" % art
            ):
                t1, wie = t, "aufgeloest"
                break
        if t1 is None:
            t1 = max([r["t"] for rs in reihen.values() for r in rs[-1:]] + [t0])
        uids = [uid_bei(nr, t0) for nr in mitglieder]
        leben0 = leben1 = 0
        tote, gold_weg = 0, 0.0
        for u in uids:
            if u is None:
                continue
            typ, l0 = stand(u, t0)
            _typ, l1 = stand(u, t1)
            leben0 += l0 or 0
            leben1 += l1 or 0
            if l1 == 0 and (l0 or 0) > 0:
                tote += 1
                gold_weg += gold.get(typ, 0.0)
        gtyp = art_bei(runden, ziel, t0)
        aus.append(
            {
                "start": t0,
                "ende": t1,
                "art": art,
                "ziel": ziel,
                "ziel_typ": gtyp,
                "planwert": wert.get(gtyp) if gtyp else None,
                "schutz": schutz,
                "mitglieder": len(mitglieder),
                "ausgang": wie,
                "gefallen": gefallen,
                "schaden_vorhergesagt": schaden_vor,
                "verlust_gemessen": leben0 - leben1,
                "takte_vorhergesagt": takte_vor,
                "takte_gemessen": t1 - t0,
                "tote": tote,
                "gold_verloren": gold_weg,
            }
        )
    return aus


# ---------------------------------------------------------------------------------------------------------------- 3. error kinds


def fehlerarten(warten, trupps):
    """Counts for the report: waiting ticks per (art, kind, reason kind), and the troop results."""
    je = collections.defaultdict(lambda: {"anzahl": 0, "takte": 0})
    for w in (x for x in warten if x["sorte"] != "laeuft_ein_feld"):
        k = (w["typ"], w["sorte"], w["grund_art"])
        je[k]["anzahl"] += 1
        je[k]["takte"] += w["dauer"]
    warte_liste = sorted(
        ({"typ": k[0], "sorte": k[1], "grund_art": k[2], **v} for k, v in je.items()),
        key=lambda x: -x["takte"],
    )
    t = {
        "truppen": len(trupps),
        "gefallen": sum(1 for x in trupps if x["gefallen"]),
        "aufgegeben": sum(1 for x in trupps if x["ausgang"] == "gibt auf"),
        "mehr_verlust_als_vorhergesagt": sum(
            1 for x in trupps if x["verlust_gemessen"] > x["schaden_vorhergesagt"]
        ),
        "tote": sum(x["tote"] for x in trupps),
        "gold_verloren": sum(x["gold_verloren"] for x in trupps),
        "planwert_gefallen": sum(x["planwert"] or 0 for x in trupps if x["gefallen"]),
    }
    return warte_liste, t


def verteilung(warten, grenzen=(1, 10, 25, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 10**9)):
    """How many waiting stretches and ticks fall into each length band, per kind - the overview Daniel draws his line on."""
    aus = collections.defaultdict(lambda: [[0, 0] for _ in grenzen])
    for w in warten:
        for i, g in enumerate(grenzen):
            if w["dauer"] < g:
                aus[(w["typ"], w["sorte"])][i][0] += 1
                aus[(w["typ"], w["sorte"])][i][1] += w["dauer"]
                break
    return grenzen, dict(aus)


# ---------------------------------------------------------------------------------------------------------------- main


def auswerten(spur_zeilen, kern_zeilen, lage=None, werte=None, spieler=2, bis=None):
    """bis: last tick of the game (game over) - the record goes on into the end screen, where standing is no error (Lauf 88: 31.993
    game over, the record ran to 32.852)."""
    if bis is not None:
        spur_zeilen = [z for z in spur_zeilen if not z[:1].isdigit() or int(z.split()[0]) <= bis]
    reihen, weg, nummern, ende = spur_lesen(spur_zeilen, spieler)
    kern = KernProtokoll(kern_zeilen)
    gold, wert = werte_lesen(werte)
    warten = wartezeiten(reihen, weg, ende, kern)
    trupps = truppen(kern_zeilen, reihen, weg, nummern, gold, wert, gebaeude_arten(lage))
    warte_liste, t = fehlerarten(warten, trupps)
    return {
        "ende": ende,
        "einheiten": len(reihen),
        "wartezeiten": warten,
        "truppen": trupps,
        "warte_arten": warte_liste,
        "truppen_summe": t,
        "verteilung": verteilung(warten),
    }


def _frei(pfad):
    """The path itself, or with _2, _3 ... - an earlier evaluation is never overwritten."""
    stamm, endung = os.path.splitext(pfad)
    n = 2
    while os.path.exists(pfad):
        pfad, n = "%s_%d%s" % (stamm, n, endung), n + 1
    return pfad


def schreiben(erg, ordner, name):
    os.makedirs(ordner, exist_ok=True)
    felder = [
        "dauer",
        "sorte",
        "typ",
        "nr",
        "uid",
        "x",
        "y",
        "von",
        "bis",
        "zustaende",
        "gruppe",
        "grund_art",
        "zeilen_waehrend",
        "grund",
        "letzter_befehl",
    ]
    p_csv = _frei(os.path.join(ordner, "%s_wartezeiten.csv" % name))
    with open(p_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=felder, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(erg["wartezeiten"])
    p_json = _frei(os.path.join(ordner, "%s_fehler_auge.json" % name))
    grenzen, vert = erg["verteilung"]
    roh = dict(erg)
    roh["verteilung"] = {"grenzen": list(grenzen), "je": {"%d %s" % k: v for k, v in vert.items()}}
    json.dump(roh, open(p_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p_csv, p_json


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    opt = dict(a.split("=", 1) for a in argv[2:] if "=" in a)
    spur = open(argv[0], encoding="utf-8", errors="replace").read().splitlines()
    kern = open(argv[1], encoding="utf-8", errors="replace").read().splitlines()
    erg = auswerten(
        spur,
        kern,
        opt.get("lage"),
        opt.get("werte"),
        int(opt.get("spieler", 2)),
        int(opt["bis"]) if "bis" in opt else None,
    )
    name = opt.get("name", "lauf")
    ordner = opt.get("aus", os.path.dirname(os.path.abspath(argv[0])))
    p_csv, p_json = schreiben(erg, ordner, name)
    from selfaware.tools.analysis import fehler_auge_bericht as FB

    p_html = FB.bericht(
        erg,
        ordner,
        name,
        quellen={
            "spur": argv[0],
            "kern": argv[1],
            "lage": opt.get("lage", "-"),
            "werte": opt.get("werte", "-"),
            "csv": p_csv,
            "json": p_json,
        },
    )
    t = erg["truppen_summe"]
    print(
        "%s: %d Wartezeiten (%d Takte), %d Truppen (%d gefallen, %d aufgegeben, %d Tote) -> %s"
        % (
            name,
            len(erg["wartezeiten"]),
            sum(w["dauer"] for w in erg["wartezeiten"]),
            t["truppen"],
            t["gefallen"],
            t["aufgegeben"],
            t["tote"],
            p_html,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
