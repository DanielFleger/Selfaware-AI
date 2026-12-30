"""CI Gate: UCP 3.0.8 Module/Plugin Series, Install Validator, Worker Provisioner,
Fair Paired/Latin Scheduler, Plackett-Luce Ratings + Paired-Block Bootstrap CIs,
Balance-Agnostic Fitness + Floor, JSD Anti-Clone Gate, Lifecycle/Tempo/Tick-1
Guards, and 3-Generation Simulated QD Hillclimb producing `league_report.md`.
"""

from __future__ import annotations

import copy
import json
import math
import random
import time
import zipfile
from pathlib import Path

import pytest

from ai.mind.profile import load_all_personalities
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
    jsd_matrix,
    select_intra_lineage_archive,
)
from tools.league.hillclimb import (
    evaluate_stage2_promotion,
    fingerprint_from_pack,
    run_qd_hillclimb,
)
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
    _encode_outcome_stages,
    _solve_pl_theta,
    balance_agnostic_fitness,
    check_balance_floor,
    deduplicate_matches,
    fit_mle_plackett_luce,
    fit_mode_separated_mle_cis,
    paired_block_bootstrap_ci,
    summarize_outcome_health,
    wilson_ci,
)
from tools.league.report import SIMULATED_MODE_LABEL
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

    # Verify engine module options.yml exposes fairness, telemetry & balance auto-probe controls
    opts = parse_yaml((res.module_dirs[0] / "options.yml").read_text(encoding="utf-8"))
    urls = [child["url"] for group in opts["options"] for child in group["children"]]
    assert "selfaware-engine.fairness.profile" in urls
    assert "selfaware-engine.telemetry.enabled" in urls
    assert "selfaware-engine.balance.autoProbe" in urls

    # Every personality plugin ships complete aiSwapper 1.5.0 files under resources/ai/<Name>/
    expected_ai_dirs = {
        "Selfaware-AI-SamurAI-1.0.0": "SamurAI",
        "Selfaware-AI-EcoBoomer-1.0.0": "EcoBoomer",
        "Selfaware-AI-SiegeFortress-1.0.0": "SiegeFortress",
        "Selfaware-AI-Sovereign-1.0.0": "Sovereign",
        "Selfaware-AI-Quartermaster-1.0.0": "Quartermaster",
    }
    for plug_folder, ai_name in expected_ai_dirs.items():
        ai_root = out / "plugins" / plug_folder / "resources" / "ai" / ai_name
        assert (ai_root / "meta.json").is_file()
        assert (ai_root / "character.json").is_file()
        assert (ai_root / "lines.json").is_file()
        assert (ai_root / "aiv" / "mapping.json").is_file()
        assert (ai_root / "ai.json").is_file()
        meta = json.loads((ai_root / "meta.json").read_text(encoding="utf-8"))
        assert meta["name"] == ai_name
        assert meta["switched"] == {
            "aiv": True,
            "startTroops": True,
            "lines": True,
            "portrait": False,
            "binks": False,
            "speech": False,
            "aic": False,
            "lord": False,
        }
        assert json.loads((ai_root / "aiv" / "mapping.json").read_text(encoding="utf-8")) == {}

    # Committed `plugin/ucp-series` also validates with zero errors
    committed_report = validate_series(REPO / "plugin" / "ucp-series")
    assert committed_report.ok, f"Committed series invalid: {committed_report.errors}"
    assert committed_report.extensions_checked == 11


