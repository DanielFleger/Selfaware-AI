# Plan: Deckung hinter Gebaeuden und Hoehe - Sandkasten-Messreihe

## Auftrag (Wortlaut Daniel, 22.11.2026)
- 17:59: "ok also wenn eine inheit hinter einem gebäude steht dann wird sie nicht beschossen so ist es bei apfelplantagen bei holzfällern etc.
  Natürlich geht es bei der berechnung halt auch wieder um die höhe der enheit aber hinter jedem gebäude kann man sich als einheit
  versteheckn, wie gesagt teste das gerne aus und prove mich falsch. Du kannst ja einfach eine sandbox aufmachen zwei bogenschützen auf eine
  seite stellen dazwischen alle gebäudearten nacheinandenr und dann einen speerträger z.B. und du wirst sehen dass sie ihn nicht treffen
  können bzw. sogar nichtmal sehen"
- 17:59 (zweite Nachricht): "als nächste s kannst du dann gerne auch jede höhe nehmen von stufe 1-6, kleinen großen mauern, zinnen und jedem
  anderen gebäude wo man draufkann - keep, alle türme, alle torhäuser und natürlich auch elevation durch terrain"

Anlass: Lauf 128 Takt 8451 (Assassine 224 getroffen, Daniel: "hinter dem holzfaeller waere sie sicher"). Messung in der Spur (deckung_messen,
744.000 Paare) zeigte: EINHEITEN auf der Linie schuetzen nicht (0,326 % gegen 0,290 %) - Daniels Satz meint GEBAEUDE. Der Kern fuehrt Weizen-,
Hopfen-, Apfel-, Milchfarm (30-33), Lagerplatz (10), Ausbildungsplaetze (56-59), Pennerhof (55), Fallgrube (67) als "flach" (sperrt nicht) -
fuer 30-33 nur "vermutet", nie gemessen.

## Versuch 1: jede Gebaeudeart als Deckung (zuerst)
Sandkasten = `shc editor` (Landschaftseditor, Zeit laeuft, keine KI, keine Arbeiter), Instanz team-liga.
- Spieler 1: 2 Bogenschuetzen (22) nebeneinander; Spieler 2: 1 Speertraeger (24) in Linie dahinter, Abstand Bogen-Speer ~20 Felder (in
  Reichweite 40), dazwischen genau ein Gebaeude der Art (Mitte der Linie). Nacheinander jede Gebaeudeart (lib/gebaeude.json), dazu eine
  Grundlinie ohne Gebaeude.
- Je Aufstellung N Takte laufen lassen; gemessen: Leben des Speertraegers (Treffer je 100 Takte), zieleinheit der Bogenschuetzen (sehen sie
  ihn ueberhaupt), Zustand (zielt 5 / schiesst).
- WIDERLEGUNG vorher festgelegt: Daniel hat Unrecht fuer eine Gebaeudeart, wenn der Speertraeger dahinter gleich oft getroffen wird wie in der
  Grundlinie (Treffer/100 Takte innerhalb der Streuung der Grundlinie) oder die Bogenschuetzen ihn als Ziel haben. Er hat Recht, wenn 0 Treffer
  und kein Ziel.
- Folge: gemessene Sperr-Liste ersetzt `sicht.FLACH` (Python) und `flach` im Kern - nur gemessene Arten, mit Datum.

## Versuch 2: Hoehe (danach)
Bogenschuetzen bzw. Speertraeger auf: Stufe 1-6 (Plattform/Hoehen), kleine und grosse Mauer, Zinnen, Bergfried, alle Tuerme, alle Torhaeuser,
Gelaendeerhoehung. Je Aufstellung wie oben, zusaetzlich: schiesst der erhoehte Schuetze ueber ein Gebaeude hinweg (Spielcode
computeLineOfSightDistance vergleicht Hoehen: `targetHeight + 0x36 < height`, returnSomeHeight je Feld).

## Grenzen / offen
- Ob `setze` und Bauen im Editor fuer zwei Spieler gehen, ist vor dem ersten Versuch zu pruefen (shc.py editor/setze, bauen.py).
- Kein echter Lauf ohne Daniels Ja; der Sandkasten ist der von Daniel verlangte Versuch (17:59 "teste das gerne aus").

## Ergebnisse
- 22.11. 18:0x Grundlinie (Sandkasten `shc editor`, Takt-Spur ab Zeile 9856965): 2 Bogenschuetzen (Spieler 1, Nr. 1/2 bei (201,201)) gegen
  Speertraeger (Spieler 2, Nr. 3 bei (221,201)), 20 Felder, kein Gebaeude: beide zielen (Zustand 5) und schiessen (6), Treffer je 3000,
  Speertraeger tot bei Takt 657 (gesetzt bei Takt 89). Die Grundlinie trifft also - Versuch 1 ist aussagekraeftig.
