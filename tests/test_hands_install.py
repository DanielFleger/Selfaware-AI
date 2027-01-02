"""The orders the bridge does not know go into it once, in their place, and the game's command gets what they name."""

import importlib.util
import pathlib

import pytest

HANDS = pathlib.Path(__file__).resolve().parents[1] / "ai" / "hands"


def load(name):
    spec = importlib.util.spec_from_file_location("tested_" + name, HANDS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


install, hands = load("install"), load("hands")
# the part of the bridge's order that picks kind and aim, shortened from logik.lua
BRIDGE = """return function(a)
    if laufDirekt and type(a.lauf) == "table" then
      return "direct", a.lauf[1], a.lauf[2]
    end
    local art, zielNr, zielUid = "halt", 0, 0
    if a.ziel then
      art, zielNr = "unit", tonumber(a.ziel)
    elseif type(a.graben) == "table" then
      art, zielNr, zielUid = "dig", tonumber(a.graben[1]) or 0, tonumber(a.graben[2]) or 0
    elseif type(a.mauer) == "table" then
      art, zielNr, zielUid = "wall", 0, 0
    elseif type(a.lauf) == "table" then
      art, zielNr, zielUid = "move", a.lauf[1], a.lauf[2]
    end
    return art, zielNr, zielUid
end
"""


def test_the_order_is_put_in_once_and_then_known_to_her():
    after = install.with_moat(BRIDGE)
    assert not hands.fills_moats(BRIDGE) and hands.fills_moats(after)
    assert install.with_moat(after) == after


def test_the_game_is_told_to_fill_that_tile_and_the_other_orders_stay():
    lua = pytest.importorskip("lupa").LuaRuntime()
    order = lua.execute(install.with_moat(BRIDGE))
    assert order(lua.eval("{zuschuetten = {120, 87}}")) == (install.FILL, 120, 87)
    assert order(lua.eval("{graben = {120, 87}}")) == ("dig", 120, 87)
    assert order(lua.eval("{ziel = 5}")) == ("unit", 5, 0)
    assert order(lua.eval("{mauer = {1, 2}}")) == ("wall", 0, 0)


def test_a_recruit_walks_by_the_games_own_command_and_everybody_else_directly():
    lua = pytest.importorskip("lupa").LuaRuntime()
    lua.execute("laufDirekt = true")
    for known in (False, True):
        bridge = install.with_orders(BRIDGE) if known else BRIDGE
        order = lua.execute(bridge)
        assert hands.clicks(bridge) is known
        assert order(lua.eval("{lauf = {120, 87}}")) == ("direct", 120, 87)
        first = order(lua.eval("{lauf = {120, 87}, %s = true}" % hands.AS_A_CLICK))
        assert first == ("move" if known else "direct", 120, 87)
    assert install.with_orders(bridge) == bridge


def test_the_file_keeps_its_line_ends_and_a_strange_bridge_is_left_alone(tmp_path):
    path = tmp_path / "logik.lua"
    path.write_bytes(BRIDGE.replace("\n", "\r\n").encode())
    assert install.main(path) == "orders added"
    text = path.read_bytes()
    assert text.count(b"\n") == text.count(b"\r\n")
    assert install.main(path) == "the orders are already there" and path.read_bytes() == text
    path.write_text("another bridge", encoding="utf-8")
    with pytest.raises(ValueError):
        install.main(path)
    assert path.read_text(encoding="utf-8") == "another bridge"


def test_every_order_for_siege_engines_reaches_the_game_with_its_kind_and_what_it_names():
    lua = pytest.importorskip("lupa").LuaRuntime()
    # memory in which every address reads as itself: so the answer shows from where the bridge took the number behind the name
    lua.execute("core = {readInteger = function(a) return a end}")
    lua.execute("GEBAEUDE = 0xF98520")  # source: logik.lua, GEBAEUDE
    lua.execute("G_SCHRITT = 812")  # source: logik.lua, G_SCHRITT
    order = lua.execute(install.with_orders(BRIDGE))
    building, unit = 0xF98520 + 7 * 812 + 0xEC, 0x0138854C + 7 * 1168 + 0x98
    assert order(lua.eval("{zelt = 7}")) == (15, 7, building)
    assert order(lua.eval("{bemannen = 7}")) == (16, 7, unit)
    assert order(lua.eval("{verlassen = 7}")) == (17, 7, unit)
    assert order(lua.eval("{boden = {120, 87}}")) == (5, 120, 87)
    assert order(lua.eval("{mauerfeld = {120, 87}}")) == (23, 0x023372F8 + 87 * 12 + 8 + 120, 0)
    assert order(lua.eval("{zuschuetten = {120, 87}}")) == (install.FILL, 120, 87)
    assert order(lua.eval("{mauer = {1, 2}}")) == ("wall", 0, 0)


def test_a_bridge_with_some_of_the_orders_gets_the_missing_ones_only():
    half, whole = install.with_moat(BRIDGE), install.with_orders(BRIDGE)
    assert install.with_orders(half) == whole == install.with_orders(whole)
    assert hands.works_engines(whole) and not hands.works_engines(half)
