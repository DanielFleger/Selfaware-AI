"""Live page of the SamurAI eye: shows ucp/villagestudio/eye.json (written by eye.lua every game tick, Daniel 21.12.2026:
"Jeden takt") so Daniel can put it next to the game and compare (Daniel 21.12.2026: "2. ja bitte").

Since 31.12.2026 the page (scene.html) is a map with every unit, building and tree on it: a click on one shows its whole status, from
the scene (scene.py), with the reason and what comes next (causes.py). What each player has stands beside it, as before. While the
server runs it follows every view of the eye and writes the lives of everybody down (lives.py, data/research/lives); the page gets
the same lines and can go back to any moment of the match. It asks for the next view when it has drawn the last one (/look).

    py -3 ai/eye/eye_page.py            one fixed page now (SAI_auge_schnappschuss.html, it does not change)
    py -3 ai/eye/eye_page.py --serve    the live page: a small server on this PC pushes every new eye.json to the open page

No clock anywhere (Daniel 21.12.2026: "Ja, so umbauen" - a pusher instead of waiting times): the server sleeps until Windows
reports a change in the eye's folder and then sends the new view at once (server-sent events); the page only listens. The port is
whatever Windows gives free; the server writes the page file OUT so that it sends the browser on to the running server.

Instance: SHC_INSTANZ (default vanilla here), the list in VillageStudio/lib/instanzen.json. Names come from the lexicon
(SHC_LEXICON_PATH, default ../shc-lexicon): units.json and buildings_spec.json.
"""

import base64
import collections
import ctypes
import html
import io
import json
import os
import re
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
import scene as scenes  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
LEXICON = os.environ.get("SHC_LEXICON_PATH", os.path.join(os.path.dirname(REPO), "shc-lexicon"))
INSTANCES = os.path.join(os.path.dirname(REPO), "VillageStudio", "lib", "instanzen.json")
OUT = os.path.join(os.path.expanduser("~"), "Documents", "DD-Berichte", "SAI", "SAI_auge_live.html")  # points to the server
LIVES = os.path.join(REPO, "data", "research", "lives")  # one file for each match the server has followed
SNAPSHOT = os.path.join(os.path.dirname(OUT), "SAI_auge_schnappschuss.html")  # one fixed view, without the server
INFINITE = 0xFFFFFFFF  # source: WinBase.h INFINITE - wait for the next change, however long it takes (no clock)
FILE_NOTIFY = 0x01 | 0x08 | 0x10  # source: WinNT.h FILE_NOTIFY_CHANGE_FILE_NAME | _SIZE | _LAST_WRITE

DAY_TICKS = 50  # source: shc-lexicon popularity_rules.json calendar day_ticks (one game day)
HERS = 16  # source: ai/run.py HER_COMPUTER - current_ai of the computer player whose seat SamurAI has in the lobby
BAD_HANDLE = ctypes.c_void_p(-1).value  # source: WinBase.h INVALID_HANDLE_VALUE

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
PICK = re.compile(r"([ubt])([0-9]{1,5})")  # what is chosen on the page: a unit, a building or a tree with its number
MOST_LINES = 4000  # so many lines of the lives go out in one answer, so that a long match does not stop the page; a choice of this file
OUTSIDE, GROUND = 0, 1
# what a tile looks like on the page, the first that fits. source of the bits: ai/brain/ways.py (Logic1.hpp)
LOOKS = (
    (0x30, 9),  # the border of the map
    (0x40000000, 4),  # moat
    (0x100 | 0x800 | 0x400000, 7),  # wall, stairs, crenellated wall
    (scenes.DEPOSITS[6][0], 13),  # iron
    (scenes.DEPOSITS[4][0], 12),  # stone
    (scenes.DEPOSITS[7][0], 14),  # pitch
    (0x1 | 0x100000, 2),  # sea, river
    (0x200000, 3),  # ford
    (0x80, 5),  # rock
    (0x20000000, 8),  # marsh
    (0x2000000 | 0x4000000 | 0x8000000, 11),  # hops, apple trees, dairy yard
)
# source: TreeType.hpp; the German words are SAI's own
TREES = {0: "Baum", 1: "Olivenbaum", 2: "Dattelpalme", 3: "Kokospalme", 4: "Kirschbaum", 15: "Apfelbaum"}
FIGHTERS = [kind for kind, group in scenes.GROUP.items() if group in ("fighter", "lord", "engine")]


def page_names(unit_names, building_names):
    """What the page needs to know once: the names of the kinds and the fixed words."""
    words = {part: scenes.WORDS[part] for part in ("body", "work", "task", "building", "tree", "harm")}
    return {"units": unit_names, "buildings": building_names, "words": words, "goods": GOODS, "fighters": FIGHTERS, "lord": 55, "trees": TREES}


def page_land(land):
    """The map for the page: for each of 400 x 400 tiles what it looks like, how high it is, which building stands on it and which part
    of the map it belongs to: whoever stands on a tile of one part can walk to every other tile of it."""
    size, known = scenes.SIZE, {}
    areas = scenes.array("H", bytes(2 * size * size))
    ground, height, sites = bytearray(size * size), bytearray(size * size), scenes.array("H", bytes(2 * size * size))
    for y in range(size):
        begin, end = land.begins[y], land.ends(y)
        at = y * size + land.firsts[y]
        for n, what in enumerate(land.logic[begin:end], at):
            kind = known.get(what)
            if kind is None:
                kind = known[what] = next((look for bits, look in LOOKS if what & bits), GROUND)
            ground[n] = kind
        height[at : at + end - begin] = land.height[begin:end].tobytes()
        sites[at : at + end - begin] = land.building[begin:end]
        areas[at : at + end - begin] = land.area[begin:end]
    pack = lambda layer: base64.b64encode(bytes(layer)).decode("ascii")  # noqa: E731
    return {"number": land.number, "ground": pack(ground), "height": pack(height), "sites": pack(sites), "areas": pack(areas)}


