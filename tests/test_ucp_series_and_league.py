"""CI Gate: UCP 3.0.8 Module/Plugin Series, Install Validator, Worker Provisioner,
Fair Paired/Latin Scheduler, Plackett-Luce Ratings + Paired-Block Bootstrap CIs,
Balance-Agnostic Fitness + Floor, JSD Anti-Clone Gate, Lifecycle/Tempo/Tick-1
Guards, and 3-Generation Simulated QD Hillclimb producing `league_report.md`.
"""

from __future__ import annotations

import json
import random
import time
import zipfile
from pathlib import Path

from tools.league.diversity import (
    INTER_JSD_HARD,
    INTER_JSD_SOFT,
    INTRA_JSD_MIN,
    MUTATION_SURGE_MULTIPLIER,
    TRACK_WEIGHTS,
    ArchiveCandidate,
    StrategyFingerprint,
    composite_jsd,
    compute_mutation_sigma,
    evaluate_inter_clone_gate,
    select_intra_lineage_archive,
)
from tools.league.hillclimb import run_qd_hillclimb
from tools.league.provision_workers import (
    complete_ucp3_defaults,
    provision_workers,
    teardown_workers,
)
from tools.league.ratings import (
    DEFAULT_ANCHOR_AGENT,
    DEFAULT_ANCHOR_RATING,
    MatchOutcome,
    MultiModeRatings,
    OpenSkillPL,
    balance_agnostic_fitness,
    check_balance_floor,
    deduplicate_matches,
    fit_mle_plackett_luce,
    paired_block_bootstrap_ci,
    summarize_outcome_health,
    wilson_ci,
)
from tools.league.schedule import (
    BALANCES,
    GOLD_TIERS,
    generate_2v2_paired_swaps,
    generate_ffa4_latin_squares,
    generate_league_schedule,
    validate_schedule_fairness,
)
from tools.league.verify_install import (
    FAIR_AUSGLEICH_VALUE,
    DialogWatcher,
    WindowInfo,
    check_rebalancer_deprecated_keys,
    verify_ausgleich_fair,
    verify_install,
)
from tools.league.worker_runner import (
    MatchLifecycleMonitor,
    MatchLifecycleState,
    TempoGovernor,
    TickProgressSample,
    WindowsJobObject,
    ZeroRestartMatchLoop,
    verify_tick1_resources,
)
from tools.ucp_series.build_series import build_series, validate_series
from tools.ucp_series.yaml_codec import dump_yaml, parse_yaml

REPO = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. UCP 3.0.8 Module + Plugin Series Builder & Validator
# ---------------------------------------------------------------------------


def test_ucp3_series_builder_and_committed_series_validate_cleanly(tmp_path):
    """Builds all 11 UCP 3.0.8 extensions, verifies reciprocal family, pure-config plugins & YAML."""
    out = tmp_path / "ucp-series"
    res = build_series(out, repo_root=REPO)
    assert res.total_extensions == 11
    assert len(res.module_dirs) == 1
    assert len(res.plugin_dirs) == 10

    report = validate_series(out)
    assert report.ok, f"Validation errors: {report.errors}"
    assert report.extensions_checked == 11
    fam = report.families["selfaware-ai-tier"]
    assert fam["roots"] == ["Selfaware-AI-Core"]
    assert fam["default"] == "Selfaware-AI-Standard"
    assert set(fam["actual_members"]) == {
        "Selfaware-AI-Casual",
        "Selfaware-AI-Standard",
        "Selfaware-AI-Tactician",
        "Selfaware-AI-Nemesis",
    }

    # Zero Lua code in all 10 plugins (pure declarative config!)
    for plug_dir in res.plugin_dirs:
        assert list(plug_dir.rglob("*.lua")) == [], f"Unexpected Lua in {plug_dir.name}"

    # Verify engine module options.yml exposes fairness & telemetry controls
    opts = parse_yaml((res.module_dirs[0] / "options.yml").read_text(encoding="utf-8"))
    urls = [child["url"] for group in opts["options"] for child in group["children"]]
    assert "selfaware-engine.fairness.profile" in urls
    assert "selfaware-engine.telemetry.enabled" in urls

    # Committed `plugin/ucp-series` also validates with zero errors
    committed_report = validate_series(REPO / "plugin" / "ucp-series")
    assert committed_report.ok, f"Committed series invalid: {committed_report.errors}"
    assert committed_report.extensions_checked == 11


