"""Offline safety tests for the eye (eye.lua, eye_page.py), Lua bridge (logik.lua), and Hands (hands.py).

Runs real `ai/eye/eye.lua` and `bridge/villagestudio/logik.lua` inside strict UCP3-like Lua
sandboxes (forbidding global assignments) and verifies:
1. Wall flag parity (`LogicLayer & 0x100`, rejecting crenellation-only `0x200` and decor masks),
   damaged wall owner masking (`WallOwnerLayer & 7`), 32-bit terrain indices (`> 65,535`), exact
   wall targeting by default, and ranged artillery (`39`/`40`/`41`) vs Battering Ram (`59`).
2. Dispatch-time target UID & type verification for construct (`15`), man (`16`), leave (`17`), and
   attack-building (`9`) commands, with zero engine commands emitted on vanished/replaced slots.
3. Correlated `DISPATCH_RESULT` outcomes via `Hands.attack_wall`, `Hands.attack_building`,
   `Hands.construct_siege`, `Hands.man_siege`, and `Hands.await_dispatch`, with backward
   compatibility for legacy 2-argument callers and existing engine orders.
4. Checked atomic `eye.json` writes with `.prev` rollback, `os.rename = nil` `outDirty`/
   `lastGoodBytes` recovery, starting corners (`0x01A275D0`), OpenSHC exclusive slot bounds
   (`MAX_UNIT_ID = 2499`, `MAX_BUILDING_ID = 1999`), seed-change invalidation, and lock-free
   `open_shared` reading in `eye_page.py`.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

lupa = pytest.importorskip("lupa")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
EYE_LUA = ROOT / "ai" / "eye" / "eye.lua"
EYE_PAGE_PY = ROOT / "ai" / "eye" / "eye_page.py"
LOGIK_LUA = ROOT / "bridge" / "villagestudio" / "logik.lua"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hands = _load_module("safety_tested_hands", ROOT / "ai" / "hands" / "hands.py")
install = _load_module("safety_tested_install", ROOT / "ai" / "hands" / "install.py")

# Memory addresses matching eye.lua & logik.lua
TICK = 0x0117CADC
VIEW = 0x01FE7D1C
SEED = 0x01A279C4
MAP_NAME = 0x01A22F9C
GAME_OVER = 0x0117D500
PLAYER_POSITIONS = 0x01A275D0
TEAMS = 0x0117D548
SLOT_SELF = 0x01A275DC
PAUSE = 0x01FEA054
UNITS_STATE = 0x01387F38
UNITS = 0x0138854C
UNIT_SIZE = 0x490
BUILDINGS_BASE = 0x00F98520
BUILDINGS = 0x00F98534
BUILDING_COUNT = 0x00F98528
BUILDING_SIZE = 0x32C
SELECTION_BITS = UNITS_STATE + 116
PATH_AREAS = 0x01DF70D8
ROW_TABLE = 0x023372F8
LOGIC_LAYER = 0x01BF8368
HEIGHT_LAYER = 0x01D32C38
DEFAULT_HEIGHT_LAYER = 0x01D46648
WALL_OWNER_LAYER = 0x01D5A058
PARAM_BASE = 0x0191D768 + 0x7A850
MATCH = 14


def make_strict_env(lua, extra_globals: dict[str, Any]):
    """Build a strict UCP3-like module _ENV table: reads fall back to _G, any global write errors."""
    builder = lua.eval(
        """
        function(extra)
          local env = {}
          for k, v in pairs(extra) do env[k] = v end
          return setmetatable(env, {
            __index = _G,
            __newindex = function(_, k, _)
              error("global assignment not permitted in module: " .. tostring(k), 2)
            end,
          })
        end
        """
    )
    tbl = lua.eval("{}")
    for k, v in extra_globals.items():
        tbl[k] = v
    return builder(tbl)


def populate_row_table(mem: dict[int, int]) -> None:
    """Populate Stronghold Crusader's 400-row diamond tile lookup table at 0x023372F8."""
    start = 0
    for y in range(400):
        first = (199 - y) if y < 200 else (y - 200)
        width = 400 - 2 * first
        mem[ROW_TABLE + y * 12] = first
        mem[ROW_TABLE + y * 12 + 4] = start
        mem[ROW_TABLE + y * 12 + 8] = start - first
        start += width
    assert start == 80400


def tile_index(mem: dict[int, int], x: int, y: int) -> int:
    return mem[ROW_TABLE + y * 12 + 8] + x


def _to_lua(lua, value: Any):
    if isinstance(value, dict):
        tbl = lua.eval("{}")
        for k, v in value.items():
            tbl[k] = _to_lua(lua, v)
        return tbl
    if isinstance(value, (list, tuple)):
        tbl = lua.eval("{}")
        for idx, item in enumerate(value, start=1):
            tbl[idx] = _to_lua(lua, item)
        return tbl
    return value


def load_logik_strict(tmp_path: Path, monkeypatch, mem: dict[int, int], expose_fn=None):
    """Load real bridge/villagestudio/logik.lua under a strict no-global-assignment _ENV."""
    assert LOGIK_LUA.is_file(), f"tracked bridge file missing: {LOGIK_LUA}"
    folder = tmp_path / "ucp" / "villagestudio"
    (folder / "abzug").mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    counts: dict[str, Any] = {"reads": 0, "writes": 0, "expose": 0, "logs": []}

    def read_any(addr):
        counts["reads"] += 1
        return mem.get(addr, 0)

    def write_any(addr, val):
        counts["writes"] += 1
        mem[addr] = val

    def expose(addr, argc, cc):
        counts["expose"] += 1
        if expose_fn is not None:
            return expose_fn(addr, argc, cc)
        return lambda *a: 0

    core = lua.eval("{}")
    core.readInteger = read_any
    core.readSmallInteger = read_any
    core.readByte = read_any
    core.writeInteger = write_any
    core.writeSmallInteger = write_any
    core.writeByte = write_any
    core.exposeCode = expose

    env = make_strict_env(
        lua,
        {
            "core": core,
            "INFO": 1,
            "WARNING": 2,
            "log": lambda lvl, msg: counts["logs"].append((lvl, msg)),
        },
    )
    src = LOGIK_LUA.read_text(encoding="utf-8")
    loader = lua.eval(
        "function(src, env) local chunk = assert(load(src, 'logik.lua', 't', env)); return chunk({}) end"
    )
    mod = loader(src, env)
    return lua, mod, counts, folder


class _BridgeHarness:
    """Drives real `bridge/villagestudio/logik.lua` under strict `_ENV` for `hands.Hands`."""

    def __init__(self, tmp_path: Path, monkeypatch, mem: dict[int, int]) -> None:
        self.mem = mem
        self.queued_engine_cmds: list[tuple[int, list[int]]] = []
        self.auto_tick_on_poll = True

        def expose(addr, argc, cc):
            if addr == 0x00489100:

                def queue_cmd(this, nr):
                    params = [mem.get(PARAM_BASE + i * 4, 0) for i in range(5)]
                    self.queued_engine_cmds.append((nr, params))
                    return 0

                return queue_cmd
            return lambda *a: 0

        self.lua, self.mod, self.counts, self.folder = load_logik_strict(
            tmp_path, monkeypatch, mem, expose_fn=expose
        )

    def send(self, commands: list[dict[str, Any]]) -> list[str]:
        self.counts["logs"].clear()
        is_status_poll = all("dispatchStatus" in c for c in commands)
        if is_status_poll and self.auto_tick_on_poll:
            self.step_tick()
            self.counts["logs"].clear()
        for cmd in commands:
            self.mod.handleCommand(_to_lua(self.lua, cmd))
        return [f"[villagestudio]: {msg}" for _, msg in self.counts["logs"]]

    def step_tick(self, *, advance_tick: int = 1) -> list[str]:
        self.mem[TICK] = self.mem.get(TICK, 0) + advance_tick
        before = len(self.counts["logs"])
        self.mod.everyTick()
        return [f"[villagestudio]: {msg}" for _, msg in self.counts["logs"][before:]]

    def complete_tribe(self, unit_ids: list[int], tribe_id: int) -> None:
        for nr in unit_ids:
            self.mem[UNITS + nr * UNIT_SIZE + 728] = tribe_id


def _put_unit(
    mem: dict[int, int],
    unit_id: int,
    *,
    owner: int,
    kind: int,
    uid: int,
    x: int = 190,
    y: int = 290,
    state: int = 2,
    dying: int = 0,
) -> None:
    u = UNITS + unit_id * UNIT_SIZE
    mem[u + 0x8C] = state
    mem[u + 0x8E] = kind
    mem[u + 0x96] = owner
    mem[u + 0x98] = uid
    mem[u + 672] = dying
    mem[u + 0xB6] = x * 8
    mem[u + 0xB8] = y * 8


def _put_building(
    mem: dict[int, int],
    building_id: int,
    *,
    owner: int,
    kind: int,
    uid: int,
    state: int = 1,
) -> None:
    b = BUILDINGS_BASE + building_id * BUILDING_SIZE
    mem[b + 0xE4] = state
    mem[b + 0xE6] = kind
    mem[b + 0xEA] = owner
    mem[b + 0xEC] = uid


def _put_wall_tile(
    mem: dict[int, int],
    x: int,
    y: int,
    *,
    logic: int,
    owner_byte: int,
    height: int = 98,
    default_height: int = 8,
) -> int:
    k = tile_index(mem, x, y)
    mem[LOGIC_LAYER + k * 4] = logic
    mem[WALL_OWNER_LAYER + k] = owner_byte
    mem[HEIGHT_LAYER + k] = height
    mem[DEFAULT_HEIGHT_LAYER + k] = default_height
    return k


def _set_area(mem: dict[int, int], x: int, y: int, area: int) -> None:
    k = tile_index(mem, x, y)
    mem[PATH_AREAS + k * 2] = area


# ---------------------------------------------------------------------------
# 1. Strict UCP3 _ENV Loading, Hygiene & Bridge Capability Parity
# ---------------------------------------------------------------------------