def test_selfaware_engine_init_lua_under_lupa_strict_env(tmp_path):
    """P0 #2: `selfaware-engine/init.lua` passes strict `_ENV` sandbox under lupa, validates
    options, writes runtime bridge JSON, and exposes `getConfig()` & `applyDifficultyPlugin()`."""
    lupa = pytest.importorskip("lupa")
    lua_path = REPO / "plugin" / "ucp-series" / "modules" / "selfaware-engine-1.0.0" / "init.lua"
    lua_src = lua_path.read_text(encoding="utf-8")

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    loader = lua.eval(
        """
        function(src)
          local allowed = {
            type = type, pairs = pairs, ipairs = ipairs, next = next,
            tostring = tostring, tonumber = tonumber, error = error,
            pcall = pcall, select = select, math = math, string = string,
            table = table, io = io,
          }
          local env = setmetatable({}, {
            __index = function(_, k)
              local v = allowed[k]
              if v == nil then
                error("STRICT_ENV_GLOBAL_READ: " .. tostring(k))
              end
              return v
            end,
            __newindex = function(_, k, _)
              error("STRICT_ENV_GLOBAL_WRITE: " .. tostring(k))
            end,
          })
          local chunk, err = load(src, "@selfaware-engine/init.lua", "t", env)
          assert(chunk, err)
          return chunk()
        end
        """
    )
    mod = loader(lua_src)
    bridge_path = tmp_path / "selfaware_engine_config.json"

    cfg_tbl = lua.table_from(
        {
            "fairness": lua.table_from(
                {
                    "profile": lua.table_from(
                        {"contents": lua.table_from({"value": "fair_human_strict"})}
                    )
                }
            ),
            "difficulty": lua.table_from(
                {"tier": lua.table_from({"contents": lua.table_from({"value": "tactician"})})}
            ),
            "telemetry": lua.table_from(
                {"enabled": lua.table_from({"contents": lua.table_from({"value": False})})}
            ),
            "balance": lua.table_from(
                {"autoProbe": lua.table_from({"contents": lua.table_from({"value": False})})}
            ),
            "bridge_config_path": str(bridge_path),
        }
    )
    applied = mod.enable(mod, cfg_tbl)
    assert applied["fairness_profile"] == "fair_human_strict"
    assert applied["wits_tier"] == "tactician"
    assert applied["decision_cadence_ticks"] == 16
    assert applied["telemetry_enabled"] is False
    assert applied["balance_auto_probe"] is False
    assert bridge_path.is_file()

    disk_cfg = json.loads(bridge_path.read_text(encoding="utf-8"))
    assert disk_cfg["enabled"] is True
    assert disk_cfg["fairness_profile"] == "fair_human_strict"
    assert disk_cfg["wits_tier"] == "tactician"
    assert disk_cfg["telemetry_enabled"] is False
    assert disk_cfg["balance_auto_probe"] is False

    # getConfig() returns current active settings
    got = mod.getConfig()
    assert got["wits_tier"] == "tactician"
    assert got["lookahead_depth"] == 3

    # applyDifficultyPlugin() updates wits tier and rewrites bridge config JSON
    upgraded = mod.applyDifficultyPlugin("nemesis")
    assert upgraded["wits_tier"] == "nemesis"
    assert upgraded["decision_cadence_ticks"] == 4
    assert upgraded["multitask_squad_cap"] == 16
    disk_upgraded = json.loads(bridge_path.read_text(encoding="utf-8"))
    assert disk_upgraded["wits_tier"] == "nemesis"
    assert disk_upgraded["decision_cadence_ticks"] == 4

    # Invalid fairness_profile / wits_tier raises cleanly
    with pytest.raises(lupa.LuaError, match="Invalid fairness_profile"):
        mod.enable(mod, lua.table_from({"fairness_profile": "cheat_mode"}))
    with pytest.raises(lupa.LuaError, match="Unknown difficulty tier"):
        mod.applyDifficultyPlugin("godmode")

    mod.disable(mod, lua.table_from({}))
    assert json.loads(bridge_path.read_text(encoding="utf-8")) == {"enabled": False}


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
    with zipfile.ZipFile(root / "ucp" / "code.zip", "w") as zf:
        zf.writestr("main.lua", "-- synthetic ucp3 code.zip\n")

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

    # Provision 2 isolated workers with NTFS junctions, code.zip link, config-full & --ucp-config-file
    workers_root = tmp_path / "workers"
    layouts = provision_workers(base, workers_root, count=2, balance_mode="ascension")
    assert len(layouts) == 2
    for layout in layouts:
        assert "--ucp-allow-multiple-instances" in layout.launch_args
        assert "--ucp-game-data-path" in layout.launch_args
        assert "--ucp-config-file" in layout.launch_args
        cfg_idx = layout.launch_args.index("--ucp-config-file")
        assert layout.launch_args[cfg_idx + 1] == str(layout.config_path)
        assert (layout.worker_dir / "gm" / "sentinel.gm1").is_file()
        assert (layout.ucp_dir / "code.zip").is_file()
        parsed_wcfg = parse_yaml(layout.config_path.read_text(encoding="utf-8"))
        assert "config-sparse" in parsed_wcfg and "config-full" in parsed_wcfg
        assert parsed_wcfg["config-full"]["load-order"]
        w_rep = verify_install(layout.worker_dir, balance_mode="ascension")
        assert w_rep.ok, f"Provisioned worker invalid: {w_rep.errors}"

    teardown_workers(layouts)
    # Base assets AND base ucp/code.zip MUST remain completely untouched after teardown!
    assert (base / "gm" / "sentinel.gm1").is_file()
    assert (base / "ucp" / "code.zip").is_file()

    # verify_install MUST fail closed when config-full or league.ausgleich / freeze_learning is missing!
    missing_cfg = copy.deepcopy(parse_yaml((base / "ucp-config.yml").read_text(encoding="utf-8")))
    del missing_cfg["config-full"]["league"]["ausgleich"]
    del missing_cfg["config-full"]["league"]["freeze_learning"]
    (base / "ucp-config.yml").write_text(dump_yaml(missing_cfg), encoding="utf-8")
    rep_missing = verify_install(base, balance_mode="ascension")
    assert not rep_missing.ok
    assert any("ausgleich" in e for e in rep_missing.errors)
    assert any("freeze_learning" in e for e in rep_missing.errors)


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


