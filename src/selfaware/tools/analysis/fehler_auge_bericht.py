"""Report sheet of the Fehler-Auge (fehler_auge.py) - built from the portal template BERICHT-VORLAGE.html, one sheet per game.

The numbers come from fehler_auge.auswerten; this file only lays them out. Template and its markers: dd-portal-2026
tools/master/vorlage/ANLEITUNG.md. Without the template (other machine) the sheet is not written and the call says so.
"""

import html
import os
import re
from datetime import datetime

from selfaware import workspace

VORLAGE = os.path.expanduser(r"~/Projekte/dd-portal-2026/tools/master/vorlage/BERICHT-VORLAGE.html")
ENUMS = os.path.join(workspace.ROOT, "data", "research", "enums_einheit_gebaeude.txt")
LISTE_STEHT, LISTE_STELLE, LISTE_GRUENDE = (
    40,
    20,
    30,
)  # rows shown in the sheet; the CSV holds every stretch


def _namen():
    """Code names of unit and building types (UT_..., BT_...) from the game's enums."""
    einheit, gebaeude = {}, {}
    if os.path.exists(ENUMS):
        for z in open(ENUMS, encoding="utf-8"):
            m = re.match(r"ENUM (UnitType|BuildingType) (\w+) = (\d+)", z)
            if m:
                (einheit if m.group(1) == "UnitType" else gebaeude)[int(m.group(3))] = m.group(2)
    return einheit, gebaeude


def _e(x):
    return html.escape(str(x))


def _tabelle(kopf, zeilen):
    t = "<table><tr>" + "".join("<th>%s</th>" % _e(k) for k in kopf) + "</tr>"
    for z in zeilen:
        t += "<tr>" + "".join("<td>%s</td>" % _e(x) for x in z) + "</tr>"
    return t + "</table>"


def _panel(nr, titel, hint, inhalt, rat):
    return (
        '<div class="panel" data-punkt="p%d">\n  <h2><span class="nr">%d</span>%s</h2>\n  <p class="hint">%s</p>\n  %s\n'
        '  <p class="rat"><b>Mein Rat:</b> %s</p>\n</div>\n'
    ) % (nr, nr, _e(titel), _e(hint), inhalt, _e(rat))