def test_eye_and_bridge_load_under_strict_env_without_user_paths_and_support_all_commands(
    tmp_path, monkeypatch
):
    for path in (EYE_LUA, LOGIK_LUA):
        assert path.is_file(), f"missing tracked Lua file: {path}"
        text = path.read_text(encoding="utf-8")
        assert "C:\\Users\\" not in text and "C:/Users/" not in text, f"user path leaked in {path}"

    bridge_text = LOGIK_LUA.read_text(encoding="utf-8")
    assert hands.unknown_commands(bridge_text) == []
    assert hands.fills_moats(bridge_text) is True
    assert hands.works_engines(bridge_text) is True
    assert hands.loads_eye(bridge_text) is True
    assert install.with_orders(bridge_text) == bridge_text

    # eye.lua under strict _ENV
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    mem = {VIEW: MATCH, TICK: 1}
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )
    mod.tick()
    assert (folder / "eye.json").exists()

    # logik.lua under strict _ENV
    _, logik_mod, _, _ = load_logik_strict(tmp_path, monkeypatch, {TICK: 10, PAUSE: 0})
    logik_mod.everyTick()


# ---------------------------------------------------------------------------
# 2. Wall Targeting Flag Parity, Exact Intent, Large Indices & Siege Type
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("artillery_kind", [39, 40, 41])
def test_wall_ranged_artillery_hits_isolated_damaged_wall_at_large_index_70400(
    tmp_path, monkeypatch, artillery_kind
):
    """Catapult (39), Trebuchet (40), and Ballista (41) can attack an isolated valid enemy wall
    (0x100, even when damaged with WO_DAMAGED_WALL_GFXUnk 0x08) at large tile index 70,400
    (> 65,535) with ZERO walkable adjacent tiles, preserving 70,400 verbatim end-to-end."""
    mem: dict[int, int] = {
        TICK: 500,
        PAUSE: 0,
        SLOT_SELF: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
    }
    populate_row_table(mem)

    # Coordinate (200, 300) maps to exact terrain index 70,400 (> 65,535).
    k70400 = _put_wall_tile(
        mem,
        200,
        300,
        logic=0x100 | 0x200,  # real wall + crenellation
        owner_byte=(2 - 1) | 0x08,  # seat 2 damaged wall (WallOwnerLayer & 7 == 1)
    )
    assert k70400 == 70400

    _put_unit(mem, 10, owner=1, kind=artillery_kind, uid=5010, x=190, y=290)
    _put_unit(mem, 11, owner=1, kind=artillery_kind, uid=5011, x=192, y=290)

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)

    # 1. Attack isolated wall by (x, y) coordinates
    res_xy = h.attack_wall([10], (200, 300), owner=2, exact=True)
    assert res_xy.ok is True and bool(res_xy) is True
    assert res_xy.status == "dispatched" and res_xy.reason == "ok"
    assert res_xy.art == 23 and res_xy.target == 70400 and res_xy.tile == 70400
    assert res_xy.spot == (200, 300) and res_xy.adjusted is False
    assert res_xy.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_xy.tribe, 0, 0, 0, 0]),
        (36, [res_xy.tribe, 23, 70400, 0, 0]),
    ]
    bridge.complete_tribe([10], res_xy.tribe)

    # 2. Attack isolated wall by direct 32-bit tile_index=70400
    bridge.queued_engine_cmds.clear()
    res_idx = h.attack_wall([11], None, owner=2, exact=True, tile_index=70400)
    assert res_idx.ok is True and bool(res_idx) is True
    assert res_idx.status == "dispatched" and res_idx.reason == "ok"
    assert res_idx.target == 70400 and res_idx.tile == 70400
    assert res_idx.spot == (200, 300) and res_idx.adjusted is False
    assert res_idx.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_idx.tribe, 0, 0, 0, 0]),
        (36, [res_idx.tribe, 23, 70400, 0, 0]),
    ]


@pytest.mark.parametrize("bad_mask", [0x200, 0x800, 0x10000, 0x400000, 0x200 | 0x800])
@pytest.mark.parametrize("unit_kind", [39, 40, 41, 59])
def test_wall_rejects_isolated_crenellation_and_non_0x100_masks(
    tmp_path, monkeypatch, bad_mask, unit_kind
):
    """OpenSHC requires `LogicLayer & 0x100` (`L_WALL_OR_GATEHOUSE`). Isolated `0x200`
    crenellation or decor-only flags MUST be rejected with `unsupported_wall_mask` and ZERO
    emitted engine commands."""
    mem: dict[int, int] = {
        TICK: 550,
        PAUSE: 0,
        SLOT_SELF: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
    }
    populate_row_table(mem)
    _put_unit(mem, 10, owner=1, kind=unit_kind, uid=6010, x=199, y=299)
    _set_area(mem, 199, 299, 7)
    _set_area(mem, 200, 299, 7)
    k = _put_wall_tile(mem, 200, 300, logic=bad_mask, owner_byte=1, height=98, default_height=8)
    assert k == 70400

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)
    res = h.attack_wall([10], (200, 300), owner=2, exact=True)

    assert bridge.queued_engine_cmds == []
    assert res.ok is False and bool(res) is False
    assert res.status == "rejected"
    assert res.reason == "unsupported_wall_mask"
    assert res.commands == 0
    assert res.tile == 70400


def test_battering_ram_requires_walkable_adjacent_tile_while_artillery_does_not(
    tmp_path, monkeypatch
):
    """Battering Ram (59) still requires walkable adjacent area access: an isolated wall is
    rejected with `unreachable_wall` and ZERO engine commands, whereas a reachable adjacent tile
    dispatches."""
    mem: dict[int, int] = {
        TICK: 600,
        PAUSE: 0,
        SLOT_SELF: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
    }
    populate_row_table(mem)
    _put_unit(mem, 12, owner=1, kind=59, uid=7012, x=195, y=295)
    _set_area(mem, 195, 295, 5)
    k = _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=1)
    assert k == 70400

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)

    res_iso = h.attack_wall([12], (200, 300), owner=2, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_iso.ok is False and bool(res_iso) is False
    assert res_iso.status == "rejected" and res_iso.reason == "unreachable_wall"
    assert res_iso.commands == 0

    _set_area(mem, 200, 299, 5)
    res_ok = h.attack_wall([12], (200, 300), owner=2, exact=True)
    assert res_ok.ok is True and bool(res_ok) is True
    assert res_ok.status == "dispatched" and res_ok.reason == "ok"
    assert res_ok.tile == 70400 and res_ok.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_ok.tribe, 0, 0, 0, 0]),
        (36, [res_ok.tribe, 23, 70400, 0, 0]),
    ]


