"""Wave 13B — Bridge Protocol Parity (`logik.lua`, `hands.py`) & First-Write Eye Recovery (`eye.lua`).

Covers Astra P0.2 and P1.1a end-to-end in real `lupa` Lua 5.4/5.5 sandboxes:
1. Wall flag parity (`LogicLayer & 0x100`, rejecting isolated `0x200` crenellation / `0x800` /
   `0x10000` / `0x400000` masks), damaged wall owner masking (`WallOwnerLayer & 7`), large
   terrain indices (`> 65,535`, e.g. `70,400`), exact wall intent (zero silent 5-tile redirect),
   and ranged siege artillery (Catapult `39`, Trebuchet `40`) vs Battering Ram (`59`) walkability.
2. Dispatch-time UID & target kind preservation across enqueue -> delayed dispatch for
   construct (`15`), man (`16`), and building-attack (`9`) commands (rejecting `901 -> 902`,
   archer substituted for shield, demolished/reused slots with ZERO engine commands).
3. Delayed dispatch outcome correlation (`DISPATCH_RESULT` + `cmd.dispatchStatus`) wired through
   typed `Hands.attack_wall`, `Hands.construct_siege`, `Hands.man_siege`, `Hands.attack_building`,
   and `Hands.await_dispatch`, guaranteeing Python NEVER reports `queued`/`ok` when Lua emits
   zero engine commands.
4. First-write `eye.lua` recovery (`os.rename = nil`, fresh module with valid pre-existing
   `eye.json`, `.prev` write failing, 3 consecutive `OUT` writes failing).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ai.hands import hands
from tests import test_lua_perf_guards as lua_guards

lupa = pytest.importorskip("lupa")

ROOT = Path(__file__).resolve().parent.parent
EYE_LUA = ROOT / "ai" / "eye" / "eye.lua"

TICK = lua_guards.TICK
VIEW = lua_guards.VIEW
MATCH = lua_guards.MATCH
PAUSE = lua_guards.PAUSE
SLOT_ICH = lua_guards.SLOT_ICH
UNITS_STATE = lua_guards.UNITS_STATE
UNITS = lua_guards.UNITS
UNIT_SIZE = lua_guards.UNIT_SIZE
GEBAEUDE = lua_guards.GEBAEUDE
BUILDING_SIZE = lua_guards.BUILDING_SIZE
AUSWAHL_BITS = lua_guards.AUSWAHL_BITS
WEGNETZ = lua_guards.WEGNETZ
TEAMS = lua_guards.TEAMS

LOGIC_LAYER = 0x01BF8368
HEIGHT_LAYER = 0x01D32C38
DEFAULT_HEIGHT_LAYER = 0x01D46648
WALL_OWNER_LAYER = 0x01D5A058
PARAM_BASE = 0x0191D768 + 0x7A850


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

        self.lua, self.mod, self.counts, self.folder = lua_guards.load_logik_strict(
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
    b = GEBAEUDE + building_id * BUILDING_SIZE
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
    k = lua_guards.tile_index(mem, x, y)
    mem[LOGIC_LAYER + k * 4] = logic
    mem[WALL_OWNER_LAYER + k] = owner_byte
    mem[HEIGHT_LAYER + k] = height
    mem[DEFAULT_HEIGHT_LAYER + k] = default_height
    return k


def _set_area(mem: dict[int, int], x: int, y: int, area: int) -> None:
    k = lua_guards.tile_index(mem, x, y)
    mem[WEGNETZ + k * 2] = area


# ---------------------------------------------------------------------------
# 1. Astra P0.2 — Wall Targeting Flag Parity, Exact Intent, Large Indices & Siege Type
# ---------------------------------------------------------------------------


def test_p02_wall_catapult_and_trebuchet_hit_isolated_wall_at_large_index_70400(
    tmp_path, monkeypatch
):
    """Catapult (39) and Trebuchet (40) can attack an isolated valid enemy wall (0x100, even when
    damaged with WO_DAMAGED_WALL_GFXUnk 0x08) at large tile index 70,400 (> 65,535) with ZERO
    walkable adjacent tiles, preserving 70,400 verbatim end-to-end."""
    mem: dict[int, int] = {
        TICK: 500,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
    }
    lua_guards.populate_row_table(mem)

    # Coordinate (200, 300) maps to exact terrain index 70,400 (> 65,535)!
    k70400 = _put_wall_tile(
        mem,
        200,
        300,
        logic=0x100 | 0x200,  # real wall + crenellation
        owner_byte=(2 - 1) | 0x08,  # seat 2 damaged wall (WallOwnerLayer & 7 == 1)
    )
    assert k70400 == 70400

    # Catapult #10 (type 39) & Trebuchet #11 (type 40) owned by seat 1; NO walkable area set anywhere!
    _put_unit(mem, 10, owner=1, kind=39, uid=5010, x=190, y=290)
    _put_unit(mem, 11, owner=1, kind=40, uid=5011, x=192, y=290)

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)

    # 1. Catapult (39) attacking isolated (200, 300) by coordinates
    res_cat = h.attack_wall([10], (200, 300), owner=2, exact=True)
    assert res_cat.ok is True and bool(res_cat) is True
    assert res_cat.status == "dispatched" and res_cat.reason == "ok"
    assert res_cat.art == 23 and res_cat.target == 70400 and res_cat.tile == 70400
    assert res_cat.spot == (200, 300) and res_cat.adjusted is False
    assert res_cat.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_cat.tribe, 0, 0, 0, 0]),
        (36, [res_cat.tribe, 23, 70400, 0, 0]),
    ]
    bridge.complete_tribe([10], res_cat.tribe)

    # 2. Trebuchet (40) attacking isolated tile index 70,400 directly (tile=None, tile_index=70400)
    bridge.queued_engine_cmds.clear()
    res_treb = h.attack_wall([11], None, owner=2, exact=True, tile_index=70400)
    assert res_treb.ok is True and bool(res_treb) is True
    assert res_treb.status == "dispatched" and res_treb.reason == "ok"
    assert res_treb.target == 70400 and res_treb.tile == 70400
    assert res_treb.spot == (200, 300) and res_treb.adjusted is False
    assert res_treb.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_treb.tribe, 0, 0, 0, 0]),
        (36, [res_treb.tribe, 23, 70400, 0, 0]),
    ]


@pytest.mark.parametrize("bad_mask", [0x200, 0x800, 0x10000, 0x400000, 0x200 | 0x800])
@pytest.mark.parametrize("unit_kind", [39, 40, 59])
def test_p02_wall_rejects_isolated_crenellation_and_non_0x100_masks(
    tmp_path, monkeypatch, bad_mask, unit_kind
):
    """OpenSHC `acquireShootTarget.cpp:217-233` requires `LogicLayer & 0x100` (`L_WALL_OR_GATEHOUSE`).
    Isolated `0x200` crenellation (or other non-0x100 decor flags) MUST be rejected with
    `unsupported_wall_mask` and ZERO emitted engine commands for Catapult, Trebuchet, and Ram."""
    mem: dict[int, int] = {
        TICK: 550,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
    }
    lua_guards.populate_row_table(mem)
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


def test_p02_battering_ram_requires_walkable_adjacent_tile_while_artillery_does_not(
    tmp_path, monkeypatch
):
    """Battering Ram (59) still checks walkable area reachability: isolated wall is rejected with
    `unreachable_wall` and ZERO engine commands, whereas a reachable adjacent tile dispatches."""
    mem: dict[int, int] = {
        TICK: 600,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
    }
    lua_guards.populate_row_table(mem)
    _put_unit(mem, 12, owner=1, kind=59, uid=7012, x=195, y=295)
    _set_area(mem, 195, 295, 5)
    k = _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=1)
    assert k == 70400

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)

    # 1. Wall isolated (all neighbors have area 0 != 5) -> Ram rejected with unreachable_wall!
    res_iso = h.attack_wall([12], (200, 300), owner=2, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_iso.ok is False and bool(res_iso) is False
    assert res_iso.status == "rejected" and res_iso.reason == "unreachable_wall"
    assert res_iso.commands == 0

    # 2. Adjacent tile (200, 299) joins Ram's area 5 -> Ram dispatches to 70,400!
    _set_area(mem, 200, 299, 5)
    res_ok = h.attack_wall([12], (200, 300), owner=2, exact=True)
    assert res_ok.ok is True and bool(res_ok) is True
    assert res_ok.status == "dispatched" and res_ok.reason == "ok"
    assert res_ok.tile == 70400 and res_ok.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_ok.tribe, 0, 0, 0, 0]),
        (36, [res_ok.tribe, 23, 70400, 0, 0]),
    ]


def test_p02_exact_wall_never_silently_redirects_5_tiles_away_and_checks_owner(
    tmp_path, monkeypatch
):
    """Exact wall intent MUST reject missing/wrong-owner wall with zero engine commands instead
    of silently redirecting to another valid enemy wall 5 tiles away; opt-in search reports
    `adjusted=True` and the actual resolved tile index."""
    mem: dict[int, int] = {
        TICK: 650,
        PAUSE: 0,
        SLOT_ICH: 1,
        UNITS_STATE: 200,
        TEAMS + 1 * 4: 1,
        TEAMS + 2 * 4: 2,
        TEAMS + 3 * 4: 2,
        TEAMS + 4 * 4: 1,  # ally of seat 1
    }
    lua_guards.populate_row_table(mem)
    _put_unit(mem, 10, owner=1, kind=39, uid=8010, x=190, y=290)

    # Valid enemy wall (seat 2) stands 5 tiles away at (205, 300) -> index 70,405
    k_far = _put_wall_tile(mem, 205, 300, logic=0x100, owner_byte=1)
    assert k_far == 70405

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 1)

    # 1. Requested exact tile (200, 300) is EMPTY -> MUST fail with missing_wall (NO redirect to 205,300!)
    res_miss = h.attack_wall([10], (200, 300), owner=2, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_miss.ok is False and res_miss.status == "rejected"
    assert res_miss.reason == "missing_wall" and res_miss.commands == 0

    # 2. Legacy 3-element Lua array `{200, 300, 2}` (no radius) also does NOT redirect 5 tiles away!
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

    # 3. Requested exact tile (200, 300) belongs to seat 3 (wrong_owner_wall when owner=2)
    _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=2)  # seat 3
    res_wrong = h.attack_wall([10], (200, 300), owner=2, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_wrong.ok is False and res_wrong.reason == "wrong_owner_wall"
    assert res_wrong.commands == 0

    # 4. Requested exact tile (200, 300) belongs to ally seat 4 -> wrong_owner_wall even with owner=None
    _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=3)  # seat 4 (same team 1 as seat 1)
    res_ally = h.attack_wall([10], (200, 300), owner=None, exact=True)
    assert bridge.queued_engine_cmds == []
    assert res_ally.ok is False and res_ally.reason == "wrong_owner_wall"

    # 5. Explicit opt-in search (`exact=False, radius=6`) finds (205, 300) and reports adjusted=True!
    res_adj = h.attack_wall([10], (200, 300), owner=2, exact=False, radius=6)
    assert res_adj.ok is True and res_adj.status == "dispatched" and res_adj.reason == "ok"
    assert res_adj.adjusted is True and res_adj.tile == 70405 and res_adj.spot == (205, 300)
    assert bridge.queued_engine_cmds == [
        (16, [res_adj.tribe, 0, 0, 0, 0]),
        (36, [res_adj.tribe, 23, 70405, 0, 0]),
    ]


# ---------------------------------------------------------------------------
# 2. Astra P0.2 — UID & Kind Verification Between Enqueue and Dispatch (15, 16, 9)
# ---------------------------------------------------------------------------


def test_p02_man_siege_art16_rejects_uid_901_to_902_archer_for_shield_substitution(
    tmp_path, monkeypatch
):
    """For `man_siege` (art=16, `besetzen`), replacing Shield (kind=60, uid=901) with Archer
    (kind=22, uid=902) or new Shield (kind=60, uid=902) or dead slot MUST emit ZERO engine
    commands and report explicit rejection (`target_replaced` / `uid_mismatch` / `target_gone`)."""
    mem: dict[int, int] = {
        TICK: 700,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
        UNITS_STATE + 0x20: 1,
        AUSWAHL_BITS: 0x00000008,  # human selection must remain preserved!
    }
    _put_unit(mem, 10, owner=2, kind=30, uid=3010)  # engineer 1
    _put_unit(mem, 11, owner=2, kind=30, uid=3011)  # engineer 2
    _put_unit(mem, 80, owner=2, kind=60, uid=901)  # Shield (UT_S_SHIELD = 60, uid = 901)

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 2)

    # 1. Enqueue while slot 80 is Shield (901), then mutate slot 80 -> Archer (kind=22, uid=902)
    #    BEFORE delayed dispatch executes!
    bridge.auto_tick_on_poll = False
    pending = h.man_siege([10, 11], 80, target_uid=901, target_kind=60, correlate=False)
    assert pending.ok is False and pending.status == "queued"

    _put_unit(mem, 80, owner=2, kind=22, uid=902)  # Archer substituted for Shield!
    bridge.step_tick()
    res_sub = h.await_dispatch(pending.ref)
    assert bridge.queued_engine_cmds == []
    assert res_sub.ok is False and bool(res_sub) is False
    assert res_sub.status == "rejected" and res_sub.reason == "target_replaced"
    assert res_sub.commands == 0
    assert mem[AUSWAHL_BITS] == 0x00000008

    # 2. Implicit enqueue-time snapshot (NO target_uid/target_kind passed) ALSO catches 901 -> 902!
    _put_unit(mem, 80, owner=2, kind=60, uid=901)
    pending_imp = h.man_siege([10, 11], 80, correlate=False)
    _put_unit(mem, 80, owner=2, kind=22, uid=902)
    bridge.step_tick()
    res_imp = h.await_dispatch(pending_imp.ref)
    assert bridge.queued_engine_cmds == []
    assert res_imp.ok is False and res_imp.reason == "target_replaced" and res_imp.commands == 0

    # 3. Same kind (Shield 60) but new UID 902 when expecting 901 -> `uid_mismatch`, zero cmds!
    bridge.auto_tick_on_poll = True
    _put_unit(mem, 80, owner=2, kind=60, uid=902)
    res_uid = h.man_siege([10, 11], 80, target_uid=901, target_kind=60)
    assert bridge.queued_engine_cmds == []
    assert res_uid.ok is False and res_uid.reason == "uid_mismatch" and res_uid.commands == 0

    # 4. Target unit gone (inactive / dying) -> `target_gone`, zero cmds!
    _put_unit(mem, 80, owner=2, kind=60, uid=901, state=0)
    res_gone = h.man_siege([10, 11], 80, target_uid=901, target_kind=60)
    assert bridge.queued_engine_cmds == []
    assert res_gone.ok is False and res_gone.reason == "target_gone" and res_gone.commands == 0

    # 5. Live slot matches exact UID 901 & kind 60 -> DISPATCHED!
    _put_unit(mem, 80, owner=2, kind=60, uid=901, state=2, dying=0)
    res_ok = h.man_siege([10, 11], 80, target_uid=901, target_kind=60)
    assert res_ok.ok is True and bool(res_ok) is True
    assert res_ok.status == "dispatched" and res_ok.reason == "ok"
    assert res_ok.art == 16 and res_ok.target == 80 and res_ok.uid == 901 and res_ok.commands == 2
    assert bridge.queued_engine_cmds == [
        (16, [res_ok.tribe, 0, 0, 0, 0]),
        (36, [res_ok.tribe, 16, 80, 901, 0]),
    ]


def test_p02_construct_siege_art15_and_attack_building_art9_reject_reused_slots(
    tmp_path, monkeypatch
):
    """For construct (15, `zelt`) and building-attack (9, `gebaeude`), reused building slots
    (UID 901 -> 902 or changed building type) and demolished slots emit ZERO engine commands."""
    mem: dict[int, int] = {
        TICK: 800,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
    }
    _put_unit(mem, 10, owner=2, kind=30, uid=4010)  # engineer
    _put_unit(mem, 15, owner=2, kind=39, uid=4015)  # catapult
    _put_building(mem, 50, owner=2, kind=50, uid=901, state=1)  # own siege tent
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)  # enemy gatehouse

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    h = hands.Hands(bridge.send, 2)

    # --- A. Construct siege tent (art=15) ---
    # 1. Demolished tent slot 50 reused by a Hovel (kind=20, uid=902) between enqueue & dispatch
    bridge.auto_tick_on_poll = False
    p_tent = h.construct_siege([10], 50, target_uid=901, target_kind=50, correlate=False)
    _put_building(mem, 50, owner=2, kind=20, uid=902, state=2)
    bridge.step_tick()
    r_tent_rep = h.await_dispatch(p_tent.ref)
    assert bridge.queued_engine_cmds == []
    assert r_tent_rep.ok is False and r_tent_rep.reason == "target_replaced"
    assert r_tent_rep.commands == 0

    # 2. Same kind tent (kind=50) but different UID 902 -> `uid_mismatch`
    bridge.auto_tick_on_poll = True
    _put_building(mem, 50, owner=2, kind=50, uid=902, state=1)
    r_tent_uid = h.construct_siege([10], 50, target_uid=901, target_kind=50)
    assert bridge.queued_engine_cmds == []
    assert r_tent_uid.ok is False and r_tent_uid.reason == "uid_mismatch"

    # 3. Matching tent (kind=50, uid=901) -> DISPATCHED!
    _put_building(mem, 50, owner=2, kind=50, uid=901, state=1)
    r_tent_ok = h.construct_siege([10], 50, target_uid=901, target_kind=50)
    assert r_tent_ok.ok is True and r_tent_ok.art == 15 and r_tent_ok.uid == 901
    assert bridge.queued_engine_cmds == [
        (16, [r_tent_ok.tribe, 0, 0, 0, 0]),
        (36, [r_tent_ok.tribe, 15, 50, 901, 0]),
    ]
    bridge.complete_tribe([10], r_tent_ok.tribe)

    # --- B. Attack building (art=9) ---
    # 1. Enemy gatehouse slot 55 replaced by woodcutter (kind=3, uid=902)
    bridge.queued_engine_cmds.clear()
    _put_building(mem, 55, owner=3, kind=3, uid=902, state=2)
    r_bld_rep = h.attack_building([15], 55, target_uid=901, target_kind=45)
    assert bridge.queued_engine_cmds == []
    assert r_bld_rep.ok is False and r_bld_rep.reason == "target_replaced"
    assert r_bld_rep.commands == 0

    # 2. Enemy gatehouse slot 55 demolished (state=3 BLS_REMOVE)
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=3)
    r_bld_gone = h.attack_building([15], 55, target_uid=901, target_kind=45)
    assert bridge.queued_engine_cmds == []
    assert r_bld_gone.ok is False and r_bld_gone.reason == "target_gone"

    # 3. Lua aliases `ziel_kennung` and `kennung` also enforce exact UID!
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

    # 4. Matching enemy gatehouse (kind=45, uid=901) -> Catapult dispatches [16, 36, 70] (commands=3)!
    bridge.queued_engine_cmds.clear()
    _put_building(mem, 55, owner=3, kind=45, uid=901, state=2)
    r_bld_ok = h.attack_building([15], 55, target_uid=901, target_kind=45)
    assert r_bld_ok.ok is True and r_bld_ok.art == 9 and r_bld_ok.uid == 901
    assert r_bld_ok.commands == 3
    assert [nr for nr, _ in bridge.queued_engine_cmds] == [16, 36, 70]
    assert bridge.queued_engine_cmds[1][1][:4] == [r_bld_ok.tribe, 9, 55, 901]


def test_p02_delayed_correlation_multi_poll_supersede_and_seat_isolation(tmp_path, monkeypatch):
    """Verify multi-tick polling, superseded order correlation, seat isolation on `dispatchStatus`,
    and strict `ok=False` enforcement when `commands == 0`."""
    mem: dict[int, int] = {
        TICK: 900,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
    }
    lua_guards.populate_row_table(mem)
    _put_unit(mem, 10, owner=2, kind=39, uid=9010)
    _put_wall_tile(mem, 200, 300, logic=0x100, owner_byte=2)  # seat 3 wall

    bridge = _BridgeHarness(tmp_path, monkeypatch, mem)
    bridge.auto_tick_on_poll = False
    h2 = hands.Hands(bridge.send, 2)
    h3 = hands.Hands(bridge.send, 3)

    # 1. Order 1 superseded by Order 2 for same unit -> Order 1 reports `superseded` (`replaced`)!
    first = h2.attack_wall([10], (200, 300), owner=3, correlate=False)
    second = h2.attack_wall([10], (200, 300), owner=3, correlate=False)
    sup = h2.await_dispatch(first.ref)
    assert sup.ok is False and sup.status == "superseded" and sup.reason == "replaced"
    assert sup.commands == 0

    # 2. Multi-poll delayed dispatch: polls 1-2 stay paused (queued), poll 3 unpauses and dispatches!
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

    # 3. Cross-seat isolation: seat 3 MUST NOT read seat 2's dispatch status!
    snooped = h3.dispatch_status(second.ref)
    assert snooped is not None and snooped.ok is False and snooped.status == "unknown"

    # 4. Parser never marks `ok=True` when `commands=0`, even if status says `dispatched`
    bogus = hands.parse_dispatch_results(
        ["[villagestudio]: DISPATCH_RESULT ref=x status=dispatched reason=ok commands=0 tick=905"]
    )
    assert len(bogus) == 1 and bogus[0].ok is False and bool(bogus[0]) is False


# ---------------------------------------------------------------------------
# 3. Astra P1.1a — First-Write `eye.lua` Recovery (`os.rename = nil`)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("prev_fail_mode", ["open", "write"])
def test_p11a_eye_first_write_recovery_when_rename_nil_prev_fails_and_3_out_writes_fail(
    tmp_path, monkeypatch, prev_fail_mode
):
    """Exact Astra P1.1a repro under single-handle in-place writer:
    - `os.rename == nil` on the FIRST tick of a fresh `eye.lua` module (`lastGoodBytes == nil`).
    - Valid pre-existing `eye.json` already exists on disk.
    - 3 consecutive `OUT` writes fail (leaving truncated `"{"`):
      * Call 1 primary write fails (#1), Call 1 rollback write fails (#2)
      * Call 2 primary write fails (#3), Call 2 rollback write SUCCEEDS (#4)
    - Because `lastGoodBytes` seeded `prior_valid` BEFORE `io.open(OUT, "w+b")` truncated `OUT`,
      rollback on Call 2 restores the FULL valid pre-existing snapshot instead of leaving `"{"`
      truncated until Call 3! And Call 3 then writes the fresh tick cleanly."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    out_path = folder / "eye.json"
    prior_valid = '{"tick":42,"view":14,"marker":"preexisting_valid"}'
    out_path.write_text(prior_valid, encoding="utf-8")

    mem: dict[int, int] = {VIEW: MATCH, TICK: 100}
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)
    core.readByte = lambda a: mem.get(a, 0)
    core.readString = lambda a: ""
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        f"""
        local real_open = io.open
        _out_write_failures_left = 3
        _prev_fail_mode = "{prev_fail_mode}"
        _out_write_attempts = 0

        _custom_io = {{
          open = function(path, mode)
            if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b" or mode == "wb") then
              local f, err, code = real_open(path, mode)
              if not f then return f, err, code end
              return {{
                setvbuf = function(_, ...) return f:setvbuf(...) end,
                seek = function(_, ...) return f:seek(...) end,
                write = function(_, s, ...)
                  _out_write_attempts = _out_write_attempts + 1
                  if _out_write_failures_left > 0 then
                    _out_write_failures_left = _out_write_failures_left - 1
                    f:write("{{CORRUPT")
                    f:flush()
                    return nil, "ENOSPC"
                  end
                  return f:write(s, ...)
                end,
                flush = function() return f:flush() end,
                close = function() return f:close() end,
              }}
            end
            return real_open(path, mode)
          end
        }}

        _custom_os = {{
          clock = os.clock,
          remove = os.remove,
          rename = nil,
        }}
        """
    )

    env = lua_guards.make_strict_env(
        lua,
        {
            "core": core,
            "io": lua.globals()._custom_io,
            "os": lua.globals()._custom_os,
        },
    )
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    # Call 1: reads prior_valid -> caches lastGoodBytes ->
    #         OUT write #1 fails ("{CORRUPT"), rollback write #2 fails ("{CORRUPT").
    mod.tick()
    assert lua.globals()._out_write_attempts == 2
    assert lua.globals()._out_write_failures_left == 1
    assert out_path.read_text(encoding="utf-8") == "{CORRUPT"

    # Call 2: OUT primary write #3 fails ("{"), rollback write #4 SUCCEEDS ->
    #         MUST restore full `prior_valid` from cached `lastGoodBytes` IMMEDIATELY!
    mod.tick()
    assert lua.globals()._out_write_attempts == 4
    assert lua.globals()._out_write_failures_left == 0
    assert out_path.read_text(encoding="utf-8") == prior_valid, (
        "Call 2 rollback must restore full pre-existing valid snapshot from lastGoodBytes!"
    )

    # Call 3: OUT primary write #5 succeeds -> persists new tick=100 snapshot cleanly!
    mod.tick()
    snap = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap["tick"] == 100 and snap["view"] == MATCH
    assert not (folder / "eye.json.prev").exists()


