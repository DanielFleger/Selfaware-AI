# -*- coding: utf-8 -*-
"""Schlafwerbung W1 (macro/schlafwerbung.py; Daniel 24.11.2026 23:05 "Wir schlaefern einfach z.B. Eisenminen oder andere gebaeude ein
rekrutieren und lassen dann die bauern diese gebaeude wieder besetzen", 23:20 "Ja, so starten"). Messung W0: Wissensregister L188."""

from selfaware.macro import schlafwerbung as SW

WACH = {5: 0, 20: 0}
SCHLAEFT = {5: 1, 20: 1}


def test_viel_gold_wenig_bauern_legt_schlafen_dann_werben_und_wecken():
    s = SW.Schlafwerbung(3)
    b, t = s.schritt(1000, gold_frei=10000, feuer=2, schlaf=WACH, posten=81)
    assert b == [("schlaf", 5), ("schlaf", 20)] and "schlafen gelegt" in t[0]
    # naechste Runde (W0: 139-144 Bauern am Feuer): anwerben, so viele Feuer und Gold erlauben, dann wecken
    b, t = s.schritt(1400, gold_frei=10000, feuer=140, schlaf=SCHLAEFT, posten=81)
    assert b.count(("werbe", SW.REITER, 81)) == 133, "10000 // 75 = 133 bezahlbar, 140 am Feuer"
    assert b[-2:] == [("schlaf", 5), ("schlaf", 20)], "im selben Schritt geweckt"
    assert "133 Berittener Bogenschuetze angeworben" in t[0] and s.seit is None


def test_gegenprobe_genug_bauern_oder_wenig_gold_kein_schlaf():
    s = SW.Schlafwerbung(3)
    assert s.schritt(1000, gold_frei=10000, feuer=133, schlaf=WACH, posten=81) == ([], []), (
        "Feuer reicht fuer alles Gold: nicht schlafen"
    )
    assert s.schritt(1000, gold_frei=74, feuer=0, schlaf=WACH, posten=81) == ([], []), (
        "kein Kopf bezahlbar"
    )
    b, _t = s.schritt(1000, gold_frei=75, feuer=0, schlaf=WACH, posten=81)
    assert b == [("schlaf", 5), ("schlaf", 20)], (
        "Daniel 23:35 nur Gold: ein bezahlbarer Kopf reicht"
    )
    assert SW.Schlafwerbung(3).schritt(
        1000, gold_frei=10000, feuer=0, schlaf=WACH, posten=None
    ) == ([], []), "ohne Posten nie"


def test_waechter_weckt_fremden_und_zu_langen_schlaf():
    s = SW.Schlafwerbung(3)
    b, t = s.schritt(1000, gold_frei=0, feuer=0, schlaf={5: 1, 20: 0}, posten=81)
    assert (
        b == [("schlaf", 5)] and "SCHLAF-WAECHTER" in t[0] and "nicht von der Schlafwerbung" in t[0]
    )
    s.schritt(1000, gold_frei=10000, feuer=0, schlaf=WACH, posten=81)
    b, t = s.schritt(
        1000 + SW.SCHLAF_MAX + 1, gold_frei=10000, feuer=140, schlaf=SCHLAEFT, posten=81
    )
    assert ("werbe", SW.REITER, 81) not in b and "schlief" in t[0], (
        "zu lang: erst wecken, nicht werben"
    )


def test_ohne_erlaubnis_wird_trotzdem_geweckt():
    """Faellt die Erlaubnis weg (Hunger, kein Posten), waehrend die Arten schlafen: der Lenker gibt posten=None - geweckt wird trotzdem."""
    s = SW.Schlafwerbung(3)
    s.schritt(1000, gold_frei=10000, feuer=0, schlaf=WACH, posten=81)
    b, _t = s.schritt(1400, gold_frei=10000, feuer=140, schlaf=SCHLAEFT, posten=None)
    assert b == [("schlaf", 5), ("schlaf", 20)]


def test_schlaf_adresse_wie_gemessen():
    assert SW.schlaf_adresse(3, 5) == 0x0115DF8C + 3 * 0x39F4 + 5
