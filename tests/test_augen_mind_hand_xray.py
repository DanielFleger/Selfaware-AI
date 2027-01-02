"""End-to-end Augen Replay X-Ray tests for Declarative Mind intents + Hand dispatch/refusals.

Verifies:
1. `ai/run.py:task_file()` writes backward-compatible `tasks<place>.json` with optional `mind` & `hand`.
2. `ai/eye/scene.py` reads `mind` and UID-filtered `hand` without breaking legacy task files.
3. `ai/eye/causes.py` scans `ai/mind/*.py` alongside `ai/brain/*.py` & `ai/run.py`, and attaches optional
   `mind` and `hand` payloads on `Causes.unit(nr)` while keeping core keys intact.
4. `ai/eye/lives.py` emits sparse `M` (seat Mind changes) and `R` (unit Hand changes) keys only when
   changed, round-tripping through `Scribe` + `Lives.read()` gzip replay files.
5. UID-reuse isolation prevents a newly spawned unit on a recycled slot from inheriting an old refusal.
6. `Player.hold_gate()` dispatches `hands.gate_open_close(..., hands.GATE_OPEN, uid=...)` when outgoing
   strikers outnumber nearby enemies, and strictly refuses to open the gate during `home_crisis_active`.
7. `ai/eye/scene.html` and `ai/eye/i18n.js` include DE + EN Mind/Hand X-Ray UI rendering hooks.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("lupa")

import test_eye_tells_everything as world  # noqa: E402

from ai.eye import causes as reasons  # noqa: E402
from ai.eye import lives as lifes  # noqa: E402
from ai.mind.decision import DecisionBundle, GateTrace, ScoredIntent  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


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
        gate_name="risk_quantile_commit",
        passed=commit_passed,
        reason="lcb_below_launch_floor" if not commit_passed else "lcb_ok",
        provenance_kind="ESTIMATE",
    )
    ok_gate = GateTrace(
        gate_name="defence_chest_met",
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
            "hold_and_build" if not commit_passed else "launch_strike",
            0.75,
            {"home_crisis_active": False},
            (blocked_gate,),
        ),
        castle_intent=ScoredIntent("castle", "build_granary_ring", 0.7, {}, (ok_gate,)),
        team_intent=ScoredIntent("team", "coordinate_passive", 0.5, {}, ()),
        audit_trace=(ok_gate, blocked_gate),
    )


def test_end_to_end_mind_and_hand_xray_round_trip_and_uid_reuse_isolation(game, tmp_path):
    run = _load("run_xray_roundtrip", "ai", "run.py")
    game.unit(5, world.ASSASSIN, world.HERS, (100, 200))
    game.unit(6, world.ARCHER, world.HIS, (120, 200))

    # Build real Mind snapshot via Player._mind_xray_snapshot()
    dummy_player = SimpleNamespace(
        mind_decision=_sample_mind_bundle(commit_passed=False),
        _unit_hand_outcomes={
            5: {
                "status": "rejected",
                "reason": "uid_mismatch",
                "verb": "attack_building",
                "tick": 100,
                "adjusted": False,
            }
        },
        _last_dispatch_outcomes=[],
    )
    mind_snap = run.Player._mind_xray_snapshot(dummy_player)
    hand_snap = run.Player._hand_xray_snapshot(dummy_player, positions={5: (100, 200)})

    assert mind_snap["strategy"] == "mil.turtle_then_strike"
    assert mind_snap["ace"] == "ace_castle_counter"
    assert mind_snap["fairness"] == "fair_human_strict"
    assert mind_snap["intents"]["military"] == "hold_and_build"
    assert mind_snap["blocked_gates"] == [
        {
            "gate": "risk_quantile_commit",
            "reason": "lcb_below_launch_floor",
            "provenance": "ESTIMATE",
        }
    ]
    assert hand_snap == {
        "5": {
            "status": "rejected",
            "reason": "uid_mismatch",
            "verb": "attack_building",
            "tick": 100,
            "adjusted": False,
        }
    }

    seed = game.look().seed
    show = run.task_file(str(game.folder))
    show(
        world.HERS,
        seed,
        100,
        {5: ("campaign_assault", "attack", 6)},
        mind=mind_snap,
        hand=hand_snap,
    )

    # Tick 1: scene.py -> causes.py -> lives.py (Scribe)
    scribe = lifes.Scribe(str(tmp_path / "lives"))
    seen1 = game.look()
    assert seen1.mind[world.HERS]["strategy"] == "mil.turtle_then_strike"
    assert seen1.hand[world.HERS][5]["reason"] == "uid_mismatch"

    cause1 = reasons.Causes(seen1).unit(5)
    assert cause1["aim"] == "u6"
    assert cause1["does"] and cause1["why"] and cause1["by"]
    assert cause1["mind"]["blocked_gates"][0]["gate"] == "risk_quantile_commit"
    assert cause1["hand"]["status"] == "rejected"
    assert cause1["hand"]["reason"] == "uid_mismatch"

    assert scribe.take(seen1)
    first_line = json.loads(scribe.lines[-1])
    assert str(world.HERS) in first_line["M"]
    assert first_line["R"] == [[5, "rejected", "uid_mismatch", "attack_building", 100, 0]]

    # Tick 2: unchanged Mind & Hand -> sparse replay omits M and R completely
    seen2 = game.look(seen1)
    assert scribe.take(seen2)
    second_line = json.loads(scribe.lines[-1])
    assert "M" not in second_line
    assert "R" not in second_line

    # Tick 3: Mind switches to launch_strike (gate passes) & unit 5 gets queued move with adjusted spot
    dummy_player.mind_decision = _sample_mind_bundle(commit_passed=True)
    dummy_player._unit_hand_outcomes[5] = {
        "status": "queued",
        "reason": "",
        "verb": "move",
        "tick": seen2.tick + 1,
        "adjusted": True,
    }
    mind_snap2 = run.Player._mind_xray_snapshot(dummy_player)
    hand_snap2 = run.Player._hand_xray_snapshot(dummy_player, positions={5: (100, 200)})
    show(
        world.HERS,
        seed,
        seen2.tick + 1,
        {5: ("campaign_assault", "move", [110, 200])},
        mind=mind_snap2,
        hand=hand_snap2,
    )
    seen3 = game.look(seen2)
    assert scribe.take(seen3)
    third_line = json.loads(scribe.lines[-1])
    assert third_line["M"][str(world.HERS)]["blocked_gates"] == []
    assert third_line["M"][str(world.HERS)]["intents"]["military"] == "launch_strike"
    assert third_line["R"] == [[5, "queued", "", "move", seen2.tick + 1, 1]]

    # Tick 4: UID reuse on slot 5 -> new unit (uid 7777) MUST NOT inherit old unit's order or Hand outcome!
    game.put(world.UNITS + 5 * 0x490 + 0x98, "<i", 7777)
    seen4 = game.look(seen3)
    assert seen4.unit(5)["order"] is None
    assert 5 not in seen4.hand.get(world.HERS, {})
    cause4 = reasons.Causes(seen4).unit(5)
    assert "hand" not in cause4
    assert cause4["mind"]["intents"]["military"] == "launch_strike"
    assert scribe.take(seen4)

    # Close scribe and reload gzipped replay via Lives.read() -> verify exact X-Ray history!
    path = scribe.path
    scribe.close()
    scribe.packing.join()
    replayed = lifes.Lives.read(path + ".gz")

    at1 = replayed.when(1005, seen1.tick)
    assert at1["mind"]["blocked_gates"][0]["gate"] == "risk_quantile_commit"
    assert at1["hand"]["status"] == "rejected"
    assert at1["hand"]["reason"] == "uid_mismatch"
    assert at1["hand"]["adjusted"] is False

    at3 = replayed.when(1005, seen3.tick)
    assert at3["mind"]["intents"]["military"] == "launch_strike"
    assert at3["hand"]["status"] == "queued"
    assert at3["hand"]["adjusted"] is True

    # New unit 7777 on recycled slot 5 has ZERO inherited hand history
    at4 = replayed.when(7777, seen4.tick)
    assert "hand" not in at4
    assert replayed.units[7777].hands == []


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
    # Verify ai/mind directory is configured in causes.MIND
    assert Path(reasons.MIND).is_dir()


def test_hold_gate_opens_for_outgoing_strikers_and_blocks_during_home_crisis():
    run = _load("run_hold_gate_test", "ai", "run.py")
    sent_gates: list[tuple[int, int, int | None]] = []
    notes: list[tuple] = []
    said: list[str] = []

    class FakeHands:
        def gate_open_close(self, number, state, uid=None):
            sent_gates.append((number, state, uid))
            return True

    listed = {
        "columns": ["number", "type", "x", "y", "owner", "uid"],
        "rows": [[12, 45, 110, 100, 2, 9912]],
    }
    picture = {
        "listed": listed,
        "home": (100, 100),
        "positions": {1: (102, 100), 2: (103, 100), 3: (104, 100)},
        "hostile": {50: (125, 100)},
    }
    player = SimpleNamespace(
        slot=2,
        stopped=False,
        mind_decision=None,
        gates_open={},
        hands=FakeHands(),
        council=SimpleNamespace(
            strikes=SimpleNamespace(
                path={
                    1: [(105, 100), (200, 100)],
                    2: [(105, 100), (200, 100)],
                    3: [(105, 100), (200, 100)],
                }
            )
        ),
        note=lambda *args, **kwargs: notes.append((args, kwargs)),
        say=said.append,
        halt=lambda *args: None,
    )

    # 1. Home crisis active -> MUST NOT open the gate!
    run.Player.hold_gate(player, 500, picture, home_crisis=True)
    assert sent_gates == []

    # 2. Mind home_crisis_active flag -> MUST NOT open the gate!
    player.mind_decision = SimpleNamespace(
        military_intent=SimpleNamespace(params={"home_crisis_active": True})
    )
    run.Player.hold_gate(player, 510, picture, home_crisis=False)
    assert sent_gates == []

    # 3. Normal strike exit -> opens gate via hands.gate_open_close(..., GATE_OPEN, uid=9912)
    player.mind_decision = None
    run.Player.hold_gate(player, 520, picture, home_crisis=False)
    assert sent_gates == [(12, run.hands.GATE_OPEN, 9912)]
    assert player.gates_open == {12: 520}
    assert notes[-1][1]["verb"] == "open_gate"
    assert notes[-1][1]["answer"] == "queued"

    # 4. Within gate.STAYS / 2 cooldown -> does not spam gate clicks
    run.Player.hold_gate(player, 600, picture, home_crisis=False)
    assert len(sent_gates) == 1


def test_scene_html_and_i18n_contain_mind_and_hand_xray_labels():
    html_text = (ROOT / "ai" / "eye" / "scene.html").read_text(encoding="utf-8")
    i18n_text = (ROOT / "ai" / "eye" / "i18n.js").read_text(encoding="utf-8")

    for hook in (
        "line.M",
        "line.R",
        "Mind-Strategie",
        "Mind-Absichten",
        "Blockierte Tore",
        "Hand-Ausführung",
        "Hand-Rückmeldungen",
    ):
        assert hook in html_text, f"missing {hook} in scene.html"

    for label in (
        "Mind-Strategie",
        "Mind-Absichten",
        "Blockierte Tore",
        "Hand-Ausführung",
        "Hand-Rückmeldungen",
        "eingereiht",
        "ausgeführt",
        "verworfen",
        "kein Weg",
        "angepasst",
    ):
        assert f'"{label}":' in i18n_text, f"missing EN translation for {label} in i18n.js"
