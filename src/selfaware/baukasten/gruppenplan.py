"""Gruppenangriff: welche Reihenfolge von Zielen bringt eine Gruppe am fruehesten an ihr Hauptziel (docs/plans/Plan_Gruppenangriff.md).

Daniel 17.11.2026 20:45 "sie sollen alle auf einen punkt und gebündelt vorgeschickt werden, und es soll ein weg gefunden werden wo minimal
beschuss erwartet wird"; 20:47 "dabei soll das spiel das ja schlaue berechnen was das beste ist kann auch sien das meins nicht gut ist";
20:55 "mach weiter mit der schlauen angriffswahl".

Bisher rechnet jede Einheit fuer sich (nahkampf._werte): ein Speertraeger allein am Kornspeicher hat Erfolg 0,019 (Probe 42, Takt 984,
18 Bogenschuetzen in Reichweite) und waehlt ihn nie. Hier rechnet die GRUPPE: sie teilt das Feuer, arbeitet n-mal schneller, und jeder
getoetete Schuetze nimmt sein Feuer vom Rest des Wegs.

Modell (je Schritt der Folge):
  Feuer je Feld   = sicht.Lage.feuer_gesamt: jeder feindliche Schuetze mit Reichweite und freier Linie (Mauern sperren, Tuerme erhoeht)
                    trifft die Gruppe mit seiner Schussrate (sicht.dps) - die vorsichtige Seite: kein Schuetze schiesst woanders hin.
  Weg             = Zellen (ZELLE Felder) mit dem kleinsten Schaden (Feuer x Takte in der Zelle), Begehbarkeit aus der Weg-Ebene.
  Schuetze toeten = Leben des Schuetzen / (n x Schaden je Takt eines Speertraegers gegen ihn), Feuer am Ort waehrenddessen.
  Gebaeude        = Takte der Art am Gebaeude (wirkung.Wissen.gebaeude_takte x Restanteil) / n, Feuer am Ort waehrenddessen.
  n               = ceil(Leben der Gruppe / Leben eines Mitglieds) - das Feuer toetet einen nach dem anderen.
Gesucht: die Folge mit dem fruehesten Fall des Hauptziels, bei der die Gruppe lebt. Kandidaten: die Schuetzen, die auf dem Weg ohne
Toeten am meisten Schaden machen - seit Kern 49 ohne feste Zahl: jeder erreichbare Schuetze, Stufe fuer Stufe weiter, solange eine Folge den
besten Plan der Stufe davor schlaegt (Grundgesetz P2.34, Daniel 17.11.2026 22:05/22:06)."""

import heapq
import math
import os

from selfaware.services import schussfeld as SF
from selfaware.services import sicht as SI
from selfaware.services import spielwerte as SW

