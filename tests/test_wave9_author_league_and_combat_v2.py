"""Wave 9C Regression Suite:
1. End-to-end Human Author -> UCP3 Plugin -> Governed League Pipeline (`Opus #5`):
   - `creator scaffold` (with `lobby_slot`) -> `build_series.py --extra-pack` (direct author file!)
     -> `live_batch.py league --pack <author.json> --dry-run`
   - Built-in name collision guard & deterministic validated pack cache
2. Interleaved complete parent-block league scheduling (`1v1`, `2v2`, `ffa4`), `--dry-run`
   (zero permit touch / zero SHC launch), and `--map` option (`tools/league/live_batch.py`).
3. `creator simulate-switches --gold` across `0`, `2000`, `3000`, `10000`, and `all` (`tools/creator.py`).
4. Combat SSOT v2 (`openshc-tools-ai.combat.v2`) triple parity across Unified Python,
   OpenSHC-Tools-AI Python, and OpenSHC-Tools-AI JS ESM on Vanilla 1.41, Ascension 1.2.0,
   ChristmasCalendar 1.0.1, and combat-only delta overlays (with v1 digests 100% unchanged!).
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ai.corpus import VANILLA, from_rebalancer_file, from_rebalancer_json
from ai.corpus.fingerprint import (
    TOOLKIT_COMBAT_PROJECTION_VERSION,
    TOOLKIT_PROJECTION_VERSION,
    balance_fingerprint,
    physics_fingerprint,
    toolkit_balance_fingerprint,
    toolkit_combat_fingerprint,
    toolkit_combat_payload,
    toolkit_physics_fingerprint,
)
from ai.mind.profile import validate_pack
from tools import creator
from tools.league import live_batch
from tools.league.schedule import validate_parent_block_fairness, validate_schedule_fairness

build_series_mod = importlib.import_module("tools.ucp_series.build_series")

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
CALENDAR_JSON = (
    WORKSPACE_ROOT
    / "Calendar"
    / "ucp"
    / "plugins"
    / "ChristmasCalendar-Balance-1.0.1"
    / "resources"
    / "balance"
    / "calendar.json"
)

# Pinned v1 digests MUST remain 100% bit-for-bit unchanged across Wave 9!
PINNED_V1_TOOLKIT_BALANCE_FP = "1e6df98709df4955"
PINNED_V1_TOOLKIT_PHYSICS_FP = "2052e47d49a613ea"
PINNED_V1_INTERNAL_BALANCE_FP = "f7d6a2efac68572e"
PINNED_V1_INTERNAL_PHYSICS_FP = "5e9b798da9759b5d"


def _load_toolkit_balance():
    py_dir = TOOLKIT_ROOT / "python"
    if not (py_dir / "openshc_facts" / "balance.py").is_file():
        pytest.skip(f"Sibling OpenSHC-Tools-AI checkout not found at {TOOLKIT_ROOT}")
    py_str = str(py_dir)
    if py_str not in sys.path:
        sys.path.insert(0, py_str)
    return importlib.import_module("openshc_facts.balance")


def _node_toolkit_v1_v2_digests(overlay_cfg: dict | None = None, name: str = "overlay") -> dict:
    mjs = TOOLKIT_ROOT / "js" / "openshc-balance.mjs"
    if not mjs.is_file() or shutil.which("node") is None:
        return {}
    cfg_json = json.dumps(overlay_cfg)
    node_code = f"""
