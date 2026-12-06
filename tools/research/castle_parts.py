"""Castle build-menu buttons that are not buildings: walls, stairs, moat, brazier, heads, flags (Daniel 06.12.2026 16:15: "deine
reihenfolge passt sonst loslegen" - step 1 of the plan sheet SAI_2026-12-06_wiki-plan-gebaeude.html).

Every number is read out of the decompiled code files (data/research/worker_states/decompiled_walls.c, decompiled_walls2.c and the
Ghidra export of the named functions), together with the line of the value itself, so a changed dump shows up as a failed pattern
instead of a stale number. Game names come from cr.tex through the button's text id (wiki_nav.game_name), never from the code label.
Rewritten 06.12.2026 after the checker (pruefer_2026-12-06_wiki_burgteile.md): moat site rule, damage rounding, neighbour mask,
merlon pattern, stairs start, 'No moat', game mode name 'Sturmfrei', Team-Liga wall patch, exact lines.

Call: python tools/research/castle_parts.py <export functions dir> <code_abgleich.json>
Writes data/research/shc_wiki/castle_parts.json.
"""

import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import wiki_nav  # noqa: E402

R = os.path.join("data", "research")
W = os.path.join(R, "worker_states", "decompiled_walls.c")
W2 = os.path.join(R, "worker_states", "decompiled_walls2.c")


def _match(text, pattern, where_):
    m = re.search(pattern, text, re.S)
    if not m:
        raise SystemExit("pattern not found in %s: %s" % (where_, pattern))
    return m


def _line(text, m):
    # the line of the first group (the value itself), not of the start of the pattern (checker 06.12.2026, point 13)
    pos = m.start(1) if m.re.groups else m.start()
    return text.count("\n", 0, pos) + 1


def num(v):
    return int(v, 16) if v.startswith("0x") else int(v)


def find(path, pattern):
    """(value of group 1, 'file:line' of that value)."""
    text = io.open(path, encoding="utf-8").read()
    m = _match(text, pattern, path)
    return num(m.group(1)), "%s:%d" % (os.path.basename(path), _line(text, m))


def where(path, pattern):
    """'file:line' of group 1 (or the match) - for facts that are words, not numbers."""
    text = io.open(path, encoding="utf-8").read()
    return "%s:%d" % (os.path.basename(path), _line(text, _match(text, pattern, path)))


def export_find(funcs, addr, pattern):
    text = json.load(io.open(os.path.join(funcs, "%s.json" % addr), encoding="utf-8"))["pseudocode"]
    m = _match(text, pattern, addr)
    return m, "export %s line %d" % (addr, _line(text, m))