ZELLE = 4  # gemessen 17.11.2026 22:3x (Kern-Test echte_runde, Probe 42 Takt 1769): zelle 2 -> derselbe Plan in 20,8 ms, 4 -> derselbe in 5,0 ms, 8 -> anderer Plan (zu grob)
# Kern 138 (Daniel 22.11.2026 19:24 "mach minimales grid", 20:44 "Ja, Raster 1", 20:53 "Ja, Korridor"): der Kern plant feldgenau (Zelle 1), die
# feine Suche nur im Streifen von KORRIDOR[1] groben Zellen zu KORRIDOR[0] Feldern um den groben Weg. Gemessen ohne Spiel (Schatten-Vergleich,
# 72 Lagen, data/research/sichtformel_20261122/korridor_ergebnis.txt): Planwert fein gleich dem vollen Raster 1 in 56 von 58 Lagen, Raster 4
# niedriger in 42 von 50; Probe 42 je weiterem Plan im Takt 29 ms (volles Raster 1 54, Raster 4 3,4). ZELLE bleibt das Raster des Python-
# Rechners (nur Tests); KERN_ZELLE geht an den Kern
KERN_ZELLE = 1
KORRIDOR = (4, 1)
RAND = 30  # gemessen 17.11.2026 22:3x (Probe 42 Takt 1769): rand 15/30/60 -> derselbe Plan (4,2/4,9/5,9 ms)
EPS = 0.001  # ein Hauch Weglaenge, damit unter gleich sicheren Wegen der kuerzere gewinnt
# gemessen 17.11.2026 21:00 (feuer_modell_pruefen.py, DD-Berichte/SAI/SAI_2026-11-15_bestand/feuer_modell_*.txt): wirklicher Lebensverlust der
# Speertraeger / vorhergesagter in drei Partien 75.000/246.227, 75.000/200.480, 87.500/211.274 -> zusammen 237.500 / 657.981 = 0,36
# Kern 58 (Daniel 17.11.2026 23:39 "ja beides"): neu geeicht mit den drei neuesten Proben 55, 56, 57 (alle mit Durchspammen, Kern 55-57;
# feuer_eichung_phasen.py, DD-Berichte/SAI/SAI_2026-11-15_bestand/eichung_phasen_probe55_56_57_flach55.txt, Grundlage EICHUNG 0,590 /
# EICHUNG_STEHT 0,572). Gemessen/vorhergesagt laufend 147.710/112.267 = 1,32 (121 Proben: Probe 55 1,00, 56 1,67, 57 1,34), stehend
# 17.780/14.701 = 1,21 (9 Proben: 55 0,97, 56 1,85). Vorher (Kern 56): nur Probe 55 -> 0,590 / 0,572; davor 0,36 aus drei Partien.
EICHUNG = 0.776  # 0,590 x 1,32 - Feuer auf die laufende Gruppe
EICHUNG_STEHT = 0.714  # 0,590 x 1,21 (das Werkzeug sagt mit EICHUNG voraus, ohne STEHT) - Feuer auf die Gruppe, die am Ziel arbeitet; nur 9 Proben
STEHT = EICHUNG_STEHT / EICHUNG  # wie gruppe.rs Werte::steht: Feuer.an rechnet mit EICHUNG
# Kern 65 (Lauf Rotkaeppchen 18.11.2026: 19 Assassinen verbrannt; Daniel 19:49 "ich hoffe es gibt den status verbrennen", 19:52 "yes"):
# Schaden je Takt an jeder Einheit im Brand. Gemessen L177 (Kern feuer.rs, Sandkasten 21.10.2026): 1-3 Felder neben einem brennenden
# Gebaeude ~7.500 Leben je 100 Takte. Bodenfeuer: Schaden je Takt NICHT gemessen - der Kern rechnet es mit demselben Wert
BRAND = 7500 / 100
# Kern 65 (Daniel 18.11.2026 19:19 "ausser wenn es fuer die einheit spezielle regeln gibt z.B. Unsichtbarkeit fuer assasinen"): Sonderregel
# als Eigenschaft der Art - Assassinen werden erst gesehen, wenn ein waehlbarer Feind hoechstens sicht.SICHT Feinmass weg steht (L75;
# 8 Feinmass je Feld, Naeherung des Spiels ~20 Felder). Andere Arten sind immer sichtbar
# Kern 162 (Daniel 23.11.2026 23:27 "Ja, so bauen" auf "Assassinen-Sicht korrigieren"; gemessen ganze 1v2-Partie 23.11., Spur Spieler 3,
# data/research/partie_1v2_20261123/assassinen_beschuss_messung.txt): 13.103 von 13.776 Fernkampf-Treffern auf eigene Assassinen (95 %) fielen,
# ohne dass ein sichtbarer eigener Kaempfer hoechstens 20 Felder entfernt stand; Abstand Schuetze-Assassine Median 25 Felder. Der Plan rechnete
# deshalb "0 Feuerwerte" und schickte 29 von 29 in den Tod. Ab jetzt: Assassinen sind fuer den Plan sichtbar wie jede andere Art.
# Rueckweg: {73: SI.SICHT / 8} wieder eintragen, wenn eine Messung zeigt, wann die Unsichtbarkeit doch schuetzt.
UNSICHTBAR = {}
# Kern 68 (Daniel 18.11.2026 19:52 "gleiches bei den sklaven die sollten dann spaeter nachkommen", 20:21 "Ja, dann Laeufe" auf "die Sklaven
# gehen los, sobald die Speertraeger am Kornspeicher stehen"): Art -> Art, deren Welle erst am Ziel stehen muss
FOLGT_AUF = {}  # Kern 79: die Sklaven laufen in der Welle der Speertraeger mit (MIT) - frueher 71 -> 24 (Daniel 19:52)
# Kern 79 (Daniel 18.11.2026 21:36 "ja aber logischerweise nur gleichschnelle einheiten", 21:37 "ja, weil wenn der kornspeicher brennt dann ist
# das schon fast so gut", 21:43 "ja"): eine Welle aus gleich schnellen Arten - Speertraeger und Sklaven, gemessen je 12 Takte je Feld
# (tempo_aus_spur.py, Lauf Rotkaeppchen Kern 64; Gegenprobe Speertraeger 12,04). Assassinen (16) bleiben eine eigene Gruppe
MIT = {24: (71,)}
# Kern 72 (Daniel 18.11.2026 21:00 "beim kornspeicher eigentlich immer durchspammen ich wuerde das eigentlich bei allem sagen", "sklaven sammeln
# sich ... an einem platz wo man ganz einfach als bogenschuetze draufschiessen kann bitte fixe beides"; 21:01 "die sklaven kapieren nicht dass
# woelfe da sind"): Schuetzen sind fuer keine Art ein Ziel (nur Gebaeude und Lord); der Sammelpunkt haelt die Gefahrenweite jedes Schuetzen
# (spielwerte.gefahr) und SAMMEL_ABSTAND zu jedem Feind und wilden Tier. SAMMEL_ABSTAND = groesster Verfolgungsradius (sicht.HALTUNG_RADIUS,
# gemessen L77: Truppen in Angriffshaltung laufen jedem Feind bis 200 Feinmass = 25 Felder nach). WILD: Wolf 45, Baer 47 (enums) - greifen an
WILD = (45, 47)
SAMMEL_ABSTAND = max(SI.HALTUNG_RADIUS.values())
# Kern 83 (Daniel 18.11.2026 22:08 "Ja, alle drei bauen" - Nahkampf-Gefahr, Grund-Vorsicht, dichtes Sammeln; Lauf Rotkaeppchen Kern 82:
# 7 Speertraeger bei Gebaeude 16 von Nahkaempfern getoetet, der Plan sagte 3003 Schaden):
# - NAH_REICHWEITE: so weit laeuft ein feindlicher Nahkaempfer auf die Gruppe zu - Haltung "aggressiv" (sicht.HALTUNG_RADIUS, aus dem Spiel
#   gelesen). ANNAHME: die Haltung jeder feindlichen Einheit liest der Kern nicht, es zaehlt die weiteste
# - DICHTE: Einheiten je Feld einer stehenden Menge, gemessen Kern 69 (Lauf Kriegsfuerst Kern 68, Takt 69000: von 380 Assassinen standen 236
#   hoechstens 6 Felder vom Punkt = 236 auf 13 x 13 = 169 Feldern = 1,4 je Feld; 343 bis 10 Felder = 0,78). Die fruehere Angabe "im Mittel
#   2,3 je Feld" deckt diese Zahlen nicht - eigene Pruefung 18.11. 22:18
# - AUFGEBEN_NACH: so viele Male NEU_NACH Takte darf ein Mitglied nicht naeher kommen, bevor die Welle ohne es geht - STARTWERT, nicht
#   gemessen (Daniel 22:02 "bevor sie loslaufen muessen sie alle auf einem punkt sein")
NAH_REICHWEITE = max(SI.HALTUNG_RADIUS.values())
# Kern 93 (Daniel 18.11.2026 23:11 "jedesmal wenn eine einheit unnoetig schaden aber auf jedenfall wenn sie getoetet wird das spiel stoppen",
# 23:17 "immer die minimale pause moeglich nehmen ... das ist 1 tick"): der Kern haelt das Spiel im selben Takt an
HALT = True
# Kern 143 (Daniel 22.11.2026 21:56 "Ja, Messlauf"): der Rechenzeit-Waechter (Kern 141) haelt an, sobald ein Kern-Aufruf laenger dauert als
# ein Takt. Fuer einen Messlauf, der Gruende und Zeiten ueber die ganze Partie zaehlt, schreibt er nur mit - eingeschaltet allein ueber die
# Umgebungsvariable SAMURAI_RECHENZEIT_NUR_MELDEN=1 des Laufs, nie als Vorgabe
RECHENZEIT_NUR_MELDEN = os.environ.get("SAMURAI_RECHENZEIT_NUR_MELDEN", "") == "1"
# Kern 158 (Daniel 23.11.2026 22:14/22:17, ganze 1v2-Partie): die Waechter melden nur, statt anzuhalten - nur mit der Umgebungsvariable
# SAMURAI_HALT_NUR_MELDEN=1 des Laufs, nie als Vorgabe
HALT_NUR_MELDEN = os.environ.get("SAMURAI_HALT_NUR_MELDEN", "") == "1"
# Kern 108 (Lauf Rotkaeppchen Kern 107, Takt 3425: geplanter Kampf, vorhergesagt 224, verloren 240 - unser Schaden gerechnet 26,75 je Takt,
# gemessen 25, also 7 % Abweichung): der Halt laesst ueber einer Vorhersage groesser 0 diesen Anteil Spielraum (selbst gesetzt, das Dreifache
# der gemessenen Abweichung); eine Vorhersage von 0 haelt weiter beim ersten Verlust
HALT_SPIEL = 0.25
# Kern 109 (Fehler-Auge Lauf 88: bis zu 46 Assassinen standen bis zu 2006 Takte am Sammelpunkt, Daniel 22.11.2026 15:46 "Fixe alle
# offensichtlichen probleme sodass die längsten Wartezeiten behoben sind"): die Welle geht mit den Anwesenden, wenn deren Plan ohne Tote aufgeht
MIT_ANWESENDEN = True
# Kern 102 (Lauf Rotkaeppchen Kern 101, Takt 7169): diese Arten zuenden ein angegriffenes Gebaeude an (A_SLAVE 71, L132: nach ~165 Takten) -
# eine Gruppe mit ihnen (selbst oder in MIT) rechnet den Brand nach dem Anzuenden mit (Werte-Zeile zuenden 1)
ZUENDER = (71,)
# Kern 122 (Lauf 121, 22.11.2026 Takt 4110: Gebaeude 15 fing im Takt seines Falls Feuer, Speertraeger 218 daneben verlor 150 Leben):
# Gebaeudearten, die beim Fall brennen - GEMESSEN in den Kern-Protokollen der Laeufe 111/120/121 (fall_brand_messen, 22.11. 17:11): BT_OXTETHER
# (4) in 3 von 3 Faellen, alle 27 anderen gefallenen Ziele nie. Nur 3 Proben - weitere Arten kommen dazu, sobald eine Messung sie zeigt
BRENNT_BEIM_FALL = (4,)
ANMARSCH_R = (
    40  # Kern 164: eigener Startwert (Versuch 5: Laufziel 31 Felder vor dem Gebaeude) - Regler
)
# Kern 94 (Lauf Rotkaeppchen Kern 92, Takt 2516-2674: feindliche Steinmetze (Art 7) trafen vier Speertraeger mit 20-25 je Takt, aus 2 Feldern
# Abstand - Takt-Spur Einheit 238 bei (256, 243), Speertraeger 217 bei (258, 242); Lauf Kern 90: Speertraeger 215 starb an Steinmetzen (7),
# Apfelbauern (13) und Holzfaellern (3)): diese Arbeiter schlagen zurueck - Nahkampf-Gefahr mit dem Schaden aus dem Duell (wirkung.Wissen.dps:
# 20 = Ersatz, gemessen 20-25) und der gemessenen Reichweite 2 + 1 Feld Spiel
# Lauf Rotkaeppchen Kern 106 (Takt 5997: Jaeger 205 (UT_HUNTER 6) schlug Speertraeger 219 mit 10 je Takt aus 2 Feldern, der Plan sagte 0)
# GEMESSEN 19.11.2026 00:05 (letzte 3.000.000 Zeilen samurai_spur.log, Gegner-Einheiten mit eigener Einheit als Nahkampfziel): Holzfaeller 3
# 13259, Jaeger 6 3236, Steinmetz 7 2903, Jagdhund 52 845, Gerber 21 53 Zeilen; Schaden je Takt allein: Jaeger 10-20, Jagdhund 5,
# Steinmetz/Holzfaeller 20 (Gerber ohne Einzelwert) - darum auch 6, 21 und 52
ARBEITER_WEHREN = (3, 6, 7, 13, 21, 52)
# Kern 100 (Lauf Kern 99, Takt 2621: Steinmetz 256 traf Speertraeger 215 beim Vorbeilaufen, der Plan sagte 0 - die Reichweite wird an der Mitte
# einer 4x4-Zelle geprueft, ein Arbeiter am Zellrand trifft trotzdem): gemessene 2 Felder + halbe Zelle (2) + 1.
# Kern 139 (Lauf 132 Takt 4847, Daniel 21:09 "Ja, bauen und messen"): Kern 138 hatte daraus 3,5 gemacht (halbe Zelle 1) - UNGEMESSEN, und in
# Lauf 132 traf Arbeiter 277 aus 2 Feldern einen Speertraeger, den der Plan nicht erwartet hatte. Zurueck auf 5, bis die Sandkasten-Messung
# (stapel_messen arbeiter) die Reichweite der Arbeiter belegt
ARBEITER_R = 5
# Kern 150 (Messlauf 139 Takt 2548, 140 Takt 2537: Speertraeger schlug 2 Felder vor dem Sammelpunkt von selbst auf die stehende Figur 308,
# Art 9; Daniel 23.11.2026 20:22 "Ja, so bauen"): Abstand des Sammelpunkts von einer stehenden feindlichen Figur ohne Waffe. UNGEMESSEN -
# ab welchem Abstand eine Einheit von selbst zuschlaegt, ist nicht gemessen (gesehen: 2,2 Felder). Ersatz: derselbe Wert wie ARBEITER_R.
FIGUR_ABSTAND = ARBEITER_R
# Kern 150: so viele Takte auf demselben Feld gilt eine Figur als stehend - eigene Wahl (gleich neu_nach), nicht gemessen
FIGUR_STEHT = 50
# Kern 151 (Messlauf 141 Takt 2795, Daniel 23.11.2026 20:41 "Ja, so bauen"): Waechter PLAN FLATTERT - so viele Plaene derselben Gruppe in so
# vielen Takten halten an. Gemessen (Plaene je Gruppe in 100 Takten, Kern-Protokolle): Messlauf 137 ohne Halt hoechstens 6, Messlauf 138-141
# 10 bis 15. Die Grenze 10 ist eine eigene Wahl: der kleinste Wert der Laeufe mit Flattern
FLATTERN = (10, 100)
DICHTE = 1.4
# Kern 136 - STAPEL_MAX / DICHTE_STAND: wie dicht steht die Gruppe am Arbeitsplatz, GEMESSEN 22.11.2026 20:26-20:32 im Sandkasten
# (tools/experiments/stapel_messen, data/research/stapel_20261122/ergebnis_einzeln*.jsonl + ergebnis_grenze.jsonl; Daniel 20:05 "stacken",
# 20:25 "wenn du die gruppengroesse auf 1 laesst dann sind sie alle auf dem selben ziel"). Je Speertraeger ein eigener Laufbefehl auf das
# Feld neben Huette/Kornspeicher, dann je einer ein Angriffsbefehl: 3-9 stehen in 9 von 9 Faellen auf EINEM Feld, auch den ganzen Angriff
# ueber; 10 in 2 von 3; 11 und 12 in 0 von 7 - dann im Mittel 2,4 je Feld (Median aus 8 Aufstellungen). Ein gemeinsamer Befehl fuer alle
# verteilt dagegen 1 je Feld (ergebnis.jsonl) - der Kern gibt je Einheit einen eigenen. Nur Speertraeger gemessen.
STAPEL_MAX = 9
DICHTE_STAND = 2.4
AUFGEBEN_NACH = 3