def bericht(erg, ordner, name, quellen):
    if not os.path.exists(VORLAGE):
        print("Bericht nicht geschrieben: Vorlage fehlt (%s)" % VORLAGE)
        return None
    einheit, gebaeude = _namen()

    def art(t):
        return "%s (%s)" % (t, einheit.get(t, "?"))

    warten = erg["wartezeiten"]
    steht = [w for w in warten if w["sorte"] == "steht"]
    stelle = [w for w in warten if w["sorte"] == "laeuft_auf_der_stelle"]
    schritt = [w for w in warten if w["sorte"] == "laeuft_ein_feld"]
    t = erg["truppen_summe"]

    # 1. distribution per art and kind
    grenzen, vert = erg["verteilung"]
    baender = ["unter %d" % g if g < 10**9 else "ab %d" % grenzen[-2] for g in grenzen]
    zeilen = []
    for (typ, sorte), werte in sorted(vert.items()):
        for b, (n, takte) in zip(baender, werte, strict=False):
            if n:
                zeilen.append((art(typ), sorte.replace("_", " "), b, n, takte))
    p1 = _panel(
        1,
        "Alle Wartezeiten nach Länge (ohne Grenze)",
        "Gemessen aus der Takt-Spur: je eigener Kampfeinheit jede Strecke, in der sie stand oder lief, ohne ihr Feld zu wechseln. "
        "Alle Strecken einzeln: %s" % quellen["csv"],
        "<p>Bis Takt %d: %d Strecken „steht“ (zusammen %d Takte), %d „läuft auf der Stelle“ (%d Takte), %d Schritte „läuft ein "
        "Feld“ (%d Takte) – die Schritte zeigen die normale Zeit je Feld und darüber die Hänger.</p>%s"
        % (
            erg["ende"],
            len(steht),
            sum(w["dauer"] for w in steht),
            len(stelle),
            sum(w["dauer"] for w in stelle),
            len(schritt),
            sum(w["dauer"] for w in schritt),
            _tabelle(["Art", "Sorte", "Länge in Takten", "Anzahl", "Takte zusammen"], zeilen),
        ),
        "Je Art die Länge nennen, ab der Warten ein Fehler ist – dort, wo die Anzahl nach den kurzen Bändern abfällt; bis dahin "
        "zählt jede Wartezeit mit ihrem Grund (Punkt 3).",
    )

    # 2. longest stretches with their reason
    zeilen = [
        (
            w["dauer"],
            art(w["typ"]),
            w["nr"],
            "(%d, %d)" % (w["x"], w["y"]),
            "%d–%d" % (w["von"], w["bis"]),
            w["zustaende"],
            w["grund"][:240],
            w["letzter_befehl"][:90],
        )
        for w in steht[:LISTE_STEHT]
    ]

    def zeile(w):
        return (
            w["dauer"],
            art(w["typ"]),
            w["nr"],
            "(%d, %d)" % (w["x"], w["y"]),
            "%d–%d" % (w["von"], w["bis"]),
            w["zustaende"],
            w["grund"][:240],
            w["letzter_befehl"][:90],
        )

    zeilen2 = [zeile(w) for w in stelle[:LISTE_STELLE]]
    zeilen3 = [zeile(w) for w in schritt[:LISTE_STELLE]]
    kopf = [
        "Takte",
        "Art",
        "Einheit",
        "Ort",
        "von–bis",
        "Zustand",
        "Begründung (Kern)",
        "letzter Befehl",
    ]
    p2 = _panel(
        2,
        "Die längsten Wartezeiten mit Begründung",
        "Begründung = Zeile der Gruppe im Kern-Protokoll beim Beginn der Wartezeit, nach || ihre letzte bis zum Ende; „Kern nennt "
        "keinen Grund“ heißt: die Gruppe schrieb nie eine Zeile.",
        "<h3>Steht</h3>%s<h3>Läuft auf der Stelle</h3>%s<h3>Längste Einzelschritte (läuft ein Feld)</h3>%s"
        % (_tabelle(kopf, zeilen), _tabelle(kopf, zeilen2), _tabelle(kopf, zeilen3)),
        "Die längsten Strecken ohne Kern-Grund zuerst beheben: dort weiß nicht einmal der Kern, warum die Einheit steht.",
    )

    # 3. reasons counted
    zeilen = [
        (art(x["typ"]), x["sorte"].replace("_", " "), x["grund_art"], x["anzahl"], x["takte"])
        for x in erg["warte_arten"][:LISTE_GRUENDE]
    ]
    oben = erg["warte_arten"][0] if erg["warte_arten"] else None
    p3 = _panel(
        3,
        "Warum gewartet wurde – nach Takten",
        "Gleiche Gründe zusammengezählt (Zahlen im Grund ersetzt), gezählt nach der Zeile beim Beginn; „steht“ und „läuft auf der "
        "Stelle“ ohne die Einzelschritte.",
        _tabelle(["Art", "Sorte", "Grund", "Anzahl", "Takte zusammen"], zeilen),
        (
            "Zuerst „%s“ bei %s ansehen – %d Takte in %d Strecken."
            % (oben["grund_art"], art(oben["typ"]), oben["takte"], oben["anzahl"])
        )
        if oben
        else "Keine Wartezeit gemessen – Aufzeichnung prüfen.",
    )

    # 4. troops: what they cost, what they brought
    zeilen = []
    for x in erg["truppen"]:
        zeilen.append(
            (
                "%d–%d" % (x["start"], x["ende"]),
                art(x["art"]),
                "%d (%s)" % (x["ziel"], gebaeude.get(x["ziel_typ"], x["ziel_typ"])),
                x["schutz"],
                x["mitglieder"],
                x["ausgang"],
                "ja" if x["gefallen"] else "nein",
                x["schaden_vorhergesagt"],
                x["verlust_gemessen"],
                x["takte_vorhergesagt"] if x["takte_vorhergesagt"] is not None else "nie",
                x["takte_gemessen"],
                x["tote"],
                int(x["gold_verloren"]),
                x["planwert"] if x["planwert"] is not None else "?",
            )
        )
    p4 = _panel(
        4,
        "Tausch-Bilanz je Truppe",
        "Von „verteilt“ bis „Truppe fertig / gibt auf / aufgelöst“ im Kern-Protokoll; Leben aus der Takt-Spur; Goldpreis und "
        "Planwert aus %s (Planwerte sind gesetzt, kein gemessener Schaden an der Gegnerwirtschaft)."
        % quellen["werte"],
        "<p>%d Truppen: %d Ziele gefallen, %d aufgegeben, %d mit mehr Verlust als vorhergesagt, %d Tote (%d Gold), Planwert der "
        "gefallenen Ziele %d.</p>%s"
        % (
            t["truppen"],
            t["gefallen"],
            t["aufgegeben"],
            t["mehr_verlust_als_vorhergesagt"],
            t["tote"],
            int(t["gold_verloren"]),
            int(t["planwert_gefallen"]),
            _tabelle(
                [
                    "Takte",
                    "Art",
                    "Ziel",
                    "Schützen",
                    "Mitglieder",
                    "Ausgang",
                    "gefallen",
                    "Verlust vorhergesagt",
                    "Verlust gemessen",
                    "Takte vorhergesagt",
                    "Takte gemessen",
                    "Tote",
                    "Gold verloren",
                    "Planwert",
                ],
                zeilen,
            ),
        ),
        "Truppen mit mehr Verlust als vorhergesagt und aufgegebene Truppen nebeneinanderlegen: beide zeigen, wo die Einschätzung "
        "eines guten Tauschs danebenliegt.",
    )

    p5 = _panel(
        5,
        "Quellen und Grenzen dieser Auswertung",
        "Spur %s · Kern %s · Lage %s" % (quellen["spur"], quellen["kern"], quellen["lage"]),
        "<ul><li>Die Spur schreibt nur bei Änderung; ein Zustand gilt bis zur nächsten Zeile derselben Einheit.</li>"
        "<li>Begründungen gibt es nur für Einheiten, die der Kern führt; „nicht vom Kern geführt“ heißt: der Lenker führt sie "
        "(Bogenschützen, Reiter).</li><li>„Kämpft“ = Spiel-Zustand 106 oder 107 oder ein Nahkampfziel; „zielt“ = ein Ziel ohne "
        "Kampfzustand (Schützen) – beides zählt nicht als Warten.</li><li>Rohdaten: %s</li></ul>"
        % _e(quellen["json"]),
        "Diese Grenzen gelten, bis der Lenker für alle Arten Gründe ins Kern-Protokoll schreibt.",
    )

    s = open(VORLAGE, encoding="utf-8").read()
    jetzt = datetime.now().strftime("%d.%m.%Y")
    marken = {
        "XXX-KENNUNG": "SAI",
        "XXX-BEREICH": "SamurAI · Fehler-Auge",
        "XXX-DATUM": jetzt,
        "XXX-TITEL": "Fehler-Auge %s" % name,
        "XXX-AUFGABE": "Daniel 22.11.2026 15:33: „schreib einfach die komplette wartezeit auf ohne besteimmte zahl … Aber dafür ja die "
        "begründungen die stehen sollten“, dazu Tausch-Bilanz und Bericht nach jeder Partie",
        "XXX-PROJEKT": "Selfaware-AI (SamurAI)",
        "XXX-SITZUNG": "SAI",
        "XXX-PERSONEN": "Daniel, Claude",
        "XXX-AUFTRAGSDATEI": "docs/plans/Plan_Fehler_Auge.md",
        "XXX-SCHLAGWORT": "fehler-auge",
        "XXX-SPEICHER": "sai-fehler-auge-%s" % re.sub(r"[^a-z0-9]+", "-", name.lower()),
        "XXX-ERGEBNIS": "%s bis Takt %d: %d Wartezeiten (%d Takte) von %d eigenen Kampfeinheiten, %d Truppen (%d Ziele gefallen, %d "
        "aufgegeben, %d Tote)."
        % (
            name,
            erg["ende"],
            len(warten),
            sum(w["dauer"] for w in warten),
            erg["einheiten"],
            t["truppen"],
            t["gefallen"],
            t["aufgegeben"],
            t["tote"],
        ),
    }
    for k, v in marken.items():
        s = s.replace(k, html.escape(v, quote=False))
    # no open question on this sheet: the question block goes (ANLEITUNG.md: never leave it empty)
    s = re.sub(r'<div class="panel" data-punkt="pfrage">.*?</div>\s*', "", s, count=1, flags=re.S)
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
    stamm = os.path.join(
        ordner, "SAI_%s_fehler_auge_%s" % (datetime.now().strftime("%Y-%m-%d"), name)
    )
    pfad, n = stamm + ".html", 2
    while os.path.exists(
        pfad
    ):  # never overwrite an earlier sheet (Daniel's ampel and notes live in it)
        pfad, n = "%s_%d.html" % (stamm, n), n + 1
    open(pfad, "w", encoding="utf-8").write(s)
    return pfad
