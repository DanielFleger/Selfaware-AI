"""Offline tests for the Stronghold Crusader Knowledge Corpus & CLI (`tools/shc_kb.py`)."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import shc_kb  # noqa: E402

CORPUS_DIR = REPO_ROOT / "docs" / "shc_corpus"
CLI_PATH = REPO_ROOT / "tools" / "shc_kb.py"


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI_PATH), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_corpus_files_exist_and_stay_under_5mb():
    expected = [
        "README.md",
        "WIKI_VS_OPENSHC_CORRECTIONS.md",
        "01_ECONOMY_AND_POPULARITY.md",
        "02_UNITS_AND_COUNTERS.md",
        "03_CASTLE_DEFENSE_AND_SIEGE.md",
        "04_AI_LORDS_AND_1VMANY_STRATEGY.md",
        "05_UCP3_CALENDAR_MODULES.md",
        "wiki_articles.json",
        "openshc_index.json",
    ]
    total_bytes = 0
    for name in expected:
        p = CORPUS_DIR / name
        assert p.is_file(), f"Missing corpus file: {p}"
        total_bytes += p.stat().st_size
    assert total_bytes < 5 * 1024 * 1024, f"Corpus too large: {total_bytes} bytes"

    wiki = json.loads((CORPUS_DIR / "wiki_articles.json").read_text(encoding="utf-8"))
    idx = json.loads((CORPUS_DIR / "openshc_index.json").read_text(encoding="utf-8"))
    assert wiki["total_articles"] >= 100
    assert idx["provenance"]["openshc_indexed_core_symbols"] >= 1000
    assert len(idx["units"]) >= 25
    assert len(idx["buildings"]) >= 50
    assert len(idx["mechanics"]) >= 12
    assert len(idx["ucp3_modules"]) >= 40


def test_search_subcommand_ranks_openshc_and_ucp3_and_wiki(capsys):
    rc = shc_kb.main(["--json", "search", "fear", "factor"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_matches"] > 0
    assert payload["results"][0]["source"] in {"mechanic", "corpus_doc", "openshc_cpp"}

    rc2 = shc_kb.main(["search", "smarter-walls"])
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "smarter-walls" in out2


@pytest.mark.parametrize(
    ("query", "expected_code", "v_hp", "a_hp"),
    [
        ("xbow", "UT_E_XBOW", 15000, 17500),
        ("23", "UT_E_XBOW", 15000, 17500),
        ("assassin", "UT_A_ASSASSIN", 15000, 12500),
        ("UT_E_SWORD", "UT_E_SWORD", 25000, 40000),
        ("trebuchet", "UT_S_TREBUCHET", 12000, 60000),
        ("horse archer", "UT_A_HARCHER", 10000, 15000),
    ],
)
def test_unit_subcommand_vanilla_and_ascension(capsys, query, expected_code, v_hp, a_hp):
    rc = shc_kb.main(["--json", "unit", query])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    u = data["unit"]
    assert u["code_name"] == expected_code
    assert u["vanilla"]["hp"] == v_hp
    assert u["ascension"]["hp"] == a_hp

    rc_text = shc_kb.main(["unit", query])
    assert rc_text == 0
    text = capsys.readouterr().out
    assert expected_code in text
    assert "Vanilla 1.41" in text and "Ascension 1.2.0" in text


def test_unit_list_and_unknown(capsys):
    assert shc_kb.main(["unit", "list"]) == 0
    assert "UT_E_ARCHER" in capsys.readouterr().out

    assert shc_kb.main(["unit", "nonexistent_dragon_999"]) == 1
    assert "Unit not found" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("query", "expected_code", "expected_emp"),
    [
        ("granary", "BT_GRANARY", 0),
        ("19", "BT_GRANARY", 0),
        ("mill", "BT_MILL", 3),
        ("round tower", "BT_TOWER5", 0),
        ("BT_BARRACKS", "BT_BARRACKS", 1),
    ],
)
def test_building_subcommand_stats(capsys, query, expected_code, expected_emp):
    rc = shc_kb.main(["--json", "building", query])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    b = data["building"]
    assert b["code_name"] == expected_code
    assert b["employees"] == expected_emp
    assert len(b["vanilla"]["cost_wsipg"]) == 5
    assert len(b["ascension"]["cost_wsipg"]) == 5

    assert shc_kb.main(["building", query]) == 0
    out = capsys.readouterr().out
    assert expected_code in out


@pytest.mark.parametrize(
    ("topic", "expected_phrase"),
    [
        ("fear", "recomputeAllFearFactors"),
        ("tax", "calculateTaxIncomeForPlayer"),
        ("food", "60%"),
        ("ale", "computeAleCoverage"),
        ("mill", "300"),
        ("market", "getSellResourceAmount"),
        ("siege", "TryAcquireAmmunitionOrPlanToBuyStone"),
        ("height", "targetZ - 30"),
        ("moat", "advanceMoatDigProgress"),
        ("tunneler", "UpdateTunneler"),
        ("assassin", "isTribeAllAssassins"),
        ("keep", "UpdateKeepStoneKeep"),
        ("scoring", "finalKillMatrix"),
    ],
)
def test_mechanic_subcommand_openshc_ground_truth(capsys, topic, expected_phrase):
    rc = shc_kb.main(["mechanic", topic])
    assert rc == 0
    out = capsys.readouterr().out
    assert expected_phrase in out

    rc_list = shc_kb.main(["mechanic", "list"])
    assert rc_list == 0
    assert "fear" in capsys.readouterr().out


def test_openshc_subcommand_live_and_offline_fallback(capsys, tmp_path):
    # Offline index fallback when OpenSHC dir is absent
    missing = tmp_path / "no_openshc_here"
    rc_off = shc_kb.main(
        ["--json", "--openshc-dir", str(missing), "openshc", "computeDamageFearFactorBonus"]
    )
    assert rc_off == 0
    off_data = json.loads(capsys.readouterr().out)
    assert off_data["mode"] == "index_fallback"
    assert any("computeDamageFearFactorBonus" in m["file"] for m in off_data["matches"])

    # Local directory scan against synthetic C++ fixture (100% offline, deterministic)
    fake_src = tmp_path / "fake_openshc" / "Game"
    fake_src.mkdir(parents=True)
    (fake_src / "Sample.cpp").write_text(
        "// FUNCTION: STRONGHOLDCRUSADER 0x00458940\nint getSellResourceAmount(int p) { return 50; }\n",
        encoding="utf-8",
    )
    rc_scan = shc_kb.main(
        [
            "--json",
            "--openshc-dir",
            str(tmp_path / "fake_openshc"),
            "openshc",
            "getSellResourceAmount",
        ]
    )
    assert rc_scan == 0
    scan_data = json.loads(capsys.readouterr().out)
    assert scan_data["mode"] in {"ripgrep", "python_scan"}
    assert len(scan_data["matches"]) == 1
    assert scan_data["matches"][0]["line"] == 2


def test_cli_subprocess_runs_fast_offline():
    t0 = time.perf_counter()
    proc = _run_cli("mechanic", "fear")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert proc.returncode == 0, proc.stderr
    assert "computeDamageFearFactorBonus" in proc.stdout
    # Generous upper bound for Windows Python process startup + query
    assert elapsed_ms < 2500.0
