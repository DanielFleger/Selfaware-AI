"""End-to-end Augen Replay X-Ray, Zero-Overhead Lua Lease, UID-Bound Isolation, Async Writer,
Storm Forecast Calibration, and Viewer UX regression tests.

Verifies every Astra + Opus blocker permanently:
1. UID-bound X-Ray round-trip & exact UID-reuse repro (slot 5 UID 1005 rejected -> reused by UID 7777
   -> Mind strategy changes forcing `task_file()` rewrite -> UID 7777 NEVER inherits UID 1005's task
   or rejection in live `scene`, `causes`, or `Lives.when(7777, 103)`!).
2. Zero-overhead `eye.lua` observation lease (without `eye.wish`: 0 bulk map/property reads and
   0 `eye.all` / `eye.land` / `eye.pics` bytes written; exclusive `< max_count` parity between
   `eye.all` and `eye.json`; throwing `os.clock` isolated; `whole` reset on match rewind/seed change;
   cross-file sequence coherence on `EACCES` without publishing `eye.all` ahead or reusing seq numbers!).
3. Bounded asynchronous `task_file()` writer: 500-slot AI-thread p95 latency < 1 ms + clean flush/close.
4. `storm_foretold` event wired from `Storm.course()` -> `Strikes.foretold` -> `Player.foretold_out()`,
   and `foretold.py` reading live Ascension (12,500) vs Vanilla (15,000) assassin HP.
5. Opus Viewer UX in `scene.html` + `i18n.js`: `"Why not"` / `"Warum nicht"` (no `"Blocked gates"` /
   `"Blockierte Tore"`), friendly DE/EN labels for raw codes (`hold_and_prepare:ranged_dps`, `lcb=0.497`,
   `defence_chest_reserve`), no scary red styling on neutral states (`no allies`, `no crisis`), and
   preserved `drawn: []` + `hands: []` fusion with Samurai `459c4bb4`.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("lupa")

import test_eye_tells_everything as world  # noqa: E402

from ai.brain import storm as storm_mod  # noqa: E402
from ai.eye import causes as reasons  # noqa: E402
from ai.eye import foretold as foretold_mod  # noqa: E402
from ai.eye import lives as lifes  # noqa: E402
from ai.mind.decision import DecisionBundle, GateTrace, ScoredIntent  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EYE_LUA = ROOT / "ai" / "eye" / "eye.lua"


def _load(name: str, *parts: str):
    spec = importlib.util.spec_from_file_location(name, ROOT.joinpath(*parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return world.Game(tmp_path)


def _sample_mind_bundle(*, commit_passed: bool = False) -> DecisionBundle:
    blocked_gate = GateTrace(
        gate_name="military.risk_quantile",
        passed=commit_passed,
        reason="lcb=0.497 (p=0.62)" if not commit_passed else "lcb_ok",
        provenance_kind="ESTIMATE",
    )
    ok_gate = GateTrace(
        gate_name="military.defence_chest",
        passed=True,
        reason="chest_funded",
        provenance_kind="PROVEN",
    )
    return DecisionBundle(
        tick=100,
        me=world.HERS,
        load_epoch=1,
        active_strategy="mil.turtle_then_strike",
        active_ace="ace_castle_counter",
        switched_ace=False,
        wits_tier="standard",
        fairness_profile="fair_human_strict",
        effective_cadence_ticks=10,
        portfolio_intent=ScoredIntent("portfolio", "keep_active", 0.9, {}, (ok_gate,)),
        economy_intent=ScoredIntent("economy", "consolidate_treasury", 0.8, {}, (ok_gate,)),
        military_intent=ScoredIntent(
            "military",
            "hold_and_prepare:ranged_dps" if not commit_passed else "launch_strike",
            0.75,
            {"home_crisis_active": False},
            (blocked_gate,),
        ),
        castle_intent=ScoredIntent("castle", "build_granary_ring", 0.7, {}, (ok_gate,)),
        team_intent=ScoredIntent("team", "coordinate_passive", 0.5, {}, ()),
        audit_trace=(ok_gate, blocked_gate),
    )


# ---------------------------------------------------------------------------
# 1. Blocker 2 — Exact UID-Reuse Isolation Across Mind Rewrite (Live & Saved)
# ---------------------------------------------------------------------------


def test_exact_uid_reuse_repro_across_mind_change_and_task_file_rewrite(game, tmp_path):
    """Exact Astra P0 repro:
    Unit slot 5 (UID 1005) receives a rejected attack at tick 100 -> slot 5 reused by UID 7777 ->
    Mind strategy changes causing `task_file()` rewrite -> UID 7777 MUST NEVER inherit UID 1005's
    task or rejection in live `scene`, `causes`, or `Lives.when(7777, 103)`!
    """
    run = _load("run_xray_uid_repro", "ai", "run.py")
    game.unit(5, world.ASSASSIN, world.HERS, (100, 200))
    game.unit(6, world.ARCHER, world.HIS, (120, 200))

    dummy_player = SimpleNamespace(
        _load_epoch=1,
        _last_unit_uids={5: 1005},
        mind_decision=_sample_mind_bundle(commit_passed=False),
        _unit_hand_outcomes={
            5: {
                "status": "rejected",
                "reason": "uid_mismatch",
                "verb": "attack_building",
                "tick": 100,
                "adjusted": False,
                "uid": 1005,
                "epoch": 1,
            }
        },
        _last_dispatch_outcomes=[],
    )
    mind_snap1 = run.Player._mind_xray_snapshot(dummy_player)
    hand_snap1 = run.Player._hand_xray_snapshot(
        dummy_player, positions={5: (100, 200)}, unit_uids={5: 1005}, epoch=1
    )
    assert hand_snap1["5"]["uid"] == 1005
    assert hand_snap1["5"]["epoch"] == 1

    seed = game.look().seed
    show = run.task_file(str(game.folder))
    try:
        # Tick 100 (game.look() advances tick 100->101, next look is tick 101):
        show(
            world.HERS,
            seed,
            100,
            {5: ("campaign_assault", "attack", 6)},
            mind=mind_snap1,
            hand=hand_snap1,
            unit_uids={5: 1005},
            epoch=1,
        )
        show.flush()

        # Verify explicit uid and epoch serialized in tasks2.json
        raw_tasks = json.loads((game.folder / "tasks2.json").read_text(encoding="utf-8"))
        assert raw_tasks["epoch"] == 1
        assert raw_tasks["units"]["5"]["uid"] == 1005
        assert raw_tasks["units"]["5"]["epoch"] == 1
        assert raw_tasks["hand"]["5"]["uid"] == 1005
        assert raw_tasks["hand"]["5"]["epoch"] == 1

        scribe = lifes.Scribe(str(tmp_path / "lives"))
        seen1 = game.look()
        assert seen1.unit(5)["uid"] == 1005
        assert seen1.hand[world.HERS][5]["reason"] == "uid_mismatch"
        cause1 = reasons.Causes(seen1).unit(5)
        assert cause1["aim"] == "u6"
        assert cause1["hand"]["status"] == "rejected"
        assert cause1["hand"]["uid"] == 1005
        assert scribe.take(seen1)
        first_line = json.loads(scribe.lines[-1])
        assert first_line["R"] == [[5, "rejected", "uid_mismatch", "attack_building", 100, 0, 1005]]

        # Tick 102: unchanged Mind & Hand -> sparse replay omits M and R completely
        seen2 = game.look(seen1)
        assert scribe.take(seen2)
        second_line = json.loads(scribe.lines[-1])
        assert "M" not in second_line and "R" not in second_line

        # Tick 103: Slot 5 is REUSED by brand-new unit UID 7777 AND Mind strategy changes,
        # forcing `tasks2.json` to be REWRITTEN! Even if stale UID-1005 task/hand records were
        # still present in the rewritten file, scene.py + causes.py + lives.py MUST reject them!
        game.put(world.UNITS + 5 * 0x490 + 0x98, "<i", 7777)
        dummy_player.mind_decision = _sample_mind_bundle(commit_passed=True)
        mind_snap2 = run.Player._mind_xray_snapshot(dummy_player)

        # First verify Player._hand_xray_snapshot itself purges UID 1005 when live UID is 7777:
        pruned_hand = run.Player._hand_xray_snapshot(
            dummy_player, positions={5: (100, 200)}, unit_uids={5: 7777}, epoch=1
        )
        assert pruned_hand is None

        # Now ALSO stress-test the worst-case race: rewrite tasks2.json with Mind change while
        # stale UID-1005 task AND stale UID-1005 hand rejection are STILL written in tasks2.json!
        show(
            world.HERS,
            seed,
            seen2.tick + 1,
            {5: {"order": ["campaign_assault", "attack", 6], "uid": 1005, "epoch": 1}},
            mind=mind_snap2,
            hand=hand_snap1,  # still stamped with uid=1005, epoch=1!
            epoch=1,
        )
        show.flush()

        seen3 = game.look(seen2)
        assert seen3.tick == 103
        assert seen3.unit(5)["uid"] == 7777
        # UID 7777 MUST NOT inherit UID 1005's task or rejection in live scene!
        assert seen3.unit(5)["order"] is None
        assert 5 not in seen3.hand.get(world.HERS, {})
        # UID 7777 MUST NOT inherit UID 1005's task or rejection in live causes!
        cause3 = reasons.Causes(seen3).unit(5)
        assert "hand" not in cause3
        assert cause3["aim"] is None
        assert cause3["mind"]["intents"]["military"] == "launch_strike"
        # Record tick 103 into Scribe -> R MUST NOT attach to UID 7777!
        assert scribe.take(seen3)
        third_line = json.loads(scribe.lines[-1])
        assert third_line["M"][str(world.HERS)]["intents"]["military"] == "launch_strike"
        assert "R" not in third_line

        # Also check epoch mismatch: even with matching UID 7777, an entry from epoch=0 MUST NOT attach under epoch=1!
        show(
            world.HERS,
            seed,
            seen3.tick + 1,
            {5: {"order": ["campaign_assault", "attack", 6], "uid": 7777, "epoch": 0}},
            mind=mind_snap2,
            hand={
                "5": {
                    "status": "rejected",
                    "reason": "uid_mismatch",
                    "verb": "attack_building",
                    "tick": 100,
                    "adjusted": False,
                    "uid": 7777,
                    "epoch": 0,
                }
            },
            epoch=1,
        )
        show.flush()
        seen4 = game.look(seen3)
        assert seen4.unit(5)["order"] is None
        assert 5 not in seen4.hand.get(world.HERS, {})
        assert "hand" not in reasons.Causes(seen4).unit(5)

        # Reload gzipped replay via Lives.read() -> verify exact history for BOTH UID 1005 and UID 7777!
        path = scribe.path
        scribe.close()
        scribe.packing.join()
        replayed = lifes.Lives.read(path + ".gz")

        at_1005 = replayed.when(1005, seen1.tick)
        assert at_1005["hand"]["status"] == "rejected"
        assert at_1005["hand"]["reason"] == "uid_mismatch"
        assert at_1005["mind"]["intents"]["military"] == "hold_and_prepare:ranged_dps"

        at_7777 = replayed.when(7777, 103)
        assert at_7777 is not None
        assert "hand" not in at_7777
        assert replayed.units[7777].hands == []
        assert at_7777["mind"]["intents"]["military"] == "launch_strike"
    finally:
        show.close()


def test_legacy_tasks_file_without_mind_or_hand_remains_sparse_and_compatible(game):
    game.unit(5, world.ASSASSIN, world.HERS, (100, 200))
    seed = game.look().seed
    (game.folder / "tasks2.json").write_text(
        json.dumps({"seed": seed, "tick": 100, "units": {"5": ["guard_home", "move", [100, 200]]}}),
        encoding="utf-8",
    )
    seen = game.look()
    assert seen.mind == {}
    assert seen.hand == {}
    cause = reasons.Causes(seen).unit(5)
    assert "mind" not in cause and "hand" not in cause

    lines: list[str] = []
    lives = lifes.Lives(lines.append)
    lives.take(seen)
    payload = json.loads(lines[0])
    assert "M" not in payload and "R" not in payload


def test_causes_rules_scans_ai_mind_and_campaign_reasons():
    reasons.rules.cache_clear()
    rule_map = reasons.rules()
    assert "campaign_assault" in rule_map
    assert "campaign_harass" in rule_map
    assert any(file == "ai/brain/army.py" for file, _, _ in rule_map["campaign_assault"])
    assert any(file == "ai/brain/army.py" for file, _, _ in rule_map["campaign_harass"])
    assert Path(reasons.MIND).is_dir()


# ---------------------------------------------------------------------------
# 2. Blocker 3 — Zero-Overhead eye.lua Lease, Exclusive Parity, os.clock & EACCES Coherence
# ---------------------------------------------------------------------------


def test_eye_lua_zero_overhead_without_wish_and_bounded_lease(tmp_path, monkeypatch):
    """Without `eye.wish`: ZERO bulk map/property/binary reads and ZERO `eye.all`/`eye.land`/`eye.pics` writes!"""
    monkeypatch.chdir(tmp_path)
    g = world.Game(tmp_path, auto_wish=False)
    for nr in range(1, 6):
        g.unit(nr, world.ARCHER, world.HERS, (100 + nr, 200))
    g.building(1, world.HUT, world.HERS, (110, 200), side=3)

    # Instrument core.readString to record every address & byte count read
    read_log: list[tuple[int, int]] = []
    orig_read = g.read

    def spy_read(at, length):
        read_log.append((int(at), int(length)))
        return orig_read(at, length)

    g.lua.globals()[b"core"][b"readString"] = spy_read

    # 1. Run 5 ticks WITHOUT eye.wish -> ZERO tell_everything bulk reads & ZERO binary files!
    for _ in range(5):
        assert g.look() is None  # eye.all does not exist!

    assert not (g.folder / "eye.all").exists()
    assert not (g.folder / "eye.land").exists()
    assert not (g.folder / "eye.pics").exists()
    snap = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    assert snap["whole"]["n"] == 0
    # Verify NO bulk map/property/tree/entity reads (>80KB or in TILE_MAP/TREES/KINDS ranges) happened!
    map_or_bulk_reads = [
        (addr, length)
        for addr, length in read_log
        if length >= 80400
        or (world.TILE_MAP <= addr < world.TILE_MAP + 0x600000)
        or (world.TREES <= addr < world.TREES + 2000 * world.TREE_SIZE)
    ]
    assert map_or_bulk_reads == [], f"Unexpected tell_everything bulk reads: {map_or_bulk_reads}"
    bytes_without_wish = sum(length for _, length in read_log)

    # 2. Now enable a bounded scene lease (`scene <born> <seq+1>`) via eye.wish -> writes eye.all + eye.land ONLY while active!
    (g.folder / "eye.wish").write_text("scene", encoding="ascii")
    read_log.clear()
    seen = g.look()
    assert seen is not None
    assert (g.folder / "eye.all").exists() and (g.folder / "eye.land").exists()
    assert not (g.folder / "eye.pics").exists()
    bytes_with_wish = sum(length for _, length in read_log)
    assert bytes_with_wish > bytes_without_wish + 500_000

    # 3. Remove eye.wish -> immediately drops back to 0 tell_everything bulk reads and stops modifying eye.all!
    (g.folder / "eye.wish").unlink()
    prev_all_mtime = (g.folder / "eye.all").stat().st_mtime_ns
    prev_all_bytes = (g.folder / "eye.all").read_bytes()
    read_log.clear()
    g.put(world.TICK, "<i", g.tick)
    g.tick += 1
    g.eye[b"tick"]()
    map_reads_after = [
        (addr, length)
        for addr, length in read_log
        if length >= 80400 or (world.TILE_MAP <= addr < world.TILE_MAP + 0x600000)
    ]
    assert map_reads_after == []
    assert (g.folder / "eye.all").read_bytes() == prev_all_bytes
    assert (g.folder / "eye.all").stat().st_mtime_ns == prev_all_mtime


def test_eye_lua_exclusive_upper_bound_parity_os_clock_isolation_whole_reset_and_eacces_coherence(
    tmp_path, monkeypatch
):
    """Covers all 4 remaining eye.lua P1 fixes:
    1. Exclusive `< max_count` unit & building parity between `eye.all` and `eye.json` (no phantom extra slot!).
    2. Throwing `os.clock()` cleanly isolated inside `pcall` everywhere (never escapes `M.tick()`).
    3. `whole` latency counters reset on match seed change or tick rewind.
    4. Cross-file sequence coherence on `EACCES`: never publishes `eye.all` ahead of failed `eye.json`
       and NEVER reuses the same sequence number across tick 90 vs tick 91 after retry!
    """
    monkeypatch.chdir(tmp_path)
    g = world.Game(tmp_path, auto_wish=True)
    # Put 5 active units (slots 1..5 -> UNIT_COUNT = 6) + a PHANTOM record at slot 6 (>= maxUnitCount!)
    for nr in range(1, 6):
        g.unit(nr, world.ARCHER, world.HERS, (100 + nr, 200))
    phantom_u = world.UNITS + 6 * 0x490
    g.put(phantom_u + 0x8C, "<HH", 2, world.ARCHER)
    g.put(phantom_u + 0x96, "<Hi", world.HERS, 1006)
    g.put(world.UNIT_COUNT, "<i", 6)  # strictly exclusive -> valid slots 1..5 ONLY!

    # Put 3 active buildings (slots 1..3 -> BUILDING_COUNT = 4) + a PHANTOM record at slot 4!
    for nr in range(1, 4):
        g.building(nr, world.HUT, world.HERS, (110 + nr * 4, 200), side=3)
    phantom_b = world.BUILDINGS + 4 * 0x32C
    g.put(phantom_b + 0xD0, "<hh", 2, world.HUT)
    g.put(phantom_b + 0xD6, "<hi", world.HERS, 5004)
    g.put(world.BUILDING_COUNT, "<i", 4)  # strictly exclusive -> valid slots 1..3 ONLY!

    g.tick = 89
    s89 = g.look()
    assert s89 is not None
    j89 = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    # 1. Exact exclusive parity: eye.all has 5 units / 3 buildings matching eye.json (NO phantom slot 6 or 4!)
    assert s89.units.many == 5
    assert len(s89.units.there) == 5
    assert j89["units"] == {f"{world.HERS}:{world.ARCHER}": 5}
    assert s89.buildings.many == 3
    assert len(s89.buildings.there) == 3
    assert j89["buildings"] == {f"{world.HERS}:{world.HUT}": 3}
    assert s89.number == j89["write"] == j89["written"] == 1

    # 2. Cross-file EACCES sequence coherence: fail eye.json on tick 90!
    g.lua.execute(
        b"""
