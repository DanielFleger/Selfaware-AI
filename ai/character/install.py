"""Install SamurAI's character (name, picture, texts, empty castle, start troops) into a game instance.

    py -3 ai/character/install.py            instance from SHC_INSTANZ, default vanilla

The character is a small UCP plugin. It tells the UCP module aiSwapper to show SamurAI in the Abbot's place of the
skirmish lobby. Only the chosen instance changes; running it twice changes nothing more.

1. copies the UCP module zips that are missing into <instance>/ucp/modules, from another instance that has them
   (SHC_MODULES_FROM, default team-liga)
2. builds <instance>/ucp/plugins/Selfaware-AI-0.2.0 from ai/character/plugin (the plugin's wrapper files) and
   assets/ai/SamurAI (pictures, texts, castle)
3. enters the modules, the plugin and the swap "abbot -> SamurAI" in both parts of <instance>/ucp-config.yml, after one
   backup copy next to it

It takes effect at the next game start. Proof that it worked is ucp3.log ("enabling extension" for aiSwapper and the
plugin, no "Problems with", no "has no portrait") and the lobby itself - not this script's output.
"""

import copy
import datetime
import glob
import io
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
INSTANCES = os.path.join(
    os.environ.get("SELFAWARE_VILLAGE_STUDIO_PATH")
    or os.path.join(os.path.dirname(REPO), "VillageStudio"),
    "lib",
    "instanzen.json",
)

CHARACTER = "SamurAI"
SLOT = "abbot"  # aiSwapper's name of the lobby place; Daniel 15.11.2026: SamurAI sits on the Abbot's place
PLUGIN, PLUGIN_VERSION = "Selfaware-AI", "0.2.0"
PLUGIN_FOLDER = "%s-%s" % (PLUGIN, PLUGIN_VERSION)
# startTroops: Daniel 24.12.2026 "einfac[h] die default arabischen starteinheiten" - the troops the game gives a human
# with the Arabian lord, read from the game's own table (assets/ai/SamurAI/QUELLE_starttruppen.txt says where)
SWAPPED_PARTS = ("lines", "portrait", "aiv", "startTroops")
# what aiSwapper needs, in loading order, with the versions the team-liga instance runs (its ucp-config.yml, 22.12.2026)
MODULES = (
    ("gmResourceModifier", "0.2.0"),
    ("textResourceModifier", "0.3.0"),
    ("aicloader", "1.1.2"),
    ("files", "1.3.0"),
    ("aivloader", "1.0.0"),
    ("aiSwapper", "1.3.0"),
)
PARTS = ("config-sparse", "config-full")
LAST = "villagestudio"  # our bridge stays behind the modules it does not depend on


def game_folder(name):
    lst = json.load(io.open(INSTANCES, encoding="utf-8"))
    for e in lst["instanzen"]:
        if name in (e["name"], str(e["nummer"])):
            return os.path.join(lst["stamm"], e["ordner"])
    sys.exit("instance %r not in %s" % (name, INSTANCES))


def swap_entry():
    root = "ucp/plugins/%s/resources/ai/%s/" % (PLUGIN_FOLDER, CHARACTER)
    return {"name": CHARACTER, "root": root, "active": True}


def merged(config):
    """The UCP config with modules, plugin and swap entered. Returns a new dict; what was there stays."""
    cfg = copy.deepcopy(config)
    for part in PARTS:
        p = cfg.setdefault(part, {})
        modules = p.get("modules") or {}
        p["modules"] = modules
        for name, _ in MODULES:
            if not modules.get(name):
                modules[name] = {"config": {}}
        ai = modules["aiSwapper"].setdefault("config", {}).setdefault("ai", {})
        ai[SLOT] = {k: {"contents": {"value": swap_entry()}} for k in SWAPPED_PARTS}
        plugins = p.get("plugins") or {}
        p["plugins"] = plugins
        plugins.setdefault(PLUGIN, {"config": {}})
        order = list(p.get("load-order") or [])
        for name, version in MODULES:
            if all(e["extension"] != name for e in order):
                before = [i for i, e in enumerate(order) if e["extension"] == LAST]
                at = before[0] if before else len(order)
                order.insert(at, {"extension": name, "version": version})
        if all(e["extension"] != PLUGIN for e in order):
            order.append({"extension": PLUGIN, "version": PLUGIN_VERSION})
        p["load-order"] = order
    return cfg


def copy_modules(target, source):
    done = []
    for name, version in MODULES:
        for ending in (".zip", ".zip.sig"):
            f = "%s-%s%s" % (name, version, ending)
            to = os.path.join(target, "ucp", "modules", f)
            if os.path.exists(to):
                continue
            frm = os.path.join(source, "ucp", "modules", f)
            if not os.path.exists(frm):
                if ending == ".zip":
                    sys.exit("module file missing in the source instance: " + frm)
                continue
            shutil.copy2(frm, to)
            done.append(f)
    return done


def switched(meta):
    """The character's meta file with every swapped part switched on. aiSwapper swaps a part only when the character
    says so in its own meta file as well as the config - with the switch off it keeps the Abbot's part and says
    nothing. The file in assets is not touched: it is kept as it came (docs/relocations.json)."""
    new = copy.deepcopy(meta)
    for part in SWAPPED_PARTS:
        new.setdefault("switched", {})[part] = True
    return new


def build_plugin(target):
    to = os.path.join(target, "ucp", "plugins", PLUGIN_FOLDER)
    shutil.copytree(os.path.join(HERE, "plugin"), to, dirs_exist_ok=True)
    character = os.path.join(REPO, "assets", "ai", CHARACTER)
    installed = os.path.join(to, "resources", "ai", CHARACTER)
    shutil.copytree(character, installed, dirs_exist_ok=True)
    meta = os.path.join(installed, "meta.json")
    new = switched(json.load(io.open(meta, encoding="utf-8")))
    io.open(meta, "w", encoding="utf-8", newline="\n").write(
        json.dumps(new, indent=2, ensure_ascii=False) + "\n"
    )
    return to


def write_config(target):
    import yaml

    class Plain(yaml.SafeDumper):
        def ignore_aliases(self, data):
            return True

    path = os.path.join(target, "ucp-config.yml")
    old = yaml.safe_load(io.open(path, encoding="utf-8"))
    new = merged(old)
    if new == old:
        return "config already has it"
    if not glob.glob(path + ".vor-charakter-*"):
        shutil.copy2(path, path + ".vor-charakter-" + datetime.date.today().isoformat())
    text = yaml.dump(new, Dumper=Plain, sort_keys=False, allow_unicode=True)
    io.open(path, "w", encoding="utf-8", newline="\n").write(text)
    if yaml.safe_load(io.open(path, encoding="utf-8")) != new:
        sys.exit("the written config does not read back as intended: " + path)
    return "config written"


def main():
    target = game_folder(os.environ.get("SHC_INSTANZ", "vanilla"))
    source = game_folder(os.environ.get("SHC_MODULES_FROM", "team-liga"))
    if not os.path.isdir(os.path.join(target, "ucp", "modules")):
        sys.exit("no UCP in " + target)
    print("instance:", target)
    print("modules copied:", copy_modules(target, source) or "none missing")
    print("plugin:", build_plugin(target))
    print(write_config(target))


if __name__ == "__main__":
    main()
