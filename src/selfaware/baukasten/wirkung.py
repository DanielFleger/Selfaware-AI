"""Wirkung je Gold (B-181, Plan_Gehirn Abschnitte 4 und 5): Was bewirkt eine Einheit dieser Art gegen die sichtbaren Ziele des Gegners?

Eine gedachte Einheit laeuft vom Start Ziel fuer Ziel ab, immer zu dem mit dem meisten Wert je Takt, bis der Zeithorizont um ist oder sie
wahrscheinlich tot ist. Am Ziel zaehlt, ob sie lange genug ueberlebt: ihr Leben gegen den Schaden der feindlichen Schuetzen, die den Ort
erreichen, und (fuer Nahkaempfer) der feindlichen Nahkaempfer daneben. Ohne sie geschieht dort nichts, darum ist ihr Ergebnis die Wirkung.
Gekauft wird immer die Art mit dem meisten Wert je Gold; was sie schon abdeckt, zaehlt fuer die naechste nicht mehr. Eine feste Reihenfolge gibt es nicht.

Wissen, das hineinfliesst (jede Zahl nennt ihre Herkunft):
- Leben je Art: Lagebild der laufenden Partie (eigene Einheiten), sonst Editor-Duelle (services/gefecht.tabelle), sonst Ersatz.
- Schaden je Takt zwischen Arten: Editor-Duelle, Schuetzen aus der Ferne getrennt; fehlt ein Paar, das Mittel der Zeile.
- Gebaeude: Leben und Rate der Assassinen aus Partien (data/research/angriff_raten.json). Andere Nahkaempfer: Ersatz nach ihrer Staerke
  gegen Speertraeger im Verhaeltnis zur Assassine. Sklaven zuenden an (raids.py, gemessen 19.10.: brennt nach 165 Takten von allein ab).
- Reichweite und Lauftempo: services/spielwerte (Lauf S).
- B-182: Erfolgsanteil je Zuweisung und Takte am Ziel je Art und Zielart, gemessen in Partien (baukasten/eichung.py,
  data/research/raid_eichung.json). Wo genug Daten sind, ersetzen sie die Ersatzwerte; mehr Erfolg als gemessen traut die Rechnung keiner Art zu.
- Wert der Ziele: Daniels Startwerte (raids.WERT, raids.ARBEITER). Plan_Gehirn 5.6, Stufe 1: von Hand gesetzte Regler, spaeter gelernt.
Nur Sichtbares (FAIRNESS R3): Art und Ort von Gebaeuden und Einheiten, kein fremdes Leben, kein fremdes Ziel.
"""

import collections
import dataclasses
import json
import os

import selfaware.services.spielwerte as SW
from selfaware import workspace
from selfaware.baukasten import eichung as EI
from selfaware.baukasten import einheiten as EH
from selfaware.micro.tasks import raids as RA

