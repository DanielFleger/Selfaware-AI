"""#365 Plan_Wegaufzeichnung.md (Daniel 17.11.2026 19:04 "Ja, einbauen"): Weg-Ebene je Lesen gesichert, Eingang je Gebaeude im Lagebild."""

import importlib
import pathlib

import pytest

from selfaware import workspace
from selfaware.services import wegkarte as W


def _ebene(tmp_path, tick, x0, y0, x1, y1, zeile):
    p = tmp_path / ("wk_%d.txt" % tick)
    p.write_text(
        "tick %d x0=%d y0=%d x1=%d y1=%d\n%s\n" % (tick, x0, y0, x1, y1, zeile), encoding="utf-8"
    )
    return str(p)


def test_jedes_lesen_wird_angehaengt_und_bleibt_lesbar(tmp_path, monkeypatch):
    ziel = tmp_path / "wegebene_x.txt.gz"
    monkeypatch.setattr(W, "SICHERN_NACH", str(ziel))
    assert W._sichern(_ebene(tmp_path, 979, 0, 0, 1, 0, "ff:0:1:0:0:0 00:0:1:0:0:0"))
    assert W._sichern(_ebene(tmp_path, 4286, 5, 6, 5, 6, "11:0:2:0:0:0"))
    alle = W.gesichert_lesen(str(ziel))
    assert [k["tick"] for k in alle] == [979, 4286]
    assert (alle[1]["x0"], alle[1]["y0"], alle[1]["x1"], alle[1]["y1"]) == (5, 6, 5, 6)
    assert alle[0]["zeilen"] == ["ff:0:1:0:0:0 00:0:1:0:0:0"] and alle[1]["zeilen"] == [
        "11:0:2:0:0:0"
    ]


def test_ohne_ziel_wird_nichts_geschrieben(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "SICHERN_NACH", None)
    assert not W._sichern(_ebene(tmp_path, 1, 0, 0, 0, 0, "ff:0:1:0:0:0"))
    assert not list(tmp_path.glob("*.gz"))


def test_karte_holen_sichert_nur_eine_passende_antwort(monkeypatch):
    gerufen = []
    monkeypatch.setattr(W, "_sichern", lambda *a: gerufen.append(1) or True)
    monkeypatch.setattr(W, "als_gelaende", lambda k: ["karte"])
    monkeypatch.setattr(
        W, "lesen", lambda *a: {"tick": 500, "x0": 0, "y0": 0, "x1": 399, "y1": 399, "f": {}}
    )
    antwort = ["WEGKARTE Tick 500 (0,0)-(399,399)"]
    assert W.karte_holen(lambda *a, **k: antwort) == ["karte"] and gerufen == [1]
    # alte Datei (anderer Takt als die Antwort): nichts gesichert, None
    assert W.karte_holen(
        lambda *a, **k: ["WEGKARTE Tick 777 (0,0)-(399,399)"]
    ) is None and gerufen == [1]
    # Ausschnitt: nur wenn Takt UND Rechteck passen
    monkeypatch.setattr(
        W, "lesen", lambda *a: {"tick": 600, "x0": 10, "y0": 10, "x1": 40, "y1": 40, "f": {}}
    )
    assert (
        W.ausschnitt_holen(
            10, 10, 40, 40, befehl_fn=lambda *a, **k: ["WEGKARTE Tick 600 (10,10)-(40,40)"]
        )
        is not None
    )
    assert (
        W.ausschnitt_holen(
            10, 10, 41, 40, befehl_fn=lambda *a, **k: ["WEGKARTE Tick 600 (10,10)-(41,40)"]
        )
        is None
    )
    assert gerufen == [1, 1]


def test_lies_gebaeude_liest_eingang_und_alte_dateien(tmp_path, monkeypatch):
    waechter = importlib.import_module("selfaware.micro.tasks.waechter")
    datei = tmp_path / "gebaeude.txt"
    datei.write_text(
        "nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer ex ey\n"
        "52 2 32 111 146 100 9 1 0 0 0 0 0 113 150\n"
        "53 2 3 235 61 60 10 1 0 0 0 0 0\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(waechter, "GEBAEUDEDATEI", str(datei))
    G = waechter.lies_gebaeude()
    assert (G[52]["ex"], G[52]["ey"]) == (113, 150)
    assert G[53]["ex"] is None and G[53]["feuer"] == 0


def test_spielmodul_schreibt_eingang_und_ist_gueltiges_lua():
    lua = pathlib.Path(workspace.ROOT, "bridge/snapshots/logik_stand_20261117.lua").read_text(
        encoding="utf-8"
    )
    assert (
        'fg:write("nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer ex ey" .. NL)'
        in lua
    )
    block = lua[lua.index("ware feuer ex ey") :][:6000]
    assert (
        "core.readSmallInteger(b + 0x112) or -1, core.readSmallInteger(b + 0x114) or -1) .. NL)"
        in block
    )
    assert block.count("%d") >= 15
    lupa = pytest.importorskip("lupa.lua54")
    pruef = lupa.LuaRuntime().eval(
        "function(s) local f, e = load(s); if f then return 'OK' else return e end end"
    )
    assert pruef(lua) == "OK"
    assert pruef("local x = (1 + ") != "OK"  # Gegenprobe: der Pruefer erkennt kaputtes Lua


def test_kernvergleich_ueberspringt_eingang():
    from selfaware.tools.experiments import kern_vergleich as K

    nur_a, nur_b, unterschiede = K.vergleiche({1: {"typ": "3", "ex": "5"}}, {1: {"typ": "3"}})
    assert not unterschiede
