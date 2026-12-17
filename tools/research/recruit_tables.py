"""Which units each military building gives and what they cost (plan step 3, Daniel 06.12.2026 17:12 "Ja, weiter"; his wish of
03.12.2026 18:49: "welche einheiten aus welchen gebäude rekrutiert werden können. deren vanilla preis").
Rewritten 06.12.2026 after the checker: siege engines are a section of their own with the way they are really built (engineers in
the field / build menu on a tower), crew and Team-Liga cost; the siege tent is the building site, not a unit you get; stables and
dogs as the code shows them; German words only from cr.tex.

Inputs, all read 06.12.2026:
- data/research/shc_wiki/units.json 'origin' per unit type (tools/research/unit_origin.py: ProcessRecruitUnit, euroRecruit,
  nonEuroRecruit, prices from DAT_BarracksUnitCost / the code / DAT_BUILDING_COST).
- names and pictures: map editor people buttons (build_menu groups 26/29, text id -> cr.tex, wiki_nav.game_name; pictures
  docs/research/shc_wiki/ui), button -> unit type from PlaceUnit @ 004381d0; fallback cr.tex group 88 by unit type.
- crew of a siege engine: getRemainingRequiredEngineers @ 005334a0.
- Team-Liga: liga_ai.json units[..].goldCost and buildings[..].cost (written by the rebalancer into the same tables).

Call: python tools/research/recruit_tables.py <export functions dir> <liga_ai.json>
Writes data/research/shc_wiki/recruit_tables.json.
"""

import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import wiki_nav  # noqa: E402

D = os.path.join("data", "research", "shc_wiki")
PAGE = {"barracks": "Barracks", "mercenary_post": "Mercenary post", "engineers_guild": "Engineer's guild", "siege": "Engineer's guild",
        "tunnelers_guild": "Tunneler's guild", "cathedral": "Cathedral", "dog_cage": "Caged war dogs"}
# Team-Liga building names of the siege engines in liga_ai.json 'buildings' (its own keys)
LIGA_SIEGE = {"UT_S_CATAPULT": "Catapult", "UT_S_TREBUCHET": "Trebuchet", "UT_S_TOWER": "Siege tower", "UT_S_BATTERINGRAM": "Battering ram",
              "UT_S_SHIELD": "Portable shield", "UT_S_MANGONEL": "Mangonel", "UT_S_BALLISTA": "Tower Ballista",
              "UT_S_FBALLISTA": "Fire ballista"}
ON_TOWER = ("UT_S_MANGONEL", "UT_S_BALLISTA")  # source: build_menu.json group 14 (military sub menu) holds M_MAPPER_MANGONEL / _BALLISTA
COST_ORDER = ("wood", "stone", "iron", "pitch", "gold")  # source: DAT_BUILDING_COST / liga_ai.json cost order, data_dump.txt


