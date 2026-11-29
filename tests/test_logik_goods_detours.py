# -*- coding: utf-8 -*-
"""Kern 174 (#367): the goods detours in bridge/snapshots/logik_stand_20261129.lua, run against a mock of UCP3's core.

Checks without the game: the file compiles, the detours sit on the checked entry bytes (5 / 7), they read return address,
player, ware and amount from the stack, give the registers back unchanged, install only once, and stay silent without a core.
"""

import io
import os
import re

import pytest

lupa = pytest.importorskip("lupa")

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SNAPSHOT = os.path.join(REPO, "bridge", "snapshots", "logik_stand_20261129.lua")


def source():
    return io.open(SNAPSHOT, encoding="utf-8").read()


def block():
    s = source()
    a = s.index("local GOODS_GAIN, GOODS_GAIN_SIZE")
    b = s.index("\nend", s.index("local function goodsDetoursInstall()")) + 4
    return s[a:b]


def runtime():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        detours = {}
        memory = {}
        core = {
          readInteger = function(a) return memory[a] or 0 end,
          detourCode = function(f, address, size) detours[#detours + 1] = {f = f, address = address, size = size} end,
        }
        calls = {}
    """)
    lua.execute(block() + "\nreturn nil")
    lua.execute(block() + "\n_install = goodsDetoursInstall\n")
    return lua


def test_snapshot_compiles():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("function check(s) local f, e = load(s, 'logik.lua', 't'); return f ~= nil, tostring(e) end")
    ok, err = lua.globals().check(source())
    assert ok, err


def test_detours_sit_on_the_checked_entry_bytes_and_install_once():
    lua = runtime()
    assert "installed" in lua.eval("_install()")
    assert lua.eval("#detours") == 2
    assert (lua.eval("detours[1].address"), lua.eval("detours[1].size")) == (0x0041C310, 5)
    assert (lua.eval("detours[2].address"), lua.eval("detours[2].size")) == (0x0041BD70, 7)
    assert lua.eval("_install()") == "detours already installed"
    assert lua.eval("#detours") == 2


def test_detour_reports_stack_values_and_returns_registers():
    lua = runtime()
    lua.execute("""
        _install()
        SAI_GOODS_STATE.sink = function(...) calls[#calls + 1] = {...} end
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
    assert got[0] == (1, 1, 13, 5, 0x00465E90, 0)   # into store, player 1, apples, 5, caller ProcessBuyOrSell, no probe
    assert got[1] == (0, 1, 13, 1, 0x00458B00, 0)   # out of store, eaten
    assert got[2][5] == 1                           # dry run flag passed on


def test_without_a_core_nothing_is_reported_and_nothing_breaks():
    lua = runtime()
    lua.execute("_install(); SAI_GOODS_STATE.sink = nil; r = detours[1].f({ESP = 1000})")
    assert lua.eval("#calls") == 0 and lua.eval("r.ESP") == 1000


def gold_runtime():
    """Mock UCP3 with hookCode; returns a runtime where `hooks[i]` holds the wrapper, address, argc, convention and size."""
    s = source()
    a = s.index("local GOLD_HOOKS = {")
    b = s.index("\nend", s.index("local function goldHooksInstall()")) + 4
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        hooks = {}
        memory = {}
        reports = {}
        originals = {}
        core = {
          readInteger = function(a) return memory[a] or 0 end,
          hookCode = function(f, address, argc, conv, size)
            hooks[#hooks + 1] = {f = f, address = address, argc = argc, conv = conv, size = size}
            return function(...) return originals[address](...) end
          end,
        }
        SAI_GOODS_STATE = { installed = false, sink = nil, errors = 0, goldDepth = 0 }
        SAI_GOODS_STATE.goldSink = function(r, p, d) reports[#reports + 1] = {r, p, d} end
        function gold(p) return 0x0115BDF8 + p * 0x39F4 + 0x4D0 + 60 end
    """)
    lua.execute(s[a:b] + "\n_installGold = goldHooksInstall\n")
    return lua


def test_gold_hooks_match_the_checked_signatures():
    lua = gold_runtime()
    assert lua.eval("_installGold()") == "gold hooks installed (9)"
    got = [(lua.eval("hooks[%d].address" % i), lua.eval("hooks[%d].argc" % i), lua.eval("hooks[%d].conv" % i),
            lua.eval("hooks[%d].size" % i)) for i in range(1, 10)]
    assert got == [(0x0045BF50, 1, 1, 5), (0x0052EC10, 5, 1, 7), (0x0052E960, 5, 1, 7), (0x00465E60, 3, 0, 6),
                   (0x004CBFA0, 4, 1, 5), (0x004CC000, 4, 1, 5), (0x004ADDD0, 4, 0, 5), (0x004D2000, 2, 1, 8),
                   (0x0045AF30, 1, 1, 5)]
    assert lua.eval("_installGold()") == "gold hooks already installed"


def test_gold_wrapper_reports_the_change_and_passes_arguments():
    lua = gold_runtime()
    lua.execute("""
        _installGold()
        memory[gold(1)] = 500; memory[gold(2)] = 80
        seen = nil
        originals[0x0052EC10] = function(this, typ, bld, pl, x) seen = {this, typ, bld, pl, x}; memory[gold(1)] = 425; return 7 end
        result = hooks[2].f(11, 29, 5, 1, 0)   -- nonEuroRecruit: a mercenary for 75 gold
        originals[0x0045BF50] = function(this) return 0 end
        hooks[1].f(3)                          -- updateTaxing without any change
    """)
    assert lua.eval("result") == 7
    assert list(lua.eval("seen").values()) == [11, 29, 5, 1, 0]
    assert lua.eval("#reports") == 1
    assert list(lua.eval("reports[1]").values()) == [2, 1, -75]


def test_nested_gold_functions_report_once_and_detours_skip_gold_inside():
    lua = gold_runtime()
    lua.execute(block() + "\n_goodsReport = goodsReport\n")
    lua.execute("""
        _installGold()
        memory[gold(1)] = 100
        detourCalls = {}
        SAI_GOODS_STATE.sink = function(...) detourCalls[#detourCalls + 1] = {...} end
        originals[0x004CC000] = function() memory[gold(1)] = memory[gold(1)] - 20; return 1 end   -- buyGoods
        originals[0x00465E60] = function()                                                  -- ProcessBuyOrSell
          memory[gold(1)] = memory[gold(1)] - 10
          hooks[6].f(0, 1, 2, 5)                       -- a wrapped gold function inside another one
          memory[3000] = 0; memory[3004] = 1; memory[3008] = 15; memory[3012] = 4
          _goodsReport(true, {ESP = 3000})              -- gold through processResourceGain inside: skipped
          memory[3008] = 2
          _goodsReport(true, {ESP = 3000})              -- wood inside: reported
        end
        hooks[4].f(1, 0, 2)
    """)
    assert lua.eval("#reports") == 1
    assert list(lua.eval("reports[1]").values()) == [4, 1, -30]
    assert lua.eval("#detourCalls") == 1 and lua.eval("detourCalls[1][3]") == 2
    assert lua.eval("SAI_GOODS_STATE.goldDepth") == 0


def test_core_export_is_wired_in_kernladen():
    s = source()
    assert re.search(r'adresse\("samurai_goods_event"\)', s)
    assert "core.exposeCode(ag, 6, 0)" in s
    assert re.search(r'adresse\("samurai_goods_gold"\)', s)
    assert "core.exposeCode(agold, 3, 0)" in s
