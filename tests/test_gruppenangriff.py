"""Kern 43 Gruppenangriff (docs/plans/Plan_Gruppenangriff.md, Daniel 17.11.2026 20:45/21:04/21:05): der Lenker setzt die Gruppe im Kern,
sobald der Kern Version 43 meldet; der Raid laesst die Speertraeger los. Die Planung selbst pruefen die Rust-Tests in gruppe.rs."""

import pathlib
import re

from selfaware import workspace
from selfaware.baukasten import gruppenplan as GP
from selfaware.baukasten import raid as RB
from selfaware.micro.tasks import nahkampf as NK


class FalscheLeitung:
    def __init__(self):
        self.auftraege = []

    def auftrag(self, art, nr, a=0, b=0, vorrang=0, frist=0, auftraggeber=0):
        self.auftraege.append((art, nr, a, b, auftraggeber))
        return 70 + len(self.auftraege)  # Ring-Nummer


G = {
    7: {"typ": 19, "besitzer": 1, "x": 200, "y": 200},  # feindlich, weit
    8: {"typ": 19, "besitzer": 3, "x": 150, "y": 160},  # feindlich, nah
    9: {"typ": 19, "besitzer": 2, "x": 101, "y": 101},  # eigener
}


def test_gruppe_erst_ab_kern_93_und_auf_den_naechsten_feindlichen_kornspeicher(tmp_path):
    # Kern 93: erst ab ihm kennt der Kern die Werte-Zeile halt - aeltere lehnen sie ab
    k, pfad = FalscheLeitung(), tmp_path / "gruppe_werte.txt"
    assert RB.gruppe_setzen(k, 92, G, 2, (100, 100), str(pfad), 5) is None
    assert k.auftraege == [] and not pfad.exists(), (
        "Probe 44: Kern 43 lehnte die Werte ab, Kern 44 behielt die alte Gruppe - erst ab 45 senden"
    )
    assert RB.gruppe_setzen(k, 93, G, 2, (100, 100), str(pfad), 5) == (8, 71)
    assert k.auftraege == [(28, 8, 24, 2, 5)]
    assert pfad.read_text(encoding="utf-8") == GP.werte_text(24)


def test_ohne_feindlichen_kornspeicher_keine_gruppe(tmp_path):
    k = FalscheLeitung()
    assert RB.gruppe_setzen(k, 53, {9: G[9]}, 2, (0, 0), str(tmp_path / "w.txt"), 5) is None
    assert k.auftraege == []


def test_werte_datei_kennt_nur_namen_die_der_kern_liest():
    """Der Kern (Werte::lesen) lehnt jeden unbekannten Namen ab - die Namen hier muessen dort stehen."""
    rs = pathlib.Path(workspace.ROOT, "crates/samurai-kern/src/gruppe.rs").read_text(
        encoding="utf-8"
    )
    kern = set(re.findall(r'^\s+"(\w+)" =>', rs, re.M))
    text = GP.werte_text(24)
    namen = {z.split()[0] for z in text.splitlines() if z and not z.startswith("#")}
    assert namen <= kern, namen - kern
    for pflicht in (
        "eichung",
        "tempo",
        "zelle",
        "horizont",
        "schuetze",
        "band",
        "arbeit",
        "dps_gegen",
        "neu_ab_feldern",
        "weg_nach",
        "nachsehen",
    ):
        assert pflicht in namen


class FalscheWegfuehrung:
    def __init__(self):
        self.los = []

    def loslassen(self, n):
        self.los.append(n)


def test_raid_laesst_die_arten_der_kerngruppe_los():
    nk = NK.NahkampfRaid(2)
    nk.weg = FalscheWegfuehrung()
    L = {5: {"besitzer": 2, "typ": 24, "leben": 100}, 6: {"besitzer": 2, "typ": 25, "leben": 100}}
    nk.bekannt = {5: 24, 6: 25}
    nk.mitglieder = {5, 6}
    try:
        NK.KERN_GRUPPE.add(24)
        nk._aufnehmen(L)
    finally:
        NK.KERN_GRUPPE.discard(24)
    assert nk.mitglieder == {6}
    assert nk.weg.los == [5]


def test_lenker_prueft_die_gruppe_in_der_eroeffnung_und_in_jeder_raid_runde():
    text = pathlib.Path(workspace.ROOT, "src/selfaware/runtime/live/erstes_spiel.py").read_text(
        encoding="utf-8"
    )
    i = text.index("def erster_angriff(wann)")
    teil = text[i : text.index("\ndef ", i + 10)]
    assert teil.index("gruppe_pruefen(wf.kern") > teil.index("raid_kern(wf, 1, [])")
    assert "gruppe_pruefen(wegf.kern, L, G" in text
    assert "leitung.lesen()" in text[text.index("def _gruppe_pruefen_art") :], (
        "Version frisch lesen (Probe 42: Kern erst ab Takt 422)"
    )


