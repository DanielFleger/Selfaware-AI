"""B-175: Sklaven im Brandtrupp laufen im Zickzack, ohne Spiel."""

from selfaware.micro.tasks import raids as RA


def _e(typ, x, y, besitzer=1, leben=6000):
    return {"typ": typ, "x": x, "y": y, "besitzer": besitzer, "leben": leben}


def _sklaven(*orte):
    return {n: _e(RA.SKLAVE, x, y) for n, (x, y) in enumerate(orte, 1)}


def _G(*orte):
    return {100 + i: {"typ": 3, "x": x, "y": y, "besitzer": 2} for i, (x, y) in enumerate(orte)}


class Kern:
    def __init__(self, geht=True):
        self.ausweichend, self.frei, self.auf, self.geht = [], [], [], geht
        self.gesendet = []

    def ausweichen(self, einheiten, ziel, trupp=1):
        self.ausweichend.append((list(einheiten), tuple(ziel), trupp))
        return self.geht

    def senden(self, liste):
        self.gesendet += [b["angriff"] for b in liste]
        return [] if self.geht else liste

    def freigeben(self, einheiten):
        self.frei.append(list(einheiten))

    def aufraeumen(self, lebend):
        self.auf.append(set(lebend))

    def bericht(self):
        return "kern"


class Befehle:
    def __init__(self):
        self.liste = []

    def __call__(self, b, _warte, bis=None):
        self.liste.append(b["angriff"])


class ImmerFeuer:
    def neue_runde(self, L, G):
        pass

    def unter_feuer(self, nr, e):
        return True


def _trupp(kern=None):
    t = RA.Brandtrupp(1, lambda nr: 0, kern=kern)
    t.schuss = ImmerFeuer()
    return t


def test_ohne_beschuss_laeuft_der_sklave_gerade_mit_normalem_angriff():
    k, b = Kern(), Befehle()
    t = RA.Brandtrupp(1, lambda nr: 0, kern=k)
    t.schritt(_sklaven((100, 100)), _G((150, 100)), b)
    assert k.ausweichend == [] and k.gesendet == [{"einheiten": [1], "gebaeude": 100}]


def test_ein_schuetze_in_reichweite_loest_das_ausweichen_aus():
    k, b = Kern(), Befehle()
    t = RA.Brandtrupp(1, lambda nr: 0, kern=k)
    L = _sklaven((100, 100))
    L[9] = _e(22, 110, 100, besitzer=2)
    t.schritt(L, _G((160, 100)), b)
    assert len(k.ausweichend) == 1 and k.gesendet == []
    assert t.im_ausweichen == 1


def test_nach_dem_feuer_laeuft_er_wieder_gerade():
    k, b = Kern(), Befehle()
    t = RA.Brandtrupp(1, lambda nr: 0, kern=k)
    G = _G((160, 100))
    L = _sklaven((100, 100))
    L[9] = _e(22, 110, 100, besitzer=2)
    t.schritt(L, G, b)
    frei = _sklaven((120, 100))
    for _ in range(2):  # Nachlauf: der naechste Pfeil kann noch kommen
        t.schritt(frei, G, b)
    assert t.im_ausweichen == 1 and k.gesendet == []
    t.schritt(frei, G, b)
    assert t.im_ausweichen == 0 and k.gesendet == [{"einheiten": [1], "gebaeude": 100}]


def test_ohne_kern_geht_der_angriff_ans_modul():
    b = Befehle()
    t = _trupp()
    t.schritt(_sklaven((100, 100)), _G((150, 100)), b)
    assert b.liste == [{"einheiten": [1], "gebaeude": 100}]
    assert t.im_ausweichen == 0 and "kern" not in t.bericht()


def test_mit_kern_laeuft_der_sklave_im_zickzack_zum_halt_vor_dem_gebaeude():
    k, b = Kern(), Befehle()
    t = _trupp(k)
    t.schritt(_sklaven((100, 100)), _G((150, 100)), b)
    assert b.liste == [] and k.frei == [] and k.auf == [{1}]
    assert k.ausweichend == [([1], (150 - RA.AUSWEICH_HALT, 100), RA.AUSWEICH_TRUPP + 1)]
    assert t.im_ausweichen == 1 and "kern" in t.bericht()


