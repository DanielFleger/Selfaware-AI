# -*- coding: utf-8 -*-
"""Wertrechnung ueber das Wirtschaftsrennen (baukasten/wert.py; Daniel 23.11.2026 22:50-23:00)."""

import pytest

from selfaware.baukasten import wert as W


def test_holzfaeller_mit_ladung_ist_mehr_wert_als_ohne():
    # Daniel 22:50 "cool du hast einen holzfaeller gekillt aber was bringt er dir? Hatte er holz zum tragen"
    ohne, mit = W.wert_arbeiter(3, 0), W.wert_arbeiter(3, 18)
    assert mit - ohne == pytest.approx(18 * 1 * W.gewicht(0.0))
    assert ohne > 0, "auch ohne Ladung fehlt dem Gegner der Fluss bis zum Ersatz"


def test_fluss_aus_dem_arbeiter_modell():
    # Holzfaeller (Art 3): 18 Holz je Gang, Zyklus 3917 Takte, Holz 1 Gold (Probe 33 / Liga-Preise)
    assert W.ARTEN[3]["ware"] == "holz" and W.ARTEN[3]["menge_je_gang"] == 18
    assert W.fluss_je_takt(3) == pytest.approx(18 / 3917)
    assert W.fluss_je_takt(999) == 0.0, "Art ohne Messung liefert nichts"


def test_fruehe_ware_zaehlt_mehr():
    # Daniel 23:00 "Am Anfang natuerlich viel mehr spaeter immer noch wichtig aber viel weniger"
    assert W.gewicht(0) == pytest.approx(1 + W.FRUEH)
    assert W.gewicht(W.FRUEH_SKALA) == pytest.approx(1 + W.FRUEH / 2)
    assert 1.0 < W.gewicht(100000) < 1.05


def test_kornspeicher_nur_aus_gesehenem():
    # Daniel 23:00 "nur das was er weiss also alle ressourcen die eindeutig rein oder rausgekommen sind"
    gesehen = [("apfel", 5), ("apfel", 4), ("apfel", -3)]
    assert W.vorrat_geschaetzt(gesehen) == {"apfel": 6}
    assert W.wert_lager(gesehen) == pytest.approx(6 * 3 * W.gewicht(0))
    assert W.vorrat_geschaetzt([("apfel", -5)]) == {"apfel": 0}, "nie weniger als nichts"


def test_werte_zeilen_fuer_den_kern_kern160():
    # Kern 160: jede gemessene Arbeiterart geht mit Preis je Stueck und Fluss je Takt an den Kern, dazu Ersatzzeit und Aufschlag frueh
    from selfaware.baukasten import gruppenplan as GP

    zeilen = GP.werte_text(22).splitlines()
    assert "arbeiter_wert 3 1 %g" % W.fluss_je_takt(3) in zeilen
    assert (
        "ersatz_takte %g" % W.ERSATZ_TAKTE in zeilen
        and "frueh %g %g" % (W.FRUEH, W.FRUEH_SKALA) in zeilen
    )
    # Kern 161: Wert eigener Einheiten (Anlauf, Knappheit)
    assert "eigen_wert %g %g %g" % (W.ANLAUF_SKALA, W.KNAPP, W.KNAPP_SKALA) in zeilen
