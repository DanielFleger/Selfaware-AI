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


# ---------------------------------------------------------------------------
# 4. Wave 12.1A — Astra #7 (Fingerprint Integrity) & Astra #8 (Zero-Damage Focus Fire)
# ---------------------------------------------------------------------------


def test_wave121_removed_siege_victim_triple_parity_and_tactics_agreement():
    """Astra #7A: Removing victim `55` (Lord) or any special victim from copied siege damage
    tables must fall back to default damage in BOTH `schema.py` AND `tactics.py`, perturb
    `combat_fingerprint` identically across Unified, Toolkit Python, and Toolkit JS, and keep
    canonical Vanilla (`77a8d9ffafb8e60e`) / Ascension (`31e6e6fdc3ca2443`) digests unchanged."""
    import dataclasses
    from types import MappingProxyType

    tb = _load_toolkit_balance()
    asc = _ascension_rules()
    asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
    t_asc = tb.apply_rebalancer_overlay(tb.VANILLA, asc_cfg, name="ascension_1.2.0", strict=True)

    assert VANILLA.combat_fingerprint == tb.VANILLA.combat_fingerprint == "77a8d9ffafb8e60e"
    assert asc.combat_fingerprint == t_asc.combat_fingerprint == "31e6e6fdc3ca2443"

    js_checks: list[dict[str, object]] = []
    for base_label, u_base, t_base, exp_bal, exp_fbal, exp_other in (
        ("vanilla", VANILLA, tb.VANILLA, 10000, 6666, 30000),
        ("ascension", asc, t_asc, 15000, 10000, 160000),
    ):
        for field_name, victim_id, shooter_id, exp_dmg in (
            ("unit_ballista_damage", UT_LORD, facts.BALLISTA, exp_bal),
            ("unit_ballista_damage", UT_S_CATAPULT, facts.BALLISTA, exp_bal),
            ("unit_mangonel_damage", UT_LORD, facts.MANGONEL, exp_other),
            ("unit_mangonel_damage", UT_S_CATAPULT, facts.MANGONEL, exp_other),
            ("unit_catapult_damage", UT_LORD, facts.CATAPULT, exp_other),
            ("unit_trebuchet_damage", UT_LORD, facts.TREBUCHET, exp_other),
        ):
            orig_u = getattr(u_base, field_name)
            trimmed_u = MappingProxyType({k: v for k, v in orig_u.items() if k != victim_id})
            u_mod = dataclasses.replace(u_base, **{field_name: trimmed_u})
            u_combat_mod = combat_rules_from_ruleset(u_mod)

            orig_t = getattr(t_base, field_name)
            trimmed_t = MappingProxyType({k: v for k, v in orig_t.items() if k != victim_id})
            t_mod = dataclasses.replace(
                t_base, combat=dataclasses.replace(t_base.combat, **{field_name: trimmed_t})
            )

            # 100% agreement across schema.py, CombatRules, Toolkit Python, and tactics.py!
            if field_name == "unit_ballista_damage":
                assert u_mod.ballista_damage(victim_id) == exp_dmg
                assert u_mod.ballista_damage(victim_id, fire_ballista=True) == exp_fbal
                assert u_combat_mod.ballista_damage(victim_id) == exp_dmg
                assert t_mod.ballista_damage(victim_id) == exp_dmg
                assert tactics.shot_damage(facts.BALLISTA, victim_id, rules=u_mod) == float(exp_dmg)
                assert tactics.shot_damage(facts.BALLISTA, victim_id, rules=u_combat_mod) == float(
                    exp_dmg
                )
                assert tactics.shot_damage(facts.FIRE_BALLISTA, victim_id, rules=u_mod) == float(
                    exp_fbal
                )
                assert tactics.shot_damage(facts.BALLISTA, victim_id, rules=t_mod) == float(exp_dmg)
            elif field_name == "unit_mangonel_damage":
                assert u_mod.mangonel_damage(victim_id) == exp_dmg
                assert u_combat_mod.mangonel_damage(victim_id) == exp_dmg
                assert t_mod.mangonel_damage(victim_id) == exp_dmg
                assert tactics.shot_damage(shooter_id, victim_id, rules=u_mod) == float(exp_dmg)
                assert tactics.shot_damage(shooter_id, victim_id, rules=u_combat_mod) == float(
                    exp_dmg
                )
            else:
                assert u_mod.siege_rock_damage(shooter_id, victim_id) == exp_dmg
                assert u_combat_mod.siege_rock_damage(shooter_id, victim_id) == exp_dmg
                assert t_mod.siege_rock_damage(shooter_id, victim_id) == exp_dmg
                assert tactics.shot_damage(shooter_id, victim_id, rules=u_mod) == float(exp_dmg)
                assert tactics.shot_damage(shooter_id, victim_id, rules=u_combat_mod) == float(
                    exp_dmg
                )

            # Modified fingerprint diverges from base AND matches across Unified == Toolkit Python!
            assert u_mod.is_modded is True
            assert balance_fingerprint(u_mod) != balance_fingerprint(u_base)
            assert u_mod.combat_fingerprint != u_base.combat_fingerprint
            assert u_mod.combat_fingerprint == t_mod.combat_fingerprint
            js_checks.append(
                {
                    "base": base_label,
                    "field": field_name,
                    "victim": victim_id,
                    "expected_fp": u_mod.combat_fingerprint,
                }
            )

        # Empty table also falls back to default in schema.py + tactics.py and changes fingerprint
        u_empty = dataclasses.replace(u_base, unit_ballista_damage=MappingProxyType({}))
        t_empty = dataclasses.replace(
            t_base,
            combat=dataclasses.replace(t_base.combat, unit_ballista_damage=MappingProxyType({})),
        )
        assert u_empty.ballista_damage(UT_LORD) == exp_bal
        assert tactics.shot_damage(facts.BALLISTA, UT_LORD, rules=u_empty) == float(exp_bal)
        assert tactics.shot_damage(facts.BALLISTA, UT_S_CATAPULT, rules=u_empty) == float(exp_bal)
        assert u_empty.combat_fingerprint != u_base.combat_fingerprint
        assert u_empty.combat_fingerprint == t_empty.combat_fingerprint

    # Direct dataclasses.replace on VANILLA_COMBAT (still provenance="openshc_141_base") must NOT
    # be misclassified as unmodified Vanilla by tactics.py!
    vc_no_lord = dataclasses.replace(
        VANILLA_COMBAT,
        unit_ballista_damage=MappingProxyType(
            {k: v for k, v in VANILLA_COMBAT.unit_ballista_damage.items() if k != UT_LORD}
        ),
    )
    assert vc_no_lord.ballista_damage(UT_LORD) == 10000
    assert tactics.shot_damage(facts.BALLISTA, UT_LORD, rules=vc_no_lord) == 10000.0
    assert tactics.shot_damage(facts.FIRE_BALLISTA, UT_LORD, rules=vc_no_lord) == 6666.0

    # Triple parity with Toolkit JS
    mjs = TOOLKIT_ROOT / "js" / "openshc-balance.mjs"
    if mjs.is_file() and shutil.which("node"):
        node_code = f"""
import fs from "node:fs";
import assert from "node:assert/strict";
import {{ VANILLA, applyRebalancerOverlay, combatFingerprint }} from {json.dumps(mjs.as_uri())};
const ascCfg = JSON.parse(fs.readFileSync({json.dumps(str(ASCENSION_JSON))}, "utf8"));
const asc = applyRebalancerOverlay(VANILLA, ascCfg, "asc", {{ strict: true }});
const bases = {{ vanilla: VANILLA, ascension: asc }};
assert.equal(combatFingerprint(VANILLA), "77a8d9ffafb8e60e");
assert.equal(combatFingerprint(asc), "31e6e6fdc3ca2443");
for (const c of {json.dumps(js_checks)}) {{
  const base = bases[c.base];
  const tbl = {{ ...base[c.field] }};
  delete tbl[c.victim];
  const mod = {{ ...base, [c.field]: tbl }};
  assert.equal(combatFingerprint(mod), c.expected_fp, `${{c.base}}:${{c.field}}:${{c.victim}}`);
}}
console.log("WAVE121_TRIPLE_REMOVED_VICTIM_OK");
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_code],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "WAVE121_TRIPLE_REMOVED_VICTIM_OK" in proc.stdout


def test_wave121_zero_damage_siege_targets_no_crash_and_skip_in_focus_fire():
    """Astra #8: Zero-damage siege targets (`ballistaBoltDamage: 1` for Fire Ballista -> `(1*2)//3 == 0`
    and `ballistaBoltDamage: 0` for Tower Ballista) must NEVER raise `ZeroDivisionError` in
    `score_focus_fire_target()`, `select_focus_fire_target()`, or `assign_focus_fire()`."""
    import math

    # 1. `ballistaBoltDamage: 1` -> Fire Ballista deals (1 * 2) // 3 == 0; Tower Ballista deals 1
    rules_bal1 = from_rebalancer_json(
        {"units": {"Catapult": {"ballistaBoltDamage": 1}}}, name="bal_dmg_1"
    )
    assert tactics.shot_damage(facts.FIRE_BALLISTA, UT_S_CATAPULT, rules=rules_bal1) == 0.0
    assert tactics.shot_damage(facts.BALLISTA, UT_S_CATAPULT, rules=rules_bal1) == 1.0
    assert tactics.is_siege_one_shot(facts.FIRE_BALLISTA, UT_S_CATAPULT, rules=rules_bal1) is False

    cat = {"nr": 10, "type": UT_S_CATAPULT, "x": 115, "y": 100, "hp": 10000, "max_hp": 10000}
    archer = {"nr": 11, "type": UT_E_ARCHER, "x": 118, "y": 100, "hp": 10000, "max_hp": 10000}
    fbal_shooter = {"nr": 1, "type": facts.FIRE_BALLISTA, "x": 100, "y": 100}
    tbal_shooter = {"nr": 2, "type": facts.BALLISTA, "x": 100, "y": 100}

    fb_score = tactics.score_focus_fire_target(
        (100, 100), facts.FIRE_BALLISTA, cat, rules=rules_bal1
    )
    assert fb_score is not None
    assert fb_score.score == 0.0
    assert math.isinf(fb_score.shots_to_kill)
    assert (
        tactics.select_focus_fire_target((100, 100), facts.FIRE_BALLISTA, [cat], rules=rules_bal1)
        is None
    )
    fb_sel = tactics.select_focus_fire_target(
        (100, 100), facts.FIRE_BALLISTA, [cat, archer], rules=rules_bal1
    )
    assert fb_sel is not None and fb_sel.unit_id == 11

    assert tactics.assign_focus_fire([fbal_shooter], [cat], rules=rules_bal1) == {}
    assert (
        tactics.assign_focus_fire([fbal_shooter], [cat], allow_overkill=True, rules=rules_bal1)
        == {}
    )
    assert tactics.assign_focus_fire([fbal_shooter], [cat, archer], rules=rules_bal1) == {1: 11}
    assert tactics.assign_focus_fire(
        [fbal_shooter], [cat, archer], allow_overkill=True, rules=rules_bal1
    ) == {1: 11}

    # Tower Ballista still deals 1 > 0 damage under `ballistaBoltDamage: 1`
    tb_score_1 = tactics.score_focus_fire_target((100, 100), facts.BALLISTA, cat, rules=rules_bal1)
    assert tb_score_1 is not None and tb_score_1.shots_to_kill == 10000 and tb_score_1.score > 0.0
    assert tactics.assign_focus_fire([tbal_shooter], [cat], rules=rules_bal1) == {2: 10}

    # 2. `ballistaBoltDamage: 0` -> BOTH Tower Ballista AND Fire Ballista deal 0 damage
    rules_bal0 = from_rebalancer_json(
        {"units": {"Catapult": {"ballistaBoltDamage": 0}}}, name="bal_dmg_0"
    )
    assert tactics.shot_damage(facts.BALLISTA, UT_S_CATAPULT, rules=rules_bal0) == 0.0
    assert tactics.shot_damage(facts.FIRE_BALLISTA, UT_S_CATAPULT, rules=rules_bal0) == 0.0

    for stype, shooter in (
        (facts.BALLISTA, tbal_shooter),
        (facts.FIRE_BALLISTA, fbal_shooter),
    ):
        sc0 = tactics.score_focus_fire_target((100, 100), stype, cat, rules=rules_bal0)
        assert sc0 is not None and sc0.score == 0.0 and math.isinf(sc0.shots_to_kill)
        assert tactics.select_focus_fire_target((100, 100), stype, [cat], rules=rules_bal0) is None
        assert tactics.assign_focus_fire([shooter], [cat], rules=rules_bal0) == {}
        assert (
            tactics.assign_focus_fire([shooter], [cat], allow_overkill=True, rules=rules_bal0) == {}
        )
        assert tactics.assign_focus_fire([shooter], [cat, archer], rules=rules_bal0) == {
            shooter["nr"]: 11
        }
        assert tactics.assign_focus_fire(
            [shooter], [cat, archer], allow_overkill=True, rules=rules_bal0
        ) == {shooter["nr"]: 11}

    # 3. Mixed shooters + stacked Catapults (exercises damaged new_hp recompute, killed head-pop
    #    next_hp recompute, and allow_overkill spill while a zero-damage shooter type is active!)
    stacked_cats = [
        {"nr": 20, "type": UT_S_CATAPULT, "x": 115, "y": 100, "hp": 100, "max_hp": 10000},
        {"nr": 21, "type": UT_S_CATAPULT, "x": 115, "y": 100, "hp": 500, "max_hp": 10000},
        {"nr": 22, "type": UT_S_CATAPULT, "x": 115, "y": 100, "hp": 10000, "max_hp": 10000},
    ]
    mixed_shooters = [
        {"nr": 1, "type": facts.ARCHER, "x": 100, "y": 100},  # kills nr=20 (150 >= 100 -> head pop)
        {"nr": 2, "type": facts.ARCHER, "x": 100, "y": 100},  # damages nr=21 (500 -> 350 -> new_hp)
        {"nr": 3, "type": facts.FIRE_BALLISTA, "x": 100, "y": 100},  # 0 dmg vs Catapult!
        {"nr": 4, "type": facts.BALLISTA, "x": 100, "y": 100},  # 0 dmg under rules_bal0!
    ]
    out_no_ok = tactics.assign_focus_fire(mixed_shooters, stacked_cats, rules=rules_bal0)
    assert out_no_ok == {1: 20, 2: 21}
    assert 3 not in out_no_ok and 4 not in out_no_ok

    out_with_ok = tactics.assign_focus_fire(
        mixed_shooters, stacked_cats[:1], allow_overkill=True, rules=rules_bal0
    )
    assert out_with_ok == {1: 20, 2: 20}
    assert 3 not in out_with_ok and 4 not in out_with_ok

    # Also verify zero-damage Mangonel / Catapult / Trebuchet overlays never divide by zero
    rules_siege0 = from_rebalancer_json(
        {
            "units": {
                "Catapult": {
                    "mangonelDamage": 0,
                    "catapultRockDamage": 0,
                    "trebuchetRockDamage": 0,
                }
            }
        },
        name="siege_dmg_0",
    )
    for stype in (facts.MANGONEL, facts.CATAPULT, facts.TREBUCHET):
        sc = tactics.score_focus_fire_target((100, 100), stype, cat, rules=rules_siege0)
        assert sc is not None and sc.score == 0.0 and math.isinf(sc.shots_to_kill)
        assert (
            tactics.assign_focus_fire(
                [{"nr": 9, "type": stype, "x": 100, "y": 100}],
                [cat],
                allow_overkill=True,
                rules=rules_siege0,
            )
            == {}
        )