def test_das_ziel_des_zickzacks_bleibt_stehen_solange_das_gebaeude_gleich_ist():
    k, b = Kern(), Befehle()
    t = _trupp(k)
    G = _G((150, 100))
    t.schritt(_sklaven((100, 100)), G, b)
    for _ in range(RA.NEU_ALLE - 1):
        t.schritt(_sklaven((107, 101)), G, b)
    assert len(k.ausweichend) == 1  # dazwischen wird nur nachgesehen, nicht geschickt
    t.schritt(_sklaven((120, 104)), G, b)
    assert len(k.ausweichend) == 2 and k.ausweichend[0][1] == k.ausweichend[1][1]


def test_nah_am_gebaeude_uebernimmt_der_normale_angriff():
    k, b = Kern(), Befehle()
    t = _trupp(k)
    G = _G((150, 100))
    t.schritt(_sklaven((100, 100)), G, b)
    t.schritt(_sklaven((150 - RA.AUSWEICH_NAH - 1, 100)), G, b)
    assert b.liste == [] and t.im_ausweichen == 1
    t.schritt(_sklaven((150 - RA.AUSWEICH_NAH, 100)), G, b)
    assert k.gesendet == [
        {"einheiten": [1], "gebaeude": 100}
    ]  # ueber den Kern, das beendet dort den Zickzack
    assert b.liste == [] and k.frei == [] and t.im_ausweichen == 0


def test_es_sind_hoechstens_acht_im_zickzack_der_rest_laeuft_normal():
    k, b = Kern(), Befehle()
    t = _trupp(k)
    orte = [(100, 100 + i) for i in range(10)]
    G = _G(*[(150, 80 + 4 * i) for i in range(10)])
    t.schritt(_sklaven(*orte), G, b)
    assert len(k.ausweichend) == RA.AUSWEICH_MAX == t.im_ausweichen
    assert len(k.gesendet) == 10 - RA.AUSWEICH_MAX and b.liste == []
    assert len({z[2] for z in k.ausweichend}) == RA.AUSWEICH_MAX


def test_voller_ring_laesst_das_modul_angreifen():
    k, b = Kern(geht=False), Befehle()
    t = _trupp(k)
    t.schritt(_sklaven((100, 100)), _G((150, 100)), b)
    assert b.liste == [
        {"einheiten": [1], "gebaeude": 100}
    ]  # der Ring nimmt nichts: Das Modul greift an
    assert t.im_ausweichen == 0


def test_ein_verschwundenes_ziel_laesst_den_sklaven_beim_kern_los():
    k, b = Kern(), Befehle()
    t = _trupp(k)
    L = _sklaven((100, 100))
    t.schritt(L, _G((150, 100)), b)
    t.schritt(L, {}, b)
    assert k.frei == [[1]] and t.im_ausweichen == 0


def test_ein_toter_sklave_fliegt_ohne_freigabe_heraus():
    k, b = Kern(), Befehle()
    t = _trupp(k)
    t.schritt(_sklaven((100, 100)), _G((150, 100)), b)
    t.schritt({}, _G((150, 100)), b)
    assert k.auf[-1] == set() and k.frei == [] and t.im_ausweichen == 0


def test_brennt_das_gebaeude_laeuft_er_zum_naechsten_im_zickzack():
    k, b = Kern(), Befehle()
    t = RA.Brandtrupp(1, lambda nr: 50 if nr == 100 else 0, kern=k)
    t.schuss = ImmerFeuer()
    G = _G((150, 100), (150, 200))
    t.schritt(_sklaven((110, 100)), G, b)
    assert k.ausweichend[-1][1][1] == 100
    t.ausweichend.discard(1)  # nah am Gebaeude hat das Modul uebernommen
    L = _sklaven((147, 100))
    L[1]["zustand"] = 0  # der Sklave steht: Dann bekommt er seinen naechsten Befehl sofort
    t.schritt(L, G, b)
    x, y = k.ausweichend[-1][1]
    assert abs(x - 150) <= 1 and y == 200 - RA.AUSWEICH_HALT and t.im_ausweichen == 1


class NieFeuer:
    def neue_runde(self, L, G):
        pass

    def unter_feuer(self, nr, e):
        return False


