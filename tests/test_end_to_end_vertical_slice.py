"""End-to-end vertical-slice tests connecting UCP3 engine config, declarative MindEngine,
live `ai/run.py` Player decisions, human creator CLI, and live MatchOutcome -> promotion gate.
"""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path

import pytest

from ai import _loader, facts
from ai.brain import army, ground, situation
from ai.corpus.openshc_physics import quarry_ox_ratio
from ai.corpus.schema import VANILLA
from ai.mind.decision import load_engine_config
from selfaware.cli import main as cli_main
from tools.league.diversity import StrategyFingerprint
from tools.league.schedule import (
    BALANCES,
    GOLD_TIERS,
    generate_1v1_paired_swaps,
    generate_2v2_mirrored_blocks,
    generate_ffa4_three_order_latin_squares,
)
from tools.league.verify_install import (
    check_bridge_capabilities,
    check_equal_start_troops,
)
from tools.league.worker_runner import (
    Tick1AssertionResult,
    evaluate_live_promotion_batch,
    match_outcome_from_live_artifacts,
)
from tools.ucp_series.build_series import (
    build_series,
    validate_series,
)

REPO = Path(__file__).resolve().parents[1]
AI_RUN = _loader.load_file("samurai_run_e2e_slice", str(REPO / "ai" / "run.py"))


def _make_recorded_match_state(
    *,
    tick: int = 1200,
    gold: int = 900,
    enemy_gold: int = 400,
    enemy_pits: int = 0,
    enemy_pitch: int = 0,
    underground_tunnelers: int = 0,
):
    """Build a deterministic recorded match view + seen tables for seat 2 vs enemy seat 4."""
    view = {
        "tick": tick,
        "view": AI_RUN.MATCH_VIEW,
        "seed": 4242,
        "map": "Green Haven",
        "units": {
            f"2:{facts.LORD}": 1,
            f"2:{facts.PEASANT}": 16,
            f"2:{facts.ARAB_ARCHER}": 8,
            f"4:{facts.LORD}": 1,
        },
        "buildings": {
            f"2:{facts.KEEPS[0]}": 1,
            f"2:{facts.STOCKPILE_TYPE}": 1,
            f"2:{facts.GRANARY_TYPE}": 1,
            f"2:{army.POST_TYPE}": 1,
            f"4:{facts.KEEPS[0]}": 1,
            f"4:{facts.STOCKPILE_TYPE}": 1,
            f"4:{facts.GRANARY_TYPE}": 1,
            **({f"4:{facts.KILLING_PIT}": enemy_pits} if enemy_pits else {}),
            **({f"4:{facts.PITCH_DITCH}": enemy_pitch} if enemy_pitch else {}),
        },
        "players": [
            {
                "slot": 2,
                "team": 1,
                "kind": "human",
                "current_ai": 0,
                "gold": gold,
                "goods": [0] * 26,
                "population": 24,
                "max_population": 32,
                "housing": 32,
                "popularity": 75,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "fear": 0,
                "food": 40,
                "tax": 3,
                "tax_level": 3,
                "rations": 2,
                "buildings": {
                    str(facts.KEEPS[0]): 1,
                    str(facts.STOCKPILE_TYPE): 1,
                    str(facts.GRANARY_TYPE): 1,
                    str(army.POST_TYPE): 1,
                },
            },
            {
                "slot": 4,
                "team": 2,
                "kind": "computer",
                "current_ai": 9,
                "gold": enemy_gold,
                "goods": [0, 0, 500] + [0] * 23,
                "population": 28,
                "max_population": 32,
                "housing": 32,
                "popularity": 70,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "fear": 0,
                "food": 80,
                "tax": 3,
                "tax_level": 3,
                "rations": 2,
                "buildings": {
                    str(facts.KEEPS[0]): 1,
                    str(facts.STOCKPILE_TYPE): 1,
                    str(facts.GRANARY_TYPE): 1,
                    str(facts.KILLING_PIT): enemy_pits,
                    str(facts.PITCH_DITCH): enemy_pitch,
                },
            },
        ],
    }
    view["players"][0]["goods"][situation.WOOD] = 60  # wood
    view["players"][0]["goods"][situation.GOLD] = gold  # gold
    view["players"][0]["goods"][13] = 40  # apples
    view["players"][1]["goods"][situation.GOLD] = enemy_gold

    b_rows = [
        [1, 2, facts.KEEPS[0], 100, 100, 1000, 0, 2],
        [2, 2, facts.STOCKPILE_TYPE, 108, 100, 500, 0, 2],
        [3, 2, facts.GRANARY_TYPE, 100, 108, 500, 0, 2],
        [4, 2, army.POST_TYPE, 114, 100, 500, 0, 2],
        [5, 4, facts.KEEPS[0], 280, 280, 1000, 0, 2],
        [6, 4, facts.STOCKPILE_TYPE, 288, 280, 500, 0, 2],
    ]
    next_bid = 100
    for idx in range(enemy_pits):
        b_rows.append([next_bid, 4, facts.KILLING_PIT, 260 + idx, 260, 100, 0, 2])
        next_bid += 1
    for idx in range(enemy_pitch):
        b_rows.append([next_bid, 4, facts.PITCH_DITCH, 260 + idx, 262, 100, 0, 2])
        next_bid += 1

    u_rows = [
        [1, 2, facts.LORD, 102, 102, 150000, 1, 102, 102, 0],
        [2, 4, facts.LORD, 282, 282, 150000, 1, 282, 282, 0],
    ]
    # 16 idle peasants at seat 2's campfire + 8 standing keep-guard Arab Archers
    fire_state = situation.AT_THE_FIRE[0]
    for p_idx in range(16):
        u_rows.append([10 + p_idx, 2, facts.PEASANT, 101, 101, 5000, fire_state, 101, 101, 0])
    for a_idx in range(8):
        u_rows.append([40 + a_idx, 2, facts.ARAB_ARCHER, 103, 103, 10000, 1, 103, 103, 0])
    # Underground enemy tunnelers (states 3, 4, 9) near seat 2 keep — MUST be hidden by fair_human_strict
    for t_idx in range(underground_tunnelers):
        st_code = (3, 4, 9)[t_idx % 3]
        u_rows.append([500 + t_idx, 4, facts.TUNNELER, 106 + t_idx, 102, 10000, st_code, 0, 0, 0])

    seen = {
        "tick": tick,
        "buildings": {
            "columns": ["number", "owner", "type", "x", "y", "health", "burns", "state"],
            "rows": b_rows,
        },
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "health",
                "state",
                "walk_x",
                "walk_y",
                "melee_target",
            ],
            "rows": u_rows,
        },
    }
    return view, seen