def test_raid_laesst_erst_los_wenn_der_kern_die_gruppe_angenommen_hat():
    """Probe 44: Kern 43 lehnte die Gruppe ab (Werte), der Lenker liess die Speertraeger trotzdem los - niemand fuehrte sie."""
    text = pathlib.Path(workspace.ROOT, "src/selfaware/runtime/live/erstes_spiel.py").read_text(
        encoding="utf-8"
    )
    teil = text[text.index("def _gruppe_pruefen_art") :]
    teil = teil[: teil.index("\ndef ")]
    assert (
        teil.index("k.leitung.ergebnis(ring)")
        < teil.index("if erg != 1")
        < teil.index("NK_g.KERN_GRUPPE.add")
    )


def test_kern_loescht_die_gruppe_beim_partiewechsel():
    rs = pathlib.Path(workspace.ROOT, "crates/samurai-kern/src/lib.rs").read_text(encoding="utf-8")
    epoche = rs[rs.index("Ereignis::Epoche { von, nach } => {") :]
    epoche = epoche[: epoche.index("Ereignis::", 10)]
    assert "z.gruppen.clear()" in epoche and "z.bereit = None" in epoche


def test_neuer_kern_bekommt_die_gruppe_neu():
    """Probe 46/47: das Probe-Skript laedt den neuen Kern erst nach dem Start - er hat keine Gruppe."""
    text = pathlib.Path(workspace.ROOT, "src/selfaware/runtime/live/erstes_spiel.py").read_text(
        encoding="utf-8"
    )
    teil = text[text.index("def _gruppe_pruefen_art") :]
    teil = teil[: teil.index(chr(10) + "def ")]
    assert 'if v_jetzt == _GRUPPE["version"]' in teil and '_GRUPPE["ziel"] = None' in teil


def test_lenker_liest_die_annahme_gleich_nach_dem_senden():
    """Probe 49: der Kern nahm die Gruppe bei Takt 646 an, der Lenker las es erst bei Takt 804 - dazwischen stritten Raid und Gruppe."""
    text = pathlib.Path(workspace.ROOT, "src/selfaware/runtime/live/erstes_spiel.py").read_text(
        encoding="utf-8"
    )
    teil = text[text.index("def _gruppe_pruefen_art") :]
    teil = teil[: teil.index(chr(10) + "def ")]
    gesendet = teil.index('_GRUPPE["ring"] = gesetzt')
    assert (
        "k.leitung.ergebnis(gesetzt[1])" in teil[gesendet:]
        and "gruppe_pruefen(k, L, G, wegfuehrungen)" in teil[gesendet:]
    )


def test_wegfuehrung_laesst_einheiten_der_kerngruppe_in_jeder_runde_los():
    # Probe 53: beim Annehmen der Gruppe liess die Wegfuehrung [] los, behielt die Auftraege der Eroeffnung fuer die Speertraeger und
    # schickte spaeter Wegpunkte nach (190, 354)
    from selfaware.micro import wegfuehrung as W

    w = W.Wegfuehrung(1)
    w.fuehre(1, "gebaeude", 7, "nahkampfraid")
    L = {1: {"nr": 1, "besitzer": 1, "typ": 24, "x": 199, "y": 101, "leben": 100, "zustand": 2}}
    G = {7: {"nr": 7, "besitzer": 2, "typ": 3, "x": 200, "y": 100, "leben": 60}}
    befehle = []
    try:
        NK.KERN_GRUPPE.add(24)
        st = w.schritt(L, G, lambda b, _w=None, bis=None: befehle.append(b))
    finally:
        NK.KERN_GRUPPE.discard(24)
    assert befehle == [] and 1 not in w.auftraege, (befehle, st)
    # Gegenprobe ohne Gruppe: dieselbe Einheit bekommt ihren Befehl
    w.fuehre(1, "gebaeude", 7, "nahkampfraid")
    w.schritt(L, G, lambda b, _w=None, bis=None: befehle.append(b))
    assert befehle, "ohne Kerngruppe fuehrt die Wegfuehrung weiter"


