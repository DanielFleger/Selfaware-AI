# -*- coding: utf-8 -*-
"""Brandschutz B1 (macro/brandschutz.py) und B3 (services/gefahrenzone.py) - Daniel 24.11.2026 19:56, 21:47 "Ja, so bauen".
Sandkasten 24.11.: brennender Soeldnerposten haelt das Feuer ueber 1.500 Takte; Huetten 1 Feld weg brennen nach 16-33 Takten, 3 Felder nach
502-940; Abriss im ersten Brandtakt angenommen und senkt das Bodenfeuer (178-228 statt 269-301)."""

from selfaware.macro import brandschutz as BS
from selfaware.services import gefahrenzone as GZ

SP = 3
KANTE = {8: 5, 1: 4, 41: 7, 10: 5, 19: 4}


def g(typ, x, y, feuer=0, besitzer=SP, uid=None):
    return {
        "besitzer": besitzer,
        "typ": typ,
        "x": x,
        "y": y,
        "feuer": feuer,
        "uid": uid or x * 1000 + y,
    }


def test_brennendes_eigenes_gebaeude_wird_sofort_abgerissen():
    b, gesendet = BS.Brandschutz(SP), []
    G = {25: g(8, 290, 130, feuer=3), 26: g(1, 295, 130), 30: g(8, 100, 100, feuer=5, besitzer=1)}
    aus = b.schritt(
        G,
        1000,
        lambda nr: gesendet.append(nr) or ["ABREISSEN Tick 1000: Nr %d - abgesetzt=true" % nr],
    )
    assert gesendet == [25], (
        "nur das eigene brennende Gebaeude, nicht das feindliche, nicht das kalte daneben"
    )
    assert "BRAND: Gebaeude Nr 25" in aus[0] and "abgesetzt=true" in aus[0]
    assert b.schritt(G, 1050, gesendet.append) == [] and gesendet == [25], "nicht jede Runde erneut"
    b.schritt(G, 1000 + BS.WIEDERHOLEN, gesendet.append)
    assert gesendet == [25, 25], "steht es nach WIEDERHOLEN Takten noch, wird erneut abgerissen"


def test_lager_kornspeicher_bergfried_nie_abgerissen_aber_gemeldet():
    b, gesendet = BS.Brandschutz(SP), []
    G = {1: g(41, 224, 282, feuer=2), 2: g(10, 200, 200, feuer=2), 3: g(19, 210, 210, feuer=2)}
    aus = b.schritt(G, 1000, gesendet.append)
    assert gesendet == [] and len(aus) == 3 and all("nicht abgerissen" in z for z in aus)
    assert b.schritt(G, 1100, gesendet.append) == [], "eine Meldung je Brand"
    assert len(b.braende) == 3


def test_kein_neubau_im_brand_und_abstand_zum_soeldnerposten():
    z = GZ.Gefahrenzonen(SP, groesse=lambda typ: KANTE.get(typ, 3))
    G = {25: g(8, 290, 130), 40: g(1, 200, 200, feuer=4)}
    z.runde(1000, G, boden=[(150, 150)])
    assert not z.erlaubt(1, 203, 203), "neben einem brennenden Haus"
    assert not z.erlaubt(1, 150, 152), "neben Bodenfeuer"
    assert z.erlaubt(1, 260, 250), "weit weg"
    assert not z.erlaubt(1, 290 + 5 + 3, 130), (
        "3 Felder neben dem Soeldnerposten (Sandkasten: Feuer nach ~500 Takten)"
    )
    assert z.erlaubt(1, 290 + 5 + GZ.ABSTAND_DAUER, 130), "mit voller Luecke erlaubt"
    assert any(r[0] <= 203 <= r[2] and r[1] <= 203 <= r[3] for r in z.rechtecke()), (
        "der Planer sieht die Brandstelle als Sperrflaeche"
    )
    z.runde(2000, {25: g(8, 290, 130)}, boden=[])
    assert z.erlaubt(1, 203, 203), "aus dem Brand ist wieder Bauplatz"