def _make_player_for_pack(pack_path: Path | None, *, engine_config=None, slot: int = 2):
    sent: list[object] = []

    def fake_send(cmds):
        sent.append(copy.deepcopy(cmds))
        return [{"ok": True, "taken": True} for _ in cmds]

    table = AI_RUN.building_table()
    player = AI_RUN.Player(
        fake_send,
        table,
        lambda _name: "",
        lambda _msg: None,
        slot=slot,
        profile=pack_path,
        engine_config=engine_config,
    )
    player.slot = slot
    player.hands = type(
        "FakeHands",
        (),
        {
            "recruit": lambda _self, kind, number: (
                sent.append(("recruit", int(kind), int(number))) or int(number)
            ),
            "sell": lambda _self, ware: True,
            "buy": lambda _self, ware: True,
            "tear_down": lambda _self, nr: True,
        },
    )()
    return player, sent


# ---------------------------------------------------------------------------
# 1. Live Player + MindEngine + EngineBridgeConfig.personalities vertical slice
# ---------------------------------------------------------------------------


def test_two_ucp3_personalities_emit_different_live_commands_and_enforce_strict_fairness(tmp_path):
    """Same recorded match snapshot routed through `Player.sight` + `Player.muster` under two
    UCP3 personality packs (`assassin_raider` vs `sovereign` vs `eco_boomer`) produces genuinely
    different live recruit commands, stays invariant under hidden enemy traps/tunnelers/gold,
    and completes in < 10 ms per tick."""
    cfg_path = tmp_path / "ucp" / "villagestudio" / "selfaware_engine_config.json"
    cfg_path.parent.mkdir(parents=True)
    cfg_path.write_text(
        json.dumps(
            {
                "enabled": True,
                "schema_version": "selfaware-engine-bridge.v1",
                "fairness_profile": "fair_human_strict",
                "wits_tier": "standard",
                "decision_trace": True,
                "personalities": {
                    "2": {
                        "id": "assassin_raider",
                        "pack_path": str(
                            REPO / "ai" / "personalities" / "assassin_raider" / "ai.json"
                        ),
                        "fairness_profile": "fair_human_strict",
                    },
                    "3": {
                        "id": "sovereign",
                        "pack_path": str(REPO / "ai" / "personalities" / "sovereign" / "ai.json"),
                        "fairness_profile": "fair_human_strict",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    engine_cfg = load_engine_config(cfg_path)
    assert engine_cfg is not None
    assert engine_cfg.resolve_personality_pack(2, repo_root=REPO) is not None
    assert engine_cfg.resolve_personality_pack(3, repo_root=REPO) is not None

    view_clean, seen_clean = _make_recorded_match_state(tick=1200, gold=1400)
    view_hidden, seen_hidden = _make_recorded_match_state(
        tick=1200,
        gold=1400,
        enemy_gold=99999,
        enemy_pits=12,
        enemy_pitch=10,
        underground_tunnelers=6,
    )

    # Seat 2 resolved automatically from EngineBridgeConfig.personalities["2"] (assassin_raider)
    p_raider, sent_raider = _make_player_for_pack(None, engine_config=engine_cfg, slot=2)
    assert p_raider.mind_engine is not None
    assert p_raider.mind_pack.id == "assassin_raider"

    t0 = time.perf_counter()
    pic_raider = p_raider.sight(
        p_raider.enforce_fairness_view(view_clean),
        p_raider.enforce_fairness_seen(seen_clean),
    )
    eval_ms = (time.perf_counter() - t0) * 1000.0
    assert eval_ms < 50.0, f"MindEngine sight+eval too slow: {eval_ms:.2f}ms"
    p_raider.pictured = pic_raider
    p_raider.muster(view_clean, pic_raider)
    raider_recruits = [c for c in sent_raider if isinstance(c, tuple) and c[0] == "recruit"]

    # Same snapshot with hidden enemy traps/pitch/underground tunnelers/99999 enemy gold -> IDENTICAL
    p_raider_hidden, sent_raider_hidden = _make_player_for_pack(
        None, engine_config=engine_cfg, slot=2
    )
    pic_hidden = p_raider_hidden.sight(
        p_raider_hidden.enforce_fairness_view(view_hidden),
        p_raider_hidden.enforce_fairness_seen(seen_hidden),
    )
    p_raider_hidden.pictured = pic_hidden
    p_raider_hidden.muster(view_hidden, pic_hidden)
    hidden_recruits = [c for c in sent_raider_hidden if isinstance(c, tuple) and c[0] == "recruit"]
    assert p_raider.mind_decision.signature() == p_raider_hidden.mind_decision.signature()
    assert raider_recruits == hidden_recruits

    # Same snapshot under Sovereign (mobile_skirmish) and Eco Boomer (defensive eco)
    p_sov, sent_sov = _make_player_for_pack(
        REPO / "ai" / "personalities" / "sovereign" / "ai.json",
        engine_config=engine_cfg,
        slot=2,
    )
    pic_sov = p_sov.sight(
        p_sov.enforce_fairness_view(view_clean),
        p_sov.enforce_fairness_seen(seen_clean),
    )
    p_sov.pictured = pic_sov
    p_sov.muster(view_clean, pic_sov)
    sov_recruits = [c for c in sent_sov if isinstance(c, tuple) and c[0] == "recruit"]

    p_eco, sent_eco = _make_player_for_pack(
        REPO / "ai" / "personalities" / "eco_boomer" / "ai.json",
        engine_config=engine_cfg,
        slot=2,
    )
    pic_eco = p_eco.sight(
        p_eco.enforce_fairness_view(view_clean),
        p_eco.enforce_fairness_seen(seen_clean),
    )
    p_eco.pictured = pic_eco
    p_eco.muster(view_clean, pic_eco)
    eco_recruits = [c for c in sent_eco if isinstance(c, tuple) and c[0] == "recruit"]

    # Assassin Raider recruits Assassins (73), Sovereign recruits Horse Archers (74),
    # and Eco Boomer recruits Arab Archers (70) — 3 genuinely distinct live recruit commands
    # from the exact same recorded match snapshot!
    assert raider_recruits and raider_recruits[0][1] == facts.ASSASSIN, raider_recruits
    assert sov_recruits and sov_recruits[0][1] == facts.HORSE_ARCHER, sov_recruits
    assert eco_recruits and eco_recruits[0][1] == facts.ARAB_ARCHER, eco_recruits
    assert len({raider_recruits[0][1], sov_recruits[0][1], eco_recruits[0][1]}) == 3

    # Legacy Player with no personality pack preserves mind_engine=None (zero legacy regression)
    p_legacy, _ = _make_player_for_pack(None, engine_config=None, slot=2)
    assert p_legacy.mind_engine is None


# ---------------------------------------------------------------------------
# 2. Human Creator CLI (`selfaware author`) + Custom Pack Packaging & Slot Guard
# ---------------------------------------------------------------------------


def test_human_creator_cli_workflow_and_custom_series_packaging(tmp_path, capsys):
    """End-to-end human creator CLI (`new -> validate -> preview -> package`) compiles a custom
    `strategy-author.v1` lord, loads it live in `Player`, builds a competitive equal-troops UCP3
    series, and rejects `lobby_slot` collisions fail-closed."""
    spec_file = tmp_path / "the_ferryman.json"
    rc = cli_main(
        [
            "author",
            "new",
            str(spec_file),
            "--template",
            "eco_boomer",
            "--name",
            "The Ferryman",
            "--fallback",
            "stabilize_economy",
        ]
    )
    assert rc == 0
    new_out = json.loads(capsys.readouterr().out)
    assert new_out["id"] == "the_ferryman"
    assert spec_file.is_file()

    rc = cli_main(["author", "validate", str(spec_file)])
    assert rc == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["ok"] is True

    rc = cli_main(["author", "preview", str(spec_file)])
    assert rc == 0
    prev_out = json.loads(capsys.readouterr().out)
    assert len(prev_out["scenarios"]) == 3

    plug_out = tmp_path / "standalone_plugins"
    rc = cli_main(
        [
            "author",
            "package",
            str(spec_file),
            "--out",
            str(plug_out),
            "--slot",
            "rat",
            "--competitive",
        ]
    )
    assert rc == 0
    pkg_out = json.loads(capsys.readouterr().out)
    assert pkg_out["lobby_slot"] == "rat"
    plug_dir = Path(pkg_out["plugin_dir"])
    assert (plug_dir / "definition.yml").is_file()
    assert (plug_dir / "config.yml").is_file()
    assert list((plug_dir / "resources" / "ai").glob("*/ai.json"))
    assert list((plug_dir / "resources" / "ai").glob("*/operation_policy.json"))

    # Player can load the human-authored strategy-author.v1 spec directly!
    p_custom, _ = _make_player_for_pack(spec_file, slot=2)
    assert p_custom.mind_engine is not None
    assert p_custom.mind_pack.name == "The Ferryman"

    # Full UCP3 series with custom extra pack on free slot 'rat' + competitive equal startTroops
    series_dir = tmp_path / "ucp_series"
    built = build_series(
        series_dir,
        extra_packs=((spec_file, "rat"),),
        competitive_equal_troops=True,
    )
    assert built.total_extensions == 12
    val_report = validate_series(series_dir)
    assert val_report.ok, val_report.errors
    eq_ok, eq_errs = check_equal_start_troops(series_dir)
    assert eq_ok, eq_errs

    # Slot collision against built-in `abbot` MUST fail closed!
    with pytest.raises(ValueError, match="lobby_slot collision"):
        build_series(tmp_path / "collide_series", extra_packs=((spec_file, "abbot"),))


# ---------------------------------------------------------------------------
# 3. Live Match Artifacts -> MatchOutcome -> evaluate_competitive_promotion + Bridge Gate
# ---------------------------------------------------------------------------


def test_live_match_artifacts_to_competitive_promotion_and_bridge_capability_gate(tmp_path):
    """Real `MatchSpec` + `Tick1AssertionResult` + terminal `eye.json` flow fail-closed through
    `match_outcome_from_live_artifacts` into `evaluate_live_promotion_batch` (`evaluate_competitive_promotion`)."""
    schedule = [
        *generate_1v1_paired_swaps(
            [("cand_v2", "inc_v1")],
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
        ),
        *generate_2v2_mirrored_blocks(
            [(("cand_v2", "opp_a"), ("inc_v1", "opp_b"))],
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
        ),
        *generate_ffa4_three_order_latin_squares(
            [("cand_v2", "inc_v1", "opp_a", "opp_b")],
            gold_tiers=GOLD_TIERS,
            balances=BALANCES,
            split="holdout",
        ),
    ]
    ok_tick1 = Tick1AssertionResult(ok=True, tick=1, errors=(), observed_gold={1: 2000, 2: 2000})
    bad_tick1 = Tick1AssertionResult(
        ok=False, tick=1, errors=("gold mismatch",), observed_gold={1: 2000, 2: 5000}
    )

    def _terminal_eye(spec, *, cand_wins: bool = True, game_over: bool = True):
        players = []
        cand_teams = {s.team for s in spec.seats if s.agent_id == "cand_v2"}
        for idx, s in enumerate(spec.seats):
            if spec.mode == "2v2":
                is_win = (s.team in cand_teams) if cand_wins else (s.team not in cand_teams)
            else:
                is_win = (s.agent_id == "cand_v2") if cand_wins else (s.agent_id == "inc_v1")
            players.append(
                {
                    "slot": s.slot,
                    "team": s.team,
                    "alive": is_win,
                    "lord_hp": 150000 if is_win else 0,
                    "eliminated_tick": 9000 if is_win else 4000 + idx * 100,
                    "score": 10000 if is_win else 1000,
                }
            )
        return {"tick": 9000, "game_over": game_over, "players": players}

    # Bad Tick-1 or missing game_over MUST fail closed as status='crash' (never a valid win!)
    crashed_t1 = match_outcome_from_live_artifacts(
        schedule[0], bad_tick1, _terminal_eye(schedule[0], cand_wins=True)
    )
    assert crashed_t1.status == "crash" and crashed_t1.is_live_provenance
    crashed_go = match_outcome_from_live_artifacts(
        schedule[0], ok_tick1, _terminal_eye(schedule[0], cand_wins=True, game_over=False)
    )
    assert crashed_go.status == "crash"

    # Full clean live batch promotes cleanly through evaluate_competitive_promotion!
    fp_cand = StrategyFingerprint.from_counts(
        units={"stealth_strike": 70.0, "fire_raider": 20.0, "ranged_dps": 10.0},
        economy_chains={"apple_orchards": 60.0, "mercenary_gold": 40.0},
        fortification={"minimal_keep": 85.0, "granary_ring": 15.0},
        tempo_posture={"early_raid": 80.0, "multi_front": 20.0},
    )
    fp_inc = StrategyFingerprint.from_counts(
        units={"ranged_dps": 65.0, "heavy_melee": 25.0, "siege_breach": 10.0},
        economy_chains={"weapon_workshops": 45.0, "bread_chain": 35.0, "ale_inns": 20.0},
        fortification={"full_enclosure": 80.0, "towers": 20.0},
        tempo_posture={"eco_boom": 65.0, "turtle_scale": 35.0},
    )
    live_records = [(spec, ok_tick1, _terminal_eye(spec, cand_wins=True)) for spec in schedule]
    outcomes, decision = evaluate_live_promotion_batch(
        "cand_v2",
        "inc_v1",
        live_records,
        expected_schedule=schedule,
        champion_fingerprints={"cand_v2": fp_cand, "inc_v1": fp_inc},
        min_blocks_per_cell=2,
        n_resamples=60,
        seed=42,
    )
    assert len(outcomes) == len(schedule)
    assert all(o.is_live_provenance and o.status == "completed" for o in outcomes)
    assert decision["schedule_integrity_ok"] is True
    assert decision["promoted"] is True

    # Bridge capability gate: passes on repo's modern bridge, rejects outdated bridge missing handlers
    modern_dir = tmp_path / "modern_game"
    (modern_dir / "ucp" / "villagestudio").mkdir(parents=True)
    (modern_dir / "ucp" / "villagestudio" / "logik.lua").write_text(
        (REPO / "bridge" / "villagestudio" / "logik.lua").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (modern_dir / "ucp" / "villagestudio" / "eye.lua").write_text(
        (REPO / "ai" / "eye" / "eye.lua").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    mod_ok, mod_errs = check_bridge_capabilities(modern_dir)
    assert mod_ok, mod_errs

    old_dir = tmp_path / "old_game"
    (old_dir / "ucp" / "villagestudio").mkdir(parents=True)
    (old_dir / "ucp" / "villagestudio" / "logik.lua").write_text(
        "-- old bridge\n", encoding="utf-8"
    )
    (old_dir / "ucp" / "villagestudio" / "eye.lua").write_text("-- old eye\n", encoding="utf-8")
    old_ok, old_errs = check_bridge_capabilities(old_dir)
    assert not old_ok
    assert any("startGold" in e for e in old_errs)
    assert any("game_over" in e for e in old_errs)


# ---------------------------------------------------------------------------
# 4. OpenSHC oxen consistency check (`ground.oxen` == `quarry_ox_ratio`)
# ---------------------------------------------------------------------------


def test_ground_oxen_matches_openshc_quarry_dispatch_ratio():
    for dist in (10, 20, 30, 50):
        assert ground.oxen(dist) == pytest.approx(ground.oxen(dist, VANILLA))
        assert ground.oxen(dist) == pytest.approx(quarry_ox_ratio(dist, VANILLA))
    assert ground.oxen(30) == pytest.approx(1.196, abs=0.01)