def test_python_rechner_waehlt_wie_der_kern_ein_begehbares_feld_der_zelle():
    # Probe 53: Holzfaeller 59 auf (198..200, 277..279), die Mitte (198, 278) der Zelle (49, 69) ist gesperrt
    gelaende = ["." * 400 for _ in range(400)]
    for y in range(277, 280):
        gelaende[y] = gelaende[y][:198] + "###" + gelaende[y][201:]
    r = GP.Rechner({}, {}, 2, gelaende, None)
    f = r.ziel_feld((49, 69))
    assert gelaende[f[1]][f[0]] == "." and 196 <= f[0] <= 199 and 276 <= f[1] <= 279, f
    assert max(abs(f[0] - 198), abs(f[1] - 278)) == 1, f
    assert r.ziel_feld((10, 10)) == (42, 42)


def test_pennerhof_und_ausbildungsplaetze_halten_keine_pfeile_auf():
    # Probe 57: mit dem Pennerhof (Art 55) als Wand sah der Kern an der Nordseite des Kornspeichers 4 statt 15 Schuetzen (21,9 statt 82,3 je
    # Takt), gemessen verlor die Gruppe dort 87,2 je Takt. Daniel 23:39: die Ausbildungsplaetze (56-59) sind ebenso flach
    # Kern 129 (22.11.2026): der Kern rechnet die Sichtlinie des Spiels - Hoehe je Gebaeudeart aus der Tabelle des Spiels (0x5BB910,
    # gelesen 22.11.); Lagerplatz, Pennerhof und Ausbildungsplaetze haben dort Hoehe 0, der Kern-Test
    # ausbildungsplaetze_halten_keine_pfeile_auf_kern129 prueft die Linie ueber die Kaserne. Die alte flach-Liste geht nicht mehr an den Kern.
    from selfaware.services import sicht as SI
    from selfaware.tools.analysis.sichtformel_pruefen import tabelle_lesen

    assert {55, 56, 57, 58, 59} <= SI.FLACH  # Python-Seite (Wegfuehrung) unveraendert
    tab = tabelle_lesen("data/research/sichtformel_20261122/hoehentabelle_speicher.txt")
    for art in (10, 55, 56, 57, 58, 59):
        assert tab.get(art, 0) == 0, art
    assert tab[3] == 40  # nicht hohl: die Tabelle ist gelesen
    assert not any(z.startswith("flach ") for z in GP.werte_text(24).splitlines())


def test_gebaeudewerte_gehen_an_den_kern_und_der_pennerhof_ist_nie_ziel():
    # Kern 60 (Daniel 18.11. 00:06): Markt mindestens 50, Kornspeicher hoeher; Probe 59: der Pennerhof (55) war Folgeziel
    text = GP.werte_text(24).splitlines()
    assert "wert_gebaeude 26 50" in text and "wert_gebaeude 19 100" in text
    assert not any(z.startswith("wert_gebaeude 55 ") for z in text)
    assert GP.gebaeude_wert(55) == 0.0 and GP.gebaeude_wert(26) == 50.0


def test_treffer_je_art_geht_an_den_kern_kern132():
    # Kern 132 (Lauf 131 Takt 7356): ein Pfeil nimmt einem Speertraeger 3000 (gemessen aus der Spur, 200 von 261 Einzeltreffern) - die
    # Werte-Datei der Speertraeger nennt es, der Kern meidet damit Feuer fuer Koepfe mit weniger Leben
    zeilen = GP.werte_text(24).splitlines()
    assert "treffer 22 3000" in zeilen, [z for z in zeilen if z.startswith("treffer")]


def test_dichte_am_stand_kommt_aus_der_stapel_messung_kern136():
    # Kern 136 (Daniel 20:05 "was wenn ... stacken?"): die Werte-Datei nennt die Dichte am Arbeitsplatz, und die Zahl ist die der
    # Sandkasten-Messung (7 Speertraeger greifen eine Huette an: Koepfe je belegtem Feld)
    import json
    import os
    import statistics

    zeilen = GP.werte_text(24).splitlines()
    assert (
        "dichte_stand %g" % GP.DICHTE_STAND in zeilen and "stapel_max %d" % GP.STAPEL_MAX in zeilen
    )
    ordner = os.path.join(os.path.dirname(__file__), "..", "data", "research", "stapel_20261122")
    faelle = []
    for datei in (
        "ergebnis_einzeln.jsonl",
        "ergebnis_einzeln2.jsonl",
        "ergebnis_einzeln3.jsonl",
        "ergebnis_grenze.jsonl",
    ):
        for z in open(os.path.join(ordner, datei), encoding="utf-8"):
            d = json.loads(z)
            if d["reihe"] in ("angriff_einzeln", "speicher_einzeln") and "vor_angriff" in d:
                felder = (
                    [len(liste) for _, liste in d["wechsel"]]
                    if "wechsel" in d
                    else [v[1] for v in d["verlauf"]]
                )
                faelle.append(
                    (
                        d["n"],
                        d["vor_angriff"]["felder"] == 1 and all(f == 1 for f in felder),
                        [d["n"] / f for f in felder],
                    )
                )
    # STAPEL_MAX: die groesste Kopfzahl, bis zu der JEDER gemessene Fall auf einem Feld blieb
    immer = max(n for n in {f[0] for f in faelle} if all(g for m, g, _ in faelle if m <= n))
    assert GP.STAPEL_MAX == immer
    assert GP.DICHTE_STAND == statistics.median(x for _, g, xs in faelle if not g for x in xs)