def test_exact_wall_never_silently_redirects_5_tiles_away_and_checks_owner(tmp_path, monkeypatch):
    """Exact wall intent MUST reject missing/wrong-owner wall with zero engine commands instead
    of silently redirecting to another valid enemy wall 5 tiles away; opt-in search reports
    `adjusted=True` and the actual resolved tile index."""
    mem: dict[int, int] = {
        TICK: 650,
        PAUSE: 0,
        SLOT_SELF: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
        TEAMS + 3 * 4: 2,
        TEAMS + 4 * 4: 1,  # ally of seat 1
    }
    populate_row_table(mem)
    _put_unit(mem, 10, owner=1, kind=39, uid=8010, x=190, y=290)

    k_far = _put_wall_tile(mem, 205, 300, logic=0x100, owner_byte=1)
    assert k_far == 70405

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)

    # 1. Requested exact tile (200, 300) is empty -> missing_wall (no silent 5-tile redirect)
    res_miss = h.attack_wall([10], (200, 300), owner=2, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_miss.ok is False and res_miss.status == "rejected"
    assert res_miss.reason == "missing_wall" and res_miss.commands == 0

    # 2. Legacy 3-element Lua array `{200, 300, 2}` (no radius) also does NOT redirect 5 tiles away
    bridge.counts["logs"].clear()
    bridge.mod.handleCommand(
        _to_lua(
            bridge.lua,
            {"player": 1, "angriff": {"einheiten": [10], "mauer": [200, 300, 2], "ref": "leg-1"}},
        )
    )
    bridge.step_tick()
    assert bridge.queued_engine_cmds == []
    leg_out = h.dispatch_status("leg-1")
    assert leg_out is not None and leg_out.ok is False and leg_out.reason == "missing_wall"

    # 3. Wrong owner (seat 3 when owner=2)
    _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=2)
    res_wrong = h.attack_wall([10], (200, 300), owner=2, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_wrong.ok is False and res_wrong.reason == "wrong_owner_wall"
    assert res_wrong.commands == 0

    # 4. Allied wall (seat 4 on team 1) rejected even when owner=None
    _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=3)
    res_ally = h.attack_wall([10], (200, 300), owner=None, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_ally.ok is False and res_ally.reason == "wrong_owner_wall"

    # 5. Explicit opt-in search (`exact=False, radius=6`) resolves (205, 300) with adjusted=True
    res_adj = h.attack_wall([10], (200, 300), owner=2, exact=False, radius=6)
    assert res_adj.ok is True and res_adj.status == "dispatched" and res_adj.reason == "ok"
    assert res_adj.adjusted is True and res_adj.tile == 70405 and res_adj.spot == (205, 300)
    assert bridge.queued_engine_cmds == [
        (16, [res_adj.tribe, 0, 0, 0, 0]),
        (36, [res_adj.tribe, 23, 70405, 0, 0]),
    ]


# ---------------------------------------------------------------------------
# 3. Dispatch-Time Target UID & Kind Verification (15, 16, 17, 9) & Correlation
# ---------------------------------------------------------------------------


def test_man_siege_art16_and_bemannen_reject_uid_and_kind_substitution(tmp_path, monkeypatch):
    """Replacing Shield (kind=60, uid=901) with Archer (kind=22, uid=902), a new Shield
    (kind=60, uid=902), or a dead slot MUST emit ZERO engine commands and report explicit
    rejection while preserving human selection bits."""
    mem: dict[int, int] = {
        TICK: 700,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
        UNITS_STATE + 0x20: 1,
        SELECTION_BITS: 0x00000008,
    }
    _put_unit(mem, 10, owner=2, kind=30, uid=3010)
    _put_unit(mem, 11, owner=2, kind=30, uid=3011)
    _put_unit(mem, 80, owner=2, kind=60, uid=901)  # Shield

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 2)

    # 1. Explicit UID/kind check catches Shield (901) -> Archer (902) between enqueue & dispatch
    bridge.auto_tick_on_poll = False
    pending = h.man_siege([10, 11], 80, target_uid=901, target_kind=60, correlate=False)
    assert pending.ok is False and pending.status == "queued"

    _put_unit(mem, 80, owner=2, kind=22, uid=902)
    bridge.step_tick()
    res_sub = h.await_dispatch(pending.ref)
    assert bridge.queued_engine_cmds == []
    assert res_sub.ok is False and bool(res_sub) is False
    assert res_sub.status == "rejected" and res_sub.reason == "target_replaced"
    assert res_sub.commands == 0
    assert mem[SELECTION_BITS] == 0x00000008

    # 2. Implicit enqueue-time snapshot (no target_uid/target_kind passed) ALSO catches 901 -> 902
    _put_unit(mem, 80, owner=2, kind=60, uid=901)
    pending_imp = h.man_siege([10, 11], 80, correlate=False)
    _put_unit(mem, 80, owner=2, kind=22, uid=902)
    bridge.step_tick()
    res_imp = h.await_dispatch(pending_imp.ref)
    assert bridge.queued_engine_cmds == []
    assert res_imp.ok is False and res_imp.reason == "target_replaced" and res_imp.commands == 0

    # 3. `bemannen` alias (from Hands.order(..., "man", ...)) gets the exact same UID safety check
    _put_unit(mem, 80, owner=2, kind=60, uid=901)
    bridge.mod.handleCommand(
        _to_lua(
            bridge.lua,
            {"player": 2, "angriff": {"einheiten": [10, 11], "bemannen": 80, "ref": "bem-1"}},
        )
    )
    _put_unit(mem, 80, owner=2, kind=22, uid=902)
    bridge.step_tick()
    assert bridge.queued_engine_cmds == []
    bem_out = h.dispatch_status("bem-1")
    assert bem_out is not None and bem_out.ok is False and bem_out.reason == "target_replaced"

    # 4. Same kind (Shield 60) but new UID 902 when expecting 901 -> uid_mismatch
    bridge.auto_tick_on_poll = True
    _put_unit(mem, 80, owner=2, kind=60, uid=902)
    res_uid = h.man_siege([10, 11], 80, target_uid=901, target_kind=60)
    assert bridge.queued_engine_cmds == []
    assert res_uid.ok is False and res_uid.reason == "uid_mismatch" and res_uid.commands == 0

    # 5. Inactive / dying target -> target_gone
    _put_unit(mem, 80, owner=2, kind=60, uid=901, state=0)
    res_gone = h.man_siege([10, 11], 80, target_uid=901, target_kind=60)
    assert bridge.queued_engine_cmds == []
    assert res_gone.ok is False and res_gone.reason == "target_gone" and res_gone.commands == 0

    # 6. Exact live match -> dispatched
    _put_unit(mem, 80, owner=2, kind=60, uid=901, state=2, dying=0)
    res_ok = h.man_siege([10, 11], 80, target_uid=901, target_kind=60)
    assert res_ok.ok is True and bool(res_ok) is True
    assert res_ok.status == "dispatched" and res_ok.reason == "ok"
    assert res_ok.art == 16 and res_ok.target == 80 and res_ok.uid == 901 and res_ok.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_ok.tribe, 0, 0, 0, 0]),
        (36, [res_ok.tribe, 16, 80, 901, 0]),
    ]


def test_construct_siege_art15_and_attack_building_art9_reject_reused_slots(tmp_path, monkeypatch):
    """For construct (15, `zelt`) and building-attack (9, `gebaeude`), reused building slots
    (UID 901 -> 902 or changed building type) and demolished slots emit ZERO engine commands."""
    mem: dict[int, int] = {
        TICK: 800,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
    }
    _put_unit(mem, 10, owner=2, kind=30, uid=4010)
    _put_unit(mem, 15, owner=2, kind=39, uid=4015)
    _put_building(mem, 50, owner=2, kind=50, uid=901, state=1)  # own siege tent
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)  # enemy gatehouse

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 2)

    # A. Construct siege tent (art=15)
    bridge.auto_tick_on_poll = False
    p_tent = h.construct_siege([10], 50, target_uid=901, target_kind=50, correlate=False)
    _put_building(mem, 50, owner=2, kind=20, uid=902, state=2)
    bridge.step_tick()
    r_tent_rep = h.await_dispatch(p_tent.ref)
    assert bridge.queued_engine_cmds == []
    assert r_tent_rep.ok is False and r_tent_rep.reason == "target_replaced"
    assert r_tent_rep.commands == 0

    bridge.auto_tick_on_poll = True
    _put_building(mem, 50, owner=2, kind=50, uid=902, state=1)
    r_tent_uid = h.construct_siege([10], 50, target_uid=901, target_kind=50)
    assert bridge.queued_engine_cmds == []
    assert r_tent_uid.ok is False and r_tent_uid.reason == "uid_mismatch"

    _put_building(mem, 50, owner=2, kind=50, uid=901, state=1)
    r_tent_ok = h.construct_siege([10], 50, target_uid=901, target_kind=50)
    assert r_tent_ok.ok is True and r_tent_ok.art == 15 and r_tent_ok.uid == 901
    assert bridge.queued_engine_cmds == [
        (16, [r_tent_ok.tribe, 0, 0, 0, 0]),
        (36, [r_tent_ok.tribe, 15, 50, 901, 0]),
    ]
    bridge.complete_tribe([10], r_tent_ok.tribe)

    # Legacy 2-argument backward compatibility returns bool and dispatches cleanly on next tick
    bridge.queued_engine_cmds.clear()
    legacy_ok = h.construct_siege([10], 50)
    assert legacy_ok is True
    bridge.step_tick()
    assert len(bridge.queued_engine_cmds) == 2
    assert bridge.queued_engine_cmds[1][0] == 36
    assert bridge.queued_engine_cmds[1][1][1:4] == [15, 50, 901]
    bridge.complete_tribe([10], bridge.queued_engine_cmds[0][1][0])

    # B. Attack building (art=9)
    bridge.queued_engine_cmds.clear()
    _put_building(mem, 55, owner=3, kind=3, uid=902, state=2)
    r_bld_rep = h.attack_building([15], 55, target_uid=901, target_kind=45)
    assert bridge.queued_engine_cmds == []
    assert r_bld_rep.ok is False and r_bld_rep.reason == "target_replaced"
    assert r_bld_rep.commands == 0

    _put_building(mem, 55, owner=3, kind=45, uid=901, state=3)
    r_bld_gone = h.attack_building([15], 55, target_uid=901, target_kind=45)
    assert bridge.queued_engine_cmds == []
    assert r_bld_gone.ok is False and r_bld_gone.reason == "target_gone"

    # Lua aliases `ziel_kennung` and `kennung` enforce exact UID too
    _put_building(mem, 55, owner=3, kind=45, uid=902, state=2)
    for alias in ("ziel_kennung", "kennung"):
        bridge.queued_engine_cmds.clear()
        bridge.mod.handleCommand(
            _to_lua(
                bridge.lua,
                {
                    "player": 2,
                    "angriff": {"einheiten": [15], "gebaeude": 55, alias: 901, "ref": f"a-{alias}"},
                },
            )
        )
        bridge.step_tick()
        assert bridge.queued_engine_cmds == []
        out = h.dispatch_status(f"a-{alias}")
        assert out is not None and out.ok is False and out.reason == "uid_mismatch"

    # Matching enemy gatehouse dispatches [16, 36, 70] for Catapult (commands=3)
    bridge.queued_engine_cmds.clear()
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)
    r_bld_ok = h.attack_building([15], 55, target_uid=901, target_kind=45)
    assert r_bld_ok.ok is True and r_bld_ok.art == 9 and r_bld_ok.uid == 901
    assert r_bld_ok.commands == 3
    assert [nr for nr, _ in bridge.queued_engine_cmds] == [16, 36, 70]
    assert bridge.queued_engine_cmds[1][1][:4] == [r_bld_ok.tribe, 9, 55, 901]


def test_delayed_correlation_multi_poll_supersede_and_seat_isolation(tmp_path, monkeypatch):
    """Verify multi-tick polling, superseded order correlation, cross-seat isolation on
    `dispatchStatus`, and strict `ok=False` enforcement when `commands == 0`."""
    mem: dict[int, int] = {
        TICK: 900,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
    }
    populate_row_table(mem)
    _put_unit(mem, 10, owner=2, kind=39, uid=9010)
    _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=2)  # seat 3 wall

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    bridge.auto_tick_on_poll = False
    h2 = hands.Hands(bridge.send, 2)
    h3 = hands.Hands(bridge.send, 3)

    # Order 1 superseded by Order 2 for same unit -> Order 1 reports superseded/replaced
    first = h2.attack_wall([10], (200, 300), owner=3, correlate=False)
    second = h2.attack_wall([10], (200, 300), owner=3, correlate=False)
    sup = h2.await_dispatch(first.ref)
    assert sup.ok is False and sup.status == "superseded" and sup.reason == "replaced"
    assert sup.commands == 0

    # Multi-poll delayed dispatch: polls 1-2 stay queued, poll 3 steps tick and dispatches
    poll_count = [0]

    def delayed_send(cmds):
        if all("dispatchStatus" in c for c in cmds):
            poll_count[0] += 1
            if poll_count[0] >= 3:
                bridge.step_tick()
        return bridge.send(cmds)

    h2_poll = hands.Hands(delayed_send, 2)
    dispatched = h2_poll.await_dispatch(second.ref, max_polls=6)
    assert poll_count[0] == 3
    assert dispatched.ok is True and dispatched.status == "dispatched" and dispatched.tile == 70400

    # Cross-seat isolation: seat 3 cannot read seat 2's dispatch status
    snooped = h3.dispatch_status(second.ref)
    assert snooped is not None and snooped.ok is False and snooped.status == "unknown"

    # Parser never marks ok=True when commands=0
    bogus = hands.parse_dispatch_results(
        ["[villagestudio]: DISPATCH_RESULT ref=x status=dispatched reason=ok commands=0 tick=905"]
    )
    assert len(bogus) == 1 and bogus[0].ok is False and bool(bogus[0]) is False


