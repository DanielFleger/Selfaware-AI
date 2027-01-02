"""Live page of the SamurAI eye: shows ucp/villagestudio/eye.json (written by eye.lua every game tick, Daniel 21.12.2026:
"Jeden takt") so Daniel can put it next to the game and compare (Daniel 21.12.2026: "2. ja bitte").

Since 31.12.2026 the page (scene.html) is a map with every unit, building and tree on it: a click on one shows its whole status, from
the scene (scene.py), with the reason and what comes next (causes.py). What each player has stands beside it, as before. While the
server runs it follows every view of the eye and writes the lives of everybody down (lives.py, data/research/lives); the page gets
the same lines and can go back to any moment of the match. It asks for the next view when it has drawn the last one (/look).

    py -3 ai/eye/eye_page.py            one fixed page now (SAI_auge_schnappschuss.html, it does not change)
    py -3 ai/eye/eye_page.py --serve    the live page: a small server on this PC pushes every new eye.json to the open page
    py -3 ai/eye/eye_page.py --match FILE [PAGE]   a page with a match inside that the eye has written down (data/research/lives)
    py -3 ai/eye/eye_page.py --recordings   a local player for recorded matches, without the game running
    py -3 ai/eye/eye_page.py --save FILE   the live page for a saved game or a map: one moment, without the game running

With a server the map can also be seen in the game's own pictures, still or moving, whole, lowered or flat ("Spielgrafik", pictures.py and
pictures.js).

Since 01.01.2027 the page also has a map of the time ("Zeitkarte"): over a storm or any stretch of a match it shows for every tile and
everybody how many ticks went into what, and how many of them neither free walking nor the crowding of the game's own rules explain. It
opens matches from their files, too ("Partie laden").

No clock anywhere (Daniel 21.12.2026: "Ja, so umbauen" - a pusher instead of waiting times): the server sleeps until Windows
reports a change in the eye's folder and then sends the new view at once (server-sent events); the page only listens. The port is
whatever Windows gives free; the server writes the page file OUT so that it sends the browser on to the running server.

Instance: SHC_INSTANZ (default vanilla here), the list in VillageStudio/lib/instanzen.json. Names come from the lexicon
(SHC_LEXICON_PATH, default ../shc-lexicon): units.json and buildings_spec.json.
"""

import base64
import collections
import contextlib
import ctypes
import glob
import gzip
import html
import io
import json
import os
import re
import shutil
import struct
import sys
import threading
import time
import traceback
import urllib.parse
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # this file is also loaded by its path (ai/run.py, ai/hands/install.py)
import causes  # noqa: E402
import lives  # noqa: E402
import pictures  # noqa: E402
import scene as scenes  # noqa: E402
import shelf  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
LEXICON = os.environ.get("SHC_LEXICON_PATH", os.path.join(os.path.dirname(REPO), "shc-lexicon"))
INSTANCES = os.path.join(os.path.dirname(REPO), "VillageStudio", "lib", "instanzen.json")
OUT = os.path.join(os.path.expanduser("~"), "Documents", "DD-Berichte", "SAI", "SAI_auge_live.html")  # points to the server
MATCHES = os.path.join(REPO, "data", "research", "matches")  # the matches as her program wrote them down
LIVES = os.path.join(REPO, "data", "research", "lives")  # one file for each match the server has followed
RECORDINGS = os.path.join(os.path.dirname(OUT), "SAI_auge_partien.html")  # points to the local player for recordings
SAVED = os.path.join(os.path.dirname(OUT), "SAI_auge_spielstand.html")  # points to the server that shows a saved game
SNAPSHOT = os.path.join(os.path.dirname(OUT), "SAI_auge_schnappschuss.html")  # one fixed view, without the server
INFINITE = 0xFFFFFFFF  # source: WinBase.h INFINITE - wait for the next change, however long it takes (no clock)
FILE_NOTIFY = 0x01 | 0x08 | 0x10  # source: WinNT.h FILE_NOTIFY_CHANGE_FILE_NAME | _SIZE | _LAST_WRITE

DAY_TICKS = 50  # source: shc-lexicon popularity_rules.json calendar day_ticks (one game day)
HERS = 16  # source: ai/run.py HER_COMPUTER - current_ai of the computer player whose seat SamurAI has in the lobby
BAD_HANDLE = ctypes.c_void_p(-1).value  # source: WinBase.h INVALID_HANDLE_VALUE
SYNCHRONIZE = 0x00100000  # source: WinNT.h SYNCHRONIZE
ABANDONED = 0x80  # source: WinBase.h WAIT_ABANDONED_0
WAIT_FAILED = 0xFFFFFFFF  # source: WinBase.h, the number of an error and no time.  # time: Daniel 02.01.2027: "Ja, eintragen (Empfohlen)"

# goods 1..24 in game order: the game's own German names, cr.tex group 2 entries 1-24 (read 21.12.2026)
GOODS = ["Baumstämme", "Holz", "Hopfen", "Steine", "Tierhäute", "Eisen", "Pech", "Pech", "Getreide", "Brot", "Käse", "Fleisch",
         "Früchte", "Bier", "Gold", "Mehl", "Bögen", "Armbrust", "Lanzen", "Piken", "Streitkolben", "Schwerter",
         "Lederharnisch", "Eiserne Rüstung"]