def test_kern_plant_feldgenau_im_korridor_kern138():
    # Kern 138 (Daniel 20:44 "Ja, Raster 1", 20:53 "Ja, Korridor"): die Werte-Datei gibt dem Kern Zelle 1 und den Streifen um den groben Weg;
    # die Arbeiter-Reichweite rechnet mit der halben Zelle des Kern-Rasters
    zeilen = GP.werte_text(24).splitlines()
    assert "zelle 1" in zeilen and "korridor 4 1" in zeilen, [
        z for z in zeilen if z.startswith(("zelle", "korridor"))
    ]
    # Kern 139: Arbeiter-Reichweite zurueck auf 5 (Lauf 132 Takt 4847) - bis zur Messung im Sandkasten
    assert GP.ARBEITER_R == 5
    assert any(z.startswith("nahkampf 3 ") and z.endswith(" 5") for z in zeilen)


def test_hang_laufzeit_nur_fuer_belegte_arten_kern147():
    # Kern 147 (Daniel 22.11.2026 23:20 "Ja, so bauen"): die Werte-Zeile hang schaltet die Laufzeit am Hang nur fuer Arten ein, bei denen die
    # Regel des Spiels an gemessenen Schritten belegt ist (Assassine 73); Speertraeger 24 rechnen weiter eben, bis ihr Tempo gemessen ist
    from selfaware.services import spielwerte as SW

    assert SW.HANG_BELEGT == (73,)
    assert "hang 1" in GP.werte_text(73).splitlines()
    assert "hang 0" in GP.werte_text(24).splitlines()
    # der Beleg liegt im Repo und nennt die Assassine mit ihren Hangfeldern
    beleg = open(
        "data/research/hangtempo_20261122/hang_modell_pruefung.txt", encoding="utf-8"
    ).read()
    assert (
        "Art 73:" in beleg
        and "Felder mit Zuschlag im Modell: 13, davon auf 2 Takte genau: 10" in beleg
    )


def test_stehende_figur_haelt_den_sammelpunkt_fern_kern150():
    # Kern 150 (Daniel 23.11.2026 20:22 "Ja, so bauen"; Messlauf 140 Takt 2537): die Werte nennen dem Kern Abstand und Stehzeit fuer
    # feindliche Figuren ohne Waffe - ohne diese Zeilen ist die Regel im Kern aus (figur_abstand 0)
    for art in (24, 73):
        zeilen = GP.werte_text(art).splitlines()
        assert "figur_abstand %g" % GP.FIGUR_ABSTAND in zeilen and GP.FIGUR_ABSTAND > 0
        assert "figur_steht %d" % GP.FIGUR_STEHT in zeilen
        # Kern 151: Waechter PLAN FLATTERT ist an (ohne die Zeile ist er im Kern aus)
        assert "flattern %d %d" % GP.FLATTERN in zeilen and GP.FLATTERN[0] > 0


def test_rechenzeit_waechter_haelt_an_ausser_im_messlauf_kern143(monkeypatch):
    # Kern 143: ohne die Umgebungsvariable des Messlaufs haelt der Rechenzeit-Waechter an (Werte-Zeile 0); nur mit ihr schreibt er mit
    import importlib

    monkeypatch.delenv("SAMURAI_RECHENZEIT_NUR_MELDEN", raising=False)
    importlib.reload(GP)
    assert "rechenzeit_nur_melden 0" in GP.werte_text(24).splitlines()
    monkeypatch.setenv("SAMURAI_RECHENZEIT_NUR_MELDEN", "1")
    importlib.reload(GP)
    assert "rechenzeit_nur_melden 1" in GP.werte_text(24).splitlines()
    monkeypatch.delenv("SAMURAI_RECHENZEIT_NUR_MELDEN")
    importlib.reload(GP)