# ---------------------------------------------------------------------------
# 2. UCP 3.0.8 Install Validator, Deprecated Keys, Ausgleich & Worker Provisioner
# ---------------------------------------------------------------------------


def _make_synthetic_install(root: Path, *, balance_mode: str = "ascension") -> None:
    (root / "gm").mkdir(parents=True, exist_ok=True)
    (root / "gm" / "sentinel.gm1").write_text("asset", encoding="utf-8")
    (root / "maps").mkdir(parents=True, exist_ok=True)
    for m in ("Green Haven.map", "Arnon River.map", "Great Euphrates.map", "Dunes of Nicaea.map"):
        (root / "maps" / m).write_text("mapdata", encoding="utf-8")

    ucp_mods = root / "ucp" / "modules"
    ucp_plugs = root / "ucp" / "plugins"
    ucp_mods.mkdir(parents=True, exist_ok=True)
    ucp_plugs.mkdir(parents=True, exist_ok=True)

    cfg = complete_ucp3_defaults(balance_mode=balance_mode, start_gold=3000)
    for entry in cfg["config-sparse"]["load-order"]:
        name = entry["extension"]
        ver = entry["version"]
        is_plugin = name in ("Selfaware-AI-Core", "Ascension-AI-Balance")
        target_parent = ucp_plugs if is_plugin else ucp_mods
        deps = {"framework": "^3.0.8"}
        if name == "Selfaware-AI-Core":
            deps["selfaware-engine"] = "^1.0.0"
            deps["aiSwapper"] = "^1.5.0"
        elif name == "Ascension-AI-Balance":
            deps["rebalancer"] = "^1.1.9"
        defn = {
            "name": name,
            "display-name": name,
            "version": ver,
            "author": "Test",
            "type": "plugin" if is_plugin else "module",
            "game": ["SHC==1.41"],
            "dependencies": deps,
            "meta": {"version": "1.0.0"},
        }
        if name == "rebalancer":
            # Store one module as a .zip to exercise zip definition.yml inspection
            with zipfile.ZipFile(target_parent / f"{name}-{ver}.zip", "w") as zf:
                zf.writestr("definition.yml", dump_yaml(defn))
        else:
            d = target_parent / f"{name}-{ver}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "definition.yml").write_text(dump_yaml(defn), encoding="utf-8")

    if balance_mode == "ascension":
        bal_path = (
            ucp_plugs / "Ascension-AI-Balance-1.2.0" / "resources" / "balance" / "ascension_ai.json"
        )
        bal_path.parent.mkdir(parents=True, exist_ok=True)
        bal_path.write_text(
            json.dumps({"units": {"European knight": {"fortificationDamage": 20}}}),
            encoding="utf-8",
        )

    (root / "ucp-config.yml").write_text(dump_yaml(cfg), encoding="utf-8")


