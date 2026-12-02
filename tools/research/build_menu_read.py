"""Reads the in-game build menu from the game exe: the 9 shield tabs, every group (tab, sub menu), every button with its building
(mapper), screen position, picture (gm1 file + picture) and hover picture - the base of the SHC wiki navigation (Daniel 01.12.2026
20:34: "eerstmal holst du mir die grafik aber aus dem spiel von der ui fuer jedes gebaeude. es soll die grundlage fuer die navigation
oben sein. man kann wie im spiel umschalten, beim drueberhovern wird das gebaeude etwas heller und darueber steht der name").

Where each part lives (found 01.12.2026, every value read from the exe, nothing typed in):
- Menu: DAT_RenderingDefinedData.MenuItems_BuildMenu, struct MenuItem 80 bytes (VillageStudio/lib/strukturen.txt:7273, :8888).
  Found by content: the 9 tab buttons are the only MenuItem group whose children all sit at y = 565 with render function
  0x004643F0; the array is read from there.
- Groups: a record of type 0x64 with callbackParameter N opens group N; its buttons follow. A button with action 0x00444B80 opens the
  group in its callbackParameter (tabs, sub menus, back arrows).
- Position: x = 0x80000000 means "position from UC slot y": ARRAY_UCArray, struct UC 496 bytes (strukturen.txt UC); found by content
  (records whose label pointer points to a string "UC_..."). defaultPosition is used.
- Picture: firstItemTypeData & 0x3FFFFFFF = GmDataIndex -> UIButtonDefinedData.DAT_ButtonGmDataArray (ButtonGmData 28 bytes:
  gm slot, picture counted from 1, number of additional states); found by content (the tab and building entries must point to
  interface_buttons / icons_placeholders). gm slot -> file name: the exe's gm name table, 1000 bytes per slot.
- Name: the mapper enum (data/research/enum_mapper.txt) and the UC label; English, from the code.

Call: python tools/research/build_menu_read.py <game.exe> <gm dir> <out.json>
"""

import json
import os
import re
import struct
import sys

IMAGE_BASE = 0x400000  # source: PE header of Stronghold Crusader.exe (read 01.12.2026; file offset = VA - image base for .data)
MENU_ITEM = 0x50  # source: strukturen.txt:7273 "MenuItem Groesse 80"
MENU_ITEMS = 297  # source: strukturen.txt:8888 "MenuItems_BuildMenu MenuItem[297]"
UC_SIZE = 0x1F0  # source: strukturen.txt "UC Groesse 496"
UC_COUNT = 292  # source: strukturen.txt "ARRAY_UCArray UC[292]"
BUTTON_GM = 28  # source: types.json /_HoldStrong/UI/Rendering/ButtonGmData length 28
BUTTON_GM_COUNT = 650  # source: types.json ButtonGmData[650]
GM_NAME_TABLE = 7732696  # source: earlier dump 01.12.2026 (gm_files_by_sprite_id.txt): file offset 7732696 + slot * 1000
GM_NAME_SLOT = 1000  # source: same table, 1000 bytes per slot
TAB_Y = 565  # source: the 9 tab buttons in the exe all have y = 565 (records 20-28 of the menu array, read 01.12.2026)
RENDER_TABS = 0x004643F0  # source: render function of the tab group (menu array record 19)
ACTION_OPEN_GROUP = (
    0x00444B80  # source: action of every tab / sub-menu / back button in the menu array
)
GROUP_HEADER = 0x01000000  # source: menu array, type of the interaction-group header record (render + action for its buttons)
SLOT_FLAG = -2147483648  # source: MenuItem.x = 0x80000000 on every slot-placed button
GROUP_START = 0x64  # source: menu array, one record of this type before every group, callbackParameter = group id
BUTTON_TYPES = (0x2000003, 0x2800003, 0x3)  # source: menu array record types of drawn buttons
GROUP_ENDS = (
    0x64,
    0x66,
    0x67,
)  # source: rest_049.txt:1103-1124 - a group runs to the next tab marker, MIT_LAST_ENTRY or MIT_STOP_HANDLING
LAST_ENTRY = 0x66  # source: same lines (MIT_LAST_ENTRY); record 296 of the array carries it (checked 01.12.2026)
BACKGROUND = 0x4  # source: menu array, type of the invisible 500x102 click area over the scroll (opens the parent group)


def i32(b, off):
    return struct.unpack_from("<i", b, off)[0]


def u32(b, off):
    return struct.unpack_from("<I", b, off)[0]


def cstr(b, off, n=64):
    return b[off : off + n].split(b"\0")[0].decode("latin-1")


