# -*- coding: utf-8 -*-
"""Leichen-Pruefung (baukasten/leichen.py, configs/modulziele.json; Daniel 24.11.2026 20:11 "wichtig ist das solche leichen nicht mehr
unerkannt im code bleiben", 20:14 "Ja, so bauen")."""

from selfaware.baukasten import aufstellung as A
from selfaware.baukasten import karte as K
from selfaware.baukasten import leichen as Z


def _partie():
    return A.anwenden({"aufstellung": "lobby_wie_partie34"})[0]


def test_jedes_modul_hat_eine_zielart():
    namen = {m.name for m in K.alle_module()}
    ziele = K.ziele()
    assert namen - set(ziele) == set(), "Module ohne Zielart in configs/modulziele.json"
    assert set(ziele) - namen == set(), "Zielart fuer ein Modul, das es auf der Karte nicht gibt"
    assert {v["ziel"] for v in ziele.values()} <= set(K.ZIELARTEN)
    assert all(v.get("quelle") and v.get("von") for v in ziele.values()), (
        "jede Einstufung nennt Quelle und wer sie traf"
    )


def test_findet_die_versteckte_bedingung_der_lordwache():
    # Versuch 4 (24.11.): die Lord-Wache stand unter `if streitkolben:`, die Karte nannte nur lord_feuer
    lordwache = next(m for m in K.alle_module() if m.name == "Lordwache")
    e = Z.pruefen(lordwache, _partie())
    assert e["stand"] == "aus" and "streitkolben" in e["gruende"]
    # mit Streitkolben-Ziel haengt sie nur noch an Werten aus dem Spiel (feldzug)
    assert Z.pruefen(lordwache, {**_partie(), "streitkolben": "50"})["stand"] == "im Spiel"


def test_kein_dauerziel_ist_in_der_partie_aus():
    # Fang: ein Modul, das zum Spiel gegen alle Liga-Teams gehoert, darf in der Partie-Aufstellung nicht still aus sein
    assert Z.dauerziele_aus(_partie()) == []


def test_gegenprobe_der_fang_greift(monkeypatch):
    # stuende die Lord-Wache als Dauerziel da (wie bis heute stillschweigend), meldet der Fang sie
    echt = K.ziele()
    monkeypatch.setattr(
        K,
        "ziele",
        lambda: {**echt, "Lordwache": {"ziel": "dauerziel", "quelle": "Gegenprobe", "von": "Test"}},
    )
    assert [m.name for m, _ in Z.dauerziele_aus(_partie())] == ["Lordwache"]
