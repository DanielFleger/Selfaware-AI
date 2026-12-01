# -*- coding: utf-8 -*-
"""Kern 174/176 (#367): goods detours and gold hooks in bridge/snapshots/logik_stand_20261129.lua against a mock of UCP3.

Checks without the game: the file compiles; the new code runs in an environment that forbids global assignments like UCP3
("global assignment not permitted in module" - 29.11.2026: a global here would have stopped the whole logik.lua); the hooks
sit on the checked entry bytes; they read return address, player, ware and amount from the stack; gold is measured before and
after the call, reported once; nothing is installed twice, also not after a reload of logik.lua.
The snapshot is based on the ACTIVE logik.lua (module zip selfaware-runtime-0.1.0, = logik_stand_20261117.lua).
"""

import io
import os
import re

import pytest

lupa = pytest.importorskip("lupa")

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SNAPSHOT = os.path.join(REPO, "bridge", "snapshots", "logik_stand_20261129.lua")
BASE = os.path.join(REPO, "bridge", "snapshots", "logik_stand_20261117.lua")


def source():
    return io.open(SNAPSHOT, encoding="utf-8").read()


def block():
    s = source()
    a = s.index("local GOODS_GAIN, GOODS_GAIN_SIZE")
    b = s.index("\nend", s.index("local function goldHooksInstall()")) + 4
    return s[a:b]


MOCK = """
memory = {}
bytes = {}
detours = {}
hooks = {}
originals = {}
reports = {}
calls = {}
core = {
  readInteger = function(a) return memory[a] or 0 end,
  readByte = function(a) return bytes[a] or 0 end,
  readSmallInteger = function(a) return memory[a] or 0 end,
  detourCode = function(f, address, size) detours[#detours + 1] = {f = f, address = address, size = size} end,
  hookCode = function(f, address, argc, conv, size)
    hooks[#hooks + 1] = {f = f, address = address, argc = argc, conv = conv, size = size}
    return function(...) return originals[address](...) end
  end,
}
function gold(p) return 0x0115BDF8 + p * 0x39F4 + 0x4D0 + 60 end
function strict_load(src)
  local env = setmetatable({}, {__index = _G, __newindex = function(_, k)
    error("global assignment not permitted in module: " .. tostring(k), 2) end})
  local f, e = load(src, "goods block", "t", env)
  if not f then error(e) end
  return f()
end
"""


def runtime():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(MOCK)
    lua.execute(
        "_install, _goodsReport, _installGold, state, _installGiveback, _givebackReport, entry = strict_load(...)",
        block()
        + "\nreturn goodsDetoursInstall, goodsReport, goldHooksInstall, SAI_GOODS_STATE, givebackDetourInstall,"
        " givebackReport, ENTRY",
    )
    # the untouched game: the original entry bytes of the exe stand at every hooked address
    lua.execute(
        "for a, want in pairs(entry) do for i, b in ipairs(want) do bytes[a + i - 1] = b end end"
    )
    return lua


# Base lines a later, measured change replaced on purpose (each with its reason); everything else must stay.
REPLACED = {
    # #367 Daniel 29.11.2026 20:42 "Ja, einbauen": tree list gets reife + plantage appended (tests/test_logik_baeume_reife.py)
    '    fb:write("nr art zustand x y stufe rest voll groesse" .. NL)',
    '        fb:write(string.format("%d %d %d %d %d %d %d %d %d", i, core.readSmallInteger(t + 70) or -1, zust,',
    "          core.readSmallInteger(t + 120) or -1, core.readSmallInteger(t + 122) or -1, core.readSmallInteger(t + 108) or -1) .. NL)",
}


def test_snapshot_compiles_and_keeps_the_active_base():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        "function check(s) local f, e = load(s, 'logik.lua', 't'); return f ~= nil, tostring(e) end"
    )
    ok, err = lua.globals().check(source())
    assert ok, err
    base = io.open(BASE, encoding="utf-8").read().splitlines()
    new = source().splitlines()
    assert len(new) > len(base)
    assert set(base) - REPLACED <= set(new)  # only additions to the active logik.lua
    assert not (REPLACED & set(new))  # the replaced lines are really gone, not doubled


def test_new_code_runs_without_any_global_assignment():
    runtime()  # strict_load raises on any global assignment


