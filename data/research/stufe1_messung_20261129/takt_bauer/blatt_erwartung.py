# -*- coding: utf-8 -*-
"""Builds the sheet content (JSON for sheet_from_template) for the Takt-Bauer expectation from erwartung.txt - every number in the
sheet comes from this file or from the measured runs named here, none is typed by hand (Zahlen-Riegel, Daniel 30.11.2026)."""

import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MEASURED = {"plan20.json": 614, "plan40.json": 768}   # source: runs farmzahl/lauf20 + lauf40 (29.11.2026 23:2x, finalFoodProduced)
rows = [json.loads(z) for z in io.open(os.path.join(HERE, "erwartung.txt"), encoding="utf-8") if z.strip().startswith("{")]
date = subprocess.run(["date", "+%d.%m.%Y %H:%M"], capture_output=True, text=True).stdout.strip()

table = ["<table><tr><th>Plan</th><th>Farmen / Hütten</th><th>Modell je Takt (neu)</th><th>altes Modell (Monatshalte)</th>"
         "<th>gemessen mit altem Weg</th><th>Erwartung (abgeleitet)</th><th>Hütten stehen ab Takt</th></tr>"]
best = None
for r in rows:
    m = MEASURED[r["plan"]]
    exp = round(r["model_tick"] * m / r["model_month_old"])
    r["exp"] = exp
    if best is None or exp > best["exp"]:
        best = r
    table.append("<tr><td>%s</td><td>%d / %d</td><td>%d</td><td>%d</td><td>%d</td><td><b>~%d</b></td><td>%s</td></tr>" % (
        r["plan"].replace(".json", "_takt"), r["farms"], r["huts"], r["model_tick"], r["model_month_old"], m, exp,
        ", ".join(str(t) for t in r["hut_ticks"])))
table.append("</table>")

