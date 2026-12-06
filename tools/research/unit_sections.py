"""Unit sections of the SHC wiki page (Plan_SHC_Wiki_Einheiten.md stage C; Daniel 06.12.2026 17:33 "Ja, weiter" after all buildings).

One point per origin group (units.json origin_groups), one section per unit type with the values of the code tables (units.json
'values', unit_values.py from DAT_UnitPropertiesDefinedData, byte-checked against the Team-Liga exe), the Team-Liga values
(liga_ai.json units, written by the rebalancer into the same tables), the game's name (editor button text or cr.tex group 88) and
the game's help text (help_texts.json units). Workers (27 types) have their own sections further up; 3 types are not used.
Rewritten 06.12.2026 after the checker: labels say what the code does with each table (notice 'range' is a tick interval, 'movable'
is a gate for group orders, 'climb towers' means allowed on walls and towers), Liga speedLevel / meleeEngage shown, melee table per
target, missile damage is a base value (halved for siege engines, scaled by fear factor, shot height ...).
"""

import io
import json
import os

D = os.path.join("data", "research", "shc_wiki")
# table -> (English label, German label, Liga key or None, Liga value converter)
LABELS = [
    ("DAT_BASE_HP", "health", "Lebenspunkte", "health", None),
    ("DAT_ARROW_DAMAGE", "base damage an arrow does to it", "Grundschaden, den ein Pfeil ihr macht", "arrowDamage", None),
    ("DAT_BOLT_DAMAGE", "base damage a crossbow bolt (and other missiles) does to it", "Grundschaden, den ein Armbrustbolzen (und andere Geschosse) ihr macht", "xbowDamage", None),
    ("DAT_STONE_DAMAGE", "base damage a sling stone does to it", "Grundschaden, den ein Schleuderstein ihr macht", "stoneDamage", None),
    ("DAT_UNIT_MOVEMENT_SPEED_ARRAY", "speed level (smaller = faster)", "Tempostufe (kleiner = schneller)", "speedLevel", None),
    ("DAT_UNIT_ENEMY_NOTICE_RANGE", "how often it looks for the nearest enemy (every value + 1 ticks)",
     "wie oft sie den nächsten Feind sucht (alle Wert + 1 Takte)", None, None),
    ("DAT_UNIT_CAN_MELEE", "starts melee fights itself", "greift selbst im Nahkampf an", "meleeEngage", lambda v: int(bool(v))),
    ("DAT_ABLE_TO_CLIMB_TOWERS", "may go onto walls and towers", "darf auf Mauern und Türme", "allowedOnWalls", lambda v: int(bool(v))),
    ("DAT_UNIT_CLIMB", "counts as climbing for path finding (unitCanClimb)", "zählt als kletternd für die Wegsuche (unitCanClimb)", None, None),
    ("DAT_NotBlessableUnits", "cannot be blessed (1 = yes)", "kann nicht gesegnet werden (1 = ja)", None, None),
    ("DAT_UNIT_MOVABLE", "takes group move and attack orders", "nimmt Gruppen-Lauf- und Angriffsbefehle an", None, None),
]
NAMED_BY_REBALANCER = {"DAT_SomeUnitStatMatrix5": "jesterUnfriendly", "field66_0x7774": "meleeImmunity"}
SIEGE = {39, 40, 41, 58, 59, 60, 61, 77}  # source: processEntityDamageToUnit @ 00531920 bVar8 types (checker 06.12.2026)
LIGA_ONLY = [("buildingDamage", "damage to buildings (rebalancer key)", "Schaden an Gebäuden (rebalancer-Schlüssel)"),
             ("fortificationDamage", "damage to fortifications (rebalancer key)", "Schaden an Befestigungen (rebalancer-Schlüssel)"),
             ("wallDamage", "damage to walls (rebalancer key)", "Schaden an Mauern (rebalancer-Schlüssel)"),
             ("powerLevel", "strength for triggers like the dog cage (rebalancer key)", "Stärke für Auslöser wie den Hundezwinger (rebalancer-Schlüssel)")]


