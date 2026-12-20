"""Steckbrief je Einheitenart - eine Stelle, aus der jede Art ihre Kern-Module bekommt (docs/plans/Plan_Jede_Einheit_Dynamisch.md, Punkt 5).

Daniel 22.11.2026 16:18: "mit alle meine ich nicht alle die jetzt gerade genutzt werden sondern auch alle einheiten die noch nicht genutzt
werden ... eine dummy-test einheit aufstellen welche module diese automatisch bekommt. Wenn ich dann später sage wir nutzen auch mönche dann
haben diese einheiten automatisch solche module".

Jede Eigenschaft kommt aus ihrer Quelle, keine Art steht hier fest in einer Liste:
  Name           data/research/enums_einheit_gebaeude.txt (aus dem Spiel exportiert)
  Kaempfer       sicht.WAEHLBAR - Arten, die ein Spieler auswaehlen und befehlen kann
  Fernkampf      spielwerte.ERFASSEN_FERN - gemessene Erfassen-Reichweite (S9, 08.11.2026)
  Belagerung     Kampfart "geraet" im Einheiten-Katalog (einheiten.ARTEN: Leiter, Ingenieur), sonst Name UT_S_* - kein eigener Kampf
  Nahkampf       Kaempfer ohne Fernkampf, ohne Belagerung, nicht der Lord (den fuehrt die Lordwache)
  Zusatz         was eine Art dazu kann (einheiten.Art.zusatz, z. B. Tunnelgraeber: Tunnel - Daniel 22.11.2026 16:45)
  Sonderregeln   gruppenplan.ZUENDER (L132), gruppenplan.UNSICHTBAR (L75), gruppenplan.MIT (Kern 79, gleich schnell gemessen)
  Gold, Tempo    gruppenplan.GOLD (aus dem Spiel gelesen), spielwerte.takte_je_feld (gemessen oder Ersatz - steht dabei)
Daraus: module(typ) - welche Module die Art im Kern hat -, gruppe_arten() - welche Arten der Kern als Gruppe fuehrt (raid.GRUPPE_ARTEN).
Ohne Spiel pruefbar (tests/test_arten.py).
"""

import os
import re

from selfaware import workspace
from selfaware.baukasten import einheiten as EH
from selfaware.baukasten import gruppenplan as GP
from selfaware.services import sicht as SI
from selfaware.services import spielwerte as SW

ENUMS = os.path.join(workspace.DATA, "enums_einheit_gebaeude.txt")
LORD_NAME = "UT_LORD"
# Zusatz-Faehigkeiten: Name im Blatt - einen eigenen Teil im Kern hat noch keine
ZUSATZ = {
    "tunnel": "Zusatz: Tunnel graben (im Kern noch kein eigener Teil)",
    "leiter": "Zusatz: Leiter an Burgmauern anlegen (im Kern noch kein eigener Teil)",
    "graben": "Zusatz: Burggraben ausheben (im Kern noch kein eigener Teil)",
}

# Module, die jede Kern-Gruppe hat (gruppe.rs), mit dem Kern, der sie gebaut hat
GEMEINSAM = (
    ("Gruppe und Plan je Takt", "Kern 43"),
    ("Wege um Feuer und Gefahr", "Kern 64/83"),
    ("Halt bei Tod oder unerwartetem Schaden", "Kern 93/104/114"),
    ("Sicher warten ohne Ziel", "Kern 115"),
    ("Neu rechnen bei Lageaenderung (Feind, Unterstuetzung)", "Kern 112/113"),
    ("Kein fester Rueckzug, keine Zielsperre", "Kern 112/116"),
    ("Verteidigung: Feind an eigenen Gebaeuden ist ein Ziel mit Wert", "Kern 120"),
)
NAHKAMPF_MODULE = (
    ("Nahkampf: Gebaeude und Lord angreifen, Folgeziele", "Kern 43-61"),
    ("Sammeln und Welle", "Kern 67/69/109"),
    ("Truppen je Ziel (Verteiler)", "Kern 86/112"),
)
FERNKAMPF_MODULE = (
    (
        "Fernkampf: Ziel nach Wert, Stand in Reichweite ausserhalb der Gefahr, Ausweichen",
        "Kern 117",
    ),
)


def alle():
    """{Art: Name} aller Einheitenarten des Spiels (UnitType), aus dem Export."""
    aus = {}
    for z in open(ENUMS, encoding="utf-8"):
        m = re.match(r"ENUM UnitType (\w+) = (\d+)", z.strip())
        if m:
            aus[int(m.group(2))] = m.group(1)
    return aus