def data_range(b):
    pe = u32(b, 0x3C)
    count = struct.unpack_from("<H", b, pe + 6)[0]
    opt = struct.unpack_from("<H", b, pe + 20)[0]
    for i in range(count):
        at = pe + 24 + opt + 40 * i
        if b[at : at + 5] == b".data":
            vsize, va, rsize, rptr = struct.unpack_from("<IIII", b, at + 8)
            return rptr, rptr + rsize
    raise SystemExit("no .data section")


def find_tabs(b, lo, hi):
    """The tab group: a record with render RENDER_TABS followed by 9 buttons at y = TAB_Y."""
    needle = struct.pack("<I", RENDER_TABS)
    pos = b.find(needle, lo, hi)
    while pos != -1:
        rec = pos - 0x1C
        ys = [i32(b, rec + MENU_ITEM * (k + 1) + 8) for k in range(9)]
        if all(y == TAB_Y for y in ys):
            return rec
        pos = b.find(needle, pos + 4, hi)
    raise SystemExit("tab group not found")


def find_uc(b, lo, hi):
    """ARRAY_UCArray: 496-byte records whose label pointer (+0x0C) points to 'UC_...'."""
    for start in range(lo, hi - UC_SIZE * 40, 4):
        ok = 0
        for r in range(40):
            p = u32(b, start + r * UC_SIZE + 0x0C)
            if (
                IMAGE_BASE <= p < IMAGE_BASE + len(b)
                and b[p - IMAGE_BASE : p - IMAGE_BASE + 3] == b"UC_"
            ):
                ok += 1
            else:
                break
        if ok == 40:
            return start
    raise SystemExit("UC array not found")


def find_button_gm(b, lo, hi, tab_gdis, tab_gm, bld_gdi, bld_gm):
    """DAT_ButtonGmDataArray: every tab entry must point to interface_buttons with a picture > 0, the woodcutter button to
    icons_placeholders - two sample points were not enough (a start one entry earlier also matched, 01.12.2026)."""
    hits = []
    for start in range(lo, hi - BUTTON_GM * BUTTON_GM_COUNT, 4):
        if i32(b, start + bld_gdi * BUTTON_GM) != bld_gm:
            continue
        if all(
            i32(b, start + g * BUTTON_GM) == tab_gm and i32(b, start + g * BUTTON_GM + 4) > 0
            for g in tab_gdis
        ):
            hits.append(start)
    if len(hits) != 1:
        raise SystemExit("ButtonGmData table: %d candidates, need exactly 1" % len(hits))
    return hits[0]


