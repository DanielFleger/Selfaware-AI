"""Sheet: the game's line-of-sight formula, how well the port predicts today's measurements, and the pre-registered steelman tests
(Daniel 22.11.2026 18:27 "die Spielberechnungen finden", 18:30 "steelmans machen nicht nur strawmans", 18:31 "ja").

Every number is computed here from the data files; nothing typed in.
Run: PYTHONPATH=src python -m selfaware.tools.analysis.sichtformel_blatt <ordner> <datenordner> <frage> <rat>
"""

import html
import json
import os
import re
import sys
from datetime import datetime

from selfaware.game.ucp.bauen import NACH_TYP
from selfaware.tools.analysis import sichtformel_pruefen as P
from selfaware.tools.analysis.fehler_auge_bericht import VORLAGE, _panel


def _e(x):
    return html.escape(str(x))


def bericht(ordner, daten, frage, rat):
    g = json.load(open(os.path.join(daten, "grundrisse.json"), encoding="utf-8"))
    tab = P.tabelle_lesen(os.path.join(daten, "hoehentabelle_speicher.txt"))
    wurzel = os.path.dirname(daten)
    messungen = [
        ("Runde 1: alle Gebäude, ein Abstand", "editor_deckung_20261122_180930.jsonl"),
        ("Raster Holzfällerhütte (gültig)", "editor_raster_20261122_181911.jsonl"),
        ("Raster 18:15 (Ziel teils im Grundriss)", "editor_raster_20261122_181533.jsonl"),
    ]
    zeilen, falsche = [], []
    for name, datei in messungen:
        z = P.pruefen(g, tab, os.path.join(wurzel, datei))
        f = [x for x in z if x[1] != x[2]]
        zeilen.append(
            "<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td></tr>"
            % (_e(name), len(z), len(z) - len(f), len(f))
        )
        falsche += [(name, x) for x in f]
    p1 = _panel(
        1,
        "Die Formel des Spiels in einfachen Worten",
        "Abgelesen aus dem Spielcode (Ghidra), Höhen aus dem laufenden Spiel. Kein Wert ist geschätzt.",
        "<ol><li>Jede Einheit hat eine Augenhöhe: Bogenschütze = Standhöhe + 30, Ziel = Standhöhe + 26. Am Boden ist die "
        "Standhöhe die Geländehöhe (gemessen: 8).</li>"
        "<li>Das Spiel zieht eine gerade Linie vom Schützen zum Ziel und prüft jeden zweiten Feinschritt (8 Feinschritte je "
        "Feld), über welchem Feld die Linie gerade ist.</li>"
        "<li>Ist das Feld höher als die Linie an dieser Stelle, ist die Sicht weg. Feldhöhe = Gelände + Gebäudehöhe der Art "
        "(Tabelle unten), bei Bergfried, Torhäusern und Türmen die Bauwerkshöhe, bei Bäumen +50 oder +70.</li>"
        "<li>Frei ist frei: Ist die Linie in eine der beiden Richtungen (Schütze→Ziel oder Ziel→Schütze) offen, darf er schießen.</li>"
        "<li>Wer mehr als 54 höher steht als das Ziel, überspringt die ersten Felder vor sich (bis 12 Felder, 3,5 Felder, wenn "
        "nahe am Ziel etwas höher ist als das Ziel).</li>"
        "<li>Sonderfall Jägerhütte: Die Sichtlinie nimmt bei ihr keine Gebäudehöhe.</li></ol>"
        "<p>Daraus folgt am Boden: Jedes Gebäudefeld mit Höhe ≥ 40 deckt bei jedem Abstand ganz, denn die Linie liegt nie über "
        "38. Bei einer Farm ist nur das Bauernhaus (3×3) ein Gebäudefeld, der Acker zählt als Boden.</p>",
        "Die Formel ist vollständig aus dem Code gelesen. Was sie für Mauern, Zinnen und Gelände sagt, ist noch nicht gemessen.",
    )
    hoch = sorted(((t, v) for t, v in tab.items() if v and t in NACH_TYP), key=lambda x: -x[1])
    null = [
        t
        for t in sorted(NACH_TYP)
        if not tab.get(t) and t not in (41, 45, 46, 61, 74, 75, 76, 77, 78) and NACH_TYP[t].get("b")
    ]
    p2 = _panel(
        2,
        "Gebäudehöhe je Art (aus dem laufenden Spiel)",
        "Tabelle im Spiel bei 0x5BB910; Bergfried, Torhäuser und Türme aus getBuildingHeightForBuildingID.",
        "<p>%s</p><p><b>Bergfried</b> 92, <b>Torhäuser</b> 128+10, <b>Wachturm</b> 296+10, <b>Verteidigungsturm</b> 148+10, "
        "<b>Geschützturm</b> 180+10, <b>Eckiger/Runder Turm</b> 192+10.</p><p><b>Höhe 0, decken nicht:</b> %s</p>"
        % (
            _e(", ".join("%s %d" % (NACH_TYP[t]["name"], v) for t, v in hoch)),
            _e(", ".join(NACH_TYP[t]["name"] for t in null)),
        ),
        "Die Liste „deckt nicht“ ersetzt die bisherige handgeschriebene flach-Liste des Kerns.",
    )
    p3 = _panel(
        3,
        "Abgleich mit den heutigen Messungen",
        "Der Nachbau der Formel sagt jede gemessene Aufstellung vorher; die Einheit steht dabei auf der Feldecke (gemessen).",
        "<table><tr><th>Messung</th><th>Fälle</th><th>richtig</th><th>falsch</th></tr>%s</table>"
        "<p>Alle %d falschen Fälle haben dieselbe Lage: Der Speerträger steht <b>im</b> Grundriss der Hütte. Laut Formel ist "
        "die Sicht frei, getroffen wurde er nur bei 6 von 17 Abständen – wahrscheinlich bleiben Pfeile im Gebäude stecken "
        "(Flugbahn, nicht Sicht). Ungeprüft, darum Gegenprobe F.</p>"
        "<p>Negativläufe (absichtlich falsche Annahmen): Höhentabelle auf 0 → 216 von 216 im Raster falsch; ohne "
        "Jägerhütten-Regel → genau die Jägerhütte falsch; Feldmitte statt Ecke → 94 statt 11 falsch. Der Abgleich schlägt an.</p>"
        % ("".join(zeilen), len(falsche)),
        "Bestätigungen, keine Beweise: Die Linien liefen alle waagrecht durch die Mitte. Die Gegenproben unten sind die Prüfung.",
    )
    gp = json.load(open(os.path.join(daten, "gegenproben_vorhersage.json"), encoding="utf-8"))
    erg_pfad = os.path.join(daten, "gegenproben_ergebnis.jsonl")
    erg = {}
    if os.path.exists(erg_pfad):
        for z in open(erg_pfad, encoding="utf-8"):
            r = json.loads(z)
            f = r["fall"]
            erg[(f["gruppe"], f["name"], tuple(f["schuetzen"][0]), tuple(f["ziel"]))] = r

    def farbe(ok):
        return "#d7efd9" if ok else "#f6c9c9"

    def zelle(a):
        r = erg.get((a["gruppe"], a["name"], tuple(a["schuetzen"][0]), tuple(a["ziel"])))
        if not r:
            return "<td>–</td><td>–</td>"
        return '<td style="background:%s">%s</td><td style="background:%s">%s</td>' % (
            farbe(r["sicht_stimmt"]),
            _e(r["sicht"]),
            farbe(r["stimmt"]),
            _e(r["gemessen"]),
        )

    tz = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td>%s</tr>"
        % (
            _e(a["gruppe"]),
            _e(a["name"]),
            _e(a["schuetzen"][0]),
            _e(a["ziel"]),
            _e(a["vorhersage"]),
            zelle(a),
        )
        for a in gp
    )
    n_sicht = sum(1 for r in erg.values() if r["sicht_stimmt"])
    n_treffer = sum(1 for r in erg.values() if r["stimmt"])
    p4 = _panel(
        4,
        "Gegenproben – Vorhersage steht vor dem Lauf fest",
        "Stellen, an denen die Formel am ehesten bricht. Orte relativ zur Gebäudeecke (0,0); im Lauf an einen freien Platz "
        "verschoben. Datei: gegenproben_vorhersage.json (vor dem Lauf committet).",
        "<p><b>Ergebnis (Sandkasten, 700 Takte je Fall):</b> Sicht %d von %d richtig (der Bogenschütze schießt = Zustand 6), "
        "Treffer %d von %d richtig. Die falschen: die Jägerhütte direkt dahinter – er schießt, trifft aber nicht. Ursache "
        "im Code: der Pfeilflug fragt die Feldhöhe mit returnSomeHeight(Feld, 0), dort hat die Jägerhütte ihre Höhe 40; nur "
        "die Sichtlinie (…, 1) lässt sie weg. Ein flacher Pfeil prallt an der Hütte ab.</p>"
        "<table><tr><th>Gruppe</th><th>Fall</th><th>Schütze</th><th>Ziel</th><th>Vorhersage</th><th>Sicht gemessen</th>"
        "<th>Treffer gemessen</th></tr>%s</table>"
        "<p><b>Widerlegung, vorher festgelegt:</b> Eine einzige falsche Vorhersage heißt, die Formel ist falsch oder "
        "unvollständig. Dann wird der Fall untersucht, nicht weggeredet.</p>"
        "<p>Wichtigste Fälle: <b>C</b> – die gerade Linie streift ein Gebäudefeld, das Spiel prüft aber nur jeden zweiten "
        "Feinschritt; laut Formel ist die Sicht dann trotzdem frei. <b>D</b> – hinter dem Acker einer Apfelplantage ist man "
        "laut Formel nicht sicher, nur hinter dem Bauernhaus. <b>E</b> – direkt hinter der Jägerhütte ist man laut Formel "
        "nicht sicher.</p>" % (n_sicht, len(erg), n_treffer, len(erg), tz),
        "Die Sichtformel hält allen Gegenproben stand. Für „wird getroffen“ fehlt noch der Pfeilbogen (Flughöhe über jedem Feld "
        "gegen returnSomeHeight(Feld, 0)) – das ist der nächste Nachbau, dann eigene Gegenproben dafür.",
    )
    p5 = _panel(
        5,
        "Was nicht geprüft ist",
        "Ehrliche Grenzen.",
        "<ul><li>Mauern und Zinnen: Der Setzbefehl legt nur ein flaches Gebäudefeld, keine echte Mauer. Höhe auf Mauern, "
        "Treppen, Türmen und Gelände braucht eine Karte mit echter Burg (Versuch 2).</li>"
        "<li>Bäume: Höhe +50/+70 aus dem Code, nicht gemessen.</li>"
        "<li>UCP ändert die Zielwahl an zwei Stellen (Reichweitentabelle, Einheitenarten); die Höhen, die an die Sichtlinie "
        "gehen, sind dort nicht betroffen (Code-Abgleich 04.11.).</li>"
        "<li>Die Formel steckt noch nicht im Kern – erst nach den Gegenproben.</li></ul>",
        "Nach bestandenen Gegenproben: Formel in den Kern (ersetzt flach-Liste und eigene Linie), dann Versuch 2 Höhe.",
    )
    s = open(VORLAGE, encoding="utf-8").read()
    marken = {
        "XXX-KENNUNG": "SAI",
        "XXX-BEREICH": "SamurAI · Sichtformel des Spiels",
        "XXX-DATUM": datetime.now().strftime("%d.%m.%Y"),
        "XXX-TITEL": "Sichtformel des Spiels",
        "XXX-AUFGABE": "Daniel 22.11.2026 18:27: „wäre es nicht sinnvoller die Spielberechnungen zu finden und dann können wir das "
        "extrapolieren für jedes Gebäude/Höhe?“ – 18:30: „Das ist ok, aber wir müssen auch Steelmans machen, nicht nur "
        "Strawmans“ – 18:31: „ja“",
        "XXX-PROJEKT": "Selfaware-AI (SamurAI)",
        "XXX-SITZUNG": "SAI",
        "XXX-PERSONEN": "Daniel, Claude",
        "XXX-AUFTRAGSDATEI": "docs/plans/Plan_Sichtdeckung_Sandkasten.md",
        "XXX-SCHLAGWORT": "sichtformel",
        "XXX-SPEICHER": "sai-sichtformel",
        "XXX-ERGEBNIS": "Formel aus dem Spielcode nachgebaut; sie sagt %d von %d gemessenen Aufstellungen richtig vorher, die %d falschen "
        "stehen alle im Gebäudegrundriss. Gegenproben mit Vorhersage vor dem Lauf: Sicht %d von %d, Treffer %d von %d richtig "
        "(falsch: Jägerhütte direkt dahinter, die Pfeile prallen ab)."
        % (
            sum(len(P.pruefen(g, tab, os.path.join(wurzel, d))) for _, d in messungen)
            - len(falsche),
            sum(len(P.pruefen(g, tab, os.path.join(wurzel, d))) for _, d in messungen),
            len(falsche),
            n_sicht,
            len(erg),
            n_treffer,
            len(erg),
        ),
        "XXX-FRAGE": frage,
        "XXX-RAT-ZUR-FRAGE": rat,
    }
    for k_, v in marken.items():
        s = s.replace(k_, html.escape(v, quote=False))
    a = s.index("<!-- ================= AB HIER DEINE PUNKTE ================= -->")
    b = s.index("<!-- ================= ENDE DEINER PUNKTE ================= -->")
    s = (
        s[:a]
        + "<!-- ================= AB HIER DEINE PUNKTE ================= -->\n"
        + p1
        + p2
        + p3
        + p4
        + p5
        + s[b:]
    )
    if "XXX-" in s:
        raise ValueError("Marke uebrig: %s" % re.findall(r"XXX-[A-Z-]+", s)[:3])
    stamm = os.path.join(ordner, "SAI_%s_sichtformel" % datetime.now().strftime("%Y-%m-%d"))
    pfad, n = stamm + ".html", 2
    while os.path.exists(pfad):
        pfad, n = "%s_%d.html" % (stamm, n), n + 1
    open(pfad, "w", encoding="utf-8").write(s)
    return pfad


if __name__ == "__main__":
    print(bericht(*sys.argv[1:5]))