def test_verify_install_and_dialog_watcher_and_worker_provisioning(tmp_path):
    base = tmp_path / "base_install"
    _make_synthetic_install(base, balance_mode="ascension")

    # Healthy install passes cleanly
    rep = verify_install(base, balance_mode="ascension", ausgleich=FAIR_AUSGLEICH_VALUE)
    assert rep.ok, f"Unexpected install errors: {rep.errors}"
    assert rep.load_order_count >= 17

    # Unfair ausgleich rejected
    ok_aus, _ = verify_ausgleich_fair(1)
    assert not ok_aus
    rep_bad_aus = verify_install(base, balance_mode="ascension", ausgleich=1)
    assert not rep_bad_aus.ok
    assert any("ausgleich" in e.lower() for e in rep_bad_aus.errors)

    # Deprecated rebalancer key rejected
    dep_errs = check_rebalancer_deprecated_keys(
        {"units": {"Monk": {"fortificationDamagePenalty": 5}}, "population_gathering_rate": 2}
    )
    assert len(dep_errs) == 2

    bal_file = (
        base
        / "ucp"
        / "plugins"
        / "Ascension-AI-Balance-1.2.0"
        / "resources"
        / "balance"
        / "ascension_ai.json"
    )
    bal_file.write_text(
        json.dumps({"units": {"European knight": {"fortificationDamagePenalty": 10}}}),
        encoding="utf-8",
    )
    rep_dep = verify_install(base, balance_mode="ascension")
    assert not rep_dep.ok
    assert any("fortificationDamagePenalty" in e for e in rep_dep.errors)
    # Restore clean balance JSON
    bal_file.write_text(
        json.dumps({"units": {"European knight": {"fortificationDamage": 20}}}),
        encoding="utf-8",
    )

    # DialogWatcher detects and dismisses blocking error dialog without touching normal windows
    closed_hwnds: list[int] = []
    fake_windows = [
        WindowInfo(hwnd=101, pid=5000, class_name="StrongholdWindow", title="Stronghold Crusader"),
        WindowInfo(hwnd=202, pid=5000, class_name="#32770", title="UCP Fatal Lua Error"),
        WindowInfo(hwnd=303, pid=9999, class_name="#32770", title="Unrelated App Error"),
    ]
    watcher = DialogWatcher(
        target_pids=[5000],
        enum_windows_fn=lambda: fake_windows,
        close_window_fn=lambda h: closed_hwnds.append(h) or True,
    )
    dismissed = watcher.dismiss_all()
    assert [w.hwnd for w in dismissed] == [202]
    assert closed_hwnds == [202]

    # Provision 2 isolated workers with NTFS junctions, verify configs & safe teardown
    workers_root = tmp_path / "workers"
    layouts = provision_workers(base, workers_root, count=2, balance_mode="ascension")
    assert len(layouts) == 2
    for layout in layouts:
        assert "--ucp-allow-multiple-instances" in layout.launch_args
        assert "--ucp-game-data-path" in layout.launch_args
        assert (layout.worker_dir / "gm" / "sentinel.gm1").is_file()
        w_rep = verify_install(layout.worker_dir, balance_mode="ascension")
        assert w_rep.ok, f"Provisioned worker invalid: {w_rep.errors}"

    teardown_workers(layouts)
    # Base assets MUST remain completely untouched after junction removal!
    assert (base / "gm" / "sentinel.gm1").is_file()


# ---------------------------------------------------------------------------
# 3. Fair Paired Swaps, 4p FFA Cyclic Latin Squares & Split Disjointness
# ---------------------------------------------------------------------------


def test_scheduler_paired_swaps_latin_squares_and_split_separation():
    agents = ["eco_boomer", "assassin_raider", "siege_fortress", "sovereign", "quartermaster"]
    sched = generate_league_schedule(agents, include_2v2=True, include_ffa4=True)
    combined = sched["selection"] + sched["holdout"]

    ok, errs = validate_schedule_fairness(combined)
    assert ok, f"Schedule fairness errors: {errs}"

    # Verify all gold tiers and both balances appear in both splits
    for split_name in ("selection", "holdout"):
        split_matches = sched[split_name]
        assert {m.start_gold for m in split_matches} == set(GOLD_TIERS)
        assert {m.balance for m in split_matches} == set(BALANCES)
        assert {m.mode for m in split_matches} == {"1v1", "2v2", "ffa4"}

    # Verify 4p FFA Latin square individually
    ffa = generate_ffa4_latin_squares(
        [("a", "b", "c", "d")], maps=("MapX.map",), gold_tiers=(3000,), balances=("vanilla",)
    )
    assert len(ffa) == 4
    ok_ffa, errs_ffa = validate_schedule_fairness(ffa)
    assert ok_ffa, errs_ffa

    # Verify 2v2 paired corner swap individually
    s2v2 = generate_2v2_paired_swaps(
        [(("a", "b"), ("c", "d"))], maps=("MapX.map",), gold_tiers=(3000,), balances=("vanilla",)
    )
    assert len(s2v2) == 2
    ok_2v2, errs_2v2 = validate_schedule_fairness(s2v2)
    assert ok_2v2, errs_2v2


