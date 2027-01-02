"""Wave 12A Regression Suite: Siege/Tax SSOT (Toolkit + Unified) & Human Authoring Honesty.

Covers:
  1. Astra P1 #7 — OpenSHC Vanilla vs Ascension 1.2.0 siege projectile victim damage tables
     (Tower Ballista, Fire Ballista `(dmg * 2) // 3`, Mangonel, Catapult, Trebuchet), strict `>`
     one-shot splat threshold (`20000` Vanilla / `150000` Ascension), unconditional `combat.v2`
     fingerprint triple parity (Unified == Toolkit Python == Toolkit JS), and live `tactics.py`
     consumption (damage + one-shot `shots_to_kill` + non-overkill assignment).
  2. Astra P2 #2 — Exact OpenSHC integer tax settlement (`exact_monthly_tax_gold` returning `2`
     for `population=5, tax_level=4`) separated from continuous estimates across Unified, Toolkit
     Python, and Toolkit JS.
  3. Opus §4 — `python tools/creator.py package` AND `python -m tools.creator package` live-repo
     import precedence (immune to stale site-packages shadowing), inherited + overridden
     telemetry-only dead-knob detection (`relocate_stockpile`, `lookahead_depth`), exported
     `TELEMETRY_ONLY_KNOBS` / `TELEMETRY_ONLY_MIND_OUTPUTS`, schema descriptions, and `docs/CREATOR.md`.
"""

from __future__ import annotations

import copy
import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ai import facts
from ai.brain import tactics
from ai.corpus import (
    VANILLA,
    from_rebalancer_file,
    from_rebalancer_json,
)
from ai.corpus import openshc_physics as shc_physics
from ai.corpus.fingerprint import (
    balance_fingerprint,
    toolkit_balance_fingerprint,
    toolkit_combat_fingerprint,
    toolkit_melee_fingerprint,
    toolkit_physics_fingerprint,
)
from ai.corpus.schema import (
    UT_E_ARCHER,
    UT_E_KNIGHT,
    UT_E_PIKE,
    UT_LORD,
    UT_S_BALLISTA,
    UT_S_BATTERINGRAM,
    UT_S_CATAPULT,
    UT_S_FBALLISTA,
    UT_S_MANGONEL,
    UT_S_SHIELD,
    UT_S_TOWER,
    UT_S_TREBUCHET,
    VANILLA_COMBAT,
    combat_rules_from_ruleset,
)
from ai.mind.decision import EngineBridgeConfig
from ai.mind.profile import load_all_personalities
from tools import creator

REPO = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = REPO.parent
TOOLKIT_ROOT = WORKSPACE_ROOT / "OpenSHC-Tools-AI"
ASCENSION_JSON = (
    WORKSPACE_ROOT
    / "Hillclimb-Ascension"
    / "ucp"
    / "plugins"
    / "Ascension-AI-Balance-1.2.0"
    / "resources"
    / "balance"
    / "ascension_ai.json"
)


def _load_toolkit_balance():
    py_dir = TOOLKIT_ROOT / "python"
    if not (py_dir / "openshc_facts" / "balance.py").is_file():
        pytest.skip(f"Sibling OpenSHC-Tools-AI checkout missing at {TOOLKIT_ROOT}")
    py_str = str(py_dir)
    if py_str not in sys.path:
        sys.path.insert(0, py_str)
    return importlib.import_module("openshc_facts.balance")


def _ascension_rules():
    if not ASCENSION_JSON.is_file():
        pytest.skip(f"Ascension 1.2.0 balance JSON missing at {ASCENSION_JSON}")
    return from_rebalancer_file(str(ASCENSION_JSON), name="ascension_1.2.0")


# ---------------------------------------------------------------------------
# 1. Siege Victim Damage Tables, One-Shot Threshold & Fingerprint Triple Parity
# ---------------------------------------------------------------------------