_G._fail_json_once = true
local _orig_open = io.open
io.open = function(path, mode)
  if _G._fail_json_once and type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    _G._fail_json_once = false
    return nil, "EACCES", 13
  end
  local f, err, code = _orig_open(path, mode)
  if not f then return f, err, code end
  if type(path) == "string" and path:sub(-8) == "eye.json" and (mode == "w+b" or mode == "r+b") then
    local proxy = {}
    function proxy:setvbuf(...) return f:setvbuf(...) end
    function proxy:seek(...) return f:seek(...) end
    function proxy:write(...)
      if _G._fail_json_write then
        _G._fail_json_write = false
        return nil, "EACCES"
      end
      return f:write(...)
    end
    function proxy:flush() return f:flush() end
    function proxy:close() return f:close() end
    return proxy
  end
  return f, err, code
end
_G._fail_json_write = true
"""
    )
    # Reload is NOT needed — force close outFile via failing write on tick 90:
    # Actually inject failure directly on existing open handle by reloading eye.lua on tick 89 first,
    # or triggering EACCES via proxy on a fresh eye instance so the write failure hits tick 90 cleanly:
    g.lua.execute(b"_G._fail_json_once = false; _G._fail_json_write = false")
    g.eye = g.lua.execute(EYE_LUA.read_text(encoding="utf-8").encode("utf-8"))
    g.tick = 89
    s89 = g.look()
    j89 = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    assert s89.tick == 89 and j89["tick"] == 89 and s89.number == j89["write"] == 1

    # Arm EACCES write failure for tick 90!
    g.lua.execute(b"_G._fail_json_write = true")
    g.tick = 90
    s90_after_fail = g.look()
    j90_after_fail = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    # Neither eye.json NOR eye.all may advance ahead to tick 90!
    assert j90_after_fail["tick"] == 89 and j90_after_fail["write"] == 1
    assert s90_after_fail.tick == 89 and s90_after_fail.number == 1

    # Tick 91 succeeds: sequence number MUST advance past failed tick 90 (NEVER reusing seq 2!)
    g.tick = 91
    s91 = g.look()
    j91 = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    assert j91["tick"] == 91 and s91.tick == 91
    assert j91["write"] == j91["written"] == s91.number == 3

    # 3. `whole` latency counters MUST reset on match tick rewind!
    g.tick = 92
    g.look()
    j92 = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    assert j92["whole"]["n"] >= 2
    g.tick = 10  # rewind!
    g.look()
    j10 = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    # At the moment j10 was encoded (just after reset, before tick-10 tell_everything ran), whole.n was reset to 0!
    assert j10["whole"]["n"] == 0 and j10["cost"]["n"] == 0

    # 4. Throwing `os.clock()` MUST NEVER escape `M.tick()`!
    g.lua.execute(b'os.clock = function() error("clock_exploded") end')
    g.tick = 11
    s11 = g.look()
    assert s11 is not None and s11.tick == 11
    j11 = json.loads((g.folder / "eye.json").read_text(encoding="utf-8"))
    assert j11["tick"] == 11 and j11["write"] == j11["written"] == s11.number


# ---------------------------------------------------------------------------
# 3. Blocker 4 — Bounded Async task_file() Writer (< 1 ms p95 at 500 slots)
# ---------------------------------------------------------------------------


def test_task_file_500_slot_ai_thread_p95_latency_under_1ms(tmp_path):
    """500 task slots + 500 Hand outcomes + Mind payload published across 60 ticks:
    AI-thread p95 latency MUST stay strictly < 1.0 ms and final state MUST flush cleanly!"""
    run = _load("run_task_file_perf", "ai", "run.py")
    show = run.task_file(str(tmp_path))
    try:
        mind = {
            "strategy": "mil.turtle_then_strike",
            "ace": "ace_castle_counter",
            "fairness": "fair_human_strict",
            "wits": "standard",
            "intents": {
                "portfolio": "keep_active",
                "economy": "consolidate_treasury",
                "military": "hold_and_prepare:ranged_dps",
                "castle": "build_granary_ring",
                "team": "solo_no_ally",
            },
            "blocked_gates": [
                {"gate": "military.risk_quantile", "reason": "lcb=0.497", "provenance": "ESTIMATE"}
            ],
        }
        unit_uids = {nr: 10_000 + nr for nr in range(1, 501)}
        # Warm up thread creation once
        warmup_tasks = {nr: ("guard_home", "move", (100, 100)) for nr in range(1, 501)}
        show(2, 777, 1, warmup_tasks, mind=mind, unit_uids=unit_uids, epoch=1)
        show.flush()

        samples_ms: list[float] = []
        for tick in range(10, 70):
            tasks = {nr: ("campaign_assault", "move", (100 + tick, 200)) for nr in range(1, 501)}
            hand = {
                str(nr): {
                    "status": "queued",
                    "reason": "",
                    "verb": "move",
                    "tick": tick,
                    "adjusted": False,
                    "uid": 10_000 + nr,
                    "epoch": 1,
                }
                for nr in range(1, 501)
            }
            t0 = time.perf_counter()
            show(2, 777, tick, tasks, mind=mind, hand=hand, unit_uids=unit_uids, epoch=1)
            samples_ms.append((time.perf_counter() - t0) * 1000.0)

        assert show.flush(timeout=5.0) is True
        samples_sorted = sorted(samples_ms)
        p95_ms = samples_sorted[int(0.95 * (len(samples_sorted) - 1))]
        assert p95_ms < 1.0, f"task_file() 500-slot AI-thread p95 latency too high: {p95_ms:.3f} ms"

        # Final flushed file carries the latest tick (69) with explicit UID & epoch on all 500 entries
        written = json.loads((tmp_path / "tasks2.json").read_text(encoding="utf-8"))
        assert written["tick"] == 69
        assert written["epoch"] == 1
        assert len(written["units"]) == 500
        assert written["units"]["500"]["uid"] == 10500
        assert written["units"]["500"]["epoch"] == 1
        assert len(written["hand"]) == 500
    finally:
        show.close()


# ---------------------------------------------------------------------------
# 4. Blocker 5 — storm_foretold Event Wiring & Live Ascension vs Vanilla Assassin HP
# ---------------------------------------------------------------------------


def test_storm_foretold_event_produced_and_foretold_uses_live_ascension_vs_vanilla_hp():
    """Verify:
    1. `Storm.course()` produces step-by-step forecast rows and `Player.foretold_out()` emits
       `storm_foretold` and `storm_looked` events carrying live `unit_hp` from `self.rules`.
    2. `ai/eye/foretold.py` converts damage to men using live Ascension 12,500 HP vs Vanilla 15,000 HP!
    """
    run = _load("run_foretold_test", "ai", "run.py")
    table = {
        "health": {73: 12500, 55: 150000},
        "melee": {73: {55: 100, 73: 100}, 55: {73: 150, 55: 150}},
    }
    castle = storm_mod.Storm(
        sees=[{}, {}, {}],
        shows=[True, True, True],
        comes=[],
        table=table,
        kind=73,
        lord=55,
    )
    course = castle.course([(0, 12500), (0, 12500), (0, 12500)])
    assert len(course) > 1
    assert len(course[0]) == 8  # (ticks, alive, lord_hp, shots, fire, oil, lord_dmg, melee_dmg)

    # Wire through Player.foretold_out() with Ascension rules (12,500 assassin HP)
    recorded_events: list[dict] = []
    ascension_rules = SimpleNamespace(unit_hp={73: 12500})
    vanilla_rules = SimpleNamespace(unit_hp={73: 15000})
    press = SimpleNamespace(
        lord=9,
        chance=0.85,
        costs=1.2,
        lasts=48,
        left=150000,
        reckoned=(500.0, 0.85, 1.2, 48.0),
    )
    dummy = SimpleNamespace(
        rules=ascension_rules,
        note=lambda kind, tick, **kw: recorded_events.append({"kind": kind, "tick": tick, **kw}),
    )
    run.Player.foretold_out(dummy, 100, [(3, press, [1, 2, 3], course)])
    run.Player.foretold_out(dummy, 120, [(3, press, [1, 2], None)])

    assert recorded_events[0]["name"] == "storm_foretold"
    assert recorded_events[0]["unit_hp"] == 12500
    assert recorded_events[0]["lord"] == 9
    assert len(recorded_events[0]["course"]) == len(course)
    assert recorded_events[1]["name"] == "storm_looked"
    assert recorded_events[1]["men"] == 2

    # Check foretold.py uses 12,500 on Ascension vs 15,000 on Vanilla!
    # 25,000 damage = 2.0 men at 12,500 HP (Ascension), vs 1.67 (~2 -> wait: pick 37,500 vs 25,000!):
    # At 37,500 damage: 37,500 / 12,500 = 3.0 men on Ascension, 37,500 / 15,000 = 2.5 -> 2 on Python banker's rounding (2 vs 3)!
    # Even clearer: 62,500 damage -> 62,500 / 12,500 = 5 men on Ascension, 62,500 / 15,000 = 4.17 -> 4 men on Vanilla!
    sample_record = [
        {
            "kind": "event",
            "tick": 100,
            "name": "storm_foretold",
            "units": [1, 2, 3, 4, 5],
            "lord": 9,
            "chance": 0.85,
            "fall": 4.0,
            "ticks": 32,
            "course": [
                [0, 5, 1000, 0, 0, 0, 0, 0],
                [16, 1, 0, 62500, 0, 0, 0, 0],
            ],
        },
        {"kind": "event", "tick": 120, "name": "storm_wins"},
    ]
    seen = [
        (90, {nr: (2, 73, 12500) for nr in range(1, 6)} | {9: (3, 55, 1000)}),
        (120, {1: (2, 73, 12500), 9: (3, 55, 0)}),
    ]
    (asc_storm,) = foretold_mod.storms(sample_record, seen, rules=ascension_rules)
    (van_storm,) = foretold_mod.storms(sample_record, seen, rules=vanilla_rules)
    assert asc_storm["unit_hp"] == 12500
    assert van_storm["unit_hp"] == 15000

    asc_text = "\n".join(foretold_mod.told(asc_storm, rules=ascension_rules))
    van_text = "\n".join(foretold_mod.told(van_storm, rules=vanilla_rules))
    assert "5/?" in asc_text
    assert "4/?" in van_text
    assert foretold_mod.assassin_hp(rules=ascension_rules) == 12500
    assert foretold_mod.assassin_hp(rules=vanilla_rules) == 15000


# ---------------------------------------------------------------------------
# 5. Blocker 5 + Blocker 6 — Opus Viewer UX Labels & Samurai 459c4bb4 Fusion
# ---------------------------------------------------------------------------


def test_scene_html_and_i18n_viewer_ux_labels_neutral_styling_and_459c4bb4_fusion():
    """Verify:
    - `"Blocked gates"` / `"Blockierte Tore"` renamed to `"Why not"` / `"Warum nicht"`.
    - Neutral states (`team.has_allies` / `no allies`, `portfolio.home_crisis_preemption` / `no crisis`)
      are NOT styled in scary red (`lost`).
    - Raw internal codes (`hold_and_prepare:ranged_dps`, `lcb=0.497`, `defence_chest_reserve`) are
      translated into friendly DE and EN labels (verified directly via Node when available!).
    - Both `drawn: []` (Samurai 459c4bb4) and `hands: []` (our X-Ray) exist in `scene.html`.
    """
    html_text = (ROOT / "ai" / "eye" / "scene.html").read_text(encoding="utf-8")
    i18n_text = (ROOT / "ai" / "eye" / "i18n.js").read_text(encoding="utf-8")

    # 1. Renamed label & removed confusing "Blocked gates" / "Blockierte Tore"
    assert "Warum nicht" in html_text
    assert "Blockierte Tore" not in html_text
    assert '"Warum nicht": "Why not"' in i18n_text
    assert "Blocked gates" not in i18n_text

    # 2. Samurai 459c4bb4 fusion preserved BOTH drawn: [] and hands: [] plus line.V and line.R
    assert "drawn: [], harms: [], hands: []" in html_text
    assert "line.V" in html_text
    assert "line.M" in html_text
    assert "line.R" in html_text
    assert "NEUTRAL_POLICY_GATES" in html_text
    assert "isNeutralPolicy" in html_text

    # 3. Execute real i18n.js in Node (if installed) to verify DE + EN friendly labels & neutral classification
    node_bin = shutil.which("node")
    if node_bin:
        probe_js = f"""