def page_pick(scene, pick):
    """The status of what is chosen on the page, with every field of its record; None when it is not there (any more)."""
    found = PICK.fullmatch(pick or "")
    if not found or scene.view != scenes.MATCH:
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


def page_look(scene, data, lords, pick="", ways=False):
    """What the page shows of one view beside the lines of the lives. `data`: the same view of eye.json (or a neighbour of it), for the
    names of the players."""
    players = {p["slot"]: player_name(p, lords) for p in (data or {}).get("players", ())}
    match = scene.view == scenes.MATCH
    return {
        "number": scene.number, "tick": scene.tick, "match": match, "land": scene.land.number if scene.land else None,
        "map": (data or {}).get("map"), "cost": (data or {}).get("whole"), "players": players,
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


def told_page(look, lines, land, unit_names, building_names, picks=None, note="", more=""):
    """The page with a match inside, from the lines of its lives (lives.py): it can be played and gone through without a server."""
    inside = {"names": page_names(unit_names, building_names), "land": land, "picks": picks or {}, "look": look, "note": note,
              "more": more, "lines": [json.loads(line) for line in lines]}
    text = json.dumps(inside, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    with io.open(SCENE_PAGE, encoding="utf-8") as file:
        return file.read().replace("const FIXED = null; /*FIXED*/", "const FIXED = " + text + ";", 1)


class Newest:
    """The newest whole scene, read once for everybody who asks, and the lives of everybody up to it. `follow` runs in a thread of its
    own and takes every view as soon as the eye has written it, whether a page is open or not."""

    def __init__(self, src, folder=None):
        self.src, self.scene, self.data, self.new = src, None, None, threading.Condition()
        self.scribe = lives.Scribe(folder)
        self.trouble = None  # what went wrong at the last view; the page shows it

    def look(self):
        """Takes the newest view, if there is another one than the last."""
        scene = scenes.read(os.path.dirname(self.src), self.scene)
        if scene is None or (self.scene is not None and (scene.born, scene.number) == (self.scene.born, self.scene.number)):
            return
        data = read_eye(self.src)
        with self.new:
            self.scene, self.data = scene, data or self.data
            self.scribe.take(scene, data)
            self.new.notify_all()

    def follow(self, change, wait):
        """`wait` sleeps until something in the eye's folder is another than before."""
        while True:
            try:
                self.look()
                self.trouble = None
            except Exception as error:  # one bad view must not end it: nobody would write the rest of the match down
                text = "%s: %s" % (type(error).__name__, error)
                if text != self.trouble:
                    traceback.print_exc()
                self.trouble = text
                with self.new:
                    self.new.notify_all()
            wait(change)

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


def serve(src, unit_names, building_names, lords):
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FindFirstChangeNotificationW.restype = wintypes.HANDLE
    k32.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
    k32.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
    k32.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    folder = os.path.dirname(src)
    newest = Newest(src, LIVES)

    def wait(change):
        k32.WaitForSingleObject(change, INFINITE)
        k32.FindNextChangeNotification(change)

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
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def look(self, query):
            """The newest view as soon as it is another one than the page has, and the lines of the lives the page does not have yet."""
            scene, data, book, written = newest.after(query.get("after"))
            found = page_look(scene, data, lords, query.get("pick"), "ways" in query)
            begin = int(query.get("line") or 0) if query.get("book") == str(book) else 0
            lines = written[begin : begin + MOST_LINES]
            found |= {"book": book, "line": begin + len(lines), "rest": len(written) > begin + len(lines), "trouble": newest.trouble or newest.scribe.trouble}
            text = json.dumps(found, separators=(",", ":"))
            self.answer(('%s,"lines":[%s]}' % (text[:-1], ",".join(lines))).encode("utf-8"))

        def do_GET(self):
            asked = urllib.parse.urlsplit(self.path)
            try:
                if asked.path == "/":
                    with io.open(SCENE_PAGE, "rb") as file:
                        self.answer(file.read(), "text/html")
                    return
                if asked.path == "/names":
                    self.answer(page_names(unit_names, building_names))
                    return
                if asked.path == "/look":
                    self.look(dict(urllib.parse.parse_qsl(asked.query)))
                    return
                if asked.path == "/land":
                    scene, *_ = newest.after(None)
                    self.answer(page_land(scene.land) if scene and scene.land else None)
                    return
            except (ConnectionError, OSError, ValueError):  # the page was closed or has asked for something else meanwhile
                return
            if self.path != "/events":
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
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    io.open(OUT + ".tmp", "w", encoding="utf-8").write(pointer(port))
    os.replace(OUT + ".tmp", OUT)
    print("eye server on http://127.0.0.1:%d/ (page file %s points there)" % (port, OUT), flush=True)
    server.serve_forever()


def main(argv):
    src = os.path.join(game_folder(), "ucp", "villagestudio", "eye.json")
    unit_names, building_names, lords = names()
    if "--serve" in argv:
        serve(src, unit_names, building_names, lords)
        return
    build(src, unit_names, building_names, lords)
    print(SNAPSHOT)


if __name__ == "__main__":
    main(sys.argv[1:])