def test_rating_math_hunter_mm_convergence_draws_openskill_and_incomplete_blocks():
    """P0 #3 regression suite: Hunter MM convergence, draws, OpenSkill 50-draw stability,
    4-0 non-explosion & non-zero CI, tick-cap as draw, incomplete swap exclusion & per-mode MLE."""
    # 1. 7-3 vs anchor 1500 converges tightly to 1500 + 400 * log10(7/3) ~= 1647.2 (+-1.5 Elo)
    outcomes_7_3 = [
        MatchOutcome(
            match_id=f"m{i}",
            block_id=f"b{i // 2}",
            mode="1v1",
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=(("Cand",), (DEFAULT_ANCHOR_AGENT,)),
            ranks=(1, 2) if i < 7 else (2, 1),
            duration_ticks=20_000,
        )
        for i in range(10)
    ]
    expected_7_3 = 1500.0 + 400.0 * math.log10(7.0 / 3.0)
    mle_7_3 = fit_mle_plackett_luce(outcomes_7_3, anchor_agent=DEFAULT_ANCHOR_AGENT)
    assert mle_7_3[DEFAULT_ANCHOR_AGENT] == 1500.0
    assert abs(mle_7_3["Cand"] - expected_7_3) <= 1.5, (
        f"7-3 Elo={mle_7_3['Cand']} drifted >1.5 from {expected_7_3:.2f}"
    )

    idx_2 = {"Cand": 0, DEFAULT_ANCHOR_AGENT: 1}
    st_7_3 = [(k[0], k[1], w) for k, w in _encode_outcome_stages(outcomes_7_3, idx_2).items()]
    th_300 = _solve_pl_theta(2, st_7_3, max_iter=300, tol=0.0)
    th_301 = _solve_pl_theta(2, st_7_3, max_iter=301, tol=0.0)
    assert max(abs(a - b) for a, b in zip(th_300, th_301, strict=True)) < 1e-5

    # 2. 4-0 never explodes to 2722 Elo and NEVER yields a 0-width CI!
    outcomes_4_0 = [
        MatchOutcome(
            match_id=f"w{i}",
            block_id=f"bw{i // 2}",
            mode="1v1",
            balance="vanilla",
            start_gold=3000,
            map_name="Green Haven.map",
            split="holdout",
            teams=(("Sweep",), (DEFAULT_ANCHOR_AGENT,)),
            ranks=(1, 2),
            duration_ticks=15_000,
        )
        for i in range(4)
    ]
    cis_4_0 = paired_block_bootstrap_ci(
        outcomes_4_0, n_resamples=200, seed=7, anchor_agent=DEFAULT_ANCHOR_AGENT
    )
    assert cis_4_0["Sweep"].point_elo < 2500.0
    assert cis_4_0["Sweep"].ci_low_95 < cis_4_0["Sweep"].point_elo < cis_4_0["Sweep"].ci_high_95

    # 3. 2v2-only and star graphs converge cleanly with iter 300 -> 301 delta < 1e-5
    st_2v2 = [
        ((0, 1), ((0, 1), (2, 3)), 6.0),
        ((2, 3), ((0, 1), (2, 3)), 4.0),
        ((0, 2), ((0, 2), (1, 3)), 7.0),
        ((1, 3), ((0, 2), (1, 3)), 3.0),
    ]
    t2_300 = _solve_pl_theta(4, st_2v2, max_iter=300, tol=0.0)
    t2_301 = _solve_pl_theta(4, st_2v2, max_iter=301, tol=0.0)
    assert max(abs(a - b) for a, b in zip(t2_300, t2_301, strict=True)) < 1e-5

    st_star = [
        item
        for j in range(1, 11)
        for item in (
            ((0,), ((0,), (j,)), float(j)),
            ((j,), ((0,), (j,)), float(11 - j)),
        )
    ]
    ts_300 = _solve_pl_theta(11, st_star, max_iter=300, tol=0.0)
    ts_301 = _solve_pl_theta(11, st_star, max_iter=301, tol=0.0)
    assert max(abs(a - b) for a, b in zip(ts_300, ts_301, strict=True)) < 1e-5

    # 4. Draws in MLE: 1W-99D rates dramatically closer to 1500 than 1W-0D
    one_win = MatchOutcome(
        "w0",
        "b0",
        "1v1",
        "vanilla",
        3000,
        "m",
        "holdout",
        (("A",), (DEFAULT_ANCHOR_AGENT,)),
        (1, 2),
        15000,
    )
    draws_99 = [
        MatchOutcome(
            f"d{i}",
            f"bd{i // 2}",
            "1v1",
            "vanilla",
            3000,
            "m",
            "holdout",
            (("A",), (DEFAULT_ANCHOR_AGENT,)),
            (1, 1),
            30000,
            status="draw",
        )
        for i in range(99)
    ]
    elo_1w_99d = fit_mle_plackett_luce([one_win, *draws_99])["A"]
    elo_1w_0d = fit_mle_plackett_luce([one_win])["A"]
    assert abs(elo_1w_99d - 1500.0) < 15.0
    assert (elo_1w_0d - elo_1w_99d) > 300.0

    # 5. OpenSkill draw bug fixed: 50 draws keep BOTH equal agents at mu == 25.0 while sigma shrinks
    pl_draw = OpenSkillPL()
    init_sigma = pl_draw.get("X").sigma
    for _ in range(50):
        pl_draw.update([("X",), ("Y",)], [1, 1])
    assert pl_draw.get("X").mu == pytest.approx(25.0, abs=1e-9)
    assert pl_draw.get("Y").mu == pytest.approx(25.0, abs=1e-9)
    assert pl_draw.get("X").sigma < init_sigma

    # 6. Tick-cap timeouts are scored as 0.5 draws (NOT excluded!) so stalling is never rewarded
    tc = MatchOutcome(
        "tc0",
        "btc0",
        "1v1",
        "vanilla",
        3000,
        "m",
        "holdout",
        (("Staller",), (DEFAULT_ANCHOR_AGENT,)),
        (1, 2),
        96000,
        status="tick_cap",
    )
    assert tc.is_scoreable is True
    assert tc.effective_ranks == (1, 1)
    elo_tc = fit_mle_plackett_luce([tc])
    assert elo_tc["Staller"] == pytest.approx(1500.0, abs=1e-6)

    # 7. Incomplete swap blocks (where partner crashed) are completely excluded from block bootstrap
    good_block = [
        MatchOutcome(
            "g0",
            "blk_good",
            "1v1",
            "vanilla",
            3000,
            "m",
            "holdout",
            (("A",), (DEFAULT_ANCHOR_AGENT,)),
            (1, 2),
            20000,
        ),
        MatchOutcome(
            "g1",
            "blk_good",
            "1v1",
            "vanilla",
            3000,
            "m",
            "holdout",
            ((DEFAULT_ANCHOR_AGENT,), ("A",)),
            (1, 2),
            20000,
        ),
    ]
    broken_block = [
        MatchOutcome(
            "x0",
            "blk_bad",
            "1v1",
            "vanilla",
            3000,
            "m",
            "holdout",
            (("A",), (DEFAULT_ANCHOR_AGENT,)),
            (1, 2),
            20000,
        ),
        MatchOutcome(
            "x1",
            "blk_bad",
            "1v1",
            "vanilla",
            3000,
            "m",
            "holdout",
            ((DEFAULT_ANCHOR_AGENT,), ("A",)),
            (2, 1),
            500,
            status="crash",
        ),
    ]
    cis_clean = paired_block_bootstrap_ci([*good_block, *broken_block], n_resamples=100, seed=1)
    assert cis_clean["A"].n_blocks == 1
    assert cis_clean["A"].point_elo == pytest.approx(1500.0, abs=1e-6)

    # 8. Mode-separated MLE CIs produce separate 1v1, 2v2, and ffa4 ratings
    mode_outcomes = [
        *good_block,
        MatchOutcome(
            "t0",
            "blk_2v2",
            "2v2",
            "vanilla",
            3000,
            "m",
            "holdout",
            (("A", "B"), (DEFAULT_ANCHOR_AGENT, "D")),
            (1, 2),
            20000,
        ),
        MatchOutcome(
            "t1",
            "blk_2v2",
            "2v2",
            "vanilla",
            3000,
            "m",
            "holdout",
            ((DEFAULT_ANCHOR_AGENT, "D"), ("A", "B")),
            (2, 1),
            20000,
        ),
        *[
            MatchOutcome(
                f"f{r}",
                "blk_ffa",
                "ffa4",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("A",), ("B",), (DEFAULT_ANCHOR_AGENT,), ("D",)),
                (1, 2, 3, 4),
                25000,
            )
            for r in range(4)
        ],
    ]
    by_mode = fit_mode_separated_mle_cis(mode_outcomes, n_resamples=50, seed=3)
    assert set(by_mode.keys()) == {"overall", "1v1", "2v2", "ffa4"}
    assert "A" in by_mode["1v1"] and "A" in by_mode["2v2"] and "A" in by_mode["ffa4"]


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

    # Hard-rejected clones are NEVER re-admitted even when fewer than `mu` non-clones survive!
    all_clones = [
        ArchiveCandidate("c1", 0.95, fp_raider, (0.1, 0.1, 0.1), inter_clone_rejected=True),
        ArchiveCandidate("c2", 0.90, fp_fortress, (0.9, 0.9, 0.9), inter_clone_rejected=True),
    ]
    assert select_intra_lineage_archive(all_clones, mu=2) == []

    one_survivor = [
        ArchiveCandidate("ok1", 0.80, fp_raider, (0.1, 0.1, 0.1), inter_clone_rejected=False),
        ArchiveCandidate(
            "bad_clone", 0.99, fp_fortress, (0.9, 0.9, 0.9), inter_clone_rejected=True
        ),
    ]
    kept = select_intra_lineage_archive(one_survivor, mu=2)
    assert [c.candidate_id for c in kept] == ["ok1"]

    # Entropy collapse triggers exact 1.75x sigma mutation surge
    eff_sigma, surged = compute_mutation_sigma(0.10, within_entropy_bits=0.005)
    assert surged is True
    assert abs(eff_sigma - 0.10 * MUTATION_SURGE_MULTIPLIER) < 1e-6
    eff_normal, not_surged = compute_mutation_sigma(0.10, within_entropy_bits=0.08)
    assert not_surged is False
    assert eff_normal == 0.10