def _gold():
    """Kern 59 (Tausch): Goldpreis je Einheitenart, gemessen im laufenden Spiel (data/research/spielwerte_gold_20261117.json: Tabelle
    0x00AB9114, gelesen aus euroRecruit). Fehlt die Datei, bricht das Laden ab (sichtbar statt still ohne Beute)."""
    import json
    import os

    from selfaware import workspace

    pfad = os.path.join(workspace.DATA, "spielwerte_gold_20261117.json")
    return {int(t): float(g) for t, g in json.load(open(pfad, encoding="utf-8"))["gold"].items()}


GOLD = _gold()


def _eichung_je_art():
    """Kern 66 (Daniel 18.11.2026 20:12 "Ja, Kern 66"): Eichung des Feuers je Ziel-Art, laufend und stehend
    (data/research/eichung_je_art.json, gemessen in den Laeufen Rotkaeppchen/Kriegsfuerst 18.11.). Arten ohne Eintrag: EICHUNG/EICHUNG_STEHT."""
    import json
    import os

    from selfaware import workspace

    pfad = os.path.join(workspace.DATA, "eichung_je_art.json")
    return {
        int(t): (float(e["laufend"]), float(e["stehend"]))
        for t, e in json.load(open(pfad, encoding="utf-8"))["arten"].items()
    }