def test_halt_nur_melden_nur_mit_umgebungsvariable_kern158(monkeypatch):
    # Kern 158 (Daniel 23.11.2026 22:14/22:17, ganze 1v2-Partie): ohne die Umgebungsvariable halten die Waechter an (Zeile 0); nur mit ihr melden sie
    import importlib

    monkeypatch.delenv("SAMURAI_HALT_NUR_MELDEN", raising=False)
    importlib.reload(GP)
    assert "halt_nur_melden 0" in GP.werte_text(24).splitlines()
    monkeypatch.setenv("SAMURAI_HALT_NUR_MELDEN", "1")
    importlib.reload(GP)
    assert "halt_nur_melden 1" in GP.werte_text(24).splitlines()
    monkeypatch.delenv("SAMURAI_HALT_NUR_MELDEN")
    importlib.reload(GP)


def test_lenker_bekommt_alle_samurai_schalter_kern158():
    # Kern 158 (ganze 1v2-Partie 23.11.2026 22:24 hielt bei Takt 911: der Lenker bekam SAMURAI_HALT_NUR_MELDEN nicht)
    from selfaware.game.ucp import shc

    zeilen = shc.lenker_umgebung(
        {"SAMURAI_HALT_NUR_MELDEN": "1", "SAMURAI_RECHENZEIT_NUR_MELDEN": "1", "PATH": "x"}
    )
    assert zeilen == ["set SAMURAI_HALT_NUR_MELDEN=1", "set SAMURAI_RECHENZEIT_NUR_MELDEN=1"]


def test_partie_setzt_tempo_100_und_prueft_die_quittung(monkeypatch):
    # Daniel 23.11.2026 22:27 "das ist nicht speed 100": das Spiel startet mit Tempo 200 (gemessen 24.11. 19:44, Takt 5,3 ms)
    import pytest

    from selfaware.game.ucp import shc

    class Kanal:
        def __init__(self, antwort):
            self.antwort, self.gesendet = antwort, []

        def sende(
            self, befehl, warte=None, bis=None
        ):  # since 23.12.2026 the tool names no time of its own here
            self.gesendet.append(befehl)
            return self.antwort

    # since 23.12.2026 the speed is only set while a match shows (in a menu the bridge would never answer)
    monkeypatch.setattr(
        shc,
        "zustand",
        lambda: {"antwortet": True, "ansicht": shc.IN_PARTIE, "text": "Partie laeuft"},
    )
    k = Kanal(["[selfaware-runtime]: TEMPO: 200 -> 100 (Ticks je Sekunde = Tempowert)."])
    monkeypatch.setattr(shc, "_kanal", lambda: k)
    assert "200 -> 100" in shc.tempo_setzen(spieler=3) and k.gesendet == [
        {"player": 3, "tempo": 100}
    ]
    for falsch in ([], ["[selfaware-runtime]: TEMPO: 100 -> 200"]):
        monkeypatch.setattr(shc, "_kanal", lambda f=falsch: Kanal(f))
        with pytest.raises(shc.Fehler):
            shc.tempo_setzen()


def test_partie_zeigt_dem_menschen_samurai_als_eigenen_platz(monkeypatch):
    # Daniel 24.11.2026 19:57 "ich kann nicht auf die krone klicken": "ich" stand im Lobby-Spiel auf 0 (kein Spieler)
    import pytest

    from selfaware.game.ucp import shc

    speicher = {shc.ICH_ADRESSE: 0}
    monkeypatch.setattr(
        shc, "senden", lambda liste, *a, **k: speicher.update({c["poke"]: c["wert"] for c in liste})
    )
    monkeypatch.setattr(
        shc, "lesen", lambda stellen, *a, **k: {a_: [speicher[a_]] for a_, _ in stellen}
    )
    assert shc.ansicht_als(3) == "Ansicht als Spieler 3" and speicher[shc.ICH_ADRESSE] == 3
    monkeypatch.setattr(shc, "senden", lambda *a, **k: None)  # Schreiben kommt nicht an
    with pytest.raises(shc.Fehler):
        shc.ansicht_als(2)


def test_der_lord_ist_ziel_der_gruppe():
    # Kern 61 (Daniel 18.11. 00:06 "schnellste killzeit"): die Werte-Datei nennt die Art des Lords (UT_LORD 55)
    from selfaware.baukasten import einheiten as EH

    assert "lord %d" % EH.LORD in GP.werte_text(24).splitlines()