def test_shipped_5_personalities_all_10_pairwise_jsds_above_hard_floor():
    """P0 #5: ALL 10 pairwise JSDs of the 5 shipped personalities are >= 0.15 (> INTER_JSD_HARD=0.14)."""
    packs = load_all_personalities()
    assert len(packs) == 5
    fps = {pid: fingerprint_from_pack(pack) for pid, pack in packs.items()}
    mat = jsd_matrix(fps)
    names = sorted(fps.keys())
    pair_count = 0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            d = mat[a][b].composite
            pair_count += 1
            assert d >= 0.15, (
                f"Shipped personality pair '{a}' vs '{b}' has JSD={d:.4f} (< 0.15 / HARD {INTER_JSD_HARD})"
            )
    assert pair_count == 10


def test_stage2_promotion_enforces_all_4_stated_criteria():
    """P0 #4: `evaluate_stage2_promotion()` strictly enforces valid match count, per-balance floor,
    incumbent fitness + CI beat, and hard JSD >= 0.14 diversity floor."""
    fp_a = StrategyFingerprint.from_counts(
        units={"stealth_strike": 80},
        economy_chains={"mercenary_gold": 80},
        fortification={"minimal_keep": 80},
        tempo_posture={"early_raid": 80},
    )
    fp_b = StrategyFingerprint.from_counts(
        units={"siege_breach": 80},
        economy_chains={"weapon_workshops": 80},
        fortification={"towers": 80},
        tempo_posture={"turtle_scale": 80},
    )

    def _make_holdout(
        cand_v_wins: int, cand_a_wins: int, *, crash_count: int = 0
    ) -> list[MatchOutcome]:
        out: list[MatchOutcome] = []
        idx = 0
        for bal, wins in (("vanilla", cand_v_wins), ("ascension", cand_a_wins)):
            for i in range(20):
                status = "crash" if idx < crash_count else "completed"
                ranks = (1, 2) if i < wins else (2, 1)
                out.append(
                    MatchOutcome(
                        f"m{idx}",
                        f"blk{idx // 2}",
                        "1v1",
                        bal,
                        3000,
                        "m",
                        "holdout",
                        (("cand",), ("inc",)),
                        ranks,
                        20000,
                        status=status,
                    )
                )
                idx += 1
        return out

    # 1. All 4 gates pass -> promoted=True
    good_outcomes = _make_holdout(16, 16)
    good_cis = paired_block_bootstrap_ci(good_outcomes, n_resamples=100, seed=1, anchor_agent="inc")
    verdict_ok = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=good_outcomes,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a, "other": fp_b},
        min_matches=40,
    )
    assert verdict_ok["promoted"] is True

    # 2. Crashes push valid matches below 40 -> promoted=False!
    crash_outcomes = _make_holdout(16, 16, crash_count=4)
    verdict_crash = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=crash_outcomes,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a, "other": fp_b},
        min_matches=40,
    )
    assert verdict_crash["promoted"] is False
    assert verdict_crash["matches_ok"] is False

    # 3. Balance floor failure (Vanilla 95%, Ascension 20%) -> promoted=False!
    skewed_outcomes = _make_holdout(19, 4)
    verdict_floor = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=skewed_outcomes,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a, "other": fp_b},
        min_matches=40,
    )
    assert verdict_floor["promoted"] is False
    assert verdict_floor["floor_ok"] is False

    # 4. Candidate fails to beat incumbent -> promoted=False!
    losing_outcomes = _make_holdout(9, 9)
    losing_cis = paired_block_bootstrap_ci(
        losing_outcomes, n_resamples=100, seed=1, anchor_agent="inc"
    )
    verdict_inc = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=losing_outcomes,
        mle_cis=losing_cis,
        champion_fingerprints={"cand": fp_a, "other": fp_b},
        min_matches=40,
    )
    assert verdict_inc["promoted"] is False
    assert verdict_inc["fitness_beats_incumbent"] is False

    # 5. Clone JSD violation (< 0.14) -> promoted=False even when winning!
    verdict_clone = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=good_outcomes,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a, "clone": fp_a},
        min_matches=40,
    )
    assert verdict_clone["promoted"] is False
    assert verdict_clone["diversity_ok"] is False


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
        balance_mode="ascension",
        seats=[1, 2],
        agents=["assassin_raider", "Wolf-Vanilla"],
        teams=[1, 2],
        expected_goods={"wood": 100, "stone": 50},
    )
    assert ok_res.ok is True
    assert len(loop.commands_sent) == 2
    assert loop.commands_sent[0]["cmd"] == "cmd.startGold"
    assert loop.commands_sent[0]["ausgleich"] == FAIR_AUSGLEICH_VALUE
    skirmish_cmd = loop.commands_sent[1]
    assert skirmish_cmd["cmd"] == "eigenesGefecht"
    assert skirmish_cmd["eigenesGefecht"] is True
    assert skirmish_cmd["ausgleich"] == FAIR_AUSGLEICH_VALUE
    assert skirmish_cmd["fair"] is True
    assert skirmish_cmd["league"] is True
    assert skirmish_cmd["seats"] == [1, 2]
    assert skirmish_cmd["agents"] == ["assassin_raider", "Wolf-Vanilla"]
    assert skirmish_cmd["teams"] == [1, 2]
    assert skirmish_cmd["map"] == "Green Haven.map"
    assert skirmish_cmd["balance_mode"] == "ascension"

    # Tick-1 mismatch caught cleanly AND missing ausgleich / freeze_learning FAILS CLOSED!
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

    missing_fields_t1 = verify_tick1_resources(
        {
            "tick": 1,
            "players": {1: {"gold": 3000}, 2: {"gold": 3000}},
        },
        expected_gold=3000,
    )
    assert missing_fields_t1.ok is False
    assert any("ausgleich" in e for e in missing_fields_t1.errors)
    assert any("freeze_learning" in e for e in missing_fields_t1.errors)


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
    assert (tmp_path / "league_summary.json").is_file()
    summary_json = json.loads((tmp_path / "league_summary.json").read_text(encoding="utf-8"))
    assert summary_json["simulated"] is True
    assert SIMULATED_MODE_LABEL in summary_json["mode"]

    md = res.report_path.read_text(encoding="utf-8")
    assert SIMULATED_MODE_LABEL in md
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

    # Guarantee a 3-gen run NEVER sets promoted=True when any champion pair violates JSD < 0.14!
    packs = dict(load_all_personalities())
    clone_raw = copy.deepcopy(packs["eco_boomer"].to_dict())
    clone_raw["id"] = "sovereign"
    clone_raw["lobby_slot"] = "richard"
    from ai.mind.profile import validate_pack

    cloned_packs = {"eco_boomer": packs["eco_boomer"], "sovereign": validate_pack(clone_raw)}
    res_cloned = run_qd_hillclimb(
        personalities=cloned_packs,
        generations=3,
        mu=2,
        lam=2,
        seed=99,
        holdout_min_matches=20,
        bootstrap_resamples=50,
    )
    if res_cloned.promotion_summary["min_inter_personality_jsd"] < INTER_JSD_HARD:
        assert res_cloned.promotion_summary["promoted"] is False
        assert res_cloned.promotion_summary["diversity_ok"] is False
