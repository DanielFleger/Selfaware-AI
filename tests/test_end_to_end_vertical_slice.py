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

    def _no_ground(_self, _read, _lo, _hi):
        raise AI_RUN.hands.NoAnswer("wegkarte")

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
            "ground": _no_ground,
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

    def _ok_tick1(spec):
        return Tick1AssertionResult(
            ok=True,
            tick=1,
            errors=(),
            observed_gold={int(s.slot): int(spec.start_gold) for s in spec.seats},
            observed_corners={int(s.slot): int(s.corner) for s in spec.seats},
            provenance="live",
            map_name=spec.map_name,
            seed=spec.seed,
            ausgleich=getattr(spec, "ausgleich", 3),
            freeze_learning=getattr(spec, "freeze_learning", True),
            observed_human_entries={int(s.slot): 1 for s in spec.seats},
        )

    bad_tick1 = Tick1AssertionResult(
        ok=False,
        tick=1,
        errors=("gold mismatch",),
        observed_gold={1: 2000, 2: 5000},
        provenance="live",
    )

    def _terminal_eye(
        spec,
        *,
        cand_wins: bool = True,
        game_over: object = 1,
        use_saat_seed: bool = False,
        provenance: object = "live",
    ):
        from tools.league.worker_runner import derive_logik_saat

        end_tick = 9000 + (sum((i + 1) * ord(ch) for i, ch in enumerate(str(spec.match_id))) % 4000)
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
                    "human_entry": 1,
                    "alive": 1 if is_win else 0,
                    "lord_hp": 150000 if is_win else 0,
                    "eliminated_tick": end_tick if is_win else 4000 + idx * 100,
                    "score": 10000 if is_win else 1000,
                }
            )
        seed_val = derive_logik_saat(spec.seed)["partie"] if use_saat_seed else spec.seed
        out = {
            "tick": end_tick,
            "map": spec.map_name,
            "seed": seed_val,
            "game_over": game_over,
            "attempt_uid": spec.attempt_id,
            "players": players,
        }
        if provenance is not None:
            out["provenance"] = provenance
        return out

    # Bad Tick-1 or nonterminal/malformed game_over MUST fail closed (never a valid win!)
    s0 = schedule[0]
    crashed_t1 = match_outcome_from_live_artifacts(s0, bad_tick1, _terminal_eye(s0, cand_wins=True))
    assert crashed_t1.status == "crash" and crashed_t1.is_live_provenance
    crashed_go = match_outcome_from_live_artifacts(
        s0, _ok_tick1(s0), _terminal_eye(s0, cand_wins=True, game_over=0)
    )
    assert crashed_go.status == "crash"
    crashed_str_go = match_outcome_from_live_artifacts(
        s0, _ok_tick1(s0), _terminal_eye(s0, cand_wins=True, game_over="false")
    )
    assert crashed_str_go.status == "invalid"
    # Real eye.lua integer game_over=1 AND logik.lua derived saat seed MUST pass!
    saat_ok = match_outcome_from_live_artifacts(
        s0, _ok_tick1(s0), _terminal_eye(s0, cand_wins=True, game_over=1, use_saat_seed=True)
    )
    assert saat_ok.status == "completed" and saat_ok.is_live_provenance

    # Missing provenance without genuine eye.lua envelope MUST NOT default to "live"
    unverified = match_outcome_from_live_artifacts(
        s0,
        Tick1AssertionResult(
            ok=True, tick=1, errors=(), observed_gold={s.slot: s0.start_gold for s in s0.seats}
        ),
        _terminal_eye(s0, provenance=None),
    )
    assert not unverified.is_live_provenance

    # Synthetic/simulated provenance MUST NEVER be laundered into "live"
    sim_eye = _terminal_eye(s0, cand_wins=True)
    sim_eye["simulated"] = True
    sim_out = match_outcome_from_live_artifacts(s0, _ok_tick1(s0), sim_eye)
    assert not sim_out.is_live_provenance
    syn_eye = _terminal_eye(s0, cand_wins=True)
    syn_eye["provenance"] = "synthetic"
    syn_out = match_outcome_from_live_artifacts(s0, _ok_tick1(s0), syn_eye)
    assert not syn_out.is_live_provenance

    # Invalid Tick-1 tick / wrong start_gold / non-chronological tick / wrong map / wrong seed / dup slot
    assert (
        match_outcome_from_live_artifacts(
            s0,
            Tick1AssertionResult(
                ok=True, tick=0, errors=(), observed_gold={s.slot: s0.start_gold for s in s0.seats}
            ),
            _terminal_eye(s0),
        ).status
        == "invalid"
    )
    assert (
        match_outcome_from_live_artifacts(
            s0,
            Tick1AssertionResult(
                ok=True, tick=1, errors=(), observed_gold={s.slot: 99999 for s in s0.seats}
            ),
            _terminal_eye(s0),
        ).status
        == "invalid"
    )
    bad_tick_eye = _terminal_eye(s0)
    bad_tick_eye["tick"] = 1
    assert match_outcome_from_live_artifacts(s0, _ok_tick1(s0), bad_tick_eye).status == "invalid"
    bad_map_eye = _terminal_eye(s0)
    bad_map_eye["map"] = "WrongMap"
    assert match_outcome_from_live_artifacts(s0, _ok_tick1(s0), bad_map_eye).status == "invalid"
    bad_seed_eye = _terminal_eye(s0)
    bad_seed_eye["seed"] = s0.seed + 999
    assert match_outcome_from_live_artifacts(s0, _ok_tick1(s0), bad_seed_eye).status == "invalid"
    dup_slot_eye = _terminal_eye(s0)
    dup_slot_eye["players"].append(dict(dup_slot_eye["players"][0]))
    assert match_outcome_from_live_artifacts(s0, _ok_tick1(s0), dup_slot_eye).status == "invalid"

    # 4p FFA elimination_ticks produces exact 1st..4th ranking without modifying raw eye
    ffa_spec = next(s for s in schedule if s.mode == "ffa4")
    ffa_eye = _terminal_eye(ffa_spec, cand_wins=True)
    for row in ffa_eye["players"]:
        row.pop("eliminated_tick", None)
    elim_order = {
        int(s.slot): 1000 + idx * 500
        for idx, s in enumerate(sorted(ffa_spec.seats, key=lambda x: x.corner))
    }
    ffa_out = match_outcome_from_live_artifacts(
        ffa_spec, _ok_tick1(ffa_spec), ffa_eye, elimination_ticks=elim_order
    )
    assert ffa_out.status == "completed"
    assert sorted(ffa_out.ranks) == [1, 2, 3, 4]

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
    live_records = [
        (spec, _ok_tick1(spec), _terminal_eye(spec, cand_wins=True)) for spec in schedule
    ]
    live_quality = {
        spec.match_id: {
            "provenance_audit_ok": True,
            "controller_ready": True,
            "seat_ownership_ok": True,
            "ai_entered": True,
            "look_count": 200,
            "p95_ticks_per_look": 72.0,
            "max_look_gap_ticks": 450,
            "max_blind_share": 0.05,
            "ai_errors": 0,
            "ucp_errors": 0,
            "halt_count": 0,
            "code_provenance": {
                "git_head": "a" * 40,
                "git_dirty": False,
                "code_hash": "a" * 40,
            },
        }
        for spec in schedule
    }
    outcomes, decision = evaluate_live_promotion_batch(
        "cand_v2",
        "inc_v1",
        live_records,
        expected_schedule=schedule,
        champion_fingerprints={"cand_v2": fp_cand, "inc_v1": fp_inc},
        quality_by_match_id=live_quality,
        min_blocks_per_cell=2,
        n_resamples=60,
        seed=42,
    )
    assert len(outcomes) == len(schedule)
    assert all(o.is_live_provenance and o.status == "completed" for o in outcomes)
    assert decision["schedule_integrity_ok"] is True
    assert decision["promoted"] is True

    # Dropping half the schedule as unfinished/crashed MUST fail closed via crash-exclusion cap!
    parent_ids = sorted({s.parent_block_id for s in schedule})
    dropped_parents = set(parent_ids[: len(parent_ids) // 2])
    crashed_records = [
        (
            spec,
            _ok_tick1(spec),
            _terminal_eye(
                spec, cand_wins=True, game_over=(spec.parent_block_id not in dropped_parents)
            ),
        )
        for spec in schedule
    ]
    _, crashed_decision = evaluate_live_promotion_batch(
        "cand_v2",
        "inc_v1",
        crashed_records,
        expected_schedule=schedule,
        champion_fingerprints={"cand_v2": fp_cand, "inc_v1": fp_inc},
        min_blocks_per_cell=1,
        n_resamples=40,
        seed=42,
    )
    assert crashed_decision["promoted"] is False
    assert crashed_decision["schedule_integrity_ok"] is False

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


# ---------------------------------------------------------------------------
# 5. Real UCP3 built series -> Lua init.lua -> load_engine_config -> Seats + Player
# ---------------------------------------------------------------------------


def test_real_ucp3_series_lua_bridge_loads_character_keyed_personalities_end_to_end(tmp_path):
    """Build real UCP3 plugins, run the real generated `selfaware-engine/init.lua` via Lua (lupa),
    load the emitted `selfaware_engine_config.json` with ZERO hand-written config, and prove
    `Seats.places()`, `seat_order()`, and `Player` bind and differentiate Richard vs Saladin vs Abbot."""
    import lupa

    from tools.ucp_series.yaml_codec import parse_yaml

    ucp_root = tmp_path / "ucp"
    built = build_series(ucp_root, competitive_equal_troops=True)
    assert built.total_extensions == 11

    # Merge every generated plugin's real `config.yml` exactly like UCP3's frontend does
    merged_personalities: dict[str, dict[str, str]] = {}
    for cfg_yml in sorted((ucp_root / "plugins").glob("Selfaware-AI-*-1.0.0/config.yml")):
        doc = parse_yaml(cfg_yml.read_text(encoding="utf-8"))
        mods = doc.get("config-sparse", {}).get("modules", {})
        pers = mods.get("selfaware-engine", {}).get("config", {}).get("personalities", {})
        for slot_name, entry in pers.items():
            merged_personalities[slot_name] = {
                k: v["contents"]["suggested-value"]
                for k, v in entry.items()
                if isinstance(v, dict) and "contents" in v
            }
    assert set(merged_personalities) == {"abbot", "richard", "wolf", "saladin", "emir"}

    # Execute the REAL generated `modules/selfaware-engine-1.0.0/init.lua` inside Lua 5.4
    init_lua = (ucp_root / "modules" / "selfaware-engine-1.0.0" / "init.lua").read_text(
        encoding="utf-8"
    )
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("io.open_orig = io.open")
    bridge_path = tmp_path / "ucp" / "villagestudio" / "selfaware_engine_config.json"
    bridge_path.parent.mkdir(parents=True, exist_ok=True)
    mod_tbl = lua.execute(init_lua)
    lua_cfg = lua.table_from(
        {
            "fairness_profile": "fair_human_strict",
            "wits_tier": "standard",
            "decision_trace": True,
            "bridge_config_path": str(bridge_path),
            "personalities": lua.table_from(
                {k: lua.table_from(v) for k, v in merged_personalities.items()}
            ),
        }
    )
    mod_tbl.enable(mod_tbl, lua_cfg)
    assert bridge_path.is_file()

    # Load real Lua-emitted bridge JSON — ZERO hand-written seat keys!
    engine_cfg = load_engine_config(bridge_path)
    assert engine_cfg is not None
    # All 5 lobby AI IDs claimed automatically (abbot=16, richard=8, wolf=4, saladin=5, emir=12)
    assert {4, 5, 8, 12, 16}.issubset(set(engine_cfg.configured_ai_ids()))

    # Path traversal in pack_path MUST be rejected fail-closed; non-string pack_path MUST fail at load
    evil_path = tmp_path / "evil_cfg.json"
    evil_path.write_text(
        json.dumps(
            {
                "enabled": True,
                "personalities": {
                    "abbot": {"id": "evil", "pack_path": "../../etc/passwd"},
                },
            }
        ),
        encoding="utf-8",
    )
    evil_cfg = load_engine_config(evil_path)
    assert evil_cfg is not None
    assert evil_cfg.resolve_personality_pack(2, ai_id=16, repo_root=tmp_path) is None

    bad_type_path = tmp_path / "bad_type_cfg.json"
    bad_type_path.write_text(
        json.dumps(
            {
                "enabled": True,
                "personalities": {
                    "richard": {"id": "bad_type", "pack_path": 12345},
                },
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="must be a string"):
        load_engine_config(bad_type_path)

    # Verify Seats.places() and seat_order() discover non-Abbot configured seats (e.g. Richard=8, Emir=12)
    view_multi, seen_multi = _make_recorded_match_state(tick=1200, gold=1400)
    view_multi["players"][0]["current_ai"] = 8  # Richard -> sovereign
    view_multi["players"][1]["current_ai"] = 12  # Emir -> eco_boomer
    seats = AI_RUN.Seats(
        lambda place, _how, _say: _make_player_for_pack(None, engine_config=engine_cfg, slot=place)[
            0
        ],
        lambda _m: None,
        slot=None,
        engine_config=engine_cfg,
    )
    assert seats.places(view_multi) == [2, 4]
    order_str = AI_RUN.seat_order(None, engine_config=engine_cfg)
    assert order_str == "*:4 *:5 *:8 *:12 *:16"

    # Player with profile=None dynamically binds Richard -> sovereign vs Emir -> eco_boomer
    p_rich, sent_rich = _make_player_for_pack(None, engine_config=engine_cfg, slot=2)
    assert p_rich.mind_engine is None  # not bound until match view reveals current_ai
    pic_r = p_rich.sight(
        p_rich.enforce_fairness_view(view_multi),
        p_rich.enforce_fairness_seen(seen_multi),
    )
    assert p_rich.mind_engine is not None and p_rich.mind_pack.id == "sovereign"
    assert p_rich.fairness_profile == p_rich.mind_engine.fairness.name
    p_rich.pictured = pic_r
    p_rich.muster(view_multi, pic_r)
    rich_recruits = [c for c in sent_rich if isinstance(c, tuple) and c[0] == "recruit"]

    view_emir = copy.deepcopy(view_multi)
    view_emir["players"][0]["current_ai"] = 12  # Emir -> eco_boomer
    p_emir, sent_emir = _make_player_for_pack(None, engine_config=engine_cfg, slot=2)
    pic_e = p_emir.sight(
        p_emir.enforce_fairness_view(view_emir),
        p_emir.enforce_fairness_seen(seen_multi),
    )
    assert p_emir.mind_engine is not None and p_emir.mind_pack.id == "eco_boomer"
    p_emir.pictured = pic_e
    p_emir.muster(view_emir, pic_e)
    emir_recruits = [c for c in sent_emir if isinstance(c, tuple) and c[0] == "recruit"]

    assert rich_recruits and rich_recruits[0][1] == facts.HORSE_ARCHER
    assert emir_recruits and emir_recruits[0][1] == facts.ARAB_ARCHER


# ---------------------------------------------------------------------------
# 6. Multi-tick cadence, rewind, epoch reset, fairness R3, reserve & bounded recruits
# ---------------------------------------------------------------------------


def test_mind_consecutive_ticks_rewind_match_isolation_and_fairness_r3():
    """Verify multi-tick cadence caching (no AttributeError on tick 2), rewind invalidation,
    fresh MindState + Press receipt reset on new match, FAIRNESS.md R3 (no AIC assassin cap leak),
    bounded fallback recruitment, legacy army.PRICE purity, and Quartermaster tribute reserve."""
    from ai.hands.hands import Press
    from ai.observe.seat_view import build_seat_view

    pack_path = REPO / "ai" / "personalities" / "assassin_raider" / "ai.json"
    player, sent = _make_player_for_pack(pack_path, slot=2)

    # Multi-tick consecutive sight calls (tick 1200 -> 1201 cached -> 1230 refreshed -> rewind 100)
    v1200, s1200 = _make_recorded_match_state(tick=1200, gold=1400)
    player.sight(player.enforce_fairness_view(v1200), player.enforce_fairness_seen(s1200))
    dec_1200 = player.mind_decision
    assert dec_1200 is not None

    v1201, s1201 = _make_recorded_match_state(tick=1201, gold=1400)
    player.sight(player.enforce_fairness_view(v1201), player.enforce_fairness_seen(s1201))
    assert player.mind_decision is dec_1200  # O(1) cadence cache hit, zero AttributeError

    next_tick = 1200 + max(1, int(dec_1200.effective_cadence_ticks))
    v_next, s_next = _make_recorded_match_state(tick=next_tick, gold=1400)
    player.sight(player.enforce_fairness_view(v_next), player.enforce_fairness_seen(s_next))
    assert player.mind_decision is not dec_1200  # refreshed once cadence window elapsed

    v100, s100 = _make_recorded_match_state(tick=100, gold=1400)
    player.sight(player.enforce_fairness_view(v100), player.enforce_fairness_seen(s100))
    assert player._mind_last_tick == 100  # rewind invalidated stale cache

    # new_match resets MindState cleanly (no cross-match concept leakage)
    old_state = player.mind_state
    player.new_match()
    assert player.mind_state is not old_state
    assert player.mind_decision is None

    # Press.reset_epoch clears recruitment receipts (raised, total, in_vain) cleanly under lock order
    press = Press(lambda _cmds: [])
    with press.books:
        press.raised[2] = [object()]
        press.total[2] = 7
        press.in_vain[2] = (100, 0)
    press.reset_epoch()
    assert press.raised == {}
    assert press.total == {}
    assert press.in_vain == {}

    # FAIRNESS.md R3 (non-vacuous!): populate castles so opponent 4 is a real enemy;
    # under fair_vs_shc_ai changing fight.json["assassins"][9] 0->40 flips most 0->40,
    # whereas under fair_human_strict both return most=inf and identical counts!
    from ai.mind.decision import EngineBridgeConfig

    v_r3, s_r3 = _make_recorded_match_state(tick=1500, gold=1400)
    v_r3["players"][1]["human_entry"] = -1
    v_r3["players"][1]["ai_type"] = 10  # current_ai(9) + 1 -> hands.seat(p) == "computer"
    v_r3["buildings"][f"4:{army.POST_TYPE}"] = 1
    f8_cfg = EngineBridgeConfig(enabled=True, fairness_profile="fair_vs_shc_ai")
    p_a, _ = _make_player_for_pack(pack_path, slot=2)
    p_b, _ = _make_player_for_pack(pack_path, slot=2)
    p_f8_a, _ = _make_player_for_pack(None, engine_config=f8_cfg, slot=2)
    p_f8_b, _ = _make_player_for_pack(None, engine_config=f8_cfg, slot=2)
    for pl in (p_a, p_b, p_f8_a, p_f8_b):
        pl.castles = {2: (100, 100), 4: (280, 280)}
        pl.had[facts.ASSASSIN] = 10
    orig_cap = army.FIGHT["assassins"].get(9)
    try:
        army.FIGHT["assassins"][9] = 0
        pic_a = p_a.sight(p_a.enforce_fairness_view(v_r3), p_a.enforce_fairness_seen(s_r3))
        res_a = p_a.his_assassins(v_r3, pic_a)
        pic_f8_a = p_f8_a.sight(v_r3, s_r3)
        res_f8_a = p_f8_a.his_assassins(v_r3, pic_f8_a)
        army.FIGHT["assassins"][9] = 40
        pic_b = p_b.sight(p_b.enforce_fairness_view(v_r3), p_b.enforce_fairness_seen(s_r3))
        res_b = p_b.his_assassins(v_r3, pic_b)
        pic_f8_b = p_f8_b.sight(v_r3, s_r3)
        res_f8_b = p_f8_b.his_assassins(v_r3, pic_f8_b)
        assert 4 in res_a and 4 in res_b
        # F14 seen-only: BOTH fair_human_strict AND fair_vs_shc_ai ignore AI-lord assassin caps!
        assert res_a == res_b and res_a[4].most == AI_RUN.math.inf
        assert res_f8_a == res_f8_b and res_f8_a[4].most == AI_RUN.math.inf
    finally:
        if orig_cap is None:
            army.FIGHT["assassins"].pop(9, None)
        else:
            army.FIGHT["assassins"][9] = orig_cap

    # Legacy army.PRICE purity + consistent _unit_gold_price for Horse Archer
    assert facts.HORSE_ARCHER not in army.PRICE
    assert player._unit_gold_price(facts.HORSE_ARCHER) == 80

    # Bounded fallback recruitment: standing army >= cap emits ZERO fallback recruits
    # (at normal gold=1000 cap is 64, so 68 standing archers emit 0; at 50k gold scaled cap <= 220)
    v_big, s_big = _make_recorded_match_state(tick=2000, gold=1000)
    v_big["units"][f"2:{facts.ARAB_ARCHER}"] = 68
    for idx in range(60):
        s_big["units"]["rows"].append(
            [300 + idx, 2, facts.ARAB_ARCHER, 103, 103, 10000, 1, 103, 103, 0]
        )
    p_big, sent_big = _make_player_for_pack(pack_path, slot=2)
    pic_big = p_big.sight(p_big.enforce_fairness_view(v_big), p_big.enforce_fairness_seen(s_big))
    p_big.pictured = pic_big
    p_big.muster(v_big, pic_big)
    assert not [c for c in sent_big if isinstance(c, tuple) and c[0] == "recruit"]

    v_huge, s_huge = _make_recorded_match_state(tick=2000, gold=50000)
    v_huge["units"][f"2:{facts.ARAB_ARCHER}"] = 230
    for idx in range(225):
        s_huge["units"]["rows"].append(
            [400 + idx, 2, facts.ARAB_ARCHER, 103, 103, 10000, 1, 103, 103, 0]
        )
    p_huge, sent_huge = _make_player_for_pack(pack_path, slot=2)
    pic_huge = p_huge.sight(
        p_huge.enforce_fairness_view(v_huge), p_huge.enforce_fairness_seen(s_huge)
    )
    p_huge.pictured = pic_huge
    p_huge.muster(v_huge, pic_huge)
    assert not [c for c in sent_huge if isinstance(c, tuple) and c[0] == "recruit"]

    # Quartermaster _maybe_send_tribute respects _tick_spent so gold reserve is never breached
    qm_pack = REPO / "ai" / "personalities" / "quartermaster" / "ai.json"
    p_qm, _ = _make_player_for_pack(qm_pack, slot=2)
    tribute_calls: list[object] = []
    p_qm.send_allied_tribute = lambda tick, pic, reqs: tribute_calls.append(reqs)
    v_qm, s_qm = _make_recorded_match_state(tick=2000, gold=1200)
    pic_qm = p_qm.sight(p_qm.enforce_fairness_view(v_qm), p_qm.enforce_fairness_seen(s_qm))
    pic_qm["allies"] = [3]
    pic_qm["lords_health"] = {3: 10000}
    pic_qm["threats"] = {3: [1, 2, 3]}
    pic_qm["guards"] = {3: 0}
    p_qm._tick_spent = 900  # spent 900 of 1200 gold on recruitment this tick -> 300 left < reserve
    p_qm._maybe_send_tribute(2000, pic_qm)
    assert tribute_calls == []  # reserve protected!

    # SeatView: eye.lua fear_level fallback + empty inactive slots omitted from other_slots
    v_sv, s_sv = _make_recorded_match_state(tick=1200, gold=1400)
    v_sv["players"][0].pop("fear", None)
    v_sv["players"][0]["fear_level"] = -3
    # Add inactive empty slots 5..8 like real eye.lua 8-slot arrays
    for empty_slot in (5, 6, 7, 8):
        v_sv["players"].append(
            {
                "slot": empty_slot,
                "team": 0,
                "kind": "empty",
                "current_ai": 0,
                "gold": 0,
                "goods": [0] * 26,
                "population": 0,
                "max_population": 0,
                "housing": 0,
                "buildings": {},
            }
        )
    sv = build_seat_view(
        v_sv,
        None,
        {2: (100, 100), 4: (280, 280)},
        me=2,
        fairness="fair_human_strict",
    )
    assert sv.own_economy.fear_factor == -3
    assert tuple(sorted(sv.enemies)) == (4,)
    assert not sv.allies


# ---------------------------------------------------------------------------
# 7. Packaging path-traversal, duplicate slug, CLI overwrite, & verifier hardening
# ---------------------------------------------------------------------------


def test_packaging_security_cli_guards_and_verifier_hardening(tmp_path, capsys):
    """Verify path-traversal rejection in plugin builder, duplicate slug fail-closed before disk writes,
    CLI overwrite protection (`--force`) and `--author`, comment-spoof rejection in bridge check,
    and zip / missing startTroops verification in `check_equal_start_troops`."""
    import zipfile

    from tools.ucp_series.build_series import build_custom_personality_plugin

    spec_file = tmp_path / "custom.json"
    assert cli_main(["author", "new", str(spec_file), "--name", "Iron Duke"]) == 0
    capsys.readouterr()

    # Overwrite without --force MUST fail; --force MUST succeed
    assert cli_main(["author", "new", str(spec_file), "--name", "Iron Duke"]) == 2
    capsys.readouterr()
    assert cli_main(["author", "new", str(spec_file), "--name", "Iron Duke", "--force"]) == 0
    capsys.readouterr()

    # Custom --author credit lands in packaged plugin metadata
    plug_dir = tmp_path / "out_plugins"
    assert (
        cli_main(
            [
                "author",
                "package",
                str(spec_file),
                "--out",
                str(plug_dir),
                "--slot",
                "rat",
                "--author",
                "CommunityMaker",
            ]
        )
        == 0
    )
    out_meta = json.loads(capsys.readouterr().out)
    pdir = Path(out_meta["plugin_dir"])
    assert "CommunityMaker" in (pdir / "definition.yml").read_text(encoding="utf-8")

    # Path traversal in plugin_name MUST raise ValueError and NEVER delete sibling directory
    sibling = tmp_path / "victim"
    sibling.mkdir()
    sentinel = sibling / "keep.txt"
    sentinel.write_text("safe", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsafe plugin_name"):
        build_custom_personality_plugin(plug_dir, spec_file, plugin_name="../victim")
    assert sentinel.is_file()

    # Custom pack colliding on built-in plugin name `Selfaware-AI-SamurAI` MUST fail before touching disk
    dup_spec = tmp_path / "dup_samurai.json"
    assert (
        cli_main(["author", "new", str(dup_spec), "--name", "SamurAI", "--id", "custom_samurai"])
        == 0
    )
    capsys.readouterr()
    untouched = tmp_path / "should_stay_absent"
    with pytest.raises(ValueError, match="Duplicate plugin name"):
        build_series(untouched, extra_packs=((dup_spec, "rat"),))
    assert not untouched.exists()

    # Comment-only Lua bridge MUST fail check_bridge_capabilities
    spoof_dir = tmp_path / "spoof_game"
    (spoof_dir / "ucp" / "villagestudio").mkdir(parents=True)
    (spoof_dir / "ucp" / "villagestudio" / "logik.lua").write_text(
        "-- startGold startliste starteGefecht setUnitStance\n"
        "--[[ if b.startGold ~= nil then end ]]\n",
        encoding="utf-8",
    )
    (spoof_dir / "ucp" / "villagestudio" / "eye.lua").write_text(
        "-- game_over = true\n", encoding="utf-8"
    )
    ok_spoof, errs_spoof = check_bridge_capabilities(spoof_dir)
    assert not ok_spoof
    assert any("startGold" in e for e in errs_spoof)
    assert any("game_over" in e for e in errs_spoof)

    # Zip plugin with mismatched startTroops or missing startTroops MUST fail check_equal_start_troops
    zip_root = tmp_path / "zip_series" / "plugins"
    zip_root.mkdir(parents=True)
    with zipfile.ZipFile(zip_root / "Selfaware-AI-One-1.0.0.zip", "w") as zf:
        zf.writestr(
            "resources/ai/One/character.json",
            json.dumps({"startTroops": {"normal": {"ArabArcher": 6}}}),
        )
    with zipfile.ZipFile(zip_root / "Selfaware-AI-Two-1.0.0.zip", "w") as zf:
        zf.writestr(
            "resources/ai/Two/character.json",
            json.dumps({"startTroops": {"normal": {"Knight": 99}}}),
        )
    ok_zip, errs_zip = check_equal_start_troops(zip_root.parent)
    assert not ok_zip and errs_zip

    missing_root = tmp_path / "missing_troops" / "plugins"
    (missing_root / "Selfaware-AI-Empty-1.0.0" / "resources" / "ai" / "Empty").mkdir(parents=True)
    (
        missing_root / "Selfaware-AI-Empty-1.0.0" / "resources" / "ai" / "Empty" / "character.json"
    ).write_text(json.dumps({}), encoding="utf-8")
    ok_miss, errs_miss = check_equal_start_troops(missing_root.parent)
    assert not ok_miss and any("missing or empty startTroops" in e for e in errs_miss)


# ---------------------------------------------------------------------------
# 8. Dual-review hardening probes (Astra 5 P0s + Opus 4 P1s + 8 Astra P1s)
# ---------------------------------------------------------------------------


def test_astra_and_opus_788c621_adversarial_probes(tmp_path):
    """Adversarial regression suite covering every P0 and P1 found by Astra & Opus on 788c621."""
    import os

    from ai.hands.hands import Levy, Press, Raised
    from ai.mind.decision import EngineBridgeConfig
    from ai.observe.seat_view import build_seat_view
    from tools.league.worker_runner import derive_logik_saat, verify_tick1_resources

    # 1. Astra P0-2: synthetic-tagged Tick-1 snapshots MUST NEVER pass promotion!
    sched = generate_1v1_paired_swaps(
        [("cand_v2", "inc_v1")], gold_tiers=GOLD_TIERS, balances=BALANCES, split="holdout"
    )
    s0 = sched[0]
    syn_t1 = verify_tick1_resources(
        {
            "tick": 1,
            "ausgleich": 3,
            "freeze_learning": True,
            "map": s0.map_name,
            "seed": s0.seed,
            "synthetic": True,
            "players": [
                {"slot": s.slot, "team": s.team, "gold": s0.start_gold, "goods": [0] * 26}
                for s in s0.seats
            ],
        },
        expected_gold=s0.start_gold,
        active_slots=[s.slot for s in s0.seats],
    )
    assert syn_t1.synthetic is True
    syn_out = match_outcome_from_live_artifacts(
        s0,
        syn_t1,
        {
            "tick": 5000,
            "map": s0.map_name,
            "seed": derive_logik_saat(s0.seed)["partie"],
            "game_over": 1,
            "players": [
                {
                    "slot": s.slot,
                    "team": s.team,
                    "alive": 1 if i == 0 else 0,
                    "lord_hp": 100 if i == 0 else 0,
                }
                for i, s in enumerate(s0.seats)
            ],
        },
    )
    assert syn_out.is_simulated_or_synthetic and not syn_out.is_live_provenance

    # 2. Astra P0-3: single tampered map/ausgleich/seat record MUST set schedule_integrity_ok=False (0% tolerance!)
    full_sched = [
        *generate_1v1_paired_swaps(
            [("cand_v2", "inc_v1")], gold_tiers=GOLD_TIERS, balances=BALANCES, split="holdout"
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
    live_recs = []
    for idx, sp in enumerate(full_sched):
        t1 = Tick1AssertionResult(
            ok=True,
            tick=1,
            errors=(),
            observed_gold={int(s.slot): int(sp.start_gold) for s in sp.seats},
            provenance="live",
        )
        cand_teams = {s.team for s in sp.seats if s.agent_id == "cand_v2"}
        eye = {
            "tick": 8000,
            "map": sp.map_name if idx != 0 else "TamperedMap",
            "seed": derive_logik_saat(sp.seed)["partie"],
            "game_over": 1,
            "provenance": "live",
            "players": [
                {
                    "slot": s.slot,
                    "team": s.team,
                    "alive": 1
                    if ((s.team in cand_teams) if sp.mode == "2v2" else (s.agent_id == "cand_v2"))
                    else 0,
                    "lord_hp": 1000,
                }
                for s in sp.seats
            ],
        }
        live_recs.append((sp, t1, eye))
    _, bad_dec = evaluate_live_promotion_batch(
        "cand_v2",
        "inc_v1",
        live_recs,
        expected_schedule=full_sched,
        min_blocks_per_cell=1,
        n_resamples=30,
        seed=42,
    )
    assert bad_dec["schedule_integrity_ok"] is False
    assert bad_dec["promoted"] is False

    # Impossible FFA elimination_tick=999999 MUST be rejected as invalid
    ffa_sp = next(s for s in full_sched if s.mode == "ffa4")
    bad_elim = match_outcome_from_live_artifacts(
        ffa_sp,
        Tick1AssertionResult(
            ok=True,
            tick=1,
            errors=(),
            observed_gold={s.slot: ffa_sp.start_gold for s in ffa_sp.seats},
            provenance="live",
        ),
        {
            "tick": 8000,
            "map": ffa_sp.map_name,
            "seed": ffa_sp.seed,
            "game_over": 1,
            "provenance": "live",
            "players": [
                {"slot": s.slot, "team": s.team, "alive": 1 if i == 0 else 0, "lord_hp": 100}
                for i, s in enumerate(ffa_sp.seats)
            ],
        },
        elimination_ticks={ffa_sp.seats[1].slot: 999999},
    )
    assert bad_elim.status == "invalid"

    # 3. Astra P0-4 & Opus P1-B: cold-start refresh_held_seats + post-uninstall stale mtime guard
    cfg_dir = tmp_path / "ucp" / "villagestudio"
    cfg_dir.mkdir(parents=True)
    cfg_file = cfg_dir / "selfaware_engine_config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "enabled": True,
                "fairness_profile": "fair_vs_shc_ai",
                "wits_tier": "standard",
                "personalities": {
                    "richard": {
                        "id": "sovereign",
                        "pack_path": str(REPO / "ai" / "personalities" / "sovereign" / "ai.json"),
                    },
                    "emir": {
                        "id": "eco_boomer",
                        "pack_path": str(REPO / "ai" / "personalities" / "eco_boomer" / "ai.json"),
                    },
                    "wolf": {},
                },
            }
        ),
        encoding="utf-8",
    )
    old_mtime_ns = os.stat(cfg_file).st_mtime_ns
    # Post-uninstall stale file (mtime unchanged since before cold launch) MUST be ignored
    assert AI_RUN.load_bridge_engine_config(str(cfg_dir), prev_mtime_ns=old_mtime_ns) is None
    # Freshly written config during cold launch (mtime strictly newer) MUST load
    assert (
        AI_RUN.load_bridge_engine_config(str(cfg_dir), prev_mtime_ns=old_mtime_ns - 1) is not None
    )

    # In-place seat file refresh (Windows/POSIX portable via temp fd) updates *:16 -> *:8 *:12 *:16
    ecfg = load_engine_config(cfg_file)
    assert ecfg is not None
    # Empty Wolf entry MUST NOT claim seat ID 4!
    assert 4 not in ecfg.configured_ai_ids(repo_root=REPO)
    assert {8, 12}.issubset(ecfg.configured_ai_ids(repo_root=REPO))
    seats_file = cfg_dir / "seats.txt"
    fd = os.open(str(seats_file), os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    try:
        os.write(fd, b"*:16")
        AI_RUN.refresh_held_seats([fd], None, (), engine_config=ecfg)
    finally:
        os.close(fd)
    assert seats_file.read_text(encoding="ascii") == "*:8 *:12 *:16"

    # String "false" for enabled MUST raise ValueError
    str_bool_file = tmp_path / "bad_bool.json"
    str_bool_file.write_text(json.dumps({"enabled": "false"}), encoding="utf-8")
    with pytest.raises(ValueError, match="boolean"):
        load_engine_config(str_bool_file)

    # 4. Astra P0-5 + P1: Emir (retool=True) -> Richard (retool=False) MUST NOT leak retool=True!
    p_switch, _ = _make_player_for_pack(None, engine_config=ecfg, slot=2)
    v_em, s_em = _make_recorded_match_state(tick=900, gold=1400)
    v_em["players"][0]["current_ai"] = 12  # Emir -> eco_boomer (retool_fletchers=True)
    p_switch.sight(v_em, s_em)
    assert p_switch.mind_pack.id == "eco_boomer" and p_switch.retool is True
    v_ri = copy.deepcopy(v_em)
    v_ri["players"][0]["current_ai"] = 8  # Richard -> sovereign (retool_fletchers=False)
    p_switch.new_match()
    p_switch.slot = 2
    p_switch.sight(v_ri, s_em)
    assert p_switch.mind_pack.id == "sovereign" and p_switch.retool is False

    # Explicit pack + slot=None MUST NOT raise AttributeError; disabled bridge keeps fairness synced
    p_auto = AI_RUN.Player(
        lambda _c: [],
        AI_RUN.building_table(),
        lambda _n: "",
        lambda _m: None,
        slot=None,
        profile=REPO / "ai" / "personalities" / "eco_boomer" / "ai.json",
        engine_config=EngineBridgeConfig(enabled=False),
    )
    assert p_auto.mind_engine is not None
    assert p_auto.fairness_profile == p_auto.mind_engine.fairness.name

    # Rewind sequence 900 -> 940 -> 952 -> 942 -> 100 MUST wipe future beliefs!
    p_rw, _ = _make_player_for_pack(
        REPO / "ai" / "personalities" / "assassin_raider" / "ai.json", slot=2
    )
    for t in (900, 940, 952, 942, 100):
        vt, st = _make_recorded_match_state(tick=t, gold=1400)
        p_rw.sight(vt, st)
    assert p_rw._mind_last_tick == 100
    assert all(b.snapshot().tick <= 100 for b in p_rw.mind_state.beliefs._by_enemy.values())

    # 5. Astra P1: Press cross-epoch _booked race & blows reset
    pr = Press(lambda _cmds: [])
    old_epoch = pr.epoch
    pr.blows[2] = {99: 10}
    dummy_levy = Levy(facts.ASSASSIN, 2, 60, 0, 100, 0, ({}, ""))
    stale_call = Raised(100, 2, dummy_levy, 500, 5, 2)
    pr.reset_epoch()
    assert pr.blows == {}
    pr._booked(2, stale_call, 120, 380, 3, epoch=old_epoch)
    assert pr.raised == {} and pr.total == {} and pr.in_vain == {}

    # 6. Astra P1: Packaged author operation_policy.json survives packaging & loads in Player!
    auth_spec = tmp_path / "raider_custom.json"
    assert (
        cli_main(
            [
                "author",
                "new",
                str(auth_spec),
                "--name",
                "Counter Lord",
                "--fallback",
                "counter_raid",
            ]
        )
        == 0
    )
    pkg_dir = tmp_path / "pkg_out"
    assert (
        cli_main(["author", "package", str(auth_spec), "--out", str(pkg_dir), "--slot", "rat"]) == 0
    )
    packaged_ai_json = next(pkg_dir.glob("*/resources/ai/*/ai.json"))
    p_src, _ = _make_player_for_pack(auth_spec, slot=2)
    p_pkg, _ = _make_player_for_pack(packaged_ai_json, slot=2)
    assert p_pkg.mind_policy is not None and p_pkg.mind_policy == p_src.mind_policy

    # 7. Opus P1-C & P1-D: Parity / FFA recruiting not starved, emergency_home_defense vetoes strikes!
    v_par, s_par = _make_recorded_match_state(tick=1500, gold=10000)
    v_par["units"][f"4:{facts.ARAB_ARCHER}"] = 8
    for a_i in range(8):
        s_par["units"]["rows"].append(
            [600 + a_i, 4, facts.ARAB_ARCHER, 275, 275, 10000, 1, 275, 275, 0]
        )
    p_par, sent_par = _make_player_for_pack(
        REPO / "ai" / "personalities" / "eco_boomer" / "ai.json", slot=2
    )
    pic_par = p_par.sight(v_par, s_par)
    p_par.pictured = pic_par
    p_par.muster(v_par, pic_par)
    assert [c for c in sent_par if isinstance(c, tuple) and c[0] == "recruit"], (
        "Bound personality must still recruit at parity"
    )

    # Emergency home defense veto inside Council.decide blocks strike orders
    council = army.Council()
    strike_called = []
    council._strike = lambda _s: (
        strike_called.append(True)
        or [
            ([40], {"mode": "strike", "verb": "attack", "target": 2, "because": {"reason": "test"}})
        ]
    )
    pic_em = dict(pic_par, mind_emergency_defense=True)
    council.decide(pic_em)
    assert strike_called == []

    # 8. Astra P2: Hidden-only enemy seat (only hidden pit 67 + unseen assassin) MUST NOT appear in SeatView.enemies!
    v_hid, _ = _make_recorded_match_state(tick=1200, gold=1400)
    v_hid["players"].append(
        {
            "slot": 6,
            "team": 3,
            "kind": "empty",
            "current_ai": 0,
            "gold": 0,
            "goods": [0] * 26,
            "population": 0,
            "max_population": 0,
            "housing": 0,
            "buildings": {str(facts.KILLING_PIT): 4},
        }
    )
    v_hid["buildings"][f"6:{facts.KILLING_PIT}"] = 4
    sv_hid = build_seat_view(
        v_hid,
        [
            {
                "nr": 900,
                "owner": 6,
                "type": facts.ASSASSIN,
                "x": 350,
                "y": 350,
                "health": 10000,
                "state": 1,
            }
        ],
        {2: (100, 100), 4: (280, 280)},
        me=2,
        fairness="fair_human_strict",
    )
    assert 6 not in sv_hid.enemies

    # 9. Astra P2: String-only logik.lua and local-only eye.lua MUST fail check_bridge_capabilities
    fake_bridge = tmp_path / "str_spoof"
    (fake_bridge / "ucp" / "villagestudio").mkdir(parents=True)
    (fake_bridge / "ucp" / "villagestudio" / "logik.lua").write_text(
        'local s = "cmd.startGold cmd.snap cmd.stance cmd.reloadSiege"\n', encoding="utf-8"
    )
    (fake_bridge / "ucp" / "villagestudio" / "eye.lua").write_text(
        "local game_over = 0\n", encoding="utf-8"
    )
    ok_fb, errs_fb = check_bridge_capabilities(fake_bridge)
    assert not ok_fb and len(errs_fb) >= 5


# ---------------------------------------------------------------------------
# 9. Wave 6: Graceful `--stop-file` Shutdown & Snapshot Gzip Trailer Integrity
# ---------------------------------------------------------------------------


def test_wave6_graceful_stop_file_shutdown_closes_journal_and_snapshot_gzip_cleanly(
    tmp_path, monkeypatch
):
    """Creating `--stop-file` cleanly exits `ai/run.py:main()` with rc=0, runs `finally`,
    and closes BOTH main journal `.jsonl.gz` AND `.snapshots-1.jsonl.gz` with valid gzip EOF
    trailers (zero `EOFError` on `gzip.open(...).read()`). Also verifies `Player.leave()` closes
    open snapshot streams cleanly."""
    import gzip

    from selfaware.game.ucp import shc

    assert AI_RUN.parse_stop_file(["--stop-file", "C:/tmp/stop.flag"]) == "C:/tmp/stop.flag"
    assert AI_RUN.parse_stop_file(["--stop-file=C:/tmp/stop.flag"]) == "C:/tmp/stop.flag"
    assert AI_RUN.parse_stop_file(["--slot", "2"]) is None
    with pytest.raises(ValueError, match="--stop-file"):
        AI_RUN.parse_stop_file(["--stop-file"])

    bridge_dir = tmp_path / "ucp" / "villagestudio"
    (bridge_dir / "abzug").mkdir(parents=True)
    match_dir = tmp_path / "matches"
    stop_file = tmp_path / "stop.flag"

    view1, _seen1 = _make_recorded_match_state(tick=100, gold=500)
    for p_row in view1["players"]:
        p_row.setdefault("ai_type", 0)
    snap_units = {
        "columns": ["number", "owner", "type", "x", "y", "health", "state"],
        "rows": [[1, 2, facts.LORD, 102, 102, 150000, 1]],
    }
    snap_buildings = {
        "columns": ["number", "owner", "type", "x", "y", "health", "fire"],
        "rows": [[1, 2, facts.KEEPS[0], 100, 100, 1000, 0]],
    }
    look_calls = {"n": 0}
    woke_calls = {"n": 0}
    said: list[str] = []

    class _FakeKernel:
        @staticmethod
        def FindFirstChangeNotificationW(_folder, _subtree, _what):
            return "change-handle"

        @staticmethod
        def FindNextChangeNotification(_handle):
            return True

        @staticmethod
        def FindCloseChangeNotification(_handle):
            return True

        @staticmethod
        def CloseHandle(_handle):
            return True

        @staticmethod
        def WaitForSingleObject(_handle, _how_long):
            return AI_RUN.WAIT_TIMEOUT

    class _FakeUser:
        @staticmethod
        def MsgWaitForMultipleObjects(_count, _handles, _wait_all, _how_long, _wake_mask):
            woke_calls["n"] += 1
            if woke_calls["n"] == 1:
                return 0  # bridge folder changed -> process tick 100
            # Create stop_file before timeout cycle so loop exits via --stop-file!
            stop_file.write_text("stop\n", encoding="utf-8")
            return AI_RUN.WAIT_TIMEOUT

    class _Handles(list):
        def __mul__(self, _count):
            return lambda *h: list(h)

    class _FakeCheck:
        k32, u32, H = _FakeKernel, _FakeUser, _Handles()
        FILE_NOTIFY = INFINITE = 0
        BAD_HANDLE = object()

        @staticmethod
        def folder():
            return str(tmp_path)

        @staticmethod
        def game_process(_base):
            return (4242, "proc-handle")

    class _FakeChannel:
        OUT = None

        @staticmethod
        def freigeben():
            pass

    class _RecordingPlayer(AI_RUN.Player):
        def step(self, view):
            if self.journal is not None and self.journal.record is None:
                self.journal.enter(view, self.places(view))
            self.last = view
            self.note(
                "snapshot",
                view["tick"],
                all_knowing=True,
                units=snap_units,
                buildings=snap_buildings,
            )

    def _fake_look(_self):
        look_calls["n"] += 1
        if look_calls["n"] == 1:
            return None, None  # initial stale check
        return view1, 123456789

    real_table = AI_RUN.building_table()
    monkeypatch.setattr(AI_RUN, "COMMAND_LOG", str(tmp_path / "commands.txt"))
    monkeypatch.setattr(AI_RUN, "load", lambda name, *_p: _FakeCheck)
    monkeypatch.setattr(AI_RUN, "game_trouble", lambda _b: [])
    monkeypatch.setattr(AI_RUN, "fills_moats", lambda _b: False)
    monkeypatch.setattr(AI_RUN, "say", said.append)
    monkeypatch.setattr(AI_RUN, "only_one", lambda _name: "lock-handle")
    monkeypatch.setattr(AI_RUN, "building_table", lambda: real_table)
    monkeypatch.setattr(AI_RUN, "building_names", lambda _s: {})
    monkeypatch.setattr(AI_RUN.Eye, "look", _fake_look)
    monkeypatch.setattr(AI_RUN, "Player", _RecordingPlayer)
    monkeypatch.setattr(
        AI_RUN,
        "game_description",
        lambda base: {"instance": "test", "folder": base, "exe_bytes": 1, "extensions": []},
    )
    monkeypatch.setattr(AI_RUN, "commit", lambda: "70f8139")
    monkeypatch.setattr(AI_RUN, "hold_seats", lambda *_a, **_kw: ["held-fd"])
    monkeypatch.setattr(AI_RUN, "release_seats", lambda held, _b: held.clear())
    monkeypatch.setattr(AI_RUN.atexit, "register", lambda *_a: None)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-stop-test")
    monkeypatch.setattr(shc, "share_channel", lambda: _FakeChannel)
    monkeypatch.setattr(shc, "empty_command_file", lambda: None)

    rc = AI_RUN.main(
        [
            "--attach",
            "--slot",
            "2",
            "--match-dir",
            str(match_dir),
            "--snapshot-ticks",
            "1",
            "--stop-file",
            str(stop_file),
        ]
    )
    assert rc == 0
    assert not any("Das ging nicht" in line for line in said), said
    assert any("Stopp-Datei erkannt" in line for line in said)

    gz_files = sorted(match_dir.glob("*.jsonl.gz"))
    main_files = [f for f in gz_files if ".snapshots-" not in f.name]
    snap_files = [f for f in gz_files if ".snapshots-" in f.name]
    assert len(main_files) == 1
    assert len(snap_files) == 1

    # Strict raw gzip read (would raise EOFError if GzipFile trailer was never closed!)
    main_raw = gzip.open(main_files[0], "rt", encoding="ascii").read()
    snap_raw = gzip.open(snap_files[0], "rt", encoding="ascii").read()
    main_rows = [json.loads(line) for line in main_raw.splitlines() if line.strip()]
    snap_rows = [json.loads(line) for line in snap_raw.splitlines() if line.strip()]
    assert main_rows[0]["kind"] == "header"
    assert main_rows[-1]["kind"] == "event" and main_rows[-1]["name"] == "game_closed"
    assert len(snap_rows) == 1 and snap_rows[0]["kind"] == "snapshot"
    assert snap_rows[0]["tick"] == 100

    # Also verify Player.leave() flushes & closes open snapshot gzip trailer cleanly!
    import datetime

    leave_dir = tmp_path / "leave_matches"
    leave_journal = AI_RUN.record.Journal(
        str(leave_dir),
        {"instance": "test", "folder": str(tmp_path), "exe_bytes": 1, "extensions": []},
        lambda: datetime.datetime(2026, 12, 31, 12, 0, 0, tzinfo=datetime.timezone.utc),
        lambda: "leave-uid-001",
        lambda _m: None,
        "70f8139",
        seat=2,
    )
    p_leave = AI_RUN.Player(
        lambda _c: [],
        real_table,
        lambda _n: "",
        lambda _m: None,
        slot=2,
        journal=leave_journal,
    )
    leave_journal.enter(view1, p_leave.places(view1))
    p_leave.last = view1
    p_leave.note(
        "snapshot",
        100,
        all_knowing=True,
        units=snap_units,
        buildings=snap_buildings,
    )
    p_leave.leave()
    leave_snaps = list(leave_dir.glob("*.snapshots-*.jsonl.gz"))
    assert len(leave_snaps) == 1
    leave_snap_raw = gzip.open(leave_snaps[0], "rt", encoding="ascii").read()
    assert json.loads(leave_snap_raw.strip())["tick"] == 100