EICHUNG_JE_ART = _eichung_je_art()


def eichung(typ):
    """(laufend, stehend) fuer die Art typ - gemessen je Art oder die Speertraeger-Eichung (dann UNGEMESSEN fuer diese Art)."""
    return EICHUNG_JE_ART.get(typ, (EICHUNG, EICHUNG_STEHT))


def _gebaeude_werte():
    """Kern 60: Wert je Gebaeudeart in Gold (data/research/gebaeude_werte_gold.json - Vorschlag mit Daniels Freigabe 18.11. 00:06, nicht
    gemessen): {"wert": {art: gold}, "sonstige": gold, "nie": [arten]}. Fehlt die Datei, bricht das Laden ab."""
    import json
    import os

    from selfaware import workspace

    d = json.load(open(os.path.join(workspace.DATA, "gebaeude_werte_gold.json"), encoding="utf-8"))
    return (
        {int(t): float(g) for t, g in d["wert"].items()},
        float(d["sonstige"]),
        {int(t) for t in d["nie"]},
    )


GEBAEUDE_WERT, GEBAEUDE_SONSTIGE, GEBAEUDE_NIE = _gebaeude_werte()


def _lord_art():
    from selfaware.baukasten import einheiten as EH

    return EH.LORD


def gebaeude_wert(art):
    """Wert der Gebaeudeart in Gold fuer die Tausch-Rechnung (0 = nie ein Ziel)."""
    if art in GEBAEUDE_NIE:
        return 0.0
    return GEBAEUDE_WERT.get(art, GEBAEUDE_SONSTIGE)


SAMMEL_R = 6  # gemessen (Lageprotokolle): angekommene Speertraeger 2-6 Felder vom Sammelpunkt (Probe 47 Takt 2698), 3 Felder (Probe 45 Takt 2743)
NEU_NACH = 50  # Startwert: steht ein Mitglied untaetig, bekommt es seine Kette nach so vielen Takten noch einmal
NEU_AB_FELDERN = 8  # Startwert: so weit muss ein Schuetze seit dem letzten Plan gezogen sein, damit der Kern neu rechnet
# Probe 43 (Kern-Protokoll Takt 1105-1112: 17 und 18 Schuetzen im Wechsel, jeden Takt ein neuer Plan): so viele Takte darf ein Schuetze in der
# Einheitenliste fehlen, bevor der Kern ihn vergisst (Startwert; Einheiten fehlen der Liste meist fuer einen Takt, spur.rs WEG_NACH)
WEG_NACH = 2  # gemessen (Commit c7a91955, Probe 33): 66.471 Luecken von genau einem Takt in der Einheitenliste - 2 ueberbrueckt sie
# Probe 45 (Sammelbefehl bei Takt 600, der Raid fuehrte die Speertraeger bis Takt 753 weiter, keiner kam an): so viele Takte nach einem
# Befehl sieht der Kern nach, ob das Mitglied wirklich dorthin laeuft, sonst noch einmal (Startwert)
NACHSEHEN = 20


class Feuer:
    """Feuer auf eine sichtbare Gruppe je Feld, fuer eine Lage ohne die schon getoeteten Schuetzen."""

    def __init__(self, L, G, sp, tot=frozenset()):
        self.lage = SI.Lage({n: e for n, e in L.items() if n not in tot}, G, sp)
        self._cache = {}

    def an(self, feld):
        c = self._cache.get(feld)
        if c is None:
            c = self._cache[feld] = self.lage.feuer_gesamt(feld) * EICHUNG
        return c

    def quellen(self, feld):
        """{Schuetzen-Nummer: Schaden je Takt} am Feld."""
        aus = {}
        sch = self.lage.schuetzen
        for i in self.lage._schuetzen_bei(feld):
            ort, r, erh, steht, art = sch[i]
            d2 = (ort[0] - feld[0]) ** 2 + (ort[1] - feld[1]) ** 2
            if d2 <= r * r and (erh or self.lage.linie_frei(ort, steht, feld)):
                aus[self.lage.schuetzen_nr[i]] = (
                    aus.get(self.lage.schuetzen_nr[i], 0.0) + SI.dps(art, math.sqrt(d2)) * EICHUNG
                )
        return aus