def test_engine_orders_mauerfeld_boden_and_verlassen_preserve_32bit_tiles_and_uid(
    tmp_path, monkeypatch
):
    """Existing engine orders (`mauerfeld`, `boden`, `verlassen`) dispatch cleanly through
    `bridge/villagestudio/logik.lua`, preserving 32-bit terrain indices (> 65,535)."""
    mem: dict[int, int] = {
        TICK: 950,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
    }
    populate_row_table(mem)
    _put_unit(mem, 15, owner=2, kind=40, uid=4015)  # trebuchet

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 2)

    bridge.mod.handleCommand(
        _to_lua(
            bridge.lua,
            {"player": 2, "angriff": {"einheiten": [15], "mauerfeld": [200, 300], "ref": "mf-1"}},
        )
    )
    bridge.step_tick()
    out_mf = h.dispatch_status("mf-1")
    assert out_mf is not None and out_mf.ok is True and out_mf.art == 23 and out_mf.tile == 70400
    assert bridge.queued_engine_cmds[-1] == (36, [out_mf.tribe, 23, 70400, 0, 0])
    bridge.complete_tribe([15], out_mf.tribe)

    bridge.queued_engine_cmds.clear()
    bridge.mod.handleCommand(
        _to_lua(
            bridge.lua,
            {"player": 2, "angriff": {"einheiten": [15], "boden": [180, 210], "ref": "bd-1"}},
        )
    )
    bridge.step_tick()
    out_bd = h.dispatch_status("bd-1")
    assert out_bd is not None and out_bd.ok is True and out_bd.art == 5
    assert bridge.queued_engine_cmds[-1] == (36, [out_bd.tribe, 5, 180, 210, 0])
    bridge.complete_tribe([15], out_bd.tribe)

    bridge.queued_engine_cmds.clear()
    bridge.mod.handleCommand(
        _to_lua(
            bridge.lua,
            {"player": 2, "angriff": {"einheiten": [15], "verlassen": 15, "ref": "vl-1"}},
        )
    )
    bridge.step_tick()
    out_vl = h.dispatch_status("vl-1")
    assert out_vl is not None and out_vl.ok is True and out_vl.art == 17 and out_vl.uid == 4015


# ---------------------------------------------------------------------------
# 4. Eye Atomic Swap Rollback, os.rename=nil Recovery, Spawn Corners & Bounds
# ---------------------------------------------------------------------------


def test_eye_corrupted_write_triggers_atomic_rollback_and_retries_terminal_game_over(
    tmp_path, monkeypatch
):
    """When a write partially corrupts `eye.json` (e.g. ENOSPC mid-write during a terminal
    `game_over=1` flip), `eye.lua` detects the invalid JSON on disk, restores the last valid
    snapshot via atomic `.tmp`/`.prev` swap, resets dedup, and retries terminal `game_over=1`
    on the very next tick even while tick and view stay frozen."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {VIEW: MATCH, TICK: 500, GAME_OVER: 0, SEED: 1234}
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        """
        local real_open = io.open
        _corrupt_next_write = false
        _custom_io = {
          open = function(path, mode)
            local f, err, code = real_open(path, mode)
            if not f or type(path) ~= "string" or path:sub(-8) ~= "eye.json" then
              return f, err, code
            end
            if mode ~= "w+b" and mode ~= "r+b" then return f, err, code end
            local own = {}
            function own:setvbuf(...) return f:setvbuf(...) end
            function own:seek(...) return f:seek(...) end
            function own:flush() return f:flush() end
            function own:close() return f:close() end
            function own:write(...)
              if _corrupt_next_write then
                _corrupt_next_write = false
                f:write("{BROKEN")
                f:flush()
                return nil, "ENOSPC"
              end
              return f:write(...)
            end
            return own
          end,
        }
        """
    )
    env = make_strict_env(lua, {"core": core, "io": lua.globals()._custom_io})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    out_path = folder / "eye.json"
    mod.tick()
    snap0 = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap0["game_over"] == 0 and snap0["tick"] == 500

    # Flip game_over=1 at unchanged tick/view and corrupt the in-place write mid-flight
    mem[GAME_OVER] = 1
    lua.globals()._corrupt_next_write = True
    mod.tick()
    # Atomic rollback immediately restored the last valid snapshot and left no .tmp/.prev behind
    snap_rolled_back = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap_rolled_back["game_over"] == 0 and snap_rolled_back["tick"] == 500
    assert snap_rolled_back["write"] == snap_rolled_back["written"] == 1
    assert not (folder / "eye.json.tmp").exists()
    assert not (folder / "eye.json.prev").exists()

    # Next tick with unchanged tick/view/game_over MUST retry and persist terminal game_over=1
    mod.tick()
    snap1 = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap1["game_over"] == 1 and snap1["tick"] == 500
    assert snap1["write"] == snap1["written"] == 2
    assert not (folder / "eye.json.prev").exists()


def test_eye_atomic_rollback_preserves_prev_when_tmp_rename_fails_and_recovers_on_retry(
    tmp_path, monkeypatch
):
    """If a corrupted write triggers atomic rollback AND renaming `.tmp -> eye.json` also fails,
    `eye.lua` keeps `outDirty = true`, cleans up `.tmp`, and recovers cleanly on the next tick."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {VIEW: MATCH, TICK: 520, GAME_OVER: 0, SEED: 4321}
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        """
        local real_open = io.open
        local real_rename = os.rename
        _corrupt_writes_left = 0
        _fail_tmp_rename = 0
        _custom_io = {
          open = function(path, mode)
            local f, err, code = real_open(path, mode)
            if not f or type(path) ~= "string" or path:sub(-8) ~= "eye.json" then
              return f, err, code
            end
            if mode ~= "w+b" and mode ~= "r+b" then return f, err, code end
            local own = {}
            function own:setvbuf(...) return f:setvbuf(...) end
            function own:seek(...) return f:seek(...) end
            function own:flush() return f:flush() end
            function own:close() return f:close() end
            function own:write(...)
              if _corrupt_writes_left > 0 then
                _corrupt_writes_left = _corrupt_writes_left - 1
                f:write("{BROKEN")
                f:flush()
                return nil, "ENOSPC"
              end
              return f:write(...)
            end
            return own
          end,
        }
        _custom_os = {
          clock = os.clock,
          remove = os.remove,
          rename = function(a, b)
            if _fail_tmp_rename > 0 and type(a) == "string" and a:sub(-4) == ".tmp" then
              _fail_tmp_rename = _fail_tmp_rename - 1
              return nil, "locked"
            end
            return real_rename(a, b)
          end,
        }
        """
    )
    env = make_strict_env(
        lua, {"core": core, "io": lua.globals()._custom_io, "os": lua.globals()._custom_os}
    )
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    out_path = folder / "eye.json"
    mod.tick()
    assert json.loads(out_path.read_text(encoding="utf-8"))["game_over"] == 0

    # Corrupt write #1 + fail rollback tmp->OUT rename -> .tmp cleaned up, outDirty stays true
    mem[GAME_OVER] = 1
    lua.globals()._corrupt_writes_left = 2
    lua.globals()._fail_tmp_rename = 1
    mod.tick()
    assert not (folder / "eye.json.tmp").exists()

    # Corrupt write #2, rollback tmp->OUT now SUCCEEDS -> restores valid game_over=0 from lastGoodBytes!
    mod.tick()
    snap_restored = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap_restored["game_over"] == 0 and snap_restored["tick"] == 520

    # Next tick succeeds cleanly with terminal game_over=1!
    mod.tick()
    snap_final = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap_final["game_over"] == 1 and snap_final["tick"] == 520
    assert not (folder / "eye.json.tmp").exists()
    assert not (folder / "eye.json.prev").exists()