import {{
  VANILLA, applyRebalancerOverlay, balanceFingerprint, physicsFingerprint, combatFingerprint
}} from {json.dumps(mjs.as_uri())};
const cfg = {cfg_json};
const r = cfg === null ? VANILLA : applyRebalancerOverlay(VANILLA, cfg, {json.dumps(name)}, {{ strict: true }});
console.log(JSON.stringify({{
  balance: balanceFingerprint(r),
  physics: physicsFingerprint(r),
  combat: combatFingerprint(r),
  siege_half_ammo: r.siege_half_ammo,
}}));
"""
    out = subprocess.check_output(["node", "--input-type=module", "-e", node_code], text=True)
    return json.loads(out)


# ---------------------------------------------------------------------------
# 1. Human Author -> UCP3 Plugin -> Governed League Pipeline (`Opus #5`)
# ---------------------------------------------------------------------------


def test_end_to_end_scaffold_to_ucp3_plugin_to_league_dry_run_with_author_file(
    tmp_path, monkeypatch, capsys
):
    """End-to-end: `creator scaffold` (with `lobby_slot`) -> `build_series.py --extra-pack`
    (direct author file!) -> `live_batch.py league --pack <author.json> --dry-run`
    (interleaved complete blocks across 1v1/2v2/ffa4, zero permit touch, zero SHC launch!)."""
    author_path = tmp_path / "desert_falcon.author.json"
    series_out = tmp_path / "ucp-series"

    # 1. Scaffold a strategy-author.v1 file (includes creator-level `lobby_slot`!)
    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                "Desert Falcon",
                "--archetype",
                "rush",
                "--slot",
                "sultan",
            ]
        )
        == 0
    )
    author_raw = json.loads(author_path.read_text(encoding="utf-8"))
    assert author_raw["schema"] == "strategy-author.v1"
    assert author_raw["lobby_slot"] == "sultan"

    # Shared loader compiles author JSON while stripping & preserving `lobby_slot`
    loaded_pack, op_policy, src_fmt = creator.load_pack_or_author(author_path)
    assert src_fmt == "strategy-author.v1"
    assert loaded_pack.name == "Desert Falcon"
    assert loaded_pack.lobby_slot == "sultan"
    assert op_policy is not None and op_policy["fallback"] == author_raw["fallback"]

    # 2. Package DIRECTLY via `build_series.py --extra-pack <author.json> --validate`
    capsys.readouterr()
    rc_series = build_series_mod.main(
        [
            "--out",
            str(series_out),
            "--extra-pack",
            str(author_path),
            "--validate",
        ]
    )
    assert rc_series == 0
    series_stdout = capsys.readouterr().out
    assert "12 UCP 3.0.8 extensions" in series_stdout
    assert "Validated 12 extensions cleanly" in series_stdout

    plug_dir = series_out / "plugins" / "Selfaware-AI-DesertFalcon-1.0.0"
    ai_res = plug_dir / "resources" / "ai" / "DesertFalcon"
    assert (ai_res / "ai.json").is_file()
    assert (ai_res / "operation_policy.json").is_file()
    packaged_pack = validate_pack(json.loads((ai_res / "ai.json").read_text(encoding="utf-8")))
    assert packaged_pack.lobby_slot == "sultan"
    assert packaged_pack.name == "Desert Falcon"

    # Explicit `:slot` override still works on direct author file, and built-in collision still fails
    series_override = tmp_path / "ucp-series-override"
    assert (
        build_series_mod.main(
            [
                "--out",
                str(series_override),
                "--extra-pack",
                f"{author_path}:caliph",
                "--validate",
            ]
        )
        == 0
    )
    ov_pack = validate_pack(
        json.loads(
            (
                series_override
                / "plugins"
                / "Selfaware-AI-DesertFalcon-1.0.0"
                / "resources"
                / "ai"
                / "DesertFalcon"
                / "ai.json"
            ).read_text(encoding="utf-8")
        )
    )
    assert ov_pack.lobby_slot == "caliph"
    with pytest.raises(ValueError, match="lobby_slot collision"):
        build_series_mod.build_series(
            tmp_path / "ucp-series-collide",
            extra_packs=((author_path, "abbot"),),
        )

    # 3. `live_batch.py league --pack <author.json> --dry-run` works directly on author JSON!
    #    Guarantee ZERO permit inspection/touch, ZERO SHC launch, and works without --out-dir!
    def _forbid(*_a, **_kw):
        raise AssertionError("dry-run MUST NOT touch permit or spawn processes!")

    monkeypatch.setattr(live_batch, "verify_existing_permit", _forbid)
    monkeypatch.setattr(subprocess, "Popen", _forbid)

    capsys.readouterr()
    rc_dry = live_batch.main(
        [
            "league",
            "--instance",
            "hillclimb-vanilla",
            "--modes",
            "1v1,2v2,ffa4",
            "--compact-ffa4",
            "--pack",
            str(author_path),
            "--max-matches",
            "16",
            "--map",
            "Green Haven Retraced",
            "--dry-run",
        ]
    )
    assert rc_dry == 0
    dry_report = json.loads(capsys.readouterr().out)
    assert dry_report["dry_run"] is True
    assert dry_report["balance_mode"] == "vanilla"
    assert dry_report["map"] == "Green Haven Retraced.map"
    assert dry_report["total_matches"] == 16
    assert set(dry_report["matches_by_mode"]) == {"1v1", "2v2", "ffa4"}
    assert dry_report["parent_blocks_by_mode"] == {"1v1": 2, "2v2": 2, "ffa4": 1}
    assert dry_report["custom_ai_ids"] == {"Desert Falcon": 7}  # sultan == AI ID 7!
    compiled_cache_path = Path(dry_report["custom_packs"]["Desert Falcon"])
    assert compiled_cache_path.is_file()
    cached_pack = validate_pack(json.loads(compiled_cache_path.read_text(encoding="utf-8")))
    assert cached_pack.name == "Desert Falcon"
    assert cached_pack.lobby_slot == "sultan"

    # Every emitted parent block is complete, uses the requested map, and includes Desert Falcon
    expected_legs_by_mode = {"1v1": 2, "2v2": 4, "ffa4": 4}
    for blk in dry_report["parent_blocks"]:
        assert blk["map"] == "Green Haven Retraced.map"
        assert blk["leg_count"] == expected_legs_by_mode[blk["mode"]]
        assert len(blk["legs"]) == blk["leg_count"]
        assert any(
            seat["agent_id"] == "Desert Falcon" for leg in blk["legs"] for seat in leg["seats"]
        )


def test_resolve_pack_path_author_cache_determinism_and_builtin_collision_guard(tmp_path):
    """`resolve_pack_path` compiles `strategy-author.v1` deterministically into a cache,
    invalidates automatically on content edit, and preserves the built-in name collision guard."""
    cache_dir = tmp_path / "pack_cache"
    author_path = tmp_path / "oasis_raider.author.json"
    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                "Oasis Raider",
                "--archetype",
                "boom",
                "--slot",
                "caliph",
            ]
        )
        == 0
    )

    label1, cached1 = live_batch.resolve_pack_path(author_path, cache_dir=cache_dir)
    label2, cached2 = live_batch.resolve_pack_path(author_path, cache_dir=cache_dir)
    assert label1 == label2 == "Oasis Raider"
    assert cached1 == cached2
    assert cached1.parent.parent == cache_dir.resolve()
    assert validate_pack(json.loads(cached1.read_text(encoding="utf-8"))).lobby_slot == "caliph"

    # Editing an axis updates the cache key automatically (never serves stale compiled pack!)
    edited = json.loads(author_path.read_text(encoding="utf-8"))
    edited["axes"]["tempo"] = 72.0
    author_path.write_text(json.dumps(edited, indent=2), encoding="utf-8")
    label3, cached3 = live_batch.resolve_pack_path(author_path, cache_dir=cache_dir)
    assert label3 == "Oasis Raider"
    assert cached3 != cached1
    assert cached3.is_file()

    # Built-in name collision guard MUST still fail closed on `strategy-author.v1` files!
    for bad_name in ("SamurAI", "samurai", "EcoBoomer"):
        spoof_author = tmp_path / f"spoof_{bad_name.lower()}.author.json"
        assert (
            creator.main(
                [
                    "scaffold",
                    str(spoof_author),
                    "--name",
                    bad_name,
                    "--archetype",
                    "rush",
                    "--slot",
                    "caliph",
                ]
            )
            == 0
        )
        with pytest.raises(ValueError, match="reserved built-in personality name"):
            live_batch.resolve_pack_path(spoof_author, cache_dir=cache_dir)


# ---------------------------------------------------------------------------
# 2. Interleaved Complete Parent-Block Scheduling & `--map` Support
# ---------------------------------------------------------------------------


def test_league_schedule_interleaving_never_starves_modes_or_splits_blocks(tmp_path, monkeypatch):
    """Interleaved schedule covers 1v1/2v2/ffa4 in round-robin complete parent blocks and
    `select_complete_parent_blocks` never splits any parent block in half."""
    full_compact = live_batch.build_league_schedule(
        "vanilla",
        modes=("1v1", "2v2", "ffa4"),
        map_name="Green Haven Retraced",
        compact_ffa4=True,
    )
    assert all(sp.map_name == "Green Haven Retraced.map" for sp in full_compact)
    ok_fair, fair_errs = validate_schedule_fairness(full_compact)
    assert ok_fair, fair_errs

    def _assert_complete_parent_blocks(specs: list, *, require_three_order_ffa4: bool) -> None:
        by_pid: dict[str, list] = {}
        for sp in specs:
            by_pid.setdefault(sp.effective_parent_block_id, []).append(sp)
        for pid, blk in by_pid.items():
            assert len({sp.seed for sp in blk}) == 1, f"mismatched sibling seeds in {pid}"
            assert len({sp.attempt_id for sp in blk}) == len(blk), f"duplicate attempt_id in {pid}"
            ok_p, errs_p = validate_parent_block_fairness(
                blk, require_three_order_ffa4=require_three_order_ffa4
            )
            assert ok_p, f"{pid}: {errs_p}"

    _assert_complete_parent_blocks(full_compact, require_three_order_ffa4=False)

    # Check round-robin parent-block order: first 3 parent blocks are 1v1, 2v2, ffa4!
    block_modes: list[str] = []
    seen_pids: set[str] = set()
    for sp in full_compact:
        pid = sp.effective_parent_block_id
        if pid not in seen_pids:
            seen_pids.add(pid)
            block_modes.append(sp.mode)
    assert block_modes[:6] == ["1v1", "2v2", "ffa4", "1v1", "2v2", "ffa4"]

    # max_matches=10 -> 1v1(2) + 2v2(4) + ffa4(4) = 10 matches, ALL 3 modes, 0 split blocks!
    sel10 = live_batch.select_complete_parent_blocks(full_compact, 10)
    assert len(sel10) == 10
    assert {sp.mode for sp in sel10} == {"1v1", "2v2", "ffa4"}
    ok10, errs10 = validate_schedule_fairness(sel10)
    assert ok10, errs10
    _assert_complete_parent_blocks(sel10, require_three_order_ffa4=False)

    # Non-compact ffa4 (12 legs): max_matches=16 -> 0 split blocks; max_matches=18 -> all 3 modes!
    full_3ord = live_batch.build_league_schedule(
        "ascension", modes=("1v1", "2v2", "ffa4"), compact_ffa4=False
    )
    sel16 = live_batch.select_complete_parent_blocks(full_3ord, 16)
    assert len(sel16) == 16
    assert {sp.mode for sp in sel16} == {"1v1", "2v2"}
    ok16, errs16 = validate_schedule_fairness(sel16)
    assert ok16, errs16
    _assert_complete_parent_blocks(sel16, require_three_order_ffa4=True)

    sel18 = live_batch.select_complete_parent_blocks(full_3ord, 18)
    assert len(sel18) == 18
    assert {sp.mode for sp in sel18} == {"1v1", "2v2", "ffa4"}
    ok18, errs18 = validate_schedule_fairness(sel18)
    assert ok18, errs18
    _assert_complete_parent_blocks(sel18, require_three_order_ffa4=True)

    # Odd max_matches=3 on 1v1 MUST NOT split the 2nd 2-leg parent block!
    sched_1v1 = live_batch.build_league_schedule("vanilla", modes=("1v1",))
    sel3 = live_batch.select_complete_parent_blocks(sched_1v1, 3)
    assert len(sel3) == 2
    _assert_complete_parent_blocks(sel3, require_three_order_ffa4=True)

    # Gauntlet schedule & CLI also honor `--map` cleanly
    g_sched = live_batch.build_gauntlet_schedule(
        "vanilla",
        map_name="Green Haven Retraced",
        stages=("S1_1v3_Diverse_2k",),
    )
    assert len(g_sched) == 1
    assert g_sched[0]["map"] == "Green Haven Retraced.map"

    captured_gauntlet_kwargs: dict[str, object] = {}
    monkeypatch.setattr(
        live_batch,
        "run_live_gauntlet_batch",
        lambda **kw: captured_gauntlet_kwargs.update(kw) or {"ok": True},
    )
    assert (
        live_batch.main(
            [
                "gauntlet",
                "--instance",
                "hillclimb-vanilla",
                "--out-dir",
                str(tmp_path / "g_out"),
                "--map",
                "Green Haven Retraced",
                "--allow-dirty",
            ]
        )
        == 0
    )
    assert captured_gauntlet_kwargs["map_name"] == "Green Haven Retraced"


# ---------------------------------------------------------------------------
# 3. Creator `simulate-switches --gold` Option
# ---------------------------------------------------------------------------


def test_creator_simulate_switches_gold_tiers_and_all(tmp_path, capsys):
    """`creator simulate-switches --gold` inspects behavior across 0/2000/3000/10000 and `all`."""
    author_path = tmp_path / "gold_test.author.json"
    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                "Gold Tester",
                "--archetype",
                "siege",
            ]
        )
        == 0
    )

    # Single gold tiers (0, 2000, 3000, 10000)
    afford_by_gold: dict[int, int] = {}
    for g in (0, 2000, 3000, 10000):
        capsys.readouterr()
        rc = creator.main(["simulate-switches", str(author_path), "--gold", str(g), "--json"])
        assert rc == 0
        rep = json.loads(capsys.readouterr().out)
        assert rep["start_gold"] == g
        assert len(rep["scenarios"]) == 10
        assert all(row["gold"] == g for row in rep["scenarios"])
        assert all("economy_action" in row for row in rep["scenarios"])
        neutral = next(r for r in rep["scenarios"] if r["scenario"] == "neutral")
        afford_by_gold[g] = neutral["affordable_primary_units"]

    assert afford_by_gold[0] == 0
    assert afford_by_gold[0] < afford_by_gold[2000] < afford_by_gold[3000] < afford_by_gold[10000]

    # `--gold all --json`
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(author_path), "--gold", "all", "--json"]) == 0
    multi = json.loads(capsys.readouterr().out)
    assert multi["gold_tiers"] == [0, 2000, 3000, 10000]
    assert set(multi["tiers"].keys()) == {"0", "2000", "3000", "10000"}
    assert isinstance(multi["divergent_scenarios_across_gold"], list)

    # Human-readable output for `--gold all` and `--gold all --both-balances`
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(author_path), "--gold", "all"]) == 0
    txt_all = capsys.readouterr().out
    for g in (0, 2000, 3000, 10000):
        assert f"Start Gold Tier: {g}" in txt_all

    capsys.readouterr()
    assert (
        creator.main(
            ["simulate-switches", str(author_path), "--gold", "all", "--both-balances", "--json"]
        )
        == 0
    )
    both_all = json.loads(capsys.readouterr().out)
    assert both_all["both_balances"] is True
    for g in ("0", "2000", "3000", "10000"):
        assert set(both_all["tiers"][g]["balances"].keys()) == {"vanilla", "ascension"}
        assert both_all["tiers"][g]["start_gold"] == int(g)


# ---------------------------------------------------------------------------
# 4. Combat SSOT v2 Triple Parity (Unified Python == Toolkit Python == Toolkit JS)
# ---------------------------------------------------------------------------


def test_combat_ssot_v2_triple_parity_vanilla_ascension_calendar_and_combat_deltas():
    """Verify bit-for-bit `openshc-tools-ai.combat.v2` parity across Unified Python,
    OpenSHC-Tools-AI Python, and OpenSHC-Tools-AI JS ESM while keeping v1 100% unchanged!"""
    assert TOOLKIT_PROJECTION_VERSION == "openshc-tools-ai.v1"
    assert TOOLKIT_COMBAT_PROJECTION_VERSION == "openshc-tools-ai.combat.v2"

    # 1. Pinned v1 digests MUST remain 100% bit-for-bit unchanged
    assert toolkit_balance_fingerprint(VANILLA) == PINNED_V1_TOOLKIT_BALANCE_FP
    assert toolkit_physics_fingerprint(VANILLA) == PINNED_V1_TOOLKIT_PHYSICS_FP
    assert balance_fingerprint(VANILLA) == PINNED_V1_INTERNAL_BALANCE_FP
    assert physics_fingerprint(VANILLA) == PINNED_V1_INTERNAL_PHYSICS_FP

    v_payload = toolkit_combat_payload(VANILLA)
    assert v_payload["version"] == "openshc-tools-ai.combat.v2"
    assert len(v_payload["unit_range"]) == 11
    assert len(v_payload["unit_health"]) == 28
    assert len(v_payload["unit_speed_level"]) == 28
    assert len(v_payload["unit_arrow_damage"]) == 28
    assert len(v_payload["unit_xbow_damage"]) == 28
    assert len(v_payload["unit_stone_damage"]) == 28
    assert v_payload["siege_half_ammo"] is False

    v_combat_fp = toolkit_combat_fingerprint(VANILLA)
    assert len(v_combat_fp) == 16

    tb = _load_toolkit_balance()

    # Vanilla triple parity
    assert tb.VANILLA.balance_fingerprint == PINNED_V1_TOOLKIT_BALANCE_FP
    assert tb.VANILLA.physics_fingerprint == PINNED_V1_TOOLKIT_PHYSICS_FP
    assert tb.VANILLA.combat_fingerprint == v_combat_fp
    assert tb.combat_fingerprint(tb.VANILLA) == v_combat_fp
    js_v = _node_toolkit_v1_v2_digests(None)
    if js_v:
        assert js_v["balance"] == PINNED_V1_TOOLKIT_BALANCE_FP
        assert js_v["physics"] == PINNED_V1_TOOLKIT_PHYSICS_FP
        assert js_v["combat"] == v_combat_fp

    # 2. Combat-only delta overlays: v1 stays 100% unchanged, v2 changes identically across all 3!
    combat_deltas = [
        ("range_only_harcher", {"ranges": {"horse_archer_range": 40}}),
        ("hp_only_knight", {"units": {"European knight": {"health": 25000}}}),
        ("speed_only_swordsman", {"units": {"European swordsman": {"speedLevel": 2}}}),
        (
            "damage_only_arab_sword",
            {
                "units": {
                    "Arabian swordsman": {
                        "arrowDamage": 400,
                        "xbowDamage": 3200,
                        "stoneDamage": 210,
                    }
                }
            },
        ),
        ("siege_half_ammo_only", {"siege": {"enable_half_siege_ammo": True}}),
    ]
    seen_combat_fps = {v_combat_fp}
    for case_name, cfg in combat_deltas:
        u_mod = from_rebalancer_json(cfg, name=case_name)
        t_mod = tb.apply_rebalancer_overlay(tb.VANILLA, cfg, name=case_name, strict=True)

        # v1 MUST remain bit-for-bit identical to Vanilla!
        assert toolkit_balance_fingerprint(u_mod) == PINNED_V1_TOOLKIT_BALANCE_FP, case_name
        assert toolkit_physics_fingerprint(u_mod) == PINNED_V1_TOOLKIT_PHYSICS_FP, case_name
        assert t_mod.balance_fingerprint == PINNED_V1_TOOLKIT_BALANCE_FP, case_name
        assert t_mod.physics_fingerprint == PINNED_V1_TOOLKIT_PHYSICS_FP, case_name

        # v2 MUST diverge from Vanilla AND match bit-for-bit across Unified == Toolkit Py == JS!
        u_cfp = toolkit_combat_fingerprint(u_mod)
        assert u_cfp != v_combat_fp, case_name
        assert u_cfp == t_mod.combat_fingerprint, case_name
        seen_combat_fps.add(u_cfp)

        js_mod = _node_toolkit_v1_v2_digests(cfg, name=case_name)
        if js_mod:
            assert js_mod["balance"] == PINNED_V1_TOOLKIT_BALANCE_FP, case_name
            assert js_mod["physics"] == PINNED_V1_TOOLKIT_PHYSICS_FP, case_name
            assert js_mod["combat"] == u_cfp, case_name

    # All 5 combat deltas + Vanilla produced 6 distinct v2 combat digests!
    assert len(seen_combat_fps) == 6

    # 3. Real Ascension 1.2.0 triple parity
    if ASCENSION_JSON.is_file():
        asc_cfg = json.loads(ASCENSION_JSON.read_text(encoding="utf-8"))
        u_asc = from_rebalancer_file(str(ASCENSION_JSON), name="ascension_1.2.0")
        t_asc = tb.apply_rebalancer_overlay(
            tb.VANILLA, asc_cfg, name="ascension_1.2.0", strict=True
        )
        u_asc_cfp = toolkit_combat_fingerprint(u_asc)
        assert u_asc_cfp != v_combat_fp
        assert toolkit_balance_fingerprint(u_asc) == t_asc.balance_fingerprint
        assert toolkit_physics_fingerprint(u_asc) == t_asc.physics_fingerprint
        assert u_asc_cfp == t_asc.combat_fingerprint
        js_asc = _node_toolkit_v1_v2_digests(asc_cfg, name="ascension_1.2.0")
        if js_asc:
            assert js_asc["balance"] == toolkit_balance_fingerprint(u_asc)
            assert js_asc["physics"] == toolkit_physics_fingerprint(u_asc)
            assert js_asc["combat"] == u_asc_cfp
            assert js_asc["siege_half_ammo"] is True

    # 4. Real ChristmasCalendar 1.0.1 triple parity
    if CALENDAR_JSON.is_file():
        cal_cfg = json.loads(CALENDAR_JSON.read_text(encoding="utf-8"))
        u_cal = from_rebalancer_file(str(CALENDAR_JSON), name="christmas_calendar_1.0.1")
        t_cal = tb.apply_rebalancer_overlay(
            tb.VANILLA, cal_cfg, name="christmas_calendar_1.0.1", strict=True
        )
        u_cal_cfp = toolkit_combat_fingerprint(u_cal)
        assert u_cal_cfp != v_combat_fp
        assert toolkit_balance_fingerprint(u_cal) == t_cal.balance_fingerprint
        assert toolkit_physics_fingerprint(u_cal) == t_cal.physics_fingerprint
        assert u_cal_cfp == t_cal.combat_fingerprint
        js_cal = _node_toolkit_v1_v2_digests(cal_cfg, name="christmas_calendar_1.0.1")
        if js_cal:
            assert js_cal["balance"] == toolkit_balance_fingerprint(u_cal)
            assert js_cal["physics"] == toolkit_physics_fingerprint(u_cal)
            assert js_cal["combat"] == u_cal_cfp
            assert js_cal["siege_half_ammo"] is False


# ---------------------------------------------------------------------------
# 5. Wave 9.1 Regressions (Author operation_policy, Speed Alias, Dropped Modes)
# ---------------------------------------------------------------------------


def test_league_author_cache_preserves_distinct_operation_policies_and_warns_dropped_modes(
    tmp_path,
):
    """Astra P1 + Opus #4:
    1. Distinct author `fallback_choices` produce distinct cached league packs with sibling
       `operation_policy.json` that `ai/run.py` loads back cleanly (not `operation_policy=None`).
    2. `build_league_dry_run_report(max_matches=16)` explicitly reports `dropped_modes=['ffa4']`
       and emits a clear warning when full 12-leg ffa4 does not fit."""
    from ai import run as run_mod

    cache_dir = tmp_path / "pack_cache"
    seen_paths: set[Path] = set()
    seen_policies: set[str] = set()
    for choice in (
        "deny_replacements",
        "stabilize_economy",
        "fortify_keep",
        "counter_raid",
        "support_ally",
    ):
        author_path = tmp_path / f"pol_{choice}.author.json"
        assert (
            creator.main(
                [
                    "scaffold",
                    str(author_path),
                    "--name",
                    "Policy Carrier",
                    "--archetype",
                    "rush",
                    "--slot",
                    "caliph",
                ]
            )
            == 0
        )
        raw = json.loads(author_path.read_text(encoding="utf-8"))
        raw["fallback"] = choice
        author_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
        _label, mat_path = live_batch.resolve_pack_path(author_path, cache_dir=cache_dir)
        assert (mat_path.parent / "operation_policy.json").is_file()
        seen_paths.add(mat_path)
        loaded_pack, loaded_pol = run_mod._load_mind_pack(str(mat_path), None, 2)
        assert loaded_pack is not None and loaded_pol is not None
        seen_policies.add(json.dumps(loaded_pol, sort_keys=True))

    assert len(seen_paths) == 5
    assert len(seen_policies) == 5

    # Dry-run at default max_matches=16 explicitly flags dropped ffa4 mode!
    dry16 = live_batch.build_league_dry_run_report(
        instance="hillclimb-vanilla",
        modes=("1v1", "2v2", "ffa4"),
        max_matches=16,
        compact_ffa4=False,
    )
    assert "ffa4" in dry16["dropped_modes"]
    assert any("ffa4" in w and "18" in w for w in dry16["warnings"])

    dry18 = live_batch.build_league_dry_run_report(
        instance="hillclimb-vanilla",
        modes=("1v1", "2v2", "ffa4"),
        max_matches=18,
        compact_ffa4=False,
    )
    assert dry18["dropped_modes"] == []
    assert dry18["warnings"] == []


def test_combat_v2_speed_alias_and_toolkit_replace_preserve_combat_state():
    """Astra P1:
    1. `units['European swordsman']['speed'] = 2` matches Unified Python == Toolkit Python == JS.
    2. `dataclasses.replace(ascension, name='renamed')` preserves `combat` (ranges, HP, half-ammo)."""
    tb = _load_toolkit_balance()
    cfg = {"units": {"European swordsman": {"speed": 2}}}
    u_mod = from_rebalancer_json(cfg, name="speed_alias")
    t_mod = tb.apply_rebalancer_overlay(tb.VANILLA, cfg, name="speed_alias", strict=True)
    assert toolkit_combat_fingerprint(u_mod) == t_mod.combat_fingerprint
    assert toolkit_combat_fingerprint(u_mod) != toolkit_combat_fingerprint(VANILLA)
    js_mod = _node_toolkit_v1_v2_digests(cfg, name="speed_alias")
    if js_mod:
        assert js_mod["combat"] == toolkit_combat_fingerprint(u_mod)

    # dataclasses.replace preserves combat state cleanly!
    asc_like = tb.apply_rebalancer_overlay(
        tb.VANILLA,
        {"ranges": {"horse_archer_range": 40}, "siege": {"enable_half_siege_ammo": True}},
        name="asc_orig",
        strict=True,
    )
    renamed = dataclasses.replace(asc_like, name="asc_renamed")
    assert renamed.name == "asc_renamed"
    assert renamed.unit_range[74] == 40  # UT_A_HARCHER
    assert renamed.siege_half_ammo is True
    assert renamed.combat_fingerprint == asc_like.combat_fingerprint
    assert renamed.combat_fingerprint != tb.VANILLA.combat_fingerprint
