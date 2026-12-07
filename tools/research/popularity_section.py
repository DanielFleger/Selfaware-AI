"""Part 4 of the SHC wiki: popularity - how the game computes it, base game and Team-Liga side by side (P1 map; Daniel
06.12.2026 20:34 "alles was positiven oder negative Beliebtheit gibt ... wie schnell fällt etwas in welchen intervallen", 21:40
"Ja, Teil 4 beginnen").

Facts of the base game: data/research/shc_wiki/popularity_rules.json (code lines, read by hand). Team-Liga: liga_ai.json, applied
the way the rebalancer module applies it (rebalancer-1.1.3 init.lua / templates.lua - lines in the json "liga_rules"); nothing
typed twice. Game names: cr.tex of both installs (groups and entries in the json).
"""

import io
import json
import math
import os
import re
import sys

RULES = os.path.join("data", "research", "shc_wiki", "popularity_rules.json")
# which column holds the base value of which Team-Liga column, by the first two English heads of a table (Daniel 06.12.2026 23:51:
# the Liga columns follow the page's Balance switch; with "Base game" they show the base value)
SWITCH_PAIRS = {
    ("Part (game name)", "Condition"): [[2, 3]],
    ("Coverage", "Ale, base game"): [[1, 2], [3, 4]],
    ("Popularity", "Skirmish: clock per tick"): [[1, 3], [2, 4]],
    ("Level", "Name in the game"): [[2, 4], [3, 5]],
    ("Rations", "Name in the game"): [[5, 6]],
    ("Population", "Working inns for 100 %"): [[3, 4]],
    ("Level", "Popularity per week, base game"): [[1, 2], [3, 4], [5, 6]],
}
SWITCH_JS = """<script>(function(){
var mod=document.getElementById('mod'); if(!mod)return;
function apply(){var liga=mod.value==='liga';
 [].forEach.call(document.querySelectorAll('table.sw'),function(t){var pairs=JSON.parse(t.getAttribute('data-pairs'));
  [].forEach.call(t.rows,function(tr){var c=tr.cells;pairs.forEach(function(p){var l=c[p[1]],b=c[p[0]];if(!l||!b)return;
   if(l.getAttribute('data-liga')===null)l.setAttribute('data-liga',l.innerHTML);
   l.innerHTML=liga?l.getAttribute('data-liga'):b.innerHTML;});});});
 var pm=document.getElementById('pc-mode'); if(pm){pm.value=liga?'liga':'game';pm.dispatchEvent(new Event('change'));}}
mod.addEventListener('change',apply); apply();})();</script>"""
WEEKS_PER_MONTH = 4  # source: TransformAndRenderPercentage @ 00433c20 line 16 - the report shows (value * 4) / 100
HUNDREDTHS = 100  # source: same line - the value is kept in hundredths of a point (updatePopularity limits 0..10000)
STEP = 25  # source: rebalancer templates.lua lines 42-51 - "x * 0x147AE148 >> 32 >> 1, * 0x19": rounded down to 25
TAX_NEUTRAL_BASE = 3  # source: rebalancer init.lua line 1383 (neutral_level = 3) and updatePopularity lines 129-177 (level 3 +25)


def shown(v):
    """What the game's report shows for a weekly value: (value * 4) / 100, C division toward zero."""
    n = v * WEEKS_PER_MONTH
    q = abs(n) // HUNDREDTHS
    return q if n >= 0 else -q


