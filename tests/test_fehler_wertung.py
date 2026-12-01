# -*- coding: utf-8 -*-
"""Fehler als Messgroessen je Partie (telemetry/fehler_wertung.py; Daniel 23.11.2026 23:19 "Ja, so bauen")."""

from selfaware.telemetry import fehler_wertung as FW


def test_kernlog_zaehlt_die_fehler():
    zeilen = [
        "MELDUNG tick 45177: TOD Einheit 648 bei (200, 116) [Art 73]",
        "MELDUNG tick 44387: UNERWARTETER SCHADEN Einheit 648 bei (201, 123) [Art 73]",
        "HALT tick 2795: Spiel angehalten - ZIEL SPRINGT Einheit 219: (286, 260) <-> (263, 237) [Art 24]",
        "rechenzeit tick 5123: RECHENZEIT 19.9 ms in einem Aufruf - ein Takt bei Tempo 200 dauert 5.0 ms",
        "rechenzeit tick 5124: RECHENZEIT 19.9 ms in einem Aufruf - ein Takt bei Tempo 100 dauert 10.0 ms",
        "waechter tick 17258 version 159 | faden_runden 38 faden_alter_max 170",
        "waechter tick 17758 version 159 | faden_runden 11 faden_alter_max 131",
    ]
    assert FW.aus_kernlog(zeilen) == {
        "tod_unerwartet": 2,
        "tempo_falsch": 1,
        "befehl_alter_max": 170,
        "ziel_springt": 1,
    }


def test_lord_bedroht_zaehlt_takte_mit_feinden_am_lord():
    lord = "100 140 3 55 227 289 1 0 0 0 0 0 0 0 150000 0 0 1 1 8"

    def feind(t, nr, x):
        return "%d %d 1 24 %d 289 101 0 0 0 0 0 0 0 12500 0 0 %d 1 8" % (t, nr, x, nr + 1000)

    zeilen = [lord] + [feind(100, 200 + i, 300) for i in range(5)]  # 73 Felder weg: keine Gefahr
    zeilen += [feind(110, 200 + i, 270) for i in range(5)]  # ab Takt 110: 43 Felder - Gefahr
    zeilen += ["130 200 weg seit 130"]  # einer weg: nur noch 4
    zeilen += ["150 999 2 22 10 10 1 0 0 0 0 0 0 0 1000 0 0 5 1 8"]
    assert FW.lord_bedroht_takte(zeilen, 3) == 20, "Gefahr von Takt 110 bis 130"
    assert FW.lord_bedroht_takte([z for z in zeilen if " 55 " not in z], 3) == 0, (
        "ohne eigenen Lord keine Zaehlung"
    )


def test_wertung_zeigt_neue_groessen_als_regler_und_partie_zeile(tmp_path):
    # Daniel 23:22 "Ja, weiter so"; 22:57 "neu werte hinzugefuegt werden koennen": jede Messgroesse steht als Regler da, die Fehler einer Partie
    # kommen als Zeile "Partie (Fehler)" in die Wertung
    import json

    from selfaware.telemetry import wertung as W

    ids = [r["messgroesse"] for r in W.regler_lesen()]
    for k in ("lord_bedroht", "tod_unerwartet", "tempo_falsch", "befehl_alter", "ziel_springt"):
        assert k in ids
    p = tmp_path / "fehler.json"
    p.write_text(
        json.dumps(
            {"lage_x": {"lord_bedroht_takte": 3234, "tod_unerwartet": 166, "befehl_alter_max": 978}}
        ),
        encoding="utf-8",
    )
    e = W.fehler_einheit("lage_x", str(p))
    assert e["name"] == "Partie (Fehler)" and e["menge"] == {
        "lord_bedroht": 32.34,
        "tod_unerwartet": 166,
        "befehl_alter": 9.78,
    }
    assert W.punkte(
        e, [{"id": "a", "messgroesse": "lord_bedroht", "arten": "alle", "gewicht": -1.0}]
    ) == {"a": -32.34}
    assert W.fehler_einheit("fehlt", str(p)) is None


def test_lenkerlog_zaehlt_braende_je_gebaeude_und_lord_befehlsfehler():
    # Daniel 24.11.2026 19:56 (Brand) und 20:02 (Lord): beides als Fehlergroesse je Partie auf der Wertungsseite
    zeilen = [
        "BRAND: Gebaeude Nr 25 (Art 8) bei (290,130) brennt (Brandzeit 3) - abgerissen: ABREISSEN ... abgesetzt=true",
        "BRAND: Gebaeude Nr 25 (Art 8) bei (290,130) brennt (Brandzeit 90) - erneut abgerissen: keine Antwort",
        "BRAND: Kornspeicher Nr 19 bei (210,210) brennt - nicht abgerissen (Kornspeicher (Inhalt ginge verloren))",
        "LORD-ZIEL ABGELEHNT: (179, 375) (Befehl angenommen 0) - gesperrt, naechstes Ziel",
        "LORD-BEFEHL WIRKT NICHT: halten nach (229, 300) seit 150 Takten",
        "LORD FLIEHT nach (229, 300) (2 Schuetzen zielen auf ihn)",
    ]
    assert FW.aus_lenkerlog(zeilen) == {"eigene_braende": 2, "lord_befehl": 2}
    from selfaware.telemetry import wertung as W

    ids = [r["messgroesse"] for r in W.regler_lesen()]
    assert "eigene_braende" in ids and "lord_befehl" in ids
