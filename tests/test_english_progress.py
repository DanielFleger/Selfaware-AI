# -*- coding: utf-8 -*-
"""English stage 3 (#367): the number of names with a German word may only go down (configs/english_progress.json)."""

import io
import json

import pytest

from selfaware.tools.checks import english_progress as E


@pytest.fixture(scope="module")
def current_progress():
    return E.count()


def test_german_names_never_grow(current_progress):
    cfg = json.load(io.open(E.CONFIG, encoding="utf-8"))
    now = current_progress
    assert now["german_names"] <= cfg["german_names"], (
        now,
        "new German names - use English (docs/glossary.md)",
    )
    assert now["german_module_files"] <= cfg["german_module_files"], now


def test_progress_is_written_down_when_it_shrinks(current_progress):
    # a rename that lowers the count writes the new numbers in the same commit, so the meter shows real progress
    cfg = json.load(io.open(E.CONFIG, encoding="utf-8"))
    now = current_progress
    assert (now["german_names"], now["german_module_files"]) == (
        cfg["german_names"],
        cfg["german_module_files"],
    ), now


def test_counter_sees_german_and_ignores_english(tmp_path):
    (tmp_path / "lager_pruefen.py").write_text(
        "def stock_check(ziel_x, amount):\n    werte = 1\n    total = 2\n", encoding="utf-8"
    )
    got = E.count(str(tmp_path), words=["lager", "pruefen", "ziel", "werte"])
    assert got["german_module_files"] == 1
    assert got["german_names"] == 2  # ziel_x, werte - not stock_check, amount, total