# tax levels 0-11: cr.tex group 19 entries 7-18 (entry = level + 7, RenderBuildingMenu_Keep)
TAX = ["Großzügige Spende", "Große Spende", "Kleine Spende", "Keine Steuern", "Niedrige Steuern", "Moderate Steuern",
       "Hohe Steuern", "Gemeine Steuern", "Wuchersteuern", "Grausame Steuern", "Grausamere Steuern", "Grausamste Steuern"]
# rations 0-4: cr.tex group 23 entries 3, 4, 5, 12, 6 (RenderBuildingMenu_Granary: 3 -> entry 12, 4 -> entry 6)
RATIONS = ["Keine Rationen", "Halbe Rationen", "Volle Rationen", "Extra-Rationen", "Doppelte Ration"]


def game_folder():
    want = os.environ.get("SHC_INSTANZ", "vanilla")
    lst = json.load(io.open(INSTANCES, encoding="utf-8"))
    for e in lst["instanzen"]:
        if want in (e["name"], str(e["nummer"])):
            return os.path.join(lst["stamm"], e["ordner"])
    sys.exit("instance %r not in %s" % (want, INSTANCES))


def names():
    """German game names by type: units from the German cr.tex group 88 (entry = unit type), buildings through the lexicon's
    German helper (build-menu texts). Where the helper does not load or knows no name: ai/catalog/names_de.json, which was
    read from the same texts and is there on every machine."""
    kept = scenes._load("names_de.json")
    units, buildings, lords = ({int(kind): name for kind, name in kept[part].items()} for part in ("units", "buildings", "lords"))
    data = os.path.join(LEXICON, "data", "research", "shc_wiki")
    try:
        sys.path.insert(0, os.path.join(LEXICON, "tools", "research"))
        import wiki_de

        german = wiki_de.German()
    except Exception:  # lexicon missing or older: English names only
        german = None
    try:
        for x in json.load(io.open(os.path.join(data, "units.json"), encoding="utf-8"))["units"].values():
            de = german.game(88, x["type"]) if german else ""
            units[x["type"]] = de or units.get(x["type"]) or x.get("liga_name") or x.get("code_name")
        bs = json.load(io.open(os.path.join(data, "buildings_spec.json"), encoding="utf-8"))["buildings"]
        for x in bs.values() if isinstance(bs, dict) else bs:
            de = german.name_de(x.get("liga_key") or "") if german else None
            buildings[x["bt"]] = de or buildings.get(x["bt"]) or x.get("liga_key") or x.get("bt_name")
        # computer lords 2-17: German cr.tex group 79, entry 239 + 9 x (type - 2) (Ratte, Schlange, Schwein, Wolf, ...)
        for t in range(2, 18):
            lords[t] = german.game(79, 239 + 9 * (t - 2)) if german else lords[t]
    except (OSError, ValueError, KeyError):
        pass
    return units, buildings, lords


def german_texts():
    """Whether the game's German texts can be read on this machine: the lexicon's German helper loads. On Daniel's laptop it
    does not (25.12.2026): it reads cr.tex from the Team-Liga game, which is not installed there - names() then hands back
    English names."""
    try:
        sys.path.insert(0, os.path.join(LEXICON, "tools", "research"))
        import wiki_de

        wiki_de.German()
        return True
    except Exception:  # the helper or one of the files it reads is missing
        return False


def counts(table, owner, label):
    rows = sorted(((label.get(int(k.split(":")[1]), "Typ " + k.split(":")[1]), n) for k, n in table.items()
                   if int(k.split(":")[0]) == owner), key=lambda r: -r[1])
    return ", ".join("%s %d" % (html.escape(str(a)), n) for a, n in rows) or "–"


HEAD = ("<!doctype html><html lang=de><head><meta charset=utf-8>"
        "<title>SamurAI – Auge live</title><style>body{font-family:Segoe UI,Arial;margin:16px;background:#14161a;color:#e8e8e8}"
        "table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #333;padding:4px 8px;text-align:left;vertical-align:top}"
        "th{background:#222}.k{color:#9ab}.off{color:#f88}</style></head><body>")


def player_name(p, lords=None):
    """Who sits on a place. `current_ai` counts the computer players from 1 (Rat) on and stays when SamurAI has taken the place
    over; `ai_type` counts them from 2 on and is 0 then, as with a person."""
    if p.get("current_ai") == HERS:
        return "SamurAI"
    kind = p["ai_type"] or (p.get("current_ai") or 0) and p["current_ai"] + 1
    return (lords or {}).get(kind, "KI-Art %d" % kind) if kind else "Mensch"