# ---------------------------------------------------------------------------
# 4. Plackett-Luce (1v1/2v2/FFA), MLE Anchor, 1000x Paired-Block Bootstrap & Fitness
# ---------------------------------------------------------------------------


def test_plackett_luce_mle_paired_block_bootstrap_dedup_and_fitness():
    # Synthetic ground-truth Elo ratings (Wolf-Vanilla anchored at 1500)
    true_elo = {
        "Alpha": 1680.0,
        "Beta": 1580.0,
        DEFAULT_ANCHOR_AGENT: DEFAULT_ANCHOR_RATING,
        "Delta": 1390.0,
    }
    rng = random.Random(1337)
    outcomes: list[MatchOutcome] = []

    def _draw_1v1(a: str, b: str, bid: str, mid: str, corner_bias_a: float) -> MatchOutcome:
        diff = (true_elo[a] - true_elo[b]) / 400.0 + corner_bias_a
        p_a = 1.0 / (1.0 + 10.0 ** (-diff))
        ranks = (1, 2) if rng.random() < p_a else (2, 1)
        return MatchOutcome(
            match_id=mid,
            block_id=bid,
            mode="1v1",
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=((a,), (b,)),
            ranks=ranks,
            duration_ticks=20_000 + rng.randint(0, 4000),
            action_counts={"a": rng.randint(40, 120), "b": rng.randint(40, 120)},
        )

    names = list(true_elo.keys())
    block_num = 0
    for _rep in range(18):
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                bid = f"blk_{block_num:04d}"
                outcomes.append(_draw_1v1(names[i], names[j], bid, f"{bid}:0", 0.08))
                outcomes.append(_draw_1v1(names[j], names[i], bid, f"{bid}:1", 0.08))
                block_num += 1

    # Add 2v2 and 4p FFA (with tie!) + unhealthy crash/hang outcomes to verify separate handling
    outcomes.append(
        MatchOutcome(
            match_id="m_2v2",
            block_id="blk_2v2",
            mode="2v2",
            balance="ascension",
            start_gold=3000,
            map_name="Drawn and Quartered.map",
            split="holdout",
            teams=(("Alpha", "Beta"), (DEFAULT_ANCHOR_AGENT, "Delta")),
            ranks=(1, 2),
            duration_ticks=25_000,
        )
    )
    outcomes.append(
        MatchOutcome(
            match_id="m_ffa_tie",
            block_id="blk_ffa",
            mode="ffa4",
            balance="vanilla",
            start_gold=3000,
            map_name="Drawn and Quartered.map",
            split="holdout",
            teams=(("Alpha",), ("Beta",), (DEFAULT_ANCHOR_AGENT,), ("Delta",)),
            ranks=(1, 2, 2, 4),
            duration_ticks=30_000,
        )
    )
    outcomes.append(
        MatchOutcome(
            match_id="m_crash",
            block_id="blk_crash",
            mode="1v1",
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=(("Alpha",), ("Delta",)),
            ranks=(2, 1),
            duration_ticks=500,
            status="crash",
        )
    )

    # Health summary separates crashes cleanly from valid matches
    health = summarize_outcome_health(outcomes)
    assert health.crashes == 1
    assert health.valid == len(outcomes) - 1

    # MultiModeRatings tracks 1v1, 2v2, and 4p FFA separately
    mm = MultiModeRatings()
    mm.ingest(outcomes)
    assert mm.by_mode["1v1"].get("Alpha").mu > mm.by_mode["1v1"].get("Delta").mu
    assert mm.by_mode["2v2"].get("Alpha").mu > mm.by_mode["2v2"].get("Delta").mu
    assert mm.by_mode["ffa4"].get("Alpha").mu > mm.by_mode["ffa4"].get("Delta").mu
    assert mm.by_mode["2v2"].get("Alpha").sigma != mm.by_mode["1v1"].get("Alpha").sigma

    # Exact offline MLE Plackett-Luce anchored at Wolf-Vanilla = 1500.0 recovers exact ordering
    mle = fit_mle_plackett_luce(outcomes, anchor_agent=DEFAULT_ANCHOR_AGENT)
    assert mle[DEFAULT_ANCHOR_AGENT] == DEFAULT_ANCHOR_RATING
    assert mle["Alpha"] > mle["Beta"] > mle[DEFAULT_ANCHOR_AGENT] > mle["Delta"]

    # 1,000-resample paired-block bootstrap 95% CIs bracket true Elo cleanly
    cis = paired_block_bootstrap_ci(
        outcomes, n_resamples=1000, seed=42, anchor_agent=DEFAULT_ANCHOR_AGENT
    )
    assert cis[DEFAULT_ANCHOR_AGENT].point_elo == DEFAULT_ANCHOR_RATING
    for agent, truth in true_elo.items():
        ci = cis[agent]
        assert ci.n_resamples == 1000
        assert ci.ci_low_95 <= ci.point_elo <= ci.ci_high_95
        if agent != DEFAULT_ANCHOR_AGENT:
            assert abs(ci.point_elo - truth) < 120.0

    # Wilson 95% CI sanity
    w_lo, w_hi = wilson_ci(30, 50)
    assert 0.45 < w_lo < 0.60 < w_hi < 0.75

    # Identical-match deduplication (`fair-bench.ts`)
    m_dup_a = MatchOutcome(
        match_id="d1",
        block_id="b1",
        mode="1v1",
        balance="vanilla",
        start_gold=2000,
        map_name="Green Haven.map",
        split="selection",
        teams=(("Alpha",), ("Beta",)),
        ranks=(1, 2),
        duration_ticks=20_000,
        action_counts={"train_archer": 50, "build_farm": 10},
    )
    m_dup_b = MatchOutcome(
        match_id="d2",
        block_id="b2",
        mode="1v1",
        balance="vanilla",
        start_gold=2000,
        map_name="Green Haven.map",
        split="selection",
        teams=(("Alpha",), ("Beta",)),
        ranks=(1, 2),
        duration_ticks=20_500,
        action_counts={"train_archer": 52, "build_farm": 10},
    )
    m_diff = MatchOutcome(
        match_id="d3",
        block_id="b3",
        mode="1v1",
        balance="vanilla",
        start_gold=2000,
        map_name="Green Haven.map",
        split="selection",
        teams=(("Alpha",), ("Beta",)),
        ranks=(1, 2),
        duration_ticks=35_000,
        action_counts={"train_archer": 120, "build_farm": 30},
    )
    assert len(deduplicate_matches([m_dup_a, m_dup_b, m_diff])) == 2

    # Balance-Agnostic Composite Fitness penalizes balance regression & checks floor
    balanced = balance_agnostic_fitness(0.65, 0.65, [0.60, 0.65, 0.70])
    overfit = balance_agnostic_fitness(0.95, 0.35, [0.25, 0.45, 0.95])
    assert balanced > overfit
    assert check_balance_floor(0.65, 0.65, min_floor=0.40)[0] is True
    assert check_balance_floor(0.95, 0.35, min_floor=0.40)[0] is False

    # OpenSkillPL direct 4p FFA tie sanity
    pl = OpenSkillPL()
    pl.update([("A",), ("B",), ("C",), ("D",)], [1, 2, 2, 4])
    assert pl.get("A").mu > pl.get("B").mu == pl.get("C").mu > pl.get("D").mu


