"""Command book per unit and the "why" tool (docs/plans/Plan_Befehlsbuch.md; Daniel 17.11.2026 17:52 "ja bauen solange du damit sicher so
etwas sagen kannst")."""

import struct

from selfaware.telemetry import befehlsbuch as BB
from selfaware.tools.analysis import einheit_warum as EW


def _befehl_einer_einheit():
    """Stands in for a lenker module giving a command."""
    BB.channel(
        [
            {
                "t": "2197",
                "befehl": "angriff",
                "ziel": {"lauf": [246, 174]},
                "anzahl": "1",
                "einheiten": [335],
            }
        ]
    )


def test_buch_schreibt_kanal_und_ring_mit_quelle_und_nichts_wenn_es_zu_ist(tmp_path):
    pfad = tmp_path / "befehle_x.jsonl"
    _befehl_einer_einheit()  # book closed: nothing, no error
    BB.open_book(str(pfad), lage="lage_x.jsonl.gz", kern_log="k.log", kern_ab=123, spieler=2)
    _befehl_einer_einheit()
    BB.ring(500, 17, 335, 210, 230, 4, 0, 1)
    BB.close_book()
    _befehl_einer_einheit()  # closed again: nothing more
    e = BB.read_book(str(pfad))
    assert [x["art"] for x in e] == ["kopf", "kanal", "ring"]
    assert (
        e[0]["kern_ab"] == 123
        and e[1]["einheiten"] == [335]
        and e[2]["nr"] == 335
        and e[2]["auftrag"] == 17
    )
    # the source is the module that gave the command, not the sending code
    assert e[1]["quelle"].startswith(__name__ + ":_befehl_einer_einheit:") and e[2][
        "quelle"
    ].startswith(__name__ + ":")


def test_leitung_auftrag_landet_im_buch(tmp_path):
    from selfaware.game import kern_leitung as KL

    leitung = KL.Leitung.__new__(KL.Leitung)
    leitung.speicher = bytearray(KL.RING_START + KL.RING_KOPF + KL.RING_N * KL.RING_EINTRAG + 64)
    struct.pack_into("<i", leitung.speicher, 12, 4242)  # core tick
    pfad = tmp_path / "befehle_r.jsonl"
    BB.open_book(str(pfad))
    try:
        leitung.auftrag(KL.LAUF, 77, 100, 120, KL.VORRANG_LAUFEN, 0, 3)
    finally:
        BB.close_book()
    ring = [x for x in BB.read_book(str(pfad)) if x["art"] == "ring"]
    assert ring == [
        dict(
            ring[0],
            t=4242,
            auftrag=KL.LAUF,
            nr=77,
            a=100,
            b=120,
            vorrang=KL.VORRANG_LAUFEN,
            frist=0,
            auftraggeber=3,
        )
    ]


def test_befehlszeile_und_buch_kommen_aus_derselben_auswertung():
    try:
        from selfaware.game.ucp import befehl as B
    except RuntimeError:  # without a game instance the channel cannot be loaded
        return
    paket = {
        "befehle": [
            {"angriff": {"einheiten": [336, 335], "lauf": [246, 174]}},
            {"halten": {"nr": [309], "x": 1, "y": 2}},
        ]
    }
    antwort = [
        "[villagestudio]: ANGRIFF Tick 2197: 2 Einheiten",
        "[villagestudio]: HALTEN Tick 2197: 1 Einheiten",
    ]
    e = B.einheiten_eintraege(paket, antwort)
    assert [(x["t"], x["befehl"], x["einheiten"]) for x in e] == [
        ("2197", "angriff", [335, 336]),
        ("2197", "halten", [309]),
    ]
    assert (
        B.einheiten_zeilen(paket, antwort)[0]
        == 'BEFEHL Tick 2197 angriff {"lauf":[246,174]} an 2 Einheiten: [335, 336]'
    )


def _runde(t, **felder):
    d = {
        "nr": 5,
        "besitzer": 2,
        "typ": 24,
        "x": 10,
        "y": 10,
        "leben": 100,
        "zustand": 101,
        "zielart": 0,
        "zieleinheit": 0,
        "zielgebaeude": 0,
        "laufx": 20,
        "laufy": 10,
        "nahziel": -1,
        "nahangreifer": -1,
    }
    d.update(felder)
    return (t, {5: d}, [d])