def points(liga_path, h):
    """h: helpers from worker_knowledge_sheet (ui, mv, esc, src, rtable, german, cr_en, UI)."""
    ui, mv, esc, src, rtable, german, cr_en, UI = (h[k] for k in ("ui", "mv", "esc", "src", "rtable", "german", "cr_en", "UI"))
    units = json.load(io.open(os.path.join(D, "units.json"), encoding="utf-8"))
    us = units["units"] if isinstance(units["units"], list) else list(units["units"].values())
    by_type = {u["type"]: u for u in us}
    liga = json.load(io.open(liga_path, encoding="utf-8"))["units"]
    rec = json.load(io.open(os.path.join(D, "recruit_tables.json"), encoding="utf-8"))
    pic_name = {r["type"]: r for rows in rec["pages"].values() for r in rows}
    help_u = json.load(io.open(os.path.join(D, "help_texts.json"), encoding="utf-8"))["units"]
    g88_en = cr_en(88)
    rp = os.path.join(D, "unit_ranges.json")
    ranges = json.load(io.open(rp, encoding="utf-8"))["units"] if os.path.exists(rp) else {}

    def names(t):
        r = pic_name.get(t)
        if r and r["name_source"] != "no game text found":
            return r["name"]["en"], r["name"]["de"]
        if t < len(g88_en) and g88_en[t]:
            return g88_en[t], german().game(88, t)
        return None, None

    out = []
    # how a missile's damage is computed (stage D; processEntityDamageToUnit @ 00531920, read 06.12.2026)
    lr = json.load(io.open(liga_path, encoding="utf-8")).get("reduce_height_advantage")
    out.append({"titel": "3. Units: how missile damage works", "hint": "processEntityDamageToUnit @ 00531920", "rat": "", "html":
        "<h3 id='units-missiles'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>%s" % (
            ui("How missile damage works", "Wie Geschossschaden entsteht"),
            ui("Start: the target's table value for the missile kind (arrow, sling stone, everything else = crossbow bolt column).",
               "Anfang: der Tabellenwert des Ziels für die Geschossart (Pfeil, Schleuderstein, alles andere = Spalte Armbrustbolzen)."),
            ui("Then the fear factor of the shooter's owner changes it (ComputeDamageFearFactorBonus), siege engines take half.",
               "Dann ändert ihn der Angstfaktor des Schützen-Besitzers (ComputeDamageFearFactorBonus), Belagerungsgeräte nehmen die Hälfte."),
            ui("Shooting upwards: when the missile starts more than 30 height units below the target, it does a third - a ballista bolt "
               "half, and an engineer carrying something takes a twentieth (lines 318-329).",
               "Schuss nach oben: startet das Geschoss mehr als 30 Höheneinheiten unter dem Ziel, macht es ein Drittel - ein "
               "Ballistenbolzen die Hälfte, und ein Baumeister mit Last nimmt ein Zwanzigstel (Zeilen 318-329)."),
            ui("Team-Liga: reduce_height_advantage = %s - by its description the upward penalty becomes 50 %% instead of 66 %% less "
               "(not read in the rebalancer code)." % lr,
               "Team-Liga: reduce_height_advantage = %s - laut ihrer Beschreibung macht ein Schuss nach oben dann 50 %% statt 66 %% "
               "weniger (im rebalancer-Code nicht gelesen)." % lr),
            src("processEntityDamageToUnit @ 00531920 lines 270-329; Liga: config_schema.json reduce_height_advantage"))})
    for key, en, de, types in units["origin_groups"]:
        if key == "unused":
            continue
        if key == "workers":
            body = "<h3 id='units-workers'>%s</h3><p>%s</p>" % (
                ui("Units: " + en, "Einheiten: " + de),
                ui("The %d worker types have their own sections in part 2 (at their buildings)." % len(types),
                   "Die %d Arbeitertypen haben ihre eigenen Abschnitte in Teil 2 (bei ihren Gebäuden)." % len(types)))
            out.append({"titel": "3. Units: %s" % en, "hint": "units.json", "html": body, "rat": ""})
            continue
        body = "<h3 id='units-%s'>%s</h3>" % (key, ui("Units: " + en, "Einheiten: " + de))
        for t in types:
            u = by_type.get(t)
            if not u:
                continue
            n_en, n_de = names(t)
            title = ui("%s (%s = %d)" % (n_en, u["code_name"], t), "%s (%s = %d)" % (n_de, u["code_name"], t)) if n_en else \
                "<code>%s = %d</code> %s" % (esc(u["code_name"]), t, ui("(no game text)", "(kein Spieltext)"))
            r = pic_name.get(t)
            pic = "<img src='%s/%s' alt=''>" % (UI, esc(r["picture"])) if r and r.get("picture") else ""
            lg = liga.get(u["liga_name"]) or {}
            rows = []
            for table, l_en, l_de, lkey, conv in LABELS:
                if table not in u["values"]:
                    continue
                v = u["values"][table]
                lv = lg.get(lkey) if lkey else None
                if lv is not None and conv:
                    lv = conv(lv)
                rows.append([ui(l_en, l_de), mv(str(v), str(lv) if lv is not None else None)
                             + src(table + "[%d]" % t + ("; Liga: liga_ai.json %s" % lkey if lkey else ""))])
            rg = ranges.get(str(t))
            if rg:
                base = str(rg["base"]) if rg["base"] is not None else None
                rows.append([ui("shooting range (table value; the code compares squared distances)",
                                "Schussweite (Tabellenwert; der Code vergleicht Abstände im Quadrat)"),
                             (mv(base, str(rg["liga"]) if rg["liga"] is not None else None) if base else
                              mv("not read here", str(rg["liga"]), "", "hier nicht gelesen"))
                             + src(rg["source"] + "; Liga: liga_ai.json ranges.%s" % rg["key"])])
            if t in SIEGE:
                rows.append([ui("missiles on a siege engine", "Geschosse auf ein Belagerungsgerät"), ui(
                    "the missile values above are halved for this type", "die Geschosswerte oben werden für diesen Typ halbiert")
                    + src("processEntityDamageToUnit @ 00531920 (bVar8), read by the checker; for all units the fear factor, shots "
                          "upwards and some states change the value as well")])
            for lkey, l_en, l_de in LIGA_ONLY:
                if lkey in lg:
                    rows.append([ui(l_en, l_de), mv("in the code, not read here", str(lg[lkey]), "", "im Code, hier nicht gelesen")
                                 + src("liga_ai.json units[%s].%s" % (u["liga_name"], lkey))])
            # melee damage this type does to each target (units.json melee_damage_to = DAT_MELEE_DAMAGE row), Liga: base + per target
            md = u.get("melee_damage_to") or {}
            nz = [(int(k), v) for k, v in md.items() if v]
            if nz or lg.get("baseMeleeDamage") is not None:
                vs = lg.get("meleeDamageVs") or {}
                c_en, c_de = [], []
                for k, v in nz:
                    tu = by_type.get(k)
                    ne, nd = names(k) if tu else (None, None)
                    ne = ne or (tu["code_name"] if tu else str(k))
                    nd = nd or ne
                    lval = vs.get(tu["liga_name"]) if tu else None
                    val = str(v) if lval is None else "%s / Liga %s" % (v, lval)
                    c_en.append("%s: %s" % (ne, val))
                    c_de.append("%s: %s" % (nd, val))
                cells = [ui("; ".join(c_en), "; ".join(c_de))]
                rows.append([ui("melee damage it does, per target", "Nahkampfschaden, den sie macht, je Ziel"),
                             "<details><summary>%s</summary>%s</details>" % (
                                 ui("%d targets" % len(nz), "%d Ziele" % len(nz)), "<br>".join(cells))
                             + (ui("Liga base value for all targets: %s (exceptions above)" % lg["baseMeleeDamage"],
                                   "Liga-Grundwert für alle Ziele: %s (Ausnahmen oben)" % lg["baseMeleeDamage"]) if "baseMeleeDamage" in lg else "")
                             + src("DAT_MELEE_DAMAGE[%d][target] (units.json melee_damage_to); Liga: baseMeleeDamage, meleeDamageVs" % t)])
            o = u.get("origin") or {}
            # how you get it, with the last step (Daniel 06.12.2026 18:12: "in welchem gebäude man diese ausbildet bzw. was der
            # letzte schritt ist ... dann sieht man die kette"): the corrected texts of recruit_tables.json per section
            sec = r.get("section") if r else None
            how = rec["how"].get(sec) if sec else None
            if how:
                rows.append([ui("how you get it", "so bekommt man sie"), ui(how[0], how[1]) + src(o.get("source") or "-")])
            else:
                rows.append([ui("how you get it", "so bekommt man sie"), ui("not recruited; see the code source", "wird nicht rekrutiert; siehe Code-Quelle")
                             + src(o.get("source") or "-")])
            if u["code_name"] == "UT_E_ENGINEER":
                rows.append([ui("what he can do", "was er kann"), ui(
                    "builds siege engines (see the chain at the siege engines), mans siege engines, mangonel and tower ballista "
                    "(order UIT_MAN_SIEGE_EQUIPMENT); with a pot from the oil smelter he becomes the engineer with oil (own editor "
                    "button) - what he does with it: not read on this page yet",
                    "baut Belagerungsgeräte (siehe die Kette bei den Belagerungsgeräten), bemannt Belagerungsgeräte, Mange und "
                    "Balliste (Auftrag UIT_MAN_SIEGE_EQUIPMENT); mit einem Topf aus dem Pechkessel wird er zum Baumeister mit Pech "
                    "(eigener Editor-Knopf) - was er damit macht: auf dieser Seite noch nicht gelesen")
                    + src("UpdateCatapultBuilding @ 0041f3b0 line 95; editor button M_MAPPER_PEOPLE_ENGINEERS_POTS")])
            other = {NAMED_BY_REBALANCER.get(k, k): v for k, v in u["values"].items() if k not in {x[0] for x in LABELS}}
            rows.append([ui("further code tables (meaning not read; two named after the rebalancer)",
                            "weitere Code-Tabellen (Bedeutung nicht gelesen; zwei nach dem rebalancer benannt)"),
                         "<code>%s</code>" % esc(", ".join("%s %s" % (k, v) for k, v in other.items()))])
            hu = help_u.get(str(t)) or {}
            if hu.get("en"):
                helpbox = "<details class='helpbox'><summary>%s</summary><p>%s</p>%s</details>" % (
                    ui("Help text of the game", "Hilfetext des Spiels"),
                    ui(" ".join(hu["en"][1:]), " ".join(hu["de"][1:]) if hu.get("de") else " ".join(hu["en"][1:])), src(hu["source"]))
            else:
                helpbox = "<p class='src'>%s%s</p>" % (ui("No help text of the game for this unit.", "Kein Hilfetext des Spiels für diese Einheit."),
                                                       src(hu.get("source") or "DAT_ChimpHelpArray has no entry"))
            body += "<h4 id='unit-%d'>%s</h4><div class='dirs bld'>%s</div>%s%s" % (
                t, title, pic, rtable(["what", "value (switch: Balance above)"], rows), helpbox)
        out.append({"titel": "3. Units: %s" % en, "hint": "units.json + recruit_tables.json + help_texts.json (tools/research/unit_sections.py)",
                    "html": body + src(units["_about"]), "rat": ""})
    return out