HORIZONT = 5000  # Plan_Gehirn 5.3: Zeitraum "mittel"
FEUER_TAKTE = 165  # raids.py, gemessen 19.10.: so lange bis das Gebaeude des Sklaven brennt, danach brennt es allein ab
ARBEITER_TAKTE = 50  # Ersatz: Arbeiter fallen schnell (Assassine rund 250 Schaden je Takt, angriff_raten.json), es zaehlt vor allem der Weg
# S154 (Daniel 15.11.2026 00:07 STOP: Speertraeger kaempften gegen Holzfaeller und starben): Schaden je Takt eines eigenen Kaempfers gegen
# einen Arbeiter, gemessen in den Lageprotokollen der Partien 16-24 (Runden mit genau einem eigenen Angreifer im Kampfzustand 106, Median):
# Speertraeger 24 gegen Holzfaeller 3: 25 (9 Runden), Sklave 71 gegen Holzfaeller 3: 10 (8 Runden) - Takte am Ziel = Leben des Arbeiters / Schaden
ARBEITER_SCHADEN = {(24, 3): 25.0, (71, 3): 10.0}
# S153: gegnerische Steinmetze (7) bei der Arbeit (Zustand 1) verloren in 170.596 Runden 1-mal Leben; Bogenschuetzen (S126) und Speertraeger
# (Partie 23) richteten nichts aus - so ein Arbeiter ist kein Ziel
UNANGREIFBAR_BEI_ARBEIT = {7}
ASSASSINE = 73
LEBEN_ERSATZ = 10000  # Ersatz, wenn weder Lagebild noch Duell die Art kennen
DPS_ERSATZ = 20.0  # wie gefecht.dps ohne jede Messung
REST = 0.05  # darunter gilt die gedachte Einheit als verloren
ABGEDECKT = 0.5  # Startwert: hat ein Ziel schon so viel Aussicht, erledigt zu werden, zaehlt es fuer die naechste Einheit nicht mehr
SPEER = 24  # Bezugsgegner fuer den Ersatz der Gebaeuderate
RATEN = os.path.join(workspace.DATA, "angriff_raten.json")
# Daniel 16.11.2026 19:54 "dann sollen sie wissen wie viele leben ein gebaeude hat weil das kann man auch als spieler sehen": volles Leben je
# Gebaeudeart, gemessen (hoechstes Leben je Art in den Lageprotokollen der Team-Liga-Instanz, gebaeude_leben_messen.py)
GEBAEUDE_LEBEN = os.path.join(workspace.DATA, "gebaeude_leben.json")
REST_MIN = 0.05  # Startwert: so viel Arbeit bleibt mindestens (ein Gebaeude mit 0 Leben steht noch eine Runde)
_leben_max = {}


