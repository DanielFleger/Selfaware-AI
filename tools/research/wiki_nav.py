"""The navigation of the SHC wiki, built like the in-game build menu and fixed at the bottom like in the game (Daniel 01.12.2026 20:52:
"mach das menue doch lieber unten wie es im spiel schon gewoehnt ist - ausserdem mache dann eben animation playback/direktions
darueber"). First request (Daniel 01.12.2026 20:34: "man kann wie im spiel
umschalten, beim drueberhovern wird das gebaeude etwas heller und darueber steht der name. das ganze packst du einfach ganz nach oben
auf die seite und sie ist sticky"; 20:35: only the scroll with the pattern below, the buildings and the 9 tabs).

Input: docs/research/shc_wiki/ui/nav_assets.json (tools/research/build_menu_assets.js) and data/research/shc_wiki/pages.json.
Positions are the game's own (800x600 menu, panel top at y 450); the panel picture is cut at the measured map-frame edge.
"""

import io
import json
import os

UI_DIR = "shc_wiki/ui"  # relative to docs/research/ (the page's folder)


def cr_tex(path, start):
    """Entries of a cr.tex group (250 uint32 group offsets, UTF-16 text, entries split by two zero characters)."""
    import struct

    b = open(path, "rb").read()
    offs = struct.unpack_from("<250I", b, 0)
    return lambda g: (
        b[start + 2 * offs[g] : start + 2 * offs[g + 1]]
        .decode("utf-16-le", "replace")
        .split("\0")[::2]
    )


def game_name(item, texts):
    """The name the game shows on hover, in both languages. The game takes the text id's low 16 bits as index into
    DAT_TextMessageLookupTable and shows cr.tex group / entry of that row (renderConstructionMenu @ 004f64a0; table read by
    tools/research/text_lookup_read.py). Daniel 03.12.2026 08:07: 'low 16 bits = entry of group 8' showed "Player 2's Keep" on the
    pitch ditch - it holds only where the table row says so."""
    tid = int(item.get("text_id") or "0", 16) & 0xFFFF
    rows = texts["lookup"]
    if not tid or tid >= len(rows) or rows[tid]["type"] == 0 or rows[tid]["group"] < 0:
        return None  # messageType 0: the game shows no hover text (004f64a0, switch case 0)
    g, n = rows[tid]["group"], rows[tid]["index"]
    out = {}
    for k in ("en", "de"):
        entries = texts[k](g)
        out[k] = entries[n] if n < len(entries) else ""
    return out


def english(item):
    """English name from the code: the UC label (UC_BLD_WOODCUTTER -> Woodcutter) or the mapper name."""
    label = item.get("position", {}).get("uc_label") or ""
    raw = label
    for pre in ("UC_BLD_", "UC_PLP_", "UC_"):
        if raw.startswith(pre):
            raw = raw[len(pre) :]
            break
    if not raw:
        raw = (
            (item.get("mapper_name") or "").replace("M_MAPPER_PEOPLE_", "").replace("M_MAPPER_", "")
        )
    return raw.replace("_", " ").title()


def ruin_buttons(ui_root):
    """The 13 ruin buttons of the editor menu (group of UC_BLD_RUINS1..13) with picture and game name, for the ruins section."""
    assets = json.load(io.open(os.path.join(ui_root, "nav_assets.json"), encoding="utf-8"))
    tx = json.load(io.open(os.path.join("data", "research", "shc_wiki", "texts.json"), encoding="utf-8"))
    texts = {k: cr_tex(tx[k], tx["text_start_byte"]) for k in ("en", "de")}
    texts["lookup"] = json.load(
        io.open(os.path.join("data", "research", "shc_wiki", "text_message_lookup.json"), encoding="utf-8")
    )["rows"]
    out = []
    for items in assets["groups"].values():
        for i in items:
            label = i["position"].get("uc_label") or ""
            if label.startswith("UC_BLD_RUINS") and i.get("png"):
                out.append({"n": label[len("UC_BLD_RUINS"):], "mapper": i.get("mapper"), "png": i["png"]["normal"],
                            "gn": game_name(i, texts), "src": "%s #%s" % (i["picture"]["gm1"], i["picture"]["index"]),
                            "record": i.get("menu_record")})
    return sorted(out, key=lambda r: int(r["n"]))


