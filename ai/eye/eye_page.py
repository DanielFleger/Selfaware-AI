"""Live page of the SamurAI eye: shows ucp/villagestudio/eye.json (written by eye.lua every game tick, Daniel 21.12.2026:
"Jeden takt") so Daniel can put it next to the game and compare (Daniel 21.12.2026: "2. ja bitte").

    py -3 ai/eye/eye_page.py            one fixed page now (SAI_auge_schnappschuss.html, it does not change)
    py -3 ai/eye/eye_page.py --serve    the live page: a small server on this PC pushes every new eye.json to the open page

No clock anywhere (Daniel 21.12.2026: "Ja, so umbauen" - a pusher instead of waiting times): the server sleeps until Windows
reports a change in the eye's folder and then sends the new view at once (server-sent events); the page only listens. The port is
whatever Windows gives free; the server writes the page file OUT so that it sends the browser on to the running server.

Instance: SHC_INSTANZ (default vanilla here), the list in VillageStudio/lib/instanzen.json. Names come from the lexicon
(SHC_LEXICON_PATH, default ../shc-lexicon): units.json and buildings_spec.json.
"""

import ctypes
import html
import io
import json
import os
import sys
import time
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(REPO, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
from selfaware.game.ucp.shared_file import open_shared  # noqa: E402

LEXICON = os.environ.get("SHC_LEXICON_PATH", os.path.join(os.path.dirname(REPO), "shc-lexicon"))
INSTANCES = os.path.join(
    os.environ.get("SELFAWARE_VILLAGE_STUDIO_PATH")
    or os.path.join(os.path.dirname(REPO), "VillageStudio"),
    "lib",
    "instanzen.json",
)
OUT = os.path.join(
    os.path.expanduser("~"), "Documents", "DD-Berichte", "SAI", "SAI_auge_live.html"
)  # points to the server
SNAPSHOT = os.path.join(
    os.path.dirname(OUT), "SAI_auge_schnappschuss.html"
)  # one fixed view, without the server
INFINITE = 0xFFFFFFFF  # source: WinBase.h INFINITE - wait for the next change, however long it takes (no clock)
FILE_NOTIFY = (
    0x01 | 0x08 | 0x10
)  # source: WinNT.h FILE_NOTIFY_CHANGE_FILE_NAME | _SIZE | _LAST_WRITE

DAY_TICKS = 50  # source: shc-lexicon popularity_rules.json calendar day_ticks (one game day)
BAD_HANDLE = ctypes.c_void_p(-1).value  # source: WinBase.h INVALID_HANDLE_VALUE

# goods 1..24 in game order: the game's own German names, cr.tex group 2 entries 1-24 (read 21.12.2026)
GOODS = [
    "Baumstämme",
    "Holz",
    "Hopfen",
    "Steine",
    "Tierhäute",
    "Eisen",
    "Pech",
    "Pech",
    "Getreide",
    "Brot",
    "Käse",
    "Fleisch",
    "Früchte",
    "Bier",
    "Gold",
    "Mehl",
    "Bögen",
    "Armbrust",
    "Lanzen",
    "Piken",
    "Streitkolben",
    "Schwerter",
    "Lederharnisch",
    "Eiserne Rüstung",
]
# tax levels 0-11: cr.tex group 19 entries 7-18 (entry = level + 7, RenderBuildingMenu_Keep)
TAX = [
    "Großzügige Spende",
    "Große Spende",
    "Kleine Spende",
    "Keine Steuern",
    "Niedrige Steuern",
    "Moderate Steuern",
    "Hohe Steuern",
    "Gemeine Steuern",
    "Wuchersteuern",
    "Grausame Steuern",
    "Grausamere Steuern",
    "Grausamste Steuern",
]
# rations 0-4: cr.tex group 23 entries 3, 4, 5, 12, 6 (RenderBuildingMenu_Granary: 3 -> entry 12, 4 -> entry 6)
RATIONS = [
    "Keine Rationen",
    "Halbe Rationen",
    "Volle Rationen",
    "Extra-Rationen",
    "Doppelte Ration",
]


def game_folder():
    want = os.environ.get("SHC_INSTANZ", "vanilla")
    with io.open(INSTANCES, encoding="utf-8") as f:
        lst = json.load(f)
    for e in lst["instanzen"]:
        if want in (e["name"], str(e["nummer"])):
            return os.path.join(lst["stamm"], e["ordner"])
    sys.exit("instance %r not in %s" % (want, INSTANCES))


def names():
    """German game names by type: units from the German cr.tex group 88 (entry = unit type), buildings through the lexicon's
    German helper (build-menu texts); English name where the lexicon has no German one."""
    units, buildings, lords = {}, {}, {}
    data = os.path.join(LEXICON, "data", "research", "shc_wiki")
    try:
        sys.path.insert(0, os.path.join(LEXICON, "tools", "research"))
        import wiki_de

        german = wiki_de.German()
    except Exception:  # lexicon missing or older: English names only
        german = None
    try:
        with io.open(os.path.join(data, "units.json"), encoding="utf-8") as f:
            unit_rows = json.load(f)["units"].values()
        for x in unit_rows:
            de = german.game(88, x["type"]) if german else ""
            units[x["type"]] = de or x.get("liga_name") or x.get("code_name")
        with io.open(os.path.join(data, "buildings_spec.json"), encoding="utf-8") as f:
            bs = json.load(f)["buildings"]
        for x in bs.values() if isinstance(bs, dict) else bs:
            de = german.name_de(x.get("liga_key") or "") if german else None
            buildings[x["bt"]] = de or x.get("liga_key") or x.get("bt_name")
        # computer lords 2-17: German cr.tex group 79, entry 239 + 9 x (type - 2) (Ratte, Schlange, Schwein, Wolf, ...)
        for t in range(2, 18):
            lords[t] = german.game(79, 239 + 9 * (t - 2)) if german else "KI-Art %d" % t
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
    rows = sorted(
        (
            (label.get(int(k.split(":")[1]), "Typ " + k.split(":")[1]), n)
            for k, n in table.items()
            if int(k.split(":")[0]) == owner
        ),
        key=lambda r: -r[1],
    )
    return ", ".join("%s %d" % (html.escape(str(a)), n) for a, n in rows) or "–"


HEAD = (
    "<!doctype html><html lang=de><head><meta charset=utf-8>"
    "<title>SamurAI – Auge live</title><style>body{font-family:Segoe UI,Arial;margin:16px;background:#14161a;color:#e8e8e8}"
    "table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #333;padding:4px 8px;text-align:left;vertical-align:top}"
    "th{background:#222}.k{color:#9ab}.off{color:#f88}</style></head><body>"
)


def view(data, unit_names, building_names, source, lords=None):
    """The part of the page that changes: everything the eye read in one game tick."""
    owners = {int(k.split(":")[0]) for k in list(data["units"]) + list(data["buildings"])}
    cost = data.get("cost") or {}
    spent = (
        " · Auge braucht je Takt im Mittel %d µs (gemessen im Spiel, %d Takte)"
        % (cost["sum"] // cost["n"], cost["n"])
        if cost.get("n")
        else ""
    )
    out = [
        "<h2>SamurAI – was das Auge sieht</h2>",
        "<p>Karte: <b>%s</b></p><p class=k>Spieltakt %d (Tag %d) · Quelle %s · gebaut %s%s</p>"
        % (
            html.escape(data.get("map") or "?"),
            data["tick"],
            data["tick"] // DAY_TICKS,
            html.escape(source),
            time.strftime("%d.%m.%Y %H:%M:%S"),
            spent,
        ),
    ]
    for p in data["players"]:
        sp = p["slot"]
        if p["population"] == 0 and sp not in owners:
            continue
        g = p["goods"]
        goods = ", ".join("%s %d" % (GOODS[i], v) for i, v in enumerate(g) if v and i != 14)
        tax = TAX[p["tax_level"]] if 0 <= p["tax_level"] < len(TAX) else p["tax_level"]
        rations = RATIONS[p["rations"]] if 0 <= p["rations"] < len(RATIONS) else p["rations"]
        parts = ", ".join(
            "%s %+.2f" % (n, p[k] / 100)
            for n, k in (
                ("Nahrung", "pop_food"),
                ("Steuer", "pop_tax"),
                ("Gedränge", "pop_crowding"),
                ("Bier", "pop_ale"),
                ("Religion", "pop_religion"),
                ("Angstfaktor", "pop_fear"),
                ("Jahrmarkt", "pop_fair"),
            )
            if p[k]
        )
        out.append(
            "<h3>Spieler %d %s</h3><table>"
            % (
                sp,
                "(Mensch)"
                if p["ai_type"] == 0
                else "(Computer: %s)"
                % html.escape((lords or {}).get(p["ai_type"], "KI-Art %d" % p["ai_type"])),
            )
        )
        for a, b in (
            ("Gold", g[14]),
            ("Beliebtheit", "%.0f" % (p["popularity"] / 100)),
            ("Teile je Woche", parts or "–"),
            ("Einwohner / Wohnplätze", "%d / %d" % (p["population"], p["housing"])),
            ("Armee", p["army"]),
            ("Bauern-Uhr", "%d von 4000" % p["peasant_clock"]),
            ("Steuer", tax),
            ("Rationen", rations),
            ("Angstfaktor-Stufe", p["fear_level"]),
            ("Wochen ohne Nahrung", p["weeks_without_food"]),
            ("Waren", goods or "–"),
            ("Einheiten", counts(data["units"], sp, unit_names)),
            ("Gebäude", counts(data["buildings"], sp, building_names)),
        ):
            out.append("<tr><th>%s</th><td>%s</td></tr>" % (a, b))
        out.append("</table>")
    if 0 in owners:
        out.append(
            "<h3>Niemandem (Tiere, Neutrale)</h3><p>%s</p>" % counts(data["units"], 0, unit_names)
        )
    return "\n".join(out)


def page(data, unit_names, building_names, source, lords=None):
    return HEAD + view(data, unit_names, building_names, source, lords) + "</body></html>"


LIVE = (
    HEAD + "<p id=s class=off>Warte auf das Auge …</p><div id=v></div><script>"
    "const v=document.getElementById('v'),st=document.getElementById('s'),s=new EventSource('/events');"
    "s.onmessage=e=>{st.textContent='';v.innerHTML=JSON.parse(e.data)};"
    "s.onerror=()=>{st.textContent='Auge-Melder nicht erreichbar (py -3 ai/eye/eye_page.py --serve läuft nicht)'};"
    "</script></body></html>"
)


def pointer(port):
    """The page file Daniel opens with his button: it only sends the browser on to the running server's live page."""
    url = "http://127.0.0.1:%d/" % port
    return (
        HEAD
        + "<p>Auge live: <a href='%s'>%s</a></p><script>location.replace('%s')</script></body></html>"
        % (url, url, url)
    )


def build(src, unit_names, building_names, lords=None):
    with open_shared(src) as f:
        data = json.loads(f.read().decode("utf-8"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with io.open(SNAPSHOT + ".tmp", "w", encoding="utf-8") as f:
        f.write(page(data, unit_names, building_names, src, lords))
    os.replace(SNAPSHOT + ".tmp", SNAPSHOT)


def read_eye(src):
    """eye.json, or None while the eye is in the middle of writing it: a view has the same number at its beginning and its end."""
    try:
        with open_shared(src) as file:
            data = json.loads(file.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("write") == data.get("written") else None


def serve(src, unit_names, building_names, lords):
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FindFirstChangeNotificationW.restype = wintypes.HANDLE
    k32.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
    k32.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
    k32.FindNextChangeNotification.restype = wintypes.BOOL
    k32.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.WaitForSingleObject.restype = wintypes.DWORD
    folder = os.path.dirname(src)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data):
            msg = json.dumps(view(data, unit_names, building_names, src, lords))
            self.wfile.write(("data: %s\n\n" % msg).encode("utf-8"))
            self.wfile.flush()

        def do_GET(self):
            if self.path == "/":
                body = LIVE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path != "/events":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            change = k32.FindFirstChangeNotificationW(folder, False, FILE_NOTIFY)
            if change in (
                None,
                BAD_HANDLE,
            ):  # the eye's folder is missing: say so instead of waiting on nothing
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
                    if not k32.FindNextChangeNotification(change):
                        break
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
    with io.open(OUT + ".tmp", "w", encoding="utf-8") as f:
        f.write(pointer(port))
    os.replace(OUT + ".tmp", OUT)
    print(
        "eye server on http://127.0.0.1:%d/ (page file %s points there)" % (port, OUT), flush=True
    )
    try:
        server.serve_forever()
    finally:
        if hasattr(server, "server_close"):
            server.server_close()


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
