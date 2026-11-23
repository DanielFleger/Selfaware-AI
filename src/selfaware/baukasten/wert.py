# -*- coding: utf-8 -*-
"""Wertrechnung ueber das Wirtschaftsrennen (Daniel 23.11.2026 22:50 "wie viel Nahrung nicht in den kornspeicher kommt ... hatte er holz zum
tragen besonders early game ist das viel mehr wert", 22:57 "Arbeiter modell", 23:00 zu den Startwerten).

Ein Ziel ist so viel wert, wie der Gegnerwirtschaft dadurch fehlt: die Ware, die es gerade traegt oder lagert, und der Fluss, der bis zu seinem
Ersatz ausfaellt - frueh im Spiel mehr. Quellen:
- Menge je Gang und Zyklus je Arbeiterart: data/research/arbeiter_modell_20261117.json (gemessen Probe 33, Blatt Arbeiter-Modell 17.11.).
- Warenwert: Verkaufspreise der Liga (strategy/bilanz.PREIS, gemessen 05.10.) - Daniel 23:00 "kann sie natuerlich".
- Lagerinhalt des Gegners: nur geschaetzt aus gesehenen Ein- und Ausgaengen (FAIRNESS F4; Daniel 23:00 "nur das was er weiss").
- Gewicht frueher Ware: haengt an der Ersatzkraft des Gegners (Daniel 23:00 "wie viel gold der gegner ... um es zu ersetzen. Das muesste man
  kalibrieren"). Echtes Gegnergold ist verborgen (FAIRNESS R3) - die Ersatzkraft wird aus dem Gesehenen geschaetzt. FRUEH und FRUEH_SKALA sind
  EIGENE STARTWERTE, nicht gemessen; sie werden ueber die Wertungsseite kalibriert.
"""
import json
import os

from selfaware import workspace
from selfaware.strategy.bilanz import PREIS

MODELL = os.path.join(workspace.DATA, "arbeiter_modell_20261117.json")
FRUEH = 2.0         # EIGENER STARTWERT: frueh zaehlt eine Ware bis zu (1 + FRUEH)-fach
FRUEH_SKALA = 500.0  # EIGENER STARTWERT: bei so viel geschaetzter Gegner-Ersatzkraft (Gold) ist der Aufschlag auf die Haelfte gefallen
ERSATZ_TAKTE = 1500.0  # EIGENER STARTWERT, UNGEMESSEN: Takte, bis ein getoeteter Arbeiter ersetzt ist (neuer Bauer vom Lagerfeuer + Weg)
# Kern 161 (Daniel 23.11.2026 23:13 "einheiten die schon beim gegner sind sind natuerlich besonder wertvoll ... Spaeter wenn man mehr hat kann
# man auch hoehere risk/rewards eingehen"): eigene Einheit = Goldpreis x (1 + Anlauf-Takte vom eigenen Lord / ANLAUF_SKALA)
# x (1 + KNAPP / (1 + Armeewert / KNAPP_SKALA)). EIGENE STARTWERTE, nicht gemessen; Regler
ANLAUF_SKALA = 2000.0
KNAPP = 2.0
KNAPP_SKALA = 500.0


def _laden(pfad=MODELL):
    return {int(k): v for k, v in json.load(open(pfad, encoding="utf-8"))["arten"].items()}


ARTEN = _laden()


def fluss_je_takt(typ, arten=None):
    """Gold je Takt, das ein Arbeiter dieser Art liefert (Menge je Gang x Preis / Zyklus). 0 fuer Arten ohne Messung."""
    a = (arten or ARTEN).get(typ)
    if not a or not a["zyklus_takte"]:
        return 0.0
    return a["menge_je_gang"] * PREIS.get(a["ware"], 0) / a["zyklus_takte"]


def gewicht(ersatzkraft, frueh=FRUEH, skala=FRUEH_SKALA):
    """Aufschlag fuer fruehe Ware: 1 + frueh, faellt mit der geschaetzten Ersatzkraft des Gegners (Gold, das er gesehen erwirtschaftet hat)."""
    return 1.0 + frueh / (1.0 + max(0.0, ersatzkraft) / skala)


def wert_arbeiter(typ, ladung, ersatzkraft=0.0, ersatz_takte=ERSATZ_TAKTE, arten=None):
    """Wert eines feindlichen Arbeiters jetzt: getragene Ware + Fluss bis zum Ersatz, mal Aufschlag fuer fruehe Ware.
    ladung = Stueck, die er gerade traegt (Einheit.ladung, sichtbar)."""
    a = (arten or ARTEN).get(typ)
    getragen = ladung * PREIS.get(a["ware"], 0) if a else 0.0
    return (getragen + fluss_je_takt(typ, arten) * ersatz_takte) * gewicht(ersatzkraft)


def vorrat_geschaetzt(gesehen):
    """Lagerinhalt nur aus Gesehenem (FAIRNESS F4): gesehen = [(ware, +stueck | -stueck), ...] je beobachteter Lieferung oder Entnahme."""
    v = {}
    for ware, n in gesehen:
        v[ware] = max(0, v.get(ware, 0) + n)
    return v


def wert_lager(gesehen, zufluss_je_takt=0.0, neubau_takte=0.0, ersatzkraft=0.0):
    """Wert eines Lagers/Kornspeichers: geschaetzter Vorrat zum Preis + Zufluss (Gold je Takt), der bis zum Neubau nicht ankommt."""
    vorrat = sum(n * PREIS.get(w, 0) for w, n in vorrat_geschaetzt(gesehen).items())
    return (vorrat + zufluss_je_takt * neubau_takte) * gewicht(ersatzkraft)
