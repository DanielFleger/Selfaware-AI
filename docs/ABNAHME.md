# Abnahme und Übergabe

Der Auftrag bestimmt die Abnahme. Ein Kontextwechsel ändert weder Vorgaben noch Belege.
Jedes Issue mit Umsetzungsauftrag hat seine eigenen Prüfpunkte. Das Issue bleibt die Aufgabenliste.
Vertrauliche Belege bleiben in der lokalen Übergabe.

## Vor der Arbeit

- Jede entscheidende Vorgabe als beobachtbares Soll festhalten. Zusammengehörige Prüfpunkte bilden Etappen.
  Das Soll liegt vor der Prüfung in `docs/backlog/abnahme/<Issue>.json` auf `main`. Änderungen am Soll mit
  dem Auftraggeber klären und in Git nachvollziehbar halten.
- Festlegen, welcher Befund die Vorgabe tatsächlich prüft. Bei Verhalten im Spiel die Aufstellung, den geprüften
  Commit und die Bedingungen für Erfolg und Fehlschlag festhalten. Für eine laufende Partie gelten die bestehenden
  Freigaben. Bei einem deutlichen Fehlverlauf sofort berichten und eine Pause zur Auswertung vorschlagen, wenn
  diese noch keine Freigabe hat.

## Nach der Arbeit und bei der Übergabe

- Jede Soll-Zeile erhält Status, Befund und Beleg. **Bestanden** verlangt einen Nachweis genau für diese Vorgabe.
  **Verfehlt** bedeutet, dass die Prüfung eine Abweichung gezeigt hat. **Offen** bedeutet, dass ein Nachweis fehlt.
- Tests belegen das Verhalten, das sie ausführen. Für eine Spielsituation zählt ihre beobachtete Wirkung.
  Ein angenommener Befehl und ein errichtetes Gebäude sind Zwischenschritte. Ein Sieg erfüllt keine verfehlte
  Etappe. Frühere Tests eines anderen Commits werden für den aktuellen Stand nicht als Beleg übernommen.
- Im Bericht kommen verfehlte und offene Vorgaben zuerst. Anschließend folgen die belegten Erfolge. Beobachtung
  und Erklärung bleiben getrennt. Eine vermutete Ursache wird als Vermutung gekennzeichnet.
- Die nächste Sitzung liest Soll, geprüften Commit und Belege vor dem Weiterarbeiten. Eine Untersuchung kann
  mit einem belegten Fehlschlag abgeschlossen sein. Die verfehlte Umsetzung bleibt offen.

## Technische Sperre im Backlog

`backlog stand <Issue> gebaut` prüft das Soll aus dem eingecheckten lokalen `main` und verlangt `--commit`
und `--abnahme <Datei>`. Erst nach vollständiger Abnahme kommentiert und schließt dieser Befehl das Issue.
Auch Codex und Claude nutzen für einen Abschluss diesen Befehl. Die Sperre gilt für dieses Werkzeug.
Die direkte GitHub-Oberfläche hat eine eigene Schließfunktion.

1. `uv run selfaware run backlog abnahme-soll 420` gibt das aktuelle Soll und dessen Git-Blob aus.
2. Die lokale Ergebnisdatei enthält `issue`, `soll_blob`, den vollen geprüften `commit` und `etappen`.
   Die Etappen und ihre Prüfpunkt-IDs entsprechen exakt dem Soll. Jeder Prüfpunkt enthält `status`, `befund`
   und `beleg`. Wo das Soll ein `minimum` vorgibt, enthält die Ergebnisdatei außerdem einen numerischen
   `messwert` in der im Soll angegebenen Einheit. Status sind `bestanden`, `verfehlt` und `offen`.
3. `uv run selfaware run backlog abnahme-pruefen 420 --commit <Commit> --abnahme <Datei>` prüft ohne GitHub.
   Der Abschlussbefehl verwendet dieselbe Prüfung. Freitext wie eine Siegesmeldung ersetzt keinen Prüfpunkt.
   Issue, Sollfassung und Commit müssen übereinstimmen. Fehlende oder überzählige IDs, fehlende Belege und nicht
   erreichte Grenzwerte sperren den Abschluss. Die inhaltliche Aussage des Belegs prüft weiterhin eine Person
   oder eine Prüfung am Original.

## Etappen der SamurAI-Strategie (#420)

Das [Soll für #420](backlog/abnahme/420.json) beginnt mit Einheitenstatus und Wegvergleich. Erst danach
zählen dynamische Wege, wirksamer Einsatz und der Nachweis, dass mindestens 90 Prozent der Verluste aus
dem Vergleichslauf bei mindestens gleichwertiger Wirkung vermieden werden. Anschließend werden die
verbleibenden Fälle untersucht. Die Wirtschaft wird separat an frühem Wachstum, durchgängigen
Produktionsketten und dauerhaft mindestens +8 Beliebtheit durch Bier gemessen. Die beiden Grenzwerte
stammen aus dem Auftrag für die Abnahme nach der Saladin-Probe.

Gegenprobe aus der Saladin-Partie. Der Gegner fiel in Takt 41.335. Das vorgesehene Heer rückte bis dahin
keinmal aus. Die erste Schenke stand bei Takt 13.214, aber der dauerhafte Bierbonus von +8 ist damit
offen. Im letzten Sturm gingen 97 von 179 Meuchelmördern verloren. Die Vorlage fragt deshalb nach der
tatsächlichen Wirkung der Ketten, den Einzelnachweisen und den Alternativen zum gemessenen Einsatz.
