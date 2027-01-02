"""The package with which somebody else plays against SamurAI on his own PC (tools/windows/play_package)."""

import importlib.util
import json
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parent.parent / "tools" / "windows" / "play_package"


def load(name):
    spec = importlib.util.spec_from_file_location("play_" + name, FOLDER / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build, install = load("build"), load("install")
install.PROGRAM = str(FOLDER.parents[2])  # in the package her program lies beside install.py


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("a = 1 -- one\nb = 2", "a = 1\nb = 2"),
        ("--[[ two\nlines ]] c = 3", "\n c = 3"),
        ("--[==[ x ]] y ]==]d()", "d()"),
        ('e = "-- no comment" -- one', 'e = "-- no comment"'),
        ("f = 'it\\'s -- none' -- one", "f = 'it\\'s -- none'"),
        ("g = [[ -- none ]] -- one", "g = [[ -- none ]]"),
        ("h = t[i] - -1", "h = t[i] - -1"),
        ("--[ a line only\ni = 4", "\ni = 4"),
        ("return--[[c]]1", "return 1"),
        ("a--[[c]]--[[d]]b", "a b"),
    ],
)
def test_the_bridge_loses_its_comments_and_nothing_else(before, after):
    assert build.without_comments(before) == after


def test_a_file_that_names_a_folder_of_the_packer_is_found(monkeypatch):
    monkeypatch.setattr(build.os.path, "expanduser", lambda _: "C:/Users/somebody")
    files = {"a": b"C:\\Users\\Somebody\\x", "b": b"c:/users/somebody/x", "c": b"C:/Users/other/x"}
    assert sorted(set(build.private(files))) == ["a", "b"]


@pytest.fixture
def game(tmp_path):
    """A game folder with UCP and every extension she needs."""
    folder = tmp_path / "a game"
    modules = folder / "ucp" / "modules"
    modules.mkdir(parents=True)
    (folder / install.EXE).write_bytes(b"")
    (folder / install.UCP).write_bytes(b"")
    (folder / install.CONFIG).write_text("his own", encoding="utf-8")
    for name in needed():
        (modules / (name + ".zip")).write_bytes(b"")
    return folder


def needed():
    hers = install.character().MODULES
    return [*install.LOADED, *("%s-%s" % module for module in hers)]


def test_what_is_missing_is_named_and_nothing_is_changed(game, tmp_path, capsys):
    assert "not in this folder" in install.main([str(tmp_path)])
    (game / install.UCP).rename(tmp_path / install.UCP)
    assert "UCP 3 is not installed" in install.main([str(game)])
    (tmp_path / install.UCP).rename(game / install.UCP)
    (game / "ucp" / "modules" / "aiSwapper-1.3.0.zip").unlink()
    told = install.main([str(game)])
    assert "aiSwapper-1.3.0" in told and "Nothing was changed" in told
    assert (game / install.CONFIG).read_text(encoding="utf-8") == "his own"
    assert not (game / "ucp" / "villagestudio").exists()


def test_she_is_put_into_the_game_and_finds_it(game, tmp_path, monkeypatch):
    package = tmp_path / "package"
    (package / "VillageStudio" / "lib").mkdir(parents=True)
    bridge = package / "game" / "ucp" / "villagestudio"
    bridge.mkdir(parents=True)
    (bridge / "logik.lua").write_text("bridge", encoding="utf-8")
    (package / "game" / install.CONFIG).write_text("hers", encoding="utf-8")
    monkeypatch.setattr(install, "HERE", str(package))
    assert install.main([str(game)]) == 0
    assert (game / install.CONFIG).read_text(encoding="utf-8") == "hers"
    (kept,) = game.glob(install.CONFIG + ".before-samurai-*")
    assert kept.read_text(encoding="utf-8") == "his own"
    installed = game / "ucp" / "villagestudio"
    assert {"logik.lua", "eye.lua", "befehl.json"} <= {f.name for f in installed.iterdir()}
    assert list((game / "ucp" / "plugins").glob("Selfaware-AI-*/resources/ai/SamurAI/meta.json"))
    lists = json.loads((package / "VillageStudio/lib/instanzen.json").read_text(encoding="utf-8"))
    (one,) = lists["instanzen"]
    assert Path(lists["stamm"]) / one["ordner"] == game and one["name"] == lists["vorgabe"]


def test_installer_creates_missing_lib_dir_and_falls_back_without_tkinter(
    game, tmp_path, monkeypatch
):
    package = tmp_path / "fresh_pkg"
    bridge = package / "game" / "ucp" / "villagestudio"
    bridge.mkdir(parents=True)
    (bridge / "logik.lua").write_text("bridge", encoding="utf-8")
    (package / "game" / install.CONFIG).write_text("hers", encoding="utf-8")
    monkeypatch.setattr(install, "HERE", str(package))
    # VillageStudio/lib does NOT exist yet: put_in creates it cleanly
    assert install.main([str(game)]) == 0
    assert (package / "VillageStudio" / "lib" / "instanzen.json").is_file()

    # Without tkinter, ask() falls back to input()
    import builtins

    real_import = builtins.__import__

    def no_tk(name, *args, **kwargs):
        if name == "tkinter":
            raise ImportError("no tkinter")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_tk)
    monkeypatch.setattr(builtins, "input", lambda _prompt: '  "C:/Games/SHC"  ')
    assert install.ask() == "C:/Games/SHC"


def test_cmd_launchers_isolate_env_and_check_installation():
    play_cmd = (FOLDER / "Play.cmd").read_text(encoding="utf-8")
    install_cmd = (FOLDER / "Install.cmd").read_text(encoding="utf-8")
    assert "setlocal" in play_cmd.lower()
    assert 'set "SAMURAI_LOGS=%~dp0logs"' in play_cmd
    assert "instanzen.json" in play_cmd and "Install.cmd" in play_cmd
    assert "setlocal" in install_cmd.lower()


def test_the_settings_load_only_what_the_installer_asks_for():
    guide = (FOLDER / "HOW_TO_PLAY.md").read_text(encoding="utf-8")
    for name in needed():
        extension, version = name.rsplit("-", 1)
        assert "%s %s" % (extension, version) in " ".join(guide.split())
