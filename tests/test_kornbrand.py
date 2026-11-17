"""Plan_Kornbrand.md (Daniel 17.11.2026 19:51 "frame 1 soeldnerposten sofort sklaven ausbilden mit den speertraegern vor rennen und
kornspeicher angreifen", 19:59 "gerne"): Sklaven zuerst, solange frueh; Sklaven folgen den Nahkaempfern und zuenden erst am Ziel."""

from selfaware.baukasten import raid as RB
from selfaware.micro.tasks import raids as RA
from selfaware.micro.unit_log import Action

ASSASSINE = RB.ASSASSINE


def _lage(**f):
    w = {
        "runde": 2,
        "gold": 80,
        "ruecklage": 500,
        "ruecklage_soeldner": 500,
        "feuer": 6,
        "endspurt": False,
        "soeldner_erlaubt": True,
        "assassine_erlaubt": True,
        "sklaven": 0,
        "reiter": RA.REITER_SOLL,
        "schleuderer": RA.DECKUNG_SOLL,
    }
    w.update(f)
    return RB.Lage(**w)


def test_frueh_kauft_sklaven_zuerst_in_jeder_runde_ohne_ruecklage():
    """Takt ~1.000 (gemessen Probe 35b): Gold 80, Bau-Ruecklage hoch, gerade Runde, 6 Bauern am Feuer -> 4 Sklaven (FEUER_MIN bleiben)."""
    k = RB.RaidBestellungAlles().schritt(_lage(frueh=True))
    assert k and k[0] == (
        RA.SKLAVE,
        min(80 // RA.SKLAVE_GOLD, 6 - RA.FEUER_MIN, RA.SKLAVEN_SOLL),
    ), k
    assert all(t != ASSASSINE for t, _ in k)  # die Bauern gingen an die Sklaven


def test_ohne_frueh_bleibt_es_wie_vorher():
    """Gegenprobe: dieselbe Lage ohne frueh kauft in gerader Runde unter der Ruecklage nichts (altes Verhalten)."""
    assert RB.RaidBestellungAlles().schritt(_lage(frueh=False)) == []


def test_frueh_bis_zum_soll_und_danach_wie_vorher():
    k = RB.RaidBestellungAlles().schritt(
        _lage(
            frueh=True,
            sklaven=RA.SKLAVEN_SOLL,
            gold=1000,
            ruecklage=0,
            ruecklage_soeldner=0,
            feuer=20,
        )
    )
    assert all(t != RA.SKLAVE for t, _ in k) and (ASSASSINE, 1000 // RB.ASSASSINE_GOLD) in k


class _Weg:
    def __init__(self):
        self.auftraege = {}

    def status(self, s):
        return None

    def fuehre(self, s, art, ziel, zweck="", trotz=False):
        self.auftraege[s] = (art, ziel, trotz)

    def loslassen(self, s):
        self.auftraege.pop(s, None)


class _NieFeuer:
    def neue_runde(self, L, G):
        pass

    def unter_feuer(self, nr, e):
        return False


def _brand():
    t = RA.Brandtrupp(1, lambda nr: 0)
    t.schuss = _NieFeuer()
    t.weg = _Weg()
    return t


G = {
    500: {"typ": RA.KORNSPEICHER, "x": 200, "y": 209, "besitzer": 2},
    900: {"typ": RA.PENNERHOF, "x": 200, "y": 200, "besitzer": 2},
}


def _L():
    return {
        1: {"typ": RA.SKLAVE, "x": 10, "y": 10, "besitzer": 1, "leben": 15000},
        2: {"typ": RA.SKLAVE, "x": 11, "y": 10, "besitzer": 1, "leben": 15000},
    }


def test_sklaven_folgen_der_begleitung_und_zuenden_noch_nicht():
    t = _brand()
    t.begleit = {"ziel": 500, "punkt": (120, 150), "am_ziel": False, "leute": 7}
    t.schritt(_L(), G, lambda *a, **k: None)
    assert t.ziel == {1: 500, 2: 500}
    assert t.weg.auftraege[1] == ("ort", (120, 150), False) and t.weg.auftraege[2][0] == "ort"
    assert t.absicht[1][0] == Action.MOVE_TO_STAGING and t.absicht[1][2] == "follows_escort"


def test_begleitung_am_ziel_dann_zuenden_trotz_gefahr():
    t = _brand()
    t.begleit = {"ziel": 500, "punkt": (199, 207), "am_ziel": True, "leute": 5}
    t.schritt(_L(), G, lambda *a, **k: None)
    assert t.weg.auftraege[1] == ("gebaeude", 500, True), t.weg.auftraege
    assert t.absicht[1][0] == Action.SET_FIRE


def test_ohne_begleitung_geht_der_sklave_gleich_ohne_schwarm():
    """KORN_SCHWARM = 1 (Daniel: die 8 faellt weg): auch ein einzelner Sklave geht sofort aufs Pennerhof-Ziel."""
    t = _brand()
    t.schritt({1: _L()[1]}, G, lambda *a, **k: None)
    assert t.ziel == {1: 500} and t.weg.auftraege[1][0] == "gebaeude"


class _NK:
    def __init__(self, mitglieder, ziel):
        self.mitglieder, self.ziel = set(mitglieder), dict(ziel)


def _einsatz(nk):
    e = RB.RaidEinsatz.__new__(RB.RaidEinsatz)
    e.brand = _brand()
    e.nahkampf = nk
    return e


def test_begleitung_nennt_mitte_und_am_ziel_und_frueh():
    L = {
        10: {"typ": 24, "x": 150, "y": 160, "besitzer": 1, "leben": 12500},
        11: {"typ": 24, "x": 152, "y": 162, "besitzer": 1, "leben": 12500},
        12: {"typ": 24, "x": 30, "y": 30, "besitzer": 1, "leben": 12500},
    }
    e = _einsatz(_NK({10, 11, 12}, {10: ("g", 500), 11: ("g", 500), 12: ("g", 77)}))
    b = e.begleitung(L, G)
    assert b == {"ziel": 500, "punkt": (151, 161), "am_ziel": False, "leute": 2}
    assert e.frueh(L, G)
    L[11].update(x=201, y=210)
    assert e.begleitung(L, G)["am_ziel"]
    # Gegenprobe: kein Nahkaempfer mehr am Leben -> weder Begleitung noch frueh
    for n in L:
        L[n]["leben"] = 0
    assert e.begleitung(L, G) is None and not e.frueh(L, G)


def test_sklaven_fuehrt_der_nahkampf_raid_nicht_der_brandtrupp():
    """Daniel 17.11.2026 20:13 ("bitte mache mehr von dem was funktioniert" - die Speertraeger kommen durch): ein bestellter Sklave wird
    Mitglied des Nahkampf-Raids (Ziel nach Wert x Erfolg, sicherer Weg); der Brandtrupp im Raid-Einsatz fuehrt keine Sklaven mehr."""
    from selfaware.micro.tasks import nahkampf as NK

    nk = NK.NahkampfRaid(1)
    nk._aufnehmen({7: {"typ": 1, "x": 0, "y": 0, "besitzer": 1, "leben": 100}})
    nk.bestellt(RA.SKLAVE, 1)
    nk._aufnehmen({7: {"typ": RA.SKLAVE, "x": 0, "y": 0, "besitzer": 1, "leben": 15000}})
    assert 7 in nk.mitglieder
    t = _brand()
    t.ohne_sklaven = True
    assert (
        t.einheiten({7: {"typ": RA.SKLAVE, "x": 0, "y": 0, "besitzer": 1, "leben": 15000}}) == set()
    )


def test_feindlicher_schuetze_am_kornspeicher_ist_ein_ziel_mit_dessen_anteil():
    """Daniel 17.11.2026 20:23 ("mit den speertraegern ... einen kurzen umweg machen und die bogenschuetzen killen? damit waere der weg
    frei"), 20:25 "ja": ein Bogenschuetze, der den Kornspeicher deckt, wird Ziel; Wert = Wert des Kornspeichers / Zahl seiner Schuetzen."""
    from selfaware.baukasten import wirkung as WK
    from selfaware.micro.tasks import assassinen as AS

    G = {20: {"typ": RA.KORNSPEICHER, "x": 100, "y": 100, "besitzer": 2, "leben": 300}}
    L = {
        50: {"typ": 22, "x": 105, "y": 105, "besitzer": 2, "leben": 10000},
        51: {"typ": 22, "x": 300, "y": 300, "besitzer": 2, "leben": 10000},
    }  # weit weg: deckt nichts
    z = {t.schluessel: t for t in WK.ziele(L, G, 1)}
    assert ("e", 50) in z and ("e", 51) not in z
    assert abs(z[("e", 50)].wert - AS.WERT[RA.KORNSPEICHER] / len(z[("g", 20)].schuetzen)) < 1e-9


def test_schuetze_auf_mauer_oder_unerreichbar_ist_kein_ziel():
    """Daniel 17.11.2026 20:31: nur Schuetzen, die man besiegen kann - erreichbar 0 (Mauer/Turm) oder -1 (unbekannt) faellt heraus."""
    from selfaware.baukasten import wirkung as WK

    G = {20: {"typ": RA.KORNSPEICHER, "x": 100, "y": 100, "besitzer": 2, "leben": 300}}
    L = {
        50: {"typ": 22, "x": 105, "y": 105, "besitzer": 2, "leben": 10000, "erreichbar": 0},
        52: {"typ": 22, "x": 104, "y": 104, "besitzer": 2, "leben": 10000, "erreichbar": -1},
        51: {"typ": 22, "x": 103, "y": 103, "besitzer": 2, "leben": 10000, "erreichbar": 1},
    }
    z = {t.schluessel for t in WK.ziele(L, G, 1)}
    assert ("e", 51) in z and ("e", 50) not in z and ("e", 52) not in z