def test_laufwechsel_ohne_befehl_heisst_unerklaert_mit_befehl_erklaert():
    runden = [_runde(100), _runde(300, laufx=60, laufy=40)]
    assert [c["klasse"] for c in EW.aenderungen(runden, [])] == ["UNERKLAERT"]
    erklaert = EW.aenderungen(runden, [(250, 5, "KANAL", "angriff lauf (60,40)")])
    assert [c["klasse"] for c in erklaert] == ["erklaert"] and erklaert[0]["grund"][0][0] == 250
    # a command before the earlier round does not explain the change, nor one without a tick
    assert [
        c["klasse"]
        for c in EW.aenderungen(runden, [(90, 5, "KANAL", "x"), (None, 5, "KANAL", "y")])
    ] == ["UNERKLAERT"]
    # in melee the game itself changes the target
    nah = [_runde(100), _runde(300, laufx=60, laufy=40, nahangreifer=77)]
    assert [c["klasse"] for c in EW.aenderungen(nah, [])] == ["SPIEL (Nahkampf)"]
    # walking on by a few fields is no change
    assert EW.aenderungen([_runde(100), _runde(300, laufx=20 + EW.LAUF_SPRUNG, laufy=10)], []) == []


def test_kern_protokoll_ab_der_partie_bis_zur_naechsten_kernsitzung(tmp_path):
    k = tmp_path / "samurai_kern.log"
    alt = "haende tick 900: Gruppe 1, 1 von 1 Einheiten von Spieler 2, Auftrag Auftrag { art: 9, a: 1, b: 0 }, Vorrang 3 - abgesetzt, Einheiten [5]\n"
    k.write_text(alt, encoding="utf-8")
    ab = k.stat().st_size
    with open(k, "a", encoding="utf-8") as f:
        f.write("leitung tick 2: gemeinsamer Speicher A\n")
        f.write(
            "haende tick 150: Gruppe 2, 2 von 2 Einheiten von Spieler 2, Auftrag Auftrag { art: 17, a: 3, b: 4 }, Vorrang 4 - abgesetzt, Einheiten [5, 6]\n"
        )
        f.write(
            "wegkette tick 160: Einheit 6 am Wegpunkt (1,2) - weiter: Lauf (3,4), danach noch 2\n"
        )
        f.write("leitung tick 2: gemeinsamer Speicher B\n")  # next game
        f.write(
            "haende tick 50: Gruppe 3, 1 von 1 Einheiten von Spieler 2, Auftrag Auftrag { art: 9, a: 1, b: 0 }, Vorrang 3 - abgesetzt, Einheiten [5]\n"
        )
    e = EW.kern_lesen(str(k), ab)
    assert [(t, nr) for t, nr, _ in e] == [(150, 5), (150, 6), (160, 6)]
    assert EW.kern_lesen(str(k), ab, {6}) == [x for x in e if x[1] == 6]


def test_ziel_tot_ist_spiel_ziel_noch_da_bleibt_unerklaert():
    feind = {"nr": 314, "besitzer": 1, "typ": 22, "x": 30, "y": 30, "leben": 100}
    a = _runde(100, zielart=4, zieleinheit=314)
    weg = (
        300,
        {5: dict(a[1][5], zielart=3, zieleinheit=0)},
        [dict(a[1][5], zielart=3, zieleinheit=0)],
    )
    assert [c["klasse"] for c in EW.aenderungen([a, weg], [])] == ["SPIEL (Ziel tot)"]
    noch_da = (300, weg[1], weg[2] + [feind])  # Gegenprobe: das alte Ziel lebt noch
    assert [c["klasse"] for c in EW.aenderungen([a, noch_da], [])] == ["UNERKLAERT"]


def test_spur_lesen_ab_der_partie_mit_treffern_bis_zur_naechsten(tmp_path):
    """Kern 40 (17.11.2026): die Spur je Takt. Gelesen ab der Stelle im Befehlsbuch, bis zur naechsten Partie; ein Treffer nennt den Schuetzen."""
    p = tmp_path / "samurai_spur.log"
    p.write_text("1 5 2 3 1 1 1 0 0 0 0 0 0 0 100 0 0\n", encoding="utf-8")  # alte Partie
    ab = p.stat().st_size
    with open(p, "a", encoding="utf-8") as f:
        f.write("spur epoche 2 tick 1\n")
        f.write("10 5 2 3 10 10 1 0 0 0 0 0 0 0 100 0 0\n")
        f.write("12 5 2 3 10 10 1 0 0 0 0 0 0 0 90 0 0 | treffer 10 von [9]\n")
        f.write("13 5 weg\n")
        f.write("spur epoche 3 tick 1\n")
        f.write("2 5 2 3 1 1 1 0 0 0 0 0 0 0 100 0 0\n")
    s = EW.spur_lesen(str(p), ab, {5})
    assert [t for t, _n, _x in s] == [10, 12, 13]
    assert "treffer 10 von [9]" in s[1][2] and "weg" in s[2][2]