def view(data, unit_names, building_names, source, lords=None):
    """The part of the page that changes: everything the eye read in one game tick."""
    owners = {int(k.split(":")[0]) for k in list(data["units"]) + list(data["buildings"])}
    cost = data.get("cost") or {}
    spent = " · Auge braucht je Takt im Mittel %d µs (gemessen im Spiel, %d Takte)" % (cost["sum"] // cost["n"], cost["n"]) \
        if cost.get("n") else ""
    out = ["<h2>SamurAI – was das Auge sieht</h2>",
           "<p>Karte: <b>%s</b></p><p class=k>Spieltakt %d (Tag %d) · Quelle %s · gebaut %s%s</p>"
           % (html.escape(data.get("map") or "?"), data["tick"], data["tick"] // DAY_TICKS, html.escape(source),
              time.strftime("%d.%m.%Y %H:%M:%S"), spent)]
    for p in data["players"]:
        sp = p["slot"]
        if p["population"] == 0 and sp not in owners:
            continue
        g = p["goods"]
        goods = ", ".join("%s %d" % (GOODS[i], v) for i, v in enumerate(g) if v and i != 14)
        tax = TAX[p["tax_level"]] if 0 <= p["tax_level"] < len(TAX) else p["tax_level"]
        rations = RATIONS[p["rations"]] if 0 <= p["rations"] < len(RATIONS) else p["rations"]
        parts = ", ".join("%s %+.2f" % (n, p[k] / 100) for n, k in (("Nahrung", "pop_food"), ("Steuer", "pop_tax"),
                          ("Gedränge", "pop_crowding"), ("Bier", "pop_ale"), ("Religion", "pop_religion"),
                          ("Angstfaktor", "pop_fear"), ("Jahrmarkt", "pop_fair")) if p[k])
        out.append("<h3>Spieler %d %s</h3><table>" % (sp, "(%s)" % html.escape(player_name(p, lords))))
        for a, b in (("Gold", g[14]), ("Beliebtheit", "%.0f" % (p["popularity"] / 100)), ("Teile je Woche", parts or "–"),
                     ("Einwohner / Wohnplätze", "%d / %d" % (p["population"], p["housing"])), ("Armee", p["army"]),
                     ("Bauern-Uhr", "%d von 4000" % p["peasant_clock"]), ("Steuer", tax), ("Rationen", rations),
                     ("Angstfaktor-Stufe", p["fear_level"]), ("Wochen ohne Nahrung", p["weeks_without_food"]),
                     ("Waren", goods or "–"), ("Einheiten", counts(data["units"], sp, unit_names)),
                     ("Gebäude", counts(data["buildings"], sp, building_names))):
            out.append("<tr><th>%s</th><td>%s</td></tr>" % (a, b))
        out.append("</table>")
    if 0 in owners:
        out.append("<h3>Niemandem (Tiere, Neutrale)</h3><p>%s</p>" % counts(data["units"], 0, unit_names))
    return "\n".join(out)


SCENE_PAGE = os.path.join(HERE, "scene.html")
I18N_PAGE = os.path.join(HERE, "i18n.js")
PICTURES_PAGE = os.path.join(HERE, "pictures.js")  # draws the map in the game's own pictures
REPLAY_PAGE = os.path.join(HERE, "replay.js")  # the same for a match of which only the lives were written down
LOOKS = os.path.join(HERE, "..", "catalog", "looks.json")  # what somebody or something looks like, made by looks.py
BYTES = "application/octet-stream"
PICK = re.compile(r"([ubt])([0-9]{1,5})")  # what is chosen on the page: a unit, a building or a tree with its number
MOST_LINES = 4000  # so many lines of the lives go out in one answer, so that a long match does not stop the page; a choice of this file
# source: TreeType.hpp; the German words are SAI's own
TREES = {0: "Baum", 1: "Olivenbaum", 2: "Dattelpalme", 3: "Kokospalme", 4: "Kirschbaum", 15: "Apfelbaum"}
FIGHTERS = [kind for kind, group in scenes.GROUP.items() if group in ("fighter", "lord", "engine")]


def page_names(unit_names, building_names, matches=None):
    """What the page needs to know once: the names of the kinds and the fixed words. `matches`: see recorded()."""
    words = {part: scenes.WORDS[part] for part in ("body", "work", "task", "building", "tree", "harm")}
    return {"units": unit_names, "buildings": building_names, "words": words, "goods": GOODS, "fighters": FIGHTERS, "lord": 55, "trees": TREES,
            "unbreakable": scenes.UNBREAKABLE, "matches": matches or {}}


def page_land(land):
    """The map for the page: for each of 400 x 400 tiles what it looks like, how high it is, which building stands on it and which part
    of the map it belongs to: whoever stands on a tile of one part can walk to every other tile of it."""
    size = scenes.SIZE
    sites, areas = (scenes.array("H", bytes(2 * size * size)) for _ in range(2))
    for y in range(size):
        begin, end = land.begins[y], land.ends(y)
        at = y * size + land.firsts[y]
        sites[at : at + end - begin] = land.building[begin:end]
        areas[at : at + end - begin] = land.area[begin:end]
    pack = lambda layer: base64.b64encode(bytes(layer)).decode("ascii")  # noqa: E731
    return {"number": land.number, "ground": pack(land.rolled(land.looks)), "height": pack(land.rolled(land.height)), "sites": pack(sites), "areas": pack(areas)}


def page_pick(scene, pick):
    """The status of what is chosen on the page, with every field of its record; None when it is not there (any more)."""
    found = PICK.fullmatch(pick or "")
    if not found or scene.view not in scenes.MATCHES:
        return None
    nr = int(found[2])
    if found[1] == "t":
        its = scene.tree(nr)
        return its and dict(its, record=scene.trees.all(nr))
    if found[1] == "b":
        its = scene.building(nr)
        return its and dict(its, record=scene.buildings.all(nr))
    his = scene.unit(nr)
    if his and his["group"] in ("fighter", "lord", "engine") and scene.land:
        others = collections.Counter(
            kind for _, owner, kind in scene.units.rows(("owner", "unitType")) if owner not in (0, his["owner"]) and kind in FIGHTERS)
        his["hits"] = [(kind, scene.land.melee(his["kind"], kind)) for kind, _ in others.most_common()]
    return his and dict(his, cause=causes.Causes(scene).unit(nr), record=scene.units.all(nr))


def page_ways(scene):
    """[[number, x, y, x, y ...]] - the way of everybody who is walking, from where he is to his goal."""
    found = []
    for nr, x, y, moves in scene.units.rows(("x", "y", "movementStatus")):
        if moves in scenes.WALKING:
            found.append([nr, x, y, *(one for tile in scene.way(nr) for one in tile)])
    return found


def page_ahead(scene):
    """[[number, tick, tile, tick, tile ...]] - when everybody who is walking will be on each tile of his way, if nothing holds him up."""
    found = []
    for nr, moves in scene.units.rows(("movementStatus",)):
        course = scene.course(nr) if moves in scenes.WALKING else []
        if course:
            found.append([nr, *(one for tick, x, y in course for one in (tick, lives.spot(x, y)))])
    return found


def page_look(scene, data, lords, pick="", ways=False):
    """What the page shows of one view beside the lines of the lives. `data`: the same view of eye.json (or a neighbour of it), for the
    names of the players."""
    about = lives.about(scene.tick, data or {}, lambda p: player_name(p, lords))
    players = {p["place"]: p["name"] for p in about.get("players", ())}
    match = scene.view in scenes.MATCHES
    return {
        "number": scene.number, "tick": scene.tick, "match": match, "land": scene.land.number if scene.land else None,
        "map": (data or {}).get("map"), "about": about | {"began": scene.seed}, "cost": (data or {}).get("whole"), "players": players,
        "deposits": [{name: its[name] for name in ("ware", "tile", "free", "enough", "workplaces", "far")} | {"many": len(its["tiles"])}
                     for its in scene.deposits()] if match else [],
        "entries": [at for _, *at in scene.buildings.rows(("buildingEntryX", "buildingEntryY")) if any(at)],
        "ways": page_ways(scene) if ways and match else None, "pick": page_pick(scene, pick)}


def fixed_page(scene, data, unit_names, building_names, lords, note=""):
    """The page with one view inside, which needs no server: everything on it can be clicked, nothing moves."""
    picks = {"%s%d" % (part, nr): page_pick(scene, "%s%d" % (part, nr))
             for part, all_of_them in (("u", scene.units), ("b", scene.buildings), ("t", scene.trees)) for nr in all_of_them.there}
    for its in picks.values():
        del its["record"]  # 284 numbers for each of them would make the file many times as large
    lines = []
    lives.Lives(lines.append).take(scene, data)
    return told_page(
        page_look(scene, data, lords, ways=True), lines, page_land(scene.land) if scene.land else None, unit_names, building_names,
        picks, note, view(data, unit_names, building_names, "eye.json", lords) if data else "")


def scene_source():
    """The same template powers the local server and self-contained HTML exports."""
    with io.open(SCENE_PAGE, encoding="utf-8") as file:
        source = file.read()
    marker = "/*EYE_I18N*/"
    if marker not in source:
        return source
    with contextlib.suppress(FileNotFoundError):
        with io.open(I18N_PAGE, encoding="utf-8") as file:
            return source.replace(marker, file.read().replace("</", "<\\/"), 1)
    return source


def told_page(look, lines, land, unit_names, building_names, picks=None, note="", more="", packed=None, matches=None):
    """The page with a match inside, from the lines of its lives (lives.py): it can be played and gone through without a server."""
    inside = {"names": page_names(unit_names, building_names, matches), "land": land, "picks": picks or {}, "look": look, "note": note,
              "more": more, "packed": packed, "lines": [json.loads(line) for line in lines]}
    text = json.dumps(inside, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return scene_source().replace("const FIXED = null; /*FIXED*/", "const FIXED = " + text + ";", 1)


def map_file(name, folders):
    """The file of the map of this name in one of the folders, None where there is none: only what really lies there is opened."""
    for folder in folders:
        with contextlib.suppress(OSError):
            for file in os.listdir(folder):
                if file.lower() == "%s.map" % name.lower():
                    return os.path.join(folder, file)
    return None


def maps_beside(src):
    """The game's folder of maps, from where its eye writes."""
    return os.path.join(os.path.dirname(src), "..", "..", "maps")


def start_date(path):
    """(year, month from 0) a map begins with, from its file; None where that does not tell it. source: MapDefinedData.cpp and
    loadMapSiegeHeaderSections - sections 1056 and 1057; the file's directory has 150 places for each of: full size, size in the file,
    number, whether packed, where it begins. Read 01.01.2027: Close Encounters begins in January 1181."""
    try:
        with open(path, "rb") as file:
            raw = file.read()
        at = raw.index(struct.pack("<2I", 1001, 1033))
        table = [struct.unpack_from("<150I", raw, at + 600 * n) for n in range(-2, 3)]
        found = []
        for section in (1056, 1057):
            full, _, _, packed, begins = (column[table[2].index(section)] for column in table)
            if packed or full != 4:
                return None
            found += struct.unpack_from("<I", raw, at + 600 * 3 + 4 + begins)
    except (OSError, ValueError, struct.error):
        return None
    return tuple(found) if 1000 <= found[0] and found[1] < 12 else None


def recorded(maps, lords):
    """{seed: what the page shows of a match whose lives were written down before their file had it in its head (until 01.01.2027)}:
    the players and the time from the match's own file (data/research/matches), the date from the map, and a name from titles.json beside the
    lives, where somebody gave it one. The seed is the second the match was set up: 40 of 40 files of 31.12.2026 and 01.01.2027."""
    found, dates = {}, {}
    titles, told = shelf.Shelf(LIVES).titles(), {}
    for path in glob.glob(os.path.join(MATCHES, "match_*.jsonl.gz")):
        if ".snapshots" not in path:
            with contextlib.suppress(OSError, ValueError, EOFError), gzip.open(path, "rt", encoding="utf-8") as file:
                head = json.loads(file.readline())
                told[str(head["seed"])] = head, int(os.path.getmtime(path))
    for seed in {str(it.seed) for it in shelf.Shelf(LIVES).files().values()}:
        it = found[seed] = {"began": int(seed)}
        if seed in titles:
            it["title"] = titles[seed]
        if seed in told:
            head, it["ended"] = told[seed]
            it["players"] = [{"place": p["place"], "team": p["team"], "name": player_name(p, lords)} for p in head["places"]]
            where = head["map"]
            if where not in dates:
                dates[where] = start_date(os.path.join(maps, "%s.map" % where))
            if dates[where]:
                it["date"] = {"tick": 0, "year": dates[where][0], "month": dates[where][1], "week": 0}
    return found


def shelved(kept, path, asked):
    """What the page wants changed on its shelf of recordings (shelf.py), by the path it posts to; the answer is the shelf as it is then."""
    found = {}
    if path == "/recordings/cut":
        found["file"] = kept.cut(asked["file"], int(asked["from"]), int(asked["to"]), str(asked.get("title", "")), str(asked.get("note", "")))
    elif path == "/recordings/mark":
        kept.mark(asked["file"], int(asked["tick"]), str(asked["text"]))
    elif path == "/recordings/name":
        kept.name(asked["file"], str(asked["title"]))
    elif path == "/recordings/folder":
        found["added"] = kept.add(str(asked["add"])) if "add" in asked else kept.drop(str(asked["drop"])) is None
    else:
        return None
    return found | {"recordings": kept.listed(), "folders": kept.folders()}


def save_files(folder):
    """IDs of local save files. A request can only select a listed file."""
    found = {}
    folders = [os.path.join(os.path.expanduser("~"), "Documents", "Stronghold Crusader", "Saves"),
               os.path.normpath(os.path.join(folder, "..", "..", "Saves"))]
    for index, directory in enumerate(dict.fromkeys(folders)):
        with contextlib.suppress(FileNotFoundError):
            with os.scandir(directory) as entries:
                for entry in entries:
                    if entry.name.lower().endswith((".sav", ".msv")) and entry.is_file(follow_symlinks=False):
                        with contextlib.suppress(FileNotFoundError):
                            found[f"{index}:{entry.name}"] = (entry.stat().st_mtime_ns, entry)
    return {key: entry for key, (_, entry) in sorted(found.items(), key=lambda item: (-item[1][0], item[0]))}


def saved_view(path, lords):
    """A read-only view of one save. Draw data contains picture IDs, never the pictures themselves."""
    whole, land, drawn = pictures.saved.views(pictures.saved.Memory(path, game_folder()))
    scene = scenes.Scene(whole, scenes.Land(land))
    lines = []
    lives.Lives(lines.append).take(scene)
    look = page_look(scene, None, lords) | {
        "book": os.path.basename(path), "line": len(lines), "lines": [json.loads(line) for line in lines],
        "save": os.path.basename(path), "seed": scene.seed, "ahead": page_ahead(scene),
    }
    look["about"].pop("began", None)  # a seed does not date a save
    return {"look": look, "land": page_land(scene.land),
            "pictures": base64.b64encode(pictures.answer(scene, drawn, "")).decode("ascii")}


def match_page(path, scene, data, unit_names, building_names, matches=None):
    """The page with a match inside that the eye has written down (lives.py). Its file holds no ground: that comes from `scene`, the last
    view of the eye, when it shows the same map - without the buildings of that match, and with its walls, as the page then says."""
    opened = gzip.open if path.endswith(".gz") else open
    with opened(path, "rb") as file:
        text = file.read()
    head, where = json.loads(text.split(b"\n", 1)[0]), (data or {}).get("map")
    land, note = None, "Mauern und Boden fehlen: Sie stehen nicht in der Aufzeichnung."
    if scene is not None and scene.land and where and head.get("map") == where:
        empty = base64.b64encode(bytes(2 * scenes.SIZE * scenes.SIZE)).decode("ascii")
        land = page_land(scene.land) | {"sites": empty, "areas": empty}
        note = "Boden und Mauern stammen aus einer anderen Partie auf derselben Karte."
    packed = base64.b64encode(gzip.compress(text)).decode("ascii")
    return told_page({"map": head.get("map"), "players": None}, [], land, unit_names, building_names, note=note, packed=packed, matches=matches)


class Once:
    """Something that is made at the first question for it, by whoever asks first."""

    def __init__(self, make):
        self.make, self.lock, self.its = make, threading.Lock(), None

    def get(self):
        with self.lock:
            if self.its is None:
                self.its = self.make()
            return self.its


class Newest:
    """The newest whole scene, read once for everybody who asks, and the lives of everybody up to it. `follow` runs in a thread of its
    own and fetches every view as soon as the eye has written it, whether a page is open or not; a second thread writes them down behind
    it. So a moment in which the writing takes longer costs no view: the eye goes on and writes over what nobody has fetched."""

    def __init__(self, src, folder=None, who=None, may=None):
        self.src, self.scene, self.data, self.new = src, None, None, threading.Condition()
        self.scribe = lives.Scribe(folder, who, may)
        self.ring = scenes.Ring(os.path.dirname(src))  # the eye's files
        # which view was fetched last. Of those that lie there already only the newest is shown: they are of before, mostly of the last match
        self.at = (self.ring.there()[-2:-1] or [None])[0]
        self.raws, self.come, self.over = collections.deque(), threading.Condition(), False  # fetched, but not written down yet
        self.trouble = None  # what went wrong at the last view; the page shows it
        self.pictures = None  # eye.pics as it was read last

    def hold(self, scene, pictures):
        """Shows this one moment: a saved game."""
        self.scene, self.pictures = scene, pictures
        self.scribe.take(scene)

    def drawn(self):
        """The scene with its eye.pics, and the eye is asked to go on with them; None for the second while it has not begun."""
        scene = self.scene
        if scene is not None and self.data is not None:
            folder = os.path.dirname(self.src)
            pictures.wish(folder, scene)
            self.pictures = pictures.read(folder, scene, self.pictures)
        return scene, self.pictures

    def fetch(self):
        raws, at = scenes.fetched(self.ring, self.at)
        with self.come:
            self.at = at
            self.raws.extend(raws)
            self.come.notify_all()

    def write(self, ends=False):
        """Takes every view that was fetched. What the players own stands in eye.json, and that holds the newest tick only."""
        for scene in scenes.made(self.ring, self.raws, self.scene, ends):
            data = read_eye(self.src) if not self.raws or self.scribe.begins(scene) else None
            with self.new:
                self.scene, self.data = scene, data or self.data
                self.scribe.take(scene, data)
                self.new.notify_all()

    def look(self):
        """Takes every view there is after the last one."""
        self.fetch()
        self.write()

    def _tried(self, step):
        """One bad view must not end it: nobody would write the rest of the match down."""
        try:
            step()
        except Exception as error:
            text = "%s: %s" % (type(error).__name__, error)
            if text != self.trouble:
                traceback.print_exc()
            self.trouble = text
            with self.new:
                self.new.notify_all()
            return False
        return True

    def _write_on(self):
        seen = None
        while True:
            with self.come:
                self.come.wait_for(lambda: self.over or self.at != seen)
                seen, over = self.at, self.over
            if self._tried(self.write):
                with self.new:
                    self.trouble = None
                    self.new.notify_all()
            if over:
                while self.raws:  # one that goes wrong is out of the way: the rest still counts
                    self._tried(lambda: self.write(ends=True))
                return

    def follow(self, change, wait):
        """`wait` sleeps until something in the eye's folder is another than before. It is true when that was the end: then the last views
        are taken, and it is over."""
        writer, over = threading.Thread(target=self._write_on, daemon=True), False
        writer.start()
        while True:
            self._tried(self.fetch)
            if over:
                break
            over = wait(change)
        with self.come:
            self.over = True
            self.come.notify_all()
        writer.join()

    def after(self, number):
        """The scene and its eye.json as soon as the scene is another one than the page has, with the number and the lines of the match
        that belong to it."""
        with self.new:
            self.new.wait_for(lambda: self.scene is not None and str(self.scene.number) != number)
            return self.scene, self.data, self.scribe.number, self.scribe.lines


def page(data, unit_names, building_names, source, lords=None):
    return HEAD + view(data, unit_names, building_names, source, lords) + "</body></html>"


def pointer(port):
    """The page file Daniel opens with his button: it only sends the browser on to the running server's live page."""
    url = "http://127.0.0.1:%d/" % port
    return (HEAD + "<p>Auge live: <a href='%s'>%s</a></p><script>location.replace('%s')</script></body></html>"
            % (url, url, url))


def build(src, unit_names, building_names, lords=None):
    data, scene = json.load(io.open(src, encoding="utf-8")), scenes.read(os.path.dirname(src))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    text = page(data, unit_names, building_names, src, lords)
    if scene is not None:  # an eye older than 31.12.2026 writes no scene
        text = fixed_page(scene, data, unit_names, building_names, lords)
    with io.open(SNAPSHOT + ".tmp", "w", encoding="utf-8") as file:
        file.write(text)
    os.replace(SNAPSHOT + ".tmp", SNAPSHOT)


def read_eye(src):
    """eye.json, or None while the eye is in the middle of writing it: a view has the same number at its beginning and its end."""
    try:
        with io.open(src, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return None
    return data if data.get("write") == data.get("written") else None


def windows():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FindFirstChangeNotificationW.restype = wintypes.HANDLE
    k32.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
    k32.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
    k32.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE), wintypes.BOOL, wintypes.DWORD]
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k32.ReleaseMutex.argtypes = [wintypes.HANDLE]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    return k32


def pen(k32, folder):
    """The lock of the one who writes the matches of this game down: two would write every match twice. It belongs to the thread that
    has waited for it, and Windows gives it on when that one ends."""
    name = "SamurAI recorder " + re.sub(r"[^a-z0-9]+", "_", os.path.abspath(folder).lower())
    return k32.CreateMutexW(None, False, name)


def first_of(k32, *handles):
    """Sleeps until one of them is there, and tells which. A lock whose owner has died counts like a free one."""
    of = (wintypes.HANDLE * len(handles))(*handles)
    woke = k32.WaitForMultipleObjects(len(handles), of, False, INFINITE)
    if woke == WAIT_FAILED:
        raise ctypes.WinError(ctypes.get_last_error())
    return woke - ABANDONED if woke >= ABANDONED else woke


def record(src, lords, owner):
    """Writes every match down for as long as the program with the number `owner` runs: SamurAI's starter (ai/run.py). Nobody has to
    have a page open for it."""
    k32, folder = windows(), os.path.dirname(src)
    his = k32.OpenProcess(SYNCHRONIZE, False, owner)
    if not his:
        return 1
    lock = pen(k32, folder)
    if first_of(k32, his, lock) == 0:
        return 0  # somebody else has written for the whole time
    change = k32.FindFirstChangeNotificationW(folder, False, FILE_NOTIFY)
    if change in (None, BAD_HANDLE):
        print("the eye's folder is missing: %s" % folder, flush=True)
        return 1
    newest = Newest(src, LIVES, lambda player: player_name(player, lords))
    newest.at = (newest.ring.there()[-1:] or [None])[0]  # what lies there is of before she came: no match to write down
    print("recording %s into %s" % (folder, LIVES), flush=True)
    newest.follow(change, lambda change: first_of(k32, his, change) == 0 or not k32.FindNextChangeNotification(change))
    newest.scribe.close()
    if newest.scribe.packing:
        newest.scribe.packing.join()
    k32.ReleaseMutex(lock)
    return 0


def serve(src, unit_names, building_names, lords, save=None, recordings_only=False):
    """Show the running game, a saved snapshot, or only the local recording library."""
    k32, folder = windows(), os.path.dirname(src)
    # at the beginning of every match: where SamurAI's recorder writes it down (record), the page only shows it
    lock = pen(k32, folder)
    newest = Newest(src, None if save or recordings_only else LIVES, lambda player: player_name(player, lords),
                    lambda: k32.WaitForSingleObject(lock, 0) in (0, ABANDONED))
    files, kept, changing = Once(lambda: pictures.Files(game_folder())), shelf.Shelf(LIVES), threading.Lock()
    folders = [maps_beside(src), os.path.join(os.path.expanduser("~"), "Documents", "Stronghold Crusader", "Maps")]  # the game's own maps and the player's

    def wait(change):
        k32.WaitForSingleObject(change, INFINITE)
        k32.FindNextChangeNotification(change)

    if save:
        whole, land, drawn = pictures.saved.views(pictures.saved.Memory(save, game_folder()))
        newest.hold(scenes.Scene(whole, scenes.Land(land)), drawn)
    elif not recordings_only:
        seen = k32.FindFirstChangeNotificationW(folder, False, FILE_NOTIFY)
        if seen in (None, BAD_HANDLE):
            sys.exit("the eye's folder is missing: %s" % folder)
        threading.Thread(target=newest.follow, args=(seen, wait), daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data):
            msg = json.dumps(view(data, unit_names, building_names, src, lords))
            self.wfile.write(("data: %s\n\n" % msg).encode("utf-8"))
            self.wfile.flush()

        def answer(self, body, kind="application/json"):
            body = body if isinstance(body, bytes) else json.dumps(body, separators=(",", ":")).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", kind if kind == BYTES else kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def look(self, query):
            """The newest view as soon as it is another one than the page has, and the lines of the lives the page does not have yet."""
            if recordings_only:
                self.answer({"recordingsOnly": True, "book": 0, "line": 0, "lines": [], "match": False})
                return
            scene, data, book, written = newest.after(None if save else query.get("after"))
            found = page_look(scene, data, lords, query.get("pick"), "ways" in query)
            begin = int(query.get("line") or 0) if query.get("book") == str(book) else 0
            lines = written[begin : begin + MOST_LINES]
            found |= {"book": book, "line": begin + len(lines), "rest": len(written) > begin + len(lines), "trouble": newest.trouble or newest.scribe.trouble,
                      "save": save and os.path.basename(save)}
            if save:
                found["ahead"] = page_ahead(scene)
                found["seed"] = scene.seed
                # when it was played the file does not tell: its seed is no time
                found["about"] = {name: its for name, its in found["about"].items() if name != "began"}
            text = json.dumps(found, separators=(",", ":"))
            self.answer(('%s,"lines":[%s]}' % (text[:-1], ",".join(lines))).encode("utf-8"))

        def do_POST(self):
            # only the page this server gave out may change something: another site open in the same browser cannot send this kind of text
            # here unasked, and whatever does is told apart by where it comes from
            own = "http://%s" % self.headers.get("Host", "")
            if self.headers.get("Origin") != own or self.headers.get("Content-Type") != "application/json" or not own.startswith("http://127.0.0.1:"):
                self.send_error(403)
                return
            try:
                asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with changing:
                    found = shelved(kept, self.path, asked)
            except KeyError:
                self.send_error(404)
            except (TypeError, ValueError, OSError) as error:
                self.answer({"trouble": str(error)})
            else:
                self.send_error(404) if found is None else self.answer(found)

        def do_GET(self):
            asked = urllib.parse.urlsplit(self.path)
            try:
                if asked.path == "/":
                    self.answer(scene_source().encode("utf-8"), "text/html")
                    return
                if asked.path == "/names":
                    self.answer(page_names(unit_names, building_names, recorded(maps_beside(src), lords)))
                    return
                if asked.path == "/recordings":
                    self.answer({"recordings": kept.listed(), "folders": kept.folders()})
                    return
                if asked.path == "/saves":
                    self.answer([{"id": key, "name": file.name} for key, file in save_files(folder).items()])
                    return
                if asked.path == "/saves/view":
                    key = dict(urllib.parse.parse_qsl(asked.query)).get("id", "")
                    file = save_files(folder).get(key)
                    if file is None:
                        self.send_error(404)
                        return
                    try:
                        result = saved_view(file.path, lords)
                    except (OSError, ValueError, IndexError, struct.error):
                        self.send_error(422)
                        return
                    self.answer(result)
                    return
                if asked.path == "/recordings/file":
                    file = dict(urllib.parse.parse_qsl(asked.query)).get("name", "")
                    its = kept.files().get(file)
                    try:
                        source = io.open(its.path, "rb") if its else None
                    except FileNotFoundError:
                        source = None
                    if source is None:
                        self.send_error(404)
                        return
                    with source:
                        self.send_response(200)
                        self.send_header("Content-Type", BYTES)
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        shutil.copyfileobj(source, self.wfile)
                    return
                if asked.path == "/look":
                    self.look(dict(urllib.parse.parse_qsl(asked.query)))
                    return
                if asked.path == "/pictures.js":
                    with io.open(PICTURES_PAGE, "rb") as file:
                        self.answer(file.read(), "text/javascript")
                    return
                if asked.path == "/replay.js":
                    with io.open(REPLAY_PAGE, "rb") as file:
                        self.answer(file.read(), "text/javascript")
                    return
                if asked.path == "/looks":
                    with io.open(LOOKS, "rb") as file:
                        self.answer(file.read())
                    return
                if asked.path in ("/map/land", "/map/pictures"):
                    path = map_file(dict(urllib.parse.parse_qsl(asked.query)).get("name", ""), folders)
                    if path is None:
                        self.send_error(404)
                    elif asked.path == "/map/land":
                        self.answer(page_land(scenes.Land(pictures.saved.views(pictures.saved.Memory(path, game_folder()))[1])))
                    else:
                        self.answer(pictures.of_map(path, game_folder()), BYTES)
                    return
                if asked.path == "/pictures/index":
                    self.answer({"files": files.get().index, "tables": files.get().tables})
                    return
                if asked.path.startswith("/pictures/"):
                    its = files.get().read(urllib.parse.unquote(asked.path[len("/pictures/") :]))
                    if its is None:
                        self.send_error(404)
                    else:
                        self.answer(its, BYTES)
                    return
                if asked.path == "/pictures":
                    scene, drawn = newest.drawn()
                    self.answer(pictures.answer(scene, drawn, dict(urllib.parse.parse_qsl(asked.query)).get("have", "")) if scene else b"", BYTES)
                    return
                if asked.path == "/land":
                    scene, *_ = newest.after(None)
                    self.answer(page_land(scene.land) if scene and scene.land else None)
                    return
            except (ConnectionError, OSError, ValueError):  # the page was closed or has asked for something else meanwhile
                return
            if self.path != "/events" or save or recordings_only:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            change = k32.FindFirstChangeNotificationW(folder, False, FILE_NOTIFY)
            if change in (None, BAD_HANDLE):  # the eye's folder is missing: say so instead of waiting on nothing
                msg = json.dumps("<p class=off>Auge-Ordner fehlt: %s</p>" % html.escape(folder))
                self.wfile.write(("data: %s\n\n" % msg).encode("utf-8"))
                return
            last = None
            try:
                data = read_eye(src)
                if data:
                    self.send(data)
                    last = (data["tick"], data.get("map"), data.get("view"))
                while True:
                    k32.WaitForSingleObject(change, INFINITE)  # sleeps until the eye writes again
                    k32.FindNextChangeNotification(change)
                    data = read_eye(src)
                    # new is a view whose tick, map or screen is new: the eye also writes when only the screen changes,
                    # and the next match can stand at the same tick. SamurAI's starter goes further since 23.12.2026
                    # (ai/run.py, mark): it also takes a view that was written again with the same tick, map and
                    # screen. This page does not yet.
                    if data and (data["tick"], data.get("map"), data.get("view")) != last:
                        self.send(data)
                        last = (data["tick"], data.get("map"), data.get("view"))
            except (ConnectionError, OSError):  # the page was closed
                pass
            finally:
                k32.FindCloseChangeNotification(change)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port 0: Windows picks a free one
    port = server.server_address[1]
    out = RECORDINGS if recordings_only else SAVED if save else OUT
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with io.open(out + ".tmp", "w", encoding="utf-8") as file:
        file.write(pointer(port))
    os.replace(out + ".tmp", out)
    print("eye server on http://127.0.0.1:%d/ (page file %s points there)" % (port, out), flush=True)
    server.serve_forever()


def main(argv):
    src = os.path.join(game_folder(), "ucp", "villagestudio", "eye.json")
    unit_names, building_names, lords = names()
    if "--recordings" in argv:
        serve(src, unit_names, building_names, lords, recordings_only=True)
        return
    if "--record" in argv:
        return record(src, lords, int(argv[argv.index("--record") + 1]))
    if "--serve" in argv:
        serve(src, unit_names, building_names, lords)
        return
    if "--save" in argv:
        serve(src, unit_names, building_names, lords, argv[argv.index("--save") + 1])
        return
    if "--match" in argv:
        path, *page = argv[argv.index("--match") + 1 :]
        name = os.path.basename(path).split(".")[0]
        page = page[0] if page else os.path.join(os.path.dirname(OUT), "SAI_partie_%s.html" % name)
        text = match_page(path, scenes.read(os.path.dirname(src)), read_eye(src), unit_names, building_names, recorded(maps_beside(src), lords))
        with io.open(page, "w", encoding="utf-8") as file:
            file.write(text)
        print(page)
        return
    build(src, unit_names, building_names, lords)
    print(SNAPSHOT)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
