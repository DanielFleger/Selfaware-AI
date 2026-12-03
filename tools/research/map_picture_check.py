"""Why the confirmed map picture differs from the code's start picture (Daniel 03.12.2026 18:07: "bitte fixe auch alle nebenfunde").

The code's start picture is DAT_Building_Sprite_ID_Array_1[type] - 1 on sheet DAT_Building_SpriteSheet_ID_Array_1[type]
(setupBuildingData export 00420d20 lines 111-117). What the map really draws is decided in updateBuildingGraphicsLayer @ 00506370:
a building "in use" draws visuallyActiveSpriteIDOffsets[type] instead (lines 216-231 and 261-266), variation 8 adds size x 8 x size
(lines 253-270), gatehouses draw gfxOffset2 / gfxOffset3 / gfxOffset (lines 134-162), and garden, cesspit, statue and shrine add their
variant table (setupBuildingData lines 67-101). This tool compares, per building with a confirmed VillageStudio picture, and writes
'map_check' into data/research/shc_wiki/buildings_spec.json: the code picture and, where there is one, the working picture, each with
the reason - building_pictures.js draws them next to the map picture.

Call: python tools/research/map_picture_check.py <game dir>
"""

import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_spec_auto as b  # noqa: E402

VS = os.path.join("..", "VillageStudio", "lib")
SPEC = os.path.join("data", "research", "shc_wiki", "buildings_spec.json")
# building type names from the spec's own records (bt -> bt_name), plus the parts written by built_along.py
BT_NAMES = {}
# the code decides the map picture, not an earlier confirmation (Daniel 03.12.2026 18:45 "Ja, #1080 zeigen", 18:46 "es geht nicht
# darum was ich bestätigt habe sonder was richtig ist aus dem code"): these pages show the code's start picture as map picture
CODE_FIRST = {"Dancing bear"}
WORKSHOP_SHIFT = 4 * 8 * 4  # source: updateBuildingGraphicsLayer lines 253-255 (variation 8: size * 8 per step, size steps), size 4


