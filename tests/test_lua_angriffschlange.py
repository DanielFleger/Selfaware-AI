"""logik.lua: Befehlsschlange (Probe 49: 2523 alte Befehle aus frueheren Partien, der Laufbefehl an 5 Bogenschuetzen kam nie dran).
Fuehrt die beiden neuen Stuecke von logik.lua in Lua aus (lupa): ein neuer Befehl ersetzt aeltere fuer dieselben Einheiten; faellt der Takt
(neue Partie), wird die Schlange geleert."""

import pathlib

import pytest

from selfaware import workspace

lupa = pytest.importorskip("lupa")

QUELLE = pathlib.Path(workspace.ROOT, "bridge/snapshots/logik_stand_20261117.lua").read_text(
    encoding="utf-8"
)


def _stueck(anfang, ende):
    i = QUELLE.index(anfang)
    return QUELLE[i : QUELLE.index(ende, i)]


def test_neuer_befehl_ersetzt_aeltere_fuer_dieselben_einheiten():
    lua = lupa.LuaRuntime()
    ersetzen = _stueck("      local neueNr, ersetzt = {}, 0", "      if a.vorrang then")
    f = lua.execute(
        "local angriffSchlange = {{einheiten={1,2}, _als=2}, {einheiten={3}, _als=2}, {einheiten={1}, _als=1}}\n"
        "local function tick() return 5 end\nlocal INFO = 0\nlocal log = function() end\n"
        "local a = {einheiten={1,2,9}, _als=2}\n" + ersetzen + "\nreturn #angriffSchlange, ersetzt"
    )
    assert tuple(f) == (2, 1), "nur der aeltere Befehl fuer 1,2 (gleicher Spieler) faellt weg"


def test_neue_partie_leert_die_schlange():
    lua = lupa.LuaRuntime()
    kopf = _stueck("  -- 17.11.2026 (Probe 49: 2523 alte Befehle", "  schlangeTakt = t")
    f = lua.execute(
        "local angriffSchlange = {{}, {}, {}}\nlocal angriffWarten = {}\nlocal schlangeTakt = 900\nlocal INFO = 0\n"
        "local log = function() end\nlocal t = 3\n"
        + kopf
        + "\nreturn #angriffSchlange, angriffWarten == nil"
    )
    assert tuple(f) == (0, True)