_NAMEN = alle()


def lord():
    return next(t for t, n in _NAMEN.items() if n == LORD_NAME)


def mitlaeufer():
    """Arten, die in der Welle einer anderen Art mitlaufen (gruppenplan.MIT) -> diese andere Art."""
    return {m: a for a, ms in GP.MIT.items() for m in ms}


def eigenschaften(typ, namen=None):
    """Steckbrief der Art: jede Eigenschaft mit ihrem Wert; Quelle siehe Modulkopf."""
    namen = namen if namen is not None else _NAMEN
    name = namen.get(typ, "unbekannt")
    kaempfer = typ in SI.WAEHLBAR
    reich = SW.ERFASSEN_FERN.get(typ)
    # Daniel 22.11.2026 16:45: der Name entscheidet nicht (vorher galten Tunnelgraeber nach dem Namen als Werkzeug) - die Kampfart im Katalog
    katalog = EH.ARTEN.get(typ)
    belagerung = katalog.kampf == "geraet" if katalog is not None else name.startswith("UT_S_")
    ist_lord = name == LORD_NAME
    nah = kaempfer and reich is None and not belagerung and not ist_lord
    return {
        "typ": typ,
        "name": name,
        "kaempfer": kaempfer,
        "fern": reich,
        "nah": nah,
        "belagerung": belagerung,
        "lord": ist_lord,
        "zusatz": tuple(katalog.zusatz) if katalog is not None else (),
        "zuender": typ in GP.ZUENDER,
        "unsichtbar": typ in GP.UNSICHTBAR,
        "mit_in": mitlaeufer().get(typ),
        "gold": GP.GOLD.get(typ),
        "tempo": SW.takte_je_feld(typ, "trupp"),
        "tempo_gemessen": (SW._befehl("trupp"), typ) in SW.W["tempo"],
    }


def module(typ, e=None):
    """[(Modul, Quelle)] der Art im Kern - leer, wenn der Kern sie nicht fuehrt (mit Grund in luecke())."""
    e = e or eigenschaften(typ)
    if not (e["nah"] or e["fern"]):
        return []
    m = list(GEMEINSAM) + list(FERNKAMPF_MODULE if e["fern"] else NAHKAMPF_MODULE)
    if e["zuender"]:
        m.append(("Zuenden: Brand des angegriffenen Gebaeudes im Plan", "Kern 102/103"))
    if e["unsichtbar"]:
        m.append(("Unsichtbar bis ein bewaffneter Feind nah ist", "Kern 65"))
    if e["mit_in"] is not None:
        m.append(("Laeuft in der Welle der Art %d mit" % e["mit_in"], "Kern 79"))
    for z in e["zusatz"]:
        m.append((ZUSATZ.get(z, "Zusatz: %s" % z), "Daniel 22.11.2026 16:45"))
    return m


def zusatz(typ, e=None):
    """[(Faehigkeit, Quelle)] einer Art, die der Kern nicht fuehrt - was sie trotzdem kann (Leiter, Graben)."""
    e = e or eigenschaften(typ)
    return [(ZUSATZ.get(z, "Zusatz: %s" % z), "Daniel 22.11.2026 16:45/16:50") for z in e["zusatz"]]


def luecke(typ, e=None):
    """Warum der Kern die Art (noch) nicht fuehrt - None, wenn er sie fuehrt."""
    e = e or eigenschaften(typ)
    if module(typ, e):
        return None
    if e["lord"]:
        return "der Lord - ihn fuehrt die Lordwache"
    if e["belagerung"]:
        return "kaempft nicht (Daniel 22.11.2026 16:50) - Belagerung/Werkzeug, noch kein eigener Teil im Kern"
    if not e["kaempfer"]:
        return "kein Kaempfer (nicht waehlbar)"
    return "keine Eigenschaft bekannt"


def gruppe_arten(namen=None):
    """Arten, die der Kern als eigene Gruppe fuehrt: jede Nah- oder Fernkampfart, ohne Lord und ohne Mitlaeufer (die laufen in der Welle
    ihrer Art mit, Kern 79)."""
    namen = namen if namen is not None else _NAMEN
    mit = mitlaeufer()
    return tuple(sorted(t for t in namen if t not in mit and module(t, eigenschaften(t, namen))))
