"""The order to fill in a moat goes into the bridge once, in its place, and the game's command gets the tile."""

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
    local art, zielNr, zielUid = "halt", 0, 0
    if a.ziel then
      art, zielNr = "unit", tonumber(a.ziel)
    elseif type(a.graben) == "table" then
      art, zielNr, zielUid = "dig", tonumber(a.graben[1]) or 0, tonumber(a.graben[2]) or 0
    elseif type(a.mauer) == "table" then
      art, zielNr, zielUid = "wall", 0, 0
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


def test_the_file_keeps_its_line_ends_and_a_strange_bridge_is_left_alone(tmp_path):
    path = tmp_path / "logik.lua"
    path.write_bytes(BRIDGE.replace("\n", "\r\n").encode())
    assert install.main(path) == "order added"
    text = path.read_bytes()
    assert text.count(b"\n") == text.count(b"\r\n")
    assert install.main(path) == "the order is already there" and path.read_bytes() == text
    path.write_text("another bridge", encoding="utf-8")
    with pytest.raises(ValueError):
        install.main(path)
    assert path.read_text(encoding="utf-8") == "another bridge"