def test_wave12_siege_damage_tables_oneshot_and_triple_fingerprint_parity():
    asc = _ascension_rules()
    asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
    asc_combat = combat_rules_from_ruleset(asc, rebalancer_cfg=asc_cfg)

    # Vanilla 1.41 exact OpenSHC values (`processEntityDamageToUnit.cpp:263-318`)
    assert VANILLA.siege_one_shot_threshold == 20000
    assert VANILLA.ballista_damage(UT_E_ARCHER) == 10000
    assert VANILLA.ballista_damage(UT_E_ARCHER, fire_ballista=True) == 6666
    assert VANILLA.ballista_damage(UT_S_CATAPULT) == 2500
    assert VANILLA.ballista_damage(UT_S_CATAPULT, fire_ballista=True) == 1666
    assert VANILLA.ballista_damage(UT_S_TREBUCHET) == 4000
    assert VANILLA.ballista_damage(UT_LORD) == 50
    assert VANILLA.mangonel_damage(UT_E_ARCHER) == 30000
    assert VANILLA.mangonel_damage(UT_S_CATAPULT) == 5000
    assert VANILLA.siege_rock_damage(UT_S_CATAPULT, UT_E_ARCHER) == 30000
    assert VANILLA.siege_rock_damage(UT_S_TREBUCHET, UT_LORD) == 50
    assert VANILLA.is_siege_one_shot(20000) is False
    assert VANILLA.is_siege_one_shot(20001) is True
    assert VANILLA_COMBAT.siege_one_shot_threshold == 20000

    # Canonical Ascension 1.2.0 values on BOTH LiveRuleset and CombatRules
    for rules_obj in (asc, asc_combat):
        assert rules_obj.siege_one_shot_threshold == 150000
        assert rules_obj.ballista_damage(UT_E_ARCHER) == 15000
        assert rules_obj.ballista_damage(UT_E_ARCHER, fire_ballista=True) == 10000
        assert rules_obj.ballista_damage(UT_E_PIKE) == 20000
        assert rules_obj.ballista_damage(UT_E_KNIGHT) == 20000
        assert rules_obj.ballista_damage(UT_S_CATAPULT) == 3200
        assert rules_obj.ballista_damage(UT_S_CATAPULT, fire_ballista=True) == 2133
        assert rules_obj.ballista_damage(UT_S_TREBUCHET) == 7500
        assert rules_obj.ballista_damage(UT_S_TREBUCHET, fire_ballista=True) == 5000
        assert rules_obj.ballista_damage(UT_S_MANGONEL) == 5000
        assert rules_obj.ballista_damage(UT_S_SHIELD) == 1000
        assert rules_obj.ballista_damage(UT_S_TOWER) == 30000
        assert rules_obj.ballista_damage(UT_S_BATTERINGRAM) == 30000
        assert rules_obj.ballista_damage(UT_LORD) == 50
        assert rules_obj.mangonel_damage(UT_E_ARCHER) == 160000
        assert rules_obj.mangonel_damage(UT_S_CATAPULT) == 10000
        assert rules_obj.mangonel_damage(UT_S_TREBUCHET) == 15000
        assert rules_obj.mangonel_damage(UT_S_MANGONEL) == 1000
        assert rules_obj.mangonel_damage(UT_S_BALLISTA) == 5000
        assert rules_obj.mangonel_damage(UT_S_FBALLISTA) == 4000
        assert rules_obj.siege_rock_damage(UT_S_CATAPULT, UT_S_BATTERINGRAM) == 120000
        assert rules_obj.siege_rock_damage(UT_S_TREBUCHET, UT_S_BATTERINGRAM) == 150000
        assert rules_obj.siege_rock_damage(UT_S_TREBUCHET, UT_E_ARCHER) == 160000
        assert rules_obj.is_siege_one_shot(150000) is False
        assert rules_obj.is_siege_one_shot(160000) is True

    # Every siege default, threshold, and per-unit override mutates combat.v2 & balance_fingerprint
    # while leaving v1 & melee.v1 untouched and matching Toolkit Python == Toolkit JS bit-for-bit!
    tb = _load_toolkit_balance()
    v_cfp = toolkit_combat_fingerprint(VANILLA)
    v_bfp = balance_fingerprint(VANILLA)
    assert VANILLA.combat_fingerprint == v_cfp == tb.VANILLA.combat_fingerprint
    assert asc.combat_fingerprint == toolkit_combat_fingerprint(asc)

    t_asc = tb.apply_rebalancer_overlay(tb.VANILLA, asc_cfg, name="ascension_1.2.0", strict=True)
    assert asc.combat_fingerprint == t_asc.combat_fingerprint

    mutations = [
        ("default_ballista", {"siege": {"defaultBallistaBoltUnitDamage": 15000}}),
        ("oneshot_threshold", {"siege": {"siegeProjectileOneShotThreshold": 150000}}),
        ("catapult_ballista", {"units": {"Catapult": {"ballistaBoltDamage": 3200}}}),
        ("trebuchet_mangonel", {"units": {"Trebuchet": {"mangonelDamage": 15000}}}),
        ("ram_catapult_rock", {"units": {"Battering ram": {"catapultRockDamage": 120000}}}),
        ("tower_trebuchet_rock", {"units": {"Siege tower": {"trebuchetRockDamage": 150000}}}),
    ]
    seen_cfps = {v_cfp}
    expected_js: dict[str, str] = {"vanilla": v_cfp, "ascension": asc.combat_fingerprint}
    for label, cfg in mutations:
        u_mod = from_rebalancer_json(cfg, name=label)
        t_mod = tb.apply_rebalancer_overlay(tb.VANILLA, cfg, name=label, strict=True)
        u_cfp = toolkit_combat_fingerprint(u_mod)
        assert u_cfp != v_cfp, label
        assert u_cfp == t_mod.combat_fingerprint, label
        assert balance_fingerprint(u_mod) != v_bfp, label
        assert u_mod.is_modded is True, label
        assert toolkit_balance_fingerprint(u_mod) == toolkit_balance_fingerprint(VANILLA), label
        assert toolkit_physics_fingerprint(u_mod) == toolkit_physics_fingerprint(VANILLA), label
        assert toolkit_melee_fingerprint(u_mod) == toolkit_melee_fingerprint(VANILLA), label
        seen_cfps.add(u_cfp)
        expected_js[label] = u_cfp
    assert len(seen_cfps) == 1 + len(mutations)

    mjs = TOOLKIT_ROOT / "js" / "openshc-balance.mjs"
    if mjs.is_file() and shutil.which("node"):
        node_code = f"""
import fs from "node:fs";
import assert from "node:assert/strict";
import {{ VANILLA, applyRebalancerOverlay, combatFingerprint }} from {json.dumps(mjs.as_uri())};
const exp = {json.dumps(expected_js)};
assert.equal(combatFingerprint(VANILLA), exp.vanilla);
const ascCfg = JSON.parse(fs.readFileSync({json.dumps(str(ASCENSION_JSON))}, "utf8"));
assert.equal(combatFingerprint(applyRebalancerOverlay(VANILLA, ascCfg, "asc", {{ strict: true }})), exp.ascension);
for (const [label, cfg] of {json.dumps(mutations)}) {{
  assert.equal(combatFingerprint(applyRebalancerOverlay(VANILLA, cfg, label, {{ strict: true }})), exp[label], label);
}}
console.log("TRIPLE_SIEGE_PARITY_OK");
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_code],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "TRIPLE_SIEGE_PARITY_OK" in proc.stdout


def test_wave12_tactics_consumes_live_siege_damage_tables_and_oneshot_threshold():
    asc = _ascension_rules()
    asc_combat = combat_rules_from_ruleset(asc)

    # Vanilla baseline via tactics.shot_damage
    assert tactics.shot_damage(facts.BALLISTA, UT_E_ARCHER) == 10000.0
    assert tactics.shot_damage(facts.BALLISTA, UT_S_CATAPULT) == 2500.0
    assert tactics.shot_damage(facts.BALLISTA, UT_S_TREBUCHET) == 4000.0
    assert tactics.shot_damage(facts.FIRE_BALLISTA, UT_S_CATAPULT) == 1666.0

    # Canonical Ascension 1.2.0 via BOTH LiveRuleset and CombatRules
    for active_rules in (asc, asc_combat):
        assert tactics.shot_damage(facts.BALLISTA, UT_E_ARCHER, rules=active_rules) == 15000.0
        assert tactics.shot_damage(facts.BALLISTA, UT_S_CATAPULT, rules=active_rules) == 3200.0
        assert tactics.shot_damage(facts.BALLISTA, UT_S_TREBUCHET, rules=active_rules) == 7500.0
        assert tactics.shot_damage(facts.BALLISTA, UT_LORD, rules=active_rules) == 50.0
        assert tactics.shot_damage(facts.FIRE_BALLISTA, UT_E_ARCHER, rules=active_rules) == 10000.0
        assert tactics.shot_damage(facts.FIRE_BALLISTA, UT_S_CATAPULT, rules=active_rules) == 2133.0
        assert (
            tactics.shot_damage(facts.FIRE_BALLISTA, UT_S_TREBUCHET, rules=active_rules) == 5000.0
        )
        assert tactics.shot_damage(facts.MANGONEL, UT_S_CATAPULT, rules=active_rules) == 10000.0
        assert (
            tactics.shot_damage(facts.CATAPULT, UT_S_BATTERINGRAM, rules=active_rules) == 120000.0
        )
        assert (
            tactics.shot_damage(facts.TREBUCHET, UT_S_BATTERINGRAM, rules=active_rules) == 150000.0
        )

    # One-shot threshold semantics: strict `>`!
    # Vanilla: Catapult (30,000 > 20,000) one-shots 50,000-HP Pikeman -> shots_to_kill == 1
    assert tactics.is_siege_one_shot(facts.CATAPULT, UT_E_PIKE) is True
    assert tactics.is_siege_one_shot(facts.BALLISTA, UT_S_BATTERINGRAM) is False  # 20000 == 20000
    van_pike = {"nr": 10, "type": UT_E_PIKE, "x": 120, "y": 100, "hp": 50000, "max_hp": 50000}
    van_score = tactics.score_focus_fire_target((100, 100), facts.CATAPULT, van_pike)
    assert van_score is not None and van_score.shots_to_kill == 1

    # Two Vanilla Catapults against two 50k-HP Pikemen split 1-each (no wasted overkill!)
    two_cats = [
        {"nr": 1, "type": facts.CATAPULT, "x": 100, "y": 100},
        {"nr": 2, "type": facts.CATAPULT, "x": 100, "y": 101},
    ]
    two_pikes = [
        {"nr": 10, "type": UT_E_PIKE, "x": 120, "y": 100, "hp": 50000, "max_hp": 50000},
        {"nr": 11, "type": UT_E_PIKE, "x": 120, "y": 101, "hp": 50000, "max_hp": 50000},
    ]
    cat_assign = tactics.assign_focus_fire(two_cats, two_pikes)
    assert set(cat_assign.values()) == {10, 11}

    # Ascension: Trebuchet vs 500k-HP Ram deals 150,000 == 150,000 (NOT one-shot -> 4 shots!)
    assert tactics.is_siege_one_shot(facts.TREBUCHET, UT_S_BATTERINGRAM, rules=asc) is False
    assert tactics.is_siege_one_shot(facts.TREBUCHET, UT_E_PIKE, rules=asc) is True  # 160k > 150k
    asc_ram = {
        "nr": 20,
        "type": UT_S_BATTERINGRAM,
        "x": 130,
        "y": 100,
        "hp": 500000,
        "max_hp": 500000,
    }
    asc_ram_score = tactics.score_focus_fire_target((100, 100), facts.TREBUCHET, asc_ram, rules=asc)
    assert asc_ram_score is not None and asc_ram_score.shots_to_kill == 4


# ---------------------------------------------------------------------------
# 2. Exact Integer Tax Settlement vs Continuous Estimate (Unified == Toolkit)
# ---------------------------------------------------------------------------


def test_wave12_exact_integer_tax_settlement_matches_unified_and_toolkit():
    tb = _load_toolkit_balance()
    asc = _ascension_rules()
    asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
    t_asc = tb.apply_rebalancer_overlay(tb.VANILLA, asc_cfg, name="ascension_1.2.0", strict=True)

    # Vanilla pop=5, tax_level=4 -> OpenSHC integer settlement = 2 (continuous = 3.0)
    assert shc_physics.exact_monthly_tax_gold(4, 5, gold=100, rules=VANILLA) == 2
    assert tb.exact_monthly_tax_gold(tb.VANILLA, 4, 5, gold=100) == 2
    assert tb.exact_monthly_tax_gold(tb.VANILLA, 4, 5) == 2
    assert tb.estimated_monthly_tax_gold(tb.VANILLA, 4, 5) == pytest.approx(3.0)
    assert tb.monthly_tax_gold(tb.VANILLA, 4, 5) == pytest.approx(3.0)

    # Exact parity across all 12 tax levels & varied populations on Vanilla and Ascension
    for u_rules, t_rules in ((VANILLA, tb.VANILLA), (asc, t_asc)):
        for lvl in range(12):
            for pop in (0, 1, 5, 7, 13, 40):
                for gold in (0, 1, 1000):
                    u_val = shc_physics.exact_monthly_tax_gold(lvl, pop, gold=gold, rules=u_rules)
                    t_val = tb.exact_monthly_tax_gold(t_rules, lvl, pop, gold=gold)
                    assert t_val == u_val, (u_rules.name, lvl, pop, gold)


# ---------------------------------------------------------------------------
# 3. Human Authoring Packaging, Dead-Knob Honesty & Docs Discoverability
# ---------------------------------------------------------------------------


def test_wave12_creator_package_works_via_script_and_module_with_live_repo_import(tmp_path):
    """BOTH `python tools/creator.py package` AND `python -m tools.creator package` must import
    the live repo `tools.ucp_series.build_series` (never stale site-packages) and succeed."""
    scaf_path = tmp_path / "iron_baron.author.json"
    assert (
        creator.main(
            [
                "scaffold",
                str(scaf_path),
                "--name",
                "Iron Baron",
                "--archetype",
                "siege",
                "--slot",
                "pig",
            ]
        )
        == 0
    )

    expected_bs = os.path.normcase(
        os.path.abspath(str(REPO / "tools" / "ucp_series" / "build_series.py"))
    )

    # Verify both script-mode and module-mode invocation in real subprocesses!
    for label, cmd_prefix in (
        ("script", [sys.executable, str(REPO / "tools" / "creator.py")]),
        ("module", [sys.executable, "-m", "tools.creator"]),
    ):
        out_dir = tmp_path / f"pkg_{label}"
        proc = subprocess.run(
            [
                *cmd_prefix,
                "package",
                str(scaf_path),
                "--author",
                "Wave12Tester",
                "--version",
                "1.0.0",
                "--output-dir",
                str(out_dir),
                "--json",
            ],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, (
            f"{label} failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        payload = json.loads(proc.stdout)
        assert payload["ok"] is True, (label, payload)
        assert payload["errors"] == [], (label, payload)
        assert Path(payload["plugin_dir"]).is_dir()

    # Explicitly assert live-repo module resolution in script-mode startup environment
    probe_code = (
        "import importlib, os, sys; "
        f"sys.path.insert(0, {str(REPO / 'tools')!r}); "
        "import creator; creator._ensure_live_repo_tools(); "
        "m = importlib.import_module('tools.ucp_series.build_series'); "
        "print(os.path.normcase(os.path.abspath(m.__file__)))"
    )
    probe_proc = subprocess.run(
        [sys.executable, "-c", probe_code],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert probe_proc.stdout.strip().splitlines()[-1] == expected_bs


def test_wave12_dead_knob_honesty_inherited_vs_overridden_and_telemetry_exports(tmp_path, capsys):
    """Telemetry-only knobs (`relocate_stockpile`, `lookahead_depth`) must be flagged whether
    inherited from a template, loaded directly from `ai-pack.v2`, or set as an override."""
    # Exported contract lists for Mind->Hand auditability
    assert "economy.relocate_stockpile" in creator.TELEMETRY_ONLY_KNOBS
    assert "difficulty.lookahead_depth" in creator.TELEMETRY_ONLY_KNOBS
    assert "economy_intent.params.relocate_stockpile" in creator.TELEMETRY_ONLY_MIND_OUTPUTS
    assert "portfolio_intent.params.lookahead_depth" in creator.TELEMETRY_ONLY_MIND_OUTPUTS

    packs = load_all_personalities()

    # 1. Direct built-in templates that inherit relocate_stockpile=True (`sovereign`, `assassin_raider`)
    for pack_id in ("sovereign", "assassin_raider"):
        pack = packs[pack_id]
        assert pack.economy.relocate_stockpile is True
        findings = creator.detect_dead_knobs(pack)
        reloc_hits = [f for f in findings if f["knob"] == "economy.relocate_stockpile"]
        assert len(reloc_hits) == 1, (pack_id, findings)
        assert reloc_hits[0]["code"] == "unimplemented_runtime_knob"
        assert reloc_hits[0]["telemetry_only"] is True
        assert reloc_hits[0]["source"] == "inherited"

    # 2. Copied template pack with clean thresholds STILL fails `--strict` if `relocate_stockpile`
    #    remains inherited as `True`!
    inherited_pack = copy.deepcopy(packs["sovereign"].to_dict())
    inherited_pack["id"] = "inherited_reloc_pack"
    inherited_pack["lobby_slot"] = "caliph"
    inherited_pack["economy"]["growth_horizon_ticks"] = 16000
    inherited_pack["economy"]["payback_max_months"] = 16
    inherited_pack["military"]["spare_peasant_raid_floor"] = 14
    inherited_pack["military"]["lord_sortie_min_hp_frac"] = 0.60
    inherited_pack["castle"]["enclose_perimeter_max_tiles"] = 220
    assert inherited_pack["economy"]["relocate_stockpile"] is True
    inh_path = tmp_path / "inherited_reloc.pack.json"
    inh_path.write_text(json.dumps(inherited_pack, indent=2), encoding="utf-8")

    capsys.readouterr()
    assert creator.main(["validate", str(inh_path), "--strict", "--json"]) == 1
    inh_res = json.loads(capsys.readouterr().out)
    assert inh_res["valid"] is False
    assert any(
        d["knob"] == "economy.relocate_stockpile"
        and d["code"] == "unimplemented_runtime_knob"
        and d.get("source") == "inherited"
        for d in inh_res["dead_knobs"]
    )

    # 3. Explicit override in `strategy-author.v1` is flagged with `source="override"`
    scaf = creator.build_scaffold_spec("Override Test", "boom", slot="sultan")
    scaf["overrides"]["economy.relocate_stockpile"] = True
    ov_path = tmp_path / "override_reloc.author.json"
    ov_path.write_text(json.dumps(scaf, indent=2), encoding="utf-8")

    capsys.readouterr()
    assert creator.main(["validate", str(ov_path), "--strict", "--json"]) == 1
    ov_res = json.loads(capsys.readouterr().out)
    assert any(
        d["knob"] == "economy.relocate_stockpile"
        and d["code"] == "unimplemented_runtime_knob"
        and d.get("source") == "override"
        for d in ov_res["dead_knobs"]
    )

    # 4. EngineBridgeConfig object (not only raw dict) flags `lookahead_depth` honestly
    clean_pack = packs["eco_boomer"]
    ld_hits = creator.detect_dead_knobs(
        clean_pack, engine_config=EngineBridgeConfig(enabled=True, lookahead_depth=3)
    )
    assert any(
        d["knob"] == "difficulty.lookahead_depth"
        and d["code"] == "unimplemented_runtime_knob"
        and d.get("telemetry_only") is True
        for d in ld_hits
    )


def test_wave12_creator_docs_and_links_exist():
    creator_doc = REPO / "docs" / "CREATOR.md"
    assert creator_doc.is_file()
    doc_text = creator_doc.read_text(encoding="utf-8")
    for subcmd in ("scaffold", "validate", "compile", "simulate-switches", "diff", "package"):
        assert subcmd in doc_text, f"docs/CREATOR.md missing subcommand {subcmd!r}"
    assert "Ascension" in doc_text and "Vanilla" in doc_text
    assert "docs/CREATOR.md" in (REPO / "README.md").read_text(encoding="utf-8")
    assert "CREATOR.md" in (REPO / "docs" / "ORGANIZATION.md").read_text(encoding="utf-8")