def test_p11a_eye_recovers_from_existing_prev_when_out_pretruncated_and_rename_nil(
    tmp_path, monkeypatch
):
    """When a fresh process starts with `os.rename = nil`, `eye.json` already truncated (`{`),
    and a valid `eye.json.prev` on disk, `eye.lua` caches `lastGoodBytes` from `.prev` so
    even if `.prev` later disappears and OUT writes fail, rollback restores the valid snapshot."""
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
    core.readInteger = lambda a: mem.get(a, 0)
    core.readSmallInteger = lambda a: mem.get(a, 0)
    core.readByte = lambda a: mem.get(a, 0)
    core.readString = lambda a: ""
    core.writeInteger = lambda a, v: mem.__setitem__(a, v)

    lua.execute(
        """
        local real_open = io.open
        _out_failures = 3
        _custom_io = {
          open = function(path, mode)
            if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b" or mode == "wb") then
              local f, err, code = real_open(path, mode)
              if not f then return f, err, code end
              return {
                setvbuf = function(_, ...) return f:setvbuf(...) end,
                seek = function(_, ...) return f:seek(...) end,
                write = function(_, s, ...)
                  if _out_failures > 0 then
                    _out_failures = _out_failures - 1
                    f:write("{")
                    f:flush()
                    return nil, "ENOSPC"
                  end
                  return f:write(s, ...)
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
    env = lua_guards.make_strict_env(
        lua,
        {
            "core": core,
            "io": lua.globals()._custom_io,
            "os": lua.globals()._custom_os,
        },
    )
    mod = lua.eval("function(s, e) return assert(load(s, 'eye.lua', 't', e))() end")(
        EYE_LUA.read_text(encoding="utf-8"), env
    )

    # Call 1 loads `prior_prev` into `lastGoodBytes`, then fails write #1 and rollback #2
    mod.tick()
    assert out_path.read_text(encoding="utf-8") == "{"
    # Remove `.prev` from disk BEFORE Call 2 to prove `lastGoodBytes` alone preserves it!
    prev_path.unlink()

    # Call 2 fails primary write #3, then rollback #4 restores `prior_prev` from `lastGoodBytes`!
    mod.tick()
    assert out_path.read_text(encoding="utf-8") == prior_prev

    # Call 3 succeeds cleanly with tick 105
    mod.tick()
    snap = json.loads(out_path.read_text(encoding="utf-8"))
    assert snap["tick"] == 105 and snap["view"] == MATCH


# ---------------------------------------------------------------------------
# 4. End-to-End Runtime `hand_on` (`verb="raze"`) UID Verification in Real Lua
# ---------------------------------------------------------------------------


def _make_runtime_player_with_hands(hands_obj, *, slot: int = 2):
    from ai import run

    notes: list[dict[str, Any]] = []
    p = run.Player(
        lambda _c: [],
        run.building_table(),
        lambda _f: "",
        lambda _m: None,
        slot=slot,
    )
    p.slot = slot
    p.hands = hands_obj
    p.note = lambda kind, tick, **kw: notes.append({"kind": kind, "tick": tick, **kw})
    p.say = lambda *_a, **_kw: None
    p.once = lambda *_a, **_kw: None
    p._seat_telemetry = {"dispatches": 0}
    return p, notes


def test_p0_raze_hand_on_rejects_uid_change_before_hand_on_and_after_enqueue(tmp_path, monkeypatch):
    """End-to-end real Lua/Lupa + `Hands` + `Player.hand_on` verification for `verb='raze'`
    without `target_uid` on the order dict (relying on `self._building_meta`):
      - Case A: Building #55 UID changes 901 -> 902 BEFORE `hand_on`.
      - Case B: Building #55 UID changes 901 -> 902 AFTER enqueue while sitting in `angriffSchlange`
        before Lua executes on `everyTick`.
    In both cases: 0 engine commands emitted, `answer == 'refused'`, `reason == 'uid_mismatch'`,
    dispatch telemetry NOT incremented, and `council.forget([15])` drops the assignment."""
    raze_order = {
        "verb": "raze",
        "mode": "strike",
        "units": [15],
        "building": 55,
        "because": {"reason": "campaign_assault", "place": 3},
    }

    # --- Case A: UID changed 901 -> 902 BEFORE hand_on ---
    mem_a: dict[int, int] = {
        TICK: 800,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
    }
    _put_unit(mem_a, 15, owner=2, kind=39, uid=4015, x=190, y=290)  # Catapult #15
    _put_building(mem_a, 55, owner=3, kind=45, uid=901, state=2)  # Enemy Gatehouse #55
    bridge_a = _BridgeHarness(tmp_path / "case_a", monkeypatch, mem_a)
    h_a = hands.Hands(bridge_a.send, 2)
    p_a, notes_a = _make_runtime_player_with_hands(h_a, slot=2)
    p_a._building_meta = {55: {"uid": 901, "type": 45, "owner": 3}}
    p_a.council.given[15] = ("raze", 55)

    # Replace building #55 UID 901 -> 902 BEFORE hand_on
    _put_building(mem_a, 55, owner=3, kind=45, uid=902, state=2)
    p_a.hand_on(800, [dict(raze_order)], {15: (190, 290)})

    assert bridge_a.queued_engine_cmds == []
    order_notes_a = [n for n in notes_a if n["kind"] == "order"]
    assert len(order_notes_a) == 1 and order_notes_a[0]["answer"] == "refused"
    assert p_a._seat_telemetry["dispatches"] == 0
    assert 15 not in p_a.council.given
    assert p_a._last_dispatch_outcomes[-1]["reason"] == "uid_mismatch"
    assert p_a._last_dispatch_outcomes[-1]["commands"] == 0

    # --- Case B: UID changed 901 -> 902 AFTER enqueue while in angriffSchlange ---
    mem_b: dict[int, int] = {
        TICK: 850,
        PAUSE: 0,
        SLOT_ICH: 2,
        UNITS_STATE: 200,
    }
    _put_unit(mem_b, 15, owner=2, kind=39, uid=4015, x=190, y=290)
    _put_building(mem_b, 55, owner=3, kind=45, uid=901, state=2)
    bridge_b = _BridgeHarness(tmp_path / "case_b", monkeypatch, mem_b)
    bridge_b.auto_tick_on_poll = False
    mutated_after_enqueue = [False]

    def send_mutate_after_enqueue(cmds: list[dict[str, Any]]) -> list[str]:
        if all("dispatchStatus" in c for c in cmds):
            # Step Lua so angriffSchlange executes AFTER the post-enqueue UID mutation!
            bridge_b.step_tick()
            return bridge_b.send(cmds)
        lines = bridge_b.send(cmds)
        if any("angriff" in c for c in cmds) and not mutated_after_enqueue[0]:
            # Enqueue succeeded while UID was still 901; now swap UID -> 902 before Lua runs!
            _put_building(mem_b, 55, owner=3, kind=45, uid=902, state=2)
            mutated_after_enqueue[0] = True
        return lines

    h_b = hands.Hands(send_mutate_after_enqueue, 2)
    p_b, notes_b = _make_runtime_player_with_hands(h_b, slot=2)
    p_b._building_meta = {55: {"uid": 901, "type": 45, "owner": 3}}
    p_b.council.given[15] = ("raze", 55)

    p_b.hand_on(850, [dict(raze_order)], {15: (190, 290)})

    assert mutated_after_enqueue[0] is True
    assert bridge_b.queued_engine_cmds == []
    order_notes_b = [n for n in notes_b if n["kind"] == "order"]
    assert len(order_notes_b) == 1 and order_notes_b[0]["answer"] == "refused"
    assert p_b._seat_telemetry["dispatches"] == 0
    assert 15 not in p_b.council.given
    assert p_b._last_dispatch_outcomes[-1]["reason"] == "uid_mismatch"
    assert p_b._last_dispatch_outcomes[-1]["commands"] == 0

    # --- Positive control: matching live UID 901 dispatches cleanly ---
    _put_building(mem_b, 55, owner=3, kind=45, uid=901, state=2)
    bridge_b.auto_tick_on_poll = True
    p_ok, notes_ok = _make_runtime_player_with_hands(hands.Hands(bridge_b.send, 2), slot=2)
    p_ok._building_meta = {55: {"uid": 901, "type": 45, "owner": 3}}
    p_ok.council.given[15] = ("raze", 55)
    p_ok.hand_on(860, [dict(raze_order)], {15: (190, 290)})

    assert [nr for nr, _ in bridge_b.queued_engine_cmds] == [16, 36, 70]
    assert [n for n in notes_ok if n["kind"] == "order"][0]["answer"] == "queued"
    assert p_ok._seat_telemetry["dispatches"] == 1
    assert 15 in p_ok.council.given