@pytest.mark.parametrize("prev_fail_mode", ["open", "write"])
def test_eye_first_write_recovery_when_rename_nil_prev_fails_and_3_out_writes_fail(
    tmp_path, monkeypatch, prev_fail_mode
):
    """When `os.rename == nil` on a fresh module with valid pre-existing `eye.json`, `.prev`
    backup failing, and 3 consecutive `OUT` writes failing, `lastGoodBytes` restores the full
    pre-existing valid snapshot on Call 2 rollback, and Call 3 writes the fresh snapshot."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    out_path = folder / "eye.json"
    prior_valid = '{"tick":42,"view":14,"marker":"preexisting_valid"}'
    out_path.write_text(prior_valid, encoding="utf-8")

    mem: dict[int, int] = {VIEW: MATCH, TICK: 100}
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.readString = lambda a: ""
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        f"""
        local real_open = io.open
        _out_write_failures_left = 3
        _prev_fail_mode = "{prev_fail_mode}"
        _out_write_attempts = 0
        _prev_write_attempts = 0

        _custom_io = {{
          open = function(path, mode)
            if type(path) == "string" and path:find("eye.json.prev", 1, true) and mode == "wb" then
              _prev_write_attempts = _prev_write_attempts + 1
              if _prev_fail_mode == "open" then
                return nil, "Permission denied", 13
              end
              local pf, perr, pcode = real_open(path, mode)
              if not pf then return pf, perr, pcode end
              return {{
                write = function(_, s)
                  pf:write("{{")
                  return nil, "ENOSPC"
                end,
                flush = function() return nil, "ENOSPC" end,
                close = function() pf:close(); return true end,
              }}
            end
            if type(path) == "string" and path:sub(-8) == "eye.json" and mode == "wb" then
              local f, err, code = real_open(path, mode)
              if not f then return f, err, code end
              return {{
                write = function(_, s)
                  _out_write_attempts = _out_write_attempts + 1
                  if _out_write_failures_left > 0 then
                    _out_write_failures_left = _out_write_failures_left - 1
                    f:write("{{")
                    f:flush()
                    return nil, "ENOSPC"
                  end
                  return f:write(s)
                end,
                flush = function() return f:flush() end,
                close = function() return f:close() end,
              }}
            end
            return real_open(path, mode)
          end
        }}

        _custom_os = {{ clock = os.clock, remove = os.remove, rename = nil }}
        """
    )
    env = make_strict_env(
        lua,
        {"core": core, "io": lua.globals()._custom_io, "os": lua.globals()._custom_os},
    )
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    # Call 1: caches prior_valid -> .prev fails -> OUT write #1 fails, rollback #2 fails
    mod.tick()
    assert lua.globals()._prev_write_attempts == 1
    assert lua.globals()._out_write_attempts == 2
    assert lua.globals()._out_write_failures_left == 1
    assert out_path.read_text(encoding="utf-8") == "{"

    # Call 2: primary write #3 fails, rollback #4 restores full prior_valid from lastGoodBytes
    mod.tick()
    assert lua.globals()._out_write_attempts == 4
    assert lua.globals()._out_write_failures_left == 0
    assert out_path.read_text(encoding="utf-8") == prior_valid

    # Call 3: primary write #5 succeeds with fresh snapshot
    mod.tick()
    snap = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap["tick"] == 100 and snap["view"] == MATCH
    assert snap["write"] == snap["written"] == 1
    assert not (folder / "eye.json.prev").exists()


def test_eye_recovers_from_existing_prev_when_out_pretruncated_and_rename_nil(
    tmp_path, monkeypatch
):
    """When a fresh process starts with `os.rename = nil`, `eye.json` already truncated (`{`),
    and a valid `eye.json.prev` on disk, `eye.lua` caches `lastGoodBytes` from `.prev` so even
    if `.prev` disappears before Call 2, rollback still restores the full valid snapshot."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    out_path = folder / "eye.json"
    prev_path = folder / "eye.json.prev"
    prior_prev = '{"tick":77,"view":14,"marker":"from_prev"}'
    out_path.write_text("{", encoding="utf-8")
    prev_path.write_text(prior_prev, encoding="utf-8")

    mem: dict[int, int] = {VIEW: MATCH, TICK: 105}
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.readString = lambda a: ""
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        """
        local real_open = io.open
        _out_failures = 3
        _custom_io = {
          open = function(path, mode)
            if type(path) == "string" and path:sub(-8) == "eye.json" and mode == "wb" then
              local f, err, code = real_open(path, mode)
              if not f then return f, err, code end
              return {
                write = function(_, s)
                  if _out_failures > 0 then
                    _out_failures = _out_failures - 1
                    f:write("{")
                    f:flush()
                    return nil, "ENOSPC"
                  end
                  return f:write(s)
                end,
                flush = function() return f:flush() end,
                close = function() return f:close() end,
              }
            end
            return real_open(path, mode)
          end
        }
        _custom_os = { clock = os.clock, remove = os.remove, rename = nil }
        """
    )
    env = make_strict_env(
        lua,
        {"core": core, "io": lua.globals()._custom_io, "os": lua.globals()._custom_os},
    )
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    mod.tick()
    assert out_path.read_text(encoding="utf-8") == "{"
    prev_path.unlink()

    mod.tick()
    assert out_path.read_text(encoding="utf-8") == prior_prev

    mod.tick()
    snap = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap["tick"] == 105 and snap["view"] == MATCH


@pytest.mark.parametrize("use_bulk", [True, False])
def test_eye_captures_true_starting_corners_from_player_positions_array(
    tmp_path, monkeypatch, use_bulk
):
    """`eye.lua` reads `playerPositionsArray[8]` at `0x01A275D0`, normalizes `-10` to `246`,
    and emits both `startliste` and inverted 1-based `spawn_corners` (matching OpenSHC
    `GetPlayerPosition.cpp:8-15`)."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    # Corner 1 -> seat 3 (val 2), Corner 2 -> unassigned (-10 / 246), Corner 5 -> seat 1 (val 0),
    # Corner 8 -> seat 2 (val 1); all other corners unassigned (-10 / 246).
    raw_positions = [2, -10, -10, -10, 0, -10, -10, 1]
    mem: dict[int, int] = {VIEW: MATCH, TICK: 10, SEED: 42}
    for pos, val in enumerate(raw_positions):
        mem[PLAYER_POSITIONS + pos] = val

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)
    core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    if use_bulk:

        def read_bulk(addr, length):
            buf = bytearray(length)
            for k, v in mem.items():
                if addr <= k < addr + length:
                    size = 1 if PLAYER_POSITIONS <= k < PLAYER_POSITIONS + 8 else 4
                    buf[k - addr : k - addr + size] = (v % (1 << (8 * size))).to_bytes(
                        size, "little"
                    )
            return bytes(buf)

        core.readString = read_bulk

    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )
    mod.tick()

    snap = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap["startliste"] == [2, 246, 246, 246, 0, 246, 246, 1]
    assert snap["spawn_corners"] == [5, 8, 1, 0, 0, 0, 0, 0]


def test_eye_enforces_openshc_exclusive_unit_and_building_bounds_and_seed_change(
    tmp_path, monkeypatch
):
    """`eye.lua` uses exclusive upper bounds (`1..max-1`) capped at `MAX_UNIT_ID = 2499` and
    `MAX_BUILDING_ID = 1999`, and flushes immediately when `seed` changes at unchanged tick/view."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    mem: dict[int, int] = {
        VIEW: MATCH,
        TICK: 50,
        SEED: 1001,
        UNITS_STATE: 2500,  # valid IDs are 1..2499 (exclusive of 2500!)
        BUILDING_COUNT: 2000,  # valid IDs are 1..1999 (exclusive of 2000!)
    }
    for i, b in enumerate(b"MapOne\0"):
        mem[MAP_NAME + i] = b
    # Put units at slot 2499 (valid) and slot 2500 (out-of-bounds sentinel, MUST NOT be read!)
    for slot, kind in ((2499, 22), (2500, 70)):
        u = UNITS + slot * UNIT_SIZE
        mem[u + 0x8C] = 2
        mem[u + 0x8E] = kind
        mem[u + 0x96] = 1
    # Put buildings at slot 1999 (valid) and slot 2000 (out-of-bounds sentinel, MUST NOT be read!)
    for slot, kind in ((1999, 41), (2000, 6)):
        b = BUILDINGS + slot * BUILDING_SIZE
        mem[b + 208] = 1
        mem[b + 210] = kind
        mem[b + 214] = 1

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = core.readSmallInteger = core.readByte = lambda a: mem.get(a, 0)
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)
    env = make_strict_env(lua, {"core": core})
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    mod.tick()
    snap = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap["units"] == {"1:22": 1}
    assert snap["buildings"] == {"1:41": 1}

    # Change ONLY seed + map name at the exact same tick & view -> must flush immediately
    mem[SEED] = 2002
    mem[UNITS_STATE] = 2501  # > 2500 rejected as 0
    mem[BUILDING_COUNT] = 2001  # > 2000 rejected as 0
    for i, b in enumerate(b"MapTwo\0"):
        mem[MAP_NAME + i] = b
    mod.tick()
    snap2 = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
    assert snap2["seed"] == 2002 and snap2["map"] == "MapTwo"
    assert snap2["max_units"] == 0 and snap2["building_slots"] == 0
    assert snap2["units"] == {} and snap2["buildings"] == {}


def test_eye_page_reads_via_open_shared_and_validates_write_bookends(tmp_path, monkeypatch):
    """`eye_page.py` uses lock-free `open_shared` in both `read_eye()` and `build()` and rejects
    half-written views whose `write` and `written` numbers disagree."""
    spec = importlib.util.spec_from_file_location("eye_page_safety_test", EYE_PAGE_PY)
    page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(page)

    opened_paths: list[str] = []
    real_open_shared = page.open_shared

    def tracked_open_shared(path):
        opened_paths.append(str(path))
        return real_open_shared(path)

    monkeypatch.setattr(page, "open_shared", tracked_open_shared)
    monkeypatch.setattr(page, "OUT", str(tmp_path / "live.html"))
    monkeypatch.setattr(page, "SNAPSHOT", str(tmp_path / "snap.html"))

    eye_file = tmp_path / "eye.json"
    eye_file.write_text(
        json.dumps(
            {
                "write": 3,
                "written": 3,
                "tick": 120,
                "map": "Valley",
                "players": [],
                "units": {},
                "buildings": {},
            }
        ),
        encoding="utf-8",
    )
    got = page.read_eye(str(eye_file))
    assert got is not None and got["tick"] == 120
    page.build(str(eye_file), {}, {})
    assert (tmp_path / "snap.html").is_file()
    assert opened_paths == [str(eye_file), str(eye_file)]

    # Mismatched bookends must be rejected as incomplete
    eye_file.write_text(json.dumps({"write": 4, "written": 3, "tick": 121}), encoding="utf-8")
    assert page.read_eye(str(eye_file)) is None


# ---------------------------------------------------------------------------
# 5. Player.hand_on() Correlated UID & Wall Safety (raze, attack_building, attack_ground)
#    and L0 Assassin Visibility Fairness Filter
# ---------------------------------------------------------------------------


def _make_minimal_player(send_fn, *, slot: int = 2, validate_record: bool = False):
    """Build a lightweight `ai/run.py` Player wired to `send_fn` for `hand_on()` safety tests."""
    run = _load_module("safety_tested_run", ROOT / "ai" / "run.py")
    minimal_table = {
        code: {"mapper": idx + 1, "b": 3, "laufzeit": idx + 1, "name": code}
        for idx, code in enumerate((*run.PLAN, run.STOCKPILE))
    }
    recorded: list[tuple[str, dict[str, Any]]] = []

    class _Journal:
        def note(self, kind, **fields):
            if validate_record:
                run.record.check(dict(kind=kind, **fields))
            recorded.append((kind, fields))

    player = run.Player(
        send_fn,
        minimal_table,
        lambda _name: "",
        lambda _msg: None,
        slot=slot,
        journal=_Journal(),
    )
    player.slot = slot
    player.hands = run.hands.Hands(player.send, slot)
    return run, player, recorded