class Plan:
    def __init__(self, folge, schritte, fall, rest, sammel, beute=0.0):
        self.folge = folge  # [Ziel-Schluessel] - ("e", nr) Schuetze, ("g", nr) Gebaeude, ("o", (x, y)) Wegpunkt
        self.schritte = schritte  # [(Schluessel, Zellen, Takte, Schaden, n danach)]
        self.fall = fall  # Takt (ab Start), in dem das Hauptziel faellt - None, wenn die Gruppe vorher stirbt
        self.rest = rest  # Leben der Gruppe danach
        self.sammel = sammel  # Sammelpunkt: letztes Feld ohne Feuer auf dem ersten Weg
        self.beute = beute  # Kern 59: getoetete Gegner in Mitgliedern gleichen Goldes (Goldpreis / Goldpreis eines Mitglieds)

    def text(self):
        teile = [
            "%s %s: %d Takte, Schaden %.0f, danach %d" % (k[0], k[1], t, s, n)
            for k, _z, t, s, n in self.schritte
        ]
        return "%s -> faellt %s, Rest-Leben %.0f, Sammelpunkt %s | %s" % (
            [k for k in self.folge],
            "bei Takt %d" % self.fall if self.fall is not None else "NIE (Gruppe tot)",
            self.rest,
            self.sammel,
            "; ".join(teile),
        )