def main(funcs, liga_path):
    units = json.load(io.open(os.path.join(D, "units.json"), encoding="utf-8"))
    us = units["units"] if isinstance(units["units"], list) else list(units["units"].values())
    liga = json.load(io.open(liga_path, encoding="utf-8"))
    code = json.load(io.open(os.path.join(funcs, "004381d0.json"), encoding="utf-8"))["pseudocode"]
    btn_type = {}
    # the last case of the switch (ARAB_BALLISTA) has no 'break' - end a case at the next case or at the closing brace
    for m in re.finditer(r"case (M_MAPPER_PEOPLE_[A-Z_]+):(.*?)(?=case M_MAPPER_|\n    \})", code, re.S):
        t = re.search(r"unitType = (UT_[A-Z0-9_]+);", m.group(2))
        if t:
            btn_type[m.group(1)] = t.group(1)
    tx = json.load(io.open(os.path.join(D, "texts.json"), encoding="utf-8"))
    texts = {k: wiki_nav.cr_tex(tx[k], tx["text_start_byte"]) for k in ("en", "de")}
    texts["lookup"] = json.load(io.open(os.path.join(D, "text_message_lookup.json"), encoding="utf-8"))["rows"]
    nav = json.load(io.open(os.path.join("docs", "research", "shc_wiki", "ui", "nav_assets.json"), encoding="utf-8"))
    by_type_btn = {}
    for g in ("26", "29"):
        for it in nav["groups"][g]:
            ut = btn_type.get(it["mapper_name"])
            if ut and ut not in by_type_btn:
                by_type_btn[ut] = {"name": wiki_nav.game_name(it, texts), "png": (it.get("png") or {}).get("normal"), "button": it["mapper_name"]}
    g88_en, g88_de = texts["en"](88), texts["de"](88)
    # crew per siege engine
    crew_code = json.load(io.open(os.path.join(funcs, "005334a0.json"), encoding="utf-8"))["pseudocode"]
    crew = {m.group(1): int(m.group(2)) for m in re.finditer(r"UVar1 == (UT_S_[A-Z]+)\) \{\s*return (\d+) -", crew_code)}
    default_crew = int(re.search(r"return (\d+) - DAT_UnitsState\.units\[unitID\]\.\s*digTileX[^;]*;\s*\}\s*$", crew_code).group(1))
    # dogs per cage: every 'UT_CAGEDOG' spawn in setupBuildingData @ 00420d20
    setup = json.load(io.open(os.path.join(funcs, "00420d20.json"), encoding="utf-8"))["pseudocode"]
    dog_lines = [setup.count("\n", 0, m.start()) + 1 for m in re.finditer(r"UT_CAGEDOG", setup)]

    pages = {}
    for u in us:
        o = u.get("origin") or {}
        page = PAGE.get(o.get("group"))
        if not page or u["code_name"] == "UT_S_SIEGETENT":  # the tent is the building site of an engine (checker 06.12.2026)
            continue
        b = by_type_btn.get(u["code_name"])
        if b and b["name"]:
            name, name_src = b["name"], "game text of the editor button %s" % b["button"]
        elif u["type"] < len(g88_en) and g88_en[u["type"]]:
            name, name_src = {"en": g88_en[u["type"]], "de": g88_de[u["type"]]}, "cr.tex group 88 entry %d" % u["type"]
        else:
            name, name_src = {"en": u["code_name"], "de": u["code_name"]}, "no game text found"
        row = {"type": u["type"], "code": u["code_name"], "name": name, "name_source": name_src,
               "picture": b["png"] if b else None, "gold": o.get("gold"), "needs": o.get("needs", []),
               "source": "%s; %s" % (o.get("source"), o.get("cost_source") or "-")}
        if o["group"] == "siege":
            row["section"] = "tower" if u["code_name"] in ON_TOWER else "field"
            row["crew"] = crew.get(u["code_name"], default_crew)
            row["cost"] = [o["build_cost"][k] for k in COST_ORDER]
            lb = liga["buildings"].get(LIGA_SIEGE.get(u["code_name"], ""), {})
            row["cost_liga"] = lb.get("cost")
            row["source"] += "; crew: getRemainingRequiredEngineers @ 005334a0; Liga: liga_ai.json buildings[%s].cost" % LIGA_SIEGE.get(u["code_name"])
        else:
            row["section"] = o["group"]
            row["gold_liga"] = (liga["units"].get(u["liga_name"]) or {}).get("goldCost")
            if row["gold_liga"] is not None:
                row["source"] += "; Liga: liga_ai.json units[%s].goldCost (rebalancer edit_units)" % u["liga_name"]
        if o["group"] == "dog_cage":
            row["count"] = len(dog_lines)
            row["source"] = "setupBuildingData @ 00420d20 lines %s (one UT_CAGEDOG each)" % ", ".join(map(str, dog_lines))
        pages.setdefault(page, []).append(row)

    camp_de, camp_en = texts["de"](59)[0], texts["en"](59)[0]  # cr.tex 59/0: the campground's game name
    how = {
        "barracks": ("recruited at the barracks from an idle peasant at the %s; gold plus weapon (and armour, horse). Outside game mode "
                     "GM_SOLITARY with the option 'troops cost gold' off, the gold is 0 (euroRecruit R:35-38)." % camp_en,
                     "an den Unterkünften aus einem freien Bauern am %s rekrutiert; Gold plus Waffe (und Rüstung, Pferd). Außerhalb "
                     "des Spielmodus GM_SOLITARY mit ausgeschalteter Option 'Truppen kosten Gold' ist das Gold 0 (euroRecruit "
                     "R:35-38)." % camp_de),
        "mercenary_post": ("recruited at the mercenary post from an idle peasant; gold only", "am Söldnerposten aus einem freien Bauern; nur Gold"),
        "engineers_guild": ("recruited at the engineers' guild from an idle peasant; gold only", "an der Baumeistergilde aus einem freien Bauern; nur Gold"),
        "tunnelers_guild": ("recruited at the tunnelers' guild from an idle peasant; gold only", "an der Tunnelbauergilde aus einem freien Bauern; nur Gold"),
        "cathedral": ("recruited at the cathedral from an idle peasant; gold only", "an der Kathedrale aus einem freien Bauern; nur Gold"),
        "dog_cage": ("the dogs come with the cage: placing it spawns %d dogs at its entrance; they are paid with the cage" % len(dog_lines),
                     "die Hunde kommen mit dem Zwinger: beim Setzen entstehen %d Hunde an seinem Eingang; bezahlt werden sie mit dem "
                     "Zwinger" % len(dog_lines)),
        # chain in Daniel's words (06.12.2026 18:12) and what the code shows (UpdateCatapultBuilding @ 0041f3b0 lines 52-162)
        "field": ("The chain: 1. select engineers, 2. choose the siege engine in the unit panel (build menu group 61, "
                  "M_MAPPER_ENGINEER_BUILD), 3. place the siege tent - the building site, 4. the engineers walk into the tent by "
                  "themselves, or you send them in (Daniel: at most as many as the engine needs, fewer are possible), 5. every update "
                  "the tent adds its number of engineers to the progress - more engineers build faster; above 320 the engine is done, "
                  "the tent disappears (no rubble) and the engine stands there, 6. with exactly the full crew inside (catapult: 2) "
                  "they man it at once; with fewer, they come out and stand next to the engine (code: order to man it, the engine "
                  "counts 0 crew). An engine with fewer engineers than it needs does nothing - except as cover (shield); a siege "
                  "tower lets its engineers jump out when it docks, then 4 stand there (Daniel 06.12.2026 18:15, from playing). "
                  "Code read for the catapult; the other engines have their own functions (not read one by one).",
                  "Die Kette: 1. Baumeister anwählen, 2. im Einheiten-Fenster das Belagerungsgerät wählen (Baumenü-Gruppe 61, "
                  "M_MAPPER_ENGINEER_BUILD), 3. das Belagerungszelt setzen - die Baustelle, 4. die Baumeister laufen von selbst ins Zelt, "
                  "oder man schickt sie hinein (Daniel: höchstens so viele, wie das Gerät braucht, weniger geht auch), 5. bei jedem "
                  "Durchlauf zählt das Zelt seine Zahl an Baumeistern zum Fortschritt - mehr Baumeister bauen schneller; über 320 ist das "
                  "Gerät fertig, das Zelt verschwindet (ohne Schutt) und das Gerät steht da, 6. sind genau so viele drin, wie es "
                  "braucht (Katapult: 2), bedienen sie es sofort; sind es weniger, kommen sie heraus und stehen neben dem Gerät (Code: "
                  "Auftrag „bemannen“, das Gerät zählt 0 Mann). Ein Gerät mit weniger Baumeistern als nötig tut nichts - außer als "
                  "Deckung (Schild); ein Belagerungsturm lässt beim Andocken seine Baumeister herausspringen, dann stehen dort 4 "
                  "(Daniel 06.12.2026 18:15, aus dem Spiel). Code gelesen beim Katapult; die anderen Geräte haben eigene Funktionen "
                  "(nicht einzeln gelesen)."),
        "tower": ("On towers: placed from the build menu (military sub menu, group 14) onto a tower; engineers man it.",
                  "Auf Türmen: aus dem Baumenü (Militär-Untermenü, Gruppe 14) auf einen Turm gesetzt; Baumeister bedienen es."),
    }
    abg = os.path.join("data", "research", "auge_plan", "lauf_s_20261103", "code_abgleich.json")
    changed = {f["adresse"] for f in json.load(io.open(abg, encoding="utf-8"))}
    st = json.load(io.open(os.path.join(funcs, "004174e0.json"), encoding="utf-8"))["pseudocode"]
    m = re.search(r"numberOfAnimals < '\\x0?(\d)'\) &&\s*\(psVar1 = &DAT_BuildingsState\.buildings\[buildingID\]\.outpostRelatedUnk4, "
                  r"\*psVar1 = \*psVar1 \+ 1,\s*(0x[0-9a-f]+) < ", st)
    if not m:
        raise SystemExit("UpdateStables pattern not found")
    stables = {"max_horses": int(m.group(1)), "calls_per_horse": int(m.group(2), 16) + 1,
               "liga_changed": sorted(a for a in ("004174e0", "00459930", "004598b0", "0052e960") if a in changed),
               "source": "UpdateStables @ 004174e0 (numberOfAnimals < %s, counter > %s); recruiting: euroRecruit @ 0052e960 R:55-61 asks "
                         "recountStablesAndHorses @ 004598b0 (free = horses - taken), linkageBetweenHorseUnitAndStableUnk @ 00459930 "
                         "counts the knight as taken; on the knight's death both counters go down (UpdateKnight @ 00562aa0 lines "
                         "484-490, branch US_DISAPPEAR -> removeTetheredUnitFromBuilding @ 00417450 lines 17-30 and the recount "
                         "validateBuildingTetheredUnits @ 004173d0)" % (m.group(1), m.group(2))}
    out = {"_about": __doc__.split("\n\n")[0], "editor_button_to_type": btn_type, "how": how, "pages": pages, "stables": stables}
    p = os.path.join(D, "recruit_tables.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print(len(btn_type), "buttons; crew", crew, "default", default_crew, "dogs", dog_lines)
    for k, v in pages.items():
        print(k, [(x["code"], x["section"], x.get("gold"), x.get("gold_liga"), x.get("cost"), x.get("cost_liga"), x.get("crew")) for x in v])


if __name__ == "__main__":
    main(*sys.argv[1:])