def test_der_lord_schlaegt_zurueck():
    # Kern 62 (Lauf Rotkaeppchen 18.11.: 7 -> 1 Speertraeger am Lord): seine Gegenwehr und der gemessene Schaden an ihm gehen an den Kern
    from selfaware.baukasten import einheiten as EH
    from selfaware.baukasten import wirkung as WK

    w = WK.Wissen()
    text = GP.werte_text(24).splitlines()
    assert "gegenwehr %d %g" % (EH.LORD, w.dps(EH.LORD, 24)[0]) in text
    assert "dps_gegen %d %g" % (EH.LORD, w.dps(24, EH.LORD)[0]) in text
    assert w.dps(EH.LORD, 24)[0] > 100, "gemessen 150 je Takt (Duell)"


def test_sklaven_sind_eine_gruppe_wie_die_speertraeger(tmp_path):
    # Kern 63 (Daniel 18.11. 19:19 "es sollte niemals nur fuer eine einheit stimmen", 19:21 "Ja, so bauen"); seit Kern 79 (Daniel 21:36-21:43)
    # laufen die Sklaven in der Welle der Speertraeger mit - die Werte einer Sklavengruppe bleiben lesbar (gruppe_setzen typ=SKLAVE)
    assert RB.SKLAVE not in RB.GRUPPE_ARTEN and RB.SKLAVE in RB.GRUPPE_MIT[RB.SPEERTRAEGER]
    k, pfad = FalscheLeitung(), tmp_path / "gruppe_werte_71.txt"
    assert RB.gruppe_setzen(k, RB.GRUPPE_AB, G, 2, (100, 100), str(pfad), 5, typ=RB.SKLAVE) == (
        8,
        71,
    )
    assert k.auftraege == [(28, 8, RB.SKLAVE, 2, 5)]
    text = pfad.read_text(encoding="utf-8").splitlines()
    assert "eigen 71" in text and "gold 71 10" in text


def test_brandtrupp_laesst_die_sklaven_der_kerngruppe_los():
    from selfaware.micro.tasks import raids as RA

    quelle = open(RA.__file__, encoding="utf-8").read()
    assert "if SKLAVE in _nk.KERN_GRUPPE:" in quelle


def test_brand_steht_in_den_werten_kern65():
    # Kern 65 (Daniel 18.11.2026 19:49/19:52): der Kern rechnet Brand als Feuer je Feld - der Wert kommt aus der Messung L177 (7.500 je 100 Takte)
    zeilen = GP.werte_text(24).splitlines()
    assert "brand 75" in zeilen


def test_assassinen_unsichtbar_als_eigenschaft_der_art_kern65():
    # Kern 65 (Daniel 18.11.2026 19:19/19:52): Unsichtbarkeit ist die einzige Sonderregel der Assassinen - sie steht in ihren Werten,
    # nicht in einem eigenen Modul; andere Arten sind immer sichtbar
    from selfaware.services import sicht as SI

    a = GP.werte_text(73).splitlines()
    # Kern 162 (gemessen 1v2-Partie 23.11.: 95 % der Treffer ohne Melder): Assassinen sind fuer den Plan sichtbar
    assert "sicht 0" in a and not any(z.startswith("waehlbar ") for z in a), (
        "sichtbar wie jede Art - keine Melder-Liste"
    )
    assert SI.WAEHLBAR, "die Liste bleibt fuer den Rueckweg erhalten"
    s = GP.werte_text(24).splitlines()
    assert "sicht 0" in s and not any(z.startswith("waehlbar ") for z in s)
    assert 73 in RB.GRUPPE_ARTEN


def test_assassinen_modul_laesst_die_kerngruppe_los_kern65():
    from selfaware.micro.tasks import assassinen as AS
    from selfaware.micro.tasks import nahkampf as NK

    m = AS.Einzeln(sp=2)
    m.mitglieder = {301, 302}
    m.folgeziele = {301: [(1, 2)]}
    NK.KERN_GRUPPE.add(73)
    try:
        ereignis, befehle = m.schritt({}, {}, tick=100)
    finally:
        NK.KERN_GRUPPE.discard(73)
    assert befehle == [] and not m.mitglieder and not m.folgeziele and "KERN-GRUPPE" in ereignis[0]


def test_eichung_je_art_kern66():
    # Kern 66 (Daniel 18.11.2026 20:12): Pfeile treffen Sklaven haerter als Speertraeger - die Werte je Art tragen ihre gemessene Eichung,
    # Arten ohne Messung (Assassinen) die der Speertraeger
    s, k, a = (GP.werte_text(t).splitlines() for t in (24, 71, 73))
    assert "eichung 1.064" in s and "eichung_steht 0.719" in s
    assert "eichung 1.627" in k and "eichung_steht 1.351" in k
    assert "eichung %g" % GP.EICHUNG in a and "eichung_steht %g" % GP.EICHUNG_STEHT in a


