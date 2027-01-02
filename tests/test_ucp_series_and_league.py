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

from ai.mind.decision import DecisionContext, MindEngine, load_engine_config
from ai.mind.profile import load_all_personalities
from ai.observe.seat_view import FairnessGate, build_seat_view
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
    evaluate_competitive_promotion,
    evaluate_stage2_promotion,
    fingerprint_from_pack,
    run_qd_hillclimb,
)
from tools.league.provision_workers import (
    build_launch_args,
    complete_ucp3_defaults,
    provision_workers,
    teardown_workers,
)
from tools.league.ratings import (
    DEFAULT_24_SLICE_CELLS,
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
    filter_complete_parent_blocks,
    fit_mle_plackett_luce,
    fit_mode_separated_mle_cis,
    is_live_provenance,
    paired_block_bootstrap_ci,
    summarize_outcome_health,
    wilson_ci,
)
from tools.league.report import SIMULATED_MODE_LABEL
from tools.league.schedule import (
    BALANCES,
    GOLD_TIERS,
    MatchSpec,
    generate_1v1_paired_swaps,
    generate_2v2_mirrored_blocks,
    generate_2v2_paired_swaps,
    generate_ffa4_latin_squares,
    generate_ffa4_three_order_latin_squares,
    generate_league_schedule,
    validate_parent_block_fairness,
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
        expected_mapping = {f"castle_{i}": "empty_castle.aiv" for i in range(1, 9)}
        assert (
            json.loads((ai_root / "aiv" / "mapping.json").read_text(encoding="utf-8"))
            == expected_mapping
        )
        aiv_file = ai_root / "aiv" / "empty_castle.aiv"
        assert aiv_file.is_file()
        src_aiv = REPO / "assets" / "ai" / "SamurAI" / "aiv" / "SamurAI_leer.aiv"
        assert aiv_file.stat().st_size == src_aiv.stat().st_size > 0
        assert "Empty aiv/mapping.json" not in meta["description"]

    # Negative validation: empty mapping.json or missing/empty .aiv MUST fail validate_series & validate_single_plugin
    from tools.ucp_series.build_series import validate_single_plugin

    samurai_plug = out / "plugins" / "Selfaware-AI-SamurAI-1.0.0"
    samurai_aiv_dir = samurai_plug / "resources" / "ai" / "SamurAI" / "aiv"
    saved_mapping = (samurai_aiv_dir / "mapping.json").read_text(encoding="utf-8")
    saved_aiv_bytes = (samurai_aiv_dir / "empty_castle.aiv").read_bytes()
    try:
        (samurai_aiv_dir / "mapping.json").write_text("{}\n", encoding="utf-8")
        bad_empty = validate_series(out)
        assert not bad_empty.ok
        assert any("castle_1" in e for e in bad_empty.errors)
        bad_single = validate_single_plugin(samurai_plug)
        assert not bad_single.ok
        assert any("castle_1" in e for e in bad_single.errors)

        (samurai_aiv_dir / "mapping.json").write_text(saved_mapping, encoding="utf-8")
        (samurai_aiv_dir / "empty_castle.aiv").write_bytes(b"")
        bad_zero = validate_series(out)
        assert not bad_zero.ok
        assert any("empty AIV file" in e for e in bad_zero.errors)
    finally:
        (samurai_aiv_dir / "mapping.json").write_text(saved_mapping, encoding="utf-8")
        (samurai_aiv_dir / "empty_castle.aiv").write_bytes(saved_aiv_bytes)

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


def test_selfaware_engine_warning_on_missing_dir_and_lua_to_python_runtime_wiring(tmp_path):
    """P1 #1: Missing directory logs a WARNING (never fails silently), and Lua-written
    `selfaware_engine_config.json` drives Python FairnessGate, MindEngine, DecisionContext & run.py."""
    lupa = pytest.importorskip("lupa")
    lua_path = REPO / "plugin" / "ucp-series" / "modules" / "selfaware-engine-1.0.0" / "init.lua"
    lua_src = lua_path.read_text(encoding="utf-8")

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    log_records: list[tuple[int, str]] = []

    def _record_log(level: int, msg: str) -> None:
        log_records.append((int(level), str(msg)))

    loader = lua.eval(
        """
        function(src, logFn)
          local allowed = {
            type = type, pairs = pairs, ipairs = ipairs, next = next,
            tostring = tostring, tonumber = tonumber, error = error,
            pcall = pcall, select = select, math = math, string = string,
            table = table, io = io,
            log = logFn, WARNING = 2, INFO = 1,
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
    mod = loader(lua_src, _record_log)

    # 1. Missing directory MUST log a WARNING and never fail silently!
    missing_path = tmp_path / "nonexistent_dir" / "selfaware_engine_config.json"
    mod.enable(mod, lua.table_from({"bridge_config_path": str(missing_path)}))
    assert mod.lastWriteOk is False
    assert any(
        lvl == 2 and "failed to open bridge config" in msg and str(missing_path) in msg
        for lvl, msg in log_records
    ), f"Expected WARNING log for missing dir, got: {log_records}"

    # 2. Valid path: Lua writes JSON -> Python loads JSON -> FairnessGate, MindEngine & run.py honor it
    vs_dir = tmp_path / "villagestudio"
    vs_dir.mkdir(parents=True, exist_ok=True)
    bridge_path = vs_dir / "selfaware_engine_config.json"
    mod.enable(
        mod,
        lua.table_from(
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
        ),
    )
    assert mod.lastWriteOk is True

    cfg = load_engine_config(bridge_path)
    assert cfg is not None and cfg.enabled is True
    assert cfg.fairness_profile == "fair_human_strict"
    assert cfg.wits_tier == "tactician"
    assert cfg.decision_cadence_ticks == 16
    assert cfg.counter_adaptation_scale == pytest.approx(0.85)
    assert cfg.telemetry_enabled is False
    assert cfg.balance_auto_probe is False

    # Pack defaults are fair_vs_shc_ai + standard; engine_config overrides both!
    pack = load_all_personalities()["assassin_raider"]
    assert pack.fairness_profile == "fair_vs_shc_ai"

    goods = [0] * 24
    goods[14] = 1000
    raw_view = {
        "tick": 1200,
        "players": [
            {"slot": 1, "team": 1, "goods": goods},
            {"slot": 2, "team": 2, "seat_kind": "shc_ai", "goods": [0] * 24},
        ],
        "units": {"1:55": 1, "2:55": 1},
        "buildings": {"1:8": 1, "2:8": 1},
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": 55, "x": 100, "y": 100, "health": 150000},
        {"nr": 2, "owner": 2, "type": 55, "x": 280, "y": 280, "health": 150000},
    ]
    keeps = {1: (100, 100), 2: (280, 280)}

    # Without engine_config, fair_vs_shc_ai allows F8 computer intel against shc_ai seat
    sv_default = build_seat_view(
        raw_view,
        raw_units,
        keeps,
        1,
        fairness=pack.fairness_profile,
        seat_kinds={2: "shc_ai"},
        raw_computer_intel={2: {"wave": 7}},
    )
    assert sv_default.computer_ai_intel[2]["wave"] == 7

    # With Lua-written engine_config, FairnessGate & build_seat_view enforce fair_human_strict (no F8!)
    gate = FairnessGate.from_engine_config(cfg)
    assert gate.profile.name == "fair_human_strict"
    assert gate.telemetry_enabled is False
    assert gate.balance_auto_probe is False
    sv_gated = gate.filter(
        raw_view,
        raw_units,
        keeps,
        1,
        seat_kinds={2: "shc_ai"},
        raw_computer_intel={2: {"wave": 7}},
    )
    assert sv_gated.fairness.name == "fair_human_strict"
    assert sv_gated.computer_ai_intel == {}

    sv_via_kw = build_seat_view(
        raw_view,
        raw_units,
        keeps,
        1,
        seat_kinds={2: "shc_ai"},
        raw_computer_intel={2: {"wave": 7}},
        engine_config=bridge_path,
    )
    assert sv_via_kw == sv_gated

    # MindEngine honors Lua-written fairness_profile, wits_tier, telemetry_enabled & balance_auto_probe
    engine_default = MindEngine(pack)
    engine_from_lua = MindEngine(pack, engine_config=cfg)
    assert engine_default.fairness.name == "fair_vs_shc_ai"
    assert engine_from_lua.fairness.name == "fair_human_strict"
    assert engine_from_lua.wits.tier == "tactician"
    assert engine_from_lua.wits.decision_cadence_ticks == 16
    assert engine_from_lua.telemetry_enabled is False
    assert engine_from_lua.balance_auto_probe is False

    ctx_from_cfg = DecisionContext.from_engine_config(cfg)
    assert ctx_from_cfg.telemetry_enabled is False
    assert ctx_from_cfg.balance_auto_probe is False

    bundle_tactician = engine_from_lua.evaluate(sv_gated)
    assert bundle_tactician.fairness_profile == "fair_human_strict"
    assert bundle_tactician.wits_tier == "tactician"
    assert bundle_tactician.effective_cadence_ticks == 16

    # Difficulty plugin switch in Lua -> rewrites JSON -> Python MindEngine shifts to casual (80 ticks)
    mod.applyDifficultyPlugin("casual")
    cfg_casual = load_engine_config(bridge_path)
    assert cfg_casual is not None and cfg_casual.wits_tier == "casual"
    engine_casual = MindEngine(pack, engine_config=cfg_casual)
    bundle_casual = engine_casual.evaluate(sv_gated)
    assert bundle_casual.wits_tier == "casual"
    assert bundle_casual.effective_cadence_ticks == 80

    # ai/run.py bridge loader & Player honor selfaware_engine_config.json
    from ai import _loader

    run_mod = _loader.load_file("samurai_run", str(REPO / "ai" / "run.py"))
    loaded_by_run = run_mod.load_bridge_engine_config(str(vs_dir))
    assert loaded_by_run is not None
    assert loaded_by_run.fairness_profile == "fair_human_strict"
    assert loaded_by_run.wits_tier == "casual"
    assert loaded_by_run.telemetry_enabled is False
    assert loaded_by_run.balance_auto_probe is False
    assert run_mod.load_bridge_engine_config(str(tmp_path / "empty_dir")) is None


# ---------------------------------------------------------------------------
# 2. UCP 3.0.8 Install Validator, Deprecated Keys, Ausgleich & Worker Provisioner
# ---------------------------------------------------------------------------


def _make_synthetic_install(root: Path, *, balance_mode: str = "ascension") -> None:
    root.mkdir(parents=True, exist_ok=True)
    # Synthetic root game EXE and DLLs (for hardlink worker directory isolation verification)
    (root / "Stronghold Crusader.exe").write_bytes(b"MZ_SYNTHETIC_SHC_EXE_BINARY")
    (root / "binkw32.dll").write_bytes(b"MZ_BINKW32")
    (root / "mss32.dll").write_bytes(b"MZ_MSS32")
    (root / "d3d9.dll").write_bytes(b"MZ_D3D9")

    (root / "gm").mkdir(parents=True, exist_ok=True)
    (root / "gm" / "sentinel.gm1").write_text("asset", encoding="utf-8")
    (root / "maps").mkdir(parents=True, exist_ok=True)
    for m in ("Green Haven.map", "Arnon River.map", "Great Euphrates.map", "Dunes of Nicaea.map"):
        (root / "maps" / m).write_text("mapdata", encoding="utf-8")

    ucp_mods = root / "ucp" / "modules"
    ucp_plugs = root / "ucp" / "plugins"
    ucp_vs = root / "ucp" / "villagestudio"
    ucp_mods.mkdir(parents=True, exist_ok=True)
    ucp_plugs.mkdir(parents=True, exist_ok=True)
    ucp_vs.mkdir(parents=True, exist_ok=True)
    (ucp_vs / "logik.lua").write_text("-- synthetic logik.lua\n", encoding="utf-8")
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
    # Static game & UCP 3.0.8 boot files required for clean secure-mode startup
    (root / "cr.tex").write_bytes(b"CR_TEX_TEST_DATA")
    (root / "faces.bmp").write_bytes(b"BM_TEST_FACES")
    (root / "arrow.cur").write_bytes(b"CUR")
    (root / "help").mkdir(parents=True, exist_ok=True)
    (root / "help" / "readme.txt").write_text("help\n", encoding="utf-8")
    (root / "mapsExtreme").mkdir(parents=True, exist_ok=True)
    (root / "ucp" / "resources").mkdir(parents=True, exist_ok=True)
    (root / "ucp" / "extension-store.yml").write_text("store: test\n", encoding="utf-8")
    (root / "ucp" / "extension-store.yml.sig").write_text("VALID_STORE_SIG\n", encoding="utf-8")
    (root / "ucp" / "ucp-version.yml").write_text("version: 3.0.8\n", encoding="utf-8")


def test_verify_install_and_dialog_watcher_and_worker_provisioning(tmp_path):
    base = tmp_path / "base_install"
    _make_synthetic_install(base, balance_mode="ascension")

    # Healthy install passes cleanly and honestly reports unsigned modules (P1 #3)
    rep = verify_install(base, balance_mode="ascension", ausgleich=FAIR_AUSGLEICH_VALUE)
    assert rep.ok, f"Unexpected install errors: {rep.errors}"
    assert rep.load_order_count >= 17
    assert "selfaware-engine" in rep.unsigned_modules
    assert any("--ucp-no-security" in w for w in rep.warnings)

    # Strict require_signed_modules=True fails closed on unsigned selfaware-engine
    rep_strict_sig = verify_install(
        base,
        balance_mode="ascension",
        ausgleich=FAIR_AUSGLEICH_VALUE,
        require_signed_modules=True,
    )
    assert not rep_strict_sig.ok
    assert any("require_signed_modules=True" in e for e in rep_strict_sig.errors)

    # Signing all modules clears unsigned_modules and passes require_signed_modules=True
    sig_dir = base / "ucp" / "signatures"
    sig_dir.mkdir(parents=True, exist_ok=True)
    for mod_name in rep.unsigned_modules:
        (sig_dir / f"{mod_name}.sig").write_text("VALID_TEST_SIG\n", encoding="utf-8")
    rep_signed = verify_install(
        base,
        balance_mode="ascension",
        ausgleich=FAIR_AUSGLEICH_VALUE,
        require_signed_modules=True,
    )
    assert rep_signed.ok, f"Expected signed install to pass: {rep_signed.errors}"
    assert rep_signed.unsigned_modules == ()
    # Remove selfaware-engine sig so unsigned reporting remains exercised on workers below
    (sig_dir / "selfaware-engine.sig").unlink()

    # build_launch_args adds --ucp-no-security ONLY when allow_unsigned_modules=True (P1 #3)
    default_args = build_launch_args(
        base / "Stronghold Crusader.exe",
        tmp_path / "ud",
        base / "ucp-config.yml",
    )
    assert "--ucp-no-security" not in default_args
    unsigned_args = build_launch_args(
        base / "Stronghold Crusader.exe",
        tmp_path / "ud",
        base / "ucp-config.yml",
        allow_unsigned_modules=True,
    )
    assert "--ucp-no-security" in unsigned_args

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

    # DialogWatcher detects and dismisses blocking error dialogs while NEVER dismissing
    # interactive UCP security prompts or unrelated app windows (P1 #3)
    closed_hwnds: list[int] = []
    fake_windows = [
        WindowInfo(hwnd=101, pid=5000, class_name="StrongholdWindow", title="Stronghold Crusader"),
        WindowInfo(hwnd=202, pid=5000, class_name="#32770", title="UCP Fatal Lua Error"),
        WindowInfo(
            hwnd=250,
            pid=5000,
            class_name="#32770",
            title="UCP Security Warning: Unsigned module selfaware-engine",
        ),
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

    # Provision 2 truly isolated workers (P0 #2):
    # - Hardlinked EXE & DLLs inside worker_dir (same inode/content, distinct path from base_install)
    # - build_launch_args launches worker_dir / "Stronghold Crusader.exe" (NOT base_install)
    # - Private worker_dir / "ucp" / "ucp-config.yml" & worker_dir / "ucp" / "villagestudio"
    workers_root = tmp_path / "workers"
    layouts = provision_workers(
        base,
        workers_root,
        count=2,
        balance_mode="ascension",
        allow_unsigned_modules=True,
    )
    assert len(layouts) == 2
    base_exe = (base / "Stronghold Crusader.exe").resolve()
    base_exe_stat = base_exe.stat()
    for layout in layouts:
        worker_exe = layout.worker_dir / "Stronghold Crusader.exe"
        assert layout.exe_path == worker_exe
        assert worker_exe.is_file()
        assert worker_exe.resolve() != base_exe
        assert worker_exe.read_bytes() == base_exe.read_bytes()
        assert worker_exe.stat().st_ino == base_exe_stat.st_ino
        assert (layout.worker_dir / "binkw32.dll").is_file()
        assert (layout.worker_dir / "mss32.dll").is_file()
        assert (layout.worker_dir / "d3d9.dll").is_file()

        assert layout.launch_args[0] == str(worker_exe)
        assert "--ucp-allow-multiple-instances" in layout.launch_args
        assert "--ucp-game-data-path" in layout.launch_args
        assert "--ucp-config-file" in layout.launch_args
        assert "--ucp-no-security" in layout.launch_args
        cfg_idx = layout.launch_args.index("--ucp-config-file")
        assert layout.config_path == layout.worker_dir / "ucp" / "ucp-config.yml"
        assert layout.launch_args[cfg_idx + 1] == str(layout.config_path)

        assert (layout.worker_dir / "gm" / "sentinel.gm1").is_file()
        assert (layout.ucp_dir / "code.zip").is_file()
        assert (layout.ucp_dir / "villagestudio").is_dir()
        assert (layout.ucp_dir / "villagestudio" / "logik.lua").is_file()
        parsed_wcfg = parse_yaml(layout.config_path.read_text(encoding="utf-8"))
        assert "config-sparse" in parsed_wcfg and "config-full" in parsed_wcfg
        assert parsed_wcfg["config-full"]["load-order"]
        assert parsed_wcfg["config-full"]["league"]["worker_id"] == layout.worker_id
        w_rep = verify_install(layout.worker_dir, balance_mode="ascension")
        assert w_rep.ok, f"Provisioned worker invalid: {w_rep.errors}"
        # Opus P0-A: worker has ALL static boot files & asset folders required for secure-mode boot
        for rel_req in (
            "cr.tex",
            "faces.bmp",
            "arrow.cur",
            "ucp/code.zip",
            "ucp/extension-store.yml",
            "ucp/extension-store.yml.sig",
            "ucp/ucp-version.yml",
        ):
            assert (layout.worker_dir / rel_req).is_file(), f"Worker missing {rel_req}"
        for rel_dir in ("help", "mapsExtreme", "ucp/resources"):
            assert (layout.worker_dir / rel_dir).is_dir(), f"Worker missing {rel_dir}"

    # Missing cr.tex or extension-store.yml.sig fails verify_install()
    (layouts[0].worker_dir / "cr.tex").unlink()
    rep_no_tex = verify_install(layouts[0].worker_dir, balance_mode="ascension")
    assert not rep_no_tex.ok and any("cr.tex" in e for e in rep_no_tex.errors)
    (layouts[0].worker_dir / "ucp" / "extension-store.yml.sig").unlink()
    rep_no_sig = verify_install(layouts[0].worker_dir, balance_mode="ascension")
    assert not rep_no_sig.ok and any("extension-store.yml.sig" in e for e in rep_no_sig.errors)

    # Verify strict per-worker isolation of ucp/ucp-config.yml and ucp/villagestudio/
    w0_cfg = layouts[0].worker_dir / "ucp" / "ucp-config.yml"
    w1_cfg = layouts[1].worker_dir / "ucp" / "ucp-config.yml"
    w1_before = w1_cfg.read_text(encoding="utf-8")
    base_before = (base / "ucp-config.yml").read_text(encoding="utf-8")
    w0_cfg.write_text(w0_cfg.read_text(encoding="utf-8") + "# worker_00_only\n", encoding="utf-8")
    assert w1_cfg.read_text(encoding="utf-8") == w1_before
    assert (base / "ucp-config.yml").read_text(encoding="utf-8") == base_before

    (layouts[0].ucp_dir / "villagestudio" / "eye.json").write_text('{"tick":1}\n', encoding="utf-8")
    assert not (layouts[1].ucp_dir / "villagestudio" / "eye.json").exists()
    assert not (base / "ucp" / "villagestudio" / "eye.json").exists()

    teardown_workers(layouts)
    # Base assets, EXE, DLLs, AND base ucp/code.zip MUST remain completely untouched after teardown!
    assert (base / "Stronghold Crusader.exe").is_file()
    assert (base / "binkw32.dll").is_file()
    assert (base / "gm" / "sentinel.gm1").is_file()
    assert (base / "ucp" / "code.zip").is_file()
    assert (base / "ucp" / "villagestudio" / "logik.lua").is_file()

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

    # 6. P1 #2 bypass regression: 0 champions or 1 champion -> promoted=False!
    verdict_zero_champs = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=good_outcomes,
        mle_cis=good_cis,
        champion_fingerprints={},
        min_matches=40,
    )
    assert verdict_zero_champs["promoted"] is False
    assert verdict_zero_champs["diversity_ok"] is False

    verdict_one_champ = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=good_outcomes,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a},
        min_matches=40,
    )
    assert verdict_one_champ["promoted"] is False
    assert verdict_one_champ["diversity_ok"] is False

    # 7. P1 #2 bypass regression: selection-split matches NEVER count toward holdout promotion!
    selection_only = [
        MatchOutcome(
            o.match_id,
            o.block_id,
            o.mode,
            o.balance,
            o.start_gold,
            o.map_name,
            "selection",
            o.teams,
            o.ranks,
            o.duration_ticks,
            status=o.status,
        )
        for o in good_outcomes
    ]
    verdict_selection = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=selection_only,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a, "other": fp_b},
        min_matches=40,
    )
    assert verdict_selection["promoted"] is False
    assert verdict_selection["matches_ok"] is False
    assert verdict_selection["holdout_matches_for_lead"] == 0
    assert verdict_selection["non_holdout_excluded"] == len(selection_only)

    # 8. P1 #2 bypass regression: 4 matches x 10 duplicated copies (same match_ids) -> rejected!
    four_unique = good_outcomes[:2] + good_outcomes[20:22]  # 2 vanilla + 2 ascension wins
    padded_40 = [copy.deepcopy(m) for _ in range(10) for m in four_unique]
    assert len(padded_40) == 40
    verdict_dup_ids = evaluate_stage2_promotion(
        candidate_id="cand",
        incumbent_id="inc",
        holdout_outcomes=padded_40,
        mle_cis=good_cis,
        champion_fingerprints={"cand": fp_a, "other": fp_b},
        min_matches=40,
    )
    assert verdict_dup_ids["promoted"] is False
    assert verdict_dup_ids["matches_ok"] is False
    assert verdict_dup_ids["holdout_matches_for_lead"] == 4
    assert verdict_dup_ids["duplicate_match_ids_excluded"] == 36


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

    # Zero-restart cmd.startGold + eigenesGefecht loop & Tick-1 assertion
    last_gold = {"val": 0}

    def _mock_send(payload: dict) -> dict:
        if "startGold" in payload:
            sg = payload["startGold"]
            last_gold["val"] = int(sg["gold"] if isinstance(sg, dict) else sg)
            return {"ok": True}
        g = last_gold["val"]
        h_teams = payload["mensch_teams"]
        a_teams = payload["teams"]
        kis = payload["kis"]
        players = {
            1: {
                "gold": g,
                "team": h_teams[0],
                "current_ai": 0,
                "goods": {"wood": 100, "stone": 50},
            }
        }
        for idx, (tm, ki_id) in enumerate(zip(a_teams, kis, strict=True), start=2):
            players[idx] = {
                "gold": g,
                "team": tm,
                "current_ai": ki_id,
                "goods": {"wood": 100, "stone": 50},
            }
        return {
            "tick": 1,
            "map": payload["karte"],
            "seed": payload["seed"],
            "balance_mode": payload["balance_mode"],
            "ausgleich": payload["ausgleich"],
            "freeze_learning": payload["freeze_learning"],
            "startliste": list(payload["startliste"]),
            "players": players,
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
    assert ok_res.ok is True, ok_res.errors
    assert len(loop.commands_sent) == 2
    sg_cmd = loop.commands_sent[0]
    assert sg_cmd["startGold"]["gold"] == 3000
    assert sg_cmd["startGold"]["balance"] == "noAdvantage"
    assert sg_cmd["startGold"]["fair"] is True
    assert sg_cmd["startGold"]["league"] is True
    assert sg_cmd["ausgleich"] == FAIR_AUSGLEICH_VALUE
    assert "eigenesGefecht" not in sg_cmd

    skirmish_cmd = loop.commands_sent[1]
    assert skirmish_cmd["eigenesGefecht"] is True
    assert "startGold" not in skirmish_cmd
    assert skirmish_cmd["karte"] == "Green Haven"
    assert skirmish_cmd["ausgleich"] == FAIR_AUSGLEICH_VALUE
    assert skirmish_cmd["fair"] is True
    assert skirmish_cmd["league"] is True
    assert skirmish_cmd["menschen"] == 1
    assert skirmish_cmd["gegner"] == 1
    assert skirmish_cmd["kis"] == [4]  # Wolf-Vanilla -> character ID 4
    assert skirmish_cmd["mensch_teams"] == [1]
    assert skirmish_cmd["teams"] == [2]  # AI slots ONLY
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

    # P1 #4: Asymmetric starting goods FAIL even when expected_goods=None (dict AND eye.lua list!)
    asym_goods_dict = verify_tick1_resources(
        {
            "tick": 1,
            "ausgleich": 3,
            "freeze_learning": True,
            "players": {
                1: {"gold": 3000, "goods": {"wood": 100, "stone": 50}},
                2: {"gold": 3000, "goods": {"wood": 60, "stone": 50}},
            },
        },
        expected_gold=3000,
    )
    assert asym_goods_dict.ok is False
    assert any("Asymmetric Tick-1 starting goods" in e for e in asym_goods_dict.errors)

    g1 = [0] * 24
    g1[1] = 80
    g1[14] = 3000
    g2 = list(g1)
    g2[1] = 40
    asym_goods_list = verify_tick1_resources(
        {
            "tick": 1,
            "ausgleich": 3,
            "freeze_learning": True,
            "players": [
                {"slot": 1, "goods": g1},
                {"slot": 2, "goods": g2},
            ],
        },
        expected_gold=3000,
    )
    assert asym_goods_list.ok is False
    assert any("Asymmetric Tick-1 starting goods" in e for e in asym_goods_list.errors)

    # P0 #1: verify_tick1_resources catches team, current_ai, map & balance_mode mismatches
    bad_meta_t1 = verify_tick1_resources(
        {
            "tick": 1,
            "map": "Arnon River",
            "balance_mode": "vanilla",
            "ausgleich": 3,
            "freeze_learning": True,
            "players": {
                1: {"gold": 3000, "team": 1, "current_ai": 0, "goods": {"wood": 80}},
                2: {"gold": 3000, "team": 3, "current_ai": 7, "goods": {"wood": 80}},
            },
        },
        expected_gold=3000,
        expected_teams={1: 1, 2: 2},
        expected_ai_types={1: 0, 2: 4},
        expected_map="Green Haven.map",
        expected_balance_mode="ascension",
    )
    assert bad_meta_t1.ok is False
    assert any("team=" in e for e in bad_meta_t1.errors)
    assert any("current_ai=" in e for e in bad_meta_t1.errors)
    assert any("map=" in e for e in bad_meta_t1.errors)
    assert any("balance_mode=" in e for e in bad_meta_t1.errors)


def test_prepare_match_executes_real_logik_lua_in_lupa_sandbox():
    """P0 #1 end-to-end contract test: feeds ZeroRestartMatchLoop.prepare_match()'s ACTUAL
    emitted commands directly into `bridge/villagestudio/logik.lua` under lupa and verifies
    exact lobby memory (`gruppe` 2v2 `[1,1,2,2]`, `aiArr`, `kartName`, `ausgleich`, `0x00616690/94`)."""
    lupa = pytest.importorskip("lupa")
    logik_src = (REPO / "bridge" / "villagestudio" / "logik.lua").read_text(encoding="utf-8")

    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    mem_bytes: dict[int, int] = {}
    exposed_calls: list[tuple[int, tuple[int, ...]]] = []
    logs: list[tuple[int, str]] = []

    def _read_byte(addr: int) -> int:
        return mem_bytes.get(int(addr), 0)

    def _write_byte(addr: int, val: int) -> None:
        mem_bytes[int(addr)] = int(val) & 0xFF

    def _read_small(addr: int) -> int:
        a = int(addr)
        v = _read_byte(a) | (_read_byte(a + 1) << 8)
        return v - 0x10000 if v >= 0x8000 else v

    def _write_small(addr: int, val: int) -> None:
        a = int(addr)
        v = int(val) & 0xFFFF
        mem_bytes[a] = v & 0xFF
        mem_bytes[a + 1] = (v >> 8) & 0xFF

    def _read_int(addr: int) -> int:
        a = int(addr)
        return (
            _read_byte(a)
            | (_read_byte(a + 1) << 8)
            | (_read_byte(a + 2) << 16)
            | (_read_byte(a + 3) << 24)
        )

    def _write_int(addr: int, val: int) -> None:
        a = int(addr)
        v = int(val) & 0xFFFFFFFF
        for off in range(4):
            mem_bytes[a + off] = (v >> (8 * off)) & 0xFF

    def _expose_code(addr: int, _nargs: int = 0, _cc: int = 0):
        fn_addr = int(addr)

        def _stub(*args: int) -> int:
            exposed_calls.append((fn_addr, tuple(int(x) for x in args)))
            return 0

        return _stub

    def _log_fn(lvl: int, msg: str) -> None:
        logs.append((int(lvl), str(msg)))

    def _to_lua(obj: object) -> object:
        if isinstance(obj, dict):
            return lua.table_from({k: _to_lua(v) for k, v in obj.items()})
        if isinstance(obj, (list, tuple)):
            return lua.table_from([_to_lua(v) for v in obj])
        return obj

    core_tbl = lua.table_from(
        {
            "readByte": _read_byte,
            "writeByte": _write_byte,
            "readSmallInteger": _read_small,
            "writeSmallInteger": _write_small,
            "readInteger": _read_int,
            "writeInteger": _write_int,
            "exposeCode": _expose_code,
        }
    )
    g = lua.globals()
    g.core = core_tbl
    g.log = _log_fn
    g.INFO = 1
    g.WARNING = 2

    loader = lua.eval(
        """
        function(src)
          local chunk, err = load(src, "@bridge/villagestudio/logik.lua", "t")
          assert(chunk, err)
          return chunk({})
        end
        """
    )
    logik_mod = loader(logik_src)

    # Addresses from bridge/villagestudio/logik.lua
    start_gold_human_addr = 0x00616690
    start_gold_ai_addr = 0x00616694
    ai_arr_addr = 0x0191DE7C
    gruppe_addr = 0x01A275B5
    kart_name_addr = 0x01A22F9C
    ausgleich_addr = 0x01A24A4C
    # PR #2 strict SPIELART guard requires active lobby mode 1 (Normal Skirmish) at 0x01A245A4
    _write_int(0x01A245A4, 1)

    def _read_cstr(base: int) -> str:
        out: list[int] = []
        for i in range(128):
            b = _read_byte(base + i)
            if b == 0:
                break
            out.append(b)
        return bytes(out).decode("ascii")

    def _send_to_logik(cmd: dict) -> dict:
        logik_mod.handleCommand(_to_lua(cmd))
        if not cmd.get("eigenesGefecht"):
            return {"ok": True}
        # Construct Tick-1 snapshot directly from the real Lua memory written by logik.lua!
        human_gold = _read_int(start_gold_human_addr)
        ai_gold = _read_int(start_gold_ai_addr)
        players = {}
        for slot in range(1, 5):
            slot_gold = human_gold if slot == 1 else ai_gold
            goods_24 = [0] * 24
            goods_24[1] = 80  # wood
            goods_24[3] = 40  # stone
            goods_24[14] = slot_gold
            players[slot] = {
                "gold": slot_gold,
                "team": _read_byte(gruppe_addr + slot),
                "current_ai": _read_int(ai_arr_addr + slot * 4),
                "goods": goods_24,
            }
        return {
            "tick": 1,
            "map": _read_cstr(kart_name_addr),
            "seed": _read_int(0x01A279C4),
            "balance_mode": cmd["balance_mode"],
            "ausgleich": _read_int(ausgleich_addr),
            "freeze_learning": cmd["freeze_learning"],
            "startliste": [_read_byte(0x01A275D0 + i) for i in range(8)],
            "players": players,
        }

    loop = ZeroRestartMatchLoop(_send_to_logik, freeze_learning=True)
    # Opus P0-B: pass real schedule.py map name WITH `.map` suffix; logik.lua must receive `"Green Haven"` (no `.map.map`!)
    res = loop.prepare_match(
        match_id="lupa_2v2_contract",
        map_name="Green Haven.map",
        start_gold=3000,
        seed=20260226,
        balance_mode="ascension",
        seats=[1, 2, 3, 4],
        agents=["assassin_raider", "eco_boomer", "Wolf-Vanilla", "Saladin-Vanilla"],
        teams=[1, 1, 2, 2],
    )
    assert res.ok is True, f"Tick-1 verification failed against real logik.lua: {res.errors}"

    # Verify exact lobby memory written by bridge/villagestudio/logik.lua
    assert _read_int(start_gold_human_addr) == 3000
    assert _read_int(start_gold_ai_addr) == 3000
    assert [_read_byte(gruppe_addr + s) for s in (1, 2, 3, 4)] == [1, 1, 2, 2]
    assert [_read_byte(gruppe_addr + s) for s in (5, 6, 7, 8)] == [0xFF, 0xFF, 0xFF, 0xFF]
    assert [_read_int(ai_arr_addr + s * 4) for s in (1, 2, 3, 4)] == [0, 12, 4, 5]
    # Deterministic startliste corners written to posArr = 0x01A275D0 (0-based player IDs per
    # OpenSHC GetPlayerPosition 0x0042AC60: posArr[pos] + 1 == playerID, 246 == empty)
    pos_bytes = [_read_byte(0x01A275D0 + i) for i in range(8)]
    assert pos_bytes == [0, 1, 2, 3, 246, 246, 246, 246]

    def _get_player_position(player_id: int) -> int:
        for idx in range(8):
            if _read_byte(0x01A275D0 + idx) + 1 == player_id:
                return idx + 1
        return 0

    assert [_get_player_position(s) for s in (1, 2, 3, 4, 5)] == [1, 2, 3, 4, 0]

    # Explicit start_corners=[3, 1, 4, 2] maps seats [1,2,3,4] to corners [3,1,4,2]
    res_swap = loop.prepare_match(
        match_id="lupa_2v2_explicit_corners",
        map_name="Green Haven.map",
        start_gold=3000,
        seed=20260226,
        balance_mode="ascension",
        seats=[1, 2, 3, 4],
        agents=["assassin_raider", "eco_boomer", "Wolf-Vanilla", "Saladin-Vanilla"],
        teams=[1, 1, 2, 2],
        start_corners=[3, 1, 4, 2],
    )
    assert res_swap.ok is True
    assert [_read_byte(0x01A275D0 + i) for i in range(8)] == [1, 3, 0, 2, 246, 246, 246, 246]
    assert [_get_player_position(s) for s in (1, 2, 3, 4, 5)] == [3, 1, 4, 2, 0]
    written_map = _read_cstr(kart_name_addr)
    assert written_map == "Green Haven" and not written_map.lower().endswith(".map")
    assert _read_int(ausgleich_addr) == 3
    called_addrs = [addr for addr, _ in exposed_calls]
    assert 0x00441270 in called_addrs  # starteGefecht
    assert 0x0046B340 in called_addrs  # zeigeMenue(CORE, 14, 0)
    assert 0x0046A760 in called_addrs  # saat RNG init call (Opus P1-B)

    # Opus P1-B: paired same-seed matches write identical deterministic `saat` memory; different seed differs
    saat_snapshot_1 = (
        _read_int(0x01A279C4),
        _read_small(0x01A279C0),
        _read_small(0x01A279C2),
        _read_int(0x01A3160C),
        _read_int(0x01A31608),
    )
    assert any("feste Saat gesetzt" in msg for _, msg in logs)
    loop.prepare_match(
        match_id="lupa_2v2_contract_swap",
        map_name="Green Haven.map",
        start_gold=3000,
        seed=20260226,
        balance_mode="ascension",
        seats=[1, 2, 3, 4],
        agents=["eco_boomer", "assassin_raider", "Saladin-Vanilla", "Wolf-Vanilla"],
        teams=[1, 1, 2, 2],
    )
    saat_snapshot_2 = (
        _read_int(0x01A279C4),
        _read_small(0x01A279C0),
        _read_small(0x01A279C2),
        _read_int(0x01A3160C),
        _read_int(0x01A31608),
    )
    assert saat_snapshot_1 == saat_snapshot_2
    loop.prepare_match(
        match_id="lupa_2v2_diff_seed",
        map_name="Green Haven.map",
        start_gold=3000,
        seed=999999,
        balance_mode="ascension",
        seats=[1, 2, 3, 4],
        agents=["assassin_raider", "eco_boomer", "Wolf-Vanilla", "Saladin-Vanilla"],
        teams=[1, 1, 2, 2],
    )
    saat_snapshot_3 = (
        _read_int(0x01A279C4),
        _read_small(0x01A279C0),
        _read_small(0x01A279C2),
        _read_int(0x01A3160C),
        _read_int(0x01A31608),
    )
    assert saat_snapshot_3 != saat_snapshot_1

    # Opus P1-A: Live Player enforces fairness_profile (strips enemy 67/68 + private gold/goods + warns) & wits_tier cadence
    from ai import run as ai_run
    from ai.mind.decision import EngineBridgeConfig

    said: list[str] = []
    cfg_strict = EngineBridgeConfig(
        enabled=True,
        fairness_profile="fair_human_strict",
        wits_tier="novice",
        telemetry_enabled=True,
        balance_auto_probe=True,
    )
    table = ai_run.building_table()
    player = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=said.append,
        slot=2,
        engine_config=cfg_strict,
    )
    assert player.fairness_gate is not None
    assert player.wits_cadence_scale == 2.0
    raw_view = {
        "view": ai_run.MATCH_VIEW,
        "tick": 100,
        "seed": 1,
        "map": "Green Haven",
        "buildings": {"2:67": 4, "3:67": 12, "3:68": 6, "3:1": 3},
        "players": [
            {"slot": 2, "gold": 1200, "goods": [0] * 24, "tax_level": 3, "team": 1},
            {
                "slot": 3,
                "gold": 9999,
                "goods": [999] * 24,
                "tax_level": 7,
                "popularity": 8500,
                "pop_food": 800,
                "fear": -5,
                "fear_level": -5,
                "team": 2,
            },
        ],
    }
    clean_view = player.enforce_fairness_view(raw_view)
    assert clean_view["buildings"] == {"2:67": 4, "3:1": 3}
    p3 = [p for p in clean_view["players"] if p["slot"] == 3][0]
    for hidden_field in (
        "gold",
        "goods",
        "tax_level",
        "popularity",
        "pop_food",
        "fear",
        "fear_level",
    ):
        assert hidden_field not in p3
    p2 = [p for p in clean_view["players"] if p["slot"] == 2][0]
    assert p2["gold"] == 1200 and p2["tax_level"] == 3
    assert any("fair_human_strict" in s for s in said)

    # seen["buildings"] in the REAL bridge {"columns", "rows"} table format strips enemy killing
    # pits (67) & pitch ditches (68) without mutating the cached table, AND castle_seen() never
    # leaks enemy pitch (68) into player.built (F12).
    from ai.record import tables as rec_tables

    raw_bldg_text = (
        "nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer ex ey\n"
        "1 2 67 1 1 100 1 1 0 0 0 0 0 0 0\n"
        "2 3 67 2 2 100 2 1 0 0 0 0 0 0 0\n"
        "3 3 68 3 3 100 3 1 0 0 0 0 0 0 0\n"
        "4 3 1 4 4 100 4 1 0 0 0 0 0 0 0\n"
    )
    _, raw_table = rec_tables.table(raw_bldg_text, rec_tables.BUILDING_COLUMNS)
    orig_row_count = len(raw_table["rows"])
    clean_table = player.enforce_fairness_buildings(raw_table)
    assert clean_table is not raw_table
    assert len(raw_table["rows"]) == orig_row_count  # MatchCache input is NEVER mutated
    o_idx = clean_table["columns"].index("owner")
    t_idx = clean_table["columns"].index("type")
    assert [(r[o_idx], r[t_idx]) for r in clean_table["rows"]] == [(2, 67), (3, 1)]

    # Verify enforce_fairness_seen returns a shallow copy & castle_seen excludes enemy pitch (3,3)
    raw_seen = {"tick": 100, "buildings": raw_table, "units": {"columns": [], "rows": []}}
    clean_seen = player.enforce_fairness_seen(raw_seen)
    assert len(clean_seen["buildings"]["rows"]) == 2
    assert len(raw_seen["buildings"]["rows"]) == 4  # snapshot/cache still untouched
    player.slot = 2
    player._allies = ()
    player.castle_seen(raw_table)
    assert all((x, y) != (3, 3) and (x, y) != (2, 2) for x, y, _s in player.built)
    assert any((x, y) == (1, 1) for x, y, _s in player.built)
    assert any((x, y) == (4, 4) for x, y, _s in player.built)

    # novice wits_tier (2.0x) doubles Player.due() minimum tick gap from 40 -> 80;
    # grandmaster (0.5x) halves it from 40 -> 20
    player.slot = 2
    player.last = {"seed": 1, "map": "Green Haven", "tick": 100}
    player.led = 100
    player.home = (200, 200)
    player.started = True
    player.stopped = False
    due_view_140 = {
        "view": ai_run.MATCH_VIEW,
        "tick": 140,
        "seed": 1,
        "map": "Green Haven",
        "buildings": {"2:40": 1},
        "units": {"2:22": 4},
    }
    due_view_180 = dict(due_view_140, tick=180)
    due_view_120 = dict(due_view_140, tick=120)
    assert player.due(due_view_140) is False
    assert player.due(due_view_180) is True
    gm_player = ai_run.Player(
        send=lambda _cmds: [],
        table=table,
        read_file=lambda _name: "",
        say=lambda _m: None,
        slot=2,
        engine_config=EngineBridgeConfig(
            enabled=True,
            fairness_profile="fair_vs_shc_ai",
            wits_tier="grandmaster",
        ),
    )
    gm_player.slot = 2
    gm_player.last = {"seed": 1, "map": "Green Haven", "tick": 100}
    gm_player.led = 100
    gm_player.home = (200, 200)
    gm_player.started = True
    gm_player.stopped = False
    assert gm_player.wits_cadence_scale == 0.5
    assert gm_player.due(due_view_120) is True

    # Verify logik.lua cmd.startGold rejects unfair human!=computer when fair=true
    _write_int(start_gold_human_addr, 3000)
    _write_int(start_gold_ai_addr, 3000)
    logik_mod.handleCommand(
        _to_lua(
            {
                "startGold": {
                    "mode": "normal",
                    "balance": "noAdvantage",
                    "human": 9000,
                    "computer": 1000,
                    "fair": True,
                }
            }
        )
    )
    assert _read_int(start_gold_human_addr) == 3000
    assert _read_int(start_gold_ai_addr) == 3000
    assert any(lvl == 2 and "STARTGOLD abgelehnt" in msg for lvl, msg in logs)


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
    assert summary_json["competitive_promoted"] is False
    assert res.promotion_summary["competitive_promoted"] is False
    assert res.promotion_summary["simulated"] is True
    assert "simulated_smoke_passed" in res.promotion_summary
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


# ---------------------------------------------------------------------------
# 8. PR #7 Astra & Opus P0/P1 Fail-Closed Competitive Promotion Gate Probes
# ---------------------------------------------------------------------------


def _build_strict_24_cell_live_panel(
    *,
    blocks_per_cell: int = 2,
    cand_id: str = "Cand",
    inc_id: str = "Inc",
) -> tuple[list[MatchOutcome], list[MatchSpec]]:
    """Build a complete 24-cell live panel & matching `MatchSpec` schedule:
    2-game 1v1 swaps, 4-game mirrored 2v2, and 12-game 3-order FFA4 Latin squares."""
    from tools.league.schedule import FFA4_THREE_ORDER_PERMS, SeatAssignment

    live_meta = {
        "provenance": "live",
        "simulated": False,
        "synthetic": False,
        "freeze_learning": True,
        "ausgleich": 3,
        "tick1_ok": True,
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
    outcomes: list[MatchOutcome] = []
    schedule: list[MatchSpec] = []
    block_seq = 0
    for bal, gold, mode in DEFAULT_24_SLICE_CELLS:
        for b_rep in range(blocks_per_cell):
            pid = f"strict:{bal}:{gold}:{mode}:{b_rep}:{block_seq:04d}"
            seed = 900_000 + block_seq * 97
            block_meta = {**live_meta, "seed": seed}
            flavor = "split" if (block_seq % 7 == 0 and b_rep == 1) else "cand_win"
            if mode == "1v1":
                r0, r1 = ((1, 2), (2, 1)) if flavor == "cand_win" else ((1, 2), (1, 2))
                for m_idx, (teams, ranks) in enumerate(
                    ((((cand_id,), (inc_id,)), r0), (((inc_id,), (cand_id,)), r1))
                ):
                    mid = f"{pid}:m{m_idx}"
                    seats = (
                        SeatAssignment(slot=1, team=1, agent_id=teams[0][0], corner=0),
                        SeatAssignment(slot=2, team=2, agent_id=teams[1][0], corner=1),
                    )
                    schedule.append(
                        MatchSpec(
                            match_id=mid,
                            block_id=pid,
                            parent_block_id=pid,
                            mode="1v1",
                            balance=bal,
                            start_gold=int(gold),
                            map_name="Great Euphrates.map",
                            split="holdout",
                            seed=seed,
                            seats=seats,
                        )
                    )
                    outcomes.append(
                        MatchOutcome(
                            mid,
                            pid,
                            "1v1",
                            bal,
                            gold,
                            "Great Euphrates.map",
                            "holdout",
                            teams,
                            ranks,
                            20000,
                            metadata={**block_meta, "attempt_uid": f"att:{mid}"},
                            parent_block_id=pid,
                        )
                    )
            elif mode == "2v2":
                r0, r1 = ((1, 2), (2, 1)) if flavor == "cand_win" else ((1, 2), (1, 2))
                for sub_i, (ta, tb) in enumerate(
                    (
                        ((cand_id, "AllyA"), (inc_id, "AllyB")),
                        (("AllyA", cand_id), ("AllyB", inc_id)),
                    )
                ):
                    sbid = f"{pid}:sub{sub_i}"
                    for m_i, (teams, ranks) in enumerate((((ta, tb), r0), ((tb, ta), r1))):
                        mid = f"{pid}:s{sub_i}m{m_i}"
                        seats = (
                            SeatAssignment(slot=1, team=1, agent_id=teams[0][0], corner=0),
                            SeatAssignment(slot=2, team=1, agent_id=teams[0][1], corner=1),
                            SeatAssignment(slot=3, team=2, agent_id=teams[1][0], corner=2),
                            SeatAssignment(slot=4, team=2, agent_id=teams[1][1], corner=3),
                        )
                        schedule.append(
                            MatchSpec(
                                match_id=mid,
                                block_id=sbid,
                                parent_block_id=pid,
                                mode="2v2",
                                balance=bal,
                                start_gold=int(gold),
                                map_name="Flood plains of Jordan.map",
                                split="holdout",
                                seed=seed,
                                seats=seats,
                            )
                        )
                        outcomes.append(
                            MatchOutcome(
                                mid,
                                sbid,
                                "2v2",
                                bal,
                                gold,
                                "Flood plains of Jordan.map",
                                "holdout",
                                teams,
                                ranks,
                                22000,
                                metadata={**block_meta, "attempt_uid": f"att:{mid}"},
                                parent_block_id=pid,
                            )
                        )
            else:  # ffa4 12-game 3-order parent block (ABCD, ACBD, ABDC x 4 rotations)
                base_players = (cand_id, inc_id, "Wolf-Vanilla", "Saladin-Vanilla")
                for ord_i, perm in enumerate(FFA4_THREE_ORDER_PERMS):
                    ordered = tuple(base_players[i] for i in perm)
                    sbid = f"{pid}:ord{ord_i}"
                    for rot in range(4):
                        mid = f"{pid}:o{ord_i}:r{rot}"
                        corners = tuple(ordered[(c + rot) % 4] for c in range(4))
                        teams = tuple((agent,) for agent in corners)
                        if flavor == "cand_win" or rot % 2 == 0:
                            rank_map = {
                                cand_id: 1,
                                "Wolf-Vanilla": 2,
                                inc_id: 3,
                                "Saladin-Vanilla": 4,
                            }
                        else:
                            rank_map = {
                                inc_id: 1,
                                "Wolf-Vanilla": 2,
                                cand_id: 3,
                                "Saladin-Vanilla": 4,
                            }
                        ranks = tuple(rank_map[agent] for agent in corners)
                        seats = tuple(
                            SeatAssignment(
                                slot=c + 1,
                                team=c + 1,
                                agent_id=corners[c],
                                corner=c,
                            )
                            for c in range(4)
                        )
                        schedule.append(
                            MatchSpec(
                                match_id=mid,
                                block_id=sbid,
                                parent_block_id=pid,
                                mode="ffa4",
                                balance=bal,
                                start_gold=int(gold),
                                map_name="Flood plains of Jordan.map",
                                split="holdout",
                                seed=seed,
                                seats=seats,
                            )
                        )
                        outcomes.append(
                            MatchOutcome(
                                mid,
                                sbid,
                                "ffa4",
                                bal,
                                gold,
                                "Flood plains of Jordan.map",
                                "holdout",
                                teams,
                                ranks,
                                26000,
                                metadata={**block_meta, "attempt_uid": f"att:{mid}"},
                                parent_block_id=pid,
                            )
                        )
            block_seq += 1
    return outcomes, schedule


def _diverse_promotion_fingerprints() -> dict[str, StrategyFingerprint]:
    return {
        "Cand": StrategyFingerprint.from_counts(
            units={"stealth_strike": 80},
            economy_chains={"mercenary_gold": 80},
            fortification={"minimal_keep": 80},
            tempo_posture={"early_raid": 80},
        ),
        "Other": StrategyFingerprint.from_counts(
            units={"siege_breach": 80},
            economy_chains={"weapon_workshops": 80},
            fortification={"towers": 80},
            tempo_posture={"turtle_scale": 80},
        ),
    }


def test_validate_parent_block_fairness_rejects_truncated_2v2_and_ffa4():
    """Astra P0 #2: validate_parent_block_fairness rejects 2-game 2v2 and 4-game/8-game FFA4."""
    # Valid complete parent blocks pass
    s_1v1 = generate_1v1_paired_swaps(
        [("A", "B")], maps=("Green Haven.map",), gold_tiers=(3000,), balances=("vanilla",)
    )
    s_2v2 = generate_2v2_mirrored_blocks(
        [(("A1", "A2"), ("B1", "B2"))],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
    )
    s_ffa = generate_ffa4_three_order_latin_squares(
        [("P0", "P1", "P2", "P3")],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("ascension",),
    )
    assert validate_parent_block_fairness(s_1v1)[0] is True
    assert validate_parent_block_fairness(s_2v2)[0] is True
    assert validate_parent_block_fairness(s_ffa)[0] is True

    # Truncated 2-game 2v2 (legacy paired swap OR first 2 of 4 mirrored) -> REJECTED!
    s_2v2_legacy = generate_2v2_paired_swaps(
        [(("A1", "A2"), ("B1", "B2"))],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
    )
    ok_2v2_legacy, errs_2v2_legacy = validate_parent_block_fairness(s_2v2_legacy)
    assert ok_2v2_legacy is False
    assert any("expected 4" in e for e in errs_2v2_legacy)

    ok_2v2_trunc, errs_2v2_trunc = validate_parent_block_fairness(s_2v2[:2])
    assert ok_2v2_trunc is False
    assert any("expected 4" in e for e in errs_2v2_trunc)

    # Truncated 4-game FFA4 (single Latin square OR 4 of 12 / 8 of 12) -> REJECTED!
    s_ffa_4 = generate_ffa4_latin_squares(
        [("P0", "P1", "P2", "P3")],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("ascension",),
    )
    ok_ffa_4, errs_ffa_4 = validate_parent_block_fairness(s_ffa_4)
    assert ok_ffa_4 is False
    assert any("expected 12" in e for e in errs_ffa_4)

    ok_ffa_trunc4, _ = validate_parent_block_fairness(s_ffa[:4])
    ok_ffa_trunc8, _ = validate_parent_block_fairness(s_ffa[:8])
    assert ok_ffa_trunc4 is False
    assert ok_ffa_trunc8 is False


def test_competitive_promotion_baseline_and_default_min_blocks_per_cell():
    """Baseline clean 48-block (2/cell, MatchSpec-verified) panel promotes; 1/cell fails default gate."""
    diverse_fps = _diverse_promotion_fingerprints()
    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    assert validate_parent_block_fairness(sched)[0] is True

    ok_verdict = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=120,
        seed=42,
        expected_schedule=sched,
    )
    assert ok_verdict["promoted"] is True, ok_verdict["rejection_reasons"]
    assert ok_verdict["competitive_promoted"] is True
    assert ok_verdict["schedule_integrity_ok"] is True
    assert ok_verdict["required_min_blocks_per_cell"] == 2
    assert ok_verdict["incumbent_coverage_ok"] is True
    assert ok_verdict["matched_mode_coverage_ok"] is True
    assert ok_verdict["no_duplicate_match_ids_ok"] is True

    # Default min_blocks_per_cell=2 rejects 1-block-per-cell panels
    panel_1, _ = _build_strict_24_cell_live_panel(blocks_per_cell=1)
    v_one_per_cell = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel_1,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=24,
        n_resamples=80,
    )
    assert v_one_per_cell["promoted"] is False
    assert v_one_per_cell["coverage_ok"] is False