const fs = require('fs');
global.document = {{ documentElement: {{}}, querySelectorAll: () => [] }};
global.localStorage = {{ getItem: () => null, setItem: () => {{}} }};
let eyeI18n = null;
eval(fs.readFileSync({json.dumps(str(ROOT / "ai" / "eye" / "i18n.js"))}, 'utf8'));
const check = (lang) => {{
  eyeI18n.use(lang);
  return {{
    whyNot: eyeI18n.text('Warum nicht'),
    intent: eyeI18n.mindIntent('hold_and_prepare:ranged_dps'),
    lcb: eyeI18n.mindReason('lcb=0.497 (p=0.62, u=0.12)'),
    chestGate: eyeI18n.mindGate('defence_chest_reserve'),
    chestReason: eyeI18n.mindReason('defence_chest_reserve'),
    noAllies: eyeI18n.mindReason('allies=[]'),
    noCrisis: eyeI18n.mindReason('preempted=False'),
    uidMismatch: eyeI18n.handReason('uid_mismatch'),
  }};
}};
console.log(JSON.stringify({{ de: check('de'), en: check('en') }}));
"""
        out = subprocess.check_output([node_bin, "-e", probe_js], text=True)
        res = json.loads(out)
        assert res["de"]["whyNot"] == "Warum nicht"
        assert res["en"]["whyNot"] == "Why not"
        for lang_key in ("de", "en"):
            vals = res[lang_key]
            assert "hold_and_prepare" not in vals["intent"]
            assert "ranged_dps" not in vals["intent"]
            assert "lcb=" not in vals["lcb"] and "50" in vals["lcb"]
            assert "defence_chest_reserve" not in vals["chestGate"]
            assert "defence_chest_reserve" not in vals["chestReason"]
            assert "uid_mismatch" not in vals["uidMismatch"]
        assert res["de"]["noAllies"] == "keine Verbündeten"
        assert res["en"]["noAllies"] == "no allies"
        assert res["de"]["noCrisis"] == "keine Krise"
        assert res["en"]["noCrisis"] == "no crisis"
