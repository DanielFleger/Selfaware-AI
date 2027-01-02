"""Unit & integration tests for `tools/live_council.py` (strictly zero game launches)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tools import live_council as lc

# ---------------------------------------------------------------------------
# 1. 20-Setup Live Council & 27-Map Pool Disk Verification
# ---------------------------------------------------------------------------


def test_council_has_exact_20_setups_covering_all_tiers_balances_and_formats():
    assert len(lc.COUNCIL_SETUPS) == 20
    ids = [s.setup_id for s in lc.COUNCIL_SETUPS]
    assert ids == list(range(1, 21))
    assert len({s.slug for s in lc.COUNCIL_SETUPS}) == 20

    # All 4 gold tiers covered
    golds = {s.start_gold for s in lc.COUNCIL_SETUPS}
    assert golds == {0, 500, 3000, 10000}

    # Both balances covered
    balances = {s.balance for s in lc.COUNCIL_SETUPS}
    assert balances == {"vanilla", "ascension"}

    # All 7 formats with exact expected counts
    format_counts: dict[str, int] = {}
    for s in lc.COUNCIL_SETUPS:
        format_counts[s.match_format] = format_counts.get(s.match_format, 0) + 1
    assert format_counts == {
        "1v1": 5,
        "1v2": 3,
        "1v3": 4,
        "1v4": 2,
        "2v2": 2,
        "3v3": 2,
        "4v4": 2,
    }

    # Crown 1v3 3x Wolf 10k benchmarks on Vanilla (9) and Ascension (10)
    crown_van = lc.get_setup(9)
    crown_asc = lc.get_setup(10)
    assert crown_van.crown_benchmark and crown_asc.crown_benchmark
    assert crown_van.balance == "vanilla" and crown_asc.balance == "ascension"
    assert crown_van.start_gold == 10000 and crown_asc.start_gold == 10000
    assert crown_van.map_name == "Green Haven.map" and crown_asc.map_name == "Green Haven.map"
    assert crown_van.opponents == ("Wolf", "Wolf", "Wolf")
    assert crown_asc.opponents == ("Wolf", "Wolf", "Wolf")

    # Setup 5: 1v1 vs SamurAI b1d9e1dd baseline
    s5 = lc.get_setup(5)
    assert s5.match_format == "1v1"
    assert s5.opponent_kind == "samurai_baseline"
    assert s5.opponents == ("SamurAI b1d9e1dd",)
    assert s5.start_gold == 10000 and s5.balance == "vanilla"

    # Allied team setups (15..20) place contenders on opposite side from opponents
    for sid in range(15, 21):
        st = lc.get_setup(sid)
        assert len(st.contender_seats) == len(st.opponents)
        assert set(st.contender_corners).isdisjoint(set(st.opponent_corners))
        assert max(st.contender_corners) <= 4
        assert min(st.opponent_corners) >= 5


def test_all_council_and_27_tournament_maps_exist_in_both_hillclimb_dirs():
    assert len(lc.TOURNAMENT_MAPS) == 27
    verdict = lc.verify_council_maps()
    assert verdict["ok"], f"Missing maps in Hillclimb instances: {verdict['missing_by_balance']}"
    assert verdict["tournament_pool_size"] == 27
    assert verdict["missing_by_balance"]["vanilla"] == []
    assert verdict["missing_by_balance"]["ascension"] == []

    # Verify every setup's map explicitly exists in BOTH Hillclimb-Vanilla and Hillclimb-Ascension
    for setup in lc.COUNCIL_SETUPS:
        for bal, inst_dir in lc.HILLCLIMB_INSTANCES.items():
            assert (inst_dir / "maps" / setup.map_name).is_file(), (
                f"Setup {setup.setup_id} map {setup.map_name!r} missing in {bal}"
            )


def test_tournament_map_rotation_covers_full_27_map_pool_cleanly():
    s2 = lc.get_setup(2)  # 1v1 Tournament setup
    seen_1v1 = {lc.rotate_tournament_map(s2, r) for r in range(27)}
    assert seen_1v1 == set(lc.TOURNAMENT_MAPS)

    s11 = lc.get_setup(11)  # 1v3 Tournament setup (4 players)
    seen_4p = {lc.rotate_tournament_map(s11, r) for r in range(len(lc.TOURNAMENT_MAPS_4P_PLUS))}
    assert seen_4p == set(lc.TOURNAMENT_MAPS_4P_PLUS)

    s1 = lc.get_setup(1)  # Green Haven benchmark never rotates away
    assert all(lc.rotate_tournament_map(s1, r) == "Green Haven.map" for r in range(10))


# ---------------------------------------------------------------------------
# 2. Seed Generation & Rust PersonalityProfile Competence Floors
# ---------------------------------------------------------------------------


def test_seed_gen_creates_16_diverse_rust_validated_contenders(tmp_path: Path):
    res = lc.seed_generation(tmp_path, gen=0, seed=20270102)
    assert res["contender_count"] == 16
    assert len(res["contender_ids"]) == 16
    assert len(set(res["contender_ids"])) == 16
    assert "champion" in res["contender_ids"]
    assert res["mean_pairwise_diversity"] > 0.15

    contenders = lc.load_generation_contenders(tmp_path, 0)
    assert len(contenders) == 16

    seen_vectors: set[tuple[float, ...]] = set()
    for prof in contenders:
        assert prof["schema_version"] == lc.PROFILE_SCHEMA_VERSION
        assert lc.check_competence_floors(prof) == []
        # Explicit spot checks of core Rust competence floors
        assert prof["tower_investment_bias"] >= 0.35
        assert prof["moat_roi_multiplier"] >= 0.25
        assert prof["granary_ring_priority"] >= 0.30
        assert prof["enclose_perimeter_max_tiles"] >= 40
        assert prof["weapon_prod_vs_merc_bias"] >= 0.20
        assert prof["payback_max_months"] >= 3.0
        assert prof["risk_quantile"] >= 0.15
        assert prof["counter_adaptation_weight"] >= 0.35
        assert prof["defence_chest_coverage"] >= 0.25
        assert prof["fear_factor_combat_target"] >= 0
        assert prof["role_affinity"]["ranged_dps"] >= 0.35
        assert prof["role_affinity"]["siege_breach"] >= 0.35
        for role_val in prof["role_affinity"].values():
            assert role_val >= 0.20

        verdict = lc.validate_profile_with_rust(prof)
        assert verdict["valid"] is True
        assert verdict["abi_version"] == 5
        assert verdict["clamp_notes"] == []
        seen_vectors.add(lc.profile_knob_vector(prof))

    assert len(seen_vectors) == 16


def test_competence_floor_blocks_lobotomized_knobs():
    hostile = {
        "id": "lobotomized_test",
        "tower_investment_bias": 0.0,
        "moat_roi_multiplier": -4.0,
        "granary_ring_priority": 0.0,
        "enclose_perimeter_max_tiles": 0,
        "weapon_prod_vs_merc_bias": 0.0,
        "payback_max_months": 0.5,
        "risk_quantile": 0.01,
        "counter_adaptation_weight": 0.0,
        "defence_chest_coverage": 0.0,
        "fear_factor_eco_target": -9,
        "fear_factor_combat_target": -5,
        "role_affinity": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    }
    verdict = lc.validate_profile_with_rust(hostile)
    clean = verdict["profile"]
    assert verdict["valid"] is True
    assert len(verdict["clamp_notes"]) >= 10
    assert lc.check_competence_floors(clean) == []
    assert clean["tower_investment_bias"] == pytest.approx(0.35)
    assert clean["role_affinity"]["ranged_dps"] == pytest.approx(0.35)
    assert clean["role_affinity"]["siege_breach"] == pytest.approx(0.35)
    assert clean["enclose_perimeter_max_tiles"] == 40
    assert clean["fear_factor_combat_target"] == 0


# ---------------------------------------------------------------------------
# 3. 8-Metric Live Scorecard (`score-eye`)
# ---------------------------------------------------------------------------


def _build_synthetic_eye(
    *,
    tick: int = 18000,
    won: bool = True,
    gold: int = 950,
    euro_xbow: int = 24,
    euro_pike: int = 14,
    euro_sword: int = 10,
    fletchers: int = 4,
    blacksmiths: int = 2,
    armourers: int = 2,
    tanners: int = 1,
    square_towers: int = 2,
    round_towers: int = 2,
    ballistas: int = 2,
    mangonels: int = 2,
    catapults: int = 3,
    trebuchets: int = 2,
    shields: int = 4,
    engineers: int = 12,
    gatehouses: int = 2,
    drawbridges: int = 1,
    killing_pits: int = 6,
) -> dict:
    goods_p1 = [0] * 24
    goods_p1[lc.EYE_GOLD_GOODS_INDEX] = gold
    goods_p1[17] = 12  # crossbows in armory
    goods_p1[21] = 8  # swords in armory

    units = {
        f"1:{lc.UT_LORD}": 1,
        f"1:{lc.UT_E_XBOW}": euro_xbow,
        f"1:{lc.UT_E_PIKE}": euro_pike,
        f"1:{lc.UT_E_SWORD}": euro_sword,
        f"1:{lc.UT_A_HARCHER}": 18,
        f"1:{lc.UT_E_ENGINEER}": engineers,
        f"1:{lc.UT_S_BALLISTA}": ballistas,
        f"1:{lc.UT_S_MANGONEL}": mangonels,
        f"1:{lc.UT_S_CATAPULT}": catapults,
        f"1:{lc.UT_S_TREBUCHET}": trebuchets,
        f"1:{lc.UT_S_SHIELD}": shields,
    }
    buildings = {
        f"1:{lc.BT_STONEKEEP}": 1,
        f"1:{lc.BT_BARRACKS}": 1,
        f"1:{lc.BT_ARMORY}": 1,
        f"1:{lc.BT_ENGINEERSGUILD}": 1,
        f"1:{lc.BT_FLETCHER}": fletchers,
        f"1:{lc.BT_BLACKSMITH}": blacksmiths,
        f"1:{lc.BT_ARMOURER}": armourers,
        f"1:{lc.BT_TANNER}": tanners,
        f"1:{lc.BT_TOWER4}": square_towers,
        f"1:{lc.BT_TOWER5}": round_towers,
        # Intentionally also present in buildings to verify no double counting
        f"1:{lc.BT_BALLISTA}": ballistas,
        f"1:{lc.BT_MANGONEL}": mangonels,
        f"1:{lc.BT_GATEHOUSELARGE}": gatehouses,
        f"1:{lc.BT_DRAWBRIDGE}": drawbridges,
        f"1:{lc.BT_KILLINGPIT}": killing_pits,
        f"1:{lc.BT_PITCHDITCH}": 4,
    }

    p1 = {
        "slot": 1,
        "team": 1,
        "human_entry": 1,
        "current_ai": 0,
        "population": 92,
        "housing": 104,
        "army": euro_xbow + euro_pike + euro_sword + 18,
        "alive": 1 if won else 0,
        "winning_team": 1 if won else 0,
        "lord_killed_by": 0 if won else 2,
        "troops_killed": 180,
        "troops_lost": 60,
        "pending_start_gold": 0,
        "goods": goods_p1,
    }
    p2 = {
        "slot": 2,
        "team": 2,
        "human_entry": -1,
        "current_ai": 4,
        "population": 0 if won else 80,
        "housing": 0 if won else 88,
        "army": 0 if won else 65,
        "alive": 0 if won else 1,
        "winning_team": 0 if won else 1,
        "lord_killed_by": 1 if won else 0,
        "troops_killed": 60,
        "troops_lost": 180,
        "pending_start_gold": 0,
        "goods": [0] * 24,
    }
    return {
        "tick": tick,
        "view": 14,
        "game_over": 1,
        "seed": 123456,
        "map": "Green Haven",
        "players": [p1, p2],
        "units": units,
        "buildings": buildings,
    }


def test_score_eye_computes_exact_8_metric_live_scorecard(tmp_path: Path):
    eye = _build_synthetic_eye()
    eye_path = tmp_path / "eye.json"
    eye_path.write_text(json.dumps(eye), encoding="utf-8")

    telemetry = {"peak_army": 110, "wall_tiles": 60, "moat_tiles": 35}
    tel_path = tmp_path / "telemetry.json"
    tel_path.write_text(json.dumps(telemetry), encoding="utf-8")

    card = lc.score_eye_file(eye_path, slot=1, telemetry_path=tel_path)
    assert len(card.metrics) == 8
    assert sum(m.weight for m in card.metrics) == pytest.approx(1.0)
    by_key = {m.key: m for m in card.metrics}
    assert set(by_key.keys()) == set(lc.SCORECARD_WEIGHTS.keys())

    assert card.outcome == "WIN"
    assert by_key["win_survival"].score == 100.0
    assert by_key["peak_army"].raw_value == 110
    assert by_key["euro_barracks_troops"].raw_value == 48
    assert by_key["weapon_workshops"].raw_value == 9
    # Verified no double counting of ballistas/mangonels appearing in both units & buildings
    assert by_key["towers_and_emplacements"].raw_value == {
        "towers": 4,
        "ballistas": 2,
        "mangonels": 2,
    }
    assert by_key["field_siege_engines"].raw_value == 5
    assert by_key["idle_gold_discipline"].score == 100.0
    assert by_key["wall_moat_integrity"].score >= 95.0
    assert card.composite_score > 90.0

    # Hoarding huge unspent gold + losing must score strictly lower
    hoarder_eye = _build_synthetic_eye(
        won=False,
        gold=18000,
        euro_xbow=0,
        euro_pike=0,
        euro_sword=0,
        fletchers=0,
        blacksmiths=0,
        armourers=0,
        tanners=0,
        square_towers=0,
        round_towers=0,
        ballistas=0,
        mangonels=0,
        catapults=0,
        trebuchets=0,
        shields=0,
        engineers=0,
        gatehouses=0,
        drawbridges=0,
        killing_pits=0,
    )
    weak_card = lc.compute_live_scorecard(hoarder_eye, slot=1)
    assert weak_card.outcome == "LOSS"
    assert weak_card.composite_score < 20.0
    weak_by_key = {m.key: m for m in weak_card.metrics}
    assert weak_by_key["idle_gold_discipline"].score < 15.0

    table = lc.format_scorecard_table(card)
    assert "Composite Scorecard" in table
    assert "Manned Towers + Ballistas/Mangonels" in table


# ---------------------------------------------------------------------------
# 4. Evolutionary Generation Selection (`evolve`)
# ---------------------------------------------------------------------------


def test_evolve_keeps_top_8_drops_bottom_8_spawns_16_valid_diverse_children(tmp_path: Path):
    seed_info = lc.seed_generation(tmp_path, gen=0, seed=20270102)
    ids = seed_info["contender_ids"]
    assert len(ids) == 16

    # Write deterministic live match results where first 8 have higher win rates / scorecards
    g0_dir = lc.gen_dir_path(tmp_path, 0)
    results_lines: list[str] = []
    for idx, cid in enumerate(ids):
        is_top = idx < 8
        score_val = 92.0 - idx * 3.0
        for m_idx in range(4):
            won = is_top and (m_idx < 3 or idx < 4)
            results_lines.append(
                json.dumps(
                    {
                        "contender_id": cid,
                        "setup_id": 9 if m_idx % 2 == 0 else 10,
                        "outcome": "WIN" if won else "LOSS",
                        "won": won,
                        "scorecard": {
                            "composite_score": score_val,
                            "metrics": [
                                {"key": k, "score": score_val} for k in lc.SCORECARD_WEIGHTS
                            ],
                        },
                    }
                )
            )
    (g0_dir / "results.jsonl").write_text("\n".join(results_lines) + "\n", encoding="utf-8")

    summary = lc.advance_generation(
        tmp_path,
        gen=0,
        children_per_survivor=2,
        keep_top=8,
        rng_seed=424242,
        dry_run=False,
    )
    assert summary["evaluation_mode"] == "live_results"
    assert len(summary["survivors"]) == 8
    assert len(summary["dropped"]) == 8
    assert set(summary["survivors"]) == set(ids[:8])
    assert set(summary["dropped"]) == set(ids[8:])
    assert len(summary["children_generated"]) == 16
    assert len(summary["next_roster_ids"]) == 16
    assert summary["diversity_next"] > 0.15

    # Verify every child in gen_001 passes Rust competence floors and differs from its parent
    gen0_by_id = {c["id"]: c for c in lc.load_generation_contenders(tmp_path, 0)}
    gen1 = lc.load_generation_contenders(tmp_path, 1)
    assert len(gen1) == 16
    children_by_parent: dict[str, list[dict]] = {}
    for child in gen1:
        assert lc.check_competence_floors(child) == []
        verdict = lc.validate_profile_with_rust(child)
        assert verdict["valid"] is True
        assert verdict["clamp_notes"] == []
        parent = gen0_by_id[child["parent_id"]]
        dist_parent = lc.knob_distance(
            lc.profile_knob_vector(child), lc.profile_knob_vector(parent)
        )
        assert dist_parent >= lc.MIN_MUTATION_DISTANCE
        children_by_parent.setdefault(child["parent_id"], []).append(child)

    # Exactly 2 distinct children per survivor
    assert set(children_by_parent.keys()) == set(summary["survivors"])
    for siblings in children_by_parent.values():
        assert len(siblings) == 2
        dist_sib = lc.knob_distance(
            lc.profile_knob_vector(siblings[0]), lc.profile_knob_vector(siblings[1])
        )
        assert dist_sib >= lc.MIN_MUTATION_DISTANCE

    # Leaderboard Markdown & JSON written cleanly
    lb_md = Path(summary["leaderboard_md"])
    assert lb_md.is_file()
    md_txt = lb_md.read_text(encoding="utf-8")
    assert "Generation 000" in md_txt
    assert "SURVIVED" in md_txt and "DROPPED" in md_txt
    assert "gen_001" in md_txt


def test_evolve_dry_run_and_fail_closed_without_live_results(tmp_path: Path):
    lc.seed_generation(tmp_path, gen=0)

    # Non-dry-run without live results MUST fail closed
    with pytest.raises(RuntimeError, match="No live match results"):
        lc.advance_generation(tmp_path, gen=0, dry_run=False)

    # Dry-run succeeds deterministically via Rust offline proxy and supports children_per_survivor=1
    summary = lc.advance_generation(
        tmp_path,
        gen=0,
        children_per_survivor=1,
        keep_top=8,
        rng_seed=99,
        dry_run=True,
    )
    assert summary["evaluation_mode"] == "dry_run_offline"
    assert len(summary["survivors"]) == 8
    assert len(summary["dropped"]) == 8
    assert len(summary["children_generated"]) == 8
    assert len(summary["next_roster_ids"]) == 16

    # Top-4 elites x 2 children + 8 preserved survivors = 16 contenders
    elite_summary = lc.advance_generation(
        tmp_path,
        gen=1,
        children_per_survivor=2,
        keep_top=8,
        top_elites=4,
        rng_seed=101,
        dry_run=True,
    )
    assert len(elite_summary["survivors"]) == 8
    assert len(elite_summary["children_generated"]) == 8
    assert len(elite_summary["next_roster_ids"]) == 16


def test_vorn_txt_and_authorization_guards_fail_closed_before_launch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    lc.seed_generation(tmp_path / "council", gen=0)
    champ = tmp_path / "council" / "gen_000" / "champion.json"

    fake_inst = tmp_path / "FakeHillclimb"
    (fake_inst / "maps").mkdir(parents=True)
    (fake_inst / "ucp" / "villagestudio").mkdir(parents=True)
    (fake_inst / "Stronghold Crusader.exe").write_bytes(b"MZ")
    (fake_inst / "maps" / "Green Haven.map").write_bytes(b"MAP")
    (fake_inst / "ucp" / "villagestudio" / "logik.lua").write_text(
        "\n".join(lc.REQUIRED_LOGIK_MARKERS), encoding="utf-8"
    )
    vorn_file = fake_inst / "ucp" / "villagestudio" / "vorn.txt"
    vorn_file.write_text("keep front\n", encoding="utf-8")

    def _forbid_popen(*_args, **_kwargs):
        raise AssertionError("subprocess.Popen must not be reached when guards fail!")

    monkeypatch.setattr(subprocess, "Popen", _forbid_popen)

    # Fails closed if vorn.txt is present during unattended run
    with pytest.raises(RuntimeError, match="vorn.txt"):
        lc.run_setup(
            9,
            champ,
            dry_run=False,
            inst_dir=fake_inst,
            authorized_note="user approved",
            remove_vorn=False,
        )

    # Removing vorn.txt then failing closed without permit or --authorized note
    vorn_file.unlink()
    with pytest.raises(RuntimeError, match="partie_freigabe"):
        lc.run_setup(
            9,
            champ,
            dry_run=False,
            inst_dir=fake_inst,
            permit_path=tmp_path / "missing_permit.json",
            authorized_note=None,
        )


# ---------------------------------------------------------------------------
# 5. `run-setup --dry-run`, Safety Checks, PID Isolation & CLI Smoke
# ---------------------------------------------------------------------------


def test_run_setup_dry_run_validates_launch_plan_without_spawning_exe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    lc.seed_generation(tmp_path, gen=0)
    champ_path = lc.gen_dir_path(tmp_path, 0) / "champion.json"

    def _forbid_popen(*_args, **_kwargs):
        raise AssertionError("subprocess.Popen MUST NEVER be called during --dry-run!")

    monkeypatch.setattr(subprocess, "Popen", _forbid_popen)

    for sid in (5, 9, 10, 19):
        result = lc.run_setup(sid, champ_path, dry_run=True, max_ticks=25000)
        assert result["dry_run"] is True
        assert result["launched"] is False
        plan = result["plan"]
        assert plan["rust_validation"]["valid"] is True
        assert plan["readiness"]["ok"] is True
        assert plan["readiness"]["exe_exists"] is True
        assert plan["readiness"]["map_exists"] is True
        assert plan["readiness"]["logik_compatible"] is True
        assert plan["safety"]["balance_configs_readonly"] is True
        assert plan["safety"]["clear_befehl_before_launch"] is True
        assert plan["safety"]["pid_isolation"] == "spawned_child_only"
        assert plan["safety"]["forbid_image_kill"] is True
        assert plan["game_cmd"][0].endswith("Stronghold Crusader.exe")
        assert "--ucp-allow-multiple-instances" in plan["game_cmd"]

        sg = plan["bridge_commands"]["start_gold"]["startGold"]
        assert sg["gold"] == lc.get_setup(sid).start_gold
        assert sg["human"] == sg["computer"] == lc.get_setup(sid).start_gold
        assert sg["balance"] == "noAdvantage"
        assert plan["bridge_commands"]["match_setup"]["ausgleich"] == lc.FAIR_AUSGLEICH_VALUE

        assert "--profile" in plan["ai_cmd"]
        assert "--seat-profile" in plan["ai_cmd"]
        if sid == 5:
            assert plan["baseline_opponent"] is not None
            assert plan["baseline_opponent"]["commit"] == "b1d9e1dd"
            assert plan["baseline_opponent"]["slot"] == 2
            assert "--also" in plan["ai_cmd"]
        if sid == 10:
            assert "--rules-preset" in plan["ai_cmd"]
        if sid == 19:
            assert plan["bridge_commands"]["match_setup"]["menschen"] == 4
            assert plan["bridge_commands"]["match_setup"]["gegner"] == 4
            assert plan["bridge_commands"]["match_setup"]["mensch_teams"] == [1, 1, 1, 1]
            assert plan["bridge_commands"]["match_setup"]["teams"] == [2, 2, 2, 2]
            assert "--also" in plan["ai_cmd"]


def test_pid_isolation_terminates_only_the_spawned_child_handle():
    class _FakeProc:
        def __init__(self, pid: int, *, hang_on_terminate: bool = False) -> None:
            self.pid = pid
            self.returncode: int | None = None
            self.hang_on_terminate = hang_on_terminate
            self.events: list[str] = []

        def poll(self) -> int | None:
            return self.returncode

        def terminate(self) -> None:
            self.events.append("terminate")
            if not self.hang_on_terminate:
                self.returncode = 0

        def kill(self) -> None:
            self.events.append("kill")
            self.returncode = -9

        def wait(self, timeout: float | None = None) -> int:
            self.events.append(f"wait:{timeout}")
            if self.returncode is None:
                raise subprocess.TimeoutExpired(cmd="fake", timeout=timeout or 1.0)
            return self.returncode

    clean_proc = _FakeProc(pid=42424)
    out_clean = lc.safe_terminate_spawned_process(clean_proc, timeout_s=1.0)
    assert out_clean == {"pid": 42424, "action": "terminated", "returncode": 0}
    assert clean_proc.events == ["terminate", "wait:1.0"]

    hung_proc = _FakeProc(pid=52525, hang_on_terminate=True)
    out_hung = lc.safe_terminate_spawned_process(hung_proc, timeout_s=1.0)
    assert out_hung == {"pid": 52525, "action": "killed", "returncode": -9}
    assert hung_proc.events == ["terminate", "wait:1.0", "kill", "wait:1.0"]

    assert lc.safe_terminate_spawned_process(None) == {
        "pid": None,
        "action": "none",
        "returncode": None,
    }


def test_cli_subcommands_end_to_end_offline(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # list-setups
    assert lc.main(["list-setups", "--json"]) == 0
    list_doc = json.loads(capsys.readouterr().out)
    assert len(list_doc["setups"]) == 20
    assert list_doc["maps_verified"]["ok"] is True

    # seed-gen
    assert lc.main(["seed-gen", "--council-dir", str(tmp_path), "--json"]) == 0
    seed_doc = json.loads(capsys.readouterr().out)
    assert seed_doc["contender_count"] == 16

    # run-setup --dry-run
    champ = tmp_path / "gen_000" / "champion.json"
    assert (
        lc.main(
            [
                "run-setup",
                "--setup",
                "9",
                "--profile",
                str(champ),
                "--dry-run",
                "--max-ticks",
                "25000",
            ]
        )
        == 0
    )
    run_doc = json.loads(capsys.readouterr().out)
    assert run_doc["dry_run"] is True and run_doc["launched"] is False

    # score-eye
    eye_file = tmp_path / "sample_eye.json"
    eye_file.write_text(json.dumps(_build_synthetic_eye()), encoding="utf-8")
    assert lc.main(["score-eye", "--eye", str(eye_file), "--slot", "1", "--json"]) == 0
    score_doc = json.loads(capsys.readouterr().out)
    assert len(score_doc["metrics"]) == 8

    # evolve --dry-run
    assert (
        lc.main(
            [
                "evolve",
                "--gen",
                "0",
                "--children-per-survivor",
                "2",
                "--council-dir",
                str(tmp_path),
                "--dry-run",
                "--json",
            ]
        )
        == 0
    )
    evo_doc = json.loads(capsys.readouterr().out)
    assert len(evo_doc["survivors"]) == 8
    assert len(evo_doc["dropped"]) == 8
    assert len(evo_doc["children_generated"]) == 16
    assert Path(evo_doc["leaderboard_md"]).is_file()
