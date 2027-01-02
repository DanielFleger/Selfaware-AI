"""Wave 8B Offline Regression Suite:
1. Economy farm-cap fix: profitable food chains are never capped at `pop/5 + 4`, while hunger override stays bounded (`ai/run.py`).
2. Live `_live_fight()` at `run.py` combat checks, early `picture["fight"]`/`picture["rules"]` in `sight()`, safe `fight`/`ranges` wiring into `situation.read` & `Scene`, and complete `PURPOSE_TEXT` (`ai/run.py`).
3. Creator CLI polish: free non-colliding default slot, `--slot`, built-in slot collision guard, `fair_human_strict` default, and `--both-balances` (`tools/creator.py`).
4. Governed League `--pack` & code-hash provenance: `league --pack`, `collect_code_provenance` clean vs dirty tracked git trees, and `--frozen` fail-closed dirty-tree guard (`tools/league/live_batch.py`).
5. Strike reinforcement batching elapsed-time guard (`BATCH_MAX_HOLD = 1500`, `ai/brain/strike.py`).
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
import types
from pathlib import Path

import pytest

from ai import corpus, facts
from ai import run as run_mod
from ai.brain import army, economy, growth, siege, strike, works
from ai.mind.profile import validate_pack
from tools import creator
from tools.league import live_batch

REPO = Path(__file__).resolve().parent.parent


def _minimal_table() -> dict[str, dict[str, int]]:
    codes = (
        *run_mod.PLAN,
        *run_mod.COMFORTS,
        *run_mod.SAFETY,
        *run_mod.STORES,
        run_mod.ENGINEERS_GUILD,
    )
    return {
        code: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, code in enumerate(dict.fromkeys(codes))
    }


def _make_player(*, slot: int = 2, rules=None) -> run_mod.Player:
    table = _minimal_table()
    p = run_mod.Player(
        lambda _c: [],
        table,
        lambda _f: "",
        lambda _m: None,
        slot=slot,
    )
    p.slot = slot
    p.home = (180, 180)
    p.trees = [(185, 185)]
    if rules is not None:
        p._set_rules(rules)
    p.cost = {code: 5 for code in p.types}
    p.price = {code: {"gold": 0, "wood": 5, "stone": 0, "iron": 0, "pitch": 0} for code in p.types}
    p.buying = {
        works.WOOD: 4,
        works.STONE: 14,
        works.FRUIT: 8,
        works.LEATHER: 25,
    }
    p.prices = {
        works.WOOD: 1.0,
        works.FRUIT: 4.0,
        works.STONE: 7.0,
        works.IRON: 23.0,
        works.HOPS: 4.0,
        works.WHEAT: 4.0,
        works.ALE: 10.0,
        works.BOWS: 15.0,
        works.CROSSBOWS: 30.0,
    }
    return p


def _modded_rules() -> corpus.LiveRuleset:
    hp = dict(corpus.VANILLA.unit_health)
    hp[facts.LORD] = 225000
    hp[facts.ARAB_ARCHER] = 9000
    ranges = dict(corpus.VANILLA.unit_range)
    ranges[facts.CROSSBOWMAN] = 40
    costs = dict(corpus.VANILLA.unit_gold_cost)
    costs[facts.ASSASSIN] = 80
    return dataclasses.replace(
        corpus.VANILLA,
        name="wave8b_test_mod",
        unit_gold_cost=costs,
        unit_health=hp,
        unit_range=ranges,
    )


# ---------------------------------------------------------------------------
# 1. Economy Farm-Cap Fix (`ai/run.py`)
# ---------------------------------------------------------------------------


def test_profitable_food_chain_is_never_capped_while_hunger_override_stays_bounded():
    """Food farms winning naturally on earnings are NEVER suppressed past `pop/5 + 4`,
    whereas hunger override stops forcing low-earning farms once `total_food_farms >= food_hungry_cap`."""
    p = _make_player(slot=2)
    p.has_site = lambda _code: True
    p.trial_month = 0  # avoid new trials interfering with earnings ranking

    # Pop 30 -> food_hungry_cap = max(8, 30 // 5 + 4) = 10.
    # Start with 12 standing apple farms (above cap!).
    base_state = {
        "wood": 50,
        "population": 30,
        "housing": 42,
        "peasants": 4,
        "open_jobs": 0,
        "have": {
            growth.GRANARY: 1,
            economy.MARKET: 1,
            growth.HUT: 4,
            growth.APPLE_FARM: 12,
        },
        "workers": {growth.HUT: 4, growth.APPLE_FARM: 12},
    }
    base_pic = {
        "tick": 100,
        "gold": 500,
        "wood": 50,
        "stone": 20,
        "food": 100,
        "population": 30,
        "rations": 2,
        "tax_level": 3,
        "popularity": 75,
        "goods": {works.WOOD: 50, works.FRUIT: 100},
        "buildings": {p.types[growth.HUT]: 4, p.types[growth.APPLE_FARM]: 12},
        "enemies": [],
        "units": {},
        "approaching": {},
        "threats": {},
        "hostile": {},
        "home_kinds": {},
        "approaching_kinds": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
    }

    # (a) Apple farming wins on pure earnings (40 vs woodcutter 10) -> NOT throttled at 12 >= 10!
    p.known = {works.FRUIT: 40.0, works.WOOD: 10.0, works.HOPS: 4.0, works.WHEAT: 3.0}
    chosen = p.choice(base_pic, base_state)
    assert chosen == (growth.APPLE_FARM, works.FRUIT, "worth")

    # (b) Castle is hungry, but apple farming earns LESS than woodcutter (2 vs 10):
    #     - Below cap (6 farms < 10): hunger override forces BT_APPLEFARM (why="food").
    #     - At/above cap (12 farms >= 10): hunger override is bounded, so BT_WOODCUTTERSHUT wins!
    p.known = {works.FRUIT: 2.0, works.WOOD: 10.0, works.HOPS: 1.0, works.WHEAT: 1.0}
    p.hungry = lambda _pic: True

    below_cap_state = {
        **base_state,
        "have": {**base_state["have"], growth.APPLE_FARM: 6},
    }
    chosen_below = p.choice(base_pic, below_cap_state)
    assert chosen_below == (growth.APPLE_FARM, works.FRUIT, "food")

    chosen_above = p.choice(base_pic, base_state)
    assert chosen_above == (growth.HUT, works.WOOD, "worth")


# ---------------------------------------------------------------------------
# 2. Live `_live_fight()`, Early `sight()` Wiring, `situation.read`/`Scene` & `PURPOSE_TEXT`
# ---------------------------------------------------------------------------


def test_purpose_text_includes_siege_and_tribute_matching_record_purposes():
    assert "siege" in run_mod.PURPOSE_TEXT and run_mod.PURPOSE_TEXT["siege"]
    assert "tribute" in run_mod.PURPOSE_TEXT and run_mod.PURPOSE_TEXT["tribute"]
    assert set(run_mod.PURPOSE_TEXT) == set(run_mod.record.PURPOSES)


def test_sight_sets_early_fight_and_rules_and_wires_live_fight_into_read_scene_and_combat(
    monkeypatch,
):
    mod_rules = _modded_rules()
    p = _make_player(slot=2, rules=mod_rules)
    expected_fight = p._live_fight()
    assert expected_fight is not army.FIGHT
    assert expected_fight["health"][facts.LORD] == 225000
    assert expected_fight["reach"][facts.CROSSBOWMAN] == 40

    # 1. sight() and foe_near() pass live fight + ranges safely to situation.read when accepted
    captured_reads: list[dict] = []
    real_read = run_mod.situation.read

    def _kw_read(
        view, units, keeps, me, moves=None, stuck=(), lords=(), *, fight=None, ranges=None
    ):
        captured_reads.append({"fight": fight, "ranges": ranges})
        return real_read(view, units, keeps, me, moves, stuck, lords)

    monkeypatch.setattr(run_mod.situation, "read", _kw_read)

    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 500
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 50
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 40
    view = {
        "view": run_mod.MATCH_VIEW,
        "tick": 120,
        "seed": 12345,
        "map": "Test",
        "players": [
            {"slot": 1, "team": 1, "goods": [0] * 24},
            {
                "slot": 2,
                "team": 2,
                "popularity": 7500,
                "population": 20,
                "housing": 32,
                "tax_level": 3,
                "rations": 2,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "goods": goods,
            },
        ],
        "buildings": {"2:26": 1, "2:19": 1},
        "units": {},
    }
    p.castles = {1: (280, 180), 2: (180, 180)}
    p.standing = lambda _v: {1: (280, 180), 2: (180, 180)}
    seen = {
        "tick": 120,
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "state",
                "walk_x",
                "walk_y",
                "health",
                "melee_target",
            ],
            "rows": [[1, 2, facts.LORD, 180, 180, 1, 180, 180, 225000, 0]],
        },
        "buildings": {"columns": ["number", "owner", "type", "x", "y", "health"], "rows": []},
    }

    pic = p.sight(view, seen)
    assert pic["fight"] is expected_fight
    assert pic["rules"] is mod_rules
    assert captured_reads and captured_reads[-1]["fight"] is expected_fight
    assert captured_reads[-1]["ranges"][facts.CROSSBOWMAN] == 40

    # foe_near() path (when not leading) also calls situation.read with live fight & ranges
    p.leads = lambda _v: False
    p.foe_near(view, pic, seen, (180, 180))
    assert len(captured_reads) == 2
    assert captured_reads[-1]["fight"] is expected_fight
    assert captured_reads[-1]["ranges"][facts.CROSSBOWMAN] == 40

    # 2. survey() passes live fight to roads.scene when supported
    scene_calls: list[dict] = []

    class _FakeRoads:
        map = object()
        lay = map

        def look(self, *_a, **_kw):
            pass

        def again(self, *_a, **_kw):
            pass

        def scene(self, hostile, kinds, lords, around, place=None, team=None, *, fight=None):
            scene_calls.append({"fight": fight})
            return "scene_ok"

    p.roads = _FakeRoads()
    pic["houses"] = {}
    p.survey(view, pic, seen)
    assert callable(pic["scene"])
    assert pic["scene"]() == "scene_ok"
    assert scene_calls and scene_calls[-1]["fight"] is expected_fight

    # 3. Both choice() (run.py:10340) and supply() (run.py:11341) pass _live_fight() to outmatched_at_home
    outmatched_fights: list[dict] = []

    def _spy_outmatched(picture, men, fight):
        outmatched_fights.append(fight)
        return False

    monkeypatch.setattr(run_mod.army.battle, "outmatched_at_home", _spy_outmatched)

    p.has_site = lambda _c: False
    choice_state = {
        "wood": 50,
        "population": 30,
        "housing": 42,
        "peasants": 18,
        "open_jobs": 0,
        "have": {growth.HUT: 4, growth.APPLE_FARM: 2},
        "workers": {growth.HUT: 4, growth.APPLE_FARM: 2},
    }
    choice_pic = {
        "tick": 200,
        "gold": 600,
        "wood": 50,
        "stone": 10,
        "food": 40,
        "population": 30,
        "rations": 2,
        "tax_level": 3,
        "popularity": 75,
        "goods": {works.WOOD: 50, works.FRUIT: 40},
        "buildings": {},
        "enemies": [1],
        "units": {},
        "approaching": {},
        "threats": {},
        "hostile": {},
    }
    p.choice(choice_pic, choice_state)
    assert outmatched_fights and outmatched_fights[-1] is expected_fight

    # supply() leather-pairing combat check at run.py:11341
    outmatched_fights.clear()
    p.hands = types.SimpleNamespace(buy=lambda _w: False)
    supply_pic = {
        "tick": 240,
        "blind": True,
        "gold": 500,
        "wood": 40,
        "stone": 0,
        "food": 40,
        "population": 20,
        "rations": 2,
        "goods": {works.CROSSBOWS: 6, works.LEATHER: 0, works.FRUIT: 40},
        "buildings": {
            economy.MARKET_TYPE: 1,
            siege.facts.BARRACKS_TYPE: 1,
            siege.facts.ARMOURY_TYPE: 1,
        },
        "enemies": [1],
        "threats": {},
        "hostile": {},
    }
    p.supply({"tick": 240, "buildings": {}}, supply_pic)
    assert outmatched_fights and outmatched_fights[-1] is expected_fight


# ---------------------------------------------------------------------------
# 3. Creator CLI Polish (`tools/creator.py`)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("archetype", sorted(creator.ARCHETYPE_PRESETS.keys()))
def test_creator_scaffold_defaults_non_colliding_slot_and_fair_human_strict(tmp_path, archetype):
    author_path = tmp_path / f"{archetype}.author.json"
    pack_path = tmp_path / f"{archetype}.pack.json"

    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                f"Custom {archetype.title()}",
                "--archetype",
                archetype,
            ]
        )
        == 0
    )
    author_raw = json.loads(author_path.read_text(encoding="utf-8"))
    assert author_raw["lobby_slot"] not in creator.BUILTIN_LOBBY_SLOTS
    assert author_raw["lobby_slot"] in creator.FREE_LOBBY_SLOTS
    assert author_raw["overrides"]["fairness_profile"] == "fair_human_strict"

    assert creator.main(["validate", str(author_path)]) == 0
    assert creator.main(["compile", str(author_path), "--out", str(pack_path)]) == 0
    pack = validate_pack(json.loads(pack_path.read_text(encoding="utf-8")))
    assert pack.lobby_slot == author_raw["lobby_slot"]
    assert pack.lobby_slot not in creator.BUILTIN_LOBBY_SLOTS
    assert pack.fairness_profile == "fair_human_strict"
    assert creator.main(["validate", str(pack_path)]) == 0


def test_creator_slot_flag_collision_guard_and_both_balances(tmp_path, capsys):
    # 1. Explicit free --slot propagates scaffold -> compile -> validate -> simulate-switches
    author_path = tmp_path / "desert_blade.author.json"
    pack_path = tmp_path / "desert_blade.pack.json"
    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                "Desert Blade",
                "--archetype",
                "rush",
                "--slot",
                "sultan",
            ]
        )
        == 0
    )
    assert creator.main(["compile", str(author_path), "--out", str(pack_path)]) == 0
    pack = validate_pack(json.loads(pack_path.read_text(encoding="utf-8")))
    assert pack.lobby_slot == "sultan"
    assert pack.fairness_profile == "fair_human_strict"

    # 2. Colliding --slot against ANY of the 5 built-in slots fails closed with clear error
    for reserved in ("abbot", "richard", "wolf", "saladin", "emir"):
        capsys.readouterr()
        rc = creator.main(
            [
                "scaffold",
                str(tmp_path / f"bad_{reserved}.json"),
                "--name",
                "Collider",
                "--slot",
                reserved,
            ]
        )
        err = capsys.readouterr().err
        assert rc != 0
        assert reserved in err and "collides" in err.lower()

    # 3. --allow-slot-collision emits clear stderr warning instead of silent overwrite
    capsys.readouterr()
    warn_path = tmp_path / "override_wolf.json"
    rc = creator.main(
        [
            "scaffold",
            str(warn_path),
            "--name",
            "Override Wolf",
            "--slot",
            "wolf",
            "--allow-slot-collision",
        ]
    )
    err = capsys.readouterr().err
    assert rc == 0
    assert "WARNING" in err and "wolf" in err

    # 4. simulate-switches --both-balances compares vanilla vs ascension cleanly
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(pack_path), "--both-balances", "--json"]) == 0
    comp = json.loads(capsys.readouterr().out)
    assert set(comp["balances"].keys()) == {"vanilla", "ascension"}
    assert len(comp["balances"]["vanilla"]["scenarios"]) == 10
    assert len(comp["balances"]["ascension"]["scenarios"]) == 10
    assert isinstance(comp["divergent_scenarios"], list)
    assert isinstance(comp["military_divergent_scenarios"], list)
    assert comp["military_divergent_scenarios"], (
        "expected Ascension vs Vanilla military/cost deltas"
    )
    assert comp["unit_gold_cost_deltas"], "expected real Ascension 1.2.0 unit gold deltas"
    assert comp["comparison_note"]


# ---------------------------------------------------------------------------
# 4. Governed League `--pack` & Clean-Tree / Code-Hash Provenance (`tools/league/live_batch.py`)
# ---------------------------------------------------------------------------


def _init_temp_git_repo(repo_dir: Path) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    git_base = ["git", "-C", str(repo_dir)]
    run_kw = {"check": True, "stdin": subprocess.DEVNULL, "capture_output": True, "timeout": 10.0}
    subprocess.run([*git_base, "-c", "init.defaultBranch=main", "init", "-q"], **run_kw)
    tracked = repo_dir / "module.py"
    tracked.write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run([*git_base, "add", "module.py"], **run_kw)
    subprocess.run(
        [
            *git_base,
            "-c",
            "user.email=test@example.com",
            "-c",
            "user.name=Wave8B Test",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.autocrlf=false",
            "commit",
            "-q",
            "--no-verify",
            "--no-gpg-sign",
            "-m",
            "initial",
        ],
        **run_kw,
    )
    return (repo_dir / ".git" / "refs" / "heads" / "main").read_text(encoding="utf-8").strip()


def test_collect_code_provenance_clean_vs_dirty(tmp_path):
    repo_dir = tmp_path / "mini_repo"
    head_sha = _init_temp_git_repo(repo_dir)

    # 1. Clean tracked repo (even with an untracked scratch file!) -> git_dirty=False, code_hash==git_head
    (repo_dir / "scratch_untracked.tmp").write_text("ignored\n", encoding="utf-8")
    prov_clean = live_batch.collect_code_provenance(repo_dir)
    assert prov_clean["git_head"] == head_sha
    assert prov_clean["git_dirty"] is False
    assert prov_clean["code_hash"] == head_sha
    assert prov_clean["dirty_files"] == []
    live_batch.enforce_frozen_clean_tree(prov_clean, frozen=True, allow_dirty=False)

    # 2. Modify tracked file -> git_dirty=True, code_hash is SHA-256 != git_head, changes with diff
    (repo_dir / "module.py").write_text("VALUE = 2\n", encoding="utf-8")
    prov_dirty1 = live_batch.collect_code_provenance(repo_dir)
    assert prov_dirty1["git_head"] == head_sha
    assert prov_dirty1["git_dirty"] is True
    assert prov_dirty1["code_hash"] != head_sha
    assert len(prov_dirty1["code_hash"]) == 64
    assert any("module.py" in entry for entry in prov_dirty1["dirty_files"])

    (repo_dir / "module.py").write_text("VALUE = 3\n", encoding="utf-8")
    prov_dirty2 = live_batch.collect_code_provenance(repo_dir)
    assert prov_dirty2["git_dirty"] is True
    assert prov_dirty2["code_hash"] != prov_dirty1["code_hash"]

    # 3. Direct frozen check on the dirty real repo fails closed with ValueError
    with pytest.raises(ValueError, match="dirty tracked git worktree"):
        live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=tmp_path / "out_league",
            frozen=True,
            repo_root=repo_dir,
        )


def test_frozen_competitive_runs_fail_closed_on_dirty_tree(tmp_path, monkeypatch):
    dirty_prov = {
        "git_head": "a" * 40,
        "git_dirty": True,
        "code_hash": "b" * 64,
        "dirty_files": ["1 .M N... 100644 100644 100644 0 0 ai/run.py"],
    }
    monkeypatch.setattr(live_batch, "collect_code_provenance", lambda _root=None: dirty_prov)

    with pytest.raises(ValueError, match="dirty tracked git worktree"):
        live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=tmp_path / "out_league",
            frozen=True,
        )
    with pytest.raises(ValueError, match="dirty tracked git worktree"):
        live_batch.run_live_gauntlet_batch(
            instance="hillclimb-vanilla",
            out_dir=tmp_path / "out_gauntlet",
            frozen=True,
        )
    with pytest.raises(ValueError, match="dirty tracked git worktree"):
        live_batch.main(
            [
                "league",
                "--instance",
                "hillclimb-vanilla",
                "--out-dir",
                str(tmp_path / "out_cli"),
            ]
        )

    # allow_dirty=True permits offline tests while preserving honest git_dirty=True provenance
    live_batch.enforce_frozen_clean_tree(dirty_prov, frozen=True, allow_dirty=True)


def test_league_accepts_custom_pack_builds_fair_blocks_and_wires_seat_profile(
    tmp_path, monkeypatch
):
    """End-to-end: scaffold+compile a custom ai-pack.v2 via `creator.py`, schedule it via
    `build_league_schedule(..., packs=[custom])` across 1v1/2v2/ffa4, and run a mocked
    `run_live_league_batch` + `live_batch.main(["league", "--pack", ...])` verifying
    `--seat-profile` + `code_provenance`."""
    import sys as sys_mod
    import time as time_mod
    from types import ModuleType

    from tools.league.schedule import validate_parent_block_fairness

    author_path = tmp_path / "caliph_custom.author.json"
    pack_path = tmp_path / "caliph_custom.pack.json"
    assert (
        creator.main(
            [
                "scaffold",
                str(author_path),
                "--name",
                "Caliph Custom",
                "--archetype",
                "rush",
                "--slot",
                "caliph",
            ]
        )
        == 0
    )
    assert creator.main(["compile", str(author_path), "--out", str(pack_path)]) == 0

    # 1. Schedule includes "Caliph Custom" in complete fairness-valid 1v1, 2v2, and ffa4 blocks
    sched = live_batch.build_league_schedule(
        "vanilla",
        modes=("1v1", "2v2", "ffa4"),
        compact_ffa4=True,
        packs=[pack_path],
    )
    by_mode = {m: [sp for sp in sched if sp.mode == m] for m in ("1v1", "2v2", "ffa4")}
    for mode, specs in by_mode.items():
        assert specs, f"expected scheduled specs for {mode}"
        assert any(any(s.agent_id == "Caliph Custom" for s in sp.seats) for sp in specs), (
            f"Caliph Custom missing from {mode} schedule"
        )
        by_parent: dict[str, list] = {}
        for sp in specs:
            by_parent.setdefault(sp.effective_parent_block_id, []).append(sp)
        for pid, block_specs in by_parent.items():
            # Sibling legs in a parent block share the same matched seed with distinct attempt IDs
            assert len({sp.seed for sp in block_specs}) == 1
            assert len({sp.attempt_id for sp in block_specs}) == len(block_specs)
            ok, reason = validate_parent_block_fairness(block_specs, require_three_order_ffa4=False)
            assert ok, f"{mode} block {pid} failed fairness check: {reason}"

    # 2. Mocked run_live_league_batch with custom --pack passes --seat-profile and writes code_provenance
    head_sha = "c" * 40
    clean_prov = {
        "git_head": head_sha,
        "git_dirty": False,
        "code_hash": head_sha,
        "dirty_files": [],
    }
    inst_dir = tmp_path / "inst"
    bridge_dir = inst_dir / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    out_dir = tmp_path / "league_custom_out"
    permit = tmp_path / "permit.json"
    permit.write_text(json.dumps({"remaining": 5, "verbraucht": False}), encoding="utf-8")

    launched_ai_cmds: list[list[str]] = []
    match_state: dict[str, object] = {"snaps": [], "idx": 0, "leg_no": 0}

    class _FakeChannel:
        def freigeben(self):
            pass

    fake_shc = ModuleType("selfaware.game.ucp.shc")
    fake_shc.HAUPTMENUE = 1
    fake_shc.LOBBY = 2
    fake_shc.share_channel = lambda: _FakeChannel()
    fake_shc.zustand = lambda: {"ansicht": 1}
    fake_shc.menue = lambda: None
    fake_shc.until_screen = lambda _s: None
    fake_shc.lesen = lambda _a: {live_batch.ADDR_AUSGLEICH: 3}

    def _goods24(gold: int) -> list[int]:
        g = [0] * 24
        g[1], g[3], g[9], g[14] = 80, 40, 20, gold
        return g

    def _fake_senden(cmds):
        for cmd in cmds:
            if isinstance(cmd, dict) and cmd.get("eigenesGefecht"):
                p_seed = int(cmd["saat"]["partie"])
                kis = list(cmd["kis"])
                teams = list(cmd["teams"])
                leg_no = int(match_state["leg_no"])
                match_state["leg_no"] = leg_no + 1
                t1 = {
                    "tick": 1,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 0,
                    "cost": {"n": 2, "last": 200, "max": 250, "sum": 400},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "goods": _goods24(2000),
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "goods": _goods24(2000),
                        },
                    ],
                }
                term = {
                    "tick": 12000 + leg_no * 400,
                    "view": 14,
                    "map": "Green Haven",
                    "seed": p_seed,
                    "game_over": 1,
                    "cost": {"n": 500, "last": 210, "max": 350, "sum": 90000},
                    "seats_kept": 2,
                    "players": [
                        {"slot": 1, "human_entry": -1, "current_ai": 0, "alive": 0},
                        {
                            "slot": 2,
                            "team": teams[0],
                            "corner": 0,
                            "human_entry": 1,
                            "current_ai": kis[0],
                            "alive": 1 if leg_no == 0 else 0,
                            "winning_team": 1 if leg_no == 0 else 0,
                            "lord_killed_by": 0 if leg_no == 0 else 3,
                        },
                        {
                            "slot": 3,
                            "team": teams[1],
                            "corner": 1,
                            "human_entry": 1,
                            "current_ai": kis[1],
                            "alive": 0 if leg_no == 0 else 1,
                            "winning_team": 0 if leg_no == 0 else 1,
                            "lord_killed_by": 2 if leg_no == 0 else 0,
                        },
                    ],
                }
                match_state["snaps"] = [t1, term]
                match_state["idx"] = 0
                match_state["looks_written"] = False
                (bridge_dir / "eye.json").write_text(json.dumps(t1), encoding="utf-8")

    fake_shc.senden = _fake_senden

    class _Proc:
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

    def _fake_popen(cmd, **_kw):
        cmd_list = [str(x) for x in cmd]
        if any("Stronghold Crusader.exe" in x for x in cmd_list):
            (inst_dir / "ucp3.log").write_text(
                "villagestudio aktiv\nApplied AI Options\n", encoding="utf-8"
            )
            (bridge_dir / "selfaware_engine_config.json").write_text(
                json.dumps({"fairness_mode": "fair_human_strict"}), encoding="utf-8"
            )
            return _Proc(4001)
        launched_ai_cmds.append(cmd_list)
        manifest_path = bridge_dir / live_batch.SEAT_MANIFEST_FILENAME
        manifest_doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        (bridge_dir / "seats.txt").write_text(
            str(manifest_doc["seats_txt"]) + "\n", encoding="ascii"
        )
        return _Proc(4002)

    def _step_eye(_path: Path):
        snaps = match_state["snaps"]
        idx = int(match_state["idx"])
        if snaps and idx < len(snaps):
            if not match_state.get("looks_written"):
                match_state["looks_written"] = True
                lines = []
                for tv in range(1, 13001, 100):
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 2, 10 Einheiten\n")
                    lines.append(f"LAGEBILD Tick {tv}: Spieler 3, 10 Einheiten\n")
                with (inst_dir / "ucp3.log").open("a", encoding="utf-8") as lf:
                    lf.writelines(lines)
            match_state["idx"] = idx + 1
            return snaps[idx]
        return None

    with monkeypatch.context() as mp:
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
        mp.setattr(live_batch, "_read_eye_safe", _step_eye)
        mp.setattr(live_batch, "graceful_stop_ai", lambda *_a, **_k: "graceful")
        mp.setattr(subprocess, "Popen", _fake_popen)
        mp.setattr(time_mod, "sleep", lambda _s: None)
        pkg_ucp = sys_mod.modules.get("selfaware.game.ucp")
        mp.setitem(sys_mod.modules, "selfaware.game.ucp.shc", fake_shc)
        if pkg_ucp is not None:
            mp.setattr(pkg_ucp, "shc", fake_shc, raising=False)
        summary = live_batch.run_live_league_batch(
            instance="hillclimb-vanilla",
            out_dir=out_dir,
            modes=("1v1",),
            packs=[pack_path],
            max_matches=2,
            max_ticks=24000,
            permit_path=permit,
            frozen=True,
        )

    # Both legs launched ai/run.py with --seat-profile for slot 2 (leg 0) and slot 3 (leg 1)!
    assert len(launched_ai_cmds) == 2
    assert f"2={pack_path.resolve()}" in launched_ai_cmds[0]
    assert f"3={pack_path.resolve()}" in launched_ai_cmds[1]
    assert summary["code_provenance"]["git_head"] == head_sha
    assert summary["code_provenance"]["git_dirty"] is False
    assert summary["code_provenance"]["code_hash"] == head_sha
    assert summary["custom_packs"] == {"Caliph Custom": str(pack_path.resolve())}
    assert summary["complete_blocks"] == 1
    assert "Caliph Custom" in summary["ratings"]

    # Reloaded ledger preserves code_provenance cleanly!
    reloaded_outs, _ = live_batch._load_outcomes_from_jsonl(out_dir / "outcomes.jsonl")
    assert len(reloaded_outs) == 2
    assert all(o.metadata["code_provenance"]["code_hash"] == head_sha for o in reloaded_outs)

    # 3. CLI `league --pack <custom_ai.json>` forwards packs + frozen + allow_dirty
    seen_cli_kwargs: dict[str, object] = {}

    def _fake_league_runner(**kwargs):
        seen_cli_kwargs.update(kwargs)
        return {"ok": True}

    monkeypatch.setattr(live_batch, "run_live_league_batch", _fake_league_runner)
    rc = live_batch.main(
        [
            "league",
            "--instance",
            "hillclimb-vanilla",
            "--out-dir",
            str(tmp_path / "cli_out"),
            "--modes",
            "1v1",
            "--pack",
            str(pack_path),
            "--pack",
            "SamurAI",
            "--allow-dirty",
        ]
    )
    assert rc == 0
    assert seen_cli_kwargs["packs"] == [str(pack_path), "SamurAI"]
    assert seen_cli_kwargs["frozen"] is True
    assert seen_cli_kwargs["allow_dirty"] is True


# ---------------------------------------------------------------------------
# 5. Elapsed-Time Guard for Strike Reinforcement Batching (`ai/brain/strike.py`)
# ---------------------------------------------------------------------------


def _strike_picture(men, *, tick=20000, means=None, **more):
    from tests.open_ground import Ground

    meadow = Ground((150, 140), (279, 269))
    home, keep, lord_at = (160, 200), (250, 200), (252, 202)
    at = men if isinstance(men, dict) else dict.fromkeys(men, home)
    s = {
        "me": 2,
        "tick": tick,
        "home": home,
        "keeps": {2: home, 4: keep},
        "enemies": [4],
        "positions": dict(at),
        "kinds": dict.fromkeys(at, facts.ASSASSIN),
        "army": {"melee": sorted(at), "ranged": [], "raiders": []},
        "idle": [],
        "threats": {},
        "approaching_kinds": {},
        "home_kinds": {},
        "hostile": {},
        "hostile_kinds": {},
        "lord_tiles": {4: lord_at},
        "enemy_lords": {4: 900},
        "defence_kinds": {4: {}},
        "field_kinds": {},
        "houses": {1: strike.raid.House(1, 4, facts.POST_TYPE, (254, 200))},
        "unreachable": {},
        "means": means,
    }
    s.update(more)
    s.setdefault("scene", meadow.looks(s))
    return s


def test_strike_reinforcement_elapsed_hold_guard_releases_after_batch_max_hold():
    """Opus Follow-Up #1: Even when `aims.wait` keeps estimating a short 80-tick recruit wait,
    waiting reinforcements NEVER sit idle for 6,000 ticks when recruits never actually arrive —
    they release cleanly at `BATCH_MAX_HOLD` (1500 ticks), and the timer resets on launch/held/rewind."""
    assert strike.BATCH_MAX_HOLD == 1500
    strikes = strike.Strikes()
    plan = strike.aims.Plan(
        None,
        strike.aims.Aim(4, "lord", 12, 500.0, 1000.0, waits=strike.SURVEY),
        12,
        0.5,
    )
    strikes.aims.choose = lambda *_a: plan
    optimistic_means = {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 80.0}

    # Initial squad of 6 departs and marches toward enemy 4
    first = list(range(101, 107))
    orders1 = strikes.decide(_strike_picture(first, tick=20000, means=optimistic_means))
    assert orders1 and strikes.out == set(first)
    marching = dict.fromkeys(first, (185, 200))

    # 1 lone reinforcement waits at home; aims.wait promises 80 ticks/man, yet 0 recruits arrive!
    # Must hold throughout [20040 .. 21539] (< 1500 ticks elapsed)
    for t in (20040, 20500, 21000, 21539):
        strikes.decide(
            _strike_picture(marching | {201: (160, 200)}, tick=t, means=optimistic_means)
        )
        assert 201 not in strikes.out, f"should still hold at tick {t} (elapsed={t - 20040})"
        assert strikes._batch_hold_since.get(4) == 20040

    # At tick 21540 (elapsed == 1500 == BATCH_MAX_HOLD): releases cleanly and clears hold timer!
    strikes.decide(
        _strike_picture(marching | {201: (160, 200)}, tick=21540, means=optimistic_means)
    )
    assert 201 in strikes.out
    assert 4 not in strikes._batch_hold_since

    # New waiting reinforcement 202 starts a fresh timer at tick 22000; held_at_home clears it!
    strikes.decide(
        _strike_picture(
            marching | {201: (185, 200), 202: (160, 200)}, tick=22000, means=optimistic_means
        )
    )
    assert 202 not in strikes.out
    assert strikes._batch_hold_since.get(4) == 22000

    strikes.decide(
        _strike_picture(
            marching | {201: (185, 200), 202: (160, 200)},
            tick=22200,
            means=optimistic_means,
            held_at_home=True,
        )
    )
    assert strikes._batch_hold_since == {}

    # Tick rewind clears stale hold timers so future timestamps never leak backward!
    strikes.decide(
        _strike_picture(
            marching | {201: (185, 200), 202: (160, 200)}, tick=22500, means=optimistic_means
        )
    )
    assert strikes._batch_hold_since.get(4) == 22500
    strikes.decide(
        _strike_picture(
            marching | {201: (185, 200), 202: (160, 200)}, tick=21000, means=optimistic_means
        )
    )
    assert strikes._batch_hold_since.get(4) == 21000


# ---------------------------------------------------------------------------
# 6. Wave 8.1 Regressions (Creator Ascension 1.2.0, Provenance Bypass, Pack Collision, Strike Aim=None)
# ---------------------------------------------------------------------------


def test_creator_ascension_unit_costs_match_real_ruleset_and_report_military_deltas(capsys):
    """Astra P1 #4 & Opus Must-Fix #1: creator uses exact Ascension 1.2.0 unit gold costs across
    all 18 units (matching `ascension_ai.json`) and surfaces real balance deltas clearly."""
    asc_costs = creator._balance_unit_gold_costs("ascension")
    # Every fallback entry matches real Ascension 1.2.0 exactly
    expected_asc = {
        5: 25,
        22: 10,
        23: 30,
        24: 5,
        25: 40,
        26: 20,
        27: 80,
        28: 160,
        29: 20,
        30: 100,
        37: 10,
        70: 60,
        71: 12,
        72: 12,
        73: 70,
        74: 75,
        75: 140,
        76: 125,
    }
    assert dict(creator._ASCENSION_120_UNIT_GOLD_COSTS) == expected_asc
    for uid, gold in expected_asc.items():
        assert asc_costs[uid] == gold, f"unit {uid}: got {asc_costs[uid]}, expected {gold}"

    # If sibling Ascension 1.2.0 JSON exists, verify 100% agreement with live rebalancer parser
    for cand in creator._ASCENSION_CONFIG_CANDIDATES:
        if cand.is_file():
            loaded = corpus.probe.from_rebalancer_file(str(cand), base=corpus.VANILLA)
            assert asc_costs == {int(k): int(v) for k, v in loaded.unit_gold_cost.items()}
            break

    # Sovereign `tight_budget` MUST report real non-zero `required_chest` (defence_chest_gold > 0)
    # and distinct Vanilla vs Ascension values (not hardcoded 0.0)!
    sovereign_json = REPO / "ai" / "personalities" / "sovereign" / "ai.json"
    sov_pack = validate_pack(json.loads(sovereign_json.read_text(encoding="utf-8")))
    sov_comp = creator.simulate_pack_switches_both_balances(sov_pack)
    v_tb = {r["scenario"]: r for r in sov_comp["balances"]["vanilla"]["scenarios"]}["tight_budget"]
    a_tb = {r["scenario"]: r for r in sov_comp["balances"]["ascension"]["scenarios"]}[
        "tight_budget"
    ]
    assert v_tb["defence_chest_gold"] > 0.0
    assert a_tb["defence_chest_gold"] > 0.0
    assert a_tb["defence_chest_gold"] != v_tb["defence_chest_gold"]
    assert "tight_budget" in sov_comp["military_action_divergent_scenarios"]
    assert v_tb["military_action"] != a_tb["military_action"]

    # Human-readable CLI output surfaces chest, military/economic divergence, cost deltas, and note
    capsys.readouterr()
    assert creator.main(["simulate-switches", str(sovereign_json), "--both-balances"]) == 0
    out = capsys.readouterr().out
    assert "Chest" in out
    assert "Divergent military/economics scenarios (vanilla vs ascension):" in out
    assert "Unit gold cost deltas" in out
    assert "tight_budget" in out
    assert "Note:" in out


def test_frozen_provenance_enforces_executing_repo_and_untracked_source_and_pack_collision(
    tmp_path, monkeypatch
):
    """Astra P1 #3 & P2 #2:
    1. Passing a clean decoy `--repo-root` MUST STILL fail closed when the executing checkout
       (`live_batch.REPO_ROOT`) is dirty (both league and gauntlet).
    2. Untracked source files under `ai/`, `src/`, `tools/`, `bridge/`, `crates/` mark the tree
       dirty and fold into `code_hash` (while outside-source scratch files remain ignored).
    3. Custom packs colliding case-insensitively with a built-in name (e.g., `SamurAI` / `samurai`)
       fail closed instead of dropping `--seat-profile` or colliding on AI ID `16`."""
    dirty_exec = tmp_path / "exec_repo"
    clean_decoy = tmp_path / "clean_decoy"
    _init_temp_git_repo(dirty_exec)
    _init_temp_git_repo(clean_decoy)

    # Dirty the executing checkout via an untracked source file under `ai/`!
    untracked_src = dirty_exec / "ai" / "injected_mod.py"
    untracked_src.parent.mkdir(parents=True, exist_ok=True)
    untracked_src.write_text("HACK = 1\n", encoding="utf-8")
    prov1 = live_batch.collect_code_provenance(dirty_exec)
    assert prov1["git_dirty"] is True
    assert any("ai/injected_mod.py" in entry for entry in prov1["dirty_files"])

    untracked_src.write_text("HACK = 2\n", encoding="utf-8")
    prov2 = live_batch.collect_code_provenance(dirty_exec)
    assert prov2["git_dirty"] is True
    assert prov2["code_hash"] != prov1["code_hash"]

    # Non-ASCII Unicode untracked source file (`ai/überblick.py`) MUST NOT slip past git quoting!
    unicode_repo = tmp_path / "unicode_exec_repo"
    _init_temp_git_repo(unicode_repo)
    assert live_batch.collect_code_provenance(unicode_repo)["git_dirty"] is False
    unicode_src = unicode_repo / "ai" / "überblick.py"
    unicode_src.parent.mkdir(parents=True, exist_ok=True)
    unicode_src.write_text("MOD = 1\n", encoding="utf-8")
    prov_u1 = live_batch.collect_code_provenance(unicode_repo)
    assert prov_u1["git_dirty"] is True
    assert any("ai/überblick.py" in entry for entry in prov_u1["dirty_files"])
    unicode_src.write_text("MOD = 2\n", encoding="utf-8")
    prov_u2 = live_batch.collect_code_provenance(unicode_repo)
    assert prov_u2["git_dirty"] is True
    assert prov_u2["code_hash"] != prov_u1["code_hash"]

    # Decoy `--repo-root` is clean, but executing REPO_ROOT is dirty -> BOTH runners fail closed!
    assert live_batch.collect_code_provenance(clean_decoy)["git_dirty"] is False
    for dirty_root in (dirty_exec, unicode_repo):
        monkeypatch.setattr(live_batch, "REPO_ROOT", dirty_root)
        with pytest.raises(ValueError, match="dirty tracked git worktree"):
            live_batch.run_live_league_batch(
                instance="hillclimb-vanilla",
                out_dir=tmp_path / "out_decoy_league",
                frozen=True,
                repo_root=clean_decoy,
            )
        with pytest.raises(ValueError, match="dirty tracked git worktree"):
            live_batch.run_live_gauntlet_batch(
                instance="hillclimb-vanilla",
                out_dir=tmp_path / "out_decoy_gauntlet",
                frozen=True,
                repo_root=clean_decoy,
            )

    # Custom pack colliding with built-in name (exact or case-insensitive) raises ValueError!
    builtin_samurai = live_batch.PACK_PATHS["SamurAI"]
    assert live_batch.resolve_pack_path(builtin_samurai) == ("SamurAI", builtin_samurai)
    raw_pack = json.loads(builtin_samurai.read_text(encoding="utf-8"))
    for bad_name in ("SamurAI", "samurai", "SOVEREIGN"):
        bad_file = tmp_path / f"spoof_{bad_name.lower()}.json"
        spoof = dict(raw_pack)
        spoof["name"] = bad_name
        bad_file.write_text(json.dumps(spoof), encoding="utf-8")
        with pytest.raises(ValueError, match="reserved built-in personality name"):
            live_batch.resolve_pack_path(bad_file)


def test_strike_clears_batch_hold_timer_when_aim_becomes_none():
    """Opus non-blocking note: when `aim` becomes `None`, `_batch_hold_since` clears so a long
    aimless gap starts a fresh hold timer instead of immediately firing on stale timestamps."""
    strikes = strike.Strikes()
    plan_with_aim = strike.aims.Plan(
        None,
        strike.aims.Aim(4, "lord", 12, 500.0, 1000.0, waits=strike.SURVEY),
        12,
        0.5,
    )
    plan_no_aim = strike.aims.Plan(None, None, 12, 0.5)
    optimistic_means = {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 80.0}

    strikes.aims.choose = lambda *_a: plan_with_aim
    first = list(range(101, 107))
    strikes.decide(_strike_picture(first, tick=20000, means=optimistic_means))
    marching = dict.fromkeys(first, (185, 200))

    # Start hold timer at tick 20040
    strikes.decide(
        _strike_picture(marching | {201: (160, 200)}, tick=20040, means=optimistic_means)
    )
    assert strikes._batch_hold_since.get(4) == 20040

    # Aim disappears -> timer MUST clear cleanly!
    strikes.aims.choose = lambda *_a: plan_no_aim
    strikes.decide(
        _strike_picture(marching | {201: (160, 200)}, tick=20500, means=optimistic_means)
    )
    assert strikes._batch_hold_since == {}

    # Aim returns 1,600 ticks later (tick 22100): MUST start a FRESH timer and hold, not fire!
    strikes.aims.choose = lambda *_a: plan_with_aim
    strikes.decide(
        _strike_picture(marching | {201: (160, 200)}, tick=22100, means=optimistic_means)
    )
    assert 201 not in strikes.out
    assert strikes._batch_hold_since.get(4) == 22100