def reachable(assets):
    """Groups reachable from the 9 tabs (and their sub menus), in tab order."""
    seen, order = set(), []
    todo = [t["opens_group"] for t in assets["tabs"] if t.get("opens_group") is not None]
    while todo:
        g = todo.pop(0)
        if g in seen or str(g) not in assets["groups"]:
            continue
        seen.add(g)
        order.append(g)
        todo += [
            i["opens_group"] for i in assets["groups"][str(g)] if i.get("opens_group") is not None
        ]
    return order


def nav_html(ui_root, page_sections):
    assets = json.load(io.open(os.path.join(ui_root, "nav_assets.json"), encoding="utf-8"))
    pages = json.load(
        io.open(os.path.join("data", "research", "shc_wiki", "pages.json"), encoding="utf-8")
    )
    top = assets["panel"]["top"]
    tx = json.load(
        io.open(os.path.join("data", "research", "shc_wiki", "texts.json"), encoding="utf-8")
    )
    texts = {k: cr_tex(tx[k], tx["text_start_byte"]) for k in ("en", "de")}
    texts["lookup"] = json.load(
        io.open(os.path.join("data", "research", "shc_wiki", "text_message_lookup.json"), encoding="utf-8")
    )["rows"]
    data = {"tabs": [], "groups": {}, "back": assets.get("background_opens", {}), "root": {}}
    for t in assets["tabs"]:
        if not t.get("png"):
            continue
        data["tabs"].append(
            {
                "x": t["position"]["x"],
                "y": t["position"]["y"] - top,
                "n": t["png"]["normal"],
                "h": t["png"]["hover"],
                "a": t["png"]["active"],
                "gn": game_name(t, texts),
                "open": t.get("opens_group"),
            }
        )
    # units and ruins have no building page: their buttons jump to the unit entry (#unit-<type>, unit_sections.py) or to the ruins
    # section (ruins_html below) - Daniel 06.12.2026 18:20: "kann ich nicht auf die einheiten klicken ... gleiches mit den ruinen"
    shc = os.path.join("data", "research", "shc_wiki")
    unit_anchor = {}
    if os.path.exists(os.path.join(shc, "recruit_tables.json")) and os.path.exists(os.path.join(shc, "units.json")):
        btn = json.load(io.open(os.path.join(shc, "recruit_tables.json"), encoding="utf-8"))["editor_button_to_type"]
        us = json.load(io.open(os.path.join(shc, "units.json"), encoding="utf-8"))["units"]
        code_type = {u["code_name"]: u["type"] for u in (us if isinstance(us, list) else us.values())}
        unit_anchor = {b: "#unit-%d" % code_type[c] for b, c in btn.items() if c in code_type}
    for g in reachable(assets):
        items = []
        for i in assets["groups"][str(g)]:
            if not i.get("png") or i["position"].get("x") in (None, -1):
                continue
            target = pages.get(i.get("mapper_name", ""))
            label = i["position"].get("uc_label") or ""
            extra = unit_anchor.get(i.get("mapper_name", "")) or ("#ruin-%s" % label[len("UC_BLD_RUINS"):]
                                                                   if label.startswith("UC_BLD_RUINS") else "")
            items.append(
                {
                    "x": i["position"]["x"],
                    "y": i["position"]["y"] - top,
                    "n": i["png"]["normal"],
                    "h": i["png"]["hover"],
                    "open": i.get("opens_group"),
                    "name": "" if i.get("opens_group") is not None else english(i),
                    "gn": game_name(i, texts),
                    "code": "%s %s" % (i.get("mapper_name", ""), i["position"].get("uc_label", "")),
                    "src": "%s #%s" % (i["picture"]["gm1"], i["picture"]["index"]),
                    "href": ("#" + page_sections[target]) if target in page_sections else extra,
                }
            )
        data["groups"][str(g)] = items
    # which tab a (sub) group belongs to, so the tab stays marked in sub menus
    for t in assets["tabs"]:
        todo = [t.get("opens_group")]
        while todo:
            g = todo.pop()
            if g is None or str(g) in data["root"] or str(g) not in assets["groups"]:
                continue
            data["root"][str(g)] = str(t.get("opens_group"))
            todo += [i.get("opens_group") for i in assets["groups"][str(g)]]
    panel, edge = assets["panel"], assets["edge"]
    css = (
        # full width like the game: arches left and right (gfx edge picture), the whole panel picture (800 px) with the game's fixed
        # pictures on it - slate over the book, map buttons 40 px above the bar (Daniel 01.12.2026 22:23: "bitte wirklich 1:1 gleich")
        "#shcnav{display:flex;align-items:flex-end;background:#1b1712;zoom:var(--navzoom,1.4)}"
        "#shcnav .side{flex:1 1 0;min-width:0;height:%dpx;background:url(%s/%s) repeat-x}"
        "#shcnav .side.l{background-position:right bottom}#shcnav .side.r{background-position:left bottom}"
        "#shcnav .panel{position:relative;flex:0 0 %dpx;height:%dpx;background:url(%s/%s) 0 0 no-repeat}"
        "#shcnav .panel img{position:absolute;image-rendering:pixelated}"
        "#shcnav .panel img.go{cursor:pointer}#shcnav .panel img.nopage{cursor:not-allowed}"
        # .lit: viewer choice for buttons without a hover picture; .bg: the menu's invisible type-4 click area (x 17, y 475, 500x102
        # in the 800x600 menu = panel y 25)
        "#shcnav .panel img.lit{filter:brightness(1.25)}#shcnav .panel .bg{position:absolute;left:17px;top:25px;width:500px;height:102px}"
        "#shcnav .title{position:absolute;left:24px;top:3px;font:bold 15px 'Palatino Linotype',Georgia,serif;color:#3b2412;"
        "text-shadow:0 1px 0 #e8d3a0;pointer-events:none}"
        # the hint sits on the title line, right of the name and above the pictures (Daniel 03.12.2026 08:08: "cannot be... was steht da"
        # - the small second line was hidden behind the unit pictures)
        "#shcnav .title{display:flex;gap:10px;align-items:baseline;z-index:5}"
        "#shcnav .hint{position:static;font:italic 13px Georgia,serif;color:#5a3a1c;text-shadow:0 1px 0 #e8d3a0}"
        "@media (max-width:820px){#shcnav{--navzoom:0.6}}"
        % (
            edge["height"],
            UI_DIR,
            edge["file"],
            panel["width"],
            panel["height"],
            UI_DIR,
            panel["file"],
        )
    )
    js = """<script>
(function () {
  var D = %s, UI = '%s';
  var panel = document.querySelector('#shcnav .panel'), name = panel.querySelector('.title .nm'), hint = panel.querySelector('.title .hint');
  var group = null;
  try { group = localStorage.getItem('shcNavGroup'); } catch (e) { group = null; }
  if (!D.groups[group]) group = String(D.tabs[0].open);
  function img(it, cls) {
    var el = document.createElement('img');
    el.src = UI + '/' + it.n; el.style.left = it.x + 'px'; el.style.top = it.y + 'px'; el.className = cls;
    el.onmouseenter = function () {
      if (it.h) el.src = UI + '/' + it.h; else el.classList.add('lit');
      var de = document.body.classList.contains('lang-de');
      name.textContent = it.gn ? (de ? it.gn.de : it.gn.en) : (it.name || '');
      hint.textContent = it.name ? (it.href ? (de ? 'Klick: Seite öffnen' : 'click: open its page') : (de ? '(noch keine Wiki-Seite)' : '(no wiki page yet)')) : '';
    };
    el.onmouseleave = function () { el.src = UI + '/' + it.n; el.classList.remove('lit'); name.textContent = ''; hint.textContent = ''; };
    el.title = (it.name ? it.name + ' - ' : '') + (it.code || '') + (it.src ? ' (' + it.src + ')' : '');
    return el;
  }
  function show(g) {
    group = String(g);
    try { localStorage.setItem('shcNavGroup', group); } catch (e) { /* the menu works without it */ }
    [].slice.call(panel.querySelectorAll('img:not(.fix), .bg')).forEach(function (e) { e.remove(); });
    var root = D.root[group] || group;
    // invisible click area over the scroll: empty parchment goes back to the parent group, like in the game
    if (D.back[group]) {
      var bg = document.createElement('div');
      bg.className = 'bg'; bg.title = 'back'; bg.style.cursor = 'pointer';
      bg.onclick = function () { show(D.back[group]); };
      panel.appendChild(bg);
    }
    D.tabs.forEach(function (t) {
      var on = String(t.open) === root;
      var el = img(t, 'go');
      if (on) el.src = UI + '/' + t.a;
      el.onmouseleave = function () { el.src = UI + '/' + (on ? t.a : t.n); };
      el.onclick = function () { show(t.open); };
      panel.appendChild(el);
    });
    (D.groups[group] || []).forEach(function (it) {
      var el = img(it, it.open || it.href ? 'go' : 'nopage');
      if (it.open) el.onclick = function () { show(it.open); };
      else if (it.href) el.onclick = function () {
        // jump every time, also when the address already has this anchor (Daniel 01.12.2026 20:52: "wenn man es nochmal klickt
        // es nicht nochmal springt"); the address still carries the section for back/forward
        var target = document.getElementById(it.href.slice(1));
        if (location.hash !== it.href) history.pushState(null, '', it.href);
        if (target) target.scrollIntoView({ block: 'start' });
      };
      panel.appendChild(el);
    });
  }
  show(group);
  // key and i: open / close the settings and the help, hover = the game's lit picture
  function popButton(id, pop) {
    var b = document.getElementById(id);
    b.onclick = function () { document.getElementById(pop).classList.toggle('open'); };
  }
  // both windows in one column outside the zoomed bar: same font size, stacked, never overlapping (Daniel 01.12.2026 21:54)
  var pops = document.createElement('div');
  pops.id = 'pops';
  pops.appendChild(document.getElementById('info'));
  pops.appendChild(document.getElementById('settings'));
  document.body.appendChild(pops);
  // our own UI words in both languages (the game texts switch through .lt from the game files)
  var UIT = {
    'Settings': 'Einstellungen', 'How to use this wiki': 'So benutzt du das Wiki',
    'Animation playback:': 'Abspieltempo:', 'Direction:': 'Richtung:', 'Language:': 'Sprache:', 'Balance:': 'Balance:',
    'Expand all animations': 'Alle Animationen aufklappen', 'Collapse all animations': 'Alle Animationen zuklappen',
    'Animations:': 'Animationen:', 'game ticks per second': 'Spieltakte je Sekunde', '(0-7)': '(0-7)',
    'Playback speed is a viewer setting - the game itself runs 40 ticks per second at its default speed (20 to 90 with + / - in the base game, determineGameTicksToPerform; 10 to 1000 in the Team-Liga, UCP option o_gamespeed); frame order and ticks per picture come from the game code.':
      'Das Abspieltempo ist nur eine Anzeige-Einstellung - das Spiel selbst läuft bei Grundgeschwindigkeit mit 40 Takten je Sekunde (20 bis 90 mit + / - im Grundspiel, determineGameTicksToPerform; 10 bis 1000 in der Team-Liga, UCP-Option o_gamespeed); Bildfolge und Takte je Bild stammen aus dem Spielcode.'
  };
  function uiLang() {
    // build both languages once, stacked in the same place (no jumping); the CSS shows the chosen one
    [].forEach.call(document.querySelectorAll('#pops b, #pops button, #pops .sl, #pops .st2, #info li'), function (el) {
      if (el.dataset.done) return;
      var en = el.textContent.trim(), de = el.getAttribute('data-de') || UIT[en] || en;
      el.innerHTML = '';
      var w = document.createElement('span'); w.className = 'lt2';
      var a = document.createElement('span'); a.className = 'en'; a.textContent = en;
      var b = document.createElement('span'); b.className = 'de'; b.textContent = de;
      w.appendChild(a); w.appendChild(b); el.appendChild(w); el.dataset.done = '1';
    });
  }
  [].forEach.call(document.querySelectorAll('.flag'), function (f) { f.addEventListener('click', uiLang); });
  uiLang();
  [].forEach.call(document.querySelectorAll('img.band'), function (b) {
    b.onmouseenter = function () { b.src = UI + '/' + b.getAttribute('data-h'); };
    b.onmouseleave = function () { b.src = UI + '/' + b.getAttribute('data-n'); };
  });
  popButton('navkey', 'settings');
  popButton('navinfo', 'info');
  [].forEach.call(document.querySelectorAll('.popx'), function (x) {
    x.onclick = function () { document.getElementById(x.getAttribute('data-close')).classList.remove('open'); };
  });
  // the fixed bottom bar must not cover the end of the page
  function pad() { document.body.style.paddingBottom = document.getElementById('top').offsetHeight + 'px'; }
  pad();
  window.addEventListener('resize', pad);
})();
</script>""" % (json.dumps(data), UI_DIR)
    body = (
        "<div id='shcnav'><div class='side l'></div><div class='panel'><div class='title'><span class='nm'></span><span class='hint'></span></div>"
        # the fixed pictures of the bar at the game's own place and size (nav_assets.json fixed, from the exe records): key = settings,
        # i = how to use the wiki, x and undo only light up (Daniel 01.12.2026 21:50, 22:12), slate / shield / map buttons only shown
        + "".join(
            "<img class='fix%s' id='%s' src='%s/%s' data-n='%s' data-h='%s' title='%s' style='left:%dpx;top:%dpx;width:%dpx;%s'>"
            % (
                " band" if b["hover"] else "",
                b["id"],
                UI_DIR,
                b["normal"],
                b["normal"],
                b["hover"] or "",
                {"settings": "Settings", "info": "How to use this wiki"}.get(b["wiki"], ""),
                b["x"],
                b["y"],
                b["w"],
                "cursor:pointer" if b["wiki"] else "cursor:default",
            )
            for b in assets["fixed"]
        )
        + "</div>"
        + "<div id='info' class='pop'><div class='popx' data-close='info'>&#10005;</div><b>How to use this wiki</b><ul>"
        "<li data-de='Die Leiste unten ist das Baumenü des Spiels: die Schilde schalten die Gruppe um, beim Drüberfahren steht der Spielname, ein Klick auf ein Gebäude öffnet seine Seite.'>The bar at the bottom is the game's build menu: the shields switch the group, hovering shows the game name, "
        "clicking a building opens its page.</li><li data-de='Jede Gebäudeseite: oben das Gebäude, dann sein Arbeiter mit allen Zuständen (Animationen aus den Spieldateien) und allem rundherum; das Verzeichnis rechts springt dorthin.'>Each building page: Building on top, then its worker with all states "
        "(animations from the game files) and everything around it; the contents list on the right jumps there.</li>"
        "<li data-de='Schlüssel (Einstellungen): Sprache der Spieltexte und Aufnahmen, Balance (Grundspiel oder ein Mod), Abspieltempo, Richtung, alle Animationen auf- oder zuklappen.'>Key (settings): language of the game texts and recordings, balance (base game or a mod), animation speed, "
        "direction, open or close all animations.</li><li data-de='Jeder Wert nennt seine Quelle (Code-Adresse, Spieldatei, Mod-Datei); &#39;open&#39; markiert, was noch nicht bekannt ist.'>Every value names its source (code address, game file, mod file); "
        "'open' marks what is not known yet.</li></ul></div>"
        "<div class='side r'></div></div>"
    )
    return css, body, js
