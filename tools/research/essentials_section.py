"""Part 0 of the SHC wiki: the essentials in two minutes (Daniel 17.12.2026 17:51 "Einstiegsseite (Empfohlen)").

The facts live in data/research/shc_wiki/essentials.json. Each repeats a rule of a longer part; before it is shown, every number
it names must still appear in the source text it points to - so the short page stops the build instead of drifting from the long
one. Links point to the part by its title; worker_knowledge_sheet.py turns '#@@<title>' into the section anchor at render time.
"""

import io
import json
import os
import re

DATA = os.path.join("data", "research", "shc_wiki")
FACTS = os.path.join(DATA, "essentials.json")
TITLE = "Start: the essentials in two minutes"


def source_text(src):
    """The text a fact relies on: 'file.json#a/0/b' -> that value (a dict or list is taken as its JSON text)."""
    name, path = src.split("#", 1)
    v = json.load(io.open(os.path.join(DATA, name), encoding="utf-8"))
    for p in path.split("/"):
        v = v[int(p)] if p.isdigit() else v[p]
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def check(facts):
    """Stop the build when a number of a fact is no longer in its source, or a fact names a part that does not exist."""
    bad = []

    def has(n, text):
        return re.search(r"(?<![\w.])" + re.escape(n) + r"(?:st|nd|rd|th|\.)?(?![\w])", text)

    for f in facts:
        text = source_text(f["src"])
        for n in f["must"]:
            if not has(n, text):
                bad.append("%s: '%s' not in %s" % (f["en"][:50], n, f["src"]))
            # the shown sentences must carry the checked number too (checker 17.12.2026: only the list was compared), the
            # German one wherever the number is written in digits
            if not has(n, f["en"]) or (re.search(r"\d", n) and not has(n, f["de"])):
                bad.append("%s: '%s' not in the shown sentence" % (f["en"][:50], n))
        # every number in the shown sentences must be one of the checked ones
        for lang in ("en", "de"):
            for n in re.findall(r"\d[\d.,]*\d|\d", f[lang]):
                if n not in f["must"] and n.replace(".", "") not in f["must"]:
                    bad.append("%s: number %s of the %s sentence is not checked" % (f["en"][:50], n, lang))
    if bad:
        raise SystemExit("essentials_section: facts drifted from their source:\n  " + "\n  ".join(bad))


def points(h, titles):
    """The essentials part; 'titles' are the titles of all other parts (each fact must link to one of them)."""
    ui = h["ui"]
    facts = json.load(io.open(FACTS, encoding="utf-8"))["facts"]
    check(facts)
    missing = sorted({f["part"] for f in facts} - set(titles))
    if missing:
        raise SystemExit("essentials_section: no part titled %s" % missing)
    rows = "".join(
        "<li>%s <a href='#@@%s'>%s</a></li>" % (ui(f["en"], f["de"]), f["part"], ui("→ part %s" % f["part"].split(".")[0],
                                                                                   "→ Teil %s" % f["part"].split(".")[0]))
        for f in facts)
    html = "<p>%s</p><ol>%s</ol><p class='note'>%s</p>" % (
        ui("The %d rules a player needs most, each with a link to the part that explains it with its code lines." % len(facts),
           "Die %d Regeln, die ein Spieler am häufigsten braucht, jede mit einem Link zu dem Teil, der sie mit ihren Codezeilen "
           "erklärt." % len(facts)),
        rows,
        ui("Base game; where the Team-Liga differs, the part says so. Every number here is checked against its part at each build "
           "(tools/research/essentials_section.py).",
           "Grundspiel; wo die Team-Liga abweicht, sagt es der Teil. Jede Zahl hier wird bei jedem Bau gegen ihren Teil geprüft "
           "(tools/research/essentials_section.py)."))
    return [{"titel": TITLE, "hint": "essentials.json (17.12.2026; tools/research/essentials_section.py)", "html": html, "rat": ""}]