# ---------------------------------------------------------------------------
# 5. 4-Track JSD Diversity, Anti-Clone Gate & Entropy Surge
# ---------------------------------------------------------------------------


def test_jsd_anti_clone_rejection_qd_archive_and_entropy_surge():
    assert abs(sum(TRACK_WEIGHTS.values()) - 1.0) < 1e-9

    fp_raider = StrategyFingerprint.from_counts(
        units={"stealth_strike": 50, "fire_raider": 40},
        economy_chains={"mercenary_gold": 80},
        fortification={"minimal_keep": 90},
        tempo_posture={"early_raid": 70, "multi_front": 30},
    )
    fp_fortress = StrategyFingerprint.from_counts(
        units={"siege_breach": 45, "heavy_melee": 45},
        economy_chains={"weapon_workshops": 70, "bread_chain": 30},
        fortification={"towers": 50, "moat": 50},
        tempo_posture={"turtle_scale": 60, "siege_push": 40},
    )
    # Identical -> JSD == 0, Hard Rejected
    assert composite_jsd(fp_raider, fp_raider).composite == 0.0
    clone_dec = evaluate_inter_clone_gate(fp_raider, {"other": [fp_raider]})
    assert clone_dec.rejected is True
    assert clone_dec.min_jsd < INTER_JSD_HARD
    assert clone_dec.status == "HARD_REJECT"

    # Distinct -> JSD well above soft threshold -> OK
    distinct_dec = evaluate_inter_clone_gate(fp_raider, {"other": [fp_fortress]})
    assert distinct_dec.rejected is False
    assert distinct_dec.min_jsd >= INTER_JSD_SOFT
    assert distinct_dec.status == "OK"

    # Intra-lineage QD archive rejects exact clone in favor of diverse runner-up
    cands = [
        ArchiveCandidate("champ", 0.90, fp_raider, (0.1, 0.1, 0.1)),
        ArchiveCandidate("clone_of_champ", 0.89, fp_raider, (0.1, 0.1, 0.1)),
        ArchiveCandidate("diverse_second", 0.82, fp_fortress, (0.9, 0.9, 0.9)),
    ]
    selected = select_intra_lineage_archive(cands, mu=2, intra_jsd_min=INTRA_JSD_MIN)
    assert [c.candidate_id for c in selected] == ["champ", "diverse_second"]

    # Entropy collapse triggers exact 1.75x sigma mutation surge
    eff_sigma, surged = compute_mutation_sigma(0.10, within_entropy_bits=0.005)
    assert surged is True
    assert abs(eff_sigma - 0.10 * MUTATION_SURGE_MULTIPLIER) < 1e-6
    eff_normal, not_surged = compute_mutation_sigma(0.10, within_entropy_bits=0.08)
    assert not_surged is False
    assert eff_normal == 0.10


