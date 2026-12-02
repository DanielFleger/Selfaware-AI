"""German check per building section of docs/research/Worker_Knowledge.html: texts of ours still only in English (the German
layer would count them as missing) and two-language pairs whose German equals the English.

A section starts at its anchor (id='<worker>-building') and ends at the next building anchor or the next <section>, whichever
comes first - the 'chars' column shows its size, so a cut-off section (a 0/0 that checks nothing) stands out.
Seen 02.12.2026: a first version cut every section at its own anchor and reported 0/0 everywhere.

Call: python tools/research/wiki_de_sections.py [<anchor> ...]   (no anchor: every building section)
"""

import html
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wiki_de import German  # noqa: E402

PAGE = os.path.join(HERE, "..", "..", "docs", "research", "Worker_Knowledge.html")


def main(anchors):
    page = io.open(PAGE, encoding="utf-8").read()
    found = re.findall(r"id='([a-z_0-9]+-building)'", page)
    ids = [m.start() for m in re.finditer(r"id='[a-z_0-9]+-building'", page)]
    secs = [m.start() for m in re.finditer(r"<section ", page)]
    bad = 0
    for anchor in anchors or found:
        own = page.index("id='%s'" % anchor)
        start = page.rindex("<", 0, own)
        nxt = sorted([i for i in ids if i > own] + [i for i in secs if i > own])
        sec = page[start : nxt[0] if nxt else len(page)]
        g = German()
        g.page(sec)
        missing = sorted(set(g.missing))
        same = sorted(
            {html.unescape(a) for a, b in re.findall(r"<span class='en'>(.*?)</span><span class='de'>(.*?)</span>", sec) if a == b}
        )
        print("%-28s chars %7d  missing %3d  same %3d" % (anchor, len(sec), len(missing), len(same)))
        for x in missing:
            print("   missing |", x)
        bad += len(missing)
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