def main(funcs, abgleich):
    tx = json.load(io.open(os.path.join(R, "shc_wiki", "texts.json"), encoding="utf-8"))
    texts = {k: wiki_nav.cr_tex(tx[k], tx["text_start_byte"]) for k in ("en", "de")}
    texts["lookup"] = json.load(io.open(os.path.join(R, "shc_wiki", "text_message_lookup.json"), encoding="utf-8"))["rows"]
    bm = json.load(io.open(os.path.join(R, "shc_wiki", "build_menu.json"), encoding="utf-8"))
    nav = json.load(io.open(os.path.join("docs", "research", "shc_wiki", "ui", "nav_assets.json"), encoding="utf-8"))
    button = {it["mapper_name"]: it for items in nav["groups"].values() for it in items if it.get("mapper_name") and it.get("png")}
    items = {it["mapper_name"]: it for g in bm["groups"].values() for it in g if it.get("mapper_name")}
    # the game's own German name of the 'Siege That' mode (cr.tex group 11 entry 34), never our translation (checker point 10)
    sturm_de, sturm_en = texts["de"](11)[34], texts["en"](11)[34]

    # heights added by placeWalls
    wall_h, wall_src = find(W, r"wallType == M_MAPPER_WALL\) \{\s*DAT_TileMapState\.HeightLayer\[iVar6\] = DAT_TileMapState\.HeightLayer\[iVar6\] \+ (0x[0-9a-f]+);")
    low_h, low_src = find(W, r"wallType == M_MAPPER_WOODWALL\) \{\s*DAT_TileMapState\.HeightLayer\[iVar6\] = DAT_TileMapState\.HeightLayer\[iVar6\] \+ (0x[0-9a-f]+);")
    cren_h, cren_src = find(W, r"if \(BVar4 == FALSE\) \{\s*DAT_TileMapState\.HeightLayer\[iVar6\] = DAT_TileMapState\.HeightLayer\[iVar6\] \+ (0x[0-9a-f]+);")
    cren_low, cren_low_src = find(W, r"\}\s*else \{\s*DAT_TileMapState\.HeightLayer\[iVar6\] = DAT_TileMapState\.HeightLayer\[iVar6\] \+ (0x[0-9a-f]+);\s*\}\s*bVar3 = BVar4")
    lowflag_src = where(W, r"\(\(undefined2\)wallType == M_MAPPER_WOODWALL\) \|\| \(bVar3\)\) \{\s*DAT_TileMapState\.LogicLayer\[iVar6\] = DAT_TileMapState\.LogicLayer\[iVar6\] (\| 0x10000);")
    bit8_add, bit8_src = find(W, r"LogicLayer\[iVar6\] & 0xfffffff7;\s*DAT_TileMapState\.HeightLayer\[iVar6\] = DAT_TileMapState\.HeightLayer\[iVar6\] \+ (\d+);")
    merlon_src = where(W, r"DAT_TileMapState\.LogicLayer\[iVar6\] (\| 0x400000);")
    stair_min, stair_min_src = find(W, r"wallType == M_MAPPER_STAIR\) && \(local_14 < (0x[0-9a-f]+)\)")
    stair_step, stair_step_src = find(W, r"iVar7 = \(local_14 - \(uint\)DAT_TileMapState\.HeightLayer\[iVar6\]\) \+ -(0x[0-9a-f]+);")
    _, stair_start_src = export_find(funcs, "00502950", r"(\(uVar1 & 0x200\) == 0)")
    # cost and how many tiles one drag may place
    high_w, cost_src = find(W2, r"uVar2 = lowCount \+ highCount \* (\d+) \+")
    div, _ = find(W2, r"amount = \(int\)\(uVar2 \+ \(\(int\)uVar2 >> 0x1f & 3U\)\) >> (\d+);")
    divisor = 2 ** div
    cap, cap_src = find(W2, r"if \((0x[0-9a-f]+) < iVar2\) \{\s*return 0x[0-9a-f]+;")
    free_cap, free_cap_src = find(W2, r"else \{\s*iVar2 = (\d+);\s*\}\s*return iVar2;")
    sturm_cost_src = where(W2, r"(GM_SIEGE_THAT)\) \{\s*DAT_TileMapState\.wallPlacementCost")
    _, sound_src = export_find(funcs, "00444410", r"playResourceLackSFX\(&DAT_MissingResourceState,1,(RLSFX_STONE)\)")
    # building over a standing wall tile and the Team-Liga patch of that check
    m_reb, rebuild_src = export_find(funcs, "004f94a0", r"\('(\\v)' < \(char\)DAT_TileMapState\.DamageLayer\[iVar4\]\)")
    rebuild_min = 12  # source: '\v' (11) < damage in export 004f94a0 = CMP ...,0xc at 0x004f94da (code_abgleich.json 'export' bytes ...000c)
    liga_patch = None
    for f in json.load(io.open(abgleich, encoding="utf-8")):  # a list of functions that differ in the running Liga game
        if f.get("funktion") == "validateWallPlacementAtTile":
            for z in f["zeilen"]:
                if z["adresse"] == "004f94da":
                    liga_patch = int(z["speicher"][-2:], 16)
    if liga_patch is None:
        raise SystemExit("code_abgleich.json: validateWallPlacementAtTile 004f94da not found")
    _, enemy_wall_src = export_find(funcs, "004f94a0", r"isEnemyTooCloseUnk\(&DAT_PathFindingState,playerID,x,y,(\d+)\)")
    enemy_wall = int(_.group(1))
    _, unit_remove_src = export_find(funcs, "004f94a0", r"(logicalState = ULS_REMOVE)")
    # damage to a wall tile (processDamageToBuilding @ 00516b80)
    _, near_src = export_find(funcs, "00516b80", r"countLogicPropertyInSurroundingTiles\(&DAT_TileMapState,tile,yPosition,(0x10000100)\)")
    m2, mult_src = export_find(funcs, "00516b80", r"DAT_CardinalTilesAroundTile < (\d+)\) \{\s*damageUnk = damageUnk \+ damageUnk / 2;")
    m3, top_src = export_find(funcs, "00516b80", r"DamageLayer\[tile\] == 0\)\) &&\s*\(DAT_TileMapState\.DefaultHeightLayer\[tile\] \+ (0x[0-9a-f]+) <\s*\(uint\)DAT_TileMapState\.HeightLayer\[tile\]\)\) \{\s*DAT_TileMapState\.HeightLayer\[tile\] = DAT_TileMapState\.HeightLayer\[tile\] - (0x[0-9a-f]+);")
    top_over, top_drop = num(m3.group(1)), num(m3.group(2))
    _, dmg_src = export_find(funcs, "00516b80", r"(DAT_TileMapState\.HeightLayer\[tile\] = DAT_TileMapState\.HeightLayer\[tile\] - 1;)")
    # moat
    mb, moat_src = export_find(funcs, "00512940", r"if \(flags1 == L_MOAT\) \{\s*_size = (\d+);")
    me, moat_enemy_src = export_find(funcs, "005024f0", r"GM_SOLITARY\) \{\s*local_14 = (0x[0-9a-f]+);\s*_searchRange = 0x[0-9a-f]+;\s*\}\s*else \{\s*local_14 = (0x[0-9a-f]+);")
    _, moat_free_src = export_find(funcs, "005024f0", r"return \(uint\)\((x != 0)\);")
    _, moat_opp_src = export_find(funcs, "005024f0", r"(isOpponentBuildingInRange)")
    moat_min, moat_min_src = find(W, r"getUnownedMoatCount\(&DAT_TileMapState\),.*?iVar9 < (0x[0-9a-f]+)\)")
    _, signpost_src = find(W, r"isSignPostWithinDistance\s*\(&DAT_PathFindingState,uVar4,uVar8,\s*DAT_GameState\.mapAndTime\.unk_signpostDistance \+ (\d+)\)")
    nm, nomoat_src = export_find(funcs, "00512940", r"else if \(flags2 == (L2_SCRUB)\) \{\s*if \(\(DAT_TileMapState\.LogicLayer\[tile\] & 0x4000U\) != 0\)")
    dug_h, dug_src = export_find(funcs, "00512940", r"\(DAT_TileMapState\.HeightLayer\[tile\] < (0xd)\)\) \{\s*if \(flags2 == L2_NONE\)")
    _, crenel_path_src = export_find(funcs, "004999c0", r"if \(\(uVar8 & (0x400000)\) != 0\) \{\s*return _result;")
    crenel_path_src = "updatePathLinkageLayerBasedOnBuildingsUnk, " + crenel_path_src
    _, crenel_ladder_src = export_find(funcs, "004a83b0", r"\(\(DAT_TileMapState\.LogicLayer\[iVar5\] & (0x400000U)\) == 0\)\) &&")
    crenel_ladder_src = "populateDestinationsArrayWithWallTileAndFreeTilePairInSameArea, " + crenel_ladder_src
    heads_n, heads_src = find(W,r"field193_0x554a1c = \(int\)SEC_RNG\.currentNumber1 % (\d+);")

    def name(mapper):
        n = wiki_nav.game_name(items[mapper], texts)
        return n["en"], n["de"]

    near_n = m2.group(1)
    wall_rule = [
        "A wall is not a building: placeWalls raises each dragged tile (%s). Its height is its health: every point of damage lowers "
        "the tile by 1 until it is ground again, then the tile is gone (processDamageToBuilding, %s)." % (wall_src, dmg_src),
        "Eine Mauer ist kein Gebäude: placeWalls hebt jedes gezogene Feld an (%s). Ihre Höhe ist ihre Gesundheit: jeder "
        "Schadenspunkt senkt das Feld um 1, bis es wieder Boden ist, dann ist das Feld weg (processDamageToBuilding, %s)." % (wall_src, dmg_src),
        "Neighbours count: every tile with the wall bit 0x100 (all wall kinds) or the building bit 0x10000000 in the four straight "
        "directions (%s). Fewer than %s such neighbours: damage + damage/2 (whole numbers, 1 stays 1); more than 2: damage/2 (1 "
        "becomes 0) (%s) - thick walls hold longer." % (near_src, near_n, mult_src),
        "Als Nachbar zählt jedes Feld mit dem Mauer-Bit 0x100 (alle Mauerarten) oder dem Gebäude-Bit 0x10000000 in den vier geraden "
        "Richtungen (%s). Weniger als %s solche Nachbarn: Schaden + Schaden/2 (ganze Zahlen, 1 bleibt 1); mehr als 2: Schaden/2 (aus 1 "
        "wird 0) (%s) - dicke Mauern halten länger." % (near_src, near_n, mult_src),
        "After that factor: as long as a tile has taken no damage yet and stands more than %d above the ground, every hit takes %d off "
        "its top - also a hit whose damage the factor made 0; not on low wall tiles (bit 0x10000) (%s)." % (top_over, top_drop, top_src),
        "Nach diesem Faktor: solange ein Feld noch keinen Schaden genommen hat und mehr als %d über dem Boden steht, nimmt jeder Treffer "
        "%d von seiner Krone - auch ein Treffer, dessen Schaden der Faktor zu 0 gemacht hat; nicht auf Feldern des niedrigen Walls "
        "(Bit 0x10000) (%s)." % (top_over, top_drop, top_src),
    ]
    cost_rule = [
        "Stone = (%d x tiles of stone wall, crenels and stairs + 1 x tiles of low wall + rest of the last drag) / %d; the rest is kept "
        "for the next drag (processWallBuildingLoss, %s). One drag places at most 2 x stone tiles (one less while a rest is open), "
        "never more than %d (%s); with 0 stone the button only plays the 'missing stone' sound (%s). In the editor and with "
        "'all buildings free' nothing is paid and a drag places up to %d tiles (%s). In the %s mode every stone-wall tile costs 1 stone of the "
        "start stone and low wall is free (%s)." % (high_w, divisor, cost_src, cap, cap_src, sound_src, free_cap, free_cap_src,
                                                    sturm_en, sturm_cost_src),
        "Stein = (%d x Felder Steinwall, Zinnen und Stufen + 1 x Felder niedriger Wall + Rest des letzten Ziehens) / %d; der Rest bleibt "
        "für das nächste Ziehen (processWallBuildingLoss, %s). Ein Ziehen setzt höchstens 2 x Stein Felder (eines weniger, solange ein "
        "Rest offen ist), nie mehr als %d (%s); bei 0 Stein spielt der Knopf nur den Ton 'Stein fehlt' (%s). Im Editor und bei 'alle "
        "Gebäude frei' kostet es nichts und ein Ziehen setzt bis zu %d Felder (%s). Im %s kostet jedes Steinwall-Feld 1 Stein vom "
        "Startstein, niedriger Wall ist frei (%s)." % (high_w, divisor, cost_src, cap, cap_src, sound_src, free_cap, free_cap_src,
                                                       sturm_de, sturm_cost_src),
    ]
    placing_rule = [
        "Placing: the whole dragged line is refused as soon as one tile fails (see 'Building entrances', validateWallBuildPath). A tile "
        "fails among others when an enemy is within %d tiles (%s) or when a wall already stands there with less than %d damage (%s) - "
        "Team-Liga: from %d damage on, patch at 0x004f94da in the running game (code_abgleich.json, lauf_s_20261103)." % (
            enemy_wall, enemy_wall_src, rebuild_min, rebuild_src, liga_patch),
        "Setzen: die ganze gezogene Linie wird abgelehnt, sobald ein Feld nicht passt (siehe 'Gebäude-Eingänge', validateWallBuildPath). "
        "Ein Feld passt unter anderem nicht, wenn ein Gegner näher als %d Felder ist (%s) oder dort schon eine Mauer mit weniger als %d "
        "Schaden steht (%s) - Team-Liga: schon ab %d Schaden, Änderung an 0x004f94da im laufenden Spiel (code_abgleich.json, "
        "lauf_s_20261103)." % (enemy_wall, enemy_wall_src, rebuild_min, rebuild_src, liga_patch),
    ]

    def part(mapper, kind_en, kind_de, rows, rule=None):
        en, de = name(mapper)
        b = button.get(mapper, {}).get("png", {})
        return {"mapper": mapper, "name_en": en, "name_de": de, "kind_en": kind_en, "kind_de": kind_de,
                "button": [b.get("normal"), b.get("hover")] if b else [], "rule": rule, "rows": rows}

    def row(what_en, what_de, en, de, src):
        return {"what_en": what_en, "what_de": what_de, "en": en, "de": de, "src": src}

    per = divisor // high_w
    bit8 = row("tile with bit 0x8", "Feld mit Bit 0x8", "the bit is cleared and the tile gets +%d more; what bit 0x8 means here: open" % bit8_add,
               "das Bit wird gelöscht und das Feld bekommt +%d dazu; was Bit 0x8 hier bedeutet: offen" % bit8_add, bit8_src)
    wall = ("wall tile", "Mauerfeld")
    rules = wall_rule + cost_rule + placing_rule
    parts = [
        part("M_MAPPER_WALL", *wall, [
            row("height added", "Höhe dazu", "+%d (= health)" % wall_h, "+%d (= Gesundheit)" % wall_h, wall_src),
            row("cost", "Kosten", "1 stone per %d tiles" % per, "1 Stein je %d Felder" % per, cost_src),
            bit8,
        ], rules),
        part("M_MAPPER_CRENAL", *wall, [
            row("height added", "Höhe dazu", "+%d; +%d when its wall neighbours are only low wall - then it also gets the low-wall bit 0x10000"
                % (cren_h, cren_low), "+%d; +%d, wenn seine Mauer-Nachbarn nur niedriger Wall sind - dann bekommt sie auch das Bit 0x10000 "
                "des niedrigen Walls" % (cren_h, cren_low), "%s, %s, %s (hasOnlyTowerNeighborsNoWalls)" % (cren_src, cren_low_src, lowflag_src)),
            row("cost", "Kosten", "like stone wall: 1 stone per %d tiles" % per, "wie Steinwall: 1 Stein je %d Felder" % per, cost_src),
            row("merlons", "Zinnenklötze", "a checkerboard: the merlon bit 0x400000 goes on every tile where x + y is odd - on a diagonal line "
                "therefore on all tiles or on none", "ein Schachbrett: das Klotz-Bit 0x400000 kommt auf jedes Feld, auf dem x + y ungerade "
                "ist - auf einer schrägen Linie darum auf alle Felder oder auf keines", merlon_src),
            row("unit on the tile", "Einheit auf dem Feld", "a unit standing on a tile that is not wall yet is removed when the crenel is set",
                "eine Einheit auf einem Feld, das noch keine Mauer ist, wird beim Setzen der Zinne entfernt", unit_remove_src),
            # Daniel 03.12.2026 17:48: "können einheiten auf zinnen stehen?"
            row("can units stand on it?", "können Einheiten darauf stehen?", "yes on the crenel tiles without merlon; a merlon tile "
                "(bit 0x400000, the checkerboard above) gets no path links at all, so no unit walks onto it; ladders are not set against it; "
                "a unit that already stands on a damaged wall tile when the crenel is set stays there",
                "ja auf den Zinnenfeldern ohne Klotz; ein Klotzfeld (Bit 0x400000, das Schachbrett oben) bekommt gar keine Wegverbindung, also "
                "läuft keine Einheit darauf; Leitern werden nicht daran gestellt; eine Einheit, die beim Setzen der Zinne schon auf einem "
                "beschädigten Mauerfeld steht, bleibt dort",
                "%s; %s" % (crenel_path_src, crenel_ladder_src)),
        ], rules),
        part("M_MAPPER_STAIR", *wall, [
            row("start", "Anfang", "the highest neighbouring wall tile - never a crenel (bit 0x200); absolute height, ground included",
                "das höchste angrenzende Mauerfeld - nie eine Zinne (Bit 0x200); absolute Höhe samt Boden", "getMaxWallHeightInBrushArea, " + stair_start_src),
            row("steps", "Stufen", "each step %d lower than the one before; the stairs stop once the running height is below %d"
                % (stair_step, stair_min), "jede Stufe %d tiefer als die davor; die Treppe endet, sobald die laufende Höhe unter %d fällt"
                % (stair_step, stair_min), "%s, %s" % (stair_step_src, stair_min_src)),
            row("cost", "Kosten", "like stone wall: 1 stone per %d tiles" % per, "wie Steinwall: 1 Stein je %d Felder" % per, cost_src),
        ], rules),
        part("M_MAPPER_WOODWALL", *wall, [
            row("height added", "Höhe dazu", "+%d (= health)" % low_h, "+%d (= Gesundheit)" % low_h, low_src),
            row("cost", "Kosten", "1 stone per %d tiles" % divisor, "1 Stein je %d Felder" % divisor, cost_src),
            row("code label", "Code-Name", "M_MAPPER_WOODWALL - the label comes from the decompiler; the game calls the button 'Low Wall', AI castle plans map AIVBT_LOW_WALL to it",
                "M_MAPPER_WOODWALL - der Name stammt aus dem Decompiler; das Spiel nennt den Knopf 'Niedriger Wall', KI-Burgpläne setzen AIVBT_LOW_WALL darauf",
                "convertAIVBuildingTypeToCommandBuildingType @ 004ecfe0"),
            bit8,
        ], rules),
        part("M_MAPPER_MOAT", "ground marking", "Bodenmarkierung", [
            row("brush", "Pinsel", "%d tiles per click" % num(mb.group(1)), "%d Felder je Klick" % num(mb.group(1)), "setTerrain, " + moat_src),
            row("where", "wo", "at least one of the %d tiles must be free (no tree, building, wall, river, ford, marsh, sea, rock) and not "
                "marked or dug yet; no enemy within %d tiles (%d in single player); in multiplayer no opponent building within castle range + 5; "
                "not near the signpost" % (num(mb.group(1)), num(me.group(2)), num(me.group(1))),
                "mindestens eines der %d Felder muss frei sein (kein Baum, Gebäude, Mauer, Fluss, Furt, Sumpf, Meer, Fels) und noch nicht "
                "markiert oder gegraben; kein Gegner näher als %d Felder (%d im Einzelspiel); im Mehrspieler kein gegnerisches Gebäude in "
                "Burgreichweite + 5; nicht nah am Wegweiser" % (num(mb.group(1)), num(me.group(2)), num(me.group(1))),
                "isValidCastleSiteLocation, %s, %s, %s; %s" % (moat_enemy_src, moat_opp_src, moat_free_src, signpost_src)),
            row("limit", "Grenze", "refused when the game's shared moat table has fewer than %d free entries (getUnownedMoatCount)" % moat_min,
                "abgelehnt, wenn die gemeinsame Graben-Tabelle des Spiels weniger als %d freie Einträge hat (getUnownedMoatCount)" % moat_min, moat_min_src),
            row("cost", "Kosten", "free; only in the %s mode gold per tile from the scenario budget" % sturm_en,
                "kostenlos; nur im %s Gold je Feld aus dem Szenario-Budget" % sturm_de, "hasEnoughGoldForMoat @ 0040cac0"),
            row("digging", "Ausheben", "marks the tiles; who digs and how fast: not read yet", "markiert die Felder; wer gräbt und wie schnell: noch nicht gelesen", "-"),
        ]),
        part("M_MAPPER_ANTIMOAT", "ground marking", "Bodenmarkierung", [
            row("what", "was", "removes the moat marking (bit 0x4000) from tiles that are not dug yet (lower than %d); a dug moat stays as it is"
                % num(dug_h.group(1)), "nimmt die Graben-Markierung (Bit 0x4000) von Feldern, die noch nicht gegraben sind (niedriger als %d); "
                "ein gegrabener Graben bleibt, wie er ist" % num(dug_h.group(1)), "setTerrain, %s, %s" % (dug_src, nomoat_src)),
        ]),
        part("M_MAPPER_BRAZIER", "object (not a building)", "Objekt (kein Gebäude)", [
            row("where", "wo", "only on an own raised tile: getHeightAtTileIncludingOwnersBuildings must not be 0 (keep and towers: inner "
                "tiles only, Wissensregister S54); crenels: the code allows tiles without merlon bit 0x400000, Daniel says no crenels "
                "(S54) - open contradiction", "nur auf einem eigenen erhöhten Feld: getHeightAtTileIncludingOwnersBuildings darf nicht 0 sein "
                "(Bergfried und Türme nur innere Felder, Wissensregister S54); Zinnen: der Code erlaubt Felder ohne Klotz-Bit 0x400000, "
                "Daniel sagt keine Zinnen (S54) - offener Widerspruch", where(W, r"(uVar4 == 0)\) \|\| \(!bVar11\)")),
            row("cost", "Kosten", "free; only in the %s mode gold (getBuildingCost)" % sturm_en, "kostenlos; nur im %s Gold (getBuildingCost)" % sturm_de,
                where(W, r"DAT_GameCommandParam4 == (ET_BRAZIER)")),
            row("effect", "Wirkung", "not read on this page yet", "auf dieser Seite noch nicht gelesen", "-"),
        ]),
        part("M_MAPPER_HEADS", "object (not a building)", "Objekt (kein Gebäude)", [
            row("look", "Aussehen", "one of %d pictures, chosen at random for the next one" % heads_n, "eines von %d Bildern, zufällig für das nächste gewählt" % heads_n, heads_src),
            row("where", "wo", "any tile with a height >= 0 that has no 0x1000 display flag", "jedes Feld mit Höhe >= 0 ohne Anzeige-Kennzeichen 0x1000",
                where(W, r"(GID_ANIM_HEADS)")),
            row("cost", "Kosten", "free", "kostenlos", "CommandSpawnEntity @ 004845b0"),
            row("effect", "Wirkung", "not read yet (fear factor?)", "noch nicht gelesen (Angstfaktor?)", "-"),
        ]),
    ]
    for mapper, n, en, de in (("M_MAPPER_FLAG_TYPE0", "9", "flag animation, small flag sound", "Flaggen-Animation, Ton kleine Flagge"),
                              ("M_MAPPER_FLAG_TYPE2", "0x49", "flag animation, small flag sound", "Flaggen-Animation, Ton kleine Flagge"),
                              ("M_MAPPER_FLAG_TYPE3", "1", "crusader flag animation, small flag sound", "Kreuzfahrer-Flagge, Ton kleine Flagge"),
                              ("M_MAPPER_FLAG_TYPE1", "0x29", "flag animation, large flag sound", "Flaggen-Animation, Ton große Flagge")):
        src_ = where(W, r"case %s:\s*local_8 = (%s);" % (mapper, n))
        pv = num(n)
        parts.append(part(mapper, "object (not a building)", "Objekt (kein Gebäude)", [
            row("look", "Aussehen", "%s; the preview while placing starts at picture %d" % (en, pv),
                "%s; die Vorschau beim Setzen beginnt mit Bild %d" % (de, pv), src_),
            row("cost", "Kosten", "free, decoration", "kostenlos, Schmuck", "CommandSpawnEntity @ 004845b0"),
        ]))
    out = {"_about": __doc__.split("\n\n")[0], "parts": parts}
    p = os.path.join(R, "shc_wiki", "castle_parts.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print(len(parts), "parts; wall", wall_h, "low", low_h, "crenel", cren_h, cren_low, "stairs", stair_min, stair_step, "cost", high_w,
          divisor, "cap", cap, free_cap, "rebuild", rebuild_min, "liga", liga_patch, "moat", mb.group(1), me.groups(), moat_min, "heads",
          heads_n, "top", top_over, top_drop, "mode", sturm_de)


if __name__ == "__main__":
    main(*sys.argv[1:])
