"""Overview sheet: which kern modules every unit type of the game gets (baukasten/arten.py) - Daniel 22.11.2026 16:18 "Du kannst ja gerne
mal eine übersicht machen welche module welche einheiten haben".

Built from the portal template BERICHT-VORLAGE.html like fehler_auge_bericht.py. Every row comes from arten.eigenschaften/module/luecke,
nothing is typed in here. Run: PYTHONPATH=src python -m selfaware.tools.analysis.arten_blatt <ordner>
"""

import html
import json
import os
import re
import sys
from datetime import datetime

from selfaware import workspace
from selfaware.baukasten import arten as A
from selfaware.tools.analysis.fehler_auge_bericht import VORLAGE, _panel


def _e(x):
    return html.escape(str(x))


def _deutsch():
    """German names the game data already carries (spielwerte_gold json, read from the running game)."""
    pfad = os.path.join(workspace.DATA, "spielwerte_gold_20261117.json")
    return {int(k): v for k, v in json.load(open(pfad, encoding="utf-8")).get("namen", {}).items()}


def bericht(ordner, frage=None, rat=None):
    if not os.path.exists(VORLAGE):
        print("Blatt nicht geschrieben: Vorlage fehlt (%s)" % VORLAGE)
        return None
    de = _deutsch()
    namen = A.alle()
    arten = [t for t in sorted(namen) if A.eigenschaften(t)["kaempfer"] or A.module(t)]
    alle_module = (
        [m for m, _ in A.GEMEINSAM]
        + [m for m, _ in A.NAHKAMPF_MODULE]
        + [m for m, _ in A.FERNKAMPF_MODULE]
    )
    sonder = []
    for t in arten:
        for m, _ in A.module(t):
            if m not in alle_module and m not in sonder:
                sonder.append(m)
    spalten = alle_module + sonder
    quelle = dict(A.GEMEINSAM + A.NAHKAMPF_MODULE + A.FERNKAMPF_MODULE)
    for t in arten:
        quelle.update(dict(A.module(t)))

    def art_text(t):
        return "%s (%s, %d)" % (de[t], namen[t], t) if t in de else "%s, %d" % (namen[t], t)

    # 1. Tabelle Art x Modul
    kopf = (
        "<tr><th>Art</th><th>Kern führt sie</th>"
        + "".join(
            '<th title="%s">%d</th>' % (_e("%s (%s)" % (m, quelle.get(m, ""))), i + 1)
            for i, m in enumerate(spalten)
        )
        + "</tr>"
    )
    zeilen = ""
    for t in arten:
        hat = {m for m, _ in A.module(t)}
        grund = A.luecke(t)
        zeilen += "<tr><td>%s</td><td>%s</td>%s</tr>" % (
            _e(art_text(t)),
            _e("ja" if not grund else "nein - " + grund),
            "".join("<td>%s</td>" % ("✓" if m in hat else "") for m in spalten),
        )
    legende = (
        "<ol>"
        + "".join("<li>%s <i>(%s)</i></li>" % (_e(m), _e(quelle.get(m, ""))) for m in spalten)
        + "</ol>"
    )
    gruppe = A.gruppe_arten()
    p1 = _panel(
        1,
        "Welche Art hat welche Module",
        "Jede Einheitenart des Spiels, die ein Spieler befehlen kann. Spaltennummern unten "
        "erklärt; ✓ = die Art hat das Modul im Kern.",
        "<table>%s%s</table>%s" % (kopf, zeilen, legende),
        "Kommt eine neue Art dazu (etwa Mönche), braucht sie keinen Code: der Steckbrief gibt ihr die Module.",
    )

    # 2. Eigenschaften je Art mit Quelle
    kopf2 = "<tr><th>Art</th><th>Nahkampf</th><th>Fernkampf (Felder)</th><th>Belagerung</th><th>Sonderregel</th><th>Gold</th><th>Tempo (Takte je Feld)</th></tr>"
    z2 = ""
    for t in arten:
        e = A.eigenschaften(t)
        sr = ", ".join(
            x
            for x, an in (
                ("zündet an", e["zuender"]),
                ("unsichtbar", e["unsichtbar"]),
                ("läuft mit Art %s" % e["mit_in"], e["mit_in"] is not None),
                ("Lord", e["lord"]),
            )
            if an
        )
        sr = ", ".join(x for x in [sr] + [z for z, _ in A.zusatz(t, e)] if x)
        z2 += (
            "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
            % (
                _e(art_text(t)),
                "ja" if e["nah"] else "",
                _e(e["fern"] or ""),
                "ja" if e["belagerung"] else "",
                _e(sr),
                _e(e["gold"] if e["gold"] is not None else "nicht gemessen"),
                _e(
                    "%.2f%s"
                    % (e["tempo"], "" if e["tempo_gemessen"] else " (Ersatz, nicht gemessen)")
                ),
            )
        )
    p2 = _panel(
        2,
        "Woher jede Eigenschaft kommt",
        "Nahkampf = befehlbar, ohne gemessene Schussweite, keine Belagerung, nicht der Lord. "
        "Fernkampf = gemessene Erfassen-Reichweite (spielwerte.ERFASSEN_FERN). Belagerung = Name UT_S_* oder Leiter/Ingenieur/"
        "Tunnelgräber. Sonderregeln aus gruppenplan (ZUENDER, UNSICHTBAR, MIT).",
        "<table>%s%s</table>" % (kopf2, z2),
        "Fehlende Goldpreise (Mönch) heißen: ein getöteter Mönch zählt für den Gegner als Beute 0 - messen, wenn Mönche dran sind.",
    )

    # 3. Test mit Dummy-Art
    p3 = _panel(
        3,
        "Dummy-Einheit: bekommt ihre Module von selbst",
        "Belegt mit Tests ohne Spiel.",
        "<ul><li><b>tests/test_arten.py</b>: eine erfundene Art 99 (UT_E_DUMMY) bekommt als befehlbare Art ohne Schussweite die "
        "Nahkampf-Module; gibt man ihr eine Schussweite von 30 Feldern, hat sie stattdessen den Fernkampf-Teil und ihre Werte-Datei "
        "die Zeile „fern 30“ - ohne eine Zeile Code für Art 99. Der Mönch (37) bekommt die Nahkampf-Module.</li>"
        "<li><b>Kern-Test kern117</b>: die Art 99 mit „fern 40“ wählt im Kern einen Arbeiter (Wert 50) vor einem Bogenschützen "
        "(Wert 10), stellt sich in eigene Reichweite außerhalb der feindlichen Bogengefahr (45 Felder) und weicht erzwungen aus, "
        "sobald ein Speerträger 5 Felder heran ist. Gegenprobe (Fernkampf-Zweig aus): rot.</li></ul>",
        "Im Spiel ist das noch nicht gesehen - erst der nächste Lauf zeigt es.",
    )

    p4 = _panel(
        4,
        "Was der Kern jetzt führt",
        "Vorher fest: Speerträger (24) und Assassinen (73), Sklaven (71) laufen mit den Speerträgern.",
        "<p>Jetzt aus dem Steckbrief: %s.</p><p>Vorstoß und Reiter-Raid geben eine Art ab, sobald der Kern sie führt.</p>"
        % _e(", ".join(art_text(t) for t in gruppe)),
        "Lücken: Belagerung und Werkzeug (Leiter, Ingenieur, Tunnelgräber, Katapult …) haben noch keinen eigenen Teil.",
    )

    s = open(VORLAGE, encoding="utf-8").read()
    jetzt = datetime.now().strftime("%d.%m.%Y")
    marken = {
        "XXX-KENNUNG": "SAI",
        "XXX-BEREICH": "SamurAI · Module je Einheitenart",
        "XXX-DATUM": jetzt,
        "XXX-TITEL": "Module je Einheitenart",
        "XXX-AUFGABE": "Daniel 22.11.2026 16:18: „mit alle meine ich nicht alle die jetzt gerade genutzt werden sondern auch alle "
        "einheiten die noch nicht genutzt werden. Du kannst ja gerne mal eine übersicht machen welche module welche "
        "einheiten haben und dann eine dummy-test einheit aufstellen welche module diese automatisch bekommt“",
        "XXX-PROJEKT": "Selfaware-AI (SamurAI)",
        "XXX-SITZUNG": "SAI",
        "XXX-PERSONEN": "Daniel, Claude",
        "XXX-AUFTRAGSDATEI": "docs/plans/Plan_Jede_Einheit_Dynamisch.md",
        "XXX-SCHLAGWORT": "module-je-art",
        "XXX-SPEICHER": "sai-module-je-art",
        "XXX-ERGEBNIS": "%d befehlbare Arten im Blatt; der Kern führt %d davon mit eigenen Modulen (vorher 2), %d sind als Lücke mit Grund "
        "benannt. Eine neue Art bekommt ihre Module aus ihren Eigenschaften."
        % (len(arten), len(gruppe), sum(1 for t in arten if A.luecke(t))),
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
    stamm = os.path.join(ordner, "SAI_%s_module_je_art" % datetime.now().strftime("%Y-%m-%d"))
    pfad, n = stamm + ".html", 2
    while os.path.exists(pfad):  # never overwrite an earlier sheet
        pfad, n = "%s_%d.html" % (stamm, n), n + 1
    open(pfad, "w", encoding="utf-8").write(s)
    return pfad


if __name__ == "__main__":
    print(bericht(sys.argv[1], *(sys.argv[2:4] if len(sys.argv) > 3 else ())))
