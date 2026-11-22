# Plan: Fehler-Auge – was ein Zuschauer sieht, nach jeder Partie als Liste

Auftrag: Daniel 22.11.2026 15:30 („du musst einfach noch mehr sehen … Einheiten stehen rum, abschätzung was guter trade ist ist immer noch
zu schlecht“), 15:33 auf den Vorschlag in drei Punkten:
„1. schreib einfach die komplette wartezeit auf ohne besteimmte zahl, dann gehe ich über alle zahlen und schaue was normale ist und dann
ziehe nwir erst die linie. Weil wie gesagt man kann auch warten wenn es nichts mehr zu besiegen gibt oder warten um zu knubbeln. Aber dafür
ja die begründungen die stehen sollten 2. ja 3. ja“

Ziel dahinter: eine Bewertung jeder Partie ohne Zuschauer – Grundlage für späteres Selbstlernen.

## Was gebaut wird (eine Datei, kein Spieleingriff)

`src/selfaware/tools/analysis/fehler_auge.py` liest nach der Partie drei Aufzeichnungen, die es schon gibt:
Takt-Spur (samurai_spur.log, Abschnitt der Partie), Kern-Protokoll (samurai_kern.log, Abschnitt), Lageprotokoll (Gebäudeart je Nummer).

1. **Wartezeit je Einheit, ohne Grenze.** Jede eigene Kampfeinheit, je Abschnitt zwischen zwei Spurzeilen: kämpft (Zustand 106/107 oder
   Nahkampfziel), läuft (101) oder steht (sonst). Aufeinanderfolgende Abschnitte am selben Feld ohne Kampf werden zu einer Wartezeit
   zusammengefasst, ohne Mindestdauer. Je Wartezeit: Einheit, Art, Ort, von–bis, Dauer, Spiel-Zustand, letzter Befehl des Kerns an sie
   und die Begründung = letzte Zeile ihrer Gruppe im Kern-Protokoll (während der Wartezeit, sonst davor). Ohne Kernzeile steht „Kern
   nennt keinen Grund“ – auch das ist ein Fund. „Läuft auf der Stelle“ (Zustand 101 ohne Feldwechsel) ist eine eigene Sorte.
2. **Tausch-Bilanz je Truppe.** Von „verteilt“ bis „Truppe fertig / gibt auf / aufgelöst“: Mitglieder, Leben verloren (Spur), Tote und
   ihr Goldpreis (Werte-Datei), Ziel gefallen ja/nein, Gebäudeart und Planwert, Vorhersage (Schaden, Takte) gegen gemessen.
3. **Bericht** als Blatt aus der Portal-Vorlage, dazu alle Wartezeiten als CSV (für Daniels Durchsicht aller Zahlen) und JSON.

## Messung und Gegenprobe je Punkt

- Test `tests/test_fehler_auge.py` mit kleinen gebauten Aufzeichnungen: eine Einheit steht 500 Takte nach einem Befehl → eine Wartezeit
  von 500 mit Gruppen-Grund; eine laufende Einheit ergibt keine Wartezeit; eine Truppe mit einem Toten → Goldverlust = Preis.
  Negativlauf: Zusammenfassen abgeschaltet → Test rot.
- Echte Läufe: Lauf 103 muss die stehenden Speerträger (Takt 411 bis 16.812) als lange Wartezeiten ohne Kern-Grund zeigen; Lauf 88
  (ganze Partie) liefert die erste Verteilung für Daniel.

## Was nicht angefasst wird

Kern, Lenker und Spiel bleiben unverändert. Keine Grenze für „zu lang gewartet“ – die zieht Daniel nach Durchsicht der Zahlen.
Einbau in den Lauf (Bericht automatisch am Partieende) erst, wenn Daniel die Zahlen angesehen hat.

## Grenzen (ehrlich)

- Die Spur schreibt nur bei Änderung; ein Abschnitt gilt bis zur nächsten Zeile derselben Einheit.
- Begründungen gibt es nur für Einheiten, die der Kern führt; Bogenschützen und Reiter führt noch der Lenker – für sie steht
  „nicht vom Kern geführt“.
- Gebäudewerte sind Planwerte aus der Werte-Datei, kein gemessener Schaden an der Gegnerwirtschaft.
