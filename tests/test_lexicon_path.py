"""The SHC lexicon lives next to the repo (move 20.12.2026); a missing file must stop loudly, never read nothing."""

import os

import pytest

from selfaware import workspace


def test_default_lexicon_sits_next_to_the_repo():
    if "SHC_LEXICON_PATH" in os.environ:
        pytest.skip("SHC_LEXICON_PATH is set in this environment")
    assert workspace.LEXICON == os.path.abspath(os.path.join(workspace.ROOT, "..", "shc-lexicon"))


def test_lexicon_file_found(tmp_path, monkeypatch):
    target = tmp_path / "data" / "research" / "shc_wiki"
    target.mkdir(parents=True)
    (target / "essentials.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(workspace, "LEXICON", str(tmp_path))
    assert workspace.lexicon_file("data", "research", "shc_wiki", "essentials.json") == str(
        target / "essentials.json"
    )


def test_lexicon_file_missing_stops_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "LEXICON", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="SHC_LEXICON_PATH"):
        workspace.lexicon_file("data", "research", "shc_wiki", "essentials.json")