def main(exe_path, gm_dir, out_path):
    b = open(exe_path, "rb").read()
    lo, hi = data_range(b)
    mapper = {}
    enum_path = os.path.join("data", "research", "enum_mapper.txt")
    for line in open(enum_path, encoding="utf-8"):
        m = re.match(r"ENUM MappersEnum (\w+) = (\d+)", line)
        if m:
            mapper[int(m.group(2))] = m.group(1)
    gm_slot = {}
    for s in range(200):
        name = cstr(b, GM_NAME_TABLE + s * GM_NAME_SLOT)
        if name and os.path.exists(os.path.join(gm_dir, name + ".gm1")):
            gm_slot[name] = s
    gm_name = {v: k for k, v in gm_slot.items()}

    tabs_at = find_tabs(b, lo, hi)
    # the array: from the tab header forward to MIT_LAST_ENTRY, its start is MENU_ITEMS - 1 records before that marker
    end = tabs_at
    while i32(b, end) != LAST_ENTRY:
        end += MENU_ITEM
        if end > hi:
            raise SystemExit("MIT_LAST_ENTRY not found after the tab header")
    start = end - (MENU_ITEMS - 1) * MENU_ITEM
    recs = []
    for k in range(MENU_ITEMS):
        off = start + k * MENU_ITEM
        t, x, y, w, h, act, cb, rnd, gdi = struct.unpack_from("<IiiiiIiIi", b, off)
        recs.append(
            {
                "va": "0x%08X" % (off + IMAGE_BASE),
                "type": t,
                "x": x,
                "y": y,
                "action": act,
                "cb": cb,
                "render": rnd,
                "gdi": gdi & 0x3FFFFFFF,
                "text": i32(b, off + 0x2C),
            }
        )
    ti = (tabs_at - start) // MENU_ITEM
    tab_recs = recs[ti + 1 : ti + 10]
    tab_gdis = [r["gdi"] for r in tab_recs]
    bld = next(
        r for r in recs if r["type"] == 0x2000003 and mapper.get(r["cb"]) == "M_MAPPER_WOODSMAN"
    )
    bgm_at = find_button_gm(
        b, lo, hi, tab_gdis, gm_slot["interface_buttons"], bld["gdi"], gm_slot["icons_placeholders"]
    )
    uc_at = find_uc(b, lo, hi)
    uc = {}
    for r in range(UC_COUNT):
        o = uc_at + r * UC_SIZE
        dx, dy, uid, lbl = struct.unpack_from("<iiiI", b, o)
        label = cstr(b, lbl - IMAGE_BASE) if IMAGE_BASE <= lbl < IMAGE_BASE + len(b) else ""
        uc[uid] = {"x": dx, "y": dy, "label": label}

    def picture(gdi):
        g, pic, states = struct.unpack_from("<iii", b, bgm_at + gdi * BUTTON_GM)
        if g not in gm_name:
            return None
        return {
            "gm1": "gm/%s.gm1" % gm_name[g],
            "picture_1based": pic,
            "index": pic - 1,
            "extra_states": states,
        }

    def button(r):
        if r["x"] == SLOT_FLAG:
            u = uc.get(r["y"], {})
            pos = {
                "x": u.get("x"),
                "y": u.get("y"),
                "uc_slot": r["y"],
                "uc_label": u.get("label", ""),
            }
        else:
            pos = {"x": r["x"], "y": r["y"]}
        item = {
            "menu_record": r["va"],
            "mapper": r["cb"],
            "mapper_name": mapper.get(r["cb"], ""),
            "position": pos,
            "gdi": r["gdi"],
            "picture": picture(r["gdi"]) if r["gdi"] else None,
            "text_id": "0x%X" % r["text"] if r["text"] else "",
        }
        if r["action"] == ACTION_OPEN_GROUP:
            item["opens_group"] = r["cb"]
            item["mapper_name"] = ""
        return item

    # buttons with action 0 take the action of their group header, as the game does when it builds the menu
    # (funktionswissen/eingang/rest_049.txt: "if menuItemActionHandler == 0 -> previousClickHandler")
    for r in tab_recs:
        r["action"] = r["action"] or recs[ti]["action"]
    tabs = [button(r) for r in tab_recs]
    # the fixed part of the bar, drawn in every group: the records after the 9 tabs up to the first group marker (red cloth buttons,
    # slate, player shields, map buttons - read 01.12.2026, Daniel 22:23: "das feld rechts neben der karte bitte wirklich 1:1")
    fixed = []
    for r in recs[ti + 10 :]:
        if r["type"] in GROUP_ENDS:
            break
        if r["type"] in BUTTON_TYPES and r["x"] != SLOT_FLAG:
            fixed.append(button(r))
    groups, background = {}, {}
    current = None
    header_action = 0
    for r in recs[ti + 10 :]:
        if r["type"] in GROUP_ENDS:
            current = r["cb"] if r["type"] == GROUP_START else None
            if current is not None:
                groups.setdefault(current, [])
            continue
        if current is None:
            continue
        if r["type"] == GROUP_HEADER:
            header_action = r["action"]
            continue
        if r["type"] == BACKGROUND and r["action"] == ACTION_OPEN_GROUP:
            # invisible click area over the scroll: clicking the empty parchment goes back to this group
            background[current] = r["cb"]
            continue
        if r["type"] in BUTTON_TYPES:
            r["action"] = r["action"] or header_action
            groups[current].append(button(r))
    res = {
        "_source": "read from %s by tools/research/build_menu_read.py" % os.path.basename(exe_path),
        "_tables": {
            "menu_array_start": "0x%08X" % (start + IMAGE_BASE),
            "menu_last_entry": "0x%08X" % (end + IMAGE_BASE),
            "menu_tabs_record": "0x%08X" % (tabs_at + IMAGE_BASE),
            "button_gm_data": "0x%08X" % (bgm_at + IMAGE_BASE),
            "uc_array": "0x%08X" % (uc_at + IMAGE_BASE),
            "gm_name_table_offset": GM_NAME_TABLE,
        },
        "_rules": {
            "picture": "index in the .gm1 = picture_1based - 1; with extra_states 1 the next picture (index + 1) is the hover picture",
            "active_tab": "the open tab is drawn with picture + 2 (rest_043.txt:24-26, :237 renderGM(gm, pic + iVar3), iVar3 = 2)",
            "position": "screen position in the 800x600 menu (top-left of the picture); slot buttons take UC.defaultPosition",
        },
        "tabs": tabs,
        "fixed": fixed,
        "groups": {str(k): v for k, v in groups.items()},
        "background_opens": {str(k): v for k, v in background.items()},
    }
    json.dump(res, open(out_path, "w", encoding="utf-8"), indent=1)
    print(
        "tabs",
        len(tabs),
        "groups",
        len(groups),
        "buttons",
        sum(len(v) for v in groups.values()),
        res["_tables"],
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
