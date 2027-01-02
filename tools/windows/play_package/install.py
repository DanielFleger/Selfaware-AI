"""Put SamurAI into a copy of Stronghold Crusader. Only Python's own library is needed.

    py -3 install.py [game folder]          without a folder a window asks for it

The folder has to hold Stronghold Crusader 1.41 with UCP 3 installed. Take a copy of the game for it: UCP's settings in that
folder are replaced (the old ones are kept beside them)."""

import datetime
import importlib.util
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.join(HERE, "Selfaware-AI")
EXE = "Stronghold Crusader.exe"
CONFIG = "ucp-config.yml"
UCP = (
    "ucp.dll"  # without it the game starts and ends at once, and there is no log (tried 30.12.2026)
)
LOADED = (
    "winProcHandler-1.0.0",
    "graphicsApiReplacer-1.3.0",
)  # beside the ones her character needs


def ask():
    try:
        from tkinter import Tk, filedialog

        window = Tk()
        window.withdraw()
        try:
            return filedialog.askdirectory(title="Folder with " + EXE)
        finally:
            window.destroy()
    except Exception:
        return input("Path to folder with %s: " % EXE).strip().strip('"')


def character():
    path = os.path.join(PROGRAM, "ai", "character", "install.py")
    spec = importlib.util.spec_from_file_location("samurai_character", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def missing(game, modules):
    """What has to be there first, one line each."""
    if not os.path.isfile(os.path.join(game, EXE)):
        return ["%s is not in this folder." % EXE]
    folder = os.path.join(game, "ucp", "modules")
    if not os.path.isdir(folder) or not os.path.isfile(os.path.join(game, UCP)):
        return ["UCP 3 is not installed in this folder. Install it with the UCP3-GUI first."]
    return [
        "The UCP extension %s is missing. Get it in the store of the UCP3-GUI." % name
        for name in modules
        if not os.path.exists(os.path.join(folder, name + ".zip"))
        and not os.path.isdir(os.path.join(folder, name))
    ]


def put_in(game, hers):
    config = os.path.join(game, CONFIG)
    if os.path.exists(config):
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        shutil.copy2(config, "%s.before-samurai-%s" % (config, stamp))
    shutil.copytree(os.path.join(HERE, "game"), game, dirs_exist_ok=True)
    bridge = os.path.join(game, "ucp", "villagestudio")
    for name in ("abzug", "aiv"):
        os.makedirs(os.path.join(bridge, name), exist_ok=True)
    with open(os.path.join(bridge, "befehl.json"), "w", encoding="ascii") as file:
        file.write("{}")
    shutil.copy2(os.path.join(PROGRAM, "ai", "eye", "eye.lua"), bridge)
    hers.build_plugin(game)
    # where her program finds the game
    root, folder = os.path.split(os.path.abspath(game))
    one = {"nummer": 6, "name": "vanilla", "ordner": folder, "mod": "", "rolle": ""}
    lists = {"stamm": root, "vorgabe": "vanilla", "instanzen": [one], "archiv": []}
    lib_dir = os.path.join(HERE, "VillageStudio", "lib")
    os.makedirs(lib_dir, exist_ok=True)
    with open(os.path.join(lib_dir, "instanzen.json"), "w", encoding="utf-8") as file:
        json.dump(lists, file, ensure_ascii=False, indent=1)


def main(argv):
    game = argv[0] if argv else ask()
    if not game:
        return "No folder chosen, nothing changed."
    hers = character()
    lines = missing(game, [*LOADED, *("%s-%s" % module for module in hers.MODULES)])
    if lines:
        return "\n".join([*lines, "Nothing was changed."])
    put_in(os.path.abspath(game), hers)
    print("SamurAI is in %s. Start her with Play.cmd." % game)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
