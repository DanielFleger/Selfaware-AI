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


install, hands, wire = load("install"), load("hands"), load("wire")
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
# how the bridge carries out a file of orders and remembers their numbers, shortened from logik.lua
REMEMBERS = """local erledigt = {}

local function handleCommand(cmd)
  local liste = cmd.befehle
  local ok, fehler, uebersprungen = 0, 0, 0
  for i = 1, #liste do
    local c = liste[i]
    if type(c) == "table" and c.id ~= nil and erledigt[c.id] then
      uebersprungen = uebersprungen + 1
    else
      done[#done + 1] = c.what
      ok = ok + 1
      if type(c) == "table" and c.id ~= nil then erledigt[c.id] = true end
    end
  end
  if ok + fehler > 1 or uebersprungen > 0 then
    told = ok
  end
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
    answers, _, loop = ANSWERS.partition("local function handleCommand")
    receipt = next(line for line in loop.split("\n") if "QUITTUNG" in line)
    remembers = REMEMBERS.replace("    told = ok\n  end\n", "    told = ok\n  end\n%s\n" % receipt)
    path.write_bytes(
        (answers + remembers + "  if cmd.dialogJa ~= nil then\n" + BRIDGE)
        .replace("\n", "\r\n")
        .encode()
    )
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


def orders_of(lua, bridge):
    """(the bridge's function that carries out a file, what it has carried out) and how many numbers it remembers."""
    lua.execute("done = {}")
    count = "function() local n = 0 for _, t in ipairs({%s}) do for _ in pairs(t) do n = n + 1 end end return n end"
    tables = "erledigt, davor" if "davor" in bridge else "erledigt"
    take, kept = lua.execute(bridge + "return handleCommand, " + count % tables)

    def file(*numbers):
        take(
            lua.table_from(
                {"befehle": lua.table_from([lua.table_from({"id": n, "what": n}) for n in numbers])}
            )
        )
        return list(lua.eval("done").values())

    return file, kept


def test_the_bridge_remembers_the_orders_of_its_last_files_and_not_those_of_the_whole_match():
    lupa = pytest.importorskip("lupa")
    file, kept = orders_of(lupa.LuaRuntime(), install.forgetful(REMEMBERS))
    for n in range(1, 1000, 2):
        file(n, n + 1)
    assert kept() == 4
    _file, kept = orders_of(lupa.LuaRuntime(), REMEMBERS)
    for n in range(1, 1000, 2):
        _file(n, n + 1)
    assert kept() == 1000, "the bridge as it was forgets none"


def test_an_order_that_comes_again_is_still_carried_out_once():
    file, _kept = orders_of(pytest.importorskip("lupa").LuaRuntime(), install.forgetful(REMEMBERS))
    file(1, 2)
    file(1, 2)  # the same file again
    file(1, 2, 3)  # and grown, over and over
    file(1, 2, 3, 4)
    file(1, 2, 3, 4, 5, 5)
    file(6)
    assert file(1, 2, 3, 4, 5) == [1, 2, 3, 4, 5, 6]


def test_the_memory_is_put_in_once_and_a_bridge_that_remembers_otherwise_is_left_alone():
    after = install.forgetful(REMEMBERS)
    assert after != REMEMBERS and install.forgetful(after) == after
    with pytest.raises(ValueError):
        install.forgetful(BRIDGE)


# how the bridge answers a question about the game's memory and acknowledges a file, shortened from logik.lua
ANSWERS = """local function einzelbefehl(cmd)
  if cmd.peek ~= nil then
    local a, zeile = cmd.peek, { string.format("%08X", cmd.peek + 1) }
    log(INFO, string.format("PEEK 0x%08X: %s", a, table.concat(zeile, " ")))
    return true
  end
  log(INFO, "ANGRIFF " .. cmd.angriff)
  return true
end

local function handleCommand(cmd)
  local liste = cmd.befehle
  local ok, fehler, uebersprungen = 0, 0, 0
  for i = 1, #liste do
    local c = liste[i]
    local gut, err = pcall(einzelbefehl, c)
    if gut and err then ok = ok + 1 end
  end
  if cmd.id ~= nil then log(INFO, "QUITTUNG " .. tostring(cmd.id)) end
end

return handleCommand
"""


def log_of(bridge, commands):
    """The lines this bridge writes for one file of these commands."""
    lua, lines = pytest.importorskip("lupa").LuaRuntime(), []
    lua.globals().log = lambda _level, line: lines.append(line)
    file = lua.execute(bridge)
    file(
        lua.table_from({"id": 7, "befehle": lua.table_from([lua.table_from(c) for c in commands])})
    )
    return lines


def peeks(*addresses):
    return [{"peek": address, "worte": 1} for address in addresses]


def test_many_questions_are_answered_in_one_line_and_read_as_before():
    asked = [*peeks(1, 2), {"angriff": "a"}, *peeks(3, 4)]
    short, before = install.in_one_line(ANSWERS), log_of(ANSWERS, asked)
    after = log_of(short, wire.briefly(asked))
    assert [len(before), len(after)] == [6, 4]
    assert after[1] == "ANGRIFF a" and after[-1] == before[-1] == "QUITTUNG 7"
    assert hands.read_back(after) == hands.read_back(before) and len(hands.read_back(after)) == 4


def test_who_does_not_ask_for_one_line_gets_his_lines_and_the_old_bridge_answers_her_too():
    short, asked = install.in_one_line(ANSWERS), peeks(1, 2, 3)
    assert log_of(short, asked) == log_of(ANSWERS, asked)
    assert log_of(ANSWERS, wire.briefly(asked)) == log_of(ANSWERS, asked)


def test_the_answers_for_two_who_ask_together_are_still_told_apart():
    line = wire.Line(lambda commands: log_of(install.in_one_line(ANSWERS), wire.briefly(commands)))
    rider = wire.Rider(peeks(3, 4))
    hers = line._sent(peeks(1, 2), [rider])
    assert set(hands.read_back(hers)) == {1, 2} and set(hands.read_back(rider.lines)) == {3, 4}


def test_no_line_grows_longer_than_the_log_is_known_to_hold():
    asked = peeks(*range(1, 4001))
    lines = log_of(install.in_one_line(ANSWERS), wire.briefly(asked))
    assert max(map(len, lines)) <= install.LONGEST and len(lines) > 2
    assert len(hands.read_back(lines)) == 4000


def test_the_one_line_is_put_in_once_and_a_bridge_that_answers_otherwise_is_left_alone():
    after = install.in_one_line(ANSWERS)
    assert after != ANSWERS and install.in_one_line(after) == after
    with pytest.raises(ValueError):
        install.in_one_line(BRIDGE)


# where the order to save goes in, and the game behind it, shortened from logik.lua
BUTTONS = """local function einzelbefehl(cmd)
  if cmd.dialogJa ~= nil then
    return "button"
  end
  return false
end

return einzelbefehl
"""


def saving(view=14, mode=99, breaks=False):
    """(the bridge's order, what it has called in the game, what it has told) on this screen in this kind of match."""
    lua = pytest.importorskip("lupa").LuaRuntime(unpack_returned_tuples=True)
    memory, called, told = {0x01FE7D1C: view, 0x0191DD80: mode}, [], []

    def text(at):
        raw = b"".join(
            memory[n].to_bytes(4, "little", signed=True)
            for n in range(at, at + 48, 4)
            if n in memory
        )
        assert raw.endswith(b"\0")
        return raw.rstrip(b"\0").decode()

    def expose(at, many, how):
        def call(*given):
            assert (len(given), how) == (many, 1)
            called.append((at, *given[:2], text(given[2])) if many == 3 else (at, *given))
            if breaks:
                raise RuntimeError("broken")

        return call

    core = lua.eval("{}")
    core.readInteger, core.writeInteger = memory.get, memory.__setitem__
    core.allocate, core.exposeCode = (lambda many: 0x5000), expose
    lua.globals().core, lua.globals().INFO = core, 1
    lua.globals().log = lambda _level, line: told.append(line)
    return lua, lua.execute(install.with_save(BUTTONS)), called, told


@pytest.mark.parametrize("name", ["SAI 01-02 16.58 P1 Sturm T169298", "a", "abc", "abcd"])
@pytest.mark.parametrize("view", [14, 16])
def test_the_match_is_saved_by_the_games_own_two_calls_and_without_the_dialog(name, view):
    lua, order, called, told = saving(view)
    assert order(lua.table(sichern=name)) is True
    # source: OpenSHC - ResourceManager::resolveResourceFileName, FilePackager::writeMapOrSaveFile, MapDefinedData + 0x3289C
    assert called == [
        (0x00478360, 0x011BF130, 1, name + ".sav"),
        (0x00474480, 0x00F2B3D0, 0x00B601BC + 0x3289C),
    ]
    assert told == ["GESICHERT %s: ok=true" % name]
    assert hands.Hands(lambda commands: told, 2).save(name)
    assert order(lua.table(dialogJa=True)) == "button" and order(lua.table()) is False


@pytest.mark.parametrize(
    ("name", "view", "mode"),
    [("a", 41, 99), ("a", 14, 1), ("../a", 14, 99), ("a" * 33, 14, 99), ("", 14, 99)],
)
def test_outside_a_match_of_his_own_or_without_a_plain_name_nothing_is_saved(name, view, mode):
    lua, order, called, told = saving(view, mode)
    assert order(lua.table(sichern=name)) is True
    assert called == [] and "ok=false" in told[0]
    assert not hands.Hands(lambda commands: told, 2).save(name)


def test_a_save_that_breaks_off_is_told():
    lua, order, _called, told = saving(breaks=True)
    order(lua.table(sichern="a"))
    assert told[0].startswith("GESICHERT a: ok=false") and "broken" in told[0]


def test_the_order_to_save_is_put_in_once():
    after = install.with_save(BUTTONS)
    assert hands.saves(after) and not hands.saves(BUTTONS) and install.with_save(after) == after
    windows = install.with_save(BUTTONS.replace("\n", "\r\n"))
    assert windows.replace("\r\n", "\n") == after and windows.count("\r\n") == windows.count("\n")
    with pytest.raises(ValueError, match="dialog button"):
        install.with_save("return 1")