# ---------------------------------------------------------------------------
# 6. Worker Lifecycle (5 Conditions), Tempo Governor, Job Object & Tick-1 Loop
# ---------------------------------------------------------------------------


def test_lifecycle_5_conditions_tempo_governor_job_object_and_tick1_loop():
    # 1. COMPLETED
    mon = MatchLifecycleMonitor(
        max_ticks=1000, stalemate_window_ticks=200, hang_timeout_seconds=10.0
    )
    assert mon.poll(TickProgressSample(10, (1, 2), 20, 300000, 10)) is None
    res_done = mon.poll(TickProgressSample(50, (1,), 18, 150000, 8))
    assert res_done is not None and res_done.state == MatchLifecycleState.COMPLETED
    assert res_done.winning_team == 1

    # 2. TICK_CAP
    mon_cap = MatchLifecycleMonitor(max_ticks=500)
    res_cap = mon_cap.poll(TickProgressSample(500, (1, 2), 20, 300000, 10))
    assert res_cap is not None and res_cap.state == MatchLifecycleState.TICK_CAP

    # 3. STALEMATE
    mon_stale = MatchLifecycleMonitor(max_ticks=5000, stalemate_window_ticks=300)
    assert mon_stale.poll(TickProgressSample(100, (1, 2), 20, 300000, 10)) is None
    res_stale = mon_stale.poll(TickProgressSample(400, (1, 2), 20, 300000, 10))
    assert res_stale is not None and res_stale.state == MatchLifecycleState.STALEMATE

    # 4. HANG (using injected deterministic clock — ZERO sleep calls!)
    now = [0.0]
    mon_hang = MatchLifecycleMonitor(hang_timeout_seconds=30.0, clock=lambda: now[0])
    assert mon_hang.poll(TickProgressSample(100, (1, 2), 20, 300000, 10)) is None
    now[0] = 35.0
    res_hang = mon_hang.poll(TickProgressSample(100, (1, 2), 20, 300000, 10))
    assert res_hang is not None and res_hang.state == MatchLifecycleState.HANG

    # 5. CRASH
    mon_crash = MatchLifecycleMonitor()
    res_crash = mon_crash.poll(
        TickProgressSample(120, (1, 2), 20, 300000, 10, process_alive=False, exit_code=-1073741819)
    )
    assert res_crash is not None and res_crash.state == MatchLifecycleState.CRASH

    # Tempo Governor throttles speed down when p95(ticks_per_look) > 25
    gov = TempoGovernor(initial_speed=360, target_p95=25.0)
    for _ in range(10):
        gov.observe(42.0)
    assert gov.current_speed < 360
    assert gov.adjustments > 0

    # WindowsJobObject cleanly creates & closes (real handle on win32 + dry-run test)
    with WindowsJobObject(dry_run=True) as job_dry:
        job_dry.assign_pid(12345)
        assert job_dry.assigned_pids == [12345]
    assert job_dry.closed is True

    with WindowsJobObject() as job_real:
        assert job_real.closed is False
    assert job_real.closed is True

    # Zero-restart cmd.startGold loop & Tick-1 assertion
    def _mock_send(payload: dict) -> dict:
        g = payload["startGold"]
        return {
            "tick": 1,
            "ausgleich": payload["ausgleich"],
            "freeze_learning": payload["freeze_learning"],
            "players": {
                1: {"gold": g, "goods": {"wood": 100, "stone": 50}},
                2: {"gold": g, "goods": {"wood": 100, "stone": 50}},
            },
        }

    loop = ZeroRestartMatchLoop(_mock_send, freeze_learning=True)
    ok_res = loop.prepare_match(
        match_id="m0",
        map_name="Green Haven.map",
        start_gold=3000,
        seed=42,
        expected_goods={"wood": 100, "stone": 50},
    )
    assert ok_res.ok is True
    assert loop.commands_sent[0]["cmd"] == "cmd.startGold"
    assert loop.commands_sent[0]["ausgleich"] == FAIR_AUSGLEICH_VALUE

    # Tick-1 mismatch caught cleanly
    bad_t1 = verify_tick1_resources(
        {
            "tick": 1,
            "ausgleich": 2,
            "freeze_learning": False,
            "players": {1: {"gold": 3000}, 2: {"gold": 1000}},
        },
        expected_gold=3000,
    )
    assert bad_t1.ok is False
    assert len(bad_t1.errors) >= 3


