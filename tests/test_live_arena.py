"""Offline tests for the portable Head-to-Head Live Arena and live-verified fixes."""

from __future__ import annotations

import pathlib

from ai.hands import hands
from tools.live_arena.upstream_worker import project_table


def test_project_table_strips_newer_bridge_columns_for_upstream_main():
    upstream_unit_cols = {
        "nr": "number",
        "besitzer": "owner",
        "typ": "type",
        "x": "x",
        "y": "y",
        "nahangreifer": "melee_attackers",
    }
    raw = (
        "tick 18309\n"
        "nr besitzer typ x y nahangreifer munition uid\n"
        "1 0 44 209 183 0 -1 -1\n"
        "2 4 6 340 186 1 0 118293\n"
    )
    projected = project_table(raw, upstream_unit_cols)
    assert projected == (
        "tick 18309\nnr besitzer typ x y nahangreifer\n1 0 44 209 183 0\n2 4 6 340 186 1\n"
    )


def test_project_table_is_noop_when_all_columns_known():
    cols = {"nr": "number", "typ": "type"}
    raw = "nr typ\n1 44\n"
    assert project_table(raw, cols) == raw


def test_press_due_throttles_held_unit_retries():
    press = hands.Press(lambda _cmds: [])
    press.looked = 100
    press.out = {2: {1: object()}}
    press.held = {1: (2, object())}
    # 1..3 ticks after the last look must not fire a SNAP every single tick
    assert press.due({"view": hands.MATCH_VIEW, "tick": 101}) is None
    assert press.due({"view": hands.MATCH_VIEW, "tick": 103}) is None
    # Once >= max(4, EVERY // 4) ticks have passed, held units are checked again
    min_gap = max(4, hands.EVERY // 4)
    assert press.due({"view": hands.MATCH_VIEW, "tick": 100 + min_gap}) == 100 + min_gap


def test_live_arena_bridge_and_eye_compile_cleanly_in_lua53():
    import lupa

    repo = pathlib.Path(__file__).resolve().parents[1]
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    for rel in ("bridge/villagestudio/logik.lua", "ai/eye/eye.lua"):
        src = (repo / rel).read_text(encoding="utf-8")
        compiled = lua.eval(
            "function(code, name) local fn, err = load(code, name); return fn ~= nil, err end"
        )
        ok, err = compiled(src, rel)
        assert ok, f"{rel} failed Lua 5.3 compile: {err}"
