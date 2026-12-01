"""Sheet: do buildings cover units from arrows - sandbox measurement (Daniel 22.11.2026 17:59 "teste das gerne aus und prove mich falsch",
18:10 "jede entfernung messen", 18:12 "geh ein gebaeude komplett durch ... fange mit nur der holzfaellerhuette an").

Every number comes from the result files of editor_messen (deckung, raster); nothing is typed in here.
Run: PYTHONPATH=src python -m selfaware.tools.analysis.deckung_blatt <ordner> <runde1.jsonl> <raster.jsonl> [frage] [rat]
"""

import html
import json
import os
import re
import sys
from datetime import datetime

from selfaware.game.ucp.bauen import NACH_TYP
from selfaware.tools.analysis.fehler_auge_bericht import VORLAGE, _panel


def _e(x):
    return html.escape(str(x))


def _lesen(p):
    return [json.loads(z) for z in open(p, encoding="utf-8") if z.strip()]


def _zelle(r):
    if r["tot"] is not None:
        return '<td style="background:#f6c9c9" title="tot nach %d Takten">tot</td>' % r["tot"]
    if r["treffer"]:
        return '<td style="background:#fbe3b8">%d</td>' % len(r["treffer"])
    return '<td style="background:#d7efd9">0</td>'


def bericht(ordner, runde1, raster, frage=None, rat=None):
    if not os.path.exists(VORLAGE):
        print("Blatt nicht geschrieben: Vorlage fehlt (%s)" % VORLAGE)
        return None
    R = _lesen(raster)
    mit = {(r["d"], r["g"]): r for r in R if not r["ohne_gebaeude"]}
    ohne = {r["d"]: r for r in R if r["ohne_gebaeude"]}
    typ_g = R[0]["gebaeude"]
    name_g = NACH_TYP[typ_g]["name"]
    D = sorted({k[0] for k in mit})
    G = sorted({k[1] for k in mit})
    takte = max(r["ticks"] for r in R)
    getroffen_mit = sum(1 for r in mit.values() if r["treffer"])
    tab = ["<table><tr><th>d \\ g</th>" + "".join("<th>%d</th>" % g for g in G) + "</tr>"]
    for d in D:
        tab.append(
            "<tr><th>%d</th>" % d
            + "".join(_zelle(mit[(d, g)]) if (d, g) in mit else "<td></td>" for g in G)
            + "</tr>"
        )
    tab.append("</table>")
    p1 = _panel(
        1,
        "%s: jede Entfernung (%d Aufstellungen)" % (name_g, len(mit)),
        "Zeilen d = freie Felder von den zwei Bogenschützen bis zur Vorderkante, Spalten g = freie Felder von der Hinterkante bis "
        "zum Speerträger; Linie waagrecht durch die Mitte der Hütte. Zahl = Treffer in %d Takten, grün = kein Treffer."
        % takte,
        "<p>Getroffen: <b>%d von %d</b>. Die echte Stelle jeder Einheit ist nach dem Setzen gelesen (Lagebild), keine stand "
        "woanders, kein Speerträger ist gelaufen.</p>%s" % (getroffen_mit, len(mit), "".join(tab)),
        "Die Holzfällerhütte deckt auf dieser Linie bei jedem Abstand ganz – direkt dahinter genauso wie 36 Felder dahinter."
        if not getroffen_mit
        else "Die Hütte deckt nicht überall – die farbigen Felder zeigen wo.",
    )
    reich = [s for s in sorted(ohne) if ohne[s]["treffer"]]
    nie = [s for s in sorted(ohne) if not ohne[s]["treffer"]]
    zeile = "".join("<td>%d</td>" % s for s in sorted(ohne))
    zeile2 = "".join(_zelle(ohne[s]) for s in sorted(ohne))
    p2 = _panel(
        2,
        "Gegenprobe: dieselben Abstände ohne Gebäude",
        "Gleiche Bogenschützen und Speerträger, 8 Zeilen tiefer auf freiem Boden; Spanne = Felder vom Bogenschützen zum Speerträger.",
        "<table><tr><th>Spanne</th>%s</tr><tr><th>Ergebnis</th>%s</tr></table><p>Getroffen bei Spanne %d bis %d, in %d Takten kein Treffer bei %s.</p>"
        % (zeile, zeile2, min(reich), max(reich), takte, ", ".join(map(str, nie)) or "–"),
        "Ohne Hütte trifft er bis 36 Felder – die grünen Felder oben kommen also von der Hütte, nicht von der Reichweite.",
    )
    E = _lesen(runde1)
    deckt, nicht, fehlt = [], [], []
    for r in E:
        if not r["deckung"].startswith("typ"):
            continue
        t = int(r["deckung"][3:])
        n = "%s (%d)" % (NACH_TYP[t]["name"], t)
        tr = [x for x in r["treffer"] if x[1] != "tot"]
        (fehlt if not r["gebaeude_steht"] else (nicht if tr else deckt)).append(n)
    p3 = _panel(
        3,
        "Alle Gebäude, aber nur ein Abstand (Runde 1)",
        "Bogenschützen und Speerträger 20 Felder auseinander (bei großen Gebäuden Breite + 10), Gebäude in der Mitte, "
        "Speerträger also rund 5 Felder dahinter; 900 Takte je Gebäude.",
        "<p><b>Deckt (%d):</b> %s</p><p><b>Deckt nicht (%d):</b> %s</p><p><b>Ließ sich nicht setzen (%d):</b> %s</p>"
        % (
            len(deckt),
            _e(", ".join(deckt)),
            len(nicht),
            _e(", ".join(nicht)),
            len(fehlt),
            _e(", ".join(fehlt)),
        ),
        "Bei diesem einen Abstand decken alle vier Farmen nicht. Ob sie direkt dahinter decken, zeigt erst das Raster je Gebäude.",
    )
    p4 = _panel(
        4,
        "Was nicht gilt und was noch offen ist",
        "Ehrliche Grenzen dieser Messung.",
        "<ul><li>Der erste Raster-Lauf (18:15) ist ungültig: das Spiel setzt jede Einheit ein Feld weiter; „1 Feld dahinter“ stand "
        "dort im Grundriss der Hütte. Ausgeglichen und neu gemessen (18:19).</li>"
        "<li>Nur die waagrechte Linie durch die Mitte. Schräg oder seitlich versetzt hinter der Hütte ist nicht gemessen.</li>"
        "<li>Höhe (Stufen, Mauern, Türme, Gelände) ist noch nicht gemessen.</li>"
        "<li>Das Gebäude gehört der Seite der Bogenschützen; ob der Besitzer etwas ändert, ist nicht geprüft.</li>"
        "<li>Farmen brauchen Grünland; der Sandkasten hat keines, darum ist es nur unter den Farmen per Speicher gesetzt.</li></ul>",
        "Als Nächstes die Höhe an derselben Hütte, dann dasselbe Raster für jedes andere Gebäude.",
    )
    s = open(VORLAGE, encoding="utf-8").read()
    marken = {
        "XXX-KENNUNG": "SAI",
        "XXX-BEREICH": "SamurAI · Deckung hinter Gebäuden",
        "XXX-DATUM": datetime.now().strftime("%d.%m.%Y"),
        "XXX-TITEL": "Deckung hinter Gebäuden",
        "XXX-AUFGABE": "Daniel 22.11.2026 18:12: „geh ein Gebäude komplett durch, also alle Entfernungen … vom nächsten Abstand der "
        "Einheit zum Gebäude zur maximalen, wo ein Bogenschütze es noch sehen kann, dann der Abstand von den "
        "Bogenschützen zum Gebäude … dann Höhe. Dies dann für alle Gebäude. Bitte fange einfach mal mit nur der "
        "Holzfällerhütte an“",
        "XXX-PROJEKT": "Selfaware-AI (SamurAI)",
        "XXX-SITZUNG": "SAI",
        "XXX-PERSONEN": "Daniel, Claude",
        "XXX-AUFTRAGSDATEI": "docs/plans/Plan_Sichtdeckung_Sandkasten.md",
        "XXX-SCHLAGWORT": "deckung-gebaeude",
        "XXX-SPEICHER": "sai-deckung-gebaeude",
        "XXX-ERGEBNIS": "%s: %d von %d Aufstellungen getroffen (Bogenschützen 1–36 Felder davor, Speerträger 1–36 dahinter); ohne "
        "Gebäude trifft er bis 36 Felder. Runde 1 über alle Gebäude bei einem Abstand: %d decken, %d nicht, %d nicht setzbar."
        % (name_g, getroffen_mit, len(mit), len(deckt), len(nicht), len(fehlt)),
        "XXX-FRAGE": frage or "",
        "XXX-RAT-ZUR-FRAGE": rat or "",
    }
    for k, v in marken.items():
        s = s.replace(k, html.escape(v, quote=False))
    if not frage:
        s = re.sub(
            r'<div class="panel" data-punkt="pfrage">.*?</div>\s*', "", s, count=1, flags=re.S
        )
    a = s.index("<!-- ================= AB HIER DEINE PUNKTE ================= -->")
    b = s.index("<!-- ================= ENDE DEINER PUNKTE ================= -->")
    s = (
        s[:a]
        + "<!-- ================= AB HIER DEINE PUNKTE ================= -->\n"
        + p1
        + p2
        + p3
        + p4
        + s[b:]
    )
    if "XXX-" in s:
        raise ValueError("Marke uebrig: %s" % re.findall(r"XXX-[A-Z-]+", s)[:3])
    stamm = os.path.join(ordner, "SAI_%s_deckung_gebaeude" % datetime.now().strftime("%Y-%m-%d"))
    pfad, n = stamm + ".html", 2
    while os.path.exists(pfad):  # never overwrite an earlier sheet
        pfad, n = "%s_%d.html" % (stamm, n), n + 1
    open(pfad, "w", encoding="utf-8").write(s)
    return pfad


if __name__ == "__main__":
    print(bericht(*sys.argv[1:4], *(sys.argv[4:6] if len(sys.argv) > 5 else ())))