def scaled(x, thresholds, multipliers):
    """rebalancer templates.discrete_scaling_code: piecewise linear over x (coverage in %) - below t1 x * m1, then each part
    (x - t_i) * m_(i+1) - capped at the last threshold, then rounded down to a multiple of 25."""
    acc, prev = 0, 0
    for t, m in zip(thresholds, multipliers):
        if x < t:
            return ((acc + (x - prev) * m) // STEP) * STEP
        acc += (t - prev) * m
        prev = t
    return (acc // STEP) * STEP


def base_step(x, steps):
    """The base game's coverage steps: [(first %, bonus), ...] - the last step whose first % x reaches."""
    out = 0
    for first, bonus in steps:
        if x >= first:
            out = bonus
    return out


def cr_pair(h, group, index):
    e, d = h["cr_en"](group), h["cr_de"](group)
    return (e[index] if index < len(e) else "", d[index] if index < len(d) else "")


def val(v):
    """'+175 (shown +7)' - weekly hundredths and what the report shows per month."""
    return "%+d (%+d)" % (v, shown(v)) if v else "0 (0)"


def points(liga_path, h):
    ui, esc, src, gt = h["ui"], h["esc"], h["src"], h["gt"]

    def rtable(head, rows):
        """A table whose header cells are ready two-language HTML (the sheet's rtable translates plain English heads)."""
        th = "".join("<th>%s</th>" % x for x in head)
        tb = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows)
        # the Team-Liga columns follow the Balance switch: (base column, Liga column) by the first two English heads
        en = [re.sub("<[^>]+>", "", re.search(r"<span class='en'>(.*?)</span>", x).group(1)) if "class='en'" in x else x for x in head]
        pairs = SWITCH_PAIRS.get((en[0], en[1] if len(en) > 1 else ""))
        sw = " class='sw' data-pairs='%s'" % json.dumps(pairs) if pairs else ""
        return ("<div style='overflow-x:auto'><table%s border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
                "<tr>%s</tr>%s</table></div>" % (sw, th, tb))

    def code(en):
        """A code reference in both languages (only the words line / lines change)."""
        return ui(en, en.replace("lines", "Zeilen").replace("line", "Zeile"))
    r = json.load(io.open(RULES, encoding="utf-8"))
    liga = json.load(io.open(liga_path, encoding="utf-8"))
    lr = r["liga_rules"]

    # --- Team-Liga values, computed the rebalancer's way -------------------------------------------------------------------
    tax = liga.get("taxation", {})
    gold = [float(g) for g in tax.get("gold", [])]
    zero = [i for i, g in enumerate(gold) if math.floor(g * 100) == 0]  # init.lua lines 1385-1390, the last zero wins
    neutral = zero[-1] if zero else TAX_NEUTRAL_BASE
    tax_pop = tax.get("popularity", [])
    food = liga.get("food", {})
    rb = food.get("ration_bonuses")  # [none and no food, half, extra, double] - init.lua lines 1245-1262
    vb = food.get("variety_bonuses")  # [2, 3, 4 kinds] - init.lua lines 1264-1275
    beer, rel, ff, pop = liga.get("beer", {}), liga.get("religion", {}), liga.get("fear_factor", {}), liga.get("population", {})

    def liga_for(part, i):
        """The Team-Liga's weekly value for row i of a part, None where the Liga leaves the base value."""
        k = part["key"]
        if k == "tax" and tax_pop:
            return tax_pop[i]
        if k == "food" and rb and vb:
            # rows: population 0, no food, none, half, normal, extra, double, 2 / 3 / 4 kinds
            return [None, rb[0], rb[0], rb[1], None, rb[2], rb[3], vb[0], vb[1], vb[2]][i]
        if k == "religion" and i >= 5:
            return [rel.get("church_bonus"), rel.get("cathedral_bonus")][i - 5]
        return None

    # --- table A: every part ------------------------------------------------------------------------------------------------
    rows = []
    for part in r["parts"]:
        en_name, de_name = cr_pair(h, *part["name"])
        for i, (c_en, c_de, v) in enumerate(part["rows"]):
            lv = liga_for(part, i)
            if part["key"] == "fear":
                top = part["per_level"] * part["max_level"]
                b_cell = ui("level x %d: level +%d = %s, level -%d = %s" % (part["per_level"], part["max_level"], val(top),
                                                                         part["max_level"], val(-top)),
                            "Stufe x %d: Stufe +%d = %s, Stufe -%d = %s" % (part["per_level"], part["max_level"], val(top),
                                                                         part["max_level"], val(-top)))
                tbl = ff.get("popularity_table") or []
                l_cell = (ui("table, level -5 to +5: %s" % ", ".join(val(x) for x in tbl),
                             "Tabelle, Stufe -5 bis +5: %s" % ", ".join(val(x) for x in tbl)) if tbl else ui("as base game", "wie Grundspiel"))
            elif part["key"] in ("ale", "religion") and i < 5:
                b_cell = esc(val(v))
                l_cell = ui("see the coverage table below", "siehe Abdeckungstabelle unten")
            else:
                b_cell = esc(val(v))
                l_cell = esc(val(lv)) if lv is not None else ui("as base game", "wie Grundspiel")
                if part["key"] == "tax" and i == neutral:
                    l_cell += " " + ui("- the Liga's level without tax (gold 0.00)", "- die Stufe ohne Steuer in der Liga (Gold 0,00)")
            name = gt(en_name, de_name) if i == 0 else ""
            rows.append([name, ui(c_en, c_de), b_cell, l_cell,
                         code("%s lines %s" % (r["function"].split(" @")[0], part["lines"])) if i == 0 else ""])
    t_a = rtable([ui("Part (game name)", "Teil (Name im Spiel)"), ui("Condition", "Bedingung"),
                  ui("Base game: per week (report per month)", "Grundspiel: je Woche (Anzeige je Monat)"),
                  ui("Team-Liga: per week (report per month)", "Team-Liga: je Woche (Anzeige je Monat)"), ui("Code", "Codestelle")], rows)

    # --- table B: ale and religion by coverage --------------------------------------------------------------------------------
    steps = {p["key"]: p["steps"] for p in r["parts"] if "steps" in p}
    ale_base, rel_base = steps["ale"], steps["religion"]
    # the rows: every threshold of both games, plus the tens between (a display choice, no game value)
    cov = sorted(set([s[0] for s in ale_base + rel_base] + list(beer.get("thresholds", [])) + list(rel.get("thresholds", []))
                     + list(range(0, 101, 10))))  # source: display rows (0-100 % in tens), not a game value
    rows_b = []
    for x in cov:
        lb = scaled(x, beer["thresholds"], beer["multipliers"]) if beer.get("multipliers") else None
        lrv = scaled(x, rel["thresholds"], rel["multipliers"]) if rel.get("multipliers") else None
        rows_b.append([esc("%d %%" % x), esc(val(base_step(x, ale_base))), esc(val(lb)) if lb is not None else "-",
                       esc(val(base_step(x, rel_base))), esc(val(lrv)) if lrv is not None else "-"])
    t_b = rtable([ui("Coverage", "Abdeckung"), ui("Ale, base game", "Bierausschank, Grundspiel"), ui("Ale, Team-Liga", "Bierausschank, Team-Liga"),
                  ui("Religion, base game", "Religion, Grundspiel"), ui("Religion, Team-Liga", "Religion in der Team-Liga")], rows_b)

    # --- table C: timed events ------------------------------------------------------------------------------------------------
    rows_c = []
    for ev in r["events"]:
        n_en, n_de = cr_pair(h, *ev["name"])
        m_en, m_de = cr_pair(h, 201, ev["action"]) if ev.get("action") is not None else ("", "")
        eff_en = ev["effect"] + ("; " + ev["at_start"] if ev.get("at_start") else "")
        eff_de = ev["effect_de"] + ("; " + ev["at_start_de"] if ev.get("at_start_de") else "")
        rows_c.append([gt(n_en, n_de), gt(m_en, m_de) if m_en else "", esc(str(ev["weeks"])), ui(eff_en, eff_de),
                       code("processSingleplayerEvents case %s line %d; updatePopularity lines %s (%s)" % (ev["case"], ev["set_line"], ev["effect_lines"], ev["count"]))])
    t_c = rtable([ui("Event", "Ereignis"), ui("Message of the game", "Meldung des Spiels"), ui("Weeks", "Wochen"),
                  ui("Effect (hundredths per week)", "Wirkung (Hundertstel je Woche)"), ui("Code", "Codestelle")], rows_c)

    # --- table D: arrivals and leaving ----------------------------------------------------------------------------------------
    a = r["arrivals"]
    sk_l = pop.get("gathering_rate_skirmish")
    rows_d = []
    for i, inc in enumerate(a["skirmish"]):
        lo, hi = i * a["index_divisor"], min(i * a["index_divisor"] + a["index_divisor"] - 1, r["limits"]["max"])

        def ticks(step):
            if not step:
                return "-"
            span = (a["clock"]["max"] - a["clock"]["start"]) if step > 0 else a["clock"]["start"]
            return "%s%d" % ("+" if step > 0 else "-", math.ceil(span / abs(step)))

        li = sk_l[i] if sk_l else None
        rows_d.append([esc("%d-%d %%" % (lo // HUNDREDTHS, hi // HUNDREDTHS)), esc("%+d" % inc), esc(ticks(inc)),
                       esc("%+d" % li) if li is not None else "-", esc(ticks(li)) if li is not None else "-",
                       esc("%+d / %+d" % (a["scenario_small"][i], a["scenario_large"][i]))])
    t_d = rtable([ui("Popularity", "Beliebtheit"), ui("Skirmish: clock per tick", "Gefecht: Uhr je Takt"),
                  ui("ticks until a peasant comes (+) or goes (-)", "Takte bis ein Bauer kommt (+) oder geht (-)"),
                  ui("Team-Liga: clock per tick", "Team-Liga: Uhr je Takt"), ui("Team-Liga: ticks", "Team-Liga: Takte"),
                  ui("Campaign: population up to %d / more" % a["large_town_above"], "Kampagne: Bevölkerung bis %d / mehr" % a["large_town_above"])], rows_d)

    cal = r["calendar"]
    w = r["weekly_order"]["functions"]
    intro = ui(
        "Once per game week (%d game ticks; %d weeks = one month, %d months = one year) %s runs for every player with a keep and a "
        "campground (lines %s). Popularity is kept in hundredths, %d to %d (= 0 to 100 shown, lines %s). There is no target value "
        "that the shown value follows: each week the game adds the sum of all parts below. The game's popularity report shows each "
        "part per month: (weekly value x %d) / %d, rounded toward 0 - e.g. +175 per week shows +7. Before it, in the same tick: %s "
        "(%s). A player with fewer than %d people and popularity under %d gets %d at once (lines %s) - in that week no part is "
        "added, the parts stand in the else branch."
        % (cal["week_ticks"], cal["month_weeks"], cal["year_months"], r["function"], r["when"]["lines"], r["limits"]["min"],
           r["limits"]["max"], r["limits"]["source"].split("lines ")[-1], WEEKS_PER_MONTH, HUNDREDTHS, ", ".join(w[:-1]),
           r["weekly_order"]["source"], r["reset"]["population_below"], r["reset"]["popularity_below"], r["reset"]["set_to"],
           r["reset"]["source"].split("lines ")[-1]),
        "Einmal je Spielwoche (%d Spieltakte; %d Wochen = ein Monat, %d Monate = ein Jahr) läuft %s für jeden Spieler mit Bergfried "
        "und Lagerfeuer (Zeilen %s). Die Beliebtheit steht in Hundertsteln, %d bis %d (= 0 bis 100 angezeigt, Zeilen %s). Es gibt "
        "keinen Zielwert, dem die Anzeige folgt: jede Woche zählt das Spiel die Summe aller Teile unten dazu. Der Beliebtheitsbericht "
        "des Spiels zeigt jeden Teil je Monat: (Wochenwert x %d) / %d, Richtung 0 gerundet - z. B. +175 je Woche zeigt +7. Davor im "
        "selben Takt: %s (%s). Ein Spieler mit weniger als %d Leuten und einer Beliebtheit unter %d bekommt sofort %d (Zeilen %s) - "
        "in dieser Woche kommt kein Teil dazu, die Teile stehen im else-Zweig."
        % (cal["week_ticks"], cal["month_weeks"], cal["year_months"], r["function"], r["when"]["lines"], r["limits"]["min"],
           r["limits"]["max"], r["limits"]["source"].split("lines ")[-1], WEEKS_PER_MONTH, HUNDREDTHS, ", ".join(w[:-1]),
           r["weekly_order"]["source"].replace("lines", "Zeilen"), r["reset"]["population_below"], r["reset"]["popularity_below"],
           r["reset"]["set_to"], r["reset"]["source"].split("lines ")[-1]))
    liga_txt = ui(
        "Team-Liga: the module rebalancer 1.1.3 writes the values of liga_ai.json into the game (%s). Taxes: %s - in liga_ai.json "
        "level %d has 0.00 gold, so level %d is the neutral level there (base game: level %d). Food: %s. Ale: %s. Religion: %s. "
        "Fear factor: %s. Population: %s. Not changed by the Liga: crowding, fair, the events."
        % (lr["loaded"], lr["taxation"], neutral, neutral, TAX_NEUTRAL_BASE, lr["food"], lr["beer"], lr["religion"], lr["fear_factor"],
           lr["population"]),
        "Team-Liga: das Modul rebalancer 1.1.3 schreibt die Werte aus liga_ai.json ins Spiel (%s). Steuern: %s - in liga_ai.json hat "
        "Stufe %d 0,00 Gold, also ist dort Stufe %d die neutrale Stufe (Grundspiel: Stufe %d). Nahrung: %s. Bier: %s. Religion: %s. "
        "Angstfaktor: %s. Bevölkerung: %s. Nicht von der Liga geändert: Überfüllung, Jahrmarkt, die Ereignisse."
        % (lr["loaded_de"], lr["taxation_de"], neutral, neutral, TAX_NEUTRAL_BASE, lr["food_de"], lr["beer_de"], lr["religion_de"],
           lr["fear_factor_de"], lr["population_de"]))
    clock = ui(
        "Peasants come and go every tick, not weekly (%s): each player has a clock from %d to %d that moves by a step per tick; the "
        "step comes from a table indexed by popularity / %d (lines %s). A step of 0 sets the clock to %d (lines %s). At %d a peasant "
        "comes when the population is below the housing limit and fewer than %d wait at the campfire (lines %s); at 0 one leaves "
        "when peasants + workers are more than %d (lines %s); both set the clock back to %d. So from %d it takes %d / step ticks. "
        "GM_SOLITARY (campaign and single scenarios) takes its own two tables, split at a population of %d. %s."
        % (a["source"], a["clock"]["min"], a["clock"]["max"], a["index_divisor"], a["rule_lines"]["increment"], a["clock"]["start"],
           a["rule_lines"]["zero_increment"], a["clock"]["max"], a["clock"]["camp_limit"], a["rule_lines"]["arrive"],
           a["clock"]["leave_above"], a["rule_lines"]["leave"], a["clock"]["start"], a["clock"]["start"], a["clock"]["start"],
           a["large_town_above"], a["tables_source"]),
        "Bauern kommen und gehen in jedem Takt, nicht wöchentlich (%s): jeder Spieler hat eine Uhr von %d bis %d, die sich je Takt um "
        "einen Schritt bewegt; der Schritt kommt aus einer Tabelle nach Beliebtheit / %d (Zeilen %s). Ein Schritt 0 stellt die Uhr "
        "auf %d (Zeilen %s). Bei %d kommt ein Bauer, wenn die Bevölkerung unter der Wohngrenze liegt und weniger als %d am Lagerfeuer "
        "warten (Zeilen %s); bei 0 geht einer, wenn Bauern + Arbeiter mehr als %d sind (Zeilen %s); beides stellt die Uhr zurück auf "
        "%d. Von %d aus dauert es also %d / Schritt Takte. GM_SOLITARY (Kampagne und Einzelszenarien) nimmt zwei eigene Tabellen, geteilt bei einer "
        "Bevölkerung von %d. %s."
        % (a["source"].replace("lines", "Zeilen").replace("every tick, not weekly", "jeden Takt, nicht wöchentlich"),
           a["clock"]["min"], a["clock"]["max"], a["index_divisor"], a["rule_lines"]["increment"], a["clock"]["start"],
           a["rule_lines"]["zero_increment"], a["clock"]["max"], a["clock"]["camp_limit"], a["rule_lines"]["arrive"],
           a["clock"]["leave_above"], a["rule_lines"]["leave"], a["clock"]["start"], a["clock"]["start"], a["clock"]["start"],
           a["large_town_above"], a["tables_source_de"]))
    # open points of the checker 06.12.2026, read 07.12.2026 (Daniel 18:10 "Ja, Teil 4 weiter"): start value, the full clock,
    # what else reads the popularity
    start = ui(r["start"]["en"], r["start"]["de"])
    clock += " " + ui(a["full_clock"]["en"], a["full_clock"]["de"])
    t_e = rtable([ui("What", "Was"), ui("Rule", "Regel"), ui("Code", "Codestelle")],
                 [[ui(x["what_en"], x["what_de"]), ui(x["rule_en"], x["rule_de"]), ui(x["code_en"], x["code_de"])] for x in r["reads"]])
    html = ("<p>%s</p><p>%s</p><h3>%s</h3>%s<p class='note'>%s</p><h3>%s</h3>%s<h3>%s</h3><p class='note'>%s</p>%s<h3>%s</h3><p>%s</p>%s"
            "<h3>%s</h3>%s<p class='note'>%s</p>%s") % (
        intro, start, ui("All parts, base game and Team-Liga", "Alle Teile, Grundspiel und Team-Liga"), t_a,
        "".join("<br>%s" % ui(p["detail"], p.get("detail_de", p["detail"])) for p in r["parts"] if p.get("detail")) + "<br>" +
        ui("Worst part: the game keeps the code of the largest negative part in someCount40 (%s)." % r["worst_part"]["source"],
           "Schlimmster Teil: das Spiel merkt sich die Nummer des größten negativen Teils in someCount40 (%s)."
           % r["worst_part"]["source"].replace("lines", "Zeilen")),
        ui("Ale and religion by coverage", "Bierausschank und Religion nach Abdeckung"), t_b,
        ui("Timed events (scenario events of the map editor)", "Zeit-Ereignisse (Szenario-Ereignisse des Karteneditors)"),
        ui(r["events_source"], r["events_source_de"]), t_c,
        ui("Peasants coming and going", "Bauern kommen und gehen"), clock, t_d,
        ui("What else reads the popularity", "Was die Beliebtheit sonst noch steuert"), t_e, liga_txt,
        src("%s; %s" % (RULES, liga_path)))
    return [{"titel": "4. Popularity: how the game computes it", "hint": "popularity_rules.json (tools/research/popularity_section.py)",
             "html": html, "rat": ""},
            {"titel": "4. Taxes: levels, gold and popularity", "hint": "popularity_rules.json 'taxes' (tools/research/popularity_section.py)",
             "html": tax_html(r, gold, tax_pop, neutral, h, rtable, code), "rat": ""},
            {"titel": "4. Food: rations, eating, empty stores", "hint": "popularity_rules.json 'food' (tools/research/popularity_section.py)",
             "html": food_html(r, rb, h, rtable), "rat": ""},
            {"titel": "4. Ale: inns, coverage, flagons", "hint": "popularity_rules.json 'ale' (tools/research/popularity_section.py)",
             "html": ale_html(r, beer, h, rtable, ale_base), "rat": ""},
            {"titel": "4. Religion: blessing, churches", "hint": "popularity_rules.json 'religion' (tools/research/popularity_section.py)",
             "html": religion_html(r, rel, h), "rat": ""},
            {"titel": "4. Fear factor: levels and what they change", "hint": "fear_factor.json (read 03.12.2026; tools/research/popularity_section.py)",
             "html": fear_html(ff, h, rtable), "rat": ""},
            {"titel": "4. The sum: calculator", "hint": "popularity_rules.json + liga_ai.json (tools/research/popularity_section.py)",
             "html": calc_html(r, liga, rb, vb, tax_pop, beer, rel, ff, pop, h, neutral), "rat": ""}]


def calc_html(r, liga, rb, vb, tax_pop, beer, rel, ff, pop, h, neutral_liga=3):
    """P7: a calculator over the rules of this part - every number comes from popularity_rules.json and liga_ai.json at build time."""
    ui = h["ui"]
    parts = {p["key"]: p for p in r["parts"]}
    food_rows = [x[2] for x in parts["food"]["rows"]]  # pop 0, no food, rations 0-4, kinds 2-4
    crowd = parts["crowding"]["rows"]
    fear_lv = json.load(io.open(os.path.join("data", "research", "shc_wiki", "fear_factor.json"), encoding="utf-8"))["levels"]
    data = {
        "tax": {"game": [x[2] for x in parts["tax"]["rows"]], "liga": tax_pop or [x[2] for x in parts["tax"]["rows"]]},
        "rations": {"game": food_rows[2:7], "liga": [rb[0], rb[1], food_rows[4], rb[2], rb[3]] if rb else food_rows[2:7]},
        "kinds": {"game": [0, 0] + food_rows[7:10], "liga": [0, 0] + (list(vb) if vb else food_rows[7:10])},
        "no_food": {"game": food_rows[1], "liga": rb[0] if rb else food_rows[1]},
        # first crowding value of each row: 0 for "under 101", else the number the row starts with ("101-120", "181 or more")
        "crowd_first": [0 if i == 0 else int(c[0].split("-")[0].split()[0]) for i, c in enumerate(crowd)],
        "crowd_pen": [c[2] for c in crowd],
        "fair": parts["fair"]["rows"][0][2],
        "ale_steps": parts["ale"]["steps"], "rel_steps": parts["religion"]["steps"],
        "church": {"game": parts["religion"]["rows"][5][2], "liga": rel.get("church_bonus", parts["religion"]["rows"][5][2])},
        "cathedral": {"game": parts["religion"]["rows"][6][2], "liga": rel.get("cathedral_bonus", parts["religion"]["rows"][6][2])},
        "ale_liga": [beer.get("thresholds"), beer.get("multipliers")] if beer.get("multipliers") else None,
        "rel_liga": [rel.get("thresholds"), rel.get("multipliers")] if rel.get("multipliers") else None,
        "fear": {"game": fear_lv["popularity"]["game"], "liga": ff.get("popularity_table") or fear_lv["popularity"]["game"]},
        "clock": {"game": r["arrivals"]["skirmish"], "liga": pop.get("gathering_rate_skirmish") or r["arrivals"]["skirmish"],
                  "start": r["arrivals"]["clock"]["start"], "max": r["arrivals"]["clock"]["max"], "div": r["arrivals"]["index_divisor"]},
        "neutral": {"game": r["taxes"]["neutral"], "liga": neutral_liga},
        "step": STEP, "max": r["limits"]["max"], "week_ticks": r["calendar"]["week_ticks"], "month_weeks": r["calendar"]["month_weeks"],
    }

    def field(fid, en, de, inp):
        return "<label class='pc-row'><span class='pc-l'>%s</span>%s</label>" % (ui(en, de), inp)

    def sel(fid, opts, val0):
        return "<select id='%s'>%s</select>" % (fid, "".join("<option value='%s'%s>%s</option>" % (v, " selected" if v == val0 else "", t)
                                                           for v, t in opts))

    num = lambda fid, lo, hi, v: "<input id='%s' type='number' min='%d' max='%d' value='%d' style='width:70px'>" % (fid, lo, hi, v)
    chk = lambda fid: "<input id='%s' type='checkbox'>" % fid
    form = "".join([
        field("pc-mode", "Rules", "Regeln", sel("pc-mode", [("game", "Base game / Grundspiel"), ("liga", "Team-Liga")], "liga")),
        field("pc-tax", "Tax level (0-11; base game starts at 3, Team-Liga at 2)", "Steuerstufe (0-11; Grundspiel beginnt bei 3, Team-Liga bei 2)", num("pc-tax", 0, 11, 3)),
        field("pc-nogold", "No gold in the treasury", "Kein Gold in der Schatzkammer", chk("pc-nogold")),
        field("pc-rat", "Rations (0 none - 4 double)", "Rationen (0 keine - 4 doppelte)", num("pc-rat", 0, 4, 2)),
        field("pc-kinds", "Kinds of food eaten (0-4)", "Gegessene Nahrungsarten (0-4)", num("pc-kinds", 0, 4, 1)),
        field("pc-nofood", "No food in stock", "Keine Nahrung im Lager", chk("pc-nofood")),
        field("pc-ale", "Ale coverage %", "Bierausschank %", num("pc-ale", 0, 100, 0)),
        field("pc-rel", "Blessed people %", "Gesegnete Leute %", num("pc-rel", 0, 100, 0)),
        field("pc-church", "Church", "Kirche", chk("pc-church")),
        field("pc-cath", "Cathedral", "Kathedrale", chk("pc-cath")),
        field("pc-fear", "Fear factor level (-5 to +5)", "Angstfaktor-Stufe (-5 bis +5)", num("pc-fear", -5, 5, 0)),
        field("pc-crowd", "Crowding value", "Überfüllungswert", num("pc-crowd", 0, 400, 0)),
        field("pc-fair", "Fair running", "Jahrmarkt läuft", chk("pc-fair")),
        field("pc-now", "Popularity now (0-100)", "Beliebtheit jetzt (0-100)", num("pc-now", 0, 100, 50)),
    ])
    out = "<div id='pc-out' class='openbox'></div>"
    js = """<script>(function(){
var D=%s;
function g(id){return document.getElementById(id);}
function stepOf(x,st){var o=0;for(var i=0;i<st.length;i++){if(x>=st[i][0])o=st[i][1];}return o;}
function scaled(x,t,m){var acc=0,prev=0;for(var i=0;i<t.length;i++){if(x<t[i])return Math.floor((acc+(x-prev)*m[i])/D.step)*D.step;acc+=(t[i]-prev)*m[i];prev=t[i];}return Math.floor(acc/D.step)*D.step;}
function shown(v){var n=v*4;var q=Math.floor(Math.abs(n)/100);return n>=0?q:-q;}
function calc(){
 var m=g('pc-mode').value, de=document.body.classList.contains('lang-de');
 var tax=+g('pc-tax').value, rat=+g('pc-rat').value, kinds=+g('pc-kinds').value, ale=+g('pc-ale').value, rel=+g('pc-rel').value;
 var fear=+g('pc-fear').value, crowd=+g('pc-crowd').value, now=+g('pc-now').value;
 var food=g('pc-nofood').checked?D.no_food[m]:D.rations[m][rat]+(rat>0?D.kinds[m][kinds]:0); // rations 0: kinds eaten 0 (00458ad0 lines 40-43)
 var cp=0;for(var i=0;i<D.crowd_first.length;i++){if(crowd>=D.crowd_first[i])cp=D.crowd_pen[i];}
 var t=(g('pc-nogold').checked&&tax<D.neutral[m])?D.tax[m][D.neutral[m]]:D.tax[m][tax]; // a bribe without gold counts as the neutral level
 var a=(m==='liga'&&D.ale_liga)?scaled(ale,D.ale_liga[0],D.ale_liga[1]):stepOf(ale,D.ale_steps);
 var r=(m==='liga'&&D.rel_liga)?scaled(rel,D.rel_liga[0],D.rel_liga[1]):stepOf(rel,D.rel_steps);
 if(g('pc-church').checked)r+=D.church[m]; if(g('pc-cath').checked)r+=D.cathedral[m]; if(r<0)r=0;
 var f=D.fear[m][fear+5], fair=g('pc-fair').checked?D.fair:0;
 var sum=food+cp+t+a+r+f+fair;
 var p=now*100, weeks='-';
 if(sum>0){weeks=Math.ceil((D.max-p)/sum);}else if(sum<0){weeks=Math.ceil(p/-sum);}
 var idx=Math.min(D.clock[m].length-1,Math.floor(p/D.clock.div)), st=D.clock[m][idx], every='-';
 if(st>0)every=Math.ceil((D.clock.max-D.clock.start)/st); else if(st<0)every=Math.ceil(D.clock.start/-st);
 var parts=[['Food','Nahrung',food],['Crowding','Überfüllung',cp],['Tax','Steuern',t],['Ale','Bierausschank',a],['Religion','Religion',r],['Fear factor','Angstfaktor',f],['Fair','Jahrmarkt',fair]];
 var h=parts.map(function(x){return (de?x[1]:x[0])+': '+(x[2]>0?'+':'')+x[2];}).join(' · ');
 h+='<br><b>'+(de?'Summe je Woche: ':'Sum per week: ')+(sum>0?'+':'')+sum+(de?' Hundertstel (Anzeige je Monat ':' hundredths (report per month ')+(shown(sum)>0?'+':'')+shown(sum)+')</b>';
 if(sum!==0)h+='<br>'+(de?(sum>0?'bis 100: ':'bis 0: '):(sum>0?'to 100: ':'to 0: '))+weeks+(de?' Wochen = ':' weeks = ')+(weeks*D.week_ticks)+(de?' Takte':' ticks');
 h+='<br>'+(de?'Bauern-Uhr bei ':'Peasant clock at ')+now+' %%: '+(st>0?'+':'')+st+(de?' je Takt - ':' per tick - ')+(st>0?(de?'ein Bauer kommt alle ':'a peasant comes every '):(st<0?(de?'einer geht alle ':'one leaves every '):''))+(st!==0?every+(de?' Takte (ab 2000)':' ticks (from 2000)'):'');
 g('pc-out').innerHTML=h;
}
['pc-mode','pc-tax','pc-nogold','pc-rat','pc-kinds','pc-nofood','pc-ale','pc-rel','pc-church','pc-cath','pc-fear','pc-crowd','pc-fair','pc-now'].forEach(function(id){g(id).addEventListener('input',calc);g(id).addEventListener('change',calc);});
document.addEventListener('click',function(){setTimeout(calc,0);});
calc();})();</script>""" % json.dumps(data)
    intro = ui("Set the values of one player; the calculator adds the parts of this part like updatePopularity does once per week "
               "(events left out) and shows how many weeks it takes to reach 100 or 0 from now, and the step of the peasant clock "
               "at today's popularity (skirmish table; campaign: see 4. Popularity). Computed from the rules above, not measured "
               "in the game. Crowding value: population x 100 / housing limit while the population is above it, else 0; 150 without housing (updateCrowding @ 00458e60 lines 15-29).",
               "Stell die Werte eines Spielers ein; der Rechner zählt die Teile dieses Teils zusammen wie updatePopularity einmal je "
               "Woche (Ereignisse weggelassen) und zeigt, wie viele Wochen es von jetzt bis 100 oder 0 dauert, und den Schritt der "
               "Bauern-Uhr bei der heutigen Beliebtheit (Gefecht-Tabelle; Kampagne: siehe 4. Beliebtheit). Aus den Regeln oben "
               "gerechnet, nicht im Spiel gemessen. Überfüllungswert: Bevölkerung x 100 / Wohngrenze, solange die Bevölkerung darüber "
               "liegt, sonst 0; ohne Wohnraum 150 (updateCrowding @ 00458e60 Zeilen 15-29).")
    style = ("<style>.pc-row{display:grid;grid-template-columns:260px auto;gap:8px;align-items:center;margin:3px 0}"
             ".pc-l{font-size:13px}</style>")
    return "%s<p>%s</p><div class='pc'>%s</div>%s%s%s" % (style, intro, form, out, js, SWITCH_JS)


def fear_html(ff_liga, h, rtable):
    """The fear factor levels -5..+5 with popularity, work and combat, base game and Team-Liga - from fear_factor.json (the part read
    on 03.12.2026), nothing typed again."""
    ui, esc = h["ui"], h["esc"]
    f = json.load(io.open(os.path.join("data", "research", "shc_wiki", "fear_factor.json"), encoding="utf-8"))
    lv = f["levels"]
    rows = []
    for i, level in enumerate(lv["order"]):
        def pair(k):
            g = lv[k]["game"][i]
            lt = ff_liga.get(lv[k]["liga_key"])
            return g, (lt[i] if lt else None)
        pg, pl = pair("popularity")
        wg, wl = pair("productivity")
        cg, cl = pair("combat")
        rows.append([esc("%+d" % level if level else "0"), esc(val(pg)), esc(val(pl)) if pl is not None else "-",
                     esc("%d %%" % wg), esc("%d %%" % wl) if wl is not None else "-", esc("%d %%" % cg),
                     esc("%d %%" % cl) if cl is not None else "-"])
    t = rtable([ui("Level", "Stufe"), ui("Popularity per week, base game", "Beliebtheit je Woche, Grundspiel"),
                ui("Popularity, Team-Liga", "Beliebtheit, Team-Liga"), ui("Work, base game", "Arbeit, Grundspiel"),
                ui("Work, Team-Liga", "Arbeit, Team-Liga"), ui("Combat, base game", "Kampf, Grundspiel"),
                ui("Combat, Team-Liga", "Kampf, Team-Liga")], rows)
    items = "".join("<li>%s</li>" % ui(x["en"], x["de"]) for x in f["rules"])
    div = ui("Divisor of the level: base game %s, Team-Liga %s (%s)." % (lv["divisor"]["game_en"], lv["divisor"]["liga_en"], lv["divisor"]["source"]),
             "Teiler der Stufe: Grundspiel %s, Team-Liga %s (%s)." % (lv["divisor"]["game_de"], lv["divisor"]["liga_de"], lv["divisor"]["source"]))
    note = ui("Sources of the table: popularity %s; work %s; combat %s. Which building counts how: see each building's "
              "'Fear factor' block in part 2." % (lv["popularity"]["source"], lv["productivity"]["source"], lv["combat"]["source"]),
              "Quellen der Tabelle: Beliebtheit %s; Arbeit %s; Kampf %s. Welches Gebäude wie zählt: siehe den Block „Angstfaktor“ "
              "jedes Gebäudes in Teil 2." % (lv["popularity"]["source"], lv["productivity"]["source"], lv["combat"]["source"]))
    # checked again 07.12.2026 (checker 06.12.2026: work, combat and divisor not read) and the Liga's break factor
    checked = "".join("<p class='note'>%s</p>" % ui(lv[k]["en"], lv[k]["de"]) for k in ("checked", "liga_resting") if k in lv)
    return "<ul>%s</ul><p>%s</p>%s<p class='note'>%s</p>%s" % (items, div, t, note, checked)


def religion_html(r, rel, h):
    """How the blessed share comes about (updateUnits, computePopulationStatistics, UpdatePriest) and what it gives."""
    ui = h["ui"]
    g = r["religion"]
    items = [ui(e, d) for e, d in g["rules"][:-1]]  # the last rule (Team-Liga) is written from liga_ai.json below
    base_rows = next(p for p in r["parts"] if p["key"] == "religion")["rows"]
    if rel.get("multipliers"):
        t_, m_ = rel["thresholds"], rel["multipliers"]
        items.append(ui(
            "Team-Liga: the steps become a slope over the blessed %% (thresholds %s, multipliers %s, rounded down to 25 - see the "
            "coverage table in 4. Popularity); church %s, cathedral %s instead of %d, %d (rebalancer init.lua lines 1040-1130)" % (
                " / ".join(map(str, t_)), " / ".join(map(str, m_)), rel.get("church_bonus", base_rows[5][2]),
                rel.get("cathedral_bonus", base_rows[6][2]), base_rows[5][2], base_rows[6][2]),
            "Team-Liga: aus den Stufen wird eine Rampe über die Gesegneten in %% (Schwellen %s, Faktoren %s, auf 25 abgerundet - "
            "siehe die Abdeckungstabelle in 4. Beliebtheit); Kirche %s, Kathedrale %s statt %d, %d (rebalancer init.lua Zeilen "
            "1040-1130)" % (" / ".join(map(str, t_)), " / ".join(map(str, m_)), rel.get("church_bonus", base_rows[5][2]),
                            rel.get("cathedral_bonus", base_rows[6][2]), base_rows[5][2], base_rows[6][2])))
    calc = ui("Computed from these rules (not measured): one blessing lasts %d ticks = %d months; a priest comes back to a person "
              "once less than %d ticks (%d months) are left." % (g["bless_ticks"], g["bless_ticks"] // g["month_ticks"],
                                                                g["rebless_below"], g["rebless_below"] // g["month_ticks"]),
              "Aus diesen Regeln gerechnet (nicht gemessen): ein Segen hält %d Takte = %d Monate; ein Priester kommt zu einer Person "
              "zurück, sobald weniger als %d Takte (%d Monate) übrig sind." % (g["bless_ticks"], g["bless_ticks"] // g["month_ticks"],
                                                                               g["rebless_below"], g["rebless_below"] // g["month_ticks"]))
    return "<ul>%s</ul><p>%s</p>" % ("".join("<li>%s</li>" % x for x in items), calc)


def ale_html(r, beer, h, rtable, ale_base):
    """Coverage (computeAleCoverage @ 00458e20) and the inn's flagons (UpdateInn @ 004156f0), base game and Team-Liga."""
    ui, esc = h["ui"], h["esc"]
    a = r["ale"]
    full = HUNDREDTHS  # 100 % coverage
    rows = []
    for n in a["populations"]:
        need = -(-n * full // a["per_inn"])  # inns for 100 %: inns x 3000 / n >= 100
        one = min(full, a["per_inn"] // n)
        lb = scaled(one, beer["thresholds"], beer["multipliers"]) if beer.get("multipliers") else None
        rows.append([esc(str(n)), esc(str(need)), esc("%d %%" % one), esc(val(base_step(one, ale_base))),
                     esc(val(lb)) if lb is not None else ui("as base game", "wie Grundspiel")])
    t = rtable([ui("Population", "Bevölkerung"), ui("Working inns for 100 %", "Arbeitende Schenken für 100 %"),
                ui("Coverage with 1 inn", "Abdeckung mit 1 Schenke"), ui("Base game: popularity per week (month)", "Grundspiel: Beliebtheit je Woche (Monat)"),
                ui("Team-Liga: popularity per week (month)", "Team-Liga: Beliebtheit je Woche (Monat)")], rows)
    fl_liga = beer.get("flagons_per_beer") or a["flagons_per_ale"]
    last = lambda f: f * a["ale_rate"]  # ticks one ale lasts in one inn: flagons x aleRate
    items = "".join("<li>%s</li>" % ui(e, d) for e, d in a["rules"])
    calc = ui("Computed from these rules (not measured in the game): one ale lasts one inn %d flagons x %d ticks = %d ticks = %.1f "
              "months; in the Team-Liga %d x %d = %d ticks = %.1f months." % (
                  a["flagons_per_ale"], a["ale_rate"], last(a["flagons_per_ale"]), last(a["flagons_per_ale"]) / a["month_ticks"],
                  fl_liga, a["ale_rate"], last(fl_liga), last(fl_liga) / a["month_ticks"]),
              "Aus diesen Regeln gerechnet (nicht im Spiel gemessen): ein Bier reicht einer Schenke %d Krüge x %d Takte = %d Takte "
              "= %s Monate; in der Team-Liga %d x %d = %d Takte = %s Monate." % (
                  a["flagons_per_ale"], a["ale_rate"], last(a["flagons_per_ale"]),
                  ("%.1f" % (last(a["flagons_per_ale"]) / a["month_ticks"])).replace(".", ","), fl_liga, a["ale_rate"],
                  last(fl_liga), ("%.1f" % (last(fl_liga) / a["month_ticks"])).replace(".", ",")))
    return "<ul>%s</ul><p>%s</p>%s" % (items, calc, t)


def food_html(r, rb, h, rtable):
    """The food clock (processFoodConsumption @ 00458ad0), one row per ration level for EXAMPLE_PEOPLE people."""
    ui, esc, gt = h["ui"], h["esc"], h["gt"]
    f = r["food"]
    base_rows = next(p for p in r["parts"] if p["key"] == "food")["rows"]
    rows = []
    for k, ra in enumerate(f["rations"]):
        n_en, n_de = cr_pair(h, f["names"]["group"], ra["entry"])
        human = (EXAMPLE_PEOPLE * f["per_person"] * ra["num"]) // ra["den"]
        ai = (((EXAMPLE_PEOPLE * f["per_person_ai_percent"]) // HUNDREDTHS) * ra["num"]) // ra["den"]
        if human:
            per_unit = f["unit_clock"] // human + 1  # the clock must pass 15000 ("15000 < foodClock", line 98)
            month = ui("%d ticks, about %.1f per month" % (per_unit, f["month_ticks"] / per_unit),
                       "%d Takte, rund %s je Monat" % (per_unit, ("%.1f" % (f["month_ticks"] / per_unit)).replace(".", ",")))
        else:
            month = ui("nothing eaten", "es wird nichts gegessen")
        pop_b = base_rows[2 + k][2]  # rows 2-6 of the food part: rations 0-4
        lv = ([rb[0], rb[1], None, rb[2], rb[3]][k]) if rb else None
        rows.append([esc(str(ra["level"])), gt(n_en.strip('"'), n_de.strip('"')), esc("%d" % human), month, esc("%d" % ai),
                     esc(val(pop_b)), esc(val(lv)) if lv is not None else ui("as base game", "wie Grundspiel")])
    t = rtable([ui("Rations", "Rationen"), ui("Name in the game", "Name im Spiel"),
                ui("Food clock per tick, %d people" % EXAMPLE_PEOPLE, "Nahrungsuhr je Takt, %d Leute" % EXAMPLE_PEOPLE),
                ui("One unit eaten every (computed)", "Eine Einheit gegessen alle (gerechnet)"),
                ui("AI outside the campaign: clock per tick", "KI außerhalb der Kampagne: Uhr je Takt"),
                ui("Base game: popularity per week (month)", "Grundspiel: Beliebtheit je Woche (Monat)"),
                ui("Team-Liga: popularity per week (month)", "Team-Liga: Beliebtheit je Woche (Monat)")], rows)
    items = "".join("<li>%s</li>" % ui(e, d) for e, d in f["rules"])
    note = ui("Runs %s. Names: %s. A month = %d ticks (see 4. Popularity)." % (f["every"], f["names"]["source"], f["month_ticks"]),
              "Läuft %s. Namen: %s. Ein Monat = %d Takte (siehe 4. Beliebtheit)." % (
                  f["every"].replace("line", "Zeile").replace("every game tick", "jeden Spieltakt"), f["names"]["source_de"],
                  f["month_ticks"]))
    return "<ul>%s</ul>%s<p class='note'>%s</p>" % (items, t, note)


EXAMPLE_PEOPLE = 100  # source: an example population for the table (not a game value)


def month_gold_base(level, people, neutral):
    """Gold per month of the base game for a constant population: four weeks of ((level - 1) x people) / 2 (tax) or ((5 - level) x
    people) / 2 (bribe), then / 10 (updateTaxing @ 0045bf50 lines 14-46, the two calculate functions line 11 / 14)."""
    if level > neutral:
        return (WEEKS_PER_MONTH * (((level - 1) * people) // 2)) // 10
    if level < neutral:
        return -((WEEKS_PER_MONTH * (((5 - level) * people) // 2)) // 10)
    return 0


def month_gold_liga(level, people, neutral, gold):
    """Gold per month under the rebalancer: tax gold100 x people / 5 / 8 per week, bribe gold100 x people / 5 / 4 / 2, then / 10
    (rebalancer init.lua lines 476-526; the divby10 code divides by 5: magic 0x66666667, sar edx 1)."""
    g = math.floor(gold[level] * 100)
    if level > neutral:
        return (WEEKS_PER_MONTH * (((g * people) // 5) // 8)) // 10
    if level < neutral:
        return -((WEEKS_PER_MONTH * ((((g * people) // 5) // 4) // 2)) // 10)
    return 0


def tax_html(r, gold, tax_pop, neutral, h, rtable, code):
    ui, esc, gt = h["ui"], h["esc"], h["gt"]
    tx = r["taxes"]
    base_pop = next(p for p in r["parts"] if p["key"] == "tax")["rows"]
    rows = []
    for lv in range(tx["levels"]):
        n_en, n_de = cr_pair(h, tx["names"]["group"], tx["names"]["first_entry"] + lv)
        b = month_gold_base(lv, EXAMPLE_PEOPLE, tx["neutral"])
        lg = month_gold_liga(lv, EXAMPLE_PEOPLE, neutral, gold) if gold else None
        if lg is not None:
            lgs = "%+d" % lg if lg else "0"
            l_cell = ui("%s (%.2f)" % (lgs, gold[lv]), "%s (%s)" % (lgs, ("%.2f" % gold[lv]).replace(".", ",")))
        else:
            l_cell = "-"
        rows.append([esc(str(lv)), gt(n_en.strip('"'), n_de.strip('"')), esc("%+d" % b if b else "0"), esc(val(base_pop[lv][2])),
                     l_cell, esc(val(tax_pop[lv])) if tax_pop else "-"])
    t = rtable([ui("Level", "Stufe"), ui("Name in the game", "Name im Spiel"),
                ui("Base game: gold per month, %d people" % EXAMPLE_PEOPLE, "Grundspiel: Gold je Monat, %d Leute" % EXAMPLE_PEOPLE),
                ui("Base game: popularity per week (month)", "Grundspiel: Beliebtheit je Woche (Monat)"),
                ui("Team-Liga: gold per month, %d people (gold per person)" % EXAMPLE_PEOPLE,
                   "Team-Liga: Gold je Monat, %d Leute (Gold je Person)" % EXAMPLE_PEOPLE),
                ui("Team-Liga: popularity per week (month)", "Team-Liga: Beliebtheit je Woche (Monat)")], rows)
    items = [(tx["weekly"]["en"], tx["weekly"]["de"]), (tx["monthly"]["en"], tx["monthly"]["de"]),
             (tx["population_field"], tx["population_field_de"]), (tx["advantage"]["en"], tx["advantage"]["de"]),
             ("Names: " + tx["names"]["source"], "Namen: " + tx["names"]["source_de"]),
             ("Team-Liga: %s In the Liga level %d is the neutral level, but the slider still shows the base game's name for it."
              % (tx["liga"]["en"], neutral),
              "Team-Liga: %s In der Liga ist Stufe %d die neutrale Stufe, der Regler zeigt dafür aber weiter den Namen des "
              "Grundspiels." % (tx["liga"]["de"], neutral))]
    text = "<ul>%s</ul>" % "".join("<li>%s</li>" % ui(e, d) for e, d in items)
    note = ui("Gold: + the treasury gains (tax), - it pays (bribe); exact integer steps of the code for a population that stays at "
              "%d for the 4 weeks - the whole-number weeks make e.g. 164 instead of 165 at 1.65 (412 per week, x 4, / 10). "
              "Popularity: the part 'Tax' of the weekly sum (see 4. Popularity); a bribe level without gold counts like the neutral "
              "level." % EXAMPLE_PEOPLE,
              "Gold: + die Schatzkammer bekommt (Steuer), - sie zahlt (Spende); genaue ganzzahlige Schritte des Codes für eine "
              "Bevölkerung, die 4 Wochen lang bei %d bleibt - die ganzzahligen Wochen machen z. B. 164 statt 165 bei 1,65 (412 je "
              "Woche, x 4, / 10). Beliebtheit: der Teil „Steuern“ der Wochensumme (siehe 4. Beliebtheit); eine Spendenstufe ohne "
              "Gold zählt wie die neutrale Stufe." % EXAMPLE_PEOPLE)
    return "%s%s<p class='note'>%s</p>" % (text, t, note)


if __name__ == "__main__":
    sys.exit("built by tools/research/worker_knowledge_sheet.py")
