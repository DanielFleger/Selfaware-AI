"""Live page of the SamurAI eye: turns ucp/villagestudio/eye.json (written by eye.lua once a game day) into an HTML page that
reloads itself, so Daniel can put it next to the game and compare (Daniel 21.12.2026: "2. ja bitte").

    py -3 ai/eye/eye_page.py            one page now
    py -3 ai/eye/eye_page.py --watch    rewrite the page whenever eye.json changes

Instance: SHC_INSTANZ (default vanilla here), the list in VillageStudio/lib/instanzen.json. Names come from the lexicon
(SHC_LEXICON_PATH, default ../shc-lexicon): units.json and buildings_spec.json.
"""

import html
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
LEXICON = os.environ.get("SHC_LEXICON_PATH", os.path.join(os.path.dirname(REPO), "shc-lexicon"))
INSTANCES = os.path.join(os.path.dirname(REPO), "VillageStudio", "lib", "instanzen.json")
OUT = os.path.join(os.path.expanduser("~"), "Documents", "DD-Berichte", "SAI", "SAI_auge_live.html")
RELOAD = 2  # time: the page reloads every 2 s; eye.json changes once a game day (50 ticks), so nothing is missed at normal speed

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
        for x in json.load(io.open(os.path.join(data, "units.json"), encoding="utf-8"))["units"].values():
            de = german.game(88, x["type"]) if german else ""
            units[x["type"]] = de or x.get("liga_name") or x.get("code_name")
        bs = json.load(io.open(os.path.join(data, "buildings_spec.json"), encoding="utf-8"))["buildings"]
        for x in bs.values() if isinstance(bs, dict) else bs:
            de = german.name_de(x.get("liga_key") or "") if german else None
            buildings[x["bt"]] = de or x.get("liga_key") or x.get("bt_name")
        # computer lords 2-17: German cr.tex group 79, entry 239 + 9 x (type - 2) (Ratte, Schlange, Schwein, Wolf, ...)
        for t in range(2, 18):
            lords[t] = german.game(79, 239 + 9 * (t - 2)) if german else "KI-Art %d" % t
    except (OSError, ValueError, KeyError):
        pass
    return units, buildings, lords


def counts(table, owner, label):
    rows = sorted(((label.get(int(k.split(":")[1]), "Typ " + k.split(":")[1]), n) for k, n in table.items()
                   if int(k.split(":")[0]) == owner), key=lambda r: -r[1])
    return ", ".join("%s %d" % (html.escape(str(a)), n) for a, n in rows) or "–"


def page(data, unit_names, building_names, source, lords=None):
    owners = {int(k.split(":")[0]) for k in list(data["units"]) + list(data["buildings"])}
    out = ["<!doctype html><html lang=de><head><meta charset=utf-8><meta http-equiv=refresh content=%d>" % RELOAD,
           "<title>SamurAI – Auge live</title><style>body{font-family:Segoe UI,Arial;margin:16px;background:#14161a;color:#e8e8e8}"
           "table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #333;padding:4px 8px;text-align:left;vertical-align:top}"
           "th{background:#222}.k{color:#9ab}</style></head><body>",
           "<h2>SamurAI – was das Auge sieht</h2>",
           "<p>Karte: <b>%s</b></p><p class=k>Spieltakt %d (Tag %d) · Quelle %s · Seite erneuert alle %d s · gebaut %s</p>"
           % (html.escape(data.get("map") or "?"), data["tick"], data["tick"] // 50, html.escape(source), RELOAD, time.strftime("%d.%m.%Y %H:%M:%S"))]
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
        out.append("<h3>Spieler %d %s</h3><table>" % (sp, "(Mensch)" if p["ai_type"] == 0 else "(Computer: %s)" % html.escape((lords or {}).get(p["ai_type"], "KI-Art %d" % p["ai_type"]))))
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
    out.append("</body></html>")
    return "\n".join(out)


def build(src, unit_names, building_names, lords=None):
    data = json.load(io.open(src, encoding="utf-8"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    io.open(OUT + ".tmp", "w", encoding="utf-8").write(page(data, unit_names, building_names, src, lords))
    os.replace(OUT + ".tmp", OUT)


def main(argv):
    src = os.path.join(game_folder(), "ucp", "villagestudio", "eye.json")
    unit_names, building_names, lords = names()
    if "--watch" not in argv:
        build(src, unit_names, building_names, lords)
        print(OUT)
        return
    last = None
    print("watching", src, "->", OUT)
    while True:
        try:
            m = os.path.getmtime(src)
            if m != last:
                build(src, unit_names, building_names, lords)
                last = m
        except (OSError, ValueError):
            pass
        time.sleep(1)  # time: poll once a second; the page itself reloads every 2 s


if __name__ == "__main__":
    main(sys.argv[1:])