doc = {
    "out": "~/Documents/DD-Berichte/SAI/SAI_2026-11-30_erwartung-takt-bauer.html",
    "kennung": "SAI", "bereich": "SamurAI", "datum": date,
    "titel": "Takt-Bauer gebaut – Erwartung für den ersten Lauf",
    "aufgabe": "Daniel 30.11. ~18:04 „bitte so bauen“, 18:11 „Ja, in den Kern“; davor: „nicht einfach läufe anfangen ohne mir zu zeigen welche erwartung du hast“.",
    "speicher": "sai-erwartung-takt-bauer-2026-11-30",
    "ergebnis": "Takt-Bauer im Kern gebaut (Fassung 182), Tests grün mit Gegenproben, Modell entscheidet je Takt wie der Kern. Im Spiel ist er noch nicht gelaufen.",
    "projekt": "Selfaware-AI #367", "sitzung": "SAI", "personen": "dfl",
    "auftragsdatei": "docs/plans/Plan_Takt_Bauer.md (Arbeitsdatei, Abschnitt „Built“)",
    "schlagwort": "nahrung",
    "frage": {
        "text": "Darf ich genau einen Lauf starten: %s mit dem Takt-Bauer im Kern (Fassung 182), Karte „SAI Gruen 10 Farmen“, Burgenbau, zwei Spieljahre, nur am Ende angehalten?" % best["plan"].replace(".json", "_takt"),
        "rat": "Ja, diesen einen – er hat die höchste Erwartung, und der erste Lauf zeigt zugleich, ob der Kern im Spiel wirklich baut, kauft und verkauft."},
    "punkte": [
        {"titel": "Was jetzt im Kern steckt",
         "hint": "crates/samurai-kern/src/bauen.rs, Fassung 182; liegt als samurai_kern_182.dll im Modulordner, noch nicht geladen.",
         "html": "<ul><li>Liest <b>in jedem Takt</b>: Holz, Gold, Äpfel, Leute, Wohnplätze, Beliebtheit, Zuzugs-Uhr, eigene Gebäude.</li><li>Baut den nächsten Eintrag des Plans im <b>ersten Takt, in dem er bezahlbar ist</b>; fehlt Holz, kauft er es mit Gold (nur mit Markt) und baut im Takt danach.</li><li>Klickt einen abgelehnten Bau im nächsten Takt nach, bis er steht.</li><li>Hütten sind eigene Einträge – gebaut, sobald ihr Holz da ist.</li><li>Verkauft in jedem Takt einen Klick Äpfel, solange danach noch genug für zwei Wochen bleibt – für die Leute, die da sind, und für die, die in der Zeit noch kommen können. Auch nach dem letzten Bau verkauft er weiter, damit der Kornspeicher nicht volläuft.</li><li>Schreibt alles in <code>kern_bauen.txt</code> mit: Bau, steht, abgelehnt, Kauf, Verkauf, jeder neue Bauer, jeder Takt, in dem ein Bauer auf ein Haus wartet, Leute ohne Arbeit, Beliebtheit.</li></ul>",
         "rat": "So lassen; die Mitschrift zeigt im ersten Lauf jede Stelle, an der Takte verloren gehen."},
        {"titel": "Geprüft ohne Spiel",
         "hint": "Belege: data/research/stufe1_messung_20261129/takt_bauer/gegenprobe_bauen_rs.txt und build_182.txt.",
         "html": "<ul><li>Takt-Bauer: 18 Tests grün. Fünf Regeln absichtlich gebrochen (Nachklicken, Reserve, Wächter, Markt-Prüfung, Takt ab) – jedes Mal wurde der passende Test rot, danach wieder alles grün.</li><li>Ganzer Kern: 241 Tests grün, 0 rot.</li><li>Lauf-Skript und Modell: 29 Tests grün; die Liste der erlaubten Gebäude ist zwischen Python und Kern verkettet (ändert man sie an einer Stelle, wird der Test rot).</li><li>Im laufenden Spiel gelesen: Baukosten-Tabelle und Preisliste (passen zu den Messungen vom 29.11.), Wohnplätze 10 bei 0 Hütten. Eingetragen im Wissensstand 13ae (VillageStudio, gepusht).</li></ul>",
         "rat": "Reicht für einen ersten Lauf; ob die Befehle aus dem Kern im Spiel wirken, zeigt erst der Lauf."},
        {"titel": "Zwei Fehler, die ich vor dem Lauf selbst gefunden habe",
         "hint": "Selbstprüfung 18:23; behoben in Kern und Modell, je mit Test.",
         "html": "<ol><li>Die Reserve zählte nur die Leute, die schon da sind: Die 20 Start-Äpfel wären verkauft worden, bevor der erste Bauer kommt. Jetzt zählt sie auch, wer in zwei Wochen noch kommen kann (höchstens einer je 200 Takte, nie über die Wohnplätze).</li><li>Nach dem letzten Bau hörte der Takt-Bauer ganz auf, auch mit dem Verkaufen. Jetzt verkauft er weiter.</li></ol>",
         "rat": "Behoben; beide Fälle haben jetzt einen Test."},
        {"titel": "Erwartung je Plan",
         "hint": "Modell: food_economy.simulate_takt (Pflücken 110, Gehen 16 Takte je Feld, Stand 29.11.). Hüttenplätze: je Hütte der Platz mit dem meisten erwarteten Essen (takt_erwartung.py, deine Regel „nimm die mit den meisten erwartbaren Äpfeln“).",
         "html": "".join(table) + "<p><b>Wie die Erwartung entsteht:</b> Das alte Modell lag beim alten Weg zu hoch (gemessen gegen Modell). Ich nehme an, dass das neue Modell im selben Verhältnis zu hoch liegt, und rechne es herunter. Das ist abgeleitet, nicht gemessen. Die Lücke selbst ist weiter offen (erste Ernte kommt im Spiel später).</p>",
         "rat": "Den Plan mit der höchsten Erwartung zuerst spielen."},
        {"titel": "Woran ich im Lauf erkenne, ob es stimmt – und wann ich abbreche",
         "hint": "Lesen nach dem Lauf aus kern_bauen.txt und der Lauf-Mitschrift.",
         "html": "<ul><li><b>Kern geladen:</b> Antwort enthält Fassung 182 – sonst bricht das Skript vor dem Lauf ab.</li><li><b>Kern baut:</b> In der Mitschrift stehen „bau“- und „steht“-Zeilen; 0 „fehler“- und 0 „halt“-Zeilen.</li><li><b>Beliebtheit bleibt 100:</b> keine „beliebt“-Zeile unter 10000. Fällt sie, ist meine Reserve-Regel falsch – das melde ich als Erstes.</li><li><b>Zwei Jahre:</b> Das Skript hält bei Takt Start + 19.200 (gemessen 29.11.) und vergleicht das Jahr.</li><li>Erwartung siehe Punkt 4; ein Ergebnis weit darunter erkläre ich aus der Mitschrift, bevor ich etwas ändere.</li></ul>",
         "rat": "So prüfen; der Lauf hält nur am Ende, darum gibt es kein Abbrechen mittendrin."},
        {"titel": "Was offen ist",
         "hint": "",
         "html": "<ul><li>Der <b>Prüfer</b> (zweite Meinung vor dem Bericht) konnte nicht starten: Es liefen schon fünf Helfer, mehr erlaubt die Regel nicht. Ich habe selbst geprüft und dabei die zwei Fehler in Punkt 3 gefunden.</li><li>Ob Hütten im Takt 0 – wie Farmen – kein Holz kosten, ist nicht gemessen; das Modell nimmt es an. Der Lauf zeigt es (Holz im Lager).</li><li>Ob Kauf und Bau im selben Takt gingen, ist nicht gemessen; darum baut der Kern einen Takt nach dem Kauf.</li><li>Der alte Weg (Python kauft und baut an Monatshalten) bleibt, bis der Kern im Lauf belegt baut; dann räume ich ihn weg.</li><li>Nichts ist committet (SamurAI nur auf deinen Befehl).</li></ul>",
         "rat": "Nach dem Lauf: Prüfer erneut starten, alten Weg wegräumen, wenn der Kern belegt baut."},
    ]}
out = os.path.join(HERE, "..", "..", "sheets", "2026-11-30_erwartung-takt-bauer.json")
io.open(out, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False, indent=1))
print(out, "best:", best["plan"], best["exp"])
