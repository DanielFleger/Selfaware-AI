"""tools/research/ai_lords.py: the 16 lords' values from the code match vanilla.json of UCP aicloader, and the check is not empty -
a falsified number or a name standing for a second number is reported (11.12.2026, wiki part 6 'KI-Gegner')."""

import json
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "research"))
import ai_lords  # noqa: E402

needs = pytest.mark.skipif(not os.environ.get("SELFAWARE_GHIDRA_EXPORT") or not os.path.exists(ai_lords.AICLOADER),
                           reason="decompiled export or Team-Liga install not on this computer")


def run(tmp_path, monkeypatch, change=None):
    orig = zipfile.ZipFile.read

    def read(self, name, *a):
        data = orig(self, name, *a)
        if change and name.endswith("vanilla.json"):
            v = json.loads(data)
            change(v["AICharacters"])
            return json.dumps(v).encode()
        return data

    monkeypatch.setattr(zipfile.ZipFile, "read", read)
    monkeypatch.setattr(ai_lords, "OUT", str(tmp_path / "ai_lords.json"))
    ai_lords.main()
    return json.load(open(tmp_path / "ai_lords.json", encoding="utf-8"))


@needs
def test_code_matches_vanilla(tmp_path, monkeypatch):
    d = run(tmp_path, monkeypatch)
    assert len(d["lords"]) == 16 and len(d["fields"]) == 169


@needs
def test_falsified_number_is_caught(tmp_path, monkeypatch):
    def change(chars):
        chars[4]["Personality"]["TaxesMax"] += 1

    with pytest.raises(SystemExit):
        run(tmp_path, monkeypatch, change)


@needs
def test_name_for_second_number_is_caught(tmp_path, monkeypatch):
    def change(chars):
        chars[7]["Personality"]["Farm1"] = "HopFarm"

    with pytest.raises(SystemExit):
        run(tmp_path, monkeypatch, change)