def test_mit_wegfuehrung_unter_beschuss_zickzack_ueber_den_kern():
    """Daniel 16.11.2026 22:59 ("sklaven werden noch abgeschossen"): auch mit Wegfuehrung fuehrt unter Beschuss der Kern den Sklaven im Zickzack
    (die Wegfuehrung laesst ihn los); ohne Beschuss fuehrt wieder die Wegfuehrung, der Kern gibt ihn vorher frei."""
    from selfaware.micro.wegfuehrung import Wegfuehrung

    k = Kern()
    t = _trupp(kern=k)
    t.weg = Wegfuehrung(1)
    L, G = _sklaven((10, 10)), _G((80, 10))
    t.schritt(L, G, Befehle())
    assert k.ausweichend and k.ausweichend[-1][0] == [1] and not t.weg.fuehrt(1)
    t.schuss = NieFeuer()
    t.schritt(L, G, Befehle())
    assert [1] in k.frei and t.weg.fuehrt(1)


def test_im_lord_angriff_gehen_sklaven_auf_den_kornspeicher_am_lord():
    """Daniel 16.11.2026 23:13 ("wenn sie einfach nur ein paar sklaven in der mischung haetten, haetten sie den kornspeicher gebrannt bekommen und
    damit garantiert gewonnen"): mit lord_ort gehen bis zu KORN_SKLAVEN Sklaven trotz Gefahr auf den Kornspeicher am Lord; ohne Lord-Angriff
    nicht."""
    from selfaware.micro.wegfuehrung import Wegfuehrung

    t = _trupp()
    t.schuss = NieFeuer()
    t.weg = Wegfuehrung(1)
    L = _sklaven(*[(10, 10 + i) for i in range(RA.KORN_SKLAVEN + 2)])
    G = _G((40, 10))
    G[500] = {"typ": RA.KORNSPEICHER, "x": 200, "y": 205, "besitzer": 2}
    t.schritt(L, G, Befehle())
    assert (
        not t.korn and sum(1 for z in t.ziel.values() if z == 500) < RA.KORN_SKLAVEN
    )  # ohne Lord-Angriff: gewoehnliche Zielwahl
    t.lord_ort = (200, 200)
    aus = t.schritt(L, G, Befehle())
    korn = sorted(t.korn)
    assert len(korn) == RA.KORN_SKLAVEN and all(
        t.ziel[n] == 500 and t.weg.auftraege[n].trotz for n in korn
    ), (korn, aus)
    t.lord_ort = None
    t.schritt(L, G, Befehle())
    assert not t.korn


def test_am_pennerhof_gibt_es_100_punkte():
    """Daniel 17.11.2026 00:20 ("bitte mache das kuenftig immer etwas anzuzuenden was nahe am pennerhof ist gibt 100 punkte"): ein Gebaeude bis
    PENNERHOF_R Felder vom Lagerfeuer seines Besitzers zieht den Sklaven einem naeheren, sonst wertvolleren vor. Gegenprobe: das Lagerfeuer
    eines anderen Spielers zaehlt nicht, eines weiter als PENNERHOF_R auch nicht."""
    assert RA.PENNERHOF_PUNKTE == 100
    for feuer, erwartet in (
        ((62, 10, 2), 101),
        ((62, 10, 3), 100),
        ((62 + RA.PENNERHOF_R + 3, 10, 2), 100),
    ):
        t = _trupp()
        t.schuss = NieFeuer()
        L = _sklaven((10, 10))
        G = {
            100: {"typ": 1, "x": 40, "y": 10, "besitzer": 2},
            101: {"typ": 3, "x": 60, "y": 10, "besitzer": 2},
        }
        G[900] = {"typ": RA.PENNERHOF, "x": feuer[0], "y": feuer[1], "besitzer": feuer[2]}
        # die Wertung selbst (die Zielwahl eines einzelnen Sklaven wartet seit 17.11. auf den Schwarm, siehe unten)
        assert t._ziele(L, G, (10, 10), set())[0] == erwartet, feuer