def test_competitive_promotion_rejects_truncated_blocks_even_with_spare_coverage():
    """Truncating 2v2 or FFA4 parents fails closed even when 3 blocks/cell provide spare coverage."""
    diverse_fps = _diverse_promotion_fingerprints()
    panel, _ = _build_strict_24_cell_live_panel(blocks_per_cell=2)

    # Dropping 2 of 4 games in ONE 2v2 parent block -> excluded & promoted=False
    target_2v2_pid = next(o.effective_parent_block_id for o in panel if o.mode == "2v2")
    dropped_2v2 = [
        o
        for o in panel
        if not (o.effective_parent_block_id == target_2v2_pid and ":sub1" in o.block_id)
    ]
    complete_2v2, excl_2v2 = filter_complete_parent_blocks(dropped_2v2)
    assert target_2v2_pid not in complete_2v2 and excl_2v2 >= 1
    v_drop_2v2 = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=dropped_2v2,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=80,
    )
    assert v_drop_2v2["promoted"] is False
    assert v_drop_2v2["schedule_integrity_ok"] is False
    assert v_drop_2v2["corrupted_blocks"] >= 1
    assert v_drop_2v2["coverage_ok"] is False

    # Astra P0 #2: Truncating ONE FFA4 parent to 4 games with 3 blocks/cell (spare coverage!)
    # MUST STILL fail closed via schedule_integrity_ok=False!
    panel_3, _ = _build_strict_24_cell_live_panel(blocks_per_cell=3)
    target_ffa_pid = next(o.effective_parent_block_id for o in panel_3 if o.mode == "ffa4")
    dropped_ffa_spare = [
        o
        for o in panel_3
        if not (
            o.effective_parent_block_id == target_ffa_pid
            and (":ord1" in o.block_id or ":ord2" in o.block_id)
        )
    ]
    v_drop_ffa = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=dropped_ffa_spare,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=80,
    )
    assert v_drop_ffa["promoted"] is False
    assert v_drop_ffa["schedule_integrity_ok"] is False
    assert v_drop_ffa["corrupted_blocks"] >= 1


def test_competitive_promotion_rejects_duplicates_and_spoofed_provenance():
    """Appended duplicate match_ids and synthetic/simulated flags (even with provenance='live') fail closed."""
    diverse_fps = _diverse_promotion_fingerprints()
    panel, _ = _build_strict_24_cell_live_panel(blocks_per_cell=2)

    # Simulated duplicate with existing match_id
    sim_dup = MatchOutcome(
        **{
            **panel[0].__dict__,
            "metadata": {"provenance": "simulated", "simulated": True},
        }
    )
    panel_sim_dup = [*panel, sim_dup]
    complete_dup, excl_dup = filter_complete_parent_blocks(panel_sim_dup)
    assert panel[0].effective_parent_block_id not in complete_dup and excl_dup >= 1
    v_sim_dup = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel_sim_dup,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
    )
    assert v_sim_dup["promoted"] is False
    assert v_sim_dup["provenance_ok"] is False
    assert v_sim_dup["no_duplicate_match_ids_ok"] is False
    assert v_sim_dup["simulated_outcomes_rejected"] == 1

    # Live duplicate with existing match_id
    v_live_dup = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=[*panel, panel[0]],
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
    )
    assert v_live_dup["promoted"] is False
    assert v_live_dup["no_duplicate_match_ids_ok"] is False

    # Spoofed simulated/synthetic flags with provenance='live'
    spoofed_metas = [
        {"provenance": "live", "synthetic": True},
        {"provenance": "live", "synthetic": 1},
        {"provenance": "live", "synthetic": "true"},
        {"provenance": "live", "simulated": 1},
        {"provenance": "live", "simulated": "true"},
        {"provenance": "live", "simulated": "yes"},
        {"provenance": "live", "simulated": "1"},
    ]
    for bad_meta in spoofed_metas:
        spoofed_row = MatchOutcome(**{**panel[0].__dict__, "metadata": bad_meta})
        assert is_live_provenance(spoofed_row) is False, f"Failed to reject {bad_meta}"
    v_spoof = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=[
            MatchOutcome(**{**panel[0].__dict__, "metadata": spoofed_metas[0]}),
            *panel[1:],
        ],
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
    )
    assert v_spoof["promoted"] is False
    assert v_spoof["provenance_ok"] is False


def test_competitive_promotion_rejects_missing_incumbent_cells_and_unmatched_modes():
    """Removing incumbent from one cell or separating candidate/incumbent by mode fails closed."""
    diverse_fps = _diverse_promotion_fingerprints()
    panel, _ = _build_strict_24_cell_live_panel(blocks_per_cell=2)

    target_cell = ("ascension", 10000, "2v2")
    no_inc_in_cell: list[MatchOutcome] = []
    for o in panel:
        if (o.balance, o.start_gold, o.mode) == target_cell:
            replaced_teams = tuple(
                tuple("OtherOpp" if a == "Inc" else a for a in team) for team in o.teams
            )
            no_inc_in_cell.append(MatchOutcome(**{**o.__dict__, "teams": replaced_teams}))
        else:
            no_inc_in_cell.append(o)
    v_no_inc = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=no_inc_in_cell,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
    )
    assert v_no_inc["promoted"] is False
    assert v_no_inc["candidate_coverage_ok"] is True
    assert v_no_inc["incumbent_coverage_ok"] is False
    assert target_cell in v_no_inc["incumbent_missing_cells"]

    # Candidate & incumbent meet ONLY in 1v1 (2v2 and ffa4 in separate unmatched blocks)
    unmatched_modes: list[MatchOutcome] = []
    for o in panel:
        if o.mode == "1v1":
            unmatched_modes.append(o)
        else:
            cand_teams = tuple(
                tuple("OtherOpp" if a == "Inc" else a for a in team) for team in o.teams
            )
            inc_teams = tuple(
                tuple("OtherCand" if a == "Cand" else a for a in team) for team in o.teams
            )
            unmatched_modes.append(MatchOutcome(**{**o.__dict__, "teams": cand_teams}))
            unmatched_modes.append(
                MatchOutcome(
                    **{
                        **o.__dict__,
                        "match_id": f"{o.match_id}:inc_sep",
                        "block_id": f"{o.block_id}:inc_sep",
                        "parent_block_id": f"{o.effective_parent_block_id}:inc_sep",
                        "teams": inc_teams,
                        "metadata": {**o.metadata, "attempt_uid": f"att:{o.match_id}:inc_sep"},
                    }
                )
            )
    v_1v1_only = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=unmatched_modes,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=16,
        n_resamples=60,
    )
    assert v_1v1_only["promoted"] is False
    assert v_1v1_only["candidate_coverage_ok"] is True
    assert v_1v1_only["matched_mode_coverage_ok"] is False
    assert set(v_1v1_only["missing_matched_modes"]) == {"2v2", "ffa4"}


