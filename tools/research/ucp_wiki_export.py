"""English Markdown pages for the UCP-Wiki (github.com/UnofficialCrusaderPatch/UCP-Wiki, docs/Stronghold-Crusader-Wiki/) made from
the data of our SHC wiki - Daniel 17.12.2026 17:52/18:02: plain English Markdown without pictures, delivered as a pull request,
"Erst kleiner PR, dann Rest (Empfohlen)". First page: fire (Game-Mechanics/Fire.md). Nothing here is typed twice: the text comes
from data/research/shc_wiki/*.json, building names from cr.tex through fire_section.building_names.

    py -3 tools/research/ucp_wiki_export.py <UCP-Wiki checkout>
"""

import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DATA = os.path.join("data", "research", "shc_wiki")


def names_helper():
    from wiki_nav import cr_tex

    tx = json.load(io.open(os.path.join(DATA, "texts.json"), encoding="utf-8"))
    return {"cr_en": cr_tex(tx["en"], tx["text_start_byte"]), "cr_de": cr_tex(tx["de"], tx["text_start_byte"])}


def md_rules(rules):
    return "\n".join("* %s  \n  <sub>Source: %s</sub>" % (r["en"], r["code"]) for r in rules)


def fire_page():
    from fire_section import building_names

    r = json.load(io.open(os.path.join(DATA, "fire_rules.json"), encoding="utf-8"))
    h = names_helper()
    rows = []
    for g in r["flammability"]["groups"]:
        names = ", ".join(building_names(g["types"], h)[0]) if g["types"] else "-"
        rows.append("| %d | %s | %s |" % (g["factor"], names, g["en"]))
    return "\n".join([
        "# Fire",
        "",
        "Which buildings can burn, what sets them on fire, what a burning building suffers and how a fire is put out - read from "
        "the decompiled code of the vanilla game (Stronghold Crusader Extreme, Steam). Each rule names the function, its address "
        "and the lines it was read from. Building names are the game's own texts.",
        "",
        "## Which buildings burn",
        "",
        "| Factor | Buildings | What it means |",
        "|---|---|---|",
        *rows,
        "",
        "<sub>Source: %s. Building type 59 (the fifth parade ground) has only a placeholder name in the game's texts.</sub>"
        % r["flammability"]["source"],
        "",
        "## What starts a fire",
        "",
        md_rules(r["starts"]),
        "",
        "## A burning building",
        "",
        md_rules(r["buildings"]["rules"] + r["spread"]["rules"]),
        "",
        "## Putting it out",
        "",
        md_rules(r["extinguish"]["rules"]),
        "",
        "---",
        "",
        "*Read from the game code by the SamurAI project; the same rules with the Team-Liga values are on its wiki page.*",
        "",
    ])


def main(checkout):
    out = os.path.join(checkout, "docs", "Stronghold-Crusader-Wiki", "Game-Mechanics", "Fire.md")
    io.open(out, "w", encoding="utf-8", newline="\n").write(fire_page())
    print(out)


if __name__ == "__main__":
    main(sys.argv[1])
