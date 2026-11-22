# Plan: jede Einheit gesteuert, jede Entscheidung dynamisch, keine Sperren

Auftrag: Daniel 22.11.2026 16:05 („erkläre mir warum sie gesperrt bleiben und warum sie nicht dynamisch beim zurück zum sicheren ort gehen
jeden takt neu berechnen ob es sich noch lohnt … Eigentlich sollte es niemals eine sperre geben für einheiten“) und 16:07 („Und warum haben
sie keine eigene Steuerung? Ich habe gesagt literally jeder einheit soll eine haben und es gibt gemeinsame module und getrennt pro einheit.
Oder ein gegner kommt dazu (oder ein gegner geht weg) - ODER unterstützung kommt dazu egal ob auf unserer oder der Seite des gegners.
Kombiniere das alles“).

## Schritte (Reihenfolge)

1. **Neu rechnen, sobald sich die Lage ändert** (Kern 113, gebaut 22.11.: eigene Unterstützung in der Signatur, geteiltes Feuer am Stand): Die Gruppe rechnet neu, wenn ein feindlicher Kämpfer in die Nähe ihrer
   Mitglieder oder ihres Ziels kommt oder sie verlässt, und ebenso, wenn eigene Unterstützung dazukommt oder weggeht. Gezählt wird, wer in
   der Nähe ist (Menge der Nummern), nicht jede Bewegung - sonst rechnet sie jeden Takt neu.
   Messung: Test - ein Gegner kommt in die Nähe → neuer Plan; ein eigener Kämpfer kommt dazu → neuer Plan; niemand ändert sich → kein Plan.
2. **Keine Sperre, kein fester Rückzug** (Kern 112, gebaut 22.11.: Zielsperre weg, Verteilen bei Lageänderung; fester Rückzug nach dem Aufgeben bleibt noch - die Einheiten sind aber sofort frei und werden im selben Takt neu verteilt): Die Zielsperre des Verteilers (Kern 88/97, 500 Takte) fällt weg. Gibt eine Truppe auf,
   verteilt der Kern ihre Mitglieder im selben Takt neu, von ihrem Standort aus; lohnt sich nichts, laufen sie zum sicheren Ort - und
   bei jeder Lageänderung (Schritt 1) wird wieder gerechnet. Der Verteiler läuft bei jeder Änderung der freien Einheiten oder der Lage,
   nicht mehr nur alle neu_nach Takte.
   Messung: Test - aufgegebenes Ziel ist sofort wieder wählbar, wenn es sich vom neuen Standort lohnt; Gegenprobe mit Sperre rot.
   Risiko: Hin und Her (Lauf Kern 96: Ziele 21/24/59 im Kreis). Es wird im Fehler-Auge sichtbar (Truppen-Tabelle); Gegenmittel ist dann
   dieselbe Rechnung auf beiden Seiten, nicht eine Sperre.
3. **Eigene Steuerung für Bogenschützen und berittene Bogenschützen** (Kern 114+): gemeinsame Module (Gruppe, Plan, Wege, Gefahr, Halt)
   bleiben, dazu je Art ein eigener Teil: Fernkämpfer stehen in eigener Reichweite, aber außerhalb feindlicher Schützen- und
   Nahkampfreichweite, beschießen Einheiten (Arbeiter zuerst nach Wert) und weichen Nahkämpfern aus, bevor sie getroffen werden.
   Erst nach Schritt 1 und 2, mit eigenem Abschnitt hier, bevor gebaut wird.

## Was nicht angefasst wird
Fairness (nur Sichtbares), Halt bei Tod/Schaden, Fehler-Auge.