def schach(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def gebaeude_leben_max(typ, pfad=None):
    """Volles Leben einer Gebaeudeart (gebaeude_leben.json) oder None, wenn die Art dort fehlt oder kein Leben hat."""
    pfad = pfad or GEBAEUDE_LEBEN
    if pfad not in _leben_max:
        try:
            with open(pfad, encoding="utf-8") as f:
                _leben_max[pfad] = {
                    int(k): v["leben_max"] for k, v in json.load(f)["gebaeude"].items()
                }
        except (OSError, ValueError, KeyError):
            _leben_max[pfad] = {}
    return _leben_max[pfad].get(typ) or None


def rest_anteil(typ, leben, gesehen=0):
    """Anteil der Arbeit, der an einem Gebaeude noch fehlt: Leben jetzt / volles Leben der Art (wie am Lebensbalken), ohne Eintrag das
    hoechste gesehene Leben dieses Gebaeudes. Eine Stelle fuer Assassinen und Nahkaempfer (GG 161)."""
    voll = max(gebaeude_leben_max(typ) or 0, gesehen or 0, leben or 0, 1)
    return max(REST_MIN, (leben or 0) / float(voll))


def _gebaeude_raten(pfad=RATEN):
    try:
        with open(pfad, encoding="utf-8") as f:
            return {int(k): v for k, v in json.load(f).get("gebaeude", {}).items()}
    except (OSError, ValueError):
        return {}


@dataclasses.dataclass(frozen=True)
class Ziel:
    schluessel: tuple  # ("g", Gebaeude) oder ("e", Einheit)
    typ: int
    ort: tuple
    wert: float
    schuetzen: tuple  # Arten der feindlichen Schuetzen, die den Ort erreichen
    nah: tuple  # Arten der feindlichen Nahkaempfer bis raids.GEFAHR_NAH
    leben: float = 0.0  # S154: Leben eines Arbeiters (fuer die gemessene Zeit, bis er faellt); seit 16.11. auch eines Gebaeudes


def ziele(L, G, sp):
    """Alle sichtbaren feindlichen Gebaeude und Arbeiter mit Wert, mit den Schuetzen und Nahkaempfern, die sie decken."""
    fern, nah = [], []
    for e in L.values():
        if e.get("besitzer") in (0, sp) or e.get("leben", 1) <= 0:
            continue
        if e["typ"] in SW.FERNKAMPF:
            fern.append((e["typ"], (e["x"], e["y"])))
        elif e["typ"] in RA.NAH:
            nah.append((e["typ"], (e["x"], e["y"])))

    def deckung(p):
        return (
            tuple(sorted(t for t, q in fern if SW.in_gefahr(q, p, t))),
            tuple(sorted(t for t, q in nah if schach(p, q) <= RA.GEFAHR_NAH)),
        )

    # S161 (Daniel 15.11.2026 01:32 "kannst du bitte allen auch diese faehigkeiten geben nicht nur assassinen"): Gebaeude mit den Werten
    # der Assassinen - Daniels Rangfolge (Kaserne und Waffenkammer 800, Markt und Soeldnerposten 300, Holzfaeller 60 ...). Vorher galt
    # hier raids.WERT (Holzfaeller-Huette 5, Kaserne 11) - ein Holzfaeller (Arbeiter, 10) war doppelt so viel wert wie seine Huette
    from selfaware.micro.tasks import assassinen as AS

    aus = []
    from selfaware.baukasten.zielvergabe import brennt

    for n, g in G.items():
        # Daniel 15.11.2026 23:31: ein brennendes Gebaeude faellt - kein Ziel fuer den Nahkampf-Raid (sonst verbrennen sie mit)
        if g.get("besitzer") not in (0, sp) and g["typ"] in AS.WERT and not brennt(g):
            p = (g["x"], g["y"])
            aus.append(
                Ziel(
                    ("g", n),
                    g["typ"],
                    p,
                    float(AS.WERT[g["typ"]]),
                    *deckung(p),
                    leben=float(g.get("leben", 0)),
                )
            )
    for n, e in L.items():
        if e.get("besitzer") not in (0, sp) and e["typ"] in RA.ARBEITER and e.get("leben", 1) > 0:
            if e["typ"] in UNANGREIFBAR_BEI_ARBEIT and e.get("zustand") == 1:
                continue
            p = (e["x"], e["y"])
            aus.append(
                Ziel(
                    ("e", n),
                    e["typ"],
                    p,
                    float(RA.ARBEITER[e["typ"]]),
                    *deckung(p),
                    leben=float(e.get("leben", 0)),
                )
            )
    # 17.11.2026 20:25 (Daniel 20:23 "warum ... mit den speertraegern ... einen kurzen umweg machen und die bogenschuetzen killen? damit waere
    # der weg frei", 20:25 "ja"): ein feindlicher Schuetze ist selbst ein Ziel. Sein Wert = was sein Tod an den Gebaeuden freimacht, die er
    # deckt: je Gebaeude dessen Wert geteilt durch die Zahl seiner Schuetzen (sein Anteil an der Deckung; Startwert, nicht gemessen).
    gebaeude_ziele = [z for z in aus if z.schluessel[0] == "g"]
    for n, e in L.items():
        if e.get("besitzer") in (0, sp) or e.get("leben", 1) <= 0 or e["typ"] not in SW.FERNKAMPF:
            continue
        # Daniel 20:31 ("nicht beachtet welche bogenschuetzen du ueberhaupt besiegen musst und nicht die mauern mitberechnet"): nur Schuetzen,
        # die ein eigener Nahkaempfer erreicht - Lagebild-Feld erreichbar (logik.lua: Wegnetz-Gebiet vom eigenen Bergfried aus; 0 = auf Mauer,
        # Turm oder abgeschnitten, -1 = unbekannt). Ohne das Feld (Tests, alte Lagen) gilt erreichbar.
        if e.get("erreichbar", 1) != 1:
            continue
        q = (e["x"], e["y"])
        wert = sum(
            z.wert / max(1, len(z.schuetzen))
            for z in gebaeude_ziele
            if SW.in_gefahr(q, z.ort, e["typ"])
        )
        if wert > 0:
            aus.append(
                Ziel(
                    ("e", n), e["typ"], q, float(wert), *deckung(q), leben=float(e.get("leben", 0))
                )
            )
    return aus


class Wissen:
    """Was wir je Art wissen, mit Herkunft. lernen() nimmt das volle Leben der eigenen Einheiten aus dem Lagebild."""

    def __init__(self, tabelle=None, gebaeude=None, eichung=None, gebaeudeschaden=None):
        self._am_ziel = {}
        # S161: Gebaeudeschaden je Art aus der aktiven Balance der Instanz ({} = unbekannt, dann wie bisher)
        if gebaeudeschaden is None:
            from selfaware.services import balance as BAL

            gebaeudeschaden = BAL.gebaeudeschaden()
        self.gebaeudeschaden = gebaeudeschaden
        self.eichung = EI.laden() if eichung is None else eichung
        if tabelle is None:
            from selfaware.services import gefecht

            tabelle = gefecht.tabelle()
        self.schaden, self.leben_duell, self.fern = tabelle
        self.gebaeude = _gebaeude_raten() if gebaeude is None else gebaeude
        self.leben_lage = {}

    def lernen(self, L, sp):
        """Je Runde einmal: volles Leben der eigenen Arten; die Rechnung am Ziel beginnt neu, weil sich die Deckung bewegt."""
        self._am_ziel = {}
        for e in L.values():
            if e.get("besitzer") == sp and e.get("leben", 0) > self.leben_lage.get(e["typ"], 0):
                self.leben_lage[e["typ"]] = e["leben"]

    def leben(self, typ):
        if typ in self.leben_lage:
            return self.leben_lage[typ], "Lagebild"
        if typ in self.leben_duell:
            return self.leben_duell[typ], "Duell"
        return LEBEN_ERSATZ, "Ersatz"

    def dps(self, a, b, fern=False):
        zeile = self.fern.get(a) if fern and self.fern.get(a) else self.schaden.get(a)
        if not zeile:
            return DPS_ERSATZ, "Ersatz"
        if b in zeile:
            return zeile[b], "Duell"
        return sum(zeile.values()) / len(zeile), "Mittel der Duelle"

    def gebaeude_takte(self, typ, gtyp):
        """(Takte, bis das Gebaeude faellt oder brennt, Herkunft) oder (None, Grund), wenn diese Art es nicht zerstoert."""
        if typ == RA.SKLAVE:
            return FEUER_TAKTE, "gemessen 19.10. (Feuer)"
        art = EH.ARTEN.get(typ)
        if art is None or art.kampf != "nah" or not EH.darf(typ, "raid"):
            return None, "greift keine Gebaeude an"
        # S161: wie die Assassinen - ihre gemessene Arbeit je Gebaeudeart (Median aus 11 Mitschriften, data/research/gebaeude_arbeit.json;
        # unbekannte Arten der Median aller), umgerechnet mit dem Gebaeudeschaden der aktiven Balance (Assassine 75, arab.
        # Schwertkaempfer 100, Speertraeger 10 - abgelesen 15.11.2026). So hat jede Gebaeudeart eine Zeit, nicht nur die zehn mit Rate
        schaden = self.gebaeudeschaden
        if schaden.get(typ) and schaden.get(ASSASSINE):
            from selfaware.micro.tasks import assassinen as AS

            arbeit = AS.ARBEIT.get(gtyp)
            herkunft = "Arbeit der Assassine %s x Gebaeudeschaden %g/%g (Balance)" % (
                "gemessen" if arbeit is not None else "geschaetzt (Median aller Arten)",
                schaden[ASSASSINE],
                schaden[typ],
            )
            return (arbeit if arbeit is not None else AS.ARBEIT_SONST) * schaden[
                ASSASSINE
            ] / schaden[typ], herkunft
        g = self.gebaeude.get(gtyp)
        if not g or not g.get("rate"):
            return None, "keine gemessene Rate fuer diese Gebaeudeart"
        rate, herkunft = g["rate"], "Partien (Assassine)"
        if typ != 73:
            rate *= self.dps(typ, SPEER)[0] / self.dps(73, SPEER)[0]
            herkunft = "Ersatz nach der Assassine"
        return g["leben_max"] / rate, herkunft

    def am_ziel(self, typ, z):
        """(Takte am Ziel, Erfolg zwischen 0 und 1). Erfolg 0 heisst: Diese Art richtet dort nichts aus."""
        k = (typ, z)
        if k not in self._am_ziel:
            self._am_ziel[k] = self._rechnen(typ, z)
        return self._am_ziel[k]

    def _rechnen(self, typ, z):
        return self.rechnen_mit(typ, z)

    def rechnen_mit(self, typ, z, leben=None, nah=None):
        """(Takte am Ziel, Erfolg) wie am_ziel, aber mit dem Leben, das die Einheit dort noch hat, und den Nahkaempfern, die das Ziel
        dann noch decken (S150: ein Raid-Soldat, der unterwegs einen Verteidiger des Ziels toetet, kommt mit weniger Leben, aber
        gegen einen Verteidiger weniger an). Ohne Angaben: volles Leben der Art und z.nah."""
        takte = self.gebaeude_takte(typ, z.typ)[0] if z.schluessel[0] == "g" else ARBEITER_TAKTE
        if takte is None:
            return None, 0.0
        # B-182: gemessen in Partien - Takte am Ziel statt Ersatz, und nie mehr Erfolg als der gemessene Anteil je Zuweisung
        anteil, gemessen = self.eichung.get((typ, z.schluessel[0]), (None, None))
        if gemessen is not None:
            takte = gemessen
        if z.schluessel[0] == "e" and (typ, z.typ) in ARBEITER_SCHADEN and z.leben > 0:
            takte = z.leben / ARBEITER_SCHADEN[(typ, z.typ)]  # S154: gemessen statt Ersatz
        if z.schluessel[0] == "g" and z.leben > 0:
            takte *= rest_anteil(
                z.typ, z.leben
            )  # Daniel 16.11.2026 19:54: nur die Arbeit, die am Gebaeude noch fehlt
        fern = EH.ARTEN[typ].kampf == "fern"
        rein = sum(self.dps(s, typ, fern=True)[0] for s in z.schuetzen)
        if not fern:
            rein += sum(self.dps(m, typ)[0] for m in (z.nah if nah is None else nah))
        leben = self.leben(typ)[0] if leben is None else leben
        erfolg = 1.0 if rein <= 0 else min(1.0, max(leben, 0.0) / rein / max(takte, 1.0))
        return takte, erfolg if anteil is None else min(erfolg, anteil)

    def wert_je_takt(self, typ, ort, z, tempo=None, felder=None):
        """(Wert je Takt, Takte). felder: Laenge des sicheren Wegs (S150, Daniel 14.11.2026 23:29 "Niemals nach luftlinie") - ohne sie
        die Schachdistanz (Aufrufer ohne Wegfuehrung)."""
        takte, erfolg = self.am_ziel(typ, z)
        if not erfolg:
            return 0.0, None
        dauer = (schach(ort, z.ort) if felder is None else felder) * (
            tempo or SW.takte_je_feld(typ, "trupp")
        ) + takte
        return z.wert * erfolg / max(dauer, 1.0), dauer

    def kandidaten(self, typ, ziele_):
        """[(Ziel, Takte, Erfolg)] der Ziele, an denen diese Art etwas ausrichtet."""
        aus = []
        for z in ziele_:
            takte, erfolg = self.am_ziel(typ, z)
            if erfolg > 0:
                aus.append((z, takte, erfolg))
        return aus

    def tour(self, typ, start, kand, rest=None, horizont=HORIZONT):
        """(erwarteter Wert, [(Ziel, Anteil)]): Ziel fuer Ziel das mit dem meisten Wert je Takt, bis der Horizont um ist oder die Einheit wohl
        tot ist. rest: Anteil des Werts, der je Ziel noch offen ist. Anteil: Aussicht, dass gerade diese Einheit das Ziel erledigt."""
        rest = rest or {}
        tempo = SW.takte_je_feld(typ, "trupp")
        ort, t, lebt, wert, weg = start, 0.0, 1.0, 0.0, []
        offen = [k for k in kand if rest.get(k[0].schluessel, 1.0) >= ABGEDECKT]
        while offen and lebt > REST:
            best = None
            for i, (z, takte, erfolg) in enumerate(offen):
                dauer = schach(ort, z.ort) * tempo + takte
                q = z.wert * rest.get(z.schluessel, 1.0) * erfolg / max(dauer, 1.0)
                if best is None or q > best[0]:
                    best = (q, i, dauer)
            if t + best[2] > horizont:
                break
            z, _, erfolg = offen.pop(best[1])
            wert += lebt * z.wert * rest.get(z.schluessel, 1.0) * erfolg
            weg.append((z, lebt * erfolg))
            lebt *= erfolg
            t += best[2]
            ort = z.ort
        return wert, weg


def kaufen(
    wissen,
    kasse,
    feuer,
    preise,
    start,
    ziele_,
    bleibt=None,
    hoechstens=None,
    zielarten=None,
    erlaubt=None,
    vorhanden=None,
):
    """([(Typ, Anzahl)], Begruendung). Immer die Art mit dem meisten Wert je Gold, bis Gold, Leute am Feuer oder Ziele ausgehen.
    preise: {Typ: Gold} der Arten, die jetzt gekauft und auch gesteuert werden koennen. bleibt: so viele Leute bleiben je Art am Feuer.
    erlaubt(Typ, Ziel) -> bool: ob das Modul dieser Art das Ziel ueberhaupt angreift (raid.RaidEinsatz.greift_an).
    vorhanden: [(Typ, Ort)] eigener Einheiten, die ein Modul schon fuehrt (raid.RaidEinsatz.vorhanden)."""
    bleibt, hoechstens = bleibt or {}, hoechstens or {}
    zielarten = zielarten or {}

    # B-182: einer Art wird nur zugetraut, was ihr Modul angreift: die Zielart ("g" Gebaeude, "e" Einheiten) und, Reihe 5, die Ziele, die
    # das Modul nicht meidet
    def _kand(typ):
        return wissen.kandidaten(
            typ,
            [
                z
                for z in ziele_
                if z.schluessel[0] in zielarten.get(typ, "ge")
                and (erlaubt is None or erlaubt(typ, z))
            ],
        )

    kand = {typ: _kand(typ) for typ in preise}
    rest = {z.schluessel: 1.0 for z in ziele_}
    # B-182 Eichung: Was eigene Einheiten im Feld schon erledigen, zaehlt fuer keinen Kauf. Ohne das zaehlte jede Runde dieselben Ziele neu
    # (Reihen 1 bis 5: fuer die Sklaven je Partie 676 bis 12.935 Punkte erwartet, 17 bis 156 erreicht)
    for typ, ort in vorhanden or ():
        if typ not in kand:
            kand[typ] = _kand(typ)
        for z, anteil in wissen.tour(typ, ort, kand[typ], rest)[1]:
            rest[z.schluessel] *= 1.0 - anteil
    gekauft, erwartet = collections.Counter(), collections.defaultdict(float)
    while True:
        best = None
        for typ, preis in preise.items():
            if (
                preis > kasse
                or feuer - bleibt.get(typ, 0) < 1
                or gekauft[typ] >= hoechstens.get(typ, 10**6)
            ):
                continue
            wert, weg = wissen.tour(typ, start, kand[typ], rest)
            if wert > 0 and (best is None or wert / preis > best[0]):
                best = (wert / preis, typ, wert, weg, preis)
        if best is None:
            break
        _, typ, wert, weg, preis = best
        gekauft[typ] += 1
        erwartet[typ] += wert
        kasse -= preis
        feuer -= 1
        for z, anteil in weg:
            rest[z.schluessel] *= 1.0 - anteil
    text = [
        "WIRKUNG-KAUF: %d %s (Typ %d), erwartet %.1f Punkte, %.2f je Gold"
        % (n, EH.name(t), t, erwartet[t], erwartet[t] / (n * preise[t]))
        for t, n in sorted(gekauft.items())
    ]
    return sorted(gekauft.items()), text
