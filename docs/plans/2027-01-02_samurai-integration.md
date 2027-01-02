# SamurAI-Integration der Pakete vom 02.01.2027

Vergleichsstände sind `3fa8d9ed` für Paket 2, `a1caeab7` für Paket 3, `4ccb5152` für Paket 4 und `468b43e7` für den Testlauf bis Paket 6. Die Pakete bauen aufeinander auf. Erst die Änderungen an den Spielbefehlen und der Sicht übernehmen, dann die Kartenberechnung bei unverändertem Verhalten vergleichen. Anschließend die Spielregeln und die Kampfteile einzeln prüfen.

Die drei Prüfaufträge laufen offline in getrennten Arbeitszweigen. Jeder Bericht nennt den geprüften Commit, den reproduzierbaren Test und die offenen Punkte. Die [Abnahme von #420](../ABNAHME.md) verlangt weiterhin Belege für die beobachtete Wirkung im Spiel.

## Neon · Paket 2

Prüfe `3fa8d9ed` gegen den aktuellen Viewer-Arbeitszweig. Kläre die vier beim bisherigen Vergleich gemeldeten Dateikonflikte. Teste drei Gegenbeispiele: Ein Ziel wurde inzwischen ersetzt, ein Spielstand ist erst halb geschrieben und ein versteckter Meuchelmörder ist für keinen eigenen oder verbündeten Soldaten sichtbar. Liefere den Änderungsvorschlag und die Testergebnisse auf einem eigenen Zweig.

## Opus · Paket 3

Prüfe `a1caeab7` mit einem leeren und einem gefüllten Sichtcache. Bei vielen erstmals sichtbaren Schützen hat der beschleunigte Pfad im Saladin-Nachspiel mehr Verluste und eine andere Angriffsentscheidung errechnet. Vergleiche Sichtlinien, Wege und Entscheidungen gegen den Python-Pfad. Prüfe auch, ob die DLL zur Architektur des Python-Prozesses passt und ein Rückfall auf Python sichtbar gemeldet wird. Miss anschließend die Laufzeit bei gleichen Ergebnissen.

## Astra 6.3 · Fehlgeschlagene Pakettests

Untersuche die 14 lokal fehlgeschlagenen Tests auf `468b43e7`. Sechs scheiterten an einer abweichenden Fassung von Green Haven. Prüfe diese Fälle mit der vorgesehenen Kartenfassung und erhalte die Kartenprüfung. Reproduziere die übrigen acht Fehler einzeln und finde je Fehler den ersten betroffenen Paketstand. Beginne mit den Ascension-Startfällen, der Kampftabelle und den Eisenpreisen. Liefere je Fall den Testnamen, die Ursache und den Nachweis der Korrektur oder den offenen Punkt.