def test_competitive_promotion_rejects_spoofed_seating_orders_and_mixed_gold():
    """Astra P0 #2 & Opus P1: invalid mirrored 2v2 seatings, repeated FFA order 0,
    unscheduled opponents, separated 2v2 subblocks, and mixed-gold parent blocks all fail closed."""
    diverse_fps = _diverse_promotion_fingerprints()
    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)

    # 1. Replace every mirrored 2v2 seating (sub1) with original seating (sub0) preserving IDs
    unmirrored_2v2: list[MatchOutcome] = []
    for o in panel:
        if o.mode == "2v2" and ":sub1" in o.block_id:
            # Flip inner teammate ordering back to sub0's unmirrored corners
            flipped = tuple((t[1], t[0]) for t in o.teams)
            unmirrored_2v2.append(MatchOutcome(**{**o.__dict__, "teams": flipped}))
        else:
            unmirrored_2v2.append(o)
    for exp_sched in (sched, None):
        v = evaluate_competitive_promotion(
            candidate_id="Cand",
            incumbent_id="Inc",
            holdout_outcomes=unmirrored_2v2,
            champion_fingerprints=diverse_fps,
            min_parent_blocks=40,
            n_resamples=60,
            expected_schedule=exp_sched,
        )
        assert v["promoted"] is False
        assert v["schedule_integrity_ok"] is False

    # 2. Replace incumbent in mirrored 2v2 games with an unscheduled opponent
    swapped_inc: list[MatchOutcome] = []
    for o in panel:
        if o.mode == "2v2" and ":sub1" in o.block_id:
            repl = tuple(tuple("UnscheduledAI" if a == "Inc" else a for a in t) for t in o.teams)
            swapped_inc.append(MatchOutcome(**{**o.__dict__, "teams": repl}))
        else:
            swapped_inc.append(o)
    for exp_sched in (sched, None):
        v = evaluate_competitive_promotion(
            candidate_id="Cand",
            incumbent_id="Inc",
            holdout_outcomes=swapped_inc,
            champion_fingerprints=diverse_fps,
            min_parent_blocks=40,
            n_resamples=60,
            expected_schedule=exp_sched,
        )
        assert v["promoted"] is False
        assert v["schedule_integrity_ok"] is False

    # 3. Separate candidate and incumbent across the two 2v2 subblocks
    sep_subblocks: list[MatchOutcome] = []
    for o in panel:
        if o.mode == "2v2" and ":sub0" in o.block_id:
            repl = tuple(tuple("StandInInc" if a == "Inc" else a for a in t) for t in o.teams)
            sep_subblocks.append(MatchOutcome(**{**o.__dict__, "teams": repl}))
        elif o.mode == "2v2" and ":sub1" in o.block_id:
            repl = tuple(tuple("StandInCand" if a == "Cand" else a for a in t) for t in o.teams)
            sep_subblocks.append(MatchOutcome(**{**o.__dict__, "teams": repl}))
        else:
            sep_subblocks.append(o)
    v_sep = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=sep_subblocks,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched,
    )
    assert v_sep["promoted"] is False
    assert v_sep["schedule_integrity_ok"] is False

    # 4. Repeat FFA order 0 across all three FFA orders
    ord0_by_pid_rot = {
        (o.effective_parent_block_id, o.match_id.rsplit(":r", 1)[1]): (o.teams, o.ranks)
        for o in panel
        if o.mode == "ffa4" and ":ord0" in o.block_id
    }
    repeated_ffa: list[MatchOutcome] = []
    for o in panel:
        if o.mode == "ffa4" and (":ord1" in o.block_id or ":ord2" in o.block_id):
            rot_s = o.match_id.rsplit(":r", 1)[1]
            t0, r0 = ord0_by_pid_rot[(o.effective_parent_block_id, rot_s)]
            repeated_ffa.append(MatchOutcome(**{**o.__dict__, "teams": t0, "ranks": r0}))
        else:
            repeated_ffa.append(o)
    for exp_sched in (sched, None):
        v = evaluate_competitive_promotion(
            candidate_id="Cand",
            incumbent_id="Inc",
            holdout_outcomes=repeated_ffa,
            champion_fingerprints=diverse_fps,
            min_parent_blocks=40,
            n_resamples=60,
            expected_schedule=exp_sched,
        )
        assert v["promoted"] is False
        assert v["schedule_integrity_ok"] is False

    # 5. Opus P1: Mix 0 and 2000 start_gold inside ONE 2v2 parent block
    target_2v2_pid = next(
        o.effective_parent_block_id for o in panel if o.mode == "2v2" and o.start_gold == 2000
    )
    mixed_gold = [
        MatchOutcome(**{**o.__dict__, "start_gold": 0})
        if (o.effective_parent_block_id == target_2v2_pid and ":sub1" in o.block_id)
        else o
        for o in panel
    ]
    for exp_sched in (sched, None):
        v = evaluate_competitive_promotion(
            candidate_id="Cand",
            incumbent_id="Inc",
            holdout_outcomes=mixed_gold,
            champion_fingerprints=diverse_fps,
            min_parent_blocks=40,
            n_resamples=60,
            expected_schedule=exp_sched,
        )
        assert v["promoted"] is False
        assert v["schedule_integrity_ok"] is False


def test_legacy_stage2_promotion_rejects_simulated_when_live_requested():
    """Legacy evaluate_stage2_promotion(simulated=False) NEVER passes simulated rows as LIVE."""
    diverse_fps = _diverse_promotion_fingerprints()
    sim_stage2 = [
        MatchOutcome(
            f"s2_{i}",
            f"s2b_{i // 2}",
            "1v1",
            "vanilla" if i < 20 else "ascension",
            3000,
            "m",
            "holdout",
            (("Cand",), ("Inc",)),
            (1, 2) if (i % 5 != 0) else (2, 1),
            20000,
            metadata={"simulated": True},
        )
        for i in range(40)
    ]
    cis_s2 = paired_block_bootstrap_ci(sim_stage2, n_resamples=80, seed=1, anchor_agent="Inc")
    v_s2_live_bad = evaluate_stage2_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=sim_stage2,
        mle_cis=cis_s2,
        champion_fingerprints=diverse_fps,
        min_matches=40,
        simulated=False,
    )
    assert v_s2_live_bad["mode"] == "LIVE"
    assert v_s2_live_bad["promoted"] is False
    assert v_s2_live_bad["provenance_ok"] is False
    assert v_s2_live_bad["simulated_outcomes_rejected"] == 40


def test_competitive_promotion_rejects_omitted_scheduled_parents_and_relabeled_selection():
    """Astra P0 #1/#2 & Opus Blocker:
    1. Omitting an entire scheduled FFA parent (all 12 games) or omitting losing parents from
       a 72-block/96-block schedule fails closed (`schedule_integrity_ok=False`, `promoted=False`).
    2. Relabeling selection outcomes as holdout against a combined selection+holdout schedule
       fails closed (`schedule_integrity_ok=False`, `promoted=False`).
    3. A genuine crashed match inside a scheduled parent is cleanly excluded (`crash_excluded=1`,
       `corrupted=0`, `schedule_integrity_ok=True`) and still promotes when spare coverage exists.
    """
    diverse_fps = _diverse_promotion_fingerprints()
    panel_3, sched_3 = _build_strict_24_cell_live_panel(blocks_per_cell=3)

    # 1a. Remove ALL 12 games of one scheduled FFA parent (spare 2 blocks remain in that cell!)
    target_ffa_pid = next(o.effective_parent_block_id for o in panel_3 if o.mode == "ffa4")
    omitted_one = [o for o in panel_3 if o.effective_parent_block_id != target_ffa_pid]
    v_omit1 = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=omitted_one,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched_3,
    )
    assert v_omit1["promoted"] is False
    assert v_omit1["schedule_integrity_ok"] is False
    assert v_omit1["corrupted_blocks"] == 1

    # 1b. Omit 24 losing parents (all b_rep == 2 blocks flipped to losses, then omitted!)
    losing_pids = {
        o.effective_parent_block_id for o in panel_3 if ":2:" in o.effective_parent_block_id
    }
    assert len(losing_pids) == 24
    cherry_picked = [o for o in panel_3 if o.effective_parent_block_id not in losing_pids]
    v_cherry = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=cherry_picked,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched_3,
    )
    assert v_cherry["promoted"] is False
    assert v_cherry["schedule_integrity_ok"] is False
    assert v_cherry["corrupted_blocks"] == 24

    # 2. Combined selection + holdout schedule: relabeling selection outcomes as holdout fails closed!
    sel_panel, sel_sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    sel_sched_fixed = [
        MatchSpec(
            match_id=f"sel:{s.match_id}",
            block_id=f"sel:{s.block_id}",
            parent_block_id=f"sel:{s.effective_parent_block_id}",
            mode=s.mode,
            balance=s.balance,
            start_gold=s.start_gold,
            map_name=s.map_name,
            split="selection",
            seed=s.seed - 500_000,
            seats=s.seats,
        )
        for s in sel_sched
    ]
    hold_panel, hold_sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    combined_sched = [*sel_sched_fixed, *hold_sched]

    # Relabeled selection outcomes masquerading as holdout
    masquerading_holdout = [
        MatchOutcome(
            **{
                **o.__dict__,
                "match_id": f"sel:{o.match_id}",
                "block_id": f"sel:{o.block_id}",
                "parent_block_id": f"sel:{o.effective_parent_block_id}",
                "split": "holdout",
                "metadata": {**o.metadata, "attempt_uid": f"att:sel:{o.match_id}"},
            }
        )
        for o in sel_panel
    ]
    v_masq = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=masquerading_holdout,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=combined_sched,
    )
    assert v_masq["promoted"] is False
    assert v_masq["schedule_integrity_ok"] is False

    # Genuine holdout outcomes against the same combined schedule STILL promote cleanly!
    v_comb_ok = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=hold_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=80,
        seed=42,
        expected_schedule=combined_sched,
    )
    assert v_comb_ok["promoted"] is True, v_comb_ok["rejection_reasons"]
    assert v_comb_ok["schedule_integrity_ok"] is True

    # 3. Genuine crash in ONE scheduled parent of a 3-blocks/cell panel excludes ONLY that parent
    #    with crash_excluded_blocks=1, corrupted_blocks=0, schedule_integrity_ok=True -> promotes!
    crashed_panel = [
        MatchOutcome(**{**o.__dict__, "status": "crash"})
        if o.match_id == panel_3[0].match_id
        else o
        for o in panel_3
    ]
    v_crash = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=crashed_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=80,
        seed=42,
        expected_schedule=sched_3,
    )
    assert v_crash["crash_excluded_blocks"] == 1
    assert v_crash["corrupted_blocks"] == 0
    assert v_crash["schedule_integrity_ok"] is True
    assert v_crash["promoted"] is True, v_crash["rejection_reasons"]


def test_competitive_promotion_requires_expected_schedule_by_default():
    """6h Big-Picture integrity fix: calling evaluate_competitive_promotion without an
    authoritative expected_schedule fails closed (`schedule_integrity_ok=False`, `promoted=False`)."""
    diverse_fps = _diverse_promotion_fingerprints()
    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    v_no_sched = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=None,
    )
    assert v_no_sched["promoted"] is False
    assert v_no_sched["schedule_integrity_ok"] is False
    assert any("expected_schedule_required" in r for r in v_no_sched["rejection_reasons"])

    # With authoritative schedule supplied -> promotes cleanly
    v_with_sched = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=80,
        seed=42,
        expected_schedule=sched,
    )
    assert v_with_sched["promoted"] is True


def test_mm_pl_step_2v2_fast_path_matches_general_logsumexp_at_extreme_theta():
    """Astra & Opus numerical guard: 2v2 fast-path in `_mm_pl_step` matches the exact general
    log-sum-exp formulation to `< 1e-12` at `theta = ±10` (avoiding cancellation ~15.0 vs ~9.258)
    and achieves near-zero 1D MM root residual."""
    from tools.league.ratings import _mm_pl_step

    theta = [10.0, 10.0, -10.0, -10.0]
    wins = [3.0, 3.0, 1.0, 1.0]
    l2_reg = 0.01
    weight = 4.0
    pools_2v2 = [(((0, 1), (2, 3)), weight)]
    out = _mm_pl_step(4, wins, [], pools_2v2, True, theta, l2_reg)

    # Exact reference from log-sum-exp probabilities (no `weight - wp0` cancellation)
    s0 = theta[0] + theta[1]
    s1 = theta[2] + theta[3]
    ms = max(s0, s1)
    e0, e1 = math.exp(s0 - ms), math.exp(s1 - ms)
    inv = weight / (e0 + e1)
    wp0, wp1 = e0 * inv, e1 * inv

    # Verify exact 1D MM root equation g(d) = w_i - c_2 * exp(2*d) - l2 * (theta_i + d) == 0
    for i, c2 in ((0, wp0), (1, wp0), (2, wp1), (3, wp1)):
        d = out[i] - theta[i]
        residual = wins[i] - c2 * math.exp(2.0 * d) - l2_reg * out[i]
        assert abs(residual) < 1e-9, f"Root residual too large at i={i}: {residual}"

    # Astra exact check: at ±10, exact losing-team update is ~9.258276 (cancellation gives ~15.0!)
    assert out[2] == pytest.approx(9.258276, abs=1e-4)
    assert out[3] == pytest.approx(9.258276, abs=1e-4)
    assert out[0] == pytest.approx(out[1], abs=1e-12)
    assert out[0] > out[2]