def test_detours_sit_on_the_checked_entry_bytes_and_install_once():
    lua = runtime()
    assert "installed" in lua.eval("_install()")
    assert lua.eval("#detours") == 2
    assert (lua.eval("detours[1].address"), lua.eval("detours[1].size")) == (0x0041C310, 5)
    assert (lua.eval("detours[2].address"), lua.eval("detours[2].size")) == (0x0041BD70, 7)
    assert lua.eval("_install()") == "detours already installed"
    assert lua.eval("#detours") == 2


def test_reload_finds_the_hook_and_installs_nothing():
    # Kern 179: UCP3 writes a CALL (0xE8) at the entry - measured 29.11.2026 at 0x0041C310 (e8 ab 04 d1 5a); the old check
    # looked for 0xE9 and never saw it
    lua = runtime()
    lua.execute("bytes[0x0041C310] = 0xE8; bytes[0x0045BF50] = 0xE8; bytes[0x00421D70] = 0xE8")
    assert "OFF until the game restarts" in lua.eval("_install()")
    lua.execute(
        "for _, a in ipairs({0x0052EC10, 0x0052E960, 0x00465E60, 0x004CBFA0, 0x004CC000, 0x004ADDD0, 0x004D2000,"
        " 0x0045AF30}) do bytes[a] = 0xE8 end"
    )
    assert "NOT hooked until the game restarts" in lua.eval("_installGold()")
    assert "OFF until the game restarts" in lua.eval("_installGiveback()")
    assert lua.eval("#detours") == 0 and lua.eval("#hooks") == 0


def test_one_changed_gold_entry_does_not_switch_off_the_others():
    # 16:43 freshly started game: another module had changed cmp eax,1Eh to 46h in nonEuroRecruit - all nine stayed off
    lua = runtime()
    lua.execute("bytes[0x0052EC10 + 6] = 0x46; bytes[0x004CC000] = 0xE8")
    text = lua.eval("_installGold()")
    assert text.startswith("gold hooks installed (8)") and text.endswith("buyGoods"), text
    assert lua.eval("#hooks") == 8
    assert 0x0052EC10 in [lua.eval("hooks[%d].address" % i) for i in range(1, 9)]


def test_a_changed_byte_further_in_also_stops_the_hook():
    lua = runtime()
    lua.execute("bytes[0x00421D70 + 7] = 0x90")
    assert "OFF" in lua.eval("_installGiveback()") and lua.eval("#detours") == 0


def test_refund_detour_sits_on_eight_checked_bytes_and_installs_once():
    lua = runtime()
    assert lua.eval("_installGiveback()") == "refund detour installed (0x00421D70)"
    assert (lua.eval("detours[1].address"), lua.eval("detours[1].size")) == (0x00421D70, 8)
    assert list(lua.eval("entry[0x00421D70]").values()) == [
        0x83,
        0xEC,
        0x0C,
        0x56,
        0x8B,
        0x74,
        0x24,
        0x1C,
    ]
    assert lua.eval("_installGiveback()") == "refund detour already installed"
    assert lua.eval("#detours") == 1


def test_refund_detour_reads_the_erased_tile_only_for_the_eraser():
    lua = runtime()
    lua.execute("""
        _installGiveback()
        state.givebackSink = function(...) calls[#calls + 1] = {...} end
        tile = 12345
        memory[0x0191D768 + 0x7A850] = tile
        bytes[0x01A93208 + 0x0029FA30 + tile] = 98; bytes[0x01A93208 + 0x002B3440 + tile] = 8
        memory[0x01A93208 + 0x002029B0 + tile * 2] = 0
        memory[4000] = 0x00482790; memory[4004] = -1; memory[4008] = 1; memory[4012] = 50
        back = detours[1].f({ESP = 4000})
        memory[5000] = 0x00482100; memory[5004] = 37; memory[5008] = 2; memory[5012] = 50
        detours[1].f({ESP = 5000})
    """)
    assert lua.eval("back.ESP") == 4000
    assert list(lua.eval("calls[1]").values()) == [0x00482790, -1, 1, 50, 90, 0]
    assert list(lua.eval("calls[2]").values()) == [0x00482100, 37, 2, 50, -1, -1]