def test_vorhersage_gegen_verlust_kern66():
    # Kern 66 (Daniel 18.11.2026 20:08/20:12): nach jedem Lauf Vorhersage gegen echten Verlust je Angriff - zwei Speertraeger, Plan sagt
    # 5.000 Verlust bis zum Fall nach 100 Takten; gemessen: einer tot (12.500), der andere verliert 2.500 -> 15.000, Verhaeltnis 3
    from selfaware.tools.analysis import vorhersage_gegen_verlust as VV

    kern = [
        "gruppe tick 100: 2 von 2 am Sammelpunkt (10, 10) - Angriff [Gebaeude(7)] [Art 24]",
        "gruppe tick 101: Plan neu (2 Mitglieder, 3 Schuetzen, 9 Feuerwerte, 1 us): [Gebaeude(7)] -> faellt nach 100 Takten, Rest-Leben 20000, "
        "Sammelpunkt (10, 10) | x [Art 24]",
        "gruppe tick 101: Einheit 5 -> Auftrag { art: 18, a: 1, b: 2 } (+1 angehaengt von 1), Ergebnis 1",
        "gruppe tick 101: Einheit 6 -> Auftrag { art: 18, a: 1, b: 2 } (+1 angehaengt von 1), Ergebnis 1",
        "gruppe tick 300: kein lohnendes Ziel [Art 24]",
    ]
    spur = [
        "90 5 2 24 10 10 101 0 0 0 10 10 0 1 12500 0 0",
        "90 6 2 24 10 11 101 0 0 0 10 10 0 1 12500 0 0",
        "150 5 2 24 12 12 106 0 0 0 10 10 0 1 4000 0 0 | treffer 8500 von [9]",
        "160 5 weg seit 150",
        "170 6 2 24 12 13 106 0 0 0 10 10 0 1 10000 0 0 | treffer 2500 von [9]",
        "250 6 2 71 50 50 101 0 0 0 10 10 0 1 15000 0 0",
    ]
    zeilen, je_art = VV.auswerten(kern, spur)
    assert (
        len(zeilen) == 1
        and zeilen[0]["verlust_vorhergesagt"] == 5000
        and zeilen[0]["verlust_gemessen"] == 15000
    )
    assert zeilen[0]["tot"] == 1 and je_art["24"]["verhaeltnis"] == 3.0


def test_sklaven_folgen_auf_die_speertraeger_kern68():
    # Kern 68 (Daniel 18.11.2026 19:52 "die sollten dann spaeter nachkommen", 20:21 "Ja, dann Laeufe"): die Sklaven gehen erst los, wenn die
    # Speertraeger-Welle am Ziel steht; die anderen Arten folgen keinem
    # Kern 79 (Daniel 21:37 "ja, weil wenn der kornspeicher brennt dann ist das schon fast so gut"): die Sklaven greifen in der Welle der
    # Speertraeger sofort mit an - kein folgt_auf mehr, stattdessen "mit 71" in den Werten der Speertraeger
    assert all("folgt_auf 0" in GP.werte_text(t).splitlines() for t in (24, 71, 73))
    assert "mit 71" in GP.werte_text(24).splitlines() and not any(
        z.startswith("mit ") for z in GP.werte_text(73).splitlines()
    )


def test_durchspammen_und_sammelabstand_in_den_werten_kern72():
    # Kern 72 (Daniel 18.11.2026 21:00/21:01): fuer jede Art kein Schuetzenziel, Sammelpunkt 25 Felder weg von Feinden und Wild (Wolf, Baer)
    # und ausserhalb der gemessenen Gefahrenweite der Schuetzen
    from selfaware.services import spielwerte as SW

    for art in (24, 71, 73):
        z = GP.werte_text(art).splitlines()
        assert (
            "kein_schuetzenziel 1" in z
            and "sammel_abstand 25" in z
            and "wild 45" in z
            and "wild 47" in z
        )
        assert "gefahr 22 %g" % SW.gefahr(22) in z


def test_sammelpunkt_nur_gegen_bewaffnete_kern74():
    # Kern 74 (Daniel 18.11.2026 21:18): wandernde Arbeiter verschoben den Sammelpunkt zwoelfmal - es zaehlen nur bewaffnete Feinde (sicht.WAEHLBAR)
    from selfaware.services import sicht as SI

    z = GP.werte_text(24).splitlines()
    assert sorted(int(x.split()[1]) for x in z if x.startswith("bewaffnet ")) == sorted(SI.WAEHLBAR)
    assert "bewaffnet 7" not in z


