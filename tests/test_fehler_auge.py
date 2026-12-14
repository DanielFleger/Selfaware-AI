"""Fehler-Auge (docs/plans/Plan_Fehler_Auge.md, Daniel 22.11.2026 15:33): waiting times without a limit, with the core's reason;
troop balance; report sheet. Built records instead of a game - every case names what it proves."""

from selfaware.tools.analysis import fehler_auge as FA


def zeile(t, nr, typ, x, y, zustand, leben=10000, nahziel=0, uid=None, besitzer=2):
    # tick nr besitzer typ x y zustand zielart zieleinheit zielgebaeude laufx laufy ladung arbeitsplatz leben nahziel nahangreifer uid
    return "%d %d %d %d %d %d %d 0 0 0 %d %d 0 0 %d %d 0 %d" % (
        t,
        nr,
        besitzer,
        typ,
        x,
        y,
        zustand,
        x,
        y,
        leben,
        nahziel,
        uid if uid is not None else 1000 + nr,
    )


SPUR = [
    "spur epoche 3 tick 1",
    "9 99 2 24 1 1 2 0 0 0 1 1 0 0 10000 0 0 1",  # before the last epoch line: not part of the game
    "spur epoche 1 tick 400",
    # unit 10 (spearman) walks two fields, then stands 500 ticks on (12, 10), then fights
    zeile(400, 10, 24, 10, 10, 101),
    zeile(412, 10, 24, 11, 10, 101),
    zeile(424, 10, 24, 12, 10, 2),
    zeile(
        700, 10, 24, 12, 10, 1
    ),  # state flickers on the same field: still the same waiting stretch
    zeile(924, 10, 24, 12, 10, 106, nahziel=77),
    # unit 11 only walks (one line per field) - never a waiting stretch, only steps
    zeile(400, 11, 24, 20, 20, 101),
    zeile(412, 11, 24, 21, 20, 101),
    zeile(424, 11, 24, 22, 20, 101),
    # unit 12 (slave) of troop 53: loses all life and is gone at 900
    zeile(400, 12, 71, 30, 30, 101, leben=15000),
    zeile(800, 12, 71, 31, 30, 107, leben=6000),
    "900 12 weg seit 850 uid 1012",
    # a worker of ours: not a fighter, never counted
    zeile(400, 13, 3, 40, 40, 2),
    zeile(1000, 11, 24, 22, 20, 101),  # last line: the record ends at 1000
]

KERN = [
    "gruppe tick 401: Plan neu (2 Mitglieder, 3 Schuetzen, 10 Feuerwerte, 5 us): [Gebaeude(25)] -> faellt nach 900 Takten [Art 24]",
    "gruppe tick 401: Einheit 10 -> Auftrag { art: 18, a: 12, b: 10 } (+0 angehaengt von 0), Ergebnis 1",
    "gruppe tick 600: Welle wartet am Sammelpunkt (12, 10) - 1 von 2 da [Art 24]",
    "gruppe tick 402: verteilt: Ziel 53 (Schutz 0 Schuetzen) - 1 Mitglieder [12]: [Gebaeude(53)] -> faellt nach 300 Takten, "
    "Rest-Leben 14000 | Gebaeude(53) 300 Takte, Schaden 1000, danach 1 [Art 24]",
    "gruppe tick 850: Hauptziel 53 gefallen [Art 24 Truppe 53]",
    "gruppe tick 851: Truppe fertig (Ziel 53) - Mitglieder wieder frei [Art 24 Truppe 53]",
]


def _erg():
    return FA.auswerten(SPUR, KERN, lage=None, werte=None)


def test_wartezeit_ohne_grenze_mit_grund():
    w = [x for x in _erg()["wartezeiten"] if x["nr"] == 10 and x["sorte"] == "steht"]
    assert len(w) == 1, w
    w = w[0]
    assert (w["von"], w["bis"], w["dauer"]) == (424, 924, 500), w
    assert w["zustaende"] == "1,2"
    assert w["gruppe"] == "Art 24", (
        "Befehlszeile ohne Kennung gehoert zur Gruppe der Zeile davor im selben Takt"
    )
    # beim Beginn (Takt 424) galt der Plan von Takt 401; waehrend des Wartens schrieb die Gruppe "Welle wartet" (Takt 600)
    assert w["grund"].startswith("beim Beginn Takt 401 (23 Takte vorher): Plan neu"), w["grund"]
    assert (
        "|| zuletzt Takt 600: Welle wartet am Sammelpunkt" in w["grund"]
        and w["zeilen_waehrend"] == 1
    ), w["grund"]
    assert w["grund_art"] == "Plan neu"
    assert "art: 18" in w["letzter_befehl"]


