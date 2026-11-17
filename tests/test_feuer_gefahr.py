"""Daniel 17.11.2026 20:17 ("ein assassine ist durch feuer und verbrannt") und 20:20 ("Ja, einbauen"): Feuer ist Gefahr fuer jede
Einheit - in der Wegfuehrung (Gefahr.an) und im Gitter der Assassinen (schussfeld.Gitter)."""

from selfaware.micro import wegfuehrung as WF
from selfaware.services import schussfeld as SF


def test_feuerfelder_um_brennendes_gebaeude_und_bodenfeuer():
    G = {
        1: {"typ": 3, "x": 100, "y": 100, "besitzer": 2, "feuer": 50},
        2: {"typ": 3, "x": 150, "y": 150, "besitzer": 2, "feuer": 0},
    }
    f = WF.feuer_felder(G, [(10, 10)])
    assert (100 - WF.FEUER_R, 100) in f and (100, 100) in f and (10, 10) in f
    assert (100 - WF.FEUER_R - 1, 100) not in f  # 4 Felder daneben: gemessen kein Schaden ab 5
    assert (150, 150) not in f  # brennt nicht


def test_gefahr_zaehlt_feuer_am_ort():
    G = {
        1: {"typ": 3, "x": 100, "y": 100, "besitzer": 1, "feuer": 50}
    }  # auch ein eigenes brennendes Gebaeude
    g = WF.Gefahr({}, G, 1, boden=[(30, 30)])
    assert g.an((101, 101)) == WF.FEUER_GEFAHR >= 1
    assert g.an((30, 30)) == WF.FEUER_GEFAHR
    assert g.an((60, 60)) == 0


def test_gitter_der_assassinen_kennt_feuer():
    feuer = WF.feuer_felder({1: {"typ": 3, "x": 100, "y": 100, "besitzer": 2, "feuer": 9}})
    g = SF.Gitter(None, [], feuer=feuer)
    c = (100 // SF.ZELLE, 100 // SF.ZELLE)
    assert g.schaden_je_tick(c) >= 1
    assert SF.Gitter(None, []).schaden_je_tick(c) == 0  # Gegenprobe: ohne Feuer keine Gefahr