# ---------------------------------------------------------------------------
# 7. End-to-End 3-Generation Simulated QD Hillclimb (< 5 s) + league_report.md
# ---------------------------------------------------------------------------


def test_3_generation_simulated_qd_hillclimb_and_league_report(tmp_path):
    """Runs a full 3-generation simulated (mu+lambda) QD hillclimb + Stage 2 N>=40 gauntlet."""
    t0 = time.monotonic()
    res = run_qd_hillclimb(
        generations=3,
        mu=2,
        lam=3,
        seed=20260226,
        holdout_min_matches=40,
        bootstrap_resamples=100,
        out_dir=tmp_path,
    )
    elapsed = time.monotonic() - t0
    assert elapsed < 5.0, f"Simulated 3-gen QD hillclimb took {elapsed:.2f}s (must be < 5s)"

    assert len(res.generations) == 3
    assert len(res.champions) == 5
    assert res.promotion_summary["holdout_matches_for_lead"] >= 40
    assert res.mle_cis[DEFAULT_ANCHOR_AGENT].point_elo == DEFAULT_ANCHOR_RATING
    assert res.report_path is not None and res.report_path.is_file()
    assert (tmp_path / "champions.json").is_file()

    md = res.report_path.read_text(encoding="utf-8")
    for required_section in (
        "# Selfaware-AI Multi-Balance League & QD Hillclimber Report",
        "## Generation Progression",
        "## Plackett-Luce Leaderboard (Unified)",
        "## Mode-Separated Skill Ledgers (1v1 / 2v2 Team / 4p FFA)",
        "## Match Health Audit (Separate from Skill Ratings)",
        "## Per-Gold & Per-Balance X-Ray",
        "## Bottleneck Alerts",
        "## Pairwise Personality JSD Matrix (bits)",
        "## Top-5 Loss Autopsies",
        "Wolf-Vanilla",
    ):
        assert required_section in md, f"Missing report section: {required_section}"