def _seed_council_assignment(player, unit_id: int, aim: tuple[str, Any]) -> None:
    player.council.given[unit_id] = aim
    player.council.stood[unit_id] = (190, 290)


def test_hand_on_raze_pre_enqueue_uid_mismatch_refuses_and_forgets_unit_under_real_lua(
    tmp_path, monkeypatch
):
    """Astra P0 pre-enqueue repro: Seat 2 catapult #15 targets enemy building #55 (type 45,
    observed UID 901). Replacing building #55's UID with 902 before `hand_on()` MUST emit 0
    engine commands, record `answer == 'refused'`, and make the council forget unit #15."""
    mem: dict[int, int] = {
        TICK: 850,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
    }
    _put_unit(mem, 15, owner=2, kind=39, uid=4015)  # Seat 2 catapult #15
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)  # Observed UID 901

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    _run, player, recorded = _make_minimal_player(bridge.send, slot=2, validate_record=False)

    # Populate `_building_meta` from the live building table snapshot (observed UID 901)
    player._update_building_meta(
        {
            "columns": ["number", "owner", "type", "x", "y", "health", "uid"],
            "rows": [[55, 3, 45, 220, 220, 500, 901]],
        }
    )
    assert player._building_meta[55] == {"uid": 901, "type": 45, "owner": 3}

    # Replace building #55 UID with 902 in live game memory BEFORE hand_on()
    _put_building(mem, 55, owner=3, kind=45, uid=902, state=2)
    _seed_council_assignment(player, 15, ("raze", 55))
    forgotten: list[list[int]] = []
    orig_forget = player.council.forget

    def _spy_forget(units):
        forgotten.append(list(units))
        return orig_forget(units)

    monkeypatch.setattr(player.council, "forget", _spy_forget)

    order = {
        "verb": "raze",
        "mode": "strike",
        "units": [15],
        "building": 55,
        "because": {"reason": "campaign_assault", "place": 3},
    }
    player.hand_on(850, [order], {15: (190, 290)})

    assert bridge.queued_engine_cmds == []
    assert len(recorded) == 1
    kind, fields = recorded[0]
    assert kind == "order"
    assert fields["verb"] == "raze" and fields["building"] == 55
    assert fields["answer"] == "refused"
    assert player._last_dispatch_outcomes == [
        {
            "tick": 850,
            "verb": "raze",
            "units": [15],
            "answer": "refused",
            "status": "rejected",
            "reason": "uid_mismatch",
            "commands": 0,
        }
    ]
    assert forgotten == [[15]]
    assert 15 not in player.council.given
    assert 15 not in player.council.stood


def test_hand_on_raze_post_enqueue_uid_mismatch_refuses_and_forgets_unit_under_real_lua(
    tmp_path, monkeypatch
):
    """Astra P0 post-enqueue repro: Building #55 still has UID 901 when `raze` is enqueued into
    `angriffSchlange`, then gets replaced by UID 902 before dispatch tick executes. Lua MUST emit
    0 engine commands and report `uid_mismatch`, Python awaits correlated outcome, records
    `answer == 'refused'`, and makes the council forget unit #15."""
    mem: dict[int, int] = {
        TICK: 860,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
    }
    _put_unit(mem, 15, owner=2, kind=39, uid=4015)
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    mutated_after_enqueue = [False]

    def send_with_post_enqueue_swap(commands):
        lines = bridge.send(commands)
        if any("angriff" in c for c in commands) and not mutated_after_enqueue[0]:
            # Building #55 slot is reused (UID 901 -> 902) while order waits in angriffSchlange!
            _put_building(mem, 55, owner=3, kind=45, uid=902, state=2)
            mutated_after_enqueue[0] = True
        return lines

    _run, player, recorded = _make_minimal_player(
        send_with_post_enqueue_swap, slot=2, validate_record=False
    )
    player._update_building_meta(
        {
            "columns": ["number", "owner", "type", "x", "y", "health", "uid"],
            "rows": [[55, 3, 45, 220, 220, 500, 901]],
        }
    )
    _seed_council_assignment(player, 15, ("raze", 55))
    forgotten: list[list[int]] = []
    orig_forget = player.council.forget

    def _spy_forget(units):
        forgotten.append(list(units))
        return orig_forget(units)

    monkeypatch.setattr(player.council, "forget", _spy_forget)

    order = {
        "verb": "raze",
        "mode": "strike",
        "units": [15],
        "building": 55,
        "because": {"reason": "campaign_assault", "place": 3},
    }
    player.hand_on(860, [order], {15: (190, 290)})

    assert mutated_after_enqueue[0] is True
    assert bridge.queued_engine_cmds == []
    assert len(recorded) == 1
    assert recorded[0][1]["answer"] == "refused"
    assert player._last_dispatch_outcomes == [
        {
            "tick": 860,
            "verb": "raze",
            "units": [15],
            "answer": "refused",
            "status": "rejected",
            "reason": "uid_mismatch",
            "commands": 0,
        }
    ]
    assert forgotten == [[15]]
    assert 15 not in player.council.given
    assert 15 not in player.council.stood


def test_hand_on_attack_building_and_attack_ground_dispatch_refusal_and_legacy_hands(
    tmp_path, monkeypatch
):
    """Verify `attack_building` and `attack_ground` orders pass cleanly through `Player.hand_on()`
    without `KeyError`, pass `record.check()` validation, dispatch on valid targets, refuse and
    forget units on invalid targets, and keep legacy mock `hands` without `attack_building` on
    `hands.order()`."""
    mem: dict[int, int] = {
        TICK: 880,
        PAUSE: 0,
        SLOT_SELF: 2,
        UNITS_STATE: 200,
        TEAMS + 2 * 4: 1,
        TEAMS + 3 * 4: 2,
    }
    populate_row_table(mem)
    _put_unit(mem, 15, owner=2, kind=39, uid=4015, x=190, y=290)
    _put_unit(mem, 16, owner=2, kind=39, uid=4016, x=192, y=290)
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)
    k70400 = _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=(3 - 1) | 0x08)
    assert k70400 == 70400
    _put_wall_tile(mem, 200, 301, logic=0x200, owner_byte=2)  # crenellation-only -> invalid

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    run, player, recorded = _make_minimal_player(bridge.send, slot=2, validate_record=True)
    player._update_building_meta(
        {
            "columns": ["number", "owner", "type", "x", "y", "health", "uid"],
            "rows": [[55, 3, 45, 220, 220, 500, 901]],
        }
    )

    assert run.army.AIM["attack_building"] == "building"
    assert run.army.AIM["attack_ground"] == "to"
    assert "attack_building" in run.record.VERBS
    assert "attack_ground" in run.record.VERBS

    # 1. Valid attack_building & valid attack_ground dispatch cleanly and pass record.check()
    bldg_ok = {
        "verb": "attack_building",
        "mode": "strike",
        "units": [15],
        "building": 55,
        "because": {"reason": "strike_house", "place": 3},
    }
    wall_ok = {
        "verb": "attack_ground",
        "mode": "strike",
        "units": [16],
        "to": (200, 300),
        "because": {"reason": "strike_house", "place": 3},
    }
    player.hand_on(880, [bldg_ok, wall_ok], {15: (190, 290), 16: (192, 290)})
    assert [fields["answer"] for _, fields in recorded] == ["queued", "queued"]
    assert recorded[0][1]["building"] == 55
    assert recorded[1][1]["to"] == [200, 300]
    assert [o["reason"] for o in player._last_dispatch_outcomes] == ["ok", "ok"]
    assert any(nr == 36 and params[1:4] == [9, 55, 901] for nr, params in bridge.queued_engine_cmds)
    assert any(nr == 36 and params[1:3] == [23, 70400] for nr, params in bridge.queued_engine_cmds)

    # Complete active tribes so units can take new commands cleanly
    for nr, params in bridge.queued_engine_cmds:
        if nr == 16:
            bridge.complete_tribe([15, 16], params[0])

    # 2. Refused attack_building (stale UID) and refused attack_ground (0x200 crenellation-only)
    bridge.queued_engine_cmds.clear()
    recorded.clear()
    _put_building(mem, 55, owner=3, kind=45, uid=902, state=2)
    _seed_council_assignment(player, 15, ("attack_building", 55))
    _seed_council_assignment(player, 16, ("attack_ground", (200, 301)))
    wall_bad = dict(wall_ok, to=(200, 301))
    player.hand_on(885, [bldg_ok, wall_bad], {15: (190, 290), 16: (192, 290)})
    assert bridge.queued_engine_cmds == []
    assert [fields["answer"] for _, fields in recorded] == ["refused", "refused"]
    assert [o["reason"] for o in player._last_dispatch_outcomes] == [
        "uid_mismatch",
        "unsupported_wall_mask",
    ]
    assert 15 not in player.council.given and 16 not in player.council.given

    # 3. Legacy mock hands without `attack_building` keeps `raze` on `hands.order()`
    std_calls: list[list[tuple[list[int], str, Any]]] = []

    class _LegacyHands:
        stopped = None

        def order(self, items):
            std_calls.append(items)
            return [run.hands.Told("queued", None, 1)] * len(items)

    recorded.clear()
    player.hands = _LegacyHands()
    raze_order = {
        "verb": "raze",
        "mode": "strike",
        "units": [15],
        "building": 55,
        "because": {"reason": "strike_house", "place": 3},
    }
    player.hand_on(890, [raze_order], {15: (190, 290)})
    assert std_calls == [[([15], "building", 55)]]
    assert recorded[0][1]["answer"] == "queued"