def test_sklaven_nach_bedarf_des_verteilers_kern89(tmp_path):
    # Kern 89 (Daniel 18.11.2026 22:59 "Ja, so bauen"): Soll = vorhandene Sklaven + offene unbewachte Ziele, nie unter dem Startschalter;
    # ohne Datei, mit alter oder kaputter Datei bleibt der Startschalter
    pfad = tmp_path / "gruppe_bedarf_24.txt"
    assert GP.sklaven_soll(12, 10, str(pfad), 5000) == (12, None), "ohne Datei: Startschalter"
    pfad.write_text("offen 9\ntick 4980\n", encoding="utf-8")
    assert GP.sklaven_soll(12, 10, str(pfad), 5000) == (19, 9), "10 vorhanden + 9 offen"
    assert GP.sklaven_soll(12, 2, str(pfad), 5000) == (12, 9), "nie unter dem Startschalter"
    assert GP.sklaven_soll(12, 10, str(pfad), 4980 + GP.BEDARF_FRISCH + 1) == (12, None), "zu alt"
    assert GP.sklaven_soll(12, 10, str(pfad), 100) == (12, None), (
        "aus einer frueheren Partie (Takt danach)"
    )
    pfad.write_text("offen x\n", encoding="utf-8")
    assert GP.sklaven_soll(12, 10, str(pfad), 5000) == (12, None), "kaputt"


def test_annahme_durch_den_alten_kern_gilt_nicht_lauf103(monkeypatch):
    # Lauf Rotkaeppchen Kern 103 (18.11.2026 23:53, Daniel "die einheiten stehen einfach nur da"): Kern 102 nahm die Gruppe der Art 24 an,
    # gleich danach lief Kern 103 - der Lenker merkte sich 103 und sendete nie neu. Angenommen gilt nur vom Kern, an den gesendet wurde
    import types

    from selfaware.runtime.live import erstes_spiel as E

    kern = {"v": 103}
    leitung = types.SimpleNamespace(
        lesen=lambda: types.SimpleNamespace(kern=kern["v"]), ergebnis=lambda ring: 1
    )
    k = types.SimpleNamespace(leitung=leitung)
    zeilen = []
    monkeypatch.setattr(E, "schreib", zeilen.append)
    monkeypatch.setattr(E, "tick", lambda: 425)
    monkeypatch.setattr(
        E,
        "_GRUPPEN",
        {
            24: {
                "ziel": None,
                "gemeldet": False,
                "ring": (25, 14919),
                "version": None,
                "v_send": 102,
            }
        },
    )
    vorher = set(NK.KERN_GRUPPE)
    try:
        E._gruppe_pruefen_art(k, {}, {}, (), 24)
        g = E._GRUPPEN[24]
        assert g["ziel"] is None and g["ring"] is None, g
        assert 24 not in NK.KERN_GRUPPE - vorher, "der Raid behaelt die Speertraeger"
        assert any("angenommen von Kern 102, jetzt laeuft Kern 103" in z for z in zeilen), zeilen
        # Gegenprobe: derselbe Kern laeuft noch - die Annahme gilt
        kern["v"] = 102
        E._GRUPPEN[24].update(ring=(25, 14919), v_send=102)
        E._gruppe_pruefen_art(k, {}, {}, (), 24)
        assert E._GRUPPEN[24]["ziel"] == 25 and E._GRUPPEN[24]["version"] == 102
    finally:
        NK.KERN_GRUPPE.clear()
        NK.KERN_GRUPPE.update(vorher)


def test_jaeger_gerber_jagdhund_schlagen_zurueck_lauf106():
    # Lauf Rotkaeppchen Kern 106 (Takt 5997): Jaeger 205 (Art 6) schlug Speertraeger 219, der Plan sagte 0 - Art 6 fehlte in den Werten.
    # Gemessen in der Spur: auch Gerber (21) und Jagdhund (52) greifen eigene Einheiten an
    from selfaware.baukasten import gruppenplan as GP

    zeilen = GP.werte_text(24).splitlines()
    for art in (3, 6, 7, 13, 21, 52):
        assert any(z.startswith("nahkampf %d " % art) for z in zeilen), art


def test_welle_geht_mit_den_anwesenden_kern109():
    # Fehler-Auge Lauf 88 (Daniel 22.11.2026 15:46 "Fixe alle offensichtlichen probleme"): der Lenker schaltet Kern 109 ein
    from selfaware.baukasten import gruppenplan as GP

    assert "mit_anwesenden 1" in GP.werte_text(24).splitlines()
    assert "mit_anwesenden 1" in GP.werte_text(73).splitlines()