def test_im_lord_angriff_zuerst_das_gebaeude_am_pennerhof():
    """Daniel 17.11.2026 00:20: die Sklaven, die im Lord-Angriff trotz Gefahr gehen, nehmen das Gebaeude am Pennerhof vor dem Kornspeicher
    weiter weg; ohne Pennerhof-Gebaeude bleibt es der Kornspeicher (Test oben)."""
    from selfaware.micro.wegfuehrung import Wegfuehrung

    t = _trupp()
    t.schuss = NieFeuer()
    t.weg = Wegfuehrung(1)
    L = _sklaven(*[(10, 10 + i) for i in range(RA.KORN_SKLAVEN)])
    G = {
        500: {"typ": RA.KORNSPEICHER, "x": 200, "y": 230, "besitzer": 2},
        501: {"typ": 1, "x": 208, "y": 200, "besitzer": 2},
        900: {"typ": RA.PENNERHOF, "x": 210, "y": 205, "besitzer": 2},
    }
    t.lord_ort = (200, 200)
    aus = t.schritt(L, G, Befehle())
    assert len(t.korn) == RA.KORN_SKLAVEN and all(
        t.ziel[n] == 501 and t.weg.auftraege[n].trotz for n in t.korn
    ), aus
    assert any("am Pennerhof" in z for z in aus), aus


def test_auch_ohne_lord_angriff_gehen_sklaven_trotz_gefahr_auf_den_pennerhof():
    """Daniel 17.11.2026 00:20 ("bitte mache das kuenftig IMMER etwas anzuzuenden was nahe am pennerhof ist"): auch ohne Lord-Angriff gehen bis
    zu KORN_SKLAVEN Sklaven trotz Gefahr auf das wertvollste Gebaeude am Lagerfeuer; die uebrigen waehlen wie bisher. Gegenprobe: ohne Lagerfeuer
    (und ohne Lord-Angriff) geht keiner trotz Gefahr."""
    from selfaware.micro.wegfuehrung import Wegfuehrung

    for mit_feuer in (True, False):
        t = _trupp()
        t.schuss = NieFeuer()
        t.weg = Wegfuehrung(1)
        L = _sklaven(
            *[(10, 10 + i) for i in range(RA.KORN_SCHWARM)]
        )  # ohne Lord-Angriff erst als Schwarm (17.11.)
        G = {
            500: {"typ": RA.KORNSPEICHER, "x": 200, "y": 209, "besitzer": 2},
            501: {"typ": 3, "x": 40, "y": 10, "besitzer": 2},
        }
        if mit_feuer:
            G[900] = {"typ": RA.PENNERHOF, "x": 200, "y": 200, "besitzer": 2}
        aus = t.schritt(L, G, Befehle())
        if mit_feuer:
            assert len(t.korn) == RA.KORN_SCHWARM and all(
                t.ziel[n] == 500 and t.weg.auftraege[n].trotz for n in t.korn
            ), aus
            assert any("Pennerhof - Sklave" in z for z in aus) and any(
                "Schwarm von" in z for z in aus
            ), aus
        else:
            assert not t.korn, aus


def test_pennerhof_schwarm_sammelt_sich_erst_und_neue_warten_auf_den_naechsten():
    """17.11.2026 (Probe 28: einzeln fielen die Sklaven vor dem Lagerfeuer): ohne Lord-Angriff geht niemand, solange weniger als KORN_SCHWARM
    Sklaven da sind - sie nehmen auch kein anderes Ziel (warten zu Hause). Ab KORN_SCHWARM gehen alle zugleich; wer danach entsteht, wartet."""
    from selfaware.micro.wegfuehrung import Wegfuehrung

    t = _trupp()
    t.schuss = NieFeuer()
    t.weg = Wegfuehrung(1)
    G = {
        500: {"typ": RA.KORNSPEICHER, "x": 200, "y": 209, "besitzer": 2},
        501: {"typ": 3, "x": 40, "y": 10, "besitzer": 2},
        900: {"typ": RA.PENNERHOF, "x": 200, "y": 200, "besitzer": 2},
    }
    L = _sklaven(*[(10, 10 + i) for i in range(RA.KORN_SCHWARM - 1)])
    t.schritt(L, G, Befehle())
    assert not t.korn and not t.ziel, (
        t.korn,
        t.ziel,
    )  # zu wenige: warten, auch nicht auf das nahe Gebaeude 501
    L = _sklaven(*[(10, 10 + i) for i in range(RA.KORN_SCHWARM)])
    t.schritt(L, G, Befehle())
    assert t.korn == set(L) and all(t.ziel[n] == 500 for n in L)
    L[99] = _sklaven((10, 50))[1]  # nach dem Start angeworben
    t.schritt(L, G, Befehle())
    assert 99 not in t.korn and 99 not in t.ziel
