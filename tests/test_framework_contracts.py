"""Framework unification contracts (modeled on Age-of-Trashcan facts/leaks & Marjapussi guards).

Proves four core architectural invariants across SamurAI:
1. Singleton module loader: `ai/_loader.py` and `sys.modules["samurai_*"]` ensure
   each `ai/brain/*.py` file executes at most ONCE and shares singleton state
   (`run.roads.ways is run.mason.ways`, `army.battle is strike.battle`, single
   shared `battle.FOUGHT`).
2. Lua <-> Python memory-layout contract: parses `ai/eye/eye.lua` constants and
   asserts exact equality against `ai/facts.py` and `ai/hands/hands.py`.
3. Fairness / information-leak contract: two `eye.json` views differing ONLY in
   hidden enemy state (enemy gold, goods, popularity, hidden assassins > 20 tiles
   away) produce 100% identical `situation.read()` output.
4. Catalog, `volley.rate`, cache-bound & Fire Thrower contracts: verifies
   `worths.json` (GOG + Steam 1.41 HD), `fight.json` <-> `facts.py`, `volley.rate`
   accuracy/reach-cap/no-leak, bounded LRU caches, and immutable defaults.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
AI_DIR = REPO / "ai"
CATALOG = AI_DIR / "catalog"

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ai import _loader, facts  # noqa: E402

# ---------------------------------------------------------------------------
# 1. Singleton loader invariants
# ---------------------------------------------------------------------------


def test_loader_beside_and_load_file_cache_singletons_and_clean_up_on_error(tmp_path):
    """`_loader.load_file` and `_loader.beside` cache under `samurai_<name>` and roll back on error."""
    counter = tmp_path / "execs.txt"
    mod_a = tmp_path / "alpha_probe.py"
    mod_a.write_text(
        "import sys\n"
        f"with open({str(counter)!r}, 'a', encoding='utf-8') as f: f.write('1\\n')\n"
        "REGISTERED_BEFORE_EXEC = sys.modules.get('samurai_alpha_probe') is not None\n"
        "VALUE = 42\n",
        encoding="utf-8",
    )
    mod_b = tmp_path / "beta_probe.py"
    mod_b.write_text("X = 1\n", encoding="utf-8")
    mod_bad = tmp_path / "broken_probe.py"
    mod_bad.write_text("raise RuntimeError('boom')\n", encoding="utf-8")

    keys = ("samurai_alpha_probe", "samurai_beta_probe", "samurai_broken_probe")
    try:
        first = _loader.beside(str(mod_b), "alpha_probe")
        second = _loader.beside(str(mod_b), "alpha_probe")
        third = _loader.load_file("samurai_alpha_probe", str(mod_a))
        assert first is second is third
        assert first.REGISTERED_BEFORE_EXEC is True
        assert counter.read_text(encoding="utf-8").splitlines() == ["1"]

        with pytest.raises(RuntimeError, match="boom"):
            _loader.beside(str(mod_b), "broken_probe")
        assert "samurai_broken_probe" not in sys.modules
    finally:
        for key in keys:
            sys.modules.pop(key, None)


def test_owned_brain_modules_share_singletons():
    """Loading owned brain modules through `_loader` reuses singletons across every dependency."""
    script = (
        "import importlib.util, os, sys\n"
        f"repo = {str(REPO)!r}\n"
        "sys.path.insert(0, repo)\n"
        "counts = {}\n"
        "orig = importlib.util.spec_from_file_location\n"
        "def tracked(name, location, *a, **kw):\n"
        "    if location is not None:\n"
        "        norm = os.path.normcase(os.path.abspath(str(location)))\n"
        "        counts[norm] = counts.get(norm, 0) + 1\n"
        "    return orig(name, location, *a, **kw)\n"
        "importlib.util.spec_from_file_location = tracked\n"
        "from ai import _loader\n"
        "brain = os.path.join(repo, 'ai', 'brain')\n"
        "mods = {}\n"
        "for name in ('volley', 'battle', 'garrison', 'situation', 'works', 'economy', 'growth', "
        "'ground', 'layout', 'shops', 'castle', 'march', 'joint', 'lookout', 'watch'):\n"
        "    mods[name] = _loader.load_file('samurai_' + name, os.path.join(brain, name + '.py'))\n"
        "assert mods['economy'].growth is mods['growth']\n"
        "assert mods['economy'].works is mods['growth'].works is mods['works']\n"
        "assert mods['battle'].volley is mods['volley']\n"
        "assert mods['situation'].watch is mods['watch']\n"
        "assert mods['battle'].numbers() is mods['battle'].numbers()\n"
        "dups = {p: c for p, c in counts.items() if c > 1}\n"
        "assert not dups, f'reloaded modules: {dups}'\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout


def test_run_py_loads_each_brain_module_at_most_once():
    """Loading `ai/run.py` + brain modules executes each `ai/brain/*.py` file at most ONCE."""
    script = (
        "import importlib.util, os, sys\n"
        f"repo = {str(REPO)!r}\n"
        "sys.path.insert(0, repo)\n"
        "brain_dir = os.path.normcase(os.path.abspath(os.path.join(repo, 'ai', 'brain')))\n"
        "exec_counts = {}\n"
        "orig = importlib.util.spec_from_file_location\n"
        "def tracked(name, location, *a, **kw):\n"
        "    spec = orig(name, location, *a, **kw)\n"
        "    if spec is not None and spec.loader is not None and location is not None:\n"
        "        norm = os.path.normcase(os.path.abspath(str(location)))\n"
        "        if os.path.normcase(os.path.dirname(norm)) == brain_dir:\n"
        "            orig_exec = spec.loader.exec_module\n"
        "            def counted(mod, _orig=orig_exec, _norm=norm):\n"
        "                exec_counts[_norm] = exec_counts.get(_norm, 0) + 1\n"
        "                return _orig(mod)\n"
        "            spec.loader.exec_module = counted\n"
        "    return spec\n"
        "importlib.util.spec_from_file_location = tracked\n"
        "from ai import _loader\n"
        "run = _loader.load_file('samurai_run', os.path.join(repo, 'ai', 'run.py'))\n"
        "assert run.roads.ways is run.mason.ways, 'roads.ways and mason.ways diverged'\n"
        "assert run.army.battle is run.army.strike.battle, 'army.battle and strike.battle diverged'\n"
        "assert run.army.battle.FOUGHT is run.army.strike.battle.FOUGHT, 'battle.FOUGHT not shared'\n"
        "assert run.army.FIGHT is run.army.strike.assassin.FIGHT, 'FIGHT table not shared'\n"
        "reloaded = {os.path.basename(p): n for p, n in exec_counts.items() if n > 1}\n"
        "assert not reloaded, f'brain modules executed more than once: {reloaded}'\n"
        "assert len(exec_counts) >= 15, f'expected brain modules tracked, got {len(exec_counts)}'\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout


# ---------------------------------------------------------------------------
# 2. Lua <-> Python memory-layout & Single Source of Truth contract
# ---------------------------------------------------------------------------


def _parse_eye_lua(text):
    """Extract numeric `local NAME = VALUE` constants and `local P = { ... }` offsets from eye.lua."""
    scalars = {}
    for name, raw in re.findall(
        r"^\s*local\s+([A-Z_][A-Z0-9_]*)\s*=\s*(0x[0-9A-Fa-f]+|\d+)", text, re.M
    ):
        scalars[name] = int(raw, 0)
    match = re.search(r"local\s+P\s*=\s*\{(.*?)\}", text, re.S)
    assert match, "Could not locate `local P = { ... }` table in ai/eye/eye.lua"
    player_offsets = {
        name: int(raw, 0)
        for name, raw in re.findall(
            r"([a-z_][a-z0-9_]*)\s*=\s*(0x[0-9A-Fa-f]+|\d+)", match.group(1)
        )
    }
    return scalars, player_offsets


def test_lua_python_memory_layout_contract():
    """`ai/eye/eye.lua`, `ai/facts.py`, and `ai/hands/hands.py` agree on every address and offset."""
    eye_text = (AI_DIR / "eye" / "eye.lua").read_text(encoding="utf-8")
    lua, player_off = _parse_eye_lua(eye_text)

    expected_lua_pairs = {
        "PLAYERS": facts.PLAYERS,
        "PLAYER_SIZE": facts.PLAYER_SIZE,
        "UNITS_STATE": facts.UNITS_STATE,
        "UNITS": facts.UNITS,
        "UNIT_SIZE": facts.UNIT_SIZE,
        "BUILDINGS": facts.BUILDINGS,
        "BUILDING_SIZE": facts.BUILDING_SIZE,
        "BUILDING_COUNT": facts.BUILDING_COUNT,
        "TICK": facts.TICK,
        "VIEW": facts.VIEW,
        "MATCH": facts.MATCH_VIEW,
        "FULL_ID": facts.FULL_ID,
        "CURRENT_AI": facts.CURRENT_AI,
        "SEED": facts.SEED,
        "TEAMS": facts.TEAMS,
        "GAME_OVER": facts.GAME_OVER,
        "PLAYER_ALIVE": facts.PLAYER_ALIVE,
        "MAP_NAME": facts.MAP_NAME,
        "GOODS": facts.GOODS_OFFSET,
    }
    for name, py_val in expected_lua_pairs.items():
        assert name in lua, f"Missing constant {name} in ai/eye/eye.lua"
        assert lua[name] == py_val, f"{name}: eye.lua={hex(lua[name])} != facts.py={hex(py_val)}"

    assert player_off["ai_type"] == facts.AI_TYPE_OFFSET
    assert player_off["at_fire"] == facts.AT_FIRE_OFFSET
    assert player_off["last_month_tax"] == facts.LAST_MONTH_TAX_OFFSET
    assert player_off["lord_killed_by"] == facts.LORD_KILLED_BY_OFFSET
    assert player_off["troops_lost"] == facts.TROOPS_LOST_OFFSET
    assert player_off["troops_killed"] == facts.TROOPS_KILLED_OFFSET

    hands = _loader.load_file("samurai_hands", str(AI_DIR / "hands" / "hands.py"))
    assert hands.PLAYER_DATA == hands.PLACES == facts.PLAYERS
    assert hands.PLAYER_SIZE == hands.PLACE_SIZE == facts.PLAYER_SIZE
    assert hands.UNITS == facts.UNITS
    assert hands.UNIT_SIZE == facts.UNIT_SIZE
    assert hands.GAME_TICK == facts.TICK
    assert hands.HUMAN_ENTRY == facts.FULL_ID
    assert hands.AI_TYPE == facts.AI_TYPE_OFFSET
    assert hands.AT_FIRE == facts.AT_FIRE_OFFSET
    assert hands.GOLD == facts.GOODS_OFFSET + facts.WARE_RT["GOLD"] * 4
    assert hands.MATCH_VIEW == facts.MATCH_VIEW
    assert hands.MAP_TILES == facts.MAP_TILES
    assert hands.SALE_PRICES == facts.SALE_PRICES
    assert hands.BUY_PRICES == facts.BUY_PRICES


def test_facts_ware_indexing_footprints_and_immutability():
    """Explicit 0-based vs 1-based ware indices, building footprints, and immutable mappings hold."""
    for name, rt in facts.WARE_RT.items():
        idx = facts.EYE_GOODS_INDEX[name]
        if isinstance(rt, tuple):
            assert idx == tuple(v - 1 for v in rt)
        else:
            assert idx == rt - 1

    # Building footprints match ways.SIDE including BT_PITCHRIG (6: 4)
    ways = _loader.load_file("samurai_ways", str(AI_DIR / "brain" / "ways.py"))
    assert facts.BUILDING_SIDE[6] == 4
    assert dict(facts.BUILDING_SIDE) == dict(ways.SIDE)

    # All core fact tables are immutable MappingProxyType instances
    for mapping in (
        facts.WARE_RT,
        facts.EYE_GOODS_INDEX,
        facts.BUILDING_SIDE,
        facts.RANGE,
        facts.PACE,
        facts.HEALTH,
        facts.MELEE,
        facts.ARROW,
        facts.ENGINES,
        facts.LORDS,
        facts.ASSASSINS,
    ):
        with pytest.raises(TypeError):
            mapping[9999] = 1


# ---------------------------------------------------------------------------
# 3. Fairness / information-leak contract (Age of Trashcan leaks.test.ts)
# ---------------------------------------------------------------------------


def _make_fairness_view(enemy_gold, enemy_good, enemy_pop, hidden_assassins_count):
    keeps = {1: (73, 207), 2: (131, 268), 3: (272, 139), 4: (322, 198)}
    teams = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 4, 7: 5, 8: 6}
    me = 2
    players = []
    for slot in range(1, 9):
        is_enemy = teams[slot] != teams[me]
        goods = [enemy_good if is_enemy else 0] * 24
        goods[facts.EYE_GOODS_INDEX["GOLD"]] = enemy_gold if is_enemy else 1200 + slot
        if not is_enemy:
            goods[facts.EYE_GOODS_INDEX["WOOD"]] = 50
            goods[facts.EYE_GOODS_INDEX["STONE"]] = 20
            goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 30
        players.append(
            {
                "slot": slot,
                "team": teams[slot],
                "popularity": enemy_pop * 100 if is_enemy else 8500,
                "population": (99 if enemy_pop else 12) if is_enemy else 20,
                "housing": (120 if enemy_pop else 16) if is_enemy else 26,
                "tax_level": (11 if enemy_gold else 3) if is_enemy else 5,
                "rations": (4 if enemy_good else 0) if is_enemy else 2,
                "pop_tax": (-600 if enemy_gold else 25) if is_enemy else -100,
                "pop_food": (200 if enemy_good else -200) if is_enemy else 100,
                "pop_crowding": (-100 if enemy_pop else 0) if is_enemy else 0,
                "pop_fear": (500 if enemy_pop else -500) if is_enemy else 0,
                "pop_ale": (200 if enemy_good else 0) if is_enemy else 0,
                "pop_religion": (200 if enemy_pop else 0) if is_enemy else 0,
                "pop_fair": 0,
                "goods": goods,
            }
        )
    view = {
        "tick": 1200,
        "players": players,
        "units": {
            "2:1": 4,
            "2:55": 1,
            "2:70": 6,
            "3:55": 1,
            "3:75": 8,
            "4:55": 1,
            "4:22": 10,
            f"4:{facts.ASSASSIN}": hidden_assassins_count,
        },
        "buildings": {"2:8": 1, "2:26": 1, "3:8": 1, "4:8": 1},
    }
    units = [
        {
            "nr": 1,
            "owner": 2,
            "type": facts.LORD,
            "x": keeps[2][0],
            "y": keeps[2][1],
            "health": 150000,
        },
        {"nr": 2, "owner": 2, "type": facts.ARAB_ARCHER, "x": keeps[2][0] + 2, "y": keeps[2][1]},
        {"nr": 10, "owner": 3, "type": facts.LORD, "x": keeps[3][0], "y": keeps[3][1]},
        {"nr": 11, "owner": 4, "type": facts.LORD, "x": keeps[4][0], "y": keeps[4][1]},
        {
            "nr": 20,
            "owner": 4,
            "type": facts.ARCHER,
            "x": keeps[4][0] - 5,
            "y": keeps[4][1],
            "health": 9999 if enemy_gold else 100,
            "target": 1 if enemy_gold else 0,
        },
    ]
    # Add enemy hidden assassins strictly > 20 tiles away from every unit of hers
    for i in range(hidden_assassins_count):
        units.append(
            {
                "nr": 500 + i,
                "owner": 4,
                "type": facts.ASSASSIN,
                "x": keeps[2][0] + facts.ASSASSIN_SEEN + 5 + (i % 10),
                "y": keeps[2][1] + facts.ASSASSIN_SEEN + 5 + (i // 10),
            }
        )
    return view, units, keeps, me


def _leaf_values(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _leaf_values(v)
    elif isinstance(obj, (list, tuple, set, frozenset)):
        for v in obj:
            yield from _leaf_values(v)
    else:
        yield obj


def test_situation_fairness_no_hidden_enemy_information_leaks():
    """Enemy hidden gold, goods, popularity, and hidden assassins (>20 tiles) never leak into `situation.read()`."""
    situation = _loader.load_file("samurai_situation", str(AI_DIR / "brain" / "situation.py"))

    view_low, units_low, keeps, me = _make_fairness_view(
        enemy_gold=0, enemy_good=0, enemy_pop=0, hidden_assassins_count=0
    )
    view_high, units_high, _, _ = _make_fairness_view(
        enemy_gold=999999, enemy_good=5000, enemy_pop=100, hidden_assassins_count=25
    )

    pic_low = situation.read(view_low, units_low, keeps, me)
    pic_high = situation.read(view_high, units_high, keeps, me)
    assert pic_low == pic_high
    leaves = set(_leaf_values(pic_high))
    assert 999999 not in leaves
    assert 5000 not in leaves
    assert 100.0 not in leaves

    # Counter-check: an assassin within <= 20 tiles IS visible to her soldiers
    visible_assassin = {
        "nr": 900,
        "owner": 4,
        "type": facts.ASSASSIN,
        "x": keeps[2][0] + facts.ASSASSIN_SEEN,
        "y": keeps[2][1],
    }
    pic_seen = situation.read(view_low, [*units_low, visible_assassin], keeps, me)
    assert 900 in pic_seen["hostile"]
    assert pic_seen["enemy_fighters"][4] == pic_low["enemy_fighters"][4] + 1


# ---------------------------------------------------------------------------
# 4. Catalog, volley.rate, cache-bound & Fire Thrower contracts
# ---------------------------------------------------------------------------


def test_worths_catalog_covers_both_gog_and_steam_141_hd():
    """`ai/catalog/worths.json` provides the measured vanilla prior for both GOG and Steam 1.41 HD."""
    worths_path = CATALOG / "worths.json"
    data = json.loads(worths_path.read_text(encoding="utf-8"))
    by_game: dict[str, dict[str, float]] = {}
    for entry in data["measured"]:
        by_game[entry["game"]] = entry["worth"]
        for alias in entry.get("same_code", ()):
            by_game[alias] = entry["worth"]
    assert by_game["vanilla:8383664"] == {"fruit": 12.8, "wood": 0.9}
    assert by_game["vanilla:8376320"] == {"fruit": 12.8, "wood": 0.9}
    run_mod = _loader.load_file("samurai_run_worths_check", str(AI_DIR / "run.py"))
    wares = {name: ware for ware, name in run_mod.works.ALL_NAMES.items()}
    expected_ids = {wares["fruit"]: 12.8, wares["wood"]: 0.9}
    assert run_mod.told(str(worths_path), "vanilla:8383664") == expected_ids
    assert run_mod.told(str(worths_path), "vanilla:8376320") == expected_ids


def test_fight_json_stats_match_facts_and_cached_loader():
    """`facts.load_fight()` parses `fight.json` once and matches every unit stat in the catalog."""
    raw = json.loads((CATALOG / "fight.json").read_text(encoding="utf-8"))
    assert facts.load_fight() is facts.load_fight()

    for kind_str, reach in raw["reach"].items():
        assert facts.RANGE[int(kind_str)] == reach
    for kind_str, pace in raw["pace"].items():
        assert facts.PACE[int(kind_str)] == pace
    for kind_str, hp in raw["health"].items():
        assert facts.HEALTH[int(kind_str)] == hp
    for kind_str, dmg in raw["arrow"].items():
        assert facts.ARROW[int(kind_str)] == dmg
    for kind_str, row in raw["melee"].items():
        for other_str, pts in row.items():
            assert facts.MELEE[int(kind_str)][int(other_str)] == pts
    for kind_str, engine in raw["engines"].items():
        kind = int(kind_str)
        assert kind in facts.ENGINES
        assert facts.ENGINES[kind]["health"] == engine["health"]
        assert facts.ENGINES[kind]["reach"] == engine["reach"]
        assert facts.HEALTH[kind] == engine["health"]
    assert dict(facts.LORDS) == {int(k): v for k, v in raw["lords"].items()}
    assert dict(facts.ASSASSINS) == {int(k): v for k, v in raw["assassins"].items()}


def test_volley_rate_reference_values_fire_thrower_cap_and_no_unbounded_cache():
    """`volley.rate()` matches reference values on floats, caps Fire Thrower at reach 11, and does not leak."""
    volley = _loader.load_file("samurai_volley", str(AI_DIR / "brain" / "volley.py"))

    # No unbounded functools.lru_cache wrapper leaking continuous float distances
    assert not hasattr(volley.rate, "cache_info")

    # Reference archer & scaled shooter curves across continuous floats
    archer_expected = [
        (0.0, 8.98),
        (5.5, 8.98),
        (8.0, 8.98),
        (8.01, 8.21),
        (14.0, 8.21),
        (14.5, 6.50),
        (20.0, 6.50),
        (25.3, 4.79),
        (28.0, 4.79),
        (33.7, 4.47),
        (36.0, 4.47),
        (41.2, 3.44),
        (44.0, 3.44),
        (50.9, 2.55),
        (54.0, 2.55),
        (54.01, 0.0),
        (80.0, 0.0),
    ]
    for far, base in archer_expected:
        assert volley.rate(facts.ARCHER, far) == pytest.approx(base)
        for kind in (facts.ARAB_ARCHER, facts.CROSSBOWMAN, facts.HORSE_ARCHER):
            assert volley.rate(kind, far) == pytest.approx(volley.HARDER[kind] * base)

    # Slinger curve
    for far, base in (
        (0.0, 6.78),
        (8.0, 6.78),
        (11.2, 6.19),
        (14.0, 6.19),
        (22.0, 5.6),
        (22.1, 0.0),
    ):
        assert volley.rate(facts.SLINGER, far) == pytest.approx(base)

    # Fire Thrower (76): reach cap 11 (fixes overflow bug where far=20..54 returned non-zero!)
    assert volley.rate(facts.FIRE_THROWER, 5.0) == pytest.approx(17.6 * 8.98)
    assert volley.rate(facts.FIRE_THROWER, 8.0) == pytest.approx(17.6 * 8.98)
    assert volley.rate(facts.FIRE_THROWER, 11.0) == pytest.approx(17.6 * 8.21)
    for far in (11.01, 12.0, 20.0, 35.0, 54.0):
        assert volley.rate(facts.FIRE_THROWER, far) == 0.0

    # Calling with 10,000 unique floats exercises no hidden cache
    total = sum(volley.rate(facts.ARCHER, i * 0.005) for i in range(10000))
    assert total > 0.0


def test_battle_fought_bounded_lru_and_escort_and_joint_hygiene(monkeypatch):
    """Bounded caches in `battle.FOUGHT` & `escort._outcome`, `escort` reach/avoided fixes, immutable `Home.lords`."""
    battle = _loader.load_file("samurai_battle", str(AI_DIR / "brain" / "battle.py"))
    escort = _loader.load_file("samurai_escort", str(AI_DIR / "brain" / "escort.py"))
    joint = _loader.load_file("samurai_joint", str(AI_DIR / "brain" / "joint.py"))

    # battle.FOUGHT preserves dict interface and uses bounded LRU (no full-clear cliff)
    assert isinstance(battle.FOUGHT, dict)
    saved_fought = battle.FOUGHT.copy()
    try:
        battle.FOUGHT.clear()
        monkeypatch.setattr(battle, "REMEMBERS", 4)
        table = battle.numbers()
        for n in range(1, 7):
            battle.fight({facts.ARAB_SWORDSMAN: n}, {facts.SLAVE: 1}, table)
        assert len(battle.FOUGHT) == 4
        # Oldest entries (1, 2) evicted, newest entries (3..6) kept
        kept_counts = {key[2][0][1] for key in battle.FOUGHT}
        assert kept_counts == {3, 4, 5, 6}
    finally:
        battle.FOUGHT.clear()
        battle.FOUGHT.update(saved_fought)

    # escort._outcome has bounded maxsize=4096
    assert escort._outcome.cache_info().maxsize == 4096

    # escort.Escort.avoided prunes expired ticks on decide()
    e = escort.Escort()
    e.avoided = {101: 500, 102: 1500}
    empty_s = {"tick": 1000, "positions": {}, "kinds": {}, "enemies": []}
    e.decide(empty_s, [], lambda _enemy: {}, [], lambda _u: True)
    assert e.avoided == {102: 1500}

    # escort.Escort._harm respects Fire Thrower reach (11), not assassin visibility (20)
    house = type("H", (), {"corner": (100, 100), "health": 100, "kind": 32})()
    s_far = {"hostile_kinds": {99: facts.FIRE_THROWER}}
    assert escort.Escort._harm(s_far, [99], {99: (115, 100)}, [house]) == 0.0
    assert escort.Escort._harm(s_far, [99], {99: (110, 100)}, [house]) > 0.0

    # joint.Home.lords default is immutable and equals {}
    h1, h2 = joint.Home(5, (10, 10)), joint.Home(6, (20, 20))
    assert h1.lords == {} and h2.lords == {}
    with pytest.raises(TypeError):
        h1.lords[1] = 0.5


def test_building_table_honors_village_studio_env_var(tmp_path, monkeypatch):
    """`ai.run.building_table()` must honor `SELFAWARE_VILLAGE_STUDIO_PATH` (CI layout `ci-deps/VillageStudio`)."""
    fake_vs = tmp_path / "ci-deps" / "VillageStudio"
    (fake_vs / "lib").mkdir(parents=True)
    (fake_vs / "lib" / "gebaeude.json").write_text(
        json.dumps(
            {
                "gebaeude": {
                    "52": {"mapper": 52, "b": 5, "laufzeit": 3, "laufzeitName": "BT_STOCKPILE"}
                }
            }
        ),
        encoding="utf-8",
    )
    run_mod = _loader.load_file("samurai_run_vs_env_check", str(AI_DIR / "run.py"))
    # Point REPO to an isolated directory that has NO sibling ../VillageStudio
    isolated_repo = tmp_path / "isolated_checkout"
    isolated_repo.mkdir()
    monkeypatch.setattr(run_mod, "REPO", str(isolated_repo))
    monkeypatch.setenv("SELFAWARE_VILLAGE_STUDIO_PATH", str(fake_vs))
    table = run_mod.building_table()
    assert table["BT_STOCKPILE"]["mapper"] == 52
    assert table["BT_STOCKPILE"]["b"] == 5