def test_p0_4_adversarial_outcome_validation_provenance_alive_tick1_timeout_and_seed():
    """Astra P0-4 fail-closed regression suite covering all production outcome mutations:
    1. Provenance never launders unverified / synthetic / simulated envelopes into 'live'.
    2. Malformed `alive` values (strings, None, 2, missing) fail closed as 'invalid'.
    3. Completed skirmishes (`status == 'completed'`) require EXACTLY one winning team.
    4. `match_outcome_from_live_artifacts` enforces the strict `1 <= tick <= 20` Tick-1 window.
    5. Genuine `tick_cap` / timeout (`game_over == 0` + `timed_out=True` / `tick_cap_reached=True`)
       yields `status == 'tick_cap'` while unexpected `game_over == 0` still yields `'crash'`.
    6. `ratings._outcome_matches_spec` rejects mismatched or malformed scheduled `seed` metadata.
    """
    from tools.league.ratings import _outcome_matches_spec
    from tools.league.worker_runner import (
        Tick1AssertionResult,
        _has_live_eye_envelope,
        match_outcome_from_live_artifacts,
    )

    s_1v1 = generate_1v1_paired_swaps(
        [("Cand", "Inc")],
        maps=("Green Haven.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )[0]
    s_2v2 = generate_2v2_mirrored_blocks(
        [(("Cand", "AllyA"), ("Inc", "AllyB"))],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )[0]
    s_ffa = generate_ffa4_three_order_latin_squares(
        [("Cand", "Inc", "Wolf-Vanilla", "Saladin-Vanilla")],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )[0]

    def _live_t1(spec, *, tick: int = 1, provenance: object = "live", **extra):
        extra.setdefault("observed_corners", {int(s.slot): int(s.corner) for s in spec.seats})
        return Tick1AssertionResult(
            ok=True,
            tick=tick,
            errors=(),
            observed_gold={int(s.slot): int(spec.start_gold) for s in spec.seats},
            provenance=provenance,
            map_name=spec.map_name,
            seed=spec.seed,
            ausgleich=3,
            freeze_learning=True,
            **extra,
        )

    def _eye(
        spec,
        *,
        alive_by_slot: dict[int, object] | None = None,
        game_over: object = 1,
        provenance: object = "live",
        include_envelope: bool = False,
        extra: dict[str, object] | None = None,
    ) -> dict[str, object]:
        players = []
        for idx, s in enumerate(spec.seats):
            row: dict[str, object] = {
                "slot": s.slot,
                "team": s.team,
                "lord_hp": 150000 if idx == 0 else 0,
            }
            if alive_by_slot is not None:
                if s.slot in alive_by_slot:
                    row["alive"] = alive_by_slot[s.slot]
            else:
                row["alive"] = 1 if (s.team == spec.seats[0].team) else 0
            players.append(row)
        payload: dict[str, object] = {
            "tick": 9000,
            "map": spec.map_name,
            "seed": spec.seed,
            "game_over": game_over,
            "players": players,
        }
        if provenance is not None:
            payload["provenance"] = provenance
        if include_envelope:
            payload["cost"] = {"n": 12, "last": 0.001, "max": 0.002, "sum": 0.01}
            payload["view"] = 14
            payload["seats_kept"] = 0
        if extra:
            payload.update(extra)
        return payload

    # --- 1. Provenance fail-closed (never assign 'live' to unverified/synthetic envelopes) ---
    base_envelope = {
        "tick": 1,
        "seed": s_1v1.seed,
        "ausgleich": 3,
        "freeze_learning": True,
        "cost": {"n": 5},
        "view": 14,
        "seats_kept": 0,
        "players": {
            1: {"gold": 3000, "corner": 0, "goods": {"wood": 100}},
            2: {"gold": 3000, "corner": 1, "goods": {"wood": 100}},
        },
    }
    assert _has_live_eye_envelope(base_envelope) is True
    for bad_env_flags in (
        {"simulated": True},
        {"synthetic": True},
        {"provenance": "unverified"},
        {"provenance": "unknown"},
        {"unverified": True},
        {"verified": False},
    ):
        spoofed = {**base_envelope, **bad_env_flags}
        assert _has_live_eye_envelope(spoofed) is False, f"Envelope accepted {bad_env_flags}"
        t1_chk = verify_tick1_resources(spoofed, expected_gold=3000)
        assert t1_chk.provenance != "live", f"verify_tick1_resources laundered {bad_env_flags}"

    # Unverified Tick-1 (provenance=None) paired with live/envelope terminal_eye MUST stay non-live!
    out_unverified_t1 = match_outcome_from_live_artifacts(
        s_1v1,
        _live_t1(s_1v1, provenance=None),
        _eye(s_1v1, provenance="live", include_envelope=True),
    )
    assert out_unverified_t1.provenance != "live"
    assert out_unverified_t1.is_live_provenance is False

    # Live Tick-1 paired with unverified terminal_eye (no provenance AND no eye envelope) -> non-live!
    out_unverified_term = match_outcome_from_live_artifacts(
        s_1v1,
        _live_t1(s_1v1, provenance="live"),
        _eye(s_1v1, provenance=None, include_envelope=False),
    )
    assert out_unverified_term.provenance != "live"
    assert out_unverified_term.is_live_provenance is False

    # Terminal eye explicitly marked unverified=True or verified=False -> non-live even with 'live'!
    for bad_term_flags in ({"unverified": True}, {"verified": False}):
        out_unv = match_outcome_from_live_artifacts(
            s_1v1,
            _live_t1(s_1v1, provenance="live"),
            _eye(s_1v1, provenance="live", include_envelope=True, extra=bad_term_flags),
        )
        assert out_unv.is_live_provenance is False

    # Genuine eye.lua envelope on BOTH Tick-1 and terminal passes cleanly as 'live'
    real_t1 = verify_tick1_resources(base_envelope, expected_gold=3000, active_slots=[1, 2])
    assert real_t1.ok and real_t1.provenance == "live"
    real_out = match_outcome_from_live_artifacts(
        s_1v1, real_t1, _eye(s_1v1, provenance=None, include_envelope=True)
    )
    assert real_out.status == "completed" and real_out.is_live_provenance is True

    # --- 2. Strict `alive` validation (0/1/bool only; malformed -> 'invalid') ---
    for bad_alive in ("1", "true", "yes", None, 2, -1, 1.0):
        out_bad_alive = match_outcome_from_live_artifacts(
            s_1v1,
            _live_t1(s_1v1),
            _eye(s_1v1, alive_by_slot={1: bad_alive, 2: 0}),
        )
        assert out_bad_alive.status == "invalid", f"Accepted malformed alive={bad_alive!r}"

    # Missing 'alive' key entirely -> 'invalid' (even when lord_hp is present)
    out_missing_alive = match_outcome_from_live_artifacts(
        s_1v1,
        _live_t1(s_1v1),
        _eye(s_1v1, alive_by_slot={2: 0}),
    )
    assert out_missing_alive.status == "invalid"

    # Strict bools True/False accepted cleanly
    out_bool_alive = match_outcome_from_live_artifacts(
        s_1v1,
        _live_t1(s_1v1),
        _eye(s_1v1, alive_by_slot={1: True, 2: False}),
    )
    assert out_bool_alive.status == "completed" and out_bool_alive.ranks == (1, 2)

    # --- 3. Exactly ONE winning team required for ordinary completed skirmishes ---
    # 0 winning teams (both dead) -> invalid
    assert (
        match_outcome_from_live_artifacts(
            s_1v1, _live_t1(s_1v1), _eye(s_1v1, alive_by_slot={1: 0, 2: 0})
        ).status
        == "invalid"
    )
    # 2 winning teams in 1v1 (both alive with game_over=1) -> invalid
    assert (
        match_outcome_from_live_artifacts(
            s_1v1, _live_t1(s_1v1), _eye(s_1v1, alive_by_slot={1: 1, 2: 1})
        ).status
        == "invalid"
    )
    # 2 winning teams in 2v2 -> invalid; 1 winning team -> completed
    assert (
        match_outcome_from_live_artifacts(
            s_2v2, _live_t1(s_2v2), _eye(s_2v2, alive_by_slot={1: 1, 2: 0, 3: 1, 4: 0})
        ).status
        == "invalid"
    )
    assert (
        match_outcome_from_live_artifacts(
            s_2v2, _live_t1(s_2v2), _eye(s_2v2, alive_by_slot={1: 1, 2: 1, 3: 0, 4: 0})
        ).status
        == "completed"
    )
    # 2 surviving seats in 4p FFA -> invalid
    assert (
        match_outcome_from_live_artifacts(
            s_ffa, _live_t1(s_ffa), _eye(s_ffa, alive_by_slot={1: 1, 2: 1, 3: 0, 4: 0})
        ).status
        == "invalid"
    )

    # --- 4. Strict 1 <= tick <= 20 Tick-1 window inside match_outcome_from_live_artifacts ---
    assert (
        match_outcome_from_live_artifacts(s_1v1, _live_t1(s_1v1, tick=25), _eye(s_1v1)).status
        == "invalid"
    )
    assert (
        match_outcome_from_live_artifacts(s_1v1, _live_t1(s_1v1, tick=21), _eye(s_1v1)).status
        == "invalid"
    )
    assert (
        match_outcome_from_live_artifacts(s_1v1, _live_t1(s_1v1, tick=20), _eye(s_1v1)).status
        == "completed"
    )

    # --- 5. Distinguish deterministic tick_cap from wall-clock timeout & crash (Opus P0-4) ---
    both_alive_running = _eye(s_1v1, alive_by_slot={1: 1, 2: 1}, game_over=0)
    # Default (neither flag set) -> crash (backward-compatible fail-closed default)
    out_crash = match_outcome_from_live_artifacts(s_1v1, _live_t1(s_1v1), both_alive_running)
    assert out_crash.status == "crash"
    # Wall-clock timed_out=True WITHOUT tick_cap_reached=True MUST NOT become a draw!
    out_wall_to = match_outcome_from_live_artifacts(
        s_1v1, _live_t1(s_1v1), both_alive_running, timed_out=True
    )
    assert out_wall_to.status == "crash"
    assert out_wall_to.metadata["failure_reason"] == "wall_timeout"
    assert out_wall_to.metadata["timed_out"] is True
    assert out_wall_to.metadata["tick_cap_reached"] is False
    assert out_wall_to.is_scoreable is False
    # Deterministic tick_cap_reached=True -> tick_cap draw
    out_cap = match_outcome_from_live_artifacts(
        s_1v1, _live_t1(s_1v1), both_alive_running, tick_cap_reached=True
    )
    assert out_cap.status == "tick_cap"
    assert out_cap.ranks == (1, 1) and out_cap.effective_ranks == (1, 1) and out_cap.is_scoreable
    # Tick cap with all dead (0 alive teams) or malformed alive STILL fails closed to 'invalid'!
    assert (
        match_outcome_from_live_artifacts(
            s_1v1,
            _live_t1(s_1v1),
            _eye(s_1v1, alive_by_slot={1: 0, 2: 0}, game_over=0),
            tick_cap_reached=True,
        ).status
        == "invalid"
    )

    # --- 6. ratings._outcome_matches_spec verifies mandatory scheduled seed ---
    good_outcome = match_outcome_from_live_artifacts(s_1v1, _live_t1(s_1v1), _eye(s_1v1))
    assert good_outcome.metadata["seed"] == s_1v1.seed
    assert _outcome_matches_spec(good_outcome, s_1v1) is True

    wrong_seed_outcome = MatchOutcome(
        **{
            **good_outcome.__dict__,
            "metadata": {**dict(good_outcome.metadata), "seed": s_1v1.seed + 1},
        }
    )
    assert _outcome_matches_spec(wrong_seed_outcome, s_1v1) is False

    bool_seed_outcome = MatchOutcome(
        **{**good_outcome.__dict__, "metadata": {**dict(good_outcome.metadata), "seed": True}}
    )
    assert _outcome_matches_spec(bool_seed_outcome, s_1v1) is False

    # End-to-end promotion gate rejects a single tampered seed in an otherwise valid 24-cell panel
    diverse_fps = _diverse_promotion_fingerprints()
    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    tampered_panel = [
        MatchOutcome(
            **{
                **o.__dict__,
                "metadata": {**dict(o.metadata), "seed": sched[0].seed + 777},
            }
        )
        if i == 0
        else o
        for i, o in enumerate(panel)
    ]
    v_bad_seed = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=tampered_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched,
    )
    # Live eye.lua emits `alive=0` while `game_over=0` (OpenSHC checkSkirmishGameDefeat.cpp:53),
    # with `lord_killed_by=0` indicating each surviving lord -> tick_cap_reached=True MUST resolve to 'tick_cap'!
    live_running_zero_alive = _eye(s_1v1, alive_by_slot={1: 0, 2: 0}, game_over=0)
    for prow in live_running_zero_alive["players"]:
        prow["lord_killed_by"] = 0
    out_live_cap = match_outcome_from_live_artifacts(
        s_1v1, _live_t1(s_1v1), live_running_zero_alive, tick_cap_reached=True
    )
    assert out_live_cap.status == "tick_cap" and out_live_cap.ranks == (1, 1)
    # Same live eye.lua snapshot under wall-clock timed_out=True ONLY -> 'crash' (wall_timeout), NOT draw!
    out_live_wall = match_outcome_from_live_artifacts(
        s_1v1, _live_t1(s_1v1), live_running_zero_alive, timed_out=True
    )
    assert out_live_wall.status == "crash"
    assert out_live_wall.metadata["failure_reason"] == "wall_timeout"
    assert out_live_wall.is_scoreable is False

    # All lords killed (`lord_killed_by != 0`) at tick cap STILL fails closed to 'invalid'!
    all_lords_dead = _eye(s_1v1, alive_by_slot={1: 0, 2: 0}, game_over=0)
    for prow in all_lords_dead["players"]:
        prow["lord_killed_by"] = 99
    assert (
        match_outcome_from_live_artifacts(
            s_1v1, _live_t1(s_1v1), all_lords_dead, tick_cap_reached=True
        ).status
        == "invalid"
    )

    assert v_bad_seed["promoted"] is False
    assert v_bad_seed["schedule_integrity_ok"] is False


def test_astra_and_opus_p0_4_adversarial_mutations_all_fail_closed():
    """Comprehensive adversarial regression suite reproducing EVERY Astra P0-4 & Opus P0-4 bypass:
    1. Strict `verified` boolean check (`verified=0`, `False`, `""`, `"false"`, `None`, `1`) on Tick-1 & terminal.
    2. Mandatory valid Tick-1 `seed` in BOTH `verify_tick1_resources` and `match_outcome_from_live_artifacts`.
    3. Symmetric effective starting goods (`wood`, `stone`, `bread` incl. `pending_start_*`; e.g. 500 asymmetric
       `pending_start_bread` rejected; bool/negative/None `pending_start_*` rejected).
    4. Complete 2v2 winning-team flags (`alive=[1, 0, 0, 0]` rejected) and zero unexpected active unscheduled
       winning slots (`slot=6 alive=1` or `winning_team=1` rejected) at `game_over == 1`.
    5. Artifact identity binding (`match_id`/`match_uid`/`attempt_uid`, `observed_ai_types`, `observed_corners`,
       `observed_teams`, `roster_signature`, `corner_signature`, `terminal_tick`, `artifact_digest`).
    6. Mandatory non-null strict-int `seed` in `ratings._outcome_matches_spec` & promotion gate.
    7. Identical replayed Tick-1 + terminal artifact across reversed 1v1 legs rejected via `artifact_digest`
       in `filter_complete_parent_blocks_detailed` & `evaluate_competitive_promotion`.
    8. Wall-clock `timed_out=True` (without `tick_cap_reached`) fails as `crash`/`wall_timeout` while
       `tick_cap_reached=True` yields a `tick_cap` draw (for both `alive=1` and `alive=0, lord_killed_by=0`).
    """
    from types import SimpleNamespace

    from tools.league.ratings import _outcome_matches_spec, filter_complete_parent_blocks_detailed
    from tools.league.worker_runner import (
        Tick1AssertionResult,
        _has_live_eye_envelope,
        derive_logik_saat,
        match_outcome_from_live_artifacts,
    )

    pair_1v1 = generate_1v1_paired_swaps(
        [("assassin_raider", "Wolf-Vanilla")],
        maps=("Green Haven.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )
    leg0, leg1 = pair_1v1[0], pair_1v1[1]
    s_2v2 = generate_2v2_mirrored_blocks(
        [(("assassin_raider", "eco_boomer"), ("Wolf-Vanilla", "Saladin-Vanilla"))],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )[0]

    def _eye_24_goods(
        *, wood: int = 80, stone: int = 40, bread: int = 20, gold: int = 3000
    ) -> list[int]:
        g = [0] * 24
        g[1] = wood
        g[3] = stone
        g[9] = bread
        g[14] = gold
        return g

    def _t1_snap(spec, *, extra: dict[str, object] | None = None, player_overrides=None):
        players = []
        for s in spec.seats:
            row: dict[str, object] = {
                "slot": s.slot,
                "team": s.team,
                "corner": s.corner,
                "goods": _eye_24_goods(gold=spec.start_gold),
                "pending_start_wood": 0,
                "pending_start_stone": 0,
                "pending_start_bread": 0,
                "pending_start_gold": 0,
            }
            if player_overrides and s.slot in player_overrides:
                row.update(player_overrides[s.slot])
            players.append(row)
        snap: dict[str, object] = {
            "tick": 1,
            "map": spec.map_name,
            "seed": derive_logik_saat(spec.seed)["partie"],
            "ausgleich": 3,
            "freeze_learning": True,
            "cost": {"n": 4, "last": 1, "max": 2, "sum": 4},
            "view": 14,
            "seats_kept": 0,
            "players": players,
        }
        if extra:
            snap.update(extra)
        return snap

    def _term_eye(
        spec,
        *,
        alive_by_slot: dict[int, object] | None = None,
        game_over: object = 1,
        extra_players: list[dict[str, object]] | None = None,
        extra: dict[str, object] | None = None,
    ) -> dict[str, object]:
        players: list[dict[str, object]] = []
        for s in spec.seats:
            is_win = s.team == spec.seats[0].team
            a_val = (
                alive_by_slot[s.slot]
                if (alive_by_slot and s.slot in alive_by_slot)
                else (1 if is_win else 0)
            )
            row: dict[str, object] = {
                "slot": s.slot,
                "team": s.team,
                "alive": a_val,
                "lord_hp": 150000 if a_val == 1 else 0,
            }
            players.append(row)
        if extra_players:
            players.extend(extra_players)
        payload: dict[str, object] = {
            "tick": 9500,
            "map": spec.map_name,
            "seed": derive_logik_saat(spec.seed)["partie"],
            "game_over": game_over,
            "cost": {"n": 950, "last": 1, "max": 3, "sum": 950},
            "view": 14,
            "seats_kept": 0,
            "players": players,
        }
        if extra:
            payload.update(extra)
        return payload

    # --- 1. Strict `verified` boolean check (reject 0, False, "", "false", "0", None, 1) ---
    valid_t1_res = verify_tick1_resources(
        _t1_snap(leg0),
        expected_gold=leg0.start_gold,
        active_slots=[s.slot for s in leg0.seats],
        expected_seed=leg0.seed,
    )
    assert (
        valid_t1_res.ok is True
        and valid_t1_res.provenance == "live"
        and valid_t1_res.verified is True
    )

    for bad_verified in (0, False, 0.0, "", "false", "0", None, 1):
        snap_bad_v = _t1_snap(leg0, extra={"verified": bad_verified})
        assert _has_live_eye_envelope(snap_bad_v) is False, bad_verified
        t1_bad_v = verify_tick1_resources(
            snap_bad_v, expected_gold=leg0.start_gold, active_slots=[1, 2], expected_seed=leg0.seed
        )
        assert t1_bad_v.ok is False and t1_bad_v.verified is False and t1_bad_v.provenance != "live"

        # Direct Tick1AssertionResult with verified=0 / non-True -> fails closed!
        t1_obj_bad = Tick1AssertionResult(
            ok=True,
            tick=1,
            errors=(),
            observed_gold={1: 3000, 2: 3000},
            provenance="live",
            map_name=leg0.map_name,
            seed=leg0.seed,
            ausgleich=3,
            freeze_learning=True,
            verified=bad_verified,  # type: ignore[arg-type]
        )
        out_t1_bad_v = match_outcome_from_live_artifacts(leg0, t1_obj_bad, _term_eye(leg0))
        assert out_t1_bad_v.status == "invalid", bad_verified
        assert out_t1_bad_v.is_live_provenance is False, bad_verified

        # Duck-typed Tick-1 object (SimpleNamespace) with verified=0 / non-True -> fails closed!
        t1_ns_bad = SimpleNamespace(
            ok=True,
            tick=1,
            observed_gold={1: 3000, 2: 3000},
            provenance="live",
            map_name=leg0.map_name,
            seed=leg0.seed,
            ausgleich=3,
            freeze_learning=True,
            verified=bad_verified,
        )
        out_ns_bad_v = match_outcome_from_live_artifacts(
            leg0,
            t1_ns_bad,
            _term_eye(leg0),  # type: ignore[arg-type]
        )
        assert out_ns_bad_v.status == "invalid", bad_verified
        assert out_ns_bad_v.is_live_provenance is False, bad_verified

        # Terminal eye with verified=0 / non-True -> fails closed even with live envelope!
        term_bad_v = _term_eye(leg0, extra={"provenance": "live", "verified": bad_verified})
        assert _has_live_eye_envelope(term_bad_v) is False, bad_verified
        out_term_bad_v = match_outcome_from_live_artifacts(leg0, valid_t1_res, term_bad_v)
        assert out_term_bad_v.status == "invalid", bad_verified
        assert out_term_bad_v.is_live_provenance is False, bad_verified

    # Explicit strict verified=True passes cleanly!
    out_strict_true_v = match_outcome_from_live_artifacts(
        leg0,
        verify_tick1_resources(
            _t1_snap(leg0, extra={"verified": True}),
            expected_gold=3000,
            active_slots=[1, 2],
            expected_seed=leg0.seed,
        ),
        _term_eye(leg0, extra={"verified": True}),
    )
    assert out_strict_true_v.status == "completed" and out_strict_true_v.is_live_provenance is True

    # --- 2. Mandatory valid Tick-1 `seed` (reject missing, None, bool, str, float, mismatch) ---
    snap_no_seed = _t1_snap(leg0)
    del snap_no_seed["seed"]
    res_no_seed = verify_tick1_resources(snap_no_seed, expected_gold=3000, active_slots=[1, 2])
    assert res_no_seed.ok is False and any("seed" in e for e in res_no_seed.errors)

    for bad_seed in (None, True, False, "12345", 123.5, leg0.seed + 1):
        snap_bad_seed = _t1_snap(leg0, extra={"seed": bad_seed})
        res_bad_seed = verify_tick1_resources(
            snap_bad_seed, expected_gold=3000, active_slots=[1, 2], expected_seed=leg0.seed
        )
        assert res_bad_seed.ok is False, f"verify_tick1_resources accepted seed={bad_seed!r}"
        # Even if caller crafts ok=True Tick1AssertionResult with missing/bad seed -> rejected!
        t1_bad_seed = Tick1AssertionResult(
            ok=True,
            tick=1,
            errors=(),
            observed_gold={1: 3000, 2: 3000},
            provenance="live",
            map_name=leg0.map_name,
            seed=bad_seed,  # type: ignore[arg-type]
            ausgleich=3,
            freeze_learning=True,
        )
        out_bad_t1_seed = match_outcome_from_live_artifacts(leg0, t1_bad_seed, _term_eye(leg0))
        assert out_bad_t1_seed.status == "invalid", f"Accepted Tick-1 seed={bad_seed!r}"

    # --- 3. Symmetric starting goods incl. `pending_start_*` (reject 500 asymmetric pending bread!) ---
    asym_bread_list = verify_tick1_resources(
        _t1_snap(
            leg0, player_overrides={1: {"pending_start_bread": 500}, 2: {"pending_start_bread": 0}}
        ),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert asym_bread_list.ok is False
    assert any("bread" in e.lower() for e in asym_bread_list.errors)

    asym_wood_list = verify_tick1_resources(
        _t1_snap(
            leg0, player_overrides={1: {"pending_start_wood": 120}, 2: {"pending_start_wood": 0}}
        ),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert asym_wood_list.ok is False and any("wood" in e.lower() for e in asym_wood_list.errors)

    asym_stone_list = verify_tick1_resources(
        _t1_snap(
            leg0, player_overrides={1: {"pending_start_stone": 90}, 2: {"pending_start_stone": 0}}
        ),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert asym_stone_list.ok is False and any("stone" in e.lower() for e in asym_stone_list.errors)

    # Also catches asymmetric pending_start_bread on dict-shaped goods!
    asym_bread_dict = verify_tick1_resources(
        {
            "tick": 1,
            "seed": leg0.seed,
            "ausgleich": 3,
            "freeze_learning": True,
            "players": {
                1: {"gold": 3000, "goods": {"wood": 80, "stone": 40}, "pending_start_bread": 500},
                2: {"gold": 3000, "goods": {"wood": 80, "stone": 40}, "pending_start_bread": 0},
            },
        },
        expected_gold=3000,
        active_slots=[1, 2],
    )
    assert asym_bread_dict.ok is False and any("bread" in e.lower() for e in asym_bread_dict.errors)

    # Symmetric dripped totals pass (seat 1: wood 60 + pending 20 == 80; seat 2: wood 80 + pending 0 == 80)
    sym_drip = verify_tick1_resources(
        _t1_snap(
            leg0,
            player_overrides={
                1: {
                    "goods": _eye_24_goods(wood=60, stone=30, bread=10, gold=2900),
                    "pending_start_wood": 20,
                    "pending_start_stone": 10,
                    "pending_start_bread": 10,
                    "pending_start_gold": 100,
                },
                2: {
                    "goods": _eye_24_goods(wood=80, stone=40, bread=20, gold=3000),
                    "pending_start_wood": 0,
                    "pending_start_stone": 0,
                    "pending_start_bread": 0,
                    "pending_start_gold": 0,
                },
            },
        ),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert sym_drip.ok is True, sym_drip.errors

    # Non-int, bool, negative, or None `pending_start_*` values fail closed!
    for field_name in (
        "pending_start_wood",
        "pending_start_stone",
        "pending_start_bread",
        "pending_start_gold",
    ):
        for bad_pending in (True, False, -1, -50, 1.5, "10", None):
            bad_p_res = verify_tick1_resources(
                _t1_snap(leg0, player_overrides={1: {field_name: bad_pending}}),
                expected_gold=3000,
                active_slots=[1, 2],
                expected_seed=leg0.seed,
            )
            assert bad_p_res.ok is False, f"Accepted {field_name}={bad_pending!r}"

    # --- 4. Complete 2v2 winning-team flags & no unexpected active unscheduled winning slots ---
    t1_2v2 = verify_tick1_resources(
        _t1_snap(s_2v2), expected_gold=3000, active_slots=[1, 2, 3, 4], expected_seed=s_2v2.seed
    )
    assert t1_2v2.ok is True
    # Partial winning-team flags in 2v2 (`alive=[1, 0, 0, 0]` and `[0, 1, 0, 0]`) -> 'invalid'!
    for partial_flags in ({1: 1, 2: 0, 3: 0, 4: 0}, {1: 0, 2: 1, 3: 0, 4: 0}):
        out_partial = match_outcome_from_live_artifacts(
            s_2v2, t1_2v2, _term_eye(s_2v2, alive_by_slot=partial_flags)
        )
        assert out_partial.status == "invalid", partial_flags
        assert "partial_winning_team_flags" in out_partial.metadata["failure_reason"]

    # Inconsistent winning_team vs alive on scheduled seat -> 'invalid'!
    inconsistent_wt_eye = _term_eye(s_2v2, alive_by_slot={1: 1, 2: 1, 3: 0, 4: 0})
    inconsistent_wt_eye["players"][1]["winning_team"] = 0
    assert match_outcome_from_live_artifacts(s_2v2, t1_2v2, inconsistent_wt_eye).status == "invalid"

    # Unexpected extra active winning slot (`slot=6 alive=1` or `winning_team=1`) -> 'invalid'!
    for bad_extra in (
        {"slot": 6, "team": 0, "alive": 1, "winning_team": 0},
        {"slot": 6, "team": 0, "alive": True, "winning_team": 0},
        {"slot": 6, "team": 0, "alive": 0, "winning_team": 1},
        {"slot": 6, "team": 0, "alive": 2, "winning_team": 0},
    ):
        out_extra = match_outcome_from_live_artifacts(
            leg0, valid_t1_res, _term_eye(leg0, extra_players=[bad_extra])
        )
        assert out_extra.status == "invalid", bad_extra

    # Realistic eye.lua 8-slot payload (unscheduled slots 3..8 with alive=0, winning_team=0) PASSES!
    idle_unscheduled = [
        {"slot": s_idx, "team": 0, "alive": 0, "winning_team": 0, "lord_hp": 0}
        for s_idx in range(3, 9)
    ]
    out_8slot = match_outcome_from_live_artifacts(
        leg0, valid_t1_res, _term_eye(leg0, extra_players=idle_unscheduled)
    )
    assert out_8slot.status == "completed" and out_8slot.is_live_provenance is True

    # --- 5. Artifact identity binding (`match_id`, `match_uid`, `attempt_uid`, `observed_*`) ---
    bound_t1 = verify_tick1_resources(
        _t1_snap(
            leg0,
            extra={"match_id": leg0.match_id, "match_uid": leg0.match_id, "attempt_uid": "att-001"},
            player_overrides={1: {"current_ai": 0}, 2: {"current_ai": 4}},
        ),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
        expected_match_id=leg0.match_id,
    )
    assert bound_t1.ok is True
    assert bound_t1.observed_teams == {1: 1, 2: 2}
    assert bound_t1.observed_ai_types == {1: 0, 2: 4}
    assert bound_t1.observed_corners == {1: 0, 2: 1}
    bound_term = _term_eye(
        leg0,
        extra={"match_id": leg0.match_id, "match_uid": leg0.match_id, "attempt_uid": "att-001"},
    )
    out_bound = match_outcome_from_live_artifacts(leg0, bound_t1, bound_term)
    assert out_bound.status == "completed"
    assert out_bound.metadata["match_uid"] == leg0.match_id
    assert out_bound.metadata["attempt_uid"] == "att-001"
    assert out_bound.metadata["roster_signature"] == ("assassin_raider", "Wolf-Vanilla")
    assert out_bound.metadata["corner_signature"] == ((1, 0), (2, 1))
    assert out_bound.metadata["observed_teams"] == {1: 1, 2: 2}
    assert out_bound.metadata["terminal_tick"] == 9500
    assert (
        isinstance(out_bound.metadata["artifact_digest"], str)
        and len(out_bound.metadata["artifact_digest"]) == 64
    )

    # Mismatched match_id / match_uid on Tick-1 or terminal -> 'invalid'!
    assert match_outcome_from_live_artifacts(leg1, bound_t1, _term_eye(leg1)).status == "invalid"
    assert (
        match_outcome_from_live_artifacts(
            leg0, valid_t1_res, _term_eye(leg0, extra={"match_id": leg1.match_id})
        ).status
        == "invalid"
    )
    assert (
        match_outcome_from_live_artifacts(
            leg0, valid_t1_res, _term_eye(leg0, extra={"match_uid": leg1.match_id})
        ).status
        == "invalid"
    )
    # Conflicting attempt_uid between Tick-1 and terminal -> 'invalid'!
    assert (
        match_outcome_from_live_artifacts(
            leg0, bound_t1, _term_eye(leg0, extra={"attempt_uid": "att-999"})
        ).status
        == "invalid"
    )

    # Replaying Leg 0's observed_ai_types ({1: 0, 2: 4} = assassin_raider vs Wolf) onto reversed Leg 1
    # (slot 1 = Wolf-Vanilla, slot 2 = assassin_raider) -> 'invalid'!
    t1_leg0_ais = verify_tick1_resources(
        _t1_snap(leg0, player_overrides={1: {"current_ai": 0}, 2: {"current_ai": 4}}),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert t1_leg0_ais.ok is True
    assert (
        match_outcome_from_live_artifacts(leg0, t1_leg0_ais, _term_eye(leg0)).status == "completed"
    )
    out_swapped_ai = match_outcome_from_live_artifacts(leg1, t1_leg0_ais, _term_eye(leg1))
    assert out_swapped_ai.status == "invalid"
    assert "tick1_ai_type_mismatch" in out_swapped_ai.metadata["failure_reason"]

    # Mismatched observed_corners or observed_teams on Tick-1 -> 'invalid'!
    t1_wrong_corner = verify_tick1_resources(
        _t1_snap(leg0, player_overrides={1: {"corner": 1}, 2: {"corner": 0}}),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert (
        match_outcome_from_live_artifacts(leg0, t1_wrong_corner, _term_eye(leg0)).status
        == "invalid"
    )
    t1_wrong_team = verify_tick1_resources(
        _t1_snap(leg0, player_overrides={1: {"team": 2}, 2: {"team": 1}}),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    assert (
        match_outcome_from_live_artifacts(leg0, t1_wrong_team, _term_eye(leg0)).status == "invalid"
    )

    # --- 6. Absent / None `seed` in outcome.metadata rejected by _outcome_matches_spec & promotion gate ---
    meta_no_seed = {k: v for k, v in out_bound.metadata.items() if k != "seed"}
    out_no_seed = MatchOutcome(**{**out_bound.__dict__, "metadata": meta_no_seed})
    out_none_seed = MatchOutcome(
        **{**out_bound.__dict__, "metadata": {**dict(out_bound.metadata), "seed": None}}
    )
    assert _outcome_matches_spec(out_no_seed, leg0) is False
    assert _outcome_matches_spec(out_none_seed, leg0) is False

    diverse_fps = _diverse_promotion_fingerprints()
    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    for bad_seed_meta_fn in (
        lambda m: {k: v for k, v in m.items() if k != "seed"},
        lambda m: {**m, "seed": None},
    ):
        panel_missing_seed = [
            MatchOutcome(**{**o.__dict__, "metadata": bad_seed_meta_fn(dict(o.metadata))})
            if i == 0
            else o
            for i, o in enumerate(panel)
        ]
        verdict_no_seed = evaluate_competitive_promotion(
            candidate_id="Cand",
            incumbent_id="Inc",
            holdout_outcomes=panel_missing_seed,
            champion_fingerprints=diverse_fps,
            min_parent_blocks=40,
            n_resamples=60,
            expected_schedule=sched,
        )
        assert verdict_no_seed["promoted"] is False
        assert verdict_no_seed["schedule_integrity_ok"] is False

    # --- 7. Identical replayed Tick-1 + terminal artifact across reversed 1v1 legs rejected! ---
    generic_pair = generate_1v1_paired_swaps(
        [("Cand", "Inc")],
        maps=("Green Haven.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )
    g_leg0, g_leg1 = generic_pair[0], generic_pair[1]
    shared_t1 = verify_tick1_resources(
        _t1_snap(g_leg0), expected_gold=3000, active_slots=[1, 2], expected_seed=g_leg0.seed
    )
    shared_term = _term_eye(g_leg0, alive_by_slot={1: 1, 2: 0})
    # Replay verbatim (and even after rewriting outer match_id to match each leg!)
    replayed_0 = match_outcome_from_live_artifacts(
        g_leg0, shared_t1, {**shared_term, "match_id": g_leg0.match_id}
    )
    replayed_1 = match_outcome_from_live_artifacts(
        g_leg1, shared_t1, {**shared_term, "match_id": g_leg1.match_id}
    )
    assert replayed_0.status == "completed" and replayed_1.status == "completed"
    assert replayed_0.metadata["artifact_digest"] == replayed_1.metadata["artifact_digest"]

    complete_rep, crash_rep, corrupted_rep = filter_complete_parent_blocks_detailed(
        [replayed_0, replayed_1], expected_schedule=generic_pair
    )
    assert complete_rep == {}
    assert crash_rep == 0
    assert corrupted_rep == 1

    # End-to-end promotion gate rejects a 24-cell panel where ONE 1v1 pair shares an artifact_digest!
    first_1v1_pid = next(o.effective_parent_block_id for o in panel if o.mode == "1v1")
    replayed_digest_panel = [
        MatchOutcome(
            **{
                **o.__dict__,
                "metadata": {**dict(o.metadata), "artifact_digest": "deadbeef" * 8},
            }
        )
        if o.effective_parent_block_id == first_1v1_pid
        else o
        for o in panel
    ]
    v_replayed = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=replayed_digest_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched,
    )
    assert v_replayed["promoted"] is False
    assert v_replayed["schedule_integrity_ok"] is False
    assert v_replayed["corrupted_blocks"] >= 1

    # Distinct artifacts across the two reversed legs pass cleanly!
    distinct_term_1 = _term_eye(g_leg1, alive_by_slot={1: 0, 2: 1}, extra={"tick": 9800})
    clean_0 = match_outcome_from_live_artifacts(g_leg0, shared_t1, shared_term)
    clean_1 = match_outcome_from_live_artifacts(g_leg1, shared_t1, distinct_term_1)
    assert clean_0.metadata["artifact_digest"] != clean_1.metadata["artifact_digest"]
    complete_ok, crash_ok, corrupted_ok = filter_complete_parent_blocks_detailed(
        [clean_0, clean_1], expected_schedule=generic_pair
    )
    assert len(complete_ok) == 1 and crash_ok == 0 and corrupted_ok == 0


def test_wave4_astra_p0_4_observation_digest_direct_outcome_verification_and_tick_cap_bounds():
    """Wave 4 Astra P0-4 regression suite:
    1. Identical Tick-1 + terminal observations with `elimination_ticks=None` on leg A vs `{}`
       on leg B (or relabeled `attempt_uid`) share `observation_digest` and are REJECTED as
       a replay (`corrupted >= 1`, `schedule_integrity_ok=False`, `promoted=False`).
    2. Independently constructed `MatchOutcome` with `verified=0` / `False` / `""` / `"true"` /
       `None` / `1` OR `unverified=True` / `1` / `"yes"` fails closed (`is_live_provenance=False`,
       `is_scoreable=False`, rejected by `filter_complete_parent_blocks_detailed` &
       `evaluate_competitive_promotion`).
    3. Strict `bool` enforcement for `tick_cap_reached` and `timed_out` (strings like `"false"`
       and ints `1`/`0` rejected as `status="invalid"`).
    4. At `tick_cap_reached=True` (`game_over == 0`), extra active unscheduled slots (`alive=1`
       or `winning_team=1`), premature ticks (`<= TICK1_MAX_TICK`), and ticks below
       `expected_tick_cap` / `spec.max_ticks` are all rejected as `status="invalid"`, while
       valid synthetic (`tick=100`, no cap) and exact cap ticks (`tick=96000`) pass."""
    from dataclasses import replace
    from types import SimpleNamespace

    from tools.league.ratings import filter_complete_parent_blocks_detailed
    from tools.league.worker_runner import (
        derive_logik_saat,
        match_outcome_from_live_artifacts,
    )

    generic_pair = generate_1v1_paired_swaps(
        [("Cand", "Inc")],
        maps=("Green Haven.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )
    leg0, leg1 = generic_pair[0], generic_pair[1]

    def _eye_24_goods(gold: int = 3000) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    def _t1_snap(spec, *, extra: dict[str, object] | None = None):
        snap: dict[str, object] = {
            "tick": 1,
            "map": spec.map_name,
            "seed": derive_logik_saat(spec.seed)["partie"],
            "ausgleich": 3,
            "freeze_learning": True,
            "cost": {"n": 4, "last": 1, "max": 2, "sum": 4},
            "view": 14,
            "seats_kept": 0,
            "players": [
                {
                    "slot": s.slot,
                    "team": s.team,
                    "corner": s.corner,
                    "goods": _eye_24_goods(spec.start_gold),
                }
                for s in spec.seats
            ],
        }
        if extra:
            snap.update(extra)
        return snap

    def _term_eye(
        spec,
        *,
        tick: int = 9500,
        game_over: object = 1,
        alive_by_slot: dict[int, object] | None = None,
        extra_players: list[dict[str, object]] | None = None,
        extra: dict[str, object] | None = None,
    ) -> dict[str, object]:
        players = []
        for s in spec.seats:
            a_val = (
                alive_by_slot[s.slot]
                if (alive_by_slot and s.slot in alive_by_slot)
                else (1 if s.slot == 1 else 0)
            )
            players.append(
                {"slot": s.slot, "team": s.team, "alive": a_val, "lord_hp": 150000 if a_val else 0}
            )
        if extra_players:
            players.extend(extra_players)
        payload: dict[str, object] = {
            "tick": tick,
            "map": spec.map_name,
            "seed": derive_logik_saat(spec.seed)["partie"],
            "game_over": game_over,
            "cost": {"n": 950, "last": 1, "max": 3, "sum": 950},
            "view": 14,
            "seats_kept": 0,
            "players": players,
        }
        if extra:
            payload.update(extra)
        return payload

    # --- 1. Replay bypass via elimination_ticks=None vs {} and attempt_uid relabeling ---
    t1_leg0 = verify_tick1_resources(
        _t1_snap(leg0, extra={"attempt_uid": "att-A"}),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg0.seed,
    )
    t1_leg1 = verify_tick1_resources(
        _t1_snap(leg1, extra={"attempt_uid": "att-B"}),
        expected_gold=3000,
        active_slots=[1, 2],
        expected_seed=leg1.seed,
    )
    shared_term = _term_eye(leg0, alive_by_slot={1: 1, 2: 0})

    rep_none = match_outcome_from_live_artifacts(
        leg0,
        t1_leg0,
        {**shared_term, "match_id": leg0.match_id, "attempt_uid": "att-A"},
        elimination_ticks=None,
    )
    rep_empty = match_outcome_from_live_artifacts(
        leg1,
        t1_leg1,
        {**shared_term, "match_id": leg1.match_id, "attempt_uid": "att-B"},
        elimination_ticks={},
    )
    assert rep_none.status == "completed" and rep_empty.status == "completed"
    # Even though artifact_digest differs (None vs {} and att-A vs att-B), observation_digest MATCHES!
    assert rep_none.metadata["artifact_digest"] != rep_empty.metadata["artifact_digest"]
    assert rep_none.metadata["observation_digest"] == rep_empty.metadata["observation_digest"]
    comp_rep, crash_rep, corr_rep = filter_complete_parent_blocks_detailed(
        [rep_none, rep_empty], expected_schedule=generic_pair
    )
    assert comp_rep == {} and crash_rep == 0 and corr_rep == 1

    # End-to-end promotion gate rejects duplicate `observation_digest` even with distinct `artifact_digest`!
    diverse_fps = _diverse_promotion_fingerprints()
    panel, sched = _build_strict_24_cell_live_panel(blocks_per_cell=2)
    first_1v1_pid = next(o.effective_parent_block_id for o in panel if o.mode == "1v1")
    replayed_obs_panel = [
        MatchOutcome(
            **{
                **o.__dict__,
                "metadata": {
                    **dict(o.metadata),
                    "artifact_digest": f"unique-art-{idx:04d}",
                    "observation_digest": "cafebabe" * 8,
                },
            }
        )
        if o.effective_parent_block_id == first_1v1_pid
        else o
        for idx, o in enumerate(panel)
    ]
    v_obs_rep = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=replayed_obs_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched,
    )
    assert v_obs_rep["promoted"] is False
    assert v_obs_rep["schedule_integrity_ok"] is False
    assert v_obs_rep["corrupted_blocks"] >= 1

    # --- 2. Independently constructed MatchOutcome with unverified/non-True verified fails closed ---
    base_live = panel[0]
    for bad_meta in (
        {"verified": 0},
        {"verified": False},
        {"verified": ""},
        {"verified": "true"},
        {"verified": "false"},
        {"verified": None},
        {"verified": 1},
        {"unverified": True},
        {"unverified": 1},
        {"unverified": "yes"},
        {"unverified": "true"},
    ):
        tampered = replace(base_live, metadata={**dict(base_live.metadata), **bad_meta})
        assert tampered.is_unverified is True, bad_meta
        assert tampered.is_live_provenance is False, bad_meta
        assert tampered.is_scoreable is False, bad_meta
        assert tampered.provenance == "unverified", bad_meta

        # filter_complete_parent_blocks_detailed rejects as corrupted (never crash_excluded)
        pid_items = [
            tampered if o.match_id == base_live.match_id else o
            for o in panel
            if o.effective_parent_block_id == base_live.effective_parent_block_id
        ]
        c_blk, cr_blk, co_blk = filter_complete_parent_blocks_detailed(pid_items)
        assert c_blk == {} and cr_blk == 0 and co_blk == 1, bad_meta

    # Full competitive promotion rejects a panel with ONE independently unverified MatchOutcome
    tampered_panel = [
        replace(o, metadata={**dict(o.metadata), "verified": 0}) if i == 0 else o
        for i, o in enumerate(panel)
    ]
    v_unv = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=tampered_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=60,
        expected_schedule=sched,
    )
    assert v_unv["promoted"] is False
    assert v_unv["provenance_ok"] is False

    # Explicit strict verified=True and unverified=False remains live and scoreable
    strict_ok = replace(
        base_live, metadata={**dict(base_live.metadata), "verified": True, "unverified": False}
    )
    assert strict_ok.is_unverified is False
    assert strict_ok.is_live_provenance is True
    assert strict_ok.is_scoreable is True

    # --- 3. Strict bool enforcement for tick_cap_reached and timed_out ---
    running_eye = _term_eye(leg0, tick=9500, game_over=0, alive_by_slot={1: 1, 2: 1})
    for bad_bool in ("false", "true", "0", 1, 0, None, []):
        out_bad_cap = match_outcome_from_live_artifacts(
            leg0,
            t1_leg0,
            running_eye,
            tick_cap_reached=bad_bool,  # type: ignore[arg-type]
        )
        assert out_bad_cap.status == "invalid", bad_bool
        assert "nonboolean_tick_cap_reached" in out_bad_cap.metadata["failure_reason"]

        out_bad_to = match_outcome_from_live_artifacts(
            leg0,
            t1_leg0,
            running_eye,
            timed_out=bad_bool,  # type: ignore[arg-type]
        )
        assert out_bad_to.status == "invalid", bad_bool
        assert "nonboolean_timed_out" in out_bad_to.metadata["failure_reason"]

    # --- 4. tick_cap_reached=True checks: unscheduled active slots & tick bounds ---
    for bad_extra in (
        {"slot": 6, "team": 0, "alive": 1, "winning_team": 0},
        {"slot": 6, "team": 0, "alive": 0, "winning_team": 1},
        {"slot": 6, "team": 0, "alive": 2, "winning_team": 0},
    ):
        out_extra_cap = match_outcome_from_live_artifacts(
            leg0,
            t1_leg0,
            _term_eye(
                leg0, tick=9500, game_over=0, alive_by_slot={1: 1, 2: 1}, extra_players=[bad_extra]
            ),
            tick_cap_reached=True,
        )
        assert out_extra_cap.status == "invalid", bad_extra

    # Premature tick (<= TICK1_MAX_TICK=20) cannot pass as tick_cap draw
    out_early_cap = match_outcome_from_live_artifacts(
        leg0,
        t1_leg0,
        _term_eye(leg0, tick=15, game_over=0, alive_by_slot={1: 1, 2: 1}),
        tick_cap_reached=True,
    )
    assert out_early_cap.status == "invalid"
    assert "tick_cap_too_early" in out_early_cap.metadata["failure_reason"]

    # Small synthetic tick_cap (tick=100, no explicit cap) still succeeds
    out_synth_cap = match_outcome_from_live_artifacts(
        leg0,
        t1_leg0,
        _term_eye(leg0, tick=100, game_over=0, alive_by_slot={1: 1, 2: 1}),
        tick_cap_reached=True,
    )
    assert out_synth_cap.status == "tick_cap" and out_synth_cap.ranks == (1, 1)

    # Explicit expected_tick_cap or spec.max_ticks enforces duration_ticks >= cap
    out_short_cap = match_outcome_from_live_artifacts(
        leg0,
        t1_leg0,
        _term_eye(leg0, tick=9500, game_over=0, alive_by_slot={1: 1, 2: 1}),
        tick_cap_reached=True,
        expected_tick_cap=96_000,
    )
    assert out_short_cap.status == "invalid"
    assert "tick_cap_not_reached" in out_short_cap.metadata["failure_reason"]

    spec_with_max = SimpleNamespace(**{**leg0.__dict__, "max_ticks": 96_000})
    out_spec_short = match_outcome_from_live_artifacts(
        spec_with_max,
        t1_leg0,
        _term_eye(leg0, tick=9500, game_over=0, alive_by_slot={1: 1, 2: 1}),
        tick_cap_reached=True,
    )
    assert out_spec_short.status == "invalid"
    assert "tick_cap_not_reached" in out_spec_short.metadata["failure_reason"]

    out_spec_full = match_outcome_from_live_artifacts(
        spec_with_max,
        t1_leg0,
        _term_eye(leg0, tick=96_000, game_over=0, alive_by_slot={1: 1, 2: 1}),
        tick_cap_reached=True,
    )
    assert out_spec_full.status == "tick_cap" and out_spec_full.ranks == (1, 1)


def test_wave6_astra_p0_unscheduled_participants_and_canonical_observation_digest():
    """Wave 6 Astra P0-1 & P0-2 regression suite:
    1. P0-1: Unscheduled slot with active AI (`human_entry=-1, current_ai=4, alive=0`) OR active
       human (`human_entry=1, current_ai=0, alive=0`) OR `lord_killed_by != 0` OR malformed bool
       fields is rejected as `status='invalid'` on BOTH `tick_cap` (`game_over=0`) AND `game_over=1`,
       while a clean `selbstspiel` match (`slots [2, 3]`) with unused slots `1, 4..8`
       (`human_entry=-1, current_ai=0, alive=0, winning_team=0, lord_killed_by=0`) PASSES!
    2. P0-2: Reordering `players` rows OR mutating timing/bridge telemetry (`cost.last`, `cost.max`,
       `seats_kept`, `wall_time`, `timestamp`, `pid`) produces the EXACT SAME `observation_digest`,
       so identical-observation replay detection catches it every time."""
    from tools.league.ratings import filter_complete_parent_blocks_detailed
    from tools.league.schedule import MatchSpec, SeatAssignment
    from tools.league.worker_runner import (
        derive_logik_saat,
        match_outcome_from_live_artifacts,
    )

    def _eye_24_goods(gold: int = 2000) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    # Realistic selbstspiel 1v1 on slots [2, 3] (slot 1 is unused!)
    pid = "selbstspiel:1v1:vanilla:2000:000"
    spec_leg0 = MatchSpec(
        match_id=f"{pid}:m0",
        block_id=pid,
        parent_block_id=pid,
        mode="1v1",
        balance="vanilla",
        start_gold=2000,
        map_name="Green Haven.map",
        split="selection",
        seed=51001,
        seats=(
            SeatAssignment(slot=2, team=1, agent_id="SamurAI", corner=0),
            SeatAssignment(slot=3, team=2, agent_id="Sovereign", corner=1),
        ),
    )

    def _selbstspiel_t1(spec, *, reverse_players=False, cost_last=400):
        players = [
            {
                "slot": 1,
                "team": 0,
                "human_entry": -1,
                "current_ai": 0,
                "goods": _eye_24_goods(0),
            },
            {
                "slot": 2,
                "team": 1,
                "corner": 0,
                "human_entry": 1,
                "current_ai": 16 if spec.seats[0].agent_id == "SamurAI" else 8,
                "goods": _eye_24_goods(2000),
            },
            {
                "slot": 3,
                "team": 2,
                "corner": 1,
                "human_entry": 1,
                "current_ai": 8 if spec.seats[1].agent_id == "Sovereign" else 16,
                "goods": _eye_24_goods(2000),
            },
        ]
        if reverse_players:
            players = list(reversed(players))
        return {
            "tick": 1,
            "map": "Green Haven",
            "seed": derive_logik_saat(spec.seed)["partie"],
            "ausgleich": 3,
            "freeze_learning": True,
            "cost": {"n": 2, "last": cost_last, "max": cost_last, "sum": cost_last},
            "view": 14,
            "seats_kept": 2,
            "players": players,
        }

    def _selbstspiel_term(
        spec,
        *,
        tick: int = 24000,
        game_over: int = 0,
        slot1_override: dict[str, object] | None = None,
        extra_slot4: dict[str, object] | None = None,
        reverse_players: bool = False,
        cost_last: int = 500,
        extra_top: dict[str, object] | None = None,
    ) -> dict[str, object]:
        unused = {
            "slot": 1,
            "team": 0,
            "human_entry": -1,
            "current_ai": 0,
            "alive": 0,
            "winning_team": 0,
            "lord_killed_by": 0,
        }
        if slot1_override:
            unused.update(slot1_override)
        players: list[dict[str, object]] = [
            unused,
            {
                "slot": 2,
                "team": 1,
                "human_entry": 1,
                "current_ai": 16 if spec.seats[0].agent_id == "SamurAI" else 8,
                "alive": 1 if game_over else 0,
                "winning_team": 1 if game_over else 0,
                "lord_killed_by": 0,
                "troops_killed": 42,
            },
            {
                "slot": 3,
                "team": 2,
                "human_entry": 1,
                "current_ai": 8 if spec.seats[1].agent_id == "Sovereign" else 16,
                "alive": 0,
                "winning_team": 0,
                "lord_killed_by": 2 if game_over else 0,
                "troops_killed": 19,
            },
        ]
        if extra_slot4 is not None:
            players.append(extra_slot4)
        for s_idle in range(5, 9):
            players.append(
                {
                    "slot": s_idle,
                    "team": 0,
                    "human_entry": -1,
                    "current_ai": 0,
                    "alive": 0,
                    "winning_team": 0,
                    "lord_killed_by": 0,
                }
            )
        if reverse_players:
            players = list(reversed(players))
        payload: dict[str, object] = {
            "tick": tick,
            "map": "Green Haven",
            "seed": derive_logik_saat(spec.seed)["partie"],
            "game_over": game_over,
            "cost": {"n": 2400, "last": cost_last, "max": cost_last + 100, "sum": 120000},
            "view": 14,
            "seats_kept": 2,
            "players": players,
        }
        if extra_top:
            payload.update(extra_top)
        return payload

    t1_res = verify_tick1_resources(
        _selbstspiel_t1(spec_leg0),
        expected_gold=2000,
        active_slots=[2, 3],
        expected_seed=spec_leg0.seed,
    )
    assert t1_res.ok is True, t1_res.errors

    # --- Astra P0-1: Clean selbstspiel (unused slot 1: human_entry=-1, current_ai=0) PASSES! ---
    ok_cap = match_outcome_from_live_artifacts(
        spec_leg0,
        t1_res,
        _selbstspiel_term(spec_leg0, tick=24000, game_over=0),
        tick_cap_reached=True,
        expected_tick_cap=24000,
    )
    assert ok_cap.status == "tick_cap" and ok_cap.is_scoreable is True

    ok_done = match_outcome_from_live_artifacts(
        spec_leg0,
        t1_res,
        _selbstspiel_term(spec_leg0, tick=14000, game_over=1),
    )
    assert ok_done.status == "completed" and ok_done.is_scoreable is True

    # --- Astra P0-1: Extra active AI / human / killed / malformed unscheduled slots FAIL CLOSED! ---
    bad_unscheduled_cases = [
        # Astra exact probe 1: unscheduled AI (current_ai=4) with alive=0, winning_team=0, lord_killed_by=0
        {
            "slot": 4,
            "team": 3,
            "human_entry": -1,
            "current_ai": 4,
            "alive": 0,
            "winning_team": 0,
            "lord_killed_by": 0,
        },
        # Astra exact probe 2: unscheduled human (human_entry=1, current_ai=0)
        {
            "slot": 4,
            "team": 0,
            "human_entry": 1,
            "current_ai": 0,
            "alive": 0,
            "winning_team": 0,
            "lord_killed_by": 0,
        },
        # Unscheduled slot that had a lord killed during the match
        {
            "slot": 4,
            "team": 0,
            "human_entry": -1,
            "current_ai": 0,
            "alive": 0,
            "winning_team": 0,
            "lord_killed_by": 2,
        },
        # Malformed bool values for human_entry / current_ai
        {
            "slot": 4,
            "team": 0,
            "human_entry": True,
            "current_ai": 0,
            "alive": 0,
            "winning_team": 0,
        },
        {
            "slot": 4,
            "team": 0,
            "human_entry": -1,
            "current_ai": False,
            "alive": 0,
            "winning_team": 0,
        },
    ]
    for bad_slot in bad_unscheduled_cases:
        out_cap_bad = match_outcome_from_live_artifacts(
            spec_leg0,
            t1_res,
            _selbstspiel_term(spec_leg0, tick=24000, game_over=0, extra_slot4=bad_slot),
            tick_cap_reached=True,
            expected_tick_cap=24000,
        )
        assert out_cap_bad.status == "invalid" and out_cap_bad.is_scoreable is False, bad_slot

        out_done_bad = match_outcome_from_live_artifacts(
            spec_leg0,
            t1_res,
            _selbstspiel_term(spec_leg0, tick=14000, game_over=1, extra_slot4=bad_slot),
        )
        assert out_done_bad.status == "invalid" and out_done_bad.is_scoreable is False, bad_slot

    # Slot 1 active human in a selbstspiel match -> ALSO rejected!
    out_slot1_human = match_outcome_from_live_artifacts(
        spec_leg0,
        t1_res,
        _selbstspiel_term(spec_leg0, tick=24000, game_over=0, slot1_override={"human_entry": 1}),
        tick_cap_reached=True,
        expected_tick_cap=24000,
    )
    assert out_slot1_human.status == "invalid" and out_slot1_human.is_scoreable is False

    # --- Astra P0-2: Reordered `players` + mutated `cost.last` / telemetry => IDENTICAL observation_digest! ---
    # Use generic agents on legs 0 & 1 so AI-type binding doesn't mask observation_digest check
    g_pair = generate_1v1_paired_swaps(
        [("Cand", "Inc")],
        maps=("Green Haven.map",),
        gold_tiers=(2000,),
        balances=("vanilla",),
        split="holdout",
    )
    g0, g1 = g_pair[0], g_pair[1]
    t1_orig = verify_tick1_resources(
        {
            "tick": 1,
            "map": "Green Haven",
            "seed": derive_logik_saat(g0.seed)["partie"],
            "ausgleich": 3,
            "freeze_learning": True,
            "cost": {"n": 1, "last": 111, "max": 222, "sum": 111},
            "view": 14,
            "seats_kept": 0,
            "players": [
                {"slot": 1, "team": 1, "corner": 0, "goods": _eye_24_goods(2000)},
                {"slot": 2, "team": 2, "corner": 1, "goods": _eye_24_goods(2000)},
            ],
        },
        expected_gold=2000,
        active_slots=[1, 2],
        expected_seed=g0.seed,
    )
    t1_permuted = verify_tick1_resources(
        {
            "tick": 1,
            "map": "Green Haven",
            "seed": derive_logik_saat(g1.seed)["partie"],
            "ausgleich": 3,
            "freeze_learning": True,
            "cost": {"n": 9, "last": 9999, "max": 9999, "sum": 99999},
            "view": 14,
            "seats_kept": 5,
            "wall_time": 12.34,
            "timestamp": "2026-12-31T12:00:00Z",
            "players": [
                {"slot": 2, "team": 2, "corner": 1, "goods": _eye_24_goods(2000), "look_ms": 18.2},
                {"slot": 1, "team": 1, "corner": 0, "goods": _eye_24_goods(2000), "look_ms": 11.4},
            ],
        },
        expected_gold=2000,
        active_slots=[1, 2],
        expected_seed=g1.seed,
    )
    assert t1_orig.observation_snapshot_digest == t1_permuted.observation_snapshot_digest

    term_orig = {
        "tick": 12000,
        "map": "Green Haven",
        "seed": derive_logik_saat(g0.seed)["partie"],
        "game_over": 1,
        "cost": {"n": 1200, "last": 150, "max": 900, "sum": 180000},
        "view": 14,
        "seats_kept": 0,
        "players": [
            {"slot": 1, "team": 1, "alive": 1, "winning_team": 1, "troops_killed": 55},
            {"slot": 2, "team": 2, "alive": 0, "winning_team": 0, "troops_killed": 12},
        ],
    }
    term_permuted = {
        "tick": 12000,
        "map": "Green Haven",
        "seed": derive_logik_saat(g1.seed)["partie"],
        "game_over": 1,
        "cost": {"n": 1200, "last": 7777, "max": 8888, "sum": 999999},
        "view": 14,
        "seats_kept": 3,
        "elapsed_s": 99.5,
        "pid": 12345,
        "p95_ticks_per_look": 61.2,
        "players": [
            {"slot": 2, "team": 2, "alive": 0, "winning_team": 0, "troops_killed": 12},
            {"slot": 1, "team": 1, "alive": 1, "winning_team": 1, "troops_killed": 55},
        ],
    }
    out_orig = match_outcome_from_live_artifacts(g0, t1_orig, term_orig)
    out_permuted = match_outcome_from_live_artifacts(g1, t1_permuted, term_permuted)
    assert out_orig.status == "completed" and out_permuted.status == "completed"
    # Even though raw artifact_digest differs, canonical observation_digest is BIT-FOR-BIT IDENTICAL!
    assert out_orig.metadata["artifact_digest"] != out_permuted.metadata["artifact_digest"]
    assert out_orig.metadata["observation_digest"] == out_permuted.metadata["observation_digest"]

    # Replay detector MUST reject the pair as corrupted!
    comp_p02, crash_p02, corr_p02 = filter_complete_parent_blocks_detailed(
        [out_orig, out_permuted], expected_schedule=g_pair
    )
    assert comp_p02 == {} and crash_p02 == 0 and corr_p02 == 1

    # Genuinely different gameplay state (different tick) -> DIFFERENT observation_digest!
    term_distinct = {**term_permuted, "tick": 12500}
    out_distinct = match_outcome_from_live_artifacts(g1, t1_permuted, term_distinct)
    assert out_orig.metadata["observation_digest"] != out_distinct.metadata["observation_digest"]


def test_wave6_live_batch_governance_provenance_seeds_shutdown_and_siege_acceptance(tmp_path):
    """Wave 6 Opus P0-B, P1-4, P1-5: End-to-end tests for committed `tools.league.live_batch`:
    permit read-only verification, `--until-local`, distinct per-leg seeds, honest observed-vs-expected
    provenance, termination classification, governed complete-block Plackett-Luce ratings with quality/
    latency exclusion, graceful stop-file shutdown, and live siege acceptance verifier."""
    import datetime
    import gzip
    import subprocess

    from tools.league import live_batch
    from tools.league.ratings import filter_complete_parent_blocks_detailed
    from tools.league.schedule import validate_schedule_fairness

    # 1. Permit verification is strictly READ-ONLY (never creates or modifies partie_freigabe.json!)
    missing_permit = tmp_path / "partie_freigabe.json"
    with pytest.raises(RuntimeError, match="Missing external start permit"):
        live_batch.verify_existing_permit(missing_permit)
    assert not missing_permit.exists()

    consumed = tmp_path / "consumed.json"
    consumed.write_text(json.dumps({"remaining": 5, "verbraucht": True}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="verbraucht=True"):
        live_batch.verify_existing_permit(consumed)

    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"remaining": 0, "verbraucht": False}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="no remaining starts"):
        live_batch.verify_existing_permit(empty)

    valid_permit = tmp_path / "valid.json"
    valid_raw = json.dumps({"remaining": 3, "verbraucht": False})
    valid_permit.write_text(valid_raw, encoding="utf-8")
    parsed_permit = live_batch.verify_existing_permit(valid_permit)
    assert parsed_permit["remaining"] == 3
    assert valid_permit.read_text(encoding="utf-8") == valid_raw  # untouched!

    # 2. `--until-local HH:MM` deadline parsing & boundary check
    ref_now = datetime.datetime(2026, 12, 31, 15, 30, 0)
    dl_future = live_batch.parse_local_deadline("15:40", now=ref_now)
    dl_past = live_batch.parse_local_deadline("15:20", now=ref_now)
    assert live_batch.is_past_deadline(dl_future, now=ref_now) is False
    assert (
        live_batch.is_past_deadline(dl_future, now=datetime.datetime(2026, 12, 31, 15, 40, 0))
        is True
    )
    assert live_batch.is_past_deadline(dl_past, now=ref_now) is True
    with pytest.raises(ValueError, match="Invalid --until-local"):
        live_batch.parse_local_deadline("25:99", now=ref_now)

    # 3. Distinct per-leg seeds across ALL mirrored legs + valid complete-block fairness!
    sched = live_batch.build_league_schedule("vanilla", modes=("1v1", "2v2", "ffa4"))
    ok_fair, fair_errs = validate_schedule_fairness(sched)
    assert ok_fair is True, fair_errs
    by_parent: dict[str, list[int]] = {}
    sched_outcomes: list[MatchOutcome] = []
    for idx, sp in enumerate(sched):
        by_parent.setdefault(sp.effective_parent_block_id, []).append(sp.seed)
        if sp.mode == "2v2":
            teams = (
                (sp.seats[0].agent_id, sp.seats[1].agent_id),
                (sp.seats[2].agent_id, sp.seats[3].agent_id),
            )
            ranks = (1, 2)
        elif sp.mode == "ffa4":
            teams = tuple((s.agent_id,) for s in sp.seats)
            ranks = (1, 2, 3, 4)
        else:
            teams = ((sp.seats[0].agent_id,), (sp.seats[1].agent_id,))
            ranks = (1, 2)
        sched_outcomes.append(
            MatchOutcome(
                match_id=sp.match_id,
                block_id=sp.block_id,
                parent_block_id=sp.effective_parent_block_id,
                mode=sp.mode,
                balance=sp.balance,
                start_gold=sp.start_gold,
                map_name=sp.map_name,
                split=sp.split,
                teams=teams,
                ranks=ranks,
                duration_ticks=15000,
                status="completed",
                metadata={
                    "provenance": "live",
                    "seed": sp.seed,
                    "artifact_digest": f"s-art-{idx:04d}",
                    "observation_digest": f"s-obs-{idx:04d}",
                },
            )
        )
    for pid, seeds in by_parent.items():
        assert len(set(seeds)) == 1, f"Mismatched sibling seeds in {pid}: {seeds}"
    assert len({sp.attempt_id for sp in sched}) == len(sched)
    ok_pb, pb_errs = validate_parent_block_fairness(sched)
    assert ok_pb is True, pb_errs
    comp_sched, crash_sched, corr_sched = filter_complete_parent_blocks_detailed(
        sched_outcomes, expected_schedule=sched
    )
    assert len(comp_sched) == len(by_parent) and crash_sched == 0 and corr_sched == 0

    # 4. Honest observed-vs-expected provenance (NEVER overwrites observed fields!)
    raw_eye_bad = {
        "tick": 1,
        "seed": 12345,
        "match_uid": "wrong-match",
        "attempt_uid": "wrong-attempt",
        "ausgleich": 1,
    }
    audit = live_batch.audit_observed_provenance(
        raw_eye_bad,
        expected_match_uid="expected-match",
        expected_attempt_uid="expected-attempt",
        expected_ausgleich=3,
        expected_seed=99999,
    )
    assert audit.ok is False
    assert any("observed_match_uid_mismatch" in e for e in audit.errors)
    assert any("observed_attempt_uid_mismatch" in e for e in audit.errors)
    assert any("observed_ausgleich_mismatch" in e for e in audit.errors)
    assert any("observed_seed_mismatch" in e for e in audit.errors)

    honest = live_batch.build_honest_artifact_snapshot(
        raw_eye_bad,
        observed_ausgleich=3,
        observed_match_uid="expected-match",
        observed_attempt_uid="expected-attempt",
    )
    # Observed values MUST NEVER be overwritten!
    assert honest["match_uid"] == "wrong-match"
    assert honest["attempt_uid"] == "wrong-attempt"
    assert honest["ausgleich"] == 1

    # 5. Termination classification on BOTH League and Gauntlet
    assert (
        live_batch.classify_termination(
            terminal_eye={"tick": 12000, "game_over": 1}, max_ticks=24000
        )
        == live_batch.TERMINATION_COMPLETED
    )
    assert (
        live_batch.classify_termination(
            terminal_eye={"tick": 24000, "game_over": 0}, max_ticks=24000
        )
        == live_batch.TERMINATION_TICK_CAP
    )
    assert (
        live_batch.classify_termination(
            terminal_eye={"tick": 11000, "game_over": 0}, max_ticks=24000, wall_timed_out=True
        )
        == live_batch.TERMINATION_WALL_TIMEOUT
    )
    assert (
        live_batch.classify_termination(
            terminal_eye={"tick": 12000, "game_over": 1}, max_ticks=24000, process_crashed=True
        )
        == live_batch.TERMINATION_CRASH
    )
    assert (
        live_batch.classify_termination(
            terminal_eye={"tick": 12000, "game_over": 1}, max_ticks=24000, observation_invalid=True
        )
        == live_batch.TERMINATION_CRASH
    )

    # 6. Governed Complete-Block Plackett-Luce Ratings + Quality/Latency Exclusion
    specs_1v1 = live_batch.build_league_schedule("vanilla", modes=("1v1",))[
        :8
    ]  # 4 complete 1v1 pairs
    outcomes_gov: list[MatchOutcome] = []
    quality_map: dict[str, dict[str, object]] = {}
    for idx, sp in enumerate(specs_1v1):
        pid = sp.effective_parent_block_id
        # Block 0 (idx 0,1): clean completed SamurAI wins
        # Block 1 (idx 2,3): 1 completed + 1 tick_cap draw -> valid complete block!
        # Block 2 (idx 4,5): leg 1 has high latency p95=210 > 150 -> ENTIRE block excluded!
        # Block 3 (idx 6,7): leg 1 has ai_errors=1 -> ENTIRE block excluded!
        if idx == 3:
            status, ranks = "tick_cap", (1, 1)
        else:
            status = "completed"
            ranks = (1, 2) if sp.seats[0].agent_id == "SamurAI" else (2, 1)
            if "SamurAI" not in (sp.seats[0].agent_id, sp.seats[1].agent_id):
                ranks = (1, 2) if sp.seats[0].agent_id == "EcoBoomer" else (2, 1)
        teams = ((sp.seats[0].agent_id,), (sp.seats[1].agent_id,))
        outcomes_gov.append(
            MatchOutcome(
                match_id=sp.match_id,
                block_id=sp.block_id,
                parent_block_id=pid,
                mode="1v1",
                balance=sp.balance,
                start_gold=sp.start_gold,
                map_name=sp.map_name,
                split=sp.split,
                teams=teams,
                ranks=ranks,
                duration_ticks=24000 if status == "tick_cap" else 14000,
                status=status,
                metadata={
                    "provenance": "live",
                    "seed": sp.seed,
                    "artifact_digest": f"art-{idx:02d}",
                    "observation_digest": f"obs-{idx:02d}",
                },
            )
        )
        quality_map[sp.match_id] = {
            "ai_errors": 1 if idx == 7 else 0,
            "ucp_errors": 0,
            "p95_ticks_per_look": 210.0 if idx == 5 else 65.0,
        }

    gov = live_batch.compute_governed_ratings(
        outcomes_gov,
        expected_schedule=specs_1v1,
        quality_by_match_id=quality_map,
        max_p95_ticks=150.0,
        anchor_agent="SamurAI",
        n_resamples=100,
    )
    assert gov["complete_blocks"] == 2
    assert gov["quality_excluded_blocks"] == 2
    assert gov["crash_excluded_blocks"] == 2
    assert gov["corrupted_blocks"] == 0
    assert gov["excluded_blocks"] == 2
    assert gov["draw_rate"] == pytest.approx(0.25)  # 1 tick_cap out of 4 complete matches
    assert gov["completed_rate"] == pytest.approx(0.75)
    assert set(gov["flagged_matches"].keys()) == {specs_1v1[5].match_id, specs_1v1[7].match_id}
    assert "SamurAI" in gov["ratings"] and "Sovereign" in gov["ratings"]
    # SiegeFortress only appeared in quality-excluded blocks 2 & 3 -> MUST NOT appear in ratings!
    assert "SiegeFortress" not in gov["ratings"]
    for _ag, rec in gov["ratings"].items():
        assert rec["ci_low"] <= rec["rating"] <= rec["ci_high"]

    # 7. Graceful AI shutdown creates stop-file, waits cleanly, and only terminates on timeout
    stop_flag = tmp_path / "stop_ai.flag"

    class FakeGracefulProc:
        def __init__(self):
            self.exited = False
            self.terminated = False

        def poll(self):
            return 0 if self.exited else None

        def wait(self, timeout=None):
            assert stop_flag.is_file(), "stop-file must exist before waiting!"
            self.exited = True
            return 0

        def terminate(self):
            self.terminated = True

        def kill(self):
            self.terminated = True

    fp = FakeGracefulProc()
    assert live_batch.graceful_stop_ai(fp, stop_flag, timeout_s=2.0) == "graceful"
    assert fp.terminated is False and not stop_flag.exists()

    class FakeHungProc:
        def __init__(self):
            self.terminated = False
            self.wait_calls = 0

        def poll(self):
            return None if not self.terminated else -15

        def wait(self, timeout=None):
            self.wait_calls += 1
            if self.wait_calls == 1:
                raise subprocess.TimeoutExpired(cmd="ai/run.py", timeout=timeout or 1.0)
            return -15

        def terminate(self):
            self.terminated = True

        def kill(self):
            self.terminated = True

    hp = FakeHungProc()
    assert live_batch.graceful_stop_ai(hp, stop_flag, timeout_s=0.1) == "terminated"
    assert hp.terminated is True and not stop_flag.exists()

    # 8. Live Siege Acceptance Verifier (`verify_siege_acceptance`)
    siege_dir = tmp_path / "siege_records"
    siege_dir.mkdir()
    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]

    def _write_gz(path: Path, rows: list[dict[str, object]]) -> None:
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for r in rows:
                handle.write(json.dumps(r) + "\n")

    _write_gz(siege_dir / "match_demo.jsonl.gz", [{"kind": "header", "seat": 2, "tick": 1}])
    _write_gz(
        siege_dir / "match_demo.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [10, 2, 39, 100, 100, 10000, 1, 20],  # Catapult at (100,100), ammo=20
                        [11, 2, 61, 105, 105, 10000, 6, 0],  # Tower Ballista unmanned (state=6)
                    ],
                },
                "buildings": {
                    "columns": b_cols,
                    "rows": [
                        [50, 3, 77, 140, 140, 1200, 5001],  # Enemy BT_TOWER4 full HP
                    ],
                },
            },
            {
                "kind": "snapshot",
                "tick": 2500,  # Ballista persisted 1500 > 1200 ticks!
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [
                            10,
                            2,
                            39,
                            120,
                            118,
                            10000,
                            2,
                            14,
                        ],  # Catapult moved 20 tiles, spent 6 ammo
                        [11, 2, 61, 105, 105, 10000, 2, 0],  # Tower Ballista manned (state=2 != 6)
                    ],
                },
                "buildings": {
                    "columns": b_cols,
                    "rows": [
                        [50, 3, 77, 140, 140, 450, 5001],  # Enemy BT_TOWER4 damaged!
                    ],
                },
            },
        ],
    )
    rep_ok = live_batch.verify_siege_acceptance(
        siege_dir, outcomes=[{"new_ai_run_errors": 0, "new_ucp3_err_fatl": 0}]
    )
    assert rep_ok["passed"] is True, rep_ok
    assert rep_ok["metrics"]["max_catapult_displacement"] == 20
    assert rep_ok["metrics"]["total_catapult_ammo_spent"] == 6
    assert rep_ok["metrics"]["fortifications_damaged"] == 1
    assert rep_ok["metrics"]["max_ballista_persist_ticks"] == 1500

    # Truncated `.jsonl.gz` archive fails criterion (e)!
    bad_gz = siege_dir / "truncated.snapshots-2.jsonl.gz"
    good_bytes = (siege_dir / "match_demo.snapshots-1.jsonl.gz").read_bytes()
    bad_gz.write_bytes(good_bytes[: max(10, len(good_bytes) // 2)])
    rep_trunc = live_batch.verify_siege_acceptance(siege_dir)
    assert rep_trunc["passed"] is False
    assert rep_trunc["checks"]["zero_truncated_archives"] is False
    bad_gz.unlink()

    # Non-zero AI/UCP error fails criterion (f)!
    rep_err = live_batch.verify_siege_acceptance(
        siege_dir, outcomes=[{"new_ai_run_errors": 1, "new_ucp3_err_fatl": 0}]
    )
    assert rep_err["passed"] is False
    assert rep_err["checks"]["zero_errors"] is False


def test_wave62_tick1_unscheduled_active_participants_rejected():
    """Wave 6.2 Fix 1: `verify_tick1_resources` enforces the exact same unscheduled active
    participant rejection as `match_outcome_from_live_artifacts` when `active_slots` is given,
    while allowing idle `selbstspiel` unused slots (`human_entry=-1, current_ai=0, alive=0`)."""
    from tools.league.schedule import MatchSpec, SeatAssignment
    from tools.league.worker_runner import derive_logik_saat, match_outcome_from_live_artifacts

    def _eye_24_goods(gold: int = 2000) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    pid = "w62:t1unsched:1v1:vanilla:2000:000"
    spec = MatchSpec(
        match_id=f"{pid}:m0",
        block_id=pid,
        parent_block_id=pid,
        mode="1v1",
        balance="vanilla",
        start_gold=2000,
        map_name="Green Haven.map",
        split="selection",
        seed=62001,
        seats=(
            SeatAssignment(slot=2, team=1, agent_id="SamurAI", corner=0),
            SeatAssignment(slot=3, team=2, agent_id="Sovereign", corner=1),
        ),
    )

    def _t1_with_extra(extra_slot_row: dict[str, object] | None = None, slot1_override=None):
        idle_s1: dict[str, object] = {
            "slot": 1,
            "team": 0,
            "human_entry": -1,
            "current_ai": 0,
            "alive": 0,
            "winning_team": 0,
            "lord_killed_by": 0,
            "goods": _eye_24_goods(0),
        }
        if slot1_override:
            idle_s1.update(slot1_override)
        players: list[dict[str, object]] = [
            idle_s1,
            {
                "slot": 2,
                "team": 1,
                "corner": 0,
                "human_entry": 1,
                "current_ai": 16,
                "goods": _eye_24_goods(2000),
            },
            {
                "slot": 3,
                "team": 2,
                "corner": 1,
                "human_entry": 1,
                "current_ai": 8,
                "goods": _eye_24_goods(2000),
            },
        ]
        if extra_slot_row is not None:
            players.append(extra_slot_row)
        return {
            "tick": 1,
            "map": "Green Haven",
            "seed": derive_logik_saat(spec.seed)["partie"],
            "ausgleich": 3,
            "freeze_learning": True,
            "cost": {"n": 2, "last": 300, "max": 300, "sum": 300},
            "view": 14,
            "seats_kept": 2,
            "players": players,
        }

    # Clean selbstspiel Tick-1 (unused slot 1 idle) PASSES!
    clean_t1 = verify_tick1_resources(
        _t1_with_extra(),
        expected_gold=2000,
        active_slots=[2, 3],
        expected_seed=spec.seed,
    )
    assert clean_t1.ok is True, clean_t1.errors

    # Extra active participant present ONLY at Tick 1 MUST FAIL CLOSED!
    bad_rows: list[dict[str, object]] = [
        {"slot": 4, "team": 3, "human_entry": -1, "current_ai": 4, "alive": 0, "winning_team": 0},
        {"slot": 4, "team": 0, "human_entry": 1, "current_ai": 0, "alive": 0, "winning_team": 0},
        {"slot": 4, "team": 0, "human_entry": -1, "current_ai": 0, "alive": 1, "winning_team": 0},
        {"slot": 4, "team": 0, "human_entry": -1, "current_ai": 0, "alive": 0, "winning_team": 1},
        {"slot": 4, "team": 0, "human_entry": -1, "current_ai": 0, "lord_killed_by": 2},
        {"slot": 4, "team": 0, "human_entry": True, "current_ai": 0},
        {"slot": 4, "team": 0, "human_entry": -1, "current_ai": False},
        {"slot": 4, "team": 0, "alive": 2},
        {"slot": 4, "team": 0, "lord_killed_by": -1},
    ]
    clean_term = {
        "tick": 12000,
        "map": "Green Haven",
        "seed": derive_logik_saat(spec.seed)["partie"],
        "game_over": 1,
        "cost": {"n": 1000, "last": 300, "max": 400, "sum": 30000},
        "view": 14,
        "seats_kept": 2,
        "players": [
            {
                "slot": 1,
                "team": 0,
                "human_entry": -1,
                "current_ai": 0,
                "alive": 0,
                "winning_team": 0,
                "lord_killed_by": 0,
            },
            {
                "slot": 2,
                "team": 1,
                "human_entry": 1,
                "current_ai": 16,
                "alive": 1,
                "winning_team": 1,
                "lord_killed_by": 0,
            },
            {
                "slot": 3,
                "team": 2,
                "human_entry": 1,
                "current_ai": 8,
                "alive": 0,
                "winning_team": 0,
                "lord_killed_by": 2,
            },
        ],
    }
    for bad in bad_rows:
        res_bad = verify_tick1_resources(
            _t1_with_extra(bad),
            expected_gold=2000,
            active_slots=[2, 3],
            expected_seed=spec.seed,
        )
        assert res_bad.ok is False, bad
        out = match_outcome_from_live_artifacts(spec, res_bad, clean_term)
        assert out.status == "crash" and out.is_scoreable is False, bad

    # Active human on unscheduled slot 1 at Tick 1 MUST FAIL CLOSED!
    res_s1_human = verify_tick1_resources(
        _t1_with_extra(slot1_override={"human_entry": 1}),
        expected_gold=2000,
        active_slots=[2, 3],
        expected_seed=spec.seed,
    )
    assert res_s1_human.ok is False
    assert any("unexpected_active_unscheduled_slot_1" in e for e in res_s1_human.errors)


def test_wave62_seat_ownership_controller_readiness_and_mocked_league_batch(tmp_path, monkeypatch):
    """Wave 6.2 Fix 2: Seat ownership (`human_entry != -1`), controller readiness (`seats.txt` +
    `selfaware_engine_config.json` + live `ai_proc`), `p95=None` + `look_count` telemetry,
    CLI default `--max-matches 16`, and end-to-end mocked `run_live_league_batch` verification."""
    import subprocess as sp_mod
    import sys as sys_mod
    import time as time_mod
    from types import ModuleType

    from tools.league import live_batch

    # 1. verify_league_seat_ownership direct checks
    ok_own, errs_own = live_batch.verify_league_seat_ownership(
        {
            "players": [
                {"slot": 1, "human_entry": -1},  # unscheduled unused slot -> ignored
                {"slot": 2, "human_entry": 1},
                {"slot": 3, "human_entry": 1},
            ]
        },
        [2, 3],
    )
    assert ok_own is True and errs_own == ()

    for bad_snap in (
        {"players": [{"slot": 2, "human_entry": -1}, {"slot": 3, "human_entry": 1}]},
        {"players": [{"slot": 2, "human_entry": 1}, {"slot": 3, "human_entry": -1}]},
        {"players": [{"slot": 2, "human_entry": True}, {"slot": 3, "human_entry": 1}]},
        {"players": [{"slot": 2, "human_entry": "1"}, {"slot": 3, "human_entry": 1}]},
        {"players": [{"slot": 2}, {"slot": 3, "human_entry": 1}]},
        {"players": [{"slot": 2, "human_entry": 1}]},  # missing slot 3
    ):
        ok_b, errs_b = live_batch.verify_league_seat_ownership(bad_snap, [2, 3])
        assert ok_b is False and errs_b, bad_snap

    # audit_observed_provenance enforces seat ownership when require_human_controlled_slots set
    aud_native = live_batch.audit_observed_provenance(
        {"tick": 1, "players": [{"slot": 2, "human_entry": -1}, {"slot": 3, "human_entry": -1}]},
        require_human_controlled_slots=[2, 3],
    )
    assert aud_native.ok is False and aud_native.seat_ownership_ok is False
    assert any("seat_ownership_native_ai_slot:2" in e for e in aud_native.errors)

    # 2. verify_controller_readiness direct checks
    bridge_chk = tmp_path / "bridge_chk"
    bridge_chk.mkdir()

    class _AliveProc:
        def __init__(self, rc=None):
            self._rc = rc

        def poll(self):
            return self._rc

    # Missing seats.txt & engine config -> fail closed
    r_ok, r_errs = live_batch.verify_controller_readiness(
        bridge_chk, ai_proc=_AliveProc(None), scheduled_slots=[2, 3], scheduled_ai_ids=[16, 8]
    )
    assert r_ok is False
    assert "missing_seats_txt" in r_errs and "missing_engine_config" in r_errs

    # Only *:16 in seats.txt does NOT cover Sovereign (ai_id=8)!
    (bridge_chk / "seats.txt").write_text("*:16\n", encoding="ascii")
    (bridge_chk / "selfaware_engine_config.json").write_text(
        json.dumps({"fairness_mode": "fair_vs_shc_ai"}), encoding="utf-8"
    )
    r_partial, r_partial_errs = live_batch.verify_controller_readiness(
        bridge_chk, ai_proc=_AliveProc(None), scheduled_slots=[2, 3], scheduled_ai_ids=[16, 8]
    )
    assert r_partial is False
    assert any("seats_txt_uncovered_seat:slot=3,ai=8" in e for e in r_partial_errs)

    # Full AI coverage (*:8 *:16) or explicit slot coverage (2:* 3:*) passes when ai_proc alive
    (bridge_chk / "seats.txt").write_text("*:8 *:16\n", encoding="ascii")
    r_full, r_full_errs = live_batch.verify_controller_readiness(
        bridge_chk, ai_proc=_AliveProc(None), scheduled_slots=[2, 3], scheduled_ai_ids=[16, 8]
    )
    assert r_full is True and r_full_errs == ()

    # Dead ai_proc fails closed even with valid seats.txt & engine config!
    r_dead, r_dead_errs = live_batch.verify_controller_readiness(
        bridge_chk, ai_proc=_AliveProc(1), scheduled_slots=[2, 3], scheduled_ai_ids=[16, 8]
    )
    assert r_dead is False and any("ai_process_not_running" in e for e in r_dead_errs)

    # 3. Default --max-matches on league CLI is 16 (8 complete 2-leg 1v1 blocks)
    assert live_batch.DEFAULT_LEAGUE_MAX_MATCHES == 16

    # 4. End-to-end mocked run_live_league_batch reproducing Astra P0 scenarios + clean happy path
    def _eye_24_goods(gold: int = 2000) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    def _run_mocked_batch(
        case_name: str,
        *,
        create_seats_and_cfg: bool,
        human_entry_val: int,
        emit_lagebild_looks: bool,
    ) -> tuple[dict[str, object], Path]:
        case_root = tmp_path / case_name
        inst_dir = case_root / "inst"
        bridge_dir = inst_dir / "ucp" / "villagestudio"
        bridge_dir.mkdir(parents=True)
        out_dir = case_root / "out"
        permit = case_root / "permit.json"
        permit.write_text(json.dumps({"remaining": 5, "verbraucht": False}), encoding="utf-8")

        match_state: dict[str, object] = {"snaps": [], "idx": 0}

        class _FakeChannel:
            def freigeben(self):
                pass

        fake_shc = ModuleType("selfaware.game.ucp.shc")
        fake_shc.HAUPTMENUE = 1
        fake_shc.LOBBY = 2
        fake_shc.share_channel = lambda: _FakeChannel()
        fake_shc.zustand = lambda: {"ansicht": 1}
        fake_shc.menue = lambda: None
        fake_shc.until_screen = lambda _scr: None
        fake_shc.lesen = lambda _addrs: {live_batch.ADDR_AUSGLEICH: 3}

        def _fake_senden(cmds):
            for cmd in cmds:
                if isinstance(cmd, dict) and cmd.get("eigenesGefecht"):
                    partie_seed = int(cmd["saat"]["partie"])
                    kis = list(cmd["kis"])
                    teams = list(cmd["teams"])
                    # Leg-distinct ticks so observation_digest differs cleanly between legs
                    leg_no = int(match_state.get("leg_no", 0))
                    match_state["leg_no"] = leg_no + 1
                    term_tick = 12000 + leg_no * 500
                    t1_snap = {
                        "tick": 1,
                        "view": 14,
                        "map": "Green Haven",
                        "seed": partie_seed,
                        "game_over": 0,
                        "cost": {"n": 2, "last": 200, "max": 250, "sum": 400},
                        "seats_kept": 2 if human_entry_val != -1 else 0,
                        "players": [
                            {
                                "slot": 1,
                                "team": 0,
                                "human_entry": -1,
                                "current_ai": 0,
                                "alive": 0,
                                "winning_team": 0,
                                "lord_killed_by": 0,
                                "goods": _eye_24_goods(0),
                            },
                            {
                                "slot": 2,
                                "team": teams[0],
                                "corner": 0,
                                "human_entry": human_entry_val,
                                "current_ai": kis[0],
                                "goods": _eye_24_goods(2000),
                            },
                            {
                                "slot": 3,
                                "team": teams[1],
                                "corner": 1,
                                "human_entry": human_entry_val,
                                "current_ai": kis[1],
                                "goods": _eye_24_goods(2000),
                            },
                        ],
                    }
                    term_snap = {
                        "tick": term_tick,
                        "view": 14,
                        "map": "Green Haven",
                        "seed": partie_seed,
                        "game_over": 1,
                        "cost": {"n": 500, "last": 210, "max": 350, "sum": 90000},
                        "seats_kept": 2 if human_entry_val != -1 else 0,
                        "players": [
                            {
                                "slot": 1,
                                "team": 0,
                                "human_entry": -1,
                                "current_ai": 0,
                                "alive": 0,
                                "winning_team": 0,
                                "lord_killed_by": 0,
                            },
                            {
                                "slot": 2,
                                "team": teams[0],
                                "human_entry": human_entry_val,
                                "current_ai": kis[0],
                                "alive": 1 if leg_no == 0 else 0,
                                "winning_team": 1 if leg_no == 0 else 0,
                                "lord_killed_by": 0 if leg_no == 0 else 3,
                                "troops_killed": 40 + leg_no * 5,
                            },
                            {
                                "slot": 3,
                                "team": teams[1],
                                "human_entry": human_entry_val,
                                "current_ai": kis[1],
                                "alive": 0 if leg_no == 0 else 1,
                                "winning_team": 0 if leg_no == 0 else 1,
                                "lord_killed_by": 2 if leg_no == 0 else 0,
                                "troops_killed": 15 + leg_no * 7,
                            },
                        ],
                    }
                    match_state["snaps"] = [t1_snap, term_snap]
                    match_state["idx"] = 0
                    match_state["looks_written"] = False
                    (bridge_dir / "eye.json").write_text(json.dumps(t1_snap), encoding="utf-8")

        fake_shc.senden = _fake_senden

        class _FakeProc:
            def __init__(self, pid: int):
                self.pid = pid
                self._rc: int | None = None

            def poll(self):
                return self._rc

            def wait(self, timeout=None):
                self._rc = 0
                return 0

            def terminate(self):
                self._rc = 0

            def kill(self):
                self._rc = -9

        def _fake_popen(cmd, **_kwargs):
            cmd_str = " ".join(str(x) for x in cmd)
            if "Stronghold Crusader.exe" in cmd_str:
                (inst_dir / "ucp3.log").write_text(
                    "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
                )
                if create_seats_and_cfg:
                    (bridge_dir / "selfaware_engine_config.json").write_text(
                        json.dumps({"fairness_mode": "fair_vs_shc_ai", "personalities": {}}),
                        encoding="utf-8",
                    )
                return _FakeProc(1001)
            if create_seats_and_cfg:
                (bridge_dir / "seats.txt").write_text("*:4 *:5 *:8 *:12 *:16\n", encoding="ascii")
            return _FakeProc(1002)

        orig_read_eye = live_batch._read_eye_safe

        def _step_read_eye(path: Path):
            snaps = match_state.get("snaps") or []
            idx = int(match_state.get("idx", 0))
            if snaps and idx < len(snaps):
                if emit_lagebild_looks and not match_state.get("looks_written"):
                    match_state["looks_written"] = True
                    lines = []
                    for tick_val in range(1, 24001, 100):
                        lines.append(
                            f"LAGEBILD Tick {tick_val}: Spieler 2, 10 Einheiten, 5 Gebaeude, 0 Bodenfeuer\n"
                        )
                        lines.append(
                            f"LAGEBILD Tick {tick_val}: Spieler 3, 10 Einheiten, 5 Gebaeude, 0 Bodenfeuer\n"
                        )
                    with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                        lf.writelines(lines)
                match_state["idx"] = idx + 1
                return snaps[idx]
            return orig_read_eye(path)

        with monkeypatch.context() as mp:
            clean_prov = {
                "git_head": "e" * 40,
                "git_dirty": False,
                "code_hash": "e" * 40,
                "dirty_files": [],
            }
            mp.setattr(live_batch, "collect_code_provenance", lambda _r=None: clean_prov)
            mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
            mp.setattr(
                live_batch,
                "run_batch_preflight",
                lambda *_a, **_k: {
                    "ok": True,
                    "errors": (),
                    "warnings": (),
                    "observed_ausgleich": 3,
                    "observed_freeze_learning": True,
                    "observed_balance_mode": "vanilla",
                    "artifact_hashes": {"logik.lua": "mock_hash", "eye.lua": "mock_hash"},
                },
            )
            mp.setattr(live_batch, "_place_pid_window_async", lambda *_a, **_k: None)
            mp.setattr(live_batch, "_read_eye_safe", _step_read_eye)
            mp.setattr(sp_mod, "Popen", _fake_popen)
            mp.setattr(time_mod, "sleep", lambda _s: None)
            pkg_ucp = sys_mod.modules.get("selfaware.game.ucp")
            mp.setitem(sys_mod.modules, "selfaware.game.ucp.shc", fake_shc)
            if pkg_ucp is not None:
                mp.setattr(pkg_ucp, "shc", fake_shc, raising=False)
            summary = live_batch.run_live_league_batch(
                instance="hillclimb-vanilla",
                out_dir=out_dir,
                modes=("1v1",),
                max_matches=2,
                max_ticks=24000,
                permit_path=permit,
            )
        return summary, out_dir / "outcomes.jsonl"

    # (a) Astra P0-1a: missing seats.txt & engine config -> ZERO scoreable outcomes!
    sum_no_ctrl, led_no_ctrl = _run_mocked_batch(
        "no_ctrl", create_seats_and_cfg=False, human_entry_val=-1, emit_lagebild_looks=False
    )
    assert sum_no_ctrl["complete_blocks"] == 0 and sum_no_ctrl["ratings"] == {}
    rows_no_ctrl = [
        json.loads(ln) for ln in led_no_ctrl.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    assert len(rows_no_ctrl) == 2
    assert all(r["controller_ready"] is False for r in rows_no_ctrl)
    assert all(r["termination"] == "crash" and r["status"] == "crash" for r in rows_no_ctrl)
    assert all(r["p95_ticks_per_look"] is None and r["look_count"] == 0 for r in rows_no_ctrl)
    out_nc, qual_nc = live_batch._load_outcomes_from_jsonl(led_no_ctrl)
    re_nc = live_batch.compute_governed_ratings(
        out_nc, quality_by_match_id=qual_nc, require_p95=True, anchor_agent="SamurAI"
    )
    assert re_nc["complete_blocks"] == 0 and re_nc["ratings"] == {}

    # (b) Astra P0-1b: controller ready, but native AI (human_entry=-1) on scheduled seats -> REJECTED!
    sum_native, led_native = _run_mocked_batch(
        "native_ai", create_seats_and_cfg=True, human_entry_val=-1, emit_lagebild_looks=True
    )
    assert sum_native["complete_blocks"] == 0 and sum_native["corrupted_blocks"] == 1
    rows_native = [
        json.loads(ln) for ln in led_native.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    assert all(r["seat_ownership_ok"] is False for r in rows_native)
    assert all(r["provenance_audit_ok"] is False for r in rows_native)
    assert all(r["termination"] == "crash" and r["status"] == "invalid" for r in rows_native)
    out_nat, qual_nat = live_batch._load_outcomes_from_jsonl(led_native)
    re_nat = live_batch.compute_governed_ratings(
        out_nat, quality_by_match_id=qual_nat, require_p95=True, anchor_agent="SamurAI"
    )
    assert re_nat["complete_blocks"] == 0 and re_nat["corrupted_blocks"] == 1

    # (c) Zero AI activity (no LAGEBILD looks -> p95=None, look_count=0, ai_entered=False) -> EXCLUDED!
    sum_no_looks, led_no_looks = _run_mocked_batch(
        "no_looks", create_seats_and_cfg=True, human_entry_val=1, emit_lagebild_looks=False
    )
    assert sum_no_looks["complete_blocks"] == 0 and sum_no_looks["quality_excluded_blocks"] == 1
    rows_nl = [
        json.loads(ln) for ln in led_no_looks.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    assert all(
        r["p95_ticks_per_look"] is None and r["look_count"] == 0 and r["ai_entered"] is False
        for r in rows_nl
    )
    out_nl, qual_nl = live_batch._load_outcomes_from_jsonl(led_no_looks)
    re_nl = live_batch.compute_governed_ratings(
        out_nl, quality_by_match_id=qual_nl, require_p95=True, anchor_agent="SamurAI"
    )
    assert re_nl["complete_blocks"] == 0 and re_nl["quality_excluded_blocks"] == 1

    # (d) Clean governed 2-leg block passes BOTH in-memory AND after ledger reload!
    sum_clean, led_clean = _run_mocked_batch(
        "clean_live", create_seats_and_cfg=True, human_entry_val=1, emit_lagebild_looks=True
    )
    assert sum_clean["complete_blocks"] == 1
    assert sum_clean["corrupted_blocks"] == 0 and sum_clean["quality_excluded_blocks"] == 0
    assert "SamurAI" in sum_clean["ratings"] and "Sovereign" in sum_clean["ratings"]
    out_cl, qual_cl = live_batch._load_outcomes_from_jsonl(led_clean)
    re_cl = live_batch.compute_governed_ratings(
        out_cl, quality_by_match_id=qual_cl, require_p95=True, anchor_agent="SamurAI"
    )
    assert re_cl["complete_blocks"] == 1
    assert re_cl["ratings"] == sum_clean["ratings"]


def test_wave62_quality_gate_and_ai_log_errors_halts():
    """Wave 6.2 Fix 3 (Opus Blocker #2 + Astra P1): Expanded error/HALT log detection and
    fail-closed quality gate rejecting `p95=None`, `p95=0.0`, `look_count=0`, `HALT`,
    `ai_entered=False`, `controller_ready=False`, and `ging nicht` / `IndexError`."""
    from tools.league import live_batch

    # 1. Expanded AI log error & HALT detector
    sample_log = "\n".join(
        [
            "Takt 100: Sie baut nicht, weil Holz fehlt.",  # normal German line -> 0
            "Takt 200: Ihr Bergfried hält stand.",  # normal German line -> 0
            "Takt 1200: Ihr Raubzug ging nicht (IndexError: list index out of range).",  # error!
            "Das ging nicht beim Bau.",  # error!
            "Traceback (most recent call last):",  # error!
            "KeyError: 0",  # error!
            "Takt 1500: HALT. Ein Befehl ging ohne SamurAIs Absender ins Spiel.",  # halt!
            "HALT aus der Aufzeichnung: stop.",  # halt!
            "AI hält an wegen not_stamped",  # halt!
        ]
    )
    errs, halts = live_batch.count_ai_log_errors_and_halts(sample_log)
    assert errs == 4
    assert halts == 3

    clean_errs, clean_halts = live_batch.count_ai_log_errors_and_halts(
        "Takt 50: Alles ruhig.\nTakt 100: Sie baut nicht.\n"
    )
    assert clean_errs == 0 and clean_halts == 0

    # 2. Fail-closed evaluate_match_quality checks
    assert "missing_p95" in live_batch.evaluate_match_quality("m1", {"p95_ticks_per_look": None})
    assert "missing_p95" in live_batch.evaluate_match_quality(
        "m1", {"p95_ticks_per_look": 0.0, "look_count": 0}
    )
    assert any(
        "insufficient_looks" in r
        for r in live_batch.evaluate_match_quality(
            "m1", {"p95_ticks_per_look": 0.0, "look_count": 0}
        )
    )
    assert any(
        "insufficient_looks=2<3" in r
        for r in live_batch.evaluate_match_quality(
            "m1", {"p95_ticks_per_look": 40.0, "look_count": 2, "final_tick": 1200}
        )
    )
    assert (
        live_batch.evaluate_match_quality(
            "m1", {"p95_ticks_per_look": 40.0, "look_count": 3, "final_tick": 1200}
        )
        == []
    )
    assert (
        live_batch.evaluate_match_quality(
            "m1", {"p95_ticks_per_look": 40.0, "look_count": 1, "final_tick": 300}
        )
        == []
    )
    assert "halt_count=1" in live_batch.evaluate_match_quality(
        "m1", {"p95_ticks_per_look": 40.0, "halt_count": 1}
    )
    assert "ai_not_entered" in live_batch.evaluate_match_quality(
        "m1", {"p95_ticks_per_look": 40.0, "ai_entered": False}
    )
    assert "controller_not_ready" in live_batch.evaluate_match_quality(
        "m1", {"p95_ticks_per_look": 40.0, "controller_ready": False}
    )
    assert "missing_p95" in live_batch.evaluate_match_quality("m1", {}, require_p95=True)


def test_wave62_ledger_roundtrip_provenance_and_replay_integrity(tmp_path):
    """Wave 6.2 Fix 4 (Astra P0 #2): Persisted `outcomes.jsonl` -> `_load_outcomes_from_jsonl` ->
    `compute_governed_ratings` rejects duplicate-observation blocks, failed `provenance_audit_ok`,
    failed `tick1_ok`, missing digests/`attempt_uid`, native-AI ownership, and non-live provenance
    identically to in-memory, while accepting clean complete governed blocks."""
    from tools.league import live_batch

    specs = live_batch.build_league_schedule("vanilla", modes=("1v1",))[:2]

    def _clean_row(sp, idx: int, **overrides) -> dict[str, object]:
        row: dict[str, object] = {
            "match_id": sp.match_id,
            "block_id": sp.block_id,
            "parent_block_id": sp.effective_parent_block_id,
            "mode": sp.mode,
            "balance_mode": sp.balance,
            "map": sp.map_name,
            "split": sp.split,
            "gold": sp.start_gold,
            "seed": sp.seed,
            "final_tick": 12000 + idx * 400,
            "game_over": 1,
            "termination": "completed",
            "status": "completed",
            "freeze_learning": True,
            "synthetic": False,
            "teams": [[sp.seats[0].agent_id], [sp.seats[1].agent_id]],
            "ranks": [1, 2] if idx == 0 else [2, 1],
            "provenance": "live",
            "provenance_audit_ok": True,
            "provenance_audit_errors": [],
            "tick1_ok": True,
            "unverified": False,
            "observation_digest": f"obs-digest-{idx:04d}",
            "tick1_observation_digest": f"t1-obs-digest-{idx:04d}",
            "artifact_digest": f"art-digest-{idx:04d}",
            "match_uid": sp.match_id,
            "attempt_uid": f"{sp.match_id}:att{idx}",
            "roster_signature": [sp.seats[0].agent_id, sp.seats[1].agent_id],
            "seat_assignments": [
                {"slot": s.slot, "corner": s.corner, "team": s.team, "agent_id": s.agent_id}
                for s in sp.seats
            ],
            "ai_entered": True,
            "controller_ready": True,
            "seat_ownership_ok": True,
            "look_count": 12,
            "p95_ticks_per_look": 42.0,
            "max_look_gap_ticks": 400,
            "max_blind_share": 0.05,
            "per_seat_ai_entered": {str(s.slot): True for s in sp.seats},
            "per_seat_looks": {str(s.slot): 12 for s in sp.seats},
            "per_seat_p95": {str(s.slot): 42.0 for s in sp.seats},
            "per_seat_max_gap": {str(s.slot): 400 for s in sp.seats},
            "halt_count": 0,
            "new_ai_run_errors": 0,
            "new_ucp3_err_fatl": 0,
        }
        row.update(overrides)
        row.setdefault("row_digest", live_batch.compute_ledger_row_digest(row))
        return row

    def _rate_rows(name: str, rows: list[dict[str, object]]) -> dict[str, object]:
        p = tmp_path / f"{name}.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        outs, qual = live_batch._load_outcomes_from_jsonl(p)
        return live_batch.compute_governed_ratings(
            outs,
            expected_schedule=specs,
            quality_by_match_id=qual,
            require_p95=True,
            anchor_agent="SamurAI",
            n_resamples=50,
        )

    # 1. Clean complete governed block passes after ledger reload!
    clean_gov = _rate_rows("clean", [_clean_row(specs[0], 0), _clean_row(specs[1], 1)])
    assert clean_gov["complete_blocks"] == 1
    assert clean_gov["corrupted_blocks"] == 0
    assert "SamurAI" in clean_gov["ratings"] and "Sovereign" in clean_gov["ratings"]

    # 2. Astra P0-2: duplicate `observation_digest` across legs REJECTED after ledger reload!
    dup_gov = _rate_rows(
        "dup_obs",
        [
            _clean_row(specs[0], 0, observation_digest="deadbeef" * 8),
            _clean_row(specs[1], 1, observation_digest="deadbeef" * 8),
        ],
    )
    assert dup_gov["complete_blocks"] == 0 and dup_gov["corrupted_blocks"] == 1

    # 3. Every integrity/provenance/ownership tampering case MUST FAIL CLOSED on reload!
    bad_variants = [
        ("missing_prov", {"provenance": None}),
        ("sim_prov", {"provenance": "simulated"}),
        ("audit_false", {"provenance_audit_ok": False}),
        ("tick1_false", {"tick1_ok": False}),
        ("unverified_true", {"unverified": True}),
        ("native_owner", {"seat_ownership_ok": False}),
        ("ctrl_false", {"controller_ready": False}),
        ("no_obs_digest", {"observation_digest": ""}),
        ("no_art_digest", {"artifact_digest": None}),
        ("no_attempt_uid", {"attempt_uid": ""}),
    ]
    for tag, bad_override in bad_variants:
        for base_status in ("completed", "tick_cap"):
            base_extra = (
                {"termination": "tick_cap", "game_over": 0, "ranks": [1, 1]}
                if base_status == "tick_cap"
                else {"termination": "completed", "game_over": 1}
            )
            gov = _rate_rows(
                f"bad_{tag}_{base_status}",
                [
                    _clean_row(specs[0], 0, status=base_status, **base_extra, **bad_override),
                    _clean_row(specs[1], 1),
                ],
            )
            assert gov["complete_blocks"] == 0 and gov["corrupted_blocks"] == 1, (
                tag,
                base_status,
                gov,
            )


def test_wave62_siege_acceptance_partitioned_seat_and_mandatory_log_evidence(tmp_path):
    """Wave 6.2 Fix 5 (Astra P1 + Opus Issue): `verify_siege_acceptance` strictly partitions by
    match identity (no cross-match stitching!), never credits enemy Wolf catapults when `--seat`
    is omitted, auto-discovers sibling AI/UCP logs & ledgers, and fails closed when zero error
    evidence exists."""
    import gzip

    from tools.league import live_batch

    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]

    def _write_gz(path: Path, rows: list[dict[str, object]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for r in rows:
                handle.write(json.dumps(r) + "\n")

    # 1. Astra P1: Combining two separate single-snapshot matches MUST NOT stitch metrics!
    stitch_root = tmp_path / "stitch_case"
    stitch_dir = stitch_root / "match_records"
    _write_gz(stitch_dir / "match_a.jsonl.gz", [{"kind": "header", "match": "uid-a", "seat": 1}])
    _write_gz(
        stitch_dir / "match_a.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [10, 1, 39, 100, 100, 10000, 1, 20],
                        [11, 1, 61, 105, 105, 10000, 6, 0],
                    ],
                },
                "buildings": {
                    "columns": b_cols,
                    "rows": [[50, 2, 77, 140, 140, 1200, 5001]],
                },
            }
        ],
    )
    _write_gz(stitch_dir / "match_b.jsonl.gz", [{"kind": "header", "match": "uid-b", "seat": 1}])
    _write_gz(
        stitch_dir / "match_b.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 3500,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [10, 1, 39, 271, 100, 10000, 2, 11],
                        [11, 1, 61, 105, 105, 10000, 2, 0],
                    ],
                },
                "buildings": {
                    "columns": b_cols,
                    "rows": [[50, 2, 77, 140, 140, 400, 5001]],
                },
            }
        ],
    )
    (stitch_root / "ai_run_clean.log").write_text("Takt 100: Alles gut.\n", encoding="utf-8")
    rep_stitch = live_batch.verify_siege_acceptance(stitch_dir)
    assert rep_stitch["passed"] is False
    assert rep_stitch["checks"]["catapult_displaced"] is False
    assert rep_stitch["checks"]["catapult_spent_ammo"] is False
    assert rep_stitch["checks"]["enemy_fortification_damaged"] is False
    assert rep_stitch["checks"]["tower_ballista_manned_and_persisted"] is False
    assert rep_stitch["metrics"]["max_catapult_displacement"] == 0
    assert rep_stitch["metrics"]["total_catapult_ammo_spent"] == 0
    assert rep_stitch["metrics"]["max_ballista_persist_ticks"] == 0
    assert set(rep_stitch["matches"].keys()) == {"uid-a", "uid-b"}

    # 2. Never credit enemy Wolf catapults when --seat is omitted (infer from header["seat"])!
    wolf_root = tmp_path / "wolf_case"
    wolf_dir = wolf_root / "match_records"
    _write_gz(wolf_dir / "gauntlet_1.jsonl.gz", [{"kind": "header", "match": "g-1", "seat": 1}])
    _write_gz(
        wolf_dir / "gauntlet_1.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {
                    "columns": u_cols,
                    "rows": [[99, 2, 39, 50, 50, 10000, 1, 20]],  # Enemy Wolf catapult (owner=2)!
                },
                "buildings": {"columns": b_cols, "rows": []},
            },
            {
                "kind": "snapshot",
                "tick": 2500,
                "units": {
                    "columns": u_cols,
                    "rows": [[99, 2, 39, 95, 50, 10000, 2, 10]],  # Enemy Wolf moved 45 & fired 10!
                },
                "buildings": {"columns": b_cols, "rows": []},
            },
        ],
    )
    (wolf_root / "ai_run_SamurAI.log").write_text("Takt 100: Alles ruhig.\n", encoding="utf-8")
    rep_wolf = live_batch.verify_siege_acceptance(wolf_dir)
    assert rep_wolf["checks"]["catapult_displaced"] is False
    assert rep_wolf["checks"]["catapult_spent_ammo"] is False
    assert rep_wolf["metrics"]["max_catapult_displacement"] == 0
    assert rep_wolf["metrics"]["total_catapult_ammo_spent"] == 0

    # Missing header seat + seat=None fails closed (does not credit any catapults!)
    noseat_root = tmp_path / "noseat_case"
    noseat_dir = noseat_root / "match_records"
    _write_gz(
        noseat_dir / "orphan.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {"columns": u_cols, "rows": [[99, 2, 39, 50, 50, 10000, 1, 20]]},
                "buildings": {"columns": b_cols, "rows": []},
            },
            {
                "kind": "snapshot",
                "tick": 2500,
                "units": {"columns": u_cols, "rows": [[99, 2, 39, 95, 50, 10000, 2, 10]]},
                "buildings": {"columns": b_cols, "rows": []},
            },
        ],
    )
    (noseat_root / "ai_run.log").write_text("ok\n", encoding="utf-8")
    rep_noseat = live_batch.verify_siege_acceptance(noseat_dir)
    assert rep_noseat["passed"] is False
    assert rep_noseat["matches"]["orphan"]["seat_resolved"] is False
    assert rep_noseat["checks"]["catapult_displaced"] is False

    # 3. Auto-discovered sibling logs & mandatory error evidence (fail closed when no logs exist!)
    def _write_clean_single_match(root: Path) -> Path:
        mdir = root / "match_records"
        _write_gz(mdir / "m_ok.jsonl.gz", [{"kind": "header", "match": "ok-1", "seat": 1}])
        _write_gz(
            mdir / "m_ok.snapshots-1.jsonl.gz",
            [
                {
                    "kind": "snapshot",
                    "tick": 1000,
                    "units": {
                        "columns": u_cols,
                        "rows": [
                            [10, 1, 39, 100, 100, 10000, 1, 20],
                            [11, 1, 61, 105, 105, 10000, 6, 0],
                        ],
                    },
                    "buildings": {
                        "columns": b_cols,
                        "rows": [[50, 2, 77, 140, 140, 1200, 5001]],
                    },
                },
                {
                    "kind": "snapshot",
                    "tick": 2600,
                    "units": {
                        "columns": u_cols,
                        "rows": [
                            [10, 1, 39, 125, 110, 10000, 2, 14],
                            [11, 1, 61, 105, 105, 10000, 2, 0],
                        ],
                    },
                    "buildings": {
                        "columns": b_cols,
                        "rows": [[50, 2, 77, 140, 140, 500, 5001]],
                    },
                },
            ],
        )
        return mdir

    # (a) Zero log/outcome error evidence -> zero_errors MUST be False!
    no_ev_dir = _write_clean_single_match(tmp_path / "no_evidence_case")
    rep_no_ev = live_batch.verify_siege_acceptance(no_ev_dir)
    assert rep_no_ev["passed"] is False
    assert rep_no_ev["checks"]["zero_errors"] is False
    assert rep_no_ev["metrics"]["error_evidence_sources"] == 0

    # (b) Auto-discovered sibling log with "Ihr Raubzug ging nicht (IndexError...)" -> caught!
    err_root = tmp_path / "sibling_err_case"
    err_dir = _write_clean_single_match(err_root)
    (err_root / "ai_run_SamurAI.log").write_text(
        "Takt 1400: Ihr Raubzug ging nicht (IndexError: list index out of range).\n",
        encoding="utf-8",
    )
    rep_sib_err = live_batch.verify_siege_acceptance(err_dir)
    assert rep_sib_err["passed"] is False
    assert rep_sib_err["checks"]["zero_errors"] is False
    assert rep_sib_err["metrics"]["ai_errors"] == 1

    # (c) Auto-discovered sibling log with "KeyError: 0" -> caught!
    key_root = tmp_path / "sibling_keyerr_case"
    key_dir = _write_clean_single_match(key_root)
    (key_root / "ai_run_persistent.log").write_text("KeyError: 0\n", encoding="utf-8")
    rep_key_err = live_batch.verify_siege_acceptance(key_dir)
    assert rep_key_err["passed"] is False
    assert rep_key_err["checks"]["zero_errors"] is False
    assert rep_key_err["metrics"]["ai_errors"] == 1

    # (d) Auto-discovered clean sibling logs -> PASSES!
    ok_root = tmp_path / "sibling_clean_case"
    ok_dir = _write_clean_single_match(ok_root)
    (ok_root / "ai_run_SamurAI.log").write_text("Takt 100: Alles ruhig.\n", encoding="utf-8")
    (ok_root / "ucp3.log").write_text("INF|villagestudio aktiv\n", encoding="utf-8")
    rep_clean = live_batch.verify_siege_acceptance(ok_dir)
    assert rep_clean["passed"] is True, rep_clean
    assert rep_clean["checks"]["zero_errors"] is True
    assert rep_clean["metrics"]["error_evidence_sources"] == 2


