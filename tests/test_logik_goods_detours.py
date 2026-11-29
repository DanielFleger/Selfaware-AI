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


def test_core_export_is_wired_in_kernladen():
    s = source()
    assert re.search(r'adresse\("samurai_goods_event"\)', s)
    assert "core.exposeCode(ag, 6, 0)" in s