def test_laufen_ist_kein_warten_aber_steht_in_der_verteilung():
    e = _erg()
    elf = [x for x in e["wartezeiten"] if x["nr"] == 11]
    assert elf and all(x["sorte"] == "laeuft_ein_feld" for x in elf), elf
    assert not any(x["typ"] == 3 for x in e["wartezeiten"]), "Arbeiter zaehlen nicht"
    assert not any(x["nr"] == 99 for x in e["wartezeiten"]), (
        "vor der letzten Epoche gehoert nicht zur Partie"
    )
    assert all(a["sorte"] != "laeuft_ein_feld" for a in e["warte_arten"]), (
        "Einzelschritte zaehlen nicht als Grund"
    )
    grenzen, vert = e["verteilung"]
    assert sum(n for n, _ in vert[(24, "laeuft_ein_feld")]) == len(elf) + 2, (
        "auch die Schritte von Einheit 10 stehen in der Verteilung"
    )


def test_ohne_kernzeile_kein_grund():
    spur = SPUR[:3] + [zeile(400, 20, 73, 5, 5, 2), zeile(1000, 20, 73, 5, 5, 2)]
    w = FA.auswerten(spur, [], None, None)["wartezeiten"]
    assert w and w[0]["grund"] == "nicht vom Kern gefuehrt" and w[0]["dauer"] == 600, w


def test_truppe_mit_totem(tmp_path):
    werte = tmp_path / "w.txt"
    werte.write_text("gold 71 10\nwert_gebaeude 20 10\n", encoding="utf-8")
    t = FA.auswerten(SPUR, KERN, None, str(werte))["truppen"]
    assert len(t) == 1, t
    t = t[0]
    assert (t["start"], t["ende"], t["ausgang"], t["gefallen"]) == (402, 851, "fertig", True), t
    assert t["tote"] == 1 and t["gold_verloren"] == 10.0, t
    assert t["verlust_gemessen"] == 15000 and t["schaden_vorhergesagt"] == 1000, t
    assert (t["takte_vorhergesagt"], t["takte_gemessen"]) == (300, 449)


def test_grundart_fasst_gleiche_gruende_zusammen():
    a = FA.grund_art(
        "Einheit 215 kommt seit 50 Takten nicht naeher ((226, 230)) - neuer Weg zum Sammelpunkt [Art 24 Truppe 123]"
    )
    b = FA.grund_art(
        "Einheit 9 kommt seit 12 Takten nicht naeher ((1, 2)) - neuer Weg zum Sammelpunkt [Art 73]"
    )
    assert a == b == "Einheit # kommt seit # Takten nicht naeher - neuer Weg zum Sammelpunkt"


def test_nahkaempfer_mit_ziel_der_steht_wartet_schuetze_nicht():
    # zeile(): zieleinheit sits at field 9 - set it by hand for these two
    nah = "500 30 2 73 50 50 1 0 77 0 50 50 0 0 12500 0 0 1030"
    fern = "500 31 2 22 60 60 5 0 77 0 60 60 0 0 10000 0 0 1031"
    spur = SPUR[:3] + [
        nah,
        fern,
        "900 30 2 73 50 50 1 0 77 0 50 50 0 0 12500 0 0 1030",
        "900 31 2 22 60 60 5 0 77 0 60 60 0 0 10000 0 0 1031",
    ]
    w = FA.auswerten(spur, [], None, None)["wartezeiten"]
    assert any(x["nr"] == 30 and x["sorte"] == "steht" and x["dauer"] == 400 for x in w), w
    assert not any(x["nr"] == 31 for x in w), "ein Bogenschuetze mit Ziel schiesst"


def test_nach_dem_spielende_zaehlt_nichts():
    # Lauf 88: Spielende bei Takt 31.993, die Spur lief bis 32.852 weiter - Stehen auf dem Endbildschirm ist kein Fehler
    w = [
        x
        for x in FA.auswerten(SPUR, KERN, None, None, bis=700)["wartezeiten"]
        if x["nr"] == 10 and x["sorte"] == "steht"
    ]
    assert w and w[0]["bis"] == 700, w