def test_wave6_3_live_batch_graceful_stop_timeout_and_pre_menu_order():
    """Wave 6.3: `live_batch` uses >= 20s graceful stop timeout and signals `ai_proc` to close
    its gzip streams BEFORE `shc.menue()` tears down the live game bridge."""
    import inspect

    from tools.league import live_batch

    assert live_batch.DEFAULT_GRACEFUL_STOP_TIMEOUT_S >= 20.0
    league_src = inspect.getsource(live_batch.run_live_league_batch)
    league_fin = league_src[league_src.rindex("finally:") :]
    assert league_fin.index("graceful_stop_ai(") < league_fin.index("shc.menue()")

    gauntlet_src = inspect.getsource(live_batch.run_live_gauntlet_batch)
    gauntlet_fin = gauntlet_src[gauntlet_src.rindex("finally:") :]
    assert gauntlet_fin.index("stop_ai()") < gauntlet_fin.index("shc.menue()")


def test_wave64_astra_and_opus_full_governance_hardening(tmp_path, monkeypatch):
    """Wave 6.4 comprehensive regression suite covering ALL Astra P0/P1/P2 & Opus P1 findings:
    - Astra P0 #1 + Opus P1 #3: Omitting seat_ownership_ok/controller_ready/ai_entered/look_count/
      tick1_observation_digest, setting freeze_learning=False or synthetic=True, or duplicating
      tick1_observation_digest across legs ALL fail closed!
    - Astra P0 #2: Appending a malformed duplicate match_id row NEVER overwrites earlier quality
      evidence (ai_errors=7, halt_count=2, p95=999) and corrupts the parent block!
    - Astra P0 #3: Mutating a tick_cap draw into status='completed', ranks=[1,2] while keeping
      game_over=0/termination='tick_cap' (or mutating ranks with row_digest) fails closed!
    - Astra P1 #4: Direct worker_runner verify_tick1_resources & match_outcome_from_live_artifacts
      reject scheduled seats with human_entry=-1 at either endpoint!
    - Astra P1 #5: Shutdown-phase traceback injected during graceful_stop_ai flags the final match
      and excludes the block from final ratings.json & outcomes.jsonl!
    - Astra P1 #6: Cross-match siege stitching (Match A catapult/ammo/forts + Match B ballista)
      returns passed=False; cumulative ammo reload (10->2->12->0) totals 20!
    - Astra P1 #7: Empty AI log or `{}` outcomes row does NOT count as error evidence; UCP logs
      containing Traceback/KeyError/IndexError/ging nicht fail zero_errors; `*_outcomes.jsonl`
      auto-discovers custom outcome ledgers!
    - Astra P2: `_seats_text_covers_schedule` rejects `*` and `*:*` matching `eye.lua:416`!
    - Opus P1: Per-seat look/p95/max_look_gap/blind_share enforcement rejects a silent seat!"""
    import gzip
    import subprocess as sp_mod
    import sys as sys_mod
    import time as time_mod
    from types import ModuleType

    from tools.league import live_batch
    from tools.league.worker_runner import (
        match_outcome_from_live_artifacts,
        verify_tick1_resources,
    )

    # --- 1. Astra P2: seats.txt grammar matches eye.lua:416 (rejects '*' and '*:*') ---
    for bad_txt in ("*", "*:*", "0:4", "9:4", "2:0", "2:17", "*:0", "*:99"):
        ok_s, errs_s = live_batch._seats_text_covers_schedule(
            bad_txt, scheduled_slots=[2, 3], scheduled_ai_ids=[16, 8]
        )
        assert ok_s is False and errs_s, bad_txt
    ok_good, errs_good = live_batch._seats_text_covers_schedule(
        "*:16 3:8", scheduled_slots=[2, 3], scheduled_ai_ids=[16, 8]
    )
    assert ok_good is True and errs_good == ()

    # --- 2. Astra P0 #1, #2, #3 + Opus P1 #3: Fail-closed ledger reload & tamper protection ---
    specs = live_batch.build_league_schedule("vanilla", modes=("1v1",))[:2]

    def _base_tickcap_row(sp, idx: int) -> dict[str, object]:
        row: dict[str, object] = {
            "match_id": sp.match_id,
            "block_id": sp.block_id,
            "parent_block_id": sp.effective_parent_block_id,
            "mode": sp.mode,
            "balance_mode": sp.balance,
            "map": sp.map_name,
            "split": sp.split,
            "gold": sp.start_gold,
            "seed": sp.seed,
            "final_tick": 24000,
            "game_over": 0,
            "termination": "tick_cap",
            "status": "tick_cap",
            "teams": [[sp.seats[0].agent_id], [sp.seats[1].agent_id]],
            "ranks": [1, 1],
            "provenance": "live",
            "provenance_audit_ok": True,
            "provenance_audit_errors": [],
            "tick1_ok": True,
            "unverified": False,
            "synthetic": False,
            "freeze_learning": True,
            "ausgleich": 3,
            "observation_digest": f"obs-w64-{idx:04d}",
            "tick1_observation_digest": f"t1-w64-{idx:04d}",
            "artifact_digest": f"art-w64-{idx:04d}",
            "match_uid": sp.match_id,
            "attempt_uid": sp.attempt_id,
            "code_provenance": {
                "git_head": "a" * 40,
                "git_dirty": False,
                "code_hash": "a" * 40,
            },
            "roster_signature": [sp.seats[0].agent_id, sp.seats[1].agent_id],
            "seat_signature": [[s.slot, s.corner, s.team, s.agent_id] for s in sp.seats],
            "corner_signature": [[s.slot, s.corner] for s in sp.seats],
            "seat_assignments": [
                {"slot": s.slot, "corner": s.corner, "team": s.team, "agent_id": s.agent_id}
                for s in sp.seats
            ],
            "ai_entered": True,
            "controller_ready": True,
            "seat_ownership_ok": True,
            "look_count": 300,
            "p95_ticks_per_look": 78.0,
            "max_look_gap_ticks": 600,
            "max_blind_share": 0.08,
            "per_seat_ai_entered": {"2": True, "3": True},
            "per_seat_looks": {"2": 300, "3": 310},
            "per_seat_p95": {"2": 75.0, "3": 78.0},
            "per_seat_max_gap": {"2": 500, "3": 600},
            "halt_count": 0,
            "new_ai_run_errors": 0,
            "new_ucp3_err_fatl": 0,
        }
        row["row_digest"] = live_batch.compute_ledger_row_digest(row)
        return row

    def _rate(name: str, rows: list[dict[str, object]]) -> dict[str, object]:
        p = tmp_path / f"w64_{name}.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        outs, qual = live_batch._load_outcomes_from_jsonl(p)
        return live_batch.compute_governed_ratings(
            outs,
            expected_schedule=specs,
            quality_by_match_id=qual,
            require_p95=True,
            require_strict_governance=True,
            anchor_agent="SamurAI",
            n_resamples=30,
        )

    # Baseline clean block passes
    g_ok = _rate("ok", [_base_tickcap_row(specs[0], 0), _base_tickcap_row(specs[1], 1)])
    assert g_ok["complete_blocks"] == 1 and g_ok["corrupted_blocks"] == 0

    # Astra P0 #1 + Opus P1 #3: deleting ANY required key fails closed!
    for key_to_drop in (
        "seat_ownership_ok",
        "controller_ready",
        "ai_entered",
        "look_count",
        "tick1_observation_digest",
        "freeze_learning",
    ):
        r0 = _base_tickcap_row(specs[0], 0)
        r0.pop(key_to_drop)
        r0.pop("row_digest", None)
        g_drop = _rate(f"drop_{key_to_drop}", [r0, _base_tickcap_row(specs[1], 1)])
        assert g_drop["complete_blocks"] == 0, (key_to_drop, g_drop)

    # freeze_learning=False & synthetic=True fail closed!
    for tag, mut in (("unfrozen", {"freeze_learning": False}), ("synthetic", {"synthetic": True})):
        r0 = _base_tickcap_row(specs[0], 0)
        r0.update(mut)
        r0.pop("row_digest", None)
        g_m = _rate(tag, [r0, _base_tickcap_row(specs[1], 1)])
        assert g_m["complete_blocks"] == 0 and g_m["corrupted_blocks"] == 1, (tag, g_m)

    # Duplicate tick1_observation_digest across legs fails closed!
    r0_d = _base_tickcap_row(specs[0], 0)
    r1_d = _base_tickcap_row(specs[1], 1)
    r1_d["tick1_observation_digest"] = r0_d["tick1_observation_digest"]
    r1_d["row_digest"] = live_batch.compute_ledger_row_digest(r1_d)
    g_t1dup = _rate("dup_t1", [r0_d, r1_d])
    assert g_t1dup["complete_blocks"] == 0 and g_t1dup["corrupted_blocks"] == 1

    # Astra P0 #2: malformed duplicate row cannot overwrite ai_errors=7, halt_count=2, p95=999!
    r0_bad = _base_tickcap_row(specs[0], 0)
    r0_bad["new_ai_run_errors"] = 7
    r0_bad["halt_count"] = 2
    r0_bad["p95_ticks_per_look"] = 999.0
    malformed_dup = {"match_id": specs[0].match_id, "p95_ticks_per_look": 10.0}
    p_dup = tmp_path / "w64_dup_overwrite.jsonl"
    p_dup.write_text(
        "\n".join(json.dumps(x) for x in [r0_bad, malformed_dup, _base_tickcap_row(specs[1], 1)])
        + "\n",
        encoding="utf-8",
    )
    outs_dup, qual_dup = live_batch._load_outcomes_from_jsonl(p_dup)
    assert qual_dup[specs[0].match_id]["ai_errors"] == 7
    assert qual_dup[specs[0].match_id]["halt_count"] == 2
    assert qual_dup[specs[0].match_id]["p95_ticks_per_look"] == 999.0
    assert qual_dup[specs[0].match_id]["duplicate_match_id"] is True
    g_dup = live_batch.compute_governed_ratings(
        outs_dup,
        expected_schedule=specs,
        quality_by_match_id=qual_dup,
        require_p95=True,
        require_strict_governance=True,
        anchor_agent="SamurAI",
        n_resamples=30,
    )
    assert g_dup["complete_blocks"] == 0 and g_dup["corrupted_blocks"] == 1

    # Astra P0 #3: mutating tick_cap draw -> status="completed", ranks=[1, 2] fails closed
    # BOTH without row_digest (cross-field semantics) AND with row_digest!
    r0_tamp = _base_tickcap_row(specs[0], 0)
    r0_tamp["status"] = "completed"
    r0_tamp["ranks"] = [1, 2]
    r0_tamp.pop("row_digest", None)
    g_tamp_sem = _rate("tamp_sem", [r0_tamp, _base_tickcap_row(specs[1], 1)])
    assert g_tamp_sem["complete_blocks"] == 0 and g_tamp_sem["corrupted_blocks"] == 1

    r0_tamp_all = _base_tickcap_row(specs[0], 0)
    r0_tamp_all["status"] = "completed"
    r0_tamp_all["termination"] = "completed"
    r0_tamp_all["game_over"] = 1
    r0_tamp_all["ranks"] = [1, 2]
    # Keeps original row_digest -> fails row_digest verification!
    g_tamp_dig = _rate("tamp_dig", [r0_tamp_all, _base_tickcap_row(specs[1], 1)])
    assert g_tamp_dig["complete_blocks"] == 0 and g_tamp_dig["corrupted_blocks"] == 1

    # --- 3. Opus P1: Per-seat silent seat & max_look_gap / blind_share enforcement ---
    r0_silent = _base_tickcap_row(specs[0], 0)
    r0_silent["per_seat_ai_entered"] = {"2": True, "3": False}
    r0_silent["per_seat_looks"] = {"2": 300, "3": 0}
    r0_silent["per_seat_p95"] = {"2": 75.0, "3": None}
    g_silent = _rate("silent_seat", [r0_silent, _base_tickcap_row(specs[1], 1)])
    assert g_silent["complete_blocks"] == 0 and g_silent["quality_excluded_blocks"] == 1

    r0_stall = _base_tickcap_row(specs[0], 0)
    r0_stall["max_look_gap_ticks"] = 3001
    g_stall = _rate("stall_gap", [r0_stall, _base_tickcap_row(specs[1], 1)])
    assert g_stall["complete_blocks"] == 0 and g_stall["quality_excluded_blocks"] == 1

    r0_blind = _base_tickcap_row(specs[0], 0)
    r0_blind["max_blind_share"] = 0.65
    g_blind = _rate("blind_share", [r0_blind, _base_tickcap_row(specs[1], 1)])
    assert g_blind["complete_blocks"] == 0 and g_blind["quality_excluded_blocks"] == 1

    # --- 4. Astra P1 #4: Direct worker_runner rejects scheduled native-AI seats ---
    sp0 = specs[0]
    g24 = [0] * 24
    g24[0] = sp0.start_gold
    t1_native = {
        "tick": 1,
        "map": sp0.map_name,
        "seed": sp0.seed,
        "ausgleich": 3,
        "balance_mode": sp0.balance,
        "freeze_learning": True,
        "provenance": "live",
        "match_id": sp0.match_id,
        "match_uid": sp0.match_id,
        "attempt_uid": "att-native-1",
        "players": [
            {
                "slot": 2,
                "team": 1,
                "corner": 0,
                "gold": sp0.start_gold,
                "goods": list(g24),
                "current_ai": 16,
                "human_entry": -1,  # Native AI controlling scheduled seat 2!
            },
            {
                "slot": 3,
                "team": 2,
                "corner": 1,
                "gold": sp0.start_gold,
                "goods": list(g24),
                "current_ai": 8,
                "human_entry": 1,
            },
        ],
    }
    res_t1_nat = verify_tick1_resources(
        t1_native,
        expected_gold=sp0.start_gold,
        active_slots=[2, 3],
        expected_teams={2: 1, 3: 2},
        expected_map=sp0.map_name,
        expected_seed=sp0.seed,
    )
    assert res_t1_nat.ok is False
    assert any("native AI (human_entry=-1)" in e for e in res_t1_nat.errors)

    # Terminal native-AI scheduled seat rejected even when Tick-1 passed!
    t1_clean_snap = json.loads(json.dumps(t1_native))
    t1_clean_snap["players"][0]["human_entry"] = 1
    res_t1_ok = verify_tick1_resources(
        t1_clean_snap,
        expected_gold=sp0.start_gold,
        active_slots=[2, 3],
        expected_teams={2: 1, 3: 2},
        expected_map=sp0.map_name,
        expected_seed=sp0.seed,
    )
    assert res_t1_ok.ok is True
    term_native = {
        "tick": 14000,
        "game_over": True,
        "map": sp0.map_name,
        "seed": sp0.seed,
        "provenance": "live",
        "match_id": sp0.match_id,
        "match_uid": sp0.match_id,
        "attempt_uid": "att-native-1",
        "players": [
            {"slot": 2, "team": 1, "alive": 1, "winning_team": 1, "human_entry": 1},
            {"slot": 3, "team": 2, "alive": 0, "winning_team": 0, "human_entry": -1},
        ],
    }
    out_term_nat = match_outcome_from_live_artifacts(
        sp0, res_t1_ok, term_native, require_game_over=True
    )
    assert out_term_nat.status == "invalid"
    assert "terminal_scheduled_seat_native_ai_slot_3" in out_term_nat.metadata["failure_reason"]

    # --- 5. Astra P1 #6 & #7: Strict single-match siege acceptance, ammo reloads, & log evidence ---
    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]

    def _wgz(path: Path, recs: list[dict[str, object]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as gz:
            for r in recs:
                gz.write(json.dumps(r) + "\n")

    # (a) Cross-match stitching (Match A catapult/ammo/forts + Match B ballista) -> passed=False!
    cm_root = tmp_path / "cross_match_stitch"
    cm_dir = cm_root / "match_records"
    _wgz(cm_dir / "ma.jsonl.gz", [{"kind": "header", "match": "ma", "seat": 1}])
    _wgz(
        cm_dir / "ma.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {"columns": u_cols, "rows": [[10, 1, 39, 100, 100, 10000, 1, 10]]},
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 1200, 5001]]},
            },
            {
                "kind": "snapshot",
                "tick": 2000,
                "units": {"columns": u_cols, "rows": [[10, 1, 39, 140, 100, 10000, 2, 2]]},
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 600, 5001]]},
            },
            {
                "kind": "snapshot",
                "tick": 2500,
                "units": {"columns": u_cols, "rows": [[10, 1, 39, 140, 100, 10000, 2, 12]]},
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 600, 5001]]},
            },
            {
                "kind": "snapshot",
                "tick": 3000,
                "units": {"columns": u_cols, "rows": [[10, 1, 39, 140, 100, 10000, 2, 0]]},
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 300, 5001]]},
            },
        ],
    )
    _wgz(cm_dir / "mb.jsonl.gz", [{"kind": "header", "match": "mb", "seat": 1}])
    _wgz(
        cm_dir / "mb.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {"columns": u_cols, "rows": [[11, 1, 61, 105, 105, 10000, 2, 0]]},
                "buildings": {"columns": b_cols, "rows": []},
            },
            {
                "kind": "snapshot",
                "tick": 3000,
                "units": {"columns": u_cols, "rows": [[11, 1, 61, 105, 105, 10000, 2, 0]]},
                "buildings": {"columns": b_cols, "rows": []},
            },
        ],
    )
    (cm_root / "ai_run.log").write_text("Takt 100: Alles gut.\n", encoding="utf-8")
    rep_cm = live_batch.verify_siege_acceptance(cm_dir)
    assert rep_cm["single_match_all_siege_passed"] is False
    assert rep_cm["passed"] is False
    # Reload ammo tally (10->2 = 8, reload->12, 12->0 = 12) => 20 boulders total!
    assert rep_cm["matches"]["ma"]["metrics"]["total_catapult_ammo_spent"] == 20

    # (b) Empty AI log & empty `{}` ledger do NOT count as evidence; UCP Traceback caught;
    #     custom `custom_outcomes.jsonl` auto-discovered!
    ev_root = tmp_path / "empty_evidence"
    ev_dir = ev_root / "match_records"
    _wgz(ev_dir / "m1.jsonl.gz", [{"kind": "header", "match": "m1", "seat": 1}])
    _wgz(
        ev_dir / "m1.snapshots-1.jsonl.gz",
        [
            {
                "kind": "snapshot",
                "tick": 1000,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [10, 1, 39, 100, 100, 10000, 1, 10],
                        [11, 1, 61, 105, 105, 10000, 2, 0],
                    ],
                },
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 1200, 5001]]},
            },
            {
                "kind": "snapshot",
                "tick": 2500,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [10, 1, 39, 130, 100, 10000, 2, 4],
                        [11, 1, 61, 105, 105, 10000, 2, 0],
                    ],
                },
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 600, 5001]]},
            },
        ],
    )
    (ev_root / "ai_run.log").write_text("   \n", encoding="utf-8")
    (ev_root / "custom_outcomes.jsonl").write_text("{}\n", encoding="utf-8")
    rep_empty = live_batch.verify_siege_acceptance(ev_dir)
    assert rep_empty["metrics"]["error_evidence_sources"] == 0
    assert rep_empty["checks"]["zero_errors"] is False
    assert rep_empty["passed"] is False

    # Adding a custom `*_outcomes.jsonl` row with an error fails closed!
    (ev_root / "custom_outcomes.jsonl").write_text(
        json.dumps({"match_id": "m1", "new_ai_run_errors": 1}) + "\n", encoding="utf-8"
    )
    rep_cust = live_batch.verify_siege_acceptance(ev_dir)
    assert rep_cust["metrics"]["error_evidence_sources"] == 1
    assert rep_cust["metrics"]["ai_errors"] == 1
    assert rep_cust["passed"] is False

    # Clean custom outcome + UCP log containing Traceback/KeyError/ging nicht fails closed!
    (ev_root / "custom_outcomes.jsonl").write_text(
        json.dumps({"match_id": "m1", "new_ai_run_errors": 0}) + "\n", encoding="utf-8"
    )
    for bad_ucp_line in (
        "Traceback (most recent call last):\n",
        "KeyError: 0\n",
        "IndexError: list index out of range\n",
        "Takt 500: Ihr Raubzug ging nicht\n",
    ):
        (ev_root / "ucp3.log").write_text(bad_ucp_line, encoding="utf-8")
        rep_ucp = live_batch.verify_siege_acceptance(ev_dir)
        assert rep_ucp["checks"]["zero_errors"] is False and rep_ucp["passed"] is False, (
            bad_ucp_line,
            rep_ucp,
        )

    # --- 6. Astra P1 #5: Shutdown-phase traceback injected during graceful_stop_ai is caught! ---
    inst_dir = tmp_path / "inst_shutdown"
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    out_dir = tmp_path / "out_shutdown"
    permit = tmp_path / "permit_sd.json"
    permit.write_text(
        json.dumps(
            {
                "verbraucht": False,
                "remaining": 5,
                "instanzen": ["hillclimb-vanilla"],
                "karten": ["Green Haven"],
            }
        ),
        encoding="utf-8",
    )
    match_state: dict[str, object] = {"idx": 0, "snaps": []}

    class _FakeChan:
        def freigeben(self):
            pass

    fake_shc = ModuleType("selfaware.game.ucp.shc")
    fake_shc.HAUPTMENUE = 1
    fake_shc.LOBBY = 2
    fake_shc.kanal = lambda *a, **k: _FakeChan()
    fake_shc.share_channel = lambda *a, **k: _FakeChan()
    fake_shc.zustand = lambda: {"ansicht": 1}
    fake_shc.menue = lambda: None
    fake_shc.until_screen = lambda _s: None

    def _fake_senden(cmds):
        for c in cmds:
            if isinstance(c, dict) and c.get("eigenesGefecht"):
                seed_p = int(c["saat"]["partie"])
                kis_c = c["kis"]
                teams_c = c["teams"]
                match_state["idx"] = 0
                match_state["looks_written"] = False
                match_state["snaps"] = [
                    {
                        "view": 14,
                        "tick": 1,
                        "seed": seed_p,
                        "map": "Green Haven",
                        "game_over": 0,
                        "players": [
                            {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                            {
                                "slot": 2,
                                "team": teams_c[0],
                                "corner": 0,
                                "gold": 2000,
                                "goods": list(g24),
                                "current_ai": kis_c[0],
                                "human_entry": 1,
                                "alive": 1,
                                "lord_killed_by": 0,
                            },
                            {
                                "slot": 3,
                                "team": teams_c[1],
                                "corner": 1,
                                "gold": 2000,
                                "goods": list(g24),
                                "current_ai": kis_c[1],
                                "human_entry": 1,
                                "alive": 1,
                                "lord_killed_by": 0,
                            },
                        ],
                    },
                    {
                        "view": 14,
                        "tick": 24000,
                        "seed": seed_p,
                        "map": "Green Haven",
                        "game_over": 0,
                        "players": [
                            {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                            {
                                "slot": 2,
                                "team": teams_c[0],
                                "corner": 0,
                                "gold": 2000,
                                "goods": list(g24),
                                "current_ai": kis_c[0],
                                "human_entry": 1,
                                "alive": 1,
                                "lord_killed_by": 0,
                            },
                            {
                                "slot": 3,
                                "team": teams_c[1],
                                "corner": 1,
                                "gold": 2000,
                                "goods": list(g24),
                                "current_ai": kis_c[1],
                                "human_entry": 1,
                                "alive": 1,
                                "lord_killed_by": 0,
                            },
                        ],
                    },
                ]
            if isinstance(c, dict) and c.get("peek") == 0x0191DE94:
                return ["PEEK 0x0191DE94: 00000003"]
        return ["OK"]

    fake_shc.senden = _fake_senden

    class _FakeProc:
        def __init__(self, pid):
            self.pid = pid

        def poll(self):
            return None

        def terminate(self):
            pass

        def wait(self, timeout=None):
            return 0

        def kill(self):
            pass

    def _fake_popen(cmd, **kw):
        if any("Stronghold Crusader.exe" in str(x) for x in cmd):
            (inst_dir / "ucp3.log").write_text(
                "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
            )
            (bridge_dir / "selfaware_engine_config.json").write_text(
                json.dumps({"fairness_mode": "fair_vs_shc_ai"}), encoding="utf-8"
            )
            return _FakeProc(2001)
        (bridge_dir / "seats.txt").write_text("*:8 *:16\n", encoding="ascii")
        return _FakeProc(2002)

    def _step_read_eye(path: Path):
        snaps = match_state.get("snaps") or []
        idx = int(match_state.get("idx", 0))
        if snaps and idx < len(snaps):
            if not match_state.get("looks_written"):
                match_state["looks_written"] = True
                lines = []
                for tv in range(1, 24001, 100):
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n")
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 3, 10 Einheiten\n")
                with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                    lf.writelines(lines)
            match_state["idx"] = idx + 1
            return snaps[idx]
        return None

    def _inject_shutdown_traceback(proc, sf, *, timeout_s=20.0):
        # Inject a Traceback into ai_run_persistent.log DURING graceful_stop_ai!
        with (out_dir / "ai_run_persistent.log").open("a", encoding="utf-8") as fp:
            fp.write("Traceback (most recent call last):\nRuntimeError: shutdown boom\n")
        return "graceful"

    with monkeypatch.context() as mp:
        mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
        mp.setattr(
            live_batch,
            "run_batch_preflight",
            lambda *_a, **_k: {
                "ok": True,
                "errors": (),
                "warnings": (),
                "observed_ausgleich": 3,
                "observed_freeze_learning": True,
                "observed_balance_mode": "vanilla",
                "artifact_hashes": {"logik.lua": "mock_hash", "eye.lua": "mock_hash"},
            },
        )
        mp.setattr(live_batch, "_place_pid_window_async", lambda *_a, **_k: None)
        mp.setattr(live_batch, "_read_eye_safe", _step_read_eye)
        mp.setattr(live_batch, "graceful_stop_ai", _inject_shutdown_traceback)
        mp.setattr(sp_mod, "Popen", _fake_popen)
        mp.setattr(time_mod, "sleep", lambda _s: None)
        pkg_ucp = sys_mod.modules.get("selfaware.game.ucp")
        mp.setitem(sys_mod.modules, "selfaware.game.ucp.shc", fake_shc)
        if pkg_ucp is not None:
            mp.setattr(pkg_ucp, "shc", fake_shc, raising=False)
        sd_summary = live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=out_dir,
            modes=("1v1",),
            max_matches=2,
            max_ticks=24000,
            permit_path=permit,
        )
    assert sd_summary["complete_blocks"] == 0, sd_summary
    assert sd_summary["quality_excluded_blocks"] == 1, sd_summary
    assert any(
        "ai_errors=" in r for reasons in sd_summary["flagged_matches"].values() for r in reasons
    )
    # Persisted outcomes.jsonl ALSO reflects the shutdown traceback on reload!
    sd_outs, sd_qual = live_batch._load_outcomes_from_jsonl(out_dir / "outcomes.jsonl")
    sd_reloaded = live_batch.compute_governed_ratings(
        sd_outs,
        quality_by_match_id=sd_qual,
        require_p95=True,
        require_strict_governance=True,
        anchor_agent="SamurAI",
        n_resamples=30,
    )
    assert sd_reloaded["complete_blocks"] == 0 and sd_reloaded["quality_excluded_blocks"] == 1


def test_wave65_astra_final_governance_signoff(tmp_path, monkeypatch):
    """Wave 6.5 regression suite closing EVERY Astra P0/P1/P2 & Opus P2 finding on 9b5b93c:
    - P0 #1: Missing `row_digest` ALWAYS fails closed (deleting digest + forging win rejected!).
    - P0 #2: In-memory `compute_governed_ratings(..., require_strict_governance=True)` rejects
      synthetic/simulated/unknown provenance; adding `simulated=True` to ledger fails reload!
    - P1 #3 (Opus P2-1): Initial blindness before first `LAGEBILD` (seat 3 first looking at
      tick 23,000 of 24,000) is included in `per_seat_max_gap` & `max_blind_share` and rejected!
    - P1 #4 (Opus P2-2): Removing seat 3 from ANY per-seat map, deleting all seat maps,
      hiding a 7,000-tick seat gap behind a clean aggregate, omitting error counts, or supplying
      conflicting error aliases (`ai_errors=7` + `new_ai_run_errors=0`) ALL fail closed!
    - P1 #5: Shutdown UCP scanning catches unprefixed `Traceback`/`KeyError`/`HALT` AND preserves
      pre-existing ledger rows in a reused `--out-dir`!
    - P1 #6: `evaluate_live_promotion_batch` rejects omitting `human_entry` at Tick 1 or terminal!
    - P2 #7: Conflicting `header["match"]` under one stem, bare `{"match_id":"x"}` without error
      counters, and bare `KeyError`/`IndexError` without colon are ALL caught!"""
    import gzip
    import subprocess as sp_mod
    import sys as sys_mod
    import time as time_mod
    from types import ModuleType

    from tools.league import live_batch
    from tools.league.ratings import MatchOutcome
    from tools.league.worker_runner import (
        Tick1AssertionResult,
        evaluate_live_promotion_batch,
        match_outcome_from_live_artifacts,
        verify_tick1_resources,
    )

    specs = live_batch.build_league_schedule("vanilla", modes=("1v1",))[:2]

    def _clean_row(sp, idx: int) -> dict[str, object]:
        row: dict[str, object] = {
            "match_id": sp.match_id,
            "block_id": sp.block_id,
            "parent_block_id": sp.effective_parent_block_id,
            "mode": sp.mode,
            "balance_mode": sp.balance,
            "map": sp.map_name,
            "split": sp.split,
            "gold": sp.start_gold,
            "seed": sp.seed,
            "final_tick": 24000,
            "game_over": 0,
            "termination": "tick_cap",
            "status": "tick_cap",
            "teams": [[sp.seats[0].agent_id], [sp.seats[1].agent_id]],
            "ranks": [1, 1],
            "provenance": "live",
            "provenance_audit_ok": True,
            "provenance_audit_errors": [],
            "tick1_ok": True,
            "unverified": False,
            "synthetic": False,
            "freeze_learning": True,
            "ausgleich": 3,
            "observation_digest": f"obs-w65-{idx:04d}",
            "tick1_observation_digest": f"t1-w65-{idx:04d}",
            "artifact_digest": f"art-w65-{idx:04d}",
            "match_uid": sp.match_id,
            "attempt_uid": sp.attempt_id,
            "code_provenance": {
                "git_head": "b" * 40,
                "git_dirty": False,
                "code_hash": "b" * 40,
            },
            "roster_signature": [sp.seats[0].agent_id, sp.seats[1].agent_id],
            "seat_signature": [[s.slot, s.corner, s.team, s.agent_id] for s in sp.seats],
            "corner_signature": [[s.slot, s.corner] for s in sp.seats],
            "seat_assignments": [
                {"slot": s.slot, "corner": s.corner, "team": s.team, "agent_id": s.agent_id}
                for s in sp.seats
            ],
            "ai_entered": True,
            "controller_ready": True,
            "seat_ownership_ok": True,
            "look_count": 300,
            "p95_ticks_per_look": 78.0,
            "max_look_gap_ticks": 600,
            "max_blind_share": 0.08,
            "per_seat_ai_entered": {"2": True, "3": True},
            "per_seat_looks": {"2": 300, "3": 310},
            "per_seat_p95": {"2": 75.0, "3": 78.0},
            "per_seat_max_gap": {"2": 500, "3": 600},
            "halt_count": 0,
            "new_ai_run_errors": 0,
            "new_ucp3_err_fatl": 0,
        }
        row["row_digest"] = live_batch.compute_ledger_row_digest(row)
        return row

    def _rate(name: str, rows: list[dict[str, object]]) -> dict[str, object]:
        p = tmp_path / f"w65_{name}.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        outs, qual = live_batch._load_outcomes_from_jsonl(p)
        return live_batch.compute_governed_ratings(
            outs,
            expected_schedule=specs,
            quality_by_match_id=qual,
            require_p95=True,
            require_strict_governance=True,
            anchor_agent="SamurAI",
            n_resamples=30,
        )

    assert _rate("base", [_clean_row(specs[0], 0), _clean_row(specs[1], 1)])["complete_blocks"] == 1

    # --- P0 #1: Deleting row_digest + forging win fails closed ---
    r_forged = _clean_row(specs[0], 0)
    r_forged.update(
        {"status": "completed", "termination": "completed", "game_over": 1, "ranks": [1, 2]}
    )
    r_forged.pop("row_digest")
    g_forged = _rate("forged_no_digest", [r_forged, _clean_row(specs[1], 1)])
    assert g_forged["complete_blocks"] == 0 and g_forged["corrupted_blocks"] == 1

    # --- P0 #2: simulated=True on ledger fails reload; in-memory non-live provenance fails strict ---
    r_sim = _clean_row(specs[0], 0)
    r_sim["simulated"] = True
    g_sim = _rate("sim_flag", [r_sim, _clean_row(specs[1], 1)])
    assert g_sim["complete_blocks"] == 0 and g_sim["corrupted_blocks"] == 1

    for bad_prov, bad_extra in (
        ("synthetic", {}),
        ("simulated", {}),
        ("unknown", {}),
        ("live", {"simulated": True}),
        ("live", {"synthetic": True}),
        ("live", {"freeze_learning": False}),
    ):
        outs_mem = []
        quals_mem = {}
        for idx, sp in enumerate(specs):
            r = _clean_row(sp, idx)
            meta = {
                "provenance": bad_prov if idx == 0 else "live",
                "freeze_learning": True,
                "observation_digest": r["observation_digest"],
                "tick1_observation_digest": r["tick1_observation_digest"],
                "artifact_digest": r["artifact_digest"],
                "attempt_uid": r["attempt_uid"],
                "seat_assignments": r["seat_assignments"],
                "ai_entered": True,
                "controller_ready": True,
                "seat_ownership_ok": True,
                "look_count": 300,
                "p95_ticks_per_look": 78.0,
                "max_look_gap_ticks": 600,
                "max_blind_share": 0.08,
                "per_seat_ai_entered": r["per_seat_ai_entered"],
                "per_seat_looks": r["per_seat_looks"],
                "per_seat_p95": r["per_seat_p95"],
                "per_seat_max_gap": r["per_seat_max_gap"],
                "ai_errors": 0,
                "ucp_errors": 0,
                "halt_count": 0,
            }
            if idx == 0:
                meta.update(bad_extra)
            outs_mem.append(
                MatchOutcome(
                    match_id=sp.match_id,
                    block_id=sp.block_id,
                    parent_block_id=sp.effective_parent_block_id,
                    mode=sp.mode,
                    balance=sp.balance,
                    start_gold=sp.start_gold,
                    map_name=sp.map_name,
                    split=sp.split,
                    teams=tuple((s.agent_id,) for s in sp.seats),
                    ranks=(1, 1),
                    duration_ticks=24000,
                    status="tick_cap",
                    metadata=meta,
                )
            )
            quals_mem[sp.match_id] = meta
        g_mem = live_batch.compute_governed_ratings(
            outs_mem,
            expected_schedule=specs,
            quality_by_match_id=quals_mem,
            require_p95=True,
            require_strict_governance=True,
            anchor_agent="SamurAI",
            n_resamples=30,
        )
        assert g_mem["complete_blocks"] == 0 and g_mem["corrupted_blocks"] == 1, (
            bad_prov,
            bad_extra,
            g_mem,
        )

    # --- P1 #4 (Opus P2-2): Per-seat completeness, hidden per-seat gap, missing/conflicting errors ---
    for seat_map_key in (
        "per_seat_ai_entered",
        "per_seat_looks",
        "per_seat_p95",
        "per_seat_max_gap",
    ):
        r_drop_s3 = _clean_row(specs[0], 0)
        d_map = dict(r_drop_s3[seat_map_key])  # type: ignore[arg-type]
        d_map.pop("3")
        r_drop_s3[seat_map_key] = d_map
        g_ds3 = _rate(f"drop_s3_{seat_map_key}", [r_drop_s3, _clean_row(specs[1], 1)])
        assert g_ds3["complete_blocks"] == 0, (seat_map_key, g_ds3)

    r_no_maps = _clean_row(specs[0], 0)
    for k in (
        "per_seat_ai_entered",
        "per_seat_looks",
        "per_seat_p95",
        "per_seat_max_gap",
        "max_look_gap_ticks",
        "max_blind_share",
    ):
        r_no_maps.pop(k)
    assert _rate("no_maps", [r_no_maps, _clean_row(specs[1], 1)])["complete_blocks"] == 0

    r_hidden_gap = _clean_row(specs[0], 0)
    r_hidden_gap["per_seat_max_gap"] = {"2": 500, "3": 7000}
    r_hidden_gap["max_look_gap_ticks"] = 500
    assert _rate("hidden_gap", [r_hidden_gap, _clean_row(specs[1], 1)])["complete_blocks"] == 0

    # Conflicting aliases: ai_errors=7 alongside new_ai_run_errors=0 MUST fail!
    r_alias = _clean_row(specs[0], 0)
    r_alias["ai_errors"] = 7
    r_alias["new_ai_run_errors"] = 0
    g_alias = _rate("conflict_alias", [r_alias, _clean_row(specs[1], 1)])
    assert g_alias["complete_blocks"] == 0
    assert any("ai_errors=7" in x for v in g_alias["flagged_matches"].values() for x in v)

    # Missing error counters fail closed!
    for err_k in ("new_ai_run_errors", "new_ucp3_err_fatl", "halt_count"):
        r_noerr = _clean_row(specs[0], 0)
        r_noerr.pop(err_k)
        assert _rate(f"no_{err_k}", [r_noerr, _clean_row(specs[1], 1)])["complete_blocks"] == 0

    # --- P1 #6: evaluate_live_promotion_batch rejects omitted human_entry at either endpoint ---
    sp0 = specs[0]
    g24 = [0] * 24
    g24[0] = sp0.start_gold
    t1_no_he = {
        "tick": 1,
        "map": sp0.map_name,
        "seed": sp0.seed,
        "ausgleich": 3,
        "balance_mode": sp0.balance,
        "freeze_learning": True,
        "provenance": "live",
        "match_id": sp0.match_id,
        "match_uid": sp0.match_id,
        "attempt_uid": "att-nohe-0",
        "players": [
            {"slot": 2, "team": 1, "corner": 0, "gold": sp0.start_gold, "goods": list(g24)},
            {"slot": 3, "team": 2, "corner": 1, "gold": sp0.start_gold, "goods": list(g24)},
        ],
    }
    res_no_he = verify_tick1_resources(
        t1_no_he,
        expected_gold=sp0.start_gold,
        active_slots=[2, 3],
        expected_teams={2: 1, 3: 2},
        expected_map=sp0.map_name,
        expected_seed=sp0.seed,
        require_human_entry=True,
    )
    assert res_no_he.ok is False and any(
        "missing required human_entry" in e for e in res_no_he.errors
    )

    t1_missing_map = Tick1AssertionResult(
        ok=True,
        tick=1,
        errors=(),
        observed_gold={2: sp0.start_gold, 3: sp0.start_gold},
        observed_corners={int(s.slot): int(s.corner) for s in sp0.seats},
        provenance="live",
        map_name=sp0.map_name,
        seed=sp0.seed,
        ausgleich=3,
        freeze_learning=True,
    )
    term_no_he = {
        "tick": 14000,
        "game_over": 1,
        "map": sp0.map_name,
        "seed": sp0.seed,
        "provenance": "live",
        "match_id": sp0.match_id,
        "match_uid": sp0.match_id,
        "attempt_uid": "att-nohe-0",
        "players": [
            {"slot": 2, "team": 1, "alive": 1, "winning_team": 1},
            {"slot": 3, "team": 2, "alive": 0, "winning_team": 0},
        ],
    }
    outs_p, dec_p = evaluate_live_promotion_batch(
        candidate_id="Sovereign",
        incumbent_id="SamurAI",
        live_records=[(sp0, t1_missing_map, term_no_he)],
        expected_schedule=[sp0],
    )
    assert outs_p[0].status == "invalid"
    assert "missing_human_entry" in outs_p[0].metadata["failure_reason"]
    assert dec_p["promoted"] is False

    # Also rejecting terminal-only missing human_entry when Tick-1 had human_entry=1
    t1_with_he = Tick1AssertionResult(
        ok=True,
        tick=1,
        errors=(),
        observed_gold={2: sp0.start_gold, 3: sp0.start_gold},
        observed_corners={int(s.slot): int(s.corner) for s in sp0.seats},
        observed_human_entries={2: 1, 3: 1},
        provenance="live",
        map_name=sp0.map_name,
        seed=sp0.seed,
        ausgleich=3,
        freeze_learning=True,
    )
    out_term_no_he = match_outcome_from_live_artifacts(
        sp0, t1_with_he, term_no_he, require_game_over=True, require_human_entry=True
    )
    assert out_term_no_he.status == "invalid"
    assert "terminal_missing_human_entry_slot_2" in out_term_no_he.metadata["failure_reason"]

    # --- P1 #3 (initial blindness) + P1 #5 (shutdown UCP unprefixed error & reused out-dir) ---
    inst_dir = tmp_path / "inst_w65"
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    out_dir = tmp_path / "out_w65"
    out_dir.mkdir()
    # Pre-seed 2 prior ledger lines to verify shutdown rewrite NEVER deletes them!
    prior_rows = [
        {"match_id": "prior:0", "note": "keep_me"},
        {"match_id": "prior:1", "note": "keep_me"},
    ]
    (out_dir / "outcomes.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in prior_rows), encoding="utf-8"
    )
    permit = tmp_path / "permit_w65.json"
    permit.write_text(
        json.dumps(
            {
                "verbraucht": False,
                "remaining": 10,
                "instanzen": ["hillclimb-vanilla"],
                "karten": ["Green Haven"],
            }
        ),
        encoding="utf-8",
    )

    def _run_mock(sub_out: Path, *, late_seat3: bool, ucp_shutdown_err: bool):
        match_state: dict[str, object] = {"idx": 0, "snaps": []}

        class _Chan:
            def freigeben(self):
                pass

        fshc = ModuleType("selfaware.game.ucp.shc")
        fshc.HAUPTMENUE = 1
        fshc.LOBBY = 2
        fshc.share_channel = lambda *a, **k: _Chan()
        fshc.zustand = lambda: {"ansicht": 1}
        fshc.menue = lambda: None
        fshc.until_screen = lambda _s: None

        def _senden(cmds):
            for c in cmds:
                if isinstance(c, dict) and c.get("eigenesGefecht"):
                    seed_p = int(c["saat"]["partie"])
                    kis_c = c["kis"]
                    teams_c = c["teams"]
                    match_state["idx"] = 0
                    match_state["snaps"] = [
                        {
                            "view": 14,
                            "tick": 1,
                            "seed": seed_p,
                            "map": "Green Haven",
                            "game_over": 0,
                            "players": [
                                {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                                {
                                    "slot": 2,
                                    "team": teams_c[0],
                                    "corner": 0,
                                    "gold": 2000,
                                    "goods": list(g24),
                                    "current_ai": kis_c[0],
                                    "human_entry": 1,
                                    "alive": 1,
                                    "lord_killed_by": 0,
                                },
                                {
                                    "slot": 3,
                                    "team": teams_c[1],
                                    "corner": 1,
                                    "gold": 2000,
                                    "goods": list(g24),
                                    "current_ai": kis_c[1],
                                    "human_entry": 1,
                                    "alive": 1,
                                    "lord_killed_by": 0,
                                },
                            ],
                        },
                        {
                            "view": 14,
                            "tick": 23000,
                            "seed": seed_p,
                            "map": "Green Haven",
                            "game_over": 0,
                            "players": [
                                {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                                {
                                    "slot": 2,
                                    "team": teams_c[0],
                                    "corner": 0,
                                    "gold": 2000,
                                    "goods": list(g24),
                                    "current_ai": kis_c[0],
                                    "human_entry": 1,
                                    "alive": 1,
                                    "lord_killed_by": 0,
                                },
                                {
                                    "slot": 3,
                                    "team": teams_c[1],
                                    "corner": 1,
                                    "gold": 2000,
                                    "goods": list(g24),
                                    "current_ai": kis_c[1],
                                    "human_entry": 1,
                                    "alive": 1,
                                    "lord_killed_by": 0,
                                },
                            ],
                        },
                        {
                            "view": 14,
                            "tick": 24000,
                            "seed": seed_p,
                            "map": "Green Haven",
                            "game_over": 0,
                            "players": [
                                {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                                {
                                    "slot": 2,
                                    "team": teams_c[0],
                                    "corner": 0,
                                    "gold": 2000,
                                    "goods": list(g24),
                                    "current_ai": kis_c[0],
                                    "human_entry": 1,
                                    "alive": 1,
                                    "lord_killed_by": 0,
                                },
                                {
                                    "slot": 3,
                                    "team": teams_c[1],
                                    "corner": 1,
                                    "gold": 2000,
                                    "goods": list(g24),
                                    "current_ai": kis_c[1],
                                    "human_entry": 1,
                                    "alive": 1,
                                    "lord_killed_by": 0,
                                },
                            ],
                        },
                    ]
                if isinstance(c, dict) and c.get("peek") == 0x0191DE94:
                    return ["PEEK 0x0191DE94: 00000003"]
            return ["OK"]

        fshc.senden = _senden

        class _Proc:
            def __init__(self, pid):
                self.pid = pid

            def poll(self):
                return None

            def terminate(self):
                pass

            def wait(self, timeout=None):
                return 0

            def kill(self):
                pass

        def _popen(cmd, **kw):
            if any("Stronghold Crusader.exe" in str(x) for x in cmd):
                (inst_dir / "ucp3.log").write_text(
                    "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
                )
                (bridge_dir / "selfaware_engine_config.json").write_text(
                    json.dumps({"fairness_mode": "fair_vs_shc_ai"}), encoding="utf-8"
                )
                return _Proc(3001)
            (bridge_dir / "seats.txt").write_text("*:8 *:16\n", encoding="ascii")
            return _Proc(3002)

        def _eye(path: Path):
            snaps = match_state.get("snaps") or []
            idx = int(match_state.get("idx", 0))
            if snaps and idx < len(snaps):
                if idx == 0:
                    lines = [
                        f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n"
                        for tv in range(1, 23000, 100)
                    ]
                    if not late_seat3:
                        lines += [
                            f"LAGEBILD Tick {tv}: Spieler 3, 10 Einheiten\n"
                            for tv in range(1, 23000, 100)
                        ]
                    with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                        lf.writelines(lines)
                elif idx == 1:
                    lines = [
                        f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n"
                        for tv in range(23000, 24001, 100)
                    ]
                    lines += [
                        f"LAGEBILD Tick {tv}: Spieler 3, 10 Einheiten\n"
                        for tv in range(23000, 24001, 100)
                    ]
                    with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                        lf.writelines(lines)
                match_state["idx"] = idx + 1
                return snaps[idx]
            return None

        def _stop_hook(proc, sf, *, timeout_s=20.0):
            if ucp_shutdown_err:
                with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                    lf.write("KeyError\n")
            return "graceful"

        with monkeypatch.context() as mp:
            clean_prov = {
                "git_head": "e" * 40,
                "git_dirty": False,
                "code_hash": "e" * 40,
                "dirty_files": [],
            }
            mp.setattr(live_batch, "collect_code_provenance", lambda _r=None: clean_prov)
            mp.setattr(live_batch, "_resolve_instance_dir", lambda _i: (inst_dir, "vanilla"))
            mp.setattr(
                live_batch,
                "run_batch_preflight",
                lambda *_a, **_k: {
                    "ok": True,
                    "errors": (),
                    "warnings": (),
                    "observed_ausgleich": 3,
                    "observed_freeze_learning": True,
                    "observed_balance_mode": "vanilla",
                    "artifact_hashes": {"logik.lua": "mock_hash", "eye.lua": "mock_hash"},
                },
            )
            mp.setattr(live_batch, "_place_pid_window_async", lambda *_a, **_k: None)
            mp.setattr(live_batch, "_read_eye_safe", _eye)
            mp.setattr(live_batch, "graceful_stop_ai", _stop_hook)
            mp.setattr(sp_mod, "Popen", _popen)
            mp.setattr(time_mod, "sleep", lambda _s: None)
            pkg_ucp = sys_mod.modules.get("selfaware.game.ucp")
            mp.setitem(sys_mod.modules, "selfaware.game.ucp.shc", fshc)
            if pkg_ucp is not None:
                mp.setattr(pkg_ucp, "shc", fshc, raising=False)
            return live_batch.run_live_league_batch(
                instance="hillclimb-vanilla",
                out_dir=sub_out,
                modes=("1v1",),
                max_matches=2,
                max_ticks=24000,
                permit_path=permit,
            )

    # P1 #3: Seat 3 first looking at tick 23,000 of 24,000 -> rejected live AND on reload!
    late_dir = tmp_path / "out_late_s3"
    sum_late = _run_mock(late_dir, late_seat3=True, ucp_shutdown_err=False)
    assert sum_late["complete_blocks"] == 0, sum_late
    late_rows = [
        json.loads(ln)
        for ln in (late_dir / "outcomes.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert late_rows[0]["per_seat_max_gap"]["3"] >= 22999
    assert late_rows[0]["max_blind_share"] > 0.9

    # P1 #5: Unprefixed KeyError in ucp3.log during shutdown caught AND 2 prior rows preserved (4 total)!
    sum_sd = _run_mock(out_dir, late_seat3=False, ucp_shutdown_err=True)
    assert sum_sd["complete_blocks"] == 0, sum_sd
    assert any(
        "ucp_errors=" in r for reasons in sum_sd["flagged_matches"].values() for r in reasons
    )
    all_lines = [
        ln
        for ln in (out_dir / "outcomes.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert len(all_lines) == 4, f"Prior 2 rows must be preserved, got {len(all_lines)}"

    # --- P2 #7: Bare KeyError/IndexError, unrelated match_id row, conflicting headers under 1 stem ---
    assert live_batch.count_ai_log_errors_and_halts("KeyError\nIndexError\n") == (2, 0)

    c_root = tmp_path / "conflict_stem"
    c_dir = c_root / "match_records"
    c_dir.mkdir(parents=True)
    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]
    with gzip.open(c_dir / "same.jsonl.gz", "wt", encoding="utf-8") as gz:
        gz.write(json.dumps({"kind": "header", "match": "m-A", "seat": 1}) + "\n")
        gz.write(json.dumps({"kind": "header", "match": "m-B", "seat": 1}) + "\n")
    with gzip.open(c_dir / "same.snapshots-1.jsonl.gz", "wt", encoding="utf-8") as gz:
        gz.write(
            json.dumps(
                {
                    "kind": "snapshot",
                    "tick": 1000,
                    "units": {
                        "columns": u_cols,
                        "rows": [
                            [10, 1, 39, 100, 100, 10000, 1, 10],
                            [11, 1, 61, 105, 105, 10000, 2, 0],
                        ],
                    },
                    "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 1200, 5001]]},
                }
            )
            + "\n"
        )
        gz.write(
            json.dumps(
                {
                    "kind": "snapshot",
                    "tick": 2500,
                    "units": {
                        "columns": u_cols,
                        "rows": [
                            [10, 1, 39, 130, 100, 10000, 2, 4],
                            [11, 1, 61, 105, 105, 10000, 2, 0],
                        ],
                    },
                    "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 600, 5001]]},
                }
            )
            + "\n"
        )
    (c_root / "outcomes.jsonl").write_text(
        json.dumps({"match_id": "unrelated"}) + "\n", encoding="utf-8"
    )
    rep_c = live_batch.verify_siege_acceptance(c_dir)
    assert rep_c["passed"] is False
    assert rep_c["checks"]["zero_truncated_archives"] is False
    assert rep_c["metrics"]["error_evidence_sources"] == 0
    assert rep_c["checks"]["zero_errors"] is False


def test_wave66_astra_seat_union_monotonic_merge_and_edge_cases(tmp_path):
    """Wave 6.6 regression suite closing Astra's final 2 P1s + 2 edge cases on 8a4213b:
    1. P1 #1: Removing seat 3 from BOTH `seat_assignments` AND any per-seat telemetry map
       is rejected via union with `seat_signature` AND `expected_schedule`.
    2. P1 #2: Supplemental `quality_by_match_id` (`ai_errors=0`, `ucp_errors=0`, `halt_count=0`,
       `freeze_learning=True`) NEVER overwrites dirty `outcome.metadata` (`ai_errors=7`,
       `ucp_errors=3`, `halt_count=2`, `freeze_learning=False`).
    3. Edge #1: Appending to a reused `outcomes.jsonl` without trailing newline preserves valid JSONL.
    4. Edge #2: `verify_siege_acceptance` rejects a null error counter (`new_ai_run_errors: null`)."""
    import gzip

    from tools.league import live_batch
    from tools.league.ratings import MatchOutcome

    specs = live_batch.build_league_schedule("vanilla", modes=("1v1",))[:2]

    def _row(sp, idx: int) -> dict[str, object]:
        row: dict[str, object] = {
            "match_id": sp.match_id,
            "block_id": sp.block_id,
            "parent_block_id": sp.effective_parent_block_id,
            "mode": sp.mode,
            "balance_mode": sp.balance,
            "map": sp.map_name,
            "split": sp.split,
            "gold": sp.start_gold,
            "seed": sp.seed,
            "final_tick": 24000,
            "game_over": 0,
            "termination": "tick_cap",
            "status": "tick_cap",
            "teams": [[sp.seats[0].agent_id], [sp.seats[1].agent_id]],
            "ranks": [1, 1],
            "provenance": "live",
            "provenance_audit_ok": True,
            "provenance_audit_errors": [],
            "tick1_ok": True,
            "unverified": False,
            "synthetic": False,
            "freeze_learning": True,
            "ausgleich": 3,
            "observation_digest": f"obs-w66-{idx:04d}",
            "tick1_observation_digest": f"t1-w66-{idx:04d}",
            "artifact_digest": f"art-w66-{idx:04d}",
            "match_uid": sp.match_id,
            "attempt_uid": sp.attempt_id,
            "code_provenance": {
                "git_head": "c" * 40,
                "git_dirty": False,
                "code_hash": "c" * 40,
            },
            "roster_signature": [sp.seats[0].agent_id, sp.seats[1].agent_id],
            "seat_signature": [[s.slot, s.corner, s.team, s.agent_id] for s in sp.seats],
            "corner_signature": [[s.slot, s.corner] for s in sp.seats],
            "seat_assignments": [
                {"slot": s.slot, "corner": s.corner, "team": s.team, "agent_id": s.agent_id}
                for s in sp.seats
            ],
            "ai_entered": True,
            "controller_ready": True,
            "seat_ownership_ok": True,
            "look_count": 300,
            "p95_ticks_per_look": 78.0,
            "max_look_gap_ticks": 600,
            "max_blind_share": 0.08,
            "per_seat_ai_entered": {"2": True, "3": True},
            "per_seat_looks": {"2": 300, "3": 310},
            "per_seat_p95": {"2": 75.0, "3": 78.0},
            "per_seat_max_gap": {"2": 500, "3": 600},
            "halt_count": 0,
            "new_ai_run_errors": 0,
            "new_ucp3_err_fatl": 0,
        }
        row["row_digest"] = live_batch.compute_ledger_row_digest(row)
        return row

    # 1. P1 #1: Remove seat 3 from BOTH seat_assignments AND per_seat_p95 -> MUST fail closed
    #    both WITHOUT expected_schedule (via seat_signature) AND WITH expected_schedule!
    for seat_key in (
        "per_seat_ai_entered",
        "per_seat_looks",
        "per_seat_p95",
        "per_seat_max_gap",
    ):
        r0 = _row(specs[0], 0)
        r0["seat_assignments"] = [r0["seat_assignments"][0]]  # type: ignore[index]
        m = dict(r0[seat_key])  # type: ignore[arg-type]
        m.pop("3")
        r0[seat_key] = m
        p = tmp_path / f"w66_partial_{seat_key}.jsonl"
        p.write_text(
            "\n".join(json.dumps(x) for x in [r0, _row(specs[1], 1)]) + "\n", encoding="utf-8"
        )
        outs, qual = live_batch._load_outcomes_from_jsonl(p)
        for sched_arg in (None, specs):
            gov = live_batch.compute_governed_ratings(
                outs,
                expected_schedule=sched_arg,
                quality_by_match_id=qual,
                require_p95=True,
                require_strict_governance=True,
                anchor_agent="SamurAI",
                n_resamples=30,
            )
            assert gov["complete_blocks"] == 0, (seat_key, bool(sched_arg), gov)

    # 2. P1 #2: Conflicting in-memory evidence (dirty outcome.metadata + clean quality_by_match_id)
    for dirty_field, dirty_val, clean_supp in (
        ("ai_errors", 7, {"ai_errors": 0, "new_ai_run_errors": 0}),
        ("ucp_errors", 3, {"ucp_errors": 0, "new_ucp3_err_fatl": 0}),
        ("halt_count", 2, {"halt_count": 0, "new_ai_halts": 0}),
        ("freeze_learning", False, {"freeze_learning": True}),
    ):
        outs_c = []
        quals_c = {}
        for idx, sp in enumerate(specs):
            r = _row(sp, idx)
            meta = {
                "provenance": "live",
                "freeze_learning": True,
                "observation_digest": r["observation_digest"],
                "tick1_observation_digest": r["tick1_observation_digest"],
                "artifact_digest": r["artifact_digest"],
                "attempt_uid": r["attempt_uid"],
                "seat_assignments": r["seat_assignments"],
                "seat_signature": r["seat_signature"],
                "ai_entered": True,
                "controller_ready": True,
                "seat_ownership_ok": True,
                "look_count": 300,
                "p95_ticks_per_look": 78.0,
                "max_look_gap_ticks": 600,
                "max_blind_share": 0.08,
                "per_seat_ai_entered": r["per_seat_ai_entered"],
                "per_seat_looks": r["per_seat_looks"],
                "per_seat_p95": r["per_seat_p95"],
                "per_seat_max_gap": r["per_seat_max_gap"],
                "ai_errors": 0,
                "ucp_errors": 0,
                "halt_count": 0,
            }
            supp = dict(meta)
            if idx == 0:
                meta[dirty_field] = dirty_val
                supp.update(clean_supp)
            outs_c.append(
                MatchOutcome(
                    match_id=sp.match_id,
                    block_id=sp.block_id,
                    parent_block_id=sp.effective_parent_block_id,
                    mode=sp.mode,
                    balance=sp.balance,
                    start_gold=sp.start_gold,
                    map_name=sp.map_name,
                    split=sp.split,
                    teams=tuple((s.agent_id,) for s in sp.seats),
                    ranks=(1, 1),
                    duration_ticks=24000,
                    status="tick_cap",
                    metadata=meta,
                )
            )
            quals_c[sp.match_id] = supp
        for sched_arg in (None, specs):
            gov_c = live_batch.compute_governed_ratings(
                outs_c,
                expected_schedule=sched_arg,
                quality_by_match_id=quals_c,
                require_p95=True,
                require_strict_governance=True,
                anchor_agent="SamurAI",
                n_resamples=30,
            )
            assert gov_c["complete_blocks"] == 0, (dirty_field, bool(sched_arg), gov_c)

    # 3. Edge #2: verify_siege_acceptance rejects null error counter (never clean!)
    n_root = tmp_path / "null_err_siege"
    n_dir = n_root / "match_records"
    n_dir.mkdir(parents=True)
    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]
    with gzip.open(n_dir / "m1.jsonl.gz", "wt", encoding="utf-8") as gz:
        gz.write(json.dumps({"kind": "header", "match": "m1", "seat": 1}) + "\n")
    with gzip.open(n_dir / "m1.snapshots-1.jsonl.gz", "wt", encoding="utf-8") as gz:
        gz.write(
            json.dumps(
                {
                    "kind": "snapshot",
                    "tick": 1000,
                    "units": {
                        "columns": u_cols,
                        "rows": [
                            [10, 1, 39, 100, 100, 10000, 1, 10],
                            [11, 1, 61, 105, 105, 10000, 2, 0],
                        ],
                    },
                    "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 1200, 5001]]},
                }
            )
            + "\n"
        )
        gz.write(
            json.dumps(
                {
                    "kind": "snapshot",
                    "tick": 2500,
                    "units": {
                        "columns": u_cols,
                        "rows": [
                            [10, 1, 39, 130, 100, 10000, 2, 4],
                            [11, 1, 61, 105, 105, 10000, 2, 0],
                        ],
                    },
                    "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 140, 140, 600, 5001]]},
                }
            )
            + "\n"
        )
    (n_root / "outcomes.jsonl").write_text(
        json.dumps({"match_id": "m1", "new_ai_run_errors": None}) + "\n", encoding="utf-8"
    )
    rep_null = live_batch.verify_siege_acceptance(n_dir)
    assert rep_null["checks"]["zero_errors"] is False
    assert rep_null["passed"] is False