def main(game):
    pics = json.load(io.open(os.path.join(VS, "gebaeude_bilder.json"), encoding="utf-8"))
    spec = json.load(io.open(SPEC, encoding="utf-8"))
    sprite = b.dump_table("DAT_Building_Sprite_ID_Array_1")
    sheet = b.dump_table("DAT_Building_SpriteSheet_ID_Array_1")
    active = b.dump_table("visuallyActiveSpriteIDOffsets")
    variants = {k: b.dump_table(k) for k in ("gardenVariations", "cesspitVariations")}
    for s in spec["buildings"].values():
        if s.get("bt") is not None:
            BT_NAMES.setdefault(s["bt"], s.get("bt_name"))
        for p in s.get("parts", []):
            BT_NAMES.setdefault(p["bt"], p["type"])
    n_same, out = 0, {}
    for name, s in spec["buildings"].items():
        s.pop("map_check", None)
        if s.get("aiv") is None or s.get("bt") is None:
            continue
        conf = b.map_picture(s["aiv"], pics)
        if not conf:
            continue
        bt = s["bt"]
        code = b.code_picture(bt, sprite, sheet, game)
        if conf["gm1"] == code["gm1"] and conf["start"] == code["start"]:
            n_same += 1
            continue
        d = conf["start"] - code["start"] if conf["gm1"] == code["gm1"] else None
        act = active[bt] - 1 if active[bt] > 1 else None
        if act is not None and act == conf["start"]:
            en = "the confirmed map picture is the building in use: visuallyActiveSpriteIDOffsets[%d] = %d (updateBuildingGraphicsLayer lines 216-231, 261-266); the code's start picture shows it idle" % (bt, act + 1)
            de = "das bestätigte Kartenbild zeigt das Gebäude in Betrieb: visuallyActiveSpriteIDOffsets[%d] = %d (updateBuildingGraphicsLayer Zeilen 216-231, 261-266); das Startbild des Codes zeigt es untätig" % (bt, act + 1)
        elif d == WORKSHOP_SHIFT:
            en = ("the confirmed map picture (+%d) shows the same workshop in another picture set (by eye: from the other side; the code does not say so) - %d = 4 x 8 x 4 fits the variation-8 branch of "
                  "updateBuildingGraphicsLayer (lines 253-270); which variation a placed workshop gets was not read. In use it draws "
                  "visuallyActiveSpriteIDOffsets[%d] = %d (roof off, worker visible)" % (d, d, bt, active[bt]))
            de = ("das bestätigte Kartenbild (+%d) zeigt dieselbe Werkstatt in einem anderen Bildsatz (nach Augenschein von der anderen Seite; der Code sagt das nicht) - %d = 4 x 8 x 4 passt zum Zweig "
                  "Variante 8 von updateBuildingGraphicsLayer (Zeilen 253-270); welche Variante eine gesetzte Werkstatt bekommt, ist "
                  "nicht gelesen. In Betrieb zeichnet sie visuallyActiveSpriteIDOffsets[%d] = %d (Dach ab, Arbeiter sichtbar)" % (d, d, bt, active[bt]))
        elif name == "Garden" and d in variants["gardenVariations"]:
            k = variants["gardenVariations"].index(d)
            en = "the confirmed map picture is garden variant %d (gardenVariations[%d] = %d, setupBuildingData lines 67-70)" % (k + 1, k, d)
            de = "das bestätigte Kartenbild ist Garten-Fassung %d (gardenVariations[%d] = %d, setupBuildingData Zeilen 67-70)" % (k + 1, k, d)
        elif name == "Cesspit" and d in variants["cesspitVariations"]:
            k = variants["cesspitVariations"].index(d)
            en = "the confirmed map picture is cesspit variant %d (cesspitVariations[%d] = %d, setupBuildingData lines 78-82)" % (k + 1, k, d)
            de = "das bestätigte Kartenbild ist Senkgruben-Fassung %d (cesspitVariations[%d] = %d, setupBuildingData Zeilen 78-82)" % (k + 1, k, d)
        elif name == "Pitch ditch":
            en = "the ditch has 8 pictures (pitch_ditches #0-#7); the code starts at #0, Daniel chose #3 on 05.09.2026 (VillageStudio)"
            de = "der Graben hat 8 Bilder (pitch_ditches #0-#7); der Code beginnt bei #0, Daniel hat am 05.09.2026 #3 gewählt (VillageStudio)"
        elif s.get("bt_name") in ("BT_GATEHOUSESMALL", "BT_GATEHOUSELARGE"):
            en = ("a gatehouse draws one of its own picture sets per passage direction and gate state (gfxOffset2 / gfxOffset3 / "
                  "gfxOffset, updateBuildingGraphicsLayer lines 134-162); the table's start picture is #%d, the confirmed one (#%d) is "
                  "the north-south passage Daniel corrected on 05.09.2026; which state each set shows was not read" % (code["start"], conf["start"]))
            de = ("ein Torhaus zeichnet je Durchfahrtsrichtung und Torzustand eigene Bildsätze (gfxOffset2 / gfxOffset3 / gfxOffset, "
                  "updateBuildingGraphicsLayer Zeilen 134-162); das Startbild der Tabelle ist #%d, das bestätigte (#%d) ist die "
                  "Nord-Süd-Durchfahrt, die Daniel am 05.09.2026 berichtigt hat; welchen Zustand jeder Satz zeigt, ist nicht gelesen" % (code["start"], conf["start"]))
        elif name == "Shrine":
            en = "the confirmed picture #1056 is statue variant 2 by the code (statueVariations, getSpriteID @ 00409f50); the page uses the code's shrine #%d" % code["start"]
            de = "das bestätigte Bild #1056 ist laut Code Statuen-Fassung 2 (statueVariations, getSpriteID @ 00409f50); die Seite nimmt den Schrein des Codes #%d" % code["start"]
        else:
            owners = [t for t in range(len(sprite)) if t != bt and sprite[t] > 1
                      and b.code_picture(t, sprite, sheet, game)["gm1"] == conf["gm1"] and sprite[t] - 1 == conf["start"]]
            other = ", ".join("type %d (%s)" % (t, BT_NAMES.get(t, "?")) for t in owners) or "no building type"
            en = ("OPEN QUESTION for Daniel: no rule of updateBuildingGraphicsLayer turns the code's start picture into the confirmed "
                  "one - the confirmed %s #%d is by the code the start picture of %s" % (conf["gm1"], conf["start"], other))
            de = ("OFFENE FRAGE an Daniel: keine Regel von updateBuildingGraphicsLayer macht aus dem Startbild des Codes das "
                  "bestätigte - das bestätigte %s #%d ist laut Code das Startbild von %s" % (conf["gm1"], conf["start"], other.replace("type", "Typ").replace("no building type", "keinem Gebäudetyp")))
        s["map_check"] = {"code_gm1": code["gm1"], "code_start": code["start"], "active_start": act,
                          "active_gm1": code["gm1"] if act is not None else None, "what": en, "what_de": de,
                          "conf_gm1": conf["gm1"], "conf_start": conf["start"]}
        if name in CODE_FIRST:
            s["map_picture"] = dict(code, source=code["source"] + "; Daniel 03.12.2026: the code decides, not the earlier confirmation")
            if name == "Dancing bear":
                s["map_check"]["what"] = ("the earlier confirmed picture %s #%d (VillageStudio, 05.09.2026) is by the code the start "
                                          "picture of %s; the map shows the dancing bear's own picture from the code" % (conf["gm1"], conf["start"], other))
                s["map_check"]["what_de"] = ("das früher bestätigte Bild %s #%d (VillageStudio, 05.09.2026) ist laut Code das Startbild "
                                             "von %s; die Karte zeigt das eigene Bild des Tanzbären aus dem Code" % (
                                                 conf["gm1"], conf["start"], other.replace("type", "Typ")))
        out[name] = en[:60]
    io.open(SPEC + ".tmp", "w", encoding="utf-8").write(json.dumps(spec, ensure_ascii=False, indent=1))
    os.replace(SPEC + ".tmp", SPEC)
    print("same", n_same, "differ", len(out))
    for k, v in out.items():
        print(" ", k, "-", v)


if __name__ == "__main__":
    main(*sys.argv[1:])