def test_situation_people_excludes_hidden_enemy_assassins_beyond_sight_range():
    """L0 fairness invariant: `situation.read()['people']` MUST omit enemy assassins at distance
    21 (> ASSASSIN_SEEN = 20) from all friendly soldiers, while including enemy assassins at
    distance <= 20 and non-assassin enemy units at any distance."""
    situation = _load_module("safety_tested_situation", ROOT / "ai" / "brain" / "situation.py")
    goods = [0] * 24
    view = {
        "tick": 1200,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "goods": goods,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 10,
                "housing": 16,
                "tax_level": 0,
                "rations": 2,
            },
            {
                "slot": 2,
                "team": 2,
                "goods": goods,
                "popularity": 5000,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "population": 10,
                "housing": 16,
                "tax_level": 0,
                "rations": 2,
            },
        ],
        "units": {"1:75": 1, "2:73": 2, "2:1": 1},
        "buildings": {"1:41": 1, "2:41": 1},
    }
    units = [
        {"nr": 10, "owner": 1, "type": 75, "x": 100, "y": 100},  # own swordsman
        {"nr": 101, "owner": 2, "type": 73, "x": 121, "y": 100},  # enemy assassin at distance 21
        {"nr": 102, "owner": 2, "type": 73, "x": 120, "y": 100},  # enemy assassin at distance 20
        {"nr": 103, "owner": 2, "type": 1, "x": 150, "y": 100},  # enemy peasant at distance 50
    ]
    keeps = {1: (100, 100), 2: (300, 300)}

    pic = situation.read(view, units, keeps, me=1)

    assert 101 not in pic["people"]
    assert 101 not in pic["hostile"]
    assert pic["people"][102] == (2, 73, (120, 100))
    assert 102 in pic["hostile"]
    assert pic["people"][103] == (2, 1, (150, 100))
    assert pic["enemy_fighters"][2] == 1


def test_hand_on_raze_routes_through_correlated_uid_check_and_rejects_pre_and_post_enqueue_mismatch(
    tmp_path, monkeypatch
):
    """PR #5 Astra fix (a): `hand_on` must route `raze` orders through correlated
    `hands.attack_building(..., target_uid=..., target_kind=...)`, rejecting both pre-enqueue
    and post-enqueue building UID mismatches with 0 engine commands, `answer == "refused"`,
    no dispatch telemetry increment, and `council.forget(units)` — while keeping legacy mock
    `hands` without `attack_building` on `hands.order(...)`."""
    from ai import _loader

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    real_hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    table = run.building_table()

    # --- Case 1: Pre-enqueue UID mismatch (slot 12 already recycled before `hand_on`) ---
    mem_pre: dict[int, int] = {TICK: 500, SLOT_SELF: 1, PAUSE: 0, BUILDING_COUNT: 40}
    _put_unit(mem_pre, 10, owner=1, kind=73, uid=1010, x=190, y=290)
    _put_building(mem_pre, 12, owner=2, kind=32, uid=9999)  # live UID != 9001
    harness_pre = _BridgeHarness(tmp_path / "raze_pre", monkeypatch, mem_pre)
    p_pre = run.Player(harness_pre.send, table, lambda _f: "", lambda _m: None, slot=1)
    p_pre.slot = 1
    p_pre.hands = real_hands_mod.Hands(harness_pre.send, 1)
    p_pre._building_meta = {12: {"uid": 9001, "type": 32}}
    forgotten_pre: list[list[int]] = []
    p_pre.council.forget = lambda units: forgotten_pre.append(list(units))
    p_pre._seat_telemetry["dispatches"] = 0

    raze_order = {
        "verb": "raze",
        "mode": "strike",
        "units": [10],
        "building": 12,
        "because": {"reason": "strike_house", "place": 2},
    }
    p_pre.hand_on(500, [raze_order], {10: (190, 290)})
    assert harness_pre.queued_engine_cmds == []
    assert p_pre._seat_telemetry["dispatches"] == 0
    assert forgotten_pre == [[10]]
    assert len(p_pre._last_dispatch_outcomes) == 1
    assert p_pre._last_dispatch_outcomes[0]["answer"] == "refused"
    assert p_pre._last_dispatch_outcomes[0]["commands"] == 0

    # --- Case 2: Post-enqueue UID mismatch (slot 12 valid at enqueue, recycled before dispatch) ---
    mem_post: dict[int, int] = {TICK: 600, SLOT_SELF: 1, PAUSE: 0, BUILDING_COUNT: 40}
    _put_unit(mem_post, 11, owner=1, kind=73, uid=1011, x=190, y=290)
    _put_building(mem_post, 12, owner=2, kind=32, uid=9001)  # valid at enqueue!
    harness_post = _BridgeHarness(tmp_path / "raze_post", monkeypatch, mem_post)
    harness_post.auto_tick_on_poll = False

    poll_state = {"mutated": False}

    def send_with_post_enqueue_recycle(cmds):
        is_poll = all("dispatchStatus" in c for c in cmds)
        if is_poll and not poll_state["mutated"]:
            poll_state["mutated"] = True
            # Building slot 12 is destroyed and recycled with a new UID before deferred dispatch!
            _put_building(mem_post, 12, owner=2, kind=32, uid=9998)
            harness_post.complete_tribe([11], 7)
            harness_post.step_tick()
        elif is_poll:
            harness_post.step_tick()
        return harness_post.send(cmds)

    p_post = run.Player(
        send_with_post_enqueue_recycle, table, lambda _f: "", lambda _m: None, slot=1
    )
    p_post.slot = 1
    p_post.hands = real_hands_mod.Hands(send_with_post_enqueue_recycle, 1)
    p_post._building_meta = {12: {"uid": 9001, "type": 32}}
    forgotten_post: list[list[int]] = []
    p_post.council.forget = lambda units: forgotten_post.append(list(units))
    p_post._seat_telemetry["dispatches"] = 0

    raze_order_2 = {
        "verb": "raze",
        "mode": "strike",
        "units": [11],
        "building": 12,
        "because": {"reason": "strike_house", "place": 2},
    }
    p_post.hand_on(600, [raze_order_2], {11: (190, 290)})
    assert poll_state["mutated"] is True
    assert [c for c in harness_post.queued_engine_cmds if c[0] == 9] == []
    assert p_post._seat_telemetry["dispatches"] == 0
    assert forgotten_post == [[11]]
    assert len(p_post._last_dispatch_outcomes) == 1
    assert p_post._last_dispatch_outcomes[0]["answer"] == "refused"
    assert p_post._last_dispatch_outcomes[0]["commands"] == 0

    # --- Case 3: Legacy mock hands without `attack_building` stays on `hands.order(...)` ---
    class _LegacyMockHands:
        stopped = None

        def __init__(self):
            self.ordered = []

        def order(self, items):
            self.ordered.append(list(items))
            return [real_hands_mod.Told("queued", spot=None, place=1) for _ in items]

    p_leg = run.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=1)
    p_leg.slot = 1
    legacy_h = _LegacyMockHands()
    p_leg.hands = legacy_h
    p_leg._building_meta = {12: {"uid": 9001, "type": 32}}
    p_leg.hand_on(700, [raze_order], {10: (190, 290)})
    assert legacy_h.ordered == [[([10], "building", 12)]]


def test_strike_plan_read_only_preview_never_alters_subsequent_committed_state_or_mason_lasts():
    """PR #5 Astra fix (b): `st.plan(s, read_only=True); st.plan(s)` must produce identical
    plan, `looked_at`, `tried`, `offered`, `planned`, `stood`, and `mason.lasts()` to direct
    `st.plan(s)` without any prior preview call."""
    import test_brain_strike as bs

    from ai import _loader

    mason = _loader.load_file("samurai_mason", str(ROOT / "ai" / "brain" / "mason.py"))

    men = bs.ring(14, bs.HOME)
    s = bs.picture(men, foes=bs.ONE_ARCHER, houses=bs.CASTLE, tick=bs.LATE)

    st_direct = bs.strike.Strikes()
    direct_plan = st_direct.plan(s)

    st_preview = bs.strike.Strikes()
    ro_plan = st_preview.plan(s, read_only=True)
    # Preview must leave all committed state untouched while storing an uncommitted memo
    assert st_preview.aims.looked_at == []
    assert st_preview.aims.tried == {}
    assert st_preview.aims.offered == []
    assert st_preview.planned is None
    assert st_preview._plan_memo is not None and st_preview._plan_memo[4] is False

    # Subsequent committed call on the exact same snapshot MUST NOT reuse uncommitted preview
    committed_plan = st_preview.plan(s)
    assert ro_plan == direct_plan
    assert committed_plan == direct_plan
    assert st_preview._plan_memo is not None and st_preview._plan_memo[4] is True
    assert st_preview.aims.looked_at == st_direct.aims.looked_at
    assert st_preview.aims.tried == st_direct.aims.tried
    assert st_preview.aims.offered == st_direct.aims.offered
    assert st_preview.planned == st_direct.planned
    assert st_preview.stood == st_direct.stood
    assert mason.lasts(st_preview.aims.looked_at, s["enemies"], s["tick"]) == mason.lasts(
        st_direct.aims.looked_at, s["enemies"], s["tick"]
    )
    assert st_direct.aims.looked_at, "expected non-empty looked_at to validate mason.lasts parity"

    # Direct Aims.choose & Aims.offers read_only -> committed parity
    aims_direct = bs.aims.Aims()
    c_direct = aims_direct.choose(s, 14)

    aims_preview = bs.aims.Aims()
    c_ro = aims_preview.choose(s, 14, read_only=True)
    assert aims_preview.looked_at == [] and aims_preview.tried == {}
    c_committed = aims_preview.choose(s, 14)
    assert c_ro == c_direct and c_committed == c_direct
    assert aims_preview.looked_at == aims_direct.looked_at
    assert aims_preview.tried == aims_direct.tried
    assert aims_preview.offered == aims_direct.offered