def test_detour_reports_stack_values_and_returns_registers():
    lua = runtime()
    lua.execute("""
        _install()
        state.sink = function(...) calls[#calls + 1] = {...} end
        memory[1000] = 0x00465E90; memory[1004] = 1; memory[1008] = 13; memory[1012] = 5
        regs = {ESP = 1000, EAX = 7}
        back = detours[1].f(regs)
        memory[2000] = 0x00458B00; memory[2004] = 1; memory[2008] = 13; memory[2012] = 1; memory[2016] = 0
        detours[2].f({ESP = 2000})
        memory[2016] = 1
        detours[2].f({ESP = 2000})
    """)
    assert lua.eval("back == regs") and lua.eval("back.EAX") == 7
    got = [tuple(lua.eval("calls[%d]" % i).values()) for i in range(1, 4)]
    assert got[0] == (1, 1, 13, 5, 0x00465E90, 0)
    assert got[1] == (0, 1, 13, 1, 0x00458B00, 0)
    assert got[2][5] == 1


def test_without_a_core_nothing_is_reported_and_nothing_breaks():
    lua = runtime()
    lua.execute("_install(); state.sink = nil; r = detours[1].f({ESP = 1000})")
    assert lua.eval("#calls") == 0 and lua.eval("r.ESP") == 1000


def test_gold_hooks_match_the_checked_signatures():
    lua = runtime()
    assert lua.eval("_installGold()") == "gold hooks installed (9)"
    got = [
        (
            lua.eval("hooks[%d].address" % i),
            lua.eval("hooks[%d].argc" % i),
            lua.eval("hooks[%d].conv" % i),
            lua.eval("hooks[%d].size" % i),
        )
        for i in range(1, 10)
    ]
    assert got == [
        (0x0045BF50, 1, 1, 5),
        (0x0052EC10, 5, 1, 7),
        (0x0052E960, 5, 1, 7),
        (0x00465E60, 3, 0, 6),
        (0x004CBFA0, 4, 1, 5),
        (0x004CC000, 4, 1, 5),
        (0x004ADDD0, 4, 0, 5),
        (0x004D2000, 2, 1, 8),
        (0x0045AF30, 1, 1, 5),
    ]
    assert lua.eval("_installGold()") == "gold hooks already installed"


def test_gold_wrapper_reports_the_change_and_passes_arguments():
    lua = runtime()
    lua.execute("""
        _installGold()
        state.goldSink = function(r, p, d) reports[#reports + 1] = {r, p, d} end
        memory[gold(1)] = 500; memory[gold(2)] = 80
        seen = nil
        originals[0x0052EC10] = function(this, typ, bld, pl, x) seen = {this, typ, bld, pl, x}; memory[gold(1)] = 425; return 7 end
        result = hooks[2].f(11, 29, 5, 1, 0)
        originals[0x0045BF50] = function(this) return 0 end
        hooks[1].f(3)
    """)
    assert lua.eval("result") == 7
    assert list(lua.eval("seen").values()) == [11, 29, 5, 1, 0]
    assert lua.eval("#reports") == 1
    assert list(lua.eval("reports[1]").values()) == [2, 1, -75]


def test_nested_gold_functions_report_once_and_detours_skip_gold_inside():
    lua = runtime()
    lua.execute("""
        _installGold()
        state.goldSink = function(r, p, d) reports[#reports + 1] = {r, p, d} end
        state.sink = function(...) calls[#calls + 1] = {...} end
        memory[gold(1)] = 100
        originals[0x004CC000] = function() memory[gold(1)] = memory[gold(1)] - 20; return 1 end
        originals[0x00465E60] = function()
          memory[gold(1)] = memory[gold(1)] - 10
          hooks[6].f(0, 1, 2, 5)
          memory[3000] = 0; memory[3004] = 1; memory[3008] = 15; memory[3012] = 4
          _goodsReport(true, {ESP = 3000})
          memory[3008] = 2
          _goodsReport(true, {ESP = 3000})
        end
        hooks[4].f(1, 0, 2)
    """)
    assert lua.eval("#reports") == 1
    assert list(lua.eval("reports[1]").values()) == [4, 1, -30]
    assert lua.eval("#calls") == 1 and lua.eval("calls[1][3]") == 2
    assert lua.eval("state.goldDepth") == 0


def test_core_exports_are_wired_in_kernladen():
    s = source()
    assert re.search(r'adresse\("samurai_goods_event"\)', s) and "core.exposeCode(ag, 6, 0)" in s
    assert re.search(r'adresse\("samurai_goods_gold"\)', s) and "core.exposeCode(agold, 3, 0)" in s
    assert (
        re.search(r'adresse\("samurai_goods_giveback"\)', s) and "core.exposeCode(agb, 6, 0)" in s
    )
    assert "JUMP" not in s  # Kern 179: the 0xE9 check is gone everywhere
