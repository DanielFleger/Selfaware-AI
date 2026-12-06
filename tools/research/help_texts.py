"""The game's own help text per building and per unit type (plan step 2, point 'game text'; Daniel 06.12.2026 16:52 "Ja, weiter").

The game keeps one help section name per building type in DAT_BuildingHelpArray (char *[108] at 0x006179c0) and per unit type
in DAT_ChimpHelpArray (char *[70] at 0x00617790) - addresses from the engine-knowledge symbols.json, sizes from types.json
(DAT_RenderingDefinedData). The sections themselves are in help/crusader_help.hlp (UTF-16, '<SECTION="name">' blocks). English
comes from the English Steam install, German from the Team-Liga install - never translated by us.

Call: python tools/research/help_texts.py <exe> <English game dir> <German game dir>
Writes data/research/shc_wiki/help_texts.json.
"""

import io
import json
import os
import re
import struct
import sys

BUILDING_HELP_VA = 0x006179C0  # source: symbols.json DAT_BuildingHelpArray
BUILDING_HELP_N = 108  # source: types.json DAT_BuildingHelpArray char *[108]
CHIMP_HELP_VA = 0x00617790  # source: symbols.json DAT_ChimpHelpArray
CHIMP_HELP_N = 70  # source: types.json DAT_ChimpHelpArray char *[70]
HLP = os.path.join("help", "crusader_help.hlp")


def reader(data):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    secs = [struct.unpack_from("<IIII", data, pe + 24 + optsz + 40 * i + 8) for i in range(nsec)]

    def off(va):
        rva = va - base
        for vsize, sva, rsize, raw in secs:
            if sva <= rva < sva + max(vsize, rsize) and rva - sva < rsize:
                return raw + rva - sva
        return None

    def cstr(va):
        o = off(va)
        return None if o is None else data[o: data.index(b"\0", o)].decode("latin1")

    def table(va, n):
        o = off(va)
        return [cstr(p) if p else None for p in struct.unpack_from("<%dI" % n, data, o)]

    return table


def sections(path):
    """name -> plain paragraphs of one .hlp file (tags removed, link texts kept)."""
    text = io.open(path, encoding="utf-16").read()
    out = {}
    for m in re.finditer(r'<SECTION="([^"]+)"[^>]*>(.*?)(?=<SECTION=|\Z)', text, re.S):
        body = m.group(2)
        body = body[body.find("<BODY>") + 6:] if "<BODY>" in body else body
        body = body.replace("<NEWPARAGRAPH>", "\n\n")
        body = re.sub(r"<[^>]*>", "", body)
        paras = [re.sub(r"\s+", " ", p).strip() for p in body.split("\n\n")]
        out[m.group(1)] = [p for p in paras if p]
    return out


def main(exe, en_dir, de_dir):
    table = reader(open(exe, "rb").read())
    en, de = sections(os.path.join(en_dir, HLP)), sections(os.path.join(de_dir, HLP))

    # the exe names a section 'st08_mercenary_post.hlp', the file has 'st08_Mercenary_Post.hlp' - matched without case; whether
    # the game itself matches without case: not read (parseHlp / readCrusaderHelpHlp)
    en_l = {k.lower(): k for k in en}
    de_l = {k.lower(): k for k in de}

    def pack(names, kind):
        res = {}
        for i, n in enumerate(names):
            if not n:
                res[str(i)] = {"section": None, "source": "%s[%d] is empty" % (kind, i)}
                continue
            k = en_l.get(n.lower())
            if not k:
                res[str(i)] = {"section": n, "missing": True, "source": "%s[%d] = %s, not in help/crusader_help.hlp" % (kind, i, n)}
                continue
            res[str(i)] = {"section": k, "en": en[k], "de": de[de_l[n.lower()]] if n.lower() in de_l else [],
                           "source": "%s[%d] = %s -> help/crusader_help.hlp section %s%s" % (
                               kind, i, n, k, " (other upper/lower case)" if k != n else "")}
        return res

    out = {"_about": __doc__.split("\n\n")[0],
           "buildings": pack(table(BUILDING_HELP_VA, BUILDING_HELP_N), "DAT_BuildingHelpArray"),
           "units": pack(table(CHIMP_HELP_VA, CHIMP_HELP_N), "DAT_ChimpHelpArray")}
    # the Arabian units 70-77 have help sections (chimp70_Arabian_Bow.hlp ... chimp77_Fire_Ballista.hlp) although the exe's table
    # ends at 69 (checker 06.12.2026): taken by the number in the section name; how the game opens them was not read
    for k in en:
        m = re.match(r"chimp(\d+)_", k)
        if m and int(m.group(1)) >= CHIMP_HELP_N:
            n = int(m.group(1))
            out["units"][str(n)] = {"section": k, "en": en[k], "de": de[de_l[k.lower()]] if k.lower() in de_l else [],
                                    "source": "help/crusader_help.hlp section %s (number from the section name; DAT_ChimpHelpArray "
                                              "ends at %d - how the game opens it: not read)" % (k, CHIMP_HELP_N - 1)}
    p = os.path.join("data", "research", "shc_wiki", "help_texts.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print("buildings", len(out["buildings"]), "units", len(out["units"]))
    for k in ("19", "3", "74", "60"):
        b = out["buildings"].get(k)
        print(k, b and (b["section"], b["en"][:2], b["de"][:2]))


if __name__ == "__main__":
    main(*sys.argv[1:])