def test_select_emplacement_target_slot_isolation_and_blocked_seed_non_empty_reach():
    """PR #5 Astra fix (c): `select_emplacement` must never borrow another opponent's keep when
    `target_slot` or `campaign_target` is explicitly passed, and its blocked-seed fallback must
    never return a tile with zero in-range targets."""
    from ai import _loader

    emplacement = _loader.load_file(
        "samurai_emplacement", str(ROOT / "ai" / "brain" / "emplacement.py")
    )

    other_keeps = {2: (220, 200), 3: (260, 220)}
    # 1. Explicit target_slot / campaign_target missing from enemy_keeps & forts -> MUST return None
    assert (
        emplacement.select_emplacement(
            39,
            (100, 200),
            target_slot=5,
            enemy_keeps=other_keeps,
        )
        is None
    )
    assert (
        emplacement.select_emplacement(
            39,
            (100, 200),
            campaign_target=5,
            enemy_keeps=other_keeps,
        )
        is None
    )

    # 2. Explicit target_slot=5 has its own fortification (absent from enemy_keeps): targets slot 5 ONLY
    fort_choice = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=5,
        enemy_keeps=other_keeps,
        enemy_fortifications={5: [{"x": 320, "y": 200, "type": 78}]},
    )
    assert fort_choice is not None
    assert fort_choice.target_slot == 5
    assert fort_choice.in_range_targets
    assert all(t[0] == 320 and t[1] == 200 for t in fort_choice.in_range_targets)

    # 3. Blocked-seed fallback with ALL in-range tiles blocked (while out-of-range unblocked tiles exist)
    #    MUST return None instead of an out-of-range tile with empty `in_range_targets`!
    target_pt = (200, 200)
    raw_reach = 8.0
    blocked_all_in_reach = {
        (200 + dx, 200 + dy)
        for dx in range(-10, 11)
        for dy in range(-10, 11)
        if dx * dx + dy * dy <= 10 * 10
    }
    tiny_fight = {"reach": {39: raw_reach}}
    out_of_range_places = [(150, 200), (160, 200), (170, 200)]
    assert (
        emplacement.select_emplacement(
            39,
            (100, 200),
            target_slot=2,
            target_keep=target_pt,
            blocked=blocked_all_in_reach,
            places=out_of_range_places,
            fight=tiny_fight,
            range_margin=2.0,
        )
        is None
    )
    assert (
        emplacement.select_emplacement(
            39,
            (100, 200),
            target_slot=2,
            target_keep=target_pt,
            blocked=blocked_all_in_reach,
            fight=tiny_fight,
            range_margin=2.0,
        )
        is None
    )

    # 4. When fb_seed is blocked but a single unblocked tile DOES exist inside raw_reach, fallback succeeds
    #    with that valid unblocked tile AND non-empty `in_range_targets`!
    unblocked_in_reach = (195, 200)  # distance 5 <= raw_reach 8
    partial_blocked = blocked_all_in_reach - {unblocked_in_reach}
    fb_choice = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=2,
        target_keep=target_pt,
        blocked=partial_blocked,
        fight=tiny_fight,
        range_margin=2.0,
    )
    assert fb_choice is not None
    assert fb_choice.used_fallback is True
    assert fb_choice.place == unblocked_in_reach
    assert fb_choice.place not in partial_blocked
    assert len(fb_choice.in_range_targets) > 0


def test_hand_on_raze_fails_closed_on_uid_mismatch_missing_uid_and_zero_uid(tmp_path, monkeypatch):
    """Wave 14B Astra P0: real-Lua `hand_on` for `raze` / `attack_building` MUST fail closed on
    ALL three unsafe building-UID cases against enemy building #55 (live UID 902):
      1. observed UID 901 != live UID 902 -> rejected, 0 engine commands
      2. missing UID (omitted from building_meta / order) -> rejected locally, 0 bridge & engine cmds
      3. zero UID (uid == 0) -> rejected locally, 0 bridge & engine cmds
    In every case: `dispatches == 0`, `council.forget(units)` called, `answer == "refused"`."""
    from ai import _loader

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    real_hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    table = run.building_table()

    cases = [
        ("mismatch_901_vs_902", {55: {"uid": 901, "type": 32}}, None, False),
        ("missing_uid_meta_no_key", {55: {"type": 32}}, None, True),
        ("missing_uid_empty_meta", {}, None, True),
        ("zero_uid_in_meta", {55: {"uid": 0, "type": 32}}, None, True),
        ("zero_uid_in_order", {55: {"uid": 902, "type": 32}}, 0, True),
    ]
    for label, b_meta, order_uid, expect_zero_bridge_sends in cases:
        mem: dict[int, int] = {TICK: 800, SLOT_SELF: 1, PAUSE: 0, BUILDING_COUNT: 80}
        _put_unit(mem, 10, owner=1, kind=73, uid=1010, x=190, y=290)
        _put_building(mem, 55, owner=2, kind=32, uid=902)
        harness = _BridgeHarness(tmp_path / f"raze_{label}", monkeypatch, mem)
        bridge_sends: list[list[dict]] = []

        def _counting_send(cmds, _h=harness, _log=bridge_sends):
            _log.append(list(cmds))
            return _h.send(cmds)

        p = run.Player(_counting_send, table, lambda _f: "", lambda _m: None, slot=1)
        p.slot = 1
        p.hands = real_hands_mod.Hands(_counting_send, 1)
        p._building_meta = dict(b_meta)
        forgotten: list[list[int]] = []
        p.council.forget = lambda units, _f=forgotten: _f.append(list(units))
        p._seat_telemetry["dispatches"] = 0

        raze_order = {
            "verb": "raze",
            "mode": "strike",
            "units": [10],
            "building": 55,
            "because": {"reason": "strike_house", "place": 2},
        }
        if order_uid is not None:
            raze_order["target_uid"] = order_uid

        p.hand_on(800, [raze_order], {10: (190, 290)})
        assert harness.queued_engine_cmds == [], f"{label}: must emit 0 engine commands"
        if expect_zero_bridge_sends:
            assert bridge_sends == [], f"{label}: must fail closed locally with 0 bridge sends"
        assert p._seat_telemetry["dispatches"] == 0, f"{label}: dispatches must stay 0"
        assert forgotten == [[10]], f"{label}: council.forget must be called"
        assert len(p._last_dispatch_outcomes) == 1
        outcome = p._last_dispatch_outcomes[0]
        assert outcome["answer"] == "refused", f"{label}: answer must be refused"
        assert outcome["commands"] == 0, f"{label}: commands must be 0"
        if expect_zero_bridge_sends:
            assert outcome["status"] == "rejected"
            assert outcome["reason"] == "missing_target_uid"


def test_probe_balance_empty_peek_retries_bounded_and_tracks_balance_verified(monkeypatch):
    """Wave 14B Astra P0.3: empty `PEEK: no data` MUST NOT permanently lock Vanilla on attempt 1.
    Retries up to 3 attempts, tracks explicit `_balance_verified`, and applies real rules if a
    subsequent attempt succeeds."""
    from ai import _loader, corpus

    run = _loader.load_file("samurai_run", str(ROOT / "ai" / "run.py"))
    real_hands_mod = _loader.load_file("samurai_hands", str(ROOT / "ai" / "hands" / "hands.py"))
    table = run.building_table()

    # Scenario A: attempt 1 returns empty `PEEK: no data`, attempt 2 returns live Ascension evidence
    import dataclasses
    from types import MappingProxyType

    calls_a = {"n": 0}
    asc_with_caps = dataclasses.replace(
        corpus.VANILLA,
        name="ascension_1.2.0",
        building_costs=MappingProxyType(
            {**dict(corpus.VANILLA.building_costs), 1: (0, 0, 0, 0, 6)}
        ),
        capabilities=corpus.ProbeCapabilities(
            building_costs=True,
            trampoline_hooks=True,
        ),
    )

    def send_empty_first(cmds):
        calls_a["n"] += 1
        return ["[villagestudio]: PEEK: no data"]

    p_a = run.Player(
        send_empty_first, table, lambda _f: "", lambda _m: None, slot=1, probe_rules=True
    )
    p_a.slot = 1
    p_a.hands = real_hands_mod.Hands(send_empty_first, 1)
    assert p_a._probe_rules is True
    assert p_a._rules_probed is False
    assert p_a._balance_verified is False

    # Attempt 1: empty PEEK -> must NOT permanently lock Vanilla
    p_a.probe_balance({"tick": 0})
    assert p_a._rules_probed is False
    assert p_a._balance_verified is False
    assert p_a._probe_attempts == 1
    assert calls_a["n"] >= 1

    # Attempt 2: real live RAM evidence arrives -> marks probed + verified and updates rules!
    monkeypatch.setattr(corpus, "probe_live", lambda *_args, **_kw: asc_with_caps)
    p_a.probe_balance({"tick": 40})
    assert p_a._rules_probed is True
    assert p_a._balance_verified is True
    assert p_a.rules.name == "ascension_1.2.0"

    # Scenario B: 3 consecutive empty `PEEK: no data` replies -> bounded retries stop at 3, unverified
    monkeypatch.undo()
    calls_b = {"n": 0}

    def send_always_empty(cmds):
        calls_b["n"] += 1
        return ["[villagestudio]: PEEK: no data"]

    p_b = run.Player(
        send_always_empty, table, lambda _f: "", lambda _m: None, slot=1, probe_rules=True
    )
    p_b.slot = 1
    p_b.hands = real_hands_mod.Hands(send_always_empty, 1)
    p_b.probe_balance({"tick": 0})
    assert (
        p_b._rules_probed is False and p_b._balance_verified is False and p_b._probe_attempts == 1
    )
    p_b.probe_balance({"tick": 40})
    assert (
        p_b._rules_probed is False and p_b._balance_verified is False and p_b._probe_attempts == 2
    )
    p_b.probe_balance({"tick": 80})
    assert (
        p_b._rules_probed is False and p_b._balance_verified is False and p_b._probe_attempts == 3
    )
    sent_after_3 = calls_b["n"]
    # Attempt 4 does NOT issue more PEEK commands
    p_b.probe_balance({"tick": 120})
    assert calls_b["n"] == sent_after_3
    assert p_b._balance_verified is False

    # new_match() clears probe state cleanly
    p_b.new_match()
    assert p_b._rules_probed is False
    assert p_b._balance_verified is False
    assert p_b._probe_attempts == 0
