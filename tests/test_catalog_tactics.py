"""SamurAI's catalog of tactics (ai/catalog/tactics.json) holds together: every tactic is complete, names abilities that exist, and
the ones from Daniel's explanation of 25.12.2026 point at the entry of the lexicon that says the same."""

import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "ai" / "catalog"
LEXICON = Path(os.environ.get("SHC_LEXICON_PATH") or ROOT.parent / "shc-lexicon")
STATUS = {"idea", "computed", "tested", "track", "daniel"}


def load(name):
    return json.loads((CATALOG / name).read_text(encoding="utf-8"))


def test_every_tactic_is_complete_and_built_from_abilities_that_exist():
    abilities, tactics = load("abilities.json"), load("tactics.json")["tactics"]
    known = {ability["id"] for ability in abilities["abilities"]}
    assert len({tactic["id"] for tactic in tactics}) == len(tactics)
    for tactic in tactics:
        assert list(tactic) == list(tactics[0]), tactic["id"]
        assert tactic["area"] in abilities["areas"] and tactic["status"] in STATUS, tactic["id"]
        assert tactic["uses"] and set(tactic["uses"]) <= known, tactic["id"]
        for field in ("name", "when", "do", "effect", "source"):
            assert tactic[field].strip(), (tactic["id"], field)


def test_the_tactics_of_daniels_explanation_point_at_entries_the_lexicon_has():
    entries = LEXICON / "data" / "research" / "shc_wiki" / "army_rules.json"
    if not entries.exists():
        pytest.skip("the lexicon with part 11 is not on this computer")
    keys = {rule["key"] for rule in json.loads(entries.read_text(encoding="utf-8"))["rules"]}
    named = [
        reference.split()[1]
        for tactic in load("tactics.json")["tactics"]
        for reference in tactic["lexicon"]
        if reference.startswith("army_rules.json ")
    ]
    assert len(named) >= 20 and set(named) <= keys
    # nothing he explained is left without a tactic but the prices, the plain descriptions and what a unit cannot do
    without = keys - set(named)
    assert without == {
        "european_archer",
        "spearman",
        "swordsman",
        "engineer_and_tunneler",
        "siege_tower",
        "battering_ram",
    }