class Rechner:
    def __init__(self, L, G, sp, gelaende, wissen, typ=24, frei=None):
        self.L, self.G, self.sp, self.typ, self.wissen = L, G, sp, typ, wissen
        self.gitter = SF.Gitter(gelaende, [], zelle=ZELLE, frei=frei)
        self.gelaende = gelaende
        self.tempo = SW.takte_je_feld(typ, "trupp")
        self._feuer = {}
        self._wege = {}
        self.box = None
        self.zeitwert = (
            0.0  # Leben, das ein Takt wert ist (Leben der Gruppe / Horizont) - wie gruppe.rs
        )

    def ziel_feld(self, c):
        """Kern 54 (Probe 53) wie gruppe.rs ziel_feld: das begehbare Feld der Zelle, das der Mitte am naechsten liegt (Gelaende "." heisst
        begehbar mit Eingang, wegkarte.als_gelaende) - die Mitte (198, 278) lag im Holzfaeller 59, das Spiel verwarf den Laufbefehl. Ohne
        begehbares Feld die Mitte."""
        m, z, best = self.gitter.mitte(c), self.gitter.z, None
        for y in range(c[1] * z, c[1] * z + z):
            for x in range(c[0] * z, c[0] * z + z):
                if (
                    not (0 <= y < len(self.gelaende) and 0 <= x < len(self.gelaende[y]))
                    or self.gelaende[y][x] != "."
                ):
                    continue
                dx, dy = x - m[0], y - m[1]
                schl = (max(abs(dx), abs(dy)), dx * dx + dy * dy)
                if best is None or schl < best[0]:
                    best = (schl, (x, y))
        return best[1] if best else m

    def feuer(self, tot):
        f = self._feuer.get(tot)
        if f is None:
            f = self._feuer[tot] = Feuer(self.L, self.G, self.sp, tot)
        return f

    def _in_box(self, c):
        x0, y0, x1, y1 = self.box
        return x0 <= c[0] <= x1 and y0 <= c[1] <= y1

    def weg(self, tot, start, ziel, arbeit=0.0):
        """(Zellen, Takte, Schaden) des Wegs mit dem kleinsten Schaden von start nach ziel (Felder) - None ohne Weg."""
        g = self.gitter
        s, z = g.zelle_von(start), g.zelle_von(ziel)
        schl = (tot, s, z, round(arbeit))
        if schl in self._wege:
            return self._wege[schl]
        f = self.feuer(tot)
        tz = self.tempo * g.z
        dist, vor, q = {s: 0.0}, {}, [(0.0, s)]
        fertig = set()
        while q:
            d, c = heapq.heappop(q)
            if c in fertig:
                continue
            fertig.add(c)
            if c == z:
                break
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nc = (c[0] + dx, c[1] + dy)
                    if (
                        (not dx and not dy)
                        or not (0 <= nc[0] < g.n and 0 <= nc[1] < g.n)
                        or not self._in_box(nc)
                    ):
                        continue
                    if nc != z and not g.frei[nc[1]][nc[0]]:
                        continue  # das Ziel selbst (Gebaeude, Schuetze auf einem Gebaeude) darf unbegehbar sein
                    if (
                        nc == z
                    ):  # wie gruppe.rs (Kern 49): die Gruppe arbeitet von der Zelle davor aus
                        nd = d + f.an(g.mitte(c)) * STEHT * arbeit + self.zeitwert * tz + EPS
                    else:
                        nd = d + (f.an(g.mitte(nc)) + self.zeitwert) * tz + EPS
                    if nd < dist.get(nc, 1e18):
                        dist[nc], vor[nc] = nd, c
                        heapq.heappush(q, (nd, nc))
        if z not in fertig:
            self._wege[schl] = None
            return None
        zellen = [z]
        while zellen[-1] != s:
            zellen.append(vor[zellen[-1]])
        zellen.reverse()
        takte = (len(zellen) - 1) * tz
        schaden = sum(f.an(g.mitte(c)) * tz for c in zellen[1 : max(1, len(zellen) - 1)])
        self._wege[schl] = (zellen, takte, schaden)
        return self._wege[schl]

    def _ort(self, k):
        if k[0] == "e":
            e = self.L[k[1]]
            return (e["x"], e["y"])
        if k[0] == "g":
            g = self.G[k[1]]
            b = SI.GROESSE.get(g["typ"], 1)
            return (g["x"] + b // 2, g["y"] + b // 2)
        return k[1]

    def _arbeit(self, k, n):
        """Takte am Ziel fuer n Mitglieder."""
        if k[0] == "e":
            e = self.L[k[1]]
            return e.get("leben", 0) / max(n * self.wissen.dps(self.typ, e["typ"])[0], 1e-9)
        if k[0] == "g":
            from selfaware.baukasten import wirkung as WK

            g = self.G[k[1]]
            takte = self.wissen.gebaeude_takte(self.typ, g["typ"])[0]
            if takte is None:
                return None
            return takte * WK.rest_anteil(g["typ"], g.get("leben", 0)) / max(n, 1)
        return 0.0

    def simulieren(self, start, leben, einzel, folge):
        """Plan fuer die Folge [Schluessel ...]; das letzte Element ist das Hauptziel."""
        tot, ort, t, schritte, sammel, beute = frozenset(), start, 0.0, [], None, 0.0
        for i, k in enumerate(folge):
            arbeit_schaetzung = self._arbeit(k, max(1, math.ceil(leben / einzel))) or 0.0
            w = self.weg(tot, ort, self._ort(k), arbeit_schaetzung)
            if w is None:
                return Plan(folge, schritte, None, leben, sammel, beute)
            zellen, takte, schaden = w
            n = max(
                1, math.ceil((leben - schaden) / einzel)
            )  # wer unterwegs faellt, arbeitet am Ziel nicht mehr mit
            if i == 0:
                f = self.feuer(tot)
                sammel = self.ziel_feld(zellen[0])
                for c in zellen:
                    if f.an(self.gitter.mitte(c)) > 0:
                        break
                    sammel = self.ziel_feld(c)
            arbeit = self._arbeit(k, n)
            if arbeit is None:
                return Plan(folge, schritte, None, leben, sammel, beute)
            stand = self.gitter.mitte(zellen[-2]) if len(zellen) >= 2 else self._ort(k)
            schaden += (
                self.feuer(tot).an(stand) * STEHT * arbeit
            )  # von der Zelle vor dem Ziel aus (Kern 49)
            if k[0] == "e":  # Kern 62 wie gruppe.rs: das Ziel schlaegt zurueck
                schaden += self.wissen.dps(self.L.get(k[1], {}).get("typ"), self.typ)[0] * arbeit
            leben -= schaden
            t += takte + arbeit
            n_nach = max(0, math.ceil(leben / einzel)) if leben > 0 else 0
            schritte.append((k, zellen, takte + arbeit, schaden, n_nach))
            if leben <= 0:
                return Plan(folge, schritte, None, leben, sammel, beute)
            if k[0] == "e":
                tot = tot | {k[1]}
                g = GOLD.get(self.typ, 0)
                if g:  # Kern 59: der getoetete Schuetze zaehlt mit seinem Goldpreis (wie gruppe.rs simulieren)
                    beute += GOLD.get(self.L.get(k[1], {}).get("typ"), 0) / g
            if k[0] == "g" and GOLD.get(
                self.typ, 0
            ):  # Kern 60: das zerstoerte Gebaeude zaehlt mit seinem Wert
                beute += gebaeude_wert(self.G.get(k[1], {}).get("typ")) / GOLD[self.typ]
            ort = self._ort(k)
        return Plan(folge, schritte, t, leben, sammel, beute)

    @staticmethod
    def wert(p, einzel):
        """Wie gruppe.rs: Arbeit der Gruppe nach dem Fall bis zum Horizont = (Horizont - Fallzeit) x uebrige Mitglieder."""
        from selfaware.baukasten import wirkung as WK

        if p.fall is None:
            return -1.0e12 + p.rest  # wie gruppe.rs: stirbt die Gruppe, zaehlt, wie weit sie kommt
        return (WK.HORIZONT - p.fall) * (
            max(p.rest, 0.0) / einzel + p.beute
        )  # Kern 59: Beute zaehlt wie Mitglieder

    def planen(self, mitglieder, hauptziel, extra=()):
        """Bester Plan und alle gerechneten [(Plan)], bester zuerst. extra: weitere Folgen zum Vergleich (z. B. Daniels Weg)."""
        orte = [(self.L[n]["x"], self.L[n]["y"]) for n in mitglieder]
        start = (sum(p[0] for p in orte) // len(orte), sum(p[1] for p in orte) // len(orte))
        leben = float(sum(self.L[n].get("leben", 0) for n in mitglieder))
        einzel = max(self.L[n].get("leben", 0) for n in mitglieder) or 1.0
        ziel = self._ort(hauptziel)
        from selfaware.baukasten import wirkung as WK

        self.zeitwert, self._wege = leben / WK.HORIZONT, {}
        schuetzen = [
            n
            for n, e in self.L.items()
            if e.get("besitzer") not in (0, self.sp)
            and e["typ"] in SI.REICHWEITE
            and e.get("leben", 0) > 0
            and e.get("erreichbar", 1) == 1
        ]
        punkte = [start, ziel] + [(self.L[n]["x"], self.L[n]["y"]) for n in schuetzen]
        self.box = (
            max(0, (min(p[0] for p in punkte) - RAND) // ZELLE),
            max(0, (min(p[1] for p in punkte) - RAND) // ZELLE),
            (max(p[0] for p in punkte) + RAND) // ZELLE,
            (max(p[1] for p in punkte) + RAND) // ZELLE,
        )
        # Kandidaten: wer auf dem Weg ohne Toeten (und am Hauptziel) am meisten Schaden macht
        direkt = self.weg(frozenset(), start, ziel)
        beitrag = {}
        if direkt is not None:
            f = self.feuer(frozenset())
            tz = self.tempo * self.gitter.z
            for c in direkt[0][1:]:
                for nr, s in f.quellen(self.gitter.mitte(c)).items():
                    beitrag[nr] = beitrag.get(nr, 0.0) + s * tz
            arbeit = self._arbeit(hauptziel, len(mitglieder)) or 0.0
            for nr, s in f.quellen(ziel).items():
                beitrag[nr] = beitrag.get(nr, 0.0) + s * STEHT * arbeit
        kand = [("e", nr) for nr in sorted(schuetzen, key=lambda x: (-beitrag.get(x, 0.0), x))]
        plaene = [self.simulieren(start, leben, einzel, [hauptziel])]
        bester = self.wert(plaene[0], einzel)
        stufe = [[]]
        while (
            stufe
        ):  # wie gruppe.rs: weiter nur mit Folgen, die den besten Plan der Stufe davor schlagen
            neu = []
            for p in stufe:
                for k in kand:
                    if k in p:
                        continue
                    plan = self.simulieren(start, leben, einzel, p + [k, hauptziel])
                    plaene.append(plan)
                    neu.append((self.wert(plan, einzel), p + [k]))
            besser = [x for x in neu if x[0] > bester]
            if not besser:
                break
            # Kern 59 wie gruppe.rs: weiter nur die beste Folge der Stufe (mit Beute verbessert fast jeder Schuetze den Wert)
            b = max(besser, key=lambda x: x[0])
            bester = b[0]
            stufe = [b[1]]
        plaene += [self.simulieren(start, leben, einzel, list(x)) for x in extra]
        plaene.sort(key=lambda p: -self.wert(p, einzel))
        return plaene, kand, beitrag


# Kern 89 (Daniel 18.11.2026 22:59 "Ja, so bauen" auf "Sklaven nach Bedarf des Verteilers kaufen statt fest 12"; Lauf Rotkaeppchen Kern 88:
# hoechstens 12 Sklaven (Startschalter sklaven_soll=12), der Druck auf die Nahrung kam erst ab Takt ~22000): so viele Takte darf der Bedarf
# des Kerns alt sein - der Verteiler schreibt ihn alle neu_nach (50) Takte. STARTWERT
BEDARF_FRISCH = 20 * NEU_NACH


def sklaven_soll(basis, sklaven_ist, pfad, tick):
    """Kern 89: (Soll, offen) - Soll = vorhandene Sklaven + offene unbewachte Ziele aus gruppe_bedarf_<art>.txt, nie unter basis (dem
    Startschalter). Fehlt die Datei oder ist sie aelter als BEDARF_FRISCH Takte, bleibt basis (offen None)."""
    try:
        werte = {}
        for z in open(pfad, encoding="utf-8"):
            t = z.split()
            if len(t) >= 2:
                werte[t[0]] = int(t[1])
    except (OSError, ValueError):
        return basis, None
    if (
        "offen" not in werte
        or "tick" not in werte
        or not (0 <= tick - werte["tick"] <= BEDARF_FRISCH)
    ):
        return basis, None
    return max(basis, sklaven_ist + werte["offen"]), werte["offen"]


def _treffer():
    """Kern 132: gemessener Schaden je Treffer (Schuetzenart, Opferart) - leer, wenn die Messung fehlt."""
    import json as _json
    import os as _os

    from selfaware import workspace as _ws

    pfad = _os.path.join(_ws.DATA, "treffer_je_art.json")
    if not _os.path.exists(pfad):
        return {}
    return _json.load(open(pfad, encoding="utf-8")).get("paare", {})


def werte_text(typ=24, wissen=None):
    """gruppe_werte.txt fuer den Kern (gruppe.rs Werte::lesen): jeder Wert aus seiner Quelle hier, keiner im Kern fest."""
    from selfaware.baukasten import wirkung as WK
    from selfaware.micro.tasks import assassinen as AS

    w = wissen or WK.Wissen()
    z = [
        "# Kern 43 Gruppenangriff (docs/plans/Plan_Gruppenangriff.md) - geschrieben von baukasten/gruppenplan.werte_text",
        "eichung %g" % eichung(typ)[0],  # Kern 66: je Art (eichung_je_art.json)
        "eichung_steht %g" % eichung(typ)[1],
        "eigen %d" % typ,
        "brand %g" % BRAND,
        "sicht %g" % UNSICHTBAR.get(typ, 0),
        "folgt_auf %d" % FOLGT_AUF.get(typ, 0),
        *["mit %d" % t for t in MIT.get(typ, ())],
        "kein_schuetzenziel 1",
        "sammel_abstand %g" % SAMMEL_ABSTAND,
        "figur_abstand %g" % FIGUR_ABSTAND,
        "figur_steht %d" % FIGUR_STEHT,
        "flattern %d %d" % FLATTERN,
        "lord %d"
        % _lord_art(),  # Kern 61: der Lord als Ziel der Gruppe (UT_LORD), Wert = alles, was mit ihm faellt
        "tempo %g" % SW.takte_je_feld(typ, "trupp"),
        "zelle %d" % KERN_ZELLE,
        "korridor %d %d" % KORRIDOR,
        # Kern 147: Laufzeit am Hang nach der Spielregel - nur fuer Arten, bei denen sie an gemessenen Schritten belegt ist
        "hang %d" % (1 if typ in SW.HANG_BELEGT else 0),
        "rand %d" % RAND,
        "sammel_r %d" % SAMMEL_R,
        "neu_nach %d" % NEU_NACH,
        "wegpunkt_abstand %d" % SF.MAX_ABSTAND,
        "neu_ab_feldern %d" % NEU_AB_FELDERN,
        "weg_nach %d" % WEG_NACH,
        "nachsehen %d" % NACHSEHEN,
        "rest_min %g" % WK.REST_MIN,
        "horizont %g" % WK.HORIZONT,
    ]
    # Kern 117 (Daniel 22.11.2026 16:17/16:18): eine Fernkampfart (gemessene Erfassen-Reichweite, spielwerte.ERFASSEN_FERN) bekommt den
    # Fernkampf-Teil des Kerns - Ziel und Stand je Mitglied statt Gebaeudeangriff
    if SW.ERFASSEN_FERN.get(typ):
        z.append("fern %g" % SW.ERFASSEN_FERN[typ])
    # Kern 120 (Daniel 22.11.2026 16:50 "Deine räte" - der Kern verteidigt): Bedrohung = Feind bis BEI_GEBAEUDE an einem eigenen Gebaeude oder
    # sein Laufziel bis ZIEL_AM_GEBAEUDE - dieselbe Regel wie der Waechter (micro/rollen.py, seit 12.10.)
    from selfaware.micro import rollen as RO

    z += ["verteidigen_r %g" % RO.BEI_GEBAEUDE, "verteidigen_ziel_r %g" % RO.ZIEL_AM_GEBAEUDE]
    # Kern 164 (Daniel 24.11.2026 22:20 "den einfallenden angriff ... im keim ersticken"): ein Feind, der auf ein eigenes Gebaeude zulaeuft
    # (Laufziel bis ANMARSCH_R Felder davor), ist schon Bedrohung - Versuch 5: Laufziel 31 Felder vor der Eisenmine. Startwert eigene Wahl
    z.append("anmarsch_r %g" % ANMARSCH_R)
    for st, r in sorted(SI.REICHWEITE.items()):
        art = SI.SCHUETZE_ART.get(st)
        if art is None:
            continue
        z.append("schuetze %d %g" % (st, r))
        for i, grenze in enumerate(SI.BAENDER.get(art, ())):
            z.append("band %d %g %g" % (st, grenze, SI.RATE.get((art, i), SI.RATE_FREI)))
        z.append("dps_gegen %d %g" % (st, w.dps(typ, st)[0]))
        # Kern 132 (Lauf 131 Takt 7356): Schaden EINES Treffers dieser Schuetzenart gegen diese Art, gemessen aus der Spur
        # (tools/analysis/treffer_je_art.py -> data/research/treffer_je_art.json) - fehlt das Paar, gibt es keine Zeile
        tr = _treffer().get("%d %d" % (st, typ))
        if tr:
            z.append("treffer %d %g" % (st, tr["schaden"]))
        z.append(
            "gegenwehr %d %g" % (st, w.dps(st, typ)[0])
        )  # Kern 62: das Ziel schlaegt zurueck (wirkung.Wissen.dps)
    # Kern 62: der Lord - gemessener Schaden der Gruppe an ihm und seine Gegenwehr (Lauf Rotkaeppchen: vorher Ersatz 20 und keine Gegenwehr)
    z.append("dps_gegen %d %g" % (_lord_art(), w.dps(typ, _lord_art())[0]))
    z.append("gegenwehr %d %g" % (_lord_art(), w.dps(_lord_art(), typ)[0]))
    z.append("dps_gegen 0 %g" % WK.DPS_ERSATZ)
    if typ in UNSICHTBAR:
        z += ["waehlbar %d" % t for t in sorted(SI.WAEHLBAR)]
    z += ["wild %d" % t for t in WILD]
    # Kern 83: feindliche Nahkaempfer - ihr Schaden je Takt an einem Mitglied und unserer an ihnen (Duell, wirkung.Wissen.dps)
    for st in sorted(SI.NAHKAMPF):
        z.append("nahkampf %d %g" % (st, w.dps(st, typ)[0]))
        z.append("dps_gegen %d %g" % (st, w.dps(typ, st)[0]))
    for st in ARBEITER_WEHREN:  # Kern 94
        z.append("nahkampf %d %g %g" % (st, w.dps(st, typ)[0], ARBEITER_R))
        # Kern 149: Takte je Feld des Arbeiters - der Plan rechnet, wann er auf seinem Wegplan wo ankommt (ungemessene Arten: Ersatz 16)
        z.append("lauf_art %d %g" % (st, SW.takte_je_feld(st, "direkt")))
        z.append("dps_gegen %d %g" % (st, w.dps(typ, st)[0]))
    z += [
        "nah_reichweite %g" % NAH_REICHWEITE,
        "dichte %g" % DICHTE,
        "dichte_stand %g" % DICHTE_STAND,
        "stapel_max %d" % STAPEL_MAX,
        "aufgeben_nach %d" % AUFGEBEN_NACH,
        "halt %d" % HALT,
        "halt_nur_melden %d" % HALT_NUR_MELDEN,
        "rechenzeit_nur_melden %d" % RECHENZEIT_NUR_MELDEN,
        "halt_spiel %g" % HALT_SPIEL,
        "mit_anwesenden %d" % MIT_ANWESENDEN,
    ]
    # Kern 103: die Arten der Gruppe, die anzuenden - der Kern rechnet den Brand nur, wenn ein Mitglied so eines ist
    if BRENNT_BEIM_FALL:  # Kern 122
        z.append("brennt_beim_fall " + " ".join(str(a) for a in BRENNT_BEIM_FALL))
    zt = [a for a in (typ,) + tuple(MIT.get(typ, ())) if a in ZUENDER]
    if zt:
        z.append("zuenden " + " ".join(str(a) for a in zt))
    # Kern 74 (Daniel 18.11.2026 21:18): fuer den Sammelpunkt zaehlen nur bewaffnete Feinde (sicht.WAEHLBAR - kein Arbeiter); wandernde
    # Arbeiter liessen den Sammelpunkt im Lauf Kern 73 zwoelfmal wechseln
    z += ["bewaffnet %d" % t for t in sorted(SI.WAEHLBAR)]
    for st in sorted(SI.REICHWEITE):
        g = SW.gefahr(st)
        if g is not None:
            z.append("gefahr %d %g" % (st, g))
    # Kern 129 (22.11.2026): erhoeht/flach schreibt der Plan nicht mehr - der Kern rechnet die Sichtlinie des Spiels mit Hoehen je Feld
    z += ["gold %d %g" % (t, g) for t, g in sorted(GOLD.items())]
    for gt, b in sorted(SI.GROESSE.items()):
        z.append("groesse %d %d" % (gt, b))
        a = w.gebaeude_takte(typ, gt)[0]
        if a is not None:
            z.append("arbeit %d %g" % (gt, a))
        lm = WK.gebaeude_leben_max(gt)
        if lm:
            z.append("leben_max %d %g" % (gt, lm))
        if gt not in AS.WERT or gt in GEBAEUDE_NIE:
            z.append(
                "kein_folgeziel %d" % gt
            )  # nur Ziele mit Wert (dieselbe Liste wie Assassinen und Raid); Kern 60: Pennerhof u. a. nie
        elif gebaeude_wert(gt) > 0:
            z.append(
                "wert_gebaeude %d %g" % (gt, gebaeude_wert(gt))
            )  # Kern 60: Tausch-Wert des Gebaeudes
    # Kern 160 (Daniel 23.11.2026 22:50-23:05): Arbeiter nach dem Arbeiter-Modell (baukasten/wert.py) - Preis je Stueck, Fluss je Takt;
    # Ersatzzeit und Aufschlag frueh sind eigene Startwerte (Regler)
    from selfaware.baukasten import wert as WE
    from selfaware.strategy.bilanz import PREIS as _PREIS

    for at, a in sorted(WE.ARTEN.items()):
        z.append("arbeiter_wert %d %g %g" % (at, _PREIS.get(a["ware"], 0), WE.fluss_je_takt(at)))
    z += ["ersatz_takte %g" % WE.ERSATZ_TAKTE, "frueh %g %g" % (WE.FRUEH, WE.FRUEH_SKALA)]
    z.append("eigen_wert %g %g %g" % (WE.ANLAUF_SKALA, WE.KNAPP, WE.KNAPP_SKALA))  # Kern 161
    return "\n".join(z) + "\n"
