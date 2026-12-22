"""The character installer's change to a UCP config (ai/character/install.py), without a game folder."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "ai" / "character" / "install.py"
spec = importlib.util.spec_from_file_location("character_install", PATH)
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


def vanilla():
    part = {
        "modules": {"winProcHandler": {"config": {}}, "graphicsApiReplacer": {"config": {"x": 1}}},
        "plugins": {},
        "load-order": [
            {"extension": "winProcHandler", "version": "1.0.0"},
            {"extension": "graphicsApiReplacer", "version": "1.3.0"},
            {"extension": "villagestudio", "version": "0.1.0"},
        ],
    }
    return {
        "meta": {"version": "1.0.0"},
        "active": True,
        "config-sparse": part,
        "config-full": dict(part),
    }


def order(cfg, part):
    return [e["extension"] for e in cfg[part]["load-order"]]


def test_the_abbots_texts_picture_and_castle_are_swapped_in_both_parts():
    cfg = install.merged(vanilla())
    for part in ("config-sparse", "config-full"):
        swap = cfg[part]["modules"]["aiSwapper"]["config"]["ai"]["abbot"]
        assert sorted(swap) == ["aiv", "lines", "portrait"]
        for entry in swap.values():
            assert entry == {
                "contents": {
                    "value": {
                        "name": "SamurAI",
                        "root": "ucp/plugins/Selfaware-AI-0.2.0/resources/ai/SamurAI/",
                        "active": True,
                    }
                }
            }
        assert cfg[part]["plugins"] == {"Selfaware-AI": {"config": {}}}


def test_what_the_swapper_needs_loads_before_it_and_the_plugin_last():
    names = order(install.merged(vanilla()), "config-full")
    needs = ["gmResourceModifier", "textResourceModifier", "aicloader", "files", "aivloader"]
    assert all(names.index(n) < names.index("aiSwapper") for n in needs)
    assert names.index("aiSwapper") < names.index("Selfaware-AI")
    assert names[-1] == "Selfaware-AI"
    assert len(names) == len(set(names))


def test_what_was_there_stays():
    before = vanilla()
    cfg = install.merged(before)
    assert cfg["config-full"]["modules"]["graphicsApiReplacer"] == {"config": {"x": 1}}
    kept = [n for n in order(cfg, "config-full") if n in order(before, "config-full")]
    assert kept == order(before, "config-full")
    assert before == vanilla()  # the given config itself is not changed


def test_running_it_twice_changes_nothing_more():
    once = install.merged(vanilla())
    assert install.merged(once) == once


def test_another_swap_in_the_config_is_kept():
    cfg = vanilla()
    other = {"lines": {"contents": {"value": {"name": "X", "root": "r/", "active": True}}}}
    cfg["config-full"]["modules"]["aiSwapper"] = {"config": {"ai": {"rat": other}}}
    ai = install.merged(cfg)["config-full"]["modules"]["aiSwapper"]["config"]["ai"]
    assert ai["rat"] == other and "abbot" in ai
