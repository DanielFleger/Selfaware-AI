"""Steckbrief je Einheitenart (baukasten/arten.py, Kern 117) - Daniel 22.11.2026 16:18: "eine dummy-test einheit aufstellen welche module
diese automatisch bekommt. Wenn ich dann später sage wir nutzen auch mönche dann haben diese einheiten automatisch solche module"."""

from selfaware.baukasten import arten as A
from selfaware.baukasten import gruppenplan as GP
from selfaware.micro.tasks import nahkampf as NK
from selfaware.micro.tasks import raids as RA
from selfaware.micro.tasks import vorstoss as VS
from selfaware.services import sicht as SI
from selfaware.services import spielwerte as SW


def namen(m):
    return [x[0] for x in m]


def test_moench_bekommt_die_nahkampf_module():
    m = namen(A.module(37))
    assert any(x.startswith("Nahkampf") for x in m), m
    assert "Sicher warten ohne Ziel" in m
    assert 37 in A.gruppe_arten()


def test_tunnelgraeber_ist_nahkaempfer_mit_tunnel():
    # Daniel 22.11.2026 16:45 "tunneler sind literllay ganau wie jede andere nahkampfeinheit nur dass sie zusätzlich noch einen tunnel bauen können"
    m = namen(A.module(5))
    assert any(x.startswith("Nahkampf") for x in m), m
    assert any("Tunnel" in x for x in m), m
    assert 5 in A.gruppe_arten()


def test_leitertraeger_und_ingenieur_kaempfen_nicht_haben_aber_ihren_zusatz():
    # Daniel 22.11.2026 16:50 "leiternträger und ingenieur können nicht kämpfen ingenieur können aber noch burggraben ausheben und leiterträger
    # [legen] leiter an burgmauern"
    for t, wort in ((29, "Leiter"), (30, "Burggraben")):
        assert A.module(t) == [] and t not in A.gruppe_arten()
        assert A.luecke(t).startswith("kaempft nicht")
        assert any(wort in x for x in namen(A.zusatz(t))), (t, A.zusatz(t))


def test_jede_kampfart_hat_module_oder_eine_luecke_mit_grund():
    for t in A.alle():
        e = A.eigenschaften(t)
        if e["kaempfer"]:
            assert A.module(t) or A.luecke(t), t
    assert A.luecke(A.lord()).startswith("der Lord")
    assert A.luecke(39).startswith("kaempft nicht")  # UT_S_CATAPULT
    g = A.gruppe_arten()
    assert 55 not in g and 71 not in g, (
        "Lord fuehrt die Lordwache, Sklaven laufen mit den Speertraegern"
    )
    assert {22, 24, 73, 74} <= set(g)


def test_dummy_art_bekommt_ihre_module_aus_den_eigenschaften(monkeypatch):
    namen_dummy = dict(A.alle())
    namen_dummy[99] = "UT_E_DUMMY"
    monkeypatch.setattr(SI, "WAEHLBAR", set(SI.WAEHLBAR) | {99})
    # ohne Reichweite: Nahkaempfer
    e = A.eigenschaften(99, namen_dummy)
    assert e["nah"] and not e["fern"]
    assert any(x.startswith("Nahkampf") for x in namen(A.module(99, e)))
    assert 99 in A.gruppe_arten(namen_dummy)
    assert "fern" not in GP.werte_text(99)
    # mit gemessener Reichweite: Fernkaempfer - dieselbe Art, nur die Eigenschaft geaendert
    monkeypatch.setitem(SW.ERFASSEN_FERN, 99, 30)
    e = A.eigenschaften(99, namen_dummy)
    m = namen(A.module(99, e))
    assert e["fern"] == 30 and not e["nah"]
    assert any(x.startswith("Fernkampf") for x in m) and not any(
        x.startswith("Nahkampf") for x in m
    )
    assert "\nfern 30\n" in GP.werte_text(99)


def test_kein_kaempfer_keine_module(monkeypatch):
    namen_dummy = {98: "UT_E_DUMMY2"}
    e = A.eigenschaften(98, namen_dummy)
    assert (
        not e["kaempfer"]
        and A.module(98, e) == []
        and A.luecke(98, e) == "kein Kaempfer (nicht waehlbar)"
    )


def test_fernkaempfer_im_kern_fuehrt_weder_vorstoss_noch_reiter(monkeypatch):
    L = {
        1: dict(besitzer=2, typ=22, x=10, y=10, leben=100),
        2: dict(besitzer=2, typ=74, x=10, y=10, leben=100),
        3: dict(besitzer=2, typ=70, x=10, y=10, leben=100),
    }
    v = VS.Vorstoss.__new__(VS.Vorstoss)
    v.sp = 2
    r = RA.Reiterjagd.__new__(RA.Reiterjagd)
    r.sp = 2
    monkeypatch.setattr(NK, "KERN_GRUPPE", set())
    assert v._meine(L) == {1, 3} and r.einheiten(L) == {2}
    monkeypatch.setattr(NK, "KERN_GRUPPE", {22, 74})
    assert v._meine(L) == {3}, "Art 22 fuehrt der Kern"
    assert r.einheiten(L) == set(), "Art 74 fuehrt der Kern"


def test_waechter_gibt_kern_arten_ab():
    # Kern 120 (Daniel 22.11.2026 16:50 "Deine räte"): ein Chef je Einheit
    from selfaware.micro import rollen as RO

    L = {
        1: dict(besitzer=2, typ=24, leben=10),
        2: dict(besitzer=2, typ=55, leben=10),
        3: dict(besitzer=1, typ=24, leben=10),
    }
    assert RO.kern_einheiten(L, 2, {24, 73}) == {1}, (
        "nur eigene Einheiten der Kern-Arten - der Lord bleibt beim Waechter"
    )
    assert RO.kern_einheiten(L, 2, set()) == set()


def test_werte_tragen_die_verteidigung():
    from selfaware.micro import rollen as RO

    t = GP.werte_text(24)
    assert (
        "\nverteidigen_r %g\n" % RO.BEI_GEBAEUDE in t
        and "\nverteidigen_ziel_r %g\n" % RO.ZIEL_AM_GEBAEUDE in t
    )


def test_werte_tragen_brand_beim_fall():
    # Kern 122 (Lauf 121 Takt 4110): BT_OXTETHER (4) brennt beim Fall - gemessen 3 von 3
    assert 4 in GP.BRENNT_BEIM_FALL
    assert "\nbrennt_beim_fall 4\n" in GP.werte_text(24)
